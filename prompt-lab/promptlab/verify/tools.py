"""What a check gets (spec section 4.1), inside a budget per report (section 4.2).

A check is team-written Python. These tools are its only way to the data and
the model, and each use is counted. Going over a budget raises
BudgetExceeded, which a check may catch and carry on without.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from ..discovery.catalog import Catalog
from ..discovery.database import QueryRefused
from .reports import Report

MAX_PROMPT_CHARS = 40_000
# Words that can follow a table name in SQL and are not an alias for it.
NOT_AN_ALIAS = {"where", "join", "inner", "left", "right", "full", "cross", "on", "group", "order", "limit", "having",
                "union", "except", "intersect", "using", "natural", "window", "offset", "fetch", "for"}


@dataclass(frozen=True)
class Budget:
    queries: int = 20
    query_rows: int = 50
    model_calls: int = 3
    model_input_tokens: int = 20_000
    wall_seconds: float = 120.0          # all checks on one report; enforced by the runner


class BudgetExceeded(Exception):
    """A check asked for more than its report's budget allows."""


class QueryError(Exception):
    """A query the database or its guard refused. The message says why."""


@dataclass
class Finding:
    kind: str
    evidence: str
    check: str = ""


@dataclass
class Usage:
    queries: int = 0
    model_calls: int = 0
    model_input_tokens: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def replace_table(sql: str, table: str, subquery: str) -> str:
    """The same SQL with every use of `table` as a table swapped for `(subquery)`.

    For differential checks: run a report's query against a corrected version
    of one table and see whether the number moves. An existing alias is kept;
    otherwise the table's own name becomes the alias, so column references
    still work.

    This is a text substitution, not a SQL parser. It leaves `table.column`
    references alone, and it is wrong for a table name that also appears as a
    column name or inside a string. Check the result on anything unusual.
    """
    pattern = re.compile(rf'(?<![\w."])"?{re.escape(table)}"?(?![\w"])(?!\s*\.)(\s+(?:as\s+)?(\w+))?', re.I)

    def swap(match: re.Match) -> str:
        following = match.group(2)
        if following and following.lower() not in NOT_AN_ALIAS and following.lower() != "as":
            return f"({subquery}) AS {following}"
        rest = match.group(1) or ""
        return f"({subquery}) AS {table}{rest}"

    return pattern.sub(swap, sql)


class CheckTools:
    def __init__(self, report: Report, database, catalog: Catalog, budget: Budget = Budget(), ask_model=None):
        self.report, self.catalog, self.budget = report, catalog, budget
        self._database, self._ask_model = database, ask_model
        self.usage = Usage()
        self.log: list[dict] = []        # every tool use, in order, for `verify explain`

    def _spend_query(self):
        if self.usage.queries >= self.budget.queries:
            raise BudgetExceeded(f"this report's {self.budget.queries} queries are used up")
        self.usage.queries += 1

    def query(self, sql: str) -> list[tuple]:
        """Run one read-only query and return its rows (at most the row cap)."""
        self._spend_query()
        entry = {"tool": "query", "sql": sql, "ok": False}
        self.log.append(entry)
        try:
            rows = self._database.query(sql, self.budget.query_rows).rows
        except QueryRefused as err:
            entry["error"] = str(err)
            raise QueryError(str(err)) from None
        entry.update(ok=True, rows=len(rows))
        return rows

    def tables(self, sql: str) -> list[str]:
        """The tables a query would read, without running it. Counts as a query."""
        self._spend_query()
        entry = {"tool": "tables", "sql": sql, "ok": False}
        self.log.append(entry)
        try:
            found = self._database.tables(sql)
        except QueryRefused as err:
            entry["error"] = str(err)
            raise QueryError(str(err)) from None
        entry["ok"] = True
        return found

    @staticmethod
    def replace_table(sql: str, table: str, subquery: str) -> str:
        return replace_table(sql, table, subquery)

    def ask(self, prompt: str) -> str:
        """One question to the model. Limited in number, size and total tokens."""
        if self._ask_model is None or self.budget.model_calls == 0:
            raise BudgetExceeded("the model is not available to checks on this course")
        if self.usage.model_calls >= self.budget.model_calls:
            raise BudgetExceeded(f"this report's {self.budget.model_calls} model calls are used up")
        if len(prompt) > MAX_PROMPT_CHARS:
            raise BudgetExceeded(f"the prompt is longer than {MAX_PROMPT_CHARS} characters")
        if self.usage.model_input_tokens >= self.budget.model_input_tokens:
            raise BudgetExceeded(f"this report's {self.budget.model_input_tokens} model input tokens are used up")
        self.usage.model_calls += 1
        text, tokens = self._ask_model(prompt)
        self.usage.model_input_tokens += tokens
        self.log.append({"tool": "ask", "prompt_chars": len(prompt), "input_tokens": tokens, "ok": True})
        return text

    @staticmethod
    def finding(kind: str, evidence: str) -> Finding:
        return Finding(str(kind).strip() or "unspecified", str(evidence).strip())
