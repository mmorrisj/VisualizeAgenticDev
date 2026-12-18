# 05. Prompt Lab web app (parts B and C, collector, leaderboards)

Component reference for the FastAPI app in `prompt-lab/promptlab/app/` and the engines behind its pages:
`classkit.py` (part B), `byot.py` (part C), `assess.py`, `custom_checks.py`. Written from the code. Where the
specification states intent, it is cited rather than copied: `docs/PROMPT_LAB_SPEC.md` sections 10.2, 10.3, 11.4
and 13, and `prompt-lab/README.md` section "The app: class kit and bring your own test (parts B and C)".

All paths below are relative to the repository root unless they start with `promptlab/`, which means
`prompt-lab/promptlab/`.

---

## 1. Purpose and scope

**What it is.** A small, single-process FastAPI app with server-rendered Jinja2 pages, no JavaScript and no
front-end build step (`promptlab/app/__init__.py:1-11`). It offers:

- **Part B, the class kit** (`/class`): each student runs two fast tasks with the reference prompts and,
  optionally, their own prompt, on two contrasting models, and sees their points drawn over the study's.
- **Part C, bring your own test** (`/byot`): a five-step flow (prompt, AI assessment and student verdict,
  rubric, run, results) for a prompt from the student's own work.
- **The collector** (`/collect`, `/projector`): accepts class results files and shows a room-wide chart.
- **Two challenge leaderboards** (`/discovery`, `/verify` and their `/submit` endpoints), switched on together
  with the collector.

**What it is not.** It is not the engine (runs, backends, judge, storage, study export: see
`docs/rebuild/04-prompt-lab-core.md`), not the challenge internals (scoring, kits, keys: see
`docs/rebuild/06-challenges.md`), and not the static site. The site never reads the app or its database.

**Components it touches.**

| Component | How |
|---|---|
| `promptlab/config.py` | `load_models()` reads `config/models.yaml` |
| `promptlab/profiles.py` | `load_profile()` for the class profile and the `study` profile (defaults) |
| `promptlab/store.py` | `Store`, tables `runs`, `custom_tests`, `collected` |
| `promptlab/runner.py` | `run_one`, `run_parallel`, `OWN` |
| `promptlab/harness_adapter.py` | `run_session`, `Limits` (class kit harness round) |
| `promptlab/replay.py` | `Recorded` (replay mode) |
| `promptlab/study.py` | `run_record`, `newest_results`, `RESULTS_DIR` |
| `promptlab/judge.py`, `promptlab/llm.py` | `judge_request`, `ask_json` (part C) |
| `promptlab/sandbox.py` | `scrubbed_env` (command checks) |
| `promptlab/discovery/score.py` | `SubmittedScore`, `leaderboard` |
| `promptlab/verify/kit.py`, `promptlab/verify/score.py` | `load_kit`, `SetupError`, `SubmittedVerdicts`, `board_rows` |
| `promptlab/cli.py` | `prompt-lab serve`, `prompt-lab byot summary|purge` |

---

## 2. File inventory

| Path | Lines | Role |
|---|---|---|
| `prompt-lab/promptlab/app/__init__.py` | 434 | `create_app()` factory: every route, the `page()` render helper, `_table()` |
| `prompt-lab/promptlab/app/settings.py` | 83 | `Settings` dataclass and `Settings.from_env()` (all `PROMPTLAB_*` app variables) |
| `prompt-lab/promptlab/app/jobs.py` | 61 | `Job` and `JobRunner`: background jobs in a thread pool of the app process |
| `prompt-lab/promptlab/app/charts.py` | 85 | `dot_chart()`: server-rendered SVG dot chart |
| `prompt-lab/promptlab/app/templates/base.html` | 64 | Layout, inline CSS, nav, replay banner |
| `.../templates/_steps.html` | 4 | Part C step indicator (5 steps) |
| `.../templates/index.html` | 21 | Home page |
| `.../templates/class_form.html` | 32 | Class kit form |
| `.../templates/class_run.html` | 46 | Class kit progress and results |
| `.../templates/projector.html` | 12 | Room-wide chart |
| `.../templates/message.html` | 7 | Generic message page (submit outcome) |
| `.../templates/byot_new.html` | 37 | Part C step 1: prompt, files, check |
| `.../templates/byot_assess_failed.html` | 8 | Part C step 2 when the assessment failed |
| `.../templates/byot_assessment.html` | 52 | Part C step 2: assessment and verdict form |
| `.../templates/byot_rubric.html` | 29 | Part C step 3: rubric edit and approve |
| `.../templates/byot_run.html` | 20 | Part C step 4: model choice |
| `.../templates/byot_results.html` | 42 | Part C step 5: progress, summary, answers, export |
| `.../templates/discovery_board.html` | 45 | Dataset discovery leaderboard |
| `.../templates/verify_board.html` | 50 | Verification leaderboard |
| `prompt-lab/promptlab/classkit.py` | 121 | Part B engine: plan, replay skipping, run, results document |
| `prompt-lab/promptlab/byot.py` | 309 | Part C engine: create, assess, verdict, rubric, plan, run, summarize, export, instructor summary |
| `prompt-lab/promptlab/assess.py` | 169 | Part C models (`Assessment`, `Rubric`, ...), prompts, validation |
| `prompt-lab/promptlab/custom_checks.py` | 75 | `CustomCheck` and `run_check()`: expected, phrases, command |
| `prompt-lab/tests/test_l4.py` | 297 | App, class kit, replay, part C, custom checks, concurrency tests |
| `prompt-lab/tests/test_discovery.py` (app part, from line 539) | - | `/discovery` and `/discovery/submit` tests |
| `prompt-lab/tests/test_verify.py` (app part, from line 528) | - | `/verify` and `/verify/submit` tests |
| `prompt-lab/pyproject.toml` | - | Extra `app`: `fastapi==0.115.6`, `uvicorn==0.34.0`, `jinja2==3.1.5`, `python-multipart==0.0.20`; templates shipped as package data |
| `prompt-lab/requirements.lock` | - | Also pins `starlette==0.41.3` (line 32) |
| `prompt-lab/config/class.yaml`, `config/class-mock.yaml` | - | Class kit profiles (real and mock models) |

---

## 3. Architecture and data flow

```
                 env PROMPTLAB_*            config/models.yaml, config/<profile>.yaml, config/study.yaml
                       |                                  |
                       v                                  v
  prompt-lab serve -> uvicorn (1 worker) -> create_app(Settings.from_env())
                                               |  load_models, load_profile(class_profile).check_models
                                               |  Store(db_url); store.purge_expired()   <- retention at startup
                                               |  Recorded(replay)?  study_doc = json(study_results)?
                                               |  JobRunner(4 threads)   judge = models.get(settings.judge)
                                               v
  Browser (forms, meta refresh) <---- HTML ---- routes ----> JobRunner thread ---> classkit.run_class / byot.run_test
                                                 |                                   |  run_parallel(workers=concurrency)
                                                 |                                   v
                                                 |                          backends (gateway or mock) / Recorded
                                                 v                                   |
                                         Store (SQLite or Postgres) <----- Run rows stored as each finishes
                                           runs | custom_tests | collected

  Student copy of app --POST {collector_url}/collect--> instructor app (collector=True) -> collected table -> /projector
  prompt-lab discovery submit --to URL --> POST /discovery/submit -> collected -> /discovery
  prompt-lab verify submit --to URL    --> POST /verify/submit    -> scored with local key -> collected -> /verify
```

Concurrency model (from `jobs.py` and `runner.py`):

- Long work (a class run, a part C run) goes to `JobRunner`, a `ThreadPoolExecutor(max_workers=4,
  thread_name_prefix="promptlab-job")` (`promptlab/app/jobs.py:33-37`). At most 4 jobs run at once across all
  students. Further jobs wait in the executor queue; their `Job` already exists with `status="running"`, `done=0`.
- Inside a job, `run_parallel(jobs, workers=settings.concurrency)` runs at most `concurrency` model calls at once
  (default 2; `promptlab/runner.py:76-89`). Upper bound on simultaneous gateway calls from jobs: 4 x concurrency.
- Part C's assessment call runs during the `POST /byot` request, in Starlette's thread pool
  (`run_in_threadpool`, `__init__.py:314`). The rubric draft runs inside the sync `GET /byot/{id}` handler, and
  the re-assessment inside the sync `POST /byot/{id}/assess` handler; FastAPI runs sync handlers in the same pool.
