# Enterprise rebuild: design and development guide

This is the entry point for an agent (or a developer) rebuilding, repairing or extending this repository on the enterprise network after it has come across by the `.txt` transfer. It describes the whole system: what each part is, how the parts connect, the contracts between them, what the transfer leaves out, and the order in which to rebuild and check things.

It does not repeat the six detailed specifications already in `docs/`. It tells you which one to read for what, and it fills the gaps they leave for this situation. Where this document and a detailed spec disagree on a detail, the detailed spec is newer for that part. Where code and any document disagree, the code is what actually runs: report the difference rather than silently picking one.

---

## 0. Instructions for the agent

Read this section first and follow it for the whole task.

1. **Read before you write.** Read this document in full. Then read the documents in the table in section 3 that cover the part you are working on. Then read the code. Do not start from memory or from a general idea of what such a site or app usually looks like.
2. **Do not invent facts.** This repository is a training course. Its numbers come from measurements and recorded runs, and its claims come from the written course. If something you need is missing (a value, a model identifier, a policy, a design decision), do not make it up. Write it down in a `REBUILD_GAPS.md` file at the repository root, in the format given in section 12, and either use the documented fallback or stop and ask the course owner.
3. **Keep the rules in section 2.** They are requirements, not preferences. Several exist for security reasons on this network.
4. **Change in small steps and check after each one.** Use the checks in section 10. Do not report a step as done until its check has passed, and report a failing check with its output.
5. **Ask before anything outward-facing or hard to undo**: deleting files, changing shared configuration, contacting a service other than the model gateway, publishing the site, or putting anything real (non-synthetic) into the site.
6. **Mark what you could not verify.** If you could not test something (a browser, the real gateway, PostgreSQL), say so plainly in your report.

---

## 1. What this repository is

A training course on agentic development ("What Is a Harness?") with three working parts that share one repository:

| Part | Folder | What it is | Who uses it |
|---|---|---|---|
| The written course | `course/` | The source of truth for all teaching content: a main lesson, seven modules, a practice project with planted bugs and traps, and `mini-harness`, a small agent harness in standard-library Python | Students and instructors |
| The companion site, "Inside the Harness" | `harness-site/` | A static, offline website of 14 animated, explorable lessons that accompany the course | Students (in class or alone); instructors presenting |
| The Prompt Lab | `prompt-lab/` | A Python package, command line and FastAPI web app that measures how prompt quality and model generation affect results and token cost. It also runs two in-person team exercises: the Dataset Discovery Challenge and the Verification Challenge | Instructors (running studies and exercises); students (in class, through the web app) |
| Transfer tooling | `tools/` | `txt_transfer.py`, which converts the repository to `.txt` files for the transfer and back | Whoever moves the repository |

How they connect:

```
course/  ──(links: ../course/...)──────────────►  harness-site/  (static pages read course Markdown through doc.html)
   │                                                    ▲
   │ mini-harness (harness mode of the lab)             │ content/*-results.json
   ▼                                                    │ (written only by harness-site/tools/import_*.py,
prompt-lab/ ──(recorded, synthetic result files)────────┘  from synthetic or mock recordings)
   │
   ├─ CLI: prompt-lab ...           (studies, challenges, instructor tools)
   ├─ web app: prompt-lab serve     (class kit, bring-your-own-test, challenge leaderboards)
   └─ model gateway (OpenAI-compatible or Anthropic Messages API), URL and key from environment variables
```

The site never calls the Prompt Lab, the gateway or any database. It is plain files. The Prompt Lab results it shows are reduced, synthetic recordings committed as JSON.

---

## 2. Rules that are not negotiable

These come from the course owner and from the security requirements of this network. They apply to every change.

**Security and data**
- No credentials in the repository, ever: not in code, configuration, tests, commit messages or documentation. Credentials come only from environment variables (section 7.4). Do not ask anyone to paste a key into a chat.
- Only synthetic data may appear on the site. `import_discovery.py` and `import_verify.py` refuse anything else; do not bypass them. `import_prompt_lab.py` does not check (it only checks the file format), so confirm by hand that any study results you import contain no real or sensitive content.
- Held-back material (held-back questions and reports and their answer keys under `prompt-lab/discovery/synthetic/heldback*.yaml` and `prompt-lab/verify/synthetic/heldback*.yaml`) is instructor-only. It must never reach the site, a student's copy of the challenge, or a shared folder students can read.
- Instructor-only files (any file with `INSTRUCTOR` in its name) are never shown on the student site. The site build deletes them from the published copy (section 6.9).
- Code that a model or a student writes is run with containment (limits, working-directory isolation, permission rules), but this is not a security boundary. Do not describe it as one, and do not run untrusted code with credentials in its environment.
- `PROMPTLAB_ALLOW_COMMAND_CHECKS` stays `0` unless the course owner decides otherwise: with it on, students' shell commands run on the app server.

**The site**
- Static and offline. No build step, no package manager, no framework, no external URL of any kind (no CDN, no web fonts from the internet, no analytics). Everything it loads is in `harness-site/` or `course/`.
- Plain HTML, CSS and JavaScript modules (ES modules, loaded with `<script type="module">`).
- It is a teaching site, not a game: no scores beyond the self-check quizzes, no timers, no gamification.
- Instructor notes go in `harness-site/README.md`, never on a page students see.
- Every number it shows is measured or recorded, or is labelled "Illustrative" on the page.
- It must work with reduced motion (nothing moves until the reader asks), in dark and light themes, at phone width (390 px) and at projector width, and from the keyboard.

