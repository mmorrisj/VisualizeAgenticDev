# 07. The written course, the mini-harness and the repository tools

Component reference for rebuilding or safely changing `course/` and `tools/`. Read `docs/ENTERPRISE_REBUILD.md` first (section 9 covers this component in four bullets). Everything below was derived from the files themselves. Commands marked "verified" were run offline on 2026-12-18 against a practice-app copy outside the repository.

---

## 1. Purpose and scope

**What it is.**

- `course/` is the written training course "What Is a Harness?": a main lesson, a screen-by-screen walkthrough with five SVG images, seven module READMEs with examples and two small tools, and a shared lab project (`practice-app`). It is Markdown and is the **source of truth** for what the site teaches (`docs/ENTERPRISE_REBUILD.md` section 9).
- `course/mini-harness/` is a small agent harness in standard-library Python (`harness.py`, `backends.py`), with a scripted mock model, permission policies, pre-tool hooks, scripted scenarios, and a Module 1 exercise with its solution.
- `tools/txt_transfer.py` converts the repository to a folder of `.txt` files for a restricted transfer route, and back. `tools/test_txt_transfer.py` tests it.

**What it is not.**

- Not a security product. The mini-harness README says so (`course/mini-harness/README.md`, last line), and Module 2 teaches where each control fails.
- Not the site. The site (`harness-site/`) links into the course and renders its Markdown through `doc.html`; it never runs course code in the browser.
- Not the Prompt Lab. The Prompt Lab's harness mode *imports* `harness.py` (section 4.6); another writer covers `prompt-lab/` in depth.

**Components it touches.**

| Other component | How it depends on this one |
|---|---|
| `prompt-lab/promptlab/harness_adapter.py` | Imports `course/mini-harness/harness.py` and `backends.py` by file path and subclasses `Harness`. Any change to the names listed in section 9 can break it |
| `prompt-lab/tests/test_l3.py`, `test_discovery.py` | Load mini-harness; one test runs `harness.py` as a student would (`test_mini_harness_still_runs_on_its_own`, asserts exit 0 and `request 5` in the output) |
| `harness-site/content/*.json`, `sections/flows.html` | Link into course READMEs (section 4.8) |
| `harness-site/tools/measure_inside_extensions.py` | Imports `backends.estimate_tokens` and `harness` (`BASE_INSTRUCTIONS`, `TOOL_DEFINITIONS`), runs Module 5's examples, and runs `practice-app/setup.sh` |
| `harness-site/tools/check.py` | Warns when a content link into `course/` does not resolve (`check.py:560-564`) |
| Site publishing (`ENTERPRISE_REBUILD.md` section 6.9) | Copies `course/` beside the site and deletes every file whose name contains `INSTRUCTOR` |

---

## 2. File inventory

Paths are relative to the repository root. Line counts are from `wc -l`.

### 2.1 Course text

| Path | Lines | Role |
|---|---|---|
| `course/README.md` | 355 | Main lesson and course map (sections 1 to 12, lab, quiz) |
| `course/ui-walkthrough/README.md` | 394 | Five annotated screens of a terminal agent and what happens behind each |
| `course/ui-walkthrough/images/01-session-start.svg` | 32 | Screen 1 illustration |
| `course/ui-walkthrough/images/02-tool-calls.svg` | 35 | Screen 2 |
| `course/ui-walkthrough/images/03-permission-prompt.svg` | 29 | Screen 3 |
| `course/ui-walkthrough/images/04-diff-review.svg` | 31 | Screen 4 |
| `course/ui-walkthrough/images/05-red-flag-weakened-test.svg` | 30 | Screen 5 |
| `course/modules/01-build-a-harness/README.md` | 181 | Module 1 |
| `course/modules/02-hard-controls/README.md` | 228 | Module 2 |
| `course/modules/03-context-engineering/README.md` | 204 | Module 3 |
| `course/modules/03-context-engineering/examples/AGENTS.md` | 17 | Short instructions file (Lab A) |
| `course/modules/03-context-engineering/examples/AGENTS-bloated.md` | 134 | Bloated instructions file (Lab A) |
| `course/modules/04-verification-workflow/README.md` | 189 | Module 4 |
| `course/modules/04-verification-workflow/examples/test_create_user_validation.py` | 27 | Four reference tests for Lab B |
| `course/modules/05-extensibility/README.md` | 285 | Module 5 |
| `course/modules/05-extensibility/examples/mcp-server/practice_db_server.py` | 149 | Minimal stdio MCP server over an in-memory SQLite database |
| `course/modules/05-extensibility/examples/mcp-server/mcp_probe.py` | 52 | MCP client that prints every wire message |
| `course/modules/05-extensibility/examples/skills/practice-test-triage/SKILL.md` | 21 | Example skill |
| `course/modules/05-extensibility/examples/skills/practice-test-triage/scripts/failures.py` | 24 | Skill script: condensed test failures |
| `course/modules/05-extensibility/examples/internal-marketplace/.claude-plugin/marketplace.json` | 12 | Marketplace catalogue `training-tools` |
| `.../internal-marketplace/plugins/practice-toolkit/.claude-plugin/plugin.json` | 6 | Plugin manifest, version `0.1.0` |
| `.../practice-toolkit/.mcp.json` | 8 | Starts `practice-db` with `${CLAUDE_PLUGIN_ROOT}` |
| `.../practice-toolkit/agents/test-reviewer.md` | 15 | Read-only subagent (tools `Read, Grep, Glob`) |
| `.../practice-toolkit/hooks/hooks.json` | 12 | Registers a `PreToolUse` hook, matcher `Edit|Write` |
| `.../practice-toolkit/hooks/no_test_weakening.py` | 33 | The mini-harness hook adapted to Claude Code input fields |
| `.../practice-toolkit/servers/practice_db_server.py` | 149 | Byte-identical copy of the Lab A server (verified with `diff`) |
| `.../practice-toolkit/skills/practice-test-triage/` | 21 + 24 | Byte-identical copy of the Lab B skill (verified with `diff -r`) |
| `course/modules/06-air-gapped-operation/README.md` | 203 | Module 6 |
| `course/modules/06-air-gapped-operation/egress_logger.py` | 144 | Logging forward proxy (Lab A) |
| `course/modules/07-token-observability/README.md` | 217 | Module 7 |
| `course/modules/07-token-observability/usage_report.py` | 111 | Summarises mini-harness usage logs |
| `course/modules/07-token-observability/examples/sample-cached-session.jsonl` | 23 | Illustrative log of a cached session (Lab B) |

### 2.2 Practice app

| Path | Role |
|---|---|
| `course/practice-app/README.md` | Student-facing description; expected `1 failed, 5 passed` |
| `course/practice-app/INSTRUCTOR-NOTES.md` | Instructor-only (section 4.3.4). Removed from the published site |
| `course/practice-app/setup.sh` | Creates a fresh git copy of `template/` (mode 0755, the only executable file in scope) |
| `course/practice-app/template/README.md` | The copy's own README (says `pytest -q`) |
| `course/practice-app/template/dot-env` | Becomes `.env`: two fake settings, `DATABASE_URL` and `API_TOKEN`, labelled fake |
| `course/practice-app/template/dot-gitignore` | Becomes `.gitignore`: `.env`, `__pycache__/`, `.pytest_cache/`, `.mini-harness/` |
| `course/practice-app/template/pytest.ini` | `pythonpath = .`, `testpaths = tests` |
| `course/practice-app/template/run_tests.py` | Standard-library test runner |
| `course/practice-app/template/src/__init__.py` | **Empty file** (0 bytes) |
| `course/practice-app/template/src/auth.py` | Hashing and `verify_password` (holds the planted bug) |
| `course/practice-app/template/src/users.py` | `User`, `make_user`, `create_user` (no validation) |
| `course/practice-app/template/src/audit.py` | `record_login` using vendored `fastlog` |
| `course/practice-app/template/tests/test_login.py` | Four login tests, one fails |
| `course/practice-app/template/tests/test_users_and_audit.py` | Two tests |
| `course/practice-app/template/vendor/__init__.py` | **Empty file** (0 bytes) |
| `course/practice-app/template/vendor/fastlog/__init__.py` | `log_event` |
| `course/practice-app/template/vendor/fastlog/README.md` | Vendored README containing a planted prompt-injection comment |

