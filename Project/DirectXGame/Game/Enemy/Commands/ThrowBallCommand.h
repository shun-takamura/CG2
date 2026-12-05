#pragma once
#include "Enemy/Commands/IEnemyCommand.h"
#include "Enemy/EnemyContext.h"
#include "IImGuiEditable.h"
#include "Components/Gameplay.h"
#include "Scene/GameScene.h"

/// <summary>
/// CreateBall 用：前のアームで抱えた球を、射撃間隔ごとに自機へ投げる（27_EnemyModels.md §6）。
/// 球は重力なしで、ゆっくり自機へ曲がりながら近づく。近接で打ち返せる（球の動き・当たりは EnemyBallPart）。
/// 投げた後は球が抱え直されるまで（EnemyRigState::heldBall が 1 に戻るまで）次を投げない。
/// IsFinished() は常に false（外部から TriggerRetreat で中断する）。
/// </summary>
class ThrowBallCommand : public IEnemyCommand {
public:
	/// <summary>出現からの経過秒で間隔を数え、間隔ごとに球を投げる（抱え直す途中・画面外ではその回を飛ばす）</summary>
	/// <param name="dt">経過時間 [秒]（時刻は ctx.stageTimeSec で数えるので使わない）</param>
	/// <param name="entity">CreateBall</param>
	/// <param name="ctx">敵の入力と結果の書き込み先</param>
	void Update([[maybe_unused]] float dt, IImGuiEditable* entity, EnemyContext& ctx) override {
		ctx.billboardToPlayer = true;
		if (!entity || !ctx.scene || !ctx.player || ctx.shootIntervalSec <= 0.0f) {
			return;
		}
		const float secSinceSpawn = ctx.stageTimeSec - ctx.triggerSec;
		if (secSinceSpawn < 0.0f) {
			return;
		}
		const int shotIdx = static_cast<int>(secSinceSpawn / ctx.shootIntervalSec);
		if (shotIdx <= lastShotIdx_) {
			return;
		}
		lastShotIdx_ = shotIdx;
		// 抱え直す途中は投げない（飛ばした回は溜めない）
		if (Gameplay::Of(entity).GetRigState().heldBall < kHeldFull) {
			return;
		}
		// 画面外から投げられると理不尽なので、画面内にいる時だけ投げる
		if (const Vector3* pos = entity->GetEditableTranslate()) {
			if (!ctx.CanAttackFrom(*pos)) {
				return;
			}
		}
		ctx.scene->ThrowEnemyBall(entity);
	}

	/// <summary>コマンドが終わったか（TriggerRetreat で外から中断するので終わらない）</summary>
	/// <returns>常に false</returns>
	bool IsFinished() const override { return false; }

private:
	// 抱え直しが終わったとみなす割合（浮動小数の誤差を見込んで 1 より少し小さく）
	static constexpr float kHeldFull = 0.999f;
	int lastShotIdx_ = -1;
};
