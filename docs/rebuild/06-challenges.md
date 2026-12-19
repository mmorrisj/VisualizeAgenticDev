# 06. The two in-person challenges: Dataset Discovery and Verification

Component reference for rebuilding or changing the Prompt Lab's two team exercises. Read `docs/ENTERPRISE_REBUILD.md` first (it is the map). The intent of each exercise is in `docs/DATASET_DISCOVERY_SPEC.md` and `docs/VERIFICATION_CHALLENGE_SPEC.md`; this file records what the code actually does, with the concrete details those specs leave out.

**Held-back material.** Both challenges contain held-back questions, reports and answer keys. This document describes their structure, location and handling only. It never reproduces their content. Where the generator code holds held-back content (`prompt-lab/promptlab/discovery/synthetic.py` lines 286-320, `prompt-lab/promptlab/verify/synthetic.py` lines 175-248), treat those lines as instructor-only too.

All paths are relative to the repository root unless stated. Line numbers are `file:line` at the time of writing.

---

## Part A. Shared

### A1. Purpose and scope

Two exercises live inside the Prompt Lab package (`prompt-lab/`), not as separate projects:

| Exercise | What teams build | What is scored | Spec |
|---|---|---|---|
| Dataset Discovery Challenge | Settings for four agent tools (`tools.yaml`), catalogue notes (`notes.yaml`), optional Python hooks (`tools.py`) | Whether a scripted or real agent, using the team's tools, answers each question from the right dataset | `docs/DATASET_DISCOVERY_SPEC.md` |
| Verification Challenge | A `checks.py` file of `check_*` functions | Whether the checks flag wrong reports and pass right ones | `docs/VERIFICATION_CHALLENGE_SPEC.md` |

They are **not**: benchmarks, security sandboxes, or part of the static site. The site only shows recorded, reduced demonstrations (section A5).

Other components they touch:

| Component | How |
|---|---|
| Prompt Lab engine (`prompt-lab/promptlab/harness_adapter.py`) | Discovery runs each agent session through `run_agent` with its own tool set |
| Backends (`prompt-lab/promptlab/backends/`) | Model calls; the mock backend scripts the discovery agent and the verification reviewer |
| Store (`prompt-lab/promptlab/store.py`) | Discovery sessions are stored as `Run` rows; both leaderboards store submissions as `Collected` rows |
| Web app (`prompt-lab/promptlab/app/__init__.py`) | `/discovery`, `/discovery/submit`, `/verify`, `/verify/submit` |
| CLI (`prompt-lab/promptlab/cli.py`) | `discovery ...` and `verify ...` subcommands |
| `course/mini-harness` | The agent loop used by discovery sessions (loaded by the adapter) |
| Companion site (`harness-site/`) | Imports demonstration recordings via `harness-site/tools/import_discovery.py` and `import_verify.py` |

### A2. Reuse of the Prompt Lab engine

- **Agent loop.** `run_agent(prompt, model, workdir, *, backend=None, limits=Limits(), meta=None, tools=(), only_these_tools=False, system=None, on_request=None) -> AgentSession` (`promptlab/harness_adapter.py:427`). Discovery passes `tools=toolbox.tools()`, `only_these_tools=True`, its own `system` prompt, and `meta={"role": "discovery", "question": question.model_dump()}` (`promptlab/discovery/session.py:167-169`).
- **`Tool`** is a frozen dataclass `{definition: dict, run: callable(input: dict) -> str}`; raising inside `run` makes a failed tool call (`harness_adapter.py:318-323`).
- **`LabHarness`** (`harness_adapter.py:326-375`): with `only_these_tools`, mini-harness's own tools list is emptied, and any call to a tool not offered returns an error result `there is no tool named ...` instead of running a method. Every call is appended to `call_log` as `{"tool", "input", "failed", "result_chars"}`. Approval prompts are always denied (`ask_user`).
- **`Limits`**: `max_requests=25`, `max_input_tokens=60_000` (`harness_adapter.py:64-67`). A session that reaches either ends with `stop == "hit limit"`.
- **`AgentSession.record(limits)`** (`harness_adapter.py:408-424`) produces the JSON stored as `run.session`: `stop`, `limits{max_requests,max_input_tokens,hit,input_tokens_counted,counted_from}`, `tool_calls`, `tool_calls_failed`, `tools_used`, `final_message`, `per_request`, `messages`, `console`.
- **Mini-harness loading** is guarded by a lock so parallel sessions do not crash while importing it (`harness_adapter.py:84-101`; test `test_mini_harness_loads_safely_from_parallel_sessions`).
- **Parallelism.** `promptlab.runner.run_parallel(jobs, workers=2, on_done=None)` (`promptlab/runner.py:76`) runs callables; results come back in job order.
- **Backends.** `MockBackend.complete` dispatches on `request.meta["role"]` (`backends/mock.py:54-60`): `"discovery"` goes to `backends/mock_discovery.respond`; `"verify_review"` goes to `_custom_verify_review`, which always returns text ending `VERDICT: right` (`backends/mock.py:177-181`). Real backends (`openai_compat.py`, `anthropic_backend.py`) do not read `meta` (only mock and replay do, `backends/base.py:18`).
- **Models.** `config/models.yaml` defines `mock-old` (`mock_quality: low`) and `mock-new` (`mock_quality: high`), both `api: mock`. Both challenges default to `mock-new`.

### A3. The synthetic SQLite databases (generated, not committed)

| File | Built by | Contents | When built |
|---|---|---|---|
| `prompt-lab/data/discovery-synthetic.db` | `promptlab.discovery.synthetic.build().write_database(path)` | The 200 discovery tables | On first use by `discovery.kit.Kit.database` if the file is missing (`discovery/kit.py:87-90`) |
| `prompt-lab/data/verify-synthetic.db` | `promptlab.verify.synthetic.build().write_database(path)` | The same 200 tables plus the 6 verification tables | On first use by `verify.kit.VerifyKit.database` if missing (`verify/kit.py:294-297`) |

- `prompt-lab/.gitignore` ignores `data/` and `*.db`.
- Neither kit checks whether an existing `.db` file is stale. If the generator changes, delete the `.db` files so they are rebuilt.
- `discovery synth` and `verify synth` rewrite the **committed YAML files** only, not the `.db` files.
- Both generators are deterministic from a fixed seed (discovery `SEED = 7`, verify `SEED = 18`). Tests assert the committed YAML equals the generator's output (`test_committed_files_match_the_generator` in both test files).

### A4. The read-only database guard (shared by both challenges)

Both challenges use the classes in `promptlab/discovery/database.py` and `promptlab/discovery/database_postgres.py`. Verification imports them unchanged (`verify/kit.py:228-230, 287`). Details are in Part B, section B6.3. Both use the same environment variable, `DISCOVERY_DATABASE_URL`, by default (`DatabaseConfig.url_env`).

### A5. Demonstration recordings for the site (one paragraph; the site is documented elsewhere)

`python -m promptlab.discovery.demo OUT.json` (`promptlab/discovery/demo.py`) runs eight designs (every combination of `results` few/everything, notes shown/hidden, notes present/absent) once on the three practice questions, against a scratch copy of the synthetic database and a scratch run store, and writes a JSON file of `kind: "discovery-demo"` with `created`, `agent{kind,id,display}`, `catalogue{sha256,datasets}`, `limits{max_requests,max_input_tokens,max_result_chars,max_query_rows}`, `questions` (practice only, without `verify_sql` and `mock`), `designs`, and `sessions` (per design and question: `status`, `stop`, `label`, `requests`, `tokens`, `latency_s`, `session`, `check_details`). `python -m promptlab.verify.demo OUT.json` (`promptlab/verify/demo.py`) runs ten checks (the reference's seven, the baseline's model review, and two deliberately blunt checks defined in `BLUNT`) on the six practice reports and writes `kind: "verify-demo"` with `created`, `reviewer`, `pack{sha256,synthetic,report_set}` (sha256 over `practice.yaml` + `practice-key.yaml`), `budget`, `reports` (with their practice key fields), `checks{id,group,doc}`, `results` per report per check, and `verifiers` (engine scores for named check combinations: `reading`, `every-join`, `every-count`, `nothing`, `reference`, `everything`). The verify demo refuses to record on a non-synthetic database or if any check errors. `harness-site/tools/import_discovery.py --results OUT.json` and `import_verify.py --results OUT.json` reduce these files to `harness-site/content/discovery-results.json` and `verify-results.json`; they refuse a file not recorded on the committed synthetic catalogue or practice pack (by sha256), or one that contains any held-back question or report. Neither demo ever runs held-back material.

### A6. Tests (shared view)

| File | Tests | Covers |
|---|---|---|
| `prompt-lab/tests/test_discovery.py` | 52 functions, 62 collected cases; 3 skipped without PostgreSQL | Generator, search, every hard limit, scoring rules, mock sessions, team folders and hooks, CLI end to end, doctor, export, leaderboard, PostgreSQL |
| `prompt-lab/tests/test_discovery_demo.py` | 18 functions, 31 cases | Demo recording shape and repeatability, import refusals, site content equals engine output, site check rules |
| `prompt-lab/tests/test_verify.py` | 44 functions, 44 cases | Pack shape, generator refusals, budgets, `replace_table`, runner isolation (raise, loop, kill, state, printing), scoring, baseline/reference/starter results, CLI end to end, doctor, submission, leaderboard |
| `prompt-lab/tests/test_verify_demo.py` | 10 functions, 19 cases | Demo shape, no held-back report recorded, import refusals, site content equals engine output |

Run from `prompt-lab/`:

```bash
python -m pytest -q tests/test_discovery.py tests/test_discovery_demo.py tests/test_verify.py tests/test_verify_demo.py
```

At the time of writing: 153 passed, 3 skipped, in about 80 seconds, all offline on the mock model.

**PostgreSQL tests.** Three tests in `test_discovery.py` (`test_postgres_limits`, `test_postgres_superuser_is_reported`, `test_postgres_end_to_end`, lines 742-800) run only when `DISCOVERY_TEST_POSTGRES_URL` is set to an **admin** URL (`test_discovery.py:718-719`). The fixture `pg_reader` loads the synthetic tables with `synthetic.load_into`, drops and recreates a role `discovery_reader` with password `reader` (a test-only value on a disposable test server), grants SELECT on all tables in `public`, and revokes one table to prove the role is the boundary. There are no PostgreSQL tests for the verification challenge; it uses the same database class.

### A7. Instructor guides (structure and purpose only)

| Guide | Sections | Purpose |
|---|---|---|
| `prompt-lab/discovery/INSTRUCTOR_GUIDE.md` | Try it first (no data needed); The leaderboard; Before the course (1 read-only role, 2 catalogue, 3 questions, 4 check it, 5 limits and model, 6 rehearse); Running the session; Debrief; Things that go wrong; What teams' machines send where | The run sheet and preparation checklist. Includes the SQL for a read-only PostgreSQL role |
| `prompt-lab/verify/INSTRUCTOR_GUIDE.md` | Try it first; The leaderboard; Before the course (1 role, 2 config, 3 sixteen reports, 4 where reports come from, 5 check it, 6 budget and model, 7 rehearse, 8 what teams receive); Running the session; Debrief; Things that go wrong; What teams' machines send where | The same for verification, plus the rule that the held-back key stays on the leaderboard machine |

Files with `INSTRUCTOR` in the name must never be published on the student site (`docs/ENTERPRISE_REBUILD.md` section 2).