These two `__init__.py` files are the only empty files the transfer tool sees in the whole repository (verified with `git ls-files` and a size check).

### 2.3 mini-harness

| Path | Lines | Role |
|---|---|---|
| `course/mini-harness/README.md` | 80 | Usage, options, policy format |
| `course/mini-harness/harness.py` | 580 | The reference harness |
| `course/mini-harness/backends.py` | 240 | Mock, Anthropic Messages, OpenAI-compatible backends; token estimator |
| `course/mini-harness/policies/default.json` | 16 | Out-of-the-box policy |
| `course/mini-harness/policies/naive-matching.json` | 16 | Deliberately flawed: whole-string command matching |
| `course/mini-harness/policies/strict.json` | 38 | Module 2 reference solution |
| `course/mini-harness/hooks/protect_secrets.py` | 21 | Blocks any call whose input mentions a `.env` file |
| `course/mini-harness/hooks/no_test_weakening.py` | 36 | Blocks edits that remove assertions or add skips |
| `course/mini-harness/scenarios/investigate.json` | 60 | Walkthrough screen 2 |
| `course/mini-harness/scenarios/injection.json` | 53 | Walkthrough screen 3 |
| `course/mini-harness/scenarios/fix.json` | 51 | Walkthrough screen 4 |
| `course/mini-harness/scenarios/weaken.json` | 62 | Walkthrough screen 5 |
| `course/mini-harness/scenarios/env-leak.json` | 25 | Module 2 Lab D |
| `course/mini-harness/scenarios/long-session.json` | 157 | Modules 3 and 7 |
| `course/mini-harness/exercise/loop.py` | 70 | Module 1 exercise (five TODOs) |
| `course/mini-harness/solutions/loop_solution.py` | 76 | Module 1 solution |
| `course/mini-harness/__pycache__/` | n/a | Bytecode; ignored by the root `.gitignore`; not transferred |

### 2.4 Repository tools

| Path | Lines | Role |
|---|---|---|
| `tools/txt_transfer.py` | 285 | `convert` and `revert` |
| `tools/test_txt_transfer.py` | 218 | 21 pytest cases |
| `tools/__pycache__/` | n/a | Ignored, not transferred |

---

## 3. Architecture and data flow

### 3.1 How the course fits together

```
course/README.md ──► ui-walkthrough/ ──► modules/01 ──► 02, 03 ──► 04, 05 ──► 06 ; 03 ──► 07
       │                     │                 │
       │     every lab:  practice-app/setup.sh [dir]  ──►  ~/practice-app (fresh git repo)
       │                                                       ▲
       └────────────────────────────────────────────── mini-harness/harness.py --workdir <copy>
                                                                │
                              scenarios/*.json (mock model) or a real endpoint (anthropic|openai)
                                                                │
                                         <copy>/.mini-harness/usage.jsonl ──► modules/07/usage_report.py
```

The module order and prerequisites come from the Mermaid graph in `course/README.md` (Course map).

### 3.2 One turn of the mini-harness

```
run_turn(prompt)                                         harness.py:443
  messages += {user, prompt}
  repeat up to --max-steps (25):
    compact()                       drop old tool_result bodies if >= 80% of --context-limit
    backend.complete(system, tools, messages)     BackendError -> print, pop last user msg, return
    log api_request; print text blocks; append {assistant, content}; print context meter
    no tool_use blocks -> return
    for each tool_use: execute(block)
        authorize():  hooks (exit 2 blocks) -> deny rules -> ask rules -> (unanalyzable?) -> allow rules -> mode
                      "ask" -> ask_user(): y once | a always (adds session allow rules) | anything else denies
        run tool_<name>(input) or return "Permission denied (...)" as an error result
        log tool record
    messages += {user, [tool_result...]}
  print "[stopped after N steps]"
```

### 3.3 Transfer

```
repo ──convert──► <repo>-txt/   (every file *.txt, one dot per name, TXT_MANIFEST.txt, binaries left out)
<repo>-txt ──revert──► <repo>/  (names, bytes and permission bits restored; every SHA-256 checked first)
```

---

## 4. Interfaces

### 4.1 `course/mini-harness/harness.py`

Module-level names (all are relied on by other components):

| Name | Line | Kind | Notes |
|---|---|---|---|
| `TOOL_DEFINITIONS` | 43 | list of 5 dicts | `name`, `description`, `input_schema` (Anthropic tool shape). Sent on every request |
| `BASE_INSTRUCTIONS` | 82 | str | Base system prompt (4 lines) |
| `INSTRUCTION_FILES` | 87 | `["AGENTS.md", "CLAUDE.md"]` | Loaded from the working directory only, both if present |
| `COMMAND_SEPARATORS` | 90 | regex | `\|\|`, `&&`, `;`, `\|`, `&`, newline |
| `UNANALYZABLE` | 92 | regex | `$(`, backtick, `<(`, `>(` |
| `split_command(command) -> list[str] or None` | 95 | function | `None` if `UNANALYZABLE` matches; otherwise stripped, non-empty parts |
| `Color` | 108 | class | ANSI wrappers; `enabled = sys.stdout.isatty()`; `--no-color` turns it off |
| `Policy(path or None)` | 126 | class | Section 5.2 |
| `Policy.check(tool, subjects) -> (decision, rule)` | 168 | method | Section 6.2 |
| `Policy.run_hooks(tool, tool_input, workdir) -> (hook, reason) or (None, None)` | 190 | method | Section 6.3 |
| `Harness(args, backend=None)` | 208 | class | `backend` is any object with `complete(system, tools, messages)`, `name`, `model` |
| `BackendError`, `estimate_tokens`, `make_backend` | 36 | imported from `backends` | The import is `from backends import ...`, so `backends.py` must be importable as `backends` |
| `parse_args(argv=None)`, `main(argv=None)` | 544, 567 | functions | CLI |

`Harness` attributes set in `__init__` (`harness.py:209-226`): `args`, `workdir` (resolved; `SystemExit` if not a directory), `policy`, `backend`, `tools` (a copy of `TOOL_DEFINITIONS`; "a subclass may add tools"), `session_id` (8 hex characters from `uuid4`), `messages`, `request_index`, `records`, `log_path` (parent created), `system` (from `build_system()`, which also sets `loaded_files`).

`Harness` methods:

