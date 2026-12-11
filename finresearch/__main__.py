"""Command line: ingest news, write reports, show corpus statistics."""

import argparse
import json
import pathlib
import statistics
import time

from . import pipeline
from .llm import MODEL
from .store import DEFAULT_DB, Store
from .symbols import SYMBOLS


def main():
    parser = argparse.ArgumentParser(prog="finresearch")
    parser.add_argument("--db", default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ingest", help="fetch news for every tracked asset")
    commands.add_parser("stats", help="count stored articles")
    report = commands.add_parser("report", help="write reports for some assets")
    report.add_argument("symbols", nargs="*", help="default: every tracked asset")
    report.add_argument("--out", default="reports")
    args = parser.parse_args()
    store = Store(args.db)

    if args.command == "ingest":
        print(json.dumps(pipeline.ingest(store), indent=2))
    elif args.command == "stats":
        print(json.dumps(store.stats(), indent=2))
    else:
        run(store, [s.upper() for s in args.symbols] or list(SYMBOLS), pathlib.Path(args.out))


def run(store, symbols, out):
    out.mkdir(parents=True, exist_ok=True)
    unknown = [s for s in symbols if s not in SYMBOLS]
    if unknown:
        raise SystemExit(f"unknown symbols: {', '.join(unknown)}")
    started, reports = time.perf_counter(), []
    for symbol in symbols:
        report = pipeline.research(store, symbol)
        (out / f"{symbol}.md").write_text(pipeline.render(report))
        reports.append(report)
        print(f"{symbol}: {len(report['insights'])} insights, {report['seconds']}s", flush=True)
    sources = [s for r in reports for s in r["sources"]]
    summary = {
        "model": MODEL,
        "reports": len(reports),
        "reports_with_insights": sum(bool(r["insights"]) for r in reports),
        "reports_with_overview": sum(bool(r["overview"]) for r in reports),
        "insights": sum(len(r["insights"]) for r in reports),
        "insights_rejected_after_retry": sum(len(r["rejected"]) for r in reports),
        "reports_that_retried": sum(r["revisions"] > 0 for r in reports),
        "source_items": len(sources),
        "source_items_naming_asset": sum(s["names_asset"] for s in sources),
        "median_seconds": statistics.median(r["seconds"] for r in reports),
        "total_seconds": round(time.perf_counter() - started, 1),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


main()