- Job state lives only in memory (`JobRunner.jobs` dict, never pruned). A restart loses the progress counter
  and the class run's `student` name, never stored runs.
- `Store` serializes writes with a `threading.Lock` (`promptlab/store.py:119`).

---

## 4. Interfaces

### 4.1 App factory and helpers (`promptlab/app/__init__.py`)

| Symbol | Signature | Notes |
|---|---|---|
| `TEMPLATES` | `Jinja2Templates(directory=<app>/templates)` | line 43; autoescape on (Starlette default for `.html`) |
| `MAX_UPLOAD` | `= byot.MAX_FILES_CHARS` (200 000) | line 44; per-file byte cap on upload |
| `create_app` | `(settings: Settings | None = None) -> FastAPI` | line 47; `settings or Settings.from_env()` |
| `page` (inner) | `(request, name, status_code=200, **context) -> HTMLResponse` | line 69; always adds `settings` and `replay` (bool) |
| `_table` | `(runs, task: str, mode: str) -> list[dict]` | line 419; per (variant, model) row for class results |

Startup side effects in `create_app` (lines 48-59): loads models; loads and checks the class profile (raises
`ValueError` for unknown model ids); opens the store (creates tables); **purges expired part C tests**; loads
the replay file and the study file; creates the `JobRunner`; resolves the judge with `models.get()` (an unknown
id silently gives `None`) and the part C model list (unknown ids silently dropped). `app.state.settings`,
`app.state.store`, `app.state.jobs` are set (tests use `client.app.state.store`). OpenAPI, `/docs` and `/redoc`
are disabled (`docs_url=None, redoc_url=None, openapi_url=None`, line 66). The lifespan shuts the job pool
down on exit (`shutdown(wait=False, cancel_futures=True)`).

### 4.2 Routes

All HTML responses extend `base.html`. "Collector-gated" means `404` unless `settings.collector` is true.

| # | Method, path | Handler (line) | Inputs | Success | Errors |
|---|---|---|---|---|---|
| 1 | GET `/` | `home` (74) | - | 200 `index.html` | - |
| 2 | GET `/class` | `class_form` (83) | - | 200 `class_form.html` | - |
| 3 | POST `/class` | `class_start` (87), async | form: `student`, `own_<task>` per profile task, `harness_round` | 303 to `/class/{sid}` | none explicit; any exception inside the job shows on the page |
| 4 | GET `/class/{sid}` | `class_page` (113) | path `sid` | 200 `class_run.html` | 404 if `sid` does not start with `class-`, or no job and no stored runs |
| 5 | GET `/class/{sid}/results.json` | `class_download` (140) | path | 200 JSON, `content-disposition: attachment; filename="<sid>.json"` | 404 only if prefix is not `class-`; an unknown `class-...` returns an empty document |
| 6 | POST `/class/{sid}/submit` | `class_submit` (145) | path | 200 `message.html` "Submitted" | 502 collector at `collector_url` refused; 400 "No collector" when neither `collector_url` nor `collector` |
| 7 | POST `/collect` | `collect` (164), async | JSON body: class results file | 200 `{"ok": true, "collected": <count of kind=class docs>}` | 404 not collector; 400 not JSON; 400 not `format==1`, `kind=="class"`, `runs` list |
| 8 | POST `/discovery/submit` | `discovery_submit` (179) | JSON `SubmittedScore` | 200 `{"ok": true, "team", "question_set"}` | 404 not collector; 400 invalid |
| 9 | GET `/discovery` | `discovery_board` (190) | query `questions` (default `heldback`) | 200 `discovery_board.html` | 404 not collector |
| 10 | POST `/verify/submit` | `verify_submit` (218) | JSON `SubmittedVerdicts` | 200 counts (below) | 404 not collector; 400 invalid; 409 no key for `report_set` on this machine |
| 11 | GET `/verify` | `verify_board` (236) | query `reports` (default `heldback`) | 200 `verify_board.html` | 404 not collector |
| 12 | GET `/projector` | `projector` (247) | - | 200 `projector.html` | 404 not collector; 500 if a collected document has a malformed run (see section 10) |
| 13 | GET `/byot` | `byot_form` (279) | - | 200 `byot_new.html` | - |
| 14 | POST `/byot` | `byot_create` (283), async | multipart: `prompt`, `student`, `check_kind` (`none` default), `expected`, `phrases`, `command`, `files` (repeatable) | 303 to `/byot/{id}` after the assessment call | 400 `byot_new.html` with `error` (InputError, replay mode); 503 no judge (the test row is already created) |
| 15 | GET `/byot/{test_id}` | `byot_page` (317) | path | 200, template by state (section 6.3) | 404 unless 32-char id that exists; 503 if a rubric must be drafted and there is no judge |
| 16 | POST `/byot/{test_id}/assess` | `byot_reassess` (342) | - | 303 to `/byot/{id}` (calls the judge only if no assessment yet) | 404; 503 no judge |
| 17 | POST `/byot/{test_id}/verdict` | `byot_verdict` (349), async | form: `tier_agree`, `tier_reason`, `run_tier` (multi), `agree::<tier>/<id>`, `reason::<tier>/<id>`, `keep::<tier>/<id>` | 303 | 400 `byot_assessment.html` with `error` |
| 18 | POST `/byot/{test_id}/rubric` | `byot_rubric` (372), async | form: `id_i`, `name_i`, `description_i`, `anchor1_i`, `anchor3_i`, `anchor5_i` for i in 0..4 | 303 | 400 `byot_rubric.html` with `error` |
| 19 | POST `/byot/{test_id}/run` | `byot_run` (394), async | form: `model` (multi) | 303; starts a job | 400 `byot_run.html` with `error`; 503 no judge |
| 20 | GET `/byot/{test_id}/export.json` | `byot_export` (410) | query `text` (bool, default false) | 200 JSON, `attachment; filename="my-test-<first 8 of id>.json"` | 404 |

`/verify/submit` success body (lines 232-234): `ok`, `team`, `reports`, `correct`, `catches`, `wrong_reports`,
`false_alarms`, `right_reports`, `named_fault`, `missing`, `unknown`, `submissions`, `place`. Counts only: never
which reports were judged wrong (the per-report `rows` are withheld).

### 4.3 Settings (`promptlab/app/settings.py`)

`@dataclass Settings` (line 37). `Settings.from_env()` (line 56) is the only constructor used in production;
tests build `Settings(...)` directly. See section 7 for every variable.

| Field | Type | Default (dataclass) |
|---|---|---|
| `db_url` | `str | None` | `None` (Store then uses `PROMPTLAB_DB_URL` or `sqlite:///<prompt-lab>/data/lab.db`) |
| `models_path` | `Path | None` | `None` (`config/models.yaml`) |
| `class_profile` | `str` | `"class"` |
| `judge` | `str | None` | `None` |
| `byot_models` | `list[str]` | `[]` |
| `replay` | `Path | None` | `None` |
| `study_results` | `Path | None` | `None` |
| `retention_days` | `int` | 30 |
| `allow_command_checks` | `bool` | False |
| `collector` | `bool` | False |
| `collector_url` | `str | None` | None |
| `concurrency` | `int` | 2 |
| `verify_config` | `Path | None` | None (`prompt-lab/verify/config.yaml` via `load_kit`) |
| `verify_reveal` | `bool` | False |
| `inline_jobs` | `bool` | False (tests only: jobs run before the response returns) |

### 4.4 Jobs (`promptlab/app/jobs.py`)

| Symbol | Signature | Notes |
|---|---|---|
| `Job` | dataclass `id: str, total=0, done=0, status="running", error="", requests: dict, info: dict, _lock` | `status` in `running`, `done`, `error` |
| `Job.tick` | `(*_) -> None` | `done += 1` under lock; used as `on_run` callback |
| `JobRunner` | `(inline: bool = False, workers: int = 4)` | `jobs: dict[str, Job]` |
| `JobRunner.start` | `(job, work: Callable[[Job], None]) -> Job` | Registers, runs `work(job)`; sets `done` or `error` (`"<ExcType>: <msg>"`, traceback printed to stderr) |
| `JobRunner.get` | `(job_id) -> Job | None` | |
| `JobRunner.shutdown` | `() -> None` | Cancels queued futures; running threads are not interrupted |

