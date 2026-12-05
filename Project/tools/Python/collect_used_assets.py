"""ゲームとエンジンが実際に使っているアセットを集め、配布物に入れる物の一覧を作る

Release ビルドの CookAssets（vcxproj）から pack_assets.py の前に呼ばれる。
作業ディレクトリは Project/ であること。

使い方:
    python tools/Python/collect_used_assets.py

出力:
    ../Generated/UsedAssets.txt     配布物に入れる Resources/... のパス（1 行 1 件）。
                                    pack_assets.py --only-list と package_release.py が読む
    ../Generated/PackageReport.txt  外した物の一覧と、外したエフェクト・フォルダごとの容量

集め方:
    1. 起点 = C++ のソース（DirectXGame/）の文字列と、Resources/Json/ の JSON の文字列。
       ただしエフェクトの JSON（Resources/Json/Effects/）は起点にしない。エフェクトは "name" で呼ばれるので、
       名前がコード・エフェクト以外の JSON・使っているエフェクトのどれかに書かれている物だけを使っているとし、
       その JSON の文字列だけを起点に足す（使っていないエフェクトとそのテクスチャは入らない）
    2. ファイルのフルパス・ファイル名・拡張子を除いた名前のどれかが起点の文字列と同じなら使っている
    3. .mesh / .mat の中に書かれたパス（.mat / .skel / テクスチャ）と、.mesh と同じ名前の .anim をたどる
    4. tools/Python/package_keep.txt に書いたパス（ファイルかフォルダ）は必ず入れる

パスをコードで組み立てると（"Dir/" + name + ".dds" など）ここで拾えないことがあるので、
ゲーム側はフルパスの文字列で書く決まりにしている。
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

# Project/ からの相対パス
SOURCE_DIR = Path("DirectXGame")
RESOURCES_DIR = Path("Resources")
JSON_DIR = RESOURCES_DIR / "Json"
EFFECTS_DIR = JSON_DIR / "Effects"
KEEP_FILE = Path("tools/Python/package_keep.txt")
OUTPUT_LIST = Path("../Generated/UsedAssets.txt")
OUTPUT_REPORT = Path("../Generated/PackageReport.txt")

# 文字列を集める C++ のファイル
SOURCE_SUFFIXES = {".cpp", ".h", ".hpp"}

# 一覧の対象にしないフォルダ（シェーダは package_release.py がフォルダごと入れる）
SKIP_TOP_DIRS = {"Shaders", "CompiledShaders"}

# 中に別のアセットのパスが書かれているバイナリ（.mesh → .mat / .skel、.mat → テクスチャ）
BINARY_WITH_REFS = {".mesh", ".mat"}
BINARY_REF_PATTERN = re.compile(rb"Resources/[\x21-\x7e]+?\.(?:dds|mesh|mat|skel|anim|vol)")

# "..." の中身（C++ の L"..." もこれで拾える）
STRING_LITERAL = re.compile(r'"([^"\n]*)"')
# エフェクトの JSON の名前
EFFECT_NAME = re.compile(r'"name"\s*:\s*"([^"]*)"')

BYTES_PER_MB = 1024 * 1024
BYTES_PER_KB = 1024


def normalize(text: str) -> str:
    """パスの区切りを / にそろえて小文字にする（Windows はパスの大文字小文字を区別しない）"""
    return text.replace("\\\\", "/").replace("\\", "/").lower()


def strings_in(path: Path) -> set[str]:
    """ファイルの中の "..." の文字列をすべて返す（正規化済み）"""
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {normalize(s) for s in STRING_LITERAL.findall(text) if s}


def collect_source_strings() -> set[str]:
    """C++ のソースの文字列を集める"""
    tokens: set[str] = set()
    for p in SOURCE_DIR.rglob("*"):
        if p.is_file() and p.suffix.lower() in SOURCE_SUFFIXES:
            tokens |= strings_in(p)
    return tokens


def collect_json_strings() -> set[str]:
    """エフェクト以外の JSON の文字列を集める"""
    tokens: set[str] = set()
    for p in JSON_DIR.rglob("*.json"):
        if p.parent.resolve() == EFFECTS_DIR.resolve():
            continue
        tokens |= strings_in(p)
    return tokens


def resolve_effects(roots: set[str]) -> tuple[dict[Path, str], set[Path]]:
    """名前で呼ばれているエフェクトを決める

    Returns:
        (エフェクトの JSON → 名前, 使っているエフェクトの JSON)
    """
    names: dict[Path, str] = {}
    for p in sorted(EFFECTS_DIR.glob("*.json")):
        m = EFFECT_NAME.search(p.read_text(encoding="utf-8", errors="ignore"))
        # 名前が無い JSON は EffectManager が読み飛ばすので入れない
        if m:
            names[p] = m.group(1)

    used: set[Path] = set()
    known = set(roots)
    changed = True
    # エフェクトからエフェクトを呼ぶ場合もあるので、増えなくなるまでたどる
    while changed:
        changed = False
        for p, name in names.items():
            if p in used or name.lower() not in known:
                continue
            used.add(p)
            # 自分の名前は自分を呼んだことにしない
            known |= strings_in(p) - {name.lower()}
            changed = True
    return names, used


def read_keep_list() -> list[str]:
    """package_keep.txt の行（# から後はコメント）"""
    if not KEEP_FILE.exists():
        return []
    entries = []
    for line in KEEP_FILE.read_text(encoding="utf-8").splitlines():
        entry = line.split("#", 1)[0].strip()
        if entry:
            entries.append(normalize(entry).rstrip("/"))
    return entries


