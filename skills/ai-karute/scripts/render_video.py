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
ENTRANCE = 0.45
SEGMENT_WIDTH = 188
PAPER, WHITE, LINE = "#F7F6F2", "#FFFFFF", "#D9D5CC"
INK, MUTED = "#111827", "#4B5563"
RED, BLUE, JADE, AMBER = "#D9381E", "#0F52BA", "#087A6C", "#B45309"
FALLBACK = "HTML内蔵の動画保存ボタンからダウンロードできます"
FONT_SPECS = [
    (("C:/Windows/Fonts/NotoSansJP-VF.ttf", "Bold"), ("C:/Windows/Fonts/NotoSansJP-VF.ttf", "Medium")),
    (("C:/Windows/Fonts/BIZ-UDGothicB.ttc", "UDPGothic"), ("C:/Windows/Fonts/BIZ-UDGothicR.ttc", "UDPGothic")),
    (("C:/Windows/Fonts/meiryob.ttc", "Meiryo"), ("C:/Windows/Fonts/meiryo.ttc", "Meiryo")),
    (("C:/Windows/Fonts/YuGothB.ttc", None), ("C:/Windows/Fonts/YuGothM.ttc", None)),
    (("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", None), ("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", None)),
    (("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", None), ("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", None)),
    (("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", None), ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", None)),
    (("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", None), ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", None)),
    (("/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Bold.ttc", None), ("/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Regular.ttc", None)),
    (("NotoSansCJK-Bold.ttc", None), ("NotoSansCJK-Regular.ttc", None)),
    (("NotoSansJP-Bold.ttf", None), ("NotoSansJP-Regular.ttf", None)),
]


def glyph(font, char):
    mask = font.getmask(char)
    return mask.size, bytes(mask)


def _has_japanese_glyphs(font):
    missing = glyph(font, "\uffff")
    return all(glyph(font, char) != missing for char in "日本語あカルテ…")


def find_face(path, target=None):
    if not path:
        return None
    if target:
        try:
            font = ImageFont.truetype(path, 28, index=0)
            names = [n.decode("utf-8", "ignore") if isinstance(n, bytes) else n
                     for n in (font.get_variation_names() if hasattr(font, "get_variation_names") else ())]
            if target in names:
                font.set_variation_by_name(target)
                if _has_japanese_glyphs(font):
                    return path, 0, target
        except (OSError, ValueError):
            pass
    for index in range(8):
        try:
            font = ImageFont.truetype(path, 28, index=index)
        except (OSError, ValueError):
            break
        if target and target.lower() not in font.getname()[0].lower():
            continue
        if _has_japanese_glyphs(font):
            return path, index, None
    return None


def find_override_faces(path):
    if not path:
        return None
    bold = find_face(path, "Bold")
    regular = find_face(path, "Medium") or find_face(path, "Regular")
    if bold or regular:
        return regular or bold, bold or regular
    for token in ("UDPGothic", "PGothic", "PMincho"):
        prop = find_face(path, token)
        if prop:
            return prop, prop
    face = find_face(path)
    return (face, face) if face else None


class Typography:
    def __init__(self):
        override = find_override_faces(os.getenv("AI_KARUTE_FONT"))
        if override:
            self.faces = override
        else:
            for (heavy_path, heavy_target), (normal_path, normal_target) in FONT_SPECS:
                bold = find_face(heavy_path, heavy_target)
                regular = find_face(normal_path, normal_target)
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
            path, index, variation = self.faces[bold]
            font = ImageFont.truetype(path, size, index=index)
            if variation:
                font.set_variation_by_name(variation)
            self.fonts[size, bold] = font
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
        for px in range(size, 0, -1):
            font = self.font(px, bold)
            rows = wrap(draw, value, font, width, lines)
            if not rows:
                continue
            bounds = [draw.textbbox((0, 0), row, font=font) for row in rows]
            glyph_h = max(b[3] - b[1] for b in bounds)
            step = max(round(px * 1.56), glyph_h + round(px * 0.30)) if len(rows) > 1 else 0
            block = (len(rows) - 1) * step + bounds[-1][3] - bounds[0][1]
            if block <= height:
                break
        else:
            raise ValueError("文字列が描画領域に収まりません")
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
        if i == limit - 1:
            return []
        low, high = 0, len(text)
        while low < high:
            mid = (low + high + 1) // 2
            if fits(text[:mid]):
                low = mid
            else:
                high = mid - 1
        if not low:
            return []
        if low > 1 and (text[low] in "。、」』）！？．，" or text[low - 1] in "「『（"):
            low -= 1
        if fits(text[low:]):
            split = max(text.rfind(mark, low // 3, low) for mark in "、。・ ")
            if split >= 0 and fits(text[split + 1:]):
                low = split + 1
            elif draw.textlength(text[low:], font) < width * .55:
                cut = (len(text) + 1) // 2
                if cut <= low and fits(text[cut:]):
                    low = cut
        rows.append(text[:low].rstrip())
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
    d.rounded_rectangle((799, 53, 1032, 105), 6, outline=RED, width=3)
    text(d, (802, 53, 227, 52), "PUBLIC SAFE", 31, RED, align="center")
    d.line((48, 987, 1032, 987), INK, 3)
    text(d, (48, 1000, 178, 52), "ai-karute", 33)
    d.line((233, 1010, 233, 1042), LINE, 3)
    text(d, (256, 1000, 295, 52), data["displayName"], 29, lines=2)
    tag = data["xShare"]["hashtags"][0].lstrip("#＃")
    text(d, (570, 1000, 315, 52), "#" + tag, 29, BLUE, lines=2, align="right")
    return base


def heading(d, text, title, caption):
    text(d, (48, 123, 984, 84), title, 60)
    text(d, (50, 218, 984, 38), caption, 25, MUTED)
    d.line((48, 271, 1032, 271), INK, 3)
    d.line((48, 271, 150, 271), RED, 7)


def ease(t, delay=0):
    return 1 - (1 - min(1, max(0, (t - delay) / (ENTRANCE - delay)))) ** 3


def mbti(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    text(d, (48, 126, 984, 77), "対AI MBTI", 64, align="center")
    text(d, (80, 522, 920, 92), data["aiMbtiName"], 78, align="center")
    text(d, (76, 624, 928, 52), data["title"], 39, BLUE, align="center")
    text(d, (60, 680, 960, 120), data["catchcopy"], 35, lines=2, align="center", bold=False)
    for i, (label, key) in enumerate([("思考タイプ", "mindType"), ("推定 IQ", "iqBand"), ("推定 EQ", "eqBand")]):
        x = 48 + i * 334
        d.rounded_rectangle((x, 810, x + 316, 958), 14, WHITE, LINE, 2)
        text(d, (x + 8, 824, 300, 36), label, 26, MUTED, align="center")
        text(d, (x + 10, 866, 296, 82), data[key], 28, align="center", lines=2)

    stamp = Image.new("RGB", (888, 286), WHITE)
    s = ImageDraw.Draw(stamp)
    for inset, weight in [(0, 9), (16, 3)]:
        s.rectangle((inset, inset, 887 - inset, 285 - inset), outline=RED, width=weight)
    for i, char in enumerate(data["aiMbtiCode"]):
        mask = Image.new("L", (420, 440))
        ImageDraw.Draw(mask).text((210, 220), char, 255, fonts.font(320), anchor="mm", stroke_width=5)
        letter = mask.crop(mask.getbbox()).resize((176, 194), Image.Resampling.LANCZOS)
        stamp.paste(RED, (53 + i * 202, 46, 229 + i * 202, 240), letter)

    def animate(frame, t):
        scale = .72 + .28 * ease(t)
        tile = stamp if scale == 1 else stamp.resize((round(888 * scale), round(286 * scale)), Image.Resampling.BILINEAR)
        frame.paste(tile, (540 - tile.width // 2, 365 - tile.height // 2))

    return animate


def axes(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    heading(d, text, "対AIスタイル 4軸解析", "AI STYLE   /   指示・設計・検証・関心の広さ")
    bars = []
    for i, axis in enumerate(data["axes"]):
        y = 294 + i * 105
        score = axis["scoreLeft"]
        for side, share in [("left", score), ("right", 100 - score)]:
            primary = (side == "left") == (score >= 50)
            color = BLUE if primary else MUTED
            label = axis[side + "Code"] + "  " + axis[side + "Label"]
            if side == "left":
                text(d, (48, y, 340, 48), label, 37, color)
                text(d, (396, y, 116, 48), f"{share:g}%", 38, color, align="right")
            else:
                text(d, (568, y, 116, 48), f"{share:g}%", 38, color)
                text(d, (692, y, 340, 48), label, 37, color, align="right")
        bars.append((y + 62, score))
        d.rectangle((48, y + 62, 1031, y + 83), LINE)
    d.rounded_rectangle((48, 748, 1032, 964), 18, WHITE, BLUE, 3)
    d.polygon([(102, 750), (129, 723), (156, 750)], BLUE)
    d.polygon([(106, 751), (129, 728), (152, 751)], WHITE)
    text(d, (82, 768, 900, 40), "AIからの取扱本音メモ", 29, BLUE)
    text(d, (82, 814, 916, 134), data["quoteFromAi"], 34, lines=3, bold=False)

    def animate(frame, t):
        draw = ImageDraw.Draw(frame)
        for i, (y, score) in enumerate(bars):
            progress = ease(t, i * .035)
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
    axes = data["radar6"]
    heading(d, text, "得意な知能 6軸レーダー", "COGNITION   /   思考の強みと関心の分布")
    d.rounded_rectangle((48, 302, 632, 792), 16, WHITE, LINE, 2)
    d.rounded_rectangle((652, 302, 1032, 792), 16, WHITE, LINE, 2)
    vectors = [(math.sin(i * math.pi / 3), -math.cos(i * math.pi / 3)) for i in range(6)]

    def points(factors):
        return [(340 + round(139 * x * f), 547 + round(139 * y * f))
                for (x, y), f in zip(vectors, factors)]

    for ring in range(1, 6):
        d.polygon(points([ring / 5] * 6), outline=LINE, width=2)
    for vertex in points([1] * 6):
        d.line(((340, 547), vertex), LINE, 2)
    positions = [(340, 351), (550, 462), (550, 632), (340, 741), (130, 632), (130, 462)]
    for axis, (x, y) in zip(axes, positions):
        text(d, (x - 78, y - 41, 156, 48), axis["label"], 25, lines=2, align="center")
        text(d, (x - 72, y + 10, 144, 35), f"{axis['score']:g}", 31, BLUE, align="center")
    text(d, (681, 326, 318, 49), f"{data['period']} 上位テーマ", 34, lines=2)
    themes = sorted(data["topThemes"], key=lambda item: -item["share"])[:4]
    for i, theme in enumerate(themes):
        y = 393 + i * (372 // len(themes))
        text(d, (680, y - 2, 248, 56), theme["label"], 26, lines=2)
        text(d, (930, y, 80, 54), f"{theme['share']:g}%", 30, JADE, align="right")
        d.rectangle((680, y + 60, 1006, y + 74), "#E1F1EE")
    d.rounded_rectangle((48, 816, 1032, 961), 16, INK)
    text(d, (78, 830, 584, 34), "ピーク時間帯", 26, "#96E6D9")
    text(d, (78, 868, 584, 80), data["peakWindow"], 32, WHITE, lines=2)
    for h, value in enumerate(data["hourlyActivity"]):
        x = 690 + h * 13
        d.rectangle((x, 909 - round(.76 * value), x + 8, 910), "#96E6D9" if value >= 75 else WHITE)
    for h in (0, 6, 12, 18, 23):
        text(d, (675 + h * 13, 920, 40, 24), f"{h:02d}", 20, WHITE, align="center")

    def animate(frame, t):
        draw = ImageDraw.Draw(frame, "RGBA")
        polygon = points([a["score"] * ease(t) / 100 for a in axes])
        draw.polygon(polygon, fill=(15, 82, 186, 55), outline=BLUE, width=5)
        for x, y in polygon:
            draw.ellipse((x - 8, y - 8, x + 8, y + 8), BLUE, WHITE, 2)
        for i, theme in enumerate(themes):
            width = round(327 * theme["share"] / 100 * ease(t, i * .035))
            y = 453 + i * (372 // len(themes))
            if width:
                draw.rectangle((680, y, 679 + width, y + 14), JADE)

    return animate


def stagger(tiles):
    def animate(frame, t):
        for i, (tile, x, y) in enumerate(tiles):
            progress = ease(t, i * .03)
            if progress:
                mask = Image.new("L", tile.size, round(255 * progress)) if progress < 1 else None
                frame.paste(tile, (x, y + round(18 * (1 - progress))), mask)

    return animate


def strengths(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    heading(d, text, "武器になる強み vs 裏返しの急所", "STRENGTHS   /   TRAPS")
    tiles = []
    for col, (key, color, label) in enumerate([("topStrengths", JADE, "強み"), ("topTraps", AMBER, "急所")]):
        for row, item in enumerate(data[key]):
            tile = Image.new("RGB", (480, 322), WHITE)
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, 479, 321), outline=LINE, width=2)
            draw.rectangle((0, 0, 479, 8), color)
            draw.rounded_rectangle((25, 24, 95, 62), 6, color)
            text(draw, (25, 24, 71, 38), label, 24, WHITE, align="center")
            text(draw, (368, 24, 86, 38), f"0{row + 1}", 31, color, align="right")
            text(draw, (25, 72, 430, 82), item["title"], 36, lines=2)
            text(draw, (25, 158, 430, 148), item["detail"], 27, lines=3, bold=False)
            tiles.append((tile, 48 + col * 504, 297 + row * 342))
    return stagger(tiles)


def strategy(base, data, fonts):
    d, text = ImageDraw.Draw(base), fonts.text
    heading(d, text, f"{data['nextPeriod']}の勝負手 ＆ AI委譲宣言", "STRATEGY   /   次の一年に賭けること")
    d.rounded_rectangle((48, 294, 1032, 408), 14, BLUE)
    text(d, (78, 299, 924, 104), data["plan2027Theme"], 45, WHITE, lines=2, align="center")
    tiles = []
    for i, bet in enumerate(data["betsShort"]):
        tile = Image.new("RGB", (984, 118), WHITE)
        draw = ImageDraw.Draw(tile)
        draw.rectangle((0, 0, 6, 117), RED)
        text(draw, (27, 18, 80, 82), f"0{i + 1}", 51, RED)
        text(draw, (116, 10, 848, 42), bet["title"], 33)
        text(draw, (116, 54, 848, 58), bet["action"], 26, MUTED, lines=2, bold=False)
        tiles.append((tile, 48, 426 + i * 128))
    for col, (key, label, color) in enumerate([("delegateShort", "AIに丸投げ", JADE), ("keepHumanShort", "人間が握る", INK)]):
        tile = Image.new("RGB", (480, 154), color)
        draw = ImageDraw.Draw(tile)
        text(draw, (24, 14, 432, 38), label, 31, WHITE)
        text(draw, (24, 56, 432, 88), data[key], 26, WHITE, lines=2, bold=False)
        tiles.append((tile, 48 + col * 504, 808))
    return stagger(tiles)


SCENES = [("mbti", mbti), ("axes", axes), ("radar", radar), ("strengths", strengths), ("2027", strategy)]


def write_frames(pipe, data, fps, scene_seconds, directory, fonts):
    cards = directory / "cards"
    cards.mkdir()
    template = base_image(data, fonts.text)
    preview = Image.new("RGB", (1600, 1100), "#DFE3E7")
    red = bytes.fromhex(RED[1:]) * SEGMENT_WIDTH
    frames_per_scene = max(1, fps * scene_seconds)
    for index, (slug, build) in enumerate(SCENES):
        count = round((index + 1) * frames_per_scene) - round(index * frames_per_scene)
        base = template.copy()
        draw = ImageDraw.Draw(base)
        fonts.text(draw, (902, 1000, 130, 52), f"{index + 1:02d}/05", 35, align="right")
        for j in range(5):
            x = 48 + 199 * j
            draw.rectangle((x, 24, x + SEGMENT_WIDTH - 1, 33), RED if j < index else LINE)
        animate = build(base, data, fonts)
        final = base.copy()
        animate(final, ENTRANCE)
        x = 48 + 199 * index
        hold = bytearray(final.tobytes())
        for n in range(count):
            t = n / fps
            if t < ENTRANCE and n < count - 1:
                frame = base.copy()
                animate(frame, t)
                pixels = bytearray(frame.tobytes())
            else:
                pixels = hold
            strip = red[:3 * math.ceil(SEGMENT_WIDTH * (n + 1) / count)]
            for y in range(24, 34):
                offset = 3 * (y * SIZE + x)
                pixels[offset:offset + len(strip)] = strip
            pipe.write(pixels)

        ImageDraw.Draw(final).rectangle((x, 24, x + SEGMENT_WIDTH - 1, 33), RED)
        final.save(cards / f"card-{index + 1:02d}-{slug}.png", compress_level=2)
        px = 26 + (index % 3) * 522 + (261 if index >= 3 else 0)
        py = 35 + (index // 3) * 526
        ImageDraw.Draw(preview).rectangle((px + 4, py + 5, px + 507, py + 508), "#C9CFD5")
        preview.paste(final.resize((504, 504), Image.Resampling.LANCZOS), (px, py))
    preview.save(directory / "preview-grid.png", compress_level=2)


def render(data, out, name, fps, scene_seconds, ffmpeg, fonts):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)
        movie = stage / name
        cmd = [ffmpeg, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{SIZE}x{SIZE}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264",
               "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(movie)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            write_frames(proc.stdin, data, fps, scene_seconds, stage, fonts)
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


class VideoParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    parser = VideoParser(description="AIカルテの19秒動画とPNGカードを作成します。", allow_abbrev=False)
    parser.add_argument("data", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--fps", type=int, default=30, help="毎秒のフレーム数（1〜120、既定30）")
    parser.add_argument("--scene-seconds", type=float, default=3.8, help="1シーンの秒数（最大15、既定3.8）")
    parser.add_argument("--mp4-name")
    parser.add_argument("--require-video", action="store_true")
    try:
        args = parser.parse_args(argv)
        if not 1 <= args.fps <= 120:
            raise ValueError("--fps には1〜120の整数を指定してください")
        if not 0 < args.scene_seconds <= 15:
            raise ValueError("--scene-seconds には0より大きく15以下の秒数を指定してください")
        data = json.loads(args.data.read_text(encoding="utf-8-sig"))
        errors = types_catalog.validate_karute_data(data)
        if errors:
            raise ValueError("\n".join(errors))
        public = dict(data["publicShare"], period=data["period"], nextPeriod=data["nextPeriod"])
        if types_catalog.check_public_safety(public):
            raise ValueError("公開用データに非公開情報が含まれています")
        name = args.mp4_name if args.mp4_name is not None else f"ai-karute-{public['period']}-x.mp4"
        if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or Path(name).suffix.lower() != ".mp4":
            raise ValueError("MP4ファイル名が不正です")
    except (OSError, ValueError, RecursionError) as exc:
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
        render(public, args.out_dir.resolve(), name, args.fps, args.scene_seconds, ffmpeg, fonts)
    except (OSError, ValueError) as exc:
        print(f"動画の作成に失敗しました。{exc}。{FALLBACK}", file=sys.stderr)
        return 1
    print(args.out_dir / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
