"""Rule-based checks on model output. They catch bad citations, figures that are
not in the cited text and advice wording; they do not prove a claim is true."""

import re

ADVICE = re.compile(
    r"\b(you should|investors should|we recommend|consider (buying|selling)|"
    r"(buy|sell|hold) the (stock|shares|dip))\b",
    re.IGNORECASE,
)
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text.replace(",", "")))


def problems(text: str, ids: list, sources: dict[int, str]) -> list[str]:
    """Why this statement should be rejected; an empty list means it passed."""
    found = []
    if not text.strip():
        found.append("empty statement")
    if not ids or any(not isinstance(i, int) or i not in sources for i in ids):
        found.append(f"citations {ids} are not all article ids")
    cited = " ".join(sources[i] for i in ids if isinstance(i, int) and i in sources)
    missing = numbers(text) - numbers(cited)
    if missing:
        found.append(f"figures not in the cited articles: {', '.join(sorted(missing))}")
    if ADVICE.search(text):
        found.append("reads as investment advice")
    return found
