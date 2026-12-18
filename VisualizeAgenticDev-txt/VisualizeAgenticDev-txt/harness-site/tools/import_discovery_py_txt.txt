#!/usr/bin/env python3
"""Build content/discovery-results.json from a recorded discovery demonstration (BUILD_SPEC section 6.9).

The site stays static and offline: it never runs the Dataset Discovery
Challenge. The Prompt Lab records eight tool designs on the three practice
questions into one results file; this script reduces that file to what the
"Finding the right data" page draws.

    cd prompt-lab && python -m promptlab.discovery.demo /some/scratch/demo.json
    python3 harness-site/tools/import_discovery.py --results /some/scratch/demo.json
    python3 harness-site/tools/check.py

It refuses a results file that was not recorded on the committed synthetic
catalogue, or that contains a held-back question: nothing from real data, and
no held-back question, may reach a published page.

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

SITE_ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOGUE = SITE_ROOT.parent / "prompt-lab" / "discovery" / "synthetic" / "catalog.yaml"
OUT = SITE_ROOT / "content" / "discovery-results.json"

EXCERPT_CHARS = 320
PRACTICE_PREFIX = "p"                     # practice questions are p1, p2, ...; held-back ones are h1, h2, ...
SPLIT_PARTS = ("fixed", "conversation", "tool_results")
# The engine's note when a tool result is longer than the size limit (promptlab/discovery/tools.py, _cap).
CUT_RE = re.compile(r"\[cut: (\d+) more characters were removed")
LISTED_RE = re.compile(r"(?m)^\[\d+\] \S")


def catalogue_sha256(path: pathlib.Path = CATALOGUE) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _plain(number):
    """114.0 becomes 114; anything else is left alone."""
    return int(number) if isinstance(number, float) and number.is_integer() else number


def _question(q: dict) -> dict:
    traps = q.get("traps") or []
    trap = {"dataset": traps[0]["dataset"], "value": _plain(traps[0].get("value")), "why": traps[0].get("why", "")} \
        if traps else None
    return {"id": q["id"], "kind": q["kind"], "text": q["text"], "answer": _plain(q.get("answer")),
            "datasets": q.get("datasets") or [], "trap": trap}


def _tool_results(messages: list) -> list[str]:
    """Every tool result's text, in the order the tools were called."""
    texts = []
    for message in messages:
        if isinstance(message.get("content"), list):
            texts += [str(block.get("content", "")) for block in message["content"]
                      if block.get("type") == "tool_result"]
    return texts


def _requests(per_request: list) -> tuple[list[dict], str]:
    """Each request's input as three parts that add up to its total.

    The backend reports a total; the split into parts is estimated from the
    request's text and comes out a little lower, because the structure around
    the messages has a size too. That remainder is conversation (the site's
    rule since the agent loop page). If a real model's reported total is ever
    below the estimate, the estimate is used for that session and labelled.
    """
    def rows(basis):
        out = []
        for r in per_request:
            fixed, results = r["split"]["fixed"], r["split"]["tool_results"]
            total = r["input"] if basis == "reported" else sum(r["split"][part] for part in SPLIT_PARTS)
            out.append({"fixed": fixed, "conversation": total - fixed - results, "tool_results": results,
                        "total": total, "output": r.get("output") or 0, "calls": list(r.get("tool_calls") or [])})
        return out

    reported = all(isinstance(r.get("input"), int) for r in per_request)
    if reported and all(row["conversation"] >= 0 for row in rows("reported")):
        return rows("reported"), "reported"
    return rows("estimated"), "estimated"