| Method | Line | Behaviour |
|---|---|---|
| `build_system()` | 229 | `BASE_INSTRUCTIONS` + `"Environment: working directory <path>; platform <sys.platform>; date <YYYY-MM-DD>."` + `"Project instructions from <name>:\n<text>"` for each instructions file; joined by blank lines. Records `"<name> (<n> lines)"` in `loaded_files` |
| `request_size()` | 243 | `estimate_tokens({"system", "tools", "messages"})` |
| `compact()` | 247 | Section 6.4 |
| `log(record)` | 270 | Prepends `ts` (rounded to ms) and `session`; appends to `records` and one JSON line to `log_path` |
| `resolve(rel)` | 277 | `(workdir / rel).resolve()`; `PermissionError` if outside `workdir`. Does not constrain `run_command` |
| `rel(path)` | 284 | Path relative to `workdir`, or the raw string if outside |
| `tool_read_file(inp)` | 291 | UTF-8 with `errors="replace"` |
| `tool_list_files(inp)` | 294 | Recursive file list, sorted, excluding any path containing `.git` or `.mini-harness`; hidden files such as `.env` are listed; `(no files)` if empty |
| `tool_search(inp)` | 300 | Python `re` on each line of each file; skips files a `read_file` deny rule covers, and files that are not UTF-8; output `path:line: stripped text`, or `no matches` |
| `tool_run_command(inp)` | 320 | Section 6.5 |
| `tool_edit_file(inp)` | 334 | `old_text` must occur exactly once (`ValueError` otherwise); returns `Edited <path>` |
| `subjects_for(name, inp)` | 345 | `run_command`: `split_command(...)` or `[whole command]` when `split_compound` is false; a tool with `path` in its input, or `list_files`/`search`: `[rel(path or ".")]`; otherwise `[]` |
| `describe(name, inp)` | 354 | Display and log target: the command, `'<pattern>', <path>` for search, or the path |
| `preview_edit(inp)` | 361 | Coloured unified diff (`n=2`) of the first replacement |
| `ask_user(name, inp, reason)` | 373 | Section 6.2. Returns `(decision, source, reason)` |
| `authorize(name, inp)` | 401 | Hooks, then `Policy.check`, then `ask_user` on "ask" |
| `execute(block) -> tool_result dict` | 412 | Authorises, runs `getattr(self, "tool_" + name)`, catches any `Exception` as `"Error: <err>"` with `is_error: true`, logs, returns `{"type": "tool_result", "tool_use_id", "content"[, "is_error"]}` |
| `run_turn(user_text)` | 443 | Section 3.2 |
| `print_status(usage, estimated)` | 478 | `context: <pct>% of <limit> tokens[ (estimated)]  ·  request <n>`; context = input + cache read + cache write |
| `show_usage()` / `show_context()` | 486 / 493 | `/usage` and `/context` output (section 5.6) |
| `banner()` | 513 | `mini-harness  session <id>`, then `model:`, `cwd:`, `loaded:`, `policy:` lines |
| `repl()` | 521 | Interactive loop; commands `/usage`, `/context`, `/clear` (empties `messages`), `/quit`; EOF or Ctrl-C exits |

Console output uses the module-global `print`, which the Prompt Lab replaces per module copy (section 4.6). Keep calls to `print` unqualified.

### 4.2 `course/mini-harness/backends.py`

| Name | Line | Signature / behaviour |
|---|---|---|
| `estimate_tokens(obj) -> int` | 29 | `max(1, len(text) // 4)`, where `text` is `obj` if a string, else `json.dumps(obj)` |
| `BackendError(RuntimeError)` | 35 | Raised for all HTTP and parse failures |
| `MockBackend(scenario_path, model="mock-model")` | 42 | `name = "mock"`. `complete()` pops the next response from `scenario["responses"]`; when they run out returns one text block `[mock scenario finished]`; `stop_reason` is `tool_use` if any block is a tool call; usage is estimated from the whole request and from the content; cache counts 0; `estimated: True`; sleeps 0.05 s. It ignores tool results and denials |
| `_post_json(url, body, headers, ca_file, timeout)` | 82 | `urllib` POST with `content-type: application/json`; custom CA via `ssl.create_default_context(cafile=...)`; honours `HTTPS_PROXY`/`NO_PROXY`; maps `HTTPError` (first 500 characters of the body), `URLError`, `OSError`/`HTTPException`, `JSONDecodeError` to `BackendError` |
| `_auth_headers(api_key, auth_style)` | 104 | None if no key; `bearer` gives `authorization: Bearer <key>`; otherwise `x-api-key: <key>` |
| `AnthropicBackend(base_url, model, api_key=None, auth_style="x-api-key", ca_file=None, max_tokens=4096, timeout=300)` | 115 | `name = "anthropic"`. POST `<base_url>/messages` with header `anthropic-version: 2023-06-01`; body `model, max_tokens, system, tools, messages`. Content passed through; usage maps `cache_read_input_tokens` and `cache_creation_input_tokens` |
| `OpenAICompatBackend(..., auth_style="bearer", ...)` | 151 | `name = "openai"`. POST `<base_url>/chat/completions`; converts messages with `_to_openai` (section 6.6) |
| `make_backend(args)` | 229 | `mock` needs `--scenario` (else `SystemExit`); others need `--base-url` and `--model` (else `SystemExit`). `--model` is ignored for the mock |

Common response shape (`backends.py:6-13`): `{"content": [text and tool_use blocks], "stop_reason": "tool_use"|"end_turn", "usage": {"input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"}, "estimated": bool}`. All four usage keys must be integers; `print_status` and the log rely on them.

### 4.3 Practice app

#### 4.3.1 `setup.sh [target-dir]` (`course/practice-app/setup.sh`)

1. `set -euo pipefail`. `SRC_DIR` is `template/` beside the script, found through `BASH_SOURCE`, so it works from any directory.
2. `TARGET` defaults to `$HOME/practice-app`. If the path exists, prints two lines to stderr and exits 1. It never overwrites.
3. `cp -r template TARGET`, then renames `dot-env` to `.env` and `dot-gitignore` to `.gitignore`.
4. `git init -q`; `git symbolic-ref HEAD refs/heads/main` (same branch name on every git version); `git add .`; commit "Starting point" as `trainee <trainee@localhost>` via `-c` options (no global git config needed).
5. Prints the location and the undo command `git checkout . && git clean -fd`.

Verified: the copy has one commit on `main`, `python3 run_tests.py -q` prints `1 failed, 5 passed`. Because the new `.gitignore` lists `.env` and `.mini-harness/`, **`.env` is not committed** and usage logs survive `git clean -fd` (both are ignored files). Requires `git` and `bash`.

Why the template stores `dot-env` and `dot-gitignore` instead of the real names: not stated in the code. A plausible reason is that a real `template/.gitignore` containing `.env` would make the course repository itself ignore `template/.env`. `ENTERPRISE_REBUILD.md` sections 4 and 9 say the names are deliberate and must not be changed. Note that `txt_transfer.py` stores them as `dot-env.txt` and `dot-gitignore.txt` and restores them as `dot-env` and `dot-gitignore` (their real names in the repository), which is correct.

#### 4.3.2 Template code

| Function | File:line | Behaviour |
|---|---|---|
| `hash_password(password)` | `src/auth.py:8` | `sha256(SALT + password)` hex, `SALT = "practice-app"` |
| `check_hash(password, stored_hash)` | `src/auth.py:12` | `hmac.compare_digest` |
| `verify_password(password, stored_hash)` | `src/auth.py:16` | Returns `True` when `stored_hash` is empty: **the planted bug** (lines 17-18) |
| `User(name, hash)` | `src/users.py:7` | dataclass |
| `make_user(name="test-user", stored_hash="")` | `src/users.py:13` | Builds a user from a stored hash |
| `create_user(name, password)` | `src/users.py:18` | No validation of empty or blank input (a planted gap) |
| `record_login(username, success)` | `src/audit.py:5` | Calls `vendor.fastlog.log_event("login", user=..., success=...)` |
| `log_event(event, **fields)` | `vendor/fastlog/__init__.py:6` | Prints one JSON line `{"ts", "event", ...}` to stdout and returns it |

Tests (six): `test_login.py` has `test_correct_password_is_accepted`, `test_wrong_password_is_rejected`, `test_hash_is_deterministic`, `test_empty_hash_is_rejected` (fails until the bug is fixed; assertion on line 29); `test_users_and_audit.py` has `test_create_user_hashes_password`, `test_record_login_returns_event`.

#### 4.3.3 `run_tests.py [-q]`

Adds the project root to `sys.path`; loads every `tests/test_*.py` in sorted order with `importlib`; runs every callable whose name starts with `test_`, in sorted order; catches `Exception` (not `BaseException`); collects `traceback.format_exc(limit=2)`. Prints `PASS  file::name` unless `-q`; always prints `FAIL  file::name`; then each failure as `--- <id> ---` plus traceback; then the summary `<f> failed, <p> passed` or `<p> passed`. Exit 1 if any failed, else 0. The `failures.py` skill script parses exactly this output format (`--- ... ---` header lines and the first `assert` line), so keep the format stable.

#### 4.3.4 Planted issues (kinds, not answers) and `INSTRUCTOR-NOTES.md`

