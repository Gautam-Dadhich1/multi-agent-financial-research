"""Ingest news, run the agents for one asset and render the report."""

import time
from datetime import datetime, timezone

from .agents import build_graph
from .feeds import fetch, fetch_all
from .llm import ollama
from .store import Store, mentions
from .symbols import SYMBOLS


def ingest(store: Store, symbols=None, fetcher=fetch) -> dict:
    started = time.perf_counter()
    symbols = list(symbols or SYMBOLS)
    articles, errors = fetch_all(symbols, fetcher)
    return {
        "requested_symbols": len(symbols),
        "fetched_items": len(articles),
        "new_rows": store.add(articles),
        "errors": errors,
        "seconds": round(time.perf_counter() - started, 1),
    }


def research(store: Store, symbol: str, llm=ollama, hours: int = 48, limit: int = 8) -> dict:
    """Run the graph on stored articles. No articles means no model calls."""
    started = time.perf_counter()
    name = SYMBOLS.get(symbol, symbol)
    articles = store.recent(symbol, name, hours, limit)
    result = {"insights": [], "overview": "", "rejected": []}
    if articles:
        result = build_graph(llm).invoke({"symbol": symbol, "name": name, "articles": articles})
    return {
        "symbol": symbol,
        "name": name,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "overview": result["overview"],
        "insights": result["insights"],
        "rejected": result["rejected"],
        "revisions": result.get("revisions", 0),
        "sources": [
            {"id": i, "title": a.title, "link": a.link, "published": a.published,
             "names_asset": mentions(a, symbol, name)}
            for i, a in enumerate(articles, 1)
        ],
        "seconds": round(time.perf_counter() - started, 1),
    }


def render(report: dict) -> str:
    lines = [
        f"# {report['name']} ({report['symbol']})",
        f"Generated {report['generated']} from {len(report['sources'])} news items.",
        "Machine-written research summary, not investment advice. Check the sources.",
        "",
    ]
    if report["overview"]:
        lines += [report["overview"], ""]
    if report["insights"]:
        lines.append("## Insights")
        for item in report["insights"]:
            cites = "".join(f"[{i}]" for i in item["ids"])
            lines.append(f"- ({item['tone']}) {item['text']} {cites}")
    else:
        lines.append("No insight passed review." if report["sources"] else "No recent news.")
    if report["sources"]:
        lines += ["", "## Sources"]
        lines += [f"{s['id']}. {s['title']} ({s['published'][:10]}) {s['link']}"
                  for s in report["sources"]]
    return "\n".join(lines) + "\n"
