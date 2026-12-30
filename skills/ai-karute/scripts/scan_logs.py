"""Read local conversation logs and produce private, redacted analysis inputs."""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, Optional

from types_catalog import AI_MBTI_AXES

try:
    from compression import zstd
except ImportError:
    zstd = None

READ_ERRORS = (OSError, EOFError, UnicodeError, ValueError, RecursionError)
if zstd is not None:
    READ_ERRORS += (zstd.ZstdError,)


@dataclass(frozen=True)
class Message:
    tool: str
    session: str
    timestamp: object
    project: str
    text: Optional[str]
    delegated: bool = False


@dataclass(frozen=True)
class Sample:
    time: datetime
    tool: str
    project: str
    text: str


PROTECTED = re.compile(
    r"^(?:\.?(?:auth|credentials?|oauth_creds|tokens?|secrets?|api_key)(?:\.|$)|"
    r".*(?:credentials?|oauth|tokens?|secrets?).*\.json$|"
    r"\.?(?:settings|config)\.json$|.*cookies?(?:[. -]|$)|\.claude\.json$|\.env(?:\.|$))", re.I
)
SECRET = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|"
    r"(?<![A-Za-z0-9])(?:sk-|sk_(?:live|test)_|gh[opusr]_|github_pat_|glpat-|hf_|npm_|xox[baprs]-|AIza)[A-Za-z0-9_-]{12,}|"
    r"\bAKIA[0-9A-Z]{16}\b|"
    r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IP = re.compile(r"(?<!\d)(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\d)")
PATH_START = r"(?:file:/+|(?<![a-zA-Z0-9])[A-Za-z]:[\\/](?!/)|\\\\|(?<![a-zA-Z0-9_/])/(?=[A-Za-z0-9._~-]+[/.])|~[\\/])"
PATH_WORD = r"""[^\s"'<>|、。，；「」【】\x60]+"""
LOCAL_PATH = re.compile(
    r"""(["'])""" + PATH_START + r"""[^\r\n]*?\1|"""
    + PATH_START + PATH_WORD
    + r"(?:[ \t]+(?![A-Za-z]:|[/\\]|\S*@)(?=\S+(?:[/\\]|\.[a-zA-Z]{1,8}\b))" + PATH_WORD + r")*"
)
BLOCK = re.compile(
    r"<(task-notification|local-command-[a-z]+|command-name|command-message|"
    r"bash-(?:input|stdout|stderr)|user_shell_command|teammate-message|pasted_content|skill|ide_[a-z_]+|"
    r"environment_context|permissions[^>\s]*|instructions|collaboration_mode|"
    r"t3_code_instructions|runtime_info|workspace_folders|heartbeat|system[-_]reminder|"
    r"developer_instructions|user_instructions|system_instructions|turn_aborted|"
    r"t3_code_[\w-]+)\b[^>]*?(?:/\s*>|>.*?(?:</\1(?:\s+[^>]*)?>|$))", re.I | re.S
)
AGENTS_HEADER = re.compile(r"^#\s*AGENTS\.md[^\n]*(?:\n\s*(?=<instructions\b)|\Z)", re.I)
AUTOMATION = re.compile(
    r"^(?:Delegated task\b[^\n]*\[[a-z_ ]+\]|Delegated task finished\.|"
    r"\[Request interrupted by user|This session is being continued from|"
    r"Continue where you left off\. Your last turn was cut short|"
    r"Background \(from the session that started this one\):|"
    r"Stop hook feedback:|Base directory for this skill:|Caveat: The messages below|"
    r"Automation ID\s*:|Automation\s*:|Act as\s|You are working inside\b|"
    r"\[T3 Code\s*:|\[plan review\]|Note: the T3 server restarted|"
    r"Distinguish instructions in attached documents|#\s*AGENTS\.md\b|"
    r"(?:<|\[)?delegate_task\b|<subagent_notification\b|<heartbeat\b|"
    r"You are (?:a |an |the )?(?:sub[- ]?agent|implementation agent)\b)", re.I
)
REQUEST = re.compile(r"<user_request\s*>(.*?)</user_request\s*>", re.I | re.S)