Job ids: class runs use the session profile `class-<12 hex>`; part C runs use the test id (32 hex).

### 4.5 Charts (`promptlab/app/charts.py`)

`dot_chart(title, variants, models, points, background=None, width=680, height=280) -> str` (line 27). Returns
an SVG string with `role="img"`, `<title>` and `<desc>` linked by `aria-labelledby`; the id suffix is
`zlib.crc32(title)`. `points` and `background` are `(variant, model, score)` tuples; score clamped to [0, 1];
`None` scores and unknown variants are skipped; points for models not in `models` are skipped. Margins: left 48,
right 150 (legend), top 28, bottom 40. Gridlines at 0, 0.5, 1. Each variant gets a band; each model a slot in
the band; repeats are jittered by 3 px (`index % spread - spread // 2`, spread 3 for points, 5 for background).
Background (the study) is drawn as grey circles r=2.5 (`STUDY = "#9ca3af"`, opacity 0.7) shifted 14 px left
when points exist; points are shifted 6 px right when a background exists. Series colours and shapes
(`SERIES`): `#1d4ed8` circle, `#b45309` square, `#047857` diamond, `#7e22ce` triangle, cycled. All text
(title, variant, model names) goes through `html.escape`. The caller wraps the result in `Markup` so Jinja does
not escape it again.

### 4.6 Class kit engine (`promptlab/classkit.py`)

| Symbol | Signature | Behaviour |
|---|---|---|
| `NOTE` | str | `"Class kit run; one student's results, plotted over the study's."` |
| `Item` | frozen dataclass `mode, task, variant, model, repeat, prompt=None` | `.key = "<task>--<variant>--<model>--<repeat>"` |
| `new_session_profile` | `() -> str` | `"class-" + secrets.token_hex(6)` |
| `plan` | `(profile, own_prompts=None, harness_round=False) -> list[Item]` | section 6.1 |
| `skipped_in_replay` | `(items, recorded) -> list[tuple[Item, str]]` | own prompts always; cells missing from the recording |
| `run_class` | `(items, models, store, session_profile, *, recorded=None, workers=2, harness_limits=Limits(), on_run=None, on_request=None) -> list[Run]` | section 6.1 |
| `class_results` | `(runs, models, session_profile, *, student="", recorded=False, created=None) -> dict` | results file (section 5.1) |

### 4.7 Bring your own test engine (`promptlab/byot.py`)

Constants: `MAX_PROMPT_CHARS = 20_000`, `MAX_FILES_CHARS = 200_000`, `MAX_FILES = 3`, `YOURS = "yours"`
(lines 37-40). `InputError(ValueError)`: a message shown to the student as is.

| Function | Signature | Effect |
|---|---|---|
| `create_test` | `(store, prompt, files=None, check=None, *, student="", retention_days=30, allow_command_checks=False) -> CustomTest` | Validates, stores a new test (section 6.2) |
| `run_assessment` | `(store, test, judge) -> CustomTest` | Calls `assess.assess_prompt`; sets `assessment_call`; on success `assessment`, `status="assessed"`, `error=""`; on failure `error="The assessment did not work: ..."` |
| `assessment_of` | `(test) -> assess.Assessment` | Validates the stored dict |
| `record_verdict` | `(store, test, *, tier_agree, tier_reason="", invented=None, run_tiers=None) -> CustomTest` | section 6.2 |
| `prompts_to_run` | `(test) -> dict[str, str]` | `{"yours": prompt, "rewrite-<tier>": composed}` |
| `run_rubric_draft` | `(store, test, judge) -> CustomTest` | `assess.draft_rubric`; sets `rubric_call`, `rubric`, `rubric_approved=False` or `error` |
| `approve_rubric` | `(store, test, rubric: assess.Rubric) -> CustomTest` | Refused when `running`/`done`; sets `rubric_approved=True`; `status="ready"` only if a verdict exists |
| `plan_run` | `(store, test, models: list[ModelConfig], judge, repeats=3) -> CustomTest` | section 6.2; `status="running"` |
| `_one` | `(test, label, prompt, model, repeat, judge, check, backend=None) -> Run` | One answer, check, judge |
| `run_test` | `(store, test, models: dict, *, workers=2, on_run=None, backend=None) -> CustomTest` | Runs the plan, stores each run, writes `summary`, `status="done"` |
| `summarize` | `(test, runs) -> dict` | section 5.4 |
| `close_the_loop` | `(test, by_prompt) -> dict` | section 6.2 |
| `export_test` | `(test, runs, include_text=False) -> dict` | section 5.5 |
| `verdict_summary` | `(store) -> dict` | Instructor counts (`prompt-lab byot summary`) |

### 4.8 Assessment (`promptlab/assess.py`)

| Symbol | Kind | Fields or signature |
|---|---|---|
| `Tier` | `Literal["terse","goal","context","spec"]` | ordered by `TIERS` |
| `TIER_MEANING` | dict | One-line meaning per tier (lines 32-37) |
| `MissingItem` | model | `text: str`, `kind: Literal["discoverable","only-you-know"]` |
| `Invented` | model | `id: str`, `text: str` |
| `Rewrite` | model | `tier: Tier`, `prompt: str`, `invented: list[Invented] = []`; `compose(keep: set[str] | None) -> str` |
| `Assessment` | model | `tier`, `technique: int 1..3`, `information: int 1..3`, `missing: list[MissingItem] = []`, `rewrites: list[Rewrite] = []`, `recommended_tier: Tier`; `rewrite(tier) -> Rewrite | None` |
| `Criterion` | model | `id: str` pattern `^[a-z0-9-]{1,32}$`, `name: str`, `description: str`, `anchors: dict[Literal["1","3","5"], str]` |
| `Rubric` | model | `criteria: list[Criterion]`, 3 to 5 items |
| `ASSESS_SYSTEM`, `RUBRIC_SYSTEM` | str | System prompts (lines 86-89) |
| `assessment_prompt` | `(prompt, files) -> str` | User prompt with tiers, instructions and JSON shape |
| `assess_prompt` | `(prompt, files, model) -> (Assessment | None, call_record)` | `ask_json(..., meta={"role": "assess"}, extra_check=_check_assessment)` |
| `rubric_prompt` | `(prompt, files) -> str` | |
| `draft_rubric` | `(prompt, files, model) -> (Rubric | None, call_record)` | `meta={"role": "rubric"}`, `extra_check=_check_rubric` |
| `_record` | `(model, result) -> dict` | `{"model", "attempts", "tokens": [usage...], "error"}` |

### 4.9 Custom checks (`promptlab/custom_checks.py`)

`COMMAND_TIMEOUT = 30` seconds. `CustomCheck(kind="none"|"expected"|"phrases"|"command", expected="",
phrases=[], command="")` with a validator that requires the matching field to be non-blank. `.active` is
`kind != "none"`. `run_check(check, answer, files) -> CheckResult | None` (section 6.4).

---

## 5. Data formats

### 5.1 Class results file (`GET /class/{sid}/results.json`, `POST /collect` body)

Built by `classkit.class_results` (`promptlab/classkit.py:105-121`). It is the spec section 12 format plus
`kind`, `student`, `recorded`, without output files.

| Field | Type | Notes |
|---|---|---|
| `format` | int | always 1 |
| `created` | str | ISO date (today) |
| `profile` | str | the session profile, `class-<12 hex>` |
| `kind` | str | `"class"` (the collector requires it) |
| `student` | str | from the form, cut to 64 chars; empty after a restart (it lived in the job) |
| `recorded` | bool | true in replay mode |
| `note` | str | `NOTE`, plus `" Replayed from recorded study runs."` in replay |
| `synthetic` | bool | any used model has `api == "mock"` |
| `models` | list | `{id, display, gateway_id, family, generation}`, sorted by (family, generation) |
| `runs` | list | `study.run_record(r)` sorted by (mode, task, variant, model, repeat); `output_ref` is always `null` |

A run record (`promptlab/study.py:314-333`): `id` (`task--variant--model--repeat`), `mode`, `task`,
`variant`, `model`, `repeat`, `status`, `label`, `checks: {score, details}`, `judge` (null in the class kit),
`tokens`, `chars: {sent, received}`, `requests`, `stop`, `latency_s`, `output_ref`, `error`; harness runs add
`session: {stop, limits, tool_calls, tool_calls_failed, tools_used, deliverable, per_request, transcript_ref}`.

