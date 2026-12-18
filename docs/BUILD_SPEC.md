# Build Spec: Interactive Harness Training Site

**Version 2.** Changes from v1: the site is now an *explorable explanation*. A shared visual world runs through every section, tokens are drawn as physical blocks, and each section opens with a scroll-driven narrative before its sandbox. v1 defects are fixed (SVG namespace check, compaction edge cases, emoji detection, decision-flow mapping). See the changelog in section 12.

This document is the complete brief for building an interactive, browser-based companion to the "What Is a Harness?" training course. Read all of it before starting. Work in the phases in section 9, and stop for review at the end of each phase.

---

## 1. Goal

Build a static website where students learn harness concepts by watching and manipulating visuals instead of reading. The bar is a visually compelling *explorable explanation*, in the tradition of Bartosz Ciechanowski, Red Blob Games, and Distill: the visual carries the explanation, and the student can poke at it. This is not a game. There are no points, levels, or timers. The written course (Markdown READMEs) stays the source of truth for content; the site makes the mechanisms visible.

**Audience:** developers new to AI-assisted coding tools. Do not refer to them as "beginners" anywhere in the site.

---

## 2. Hard constraints

These are non-negotiable. The site will be deployed on an air-gapped network.

| Constraint | What it means in practice |
|---|---|
| **No network access at runtime** | No CDNs, no remotely hosted fonts, no analytics, no external images, no `fetch` to any remote host. Every asset ships in the repo |
| **No build step required to run** | The site must work by opening `index.html` through any static file server. Plain HTML, CSS, and JavaScript (ES modules are fine) |
| **No runtime dependencies** | No npm packages in the shipped site. No frameworks (React, Vue, D3, etc.). Hand-written SVG and DOM code only |
| **Works from a subpath** | All links and asset paths are relative, so it can be hosted at `https://internal-host/training/harness/` |
| **Content is editable without code changes** | All explanatory text, narrative steps, quiz questions, and simulation defaults live in JSON files under `content/`. Page chrome (navigation labels, button text) may live in HTML |
| **Accessible** | Keyboard operable, visible focus, color never the only signal, text alternatives for every diagram, respects `prefers-reduced-motion` |

Development tooling (linters, a test runner) is allowed only if it's optional, and the site must not depend on it to run. Prefer Python standard library scripts for any tooling.

---

## 3. Scope

### In scope: ten interactive sections

1. Harness anatomy
2. Agent loop stepper
3. Context window
4. Token growth explorer
5. Extension chooser
6. Inside an extension (section 6.7)
6a. Subagents (section 6.12; seventh page in the navigation)
6b. Guardrails (section 6.13; eighth page in the navigation)
6c. Where your data is kept (section 6.11; ninth page in the navigation)
7. Flow simulations: permissions, verification, network/data
8. Knowledge checks (one per section, plus a final review)
9. Finding the right data (section 6.9)
10. Checking the answer (section 6.10)

The "Prompts across model generations" page is specified in [`PROMPT_LAB_SPEC.md`](PROMPT_LAB_SPEC.md) section 14, not here.

### Out of scope

- Command-by-command references, attack walkthroughs, or prompt-injection payload examples. The written modules cover security topics; the site links to them instead of reproducing them.
- Any connection to a real model or real harness. All simulations use fixed, illustrative numbers.
- User accounts, progress tracking on a server, or anything that stores data off the student's machine. `localStorage` may remember which sections a student completed; wrap every access in `try/catch` and keep the site fully functional without it.

---

## 4. Repository layout

```text
harness-site/
├── index.html                 # landing page: course map + section cards
├── sections/
│   ├── _style.html            # design-language reference page (section 5.1)
│   ├── anatomy.html
│   ├── loop.html
│   ├── context.html
│   ├── tokens.html
│   ├── extensions.html
│   ├── inside-extensions.html
│   ├── flows.html
│   └── review.html
├── assets/
│   ├── css/site.css           # design tokens + layout
│   └── js/
│       ├── common.js          # nav, theme, progress, content loading
│       ├── scene.js           # shared visual world + token-block primitives
│       ├── loop-stage.js      # the agent loop's full-screen pinned walkthrough
│       ├── context-stage.js   # the context window's replay, drawn as a stage
│       ├── tokens-stage.js    # token growth's two sessions, drawn as a stage
│       ├── extensions-stage.js # the chooser's one-session walkthrough, drawn as a stage
│       ├── subagents-stage.js # subagents: a main window, two subagent windows, briefs out and summaries back
│       ├── storage-stage.js   # where your data is kept: sensitive content followed through its stores
│       ├── discovery-stage.js # finding the right data: three tool designs as three budgets
│       ├── verify-stage.js    # checking the answer: one report, three verifiers
│       ├── cache-stage.js     # token growth: what each request reuses from the cache, and the one miss
│       ├── anatomy-stage.js   # harness anatomy: one request followed through the six parts
│       ├── storage.js
│       ├── stage-clock.js     # the clock every stage runs on
│       ├── stage-player.js    # play, pause, step and scrub controls for a stage
│       ├── present.js         # Present mode: a stage full screen, stepped by a clicker
│       ├── markdown.js        # small Markdown renderer for the reader page
│       ├── doc.js             # reader page: shows a written course file as a page
│       ├── anatomy.js
│       ├── loop.js
│       ├── context.js
│       ├── tokens.js
│       ├── extensions.js
│       ├── inside-extensions.js
│       ├── flows.js
│       ├── flow-model.js
│       ├── flow-stage.js      # flow simulations: one trace as a self-playing diagram
│       ├── prompt-lab-stage.js # prompts across models: one task, prompt by prompt
│       └── quiz.js            # shared quiz component
├── content/
│   ├── site.json              # landing copy, section order, card summaries
│   ├── anatomy.json
│   ├── loop.json
│   ├── context.json
│   ├── tokens.json
│   ├── extensions.json
│   ├── inside-extensions.json
│   ├── flows.json
│   └── quizzes.json
├── tools/
│   ├── serve.py               # python3 tools/serve.py -> http://127.0.0.1:8000
│   └── check.py               # offline validation (section 8)
└── README.md                  # how to run, edit content, and deploy
```

Note: browsers block `fetch` of local JSON from `file://` URLs. The README must tell instructors to use `tools/serve.py` (a thin wrapper around `http.server`) or any internal web server.

---

## 5. Design system

- **Tokens on `:root`:** background, surface, text, muted text, border, accent, accent-2, success, warning. Provide a dark theme under `@media (prefers-color-scheme: dark)` and a manual toggle (`data-theme` on `<html>`).
- **Fonts:** three open-licence variable fonts shipped in `assets/fonts` with their licences: Fraunces for titles and standfirsts, Inter for text, JetBrains Mono for numbers and code. System stacks remain as fallbacks. Nothing is fetched at runtime.
- **Layout:** desktop only. Students use the course on desktop browsers, so optimize for 1280px and wider: two-column layouts (visual left, explanation right) that use the available width. Phones and tablets are out of scope; narrower windows need not be optimized.
- **Visual language:** consistent across sections. The model is always drawn the same way, the harness the same way, and tool results the same color everywhere they appear.
- **No emoji or decorative icon characters.** Use simple SVG shapes if a symbol is needed, with text labels beside them.
- **Motion:** two kinds, with different rules.
  - *UI feedback* (hover, focus, selection, button press): under 300ms.
  - *Explanatory animation* (tokens flowing, stacking, compacting): up to about 2s, always pausable and replayable, and driven by step state so it can be scrubbed with Next and Back.
  - With `prefers-reduced-motion: reduce`, explanatory animations jump straight to their end state (or crossfade). Never show a blank or a half-finished state.
- **Motion has meaning.** Things move only to show cause and effect: data flowing, accumulating, being compressed. No decorative motion.

### 5.1 One shared visual world

Every section draws the same scene and zooms into a different part of it. Students build one mental model, not six.

| Element | How it is always drawn |
|---|---|
| Model | A sealed rounded box in the center. It has no connections of its own |
| Harness | A ring around the model; components sit on the ring |
| You | A node outside the ring, on the left |
| Your files, shell, APIs | A node outside the ring, on the right |
| Token | A small square block. All sizes in the course are shown as blocks, at a fixed tokens-per-block scale stated on screen |
| Request | A row of blocks travelling into the model |
| Context window | A container with a visible limit line |
| Compaction summary | A single hatched tile that replaces the blocks it summarizes |

Each content role has one color **and** one secondary cue (pattern or label), used identically everywhere: system prompt, tool definitions, instructions file, user message, model message, tool result, summary.