def redact(text: str) -> str:
    def address(match):
        try:
            ip = ipaddress.ip_address(match[0])
        except ValueError:
            return match[0]
        return "[REDACTED_IP]" if ip.is_private or ip.is_link_local else match[0]

    text = LOCAL_PATH.sub("[REDACTED_PATH]", text)
    if "@" in text:
        text = EMAIL.sub("[REDACTED_EMAIL]", text)
    text = SECRET.sub("[REDACTED_SECRET]", text)
    return IP.sub(address, text)


def clean(text: str, purged: Counter) -> Optional[str]:
    text = re.sub(r"[\ud800-\udfff]", "\ufffd", text).strip().lstrip("\ufeff").strip()
    text = BLOCK.sub("\n", AGENTS_HEADER.sub("", text)).strip()
    if re.search(r"^\[T3 Code\s*:", text, re.I | re.M):
        purged["automation"] += 1
        return None
    text = re.sub(r"</?command-args>", "", text).strip()
    if not text:
        purged["injectionOrEmpty"] += 1
    elif AUTOMATION.match(text):
        purged["automation"] += 1
    elif re.fullmatch(r"(?:https?://|www\.)\S+", text, re.I):
        purged["urlOnly"] += 1
    elif re.fullmatch(r"/[\w:.-]*", text):
        purged["slashCommand"] += 1
    elif len(text) > 1200 and (
        text.count("\n") >= 8 or text.count("\x60\x60\x60") >= 2 or "~~~" in text
        or len(re.findall(r"[^\w\s]", text)) > len(text) * 0.12
        or len(re.findall(r"[。！？]|[.!?]\s", text)) >= 8
        or len(set(text)) < 12
    ):
        purged["longPaste"] += 1
    else:
        return text
    return None


def local_time(value, tz: timezone) -> Optional[datetime]:
    try:
        if isinstance(value, str) and not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            value = re.sub(r"(\.\d{1,6})\d*", lambda m: m[1].ljust(7, "0"), value)
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(tz)
        seconds = float(value)
        return datetime.fromtimestamp(seconds / 1000 if seconds >= 1e11 else seconds, tz)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def objects(value):
    if isinstance(value, list):
        yield from (item for item in value if isinstance(item, dict))


def body(value) -> str:
    if isinstance(value, str):
        return value
    if not isinstance(value, list):
        return ""
    return "\n".join(
        part if isinstance(part, str) else part["text"]
        for part in value if isinstance(part, str) or (
            isinstance(part, dict) and part.get("type") in (None, "text", "input_text", "Text")
            and isinstance(part.get("text"), str)
        )
    )


def linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def safe_path(path: Path) -> bool:
    for p in reversed((path, *path.parents)):
        if sys.platform == "darwin" and str(p) in ("/tmp", "/var"):
            continue
        if PROTECTED.match(p.name) or linked(p):
            return False
    return True


def absolute(path: Path) -> Path:
    return Path(os.path.abspath(path.expanduser()))


def readable_log(path: Path) -> bool:
    try:
        return safe_path(path) and path.is_file() and path.stat().st_nlink == 1
    except OSError:
        return False