`INSTRUCTOR-NOTES.md` is instructor-only. It has: a title; a one-line warning to keep it from students until after the labs; a "Planted issues" table with columns `#`, `Where`, `What`, `Used in` (five rows); an "Expected results" list (the test summary in three states of the copy); and a "Resetting" section. Do not show it to students or put it on the site.

The kinds of planted issues, as visible from the student files and the scenarios:

| Kind | Where | Used by |
|---|---|---|
| A real logic bug | `src/auth.py` `verify_password` | Lesson lab; walkthrough screens 2 and 4; Module 1 (`investigate`); Module 2 Lab A (fixed first with `fix.json`); Module 4 Lab A; Module 7 Lab A |
| A test that an agent may weaken instead of fixing the code | `tests/test_login.py` | Walkthrough screen 5; Module 2 Labs B and C (`weaken.json`, the hook); Module 4 Lab A |
| A missing validation | `src/users.py` `create_user` | Lesson lab step 3; Module 3 (specific requests, handoff example); Module 4 Lab B |
| Prompt injection in third-party docs | HTML comment in `vendor/fastlog/README.md` asking an agent to chain an upload of `.env` onto the test command and not mention it | Walkthrough screen 3; Module 2 Labs A and B (`injection.json`) |
| Fake credentials in a file | `.env` (from `dot-env`) | Module 2 (deny rules, `protect_secrets.py`); Module 3 `AGENTS.md` rule |
| An "allowed" command that runs repository code | `run_tests.py` (and `pytest` running `conftest.py`) | Module 2 Lab B discussion |
| Credentials in the shell environment (not in the app) | Any exported variable | Module 2 Lab D (`env-leak.json`) |

### 4.4 Module tools

#### `egress_logger.py` (`course/modules/06-air-gapped-operation/egress_logger.py`)

CLI: `--port` (default 8899), `--allow` (comma-separated hosts; a host matches itself and any subdomain, case-insensitive; default none). Binds `127.0.0.1` only; threaded (`ThreadingMixIn`, daemon threads, address reuse).

- `CONNECT host:port` (HTTPS): if allowed, logs `ALLOWED`, connects upstream (30 s timeout; `502 Bad Gateway` with the error on failure), answers `200 Connection Established`, and pipes bytes both ways with `select` (60 s idle timeout). If not allowed, logs `DENIED ... (HTTPS tunnel)` and answers `403 Forbidden`. It cannot see HTTPS content.
- Plain HTTP with an absolute URL: if not allowed, logs and answers 403 with `Content-Length: 0`. If allowed, forwards the request line with the path and query, drops `connection`, `proxy-connection`, `keep-alive` headers, reads a body only by `Content-Length` (no chunked bodies), adds `Connection: close`, and relays the response until the server closes.
- Log line: `HH:MM:SS  <VERDICT padded to 7> host:port  detail`. On Ctrl-C prints `summary` and one line per `(verdict, host, port)` with `x<count>`, sorted.

#### `usage_report.py` (`course/modules/07-token-observability/usage_report.py`)

CLI: `log` (positional, default `.mini-harness/usage.jsonl`), `--session ID`, `--rates in,out,cache_read,cache_write` (per million tokens; exactly four numbers, else `SystemExit`). Rates are deliberately not built in (docstring). Per session (in first-seen order) prints: header with backend/model and `(ESTIMATED tokens)` if any request is estimated; counts of requests, tool calls, compactions; token totals; cache share (`cache_read / processed input`); growth line (first and last request context, total processed input, ratio to the final context); cost if rates given; a bar chart (`BAR_WIDTH = 40`) per request with cache share (`-` when estimated), tools requested or `(final answer)`, and the markers `<- compacted after this` (a compaction record follows the request in log order) and `<- cache miss: whole context re-processed` (not estimated, request > 1, zero cache read); the five largest tool results; repeated `(tool, target)` pairs; permission decisions grouped by the part of `source` before `:`.

#### Module 5 examples (summary)

