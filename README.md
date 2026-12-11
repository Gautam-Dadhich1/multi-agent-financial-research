# Multi-Agent Financial Research

Turns recent Yahoo Finance headlines for a stock or crypto asset into a short,
cited research note, using a local model through Ollama. No API keys.

The output is machine-written and is not investment advice.

## How it works

```
Yahoo Finance RSS -> SQLite -> summariser -> analyst <-> reviewer -> writer
```

The agents are wired with LangGraph. Summariser, analyst and writer are model
prompts. The reviewer is plain code that rejects an insight if it:

- cites an article id that does not exist,
- states a figure that is not in the cited articles, or
- reads as investment advice.

Rejected insights go back to the analyst once. These checks catch some errors;
they do not prove that a claim is true.

## Run

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/) and
[Ollama](https://ollama.com).

```bash
ollama pull qwen2.5:3b
uv sync
uv run python -m finresearch ingest
uv run python -m finresearch report AAPL NVDA
```

Reports are written to `reports/`. `uv run python -m finresearch stats` counts
the stored articles. Set `FINRESEARCH_MODEL` or `OLLAMA_URL` to change the model
or server.

On an Apple M1 with 8 GB, one report with the default model took about 4.5
minutes in a single trial.

## HTTP API

```bash
uv run uvicorn finresearch.api:app
```

| Request | Does |
| --- | --- |
| `GET /health` | Status and article counts |
| `POST /ingest/{symbol}` | Fetch news for one asset |
| `POST /reports/{symbol}?hours=48` | Write a report from stored articles |

The API has no authentication; keep it on localhost.

## Tests

```bash
uv run python -m unittest
```

The tests inject a fake model, so they need neither Ollama nor the network.

## Limitations

- A fixed list of assets (`finresearch/symbols.py`)
- Only the headline and feed summary are read, not the full article
- Relevance is decided by matching the company name or ticker
- Output quality is not evaluated against a labelled set
