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

def test_tables_of_a_query_without_running_it(db):
    assert db.tables("SELECT COUNT(*) FROM sls_ord_hdr o JOIN cust_dim c ON c.cust_id = o.cust_id") == ["cust_dim", "sls_ord_hdr"]
    for sql in ("DELETE FROM fin_refunds", "SELECT name FROM sqlite_master"):
        with pytest.raises(QueryRefused):
            db.tables(sql)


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


# === Phase D2: team folders, tools.py, the kit, team scores, the log reader, the commands ==================

import json  # noqa: E402
import shutil  # noqa: E402

from promptlab import cli  # noqa: E402
from promptlab.discovery.kit import load_kit, profile_for, run_team  # noqa: E402
from promptlab.discovery.score import format_log, format_score, rank_key, score_team  # noqa: E402


@pytest.fixture()
def kit_dir(tmp_path):
    """A private copy of discovery/, so team folders never touch the repository."""
    target = tmp_path / "discovery"
    shutil.copytree(DISCOVERY_DIR, target, ignore=shutil.ignore_patterns("__pycache__"))
    return target


@pytest.fixture()
def kit(kit_dir):
    return load_kit(kit_dir / "config.yaml")


def write_team(kit, name, tools="", notes="", code=None):
    folder = kit.new_team(name)
    if tools:
        (folder / "tools.yaml").write_text(tools)
    if notes:
        (folder / "notes.yaml").write_text(notes)
    if code is not None:
        (folder / "tools.py").write_text(code)
    return folder


# --- a team's folder -------------------------------------------------------------------------------------

def test_new_team_starts_from_the_starter_and_checks_clean(kit):
    folder = kit.new_team("red-team")
    assert sorted(p.name for p in folder.iterdir()) == ["notes.yaml", "tools.py.example", "tools.yaml"]
    design = kit.design("red-team")
    assert design.notes == {} and design.hooks == {} and design.settings == ToolSettings()
    kit.check(design)
    for bad in ("baseline", "_x", "has space", "../up"):
        with pytest.raises(DesignError):
            kit.new_team(bad)
    with pytest.raises(DesignError, match="already exists"):
        kit.new_team("red-team")


def test_the_starter_example_tools_py_is_valid(kit):
    folder = kit.new_team("pythonists")
    (folder / "tools.py.example").rename(folder / "tools.py")
    design = kit.design("pythonists")
    assert sorted(design.hooks) == ["format_describe", "format_query", "format_search", "rank"]
    box = kit.check(design)
    assert "sls_ord_hdr" not in box.search_catalog({"query": "orders"})          # no notes yet: the trap ranks
    assert box.run_query({"sql": "SELECT COUNT(*) AS n FROM cust_dim"}) == "n\n300"


def test_design_problems_are_reported_in_words(kit):
    cases = {
        "a": dict(tools="query: {max_rows: 500}"),
        "b": dict(tools="sample: {enabled: true}"),
        "c": dict(notes="no_such_table: hello"),
        "d": dict(tools="search: {show: [everything]}"),
        "e": dict(notes="- a list\n- not a mapping"),
        "f": dict(code="def rank(:\n"),
        "g": dict(tools="search: [unclosed"),
    }
    expected = {"a": "the limit is 50", "b": "turned off for this course", "c": "not in the catalogue",
                "d": r"tools.yaml: search.show.0: Input should be", "e": "must map dataset names",
                "f": "could not be loaded", "g": "tools.yaml is not valid YAML at line"}
    for name, files in cases.items():
        write_team(kit, name, **files)
        with pytest.raises(DesignError, match=expected[name]):
            kit.check(kit.design(name))
    with pytest.raises(DesignError, match="no design folder"):
        kit.design("nobody")


def test_fingerprint_changes_with_any_file(kit):
    folder = write_team(kit, "fp")
    first = kit.design("fp").fingerprint
    assert first and first == kit.design("fp").fingerprint
    (folder / "notes.yaml").write_text("cust_dim: Customers.")
    second = kit.design("fp").fingerprint
    (folder / "tools.py").write_text("def rank(query, datasets):\n    return []\n")
    assert len({first, second, kit.design("fp").fingerprint}) == 3


# --- tools.py stays inside the limits ----------------------------------------------------------------------

