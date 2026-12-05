"""Releaseビルド成果物をzip化する配布パッケージングツール

Visual Studio の Release 構成のビルドイベントから呼び出される想定。
作業ディレクトリは $(ProjectDir) (= Project/) であること。
先に CookAssets（vcxproj）で collect_used_assets.py と配布用の pack（Assets_Release.pack）が作られている前提。

使い方（コマンドライン）:
    python tools/Python/package_release.py

zip 名は日付と時刻で管理（例: CG2_2026-05-04_15-32-45.zip）。
展開すると exe とフォルダだけが見える構成にする（ラッパーフォルダ無し）:
    CG2_0_1.exe
    bin/                           ← DLL（main.cpp が SetDllDirectory で探し先に足す。exe は遅延読み込み）
    Resources/Assets.pack          ← 使っているアセットだけを集約（Framework.cpp の pack の候補の先頭）
    Resources/CompiledShaders/     ← 事前コンパイル済み .cso（.hlsl は同梱しない）
    Resources/Json/                ← 使っていないエフェクトは除く
    Resources/Sounds/  Resources/Movies/  ← 使っている物だけ

Windows の「すべて展開」は zip ファイル名と同じ名前のフォルダを自動で作って
そこに中身を展開する。zip をリネームすれば展開後フォルダ名もそれに追従する。
"""

from __future__ import annotations

import argparse
import datetime
import sys
import zipfile
from pathlib import Path

# Project ルートからの相対パス（$(ProjectDir) で起動される）
RELEASE_DIR = Path("../Generated/Output/Release")
RESOURCES_DIR = Path("Resources")
PACK_FILE = Path("../Generated/Assets_Release.pack")  # CookAssets が Release の時だけ作る配布用の pack
USED_LIST = Path("../Generated/UsedAssets.txt")       # collect_used_assets.py の一覧
OUTPUT_DIR = RELEASE_DIR / "Distribution"            # Release内の専用サブフォルダに出力

# zip の一番上に置く exe（ビルドの出力フォルダにある他の exe はツールなので入れない）
EXE_NAME = "CG2_0_1.exe"

# bin/ にまとめる DLL。dxil / dstoragecore は dxcompiler / dstorage が実行中に読むので同じフォルダに置く
DLL_NAMES = ["dxcompiler.dll", "dxil.dll", "dstorage.dll", "dstoragecore.dll"]
DLL_ARC_DIR = "bin"

# zip の中の pack の置き場所（Framework.cpp の pack の候補 "Resources/Assets.pack" と合わせる）
PACK_ARCNAME = "Resources/Assets.pack"

# フォルダごと全部入れる（シェーダは使っている物だけがコンパイルされている）
FS_INCLUDE_ALL_DIRS = [
    RESOURCES_DIR / "CompiledShaders",  # 事前コンパイル済みシェーダ。.hlsl（Resources/Shaders）は配布物に含めない
]

# pack に入っていない (= 実行時に FS から直接読む) ディレクトリ群。
# collect_used_assets.py の一覧にある物だけを Resources/... の形で入れる
FS_INCLUDE_USED_DIRS = [
    RESOURCES_DIR / "Json",     # シーン/プリファブ/チューニング/キーコンフィグ等（使っていないエフェクトは除く）
    RESOURCES_DIR / "Sounds",   # MediaFoundation が URL で直接読む .wav / .mp3
    RESOURCES_DIR / "Movies",   # タイトルの放置デモの .mp4（MoviePlayer が MediaFoundation で直接読む）
]

BYTES_PER_MB = 1024 * 1024


def read_used_list(list_path: Path) -> set[str]:
    """collect_used_assets.py の一覧を小文字で返す"""
    lines = list_path.read_text(encoding="utf-8").splitlines()
    return {line.strip().lower() for line in lines if line.strip()}


