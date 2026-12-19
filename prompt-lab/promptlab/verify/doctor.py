"""Check a course's reports and keys against its real database before a class (spec sections 7 and 10).

A report set is only a fair test if each right report really is right, each
wrong one really is wrong, and the two cannot be told apart by counting. The
doctor finds what would otherwise be found by a team in the room.

Every query here goes through the same read-only guard a team's checks use.
"""

from __future__ import annotations

from ..discovery.database import QueryRefused
from ..discovery.doctor import Check, heldback_source
from .kit import SetupError, VerifyKit

TOLERANCE = 1e-6          # relative: a reported value this close to another counts as the same number


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANCE * max(1.0, abs(a), abs(b))


def _value(database, sql: str) -> float:
    result = database.query(sql, 2)
    if len(result.rows) != 1 or result.rows[0][0] is None:
        raise QueryRefused(f"it returned {len(result.rows)} row(s); one number was expected")
    return float(result.rows[0][0])


def run_checks(kit: VerifyKit) -> list[Check]:
    checks: list[Check] = []
    try:
        database = kit.database
    except SetupError as err:
        return [Check("the database can be reached", False, str(err))]

    for probe, sql in (("writes are refused", "CREATE TABLE doctor_probe (x INTEGER)"),
                       ("two statements in one call are refused", "SELECT 1; SELECT 2")):
        try:
            database.query(sql, 1)
            checks.append(Check(probe, False, "the statement was allowed: give the role read-only access"))
        except QueryRefused:
            checks.append(Check(probe, True))
    for problem in getattr(database, "role_problems", lambda: [])():
        checks.append(Check("the database role is read-only", False, problem))

    budget = kit.config.budget
    checks.append(Check("the budget lets a check query at all", budget.queries > 0 and budget.query_rows > 0,
                        "queries and query_rows must be above 0"))

    if "heldback" in kit.report_sets():
        checks.append(heldback_source("verify", "reports"))
    for set_name in kit.report_sets():
        try:
            reports = kit.reports(set_name)
        except (SetupError, ValueError) as err:
            checks.append(Check(f"{set_name}: the reports load", False, str(err)))
            continue
        try:
            key = kit.key(set_name)
        except ValueError as err:
            checks.append(Check(f"{set_name}: the key loads", False, str(err)))
            continue
        if key is None:
            checks.append(Check(f"{set_name}: the key is on this machine", False,
                                "run the doctor where the key is: on the instructor's machine"))
            continue
        report_ids = {r.id for r in reports}
        unmatched = sorted(report_ids ^ set(key))
        checks.append(Check(f"{set_name}: every report has a key entry and the reverse", not unmatched,
                            "no match for: " + ", ".join(unmatched)))
        right = sum(key[r.id].right for r in reports if r.id in key)
        wrong = sum(not key[r.id].right for r in reports if r.id in key)
        checks.append(Check(f"{set_name}: half the reports are right ({right} right, {wrong} wrong)", right == wrong,
                            "with an uneven set, flagging everything or nothing scores above half"))

        for report in reports:
            entry = key.get(report.id)
            if entry is None:
                continue
            unknown = [d for d in report.datasets if kit.catalog.get(d) is None]
            if unknown:
                checks.append(Check(f"{report.id}: its datasets are in the catalogue", False, ", ".join(unknown)))
            try:
                correct = _value(database, entry.verify_sql)
            except QueryRefused as err:
                checks.append(Check(f"{report.id}: the key's verification query runs", False, str(err)))
                continue
            checks.append(Check(f"{report.id}: the verification query still gives the key's correct value",
                                _same(correct, entry.correct_value),
                                f"it gives {correct:g}, the key says {entry.correct_value:g}: "
                                "the data or the query changed since the key was written"))
            try:
                recomputed = _value(database, report.sql)
            except QueryRefused as err:
                checks.append(Check(f"{report.id}: the report's own query runs", False,
                                    f"{err}. A team's checks start from this query, so it must run"))
                continue
            if entry.right:
                checks.append(Check(f"{report.id}: a right report's value is the correct value",
                                    _same(report.value, entry.correct_value) and _same(recomputed, report.value),
                                    f"reported {report.value:g}, its query gives {recomputed:g}, "
                                    f"correct is {entry.correct_value:g}"))
            else:
                checks.append(Check(f"{report.id}: a wrong report's value differs from the correct value",
                                    not _same(report.value, entry.correct_value),
                                    f"both are {report.value:g}: this report is not wrong"))
                if entry.fault != "number-mismatch":
                    checks.append(Check(f"{report.id}: the wrong value is what its query gives",
                                        _same(recomputed, report.value),
                                        f"reported {report.value:g}, its query gives {recomputed:g}. Unless the fault is "
                                        "number-mismatch, re-running the query should not expose it"))
                else:
                    checks.append(Check(f"{report.id}: the write-up's number differs from what its query gives",
                                        not _same(recomputed, report.value),
                                        f"both are {report.value:g}: there is no mismatch to find"))
    return checks