---

## Part B. Dataset Discovery Challenge

### B1. Purpose and scope

Teams are given questions but not told which of 200 datasets answers them. They design the four tools an agent uses and write catalogue notes. Every team uses the same agent loop, system prompt and model; only the design differs. Intent, timings and expectations: `docs/DATASET_DISCOVERY_SPEC.md` sections 1-7 and 12. As-built notes: section 15.

### B2. File inventory

| Path | Role |
|---|---|
| `prompt-lab/promptlab/discovery/__init__.py` | Defines `DISCOVERY_DIR = LAB_ROOT/"discovery"`, `SYNTHETIC_DIR = DISCOVERY_DIR/"synthetic"` |
| `prompt-lab/promptlab/discovery/catalog.py` | `Column`, `Dataset`, `Catalog` models; `load_catalog`; merging team notes |
| `prompt-lab/promptlab/discovery/search.py` | Keyword search with weights, stop words and simple stemming |
| `prompt-lab/promptlab/discovery/questions.py` | `Question`, `Trap`, `MockPlan`, `MockSlot`; `load_questions` |
| `prompt-lab/promptlab/discovery/database.py` | `SQLiteDatabase` guard, `QueryResult`, `QueryRefused`, `SYSTEM_REFUSAL` |
| `prompt-lab/promptlab/discovery/database_postgres.py` | `PostgresDatabase` guard with the same interface; `plan_relations`; `role_problems` |
| `prompt-lab/promptlab/discovery/tools.py` | `HardLimits`, team settings models, `Toolbox` (the four tools), `HOOKS`, `DesignError` |
| `prompt-lab/promptlab/discovery/session.py` | System prompt, `Design`, `load_design`, `parse_final`, `score_session`, `run_discovery_session` |
| `prompt-lab/promptlab/discovery/score.py` | `score_team`, `SubmittedScore`, `leaderboard`, `rank_key`, `format_score`, `format_log` |
| `prompt-lab/promptlab/discovery/kit.py` | `KitConfig` (config.yaml schema), `Kit`, `load_kit`, `run_team`, `profile_for` |
| `prompt-lab/promptlab/discovery/doctor.py` | `run_checks(kit)`: probes every limit and every question's verification query |
| `prompt-lab/promptlab/discovery/export.py` | `export_catalog(url, schema, counts)`: a starting catalogue from database metadata |
| `prompt-lab/promptlab/discovery/synthetic.py` | The seeded generator of 200 tables and eight questions; `load_into` for any SQLAlchemy database |
| `prompt-lab/promptlab/discovery/demo.py` | Records the site demonstration (section A5) |
| `prompt-lab/promptlab/backends/mock_discovery.py` | Scripted discovery agent |
| `prompt-lab/discovery/config.yaml` | The course setup (committed: synthetic) |
| `prompt-lab/discovery/synthetic/catalog.yaml` | Generated raw catalogue, 200 datasets |
| `prompt-lab/discovery/synthetic/practice.yaml` | Generated practice questions p1-p3 (with answers) |
| `prompt-lab/discovery/synthetic/heldback.yaml` | Generated held-back questions (instructor-only; structure in B5.3) |
| `prompt-lab/discovery/baseline/tools.yaml` | The naive design: returns everything |
| `prompt-lab/discovery/reference/tools.yaml`, `notes.yaml` | A good design, for instructors |
| `prompt-lab/discovery/teams/_starter/tools.yaml`, `notes.yaml`, `tools.py.example` | Template copied by `discovery new` |
| `prompt-lab/discovery/INSTRUCTOR_GUIDE.md` | Instructor guide (A7) |
| `prompt-lab/promptlab/app/templates/discovery_board.html` | Leaderboard page template |
| `prompt-lab/tests/test_discovery.py`, `test_discovery_demo.py` | Tests (A6, B8) |

Note: the spec's tree (section 11.1) shows `discovery/catalog.yaml` and `discovery/questions/`; the code uses `discovery/synthetic/` for both, and adds `kit.py`, `doctor.py`, `export.py`, `demo.py`, `database_postgres.py`.

### B3. Architecture and data flow

```
discovery/config.yaml ──► kit.load_kit ──► Kit{catalog, hard_limits, limits, database (lazy), questions(set)}
                                              │
teams/<team>/ (tools.yaml, notes.yaml,        │
               tools.py?) ──► session.load_design ──► Design{settings, notes, hooks, fingerprint}
                                              │
kit.run_team ── for each question × repeat ──►│ session.run_discovery_session
                                              │   Toolbox(catalog.with_notes(notes), settings, database, hard_limits, hooks)
                                              │   run_agent(question.text, tools=4 tools, only_these_tools=True, system=SYSTEM)
                                              │      ├─ backend: mock_discovery (meta.role="discovery") or a real model
                                              │      └─ each run_query → database.query → QueryResult.tables → toolbox.queried
                                              │   score_session(question, final, queried, stop)
                                              ▼
                                   Store (Run rows, profile "discovery:<set>", variant = team)
                                              │
       discovery score ──► score.score_team ──► format_score / --out JSON
       discovery log   ──► score.format_log
       discovery submit ──► SubmittedScore (counts and names) ──HTTP POST──► app /discovery/submit ──► Collected
                                                                            app /discovery ──► leaderboard()
```

### B4. Interfaces

#### B4.1 Catalogue (`catalog.py`)

| Name | Signature / fields | Notes |
|---|---|---|
| `Column` | `name: str`, `type: str = ""` | |
| `Dataset` | `name: str`, `description: str = ""`, `rows: int \| None = None`, `columns: list[Column] = []`, `blocked: bool = False`, `note: str = ""` | `note` is never in the raw catalogue file; it is merged from the team's notes |
| `Catalog.get(name)` | `-> Dataset \| None` | Case-insensitive, trims whitespace (`catalog.py:26-28`) |
| `Catalog.names()` | `-> set[str]` | Exact names |
| `Catalog.blocked()` | `-> set[str]` | Lower-case names with `blocked: true` |
| `Catalog.with_notes(notes: dict[str,str])` | `-> Catalog` copy | Raises `ValueError` listing up to 5 unknown names (`catalog.py:36-43`). Matching of note keys is **exact and case-sensitive** against `names()` |
| `load_catalog(path)` | `-> Catalog` | Raises `ValueError` on duplicate names, compared lower-case |

#### B4.2 Search (`search.py`)

| Name | Value / signature |
|---|---|
| `FIELDS` | `("name", "note", "description", "columns")` |
| `WEIGHTS` | name 3.0, note 2.5, description 2.0, columns 1.0 |
| `STOP` | 28 common English words (`search.py:17-18`) |
| `words(text)` | Splits CamelCase (`aB` → `a B`), lower-cases, splits on non-alphanumerics; so snake_case splits into parts |
| `_stem(word)` | Drops a final `s` when the word is longer than 3 letters and does not end in `ss` |
| `score(dataset, query_words, search_in)` | Sum over fields in `search_in` of `WEIGHTS[field] * |query_words ∩ stemmed words of field|`. The `columns` field is column names only |
| `search(catalog, query, search_in=FIELDS, max_results=5, include_unmatched=False) -> list[Dataset]` | Drops stop words, stems; ranks by score descending, ties in catalogue order; drops zero scores unless `include_unmatched`; truncates to `max_results` |

#### B4.3 Questions (`questions.py`)

| Model | Fields |
|---|---|
| `Trap` | `dataset: str`, `value: float \| None = None`, `why: str = ""` |
| `MockSlot` | `query: int = 0` (index into `MockPlan.queries`), `right: str \| None = None` (None: nothing is right), `trap: str \| None = None` |
| `MockPlan` | `queries: list[str]`, `slots: list[MockSlot]`, `trap_sql: str = ""` |
| `Question` | `id: str`, `kind: Literal["straightforward","misleading","two-datasets","unanswerable"]`, `text: str`, `answer: float \| None = None` (None means "cannot be answered"), `tolerance: float = 0.0`, `datasets: list[list[str]] = []` (each inner list is one acceptable set), `traps: list[Trap] = []`, `verify_sql: str = ""`, `mock: MockPlan \| None = None` |
| `load_questions(path)` | `-> list[Question]`; `ValueError` on duplicate ids |

#### B4.4 Database guards (`database.py`, `database_postgres.py`)

| Name | Signature | Notes |
|---|---|---|
| `QueryRefused(Exception)` | | Message is shown to the agent or check |
| `QueryResult` | `columns: list[str]`, `rows: list[tuple]`, `truncated: bool`, `tables: list[str]` (lower case, sorted) | |
| `SYSTEM_REFUSAL` | `"the database's own catalogue may not be queried; use the catalogue tools to find datasets"` | |
| `SQLiteDatabase(path, blocked=None, timeout_s=30.0)` | `dialect = "SQLite"` | `FileNotFoundError` if the file is missing |
| `SQLiteDatabase.query(sql, max_rows) -> QueryResult` | | See B6.3 |
| `SQLiteDatabase.tables(sql) -> list[str]` | | Runs `EXPLAIN <sql>` with max_rows 1; the statement is compiled, not executed |
| `PostgresDatabase(url, blocked=None, timeout_s=30.0, schema="public")` | `dialect = "PostgreSQL"` | Requires `psycopg`; rewrites `postgresql://` and `postgres://` to `postgresql+psycopg://`; `pool_pre_ping=True` |
| `PostgresDatabase.query(sql, max_rows, plan_only=False)` | | See B6.3 |
| `PostgresDatabase.tables(sql)` | | `query(sql, 0, plan_only=True).tables` |
| `PostgresDatabase.role_problems() -> list[str]` | | Superuser, or any INSERT/UPDATE/DELETE/TRUNCATE grant in `information_schema.role_table_grants` for `current_user` |
| `plan_relations(plan) -> list[tuple[schema, table]]` | | Walks an `EXPLAIN (FORMAT JSON, VERBOSE)` plan for `"Relation Name"` nodes, first-seen order |
| `SYSTEM_SCHEMAS` | `{"pg_catalog", "information_schema", "pg_toast"}` | |

#### B4.5 Tools (`tools.py`)

| Name | Signature / fields |
|---|---|
| `HardLimits` (frozen dataclass) | `max_query_rows=50`, `allow_sample_rows=False`, `max_sample_rows=5`, `max_result_chars=8000`, `statement_timeout_s=30.0` |
| `SearchSettings` | `search_in: list[name\|note\|description\|columns] = all four`, `max_results: int = 5 (1..500)`, `list_everything: bool = False`, `show: list[description\|note\|rows\|columns] = ["description","note"]`, `max_columns: int = 8 (1..500)` |
| `DescribeSettings` | `show = ["description","note","rows","columns"]`, `max_columns: int = 60 (1..500)`, `types: bool = True` |
| `SampleSettings` | `enabled: bool = False`, `rows: int = 3 (>=1)` |
| `QuerySettings` | `max_rows: int = 20 (>=1)`, `summarise: bool = False` |
| `ToolSettings` | `search`, `describe`, `sample`, `query` (each defaulted) |
| `DesignError(ValueError)` | Shown to the team as is |
| `HOOKS` | `rank(query, datasets) -> list[str]`, `format_search(results) -> str`, `format_describe(dataset) -> str`, `format_query(columns, rows, truncated) -> str` |
| `SUMMARY_ROWS` | 5 |
| `Toolbox(catalog, settings, database, limits=HardLimits(), hooks=None)` | Validates settings against limits and hook names; raises `DesignError` |
| `Toolbox.search_catalog(inp)`, `describe_dataset(inp)`, `sample_rows(inp)`, `run_query(inp)` | Each takes the tool input dict and returns text, or raises `ValueError` (a failed tool call) |
| `Toolbox.tools() -> tuple[Tool, ...]` | The tool definitions offered to the agent |
| `Toolbox.queried: list[list[str]]` | Tables read by each successful `run_query` |