**The Prompt Lab**
- Python 3.11 or newer. Dependencies pinned in `prompt-lab/pyproject.toml` and `prompt-lab/requirements.lock`, installed from the internal package mirror.
- Prefer FastAPI, SQLAlchemy and PostgreSQL for anything new on the server side, consistent with what is there.
- Model identifiers in `config/models.yaml` must be confirmed against the gateway before a real study (several are marked `confirmed: false`).

**Working practice**
- Small, reviewable changes. Run the checks in section 10 before every merge.
- Record site changes in the changelog at the end of `docs/BUILD_SPEC.md` (a new version number per change).
- Do not put model identifiers in commit messages or code comments beyond configuration files.

---

## 3. Where to read what

| You are working on | Read, in this order |
|---|---|
| Anything | This document, then `README.md` (repository root) |
| The site: a full rebuild | `docs/SITE_REBUILD_BRIEF.md` (self-contained; written for exactly this), then `docs/BUILD_SPEC.md`, then `harness-site/README.md` |
| The site: one more lesson, or changing one | `docs/AGENT_PLAYBOOK.md`, then the lesson's part of `docs/BUILD_SPEC.md` section 6 and `docs/SITE_REBUILD_BRIEF.md` section 9 |
| The Prompt Lab | `docs/PROMPT_LAB_SPEC.md`, then `prompt-lab/README.md` |
| The Dataset Discovery Challenge | `docs/DATASET_DISCOVERY_SPEC.md`, then `prompt-lab/README.md` (its section) and `prompt-lab/discovery/INSTRUCTOR_GUIDE.md` |
| The Verification Challenge | `docs/VERIFICATION_CHALLENGE_SPEC.md`, then `prompt-lab/README.md` (its section) and `prompt-lab/verify/INSTRUCTOR_GUIDE.md` |
| The course content | `course/README.md` and the module READMEs; `course/mini-harness/README.md` for the harness |
| Moving the repository | `README.md` (root), section "Moving the repository as .txt files"; `tools/txt_transfer.py` |

Each specification ends with its open questions for the course owner. Treat those as known gaps (section 12), not as things to decide yourself.

### Component references (`docs/rebuild/`)

Each component also has a detailed reference, written from the code, with its file inventory, interfaces and signatures, data formats, algorithms and limits, configuration, tests, invariants, gaps and a rebuild checklist. Use these when you need more detail than the specifications give, or when you must rebuild a component whose code is damaged or missing.

| File | Component |
|---|---|
| [`rebuild/01-site-framework.md`](rebuild/01-site-framework.md) | The site's shared framework: page skeleton, shared JS modules, CSS architecture and tokens, content formats, `check.py`, serving and publishing |
| [`rebuild/02-site-lessons-1-7.md`](rebuild/02-site-lessons-1-7.md) | Lessons 1 to 7: anatomy, the agent loop, the context window, token growth, choosing an extension, inside an extension, subagents |
| [`rebuild/03-site-lessons-8-14.md`](rebuild/03-site-lessons-8-14.md) | Lessons 8 to 14: guardrails, where your data is kept, flow simulations, prompts across models, finding the right data, checking the answer, final review; the import tools and Node test models |
| [`rebuild/04-prompt-lab-core.md`](rebuild/04-prompt-lab-core.md) | The Prompt Lab engine and command line: configuration, tasks, backends, runs, study, judge, storage, harness mode |
| [`rebuild/05-prompt-lab-app.md`](rebuild/05-prompt-lab-app.md) | The Prompt Lab web app: routes, settings, templates, class kit, bring your own test, security notes |
| [`rebuild/06-challenges.md`](rebuild/06-challenges.md) | The Dataset Discovery and Verification challenges |
| [`rebuild/07-course-and-harness.md`](rebuild/07-course-and-harness.md) | The written course, the practice app, the mini-harness, module tools and the transfer tool |

Where a component reference and a specification disagree about intent, the specification wins; where they disagree about what the code does, the reference was written from the code, but check the code before acting.

---

## 4. Repository map