def _session(recorded: dict) -> dict:
    record, details = recorded["session"], recorded["check_details"]
    requests, basis = _requests(record["per_request"])
    results = _tool_results(record["messages"])
    calls = []
    for i, call in enumerate(record["call_log"]):
        text = results[i] if i < len(results) else ""
        cut = CUT_RE.search(text)
        calls.append({"tool": call["tool"], "input": call["input"], "result_chars": call["result_chars"],
                      "failed": bool(call["failed"]), "cut": bool(cut),
                      "removed_chars": int(cut.group(1)) if cut else None,
                      "results_listed": len(LISTED_RE.findall(text)) if call["tool"] == "search_catalog" else None,
                      "excerpt": text[:EXCERPT_CHARS]})
    if recorded["status"] == "hit_limit":
        outcome = "limit"
    elif details.get("correct"):
        outcome = "correct"
    elif details.get("trap"):
        outcome = "trap"
    else:
        outcome = "wrong"
    return {
        "design": recorded["design"], "question": recorded["question"],
        "outcome": outcome, "why": details.get("why", ""),
        "answer": None if outcome == "limit" else details.get("answer"),
        "declared": details.get("declared"), "queried": details.get("queried") or [],
        "final_message": record.get("final_message") or "",
        "limit_hit": record["limits"].get("hit"),
        "requests": len(requests),
        "input_tokens": sum(r["total"] for r in requests),
        "output_tokens": sum(r["output"] for r in requests),
        "tokens_basis": basis,
        "split": {part: sum(r[part] for r in requests) for part in SPLIT_PARTS},
        "largest_result_chars": max((c["result_chars"] for c in calls), default=0),
        "per_request": requests,
        "calls": calls,
    }


def convert(results: dict, catalogue_sha: str, source: str = "") -> dict:
    """The site's content for a recorded demonstration. Raises ValueError, with the reason, for a file it must not use."""
    if results.get("kind") != "discovery-demo":
        raise ValueError("this is not a discovery demonstration results file (kind is "
                         f"{results.get('kind')!r}); record one with: python -m promptlab.discovery.demo OUT.json")
    if (results.get("catalogue") or {}).get("sha256") != catalogue_sha:
        raise ValueError("these sessions were not recorded on the committed synthetic catalogue "
                         "(prompt-lab/discovery/synthetic/catalog.yaml). Only the synthetic catalogue may be published.")
    held_back = sorted({q["id"] for q in results["questions"] if not q["id"].startswith(PRACTICE_PREFIX)}
                       | {s["question"] for s in results["sessions"] if not s["question"].startswith(PRACTICE_PREFIX)})
    if held_back:
        raise ValueError(f"the file contains questions that are not practice questions: {', '.join(held_back)}. "
                         "Held-back questions are never published.")
    designs = [d["id"] for d in results["designs"]]
    questions = [q["id"] for q in results["questions"]]
    pairs = [(s["design"], s["question"]) for s in results["sessions"]]
    wanted = [(d, q) for d in designs for q in questions]
    if sorted(pairs) != sorted(wanted):
        missing = sorted(set(wanted) - set(pairs))
        extra = sorted(p for p in set(pairs) if pairs.count(p) > 1 or p not in wanted)
        raise ValueError(f"every design must have exactly one session per question (missing: {missing}; "
                         f"repeated or unknown: {extra})")
    recorded = {(s["design"], s["question"]): s for s in results["sessions"]}
    agent = results["agent"]
    return {
        "generated_by": "tools/import_discovery.py",
        "source": source,
        "created": results["created"],
        "agent": {"kind": agent["kind"], "display": agent["display"]},
        "catalogue": {"sha256": catalogue_sha, "datasets": results["catalogue"]["datasets"], "synthetic": True},
        "limits": results["limits"],
        "questions": [_question(q) for q in results["questions"]],
        "designs": results["designs"],
        "sessions": [_session(recorded[pair]) for pair in wanted],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=pathlib.Path, required=True,
                        help="a file written by: python -m promptlab.discovery.demo OUT.json")
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args(argv)
    try:
        data = convert(json.loads(args.results.read_text(encoding="utf-8")), catalogue_sha256(), args.results.name)
    except ValueError as err:
        print(f"import_discovery.py: {err}", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    counts = {}
    for session in data["sessions"]:
        counts[session["outcome"]] = counts.get(session["outcome"], 0) + 1
    shown = args.out.relative_to(SITE_ROOT) if args.out.is_relative_to(SITE_ROOT) else args.out
    print(f"wrote {shown} from {args.results.name}: {len(data['sessions'])} sessions "
          f"({', '.join(f'{n} {name}' for name, n in sorted(counts.items()))})"
          + (" (scripted agent)" if data["agent"]["kind"] == "mock" else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