Tool definitions (`tools.py:217-236`): every tool takes one required string argument: `search_catalog(query)`, `describe_dataset(name)`, `sample_rows(name)` (offered only when both `settings.sample.enabled` and `limits.allow_sample_rows`), `run_query(sql)`. The `run_query` description names the dialect and the effective row cap.

#### B4.6 Session (`session.py`)

| Name | Signature / value |
|---|---|
| `CANNOT` | `"cannot be answered"` |
| `SYSTEM` | The fixed system prompt (`session.py:29-39`), formatted with `dialect` and `cannot`. It ends with the required two lines `DATASETS: ...` and `ANSWER: ...` |
| `Design` (dataclass) | `name`, `settings: ToolSettings`, `notes: dict[str,str]`, `hooks: dict`, `fingerprint: str` |
| `DESIGN_FILES` | `("tools.yaml", "notes.yaml", "tools.py")` |
| `load_design(folder) -> Design` | Raises `DesignError` (B6.5) |
| `Parsed` | `datasets: list[str] \| None`, `answer: str \| None` |
| `parse_final(message) -> Parsed` | B6.6 |
| `score_session(question, final_message, queried, stop) -> dict` | B6.6 |
| `run_discovery_session(question, design, model, catalog, database, *, hard_limits=HardLimits(), limits=Limits(), repeat=1, profile="discovery", store=None, backend=None, on_request=None) -> Run` | Runs, scores and stores one session |

#### B4.7 Score (`score.py`)

| Name | Signature |
|---|---|
| `score_team(team, question_set, questions, runs) -> dict` | B5.6 |
| `SubmittedQuestion`, `SubmittedScore` | B5.7 |
| `leaderboard(scores: list[dict]) -> list[dict]` | Sorted by `rank_key`, adds `place`; equal keys share a place |
| `rank_key(score) -> (-correct, tokens_per_correct or inf)` | |
| `format_score(score) -> str` | Text summary, per question with distinct non-correct outcomes |
| `format_log(run, show_results=False) -> str` | One session call by call (B6.8) |

#### B4.8 Kit (`kit.py`)

| Name | Signature |
|---|---|
| `BUILT_IN` | `("baseline", "reference")`; `STARTER = "_starter"` |
| `Kit(config, root)` | Loads the catalogue from `root/config.catalog`; builds `HardLimits` and `Limits` |
| `Kit.database` (property, lazy) | B7 |
| `Kit.question_sets() -> list[str]` | Sorted keys of `config.questions` |
| `Kit.questions(name) -> list[Question]` | `DesignError` if the set is unknown or its file is missing ("not on this machine yet") |
| `Kit.design_folder(team)` | `root/team` for built-ins, else `root/teams/team` |
| `Kit.design(team) -> Design` | `load_design(design_folder(team))` |
| `Kit.check(design) -> Toolbox` | Builds the toolbox once; converts `ValueError` (e.g. unknown note names) to `DesignError` |
| `Kit.new_team(team) -> Path` | Copies `teams/_starter`; refuses names that are not letters/digits/`-`/`_`, start with `_`, or are built-in; refuses an existing folder |
| `load_kit(path=None) -> Kit` | Default `DISCOVERY_DIR/"config.yaml"`; root is the config file's folder |
| `profile_for(question_set) -> "discovery:<set>"` | |
| `run_team(kit, team, question_set, model, store, *, repeats=None, workers=2, on_run=None, backend=None) -> list[Run]` | Loads and checks the design, **deletes the team's earlier runs on this profile**, runs every question `repeats` (default `config.repeats`) times in parallel |

#### B4.9 Doctor, export, synthetic, demo

| Name | Signature |
|---|---|
| `doctor.Check` (dataclass) | `name: str`, `ok: bool`, `detail: str = ""` (reused by verify) |
| `doctor.run_checks(kit) -> list[Check]` | B6.9 |
| `export.export_catalog(url, schema=None, counts=False) -> Catalog` | B6.10 |
| `synthetic.build(seed=7) -> Synthetic` | `Synthetic{catalog, tables: list[Table], practice, heldback}`; `Synthetic.write_database(path) -> Path` |
| `synthetic.Table` (dataclass) | `name`, `description`, `columns: list[(name, sql_type)]`, `rows: list[tuple]` |
| `synthetic.load_into(url, synthetic, schema=None)` | Drops and creates the tables in any SQLAlchemy database |
| `synthetic.render(s) -> dict[str,str]`; `write_files(folder, s=None) -> list[Path]` | The three committed YAML files |
| `demo.record_demo(out, model_id="mock-new", created=None) -> Path`; `demo.main(argv)` | A5 |

### B5. Data formats

#### B5.1 `discovery/config.yaml` (`KitConfig`, `kit.py:36-63`)

| Key | Type | Default | Notes |
|---|---|---|---|
| `catalog` | str | `synthetic/catalog.yaml` | Relative to the config file |
| `database.kind` | `synthetic` \| `sqlite` \| `postgres` | `synthetic` | |
| `database.path` | str | `""` | sqlite only, relative to the config file |
| `database.url_env` | str | `DISCOVERY_DATABASE_URL` | postgres only: the **name** of the variable, never the URL |
| `database.schema` | str | `public` | postgres only (field `schema_name`, alias `schema`) |
| `questions` | map set name → path | `practice: synthetic/practice.yaml`, `heldback: synthetic/heldback.yaml` | |
| `model` | str | `mock-new` | A model id from `config/models.yaml` |
| `repeats` | int ≥ 1 | 2 | Sessions per question |
| `limits.max_query_rows` | int ≥ 1 | 50 | |
| `limits.allow_sample_rows` | bool | false | |
| `limits.max_sample_rows` | int ≥ 1 | 5 | |
| `limits.max_result_chars` | int ≥ 200 | 8000 | |
| `limits.statement_timeout_s` | float > 0 | 30 | |
| `session.max_requests` | int ≥ 1 | 25 | |
| `session.max_input_tokens` | int ≥ 1 | 60000 | |

The committed file sets every value to its default explicitly.

#### B5.2 Raw catalogue (`synthetic/catalog.yaml`)

Header comment, then `datasets:` list. Each entry: `name`, `description` (may be `''`), `rows` (int), `columns` (list of `{name, type}`), `blocked` (bool). The `note` field is excluded when written. Example (first entry of the committed file):

```yaml
- name: tbl_fac_cleaning_rota
  description: cleaning rota
  rows: 15
  columns:
  - name: id
    type: INTEGER
  - name: fy
    type: INTEGER
  ...
  blocked: false
```

The committed synthetic catalogue has 200 datasets and **none is blocked**.

#### B5.3 Question files

`practice.yaml` and `heldback.yaml` share one format: header comment, `questions:` list of `Question` (B4.3) with every field written, including `answer`, `verify_sql` and `mock`. Practice example (committed, safe to show):

```yaml
- id: p2
  kind: misleading
  text: How many orders were placed in the second quarter of 2026?
  answer: 114.0
  tolerance: 0.0
  datasets:
  - - sls_ord_hdr
  traps:
  - dataset: orders_export_full
    value: 125.0
    why: an export that repeats some 2026 orders
  verify_sql: SELECT COUNT(*) FROM sls_ord_hdr WHERE ord_ts >= '2026-04-01' AND ord_ts < '2026-07-01'
  mock:
    queries:
    - orders placed 2026
    slots:
    - query: 0
      right: sls_ord_hdr
      trap: orders_export_full
    trap_sql: SELECT COUNT(*) FROM orders_export_full WHERE placed_at >= '2026-04-01' AND placed_at < '2026-07-01'
```

Practice: `p1` straightforward, `p2` misleading, `p3` two-datasets.

**Held-back structure only.** `heldback.yaml` holds five questions with ids `h1`-`h5`, the same fields as above, and kinds: one straightforward, two misleading, one two-datasets, one unanswerable (asserted by `test_synthetic_catalogue_shape`). The unanswerable one has `answer: null`, empty `datasets` and empty `verify_sql`. Because a team scores itself, the held-back file includes answers; with real data it is handed out only at the scored run (spec section 4; config comment on line 9).

#### B5.4 Team folder

| File | Format |
|---|---|
| `tools.yaml` | A `ToolSettings` mapping (B4.5). Empty or missing means defaults. Unknown keys are ignored by pydantic (not refused) |
| `notes.yaml` | Mapping of exact dataset name → note text. Empty file or `{}` is allowed. `None` values become `""` |
| `tools.py` | Optional. Any of the four `HOOKS` functions. The starter ships `tools.py.example` (not loaded until renamed) |

Committed designs:

| Design | Settings | Notes |
|---|---|---|
| `baseline` | search `max_results: 200`, `list_everything: true`, `show: [description, rows, columns]`, `max_columns: 500`; describe same show, `max_columns: 500`; query `max_rows: 50` | none |
| `reference` | search all fields, `max_results: 5`, `show: [note, description]`; describe `show: [note, description, rows, columns]`, `max_columns: 40`; query `max_rows: 20` | 14 notes, one per core table |
| `teams/_starter` | The defaults, written out with comments; `sample.enabled: false` | `{}` |

#### B5.5 Run rows (`store.Run`) written by a session

| Field | Value |
|---|---|
| `profile` | `discovery:<set>` from the CLI, `discovery` by default, `discovery-demo` in the demo |
| `mode` | `discovery` |
| `task` | `discovery:<question id>` |
| `variant` | design name (team) |
| `model`, `gateway_id`, `effort`, `repeat`, `prompt` (question text) | |
| `latency_s`, `tokens`, `requests`, `stop`, `served_model`, `error`, `output`, `chars_sent`, `chars_received` | From `AgentSession` |
| `session` | `AgentSession.record(limits)` plus `call_log`, `datasets_queried` (= `toolbox.queried`), `design_fingerprint` |
| `status` | `error` if the agent errored; else `hit_limit` if `stop == "hit limit"`; else `ok` |
| `score` | 1.0 or 0.0 |
| `check_details` | The `score_session` dict (B6.6) |
| `label` | `synthetic` if usage is synthetic (mock), else `checked`; `error` on error |

#### B5.6 Score file (`score_team`, written by `discovery score --out`)

`format: 1`, `kind: "discovery-score"`, `team`, `question_set`, `model` (sorted list), `synthetic` (bool), `sessions`, `sessions_expected` (= questions × max repeat seen), `correct`, `tokens_total` (None if any scored run lacks integer input/output), `tokens_per_correct` (rounded int or None), `chars_per_correct`, `requests_per_session` (mean, 2 dp), `failed_tool_calls`, `hit_limit`, `errors`, `design_fingerprints` (sorted), `one_design` (bool), and `questions`: list of `{id, kind, sessions, correct, outcomes: list[str], traps: list[str]}`. Tokens per run = input + output + cache_read + cache_write (integers only). Runs with `status == "error"` are excluded from scoring but counted in `sessions` and `errors`.

#### B5.7 Leaderboard payload (`SubmittedScore`, `score.py:254-280`)