`sections/_style.html` is the living reference for this world. It shows every primitive in light and dark themes, plus a short narrative demo. It is built in Phase 1 and approved before any section work starts.

---

## 6. Section specifications

Each section page has the same structure:

1. A one-sentence statement of the concept.
2. **Guided narrative.** Short text steps scroll past while the visual stays pinned (sticky). Each step sets a scene state. A Next and Back stepper mirrors the scroll steps and stays in sync with them. On narrow screens the visual pins to the top and the text scrolls beneath it. Steps live in the section's JSON as `steps[]`, each with `text` and a `state` object the section script understands.
3. **Predict, then reveal** (optional, at most one or two per section). Before a key animation, ask an unscored question ("How big will request 15 be?"), then show the answer.
4. **Sandbox.** The full interactive visual, described below, with a side panel that explains what the student is seeing and updates as they interact.
5. A "Go deeper" link to the matching written module (relative link, path configurable in `content/*.json`).
6. A short knowledge check (section 6.6).

Every section also names one **signature moment**: the single visual the student should remember. Design it deliberately.

### 6.1 Harness anatomy

**Concept:** the model predicts text; the harness turns text into work.

**Signature moment:** one request travels through every part of the harness and back to you. Then the harness fades and the model is left alone, writing a request that nobody carries out.

**Visual:** a central model node surrounded by the six harness components: Instructions, Tools, Context, Permissions, Memory, Interface. A "You" node sits outside the harness boundary; "Your files, shell, APIs" sits outside on the other side.

**Interactions:**
- The page opens with a short scenario ("summarize yesterday's emails") and a self-playing stage (section 5) of twelve events: the request moves from you through Interface, Memory, Instructions, Context, the model, Tools, Permissions and your mailbox, back through Context and the model to you. A card under the picture names what the request is carrying at each event. The last event shows the model alone. Pause, Back, Next, the arrow keys and a scrub bar control it.
- Below the stage, "Explore the parts": clicking a component highlights it and fills the side panel with: what it does, why it matters, and which module covers it.
- A toggle "Show model only" fades out every component, leaving the model alone with no path to files or tools, to make the point that the model cannot act by itself.

**Content (`anatomy.json`):** one entry per component with `id`, `label`, `what`, `why`, `module_link`; and `walk`, holding the scenario and the events. Each event has `path` (the places the request passes, starting where the previous event ended), `title`, `carry` and `caption`; the last event has `alone: true` in place of a path. `tools/check.py` checks that the paths join up, use only moves the picture has, reach all six parts and end back with you.

**Acceptance:** all six components reachable by keyboard (Tab, Enter); the panel's content is announced via an `aria-live="polite"` region.

### 6.2 Agent loop stepper

**Concept:** the model is stateless; the harness re-sends the whole conversation on every request.

**Signature moment:** on every request the whole conversation visibly streams back into the model. By the fifth request the stream is long, and the re-sending is obvious.

**Scenario:** a short block above the stage introduces the session being replayed (`scenario` in `loop.json`).

**Visual:** one stage (section 5, v2.5). The harness holds the conversation as a ledger that only grows, one block per item, sized by tokens and coloured by role. You, the model, and the files and shell sit around it. A counter shows the size of the request just sent, and one bar per request builds up beside it.

**Interactions:**
- Left alone, the stage plays a six-step tour of the scripted session (`loop.json` "steps"), with a caption per step.
- **Back**, **Next**, the arrow keys and a scrub bar move through every event of the session (`loop.json` "session"), each with its own explanation. Use the practice-app investigation as the script: read the test file, run the tests, search for the function, read the source file, report the finding.
- A **"What does the model see?"** button opens a panel listing every item in the current request, in order, with the conversation size and the total input sent so far.

**Acceptance:** the request size shown at each step matches the sum of the items in the "What does the model see?" list. Stepping back restores the previous state exactly.

### 6.3 Context window

**Concept:** fixed overhead is paid on every request, tool results accumulate, and compaction loses detail.

**Signature moment:** tool results pour into the window. At 80% the oldest blocks are squeezed into a hatched summary tile, and a few fine-detail blocks visibly crumble away. Compaction loses detail, and the student sees it happen.

**Replay (v2.5):** the measured Lab B session is a stage (section 5) that plays by itself. The window is a container as tall as the limit; fixed overhead sits at the bottom, each tool result stacks on top, and the 80% line is drawn across it. When the level crosses the line, older results collapse to hatched stubs and their contents drift away. A counter shows the request size and its share of the window; one bar per request shows the sawtooth, with what each compaction cut off kept as an outline. One caption per request; Pause, Back, Next, arrow keys and a scrub bar.

**Simulator: removed in v2.5.** The page no longer has the slider-driven simulator; the measured replay and the Lab A comparison carry the section.

**Acceptance:** the replay shows the recorded size at each of the 15 requests and four compactions; Lab A shows three runs.

### 6.4 Token growth explorer

**Concept:** total input over a session grows much faster than the final context size, because every request carries everything before it.

**Signature moment:** focused and broad sessions run side by side. Each request's blocks drop into a "total paid" pile underneath. The broad pile towers over the focused one, while the two final context sizes look almost the same.

**Two sessions (v2.6):** a stage (section 5) that plays by itself. The focused session (5 requests) and the broad one (15) run side by side on shared scales, one request at a time. Each request's bar rises, then a copy of it travels to that session's pile and becomes its top block, while the pile's total counts up. The focused session stops after request 5; the broad one carries on, with a mark over each request that followed a compaction. One caption per request (`compare.captions` in `tokens.json`, with figures filled in from the sessions); Pause, Back, Next, arrow keys and a scrub bar. The measured sessions: focused ends at 1,273 tokens of context with 4,512 total input; broad ends at 2,086 with 20,882.

**Caching chart:** a bar chart, one bar per request, hand-drawn SVG with labeled axes.
- **Caching** stage (`cache-stage.js`, twelve events, one per request): the previous request slides across and becomes the pale base of the next (read from cache); only the new part on top is solid (processed at the full rate). On the one request after an idle gap, the copy fades on the way and the whole bar is drawn in the danger colour. Two piles keep the running total of full-rate work with caching and without it. Captions come from the templates in `caching.stage`, with figures filled in from the data.

**Readouts:** final context size, total input, and the ratio between them.

**Acceptance:** the pile totals at each step equal the sum of that session's requests so far; the stage and the caching chart each have a text summary for screen readers that describes the current state.

### 6.5 Extension chooser

**Concept:** instructions files, skills, subagents, hooks, MCP servers, and plugins differ in when they load, what they cost, who triggers them, and whether they're guaranteed to run.

**Signature moment (v2.7):** a stage (section 5) that plays one session by itself, above the decision flow. On the left are the two things that can trigger a mechanism: the model, which chooses, and the harness, which runs it regardless. In the middle are five rows: skill, MCP server, subagent and hook inside a dashed plugin outline, and the instructions file below. On the right is a ledger of what reached the context, split into "on every request" and "only when used". For each of ten events, dots travel from whichever side triggered it to the row, the row counts how often it ran, and any block it adds travels to the ledger. The hook runs twice and adds nothing; the subagent fills its own context (740 tokens) and only its 72-token summary crosses over. Every size is a measured figure from the Module 5 labs and the validator rejects a block that does not match them. Content is `timeline` in `extensions.json`.

**Part A, decision flow:** a clickable version of the Module 5 decision chart. The student answers one question at a time (buttons for Yes or No); the path they took stays visible. The final node names the mechanism and shows its trade-offs.

Questions, in order:
1. Must it happen every time, regardless of what the model decides? (Yes: Hook or permission rule)
2. Is it access to an external system or data? (Yes: go to 3; No: go to 4)
3. Does a good command-line tool already exist for it? (Yes: use the CLI, documented in the instructions file or a skill. The result node links to both columns in Part B. No: MCP server)
4. Is it a fact or constraint relevant to nearly every task? (Yes: instructions file)
5. Does it produce lots of output, or need an unbiased view? (Yes: subagent; No: skill)
6. After any result, including Hook or permission rule: Sharing it with a team? (Yes: package as a plugin)

**Part B, comparison grid:** a table of the six mechanisms against five attributes: when it loads, context cost, who triggers it, deterministic, runs code. Clicking a mechanism highlights its column; clicking an attribute highlights its row.

**Part C, scenario practice:** the seven design-exercise scenarios from Module 5 as cards. The student picks a mechanism for each; feedback explains the recommended answer.