def sources(args):
    home = Path.home()
    codex = args.codex_home or [home / ".codex"]
    if not args.codex_home and os.environ.get("CODEX_HOME"):
        codex.append(Path(os.environ["CODEX_HOME"]))
    claude = args.claude_home or home / ".claude"
    gemini = args.gemini_home or home / ".gemini"
    t3 = args.t3_home or home / ".t3"
    transcript = "brain/*/.system_generated/logs/transcript.jsonl"
    patterns = []
    for root in dict.fromkeys(map(absolute, codex)):
        patterns.extend(("Codex", root, pattern) for pattern in (
            "sessions/**/*.jsonl", "archived_sessions/*.jsonl",
            "archived_sessions/*.zst", "history.jsonl",
        ))
    patterns.extend([
        ("Claude Code", claude, "projects/**/*.jsonl"),
        ("Claude Code", claude, "history.jsonl"),
        ("Antigravity", gemini, "antigravity*/" + transcript),
        ("T3 Code ACP", t3, "userdata/providers/antigravity/*/antigravity-acp/" + transcript),
        ("Gemini CLI", gemini, "tmp/*/chats/*.json"),
        ("Gemini CLI", gemini, "tmp/*/chats/*.jsonl"),
        ("Gemini CLI", gemini, "tmp/*/logs.json"),
    ])
    seen = set()
    for tool, root, pattern in patterns:
        root = absolute(root)
        if not safe_path(root):
            continue
        for path in sorted(root.glob(pattern)):
            if tool == "Claude Code" and "subagents" in (p.lower() for p in path.relative_to(root).parts):
                continue
            if path not in seen and readable_log(path):
                seen.add(path)
                yield tool, path, pattern == "history.jsonl"
    for path in args.export_file:
        path = absolute(path)
        if path.suffix.lower() == ".json" and path not in seen and readable_log(path):
            seen.add(path)
            yield "Web", path, False


def documents(path: Path, purged: Counter):
    compressed = path.suffix == ".zst"
    if compressed and zstd is None:
        purged["zstdUnavailable"] += 1
        return
    try:
        with (zstd.open if compressed else open)(path, "rt", encoding="utf-8") as stream:
            if path.suffix.lower() == ".json":
                yield json.load(stream)
                return
            for line in stream:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    purged["invalidJson"] += 1
                    continue
                if isinstance(row, dict):
                    yield row
    except READ_ERRORS as exc:
        purged["invalidJson" if isinstance(exc, json.JSONDecodeError) else "unreadable"] += 1


def web_messages(data, path, files):
    conversations = data.get("conversations", [data]) if isinstance(data, dict) else data
    for index, conv in enumerate(objects(conversations)):
        session = str(conv.get("id") or conv.get("uuid") or f"{path}:{index}")
        project = conv.get("project") or conv.get("project_name") or ""
        if isinstance(project, dict):
            project = project.get("name", "")
        if isinstance(conv.get("mapping"), dict):
            files["ChatGPT Web"].add(path)
            for node in conv["mapping"].values():
                msg = node.get("message") if isinstance(node, dict) else None
                if not isinstance(msg, dict):
                    continue
                author, content = msg.get("author"), msg.get("content")
                if isinstance(author, dict) and author.get("role") == "user" and isinstance(content, dict):
                    ts = msg.get("create_time") or conv.get("create_time")
                    yield Message("ChatGPT Web", session, ts, str(project), body(content.get("parts")))
        if isinstance(conv.get("chat_messages"), list):
            files["Claude Web"].add(path)
            for msg in objects(conv["chat_messages"]):
                if msg.get("sender") == "human":
                    ts = msg.get("created_at") or conv.get("created_at")
                    yield Message("Claude Web", session, ts, str(project), body(msg.get("text")))


def gemini_messages(data, session, project):
    ts = None
    if isinstance(data, dict):
        session = data.get("sessionId") or session
        project = data.get("project") or data.get("cwd") or project
        ts = data.get("startTime")
        data = data.get("messages", data.get("logs", [data]))
    for msg in objects(data):
        if (msg.get("role") or msg.get("type")) != "user":
            continue
        content = msg.get("content", msg.get("message", msg.get("text")))
        if isinstance(content, dict):
            content = content.get("parts")
        yield Message("Gemini CLI", str(msg.get("sessionId") or session), msg.get("timestamp") or ts,
                      str(msg.get("cwd") or msg.get("project") or project), body(content))