def test_rank_hook_replaces_ranking_but_not_the_result_cap(kit):
    write_team(kit, "ranker", tools="search: {max_results: 2}", code=(
        "def rank(query, datasets):\n"
        "    return ['cust_dim', 'CUST_DIM', 'not_a_dataset', 'sls_ord_hdr', 'fin_refunds']\n"))
    out = kit.check(kit.design("ranker")).search_catalog({"query": "anything"})
    assert [line.split()[1] for line in out.splitlines() if line.startswith("[")] == ["cust_dim", "sls_ord_hdr"]


def test_format_hooks_cannot_exceed_the_limits(kit):
    write_team(kit, "loud", tools="query: {max_rows: 50}", code=(
        "def format_search(results):\n    return 'x' * 100000\n"
        "def format_query(columns, rows, truncated):\n    return f'{len(rows)} rows, truncated={truncated}'\n"))
    box = kit.check(kit.design("loud"))
    out = box.search_catalog({"query": "orders"})
    assert len(out) <= 8000 and "[cut:" in out
    assert box.run_query({"sql": "SELECT * FROM sls_ord_hdr"}) == "50 rows, truncated=True"   # never more than the cap
    with pytest.raises(ValueError, match="only read queries"):
        box.run_query({"sql": "DELETE FROM sls_ord_hdr"})


def test_a_broken_hook_is_a_failed_tool_call_not_a_crash(kit, models, store):
    write_team(kit, "buggy", code="def format_search(results):\n    return results[99]['name']\n")
    design = kit.design("buggy")
    with pytest.raises(ValueError, match="tools.py failed in format_search: IndexError"):
        kit.check(design).search_catalog({"query": "orders"})
    run = run_team(kit, "buggy", "practice", models["mock-new"], store, repeats=1)[0]
    assert run.status == "ok" and run.session["tool_calls_failed"] >= 1 and not run.check_details["correct"]


# --- running and scoring a team ---------------------------------------------------------------------------------

def test_team_score_for_the_reference_design(kit, models, store):
    runs = run_team(kit, "reference", "heldback", models["mock-new"], store)
    score = score_team("reference", "heldback", kit.questions("heldback"), runs)
    assert (score["correct"], score["sessions"], score["sessions_expected"]) == (10, 10, 10)
    assert score["tokens_per_correct"] == round(score["tokens_total"] / 10) and score["one_design"]
    assert score["hit_limit"] == 0 and score["synthetic"] and [q["correct"] for q in score["questions"]] == [2] * 5
    assert "correct sessions     10 of 10" in format_score(score)


def test_running_again_replaces_the_teams_earlier_runs(kit, models, store):
    folder = write_team(kit, "iter")
    run_team(kit, "iter", "practice", models["mock-new"], store)
    first = score_team("iter", "practice", kit.questions("practice"), store.runs(profile=profile_for("practice"), variant="iter"))
    assert first["correct"] == 2 and first["questions"][1]["traps"] == ["orders_export_full"]
    shutil.copy(kit.root / "reference" / "notes.yaml", folder / "notes.yaml")
    run_team(kit, "iter", "practice", models["mock-new"], store)
    runs = store.runs(profile=profile_for("practice"), variant="iter")
    second = score_team("iter", "practice", kit.questions("practice"), runs)
    assert len(runs) == 6 and second["correct"] == 6 and second["one_design"]
    assert rank_key(second) < rank_key(first)


def test_score_ranks_correct_first_then_cost_and_flags_mixed_designs(kit, models, store):
    for team in ("baseline", "reference"):
        run_team(kit, team, "practice", models["mock-new"], store, repeats=1)
    write_team(kit, "plain")
    run_team(kit, "plain", "practice", models["mock-new"], store, repeats=1)
    questions = kit.questions("practice")
    scores = {t: score_team(t, "practice", questions, store.runs(profile=profile_for("practice"), variant=t))
              for t in ("baseline", "reference", "plain")}
    assert sorted(scores, key=lambda t: rank_key(scores[t])) == ["reference", "plain", "baseline"]
    assert scores["baseline"]["hit_limit"] == 3 and scores["baseline"]["tokens_per_correct"] is None
    mixed = store.runs(profile=profile_for("practice"), variant="reference") + \
        store.runs(profile=profile_for("practice"), variant="plain")
    assert not score_team("x", "practice", questions, mixed)["one_design"]
    assert "WARNING: the design changed" in format_score(score_team("x", "practice", questions, mixed))


