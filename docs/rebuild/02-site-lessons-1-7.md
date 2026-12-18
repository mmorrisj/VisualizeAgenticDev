# Site lessons 1 to 7: component reference

Scope: the first seven lessons of the "Inside the Harness" site (`harness-site/`):
`anatomy`, `loop`, `context`, `tokens`, `extensions`, `inside-extensions`, `subagents`.

Everything below was read from the code and content files on 2026-12-18. Line numbers are
`file:line` in the current tree. The intent of each lesson is in
`docs/SITE_REBUILD_BRIEF.md` section 9 (lessons 1 to 7), section 7 (stage pattern), section 10
(content shapes) and section 11 (number sources), and in `docs/BUILD_SPEC.md` sections 6.1 to 6.7
and 6.12. This file does not repeat that intent. It records the concrete detail those documents
leave out.

---

## 1. Purpose and scope

**What this component is.** Seven lesson pages. Each lesson is one HTML page, one controller
module, usually one or two stage renderer modules, one content JSON file, a block of rules in
the shared stylesheet, one `check_<id>` function in the validator, and four quiz questions.

**What it is not.**
- Not the shared modules. `common.js`, `scene.js`, `stage-clock.js`, `stage-player.js`,
  `present.js` and `quiz.js` are described by another reference file. Here they are only named,
  with the functions each lesson calls.
- Not the other seven lessons (guardrails to review), the landing page or the reader page.
- Not the course (`course/`) or the Prompt Lab. Some lesson numbers come from them (section 6
  of each lesson below).

**Other components it touches.**

| Touches | How |
|---|---|
| `harness-site/index.html` landing page | `initHero()` in `common.js` loads `content/anatomy.json` (`model`, `components`) for the hero diagram (`common.js:338` onward). Changing those keys changes the landing page. |
| `content/quizzes.json` | Four questions per lesson; one per lesson in `review.question_ids`. |
| `content/site.json` | `sections[]` (id, page, title, summary, activity) and `curriculum[]` (module-to-lesson links). |
| `course/` | Every `module_link` points to `../course/...`. Numbers for `context`, `tokens`, `inside-extensions` and `extensions` come from running course code. |
| `tools/check.py` | Per-lesson rules. `check_extensions_timeline` reads `inside-extensions.json` and `context.json`, so those two files constrain `extensions.json`. |

---

## 2. File inventory

Paths are relative to the repository root.

| File | Role |
|---|---|
| `harness-site/sections/anatomy.html` | Lesson 1 page: scenario block, stage `walk-*`, sandbox "Explore the parts". |
| `harness-site/assets/js/anatomy.js` | Lesson 1 controller: walkthrough player, sandbox selection, "Show model only". |
| `harness-site/assets/js/anatomy-stage.js` | Lesson 1 stage renderer: a request travelling the harness ring. |
| `harness-site/content/anatomy.json` | Lesson 1 text, six components, model, bubble, the 12-event walk. |
| `harness-site/sections/loop.html` | Lesson 2 page: scenario, stage `narrative-*` with "What does the model see?" sheet, predict block. |
| `harness-site/assets/js/loop.js` | Lesson 2 controller: `buildSession`, its own play controller (does not use `runStagePlayer`), seen panel, predict. |
| `harness-site/assets/js/loop-stage.js` | Lesson 2 stage renderer: ledger, token dots into the model, counter, skyline. |
| `harness-site/content/loop.json` | Lesson 2 illustrative session (fixed items, 14 events, 6 tour steps, predict). |
| `harness-site/sections/context.html` | Lesson 3 page: scenario, stage `replay-*`, replay finding, Lab A chart. |
| `harness-site/assets/js/context.js` | Lesson 3 controller: replay player, Lab A bar chart. |
| `harness-site/assets/js/context-stage.js` | Lesson 3 stage renderer: window, 80 percent line, compaction squeeze. |
| `harness-site/content/context.json` | Lesson 3 measured replay (15 requests) and Lab A (3 runs). |
| `harness-site/sections/tokens.html` | Lesson 4 page: two stages (`compare-*`, `cache-*`), stat row, readouts, caching explainer. |
| `harness-site/assets/js/tokens.js` | Lesson 4 controller: both players, stats, finding text, caching share. |
| `harness-site/assets/js/tokens-stage.js` | Lesson 4 stage 1: focused and broad sessions with piles. |
| `harness-site/assets/js/cache-stage.js` | Lesson 4 stage 2: cached base, fresh part, idle-gap miss, two piles. |
| `harness-site/content/tokens.json` | Lesson 4 sessions, captions, caching log and caption templates. |
| `harness-site/sections/extensions.html` | Lesson 5 page: stage `timeline-*`, rules of thumb, decision flow, grid, scenarios. |
| `harness-site/assets/js/extensions.js` | Lesson 5 controller: timeline player, decision flow, comparison grid, practice cards. |
| `harness-site/assets/js/extensions-stage.js` | Lesson 5 stage renderer: triggers, mechanism rows, plugin outline, ledger. |
| `harness-site/content/extensions.json` | Lesson 5 mechanisms, attributes, flow tree, scenarios, timeline. |
| `harness-site/sections/inside-extensions.html` | Lesson 6 page: stage with lens tabs, meter and wire panel, cost ledger sandbox. |
| `harness-site/assets/js/inside-extensions.js` | Lesson 6 controller and stage in one file: data model, scene, effects, wire panel, lenses, ledger. |
| `harness-site/content/inside-extensions.json` | Lesson 6 lenses (hand-written) plus `task`, `measured`, `session`, `ledger` (generated). |
| `harness-site/tools/measure_inside_extensions.py` | Generates the measured part of `inside-extensions.json` from course examples. Also provides `compose()` used by `check.py`. |
| `harness-site/sections/subagents.html` | Lesson 7 page: stage `subagents-*`, cost table, when, brief, caveats, practice. |
| `harness-site/assets/js/subagents.js` | Lesson 7 controller: stage player, cost table, guidance lists, practice. |
| `harness-site/assets/js/subagents-stage.js` | Lesson 7 stage renderer and cost model (`costs()`). |
| `harness-site/content/subagents.json` | Lesson 7 illustrative sizes, 8 events, cost text, guidance, practice. |
| `harness-site/assets/css/site.css` | Shared stylesheet. Lesson blocks listed per lesson in section 6. |
| `harness-site/tools/check.py` | Validator. `check_anatomy` (1341), `check_loop` (1391), `check_context` (1326), `check_tokens` (1278), `check_extensions` (1232) and `check_extensions_timeline` (1178), `check_inside_extensions` (1106), `check_subagents` (233), `check_quizzes` (1019), `check_finding_slots` (464). |
| `harness-site/content/quizzes.json` | Quiz questions (shared file; lesson ids in section 6). |
| `harness-site/content/site.json` | Lesson list and curriculum (shared file). |

No Node test script covers these seven lessons (`tools/test_discovery.mjs`, `test_flows.mjs`,
`test_verify.mjs` and `test_flow_animation.cjs` cover other lessons).

---

## 3. Architecture and data flow

### 3.1 Page skeleton (all seven pages)

Every page has the same outer frame (see `docs/SITE_REBUILD_BRIEF.md` section 4):

```
<head>  theme bootstrap script (localStorage 'harness-theme'), ../assets/css/site.css
<header class="site-header">  site name, nav of 14 sections, #theme-toggle
<main id="main" class="page">
  p.badge "Section N of 14", h1, p.concept[data-content=concept], p.note with badge(s)
  section.scenario  (heading, text, dl.scenario-facts)
  section.stage     (stage-pin > stage-inner > stage-text, stage-scene, stage-foot)
  ... lesson-specific blocks ...
  section[data-content=takeaways][hidden]  (filled by fillTakeaways)
  section.quiz > div#quiz[data-quiz=<id>]  (filled by quiz.js)
  p > a[data-content=module-link]          (href set by initSection)
  p.note  source note
<footer>
<script type=module src=../assets/js/<id>.js>, <script type=module src=../assets/js/quiz.js>
```

Badge text per page: anatomy "Illustrative"; loop "Illustrative"; context "Measured"; tokens
"Measured" and "Illustrative" (cached session); extensions "Measured"; inside-extensions
"Measured"; subagents "Illustrative".

### 3.2 Data flow

```
content/<id>.json --fetch--> common.initSection(id)
        |                       sets concept, module link, takeaways; returns data
        v
<id>.js controller ----> plan/model functions (buildSession, buildPlan, costs, composeDetailed)
        |                       pure functions of the content
        v
mount<Lesson>Stage(container, content, {onFrame, onArrive})
        |   draws SVG once per layout (wide or tall), returns createClock(...) result
        v
stage-player.runStagePlayer({ section, els, mount, caption(k), status(k), rate(k) })
        |   (loop.js has its own equivalent controller instead)
        v
clock.render(t)  ->  attributes of the persistent SVG, aria-label
```

### 3.3 Time model (shared by every stage here)

- `t` is in event units. `k = floor(t)`, `p = t - k`. If `p == 0` and `k > 0`, the renderer uses
  `k - 1` and `p = 1` (a rest point shows the previous event finished). Every renderer below does
  this.
- Helpers repeated in each stage file: `clamp01`, `ease` (cubic in-out:
  `v < .5 ? 4v^3 : 1 - (-2v+2)^3/2`), `span(p, a, b) = clamp01((p-a)/(b-a))`, `lerp`. Several
  files also define `rnd(n) = frac(sin(n*12.9898)*43758.5453)` for deterministic particles.
- Layout choice: `container.clientWidth < 620` selects `tall`, else `wide`. A `ResizeObserver`
  redraws only when that choice changes. `inside-extensions.js` does the same with its own
  `WIDE`/`TALL` objects.

### 3.4 Shared-module usage per lesson

| Lesson | common.js | scene.js | stage-clock.js | stage-player.js | present.js |
|---|---|---|---|---|---|
| anatomy | `initPage`, `initSection`, `resolveSiteLink` | `COMPONENTS`, `el`, `text`, `mountWorld`, `setSceneLabel`, `setSceneInteractive`, `createScene`, `drawModel`, `drawComponent` | `createClock` (in stage) | `runStagePlayer` | via player |
| loop | `initPage`, `initSection` | `ROLES`, `legendSwatch`, `el`, `text`, `createScene` | `createClock` (in stage) | not used | `addPresentMode`, `isPresenting` called directly |
| context | `fillScenario`, `initPage`, `initSection` | `el`, `text`, `createScene`, `renderLegend` | `createClock` | `runStagePlayer` | via player |
| tokens | `fillScenario`, `initPage`, `initSection` | `el`, `text`, `createScene` | `createClock` (both stages) | `runStagePlayer` (twice) | via player |
| extensions | `initPage`, `initSection` | `el`, `text`, `createScene`, `setSceneLabel`, `legendSwatch` | `createClock` | `runStagePlayer` | via player |
| inside-extensions | `initPage`, `initSection`, `fillScenario` | `el`, `text`, `createScene`, `setSceneLabel`, `setSceneInteractive` | `createClock` (called in the controller) | `runStagePlayer` with `watch` | via player |
| subagents | `fillScenario`, `initPage`, `initSection` | `el`, `text`, `createScene` | `createClock` | `runStagePlayer` | via player |

`quiz.js` is loaded as a separate module on every page and reads `div#quiz[data-quiz]`.

---

## 4. Interfaces

Exported functions (everything else is module-private).

