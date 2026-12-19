"""Verification Challenge, phase V1: the synthetic pack, the check tools and their budgets,
the runner that does not trust team code, and scoring."""

import shutil
import textwrap

import pytest

from promptlab.verify import FAULTS, SYNTHETIC_DIR, VERIFY_DIR, synthetic
from promptlab.verify.kit import SetupError, load_kit
from promptlab.verify.reports import load_key, load_reports
from promptlab.verify.runner import load_checks, run_report, run_reports
from promptlab.verify.score import rank_key, score, verdicts
from promptlab.verify.tools import Budget, BudgetExceeded, CheckTools, QueryError, replace_table
from promptlab import LAB_ROOT


@pytest.fixture(scope="module")
def pack():
    return synthetic.build()


@pytest.fixture()
def kit_dir(tmp_path):
    """A private copy of verify/ beside the discovery catalogue it refers to."""
    shutil.copytree(VERIFY_DIR, tmp_path / "verify", ignore=shutil.ignore_patterns("__pycache__"))
    target = tmp_path / "discovery" / "synthetic"
    target.mkdir(parents=True)
    shutil.copy(LAB_ROOT / "discovery" / "synthetic" / "catalog.yaml", target / "catalog.yaml")
    return tmp_path / "verify"


@pytest.fixture()
def kit(kit_dir):
    return load_kit(kit_dir / "config.yaml")


def write_checks(kit_dir, source, team="t"):
    folder = kit_dir / "teams" / team
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "checks.py").write_text(textwrap.dedent(source))
    return folder / "checks.py"


def tools_for(kit, report, **budget):
    return CheckTools(report, kit.database, kit.catalog, Budget(**budget), lambda prompt: ("VERDICT: right", 100))


# --- the synthetic pack -----------------------------------------------------------------------

def test_pack_shape(pack):
    assert (len(pack.practice), len(pack.heldback)) == (6, 10)
    practice_faults = sorted(k.fault for k in pack.practice_key if not k.right)
    heldback_faults = sorted(k.fault for k in pack.heldback_key if not k.right)
    assert practice_faults == ["duplicate-rows", "join-fan-out", "number-mismatch"]
    assert heldback_faults == ["date-boundary", "dropped-rows", "join-fan-out", "stale-source", "unit-change"]
    assert sum(k.right for k in pack.practice_key) == 3 and sum(k.right for k in pack.heldback_key) == 5
    assert set(practice_faults) | set(heldback_faults) == set(FAULTS)
    ids = [r.id for r in pack.practice + pack.heldback]
    assert ids == [f"r{i:02d}" for i in range(1, 17)]
    for key in (pack.practice_key, pack.heldback_key):                 # position says nothing about the verdict
        pattern = [k.right for k in key]
        assert pattern != sorted(pattern) and pattern != sorted(pattern, reverse=True)


def test_every_fault_changes_the_number_and_right_reports_are_right(pack, kit):
    for report, key in zip(pack.practice + pack.heldback, pack.practice_key + pack.heldback_key):
        correct = float(kit.database.query(key.verify_sql, 1).rows[0][0])
        assert correct == pytest.approx(key.correct_value)
        returned = float(kit.database.query(report.sql, 1).rows[0][0])
        if key.right:
            assert report.value == pytest.approx(correct) and returned == pytest.approx(correct)
        else:
            assert report.value != pytest.approx(correct)
            assert (returned == pytest.approx(correct)) == (key.fault == "number-mismatch")


def test_generation_refuses_a_fault_that_changes_nothing(monkeypatch):
    spec = list(synthetic.SPECS[0])
    spec[3] = spec[4]                                   # the "faulty" query is now the correct one
    monkeypatch.setattr(synthetic, "SPECS", [tuple(spec)] + synthetic.SPECS[1:])
    with pytest.raises(AssertionError, match="does not change the number"):
        synthetic.build()


def test_generation_refuses_a_right_report_that_is_wrong(monkeypatch):
    index = next(i for i, s in enumerate(synthetic.SPECS) if s[5] is None)
    spec = list(synthetic.SPECS[index])
    spec[3] = "SELECT COUNT(*) + 1 FROM sls_ord_hdr"
    monkeypatch.setattr(synthetic, "SPECS", synthetic.SPECS[:index] + [tuple(spec)] + synthetic.SPECS[index + 1:])
    with pytest.raises(AssertionError, match="disagrees with its verification"):
        synthetic.build()


def test_committed_files_match_the_generator():
    for name, text in synthetic.render(synthetic.build()).items():
        assert (SYNTHETIC_DIR / name).read_text(encoding="utf-8") == text, f"regenerate {name}"
    assert len(load_reports(SYNTHETIC_DIR / "heldback.yaml")) == 10
    assert len(load_key(SYNTHETIC_DIR / "heldback-key.yaml")) == 10


