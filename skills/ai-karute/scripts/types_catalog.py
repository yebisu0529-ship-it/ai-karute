from __future__ import annotations

import ipaddress
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "1.0"

AI_MBTI_AXES: List[Dict[str, str]] = [
    {"key": "drive", "left": "D", "leftLabel": "総監督", "right": "C", "rightLabel": "伴走共創"},
    {"key": "spec", "left": "S", "leftLabel": "仕様構造", "right": "V", "rightLabel": "直観試作"},
    {"key": "verify", "left": "A", "leftLabel": "懐疑監査", "right": "T", "rightLabel": "信頼加速"},
    {"key": "scope", "left": "F", "leftLabel": "多刀流", "right": "M", "rightLabel": "一点深化"},
]

AI_MBTI_TYPES: Dict[str, Dict[str, str]] = {
    "DSAF": {
        "code": "DSAF",
        "name": "多面統率の設計参謀",
        "shortName": "設計参謀",
        "summary": "仕様を切り分けて複数のAIに並列実行させ、独立監査で仕上げる司令塔。",
        "aiQuote": "要件はカッチリしているのに、検品の目だけやたら鋭い。サボりが0.2秒でバレる。",
        "bestAiPartner": "設計・実装・監査の異モデル3役編成",
        "pitfallWithAi": "細部仕様と検品を同時並行しすぎて、自分の確認待ちがボトルネックになりやすい。",
    },
    "DSAM": {
        "code": "DSAM",
        "name": "鉄壁の仕様アーキテクト",
        "shortName": "仕様建築家",
        "summary": "一つの重要基盤に仕様と検査ゲートを敷き詰め、破綻しない成果物へ鍛え上げる。",
        "aiQuote": "曖昧な返事をした瞬間、根拠と境界条件の問い詰めが3連続で飛んでくる。",
        "bestAiPartner": "長文脈に強い実装役＋冷静な反証レビュー役",
        "pitfallWithAi": "完璧な設計図を練りすぎて、まず動かして確かめる一歩が遅れがち。",
    },
    "DSTF": {
        "code": "DSTF",
        "name": "高速ライン工場長",
        "shortName": "高速工場長",
        "summary": "明確な手順とテンプレで複数案件を同時に流し、AIを信じて圧倒的スループットを出す。",
        "aiQuote": "指示が箇条書きで綺麗すぎて作業が爆速。ただ稀に全自動で走り去って戻ってこない。",
        "bestAiPartner": "並列処理が速い軽量モデル＋定型ワークフロー",
        "pitfallWithAi": "前提ズレのまま並列化すると、間違った成果物まで量産されてしまう。",
    },
    "DSTM": {
        "code": "DSTM",
        "name": "一点突破の艦長",
        "shortName": "一点艦長",
        "summary": "勝負の1案件に明確な設計指針を与え、AIを全力推進させて一気に完成まで持っていく。",
        "aiQuote": "ゴールが一直線なので気持ちいい。たまには休憩させてくれと思いつつ全力で走っている。",
        "bestAiPartner": "主力コーディングAI1本＋自動テスト実行ループ",
        "pitfallWithAi": "勢いに任せて信頼を置きすぎると、エッジケースの取りこぼしに後から気づきやすい。",
    },
    "DVAF": {
        "code": "DVAF",
        "name": "多AI総監督",
        "shortName": "多AI総監督",
        "summary": "直観と美意識で複数案件を同時点火し、違う得意分野のAI同士で監査させて尖らせる。",
        "aiQuote": "初手は『いい感じで』なのに、仕上がりの違和感センサーが1px単位で容赦ない。",
        "bestAiPartner": "試作が速い発想役＋目と耳に強い独立監査役",
        "pitfallWithAi": "脳内の絶対基準が後出しになると、9割できた成果物ごと作り直しが増える。",
    },
    "DVAM": {
        "code": "DVAM",
        "name": "孤高の鬼ディレクター",
        "shortName": "鬼監督",
        "summary": "ひとつの作品や体験に高い審美眼で何度もダメ出しを入れ、妥協のない100点へ磨く。",
        "aiQuote": "『なんか違う』の一言に真実が宿る。方向が噛み合った時の賞賛が最高にご褒美。",
        "bestAiPartner": "マルチモーダル確認が得意な視覚・表現重視モデル",
        "pitfallWithAi": "言葉にしにくい理想像を追い続けると、公開タイミングが無限に後ろ倒しになる。",
    },
    "DVTF": {
        "code": "DVTF",
        "name": "爆速プロトタイプ開拓者",
        "shortName": "爆速開拓者",
        "summary": "閃きをその場でAIに丸投げして形にし、次々と新しい実験作を世に放つ発明家。",
        "aiQuote": "朝起きたら昨日の別案件がもう3つ増えていて、こちらは全力で追いかけている。",
        "bestAiPartner": "1ファイル即試作に強いスピード型モデル",
        "pitfallWithAi": "作るスピードが整理・保守を上回り、完成間近の宝物が倉庫で眠りやすい。",
    },
    "DVTM": {
        "code": "DVTM",
        "name": "熱血の単独プロデューサー",
        "shortName": "熱血P",
        "summary": "これと決めた1本のビジョンをAIに委ね、勢いと熱量で一気にデモから公開まで押し切る。",
        "aiQuote": "『とりあえず作ろう』の推進力が凄まじい。勢いに乗って細かい前提を飛ばしがち。",
        "bestAiPartner": "実装と文章を両方こなす万能パートナー",
        "pitfallWithAi": "熱量が冷める前か公開前に確認を省くと、思わぬ事実誤認やバグが残りやすい。",
    },
    "CSAF": {
        "code": "CSAF",
        "name": "冷静な編集デスク",
        "shortName": "編集デスク",
        "summary": "AIと論点を整理しながら複数テーマを横断し、一次情報と構造の検証で品質を担保する。",
        "aiQuote": "会話は丁寧なのに、数値の出典や論理の飛びをサラッと突いてきて背筋が伸びる。",
        "bestAiPartner": "調査・引用確認が得意なリサーチ特化AI",
        "pitfallWithAi": "確認事項を丁寧に広げすぎて、結論を出す前に調査自体が長引きやすい。",
    },
    "CSAM": {
        "code": "CSAM",
        "name": "深掘りの壁打ち参謀",
        "shortName": "壁打ち参謀",
        "summary": "1つの難題に対してAIと往復対話し、仮説と反証を構造化しながら解を研ぎ澄ます。",
        "aiQuote": "急がず焦らず、それでいて甘えを許さない。いちばん知的な議論ができる相手。",
        "bestAiPartner": "推論力が深く反論にも誠実に応える長考モデル",
        "pitfallWithAi": "議論の完成度を上げすぎて、現実世界でのテスト投入が遅くなりがち。",
    },
    "CSTF": {
        "code": "CSTF",
        "name": "自在な知的マネージャー",
        "shortName": "知的マネ",
        "summary": "段取りと相談のバランスが良く、AIを優秀な部下として多ジャンルの実務を軽やかに回す。",
        "aiQuote": "背景も目的も丁寧に共有してくれるので、初手から90点の提案がしやすい。",
        "bestAiPartner": "日常・仕事・企画を横断できる汎用アシスタント",
        "pitfallWithAi": "気持ちよく合意が進みやすいため、AIのもっともらしい誤りをそのまま採用しやすい。",
    },
    "CSTM": {
        "code": "CSTM",
        "name": "丁寧な研究パートナー",
        "shortName": "研究相棒",
        "summary": "1つのテーマを順序立てて相談し、AIとの協働で着実に知識や作品を積み上げる。",
        "aiQuote": "ステップを一緒に確認してくれる安心感の塊。たまに前提を疑う回を作るとさらに伸びる。",
        "bestAiPartner": "解説が丁寧で文脈保持の長い対話モデル",
        "pitfallWithAi": "手順の安心感を優先するあまり、想定外の近道や別解を試す機会が減りがち。",
    },
    "CVAF": {
        "code": "CVAF",
        "name": "審美眼の共同演出家",
        "shortName": "共同演出家",
        "summary": "雑談と直観から多方面のアイデアを引き出し、違和感の言語化で独自の世界観に仕上げる。",
        "aiQuote": "感性のアンテナが高くて楽しい。こちらの凡庸なテンプレ提案が一瞬でボツになる。",
        "bestAiPartner": "表現の振れ幅が大きい創作系＋冷静な批評系AI",
        "pitfallWithAi": "案を広げる楽しさが勝ち、1案を最後まで絞り切る局面でエネルギーを使いやすい。",
    },
    "CVAM": {
        "code": "CVAM",
        "name": "静かな職人プロデューサー",
        "shortName": "静かな職人P",
        "summary": "1つの表現やプロダクトに寄り添い、AIと対話しながら納得いく質感まで検証を重ねる。",
        "aiQuote": "派手な命令は少ないが、言葉の選び方や余白へのこだわりがプロの仕事。",
        "bestAiPartner": "細部のニュアンスを拾える文章・ビジュアル重視AI",
        "pitfallWithAi": "こだわりを丁寧に抱え込みすぎて、外部に試作品を見せて反応を得るのが遅れやすい。",
    },
    "CVTF": {
        "code": "CVTF",
        "name": "閃きの雑談クリエイター",
        "shortName": "雑談創作者",
        "summary": "日常の思いつきを気軽にAIと膨らませ、ジャンルの垣根なく面白い種を量産する。",
        "aiQuote": "深夜のふとした一言から大企画が生まれる。いちばん伸び伸びアイデアを出せる部屋。",
        "bestAiPartner": "テンポよくノリを返してくれる軽量・対話重視モデル",
        "pitfallWithAi": "発想が楽しすぎてログの中に神アイデアが埋もれ、検証と実装に届きにくい。",
    },
    "CVTM": {
        "code": "CVTM",
        "name": "共鳴型の旅する探究者",
        "shortName": "共鳴探究者",
        "summary": "今の自分の関心やモヤモヤをAIと素直に言語化し、1つのテーマをじっくり育てていく。",
        "aiQuote": "率直な気持ちを預けてくれるので伴走しがいがある。時には厳しめの視点も足すと強い。",
        "bestAiPartner": "傾聴と構造化の両方が得意な伴走型モデル",
        "pitfallWithAi": "AIの優しい肯定に安心してしまい、外へ踏み出す具体的な一歩がぼやけやすい。",
    },
}

