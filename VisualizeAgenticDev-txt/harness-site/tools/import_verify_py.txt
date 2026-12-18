#!/usr/bin/env python3
"""Build content/verify-results.json from a recorded verification demonstration (BUILD_SPEC section 6.10).

The site stays static and offline: it never runs the Verification Challenge.
The Prompt Lab records ten checks on the six practice reports into one results
file; this script reduces that file to what the "Checking the answer" page
draws.

    cd prompt-lab && python -m promptlab.verify.demo /some/scratch/verify-demo.json
    python3 harness-site/tools/import_verify.py --results /some/scratch/verify-demo.json
    python3 harness-site/tools/check.py

It refuses a results file that was not recorded on the committed synthetic
practice reports, or that contains a held-back report: nothing from real data,
and no held-back report or key entry, may reach a published page.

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
SYNTHETIC = SITE_ROOT.parent / "prompt-lab" / "verify" / "synthetic"
OUT = SITE_ROOT / "content" / "verify-results.json"

SQL_CHARS = 600
ID_RE = re.compile(r"(?m)^- id: (\S+)\s*$")
GROUPS = ("runs", "reads", "blunt")
SCORE_KEYS = ("reports", "correct", "catches", "wrong_reports", "false_alarms", "right_reports", "named_fault",
              "queries_per_report", "model_tokens_per_report")


def pack_sha256(folder: pathlib.Path = SYNTHETIC) -> str:
    """The same hash promptlab/verify/demo.py records: the practice reports, then their key."""
    digest = hashlib.sha256()
    for name in ("practice.yaml", "practice-key.yaml"):
        digest.update((folder / name).read_bytes())
    return digest.hexdigest()


def report_ids(path: pathlib.Path) -> list[str]:
    """Report ids in one of the pack's files, read without a YAML library."""
    return ID_RE.findall(path.read_text(encoding="utf-8"))


def _plain(number):
    """114.0 becomes 114; anything else is left alone."""
    return int(number) if isinstance(number, float) and number.is_integer() else number


def _report(report: dict) -> dict:
    return {"id": report["id"], "question": report["question"], "datasets": report["datasets"], "sql": report["sql"],
            "value": _plain(report["value"]), "writeup": report["writeup"], "right": bool(report["right"]),
            "fault": report["fault"], "correct_value": _plain(report["correct_value"]), "note": report["note"]}


def _result(check: dict) -> dict:
    finding = check["finding"]
    return {"check": check["check"],
            "finding": {"kind": finding["kind"], "evidence": finding["evidence"]} if finding else None,
            "queries": check["queries"], "model_input_tokens": check["model_input_tokens"],
            "used": [{"tool": u["tool"], "sql": u["sql"][:SQL_CHARS], "cut": len(u["sql"]) > SQL_CHARS, "ok": bool(u["ok"])}
                     for u in check["used"] if u["tool"] != "ask"]}


def convert(results: dict, pack_sha: str, practice: list[str], held_back: list[str], source: str = "") -> dict:
    """The site's content for a recorded demonstration. Raises ValueError, with the reason, for a file it must not use."""
    if results.get("kind") != "verify-demo":
        raise ValueError(f"this is not a verification demonstration results file (kind is {results.get('kind')!r}); "
                         "record one with: python -m promptlab.verify.demo OUT.json")
    if (results.get("pack") or {}).get("sha256") != pack_sha:
        raise ValueError("these checks were not recorded on the committed synthetic practice reports "
                         "(prompt-lab/verify/synthetic/practice.yaml and its key). Only those may be published.")
    ids = [r["id"] for r in results["reports"]]
    seen = set(ids) | {r["id"] for r in results["results"]}
    secret = sorted(seen & set(held_back))
    if secret or sorted(seen) != sorted(practice):
        raise ValueError("the file must contain the six practice reports and no others"
                         + (f"; it contains held-back reports: {', '.join(secret)}. Held-back reports are never published."
                            if secret else f" (found: {', '.join(sorted(seen))})"))
    checks = [c["id"] for c in results["checks"]]
    unknown = sorted({c["group"] for c in results["checks"]} - set(GROUPS))
    if unknown or len(set(checks)) != len(checks):
        raise ValueError(f"unknown check groups or repeated checks: {unknown or checks}")
    by_report = {r["id"]: r for r in results["results"]}
    for report_id in ids:
        ran = [c["check"] for c in by_report[report_id]["checks"]]
        if ran != checks:
            raise ValueError(f"{report_id}: every check must have run exactly once, in order (ran: {ran})")
    for name, verifier in results["verifiers"].items():
        if set(verifier["checks"]) - set(checks):
            raise ValueError(f"verifier {name} names a check that was not recorded")
    reviewer = results["reviewer"]
    return {
        "generated_by": "tools/import_verify.py",
        "source": source,
        "created": results["created"],
        "reviewer": {"kind": reviewer["kind"]},
        "pack": {"sha256": pack_sha, "synthetic": True, "reports": len(ids)},
        "budget": results["budget"],
        "reports": [_report(r) for r in results["reports"]],
        "checks": [{"id": c["id"], "group": c["group"]} for c in results["checks"]],
        "results": [{"id": report_id, "checks": [_result(c) for c in by_report[report_id]["checks"]]} for report_id in ids],
        "verifiers": {name: {"checks": v["checks"], **{k: _plain(v[k]) for k in SCORE_KEYS}}
                      for name, v in results["verifiers"].items()},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=pathlib.Path, required=True,
                        help="a file written by: python -m promptlab.verify.demo OUT.json")
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args(argv)
    try:
        data = convert(json.loads(args.results.read_text(encoding="utf-8")), pack_sha256(),
                       report_ids(SYNTHETIC / "practice.yaml"), report_ids(SYNTHETIC / "heldback.yaml"), args.results.name)
    except ValueError as err:
        print(f"import_verify.py: {err}", file=sys.stderr)
        return 1
    args.out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    shown = args.out.relative_to(SITE_ROOT) if args.out.is_relative_to(SITE_ROOT) else args.out
    reference = data["verifiers"]["reference"]
    print(f"wrote {shown} from {args.results.name}: {len(data['checks'])} checks on {len(data['reports'])} reports "
          f"(reference: {reference['correct']} of {reference['reports']} correct)"
          + (" (scripted reviewer)" if data["reviewer"]["kind"] == "mock" else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
