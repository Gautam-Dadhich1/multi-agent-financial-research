# Multi-Agent Financial Research

Collects market news for 56 assets and writes a short cited research note per asset, using
only free tools and a local model. It is research tooling, **not investment advice**, and it
places no trades.

**Stack:** Python, LangGraph, FastAPI, SQLite, Ollama (`qwen2.5:3b`)

## How it works

    Yahoo Finance RSS -> SQLite -> summariser -> analyst <-> reviewer -> writer -> report

- **Summariser, analyst, writer:** separate prompts to the local model.
- **Reviewer:** plain code, not a model. It rejects insights with missing or invalid citations,
  figures that are not in the cited text, or advice wording. Rejected insights go back to the
  analyst once, then are dropped.

## Run
Needs [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com).

    ollama pull qwen2.5:3b
    uv run python -m finresearch ingest          # fetch news
    uv run python -m finresearch report AAPL     # writes reports/AAPL.md
    uv run python -m finresearch report          # all 56 assets, about an hour on an 8 GB M1
    uv run python -m finresearch stats

API:

    uv run uvicorn finresearch.api:app
    curl -X POST localhost:8000/ingest/AAPL
    curl -X POST localhost:8000/reports/AAPL

Set `FINRESEARCH_MODEL` or `OLLAMA_URL` to change the model or server. The API has no
authentication, so keep it on localhost.

Tests (no model or network needed; also run by GitHub Actions): `uv run python -m unittest`

## Measured
One run on 11 Dec 2026, 8 GB M1 MacBook Air with other work running.

| What | Result |
|---|---|
| Feed items fetched, 56 assets, 9.9 s | 1,036 |
| Unique articles among them | 871 |
| Unique articles published in the previous 24 h | 618 |
| Items actually read by the model (up to 8 per asset, last 48 h) | 442 |
| Assets with at least one insight | 46 of 56 |
| Insights kept / rejected after one retry | 141 / 17 |
| Median time per report / all 56 | 47 s / 56 min |

**Accuracy spot check:** I (the AI assistant that built this) compared 20 randomly sampled
insights with their cited headline and description. 14 were supported and on topic, 5 added or
changed meaning, and 1 was accurate but about another company. This is a small sample judged by
one non-independent reader, so treat it as a rough guide.

## Limits
- The reviewer checks citations and figures, not meaning. Observed errors include crediting one
  company's product to another and inventing a cause for a price fall.
- Only the headline and short feed description are read, never the full article.
- One news source. Its feeds include stories that are mostly about other companies.
- Article text is untrusted; prompts tell the model to ignore instructions in it, which does not
  guarantee it will. Prompt injection has not been tested.
- Not built: scheduling, authentication, rate limiting, deployment, price data, a web page.
- Ingest volume was measured once; a daily total from repeated polling is not measured.
- No manual-research baseline exists, so no time saving is claimed.
- Feeds are for personal, non-commercial reading. Fetched articles and reports are not committed.
