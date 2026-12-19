"""`prompt-lab` command line.

    prompt-lab models                       list configured models
    prompt-lab tasks                        list tasks, their variants and facts
    prompt-lab check TASK ANSWER_FILE       score an answer file with a task's checks
    prompt-lab selftest                     every task's known-good answers pass and known-bad fail
    prompt-lab run --task T --variant V --model M [--repeats N]
    prompt-lab harness --task T --variant h-terse --model M [--repeats N] [--keep DIR]
    prompt-lab summary                      scores and tokens from the database
    prompt-lab serve [--host H] [--port P]  the app: class kit, bring your own test, collector
    prompt-lab byot summary|purge           part C: verdict counts for instructors; delete expired tests
    prompt-lab discovery new|check|run|score|log|submit|baseline   the dataset discovery challenge (teams)
    prompt-lab discovery doctor|export-catalog|synth                the same, for instructors
    prompt-lab verify new|check|run|explain|submit|baseline|doctor|synth         the verification challenge
    prompt-lab variants --model M [--task T] generate the AI-assisted prompt variants
    prompt-lab study run|judge|sample|export --profile P
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from . import study
from .config import load_models
from .harness_adapter import HARNESS_VARIANTS, Limits, run_session
from .profiles import load_profile
from .runner import run_matrix
from .store import Store
from .tasks import load_task, task_ids
from .variants import GENERATED
from .variants import generate as generate_variants


def cmd_models(args) -> int:
    for m in load_models(args.models).values():
        flag = "" if m.confirmed else "  [gateway id not confirmed]"
        print(f"{m.id:18} {m.family:10} gen {m.generation}  {m.api:13} {m.gateway_id}{flag}")
    return 0


def cmd_tasks(args) -> int:
    for tid in task_ids():
        task = load_task(tid)
        private = sum(f.kind == "private" for f in task.spec.facts)
        print(f"{tid:14} {task.spec.title}")
        print(f"{'':14} variants: {', '.join(task.variants())}")
        print(f"{'':14} facts: {len(task.spec.facts) - private} discoverable, {private} only-you-know")
    return 0


def cmd_check(args) -> int:
    result = load_task(args.task).check(Path(args.answer).read_text(encoding="utf-8"))
    print(json.dumps(result.to_dict(), indent=2, default=str))
    return 0 if result.passed else 1


def cmd_selftest(args) -> int:
    """Checks must pass a known-good answer and fail a known-bad one (spec phase L1)."""
    failures = 0
    for tid in task_ids():
        task = load_task(tid)
        for name in task.answers():
            result = task.check(task.answer(name))
            expect_pass = name.startswith("good")
            ok = result.passed == expect_pass
            failures += not ok
            print(f"{'ok ' if ok else 'BAD'} {tid:14} {name:22} score {result.score:.3f}"
                  f"  ({'should pass' if expect_pass else 'should fail'})")
    print("selftest:", "passed" if not failures else f"{failures} problem(s)")
    return 1 if failures else 0


def cmd_run(args) -> int:
    models = load_models(args.models)
    chosen = [models[m] for m in args.model]
    tasks = args.task or task_ids()
    store = Store(args.db)

    def show(run):
        tok = run.tokens or {}
        score = f"{run.score:.2f}" if run.score is not None else "  - "
        print(f"{run.task:14} {run.variant:12} {run.model:16} #{run.repeat} {run.status:10} score {score}"
              f"  in {tok.get('input')} out {tok.get('output')}" + (f"  {run.error}" if run.error else ""))

    run_matrix(tasks, args.variant or None, chosen, args.repeats, profile=args.profile, store=store, on_run=show)
    return 0


def cmd_harness(args) -> int:
    models = load_models(args.models)
    chosen = [models[m] for m in args.model]
    store = Store(args.db)
    limits = Limits(args.max_requests, args.max_input_tokens)
    keep = Path(args.keep) if args.keep else None
    for task_id in args.task or task_ids():
        for variant in args.variant or HARNESS_VARIANTS:
            for model in chosen:
                for rep in range(1, args.repeats + 1):
                    run = run_session(task_id, variant, model, repeat=rep, profile=args.profile, store=store,
                                      limits=limits, keep_dir=keep)
                    s = run.session or {}
                    score = f"{run.score:.2f}" if run.score is not None else "  - "
                    print(f"{task_id:14} {variant:19} {model.id:16} #{rep} {run.stop:10} score {score}"
                          f"  requests {run.requests:2}  tool calls {s.get('tool_calls', 0)}"
                          f" ({s.get('tool_calls_failed', 0)} failed)  in {run.tokens.get('input')}"
                          f" out {run.tokens.get('output')}" + (f"  {run.error}" if run.error else ""))
    return 0


def cmd_serve(args) -> int:
    import uvicorn  # the app's dependencies are optional: pip install -e ".[app]"
    if args.db:
        import os
        os.environ["PROMPTLAB_DB_URL"] = args.db
    uvicorn.run("promptlab.app:create_app", factory=True, host=args.host, port=args.port, workers=1)
    return 0


def cmd_byot(args) -> int:
    from . import byot
    store = Store(args.db)
    if args.action == "purge":
        print(f"deleted {store.purge_expired()} expired test(s) and their runs")
    else:
        print(json.dumps(byot.verdict_summary(store), indent=2))
    return 0


def cmd_discovery(args) -> int:
    from .discovery import SYNTHETIC_DIR, synthetic
    from .discovery.kit import load_kit, profile_for, run_team
    from .discovery.score import format_log, format_score, score_team
    from .discovery.tools import DesignError

    if args.action == "synth":
        return synth("discovery", synthetic, SYNTHETIC_DIR)
    try:
        kit = load_kit(args.config)
        if args.action == "doctor":
            from .discovery.doctor import run_checks
            checks = run_checks(kit)
            for check in checks:
                print(f"{'ok  ' if check.ok else 'FAIL'} {check.name}" + (f"\n       {check.detail}" if check.detail and not check.ok else ""))
            failed = sum(not c.ok for c in checks)
            print(f"\ndoctor: {'all ' + str(len(checks)) + ' checks passed' if not failed else str(failed) + ' problem(s)'}")
            return 1 if failed else 0
        if args.action == "export-catalog":
            import os

            import yaml

            from .discovery.export import export_catalog
            config = kit.config.database
            if config.kind != "postgres":
                print("export-catalog reads a PostgreSQL database: set database.kind to postgres in the config")
                return 2
            url = os.environ.get(config.url_env, "")
            if not url:
                print(f"set {config.url_env} to the database's connection URL")
                return 2
            if url.startswith(("postgresql://", "postgres://")):
                url = "postgresql+psycopg://" + url.split("://", 1)[1]
            catalog = export_catalog(url, config.schema_name, counts=args.counts)
            target = Path(args.out or "catalog.yaml")
            target.write_text(yaml.safe_dump(catalog.model_dump(exclude={"datasets": {"__all__": {"note"}}}),
                                             sort_keys=False, allow_unicode=True, width=110), encoding="utf-8")
            print(f"wrote {target}: {len(catalog.datasets)} datasets. Review it, mark any that must never be "
                  "queried as blocked: true, then point config.yaml at it.")
            return 0
        team = "baseline" if args.action == "baseline" else args.team
        if not team:
            print("say which design: --team NAME (or baseline, reference)")
            return 2
        if args.action == "new":
            print(f"created {kit.new_team(team)}: edit tools.yaml and notes.yaml, then run `discovery check`")
            return 0
        design = kit.design(team)
        box = kit.check(design)
        if args.action == "check":
            tools = ", ".join(t.definition["name"] for t in box.tools())
            print(f"{design.name}: ok. {len([n for n in design.notes.values() if n.strip()])} notes; tools: {tools}"
                  + (f"; tools.py: {', '.join(sorted(design.hooks))}" if design.hooks else ""))
            return 0
        store = Store(args.db)
        profile = profile_for(args.questions)
        if args.action in ("run", "baseline"):
            model = load_models(args.models)[args.model or kit.config.model]

            def show(run):
                verdict = "error: " + run.error if run.status == "error" else (
                    "correct" if run.check_details.get("correct") else "wrong: " + run.check_details.get("why", ""))
                print(f"{run.task.removeprefix('discovery:'):6} run {run.repeat}  {run.stop:9} "
                      f"requests {run.requests:2}  {verdict}")
            run_team(kit, team, args.questions, model, store, repeats=args.repeats, on_run=show)
            print()
        runs = store.runs(profile=profile, variant=design.name)
        if not runs:
            print(f"{team} has no runs on the {args.questions} questions yet: `discovery run --team {team}`")
            return 1
        if args.action == "log":
            wanted = [r for r in runs if r.task == f"discovery:{args.question}" and r.repeat == args.repeat]
            if not wanted:
                have = sorted({r.task.removeprefix("discovery:") for r in runs})
                print(f"no such session; this team has runs for questions: {', '.join(have)}")
                return 1
            print(format_log(wanted[0], show_results=args.results))
            return 0
        score = score_team(design.name, args.questions, kit.questions(args.questions), runs)
        if args.action == "submit":
            import httpx

            from .discovery.score import SubmittedScore
            if not args.to:
                print("say where the leaderboard is: --to http://HOST:PORT")
                return 2
            body = SubmittedScore.model_validate(score).model_dump()      # counts and names only
            try:
                httpx.post(args.to.rstrip("/") + "/discovery/submit", json=body, timeout=20).raise_for_status()
            except httpx.HTTPError as err:
                print(f"not submitted: {err}")
                return 1
            print(f"submitted {design.name}: {score['correct']} of {score['sessions']} correct on the {args.questions} questions")
            return 0
        print(format_score(score))
        if args.out:
            Path(args.out).write_text(json.dumps(score, indent=2) + "\n", encoding="utf-8")
            print(f"\nwrote {args.out}")
        return 0
    except DesignError as err:
        print(f"design problem: {err}")
        return 2


def synth(challenge: str, synthetic, synthetic_dir: Path) -> int:
    """Regenerate the synthetic files. With PROMPTLAB_HELDBACK_DIR set, the held-back files go to the
    instructor's folder as a template to replace with new items, and the committed demo ones are left alone."""
    from . import HELDBACK_ENV, heldback_dir, inside_repository

    folder = heldback_dir(challenge)
    if folder and inside_repository(folder):
        print(f"{HELDBACK_ENV} points inside the repository ({folder}). Held-back sets must live outside it, "
              "where no commit or transfer carries them.", file=sys.stderr)
        return 2
    for path in synthetic.write_files(synthetic_dir, heldback_folder=folder):
        print(f"wrote {path}")
    if folder:
        print(f"The held-back files in {folder} are copies of the public demonstration set. "
              "Replace their questions with new ones before a scored session, then run doctor.")
    return 0