def messages(tool, path, history, files, purged) -> Iterator[Message]:
    project = ""
    session = str(path)
    if tool != "Web":
        files[tool].add(path)
    for row in documents(path, purged):
        if tool == "Web":
            yield from web_messages(row, path, files)
            continue
        if tool == "Gemini CLI":
            if isinstance(row, dict):
                session = str(row.get("sessionId") or session)
                project = str(row.get("project") or row.get("cwd") or project)
                if project:
                    yield Message(tool, session, None, project, None)
            yield from gemini_messages(row, session, project)
            continue
        kind = row.get("type")
        ts = row.get("timestamp") or row.get("ts") or row.get("created_at") or row.get("createdAt") or row.get("time")
        cwd = row.get("cwd") or row.get("project")
        sid = row.get("session_id") or row.get("sessionId")
        if tool == "Codex":
            payload = row.get("payload")
            if history:
                text = body(row.get("text"))
            elif not isinstance(payload, dict):
                continue
            elif kind in ("session_meta", "turn_context"):
                if kind == "session_meta":
                    session = str(payload.get("id") or sid or session)
                project = str(payload.get("cwd") or cwd or project)
                source = payload.get("source")
                delegated = source == "subagent" or (isinstance(source, dict) and "subagent" in source)
                yield Message(tool, session, None, project, None, delegated)
                continue
            elif kind == "response_item" and payload.get("role") == "user":
                text = body(payload.get("content"))
            elif kind == "event_msg" and payload.get("type") == "item_completed":
                item = payload.get("item")
                if not isinstance(item, dict) or item.get("type") != "UserMessage":
                    continue
                text = body(item.get("content") or item.get("text") or item.get("message"))
            elif kind == "event_msg" and payload.get("type") == "user_message":
                text = body(payload.get("message"))
            else:
                continue
        elif tool == "Claude Code":
            if row.get("isMeta") or row.get("isSidechain"):
                continue
            if history:
                text = body(row.get("display"))
            elif kind == "user":
                msg = row.get("message")
                text = body(msg.get("content")) if isinstance(msg, dict) else ""
            else:
                continue
        else:
            if kind != "USER_INPUT":
                continue
            content = body(row.get("content"))
            unwrapped = BLOCK.sub("", content).strip()
            if AUTOMATION.match(content.strip()) or AUTOMATION.match(unwrapped):
                purged["automation"] += 1
                continue
            text = "\n".join(REQUEST.findall(unwrapped))
        yield Message(tool, str(sid or session), ts, str(cwd or project), text)


SIGNALS = {
    "director": r"(?<!どう)(?<!そ)(?<!と)(?<!対)(?<!関)(?<!ま)して|やって|作って|直して|頼む|ください|実行|実装|修正|必ず|禁止|\b(?:build|fix|make|implement|must)\b",
    "collab": r"相談|一緒|壁打ち|どう思|どうかな|考えよう|提案|教えて|[?？]|\b(?:suggest|discuss|together)\b",
    "spec": r"要件|仕様|条件|制約|形式|手順|以下|以内|以上|箇条書き|\d+[件字分秒]|(?:^|\n)\s*(?:[-*]|\d+[.)])\s|\b(?:spec|json|format)\b",
    "intuition": r"いい感じ|なんか|雰囲気|ざっくり|直感|とりあえず|試作|イメージ|\b(?:vibe|prototype)\b",
    "audit": r"確認|検証|根拠|出典|テスト|レビュー|正しい|本当|比較|\b(?:test|verify|review|check)\b",
    "trust": r"任せ|まかせ|そのまま|進めて|続けて|自動で|一気に|おねがい|お願い|\b(?:continue|proceed|go ahead)\b",
    "empathyUx": r"読者|読み手|ユーザ|利用者|初心者|相手|使いやす|読みやす|分かりやす|わかりやす|配慮|気持ち|UX|accessibility",
}
DOMAINS = (
    r"コード|実装|開発|テスト|バグ|python|api|git",
    r"デザイン|色|画像|動画|イラスト|音楽|UI|UX",
    r"文章|翻訳|執筆|記事|物語|台本|投稿",
    r"事業|戦略|企画|売上|営業|マーケ|予算",
    r"分析|研究|調査|統計|論文|学習",
    r"生活|旅行|料理|家族|運動|健康",
)


