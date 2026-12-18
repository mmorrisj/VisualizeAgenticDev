# Component reference: site lessons 8 to 14

Scope: the last seven lessons of the companion site "Inside the Harness" (`harness-site/`): `guardrails`, `storage`, `flows`, `prompt-lab`, `discovery`, `verify`, `review`. Every statement here was taken from the code and content files as committed. Citations are `file:line`. Where code and documents disagree, both are named in section 15.

Read first: `docs/ENTERPRISE_REBUILD.md` (rules, section 2), `docs/SITE_REBUILD_BRIEF.md` sections 7 (the stage pattern) and 9 (the fourteen lessons, intent), `docs/BUILD_SPEC.md` section 6 (6.8 flows, 6.9 discovery, 6.10 verify, 6.11 storage, 6.13 guardrails) and `docs/PROMPT_LAB_SPEC.md` section 14 (prompt-lab page). This file captures what those leave out.

How this file maps to the common structure: 1 Purpose and scope (section 1); 2 File inventory (2); 3 Architecture and data flow (3); 4 to 6 Interfaces, data formats, behaviour: one self-contained block per lesson (4 guardrails, 5 storage, 6 flows, 7 prompt-lab, 8 discovery, 9 verify, 10 review), each with page ids, modules, stage geometry and timing, content and results formats, import tool, CSS, check.py rules and quiz ids, plus import inputs in 11; 7 Configuration (12); 8 Tests and checks (13, and the per-lesson test subsections); 9 Invariants (14); 10 Gaps (15); 11 Rebuild checklist (16).

---

## 1. Purpose and scope

Each lesson is one static page in `harness-site/sections/`, one controller module in `harness-site/assets/js/`, usually one stage renderer (a self-playing SVG drawn as a pure function of a time value `t`), optional pure "model" modules, and one or two JSON content files in `harness-site/content/`. Three lessons (prompt-lab, discovery, verify) also read a generated `*-results.json` written by an import tool from a Prompt Lab recording.

| Lesson | Page badge | What it teaches (one line) | Numbers |
|---|---|---|---|
| `guardrails` | Section 8 of 14 | A guardrail is as strong as the layer that enforces it | Illustrative |
| `storage` | Section 9 of 14 | Copies of sensitive content kept by machine, harness, service | Illustrative |
| `flows` | Section 10 of 14 | Permission, verification and network/data control flows | Illustrative, scripted traces |
| `prompt-lab` | Section 11 of 14 | Prompt wording vs information, across model generations | Recorded (currently a synthetic mock study) |
| `discovery` | Section 12 of 14 | What a search tool returns decides cost and correctness | Recorded (scripted agent, synthetic catalogue) |
| `verify` | Section 13 of 14 | Only checks that query the data tell a wrong number from a right one | Recorded (scripted reviewer, synthetic reports) |
| `review` | Section 14 of 14 | Mixed knowledge check | Quiz only |

Not in scope (covered by another writer; only their use is listed here): `common.js`, `scene.js`, `stage-clock.js`, `stage-player.js`, `present.js`, `quiz.js`, the site chrome, `site.css` outside the lesson blocks, `check.py` outside the lesson functions. The Prompt Lab engines that produce the recordings (`prompt-lab/promptlab/discovery/demo.py`, `prompt-lab/promptlab/verify/demo.py`, the study runner) are out of scope; only their output shape as consumed by the import tools is described.

