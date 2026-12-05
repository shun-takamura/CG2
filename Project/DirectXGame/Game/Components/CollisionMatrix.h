#pragma once

#include "EntityTag.h"

/// <summary>
/// タグペアの当たり判定許可マトリクス。
/// Player と PlayerBullet など、明示的に「判定しない」ペアを早期 return するための表。
/// 値を変えるのは想定していないので関数ベースで定数判定する（コンパイル時最適化が効く）。
/// </summary>
namespace CollisionMatrix {

	/// <summary>
	/// そのタグが「コライダーを持つ可能性があるか」。Inspector の表示出し分け、
	/// CollisionManager のフィルタに使う。
	/// </summary>
	/// <param name="t">タグ</param>
	/// <returns>コライダーを持ちうるタグなら true</returns>
	inline bool IsCollidableTag(EntityTag t) {
		switch (t) {
		case EntityTag::Player:
		case EntityTag::PlayerBullet:
		case EntityTag::PlayerMelee:
		case EntityTag::Enemy:
		case EntityTag::EnemyAttack:
		case EntityTag::Boss:
		case EntityTag::Terrain:
		case EntityTag::EnemyGuard:
			return true;
		default:
			return false;
		}
	}

	/// <summary>
	/// タグペアで衝突判定を行うべきか。順序非依存。
	/// </summary>
	/// <param name="a">片方のタグ</param>
	/// <param name="b">もう片方のタグ</param>
	/// <returns>判定するなら true。どちらかがコライダーを持たないタグ・明示的にスキップするペアなら false</returns>
	inline bool ShouldCollide(EntityTag a, EntityTag b) {
		// 両方コライダーを持つ可能性が必要
		if (!IsCollidableTag(a) || !IsCollidableTag(b)) {
			return false;
		}

		// 順序非依存にするため、低いほうを first にする
		if (static_cast<int>(a) > static_cast<int>(b)) {
			EntityTag tmp = a; a = b; b = tmp;
		}

		// 敵の外殻は自機の弾・近接だけに当たる（敵・地形・自機の体とは判定しない）
		if (b == EntityTag::EnemyGuard) {
			return a == EntityTag::PlayerBullet || a == EntityTag::PlayerMelee;
		}

		// --- 明示的にスキップするペア ---
		// 自機 vs 自機弾 / 自機 vs 自機近接（自分の攻撃は自分に当たらない）
		if (a == EntityTag::Player && b == EntityTag::PlayerBullet) {
			return false;
		}
		if (a == EntityTag::Player && b == EntityTag::PlayerMelee) {
			return false;
		}
		// 敵 vs 敵弾、ボス vs 敵弾（敵は自分の弾に当たらない）
		if (a == EntityTag::Enemy && b == EntityTag::EnemyAttack) {
			return false;
		}
		if (a == EntityTag::EnemyAttack && b == EntityTag::Boss) {
			return false;
		}
		// 自機の攻撃同士・自機攻撃 vs 敵弾は相殺しない
		if (a == EntityTag::PlayerBullet && b == EntityTag::PlayerMelee) {
			return false;
		}
		if (a == EntityTag::PlayerBullet && b == EntityTag::EnemyAttack) {
			return false;
		}
		if (a == EntityTag::PlayerMelee && b == EntityTag::EnemyAttack) {
			return false;
		}
		// 敵同士、ボス同士は無し
		if (a == EntityTag::Enemy && b == EntityTag::Enemy) {
			return false;
		}
		if (a == EntityTag::Enemy && b == EntityTag::Boss) {
			return false;
		}
		if (a == EntityTag::Boss && b == EntityTag::Boss) {
			return false;
		}
		// 地形同士は無し
		if (a == EntityTag::Terrain && b == EntityTag::Terrain) {
			return false;
		}

		// それ以外（Player vs Enemy, PlayerBullet/PlayerMelee vs Enemy, *vs Terrain など）は判定する
		return true;
	}

} // namespace CollisionMatrix
