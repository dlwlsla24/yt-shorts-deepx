"""구글 뉴스 RSS에서 딥엑스 관련 기사를 수집한다."""
import re
import urllib.parse

import feedparser

_TAG = re.compile(r"<[^>]+>")


def _clean(html: str) -> str:
    text = _TAG.sub(" ", html or "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch(query: str, limit: int = 10) -> list[dict]:
    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=ko&gl=KR&ceid=KR:ko"
    )
    feed = feedparser.parse(url)
    items = []
    for e in feed.entries[:limit]:
        items.append(
            {
                "title": _clean(e.get("title", "")),
                "link": e.get("link", ""),
                "summary": _clean(e.get("summary", "")),
                "published": e.get("published", ""),
            }
        )
    return items


if __name__ == "__main__":
    for it in fetch("딥엑스 OR DEEPX", limit=5):
        print("-", it["title"])
