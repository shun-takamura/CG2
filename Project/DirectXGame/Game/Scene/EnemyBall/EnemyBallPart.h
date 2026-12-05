#pragma once
#include "Vector3.h"
#include <cstdint>
#include <string>
#include <unordered_set>
#include <vector>

class IImGuiEditable;
class IEnemyRigHost;
class EnemyRigPart;

/// <summary>
/// CreateBall が投げる球（27_EnemyModels.md §6）。
///   Thrown    : 重力なしで、ゆっくり自機へ曲がりながら近づく（曲がる速さに上限があるので、動けば避けられる）
///   Reflected : 自機の近接が当たると打ち返され、速く投げた敵へ曲がって飛ぶ。敵に当たると大きなダメージ
/// 自機への当たりは StagePlayScene の被弾処理が FindPlayerHit で見る（ジャスト回避・ガード・バリアの対象）。
/// 処理された球（ConsumeHit）は砕けて消える。寿命が尽きた・カメラから遠く離れた球も消える
/// </summary>
class EnemyBallPart {
public:
	using BallId = uint32_t;
	static constexpr BallId kInvalidBall = 0;

	/// <summary>自機に当たった球</summary>
	struct PlayerHit {
		BallId id = kInvalidBall;
		int damage = 0;
		Vector3 sourcePos{ 0.0f, 0.0f, 0.0f };  // 球の位置（ガードの向き・ノックバックの元）
		IImGuiEditable* attacker = nullptr;      // 投げた敵（ジャスト回避の演出の相手）
	};

	/// <summary>シーンへの窓口と、抱えた球の位置を聞く相手を受け取り、調整値を読む</summary>
	/// <param name="host">シーンへの窓口</param>
	/// <param name="rig">敵の部品（抱えた球の位置）</param>
	void Initialize(IEnemyRigHost* host, const EnemyRigPart* rig);
	/// <summary>敵が抱えている球を投げる（抱えた球は小さくなり、EnemyRigPart が時間で抱え直す）</summary>
	/// <param name="owner">投げる敵</param>
	/// <returns>投げたら true</returns>
	bool Throw(IImGuiEditable* owner);
	/// <summary>球を進め、近接で打ち返す・打ち返した球を敵に当てる・寿命で消す</summary>
	/// <param name="dt">経過時間 [秒]（World）</param>
	void Update(float dt);
	/// <summary>全部消す（シーンの終わり・やり直し）</summary>
	void Clear();
	/// <summary>この実体が球か（シーンの保存から外す）</summary>
	/// <param name="e">調べる実体</param>
	/// <returns>球なら true</returns>
	bool IsBallEntity(const IImGuiEditable* e) const;

	/// <summary>自機へ向かっている球のうち、自機の当たり判定（カプセル）に重なっている最初の 1 つを探す</summary>
	/// <param name="capsuleCenter">自機のカプセルの中心</param>
	/// <param name="capsuleAxes">自機のカプセルの軸（[1] が長さの向き）</param>
	/// <param name="capsuleHeight">自機のカプセルの円柱部分の長さ [m]</param>
	/// <param name="capsuleRadius">自機のカプセルの半径 [m]</param>
	/// <param name="skipDodgeable">true なら見ない（ジャスト回避の無敵中。球は回避できる攻撃）</param>
	/// <param name="out">当たった球</param>
	/// <returns>当たっていれば true</returns>
	bool FindPlayerHit(const Vector3& capsuleCenter, const Vector3* capsuleAxes, float capsuleHeight, float capsuleRadius,
		bool skipDodgeable, PlayerHit& out) const;
	/// <summary>当たった・避けられた・守られた球を砕いて消す</summary>
	/// <param name="id">球の番号</param>
	void ConsumeHit(BallId id);

	/// <summary>調整値を JSON から読む</summary>
	/// <returns>読めたら true（ファイルが無ければ既定値のまま false）</returns>
	bool LoadTuning();
	/// <summary>調整値を JSON へ書く</summary>
	void SaveTuning() const;
	/// <summary>調整値の ImGui（Debug だけ）</summary>
	void OnImGui();

private:
	enum class State { Thrown, Reflected };

	struct Ball {
		BallId id = kInvalidBall;
		IImGuiEditable* entity = nullptr;
		IImGuiEditable* owner = nullptr;   // 投げた敵（打ち返した球が向かう先）
		State state = State::Thrown;
		Vector3 pos{ 0.0f, 0.0f, 0.0f };
		Vector3 velocity{ 0.0f, 0.0f, 0.0f };
		float life = 0.0f;
		float scale = 1.0f;
		Vector3 spin{ 0.0f, 0.0f, 0.0f };  // 見た目の回転（オイラー角）[ラジアン]
		bool dead = false;
	};

	/// <summary>球を砕いて消す（エフェクトを出す）</summary>
	/// <param name="b">球</param>
	/// <param name="effect">出すエフェクト名（空なら出さない）</param>
	void Break(Ball& b, const std::string& effect);
	/// <summary>近接の判定が球に重なっているか</summary>
	/// <param name="b">球</param>
	/// <returns>重なっていれば true</returns>
	bool TouchesPlayerMelee(const Ball& b) const;

	IEnemyRigHost* host_ = nullptr;
	const EnemyRigPart* rig_ = nullptr;
	std::vector<Ball> balls_;
	std::unordered_set<const IImGuiEditable*> entities_;
	BallId nextId_ = 1;

	// ----- 調整値（Tuning/EnemyBall.json）-----
	std::string ballPrefab_ = "createball_ball";
	float speed_ = 14.0f;            // 投げた球の速さ [m/秒]
	float turnRate_ = 0.9f;          // 投げた球が自機へ曲がる速さ [rad/秒]（ゆっくり）
	float radius_ = 0.6f;            // 当たりの半径 [m]（見た目の大きさに掛ける）
	int damage_ = 15;                // 自機に当たった時のダメージ
	float life_ = 12.0f;             // 寿命 [秒]
	float despawnDistance_ = 400.0f; // カメラからこれより離れたら消す [m]
	float reflectSpeed_ = 70.0f;     // 打ち返した球の速さ [m/秒]
	float reflectTurnRate_ = 10.0f;  // 打ち返した球が敵へ曲がる速さ [rad/秒]
	int reflectDamage_ = 400;        // 打ち返した球が敵に当たった時のダメージ
	float spinSpeed_ = 4.0f;         // 見た目の回る速さ [rad/秒]
	std::string reflectEffect_ = "MeleeHit_Heavy"; // 打ち返した瞬間
	std::string hitEnemyEffect_ = "Explosion_00";  // 打ち返した球が敵に当たった時
	std::string breakEffect_ = "Hit_Small";        // 自機に当たった・寿命で消えた時
};
