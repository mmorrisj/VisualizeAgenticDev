"""Keyword search over the catalogue (spec section 11.4).

Deliberately simple and the same for every team: what differs between teams is
which text is searched (their notes, above all) and what each result shows.
Matching is on whole words, so it cannot tell that "clients" means customers
unless a note says so. That limit is part of the exercise.
"""

from __future__ import annotations

import re

from .catalog import Catalog, Dataset

FIELDS = ("name", "note", "description", "columns")
WEIGHTS = {"name": 3.0, "note": 2.5, "description": 2.0, "columns": 1.0}
STOP = {"a", "an", "and", "are", "by", "did", "do", "for", "from", "have", "how", "in", "is", "it", "many",
        "much", "of", "on", "our", "per", "the", "to", "was", "we", "were", "what", "which", "with"}


def words(text: str) -> list[str]:
    """Lower-case words; snake_case and CamelCase names are split into their parts."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]


def _stem(word: str) -> str:
    """Enough to match "orders" with "order" and "tickets" with "ticket"; nothing cleverer."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _field_text(dataset: Dataset, field: str) -> str:
    if field == "columns":
        return " ".join(c.name for c in dataset.columns)
    return getattr(dataset, field)


def score(dataset: Dataset, query_words: set[str], search_in: tuple[str, ...]) -> float:
    total = 0.0
    for field in search_in:
        present = {_stem(w) for w in words(_field_text(dataset, field))}
        total += WEIGHTS[field] * len(query_words & present)
    return total


def search(catalog: Catalog, query: str, search_in: tuple[str, ...] = FIELDS, max_results: int = 5,
           include_unmatched: bool = False) -> list[Dataset]:
    """The best-matching datasets, best first. Ties keep catalogue order. No match returns nothing,
    unless `include_unmatched` lists the rest of the catalogue after the matches (the naive design)."""
    query_words = {_stem(w) for w in words(query) if w not in STOP}
    scored = [(score(d, query_words, search_in), i, d) for i, d in enumerate(catalog.datasets)]
    ranked = sorted((s for s in scored if include_unmatched or s[0] > 0), key=lambda s: (-s[0], s[1]))
    return [d for _, _, d in ranked[:max_results]]
