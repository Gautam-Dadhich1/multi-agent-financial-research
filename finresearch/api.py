"""HTTP API. Run: uv run uvicorn finresearch.api:app"""

import os
from urllib.error import URLError

from fastapi import FastAPI, HTTPException, Query

from . import pipeline
from .llm import ollama
from .store import DEFAULT_DB, Store
from .symbols import SYMBOLS


def create_app(db: str | None = None, llm=ollama, fetcher=pipeline.fetch) -> FastAPI:
    app = FastAPI(title="Financial research (not investment advice)")
    store = Store(db or os.environ.get("FINRESEARCH_DB", DEFAULT_DB))

    def known(symbol: str) -> str:
        symbol = symbol.upper()
        if symbol not in SYMBOLS:
            raise HTTPException(404, "unknown symbol")
        return symbol

    @app.get("/health")
    def health():
        return {"status": "ok", **store.stats()}

    @app.post("/ingest/{symbol}")
    def ingest(symbol: str):
        return pipeline.ingest(store, [known(symbol)], fetcher)

    @app.post("/reports/{symbol}")
    def report(symbol: str, hours: int = Query(48, ge=1, le=720)):
        try:
            return pipeline.research(store, known(symbol), llm, hours)
        except (URLError, TimeoutError):
            raise HTTPException(503, "model server is not reachable")

    return app


app = create_app()
