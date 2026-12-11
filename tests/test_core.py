import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

from finresearch import feeds, review
from finresearch.store import Store


def rss(*items):
    body = "".join(
        f"<item><title>{t}</title><description>{d}</description>"
        f"<link>{l}</link><pubDate>{p}</pubDate></item>"
        for t, d, l, p in items
    )
    return f"<rss><channel>{body}</channel></rss>".encode()


NOW = format_datetime(datetime.now(timezone.utc))
OLD = format_datetime(datetime.now(timezone.utc) - timedelta(days=10))


class FeedTests(unittest.TestCase):
    def test_parses_and_cleans(self):
        xml = rss(("Apple &amp;amp; chips", "&lt;p&gt;Up  5%&lt;/p&gt;", "https://x.test/a?src=rss", NOW))
        [article] = feeds.parse_feed("AAPL", xml)
        self.assertEqual((article.title, article.summary), ("Apple & chips", "Up 5%"))
        self.assertEqual(article.link, "https://x.test/a")

    def test_skips_broken_items(self):
        xml = rss(("t", "", "https://x.test/a", "not a date"), ("", "", "https://x.test/b", NOW),
                  ("t", "", "javascript:1", NOW))
        self.assertEqual(feeds.parse_feed("AAPL", xml), [])

    def test_one_failing_feed_is_reported(self):
        def fetcher(symbol):
            if symbol == "BAD":
                raise OSError("boom")
            return feeds.parse_feed(symbol, rss(("t", "", "https://x.test/a", NOW)))

        articles, errors = feeds.fetch_all(["AAPL", "BAD"], fetcher)
        self.assertEqual((len(articles), errors), (1, {"BAD": "boom"}))


class StoreTests(unittest.TestCase):
    def test_dedupes_filters_by_age_and_ranks_mentions(self):
        xml = rss(("Apple rises", "", "https://x.test/a", NOW),
                  ("Other news", "", "https://x.test/b", NOW),
                  ("Chip maker news", "Works with Apple", "https://x.test/d", NOW),
                  ("Apple last week", "", "https://x.test/c", OLD))
        articles = feeds.parse_feed("AAPL", xml)
        with tempfile.TemporaryDirectory() as folder:
            store = Store(str(Path(folder) / "t.db"))
            self.assertEqual(store.add(articles), 4)
            self.assertEqual(store.add(articles), 0)
            titles = [a.title for a in store.recent("AAPL", "Apple", 48, 5)]
            self.assertEqual(titles, ["Apple rises", "Chip maker news", "Other news"])
            self.assertEqual(store.stats()["unique_published_in_window"], 3)


class ReviewTests(unittest.TestCase):
    sources = {1: "Revenue rose 12% to $1,200 million"}

    def test_accepts_supported_statement(self):
        self.assertEqual(review.problems("Revenue hit $1200 million", [1], self.sources), [])

    def test_rejects_bad_citation_figure_and_advice(self):
        self.assertTrue(review.problems("Revenue rose", [2], self.sources))
        self.assertTrue(review.problems("Revenue rose", [], self.sources))
        self.assertTrue(review.problems("Revenue rose 15%", [1], self.sources))
        self.assertTrue(review.problems("Investors should wait", [1], self.sources))


if __name__ == "__main__":
    unittest.main()
