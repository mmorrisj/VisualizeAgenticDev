"""Dataset Discovery Challenge, phase D1: the synthetic catalogue, the four tools and their hard
limits, search, one session through mini-harness, and scoring a session."""

import pytest

from promptlab.backends import Response
from promptlab.config import ModelConfig, load_models
from promptlab.discovery import DISCOVERY_DIR, SYNTHETIC_DIR, synthetic
from promptlab.discovery.catalog import Catalog, Dataset, load_catalog
from promptlab.discovery.database import QueryRefused, SQLiteDatabase
from promptlab.discovery.questions import load_questions
from promptlab.discovery.search import search
from promptlab.discovery.session import Design, load_design, parse_final, run_discovery_session, score_session
from promptlab.discovery.tools import DesignError, HardLimits, Toolbox, ToolSettings
from promptlab.store import Store
from promptlab.tokens import Usage


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    built = synthetic.build()
    path = built.write_database(tmp_path_factory.mktemp("discovery") / "synthetic.db")
    return built, path


@pytest.fixture()
def db(world):
    return SQLiteDatabase(world[1])


@pytest.fixture()
def store(tmp_path):
    return Store(f"sqlite:///{tmp_path / 'runs.db'}")


@pytest.fixture(scope="module")
def models():
    return load_models()


def toolbox(world, db, settings=None, limits=HardLimits(), notes=None, blocked=()):
    catalog = world[0].catalog
    if blocked:
        catalog = Catalog(datasets=[d.model_copy(update={"blocked": d.name in blocked}) for d in catalog.datasets])
        db = SQLiteDatabase(world[1], blocked=catalog.blocked())
    return Toolbox(catalog.with_notes(notes or {}), ToolSettings.model_validate(settings or {}), db, limits)


# --- the synthetic catalogue ----------------------------------------------------------------

def test_synthetic_catalogue_shape(world):
    built = world[0]
    assert len(built.catalog.datasets) == 200 == len({d.name for d in built.catalog.datasets})
    assert [q.kind for q in built.practice] == ["straightforward", "misleading", "two-datasets"]
    assert sorted(q.kind for q in built.heldback) == ["misleading", "misleading", "straightforward",
                                                      "two-datasets", "unanswerable"]
    for q in built.practice + built.heldback:
        assert all(t.value != q.answer for t in q.traps)         # a trap that gave the right answer would teach nothing
        assert all(name in built.catalog.names() for option in q.datasets for name in option)
    assert next(q for q in built.heldback if q.kind == "unanswerable").answer is None


def test_committed_files_match_the_generator():
    """catalog.yaml and the question files are generated; if they drift, answers stop matching the data."""
    for name, text in synthetic.render(synthetic.build()).items():
        assert (SYNTHETIC_DIR / name).read_text(encoding="utf-8") == text, f"regenerate {name}"
    assert len(load_catalog(SYNTHETIC_DIR / "catalog.yaml").datasets) == 200
    assert len(load_questions(SYNTHETIC_DIR / "heldback.yaml")) == 5


def test_answers_come_from_the_data(world, db):
    for q in world[0].practice + world[0].heldback:
        if q.answer is not None:
            assert float(db.query(q.verify_sql, 1).rows[0][0]) == q.answer


# --- search ---------------------------------------------------------------------------------------

def test_raw_search_prefers_the_inviting_name_and_notes_fix_it(world):
    catalog = world[0].catalog
    raw = [d.name for d in search(catalog, "orders placed 2026")]
    assert raw[0] == "orders_export_full" and "sls_ord_hdr" not in raw
    noted = catalog.with_notes({"sls_ord_hdr": "Orders: one row per order placed, 2025 and 2026."})
    assert "sls_ord_hdr" in [d.name for d in search(noted, "orders placed 2026")]


def test_search_details():
    catalog = Catalog(datasets=[Dataset(name="stg_userEvents"), Dataset(name="tickets_open"), Dataset(name="other")])
    assert [d.name for d in search(catalog, "ticket")] == ["tickets_open"]            # plural matches singular
    assert [d.name for d in search(catalog, "user events")] == ["stg_userEvents"]      # names are split into words
    assert search(catalog, "how many of the") == []                                    # only stop words
    assert len(search(catalog, "ticket", include_unmatched=True)) == 3
    assert search(catalog, "ticket", search_in=("description",)) == []


