"""숏츠 대본을 생성한다.

두 가지 방식:
- claude : Claude API로 자연스러운 구어체 대본 (유료, 1개당 1원 미만)
- free   : 기사 제목/요약을 다듬는 무료 규칙기반 (결제 불필요, 문장은 담백)
"""
import json
import re

import config

FIXED_HASHTAGS = ["#딥엑스", "#DEEPX", "#AI반도체", "#NPU", "#테크뉴스"]


def resolve_mode() -> str:
    mode = config.SCRIPT_MODE.lower()
    if mode == "auto":
        key = config.ANTHROPIC_API_KEY
        valid = bool(key) and key.startswith("sk-ant-") and "xxxxx" not in key
        return "claude" if valid else "free"
    return mode


_QUOTES = "\"'“”‘’「」『』«»"


def _strip_quotes(s: str) -> str:
    """제목/자막에서 따옴표류 + 말줄임표(…, ...) 제거."""
    s = s.replace("…", " ").replace("‥", " ")
    s = re.sub(r"\.{2,}", " ", s)            # ... 같은 연속 마침표
    out = "".join(c for c in s if c not in _QUOTES)
    return re.sub(r"\s+", " ", out).strip()


def generate_script(title: str, summary: str, body: str = "") -> dict:
    if resolve_mode() == "claude":
        res = _claude_script(title, summary, body)
    else:
        res = _free_script(title, summary, body)
    # 제목/나레이션에서 따옴표 제거 (자막은 나레이션에서 파생되므로 함께 정리됨)
    res["title"] = _strip_quotes(res["title"])
    res["narration"] = _strip_quotes(res["narration"])
    return res


# ---------------------------------------------------------------- free 모드

def _strip_source(title: str) -> str:
    """'제목 - 매체명' 형태에서 매체명 꼬리를 제거."""
    return re.split(r"\s+[-–—|]\s+", title)[0].strip()


def _short_title(headline: str, limit: int = 18) -> str:
    """제목을 2줄에 들어가도록 짧게 (말줄임표 없이 어절 경계에서 컷)."""
    h = _strip_quotes(headline)
    if len(h) <= limit:
        return h
    cut = h[:limit]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp >= 10 else cut).strip()


def _first_sentences(text: str, max_chars: int = 180) -> str:
    """요약에서 앞부분 문장만 깔끔히 추린다."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    # 마지막 마침표/종결어미 위치에서 자르기
    m = max(cut.rfind("다."), cut.rfind("요."), cut.rfind(". "))
    return (cut[: m + 1] if m > 40 else cut).strip()


# 나레이션 본문 글자수 예산. 약간 넉넉히 뽑은 뒤 TTS 속도로 30초에 정렬한다.
_CONTENT_BUDGET = 230


def _free_script(title: str, summary: str, body: str = "") -> dict:
    headline = _strip_source(title)
    # 본문(원문에서 추출) 우선, 없으면 RSS 요약
    content = body.strip() or _first_sentences(summary)
    # 제목과 사실상 같은 내용이면 버림 (중복 낭독 방지)
    if not content or content[:20] in headline:
        content = ""
    # 30초에 맞게 본문을 완결 문장 기준으로 컷
    content = _first_sentences(content, _CONTENT_BUDGET) if content else ""

    parts = [headline + "."]
    if content:
        parts.append(content)
    narration = " ".join(parts)

    return {
        "title": _short_title(headline),  # 2줄에 들어가는 짧은 제목
        "narration": narration,
        "hashtags": FIXED_HASHTAGS,
    }


# -------------------------------------------------------------- claude 모드

PROMPT = """너는 한국어 테크 유튜브 숏츠 작가야. 아래 뉴스를 바탕으로 30초 분량 숏츠 대본을 만들어.

뉴스 제목: {title}
뉴스 요약: {summary}
기사 본문: {body}

규칙:
- narration: 한국어 구어체, 280~360자. 첫 문장은 시청자의 시선을 잡는 후킹 문장.
- 사실에 충실할 것. 요약에 없는 수치/스펙은 절대 지어내지 마.
- title: 16자 이내, 임팩트 있는 제목.
- hashtags: 5개 이내, 반드시 '#딥엑스' 포함.
- 마크다운이나 설명 없이 아래 JSON 한 개만 출력:
{{"title": "...", "narration": "...", "hashtags": ["#딥엑스", "..."]}}
"""


def _claude_script(title: str, summary: str, body: str = "") -> dict:
    from anthropic import Anthropic

    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "user",
             "content": PROMPT.format(title=title, summary=summary, body=body or "(없음)")}
        ],
    )
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    text = text[text.find("{") : text.rfind("}") + 1]
    return json.loads(text)
