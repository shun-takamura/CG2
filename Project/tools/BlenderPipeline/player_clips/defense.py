"""まとまり defense（D 被弾・回復・盾）：被弾（STG・地上）、回復、盾を構える。

鳴らすのは PlayerAnimPart（Resources/Json/Tuning/PlayerAnim/defense.json の railHit / groundHit / heal / shieldGuard）。
STG と地上で脚の形が違う（1 本のクリップが体全体を書く）ので、どれも ...Rail / ...Ground の 2 本を作り、
heal と shieldGuard は defense.json の railClip / groundClip で分ける（railHit / groundHit は状態が別）。
書き方は 25_PlayerAnimClips.md §3。

2026-11-30 ユーザー決定：
- 被弾＝後ろへのけぞる（胸を打たれたように上体が反り、頭がはねて腕が開く → 戻る）。短く（無敵の点滅 1 秒と重なる）
- 回復＝左手を胸に当て、うつむいて力を溜める → 戻る（腕を開いて振り払う動きは要らない。胸に手を当てる時間を長めに。
  2026-11-30 ユーザー）。分身カウンターの左方向で序盤をスロー再生する
- 盾＝LB / 左 Shift を押している間構える（STG とボス戦の両方。撃てない・移動が遅い）。左腕の盾を胸の前に立てる

左腕の位置は A（melee.py）の melee_arms（胸の水平の向きから見た手首の位置で腕の IK）を借りる。
"""

import importlib

_melee = importlib.import_module("player_clips.melee")
melee_arms = _melee.melee_arms

# 元の姿勢：STG は B の RailStand、地上は bossIdle が鳴らす BossStandIdle（move.py）
RAIL_BASE = "RailStand"
GROUND_BASE = "BossStandIdle"

# 背骨の前後の曲げ（正＝前へ）
# のけぞり：胸から上を後ろへ反らせ、頭は大きくはねる
BEND_HIT = {"Spine": -6.0, "Spine1": -12.0, "Spine2": -12.0, "Neck": -14.0, "Head": -16.0}
# 回復の溜め：背中を丸めてうつむく
BEND_HEAL_GATHER = {"Spine": 6.0, "Spine1": 10.0, "Spine2": 8.0, "Neck": 12.0, "Head": 10.0}
# 盾の構え：背中を少し丸めて盾の後ろに隠れ、顔は前を見る
BEND_GUARD = {"Spine": 5.0, "Spine1": 6.0, "Spine2": 4.0, "Neck": -8.0, "Head": -6.0}

# ----- 腕の向き（右側の書き方。右は −X が外・−Y が前）-----
# のけぞり：両腕が体の横から後ろへ開く
ARM_HIT = {"Arm": (-0.75, 0.35, -0.55), "ForeArm": (-0.55, 0.25, -0.5), "Hand": (-0.5, 0.2, -0.6)}
# 回復の溜め（右腕）：体の横で拳を握るように少し曲げて下げる
RIGHT_HEAL_GATHER = {"Arm": (-0.2, -0.05, -1.0), "ForeArm": (0.05, -0.6, -0.8), "Hand": (0.05, -0.6, -0.8)}
# 盾の構え（右腕＝銃）：腰の横に引いて銃口を斜め前の下へ（撃てない間の構え）
RIGHT_GUARD = {"Arm": (-0.25, 0.05, -1.0), "ForeArm": (0.05, -1.0, -0.35), "Hand": (0.05, -1.0, -0.45)}
# 左腕はどの姿勢もいったん元の姿勢の腕に近い向きで置き、左腕を動かす姿勢は call の IK で上書きする
LEFT_REST = {"Arm": (-0.22, -0.05, -1.0), "ForeArm": (-0.05, -0.4, -1.0)}

# 左手首の位置（左肩から、胸の水平の向きで見て +X＝左・−Y＝前・+Z＝上 [m]）と、ひじを出す向き
# 回復の溜め：左手を胸の真ん中に当てる
LEFT_HAND_ON_CHEST = {"wrist": (-0.15, -0.14, -0.16), "elbow": (1.0, 0.0, -0.6), "palm": (0.0, 1.0, 0.0)}
# 盾の構え：盾を胸の前に立てる（Y1 の突進の SHIELD_FRONT より体に引き付ける）
SHIELD_RAISED = {"wrist": (-0.1, -0.3, 0.0), "elbow": (1.0, 0.0, -0.6), "palm": (0.0, 1.0, 0.0)}

# 盾の構えの上体のひねり：左肩を前へ入れる [度]（Z まわり、負で右回り＝左肩が前）
GUARD_TWIST = [("Spine", (0.0, 0.0, 1.0), -6.0), ("Spine1", (0.0, 0.0, 1.0), -10.0)]

