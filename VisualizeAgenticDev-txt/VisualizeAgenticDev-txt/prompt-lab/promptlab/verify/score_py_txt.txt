"""Scoring (spec section 5): correct verdicts first, cost as the tie-break.

Scoring needs the key. For held-back reports that means it happens where the
key is: on the instructor's side, from the verdicts a team submits.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


def format_run(results: list[ReportResult], key: dict[str, KeyEntry] | None) -> str:
    """One line per report, then the score if the key is on this machine."""
    lines = []
    for r in results:
        entry = key.get(r.report_id) if key else None
        truth = "" if entry is None else ("right " if entry.right else "WRONG ")
        mark = "" if entry is None else ("  ok  " if (r.verdict == "flag") != entry.right else "  MISS")
        kinds = ", ".join(sorted({f["kind"] for f in r.findings})) or "-"
        trouble = ((f"  [{len(r.errors)} check error(s)]" if r.errors else "") + ("  [ran out of time]" if r.timed_out else "")
                   + ("  [stopped]" if r.crashed else ""))
        lines.append(f"{r.report_id}  {truth}{r.verdict:5}{mark}  {kinds}{trouble}")
    if key is None:
        lines += ["", "No key on this machine: verdicts only. Submit them to be scored."]
        return "\n".join(lines)
    s = score(verdicts(results), key)
    lines += ["", f"correct verdicts  {s['correct']} of {s['reports']}",
              f"catches          {s['catches']} of {s['wrong_reports']} wrong reports"
              f" ({s['named_fault']} with the fault named)",
              f"false alarms     {s['false_alarms']} of {s['right_reports']} right reports",
              f"queries/report   {s['queries_per_report']}"]
    if s["check_errors"] or s["timed_out"] or s["crashed"]:
        lines.append(f"trouble          {s['check_errors']} check error(s), {s['timed_out']} out of time, {s['crashed']} stopped"
                     "  (see `verify explain`)")
    return "\n".join(lines)


def format_explain(saved: dict, report, entry: KeyEntry | None = None) -> str:
    """One report: what each check used and what it concluded."""
    result = next((r for r in saved["results"] if r["report_id"] == report.id), None)
    if result is None:
        return f"{report.id} is not in {saved['team']}'s saved run"
    lines = [f"{report.id}: {report.question}", f"  datasets: {', '.join(report.datasets)}", f"  sql: {report.sql}",
             f"  reported value: {report.value:g}", ""]
    for check in result["detail"]:
        lines.append(check["check"])
        for use in check["used"]:
            if use["tool"] == "ask":
                lines.append(f"    ask    {use['prompt_chars']} characters, {use['input_tokens']} input tokens")
            else:
                outcome = f"{use.get('rows', 0)} row(s)" if use["ok"] and use["tool"] == "query" else (
                    "ok" if use["ok"] else "REFUSED: " + use.get("error", ""))
                lines.append(f"    {use['tool']:6} {use['sql'][:160]}{'...' if len(use['sql']) > 160 else ''}")
                lines.append(f"           -> {outcome}")
        if check["error"]:
            lines.append(f"    ERROR  {check['error']}")
        elif check["finding"]:
            lines.append(f"    FINDING [{check['finding']['kind']}] {check['finding']['evidence']}")
        else:
            lines.append("    nothing found")
    not_run = "" if not result["timed_out"] else "  (ran out of time; later checks did not run)"
    lines += ["", f"verdict: {result['verdict']}{not_run}" + (f"  ({result['crashed']})" if result["crashed"] else "")]
    if entry is not None:
        lines.append("the key: " + ("this report is right" if entry.right else f"this report is wrong ({entry.fault})")
                     + (f". {entry.note}" if entry.note else ""))
    return "\n".join(lines)


def rank_key(result: dict) -> tuple:
    """Sort teams with this: more correct verdicts, then fewer queries, then fewer model tokens."""
    return (-result["correct"], result["queries_per_report"], result["model_tokens_per_report"])


# --- submitting verdicts and the leaderboard (phase V3) ---------------------------------------------

class SubmittedVerdict(BaseModel):
    model_config = ConfigDict(protected_namespaces=())    # model_input_tokens is about the model a check asked

    id: str = Field(max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    verdict: Literal["flag", "pass"]
    kinds: list[str] = Field(default=[], max_length=20)
    queries: int = Field(default=0, ge=0, le=100_000)
    model_input_tokens: int = Field(default=0, ge=0, le=100_000_000)
    errors: int = Field(default=0, ge=0, le=1000)
    timed_out: bool = False
    crashed: bool = False


class SubmittedVerdicts(BaseModel):
    """What the leaderboard accepts: verdicts, finding kinds and costs. Evidence text, queries and anything
    else a team's machine might add are dropped, so nothing from a team's data reaches the shared page."""

    format: Literal[1]
    kind: Literal["verify-verdicts"]
    team: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    report_set: str = Field(max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    fingerprint: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9]*$")
    synthetic: bool = False
    verdicts: list[SubmittedVerdict] = Field(max_length=200)

    @model_validator(mode="after")
    def one_verdict_per_report(self):
        ids = [v.id for v in self.verdicts]
        if len(set(ids)) != len(ids):
            raise ValueError("more than one verdict for the same report")
        return self


def submission(saved: dict, synthetic: bool) -> dict:
    """A saved run, cut down to what a team sends. Works from the file `verify run` wrote."""
    results = [ReportResult(**r) for r in saved["results"]]
    return {"format": 1, "kind": "verify-verdicts", "team": saved["team"], "report_set": saved["report_set"],
            "fingerprint": saved.get("fingerprint", ""), "synthetic": synthetic, "verdicts": verdicts(results)}


def board_rows(submissions: list[dict], key: dict[str, KeyEntry]) -> list[dict]:
    """The leaderboard for one report set, scored here from the key. `submissions` is every one received,
    oldest first: a team's newest counts, and how often it submitted and whether its checks changed are shown,
    because each score a team sees tells it a little about the key."""
    teams: dict[str, list[dict]] = {}
    for sub in submissions:
        teams.setdefault(sub["team"], []).append(sub)
    scored = []
    for team, subs in teams.items():
        newest = subs[-1]
        result = score(newest["verdicts"], key)
        scored.append({**result, "team": team, "synthetic": newest.get("synthetic", False),
                       "submissions": len(subs),
                       "checks_changed": len({s.get("fingerprint", "") for s in subs}) > 1,
                       "missing": sum(r["missing"] for r in result["rows"]),
                       "unknown": sum(v["id"] not in key for v in newest["verdicts"])})
    scored.sort(key=lambda row: (rank_key(row), row["team"]))
    place = 0
    for i, row in enumerate(scored):
        if i == 0 or rank_key(row) != rank_key(scored[i - 1]):
            place = i + 1
        row["place"] = place
    return scored


def format_scored(row: dict) -> str:
    """What a team is told when it submits: its counts, never which reports it got wrong."""
    lines = [f"correct verdicts  {row['correct']} of {row['reports']}",
             f"catches          {row['catches']} of {row['wrong_reports']} wrong reports ({row['named_fault']} with the fault named)",
             f"false alarms     {row['false_alarms']} of {row['right_reports']} right reports"]
    if row.get("missing"):
        lines.append(f"no verdict for   {row['missing']} report(s): counted as passed")
    return "\n".join(lines)