def follow_references(used: set[Path], all_files: dict[str, Path]) -> None:
    """.mesh / .mat に書かれたパスと、.mesh と同じ名前の .anim を used に足す"""
    queue = list(used)
    while queue:
        p = queue.pop()
        found: list[Path] = []
        if p.suffix.lower() in BINARY_WITH_REFS:
            for ref in BINARY_REF_PATTERN.findall(p.read_bytes()):
                target = all_files.get(normalize(ref.decode("ascii")))
                if target:
                    found.append(target)
        if p.suffix.lower() == ".mesh":
            # AnimatedMeshCache は .mesh と同じ名前の .anim を読む
            anim = all_files.get(normalize(p.with_suffix(".anim").as_posix()))
            if anim:
                found.append(anim)
        for f in found:
            if f not in used:
                used.add(f)
                queue.append(f)


def main() -> int:
    if not RESOURCES_DIR.exists():
        print("[ERROR] Resources が見つかりません。Project/ で実行してください。", file=sys.stderr)
        return 1

    roots = collect_source_strings() | collect_json_strings()
    effect_names, used_effects = resolve_effects(roots)
    for p in used_effects:
        roots |= strings_in(p)

    # 起点と比べる名前（フルパス・ファイル名・拡張子を除いた名前）
    root_names = {t.rsplit("/", 1)[-1] for t in roots}

    files = [p for p in RESOURCES_DIR.rglob("*")
             if p.is_file() and p.relative_to(RESOURCES_DIR).parts[0] not in SKIP_TOP_DIRS]
    all_files = {normalize(p.as_posix()): p for p in files}
    unused_effects = set(effect_names) - used_effects

    used: set[Path] = set()
    for p in files:
        # JSON は FS から直接読むので、使っていないエフェクト以外は全部入れる
        if p.suffix.lower() == ".json" and p.is_relative_to(JSON_DIR):
            if p not in unused_effects:
                used.add(p)
            continue
        key = normalize(p.as_posix())
        if key in roots or p.name.lower() in root_names or p.stem.lower() in root_names:
            used.add(p)

    keep = read_keep_list()
    unmatched_keep = []
    for entry in keep:
        matched = [p for k, p in all_files.items() if k == entry or k.startswith(entry + "/")]
        if not matched:
            unmatched_keep.append(entry)
        used.update(matched)

    follow_references(used, all_files)

    # 一覧（pack_assets.py / package_release.py が読む）
    OUTPUT_LIST.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_LIST.write_text("\n".join(sorted(p.as_posix() for p in used)) + "\n", encoding="utf-8")

    # 報告
    total = Counter()
    kept = Counter()
    for p in files:
        top = p.relative_to(RESOURCES_DIR).parts[0]
        total[top] += p.stat().st_size
        if p in used:
            kept[top] += p.stat().st_size
    excluded = sorted((p for p in files if p not in used), key=lambda p: p.as_posix())

    lines = ["# 配布物から外したアセット（collect_used_assets.py が作成）",
             "# 使っているのに外れていたら、パスをフルパスで書くか tools/Python/package_keep.txt に足す", ""]
    lines.append("## フォルダごとの容量（全部 → 入れる分）")
    for top in sorted(total):
        lines.append(f"{top:16s} {total[top] / BYTES_PER_MB:8.1f} MB → {kept[top] / BYTES_PER_MB:8.1f} MB")
    lines.append("")
    lines.append(f"## 外したエフェクト（{len(unused_effects)} 個。どこからも名前で呼ばれていない）")
    for p in sorted(unused_effects):
        lines.append(f"{effect_names[p]}  ({p.as_posix()})")
    if unmatched_keep:
        lines.append("")
        lines.append("## package_keep.txt に書いたが見つからなかった物")
        lines.extend(unmatched_keep)
    lines.append("")
    lines.append(f"## 外したファイル（{len(excluded)} 件）")
    for p in excluded:
        lines.append(f"{p.as_posix()}  {p.stat().st_size // BYTES_PER_KB} KB")
    OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    total_mb = sum(total.values()) / BYTES_PER_MB
    kept_mb = sum(kept.values()) / BYTES_PER_MB
    print(f"[collect] {len(used)}/{len(files)} 件を入れる（{total_mb:.1f} MB → {kept_mb:.1f} MB）、"
          f"外したエフェクト {len(unused_effects)} 個")
    print(f"[collect] 一覧: {OUTPUT_LIST.resolve()}")
    print(f"[collect] 報告: {OUTPUT_REPORT.resolve()}")
    for entry in unmatched_keep:
        print(f"[WARN] package_keep.txt の {entry} が見つからない", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
