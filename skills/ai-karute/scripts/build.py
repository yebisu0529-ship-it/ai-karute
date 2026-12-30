from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import types_catalog

SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
SAMPLE = SCRIPTS.parents[2] / "examples" / "sample_minato.json"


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


def escape_json_for_script(obj: object) -> str:
    payload = json.dumps(obj, ensure_ascii=False, allow_nan=False)
    return (payload.replace("</", r"<\/").replace("<!--", r"\u003c!--")
            .replace("\u2028", r"\u2028").replace("\u2029", r"\u2029"))


def render_html(kind: str, data: dict) -> str:
    template = (ASSETS / f"{kind}_template.html").read_text(encoding="utf-8")
    marker = f"__KARUTE_{kind.upper()}_JSON__"
    if template.count(marker) != 1:
        raise ValueError(f"{kind} テンプレートのデータ挿入位置が不正です。")
    return template.replace(marker, escape_json_for_script(data))


def render_media(script: str, options: list[str], outputs: list[Path]) -> list[Path]:
    renderer = SCRIPTS / script
    if not renderer.is_file():
        print(f"警告: {script} が見つかりません。", file=sys.stderr)
        return []

    def snapshot():
        paths = list(outputs)
        if script == "render_video.py":
            paths.extend((outputs[0].parent / "cards").glob("card-0[1-5]-*.png"))
        return {path: (path.stat().st_mtime_ns, path.stat().st_size)
                for path in paths if path.is_file()}

    before = snapshot()
    command = [sys.executable, "-B", "-X", "utf8", str(renderer), *options]
    try:
        result = subprocess.run(command, stdout=subprocess.DEVNULL, check=False)
    except OSError as exc:
        print(f"警告: {script} を開始できませんでした。{exc}", file=sys.stderr)
        return []
    files = [p for p, stat in snapshot().items() if stat[1] and before.get(p) != stat]
    if result.returncode or outputs[0] not in files:
        print(f"警告: {outputs[0].name} を生成できませんでした。", file=sys.stderr)
        return [p for p in files if p.suffix == ".png"]
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="本人用レポートとX公開用キットを別々に作成します。")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("data", nargs="?", type=Path, metavar="data.json")
    source.add_argument("--sample", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=Path("dist"))
    parser.add_argument("--check", action="store_true", help="検証のみ")
    parser.add_argument("--forbidden", default="", help="追加の公開禁止語をカンマ区切りで指定")
    parser.add_argument("--json", action="store_true", help="出力パスをJSONで表示")
    for kind in ("pdf", "video"):
        group = parser.add_mutually_exclusive_group()
        group.add_argument(f"--no-{kind}", action="store_true")
        group.add_argument(f"--require-{kind}", action="store_true")
    parser.add_argument("--scene-seconds", type=float, help="1シーンの秒数（動画ファイルのみ）")
    args = parser.parse_args()
    path = SAMPLE if args.sample else args.data
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        errors = types_catalog.validate_karute_data(data)
        if isinstance(data, dict):
            terms = args.forbidden.split(",")
            periods = {key: data.get(key) for key in ("period", "nextPeriod")}
            share = data.get("publicShare")
            errors.extend(types_catalog.check_public_safety(share, terms))
            errors.extend(types_catalog.check_public_safety(periods, terms))
            public_data = {**periods, "publicShare": share}
            if re.search(r"https?://", json.dumps(public_data, ensure_ascii=False), re.I):
                errors.append("公開データに生URLは使用できません。")
            period = periods["period"]
            if isinstance(period, str) and re.search(r'\.\.|[<>:"/\\|?*\x00-\x1f]', period):
                errors.append("period にファイル名で使用できない文字が含まれています。")
        if args.scene_seconds is not None and not 0 < args.scene_seconds <= 15:
            errors.append("--scene-seconds は0より大きく15以下にしてください。")
        if errors:
            for issue in errors:
                print(f"- {issue}", file=sys.stderr)
            return 1
        if args.check:
            print('{"valid": true}' if args.json else "検証 OK")
            return 0

        public_html = render_html("public", public_data)
        report_html = None
        if (ASSETS / "report_template.html").is_file():
            report_html = render_html("report", {"version": data["version"], **periods, "report": data["report"]})
        else:
            print("警告: report_template.html が見つからないため本人用レポートを省略します。", file=sys.stderr)
        out = args.out_dir.resolve()
        public = out / "public"
        public.mkdir(parents=True, exist_ok=True)
        base = "ai-karute-" + period
        report = out / (base + "-report.html")
        pdf = report.with_suffix(".pdf")
        report_files = []
        if report_html is not None:
            report.write_text(report_html, encoding="utf-8")
            report_files.append(report)
            if not args.no_pdf:
                options = [str(report), "--out-pdf", str(pdf)]
                if args.require_pdf:
                    options.append("--require-pdf")
                report_files.extend(render_media("render_pdf.py", options, [pdf]))

        page = public / (base + "-public.html")
        draft = public / "x-post.txt"
        page.write_text(public_html, encoding="utf-8")
        draft.write_text(post_draft(share["xShare"]), encoding="utf-8")
        public_files = [page, draft]
        movie = public / (base + "-x.mp4")
        if not args.no_video:
            options = [str(path.resolve()), "--out-dir", str(public), "--mp4-name", movie.name]
            if args.scene_seconds is not None:
                options.extend(["--scene-seconds", str(args.scene_seconds)])
            if args.require_video:
                options.append("--require-video")
            cards = [public / "cards" / f"card-{index:02}.png" for index in range(1, 6)]
            media = render_media("render_video.py", options, [movie, *cards, public / "preview-grid.png"])
            for file in media:
                if file.parent == public / "cards" and file not in cards:
                    file = file.replace(file.with_name("-".join(file.stem.split("-")[:2]) + ".png"))
                public_files.append(file)
        if args.json:
            print(json.dumps({"reportFiles": report_files, "publicFiles": public_files,
                              "files": report_files + public_files}, ensure_ascii=False, default=str))
        else:
            for label, files in (("本人用", report_files), ("X公開用", public_files)):
                for file in files:
                    print(f"[{label}] {file}")
        return int((args.require_pdf and pdf not in report_files) or
                   (args.require_video and movie not in public_files))
    except (OSError, ValueError, IndexError, TypeError, KeyError, RecursionError) as exc:
        print(f"AIカルテを作成できませんでした。{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
