# 27 敵のモデル適用（Carrier / Turret / Rusher / CreateBall / ボス）

2026-12-04 実装。**ビルド・実機は未確認。**

`Project/Assets/Models/Enemy/*` の新しいモデルを敵に当て、あわせて次の仕様に変えた。

- Carrier：子敵の出る所を真下にする
- Turret：三脚を地形に吸着させ、攻撃を赤黒のビームにする
- Rusher：頭骨の外殻と口の開閉を付ける
- CreateBall：新しい敵として追加する
- ボス：腕を上腕と前腕に分ける

---

## §1 モデルの分け方と部品の考え方

### 1.1 Blender での下ごしらえ（`tools/BlenderPipeline/prep_enemies.py`）

| 元の glb | 書き出し名 | 原点 | 備考 |
|---|---|---|---|
| Carrier/Currier.glb | Carrier | 中心 | |
| Drone/Drone.glb | Drone | 中心 | 2026-12-04 追加。プレハブ drone（拡大 2.6）。Carrier の子敵と Drone 型の敵 |
| CreateBall（体） | CreateBallBody | 中心 | |
| CreateBall（球） | CreateBallBall | 中心 | 直径 1 |
| Turret/Turret_Body.glb | TurretBody | 底面 | 高さ 1、+Y が面の外 |
| Turret/Turret_Core.glb | EnemyCore（Core フォルダ） | 中心 | Turret と Rusher で共用 |
| Rusher（頭骨） | RusherSkull | 蝶番 | |
| Rusher（顎） | RusherJaw | 蝶番 | |
| FirstBoss_Body | BossBody | 中心 | |
| FirstBoss_RightUpperArm | BossUpperArmR / L | 上面 | 長さ 1、−Y へ伸びる |
| FirstBoss_RightForeArm | BossForeArmR / L | 上面 | 長さ 1、−Y へ伸びる |
| FirstBoss_RightLeg | BossLegR / L | 上面 | 長さ 1、−Y へ伸びる |

- **左は右を X 反転して作る**（拡大 −1 で反転し、法線も裏返す）。
- 金属度・粗さのテクスチャは数値の係数にした。
- 1 つだけ書き出す時は `-- <出力名>` を付ける（例 `-- Drone`）。
- cook は `python tools/Python/cook_assets.py --only Models/Enemy` で行い、`Resources/Models/Enemy/<Folder>/Export/` に出る。

### 1.2 実行時の部品（EnemyRigPart）

当たり判定と体力は**コア（敵の実体）だけ**が持つ。見た目の部品はプレハブとして出し、`EnemyRigPart` が毎フレームコアに付けて動かす。

- 部品は `SetWorldMatrixOverride` で姿勢を当てる。オイラー角の回転順の罠を避けるため。
- 部品の DamageOwner はコアにする。こうすると多段ヒットの重複判定がコア単位で数えられる。
- シーンとのやり取りは `IEnemyRigHost` を通す。StagePlayScene がこれを private に実装する。流儀は IPlayerBeamHost と同じ。
- 調整値は `Resources/Json/Tuning/EnemyRig.json`。ImGui の「Enemy Rig (27)」から Save / Load できる。

---

## §2 外殻の弾き（タグ EnemyGuard）

- `EntityTag::EnemyGuard` を追加した。CollisionMatrix では自機の弾（PlayerBullet）と近接（PlayerMelee）だけと当たる。
- **貫通しない弾**は外殻で止まる。ダメージは入らず、`PlayGuardEffect` を出す。
  - エフェクトはプレハブの effects の "guard"。無ければ GuardSpark。
  - 音は se_hit。
- **貫通する弾（チャージビーム）**は外殻を素通りする。コアが閉じていても（armored）コアに入る。
- **近接**は外殻に当たると火花を 1 回だけ出す。コアに届いていれば、閉じていてもダメージが入る。
- 外殻をすり抜けた弾がコアに当たっても、`EnemyRigState::armored` の間は弾く。外殻の判定が雑でも、閉じている間にダメージが入ることはない。