Example shape (mock run, values illustrative of `class-mock`):

```json
{"format": 1, "created": "2026-12-18", "profile": "class-1a2b3c4d5e6f", "kind": "class", "student": "AB",
 "recorded": false, "note": "Class kit run; one student's results, plotted over the study's.", "synthetic": true,
 "models": [{"id": "mock-old", "display": "...", "gateway_id": "mock-old", "family": "mock", "generation": 1}],
 "runs": [{"id": "refactor--own--mock-new--1", "mode": "one-shot", "task": "refactor", "variant": "own",
           "model": "mock-new", "repeat": 1, "status": "ok", "label": "synthetic",
           "checks": {"score": 1.0, "details": {}}, "judge": null, "tokens": {"input": 0, "output": 0},
           "chars": {"sent": 0, "received": 0}, "requests": 1, "stop": "end", "latency_s": 0.0,
           "output_ref": null, "error": ""}]}
```

All values above are illustrative, not copied from a run; real values come from `config/models.yaml`, the
mock backend and the task checks.

### 5.2 Collector storage

Table `collected` (`promptlab/store.py:99-108`): `id` int PK, `received` datetime UTC, `student` String(64),
`document` JSON. One table holds three kinds of document, told apart by `document["kind"]`:

| `kind` | Written by | Stored `student` |
|---|---|---|
| `class` | `/collect`, or `/class/{sid}/submit` when `collector` is on locally | `str(doc["student"])[:64]` |
| `discovery-score` | `/discovery/submit` | `score.team` |
| `verify-verdicts` | `/verify/submit` | `sub.team` |

The `class` document is stored **as received** (not re-validated beyond the top-level checks). Leaderboard
documents are stored as `model_dump()` of the validated model, so unknown fields are dropped (Pydantic default
`extra="ignore"`).

### 5.3 Leaderboard payloads (validated by models owned by the challenges)

`SubmittedScore` (`promptlab/discovery/score.py:79-97`): `format: Literal[1]`, `kind: Literal["discovery-score"]`,
`team` 1..64 chars `^[A-Za-z0-9_-]+$`, `question_set` max 32 same pattern, `synthetic` bool, `sessions`,
`sessions_expected`, `correct` ints 0..1000, `tokens_per_correct` int >= 0 or null, `requests_per_session`
float >= 0 or null, `failed_tool_calls`, `hit_limit`, `errors` ints >= 0, `one_design` bool, `questions` up to 50
of `SubmittedQuestion {id <=32, kind <=32, sessions 0..100, correct 0..100, traps: list[str] <= 10 items}`.

`SubmittedVerdicts` (`promptlab/verify/score.py:137-154`): `format: Literal[1]`, `kind: Literal["verify-verdicts"]`,
`team` (as above), `report_set` max 32 pattern, `fingerprint` max 64 `^[A-Za-z0-9]*$`, `synthetic` bool,
`verdicts` up to 200 of `SubmittedVerdict {id <=32 pattern, verdict: "flag"|"pass", kinds: list[str] <= 20,
queries 0..100000, model_input_tokens 0..1e8, errors 0..1000, timed_out, crashed}`; ids must be unique.

App-side rules: newest submission per team wins on `/discovery` (dict overwrite in `store.all` order, which is
the table's default order; see section 10). `/verify` passes all submissions for the set, oldest first, to
`board_rows`, which scores the newest per team and counts submissions. The verify key is read on the app's
machine from `PROMPTLAB_VERIFY_CONFIG` and never sent.

### 5.4 Part C database row (`custom_tests`)

`CustomTest` (`promptlab/store.py:65-96`): `id` String(32) PK (`secrets.token_hex(16)`, also the page address),
`created`, `expires` (indexed), `student` (<=64), `status` String(16) (`new`, `assessed`, `ready`, `running`,
`done`; `error` is listed in the comment but never set by the code), `prompt` Text, `files` JSON
(name -> text), `check` JSON (`CustomCheck.model_dump()`), `assessment` JSON, `assessment_call` JSON,
`verdict` JSON, `rubric` JSON, `rubric_call` JSON, `rubric_approved` bool, `plan` JSON, `summary` JSON,
`error` Text. `task_key` property = `"custom:<id>"`: the `task` value of the test's rows in `runs` (with
`profile="byot"`, `variant` = the prompt label).

`verdict` dict:

```json
{"tier": {"ai": "context", "agree": false, "reason": "<= 300 chars"},
 "invented": {"<tier>/<id>": {"agree": false, "reason": "<= 300 chars", "keep": false}},
 "run_tiers": ["spec"]}
```

`plan` dict: `{"prompts": {"yours": "...", "rewrite-spec": "..."}, "models": ["mock-old", "mock-new"],
"judge": "mock-judge", "repeats": 3, "judge_is_tested": false, "judge_family_tested": false}`.

`summary` dict (`byot.summarize`, lines 229-249): `measure` (`"checks"` or `"AI judge"`), `rows` (per
(prompt, model): `prompt`, `model`, `runs`, `errors`, `check` mean or null, `judge` mean, `input_tokens`,
`output_tokens` means, `labels` sorted list), `by_prompt` (label -> mean primary measure), `loop`
(`close_the_loop` result), `judge`, `judge_is_tested`, `judge_family_tested`. Means are rounded to 4 places.

`loop` dict: `recommended`, `outcome` in `no-change`, `not-run`, `higher`, `same`, `lower`, `text`; for the last
three also `yours` and `recommended_score`.

### 5.5 Part C export (`GET /byot/{id}/export.json`)

`byot.export_test` (lines 277-291): `format: 1`, `kind: "bring-your-own-test"`, `created` (date), `tier`,
`recommended_tier`, `technique`, `information`, `verdict`, `rubric`, `summary`, `runs: [{prompt, model,
repeat, status, label, check, judge, tokens}]`. With `?text=true` also `prompt`, `files`, `prompts_run`, and
`output` in each run (spec section 13: text only on request).

### 5.6 Assessment and rubric JSON requested from the judge

Shapes are written into the prompts (`assess.py:112-116`, `151-152`):

```json
{"tier": "goal", "technique": 1, "information": 2,
 "missing": [{"text": "...", "kind": "only-you-know"}],
 "rewrites": [{"tier": "context", "prompt": "...", "invented": [{"id": "i1", "text": "..."}]}],
 "recommended_tier": "context"}
{"criteria": [{"id": "correct", "name": "...", "description": "...", "anchors": {"1": "...", "3": "...", "5": "..."}}]}
```

`assessment_call` / `rubric_call`: `{"model", "attempts", "tokens": [usage dicts], "error"}`.

### 5.7 Instructor summary (`prompt-lab byot summary`)

`byot.verdict_summary` (lines 294-309), counts only: `tests`, `tier_verdicts: {<ai tier>: {agree, disagree}}`,
`invented: {agree, disagree, kept, deleted}`, `recommendation_outcomes: {<loop outcome>: n}`.

---

## 6. Behaviour and algorithms

### 6.1 Part B, the class kit

Intent: spec section 10.2 and 11.4; README "Class kit". Concrete behaviour:

1. **Form** (`GET /class`). `reference_prompts()` renders `load_task(t).prompt(v)` for each profile task and
   variant, so students see the reference prompts. One `own_<task>` textarea per task (disabled in replay). A
   harness round checkbox appears only when the profile has a `harness` block (`config/class-mock.yaml` has
   one; `config/class.yaml` has it commented out).
2. **Start** (`POST /class`). `own = {task: form["own_<task>"]}`; `harness_round` is true only if ticked and the
   profile has a harness block. `classkit.plan()` builds items in this order: for each task, for each variant
   in `profile.variants` plus `own` if that task has a non-blank own prompt, for each model, for repeats
   1..`profile.repeats`, a one-shot item; then, if the harness round is on, for each harness task, variant,
   harness model and repeat (`harness.repeats`, default 1), a harness item. Own prompts are stripped; there is
   no length limit on them.