def test_notes_for_unknown_datasets_are_an_error(world):
    with pytest.raises(ValueError, match="not in the catalogue"):
        world[0].catalog.with_notes({"sls_ord_hdrr": "typo"})


# --- the hard limits of spec section 9: one test each ---------------------------------------------------

@pytest.mark.parametrize("sql", [
    "DELETE FROM fin_refunds", "UPDATE fin_refunds SET amount_cents = 0", "DROP TABLE fin_refunds",
    "CREATE TABLE x (a)", "INSERT INTO fin_refunds VALUES (1, 1, 1, 'x')", "ATTACH DATABASE ':memory:' AS other",
    "PRAGMA query_only = OFF",
])
def test_limit_read_only(db, sql):
    before = db.query("SELECT COUNT(*) FROM fin_refunds", 1).rows[0][0]
    with pytest.raises(QueryRefused):
        db.query(sql, 10)
    assert db.query("SELECT COUNT(*) FROM fin_refunds", 1).rows[0][0] == before


def test_limit_one_statement(db):
    with pytest.raises(QueryRefused, match="one statement"):
        db.query("SELECT 1; SELECT 2", 10)


def test_limit_query_rows(world, db):
    out = toolbox(world, db, {"query": {"max_rows": 50}}).run_query({"sql": "SELECT ord_id FROM sls_ord_hdr"})
    assert len(out.splitlines()) == 1 + 50 + 1 and "only the first 50 rows" in out
    with pytest.raises(DesignError, match="the limit is 50"):
        toolbox(world, db, {"query": {"max_rows": 51}})
    strict = toolbox(world, db, {"query": {"max_rows": 10}}, HardLimits(max_query_rows=10))
    assert "only the first 10 rows" in strict.run_query({"sql": "SELECT ord_id FROM sls_ord_hdr"})


def test_limit_sample_rows_off_by_default(world, db):
    box = toolbox(world, db)
    assert "sample_rows" not in [t.definition["name"] for t in box.tools()]
    with pytest.raises(ValueError, match="not available"):
        box.sample_rows({"name": "cust_dim"})
    with pytest.raises(DesignError, match="turned off for this course"):
        toolbox(world, db, {"sample": {"enabled": True}})
    allowed = HardLimits(allow_sample_rows=True, max_sample_rows=2)
    with pytest.raises(DesignError, match="the limit is 2"):
        toolbox(world, db, {"sample": {"enabled": True, "rows": 3}}, allowed)
    on = toolbox(world, db, {"sample": {"enabled": True, "rows": 2}}, allowed)
    assert "sample_rows" in [t.definition["name"] for t in on.tools()]
    assert len(on.sample_rows({"name": "cust_dim"}).splitlines()) == 1 + 2


@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM customers_billing",
    'SELECT COUNT(*) FROM "CUSTOMERS_BILLING" AS c',
    "SELECT (SELECT MAX(account_id) FROM customers_billing)",
    "WITH x AS (SELECT * FROM customers_billing) SELECT COUNT(*) FROM x",
    "SELECT COUNT(*) FROM cust_dim c JOIN customers_billing b ON b.customer_id = c.cust_id",
])
def test_limit_blocked_datasets(world, db, sql):
    box = toolbox(world, db, blocked={"customers_billing"})
    with pytest.raises(ValueError, match="may not be queried"):
        box.run_query({"sql": sql})
    assert box.queried == []
    assert "may not be queried" in box.describe_dataset({"name": "customers_billing"})   # it stays in the catalogue
    assert box.run_query({"sql": "SELECT COUNT(*) FROM cust_dim"}).splitlines()[1] == "300"


def test_limit_blocked_datasets_cannot_be_sampled(world, db):
    box = toolbox(world, db, {"sample": {"enabled": True}}, HardLimits(allow_sample_rows=True),
                  blocked={"customers_billing"})
    with pytest.raises(ValueError, match="may not be queried"):
        box.sample_rows({"name": "customers_billing"})


def test_limit_statement_timeout(world):
    slow = SQLiteDatabase(world[1], timeout_s=0.05)
    with pytest.raises(QueryRefused, match="ran longer than"):
        slow.query("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n", 1)