**Acceptance:** the decision flow can be restarted at any point; every path ends at a result; scenario feedback is shown in text, not only by color.

### 6.6 Knowledge checks

A shared quiz component (`quiz.js`) driven by `quizzes.json`.

- Multiple choice, one question at a time, with an explanation shown after each answer.
- Each section page ends with 3 to 4 questions; `review.html` has a mixed set drawn from all sections.
- Correct and incorrect states use text ("Correct" / "Not quite") plus color.
- Draw questions from the "Check your understanding" sections of the written modules. Keep them conceptual.


### 6.7 Inside an extension

Placed after the extension chooser (section 6.5) in page order: section 6 of 8, before flow simulations and the final review. The chooser answers *which mechanism*; this section answers *what happens inside the harness when it runs*. It covers MCP servers, skills, subagents, and plugins. Hooks appear only as a plugin component.

**Concept:** each mechanism changes a different part of the request. An MCP server adds tool definitions and a separate process; a skill adds a short description now and its body later; a subagent runs a second conversation in its own context; a plugin brings all of them at once.

**Signature moment:** one session, opened up four ways. In every lens the main request bar is the same; what changes is which blocks the mechanism adds, when they arrive, and whether they stay on every later request. The student should leave able to point at a request and say which blocks each mechanism put there.

**The session.** One task, used by all four lenses: *"The tests are failing. Find out why, fix it, add a regression test, and check whether any user has an empty password."* In order: the skill triages the failure; the MCP server answers the password question; the model edits the code and adds a test (the hook checks both edits before they happen); the subagent reviews the new test. The harness has the `practice-toolkit` plugin from Module 5 installed: the `practice-test-triage` skill, the `test-reviewer` subagent, the `no_test_weakening` hook, and the `practice-db` MCP server.

**Visual:** a widescreen scene laid out left to right: You, Harness, Model. The main context is drawn as a stacked request bar using the shared token blocks and content roles (section 5.1), with two new roles: `skill` and `subagent`, each with its own color and a non-color marker. Right of the harness, an "outside the model" lane holds the `practice-db` server process, the `skills/` folder, and the subagent's own context window. A meter under the scene shows two numbers for the selected request: **on every request** and **on use**.

**Lenses (v2.8):** the four lenses are one timeline of 28 steps on the stage clock and player of section 5. Time `k + p` is `p` of the way through step `k`: the scene is redrawn at rest when the step changes, and the step's motion (`buildEffect` in `inside-extensions.js`) is a pure function of `p`, so the scrub bar glides through every motion in both directions. The four tabs (ARIA tabs pattern, Left/Right between tabs) are chapters: choosing one cuts to that lens's first step and plays it. Play/Pause, Back, Next; Space plays or pauses; Left and Right step. It plays by itself when the picture is at least 55% on screen. Each step has short text, a scene state, and an optional wire payload shown in a panel beside the scene. Steps are listed below; wording lives in content.

*MCP lens*
1. Session start: the harness launches the server as a subprocess. A pipe appears between the harness and the process, labelled stdin and stdout.
2. `initialize` and its reply travel the pipe as packets; the wire panel shows the real messages. The reply's `instructions` string is shown with a note that some harnesses add it to context.
3. `tools/list`: three tool definitions return and drop into the request bar as a tools block (measured size). The block stays in every later request; the meter's "on every request" number rises.
4. The model asks for `run_select`. The harness checks permission for `mcp__practice-db__run_select`, then sends `tools/call` down the pipe.
5. The result text returns and enters the conversation as a tool result, the same way a file read does.
6. A `DELETE` is attempted; the server refuses with `isError: true`. The refusal text still enters the model's context. Text explains the two layers: the harness decides whether the call may happen; the server decides what the call can do.
7. What runs as you: the server is a separate process with its own access, usually outside the command sandbox.

*Skill lens*
1. Session start: only the skill's name and description enter the request bar, as a thin skill block (measured size). The body stays on disk.
2. The user's task matches the description; the model picks the skill.
3. The body unfolds into the request bar (measured size). Text: the description is paid on every request; the body only from now on.
4. The procedure tells the model to run `failures.py`. The script runs outside the model, through the agent's normal shell tool and permissions.
5. Side by side: the full test output (measured characters and tokens) and the two lines the script prints. Only the two lines enter the context; the full output is shown shrinking into them.
6. What runs as you: the script runs with the agent's permissions, inside the sandbox if one is on.