def test_reports_do_not_carry_their_answers(pack):
    """A team's file must not give the verdict away."""
    for report in pack.practice + pack.heldback:
        fields = set(report.model_dump())
        assert fields == {"id", "question", "datasets", "sql", "value", "writeup"}
    text = (SYNTHETIC_DIR / "heldback.yaml").read_text()
    for word in ("right", "fault", "correct_value", "verify_sql", *FAULTS):
        assert word not in text, word


def test_the_discovery_catalogue_is_untouched(pack, kit):
    from promptlab.discovery import synthetic as discovery
    base = discovery.build()
    assert len(base.catalog.datasets) == 200 and not base.catalog.names() & pack.catalog.names()
    assert len(kit.catalog.datasets) == 200 + len(pack.tables)


# --- the tools and their budgets: one test per limit -----------------------------------------------

def test_budget_queries(kit, pack):
    tools = tools_for(kit, pack.practice[0], queries=3)
    for _ in range(2):
        tools.query("SELECT 1")
    assert tools.tables("SELECT COUNT(*) FROM cust_dim") == ["cust_dim"]           # counts as a query
    with pytest.raises(BudgetExceeded, match="3 queries are used up"):
        tools.query("SELECT 1")
    with pytest.raises(BudgetExceeded):
        tools.tables("SELECT 1")
    assert tools.usage.queries == 3


def test_budget_query_rows(kit, pack):
    assert len(tools_for(kit, pack.practice[0]).query("SELECT * FROM sls_ord_hdr")) == 50
    assert len(tools_for(kit, pack.practice[0], query_rows=7).query("SELECT * FROM sls_ord_hdr")) == 7


def test_budget_model_calls_tokens_and_size(kit, pack):
    tools = tools_for(kit, pack.practice[0], model_calls=2)
    assert tools.ask("is it right?") == "VERDICT: right" and tools.ask("again?")
    with pytest.raises(BudgetExceeded, match="2 model calls are used up"):
        tools.ask("once more")
    assert (tools.usage.model_calls, tools.usage.model_input_tokens) == (2, 200)

    tight = tools_for(kit, pack.practice[0], model_calls=9, model_input_tokens=150)
    tight.ask("one")
    tight.ask("two")                                       # 100 used: still under 150 before this call
    with pytest.raises(BudgetExceeded, match="input tokens are used up"):
        tight.ask("three")
    with pytest.raises(BudgetExceeded, match="longer than"):
        tools_for(kit, pack.practice[0]).ask("x" * 40_001)


def test_model_can_be_turned_off_for_a_course(kit, pack):
    with pytest.raises(BudgetExceeded, match="not available"):
        tools_for(kit, pack.practice[0], model_calls=0).ask("hello")
    with pytest.raises(BudgetExceeded, match="not available"):
        CheckTools(pack.practice[0], kit.database, kit.catalog).ask("hello")


def test_queries_go_through_the_read_only_guard(kit, pack):
    tools = tools_for(kit, pack.practice[0])
    for sql in ("DELETE FROM fin_refunds", "SELECT name FROM sqlite_master", "SELECT 1; SELECT 2", "SELECT nope FROM cust_dim"):
        with pytest.raises(QueryError):
            tools.query(sql)
    assert tools.usage.queries == 4                        # a refused query still spends budget


def test_replace_table():
    dedup = "SELECT DISTINCT * FROM orders"
    assert replace_table("SELECT COUNT(*) FROM orders WHERE x = 1", "orders", dedup) == \
        f"SELECT COUNT(*) FROM ({dedup}) AS orders WHERE x = 1"
    assert replace_table("SELECT SUM(o.t) FROM orders o JOIN c ON c.id = o.c", "orders", dedup) == \
        f"SELECT SUM(o.t) FROM ({dedup}) AS o JOIN c ON c.id = o.c"
    assert replace_table("SELECT 1 FROM orders AS o", "orders", dedup) == f"SELECT 1 FROM ({dedup}) AS o"
    assert replace_table('SELECT orders.id FROM "orders" JOIN x ON x.id = orders.id', "orders", dedup) == \
        f"SELECT orders.id FROM ({dedup}) AS orders JOIN x ON x.id = orders.id"
    untouched = "SELECT 1 FROM orders_archive, my_orders"
    assert replace_table(untouched, "orders", dedup) == untouched           # other names that contain it


def test_replace_table_makes_a_working_differential_check(kit, pack):
    report = next(r for r, k in zip(pack.practice, pack.practice_key) if k.fault == "duplicate-rows")
    tools = tools_for(kit, report)
    deduped = tools.replace_table(report.sql, "orders_export_full", "SELECT DISTINCT * FROM orders_export_full")
    assert float(tools.query(report.sql)[0][0]) == report.value
    assert float(tools.query(deduped)[0][0]) == 114.0 != report.value


# --- the runner does not trust team code -----------------------------------------------------------

GOOD = """
    def check_number_matches(report, tools):
        rows = tools.query(report.sql)
        if float(rows[0][0]) != float(report.value):
            return tools.finding("number-mismatch", f"the SQL returns {rows[0][0]}, the report says {report.value}")
"""


