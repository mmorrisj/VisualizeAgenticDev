"""Record the demonstration behind the site's "Checking the answer" page (BUILD_SPEC section 6.10).

Ten checks, each run on the six practice reports of the synthetic pack: the
reference verifier's seven, the baseline's model review, and two blunt checks
that flag a whole kind of query. The page lets a student switch checks on and
off, so every check's outcome on every report is recorded on its own.

    python -m promptlab.verify.demo OUT.json

The held-back reports are never run. harness-site/tools/import_verify.py turns
the file into site content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from datetime import date
from pathlib import Path

from . import SYNTHETIC_DIR, VERIFY_DIR
from .kit import load_kit
from .runner import run_reports
from .score import score

# Two checks nobody should ship, recorded so the page can show what they cost: false alarms.
BLUNT = '''

def check_flags_every_join(report, tools):
    """Blunt: any query with a join is flagged, whether or not the join repeats rows."""
    if re.search(r"\\bjoin\\b", report.sql, re.I):
        return tools.finding("join-fan-out", "the query joins tables, and a join can repeat rows")


def check_flags_every_count(report, tools):
    """Blunt: any query that counts rows is flagged, whether or not the table repeats rows."""
    if re.search(r"count\\s*\\(", report.sql, re.I):
        return tools.finding("duplicate-rows", "the query counts rows, and a table can hold the same row twice")
'''

# Which checks make up the verifiers the page names. "reference" is filled in from the file itself.
GROUPS = {"check_model_review": "reads", "check_flags_every_join": "blunt", "check_flags_every_count": "blunt"}
VERIFIERS = {"reading": ["check_model_review"], "every-join": ["check_flags_every_join"],
             "every-count": ["check_flags_every_count"], "nothing": []}


def _source() -> str:
    """One checks file: the reference's seven, then the model review, then the blunt two."""
    return "\n".join([(VERIFY_DIR / "reference" / "checks.py").read_text(encoding="utf-8"),
                      (VERIFY_DIR / "baseline" / "checks.py").read_text(encoding="utf-8").split('"""', 2)[2], BLUNT])


def pack_sha256() -> str:
    """Identifies the committed practice reports and their key. The site's import refuses anything else."""
    digest = hashlib.sha256()
    for name in ("practice.yaml", "practice-key.yaml"):
        digest.update((SYNTHETIC_DIR / name).read_bytes())
    return digest.hexdigest()


def compose(results: list[dict], checks: list[str]) -> list[dict]:
    """The verdicts a verifier made of these checks gives: a report is flagged if any of them found something."""
    out = []
    for report in results:
        mine = [c for c in report["checks"] if c["check"] in checks]
        out.append({"id": report["id"], "verdict": "flag" if any(c["finding"] for c in mine) else "pass",
                    "kinds": sorted({c["finding"]["kind"] for c in mine if c["finding"]}),
                    "queries": sum(c["queries"] for c in mine),
                    "model_input_tokens": sum(c["model_input_tokens"] for c in mine)})
    return out


def record_demo(out: Path, model_id: str | None = None, created: str | None = None) -> Path:
    kit = load_kit()
    if kit.config.database.kind != "synthetic":
        raise SystemExit("the demonstration is recorded on the synthetic pack only")
    reports, key = kit.reports("practice"), kit.key("practice")
    with tempfile.TemporaryDirectory(prefix="promptlab-verify-demo-") as scratch:
        path = Path(scratch) / "checks.py"
        path.write_text(_source(), encoding="utf-8")
        ran = run_reports(kit, path, reports, model_id)
    results, names, docs = [], [], {}
    for report, result in zip(reports, ran):
        if result.errors or result.timed_out or result.crashed:
            raise SystemExit(f"{report.id}: a check failed while recording: {result.errors or result.crashed or 'out of time'}")
        checks = []
        for detail in result.detail:
            used = detail["used"]
            checks.append({"check": detail["check"],
                           "finding": ({"kind": detail["finding"]["kind"], "evidence": detail["finding"]["evidence"]}
                                       if detail["finding"] else None),
                           "queries": sum(u["tool"] in ("query", "tables") for u in used),
                           "model_input_tokens": sum(u.get("input_tokens", 0) for u in used if u["tool"] == "ask"),
                           "used": [{"tool": u["tool"], "sql": u.get("sql", ""), "ok": u.get("ok", True),
                                     "rows": u.get("rows")} for u in used]})
        names = [c["check"] for c in checks]
        results.append({"id": report.id, "checks": checks})
    from .runner import load_checks
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "checks.py"
        path.write_text(_source(), encoding="utf-8")
        docs = {name: (fn.__doc__ or "").strip().splitlines()[0] if fn.__doc__ else "" for name, fn in load_checks(path)}
    reference = [n for n in names if n not in GROUPS]
    verifiers = {**VERIFIERS, "reference": reference, "everything": names}
    model = kit.config.model if model_id is None else model_id
    data = {
        "kind": "verify-demo",
        "created": created or date.today().isoformat(),
        "reviewer": {"kind": "mock" if model.startswith("mock") else "model", "id": model},
        "pack": {"sha256": pack_sha256(), "synthetic": True, "report_set": "practice"},
        "budget": {"queries": kit.budget.queries, "model_calls": kit.budget.model_calls},
        "reports": [{**r.model_dump(), "right": key[r.id].right, "fault": key[r.id].fault,
                     "correct_value": key[r.id].correct_value, "note": key[r.id].note} for r in reports],
        "checks": [{"id": n, "group": GROUPS.get(n, "runs"), "doc": docs.get(n, "")} for n in names],
        "results": results,
        # The engine's own score for a few named verifiers, so the page's arithmetic can be checked against it.
        "verifiers": {name: {"checks": checks, **{k: v for k, v in score(compose(results, checks), key).items()
                                                  if k != "rows"}}
                      for name, checks in verifiers.items()},
    }
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path, help="where to write the results file")
    parser.add_argument("--model", default=None, help="the reviewing model (default: verify/config.yaml)")
    args = parser.parse_args(argv)
    print(f"wrote {record_demo(args.out, args.model)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