```
README.md                      overview; how to convert for transfer
tools/
  txt_transfer.py              .txt transfer: convert and revert (standard library only)
  test_txt_transfer.py         its tests (pytest)
docs/
  ENTERPRISE_REBUILD.md        this document
  BUILD_SPEC.md                the site's full specification and changelog (versioned)
  SITE_REBUILD_BRIEF.md        the site, briefed for a from-scratch rebuild
  AGENT_PLAYBOOK.md            how to add a lesson in the same style
  PROMPT_LAB_SPEC.md           the Prompt Lab
  DATASET_DISCOVERY_SPEC.md    the Dataset Discovery Challenge
  VERIFICATION_CHALLENGE_SPEC.md  the Verification Challenge
  superpowers/plans/           historical implementation plans (background only)
course/
  README.md                    the main lesson and course map
  ui-walkthrough/              what each screen of a harness shows (with images)
  practice-app/                the shared lab project; setup.sh copies template/ to a working folder
    template/                  note: dot-env and dot-gitignore are renamed on purpose; setup.sh restores the dots
  mini-harness/                harness.py (the reference harness), backends.py, hooks/, policies/, scenarios/, exercise/, solutions/
  modules/01..07/              one README per module, with examples and small tools
harness-site/
  index.html                   landing page and course map
  doc.html                     reader page: renders course Markdown (assets/js/markdown.js)
  sections/*.html              14 lesson pages, plus _style.html (a style reference page, not linked)
  assets/css/site.css          the whole design system (tokens, components, stage, every lesson's styles)
  assets/js/*.js               ES modules: shared (common, scene, quiz, stage-clock, stage-player, present, markdown) and one or two per lesson
  assets/fonts/                three variable woff2 fonts and their licences (fonts do not survive the transfer; section 5)
  content/*.json               all page text and data, one file per lesson, plus site.json and quizzes.json
  tools/                       check.py (the gate), serve.py, stamp.py, import_*.py, measure_inside_extensions.py, Node test models
prompt-lab/
  pyproject.toml, requirements.lock   package definition and pinned dependencies
  promptlab/                   the package (section 7)
  config/                      models.yaml, study profiles, harness policy
  tasks/                       four tasks, each with prompts, input, hidden material, answers, checks.py, rubric.yaml
  discovery/                   Dataset Discovery: synthetic catalogue and questions, baseline and reference tool designs, teams/_starter
  verify/                      Verification: synthetic reports and keys, baseline and reference checks, teams/_starter, results/
  tests/                       pytest suite
  data/, results/              created at run time (SQLite databases, study results); not in the repository
.github/workflows/             CI on the public copy (section 6.9 describes what to replace it with)
```

---

## 5. What the transfer changes and leaves out

The copy that arrives was made by `tools/txt_transfer.py convert`. Restore it with `revert` (instructions in the root `README.md`) before doing anything else. After a correct revert every file matches the original byte for byte, except for what is listed here.

| Item | State after transfer | What to do |
|---|---|---|
| Three font files, `harness-site/assets/fonts/*.woff2` | **Missing** (binary files are left out; the filter blocks encoded content) | The site works without them: CSS falls back to system fonts (section 6.3). To restore the intended look, obtain the fonts from an approved internal source (section 6.3 gives the exact files). Never load them from the internet. Record this in `REBUILD_GAPS.md` until done. |
| Git history | Not carried | Start a new repository from the restored files. The site's changelog (`docs/BUILD_SPEC.md` section 12) is the design history. |
| `.github/workflows/` | Carried, but GitHub Actions and Pages are not available internally | Recreate the same checks and the same publish steps in the internal CI (section 6.9 and section 10). |
| Hidden names (`.github`, `.gitignore`) | Restored by `revert` | Nothing. |
| Two empty files (`course/practice-app/template/src/__init__.py`, `.../vendor/__init__.py`) | Restored empty by `revert` | Nothing. |
| `prompt-lab/data/*.db` (SQLite) | Not in the repository; generated | `prompt-lab discovery synth` and `prompt-lab verify synth` rebuild the synthetic databases; other databases are created on first use. |
| `prompt-lab/results/` (study results) | Empty | Produced by a real study run (section 7.6). The site currently shows a committed **mock** study (`content/prompt-lab-results.json`, marked synthetic). |
| Python dependencies | Not carried | Install from the internal mirror using `prompt-lab/requirements.lock`. |
| Images under `course/ui-walkthrough/images/` | Carried: they are SVG, which is text | Nothing. If binary images are ever added, they will be left out like the fonts; the convert report and `TXT_MANIFEST` list every file left out. |

**Checked before writing this document:** a copy reverted from the transfer, without the fonts, passes `harness-site/tools/check.py`, the Prompt Lab `selftest`, the full pytest suite (255 passed, 3 skipped: the PostgreSQL tests, which need a database), and the three Node test models.

---

## 6. The site ("Inside the Harness")

`docs/SITE_REBUILD_BRIEF.md` is the full design and implementation brief. This section summarises the architecture and the contracts, and adds what matters on the enterprise network.

### 6.1 What it is

An *explorable explanation*: each lesson opens with a short scenario, then a full-width "stage" animation that plays one real mechanism step by step with the explanation text above it, then interactive or reference material, take-aways, a four-question self-check quiz and a link into the written course. The visual tone is light and editorial (paper background, ink text, serif display type), with a dark theme.

The 14 lessons, in navigation order: Harness anatomy; The agent loop; The context window; Token growth; Choosing an extension; Inside an extension; Subagents; Guardrails; Where your data is kept; Flow simulations; Prompts across models; Finding the right data; Checking the answer; Final review. `content/site.json` is the authoritative list (titles, page paths, summaries, the course module each pairs with).

### 6.2 Architecture

- **No build step.** Every page is a hand-written HTML file that loads `assets/css/site.css` and one ES module. The module loads its lesson's `content/<id>.json` with `fetch`, so the site must be served over HTTP, not opened from `file://`. `python3 harness-site/tools/serve.py` serves it on `http://127.0.0.1:8000/`.
- **Content and code are separate.** All visible text, numbers and lesson data live in `content/*.json`. Code draws them. Changing wording means editing JSON, then running `check.py`.
- **Shared modules** (exact exports; see the brief section 6 for behaviour):