def test_a_working_check_flags_the_mismatch_and_nothing_else(kit, kit_dir, pack):
    checks = write_checks(kit_dir, GOOD)
    results = run_reports(kit, checks, pack.practice)
    flagged = {r.report_id for r in results if r.verdict == "flag"}
    mismatch = next(k.id for k in pack.practice_key if k.fault == "number-mismatch")
    assert flagged == {mismatch}
    result = next(r for r in results if r.report_id == mismatch)
    assert result.findings[0]["kind"] == "number-mismatch" and result.findings[0]["check"] == "check_number_matches"
    assert result.usage["queries"] == 1 and result.checks_run == ["check_number_matches"] and not result.errors


def test_a_check_that_raises_is_recorded_and_the_next_one_still_runs(kit, kit_dir, pack):
    checks = write_checks(kit_dir, """
        def check_a_broken(report, tools):
            return 1 / 0
        def check_b_bad_sql(report, tools):
            tools.query("SELEKT")
        def check_c_exits(report, tools):
            raise SystemExit(3)
        def check_d_fine(report, tools):
            return "looks odd"
    """)
    result = run_report(kit, checks, pack.practice[0])
    assert result.checks_run == ["check_a_broken", "check_b_bad_sql", "check_c_exits", "check_d_fine"]
    errors = {e["check"]: e["error"] for e in result.errors}
    assert "ZeroDivisionError" in errors["check_a_broken"] and "line 3" in errors["check_a_broken"]
    assert "QueryError" in errors["check_b_bad_sql"] and "SystemExit" in errors["check_c_exits"]
    assert result.verdict == "flag" and result.findings == [
        {"kind": "unspecified", "evidence": "looks odd", "check": "check_d_fine"}]
    assert not result.crashed and not result.timed_out


def test_a_check_that_loops_is_stopped_and_earlier_findings_stand(kit_dir, pack):
    config = kit_dir / "config.yaml"
    config.write_text(config.read_text().replace("wall_seconds: 120", "wall_seconds: 1.5"))
    kit = load_kit(config)
    checks = write_checks(kit_dir, """
        def check_a_quick(report, tools):
            return tools.finding("duplicate-rows", "found before the loop")
        def check_b_forever(report, tools):
            while True:
                pass
        def check_c_never_reached(report, tools):
            return "unreachable"
    """)
    result = run_report(kit, checks, pack.practice[0])
    assert result.timed_out and result.checks_run == ["check_a_quick"] and result.seconds < 10
    assert result.verdict == "flag" and [f["evidence"] for f in result.findings] == ["found before the loop"]


def test_a_check_that_kills_the_process_ends_only_that_report(kit, kit_dir, pack):
    checks = write_checks(kit_dir, """
        import os
        def check_a(report, tools):
            if report.id == "r01":
                os._exit(7)
            return None
    """)
    results = run_reports(kit, checks, pack.practice[:3])
    assert "stopped unexpectedly" in results[0].crashed and results[0].verdict == "pass"
    assert [r.crashed for r in results[1:]] == ["", ""] and all(r.checks_run == ["check_a"] for r in results[1:])


def test_a_check_cannot_carry_state_from_one_report_to_the_next(kit, kit_dir, pack):
    checks = write_checks(kit_dir, """
        SEEN = []
        def check_memory(report, tools):
            SEEN.append(report.id)
            if len(SEEN) > 1:
                return "saw another report"
    """)
    assert all(r.verdict == "pass" for r in run_reports(kit, checks, pack.practice))


def test_budget_errors_reach_the_check_and_can_be_handled(kit_dir, pack):
    config = kit_dir / "config.yaml"
    config.write_text(config.read_text().replace("queries: 20", "queries: 2"))
    kit = load_kit(config)
    checks = write_checks(kit_dir, """
        def check_greedy(report, tools):
            done = 0
            try:
                for _ in range(10):
                    tools.query("SELECT 1")
                    done += 1
            except Exception as err:
                return tools.finding("note", f"{done} queries, then {type(err).__name__}")
        def check_asks_the_model(report, tools):
            if "VERDICT: wrong" in tools.ask("Is this right? " + report.writeup):
                return "the model objected"
    """)
    result = run_report(kit, checks, pack.practice[0])
    assert result.findings[0]["evidence"] == "2 queries, then BudgetExceeded" and len(result.findings) == 1
    assert result.usage == {"queries": 2, "model_calls": 1, "model_input_tokens": result.usage["model_input_tokens"]}
    assert result.usage["model_input_tokens"] > 0 and not result.errors      # the mock reviewer approved


def test_files_that_do_not_load_are_reported_in_words(kit, kit_dir, pack):
    cases = {"def check_x(:\n": "could not be loaded: SyntaxError", "import nope_not_a_module\n": "ModuleNotFoundError",
             "raise SystemExit(1)\n": "SystemExit", "x = 1\n": "defines no checks"}
    for i, (source, message) in enumerate(cases.items()):
        path = write_checks(kit_dir, source, team=f"bad{i}")
        with pytest.raises(SetupError, match=message):
            load_checks(path)
        with pytest.raises(SetupError):
            run_reports(kit, path, pack.practice[:1])
    with pytest.raises(SetupError, match="no checks.py"):
        load_checks(kit_dir / "teams" / "nobody" / "checks.py")