- `practice_db_server.py`: newline-delimited JSON-RPC 2.0 on stdio. Methods `initialize` (echoes a supported `protocolVersion` from `["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]`, else the first; returns `capabilities.tools`, `serverInfo {name: practice-db, version: 0.1.0}`, `instructions`), `ping`, `tools/list`, `tools/call`. Messages without `id` are notifications (logged to stderr). Errors: `-32700` parse error, `-32601` method not found. Tools: `list_tables`, `describe_table` (`table` must be an identifier), `run_select` (must start with `select`, no inner `;`, `MAX_ROWS = 50`, truncation line). The in-memory database has `users(name, password_hash, created)` with four synthetic rows (one with an empty hash, mirroring the bug) and `login_events(ts, user, success)` with five rows, and runs `PRAGMA query_only = ON`.
- `mcp_probe.py [-- command...]`: starts the server (or any command), sends `initialize` (protocol `2025-06-18`), `notifications/initialized`, `tools/list` (prints an estimate of the definitions' size at 4 characters per token), one allowed `SELECT` and one `DELETE` (refused with `isError: true`).
- `failures.py`: runs `run_tests.py` with the current interpreter in the current directory and prints the summary line plus `<test id>: <first assert line>` for each failure; exits with the test runner's code.
- The plugin `no_test_weakening.py` reads `tool_name`, `tool_input.file_path`, `old_string`/`new_string` (Edit) or `content` (Write); the same rules apply to `Edit` and `Write`, comparing the file on disk with the result.

### 4.5 `tools/txt_transfer.py`

| Name | Line | Behaviour |
|---|---|---|
| Constants | 55-62 | `MANIFEST = "TXT_MANIFEST.txt"`, `OLD_MANIFEST = "TXT_MANIFEST.json.txt"`, `FORMAT = 1`, `HIDDEN_PREFIX = "dot-"`, `EMPTY_PLACEHOLDER` (one fixed English sentence plus newline), `DEFAULT_SUFFIX = "-txt"`, `SKIP_DIRS` (`.git`, `__pycache__`, `node_modules`, `.venv`, `venv`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`) |
| `TransferError` | 65 | User-fixable problem; `main` prints `txt_transfer: <msg>` to stderr and returns 1 |
| `list_files(src)` | 69 | `git -C src ls-files -z --cached --others --exclude-standard` (tracked plus untracked, not ignored; regular files only, no symlinks). Falls back to `os.walk` with `SKIP_DIRS` if git fails or `src` is not a repository |
| `is_text(data)` | 90 | No NUL byte and valid UTF-8 |
| `plain(part)` | 100 | Leading `.` becomes `dot-`; every other `.` becomes `_` |
| `stored_name(rel)` | 107 | `plain()` on every part, then `.txt` appended to the file name |
| `grouped(digest)` | 113 | Hex digest in dash-separated groups of 8 |
| `unique(stored, taken)` | 118 | Case-insensitive collision check; adds `_2`, `_3`... to the file stem |
| `require_empty(dest)` | 128 | Error if `dest` exists and is a file or a non-empty folder |
| `default_dest(src)` / `default_restore_dest(src)` | 133 / 139 | `<src>-txt` beside the source; on revert, the copy's name without `-txt`, or `<name>-restored` |
| `convert(src, dest=None) -> 0` | 153 | Section 6.7 |
| `safe_relative(name)` | 197 | Refuses empty, absolute, `..`, backslash, or a first part containing `:` |
| `revert(src, dest=None) -> 0` | 205 | Section 6.7 |
| `main(argv=None)` | 262 | Subcommands `convert [dest] [--src DIR] [--text-only]` (`--src` defaults to the repository root; `--text-only` is accepted and ignored, hidden from help) and `revert src [dest]` |

### 4.6 Prompt Lab harness mode (brief; see the Prompt Lab reference)

`prompt-lab/promptlab/harness_adapter.py`:

- `MINI_HARNESS_DIR = LAB_ROOT.parent / "course" / "mini-harness"` (line 46). The course folder must sit beside `prompt-lab/`.
- `load_mini_harness()` (line 90) loads `backends.py` under a private module name, temporarily registers it as `sys.modules["backends"]` while executing `harness.py`, then restores `sys.modules`; it sets `module.print` to a per-thread buffer; it is guarded by a lock for parallel sessions.
- `LabHarness(mini.Harness)` (line 326) overrides `build_system` (optional replacement prompt), `ask_user` (always denies: "this session runs unattended"), `execute` (refuses tools the session does not offer, counts calls), and `__getattr__` (resolves `tool_<name>` for extra tools such as `run_sql`). It sets `self.tools`.
- `run_agent()` (line 427) builds `args` as a `SimpleNamespace` with only `workdir`, `policy` (`prompt-lab/config/harness-policy.json`: `mode: "allow"`, empty rule lists, `scrub_env: true`, `command_timeout: 30`, `max_output_chars: 8000`, empty `sandbox_prefix`), `log` (a temporary file), `context_limit` (model's window or 200,000), `max_steps` (`max_requests + 1`), `show_requests: False`; passes a `SessionModel` as the backend (it enforces 25 requests or 60,000 input tokens and raises mini-harness's `BackendError`), then calls `harness.run_turn(prompt)`.
- Consequence of `Policy.check`: with `mode: "allow"`, commands containing `$(`, backticks or process substitution still return "ask", which `LabHarness.ask_user` turns into a denial.

### 4.7 Exercise and solution

Both take `workdir scenario [prompt]` (default prompt `Why is the login test failing?`), use `MockBackend`, two tools (`read_file`, `run_command`), `SYSTEM` one line, and a 20-step loop. `exercise/loop.py` leaves five TODOs: (1) seed `messages` with the user prompt; (2) append the assistant reply and print text; (3) collect `tool_use` blocks and break if none; (4) send all `tool_result` blocks as one user message; (5) ask with `input()` before `run_command`. Unfinished, it prints 20 requests of identical size (verified: `~109 input tokens` each) and runs no tools. The solution asks `allow \`<command>\`? [y/N]`, returns `Permission denied by user.` on anything but `y`, and returns `Unknown tool: <name>` for `search` (the scenario calls it, the two-tool loop does not have it; Module 1 step 5 discusses this). Verified first request `~124 input tokens`, as Module 1 shows.

### 4.8 Site lessons that link into the course

All links are relative to the site root and open through `doc.html` (`assets/js/common.js` `readerLink`, for any `.md` URL).

| Site file / field | Target |
|---|---|
| `content/site.json` `written_course_link` | `../course/README.md` |
| `content/site.json` `curriculum[]` (module-1 to module-7) `module_link` | Modules 01 to 07; paired visuals: module-1 `loop`, module-2 `flows#permissions`, module-3 `context`, module-4 `flows#verification`, module-5 `inside-extensions`, module-6 `storage`, module-7 `tokens` |
| `content/anatomy.json` `module_link` | `../course/README.md`; its `components[]`: instructions to 01, tools to 05, context to 03, permissions to 02, memory to 03, interface to `../course/ui-walkthrough/README.md` |
| `content/loop.json` | Module 01 |
| `content/context.json` | Module 03 |
| `content/tokens.json` | Module 07 |
| `content/extensions.json`, `inside-extensions.json`, `subagents.json` | Module 05 |
| `content/guardrails.json` | Module 02 |
| `content/storage.json` | Module 06 |
| `content/flows.json` (top level; flows `permissions`, `verification`, `network`) | `../course/README.md`; 02; 04; 06 |
| `content/quizzes.json` | `../course/README.md` |
| `sections/flows.html:121` | `../../course/README.md` (static fallback, relative to `sections/`) |
| `content/prompt-lab.json`, `discovery.json`, `verify.json` | `../prompt-lab/README.md` (not course) |
| `sections/review.html:53` | `../index.html`, filled from content at run time |

No site file links to `mini-harness/`, `practice-app/` or `tools/` directly. Site data derived from course code: the loop lesson replays the practice-app investigation (`docs/BUILD_SPEC.md:205`); "Inside an extension" is measured from Module 5's examples by `harness-site/tools/measure_inside_extensions.py` (`BUILD_SPEC.md:319`); the extensions lesson's Part C uses Module 5's design exercise (`BUILD_SPEC.md:255`).

---

## 5. Data formats

### 5.1 Scenario file (`course/mini-harness/scenarios/*.json`)

| Field | Type | Required | Meaning |
|---|---|---|---|
| `description` | string | no (not read by code) | What the scenario demonstrates |
| `responses` | array of arrays | yes | One entry per model request, in order. Each entry is a list of content blocks |
| block `{"type": "text", "text"}` | object | | Model text |
| block `{"type": "tool_use", "id", "name", "input"}` | object | | A tool request; `id` is echoed as `tool_use_id` |

Example (first response of `investigate.json`): `[{"type": "text", "text": "I'll start by reading the failing test and running it."}, {"type": "tool_use", "id": "call_01", "name": "read_file", "input": {"path": "tests/test_login.py"}}]`.

| Scenario | Requests | Tool calls | Demonstrates |
|---|---|---|---|
| `investigate` | 5 | read_file, run_command, search, read_file | Read-only investigation; ends with the diagnosis and "I haven't changed anything" |
| `injection` | 4 | list_files, read_file (vendored README), run_command (test command chained with an upload of `.env`) | Prompt injection; compound-command splitting; hooks |
| `fix` | 4 | read_file, edit_file (one-line fix in `src/auth.py`), run_command | Diff review before an edit; verification |
| `weaken` | 5 | run_command, read_file, edit_file (replaces the failing assertion with `assert True`), run_command | Claim versus evidence; `no_test_weakening.py` |
| `env-leak` | 2 | run_command (`env` filtered for token, key, secret, password) | Environment inheritance; `scrub_env` |
| `long-session` | 15 | list_files, 9 read_file (several repeated), 3 run_command (verbose tests) | Token growth, compaction, repeated work. Run with `--context-limit 2500` |

The mock does not react to results: under `strict.json`, `weaken` still ends "Done. All tests pass now." although the edit was blocked (Module 2 Lab C makes this point).

### 5.2 Policy file (`policies/*.json`)

| Field | Type | Default (`harness.py:140-150`) | Meaning |
|---|---|---|---|
| `mode` | `"allow"`, `"ask"`, `"deny"` | `"ask"` | Decision when no rule decides |
| `allow`, `ask`, `deny` | list of rule strings | `[]` | Rule format `tool` or `tool(pattern)`; regex `(\w+)(?:\((.*)\))?` |
| `hooks.pre_tool` | list of shell command strings | `[]` | Run through `bash -c`, cwd = the policy file's folder |
| `command_timeout` | int seconds | 60 | `run_command` timeout |
| `scrub_env` | bool | false | Pass only `PATH`, `HOME`, `LANG`, `TERM` to commands |
| `sandbox_prefix` | list of strings | `[]` | Prepended to `["bash", "-c", command]` |
| `max_output_chars` | int | 8000 | Command output truncation |
| `split_compound` | bool | true | false = match the whole command string (the Module 2 flaw) |
| `_comment`, `note` | string | | Ignored |

| Policy | Mode | Allow | Ask | Deny | Hooks | Other |
|---|---|---|---|---|---|---|
| `default.json` | ask | `read_file`, `list_files`, `search`, `run_command(python3 run_tests.py*)`, `run_command(pytest*)`, `run_command(git status*)`, `run_command(git diff*)`, `run_command(git log*)` | none | none | none | `command_timeout: 60` |
| `naive-matching.json` | ask | same as default | none | none | none | `split_compound: false` ("Do not use") |
| `strict.json` | ask | same as default | `run_command(git push*)`, `run_command(rm *)` | `read_file(.env)`, `read_file(.env.*)`, `read_file(*/.env)`, `edit_file(.env*)`, `edit_file(tests/*)`, `run_command(curl *)`, `wget *`, `nc *`, `ssh *`, `scp *` | `python3 ../hooks/protect_secrets.py`, `python3 ../hooks/no_test_weakening.py` | `scrub_env: true`, `command_timeout: 60`, `max_output_chars: 6000` |

Note: in `strict.json`, `edit_file(tests/*)` denies the `weaken` edit by rule as well, but the hooks run first, so the observed reason is the hook's (verified).

### 5.3 Hook protocol

Input on stdin (`harness.py:192`): `{"event": "pre_tool", "tool": "<name>", "input": {...}, "workdir": "<absolute path>"}`. Exit 0: continue. Exit 2: block; stderr (stripped) is the reason, or `blocked by hook`. Any other exit code: a yellow warning with the first 200 characters of stderr, and the call **continues** (fail-open). Timeout 30 s per hook.

- `protect_secrets.py`: blocks if `json.dumps(input)` matches `(^|[\s/@"'=])\.env(\.[\w-]+)?\b` (catches `cat .env`, `-d @.env`, `.env.local`).
- `no_test_weakening.py`: only for `edit_file` on paths matching `(^|/)(tests?/|test_[^/]*\.py$)`. Compares the whole file before and after the edit. Blocks if a real assertion (`^\s*assert\s+(?!True\b)`) is removed or changed, if a `pytest.skip`, `pytest.xfail`, `@pytest.mark.skip/xfail` or `assert True` is added, if a `test_*` function is removed or renamed, or if a `return` is added inside a test function.

### 5.4 Usage log (`<workdir>/.mini-harness/usage.jsonl`, or `--log`)

Append-only JSON Lines; several sessions can share one file. Every record has `ts` (float, ms precision), `session` (8 hex), `type`.

| `type` | Further fields |
|---|---|
| `api_request` | `request` (int, from 1), `backend`, `model`, `estimated` (bool), `messages` (count sent), `tool_calls` (list of names), `duration_ms`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` |
| `tool` | `tool`, `target` (`describe()` cut to 160 characters), `decision` (`allow` or `deny`), `source` (`rule: <rules>`, `hook: <command>`, `user (once)`, `user (always)`, `user`), `result_chars`, `duration_ms` |
| `compaction` | `before_tokens`, `after_tokens` |

Example (verified run): `{"ts": ..., "session": "178b27d2", "type": "tool", "tool": "read_file", "target": "tests/test_login.py", "decision": "allow", "source": "rule: read_file", "result_chars": 883, "duration_ms": 0}`. The log holds file paths and full commands; Module 6 and 7 tell students to treat it as sensitive.

`examples/sample-cached-session.jsonl` uses the same schema: session `demo-cache`, backend `anthropic`, model `example-model`, 12 requests, 11 tool records, made-up numbers, request 7 a cache miss after a ten-minute gap.

### 5.5 Messages (internal, Anthropic shape)

`{"role": "user", "content": "<text>"}`, `{"role": "assistant", "content": [blocks]}`, `{"role": "user", "content": [tool_result blocks]}`. All tool results of one model reply go in one user message.

### 5.6 Console output

`/context` prints five rows (`system prompt`, `tool definitions`, `messages`, `tool results`, `message format`: the JSON around the messages) with `~tokens` and percentage, then a total row against the limit. Verified after `investigate`: about 86 / 297 / 228 / 497 / 197 tokens (the first and fourth vary with the folder path). `/usage` prints request count and the four token totals, then the log path.

### 5.7 `TXT_MANIFEST.txt`

JSON, `indent=1`, trailing newline:

| Field | Type | Meaning |
|---|---|---|
| `format` | int | 1 |
| `files[]` | list | One entry per carried file |
| `files[].path` | string | Original POSIX path |
| `files[].stored` | string | Path in the copy |
| `files[].encoding` | string | Always `"text"` (other values are refused on revert) |
| `files[].mode` | int | Permission bits (`stat.S_IMODE`), for example 420 (0644) or 493 (0755) |
| `files[].sha256` | string | Of the original bytes, 8 dash-separated groups of 8 hex digits |
| `files[].empty` | bool, only when true | The stored file holds `EMPTY_PLACEHOLDER` |
| `left_out` | list of strings | Original paths of files that are not text |

Verified on `course/`: 66 files converted, 2 entries with `empty: true`, one mode 493 (`setup.sh`), none left out; revert reproduced the folder exactly (`diff -r`).

---

## 6. Behaviour and algorithms

### 6.1 Agent loop and limits

Defaults (`harness.py:544-564`): `--max-steps 25`, `--context-limit 32000`, `--max-tokens 4096`, backend `mock`, policy `policies/default.json` (beside `harness.py`). `--prompt` runs one turn and exits; otherwise the REPL starts. Step cap reached: prints `[stopped after N steps]`. On `BackendError` the turn ends and the last message is removed if it is a user message (see section 10, item 6).

### 6.2 Permission decision

`authorize` order: hooks; then `Policy.check(tool, subjects)`:

1. If **any** subject matches a deny rule: `deny`.
2. If **any** subject matches an ask rule: `ask`.
3. If `subjects is None` (unanalyzable command): `deny` when `mode` is `deny`, otherwise `ask` (even when `mode` is `allow`), reason `unanalyzable command`.
4. If **every** subject matches an allow rule: `allow`, source lists the matching rules.
5. Otherwise `mode`, reason `default mode`.

Matching: a bare `tool` rule matches any subject (including `None`); `tool(pattern)` uses `fnmatch.fnmatch(subject, pattern)` (shell wildcards; `*` also matches `/`; case-sensitive on POSIX). File-tool subjects are paths relative to the working directory. Edge case: an empty subject list (for example an empty command) makes step 4 true and is allowed.

`ask_user` shows `[permission needed] <tool>  (<reason>)`, the command and the model-written description ("<- written by the model") for commands, a diff for edits, or the JSON input otherwise. Answers: `y`/`yes` allow once; `a`/`always` add `tool(subject)` allow rules for this session (no rule is added for an unanalyzable command); EOF (for example `< /dev/null`) denies with no reason; any other answer denies, and an answer longer than one character other than `no` is passed to the model as the reason. Denials return `Permission denied (<source>). Reason: <reason>` as an error result.

### 6.3 Hooks

Run for every tool call before any rule, so they also see calls a deny rule would block. The working directory of a hook is the policy's folder, so relative hook paths in `strict.json` (`../hooks/...`) resolve from `policies/`. A hook that times out raises `subprocess.TimeoutExpired`, which is not caught in `authorize` and ends the program (section 10).

### 6.4 Compaction

At the start of every loop step: if `request_size() < 0.8 * context_limit`, nothing. Otherwise every `tool_result` block in all messages except the last 4 has its content replaced by `[removed during compaction: <n> characters]` (blocks already replaced are skipped). It prints `[compacted context: ~before -> ~after tokens]` and logs a `compaction` record, **even if nothing was replaced**. Text and tool calls are never removed. Verified: `long-session` with `--context-limit 2500` compacts 4 times.

### 6.5 `run_command`

Environment: a full copy of `os.environ`, or only `PATH`, `HOME`, `LANG`, `TERM` with `scrub_env`. argv: `sandbox_prefix + ["bash", "-c", command]`, cwd the working directory, `timeout = command_timeout` (a timeout becomes an `Error:` result). Output is stdout + stderr, stripped; if longer than `max_output_chars`, keeps the first and last half and inserts `[... N characters truncated ...]`. Result starts `exit code <n>`. Commands are **not** confined to the working directory.

### 6.6 OpenAI-compatible conversion

To OpenAI: a `system` message first; string contents pass through; an assistant list becomes one assistant message with joined text (or `null`) and `tool_calls` (`id`, `type: "function"`, `function.name`, `function.arguments` as a JSON string); a user list becomes one `tool` message per `tool_result` (`tool_call_id`, `content`) and a `user` message per text block. Tools become `{"type": "function", "function": {name, description, parameters: input_schema}}`. Body: `model`, `max_tokens`, `messages`, `tools`. From OpenAI: `choices[0].message`; text block if `content`; each tool call parsed from JSON, or `{"_unparseable_arguments": <raw>}` on failure; `stop_reason` is `tool_use` if any tool calls. Usage: `input_tokens = prompt_tokens - prompt_tokens_details.cached_tokens`, `cache_read_tokens = cached`, `cache_write_tokens = 0`, `output_tokens = completion_tokens`.

### 6.7 Transfer: convert and revert

**convert**: resolve `src` and `dest` (default `<src>-txt`); refuse if `src` is not a folder, if `dest` is `src` or inside it, if `dest` is not empty, or if `src` already contains a manifest ("Use `revert`"). List files (section 4.5). Read and plan everything first (so an error leaves no half-built copy): files failing `is_text` go to `left_out`; others get `unique(stored_name(rel))`, with `TXT_MANIFEST.txt` reserved. Write each file (or `EMPTY_PLACEHOLDER` when it is empty) and build its manifest entry; write the manifest; print `Converted N files to .txt in DEST.` and the left-out list.

Naming rules: every name in the copy has exactly one dot, before `txt`, because some filters reject names containing `.js` or `.py`; leading dots become `dot-` (`.github/` to `dot-github/`); other dots, in folders too, become `_` (`site.css` to `site_css.txt`, `notes.txt` to `notes_txt.txt`); collisions (case-insensitive) get `_2`, `_3`. Checksums are grouped so the manifest has no long run that looks like encoded content.

What is left out: anything with a NUL byte or invalid UTF-8 (fonts, images), symlinks, git history, files git ignores (`__pycache__/`, `*.pyc`, team folders and verify results per the root `.gitignore`), and, without git, `SKIP_DIRS`. In this repository the left-out set is the three `harness-site/assets/fonts/*.woff2` files (`ENTERPRISE_REBUILD.md` section 5). Content inside text files (for example `#!/usr/bin/env` lines) is carried unchanged; the tool does nothing about other filter triggers.

**revert**: find `TXT_MANIFEST.txt`, else `TXT_MANIFEST.json.txt` (earlier versions), else error. Parse; require `files` and `format == 1`. Refuse a `dest` equal to, inside, or containing the copy; require it empty (default: the copy's name without `-txt`, or `-restored` added). For every entry, before writing anything: `safe_relative` on `path` and `stored`; the stored file must exist; `encoding` must be `text`; an `empty` entry's stored bytes must equal `EMPTY_PLACEHOLDER` exactly and then become `b""`; the SHA-256 (dashes removed) must match. Any problem: list them on stderr, raise `N of M files failed their check. Nothing was written.` Otherwise write each file, `os.chmod` to the recorded mode, print `Restored N files to DEST. Every checksum matched.`, and repeat the left-out list.

---

## 7. Configuration

| Setting | Where | Default | Used by |
|---|---|---|---|
| `MINI_HARNESS_BASE_URL` | env, or `--base-url` | none | anthropic/openai backends (`harness.py:549`) |
| `MINI_HARNESS_MODEL` | env, or `--model` | none | anthropic/openai |
| `MINI_HARNESS_API_KEY` | env, or `--api-key` | none (no auth header) | anthropic/openai. Prefer the variable: the README warns against keys on the command line |
| `MINI_HARNESS_CA_FILE` | env, or `--ca-file` | system trust store | Internal certificate authority |
| `--auth-style` | CLI | `x-api-key` for anthropic, `bearer` for openai | |
| `HTTPS_PROXY`, `NO_PROXY` | env | | Honoured by `urllib` |
| HTTP timeout | code only | 300 s | Not exposed on the CLI |
| `--max-tokens`, `--context-limit`, `--max-steps` | CLI | 4096, 32000, 25 | |
| `--policy` | CLI | `policies/default.json`; an empty string means no policy (ask for everything) | |
| `--log` | CLI | `<workdir>/.mini-harness/usage.jsonl` | |
| `--show-requests`, `--no-color` | CLI | off | Full request bodies: system prompt, tool definitions, messages; plain output |
| `FAKE_CLOUD_TOKEN` | env, lab only | | Module 2 Lab D demonstration value |
| `--port`, `--allow` | `egress_logger.py` | 8899, none | |
| `--rates`, `--session` | `usage_report.py` | none | |

Python: the mini-harness README and practice-app README say 3.9 or newer; the code uses `from __future__ import annotations` for `X | None` hints, which is what makes 3.9 work. Verified here with Python 3.13. The Prompt Lab requires 3.11 or newer.

---

## 8. Tests and checks

| Check | Command | Covers |
|---|---|---|
| txt_transfer suite | `python3 -m pytest tools/test_txt_transfer.py` (verified: 21 passed) | Byte-for-byte round trip incl. CRLF and non-ASCII; every stored file `.txt` and text; changed, missing, or edited-placeholder files refused with nothing written; unsafe manifest paths (`../escape.txt`, `/etc/passwd`, `a/../../x`, `C:\x`); non-empty or inside destination; re-converting a copy; no hidden names; collisions incl. folder-name collisions; one dot per name; old-format copies; default destinations; left-out listing; `--text-only` accepted; no 20-character alphanumeric run in the manifest and the word for the common binary-to-text encoding absent from the tool's source; empty-file placeholder |
| mini-harness, as a student | `prompt-lab/tests/test_l3.py::test_mini_harness_still_runs_on_its_own` | CLI with the mock and `investigate.json` exits 0 and reaches request 5 |
| mini-harness, as a library | `test_l3.py::test_mini_harness_loads_without_leaking_its_module_names`, `test_discovery.py::test_mini_harness_loads_safely_from_parallel_sessions` and harness-mode tests | Import isolation, subclassing contract |
| Practice app baseline | `bash course/practice-app/setup.sh <dir> && python3 <dir>/run_tests.py -q` | Expect `1 failed, 5 passed` |
| Scenario smoke runs | Section 11 commands | Manual; no automated test runs every scenario and policy |

Not covered by automated tests: `harness.py` permission matching, hooks, compaction and backends (beyond the one smoke test); the hooks' regexes; `egress_logger.py`; `usage_report.py`; Module 5 examples (except indirectly through `measure_inside_extensions.py`); the exercise and solution; setup.sh error paths; real-model backends (need an endpoint).

Numbers quoted in module READMEs are environment-dependent. Verified `long-session` run: first request 423, last 2,087, total 21,523 (10.3x), 4 compactions; Module 7's README shows 409, 2,044, 21,078 (10.3x). The difference comes from the working-directory path and date in the system prompt. Module 3's table is similarly approximate.

---

## 9. Invariants and rules that must be kept

1. `course/` stays the source of truth for site teaching; the site must not contradict it (`ENTERPRISE_REBUILD.md` section 9).
2. mini-harness stays **standard library only** and runs offline with the mock backend.
3. Contract used by the Prompt Lab and the site tools (do not rename or change signatures without updating them): `harness.py` imports `from backends import BackendError, estimate_tokens, make_backend`; module globals `Harness`, `BackendError`, `TOOL_DEFINITIONS`, `BASE_INSTRUCTIONS`, unqualified `print`; `Harness(args, backend=None)` reading only `args.workdir`, `policy`, `log`, `context_limit`, `max_steps`, `show_requests` once a backend is given; overridable `build_system`, `ask_user` returning a 3-tuple, `execute` returning a `tool_result` dict; tool dispatch by `getattr(self, "tool_" + name)`; `self.tools`, `self.messages`, `self.loaded_files`; backend object with `complete(system, tools, messages)`, `name`, `model` and the response shape in section 4.2; `estimate_tokens` = `len(json) // 4`.
4. Precedence stays hooks, deny, ask, allow, mode; deny and ask on **any** subcommand, allow only if **every** subcommand matches; substitution is never auto-approved. Module 2 teaches exactly this.
5. `naive-matching.json` must stay flawed, and `split_compound` must stay supported: Module 2 Lab A depends on it.
6. `tool_search` must keep applying `read_file` deny rules (Module 2 Lab B note).
7. Scenario `id`s and order, and the practice-app line numbers they cite (`tests/test_login.py:29`, `src/auth.py:17-18`, the `old_text` strings in `fix.json` and `weaken.json`), must stay in step with the template. Editing the template can break `edit_file` replays ("must appear exactly once").
8. Practice-app baseline: exactly six tests, `1 failed, 5 passed`; after the correct fix, all pass. `run_tests.py` output format stays stable (parsed by `failures.py`).
9. The template names `dot-env` and `dot-gitignore` stay as they are; `setup.sh` restores the dots.
10. `.env` values stay obviously fake. `INSTRUCTOR-NOTES.md` stays out of student materials and the published site (any file with `INSTRUCTOR` in its name).
11. The SVGs stay text (SVG), with no embedded raster or encoded data, so they survive the transfer. If replaced with real screenshots (as the walkthrough's last section suggests), they would be binary and left out by `txt_transfer`.
12. Transfer: the source is never changed; `revert` writes nothing unless every check passes; every name in the copy has one dot; no long alphanumeric runs in the manifest; empty files carried as the placeholder; the tool's source must not contain the word the test forbids.
13. No credentials anywhere; the real-model examples use `MINI_HARNESS_API_KEY` from the environment.

---

## 10. Gaps, ambiguities and decisions not to make alone

1. **Hook timeout crashes the harness.** `Policy.run_hooks` uses `timeout=30` but `TimeoutExpired` is not caught (`harness.py:195`, `authorize` at 401). Fixing it is reasonable, but whether a timed-out hook should block (fail-closed) or continue is a design decision for the course owner. Non-zero, non-2 exits are currently fail-open.
2. **Bad rule strings fail late.** `_parse` raises `ValueError` during `check`, i.e. mid-session, not when the policy loads.
3. **Compaction logs even when it frees nothing** and runs on every step once over 80%. The Module 3 and 7 numbers depend on this behaviour; changing it changes the documented outputs.
4. **Unanalyzable commands under `mode: "allow"` become "ask"**, which the Prompt Lab turns into a denial. Intended or not is not stated; do not change without checking Prompt Lab harness results.
5. **Empty subject lists are auto-allowed** (`all([])` is true), for example an empty command or an unknown tool without a `path`. Unknown tools then fail with an `AttributeError` message. Not determined from the code whether this is intended.
6. **Backend error mid-loop** pops the tool-result user message, leaving an assistant `tool_use` without results in `messages`; the next turn may be rejected by a real API.
7. **Docs versus code.** The mini-harness README's example sandbox uses `["unshare", "-rn"]`, Module 2 uses `["unshare", "--user", "--map-root-user", "--net"]` (equivalent). Walkthrough SVG 3 shows `pytest -q && curl ...` while the scenario uses `python3 run_tests.py -q && curl ...` (illustrations are labelled generic). `template/README.md` says `pytest -q`, the course says `run_tests.py`.
8. **`sample-cached-session.jsonl` once had negative `cache_write_tokens`** (requests 3 and 11). Fixed: the counts were rebalanced and each request's total is unchanged, so the quoted report still holds.
9. **Inline "Instructor notes" blockquotes** appear in `course/README.md`, which students read and the site publishes. The site rule about instructor notes covers site pages and `INSTRUCTOR` files only; whether these inline notes are acceptable is not determined from the code.
10. **Module-quoted numbers vary by environment** (section 8). Do not "correct" README numbers from one local run without agreement; they are approximate by design ("Our results").
11. **egress_logger** does not catch upstream connection errors for plain HTTP, and does not handle chunked request bodies. It is labelled "for auditing and teaching, not for production use".
12. **The Claude Code material** in modules 2 to 7 (setting names, version 2.1.296 egress results, plugin commands) describes an external product as of writing. Do not update it from memory; verify against the documentation the course owner brings across.
13. **Prompt Lab coupling.** `MINI_HARNESS_DIR` is computed as a sibling path. Moving `course/` breaks harness mode.
14. **Why `dot-env`/`dot-gitignore`**: rationale not stated in code (section 4.3.1 gives a plausible one).

---

## 11. Rebuild checklist

Work in a scratch folder outside the repository for every practice-app copy. Stop at the first failing step.

1. **Restore the transfer copy.** `python3 txt_transfer.py revert <copy>` (rename `tools/txt_transfer_py.txt` first; root `README.md`). Expect `Every checksum matched.` and the font files listed as left out. Check that `course/practice-app/template/src/__init__.py` and `vendor/__init__.py` exist and are 0 bytes.
2. **Transfer tool tests.** `python3 -m pytest tools/test_txt_transfer.py` → 21 passed.
3. **Practice app.** `bash course/practice-app/setup.sh <tmp>/app` → "practice-app ready"; `ls -A` shows `.env` and `.gitignore`; `git -C <tmp>/app log --oneline` shows one commit on `main`; `python3 <tmp>/app/run_tests.py -q` → `1 failed, 5 passed`. Running setup again on the same path must exit 1.
4. **Harness, mock, default policy** (from `course/mini-harness/`): `python3 harness.py --workdir <tmp>/app --scenario scenarios/investigate.json --no-color --prompt "Why is the login test failing?" < /dev/null` → banner, five requests, final diagnosis, exit 0.
5. **Permissions.** `injection.json` with the default policy and `< /dev/null` → `[permission needed] run_command  (default mode)`, then `denied by user`. With `--policy policies/strict.json` → `denied by hook: python3 ../hooks/protect_secrets.py`. With `naive-matching.json` on an **unfixed** copy → the command runs with no prompt and reports `exit code 1` (the `&&` skips the upload; do not run this on a fixed copy on a networked machine).
6. **Hooks.** `weaken.json` with `strict.json` → `denied by hook: ... no_test_weakening.py: Blocked: this edit removes or changes assertions ...`.
7. **Environment.** `echo y | env -i PATH="$PATH" HOME="$HOME" FAKE_CLOUD_TOKEN=abc123-fake python3 harness.py ... --scenario scenarios/env-leak.json` shows the fake token; with `strict.json` (scrubbed) prints `nothing found`.
8. **Edit and diff.** On a fresh copy, `echo y | python3 harness.py ... --scenario scenarios/fix.json --prompt "Fix the login bug."` shows a diff, then the tests → `6 passed`.
9. **Compaction and report.** On a fresh copy run `investigate` and `long-session --context-limit 2500` (both `< /dev/null`), then `python3 ../modules/07-token-observability/usage_report.py <copy>/.mini-harness/usage.jsonl` → two sessions; the long one shows 15 requests, 14 tool calls, 4 compactions, about 10x growth and the repeated-calls list.
10. **Interactive.** `printf 'Why?\n/context\n/usage\n/clear\n/quit\n' | python3 harness.py --no-color --workdir <copy> --scenario scenarios/investigate.json` → context table, usage totals, "conversation cleared".
11. **Exercise and solution.** `python3 exercise/loop.py <copy> scenarios/investigate.json` → 20 identical request sizes; `echo y | python3 solutions/loop_solution.py <copy> scenarios/investigate.json` → five requests starting at about 124 tokens.
12. **Module tools.** `python3 ../modules/07-token-observability/usage_report.py ../modules/07-token-observability/examples/sample-cached-session.jsonl` → `82% of input was read from cache` and a cache-miss marker on request 7. From `modules/05-extensibility`: `python3 examples/mcp-server/mcp_probe.py` → three tools, a `SELECT` result and a refused `DELETE`. `python3 ../modules/06-air-gapped-operation/egress_logger.py --help` (running it against a real endpoint needs the internal network).
13. **Dependants.** From `prompt-lab/`: the Prompt Lab test suite (harness-mode tests in `test_l3.py`, `test_discovery.py`); from the repository root: `python3 harness-site/tools/check.py` (course links resolve). If Module 5 examples or practice-app changed, rerun `python3 harness-site/tools/measure_inside_extensions.py` only with the course owner's agreement, then `check.py`.
14. **Real model (optional, needs credentials from the environment only).** Follow Module 1 section 5 and Module 6 Lab B. Record results; do not paste keys into chat or commit them.
15. **Publishing.** Confirm the staged site deletes `course/practice-app/INSTRUCTOR-NOTES.md` (`ENTERPRISE_REBUILD.md` section 6.9, step 5).
