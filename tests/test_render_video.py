import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ai-karute" / "scripts"
SAMPLE = ROOT / "examples" / "sample_minato.json"
sys.path.insert(0, str(SCRIPTS))
import render_video

sys.path.pop(0)


VIDEO_AVAILABLE = render_video.Image and shutil.which("ffprobe") and render_video.find_ffmpeg()


class RenderVideoTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.args = [str(SAMPLE), "--out-dir", str(self.out)]

    @patch("render_video.shutil.which", return_value=None)
    def test_missing_ffmpeg(self, _which):
        for flags, expected in [([], 0), (["--require-video"], 1)]:
            with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(render_video.main(self.args + flags), expected)
                self.assertIn("HTML内蔵の動画保存ボタンからダウンロードできます", stderr.getvalue())
                self.assertEqual(list(self.out.iterdir()), [])

    def test_missing_pillow(self):
        for flags, expected in [([], 0), (["--require-video"], 1)]:
            with self.subTest(flags=flags), patch.object(render_video, "Image", None), \
                    contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(render_video.main(self.args + flags), expected)
                self.assertIn("HTML内蔵の動画保存ボタンからダウンロードできます", stderr.getvalue())
                self.assertEqual(list(self.out.iterdir()), [])

    @patch("render_video.shutil.which", return_value="ffmpeg")
    @patch("render_video.subprocess.check_output", return_value=b" V....D libx264rgb H.264 RGB")
    def test_missing_x264_encoder(self, _encoders, _which):
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(render_video.main(self.args), 0)
            self.assertEqual(render_video.main(self.args + ["--require-video"]), 1)
            self.assertIn("libx264", stderr.getvalue())
            self.assertEqual(list(self.out.iterdir()), [])

    def test_invalid_data_rejected_even_without_renderer(self):
        source = self.out / "invalid.json"
        source.write_text("{}", encoding="utf-8")
        with patch.object(render_video, "Image", None), contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(render_video.main([str(source)] + self.args[1:]), 1)
            self.assertIn("period", stderr.getvalue())
            self.assertEqual(list(self.out.iterdir()), [source])

    def test_invalid_output_options(self):
        for flags in [
            ["--fps", "0"], ["--fps", "-3"], ["--fps", "1.5"], ["--fps", "bogus"],
            ["--scene-seconds", "0"], ["--scene-seconds", "-1"], ["--scene-seconds", "15.1"],
            ["--scene-seconds", "nan"], ["--scene-seconds", "inf"], ["--scene-seconds", "abc"],
            ["--mp4-name", "../escape.mp4"], ["--mp4-name", ""], ["--unknown"],
        ]:
            with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(render_video.main(self.args + flags), 1)

    def test_unsafe_public_input_cannot_use_fallback(self):
        source = self.out / "unsafe.json"
        for key, value in (("publicSafe", False), ("quoteFromAi", "private@corp.example")):
            with self.subTest(key=key), patch.object(render_video, "Image", None), \
                    contextlib.redirect_stderr(io.StringIO()):
                data = json.loads(SAMPLE.read_text(encoding="utf-8"))
                data["publicShare"][key] = value
                source.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(render_video.main([str(source)] + self.args[1:]), 1)
                self.assertEqual(list(self.out.iterdir()), [source])

    @unittest.skipUnless(render_video.Image, "Pillow is required for text layout")
    def test_long_japanese_text_stays_inside_box(self):
        from PIL import Image, ImageDraw

        try:
            fonts = render_video.Typography()
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(fonts.clean("検証\ufe0f力", True), "検証力")
        for width, height, size, lines, count in [
            (144, 46, 26, 2, 12), (296, 76, 30, 2, 22), (430, 88, 38, 2, 18),
            (430, 136, 28, 4, 54), (916, 105, 37, 3, 76),
        ]:
            with self.subTest(width=width):
                image = Image.new("L", (1080, 300))
                draw = ImageDraw.Draw(image)
                value = ("仮説と検証" * 16)[:count]
                with patch.object(draw, "text", wraps=draw.text) as written:
                    fonts.text(draw, (50, 50, width, height), value, size, 255, lines=lines, align="center")
                self.assertEqual("".join(call.args[1] for call in written.call_args_list), value)
                x, y, right, bottom = image.getbbox()
                self.assertGreaterEqual(min(x, y), 50)
                self.assertLessEqual(right, 50 + width)
                self.assertLessEqual(bottom, 50 + height)

    @unittest.skipUnless(render_video.Image, "Pillow is required for typography check")
    def test_proportional_font_and_line_spacing(self):
        from PIL import Image, ImageDraw

        try:
            fonts = render_video.Typography()
        except OSError as exc:
            self.skipTest(str(exc))
        regular_name = fonts.font(28, bold=False).getname()[0]
        self.assertNotEqual(regular_name, "BIZ UDGothic")
        image = Image.new("L", (500, 180), 0)
        draw = ImageDraw.Draw(image)
        fonts.text(draw, (20, 20, 280, 140), "視認性と行間を広げて読みやすく整えた二行のテスト文。", 28, 255, lines=2, bold=False)
        rows = [any(image.getpixel((x, y)) > 16 for x in range(500)) for y in range(180)]
        bands = []
        start = None
        for y, inked in enumerate(rows):
            if inked and start is None:
                start = y
            elif not inked and start is not None:
                bands.append((start, y - 1))
                start = None
        if start is not None:
            bands.append((start, len(rows) - 1))
        self.assertEqual(len(bands), 2, bands)
        gap = bands[1][0] - bands[0][1] - 1
        self.assertGreaterEqual(gap, 12, f"Expected generous gap between lines, got {gap}px ({bands})")

    @unittest.skipUnless(render_video.Image, "Pillow is required for frame comparison")
    def test_motion_and_hold_in_all_scenes(self):
        data = json.loads(SAMPLE.read_text(encoding="utf-8"))
        public = dict(data["publicShare"], period=data["period"], nextPeriod=data["nextPeriod"])
        samples = []

        def sample(pixels):
            n = len(samples) % 114
            if n in (0, 7, 14, 57, 113):
                view = memoryview(pixels)
                samples.append((bytes(view[24 * 3240:34 * 3240]), hashlib.sha256(view[34 * 3240:]).digest()))
            else:
                samples.append(None)

        render_video.write_frames(SimpleNamespace(write=sample), public, 30, 3.8, self.out, render_video.Typography())
        self.assertEqual(len(samples), 570)
        for start in range(0, 570, 114):
            with self.subTest(scene=start // 114 + 1):
                first, moving, held, middle, end = (samples[start + n] for n in (0, 7, 14, 57, 113))
                self.assertNotEqual(first[1], moving[1])
                self.assertNotEqual(moving[1], held[1])
                self.assertEqual(held[1], middle[1])
                self.assertEqual(middle[1], end[1])
                self.assertNotEqual(held[0], middle[0])
                self.assertNotEqual(middle[0], end[0])

    def run_video(self, *options, source=SAMPLE):
        start = time.perf_counter()
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "render_video.py"),
                        str(source), *self.args[1:], "--require-video", *options], check=True, timeout=120)
        return time.perf_counter() - start

    def check_movie(self, name, fps, frames, duration):
        movie = self.out / name
        info = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_name,pix_fmt,width,height,nb_frames,duration,r_frame_rate",
            "-of", "json", str(movie),
        ], timeout=30)
        stream, = json.loads(info)["streams"]
        self.assertEqual(stream["codec_name"], "h264")
        self.assertEqual(stream["pix_fmt"], "yuv420p")
        self.assertEqual((stream["width"], stream["height"]), (1080, 1080))
        self.assertEqual(stream["r_frame_rate"], f"{fps}/1")
        self.assertEqual(int(stream["nb_frames"]), frames)
        self.assertAlmostEqual(float(stream["duration"]), duration, delta=.5)
        content = movie.read_bytes()
        self.assertLess(content.index(b"moov"), content.index(b"mdat"))

    @unittest.skipUnless(VIDEO_AVAILABLE, "Pillow, libx264 and ffprobe are required")
    def test_sample_video_and_cards(self):
        from PIL import Image

        elapsed = self.run_video()
        self.check_movie("ai-karute-2026-x.mp4", fps=30, frames=570, duration=19)
        print(f"Default CLI render: {elapsed:.2f}s")
        names = ["card-01-mbti.png", "card-02-axes.png", "card-03-radar.png",
                 "card-04-strengths.png", "card-05-2027.png"]
        self.assertEqual(sorted(p.name for p in (self.out / "cards").iterdir()), names)
        for name in names:
            with self.subTest(card=name), Image.open(self.out / "cards" / name) as card:
                card.load()
                self.assertEqual(card.size, (1080, 1080))
                self.assertEqual(card.format, "PNG")
        with Image.open(self.out / "preview-grid.png") as grid:
            grid.load()
            self.assertEqual(grid.size, (1600, 1100))

    @unittest.skipUnless(VIDEO_AVAILABLE, "Pillow, libx264 and ffprobe are required")
    def test_custom_timing_and_name(self):
        self.run_video("--scene-seconds", "2.0", "--fps", "15", "--mp4-name", "custom.mp4")
        self.check_movie("custom.mp4", fps=15, frames=150, duration=10)

    @unittest.skipUnless(VIDEO_AVAILABLE, "Pillow, libx264 and ffprobe are required")
    def test_fractional_frame_per_scene_does_not_accumulate_drift(self):
        self.run_video("--fps", "12")
        self.check_movie("ai-karute-2026-x.mp4", fps=12, frames=228, duration=19)

    @unittest.skipUnless(VIDEO_AVAILABLE, "Pillow, libx264 and ffprobe are required")
    def test_report_changes_do_not_affect_public_outputs(self):
        options = ["--scene-seconds", "1", "--fps", "5"]
        self.run_video(*options)
        outputs = [self.out / "ai-karute-2026-x.mp4", self.out / "preview-grid.png",
                   *(self.out / "cards").glob("*.png")]
        self.assertEqual(len(outputs), 7)
        original = [path.read_bytes() for path in outputs]
        for path in outputs:
            path.unlink()
        data = json.loads(SAMPLE.read_text(encoding="utf-8"))
        token = "PRIVATE_REVIEW_97F6"
        data["report"]["profile"]["displayName"] = token
        data["report"]["aiMbtiAnalysis"]["quoteFromAi"] = token + " private@corp.example"
        source = self.out / "private.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        self.run_video(*options, source=source)
        for path, expected in zip(outputs, original):
            with self.subTest(name=path.name):
                self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), hashlib.sha256(expected).digest())


if __name__ == "__main__":
    unittest.main()
