#include "SurfaceSnap.h"

#include "Object3DInstance.h"
#include "ModelInstance.h"
#include "MathUtility.h"
#include "Transform.h"
#include "Components/Gameplay.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <unordered_map>

namespace {
	// 索引の格子の 1 マスの大きさ（ローカルの XZ）[m]。谷の岩・壁の三角形が 1〜4 マスに収まるくらい
	constexpr float kCellSize = 8.0f;
	// 三角形の頂点の数
	constexpr uint32_t kTriangleVertexCount = 3;
	// これより短いベクトルは長さ 0 とみなす
	constexpr float kNearZeroLength = 1e-6f;
	// マスの番号を 1 つの 64bit の鍵にまとめるときの、Z の番号のずらし幅
	constexpr int kCellKeyShift = 32;

	/// <summary>モデル 1 つ分の三角形の索引（ローカルの XZ の格子）</summary>
	struct TriangleGrid {
		size_t vertexCount = 0; // 作った時の頂点数（読み直されて別物になっていないかの目印）
		std::unordered_map<int64_t, std::vector<uint32_t>> cells; // マスの鍵 → そのマスにかかる三角形の番号
	};
	std::unordered_map<const ModelInstance*, TriangleGrid> gGrids;

	Vector3 Sub(const Vector3& a, const Vector3& b) { return { a.x - b.x, a.y - b.y, a.z - b.z }; }
	Vector3 Add(const Vector3& a, const Vector3& b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; }
	Vector3 Mul(const Vector3& a, float s) { return { a.x * s, a.y * s, a.z * s }; }
	float Dot3(const Vector3& a, const Vector3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
	Vector3 Cross3(const Vector3& a, const Vector3& b) {
		return { a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x };
	}

	/// <summary>向きを行列で回す（平行移動は入れない）</summary>
	/// <param name="v">向き</param>
	/// <param name="m">行列（行ベクトル規約）</param>
	/// <returns>回した向き</returns>
	Vector3 TransformDir(const Vector3& v, const Matrix4x4& m) {
		return {
			v.x * m.m[0][0] + v.y * m.m[1][0] + v.z * m.m[2][0],
			v.x * m.m[0][1] + v.y * m.m[1][1] + v.z * m.m[2][1],
			v.x * m.m[0][2] + v.y * m.m[1][2] + v.z * m.m[2][2] };
	}

	/// <summary>マスの番号から鍵を作る</summary>
	/// <param name="cx">X のマスの番号</param>
	/// <param name="cz">Z のマスの番号</param>
	/// <returns>鍵</returns>
	int64_t CellKey(int cx, int cz) {
		return (static_cast<int64_t>(cz) << kCellKeyShift) ^ static_cast<int64_t>(static_cast<uint32_t>(cx));
	}
	/// <summary>座標からマスの番号を求める</summary>
	/// <param name="v">ローカルの座標</param>
	/// <returns>マスの番号</returns>
	int CellIndex(float v) { return static_cast<int>(std::floor(v / kCellSize)); }

	/// <summary>頂点の位置（ローカル）</summary>
	/// <param name="vd">頂点</param>
	/// <returns>位置</returns>
	Vector3 PositionOf(const VertexData& vd) { return { vd.position.x, vd.position.y, vd.position.z }; }

	/// <summary>モデルの索引を返す（無ければ作る）</summary>
	/// <param name="model">モデル</param>
	/// <returns>索引</returns>
	const TriangleGrid& GridOf(const ModelInstance* model) {
		const ModelData& md = model->GetModelData();
		TriangleGrid& g = gGrids[model];
		if (g.vertexCount == md.vertices.size() && !g.cells.empty()) {
			return g;
		}
		g.cells.clear();
		g.vertexCount = md.vertices.size();
		const uint32_t triCount = static_cast<uint32_t>(md.indices.size() / kTriangleVertexCount);
		for (uint32_t t = 0; t < triCount; ++t) {
			const Vector3 a = PositionOf(md.vertices[md.indices[t * kTriangleVertexCount + 0]]);
			const Vector3 b = PositionOf(md.vertices[md.indices[t * kTriangleVertexCount + 1]]);
			const Vector3 c = PositionOf(md.vertices[md.indices[t * kTriangleVertexCount + 2]]);
			const int x0 = CellIndex((std::min)({ a.x, b.x, c.x })), x1 = CellIndex((std::max)({ a.x, b.x, c.x }));
			const int z0 = CellIndex((std::min)({ a.z, b.z, c.z })), z1 = CellIndex((std::max)({ a.z, b.z, c.z }));
			for (int cz = z0; cz <= z1; ++cz) {
				for (int cx = x0; cx <= x1; ++cx) {
					g.cells[CellKey(cx, cz)].push_back(t);
				}
			}
		}
		return g;
	}

	/// <summary>三角形の上で点 p にいちばん近い点（Ericson「Real-Time Collision Detection」5.1.5）</summary>
	/// <param name="p">点</param>
	/// <param name="a">頂点 A</param>
	/// <param name="b">頂点 B</param>
	/// <param name="c">頂点 C</param>
	/// <returns>いちばん近い点</returns>
	Vector3 ClosestPointOnTriangle(const Vector3& p, const Vector3& a, const Vector3& b, const Vector3& c) {
		const Vector3 ab = Sub(b, a), ac = Sub(c, a), ap = Sub(p, a);
		const float d1 = Dot3(ab, ap), d2 = Dot3(ac, ap);
		if (d1 <= 0.0f && d2 <= 0.0f) {
			return a;
		}
		const Vector3 bp = Sub(p, b);
		const float d3 = Dot3(ab, bp), d4 = Dot3(ac, bp);
		if (d3 >= 0.0f && d4 <= d3) {
			return b;
		}
		const float vc = d1 * d4 - d3 * d2;
		if (vc <= 0.0f && d1 >= 0.0f && d3 <= 0.0f) {
			return Add(a, Mul(ab, d1 / (d1 - d3)));
		}
		const Vector3 cp = Sub(p, c);
		const float d5 = Dot3(ab, cp), d6 = Dot3(ac, cp);
		if (d6 >= 0.0f && d5 <= d6) {
			return c;
		}
		const float vb = d5 * d2 - d1 * d6;
		if (vb <= 0.0f && d2 >= 0.0f && d6 <= 0.0f) {
			return Add(a, Mul(ac, d2 / (d2 - d6)));
		}
		const float va = d3 * d6 - d5 * d4;
		if (va <= 0.0f && (d4 - d3) >= 0.0f && (d5 - d6) >= 0.0f) {
			return Add(b, Mul(Sub(c, b), (d4 - d3) / ((d4 - d3) + (d5 - d6))));
		}
		const float denom = 1.0f / (va + vb + vc);
		return Add(a, Add(Mul(ab, vb * denom), Mul(ac, vc * denom)));
	}

	/// <summary>吸着してよい物か（Terrain タグ、またはプレハブ由来でないタグなしの置物）</summary>
	/// <param name="obj">Object3D</param>
	/// <returns>吸着してよければ true</returns>
	bool IsSnapTarget(const Object3DInstance* obj) {
		const GameplayComponents& g = Gameplay::Of(obj);
		if (g.GetTag() == EntityTag::Terrain) {
			return true;
		}
		// 敵の部品・球もタグなしだが、プレハブから出した物なので外す
		return g.GetTag() == EntityTag::None && g.GetPrefabName().empty();
	}
}

namespace SurfaceSnap {