def test_held_back_questions_that_are_not_here_yet_say_so(kit):
    (kit.root / "synthetic" / "heldback.yaml").unlink()
    with pytest.raises(DesignError, match="not on this machine yet"):
        kit.questions("heldback")
    with pytest.raises(DesignError, match="no question set"):
        kit.questions("finals")


def test_log_reader_shows_calls_sizes_and_verdict_but_not_the_answer(kit, models, store):
    write_team(kit, "plain")
    runs = run_team(kit, "plain", "practice", models["mock-new"], store, repeats=1)
    p2 = next(r for r in runs if r.task == "discovery:p2")
    text = format_log(p2)
    assert ' 1. search_catalog {"query": "orders placed 2026"}' in text and "characters returned" in text
    assert "datasets queried: orders_export_full" in text and "verdict: wrong: fell into a trap" in text
    assert "114" not in text                                        # the expected value is never printed
    assert "[1] orders_export_full" in format_log(p2, show_results=True)


# --- the commands -------------------------------------------------------------------------------------------

def test_commands_end_to_end(kit_dir, tmp_path, capsys):
    base = ["--config", str(kit_dir / "config.yaml"), "--db", f"sqlite:///{tmp_path / 'cli.db'}"]

    def run(*args):
        code = cli.main(["discovery", *args, *base])
        return code, capsys.readouterr().out

    assert run("new", "--team", "blue")[0] == 0
    assert "blue: ok. 0 notes" in run("check", "--team", "blue")[1]
    assert run("score", "--team", "blue")[0] == 1                       # nothing has run yet
    code, out = run("run", "--team", "blue")
    assert code == 0 and "correct sessions     2 of 6" in out and "fell into a trap" in out
    shutil.copy(kit_dir / "reference" / "notes.yaml", kit_dir / "teams" / "blue" / "notes.yaml")
    assert "blue: ok. 14 notes" in run("check", "--team", "blue")[1]
    out_file = tmp_path / "blue.json"
    code, out = run("run", "--team", "blue", "--questions", "heldback", "--out", str(out_file))
    assert code == 0 and "correct sessions     10 of 10" in out
    saved = json.loads(out_file.read_text())
    assert saved["kind"] == "discovery-score" and saved["team"] == "blue" and saved["correct"] == 10
    code, out = run("log", "--team", "blue", "--questions", "heldback", "--question", "h5")
    assert code == 0 and "ANSWER: cannot be answered" in out and "verdict: correct" in out
    assert run("log", "--team", "blue", "--question", "zz")[0] == 1
    code, out = run("baseline")
    assert code == 0 and out.count("hit limit") >= 6 and "hit a limit          6" in out

    (kit_dir / "teams" / "blue" / "tools.yaml").write_text("query: {max_rows: 9999}")
    code, out = run("run", "--team", "blue")
    assert code == 2 and "design problem" in out and "the limit is 50" in out
    assert run("check", "--team", "ghost")[0] == 2


# === Phase D3: the leaderboard, the doctor, catalogue export, PostgreSQL ------------------------------------

import os  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

import promptlab.harness_adapter as adapter  # noqa: E402
from promptlab.app import create_app  # noqa: E402
from promptlab.app.settings import Settings  # noqa: E402
from promptlab.discovery.database_postgres import plan_relations  # noqa: E402
from promptlab.discovery.doctor import run_checks  # noqa: E402
from promptlab.discovery.export import export_catalog  # noqa: E402
from promptlab.discovery.score import SubmittedScore, leaderboard  # noqa: E402