| Export | File:line | Signature | Returns / side effects |
|---|---|---|---|
| `mountAnatomyStage` | `anatomy-stage.js:61` | `(container, content, {onFrame, onArrive})` | Draws into `container`; returns the clock. `content` is the whole `anatomy.json`. |
| `buildSession` | `loop.js:38` | `(content)` | `{snapshots, maxRequest, firstRequest, lastRequest, totalInput, requestCount}`. Pure. |
| `mountLoopStage` | `loop-stage.js:71` | `(container, session, allItems, {onFrame, onArrive, worldLabel = "Files, shell"})` | Returns the clock. `session` from `buildSession`; `allItems` = fixed items plus every event item in order. |
| `buildPlan` (context) | `context-stage.js:56` | `(replay)` | `{blocks, steps}`. Pure. |
| `mountContextStage` | `context-stage.js:96` | `(container, replay, {onFrame, onArrive, worldLabel = "Files, shell"})` | Clock with extra `steps`. |
| `buildPlan` (tokens) | `tokens-stage.js:53` | `(compare)` | `{rows, end, barMax, pileMax}`. Pure. |
| `mountTokensStage` | `tokens-stage.js:75` | `(container, compare, {onFrame, onArrive})` | Clock with extra `plan`. |
| `buildPlan` (cache) | `cache-stage.js:56` | `(caching)` | `{requests, end, barMax, pileMax, freshTotal, allTotal}`. Pure. |
| `mountCacheStage` | `cache-stage.js:83` | `(container, caching, {onFrame, onArrive})` | Clock with extra `plan`. |
| `buildPlan` (extensions) | `extensions-stage.js:63` | `(timeline)` | `{blocks, steps}`. Pure. |
| `mountExtensionsStage` | `extensions-stage.js:91` | `(container, timeline, {onFrame, onArrive})` | Clock with extra `steps`, `blocks`. |
| `composeDetailed` | `inside-extensions.js:39` | `(session, on: Set, scale = 1)` | `{requests[], totalInput, finalContext, subRequests, subInput}`; each request `{always, conv, alwaysTotal, convTotal, total}`. Pure. |
| `composeLedger` | `inside-extensions.js:73` | `(session, on, scale = 1)` | Same summary shape as Python `compose()` / `ledger.expected[...]`. Pure. Not called by the page itself. |
| `fmt` | `subagents-stage.js:17` | `(n)` | Rounded, `en-US` grouping. |
| `costs` | `subagents-stage.js:55` | `(stage)` | `{mainBase, session:{peakWith,totalWith,peakWithout,totalWithout}, small:{...}, jobs}`. Pure. |
| `buildPlan` (subagents) | `subagents-stage.js:82` | `(stage, events)` | `{windows, steps, cost, values, end, caption(k)}`. Pure. |
| `mountSubagentsStage` | `subagents-stage.js:135` | `(container, content, {onFrame, onArrive})` | Clock with extra `plan`. |
| `compose` (Python) | `tools/measure_inside_extensions.py:392` | `compose(session: dict, on: set, scale: float = 1) -> dict` | Ledger summary; imported by `check.py`. |
| `active` (Python) | `tools/measure_inside_extensions.py:386` | `active(when, on) -> bool` | `None` is always on; `"!x"` means x is off. |

Every controller (`<id>.js`) ends with `main()` (or `if (document.getElementById("replay-scene")) main();`
in `context.js:99`), so importing a controller outside a browser fails: `initPage()` touches
`document` immediately. Pure functions in stage files can be imported in Node (verified for
`subagents-stage.js` with a stub `globalThis.window`).

---

## 5. Data formats (overview)

Each content file is detailed in its lesson section (6.x.7). Top-level keys and the validator's
required types (`check.py:62-110`):

| File | Required keys (type) | Other keys present |
|---|---|---|
| `anatomy.json` | `takeaways` dict, `id` str, `concept` str, `module_link` str, `walk` dict, `components` list, `model` dict, `model_only` str, `intro` str, `bubble` dict | none |
| `loop.json` | `id`, `concept`, `module_link` str; `steps` list; `tokens_per_block` int; `fixed` list; `session` list; `predict` dict; `scenario` dict; `takeaways` dict | `source_note` str, `world_label` str |
| `context.json` | `id`, `concept`, `module_link`, `source_note` str; `steps` list; `scenario`, `replay`, `lab_a`, `findings`, `takeaways` dict | none |
| `tokens.json` | `id`, `concept`, `module_link`, `source_note` str; `steps` list; `scenario`, `compare`, `caching`, `takeaways` dict | none |
| `extensions.json` | `id`, `concept`, `module_link`, `source_note` str; `steps` list; `mechanisms`, `attributes`, `scenarios`, `rules_of_thumb` list; `flow`, `takeaways` dict | `timeline` dict (validated by `check_extensions_timeline`) |
| `inside-extensions.json` | `id`, `concept`, `module_link`, `source_note`, `task` str; `scenario`, `measured`, `session`, `ledger`, `takeaways` dict; `lenses` list | none |
| `subagents.json` | `id`, `concept`, `module_link`, `source_note` str; `scenario`, `stage`, `cost`, `when`, `brief`, `caveats`, `practice`, `takeaways` dict; `events` list | none |

Common sub-shapes:
- `scenario`: `{heading: str, text: str, facts: [{label: str, value: str}]}`. Rendered by
  `fillScenario` (ids `scenario-heading`, `scenario-text`, `scenario-facts`) or, on anatomy and
  extensions, by local code into differently named ids.
- `takeaways`: `{title: str, points: [str, ...]}` (at least one non-empty string; `check_takeaways`,
  `check.py:216`).
- `findings` (optional anywhere, required by context): map of name to sentence. Every
  `data-finding="<name>"` in a page must have a key (`check_finding_slots`, `check.py:464`).
- `steps`: list of `{text: str, state: dict}` (`STEP_KEYS`). Present as `[]` in context, tokens
  and extensions only because `SECTION_KEYS` requires it.

Number formatting everywhere: `Math.round(n).toLocaleString("en-US")` (loop uses
`n.toLocaleString("en-US")` without rounding; its inputs are integers).

---

## 6. Behaviour, lesson by lesson

Each subsection is self-contained and uses the same headings: page, modules and step model,
layouts, interactions, accessibility, content, CSS, checks, numbers, quiz, course link.

### 6.1 Harness anatomy (`anatomy`, section 1 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 9.1; `docs/BUILD_SPEC.md` 6.1.

**6.1.1 Page (`sections/anatomy.html`).** Element ids the JS needs:
- Scenario: `walk-scenario-heading`, `walk-scenario-text`, `walk-scenario-facts` (not the
  `fillScenario` ids; filled in `anatomy.js:156-166`).
- Stage: `section.stage[aria-label="One request through the harness"]`; `walk-status`,
  `walk-caption` (aria-live polite), `walk-motion` (contains the "Turn on motion" button),
  `walk-scene`, `walk-play`, `walk-prev`, `walk-next`, `walk-seek` (`min 0 max 12 step 0.01`).
  The legend is static HTML: `circle.an-dot` "The request, on its way" and
  `rect.an-swatch-part` "The part that has it now".
- Sandbox: `sandbox-scene` (div.visual-frame), `model-only` button (`aria-pressed`), panel
  `panel-title`, `panel-example` (hidden by default), `panel-what`, `panel-why` inside an
  `aria-live="polite"` div, and `panel-link` (hidden by default).
- `walk-note` receives `walk.source_note`.

**6.1.2 Modules and step model.**
- `anatomy.js` `main()` (`:183`): `initPage()`, `initSection("anatomy")`, `createWalk`,
  `createSandbox`.
- `createWalk` (`:153`) calls `runStagePlayer` with
  `caption(k) = walk.events[k].caption`, `status(k) = "Step k+1 of N"`,
  `rate(k) = path.length > 2 ? 0.36 : 0.45` events per second.
- `mountAnatomyStage` (`anatomy-stage.js:61`). `END = walk.events.length` (12).
- Geometry: six components on a ring at fixed angles (degrees, 0 = right, clockwise). The route
  of each event is built once from `event.path`: between two ring parts it follows the arc in
  steps of about 5 degrees (`leg()`, shorter way round, +180 when exactly opposite); otherwise a
  straight line. Allowed straight moves are the spokes (part to model), you to interface, and
  tools to world.
- Render at `(k, p)`: `u = ease(span(p, 0.06, 0.88))` (`TRAVEL`). Trails of events before `k` are
  full; event `k` is drawn up to `u` (`upTo()` measures along the polyline). Three dots trail the
  head at `u - 0.035 j`, opacity `1 - 0.3 j`, hidden when `u` is 0 or 1. The "current" part is
  `path[0]` until `u > 0.9`, then `path[last]`; visited parts get `is-visited`, the current one
  `is-active`. The card under the picture shows `event.title` upper-cased and
  `"<walk.carrying>: <event.carry>"`.
- Last event (`alone: true`): the whole `an-rest` group fades to opacity
  `1 - 0.9 * ease(span(p, 0.1, 0.7))`; the bubble (`content.bubble.text`) fades in over
  `span(p, 0.5, 0.9)`; the model stays.
- The 12 events: you to interface; interface to memory; memory to instructions; instructions to
  context; context to model (request 1); model to tools; tools to permissions; permissions to
  tools to world; world to tools to context; context to model (request 2); model to interface to
  you; model alone.

**6.1.3 Layouts (`anatomy-stage.js:17-30`).**

| Key | wide (1200 x 640) | tall (400 x 660) |
|---|---|---|
| ring centre, radius | (600, 282), r 208 | (200, 300), r 150 |
| pill, model box | 150x40, 176x108 | 108x32, 136x88 |
| angles | interface 180, instructions 240, context 300, tools 0, permissions 60, memory 120 | interface 270, instructions 330, context 30, tools 90, permissions 150, memory 210 |
| you | (150, 282) r 34 | (200, 44) r 26 |
| world box | (1050, 282) 160x84 | (200, 556) 170x52, label 15px |
| "HARNESS" label | (600, 40) middle | (372, 304) end |
| card | (600, 572), carry 24px at +34 | (200, 618), carry 17px at +26 |
| bubble | (720, 196) start | (200, 214) middle |
| dot radius | 7 | 5.5 |

Note the tall layout is 660 high, not the 560 used by other stages.

**6.1.4 Interactions beyond the player.** Sandbox (`createSandbox`, `anatomy.js:119`):
`mountWorld(#sandbox-scene, onDraw)` from `scene.js` draws the shared world and calls back on
every redraw; `makeSelectable` (`:22`) turns each component and the model into a keyboard button
(`tabindex 0`, `role=button`, `aria-labelledby` pointing at its own `<text>` ids, which are
renamed `<hatch>-<id>-label-<n>`, `aria-description` "<label>: what it does", click plus Enter
and Space). Selecting sets `state = {alone:false, selected:id}`. "Show model only" toggles
`state.alone`; then every component, `[data-for]` element, `.harness-ring` and `.ring-label`
gets `is-gone` (opacity 0.06), the bubble is drawn beside the model, and faded parts get
`tabindex -1`. `renderPanel` shows: model-only text (`content.model_only`); the model
(`content.model.label/what/why`); a component (`label`, `example`, `what`,
`"Why it matters: " + why`, link `"Covered in " + module_title` to
`resolveSiteLink(module_link)`); or nothing selected (`"The harness"`, `content.intro`).

**6.1.5 Accessibility.** Stage `aria-label`: `"Step k of 12: <title>. The request goes from
<a> to <b> ..., carrying <carry>."`, or for the last event `"Step 12 of 12. The model alone: ..."`;
written only when it changes. Sandbox label (`setSceneLabel`) states either the ring or the
model-alone situation. `aria-pressed` on every selectable part and on `#model-only`.

**6.1.6 Content (`content/anatomy.json`).**

| Key | Type | Used by |
|---|---|---|
| `id`, `concept`, `module_link` | str | `initSection`; module link is `../course/README.md` |
| `bubble.text`, `bubble.caption` | str | stage bubble (text only) and sandbox bubble (both) |
| `intro` | str | panel when nothing selected |
| `model.label/what/why` | str | panel for the model; also landing hero |
| `model_only` | str | panel in model-only mode |
| `components[]` | `{id, label, example, what, why, module_title, module_link}` all str | panel; ids must be exactly the six `HARNESS_COMPONENTS` |
| `takeaways` | `{title, points[]}` | `fillTakeaways` |
| `walk.scenario` | scenario | scenario block |
| `walk.world_label` | str | world box label ("Your mailbox") |
| `walk.carrying` | str | prefix on the card ("Carrying") |
| `walk.source_note` | str | `#walk-note` |
| `walk.events[]` | `{path: [place,...], title, carry, caption}` or `{alone: true, title, carry, caption}` | stage and captions |

Places: `you`, `model`, `world`, and the six component ids. Excerpt:

```json
{"path": ["permissions", "tools", "world"], "title": "Your mailbox", "carry": "list_emails",
 "caption": "Only now does anything touch your mailbox. ..."}
```

Component module links: instructions to Module 1, tools to Module 5, context and memory to
Module 3, permissions to Module 2, interface to `../course/ui-walkthrough/README.md`.

