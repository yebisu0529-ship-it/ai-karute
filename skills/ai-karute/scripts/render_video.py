from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import types_catalog

try:
    from PIL import Image, ImageDraw, ImageFont
except (ImportError, OSError):
    Image = None


SIZE = 1080
PAPER, WHITE, LINE = "#F7F6F2", "#FFFFFF", "#D9D5CC"
INK, MUTED = "#111827", "#4B5563"
RED, BLUE, JADE, AMBER = "#D9381E", "#0F52BA", "#0D9488", "#B45309"
FALLBACK = "HTML内蔵の動画保存ボタンからダウンロードできます"
FONT_PAIRS = [
    ("C:/Windows/Fonts/BIZ-UDGothicB.ttc", "C:/Windows/Fonts/BIZ-UDGothicR.ttc"),
    ("C:/Windows/Fonts/YuGothB.ttc", "C:/Windows/Fonts/YuGothM.ttc"),
    ("C:/Windows/Fonts/meiryob.ttc", "C:/Windows/Fonts/meiryo.ttc"),
    ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc"),
    ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", "/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc"),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"),
    ("/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Bold.ttc", "/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Regular.ttc"),
    ("NotoSansCJK-Bold.ttc", "NotoSansCJK-Regular.ttc"),
    ("NotoSansJP-Bold.ttf", "NotoSansJP-Regular.ttf"),
]


def glyph(font, char):
    mask = font.getmask(char)
    return mask.size, bytes(mask)


def find_face(path):
    if not path:
        return None
    for index in range(8):
        try:
            font = ImageFont.truetype(path, 28, index=index)
        except (OSError, ValueError):
            break
        missing = glyph(font, "\uffff")
        if all(glyph(font, char) != missing for char in "日本語あカルテ…"):
            return path, index
    return None


class Typography:
    def __init__(self):
        override = find_face(os.getenv("AI_KARUTE_FONT"))
        if override:
            self.faces = (override, override)
        else:
            for heavy, normal in FONT_PAIRS:
                bold, regular = find_face(heavy), find_face(normal)
                if bold or regular:
                    self.faces = (regular or bold, bold or regular)
                    break
            else:
                raise OSError("日本語フォントがありません。AI_KARUTE_FONT にフォントのパスを指定してください")
        self.fonts = {}
        self.coverage = [{}, {}]
        self.missing = [glyph(self.font(32, b), "\uffff") for b in (False, True)]

    def font(self, size, bold=True):
        if (size, bold) not in self.fonts:
            path, index = self.faces[bold]
            self.fonts[size, bold] = ImageFont.truetype(path, size, index=index)
        return self.fonts[size, bold]

    def clean(self, text, bold):
        coverage = self.coverage[bold]
        result = []
        for char in unicodedata.normalize("NFC", " ".join(text.split())):
            if char not in coverage:
                coverage[char] = (
                    unicodedata.category(char) not in ("So", "Cs", "Cf", "Co", "Cn", "Cc")
                    and not "\U0001f000" <= char <= "\U0001faff"
                    and char not in "\ufe0f\ufe0e\u20e3"
                    and glyph(self.font(32, bold), char) != self.missing[bold]
                )
            if coverage[char]:
                result.append(char)
        return "".join(result).strip() or "…"

    def text(self, draw, box, value, size, color=INK, *, lines=1, align="left", bold=True):
        x, y, width, height = box
        value = self.clean(value, bold)
        minimum = max(16, round(size * .73))
        for px in range(size, 0, -1):
            font = self.font(px, bold)
            rows = wrap(draw, value, font, width, lines)
            if px > minimum and rows[-1].endswith("…") and not value.endswith("…"):
                continue
            if len(rows) > 1 and px > round(size * .85) and draw.textlength(rows[-1], font) < width * .3:
                continue
            bounds = [draw.textbbox((0, 0), row, font=font) for row in rows]
            step = max(round(px * 1.25), max(b[3] for b in bounds) - min(b[1] for b in bounds))
            block = (len(rows) - 1) * step + bounds[-1][3] - bounds[0][1]
            if block <= height:
                break
        top = y + (height - block) // 2 - bounds[0][1]
        for i, (row, (left, _, right, _)) in enumerate(zip(rows, bounds)):
            extra = width - (right - left)
            offset = extra // 2 if align == "center" else extra if align == "right" else 0
            draw.text((x + offset - left, top + i * step), row, font=font, fill=color)


