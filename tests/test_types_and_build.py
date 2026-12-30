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
        self.assertTrue(sample()["publicSafe"])
        self.assertEqual(validate_karute_data(sample()), [])
        self.assertEqual(check_public_safety(sample()), [])

    def test_axis_conflict(self):
        data = sample()
        axis = data["aiMbti"]["axes"][0]
        axis["scoreLeft"] = 0 if axis["scoreLeft"] >= 50 else 100
        self.assertTrue(any("aiMbti.code" in e for e in validate_karute_data(data)))

    def test_reject_url_in_post(self):
        data = sample()
        data["xShare"]["postText"] += "\nhttps://example.org/karute"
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
                issues = check_public_safety({"nested": [text]}, ["社内限定"])
                self.assertTrue(any(category in issue for issue in issues), issues)

    def test_reject_unknown_keys_in_public_safe_mode(self):
        data = sample()
        data["_evidence"] = "raw user message"
        data["profile"]["extraNote"] = "private note"
        errors = validate_karute_data(data)
        self.assertTrue(any("$._evidence" in e for e in errors), errors)
        self.assertTrue(any("profile.extraNote" in e for e in errors), errors)


class BuildTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.out = self.work / "output"
        self.report = self.out / "ai-karute-2026.html"
        self.post = self.out / "x-post.txt"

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
        result = self.build("--no-video", "--json")
        self.assertEqual(set(json.loads(result.stdout)["files"]),
                         {str(self.report.resolve()), str(self.post.resolve())})
        html = self.report.read_text(encoding="utf-8")
        self.assertNotRegex(html, r"""(?i)<(?:script|link)\b[^>]+(?:src|href)\s*=\s*['"]?(?:https?:)?//""")
        self.assertNotRegex(html, r"(?i)#(?:8b5cf6|ec4899)|@import\b")
        self.assertNotIn("__KARUTE_DATA_JSON__", html)
        self.assertIn('<canvas id="reelCanvas" width="1080" height="1080"', html)
        post = self.post.read_text(encoding="utf-8")
        share = sample()["xShare"]
        self.assertIn(share["postText"], post)
        self.assertIn("#AIカルテ", post)
        self.assertIn(share["replyNote"], post)

    def test_script_data_round_trip(self):
        data = sample()
        data["profile"]["title"] = "</script><script>alert(1)"
        data["profile"]["essence"] = "<!--<script>\u2028紙\u2029</ScRiPt>"
        self.build("--no-video", data=data)
        html = self.report.read_text(encoding="utf-8")
        block = re.search(r'<script id="karute-data" type="application/json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(block)
        payload = block.group(1)
        self.assertIn(r"<\/script>", payload)
        self.assertIn(r"\u2028", payload)
        self.assertIn(r"\u2029", payload)
        self.assertNotIn("<!--", payload)
        self.assertEqual(json.loads(payload), data)

    def test_post_avoids_duplicate_tags(self):
        data = sample()
        data["xShare"]["postText"] = "今年の #AIカルテ"
        data["xShare"]["hashtags"] = ["AIカルテ", "#AIカルテ", "#New", "new"]
        self.build("--no-video", data=data)
        post = self.post.read_text(encoding="utf-8")
        self.assertEqual(post.count("#AIカルテ"), 1)
        self.assertEqual(post.lower().count("#new"), 1)

    def test_check_writes_nothing(self):
        self.build("--check")
        self.assertFalse(self.out.exists())

    def test_invalid_data_writes_nothing(self):
        data = sample()
        data["profile"]["title"] = ""
        data["xShare"]["postText"] = "https://example.org"
        result = self.build(data=data, status=1)
        self.assertIn("profile.title", result.stderr)
        self.assertIn("xShare.postText", result.stderr)
        self.assertFalse(self.out.exists())

    def test_unsafe_data_writes_nothing(self):
        for text, category in [("sk-" + "Z" * 24, "secret"), ("限定案件", "forbidden_term")]:
            with self.subTest(category=category):
                data = sample()
                data["profile"]["title"] = text
                result = self.build("--forbidden", "秘密,限定案件,例外", data=data, status=1)
                self.assertIn(category, result.stderr)
                self.assertFalse(self.out.exists())

    def test_period_cannot_escape_output_directory(self):
        data = sample()
        data["period"] = "a/../../outside"
        self.build("--no-video", data=data, status=1)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