def cmd_verify(args) -> int:
    from .verify import SYNTHETIC_DIR, synthetic
    from .verify.kit import SetupError, load_kit
    from .verify.runner import load_checks, run_reports
    from .verify.score import format_explain, format_run, format_scored, submission

    if args.action == "synth":
        return synth("verify", synthetic, SYNTHETIC_DIR)
    try:
        kit = load_kit(args.config)
        if args.action == "doctor":
            from .verify.doctor import run_checks
            checks = run_checks(kit)
            for check in checks:
                print(f"{'ok  ' if check.ok else 'FAIL'}  {check.name}" + ("" if check.ok else f"\n        {check.detail}"))
            failed = sum(not c.ok for c in checks)
            print(f"\n{len(checks) - failed} of {len(checks)} checks passed" + ("" if not failed else f"; fix the {failed} above before a class"))
            return 1 if failed else 0
        team = "baseline" if args.action == "baseline" else args.team
        if not team:
            print("say whose checks: --team NAME (or baseline, reference)")
            return 2
        if args.action == "new":
            print(f"created {kit.new_team(team)}: edit checks.py, then `verify run --team {team}`")
            return 0
        if args.action == "baseline" and kit.budget.model_calls == 0:
            print("the baseline asks a model to review each report, and this setup has budget.model_calls: 0")
            return 2
        checks = load_checks(kit.checks_path(team))
        if args.action == "check":
            print(f"{team}: ok. {len(checks)} check(s): {', '.join(name for name, _ in checks)}")
            return 0
        if args.action == "explain":
            report = next((r for r in kit.reports(args.reports) if r.id == args.report), None)
            if report is None:
                print(f"there is no report {args.report} in the {args.reports} set")
                return 1
            key = kit.key(args.reports)
            print(format_explain(kit.load_results(team, args.reports), report, key.get(report.id) if key else None))
            return 0
        if args.action == "submit":
            import httpx
            if not args.to:
                print("say where: --to http://instructor-host:8000")
                return 2
            saved = kit.load_results(team, args.reports)
            if saved.get("fingerprint") != kit.fingerprint(team):
                print(f"checks.py changed since the saved run. Run again first: `verify run --team {team} --reports {args.reports}`")
                return 1
            body = submission(saved, synthetic=str(saved.get("model", "")).startswith("mock"))
            try:
                response = httpx.post(args.to.rstrip("/") + "/verify/submit", json=body, timeout=20)
                response.raise_for_status()
            except httpx.HTTPError as err:
                detail = ""
                if isinstance(err, httpx.HTTPStatusError):
                    try:
                        detail = f" ({err.response.json().get('detail', '')})"
                    except ValueError:
                        pass
                print(f"not submitted: {err}{detail}")
                return 1
            row = response.json()
            print(f"submitted {team}'s verdicts on the {args.reports} reports (submission {row['submissions']})\n")
            print(format_scored(row))
            return 0
        reports = kit.reports(args.reports)
        print(f"{team}: {len(checks)} check(s) on {len(reports)} {args.reports} reports ...")
        results = run_reports(kit, kit.checks_path(team), reports, args.model, args.models)
        kit.save_results(team, args.reports, results, args.model)
        key = kit.key(args.reports)
        print(format_run(results, key))
        if args.action == "baseline" and key:
            approved = [r.report_id for r in results if r.verdict == "pass" and not key[r.report_id].right]
            print(f"\nReading the reports, the model approved {len(approved)} of the "
                  f"{sum(not k.right for k in key.values())} wrong ones: {', '.join(approved) or 'none'}")
        return 0
    except SetupError as err:
        print(f"setup problem: {err}")
        return 2


