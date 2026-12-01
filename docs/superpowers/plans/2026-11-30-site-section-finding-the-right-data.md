# Site Section "Finding the Right Data" Implementation Plan

> **For agentic workers:** Work through this plan task by task, in order, in this repository. If you have the superpowers skills, use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking. **Every task ends with a draft pull request and a stop:** summarize what changed, what is left and what the course owner must decide, and do not start the next task until they say so.

**Goal:** Add a tenth page to the "Inside the Harness" site that shows an agent looking for the right dataset among 200: how what its tools return decides whether it finds it, what that costs, and why the cheap, finished, confident answer can be the wrong one.

**Architecture:** The page draws recorded sessions, like every other page on the site. The sessions come from the Dataset Discovery Challenge engine already in this repository (`prompt-lab/promptlab/discovery/`), run on its synthetic catalogue: eight tool designs against the three practice questions. A small recorder in the Prompt Lab writes one results file; a standard-library import tool in the site turns it into content; the page reads that content and never runs anything. The narrative follows one question through three designs. The sandbox lets a student change three design settings and see which recorded session results.

**Tech Stack:** Site: plain HTML, CSS and ES modules, no build step, no dependencies; Python standard library for `tools/`. Recorder: Python 3.11 or later inside the existing `prompt-lab` package with its pinned dependencies. Optional development checks: Node (no packages) and the pre-installed Playwright.