# --- scoring ---------------------------------------------------------------------------------------------

def submitted(pack_key, flag, kinds=None, **extra):
    return [{"id": k.id, "verdict": "flag" if k.id in flag else "pass", "kinds": (kinds or {}).get(k.id, []),
             "queries": 2, "model_input_tokens": 0, **extra} for k in pack_key]


def test_flagging_everything_and_nothing_both_score_half(pack):
    key = {k.id: k for k in pack.heldback_key}
    nothing = score(submitted(pack.heldback_key, set()), key)
    everything = score(submitted(pack.heldback_key, set(key)), key)
    assert (nothing["correct"], nothing["catches"], nothing["false_alarms"]) == (5, 0, 0)
    assert (everything["correct"], everything["catches"], everything["false_alarms"]) == (5, 5, 5)


def test_score_counts_catches_false_alarms_and_named_faults(pack):
    key = {k.id: k for k in pack.heldback_key}
    wrong = [k.id for k in pack.heldback_key if not k.right]
    right = [k.id for k in pack.heldback_key if k.right]
    kinds = {wrong[0]: [key[wrong[0]].fault.replace("-", "_").upper()], wrong[1]: ["something-else"]}
    result = score(submitted(pack.heldback_key, {wrong[0], wrong[1], wrong[2], right[0]}, kinds), key)
    assert (result["correct"], result["catches"], result["false_alarms"], result["named_fault"]) == (7, 3, 1, 1)
    assert result["queries_per_report"] == 2 and len(result["rows"]) == 10
    assert next(r for r in result["rows"] if r["id"] == right[0])["correct"] is False


def test_a_report_with_no_verdict_counts_as_passed(pack):
    key = {k.id: k for k in pack.heldback_key}
    result = score([], key)
    assert result["correct"] == 5 and all(r["missing"] for r in result["rows"])


def test_rank_is_correct_verdicts_then_cost(pack):
    key = {k.id: k for k in pack.heldback_key}
    wrong = {k.id for k in pack.heldback_key if not k.right}
    cheap = score(submitted(pack.heldback_key, wrong), key)
    costly = score(submitted(pack.heldback_key, wrong, queries=15), key)
    worse = score(submitted(pack.heldback_key, set()), key)
    assert sorted([worse, costly, cheap], key=rank_key) == [cheap, costly, worse]
    assert cheap["correct"] == 10


def test_verdicts_for_submission_carry_no_evidence(kit, kit_dir, pack):
    checks = write_checks(kit_dir, """
        def check_leaky(report, tools):
            rows = tools.query("SELECT cust_name FROM cust_dim LIMIT 1")
            return tools.finding("Duplicate Rows", f"saw {rows[0][0]}")
    """)
    out = verdicts(run_reports(kit, checks, pack.practice[:2]))
    assert out[0]["kinds"] == ["duplicate-rows"] and out[0]["verdict"] == "flag" and out[0]["queries"] == 1
    assert "Customer" not in str(out) and "evidence" not in out[0]


# === Phase V2: the starter, the baseline, the reference verifier, the commands ---------------------------

import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

from promptlab import cli  # noqa: E402
from promptlab.verify.reports import Report  # noqa: E402
from promptlab.verify.score import format_explain  # noqa: E402


def run_score(kit, who, report_set):
    results = run_reports(kit, kit.checks_path(who), kit.reports(report_set))
    return results, score(verdicts(results), kit.key(report_set))


def test_the_baseline_reviewer_scores_half(kit):
    """Done-when for V2. On the mock model the reading reviewer approves everything."""
    results, scored = run_score(kit, "baseline", "heldback")
    assert (scored["correct"], scored["catches"], scored["false_alarms"]) == (5, 0, 0)
    assert scored["queries_per_report"] == 0 and all(r.usage["model_calls"] == 1 for r in results)


def test_the_reference_verifier(kit):
    """Done-when for V2: at least eight of ten, with no false alarms."""
    _, practice = run_score(kit, "reference", "practice")
    results, heldback = run_score(kit, "reference", "heldback")
    assert practice["correct"] == 6 and practice["false_alarms"] == 0
    assert heldback["correct"] >= 8 and heldback["false_alarms"] == 0
    assert heldback["named_fault"] == heldback["catches"]              # it flags for the right reason
    assert heldback["check_errors"] == heldback["timed_out"] == heldback["crashed"] == 0
    assert max(r.usage["queries"] for r in results) <= kit.budget.queries
    assert all(r.usage["model_calls"] == 0 for r in results)            # no check asks a model


