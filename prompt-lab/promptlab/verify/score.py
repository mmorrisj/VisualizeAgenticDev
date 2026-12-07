"""Scoring (spec section 5): correct verdicts first, cost as the tie-break.

Scoring needs the key. For held-back reports that means it happens where the
key is: on the instructor's side, from the verdicts a team submits.
"""

from __future__ import annotations

from .reports import KeyEntry
from .runner import ReportResult


def _norm(kind: str) -> str:
    return "-".join(str(kind).lower().replace("_", " ").replace("-", " ").split())


def verdicts(results: list[ReportResult]) -> list[dict]:
    """What a team submits: verdicts, finding kinds and costs. No evidence text, no query results."""
    return [{"id": r.report_id, "verdict": r.verdict, "kinds": sorted({_norm(f["kind"]) for f in r.findings}),
             "queries": r.usage.get("queries", 0), "model_input_tokens": r.usage.get("model_input_tokens", 0),
             "errors": len(r.errors), "timed_out": r.timed_out, "crashed": bool(r.crashed)} for r in results]


def score(submitted: list[dict], key: dict[str, KeyEntry]) -> dict:
    by_id = {v["id"]: v for v in submitted}
    rows, correct, catches, false_alarms, named = [], 0, 0, 0, 0
    for report_id, entry in key.items():
        v = by_id.get(report_id)
        verdict = v["verdict"] if v else "pass"            # a report with no verdict was not flagged
        flagged = verdict == "flag"
        ok = flagged != entry.right
        correct += ok
        catches += flagged and not entry.right
        false_alarms += flagged and entry.right
        # Submitted kinds are normalized here too: this side cannot rely on how the sender wrote them.
        named_it = (bool(v) and not entry.right and flagged
                    and _norm(entry.fault) in {_norm(k) for k in v.get("kinds", [])})
        named += named_it
        rows.append({"id": report_id, "right": entry.right, "fault": entry.fault, "verdict": verdict,
                     "correct": ok, "named_fault": named_it, "missing": v is None})
    wrong = sum(not e.right for e in key.values())
    scored = [v for v in submitted if v["id"] in key]
    n = max(1, len(key))
    return {
        "reports": len(key), "correct": correct, "catches": catches, "wrong_reports": wrong,
        "false_alarms": false_alarms, "right_reports": len(key) - wrong, "named_fault": named,
        "queries_per_report": round(sum(v.get("queries", 0) for v in scored) / n, 2),
        "model_tokens_per_report": round(sum(v.get("model_input_tokens", 0) for v in scored) / n, 1),
        "check_errors": sum(v.get("errors", 0) for v in scored),
        "timed_out": sum(bool(v.get("timed_out")) for v in scored),
        "crashed": sum(bool(v.get("crashed")) for v in scored),
        "rows": rows,
    }


def rank_key(result: dict) -> tuple:
    """Sort teams with this: more correct verdicts, then fewer queries, then fewer model tokens."""
    return (-result["correct"], result["queries_per_report"], result["model_tokens_per_report"])