*Subagent lens*
1. After the regression test is added, the main conversation delegates a review of the test change to `test-reviewer` (its description says to use it after any edit under `tests/`).
2. A second context window splits off the main one. It starts with its own system prompt (the agent file's body), the delegated task, and only Read, Grep, and Glob; Edit and Bash are drawn locked.
3. The subagent makes its own requests; its own meter grows while the main meter does not move.
4. The subagent finishes; its window collapses into one summary block that drops into the main conversation. The meter shows how much the main context grew (the summary) against how much the subagent read.
5. Text: the subagent never saw the main conversation, which is the point of using one for review; and its read-only tool list is least privilege.

*Plugin lens*
1. A `practice-toolkit` package (its `plugin.json` shown in the wire panel) opens into four components.
2. Each component flies to where it lives: the skill description and the subagent description into the request bar; the hook onto the harness's `PreToolUse` event, with no context cost; the MCP server into the outside lane as a running process, whose tool definitions join the request when it starts.
3. The meter shows the plugin's always-on cost using the site's estimator, next to the figure Claude Code reported for the same plugin in Module 5, labelled as such.
4. The hook fires before each `Edit` and `Write`, including the regression test; it lets this one through because it adds an assertion rather than removing one. The harness, not the model, runs it, and it adds nothing to context.
5. An "Enable plugin" toggle removes every block and process the plugin added. Text: an enabled plugin costs its descriptions on every request in every session, used or not.
6. What runs as you: the hook and the local MCP server run as you, usually outside the sandbox; the plugin can change when it updates.

**Sandbox, the cost ledger:** below the lenses. Toggles for the MCP server, the skill, the subagent, and the plugin (enabling the plugin enables all its parts). A chart shows each request of the session as a stacked bar split into always-on blocks and on-use blocks, with running totals for the session's total input. Selecting a bar shows that request's parts in the panel. With the subagent off, the test review happens in the main conversation and everything it reads lands in the main context; with it on, only its summary does. The ledger shows both.

**Content (`inside-extensions.json`):** `concept`, `module_link` (Module 5), `source_note`, `task`, `lenses` (each with `id`, `label`, `intro`, `steps` of `{text, state, wire?}`), `components` (each with measured `always_tokens`, `on_use_tokens`, and its source file), `wire` (the recorded MCP exchange, verbatim), `triage` (full-output and condensed sizes), `ledger` (the session's requests and the parts each mechanism contributes), and `claude_code_reported` (the Module 5 figures, cited).

**Data:** sizes and payloads come from running the course's own examples: `mcp_probe.py` for the MCP exchange and the tool-definition size, the skill and agent files' own text, `failures.py` against a fresh practice-app copy, and the plugin's manifest files. Token counts use the course harness's estimator (about 4 characters per token, `estimate_tokens` in `mini-harness/backends.py`), the same as every other section. The course harness cannot run MCP servers, skills, or subagents, so the **order** of the session is scripted; the page says so in its source note ("real messages and sizes, scripted sequence"). Claude Code's own figures for the plugin (about 80 and 190 tokens for the skill, 119 always-on) differ from the estimator's; they appear once, labelled as Claude Code's count.

**Motion:** this section uses more motion than the others, because the mechanisms are about movement between places: packets on the pipe, the skill body unfolding, the subagent window splitting and collapsing, the plugin's components flying to their places. Use SVG and the Web Animations API, no libraries. Every effect explains a step and follows the explanatory-motion rules in section 5 (up to about 2s, pausable, driven by step state); with reduced motion, each step jumps to its end state. Wire payloads may type out line by line; with reduced motion they appear at once.

**Knowledge check:** four questions, conceptual, drawn from Module 5's labs: what `tools/list` adds to every request; which part of a skill is always in context; what returns to the main conversation from a subagent; what an enabled but unused plugin costs. One joins the final review's mixed set.

**Out of scope here:** prompt-injection payloads (section 3). The MCP lens notes that tool descriptions are text written by the server's author and go into the model's context, and links to Module 5's security review instead of showing an attack.

**Acceptance:**
- The tour starts by itself in view, runs through all four lenses, and never restarts by itself after a reader action.
- All four lenses play end to end with the mouse and with the keyboard alone; Back restores a previous step exactly.
- In every step, the request bar's blocks sum to the meter's numbers; `check.py` validates the sums, that every step's state references known blocks, and that the ledger's totals match its parts.
- Every wire payload shown is copied from a recorded run of the course examples, not retyped.
- With reduced motion, no step shows a blank or half-drawn scene.
- Every scene has an accessible name that describes its current state; lens and step changes are announced in an `aria-live="polite"` region.
- New roles (`skill`, `subagent`) are distinguishable without color.
- Locked subagent tools and the plugin toggle state are shown in text as well as visually.

---

### 6.8 Flow simulations

One section with three lenses closes the visual coverage gaps in Modules 2, 4,
and 6. The shared model box and harness component styling remain consistent.
All scenarios are scripted teaching models, with no command execution or remote
connections. Content, control labels, defaults, and explanations live in
`content/flows.json`; `flow-model.js` derives traces, `flow-stage.js` draws one, and `flows.js` is the controller.

- **Permissions:** the signature moment is an approved shell request that still
  fails at the network sandbox. Follow hooks, deny, ask, allow, human decision,
  execution, result, and return to the model. Toggle rules and choose a test edit,
  test run, or conceptual shell network call. Match the reference harness's
  precedence; a blocked request never visits execution. Do not teach bypass payloads.
- **Verification:** the signature moment is the same green test summary for a
  real fix and a weakened assertion. Compare the source/test diff, then keep the
  test and remove the implementation fix. Acceptance needs both checks; observed
  weakening causes rejection; missing evidence remains incomplete.
- **Network/data:** the signature moment is a denied public connection alongside
  retained local and internal file-body copies. Toggle model routing, egress,
  nonessential traffic, and body logging at gateway, endpoint, transcript, and
  internal telemetry. Show copies only after their branch is reached, distinguish
  transport from retention, and never imply that body logging is the only data risk.

**Page (v2.16: each lens is a self-playing stage, `flow-stage.js`).** Each lens
opens with a scenario block (what is happening, the question to predict, and
three facts read from the current settings), then one stage with the step label,
caption and evidence line above the diagram and Play/Back/Next and a scrub bar
beneath it. The stage plays the trace for the current settings by itself when it
comes into view: a dot carries the request or the file's contents from node to
node, the line it travelled stays inked, a node that stops it turns red and says
so in words. Gates and destinations in the diagram are buttons bound to the
settings; Enter and Space work, and focus stays on the gate after the redraw.

Under the stage, "Change the setup" holds two experiment situations, every
setting, and the outcome compared before and after. A change builds a new stage
on the new trace and opens it on the first event that differs. If a setting is
irrelevant to the current route, the page says the outcome stayed the same.
"Watch it play" scrolls back to the stage and plays from the start. Tabs follow
the ARIA keyboard pattern. Reduced motion shows steps without movement. All
explanatory copy, situations, settings and control-state labels live in JSON.
Include four knowledge questions spanning the three lenses and one in final review.
Validate branch precedence, evidence decisions, unreachable endpoint logging, and
retained-copy state with automated tests, plus both themes and desktop widths.

---

### 6.9 Finding the right data

Placed after "Prompts across model generations" and before the final review: section 9 of 10. It shows the mechanism behind the Dataset Discovery Challenge ([`DATASET_DISCOVERY_SPEC.md`](DATASET_DISCOVERY_SPEC.md)): an agent that is not told which of about 200 datasets answers a question, and has only the tools a team designed for it.

**Concept:** an agent cannot read 200 datasets. What its tools return decides whether it finds the right one, and what the search costs.

**Signature moment:** one question, three tool designs, side by side as three session budgets: the total input each session has sent so far, against the same limit. The first design's search returns every dataset. That one result is cut at the size limit, is re-sent on every later request, and the session spends its whole budget without an answer. The second returns at most five matches; the search finds two datasets with inviting names, neither of them the right one, and the agent finishes in a few requests, for few tokens, with the wrong number, because the dataset it chose repeats some rows. The third is the same search over a catalogue with notes written by someone who knows the data; the right dataset now matches, each result carries its note, and the agent queries the right dataset and is right. The second session looks most like success. The student should leave able to say why a session that finished cheaply and confidently can still be wrong, and what would have prevented it.

**Source.** Recorded sessions from the challenge's own engine (`prompt-lab/promptlab/discovery/`) on its committed synthetic catalogue of 200 tables: eight designs, every combination of three settings, on the three practice questions `p1` to `p3`. The three settings: whether a search returns at most five matches or every dataset; whether each result shows the catalogue note; whether notes were written. `promptlab/discovery/demo.py` records the 24 sessions into one results file; `harness-site/tools/import_discovery.py` (standard library) turns it into `content/discovery-results.json`. The page reads that file and runs nothing.

**Honesty rules:**
- **The agent is the scripted stand-in model** until a real study exists. It is a script that reads tool results: it takes the right dataset when a search result shows a note for it, and otherwise whichever of the right dataset and the trap ranks first. The page carries a banner saying so while the content says the agent is scripted. The request sizes, the limits, the tool results and the scoring come from the real engine. The banner goes when a results file recorded with a real model is imported.
- **Practice questions only.** The held-back questions `h1` to `h5` never appear. The import refuses a results file that contains one.
- **Synthetic data only.** The import refuses a results file that was not recorded on the committed synthetic catalogue, identified by the hash of `prompt-lab/discovery/synthetic/catalog.yaml`.
- "Synthetic catalogue of 200 tables; three practice questions; not a benchmark" appears beside the figures.
- No leaderboard, team names, ranks or scores between people.

**Visual:** a session budget, not a context window. The engine's limit is on the total input a session sends across all its requests (60,000 tokens in its defaults), so the scene shows each request's input stacked onto the total so far, with the limit as a line, as section 6.4 draws total input paid. It uses the token blocks and content roles already defined (section 5.1): fixed overhead, conversation and tool results in the same roles and colors as the agent loop. One block stands for a fixed number of tokens, stated on the page. The largest single request in these sessions is a small fraction of the limit; the page says so, because the point is that a large result is paid for again on every request after it.

**Guided narrative (v2.13: a self-playing stage, `discovery-stage.js`, in place of the scroll steps).** A scenario block states the question, then seven steps play by themselves: each request drops its whole input onto its design's pile, in a vessel as tall as the session limit, and each design's answer appears when its session ends. A panel under the stage shows what the agent received at the current step. The description that follows is of the picture's content, which is unchanged. One pinned scene with the three session budgets for question `p2` ("How many orders were placed in the second quarter of 2026?"). Under each: requests so far, input tokens so far, and the outcome once reached. Seven steps, with Back and Next mirroring the scroll steps:

1. The question, three empty budgets. In these sessions the agent has three tools (`search_catalog`, `describe_dataset`, `run_query`) and no other way to see the data. The engine's fourth tool, `sample_rows`, is off by default and is off here.
2. First design, after its first search: the result tries to list every dataset and is cut at the tool-result size limit. State its size, how many of the 200 datasets it reached, and how many characters were removed.
3. First design at the limit: stopped, no answer. State how much of the session's input was tool results, most of it that one search result sent again with every request.
4. Second design, after its first search: the datasets whose names and descriptions match, with the inviting name first. The right dataset is not among them. Show the text the agent received.
5. Second design, finished: it queried that dataset and reported its number. Few requests, few tokens, finished, wrong. Name the trap as the engine's scorer records it.
6. Third design, after its first search: the right dataset now matches, because its note uses the words the question uses, and each result carries its note. Show the text the agent received, with the notes.
7. All three finished: requests, tokens and outcome side by side. The four tools were the same; what differed is what they returned.

Step text says what the software did, with the real tool names, dataset names and measured figures. Figures are filled in from the results file, not written into the step text.

**Predict, then reveal:** one unscored question before the sandbox, about a case the narrative does not show: notes are written, but search results still show only names and descriptions. What does the agent answer? The reveal gives the recorded answer and why: the right dataset now appears in the results, as a bare name, and the note that says to use it never reaches the agent. (The narrative already shows whether the cheap answer was right, so asking that afterwards would not be a prediction.)

**Sandbox, design the tools.** Four groups of buttons: the question (the three practice questions); a search returns (at most five matches, or every dataset); each result shows (name and description, or those and the note); catalogue notes (none, or written). The session budget shows the recorded session for that choice, with a stepper over its requests. A side panel shows the outcome, requests, input tokens, the largest tool result, the tokens spent on tool results, the tool calls in order with their arguments and result sizes, and the agent's final two lines. A session that stopped at a limit shows its stop reason wherever an answer would be.

Changing a setting compares before and after, as section 6.8 does. An unchanged outcome is stated with its reason: the notes exist but the results do not show them (the right dataset may now be found, with nothing to say why it is the right one); the search still returns everything, so the session stops before the setting matters; the question had no trap to avoid.

**Content:** `discovery.json` holds the concept, links, the banner and scope sentences, the narrative steps (each naming a design, a question and a request), control labels, and one explanation per outcome and per kind of comparison. `discovery-results.json` is generated and holds the questions (without verification queries), the eight designs, and the 24 sessions: outcome, reason, answer, datasets named and datasets really queried, requests, the per-request split of input into fixed overhead, conversation and tool results, and each tool call with its result size and the first lines of its result.

**Data:** every number comes from running the engine. Each request's input is the total the backend reported, which is what the session limit counts; its split into fixed overhead, conversation and tool results is estimated from the request's text (about 4 characters per token), and the small remainder is counted as conversation so the parts add up, as on the agent loop page. A Prompt Lab test regenerates the sessions and fails if the committed content has drifted from the engine.

**Motion:** blocks arrive in the window as each request is stepped; nothing else moves. With reduced motion, each step shows its end state at once.

**Knowledge check:** four questions: what a search that returns every dataset does to a session; what would have prevented a cheap, finished, wrong answer; why written notes changed nothing when the results did not show them; why a right number from the wrong dataset is scored wrong, and how the scorer knows which tables were read. One joins the final review's mixed set.

**Out of scope here:** running the engine in the browser; the leaderboard; anything recorded on real data; the held-back questions; an orchestrator or a verifier, which this repository does not contain.

**Acceptance:**
- The narrative and the sandbox work with the mouse and with the keyboard alone; Back restores a previous step exactly; focus stays on the control that was used after the scene redraws.
- For every session, the per-request parts sum to that request's total and to the session's totals; `check.py` validates this, that every design and question pair appears exactly once, that every narrative step refers to a recorded request, and that the content's catalogue hash matches the committed synthetic catalogue.
- Every one of the 24 setting and question combinations shows a recorded session; every change of setting produces an explanation, including when the outcome does not change.
- A session that stopped at a limit never shows an empty or undefined answer.
- The banner is visible whenever the content says the agent is scripted.
- With reduced motion, no step shows a blank or half-drawn scene.
- Every scene has an accessible name that describes its current state; step and setting changes are announced in an `aria-live="polite"` region. Outcomes are distinguishable without color.
- Light and dark themes at 1280, 1440 and 1920px, with no request leaving the local server.

### 6.10 Checking the answer

Placed after "Finding the right data" and before the final review: section 10 of 11. It shows the mechanism behind the Verification Challenge ([`VERIFICATION_CHALLENGE_SPEC.md`](VERIFICATION_CHALLENGE_SPEC.md)): finished analyses, half of them confidently wrong, and the checks that tell which.

**Concept:** a report with a wrong number reads exactly like one with a right number. Reading it cannot tell them apart. A check that queries the data can.

**Signature moment:** one report, three verifiers. A model reads it and approves. Re-running its query returns the same number, so that check passes too. Re-running the query with the joined table reduced to one row per key makes the number drop, drawn as two bars on one scale. The student should leave able to say why agreement with itself proves little, and what a differential check changes.

**Source.** Recorded outcomes from the challenge's own engine (`prompt-lab/promptlab/verify/`) on its six synthetic practice reports: ten checks, each run on every report. Seven are the reference verifier's, one is the baseline's model review, and two are blunt checks written for this page that flag every join and every count. `promptlab/verify/demo.py` records them; `harness-site/tools/import_verify.py` (standard library) turns the file into `content/verify-results.json`. The page reads that file and runs nothing.

**Honesty rules:**
- **The reviewer is the scripted stand-in model,** which approves every report. The page carries a banner saying so while the content says the reviewer is scripted.
- **Practice reports only.** The ten held-back reports and their key never appear. The import refuses a file that contains one, or that was not recorded on the committed practice reports.
- "Synthetic data; six practice reports; not a benchmark: the same author wrote the faults and the checks" appears beside the figures.
- No leaderboard, team names, ranks or scores between people.

**Visual:** not a token scene. In the sandbox, and in the panel under the stage, the report is shown as it was handed in (question, datasets, SQL, number, write-up), with one line per verifier beneath it: its name, its verdict, and what it did in words. Verdicts are distinguishable without color.

**Guided narrative (v2.15: a self-playing stage, `verify-stage.js`, in place of the scroll steps).** A scenario block states the question and the number, then six steps play by themselves with the caption above the picture. A report card holds the question and the number; each verifier is a lane whose probe travels to the report (it only reads) or to a box standing for the data (it runs a query) and returns with a verdict chip; the join check brings back the corrected number, the two bars grow, and the reported number is struck through. A panel under the stage shows the whole report and each verifier's words for the step on screen. The steps: the report; a model reads it; its query is re-run; the join check and the two bars; a right report that a flag-every-join check flags and the join check passes; and correct verdicts out of six for three verifiers. Figures are filled in from the results file.

**Predict, then reveal:** one unscored question: a verifier flags all six reports; how many verdicts are correct? Half.

**Sandbox, build a verifier.** Ten checkboxes in three groups (checks that query the data, a check that reads the report, checks that flag a whole kind of query), with four presets. A report is flagged if any check that is switched on found something. A table shows each report's verdict, the truth and the result (caught, missed, false alarm, correctly passed) and which checks flagged it; a panel shows correct verdicts, catches, false alarms, catches with the fault named, and cost per report. Opening a report shows it with what each enabled check did and the queries it ran. Every change is described: what is now caught, what is a new false alarm, or that no verdict changed and the cost did.

**Data:** every outcome comes from running the engine. The page composes them: checks are independent, so a verifier's verdicts and costs are the union and the sum of its checks'. The results file also holds the engine's own score for six named verifiers; `check.py` fails if the composition disagrees with it. A Prompt Lab test regenerates the content and fails if the committed file has drifted.

**Knowledge check:** four questions: what reading cannot learn; what re-running a query shows; what a differential check should do when the number does not move; why flagging everything scores half. One joins the final review's mixed set.

**Out of scope here:** running checks in the browser; the leaderboard; the held-back reports; anything recorded on real data.

**Acceptance:**
- The narrative and the sandbox work with the mouse and with the keyboard alone; Back restores a previous step exactly; focus stays on the control that was used.
- All 1,024 combinations of checks give a score consistent with the recorded outcomes, and every change of one check produces an explanation.
- The banner is visible whenever the content says the reviewer is scripted.
- Light and dark themes at 1280, 1440 and 1920px, with no request leaving the local server.

---

## 7. Landing page

- Title, a two-sentence description, and the course map: one card per section in recommended order, each with a one-line summary. Landing copy and card text come from `content/site.json`.
- An interactive rendering of the shared visual world (section 5.1) as the hero: selecting the model or one of the six components updates an adjacent explanation, reusing `anatomy.json`. Controls work with mouse, Enter, and Space, with visible focus and a text selection state.
- Course-map cards name an action students can try in each existing section.
- A curriculum explorer pairs all seven written modules with an existing visual, a prediction or investigation prompt, and a written lab. Coverage labels distinguish direct simulations from related visuals; no Python or network lab executes in the browser. Module copy and links live in `site.json`.
- Acceptance: all seven choices update the module panel and its two links; every link resolves from a hosted subpath; diagram selection and module choice work without local storage, with reduced motion, and in both themes at 1280, 1440, and 1920px. Dedicated hard-control, verification, and network simulations are provided by section 6.8.
- A link to the written course, placed in the footer.
- Instructor-facing material (instructor notes, the design-language page, build or source notes) is never displayed prominently to students. It stays in the README, the repository, or a quiet footnote. Files named `*INSTRUCTOR*` in the course are not published with the site.
- If `localStorage` is available, mark completed sections. "Completed" means the section's knowledge check was finished.

---

## 8. Quality checks

Write `tools/check.py` (Python standard library only). It must:

1. Parse every JSON file in `content/` and validate required keys for each file.
2. Confirm every relative link and asset reference in the HTML files points to an existing file.
3. Fail if any HTML, CSS, JS, or JSON file contains `http://` or `https://`. The only exceptions are the XML namespace URIs needed to build SVG from JavaScript (`http://www.w3.org/2000/svg`, `http://www.w3.org/1999/xlink`, `http://www.w3.org/1999/xhtml`). Links to the written course must be relative.
4. Fail if any file contains emoji or pictographic characters, or the word "beginner." Python's `unicodedata` does not expose emoji properties, so detect them with an explicit list of codepoint ranges (pictographs, dingbats, symbols, variation selector 16, zero-width joiner).
5. Confirm every `<img>` has `alt`, every inline `<svg>` has a `role="img"` with an accessible name or is marked decorative, and every button has a text label.
6. Confirm every relative `import` in the JS files points to an existing file.

SVG drawn at runtime by JavaScript cannot be checked statically; `scene.js` helpers must take a label and set `role` and `aria-label`, or mark the element decorative.

Manual checks before each phase review:

- Run through every section using only the keyboard.
- Test at 1280px, 1440px, and 1920px widths.
- Test light and dark themes and reduced motion.
- Load the site with networking disabled and confirm nothing is missing.
- Test in the browsers your network approves.

If Playwright and a browser are available offline in your environment, browser tests are welcome, but `check.py` and the manual checklist are the required minimum.

### 6.11 Where your data is kept

**Concept:** the model remembers nothing, but copies are kept by three holders: your machine, the harness, and the service that hosts the model. The reader can clear only the first two. Pairs with Module 6, section 4.

**Signature moment:** A stage (section 5) that follows sensitive content through a session. It enters three ways: typed into the prompt, read from a file, printed by a script that queries a database. Three columns, one per holder: your machine (project files, beyond the folder, files a script wrote, instructions file), the harness (the context window, with transcript, prompt history, memory file and usage log in a grid under it), and the model service (gateway log, request log, prompt cache, review copies, telemetry, backups). Each thing written or sent is a small square that travels to the store that now holds it; sensitive ones are red. A counter shows the number of places holding sensitive content. The session is compacted, closed, and reopened the next day, when the memory file puts the content back.

**Below the stage:** "Three ways in" (a table: for typed, read and printed content, what is left on your machine, what the harness writes, what makes it risky); the same stores as a table grouped by holder (what each holds, how long, who can clear it); seven questions to ask the people who run the model service; an ordered list for when something spills; and seven ways to make a spill smaller beforehand. The page states that the reader's own organization's procedure comes first, and states no service's policy.

**Content (`storage.json`):** `scenario`, `zones` (local, harness, service), `stores` (each with `zone`, `label`, `short`, `kept`, `holds`, `how_long`, `cleared_by`, optional `initial` squares and `source`; at most four in the harness zone), `context`, `counter`, `events` (each a `caption` and any of `moves` `{from, to, sensitive?}`, `compact`, `close`, `open`, `clears`, `highlight`), `routes`, `table`, `ask`, `spill`, `takeaways`. `{places}` in a caption is filled with the count at that event.

**Acceptance:** a move has the context at one end, or stays with one holder (the validator checks it); the counter equals the number of red-outlined places other than the sources; clearing, compacting and closing change the context only.

### 6.12 Subagents

**Concept:** a subagent is a second loop with its own context window. The main conversation hands it a brief and gets back a summary, and nothing else. Pairs with Module 5 (Lab C).

**Signature moment:** a stage (section 5) of eight events with three context windows drawn to one scale: the main conversation in the middle, one subagent on each side. Briefs travel out, each subagent's window fills with what it reads, summaries travel back, and the subagents' windows grey out as discarded. A counter adds up all input sent to the model. At the answer a dashed line shows where a single window would have reached. The last event is a follow-up the summaries cannot answer.

**Below the stage:** a cost table (largest main window and input processed, kept in one conversation against delegated, plus a small job where delegating costs more); when to delegate and when not to; a weak and a stronger brief with a checklist; nine caveats; a six-item practice (delegate or keep).

**Content (`subagents.json`):** `scenario`, `stage` (`limit`, `main`, exactly two `jobs` each with `fixed`, `brief`, `reads {label, tokens, results}`, `summary`; `small_job`; `labels`; `legend`), `events` (each a `kind` of ask, brief, start, read with a `job`, return, answer, followup, and a `caption`), `cost`, `when`, `brief`, `caveats`, `practice`, `takeaways`.

**Acceptance:** every number in a caption, the table and the finding is computed by `costs()` in `subagents-stage.js` from the stage's sizes (the placeholders are `peak_with`, `peak_without`, `total_with`, `total_without`, `small_with`, `small_without`; the validator rejects any other). The cost model counts one request per result plus one, each sending the whole window, with no caching. The page says the sizes are illustrative and that real delegated sessions often process more in total.

### 6.13 Guardrails

**Concept:** a guardrail is only as strong as the layer that enforces it. The model can be asked; the harness, a filter and the operating system can refuse. Pairs with Module 2.

**Signature moment:** a stage (section 5) of eight events. The model at one end, two folders at the other, and three layers between them that can refuse: content filter, harness rule, sandbox. One risky call is tried with only an instruction (it runs), with a deny rule (refused), reworded (runs), with a sandbox (refused); then a safe call passes every layer and a tool result is redacted by the filter. A counter shows how many refusing layers are on; a card shows the command and the verdict.

**Below the stage:** a table of five layers (who enforces each, what it decides from, whether it can be talked around); the order in which the harness checks one call; what a content filter can and cannot do; eight caveats; a six-item practice ("which layer?").

**Content (`guardrails.json`):** `scenario`, `stage` (`model`, three `gates` in the order filter, rules, sandbox; two `tiles`, project and shared, each with `states`; `labels`; `legend`), `events` (`kind` ask, call, result or end; `gates {rules, sandbox}`; `world {project, shared}`; `card {label, text, text_after?}`; `verdict`; `caption`; calls and results have a `target`, calls a `stop`), `layers`, `handling`, `filtering`, `caveats`, `practice`, `takeaways`.

**Acceptance:** `check_guardrails` passes: a call can be stopped only by a layer that is on, a stopped call changes no folder, and the shared folder is never deleted with the sandbox on. The page is labelled Illustrative, and the source note says the order of checks is the reference harness's.

---

## 9. Build phases

Stop after each phase and summarize what changed, what's left, and any deviations from this spec.

| Phase | Deliverable | Done when |
|---|---|---|
| 1 | Skeleton: layout, design tokens, theme toggle, navigation, `serve.py`, `check.py`, landing page with placeholder cards, **`scene.js`, `scrolly.js` (removed in v2.15), and the `_style.html` design-language page** | `check.py` passes; every page loads offline; **design language approved** |
| 2 | **Vertical slice:** agent loop (section 6.2), complete with narrative, sandbox, reduced motion, and keyboard support | Section 6.2 acceptance met; **shown to 3 to 5 target developers**, with their feedback recorded before more sections are built |
| 2b | Harness anatomy | Section 6.1 acceptance criteria met |
| 3 | Context window simulator and token growth explorer | Section 6.3 and 6.4 acceptance criteria met |
| 4 | Extension chooser | Section 6.5 acceptance criteria met |
| 5 | Quiz component, all knowledge checks, review page, progress marking | Section 6.6 and 7 met |
| 6 | Polish: accessibility pass, responsive pass, README for instructors | Full manual checklist passes |
| 7a | Inside an extension: measured data and content (section 6.7) | Data reproduces from the course examples; `check.py` validates it |
| 7b | Inside an extension: page, lenses, cost ledger, knowledge check | Section 6.7 acceptance criteria met; full manual checklist passes |
| 8a | Finding the right data: recorded sessions, the import tool, generated content and its checks (section 6.9) | The content regenerates from the engine; `check.py` validates it; the three narrative sessions tell the story in the signature moment |
| 8b | Finding the right data: page, narrative and signature scene | The seven steps play with mouse and keyboard, in both themes, with reduced motion |
| 8c | Finding the right data: predict, sandbox, knowledge check, navigation and landing card | Section 6.9 acceptance criteria met; full manual checklist passes on a stamped copy |
| 9 | Checking the answer: recorded checks, the import tool, the page, its checks and knowledge check (section 6.10) | The content regenerates from the engine; `check.py` validates it; section 6.10 acceptance criteria met |

Commit at the end of each phase with a message describing the phase. Keep each commit focused.

---

## 10. Working rules for the agent

- Ask before adding any dependency, file outside the layout in section 4, or feature outside section 3.
- Keep every file readable by an instructor: short functions, comments that explain *why*, no minified code.
- Keep instructor-facing notes out of student-facing pages (section 7).
- Never invent statistics. Use the illustrative numbers given here and label them as illustrative.
- If anything in this spec conflicts with itself or is unclear, stop and ask rather than guess.
- When a phase is done, run `python3 tools/check.py` and report its output.

---

## 11. Source material

The written course (the `harness-course` folder) is the content source. Relevant files:

| Site section | Source |
|---|---|
| Harness anatomy | `README.md` sections 2 and 4 |
| Agent loop | `modules/01-build-a-harness/README.md`; the step script is an illustrative email-summary session written for the page |
| Context window | `modules/03-context-engineering/README.md` |
| Token growth | `modules/07-token-observability/README.md` |
| Extensions | `modules/05-extensibility/README.md` sections 1 and 7 |
| Knowledge checks | "Check your understanding" in each README |

Copy the course folder into the repo under `course/`, or give the agent access to it, before starting Phase 2. Phase 2 is blocked until it is available.

---

## 12. Changelog

**v2**
- Repositioned the site as a visually compelling explorable explanation (section 1).
- Added the shared visual world, token blocks, and `_style.html` (section 5.1).
- Split motion rules into UI feedback and explanatory animation (section 5).
- Added guided narrative, predict-then-reveal, and a signature moment to every section (section 6).
- Added `scene.js`, `scrolly.js`, `content/site.json`, and `sections/_style.html` to the layout (section 4).
- Defined compaction edge cases: oversized results and overhead larger than the window (section 6.3).
- Mapped the "use a CLI" result to existing mechanisms; plugin question applies after every result (section 6.5).
- `check.py`: allowlisted SVG namespace URIs, banned absolute URLs in JSON too, specified emoji ranges, added JS import checks (section 8).
- Phases: design-language approval gate, and the agent loop as a vertical slice with user feedback before the other sections (section 9).
- Desktop only: phone and tablet layouts dropped from scope (sections 5 and 8).

**v2.1**
- Added "Inside an extension" as section 6 of 7: four lenses (MCP, skill, subagent, plugin) on one session, plus a cost ledger (sections 3, 4, 6.7, 7, 9).
- Added `skill` and `subagent` content roles for that section (section 6.7).

**v2.2**
- Added "Finding the right data" as section 9 of 10: three tool designs on one question, and a sandbox over eight recorded designs, built on the Dataset Discovery Challenge's synthetic catalogue (sections 3, 6.9, 9).
- Section 6.9 corrected against the recorded sessions (phase 8a): the limit is a budget on a session's total input, not a context window; a search returns at most five matches, and without notes the right dataset is not among them.
- Landing page: one card per section, replacing a fixed count (section 7).

**v2.3**
- Added "Checking the answer" as section 10 of 11: three verifiers on one wrong report, and a sandbox over ten recorded checks on six practice reports, built on the Verification Challenge's synthetic pack (sections 3, 6.10, 9).

**v2.4**
- Editorial look: bundled fonts replace the system-only rule in section 5; titles and standfirsts use a serif display face, the landing course map is a numbered contents list, and findings and takeaways are set as pull-outs. Sections rise into place on first scroll, and the token chart plays once when first seen; both are skipped with reduced motion.

**v2.5**
- Stage: a section's signature walkthrough may be a full-width, screen-high scene. The stage follows the site theme: warm paper in light, ink in dark. The agent loop is the first: the harness's conversation is a ledger that only grows, the tokens of every item stream into the model on each request, and one reply returns.
- A stage is a function of one time value. It plays by itself when most of it is on screen and stops when it leaves; it holds on each step long enough to read the caption, and starts again after the last step. Pause, Back and Next, and a bar that scrubs the whole session by hand, sit under the caption. Nothing depends on scroll position or on finding a button. With reduced motion the stage does not play: it says why, shows each step's state without movement, and offers a button to turn motion on.
- Phones: the section links stay on one row that scrolls sideways, and side-by-side layouts stack.
- Landing: the harness diagram has slow ambient motion, off with reduced motion.
- Agent loop (section 6.2): the separate step-by-step sandbox is folded into the stage. Back and Next stop on every event with its explanation, and the "What does the model see?" panel is part of the stage. The old box-and-arrow loop diagram is removed.
- Context window (section 6.3): the Lab B replay is now a self-playing stage in place of the stepper and side panel. The numbers are unchanged. The stage clock and the play controls are shared modules (`stage-clock.js`, `stage-player.js`); the agent loop stage uses the same clock.
- Context window (section 6.3): the "Try it" simulator is removed, with its content, validator rules and styles. The curriculum explorer's Module 3 prompt now points at the replay.
- Reader page (`doc.html`): links to the written course open the Markdown file as a formatted page instead of raw text. The renderer is in-house (`markdown.js`), builds DOM nodes only, and opens only files under the folder that holds the site and the course, from the same origin. Mermaid diagrams are shown as their source. The Pages build now stages `prompt-lab/README.md`, which three sections link to.
- Agent loop (section 6.2): a short scenario block above the stage says what session is replayed: the question, the project, the harness's tools, and what to watch. Its text is `scenario` in `loop.json`.
- Agent loop (section 6.2): the session is now an illustrative everyday one, not the Module 1 coding replay: you ask for a summary of yesterday's emails; the model loads an Outlook skill, lists the mailbox (permission prompt), reads the two emails that need attention, and answers. Sizes are written for the page at about 4 characters per token and the source note says so. The box the harness acts on is labelled from `world_label` in `loop.json`.

**v2.7**
- Extension chooser (section 6.5): a self-playing stage opens the page: one session in ten events, showing who triggers each mechanism and what each adds to the context. The decision flow, grid and scenarios are unchanged.
**v2.32**
- Present mode on every stage (`present.js`). A Present button after Next (hidden under 620 px) shows the stage full screen (the Fullscreen API, with a page-filling fixed layout when it is refused) and stops it playing by itself; the page-level observer does not restart it while presenting. While presenting, and only then, the page takes the keys a presentation clicker sends: Page Down, Right, Down, Space, N step forward; Page Up, Left, Up, P step back; B or . blanks to black, W or , to white, and any key returns; Esc or Exit leaves and restores the scroll position; F5 is swallowed so a clicker cannot reload the page. Steps use the stage's own Back and Next, so a press during motion finishes the step in progress. `stage-player.js` and the agent loop's own player both call `addPresentMode`; calling it again for the same stage does nothing, so rebuilt players (Flow simulations, Inside an extension) keep one button.

**v2.31**
- Flow simulations (network and data): wording says "model service" where it said "endpoint", matching "Where your data is kept". Ids and the diagram's node labels are unchanged.

**v2.30**
- Final review: the take-aways gain one on where data is kept, and the heading reads "The course in eight ideas". Leftover wording that used the storage page's old name or "endpoint log" (a Subagents caveat, one quiz explanation) now matches "Where your data is kept".

**v2.29**
- "What the harness keeps" (section 6.11) is renamed "Where your data is kept" and regrouped by who holds a copy: your machine, the harness, the model service. `storage.json` zones are now `local`, `harness`, `service`.
- The stage follows sensitive content entering three ways (typed into the prompt, read from a file, printed by a script) through 14 stores in 12 events. New stores: "Beyond the folder" and "Files a script wrote" (your machine), "Prompt history" (harness), "Review copies" and "Backups" (service). A store marked `source` is where content starts and is not counted. A move may now skip the context when both ends have the same holder (a script writing a file; a log going to backup).
- New sections below the stage: "Three ways in" (`routes`: what each route leaves on your machine, what the harness writes, what makes it risky) and "What to ask the people who run the model service" (`ask`, seven questions). The store table is grouped by holder. Spill steps and preventive measures name all three holders.
- The page describes kinds of store a hosted service can have and states no service's policy or retention period.
- Quiz: `storage-memory-is-files` and `storage-cache-lifetime` are replaced by `storage-service-copies` and `storage-script-output`.

**v2.28**
- New page, "Guardrails" (section 6.13), eighth of fourteen, between "Subagents" and "What the harness keeps". A scenario block and a stage of eight events in which one risky tool call is tried against an instruction, a content filter, a harness deny rule and a sandbox; then a table of where each kind of guardrail lives, the order in which a harness checks one call, what a content filter can and cannot do, caveats, a six-item practice, take-aways and four quiz questions (one added to the Final review). Content is `content/guardrails.json`; the stage is `assets/js/guardrails-stage.js` with wide and tall layouts; `check_guardrails` in `tools/check.py` checks that each event's outcome agrees with the layers that are on. Every page's nav and "Section N of 14" badge are updated.

**v2.27**
- Inside an extension (section 6.6): the scene is redrawn with two layouts like the other stages. Wide is a 1200 by 570 landscape drawing with larger type; under 620 px the scene switches to a 400 by 438 tall layout with larger shapes and shorter labels (tool names, pipe labels and the request/reply labels are dropped there; the two bar labels stack). The layout is chosen from the scene width at each step and redrawn when the width crosses 620. Steps, motion and numbers are unchanged.

**v2.26**
- Inside an extension (section 6.6): the four lenses play in the same full-width stage as the other pages (lens tabs, step label and caption on top; scene; legend, controls and seek bar in the footer). The context readouts and the recorded wire messages move to the section below the stage and still follow the current step. The step label is "Step k of n" within the current lens. The drawing itself is unchanged.

**v2.25**
- Inside an extension opens like the other pages: a Measured badge line and a "The scenario" block (`scenario` in `inside-extensions.json`; `{task}` in a fact is filled from `task`). The five longest home page card summaries are cut to 17 words or fewer.

**v2.24**
- Accessibility labels. The context stage is labelled "One session, request by request" instead of "Replay". Seek bars are labelled "Position in the walkthrough" on every page (Token growth keeps two distinct labels because it has two stages). The first column of the Subagents cost table and the Prompt Lab predictions table has a header. The scenario heading on Flow simulations is a level-2 heading like the other pages.

**v2.23**
- Last consistency items. Choosing an extension opens like the other pages (badge line, scenario, stage); its section title, the two rules of thumb and the animation's note follow the stage, and `timeline.intro` is removed. Flow simulations' "Go deeper" link and source note sit at the foot of the page, after the quiz. "Go deeper" on Harness anatomy and the Final review names the written course.

**v2.22**
- Wording and quiz consistency. Site text uses American spelling like the written course ("summarize", "organization", "specialized"); "catalogue" stays because it is the Prompt Lab engine's own term and appears in its recorded sessions. Every quiz question now has four choices with no closing full stop (flows, prompt-lab, discovery and verify had three), and correct answers are spread evenly over the four positions.

**v2.21**
- Small consistency leftovers. Every scenario block is headed "The scenario". The context window and Token growth count "Step k of n" like the other stages. Prompts across models has a fourth quiz question. Storage has four take-aways. On phones the agent loop's fourth button reads "Model's view" and the stepper stays on one row, so its stage is the same height as the others.

**v2.20**
- Consistency pass after the Subagents page. Its sixth practice item is replaced (the old one accepted an answer its own feedback contradicted). "Choosing an extension" and "Inside an extension" link to the Subagents page, and the final review's take-aways gain a seventh idea, on subagents. The context window and Token growth now open like the other pages (badge line, scenario, stage) with their section title and figures after the stage; `replay.intro` and `compare.intro` are removed. On every page the source note sits at the bottom, after the "Go deeper" link.

**v2.19**
- New page, "Subagents" (section 6.12), seventh of thirteen, between "Inside an extension" and "What the harness keeps". A scenario block and a self-playing stage (`subagents-stage.js`, eight events): three context windows to one scale, briefs out, reading in the subagents' own windows, summaries back, windows discarded, a running total of input, and a line showing where one window would have reached. Below it: a cost table computed from the stage's numbers (including a small job where delegating costs more), when to delegate and when not to, writing the brief, caveats, a six-item practice, take-aways and four quiz questions (one added to the final review). Content is `subagents.json`, validated by `check_subagents` in `check.py`. Every page's badge now reads "of 13".

**v2.18**
- Consistency pass. The agent loop counts in its six tour steps when stepped by hand too. The context window and Token growth gain a scenario block (`scenario` in `context.json` and `tokens.json`, required by `check.py`; filled by `fillScenario` in `common.js`). The lower source notes on anatomy, the loop and storage no longer repeat the badge line. No stage caption is longer than about 40 words; the last caching caption stands alone. Flow simulations' take-aways are shortened.

**v2.17**
- Prompts across models: a scenario block and a self-playing stage (`prompt-lab-stage.js`) now open the page, above the task filter and the seven charts, which are unchanged. The stage sends seven prompts in turn (four pasted into one message, three in a harness) to the oldest and newest model of the family with the most generations; a bar per model rises to its mean check score over all tasks and stays for comparison. Every number is read from `prompt-lab-results.json`, a step whose prompt the results lack is skipped, and captions state scores without drawing a conclusion, so the stage stays correct when the real study replaces the synthetic sample. `prompt-lab.json` gains `scenario` and `stage`, validated by `check.py`.

**v2.16**
- Flow simulations (section 6.8): each lens is now a self-playing stage (`flow-stage.js`) with a scenario block above it and the setup panel below it, in place of the player with Replay, Live view, speed and an inspection drawer. `flow-scene.js` is removed. Each flow in `flows.json` gains `scenario`; `ui` gains `stage` and `status.stopped`. Three network nodes moved so no line crosses a node.
- `stage-player.js` gains `startAt` and `destroy()`; `stage-clock.js` gains `dispose()`, so a stage can be replaced by another on the same controls.

**v2.15**
- Checking the answer (section 6.10): the scroll-driven narrative is replaced by a self-playing stage with a scenario block above it and the full report with each verifier's words below it. Steps 3, 5 and 6 are shortened to captions. `verify.json` gains `scenario` and `stage`, both required by `check.py`. No page uses `scrolly.js` any more.
- Removed `scrolly.js`, its CSS and the scroll-narrative demo on the design-language page.

**v2.14**
- Every stage: the step label and caption now sit above the picture, with the legend, Play/Back/Next and scrub bar in one row beneath it. "Inside an extension" does the same with its lens caption. The agent loop's label reads "Step k of n" like the others.

**v2.13**
- Finding the right data (section 6.9): the scroll-driven narrative is replaced by a self-playing stage with a scenario block above it and the "what the agent received" panel below it. The seven step texts are shortened to captions; the figures they dropped are still in the panel. `discovery.json` gains `scenario`, `outcome_short`, and two short labels in `scene`.

**v2.12**
- Consistency pass over all twelve pages. Every lesson page closes with a "What to take away" panel (added to the agent loop, choosing an extension, prompts across models, finding the right data and checking the answer; `takeaways` is now required in their content files, and `extensions.json` loses `takeaway`). Every stage counts in "Step k of n", or "Request k of n" where a step is one request. Pages 1, 2, 5, 7 and 8 state where their numbers come from in the same badge line as pages 3, 4 and 6. Page 9 is titled "Prompts across models", matching the menu. Flow simulations uses the common opening-statement size and stacks its setup panel above the player below 900 pixels; the prompt lab's tables scroll inside their own box.

**v2.11**
- Token growth (section 6.4): the caching chart and its toggle are replaced by a second self-playing stage. The numbers are unchanged; `tokens.json` gains `caching.stage` (labels and caption templates).
- Landing page: Module 6's entry in the curriculum explorer now points to "What the harness keeps".

**v2.10**
- Harness anatomy (section 6.1): the two tabbed tours ("How it works", "Example: fix a bug") are replaced by one self-playing stage that follows a single request, in the email scenario, through all six parts in twelve events and ends on the model alone. `anatomy.json` has `walk` in place of `tours`. "Explore the parts" is unchanged.

**v2.9**
- New page, "What the harness keeps" (section 6.11), seventh of twelve, between "Inside an extension" and "Flow simulations": where a session's data is saved, logged and cached, how memory comes back, and what to do about a spill. Every page's badge now reads "of 12". Four quiz questions; one joins the final review.

**v2.8**
- Inside an extension (section 6.7): the lens pictures are rebuilt on the stage clock. All four lenses are one 28-step timeline; every motion is a function of time, so the scrub bar moves smoothly through it. The Restart button and progress line are gone (the scrub bar does both). `stage-player.js` gains an optional `watch` element and `jumpTo(k)`. This replaces the v2.7 note below about this page.

- Inside an extension (section 6.7), v2.7, superseded: the lens tour starts by itself when its picture is at least 55% on screen and stops when it leaves; after a lens's last step it carries on into the next lens and loops. Each step waits for its caption to be read (at least 3 seconds, 200 ms per word). A scrub bar moves between the steps of the current lens. Any reader action (Play, Back, Next, Restart, a tab, a key, the scrub bar) stops the automatic play for good. With reduced motion nothing starts by itself and a note says so. The lens pictures are still redrawn per step with the Web Animations API; they are not a stage in the sense of section 5.

**v2.6**
- Token growth (section 6.4): the two-session comparison is now a self-playing stage in place of the chart with its session buttons and Play button. Each request's bar is added to its session's pile as it is sent. The numbers are unchanged. The caching chart is unchanged.