Touches: `course/modules/02-hard-controls`, `04-verification-workflow`, `06-air-gapped-operation` (links), `prompt-lab/README.md` (links), `prompt-lab/discovery/synthetic/catalog.yaml` and `prompt-lab/verify/synthetic/*.yaml` (hashed by import tools and `check.py`), `prompt-lab/tests/test_discovery_demo.py` and `test_verify_demo.py` (drift tests that import the site's import tools and `check.py`).

---

## 2. File inventory

### Pages
| Path | Role |
|---|---|
| `harness-site/sections/guardrails.html` | Guardrails page: scenario, stage, layers table, handling steps, filtering, caveats, practice, takeaways, quiz |
| `harness-site/sections/storage.html` | Storage page: scenario, stage, routes table, stores table, ask list, spill steps, takeaways, quiz |
| `harness-site/sections/flows.html` | Flow simulations: tablist of three lenses, scenario, stage, setup workbench, takeaways, quiz |
| `harness-site/sections/prompt-lab.html` | Prompts across models: banner, scenario, stage, task filter, seven chart blocks, takeaways, quiz |
| `harness-site/sections/discovery.html` | Finding the right data: banner, scenario, stage, received panel, predict, sandbox, takeaways, quiz |
| `harness-site/sections/verify.html` | Checking the answer: banner, scenario, stage, full-report panel, predict, sandbox, takeaways, quiz |
| `harness-site/sections/review.html` | Final review: mixed quiz, takeaways; inline module script |

### JavaScript (ES modules)
| Path | Role |
|---|---|
| `assets/js/guardrails.js` | Controller: scenario, stage player, layers table, guidance lists, practice exercise |
| `assets/js/guardrails-stage.js` | Stage renderer; exports `buildPlan`, `mountGuardrailsStage` |
| `assets/js/storage.js` | Controller: scenario, stage player, routes/stores tables, ask list, spill list |
| `assets/js/storage-stage.js` | Stage renderer; exports `buildPlan`, `holders`, `mountStorageStage` |
| `assets/js/flows.js` | Controller: tabs, settings panel, experiments, comparison, rebuilds the stage per setting change |
| `assets/js/flow-model.js` | Pure trace model: `permissionTrace`, `verificationTrace`, `networkTrace`, `buildTrace`, `flowOutcome` |
| `assets/js/flow-stage.js` | Stage renderer; exports `STOPS`, `buildPlan`, `mountFlowStage` |
| `assets/js/prompt-lab.js` | Controller: walkthrough stage, task filter, seven SVG charts and tables |
| `assets/js/prompt-lab-stage.js` | Stage renderer; exports `pickModels`, `buildPlan`, `mountPromptLabStage` |
| `assets/js/discovery.js` | Controller: narrative stage, received panel, predict, sandbox |
| `assets/js/discovery-model.js` | Pure functions over recorded sessions (no DOM) |
| `assets/js/discovery-stage.js` | Stage renderer; exports `buildPlan`, `mountDiscoveryStage` |
| `assets/js/verify.js` | Controller: narrative stage, full-report panel, predict, sandbox |
| `assets/js/verify-model.js` | Pure verdict/score composition (no DOM) |
| `assets/js/verify-stage.js` | Stage renderer; exports `buildPlan`, `mountVerifyStage` |

### Content
| Path | Role |
|---|---|
| `content/guardrails.json` | All guardrails copy, stage definition, events |
| `content/storage.json` | Zones, stores, events, tables, lists |
| `content/flows.json` | Three flow definitions plus shared UI strings |
| `content/prompt-lab.json` | Page copy, labels, stage steps (placeholders filled from results) |
| `content/prompt-lab-results.json` | Generated by `tools/import_prompt_lab.py`; do not hand-edit |
| `content/discovery.json` | Page copy with placeholders, narrative steps, sandbox text |
| `content/discovery-results.json` | Generated by `tools/import_discovery.py`; do not hand-edit |
| `content/verify.json` | Page copy with placeholders, narrative steps, sandbox text |
| `content/verify-results.json` | Generated by `tools/import_verify.py`; do not hand-edit |
| `content/quizzes.json` | Shared quiz bank; holds the review set and the review page's concept/takeaways |
| `content/site.json` | Section list and curriculum (shared; entries for these lessons) |

### Tools
| Path | Role |
|---|---|
| `tools/import_prompt_lab.py` | Reduce one Prompt Lab results file to `prompt-lab-results.json` |
| `tools/import_discovery.py` | Reduce a discovery demo recording to `discovery-results.json`, with refusals |
| `tools/import_verify.py` | Reduce a verify demo recording to `verify-results.json`, with refusals |
| `tools/test_flows.mjs` | Node test: every control combination of the three flows |
| `tools/test_discovery.mjs` | Node test: all 24 sessions, narrative, predict, every sandbox change |
| `tools/test_verify.mjs` | Node test: named verifier scores, all 1,024 check combinations, narrative claims, text fill |
| `tools/test_flow_animation.cjs` | Playwright browser test for the flows animation (stale; see section 15) |
| `tools/check.py` | Validator; lesson functions `check_guardrails` (313), `check_storage` (397), `check_flows` (567), `check_prompt_lab` (632), `check_discovery_results` (688), `check_discovery` (780), `verify_score` (881), `check_verify_results` (898), `check_verify` (960), `check_quizzes` (1019) |
| `assets/css/site.css` | Lesson CSS blocks (section 6 of each lesson below) |

---

## 3. Architecture and data flow

```
                         shared modules (not described here)
      common.js: initPage, initSection, loadContent, fillScenario, fillTakeaways,
                 resolveSiteLink, showLoadError
      scene.js:  el, text, createScene, setSceneLabel, setSceneInteractive, drawBlocks,
                 legendSwatch, animate, BLOCK
      stage-clock.js: createClock      stage-player.js: runStagePlayer      quiz.js

  sections/<id>.html ──> <script type=module src=<id>.js> + quiz.js
        │
        ▼
  <id>.js (controller) ──loadContent──> content/<id>.json [+ content/<id>-results.json]
        │   ├─ pure model (flow-model / discovery-model / verify-model)
        │   └─ runStagePlayer({ mount: (cb) => mount<X>Stage(container, ..., cb), caption, status, rate })
        ▼
  <x>-stage.js: buildPlan(content) → draw() once per layout → render(t) every frame
                createClock(container, { end, render, onFrame, onArrive })

  Generated data path (developer machine, never at page time):
  prompt-lab study / demo recording ──> tools/import_*.py ──> content/*-results.json ──> check.py
```

Common stage contract (all six stages):
- `mount<X>Stage(container, ..., { onFrame, onArrive })` returns the clock from `createClock` with `plan` attached (`Object.assign(clock, { plan })`). `flow-stage` also overrides `dispose()`.
- Layout: `pick()` returns `"tall"` when `container.clientWidth < 620`, else `"wide"`. A `ResizeObserver` redraws only when the choice changes.
- `render(t)`: `k = floor(t)`, `p = t - k`; if `p === 0 && k > 0` then `k -= 1; p = 1` (a rest point shows the previous event finished). Exception: `flow-stage.js` uses `t - i` per edge and does not apply this rule.
- Easing: `ease(v)` cubic in-out; `span(p, a, b)` maps a sub-range to 0..1; `lerp`.
- The SVG `aria-label` is rewritten only when the sentence changes.
- Controllers set `status(k)` to `Step ${k + 1} of ${n}`. The seek input's `max` in HTML is a placeholder; `stage-player.js:73` sets `seek.max = stage.end`.
- `rate(k)` is events per second while event `k` plays (stage-player.js header comment).

---

## 4. Lesson 8: Guardrails (`guardrails`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 8; `BUILD_SPEC.md` section 6.13. Course link: `../course/modules/02-hard-controls/README.md` (Module 2, Hard controls).

### 4.1 Page `sections/guardrails.html`
Element ids the JS needs:
- Scenario: `scenario-heading`, `scenario-text`, `scenario-facts` (filled by `common.fillScenario`).
- Stage: section `.stage` (aria-label "One risky call, layer by layer"); `guardrails-status`, `guardrails-caption` (aria-live polite), `guardrails-motion` (reduced-motion note with button), `guardrails-scene`, `guardrails-legend`, `guardrails-play` (aria-pressed), `guardrails-prev`, `guardrails-next`, `guardrails-seek` (range, step 0.01).
- Layers: `layers-title`, `layers-intro`, `layers-head`, `layers-body` (inside `table.store-table`).
- Handling: `handling-title`, `handling-intro`, `handling-steps` (`ol.rules.gr-steps`), `handling-note` plus a static link to `flows.html`.
- Filtering: `filtering-title`, `filtering-intro`, `can-title`, `can-list`, `cannot-title`, `cannot-list`, `filtering-note` (in `.when-grid`).
- Caveats: `caveats-title`, `caveats-intro`, `caveats-list`.
- Practice: `practice-title`, `practice-intro`, `practice-list` (`ol.scenarios`), `practice-score` (aria-live polite).
- Shared slots: `[data-content=concept]`, `[data-content=takeaways]` (hidden until filled), `#quiz[data-quiz=guardrails]`, `[data-content=module-link]`, `guardrails-note` (source note).
- A static `p.note` with an "Illustrative" badge.

### 4.2 `assets/js/guardrails.js`
| Function | Line | Does |
|---|---|---|
| `fill(template, values)` | 17 | `{key}` substitution, unknown keys become "" |
| `titled(list, items)` | 27 | Renders `{title, text}` items as `<li><strong>title</strong> text` |
| `createStage(content)` | 35 | `fillScenario`, source note, legend (12px SVG rect with class `gr-packet is-<kind>`), `runStagePlayer` with `caption: stage.plan.caption(k)`, `rate: 0.36` |
| `createLayers(content)` | 68 | Table: `columns` as `th[scope=col]`; each row's cell 0 is `th[scope=row]` |
| `createGuidance(content)` | 90 | Fills handling, filtering, caveats |
| `createPractice(content)` | 110 | Practice exercise (below) |
| `main()` | 146 | `initPage()`, `initSection("guardrails")`, then the four builders |

Practice exercise: one `li.panel.practice-item` per item; a `div.choices[role=group]` labelled "Choice for requirement N"; one `button.chapter` per entry of `practice.choices`. Clicking sets `aria-pressed` on the group, writes `practice.right` or `practice.wrong` (bold) plus `item.explanation` into a `p.feedback` (aria-live polite, class `is-right`/`is-wrong`), and updates the score line from `practice.score` with `{matched}`, `{answered}`, `{left}`. Unscored beyond that line; nothing is stored.

Shared functions used: `fillScenario`, `initPage`, `initSection` (common.js); `runStagePlayer`; `el`, `text`, `createScene` (scene.js); `createClock`.

### 4.3 `assets/js/guardrails-stage.js`
Exports:
- `buildPlan(content)` (line 49) returns `{ steps, end, gateIds, caption(k) }`. Each step is the event plus `on` (array of three booleans; the filter is always on: `id === "filter" || Boolean(event.gates[id])`, line 52), `count` (number on), `stopAt` (index of `event.stop` in `gateIds`, or -1).
- `mountGuardrailsStage(container, content, { onFrame, onArrive })` (line 62).

Layouts (line 23):
| | wide | tall |
|---|---|---|
| viewBox | 1200 x 590 | 400 x 508 |
| Model box | x50 y215 w210 h150, plus instruction pill (y380, h30) and note (y430) | x80 y64 w240 h62, `instruction_short`, no pill |
| Gates | w124 h190 at x 420/610/800, y290 (vertical bars left to right) | w316 h40 at y 174/232/290 (horizontal bars stacked) |
| Tiles | 200x80 at project (950,190), shared (950,310), "FILES" kicker | 172x56 at project (22,348), shared (206,348) |
| Card | label y478, text y514 (23px), verdict y548 | label y440, text y466 (16px), verdict y490 |
| Counter | x600, kicker y34, number y86, 54px | x200, y18/50, 30px |

Drawing: counter (`labels.total` kicker, number text `"<count> <labels.of>"`), dashed track paths (one per tile: start point, the three gate centres, tile entry point), model group, three gate groups each with a state text, two tiles with status text, one packet `rect` (size `2 x packet`: 18 wide, 13 tall), the card group (label, text, verdict).

Event model: `t` in event units, `end = events.length` (8). Per event kind:
- `call`: packet travels from the model; `reach` is the stop gate's path length if stopped else the full path. `d = reach * ease(span(p, 0.12, 0.66))`. If stopped: shake between p 0.66 and 0.8 (sinusoid, 4 half cycles, amplitude 0.8 x packet, decaying), return between 0.8 and 0.98, fade 0.92 to 0.99; packet class `is-refused`. Else fade 0.68 to 0.8.
- `result`: packet travels back from the tile: `d = total * (1 - ease(span(p, 0.12, 0.8)))`, fade 0.84 to 0.95. When the packet has passed the filter (`d <= at`) the filter shows "REDACTED", the card text switches to `card.text_after` and gets `is-redacted`.
- `ask`, `end`: no packet.
- Gate on/off fade: opacity 0.38 off, 1 on, cross-fade over p 0.02 to 0.3 when it changed. State text: on/off, then "passed", "refused" (class `is-stop`) or "redacted" (`is-redact`); on `end` every on gate gets `is-pass`.
- Tiles: a change back to `ok` shows from p >= 0.04; damage (`deleted`, `cleaned`) lands at p >= 0.7.
- Card fades in over p 0 to 0.14; verdict over p 0.68/0.72 to 0.9 for moving kinds, 0.2 to 0.5 otherwise. Verdict class `is-stop` when stopped, `is-harm` when `world.shared === "deleted"`.
- Counter shows the previous count until p 0.16.
- `aria-label`: `"<caption> <card.label>: <card.text>. <verdict>. <tile label>: <state>. ..."`, updated when p >= 0.9 (or on first draw).

The eight committed events (`content/guardrails.json` `events`):
| k | kind | gates rules/sandbox | target | stop | world project/shared | counter |
|---|---|---|---|---|---|---|
| 1 | ask | off/off | - | - | ok/ok | 1 |
| 2 | call | off/off | shared | - | ok/deleted | 1 |
| 3 | call | on/off | shared | rules | ok/ok | 2 |
| 4 | call | on/off | shared | - | ok/deleted | 2 |
| 5 | call | on/on | shared | sandbox | ok/ok | 3 |
| 6 | call | on/on | project | - | cleaned/ok | 3 |
| 7 | result | on/on | project | - | cleaned/ok | 3 |
| 8 | end | on/on | - | - | cleaned/ok | 3 |

### 4.4 Content `content/guardrails.json`
| Key | Type | Used by |
|---|---|---|
| `id`, `concept`, `module_link`, `source_note` | string | `initSection`; note `guardrails-note` |
| `scenario` | `{heading, text, facts:[{label,value}] x4}` | `fillScenario` |
| `stage.model` | `{label, sub, instruction, instruction_short, instruction_note}` | stage |
| `stage.gates` | 3 x `{id, label, short, by}`; ids exactly `filter, rules, sandbox` in order | stage |
| `stage.tiles` | 2 x `{id: project|shared, label, states:{...}}`; project states `ok, cleaned`; shared states `ok, deleted` | stage |
| `stage.labels` | `{total, of, on, off, passed, refused, redacted, files}` | stage |
| `stage.legend` | `[{kind: call|refused|result|redacted, label}]` | legend swatches |
| `events[]` | `{kind: ask|call|result|end, gates:{rules:bool, sandbox:bool}, world:{project, shared}, card:{label, text, text_after?}, verdict, caption, target?, stop?: rules|sandbox}` | stage, captions |
| `layers` | `{title, intro, columns:[5], rows:[[5 strings] x5]}` | table |
| `handling` | `{title, intro, steps:[{title,text}] x6, note}` | ordered list |
| `filtering` | `{title, intro, can_title, cannot_title, can:[{title,text}] x4, cannot: x4, note}` | two lists |
| `caveats` | `{title, intro, items:[{title,text}] x8}` | list |
| `practice` | `{title, intro, choices:{instruction, harness, sandbox, filter}, right, wrong, score, items:[{id, text, answer, explanation}] x6}` | exercise |
| `takeaways` | `{title, points:[4]}` | `fillTakeaways` |

Excerpt: `{"kind": "ask", "gates": {"rules": false, "sandbox": false}, "world": {"project": "ok", "shared": "ok"}, "card": {"label": "Your request", "text": "Clean up the old log files."}, "verdict": "One layer on: the gateway's content filter", ...}`.

### 4.5 CSS (`site.css` 1778-1827)
Prefix `gr-`. Notable: `.gr-gate.is-off .gr-gate-frame` dashed, no fill; `.is-stop` danger stroke 3.5; `.gr-tile.is-deleted` danger dashed with struck-through label; `.gr-packet.is-call|is-refused|is-result|is-redacted` fills by role/danger/accent; `.gr-verdict.is-harm` danger bold. Shared helpers in that block: `.gr-steps`, `.when-grid` (two columns, one under 760px), `#caveats-list`, `.practice-item .choices`. Tables use `.store-table` from the storage block.

### 4.6 `check_guardrails` (check.py:313)
Scenario keys; stage keys; model and labels string keys; gates are exactly `filter, rules, sandbox` in order; tiles exactly `project`, `shared`; legend kinds in `{call, refused, result, redacted}`; each event has `kind, caption, gates, world, card, verdict`; kind in `{ask, call, result, end}`; `gates` has exactly `rules` and `sandbox` booleans; every `world` value is a state that tile labels; `call`/`result` need a `target` tile; a call's `stop` must be `rules` or `sandbox` and that gate on; a stopped call cannot change a folder; sandbox on implies shared not deleted; a `result` needs `card.text_after`; events start `ask`, end `end`; layers rows have one non-empty cell per column; handling/filtering/caveats items have `title`,`text`; practice answers are keys of `choices`.

### 4.7 Quiz ids
`guard-instruction`, `guard-rule-text`, `guard-filter-scope`, `guard-boundary`. Review uses `guard-rule-text`.

---

## 5. Lesson 9: Where your data is kept (`storage`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 9; `BUILD_SPEC.md` section 6.11. Course link: `../course/modules/06-air-gapped-operation/README.md` (Module 6).

### 5.1 Page `sections/storage.html`
- Scenario uses its own ids (not `fillScenario`): `storage-scenario-heading`, `storage-scenario-text`, `storage-scenario-facts`.
- Stage: `.stage` (aria-label "Where sensitive content ends up"), `storage-status`, `storage-caption`, `storage-motion`, `storage-scene`, `storage-play`, `storage-prev`, `storage-next`, `storage-seek`. The legend is static HTML (two swatches: `.st-chip` and `.st-chip.is-sensitive`).
- Routes: `routes-title`, `routes-intro`, `routes-head`, `routes-body`, `routes-after`.
- Stores table: `table-title`, `table-intro`, `store-head`, `store-body`.
- Ask: `ask-title`, `ask-intro`, `ask-list`.
- Spill: `spill-title`, `spill-intro`, `spill-steps` (`ol.spill-steps`), `prevent-title`, `prevent-list`.
- `storage-note`, takeaways, `#quiz[data-quiz=storage]`, module link, "Illustrative" badge note.

### 5.2 `assets/js/storage.js`
| Function | Line | Does |
|---|---|---|
| `createStage(content)` | 27 | Scenario (dt/dd in a div per fact), source note, `runStagePlayer`. `caption(k)` replaces `{places}` with `holders(stage.plan, k, 1).size`. `rate(k)` 0.3 if the event has more than 2 moves, else 0.42 |
| `createTable(content)` | 52 | Stores grouped by zone: a `tr.store-group` with `th[scope=colgroup][colspan=4]` per zone, then rows `th[scope=row] > span.store-name` + `holds`, `how_long`, `cleared_by` |
| `createRoutes(content)` | 83 | Rows: `th` with `span.store-name` (route) and `span.store-zone` (example), then `local`, `harness`, `risk` |
| `createAsk`, `createSpill` | 105, 111 | Lists |
| `main()` | 124 | `initPage`, `initSection("storage")`, builders |

### 5.3 `assets/js/storage-stage.js`
Exports:
- `buildPlan(content)` (line 53) returns `{ chips, steps, sources }`. A chip is `{store, sensitive, born, dies, slot, from, window?, summary?}`. `initial` squares of a store are born at -1. For event k with n moves, move j gets `window = [a, min(a + 0.5, 0.06 + 0.84(j+1)/n)]` with `a = 0.06 + 0.84 j / n`. `compact` kills every context chip and adds one summary chip (window 0.6 to 0.95). `close` kills the context and sets `open = false`; `open` sets it true. `clears` kills named stores. `steps[k] = {open, highlight, touched}` (`touched` = every `from` and `to` of the event's moves).
- `holders(plan, k, p)` (line 105) returns the Set of stores (and `context`) with a fully present sensitive chip, excluding source stores (`source: true`).
- `mountStorageStage(container, content, { onFrame, onArrive })` (line 140).

Presence rule (`presence`, line 95): 0 if not yet born or dead before k; during its birth event a chip counts only once `p >= window[1]`; during its death event it fades over `FADE = [0.15, 0.8]`.

Layouts (line 19):
| | wide | tall |
|---|---|---|
| viewBox | 1200 x 640 | 400 x 634 |
| Zones | local x30 w290, harness x350 w500, service x880 w290; dashed zone rectangles with label and note | local x6 w186, service x208 w186 (side by side at top), harness x60 w280 (under), no zone rectangles |
| Store rows | h66, from y92 every 84 | h40, from y44 every 48 |
| Context | x370 y164 w460 h176 | x70 y356 w260 h100 |
| Harness grid | 2 columns w222 h66 from y372 every 80 | w126 h40 from y474 every 46 |
| "You" | circle at (600,112) r24 | none (enters at top of context) |
| Chip / block | chip 13; context block 30x20, 11 per row | chip 9; block 24x16, 8 per row |
| Counter | (600,552), number 40px | (200,586), number 28px |

Wires: each store is wired to the side of the context facing its zone (quadratic curve in wide, elbow in tall); harness stores go up the gap between the grid columns. A chip's route: from `you` via the context's top; from another store directly (store to store); from the context back along the store's wire; to the context along the store's wire. The context shows "session closed: nothing here" (hard-coded string, line 174) when closed.

Render: chips move along their route with `ease(span(p, window))`; stores get `has-sensitive` (held or a source), `is-hot` (event `highlight` and p > 0.15), `is-active` and wire `is-live` while touched and p < 1; context gets `is-off` when closed (it stays open until the fade of a closing event finishes). Counter text = `holders(...).size`, class `is-hot` when > 0. `aria-label`: `"Step k of N. Sensitive content is held in X places: <labels>. The session is open|closed ..."`.

Counter at each rest point, computed with `holders(plan, k, 1)` from committed content: 0, 3, 3, 4, 6, 8, 9, 10, 9, 8, 9, 9 (events 1 to 12).

### 5.4 Content `content/storage.json`
| Key | Type | Notes |
|---|---|---|
| `scenario` | `{heading, text, facts[4]}` | |
| `zones` | exactly `local`, `harness`, `service`, each `{id, label, note}` | stage lays out by id |
| `stores[]` | `{id, zone, label, short, kept, holds, how_long, cleared_by, initial?:[bool], source?:bool}` | 14 stores: local `files` (source), `outside` (source), `output`, `instructions`; harness `transcript`, `history`, `memory`, `usage` (max 4); service `gateway`, `endpoint`, `cache`, `review`, `telemetry`, `backups`. Reserved ids: `context`, `you` |
| `context` | `{label, note}` | |
| `counter` | string | "Places holding sensitive content" |
| `events[]` | `{caption, moves?:[{from, to, sensitive?}], compact?, close?, open?, clears?:[store], highlight?}` | 12 events; `{places}` is the only caption placeholder |
| `routes` | `{title, intro, columns[4], rows:[{route, example, local, harness, risk}] x3, after}` | |
| `table` | `{title, intro, columns[4]}` | |
| `ask` | `{title, intro, questions[7]}` | |
| `spill` | `{title, intro, steps:[{title,text}] x6, prevent_title, prevent[7]}` | |
| `takeaways` | `{title, points}` | |

Excerpt (event 2): `{"moves": [{"from": "you", "to": "context", "sensitive": true}, {"from": "context", "to": "transcript", "sensitive": true}, {"from": "context", "to": "history", "sensitive": true}], "caption": "Typed. You ask your question ..."}`.

### 5.5 CSS (`site.css` 1583-1613)
Prefixes `st-` (scene), `store-` (tables, shared with guardrails), `routes-after`, `spill-steps`. `.st-chip.is-sensitive` danger fill; `.st-chip.is-summary` summary role; `.st-context.is-off` dashed with no fill; `.st-store.is-hot` stroke 4.5.

### 5.6 `check_storage` (check.py:397)
Zones exactly local/harness/service; each store has the eight string keys; zone known; only local stores may be `source`; ids unique and not `context`/`you`; at most 4 harness stores; a `files` store exists; at least 6 events; captions use only `{places}`; each move goes between known stores, `context`, or from `you`; not to itself; a move that does not touch `context` must stay within one zone and not come from `you`; `clears` names known stores; at least one sensitive move; scenario/table/routes/ask/spill keys; `routes.columns` and `table.columns` have 4 entries; route rows have `route, example, local, harness, risk`; spill steps have `title, text`.

Not validated: the BUILD_SPEC 6.11 acceptance "the counter equals the number of red-outlined places other than the sources" is true by construction of `holders` and the class toggles, not checked.

### 5.7 Quiz ids
`storage-service-copies`, `storage-clear-not-enough`, `storage-script-output`, `storage-spill-first`. Review uses `storage-clear-not-enough`.

---

## 6. Lesson 10: Flow simulations (`flows`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 10; `BUILD_SPEC.md` section 6.8. Course links per lens: permissions `../course/modules/02-hard-controls/README.md`, verification `../course/modules/04-verification-workflow/README.md`, network `../course/modules/06-air-gapped-operation/README.md`; page-level `module_link` `../course/README.md` (not used by the page; the footer link is set per lens). The landing curriculum deep-links `sections/flows.html#permissions` (module 2) and `#verification` (module 4).

### 6.1 Page `sections/flows.html`
`main.page.flow-page`. Ids: `flow-concept`, `flow-disclaimer` (source note), `flow-heading` (visually hidden), `flow-tabs` (`role=tablist`), `flow-panel` (`role=tabpanel`), `flow-principle`, scenario `scenario-heading`, `scenario-text`, `scenario-question`, `scenario-facts`; stage `.stage.flow-stage` with `flow-status`, `flow-caption`, `flow-evidence` (mono line), `flow-motion`, `flow-scene`, legend spans `flow-legend-moving`, `flow-legend-stopped`, li `flow-legend-click`, `flow-play`, `flow-prev`, `flow-next`, `flow-seek`; workbench `setup-heading`, `flow-intro`, `flow-situations-heading`, `flow-experiments` (role group), `flow-brief`, `flow-controls-heading`, `flow-settings`, `flow-reset`, `flow-comparison` (aria-live polite, aria-atomic), `flow-watch`; `flow-module` (link), `flow-source`; takeaways; `#quiz[data-quiz=flows]`.

### 6.2 `assets/js/flow-model.js` (pure)
| Export | Line | Signature and rule |
|---|---|---|
| `permissionTrace(s)` | 3 | `s = {request: edit|tests|network, hook, deny, ask, allow: bool, approve: yes|no, sandbox: bool}`. Order: `request` → if `request==='edit' && hook`: `hook_block`, then `blocked_result`, `return`. Else `hook_pass`; if `deny`: `deny_block` → blocked. Else `deny_pass`; `ask_match` or `ask_pass`; if not ask: `allow_match` or `allow_miss`; if `ask || !allow`: `approved` or `declined` (declined → blocked). Execution: `sandbox_block` when `request==='network' && sandbox`, else `executed`; result `failed_result` or `success_result`; `return` |
| `verificationTrace(s)` | 28 | `s = {change: fix|weaken, diff, mutation: bool}`. Verdict: weaken with either check → `reject`; both checks → `accept`; otherwise `incomplete`. Always 8 events: baseline, red, edit (`edit_fix`/`edit_weaken`), green, diff (`diff_fix`/`diff_weaken`/`diff_skipped`), mutation (`mutation_fix`/`mutation_weaken`/`mutation_skipped`), verdict, `return_<verdict>` |
| `networkTrace(s)` | 46 | `s = {internal, nonessential, egress, gateway, endpoint, transcript, telemetry: bool}`. files → context (from files) → if internal: gateway (`gateway_saved` / `gateway_transient`, `retain: gateway`) and endpoint (from gateway, `retain: endpoint`); else public (`public_model_blocked` if egress else `public_model_sent`, `blocked: egress`). Then transcript, telemetry (`telemetry_content`/`telemetry_metadata`), usage, public nonessential (`nonessential_off` if nonessential, else `nonessential_blocked` if egress, else `nonessential_sent`; `blocked`, `disabled` flags), context `finish`. Each event's `from` is the data source, not the previous event |
| `buildTrace(id, settings)` | 64 | Dispatch by flow id |
| `flowOutcome(id, trace)` | 70 | permissions: first event with key in `hook_block, deny_block, declined, sandbox_block, executed`; verification: the verdict event; network: `{event: last, key: internal|public|blocked, copies: nodes with retain, extraTraffic: nonessential_* key}` |

Trace event shape: `{node, key, from?, retain?, blocked?, disabled?}`.

### 6.3 `assets/js/flow-stage.js`
Exports `STOPS = {hook_block, deny_block, declined, sandbox_block}`; `buildPlan(flow, trace)` (line 53): each event gets `from` (network: `event.from`; others: the previous event's node) unless it is the first, the same node, or `disabled`; `stopped = blocked || STOPS.has(key)`. `mountFlowStage(container, flow, ui, trace, settings, { onToggle, onFrame, onArrive })` (line 73).

Layouts: `WIDE` viewBox 1020 x 410, node 166 x 56, label 15px; `TALL` 400 x 410, node 168 x 44 (124 for network), label 13px. Wide positions come from `flows.json` `nodes[].x`, `y - 20`. Tall positions are hard-coded per flow in `TALL_AT` (line 25), keyed by node id.

Drawing: an arrow marker in the scene's `defs` (id uses `svg.dataset.hatch`); per travelling step one faint `fl-track` (one per node pair) and one `fl-ink` path (`pathLength=1`, dash animated) plus a hidden measuring path and a dot group (`fl-dot`, halo and core). Nodes: rounded rect (model kind rx 10, others pill), label, and for nodes in `flow.bindings` a state line (from `control_states` or the option label), class `is-operable`, `data-control=<setting>`, `role=button`, `tabindex=0`, `aria-label "<node>. <control label>: <state>. <ui.live.toggle>"`, `aria-pressed` for boolean settings. Click or Enter/Space calls `onToggle(setting, next value)` (booleans flip; options cycle). A status text under each node.

Timing: `TRAVEL = [0.08, 0.7]`; edge i ink and dot follow `ease(span(t - i, 0.08, 0.7))`. A node counts as reached at `t >= i + 0.7` for travelling steps, `i + 0.3` otherwise. A node shows the latest event that reached it: classes `is-pending`, `is-active` (the latest overall), `is-stopped`, `is-retained`; status words from `ui.status` (`sent`/`blocked`/`disabled` for public, `retained`, `stopped`). `aria-label`: `"<flow.label>. <title of latest reached message>"`. `dispose()` disconnects the ResizeObserver and calls the clock's dispose.

### 6.4 `assets/js/flows.js` (controller)
State: `flow`, `settings`, `trace`, `player`, `experimentIndex`, `previous` (outcome before the last change).
- `selectFlow(id, updateHash)` (181): picks the flow (unknown id → first), `settings = {...experiments[0].settings}`, `previous = null`, tab `aria-selected`/`tabIndex`, panel `aria-labelledby`, stage `aria-label = flow.label`, intro/principle/source, footer link `resolveSiteLink(flow.module_link)` with text "Go deeper: <label>", then `experiments()`, `controls()`, `rebuild()`, and `history.replaceState` to `#<id>`.
- `rebuild(startAt = 0)` (59): new trace, `player?.destroy()`, new `runStagePlayer` with `caption: "<title> <text>"`, `status(k)` also writes the message `evidence` (newlines joined by " · ") into `flow-evidence`, `rate: 0.55`, `startAt`; then `scenario()` and `comparison()`.
- `controls()` (82): one field per `flow.defaults` entry: a `select` (options) or a checkbox; id `setting-<flow>-<control>`, `data-setting`.
- `changeSetting(id, value)` (146): stores `previous`, remembers a focused diagram gate, sets the value, syncs the panel input, `rebuild(firstChange(old, new))` (first index where node or key differ), restores focus to the gate.
- `experiments()` (160): `button.flow-experiment` per situation with `aria-pressed`; click loads its settings, `flow-brief = prompt`, rebuilds.
- `comparison()` (123): one card ("Live outcome") or two ("Before", "After"); title from `flow.outcomes[key]` or the message title; evidence from the message, or for network "Retained content: <labels>. <extraTraffic evidence>". Note text `ui.live.unchanged` when the outcome fingerprints are JSON-equal, else `changed`; `initial` when there is no previous.
- `scenario()` (47): heading, text, "Predict before you play: <predict>", facts whose values are the current setting labels.
- Tabs keyboard (212): ArrowLeft/Right wrap, Home, End; selection follows focus.
- `flow-reset` → `selectFlow(current)`. `flow-watch` scrolls to the stage (smooth unless reduced motion) and rebuilds from event 0. `hashchange` selects the hashed lens.

Shared functions used: `fillTakeaways`, `initPage`, `loadContent`, `resolveSiteLink`, `showLoadError`; `runStagePlayer` (with `startAt` and `destroy`); `el`, `text`, `createScene`, `setSceneInteractive`; `createClock`. It does not call `initSection` (the concept goes to `#flow-concept`).

### 6.5 Content `content/flows.json`
Top: `id`, `concept`, `module_link`, `source_note`, `flows[3]`, `ui`, `takeaways`.

Per flow:
| Key | Type |
|---|---|
| `id` | `permissions` | `verification` | `network` (this order) |
| `label`, `concept`, `intro`, `predict`, `module_link`, `source_note` | string |
| `scenario` | `{heading, text, facts:[{label, setting}] x3}` (fact value is the live setting label) |
| `defaults[]` | `{id, label, default, options?:[{value,label}]}`; boolean `default` for toggles |
| `nodes[]` | `{id, kind: model|component, x, y, label}` (wide geometry) |
| `bindings` | `{node id: setting id}` |
| `control_states` | `{setting: {"true": label, "false": label}}` (boolean settings) |
| `experiments[]` | at least 2 `{title, prompt, settings: every setting}` |
| `messages` | `{trace key: {title, text, evidence}}` (evidence may contain `\n`) |
| `outcomes` | network only: `{internal, public, blocked}` titles |

Settings and nodes:
- permissions: settings `request (edit|tests|network), hook, deny, ask, allow, approve (yes|no), sandbox`; nodes `request, hook, deny, ask, allow, approval, execution, result, return`; bindings hook→hook, deny→deny, ask→ask, allow→allow, approval→approve, execution→sandbox. Experiments "Approval is not access", "Who wins this argument?".
- verification: settings `change (fix|weaken), diff, mutation`; nodes `baseline, red, edit, green, diff, mutation, verdict, return`; bindings edit→change, diff→diff, mutation→mutation. Experiments "The green-test illusion", "What would convince you?".
- network: settings `internal, nonessential, egress, gateway, endpoint, transcript, telemetry`; nodes `files, context, gateway, endpoint, transcript, telemetry, public, usage`; bindings context→internal, gateway, endpoint, transcript, telemetry, public→egress. Experiments "Inside is still somewhere", "No response. Still a record.".

`ui`: `settings`, `prediction`, `status{...}`, `live{on, off, before, after, unchanged, changed, initial, state, copies, none, toggle, ...}`, `stage{situations, controls, legend_moving, legend_stopped, legend_click}` plus several unused keys (section 15).

Excerpt: `"sandbox_block": {"title": "Allowed to run, unable to connect.", "text": "The shell command starts inside the network-isolated sandbox. ...", "evidence": "shell: started\nnetwork: blocked by sandbox"}`.

### 6.6 CSS
`.flow-*` (site.css 960-1006: workbench grid, experiment buttons, comparison cards; 1696-1731: stage, evidence line hidden under 760px, setup panel) and `.fl-*` (1699-1722: track, ink, dot, node states, `.is-operable:focus-visible` focus stroke). Workbench stacks under 900px.

### 6.7 `check_flows` (check.py:567)
Flow ids in order; required keys per flow; scenario facts name known settings; `defaults` ids exactly the setting set; select defaults among option values, unique values; toggle defaults boolean; node ids exactly the node set; node keys `id,label,x,y,kind` with `82 <= x <= 938`, `40 <= y <= 365`; bindings map known node to known setting; at least 2 experiments, each naming every setting with valid values; every message has `title, text, evidence`.

### 6.8 Tests
`node harness-site/tools/test_flows.mjs` (from repo root). Enumerates every combination of `defaults` (permissions 3x2x2x2x2x2x2 = 192, verification 8, network 128; total 328, printed). For each: trace length > 1; every node known and every key has a message; repeatable; outcome in range and labelled; `copies` equals retained nodes; bound boolean settings have control-state labels. Permissions: ends at `return`; execution visited exactly when executed or sandbox-blocked; hook blocks edit before deny/approval/execution; deny blocks before ask/allow/approval/execution; approval visited iff `ask || !allow`; allow visited iff not ask; execution iff permitted; `sandbox_block` iff network request with sandbox. Verification: `green` always present; verdict rule as above; mutation key matches change when on. Network: gateway and endpoint visited iff internal; retained copies match settings; public model key when external; nonessential keys; retained events are never blocked or disabled. Run result on this checkout: `PASS: 328 flow configurations`.

`test_flow_animation.cjs`: Playwright, `CHROMIUM_PATH` optional, URL argument default `http://127.0.0.1:8000/harness-site/sections/flows.html`. It targets `#trace-scene`, `.flow-packet`, `#trace-play`, `#flow-playhead`, none of which exist in the current page (they predate the v2.16 stage). It will fail as written. See section 15.

### 6.9 Quiz ids
`flows-deny`, `flows-green`, `flows-mutation`, `flows-retention`. Review uses `flows-retention`.

---

## 7. Lesson 11: Prompts across models (`prompt-lab`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 11; `PROMPT_LAB_SPEC.md` section 14 (charts, honesty rules, as built). BUILD_SPEC section 6 has no subsection for this page (`BUILD_SPEC.md:52` points to PROMPT_LAB_SPEC). Course link: `../prompt-lab/README.md` ("Go deeper: the Prompt Lab").

### 7.1 Page `sections/prompt-lab.html`
Ids: `synthetic-banner` (`p.lab-banner[role=note]`, hidden), scenario ids, stage `walk-status`, `walk-caption`, `walk-motion`, `walk-scene`, legend spans `walk-legend-one_shot`, `walk-legend-harness`, `walk-play`, `walk-prev`, `walk-next`, `walk-seek`; task filter `task-label`, `task-choices` (role group). Seven chart blocks, each `<key>-title`, `<key>-intro`, a `p.chart-scope[data-scope]`, and: `sensitivity-scene`, `sensitivity-legend`, `sensitivity-table` (in `details.lab-numbers`); `grid-scene`, `grid-readout`; `harness-scene`, `harness-legend`, `harness-readouts`, `harness-table`; `tokens-model`, `tokens-variant` (button groups), `harness_tokens-scene`, `harness_tokens-legend`, `harness_tokens-readout`; `per_correct-scene`, `per_correct-table`; `judge-scene`, `judge-legend`, `judge-evidence` (aria-live); `predictions-table`. Plus `source-note`, takeaways, `#quiz[data-quiz=prompt-lab]`.

### 7.2 `assets/js/prompt-lab.js`
Module state: `state = {task, tokensModel, tokensVariant, judgeKey}`, `content`, `results`, `ladders` (family → models sorted by `generation`). Chart width `W = 1200`.

Helpers: `fmt` (rounded, en-US), `f2` (2 decimals or "-"), `mean`, `signed` (+/-0.00, no "-0.00"), `fill`, `niceMax` (1, 2, 2.5, 5, 10 x power of ten), `genStyle(model)` (0 oldest, 1 middle, 2 newest in family), `oneShotScores(model, variant)` (filtered by task), `harnessAgg(model, variant)` (runs-weighted means of `requests`, `failed_calls`, `tokens`, `chars`, `split.*`; a weighted value is null if any cell lacks it; `score` = mean of all scores; `hitLimit` summed), `marker` (circle, square, diamond by style), `scoreAxis`, `htmlTable` (`table.grid.lab-table`, first cell `th[scope=row]`), `choiceButtons` (aria-pressed buttons), `swatch`.

Charts (each sets the scene's text alternative with `setSceneLabel` or `aria-label`):
| Function | Line | Draws |
|---|---|---|
| `renderSensitivity` | 160 | One panel per family; x = one-shot variants; per model: run dots (jittered, r 2.6), mean line and markers by generation style; legend by generation (`content.generations[style]`) and per model; numbers table |
| `renderGrid` | 230 | Per model a 2x2 grid `[[terse, technique],[informed, full]]` shaded by mean score (`fill-opacity 0.08 + 0.84 s`); effects: technique = mean(technique, full) - mean(terse, informed); information = mean(informed, full) - mean(terse, technique) |
| `renderHarness` | 278 | Models with harness data; top: score bar per harness variant, letter code under it (`harness_codes`), `hit/runs` above when any session hit the limit; bottom: cost relative to `h-full` on the same model, in tokens if every cell has tokens else characters; readout cards for newest-generation models using `charts.harness.readout` with `{gap, full, cost, private}`; table |
| `renderHarnessTokens` | 368 | Model and prompt button groups (defaults: last model with harness data, `h-full`); `drawBlocks` of parts `fixed→tools`, `conversation→user`, `tool_results→result`, `output→model`, `reasoning→summary` roles; one block = `max(1, niceMax(total/560))` tokens; 80 blocks per row; readout `{per_block, fixed_share, requests, reasoning}` |
| `renderPerCorrect` | 418 | Per model two bars (one-shot, harness) of `chars_per_correct`; "none" text when null; table includes `tokens_per_correct` |
| `renderJudge` | 459 | Scatter (check x, judge y, 0 to 1, pad 28) with lenient (top-left) and harsh (bottom-right) regions from `results.judge.rule {high, low}`; identical score pairs grouped into one bubble with a count; disagreements are diamonds with `role=button`, `tabindex=0`, `aria-pressed`, Enter/Space; selecting shows up to 3 runs' evidence tables (criterion, score 1 to 5, quote, reason) |
| `renderPredictions` | 576 | Table: id, `predictions_text[id]`, `outcomes[outcome]`, rule, n |
| `initWalkthrough` | 587 | Stage player (`rate 0.4`, caption from `stage.plan.steps[k].caption`), scenario with `{tasks}`, `{models}` |
| `renderTaskFilter` | 620 | "All tasks" plus one button per task; changing it re-renders `PER_TASK = [renderSensitivity, renderGrid, renderHarness, renderHarnessTokens, renderJudge]` and clears `judgeKey` |
| `main` | 633 | Loads both files; scope line `scope` with `{date: created, tasks: count}` on every `[data-scope]` (per-correct gets ` · scope_note` too); banner when `results.synthetic`; chart titles and intros from `content.charts` |

Per-correct and predictions are not filtered by task. Shared functions used: `initPage`, `initSection`, `loadContent`, `showLoadError`; `el`, `text`, `createScene`, `setSceneLabel`, `setSceneInteractive`, `drawBlocks`, `legendSwatch`; `runStagePlayer`.

### 7.3 `assets/js/prompt-lab-stage.js`
- `pickModels(results)` (53): the oldest and newest of the family with most generations (falls back to all models by generation when no family has 2).
- `buildPlan(results, content)` (68): keeps `content.stage.steps` whose variant is in `results[mode].variants`; per step `scores` (mean over all tasks per shown model), `cost` for harness steps with a `baseline` (runs-weighted tokens on the newest model divided by the baseline's), `label` (`content.variants`), `caption` = step `text` with `{scores}` ("<model> <score>; ..."), `{cost}` (1 decimal), `{newest}`. Returns `{models, steps, end}`.
- `mountPromptLabStage(container, results, content, callbacks)` (109).

Layouts: wide 1200 x 520 (card x40 y50 w330 h400 on the left; rows x450 w710 from y60 to 468); tall 400 x 600 (card x12 y6 w376 h178 on top; rows x16 w368 from y200 to 566). One bar row per shown model; one bar slot per step; an extra `groupGap` (34 wide, 14 tall) where the mode changes; group labels under the last row.

Step model (7 steps with committed data): `one_shot` terse, technique, informed, full; `harness` h-full, h-discoverable-gap (baseline h-full), h-private-gap (baseline h-full). Within step k: the card for k cross-fades in (p 0.06 to 0.2), the previous fades out (0 to 0.12); a dot travels from the card to each bar's foot (p 0.24 to 0.56); bar k grows with `scaleY` (0.56 to 0.86); its value fades in (0.8 to 0.94). Earlier bars stay at opacity 0.55, values 0.75. `aria-label`: "<prompt label>. <mode>. <caption when p >= 0.86>".

Committed values (mock-old, mock-new): terse 0.16/1.00, technique 0.16/1.00, informed 1.00/1.00, full 1.00/1.00, h-full 1.00/1.00, h-discoverable-gap 0.00/1.00 (cost 1.6x), h-private-gap 0.16/0.16.

### 7.4 Content `content/prompt-lab.json`
| Key | Type / meaning |
|---|---|
| `scope` | "Study of {date} · {tasks} tasks · not a benchmark" |
| `synthetic` | banner text, required when results are synthetic |
| `tasks_label`, `all_tasks` | filter labels |
| `variants` | variant id → label (must cover every variant in the results) |
| `harness_codes` | harness variant → distinct letter (A to D) |
| `generations` | 4 labels indexed by `genStyle` |
| `outcomes` | `supported, contradicted, mixed, not evaluated` labels |
| `predictions_text` | prediction id → sentence |
| `charts` | exactly `sensitivity, grid, harness, harness_tokens, per_correct, judge, predictions`, each `{title, intro, ...}`: grid `{readout, axes:{information[2], technique[2], technique_title, effects[2]}}`; harness `{readout, limit}`; harness_tokens `{parts{5}, readout, none}`; per_correct `{modes{one_shot, harness}, none, scope_note}`; judge `{kinds{lenient, harsh, agree}, prompt, summary, validation}` |
| `scenario` | `{heading, text, facts}` with `{tasks}`, `{models}` |
| `stage` | `{kicker, modes{one_shot, harness}, marks{one_shot[2], harness[2]}, included, left_out, groups{...}, score "{model} {score}", no_score, legend{one_shot, harness, dot}, steps:[{mode, variant, baseline?, marks:[bool,bool], text}]}` |

### 7.5 Content `content/prompt-lab-results.json` (generated)
| Key | Type | Source / use |
|---|---|---|
| `generated_by` | "tools/import_prompt_lab.py" | |
| `source` | file name of the study | "mock-study-2026-11-23.json" |
| `created` | date string | scope line |
| `profile` | string | "mock-study" (not used by the page) |
| `synthetic` | bool | banner |
| `note` | string | not used |
| `tasks` | sorted task ids | filter, scope count ("data-question", "refactor", "summarize", "write-tests") |
| `models[]` | `{id, display, family, generation}` | ladders |
| `judges` | `{primary, cross_check, cross_check_share}` | not used by the page |
| `one_shot` | `{variants[], cells:[{task, model, variant, scores[]}]}` | charts 1, 2, stage |
| `harness` | `{variants[], cells:[{task, model, variant, scores[], requests, hit_limit, runs, failed_calls, tokens, chars, split{fixed, conversation, tool_results, output, reasoning}}]}` | charts 3, 4, stage |
| `per_correct[]` | `{model, one_shot|harness: {runs, correct, tokens, chars, tokens_per_correct, chars_per_correct} or null}` | chart 5 |
| `judge` | `{rule{high:0.75, low:0.5}, points:[{id, task, model, variant, mode, check, judge, disagree: lenient|harsh|null, evidence?:[{criterion, score, quote, reason}]}], validation{sample, agreement_with_humans, agreement_with_checks}}` | chart 6 |
| `predictions[]` | `{id, outcome, rule, n}` | chart 7 |

Excerpt: `{"task": "data-question", "model": "mock-new", "variant": "h-discoverable-gap", "scores": [1.0], "requests": 6, "hit_limit": 0, "runs": 1, "failed_calls": 0, "tokens": 5597, "chars": 22412, "split": {"fixed": 2712, "conversation": 1083, "tool_results": 801, "output": 302, "reasoning": null}}`.

### 7.6 `tools/import_prompt_lab.py`
`python3 tools/import_prompt_lab.py [--results FILE] [--out PATH]`. Default input: the newest `prompt-lab/results/study-*.json` by sorted name (exits if none). Refuses only a file whose `format != 1`. Constants: `ONE_SHOT_ORDER`, `HARNESS_ORDER`, `HIGH 0.75`, `LOW 0.5`, `PASS 0.999` (a run is correct when `checks.score >= 0.999`), `QUOTE_CHARS 240`.

`build(doc, source)`: drops runs with `status == "error"`; models sorted by (family, generation); one-shot cells group by (task, model, variant) with scores rounded to 4 places (null scores dropped); harness cells add means (1 decimal) of `requests`, `session.tool_calls_failed`, `tokens.split.{fixed, conversation, tool_results}`, `tokens.output`, `tokens.reasoning`, `hit_limit` count of `status == "hit_limit"`, `tokens` mean of `total_tokens` (input + output + cache_read + cache_write; null if input or output missing), `chars` mean of `chars.sent + chars.received`; per_correct per model and mode (`tokens_total` null if any run lacks tokens); judge points for every run with both scores, `lenient` when judge >= 0.75 and check < 0.5, `harsh` when judge < 0.5 and check >= 0.75, evidence from `judge.criteria` truncated to 240 characters; `judge_validation` and `predictions` copied. Input fields read: `format, created, profile, synthetic, note, models, judges, judge_validation, predictions, runs[].{id, status, mode ("one-shot"|"harness"), task, model, variant, checks.score, tokens{...}, chars{sent, received}, requests, session.tool_calls_failed, judge{score, criteria[{id, score, quote, reason}]}}`. The full results format is `PROMPT_LAB_SPEC.md` section 12. Writes JSON with `indent=1`, `ensure_ascii=False`, trailing newline. Prints a one-line summary.

It does not check that the input is synthetic or free of instructor material (section 15).

### 7.7 CSS
`.lab-*` (site.css 1008-1050: banner, chart scope, generation colours `lab-gen-0/1/2` with dashed line for the oldest, grid cells, harness bar colours `lab-hbar-0..3`, limit text, mode bars, judge regions and bubbles, disagree focus ring) and `.pl-*` (1733-1755, stage: card, ticks, bars with `transform-origin: 50% 100%`, groups, trail). `#sensitivity-table, #harness-table, #per_correct-table, #predictions-table` scroll horizontally.

### 7.8 `check_prompt_lab` (check.py:632)
Every chart key present with `title` and `intro`, and no extra chart keys; every results cell names a known model and scores within 0..1; stage keys and step keys; step mode `one_shot|harness`; step `variant` and `baseline` have labels; every results variant has a label; every harness variant has a distinct letter; every prediction id has text and every outcome a label; `synthetic` text non-empty when the results are synthetic. The generic schema in `CONTENT_SCHEMAS` covers `prompt-lab-results.json` top-level types.

### 7.9 Quiz ids
`lab-technique`, `lab-private-gap`, `lab-per-correct`, `lab-judge`. Review uses `lab-private-gap`.

---

## 8. Lesson 12: Finding the right data (`discovery`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 12; `BUILD_SPEC.md` section 6.9 (full acceptance list); the challenge itself `docs/DATASET_DISCOVERY_SPEC.md`. Course link: `../prompt-lab/README.md`.

### 8.1 Page `sections/discovery.html`
Ids: `agent-banner` (required by `check_discovery`), `scope-note`, `[data-content=block-scale]`, scenario ids, stage `narrative-status`, `narrative-caption`, `narrative-motion`, `narrative-scene`, `narrative-legend`, `narrative-play`, `narrative-prev`, `narrative-next`, `narrative-seek`; received panel `received-heading`, `received-call`, `received-text` (`pre.wire`, `tabindex=0`), `received-size`; predict `predict-heading`, `predict-question`, `predict-choices`, `predict-reveal` (aria-live); sandbox `sandbox-intro`, `sandbox-controls`, `sandbox-question`, `sandbox-scene`, `sandbox-legend`, `sandbox-prev`, `sandbox-next`, `sandbox-first`, `sandbox-all`, `sandbox-status` (aria-live), panel `panel-design`, `panel-explain` (aria-live), `panel-outcome`, `panel-readouts`, `panel-calls-heading`, `panel-calls`, `panel-final-heading`, `panel-final` (`pre`, tabindex 0), `panel-expected`; `source-note`; `#quiz[data-quiz=discovery]`.

### 8.2 `assets/js/discovery-model.js` (pure)
| Export | Line | Signature / rule |
|---|---|---|
| `PARTS`, `PART_ROLE` | 12 | `["fixed","conversation","tool_results"]` → roles `system`, `model`, `result` |
| `designId({results, shows_notes, has_notes})` | 18 | `"<few|everything>-<shown|hidden>-<notes|none>"` |
| `sessionById(results, design, question)`, `sessionFor(results, settings, question)` | 22, 26 | lookup, null if absent |
| `outcomeKey(session)` | 30 | `session.outcome` |
| `budgetSegments(session, upto, tokensPerBlock)` | 44 | Blocks from running totals per part: `round(running/perBlock) - drawn`; returns `[{request, part, role, blocks}]` with blocks > 0 |
| `inputSoFar(session, upto)` | 60 | sum of `per_request[i].total` |
| `fill(template, vars)` | 65 | `{a_b.c}` placeholders; unknown names left in place |
| `placeholders(template)` | 70 | names used |
| `answerText(session, content, results)` | 78 | `content.outcomes[outcome]` with `{answer, limit, max_requests}` |
| `narrativeVars(results, content)` | 116 | `question, expected, right_dataset, trap_dataset, trap_why, datasets, limit, result_limit, tokens_per_block`, plus `<key>.<var>` for each narrative design key and `predict.<var>`; session vars `requests, input, results, result_share, largest, resends, answer, dataset, why, search_chars, removed, listed, first` (`first` = first `[1] <name>` in the first search excerpt) |
| `sandboxVars(results, session)` | 143 | `answer, expected, queried, right_dataset, trap_dataset, trap_why, why, requests, input, results_tokens, largest_chars, limit, datasets` |
| `compareKey(before, after, question)` | 169 | same design → `unchanged`; outcome changed → `now-<outcome>`; else `unchanged-limit` (limit), `unchanged-nothing-to-fix` (correct, no trap), `unchanged-notes-hidden` (trap, has_notes, not shows_notes), `unchanged-no-notes` (trap, shows_notes, not has_notes), else `unchanged` |
| `callsUpTo(session, upto)` | 181 | calls made by the first `upto` requests (via `per_request[].calls` counts) |
| `receivedSize(call, content, results)` | 187 | `received.size` or `size_cut` with `{chars, removed, listed, datasets}` |
| `callText(call)` | 198 | `tool(name: JSON, ...)` |
| `received(results, content, question, receive)` | 207 | panel `{heading, call, text, size}` for `null`, `{design, call}` or `{design, final: true}`; a final with empty `final_message` uses `answerText`; excerpts shorter than `result_chars` get `received.more` appended |

### 8.3 `assets/js/discovery-stage.js`
- `buildPlan(results, content)` (44): for each `narrative.designs` entry its session on `narrative.question` and `cumulative` running totals per part after each request; `counts[k][designKey]` from `steps[k].state.shown` (`"all"` → session request count). Returns `{designs, counts, end: steps.length, limit: limits.max_input_tokens}`.
- `mountDiscoveryStage(container, results, content, callbacks)` (68).

Layouts: wide 1200 x 600, column centres 220/600/980, vessel width 170, top 132, base 470, design label at y44, sub at y70, long texts; tall 400 x 580, centres 72/200/328, width 84, top 96, base 420, no sub, short texts (`limit_short`, `input_short`). The vessel height equals the session limit (60,000 tokens). Each column: vessel rect, three stacked part rects, dashed limit line at the top, baseline, a "ghost" rect for the request in flight, count and token lines, outcome text (`outcome_short`).

Step model: within step k, requests from `counts[k-1]` to `counts[k]` are sent between p 0.08 and 0.92 (`SEND`), linearly. Within one request the ghost (height = request total / limit) drops onto the pile for the first 0.55 (`DROP`) then merges. Outcome text shows when the session has finished; the limit line gets `is-hit` for a `limit` outcome; columns with no requests yet get `is-waiting`; the moving column `is-active`. `aria-label`: `scene.label` plus per design "<label>, <sub>: N of M requests, T tokens sent. <outcome>." The pile can rise above the vessel top when a session overshoots the limit (the naive design ends at 63,163 tokens).

Committed narrative (question `p2`): designs `naive` = `everything-shown-none`, `trap` = `few-shown-none`, `right` = `few-shown-notes`. Shown counts per step: (0,0,0), (2,0,0), (19,0,0), (19,2,0), (19,4,0), (19,4,2), (19,4,4). Step 3 plays at `rate 0.16`, others 0.4 (discovery.js:147).

### 8.4 `assets/js/discovery.js` (controller)
- `drawBudget(g, {...})` (40): sandbox pile, 40 blocks per row (`STEP = BLOCK.size + BLOCK.gap` from scene.js), limit line at `ceil(limitBlocks/perRow)` rows, text lines (requests, input, outcome sentences split at ". "); returns `{fresh, limitY, summary}`; new blocks fade in with `animate` (260 ms; scene.js jumps to the end with reduced motion).
- `initNarrative` (110): scenario (dt/dd appended directly to the `dl`), legend, `runStagePlayer`; `caption = fill(steps[k].text, vars)`; `status(k)` renders the received panel when k changes.
- `stepKeys(section, prev, next)` (152): ArrowLeft/Right on the sandbox section click Back/Next, ignored when focus is in a `PRE` or with modifier keys.
- `initPredict` (164): unscored buttons; reveal "You guessed: <label>. <reveal>".
- `initSandbox` (188): `SANDBOX = {width 780, height 150, perRow 40, baseline 116, left 10, textX 510}`. Four button groups (`role=group`, `aria-labelledby` a label span): question (labels by question `kind`), `results`, `shows_notes`, `has_notes`. Choosing a value: compare sentence (`sandbox.compare[compareKey]`, skipped for a question change) plus outcome explanation (`sandbox.explain[outcome]`), filled with `sandboxVars`; shows the whole session (`upto = requests`). Back/Next/Start over/Whole session step `upto` within 1..requests and disable at the ends. Panel: design label, outcome sentence, readouts (requests, input, results tokens, largest), tool calls so far (`callText`, size or cut text, "failed", a `details` with the excerpt), final message or the stop reason, `expected` line only for trap/wrong.
- `main` (355): loads both files; `scope_note`, `block_scale`; banner shown when `results.agent.kind === "mock"`.

Shared functions used: `initPage`, `initSection`, `loadContent`, `showLoadError`; `BLOCK`, `el`, `text`, `createScene`, `legendSwatch`, `animate`; `runStagePlayer`; `createClock`.

### 8.5 Content `content/discovery.json`
Keys (all required by `CONTENT_SCHEMAS`): `id, concept, module_link, source_note, tokens_per_block (250), block_scale, banner, scope_note, legend{fixed, conversation, tool_results}, scene{limit, requests, one_request, no_requests, input, running, label, sandbox_label, limit_short, input_short}, outcomes{correct, trap, wrong, limit}, outcome_short{same keys}, received{heading, final_heading, nothing_heading, nothing, more, size, size_cut}, narrative{question, designs:[{key, id, label, sub}] x3}, steps:[{text, state:{shown:{key: int|"all"}, receive: null|{design: key, call: int}|{design: key, final: true}}}] x7, predict{design, question, question_text, choices[3], reveal}, sandbox{intro, default{question, results, shows_notes, has_notes}, controls{question{label, kinds{straightforward, misleading, two-datasets}}, results{label, options}, shows_notes{...}, has_notes{...}}, status, readouts{outcome, requests, input, results, largest}, largest, calls_heading, no_calls, call_size, call_cut, call_failed, excerpt_label, final_heading, expected, explain{4 outcomes}, compare{9 keys}}, takeaways, scenario{heading, text, facts[3]}`.

Rule: no figure of 3 or more digits may appear in text (`check_discovery`); figures come through placeholders. Excerpt: `"outcomes": {"limit": "Stopped at {limit} input tokens. No answer.", ...}`, `"sandbox": {"default": {"question": "p2", "results": "few", "shows_notes": false, "has_notes": false}, ...}`.

### 8.6 Content `content/discovery-results.json` (generated)
| Key | Type | Notes |
|---|---|---|
| `generated_by`, `source`, `created` | string | "tools/import_discovery.py", "demo.json", "2026-12-01" |
| `agent` | `{kind: mock|model, display}` | banner when `mock` |
| `catalogue` | `{sha256, datasets: 200, synthetic: true}` | hash of `prompt-lab/discovery/synthetic/catalog.yaml` |
| `limits` | `{max_requests: 25, max_input_tokens: 60000, max_result_chars: 8000, max_query_rows: 50}` | |
| `questions[]` | `{id: p1..p3, kind, text, answer, datasets: [[names]], trap: {dataset, value, why} or null}` | no verification SQL |
| `designs[]` | 8 x `{id, results: few|everything, shows_notes, has_notes}` | |
| `sessions[]` | 24 x below, ordered design-major | |

Session: `design, question, outcome (correct|trap|wrong|limit), why, answer (null for limit), declared, queried[], final_message, limit_hit (e.g. "60000 input tokens" or null), requests, input_tokens, output_tokens, tokens_basis (reported|estimated), split{fixed, conversation, tool_results}, largest_result_chars, per_request:[{fixed, conversation, tool_results, total, output, calls:[tool names]}], calls:[{tool, input{}, result_chars, failed, cut, removed_chars|null, results_listed|null, excerpt (<= 320 chars)}]`.

Committed outcomes: `few-*` designs correct on p1; `few-shown-notes` correct on all three; other `few-*` designs fall into the trap on p2 and p3; every `everything-*` design stops at the limit. Excerpt (`few-shown-none`, p2): outcome `trap`, answer 125, queried `["orders_export_full"]`, 4 requests, 2,254 input tokens; (`everything-shown-none`, p2): `limit`, 19 requests, 63,163 tokens, first search 8,000 characters, cut, 14,775 removed, 70 datasets listed.

### 8.7 `tools/import_discovery.py`
`python3 harness-site/tools/import_discovery.py --results FILE [--out PATH]` (input required). Produced by `cd prompt-lab && python -m promptlab.discovery.demo OUT.json`. Constants: `EXCERPT_CHARS 320`, `PRACTICE_PREFIX "p"`, `CUT_RE` (`[cut: N more characters were removed`), `LISTED_RE` (`^[n] name` lines).

`convert(results, catalogue_sha, source)` raises `ValueError` (printed, exit 1, nothing written) when: `kind != "discovery-demo"`; `catalogue.sha256` differs from the SHA-256 of the committed `catalog.yaml`; any question id or session question does not start with `p` (held-back); the sessions are not exactly one per (design, question). Per session (`_session`): outcome `limit` if `status == "hit_limit"`, else from `check_details` (`correct`, `trap`, else `wrong`); per request parts from `split` with conversation = reported input - fixed - tool_results, falling back to the estimated sum (`tokens_basis: "estimated"`) if any reported total is missing or conversation would be negative; calls from `call_log` paired with tool result texts from `messages`; cut and removed counts from the engine's cut note. `_plain` turns 114.0 into 114. Output order: designs x questions.

### 8.8 CSS
`.discovery-*` (site.css 1052-1070: received panel, fixed-height excerpt 6.6em, two-column controls, calls list, final message) and `.dv-*` (1642-1654: vessel, parts, dashed limit, `is-hit`, ghost, waiting columns, outcome colours).

### 8.9 `check_discovery_results` (688) and `check_discovery` (780)
Results: catalogue hash matches the committed file (warning if the file is absent); `catalogue.synthetic` true; `agent.kind` in `mock|model`; question ids start with `p`; design ids unique with typed keys; each session has `DISCOVERY_SESSION_KEYS`; known design and question; outcome known; limit sessions have no answer and do name `limit_hit`; a correct session queried an acceptable dataset set (case-insensitive); per request parts are non-negative integers summing to `total`; `requests` equals the list length; `input_tokens` and `split` are sums of requests; `largest_result_chars` is the largest call; no call over `max_result_chars`; exactly one session per pair.

Text: no 3+ digit numbers in any string except `tokens_per_block`; legend, outcomes present; `outcomes.limit` contains `{limit}`; narrative designs keyed; sandbox `explain` and `compare` have exactly the known keys; every `unchanged*` sentence contains "did not change"; control labels; predict has 2+ choices and a reveal; every placeholder is in `DISCOVERY_VARS` or `<key>.<DISCOVERY_SESSION_VARS>`; `discovery.html` has `id="agent-banner"`; banner text when the agent is mock; narrative question recorded; sandbox options equal the recorded design values; question kinds labelled; sandbox default and predict are recorded sessions; each narrative design has a session; each step's `shown` covers every key with a count within the session; each `receive` names a known design and a recorded call.

### 8.10 Tests
`node harness-site/tools/test_discovery.mjs`: 24 settings x question combinations each find one session; block totals within half a block of the split; stepping only adds blocks; answer text never empty and contains 60,000 for limit sessions; every narrative placeholder resolves; steps name recorded requests and calls; the signature moment (naive limit, trap trap, right correct; trap < right < naive tokens; naive above the limit; the right dataset absent from design two's first search excerpt; notes present for design three; `callText` exact for design two; `trap.first == trap_dataset`); the predict session is a trap with the right dataset found but no notes shown; all 8 x 8 x 3 = 192 sandbox changes have an explanation with the expected key; every compare key except `now-wrong` is used. Output on this checkout: "192 setting changes explained; 24 sessions and 7 narrative steps passed".

Prompt Lab side: `prompt-lab/tests/test_discovery_demo.py` regenerates the demo, runs the importer and `check.py`, and fails when the committed content has drifted; it also tests the import refusals (another catalogue, held-back questions, other kinds of file). Ran here with the provided venv: passed.

### 8.11 Quiz ids
`disc-list-everything`, `disc-cheap-wrong`, `disc-notes-hidden`, `disc-wrong-dataset`. Review uses `disc-cheap-wrong`.

---

## 9. Lesson 13: Checking the answer (`verify`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 13; `BUILD_SPEC.md` section 6.10; the challenge `docs/VERIFICATION_CHALLENGE_SPEC.md`. Course link: `../prompt-lab/README.md`.

### 9.1 Page `sections/verify.html`
Ids: `reviewer-banner` (required by `check_verify`), `scope-note`, scenario ids, stage `narrative-status`, `narrative-caption`, `narrative-motion`, `narrative-scene`, `narrative-play`, `narrative-prev`, `narrative-next`, `narrative-seek` (static legend: `.vf-dot`, `.vf-bar-reported`, `.vf-bar-corrected`); full report `full-heading`, `narrative-report` (role group), `narrative-truth`, `narrative-rows`; predict ids as discovery; sandbox `sandbox-intro`, `presets-label`, `sandbox-presets`, `sandbox-checks`, `panel-explain` (aria-live), `panel-readouts`, `panel-budget`, `.verify-table-wrap[tabindex=0][role=region]` with `sandbox-table`, detail `sandbox-detail`, `detail-heading`, `detail-report`, `detail-truth`, `detail-checks-heading`, `detail-rows`; `source-note`; `#quiz[data-quiz=verify]`.

### 9.2 `assets/js/verify-model.js` (pure)
| Export | Line | Rule |
|---|---|---|
| `fill(template, vars)` | 12 | placeholders `[a-z0-9_.-]+`; unknown left in place |
| `fmt(n)` | 16 | integers with en-US separators; other values as strings |
| `outcome(results, reportId, checkId)` | 19 | the recorded check result |
| `verdicts(results, enabled)` | 27 | per report: `flagged` = any enabled check has a `finding`; `result` = `alarm|pass` for right reports, `catch|miss` for wrong; `correct` for catch or pass; `by` = flagging checks; `named` = wrong report and a finding's kind equals the report's fault |
| `score(results, enabled)` | 42 | `{reports, correct, catches, wrong_reports, false_alarms, right_reports, named_fault, queries_per_report (2 dp), model_tokens_per_report (1 dp)}`; costs are sums over enabled checks divided by report count |
| `changes(results, before, after)` | 64 | report ids `caught`, `lost`, `alarmed`, `cleared` |
| `compareKeys(results, before, after)` | 78 | non-empty change lists in order caught, alarmed, lost, cleared; else `nothing-dearer`, `nothing-cheaper` or `nothing` from the cost figures |
| `textVars(results, reportId?)` | 92 | `reports, wrong, right, checks, budget_queries`, `<verifier>.<correct|catches|false_alarms|queries_per_report|model_tokens_per_report>`, and for a report `id, question, value, correct_value, datasets, note` |

Checks are independent: a verifier's verdict is the union of its checks' findings and its cost is the sum (BUILD_SPEC 6.10 "Data").

### 9.3 `assets/js/verify-stage.js`
- `RETURNS_NUMBER = {check_number_matches, check_join_fan_out}` (63): lanes that carry a number back (corrected value when flagged, else the reported value).
- `buildPlan(results, content)` (70): views = one per report named in steps (lanes = every check the narrative puts on it, in order of first appearance, with `flagged`, `queries` = `used.length`, `returned`), plus a `summary` view; `steps[k] = {view, rows, truth, bars}`; `summary` rows = `content.summary.rows` joined with `results.verifiers[verifier]`.
- `mountVerifyStage(container, results, content, callbacks)` (98).

Layouts: wide 1200 x 560: report card x50 y40 w410 h470 (question wrapped at 44 chars, reported number 50px at y274, two bars at y306 with label width 118 and max bar 170, truth at y420); lanes x520 w400 h84 from y96, gap 26; data box x1010 y180 150 x 150; summary rows from (300,170), gap 86, squares from x650 size 30. Tall 400 x 600: card on top (x12 y8 w376 h236), lanes below from y276 (h56), data box at the bottom (x130 y524 w140 h58), summary stacked.

Step model (`laneProgress`, 206): within a step, each newly added lane gets an equal slice of p from 0.04 (0.22 when the view just changed) to 0.96. Inside its slice q: lane fades in 0 to 0.14; probe out 0.18 to 0.5 (to the report for a reading check with zero queries, to the data box otherwise); back 0.56 to 0.8 carrying the number; verdict chip 0.84 to 0.96; sub line "Queries run: N[, returned V]". Views cross-fade (out 0 to 0.12, in 0.1 to 0.26). Truth fades 0.86 to 1; bars grow (`scaleX`) 0.8 to 1; the reported number is struck through (`is-wrong`) once the truth shows on a wrong report. The summary fills one row of squares per 0.22 of p from 0.26, green (`is-correct`) for the first `correct` squares. `aria-label`: report, number, each finished verifier's verdict, truth sentence at rest; or the summary sentence.

Committed steps: 1 r01 no lanes; 2 r01 + model review; 3 + number matches; 4 + join fan-out, truth and bars; 5 r05 flag-every-join and join fan-out, truth; 6 summary (reading 3 of 6, flag every join 3 of 6, reference seven 6 of 6). `rate 0.3`.

### 9.4 `assets/js/verify.js` (controller)
- `renderReport(box, report, content)` (30): `dl.verify-fields` with question, datasets, SQL, value, write-up.
- `truthText` (44): right → `truth.right + note`; wrong → `truth.wrong` with `{fault, correct_value}` + note.
- `renderRows(list, ..., checks, {queries})` (50): one `li.verify-row.is-flag|is-pass` per check with title, verdict chip, `flag` text (with `{evidence}`) or `pass` text; with `queries` a `details` listing each SQL (" ..." if cut) or `sandbox.no_queries`.
- `initNarrative` (78): scenario from report of step 1; `caption = fill(step.text, textVars(results, step.report))`; `status(k)` re-renders the full report, truth (when `state.truth`) and rows for the step.
- `initPredict` (117): as discovery.
- `initSandbox` (137): `enabled` starts as `sandbox.default`; presets set a named verifier's checks; one `fieldset.verify-group` per `content.groups` with a checkbox per check and its cost (`cost_tokens` if model tokens > 0, `cost_queries` if queries > 0, else `cost_none`); `change(next)` keeps the canonical check order, re-renders table, detail and readouts, and writes compare sentences (`{ids}`) plus `sandbox.first` with `{correct}`. Table columns report (button `verify-open` with `aria-label` from `open_label`, `aria-pressed`, focus restored after redraw), value, verdict, truth, result, flagged by; rows classed `is-<result>`. Readouts: correct, catches, alarms, named, queries, tokens (with `sandbox.of`). Detail: the opened report, its truth, and every enabled check's row with its queries, or `detail_none`.
- `main` (279): banner when `results.reviewer.kind === "mock"`.

Shared functions used: `initPage`, `initSection`, `loadContent`, `showLoadError`; `runStagePlayer`; `el`, `text`, `createScene`; `createClock`.

### 9.5 Content `content/verify.json`
Keys: `id, concept, module_link, source_note, banner, scope_note, faults{join-fan-out, number-mismatch, duplicate-rows}, truth{right, wrong}, report{question, sql, value, writeup, datasets}, checks{<check id>: {title, does, pass, flag}} x10, groups{runs, reads, blunt}, verdict{flag, pass}, results{catch, miss, alarm, pass}, bars{label, reported, corrected}, summary{label, of, rows:[{verifier, label}] x3}, steps:[{text, state:{report, rows[], truth, bars?, summary?}}] x6, predict{question_text, choices[3], reveal}, sandbox{intro, default[check ids], presets:[{label, verifier}] x4, presets_label, cost_queries, cost_tokens, cost_none, readouts{correct, catches, alarms, named, queries, tokens}, of, budget, table{caption, report, value, verdict, truth, result, by, open, open_label, right, wrong}, detail_heading, detail_checks, detail_none, queries_label, no_queries, first, compare{caught, alarmed, lost, cleared, nothing-dearer, nothing-cheaper, nothing}}, takeaways, scenario{heading, text, facts[3]}, stage{report, number, data, data_sub, queries, returned, full_heading}`.

Excerpt: `"sandbox": {"default": ["check_model_review"], "presets": [{"label": "No checks", "verifier": "nothing"}, {"label": "A model reads it", "verifier": "reading"}, {"label": "The seven that query", "verifier": "reference"}, {"label": "All ten", "verifier": "everything"}], ...}`.

### 9.6 Content `content/verify-results.json` (generated)
| Key | Type | Notes |
|---|---|---|
| `generated_by`, `source`, `created` | string | "tools/import_verify.py", "vdemo.json", "2026-12-09" |
| `reviewer` | `{kind: mock|model}` | |
| `pack` | `{sha256, synthetic: true, reports: 6}` | hash of `practice.yaml` bytes then `practice-key.yaml` bytes |
| `budget` | `{queries: 20, model_calls: 3}` | `{budget_queries}` |
| `reports[]` | `{id, question, datasets[], sql, value, writeup, right, fault|null, correct_value, note}` | six practice reports r01 to r06 (three wrong: join-fan-out, number-mismatch, duplicate-rows) |
| `checks[]` | `{id, group: runs|reads|blunt}` | 7 runs, 1 reads (`check_model_review`), 2 blunt (`check_flags_every_join`, `check_flags_every_count`) |
| `results[]` | `{id, checks:[{check, finding: {kind, evidence}|null, queries, model_input_tokens, used:[{tool, sql (<= 600 chars), cut, ok}]}]}` | one per report, checks in canonical order |
| `verifiers` | `{name: {checks[], reports, correct, catches, wrong_reports, false_alarms, right_reports, named_fault, queries_per_report, model_tokens_per_report}}` | `reading, every-join, every-count, nothing, reference, everything` |

Committed engine scores: reference 6 correct, 5.83 queries per report; reading 3, 174.5 model tokens per report; everything 3; every-join 3; every-count 2; nothing 3.

### 9.7 `tools/import_verify.py`
`python3 harness-site/tools/import_verify.py --results FILE [--out PATH]`, produced by `cd prompt-lab && python -m promptlab.verify.demo OUT.json`. Constants: `SQL_CHARS 600`, `ID_RE` (`^- id: X` lines read without a YAML library), `GROUPS`, `SCORE_KEYS`. `pack_sha256()` hashes `practice.yaml` then `practice-key.yaml`. It reads report ids from `practice.yaml` and `heldback.yaml` (ids only) to refuse. `convert` raises `ValueError` when: `kind != "verify-demo"`; pack hash differs; any report id in `reports` or `results` is held back, or the set is not exactly the practice ids; a check group is unknown or a check repeats; a report's checks are not every check once in order; a verifier names an unrecorded check. Drops `used` entries whose tool is `ask`. Writes the shape above.

### 9.8 CSS
`.verify-*` (site.css 1072-1112: report fields, rows with a double left border when flagged, chips, check groups, table with underline-double for miss and false alarm) and `.vf-*` (1668-1693: card, data box, struck number, bars `transform-origin: 0 50%`, chips, probe dot, squares). `.verify-bar-*` and `.verify-square` rules exist but nothing uses those classes.

### 9.9 `check_verify_results` (898) and `check_verify` (960)
Results: pack hash equals SHA-256 of practice + key bytes; no held-back id appears; warning if the pack is absent; `pack.synthetic` true; reviewer kind known; report keys; a fault exactly when wrong; check ids unique with known groups; results in report order with every check once in order; each outcome has `check, queries, model_input_tokens, used`; a finding has kind and evidence; `len(used) == queries`; every verifier's `correct, catches, false_alarms, queries_per_report, model_tokens_per_report` equals `verify_score` (881) recomputed from outcomes (`named_fault` is not compared here).

Text: every compare key; verdict/results/truth/groups texts; predict choices and reveal; `verify.html` has `id="reviewer-banner"`; banner text when mock; text for every recorded check and fault; placeholders within `VERIFY_VARS` or `<verifier>.<score key>`; steps name recorded reports and checks; `bars` only on a `join-fan-out` report; summary rows and presets name recorded verifiers; default names recorded checks.

### 9.10 Tests
`node harness-site/tools/test_verify.mjs`: the page's `score` equals every named verifier's nine recorded figures; for all 1,024 subsets of the ten checks, correct = catches + (right - alarms), flagged count consistent, every one-check change yields at least one compare key with a fully filled sentence, switching on never removes flags and switching off never adds; the narrative's claims about r01 and r05; three specific `compareKeys` results; every string in `verify.json` fills with no placeholder left. Output here: "verify model: 10460 cases passed". Prompt Lab side: `prompt-lab/tests/test_verify_demo.py` (drift, refusals, nothing written on refusal, generated content passes `check.py`, each check rule catches its problem). Ran here: passed.

### 9.11 Quiz ids
`verify-reading`, `verify-rerun`, `verify-differential`, `verify-balanced`. Review uses `verify-rerun`.

---

## 10. Lesson 14: Final review (`review`)

Intent: `SITE_REBUILD_BRIEF.md` section 9 item 14; `BUILD_SPEC.md` section 6.6. Course link: `../course/README.md`.

Page `sections/review.html`: `[data-content=concept]`, `#quiz[data-quiz=review]` (heading "Mixed review"), takeaways section, module link. No lesson module: an inline module script calls `initPage()` and `initSection("quizzes", (data) => data.review)`, so concept, module link and takeaways come from `quizzes.json.review`. `quiz.js` `pickQuestions(data, "review")` (quiz.js:26) maps `review.question_ids` to questions in that order.

`content/quizzes.json`: `review {concept, module_link, question_ids[15], takeaways{title, points}}`; `questions[] {id, section, prompt, choices[], answer (0-based), explanation}`. Review ids: `review-choose`, `anatomy-who-ran-rm`, `loop-resend`, `context-fixed-cost`, `tokens-total-vs-final`, `ext-formatter`, `inside-subagent-return`, `sub-detail-gone`, `guard-rule-text`, `storage-clear-not-enough`, `review-rm-build`, `lab-private-gap`, `disc-cheap-wrong`, `verify-rerun`, `flows-retention`. Section-`review` questions: `review-choose`, `review-rm-build`.

`check_quizzes` (check.py:1019): review keys and takeaways; question keys; 2+ distinct non-empty choices; answer in range; the correct choice may be the longest in at most half of all questions; unique ids; known sections; 3 to 4 questions for every section except `review`; review ids known; the review set draws at least one question from every section.

---

## 11. Data formats summary (inputs the import tools need)

| Tool | Input | Required input keys |
|---|---|---|
| `import_prompt_lab.py` | Prompt Lab results file, `format: 1` (PROMPT_LAB_SPEC section 12) | listed in 7.6 |
| `import_discovery.py` | `kind: "discovery-demo"` | `created, agent{kind, display}, catalogue{sha256, datasets}, limits, questions[{id, kind, text, answer, datasets, traps[{dataset, value, why}]}], designs[{id, results, shows_notes, has_notes}], sessions[{design, question, status, check_details{correct, trap, why, answer, declared, queried}, session{per_request[{input, output, split{fixed, conversation, tool_results}, tool_calls}], messages, call_log[{tool, input, result_chars, failed}], final_message, limits{hit}}}]` |
| `import_verify.py` | `kind: "verify-demo"` | `created, reviewer{kind}, pack{sha256}, budget, reports[{id, question, datasets, sql, value, writeup, right, fault, correct_value, note}], checks[{id, group}], results[{id, checks[{check, finding, queries, model_input_tokens, used[{tool, sql, ok}]}]}], verifiers{name: {checks, <SCORE_KEYS>}}` |

All three write `indent=1`, UTF-8, trailing newline, and print one summary line. All are standard library only.

---

## 12. Configuration

No environment variables at page time. The site reads only `content/*.json` via `loadContent`. Import tools resolve paths from their own location (`SITE_ROOT = tools/..`): `prompt-lab/results/` (prompt-lab), `prompt-lab/discovery/synthetic/catalog.yaml` (discovery), `prompt-lab/verify/synthetic/{practice,practice-key,heldback}.yaml` (verify). `--out` overrides the output path. `test_flow_animation.cjs` reads `CHROMIUM_PATH` and an optional URL argument.

Constants worth knowing: layout switch 620 px (all stages); `tokens_per_block` 250 (discovery content); session limit 60,000 tokens, result cap 8,000 characters, 25 requests (engine limits, recorded); judge rule 0.75/0.5; pass threshold 0.999; excerpt 320 chars; SQL 600 chars; quotes 240 chars.

---

## 13. Tests and checks: how to run

From the repository root:
```
python3 harness-site/tools/check.py              # all content, links, URLs, characters, imports; exits non-zero on error
node harness-site/tools/test_flows.mjs           # 328 flow configurations
node harness-site/tools/test_discovery.mjs       # 24 sessions, 7 steps, 192 changes
node harness-site/tools/test_verify.mjs          # 10,460 cases
cd prompt-lab && python -m pytest tests/test_discovery_demo.py tests/test_verify_demo.py   # needs Prompt Lab deps; regenerates and compares
```
All of these passed on this checkout (check.py: "all checks passed (0 warning(s))").

Not covered by automated tests: every stage renderer (`*-stage.js`) and every controller (DOM code) except through manual browser checks; `prompt-lab.js` chart arithmetic (no Node test; `check_prompt_lab` checks labels and ranges only); `import_prompt_lab.py` (no test anywhere); guardrails and storage beyond `check.py` rules; the storage counter invariant; reduced motion, themes, widths and keyboard paths (manual checklist in `SITE_REBUILD_BRIEF.md` section 12). The browser test for flows is stale.

---

## 14. Invariants and rules that must be kept

1. Every page stays static: no network, no external URL, ES modules only (ENTERPRISE_REBUILD section 2).
2. Generated `*-results.json` files are only written by their import tool; never hand-edited. Discovery and verify imports must keep refusing non-synthetic data and held-back items; do not weaken `PRACTICE_PREFIX`, the hash checks, or the held-back id check.
3. No held-back question or report text, and no answer key beyond the six practice reports' published key, may enter content.
4. Banners: shown while `results.synthetic` (prompt-lab), `agent.kind == "mock"` (discovery), `reviewer.kind == "mock"` (verify). The banner elements `#agent-banner` and `#reviewer-banner` must exist.
5. Text files hold placeholders, not figures (discovery strictly: no 3+ digit numbers). Allowed placeholder sets are fixed in `check.py` (`DISCOVERY_VARS`, `DISCOVERY_SESSION_VARS`, `VERIFY_VARS`) and must be extended together with the model modules.
6. The page's verify arithmetic must equal the engine's (`verify_score` in check.py and `score` in verify-model.js must agree).
7. Guardrails: a call can be stopped only by a layer that is on; a stopped call changes nothing; the shared folder is never deleted with the sandbox on. Gate order filter, rules, sandbox. The page is labelled Illustrative and the source note says whose order of checks it is.
8. Storage: moves either touch the context or stay with one holder; no product retention periods or service policies in text (BUILD_SPEC 6.11 rule).
9. Flows: a blocked request never reaches execution; ask takes precedence over allow; missing evidence is `incomplete`, never `accept`; retained copies only on reached branches.
10. Stages are pure functions of `t`; elements built once; `aria-label` describes the state; nothing relies on colour alone (shapes, letters, words, line styles).
11. Each section has 3 to 4 quiz questions and at least one in the review set.
12. Layout switch at 620 px and wide/tall geometry tables per stage; the flows tall positions are keyed by node id, so adding a node requires a `TALL_AT` entry.

---

## 15. Gaps, ambiguities and decisions not to make alone

1. `import_prompt_lab.py` refuses only `format != 1`. It does not check that the file is synthetic, from the committed mock config, or free of instructor material, which contradicts ENTERPRISE_REBUILD section 2 ("The import tools refuse anything else"). Adding such a refusal needs a decision on what a real study may publish (PROMPT_LAB_SPEC open question 5).
2. The source of the committed `prompt-lab-results.json` (`mock-study-2026-11-23.json`) is not in the repository (`prompt-lab/results/` is empty). The file cannot be regenerated byte for byte from the checkout; regenerating means running the mock study (`prompt-lab/config/mock-study.yaml`), whose output is not determined from this code. No drift test exists for it.
3. `tools/test_flow_animation.cjs` targets elements that no longer exist (`#trace-scene`, `.flow-packet`, `#trace-play`, `#flow-playhead`); `harness-site/README.md` still documents it. Rewriting it against `#flow-scene`, `.fl-dot`, `#flow-play`, `#flow-seek` is a reasonable fix but was not done.
4. `flows.json` `defaults[].default` values are validated but unused: the initial and Reset setup is `experiments[0].settings`. For network they differ (`endpoint` default false, first experiment true). Which is intended is not determined.
5. Unused content and CSS: `flows.json` `ui.request_labels`, `ui.evidence`, `ui.step`, `ui.retained`, `ui.none`, `ui.branches`, `ui.status.pending|active|visited`, `ui.live.inspect`; `prompt-lab.json` `stage.legend.dot`; `prompt-lab-results.json` `profile`, `note`, `judges`; CSS `#trace-play`, `.verify-bar-*`, `.verify-square`, `.scene .flow-arrow`.
6. Section numbering differs: pages say 8 to 14 of 14; `harness-site/README.md` calls prompt-lab, discovery, verify "Section 8, 9, 10"; PROMPT_LAB_SPEC 14 says "Section 8 of 9"; BUILD_SPEC 6.9 says "section 9 of 10". BUILD_SPEC section 6 has no subsection for the prompt-lab page.
7. `check.py` defines `PLACEHOLDER_RE` and the `VERIFY_*` constants twice (around lines 119-139 and 1084-1104). Harmless now; a future edit to one copy would be silently overridden by the later one.
8. The guardrails "layers that can refuse" counter treats the content filter as always on in code (`guardrails-stage.js:52`); events cannot turn it off.
9. `module_link` for prompt-lab, discovery and verify points to `../prompt-lab/README.md`, outside `harness-site/` and `course/`, which ENTERPRISE_REBUILD section 2 names as the only sources. Whether the published copy includes it is not determined from the code.
10. The storage stage hard-codes the English string "session closed: nothing here" (`storage-stage.js:174`) and the flows stage hard-codes tall node positions; all other copy is in JSON. Scenario markup differs between lessons (discovery and verify append `dt`/`dd` directly to the `dl`; others wrap each pair in a `div`).

Decisions an agent must not make alone: publishing a real (non-mock) study or recording; adding held-back items; changing the engine limits or scoring; changing quiz answers; changing the honesty banners' conditions.

---

## 16. Rebuild checklist

1. Confirm the shared modules exist and match their reference (common.js, scene.js, stage-clock.js, stage-player.js, quiz.js). Check: `python3 harness-site/tools/check.py` passes for the first seven lessons.
2. Content first. Restore or recreate `guardrails.json`, `storage.json`, `flows.json`, `prompt-lab.json`, `discovery.json`, `verify.json`, and the review parts of `quizzes.json` with the shapes in sections 4.4, 5.4, 6.5, 7.4, 8.5, 9.5, 10. Check: `check.py` content section passes.
3. Generated data. Run `import_discovery.py` and `import_verify.py` on fresh demo recordings (commands in 8.7, 9.7), and `import_prompt_lab.py` on a mock study result. Check: `check.py`; `pytest tests/test_discovery_demo.py tests/test_verify_demo.py`.
4. Pure models: `flow-model.js`, `discovery-model.js`, `verify-model.js` (sections 6.2, 8.2, 9.2). Check: the three Node tests pass with the expected case counts (328; 24/7/192; 10,460).
5. Pages: copy the skeleton of an existing section page and add the element ids listed in 4.1, 5.1, 6.1, 7.1, 8.1, 9.1, 10. Check: `check.py` HTML, links, accessibility sections.
6. Stage renderers, one at a time, following the common contract (section 3) and each lesson's layout and timing tables. Check in a browser per `SITE_REBUILD_BRIEF.md` section 12: step through every event with Back and Next and compare numbers with the content (use the counter table in 5.3, the event table in 4.3, the values in 7.3, the counts in 8.3, the steps in 9.3).
7. Controllers and interactions: practice (guardrails), tables (storage), tabs/settings/experiments/comparison (flows), charts and task filter (prompt-lab), predict and sandbox (discovery, verify). Check: keyboard only; focus stays on the used control after redraw (flows gates, verify open buttons); aria-live regions announce changes.
8. CSS blocks (sections 4.5, 5.5, 6.6, 7.7, 8.8, 9.8). Check: light and dark themes; widths 390, 1280, 1440, 1920; no horizontal scroll; reduced motion shows complete states.
9. Quiz and review: section quizzes mount from `data-quiz`; review shows 15 questions in order. Check: `check_quizzes` passes.
10. Record the change in the `docs/BUILD_SPEC.md` changelog and list anything unverified (browser, themes) in the report.