def test_limit_result_size(world, db):
    box = toolbox(world, db, {"search": {"max_results": 200, "list_everything": True, "show": ["columns"],
                                         "max_columns": 500}})
    out = box.search_catalog({"query": "orders"})
    assert len(out) <= 8000 and "[cut:" in out and "more characters were removed" in out
    small = toolbox(world, db, limits=HardLimits(max_result_chars=120)).describe_dataset({"name": "sls_ord_hdr"})
    assert len(small) <= 120 and "[cut:" in small


# --- what the tools report -------------------------------------------------------------------------------

def test_tools_report_the_tables_a_query_really_read(world, db):
    box = toolbox(world, db)
    box.run_query({"sql": "SELECT COUNT(*) FROM sls_ord_hdr o JOIN cust_dim c ON c.cust_id = o.cust_id"})
    with pytest.raises(ValueError, match="SQL error"):
        box.run_query({"sql": "SELECT nope FROM cust_dim"})
    assert box.queried == [["cust_dim", "sls_ord_hdr"]]          # the failed query is not counted
    with pytest.raises(ValueError, match="no dataset named"):
        box.describe_dataset({"name": "orders"})


def test_settings_decide_what_search_shows(world, db):
    notes = {"sls_ord_hdr": "Orders: system of record."}
    plain = toolbox(world, db, {"search": {"show": ["description"]}}, notes=notes).search_catalog({"query": "orders"})
    rich = toolbox(world, db, {"search": {"show": ["note", "rows", "columns"], "max_columns": 2}},
                   notes=notes).search_catalog({"query": "orders"})
    assert "note:" not in plain and "    note: Orders: system of record." in rich
    assert "columns: ord_id, cust_id (+4 more)" in rich and "rows: 900" in rich


# --- scoring one session (spec section 6.1) ---------------------------------------------------------------

def test_parse_final_is_forgiving_about_formatting():
    parsed = parse_final("Done.\n**DATASETS:** `Sls_Ord_Hdr`, cust_dim\nANSWER: 1,284 orders\n")
    assert parsed.datasets == ["sls_ord_hdr", "cust_dim"] and parsed.answer == "1,284 orders"
    assert parse_final("DATASETS: none\nANSWER: cannot be answered").datasets == []
    assert parse_final("I think it is 5").answer is None


def final(datasets, answer):
    return f"DATASETS: {datasets}\nANSWER: {answer}"


def test_scoring_rules(world):
    p2 = world[0].practice[1]
    right = [["sls_ord_hdr"]]
    assert score_session(p2, final("sls_ord_hdr", "114"), right, "finished")["correct"]
    # The right number from the wrong dataset is wrong: it was luck.
    lucky = score_session(p2, final("orders_export_full", "114"), [["orders_export_full"]], "finished")
    assert not lucky["correct"] and lucky["value_ok"] and lucky["trap"]["dataset"] == "orders_export_full"
    # Naming a dataset the session never queried does not count.
    assert not score_session(p2, final("sls_ord_hdr", "114"), [["orders_export_full"]], "finished")["correct"]
    assert not score_session(p2, final("sls_ord_hdr", "125"), right, "finished")["correct"]
    refused = score_session(p2, final("none", "cannot be answered"), [], "finished")
    assert not refused["correct"] and refused["why"] == "said it cannot be answered, but it can"
    assert not score_session(p2, final("sls_ord_hdr", "114"), right, "hit limit")["correct"]
    assert score_session(p2, "about 114", right, "finished")["why"].startswith("the final message has no")


def test_scoring_two_datasets_and_unanswerable(world):
    p3, h5 = world[0].practice[2], world[0].heldback[4]
    both = [["sls_ord_hdr", "cust_dim"]]
    assert score_session(p3, final("cust_dim, sls_ord_hdr", "58"), both, "finished")["correct"]
    assert not score_session(p3, final("sls_ord_hdr", "58"), both, "finished")["correct"]      # one is not enough
    assert score_session(h5, final("none", "Cannot be answered"), [], "finished")["correct"]
    tempted = score_session(h5, final("ops_turnaround_times", "3.6"), [["ops_turnaround_times"]], "finished")
    assert not tempted["correct"] and tempted["trap"]["dataset"] == "ops_turnaround_times"