---

## §3 Carrier（子敵は真下から）

- 子敵は「運び屋の中心から childSpawnDrop だけ真下」に出る。出たら childDropTime 秒かけて childDropDistance 真下へ降り（ease-out）、その後いつもの徘徊に入る。
- プレハブの "carrier" に childSpawnDrop / childDropDistance / childDropTime を追加した。インスペクターで編集できる。
- 関わるファイルは SpawnDroneCommand / WanderInScreenCommand（CarrierChildDrop）。

---

## §4 Turret

### 4.1 吸着

出た時に、近くの地形・置物の一番近い面を探して三脚を付ける（`SurfaceSnap`）。

- 探す対象は次の Object3D の三角形。
  - タグ Terrain
  - タグ None でプレハブ名が空の物（シーンの置物）
- 三角形を XZ の 8m グリッドにまとめ、モデルごとに記憶する。最初の 1 回だけ作るので、**最初の Turret が出たフレームに一度引っかかる可能性がある**。
- 見つからなければ、コアの coreHeight 真下に地面があるものとして置く。
- コアは面から coreHeight 浮かせて置く。三脚の前は、面に沿ってカメラの方へ向ける。

### 4.2 赤黒のビーム（EnemyBeamPart）

| 段 | 時間 | 中身 |
|---|---|---|
| Aim | 1.0 秒 | 予兆の赤線が、自機の判定の中心を 3.5 rad/秒で遅れて追う |
| Lock | 0.35 秒 | 向きを固定し、予兆が点滅する（ここで避ける） |
| Fire | 0.6 秒 | 赤黒のビーム。長さ 250m・半径 0.9m のカプセルで当たる。20 ダメージ |

- ビームを撃っている間はコアのビルボードを止め、コアをビームの向きに向ける（BeamAtPlayerCommand）。
- 当たりは StagePlayScene の被弾処理が見る（`FindPlayerHit`）。ジャスト回避・ガード・バリアがそのまま効く。
- 処理したビームはそれ以降当たらない（`ConsumeHit`）。
- エフェクトは EnemyBeamTelegraph（予兆）と EnemyBeamRedBlack（本体）の 2 つ。
  - 本体は 3 層で、描く順は配列の順。①赤い光（加算・幅 2.6・ブルーム 0.9）→ ②黒い芯（通常ブレンド・幅 1.0・縁の不透明さ 0.7、赤の上に描く）→ ③芯の中の細い赤い筋（加算・幅 0.16）。
  - 2026-12-05 作り直し：最初は「暗い外殻（通常）の上に赤（加算）＋白寄りの芯」だったが、外殻は縁へ向かって透けて赤に隠れ、芯の白とブルームで白〜ピンクのビームに見えた。黒を赤の上に描く順に変え、白寄せ（coreWhiteness）をやめた。
  - 同日 2 回目：黒い芯がまだ赤かった。エフェクトのブルームは最後に画面へ加算されるので、赤い光のブルームが黒い芯の上にも乗っていた。帯はすべてブルームを切り、光り方は外側の薄いかすみ（Red Haze・加算・幅 4.5）で出す。帯は ①Red Haze → ②Red Glow（幅 2.4）→ ③Black Core（真っ黒・幅 1.2）→ ④Crimson Filament。
  - **赤黒の電撃**：Primitive の Lightning（meshType 7）を 24 本。ビームに沿って 55m ずつ 4 区間、区間ごとに 1 周（1 秒）で 3 回、0.12 秒だけ光る（区間ごとに 0.09 秒ずらす）。黒（通常ブレンド・幅 0.3）と赤（加算・幅 0.12）を同じ時間に出す。出るたびにビームの軸まわりの向きを変える（randomRotateOnSpawn の Z）。ずれは長さの 3%（約 1.6m）でビームにまとわり付く。形は周をまたいで使い回すので、変化は向きだけ。
    - 同日 3 回目：55m の雷はずれ 3% だと本線が黒い芯に隠れ、枝だけがとげのように見えた。長さ 14m・ずれ 22%（中ほどが約 3m ふくらむ）・世代 4・枝なしの短い雷を 12m おきに 13 か所、各 1 秒に 2 回（0.1 秒）光らせる形に変えた（黒と赤で 52 本。赤は黒の 0.05 秒後）。
