#pragma once

/// <summary>
/// ダメージを与える側のコンポーネント。攻撃エンティティ（弾・突進判定・ボスの攻撃判定）に付ける。
/// 敵側は damage を固定値として JSON で設定する。
/// プレイヤー攻撃側はプレハブで multiplier だけ持ち、発射時に
///   damage = static_cast<int>(playerAttackPower * multiplier)
/// として動的にセットする。
/// </summary>
struct DamageDealer {
	bool  enabled = false;
	int   damage = 0;        // 最終ダメージ値
	float multiplier = 1.0f; // プレイヤー攻撃倍率（敵は 1.0 固定でも可）

	// 敵の攻撃の性質（自機が受ける側の判定で見る）
	bool  guardable = true;      // false：近接の前方ガードが効かない（ガード不能。予兆にオーラ）
	bool  dodgeable = true;      // false：回避・被弾・自機の必殺技の無敵もバリアも効かない（ボスの必殺技）
	bool  justDodgeable = true;  // false：ジャスト回避が成立しない（dodgeable が false なら常に不成立）
};