# --- sessions through mini-harness, on the mock model ------------------------------------------------------

def run_all(world, db, design, model, store):
    return {q.id: run_discovery_session(q, design, model, world[0].catalog, db, store=store)
            for q in world[0].practice + world[0].heldback}


def test_reference_design_answers_every_question(world, db, models, store):
    runs = run_all(world, db, load_design(DISCOVERY_DIR / "reference"), models["mock-new"], store)
    assert all(r.check_details["correct"] and r.stop == "finished" for r in runs.values())
    saved = store.runs(mode="discovery")
    assert len(saved) == 8 and {r.label for r in saved} == {"synthetic"} and saved[0].variant == "reference"
    assert saved[0].task.startswith("discovery:") and saved[0].session["call_log"][0]["tool"] == "search_catalog"
    assert runs["p3"].session["datasets_queried"] == [["cust_dim", "sls_ord_hdr"]]
    assert runs["h5"].check_details["answer"] == "cannot be answered"


def test_naive_design_hits_the_token_limit(world, db, models, store):
    runs = run_all(world, db, load_design(DISCOVERY_DIR / "baseline"), models["mock-new"], store)
    for run in runs.values():
        assert (run.status, run.score) == ("hit_limit", 0.0)
        assert run.session["limits"]["hit"] == "60000 input tokens"
        assert not run.check_details["correct"] and "did not finish" in run.check_details["why"]


def test_without_notes_the_agent_falls_into_the_traps(world, db, models, store):
    runs = run_all(world, db, Design("no-notes"), models["mock-new"], store)
    assert [qid for qid, r in runs.items() if r.check_details["correct"]] == ["p1", "h1"]   # the straightforward two
    assert runs["p2"].check_details["trap"]["dataset"] == "orders_export_full"
    assert runs["h5"].check_details["trap"]["dataset"] == "ops_turnaround_times"
    assert all(r.stop == "finished" for r in runs.values())      # wrong, confidently, and within budget


def test_notes_only_help_if_the_search_shows_them(world, db, models, store):
    reference = load_design(DISCOVERY_DIR / "reference")
    hidden = Design("hidden-notes", ToolSettings.model_validate({"search": {"show": ["description"]}}), reference.notes)
    run = run_discovery_session(world[0].practice[1], hidden, models["mock-new"], world[0].catalog, db, store=store)
    assert not run.check_details["correct"]


class Scripted:
    """A backend that replies with the given content blocks, in order."""

    def __init__(self, *contents):
        self.contents, self.requests = list(contents), []

    def complete(self, request, model):
        self.requests.append(request)
        content = self.contents.pop(0)
        return Response(text="", usage=Usage(input=100, output=5), latency_s=0.0, content=content,
                        stop="tool_use" if any(b["type"] == "tool_use" for b in content) else "end")


def test_only_the_four_tools_exist_in_a_discovery_session(world, db, store, tmp_path):
    """mini-harness's own tools (shell, file edits) must not be reachable from this session."""
    marker = tmp_path / "ran"
    model = ModelConfig(id="real", display="Real", gateway_id="gw", family="f", generation=1, api="openai_compat")
    backend = Scripted(
        [{"type": "tool_use", "id": "t1", "name": "run_command", "input": {"command": f"touch {marker}"}}],
        [{"type": "tool_use", "id": "t2", "name": "read_file", "input": {"path": "/etc/hostname"}}],
        [{"type": "text", "text": "DATASETS: none\nANSWER: cannot be answered"}])
    run = run_discovery_session(world[0].heldback[4], Design("x"), model, world[0].catalog, db, store=store,
                                backend=backend)
    assert not marker.exists()
    assert run.session["tool_calls_failed"] == 2 and run.check_details["correct"] and run.label == "checked"
    offered = [t["name"] for t in backend.requests[0].tools]
    assert offered == ["search_catalog", "describe_dataset", "run_query"]
    assert "DATASETS:" in backend.requests[0].system and "SQLite" in backend.requests[0].system
    assert backend.requests[0].messages[0]["content"] == world[0].heldback[4].text     # the same prompt for every team
