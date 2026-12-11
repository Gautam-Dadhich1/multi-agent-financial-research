import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from finresearch import agents, pipeline
from finresearch.api import create_app
from finresearch.store import Store
from tests.test_core import NOW, feeds, rss


class FakeLLM:
    """Replies per agent; the analyst's replies are consumed in order."""

    def __init__(self, *analyses, overview="Apple had a good day."):
        self.analyses = list(analyses)
        self.overview = overview
        self.prompts = []

    def __call__(self, system, prompt):
        self.prompts.append((system, prompt))
        if system == agents.SUMMARISER:
            return {"summaries": [{"id": "1", "summary": "Apple sales rose 5%."}, "junk"]}
        if system == agents.ANALYST:
            return self.analyses.pop(0)
        return {"overview": self.overview}


GOOD = {"insights": [{"text": "Apple sales rose 5%.", "tone": "positive", "ids": ["1"]}]}
BAD = {"insights": [{"text": "Apple sales rose 50%.", "tone": "positive", "ids": [1]}]}


def fetcher(symbol):
    return feeds.parse_feed(symbol, rss(("Apple sales rise 5%", "", "https://x.test/a", NOW)))


class AgentTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "t.db")
        self.store = Store(self.db)
        pipeline.ingest(self.store, ["AAPL"], fetcher)

    def test_good_run_cites_sources(self):
        report = pipeline.research(self.store, "AAPL", FakeLLM(GOOD))
        self.assertEqual(report["revisions"], 0)
        self.assertEqual(report["insights"][0]["ids"], [1])
        self.assertIn("(positive) Apple sales rose 5%. [1]", pipeline.render(report))

    def test_rejected_insight_goes_back_to_analyst(self):
        llm = FakeLLM(BAD, GOOD)
        report = pipeline.research(self.store, "AAPL", llm)
        self.assertEqual((report["revisions"], len(report["insights"])), (1, 1))
        self.assertTrue(any("figures not in" in p for _, p in llm.prompts))

    def test_retries_are_bounded_and_bad_insights_dropped(self):
        llm = FakeLLM(BAD, BAD)
        report = pipeline.research(self.store, "AAPL", llm)
        self.assertEqual((report["insights"], len(report["rejected"])), ([], 1))
        self.assertEqual(report["overview"], "")
        self.assertIn("No insight passed review.", pipeline.render(report))

    def test_overview_with_new_figure_is_dropped(self):
        llm = FakeLLM(GOOD, overview="Sales rose 99%.")
        self.assertEqual(pipeline.research(self.store, "AAPL", llm)["overview"], "")

    def test_no_news_means_no_model_calls(self):
        llm = FakeLLM()
        self.assertEqual(pipeline.research(self.store, "MSFT", llm)["sources"], [])
        self.assertEqual(llm.prompts, [])

    def test_api(self):
        client = TestClient(create_app(self.db, FakeLLM(GOOD), fetcher))
        self.assertEqual(client.get("/health").json()["unique_articles"], 1)
        self.assertEqual(client.post("/ingest/aapl").json()["new_rows"], 0)
        self.assertEqual(len(client.post("/reports/aapl").json()["insights"]), 1)
        self.assertEqual(client.post("/reports/NOPE").status_code, 404)
        self.assertEqual(client.post("/reports/AAPL?hours=0").status_code, 422)


if __name__ == "__main__":
    unittest.main()