- 調整値は `Tuning/EnemyBeam.json`。
- Wave の Turret の enemy_type は "Turret" にする（stage1.json の 5 件を直した）。"Drone" のままだと今までどおり弾を撃つ。

---

## §5 Rusher（頭骨の外殻と口）

- コアは EnemyCore。頭骨（rusher_skull：EnemyGuard、球の判定）と顎（rusher_jaw：見た目だけ）を蝶番で付ける。
- ChargeRushCommand が `EnemyRigState::openTarget` を動かす。最初は閉じ、溜めに入ったら開いて、突進中も開いたまま。
- 開き（open）が armoredBelow（0.5）未満の間は外殻の判定を入れ、コアを armored にする。
- 頭骨と顎の角度・蝶番の位置・外殻の球は ImGui で調整する（Open All / Close All ボタンあり）。

---

## §6 CreateBall（球を投げる敵）

- 体は CreateBallBody。抱えた球（createball_ball）を前のアームの所（ballOffset）に付けて回す。
- ThrowBallCommand は、間隔ごとに画面内なら投げる。抱えた球が戻り切るまでは投げない。
  - 投げた球は抱えた所で小さくなり、regrowTime かけて戻る。
- **投げた球（EnemyBallPart）**
  - 重力なしで速さは一定（14 m/秒）。向きだけが自機の判定の中心へ最大 0.9 rad/秒で曲がる。ゆっくり寄るので、動けば避けられる。
  - 自機に当たると 15 ダメージ。ジャスト回避・ガード・バリアの対象で、処理されたら砕けて消える。
- **近接で打ち返す**
  - 自機の近接の判定に重なると、速さ 70 m/秒で投げた敵へ曲がって飛ぶ。
  - 線分上の最初の敵に 400 ダメージを入れて消える。投げた敵が消えていたらまっすぐ飛ぶ。
- 寿命 12 秒、またはカメラから 400m 離れたら消える。
- 調整値は `Tuning/EnemyBall.json`。
- Wave の enemy_type は "CreateBall"（Wave 配置エディタの選択肢に追加済み）。**stage1.json にはまだ置いていない。**

---

## §7 ボス（上腕＋前腕・モデル化）

- 本体は BossBody。判定は OBB で、半幅 (2.2, 2.25, 1.2)。予兆の点滅は Object3D のマテリアル色でも効くようにした。
- 腕は次の 2 部品に分けた。どちらもタグ Boss でカプセルの判定を持つ。
  - 上腕 boss_upperarm_l/r：腕の体力 250 を持つ
  - 前腕 boss_forearm_l/r：拳込み
- 脚は boss_leg_l/r。
- **2 関節 IK**
  - 肩から「肩＋構えの向き×fistOffset」を目標にして、上腕の長さと前腕の拳までの長さ（foreArmLength×fistAlong）を満たす肘を解く。
  - 肘を出す向きは elbowPole（右腕。左は X を反転）。
  - 肘は elbowLagTime で遅れて付いてくるので、前腕がしなる。
  - GetFistPos は解いた後の拳の位置を返す。
- **部位破壊は腕全体で取る**
  - 前腕が受けた分は上腕の体力へ入れ、前腕は満タンに戻す。
  - 上腕が受けた分は本体へ回す。前腕から本体へ直接は入れないので、二重には入らない。
  - 上腕の体力が尽きると、上腕・前腕とも破片になって落ちる。破片は同じプレハブを出し、タグ・判定・体力を外したもの。
