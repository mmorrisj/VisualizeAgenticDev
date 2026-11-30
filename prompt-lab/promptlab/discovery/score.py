"""A team's score (spec section 6.2) and the session log reader (section 11.5).

Ranking: correct sessions first, then tokens per correct session. Everything
else is reported beside them, not ranked.
"""

from __future__ import annotations

import json
import statistics
from typing import Literal

from pydantic import BaseModel, Field

from ..store import Run
from .questions import Question


def _tokens(run: Run) -> int | None:
    tokens = run.tokens or {}
    if not all(isinstance(tokens.get(k), int) for k in ("input", "output")):
        return None
    return tokens["input"] + tokens["output"] + sum(v for k in ("cache_read", "cache_write")
                                                     if isinstance(v := tokens.get(k), int))


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(statistics.mean(values), 2) if values else None


def score_team(team: str, question_set: str, questions: list[Question], runs: list[Run]) -> dict:
    by_question = {q.id: q for q in questions}
    runs = [r for r in runs if r.task.removeprefix("discovery:") in by_question]
    scored = [r for r in runs if r.status != "error"]
    correct = [r for r in scored if (r.check_details or {}).get("correct")]
    tokens = [_tokens(r) for r in scored]
    tokens_total = sum(tokens) if scored and all(t is not None for t in tokens) else None
    chars_total = sum(r.chars_sent + r.chars_received for r in scored)
    per_question = []
    for q in questions:
        mine = sorted((r for r in runs if r.task == f"discovery:{q.id}"), key=lambda r: r.repeat)
        traps = sorted({r.check_details["trap"]["dataset"] for r in mine if (r.check_details or {}).get("trap")})
        per_question.append({
            "id": q.id, "kind": q.kind, "sessions": len(mine),
            "correct": sum(bool((r.check_details or {}).get("correct")) for r in mine),
            "outcomes": [("error: " + r.error) if r.status == "error" else
                         "correct" if r.check_details.get("correct") else r.check_details.get("why", "wrong")
                         for r in mine],
            "traps": traps,
        })
    fingerprints = sorted({(r.session or {}).get("design_fingerprint", "") for r in runs})
    expected = len(questions) * (max((r.repeat for r in runs), default=0))
    return {
        "format": 1, "kind": "discovery-score", "team": team, "question_set": question_set,
        "model": sorted({r.model for r in runs}), "synthetic": any(r.label == "synthetic" for r in runs),
        "sessions": len(runs), "sessions_expected": expected, "correct": len(correct),
        "tokens_total": tokens_total,
        "tokens_per_correct": round(tokens_total / len(correct)) if tokens_total and correct else None,
        "chars_per_correct": round(chars_total / len(correct)) if correct else None,
        "requests_per_session": _mean([r.requests for r in scored]),
        "failed_tool_calls": sum((r.session or {}).get("tool_calls_failed", 0) for r in scored),
        "hit_limit": sum(r.status == "hit_limit" for r in scored),
        "errors": len(runs) - len(scored),
        "design_fingerprints": fingerprints,
        "one_design": len(fingerprints) <= 1,
        "questions": per_question,
    }


class SubmittedQuestion(BaseModel):
    id: str = Field(max_length=32)
    kind: str = Field(max_length=32)
    sessions: int = Field(ge=0, le=100)
    correct: int = Field(ge=0, le=100)
    traps: list[str] = Field(default=[], max_length=10)


