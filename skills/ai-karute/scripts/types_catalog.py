from __future__ import annotations

import ipaddress
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "2.0"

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


def _check_str(
    errors: List[str],
    field: str,
    val: Any,
    min_len: int = 1,
    max_len: Optional[int] = None,
) -> None:
    if not _is_non_empty_str(val):
        errors.append(f"{field} must be a non-empty string")
        return
    length = len(val.strip())
    if length < min_len:
        errors.append(f"{field} length {length} is below min {min_len}")
    if max_len is not None and length > max_len:
        errors.append(f"{field} length {length} exceeds max {max_len}")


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


def _validate_str_list(
    errors: List[str],
    field: str,
    val: Any,
    min_items: int,
    max_items: int,
    min_len: int = 1,
    max_len: Optional[int] = None,
) -> None:
    if not isinstance(val, list) or not (min_items <= len(val) <= max_items):
        errors.append(f"{field} must have {min_items}..{max_items} strings")
        return
    for idx, item in enumerate(val):
        _check_str(errors, f"{field}[{idx}]", item, min_len=min_len, max_len=max_len)


def _reject_unknown_keys(
    errors: List[str],
    field: str,
    obj: Dict[str, Any],
    allowed: Sequence[str],
) -> None:
    allowed_set = set(allowed)
    for key in obj:
        if key not in allowed_set:
            errors.append(f"unexpected key in publicShare: {field}.{key}")


def _infer_code_from_axes(axes: List[Dict[str, Any]]) -> Optional[str]:
    if len(axes) != 4:
        return None
    inferred = ""
    for idx, meta_ax in enumerate(AI_MBTI_AXES):
        score = axes[idx].get("scoreLeft")
        if not _is_score(score):
            return None
        inferred += meta_ax["left"] if score >= 50 else meta_ax["right"]
    return inferred


def _validate_axes(
    errors: List[str],
    field: str,
    axes_val: Any,
    code: Any,
    detailed: bool,
) -> List[Dict[str, Any]]:
    axes = _validate_dict_list(errors, field, axes_val, exact_len=4)
    expected_keys = ["drive", "spec", "verify", "scope"]
    for idx, ax in enumerate(axes):
        if not detailed:
            _reject_unknown_keys(
                errors,
                f"{field}[{idx}]",
                ax,
                ["key", "leftCode", "rightCode", "leftLabel", "rightLabel", "scoreLeft"],
            )
        if idx < len(expected_keys) and ax.get("key") != expected_keys[idx]:
            errors.append(f"{field}[{idx}].key must be {expected_keys[idx]!r}")
        _check_str(errors, f"{field}[{idx}].leftCode", ax.get("leftCode"), 1, 1)
        _check_str(errors, f"{field}[{idx}].rightCode", ax.get("rightCode"), 1, 1)
        _check_str(errors, f"{field}[{idx}].leftLabel", ax.get("leftLabel"), 1, 12)
        _check_str(errors, f"{field}[{idx}].rightLabel", ax.get("rightLabel"), 1, 12)
        if not _is_score(ax.get("scoreLeft")):
            errors.append(f"{field}[{idx}].scoreLeft must be 0..100")
        if detailed:
            _check_str(errors, f"{field}[{idx}].deepAnalysis", ax.get("deepAnalysis"), min_len=80)
            _check_str(errors, f"{field}[{idx}].winningPattern", ax.get("winningPattern"), min_len=16)
            _check_str(errors, f"{field}[{idx}].failurePattern", ax.get("failurePattern"), min_len=16)
    inferred = _infer_code_from_axes(axes)
    if isinstance(code, str) and code in AI_MBTI_TYPES and inferred is not None and inferred != code:
        errors.append(f"{field} scoreLeft ({inferred}) disagrees with code ({code})")
    return axes


