"""まとまり special（E 必殺技）：Storm Lock と Shatterline の間の自機の姿勢。

鳴らすのは PlayerAnimPart（Resources/Json/Tuning/PlayerAnim/special.json）。
- Storm Lock：バリアで守られているので、堂々とした立ち姿勢（stormLock）。ロックオンの段で右手を左から右へゆっくり払って
  下ろし（stormLockLock）、そのまま立って溜める。放つ段は両腕を T ポーズから 45° 下げ、脚を閉じて左足を前に（stormLockFire）
- Shatterline：ビームで横なぎに撃つ（頭のあたりから出る）ので振りは付けず、全部の段で堂々とした立ち姿勢
（2026-11-30 ユーザー）

STG もボス戦（必殺技の間はボスの高さまで浮く）も同じ立ち姿勢なので、railClip / groundClip には分けない。
書き方は 25_PlayerAnimClips.md §3。
"""

# ----- 腕の向き（右側の書き方。右は −X が外、+X が体の内側＝左）-----
# 立ち姿勢：腕は体から少し離して下ろし、ひじはわずかに曲げる
STAND_ARMS = {"Arm": (-0.3, 0.02, -1.0), "ForeArm": (-0.14, -0.12, -1.0), "Hand": (-0.12, -0.15, -1.0)}
# 払い始め：右腕を肩の高さで左前へ伸ばす
SWEEP_LEFT_ARM = {"Arm": (0.35, -0.93, 0.05), "ForeArm": (0.42, -0.9, 0.05), "Hand": (0.48, -0.87, 0.05)}
# 払い終わり：右腕を肩の高さで右前へ伸ばす
SWEEP_RIGHT_ARM = {"Arm": (-0.85, -0.5, 0.05), "ForeArm": (-0.88, -0.46, 0.05), "Hand": (-0.9, -0.42, 0.05)}
# 放つ：T ポーズ（真横）から 45° 下げる
FIRE_ARMS = {"Arm": (-1.0, 0.0, -1.0), "ForeArm": (-1.0, 0.0, -1.0), "Hand": (-1.0, 0.0, -1.0)}

# ----- 上体 -----
# 胸を張り、頭を起こす（bend の負が後ろ）
CHEST_OUT = {"Spine": 1.0, "Spine1": -2.0, "Spine2": -3.0, "Neck": 2.0, "Head": 0.0}
# 払う向きへ胸を少し回す（+Z まわりが左）。首は逆へ戻して顔は正面
SWEEP_TWIST_DEG = 12.0
UP_AXIS = (0.0, 0.0, 1.0)


def sweep_twist(sign):
    """払う向きへ胸を回すひねりを作る

    Args:
        sign: 左へ回すなら 1、右へ回すなら −1
    Returns:
        rotate に渡す [(骨, 軸, 度), …]
    """
    return [("Spine1", UP_AXIS, SWEEP_TWIST_DEG * sign), ("Neck", UP_AXIS, -SWEEP_TWIST_DEG * sign)]


# ----- 手のひら（放つ姿勢）-----
# T ポーズの手のひらは下向き（rig_player_mech.py の HAND_REST_PALM_NORMAL）。放つ時は手のひらを前（−Y）へ向ける
REST_PALM_NORMAL = (0.0, 0.0, -1.0)
PALM_FORWARD = (0.0, -1.0, 0.0)
# 手のひらの向きが腕の軸とほぼ平行の時は回さない（長さの 2 乗）
PALM_PARALLEL_EPS = 1e-6


def palms_forward(arm, rig, phase):
    """両手の手のひらを前へ向ける（前腕を手の軸のまわりにひねる。手は一緒に回る）。pose_body の call に渡す

    Args:
        arm: アーマチュア
        rig: rig_player_mech のモジュール
        phase: ループの位置（使わない）
    """
    from mathutils import Quaternion, Vector
    for side in ("Right", "Left"):
        hand = arm.pose.bones[rig.MX + side + "Hand"]
        axis = (hand.tail - hand.head).normalized()
        # 今の手のひらの向き＝基本の姿勢からの回転を、基本の手のひらの向きに掛ける
        turn = hand.matrix.to_3x3() @ hand.bone.matrix_local.to_3x3().inverted()
        normal = turn @ Vector(REST_PALM_NORMAL)
        target = Vector(PALM_FORWARD)
        # 手の軸に垂直な面へ落として、軸まわりの角度を測る
        normal = normal - axis * normal.dot(axis)
        target = target - axis * target.dot(axis)
        if normal.length_squared < PALM_PARALLEL_EPS or target.length_squared < PALM_PARALLEL_EPS:
            continue
        normal.normalize()
        target.normalize()
        angle = normal.angle(target)
        if normal.cross(target).dot(axis) < 0.0:
            angle = -angle
        rig.rotate_pose_bone(arm, rig.MX + side + "ForeArm", Quaternion(axis, angle))