# 地上：のけぞる時・構える時は腰を落とす [m]
GROUND_HIT_HIPS = {"offset": (0.0, 0.04, -0.07), "lean": -6.0}
GROUND_GUARD_HIPS = {"offset": (0.0, 0.02, -0.09), "lean": 8.0}
GROUND_HEAL_HIPS = {"offset": (0.0, 0.0, -0.06), "lean": 4.0}
# 地上の盾の構えの足：左足を前へ出して踏んばる（A の近接の構えの置き方）
GUARD_FEET = _melee.MELEE_STANCE

# STG：のけぞりは体ごと後ろへ起こす（RailStand の前傾 10° を、この角度まで）[度]
RAIL_HIT_TILT = -2.0

# クリップの長さ [秒] とキーの時刻（長さに対する割合）
HIT_DURATION = 0.35
HIT_KEY_PEAK = 0.2           # のけぞりきる（打たれた瞬間に速く反る）
HEAL_DURATION = 0.9
HEAL_KEY_GATHER = 0.28       # 胸に手を当てて溜める
HEAL_KEY_GATHER_END = 0.72   # 溜め終わり（ここから元へ戻る）
GUARD_LOOP = 2.0             # 盾の構えのループ（小さく揺れる）
GUARD_SWAY = {"spine": 0.6, "hips_z": 0.006}


def _arms(right, left):
    """左右別の腕の向き（arms の項目）"""
    return {"Right": right, "Left": left}


POSES = {
    # ---- 被弾：のけぞる ----
    "HitRailPeak": {
        "base": RAIL_BASE, "sway": {}, "tilt": RAIL_HIT_TILT,
        "bend": BEND_HIT, "arms": _arms(ARM_HIT, ARM_HIT),
    },
    "HitGroundPeak": {
        "base": GROUND_BASE, "hips": GROUND_HIT_HIPS,
        "bend": BEND_HIT, "arms": _arms(ARM_HIT, ARM_HIT),
    },

    # ---- 回復：胸に手を当てて溜める → 戻る ----
    "HealRailGather": {
        "base": RAIL_BASE, "sway": {},
        "bend": BEND_HEAL_GATHER, "arms": _arms(RIGHT_HEAL_GATHER, LEFT_REST),
        "call": melee_arms(left=LEFT_HAND_ON_CHEST, look=False),
    },
    "HealGroundGather": {
        "base": GROUND_BASE, "hips": GROUND_HEAL_HIPS,
        "bend": BEND_HEAL_GATHER, "arms": _arms(RIGHT_HEAL_GATHER, LEFT_REST),
        "call": melee_arms(left=LEFT_HAND_ON_CHEST, look=False),
    },

    # ---- 盾を構える（ループ）----
    "ShieldGuardRailPose": {
        "base": RAIL_BASE, "sway": GUARD_SWAY,
        "bend": BEND_GUARD, "rotate": GUARD_TWIST, "arms": _arms(RIGHT_GUARD, LEFT_REST),
        "call": melee_arms(left=SHIELD_RAISED, look=True),
    },
    "ShieldGuardGroundPose": {
        "base": GROUND_BASE, "sway": GUARD_SWAY, "hips": GROUND_GUARD_HIPS,
        "bend": BEND_GUARD, "rotate": GUARD_TWIST, "arms": _arms(RIGHT_GUARD, LEFT_REST),
        "call": melee_arms(left=SHIELD_RAISED, look=True, feet=GUARD_FEET),
    },
}


def _hit_keys(base, peak):
    """被弾：打たれた瞬間に速く反り（等速で入る）、ゆっくり元へ戻る"""
    return {"duration": HIT_DURATION,
            "keys": [(0.0, base), (HIT_DURATION * HIT_KEY_PEAK, peak, "linear"), (HIT_DURATION, base)]}


def _heal_keys(base, gather):
    """回復：胸に手を当てて溜める → しばらく溜めたまま → 元へ戻る"""
    return {"duration": HEAL_DURATION,
            "keys": [(0.0, base), (HEAL_DURATION * HEAL_KEY_GATHER, gather),
                     (HEAL_DURATION * HEAL_KEY_GATHER_END, gather), (HEAL_DURATION, base)]}


CLIPS = {
    "HitRail": _hit_keys(RAIL_BASE, "HitRailPeak"),
    "HitGround": _hit_keys(GROUND_BASE, "HitGroundPeak"),
    "HealRail": _heal_keys(RAIL_BASE, "HealRailGather"),
    "HealGround": _heal_keys(GROUND_BASE, "HealGroundGather"),
    "ShieldGuardRail": {"duration": GUARD_LOOP, "pose": "ShieldGuardRailPose"},
    "ShieldGuardGround": {"duration": GUARD_LOOP, "pose": "ShieldGuardGroundPose"},
}
