"""The recorded demonstration behind the site's "Finding the right data" page (BUILD_SPEC section 6.9):
eight tool designs on the three practice questions, on the synthetic catalogue and the mock model."""

import hashlib
import itertools
import json

import pytest

from promptlab.discovery import SYNTHETIC_DIR
from promptlab.discovery.demo import DESIGN_AXES, demo_designs, record_demo

QUESTIONS = ("p1", "p2", "p3")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    path = record_demo(tmp_path_factory.mktemp("demo") / "demo.json")
    return json.loads(path.read_text(encoding="utf-8"))


def by_pair(data: dict) -> dict:
    return {(s["design"], s["question"]): s for s in data["sessions"]}


def ids_where(data: dict, **want) -> list[str]:
    return [d["id"] for d in data["designs"] if all(d[k] == v for k, v in want.items())]


def test_eight_designs_cover_every_combination():
    described = [d for d, _ in demo_designs()]
    ids = [d["id"] for d in described]
    assert len(ids) == len(set(ids)) == 8
    assert {tuple(d[axis] for axis in DESIGN_AXES) for d in described} == set(
        itertools.product(("few", "everything"), (True, False), (True, False)))
    assert "few-shown-notes" in ids and "everything-hidden-none" in ids


def test_design_settings_follow_their_description():
    for described, design in demo_designs():
        assert design.name == described["id"]
        assert design.settings.search.list_everything is (described["results"] == "everything")
        assert ("note" in design.settings.search.show) is described["shows_notes"]
        assert ("note" in design.settings.describe.show) is described["shows_notes"]
        assert bool(design.notes) is described["has_notes"]


def test_record_demo_shape(demo):
    assert demo["kind"] == "discovery-demo"
    assert demo["agent"] == {"kind": "mock", "id": "mock-new", "display": "Mock (good with any prompt)"}
    assert [q["id"] for q in demo["questions"]] == list(QUESTIONS)
    assert all("verify_sql" not in q and "mock" not in q for q in demo["questions"])
    assert len(demo["designs"]) == 8 and len(demo["sessions"]) == 24
    assert set(by_pair(demo)) == {(d["id"], q) for d in demo["designs"] for q in QUESTIONS}
    catalogue = (SYNTHETIC_DIR / "catalog.yaml").read_bytes()
    assert demo["catalogue"] == {"sha256": hashlib.sha256(catalogue).hexdigest(), "datasets": 200}
    assert demo["limits"] == {"max_requests": 25, "max_input_tokens": 60000,
                              "max_result_chars": 8000, "max_query_rows": 50}


def test_each_session_carries_what_the_site_needs(demo):
    for session in demo["sessions"]:
        record = session["session"]
        assert record["per_request"] and record["messages"] and "call_log" in record
        assert set(record["per_request"][0]["split"]) == {"fixed", "conversation", "tool_results"}
        assert "correct" in session["check_details"] and session["requests"] == len(record["per_request"])


def test_recorded_outcomes_match_the_engine(demo):
    s = by_pair(demo)
    # The reference design: few results, each with its note.
    assert all(s["few-shown-notes", q]["check_details"]["correct"] for q in QUESTIONS)
    # No notes: finished, within budget, and in the trap.
    trapped = s["few-shown-none", "p2"]
    assert trapped["status"] == "ok" and trapped["stop"] == "finished"
    assert trapped["check_details"]["trap"]["dataset"] == "orders_export_full"
    # Notes the search does not show change nothing.
    assert s["few-hidden-notes", "p2"]["check_details"]["correct"] is False
    assert s["few-hidden-notes", "p2"]["check_details"]["trap"] == trapped["check_details"]["trap"]
    # Returning everything stops at the input limit, whatever else is set.
    for design in ids_where(demo, results="everything"):
        for q in QUESTIONS:
            assert s[design, q]["status"] == "hit_limit", (design, q)
    # The straightforward question has no trap to avoid.
    assert all(s[design, "p1"]["check_details"]["correct"] for design in ids_where(demo, results="few"))


def test_record_demo_is_repeatable(demo, tmp_path):
    again = json.loads(record_demo(tmp_path / "again.json").read_text(encoding="utf-8"))

    def strip_times(doc):
        doc.pop("created")
        for session in doc["sessions"]:
            session.pop("latency_s")
            for request in session["session"]["per_request"]:
                request.pop("latency_s", None)
        return doc

    assert strip_times(again) == strip_times(json.loads(json.dumps(demo)))