def cmd_summary(args) -> int:
    groups = defaultdict(list)
    for run in Store(args.db).runs():
        groups[(run.task, run.model, run.variant)].append(run)
    print(f"{'task':14} {'model':16} {'variant':12} {'n':>3} {'mean':>6} {'spread':>7} {'out tok':>8}")
    for (task, model, variant), runs in sorted(groups.items()):
        scores = [r.score for r in runs if r.score is not None]
        outs = [r.tokens.get("output") for r in runs if isinstance((r.tokens or {}).get("output"), int)]
        mean = f"{statistics.mean(scores):.2f}" if scores else "-"
        spread = f"{max(scores) - min(scores):.2f}" if scores else "-"
        out = f"{statistics.mean(outs):.0f}" if outs else "-"
        print(f"{task:14} {model:16} {variant:12} {len(runs):3} {mean:>6} {spread:>7} {out:>8}")
    return 0


def cmd_variants(args) -> int:
    model = load_models(args.models)[args.model]
    for tid in args.task or task_ids():
        for path in generate_variants(load_task(tid), model, tuple(args.variant or GENERATED)):
            print(f"wrote tasks/{tid}/{path}")
    print("Review each *.meta.yaml: confirm the invented requirements, then set confirmed_by_instructor: true.")
    return 0