def collect_fs_files(used: set[str], resources_root: Path) -> list[Path]:
    """FS から直接読むファイルを集める（全部入れるフォルダ＋一覧にある物）"""
    project_root = resources_root.parent
    files: list[Path] = []
    for d in FS_INCLUDE_ALL_DIRS:
        d = d.resolve()
        if d.exists():
            files.extend(f for f in d.rglob("*") if f.is_file())
    for d in FS_INCLUDE_USED_DIRS:
        d = d.resolve()
        if not d.exists():
            continue
        for f in d.rglob("*"):
            if f.is_file() and f.relative_to(project_root).as_posix().lower() in used:
                files.append(f)
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Releaseビルド成果物をzip化")
    parser.add_argument("--silent", action="store_true",
                        help="ログ出力を最小限に")
    args = parser.parse_args()

    release_dir = RELEASE_DIR.resolve()
    resources_root = RESOURCES_DIR.resolve()
    pack_file = PACK_FILE.resolve()
    used_list = USED_LIST.resolve()
    output_dir = OUTPUT_DIR.resolve()

    if not release_dir.exists():
        print(f"[ERROR] Release ディレクトリが見つかりません: {release_dir}", file=sys.stderr)
        return 1

    exe_file = release_dir / EXE_NAME
    if not exe_file.exists():
        print(f"[ERROR] {EXE_NAME} が見つかりません: {exe_file}", file=sys.stderr)
        return 1

    dll_files = [release_dir / name for name in DLL_NAMES]
    missing_dlls = [f.name for f in dll_files if not f.exists()]
    if missing_dlls:
        print(f"[ERROR] DLL が見つかりません: {', '.join(missing_dlls)}（{release_dir}）", file=sys.stderr)
        return 1

    if not pack_file.exists():
        print(f"[ERROR] {PACK_FILE} が見つかりません。Release でビルドしてください（CookAssets が作る）。",
              file=sys.stderr)
        return 1

    if not used_list.exists():
        print(f"[ERROR] {USED_LIST} が見つかりません。collect_used_assets.py を実行してください。",
              file=sys.stderr)
        return 1

    # 日付と時刻でタイムスタンプを作る（Windowsで使えるようコロンは使わない）
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    zip_name = f"CG2_{timestamp}.zip"
    zip_path = output_dir / zip_name

    fs_files = collect_fs_files(read_used_list(used_list), resources_root)

    output_dir.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()

    pack_size_mb = pack_file.stat().st_size / BYTES_PER_MB
    if not args.silent:
        print(f"[PACKAGE] {zip_path}")
        print(f"  timestamp: {timestamp}")
        print(f"  exe:       {EXE_NAME}")
        print(f"  {DLL_ARC_DIR}/:      {len(dll_files)} 件")
        print(f"  fs:        {len(fs_files)} 件 (Resources/{{CompiledShaders,Json,Sounds,Movies}} 配下)")
        print(f"  pack:      {pack_file.name} → {PACK_ARCNAME} ({pack_size_mb:.2f} MB)")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # exe は一番上に 1 つだけ
        zf.write(exe_file, arcname=EXE_NAME)
        if not args.silent:
            print(f"  + {EXE_NAME}")

        # DLL は bin/ にまとめる
        for f in dll_files:
            arcname = f"{DLL_ARC_DIR}/{f.name}"
            zf.write(f, arcname=arcname)
            if not args.silent:
                print(f"  + {arcname}")

        # 配布用の pack は Resources/Assets.pack として入れる
        zf.write(pack_file, arcname=PACK_ARCNAME)
        if not args.silent:
            print(f"  + {PACK_ARCNAME}")

        # FS から直接読む物を "Resources/..." の形でそのまま入れる
        for f in fs_files:
            arcname = f.relative_to(resources_root.parent).as_posix()
            zf.write(f, arcname=arcname)
            if not args.silent:
                print(f"  + {arcname}")

    size_mb = zip_path.stat().st_size / BYTES_PER_MB
    print(f"[DONE] {zip_path.name} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