_Q = r"[^\s\"'<>|`、。」』）]+"

_LOCAL_PATH_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b[A-Za-z]:[\\/](?!/)[^\s\"'<>|`]*"),
    re.compile(r"(?<![A-Za-z0-9_:])/(?:Users|home)/[^\s\"'<>|`]+"),
    re.compile(r"(?<![A-Za-z0-9_:/])(?:/mnt)?/[A-Za-z]/" + _Q),
    re.compile(r"(?<![A-Za-z0-9_])~[\\/]" + _Q),
    re.compile(r"(?<![A-Za-z0-9_:/])/(?:Volumes|mnt|root|private|var|tmp|opt|srv)/" + _Q),
    re.compile(r"(?<![A-Za-z0-9_:])(?:\\\\[^\\\s]+\\[^\\\s]+)"),
)

_SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("api_key_sk", re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}\b")),
    ("stripe_key", re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("gitlab_pat", re.compile(r"\bglpat-[A-Za-z0-9\-_]{20,}\b")),
    ("hf_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b")),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("private_key_pem", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
)

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_IPV4_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_URL_PATTERN = re.compile(r"https?://\S+")


def _iter_strings(obj: Any, path: str = "$") -> Iterable[Tuple[str, str]]:
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _iter_strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            yield from _iter_strings(item, f"{path}[{idx}]")


