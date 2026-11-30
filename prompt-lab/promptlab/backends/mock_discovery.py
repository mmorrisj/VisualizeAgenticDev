"""A scripted agent for the dataset discovery challenge (docs/DATASET_DISCOVERY_SPEC.md).

It reads tool results, so a team's design changes what it does, but it is a
script and its results are labelled synthetic. Each question's `mock` block
says which searches it tries and which datasets it is choosing between.

mock_quality "high" (a careful agent that can still be misled):
1. runs the question's searches;
2. if a result was cut for size, it cannot rely on the ranking, so it inspects
   the listed datasets one by one. With a design that returns everything, that
   uses up the session's token limit;
3. otherwise, for each thing it needs, it looks at the top five results. It
   takes the right dataset when that result carries a team note, because a
   note is what lets an agent tell two look-alikes apart. Without a note it
   takes whichever of the right dataset and the trap ranks first;
4. for a question nothing answers, it uses the look-alike dataset unless a
   note explains what that dataset really is;
5. it inspects what it chose, runs one query, and answers in the required form.

mock_quality "low": takes the first search result and counts its rows.
"""

from __future__ import annotations

import re
import time

from ..config import ModelConfig
from ..tokens import NOT_REPORTED, Usage, estimate_tokens
from .base import Request, Response

TOP = 5
RESULT = re.compile(r"^\[(\d+)\] (\S+)\n((?:    .*\n?)*)", re.M)


def _transcript(messages: list) -> list[tuple[str, dict, str, bool]]:
    """(tool, input, result text, failed) for every finished tool call, in order."""
    calls, results = {}, {}
    order = []
    for msg in messages:
        if not isinstance(msg["content"], list):
            continue
        for block in msg["content"]:
            if block.get("type") == "tool_use":
                calls[block["id"]] = (block["name"], block["input"])
                order.append(block["id"])
            elif block.get("type") == "tool_result":
                results[block["tool_use_id"]] = (block["content"], bool(block.get("is_error")))
    return [(*calls[i], *results[i]) for i in order if i in results]


def _listed(text: str) -> list[tuple[str, bool]]:
    """(dataset name, whether its entry shows a note) for each search result, in rank order."""
    return [(m.group(2), "    note:" in m.group(3)) for m in RESULT.finditer(text)]


def _value(text: str) -> str:
    lines = [line for line in text.splitlines() if line and not line.startswith("(")]
    cell = lines[-1].split("\t")[0] if len(lines) >= 2 else ""
    return cell[:-2] if cell.endswith(".0") else cell


def _step(question: dict, quality: str | None, done: list) -> tuple:
    """("tool", name, input, say) or ("final", text)."""
    plan = question["mock"]
    searches = [d for d in done if d[0] == "search_catalog"]
    described = [d[1].get("name") for d in done if d[0] == "describe_dataset"]
    queries = [d for d in done if d[0] == "run_query"]

    def final(datasets, answer):
        return ("final", f"I checked the catalogue and the data.\n\nDATASETS: {', '.join(datasets) or 'none'}\nANSWER: {answer}")

    if len(searches) < (1 if quality != "high" else len(plan["queries"])):
        return ("tool", "search_catalog", {"query": plan["queries"][len(searches)]}, "Searching the catalogue.")

    if quality != "high":
        listed = _listed(searches[0][2])
        if not listed:
            return final([], "cannot be answered")
        if not queries:
            return ("tool", "run_query", {"sql": f'SELECT COUNT(*) FROM "{listed[0][0]}"'}, "Counting rows.")
        return final([listed[0][0]], _value(queries[-1][2]) or "0")

    if any("[cut:" in s[2] for s in searches):
        # The list is too long to rank by eye: inspect what it shows, one dataset at a time.
        names = [name for s in searches for name, _ in _listed(s[2])]
        remaining = [n for n in dict.fromkeys(names) if n not in described]
        if remaining:
            return ("tool", "describe_dataset", {"name": remaining[0]}, f"Looking at {remaining[0]}.")
        return final([], "cannot be answered")

    chosen, trapped, missing = [], False, False
    for slot in plan["slots"]:
        top = _listed(searches[slot["query"]][2])[:TOP]
        names = [n for n, _ in top]
        noted = {n for n, has_note in top if has_note}
        right, trap = slot.get("right"), slot.get("trap")
        if right is None:                       # nothing answers this; is the look-alike explained?
            if trap in names and trap not in noted:
                chosen.append(trap)
                trapped = True
            continue
        if right in noted:
            chosen.append(right)
        else:
            first = next((n for n in names if n in (right, trap)), None)
            if first is None:
                missing = True
            else:
                chosen.append(first)
                trapped = trapped or first == trap
    if missing:
        return final([], "cannot be answered")
    if not chosen:
        return final([], "cannot be answered")
    for name in chosen:
        if name not in described:
            return ("tool", "describe_dataset", {"name": name}, f"Checking {name}.")
    if not queries:
        sql = plan["trap_sql"] if trapped else question["verify_sql"]
        return ("tool", "run_query", {"sql": sql}, "Running the query.")
    if queries[-1][3]:
        return final([], "cannot be answered")
    return final(chosen, _value(queries[-1][2]) or "0")


def respond(request: Request, model: ModelConfig) -> Response:
    start = time.perf_counter()
    done = _transcript(request.messages)
    step = _step(request.meta["question"], model.mock_quality, done)
    if step[0] == "final":
        content = [{"type": "text", "text": step[1]}]
    else:
        _, name, inp, say = step
        content = [{"type": "text", "text": say},
                   {"type": "tool_use", "id": f"mock_{len(done)}", "name": name, "input": inp}]
    usage = Usage(input=estimate_tokens({"system": request.system, "tools": request.tools, "messages": request.messages}),
                  output=estimate_tokens(content), reasoning=NOT_REPORTED, cache_read=0, cache_write=0, synthetic=True)
    return Response(text="".join(b["text"] for b in content if b["type"] == "text"), usage=usage,
                    stop="tool_use" if content[-1]["type"] == "tool_use" else "end",
                    latency_s=time.perf_counter() - start, served_model=f"mock:{model.id}", content=content)