def test_the_reference_is_not_fitted_to_one_draw_of_the_data(tmp_path):
    """The same checks on a pack generated from another seed: other rows, other numbers, same kinds of fault."""
    import yaml
    root = tmp_path / "verify"
    shutil.copytree(VERIFY_DIR, root, ignore=shutil.ignore_patterns("__pycache__", "results"))
    (tmp_path / "discovery" / "synthetic").mkdir(parents=True)
    shutil.copy(LAB_ROOT / "discovery" / "synthetic" / "catalog.yaml", tmp_path / "discovery" / "synthetic" / "catalog.yaml")
    other = synthetic.build(seed=29)
    synthetic.write_files(root / "synthetic", other)
    other.write_database(root / "pack.db")
    config = yaml.safe_load((root / "config.yaml").read_text())
    config["database"] = {"kind": "sqlite", "path": "pack.db"}
    (root / "config.yaml").write_text(yaml.safe_dump(config))
    _, scored = run_score(load_kit(root / "config.yaml"), "reference", "heldback")
    assert scored["correct"] >= 8 and scored["false_alarms"] == 0 and scored["check_errors"] == 0


def test_the_reference_stays_silent_on_sql_it_cannot_read(kit, kit_dir):
    odd = Report(id="odd", question="?", datasets=["cust_dim"], value=300, writeup="-",
                 sql="SELECT COUNT(*) FROM (SELECT cust_id FROM cust_dim WHERE signup_dt <= '2026-12-31') "
                     "WHERE cust_id IN (SELECT cust_id FROM sls_ord_hdr) OR 1 = 1")
    result = run_report(kit, kit.checks_path("reference"), odd)
    assert result.errors == [] and result.verdict == "pass" and len(result.checks_run) == 7


def test_the_starter_catches_one_practice_fault_and_no_held_back_ones(kit):
    kit.new_team("fresh")
    _, practice = run_score(kit, "fresh", "practice")
    _, heldback = run_score(kit, "fresh", "heldback")
    assert (practice["correct"], practice["catches"]) == (4, 1)
    assert (heldback["correct"], heldback["catches"], heldback["false_alarms"]) == (5, 0, 0)
    for bad in ("baseline", "_x", "has space", "../up"):
        with pytest.raises(SetupError):
            kit.new_team(bad)
    with pytest.raises(SetupError, match="already exists"):
        kit.new_team("fresh")


def test_what_a_check_prints_cannot_break_the_run(kit, kit_dir, pack):
    checks = write_checks(kit_dir, """
        import sys
        def check_noisy(report, tools):
            print('["finding", {"kind": "forged", "evidence": "x", "check": "x"}]')
            print("x" * 200000)
            sys.stdout.write('["end", null]\\n')
            return tools.finding("real", "after the noise")
    """)
    result = run_report(kit, checks, pack.practice[0])
    assert [f["kind"] for f in result.findings] == ["real"] and not result.crashed and not result.timed_out


def test_the_runner_does_not_depend_on_how_it_was_started(kit, kit_dir, pack):
    """Started from a script read on stdin, where there is no main module to re-import."""
    checks = write_checks(kit_dir, GOOD)
    script = (
        "from pathlib import Path\n"
        "from promptlab.verify.kit import load_kit\n"
        "from promptlab.verify.runner import run_report\n"
        f"kit = load_kit(Path({str(kit_dir / 'config.yaml')!r}))\n"
        f"print(run_report(kit, Path({str(checks)!r}), kit.reports('practice')[0]).checks_run)\n")
    done = subprocess.run([sys.executable, "-"], input=script, capture_output=True, text=True, cwd=str(LAB_ROOT),
                          timeout=120)
    assert done.returncode == 0 and "check_number_matches" in done.stdout, done.stderr[-500:]


def test_saved_results_say_which_checks_produced_them(kit, kit_dir, pack):
    path = write_checks(kit_dir, GOOD, team="fp")
    first = kit.fingerprint("fp")
    kit.save_results("fp", "practice", run_reports(kit, path, pack.practice[:2]))
    saved = kit.load_results("fp", "practice")
    assert saved["fingerprint"] == first and len(saved["results"]) == 2 and saved["results"][0]["detail"]
    path.write_text(path.read_text() + "\n# changed\n")
    assert kit.fingerprint("fp") != first
    with pytest.raises(SetupError, match="has not run the heldback reports"):
        kit.load_results("fp", "heldback")


def test_explain_shows_each_checks_queries_and_outcome(kit):
    results = run_reports(kit, kit.checks_path("reference"), kit.reports("heldback"))
    kit.save_results("reference", "heldback", results)
    key = kit.key("heldback")
    wrong = next(r for r in kit.reports("heldback") if key[r.id].fault == "unit-change")
    text = format_explain(kit.load_results("reference", "heldback"), wrong, key[wrong.id])
    assert "check_unit_change" in text and "FINDING [unit-change]" in text and "about 100 times" in text
    assert "query  SELECT SUBSTR(paid_on, 1, 7), AVG(amount) FROM pay_ledger" in text and "-> 9 row(s)" in text
    assert "verdict: flag" in text and "the key: this report is wrong (unit-change)" in text
    assert "the key" not in format_explain(kit.load_results("reference", "heldback"), wrong)   # no key, no verdict given away


