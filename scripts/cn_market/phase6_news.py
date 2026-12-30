"""Fetch only the CCTV programme catalogue. No market data or credential access."""

import html
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .source import write_once


def days(start, stop):
    d = date.fromisoformat(start)
    while d < date.fromisoformat(stop):
        yield d.strftime("%Y%m%d")
        d += timedelta(days=1)


def directory(d):
    return f"https://tv.cctv.com/lm/xwlb/day/{d}.shtml"


def url_pattern(d):
    # The full replay may have a next-day URL. The programme title defines its issue.
    paths = [(date.fromisoformat(d) + timedelta(days=i)).strftime("%Y/%m/%d/") for i in (0, 1)]
    return r"https://tv\.cctv\.com/(?:" + "|".join(paths) + r")VIDE[a-zA-Z0-9]+\.shtml"


def programme(d, page):
    anchors = re.findall(r"<a\b[^>]+>", page, re.I)
    urls = {
        u
        for tag in anchors
        if "《新闻联播》" in tag and d in tag
        for u in re.findall(url_pattern(d), tag)
    }
    if len(urls) != 1:
        raise ValueError("missing or ambiguous programme")
    return urls.pop()


def topics(d, page):
    if not re.search(r"<title>\s*《新闻联播》\s*" + d, page):
        raise ValueError("wrong broadcast")
    m = re.search(r"<p[^>]*>\s*本期节目主要内容[：:](.*?)</p>", page, re.S)
    if not m:
        raise ValueError("missing bulletin")
    raw = html.unescape(re.sub("<[^>]+>", "\n", m[1]))
    raw = re.split(r"[（(]《新闻联播》", raw)[0]
    parts = re.split(r"[；;\n\r]+", raw)
    items = []
    for s in parts:
        s = re.sub(r"^\s*(?:\d+[.、．]|[（(]\d+[）)])\s*", "", s).strip(" 。；\t")
        if s and s.rstrip("：:") not in ("国内联播快讯", "国际联播快讯"):
            items.append(s)
    if not items:
        raise ValueError("empty bulletin")
    return items


def load_news(root, d):
    path = Path(root) / (d + ".json")
    if not path.is_file():
        return None
    row = json.loads(path.read_text("utf8"))
    if (
        row["date"] != d
        or not re.fullmatch(url_pattern(d), row["url"])
        or datetime.fromisoformat(row["retrieved_at"]).tzinfo is None
        or not isinstance(row["items"], list)
        or not row["items"]
        or not all(isinstance(s, str) and s.strip() for s in row["items"])
    ):
        raise ValueError("inconsistent bulletin")
    return row


def fetch(root, start, stop):
    import requests

    root.mkdir(parents=True, exist_ok=True)

    def download(url):
        time.sleep(0.4)
        res = requests.get(url, timeout=(5, 12), allow_redirects=False)
        if res.status_code != 200:
            raise ValueError(f"HTTP {res.status_code}")
        return res.content.decode("utf8")

    for d in days(start, stop):
        if load_news(root, d):
            continue
        try:
            url = programme(d, download(directory(d)))
            items = topics(d, download(url))
            write_once(
                root / (d + ".json"),
                {
                    "date": d,
                    "url": url,
                    "items": items,
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            print(d, len(items), flush=True)
        except (requests.RequestException, ValueError) as error:
            print(d, type(error).__name__, str(error)[:60], flush=True)