class SubmittedScore(BaseModel):
    """What the leaderboard accepts: counts and names only. Outcome texts and anything else are dropped,
    so nothing from a team's data or session can reach the shared page."""

    format: Literal[1]
    kind: Literal["discovery-score"]
    team: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    question_set: str = Field(max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    synthetic: bool = False
    sessions: int = Field(ge=0, le=1000)
    sessions_expected: int = Field(ge=0, le=1000)
    correct: int = Field(ge=0, le=1000)
    tokens_per_correct: int | None = Field(default=None, ge=0)
    requests_per_session: float | None = Field(default=None, ge=0)
    failed_tool_calls: int = Field(default=0, ge=0)
    hit_limit: int = Field(default=0, ge=0)
    errors: int = Field(default=0, ge=0)
    one_design: bool = True
    questions: list[SubmittedQuestion] = Field(default=[], max_length=50)


def leaderboard(scores: list[dict]) -> list[dict]:
    """Ranked rows, best first. Teams with the same score share a place."""
    ranked = sorted(scores, key=rank_key)
    rows, place = [], 0
    for i, score in enumerate(ranked):
        if i == 0 or rank_key(score) != rank_key(ranked[i - 1]):
            place = i + 1
        rows.append({**score, "place": place})
    return rows


def rank_key(score: dict) -> tuple:
    """Sort teams with this: more correct first, then fewer tokens per correct session."""
    cost = score["tokens_per_correct"]
    return (-score["correct"], cost if cost is not None else float("inf"))


def format_score(score: dict) -> str:
    lines = [f"{score['team']} on the {score['question_set']} questions"
             + ("  (synthetic: mock model)" if score["synthetic"] else ""),
             f"  correct sessions     {score['correct']} of {score['sessions']}",
             f"  tokens per correct   {score['tokens_per_correct'] if score['tokens_per_correct'] is not None else '-'}",
             f"  requests per session {score['requests_per_session']}",
             f"  failed tool calls    {score['failed_tool_calls']}",
             f"  hit a limit          {score['hit_limit']}"]
    if score["errors"]:
        lines.append(f"  errors               {score['errors']} (not scored; run again)")
    if score["sessions"] < score["sessions_expected"]:
        lines.append(f"  incomplete: {score['sessions']} of {score['sessions_expected']} sessions ran")
    if not score["one_design"]:
        lines.append("  WARNING: the design changed between sessions; this is not one design's score")
    lines.append("")
    for q in score["questions"]:
        lines.append(f"  {q['id']:6} {q['kind']:15} {q['correct']}/{q['sessions']}")
        for outcome in dict.fromkeys(o for o in q["outcomes"] if o != "correct"):
            lines.append(f"         - {outcome}")
    return "\n".join(lines)


def format_log(run: Run, show_results: bool = False) -> str:
    """One session, call by call: what the agent asked for, whether it failed, and how much came back."""
    session = run.session or {}
    details = run.check_details or {}
    lines = [f"{run.variant} · question {run.task.removeprefix('discovery:')} · run {run.repeat} · {run.model}",
             f"question: {run.prompt}", ""]
    results = {}
    if show_results:
        for msg in session.get("messages", []):
            if isinstance(msg.get("content"), list):
                for block in msg["content"]:
                    if block.get("type") == "tool_result":
                        results[len(results)] = block["content"]
    for i, call in enumerate(session.get("call_log", [])):
        argument = json.dumps(call["input"], ensure_ascii=False)
        lines.append(f"{i + 1:2}. {call['tool']} {argument[:200]}{'...' if len(argument) > 200 else ''}")
        lines.append(f"      {'FAILED' if call['failed'] else 'ok'}, {call['result_chars']} characters returned")
        if show_results and i in results:
            lines += ["      | " + line for line in results[i].splitlines()[:40]]
    per_request = session.get("per_request", [])
    lines += ["", f"requests: {run.requests}   input tokens: {(run.tokens or {}).get('input')}   "
                  f"output tokens: {(run.tokens or {}).get('output')}"]
    if per_request:
        lines.append("input per request: " + ", ".join(str(r.get("input")) for r in per_request))
    lines.append(f"ended: {run.stop}" + (f" ({session.get('limits', {}).get('hit')})" if run.stop == "hit limit" else ""))
    if run.status == "error":
        lines.append(f"error: {run.error}")
        return "\n".join(lines)
    lines += ["", "final message:", *("  " + line for line in (run.output or "(none)").splitlines()), "",
              f"datasets queried: {', '.join(details.get('queried') or []) or 'none'}",
              f"verdict: {'correct' if details.get('correct') else 'wrong: ' + details.get('why', '')}"]
    return "\n".join(lines)