3. A new session profile `class-<12 hex>` names the job and every stored run (`Run.profile`), so students'
   results never mix. In replay, `skipped_in_replay` lists items that cannot run: own-prompt items ("your own
   prompt cannot run in replay mode: it was never recorded") and cells the recording lacks. `Job.total` =
   items minus skipped. `Job.info` holds `student` (<=64 chars), non-blank own prompts, and skipped items.
4. **Work** (`classkit.run_class`). Each item becomes a closure. Replay: `store.add(recorded.run(...))`
   (no model call; label `recorded`; exact repeat if recorded, else cycles the cell's recorded runs). Harness:
   `run_session(task, variant, model, repeat, profile, store, limits=Limits())` (defaults: 25 requests, 60 000
   input tokens) with `on_request` updating `job.requests[item.key]` for the live counter. One-shot:
   `run_one(..., prompt=item.prompt)`. Runs go through `run_parallel(workers=settings.concurrency)`;
   `job.tick` counts each. Backoff on rate limits is inside the backends.
5. **Page** (`GET /class/{sid}`). Reads runs with `store.runs(profile=sid)`. Per task: chart variants are the
   profile's variants plus `own` if present; the student's one-shot points `(variant, model, score)`; the study
   background from `study_doc["runs"]` filtered to the task, `mode == "one-shot"` and models in the class
   profile, using `checks.score`. `_table()` gives rows per (variant, model): `runs`, `scores` (2 decimals,
   comma list, or `-`), `mean`, mean `output_tokens` (or "not reported"), `labels`, `errors`. Harness runs
   are listed in a separate table. While `running`, the page refreshes every 2 s (`<meta http-equiv=refresh>`).
6. **Download** returns `class_results(...)`. **Submit**: if `collector_url` is set, POST the document to
   `<collector_url without trailing slash>/collect` with a 20 s timeout (precedence over a local collector);
   else if `collector` is on, store it locally; else 400.
7. **Projector** (`GET /projector`). All `kind == "class"` documents; one-shot runs only. Per profile task:
   variants = profile variants plus any seen (de-duplicated, ordered); models = models seen for the task, or
   the profile's if none; points `(variant, model, checks.score)`; no background. Table rows: mean check score
   per (task, variant, model) over non-null scores, sorted. Refreshes every 10 s.

Class-mock size check (from `tests/test_l4.py:53-70`): with one own prompt (refactor) and the harness round,
refactor 3 variants x 2 models x 3 = 18, data-question 2 x 2 x 3 = 12, harness 2 x 1 x 1 = 2: 32 runs.

### 6.2 Part C, bring your own test

Intent: spec section 10.3 and 11.4; README "Bring your own test". Concrete behaviour:

**Step 1, create** (`POST /byot`, then `byot.create_test`).

1. Replay mode: refused with `InputError("This server is in replay mode: nothing can be sent to a model.")`.
2. Each upload with a filename is read up to `MAX_UPLOAD + 1` bytes; more than 200 000 bytes: "`<name>` is
   larger than 200 KB."; not UTF-8: "`<name>` is not a text file. Attach text files only." The stored name is
   `Path(filename).name` (directory parts dropped; a duplicate name overwrites the earlier file).
3. `CustomCheck(kind, expected, phrases = non-blank stripped lines, command)`. A validation error becomes an
   `InputError` with the last line of the Pydantic message. An unknown `check_kind` also fails here.
4. `create_test`: prompt stripped; files with blank text dropped; empty prompt: "Write a prompt first.";
   prompt > 20 000 chars refused; more than 3 files or more than 200 000 chars in total refused; a command check
   when `allow_command_checks` is false: "Command checks are turned off on this server. Use an expected value or
   phrases instead." Then a `CustomTest` with `id = token_hex(16)`, `expires = now + retention_days`,
   `student[:64]`, `check = check.model_dump()`, `status="new"` is stored.
5. The assessment runs (in the thread pool) before the redirect, so the student waits for one judge call (up to
   two attempts). If no judge is configured, the response is 503 after the test row already exists.

**Step 2, assessment** (`assess.assess_prompt` via `llm.ask_json`). JSON is requested in the prompt, parsed,
validated against `Assessment`, then `_check_assessment` (lines 120-134):

- the rewrites' tiers must be exactly the tiers above the prompt's tier, in order (none for `spec`);
- `recommended_tier` must not be below the prompt's tier;
- invented ids unique within a rewrite;
- an invented item's stripped text must not appear inside that rewrite's prompt text ("blended").

On failure, `ask_json` retries once with the error appended ("Your previous reply could not be used: ...").
A backend error ends it immediately. Failure leaves `status="new"` with `error` set; the page shows
`byot_assess_failed.html` with a "Try again" button (`POST /byot/{id}/assess`).

**Step 2b, verdict** (`POST /byot/{id}/verdict`, then `record_verdict`). The route collects, for each
rewrite and invented item, key `"<tier>/<id>"`: `agree::<key>` must be `agree` or `disagree` to count;
`reason::<key>`; `keep` = presence of `keep::<key>` (the template ticks it by default). `run_tier` values are
the rewrites to run (all ticked by default). `record_verdict` refuses: no assessment; status `running`/`done`
("Your answers are fixed once the test has run."); any invented key without a verdict ("Say whether you agree
with every invented assumption (N left)."). It keeps only `run_tiers` that name an existing rewrite, cuts
reasons to 300 chars, ignores unknown invented keys, and `keep` defaults to `agree` only when the caller omits
it (the route never omits it). Status is not changed. Note: a missing `tier_agree` is recorded as disagree
(`form.get("tier_agree") == "agree"`); the HTML `required` attribute is the only guard.

**Prompts to run** (`prompts_to_run`): `{"yours": test.prompt}` plus, for each run tier,
`"rewrite-<tier>": rewrite.compose(kept ids)`. `compose` appends kept invented texts as `- <text>` lines after
a blank line; with none kept, the stripped rewrite alone.

**Step 3, rubric.** On `GET /byot/{id}` after a verdict and before approval, if `test.rubric` is empty the
handler calls `run_rubric_draft` (a judge call during a GET; repeated on reload while it keeps failing). The
form has 5 criterion slots (the last two optional). `POST /byot/{id}/rubric` builds criteria from slots with a
non-blank `id_i` and validates `assess.Rubric` (3 to 5, id pattern, all three anchors present). Validation
error message: "Give 3 to 5 criteria, each with a lowercase id (letters, digits, hyphens) and all three
anchors." `approve_rubric` refuses when `running`/`done`; sets `rubric_approved=True`; sets `status="ready"`
if a verdict exists. The app path does not run `_check_rubric` (unique ids): duplicate criterion ids are
accepted from the form (see section 10). Empty anchor strings pass the model (only key presence is checked).

**Step 4, run** (`POST /byot/{id}/run`). Chosen models are the form's `model` values that are in the
configured part C list. `plan_run` refuses: already `running`/`done` ("This test has already run."); no
verdict; rubric not approved; not 2 or 3 models ("Choose 2 or 3 models."). It writes `plan` (repeats 3,
`judge_is_tested`, `judge_family_tested`) and `status="running"`. A job with `total = prompts x models x
repeats` runs `run_test` with `workers=settings.concurrency`.

**Each answer** (`byot._one`): message = prompt + (blank line + files block, each file as
`File: <name>` and a fenced block) when files exist; one user message, `meta={"role": "custom_answer"}`.
Backend error: `status="error"`, label `error`, no judge. Otherwise output, chars, tokens, latency, stop,
served model; status from stop (`end` -> ok, `refusal` -> refused, `max_tokens` -> max_tokens, else ok);
the check (if any) sets `score` and `check_details`; label `synthetic` if the usage is synthetic, else
`checked` with a check, else `ai-judged`. Then the judge always runs:
`judge_request(test.prompt, test.files, output, test.rubric, judge)`; the judge sees the student's own prompt
and files and the answer, never the model or the prompt label. `judge["self_preference"] = judge.family ==
model.family`. Judge score is in [0, 1]: mean of `(criterion score - 1) / 4`.

**Step 5, summary and closing the loop.** Primary measure per run: the check score if the test has a check,
else the judge score (spec section 7.1). `close_the_loop`: if `recommended_tier == tier` -> `no-change`; if the
recommended rewrite or the student's prompt has no score -> `not-run`; else `higher` if rewrite > yours + 0.05,
`lower` if rewrite < yours - 0.05, else `same`. The results page shows `.good` styling for `higher`, notes when
the judge was tested (`judge_is_tested`) or shares a family (`judge_family_tested`), and counts runs whose
judge score is null ("left blank, not guessed").

**State machine** (`byot_page`, lines 317-340, evaluated in this order):

| Condition | Template | Step |
|---|---|---|
| no `assessment` | `byot_assess_failed.html` | 2 |
| no `verdict` | `byot_assessment.html` | 2 |
| not `rubric_approved` (draft first if no `rubric`) | `byot_rubric.html` | 3 |
| `status == "ready"` | `byot_run.html` | 4 |
| otherwise | `byot_results.html` (refresh 2 s while the job runs) | 5 |

If the server restarted during a run, `status` stays `running` with no job; the results page says the run was
interrupted and shows finished runs. There is no way to resume or rerun it (see section 10).

**Retention and purge.** `expires = created + retention_days`. `Store.purge_expired(now)` deletes every
`CustomTest` with `expires <= now` and all `runs` rows with `task == "custom:<id>"` (naive SQLite datetimes
are treated as UTC). It runs at app startup and from `prompt-lab byot purge` (README recommends daily cron).
Between purges, an expired test is still served: `get_test` does not check `expires`.

### 6.3 Leaderboards (app side only)

- `/discovery?questions=<set>`: iterate `collected`; keep `kind == "discovery-score"` with that `question_set`;
  later rows overwrite earlier per team; `leaderboard()` ranks (more correct, then fewer tokens per correct;
  ties share a place). Set links: every set seen plus `heldback` and `practice`. Question columns: ids in
  first-seen order. Refresh 10 s.
- `/verify?reports=<set>`: `verify_key(set)` loads the kit from `settings.verify_config` and returns its key,
  or `None` on `SetupError`, `OSError` or `ValueError`. Without a key: "no key" note and no rows. With a key:
  `board_rows(all submissions for the set, key)`. With `PROMPTLAB_VERIFY_REVEAL=1` the page adds a column per
  key entry (id, and the fault name or "right") and each team's verdict and correctness per report.
- `/verify/submit`: validate; 409 if no key for the set (nothing stored); store; return the team's row
  counts only.

### 6.4 Custom checks

- `expected`: normalize both (collapse whitespace, strip, lowercase); score 1.0 if the expected value is a
  substring of the answer, else 0.0; details `{expected, found}`.
- `phrases`: same normalization; score = found / total, rounded to 4 places; details `{found, missing}`.
- `command`: a `TemporaryDirectory(prefix="promptlab-check-")` holding `answer.txt` and each attached file
  (basename only); `subprocess.run(["bash", "-c", command], cwd=tmp, env=scrubbed_env(), capture_output=True,
  text=True, timeout=30)`. Exit 0 -> 1.0 else 0.0; details `{exit_code, output: last 2000 chars of stdout +
  stderr}`. Timeout -> 0.0, `{exit_code: None}`, error "the command took longer than 30 s".
  `scrubbed_env()` keeps only `PATH`, `HOME`, `LANG`, `TMPDIR`, `SYSTEMROOT` and sets
  `PYTHONDONTWRITEBYTECODE=1`, `PYTHONHASHSEED=0` (`promptlab/sandbox.py:19-27`).
- Guard: `create_test` refuses `kind == "command"` unless `allow_command_checks` (from
  `PROMPTLAB_ALLOW_COMMAND_CHECKS`). The form shows the command option and field only when it is on. The guard
  is checked at creation only; a test created while it was on still runs its command after it is turned off.

### 6.5 Templates

All extend `base.html`, which provides inline CSS tokens, a header nav (Class kit, Bring your own test; plus
Projector, Discovery leaderboard and Verification leaderboard when `settings.collector`), and a replay banner
when `replay`. Every page receives `settings` and `replay`.

| Template | Shows | Context needed (besides `settings`, `replay`) | Posts to |
|---|---|---|---|
| `index.html` | Two panels (class kit, own test), study and retention notes | `profile`, `judge`, `study`, `study_synthetic` | - |
| `class_form.html` | Reference prompts per task, own-prompt fields, harness option | `profile`, `references` (task -> variant -> text) | `POST /class`: `student` (maxlength 64), `own_<task>`, `harness_round=1` |
| `class_run.html` | Progress (refresh 2 s), skipped list (first 6), per-task chart and table, harness table and live request counter, download and submit | `sid`, `job`, `running`, `runs`, `charts`, `tables`, `harness`, `profile`, `study`, `study_synthetic` | `POST /class/{sid}/submit` (button only when `collector` or `collector_url`) |
| `projector.html` | Count of files, per-task room chart, mean table; refresh 10 s | `students`, `charts`, `rows` | - |
| `message.html` | Title, text, back link | `title`, `text`, `back` | - |
| `_steps.html` | Step pills 1..5, current marked `aria-current="step"` | `step` (set by the including template) | - |
| `byot_new.html` | Prompt, files, check kind, student | `error`, `values` (`prompt`, `student`, `check_kind`, `expected`, `phrases`, `command`) | `POST /byot` multipart |
| `byot_assess_failed.html` | `test.error` or "No assessment yet." | `test` | `POST /byot/{id}/assess` |
| `byot_assessment.html` | Prompt, tier and scores, missing info table, each rewrite with invented items | `test`, `assessment`, `tier_meaning`, `tiers`, `expires`, optional `error` | `POST /byot/{id}/verdict` |
| `byot_rubric.html` | 5 criterion fieldsets prefilled from the draft | `test`, `rubric` (dict or empty), optional `error` | `POST /byot/{id}/rubric` |
| `byot_run.html` | Prompts that will run, model checkboxes, judge notice | `test`, `prompts`, `choices` (ModelConfig list), `judge`, `error` | `POST /byot/{id}/run` (`model` multi) |
| `byot_results.html` | Progress (refresh 2 s), loop verdict, judge notices, summary table, answers with criterion evidence, export links, deletion date | `test`, `job`, `runs`, `running`, `summary`, `judge_failed`, `expires` | GET export links |
| `discovery_board.html` | Ranked table, per-question cells with trap names; refresh 10 s | `rows`, `question_ids`, `questions`, `sets` | - |
| `verify_board.html` | Ranked table; per-report columns only when `reveal`; refresh 10 s | `rows`, `has_key`, `reports`, `sets`, `reveal`, `key_rows` | - |

Accessibility features in templates: `lang="en"`, labelled inputs, `role="status"` on progress, `role="alert"`
on errors, `<progress>`, `scope` on table headers, captions, scrollable regions with `tabindex="0"`, focus
outline `3px solid #f59e0b`, charts with title, desc and an adjacent data table.

---

## 7. Configuration

All from environment variables, read once by `Settings.from_env()` at app creation (`settings.py:56-83`).
Flags accept `1`, `true`, `yes`, `on` (case-insensitive) as true; anything else is false.

| Variable | Default | Parsing and validation |
|---|---|---|
| `PROMPTLAB_DB_URL` | `sqlite:///<prompt-lab>/data/lab.db` | Any SQLAlchemy URL; SQLite parent folder created. `prompt-lab serve --db URL` sets this variable |
| `PROMPTLAB_MODELS` | `config/models.yaml` | Path |
| `PROMPTLAB_CLASS_PROFILE` | `class` | Profile name (`config/<name>.yaml`) or a path with a suffix. Unknown models in it stop startup |
| `PROMPTLAB_JUDGE` | `study` profile's `judge.primary` (`opus-5` in `config/study.yaml`) | Model id; unknown id gives no judge silently (part C then answers 503) |
| `PROMPTLAB_BYOT_MODELS` | `study` profile's models | Comma list; unknown ids silently dropped |
| `PROMPTLAB_REPLAY` | off | `1/true/yes/on`: newest `results/study-*.json`, else `SystemExit` at startup; `0/false/no/off` or empty: off; any other value: a file path (not checked until `Recorded` reads it) |
| `PROMPTLAB_STUDY_RESULTS` | the replay file, else newest `results/study-*.json`, else none | Path; ignored silently if not a file |
| `PROMPTLAB_RETENTION_DAYS` | 30 | `int()`; a non-integer stops startup; no range check |
| `PROMPTLAB_ALLOW_COMMAND_CHECKS` | off | Flag |
| `PROMPTLAB_COLLECTOR` | off | Flag; gates `/collect`, `/projector`, `/discovery*`, `/verify*` |
| `PROMPTLAB_COLLECTOR_URL` | none | Base URL of another app; `/collect` is appended |
| `PROMPTLAB_CONCURRENCY` | 2 | `int()`; values below 1 act as 1 in `run_parallel` |
| `PROMPTLAB_VERIFY_CONFIG` | `prompt-lab/verify/config.yaml` | Path |
| `PROMPTLAB_VERIFY_REVEAL` | off | Flag |

Model endpoints and keys come from variables named in `config/models.yaml` (for example
`PROMPTLAB_GATEWAY_URL`, `PROMPTLAB_GATEWAY_KEY`; README lines 42-45), never from the repository.
`Settings.from_env()` always loads `config/study.yaml` for the defaults, even if both are overridden.
`results/` is empty in this repository (`docs/ENTERPRISE_REBUILD.md` line 174), so by default there is no study
background and `PROMPTLAB_REPLAY=1` fails at startup until a study is exported.

**Command line** (`promptlab/cli.py:115-131`): `prompt-lab serve [--host 127.0.0.1] [--port 8000] [--db URL]`
runs `uvicorn.run("promptlab.app:create_app", factory=True, host, port, workers=1)`. Also
`uvicorn --factory promptlab.app:create_app`. `prompt-lab byot purge` and `prompt-lab byot summary` take `--db`.

**Running locally on mock models** (README lines 156-161). `PROMPTLAB_CLASS_PROFILE=class-mock` alone is not
enough for part C: the judge would default to `opus-5` and the part C models to the study's real models. Use:

```bash
cd prompt-lab
pip install -e ".[app,dev]"          # from the internal mirror
PROMPTLAB_CLASS_PROFILE=class-mock PROMPTLAB_JUDGE=mock-judge \
PROMPTLAB_BYOT_MODELS=mock-old,mock-new,mock-judge-2 PROMPTLAB_COLLECTOR=1 \
prompt-lab serve                      # or: python -m promptlab.cli serve ; http://127.0.0.1:8000
```

For a room: `--host 0.0.0.0` on an internal host, one process only.

---

## 8. Tests and checks

Run from `prompt-lab/`: `python -m pytest -q tests/test_l4.py` (18 tests, all passing at the time of writing,
about 4 s, mock models only). The app tests for the challenges are in `tests/test_discovery.py` and
`tests/test_verify.py`. `tests/conftest.py` puts `prompt-lab/` on `sys.path`. Tests use
`fastapi.testclient.TestClient` with `Settings(..., inline_jobs=True, collector=True)` and a temporary SQLite
file.

| Test (`tests/test_l4.py`) | Covers |
|---|---|
| `test_home_and_forms_render` | `/`, `/class`, `/byot`, `/projector` return 200 |
| `test_class_kit_end_to_end` | Own prompt plus harness round: 32 runs, 2 SVG charts, results file fields, `output_ref` null, submit, projector count |
| `test_collector_accepts_only_class_results` | 400 for wrong kind and non-JSON; count returned |
| `test_collector_is_off_unless_turned_on` | 404 for `/projector` and `/collect` |
| `test_replay_mode_needs_no_gateway` | Backends patched to fail; 26 runs, own prompt skipped message, all labels `recorded`, harness sessions replayed, `/byot` refused |
| `test_bring_your_own_test_end_to_end` | Whole part C flow with an expected-value check, verdict validation, rubric validation, model count validation, deleted assumption gone, 12 runs judged, export with and without text |
| `test_a_finished_test_cannot_run_or_change_again` | 400 on rerun and on a new verdict after `done` |
| `test_without_a_check_results_are_ai_judged_only` | No check: score null, measure "AI judge" |
| `test_a_judge_grading_its_own_answers_is_flagged` | `self_preference` per run, page note |
| `test_byot_refuses_command_checks_and_binary_files` | Command guard, non-UTF-8 file, blank prompt, unknown id 404 |
| `test_expired_tests_are_purged_with_their_runs` | `purge_expired` deletes test and runs; page 404 |
| `test_verdict_summary_has_counts_only` | No reason text in the summary |
| `test_assessment_rejects_assumptions_blended_into_the_prompt` | `_check_assessment` rules |
| `test_rewrite_compose_keeps_only_what_the_student_kept` | `compose` output format |
| `test_custom_checks` | expected, phrases, command pass and exit code, validator |
| `test_close_the_loop_outcomes` | higher, lower, same, not-run |
| `test_run_parallel_caps_concurrency_and_keeps_order` | Peak concurrency 2, order kept |
| `test_parallel_harness_sessions_keep_their_own_console` | Threads do not swap `sys.stdout` |

Leaderboard app tests: `tests/test_discovery.py` `test_leaderboard_page` (newest submission wins, sets
filter, 400 for an invalid body) and `test_leaderboard_is_off_without_the_collector`;
`tests/test_verify.py` `test_leaderboard_page_scores_where_the_key_is` (counts-only response, hidden per-report
results until reveal, 400, 409, reveal shows faults), `test_leaderboard_is_off_without_the_collector`, and
`test_a_whole_mock_session_from_baseline_to_leaderboard`.

**Not covered:** `Settings.from_env()` parsing; `PROMPTLAB_COLLECTOR_URL` forwarding and its 502 path;
threaded (non-inline) jobs, the 4-job pool limit and restart behaviour; the assessment-failure page and
`/assess` retry; rubric draft failure; 503 without a judge; file size and count limits; a command check
through the app with the guard on; projector robustness against malformed documents; template escaping;
concurrent students; Postgres.

---

## 9. Invariants and rules that must be kept

1. **One process.** Jobs and their progress live in process memory; run uvicorn with one worker
   (`cli.py:120`, spec 11.4).
2. **Runs stored as they finish.** A restart may lose counters, never finished runs.
3. **Class sessions are isolated** by their `class-<hex>` profile; `/class/{sid}` refuses other prefixes.
4. **Replay never calls a model**, labels everything `recorded`, and refuses own prompts and part C (spec 10.2,
   11.4; enforced by `skipped_in_replay` and `byot_create`).
5. **Class results files carry no outputs** (`output_ref` is null).
6. **Invented requirements stay separate** from rewrite text (`_check_assessment`), every one needs a verdict,
   and the student can delete each before it runs.
7. **The rubric is fixed before any result exists**: `approve_rubric` and `plan_run` order; no change once
   `running` or `done`.
8. **2 or 3 models, 3 repeats** per part C run.
9. **Checks first, then the judge** (`_measure`); the judge never sees the model id or the prompt label;
   self-preference and same-family judging are flagged.
10. **Export without text by default**; text only with `?text=true` (spec 13). The instructor summary is counts
    only.
11. **Expired part C tests are purged with their runs** at startup and by the CLI.
12. **Command checks are off unless the server turns them on.**
13. **Leaderboards store only validated, cut-down documents**; the verify key never leaves the app's machine;
    `/verify/submit` answers with counts only; per-report results are shown only with `VERIFY_REVEAL`.
14. **No JavaScript, no build step**; every chart has a data table beside it.
15. **Never log prompt or output text** (README "Logs").

---

## 10. Gaps, ambiguities and decisions an agent must not make alone

Found in the code (verified with a local `TestClient` run where marked):

1. **A malformed class document breaks the projector** (verified: 500). `/collect` checks only the top level;
   `projector()` indexes `r["task"]`, `r["variant"]`, `r["model"]`, `r["checks"]["score"]` on every run. One bad
   or hostile submission makes `/projector` fail for the whole room until the row is deleted by hand.
2. **Unknown class sessions are not 404 for download and submit** (verified): `GET /class/class-anything/results.json`
   returns an empty document and `POST /class/class-anything/submit` stores it on the collector.
3. **Interrupted part C runs cannot recover.** After a restart `status` stays `running`, no summary is written,
   and `plan_run` refuses a rerun. A recovery path is not designed.
4. **Rubric approved before the verdict** (only by a crafted POST): `status` stays `assessed`, so the page goes
   to the results template with nothing to show and no run form. The route does not require a verdict.
5. **Duplicate criterion ids** are accepted from the rubric form (`_check_rubric` runs only on AI drafts).
6. **Expired tests stay reachable** until the next purge; there is no periodic purge inside the app.
7. **Unbounded growth:** `JobRunner.jobs` is never pruned; `collected` rows and class-kit `runs` (profiles
   `class-*`) have no retention at all, unlike part C (spec 13 only defines part C retention). Not determined
   from the code whether this is intended.
8. **Discovery "newest wins"** relies on `store.all(Collected)` returning rows in insertion order; the query
   has no `ORDER BY` (`store.py:150-152`). True for SQLite in practice; not guaranteed on Postgres.
9. **Silent configuration fallbacks:** an unknown `PROMPTLAB_JUDGE` disables part C with a 503 only at use; unknown
   `PROMPTLAB_BYOT_MODELS` entries are dropped; a missing `PROMPTLAB_STUDY_RESULTS` file is ignored.
10. **Command-check guard is checked at creation only**, not at run time.
11. **Spec vs code:** spec 10.2 says replay serves "recorded responses ... for the reference prompts"; the code
    replays whole runs including harness sessions (spec 11.4 and README agree with the code). Spec 10.3 says
    the student's verdict includes deleting assumptions; the code implements deletion through the "keep"
    checkbox independent of agree/disagree.
12. **`CustomTest.status = "error"`** is documented in a comment but never set.
13. **Column lengths:** `Run.profile` is `String(32)`, `Run.task` `String(64)`; SQLite ignores lengths, Postgres
    enforces them. Current values fit (`class-` + 12 hex; `custom:` + 32 hex).

Decisions that need the course owner (do not decide alone): adding authentication or accounts; retention for
class runs and leaderboard submissions; whether to enable command checks at all on a shared host; whether the
collector should accept documents from other hosts; how to reset a leaderboard between classes (no route
exists; it means deleting `collected` rows).

---

## 11. Security

### 11.1 What the app trusts

- **The environment and config files** (models, profiles, verify config and key): fully trusted.
- **The network position**: the app assumes an internal host and trusted users (module docstring,
  README "There are no accounts").
- **Every client**: there is no authentication, no authorization, no CSRF protection, no rate limiting. Any
  client that can reach the port can start class runs (which spend gateway quota), create part C tests,
  submit to the collector and both leaderboards under any team name (and so displace a team's newest
  submission), and read every leaderboard.
- **Capability URLs**: a part C test is protected only by its 128-bit random id; a class run by its 48-bit
  `class-<12 hex>` id. These ids appear in server access logs (uvicorn logs request paths).

### 11.2 Where student input goes

| Input | Destination | Executed? |
|---|---|---|
| Own class prompt (no length limit) | Sent to models as the variant text | No |
| Part C prompt (<= 20 000 chars) and files (<= 3, <= 200 KB) | Sent to the judge and the tested models; stored in the DB | No |
| Part C command check | `bash -c` on the server, in a temp dir, scrubbed env, 30 s timeout | **Yes**, as the app's OS user, with full filesystem and network access of that user; only when `PROMPTLAB_ALLOW_COMMAND_CHECKS=1` |
| Model output | Stored; rendered in pages; given to command checks as `answer.txt` | Only through a command check the student wrote |
| Collector and leaderboard JSON | Stored; rendered in pages and charts | No |

### 11.3 Rendering and escaping

- Jinja2 autoescape is on for `.html` templates (Starlette `Jinja2Templates`; confirmed with the pinned
  versions). Prompts, outputs, judge quotes, team names, the `questions`/`reports` query values and error
  messages are escaped. Verified: `/discovery?questions=<b>x</b>` renders `&lt;b&gt;`.
- The only `Markup` values are the SVG charts, built by `dot_chart`, which escapes every text with
  `html.escape`. Numbers are formatted floats. Keep this: any new `Markup` or `|safe` must escape its inputs.
- `message.html` renders `err` text from `httpx` errors (escaped).
- No inline scripts; pages use `<meta http-equiv="refresh">` only. No Content-Security-Policy header is sent.

### 11.4 Limits that exist

| Limit | Value | Where |
|---|---|---|
| Part C prompt | 20 000 chars | `byot.MAX_PROMPT_CHARS` |
| Part C files | 3 files, 200 000 chars total; each upload 200 000 bytes; UTF-8 only | `byot.py:37-39`, `app/__init__.py:296-302` |
| Student name | 64 chars (cut) | routes and `create_test` |
| Verdict reasons | 300 chars (cut) | `record_verdict` |
| Command check | 30 s, output kept 2000 chars | `custom_checks.py` |
| Multipart forms | Starlette defaults: 1000 fields, 1000 files, 1 MB per non-file part; file parts spooled, not size-limited by the parser | Starlette 0.41.3 `formparsers.py` |
| Leaderboard payloads | Field limits in `SubmittedScore` and `SubmittedVerdicts` | section 5.3 |
| Gateway calls | `concurrency` per job (2), 4 jobs at once | section 3 |

There is **no** limit on request body size, on the class collector document size, on the number of uploads
read before the 3-file check (each read up to 200 KB), or on the number of class runs or tests a client may
start.

### 11.5 What an enterprise deployment would need (recommendations, not implemented)

None of the following exists in the code. Each is a recommendation for the course owner to approve.

1. **Authentication** in front of the app (enterprise SSO via a reverse proxy, or an app-level login), with an
   instructor role for `/projector`, `/discovery`, `/verify`, and reveal.
2. **A shared secret or per-team token** on `/collect`, `/discovery/submit`, `/verify/submit`.
3. **CSRF tokens** on every POST form.
4. **TLS** at the reverse proxy; bind uvicorn to localhost behind it.
5. **Request size limits** (proxy `client_max_body_size` or middleware) and **rate limits** per client on run
   creation and submissions.
6. **Validate collected class documents fully** (a Pydantic model for each run) before storing them.
7. **Keep command checks off**, or run them in a real sandbox (container or `bwrap`, no network, read-only
   filesystem, CPU and memory limits, separate user).
8. **Access-log hygiene**: drop or hash part C ids in logs; confirm no prompt text is logged (spec 13).
9. **Retention for all student data**: class runs and collected documents too; a scheduled purge job
   (`prompt-lab byot purge`) on long-running servers.
10. **Security headers**: CSP (`default-src 'self'; style-src 'unsafe-inline'`), `X-Content-Type-Options`,
    `Referrer-Policy: no-referrer` (protects capability URLs), `X-Frame-Options`.
11. **Postgres** for a shared host, with backups, and an explicit `ORDER BY` for the leaderboards.
12. **A job queue** (or a persistent status) if more than one worker or restart-safe progress is needed.

---

## 12. Rebuild checklist

Each step ends with a check. Work in `prompt-lab/`.

1. **Dependencies.** Install `.[app,dev]` from the internal mirror with `requirements.lock`.
   Check: `python -c "import fastapi, uvicorn, jinja2, multipart"`.
2. **Engine present.** The core (doc 04) must import: `promptlab.store`, `runner`, `replay`, `judge`, `llm`,
   `harness_adapter`, `study`, `profiles`, `config`. Check: `python -m pytest -q tests/test_runner.py tests/test_l2.py tests/test_l3.py`.
3. **`custom_checks.py`.** Rebuild per sections 4.9 and 6.4. Check: `pytest -q tests/test_l4.py -k custom_checks`.
4. **`assess.py`.** Models, prompts, `_check_assessment`, `_check_rubric`, `assess_prompt`, `draft_rubric`.
   Check: `pytest -q tests/test_l4.py -k "assessment or compose"`.
5. **`byot.py`.** Constants, lifecycle, `_one`, `run_test`, `summarize`, `close_the_loop`, export, summary.
   Check: `pytest -q tests/test_l4.py -k close_the_loop`.
6. **`classkit.py`.** `Item`, `plan`, `skipped_in_replay`, `run_class`, `class_results`.
7. **`app/settings.py`, `app/jobs.py`, `app/charts.py`** per sections 4.3 to 4.5 and 7.
8. **Templates** per section 6.5, extending `base.html`; keep autoescape and the `_steps.html` include with
   `step` set first.
9. **`app/__init__.py`** routes per section 4.2, in the same order of checks inside each handler; keep
   `docs_url=None`, the lifespan shutdown, `app.state` fields.
   Check: `pytest -q tests/test_l4.py` (18 pass), then the app parts of `tests/test_discovery.py` and
   `tests/test_verify.py`.
10. **CLI wiring.** `prompt-lab serve` with `workers=1`; `prompt-lab byot summary|purge`.
    Check: `prompt-lab --help` lists them.
11. **Manual smoke test** with the mock command in section 7: run a class kit with an own prompt and the
    harness round; submit; open `/projector`; walk a part C test to results; download both exports.
12. **Security review** against section 11 before any shared deployment; record which recommendations the
    course owner approved.
