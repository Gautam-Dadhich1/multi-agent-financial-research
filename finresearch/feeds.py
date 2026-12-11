"""Fetch and parse Yahoo Finance's per-symbol RSS feeds."""

import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime

FEED_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline"


@dataclass(frozen=True)
class Article:
    symbol: str
    title: str
    summary: str
    link: str
    published: str  # ISO 8601, UTC


def _clean(text: str | None) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return " ".join(text.split())


def parse_feed(symbol: str, xml: bytes) -> list[Article]:
    """Items without a title, link or readable date are skipped."""
    articles = []
    for item in ET.fromstring(xml).iter("item"):
        title = _clean(item.findtext("title"))
        link = (item.findtext("link") or "").strip().split("?")[0]
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "")
        except ValueError:
            continue
        if not title or not link.startswith("http"):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        articles.append(Article(
            symbol, title, _clean(item.findtext("description")), link,
            when.astimezone(timezone.utc).isoformat(),
        ))
    return articles


def fetch(symbol: str, timeout: float = 20) -> list[Article]:
    query = urllib.parse.urlencode({"s": symbol, "region": "US", "lang": "en-US"})
    request = urllib.request.Request(
        f"{FEED_URL}?{query}", headers={"User-Agent": "finresearch/0.1"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_feed(symbol, response.read())


def fetch_all(symbols, fetcher=fetch, workers: int = 4):
    """Return (articles, {symbol: error}). One bad feed does not stop the rest."""
    def one(symbol):
        try:
            return symbol, fetcher(symbol), None
        except (OSError, ET.ParseError) as error:
            return symbol, [], str(error)

    articles, errors = [], {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for symbol, found, error in pool.map(one, symbols):
            articles.extend(found)
            if error:
                errors[symbol] = error
    return articles, errors