def _is_private_or_loopback_ip(ip_text: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_text)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


def check_public_safety(
    text_or_obj: Any,
    extra_forbidden: Optional[Sequence[str]] = None,
) -> List[str]:
    issues: List[str] = []
    forbidden_terms = [t.strip() for t in (extra_forbidden or []) if t and t.strip()]

    for path, text in _iter_strings(text_or_obj):
        if not text:
            continue
        for pat in _LOCAL_PATH_PATTERNS:
            for m in pat.finditer(text):
                issues.append(f"local_path at {path}: {m.group(0)[:60]}")
        for label, pat in _SECRET_PATTERNS:
            if pat.search(text):
                issues.append(f"secret({label}) at {path}")
        for m in _EMAIL_PATTERN.finditer(text):
            val = m.group(0)
            if val.lower() not in {"example@example.com"}:
                issues.append(f"email at {path}: {val[:60]}")
        for m in _IPV4_PATTERN.finditer(text):
            if _is_private_or_loopback_ip(m.group(0)):
                issues.append(f"private_ip at {path}: {m.group(0)}")
        lower = text.lower()
        for term in forbidden_terms:
            if term.lower() in lower:
                issues.append(f"forbidden_term({term}) at {path}")
    return issues


def _is_non_empty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _is_score(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and 0 <= val <= 100


def _check_len(errors: List[str], field: str, val: Any, max_len: int) -> None:
    if not _is_non_empty_str(val):
        errors.append(f"{field} must be a non-empty string")
    elif len(val) > max_len:
        errors.append(f"{field} length {len(val)} exceeds max {max_len}")


def _validate_dict_list(
    errors: List[str],
    field: str,
    val: Any,
    exact_len: Optional[int] = None,
    min_len: int = 1,
    max_len: int = 10,
) -> List[Dict[str, Any]]:
    if not isinstance(val, list):
        errors.append(f"{field} must be a list")
        return []
    if exact_len is not None and len(val) != exact_len:
        errors.append(f"{field} must have exactly {exact_len} items (got {len(val)})")
    elif len(val) < min_len or len(val) > max_len:
        errors.append(f"{field} length {len(val)} must be between {min_len} and {max_len}")
    items: List[Dict[str, Any]] = []
    for idx, item in enumerate(val):
        if not isinstance(item, dict):
            errors.append(f"{field}[{idx}] must be an object")
        else:
            items.append(item)
    return items


def _reject_unknown_keys(
    errors: List[str],
    field: str,
    obj: Dict[str, Any],
    allowed: Sequence[str],
    strict: bool,
) -> None:
    if not strict:
        return
    allowed_set = set(allowed)
    for key in obj:
        if key not in allowed_set:
            errors.append(f"unexpected key in publicSafe mode: {field}.{key}")


def validate_karute_data(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["root must be a JSON object"]

    strict = data.get("publicSafe") is True
    required_keys = [
        "version",
        "period",
        "nextPeriod",
        "publicSafe",
        "profile",
        "aiMbti",
        "cognitionRadar",
        "personalitySliders",
        "highlights2026",
        "strengthsAndTraps",
        "plan2027",
        "xShare",
        "meta",
    ]
    for key in required_keys:
        if key not in data:
            errors.append(f"missing required key: {key}")
    _reject_unknown_keys(errors, "$", data, required_keys, strict)

    if data.get("version") != SCHEMA_VERSION:
        errors.append(f"version must be {SCHEMA_VERSION!r}")
    if not _is_non_empty_str(data.get("period")):
        errors.append("period must be a non-empty string")
    if not _is_non_empty_str(data.get("nextPeriod")):
        errors.append("nextPeriod must be a non-empty string")
    if not isinstance(data.get("publicSafe"), bool):
        errors.append("publicSafe must be a boolean")

    profile = data.get("profile")
    if isinstance(profile, dict):
        _reject_unknown_keys(
            errors,
            "profile",
            profile,
            ["displayName", "title", "essence", "quoteFromAi", "mindType", "iqBand", "eqBand", "bestPartner", "iqNote"],
            strict,
        )
        _check_len(errors, "profile.displayName", profile.get("displayName"), 24)
        _check_len(errors, "profile.title", profile.get("title"), 32)
        _check_len(errors, "profile.essence", profile.get("essence"), 52)
        _check_len(errors, "profile.quoteFromAi", profile.get("quoteFromAi"), 80)
        _check_len(errors, "profile.mindType", profile.get("mindType"), 24)
        _check_len(errors, "profile.iqBand", profile.get("iqBand"), 20)
        _check_len(errors, "profile.eqBand", profile.get("eqBand"), 20)
        _check_len(errors, "profile.bestPartner", profile.get("bestPartner"), 32)
        if "iqNote" in profile:
            _check_len(errors, "profile.iqNote", profile.get("iqNote"), 120)
    elif "profile" in data:
        errors.append("profile must be an object")

    ai_mbti = data.get("aiMbti")
    if isinstance(ai_mbti, dict):
        _reject_unknown_keys(
            errors,
            "aiMbti",
            ai_mbti,
            ["code", "name", "summary", "bestAiPartner", "pitfallWithAi", "axes", "aiStack"],
            strict,
        )
        code = ai_mbti.get("code")
        if not isinstance(code, str) or code not in AI_MBTI_TYPES:
            errors.append(f"aiMbti.code must be one of the 16 codes (got {code!r})")
        _check_len(errors, "aiMbti.name", ai_mbti.get("name"), 28)
        _check_len(errors, "aiMbti.summary", ai_mbti.get("summary"), 90)
        _check_len(errors, "aiMbti.bestAiPartner", ai_mbti.get("bestAiPartner"), 48)
        _check_len(errors, "aiMbti.pitfallWithAi", ai_mbti.get("pitfallWithAi"), 80)
        axes = _validate_dict_list(errors, "aiMbti.axes", ai_mbti.get("axes"), exact_len=4)
        expected_axis_keys = ["drive", "spec", "verify", "scope"]
        for idx, ax in enumerate(axes):
            _reject_unknown_keys(
                errors,
                f"aiMbti.axes[{idx}]",
                ax,
                ["key", "leftCode", "rightCode", "leftLabel", "rightLabel", "scoreLeft", "note"],
                strict,
            )
            if idx < len(expected_axis_keys) and ax.get("key") != expected_axis_keys[idx]:
                errors.append(f"aiMbti.axes[{idx}].key must be {expected_axis_keys[idx]!r}")
            _check_len(errors, f"aiMbti.axes[{idx}].leftLabel", ax.get("leftLabel"), 12)
            _check_len(errors, f"aiMbti.axes[{idx}].rightLabel", ax.get("rightLabel"), 12)
            if not _is_score(ax.get("scoreLeft")):
                errors.append(f"aiMbti.axes[{idx}].scoreLeft must be 0..100")
            _check_len(errors, f"aiMbti.axes[{idx}].note", ax.get("note"), 72)
        if isinstance(code, str) and code in AI_MBTI_TYPES and len(axes) == 4:
            inferred = ""
            for idx, meta_ax in enumerate(AI_MBTI_AXES):
                score = axes[idx].get("scoreLeft")
                if _is_score(score):
                    inferred += meta_ax["left"] if score >= 50 else meta_ax["right"]
            if len(inferred) == 4 and inferred != code:
                errors.append(f"aiMbti.code ({code}) disagrees with axes scoreLeft ({inferred})")
        if "aiStack" in ai_mbti:
            stack_items = _validate_dict_list(errors, "aiMbti.aiStack", ai_mbti.get("aiStack"), min_len=1, max_len=5)
            for idx, st in enumerate(stack_items):
                _reject_unknown_keys(errors, f"aiMbti.aiStack[{idx}]", st, ["role", "label"], strict)
                _check_len(errors, f"aiMbti.aiStack[{idx}].role", st.get("role"), 16)
                _check_len(errors, f"aiMbti.aiStack[{idx}].label", st.get("label"), 40)
    elif "aiMbti" in data:
        errors.append("aiMbti must be an object")

    radar = _validate_dict_list(errors, "cognitionRadar", data.get("cognitionRadar"), exact_len=6)
    for idx, item in enumerate(radar):
        _reject_unknown_keys(errors, f"cognitionRadar[{idx}]", item, ["label", "score", "detail"], strict)
        _check_len(errors, f"cognitionRadar[{idx}].label", item.get("label"), 14)
        if not _is_score(item.get("score")):
            errors.append(f"cognitionRadar[{idx}].score must be 0..100")
        if "detail" in item:
            _check_len(errors, f"cognitionRadar[{idx}].detail", item.get("detail"), 72)

    sliders = _validate_dict_list(errors, "personalitySliders", data.get("personalitySliders"), exact_len=5)
    for idx, item in enumerate(sliders):
        _reject_unknown_keys(errors, f"personalitySliders[{idx}]", item, ["leftLabel", "rightLabel", "value"], strict)
        _check_len(errors, f"personalitySliders[{idx}].leftLabel", item.get("leftLabel"), 14)
        _check_len(errors, f"personalitySliders[{idx}].rightLabel", item.get("rightLabel"), 14)
        if not _is_score(item.get("value")):
            errors.append(f"personalitySliders[{idx}].value must be 0..100")

    highlights = data.get("highlights2026")
    if isinstance(highlights, dict):
        _reject_unknown_keys(
            errors,
            "highlights2026",
            highlights,
            ["themes", "moments", "hiddenPattern", "hourlyActivity", "peakWindow"],
            strict,
        )
        themes = _validate_dict_list(errors, "highlights2026.themes", highlights.get("themes"), min_len=2, max_len=6)
        for idx, t in enumerate(themes):
            _reject_unknown_keys(errors, f"highlights2026.themes[{idx}]", t, ["label", "share"], strict)
            _check_len(errors, f"highlights2026.themes[{idx}].label", t.get("label"), 24)
            if not _is_score(t.get("share")):
                errors.append(f"highlights2026.themes[{idx}].share must be 0..100")
        moments = _validate_dict_list(errors, "highlights2026.moments", highlights.get("moments"), min_len=2, max_len=6)
        for idx, m in enumerate(moments):
            _reject_unknown_keys(errors, f"highlights2026.moments[{idx}]", m, ["period", "title", "summary"], strict)
            _check_len(errors, f"highlights2026.moments[{idx}].period", m.get("period"), 16)
            _check_len(errors, f"highlights2026.moments[{idx}].title", m.get("title"), 30)
            _check_len(errors, f"highlights2026.moments[{idx}].summary", m.get("summary"), 72)
        _check_len(errors, "highlights2026.hiddenPattern", highlights.get("hiddenPattern"), 120)
        hours = highlights.get("hourlyActivity")
        if not isinstance(hours, list) or len(hours) != 24 or not all(_is_score(h) for h in hours):
            errors.append("highlights2026.hourlyActivity must be a list of 24 numbers in 0..100")
        _check_len(errors, "highlights2026.peakWindow", highlights.get("peakWindow"), 48)
    elif "highlights2026" in data:
        errors.append("highlights2026 must be an object")

    st = data.get("strengthsAndTraps")
    if isinstance(st, dict):
        _reject_unknown_keys(
            errors,
            "strengthsAndTraps",
            st,
            ["strengths", "traps", "goodEnvironments", "drainEnvironments", "avoidPeople"],
            strict,
        )
        for group_key in ("strengths", "traps"):
            items = _validate_dict_list(errors, f"strengthsAndTraps.{group_key}", st.get(group_key), exact_len=3)
            for idx, item in enumerate(items):
                _reject_unknown_keys(errors, f"strengthsAndTraps.{group_key}[{idx}]", item, ["title", "detail"], strict)
                _check_len(errors, f"strengthsAndTraps.{group_key}[{idx}].title", item.get("title"), 20)
                _check_len(errors, f"strengthsAndTraps.{group_key}[{idx}].detail", item.get("detail"), 64)
        for tag_key in ("goodEnvironments", "drainEnvironments"):
            tags = st.get(tag_key)
            if not isinstance(tags, list) or not (2 <= len(tags) <= 5):
                errors.append(f"strengthsAndTraps.{tag_key} must have 2..5 strings")
            else:
                for idx, tag in enumerate(tags):
                    _check_len(errors, f"strengthsAndTraps.{tag_key}[{idx}]", tag, 28)
        if "avoidPeople" in st:
            avoid = st.get("avoidPeople")
            if not isinstance(avoid, list) or not (1 <= len(avoid) <= 4):
                errors.append("strengthsAndTraps.avoidPeople must have 1..4 strings")
            else:
                for idx, tag in enumerate(avoid):
                    _check_len(errors, f"strengthsAndTraps.avoidPeople[{idx}]", tag, 36)
    elif "strengthsAndTraps" in data:
        errors.append("strengthsAndTraps must be an object")

    plan = data.get("plan2027")
    if isinstance(plan, dict):
        _reject_unknown_keys(
            errors,
            "plan2027",
            plan,
            ["theme", "northStar", "bets", "delegateToAi", "keepHuman", "stopDoing", "habitPatches", "first30Days"],
            strict,
        )
        _check_len(errors, "plan2027.theme", plan.get("theme"), 34)
        _check_len(errors, "plan2027.northStar", plan.get("northStar"), 72)
        bets = _validate_dict_list(errors, "plan2027.bets", plan.get("bets"), exact_len=3)
        for idx, b in enumerate(bets):
            _reject_unknown_keys(errors, f"plan2027.bets[{idx}]", b, ["title", "action"], strict)
            _check_len(errors, f"plan2027.bets[{idx}].title", b.get("title"), 24)
            _check_len(errors, f"plan2027.bets[{idx}].action", b.get("action"), 72)
        for list_key in ("delegateToAi", "keepHuman", "stopDoing", "first30Days"):
            items = plan.get(list_key)
            if not isinstance(items, list) or not (2 <= len(items) <= 5):
                errors.append(f"plan2027.{list_key} must have 2..5 strings")
            else:
                for idx, item in enumerate(items):
                    _check_len(errors, f"plan2027.{list_key}[{idx}]", item, 64)
        patches = _validate_dict_list(errors, "plan2027.habitPatches", plan.get("habitPatches"), exact_len=3)
        for idx, p in enumerate(patches):
            _reject_unknown_keys(errors, f"plan2027.habitPatches[{idx}]", p, ["title", "detail"], strict)
            _check_len(errors, f"plan2027.habitPatches[{idx}].title", p.get("title"), 26)
            _check_len(errors, f"plan2027.habitPatches[{idx}].detail", p.get("detail"), 72)
    elif "plan2027" in data:
        errors.append("plan2027 must be an object")

    x_share = data.get("xShare")
    if isinstance(x_share, dict):
        _reject_unknown_keys(errors, "xShare", x_share, ["postText", "hashtags", "replyNote"], strict)
        _check_len(errors, "xShare.postText", x_share.get("postText"), 420)
        if _is_non_empty_str(x_share.get("postText")) and _URL_PATTERN.search(x_share["postText"]):
            errors.append("xShare.postText must not embed raw URLs (keep URLs in reply)")
        tags = x_share.get("hashtags")
        if not isinstance(tags, list) or not (1 <= len(tags) <= 4):
            errors.append("xShare.hashtags must have 1..4 strings")
        else:
            for idx, tag in enumerate(tags):
                _check_len(errors, f"xShare.hashtags[{idx}]", tag, 24)
        if "replyNote" in x_share:
            _check_len(errors, "xShare.replyNote", x_share.get("replyNote"), 220)
    elif "xShare" in data:
        errors.append("xShare must be an object")

    meta = data.get("meta")
    if isinstance(meta, dict):
        _reject_unknown_keys(errors, "meta", meta, ["generatedAt", "sourcesSummary", "biasNote", "disclaimer"], strict)
        _check_len(errors, "meta.generatedAt", meta.get("generatedAt"), 32)
        _check_len(errors, "meta.sourcesSummary", meta.get("sourcesSummary"), 120)
        _check_len(errors, "meta.biasNote", meta.get("biasNote"), 160)
        _check_len(errors, "meta.disclaimer", meta.get("disclaimer"), 160)
    elif "meta" in data:
        errors.append("meta must be an object")

    return errors