def _validate_report(errors: List[str], report: Any) -> Optional[str]:
    if not isinstance(report, dict):
        errors.append("report must be an object")
        return None
    for key in [
        "profile",
        "executiveSummary",
        "aiMbtiAnalysis",
        "cognitionAndEmotion",
        "personalityAndTalents",
        "trajectory2026",
        "failureLoopsAndManual",
        "strategy2027",
        "meta",
    ]:
        if key not in report:
            errors.append(f"missing required key: report.{key}")

    profile = report.get("profile")
    if isinstance(profile, dict):
        for key in ["displayName", "title", "essence", "mindType", "enneagram", "iqBand", "eqBand", "iqEqNote", "bestPartner"]:
            _check_str(errors, f"report.profile.{key}", profile.get(key))
    elif "profile" in report:
        errors.append("report.profile must be an object")

    exec_sum = report.get("executiveSummary")
    if isinstance(exec_sum, dict):
        _check_str(errors, "report.executiveSummary.headline", exec_sum.get("headline"), min_len=12)
        _check_str(errors, "report.executiveSummary.overview", exec_sum.get("overview"), min_len=200)
        _check_str(errors, "report.executiveSummary.rareIntersection", exec_sum.get("rareIntersection"), min_len=120)
    elif "executiveSummary" in report:
        errors.append("report.executiveSummary must be an object")

    mbti_code: Optional[str] = None
    mbti = report.get("aiMbtiAnalysis")
    if isinstance(mbti, dict):
        code = mbti.get("code")
        if not isinstance(code, str) or code not in AI_MBTI_TYPES:
            errors.append(f"report.aiMbtiAnalysis.code must be one of the 16 codes (got {code!r})")
        else:
            mbti_code = code
        _check_str(errors, "report.aiMbtiAnalysis.name", mbti.get("name"), min_len=2, max_len=32)
        _check_str(errors, "report.aiMbtiAnalysis.archetypeThesis", mbti.get("archetypeThesis"), min_len=150)
        _check_str(errors, "report.aiMbtiAnalysis.quoteFromAi", mbti.get("quoteFromAi"), min_len=16)
        _validate_axes(errors, "report.aiMbtiAnalysis.axes", mbti.get("axes"), code, detailed=True)
        arch = _validate_dict_list(
            errors, "report.aiMbtiAnalysis.optimalAiArchitecture", mbti.get("optimalAiArchitecture"), min_len=3, max_len=4
        )
        for idx, item in enumerate(arch):
            _check_str(errors, f"report.aiMbtiAnalysis.optimalAiArchitecture[{idx}].role", item.get("role"))
            _check_str(errors, f"report.aiMbtiAnalysis.optimalAiArchitecture[{idx}].recommendedTrait", item.get("recommendedTrait"), min_len=12)
            _check_str(errors, f"report.aiMbtiAnalysis.optimalAiArchitecture[{idx}].howToPrompt", item.get("howToPrompt"), min_len=16)
        _validate_str_list(errors, "report.aiMbtiAnalysis.collaborationBlindspots", mbti.get("collaborationBlindspots"), 2, 4, min_len=16)
    elif "aiMbtiAnalysis" in report:
        errors.append("report.aiMbtiAnalysis must be an object")

    cog = report.get("cognitionAndEmotion")
    if isinstance(cog, dict):
        _check_str(errors, "report.cognitionAndEmotion.cognitiveStyleSummary", cog.get("cognitiveStyleSummary"), min_len=100)
        radar = _validate_dict_list(errors, "report.cognitionAndEmotion.radar6", cog.get("radar6"), exact_len=6)
        for idx, item in enumerate(radar):
            _check_str(errors, f"report.cognitionAndEmotion.radar6[{idx}].label", item.get("label"), 1, 18)
            if not _is_score(item.get("score")):
                errors.append(f"report.cognitionAndEmotion.radar6[{idx}].score must be 0..100")
            _check_str(errors, f"report.cognitionAndEmotion.radar6[{idx}].deepDive", item.get("deepDive"), min_len=90)
            _validate_str_list(errors, f"report.cognitionAndEmotion.radar6[{idx}].observedBehaviors", item.get("observedBehaviors"), 2, 3, min_len=10)
        eq = cog.get("eqDynamics")
        if isinstance(eq, dict):
            _check_str(errors, "report.cognitionAndEmotion.eqDynamics.biasCorrectionDetail", eq.get("biasCorrectionDetail"), min_len=90)
            dims = _validate_dict_list(errors, "report.cognitionAndEmotion.eqDynamics.dimensions", eq.get("dimensions"), min_len=2, max_len=4)
            for idx, d in enumerate(dims):
                _check_str(errors, f"report.cognitionAndEmotion.eqDynamics.dimensions[{idx}].label", d.get("label"))
                if not _is_score(d.get("score")):
                    errors.append(f"report.cognitionAndEmotion.eqDynamics.dimensions[{idx}].score must be 0..100")
                _check_str(errors, f"report.cognitionAndEmotion.eqDynamics.dimensions[{idx}].detail", d.get("detail"), min_len=24)
            _validate_str_list(errors, "report.cognitionAndEmotion.eqDynamics.flowTriggers", eq.get("flowTriggers"), 3, 4, min_len=8)
            _validate_str_list(errors, "report.cognitionAndEmotion.eqDynamics.frictionTriggers", eq.get("frictionTriggers"), 3, 4, min_len=8)
        else:
            errors.append("report.cognitionAndEmotion.eqDynamics must be an object")
    elif "cognitionAndEmotion" in report:
        errors.append("report.cognitionAndEmotion must be an object")

    pers = report.get("personalityAndTalents")
    if isinstance(pers, dict):
        sliders = _validate_dict_list(errors, "report.personalityAndTalents.bigFiveSliders", pers.get("bigFiveSliders"), exact_len=5)
        for idx, item in enumerate(sliders):
            _check_str(errors, f"report.personalityAndTalents.bigFiveSliders[{idx}].leftLabel", item.get("leftLabel"), 1, 18)
            _check_str(errors, f"report.personalityAndTalents.bigFiveSliders[{idx}].rightLabel", item.get("rightLabel"), 1, 18)
            if not _is_score(item.get("value")):
                errors.append(f"report.personalityAndTalents.bigFiveSliders[{idx}].value must be 0..100")
            _check_str(errors, f"report.personalityAndTalents.bigFiveSliders[{idx}].splitNote", item.get("splitNote"), min_len=6)
            _check_str(errors, f"report.personalityAndTalents.bigFiveSliders[{idx}].deepDive", item.get("deepDive"), min_len=70)
        jung = _validate_dict_list(errors, "report.personalityAndTalents.jungFunctions", pers.get("jungFunctions"), exact_len=4)
        for idx, item in enumerate(jung):
            _check_str(errors, f"report.personalityAndTalents.jungFunctions[{idx}].slot", item.get("slot"))
            _check_str(errors, f"report.personalityAndTalents.jungFunctions[{idx}].code", item.get("code"), 2, 4)
            _check_str(errors, f"report.personalityAndTalents.jungFunctions[{idx}].name", item.get("name"))
            _check_str(errors, f"report.personalityAndTalents.jungFunctions[{idx}].manifestation", item.get("manifestation"), min_len=60)
        ennea = pers.get("enneagramDynamics")
        if isinstance(ennea, dict):
            for key in ["type", "coreDrive", "growthDirection", "stressDirection"]:
                _check_str(errors, f"report.personalityAndTalents.enneagramDynamics.{key}", ennea.get(key))
        else:
            errors.append("report.personalityAndTalents.enneagramDynamics must be an object")
        talents = _validate_dict_list(errors, "report.personalityAndTalents.topTalents", pers.get("topTalents"), exact_len=6)
        for idx, item in enumerate(talents):
            _check_str(errors, f"report.personalityAndTalents.topTalents[{idx}].name", item.get("name"))
            _check_str(errors, f"report.personalityAndTalents.topTalents[{idx}].strength", item.get("strength"), min_len=16)
            _check_str(errors, f"report.personalityAndTalents.topTalents[{idx}].overuseTrap", item.get("overuseTrap"), min_len=16)
        rel = pers.get("relationshipManual")
        if isinstance(rel, dict):
            for key in ["workPartners", "personalPartners", "frictionPartners", "externalPerception"]:
                _check_str(errors, f"report.personalityAndTalents.relationshipManual.{key}", rel.get(key), min_len=24)
        else:
            errors.append("report.personalityAndTalents.relationshipManual must be an object")
    elif "personalityAndTalents" in report:
        errors.append("report.personalityAndTalents must be an object")

    traj = report.get("trajectory2026")
    if isinstance(traj, dict):
        themes = _validate_dict_list(errors, "report.trajectory2026.themePortfolio", traj.get("themePortfolio"), min_len=3, max_len=6)
        for idx, item in enumerate(themes):
            _check_str(errors, f"report.trajectory2026.themePortfolio[{idx}].label", item.get("label"))
            if not _is_score(item.get("share")):
                errors.append(f"report.trajectory2026.themePortfolio[{idx}].share must be 0..100")
            _check_str(errors, f"report.trajectory2026.themePortfolio[{idx}].analysis", item.get("analysis"), min_len=60)
        phases = _validate_dict_list(errors, "report.trajectory2026.timelinePhases", traj.get("timelinePhases"), min_len=4, max_len=6)
        for idx, item in enumerate(phases):
            _check_str(errors, f"report.trajectory2026.timelinePhases[{idx}].period", item.get("period"))
            _check_str(errors, f"report.trajectory2026.timelinePhases[{idx}].title", item.get("title"))
            _check_str(errors, f"report.trajectory2026.timelinePhases[{idx}].analysis", item.get("analysis"), min_len=80)
        patterns = _validate_dict_list(errors, "report.trajectory2026.hiddenPatterns", traj.get("hiddenPatterns"), min_len=2, max_len=3)
        for idx, item in enumerate(patterns):
            _check_str(errors, f"report.trajectory2026.hiddenPatterns[{idx}].title", item.get("title"))
            _check_str(errors, f"report.trajectory2026.hiddenPatterns[{idx}].goodCondition", item.get("goodCondition"), min_len=12)
            _check_str(errors, f"report.trajectory2026.hiddenPatterns[{idx}].stallCondition", item.get("stallCondition"), min_len=12)
            _check_str(errors, f"report.trajectory2026.hiddenPatterns[{idx}].mechanism", item.get("mechanism"), min_len=90)
        rhythm = traj.get("rhythmAnalysis")
        if isinstance(rhythm, dict):
            hours = rhythm.get("hourlyActivity")
            if not isinstance(hours, list) or len(hours) != 24 or not all(_is_score(h) for h in hours):
                errors.append("report.trajectory2026.rhythmAnalysis.hourlyActivity must be 24 numbers in 0..100")
            days = rhythm.get("weekdayActivity")
            if not isinstance(days, list) or len(days) != 7 or not all(_is_score(d) for d in days):
                errors.append("report.trajectory2026.rhythmAnalysis.weekdayActivity must be 7 numbers in 0..100")
            _check_str(errors, "report.trajectory2026.rhythmAnalysis.peakWindow", rhythm.get("peakWindow"))
            _check_str(errors, "report.trajectory2026.rhythmAnalysis.chronotypeInsight", rhythm.get("chronotypeInsight"), min_len=80)
        else:
            errors.append("report.trajectory2026.rhythmAnalysis must be an object")
    elif "trajectory2026" in report:
        errors.append("report.trajectory2026 must be an object")

    fm = report.get("failureLoopsAndManual")
    if isinstance(fm, dict):
        loops = _validate_dict_list(errors, "report.failureLoopsAndManual.failureLoops", fm.get("failureLoops"), exact_len=4)
        for idx, item in enumerate(loops):
            _check_str(errors, f"report.failureLoopsAndManual.failureLoops[{idx}].title", item.get("title"))
            _check_str(errors, f"report.failureLoopsAndManual.failureLoops[{idx}].trigger", item.get("trigger"), min_len=12)
            _check_str(errors, f"report.failureLoopsAndManual.failureLoops[{idx}].chain", item.get("chain"), min_len=80)
            _check_str(errors, f"report.failureLoopsAndManual.failureLoops[{idx}].cost", item.get("cost"), min_len=12)
            _check_str(errors, f"report.failureLoopsAndManual.failureLoops[{idx}].countermeasure", item.get("countermeasure"), min_len=16)
        _validate_str_list(errors, "report.failureLoopsAndManual.thriveEnvironments", fm.get("thriveEnvironments"), 3, 5, min_len=8)
        _validate_str_list(errors, "report.failureLoopsAndManual.drainEnvironments", fm.get("drainEnvironments"), 3, 5, min_len=8)
        patches = _validate_dict_list(errors, "report.failureLoopsAndManual.habitPatches", fm.get("habitPatches"), exact_len=3)
        for idx, item in enumerate(patches):
            _check_str(errors, f"report.failureLoopsAndManual.habitPatches[{idx}].title", item.get("title"))
            _check_str(errors, f"report.failureLoopsAndManual.habitPatches[{idx}].when", item.get("when"))
            _check_str(errors, f"report.failureLoopsAndManual.habitPatches[{idx}].protocol", item.get("protocol"), min_len=70)
            _check_str(errors, f"report.failureLoopsAndManual.habitPatches[{idx}].expectedEffect", item.get("expectedEffect"), min_len=12)
    elif "failureLoopsAndManual" in report:
        errors.append("report.failureLoopsAndManual must be an object")

    strat = report.get("strategy2027")
    if isinstance(strat, dict):
        _check_str(errors, "report.strategy2027.theme", strat.get("theme"), min_len=8)
        _check_str(errors, "report.strategy2027.northStar", strat.get("northStar"), min_len=16)
        _check_str(errors, "report.strategy2027.strategicThesis", strat.get("strategicThesis"), min_len=180)
        bets = _validate_dict_list(errors, "report.strategy2027.threeBets", strat.get("threeBets"), exact_len=3)
        for idx, item in enumerate(bets):
            _check_str(errors, f"report.strategy2027.threeBets[{idx}].title", item.get("title"))
            _check_str(errors, f"report.strategy2027.threeBets[{idx}].whyYou", item.get("whyYou"), min_len=70)
            _check_str(errors, f"report.strategy2027.threeBets[{idx}].mvpExperiment", item.get("mvpExperiment"), min_len=16)
            _check_str(errors, f"report.strategy2027.threeBets[{idx}].reviewCriteria", item.get("reviewCriteria"), min_len=16)
        dm = strat.get("delegationMatrix")
        if isinstance(dm, dict):
            _validate_str_list(errors, "report.strategy2027.delegationMatrix.delegateToAi", dm.get("delegateToAi"), 3, 5, min_len=8)
            _validate_str_list(errors, "report.strategy2027.delegationMatrix.keepHuman", dm.get("keepHuman"), 3, 4, min_len=8)
            _validate_str_list(errors, "report.strategy2027.delegationMatrix.stopDoing", dm.get("stopDoing"), 3, 4, min_len=8)
        else:
            errors.append("report.strategy2027.delegationMatrix must be an object")
        weeks = _validate_dict_list(errors, "report.strategy2027.first30Days", strat.get("first30Days"), exact_len=4)
        for idx, item in enumerate(weeks):
            _check_str(errors, f"report.strategy2027.first30Days[{idx}].week", item.get("week"))
            _check_str(errors, f"report.strategy2027.first30Days[{idx}].focus", item.get("focus"))
            _check_str(errors, f"report.strategy2027.first30Days[{idx}].deliverable", item.get("deliverable"), min_len=10)
            _check_str(errors, f"report.strategy2027.first30Days[{idx}].checkCriteria", item.get("checkCriteria"), min_len=10)
        _check_str(errors, "report.strategy2027.tomorrowFirstPrompt", strat.get("tomorrowFirstPrompt"), min_len=30)
    elif "strategy2027" in report:
        errors.append("report.strategy2027 must be an object")

    meta = report.get("meta")
    if isinstance(meta, dict):
        for key in ["generatedAt", "sourcesSummary", "biasNote", "disclaimer"]:
            _check_str(errors, f"report.meta.{key}", meta.get(key))
    elif "meta" in report:
        errors.append("report.meta must be an object")

    return mbti_code