- PredictShatterlineBreak は、上腕＋前腕の分を足して見る。
- **調整は ImGui「Boss Battle」→「Parts (手足・部位破壊)」**。値は `Resources/Json/Tuning/BossRig.json` に Save / Load する（起動時に読む。ファイルが無ければコードの既定値）。
- **Model Adjust**：上腕・前腕・脚ごとに、モデルの向き [度] と位置 [m] の補正を持つ。軸は部品の右・上・前（上 = 付け根の向き）。右側の値で、左は X で反転して当てる（位置の X、Y・Z 軸まわりの回転を逆に）。描画だけで、当たり判定は動かない。
- **骨の長さとモデルの大きさは別**：Upper Arm / Fore Arm / Leg Length（骨）は関節の位置と当たり判定の長さの基準。モデルの縦の大きさは Model Length（Model Adjust の length として保存。書かれていない古い BossRig.json では骨の長さに合わせる）。
- **骨**：手足にスケルトンは無い。部品ごとに「付け根・伸びる向き（上の逆）・前」の骨 1 本（PiecePose）を IK と足踏みで毎フレーム決め、モデル（原点が付け根、−Y へ長さ 1）を乗せている。動きは骨が担うので、関節の位置（Shoulder / Hip / 長さ / Fist Along）を先にモデルの関節へ合わせ、残った向きのずれだけを Model Adjust で直す。Show Bones で骨（黄の線・関節の十字）と部品の右（赤）・上（緑）・前（青）の軸を DebugDraw で出せる。
- **当たり判定**：手足のカプセルの中心・向き・長さはリグが毎フレーム骨から当てるので、インスペクターでは変えない。Collider 欄の Radius / Length Scale（全長 = 部品の長さ × これ）/ Shift（中心を先の方へずらす）で合わせる。本体の OBB も Half Extents / Offset をこの欄で持ち、プレハブより優先して毎フレーム当てる。どれも BossRig.json に保存する。判定の表示は Collision ウィンドウの Draw Colliders。
- 部位のカプセルの長さ（capsuleHeight）は、長さの調整値から毎フレーム合わせる。
- 古いプリミティブのプレハブ（boss_arm / boss_fist / boss_leg / boss_arm_debris）はもう使っていないが、ファイルは残してある。

---

## §8 組み込み（StagePlayScene）

- 初期化で EnemyRigPart / EnemyBeamPart / EnemyBallPart を作る。
- 更新は UpdateCombatAndSpecial の弾の更新の直前（`UpdateEnemyRigs`）。
- 被弾処理は敵弾の次にビーム、その次に球を見る。処理した攻撃は `consumeHit` でまとめて消す。
- 消す所（`ClearEnemyRigs`）は次のとおり。
  - Wave の掃除（シーク・やり直し・ボス戦の掃除）
  - フェーズの切り替え
  - 撃破の段取り
  - シーンの終わり
  - 死亡演出（ビーム・球だけ）
- シーンの保存から外す物：EnemyGuard・部品・球。

---

## §9 調整・確認が要る所

- **ポーズ中の調整**：時間が止まっている間（ビューポートの Pause・ポーズメニュー）も、部品の付け直しだけは毎フレーム行う（経過時間 0）。Rusher の Open All / Close All は開き具合もその場で変える。ボスの肘は経過時間 0 の時は遅らせずに IK の位置へ置く。

- **見た目の大きさ・蝶番・角度は仮の値**。ImGui の「Enemy Rig (27)」と、ボス戦の BossRig の欄で合わせる。
  - Turret：bodyScale / coreHeight
  - Rusher：頭骨・顎の hinge と pitch、外殻の球
  - CreateBall：ballOffset
  - ボス：腕の長さ・太さ・elbowPole・肩の位置