def test_commands_end_to_end(kit_dir, capsys):
    base = ["--config", str(kit_dir / "config.yaml")]

    def run(*args):
        code = cli.main(["verify", *args, *base])
        return code, capsys.readouterr().out

    code, out = run("baseline")
    assert code == 0 and "the model approved 3 of the 3 wrong ones" in out and "correct verdicts  3 of 6" in out
    assert run("new", "--team", "blue")[0] == 0
    assert "blue: ok. 2 check(s): check_number_matches, check_model_review" in run("check", "--team", "blue")[1]
    assert run("explain", "--team", "blue", "--report", "r01")[0] == 2            # nothing has run yet
    code, out = run("run", "--team", "blue")
    assert code == 0 and "correct verdicts  4 of 6" in out and "number-mismatch" in out
    code, out = run("explain", "--team", "blue", "--report", "r02")
    assert code == 0 and "check_model_review" in out and "ask " in out
    assert run("explain", "--team", "blue", "--report", "zz")[0] == 1

    shutil.copy(kit_dir / "reference" / "checks.py", kit_dir / "teams" / "blue" / "checks.py")
    code, out = run("run", "--team", "blue", "--reports", "heldback")
    assert code == 0 and "false alarms     0 of 5" in out

    # On a team's machine the held-back key is absent: verdicts, but no score and nothing that reveals it.
    (kit_dir / "synthetic" / "heldback-key.yaml").unlink()
    code, out = run("run", "--team", "blue", "--reports", "heldback")
    assert code == 0 and "No key on this machine" in out and "correct verdicts" not in out
    assert "WRONG" not in out and "right" not in out and out.count(" flag ") == 5
    code, out = run("explain", "--team", "blue", "--reports", "heldback", "--report", "r07")
    assert code == 0 and "the key" not in out

    (kit_dir / "teams" / "blue" / "checks.py").write_text("def check_x(:\n")
    code, out = run("run", "--team", "blue")
    assert code == 2 and "setup problem" in out and "SyntaxError" in out
    assert run("check", "--team", "ghost")[0] == 2 and run("run")[0] == 2
    saved = json.loads((kit_dir / "results" / "blue--heldback.json").read_text())
    assert saved["team"] == "blue" and len(saved["results"]) == 10


# --- phase V3: the doctor, submitted verdicts, the leaderboard -------------------------------------

import yaml
from fastapi.testclient import TestClient

from promptlab import cli
from promptlab.app import create_app
from promptlab.app.settings import Settings
from promptlab.verify.doctor import run_checks
from promptlab.verify.score import SubmittedVerdicts, board_rows, submission


def sub_doc(team, flagged, ids=None, **over):
    ids = ids or [f"r{i:02d}" for i in range(7, 17)]
    return {"format": 1, "kind": "verify-verdicts", "team": team, "report_set": "heldback", "fingerprint": "abc",
            "verdicts": [{"id": i, "verdict": "flag" if i in flagged else "pass", "queries": 2} for i in ids], **over}


@pytest.fixture()
def board(kit_dir, tmp_path):
    def make(**over):
        settings = Settings(db_url=f"sqlite:///{tmp_path / 'app.db'}", class_profile="class-mock", inline_jobs=True,
                            collector=True, verify_config=kit_dir / "config.yaml", **over)
        return TestClient(create_app(settings))
    return make


def test_doctor_passes_on_the_synthetic_setup(kit):
    checks = run_checks(kit)
    assert len(checks) >= 40 and all(c.ok for c in checks), [c for c in checks if not c.ok]
    names = " | ".join(c.name for c in checks)
    for expected in ("writes are refused", "heldback: half the reports are right (5 right, 5 wrong)",
                     "a right report's value is the correct value", "the write-up's number differs"):
        assert expected in names


def test_doctor_finds_what_an_instructor_needs_to_know(kit_dir, pack):
    wrong = next(k.id for k in pack.heldback_key if not k.right)
    right = next(k.id for k in pack.heldback_key if k.right)
    key_path = kit_dir / "synthetic" / "heldback-key.yaml"
    key = yaml.safe_load(key_path.read_text())
    by_id = {k["id"]: k for k in key["key"]}
    reports_path = kit_dir / "synthetic" / "heldback.yaml"
    reports = yaml.safe_load(reports_path.read_text())
    report = {r["id"]: r for r in reports["reports"]}
    by_id[wrong]["correct_value"] = report[wrong]["value"]             # a "wrong" report that is not wrong
    by_id[wrong]["verify_sql"] = report[wrong]["sql"]
    report[right]["sql"] = "SELECT COUNT(*) FROM table_renamed_last_week"   # a report whose query no longer runs
    key["key"] = [k for k in key["key"] if k["id"] != "r16"]           # a report with no key entry
    key_path.write_text(yaml.safe_dump(key))
    reports_path.write_text(yaml.safe_dump(reports))
    (kit_dir / "synthetic" / "practice-key.yaml").unlink()

    failed = {c.name: c.detail for c in run_checks(load_kit(kit_dir / "config.yaml")) if not c.ok}
    assert "this report is not wrong" in failed[f"{wrong}: a wrong report's value differs from the correct value"]
    assert f"{right}: the report's own query runs" in failed
    assert "r16" in failed["heldback: every report has a key entry and the reverse"]
    assert any(name.startswith("heldback: half the reports are right") for name in failed)
    assert "instructor's machine" in failed["practice: the key is on this machine"]