**6.1.7 CSS.** Prefix `an-` (`site.css:1615-1624`): `.an-trail` (accent, width 3, opacity 0.28;
`.is-current` 0.95 and width 4), `.an-dot` (accent-2 fill, surface stroke), `.an-swatch-part`,
`.an-carry` (display font), `.component.is-visited .component-pill` (stroke 2.6),
`.world.is-visited .world-shape`, `.an-rest .link`, `.bubble-text` (17px in stages). Sandbox rules
at `site.css:585-599` (`.is-selectable`, focus-visible stroke `--focus` width 4, `.is-gone`
opacity 0.06 placed last). `.tour-*` rules at `site.css:625-645` are not used by the current
anatomy code (left over from an earlier tour; not determined whether anything else uses them).

**6.1.8 Checks (`check_anatomy`, `check.py:1341`).**
- Components are exactly `{instructions, tools, context, permissions, memory, interface}` with
  `COMPONENT_KEYS`; `model` has `label/what/why`; `bubble` has `text/caption`.
- `walk` has `scenario, world_label, carrying, source_note, events`; scenario has
  `heading/text/facts`.
- Each event has `title, carry, caption`. An `alone` event must be last.
- Each `path` has at least two known places; it starts where the previous event ended (the
  first starts at `you`); each hop is an allowed line (both on the ring, or one end is the model
  and the other a component, or you-interface, or tools-world); no hop repeats a place.
- All six components are visited; the request ends back at `you` before the alone event.

**6.1.9 Numbers.** None. The page is labelled illustrative.

**6.1.10 Quiz ids.** `anatomy-harness-role`, `anatomy-model-only`, `anatomy-safety-point`,
`anatomy-who-ran-rm` (in the review set).

