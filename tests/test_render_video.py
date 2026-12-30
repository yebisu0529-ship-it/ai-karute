import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ai-karute" / "scripts"
SAMPLE = ROOT / "examples" / "sample_minato.json"
sys.path.insert(0, str(SCRIPTS))
import render_video

sys.path.pop(0)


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
        with patch.object(render_video, "Image", None), contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(render_video.main(self.args), 0)
            self.assertIn("HTML内蔵の動画保存ボタンからダウンロードできます", stderr.getvalue())

    def test_invalid_data_rejected_even_without_renderer(self):
        source = self.out / "invalid.json"
        source.write_text("{}", encoding="utf-8")
        with patch.object(render_video, "Image", None), contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(render_video.main([str(source)] + self.args[1:]), 1)
            self.assertIn("period", stderr.getvalue())
            self.assertEqual(list(self.out.iterdir()), [source])

    def test_invalid_output_options(self):
        for flags in [["--fps", "0"], ["--mp4-name", "../escape.mp4"]]:
            with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(render_video.main(self.args + flags), 1)

    @unittest.skipUnless(render_video.Image, "Pillow is required for text layout")
    def test_long_japanese_text_stays_inside_box(self):
        from PIL import Image, ImageDraw

        try:
            fonts = render_video.Typography()
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(fonts.clean("検証\U0001f680\ufe0f力", True), "検証力")
        for width, height, size, lines in [(144, 32, 26, 1), (296, 76, 30, 2), (434, 78, 25, 3)]:
            with self.subTest(width=width):
                image = Image.new("L", (540, 180))
                fonts.text(ImageDraw.Draw(image), (50, 50, width, height), "仮説と検証" * 16,
                           size, 255, lines=lines, align="center")
                x, y, right, bottom = image.getbbox()
                self.assertGreaterEqual(min(x, y), 50)
                self.assertLessEqual(right, 50 + width)
                self.assertLessEqual(bottom, 50 + height)

    @unittest.skipUnless(render_video.Image and shutil.which("ffprobe") and shutil.which("ffmpeg"),
                         "Pillow, ffmpeg and ffprobe are required for the video integration test")
    def test_sample_video_and_cards(self):
        from PIL import Image

        subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "render_video.py"),
                        *self.args, "--require-video"], check=True, timeout=120)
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

        movie = self.out / "ai-karute-2026-x.mp4"
        info = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_name,pix_fmt,width,height,nb_frames,duration,r_frame_rate",
            "-of", "json", str(movie),
        ], timeout=30)
        stream, = json.loads(info)["streams"]
        self.assertEqual(stream["codec_name"], "h264")
        self.assertEqual(stream["pix_fmt"], "yuv420p")
        self.assertEqual((stream["width"], stream["height"]), (1080, 1080))
        self.assertEqual(stream["r_frame_rate"], "30/1")
        self.assertEqual(int(stream["nb_frames"]), 300)
        self.assertTrue(9.5 <= float(stream["duration"]) <= 10.5)
        content = movie.read_bytes()
        self.assertLess(content.index(b"moov"), content.index(b"mdat"))


if __name__ == "__main__":
    unittest.main()