def test_submitted_verdicts_carry_no_evidence(kit, kit_dir):
    write_checks(kit_dir, '''
        def check_a(report, tools):
            rows = tools.query("SELECT 4242")
            return tools.finding("Duplicate Rows", f"secret value {rows[0][0]}")
    ''')
    kit.save_results("t", "practice", run_reports(kit, kit.checks_path("t"), kit.reports("practice")[:2]))
    doc = submission(kit.load_results("t", "practice"), synthetic=True)
    kept = SubmittedVerdicts.model_validate({**doc, "note": "SELECT secret FROM payroll"}).model_dump()
    assert "4242" not in str(kept) and "secret" not in str(kept) and "SELECT" not in str(kept)
    assert kept["verdicts"][0]["kinds"] == ["duplicate-rows"] and kept["verdicts"][0]["queries"] == 1
    for bad in ({**doc, "team": "<script>"}, {**doc, "kind": "discovery-score"},
                {**doc, "verdicts": doc["verdicts"] + doc["verdicts"][:1]},
                {**doc, "verdicts": [{"id": "r01", "verdict": "maybe"}]}):
        with pytest.raises(ValueError):
            SubmittedVerdicts.model_validate(bad)


def test_board_rows_score_the_newest_submission_and_count_the_rest(pack):
    key = {k.id: k for k in pack.heldback_key}
    wrong = [k.id for k in pack.heldback_key if not k.right]
    rows = board_rows([sub_doc("blue", wrong[:1]), sub_doc("red", wrong), sub_doc("blue", wrong[:3], fingerprint="new"),
                       sub_doc("all", list(key)), sub_doc("none", []), sub_doc("few", wrong, ids=wrong[:2])], key)
    by_team = {r["team"]: r for r in rows}
    assert [(r["team"], r["place"]) for r in rows][:2] == [("red", 1), ("blue", 2)]
    assert by_team["blue"]["correct"] == 8 and by_team["blue"]["submissions"] == 2 and by_team["blue"]["checks_changed"]
    assert by_team["all"]["correct"] == by_team["none"]["correct"] == 5      # the balanced set at work
    assert by_team["few"]["missing"] == 8 and by_team["few"]["correct"] == 7  # no verdict counts as passed


def test_leaderboard_page_scores_where_the_key_is(board, pack):
    wrong = [k.id for k in pack.heldback_key if not k.right]
    with board() as client:
        assert "No team has submitted" in client.get("/verify").text
        answer = client.post("/verify/submit", json=sub_doc("red", wrong[:4])).json()
        assert answer["correct"] == 9 and answer["catches"] == 4 and "rows" not in answer
        assert not any(w in str(answer) for w in wrong)                  # counts only: not which report was missed
        client.post("/verify/submit", json=sub_doc("blue", wrong))
        page = client.get("/verify").text
        assert page.index(">blue") < page.index(">red") and "10 of 10" in page and "9 of 10" in page
        assert "hidden until the debrief" in page and wrong[4] not in page
        assert client.post("/verify/submit", json={"kind": "verify-verdicts"}).status_code == 400
        assert client.post("/verify/submit", json=sub_doc("x", [], report_set="nosuch")).status_code == 409
        assert "0 results files so far" in client.get("/projector").text
    with board(verify_reveal=True) as client:
        page = client.get("/verify").text
        assert wrong[4] in page and "stale-source" in page


def test_leaderboard_is_off_without_the_collector(tmp_path):
    settings = Settings(db_url=f"sqlite:///{tmp_path / 'app.db'}", class_profile="class-mock", inline_jobs=True)
    with TestClient(create_app(settings)) as client:
        assert client.get("/verify").status_code == 404
        assert client.post("/verify/submit", json=sub_doc("a", [])).status_code == 404


