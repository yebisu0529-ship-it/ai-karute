import itertools
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ai-karute" / "scripts"
SAMPLE = ROOT / "examples" / "sample_minato.json"
sys.path.insert(0, str(SCRIPTS))
from types_catalog import AI_MBTI_TYPES, check_public_safety, validate_karute_data
from build import escape_json_for_script


def sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


class CatalogTests(unittest.TestCase):
    def test_all_sixteen_types_have_complete_entries(self):
        codes = {"".join(chars) for chars in itertools.product("DC", "SV", "AT", "FM")}
        self.assertEqual(set(AI_MBTI_TYPES), codes)
        for code, entry in AI_MBTI_TYPES.items():
            with self.subTest(code=code):
                self.assertEqual(entry["code"], code)
                for key in ("name", "shortName", "summary", "aiQuote", "bestAiPartner", "pitfallWithAi"):
                    self.assertTrue(entry[key].strip(), key)

    def test_minato_is_valid_for_public_output(self):
        data = sample()
        self.assertEqual(data["version"], "2.0")
        self.assertTrue(data["publicShare"]["publicSafe"])
        self.assertEqual(validate_karute_data(data), [])
        self.assertEqual(check_public_safety(data["publicShare"]), [])

    def test_shallow_report_is_rejected(self):
        data = sample()
        data["report"]["executiveSummary"]["overview"] = "短い要約。"
        self.assertIn("executiveSummary.overview", "\n".join(validate_karute_data(data)))

    def test_public_and_report_types_must_match(self):
        data = sample()
        data["publicShare"]["aiMbtiCode"] = "DSAF"
        data["publicShare"]["axes"][0]["scoreLeft"] = 70
        self.assertIn("must match report.aiMbtiAnalysis.code", "\n".join(validate_karute_data(data)))

    def test_axis_conflict(self):
        data = sample()
        axis = data["publicShare"]["axes"][0]
        axis["scoreLeft"] = 0 if axis["scoreLeft"] >= 50 else 100
        self.assertIn("publicShare.axes", "\n".join(validate_karute_data(data)))

    def test_reject_url_in_post(self):
        data = sample()
        data["publicShare"]["xShare"]["postText"] += "\nhttps://example.org/karute"
        self.assertTrue(any("xShare.postText" in e for e in validate_karute_data(data)))

    def test_public_safety(self):
        for text, category in [
            (r"C:\Users\test\private.txt", "local_path"),
            ("/home/test/report", "local_path"),
            ("/mnt/c/Users/test/report", "local_path"),
            ("/c/Users/test/report", "local_path"),
            ("~/secret/report", "local_path"),
            ("/Volumes/Work/report", "local_path"),
            ("/var/log/app.log", "local_path"),
            ("sk-" + "x" * 24, "secret"),
            ("sk_live_" + "x" * 24, "secret"),
            ("ghp_" + "x" * 32, "secret"),
            ("glpat-" + "x" * 24, "secret"),
            ("hf_" + "x" * 24, "secret"),
            ("npm_" + "x" * 24, "secret"),
            ("AKIA" + "A" * 16, "secret"),
            ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijkl", "secret"),
            ("-----BEGIN PRIVATE KEY-----", "secret"),
            ("owner@example.org", "email"),
            ("192.168.3.4", "private_ip"),
            ("10.0.0.5", "private_ip"),
            ("社内限定の案件", "forbidden_term"),
        ]:
            with self.subTest(category=category, text=text):
                share = sample()["publicShare"]
                share["topTraps"][0]["detail"] = text
                issues = check_public_safety(share, ["社内限定"])
                self.assertTrue(any(category in issue for issue in issues), issues)

    def test_reject_unknown_keys_in_public_safe_mode(self):
        data = sample()
        data["publicShare"]["_evidence"] = "raw user message"
        data["publicShare"]["xShare"]["extraNote"] = "private note"
        errors = validate_karute_data(data)
        self.assertTrue(any("publicShare._evidence" in e for e in errors), errors)
        self.assertTrue(any("xShare.extraNote" in e for e in errors), errors)


class BuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.out = self.work / "output"
        self.report = self.out / "ai-karute-2026-report.html"
        self.public = self.out / "public" / "ai-karute-2026-public.html"
        self.post = self.public.parent / "x-post.txt"

    def build(self, *options, data=None, status=0):
        if data is None:
            source = "--sample"
        else:
            source = self.work / "input.json"
            source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "build.py"), str(source),
             "--out-dir", str(self.out), *options],
            cwd=self.work, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_sample_is_self_contained(self):
        result = self.build("--no-pdf", "--no-video", "--json")
        paths = json.loads(result.stdout)
        self.assertEqual(paths["reportFiles"], [str(self.report.resolve())])
        self.assertEqual(set(paths["publicFiles"]), {str(self.public.resolve()), str(self.post.resolve())})
        self.assertEqual(paths["files"], paths["reportFiles"] + paths["publicFiles"])
        self.assertEqual({f for f in self.out.rglob("*") if f.is_file()}, {self.report, self.public, self.post})
        for file in (self.report, self.public):
            html = file.read_text(encoding="utf-8")
            self.assertNotRegex(html.replace("http://www.w3.org/2000/svg", ""), r"(?i)https?://")
            self.assertNotRegex(html, r"""(?i)<(?:script|link|img|iframe)\b[^>]+(?:src|href)\s*=""")
            self.assertNotRegex(html, r"(?i)#(?:8b5cf6|ec4899)|@import\b|fetch\(|XMLHttpRequest|sendBeacon")
            self.assertNotRegex(html, r"(?i)Peter\s+Yang|/wrap[p]ed|着想[元]")
            self.assertNotIn("__KARUTE_", html)
        page = self.public.read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", page)
        self.assertIn('<canvas id="reelCanvas" width="1080" height="1080"', page)
        post = self.post.read_text(encoding="utf-8")
        share = sample()["publicShare"]["xShare"]
        self.assertIn(share["postText"], post)
        self.assertIn("#AIカルテ", post)
        self.assertIn(share["replyNote"], post)

    def test_private_report_and_public_kit_are_disjoint(self):
        data = sample()
        private = "PRIVATE_REPORT_ONLY_TOKEN_98765"
        data["report"]["executiveSummary"]["overview"] += private
        data["publicShare"]["xShare"]["postText"] += "PUBLIC_ONLY_TOKEN"
        self.build("--no-pdf", "--no-video", "--forbidden", private, data=data)
        self.assertIn(private.encode(), self.report.read_bytes())
        self.assertNotIn(b"PUBLIC_ONLY_TOKEN", self.report.read_bytes())
        for file in (self.public, self.post):
            self.assertNotIn(private.encode(), file.read_bytes())
            self.assertIn(b"PUBLIC_ONLY_TOKEN", file.read_bytes())
        for kind, file, keys in [
            ("public", self.public, ("period", "nextPeriod", "publicShare")),
            ("report", self.report, ("version", "period", "nextPeriod", "report")),
        ]:
            block = re.search(fr'<script id="karute-{kind}-data" type="application/json">(.*?)</script>',
                              file.read_text(encoding="utf-8"), re.S)
            self.assertIsNotNone(block)
            self.assertEqual(json.loads(block.group(1)), {key: data[key] for key in keys})

    def test_script_data_round_trip(self):
        data = {"text": "</script><script>alert(1)<!--<script>\u2028紙\u2029</ScRiPt>"}
        payload = escape_json_for_script(data)
        self.assertIn(r"<\/script>", payload)
        self.assertIn(r"\u2028", payload)
        self.assertIn(r"\u2029", payload)
        self.assertNotIn("<!--", payload)
        self.assertNotIn("</", payload)
        self.assertEqual(json.loads(payload), data)

    def test_script_escape_in_each_page(self):
        data = sample()
        probe = "</script><!--\u2028紙\u2029"
        data["report"]["profile"]["title"] = probe
        data["publicShare"]["title"] = probe
        self.build("--no-video", "--no-pdf", data=data)
        for file in (self.public, self.report):
            html = file.read_text(encoding="utf-8")
            self.assertIn(escape_json_for_script(probe), html)
            self.assertNotIn(probe, html)

    def test_post_avoids_duplicate_tags(self):
        data = sample()
        data["publicShare"]["xShare"]["postText"] = "今年の #AIカルテ"
        data["publicShare"]["xShare"]["hashtags"] = ["AIカルテ", "#AIカルテ", "#New", "new"]
        self.build("--no-video", "--no-pdf", data=data)
        post = self.post.read_text(encoding="utf-8")
        self.assertEqual(post.count("#AIカルテ"), 1)
        self.assertEqual(post.lower().count("#new"), 1)

    def test_check_writes_nothing(self):
        self.build("--check")
        self.assertFalse(self.out.exists())

    def test_invalid_data_writes_nothing(self):
        data = sample()
        data["report"]["profile"]["title"] = ""
        data["publicShare"]["xShare"]["postText"] = "https://example.org"
        result = self.build(data=data, status=1)
        self.assertIn("profile.title", result.stderr)
        self.assertIn("xShare.postText", result.stderr)
        self.assertFalse(self.out.exists())

    def test_unsafe_data_writes_nothing(self):
        for text, category in [("sk-" + "Z" * 24, "secret"), ("限定案件", "forbidden_term"),
                               ("https://example.org", "URL")]:
            with self.subTest(category=category):
                data = sample()
                data["publicShare"]["title"] = text
                result = self.build("--forbidden", "秘密,限定案件,例外", data=data, status=1)
                self.assertIn(category, result.stderr)
                self.assertFalse(self.out.exists())

    def test_period_cannot_escape_output_directory(self):
        for period in ("a/../../outside", r"..\outside", "..", "20..26", "20/26", r"20\26"):
            with self.subTest(period=period):
                data = sample()
                data["period"] = period
                self.build("--no-video", data=data, status=1)
                self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