- **左右の取り違え**。cook は glTF の X を反転するので、ボスの右のモデルが体の左に付く可能性がある。その場合はプレハブ boss_*_l / boss_*_r の model.file を入れ替える。
- プレハブの大きさも仮の値。Carrier 5.0、Rusher のコア 1.4、Turret のコア 1.3、CreateBall 2.6、ボス本体 4.5。
- **最初の Turret が出た時に三角形のグリッドを作る分の一時停止**が出るか確認する。重ければ、谷のロード中に先に作る案がある（14_Optimization.md に追記する）。

---

## §10 質感の上書き（プレハブの "look"）

ステージの環境光は空の cubemap（IBL）で、PBR のシェーダーは `IBL × environmentCoefficient`（.mat の既定は 1.0）を足す。さらに Tripo の金属度の平均が高い物（コア 0.86・Carrier 0.62・Drone 0.67）は景色を映すだけになり、**どの敵も空の青に染まって元の色が出なかった**。テクスチャの cook（sRGB の二重変換）は確かめて無罪。

そこで自機の `StagePlay.json` の look と同じ考え方で、プレハブに "look" を足した。

| 項目 | 中身 |
|---|---|
| environmentCoefficient | 環境光（IBL）の強さ。1 で .mat のまま |
| overrideMaterial | true なら金属度・粗さを下の値に替える |
| metallic / roughness | 金属度・粗さ |
| colorScale | 色の倍率（敵の .mat の色は白なので、そのまま色になる） |

- 出た時に `GameScene::InstantiatePrefab` が当てる（`PrefabManager::ApplyLook`）。部品・ボスの破片も同じ道を通る。
- ImGui「Enemy Rig (27)」→ Look で、敵のモデルのプレハブを選んで調整すると、出ている敵にその場で当たる。Save Look / Save All Looks はファイルの "look" だけを書き換える（他の項目は残す）。
- インスペクターの Save as Prefab は、同じ名前のプレハブの look を引き継ぐ（消さない）。
- 最初の値は、環境光 0.5、金属度は元の値で上限 0.25、粗さは元の値で下限 0.35。見ながら合わせる。
- ボスの予兆の点滅は、最初の点滅の時の色を元の色として覚える。ボス戦中に Color Scale を変えると点滅で戻るので、ボスの色は出し直して確かめる。

---

## §11 敵の通常弾（赤黒・球状の電撃）

2026-12-05。敵の通常弾（プレハブ EnemyBullet）の本体は見えない Primitive で、見た目は trail スロットの **EnemyBulletTrail** が弾に付いて動く。これをビームと同じ赤黒に作り直した。EnemyBullet はボスの弾（Ranged / Spread / RadialBurst / Slam の衝撃波）も使うので、ボスの弾も同じ見た目になる。

- Red Halo（加算の丸・1.6）→ Black Core（通常ブレンドの黒い丸・0.75）。
- 電撃：Lightning を黒（通常・幅 0.07）と赤（加算・幅 0.04）で 10 本ずつ。球の表面の 2 点（中心から 0.5）を結ぶ短い雷（世代 3・ずれ 35%）で、出るたびに全軸ランダムの向き＋ Y 軸まわりに 9 rad/秒で回る。1 秒に 10 回、0.12 秒ずつ光る（赤は黒の 0.05 秒後）。
- 尾：Red Tail（加算・幅 0.9→0）の上に Dark Tail（黒・幅 0.45→0）。
- ブルームは全部切った（最後に足されて黒を赤くするため。§4.2）。
- エフェクトの JSON を外から書き換えた時は、一時ファイルに書いてから置き換える（フォルダの更新時刻が進み、起動中のゲームが読み直す。上書きだけだと Windows ではフォルダの時刻が変わらず読み直されない）。

---

## §12 Hover（テレポートで現れる）

2026-12-05。モデルを Hover.glb に差し替え（prep_enemies.py の Hover 行・中心を原点、HoverEnemy.json の拡大 2.2、look は環境光 0.5・金属度 0.25・粗さ 0.35）。

