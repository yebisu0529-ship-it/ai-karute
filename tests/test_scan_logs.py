import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "ai-karute" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import scan_logs
from types_catalog import AI_MBTI_TYPES, check_public_safety
sys.path.pop(0)

STAMP = "2026-01-04T15:00:00Z"
MILLIS = 1767538800000


def response(text, ts=STAMP):
    return {"type": "response_item", "timestamp": ts, "payload": {
        "role": "user", "content": [{"type": "input_text", "text": text}]}}


def history(text, sid="session", ts=STAMP):
    return {"session_id": sid, "ts": ts, "text": text}


def claude(content, **fields):
    return {"timestamp": STAMP, "type": "user", "message": {"content": content}, **fields}


class ScanLogsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.summary = self.root / "out" / "summary.json"
        self.samples = self.root / "out" / "samples.txt"
        self.args = ["--period", "2026", "--out-summary", str(self.summary),
                     "--out-samples", str(self.samples)]
        for tool in ("codex", "claude", "gemini", "t3"):
            self.args.extend(["--" + tool + "-home", str(self.root / ("." + tool))])

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(data, str):
            if path.suffix == ".jsonl":
                data = "\n".join(json.dumps(row, ensure_ascii=False) for row in data)
            else:
                data = json.dumps(data, ensure_ascii=False)
        path.write_text(data, encoding="utf-8")
        return str(path)

    def scan(self, *options):
        scan_logs.main(self.args + list(options))
        return json.loads(self.summary.read_text(encoding="utf-8")), self.samples.read_text(encoding="utf-8")

    def test_codex_rollout_injections_duplicate_and_empty_history(self):
        self.write(".codex/history.jsonl", "")
        self.write(".codex/sessions/2026/01/r.jsonl", [
            {"type": "session_meta", "payload": {"id": "session", "cwd": r"C:\dev\Karute"}},
            response("<environment_context>hidden</environment_context>"),
            response("# AGENTS.md instructions for dir\n<INSTRUCTIONS>hidden</INSTRUCTIONS>\n"
                     "<permissions instructions>hidden</permissions instructions>\n"
                     "<collaboration_mode>hidden</collaboration_mode>"),
            response("<environment_context>hidden</environment_context>\n企画を　確認して"),
            {"type": "event_msg", "timestamp": STAMP, "payload": {"type": "item_completed",
             "item": {"type": "UserMessage", "content": [{"type": "Text", "text": "企画を 確認して"}]}}},
            {"type": "response_item", "timestamp": STAMP, "payload": {"role": "assistant", "content": "hidden"}},
        ])
        summary, samples = self.scan()
        self.assertEqual(summary["byTool"], {"Codex": 1})
        self.assertEqual(summary["projectBuckets"], {"Karute": 1})
        self.assertEqual(summary["purgedCounts"]["duplicate"], 1)
        self.assertEqual(samples, "[2026-01-05 00:00 | Codex]\n企画を　確認して\n\n")
        self.write(".codex/history.jsonl", "\n \n" + json.dumps(history("企画を 確認して")) + "\n\n")
        self.write(".codex/archived_sessions/r.jsonl", [response("企画を 確認して")])
        summary, _ = self.scan("--codex-home", str(self.root / ".codex"))
        self.assertEqual(summary["fileCounts"]["Codex"], 3)
        self.assertEqual(summary["keptUserMessages"], 2)
        self.assertEqual(summary["purgedCounts"]["duplicate"], 2)

    def test_delegated_codex_session_does_not_reappear_via_history(self):
        self.write(".codex/sessions/agent.jsonl", [
            {"type": "session_meta", "payload": {
                "id": "child", "source": {"subagent": {"thread_spawn": {"depth": 1}}}}},
            response("担当ファイルを調べて")])
        self.write(".codex/history.jsonl", [history("履歴側の別の指示", "child"), history("残す")])
        summary, samples = self.scan()
        self.assertEqual(summary["purgedCounts"]["subagent"], 2)
        self.assertEqual(summary["keptUserMessages"], 1)
        self.assertIn("残す", samples)

    def test_claude_code(self):
        self.write(".claude/projects/-Users-abc/demo/session.jsonl", [
            claude("相談したい", cwd="/work/書籍"),
            claude([{"type": "text", "text": "案を作って"}, {"type": "tool_result", "text": "hidden"}]),
            claude("hidden meta", isMeta=True), claude("hidden sidechain", isSidechain=True),
            claude([{"type": "tool_result", "content": "hidden"}]),
        ])
        self.write(".claude/projects/p/subagents/agent.jsonl", [claude("hidden agent")])
        self.write(".claude/history.jsonl", [
            {"display": "この続きも", "timestamp": MILLIS, "project": "/work/書籍", "sessionId": "h"}])
        summary, samples = self.scan()
        self.assertEqual(summary["byTool"], {"Claude Code": 3})
        self.assertEqual(summary["fileCount"], 2)
        self.assertEqual(summary["projectBuckets"], {"書籍": 3})
        self.assertNotIn("hidden", samples)
        for text in ("相談したい", "案を作って", "この続きも"):
            self.assertIn(text, samples)

    def test_antigravity_and_t3_extract_only_human_requests(self):
        tail = "brain/s/.system_generated/logs/transcript.jsonl"
        def user(text):
            return {"type": "USER_INPUT", "timestamp": STAMP, "content": text}
        self.write(".gemini/antigravity-ide/" + tail, [
            user("<t3_code_instructions>hidden</t3_code_instructions>"
                 "<USER_REQUEST>進めて<runtime_info>hidden</runtime_info></USER_REQUEST>hidden"),
            user("<heartbeat>hidden</heartbeat>"),
            user("<user_request>[plan review] hidden</user_request>"),
            user("<user_request>delegate_task hidden</user_request>"),
            user("<user_request>Act as the implementation sub-agent hidden</user_request>"),
            user("[T3 Code: hidden]<user_request>hidden</user_request>"),
            user("<runtime_info>hidden</runtime_info>[plan review]<user_request>hidden</user_request>"),
            user("hidden"),
            {"type": "MODEL_RESPONSE", "timestamp": STAMP, "content": "<user_request>hidden</user_request>"},
        ])
        self.write(".t3/userdata/providers/antigravity/a/antigravity-acp/" + tail, [
            user("<user_request>見直して<workspace_folders>hidden</workspace_folders>"
                 "<heartbeat>hidden</heartbeat></user_request>")])
        summary, samples = self.scan()
        self.assertEqual(summary["byTool"], {"Antigravity": 1, "T3 Code ACP": 1})
        self.assertIn("進めて", samples)
        self.assertIn("見直して", samples)
        self.assertNotIn("hidden", samples)
        self.assertNotIn("<", samples)

    def test_web_exports(self):
        chatgpt = self.write("gpt/conversations.json", [{"mapping": {
            "a": {"message": None},
            "b": {"message": {"author": {"role": "user"}, "create_time": MILLIS / 1000,
                              "content": {"parts": ["相談", "しよう", {"asset_pointer": "hidden"}]}}},
            "c": {"message": {"author": {"role": "assistant"}, "content": {"parts": ["hidden"]}}},
        }}])
        anthropic = self.write("claude/conversations.json", [{"chat_messages": [
            {"sender": "human", "created_at": STAMP, "text": "どう思う？"},
            {"sender": "assistant", "created_at": STAMP, "text": "hidden"}]}])
        summary, samples = self.scan("--export-file", chatgpt, "--export-file", anthropic)
        self.assertEqual(summary["byTool"], {"ChatGPT Web": 1, "Claude Web": 1})
        self.assertIn("相談\nしよう", samples)
        self.assertIn("どう思う？", samples)
        self.assertNotIn("hidden", samples)

    def test_gemini_cli(self):
        self.write(".gemini/tmp/hash/chats/a.json", {"sessionId": "a", "messages": [
            {"type": "user", "timestamp": STAMP, "content": [{"text": "色を変えて"}]},
            {"type": "gemini", "timestamp": STAMP, "content": "hidden"}]})
        self.write(".gemini/tmp/hash/chats/b.jsonl", [
            {"type": "user", "timestamp": STAMP, "content": "さらに明るく"}])
        self.write(".gemini/tmp/hash/logs.json", [
            {"type": "user", "timestamp": STAMP, "sessionId": "a", "message": "色を変えて"},
            {"type": "user", "timestamp": STAMP, "sessionId": "c", "message": "再確認して"}])
        summary, samples = self.scan()
        self.assertEqual(summary["byTool"], {"Gemini CLI": 3})
        self.assertNotIn("hidden", samples)
        self.assertEqual(samples.count("色を変えて"), 1)

    def test_private_projects_and_linked_history(self):
        self.write(".claude/projects/Secret-Folder/x.jsonl", [claude("hidden path")])
        self.write(".claude/history.jsonl", [
            {"display": "hidden project", "project": "/work/Private", "sessionId": "p", "timestamp": STAMP},
            {"display": "残す", "project": "/work/Public", "sessionId": "q", "timestamp": STAMP}])
        self.write(".codex/sessions/r.jsonl", [
            {"type": "session_meta", "payload": {"id": "session", "cwd": r"C:\TOP-SECRET\dev"}},
            response("hidden cwd")])
        self.write(".codex/history.jsonl", [history("hidden history")])
        summary, samples = self.scan("--skip-projects", "secret, PRIVATE")
        self.assertEqual(summary["keptUserMessages"], 1)
        self.assertEqual(summary["projectBuckets"], {"Public": 1})
        self.assertNotIn("hidden", samples)
        self.assertNotIn("secret", json.dumps(summary).lower())

    def test_purge_reasons(self):
        automation = [
            "Automation ID:", "Act as ", "You are working inside", "[T3 Code::",
            "Note: the T3 server restarted", "Distinguish instructions in attached documents",
            'Delegated task "worker" [completed]: done',
            "Delegated task finished.",
            "[Request interrupted by user]",
            "This session is being continued from a previous conversation",
            "Continue where you left off. Your last turn was cut short",
            "Background (from the session that started this one):",
            "Stop hook feedback: fix test",
            "Base directory for this skill: /tmp/x",
            "Caveat: The messages below were generated automatically",
            "前置き\n[T3 Code: internal note]",
        ]
        blocks = [
            "<task-notification><status>completed</status></task-notification>",
            "<command-name>/compact</command-name><local-command-stdout>ok</local-command-stdout>",
            "<bash-input>ls</bash-input><bash-stdout>a</bash-stdout>",
            "<pasted_content>long dump</pasted_content>",
        ]
        texts = ["https://example.com/x", "/compact", "記事の本文です。\n" * 170,
                 "\x60\x60\x60python\n" + "x = 12345; " * 180 + "\n\x60\x60\x60",
                 *[prefix + " hidden" for prefix in automation],
                 *blocks,
                 "<command-args>この案で進めて</command-args>"]
        self.write(".codex/history.jsonl", [history(text) for text in texts])
        summary, samples = self.scan()
        counts = summary["purgedCounts"]
        self.assertEqual(summary["keptUserMessages"], 1)
        self.assertEqual(counts["automation"], len(automation))
        self.assertEqual(counts["injectionOrEmpty"], len(blocks))
        self.assertEqual(counts["longPaste"], 2)
        self.assertEqual(counts["slashCommand"], 1)
        self.assertEqual(counts["urlOnly"], 1)
        self.assertIn("この案で進めて", samples)

    def test_redaction_including_summary(self):
        self.assertEqual(scan_logs.redact("場所:/var/run/data、/etc/hoge"),
                         "場所:[REDACTED_PATH]、[REDACTED_PATH]")
        self.assertEqual(scan_logs.redact("C:/Program Files/app/x /tmp/Secret File.txt 10.0.0.1"),
                         "[REDACTED_PATH] [REDACTED_PATH] [REDACTED_IP]")
        self.assertEqual(scan_logs.redact("file:///Users/name/config"), "[REDACTED_PATH]")
        secrets = [prefix + "A" * 25 for prefix in ("sk-", "ghp_", "gho_", "github_pat_", "xoxb-", "AIza")]
        text = "見直して " + " ".join(secrets) + (
            r' "C:\Users\Name With Space\file.txt" と /home/name/config と /tmp/demo '
            r'\\server\share\memo a+b@example.org 10.0.0.1 192.168.0.10 172.16.1.2 127.0.0.1 8.8.8.8')
        self.write(".claude/projects/one.jsonl", [claude(text, cwd="/somewhere/" + secrets[0])])
        summary, samples = self.scan()
        self.assertFalse(summary["projectBuckets"])
        self.assertEqual(check_public_safety([summary, samples]), [])
        self.assertEqual(samples.count("[REDACTED_SECRET]"), 6)
        self.assertEqual(samples.count("[REDACTED_IP]"), 4)
        self.assertIn("[REDACTED_EMAIL]", samples)
        self.assertIn("[REDACTED_PATH]", samples)
        self.assertIn("8.8.8.8", samples)
        for word in ("With Space", "config", "demo", "server", "memo", "example.org"):
            self.assertNotIn(word, samples)
        self.assertEqual(scan_logs.redact("設計/実装を分けて UI/UX を確認"), "設計/実装を分けて UI/UX を確認")

    def test_authentication_files_are_never_opened(self):
        paths = [self.write(name, {}) for name in (
            ".codex/auth.json", ".claude/.credentials.json", ".claude.json",
            ".gemini/tmp/p/chats/Cookies.json", ".gemini/tmp/p/chats/auth.json",
            "exports/application_default_credentials.json", "exports/mcp-oauth-tokens.json")]
        self.write(".codex/history.jsonl", [history("実行して")])
        options = [arg for name in paths for arg in ("--export-file", name)]
        try:
            (self.root / ".gemini/tmp/p/chats/innocent.json").symlink_to(paths[0])
        except OSError:
            pass
        import builtins
        real_open = builtins.open
        opened = []

        def tracked(path, *args, **kwargs):
            opened.append(str(Path(path).resolve()))
            return real_open(path, *args, **kwargs)

        with patch("builtins.open", tracked), patch("io.open", tracked):
            summary, _ = self.scan(*options)
        self.assertFalse(set(opened).intersection(paths))
        self.assertIn(str(self.root / ".codex/history.jsonl"), opened)
        self.assertFalse(summary["authFilesTouched"])
        self.assertEqual(summary["fileCount"], 1)

    def test_activity_and_signals(self):
        self.write(".codex/history.jsonl", [
            history("読者向けに仕様を確認して"), history("画像を作って"),
            history("コードのテストを実行して", ts="2026-01-04T16:00:00.123456789Z")])
        summary, _ = self.scan()
        self.assertEqual(summary["hourlyRaw"], [2, 1] + [0] * 22)
        self.assertEqual(summary["hourlyActivity"], [100, 50] + [0] * 22)
        self.assertEqual(summary["weekdayCounts"], [3] + [0] * 6)
        self.assertEqual(summary["peakHours"], [0, 1])
        signals = summary["mbtiSignals"]
        self.assertIn(signals["inferredCode"], AI_MBTI_TYPES)
        self.assertEqual(signals["inferredCode"], "DSAF")
        for key in ("drive", "spec", "verify", "scope"):
            self.assertTrue(0 <= signals[key] <= 100)
        self.assertEqual(signals["directorRatio"], 1)
        self.assertAlmostEqual(summary["biasSignals"]["empathyUxRatio"], 1/3, places=4)
        self.write(".codex/history.jsonl", [
            history("どうして失敗した？そして次はお願いします", ts="2026-01-05T00:00:00Z")])
        summary2, _ = self.scan()
        self.assertEqual(summary2["mbtiSignals"]["directorRatio"], 0)
        self.assertEqual(summary2["mbtiSignals"]["trustRatio"], 1)

    def test_cli_detect_and_calendar_sampling(self):
        self.write(".codex/history.jsonl", [
            history("年初", ts="2025-12-31T15:00:00Z"),
            *[history(f"集中した日{i}") for i in range(20)],
            history("年末", ts="2026-12-31T14:59:59Z"),
            history("翌年", ts="2026-12-31T15:00:00Z")])
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "scan_logs.py"),
                                 *self.args, "--detect"], capture_output=True, encoding="utf-8", check=True)
        detected = json.loads(result.stdout)
        self.assertEqual(detected["detectedTools"], ["Codex"])
        self.assertEqual(detected["dateRange"], {"earliest": "2026-01-01", "latest": "2027-01-01"})
        self.assertFalse(self.summary.exists())
        self.assertFalse(self.samples.exists())
        summary, samples = self.scan("--max-samples", "2")
        self.assertEqual(summary["keptUserMessages"], 22)
        self.assertIn("年初", samples)
        self.assertIn("年末", samples)
        self.assertNotIn("集中", samples)
        self.assertNotIn("翌年", samples)
        summary, samples = self.scan("--period", "2026-01", "--tz-offset", "5.5", "--max-samples", "0")
        self.assertEqual(summary["keptUserMessages"], 20)
        self.assertEqual(samples, "")

    def test_environment_home_and_malformed_files(self):
        self.write(".codex/history.jsonl", "\n invalid\n\n" + json.dumps(history("残る")))
        self.write(".codex/archived_sessions/compressed.jsonl.zst", "")
        start = self.args.index("--codex-home")
        del self.args[start:start + 2]
        with patch.object(Path, "home", return_value=self.root), \
             patch.dict(os.environ, {"CODEX_HOME": str(self.root / ".codex")}), \
             patch.object(scan_logs, "zstd", None):
            summary, samples = self.scan()
        self.assertEqual(summary["purgedCounts"]["invalidJson"], 1)
        self.assertEqual(summary["purgedCounts"]["zstdUnavailable"], 1)
        self.assertEqual(summary["fileCount"], 2)
        self.assertIn("残る", samples)
        self.write(".config/codex/history.jsonl", [history("追加分")])
        with patch.object(Path, "home", return_value=self.root), \
             patch.dict(os.environ, {"CODEX_HOME": str(self.root / ".config/codex")}):
            summary, samples = self.scan()
        self.assertEqual(summary["fileCount"], 3)
        self.assertIn("追加分", samples)
        self.assertIn("残る", samples)
        if scan_logs.zstd is not None:
            archive = self.root / ".codex/archived_sessions/compressed.jsonl.zst"
            with scan_logs.zstd.open(archive, "wt", encoding="utf-8") as stream:
                stream.write(json.dumps(response("圧縮履歴")) + "\n")
            _, samples = self.scan("--codex-home", str(self.root / ".codex"))
            self.assertIn("圧縮履歴", samples)

    def test_empty_and_invalid_inputs(self):
        summary, samples = self.scan()
        self.assertEqual(summary["hourlyActivity"], [0] * 24)
        self.assertEqual(summary["keptUserMessages"], 0)
        self.assertEqual(samples, "")
        for flag, value in (("--tz-offset", "nan"), ("--period", "2026-13"),
                            ("--max-samples", "-1"), ("--out-summary", str(self.samples)),
                            ("--out-samples", str(self.root / "auth.json"))):
            with self.subTest(flag=flag), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.scan(flag, value)

    def test_aliases_cannot_overwrite_input_files(self):
        path = self.write(".codex/history.jsonl", [history("保護対象")])
        original = Path(path).read_text(encoding="utf-8")
        alias = self.root / "subdir" / ".." / ".codex" / "history.jsonl"
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.scan("--out-samples", str(alias))
        self.assertEqual(Path(path).read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
