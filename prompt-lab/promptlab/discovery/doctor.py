"""Check a course's setup against its real database before a class (spec section 8, step 6).

Every limit of section 9 is tried against the configured database, and every
question's own verification query is run, so a wrong role, a renamed table or
a changed answer is found by the instructor, not by a team in the room.

All probes are harmless even if a protection is missing: the write probes
match no rows.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import HELDBACK_ENV, heldback_dir, inside_repository
from .database import QueryRefused, SQLiteDatabase
from .kit import Kit

SLOW = {"SQLite": "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n",
        "PostgreSQL": "SELECT pg_sleep(5)"}
SYSTEM = {"SQLite": "SELECT name FROM sqlite_master", "PostgreSQL": "SELECT table_name FROM information_schema.tables"}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


def _refused(database, sql: str) -> tuple[bool, str]:
    try:
        database.query(sql, 1)
    except QueryRefused as err:
        return True, str(err)
    return False, "the query was allowed"


def _quick(database):
    """The same database with a short time limit, for the timeout probe."""
    if isinstance(database, SQLiteDatabase):
        return SQLiteDatabase(database.path, database.blocked, timeout_s=0.2)
    clone = type(database).__new__(type(database))
    clone.__dict__.update(database.__dict__)
    clone.timeout_s = 0.3
    return clone


def heldback_source(challenge: str, items: str) -> Check:
    """Say where the held-back set is read from: the committed one is a public demonstration set."""
    folder = heldback_dir(challenge)
    if folder is None:
        return Check(f"held-back {items}: the committed demonstration set (public; fine for practice, "
                     f"set {HELDBACK_ENV} for a scored session)", True)
    return Check(f"held-back {items}: read from {HELDBACK_ENV}, outside the repository", not inside_repository(folder),
                 f"{folder} is inside the repository, where a commit or a transfer would carry it: move it out")


def run_checks(kit: Kit) -> list[Check]:
    database, catalog = kit.database, kit.catalog
    checks: list[Check] = []
    open_datasets = [d for d in catalog.datasets if not d.blocked]

    missing = []
    for dataset in open_datasets:
        try:
            database.query(f'SELECT 1 FROM "{dataset.name}" LIMIT 1', 1)
        except QueryRefused as err:
            missing.append(f"{dataset.name} ({err})")
    checks.append(Check(f"all {len(open_datasets)} datasets in the catalogue can be queried", not missing,
                        "; ".join(missing[:5]) + (f"; and {len(missing) - 5} more" if len(missing) > 5 else "")
                        + ". For each: grant the role SELECT on it, set blocked: true on it in the catalogue, "
                          "or remove it from the catalogue if it no longer exists."))
    if not open_datasets:
        return checks
    probe = open_datasets[0].name

    for label, sql in (("deletes are refused", f'DELETE FROM "{probe}" WHERE 1 = 0'),
                       ("updates are refused", f'UPDATE "{probe}" SET "{open_datasets[0].columns[0].name}" = NULL WHERE 1 = 0'
                        if open_datasets[0].columns else f'DELETE FROM "{probe}" WHERE 1 = 0'),
                       ("two statements in one call are refused", "SELECT 1; SELECT 2"),
                       ("the database's own catalogue cannot be read", SYSTEM.get(database.dialect, "SELECT 1"))):
        ok, detail = _refused(database, sql)
        checks.append(Check(label, ok, "" if ok else detail))

    ok, detail = _refused(_quick(database), SLOW.get(database.dialect, "SELECT 1"))
    checks.append(Check("a slow query is stopped by the time limit", ok and "longer than" in detail, detail))

    cap = kit.hard_limits.max_query_rows
    big = next((d for d in open_datasets if (d.rows or 0) > cap), None)
    if big:
        result = database.query(f'SELECT * FROM "{big.name}"', cap)
        checks.append(Check(f"query results stop at {cap} rows", len(result.rows) == cap and result.truncated,
                            f"{len(result.rows)} rows came back from {big.name}"))

    for dataset in [d for d in catalog.datasets if d.blocked][:20]:
        ok, detail = _refused(database, f'SELECT 1 FROM "{dataset.name}" LIMIT 1')
        checks.append(Check(f"blocked dataset {dataset.name} is refused", ok, "" if ok else detail))

    for problem in getattr(database, "role_problems", lambda: [])():
        checks.append(Check("the database role is read-only", False, problem))

    if "heldback" in kit.question_sets():
        checks.append(heldback_source("discovery", "questions"))
    for set_name in kit.question_sets():
        try:
            questions = kit.questions(set_name)
        except ValueError as err:
            checks.append(Check(f"{set_name} questions are available", False, str(err)))
            continue
        for q in questions:
            for option in q.datasets:
                unknown = [d for d in option if catalog.get(d) is None]
                if unknown:
                    checks.append(Check(f"{q.id}: its datasets are in the catalogue", False, ", ".join(unknown)))
            if q.answer is None or not q.verify_sql:
                continue
            try:
                result = database.query(q.verify_sql, 1)
            except QueryRefused as err:
                checks.append(Check(f"{q.id}: the verification query runs", False, str(err)))
                continue
            value = result.rows[0][0] if result.rows else None
            right = value is not None and abs(float(value) - q.answer) <= q.tolerance
            checks.append(Check(f"{q.id}: the verification query still gives the recorded answer", right,
                                "" if right else "the data or the query has changed since the answer was recorded"))
            acceptable = [sorted(d.lower() for d in option) for option in q.datasets]
            checks.append(Check(f"{q.id}: the query reads an acceptable set of datasets", result.tables in acceptable,
                                "" if result.tables in acceptable else
                                f"it read {result.tables}; a view is reported as the tables under it"))
    return checks
