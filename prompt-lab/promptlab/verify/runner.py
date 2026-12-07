"""Run a team's checks on reports (spec section 4), without trusting the checks.

A team's checks.py is ordinary Python. Each report's checks run in a separate
process, so that:

- a check that raises is recorded as an error and the next check still runs;
- a check that loops forever, or sleeps, is stopped when the report's wall
  time is up, and findings already returned stand;
- a check that exits or crashes the interpreter ends only that report's
  checks.

The process is started fresh for each report ("spawn"), so a check cannot
leave state behind for the next report, and it works the same on every
operating system.
"""

from __future__ import annotations

import importlib.util
import multiprocessing
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path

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


def _worker(conn, config_path: str, checks_path: str, report_data: dict, model_id: str, models_path: str | None):
    """Runs in the child process. Sends ("ready"), then one message per event, then ("end")."""
    try:
        kit = load_kit(Path(config_path))
        report = Report.model_validate(report_data)
        checks = load_checks(Path(checks_path))
        ask_model = None
        if kit.budget.model_calls > 0:
            model = load_models(Path(models_path) if models_path else None)[model_id]

            def ask_model(prompt: str):
                from ..llm import ask
                response = ask(model, REVIEW_SYSTEM, prompt, {"role": "verify_review"})
                reported = response.usage.total_input()
                return response.text, reported if reported is not None else estimate_tokens(prompt)

        tools = CheckTools(report, kit.database, kit.catalog, kit.budget, ask_model)
        conn.send(("ready", None))
        for name, fn in checks:
            try:
                finding = _as_finding(fn(report, tools), name)
                if finding:
                    conn.send(("finding", asdict(finding)))
            except BackendError as err:
                conn.send(("error", {"check": name, "error": f"the model call failed: {err}"}))
            except BaseException as err:  # noqa: BLE001 - team code: SystemExit and KeyboardInterrupt included
                line = traceback.extract_tb(err.__traceback__)[-1].lineno if err.__traceback__ else "?"
                conn.send(("error", {"check": name, "error": f"{type(err).__name__}: {err} (line {line})"}))
            conn.send(("ran", {"check": name, "usage": tools.usage.to_dict()}))
        conn.send(("end", None))
    except BaseException as err:  # noqa: BLE001
        conn.send(("fatal", f"{type(err).__name__}: {err}"))
    finally:
        conn.close()


def run_report(kit: VerifyKit, checks_path: Path, report: Report, model_id: str | None = None,
               models_path: Path | None = None) -> ReportResult:
    result = ReportResult(report_id=report.id)
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_worker, daemon=True, args=(
        sender, str(kit.config_path), str(checks_path), report.model_dump(), model_id or kit.config.model,
        str(models_path) if models_path else None))
    started = time.monotonic()
    process.start()
    sender.close()
    deadline = started + STARTUP_SECONDS
    clock = None
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                result.timed_out = True
                break
            if not receiver.poll(min(remaining, 0.25)):
                continue
            try:
                kind, payload = receiver.recv()
            except EOFError:
                result.crashed = "the checks stopped unexpectedly (the process exited)"
                break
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
            elif kind == "fatal":
                result.crashed = payload
                break
            elif kind == "end":
                break
    finally:
        if process.is_alive():
            process.terminate()
            process.join(2)
            if process.is_alive():
                process.kill()
        process.join(2)
        receiver.close()
    result.seconds = round(time.monotonic() - (clock or started), 2)
    result.verdict = "flag" if result.findings else "pass"
    return result


def run_reports(kit: VerifyKit, checks_path: Path, reports: list[Report], model_id: str | None = None,
                models_path: Path | None = None, workers: int = 4, on_done=None) -> list[ReportResult]:
    """Every report, a few at a time. Results come back in the reports' order."""
    load_checks(checks_path)          # fail once, here, if the file does not load
    return run_parallel([(lambda r=r: run_report(kit, checks_path, r, model_id, models_path)) for r in reports],
                        workers=workers, on_done=on_done)
