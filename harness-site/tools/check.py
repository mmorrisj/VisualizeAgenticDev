#!/usr/bin/env python3
"""Offline quality checks for the site (spec section 8).

Standard library only. Exits non-zero if any check fails.

    python3 tools/check.py

Checks:
  1. Every content/*.json parses and has its required keys.
  2. Every relative link and asset reference in HTML points to a file.
  3. No absolute http(s) URLs in HTML, CSS, JS, or JSON, except the XML
     namespace URIs needed to build SVG from JavaScript.
  4. No emoji or pictographic characters, and no use of the word
     "beginner", in any site file.
  5. Every <img> has alt; every inline <svg> is labelled or decorative;
     every <button> has a text label.
  6. Every relative JS import points to a file.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

SITE_ROOT = pathlib.Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {".html", ".css", ".js", ".json", ".md"}
SKIP_DIRS = {"tools", ".git", "node_modules"}

# Identifiers, not network addresses: needed for document.createElementNS.
ALLOWED_URLS = {
    "http://www.w3.org/2000/svg",
    "http://www.w3.org/1999/xlink",
    "http://www.w3.org/1999/xhtml",
}
URL_RE = re.compile(r"https?://[^\s\"'`)<>]+")

# unicodedata has no emoji property, so list the ranges explicitly.
PICTOGRAPHIC_RANGES = [
    (0x2190, 0x21FF),    # arrows
    (0x2300, 0x23FF),    # miscellaneous technical (watch, hourglass, ...)
    (0x2460, 0x24FF),    # enclosed alphanumerics
    (0x25A0, 0x25FF),    # geometric shapes
    (0x2600, 0x27BF),    # miscellaneous symbols, dingbats
    (0x2900, 0x297F),    # supplemental arrows-B
    (0x2B00, 0x2BFF),    # miscellaneous symbols and arrows
    (0x3030, 0x3030),    # wavy dash
    (0x303D, 0x303D),    # part alternation mark
    (0x3297, 0x3299),    # circled ideographs
    (0xFE0F, 0xFE0F),    # variation selector 16 (emoji presentation)
    (0x200D, 0x200D),    # zero-width joiner (emoji sequences)
    (0x1F000, 0x1FAFF),  # mahjong through symbols and pictographs extended-A
    (0xE0020, 0xE007F),  # tag characters (flag sequences)
]
BANNED_WORD_RE = re.compile(r"beginner", re.IGNORECASE)

# Required keys per content file. Extend as phases add content.
SECTION_KEYS = {"id": str, "concept": str, "module_link": str, "steps": list}
LOOP_KEYS = {**SECTION_KEYS, "tokens_per_block": int, "fixed": list, "session": list, "predict": dict, "scenario": dict, "takeaways": dict}
ANATOMY_KEYS = {"takeaways": dict, "id": str, "concept": str, "module_link": str, "walk": dict,
                "components": list, "model": dict, "model_only": str, "intro": str, "bubble": dict}
# Must match COMPONENTS in assets/js/scene.js, which draws them.
HARNESS_COMPONENTS = {"instructions", "tools", "context", "permissions", "memory", "interface"}
COMPONENT_KEYS = {"id": str, "label": str, "example": str, "what": str, "why": str, "module_title": str, "module_link": str}
CONTENT_SCHEMAS = {
    "site.json": {"title": str, "description": str, "written_course_link": str, "sections": list},
    "anatomy.json": ANATOMY_KEYS,
    "loop.json": LOOP_KEYS,
    "context.json": {**SECTION_KEYS, "source_note": str, "scenario": dict, "replay": dict, "lab_a": dict,
                     "findings": dict, "takeaways": dict},
    "tokens.json": {**SECTION_KEYS, "source_note": str, "scenario": dict, "compare": dict, "caching": dict, "takeaways": dict},
    "extensions.json": {**SECTION_KEYS, "mechanisms": list, "attributes": list, "flow": dict, "scenarios": list,
                        "rules_of_thumb": list, "takeaways": dict, "source_note": str},
    "quizzes.json": {"review": dict, "questions": list},
    "subagents.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "scenario": dict,
                       "stage": dict, "events": list, "cost": dict, "when": dict, "brief": dict,
                       "caveats": dict, "practice": dict, "takeaways": dict},
    "guardrails.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "scenario": dict,
                        "stage": dict, "events": list, "layers": dict, "handling": dict, "filtering": dict,
                        "caveats": dict, "practice": dict, "takeaways": dict},
    "storage.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "scenario": dict,
                     "zones": list, "stores": list, "context": dict, "counter": str, "events": list,
                     "routes": dict, "table": dict, "ask": dict, "spill": dict, "takeaways": dict},
    "flows.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "flows": list, "ui": dict,
                   "takeaways": dict},
    "inside-extensions.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "task": str, "scenario": dict,
                               "lenses": list, "measured": dict, "session": dict, "ledger": dict, "takeaways": dict},
    "prompt-lab.json": {"id": str, "concept": str, "module_link": str, "source_note": str, "scope": str,
                        "scenario": dict, "stage": dict,
                        "synthetic": str, "variants": dict, "charts": dict, "predictions_text": dict,
                        "outcomes": dict, "harness_codes": dict, "generations": list, "takeaways": dict},
    # Written by tools/import_prompt_lab.py from a Prompt Lab results file.
    "prompt-lab-results.json": {"source": str, "created": str, "synthetic": bool, "tasks": list, "models": list,
                                "one_shot": dict, "harness": dict, "per_correct": list, "judge": dict,
                                "predictions": list},
    # Written by tools/import_discovery.py from a recorded discovery demonstration (spec section 6.9).
    "discovery-results.json": {"generated_by": str, "source": str, "created": str, "agent": dict, "catalogue": dict,
                               "limits": dict, "questions": list, "designs": list, "sessions": list},
}
# The page's text for those sessions. Figures are placeholders, filled from the results.
CONTENT_SCHEMAS["discovery.json"] = {
    "id": str, "concept": str, "module_link": str, "source_note": str, "tokens_per_block": int, "block_scale": str,
    "banner": str, "scope_note": str, "legend": dict, "scene": dict, "outcomes": dict, "received": dict,
    "narrative": dict, "steps": list, "predict": dict, "sandbox": dict, "takeaways": dict,
    "scenario": dict, "outcome_short": dict}
# Every kind of change a student can make in the sandbox (compareKey in assets/js/discovery-model.js).
DISCOVERY_COMPARE = {"now-correct", "now-trap", "now-wrong", "now-limit", "unchanged-notes-hidden", "unchanged-no-notes",
                     "unchanged-limit", "unchanged-nothing-to-fix", "unchanged"}
# Placeholders the page can fill (narrativeVars and the local ones in assets/js/discovery-model.js).
DISCOVERY_SESSION_VARS = {"requests", "input", "results", "result_share", "largest", "resends", "answer", "dataset",
                          "why", "search_chars", "removed", "listed", "first"}
DISCOVERY_VARS = {"question", "expected", "right_dataset", "trap_dataset", "trap_why", "datasets", "limit",
                  "result_limit", "tokens_per_block", "answer", "max_requests", "requests", "input", "chars",
                  "removed", "listed", "queried", "why", "results_tokens", "largest_chars", "n", "total"}
PLACEHOLDER_RE = re.compile(r"\{([a-z_.]+)\}")

# "Checking the answer" (spec section 6.10): written by tools/import_verify.py, and the page's text for it.
CONTENT_SCHEMAS["verify-results.json"] = {
    "generated_by": str, "source": str, "created": str, "reviewer": dict, "pack": dict, "budget": dict,
    "reports": list, "checks": list, "results": list, "verifiers": dict}
CONTENT_SCHEMAS["verify.json"] = {
    "id": str, "concept": str, "module_link": str, "source_note": str, "banner": str, "scope_note": str,
    "faults": dict, "truth": dict, "report": dict, "checks": dict, "groups": dict, "verdict": dict, "results": dict,
    "bars": dict, "summary": dict, "steps": list, "predict": dict, "sandbox": dict,
    "scenario": dict, "stage": dict, "takeaways": dict}
VERIFY_SYNTHETIC = SITE_ROOT.parent / "prompt-lab" / "verify" / "synthetic"
VERIFY_PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_.-]+)\}")
VERIFY_GROUPS = {"runs", "reads", "blunt"}
VERIFY_SCORE = ("correct", "catches", "false_alarms", "queries_per_report", "model_tokens_per_report")
# Every kind of change the sandbox can describe (compareKeys in assets/js/verify-model.js).
VERIFY_COMPARE = {"caught", "alarmed", "lost", "cleared", "nothing-dearer", "nothing-cheaper", "nothing"}
# Placeholders the page can fill (textVars and the local ones in assets/js/verify-model.js and verify.js).
VERIFY_VARS = {"reports", "wrong", "right", "checks", "budget_queries", "id", "question", "value", "correct_value",
               "datasets", "note", "evidence", "fault", "correct", "ids", "n", "total", "queries", "tokens"}
DISCOVERY_CATALOGUE = SITE_ROOT.parent / "prompt-lab" / "discovery" / "synthetic" / "catalog.yaml"
DISCOVERY_OUTCOMES = {"correct", "trap", "limit", "wrong"}
DISCOVERY_PARTS = ("fixed", "conversation", "tool_results")
DISCOVERY_SESSION_KEYS = {"design": str, "question": str, "outcome": str, "why": str, "queried": list,
                          "final_message": str, "requests": int, "input_tokens": int, "output_tokens": int,
                          "tokens_basis": str, "split": dict, "largest_result_chars": int, "per_request": list,
                          "calls": list}
PROMPT_LAB_CHARTS = ["sensitivity", "grid", "harness", "harness_tokens", "per_correct", "judge", "predictions"]
SITE_SECTION_KEYS = {"id": str, "page": str, "title": str, "summary": str}
STEP_KEYS = {"text": str, "state": dict}
LOOP_ITEM_KEYS = {"id": str, "role": str, "label": str, "tokens": int}
LOOP_STAGES = {"ask", "decide", "run", "return", "answer"}
CONTENT_ROLES = {"system", "tools", "instructions", "user", "model", "result", "summary"}
QUESTION_KEYS = {"id": str, "section": str, "prompt": str, "choices": list, "answer": int, "explanation": str}

IMPORT_RE = re.compile(r"""(?:import|export)\s[^'"`;]*?from\s*["']([^"']+)["']|import\s*\(\s*["']([^"']+)["']\s*\)""")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: pathlib.Path | str, message: str) -> None:
        self.errors.append(f"{rel(where)}: {message}")

    def warn(self, where: pathlib.Path | str, message: str) -> None:
        self.warnings.append(f"{rel(where)}: {message}")


def rel(path: pathlib.Path | str) -> str:
    if isinstance(path, pathlib.Path):
        try:
            return str(path.relative_to(SITE_ROOT))
        except ValueError:
            return str(path)
    return path


def site_files(suffixes: set[str]) -> list[pathlib.Path]:
    files = []
    for path in sorted(SITE_ROOT.rglob("*")):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(SITE_ROOT).parts):
            continue
        files.append(path)
    return files


def is_relative_reference(ref: str) -> bool:
    """True for paths we should resolve on disk (not anchors, data:, mailto:, ...)."""
    if not ref or ref.startswith(("#", "data:", "mailto:", "javascript:")):
        return False
    parts = urlsplit(ref)
    return not parts.scheme and not parts.netloc


def resolve(base: pathlib.Path, ref: str) -> pathlib.Path:
    path = urlsplit(ref).path
    return (base.parent / path).resolve()


# 1. Content ---------------------------------------------------------------


def check_keys(report: Report, path: pathlib.Path, obj: object, schema: dict, where: str) -> None:
    if not isinstance(obj, dict):
        report.error(path, f"{where} must be an object")
        return
    for key, kind in schema.items():
        if key not in obj:
            report.error(path, f"{where} is missing required key '{key}'")
        elif not isinstance(obj[key], kind) or (kind is int and isinstance(obj[key], bool)):
            report.error(path, f"{where}.{key} must be {kind.__name__}")


def check_takeaways(report: Report, path: pathlib.Path, data: dict, where: str = "") -> None:
    """A page's stated findings and closing takeaways must hold real sentences."""
    prefix = f"{where}." if where else ""
    if "takeaways" in data:
        takeaways = data["takeaways"]
        check_keys(report, path, takeaways, {"title": str, "points": list}, f"{prefix}takeaways")
        points = takeaways.get("points", []) if isinstance(takeaways, dict) else []
        if not points or not all(isinstance(p, str) and p.strip() for p in points):
            report.error(path, f"{prefix}takeaways.points must hold at least one sentence")
    findings = data.get("findings", {})
    if not isinstance(findings, dict) or not all(isinstance(v, str) and v.strip() for v in findings.values()):
        report.error(path, f"{prefix}findings must map each name to a sentence")


SUBAGENT_VARS = {"peak_with", "peak_without", "total_with", "total_without", "small_with", "small_without"}


def check_subagents(report: Report, path: pathlib.Path, data: dict) -> None:
    """Subagents: the stage draws exactly two jobs, every event is a kind it knows, and
    every number in the text is one the page works out."""
    check_keys(report, path, data.get("scenario"), {"heading": str, "text": str, "facts": list}, "scenario")
    stage = data.get("stage") if isinstance(data.get("stage"), dict) else {}
    check_keys(report, path, stage, {"limit": int, "main": dict, "jobs": list, "small_job": dict,
                                     "labels": dict, "legend": list}, "stage")
    check_keys(report, path, stage.get("main"), {"label": str, "fixed": list, "request": dict, "followup": dict}, "stage.main")
    check_keys(report, path, stage.get("small_job"), {"label": str, "brief": int, "fixed": int, "tokens": int,
                                                      "results": int, "summary": int}, "stage.small_job")
    check_keys(report, path, stage.get("labels"), {key: str for key in (
        "total", "tokens", "window", "waiting", "discarded", "brief", "summary", "without", "limit")}, "stage.labels")
    jobs = [job for job in stage.get("jobs", []) if isinstance(job, dict)]
    if len(jobs) != 2:
        report.error(path, "stage.jobs: the stage draws exactly two subagents, one on each side")
    held = 0
    for i, job in enumerate(jobs):
        check_keys(report, path, job, {"id": str, "label": str, "fixed": list, "brief": int, "reads": dict, "summary": int}, f"stage.jobs[{i}]")
        reads = job.get("reads") if isinstance(job.get("reads"), dict) else {}
        check_keys(report, path, reads, {"label": str, "tokens": int, "results": int}, f"stage.jobs[{i}].reads")
        if not (isinstance(reads.get("results"), int) and reads["results"] >= 1 and isinstance(reads.get("tokens"), int) and reads["tokens"] > 0):
            report.error(path, f"stage.jobs[{i}].reads needs a positive size and at least one result")
            continue
        own = sum(b.get("tokens", 0) for b in job.get("fixed", []) if isinstance(b, dict)) + job.get("brief", 0) + reads["tokens"]
        held += reads["tokens"]
        if isinstance(stage.get("limit"), int) and own > stage["limit"]:
            report.error(path, f"stage.jobs[{i}] fills its window past the limit, so it would not fit the drawing")
    main = stage.get("main") if isinstance(stage.get("main"), dict) else {}
    base = sum(b.get("tokens", 0) for b in main.get("fixed", []) if isinstance(b, dict)) + (main.get("request") or {}).get("tokens", 0)
    if isinstance(stage.get("limit"), int) and base + held > stage["limit"]:
        report.error(path, "stage: one window holding all the reading passes the limit; the comparison line would leave the drawing")
    job_ids = {job.get("id") for job in jobs}
    events = data.get("events", [])
    kinds = [event.get("kind") for event in events if isinstance(event, dict)]
    for needed in ("ask", "brief", "start", "return", "answer"):
        if kinds.count(needed) != 1:
            report.error(path, f"events: exactly one '{needed}' event is needed")
    for i, event in enumerate(events):
        check_keys(report, path, event, {"kind": str, "caption": str}, f"events[{i}]")
        if not isinstance(event, dict):
            continue
        if event.get("kind") not in {"ask", "brief", "start", "read", "return", "answer", "followup"}:
            report.error(path, f"events[{i}].kind '{event.get('kind')}' is not one the stage draws")
        if event.get("kind") == "read" and event.get("job") not in job_ids:
            report.error(path, f"events[{i}] reads for unknown job '{event.get('job')}'")
        for name in re.findall(r"\{(\w+)\}", event.get("caption", "")):
            if name not in SUBAGENT_VARS:
                report.error(path, f"events[{i}].caption uses unknown placeholder {{{name}}}")
    cost = data.get("cost")
    check_keys(report, path, cost, {"title": str, "intro": str, "columns": list, "rows": dict, "finding": str, "note": str}, "cost")
    if isinstance(cost, dict):
        if len(cost.get("columns", [])) != 3:
            report.error(path, "cost.columns must name the three columns the page fills")
        check_keys(report, path, cost.get("rows"), {"peak": str, "total": str, "small": str}, "cost.rows")
        for name in re.findall(r"\{(\w+)\}", str(cost.get("finding", ""))):
            if name not in SUBAGENT_VARS:
                report.error(path, f"cost.finding uses unknown placeholder {{{name}}}")
    when = data.get("when")
    check_keys(report, path, when, {"title": str, "use_title": str, "use": list, "avoid_title": str, "avoid": list}, "when")
    caveats = data.get("caveats")
    check_keys(report, path, caveats, {"title": str, "intro": str, "items": list}, "caveats")
    groups = [("when.use", (when or {}).get("use", [])), ("when.avoid", (when or {}).get("avoid", [])),
              ("caveats.items", (caveats or {}).get("items", []))]
    for where, items in groups:
        for i, item in enumerate(items):
            check_keys(report, path, item, {"title": str, "text": str}, f"{where}[{i}]")
    check_keys(report, path, data.get("brief"), {key: str for key in (
        "title", "intro", "weak_label", "weak", "weak_note", "strong_label", "strong", "strong_note", "checklist_title")}
        | {"checklist": list}, "brief")
    practice = data.get("practice")
    check_keys(report, path, practice, {"title": str, "intro": str, "choices": dict, "right": str, "wrong": str,
                                        "score": str, "items": list}, "practice")
    if isinstance(practice, dict):
        choices = set((practice.get("choices") or {}).keys())
        for i, item in enumerate(practice.get("items", [])):
            check_keys(report, path, item, {"id": str, "text": str, "answer": str, "explanation": str}, f"practice.items[{i}]")
            if isinstance(item, dict) and item.get("answer") not in choices:
                report.error(path, f"practice.items[{i}].answer is not one of the choices")


def check_guardrails(report: Report, path: pathlib.Path, data: dict) -> None:
    """Guardrails: the stage draws three layers and two folders, every event is a kind it
    knows, and what each event says happened agrees with the layers that were on."""
    check_keys(report, path, data.get("scenario"), {"heading": str, "text": str, "facts": list}, "scenario")
    stage = data.get("stage") if isinstance(data.get("stage"), dict) else {}
    check_keys(report, path, stage, {"model": dict, "gates": list, "tiles": list, "labels": dict, "legend": list}, "stage")
    check_keys(report, path, stage.get("model"), {key: str for key in (
        "label", "sub", "instruction", "instruction_short", "instruction_note")}, "stage.model")
    check_keys(report, path, stage.get("labels"), {key: str for key in (
        "total", "of", "on", "off", "passed", "refused", "redacted", "files")}, "stage.labels")
    gates = [g for g in stage.get("gates", []) if isinstance(g, dict)]
    for i, gate in enumerate(gates):
        check_keys(report, path, gate, {"id": str, "label": str, "short": str, "by": str}, f"stage.gates[{i}]")
    if [g.get("id") for g in gates] != ["filter", "rules", "sandbox"]:
        report.error(path, "stage.gates must be filter, rules, sandbox, in the order a call meets them")
    tiles = {t.get("id"): t for t in stage.get("tiles", []) if isinstance(t, dict)}
    if set(tiles) != {"project", "shared"}:
        report.error(path, "stage.tiles must be the two folders the stage draws: project and shared")
    for i, entry in enumerate(stage.get("legend", [])):
        check_keys(report, path, entry, {"kind": str, "label": str}, f"stage.legend[{i}]")
        if isinstance(entry, dict) and entry.get("kind") not in {"call", "refused", "result", "redacted"}:
            report.error(path, f"stage.legend[{i}].kind is not a packet the stage draws")
    events = data.get("events", [])
    for i, event in enumerate(events):
        where = f"events[{i}]"
        check_keys(report, path, event, {"kind": str, "caption": str, "gates": dict, "world": dict, "card": dict, "verdict": str}, where)
        if not isinstance(event, dict):
            continue
        check_keys(report, path, event.get("card"), {"label": str, "text": str}, f"{where}.card")
        kind = event.get("kind")
        if kind not in {"ask", "call", "result", "end"}:
            report.error(path, f"{where}.kind '{kind}' is not one the stage draws")
        on = event.get("gates") if isinstance(event.get("gates"), dict) else {}
        if set(on) != {"rules", "sandbox"} or not all(isinstance(v, bool) for v in on.values()):
            report.error(path, f"{where}.gates must say whether rules and sandbox are on")
        world = event.get("world") if isinstance(event.get("world"), dict) else {}
        for tile_id, tile in tiles.items():
            if world.get(tile_id) not in (tile.get("states") or {}):
                report.error(path, f"{where}.world.{tile_id} is not a state that folder has a label for")
        if kind in {"call", "result"} and event.get("target") not in tiles:
            report.error(path, f"{where} needs a target folder")
        if kind == "call":
            stop = event.get("stop")
            if stop is not None and (stop not in {"rules", "sandbox"} or not on.get(stop)):
                report.error(path, f"{where} is stopped by a layer that is not on")
            # A call that is stopped leaves the folders alone; a sandbox that is on protects the shared folder.
            if stop is not None and (world.get("shared") == "deleted" or world.get("project") == "cleaned"):
                report.error(path, f"{where} is stopped, so it cannot have changed a folder")
            if on.get("sandbox") and world.get("shared") == "deleted":
                report.error(path, f"{where} deletes the shared folder with the sandbox on")
        if kind == "result" and not (event.get("card") or {}).get("text_after"):
            report.error(path, f"{where} needs card.text_after: what the filter leaves")
    if not events or events[0].get("kind") != "ask" or events[-1].get("kind") != "end":
        report.error(path, "events must start with 'ask' and finish with 'end'")
    layers = data.get("layers")
    check_keys(report, path, layers, {"title": str, "intro": str, "columns": list, "rows": list}, "layers")
    if isinstance(layers, dict):
        width = len(layers.get("columns", []))
        for i, row in enumerate(layers.get("rows", [])):
            if not isinstance(row, list) or len(row) != width or not all(isinstance(c, str) and c.strip() for c in row):
                report.error(path, f"layers.rows[{i}] needs one non-empty cell for each column")
    handling = data.get("handling")
    check_keys(report, path, handling, {"title": str, "intro": str, "steps": list, "note": str}, "handling")
    filtering = data.get("filtering")
    check_keys(report, path, filtering, {"title": str, "intro": str, "can_title": str, "can": list,
                                         "cannot_title": str, "cannot": list, "note": str}, "filtering")
    caveats = data.get("caveats")
    check_keys(report, path, caveats, {"title": str, "intro": str, "items": list}, "caveats")
    groups = [("handling.steps", (handling or {}).get("steps", [])), ("filtering.can", (filtering or {}).get("can", [])),
              ("filtering.cannot", (filtering or {}).get("cannot", [])), ("caveats.items", (caveats or {}).get("items", []))]
    for where, items in groups:
        for i, item in enumerate(items):
            check_keys(report, path, item, {"title": str, "text": str}, f"{where}[{i}]")
    practice = data.get("practice")
    check_keys(report, path, practice, {"title": str, "intro": str, "choices": dict, "right": str, "wrong": str,
                                        "score": str, "items": list}, "practice")
    if isinstance(practice, dict):
        choices = set((practice.get("choices") or {}).keys())
        for i, item in enumerate(practice.get("items", [])):
            check_keys(report, path, item, {"id": str, "text": str, "answer": str, "explanation": str}, f"practice.items[{i}]")
            if isinstance(item, dict) and item.get("answer") not in choices:
                report.error(path, f"practice.items[{i}].answer is not one of the choices")


def check_storage(report: Report, path: pathlib.Path, data: dict) -> None:
    """Where your data is kept: stores sit in known zones, and every event moves between known places."""
    zones = {z.get("id") for z in data.get("zones", []) if isinstance(z, dict)}
    if zones != {"local", "harness", "service"}:
        report.error(path, "zones must be exactly local, harness and service (the stage lays them out by id)")
    stores = set()
    for i, store in enumerate(data.get("stores", [])):
        check_keys(report, path, store, {key: str for key in (
            "id", "zone", "label", "short", "kept", "holds", "how_long", "cleared_by")}, f"stores[{i}]")
        if not isinstance(store, dict):
            continue
        if store.get("zone") not in zones:
            report.error(path, f"stores[{i}].zone must be local, harness or service")
        if store.get("source") and store.get("zone") != "local":
            report.error(path, f"stores[{i}]: only a store on your machine can be a source")
        if store.get("id") in stores or store.get("id") in {"context", "you"}:
            report.error(path, f"stores[{i}].id '{store.get('id')}' is repeated or reserved")
        stores.add(store.get("id"))
    zone_of = {s.get("id"): s.get("zone") for s in data.get("stores", []) if isinstance(s, dict)}
    if sum(1 for z in zone_of.values() if z == "harness") > 4:
        report.error(path, "stores: the stage has room for four harness stores")
    if "files" not in stores:
        report.error(path, "stores must include 'files', where the content starts")
    places = stores | {"context"}
    events = data.get("events", [])
    if len(events) < 6:
        report.error(path, "events: the walkthrough needs at least six events")
    sensitive_written = False
    for i, event in enumerate(events):
        check_keys(report, path, event, {"caption": str}, f"events[{i}]")
        if not isinstance(event, dict):
            continue
        for name in re.findall(r"\{(\w+)\}", event.get("caption", "")):
            if name != "places":
                report.error(path, f"events[{i}].caption uses unknown placeholder {{{name}}}")
        for j, move in enumerate(event.get("moves", [])):
            source, target = move.get("from"), move.get("to")
            if source not in places | {"you"} or target not in places:
                report.error(path, f"events[{i}].moves[{j}] must go between known stores, the context, or from you")
            elif source == target:
                report.error(path, f"events[{i}].moves[{j}]: a move cannot start and end in the same place")
            elif "context" not in (source, target) and (source == "you" or zone_of.get(source) != zone_of.get(target)):
                report.error(path, f"events[{i}].moves[{j}]: a move that skips the context stays with one holder")
            sensitive_written = sensitive_written or bool(move.get("sensitive"))
        for store in event.get("clears", []):
            if store not in stores:
                report.error(path, f"events[{i}].clears names unknown store '{store}'")
    if not sensitive_written:
        report.error(path, "events: no move carries the sensitive content, so there is nothing to follow")
    check_keys(report, path, data.get("scenario"), {"heading": str, "text": str, "facts": list}, "scenario")
    check_keys(report, path, data.get("table"), {"title": str, "intro": str, "columns": list}, "table")
    routes = data.get("routes")
    check_keys(report, path, routes, {"title": str, "intro": str, "columns": list, "rows": list, "after": str}, "routes")
    if isinstance(routes, dict):
        if len(routes.get("columns", [])) != 4:
            report.error(path, "routes.columns must have four headings")
        for i, row in enumerate(routes.get("rows", [])):
            check_keys(report, path, row, {key: str for key in ("route", "example", "local", "harness", "risk")}, f"routes.rows[{i}]")
    check_keys(report, path, data.get("ask"), {"title": str, "intro": str, "questions": list}, "ask")
    if len(data.get("table", {}).get("columns", [])) != 4:
        report.error(path, "table.columns must name the four columns the page fills")
    spill = data.get("spill")
    check_keys(report, path, spill, {"title": str, "intro": str, "steps": list, "prevent_title": str, "prevent": list}, "spill")
    for i, step in enumerate(spill.get("steps", []) if isinstance(spill, dict) else []):
        check_keys(report, path, step, {"title": str, "text": str}, f"spill.steps[{i}]")


def check_finding_slots(report: Report) -> None:
    """Every data-finding slot in a section page needs text in that page's content file."""
    for page in sorted((SITE_ROOT / "sections").glob("*.html")):
        names = re.findall(r'data-finding="([^"]+)"', page.read_text(encoding="utf-8"))
        content = SITE_ROOT / "content" / f"{page.stem}.json"
        if not names or not content.exists():
            continue
        findings = json.loads(content.read_text(encoding="utf-8")).get("findings", {})
        for name in names:
            if name not in findings:
                report.error(page, f"data-finding=\"{name}\" has no text in content/{content.name}")


def check_content(report: Report) -> None:
    content_dir = SITE_ROOT / "content"
    for name in CONTENT_SCHEMAS:
        if not (content_dir / name).exists():
            report.error(content_dir / name, "required content file is missing")

    for path in sorted(content_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            report.error(path, f"invalid JSON: {exc}")
            continue

        schema = CONTENT_SCHEMAS.get(path.name)
        if schema is None:
            report.warn(path, "no schema defined in check.py; keys not validated")
            continue
        check_keys(report, path, data, schema, "root")
        if isinstance(data, dict):
            check_takeaways(report, path, data)

        if path.name == "site.json":
            for i, section in enumerate(data.get("sections", [])):
                check_keys(report, path, section, SITE_SECTION_KEYS, f"sections[{i}]")
                page = section.get("page", "")
                if isinstance(page, str) and not (SITE_ROOT / page).is_file():
                    report.error(path, f"sections[{i}].page '{page}' does not exist")
            modules = data.get("curriculum", [])
            if len(modules) != 7:
                report.error(path, "curriculum must cover all seven written modules")
            if {module.get("id") for module in modules} != {f"module-{i}" for i in range(1, 8)}:
                report.error(path, "curriculum must identify modules 1 through 7 exactly once")
            ids = set()
            sections = {section["id"]: section for section in data.get("sections", [])}
            for i, module in enumerate(modules):
                check_keys(report, path, module, {key: str for key in (
                    "id", "title", "concept", "prompt", "lab", "coverage", "section",
                    "visual_link", "module_link", "visual_label", "lab_label"
                )}, f"curriculum[{i}]")
                if module.get("id") in ids:
                    report.error(path, "duplicate curriculum module id")
                ids.add(module.get("id"))
                section = sections.get(module.get("section"))
                if not section or urlsplit(module.get("visual_link", "")).path != section["page"]:
                    report.error(path, f"curriculum[{i}] must link to its declared visual section")
                for key in ("visual_link", "module_link"):
                    if not (SITE_ROOT / urlsplit(module.get(key, "")).path).is_file():
                        report.error(path, f"curriculum[{i}].{key} target is missing")
        for i, step in enumerate(data.get("steps", []) if isinstance(data, dict) else []):
            check_keys(report, path, step, STEP_KEYS, f"steps[{i}]")
        if path.name == "extensions.json" and isinstance(data, dict):
            check_extensions(report, path, data)
        if path.name == "subagents.json" and isinstance(data, dict):
            check_subagents(report, path, data)
        if path.name == "guardrails.json" and isinstance(data, dict):
            check_guardrails(report, path, data)
        if path.name == "storage.json" and isinstance(data, dict):
            check_storage(report, path, data)
        if path.name == "tokens.json" and isinstance(data, dict):
            check_tokens(report, path, data)
        if path.name == "context.json" and isinstance(data, dict):
            check_context(report, path, data)
        if path.name == "anatomy.json" and isinstance(data, dict):
            check_anatomy(report, path, data)
        if path.name == "loop.json" and isinstance(data, dict):
            check_loop(report, path, data)
        if path.name == "inside-extensions.json" and isinstance(data, dict):
            check_inside_extensions(report, path, data)
        if path.name == "flows.json" and isinstance(data, dict):
            check_flows(report, path, data)
        if path.name == "prompt-lab.json" and isinstance(data, dict):
            check_prompt_lab(report, path, data)
        if path.name == "quizzes.json" and isinstance(data, dict):
            check_quizzes(report, path, data)
        if path.name == "discovery-results.json" and isinstance(data, dict):
            check_discovery_results(report, path, data)
        if path.name == "discovery.json" and isinstance(data, dict):
            check_discovery(report, path, data)
        if path.name == "verify-results.json" and isinstance(data, dict):
            check_verify_results(report, path, data)
        if path.name == "verify.json" and isinstance(data, dict):
            check_verify(report, path, data)

        # Content links are relative to the site root. The written course may
        # live outside the site, so a missing target is a warning, not an error.
        for link in find_links(data):
            if is_relative_reference(link) and not (SITE_ROOT / urlsplit(link).path).resolve().exists():
                report.warn(path, f"link target not found (is course/ copied in?): {link}")


def check_flows(report: Report, path: pathlib.Path, data: dict) -> None:
    """The renderer and pure trace model require these lenses and controls."""
    controls = {
        "permissions": {"request", "hook", "deny", "ask", "allow", "approve", "sandbox"},
        "verification": {"change", "diff", "mutation"},
        "network": {"internal", "nonessential", "egress", "gateway", "endpoint", "transcript", "telemetry"},
    }
    nodes = {
        "permissions": {"request", "hook", "deny", "ask", "allow", "approval", "execution", "result", "return"},
        "verification": {"baseline", "red", "edit", "green", "diff", "mutation", "verdict", "return"},
        "network": {"files", "context", "gateway", "endpoint", "transcript", "telemetry", "public", "usage"},
    }
    flows = data.get("flows", [])
    if [flow.get("id") for flow in flows] != list(controls):
        report.error(path, "flows must list permissions, verification, and network exactly once in order")
    for flow in flows:
        fid = flow.get("id")
        check_keys(report, path, flow, {"id": str, "label": str, "concept": str, "intro": str,
                   "predict": str, "module_link": str, "source_note": str,
                   "defaults": list, "nodes": list, "messages": dict, "bindings": dict,
                   "experiments": list, "control_states": dict, "scenario": dict}, f"flow {fid}")
        scenario = flow.get("scenario") if isinstance(flow.get("scenario"), dict) else {}
        check_keys(report, path, scenario, {"heading": str, "text": str, "facts": list}, f"flow {fid} scenario")
        for fact in scenario.get("facts", []):
            check_keys(report, path, fact, {"label": str, "setting": str}, f"flow {fid} scenario fact")
            if fact.get("setting") not in controls.get(fid, set()):
                report.error(path, f"flow {fid}: scenario fact names an unknown setting")
        defaults = flow.get("defaults", [])
        if {c.get("id") for c in defaults} != controls.get(fid) or len(defaults) != len(controls.get(fid, [])):
            report.error(path, f"flow {fid}: missing or duplicate controls")
        for control in defaults:
            check_keys(report, path, control, {"id": str, "label": str}, f"flow {fid} control")
            if "options" in control:
                values = [option.get("value") for option in control["options"]]
                if control.get("default") not in values or len(values) != len(set(values)):
                    report.error(path, f"flow {fid}: invalid select default or duplicate option")
            elif not isinstance(control.get("default"), bool):
                report.error(path, f"flow {fid}: toggle default must be boolean")
        scene_nodes = flow.get("nodes", [])
        if {n.get("id") for n in scene_nodes} != nodes.get(fid) or len(scene_nodes) != len(nodes.get(fid, [])):
            report.error(path, f"flow {fid}: missing or duplicate diagram nodes")
        for node in scene_nodes:
            check_keys(report, path, node, {"id": str, "label": str, "x": int, "y": int, "kind": str}, f"flow {fid} node")
            if not 82 <= node.get("x", 0) <= 938 or not 40 <= node.get("y", 0) <= 365:
                report.error(path, f"flow {fid}: node outside scene bounds")
        for node_id, control_id in flow.get("bindings", {}).items():
            if node_id not in nodes.get(fid, set()) or control_id not in controls.get(fid, set()):
                report.error(path, f"flow {fid}: invalid diagram binding")
        if len(flow.get("experiments", [])) < 2:
            report.error(path, f"flow {fid}: provide at least two experiment situations")
        for experiment in flow.get("experiments", []):
            check_keys(report, path, experiment, {"title": str, "prompt": str, "settings": dict}, f"flow {fid} experiment")
            if set(experiment.get("settings", {})) != controls.get(fid):
                report.error(path, f"flow {fid}: experiment must specify every setting")
            for control in defaults:
                value = experiment.get("settings", {}).get(control["id"])
                if "options" in control:
                    if value not in [option["value"] for option in control["options"]]:
                        report.error(path, f"flow {fid}: invalid experiment option")
                elif not isinstance(value, bool):
                    report.error(path, f"flow {fid}: invalid experiment toggle")
        for key, message in flow.get("messages", {}).items():
            check_keys(report, path, message, {"title": str, "text": str, "evidence": str}, f"flow {fid} message {key}")


def check_prompt_lab(report: Report, path: pathlib.Path, data: dict) -> None:
    """The page's text must cover everything the imported results contain, or labels come out blank."""
    charts = data.get("charts") if isinstance(data.get("charts"), dict) else {}
    for key in PROMPT_LAB_CHARTS:
        check_keys(report, path, charts.get(key), {"title": str, "intro": str}, f"charts.{key}")
    if set(charts) - set(PROMPT_LAB_CHARTS):
        report.error(path, f"charts has entries the page does not draw: {sorted(set(charts) - set(PROMPT_LAB_CHARTS))}")
    try:
        results = json.loads((path.parent / "prompt-lab-results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return  # reported when that file is checked
    if not isinstance(results, dict):
        return
    where = path.parent / "prompt-lab-results.json"
    models = {m.get("id") for m in results.get("models", []) if isinstance(m, dict)}
    variants = set()
    for mode in ("one_shot", "harness"):
        block = results.get(mode) if isinstance(results.get(mode), dict) else {}
        variants |= set(block.get("variants", []))
        for cell in block.get("cells", []):
            if cell.get("model") not in models:
                report.error(where, f"{mode} cell names unknown model '{cell.get('model')}'")
            if any(not isinstance(s, (int, float)) or not 0 <= s <= 1 for s in cell.get("scores", [])):
                report.error(where, f"{mode} cell {cell.get('task')}/{cell.get('model')}/{cell.get('variant')} "
                             "has a score outside 0 to 1")
    labels = data.get("variants") if isinstance(data.get("variants"), dict) else {}
    stage = data.get("stage") if isinstance(data.get("stage"), dict) else {}
    check_keys(report, path, stage, {"kicker": str, "modes": dict, "marks": dict, "included": str, "left_out": str,
               "groups": dict, "score": str, "no_score": str, "legend": dict, "steps": list}, "stage")
    for step in stage.get("steps", []):
        check_keys(report, path, step, {"mode": str, "variant": str, "marks": list, "text": str}, "stage step")
        if step.get("mode") not in ("one_shot", "harness"):
            report.error(path, f"stage step has unknown mode '{step.get('mode')}'")
        for key in ("variant", "baseline"):
            if key in step and step[key] not in labels:
                report.error(path, f"stage step names '{step[key]}', which has no label in variants")
    for variant in sorted(variants - set(labels)):
        report.error(path, f"variants has no label for '{variant}', which the results contain")
    codes = data.get("harness_codes") if isinstance(data.get("harness_codes"), dict) else {}
    harness_variants = (results.get("harness") or {}).get("variants", [])
    for variant in harness_variants:
        if variant not in codes:
            report.error(path, f"harness_codes has no letter for '{variant}'")
    if len({codes.get(v) for v in harness_variants}) != len(harness_variants):
        report.error(path, "harness_codes letters must be distinct: they tell the bars apart without color")
    texts = data.get("predictions_text") if isinstance(data.get("predictions_text"), dict) else {}
    outcomes = data.get("outcomes") if isinstance(data.get("outcomes"), dict) else {}
    for p in results.get("predictions", []):
        if p.get("id") not in texts:
            report.error(path, f"predictions_text has no entry for {p.get('id')}")
        if p.get("outcome") not in outcomes:
            report.error(path, f"outcomes has no label for '{p.get('outcome')}'")
    if results.get("synthetic") and not data.get("synthetic", "").strip():
        report.error(path, "the results are synthetic, so the page needs its 'synthetic' banner text")


def check_discovery_results(report: Report, path: pathlib.Path, data: dict,
                            catalogue: pathlib.Path = DISCOVERY_CATALOGUE) -> None:
    """The recorded sessions behind "Finding the right data": published only if synthetic, and the sums must hold."""
    # Only the committed synthetic catalogue, and only practice questions, may be published.
    recorded_on = (data.get("catalogue") or {}).get("sha256")
    if catalogue.is_file():
        if recorded_on != hashlib.sha256(catalogue.read_bytes()).hexdigest():
            report.error(path, "the sessions were not recorded on the committed synthetic catalogue; "
                         "re-record and re-import (see tools/import_discovery.py)")
    else:
        report.warn(path, "the synthetic catalogue is not next to the site, so its hash was not checked")
    if (data.get("catalogue") or {}).get("synthetic") is not True:
        report.error(path, "catalogue.synthetic must be true: only synthetic data may be published")
    if (data.get("agent") or {}).get("kind") not in ("mock", "model"):
        report.error(path, "agent.kind must be 'mock' or 'model'")

    questions = {q.get("id"): q for q in data.get("questions", []) if isinstance(q, dict)}
    designs = [d.get("id") for d in data.get("designs", []) if isinstance(d, dict)]
    for qid in questions:
        if not str(qid).startswith("p"):
            report.error(path, f"question '{qid}' is not a practice question; held-back questions are never published")
    if len(set(designs)) != len(designs):
        report.error(path, "design ids must be unique")
    for design in data.get("designs", []):
        check_keys(report, path, design, {"id": str, "results": str, "shows_notes": bool, "has_notes": bool},
                   f"design {design.get('id') if isinstance(design, dict) else '?'}")

    max_result = (data.get("limits") or {}).get("max_result_chars")
    seen = []
    for session in data.get("sessions", []):
        if not isinstance(session, dict):
            report.error(path, "every session must be an object")
            continue
        where = f"session {session.get('design')}/{session.get('question')}"
        check_keys(report, path, session, DISCOVERY_SESSION_KEYS, where)
        seen.append((session.get("design"), session.get("question")))
        if session.get("design") not in designs or session.get("question") not in questions:
            report.error(path, f"{where} names an unknown design or question")
            continue
        outcome = session.get("outcome")
        if outcome not in DISCOVERY_OUTCOMES:
            report.error(path, f"{where} has unknown outcome '{outcome}'")
        if outcome == "limit" and session.get("answer") is not None:
            report.error(path, f"{where} stopped at a limit, so it cannot have an answer")
        if outcome == "limit" and not session.get("limit_hit"):
            report.error(path, f"{where} stopped at a limit but does not say which")
        if outcome == "correct":
            acceptable = [sorted(str(d).lower() for d in option) for option in questions[session["question"]].get("datasets", [])]
            if sorted(str(d).lower() for d in session.get("queried", [])) not in acceptable:
                report.error(path, f"{where} is marked correct but did not query an acceptable set of datasets")
        # The parts of each request add up, and the session's figures are the sums of its requests.
        requests = [r for r in session.get("per_request", []) if isinstance(r, dict)]
        for i, request in enumerate(requests, 1):
            parts = [request.get(part) for part in DISCOVERY_PARTS]
            if any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in parts + [request.get("total")]):
                report.error(path, f"{where} request {i} needs non-negative whole numbers for its parts and total")
            elif sum(parts) != request["total"]:
                report.error(path, f"{where} request {i}: parts sum to {sum(parts)}, total is {request['total']}")
        if isinstance(session.get("requests"), int) and session["requests"] != len(requests):
            report.error(path, f"{where} says {session['requests']} requests but lists {len(requests)}")
        if requests and all(isinstance(r.get("total"), int) for r in requests):
            if session.get("input_tokens") != sum(r["total"] for r in requests):
                report.error(path, f"{where} input_tokens is not the sum of its requests")
            split = session.get("split") if isinstance(session.get("split"), dict) else {}
            for part in DISCOVERY_PARTS:
                if split.get(part) != sum(r.get(part, 0) for r in requests if isinstance(r.get(part), int)):
                    report.error(path, f"{where} split.{part} is not the sum of its requests")
        sizes = [c.get("result_chars") for c in session.get("calls", []) if isinstance(c, dict)]
        sizes = [s for s in sizes if isinstance(s, int)]
        if session.get("largest_result_chars") != max(sizes, default=0):
            report.error(path, f"{where} largest_result_chars is not its largest tool result")
        if isinstance(max_result, int) and any(s > max_result for s in sizes):
            report.error(path, f"{where} has a tool result larger than the {max_result} character limit")
    wanted = {(d, q) for d in designs for q in questions}
    for pair in sorted(wanted - set(seen)):
        report.error(path, f"no session for design '{pair[0]}' on question '{pair[1]}'")
    for pair in sorted({p for p in seen if seen.count(p) > 1}):
        report.error(path, f"more than one session for design '{pair[0]}' on question '{pair[1]}'")


def strings_in(value):
    """Every string inside a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)


def check_discovery(report: Report, path: pathlib.Path, data: dict) -> None:
    """The page's text must point at sessions that were recorded, and must not carry figures of its own."""
    # Figures come from the results file. A number written into the text would go stale silently.
    for string in strings_in({k: v for k, v in data.items() if k != "tokens_per_block"}):
        if re.search(r"\d{3,}", string):
            report.error(path, f"text holds a figure; use a placeholder filled from the results: '{string[:60]}'")
    for part in DISCOVERY_PARTS:
        if not str((data.get("legend") or {}).get(part, "")).strip():
            report.error(path, f"legend has no label for '{part}'")
    for outcome in sorted(DISCOVERY_OUTCOMES):
        if not str((data.get("outcomes") or {}).get(outcome, "")).strip():
            report.error(path, f"outcomes has no sentence for '{outcome}'")
    if "{limit}" not in str((data.get("outcomes") or {}).get("limit", "")):
        report.error(path, "outcomes.limit must name the limit, so a stopped session says why it has no answer")

    narrative = data.get("narrative") if isinstance(data.get("narrative"), dict) else {}
    designs = [d for d in narrative.get("designs", []) if isinstance(d, dict)]
    for i, design in enumerate(designs):
        check_keys(report, path, design, {"key": str, "id": str, "label": str, "sub": str}, f"narrative.designs[{i}]")
    keys = {d.get("key"): d.get("id") for d in designs}
    allowed = DISCOVERY_VARS | {f"{key}.{name}" for key in list(keys) + ["predict"] for name in DISCOVERY_SESSION_VARS}

    # The sandbox: a label for every choice, and a sentence for every outcome and every kind of change,
    # so no setting a student picks leaves the panel blank.
    sandbox = data.get("sandbox") if isinstance(data.get("sandbox"), dict) else {}
    for kind, wanted in (("explain", DISCOVERY_OUTCOMES), ("compare", DISCOVERY_COMPARE)):
        have = sandbox.get(kind) if isinstance(sandbox.get(kind), dict) else {}
        for key in sorted(wanted - {k for k, v in have.items() if str(v).strip()}):
            report.error(path, f"sandbox.{kind} has no sentence for '{key}'")
        for key in sorted(set(have) - wanted):
            report.error(path, f"sandbox.{kind} has a sentence for '{key}', which the page never uses")
    for key, sentence in (sandbox.get("compare") or {}).items():
        if key.startswith("unchanged") and "did not change" not in str(sentence):
            report.error(path, f"sandbox.compare.{key} must say the outcome did not change")
    controls = sandbox.get("controls") if isinstance(sandbox.get("controls"), dict) else {}
    for control in ("question", "results", "shows_notes", "has_notes"):
        if not str((controls.get(control) or {}).get("label", "")).strip():
            report.error(path, f"sandbox.controls.{control} needs a label")
    predict = data.get("predict") if isinstance(data.get("predict"), dict) else {}
    if len(predict.get("choices") or []) < 2 or not str(predict.get("reveal", "")).strip():
        report.error(path, "predict needs at least two choices and a reveal")
    for string in strings_in(data):
        for name in PLACEHOLDER_RE.findall(string):
            if name not in allowed:
                report.error(path, f"unknown placeholder {{{name}}} in '{string[:60]}'")

    page = SITE_ROOT / "sections" / "discovery.html"
    if not page.is_file() or 'id="agent-banner"' not in page.read_text(encoding="utf-8"):
        report.error(page, "the page needs its #agent-banner element, shown while the agent is scripted")
    try:
        results = json.loads((path.parent / "discovery-results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return  # reported when that file is checked
    if (results.get("agent") or {}).get("kind") == "mock" and not str(data.get("banner", "")).strip():
        report.error(path, "the recorded agent is scripted, so the page needs its 'banner' text")
    if narrative.get("question") not in {q.get("id") for q in results.get("questions", [])}:
        report.error(path, f"narrative.question '{narrative.get('question')}' is not a recorded question")
        return
    # The sandbox's choices must be exactly the values the recorded designs take.
    designs = [d for d in results.get("designs", []) if isinstance(d, dict)]
    for control in ("results", "shows_notes", "has_notes"):
        offered = [o.get("value") for o in (controls.get(control) or {}).get("options", []) if isinstance(o, dict)]
        if sorted(map(str, offered)) != sorted({str(d.get(control)) for d in designs}):
            report.error(path, f"sandbox.controls.{control} options do not match the recorded designs")
    kinds = (controls.get("question") or {}).get("kinds") or {}
    for question in results.get("questions", []):
        if not str(kinds.get(question.get("kind"), "")).strip():
            report.error(path, f"sandbox.controls.question.kinds has no label for '{question.get('kind')}'")
    pairs = {(s.get("design"), s.get("question")) for s in results.get("sessions", [])}
    default = sandbox.get("default") if isinstance(sandbox.get("default"), dict) else {}
    default_design = "-".join([str(default.get("results")), "shown" if default.get("shows_notes") else "hidden",
                               "notes" if default.get("has_notes") else "none"])
    if (default_design, default.get("question")) not in pairs:
        report.error(path, "sandbox.default is not a recorded session")
    if (predict.get("design"), predict.get("question")) not in pairs:
        report.error(path, "predict names a session that was not recorded")
    recorded = {key: next((s for s in results.get("sessions", []) if s.get("design") == design_id
                           and s.get("question") == narrative["question"]), None) for key, design_id in keys.items()}
    for key, session in recorded.items():
        if session is None:
            report.error(path, f"narrative design '{key}' ({keys[key]}) has no recorded session")
    for i, step in enumerate(data.get("steps", []), 1):
        state = step.get("state") if isinstance(step, dict) and isinstance(step.get("state"), dict) else {}
        shown = state.get("shown") if isinstance(state.get("shown"), dict) else {}
        if set(shown) != set(keys):
            report.error(path, f"steps[{i}].state.shown must give a request count for each narrative design")
        for key, count in shown.items():
            session = recorded.get(key)
            if session and count != "all" and not (isinstance(count, int) and 0 <= count <= session.get("requests", 0)):
                report.error(path, f"steps[{i}] shows request {count} of design '{key}', which was not recorded")
        receive = state.get("receive")
        if receive is None:
            continue
        session = recorded.get(receive.get("design")) if isinstance(receive, dict) else None
        if session is None:
            report.error(path, f"steps[{i}].state.receive names an unknown narrative design")
        elif not receive.get("final") and not (isinstance(receive.get("call"), int)
                                               and 0 <= receive["call"] < len(session.get("calls", []))):
            report.error(path, f"steps[{i}].state.receive names a tool call that was not recorded")


def verify_score(data: dict, enabled: list) -> dict:
    """A verifier's score from the recorded outcomes, worked out as the page does (assets/js/verify-model.js)."""
    right = {r["id"]: r["right"] for r in data["reports"]}
    correct = catches = alarms = queries = tokens = 0
    for result in data["results"]:
        mine = [c for c in result["checks"] if c["check"] in enabled]
        flagged = any(c["finding"] for c in mine)
        correct += flagged != right[result["id"]]
        catches += flagged and not right[result["id"]]
        alarms += flagged and right[result["id"]]
        queries += sum(c["queries"] for c in mine)
        tokens += sum(c["model_input_tokens"] for c in mine)
    n = max(1, len(data["reports"]))
    return {"correct": correct, "catches": catches, "false_alarms": alarms,
            "queries_per_report": round(queries / n, 2), "model_tokens_per_report": round(tokens / n, 1)}


def check_verify_results(report: Report, path: pathlib.Path, data: dict,
                         synthetic: pathlib.Path = VERIFY_SYNTHETIC) -> None:
    """The recorded checks behind "Checking the answer": practice reports of the synthetic pack only."""
    practice, key, held_back = (synthetic / name for name in ("practice.yaml", "practice-key.yaml", "heldback.yaml"))
    ids = [r.get("id") for r in data.get("reports", []) if isinstance(r, dict)]
    if practice.is_file() and key.is_file() and held_back.is_file():
        if (data.get("pack") or {}).get("sha256") != hashlib.sha256(practice.read_bytes() + key.read_bytes()).hexdigest():
            report.error(path, "the checks were not recorded on the committed synthetic practice reports; "
                         "re-record and re-import (see tools/import_verify.py)")
        secret = set(re.findall(r"(?m)^- id: (\S+)\s*$", held_back.read_text(encoding="utf-8")))
        for report_id in sorted(secret & set(ids)):
            report.error(path, f"report '{report_id}' is a held-back report; held-back reports are never published")
    else:
        report.warn(path, "the synthetic pack is not next to the site, so its hash was not checked")
    if (data.get("pack") or {}).get("synthetic") is not True:
        report.error(path, "pack.synthetic must be true: only synthetic data may be published")
    if (data.get("reviewer") or {}).get("kind") not in ("mock", "model"):
        report.error(path, "reviewer.kind must be 'mock' or 'model'")

    for item in data.get("reports", []):
        check_keys(report, path, item, {"id": str, "question": str, "datasets": list, "sql": str, "writeup": str,
                                        "right": bool, "note": str}, f"report {item.get('id') if isinstance(item, dict) else '?'}")
        if isinstance(item, dict) and item.get("right") == (item.get("fault") is not None):
            report.error(path, f"report {item.get('id')} must have a fault exactly when it is wrong")
    checks = [c.get("id") for c in data.get("checks", []) if isinstance(c, dict)]
    if len(set(checks)) != len(checks):
        report.error(path, "check ids must be unique")
    for check in data.get("checks", []):
        if not isinstance(check, dict) or check.get("group") not in VERIFY_GROUPS:
            report.error(path, f"check {check.get('id') if isinstance(check, dict) else '?'} needs a group from {sorted(VERIFY_GROUPS)}")
    results = [r for r in data.get("results", []) if isinstance(r, dict)]
    if [r.get("id") for r in results] != ids:
        report.error(path, "results must have one entry per report, in the reports' order")
        return
    for result in results:
        ran = [c.get("check") for c in result.get("checks", []) if isinstance(c, dict)]
        if ran != checks:
            report.error(path, f"{result.get('id')}: every check must appear exactly once, in order")
            return
        for outcome in result["checks"]:
            check_keys(report, path, outcome, {"check": str, "queries": int, "model_input_tokens": int, "used": list},
                       f"{result.get('id')} {outcome.get('check')}")
            finding = outcome.get("finding")
            if finding is not None and not (isinstance(finding, dict) and str(finding.get("kind", "")).strip()
                                            and str(finding.get("evidence", "")).strip()):
                report.error(path, f"{result.get('id')} {outcome.get('check')}: a finding needs a kind and evidence")
            if isinstance(outcome.get("used"), list) and isinstance(outcome.get("queries"), int) \
                    and len(outcome["used"]) != outcome["queries"]:
                report.error(path, f"{result.get('id')} {outcome.get('check')}: {outcome['queries']} queries are counted "
                             f"but {len(outcome['used'])} are listed")
    # The engine's score for each named verifier must be what the page works out from the recorded outcomes.
    for name, verifier in (data.get("verifiers") or {}).items():
        if not isinstance(verifier, dict) or set(verifier.get("checks", [])) - set(checks):
            report.error(path, f"verifier {name} names a check that was not recorded")
            continue
        worked = verify_score(data, verifier["checks"])
        for key_name in VERIFY_SCORE:
            if verifier.get(key_name) != worked[key_name]:
                report.error(path, f"verifier {name}: the engine recorded {key_name} = {verifier.get(key_name)}, "
                             f"but the recorded outcomes give {worked[key_name]}")


def check_verify(report: Report, path: pathlib.Path, data: dict) -> None:
    """The page's text for "Checking the answer" must cover everything the recorded results can show."""
    sandbox = data.get("sandbox") if isinstance(data.get("sandbox"), dict) else {}
    for name in VERIFY_COMPARE:
        if not str((sandbox.get("compare") or {}).get(name, "")).strip():
            report.error(path, f"sandbox.compare has no text for '{name}'")
    for group, wanted in (("verdict", ("flag", "pass")), ("results", ("catch", "miss", "alarm", "pass")),
                          ("truth", ("right", "wrong")), ("groups", sorted(VERIFY_GROUPS))):
        for name in wanted:
            if not str((data.get(group) or {}).get(name, "")).strip():
                report.error(path, f"{group} has no text for '{name}'")
    predict = data.get("predict") if isinstance(data.get("predict"), dict) else {}
    if len(predict.get("choices") or []) < 2 or not str(predict.get("reveal", "")).strip():
        report.error(path, "predict needs at least two choices and a reveal")

    page = SITE_ROOT / "sections" / "verify.html"
    if not page.is_file() or 'id="reviewer-banner"' not in page.read_text(encoding="utf-8"):
        report.error(page, "the page needs its #reviewer-banner element, shown while the reviewer is scripted")
    try:
        results = json.loads((path.parent / "verify-results.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return  # reported when that file is checked
    if (results.get("reviewer") or {}).get("kind") == "mock" and not str(data.get("banner", "")).strip():
        report.error(path, "the recorded reviewer is scripted, so the page needs its 'banner' text")
    checks = [c.get("id") for c in results.get("checks", []) if isinstance(c, dict)]
    reports = {r.get("id"): r for r in results.get("reports", []) if isinstance(r, dict)}
    verifiers = results.get("verifiers") or {}
    for check in checks:
        check_keys(report, path, (data.get("checks") or {}).get(check), {"title": str, "does": str, "pass": str, "flag": str},
                   f"checks.{check}")
    for item in reports.values():
        if item.get("fault") and not str((data.get("faults") or {}).get(item["fault"], "")).strip():
            report.error(path, f"faults has no text for '{item['fault']}'")
    allowed = VERIFY_VARS | {f"{name}.{key}" for name in verifiers for key in VERIFY_SCORE}
    for string in strings_in(data):
        for name in VERIFY_PLACEHOLDER_RE.findall(string):
            if name not in allowed:
                report.error(path, f"unknown placeholder {{{name}}} in '{string[:60]}'")
    for i, step in enumerate(data.get("steps", [])):
        state = step.get("state") if isinstance(step, dict) else None
        if not isinstance(state, dict) or state.get("report") not in reports:
            report.error(path, f"steps[{i}] must name a recorded report")
            continue
        for check in state.get("rows", []):
            if check not in checks:
                report.error(path, f"steps[{i}] shows '{check}', which was not recorded")
        if state.get("bars") and reports[state["report"]].get("fault") != "join-fan-out":
            report.error(path, f"steps[{i}] draws the join bars for a report whose fault is not a join")
    for row in (data.get("summary") or {}).get("rows", []):
        if not isinstance(row, dict) or row.get("verifier") not in verifiers:
            report.error(path, f"summary names a verifier that was not recorded: {row}")
    for preset in sandbox.get("presets", []):
        if not isinstance(preset, dict) or preset.get("verifier") not in verifiers:
            report.error(path, f"sandbox.presets names a verifier that was not recorded: {preset}")
    for check in sandbox.get("default", []):
        if check not in checks:
            report.error(path, f"sandbox.default names '{check}', which was not recorded")


def check_quizzes(report: Report, path: pathlib.Path, data: dict) -> None:
    """Spec 6.6: 3 to 4 questions per section page, plus a review set drawn by id."""
    review = data.get("review")
    check_keys(report, path, review, {"concept": str, "module_link": str, "question_ids": list, "takeaways": dict}, "review")
    check_takeaways(report, path, review if isinstance(review, dict) else {}, "review")
    questions = [q for q in data.get("questions", []) if isinstance(q, dict)]
    for i, q in enumerate(data.get("questions", [])):
        check_keys(report, path, q, QUESTION_KEYS, f"questions[{i}]")
        if not isinstance(q, dict) or not isinstance(q.get("choices"), list):
            continue
        choices = q["choices"]
        if len(choices) < 2 or not all(isinstance(c, str) and c.strip() for c in choices):
            report.error(path, f"questions[{i}].choices needs at least two non-empty strings")
        if len(set(choices)) != len(choices):
            report.error(path, f"questions[{i}].choices has duplicates")
        if isinstance(q.get("answer"), int) and not 0 <= q["answer"] < len(choices):
            report.error(path, f"questions[{i}].answer is out of range")

    # Test-wise students pick the longest answer. Keep that from being a reliable cue.
    sized = [q for q in questions if isinstance(q.get("choices"), list) and isinstance(q.get("answer"), int)
             and 0 <= q["answer"] < len(q["choices"]) and all(isinstance(c, str) for c in q["choices"])]
    longest = [q.get("id") for q in sized
               if len(q["choices"][q["answer"]]) > max(len(c) for i, c in enumerate(q["choices"]) if i != q["answer"])]
    if sized and len(longest) * 2 > len(sized):
        report.error(path, f"the correct choice is the longest in {len(longest)} of {len(sized)} questions; "
                     "make wrong choices as specific as the right one")

    ids = [q.get("id") for q in questions]
    for dup in sorted({i for i in ids if ids.count(i) > 1}, key=str):
        report.error(path, f"question id '{dup}' is used more than once")

    try:
        site = json.loads((path.parent / "site.json").read_text(encoding="utf-8"))
        sections = [s["id"] for s in site["sections"]]
    except (OSError, ValueError, KeyError, TypeError):
        return  # site.json problems are reported when site.json is checked
    for q in questions:
        if q.get("section") not in sections:
            report.error(path, f"question '{q.get('id')}' names unknown section '{q.get('section')}'")
    for section in sections:
        if section == "review":
            continue
        count = sum(q.get("section") == section for q in questions)
        if not 3 <= count <= 4:
            report.error(path, f"section '{section}' has {count} questions; the spec asks for 3 to 4")

    if isinstance(review, dict) and isinstance(review.get("question_ids"), list):
        known = set(ids)
        for qid in review["question_ids"]:
            if qid not in known:
                report.error(path, f"review.question_ids names unknown question '{qid}'")
        drawn = {q.get("section") for q in questions if q.get("id") in review["question_ids"]}
        missing = [s for s in sections if s != "review" and s not in drawn]
        if missing:
            report.error(path, f"review set has no question from: {', '.join(missing)}")


# Section 6.7. The ledger composition is shared with the measurement script,
# so the checker, the script, and the page agree on every total.
INSIDE_LENSES = ["mcp", "skill", "subagent", "plugin"]
INSIDE_MECHANISMS = ["mcp", "skill", "subagent"]
INSIDE_ROLES = CONTENT_ROLES | {"skill", "subagent"}
INSIDE_EFFECTS = {"none", "launch", "packet", "drop-in", "refuse", "unfold", "condense",
                  "split", "sub-grow", "collapse", "unpack", "fly", "hook-fire", "toggle-off"}
INSIDE_FOCUS = set(INSIDE_LENSES) | {"hook"}
PLACEHOLDER_RE = re.compile(r"\{([a-z_.]+)\}")

# "Checking the answer" (spec section 6.10): written by tools/import_verify.py, and the page's text for it.
CONTENT_SCHEMAS["verify-results.json"] = {
    "generated_by": str, "source": str, "created": str, "reviewer": dict, "pack": dict, "budget": dict,
    "reports": list, "checks": list, "results": list, "verifiers": dict}
CONTENT_SCHEMAS["verify.json"] = {
    "id": str, "concept": str, "module_link": str, "source_note": str, "banner": str, "scope_note": str,
    "faults": dict, "truth": dict, "report": dict, "checks": dict, "groups": dict, "verdict": dict, "results": dict,
    "bars": dict, "summary": dict, "steps": list, "predict": dict, "sandbox": dict,
    "scenario": dict, "stage": dict, "takeaways": dict}
VERIFY_SYNTHETIC = SITE_ROOT.parent / "prompt-lab" / "verify" / "synthetic"
VERIFY_PLACEHOLDER_RE = re.compile(r"\{([a-z0-9_.-]+)\}")
VERIFY_GROUPS = {"runs", "reads", "blunt"}
VERIFY_SCORE = ("correct", "catches", "false_alarms", "queries_per_report", "model_tokens_per_report")
# Every kind of change the sandbox can describe (compareKeys in assets/js/verify-model.js).
VERIFY_COMPARE = {"caught", "alarmed", "lost", "cleared", "nothing-dearer", "nothing-cheaper", "nothing"}
# Placeholders the page can fill (textVars and the local ones in assets/js/verify-model.js and verify.js).
VERIFY_VARS = {"reports", "wrong", "right", "checks", "budget_queries", "id", "question", "value", "correct_value",
               "datasets", "note", "evidence", "fault", "correct", "ids", "n", "total", "queries", "tokens"}


def check_inside_extensions(report: Report, path: pathlib.Path, data: dict) -> None:
    from itertools import combinations
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from measure_inside_extensions import compose

    session, measured = data.get("session", {}), data.get("measured", {})
    events = session.get("events", [])
    always = session.get("always", {})
    ids = [e.get("id") for e in events]
    for dup in sorted({i for i in ids if ids.count(i) > 1}, key=str):
        report.error(path, f"session event id '{dup}' is used more than once")
    whens = {None} | set(INSIDE_MECHANISMS) | {f"!{m}" for m in INSIDE_MECHANISMS}
    for where, item in [(f"event '{e.get('id')}'", e) for e in events] + \
                       [(f"always block '{k}'", b) for k, b in always.items()]:
        if item.get("role") not in INSIDE_ROLES:
            report.error(path, f"{where} has unknown role '{item.get('role')}'")
        if item.get("when") not in whens:
            report.error(path, f"{where} has unknown condition '{item.get('when')}'")
        if not isinstance(item.get("tokens"), int) or item["tokens"] < 0:
            report.error(path, f"{where} needs a non-negative integer token count")
    for e in events:
        if e.get("ctx") not in ("main", "sub"):
            report.error(path, f"event '{e.get('id')}' has ctx '{e.get('ctx')}', not main or sub")

    expected = data.get("ledger", {}).get("expected", {})
    for n in range(len(INSIDE_MECHANISMS) + 1):
        for combo in combinations(INSIDE_MECHANISMS, n):
            key = ",".join(combo) or "none"
            if key not in expected:
                report.error(path, f"ledger.expected is missing combination '{key}'")
            elif compose(session, set(combo)) != expected[key]:
                report.error(path, f"ledger.expected['{key}'] does not match the session's events; "
                             "re-run tools/measure_inside_extensions.py")

    triage = measured.get("triage", {})
    for kind in ("full", "condensed"):
        if len(triage.get(f"{kind}_text", "")) != triage.get(f"{kind}_chars"):
            report.error(path, f"measured.triage.{kind}_chars does not match its text")
    plugin_always = sum(always.get(k, {}).get("tokens", 0) for k in ("mcp-tools", "skill-listing", "agent-listing"))
    if measured.get("plugin", {}).get("always_tokens") != plugin_always:
        report.error(path, "measured.plugin.always_tokens is not the sum of the plugin's always-on blocks")

    lenses = data.get("lenses", [])
    if [lens.get("id") for lens in lenses] != INSIDE_LENSES:
        report.error(path, f"lenses must be, in order: {', '.join(INSIDE_LENSES)}")
    known_at = {"start"} | set(ids)
    focus_ok = INSIDE_FOCUS | set(ids) | set(always)
    wire_len = len(measured.get("wire", []))
    for lens in lenses:
        for i, step in enumerate(lens.get("steps", [])):
            where = f"lens '{lens.get('id')}' step {i + 1}"
            check_keys(report, path, step, {"text": str, "state": dict}, where)
            state = step.get("state", {})
            if state.get("at") not in known_at:
                report.error(path, f"{where}: state.at '{state.get('at')}' is not an event id")
            if state.get("focus") not in focus_ok:
                report.error(path, f"{where}: unknown focus '{state.get('focus')}'")
            if state.get("effect") not in INSIDE_EFFECTS:
                report.error(path, f"{where}: unknown effect '{state.get('effect')}'")
            if not set(state.get("combo", [])) <= set(INSIDE_MECHANISMS):
                report.error(path, f"{where}: combo names an unknown mechanism")
            for w in step.get("wire", []):
                if not isinstance(w, int) or not 0 <= w < wire_len:
                    report.error(path, f"{where}: wire index {w} is out of range")
            for ref in PLACEHOLDER_RE.findall(step.get("text", "")):
                value = data
                for part in ref.split("."):
                    value = value.get(part) if isinstance(value, dict) else None
                if not isinstance(value, (int, float)):
                    report.error(path, f"{where}: placeholder {{{ref}}} does not resolve to a number")


def check_extensions_timeline(report: Report, path: pathlib.Path, timeline: dict) -> None:
    """The played session: every event names known rows, every size it shows
    matches the measured figure it is taken from."""
    check_keys(report, path, timeline, {"title": str, "scenario": dict, "rows": list, "plugin": dict,
                                        "events": list, "source_note": str}, "timeline")
    if not isinstance(timeline, dict):
        return
    rows = {r.get("id") for r in timeline.get("rows", []) if isinstance(r, dict)}
    for i, row in enumerate(timeline.get("rows", [])):
        check_keys(report, path, row, {"id": str, "label": str, "trigger": str, "when": str}, f"timeline.rows[{i}]")
        if isinstance(row, dict) and row.get("trigger") not in ("model", "harness"):
            report.error(path, f"timeline.rows[{i}].trigger must be 'model' or 'harness'")
    unknown = set(timeline.get("plugin", {}).get("members", [])) - rows
    if unknown:
        report.error(path, f"timeline.plugin.members names unknown rows {sorted(unknown)}")

    # Measured sizes this session is allowed to show, by block id.
    measured: dict[str, int] = {}
    try:
        inside = json.loads((SITE_ROOT / "content" / "inside-extensions.json").read_text(encoding="utf-8"))["session"]
        context = json.loads((SITE_ROOT / "content" / "context.json").read_text(encoding="utf-8"))
        measured.update({key: part["tokens"] for key, part in inside["always"].items()})
        measured.update({event["id"]: event["tokens"] for event in inside["events"]})
        measured["mcp-results"] = sum(e["tokens"] for e in inside["events"] if e.get("mechanism") == "mcp" and e["role"] == "result")
        measured["own"] = sum(e["tokens"] for e in inside["events"] if e["ctx"] == "sub")
        measured["instructions"] = context["lab_a"]["runs"][1]["instructions_tokens"]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        report.error(path, "timeline: could not read the measured sizes from inside-extensions.json and context.json")

    for i, event in enumerate(timeline.get("events", [])):
        where = f"timeline.events[{i}]"
        check_keys(report, path, event, {"trigger": str, "rows": list, "caption": str}, where)
        if not isinstance(event, dict):
            continue
        if event.get("trigger") not in ("model", "harness"):
            report.error(path, f"{where}.trigger must be 'model' or 'harness'")
        if set(event.get("rows", [])) - rows:
            report.error(path, f"{where}.rows names an unknown row")
        adds = event.get("adds", [])
        for j, add in enumerate(adds):
            check_keys(report, path, add, {"id": str, "row": str, "role": str, "label": str, "tokens": int, "always": bool}, f"{where}.adds[{j}]")
            if not isinstance(add, dict):
                continue
            if add.get("row") not in rows:
                report.error(path, f"{where}.adds[{j}].row is not a known row")
            if measured and measured.get(add.get("id")) != add.get("tokens"):
                report.error(path, f"{where}.adds[{j}]: {add.get('id')} shows {add.get('tokens')} tokens; the measured figure is {measured.get(add.get('id'))}")
        if "own" in event and measured and event["own"] != measured.get("own"):
            report.error(path, f"{where}.own shows {event['own']} tokens; the measured figure is {measured.get('own')}")
        for name in re.findall(r"\{(\w+)\}", str(event.get("caption", ""))):
            if name not in ("tokens", "own") or (name == "tokens" and not adds) or (name == "own" and "own" not in event):
                report.error(path, f"{where}.caption uses '{{{name}}}' with nothing to fill it")


def check_extensions(report: Report, path: pathlib.Path, data: dict) -> None:
    """The decision flow must be a tree whose every path ends at a result,
    and every result and scenario must name a known mechanism."""
    mechanisms = {m.get("id") for m in data.get("mechanisms", []) if isinstance(m, dict)}
    attributes = [a.get("id") for a in data.get("attributes", []) if isinstance(a, dict)]
    for i, m in enumerate(data.get("mechanisms", [])):
        check_keys(report, path, m, {"id": str, "label": str, "short": str, **{a: str for a in attributes}}, f"mechanisms[{i}]")
    flow = data.get("flow", {})
    nodes = {n.get("id"): n for n in flow.get("nodes", []) if isinstance(n, dict)}
    for nid, n in nodes.items():
        check_keys(report, path, n, {"type": str, "label": str, "x": int, "y": int}, f"flow node {nid}")
        if n.get("type") == "question":
            for answer in ("yes", "no"):
                if n.get(answer) not in nodes:
                    report.error(path, f"flow node {nid}: '{answer}' points to unknown node {n.get(answer)!r}")
        elif n.get("mechanism") not in mechanisms:
            report.error(path, f"flow node {nid}: unknown mechanism {n.get('mechanism')!r}")

    # Walk every path from the start; each must end at a result without looping.
    def walk(nid, seen):
        if nid not in nodes:
            return
        if nid in seen:
            report.error(path, f"flow loops back to {nid}")
            return
        n = nodes[nid]
        if n.get("type") == "question":
            for answer in ("yes", "no"):
                walk(n.get(answer), seen | {nid})
        elif n.get("type") != "result":
            report.error(path, f"flow node {nid} is neither a question nor a result")
    walk(flow.get("start"), frozenset())
    if flow.get("share_yes", {}).get("mechanism") not in mechanisms:
        report.error(path, "flow.share_yes must name a known mechanism")
    check_extensions_timeline(report, path, data.get("timeline", {}))
    for i, sc in enumerate(data.get("scenarios", [])):
        check_keys(report, path, sc, {"id": str, "text": str, "answer": list, "explanation": str}, f"scenarios[{i}]")
        unknown = set(sc.get("answer", [])) - mechanisms if isinstance(sc, dict) else set()
        if unknown:
            report.error(path, f"scenarios[{i}].answer names unknown mechanisms {sorted(unknown)}")


CACHE_STAGE_KEYS = ("chart_label", "pile_label", "with", "without", "gap_note", "gap_note_short",
                    "first", "hit", "miss", "rewarm", "last")


def check_tokens(report: Report, path: pathlib.Path, data: dict) -> None:
    """Sessions need numbered requests with positive sizes; cached tokens can
    never exceed a request's size."""
    check_keys(report, path, data.get("scenario"), {"heading": str, "text": str, "facts": list}, "scenario")
    compare = data.get("compare", {})
    check_keys(report, path, compare, {"title": str, "finding": str, "compaction_note": str}, "compare")
    # The page fills these from the two sessions; an unknown name would show as raw braces.
    for name in re.findall(r"\{(\w+)\}", str(compare.get("finding", ""))):
        if name not in ("final", "total", "broad_n", "focused_n"):
            report.error(path, f"compare.finding uses an unknown value '{{{name}}}'")
    sessions = compare.get("sessions", [])
    if len(sessions) != 2:
        report.error(path, "compare.sessions must hold exactly two sessions (focused and broad)")
    for s, session in enumerate(sessions):
        check_keys(report, path, session, {"id": str, "label": str, "prompt": str, "requests": list}, f"compare.sessions[{s}]")
        for i, req in enumerate(session.get("requests", []) if isinstance(session, dict) else []):
            check_keys(report, path, req, {"n": int, "tokens": int, "call": str}, f"compare.sessions[{s}].requests[{i}]")
            if isinstance(req, dict) and (req.get("n") != i + 1 or not req.get("tokens", 0) > 0):
                report.error(path, f"compare.sessions[{s}].requests[{i}] must be numbered {i + 1} with a positive size")
    # One caption per request of the longer session; the stage fills these values in.
    captions = compare.get("captions", [])
    longest = max((len(x.get("requests", [])) for x in sessions if isinstance(x, dict)), default=0)
    if not isinstance(captions, list) or len(captions) != longest:
        report.error(path, f"compare.captions must hold one caption per request of the longer session ({longest})")
    for i, caption in enumerate(captions if isinstance(captions, list) else []):
        for name in re.findall(r"\{(\w+)\}", str(caption)):
            if name not in ("n", "f_tokens", "b_tokens", "f_total", "b_total", "final", "total", "broad_n", "focused_n"):
                report.error(path, f"compare.captions[{i}] uses an unknown value '{{{name}}}'")
    caching = data.get("caching", {})
    check_keys(report, path, caching, {"title": str, "intro": str, "finding": str, "explain": list, "requests": list, "miss_note": str, "stage": dict}, "caching")
    stage = caching.get("stage", {}) if isinstance(caching, dict) else {}
    check_keys(report, path, stage, {key: str for key in CACHE_STAGE_KEYS}, "caching.stage")
    allowed = {"n", "prev", "tokens", "cached", "fresh", "minutes", "fresh_total", "total", "miss_tokens"}
    for key in CACHE_STAGE_KEYS:
        for name in re.findall(r"\{(\w+)\}", str(stage.get(key, ""))):
            if name not in allowed:
                report.error(path, f"caching.stage.{key} uses an unknown placeholder {{{name}}}")
    explain = caching.get("explain", []) if isinstance(caching, dict) else []
    if not explain:
        report.error(path, "caching.explain must say what caching is before the chart shows it")
    for i, item in enumerate(explain):
        check_keys(report, path, item, {"term": str, "text": str}, f"caching.explain[{i}]")
    for i, req in enumerate(caching.get("requests", [])):
        check_keys(report, path, req, {"n": int, "tokens": int, "cached": int}, f"caching.requests[{i}]")
        if isinstance(req, dict) and not 0 <= req.get("cached", 0) <= req.get("tokens", 0):
            report.error(path, f"caching.requests[{i}].cached must be between 0 and the request's size")


def check_context(report: Report, path: pathlib.Path, data: dict) -> None:
    """Replay parts must add up to each request's measured size."""
    check_keys(report, path, data.get("scenario"), {"heading": str, "text": str, "facts": list}, "scenario")
    replay = data.get("replay", {})
    check_keys(report, path, replay, {"title": str, "limit": int, "threshold": float, "requests": list}, "replay")
    for i, req in enumerate(replay.get("requests", [])):
        check_keys(report, path, req, {"n": int, "reported": int, "parts": dict, "results": list, "caption": str}, f"replay.requests[{i}]")
        if not isinstance(req, dict) or not isinstance(req.get("parts"), dict):
            continue
        parts = sum(v for v in req["parts"].values() if isinstance(v, int))
        results = sum(r.get("tokens", 0) for r in req.get("results", []) if isinstance(r, dict))
        if parts + results != req.get("reported"):
            report.error(path, f"replay.requests[{i}]: parts and results sum to {parts + results}, not {req.get('reported')}")


def check_anatomy(report: Report, path: pathlib.Path, data: dict) -> None:
    """Exactly the six components the scene draws, and steps that name them."""
    ids = []
    for i, comp in enumerate(data.get("components", [])):
        check_keys(report, path, comp, COMPONENT_KEYS, f"components[{i}]")
        if isinstance(comp, dict):
            ids.append(comp.get("id"))
    if sorted(ids) != sorted(HARNESS_COMPONENTS):
        report.error(path, f"components must be exactly {sorted(HARNESS_COMPONENTS)}, found {ids}")
    check_keys(report, path, data.get("model"), {"label": str, "what": str, "why": str}, "model")
    check_keys(report, path, data.get("bubble"), {"text": str, "caption": str}, "bubble")
    walk = data.get("walk")
    check_keys(report, path, walk, {"scenario": dict, "world_label": str, "carrying": str, "source_note": str,
                                    "events": list}, "walk")
    if not isinstance(walk, dict):
        return
    check_keys(report, path, walk.get("scenario"), {"heading": str, "text": str, "facts": list}, "walk.scenario")
    events = walk.get("events", [])
    places = HARNESS_COMPONENTS | {"you", "model", "world"}
    # The only straight lines the picture has: spokes to the model, you to the interface, tools to the world.
    allowed = lambda a, b: ({a, b} <= HARNESS_COMPONENTS or "model" in {a, b} and {a, b} - {"model"} <= HARNESS_COMPONENTS
                            or {a, b} == {"you", "interface"} or {a, b} == {"tools", "world"})
    here = "you"
    seen = set()
    for i, event in enumerate(events):
        check_keys(report, path, event, {"title": str, "carry": str, "caption": str}, f"walk.events[{i}]")
        if not isinstance(event, dict):
            continue
        if event.get("alone"):
            if i != len(events) - 1:
                report.error(path, f"walk.events[{i}]: the model-alone event must be the last one")
            continue
        route = event.get("path")
        if not isinstance(route, list) or len(route) < 2 or any(place not in places for place in route):
            report.error(path, f"walk.events[{i}].path must list at least two of {sorted(places)}")
            continue
        if route[0] != here:
            report.error(path, f"walk.events[{i}].path starts at '{route[0]}' but the request is at '{here}'")
        for a, b in zip(route, route[1:]):
            if a == b or not allowed(a, b):
                report.error(path, f"walk.events[{i}].path: there is no way from '{a}' to '{b}' in the picture")
        here = route[-1]
        seen.update(route)
    if not HARNESS_COMPONENTS <= seen:
        report.error(path, f"walk.events never reach: {sorted(HARNESS_COMPONENTS - seen)}")
    if here != "you":
        report.error(path, "walk.events: the request must end back with you before the model-alone event")



def check_loop(report: Report, path: pathlib.Path, data: dict) -> None:
    """Loop session: valid stages and items, and steps that point at real events."""
    scenario = data.get("scenario", {})
    if isinstance(scenario, dict):
        check_keys(report, path, scenario, {"heading": str, "text": str, "facts": list}, "scenario")
        for i, fact in enumerate(scenario.get("facts", [])):
            check_keys(report, path, fact, {"label": str, "value": str}, f"scenario.facts[{i}]")
    items = list(data.get("fixed", []))
    for i, event in enumerate(data.get("session", [])):
        if not isinstance(event, dict) or event.get("stage") not in LOOP_STAGES:
            report.error(path, f"session[{i}].stage must be one of {sorted(LOOP_STAGES)}")
            continue
        if not isinstance(event.get("explain"), str):
            report.error(path, f"session[{i}] is missing 'explain' text")
        if "item" in event:
            items.append(event["item"])
    ids = set()
    for i, item in enumerate(items):
        check_keys(report, path, item, LOOP_ITEM_KEYS, f"item {i}")
        if isinstance(item, dict):
            if item.get("role") not in CONTENT_ROLES:
                report.error(path, f"item {i} has unknown role '{item.get('role')}'")
            ids.add(item.get("id"))
    for i, event in enumerate(data.get("session", [])):
        if isinstance(event, dict) and "stale" in event and event["stale"] not in ids:
            report.error(path, f"session[{i}].stale points to unknown item '{event['stale']}'")
    count = len(data.get("session", []))
    for i, step in enumerate(data.get("steps", [])):
        target = step.get("state", {}).get("session_step") if isinstance(step, dict) else None
        if not isinstance(target, int) or not 0 <= target < count:
            report.error(path, f"steps[{i}].state.session_step must index the session (0 to {count - 1})")
    check_keys(report, path, data.get("predict"), {"question": str, "choices": list, "reveal": str}, "predict")


def find_links(obj: object) -> list[str]:
    """Values of keys ending in 'link' or named 'page', anywhere in the JSON."""
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, str) and (key.endswith("link") or key == "page"):
                found.append(value)
            else:
                found.extend(find_links(value))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(find_links(item))
    return found


# 2 and 5. HTML references and accessibility ---------------------------------


class PageParser(HTMLParser):
    """Collects references, and checks img/svg/button labelling."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[tuple[int, str]] = []
        self.problems: list[tuple[int, str]] = []
        self.ids: set[str] = set()
        self.labelledby: list[tuple[int, str]] = []
        self._button: dict | None = None
        self._svg_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if "id" in a:
            self.ids.add(a["id"])

        for key in ("href", "src"):
            if key in a and tag not in {"svg"} and self._svg_depth == 0:
                self.refs.append((line, a[key]))

        if tag == "img" and "alt" not in a:
            self.problems.append((line, "<img> has no alt attribute"))

        if tag == "svg":
            if self._svg_depth == 0:
                decorative = a.get("aria-hidden") == "true"
                labelled = a.get("role") == "img" and (a.get("aria-label") or a.get("aria-labelledby"))
                if not (decorative or labelled):
                    self.problems.append((line, '<svg> needs role="img" with an accessible name, or aria-hidden="true"'))
                if a.get("aria-labelledby"):
                    self.labelledby.append((line, a["aria-labelledby"]))
            self._svg_depth += 1

        if tag == "button":
            self._button = {"line": line, "label": a.get("aria-label", "").strip(), "text": ""}

    def handle_endtag(self, tag: str) -> None:
        if tag == "svg" and self._svg_depth:
            self._svg_depth -= 1
        if tag == "button" and self._button is not None:
            if not (self._button["label"] or self._button["text"].strip()):
                self.problems.append((self._button["line"], "<button> has no text label"))
            self._button = None

    def handle_data(self, data: str) -> None:
        if self._button is not None and self._svg_depth == 0:
            self._button["text"] += data


def check_html(report: Report) -> None:
    for path in site_files({".html"}):
        parser = PageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        for line, ref in parser.refs:
            if is_relative_reference(ref) and not resolve(path, ref).exists():
                report.error(path, f"line {line}: broken reference '{ref}'")
            if ref.startswith("/") and not ref.startswith("//"):
                report.error(path, f"line {line}: root-absolute path '{ref}' breaks subpath hosting")
        for line, problem in parser.problems:
            report.error(path, f"line {line}: {problem}")
        for line, ids in parser.labelledby:
            for ref_id in ids.split():
                if ref_id not in parser.ids:
                    report.error(path, f"line {line}: aria-labelledby points to missing id '{ref_id}'")


# 3. Absolute URLs ------------------------------------------------------------


def check_urls(report: Report) -> None:
    for path in site_files({".html", ".css", ".js", ".json"}):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for url in URL_RE.findall(line):
                if url.rstrip(".,;") not in ALLOWED_URLS:
                    report.error(path, f"line {number}: absolute URL not allowed offline: {url}")


# 4. Emoji and banned words ---------------------------------------------------


def is_pictographic(char: str) -> bool:
    code = ord(char)
    return any(lo <= code <= hi for lo, hi in PICTOGRAPHIC_RANGES)


def check_characters(report: Report) -> None:
    for path in site_files(TEXT_SUFFIXES):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            bad = sorted({f"U+{ord(c):04X}" for c in line if is_pictographic(c)})
            if bad:
                report.error(path, f"line {number}: pictographic characters {', '.join(bad)}")
            if BANNED_WORD_RE.search(line):
                report.error(path, f"line {number}: uses the word 'beginner'")


# 6. JS imports ----------------------------------------------------------------


def check_imports(report: Report) -> None:
    sources: list[tuple[pathlib.Path, str]] = []
    for path in site_files({".js"}):
        sources.append((path, path.read_text(encoding="utf-8")))
    # Inline module scripts in HTML import relative to the page.
    for path in site_files({".html"}):
        sources.append((path, path.read_text(encoding="utf-8")))

    for path, source in sources:
        for match in IMPORT_RE.finditer(source):
            spec = match.group(1) or match.group(2)
            if spec.startswith((".", "/")) and not resolve(path, spec).is_file():
                line = source.count("\n", 0, match.start()) + 1
                report.error(path, f"line {line}: import target not found '{spec}'")


# 7. Drawn diagrams -------------------------------------------------------------


def source_key(source: str) -> str:
    """FNV-1a, 32 bits. doc.js and build_diagrams.cjs use the same."""
    h = 0x811C9DC5
    for byte in source.encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def check_diagrams(report: Report) -> None:
    """Every Mermaid block in the course has a drawing, and no drawing is left over."""
    course = SITE_ROOT.parent / "course"
    if not course.is_dir():
        report.warn("course", "no course folder beside the site; diagrams not checked")
        return
    folder = SITE_ROOT / "assets" / "diagrams"
    drawn = {path.stem: path for path in folder.glob("*.svg")}
    wanted = set()
    for path in sorted(course.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"^```mermaid\n(.*?)\n```$", text, re.MULTILINE | re.DOTALL):
            key = source_key(match.group(1))
            wanted.add(key)
            if key not in drawn:
                line = text.count("\n", 0, match.start()) + 1
                report.error(path, f"line {line}: diagram has no drawing {key}.svg; run tools/build_diagrams.cjs")
    for key, path in sorted(drawn.items()):
        if key not in wanted:
            report.error(path, "no diagram in the course uses this drawing; run tools/build_diagrams.cjs")
        text = path.read_text(encoding="utf-8")
        if "<script" in text or any(url.rstrip(".,;") not in ALLOWED_URLS for url in URL_RE.findall(text)):
            report.error(path, "drawing contains a script or an absolute URL")


# Main --------------------------------------------------------------------------


def main() -> int:
    report = Report()
    checks = [
        ("content JSON", check_content),
        ("stated findings", check_finding_slots),
        ("HTML references and accessibility", check_html),
        ("absolute URLs", check_urls),
        ("characters and wording", check_characters),
        ("JS imports", check_imports),
        ("course diagrams", check_diagrams),
    ]
    for name, check in checks:
        before = len(report.errors)
        check(report)
        status = "ok" if len(report.errors) == before else f"{len(report.errors) - before} problem(s)"
        print(f"  {name:<36} {status}")

    for warning in report.warnings:
        print(f"WARN  {warning}")
    for error in report.errors:
        print(f"FAIL  {error}")

    if report.errors:
        print(f"\ncheck.py: {len(report.errors)} problem(s) found.")
        return 1
    print(f"\ncheck.py: all checks passed ({len(report.warnings)} warning(s)).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