def wrap(draw, text, font, width, limit):
    def fits(row):
        left, _, right, _ = draw.textbbox((0, 0), row, font=font)
        return right - left <= width

    rows = []
    for i in range(limit):
        if fits(text):
            rows.append(text)
            break
        suffix = "…" if i == limit - 1 else ""
        low, high = 0, len(text)
        while low < high:
            mid = (low + high + 1) // 2
            if fits(text[:mid] + suffix):
                low = mid
            else:
                high = mid - 1
        if not suffix and low > 1 and (text[low] in "。、」』）！？．，" or text[low - 1] in "「『（"):
            low -= 1
        rows.append(text[:low].rstrip() + suffix)
        text = text[low:].lstrip()
    return rows


def base_image(data, text):
    base = Image.new("RGB", (SIZE, SIZE), PAPER)
    d = ImageDraw.Draw(base)
    for p in range(0, SIZE, 36):
        d.line((p, 0, p, SIZE), "#EDEBE5")
        d.line((0, p, SIZE, p), "#EDEBE5")
    d.rounded_rectangle((48, 60, 85, 97), 6, RED)
    d.line([(52, 80), (60, 80), (65, 68), (71, 89), (75, 79), (82, 79)], WHITE, width=3)
    text(d, (102, 55, 666, 48), f"AI KARTE  {data['period']}→{data['nextPeriod']}", 34)
    if data["publicSafe"]:
        d.rounded_rectangle((799, 53, 1032, 105), 6, outline=RED, width=3)
        text(d, (802, 53, 227, 52), "PUBLIC SAFE", 31, RED, align="center")
    d.line((48, 987, 1032, 987), INK, 3)
    text(d, (48, 1000, 178, 52), "ai-karute", 33)
    d.line((233, 1010, 233, 1042), LINE, 3)
    text(d, (256, 1000, 295, 52), data["profile"]["displayName"], 29)
    tags = "  ".join("#" + s.lstrip("#") for s in data["xShare"]["hashtags"])
    text(d, (570, 1000, 315, 52), tags, 29, BLUE, align="right")
    return base


def heading(d, text, title, caption):
    text(d, (48, 123, 984, 84), title, 60)
    text(d, (50, 218, 984, 38), caption, 25, MUTED)
    d.line((48, 271, 1032, 271), INK, 3)
    d.line((48, 271, 150, 271), RED, 7)


def ease(t, delay=0, duration=.46):
    return 1 - (1 - min(1, max(0, (t - delay) / duration))) ** 3