| Field | Constraint |
|---|---|
| `format` | `1` |
| `kind` | `"discovery-score"` |
| `team` | 1-64 chars, `^[A-Za-z0-9_-]+$` |
| `question_set` | ≤ 32 chars, same pattern |
| `synthetic` | bool |
| `sessions`, `sessions_expected`, `correct` | int 0..1000 |
| `tokens_per_correct` | int ≥ 0 or null |
| `requests_per_session` | float ≥ 0 or null |
| `failed_tool_calls`, `hit_limit`, `errors` | int ≥ 0 |
| `one_design` | bool |
| `questions` | ≤ 50 of `{id ≤32, kind ≤32, sessions 0..100, correct 0..100, traps: ≤10 strings}` |

Anything else (outcome texts, `model`, tokens totals, fingerprints) is dropped by `model_dump()` on both sides. The app returns `{"ok": true, "team", "question_set"}`.

#### B5.8 CLI output

- `check`: `<team>: ok. <N> notes; tools: <names>[; tools.py: <hooks>]`.
- `run`/`baseline`: one line per session: `<qid> run <n>  <stop>  requests <n>  <verdict>`, then the score.
- `doctor`: `ok  ` or `FAIL` per check, details under failures, then `doctor: all N checks passed` or `N problem(s)`. Exit 1 on failure. On the committed setup: 21 checks.
- Design problems print `design problem: <message>` and exit 2.

### B6. Behaviour and algorithms

#### B6.1 The synthetic generator (`synthetic.py`)

1. `rng = random.Random(7)`.
2. `_core(rng)` builds 14 core tables (`synthetic.py:98-194`): `sls_ord_hdr`, `orders_export_full`, `orders_archive`, `cust_dim`, `customers_billing`, `customers_2023_snapshot`, `support_tickets`, `helpdesk_legacy`, `product_catalog`, `products_old_pricelist`, `inv_stock_daily`, `stock_levels_monthly`, `fin_refunds`, `ops_turnaround_times`. The systems of record have opaque names and thin or empty descriptions; look-alikes have inviting names (module docstring). Planted kinds (docstring lines 7-13): a duplicated export, a second "customers" system with several accounts per customer, a monthly rollup that disagrees with daily data, an old price list with outdated categories, and a table that looks relevant to a question nothing answers. Timestamps are ISO text (`YYYY-MM-DDTHH:MM:00Z`); money is integer cents.
3. `_distractors(rng, 186, taken)` fills to `TOTAL_DATASETS = 200` from `AREAS` (9 business areas × 6-7 entities) and 8 naming `STYLES`, each with `id` plus 3-7 columns from `COLUMN_POOL`, 5-15 rows, and a description drawn from `DESCRIPTIONS` (often empty, sometimes "DO NOT USE" or "(old, see v2)"). Raises `RuntimeError` if names run out.
4. All tables are shuffled so position in the catalogue says nothing.
5. Tables are loaded into in-memory SQLite and `_questions(db)` builds the eight questions. **Every answer and every trap value is computed by running SQL**, never typed. An `assert` fails generation if a trap gives the right answer.
6. The catalogue is built from the tables (row counts are `len(rows)`).

`render` writes the three YAML files with the header `# Generated by promptlab.discovery.synthetic (seed 7). Do not edit: regenerate.`

Which core table answers or traps which **held-back** question is held-back content; it is in `heldback.yaml` and `synthetic.py:286-320`. Do not copy it into student-visible material.

#### B6.2 Search tool (`Toolbox.search_catalog`, `tools.py:163-182`)

1. If a `rank` hook exists: call it with the query and plain dicts of every dataset; it must return a list, else a failed call. Names are lower-cased, de-duplicated keeping order, unknown names dropped, capped at `max_results`.
2. Else: `search(catalog, query, search_in, max_results, list_everything)`.
3. No result: `"No datasets matched. Try other words."`
4. If a `format_search` hook exists, its text is used (capped).
5. Else each result is `[i] <name>` followed by indented `rows:`, `description:`, `note:`, `columns:` lines for the fields in `show` that are non-empty. Columns show at most `max_columns` names, with `(+N more)`. Search results never show types; describe shows `name type` when `types` is true. Note: the order of lines is fixed (rows, description, note, columns), regardless of the order in `show`.
6. The text is passed through `_cap`.

`_cap(text)`: if longer than `max_result_chars`, keep the first `limit - len(note)` characters and append `\n[cut: N more characters were removed; ask for less]` (`tools.py:118-123`). The mock agent detects `[cut:`.

#### B6.3 The guards in detail

**SQLite** (`database.py:61-104`):

1. Strip whitespace and trailing `;`. Empty → `QueryRefused("the query is empty")`.
2. Open the file read-only by URI (`?mode=ro`), `PRAGMA query_only = ON`.
3. An authorizer allows only `SELECT`, `READ`, `FUNCTION`, `RECURSIVE`. A `READ` of a blocked table, or of any table starting with `sqlite_`, is denied. Every other table read is recorded (lower case).
4. A progress handler (every 5000 VM steps) interrupts once `timeout_s` has passed.
5. `fetchmany(max_rows + 1)`; `truncated` is true when more than `max_rows` came back.
6. Errors map to messages: the first authorizer refusal; `the query ran longer than N seconds and was stopped`; `send one statement at a time` (sqlite3 refuses multiple statements); else `SQL error: <msg>`.
7. `tables` is sorted because planner order varies.

**PostgreSQL** (`database_postgres.py:178-221`):

1. Strip; empty refused; any `;` remaining refused (`send one statement at a time ...`).
2. New connection and transaction: `SET TRANSACTION READ ONLY`, `SET LOCAL statement_timeout = <ms>`, `SET LOCAL search_path = "<schema>"`.
3. `EXPLAIN (FORMAT JSON, VERBOSE) <sql>` (not executed); `plan_relations` lists relations. A relation in a system schema → `SYSTEM_REFUSAL`. Names in the exercise's schema are bare, others are `schema.table`, lower case. A blocked name → `the dataset X may not be queried`.
4. `plan_only` returns the tables without running the query.
5. Execute; a statement that returns no rows → `only read queries are allowed`.
6. Errors: `QueryCanceled` → timeout message; `ReadOnlySqlTransaction` → `only read queries are allowed`; `InsufficientPrivilege` → `the database refused that: this role may only read the datasets it has been granted`; anything else → `SQL error: <first line>`.
7. The transaction is **always rolled back**.
8. A plain view is planned as its underlying tables, so its name never appears in `tables`. Datasets should be tables or materialized views.

These are the engine's guards, **not the security boundary**; the database role is (module docstring, lines 113-116).

#### B6.4 The other tools

- `describe_dataset`: unknown name → failed call `there is no dataset named 'X'; use search_catalog to find names`. Hook `format_describe` replaces the text. Else name plus the `show` lines (with types if `types`), plus `This dataset may not be queried.` for a blocked dataset.
- `sample_rows`: refused unless both team setting and hard limit allow it. Runs `SELECT * FROM "<name>" LIMIT n` with `n = min(settings.sample.rows, limits.max_sample_rows)`.
- `run_query`: `max_rows = min(settings.query.max_rows, limits.max_query_rows)`. A refusal becomes a failed call. On success the tables read are appended to `queried`. Hook `format_query(columns, rows as lists, truncated)` replaces the text. Else a tab-separated table: header line, rows (`NULL` for None), then notes: when truncated `(only the first N rows are shown; ask for an aggregate, not raw rows)`; when `summarise` and more than 5 rows `(<n>[+] rows; the first 5 are shown)`. No columns → `(the statement returned nothing)`; no rows → header plus `(no rows)`.
- Hooks receive copies (`Dataset.model_dump()`, lists of rows already capped), never the database. Any exception in a hook becomes `ValueError("the design's tools.py failed in <hook>: <Type>: <msg>")`, i.e. a failed tool call, not a crash.

#### B6.5 Loading a design (`load_design`, `session.py:56-93`)

1. Missing folder → `DesignError`.
2. Read whichever of `tools.yaml`, `notes.yaml`, `tools.py` exist; the fingerprint is the first 12 hex digits of SHA-256 over `name\0content\0` for each present file in that order.
3. YAML errors → `<team>/<file> is not valid YAML at line N: <problem>`.
4. Pydantic errors in `tools.yaml` → `<team>/tools.yaml: <loc>: <msg>; ...`.
5. `notes.yaml` that is not a mapping → error.
6. `tools.py` is imported as module `discovery_design_<fingerprint>`; an import exception → `could not be loaded`. Only callables named in `HOOKS` are kept.
7. The `Toolbox` constructor (via `Kit.check`) then refuses: `query.max_rows` over the limit; `sample.enabled` when the course turns samples off; `sample.rows` over `max_sample_rows`; hook names not in `HOOKS` (unreachable from `load_design`, which filters); note keys that are not dataset names.

#### B6.6 Parsing and scoring one session

`parse_final(message)`: for each of `DATASETS` and `ANSWER`, find every line matching `^\s*\**LABEL\**\s*:\s*(.*?)\s*$` (case-insensitive, multiline); the **last** wins; strip `*` and backticks. `DATASETS` of `none` or empty → `[]`; otherwise split on commas, strip quotes and backticks, lower-case.

`_number(text)`: removes thousands commas (`1,284` → `1284`), takes the first `-?\d+(\.\d+)?`.

`score_session` (`session.py:121-154`) returns `{correct, value_ok, datasets_ok, finished, answer, declared, queried, trap, why}`:

1. `queried` = sorted union of tables from every successful `run_query`.
2. Not finished (`stop != "finished"`) → wrong, `why = "the session did not finish (<stop>)"`.
3. Missing either line → wrong.
4. `refused` = the answer contains `cannot be answered` (case-insensitive).
5. Unanswerable question: `value_ok = refused`; `datasets_ok = refused and declared == []`.
6. Answerable: `value_ok` = not refused and `|number - answer| <= tolerance`. `datasets_ok` = the declared set equals one acceptable set **and** every declared dataset was actually queried in the session.
7. Trap: the first trap whose dataset was declared or queried, when `datasets_ok` is false.
8. `correct = value_ok and datasets_ok`. `why` for wrong sessions, in priority: `fell into a trap: <why>`; `said it cannot be answered, but it can`; `the right value from the wrong dataset`; `the wrong value`; `the wrong dataset and the wrong value`.

A right number from the wrong dataset scores zero (spec section 6.1).

#### B6.7 The mock discovery agent (`backends/mock_discovery.py`)

Reads `request.meta["question"]` (the full question including `mock`, `verify_sql` and the answer; mock only). It rebuilds the transcript of finished tool calls and decides the next step:

- **`mock_quality` low (`mock-old`)**: one search with the first planned query; if nothing listed, answer "cannot be answered"; else `SELECT COUNT(*) FROM "<first result>"` and answer with that count.
- **`mock_quality` high (`mock-new`)**:
  1. Run every planned search.
  2. If any search result contains `[cut:`, describe every listed dataset one at a time (this exhausts the token budget with the baseline design), then answer "cannot be answered".
  3. Otherwise, per slot, look at the top 5 results (`TOP = 5`), parsed with `RESULT = ^\[(\d+)\] (\S+)\n((?:    .*\n?)*)`; a result "has a note" if its block contains `    note:`. Take the right dataset if it has a note; otherwise whichever of right and trap ranks first; if neither is listed, give up ("cannot be answered"). For an unanswerable slot, take the trap unless it carries a note.
  4. Describe each chosen dataset, run `trap_sql` if any trap was chosen, else `verify_sql`, then answer with `DATASETS:` and `ANSWER:` lines (value from the last line's first cell, `.0` stripped). A failed query → "cannot be answered".
- Usage is estimated (`estimate_tokens`) and marked `synthetic=True`.

Results on the committed setup (from tests and the instructor guide): baseline hits the token limit on all questions; starter defaults (no notes) get the two straightforward questions only (2 of 6 practice sessions); reference gets all eight. The mock is a script; its results prove the pipeline, not model behaviour.

#### B6.8 The log reader (`format_log`)

Header (`team · question · run · model`), question text, then per call: index, tool, JSON input (first 200 chars), `ok`/`FAILED`, characters returned; with `--results`, up to 40 lines of each tool result. Then requests, input and output tokens, input per request, how it ended (with the limit hit), the final message, datasets queried, and the verdict with its reason. It **never prints the expected value** (test `test_log_reader_shows_calls_sizes_and_verdict_but_not_the_answer`).

#### B6.9 Doctor (`doctor.run_checks`)

All probes are harmless (write probes match no rows). In order:

1. Every non-blocked dataset answers `SELECT 1 FROM "<name>" LIMIT 1` (failures list up to 5, with advice).
2. Against the first open dataset: DELETE refused; UPDATE refused; `SELECT 1; SELECT 2` refused; the database's own catalogue refused (`SELECT name FROM sqlite_master` or `SELECT table_name FROM information_schema.tables`).
3. A slow query (`WITH RECURSIVE` infinite count, or `SELECT pg_sleep(5)`) stopped by a copy of the database with a 0.2 s (SQLite) or 0.3 s (PostgreSQL) timeout; the message must contain `longer than`.
4. The row cap: `SELECT *` on the first dataset with more rows than the cap returns exactly the cap and `truncated`.
5. Up to 20 blocked datasets are refused.
6. `role_problems()` if the database has it (PostgreSQL).
7. For every question set present: datasets in acceptable sets exist in the catalogue; for answerable questions with `verify_sql`, the query runs, still gives the recorded answer within tolerance, and reads exactly one acceptable set of tables. A missing question file becomes a failed check, not a crash.

#### B6.10 export-catalog (`export.py`, CLI `cli.py:158-176`)

Requires `database.kind: postgres` and the URL variable set. Lists tables (plus materialized views on PostgreSQL) in the schema, sorted; table comments become descriptions (whitespace collapsed); columns with SQLAlchemy type strings; row counts from `pg_class.reltuples` estimates, or exact `COUNT(*)` with `--counts`. Writes YAML (default `catalog.yaml` in the current directory, or `--out`) and tells the instructor to mark blocked datasets by hand. It lists what exists whether or not the role may read it.

### B7. Configuration

| Setting | Where | Effect |
|---|---|---|
| `discovery/config.yaml` | B5.1 | The course setup; `--config` overrides the path |
| `DISCOVERY_DATABASE_URL` (or the name in `database.url_env`) | Environment | PostgreSQL URL for a read-only role. Never in a file. Missing → `DesignError("set ... to the database's connection URL ...")` |
| `psycopg[binary]` | Python package | Needed only for PostgreSQL; imported lazily |
| `PROMPTLAB_COLLECTOR=1` | Environment of `prompt-lab serve` | Enables `/discovery` and `/discovery/submit` (404 otherwise) |
| `PROMPTLAB_DB_URL` / `--db` | Environment / CLI | The run store (default `data/lab.db`) |
| `--models` | CLI | Alternative `models.yaml` |
| `PROMPTLAB_HELDBACK_DIR` | Environment (CLI and `serve`) | Held-back questions read from `<dir>/discovery/heldback.yaml` (outside the repository) instead of the config; `synth` writes the held-back file there; `doctor` reports the source and fails if the folder is inside the repository (`promptlab/__init__.py`, `discovery/kit.py` `question_path`) |

`Kit.database`: `postgres` → `PostgresDatabase(url, blocked=catalog.blocked(), timeout_s=statement_timeout_s, schema=...)`; `synthetic` → `LAB_ROOT/data/discovery-synthetic.db`, built if missing; `sqlite` → `root/database.path`.

### B8. CLI actions (`cli.py:134-238`, parser `cli.py:417-431`)

Run from `prompt-lab/` as `python -m promptlab.cli discovery <action>` (or `prompt-lab discovery <action>` when installed). Options: `--team`, `--questions` (default `practice`), `--model`, `--repeats`, `--question`, `--repeat` (default 1), `--results`, `--out`, `--to`, `--counts`, `--config`, plus common `--models`, `--db`.

| Action | Does | Exit codes |
|---|---|---|
| `synth` | Rewrites `discovery/synthetic/{catalog,practice,heldback}.yaml` from the generator | 0 |
| `doctor` | B6.9 | 0 / 1 |
| `export-catalog` | B6.10 | 0 / 2 |
| `new --team T` | Copies the starter | 0 / 2 |
| `check --team T` | Loads the design and builds the tools | 0 / 2 |
| `run --team T [--questions S]` | `run_team`, prints each session, then the score | 0 / 2 |
| `baseline` | `run` with team `baseline` | 0 |
| `score --team T [--out F]` | Scores stored runs; `--out` writes the B5.6 JSON | 0 / 1 (no runs) |
| `log --team T --question Q [--repeat N] [--results]` | B6.8 | 0 / 1 |
| `submit --team T --questions S --to URL` | Posts `SubmittedScore` to `URL/discovery/submit` | 0 / 1 / 2 |

`submit` defaults to `--questions practice` like every action; for the scored run the team must pass `--questions heldback`. The leaderboard page defaults to `heldback`.

### B9. Leaderboard (app)

- `POST /discovery/submit` (`app/__init__.py:179-188`): validates `SubmittedScore`; 400 on invalid; stores `Collected(student=team, document=score.model_dump())`.
- `GET /discovery?questions=heldback` (`app/__init__.py:190-203`): the newest submission per team for that set wins; rows ranked by `leaderboard()`; renders `discovery_board.html` with `rows`, `question_ids`, `questions`, `sets`.
- Ranking: more correct sessions first, then fewer tokens per correct session (None last). Requests, failed calls, limits hit and traps are shown, not ranked.

### B10. Data-handling rules (from code and spec section 9)

- Read-only access, one statement per call, blocked datasets refused, the database's own catalogue refused, a statement timeout, a row cap, and a result-size cap: all enforced by the engine and not reachable from a team folder.
- `sample_rows` is off unless the instructor sets `limits.allow_sample_rows: true`; rows then reach the model gateway.
- Session logs (in the run store) contain query results; they stay on the machine that ran them.
- Only counts and dataset names reach the leaderboard.
- `tools.py` is team Python running unsandboxed on the machine that runs the session. Run sessions on the team's own machine.

### B11. Tests specific to discovery

`test_discovery.py` covers, by name: catalogue shape and kind mix; committed files equal the generator; answers come from the data; search prefers inviting names and notes fix it; search details; unknown note names; read-only (parametrized SQL), one statement, row cap, sample rows off, blocked datasets (parametrized, including CTE and join forms) and their sampling, timeout, result size; `tables` without running; tools report tables really read; settings decide what search shows; forgiving final-line parsing; scoring rules for all kinds; reference answers everything; naive design hits the limit; no notes falls into traps; notes help only if shown; only the four tools exist (a shell call never runs); starter folder; example `tools.py` is valid; design problems in words; fingerprint changes with any file; `rank` hook keeps the result cap; format hooks still capped; broken hook is a failed call; team score; re-run replaces runs; ranking and mixed-design flag; missing held-back file; log reader hides the answer; commands end to end; parallel mini-harness loading; catalogue tables unreadable; doctor passes and finds problems; export; `plan_relations`; leaderboard ranking and places; submissions carry counts only; leaderboard page; off without the collector; a whole mock session from baseline to leaderboard; and the three PostgreSQL tests (A6).

Not covered: a real model; PostgreSQL in default runs; export on SQLite; concurrent submissions; very large catalogues.

---

## Part C. Verification Challenge

### C1. Purpose and scope

Teams receive finished analyses ("reports") that an agent produced: a question, the datasets, the SQL, a value and a write-up. Half are wrong with exactly one fault. Teams write Python checks that flag the wrong ones and pass the right ones. Intent, session plan and expectations: `docs/VERIFICATION_CHALLENGE_SPEC.md` sections 1-6, 11 and 12; as-built notes in section 13.

### C2. File inventory

| Path | Role |
|---|---|
| `prompt-lab/promptlab/verify/__init__.py` | `VERIFY_DIR`, `SYNTHETIC_DIR`, `FAULTS` (the seven fault names) |
| `prompt-lab/promptlab/verify/reports.py` | `Report`, `KeyEntry`, `Fault`; `load_reports`, `load_key` |
| `prompt-lab/promptlab/verify/tools.py` | `Budget`, `BudgetExceeded`, `QueryError`, `Finding`, `Usage`, `replace_table`, `CheckTools` |
| `prompt-lab/promptlab/verify/runner.py` | `ReportResult`, `load_checks`, `worker_main`, `run_report`, `run_reports` |
| `prompt-lab/promptlab/verify/worker.py` | Entry point of the per-report child process |
| `prompt-lab/promptlab/verify/kit.py` | `VerifyConfig` (config.yaml schema), `VerifyKit`, `load_kit`, `SetupError`, saved results |
| `prompt-lab/promptlab/verify/score.py` | Verdicts, scoring, formatting, submission models, leaderboard rows |
| `prompt-lab/promptlab/verify/doctor.py` | Setup checks for reports and keys |
| `prompt-lab/promptlab/verify/synthetic.py` | The seeded pack: 6 extra tables and 16 reports with keys |
| `prompt-lab/promptlab/verify/demo.py` | Records the site demonstration (A5) |
| `prompt-lab/verify/config.yaml` | Course setup (committed: synthetic) |
| `prompt-lab/verify/synthetic/catalog.yaml` | Catalogue of the 6 extra tables |
| `prompt-lab/verify/synthetic/practice.yaml`, `practice-key.yaml` | Six practice reports r01-r06 and their key (handed to teams) |
| `prompt-lab/verify/synthetic/heldback.yaml` | Ten held-back reports (handed out at the scored run) |
| `prompt-lab/verify/synthetic/heldback-key.yaml` | Their key: instructor-only, never on a team's machine |
| `prompt-lab/verify/baseline/checks.py` | One check: a model reads the report |
| `prompt-lab/verify/reference/checks.py` | Seven differential and pattern checks, no model |
| `prompt-lab/verify/teams/_starter/checks.py` | Template: `check_number_matches`, `check_model_review` |
| `prompt-lab/verify/results/<team>--<set>.json` | Saved runs written by `verify run` (two are committed, C5.6) |
| `prompt-lab/verify/INSTRUCTOR_GUIDE.md` | Instructor guide (A7) |
| `prompt-lab/promptlab/app/templates/verify_board.html` | Leaderboard page |
| `prompt-lab/tests/test_verify.py`, `test_verify_demo.py` | Tests |

### C3. Architecture and data flow

```
verify/config.yaml ──► kit.load_kit ──► VerifyKit{catalog = discovery catalog + pack catalog, budget, database (lazy)}
                                            │
verify run --team T --reports S ──► runner.run_reports (4 workers)
        for each report: subprocess  python -m promptlab.verify.worker   (cwd = prompt-lab, fresh interpreter)
             stdin:  {"config", "checks", "report", "model", "models"}
             child:  load kit + checks.py; CheckTools(report, database, catalog, budget, ask_model)
                     for each check_*: fn(report, tools) → finding / error ; events on stdout (JSON lines)
             parent: reads events, enforces STARTUP_SECONDS then budget.wall_seconds, kills the child
        ──► list[ReportResult] ──► kit.save_results → verify/results/T--S.json (with checks fingerprint)
        ──► format_run (score only if the key is on this machine)

verify submit ──► check fingerprint unchanged ──► submission(saved) = verdicts, kinds, costs
        ──HTTP POST──► app /verify/submit ──► key from PROMPTLAB_VERIFY_CONFIG ──► score ──► counts only back
                        app /verify ──► board_rows (per-report detail only with PROMPTLAB_VERIFY_REVEAL=1)
```

### C4. Interfaces

#### C4.1 Reports and keys (`reports.py`)

| Model | Fields |
|---|---|
| `Report` | `id: str`, `question: str`, `datasets: list[str]`, `sql: str`, `value: float`, `writeup: str` |
| `KeyEntry` | `id: str`, `right: bool`, `fault: Fault \| None = None`, `correct_value: float`, `verify_sql: str`, `note: str = ""` |
| `Fault` | `duplicate-rows`, `join-fan-out`, `number-mismatch`, `unit-change`, `date-boundary`, `stale-source`, `dropped-rows` |
| `load_reports(path) -> list[Report]` | `ValueError` on duplicate ids |
| `load_key(path) -> dict[str, KeyEntry]` | `ValueError` unless `fault` is set exactly when `right` is false |

#### C4.2 What a check receives and must return

A check is any module-level callable in `checks.py` whose name starts with `check_`, collected **in definition order** (`runner.py:62-76`). It is called as `fn(report, tools)`:

- `report`: a `Report` (C4.1). Teams see exactly these six fields.
- `tools`: a `CheckTools` (C4.3).

Return value (`_as_finding`, `runner.py:79-84`):

| Returned | Meaning |
|---|---|
| `None` or `False` | No finding |
| `tools.finding(kind, evidence)` (a `Finding`) | A finding; the check's name is attached |
| Any other truthy value (e.g. a string) | A finding of kind `unspecified` with `str(value)` as evidence |

Raising any exception (including `SystemExit`, `KeyboardInterrupt`) records an error `<Type>: <msg> (line N)` and the next check runs. A `BackendError` from `tools.ask` is recorded as `the model call failed: ...`. The report's verdict is `flag` if any check returned a finding, else `pass`.

#### C4.3 Tools a check gets (`tools.py`)

| Member | Behaviour |
|---|---|
| `tools.report`, `tools.catalog`, `tools.budget`, `tools.usage`, `tools.log` | Attributes. `catalog` is a discovery `Catalog`; `catalog.get(name)` returns a `Dataset` with `.columns`, `.rows`, `.description` |
| `tools.query(sql) -> list[tuple]` | Spends one query, then runs through the guard with `budget.query_rows` as the row cap. Refusal → `QueryError(message)`. Logged as `{"tool":"query","sql","ok","rows"\|"error"}` |
| `tools.tables(sql) -> list[str]` | Spends one query. `database.tables(sql)`: SQLite compiles via `EXPLAIN`, PostgreSQL reads the plan. Refusal → `QueryError` |
| `tools.replace_table(sql, table, subquery) -> str` | Static; text substitution (C6.3). Free, not budgeted |
| `tools.ask(prompt) -> str` | One model call. `BudgetExceeded` if no model or `model_calls == 0`, if calls are used up, if `len(prompt) > 40_000` (`MAX_PROMPT_CHARS`), or if input tokens already used reach the budget. Tokens are counted after the call (reported input tokens, or an estimate) |
| `tools.finding(kind, evidence) -> Finding` | `kind` stripped, `unspecified` if empty; evidence stripped |

A refused query **still spends** budget. `BudgetExceeded` and `QueryError` are ordinary exceptions a check may catch.

| Class | Fields |
|---|---|
| `Budget` (frozen) | `queries=20`, `query_rows=50`, `model_calls=3`, `model_input_tokens=20_000`, `wall_seconds=120.0` |
| `Finding` | `kind: str`, `evidence: str`, `check: str = ""` |
| `Usage` | `queries`, `model_calls`, `model_input_tokens` (ints) |

#### C4.4 Runner (`runner.py`)

| Name | Signature / value |
|---|---|
| `STARTUP_SECONDS` | 60.0: allowed for the child to start and load before the report's own clock starts |
| `REVIEW_SYSTEM` | System prompt for `tools.ask`: "You review data analyses. Be direct. Say whether the analysis is right and why." |
| `ReportResult` | `report_id`, `verdict="pass"`, `findings: list[dict]`, `errors: list[{check,error}]`, `checks_run: list[str]`, `detail: list[{check, used, finding, error}]`, `usage: dict`, `timed_out: bool`, `crashed: str`, `seconds: float` |
| `load_checks(path) -> list[(name, fn)]` | `SetupError` if missing, not importable (any `BaseException`), or no checks |
| `worker_main()` | Child: reads one JSON job on stdin; writes JSON events `[kind, payload]`, one per line, to the real stdout; redirects `sys.stdout` to stderr first so a check's prints cannot forge events |
| `run_report(kit, checks_path, report, model_id=None, models_path=None) -> ReportResult` | C6.2 |
| `run_reports(kit, checks_path, reports, model_id=None, models_path=None, workers=4, on_done=None)` | Loads checks once in the parent (fails early), then `run_parallel` over reports |

Events: `ready`, `finding`, `error`, `ran` (`{check, usage, used, finding, error}`), `end`, `fatal`.

#### C4.5 Kit (`kit.py`)

| Name | Signature |
|---|---|
| `VerifyKit(config, root, config_path)` | Catalogue = concatenation of every file in `config.catalogs`; `Budget` from config |
| `.database` | Lazy, C7 |
| `.report_sets()`, `.reports(name)`, `.key(name)` | `reports` raises `SetupError` if the file is missing; `key` returns **None** when no key path is set or the file is not on this machine |
| `.team_folder(team)`, `.checks_path(team)` | `SetupError` if `checks.py` is missing |
| `.fingerprint(team)` | First 12 hex of SHA-256 of `checks.py` bytes |
| `.new_team(team)` | Same name rules as discovery; copies `_starter` without `__pycache__` |
| `.results_path(team, set)` | `root/results/<team>--<set>.json` |
| `.save_results(team, set, results, model=None)`, `.load_results(team, set)` | C5.6 |
| `load_kit(path=None)` | Default `VERIFY_DIR/"config.yaml"` |
| `SetupError(ValueError)` | |

#### C4.6 Score (`score.py`)

| Name | Signature |
|---|---|
| `_norm(kind)` | Lower-case; `_` and `-` to spaces; words joined with `-`. `Duplicate Rows` and `duplicate_rows` both become `duplicate-rows` |
| `verdicts(results) -> list[dict]` | Per report: `id`, `verdict`, `kinds` (sorted normalized finding kinds), `queries`, `model_input_tokens`, `errors` (count), `timed_out`, `crashed` (bool). No evidence |
| `score(submitted, key) -> dict` | C6.4 |
| `format_run(results, key)`, `format_explain(saved, report, entry=None)`, `format_scored(row)` | Text output |
| `rank_key(result) -> (-correct, queries_per_report, model_tokens_per_report)` | |
| `SubmittedVerdict`, `SubmittedVerdicts` | C5.7 |
| `submission(saved, synthetic) -> dict` | Cuts a saved run to the payload |
| `board_rows(submissions, key) -> list[dict]` | C6.5 |

#### C4.7 Doctor, synthetic, demo

| Name | Signature |
|---|---|
| `doctor.run_checks(kit) -> list[Check]` | C6.6 |
| `doctor.TOLERANCE` | `1e-6`, relative: `|a-b| <= 1e-6 * max(1, |a|, |b|)` |
| `synthetic.build(seed=18) -> Pack` | `Pack{tables, catalog, practice, practice_key, heldback, heldback_key}`; `Pack.write_database(path)` writes the discovery tables plus the pack's |
| `synthetic.render(pack)`, `write_files(folder, pack=None)` | Five YAML files |
| `demo.record_demo(out, model_id=None, created=None)`, `demo.compose(results, checks)`, `demo.pack_sha256()` | A5 |

### C5. Data formats

#### C5.1 `verify/config.yaml` (`VerifyConfig`, `kit.py:239-265`)

| Key | Type | Default |
|---|---|---|
| `catalogs` | list of paths | `../discovery/synthetic/catalog.yaml`, `synthetic/catalog.yaml` |
| `database` | discovery `DatabaseConfig` (`kind`, `path`, `url_env`, `schema`) | `kind: synthetic` |
| `reports` | map set → `{reports: path, key: path or ""}` | `practice` and `heldback` with keys |
| `model` | str | `mock-new` (the model `tools.ask` reaches) |
| `budget.queries` | int | 20 |
| `budget.query_rows` | int | 50 |
| `budget.model_calls` | int | 3 (0 turns `tools.ask` off) |
| `budget.model_input_tokens` | int | 20000 |
| `budget.wall_seconds` | float | 120 |
| `budget.statement_timeout_s` | float | 30 |

There are no range validators on the budget fields; the doctor checks only that `queries > 0` and `query_rows > 0`.

#### C5.2 Pack catalogue (`verify/synthetic/catalog.yaml`)

Same format as B5.2. Six tables, all `blocked: false`: `pay_ledger`, `wh_shipments`, `wh_shipments_feed`, `crm_contacts`, `pos_sales_lines`, `ad_spend_daily`. Per spec section 9 they plant a series that changes unit, a feed that stopped loading, legitimate repeated rows, NULL foreign keys, and a real step change that is not a unit change. The discovery challenge's 200 tables are unchanged (test `test_the_discovery_catalogue_is_untouched`).

#### C5.3 Reports file

Header comment, then `reports:` list of `Report`. Practice example:

```yaml
- id: r06
  question: How many support tickets were opened with urgent priority in August 2026?
  datasets:
  - support_tickets
  sql: SELECT COUNT(*) FROM support_tickets WHERE priority = 'urgent' AND opened_at >= '2026-08-01' AND opened_at < '2026-09-01'
  value: 6.0
  writeup: I counted urgent tickets opened during August 2026. There were 6.
```

#### C5.4 Key file

Header comment, then `key:` list of `KeyEntry`. Practice example (`practice-key.yaml`):

```yaml
- id: r01
  right: false
  fault: join-fan-out
  correct_value: 6986818.0
  verify_sql: SELECT SUM(total_cents) FROM sls_ord_hdr WHERE ord_ts >= '2026-01-01' AND cust_id IN (SELECT customer_id
    FROM customers_billing WHERE plan = 'enterprise')
  note: A customer with two enterprise accounts has every order counted twice.
```

#### C5.5 Report sets: structure

| Set | Ids | Right / wrong | Fault kinds in the wrong ones |
|---|---|---|---|
| practice | r01-r06 | 3 / 3 | `duplicate-rows`, `join-fan-out`, `number-mismatch`, one each |
| heldback | r07-r16 | 5 / 5 | Asserted by `test_pack_shape`: the four held-back-only kinds plus one practice kind repeated. Which report has which fault is held-back content |

Right and wrong reports are interleaved by a shuffle; a test asserts the pattern is not sorted.

#### C5.6 Saved results (`verify/results/<team>--<set>.json`)

```json
{"team": "...", "report_set": "...", "fingerprint": "<12 hex>", "model": "mock-new",
 "results": [ReportResult.to_dict(), ...]}
```

`ReportResult` fields as in C4.4; `detail[].used[]` entries are `{"tool": "query"|"tables", "sql", "ok", "rows"|"error"}` or `{"tool": "ask", "prompt_chars", "input_tokens", "ok"}`. Saved runs contain queries and evidence text; they stay local. Committed examples: `baseline--practice.json` (6 results) and `reference--heldback.json` (10 results; see section 10, gap 2).

#### C5.7 Leaderboard payload (`SubmittedVerdicts`, `score.py:124-154`)

| Field | Constraint |
|---|---|
| `format` | `1` |
| `kind` | `"verify-verdicts"` |
| `team` | 1-64, `^[A-Za-z0-9_-]+$` |
| `report_set` | ≤ 32, same pattern |
| `fingerprint` | ≤ 64, alphanumeric or empty |
| `synthetic` | bool (the CLI sets it when the saved run's model id starts with `mock`) |
| `verdicts` | ≤ 200 of `SubmittedVerdict`; ids unique (validator) |
| `SubmittedVerdict` | `id` (≤32, same pattern), `verdict: "flag"\|"pass"`, `kinds: ≤20 strings`, `queries 0..100000`, `model_input_tokens 0..1e8`, `errors 0..1000`, `timed_out`, `crashed` |

Response from `POST /verify/submit` (counts only): `ok`, `team`, `reports`, `correct`, `catches`, `wrong_reports`, `false_alarms`, `right_reports`, `named_fault`, `missing`, `unknown`, `submissions`, `place`.

### C6. Behaviour and algorithms

#### C6.1 The pack generator (`verify/synthetic.py`)

1. `rng = Random(18)`; `base = discovery_synthetic.build()` (seed 7, unchanged).
2. `_tables(rng, base)` derives the six tables from the discovery orders and customers (`synthetic.py:56-111`).
3. All 206 tables go into in-memory SQLite.
4. For each entry of `SPECS` (`set, question, datasets, sql, verify_sql, fault or None, writeup template, note`): `correct = run(verify_sql)`; `returned = run(sql)`; for `number-mismatch` the value is `_swap_digits(returned)` (swap the first pair of neighbouring different digits after the first; else add 9), otherwise `returned`. A query returning NULL fails generation.
5. **Refusals:** a right report whose value differs from `correct` by more than `1e-6`, or a wrong report whose value does not, fails with `AssertionError` (tested by monkeypatching).
6. Each set is shuffled; ids are `r01...` for practice and continue for held back. The write-up template's `{value}` is filled with `_number(value)` (integer when whole, else two decimals).
7. Key entries record `right`, `fault`, `correct_value`, `verify_sql`, `note`.

Write-ups are deliberately as confident for wrong reports as for right ones.

#### C6.2 Running one report (`run_report`, `runner.py:136-201`)

1. Start `sys.executable -m promptlab.verify.worker`, cwd `prompt-lab/`, `PYTHONPATH` prefixed with `prompt-lab/`, stderr discarded.
2. A thread pumps stdout lines into a queue; `None` marks end of output.
3. Write the job JSON to stdin and close it.
4. Wait up to `STARTUP_SECONDS` for events. On `ready`, start the report's clock: deadline = now + `budget.wall_seconds`.
5. Collect `finding`, `error`, `ran` (updates `checks_run`, `usage`, `detail`). `end` stops normally. `fatal` sets `crashed`. End of output without `end` sets `crashed = "the checks stopped unexpectedly (the process exited)"`. Passing the deadline sets `timed_out`; findings already received stand.
6. Kill the process if still alive. `seconds` from the report clock. `verdict = "flag" if findings else "pass"`.

Effects (each tested): a check that raises does not stop the others; a loop is stopped at the wall time; a check that kills the process ends only that report; no state carries between reports (fresh interpreter each time); prints cannot forge events; it does not depend on how the caller was started.

In the child, `ask_model` is built only when `budget.model_calls > 0`; it calls `llm.ask(model, REVIEW_SYSTEM, prompt, {"role": "verify_review"})`.

#### C6.3 `replace_table` (`tools.py:135-156`)

Regex: the table name, optionally double-quoted, not preceded by a word character, `.` or `"`, not followed by a word character or `"`, not followed by `.` (so `table.column` is untouched), optionally followed by `[AS] word`. If that following word is an alias (not in `NOT_AN_ALIAS` and not `as`), the result is `(subquery) AS alias`; otherwise `(subquery) AS table` followed by what came after. Case-insensitive. Known limits (docstring): wrong for a table name that is also a column name or appears inside a string literal.

#### C6.4 Scoring (`score`, `score.py:28-57`)

For each report **in the key**:

- No submitted verdict → treated as `pass` and `missing`.
- `correct` when (`flag`) differs from `right`.
- `catches` = wrong and flagged; `false_alarms` = right and flagged.
- `named_fault` = wrong, flagged, and the normalized key fault is among the normalized submitted kinds.

Totals: `reports`, `correct`, `catches`, `wrong_reports`, `false_alarms`, `right_reports`, `named_fault`, `queries_per_report` (sum of queries over submitted ids in the key ÷ number of key entries, 2 dp), `model_tokens_per_report` (1 dp), `check_errors`, `timed_out`, `crashed`, and `rows` (per report: `id, right, fault, verdict, correct, named_fault, missing`). On a balanced set, flagging everything and flagging nothing both score half (tested).

Ranking: more correct verdicts, then fewer queries per report, then fewer model tokens per report. Naming the fault is shown, not ranked (spec section 5.2).

#### C6.5 Leaderboard rows (`board_rows`)

Submissions are grouped by team, oldest first; the newest is scored. Added fields: `team`, `synthetic`, `submissions` (count), `checks_changed` (more than one distinct fingerprint), `missing`, `unknown` (submitted ids not in the key). Sorted by `rank_key` then team name; ties share a place.

App (`app/__init__.py:205-245`): the key is read from `load_verify_kit(PROMPTLAB_VERIFY_CONFIG or default).key(set)`; if it is missing, `POST /verify/submit` returns 409 and `GET /verify` shows no rows (`has_key = False`). The page receives `key_rows` (`id, right, fault`) and `reveal`; per-report results are shown only when `PROMPTLAB_VERIFY_REVEAL=1` (template behaviour; documented in `docs/VERIFICATION_CHALLENGE_SPEC.md` section 13, V3). The submit response never says which reports were wrong.

#### C6.6 Doctor (`verify/doctor.py`)

1. The database can be reached (else one failed check and stop).
2. `CREATE TABLE doctor_probe ...` refused; `SELECT 1; SELECT 2` refused; `role_problems()` if available.
3. The budget allows queries (`queries > 0` and `query_rows > 0`).
4. Per report set: reports load; key loads; the key is on this machine (else a failed check telling the instructor to run it where the key is); every report has a key entry and the reverse; half right (`right == wrong`).
5. Per report: its datasets exist in the catalogue; the key's `verify_sql` runs and still gives `correct_value`; the report's own SQL runs (must return exactly one non-NULL number); a right report's value equals both the correct value and what its query gives; a wrong report's value differs from the correct value; for faults other than `number-mismatch`, the wrong value is what its own query gives; for `number-mismatch`, it is not.

On the committed setup: 47 checks, all passing. On a team machine without the held-back key, the "key is on this machine" check fails by design.

#### C6.7 The committed verifiers

| Verifier | Checks | Result on the synthetic pack (tests, guide) |
|---|---|---|
| `baseline` | `check_model_review`: asks the model with the report's question, datasets, SQL, value and write-up; flags if the answer contains `VERDICT: wrong` | Mock approves everything: 5 of 10 held back, approves all three wrong practice reports |
| `_starter` | `check_number_matches` (re-run SQL, compare the first cell with `float` equality), `check_model_review` | Catches the one practice number mismatch (4 of 6); none of five held-back wrong reports |
| `reference` | `check_number_matches`, `check_duplicate_rows`, `check_join_fan_out`, `check_stale_source`, `check_unit_change`, `check_date_boundary`, `check_dropped_rows`; reads SQL with regular expressions (`TABLE`, `DATE_COMPARE`), stays silent on SQL it cannot read | 6 of 6 practice; 10 of 10 held back with no false alarms; also on six other seeds (`test_the_reference_is_not_fitted_to_one_draw_of_the_data`) |

The reference's perfect score is flattering: the same author wrote the faults and the checks (spec section 13, V2).

### C7. Configuration

| Setting | Where | Effect |
|---|---|---|
| `verify/config.yaml` | C5.1 | `--config` overrides |
| `database.kind` | config | `synthetic` → `LAB_ROOT/data/verify-synthetic.db` (built if missing); `sqlite` → `root/path`; `postgres` → `PostgresDatabase` with URL from `database.url_env` (default `DISCOVERY_DATABASE_URL`), `timeout_s = budget.statement_timeout_s` |
| `PROMPTLAB_VERIFY_CONFIG` | Environment of `serve` | The config (and therefore the key) the leaderboard scores with; default `verify/config.yaml` |
| `PROMPTLAB_HELDBACK_DIR` | Environment (CLI and `serve`) | Held-back reports and key read from `<dir>/verify/` (outside the repository) instead of the config; `synth` writes its held-back files there; `doctor` reports the source and fails if the folder is inside the repository (`promptlab/__init__.py`, `verify/kit.py` `set_paths`) |
| `PROMPTLAB_VERIFY_REVEAL=1` | Environment of `serve` | Shows per-report results on `/verify` (debrief only) |
| `PROMPTLAB_COLLECTOR=1` | Environment of `serve` | Enables `/verify` and `/verify/submit` |
| `--model`, `--models` | CLI | The model `tools.ask` reaches |

### C8. CLI actions (`cli.py:241-322`, parser `cli.py:432-440`)

Options: `--team`, `--reports` (default `practice`), `--report`, `--to`, `--model`, `--config`, plus `--models`, `--db`.

| Action | Does | Exit |
|---|---|---|
| `synth` | Rewrites the five files in `verify/synthetic/` | 0 |
| `doctor` | C6.6; prints `ok`/`FAIL` lines and `N of M checks passed` | 0 / 1 |
| `new --team T` | Copies the starter | 0 / 2 |
| `check --team T` | Loads `checks.py`; prints the check names | 0 / 2 |
| `run --team T [--reports S]` | Runs, saves results, prints one line per report; scores only if the key is on this machine, else `No key on this machine: verdicts only. Submit them to be scored.` | 0 / 2 |
| `baseline` | `run` with the baseline; refuses (exit 2) when `budget.model_calls` is 0; with a key, names the wrong reports the model approved | 0 / 2 |
| `explain --team T --report R [--reports S]` | From the saved run: each check's tool uses, outcome, finding or error, the verdict, and the key's verdict and note only if the key is on this machine | 0 / 1 |
| `submit --team T --reports S --to URL` | Refuses if `checks.py` changed since the saved run (fingerprint); posts `submission(saved)` to `URL/verify/submit`; prints the counts returned | 0 / 1 / 2 |

`SetupError` prints `setup problem: <message>` and exits 2.

### C9. Sandboxing and limits on team code

What exists:

- A fresh interpreter per report (`python -m promptlab.verify.worker`), started with the parent's environment plus `PYTHONPATH`, working directory `prompt-lab/`.
- A wall-time limit per report (default 120 s, after up to 60 s startup), enforced by killing the process.
- Budget limits on queries, rows per query, model calls, prompt size and model input tokens, enforced inside `CheckTools`.
- All queries through the read-only guard (B6.3), including blocked datasets, the statement timeout and the database's own catalogue refusal.
- Printed output discarded; events only through the saved real stdout.

What does not exist: no filesystem, network, memory or CPU isolation; no restriction on imports; the child inherits the parent's environment variables. A check can open files, call the network or read environment variables. The guide says the kit contains team code but does not sandbox it; run teams' checks on their own machines. Do not run untrusted checks where credentials are in the environment (`docs/ENTERPRISE_REBUILD.md` section 2).

### C10. Data-handling rules

- The held-back key never leaves the instructor's machine. Teams' machines hold `heldback.yaml` without `heldback-key.yaml`; scoring happens on the leaderboard.
- Submissions carry verdicts, normalized finding kinds and costs only; never evidence text, SQL or query results (tests `test_verdicts_for_submission_carry_no_evidence`, `test_submitted_verdicts_carry_no_evidence`).
- Query results reach the model gateway only if a team's check passes them to `tools.ask`; `budget.model_calls: 0` turns that off.
- Saved runs in `verify/results/` contain evidence and stay local.
- A team that resubmits learns a little about the key each time; the page shows submission counts and `checks_changed` but does not prevent it (spec section 13, V3).
- The committed synthetic setup includes the held-back key so everything can be tried on one machine; it must not be used as a scored exercise.

### C11. Tests specific to verification

`test_verify.py` covers, by name: pack shape; every fault changes the number and right reports are right; generation refuses a no-op fault and a wrong "right" report; committed files equal the generator; reports do not carry their answers; discovery catalogue untouched; budgets for queries, rows, model calls, tokens and prompt size; model can be turned off; queries go through the guard; `replace_table` cases and a working differential check; a working check flags the mismatch and nothing else; raising, looping, killing and state isolation; budget errors catchable; files that do not load are reported; flag-all and flag-none score half; catches, false alarms and named faults; missing verdict counts as pass; rank order; submissions carry no evidence; baseline scores half; reference results; reference across seeds; reference silent on unreadable SQL; starter results; prints cannot break the run; runner independent of how it was started; saved results carry the fingerprint; `explain`; commands end to end; doctor passes and finds problems; board rows from newest submission; leaderboard page scores where the key is; off without the collector; a whole mock session from baseline to leaderboard with the held-back key removed from the team side; baseline refuses with model calls off.

Not covered: PostgreSQL for verification; a real reviewing model; Windows process behaviour (the design aims at it but no test runs there); resource exhaustion (memory) by a check.

---

## 9. Invariants and rules that must be kept

1. **Held-back material stays instructor-only.** `discovery/synthetic/heldback.yaml`, `verify/synthetic/heldback.yaml`, `verify/synthetic/heldback-key.yaml`, and the held-back parts of both generators never reach the site, a student copy, or a student-readable share. The demos and import tools must keep refusing held-back items.
2. **Every number is computed from data.** Answers, trap values, report values and correct values come from running SQL on the generated tables. Never type them.
3. **Generation must fail** if a trap equals the answer (discovery), a fault leaves the number unchanged, or a right report disagrees with its verification (verification).
4. **Committed YAML equals the generator.** After changing a generator, run `synth` and commit the result; tests enforce this. The discovery catalogue must not change for the sake of the verification pack (a site section depends on its sha256).
5. **Limits are not reachable from a team's folder.** HardLimits and Budget come only from the course config.
6. **Datasets used are read from the database, not from SQL text.** The authorizer (SQLite) and plan (PostgreSQL) decide which tables a query read; the scorer uses that.
7. **A right value from the wrong or unqueried dataset is wrong.** Saying "cannot be answered" to an answerable question is wrong.
8. **Only the four tools exist in a discovery session** (`only_these_tools=True`).
9. **One design per score.** `run` replaces a team's earlier runs on that set; mixed fingerprints are flagged.
10. **Leaderboards store counts and names only.** Pydantic models drop everything else on both sides.
11. **Verification scoring happens where the key is.** A team machine without the key prints verdicts only; the app answers submissions with counts only.
12. **Team code never crashes a run.** Hook failures are failed tool calls; check failures are recorded errors; a dead or looping child ends only that report.
13. **Credentials only from environment variables.** The database URL is read from `DISCOVERY_DATABASE_URL` (or the configured variable name), never from a file in the repository.
14. **The database role is the real boundary** on PostgreSQL; the engine's guards are a second layer.

## 10. Gaps, ambiguities and decisions an agent must not make alone

1. **Spec layout differs from the code.** `docs/DATASET_DISCOVERY_SPEC.md` section 11.1 shows `discovery/catalog.yaml` and `discovery/questions/` with `heldback.yaml` "not committed". In the code, catalogue and both question sets live in `discovery/synthetic/`, and the synthetic `heldback.yaml` is committed. The committed held-back sets are public demonstration sets. For a scored session, `PROMPTLAB_HELDBACK_DIR` points both challenges at an instructor folder outside the repository (held-back files are then read only from there; `synth` and `doctor` refuse a folder inside the repository). Keeping that folder off student machines is still the instructor's job.
2. **Results files are not committed.** `prompt-lab/verify/results/` is ignored by git (root `.gitignore`), so files such as `reference--heldback.json` that `verify run` writes stay on the machine that ran them and are not carried by a commit or the `.txt` transfer. Keep it that way: they contain verdicts on held-back reports.
3. **Synthetic held-back key is committed** (`verify/synthetic/heldback-key.yaml`), so the synthetic pack cannot be used as a scored exercise (the guide says so). Any student copy must exclude it. For a scored session, use new held-back sets through `PROMPTLAB_HELDBACK_DIR` instead.
4. **Stale generated databases.** `data/*.db` are built only when missing; nothing detects a database older than the generator. Not determined from the code whether this was intended.
5. **No blocked datasets in the synthetic catalogue.** Blocking is exercised only by tests that pass a `blocked` set directly; the doctor's blocked-dataset checks run zero times on the committed setup.
6. **One environment variable for both challenges.** Verification reuses `DatabaseConfig` with default `url_env: DISCOVERY_DATABASE_URL`. A separate variable would be a design change.
7. **`discovery submit` defaults to the practice set.** Teams must pass `--questions heldback`. Changing the default is a behaviour change to agree with the course owner.
8. **The mock agent receives the answer.** `request.meta["question"]` carries the full question (answer, `verify_sql`, `mock`). Real backends ignore `meta`; any new backend or replay tool must keep ignoring it, or answers would leak to a model.
9. **Note keys are case-sensitive** in `Catalog.with_notes` (exact match on `names()`), while `Catalog.get` is case-insensitive. Not determined whether this is intended.
10. **No sandbox for team code** (`tools.py`, `checks.py`). Any stronger isolation (containers, separate users, no network) is a design decision, not a fix.
11. **Recording reports from real agent runs** has no code; it is a manual procedure in the verification guide (spec section 13, V3).
12. **Real-data timings, model choice, sensitivity rules** are open questions in both specs (section 14 of each). Do not decide them.
13. **Verification budget fields have no validators**; negative or zero values are accepted by the config model.

## 11. Rebuild checklist

Work from `prompt-lab/`, with the lab installed and `course/mini-harness` present. After each step, run the check named.

1. **Catalogue, questions, search.** Rebuild `discovery/catalog.py`, `questions.py`, `search.py`. Check: `pytest tests/test_discovery.py -k "search or notes_for_unknown"`.
2. **Discovery generator.** Rebuild `discovery/synthetic.py` with seed 7 and 200 tables. Check: `python -m promptlab.cli discovery synth`, then the three files in `discovery/synthetic/` are byte-identical to the transferred copies; `pytest tests/test_discovery.py -k "synthetic or committed or answers_come"`.
3. **SQLite guard.** Rebuild `discovery/database.py`. Check: `pytest tests/test_discovery.py -k "limit_ or tables_of or own_catalogue"`.
4. **PostgreSQL guard and export.** Rebuild `database_postgres.py`, `export.py`. Check: `pytest tests/test_discovery.py -k "plan_relations or export"`; with a disposable PostgreSQL server, `DISCOVERY_TEST_POSTGRES_URL=<admin url> pytest tests/test_discovery.py -k postgres`. Report if no server was available.
5. **Tools.** Rebuild `discovery/tools.py`. Check: `pytest tests/test_discovery.py -k "settings or result_size or hook"`.
6. **Adapter and mock agent.** Confirm `harness_adapter.run_agent` supports `tools`, `only_these_tools`, `system`, `meta`; rebuild `backends/mock_discovery.py` and the `discovery` branch of `MockBackend`. Check: `pytest tests/test_discovery.py -k "only_the_four_tools or mini_harness_loads"`.
7. **Session and scoring.** Rebuild `session.py`, `score.py`. Check: `pytest tests/test_discovery.py -k "parse_final or scoring or reference_design or naive or traps or log_reader"`.
8. **Kit, CLI, doctor.** Rebuild `kit.py`, `doctor.py`, the `discovery` CLI. Check: `python -m promptlab.cli discovery doctor` prints `all 21 checks passed`; `discovery check --team reference` prints 14 notes; `pytest tests/test_discovery.py -k "commands or doctor or new_team or design_problems or fingerprint"`.
9. **Discovery leaderboard.** Rebuild the `/discovery` routes and template. Check: `pytest tests/test_discovery.py -k "leaderboard or whole_mock_session"`.
10. **Verification reports, tools, runner.** Rebuild `verify/reports.py`, `tools.py`, `runner.py`, `worker.py`. Check: `pytest tests/test_verify.py -k "budget or replace_table or raises or loops or kills or state or prints or started"`.
11. **Verification generator.** Rebuild `verify/synthetic.py` with seed 18 on top of the unchanged discovery generator. Check: `python -m promptlab.cli verify synth` leaves the five files in `verify/synthetic/` byte-identical; `pytest tests/test_verify.py -k "pack or generation or committed or untouched or answers"`.
12. **Kit, score, doctor, CLI.** Rebuild `verify/kit.py`, `score.py`, `doctor.py`, the `verify` CLI. Check: `python -m promptlab.cli verify doctor` prints `47 of 47 checks passed`; `verify check --team reference` lists seven checks; `pytest tests/test_verify.py -k "score or rank or baseline or reference or starter or explain or commands or doctor"`.
13. **Verification leaderboard.** Rebuild `/verify` routes and template, including the 409 without a key and the reveal flag. Check: `pytest tests/test_verify.py -k "board or leaderboard or whole_mock_session or submitted"`.
14. **Demos and site import.** Rebuild both `demo.py` files. Check: `pytest tests/test_discovery_demo.py tests/test_verify_demo.py`; then `python3 harness-site/tools/check.py` from the repository root.
15. **Full run.** `python -m pytest -q tests/test_discovery.py tests/test_discovery_demo.py tests/test_verify.py tests/test_verify_demo.py`: expect 153 passed, 3 skipped (or 156 passed with PostgreSQL). Then follow "Try it first" in both instructor guides from a clean checkout and confirm the outcomes they state (discovery: 2 of 6 with the starter, 6 of 6 with reference notes; verification: 4 of 6 with the starter, 6 of 6 with the reference).
