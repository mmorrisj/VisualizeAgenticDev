"""Run a team's checks on reports (spec section 4), without trusting the checks.

A team's checks.py is ordinary Python. Each report's checks run in a separate
process, so that:

- a check that raises is recorded as an error and the next check still runs;
- a check that loops forever, or sleeps, is stopped when the report's wall
  time is up, and findings already returned stand;
- a check that exits or crashes the interpreter ends only that report's
  checks.

The process is a fresh interpreter for each report (`python -m
promptlab.verify.worker`), so a check cannot leave state behind for the next
report, nothing depends on how the caller was started, and it works the same
on every operating system. What a check prints is discarded.
"""

from __future__ import annotations

import importlib.util
import json
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .. import LAB_ROOT
from ..backends import BackendError
from ..config import load_models
from ..runner import run_parallel
from ..tokens import estimate_tokens
from .kit import SetupError, VerifyKit, load_kit
from .reports import Report
from .tools import CheckTools, Finding

STARTUP_SECONDS = 60.0     # allowed for the process to start and load, before the report's own clock runs
REVIEW_SYSTEM = "You review data analyses. Be direct. Say whether the analysis is right and why."


@dataclass
class ReportResult:
    report_id: str
    verdict: str = "pass"                         # "flag" if any check returned a finding
    findings: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)   # {"check", "error"}: a check that raised
    checks_run: list[str] = field(default_factory=list)
    detail: list[dict] = field(default_factory=list)   # per check: name, what it used, its finding or error
    usage: dict = field(default_factory=dict)
    timed_out: bool = False
    crashed: str = ""
    seconds: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def load_checks(path: Path) -> list[tuple[str, object]]:
    """Every function named check_* in the file, in the order written."""
    path = Path(path)
    if not path.is_file():
        raise SetupError(f"there is no checks.py at {path}")
    spec = importlib.util.spec_from_file_location(f"verify_checks_{abs(hash(str(path.resolve())))}", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except BaseException as err:  # noqa: BLE001 - team code, including SystemExit at import
        raise SetupError(f"{path.name} could not be loaded: {type(err).__name__}: {err}") from None
    checks = [(name, fn) for name, fn in vars(module).items() if name.startswith("check_") and callable(fn)]
    if not checks:
        raise SetupError(f"{path.name} defines no checks: write functions named check_something(report, tools)")
    return checks


def _as_finding(result, check: str) -> Finding | None:
    if result is None or result is False:
        return None
    if isinstance(result, Finding):
        return Finding(result.kind, result.evidence, check)
    return Finding("unspecified", str(result), check)       # a bare string or anything else truthy


def worker_main() -> None:
    """The child process: read one job as JSON on stdin, write one JSON event per line on stdout.

    Anything a check prints goes to stderr, so it cannot be mistaken for an event.
    """
    events = sys.stdout
    sys.stdout = sys.stderr

    def send(kind, payload=None):
        events.write(json.dumps([kind, payload], default=str) + "\n")
        events.flush()

    try:
        job = json.loads(sys.stdin.read())
        kit = load_kit(Path(job["config"]))
        report = Report.model_validate(job["report"])
        checks = load_checks(Path(job["checks"]))
        ask_model = None
        if kit.budget.model_calls > 0:
            model = load_models(Path(job["models"]) if job["models"] else None)[job["model"]]

            def ask_model(prompt: str):
                from ..llm import ask
                response = ask(model, REVIEW_SYSTEM, prompt, {"role": "verify_review"})
                reported = response.usage.total_input()
                return response.text, reported if reported is not None else estimate_tokens(prompt)

        tools = CheckTools(report, kit.database, kit.catalog, kit.budget, ask_model)
        send("ready")
        for name, fn in checks:
            used, outcome = len(tools.log), {"finding": None, "error": None}
            try:
                finding = _as_finding(fn(report, tools), name)
                if finding:
                    outcome["finding"] = asdict(finding)
                    send("finding", asdict(finding))
            except BackendError as err:
                outcome["error"] = f"the model call failed: {err}"
                send("error", {"check": name, "error": outcome["error"]})
            except BaseException as err:  # noqa: BLE001 - team code: SystemExit and KeyboardInterrupt included
                line = traceback.extract_tb(err.__traceback__)[-1].lineno if err.__traceback__ else "?"
                outcome["error"] = f"{type(err).__name__}: {err} (line {line})"
                send("error", {"check": name, "error": outcome["error"]})
            send("ran", {"check": name, "usage": tools.usage.to_dict(), "used": tools.log[used:], **outcome})
        send("end")
    except BaseException as err:  # noqa: BLE001
        send("fatal", f"{type(err).__name__}: {err}")


def run_report(kit: VerifyKit, checks_path: Path, report: Report, model_id: str | None = None,
               models_path: Path | None = None) -> ReportResult:
    result = ReportResult(report_id=report.id)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(LAB_ROOT), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
    process = subprocess.Popen([sys.executable, "-m", "promptlab.verify.worker"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env,
                               cwd=str(LAB_ROOT))
    started = time.monotonic()
    events: queue.Queue = queue.Queue()

    def pump():
        for line in process.stdout:
            events.put(line)
        events.put(None)                          # the process closed its output: it ended or died

    threading.Thread(target=pump, daemon=True).start()
    process.stdin.write(json.dumps({"config": str(kit.config_path), "checks": str(checks_path),
                                    "report": report.model_dump(), "model": model_id or kit.config.model,
                                    "models": str(models_path) if models_path else None}))
    process.stdin.close()
    deadline = started + STARTUP_SECONDS
    clock, ended = None, False
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result.timed_out = True
                break
            try:
                line = events.get(timeout=min(remaining, 0.25))
            except queue.Empty:
                continue
            if line is None:
                if not ended:
                    result.crashed = "the checks stopped unexpectedly (the process exited)"
                break
            try:
                kind, payload = json.loads(line)
            except ValueError:
                continue
            if kind == "ready":
                clock = time.monotonic()
                deadline = clock + kit.budget.wall_seconds
            elif kind == "finding":
                result.findings.append(payload)
            elif kind == "error":
                result.errors.append(payload)
            elif kind == "ran":
                result.checks_run.append(payload["check"])
                result.usage = payload["usage"]
                result.detail.append({"check": payload["check"], "used": payload["used"],
                                      "finding": payload["finding"], "error": payload["error"]})
            elif kind == "fatal":
                result.crashed = payload
                break
            elif kind == "end":
                ended = True
                break
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(5)
        process.stdout.close()
    result.seconds = round(time.monotonic() - (clock or started), 2)
    result.verdict = "flag" if result.findings else "pass"
    return result


def run_reports(kit: VerifyKit, checks_path: Path, reports: list[Report], model_id: str | None = None,
                models_path: Path | None = None, workers: int = 4, on_done=None) -> list[ReportResult]:
    """Every report, a few at a time. Results come back in the reports' order."""
    load_checks(checks_path)          # fail once, here, if the file does not load
    return run_parallel([(lambda r=r: run_report(kit, checks_path, r, model_id, models_path)) for r in reports],
                        workers=workers, on_done=on_done)
