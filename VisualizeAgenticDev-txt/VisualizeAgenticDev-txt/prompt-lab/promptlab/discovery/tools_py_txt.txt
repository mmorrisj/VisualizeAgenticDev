"""The four tools a team designs (spec section 3.1), inside limits a team cannot change (section 9).

A team's `tools.yaml` holds ToolSettings: what the search looks at and shows,
how much a description shows, whether sample rows are offered, and how query
results come back. HardLimits belong to the instructor. Settings that ask for
more than the limits allow are refused when the design is loaded, with the
reason, so a team finds out before the scored run, not during it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from ..harness_adapter import Tool
from .catalog import Catalog, Dataset
from .database import QueryRefused, QueryResult
from .search import FIELDS, search

SearchField = Literal["name", "note", "description", "columns"]
ShowField = Literal["description", "note", "rows", "columns"]
SUMMARY_ROWS = 5


@dataclass(frozen=True)
class HardLimits:
    """Set by the instructor for the whole course. Not reachable from a team's folder."""

    max_query_rows: int = 50
    allow_sample_rows: bool = False
    max_sample_rows: int = 5
    max_result_chars: int = 8000
    statement_timeout_s: float = 30.0   # applied by the database connection


class SearchSettings(BaseModel):
    search_in: list[SearchField] = list(FIELDS)
    max_results: int = Field(default=5, ge=1, le=500)
    list_everything: bool = False                          # after the matches, list the rest of the catalogue too
    show: list[ShowField] = ["description", "note"]
    max_columns: int = Field(default=8, ge=1, le=500)     # per result, when columns are shown


class DescribeSettings(BaseModel):
    show: list[ShowField] = ["description", "note", "rows", "columns"]
    max_columns: int = Field(default=60, ge=1, le=500)
    types: bool = True


class SampleSettings(BaseModel):
    enabled: bool = False
    rows: int = Field(default=3, ge=1)


class QuerySettings(BaseModel):
    max_rows: int = Field(default=20, ge=1)
    summarise: bool = False                                # show the first few rows and a count, not every row


class ToolSettings(BaseModel):
    search: SearchSettings = SearchSettings()
    describe: DescribeSettings = DescribeSettings()
    sample: SampleSettings = SampleSettings()
    query: QuerySettings = QuerySettings()


class DesignError(ValueError):
    """A design that asks for more than the limits allow. Shown to the team as is."""


# Functions a team may define in tools.py (spec section 3.3). They receive plain copies of
# catalogue entries or of rows the limits already allowed, and return text or names. They
# never see the database, and what they return still passes through the size limit.
HOOKS = {
    "rank": "rank(query, datasets) -> list of dataset names, best first; replaces the keyword ranking",
    "format_search": "format_search(results) -> text for a search result",
    "format_describe": "format_describe(dataset) -> text for one dataset",
    "format_query": "format_query(columns, rows, truncated) -> text for a query result",
}


def _cell(value) -> str:
    return "NULL" if value is None else str(value)


