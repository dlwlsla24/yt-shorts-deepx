"""기사 원문 가져오기 — URL 복원 + 대표 이미지 + 본문 텍스트.

구글뉴스 RSS 링크는 원문 URL을 숨기므로 batchexecute로 복원한 뒤,
같은 URL에서 og:image(대표 이미지)와 본문 텍스트를 함께 추출한다.
실패는 모두 빈 값/False로 폴백한다.
"""
import html as htmllib
import json
import re
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
_BATCH = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
_TAG = re.compile(r"<[^>]+>")


def _get(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")


def _clean(s: str) -> str:
    s = _TAG.sub(" ", s or "")
    s = htmllib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------- URL 복원

def resolve_url(google_news_url: str) -> str | None:
    """구글뉴스 기사 링크 → 원문 publisher URL."""
    try:
        page = _get(google_news_url)
        aid = re.search(r'data-n-a-id="([^"]+)"', page)
        sg = re.search(r'data-n-a-sg="([^"]+)"', page)
        ts = re.search(r'data-n-a-ts="([^"]+)"', page)
        if not (aid and sg and ts):
            return None
        inner = json.dumps([
            "garturlreq",
            [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1,
              None, None, None, None, None, 0, 1],
             "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
            aid.group(1), int(ts.group(1)), sg.group(1),
        ])
        freq = json.dumps([[["Fbv4je", inner, None, "generic"]]])
        data = urllib.parse.urlencode({"f.req": freq}).encode()
        req = urllib.request.Request(
            _BATCH, data=data,
            headers={"User-Agent": UA,
                     "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
        )
        resp = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        clean = (resp.replace("\\\\u003d", "=").replace("\\\\u0026", "&")
                     .replace("\\\\/", "/").replace("\\/", "/"))
        for m in re.findall(r'https?://[^\\"\s,]+', clean):
            if all(x not in m for x in ("news.google", "gstatic", "google.com")):
                return m
    except Exception:
        return None
    return None


# ----------------------------------------------------------- 대표 이미지

def _og_image(html_text: str) -> str | None:
    for pat in (
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
        r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)',
    ):
        m = re.search(pat, html_text, re.I)
        if m:
            src = htmllib.unescape(m.group(1))
            return "https:" + src if src.startswith("//") else src
    return None


def download_image(real_url: str, dest_path) -> bool:
    """원문 URL의 og:image를 dest_path에 저장. 성공하면 True."""
    try:
        img = _og_image(_get(real_url))
        if not img:
            return False
        req = urllib.request.Request(img, headers={"User-Agent": UA})
        r = urllib.request.urlopen(req, timeout=15)
        if "image" not in r.headers.get("Content-Type", ""):
            return False
        data = r.read()
        if len(data) < 3000:  # 아이콘/플레이스홀더 거르기
            return False
        with open(dest_path, "wb") as f:
            f.write(data)
        return True
    except Exception:
        return False


# ----------------------------------------------------------- 본문 텍스트

def _trim(text: str, max_chars: int) -> str:
    """max_chars 이내로 자르되, 마지막 '완결된 문장'에서 끝낸다.
    (문장부호 뒤가 공백/따옴표/끝인 경우만 문장 끝으로 인정 → 미완성 조각 제거)"""
    text = text.strip()
    if len(text) > max_chars:
        text = text[:max_chars]
    best = -1
    # 마침표 뒤가 공백/따옴표/끝/한글/대문자면 문장 끝으로 인정 (숫자는 제외: 3.5 등)
    for m in re.finditer(r"[.!?](?=[\s\"'”’」』가-힣A-Z]|$)", text):
        best = m.end()
    if best >= 40:
        text = text[:best]
    return text.strip()


def _og_description(html_text: str) -> str:
    for pat in (
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+name=["\']twitter:description["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)',
    ):
        m = re.search(pat, html_text, re.I)
        if m:
            desc = _clean(m.group(1))
            if len(desc) >= 40:
                return desc
    return ""


def extract_text(real_url: str, max_chars: int = 320) -> str:
    """원문 기사의 요약(og:description)을 본문으로 사용한다.

    여러 언론사 HTML에서 항상 깨끗하고 주제에 맞는 유일한 소스가 og:description이다.
    본문 <div>/<p> 스크랩은 관련기사 목록·내비게이션·스크립트가 섞여 들어와 쓰지 않는다.
    """
    try:
        html_text = _get(real_url)
    except Exception:
        return ""
    return _trim(_og_description(html_text), max_chars)