def test_mini_harness_loads_safely_from_parallel_sessions(monkeypatch):
    """Sessions start in parallel. Loading used to race on a temporary module and crash one of them."""
    monkeypatch.setattr(adapter, "_MINI_HARNESS", None)
    barrier, errors, loaded = threading.Barrier(8), [], []

    def load():
        try:
            barrier.wait(timeout=10)
            loaded.append(adapter.load_mini_harness())
        except Exception as err:  # noqa: BLE001
            errors.append(err)

    threads = [threading.Thread(target=load) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and len({id(m) for m in loaded}) == 1 and "backends" not in sys.modules


def test_the_databases_own_catalogue_cannot_be_read(db):
    """Otherwise an agent could list every table with SQL and a team's search design would not matter."""
    for sql in ("SELECT name FROM sqlite_master", "SELECT COUNT(*) FROM sqlite_schema",
                "SELECT c.cust_id FROM cust_dim c WHERE EXISTS (SELECT 1 FROM sqlite_master)"):
        with pytest.raises(QueryRefused, match="own catalogue"):
            db.query(sql, 5)


# --- the doctor ------------------------------------------------------------------------------------------------

def test_doctor_passes_on_the_synthetic_setup(kit):
    checks = run_checks(kit)
    assert len(checks) >= 20 and all(c.ok for c in checks), [c for c in checks if not c.ok]
    names = " | ".join(c.name for c in checks)
    for expected in ("deletes are refused", "own catalogue cannot be read", "stopped by the time limit",
                     "stop at 50 rows", "h3: the verification query still gives the recorded answer"):
        assert expected in names


def test_doctor_finds_what_an_instructor_needs_to_know(kit_dir):
    import yaml
    catalog = yaml.safe_load((kit_dir / "synthetic" / "catalog.yaml").read_text())
    catalog["datasets"].append({"name": "renamed_last_week", "columns": [{"name": "id", "type": "INTEGER"}]})
    next(d for d in catalog["datasets"] if d["name"] == "helpdesk_legacy")["blocked"] = True
    (kit_dir / "synthetic" / "catalog.yaml").write_text(yaml.safe_dump(catalog))
    questions = yaml.safe_load((kit_dir / "synthetic" / "practice.yaml").read_text())
    questions["questions"][0]["answer"] = 7.0                       # the data "changed" since it was recorded
    questions["questions"][1]["datasets"] = [["orders_export_full"]]  # the wrong dataset recorded as right
    (kit_dir / "synthetic" / "practice.yaml").write_text(yaml.safe_dump(questions))
    (kit_dir / "synthetic" / "heldback.yaml").unlink()

    failed = {c.name: c.detail for c in run_checks(load_kit(kit_dir / "config.yaml")) if not c.ok}
    assert "renamed_last_week" in failed["all 200 datasets in the catalogue can be queried"]
    assert "changed since the answer was recorded" in failed["p1: the verification query still gives the recorded answer"]
    assert "sls_ord_hdr" in failed["p2: the query reads an acceptable set of datasets"]
    assert "not on this machine yet" in failed["heldback questions are available"]
    assert len(failed) == 4
    passed = [c.name for c in run_checks(load_kit(kit_dir / "config.yaml")) if c.ok]
    assert "blocked dataset helpdesk_legacy is refused" in passed


# --- catalogue export -----------------------------------------------------------------------------------------

def test_export_catalog_from_database_metadata(world):
    exported = export_catalog(f"sqlite:///{world[1]}", counts=True)
    assert exported.names() == world[0].catalog.names()
    orders = exported.get("sls_ord_hdr")
    assert orders.rows == 900 and [c.name for c in orders.columns][:2] == ["ord_id", "cust_id"]
    assert orders.description == "" and not orders.blocked           # descriptions and blocking are added by hand


def test_plan_relations_reads_nested_plans():
    plan = [{"Plan": {"Node Type": "Hash Join", "Plans": [
        {"Node Type": "Seq Scan", "Relation Name": "orders", "Schema": "public"},
        {"Node Type": "Hash", "Plans": [{"Node Type": "Index Scan", "Relation Name": "pg_class", "Schema": "pg_catalog"},
                                        {"Node Type": "Seq Scan", "Relation Name": "orders", "Schema": "public"}]}]}}]
    assert plan_relations(plan) == [("public", "orders"), ("pg_catalog", "pg_class")]
    assert plan_relations('[{"Plan": {"Node Type": "Result"}}]') == []


# --- the leaderboard ------------------------------------------------------------------------------------------

def score_doc(team, correct, cost, **extra):
    return {"format": 1, "kind": "discovery-score", "team": team, "question_set": "heldback", "sessions": 10,
            "sessions_expected": 10, "correct": correct, "tokens_per_correct": cost,
            "questions": [{"id": "h1", "kind": "straightforward", "sessions": 2, "correct": 2, "traps": []}], **extra}


@pytest.fixture()
def board(tmp_path):
    settings = Settings(db_url=f"sqlite:///{tmp_path / 'app.db'}", class_profile="class-mock", judge="mock-judge",
                        byot_models=["mock-old", "mock-new"], inline_jobs=True, collector=True)
    with TestClient(create_app(settings)) as client:
        yield client


def test_leaderboard_ranks_and_shares_places():
    rows = leaderboard([score_doc("c", 6, 900), score_doc("a", 8, 5000), score_doc("b", 8, 3000),
                        score_doc("d", 6, 900), score_doc("e", 0, None)])
    assert [(r["team"], r["place"]) for r in rows] == [("b", 1), ("a", 2), ("c", 3), ("d", 3), ("e", 5)]


def test_submitted_scores_carry_counts_and_names_only():
    doc = score_doc("blue", 7, 4000, design_fingerprints=["abc"], tokens_total=28000)
    doc["questions"][0]["outcomes"] = ["fell into a trap: SELECT secret FROM payroll"]
    kept = SubmittedScore.model_validate(doc).model_dump()
    assert "outcomes" not in kept["questions"][0] and "design_fingerprints" not in kept and "secret" not in str(kept)
    for bad in ({**doc, "team": "<script>"}, {**doc, "kind": "class"}, {**doc, "correct": -1}, {**doc, "team": "x" * 65}):
        with pytest.raises(ValueError):
            SubmittedScore.model_validate(bad)


def test_leaderboard_page(board):
    assert "No team has submitted" in board.get("/discovery").text
    for doc in (score_doc("blue", 6, 4000), score_doc("red", 9, 7000), score_doc("blue", 9, 5000),
                {**score_doc("green", 3, 100), "question_set": "practice"}):
        assert board.post("/discovery/submit", json=doc).status_code == 200
    page = board.get("/discovery").text
    assert page.index(">blue") < page.index(">red") and "9 of 10" in page and "6 of 10" not in page   # blue's newest wins
    assert "green" not in page and "green" in board.get("/discovery?questions=practice").text
    assert board.post("/discovery/submit", json={"kind": "discovery-score"}).status_code == 400
    assert board.post("/discovery/submit", content=b"nope", headers={"content-type": "application/json"}).status_code == 400
    assert "0 results files so far" in board.get("/projector").text   # scores do not leak into the class chart


def test_leaderboard_is_off_without_the_collector(tmp_path):
    settings = Settings(db_url=f"sqlite:///{tmp_path / 'app.db'}", class_profile="class-mock", inline_jobs=True)
    with TestClient(create_app(settings)) as client:
        assert client.get("/discovery").status_code == 404
        assert client.post("/discovery/submit", json=score_doc("a", 1, 1)).status_code == 404


def test_a_whole_mock_session_from_baseline_to_leaderboard(kit_dir, tmp_path, board, monkeypatch, capsys):
    """Spec section 7 on the mock model: the baseline, three teams, the scored run, the leaderboard."""
    import httpx

    def post(url, json=None, timeout=None):
        response = board.post("/" + url.split("/", 3)[3], json=json)      # the same path, on the test app
        return httpx.Response(response.status_code, request=httpx.Request("POST", url), json=response.json())

    monkeypatch.setattr(httpx, "post", post)
    base = ["--config", str(kit_dir / "config.yaml"), "--db", f"sqlite:///{tmp_path / 'room.db'}"]

    def run(*args):
        code = cli.main(["discovery", *args, *base])
        return code, capsys.readouterr().out

    assert run("doctor")[0] == 0
    assert "hit a limit          6" in run("baseline")[1]
    for team in ("notes-team", "settings-team", "untouched"):
        assert run("new", "--team", team)[0] == 0
    shutil.copy(kit_dir / "reference" / "notes.yaml", kit_dir / "teams" / "notes-team" / "notes.yaml")
    (kit_dir / "teams" / "settings-team" / "tools.yaml").write_text(
        "search: {max_results: 3, show: [description, rows, columns]}\nquery: {max_rows: 5}\n")
    for team in ("notes-team", "settings-team", "untouched", "baseline"):
        assert run("run", "--team", team, "--questions", "heldback")[0] == 0
        code, out = run("submit", "--team", team, "--questions", "heldback", "--to", "http://instructor:8000")
        assert code == 0 and f"submitted {team}" in out
    assert run("submit", "--team", "untouched", "--questions", "heldback")[0] == 2      # no address given

    page = board.get("/discovery").text
    order = sorted(("notes-team", "settings-team", "untouched", "baseline"), key=lambda t: page.index(f">{t}"))
    assert order[0] == "notes-team" and order[-1] == "baseline"       # notes win; settings alone do not (E2)
    assert "10 of 10" in page and "customers_billing" in page and "mock model" in page


# --- PostgreSQL: runs when a test server is given -----------------------------------------------------------------

POSTGRES = os.environ.get("DISCOVERY_TEST_POSTGRES_URL", "")
needs_postgres = pytest.mark.skipif(not POSTGRES, reason="set DISCOVERY_TEST_POSTGRES_URL (an admin URL) to run")


@pytest.fixture(scope="module")
def pg_reader(world):
    """The synthetic tables in PostgreSQL, and the URL of a role that can only read them."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    admin = POSTGRES.replace("postgresql://", "postgresql+psycopg://", 1)
    synthetic.load_into(admin, world[0])
    engine = create_engine(admin)
    with engine.begin() as conn:
        conn.execute(text("DROP OWNED BY discovery_reader")) if conn.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = 'discovery_reader'")).scalar() else None
        conn.execute(text("DROP ROLE IF EXISTS discovery_reader"))
        conn.execute(text("CREATE ROLE discovery_reader LOGIN PASSWORD 'reader'"))
        conn.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA public TO discovery_reader"))
        conn.execute(text("REVOKE ALL ON customers_2023_snapshot FROM discovery_reader"))
    engine.dispose()
    return make_url(admin).set(username="discovery_reader", password="reader").render_as_string(hide_password=False)


@needs_postgres
def test_postgres_limits(world, pg_reader):
    from promptlab.discovery.database_postgres import PostgresDatabase
    db = PostgresDatabase(pg_reader, blocked={"customers_billing"}, timeout_s=1)
    assert db.role_problems() == []
    for q in world[0].practice + world[0].heldback:
        if q.answer is not None:
            assert float(db.query(q.verify_sql, 1).rows[0][0]) == q.answer
    assert db.query(world[0].practice[2].verify_sql, 1).tables == ["cust_dim", "sls_ord_hdr"]
    assert db.tables(world[0].practice[2].verify_sql) == ["cust_dim", "sls_ord_hdr"]      # from the plan alone
    with pytest.raises(QueryRefused, match="may not be queried"):
        db.tables("SELECT COUNT(*) FROM customers_billing")
    capped = db.query("SELECT * FROM sls_ord_hdr", 50)
    assert len(capped.rows) == 50 and capped.truncated
    refused = {
        "DELETE FROM fin_refunds WHERE 1 = 0": "may only read",
        "INSERT INTO fin_refunds VALUES (1, 1, 1, 'x') RETURNING 1": "may only read",
        "CREATE TABLE x (a int)": "SQL error",
        "SELECT 1; SELECT 2": "one statement",
        "SELECT pg_sleep(5)": "ran longer than",
        "SELECT COUNT(*) FROM customers_billing": "may not be queried",
        "WITH x AS (SELECT * FROM customers_billing) SELECT COUNT(*) FROM x": "may not be queried",
        "SELECT COUNT(*) FROM cust_dim c JOIN customers_billing b ON b.customer_id = c.cust_id": "may not be queried",
        "SELECT COUNT(*) FROM customers_2023_snapshot": "may only read",       # no grant: the role is the boundary
        "SELECT table_name FROM information_schema.tables": "own catalogue",
        "SELECT relname FROM pg_class": "own catalogue",
        "SELECT set_config('transaction_read_only', 'off', true)": "SQL error",
        "SELECT nope FROM cust_dim": "SQL error",
    }
    for sql, message in refused.items():
        with pytest.raises(QueryRefused, match=message):
            db.query(sql, 10)
    assert float(db.query("SELECT COUNT(*) FROM fin_refunds", 1).rows[0][0]) == 180     # nothing was changed


@needs_postgres
def test_postgres_superuser_is_reported(world, pg_reader):
    from promptlab.discovery.database_postgres import PostgresDatabase
    problems = PostgresDatabase(POSTGRES).role_problems()
    assert any("superuser" in p for p in problems)


@needs_postgres
def test_postgres_end_to_end(kit_dir, pg_reader, models, store, monkeypatch):
    import yaml
    config = yaml.safe_load((kit_dir / "config.yaml").read_text())
    config["database"] = {"kind": "postgres", "schema": "public"}
    (kit_dir / "config.yaml").write_text(yaml.safe_dump(config))
    monkeypatch.delenv("DISCOVERY_DATABASE_URL", raising=False)
    with pytest.raises(DesignError, match="set DISCOVERY_DATABASE_URL"):
        load_kit(kit_dir / "config.yaml").database
    monkeypatch.setenv("DISCOVERY_DATABASE_URL", pg_reader)
    kit = load_kit(kit_dir / "config.yaml")
    failed = [c for c in run_checks(kit) if not c.ok]
    assert [c.name for c in failed] == ["all 200 datasets in the catalogue can be queried"]   # the one with no grant
    assert "customers_2023_snapshot" in failed[0].detail
    runs = run_team(kit, "reference", "heldback", models["mock-new"], store)
    assert len(runs) == 10 and all(r.check_details["correct"] for r in runs)
    exported = export_catalog(pg_reader.replace("postgresql://", "postgresql+psycopg://", 1), "public")
    # The export lists what exists, whether or not this role may read it.
    assert exported.names() == kit.catalog.names()


# --- Held-back questions from the instructor's folder, outside the repository ---------------------

def test_heldback_questions_come_from_the_instructors_folder_when_set(kit, tmp_path, monkeypatch):
    from promptlab.discovery.doctor import heldback_source
    demo = kit.questions("heldback")
    assert heldback_source("discovery", "questions").ok                     # the demo set: allowed, and said so
    folder = tmp_path / "instructor"
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(folder))
    with pytest.raises(DesignError, match="PROMPTLAB_HELDBACK_DIR"):
        kit.questions("heldback")                                           # set, but nothing there yet
    (folder / "discovery").mkdir(parents=True)
    import yaml
    data = yaml.safe_load((SYNTHETIC_DIR / "heldback.yaml").read_text())
    data["questions"] = data["questions"][:2]                               # a different set from the demo one
    (folder / "discovery" / "heldback.yaml").write_text(yaml.safe_dump(data))
    assert [q.id for q in kit.questions("heldback")] == [q.id for q in demo[:2]]
    assert len(kit.questions("practice")) == 3                              # practice still comes from the kit
    source = heldback_source("discovery", "questions")
    assert source.ok and "PROMPTLAB_HELDBACK_DIR" in source.name


def test_synth_writes_heldback_questions_only_to_the_instructors_folder(tmp_path, monkeypatch, capsys):
    from promptlab import cli
    from promptlab.discovery import synthetic as synth_module
    committed = (SYNTHETIC_DIR / "heldback.yaml").read_bytes()
    written = []
    monkeypatch.setattr(synth_module, "write_files", lambda folder, synthetic=None, *, heldback_folder=None:
                        written.append((folder, heldback_folder)) or [])
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(tmp_path / "instructor"))
    assert cli.main(["discovery", "synth"]) == 0
    assert written == [(SYNTHETIC_DIR, (tmp_path / "instructor" / "discovery").resolve())]
    assert "public demonstration set" in capsys.readouterr().out
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(DISCOVERY_DIR / "instructor"))
    assert cli.main(["discovery", "synth"]) == 2                            # never inside the repository
    assert len(written) == 1 and not (DISCOVERY_DIR / "instructor").exists()
    assert (SYNTHETIC_DIR / "heldback.yaml").read_bytes() == committed


def test_write_files_puts_heldback_questions_in_the_given_folder(world, tmp_path):
    paths = synthetic.write_files(tmp_path / "kit", world[0], heldback_folder=tmp_path / "instructor")
    assert sorted(p.relative_to(tmp_path).as_posix() for p in paths) == [
        "instructor/heldback.yaml", "kit/catalog.yaml", "kit/practice.yaml"]
    assert (tmp_path / "instructor" / "heldback.yaml").read_text() == (SYNTHETIC_DIR / "heldback.yaml").read_text()
