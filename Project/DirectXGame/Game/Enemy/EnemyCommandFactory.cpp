#include "EnemyCommandFactory.h"
#include "Wave/WaveDef.h"
#include "Components/Prefab.h"
#include "Commands/ShootAtPlayerCommand.h"
#include "Commands/RetreatCommand.h"
#include "Commands/ChargeRushCommand.h"
#include "Commands/SpawnDroneCommand.h"
#include "Commands/HoverStationCommand.h"
#include "Commands/ObstacleCommand.h"
#include "Commands/BeamAtPlayerCommand.h"
#include "Commands/ThrowBallCommand.h"

namespace EnemyCommandFactory {

	std::vector<std::unique_ptr<IEnemyCommand>> Create(const WaveEntry& entry, const PrefabDef* prefab) {
		std::vector<std::unique_ptr<IEnemyCommand>> cmds;

		// 谷の障害物はプレハブの移動方法（Static）より先に分ける（撃たせない）
		if (entry.enemyType == "Obstacle") {
			cmds.push_back(std::make_unique<ObstacleCommand>());
			return cmds;
		}

		// 移動方法はプレハブが優先（hasMovement なら movementType で分岐）
		if (prefab && prefab->hasMovement) {
			switch (prefab->movementType) {
			case MovementType::ScreenHover:
				// 飛来→停止して攻撃→退避
				cmds.push_back(std::make_unique<HoverStationCommand>());
				cmds.push_back(std::make_unique<RetreatCommand>());
				return cmds;
			case MovementType::Static:
				// 固定砲台: 置かれた場所（SpawnEnemyAt の座標）から動かず撃ち続ける。
				// 移動コマンドを積まないので位置は不変、退避もしない（撃破されるまで居座る）。
				// Blender でワールド座標に配置する地上設置物を想定。
				// Turret は弾でなく赤黒のビームを撃つ（近くの地形・物に吸着するのは EnemyRigPart。27 番 §4）
				if (entry.enemyType == "Turret") {
					cmds.push_back(std::make_unique<BeamAtPlayerCommand>());
				} else {
					cmds.push_back(std::make_unique<ShootAtPlayerCommand>());
				}
				return cmds;
			case MovementType::SplineFollow:
			case MovementType::Drift:
			default:
				// 以下の enemyType ベースのフォールバックへ
				break;
			}
		}

		if (entry.enemyType == "Drone") {
			// 射撃し続け、退避トリガーで RetreatCommand へジャンプ
			cmds.push_back(std::make_unique<ShootAtPlayerCommand>());
			cmds.push_back(std::make_unique<RetreatCommand>());

		} else if (entry.enemyType == "Carrier") {
			// ザコを生成し続け、退避トリガーで RetreatCommand へジャンプ
			cmds.push_back(std::make_unique<SpawnDroneCommand>());
			cmds.push_back(std::make_unique<RetreatCommand>());

		} else if (entry.enemyType == "CreateBall") {
			// 抱えた球を投げ続け、退避トリガーで RetreatCommand へジャンプ（27 番 §6）
			cmds.push_back(std::make_unique<ThrowBallCommand>());
			cmds.push_back(std::make_unique<RetreatCommand>());

		} else if (entry.enemyType == "Rusher") {
			// スプライン終端到達後に溜め→突進（退避なし）
			cmds.push_back(std::make_unique<ChargeRushCommand>());
		}

		return cmds;
	}

}