def mbti(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    profile, mbti = data["profile"], data["aiMbti"]
    text(d, (48, 126, 984, 77), "対AI MBTI", 64, align="center")
    text(d, (80, 522, 920, 92), mbti["name"], 78, align="center")
    text(d, (76, 624, 928, 52), profile["title"], 39, BLUE, align="center")
    text(d, (60, 687, 960, 102), profile["essence"], 36, lines=2, align="center", bold=False)
    for i, (label, key) in enumerate([("思考タイプ", "mindType"), ("推定 IQ", "iqBand"), ("推定 EQ", "eqBand")]):
        x = 48 + i * 334
        d.rounded_rectangle((x, 812, x + 316, 958), 14, WHITE, LINE, 2)
        text(d, (x + 8, 827, 300, 36), label, 26, MUTED, align="center")
        text(d, (x + 10, 871, 296, 76), profile[key], 30, align="center", lines=2)

    stamp = Image.new("RGB", (888, 286), WHITE)
    s = ImageDraw.Draw(stamp)
    for inset, weight in [(0, 9), (16, 3)]:
        s.rectangle((inset, inset, 887 - inset, 285 - inset), outline=RED, width=weight)
    for i, char in enumerate(mbti["code"]):
        mask = Image.new("L", (420, 440))
        ImageDraw.Draw(mask).text((210, 220), char, 255, fonts.font(320), anchor="mm", stroke_width=5)
        letter = mask.crop(mask.getbbox()).resize((176, 194), Image.Resampling.LANCZOS)
        stamp.paste(RED, (53 + i * 202, 46, 229 + i * 202, 240), letter)

    def animate(frame, t):
        u = min(t / .48, 1) - 1
        scale = 1 + .32 * (2.7 * u ** 3 + 1.7 * u ** 2)
        tile = stamp if u == 0 else stamp.resize((round(888 * scale), round(286 * scale)), Image.Resampling.BILINEAR)
        frame.paste(tile, (540 - tile.width // 2, 365 - tile.height // 2))

    return animate


def axes(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    heading(d, text, "対AIスタイル 4軸解析", "AI STYLE   /   指示・設計・検証・関心の広さ")
    bars = []
    for i, (axis, meta) in enumerate(zip(data["aiMbti"]["axes"], types_catalog.AI_MBTI_AXES)):
        y = 302 + i * 109
        score = axis["scoreLeft"]
        for side, share in [("left", score), ("right", 100 - score)]:
            primary = (side == "left") == (score >= 50)
            color = BLUE if primary else MUTED
            label = meta[side] + "  " + axis[side + "Label"]
            if side == "left":
                text(d, (48, y, 340, 48), label, 37, color)
                text(d, (396, y, 116, 48), f"{share:g}%", 38, color, align="right")
            else:
                text(d, (568, y, 116, 48), f"{share:g}%", 38, color)
                text(d, (692, y, 340, 48), label, 37, color, align="right")
        bars.append((y + 62, score))
        d.rectangle((48, y + 62, 1031, y + 83), LINE)
    d.rounded_rectangle((48, 773, 1032, 961), 18, WHITE, BLUE, 3)
    d.polygon([(102, 775), (129, 748), (156, 775)], BLUE)
    d.polygon([(106, 776), (129, 753), (152, 776)], WHITE)
    text(d, (82, 792, 900, 41), "AIからの取扱本音メモ", 30, BLUE)
    text(d, (82, 838, 916, 105), data["profile"]["quoteFromAi"], 34, lines=3)

    def animate(frame, t):
        draw = ImageDraw.Draw(frame)
        for i, (y, score) in enumerate(bars):
            progress = ease(t, i * .065, .58)
            split = 48 + round(984 * score / 100)
            for x, end, color in [(48, split, BLUE if score >= 50 else "#A9B8CE"),
                                  (split, 1032, BLUE if score < 50 else "#A9B8CE")]:
                w = round((end - x) * progress)
                if w:
                    start = x if x == 48 else end - w
                    draw.rectangle((start, y, start + w - 1, y + 21), color)
            if 48 < split < 1032 and progress > .98:
                draw.rectangle((split - 2, y, split + 1, y + 21), PAPER)

    return animate


def radar(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    highlights = data["highlights2026"]
    axes = data["cognitionRadar"]
    heading(d, text, f"得意な知能 6軸レーダー ＆ {data['period']}テーマ", "COGNITION   /   思考の強みと関心の分布")
    d.rounded_rectangle((48, 302, 632, 792), 16, WHITE, LINE, 2)
    d.rounded_rectangle((652, 302, 1032, 792), 16, WHITE, LINE, 2)
    vectors = [(math.sin(i * math.pi / 3), -math.cos(i * math.pi / 3)) for i in range(6)]

    def points(factors):
        return [(340 + round(151 * x * f), 547 + round(151 * y * f))
                for (x, y), f in zip(vectors, factors)]

    for ring in range(1, 6):
        d.polygon(points([ring / 5] * 6), outline=LINE, width=2)
    for vertex in points([1] * 6):
        d.line(((340, 547), vertex), LINE, 2)
    positions = [(340, 351), (550, 462), (550, 632), (340, 741), (130, 632), (130, 462)]
    for axis, (x, y) in zip(axes, positions):
        text(d, (x - 72, y - 30, 144, 32), axis["label"], 26, align="center")
        text(d, (x - 72, y + 5, 144, 35), f"{axis['score']:g}", 31, BLUE, align="center")
    text(d, (681, 326, 318, 49), "上位テーマ", 34)
    themes = sorted(highlights["themes"], key=lambda item: -item["share"])[:4]
    for i, theme in enumerate(themes):
        y = 393 + i * (372 // len(themes))
        text(d, (680, y, 248, 54), theme["label"], 27, lines=2)
        text(d, (930, y, 80, 54), f"{theme['share']:g}%", 30, JADE, align="right")
        d.rectangle((680, y + 60, 1006, y + 74), "#E1F1EE")
    d.rounded_rectangle((48, 816, 1032, 961), 16, INK)
    text(d, (78, 839, 715, 34), "ピーク時間帯", 26, "#96E6D9")
    text(d, (78, 878, 715, 69), highlights["peakWindow"], 33, WHITE, lines=2)
    for h, value in enumerate(highlights["hourlyActivity"]):
        x = 812 + h * 8
        d.rectangle((x, 929 - round(.86 * value), x + 5, 930), "#96E6D9" if value >= 75 else WHITE)

    def animate(frame, t):
        draw = ImageDraw.Draw(frame, "RGBA")
        polygon = points([a["score"] * ease(t, 0, .65) / 100 for a in axes])
        draw.polygon(polygon, fill=(15, 82, 186, 55), outline=BLUE, width=5)
        for x, y in polygon:
            draw.ellipse((x - 8, y - 8, x + 8, y + 8), BLUE, WHITE, 2)
        for i, theme in enumerate(themes):
            width = round(327 * theme["share"] / 100 * ease(t, i * .065))
            y = 453 + i * (372 // len(themes))
            if width:
                draw.rectangle((680, y, 679 + width, y + 14), JADE)

    return animate


def stagger(tiles):
    def animate(frame, t):
        for i, (tile, x, y) in enumerate(tiles):
            progress = ease(t, i * .065, .37)
            if progress:
                frame.paste(tile, (x, y + round(16 * (1 - progress))))

    return animate


def strengths(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    heading(d, text, "武器になる強み vs 裏返しの急所", "STRENGTHS   /   TRAPS")
    tiles = []
    for row in range(3):
        for col, (key, color, label) in enumerate([("strengths", JADE, "強み"), ("traps", AMBER, "急所")]):
            item = data["strengthsAndTraps"][key][row]
            tile = Image.new("RGB", (480, 207), WHITE)
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, 479, 206), outline=LINE, width=2)
            draw.rectangle((0, 0, 479, 7), color)
            text(draw, (23, 20, 428, 33), f"{label}   /   0{row + 1}", 24, color)
            text(draw, (23, 58, 434, 48), item["title"], 34)
            text(draw, (23, 112, 434, 78), item["detail"], 25, MUTED, lines=3, bold=False)
            tiles.append((tile, 48 + col * 504, 299 + row * 227))
    return stagger(tiles)


def strategy(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    plan = data["plan2027"]
    heading(d, text, f"{data['nextPeriod']}の勝負手 ＆ AI委譲宣言", "STRATEGY   /   次の一年に賭けること")
    d.rounded_rectangle((48, 297, 1032, 448), 16, BLUE)
    text(d, (78, 312, 924, 122), plan["theme"], 50, WHITE, lines=2, align="center")
    tiles = []
    for i, bet in enumerate(plan["bets"]):
        tile = Image.new("RGB", (984, 96), WHITE)
        draw = ImageDraw.Draw(tile)
        draw.rectangle((0, 0, 6, 95), RED)
        text(draw, (27, 10, 80, 74), f"0{i + 1}", 51, RED)
        text(draw, (120, 9, 840, 39), bet["title"], 32)
        text(draw, (120, 52, 840, 33), bet["action"], 24, MUTED, bold=False)
        tiles.append((tile, 48, 470 + i * 112))
    for col, (key, label, color) in enumerate([("delegateToAi", "AIに丸投げ", JADE), ("keepHuman", "人間が握る", INK)]):
        tile = Image.new("RGB", (480, 148), color)
        draw = ImageDraw.Draw(tile)
        text(draw, (23, 14, 434, 44), label, 32, WHITE)
        text(draw, (23, 62, 434, 70), plan[key][0], 27, WHITE, lines=2)
        tiles.append((tile, 48 + col * 504, 814))
    return stagger(tiles)


SCENES = [("mbti", mbti), ("axes", axes), ("radar", radar), ("strengths", strengths), ("2027", strategy)]


def write_frames(pipe, data, fps, directory, fonts):
    cards = directory / "cards"
    cards.mkdir()
    template = base_image(data, fonts.text)
    preview = Image.new("RGB", (1600, 1100), LINE)
    for index, (slug, build) in enumerate(SCENES):
        base = template.copy()
        draw = ImageDraw.Draw(base)
        fonts.text(draw, (902, 1000, 130, 52), f"{index + 1:02d}/05", 35, align="right")
        for j in range(5):
            x = 48 + 199 * j
            draw.rectangle((x, 24, x + 187, 33), RED if j < index else LINE)
        animate = build(base, data, fonts)
        final = base.copy()
        animate(final, 1.5)
        for n in range(2 * fps):
            t = n / fps
            if t < .8:
                frame = base.copy()
                animate(frame, t)
            else:
                frame = final
            x = 48 + 199 * index
            end = x + math.ceil(188 * (n + 1) / (2 * fps)) - 1
            ImageDraw.Draw(frame).rectangle((x, 24, end, 33), RED)
            pipe.write(frame.tobytes())
            if n == 3 * fps // 2:
                frame.save(cards / f"card-{index + 1:02d}-{slug}.png", compress_level=2)
                px = 20 + (index % 3) * 525 + (262 if index >= 3 else 0)
                preview.paste(frame.resize((510, 510), Image.Resampling.LANCZOS),
                              (px, 30 + (index // 3) * 530))
    preview.save(directory / "preview-grid.png", compress_level=2)


def render(data, out, name, fps, ffmpeg, fonts):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)
        movie = stage / name
        cmd = [ffmpeg, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{SIZE}x{SIZE}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264",
               "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(movie)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            write_frames(proc.stdin, data, fps, stage, fonts)
        if proc.returncode or not movie.stat().st_size:
            raise OSError(f"ffmpeg が終了コード {proc.returncode} で停止しました")
        (out / "cards").mkdir(exist_ok=True)
        for card in (stage / "cards").glob("*.png"):
            card.replace(out / "cards" / card.name)
        (stage / "preview-grid.png").replace(out / "preview-grid.png")
        movie.replace(out / name)


def find_ffmpeg():
    for directory in dict.fromkeys(os.get_exec_path()):
        executable = shutil.which("ffmpeg", path=directory)
        if not executable:
            continue
        try:
            codecs = subprocess.check_output([executable, "-hide_banner", "-encoders"], stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            continue
        if b"libx264" in codecs.split():
            return executable
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="AIカルテの10秒動画とPNGカードを作成します。")
    parser.add_argument("data", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--mp4-name")
    parser.add_argument("--require-video", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.data.read_text(encoding="utf-8-sig"))
        errors = types_catalog.validate_karute_data(data)
        if not errors and data["publicSafe"]:
            errors.extend(types_catalog.check_public_safety(data))
        if errors:
            raise ValueError("\n".join(errors))
        name = args.mp4_name or f"ai-karute-{data['period']}-x.mp4"
        if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or Path(name).suffix.lower() != ".mp4":
            raise ValueError("MP4ファイル名が不正です")
        if args.fps <= 0:
            raise ValueError("--fps には正の整数を指定してください")
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    try:
        if Image is None:
            raise OSError("Pillow が見つかりません")
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise OSError("libx264 対応の ffmpeg が見つかりません")
        fonts = Typography()
    except OSError as exc:
        print(f"{exc}。{FALLBACK}", file=sys.stderr)
        return int(args.require_video)

    try:
        render(data, args.out_dir.resolve(), name, args.fps, ffmpeg, fonts)
    except (OSError, ValueError) as exc:
        print(f"動画の作成に失敗しました。{exc}。{FALLBACK}", file=sys.stderr)
        return 1
    print(args.out_dir / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