def test_a_whole_mock_session_from_baseline_to_leaderboard(kit_dir, tmp_path, board, monkeypatch, capsys):
    """Spec section 6 on the mock model. The team's machine has no held-back key; the leaderboard does."""
    import httpx

    team_side = tmp_path / "team"
    shutil.copytree(tmp_path / "verify", team_side / "verify")
    shutil.copytree(tmp_path / "discovery", team_side / "discovery")
    (team_side / "verify" / "synthetic" / "heldback-key.yaml").unlink()
    with board() as client:
        def post(url, json=None, timeout=None):
            response = client.post("/" + url.split("/", 3)[3], json=json)
            return httpx.Response(response.status_code, request=httpx.Request("POST", url), json=response.json())

        monkeypatch.setattr(httpx, "post", post)

        def run(*args, code=0):
            assert cli.main(["verify", *args, "--config", str(team_side / "verify" / "config.yaml")]) == code
            return capsys.readouterr().out

        assert "approved 3 of the 3 wrong ones" in run("baseline")
        run("new", "--team", "green")
        shutil.copy(team_side / "verify" / "reference" / "checks.py", team_side / "verify" / "teams" / "green" / "checks.py")
        assert "correct verdicts  6 of 6" in run("run", "--team", "green")
        assert "has not run the heldback reports" in run("submit", "--team", "green", "--reports", "heldback",
                                                         "--to", "http://board:8000", code=2)
        out = run("run", "--team", "green", "--reports", "heldback")
        assert "No key on this machine" in out and "WRONG" not in out
        out = run("submit", "--team", "green", "--reports", "heldback", "--to", "http://board:8000")
        assert "correct verdicts  10 of 10" in out and "false alarms     0 of 5" in out
        run("baseline", "--reports", "heldback")
        out = run("submit", "--team", "baseline", "--reports", "heldback", "--to", "http://board:8000")
        assert "correct verdicts  5 of 10" in out

        checks = team_side / "verify" / "teams" / "green" / "checks.py"
        checks.write_text(checks.read_text() + "\n# tuned after seeing the score\n")
        assert "changed since the saved run" in run("submit", "--team", "green", "--reports", "heldback",
                                                    "--to", "http://board:8000", code=1)
        page = client.get("/verify").text
        assert page.index(">green") < page.index(">baseline") and "mock model" in page
        assert "FAIL" in run("doctor", code=1)             # on a team's machine the held-back key is missing
    assert cli.main(["verify", "doctor", "--config", str(kit_dir / "config.yaml")]) == 0


def test_baseline_says_so_when_model_calls_are_off(kit_dir, capsys):
    config = kit_dir / "config.yaml"
    config.write_text(config.read_text().replace("model_calls: 3", "model_calls: 0"))
    assert cli.main(["verify", "baseline", "--config", str(config)]) == 2
    out = capsys.readouterr().out
    assert "model_calls: 0" in out and "approved" not in out


# --- Held-back reports and key from the instructor's folder, outside the repository ---------------

def test_heldback_reports_and_key_come_from_the_instructors_folder_when_set(kit, tmp_path, monkeypatch):
    from promptlab.verify.doctor import run_checks
    demo_ids = [r.id for r in kit.reports("heldback")]
    folder = tmp_path / "instructor"
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(folder))
    with pytest.raises(SetupError, match="PROMPTLAB_HELDBACK_DIR"):
        kit.reports("heldback")                                             # set, but nothing there yet
    assert kit.key("heldback") is None                                      # and no key: it stays with the instructor
    (folder / "verify").mkdir(parents=True)
    for name in ("heldback.yaml", "heldback-key.yaml"):
        shutil.copy(SYNTHETIC_DIR / name, folder / "verify" / name)
    assert [r.id for r in kit.reports("heldback")] == demo_ids
    assert set(kit.key("heldback")) == set(demo_ids)
    assert len(kit.reports("practice")) == 6                                # practice still comes from the kit
    checks = {c.name: c for c in run_checks(kit)}
    source = checks["held-back reports: read from PROMPTLAB_HELDBACK_DIR, outside the repository"]
    assert source.ok and all(c.ok for c in checks.values())


def test_doctor_refuses_an_instructors_folder_inside_the_repository(kit, monkeypatch):
    from promptlab.verify.doctor import run_checks
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(LAB_ROOT / "verify" / "instructor"))
    failed = {c.name: c.detail for c in run_checks(kit) if not c.ok}
    assert "inside the repository" in failed["held-back reports: read from PROMPTLAB_HELDBACK_DIR, outside the repository"]


def test_synth_writes_heldback_reports_only_to_the_instructors_folder(pack, tmp_path, monkeypatch):
    paths = synthetic.write_files(tmp_path / "kit", pack, heldback_folder=tmp_path / "instructor")
    assert sorted(p.relative_to(tmp_path).as_posix() for p in paths) == [
        "instructor/heldback-key.yaml", "instructor/heldback.yaml",
        "kit/catalog.yaml", "kit/practice-key.yaml", "kit/practice.yaml"]
    committed = (SYNTHETIC_DIR / "heldback-key.yaml").read_bytes()
    monkeypatch.setenv("PROMPTLAB_HELDBACK_DIR", str(LAB_ROOT / "verify" / "instructor"))
    assert cli.main(["verify", "synth"]) == 2                               # never inside the repository
    assert not (LAB_ROOT / "verify" / "instructor").exists()
    assert (SYNTHETIC_DIR / "heldback-key.yaml").read_bytes() == committed