| Module | Exports | Role |
|---|---|---|
| `common.js` | `loadContent`, `siteRoot`, `readerLink`, `resolveSiteLink`, `showLoadError`, `getCompleted`, `markCompleted`, `initPage`, `fillScenario`, `fillTakeaways`, `initLanding`, `initSection` | Page setup: navigation, theme toggle, pager, scenario and take-away blocks, progress in `localStorage` (key `harness-progress`, optional) |
| `scene.js` | `SVG_NS`, `ROLES`, `COMPONENTS`, `BLOCK`, `prefersReducedMotion`, `el`, `text`, `createScene`, `setSceneLabel`, `setSceneInteractive`, `drawModel`, `drawComponent`, `drawWorld`, `mountWorld`, `drawBlocks`, `legendSwatch`, `renderLegend`, `drawWindow`, `drawSegment`, `drawArrow`, `animate` | SVG drawing helpers and the shared visual vocabulary (token blocks coloured by role) |
| `stage-clock.js` | `createClock(container, {end, render, onFrame, onArrive})` | Time for a stage: the scene is a pure function of one number `t`; the clock moves `t` towards a target frame by frame |
| `stage-player.js` | `runStagePlayer({section, els, mount, caption, status, rate, watch, startAt})` | Play, Pause, Back, Next, the scrub bar, arrow keys, auto-play when in view, reduced-motion note; returns the stage with `jumpTo(k)` and `destroy()` |
| `present.js` | `addPresentMode(section, {play, prev, next})`, `isPresenting` | Present mode: full screen, one step per clicker press (Page Down/Up, arrows, Space), B/W to blank, Esc to leave |
| `quiz.js` | `pickQuestions`, `mountQuiz`, `initQuizzes` | Self-check quizzes from `content/quizzes.json` |
| `markdown.js` | `slug`, `renderMarkdown` | The reader page's Markdown renderer for course files |

- **The stage pattern** (brief section 7): one persistent SVG per stage; `render(t)` draws the whole scene for time `t = k + p` (event `k + 1` is fraction `p` complete), so scrubbing, stepping back and reduced motion all work by setting `t`. Each lesson has a `*-stage.js` that exports a `mount…Stage(container, content, callbacks)` returning the clock. Stages pick a wide or tall layout by container width (below 620 px is tall) and redraw on crossing.
- **Page skeleton**: brief section 4. Every lesson page has the same structure: badge "Section N of 14", h1, concept line, the "Illustrative" or "Measured" badge line, the scenario block, the stage, the after-stage sections, take-aways, the quiz, the "Go deeper" link, the source note and the pager.

### 6.3 Design system

Defined once in `assets/css/site.css`, as CSS custom properties on `:root`, redefined for dark mode. The brief section 5 has the full list and the reasons. The essentials:

- Colours: `--bg #faf7f1` (paper), `--surface #ffffff`, `--text #17181c` (ink), `--muted #5a5f6b`, `--border #ddd7ca`, `--accent #0f766e` (the harness), `--accent-2 #4f46e5` (the model), `--danger #b91c1c`; role colours for token blocks (`--role-system`, `--role-tools`, `--role-instructions`, `--role-user`, `--role-model`, `--role-result`, `--role-summary`, `--role-skill`, `--role-subagent`). Stages have their own tokens (`--stage-bg`, `--stage-line` and so on) under `.stage`.
- Type: `--font-display` Fraunces (headings, stage captions, numbers), `--font-text` Inter (body), `--font-mono` JetBrains Mono (code, kickers, step labels).
- Layout: `--max-width 1560px`, `--gutter 32px`; stages are full-bleed and fill the screen under the header.
- Motion: UI feedback under 300 ms; explanatory motion up to about 2 s; nothing moves under reduced motion until the reader turns motion on.

**Fonts (a transfer gap).** The CSS expects exactly these files:

| File | Family name in CSS | Weights | Licence file (present) |
|---|---|---|---|
| `assets/fonts/fraunces-latin.woff2` | Fraunces | variable, 100 to 900, normal style | `LICENSE-fraunces.txt` (SIL Open Font License 1.1) |
| `assets/fonts/inter-latin.woff2` | Inter | variable, 100 to 900, normal style | `LICENSE-inter.txt` (SIL OFL 1.1) |
| `assets/fonts/jetbrains-mono-latin.woff2` | JetBrains Mono | variable, 100 to 800, normal style | `LICENSE-jetbrains-mono.txt` (SIL OFL 1.1) |

All three are open-licensed and are Latin-subset variable fonts in WOFF2. If an approved internal copy of these families exists (any variable WOFF2 or TTF of the same family; a TTF needs the `format()` in the `@font-face` rules changed to `"truetype"`), put it at those paths. If not, leave the files absent: the fallback stacks (`Georgia`/`Palatino` serif, `system-ui`/`Segoe UI`/`Arial` sans, `Consolas`/`Menlo` mono) are deliberate and the layout tolerates them. Do not substitute a different family without the course owner's agreement, and do not reference a font by URL.

### 6.4 Content contract