**6.1.11 Course link.** `module_link` `../course/README.md` (page text "the written course, What
Is a Harness?"). Curriculum has no module entry pointing at `anatomy`.

---

### 6.2 The agent loop (`loop`, section 2 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 7 ("The agent loop stage") and 9.2; `docs/BUILD_SPEC.md` 6.2.

**6.2.1 Page (`sections/loop.html`).** Ids: `scenario-heading`, `scenario-text`,
`scenario-facts`; stage `section.stage[aria-labelledby=narrative-heading]`; `narrative-status`,
`narrative-caption` (aria-live), `narrative-motion`, `narrative-scene`, `narrative-play`,
`narrative-prev`, `narrative-next`, `narrative-seek` (`max 14`, reset from the stage's `end`);
"seen" sheet `seen-panel` (hidden), `seen-title`, `seen-close`, `seen-list` (ol),
`seen-total`, `seen-conversation`; toggle `seen-toggle` (`aria-expanded`, `aria-controls`,
"What does the model see?" wide / "Model's view" narrow via `.only-wide`/`.only-narrow`);
legend `ul.legend.loop-legend`; predict `predict-question`, `predict-choices`
(`role=group`), `predict-reveal` (aria-live); `source-note`.

**6.2.2 Session model (`buildSession`, `loop.js:38`).**
1. `conversation` starts as copies of `fixed`.
2. For each event in `session`: if `stage` is `decide` or `answer`, a request is recorded with
   the conversation as it is **before** this event's item (sum of tokens). If `stale` names an
   item id, that item is copied with `stale: true` (it stays and is still sent). If the event
   has `item`, it is appended.
3. Snapshot per event: `{index, stage, explain, conversation, current, requests, totalInput,
   newFrom, sentCount}`. `current` is the last sent request, or, before the first send, request 1
   as it is being built (`sent: false`).

With the committed data the requests are 172, 462, 730, 900, 1,090 (total 3,354; last/first 6.3).

**6.2.3 Stage (`mountLoopStage`, `loop-stage.js:71`).** `END` = 14 events.
- Slots: every item that will ever exist gets a fixed slot. Height `max(3, tokens*scale)` where
  `scale = (ledger.height - gap*(n-1)) / total tokens`. Labels drawn only if the slot is at least
  `labelSize + 5` high.
- Wires (quadratic curves with fixed bows): `ask` (you to ledger), `request` (ledger to model),
  `reply` (model to ledger), `run` (ledger to world). Wide layout adds captions "every request:
  the whole list" and "one short reply".
- Plan per event (`buildPlan`, `:245`): the item it adds; for `decide`/`answer`, one dot per
  `perDot = max(4, total/200)` tokens per sent item (at least one per item), start times spread
  over `[0, STREAM_END - TRAVEL]` (`STREAM_END 0.62`, `TRAVEL 0.3`), cubic paths with a seeded
  spread, radius `2.6 + 2.4 rnd`; for `run`, 9 dots along the run wire, start `0.07 j`.
- Item motion: `ask` flies from the you wire over `span(p, 0.08, 0.9)`; `return` from the world
  over `span(p, 0.05, 0.92)`; model replies over `span(p, STREAM_END + 0.08, 1)`. A flying item
  grows from 16x16 to its slot size.
- Counter: during a request `"SENDING REQUEST n"` then `"REQUEST n SENT"`, number =
  `total * arrived/dots`; before the first send `"REQUEST 1, BEING BUILT"`.
- Skyline: one bar per request scaled to the largest request; the bar being sent grows by the
  share of dots arrived; `"<n> tokens sent in total"` / `"Nothing sent yet"`.
- Model heat: core and glow opacity follow
  `max(span(p, 0.1, 0.62)*0.7, 1 - |p - 0.68|*6)`; world, you and harness get `is-active` by
  stage; `svg.dataset.stage` is set to the stage name for the wire CSS.

**6.2.4 Layouts (`loop-stage.js:28-49`).**

| Key | wide 1200x640 | tall 400x560 |
|---|---|---|
| you | (112,178) r 38 | (48,48) r 26 |
| world | (112,486) 156x76 | (318,506) 136x52 |
| ledger | x 322 w 212 top 104 h 452 gap 3 pad 22 | x 22 w 150 top 124 h 400 gap 2 pad 12 |
| model | centre (880,300) size 216 | (310,196) size 128 |
| counter | (1040,150) start, 60px | (388,40) end, 34px |
| skyline | x 1040 base 540 bar 20 gap 8 h 150 title y 362 | x 246 base 430 bar 18 gap 8 h 84 title y 322 |
| item label size | 13 | 11 |

**6.2.5 Controller and interactions (`loop.js:178`).** Loop does **not** use
`runStagePlayer`. It has its own controller with these rules:
- Two caption scales. Playing shows the six tour `steps` (`showStep`); stepping by hand shows
  the 14 per-event `explain` texts (`showEvent`), with status
  `"Step <tour> of 6: <STAGE_TEXT>"` where the tour number is the first tour anchor at or after
  the event. `STAGE_TEXT` in `loop.js:89`: ask "You ask", decide "Model decides", run "Harness
  runs the tool", return "Result returns", answer "Model answers you".
- Tour anchors: `steps[i].state.session_step + 1` (committed: 1, 2, 4, 5, 11, 14). Playing moves
  to the next anchor at `PACE = 0.62` events per second, dwells `max(1400 ms, 170 ms x words)`
  (4,500 ms after the last), then loops to 0.
- Next: `goEvent(floor(t + eps))`; Back: `goEvent(ceil(t - eps) - 2)`; both set `userPaused` and
  stop playing. Arrow keys on the stage section (not when the scrub bar has focus) click Next or
  Back. Scrub bar `input`: snap to `t`, show the event caption.
- Autoplay: `IntersectionObserver` at 0.55; never resumes after the reader took control; never
  while presenting. Reduced motion: Play acts as Next; the stage starts at the first anchor;
  "Turn on motion" sets `motionOn` and starts playing.
- `addPresentMode(stageSection, {play, prev, next})` adds the Present button.
- `--header-h` is set from the header height (same as the player does elsewhere).
- Seen panel: opening it pauses playback. `renderSeen` lists exactly the items of
  `snapshot.current` with role swatch, label, an "outdated" badge for stale items, and tokens;
  `seen-total` is their sum, so it always equals the counter. Note text:
  `"The conversation now holds N tokens. Total input sent so far: M tokens over R requests."`
- Predict (`initPredict`): placeholders `{first_request}`, `{last_request}`, `{total_input}`,
  `{growth}` (one decimal) are filled from the session. Choosing marks `aria-pressed` and writes
  `"You guessed: <choice lower-cased>. <reveal>"`.
- Legend: only the roles used by this session, in `ROLES` order, plus an
  "Outdated, still sent" entry if any event has `stale`.

**6.2.6 Accessibility.** Stage label from `describe(snap)`: stage text, conversation item count and
tokens, the request sent and total input. Seen toggle uses `aria-expanded`.

**6.2.7 Content (`content/loop.json`).**

| Key | Type | Use |
|---|---|---|
| `scenario` | scenario, 4 facts | scenario block |
| `source_note` | str | `#source-note` |
| `tokens_per_block` | int (10) | required by `check.py`; **not read by any loop code** |
| `world_label` | str ("Outlook, files") | world box |
| `fixed[]` | `{id, role, label, tokens}` | system 45, tools 115 |
| `session[]` | `{stage, item?, stale?, explain}` | 14 events |
| `steps[]` | `{text, state: {session_step: int}}` | 6 tour captions |
| `predict` | `{question, choices[3], reveal}` | predict block |
| `takeaways` | | |

Item roles must be in `CONTENT_ROLES` (`system, tools, instructions, user, model, result,
summary`). Excerpt: `{"stage": "return", "item": {"id": "result-01", "role": "result", "label":
"Result: Outlook skill instructions", "tokens": 250}, "explain": "..."}`. The `stale` feature is
supported by code and checker but unused by the committed data.

**6.2.8 CSS.** Generic stage classes (`site.css:1380-1449`): `.stage-wire` (dashed, drifting
animation `stage-drift`), `[data-stage=...]` wire highlights, `.stage-you*`, `.stage-world*`,
`.stage-harness-frame`, `.stage-ledger-track`, `.stage-item` (hidden until `.is-present`),
`.stage-item.is-flying`, `.stage-model-box` (breathing animation), `.stage-model-core`,
`.stage-model-glow`, `.stage-bar-rect` (`transform-origin 50% 100%`), `.stage-dot`. Seen sheet
`site.css:1486-1501` (`.stage-seen`, absolute over the right of the stage). `.seen-list`,
`.seen-total` at `site.css:486-496`. `.block.is-stale` at `site.css:818`. Older "Agent loop
scene" rules at `site.css:808-815` (`.history-bar`, `.result-node`) appear unused by current code.

**6.2.9 Checks (`check_loop`, `check.py:1391`).** Scenario keys and each fact
`{label, value}`; each `session[i].stage` in `{ask, decide, run, return, answer}`; `explain`
present; every item has `LOOP_ITEM_KEYS` and a role in `CONTENT_ROLES`; `stale` refers to a known
item id; each `steps[i].state.session_step` is an int in range; `predict` has
`question/choices/reveal`. Not checked: that the predict choices include the right answer.

**6.2.10 Numbers.** Illustrative, written for the page (badge and source note say so). Token sizes
follow the "about 4 characters per token" convention.

**6.2.11 Quiz ids.** `loop-steps`, `loop-resend` (review set), `loop-flat-size`, `loop-result-role`.

**6.2.12 Course link.** Module 1, `../course/modules/01-build-a-harness/README.md`; curriculum
`module-1` points at `sections/loop.html`.

---

### 6.3 The context window (`context`, section 3 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 7 ("The context window stage") and 9.3; `docs/BUILD_SPEC.md` 6.3.

**6.3.1 Page (`sections/context.html`).** Ids: scenario (`fillScenario` ids); stage
`replay-status`, `replay-caption`, `replay-call` (`p.stage-call`, hidden under 760 px),
`replay-motion`, `replay-scene`, `replay-play`, `replay-prev`, `replay-next`, `replay-seek`
(`max 15`); legend `ul.legend.context-legend`; `replay-title`; `span[data-finding=replay]`;
Lab A `laba-title`, `laba-intro`, `laba-scene`, `laba-legend`, `span[data-finding=lab_a]`;
`source-note`. There is no `replay-intro` element.

**6.3.2 Modules and step model.**
- `context.js` `createReplay` (`:19`): `runStagePlayer` with `caption(k) = requests[k].caption`;
  `status(k)` writes `"Step n of 15"` plus `": compaction"` when compacted, and as a side effect
  sets `#replay-call` to `"Then the model asks for: <call>"` or `"Then the model answers, and the
  session ends."`; `rate(k) = compacted ? 0.3 : 0.55`.
- `buildPlan(replay)` (`context-stage.js:56`): blocks in fixed order: system, tools,
  instructions, conversation (role `model`, label "Conversation"), then one block per result slot
  up to the largest result count. Result block labels come from the **last** request's results.
  For each request: `from` (previous row), `to` (this row), `peak` (for compacted requests,
  results marked removed keep their previous size if it was larger), `removedFrom`,
  `removedTo`, `sizeFrom`, `sizePeak` (`compacted.before` or `reported`), `sizeTo`, `compacted`,
  `newResult` (block index of the new result, or -1).
- Render (`:196`): phases `PLAIN = {arrive [0.05,0.58], send [0.64,0.94]}` and
  `COMPACT = {arrive [0.03,0.32], squeeze [0.44,0.8], send [0.84,0.99]}`. Each block's tokens =
  `lerp(lerp(from, peak, arrive), to, squeeze)`; stacked from the bottom. Removed blocks use the
  SVG hatch pattern fill and hide labels. Squeezing blocks emit 5 drifting dots each. A new result
  streams in as 9 dots along the world wire. Banner "COMPACTING" fades in between arrive end and
  squeeze start and out at squeeze end. The threshold line gets `is-hot` when the level reaches it
  and the request is not yet sent. Counter: `BUILDING REQUEST n`, `REQUEST n: COMPACTING`,
  `REQUEST n SENT`; unit `"tokens, X% of the window"`. Skyline bars scale to the limit; compacted
  requests also show `.stage-bar-cut` (outline from `sizeTo` up to `sizePeak`) once sent. Total
  line: `"<c> compactions · <n> tokens sent in total"` (wide) or two lines (tall).
- `worldLabel` is not passed by `context.js`, so the world box reads the default "Files, shell".

**6.3.3 Layouts (`context-stage.js:20-37`).**

| Key | wide 1200x640 | tall 400x560 |
|---|---|---|
| world | (118,470) 164x76 | (306,512) 150x48 |
| window | x 330 w 280 top 96 h 456 pad 18 | x 20 w 168 top 76 h 440 pad 10 |
| counter | (720,150) start 60px | (388,62) end 36px |
| skyline | x 720 base 548 bar 19 gap 9 h 150 title 356 | x 214 base 420 bar 8 gap 4 h 110 title 276 |
| label size, max chars | 12.5, 27 | 10.5, 17 (truncated with an ellipsis) |

Window scale = window height / `limit`; the 80 percent line is at `bottom - height * threshold`.

**6.3.4 Lab A chart (`drawLabA`, `context.js:46`).** One horizontal bar per run, viewBox 900 wide,
row height 64; a `role-system` segment for everything else and a `role-instructions` segment of
`instructions_tokens * requests`; value label and `"<pct>% instructions"`. Legend relabelled to
"Everything else" and "Instructions file, sent on every request". Scene label lists every run.
The context legend for the stage uses roles system, tools, instructions, model, result, summary,
with the 4th relabelled "Conversation" and the 6th "Removed by compaction".

**6.3.5 Accessibility.** Stage label: `"Request n of 15: X tokens, Y% of a 2,500-token window."`
plus `" The harness compacted first, from Z tokens."` and `" R tool results removed so far."`.
Removal is shown by hatching, not colour alone.

**6.3.6 Content (`content/context.json`).**

| Key | Type | Use |
|---|---|---|
| `scenario` | scenario | |
| `replay.title` | str | `#replay-title` |
| `replay.limit` | int 2500 | window height, percentages |
| `replay.threshold` | float 0.8 | the line (must be a JSON float, `0.8` not `1`) |
| `replay.requests[]` | see below | stage |
| `lab_a.title`, `lab_a.intro` | str | headings |
| `lab_a.runs[]` | `{label, lines, instructions_tokens, first_request, session_total, requests}` | chart (`first_request` is not drawn) |
| `findings.replay`, `findings.lab_a` | str | `data-finding` slots |
| `steps` | `[]` | required only |

Request shape:
```json
{"n": 9, "reported": 1213,
 "parts": {"system": 100, "tools": 297, "instructions": 0, "conversation": 403},
 "results": [{"label": "read_file src/auth.py", "tokens": 26, "removed": true}, "..."],
 "compacted": {"before": 2026, "after": 1213},
 "call": "run_command python3 run_tests.py", "caption": "..."}
```
`compacted` is `null` on requests without compaction (not absent, as the brief's section 10 says).
`call` is `null` on the last request. Removed results keep a stub size (26 tokens each in the data).

**6.3.7 CSS.** `site.css:1514-1525`: `.stage-threshold line` (warning, dashed; `.is-hot` danger,
width 2.5), `.stage-threshold-label`, `.stage-banner`, `.stage-item.is-removed .stage-item-bar`
(summary fill, overridden by the hatch), `.stage-item.is-squeezing`, `.stage-bar-cut`,
`.stage-call`, `.section-after-stage`.

**6.3.8 Checks (`check_context`, `check.py:1326`).** Scenario keys; `replay` has
`title/limit (int)/threshold (float)/requests`; each request has
`n, reported, parts (dict), results (list), caption`; sum of `parts` values plus sum of result
tokens equals `reported`. `check_finding_slots` requires `findings.replay` and `findings.lab_a`.
Not checked: that `compacted.after == reported`, the order of `n`, or the finding sentences'
numbers.

**6.3.9 Numbers.** Measured. The replay is Module 3 Lab B: `course/mini-harness/harness.py
--scenario scenarios/long-session.json --context-limit 2500 --prompt "Review the whole project."`
on a fresh practice-app (`course/modules/03-context-engineering/README.md` section 3). Re-running
it on 2026-12-18 with the mock backend reproduced every request size and all four compactions
(2,026 to 1,213; 2,002 to 1,798; 2,274 to 1,636; 2,425 to 2,086; total 20,882). Lab A comes
from Module 3 Lab A (no instructions file, short AGENTS.md of 17 lines / 193 tokens, bloated
AGENTS.md of 134 lines / 2,618 tokens). No script in the repository writes `context.json`; the
values were transcribed. Per-part breakdowns (`parts`, per-result tokens) were not re-derived
here.

**6.3.10 Quiz ids.** `context-fixed-cost` (review set), `context-skill`, `context-wrong-line`,
`context-handoff`.

**6.3.11 Course link.** Module 3, `../course/modules/03-context-engineering/README.md`;
curriculum `module-3`.

---

### 6.4 Token growth (`tokens`, section 4 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 9.4; `docs/BUILD_SPEC.md` 6.4. Note: `BUILD_SPEC.md` 6.4 still
describes the caching view as "a bar chart ... with labeled axes". The current code is a stage
with no axes (`cache-stage.js:73`).

**6.4.1 Page (`sections/tokens.html`).** Two stages.
- Stage 1: `compare-status`, `compare-caption`, `compare-motion`, `compare-scene`,
  `compare-play`, `compare-prev`, `compare-next`, `compare-seek` (`max 15`). Static legend with
  `rect.tk-bar`, `rect.tk-bar.is-latest`, `rect.tk-block`, `path.tk-mark`.
- After it: `compare-title`, `compare-stats` (div.stat-row), `compare-readouts`
  (div.readout-row), `compare-finding`, `compare-compaction`.
- Caching intro: `cache-title`, `cache-explain` (dl.explain), `cache-intro`, an
  "Illustrative numbers" badge.
- Stage 2: `cache-status`, `cache-caption`, `cache-motion`, `cache-scene`, `cache-play`,
  `cache-prev`, `cache-next`, `cache-seek` (`max 12`). Static legend `ca-cached`, `ca-swatch`,
  `ca-swatch.is-miss`.
- After it: `cache-share`, `cache-note`, `cache-finding`; `source-note`.

**6.4.2 Stage 1 (`tokens-stage.js`).**
- `buildPlan(compare)`: per session `{id, label, prompt, sizes, totals (running), compacted[]}`;
  `end = max(requests)` (15); `barMax = niceMax(max size)`; `pileMax = niceMax(max total)`.
  `niceMax` rounds up to 1, 2, 2.5, 5 or 10 times a power of ten.
- Phases per request: `GROW [0.04, 0.42]` (bar rises by `scaleY`), `FLY [0.48, 0.94]` (a ghost
  rect travels from the bar to its pile slot with a sine lift of 46 and morphs from bar size to
  block size; the pile total counts up linearly over the same span).
- A session with fewer requests stops; its row gets `is-done` and (wide only) the caption
  `"answered on request N"`. Compaction marks (`tk-mark` triangles) appear with their bar.
- The value above the newest bar is that bar's size (growing during GROW).
- `aria-label`: one sentence per session: `"<label>: s of n requests sent, newest X tokens,
  Y tokens sent in total."` or `"<label>: nothing sent yet."`.

| Layout | wide 1200x640 | tall 400x560 |
|---|---|---|
| rows (kicker y, base y) | (44, 252), (332, 548) | (20, 104), (148, 232) |
| chart | x 70 slot 40 bar 24 h 150 | x 22 slot 23.5 bar 15 h 62 |
| piles | x [800, 960] w 110 base 548 h 430, total 34px | x [80, 230] w 90 base 516 h 206 kicker 274, total 24px |
| prompt text, every tick | yes, yes | no, ticks at 1 and every 5th |

**6.4.3 Stage 2 (`cache-stage.js`).**
- `buildPlan(caching)`: per request `fresh = tokens - cached`, `miss = i > 0 && cached == 0`,
  `minutes = round(gap_seconds / 60)` (0 when null), running `freshTotal` and `allTotal`;
  `barMax = max(tokens) * 1.12`; `pileMax = niceMax(allTotal)`.
- Phases: `CARRY [0.04, 0.40]` (ghost of the previous bar slides across; on a miss it only goes
  half way and fades over `span(carry, 0.3, 0.85)` with class `is-expired`), `GROW [0.42, 0.70]`
  (fresh part grows; `+N` label above), `COUNT [0.72, 0.96]` (both piles add this request: the
  "with caching" pile adds `fresh`, the "without" pile adds `tokens`).
- The idle-gap marker (dashed line plus `gap_note` or `gap_note_short` with `{minutes}`) appears
  at the miss request over `span(p, 0.02, 0.2)` and stays.
- `aria-label`: `"s of 12 requests sent. Request n: X tokens, C read from cache, F processed at
  the full rate. Full-rate work so far: A tokens with caching, B without."`.

| Layout | wide 1200x560 | tall 400x580 |
|---|---|---|
| chart | x 60 slot 56 bar 36 h 330 base 470 kicker 44 | x 14 slot 31 bar 20 h 170 base 236 kicker 20 |
| piles | x [800, 980] w 120 base 470 h 360, 30px | x [60, 230] w 110 base 520 h 170 kicker 296, 22px |
| gap note | long | short |

**6.4.4 Controller (`tokens.js`).**
- `stats(session)`: `{total, final, ratio = total/final, count}`.
- Finding values: `final = (broad.final / focused.final).toFixed(1)`,
  `total = (broad.total / focused.total).toFixed(1)`, `broad_n`, `focused_n`. Filled into
  `compare.finding`. Stat row: `"5 to 15"`, `"<final> times"`, `"<total> times"` (the third is
  `is-key`), built with `<small>` pieces as DOM nodes (not innerHTML).
- Readout cards per session: Requests, Final context, Total input, "Total input / final
  context" (ratio, one decimal, "x").
- Stage 1 captions: `compare.captions[k]` filled with `{n, f_tokens, b_tokens, f_total, b_total,
  final, total, broad_n, focused_n}`. `f_*` values clamp to the focused session's last request.
  Unknown placeholders are left in place. `rate 0.6`.
- Stage 2 captions: template chosen as `first` (k = 0), `miss`, `rewarm` (the request after a
  miss), `hit`, or `last` (final request, overrides the others), filled with
  `{n, prev, tokens, cached, fresh, minutes, fresh_total, total, miss_tokens}`. `rate 0.5`.
- `#cache-share`: `"<round(100*(all-fresh)/all)>% of this session's <all> input tokens were read
  from cache."`; `#cache-note`: `miss_note` with `{n, tokens}`.
- The fill helper in `tokens.js:33` keeps unknown `{name}` text so `check.py` can catch it.

**6.4.5 Content (`content/tokens.json`).**

| Key | Type | Use |
|---|---|---|
| `scenario` | scenario (4 facts) | |
| `compare.title` | str | heading |
| `compare.sessions[2]` | `{id, label, prompt, requests: [{n, tokens, call, compacted: bool}]}` | focused (5) then broad (15); order matters (`[focused, broad]` destructuring) |
| `compare.finding` | str with `{final, total, broad_n, focused_n}` | finding |
| `compare.compaction_note` | str | note under the finding |
| `compare.captions[15]` | str | one per request of the longer session |
| `caching.title`, `intro`, `finding`, `miss_note` | str | text |
| `caching.explain[]` | `{term, text}` (4: What it is, Why it fits the loop, What it saves, What breaks it) | dl.explain |
| `caching.requests[12]` | `{n, tokens, cached, call, gap_seconds: int or null}` | stage 2 |
| `caching.stage` | `{chart_label, pile_label, with, without, gap_note, gap_note_short, first, hit, miss, rewarm, last}` all str | labels and caption templates |

Excerpt: `{"n": 7, "tokens": 12000, "cached": 0, "call": "run_command", "gap_seconds": 608}`.

**6.4.6 CSS.** `.tk-*` at `site.css:1551-1561` (`.tk-bar` with bottom transform origin,
`.tk-bar.is-latest`, `.tk-row.is-done`, `.tk-block`, `.tk-ghost`, `.tk-mark`, `.tk-prompt`,
`.tk-value`, `.tk-total`). `.ca-*` at `site.css:1626-1635` (`.ca-cached` pale dashed,
`.ca-fresh`, `.is-miss` danger, `.ca-ghost`, `.ca-ghost.is-expired`, `.ca-gap*`). Stat row
`site.css:1218-1223`; `.explain` `site.css:1125-1128` and `1232-1234`; `.readout-row` (`site.css:718`).
Older `.token-bar`, `.pile-block`, `.running-line` rules (`site.css:706-717`)
appear unused by the current code.

**6.4.7 Checks (`check_tokens`, `check.py:1278`).** Scenario keys; `compare` has
`title/finding/compaction_note`; finding placeholders limited to the four names; exactly two
sessions with `id/label/prompt/requests`; each request numbered `i+1` with positive `tokens` and a
`call`; `captions` length equals the longer session and placeholders come from the allowed nine;
`caching` has `title/intro/finding/explain/requests/miss_note/stage`; `stage` has all 11 keys
(`CACHE_STAGE_KEYS`) with placeholders from the allowed nine; `explain` non-empty with
`term/text`; each caching request `{n, tokens, cached}` with `0 <= cached <= tokens`.
Not checked: that the broad session equals the context replay, or that totals match the brief.

**6.4.8 Numbers.**
- Broad session: the same Module 3 Lab B run as the context lesson (identical sizes, total 20,882).
- Focused session: 425, 739, 986, 1,089, 1,273 (total 4,512), the same as Lab A "No instructions
  file". Command in `course/modules/07-token-observability/README.md:72`:
  `--scenario scenarios/investigate.json --prompt "Why is the login test failing?"`. A re-run on
  2026-12-18 gave 424, 737, 981, 1,084, 1,268 (4,494): within 0.5 percent but not identical. The
  cause was not determined (possibly a difference in the practice-app copy or environment).
- Caching session: transcribed from `course/modules/07-token-observability/examples/sample-cached-session.jsonl`
  (illustrative log). For each `api_request`: `tokens = input_tokens + cache_read_tokens +
  cache_write_tokens`, `cached = cache_read_tokens`, `gap_seconds` = difference of `ts` from the
  previous request (8 s, and 608 s before request 7), `call` = first tool call or "final answer".
  Totals: 26,240 full-rate with caching, 142,130 without.
- No script writes `tokens.json`; it was transcribed.

**6.4.9 Quiz ids.** `tokens-total-vs-final` (review set), `tokens-cache-cheap`, `tokens-reread`,
`tokens-redact`.

**6.4.10 Course link.** Module 7, `../course/modules/07-token-observability/README.md`;
curriculum `module-7`.

---

### 6.5 Choosing an extension (`extensions`, section 5 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 9.5; `docs/BUILD_SPEC.md` 6.5.

**6.5.1 Page (`sections/extensions.html`).** Ids: `timeline-scenario-heading`,
`timeline-scenario-text`, `timeline-scenario-facts`; stage `timeline-status`,
`timeline-caption`, `timeline-motion`, `timeline-scene`, `timeline-legend`, `timeline-play`,
`timeline-prev`, `timeline-next`, `timeline-seek` (`max 10`); `timeline-title`, `rules` (ul),
`timeline-note`; flow `flow-scene`, `flow-stage`, `flow-result` (hidden), `flow-question`
(inside an aria-live div), `flow-answer` with `flow-yes`, `flow-no`, `flow-path` (ol),
`flow-back`, `flow-restart`; grid `table#grid` with a visually hidden caption, `grid-status`
(aria-live); scenarios `scenarios` (ol), `scenario-score` (aria-live); a static link to
`subagents.html`; `source-note`.

**6.5.2 Timeline stage (`extensions-stage.js`).**
- `buildPlan(timeline)`: collects every `adds[]` block with its event index, sorts always-on
  blocks first, then by event. For each event: `rows` (row indexes fired), `usesAfter` (run
  counts; incremented by `times` or 1 unless `counts === false`), `adds` (block indexes), `own`
  (the subagent's own context size, carried forward), `fromOwn`, `alwaysAfter`, `usedAfter`
  (running totals).
- Drawing: a dashed `ex-plugin` outline around the member rows with `plugin.label` and (wide)
  `plugin.note`; two trigger nodes ("Model / chooses when", "Harness / runs it regardless");
  one row per `rows[]` entry wired to its trigger with a quadratic curve; the subagent's own
  context bar ("ITS OWN CONTEXT", "never sent on"); the ledger with fixed slots, group headers
  "On every request" and "Only when used" and running totals. Block height
  `minH + tokens*scale` with `minH = labelSize + 6`.
- Phases: `PULSE [0.04, 0.4]` (three dots per fired row travel from the trigger; the row turns
  `is-active` once reached), `CARRY [0.46, 0.94]` (each added block flies from its row, or from
  the subagent bar if `from_own`, to its slot, growing from 18x14; group totals count up). The
  own bar fills over `span(p, 0.4, 0.95)` when it grows.
- Row run counts: wide `"ran once"` / `"ran N times"`; tall `"×N"`. Totals: wide adds " tokens".
- `aria-label`: `"Step k of 10. <row> ran n times, ... In the context on every request: X tokens.
  Added only when used: Y tokens."`.

| Layout | wide 1200x640 | tall 400x560 |
|---|---|---|
| row box | x 400 w 300 h 58 | x 94 w 122 h 42 |
| row y | skill 122, mcp 196, subagent 270, hook 344, instructions 456 | 84, 134, 184, 234, 312 |
| model / harness node | (160,226) / (160,438), 156x92 | (44,150) / (44,296), 72x50 |
| own bar | (730,286) 112x26 | (94,376) 122x18 |
| ledger | x 900 w 240 top 96 h 448 gap 3 group gap 44 | x 240 w 148 top 66 h 430 gap 2 group gap 34 |
| label size, sub-labels | 12.5, yes | 9.5, no |

**6.5.3 Controller (`extensions.js`).**
- `createTimeline` (`:355`): fills the scenario and legend (instructions, tools, skill, subagent,
  result); `runStagePlayer` with captions where `{tokens}` = sum of the event's `adds` and
  `{own}` = `event.own`; `rate 0.5`.
- Decision flow (`createFlow`, `:49`): whole chart drawn in a 940x640 scene from node
  coordinates in content. Question boxes 230x56 (labels split into two balanced lines over 24
  characters); result pills `label.length * 8.4 + 34` wide, 40 high; elbow connectors with Yes/No
  labels. State `answers[]` and `share` (null, "yes", "no"). Taken edges and visited nodes are
  highlighted; the current node is `is-here`. When a result is reached, a connector runs to the
  share question at `flow.share_position`, and a Yes edge to the plugin pill at
  `flow.plugin_position`. Panel: "Question N" and the question text; at a result, heading, `why`,
  a trade-off list (loads, triggered, deterministic, runs_code from the mechanism) and a button
  "Compare <label> in the grid" that highlights that column, scrolls to the grid and focuses its
  header button; then the share question; then `share_yes` (label and why) or `share_no`. Back
  undoes the share answer first, then the last answer. Restart clears both. The path is also
  listed in words in `#flow-path`.
- Grid (`createGrid`, `:219`): header row of mechanism buttons, one row per attribute with a row
  button; cells of `deterministic` and `runs_code` start with a chip from `deterministic_flag` /
  `runs_flag` (`yes`, `no`, `partly`) and the sentence with a leading yes/no/partly word removed.
  Selection toggles `is-col`/`is-row` and `aria-pressed`; `#grid-status` says what is
  highlighted.
- Scenarios (`createScenarios`, `:298`): one card per scenario with a button per mechanism
  (`m.short`, class `chapter`); feedback `"Matches the recommendation. "` or
  `"Not quite: you chose <label>. "` plus the explanation; score
  `"M of A answered match the recommendation. R to go."`.

**6.5.4 Accessibility.** Flow scene label lists the answers so far and the current question or
result. Feedback is text plus a coloured edge. Grid buttons use `aria-pressed`.

**6.5.5 Content (`content/extensions.json`).**

| Key | Type | Use |
|---|---|---|
| `source_note` | str | `#source-note` |
| `rules_of_thumb[]` | str | `#rules` |
| `mechanisms[]` | `{id, label, short, what, loads, triggered, deterministic, deterministic_flag, runs_code, runs_flag}` | grid, flow results, scenario buttons; ids `instructions, skill, subagent, hook, mcp, cli, plugin` |
| `attributes[]` | `{id, label}` | grid rows: `what, loads, triggered, deterministic, runs_code` |
| `flow.start` | str | first node (`q1`) |
| `flow.nodes[]` | question `{id, type:"question", label, text, yes, no, x, y}` or result `{id, type:"result", label, mechanism, why, x, y}` | chart |
| `flow.share_question`, `share_yes {label, mechanism, why}`, `share_no`, `share_position [x,y]`, `plugin_position [x,y]` | | share step |
| `scenarios[]` | `{id, text, answer: [mechanism ids], explanation}` | 7 cards |
| `timeline.title`, `scenario`, `source_note` | | stage texts |
| `timeline.rows[]` | `{id, label, trigger: "model"|"harness", when}` | 5 rows: skill, mcp, subagent, hook, instructions |
| `timeline.plugin` | `{label, note, members: [row ids]}` | outline |
| `timeline.events[]` | `{trigger, rows: [ids], counts?: bool, times?: int, adds?: [{id, row, role, label, tokens, always: bool}], own?: int, from_own?: bool, caption}` | 10 events |
| `steps` | `[]` | required only |

Excerpt: `{"trigger": "model", "rows": ["mcp"], "times": 3, "adds": [{"id": "mcp-results",
"row": "mcp", "role": "result", "label": "Query results", "tokens": 109, "always": false}],
"caption": "..."}`. Totals: always-on 193 + 50 + 145 + 28 = 416; on use 171 + 55 + 109 + 72 = 407;
own context 740.

**6.5.6 CSS.** Stage: `.ex-*` at `site.css:1563-1581` (`.ex-plugin` dashed outline,
`.ex-trigger-shape`, `.ex-model`/`.ex-harness` stroke colours, `.ex-row-shape`,
`.ex-row.is-used.ex-by-*`, `.ex-row.is-active` width 4, `.ex-uses`, `.stage-wire.is-live`,
`.ex-pulse-model`/`-harness`, `.ex-group`, `.ex-group-number`, `.ex-own`). Flow
`site.css:721-743` (`.flow-edge`, `.flow-arrow`, `.flow-node.is-question/-result/-share/-visited/-here`,
`.flow-question`, `.flow-path`, `.tradeoffs`, `.share-answer`, `.rules`). Grid `site.css:745-764`
(`.grid`, `.grid-select`, `.is-col`, `.is-row`, `.flag-yes/-no/-partly`). Scenarios
`site.css:766-775` (`.scenarios` two columns, `.feedback.is-right/-wrong`, `.chapter[aria-pressed]`).

**6.5.7 Checks (`check_extensions`, `check.py:1232`; `check_extensions_timeline`, `:1178`).**
- Each mechanism has `id, label, short` and one string per attribute id.
- Each flow node has `type, label, x (int), y (int)`; questions' `yes`/`no` point at known nodes;
  results name a known mechanism; every path from `start` ends at a result with no loop;
  `share_yes.mechanism` is known.
- Each scenario has `id, text, answer (list), explanation`; answers are known mechanisms.
- Timeline has `title, scenario, rows, plugin, events, source_note`; rows have
  `id, label, trigger, when` and `trigger` in `{model, harness}`; plugin members are known rows.
- Every `adds[j]` has `id, row, role, label, tokens (int), always (bool)`, a known row, and
  **`tokens` equal to the measured figure for its `id`**: `inside-extensions.json`
  `session.always[*].tokens` and `session.events[*].tokens` by id, plus `mcp-results` (sum of MCP
  result events: 32 + 38 + 39 = 109), `own` (sum of `ctx: "sub"` events: 740) and
  `instructions` (`context.json` `lab_a.runs[1].instructions_tokens`: 193).
- `event.own` must equal the measured `own`. Caption placeholders: only `{tokens}` (if the event
  adds) and `{own}` (if it has `own`).
- Not checked: `x`/`y` overlaps in the flow drawing; that `scenarios` has seven items.

**6.5.8 Numbers.** Measured sizes reused from lesson 6 and from Lab A (the order of events is
scripted, as the page says). Re-running `measure_inside_extensions.py` can change lesson 6
numbers and so break this lesson's check until the timeline is updated.

**6.5.9 Quiz ids.** `ext-formatter` (review set), `ext-cli-vs-mcp`, `ext-plugin-cost`,
`ext-tool-injection`.

**6.5.10 Course link.** Module 5, `../course/modules/05-extensibility/README.md` (page text
"Module 5, Extending a harness"). Curriculum `module-5` points at `inside-extensions`, not here.

---

### 6.6 Inside an extension (`inside-extensions`, section 6 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 9.6; `docs/BUILD_SPEC.md` 6.7 (detailed per-lens step list).

**6.6.1 Page (`sections/inside-extensions.html`).** Stage `section.stage.ix-stage`:
`lens-tabs` (`role=tablist`), `lens-status`, `lens-text` (aria-live), `lens-motion`,
`lens-scene` (`role=tabpanel`, `aria-labelledby` set to the selected tab), `lens-legend`,
`lens-play`, `lens-back`, `lens-next`, `lens-seek` (`max 28`). Detail block: `lens-intro`,
meter `lens-meter` with `meter-always`, `meter-conv`, `meter-total`, `meter-sub-label` and
`meter-sub` (both hidden unless a subagent window is open), wire panel `wire-title`,
`lens-wire` (`tabindex 0`). Ledger: `ledger-toggles` (`role=group`), `ledger-scale` (range 1 to
40, step 1) and `ledger-scale-out`, `ledger-scene`, `ledger-legend`, `ledger-summary` and
`ledger-breakeven` (aria-live), readouts `ledger-requests`, `ledger-total`, `ledger-delta`,
`ledger-final`, `ledger-sub`, `ledger-parts-title`, `ledger-parts` (`tabindex 0`). Static link
to `subagents.html`; `source-note`.

**6.6.2 Data model (`inside-extensions.js:31-124`).**
- `active(when, on)`: `null` always; `"x"` when x is on; `"!x"` when x is off.
- `composeDetailed(session, on, scale)`: always-on blocks active for `on`; walk events; skip
  inactive; `tokens = round(tokens*scale)` if `scales`; `ctx: "sub"` events add to the
  subagent's running conversation and, on `request_after`, count one sub request sending the
  whole sub conversation; main events append to `conv`, and on `request_after` record a request
  `{always, conv, alwaysTotal, convTotal, total}`.
- `contextAt(session, at, on)` (scene state): always-on blocks, except `mcp-tools` when
  `at === "start"` (tools not listed yet); main and sub events up to and including event id
  `at`; `subState` none/open/done (done once `summary` is in); `skillLoaded` once `skill-body`
  is in.
- `fill(text, data)`: replaces `{dotted.path}` with a formatted number from the whole content;
  non-numbers stay as `{path}`.

**6.6.3 Lenses as one timeline.** `flat` = every step of every lens in order (8 + 7 + 6 + 7 = 28);
`starts` = first flat index per lens. One horizontal scale for all steps: `maxTokens` = largest
`alwaysTotal + convTotal` over all steps. The clock is created directly with
`createClock(els.scene, {end: 28, render, ...callbacks})` inside `runStagePlayer`'s `mount`, with
`watch: els.scene` (autoplay watches the picture, not the whole section), `rate 0.45`,
`caption(k) = fill(step.text)`, `status(k) = "Step i of n"` within the lens.

`render(t)`: if the step index changed, `drawStep(k)` redraws the whole scene at rest
(`drawScene`), sets the scene label, builds the step's effect, updates tabs
(`aria-selected`, roving `tabIndex`), intro, meter and wire panel. Then `effect(p)` applies the
motion. At `p = 1` the picture equals the resting state.

Step `state` fields: `at` (event id or `"start"`), `focus` (lens id, `hook`, an event id or an
always-block id), `effect`, optional `combo` (list of enabled mechanisms; default all three).
Optional `wire` (list of indexes into `measured.wire`).

Effects (`buildEffect`, `:394`):

| Effect | Motion |
|---|---|
| `launch` | MCP box rises in (`span 0.05-0.5`); pipes draw by dash offset (`0.45-0.9`) |
| `packet`, `drop-in`, `refuse` | wire packets travel the out or in pipe one after another over `[0.05, 0.55]` (or to 0.08 with none); focused bar segments drop in (from 46 px above) until 0.95 (0.8 for refuse); refuse shakes over `0.8-0.98` and its reply packet is red |
| `unfold` | focused segments scale in x from the left over `0.08-0.9` |
| `condense` | a ghost bar as wide as `full_tokens / condensed_tokens` times the segment shrinks into it (`0.45-0.75`) with a label of full characters and tokens; segment drops in `0.75-0.95` |
| `split` | the subagent box grows out from the main side (`0.08-0.85`) |
| `sub-grow` | subagent window segments drop in one after another |
| `collapse` | a ghost of the subagent box shrinks onto the summary segment (`0.05-0.7`); segment drops in after |
| `unpack` | `practice-toolkit` package appears; four chips (skill, subagent, hook, MCP server) drop in one by one; the package stays |
| `fly` | the four chips fly to where they live and fade; focused segments drop in at `0.7-0.95` |
| `hook-fire` | the hook pill pulses twice |
| `toggle-off` | ghosts of the plugin's always-on blocks fall out of the bar |
| `none` | no motion |

Scene (`drawScene`, `:174`): You circle, Harness box with a `PreToolUse hook` pill (drawn absent
unless all three mechanisms are on), Model box, request and reply arrows, "Outside the model"
lane, `practice-db` MCP box with stdin/stdout pipes, `skills/` box (text changes once the body is
loaded), `test-reviewer` subagent box (wide: tool chips Read, Grep, Glob allowed and Edit, Write,
Bash struck through, plus "Edit, Write, Bash: locked"; open: its own context bar), and the
context bar with segments, brackets "on every request: N tokens" and "conversation so far: N
tokens", and a callout for the focused blocks. Segment labels appear when wider than 92 units.

Wire panel (`renderWire`, `:532`), first match wins: step `wire` indexes (captions
"harness to server: <method>" / "server to harness: reply to <method>", red when the line
contains `"isError": true`); `condense` (full and condensed test output); `unpack`
(`plugin.manifest`); `fly` (`hooks_json`, `mcp_json`); `hook-fire` (each recorded run and the
blocked example's stderr); focus `skill-listing` or `skill` with no event (`skill.listing`);
`agent-listing` (`subagent.listing`); `split` or subagent focus at `summary`
(`subagent.system_prompt`); an event with `show` (title "<label> (recorded)" or "(scripted)").

Committed lens steps (state `at` / `focus` / `effect`, wire):
- mcp (8): start/mcp/launch; start/mcp/packet [0,1,2]; task/mcp-tools/drop-in [3,4];
  q-empty-call/mcp/packet [5]; q-empty-out/q-empty-out/drop-in [6]; q-logins-out/q-logins-out/drop-in
  [7,8]; q-update-out/q-update-out/refuse [9,10]; q-update-out/mcp/none.
- skill (7): task/skill-listing/drop-in; use-skill/skill/none; skill-body/skill-body/unfold;
  run-triage/skill/none; triage-out/triage-out/condense; rerun-out/skill/none (twice).
- subagent (6): task/agent-listing/drop-in; delegate/subagent/none; sub-task/subagent/split;
  sub-grep-out/subagent/sub-grow; summary/summary/collapse; summary/subagent/none.
- plugin (7): start (combo []) /plugin/unpack; task/plugin/fly; task/hook/fly;
  edit-test-out/hook/hook-fire; edit-test-out/plugin/none; task (combo []) /plugin/toggle-off;
  task/plugin/none.

**6.6.4 Layouts.** `WIDE` (`:128`): viewBox 1200x570; you (64,95) r 34; harness (140,30) 300x130;
hook (160,120) 260x28; model (780,36) 260x118; lane y 190 from x 40 to 1160; mcp (140,222)
300x100; pipes at x 250 and 320 between y 160 and 222; skills (470,222) 260x100; sub (760,214)
400x156; bar (40,440) 1120x44; package (230,366) 180x44. `TALL` (`:143`): viewBox 400x438; you
(30,44) r 22; harness (66,8) 186x72; hook (76,50) 166x22; model (296,8) 96x72; lane y 96; mcp
(8,112) 124x74; pipes x 88 and 112 between y 80 and 112; skills (138,112) 124x74; sub (268,112)
124x74; bar (8,300) 384x40; package (200,218) 150x36. A tall scene gets class `ix-tall` and
shorter labels. Layout is chosen in `drawStep` by `els.scene.clientWidth < 620`; a
`ResizeObserver` forces a redraw when crossing.

**6.6.5 Interactions beyond the player.**
- Tabs follow the ARIA tabs pattern: click or Left/Right (wrapping) calls
  `player.jumpTo(starts[lens])` and moves focus to the new tab.
- Space on the stage section (not on a button, input or link) clicks Play.
- Ledger toggles: MCP server, Skill, Subagent, and "Plugin: all three, plus the hook" (on if all
  three on; toggling it turns all on or all off). `aria-pressed` on each.
- Test-suite size slider (badge "Illustrative"): scales events with `scales: true`
  (`tests-out`, `rerun-full-out`). Output text `"1x: the practice app as measured (full test
  output N tokens)"` or `"Kx the practice app: full test output about N tokens"`.
- Chart (`drawLedger`, `:887`): viewBox 1000x380, plot (70,30) 900x290; gridlines at 50 and 100
  percent of `yMax`; `yMax` = largest request over all eight combinations at the current scale,
  so toggling never rescales. Each bar stacks always-on blocks by role, then one `ix-conv`
  segment for the conversation. Bars are `role=button tabindex=-1` with an `aria-label`;
  click selects. Left/Right on the ledger section moves the selection.
- Readouts: requests, total input, delta against no extensions (`"the same"`, `+N`, `-N`),
  final context, subagent input (`"N tokens over R requests"` or `"none"`).
- Summary: `"With <list> enabled, every request carries N tokens of descriptions and tool
  definitions before any work happens."` or the no-extension sentence.
- Break-even (`breakEven`, `:812`): smallest scale k in 1..40 where total input with the skill is
  at most total input without it (other toggles as set). Text for k = 1, k found, or none.
- Parts list for the selected request: always-on items get `is-always`.

**6.6.6 Accessibility.** Scene label from `describe()`: lens and step, context size split into
always-on and conversation (or "Before the first request ..."), enabled mechanisms, subagent
state. Locked tools are struck through and also named in text. Roles `skill` and `subagent`
carry dashed and dotted strokes so they are not colour-only. Chart label: request count, total
input, final request, selected request.

**6.6.7 Content (`content/inside-extensions.json`).** Hand-written keys: `id`, `concept`,
`module_link`, `source_note`, `scenario` (facts may contain `{task}`, replaced by `task` in
`main()`), `lenses`, `takeaways`. Generated keys (by the measurement script): `task`,
`measured`, `session`, `ledger`.

| Key | Shape |
|---|---|
| `lenses[]` | `{id, label, intro, steps: [{text, state: {at, focus, effect, combo?}, wire?: [int]}]}`; ids in order `mcp, skill, subagent, plugin` |
| `measured.estimator` | str |
| `measured.skill` | `{listing, listing_tokens, body, body_tokens, source}` |
| `measured.subagent` | `{listing, listing_tokens, system_prompt, system_tokens, tools_allowed[], tools_locked[], source}` |
| `measured.mcp` | `{server, tool_defs_tokens, tools_list_tokens, tool_names[], source}` |
| `measured.hook` | `{event, matcher, context_tokens, runs: [{file, exit_code, stderr}], blocked_example: {file, exit_code, stderr}, source}` |
| `measured.plugin` | `{manifest, hooks_json, mcp_json, always_tokens}` |
| `measured.triage` | `{full_chars, full_tokens, condensed_chars, condensed_tokens, full_text, condensed_text}` |
| `measured.wire[]` | `{dir: "out"|"in", method, line}` (11 entries: initialize out/in, notifications/initialized out, tools/list out/in, three tools/call out/in) |
| `measured.claude_code_reported` | `{source, always_on, skill {always_on, on_invoke}, subagent {always_on, on_invoke}, note}` (typed in the script, from Module 5 Lab D) |
| `session.always` | map id to `{role, label, tokens, when, mechanism?}`: `system` 64, `tools` 297, `mcp-tools` 145 (`when mcp`), `skill-listing` 50, `agent-listing` 28 |
| `session.events[]` | `{id, ctx: "main"|"sub", role, label, tokens, when, request_after, scripted, mechanism, scales, show}` (38 events) |
| `ledger.expected` | map from combination key (`none`, `mcp`, `skill`, `subagent`, `mcp,skill`, ..., `mcp,skill,subagent`) to `{requests, request_sizes[], total_input, final_context, sub_requests, sub_input}` |

Placeholders used in lens text resolve against the whole file (for example
`{measured.skill.body_tokens}`, `{measured.triage.full_chars}`,
`{measured.claude_code_reported.always_on}`).

Committed ledger: none 8 requests / 8,694 total; all three 11 requests / 14,228 total, final
1,877, subagent 3 requests / 1,588.

**6.6.8 Measurement script (`tools/measure_inside_extensions.py`).**
- Usage: `python3 tools/measure_inside_extensions.py [--course ../course]` (run from
  `harness-site/`; default course is `<repo>/course`). Standard library only; needs `git` and
  `bash` (practice-app `setup.sh`).
- Steps: import `estimate_tokens` (`len(json.dumps(obj)) // 4`, minimum 1) and `harness`
  (`BASE_INSTRUCTIONS`, `TOOL_DEFINITIONS`) from `course/mini-harness`; read the plugin's
  `SKILL.md` and `agents/test-reviewer.md` (front matter split by `---`); create a fresh
  practice-app in a temp dir; run `run_tests.py` and the skill's `failures.py`; drive
  `examples/mcp-server/practice_db_server.py` over stdio with six JSON-RPC messages, recording
  each line verbatim; run the `no_test_weakening.py` hook on the two real edits and on one
  weakening edit; apply the edits; re-run tests and triage; grep tests for skips; build every
  event as the request block it would be and estimate its tokens; compute `ledger.expected` for
  all eight combinations with `compose()`.
- Determinism: temp paths are replaced by `~/practice-app`; `"ts": <float>` is pinned to
  `1790000000.0`.
- Output: rewrites `content/inside-extensions.json`, keeping every key it does not own and
  replacing `task`, `measured`, `session`, `ledger`. Writes JSON with `indent=2`,
  `ensure_ascii=False`, trailing newline. Prints a summary.
- What is scripted (not recorded): the model's tool calls and text, the delegation text, the
  subagent's summary and the final answer (events with `scripted: true`), and the order.

**6.6.9 CSS.** Prefix `ix-` (`site.css:841-910`): `.ix-stage .tabs`, scene text sizes
(`.ix-box-title`, `.ix-small`, `.ix-bar-title`, `.ix-callout`, `.ix-seg-label`) with `.ix-tall`
variants, `.ix-detail` grid (stacks under 760 px; tabs no-wrap and smaller), `.ix-box`,
`.ix-harness`, `.ix-model`, `.is-absent` (opacity 0.12), `.is-focus`, `.ix-hook-pill`,
`.ix-lane-rule`, `.ix-pipe`, `.ix-packet(.is-error)`, `.ix-chip(.is-locked)` (line-through),
`.ix-sub.is-open`, `.ix-bar-track`, `.ix-seg.is-dim/.is-focus`, `.ix-seg.role-skill` (dash 4 2),
`.ix-seg.role-subagent` (dash 1 2), `.ix-bracket`, `.ix-callout-line`, `.ix-ghost(.is-sub)`,
`.ix-package`, `.ix-part`, `.ix-conv`, `.ix-meter`, `.ix-wire*` (wire box max-height 300 and
scrolls), `.ix-controls`, `.ix-scale`, `.ix-parts`. Tabs `.tabs`/`.tab` at `site.css:602-623`.

**6.6.10 Checks (`check_inside_extensions`, `check.py:1106`).**
- Event ids unique. Every event and always block has a role in `CONTENT_ROLES | {skill,
  subagent}`, a `when` in `{None, mcp, skill, subagent, !mcp, !skill, !subagent}` and a
  non-negative int `tokens`. Every event's `ctx` is `main` or `sub`.
- For all eight combinations, `ledger.expected[key]` exists and equals
  `compose(session, combo)` (imported from the measurement script).
- `measured.triage.<kind>_chars == len(<kind>_text)` for full and condensed.
- `measured.plugin.always_tokens` equals `mcp-tools + skill-listing + agent-listing` tokens (223).
- Lens ids exactly `mcp, skill, subagent, plugin` in that order. Every step has `text` and
  `state`; `state.at` is `start` or an event id; `focus` is a lens id, `hook`, an event id or an
  always id; `effect` is in `INSIDE_EFFECTS`; `combo` names only known mechanisms; every `wire`
  index is in range; every `{placeholder}` resolves to a number.
- Not checked by Python: that the JS `composeDetailed` agrees with `compose()` (it mirrors it by
  hand; no test calls `composeLedger`). Python `round()` rounds halves to even and JS
  `Math.round` rounds them up; with the slider's integer scales this never matters.

**6.6.11 Numbers.** Measured as above. `claude_code_reported` (119 always-on; skill 80 / 190;
subagent 40 / 130) is a constant in the script, cited to Module 5 Lab D, shown once and labelled.

**6.6.12 Quiz ids.** `inside-mcp-defs`, `inside-skill-always`, `inside-subagent-return` (review
set), `inside-hook-cost`.

**6.6.13 Course link.** Module 5, `../course/modules/05-extensibility/README.md`; curriculum
`module-5` points here.

---

### 6.7 Subagents (`subagents`, section 7 of 14)

Intent: `docs/SITE_REBUILD_BRIEF.md` 9.7; `docs/BUILD_SPEC.md` 6.12.

**6.7.1 Page (`sections/subagents.html`).** Scenario (`fillScenario` ids); stage
`subagents-status`, `subagents-caption`, `subagents-motion`, `subagents-scene`,
`subagents-legend`, `subagents-play`, `subagents-prev`, `subagents-next`, `subagents-seek`
(`max 8`); cost `cost-title`, `cost-intro`, `table.store-table.cost-table` with `cost-head` and
`cost-body`, `cost-finding`, `cost-note`; when `when-title`, `use-title`, `use-list`,
`avoid-title`, `avoid-list`; brief `brief-title`, `brief-intro`, `brief-weak-label`,
`brief-weak`, `brief-weak-note`, `brief-strong-label`, `brief-strong`, `brief-strong-note`,
`brief-checklist-title`, `brief-checklist`; caveats `caveats-title`, `caveats-intro`,
`caveats-list`; practice `practice-title`, `practice-intro`, `practice-list`, `practice-score`
(aria-live); source note in `subagents-note` (not `source-note`).

**6.7.2 Cost model (`costs`, `subagents-stage.js:55`).**
- `readingCost(base, tokens, results) = sum over i = 0..results of (base + tokens * i / results)`:
  one request per result plus one, each sending the whole window, no caching.
- `mainBase` = main fixed tokens + request tokens.
- Delegated: `peakWith = mainBase + sum(briefs) + sum(summaries)`;
  `totalWith = mainBase + peakWith + sum over jobs of readingCost(job fixed + brief, reads.tokens, reads.results)`
  (two main requests plus each subagent's loop).
- Kept: `held` starts at `mainBase`; for each job add `readingCost(held, reads.tokens,
  reads.results)` minus `held` for jobs after the first (the opening request is counted once);
  then `held += reads.tokens`. `peakWithout = held`.
- The small job uses the same function with `small_job` (`fixed` is a number here).
- Committed results (verified by running `costs()` in Node): `mainBase` 1,560; session
  `peakWith` 2,510, `peakWithout` 19,560, `totalWith` 88,820, `totalWithout` 153,840; small job
  `totalWith` 5,490, `totalWithout` 3,520.

**6.7.3 Plan and stage.** `buildPlan(stage, events)` (`:82`):
- Windows: main (blocks: fixed..., request, one brief per job, one summary (`role: "report"`)
  per job, follow-up) and one per job (fixed..., brief, reads). Each block has an `on` event key
  (`ask`, `brief`, `return`, `followup`, `start`, `read:<job>`).
- Per event: `total` input processed so far (`ask` adds `mainBase`; each `read` adds that job's
  `readingCost`; `answer` adds `peakWith`); `sizes` (block size if its `on` has happened);
  window `state` (main always 2; subagents 0 not there, 1 waiting after `brief`, 2 working after
  `start`, 3 discarded after `return`); `ghost` after `answer`.
- `values` for placeholders: `peak_with`, `peak_without`, `total_with`, `total_without`,
  `small_with`, `small_without` (formatted). `caption(k)` fills an event caption; unknown names
  become empty strings.

Render (`:209`): `fly = ease(span(p, 0.1, 0.55))` moves a square along the wire (out for
`brief`, back for `return`); `grow` is `span(0.5, 0.9)` for travel events else
`span(0.12, 0.88)`; on `brief` the main window grows early (`0.02-0.3`). Block heights
`max(3, size*scale)` with `scale = height / limit`; labels only if they fit. Window opacity
levels: 0, 0.55 waiting, 1 working, 0.28 discarded, crossfaded (discard fades over `0.6-0.95`).
Footer `labels.window` with `{tokens}`; centre note `labels.waiting` or `labels.discarded`. The
counter interpolates `total`. The ghost (dashed line at `peakWithout` with
`labels.without`) fades in on `answer` over `0.35-0.8`. On `followup` (p > 0.3) the SVG gets
`is-followup` and the summaries are outlined. `rate(k) = kind === "read" ? 0.3 : 0.4`.

**6.7.4 Layouts (`subagents-stage.js:26-41`).**

| Key | wide 1200x640 | tall 400x560 |
|---|---|---|
| windows | top 172, height 372, width 290, pad 12 | top 150, height 340, width 112, pad 6 |
| window x | left 70, main 455, right 840 | left 12, main 144, right 276 |
| total counter | x 600, kicker 34, number 86, 54px | x 200, 22, 62, 36px |
| sizes | title 15, label 12.5, foot 13, dot 7 | 10.5, 9.5, 10, 5 |

In tall layout window titles split at ": " onto two lines and the ghost label onto two lines.
This stage does not set `preserveAspectRatio` itself (unlike the others).

**6.7.5 Other interactions.** Cost table: three rows (`rows.peak`, `rows.total`, `rows.small`),
columns Kept and Delegated; the lower value gets class `is-lower` (no CSS rule styles it).
`cost.finding` filled with the six values. Guidance lists render `{title, text}` items with the
title bold. Practice: one button per `practice.choices` entry (class `chapter`), feedback
`practice.right` or `practice.wrong` plus explanation, score from `practice.score` with
`{matched, answered, left}`.

**6.7.6 Accessibility.** Stage label: the current caption, `"<labels.total>: N tokens."` and
each window's state or size. It is updated only when `p >= 0.9` (and once at first draw), so it
describes settled states. Legend swatches are built in `subagents.js` from `stage.legend`
(`report` uses class `sa-report`).

**6.7.7 Content (`content/subagents.json`).**

| Key | Shape |
|---|---|
| `scenario` | scenario |
| `stage.limit` | int (20000) |
| `stage.main` | `{label, fixed: [{role, label, tokens}], request: {label, tokens}, followup: {label, tokens}}` |
| `stage.jobs[2]` | `{id, label, fixed: [{role, label, tokens}], brief: int, reads: {label, tokens, results}, summary: int}` (reader: 12,000 in 8 results, summary 350; records: 6,000 in 5, summary 300) |
| `stage.small_job` | `{label, brief, fixed, tokens, results, summary}` all int except label |
| `stage.labels` | `{total, tokens, window, waiting, discarded, brief, summary, without, limit}` (`window` and `without` take `{tokens}`; `limit` is required but unused by the code) |
| `stage.legend[]` | `{role, label}` |
| `events[8]` | `{kind, job?, caption}`; kinds in order ask, brief, start, read (reader), read (records), return, answer, followup |
| `cost` | `{title, intro, columns[3], rows {peak, total, small}, finding, note}` |
| `when` | `{title, use_title, use[{title,text}] (5), avoid_title, avoid[] (6)}` |
| `brief` | `{title, intro, weak_label, weak, weak_note, strong_label, strong, strong_note, checklist_title, checklist[] (6)}` |
| `caveats` | `{title, intro, items[{title, text}] (9)}` |
| `practice` | `{title, intro, choices {delegate, keep}, right, wrong, score, items[{id, text, answer, explanation}] (6)}` |

Excerpt: `{"kind": "answer", "caption": "The model answers from the two summaries. The main window
holds {peak_with} tokens. Had it done all the reading itself, it would hold {peak_without}, close
to its limit."}`.

**6.7.8 CSS.** Prefix `sa-` (`site.css:1757-1776`): `.sa-frame`, `.sa-window.is-main`,
`.is-waiting`/`.is-discarded` (dashed frame; discarded blocks use the summary colour and hide
labels), `.sa-title`, `.sa-foot`, `.sa-note`, `.sa-block`, `.sa-report`, `.sa-wire(.is-live)`,
`.sa-dot(.is-report)` (`.is-brief` has no rule and keeps the default `--role-model` fill),
`.sa-ghost*`, `.sa-svg.is-followup`. Page blocks: `.when-grid` (`site.css:1812-1813`),
`.store-table` (`site.css:1602-1609`, shared with the storage lesson). `.brief-card`,
`.cost-table`, `.cost-finding`, `.practice-item` have no dedicated rules found.

**6.7.9 Checks (`check_subagents`, `check.py:233`).** Scenario keys; `stage` keys and types;
`main` keys; `small_job` int keys; all nine `labels`; exactly two jobs with their keys;
`reads.results >= 1` and `reads.tokens > 0`; each job's own window (fixed + brief + reads) within
`limit`; main base plus all reads within `limit` (so the ghost line stays inside the drawing);
exactly one each of `ask, brief, start, return, answer`; kinds within the seven; `read` events
name a known job; caption and `cost.finding` placeholders only from `SUBAGENT_VARS`; `cost` keys
with three columns and `rows {peak, total, small}`; `when`, `caveats` and their items; `brief`
keys; `practice` keys and each item's `answer` is a key of `choices`.

**6.7.10 Numbers.** Illustrative round numbers written for the page; every figure in text is
computed by `costs()`. The source note says caching is ignored and real sessions vary.

**6.7.11 Quiz ids.** `sub-sees-brief`, `sub-detail-gone` (review set), `sub-small-job`,
`sub-summary-claim`.

**6.7.12 Course link.** Module 5, `../course/modules/05-extensibility/README.md` (Lab C).

---

## 7. Configuration

- No environment variables. The pages are static and read `content/<id>.json` over HTTP
  (`python3 harness-site/tools/serve.py`, see the shared-modules reference).
- Per-viewer state: theme in `localStorage` `harness-theme` (head script); progress is handled by
  `common.js`. Lessons 1 to 7 store nothing of their own.
- Reduced motion: honoured through `prefers-reduced-motion`; each stage's "Turn on motion"
  button overrides it for that stage only (state not persisted).
- Measurement script: `--course <path>` (default `<repo>/course`).

---

## 8. Tests and checks

| What | How to run | Covers |
|---|---|---|
| `harness-site/tools/check.py` | `python3 harness-site/tools/check.py` (standard library; exits non-zero on error) | Section 6.x.8 rules above; HTML references, labels on svg/img/buttons, no absolute URLs, no pictographs, banned wording, JS imports resolve; quizzes (3 to 4 per section, answer in range, longest-choice bias, review covers every section). Passed on 2026-12-18 with 0 warnings. |
| Lesson 3 and 4 numbers | Re-run the course commands in 6.3.9 and 6.4.8 with the mock backend | Manual comparison; no script. |
| Lesson 6 numbers | `python3 harness-site/tools/measure_inside_extensions.py` then `check.py` | Regenerates and validates. It rewrites the content file. |
| Lesson 7 numbers | Import `costs` from `subagents-stage.js` in Node (stub `globalThis.window`) | Manual. |

Not covered by any automated test: rendering, animation timing, layouts at phone width, the
loop's `buildSession` arithmetic against the brief's figures (172 ... 1,090), the caching totals,
`composeDetailed` against `compose()`, keyboard behaviour, and every stage's `aria-label`.
`docs/SITE_REBUILD_BRIEF.md` section 12 lists the manual browser checks.

---

## 9. Invariants and rules to keep

1. Each stage's picture is a pure function of `t`; nothing is created per frame except pooled
   dots; rest points show the previous event finished.
2. The loop counter always equals the sum of the "What does the model see?" list (both come from
   `snapshot.current`).
3. Context: `sum(parts) + sum(results.tokens) == reported` for every request; `threshold` is a
   JSON float.
4. Tokens: exactly two sessions, focused first; `captions` length equals the longer session;
   `0 <= cached <= tokens`; a miss is a request after the first with `cached == 0`.
5. Extensions: every timeline block size equals the measured figure in
   `inside-extensions.json` or `context.json`; the decision flow is a loop-free tree whose leaves
   are results naming known mechanisms.
6. Inside an extension: `ledger.expected` equals `compose()` for all eight combinations; lens order
   `mcp, skill, subagent, plugin`; JS `composeDetailed` must mirror Python `compose()` exactly.
   Generated keys (`task`, `measured`, `session`, `ledger`) are written only by the script; wire
   lines are verbatim recordings.
7. Subagents: exactly two jobs; every number in text comes from `costs()` placeholders; sizes stay
   labelled illustrative; product-specific limits are not stated as general facts.
8. Anatomy: components are exactly the six drawn by `scene.js` `COMPONENTS`; paths join up, use
   only drawable hops, visit all six parts, and return to you before the alone event.
9. Every page keeps its badge truthful (Measured versus Illustrative) and its source note.
10. Every lesson has 3 to 4 quiz questions (currently 4) and at least one in the review set.
11. No absolute URLs, no pictographic characters, no word describing the audience as novices.

---

## 10. Gaps, ambiguities and decisions not to take alone

- **Brief vs data, `compacted`.** The brief (section 10) says `compacted` is present only on
  compacting requests; the data has `"compacted": null` elsewhere. The code treats both the same.
  Keep `null` or omit; do not change the code's truthiness test.
- **BUILD_SPEC 6.4 is stale** on the caching view (it says a bar chart with labelled axes; the
  code is a stage without axes).
- **Focused session reproduction.** A re-run gave 4,494 total, not 4,512 (see 6.4.8). The cause is
  not determined. Do not "correct" the content without the course owner; it also equals Lab A's
  first row, and the finding ratios depend on it.
- **No generator** for `context.json` and `tokens.json`; they were transcribed from runs and from
  the Module 7 sample log. If the course scenarios change, these files will not follow.
- **`loop.json` `tokens_per_block`** is required by the validator and unused by the code.
- **`context.js` `replay-intro` hazard.** `main()` writes `part.intro` into `#replay-intro` if
  `replay.intro` exists, but the page has no such element; adding an `intro` to `replay` would
  throw. Either add the element or do not add the key.
- **Unused or unstyled classes.** `.tour-*`, `.token-bar`, `.pile-block`, `.history-bar`,
  `.result-node` rules seem unused; `is-lower`, `.brief-card`, `.cost-table`, `.sa-dot.is-brief`
  have no rules. Not determined whether other pages rely on the old rules; check before deleting.
- **Loop controller duplication.** `loop.js` reimplements the player (different dwell:
  `max(1400, 170 x words)` versus the player's `max(700, 110 x words)`, a separate tour caption
  scale). Converging it on `runStagePlayer` is a design decision; the two-scale captions would
  need a player extension.
- **JS and Python compose duplication** (lesson 6): kept in step by hand only.
- **Cross-lesson coupling:** re-measuring lesson 6 can fail lesson 5's checks; changing
  `anatomy.json` changes the landing page hero.
- **Curriculum:** no module entry links to anatomy, extensions or subagents; `module-5` links to
  inside-extensions. Whether that is intended is not stated.
- **Quiz count wording:** `ENTERPRISE_REBUILD.md` 6.4 says four questions per lesson; the
  checker allows 3 to 4.

---

## 11. Rebuild checklist

Do these in order; run `python3 harness-site/tools/check.py` after each step.

1. Confirm shared modules exist and behave as their reference describes (`common.js`,
   `scene.js`, `stage-clock.js`, `stage-player.js`, `present.js`, `quiz.js`), and that `site.css`
   has the stage frame rules (`.stage`, `.stage-pin`, `.stage-inner`, `.stage-scene`,
   `.stage-seek`, `.stage-caption-text.is-fresh`).
2. Restore or write the seven content files with the shapes in 6.x.7. Check: `check.py` content
   group passes.
3. For each lesson, write the page from the skeleton in 3.1 and the ids in 6.x.1. Check: HTML
   reference and labelling group passes; every `data-finding` has text.
4. Anatomy: `anatomy-stage.js` with the layout table and route rules, then `anatomy.js` (player,
   sandbox, model-only). Check: step through 12 events; every part is visited; the sandbox works
   with Tab, Enter and Space; model-only removes faded parts from the tab order.
5. Loop: `buildSession` first; verify requests 172, 462, 730, 900, 1,090 (total 3,354). Then
   `loop-stage.js`, then the controller (tour, events, seen panel, predict). Check: the counter
   equals the seen total at every event; Back restores the previous state.
6. Context: `buildPlan` then `mountContextStage`, then `context.js` with Lab A. Check: each step
   shows the reported size; four compactions; banner and hatching appear; Lab A shows three runs.
7. Tokens: `tokens-stage.js`, `cache-stage.js`, then `tokens.js`. Check: pile totals equal the
   running sums (4,512 and 20,882); caching piles end at 26,240 and 142,130; request 7 is the miss
   and its caption uses the `miss` template, request 8 `rewarm`, request 12 `last`.
8. Extensions: `extensions-stage.js` (ledger totals 416 and 407, own 740), then flow, grid and
   scenarios. Check: every flow path ends at a result; Back and Restart work at every point; the
   "Compare in the grid" button highlights and focuses the column.
9. Inside an extension: if the course is available, run `measure_inside_extensions.py`; otherwise
   keep the committed generated keys. Then write the data model (`composeDetailed`, `contextAt`),
   scene, effects, wire panel, lenses (28 steps) and ledger. Check: `check.py` ledger comparison
   passes; in Node, `composeLedger(session, combo)` equals `ledger.expected[combo]` for all eight
   combinations; tabs move with Left and Right; Space plays; with reduced motion no step is
   half drawn.
10. Subagents: `costs()` first; verify 2,510 / 19,560 / 88,820 / 153,840 / 5,490 / 3,520. Then the
    stage and `subagents.js`. Check: captions and the cost finding contain no raw braces.
11. Quiz: four questions per lesson in `quizzes.json` with the ids in 6.x quiz lines. Check: quiz
    group passes and the review set still covers every section.
12. Browser pass (manual): widths 1280, 1440, 1920 and about 390; light and dark; reduced motion
    and "Turn on motion"; keyboard only; no console errors; no horizontal scroll.