def cmd_study(args) -> int:
    models = load_models(args.models)
    profile = load_profile(args.profile)
    store = Store(args.db)
    if args.action == "run":
        def show(run):
            score = f"{run.score:.2f}" if run.score is not None else "  - "
            print(f"{run.key:48} {run.status:10} score {score}" + (f"  {run.error}" if run.error else ""))
        stats = study.run_study(profile, models, store, on_run=show)
        print(f"ran {stats['ran']}, already done {stats['skipped_done']}")
        if stats["missing_variants"]:
            print("variants not generated yet (run `prompt-lab variants`):", ", ".join(stats["missing_variants"]))
    elif args.action == "judge":
        def show(run):
            j = run.judge
            score = f"{j['score']:.2f}" if j.get("score") is not None else "  - "
            cross = j.get("cross_check", {}).get("score") if j.get("cross_check") else None
            print(f"{run.key:48} judge {score}" + (f"  cross-check {cross:.2f}" if cross is not None else "")
                  + ("  [self-preference]" if j.get("self_preference") else "") + (f"  {j['error']}" if j.get("error") else ""))
        print(f"judged {study.judge_study(profile, models, store, on_run=show)['judged']}")
    elif args.action == "sample":
        sheet = study.write_human_sample(profile, store, Path(args.out), n=args.n)
        print(f"wrote {sheet}; fill in human_score_1_to_5, then export with --human {sheet}")
    elif args.action == "export":
        path = study.export(profile, models, store, Path(args.out) if args.out else study.RESULTS_DIR,
                            human_csv=Path(args.human) if args.human else None)
        print(f"wrote {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--models", type=Path, default=None, help="models.yaml (default: config/models.yaml)")
    common.add_argument("--db", default=None, help="database URL (default: PROMPTLAB_DB_URL or data/lab.db)")
    parser = argparse.ArgumentParser(prog="prompt-lab", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("models", parents=[common]).set_defaults(func=cmd_models)
    sub.add_parser("tasks", parents=[common]).set_defaults(func=cmd_tasks)
    p = sub.add_parser("check", parents=[common])
    p.add_argument("task")
    p.add_argument("answer")
    p.set_defaults(func=cmd_check)
    sub.add_parser("selftest", parents=[common]).set_defaults(func=cmd_selftest)
    p = sub.add_parser("run", parents=[common])
    p.add_argument("--task", action="append", help="repeatable; default: all tasks")
    p.add_argument("--variant", action="append", help="repeatable; default: every variant of the task")
    p.add_argument("--model", action="append", required=True, help="repeatable")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--profile", default="adhoc")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("harness", parents=[common], help="harness sessions through course/mini-harness")
    p.add_argument("--task", action="append", help="repeatable; default: all tasks")
    p.add_argument("--variant", action="append", choices=HARNESS_VARIANTS, help="repeatable; default: all four")
    p.add_argument("--model", action="append", required=True, help="repeatable")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--profile", default="adhoc")
    p.add_argument("--max-requests", type=int, default=Limits.max_requests)
    p.add_argument("--max-input-tokens", type=int, default=Limits.max_input_tokens)
    p.add_argument("--keep", help="copy each session's final working directory into this folder")
    p.set_defaults(func=cmd_harness)
    sub.add_parser("summary", parents=[common]).set_defaults(func=cmd_summary)
    p = sub.add_parser("serve", parents=[common], help="the app (settings from PROMPTLAB_* variables)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=cmd_serve)
    p = sub.add_parser("byot", parents=[common], help="part C: instructor summary, or delete expired tests")
    p.add_argument("action", choices=["summary", "purge"])
    p.set_defaults(func=cmd_byot)
    p = sub.add_parser("discovery", parents=[common], help="the dataset discovery challenge")
    p.add_argument("action", choices=["new", "check", "run", "score", "log", "submit", "baseline",
                                      "doctor", "export-catalog", "synth"])
    p.add_argument("--to", help="submit: the leaderboard's address, e.g. http://instructor-host:8000")
    p.add_argument("--counts", action="store_true", help="export-catalog: count rows exactly (slow on large tables)")
    p.add_argument("--team", help="a folder under discovery/teams/, or baseline, or reference")
    p.add_argument("--questions", default="practice", help="question set: practice (default) or heldback")
    p.add_argument("--model", help="default: the model in discovery/config.yaml")
    p.add_argument("--repeats", type=int, help="sessions per question (default: config.yaml)")
    p.add_argument("--question", help="log: the question id, e.g. p2")
    p.add_argument("--repeat", type=int, default=1, help="log: which run of that question")
    p.add_argument("--results", action="store_true", help="log: also show what each tool returned")
    p.add_argument("--out", help="score: also write the score as JSON; export-catalog: the file to write")
    p.add_argument("--config", type=Path, help="default: discovery/config.yaml")
    p.set_defaults(func=cmd_discovery)
    p = sub.add_parser("verify", parents=[common], help="the verification challenge")
    p.add_argument("action", choices=["new", "check", "run", "explain", "submit", "baseline", "doctor", "synth"])
    p.add_argument("--team", help="a folder under verify/teams/, or baseline, or reference")
    p.add_argument("--reports", default="practice", help="report set: practice (default) or heldback")
    p.add_argument("--report", help="explain: the report id, e.g. r04")
    p.add_argument("--to", dest="to", help="submit: the leaderboard's address, e.g. http://instructor-host:8000")
    p.add_argument("--model", help="the model tools.ask reaches (default: verify/config.yaml)")
    p.add_argument("--config", type=Path, help="default: verify/config.yaml")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("variants", parents=[common])
    p.add_argument("--model", required=True, help="the primary judge model writes the variants")
    p.add_argument("--task", action="append", help="repeatable; default: all tasks")
    p.add_argument("--variant", action="append", choices=GENERATED, help="default: both")
    p.set_defaults(func=cmd_variants)
    p = sub.add_parser("study", parents=[common])
    p.add_argument("action", choices=["run", "judge", "sample", "export"])
    p.add_argument("--profile", required=True, help="profile name in config/ (study, class, mock-study) or a path")
    p.add_argument("--n", type=int, default=40, help="sample: runs to sample for human scoring")
    p.add_argument("--out", help="sample: output folder; export: results folder (default results/)")
    p.add_argument("--human", help="export: the filled-in human scores CSV")
    p.set_defaults(func=cmd_study)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
