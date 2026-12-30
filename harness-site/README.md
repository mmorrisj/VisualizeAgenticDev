# Inside the Harness: interactive companion site

A static, offline website that teaches harness concepts through explorable visuals. It accompanies the written "What Is a Harness?" course, which remains the source of truth for content. The full brief is in [`../docs/BUILD_SPEC.md`](../docs/BUILD_SPEC.md).

This README is for instructors and maintainers. Students never see it; nothing instructor-facing is shown on the site itself.

## Run it

Browsers block loading `content/*.json` from `file://` addresses, so open the site through a web server:

```bash
python3 tools/serve.py            # then open http://127.0.0.1:8000/
python3 tools/serve.py --port 9000
```

Any internal static web server works too. The site has no build step, no dependencies, and makes no network requests. It is built for desktop browsers (tested at 1280, 1440, and 1920px wide).

## Teaching with it

### Map to the written course

| Site section | What students see | Pairs with |
|---|---|---|
| 1. Harness anatomy | The six harness parts around the model. A self-playing animation follows one request ("summarize yesterday's emails") through all of them and back, then shows the model alone. "Explore the parts" explains each part; "Show model only" removes the harness. | Course README, sections 2 to 4 |
| 2. The agent loop | An illustrative session (you ask an assistant to summarize yesterday's emails; it loads an Outlook skill, lists the mailbox, reads the two emails that need attention, and answers): every request re-sends the whole conversation, drawn as one full-screen animation that plays by itself when it comes into view: the harness keeps a growing list and a copy of all of it streams into the model on each request. Back, Next, the arrow keys and a scrub bar step through all fourteen events, and "What does the model see?" lists every item in the current request. | Module 1, Build a harness |
| 3. The context window | Lab B replayed as an animation that plays by itself (the window fills, crosses the 80% line, and compacts four times) and Lab A's three runs compared. | Module 3, Context engineering |
| 4. Token growth | Focused and broad sessions side by side as an animation that plays by itself: each request's bar is added to that session's pile, so the final contexts end close together while the totals do not. Then prompt caching, as a second animation: what each request reuses, what is new, and the one request where an idle gap broke the cache. | Module 7, Token observability |
| 5. Choosing an extension | One session as an animation that plays by itself: who triggers each mechanism (the model or the harness) and what each adds to the context. Then a decision flow, a comparison grid of seven mechanisms, and practice scenarios. | Module 5, Extensibility |
| 6. Inside an extension | One session (triage, fix, regression test, password check) through four lenses: MCP server, skill, subagent, plugin. The four lenses are one animation that plays by itself when it comes into view; the tabs jump to a lens and the scrub bar moves smoothly through all of it. Each shows what the mechanism adds to the request and when, with the recorded MCP wire messages. A cost ledger toggles each one, with an illustrative test-suite-size control that shows where the skill starts saving tokens. | Module 5, Extensibility (Labs A to D) |
| 7. Subagents | A main conversation hands two reading jobs to subagents, as an animation that plays by itself: briefs go out, each subagent's own window fills, summaries come back, the windows are discarded. Then what delegating cost (worked out from the same numbers), when to delegate and when not to, how to write a brief, caveats, and a short practice. | Module 5, Extending a harness (Lab C) |
| 8. Guardrails | One risky tool call (a delete in the folder next to the project) tried against one layer after another, as an animation that plays by itself: an instruction lets it through, a harness deny rule stops it, a reworded command gets past the rule, a sandbox stops that, and a content filter redacts a key in a tool result. Then a table of where each kind of guardrail lives and who enforces it, the order in which a harness checks one call, what a content filter can and cannot do, caveats, and practice choosing a layer. | Module 2 |
| 9. Where your data is kept | Sensitive content followed through a session as an animation that plays by itself. It enters three ways (typed, read from a file, printed by a script) and lands in stores held by your machine, the harness and the model service; a counter shows how many places hold a copy. Then the three ways in compared, a table of the stores grouped by holder, questions to ask the people who run the model service, and what to do when something spills. | Module 6, Air-gapped operation (section 4) |
| 10. Flow simulations | Three diagrams that play by themselves. Change permission gates, compare a source fix with a weakened test, and trace request transport and retained copies. | Modules 2, 4, and 6 |
| 11. Prompts across models | A stage that plays by itself sends one task, written seven ways, to an older and a newer model. Then the Prompt Lab's study: how much the prompt matters on each model, technique against information, what a harness finds on its own and what that costs, where harness tokens go, cost per correct result, the AI judge against the checks, and the predictions with their outcomes. A task filter redraws the charts. | [`../prompt-lab/README.md`](../prompt-lab/README.md) and the course's material on how prompting has changed |
| 12. Finding the right data | An agent looks for one dataset among 200. Three tool designs on one question, each drawn as the total input its session sent against the session limit: one spends the whole budget, one finishes cheaply with the wrong number, one is right. A sandbox changes three settings (how much a search returns, whether results show notes, whether notes were written) and shows the recorded session that results, saying so when the outcome does not change. | [`../docs/DATASET_DISCOVERY_SPEC.md`](../docs/DATASET_DISCOVERY_SPEC.md); the exercise itself is in [`../prompt-lab/discovery/`](../prompt-lab/discovery/) |
| 13. Checking the answer | A finished analysis with a confident, wrong number. A stage that plays by itself puts three verifiers on it: a model that reads it approves it, re-running its query reproduces the number, and re-running it with the joined table reduced to one row per key makes the number move. Then a right report that a blunt check flags anyway. A sandbox switches ten checks on and off over six reports and shows correct verdicts, catches, false alarms and cost. | [`../docs/VERIFICATION_CHALLENGE_SPEC.md`](../docs/VERIFICATION_CHALLENGE_SPEC.md); the exercise itself is in [`../prompt-lab/verify/`](../prompt-lab/verify/) |
| 14. Final review | A mixed knowledge check across all sections. | Course README, section 12 |

Each section ends with a short knowledge check adapted from the matching module's "Check your understanding". Use the site after students read a module, or project it while you teach the module and let students explore afterwards.

### Suggested use in class

- **Present with a clicker.** Every animation has a **Present** button next to Next (hidden on phones). It shows that animation full screen and stops it playing by itself; each clicker press then steps it once, like a build in a slide deck. Clickers act as keyboards, and the usual keys are handled: <kbd>Page Down</kbd> or <kbd>Right</kbd> for next, <kbd>Page Up</kbd> or <kbd>Left</kbd> for back, <kbd>B</kbd> or <kbd>.</kbd> to blank the screen (<kbd>W</kbd> or <kbd>,</kbd> for white), <kbd>Esc</kbd> to leave. A press while a step is still moving finishes that step. Test your own clicker before class: if it sends a key not listed here, it will not step.
- **Demo, then explore.** Play the guided walkthrough on a projector, then give students time in the sandbox below it. Walkthroughs step with the keyboard, so you can stop on any frame to discuss it.
- **Use the prediction prompt.** The agent loop asks students to predict before revealing. Ask the room first, then reveal.
- **Knowledge checks are self-checks.** They are not graded and nothing is sent anywhere. A finished check marks its card "Completed" on the course map, stored only in that browser (`localStorage` key `harness-progress`). Clearing site data resets it. On machines that block storage, the site works normally and simply does not remember progress.
- **Rough timing, not yet validated with a class:** 10 to 15 minutes per section, 5 minutes for the review.

### Keyboard

| Where | Keys |
|---|---|
| Harness anatomy animation | <kbd>Left</kbd> <kbd>Right</kbd> step |
| Agent loop, context replay, token growth, cost ledger, finding the right data, checking the answer | <kbd>Left</kbd> <kbd>Right</kbd> step |
| Inside an extension lenses | <kbd>Space</kbd> play or pause, <kbd>Left</kbd> <kbd>Right</kbd> step; scrub bar across all four lenses |
| Any animation, after pressing **Present** | <kbd>Page Down</kbd> <kbd>Right</kbd> <kbd>Down</kbd> <kbd>Space</kbd> <kbd>N</kbd> next; <kbd>Page Up</kbd> <kbd>Left</kbd> <kbd>Up</kbd> <kbd>P</kbd> back; <kbd>B</kbd> <kbd>.</kbd> black, <kbd>W</kbd> <kbd>,</kbd> white (any key returns); <kbd>Esc</kbd> leave |
| Diagram parts and tabs | <kbd>Tab</kbd> to reach, <kbd>Enter</kbd> or <kbd>Space</kbd> to select, <kbd>Left</kbd> <kbd>Right</kbd> between tabs |

### Where the numbers come from

Token counts are measured by running the course's `mini-harness` with its mock backend, so they reproduce exactly. The "Inside an extension" data comes from `tools/measure_inside_extensions.py`, which runs the Module 5 examples against a fresh practice-app copy; re-run it after changing those examples, then run `check.py`. The harness estimates tokens as about 4 characters per token, the same convention the course uses. Anything not measured is labelled illustrative on the page.

**Section 8 is different: its numbers come from the Prompt Lab, not the harness.** The page reads `content/prompt-lab-results.json`, which `tools/import_prompt_lab.py` builds from one Prompt Lab results file:

```bash
python3 tools/import_prompt_lab.py                  # the newest ../prompt-lab/results/study-*.json
python3 tools/import_prompt_lab.py --results FILE   # any results file
python3 tools/check.py
```

Re-run it after committing a new study, then commit the regenerated content file. Until a real study exists, the committed file is a **synthetic sample** from the lab's mock models, and the page shows a banner saying so. The banner disappears when the imported file is not synthetic. Every chart carries the study date, the number of tasks, and "not a benchmark". Costs across model families are shown in characters, because a token is a different size in each family.

**Section 9, "Finding the right data" (spec section 6.9), draws recorded sessions too.** `content/discovery-results.json` holds 24 recorded sessions from the Dataset Discovery Challenge's engine on its synthetic catalogue: eight tool designs on the three practice questions. Two steps build it:

```bash
cd prompt-lab && python -m promptlab.discovery.demo /some/scratch/demo.json      # needs the Prompt Lab's dependencies
python3 harness-site/tools/import_discovery.py --results /some/scratch/demo.json   # standard library only
python3 harness-site/tools/check.py
```

Re-run both after the engine, the synthetic catalogue or the reference design changes; a Prompt Lab test (`tests/test_discovery_demo.py`) fails when the committed file has drifted, and prints these commands. The import refuses any results file not recorded on the committed synthetic catalogue, and any that contains a held-back question, so nothing from real data and no held-back question can reach the site. The agent in these sessions is the Prompt Lab's scripted stand-in model: the request sizes, limits, tool results and scoring are the engine's, the agent's choices are a script, and the page says so in a banner that goes away when sessions recorded with a real model are imported. The page shows the three practice questions only, with their traps and the reference notes; show it after teams have tuned on those questions, not before. Each request's input is the total the backend reported; its split into overhead, conversation and tool results is estimated from the text, with the small remainder counted as conversation.

**Section 10, "Checking the answer" (spec section 6.10), draws recorded checks.** `content/verify-results.json` holds the outcome of ten checks on each of the Verification Challenge's six synthetic practice reports: the reference verifier's seven, a model review, and two deliberately blunt checks that flag every join and every count. Two steps build it:

```bash
cd prompt-lab && python -m promptlab.verify.demo /some/scratch/verify-demo.json     # needs the Prompt Lab's dependencies
python3 harness-site/tools/import_verify.py --results /some/scratch/verify-demo.json  # standard library only
python3 harness-site/tools/check.py
```

Re-run both after the engine, the synthetic pack or the reference checks change; a Prompt Lab test (`tests/test_verify_demo.py`) fails when the committed file has drifted, and prints these commands. The import refuses anything not recorded on the committed practice reports, and any held-back report. Things to know before showing it:

- **It gives away the practice key and the reference verifier's ideas.** Show it after teams have built their own checks, not before.
- **The model reviewer is a script that approves everything,** and the page says so in a banner. What a real model catches by reading is not measured here.
- **The reference's six of six flatters it:** the same author wrote the faults and the checks. The page says "not a benchmark" beside the figures.
- **The page works out each score in the browser** from the recorded outcomes. `check.py` and `node harness-site/tools/test_verify.mjs` confirm it matches the engine's own score.

Two discrepancies in the course material, found while measuring, are worth knowing if a student compares numbers:

- `sample-cached-session.jsonl` (Module 7) contains negative `cache_write` values (-65 and -275). The site derives fresh tokens as total minus cached instead of using that field.
- Module 1's README prints about 655 and 744 tokens for requests 3 and 4; running the harness gives 696 and 785. The site shows the measured values.

## Edit content

All explanatory text lives in `content/`:

| File | Holds |
|---|---|
| `site.json` | Landing page title, description, section order, and card summaries |
| `anatomy.json`, `loop.json`, `context.json`, `tokens.json`, `extensions.json`, `inside-extensions.json` | Each section's concept statement, "Go deeper" link, narrative steps, and simulation defaults |
| `prompt-lab.json` | Section 8's text: chart titles and introductions, prompt and prediction wording, readout sentences |
| `prompt-lab-results.json` | Section 8's data. Generated by `tools/import_prompt_lab.py`; do not edit by hand |
| `discovery.json` | Section 9's text: narrative steps, the predict question, sandbox labels, and one sentence for every outcome and every kind of change. Figures are placeholders such as `{trap.input}`, filled from the results file |
| `discovery-results.json` | Section 9's data. Generated by `tools/import_discovery.py`; do not edit by hand |
| `quizzes.json` | Knowledge-check questions (3 to 4 per section, tagged by `section`), plus the review page's concept, link, and `question_ids` for its mixed set |

To change a question, edit its `prompt`, `choices`, `answer` (zero-based index of the correct choice), and `explanation`. Keep wrong choices about as long and specific as the right one, so the answer cannot be guessed from its length. After any edit, run the checks.

## Check

```bash
python3 tools/check.py
```

This validates the content JSON (including question counts, answer indexes, and that the review covers every section), links and asset paths, the absence of external URLs and emoji, and basic accessibility markup. It exits non-zero on failure, and runs on every pull request.

Before publishing changes, also run the manual checks in spec section 8:

- Every section using only the keyboard; focus must always be visible.
- Widths of 1280, 1440, and 1920px.
- Light and dark themes, and the operating system's reduced-motion setting (animations must jump to their end state).
- Networking disabled: nothing may be missing.

## Deploy

Copy this folder to any static host. All paths are relative, so it works from a subpath such as `/training/harness/`.

When you update a deployed copy, stamp it with a new version so browsers do not mix new pages with cached scripts:

```bash
cp -r harness-site /srv/training/harness
python3 harness-site/tools/stamp.py /srv/training/harness 2026-10-14
```

Run `stamp.py` on the deployed copy only, never on this folder. The GitHub Pages workflow does this automatically, and also leaves out `tools/` and any course file named `*INSTRUCTOR*`.

Links to the written course (`module_link`, `written_course_link`) are relative to the site root and default to a `course/` folder next to this one. Edit them in `content/` to match where the course is hosted. A link to a Markdown file opens in the reader page (`doc.html`), which shows the file as a formatted page; a browser on its own would show raw text.

## Layout

```text
index.html             landing page
sections/              one page per section, plus _style.html (design language)
assets/css/site.css    design tokens and layout
assets/diagrams/       the written course's Mermaid diagrams, drawn as SVG; made by tools/build_diagrams.cjs
assets/fonts/          bundled fonts and their licences (no network needed)
assets/js/common.js    theme, content loading, progress
assets/js/scene.js     the shared visual world and token-block primitives
assets/js/quiz.js      knowledge checks; finishing one marks the section complete
assets/js/<section>.js one module per section page
content/               all editable text and defaults
tools/                 serve.py, check.py, stamp.py, measure_inside_extensions.py, import_prompt_lab.py,
                       import_discovery.py (Python standard library only); build_diagrams.cjs (Node, development only)
```

`sections/_style.html` is the reference for how the model, the harness, and each content role are drawn. Review visual changes there first. It is not linked from the student pages.

## Curriculum coverage review

The landing page pairs every written module with an existing visual and a concrete
lab prompt. Coverage labels distinguish direct simulations from related visuals;
selecting a module does not execute its Python or network lab in the browser.
The hero reuses the anatomy diagram and content, with mouse and keyboard selection.
Edit module prompts, links, coverage labels, and card activities in `content/site.json`.

| Written module | Current visual coverage | Best next interactive opportunity |
|---|---|---|
| 1. Build a harness | Direct: agent loop and request history | More predict-before-step prompts |
| 2. Hard controls | Direct: permission flow, anatomy, and plugin hooks | Compare controls on compound commands without demonstrating attack payloads |
| 3. Context engineering | Direct: replay, overhead comparison | Compare a handoff with the information lost during compaction |
| 4. Verification workflow | Direct: verification flow | Extend the comparison to fixtures and misleading test doubles |
| 5. Extensibility | Direct: chooser, scenarios, four lenses, cost ledger | Predict which blocks each mechanism adds before revealing |
| 6. Air-gapped operation | Direct: network/data flow and external-process lens | Compare the schematic route with a real lab egress audit |
| 8. Token observability | Direct: session comparison and caching | Predict the cache miss and explain fresh versus total input |

Modules 2, 4, and 6 now have dedicated lenses in `sections/flows.html`, linked
from their curriculum choices. The written modules remain the source of truth.
The flows are scripted, do not run the labs, and do not include attack payloads.


## Flow simulations

`sections/flows.html` has three deep-linkable lenses: `#permissions`,
`#verification`, and `#network`. Each opens as a live experiment with two starting
situations, a complete route, and a concrete question to investigate. Click a gate
or destination in the diagram to change its setting; the sidebar stays in sync.
Every change immediately updates the route and compares the before/after outcome.
An unchanged outcome is explicit: an earlier gate or unreached destination may
make a setting irrelevant. Tab, Enter, and Space operate the diagram controls,
and focus stays on the same control after the diagram updates.

The animation runs on one persistent SVG and one frame clock. Packets travel
continuously along the curves, lines fill behind them, and nodes respond as the
request arrives. Changing a setting preserves the diagram and carries the packet
forward on shared segments while obsolete routes fade out. Comparison cards have
a stable height so the animation stage does not move when the outcome changes.

Pause/Resume freezes and continues the same motion. The Animation position slider
scrubs the flow; Speed selects 0.5x, 1x, or 1.5x. Live view shows the complete
outcome. Open Inspect the route and evidence for individual stops and Back/Next.
Reduced motion displays the final state immediately. Reset setup restores the
lens's first situation. No commands or network probes run in the browser.

- Permissions follows the reference harness's hook, deny, ask, then allow order.
  A matching ask skips allow evaluation. A shell network sandbox can block a
  connection after approval; it does not wrap the file-edit tool.
- Verification uses the actual course `fix.json` and `weaken.json` changes.
  Both produce six passing tests. Keeping the tests and removing the source fix
  restores one failure; the weakened assertion passes against the original bug.
  Missing checks are shown as incomplete evidence, never assumed to pass.
- Network/data separates transport from retained bodies. Blocking public egress
  does not delete local transcripts or internal logs. Gateway and endpoint copies
  appear only if the internal route reaches them. Metadata and infrastructure
  retention still require a real audit; this is an illustrative model.

Edit explanatory copy and defaults in `content/flows.json`. The pure trace model
is in `assets/js/flow-model.js`; the controller is in `flows.js`, and the self-playing diagram is in
`flow-stage.js`.
Run the usual Python checker after edits. An optional development-only check
requires Node, with no package installation:

```bash
node harness-site/tools/test_flows.mjs  # from the repository root
```

It checks all 328 control combinations, including precedence, evidence decisions,
unreached endpoints, retained copies, content references, and repeatability.
The site itself still needs only a static server; Node is not needed to run it.


The optional `tools/test_flow_animation.cjs` checks the actual browser animation:
packets move between frames, pausing holds their position, controls and the SVG
remain mounted, comparison changes do not move the stage, and scrubbing/reduced
motion behave correctly. It requires Playwright in the development environment
and a static server; it adds no runtime dependency. With a system Chromium:

```bash
CHROMIUM_PATH=/usr/bin/chromium node harness-site/tools/test_flow_animation.cjs
```

Pass a full local flow-page URL as the final argument when using a different
port or a stamped deployment copy.