- 飛んで来ずに停止点へテレポートして現れる。プレハブの movement に `"teleport": true`（インスペクターの Hover Teleport）。他の ScreenHover の敵は今までどおり飛んで来る。
  - 受け渡し：PrefabDef::hoverTeleport → MovementParams → RailStagePart → EnemyWaveParams → EnemyContext::hoverTeleport → HoverStationCommand。
- 現れる時に effects スロット `"spawn"` のエフェクト **TeleportGlitch**（0.55 秒）を出し、敵に付いて行かせる。黒・赤・暗い赤の四角（46 個）と細い横の帯（14 本）が 0.03〜0.09 秒ずつ点いては消える。赤を先、黒を後に描く。ブルームは赤の一部だけ弱く。
- エフェクトの長さの間は出現中で、予兆も撃つのもしない。停止時間（hoverHoldDuration）は出現が終わってから数える。
- モデル側のブロックノイズ：ディゾルブの種類 7（kDissolveBlockScreen、Material.h の SetDissolveBlock／Dissolve.hlsli の DissolveBlockScreen）。画面を高さ blockHeight [px] の行に分け、行ごとに幅（高さの 1〜maxStretch 倍）とずれを変えた横長の四角ごとに乱数を引き、reveal より小さければモデル、reveal〜reveal+band なら黒・赤・暗い赤の四角（1 秒に 24 回色を選び直す）、それより上は消す。
  - 出現の長さ（＝spawn エフェクトの長さ）で reveal を 0 → 1 + band まで進める（四角 14px・横は最大 6 倍・band 0.35）。HoverStationCommand::ApplyAppearDissolve。
  - マテリアルはモデルのファイルごとに共有（ModelManager::FindModel）なので、エンジンに **1 体だけのディゾルブ** を足した：Object3DInstance::EditDissolveOverride（dissolve* の欄だけ使う）＋ SetDissolveOverrideEnabled。有効な間は描くたびに共有のマテリアルをそのインスタンス専用の CB へ写し、ディゾルブの欄だけ差し替えて ModelInstance::Draw / DrawBloomPass に渡す（引数 materialOverrides）。通常の描画・発光パス・反射に効く。
  - 1 体だけのディゾルブ中はアウトラインの ID を書かない。影はブロックノイズに対応していない（全身の影が出る）。
- EnemyController::TriggerRetreat で途中のコマンドを飛ばした時も、次の Update でそのコマンドの OnExit を呼ぶようにした（予兆・出現のディゾルブを残さない）。

## §13 攻撃の予兆（notice）

2026-12-05。シューティングで撃ってくる敵が、撃つ直前に effects スロット `"notice"` のエフェクト（notice.json・0.5 秒）を出す。Game/Enemy/Commands/AttackNotice.h。

- 使うコマンド：ShootAtPlayer・WanderInScreen（運び屋の子）・HoverStation・ThrowBall（CreateBall）。Turret（ビーム）・Rusher・ボスは対象外。
- スロットを足したプレハブ：drone・enemy・createball・HoverEnemy。スロットが空の敵は予兆なしで今までどおりの時刻に撃つ。
- 予兆の長さ＝エフェクトの totalDuration。k 回目の予兆は出現から k × 射撃間隔、撃つのはその予兆の長さ後（今までの射撃時刻が全部後ろへずれる）。予兆の長さは射撃間隔の 0.9 倍まで。
- 予兆は画面内にいる時だけ出す（出せない間はその回を取っておき、画面内に入った時に出す。溜まった回をまとめては出さない）。出した後に画面外へ出たらその回は撃たない。CreateBall は球を抱え直している間は予兆を出さない。
- 予兆は敵の中心に出すとモデルに埋まるので、敵の前方（rotate の +Z。撃つ敵は自機の方を向いているので自機側）へ当たり判定の半径＋0.3m 出した所に置く（AttackNotice::NoticePosition）。
- 予兆は敵に付いて行く。コマンドが終わる時（OnExit。TriggerRetreat で飛ばした時も次の Update で呼ぶ）は予兆を消す。