`content/*.json` files are the interface between the course team and the code. `harness-site/tools/check.py` holds the schema for every file (the `CONTENT_SCHEMAS` table near the top, plus one `check_<lesson>` function per lesson with that lesson's own rules). The brief section 10 describes each file. Key rules:
- Every lesson file has `id`, `concept`, `module_link`, `source_note`, and its lesson-specific keys.
- `site.json` lists sections in order; `quizzes.json` holds every quiz question (three or four per lesson as `check.py` allows; four on most; four choices each, one answer, an explanation) and the Final review's question list and take-aways.
- JSON formatting is part of the contract because files are edited by hand and diffed: two-space or one-space indentation as each file already uses, UTF-8 without escaping, trailing newline. Keep each file's existing style.
- `*-results.json` files are generated by the import tools (section 6.7). Do not edit them by hand.

### 6.5 Quality gates

`python3 harness-site/tools/check.py` must pass before every merge. Its six groups are: content JSON (the schemas and per-lesson rules), stated findings (every `data-finding` slot in a page has its text in the content file), HTML references and accessibility, absolute URLs (none allowed), characters and wording (for example, no pictographic symbols in visible text), and JS imports (every import resolves). It also re-checks generated results against the checksums of their synthetic sources. Three Node scripts test the lesson models: `node harness-site/tools/test_discovery.mjs`, `test_flows.mjs`, `test_verify.mjs` (Node 18 or newer; no packages).

Browser checks are not automated in the repository. Before release, open every lesson at desktop width and at 390 px, in light and dark themes, step through every stage, check the browser console shows no errors, and check reduced motion (brief section 12 and `docs/BUILD_SPEC.md` section 8 list what to look at).

### 6.6 Running, presenting, accessibility

- Run: `python3 harness-site/tools/serve.py` (or any static web server rooted at the repository, so that `../course/` links resolve).
- Present: every stage has a Present button; see `harness-site/README.md` "Teaching with it" and its keyboard table.
- Accessibility: every stage has an `aria-label` that states the current step and what it shows; captions are `aria-live`; controls are real buttons; the reduced-motion preference is honoured.

### 6.7 Where the site's numbers come from

Brief section 11 and `harness-site/README.md` "Where the numbers come from" are authoritative. In short:

| Content | Source | How it is produced |
|---|---|---|
| `prompt-lab-results.json` | A Prompt Lab study results file (currently a mock study) | `python3 harness-site/tools/import_prompt_lab.py [--results FILE]` |
| `discovery-results.json` | A recorded discovery demonstration on the synthetic catalogue | `cd prompt-lab && python -m promptlab.discovery.demo OUT.json`, then `import_discovery.py --results OUT.json` |
| `verify-results.json` | A recorded verification demonstration on the synthetic practice reports | `cd prompt-lab && python -m promptlab.verify.demo OUT.json`, then `import_verify.py --results OUT.json` |
| `inside-extensions.json` measurements | Measured token counts of real extension definitions | `python3 harness-site/tools/measure_inside_extensions.py` |
| Everything else | Written content; illustrative values are labelled on the page | Hand-edited JSON |

`import_discovery.py` and `import_verify.py` refuse a results file that was not recorded on the committed synthetic material or that contains held-back items, and `check.py` re-verifies the recorded checksums of those sources. `import_prompt_lab.py` has no such guard, and the mock study file the current `prompt-lab-results.json` came from is not in the repository, so that page's data cannot be regenerated as it is; a new study export replaces it.

### 6.8 Course links

Lessons link into the written course with relative paths (`../course/modules/...`). The reader page `doc.html?src=...` renders course Markdown inside the site's design. So the published site must have `harness-site/` and `course/` side by side, and `prompt-lab/README.md` beside them (three lessons link to it).

### 6.9 Publishing internally (replacing GitHub Pages)

`.github/workflows/pages.yml` is the reference. Recreate its steps in the internal CI or a script:

1. Run `python3 harness-site/tools/check.py`; stop on failure.
2. Stage a folder: copy `harness-site/` and `course/` into it; copy `prompt-lab/README.md` to `prompt-lab/README.md` inside it.
3. Version asset URLs so browsers never mix old and new modules: `python3 harness-site/tools/stamp.py <staged>/harness-site <version>` (use the commit identifier or a release number). Never run `stamp.py` on the source.
4. Remove `<staged>/harness-site/tools`.
5. Delete instructor-only files: every file under `<staged>/course` whose name contains `INSTRUCTOR` (case-insensitive).
6. Add a root `index.html` that redirects to `harness-site/index.html`.
7. Serve the staged folder from any static web server on the internal network. No server-side code is needed.

---

## 7. The Prompt Lab

`docs/PROMPT_LAB_SPEC.md` is the design; `prompt-lab/README.md` is the operating guide. This section is the architecture map.

### 7.1 Parts

- **A, the prebaked study:** runs four tasks, with several prompt variants each, across models of different generations; checks each answer automatically, judges it with a blind model judge, and records tokens. Exported as a results file that the site imports.
- **B, the class kit:** students write their own prompt for a task in the web app, run it on several models, and compare with the study. Can replay a recorded study instead of calling models.
- **C, bring your own test:** a student brings their own prompt and check; the app assesses it, proposes a rubric, runs it, and summarises.
- **Harness mode:** sessions through `course/mini-harness`, with limits and per-request token accounting.
- **The two challenges** (section 8).

### 7.2 Package layout (`prompt-lab/promptlab/`)

| Module | Responsibility |
|---|---|
| `cli.py` | The `prompt-lab` command (section 7.5) |
| `config.py`, `profiles.py` | Loading `config/models.yaml` and study profiles |
| `backends/` | Model access behind one `Backend` protocol: `complete(request, model) -> Response`. Implementations: `openai_compat.py` (any OpenAI-compatible chat completions endpoint), `anthropic_backend.py` (Messages API), `mock.py`, `mock_harness.py`, `mock_discovery.py` (offline, scripted) |
| `llm.py` | The lab's own model calls (variant writer, judge, assessor): asks for JSON in the prompt and validates with pydantic, retrying once |
| `tasks.py`, `checks.py`, `custom_checks.py` | Task loading and automatic checks (each task has its own `checks.py`) |
| `runner.py`, `study.py`, `variants.py`, `judge.py` | One-shot runs, the study workflow (run, judge, sample, export), variant generation, blind judging |
| `harness_adapter.py` | Runs a task as a session in `course/mini-harness`, in an isolated working directory, with limits |
| `store.py` | SQLAlchemy models and database access (section 7.3) |
| `classkit.py`, `byot.py`, `assess.py` | Part B and part C engines |
| `app/` | The FastAPI app (`__init__.py` routes, `settings.py`, `charts.py`, Jinja2 `templates/`) |
| `discovery/`, `verify/` | The two challenges: synthetic data generators, tools given to the agent, sessions or runners, scoring, kits, `doctor` checks, demos |

### 7.3 Storage

SQLAlchemy 2 with typed `Mapped` columns. SQLite by default (`data/lab.db`), PostgreSQL by setting `PROMPTLAB_DB_URL`. Tables (see `store.py` for every column):
- `runs`: one row per model run: task, variant, model, gateway identifier, served model, status, score and label, check details, token usage (JSON), characters, requests, latency, prompt, output, judge result, harness session record.
- `custom_tests`: part C tests, with expiry (`PROMPTLAB_RETENTION_DAYS`, default 30) and their assessment, rubric, plan and summary as JSON.
- `collected`: class results submitted to the collector.

There is no migration tool. Tables are created on first use, and `store.py` adds any column missing from `runs` when it opens a database (a narrow, add-only upgrade). Any other schema change on a database that holds data needs a migration plan in the change (Alembic is the natural choice with SQLAlchemy), not hand edits.

### 7.4 Configuration and environment variables

Credentials and URLs never go in files. `config/models.yaml` names, per model, the environment variables that hold its base URL and key (`base_url_env`, `api_key_env`), the gateway identifier, family, generation, API type (`openai_compat` or `anthropic`), `max_tokens`, and whether it is confirmed on the gateway.

| Variable | Used by | Meaning |
|---|---|---|
| `PROMPTLAB_GATEWAY_URL`, `PROMPTLAB_GATEWAY_KEY` | Models with `api: openai_compat` (as configured) | The OpenAI-compatible gateway |
| `PROMPTLAB_ANTHROPIC_URL`, `PROMPTLAB_ANTHROPIC_KEY` | Models with `api: anthropic` (as configured) | The Anthropic-compatible endpoint |
| `PROMPTLAB_DB_URL` | CLI and app | Database URL (default `data/lab.db`) |
| `PROMPTLAB_MODELS` | App | Models file (default `config/models.yaml`) |
| `PROMPTLAB_CLASS_PROFILE` | App | Profile for the class kit (`class`; `class-mock` for mock models) |
| `PROMPTLAB_JUDGE`, `PROMPTLAB_BYOT_MODELS` | App, part C | Judge and selectable models |
| `PROMPTLAB_REPLAY`, `PROMPTLAB_STUDY_RESULTS` | App, part B | Replay a recorded study instead of calling models; which results to draw |
| `PROMPTLAB_RETENTION_DAYS` | App, part C | Days before part C tests are deleted (default 30) |
| `PROMPTLAB_ALLOW_COMMAND_CHECKS` | App, part C | `1` lets students attach shell-command checks that run on the server (default `0`; keep it off unless decided) |
| `PROMPTLAB_COLLECTOR`, `PROMPTLAB_COLLECTOR_URL` | App | Turn on `/collect` and the projector chart; where "submit" sends results |
| `PROMPTLAB_CONCURRENCY` | App | Requests at once per student (default 2) |
| `PROMPTLAB_VERIFY_CONFIG`, `PROMPTLAB_VERIFY_REVEAL` | App, Verification | Its setup file; reveal per-report results (debrief only) |
| `PROMPTLAB_HELDBACK_DIR` | Both challenges (CLI and app) | Folder outside the repository holding the held-back sets for a scored session (`discovery/heldback.yaml`, `verify/heldback.yaml`, `verify/heldback-key.yaml`). Unset: the committed public demonstration sets |
| `DISCOVERY_DATABASE_URL` | Discovery on PostgreSQL | The PostgreSQL estate the challenge runs against (read-only role) |
| `DISCOVERY_TEST_POSTGRES_URL` | Tests | An admin URL that enables the three PostgreSQL tests |
| `MINI_HARNESS_API_KEY` | `course/mini-harness` | Key for a real model in the harness |

`prompt-lab/promptlab/app/settings.py` is the authoritative list for the app.

### 7.5 Command line

Installed as `prompt-lab` (or run `PYTHONPATH=. python -m promptlab.cli` from `prompt-lab/`). Subcommands: `models`, `tasks`, `check TASK ANSWER`, `selftest`, `run`, `harness`, `summary`, `serve`, `byot summary|purge`, `discovery new|check|run|score|log|submit|baseline|doctor|export-catalog|synth`, `verify new|check|run|explain|submit|baseline|doctor|synth`, `variants`, `study run|judge|sample|export`. `prompt-lab <command> --help` documents each; `prompt-lab/README.md` explains when to use them.

### 7.6 The web app

FastAPI with Jinja2 templates, served by uvicorn: `prompt-lab serve --host 0.0.0.0 --port 8000`, with settings from the environment. Routes:

| Route | Purpose |
|---|---|
| `GET /` | Home |
| `GET/POST /class`, `GET /class/{sid}`, `GET /class/{sid}/results.json`, `POST /class/{sid}/submit` | Part B: the class kit |
| `POST /collect`, `GET /projector` | The collector and the projector chart (with `PROMPTLAB_COLLECTOR=1`) |
| `GET/POST /byot`, `GET /byot/{test_id}`, `POST /byot/{test_id}/assess|verdict|rubric|run`, `GET /byot/{test_id}/export.json` | Part C: bring your own test |
| `GET /discovery`, `POST /discovery/submit` | Discovery leaderboard |
| `GET /verify`, `POST /verify/submit` | Verification leaderboard |

The app has no login. It is meant for a classroom on the internal network. If it must be exposed more widely, authentication and authorisation are a design change to agree with the course owner and security team first; record it as a gap.

### 7.7 Dependencies

Runtime: `anthropic`, `httpx`, `pydantic`, `PyYAML`, `SQLAlchemy`. Extras: `app` (`fastapi`, `uvicorn`, `jinja2`, `python-multipart`), `postgres` (`psycopg[binary]`), `dev` (`pytest`). Exact versions are in `pyproject.toml`; the full pinned set for the internal mirror is `requirements.lock`. Install with `pip install -r requirements.lock` then `pip install -e .` from `prompt-lab/`. If the mirror lacks a pinned version, record it as a gap; do not silently upgrade.

---

## 8. The two challenges

Both are in-person team exercises run by an instructor, built on the Prompt Lab engine and on synthetic data. Read their specifications before touching them.

- **Dataset Discovery Challenge** (`prompt-lab/discovery/`): teams design four tools (`search_catalog`, `describe_dataset`, `sample_rows`, `run_query`) that let an agent find which of about 200 datasets answers each question, within a fixed budget. Runs on a synthetic SQLite catalogue (`prompt-lab discovery synth`) or a real PostgreSQL estate through `DISCOVERY_DATABASE_URL` with a read-only role. `prompt-lab discovery doctor` checks the setup.
- **Verification Challenge** (`prompt-lab/verify/`): teams write checks that tell right agent-produced analyses from confidently wrong ones, on sixteen synthetic reports. `prompt-lab verify doctor` checks the setup.
- Both have `teams/_starter/` templates, baseline and reference designs, practice and held-back sets, and a leaderboard in the web app. Held-back sets and answer keys are instructor-only (section 2). The committed ones are public demonstration sets; for a scored session, keep new ones outside the repository and set `PROMPTLAB_HELDBACK_DIR` (each challenge's `INSTRUCTOR_GUIDE.md`, section "Keep held-back sets outside the repository"); `doctor` reports which set is in use. `teams/*` other than `_starter` is ignored by git on purpose: team work is not committed.

---

## 9. The course and the mini-harness

- `course/` is Markdown. It is the source of truth for what the site teaches; the site must not contradict it. Edit course content there, then update the site if a lesson depends on it.
- `course/mini-harness/` is a standard-library-only Python agent harness (`harness.py`) with a mock backend that replays scripted sessions (`scenarios/*.json`), permission policies (`policies/*.json`), example hooks and an exercise with a solution. It runs with no installs. The Prompt Lab's harness mode imports it.
- `course/practice-app/setup.sh` copies `template/` to a working folder for each lab and restores the leading dots of `dot-env` and `dot-gitignore`. Those two names are deliberate in the repository; do not rename them.
- Module tools (`modules/06-air-gapped-operation/egress_logger.py`, `modules/07-token-observability/usage_report.py`) are standard library only.

---

## 10. Rebuild procedure

Work through these phases in order. Each ends with a check; do not move on until it passes. Record each result.

**Phase 1: restore and baseline**
1. Revert the transfer copy (root `README.md`). Confirm the "Every checksum matched" line and read the list of files left out.
2. Create a Python 3.11+ virtual environment; install `prompt-lab/requirements.lock` from the internal mirror; `pip install -e prompt-lab`.
3. Run the baseline checks:
   - `python3 harness-site/tools/check.py` → "all checks passed"
   - `node harness-site/tools/test_discovery.mjs`, `test_flows.mjs`, `test_verify.mjs` → each reports passed
   - `cd prompt-lab && PYTHONPATH=. python -m promptlab.cli selftest` → "selftest: passed"
   - `cd prompt-lab && PYTHONPATH=. python -m pytest -q` → 255 passed, 3 skipped (unless a PostgreSQL test URL is set)
   - `python -m pytest -q tools` → all passed
4. Start `REBUILD_GAPS.md` with every file left out by the transfer and every check that did not pass.

**Phase 2: site, running locally**
1. `python3 harness-site/tools/serve.py`; open the landing page and all 14 lessons. No console errors; every stage steps forward and back; Present mode works.
2. Fonts: install them as in section 6.3 if an approved source exists; otherwise confirm the fallbacks read well and record the gap.
3. Check light and dark themes, reduced motion, 390 px width and projector width.

**Phase 3: site, published internally**
1. Build the staged copy exactly as section 6.9 describes; confirm no `INSTRUCTOR` files and no `tools/` folder in it.
2. Serve it from the internal web server; repeat the Phase 2 smoke check against the published address.
3. Put the steps in the internal CI so they run on every change to the main branch, after `check.py`.

**Phase 4: Prompt Lab against the gateway**
1. Set the gateway variables (section 7.4) in the environment, never in files.
2. `prompt-lab models` and confirm each model's `gateway_id`; update `confirmed` in `config/models.yaml` only for those you confirmed.
3. A small real run: one task, one variant, one model (`prompt-lab run --task summarize --variant <one> --model <id>`), then `prompt-lab summary`.
4. `prompt-lab serve` with `PROMPTLAB_CLASS_PROFILE=class-mock` first (no model calls), then with real models.

**Phase 5: challenges**
1. `prompt-lab discovery synth` and `prompt-lab discovery doctor`; `prompt-lab verify synth` and `prompt-lab verify doctor`.
2. If a PostgreSQL estate is to be used, set `DISCOVERY_DATABASE_URL` with a read-only role and rerun `doctor`; run the PostgreSQL tests with `DISCOVERY_TEST_POSTGRES_URL` set.

**Phase 6: regenerating site data (only when asked)**
Only if the course owner wants the site to show a new study or demonstration: run the generator, then the import tool, then `check.py` (section 6.7). Real (non-synthetic) results must never be imported into the site.

---

## 11. Making changes after the rebuild

- **A new lesson or a lesson change:** follow `docs/AGENT_PLAYBOOK.md` (its file checklist in section 9 and quality gates in section 10). A new lesson touches: its `sections/*.html`, `assets/js/<id>.js` (and `<id>-stage.js`), its CSS block in `site.css`, `content/<id>.json`, its schema and `check_<id>` in `check.py`, `site.json`, four questions in `quizzes.json`, the navigation in every page plus `index.html` and `doc.html`, the "Section N of M" badge on every page, `harness-site/README.md`, `docs/SITE_REBUILD_BRIEF.md` and a `BUILD_SPEC.md` changelog entry.
- **Wording only:** edit the JSON, run `check.py`.
- **A Prompt Lab change:** add or update tests in `prompt-lab/tests/`, run `selftest` and pytest; update `prompt-lab/README.md` and the relevant spec section.
- **Style:** short sentences, plain words, no exclamation marks, no emoji or pictographic symbols in visible text (`check.py` enforces some of this). Write for developers new to AI-assisted tools.

---

## 12. Known gaps and open questions

Record each gap in `REBUILD_GAPS.md` at the repository root, one entry per gap:

```
## <short title>
- Part: site | prompt-lab | challenges | course | infrastructure
- What is missing:
- Effect if left as is:
- Fallback in use (if any):
- Needs a decision from: course owner | security | platform team | nobody (agent can fill it)
- Status: open | resolved (how)
```

Known at the time of writing:

| Gap | Part | Fallback | Decision from |
|---|---|---|---|
| Three font files missing after transfer | Site | System font fallbacks | Platform team (approved source) |
| No GitHub Actions or Pages internally | Infrastructure | Run the checks and the staging steps by hand (sections 6.9, 10) | Platform team |
| Model gateway identifiers not confirmed (`confirmed: false` in `models.yaml`) | Prompt Lab | Mock profiles (`mock-study`, `class-mock`) | Course owner, with the gateway team |
| The site shows a mock study, not a real one | Site, Prompt Lab | Labelled synthetic on the page | Course owner (whether and when to run the real study) |
| No login on the Prompt Lab app | Prompt Lab | Run only on a classroom network | Course owner and security team |
| Database migrations not set up | Prompt Lab | Tables created on first use; missing `runs` columns added automatically | Agent can add, with review |
| Browser support beyond Chromium untested (Safari, Firefox; Present mode's full screen differs in Safari) | Site | None | Agent can test, if browsers are available |
| Class timings not validated with a real class | Course | Rough guidance in `harness-site/README.md` | Course owner |
| Open questions listed at the end of each specification | All | As each spec says | Course owner |
| The committed held-back questions and keys are public (the repository was public, and the synthetic generators contain them) | Challenges | Treat them as demonstration sets for practice. For a scored session, write new held-back sets in a folder outside the repository and set `PROMPTLAB_HELDBACK_DIR` (section 8) | Course owner (writing the new sets) |
| `course/README.md` has inline "Instructor notes" blocks, and it is published with the site (only files named `*INSTRUCTOR*` are removed) | Course, site | None | Course owner |
| Study results export some hidden task material (expected values, hidden test names, fact ids) in `checks.details` | Prompt Lab | Review a results file before importing it into the site | Course owner; agent can filter, with review |
| The Prompt Lab app has no authentication, CSRF protection, rate or size limits; leaderboard entries can be replaced by anyone who can reach it | Prompt Lab | Classroom network only | Security team |
| `harness-site/tools/test_flow_animation.cjs` targets elements that no longer exist and fails | Site | Not part of the gate | Agent can fix or remove |
| `prompt-lab/data/*.db` are built only when missing; a stale database is not detected | Challenges | Delete and rebuild with `synth` after generator changes | Agent can add a check |

Each component reference in `docs/rebuild/` ends with its own list of gaps and inconsistencies found in the code; read the one for the component you are working on.

---

## 13. Definition of done for the rebuild

- Every check in Phase 1 passes, on the enterprise machines, and the results are recorded.
- The site is published internally by an automated job that runs `check.py` first, and the published copy has no instructor files, no `tools/` folder and stamped asset URLs.
- All 14 lessons work in the supported browsers at desktop and phone widths, in both themes and with reduced motion, with no console errors.
- The Prompt Lab runs a real one-task check against the gateway, its app serves the class kit, and both challenges pass `doctor`.
- No credential, held-back item or real data is in the repository or on the site.
- `REBUILD_GAPS.md` lists every remaining gap with its owner.
