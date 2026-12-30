from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import types_catalog

SCRIPTS = Path(__file__).resolve().parent
TEMPLATE = SCRIPTS.parent / "assets" / "template.html"
SAMPLE = SCRIPTS.parents[2] / "examples" / "sample_minato.json"
RENDERER = SCRIPTS / "render_video.py"
PLACEHOLDER = "__KARUTE_DATA_JSON__"


def post_draft(share: dict) -> str:
    body = share["postText"].strip()
    seen = {s.lower() for s in re.findall(r"[#＃]([\wー]+)", body)}
    tags = []
    for tag in share["hashtags"]:
        name = tag.strip().lstrip("#＃").strip()
        if name and name.lower() not in seen:
            tags.append("#" + name)
            seen.add(name.lower())
    if tags:
        body += "\n\n" + " ".join(tags)
    if share.get("replyNote"):
        body += "\n\n【返信用メモ】\n" + share["replyNote"].strip()
    return body + "\n"


def render_html(data: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise ValueError("テンプレートのデータ挿入位置が不正です。")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
    payload = (payload.replace("</", r"<\/").replace("<!--", r"\u003c!--")
               .replace("\u2028", r"\u2028").replace("\u2029", r"\u2029"))
    return template.replace(PLACEHOLDER, payload)


def media_files(directory: Path, name: str) -> dict:
    paths = [directory / name, directory / "preview-grid.png",
             *(directory / "cards").glob("card-*.png")]
    files = {}
    for path in paths:
        if path.is_file():
            stat = path.stat()
            files[path] = (stat.st_mtime_ns, stat.st_size)
    return files


def render_video(source: Path, out: Path, name: str, required: bool) -> list[Path]:
    if not RENDERER.is_file():
        print("警告: render_video.py が見つからないため動画生成をスキップします。", file=sys.stderr)
        return []
    before = media_files(out, name)
    command = [sys.executable, "-B", "-X", "utf8", str(RENDERER), str(source),
               "--out-dir", str(out), "--mp4-name", name]
    if required:
        command.append("--require-video")
    try:
        result = subprocess.run(command, stdout=subprocess.DEVNULL, check=False)
    except OSError as exc:
        print(f"警告: 動画生成を開始できませんでした。{exc}", file=sys.stderr)
        return []
    files = sorted(p for p, stat in media_files(out, name).items() if stat[1] and before.get(p) != stat)
    if result.returncode or out / name not in files:
        print("警告: MP4 を生成できませんでした。HTML 内でも保存できます。", file=sys.stderr)
        return [p for p in files if p.suffix.lower() == ".png"]
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="AIカルテのHTML・投稿文・動画を作成します。")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("data", nargs="?", type=Path, metavar="data.json")
    source.add_argument("--sample", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path("dist"))
    parser.add_argument("--check", action="store_true", help="検証のみ")
    parser.add_argument("--forbidden", default="", help="追加の公開禁止語をカンマ区切りで指定")
    parser.add_argument("--json", action="store_true", help="出力パスをJSONで表示")
    video = parser.add_mutually_exclusive_group()
    video.add_argument("--no-video", action="store_true")
    video.add_argument("--require-video", action="store_true")
    args = parser.parse_args()
    path = SAMPLE if args.sample else args.data
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        errors = types_catalog.validate_karute_data(data)
        if isinstance(data, dict) and data.get("publicSafe") is True:
            errors.extend(types_catalog.check_public_safety(data, args.forbidden.split(",")))
        if isinstance(data, dict) and isinstance(data.get("period"), str):
            if re.search(r'[<>:"/\\|?*\x00-\x1f]', data["period"]):
                errors.append("period にファイル名で使用できない文字が含まれています。")
        if errors:
            for issue in errors:
                print(f"- {issue}", file=sys.stderr)
            return 1
        if args.check:
            print('{"valid": true}' if args.json else "検証 OK")
            return 0

        html = render_html(data)
        out = args.out_dir.resolve()
        out.mkdir(parents=True, exist_ok=True)
        base = "ai-karute-" + data["period"]
        report = out / (base + ".html")
        draft = out / "x-post.txt"
        report.write_text(html, encoding="utf-8")
        draft.write_text(post_draft(data["xShare"]), encoding="utf-8")
        files = [report, draft]
        movie = base + "-x.mp4"
        if not args.no_video:
            files.extend(render_video(path.resolve(), out, movie, args.require_video))
        if args.json:
            print(json.dumps({"files": list(map(str, files))}, ensure_ascii=False))
        else:
            print(*files, sep="\n")
        return int(args.require_video and out / movie not in files)
    except (OSError, ValueError, IndexError, TypeError) as exc:
        print(f"AIカルテを作成できませんでした。{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