class Toolbox:
    """One session's tools: a catalogue (with the team's notes), settings, the database, and the limits."""

    def __init__(self, catalog: Catalog, settings: ToolSettings, database, limits: HardLimits = HardLimits(),
                 hooks: dict | None = None):
        if settings.query.max_rows > limits.max_query_rows:
            raise DesignError(f"query.max_rows is {settings.query.max_rows}; the limit is {limits.max_query_rows}")
        if settings.sample.enabled and not limits.allow_sample_rows:
            raise DesignError("sample.enabled is on, but sample rows are turned off for this course")
        if settings.sample.enabled and settings.sample.rows > limits.max_sample_rows:
            raise DesignError(f"sample.rows is {settings.sample.rows}; the limit is {limits.max_sample_rows}")
        self.catalog, self.settings, self.database, self.limits = catalog, settings, database, limits
        self.queried: list[list[str]] = []   # per successful run_query: the datasets it read
        unknown = sorted(set(hooks or {}) - set(HOOKS))
        if unknown:
            raise DesignError(f"tools.py defines hooks that do not exist: {unknown}. Available: {sorted(HOOKS)}")
        self.hooks = dict(hooks or {})

    def _hook(self, name: str, *args):
        """Call a team's function. Whatever goes wrong inside it is a failed tool call, not a crash."""
        try:
            return self.hooks[name](*args)
        except Exception as err:  # noqa: BLE001 - team code; the agent sees the failure
            raise ValueError(f"the design's tools.py failed in {name}: {type(err).__name__}: {err}") from None

    @staticmethod
    def _plain(dataset: Dataset) -> dict:
        return dataset.model_dump()

    # --- shared ------------------------------------------------------------------------
    def _cap(self, text: str) -> str:
        limit = self.limits.max_result_chars
        if len(text) <= limit:
            return text
        note = f"\n[cut: {len(text) - limit} more characters were removed; ask for less]"
        return text[:max(0, limit - len(note))] + note

    def _dataset(self, name) -> Dataset:
        dataset = self.catalog.get(str(name or ""))
        if dataset is None:
            raise ValueError(f"there is no dataset named {name!r}; use search_catalog to find names")
        return dataset

    @staticmethod
    def _lines(dataset: Dataset, show: list[str], max_columns: int, types: bool = False) -> list[str]:
        lines = []
        if "rows" in show and dataset.rows is not None:
            lines.append(f"rows: {dataset.rows}")
        if "description" in show and dataset.description:
            lines.append(f"description: {dataset.description}")
        if "note" in show and dataset.note:
            lines.append(f"note: {dataset.note}")
        if "columns" in show and dataset.columns:
            shown = dataset.columns[:max_columns]
            names = [f"{c.name} {c.type}".strip() if types else c.name for c in shown]
            more = len(dataset.columns) - len(shown)
            lines.append("columns: " + ", ".join(names) + (f" (+{more} more)" if more > 0 else ""))
        return lines

    def _table(self, result: QueryResult, max_rows: int, summarise: bool) -> str:
        if not result.columns:
            return "(the statement returned nothing)"
        if not result.rows:
            return "\t".join(result.columns) + "\n(no rows)"
        rows = result.rows
        notes = []
        if result.truncated:
            notes.append(f"(only the first {max_rows} rows are shown; ask for an aggregate, not raw rows)")
        if summarise and len(rows) > SUMMARY_ROWS:
            notes.append(f"({len(rows)}{'+' if result.truncated else ''} rows; the first {SUMMARY_ROWS} are shown)")
            rows = rows[:SUMMARY_ROWS]
        lines = ["\t".join(result.columns)] + ["\t".join(_cell(v) for v in row) for row in rows]
        return "\n".join(lines + notes)

    # --- the four tools --------------------------------------------------------------------
    def search_catalog(self, inp: dict) -> str:
        s = self.settings.search
        query = str(inp.get("query", ""))
        if "rank" in self.hooks:
            names = self._hook("rank", query, [self._plain(d) for d in self.catalog.datasets])
            if not isinstance(names, list):
                raise ValueError("the design's tools.py failed in rank: it must return a list of dataset names")
            unique = dict.fromkeys(str(n).strip().lower() for n in names)      # keep the team's order, drop repeats
            found = [d for d in (self.catalog.get(n) for n in unique) if d is not None][:s.max_results]
        else:
            found = search(self.catalog, query, tuple(s.search_in), s.max_results, s.list_everything)
        if not found:
            return "No datasets matched. Try other words."
        if "format_search" in self.hooks:
            return self._cap(str(self._hook("format_search", [self._plain(d) for d in found])))
        blocks = []
        for i, dataset in enumerate(found, 1):
            lines = [f"[{i}] {dataset.name}"] + [f"    {line}" for line in self._lines(dataset, s.show, s.max_columns)]
            blocks.append("\n".join(lines))
        return self._cap("\n".join(blocks))

    def describe_dataset(self, inp: dict) -> str:
        dataset = self._dataset(inp.get("name"))
        if "format_describe" in self.hooks:
            return self._cap(str(self._hook("format_describe", self._plain(dataset))))
        s = self.settings.describe
        lines = [dataset.name] + self._lines(dataset, s.show, s.max_columns, s.types)
        if dataset.blocked:
            lines.append("This dataset may not be queried.")
        return self._cap("\n".join(lines))

    def sample_rows(self, inp: dict) -> str:
        if not (self.settings.sample.enabled and self.limits.allow_sample_rows):
            raise ValueError("sample rows are not available")
        dataset = self._dataset(inp.get("name"))
        rows = min(self.settings.sample.rows, self.limits.max_sample_rows)
        try:
            result = self.database.query(f'SELECT * FROM "{dataset.name}" LIMIT {rows}', rows)
        except QueryRefused as err:
            raise ValueError(str(err)) from None
        return self._cap(self._table(result, rows, False))

    def run_query(self, inp: dict) -> str:
        max_rows = min(self.settings.query.max_rows, self.limits.max_query_rows)
        try:
            result = self.database.query(str(inp.get("sql", "")), max_rows)
        except QueryRefused as err:
            raise ValueError(str(err)) from None
        self.queried.append(result.tables)
        if "format_query" in self.hooks:
            return self._cap(str(self._hook("format_query", list(result.columns), [list(r) for r in result.rows],
                                            result.truncated)))
        return self._cap(self._table(result, max_rows, self.settings.query.summarise))

    def tools(self) -> tuple[Tool, ...]:
        def definition(name, description, argument, meaning):
            return {"name": name, "description": description,
                    "input_schema": {"type": "object", "properties": {argument: {"type": "string", "description": meaning}},
                                     "required": [argument]}}

        offered = [
            Tool(definition("search_catalog", "Search the catalogue of datasets by keyword. Returns the best matches.",
                            "query", "Words to look for"), self.search_catalog),
            Tool(definition("describe_dataset", "Show what is known about one dataset: its columns and any notes.",
                            "name", "The dataset's exact name"), self.describe_dataset),
        ]
        if self.settings.sample.enabled and self.limits.allow_sample_rows:
            offered.append(Tool(definition("sample_rows", "Show a few example rows from one dataset.",
                                           "name", "The dataset's exact name"), self.sample_rows))
        offered.append(Tool(definition(
            "run_query", f"Run one read-only SQL query ({self.database.dialect}) over the datasets, which are tables. "
                         f"Returns at most {min(self.settings.query.max_rows, self.limits.max_query_rows)} rows, "
                         "so ask for aggregates.", "sql", "One SELECT statement"), self.run_query))
        return tuple(offered)