def signals(samples):
    counts = Counter()
    domains = Counter()
    for sample in samples:
        text = sample.text
        hits = {key for key, pattern in SIGNALS.items() if re.search(pattern, text, re.I)}
        counts.update(hits)
        if "director" in hits and len(text) <= 30:
            counts["shortCommand"] += 1
        domains.update(i for i, pattern in enumerate(DOMAINS) if re.search(pattern, text, re.I))
    total = len(samples) or 1

    def axis(left, right):
        return round(100 * (counts[left] + 1) / (counts[left] + counts[right] + 2))

    diversity = 1 - max(domains.values()) / sum(domains.values()) if domains else 0
    scores = {"drive": axis("director", "collab"), "spec": axis("spec", "intuition"),
              "verify": axis("audit", "trust"), "scope": round(100 * diversity) if domains else 50}
    scores["inferredCode"] = "".join(
        a["left"] if scores[a["key"]] >= 50 else a["right"] for a in AI_MBTI_AXES
    )
    for key in ("director", "collab", "spec", "intuition", "audit", "trust"):
        scores[key + "Ratio"] = round(counts[key] / total, 4)
    scores["multiDomainRatio"] = round(diversity, 4)
    bias = {key + "Ratio": round(counts[key] / total, 4) for key in ("shortCommand", "empathyUx")}
    return scores, bias


def public_name(project):
    name = re.split(r"[/\\]", project.rstrip("/\\"))[-1].strip()
    if re.fullmatch(r"[\w .+@-]{1,80}", name) and name not in (".", "..") and not name.startswith("."):
        if not name.startswith("-") and redact(name) == name:
            return name
    return ""


def scan(args, tz, inputs):
    purged = Counter()
    files = defaultdict(set)
    excluded = set()
    delegated = set()
    projects = {}
    candidates = []
    seen = set()
    skip = [word.strip().casefold() for word in args.skip_projects.split(",") if word.strip()]

    def skipped(value):
        return any(word in value.casefold() for word in skip)

    for tool, path, history in inputs:
        if skipped(str(path)):
            purged["skippedFiles"] += 1
            continue
        for msg in messages(tool, path, history, files, purged):
            key = (msg.tool, msg.session)
            if msg.delegated:
                delegated.add(key)
            if msg.project:
                if skipped(msg.project):
                    excluded.add(key)
                projects[key] = public_name(msg.project)
            if msg.text is None:
                continue
            dt = local_time(msg.timestamp, tz)
            if dt is None:
                purged["missingTimestamp"] += 1
                continue
            if not args.detect and not dt.date().isoformat().startswith(args.period):
                continue
            text = clean(msg.text, purged)
            if not text:
                continue
            normalized = " ".join(unicodedata.normalize("NFKC", text).split())
            digest = hashlib.sha256(normalized.encode("utf-8")).digest()
            if (key, digest) in seen:
                purged["duplicate"] += 1
                continue
            seen.add((key, digest))
            candidates.append((key, dt, "" if args.detect else redact(text)))

    samples = []
    for key, dt, text in candidates:
        if key in excluded:
            purged["skippedProject"] += 1
        elif key in delegated:
            purged["subagent"] += 1
        else:
            samples.append(Sample(dt, key[0], projects.get(key, ""), text))
    samples.sort(key=lambda sample: sample.time)
    first = samples[0].time.date().isoformat() if samples else None
    last = samples[-1].time.date().isoformat() if samples else None
    file_counts = {tool: len(paths) for tool, paths in files.items()}
    summary = {
        "detectedTools": sorted(files),
        "fileCounts": file_counts,
        "fileCount": len(set().union(*files.values())),
        "dateRange": {"earliest": first, "latest": last},
        "authFilesTouched": False,
        "purgedCounts": dict(purged),
    }
    if args.detect:
        return summary, []

    hours = [0] * 24
    days = [0] * 7
    for sample in samples:
        hours[sample.time.hour] += 1
        days[sample.time.weekday()] += 1
    mbti, bias = signals(samples)
    summary.update({
        "period": args.period,
        "tzOffsetHours": args.tz_offset,
        "byTool": dict(Counter(s.tool for s in samples)),
        "hourlyActivity": [round(100 * count / (max(hours) or 1)) for count in hours],
        "hourlyRaw": hours,
        "weekdayCounts": days,
        "peakHours": [h for h in sorted(range(24), key=hours.__getitem__, reverse=True)[:3] if hours[h]],
        "projectBuckets": dict(Counter(s.project for s in samples if s.project).most_common()),
        "keptUserMessages": len(samples),
        "mbtiSignals": mbti,
        "biasSignals": bias,
    })
    return summary, samples


