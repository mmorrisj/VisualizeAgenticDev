"""One agent session on one question with one team's design (spec sections 3, 5 and 6.1).

Every team gets the same loop (mini-harness), the same system prompt and the
same question text. Only the design differs: the settings of the four tools
and the notes merged into the catalogue.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..config import ModelConfig
from ..harness_adapter import Limits, run_agent
from ..store import Run, Store
from .catalog import Catalog
from .questions import Question
from .tools import HardLimits, Toolbox, ToolSettings

CANNOT = "cannot be answered"

SYSTEM = """You answer questions about an organization's data.

The data is a set of datasets, which are tables you can query with SQL ({dialect}). You do not know in advance
which dataset holds the answer. Use the tools to search the catalogue, inspect datasets, and run queries.

Names and descriptions can mislead: several datasets may look right, and only one is. Check before you trust one.
If no dataset can answer the question, say so instead of answering from data that is only similar.

End your final message with exactly these two lines:
DATASETS: <the names of the datasets your answer came from, separated by commas, or "none">
ANSWER: <the value alone, or "{cannot}">"""


@dataclass
class Design:
    """A team's folder: tools.yaml and notes.yaml (spec section 3.3)."""

    name: str
    settings: ToolSettings = field(default_factory=ToolSettings)
    notes: dict[str, str] = field(default_factory=dict)


def load_design(folder: Path) -> Design:
    folder = Path(folder)
    read = lambda name: yaml.safe_load((folder / name).read_text(encoding="utf-8")) if (folder / name).is_file() else None  # noqa: E731
    notes = read("notes.yaml") or {}
    if not isinstance(notes, dict):
        raise ValueError(f"{folder / 'notes.yaml'} must map dataset names to notes")
    return Design(name=folder.name, settings=ToolSettings.model_validate(read("tools.yaml") or {}),
                  notes={str(k): str(v) for k, v in notes.items()})


@dataclass
class Parsed:
    datasets: list[str] | None      # None: the line is missing
    answer: str | None


def parse_final(message: str) -> Parsed:
    """The DATASETS and ANSWER lines, wherever they sit in the final message; the last of each wins."""
    def last(label):
        found = re.findall(rf"(?im)^\s*\**{label}\**\s*:\s*(.*?)\s*$", message or "")
        return found[-1].strip().strip("*`").strip() if found else None

    raw = last("DATASETS")
    datasets = None
    if raw is not None:
        datasets = [] if raw.lower() in ("none", "") else [d.strip().strip("`\"'").lower() for d in raw.split(",") if d.strip()]
    return Parsed(datasets, last("ANSWER"))


def _number(text: str) -> float | None:
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text or "")
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    return float(match.group()) if match else None


def score_session(question: Question, final_message: str, queried: list[list[str]], stop: str) -> dict:
    """Spec section 6.1: the value, the datasets, and finishing. All three, or the session is wrong."""
    parsed = parse_final(final_message)
    used = sorted({t for tables in queried for t in tables})
    out = {"correct": False, "value_ok": False, "datasets_ok": False, "finished": stop == "finished",
           "answer": parsed.answer, "declared": parsed.datasets, "queried": used, "trap": None, "why": ""}
    if not out["finished"]:
        out["why"] = f"the session did not finish ({stop})"
        return out
    if parsed.answer is None or parsed.datasets is None:
        out["why"] = "the final message has no DATASETS and ANSWER lines"
        return out
    refused = CANNOT in parsed.answer.lower()
    if question.answer is None:
        out["value_ok"] = refused
        out["datasets_ok"] = refused and parsed.datasets == []
    else:
        value = None if refused else _number(parsed.answer)
        out["value_ok"] = value is not None and abs(value - question.answer) <= question.tolerance
        declared = set(parsed.datasets)
        acceptable = [{d.lower() for d in option} for option in question.datasets]
        # Named and really queried: a dataset the session never read cannot be where the answer came from.
        out["datasets_ok"] = declared in acceptable and declared <= set(used)
    for trap in question.traps:
        if trap.dataset.lower() in set(parsed.datasets) | set(used) and not out["datasets_ok"]:
            out["trap"] = {"dataset": trap.dataset, "why": trap.why}
            break
    out["correct"] = out["value_ok"] and out["datasets_ok"]
    if not out["correct"]:
        out["why"] = ("fell into a trap: " + out["trap"]["why"] if out["trap"] else
                      "said it cannot be answered, but it can" if refused and question.answer is not None else
                      "the right value from the wrong dataset" if out["value_ok"] else
                      "the wrong value" if out["datasets_ok"] else "the wrong dataset and the wrong value")
    return out


def run_discovery_session(question: Question, design: Design, model: ModelConfig, catalog: Catalog, database, *,
                          hard_limits: HardLimits = HardLimits(), limits: Limits = Limits(), repeat: int = 1,
                          profile: str = "discovery", store: Store | None = None, backend=None, on_request=None) -> Run:
    """Run the agent on one question and store it as a run (mode "discovery")."""
    toolbox = Toolbox(catalog.with_notes(design.notes), design.settings, database, hard_limits)
    system = SYSTEM.format(dialect=database.dialect, cannot=CANNOT)
    run = Run(profile=profile, mode="discovery", task=f"discovery:{question.id}", variant=design.name,
              model=model.id, gateway_id=model.gateway_id, repeat=repeat, effort=model.effort or "",
              prompt=question.text)
    with tempfile.TemporaryDirectory(prefix="promptlab-discovery-") as workdir:
        agent = run_agent(question.text, model, Path(workdir), backend=backend, limits=limits, system=system,
                          tools=toolbox.tools(), only_these_tools=True, on_request=on_request,
                          meta={"role": "discovery", "question": question.model_dump()})
    run.latency_s, run.tokens, run.requests, run.stop = agent.latency_s, agent.tokens(), agent.requests, agent.stop
    run.served_model, run.error, run.output = agent.served_model, agent.error, agent.final
    run.chars_sent, run.chars_received = agent.chars_sent, agent.chars_received
    run.session = {**agent.record(limits), "call_log": agent.call_log, "datasets_queried": toolbox.queried}
    if agent.stop == "error":
        run.status, run.label = "error", "error"
        return (store or Store()).add(run)
    result = score_session(question, agent.final, toolbox.queried, agent.stop)
    run.status = "hit_limit" if agent.stop == "hit limit" else "ok"
    run.score = 1.0 if result["correct"] else 0.0
    run.check_details = result
    run.label = "synthetic" if agent.usage.synthetic else "checked"
    return (store or Store()).add(run)
