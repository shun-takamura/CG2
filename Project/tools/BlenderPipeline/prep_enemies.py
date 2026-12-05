"""敵（Carrier / CreateBall / Turret / Rusher / 1 面のボス）の Tripo モデルを cook できる形にするスクリプト（27_EnemyModels.md §2）。

使い方（Project/ で実行）:
    blender -b --factory-startup -P tools/BlenderPipeline/prep_enemies.py
    blender -b --factory-startup -P tools/BlenderPipeline/prep_enemies.py -- Drone   （出力名を並べるとそれだけ）

Assets/Models/Enemy/<フォルダ>/*.glb（どれもメッシュ 1・マテリアル 1・画像 3 枚、高さか幅が 1m に正規化済み）を読み、
  - 原点を「付け根」へ移す（下の PARTS の pivot。関節で回す部品は関節、乗せる部品は接地面、それ以外は包む箱の中心）
  - 腕・脚は右だけなので、X を反転した左を作る（面の向きも直す）
  - 金属度・粗さのテクスチャを係数（中央値）に置き換える（エンジンはこのテクスチャを読まない。prep_shields.py と同じ）
  - 色と法線のテクスチャを PNG で書き出す（cook は PNG だけを DDS にする）
して <出力フォルダ>/Export/<名前>.gltf に書き出す。その後 `python tools/Python/cook_assets.py --only Models/Enemy` で Resources へ。

座標：cook は glTF の X だけを反転するので、エンジンでは正面（目のある側）が +Z、上が +Y。
パーツどうしの大きさの比はモデルに残っていない（1 個ずつ 1m に正規化されている）ので、組み立ての大きさ・位置は
Resources/Json/Tuning/EnemyRig.json で合わせる。
"""

import json
import struct
import sys
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

LOG = "[prep_enemies]"
ROOT = Path("Assets/Models/Enemy")

# 付け根の決め方
#   "center"  : 包む箱の中心
#   "bottom"  : 包む箱の底面の中心（地面・壁に付ける物）
#   "top"     : 包む箱の上面の中心（肩・肘・股で吊る物。部品はそこから -Y へ伸びる）
#   (x, y, z) : glTF 座標（Y 上・+Z 正面）で直接指定（顎・頭骨の蝶番。頂点の断面から割り出した値）
# mirror=True なら、名前の末尾 R を L に替えた左も作る
PARTS = [
    # (読むファイル, 出力フォルダ, 出力名, 付け根, 左も作るか)
    ("Carrier/Currier.glb",                 "Carrier",    "Carrier",        "center", False),
    ("Drone/Drone.glb",                     "Drone",      "Drone",          "center", False),
    ("Hover/Hover.glb",                     "Hover",      "Hover",          "center", False),
    ("CreateBall/BattleBall_Body.glb",      "CreateBall", "CreateBallBody", "center", False),
    ("CreateBall/BattleBall_Ball.glb",      "CreateBall", "CreateBallBall", "center", False),
    ("Turret/Turret_Body.glb",              "Turret",     "TurretBody",     "bottom", False),
    # Turret_Core.glb と Rusher_Core.glb は同じモデルなので 1 つだけ書き出して共有する
    ("Turret/Turret_Core.glb",              "Core",       "EnemyCore",      "center", False),
    # 頭骨は後ろ下の端、顎は後ろ上の丸い関節（z=-0.45 の断面で y が 0.61〜0.91）を蝶番にする
    ("Rusher/Rusher_Upper.glb",             "Rusher",     "RusherSkull",    (0.0, 0.15, -0.42), False),
    ("Rusher/Rusher_Under.glb",             "Rusher",     "RusherJaw",      (0.0, 0.80, -0.45), False),
    ("FirstBoss/FirstBoss_Body.glb",        "FirstBoss",  "BossBody",       "center", False),
    ("FirstBoss/FirstBoss_RightUpperArm.glb", "FirstBoss", "BossUpperArmR", "top",    True),
    ("FirstBoss/FirstBoss_RightForeArm.glb",  "FirstBoss", "BossForeArmR",  "top",    True),
    ("FirstBoss/FirstBoss_RightLeg.glb",      "FirstBoss", "BossLegR",      "top",    True),
]


def log(msg):
    print(f"{LOG} {msg}")