	bool FindNearest(const std::vector<std::unique_ptr<Object3DInstance>>& objects, const Vector3& pos, float maxDistance, Result& out) {
		bool found = false;
		float bestDist = maxDistance;
		for (const auto& obj : objects) {
			if (!obj || !IsSnapTarget(obj.get())) {
				continue;
			}
			const ModelInstance* model = obj->GetModelInstance();
			if (!model) {
				continue;
			}
			const ModelData& md = model->GetModelData();
			if (md.indices.size() < kTriangleVertexCount || md.vertices.empty()) {
				continue;
			}
			// 包む球で遠い物を先に外す
			Vector3 sphereCenter{};
			float sphereRadius = 0.0f;
			if (obj->GetWorldBoundingSphere(sphereCenter, sphereRadius)) {
				const Vector3 d = Sub(pos, sphereCenter);
				if (std::sqrt(Dot3(d, d)) - sphereRadius > bestDist) {
					continue;
				}
			}

			// ローカルで探す（Object3DInstance::Update と同じ合成：rootNode の localMatrix → ワールド）
			Transform tr{ obj->GetScale(), obj->GetRotate(), obj->GetTranslate() };
			const Matrix4x4 world = Multiply(md.rootNode.localMatrix, MakeAffineMatrix(tr));
			const Matrix4x4 inv = Inverse(world);
			const Vector3 localPos = TransformCoordinate(pos, inv);
			// ローカルで探す範囲（拡大されていても取りこぼさないよう、いちばん小さい軸の拡大で割る）
			const float sx = std::sqrt(world.m[0][0] * world.m[0][0] + world.m[0][1] * world.m[0][1] + world.m[0][2] * world.m[0][2]);
			const float sy = std::sqrt(world.m[1][0] * world.m[1][0] + world.m[1][1] * world.m[1][1] + world.m[1][2] * world.m[1][2]);
			const float sz = std::sqrt(world.m[2][0] * world.m[2][0] + world.m[2][1] * world.m[2][1] + world.m[2][2] * world.m[2][2]);
			const float minScale = (std::max)((std::min)({ sx, sy, sz }), kNearZeroLength);
			const float localRange = bestDist / minScale;

			const TriangleGrid& grid = GridOf(model);
			const int x0 = CellIndex(localPos.x - localRange), x1 = CellIndex(localPos.x + localRange);
			const int z0 = CellIndex(localPos.z - localRange), z1 = CellIndex(localPos.z + localRange);
			for (int cz = z0; cz <= z1; ++cz) {
				for (int cx = x0; cx <= x1; ++cx) {
					auto it = grid.cells.find(CellKey(cx, cz));
					if (it == grid.cells.end()) {
						continue;
					}
					for (uint32_t t : it->second) {
						const VertexData& va = md.vertices[md.indices[t * kTriangleVertexCount + 0]];
						const VertexData& vb = md.vertices[md.indices[t * kTriangleVertexCount + 1]];
						const VertexData& vc = md.vertices[md.indices[t * kTriangleVertexCount + 2]];
						// 三角形はワールドへ移してから比べる（拡大が軸ごとに違っても距離が正しい）
						const Vector3 a = TransformCoordinate(PositionOf(va), world);
						const Vector3 b = TransformCoordinate(PositionOf(vb), world);
						const Vector3 c = TransformCoordinate(PositionOf(vc), world);
						const Vector3 q = ClosestPointOnTriangle(pos, a, b, c);
						const Vector3 d = Sub(pos, q);
						const float dist = std::sqrt(Dot3(d, d));
						if (dist >= bestDist) {
							continue;
						}
						Vector3 n = Cross3(Sub(b, a), Sub(c, a));
						const float nl = std::sqrt(Dot3(n, n));
						if (nl < kNearZeroLength) {
							continue; // つぶれた三角形
						}
						n = Mul(n, 1.0f / nl);
						// 巻き方向に頼らず、頂点の法線（外向き）にそろえる
						const Vector3 vn = TransformDir(
							{ va.normal.x + vb.normal.x + vc.normal.x, va.normal.y + vb.normal.y + vc.normal.y, va.normal.z + vb.normal.z + vc.normal.z },
							world);
						if (Dot3(n, vn) < 0.0f) {
							n = Mul(n, -1.0f);
						}
						bestDist = dist;
						out.point = q;
						out.normal = n;
						out.distance = dist;
						found = true;
					}
				}
			}
		}
		return found;
	}

	void ClearCache() {
		gGrids.clear();
	}

} // namespace SurfaceSnap