# ----- 脚（立ち姿勢・放つ姿勢で共通）-----
# 両脚を閉じ、左足を前・右足を後ろへ。正面から見て軽く重なるよう、どちらも体の中心へ寄せる
# （右側の書き方なので +X が内側。左は x を反転して使うので、同じ +X でどちらも内側へ寄る）
FIRE_LEGS = {
    "ik": False,
    "Right": {"UpLeg": (0.15, 0.12, -1.0), "Leg": (0.1, 0.1, -1.0), "Foot": (0.0, -1.0, -0.55)},
    "Left": {"UpLeg": (0.15, -0.14, -1.0), "Leg": (0.1, -0.08, -1.0), "Foot": (0.0, -1.0, -0.55)},
}

POSES = {
    # 堂々とした立ち姿勢（Storm Lock のバリア・終わり、Shatterline の全部の段）。わずかに上下するだけ
    "SpecialStandPose": {
        "base": "Stand",
        "hips": {"offset": (0.0, 0.0, -0.02), "lean": 0.0},
        "bend": CHEST_OUT,
        "arms": STAND_ARMS,
        # 脚は放つ姿勢と同じ（閉じて左足を前。2026-11-30 ユーザー）
        "legs": FIRE_LEGS,
        "ground": True,
        "sway": {"spine": 0.4, "hips_z": 0.003},
    },
    # Storm Lock のロックオン：右手を左前へ上げる（払い始め）
    "StormLockSweepLeft": {
        "base": "SpecialStandPose",
        "rotate": sweep_twist(1.0),
        "arms": {"Right": SWEEP_LEFT_ARM, "Left": STAND_ARMS},
        "sway": {},
    },
    # Storm Lock のロックオン：右手を右前へ払い切る
    "StormLockSweepRight": {
        "base": "SpecialStandPose",
        "rotate": sweep_twist(-1.0),
        "arms": {"Right": SWEEP_RIGHT_ARM, "Left": STAND_ARMS},
        "sway": {},
    },
    # Storm Lock を放つ：両腕を T ポーズから 45° 下げ、脚を閉じて左足を前に
    "StormLockFirePose": {
        "base": "SpecialStandPose",
        "arms": FIRE_ARMS,
        "call": palms_forward,
        "sway": {},
    },
}

# ロックオンの払い（秒）：手を上げる → 左から右へゆっくり払う → 下ろす。
# ロックオン（最短 0.5 秒）とチャージ（1.5 秒）を合わせた最短 2.0 秒に収める。最後は立ち姿勢で止まって溜める
SWEEP_RAISE_END = 0.4
SWEEP_END = 1.6
SWEEP_DURATION = 2.0
# 放つ姿勢へ移る時間（秒）。発射の段に入った瞬間から
FIRE_REACH = 0.2
FIRE_DURATION = 0.6

CLIPS = {
    # 立ち姿勢のループ（stormLock / shatterlineCharge / shatterlineSlash / shatterlineRecover）
    "SpecialStand": {"duration": 2.0, "pose": "SpecialStandPose"},
    # ロックオンの払い（1 回きり。最後のコマで止まる）
    "StormLockSweep": {"duration": SWEEP_DURATION, "keys": [
        (0.0, "SpecialStandPose"), (SWEEP_RAISE_END, "StormLockSweepLeft"),
        (SWEEP_END, "StormLockSweepRight"), (SWEEP_DURATION, "SpecialStandPose")]},
    # 放つ（1 回きり。最後のコマで止まる）
    "StormLockFire": {"duration": FIRE_DURATION, "keys": [
        (0.0, "SpecialStandPose"), (FIRE_REACH, "StormLockFirePose"), (FIRE_DURATION, "StormLockFirePose")]},
}
