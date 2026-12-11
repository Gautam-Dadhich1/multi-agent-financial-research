"""SQLite storage for articles, de-duplicated per symbol and link."""

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from .feeds import Article

DEFAULT_DB = "finresearch.db"


class Store:
    def __init__(self, path: str = DEFAULT_DB):
        self.path = path
        with self._connect() as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS articles (symbol TEXT, title TEXT, "
                "summary TEXT, link TEXT, published TEXT, UNIQUE(symbol, link))"
            )

    def _connect(self):
        return closing(sqlite3.connect(self.path))

    def add(self, articles) -> int:
        """Insert new articles and return how many were new."""
        with self._connect() as db, db:
            before = db.total_changes
            db.executemany(
                "INSERT OR IGNORE INTO articles VALUES (?, ?, ?, ?, ?)",
                [(a.symbol, a.title, a.summary, a.link, a.published) for a in articles],
            )
            return db.total_changes - before

    def recent(self, symbol: str, name: str, hours: int, limit: int) -> list[Article]:
        """Recent articles: headline names the asset, then body does, then the rest.
        Newest first within each group."""
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM articles WHERE symbol = ? AND published >= ? "
                "ORDER BY published DESC",
                (symbol, cutoff),
            ).fetchall()
        found = [Article(*row) for row in rows]
        found.sort(  # stable sort
            key=lambda a: (name.lower() not in a.title.lower(),
                           not mentions(a, symbol, name))
        )
        return found[:limit]

    def stats(self, hours: int = 24) -> dict:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        with self._connect() as db:
            count = lambda sql, *args: db.execute(sql, args).fetchone()[0]
            return {
                "stored_rows": count("SELECT COUNT(*) FROM articles"),
                "unique_articles": count("SELECT COUNT(DISTINCT link) FROM articles"),
                "unique_published_in_window": count(
                    "SELECT COUNT(DISTINCT link) FROM articles WHERE published >= ?", cutoff
                ),
                "symbols": count("SELECT COUNT(DISTINCT symbol) FROM articles"),
                "window_hours": hours,
            }


def mentions(article: Article, symbol: str, name: str) -> bool:
    text = f"{article.title} {article.summary}"
    return name.lower() in text.lower() or f"({symbol})" in text
