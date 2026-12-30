import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "ai-karute"
TEMPLATE = SKILL / "assets" / "report_template.html"
RENDERER = SKILL / "scripts" / "render_pdf.py"
SAMPLE = ROOT / "examples" / "sample_minato.json"
PLACEHOLDER = "__KARUTE_REPORT_JSON__"

sys.path.insert(0, str(RENDERER.parent))
import render_pdf
sys.path.pop(0)


def sample_html():
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    private = {k: sample[k] for k in ("version", "period", "nextPeriod", "report")}
    payload = json.dumps(private, ensure_ascii=False).replace("<", "\\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace(PLACEHOLDER, payload)


class PdfReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.report = Path(tmp.name) / "本人用 report.html"
        self.report.write_text(sample_html(), encoding="utf-8")
        self.pdf = self.report.with_suffix(".pdf")

    def render(self, *options):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(RENDERER), str(self.report),
             "--out-pdf", str(self.pdf), *options],
            capture_output=True, encoding="utf-8", timeout=140,
        )

    def test_sample_pdf(self):
        start = time.monotonic()
        result = self.render("--require-pdf")
        elapsed = time.monotonic() - start
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.pdf.absolute()))
        self.assertTrue(self.pdf.is_file())
        data = self.pdf.read_bytes()
        pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
        print(f"Sample PDF: {pages} pages, {len(data):,} bytes, {elapsed:.2f}s", flush=True)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(len(data), 30 * 1024)
        self.assertGreaterEqual(pages, 4)

    def test_missing_browser(self):
        missing = str(self.report.parent / "nonexistent-browser.exe")
        with patch.dict(os.environ, AI_KARUTE_BROWSER=missing):
            for options, expected in [((), 0), (("--require-pdf",), 1)]:
                with self.subTest(options=options):
                    result = self.render(*options)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    self.assertIn("HTML内の『PDFとして保存 / 印刷』ボタンからA4 PDF化できます", result.stderr)
                    self.assertFalse(self.pdf.exists())

    @patch.object(render_pdf, "find_browser", return_value="chrome")
    def test_retry_and_preserve_existing_pdf(self, _browser):
        previous = b"%PDF-" + b"A" * 12000
        replacement = b"%PDF-" + b"B" * 12000
        self.pdf.write_bytes(previous)

        def simulate(command, **kwargs):
            output = next(x.split("=", 1)[1] for x in command if x.startswith("--print-to-pdf="))
            if "--headless" in command:
                Path(output).write_bytes(second_attempt)
            return subprocess.CompletedProcess(command, 0)

        for second_attempt in (b"%PDF-incomplete", b"X" * 12000, replacement):
            with self.subTest(size=len(second_attempt)), patch.object(subprocess, "run", side_effect=simulate) as run:
                expected = second_attempt == replacement
                self.assertEqual(render_pdf.render_pdf(self.report, self.pdf), expected)
                self.assertEqual(run.call_count, 2)
                self.assertIn("--headless=new", run.call_args_list[0].args[0])
                self.assertIn("--headless", run.call_args_list[1].args[0])
                self.assertEqual(self.pdf.read_bytes(), replacement if expected else previous)

    def test_template_is_private_and_self_contained(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(html.count(PLACEHOLDER), 1)
        self.assertIn(f'<script id="karute-report-data" type="application/json">{PLACEHOLDER}</script>', html)
        self.assertNotRegex(html, r"(?i)<(?:script|link|img|iframe)\b[^>]*\b(?:src|href)\s*=")
        self.assertNotRegex(html, r"(?i)@import|url\s*\(|\.innerHTML|publicShare")
        self.assertNotRegex(html, r"(?i)#8b5cf6|#ec4899|Peter\s+Yang|/wrapped|着想元")
        self.assertNotRegex(html, r"[✚✙✛✜➕]|[+十]\s*</(?:text|span)>")
        logo = re.search(r'<svg\b[^>]*class="logo".*?</svg>', html, re.S)
        self.assertIsNotNone(logo)
        self.assertEqual(logo.group().count("<rect"), 1)
        self.assertNotRegex(logo.group(), r"<(?:path|line|text)\b")
        pulse = re.search(r'<polyline points="([^"]+)"', logo.group())
        self.assertIsNotNone(pulse)
        points = [tuple(map(float, pair.split(","))) for pair in pulse.group(1).split()]
        self.assertTrue(all(a[0] < b[0] for a, b in zip(points, points[1:])))
        self.assertTrue(min(y for _, y in points) < points[0][1] < max(y for _, y in points))


if __name__ == "__main__":
    unittest.main()
