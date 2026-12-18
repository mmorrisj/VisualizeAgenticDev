"""Read-only access to the datasets (spec section 9).

SQLite is supported here, which is what the synthetic catalogue uses. Three
protections are enforced by the database connection itself, not by inspecting
the SQL text:

- read-only: the file is opened read-only and an authorizer refuses everything
  that is not a read;
- blocked datasets: the same authorizer refuses any read of a blocked table,
  however the query names it;
- a time limit: a progress handler interrupts a statement that runs too long.

The authorizer also reports which tables a query really read, so the scorer
knows which datasets a session used without parsing SQL.

The database's own catalogue (sqlite_master here) may not be read either: the
team's tools are the only way to discover datasets, or a design would not matter.

PostgreSQL has its own class with the same interface, in database_postgres.py.
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

READS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


SYSTEM_REFUSAL = "the database's own catalogue may not be queried; use the catalogue tools to find datasets"


class QueryRefused(Exception):
    """A query the limits do not allow. The message is shown to the agent."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool                     # more rows existed than were fetched
    tables: list[str] = field(default_factory=list)   # tables the statement read, lower case


class SQLiteDatabase:
    dialect = "SQLite"

    def __init__(self, path: Path, blocked: set[str] | None = None, timeout_s: float = 30.0):
        self.path = Path(path)
        self.blocked = {b.lower() for b in (blocked or set())}
        self.timeout_s = timeout_s
        if not self.path.is_file():
            raise FileNotFoundError(f"database not found: {self.path}")

    def tables(self, sql: str) -> list[str]:
        """The tables a query would read, without running it: the statement is only compiled."""
        return self.query("EXPLAIN " + sql.strip().rstrip(";").strip(), 1).tables

    def query(self, sql: str, max_rows: int) -> QueryResult:
        sql = sql.strip().rstrip(";").strip()
        if not sql:
            raise QueryRefused("the query is empty")
        tables: list[str] = []
        refused: list[str] = []

        def authorize(action, arg1, arg2, dbname, source):
            if action not in READS:
                refused.append("only read queries are allowed")
                return sqlite3.SQLITE_DENY
            if action == sqlite3.SQLITE_READ and arg1:
                table = arg1.lower()
                if table in self.blocked:
                    refused.append(f"the dataset {arg1} may not be queried")
                    return sqlite3.SQLITE_DENY
                if table.startswith("sqlite_"):
                    refused.append(SYSTEM_REFUSAL)
                    return sqlite3.SQLITE_DENY
                if table not in tables:
                    tables.append(table)
            return sqlite3.SQLITE_OK

        deadline = time.monotonic() + self.timeout_s
        db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            db.execute("PRAGMA query_only = ON")
            db.set_authorizer(authorize)
            db.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 5000)
            try:
                cursor = db.execute(sql)       # sqlite3 refuses more than one statement
                columns = [d[0] for d in cursor.description or []]
                rows = cursor.fetchmany(max_rows + 1)
            except sqlite3.Error as err:
                if refused:
                    raise QueryRefused(refused[0]) from None
                if "interrupted" in str(err):
                    raise QueryRefused(f"the query ran longer than {self.timeout_s:g} seconds and was stopped") from None
                if "one statement" in str(err):
                    raise QueryRefused("send one statement at a time") from None
                raise QueryRefused(f"SQL error: {err}") from None
        finally:
            db.close()
        return QueryResult(columns, rows[:max_rows], len(rows) > max_rows, sorted(tables))  # planner order varies