def _validate_public_share(errors: List[str], pub: Any, report_mbti_code: Optional[str]) -> None:
    if not isinstance(pub, dict):
        errors.append("publicShare must be an object")
        return

    allowed_pub = [
        "publicSafe",
        "displayName",
        "title",
        "catchcopy",
        "aiMbtiCode",
        "aiMbtiName",
        "quoteFromAi",
        "mindType",
        "iqBand",
        "eqBand",
        "axes",
        "radar6",
        "topThemes",
        "peakWindow",
        "hourlyActivity",
        "topStrengths",
        "topTraps",
        "plan2027Theme",
        "betsShort",
        "delegateShort",
        "keepHumanShort",
        "xShare",
    ]
    _reject_unknown_keys(errors, "publicShare", pub, allowed_pub)
    if pub.get("publicSafe") is not True:
        errors.append("publicShare.publicSafe must be true")

    _check_str(errors, "publicShare.displayName", pub.get("displayName"), 1, 24)
    _check_str(errors, "publicShare.title", pub.get("title"), 1, 30)
    _check_str(errors, "publicShare.catchcopy", pub.get("catchcopy"), 1, 38)

    code = pub.get("aiMbtiCode")
    if not isinstance(code, str) or code not in AI_MBTI_TYPES:
        errors.append(f"publicShare.aiMbtiCode must be one of the 16 codes (got {code!r})")
    elif report_mbti_code is not None and code != report_mbti_code:
        errors.append(f"publicShare.aiMbtiCode ({code}) must match report.aiMbtiAnalysis.code ({report_mbti_code})")

    _check_str(errors, "publicShare.aiMbtiName", pub.get("aiMbtiName"), 1, 24)
    _check_str(errors, "publicShare.quoteFromAi", pub.get("quoteFromAi"), 1, 76)
    _check_str(errors, "publicShare.mindType", pub.get("mindType"), 1, 22)
    _check_str(errors, "publicShare.iqBand", pub.get("iqBand"), 1, 20)
    _check_str(errors, "publicShare.eqBand", pub.get("eqBand"), 1, 20)

    _validate_axes(errors, "publicShare.axes", pub.get("axes"), code, detailed=False)

    radar = _validate_dict_list(errors, "publicShare.radar6", pub.get("radar6"), exact_len=6)
    for idx, item in enumerate(radar):
        _reject_unknown_keys(errors, f"publicShare.radar6[{idx}]", item, ["label", "score"])
        _check_str(errors, f"publicShare.radar6[{idx}].label", item.get("label"), 1, 12)
        if not _is_score(item.get("score")):
            errors.append(f"publicShare.radar6[{idx}].score must be 0..100")

    themes = _validate_dict_list(errors, "publicShare.topThemes", pub.get("topThemes"), min_len=3, max_len=4)
    for idx, item in enumerate(themes):
        _reject_unknown_keys(errors, f"publicShare.topThemes[{idx}]", item, ["label", "share"])
        _check_str(errors, f"publicShare.topThemes[{idx}].label", item.get("label"), 1, 18)
        if not _is_score(item.get("share")):
            errors.append(f"publicShare.topThemes[{idx}].share must be 0..100")

    _check_str(errors, "publicShare.peakWindow", pub.get("peakWindow"), 1, 38)
    hours = pub.get("hourlyActivity")
    if not isinstance(hours, list) or len(hours) != 24 or not all(_is_score(h) for h in hours):
        errors.append("publicShare.hourlyActivity must be a list of 24 numbers in 0..100")

    for group_key in ("topStrengths", "topTraps"):
        items = _validate_dict_list(errors, f"publicShare.{group_key}", pub.get(group_key), exact_len=2)
        for idx, item in enumerate(items):
            _reject_unknown_keys(errors, f"publicShare.{group_key}[{idx}]", item, ["title", "detail"])
            _check_str(errors, f"publicShare.{group_key}[{idx}].title", item.get("title"), 1, 18)
            _check_str(errors, f"publicShare.{group_key}[{idx}].detail", item.get("detail"), 1, 54)

    _check_str(errors, "publicShare.plan2027Theme", pub.get("plan2027Theme"), 1, 30)
    bets = _validate_dict_list(errors, "publicShare.betsShort", pub.get("betsShort"), exact_len=3)
    for idx, item in enumerate(bets):
        _reject_unknown_keys(errors, f"publicShare.betsShort[{idx}]", item, ["title", "action"])
        _check_str(errors, f"publicShare.betsShort[{idx}].title", item.get("title"), 1, 20)
        _check_str(errors, f"publicShare.betsShort[{idx}].action", item.get("action"), 1, 52)

    _check_str(errors, "publicShare.delegateShort", pub.get("delegateShort"), 1, 36)
    _check_str(errors, "publicShare.keepHumanShort", pub.get("keepHumanShort"), 1, 36)

    x_share = pub.get("xShare")
    if isinstance(x_share, dict):
        _reject_unknown_keys(errors, "publicShare.xShare", x_share, ["postText", "hashtags", "replyNote"])
        _check_str(errors, "publicShare.xShare.postText", x_share.get("postText"), 1, 420)
        if _is_non_empty_str(x_share.get("postText")) and _URL_PATTERN.search(x_share["postText"]):
            errors.append("publicShare.xShare.postText must not embed raw URLs (keep URLs in reply)")
        _validate_str_list(errors, "publicShare.xShare.hashtags", x_share.get("hashtags"), 1, 4, 1, 24)
        if "replyNote" in x_share:
            _check_str(errors, "publicShare.xShare.replyNote", x_share.get("replyNote"), 1, 220)
    else:
        errors.append("publicShare.xShare must be an object")


def validate_karute_data(data: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["root must be a JSON object"]

    required_keys = ["version", "period", "nextPeriod", "report", "publicShare"]
    for key in required_keys:
        if key not in data:
            errors.append(f"missing required key: {key}")

    if data.get("version") != SCHEMA_VERSION:
        errors.append(f"version must be {SCHEMA_VERSION!r}")
    _check_str(errors, "period", data.get("period"), 1, 24)
    _check_str(errors, "nextPeriod", data.get("nextPeriod"), 1, 24)

    report_mbti_code = _validate_report(errors, data.get("report")) if "report" in data else None
    if "publicShare" in data:
        _validate_public_share(errors, data.get("publicShare"), report_mbti_code)
    return errors
