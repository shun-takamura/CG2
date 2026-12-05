#pragma once
#include "Vector3.h"
#include <memory>
#include <vector>

class Object3DInstance;

/// <summary>
/// 近くの地形・置物のメッシュの面に吸着する（Turret の三脚を地面・壁に付ける。27_EnemyModels.md §4.1）。
/// メッシュの頂点は CPU 側にも残っている（ModelData）ので、三角形の最近点を探す。
/// 谷の地形は約 140 万三角形あるので、モデルごとにローカルの XZ の格子へ三角形を振り分けた索引を最初の 1 回だけ作り、使い回す
/// </summary>
namespace SurfaceSnap {

	/// <summary>見つかった面</summary>
	struct Result {
		Vector3 point{ 0.0f, 0.0f, 0.0f };  // 面の上のいちばん近い点（ワールド）
		Vector3 normal{ 0.0f, 1.0f, 0.0f }; // 面の外向き（ワールド。単位ベクトル）
		float distance = 0.0f;               // 探した中心からの距離 [m]
	};

	/// <summary>
	/// 吸着してよい物（Terrain タグ、またはプレハブ由来でないタグなしの置物）のメッシュから、pos にいちばん近い面を探す
	/// </summary>
	/// <param name="objects">シーンの Object3D の一覧</param>
	/// <param name="pos">探す中心（ワールド）</param>
	/// <param name="maxDistance">これより遠い面は探さない [m]</param>
	/// <param name="out">見つかった面</param>
	/// <returns>見つかれば true</returns>
	bool FindNearest(const std::vector<std::unique_ptr<Object3DInstance>>& objects, const Vector3& pos, float maxDistance, Result& out);

	/// <summary>作った索引を全部捨てる（モデルが読み直される前・シーンの終わり）</summary>
	void ClearCache();

} // namespace SurfaceSnap
