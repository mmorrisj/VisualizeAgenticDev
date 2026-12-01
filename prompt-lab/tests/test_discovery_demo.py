"""The recorded demonstration behind the site's "Finding the right data" page (BUILD_SPEC section 6.9):
eight tool designs on the three practice questions, on the synthetic catalogue and the mock model."""

import copy
import hashlib
import importlib.util
import itertools
import json
import pathlib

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


# --- the site's import and its checks (harness-site/tools, standard library only) ------------

SITE_TOOLS = pathlib.Path(__file__).resolve().parents[2] / "harness-site" / "tools"
SITE_CONTENT = SITE_TOOLS.parent / "content" / "discovery-results.json"
REGENERATE = ("the site content is out of date. Regenerate it:\n"
              "  cd prompt-lab && python -m promptlab.discovery.demo /some/scratch/demo.json\n"
              "  python3 harness-site/tools/import_discovery.py --results /some/scratch/demo.json")


def site_tool(name: str):
    spec = importlib.util.spec_from_file_location(f"site_{name}", SITE_TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


importer, checker = site_tool("import_discovery"), site_tool("check")


@pytest.fixture(scope="module")
def content(demo):
    return importer.convert(copy.deepcopy(demo), importer.catalogue_sha256(), "demo.json")


def problems(data: dict) -> list[str]:
    report = checker.Report()
    checker.check_discovery_results(report, SITE_CONTENT, data)
    return report.errors


def test_committed_site_content_matches_the_engine(content):
    committed = json.loads(SITE_CONTENT.read_text(encoding="utf-8"))
    fresh = copy.deepcopy(content)
    for doc in (fresh, committed):
        doc.pop("created"), doc.pop("source")
    assert fresh == committed, REGENERATE


def test_import_refuses_another_catalogue(demo):
    with pytest.raises(ValueError, match="synthetic catalogue"):
        importer.convert(copy.deepcopy(demo), "0" * 64)


def test_import_refuses_held_back_questions(demo):
    held = copy.deepcopy(demo)
    held["questions"][0]["id"] = "h1"
    with pytest.raises(ValueError, match="h1"):
        importer.convert(held, importer.catalogue_sha256())


def test_import_refuses_other_kinds_of_file(demo):
    with pytest.raises(ValueError, match="not a discovery demonstration"):
        importer.convert({**copy.deepcopy(demo), "kind": "study"}, importer.catalogue_sha256())


def test_import_refuses_a_missing_session(demo):
    short = copy.deepcopy(demo)
    short["sessions"].pop()
    with pytest.raises(ValueError, match="exactly one session"):
        importer.convert(short, importer.catalogue_sha256())


def test_import_writes_nothing_when_it_refuses(demo, tmp_path, capsys):
    source, out = tmp_path / "study.json", tmp_path / "out.json"
    source.write_text(json.dumps({**demo, "kind": "study"}), encoding="utf-8")
    assert importer.main(["--results", str(source), "--out", str(out)]) == 1
    assert not out.exists() and "not a discovery demonstration" in capsys.readouterr().err


def test_outcomes_are_classified(content):
    out = by_pair(content)
    assert out["few-shown-notes", "p2"]["outcome"] == "correct" and out["few-shown-notes", "p2"]["answer"] == "114"
    assert out["few-shown-none", "p2"]["outcome"] == "trap" and out["few-shown-none", "p2"]["answer"] == "125"
    stopped = out["everything-shown-none", "p2"]
    assert stopped["outcome"] == "limit" and stopped["answer"] is None
    assert stopped["limit_hit"] == "60000 input tokens" and stopped["final_message"] == ""
    assert {q["id"]: q["answer"] for q in content["questions"]}["p2"] == 114
    assert {q["id"]: q["trap"] for q in content["questions"]}["p1"] is None


def test_request_parts_add_up_to_what_the_limit_counted(content, demo):
    recorded = by_pair(demo)
    for session in content["sessions"]:
        for request in session["per_request"]:
            assert request["fixed"] + request["conversation"] + request["tool_results"] == request["total"]
        assert session["tokens_basis"] == "reported"
        counted = recorded[session["design"], session["question"]]["session"]["limits"]["input_tokens_counted"]
        assert session["input_tokens"] == counted
    # A session that stopped at the input limit went over it; one that finished stayed under.
    limit = content["limits"]["max_input_tokens"]
    assert all((s["input_tokens"] > limit) == (s["outcome"] == "limit") for s in content["sessions"])


def test_excerpt_shows_the_note_only_when_the_design_shows_it(content):
    out = by_pair(content)
    first = out["few-shown-notes", "p2"]["calls"][0]
    assert first["tool"] == "search_catalog" and "Use sls_ord_hdr instead" in first["excerpt"]
    assert "note:" not in out["few-hidden-notes", "p2"]["calls"][0]["excerpt"]
    assert "note:" not in out["few-shown-none", "p2"]["calls"][0]["excerpt"]


def test_a_search_that_returns_everything_is_cut(content):
    search = by_pair(content)["everything-shown-none", "p2"]["calls"][0]
    assert search["cut"] is True and search["removed_chars"] > 0
    assert search["result_chars"] == content["limits"]["max_result_chars"]
    assert 5 < search["results_listed"] < content["catalogue"]["datasets"]      # most of the catalogue never arrived
    few = by_pair(content)["few-shown-notes", "p2"]["calls"][0]
    assert few["cut"] is False and few["removed_chars"] is None and few["results_listed"] <= 5


def test_the_generated_content_passes_the_site_check(content):
    assert problems(content) == []


def broken(content, change) -> list[str]:
    data = copy.deepcopy(content)
    change(data)
    return problems(data)


@pytest.mark.parametrize("change, message", [
    (lambda d: d["catalogue"].update(sha256="0" * 64), "not recorded on the committed synthetic catalogue"),
    (lambda d: d["catalogue"].update(synthetic=False), "only synthetic data may be published"),
    (lambda d: d["questions"][0].update(id="h1"), "held-back questions are never published"),
    (lambda d: d["sessions"][0]["per_request"][0].update(total=1), "parts sum to"),
    (lambda d: d["sessions"][0].update(input_tokens=1), "input_tokens is not the sum"),
    (lambda d: d["sessions"][0]["split"].update(fixed=1), "split.fixed is not the sum"),
    (lambda d: d["sessions"].pop(), "no session for design"),
    (lambda d: d["sessions"].append(d["sessions"][0]), "more than one session"),
    (lambda d: d["sessions"][-1].update(answer="7"), "cannot have an answer"),
    (lambda d: d["sessions"][0].update(queried=["orders_archive"]), "did not query an acceptable set"),
    (lambda d: d["sessions"][0].update(largest_result_chars=1), "largest_result_chars is not"),
    (lambda d: d["sessions"][0]["calls"][0].update(result_chars=9001), "larger than the 8000 character limit"),
    (lambda d: d["sessions"][0].update(outcome="lucky"), "unknown outcome"),
    (lambda d: d["sessions"][0].update(requests=99), "says 99 requests"),
])
def test_each_site_check_rule_catches_its_problem(content, change, message):
    assert any(message in problem for problem in broken(content, change)), message
