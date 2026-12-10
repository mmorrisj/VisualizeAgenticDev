"""The recorded demonstration behind the site's "Checking the answer" page (BUILD_SPEC section 6.10):
ten checks on the six practice reports, on the synthetic pack and the mock reviewer."""

import copy
import importlib.util
import json
import pathlib

import pytest

from promptlab.verify import SYNTHETIC_DIR
from promptlab.verify.demo import compose, pack_sha256, record_demo
from promptlab.verify.reports import load_key, load_reports
from promptlab.verify.score import score

PRACTICE = [f"r{i:02d}" for i in range(1, 7)]
SITE_TOOLS = pathlib.Path(__file__).resolve().parents[2] / "harness-site" / "tools"
SITE_CONTENT = SITE_TOOLS.parent / "content" / "verify-results.json"
REGENERATE = ("the site content is out of date. Regenerate it:\n"
              "  cd prompt-lab && python -m promptlab.verify.demo /some/scratch/verify-demo.json\n"
              "  python3 harness-site/tools/import_verify.py --results /some/scratch/verify-demo.json")


def site_tool(name: str):
    spec = importlib.util.spec_from_file_location(f"site_{name}", SITE_TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


importer, checker = site_tool("import_verify"), site_tool("check")
HELD_BACK = importer.report_ids(SYNTHETIC_DIR / "heldback.yaml")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    path = record_demo(tmp_path_factory.mktemp("demo") / "demo.json")
    return json.loads(path.read_text(encoding="utf-8"))


def convert(data, sha=None):
    return importer.convert(copy.deepcopy(data), sha or importer.pack_sha256(), PRACTICE, HELD_BACK, "demo.json")


@pytest.fixture(scope="module")
def content(demo):
    return convert(demo)


def problems(data: dict) -> list[str]:
    report = checker.Report()
    checker.check_verify_results(report, SITE_CONTENT, data)
    return report.errors


def test_record_demo_shape(demo):
    assert demo["kind"] == "verify-demo" and demo["reviewer"] == {"kind": "mock", "id": "mock-new"}
    assert [r["id"] for r in demo["reports"]] == PRACTICE == [r["id"] for r in demo["results"]]
    assert demo["pack"] == {"sha256": pack_sha256(), "synthetic": True, "report_set": "practice"}
    groups = [c["group"] for c in demo["checks"]]
    assert (groups.count("runs"), groups.count("reads"), groups.count("blunt")) == (7, 1, 2)
    for result in demo["results"]:
        assert [c["check"] for c in result["checks"]] == [c["id"] for c in demo["checks"]]
        assert sum(c["queries"] for c in result["checks"]) <= demo["budget"]["queries"]


def test_no_held_back_report_is_recorded(demo):
    assert HELD_BACK and not set(HELD_BACK) & set(PRACTICE)
    text = json.dumps(demo)
    held = load_reports(SYNTHETIC_DIR / "heldback.yaml")
    assert not any(report.sql in text or report.writeup in text for report in held)


def test_the_named_verifiers_score_as_the_engine_scores_them(demo):
    key = load_key(SYNTHETIC_DIR / "practice-key.yaml")
    verifiers = demo["verifiers"]
    assert (verifiers["reference"]["correct"], verifiers["reference"]["false_alarms"]) == (6, 0)
    assert verifiers["reading"]["correct"] == verifiers["nothing"]["correct"] == verifiers["everything"]["correct"] == 3
    assert (verifiers["every-join"]["catches"], verifiers["every-join"]["false_alarms"]) == (1, 1)
    assert (verifiers["every-count"]["catches"], verifiers["every-count"]["false_alarms"]) == (1, 2)
    for verifier in verifiers.values():
        again = score(compose(demo["results"], verifier["checks"]), key)
        assert all(again[k] == verifier[k] for k in ("correct", "catches", "false_alarms", "queries_per_report"))


def test_the_story_the_page_tells_is_in_the_recording(demo):
    out = {(r["id"], c["check"]): c for r in demo["results"] for c in r["checks"]}
    assert out["r01", "check_model_review"]["finding"] is None            # reading approves the wrong report
    assert out["r01", "check_number_matches"]["finding"] is None          # its query does give its number
    fan_out = out["r01", "check_join_fan_out"]["finding"]
    assert fan_out["kind"] == "join-fan-out" and "8,353,407" in fan_out["evidence"] and "6,986,818" in fan_out["evidence"]
    assert out["r05", "check_flags_every_join"]["finding"] and out["r05", "check_join_fan_out"]["finding"] is None
    assert out["r05", "check_join_fan_out"]["queries"] > 0                # it ran the test and the number did not move


def test_committed_site_content_matches_the_engine(content):
    committed = json.loads(SITE_CONTENT.read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(content))
    for doc in (fresh, committed):
        doc.pop("created"), doc.pop("source")
    assert fresh == committed, REGENERATE


def test_site_content_holds_no_more_than_the_page_draws(content):
    assert set(content["reports"][0]) == {"id", "question", "datasets", "sql", "value", "writeup", "right", "fault",
                                           "correct_value", "note"}
    assert "verify_sql" not in json.dumps(content) and content["reviewer"] == {"kind": "mock"}
    asks = [u for r in content["results"] for c in r["checks"] for u in c["used"] if u["tool"] == "ask"]
    assert asks == []


def test_import_refuses_what_must_not_be_published(demo):
    with pytest.raises(ValueError, match="not recorded on the committed synthetic practice reports"):
        convert(demo, "0" * 64)
    held = copy.deepcopy(demo)
    held["reports"][0]["id"] = held["results"][0]["id"] = HELD_BACK[0]
    with pytest.raises(ValueError, match=f"held-back reports: {HELD_BACK[0]}"):
        convert(held)
    with pytest.raises(ValueError, match="not a verification demonstration"):
        convert({**demo, "kind": "discovery-demo"})
    short = copy.deepcopy(demo)
    short["results"][0]["checks"].pop()
    with pytest.raises(ValueError, match="exactly once"):
        convert(short)


def test_import_writes_nothing_when_it_refuses(demo, tmp_path, capsys):
    source, out = tmp_path / "other.json", tmp_path / "out.json"
    source.write_text(json.dumps({**demo, "kind": "study"}), encoding="utf-8")
    assert importer.main(["--results", str(source), "--out", str(out)]) == 1
    assert not out.exists() and "not a verification demonstration" in capsys.readouterr().err


def test_the_generated_content_passes_the_site_check(content):
    assert problems(content) == []


@pytest.mark.parametrize("change, message", [
    (lambda d: d["pack"].update(sha256="0" * 64), "not recorded on the committed synthetic practice reports"),
    (lambda d: d["pack"].update(synthetic=False), "only synthetic data may be published"),
    (lambda d: d["reports"][0].update(id=HELD_BACK[0]), "held-back reports are never published"),
    (lambda d: d["reports"][0].update(fault=None), "must have a fault exactly when it is wrong"),
    (lambda d: d["results"][0]["checks"].pop(), "every check must appear exactly once"),
    (lambda d: d["results"][0]["checks"][0].update(queries=9), "queries are counted"),
    (lambda d: d["results"][0]["checks"][2].update(finding=None), "the recorded outcomes give"),
    (lambda d: d["verifiers"]["reference"].update(correct=5), "the recorded outcomes give 6"),
    (lambda d: d["verifiers"]["reading"]["checks"].append("check_made_up"), "names a check that was not recorded"),
    (lambda d: d["reviewer"].update(kind="person"), "reviewer.kind must be"),
])
def test_each_site_check_rule_catches_its_problem(content, change, message):
    data = copy.deepcopy(content)
    change(data)
    assert any(message in problem for problem in problems(data)), message