def image_pixels(img):
    px = np.empty(img.size[0] * img.size[1] * img.channels, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(img.size[1], img.size[0], img.channels)


def tex_node_into(mat, socket_name):
    """BSDF の入力へつながる画像ノード（間の Separate Color / Normal Map をたどる）"""
    nodes = mat.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    link = bsdf.inputs[socket_name].links[0] if bsdf.inputs[socket_name].links else None
    node = link.from_node if link else None
    while node is not None and node.type != "TEX_IMAGE":
        ins = [i for i in node.inputs if i.links]
        node = ins[0].links[0].from_node if ins else None
    return bsdf, node


def gltf_to_blender(p):
    """glTF（Y 上・+Z 正面）の点を Blender（Z 上・-Y 正面）へ"""
    return Vector((p[0], -p[2], p[1]))


def import_part(file, name, pivot):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / file))
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == "MESH")
    # 読み込んだノードの変換を頂点へ焼いてから親子を外す
    world = mesh.matrix_world.copy()
    for o in new:
        if o is not mesh:
            bpy.data.objects.remove(o)
    mesh.data.transform(world)
    mesh.matrix_world = Matrix.Identity(4)
    mesh.name = mesh.data.name = name

    vs = [v.co for v in mesh.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    center = (lo + hi) * 0.5
    if pivot == "center":
        origin = center
    elif pivot == "bottom":
        origin = Vector((center.x, center.y, lo.z))
    elif pivot == "top":
        origin = Vector((center.x, center.y, hi.z))
    else:
        origin = gltf_to_blender(pivot)
    mesh.data.transform(Matrix.Translation(-origin))
    log(f"{name}: size={tuple(round(c, 3) for c in (hi - lo))} origin={tuple(round(c, 3) for c in origin)}")
    return mesh


def prepare_material(obj, name):
    mat = obj.data.materials[0]
    mat.name = name
    bsdf, base = tex_node_into(mat, "Base Color")
    _, normal = tex_node_into(mat, "Normal")
    _, mr = tex_node_into(mat, "Roughness")
    base.image.name = f"{name}_BaseColor"
    normal.image.name = f"{name}_NormalMap"
    px = image_pixels(mr.image)
    used = (px[..., 1] > 0.01) | (px[..., 2] > 0.01)
    rough = round(float(np.median(px[..., 1][used])), 3)
    metal = round(float(np.median(px[..., 2][used])), 3)
    for sock in ("Metallic", "Roughness"):
        for l in list(bsdf.inputs[sock].links):
            mat.node_tree.links.remove(l)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    img = mr.image
    for n in [n for n in mat.node_tree.nodes if n.type in ("SEPARATE_COLOR", "SEPRGB") or n == mr]:
        mat.node_tree.nodes.remove(n)
    bpy.data.images.remove(img)
    log(f"{name}: metallic={metal} roughness={rough}")
    return {"base": base.image, "normal": normal.image}


def write_png(path, px):
    """8bit RGB の PNG を書く（glb に埋め込まれた画像は Image.save() だと元の JPEG のまま書かれるため、ピクセルから書く）"""
    rgb = (np.clip(px[::-1, :, :3], 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    h, w, _ = rgb.shape
    raw = b"".join(bytes(1) + rgb[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    path.write_bytes(bytes.fromhex("89504e470d0a1a0a") + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def save_textures_as_png(info, out_dir):
    for key in ("base", "normal"):
        img = info[key]
        name = img.name
        path = (out_dir / f"{name}.png").resolve()
        write_png(path, image_pixels(img))
        new = bpy.data.images.load(str(path))
        new.colorspace_settings.name = img.colorspace_settings.name
        for mat in bpy.data.materials:
            if mat.node_tree:
                for n in mat.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image == img:
                        n.image = new
        bpy.data.images.remove(img)
        new.name = name
        log(f"texture {path}")


def flip_texcoord_v(gltf_path):
    """cook は glTF の V を必ず反転するが、Blender の glTF の UV はすでに左上が原点なので、反転の逆を書いておく"""
    gltf = json.loads(gltf_path.read_text(encoding="utf-8"))
    accessor_ids = {prim["attributes"]["TEXCOORD_0"]
                    for mesh in gltf.get("meshes", []) for prim in mesh["primitives"]
                    if "TEXCOORD_0" in prim.get("attributes", {})}
    bin_path = gltf_path.parent / gltf["buffers"][0]["uri"]
    data = bytearray(bin_path.read_bytes())
    for ai in accessor_ids:
        acc = gltf["accessors"][ai]
        assert acc["componentType"] == 5126 and acc["type"] == "VEC2", acc
        view = gltf["bufferViews"][acc["bufferView"]]
        base = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", 8)
        for i in range(acc["count"]):
            o = base + i * stride + 4
            (v,) = struct.unpack_from("<f", data, o)
            struct.pack_into("<f", data, o, 1.0 - v)
        if "min" in acc and "max" in acc:
            acc["min"][1], acc["max"][1] = 1.0 - acc["max"][1], 1.0 - acc["min"][1]
    bin_path.write_bytes(bytes(data))
    gltf_path.write_text(json.dumps(gltf, indent=2), encoding="utf-8")


def export_object(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=str(path.resolve()), export_format="GLTF_SEPARATE", use_selection=True,
                              export_yup=True, export_apply=True, export_animations=False,
                              export_image_format="AUTO")
    flip_texcoord_v(path)
    log(f"exported {path}")


def make_mirror(obj, name):
    """X を反転した左を作る（同じマテリアル・テクスチャを使う。反転で裏返る面の向きも直す）"""
    left = obj.copy()
    left.data = obj.data.copy()
    left.name = left.data.name = name
    bpy.context.scene.collection.objects.link(left)
    left.data.transform(Matrix.Scale(-1.0, 4, Vector((1.0, 0.0, 0.0))))
    left.data.flip_normals()
    left.data.update()
    return left


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # "--" の後に出力名があれば、それだけ書き出す
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for file, folder, name, pivot, mirror in PARTS:
        if only and name not in only:
            continue
        obj = import_part(file, name, pivot)
        info = prepare_material(obj, name)
        out_dir = ROOT / folder / "Export"
        out_dir.mkdir(parents=True, exist_ok=True)
        save_textures_as_png(info, out_dir)
        export_object(obj, out_dir / f"{name}.gltf")
        if mirror:
            left_name = name[:-1] + "L"
            left = make_mirror(obj, left_name)
            export_object(left, out_dir / f"{left_name}.gltf")
            bpy.data.objects.remove(left)
        bpy.data.objects.remove(obj)


main()
