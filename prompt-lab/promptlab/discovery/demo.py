"""Record the demonstration behind the site's "Finding the right data" page (BUILD_SPEC section 6.9).

Eight tool designs, every combination of three settings, each run once on the
three practice questions, on the synthetic catalogue. The result is one JSON
file that harness-site/tools/import_discovery.py turns into site content.

    python -m promptlab.discovery.demo OUT.json

Nothing here is specific to the mock model: pass another model id to record
the same sessions with a real one. The held-back questions are never run.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import tempfile
from datetime import date
from pathlib import Path

from ..config import load_models
from ..store import Store
from . import DISCOVERY_DIR, SYNTHETIC_DIR, synthetic
from .database import SQLiteDatabase
from .kit import load_kit
from .session import Design, load_design, run_discovery_session
from .tools import ToolSettings

# What a student can change on the page, in the order the design ids spell them.
DESIGN_AXES = ("results", "shows_notes", "has_notes")
RESULTS = {"few": "reference", "everything": "baseline"}   # which committed design the tool settings start from


def _settings(base: ToolSettings, shows_notes: bool) -> ToolSettings:
    """The base settings with the catalogue note added to, or removed from, what search and describe show."""
    data = base.model_dump()
    for tool in ("search", "describe"):
        shown = [name for name in data[tool]["show"] if name != "note"]
        data[tool]["show"] = (["note"] if shows_notes else []) + shown
    return ToolSettings.model_validate(data)


def demo_designs() -> list[tuple[dict, Design]]:
    """Each design as the page describes it, with the design the engine runs."""
    bases = {results: load_design(DISCOVERY_DIR / folder) for results, folder in RESULTS.items()}
    notes = bases["few"].notes
    designs = []
    for results, shows_notes, has_notes in itertools.product(RESULTS, (True, False), (True, False)):
        design_id = "-".join((results, "shown" if shows_notes else "hidden", "notes" if has_notes else "none"))
        described = {"id": design_id, "results": results, "shows_notes": shows_notes, "has_notes": has_notes}
        designs.append((described, Design(name=design_id, settings=_settings(bases[results].settings, shows_notes),
                                          notes=dict(notes) if has_notes else {})))
    return designs


def record_demo(out: Path, model_id: str = "mock-new", created: str | None = None) -> Path:
    """Run every design on every practice question once and write the results file."""
    kit, model, built = load_kit(), load_models()[model_id], synthetic.build()
    designs = demo_designs()
    sessions = []
    with tempfile.TemporaryDirectory(prefix="promptlab-discovery-demo-") as scratch:
        database = SQLiteDatabase(built.write_database(Path(scratch) / "synthetic.db"),
                                  blocked=built.catalog.blocked(), timeout_s=kit.hard_limits.statement_timeout_s)
        store = Store(f"sqlite:///{Path(scratch) / 'runs.db'}")
        for described, design in designs:
            for question in built.practice:
                run = run_discovery_session(question, design, model, built.catalog, database,
                                            hard_limits=kit.hard_limits, limits=kit.limits,
                                            profile="discovery-demo", store=store)
                sessions.append({"design": described["id"], "question": question.id, "status": run.status,
                                 "stop": run.stop, "label": run.label, "requests": run.requests,
                                 "tokens": run.tokens, "latency_s": run.latency_s, "session": run.session,
                                 "check_details": run.check_details})
        store.engine.dispose()
    scripted = all(s["label"] == "synthetic" for s in sessions)
    data = {
        "kind": "discovery-demo",
        "created": created or date.today().isoformat(),
        "agent": {"kind": "mock" if scripted else "model", "id": model.id, "display": model.display},
        "catalogue": {"sha256": hashlib.sha256((SYNTHETIC_DIR / "catalog.yaml").read_bytes()).hexdigest(),
                      "datasets": len(built.catalog.datasets)},
        "limits": {"max_requests": kit.limits.max_requests, "max_input_tokens": kit.limits.max_input_tokens,
                   "max_result_chars": kit.hard_limits.max_result_chars,
                   "max_query_rows": kit.hard_limits.max_query_rows},
        "questions": [q.model_dump(exclude={"verify_sql", "mock"}) for q in built.practice],
        "designs": [described for described, _ in designs],
        "sessions": sessions,
    }
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path, help="where to write the results file")
    parser.add_argument("--model", default="mock-new", help="a model id from config/models.yaml")
    args = parser.parse_args(argv)
    path = record_demo(args.out, args.model)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