**Spec:** `docs/BUILD_SPEC.md` (the site's contract; Task 1 adds section 6.9 to it), `docs/DATASET_DISCOVERY_SPEC.md` (the exercise the page shows), and `docs/AGENT_PLAYBOOK.md` (how sections are built here; read it in full first).

---

## Background and decisions

**Why this exists.** The course owner asked for a website section to go with the advanced data challenge. The plan for student exercises (`2026-11-24-student-exercises.md`) left it out because a page needs its own measured, synthetic data and an entry in the site's build spec.

**Two tracks now exist for the data challenge. Know which one this page is built on.**

- Four handoff plans in this directory (catalogue, MCP servers and orchestrator, verifier, student exercises) describe a system to be built on another machine against real PostgreSQL data. None of that code is in this repository, and none of its results may be published.
- Separately, `docs/DATASET_DISCOVERY_SPEC.md` and `prompt-lab/promptlab/discovery/` (phase D1, merged) build a Dataset Discovery Challenge inside the Prompt Lab, with a generated catalogue of 200 small tables, planted traps, eight questions with computed answers, and a scripted stand-in model. It runs here, offline, and everything in it is synthetic.

This page is built on the second, because it is the only one that can be measured in this repository and published. The orchestrator and the verifier from the first track have no page in this plan; see Out of scope.

**What the engine provides today** (read `prompt-lab/tests/test_discovery.py` to see each working):

- `synthetic.build()` gives the catalogue, the practice questions `p1` to `p3` and the held-back questions `h1` to `h5`; `write_database(path)` writes the SQLite file.
- `run_discovery_session(question, design, model, catalog, database, store=...)` runs one session and returns a `Run` whose `session` holds `per_request` (each request's input split into `fixed`, `conversation` and `tool_results`), `messages`, `call_log` (tool, input, failed, result size), `datasets_queried` and `limits`; `check_details` holds the score, the answer, and the trap fallen into, if any.
- `Design(name, settings, notes)` and `load_design(folder)`; the committed designs `discovery/baseline` (returns everything) and `discovery/reference` (five results, each with its note).
- The stand-in model is `load_models()["mock-new"]`. It is a script that reads tool results: it takes the right dataset when a search result shows a note for it, and otherwise whichever of the right dataset and the trap ranks first.
- Recorded behaviour on that model: the baseline hits the 60,000 token limit on every question; a design with no notes is right only on the straightforward question and falls into the trap on the others, finishing within budget; the reference design is right on all; notes that the search result does not show change nothing.

**Another session is still building in `prompt-lab/promptlab/discovery/`** (phases D2 and D3: scoring commands, team folders, a session log reader, a leaderboard). Task 1 checks what has landed. Where D2 already provides something this plan specifies (for example reading a session's log), use it and say so. Add files; do not restructure theirs.

**Decided by the course owner:**

- A website section for the data challenge.
- The site's standing rules, in the playbook: explain real functionality, show the mechanism moving, keep the general explanation and a concrete case together, desktop only, no game elements, instructor material never prominent.

**Decided by the plan's author (the owner can overrule any of these; Task 1 puts them in front of the owner):**

- **Built on the Discovery Challenge's synthetic catalogue,** for the reason above.
- **Practice questions only.** The page shows `p1` to `p3` and never `h1` to `h5`, so the held-back set stays unspoiled for anyone running the exercise on the synthetic catalogue. It does show the practice questions' traps and the reference notes for them, so it is a debrief or a demonstration, not something to hand out before teams tune on those three questions.
- **The agent on the page is the scripted stand-in until a real study exists,** and the page says so in a banner, as the Prompt Lab page does. The sizes, limits, tool results and scoring are produced by the real engine; the agent's choices are a script. A later run with a real model on the synthetic catalogue can replace it through the same import.
- **Signature moment:** one question, three designs side by side. The first runs out of budget. The second finishes in a few requests, cheaply, with the wrong number. The third is right. The second looks most like success.
- **The page is section 9 of 10,** before the final review. Title: "Finding the right data".

## Global Constraints

From `docs/BUILD_SPEC.md` section 2 and the playbook; `harness-site/tools/check.py` enforces most of them.

- **Static, offline, no dependencies.** No build step, package manager or CDN. No `http://` or `https://` in HTML, CSS, JS or JSON except the SVG, XLink and XHTML namespace URIs.
- **Works from a subpath.** Resolve paths against `import.meta.url` (`SITE_ROOT` in `common.js`), never against `/`.
- **All text, numbers and defaults live in `content/*.json`.** JavaScript draws and wires; it holds no prose.
- **Every number on the page is measured by this repository's code, or labelled illustrative.** The generated content file is never edited by hand.
- **Only synthetic data.** The import refuses a results file that was not recorded on the committed synthetic catalogue, or that contains a held-back question.
- **No emoji or pictographs. Never the word "beginner".**
- **Accessibility:** every inline SVG has `role="img"` and a name, or `role="group"` when it has operable parts (`setSceneInteractive`); every button has a text label; every state change is announced in an `aria-live` region; colour is never the only signal; focus is always visible and survives a redraw.
- **Motion:** interface feedback under 300ms. With reduced motion, every scene shows its end state at once.
- **Desktop only:** test at 1280, 1440 and 1920 pixels wide, in light and dark themes.
- **`localStorage` is optional.** The page works when storage throws.
- **Python standard library only** in `harness-site/tools/`.
- **No points, ranks or win states.** The exercise has a leaderboard; this page does not show one.
- **One task, one draft pull request, then stop.** Paste the output of the checks into the pull request description.

## Review Focus

Conditions the tasks' main tests would otherwise miss. Each has a check or test in the task named.

1. **A setting that changes nothing.** Notes exist but the search result does not show them: the outcome is the same as with no notes. Expect: the page says the outcome did not change and why, as the flow simulations do (Tasks 4 and 5).
2. **A results file from real data, or with held-back questions, is given to the import.** Expect: it refuses, names the reason, and writes nothing (Task 3).
3. **The engine changes and the committed content goes stale.** Expect: a Prompt Lab test fails, naming the command that regenerates it (Task 3).
4. **The scripted agent is mistaken for a real model.** Expect: a visible banner while the content says the agent is scripted; `check.py` fails if the banner element is missing from the page (Tasks 3 and 4).
5. **A session that hit a limit has no final answer.** Expect: every place that shows an answer shows "No answer: stopped at 60,000 input tokens" (from content), never an empty space or "undefined" (Tasks 4 and 5).
6. **Request parts that do not add up.** Expect: `check.py` verifies fixed, conversation and tool results sum to each request's total, and the per-request figures sum to the session's (Task 3).

## File structure

```
docs/BUILD_SPEC.md                               modified: section 6.9, scope, phases, changelog
prompt-lab/
  promptlab/discovery/demo.py                    new: record the eight designs on the three practice questions
  tests/test_discovery_demo.py                   new
harness-site/
  tools/import_discovery.py                      new: results file -> content/discovery-results.json
  tools/check.py                                 modified: schemas, check_discovery
  tools/test_discovery.mjs                       new: optional Node check of the pure model
  content/discovery.json                         new: all text, steps, labels, explanations
  content/discovery-results.json                 new: generated; do not edit
  content/quizzes.json                           modified: four questions, one in the review
  content/site.json                              modified: the section card
  sections/discovery.html                        new
  sections/*.html, index.html                    modified: navigation link; "Section N of 10"
  assets/js/discovery-model.js                   new: pure functions, no DOM
  assets/js/discovery.js                         new: the page
  assets/css/site.css                            modified: styles from existing tokens
  README.md                                      modified: course-map row, content table, numbers note, layout
.github/workflows/prompt-lab.yml                 modified: also run when the generated content or import tool changes
```

---

### Task 1: Agree the section before building it

**Files:**
- Modify: `docs/BUILD_SPEC.md`

- [ ] **Step 1: Read** `docs/AGENT_PLAYBOOK.md` in full, `docs/BUILD_SPEC.md` sections 2, 5 and 6, `docs/DATASET_DISCOVERY_SPEC.md`, and `harness-site/README.md`. Open `sections/loop.html` and `sections/flows.html` in a browser through `python3 harness-site/tools/serve.py` to see the house style working.

- [ ] **Step 2: Check what has landed since this plan was written.** `git log --oneline -15 -- prompt-lab/promptlab/discovery prompt-lab/discovery`. Note whether phase D2 (commands, `score.py`, a log reader, team folders) or D3 is merged, and whether anything named in "What the engine provides today" has moved or been renamed. Run `cd prompt-lab && python -m pytest tests/test_discovery.py -q`. Expected: pass.

- [ ] **Step 3: Add section 6.9 to `docs/BUILD_SPEC.md`,** in the form of sections 6.7 and 6.8, containing:
  - **Concept:** "An agent cannot read 200 datasets. What its tools return decides whether it finds the right one, and what the search costs."
  - **Signature moment,** as decided above.
  - **Source:** the Discovery Challenge engine on its synthetic catalogue, eight designs on three practice questions, recorded by `promptlab/discovery/demo.py` and imported by `tools/import_discovery.py`.
  - **Narrative:** the seven steps in Task 4.
  - **Sandbox:** the three settings and the question chooser in Task 5.
  - **Honesty rules:** the scripted-agent banner; practice questions only; "Synthetic catalogue; not a benchmark" beside every figure.
  - **Acceptance criteria:** the playbook's section 13 list, plus: an unchanged outcome is stated; a stopped session shows its stop reason wherever an answer would be.

  Also change "eight interactive sections" in section 3 to nine with a row for this one, add rows 8a, 8b and 8c (data; page and narrative; sandbox and checks) to the phases table in section 9, and add a changelog entry.

- [ ] **Step 4: Run** `python3 harness-site/tools/check.py`. Expected: passes, unchanged.

- [ ] **Step 5: Commit** with message `Spec: site section 6.9, finding the right data`, push, and open a draft pull request.

- [ ] **Step 6: Stop and ask the owner,** in the pull request summary and in your message:
  1. to approve section 6.9, including the signature moment;
  2. whether a page that shows the practice questions' traps and the reference notes is acceptable, given teams tune on those questions when the exercise runs on the synthetic catalogue (the alternative is a fourth, page-only question added to the generator, which costs a change in the other session's code);
  3. the title and its place as section 9 of 10;
  4. whether to wait for phase D2 before recording, if step 2 found it close;
  5. where "Go deeper" should point. The Prompt Lab page links to `../prompt-lab/README.md`, but the Pages workflow publishes only `harness-site/` and `course/`, so on the published site that link appears to lead nowhere. Report it; do not change the existing page in this plan.

---

### Task 2: Record the sessions

**Files:**
- Create: `prompt-lab/promptlab/discovery/demo.py`, `prompt-lab/tests/test_discovery_demo.py`

**Interfaces:**
- Consumes: `synthetic.build`, `SQLiteDatabase`, `Design`, `load_design`, `run_discovery_session`, `ToolSettings`, `HardLimits`, `Limits`, `Store`, `load_models`, `DISCOVERY_DIR`, `SYNTHETIC_DIR`.
- Produces:

```python
DESIGN_AXES = ("results", "shows_notes", "has_notes")

def demo_designs() -> list[tuple[dict, Design]]        # eight: every combination of the three axes
def record_demo(out: Path, model_id: str = "mock-new") -> Path
```

Each design is described by `{"id": str, "results": "few" | "everything", "shows_notes": bool, "has_notes": bool}`. Its id is the three values joined, for example `few-shown-notes`, `few-hidden-none`, `everything-shown-notes`. Settings: `few` starts from `discovery/reference/tools.yaml`, `everything` from `discovery/baseline/tools.yaml`; `shows_notes` adds or removes `note` in `search.show` and `describe.show`; `has_notes` uses the reference notes or none.

`record_demo` builds the synthetic catalogue in a temporary folder, runs every design on `p1`, `p2` and `p3` once with a temporary store, and writes one JSON file:

```json
{
  "kind": "discovery-demo",
  "created": "YYYY-MM-DD",
  "agent": {"kind": "mock", "id": "mock-new", "display": "..."},
  "catalogue": {"sha256": "<of prompt-lab/discovery/synthetic/catalog.yaml>", "datasets": 200},
  "limits": {"max_requests": 25, "max_input_tokens": 60000, "max_result_chars": 8000, "max_query_rows": 50},
  "questions": [{"id", "kind", "text", "answer", "datasets", "traps"}],
  "designs": [{"id", "results", "shows_notes", "has_notes"}],
  "sessions": [{"design", "question", "status", "stop", "requests", "tokens", "session", "check_details"}]
}
```

`questions` leaves out `verify_sql` and `mock`. `agent.kind` is `"mock"` when the run's label is `synthetic`, otherwise `"model"`. `created` is passed in by the caller's clock but is the only field that varies between runs; everything else is fixed by the generator's seed.

- [ ] **Step 1: Write the failing tests**

```python
def test_eight_designs_cover_every_combination():
    ids = [d["id"] for d, _ in demo_designs()]
    assert len(ids) == len(set(ids)) == 8
    assert {(d["results"], d["shows_notes"], d["has_notes"]) for d, _ in demo_designs()} == set(
        itertools.product(("few", "everything"), (True, False), (True, False)))

def test_record_demo_shape(tmp_path):
    data = json.loads(record_demo(tmp_path / "demo.json").read_text())
    assert data["kind"] == "discovery-demo" and data["agent"]["kind"] == "mock"
    assert [q["id"] for q in data["questions"]] == ["p1", "p2", "p3"]
    assert all("verify_sql" not in q and "mock" not in q for q in data["questions"])
    assert len(data["sessions"]) == 24
    assert data["catalogue"]["sha256"] == hashlib.sha256((SYNTHETIC_DIR / "catalog.yaml").read_bytes()).hexdigest()

def test_recorded_outcomes_match_the_engine(tmp_path):
    s = by_design_and_question(record_demo(tmp_path / "demo.json"))
    assert s["few-shown-notes", "p2"]["check_details"]["correct"] is True
    assert s["few-shown-none", "p2"]["check_details"]["trap"]["dataset"] == "orders_export_full"
    assert s["few-hidden-notes", "p2"]["check_details"]["correct"] is False        # notes the search does not show
    assert all(s[d, q]["status"] == "hit_limit" for d in everything_ids for q in ("p1", "p2", "p3"))
    assert all(s[d, "p1"]["check_details"]["correct"] for d in few_ids)            # the straightforward question

def test_record_demo_is_repeatable(tmp_path):
    a, b = (json.loads(record_demo(tmp_path / n).read_text()) for n in ("a.json", "b.json"))
    for doc in (a, b):
        strip_times(doc)            # latency fields and "created"
    assert a == b
```

If a recorded outcome differs from an assertion in `test_recorded_outcomes_match_the_engine`, do not bend the recorder to fit. Work out whether the engine or this plan is wrong, keep the test true to what the engine does, and report the difference.

- [ ] **Step 2: Run** `cd prompt-lab && python -m pytest tests/test_discovery_demo.py -q`. Expected: fails on import.
- [ ] **Step 3: Implement `demo.py`.** Add `python -m promptlab.discovery.demo OUT` as its entry point, taking the output path.
- [ ] **Step 4: Run the tests,** then the whole Prompt Lab suite. Expected: pass.
- [ ] **Step 5: Commit** with message `Record the discovery demonstration sessions`. No pull request yet: this ships with Task 3.

---

### Task 3: Import the data and check it

**Files:**
- Create: `harness-site/tools/import_discovery.py`, `harness-site/content/discovery-results.json`
- Modify: `harness-site/tools/check.py`, `prompt-lab/tests/test_discovery_demo.py`, `.github/workflows/prompt-lab.yml`, `harness-site/README.md`

**Interfaces:**
- Consumes: the results file from Task 2.
- Produces:

```python
def convert(results: dict, catalogue_sha256: str) -> dict        # raises ValueError with the reason
def main(argv: list[str] | None = None) -> int                   # --results FILE [--out FILE]
```

`convert` refuses, writing nothing, when: `kind` is not `discovery-demo`; `catalogue.sha256` differs from `catalogue_sha256` (the hash of the committed `prompt-lab/discovery/synthetic/catalog.yaml`, which `main` computes); any question id does not start with `p`; a design and question pair is missing or repeated.

`content/discovery-results.json`:

```json
{
  "generated_by": "tools/import_discovery.py",
  "source": "<results file name>", "created": "YYYY-MM-DD",
  "agent": {"kind": "mock", "display": "..."},
  "catalogue": {"sha256": "...", "datasets": 200, "synthetic": true},
  "limits": {...},
  "questions": [{"id", "kind", "text", "answer", "datasets", "trap": {"dataset", "value", "why"} | null}],
  "designs": [{"id", "results", "shows_notes", "has_notes"}],
  "sessions": [{
    "design", "question",
    "outcome": "correct" | "trap" | "limit" | "wrong",
    "why": "<check_details.why>",
    "answer": "<text>" | null, "declared": [...] | null, "queried": [...],
    "requests": 4,
    "input_tokens": 0, "output_tokens": 0,
    "split": {"fixed": 0, "conversation": 0, "tool_results": 0},
    "per_request": [{"fixed": 0, "conversation": 0, "tool_results": 0, "total": 0}],
    "largest_result_chars": 0,
    "calls": [{"tool", "input", "result_chars", "cut": false, "failed": false, "excerpt": "<first 320 characters of the result>"}]
  }]
}
```

`outcome` is `limit` when the session's status is `hit_limit`; `correct` when `check_details.correct`; `trap` when `check_details.trap` is set; otherwise `wrong`. `cut` is true when the result text contains the engine's size-limit notice. `excerpt` comes from the matching tool result in `session.messages`, with newlines kept. `input_tokens` and `split` are sums over `per_request`.

**`check.py` additions.** Schemas for `discovery.json` (added in Task 4; register it now as optional until then) and `discovery-results.json`, and `check_discovery_results`, which fails when:
- a session's `per_request` parts do not sum to that request's `total`, or `split` and `input_tokens` are not the sums of `per_request`;
- a design and question pair is missing or repeated, or names an unknown design or question;
- `outcome` is `limit` and `answer` is not null, or `outcome` is `correct` and `queried` does not equal one of the question's `datasets`;
- any question id does not start with `p`;
- `catalogue.sha256` is not the hash of the committed synthetic `catalog.yaml`;
- `largest_result_chars` exceeds `limits.max_result_chars`.

- [ ] **Step 1: Write the failing tests** (in `prompt-lab/tests/test_discovery_demo.py`, which loads the site tool by path).

```python
def test_committed_site_content_matches_the_engine(tmp_path):
    fresh = import_discovery.convert(json.loads(record_demo(tmp_path / "d.json").read_text()), synthetic_sha())
    committed = json.loads(SITE_CONTENT.read_text())
    for doc in (fresh, committed):
        doc.pop("created"); doc.pop("source")
    assert fresh == committed, "Regenerate: python -m promptlab.discovery.demo OUT, then harness-site/tools/import_discovery.py --results OUT"

def test_import_refuses_another_catalogue(tmp_path):
    with pytest.raises(ValueError, match="synthetic catalogue"):
        import_discovery.convert(demo_results, "0" * 64)
def test_import_refuses_held_back_questions(tmp_path): ...        # a question id "h1": ValueError naming it
def test_import_refuses_other_kinds_of_file(tmp_path): ...        # kind "study"
def test_outcomes_are_classified(tmp_path):
    out = by_pair(import_discovery.convert(demo_results, synthetic_sha()))
    assert out["few-shown-notes", "p2"]["outcome"] == "correct"
    assert out["few-shown-none", "p2"]["outcome"] == "trap"
    assert out["everything-shown-none", "p2"]["outcome"] == "limit" and out["everything-shown-none", "p2"]["answer"] is None
def test_split_adds_up(tmp_path): ...                             # every session: sums as check.py requires
def test_excerpt_shows_the_note_when_the_design_shows_it(tmp_path):
    first = out["few-shown-notes", "p2"]["calls"][0]
    assert first["tool"] == "search_catalog" and "Use sls_ord_hdr instead" in first["excerpt"]
```

Also add, in a new `harness-site/tools` self-test or as cases in the Prompt Lab test file, one case per `check_discovery_results` rule: a copy of the committed content with that rule broken makes `check.py`'s function report an error naming the rule.

- [ ] **Step 2: Run** the tests. Expected: fail.
- [ ] **Step 3: Implement** `import_discovery.py` and the `check.py` additions. Generate the content: `cd prompt-lab && python -m promptlab.discovery.demo /tmp/claude-scratch/demo.json` (use your scratch directory), then `python3 harness-site/tools/import_discovery.py --results <that file>`.
- [ ] **Step 4: Read the generated file yourself.** For `p2`, write down the three sessions the narrative uses (`everything-shown-none`, `few-shown-none`, `few-shown-notes`): requests, input tokens, largest result, answer. These are the numbers the page is about; if they do not tell the story in "Signature moment" (the middle one cheapest or nearly so, finished, and wrong), stop and report before building the page.
- [ ] **Step 5: Add the generated content and the import tool to the path filters** in `.github/workflows/prompt-lab.yml`, so the drift test runs when either changes.
- [ ] **Step 6: Run** `python3 harness-site/tools/check.py` and the Prompt Lab suite. Expected: pass.
- [ ] **Step 7: Update `harness-site/README.md`:** in "Where the numbers come from", a paragraph for this page in the manner of the Prompt Lab one, with the two commands; in "Edit content", the two new files.
- [ ] **Step 8: Commit** with message `Site phase 8a: measured data for finding the right data`, push, open a draft pull request with the three sessions' figures from step 4 in its description, and stop.

---

### Task 4: The page, the narrative and the signature scene

**Files:**
- Create: `harness-site/content/discovery.json`, `harness-site/sections/discovery.html`, `harness-site/assets/js/discovery-model.js`, `harness-site/assets/js/discovery.js`, `harness-site/tools/test_discovery.mjs`
- Modify: `harness-site/assets/css/site.css`, `harness-site/tools/check.py`

**Interfaces:**
- Produces, in `discovery-model.js` (no DOM, no fetch):

```js
export function sessionFor(results, settings, questionId)   // settings: {results, shows_notes, has_notes} -> session
export function designId(settings)                           // "few-shown-notes"
export function windowSegments(session, uptoRequest, tokensPerBlock)   // [{role, blocks}] for drawBlocks
export function outcomeKey(session)                          // "correct" | "trap" | "limit" | "wrong"
export function compareKey(before, after)                    // which explanation applies; see Task 5
export function answerText(session, content)                 // the answer, or the stop sentence from content
```

`windowSegments` maps `fixed` to the `system` and `tools` roles together as the site already draws fixed overhead, `conversation` to `user` and `model`, and `tool_results` to `result`; read `loop.js` and `context.js` and reuse their mapping, do not invent one. `tokensPerBlock` comes from `discovery.json`; choose it so the 60,000 token limit fits the scene at 1280 pixels and state it on the page ("One block = N tokens").

**`content/discovery.json`** holds: `id` (`"discovery"`), `concept`, `module_link`, `source_note`, `tokens_per_block`, `banner` (the scripted-agent sentence), `scope_note` ("Synthetic catalogue of 200 tables; three practice questions; not a benchmark."), `stop_sentence` (with a placeholder for the limit), `narrative` (`question: "p2"`, `designs: [three ids]`, their column headings), `steps`, and the labels and explanations Task 5 adds. No sentence in it states a number that is in the results file; steps name a design, question and request, and the page fills the figures in.

**The narrative.** (Corrected after Task 3: the engine's limit is on a session's total input across all requests, not on context size. Draw session budgets, not context windows; `docs/BUILD_SPEC.md` section 6.9 has the corrected steps and takes precedence over the table below.) One pinned scene: three session budgets side by side for question `p2`, each showing the total input sent so far against the 60,000 token limit line, as the token growth page draws total input paid, filled by `drawBlocks`. Under each: requests so far, input tokens so far, and the outcome once reached. Seven steps, Back and Next, arrow keys, built with `createScrolly`; `onStep(index)` rebuilds the scene from the index alone:

| Step | Scene | The text must say |
|---|---|---|
| 1 | Three empty windows; the question above them | The agent has four tools and no other way to see the data. It is not told which of 200 datasets answers the question. |
| 2 | First window after its first search | This design's search returns every dataset. One result is cut at the size limit; say how many characters, and what share of the session's budget one such result uses. |
| 3 | First window at its limit | It stops at the input limit after however many requests, with no answer. Listing is not searching. |
| 4 | Second window after its first search | Five results. The inviting name ranks first. Show the excerpt of what the agent saw. |
| 5 | Second window finished | It queries that dataset and reports its number, in few requests and few tokens. It finished. The number is wrong: the dataset repeats some orders. Name the trap from the data. |
| 6 | Third window after its first search | The same search, but each result carries a note written by someone who knows the data. Show the excerpt with the note. |
| 7 | All three finished | The right dataset, the right number. Put the three sessions' requests, tokens and outcomes side by side. The tools were the same four; what differed is what they returned. |

Every step's text gives what the software did, with the real tool names, dataset names and figures. No morals.

**The page.** Copy `sections/loop.html`. Keep, in order: badge ("Section 9 of 10"), title, concept, block-scale note, the banner (`<p class="lab-banner" id="agent-banner" role="note" hidden>`, shown when `agent.kind` is `"mock"`), the scope note, the narrative block, the quiz block with `data-quiz="discovery"` (empty until Task 5), "Go deeper", the source note. Leave a marked place for the predict and sandbox blocks. Do not add the page to the navigation or the landing page yet; it is reachable by its address only until Task 5.

**`check.py`:** make `discovery.json` required; add `check_discovery`, which fails when a narrative step names a design, question or request index that does not exist in the results; when `sections/discovery.html` has no `#agent-banner`; or when any string in `discovery.json` contains a number of three or more digits (figures belong in the results file).

- [ ] **Step 1: Write the failing Node check,** `tools/test_discovery.mjs`, in the manner of `tools/test_flows.mjs`: it loads the two content files and asserts, for all 24 sessions, that `sessionFor(results, settings, q)` returns the session whose design id is `designId(settings)`; that `windowSegments` at the last request sums to the session's `input_tokens` within one block per role; that `answerText` of a stopped session contains the limit and no `"undefined"` or `"null"`; that `outcomeKey` equals the session's `outcome`.
- [ ] **Step 2: Run** `node harness-site/tools/test_discovery.mjs`. Expected: fails (module missing).
- [ ] **Step 3: Implement** `discovery-model.js`, then `discovery.json`, the page, `discovery.js` and the styles, using existing tokens in `site.css` and existing primitives in `scene.js`.
- [ ] **Step 4: Run** the Node check and `python3 harness-site/tools/check.py`. Expected: pass.
- [ ] **Step 5: Look at it.** Serve the site and step through the narrative at 1280, 1440 and 1920 pixels, light and dark, with reduced motion on and off, using only the keyboard. Take a screenshot of step 7 at 1440 pixels in each theme with Playwright (`deviceScaleFactor: 2`) into your scratch directory and send both to the owner with the pull request. Check the browser console is clean and no request leaves the local server.
- [ ] **Step 6: Commit** with message `Site phase 8b: finding the right data, narrative`, push, open a draft pull request with the check output and the screenshots, and stop.

---

### Task 5: The sandbox, the checks and the wiring

**Files:**
- Modify: `harness-site/content/discovery.json`, `harness-site/sections/discovery.html`, `harness-site/assets/js/discovery.js`, `harness-site/assets/js/discovery-model.js`, `harness-site/tools/test_discovery.mjs`, `harness-site/tools/check.py`, `harness-site/content/quizzes.json`, `harness-site/content/site.json`, `harness-site/index.html`, every `harness-site/sections/*.html`, `harness-site/assets/css/site.css`, `harness-site/README.md`

**Predict, then reveal.** Unscored, placed after the narrative's step 4 is described and before the sandbox: "The agent finished in a few requests and reported a number. Before you look: is it right?" Three choices from content; the reveal gives the recorded answer, the expected one and the trap's description.

**The sandbox: design the tools.** Controls, each a labelled group of buttons with `aria-pressed`:

| Control | Choices |
|---|---|
| Question | the three practice questions, by their kind and text |
| A search returns | At most five matches / Every dataset |
| Each result shows | Name and description / Name, description and note |
| Catalogue notes | None written / Written by someone who knows the data |

One context window for the chosen session, drawn as in the narrative, with a stepper over its requests (Back, Next, Start over; Left and Right keys). A side panel (`div`, not `aside`) with:
- an `aria-live` paragraph explaining the current state;
- readouts: outcome, requests, input tokens, largest tool result, tokens in tool results;
- the tool calls in order: tool, arguments, result size, "cut at the size limit" where true, and the excerpt on request;
- the final two lines the agent wrote, or the stop sentence;
- for a wrong answer, the expected value and what the scorer recorded as the reason.

**Changing a setting compares before and after.** `compareKey(before, after)` returns one of: `now-correct`, `now-trap`, `now-limit`, `unchanged-notes-hidden` (notes exist but results do not show them), `unchanged-limit` (the search still returns everything, so the session still stops before the setting matters), `unchanged-nothing-to-fix` (the question had no trap), `unchanged`. `discovery.json` holds one explanation for each key and for each outcome; the panel shows the matching one. An unchanged outcome is always stated, with its reason.

**Knowledge check.** Four questions in `quizzes.json` tagged `discovery`, one of them added to `review.question_ids`. Topics:
1. What a search that returns every dataset does to a session.
2. An answer that finished quickly and cheaply with the wrong number: what would have prevented it (a note the search result shows, not a different prompt).
3. Notes were written and the outcome did not change: why.
4. Why the scorer counts a right number from the wrong dataset as wrong, and how it knows which tables were read.

Wrong choices are specific, plausible misconceptions. The correct choice is not the longest in more than half; `check.py` enforces this. Each has an explanation that teaches.

**Wiring.** Add the navigation link, before "Final review", to every page including the new one; change every "Section N of 9" badge to "of 10" and the review's to "Section 10 of 10"; add the card to `site.json` after the Prompt Lab's, with `activity` "Change the tool design"; update the README's course-map table (a row 9; the review becomes 10), keyboard table and layout list.

- [ ] **Step 1: Extend the Node check:** for every pair of the eight designs on every question, `compareKey` returns a key that has an explanation in `discovery.json`; `unchanged-notes-hidden` is returned exactly when the outcome is unchanged, notes exist in both or were just added, and results do not show them; changing nothing returns `unchanged`. Run it. Expected: fails.
- [ ] **Step 2: Implement** `compareKey`, the predict block, the sandbox and its content. Keyboard focus stays on the control that was used after the scene redraws.
- [ ] **Step 3: Add** to `check_discovery`: every `compareKey` name and every outcome has an explanation; each control's choices in content map to values the results contain.
- [ ] **Step 4: Write the four questions** and wire the page into the site.
- [ ] **Step 5: Run** the Node check, `python3 harness-site/tools/check.py`, and the Prompt Lab suite. Expected: pass.
- [ ] **Step 6: Run the playbook's section 10 quality gates on a stamped, staged copy,** not the source tree: copy the site, run `tools/stamp.py` on the copy, delete its `tools/`, serve it beside a copy of `course/`. Every page (the navigation changed on all of them) at 1280, 1440 and 1920 pixels in both themes: no console errors, no horizontal scroll, no request leaving the local server. Keyboard only. Reduced motion. Networking disabled. Script these with Playwright where you can; if an accessibility audit library is not available offline, say so and do the keyboard and landmark checks by hand.
- [ ] **Step 7: Read your own diff** as a reviewer would.
- [ ] **Step 8: Commit** with message `Site phase 8c: finding the right data, sandbox and checks`, push, open a draft pull request with every check's output and screenshots of the sandbox in three states (stopped at the limit, in the trap, correct) in both themes, and stop. In the summary, list the playbook's section 13 definition of done with each item marked done or not, and anything in the course material or the engine that you found wrong and did not fix.

---

## Out of scope

Do not build these. Each needs the owner's say and, mostly, things that do not exist here yet.

- **A page for the orchestrator or the verifier.** Their code is specified in this directory's earlier plans for another system and is not in this repository, so nothing about them can be measured here. Once the verifier's trap tables and checks are in this repository, a "confidently wrong analysis" lens could be recorded the same way; that is a separate section with its own spec entry.
- **Anything from real data,** including figures, names or timings from the owner's own run of the exercise.
- **The leaderboard,** team designs, or any comparison between people.
- **Held-back questions.**
- **Running the engine in the browser.** The page shows recordings.
- **A real-model study.** The import accepts one when it exists; producing it needs the gateway.
- **Changes to the existing Prompt Lab page or the Pages workflow,** including the "Go deeper" link reported in Task 1.
- **Changes to `prompt-lab/promptlab/discovery/` other than adding `demo.py`.**