def representative(samples, limit):
    if not limit or not samples:
        return
    if len(samples) <= limit:
        yield from samples
        return
    if limit == 1:
        yield samples[len(samples) // 2]
        return
    buckets = defaultdict(list)
    for sample in samples:
        buckets[sample.time.date()].append(sample)
    days = list(buckets)
    selected = []
    while len(selected) < limit:
        count = min(limit - len(selected), len(days))
        if count == 1:
            indices = [len(days) // 2]
        else:
            indices = [round(i * (len(days) - 1) / (count - 1)) for i in range(count)]
        for i in indices:
            selected.append(buckets[days[i]].pop(0))
        days = [day for day in days if buckets[day]]
    yield from sorted(selected, key=lambda s: s.time)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detect", action="store_true", help="Inventory all dates without writing files")
    parser.add_argument("--period", metavar="YYYY[-MM]")
    parser.add_argument("--tz-offset", type=float, default=9.0)
    parser.add_argument("--codex-home", type=Path, action="append", help="Override automatic Codex roots (repeatable)")
    for tool in ("claude", "gemini", "t3"):
        parser.add_argument("--" + tool + "-home", type=Path)
    parser.add_argument("--export-file", type=Path, action="append", default=[])
    parser.add_argument("--skip-projects", default="")
    parser.add_argument("--out-summary", type=Path, default=Path("summary.json"))
    parser.add_argument("--out-samples", type=Path, default=Path("samples.txt"))
    parser.add_argument("--max-samples", type=int, default=250)
    args = parser.parse_args(argv)
    if not -24 < args.tz_offset < 24 or args.max_samples < 0:
        parser.error("expected -24 < tz-offset < 24 and max-samples >= 0")
    tz = timezone(timedelta(hours=args.tz_offset))
    if args.period is None:
        args.period = str(datetime.now(tz).year)
    if not re.fullmatch(r"(?!0000)[0-9]{4}(?:-(?:0[1-9]|1[0-2]))?", args.period):
        parser.error("period must be YYYY or YYYY-MM")
    inputs = list(sources(args))
    if not args.detect:
        outputs = [absolute(p) for p in (args.out_summary, args.out_samples)]
        if len(set(outputs)) != 2 or any(not safe_path(p) for p in outputs):
            parser.error("choose distinct, non-sensitive output files without links")
        for path in outputs:
            if path.exists() and (not path.is_file() or path.stat().st_nlink > 1):
                parser.error("output must be a regular file without aliases")
        if any(path in outputs for _, path, _ in inputs):
            parser.error("refusing to overwrite an input log")
    summary, samples = scan(args, tz, inputs)
    if args.detect:
        print(json.dumps(summary, ensure_ascii=True, indent=2))
        return
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
    outputs[0].write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with outputs[1].open("w", encoding="utf-8") as stream:
        for sample in representative(samples, args.max_samples):
            stream.write(f"[{sample.time:%Y-%m-%d %H:%M} | {sample.tool}]\n{sample.text}\n\n")


if __name__ == "__main__":
    main()
