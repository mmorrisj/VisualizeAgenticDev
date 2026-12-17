# Rebuild brief: the "Inside the Harness" site

This file briefs an agent that has to rebuild the interactive course site from scratch, with nothing but this text. It records how the site was built: the architecture, the shared code and its interfaces, the animation technique, each lesson and how its interactive part works, the content file shapes, the checks, and the mistakes that were made and corrected along the way.

If the original repository is available, read it first. `docs/BUILD_SPEC.md` is the fuller specification of what each section must do, and `harness-site/README.md` is the maintainer guide, and `docs/AGENT_PLAYBOOK.md` covers adding one more lesson to a site that already exists. This brief is the "how", and it is written to stand on its own.

Contents:

1. What the site is
2. Rules that are not negotiable
3. File layout
4. Page skeleton
5. Design system
6. Shared code and its interfaces
7. The stage: the self-playing animation pattern
8. Other interaction patterns
9. The fourteen lessons
10. Content files
11. Where the numbers come from
12. Checks and tests
13. Running and deploying
14. Build order
15. Mistakes already made, and their fixes
16. Definition of done

---

## 1. What the site is

A static website with fourteen pages that teach how an AI coding harness works. It accompanies a written course of seven modules. The written course is the source of truth for content; the site makes the mechanisms visible.

The teaching idea is an explorable explanation: the picture carries the explanation and the reader can step through it and change it. It is not a game. It has no points, levels, timers, accounts or leaderboards.

The audience is developers who are new to AI-assisted coding tools. A later request widened this: the agent loop lesson uses an everyday scenario (summarising a day of email) so that people who do not write code can follow it.

The site runs on an isolated network with no internet access.

---

## 2. Rules that are not negotiable

| Rule | In practice |
|---|---|
| No network at runtime | No CDN, no remote fonts, no analytics, no external images. No `http://` or `https://` anywhere in HTML, CSS, JS or JSON, except the XML namespace strings needed to create SVG from JavaScript |
| No build step | Plain HTML, CSS and JavaScript ES modules. Any static file server can serve it |
| No runtime dependencies | No frameworks, no chart or animation libraries. All SVG and DOM code is written by hand |
| Works from a subpath | Every link and asset path is relative. Scripts resolve paths from `import.meta.url` |
| Text is editable without code | All explanatory text, step captions, quiz questions and defaults live in JSON under `content/`. Button labels and navigation may live in HTML |
| Accessible | Keyboard operable, visible focus, colour never the only signal, a text description for every diagram, honours reduced motion |
| No emoji or decorative icon characters | Use a small SVG shape with a text label |
| Honest numbers | Every figure is either measured by running the course's own software, or labelled illustrative on the page. Never invent a statistic |
| Synthetic data only | Pages that show recorded sessions use the course's synthetic data and practice questions. Held-back questions, reports and answer keys never appear |
| Instructor material stays out of student pages | Instructor notes live in the README, not on the site |
| No attack walkthroughs | Security topics link to the written modules; the site shows no prompt-injection payloads or bypass techniques |

Tooling for development (a validator, test scripts) is allowed if the site does not need it to run. Prefer Python standard library scripts.

---

## 3. File layout

```text
harness-site/
  index.html                 landing page
  doc.html                   reader page for the written course's Markdown files
  sections/
    anatomy.html  loop.html  context.html  tokens.html  extensions.html
    inside-extensions.html  flows.html  prompt-lab.html  discovery.html
    verify.html  review.html
    _style.html              design-language reference; not linked from student pages
  assets/
    css/site.css             all styles: design tokens, layout, components
    fonts/                   three WOFF2 variable fonts and their licence texts
    js/
      common.js              theme, content loading, progress, links, landing page
      scene.js               SVG helpers and the shared drawing primitives
      quiz.js                knowledge checks
      stage-clock.js         the clock every stage animation runs on
      stage-player.js        autoplay, Pause, Back, Next, scrub bar for a stage
      loop-stage.js          the agent loop animation
      context-stage.js       the context window animation
      tokens-stage.js        the token growth animation
      extensions-stage.js    the extension chooser animation
      subagents-stage.js     the subagents animation
      guardrails-stage.js    the guardrails animation
      storage-stage.js       the "what the harness keeps" animation
      anatomy-stage.js       the harness anatomy animation
      cache-stage.js         the caching animation on the token growth page
      discovery-stage.js     the three-designs animation on finding the right data
      verify-stage.js        the three-verifiers animation on checking the answer
      markdown.js  doc.js    the reader page
      <section>.js           one controller per section page
      flow-model.js  discovery-model.js  verify-model.js
                             pure logic for three sections, with no DOM access
      flow-stage.js          the self-playing diagram for flow simulations
      prompt-lab-stage.js    the prompt-by-prompt animation on prompts across models
  content/
    site.json  quizzes.json
    anatomy.json  loop.json  context.json  tokens.json  extensions.json
    inside-extensions.json  flows.json
    prompt-lab.json  discovery.json  verify.json           text
    prompt-lab-results.json  discovery-results.json  verify-results.json
                                                           generated data
  tools/
    serve.py                 local static server
    check.py                 validator; run after every change
    stamp.py                 writes a version into a deployed copy
    import_*.py  measure_inside_extensions.py              build the data files
    test_*.mjs  test_flow_animation.cjs                    optional Node tests
  README.md                  maintainer and instructor guide
```

Split each interactive section three ways where it has real logic: a JSON content file, a pure model module (data in, data out, testable in Node), and a controller that draws and handles input. The three sections with model modules are the ones with test scripts.

---

## 4. Page skeleton

Every section page has the same parts, in this order:

1. A tiny inline script in `<head>` that reads the saved theme from `localStorage` inside `try/catch` and sets `data-theme` on `<html>` before first paint. Without it the page flashes the wrong theme.
2. One stylesheet link: `../assets/css/site.css`.
3. A skip link to `#main`.
4. A sticky header: site name with a small inline SVG mark, a `<nav aria-label="Sections">` listing all fourteen pages, and a theme toggle button.
5. `<main id="main" class="page">`:
   - a badge "Section N of 14", an `<h1>`, and a one-sentence concept line filled from content (`data-content="concept"`);
   - the lesson's main visual (a stage, or a pinned scene with scrolling steps);
   - optionally a "Predict" panel with an unscored question;
   - optionally a sandbox;
   - a "Check your understanding" panel holding `<div data-quiz="<section id>">`;
   - a "Go deeper" link to the written module (`data-content="module-link"`);
   - a source note that says whether the numbers are measured or illustrative.
6. A footer with a link back to the course map.
7. Two module scripts: the section's controller and `quiz.js`.

Headings must be real `<h2>` elements with ids, and each `<section>` is labelled by its heading with `aria-labelledby`. Live text that changes (captions, reveals) carries `aria-live="polite"`.

---

## 5. Design system

### Colour tokens

All colour is set through CSS custom properties on `:root`. Scripts never set a colour; they add classes such as `role-result` or `model-box`, and the stylesheet maps those to tokens. Switching theme therefore needs no redraw.

Light theme values:

| Token | Value | Use |
|---|---|---|
| `--bg` | `#faf7f1` | page, a warm paper |
| `--surface` | `#ffffff` | panels |
| `--surface-2` | `#f0ece3` | insets |
| `--text` | `#17181c` | ink |
| `--muted` | `#5a5f6b` | secondary text |
| `--border` | `#ddd7ca` | hairline rules |
| `--accent` | `#0f766e` | the harness |
| `--accent-2` | `#4f46e5` | the model |
| `--success` `--warning` `--danger` | `#15803d` `#b45309` `#b91c1c` | outcomes, thresholds, limit lines |
| `--focus` | `#2563eb` | focus ring |

Content roles, one colour each, used identically on every page:

| Role | Light | Dark |
|---|---|---|
| system prompt | `#64748b` | `#94a3b8` |
| tool definitions | `#0284c7` | `#38bdf8` |
| instructions file | `#65a30d` | `#a3e635` |
| your message | `#db2777` | `#f472b6` |
| model message | `#4f46e5` | `#818cf8` |
| tool result | `#d97706` | `#fbbf24` |
| compaction summary | `#94a3b8` | `#64748b` |
| skill | `#0f766e` | `#2dd4bf` |
| subagent | `#9333ea` | `#c084fc` |

Dark theme: `--bg #0f1218`, `--surface #171b23`, `--surface-2 #1f2430`, `--text #e8eaef`, `--muted #a3a9b6`, `--border #2e3442`, `--accent #2dd4bf`, `--accent-2 #818cf8`.

Define the dark values twice: once under `@media (prefers-color-scheme: dark)` guarded by `:root:not([data-theme="light"])`, and once under `:root[data-theme="dark"]`. The first follows the system; the second is the reader's manual choice.

Every role also has a cue that is not colour: a text label, and for summaries and removed items a diagonal hatch pattern.

### Type

Three variable fonts ship in `assets/fonts` with their licences: Fraunces (serif) for titles and standfirsts, Inter for text, JetBrains Mono for numbers and code. Each `@font-face` uses `font-display: swap`. Each font variable ends in a system fallback stack, so the site still reads correctly if the font files are missing.

### Layout

Desktop first, tuned at 1280, 1440 and 1920 pixels wide, with a 1560 pixel maximum content width and 32 pixel gutters. Narrow screens are handled lightly: the section links stay on one row that scrolls sideways, side-by-side layouts stack, and each stage has a second "tall" layout.

Add this rule early: `[hidden] { display: none !important; }`. Components that set `display` otherwise override the `hidden` attribute.

### Look

Light and editorial: paper background, hairline rules, serif display type, numbered contents list on the landing page, findings and takeaways set as pull-outs. Sections rise into place once when first scrolled into view.

### Motion

Two kinds, with different rules:

- Interface feedback (hover, focus, press): under 300 milliseconds. Token `--dur-ui: 180ms`.
- Explanatory animation (things flowing, stacking, compacting): always pausable, always replayable, always scrubbable.

Things move only to show cause and effect. With reduced motion, show the end state of each step; never a blank or half-drawn scene.

### The shared visual world

Every page draws the same cast the same way:

| Thing | How it is drawn |
|---|---|
| Model | A sealed rounded box. It has no connections of its own |
| Harness | A ring or frame around the model; six components sit on it: Interface, Instructions, Context, Tools, Permissions, Memory |
| You | A node outside the harness |
| Files, shell, APIs | A node outside the harness, on the other side |
| Token | A small square block, at a tokens-per-block scale stated on screen |
| Context window | A container with a visible limit line and a dashed threshold line |
| Compaction summary | A hatched tile |

`sections/_style.html` shows every primitive in both themes. Build it first and get it approved before building lessons.

---

## 6. Shared code and its interfaces

### common.js

- `SITE_ROOT = new URL("../../", import.meta.url)`. Every path is resolved from this, which is what makes the site work from any subpath.
- `loadContent(name)` fetches `content/<name>.json` with a `?v=<version>` query, and throws an error with a readable message on failure. `ASSET_VERSION` is `"dev"` in the source; `tools/stamp.py` replaces it in a deployed copy so a new release never reads content cached from an old one.
- `showLoadError(error)` puts a visible `role="alert"` box at the top of `<main>`. When the page was opened from `file://`, it adds the instruction to run the local server.
- `resolveSiteLink(path)` resolves a content link against the site root. If the target ends in `.md` it returns the reader page address instead (`doc.html?src=...`).
- `initPage()` wires the theme toggle and marks the current page in the navigation. The toggle's label names the theme it will switch to.
- `initSection(contentName)` loads the content file, fills the concept line, the "Go deeper" link and the takeaways, and returns the data. On failure it shows the load error and returns `null`.
- `getCompleted()` and `markCompleted(sectionId)` keep the list of finished knowledge checks in `localStorage` under `harness-progress`. Every storage access is wrapped in `try/catch`; the site must work fully without storage.
- `initLanding()` builds the landing page: the course map cards from `site.json`, the interactive hero, and the curriculum explorer.

### scene.js

- `SVG_NS`, the SVG namespace string. The validator allows this one URL.
- `el(tag, attrs, parent)` creates an SVG element, sets attributes, and optionally appends it. `text(parent, x, y, content, attrs)` does the same for text.
- `createScene(container, { width, height, label })` replaces the container's contents with an `<svg class="scene" viewBox role="img" aria-label>` and defines a hatch `<pattern>` with a unique id stored in `svg.dataset.hatch`.
- `setSceneLabel(svg, label)` updates the accessible description when the scene's meaning changes.
- `setSceneInteractive(svg)` changes the role to `group`. Use it whenever the SVG contains buttons: `role="img"` hides children from assistive technology.
- `ROLES` (role id to label), `COMPONENTS` (the six harness parts in ring order), `BLOCK = { size: 10, gap: 2 }`.
- `drawModel`, `drawComponent`, `drawWorld`, `mountWorld` draw the shared cast. `mountWorld(container, onDraw)` redraws on resize and calls `onDraw` with handles each time.
- `drawBlocks(parent, { x, y, segments, perRow })` lays token blocks out in reading order, wrapping into rows. `drawWindow` draws a context window frame with limit and threshold lines. `drawSegment`, `drawArrow`, `legendSwatch`, `renderLegend` are small helpers.
- `prefersReducedMotion()`.
- `animate(node, keyframes, options)` wraps the Web Animations API. With reduced motion it applies the final keyframe at once. It returns a promise either way, so callers can sequence steps.

### quiz.js

Finds every `[data-quiz]` element, picks that section's questions from `quizzes.json`, and renders one question at a time: choices as buttons, then "Correct" or "Not quite" in words plus colour, then the explanation, then Next. Finishing the last question calls `markCompleted`. The review page uses a mixed set listed by id.

---

## 7. The stage: the self-playing animation pattern

This is the centrepiece technique. Three lessons use it (agent loop, context window, token growth) and it is the pattern to reuse for any new animated lesson.

### The idea

A stage is one persistent SVG that is drawn as a pure function of one number, `t`. Whole numbers are rest points. `t = k + p` means event `k + 1` is fraction `p` of the way through. Because the picture depends only on `t`:

- playing is moving `t` forward smoothly;
- Back, Next and the scrub bar are setting `t`;
- resizing or changing theme is redrawing at the same `t`;
- reduced motion is jumping `t` to whole numbers.

Nothing is created or destroyed per frame. Every element is built once and then only its attributes change.

### The clock (stage-clock.js)

`createClock(container, { end, render, onFrame, onArrive })` returns `{ setTarget(t, { rate }), snapTo(t), allowMotion(on), refresh(), end, t, moving }`.

- It holds two numbers: `shown` (what is drawn) and `target` (where it is heading).
- Each animation frame it moves `shown` towards `target`, calls `render(shown)`, then `onFrame(shown)`. When it arrives it calls `onArrive(shown)` and stops requesting frames.
- Forward speed is the given `rate` in units per second, or when no rate is given `max(0.7, gap)`. Backward speed is `max(2.5, 4 x gap)`, so stepping back is quick.
- Frame time is clamped to 50 milliseconds, so a background tab does not cause a jump.
- An `IntersectionObserver` at 25 percent visibility stops the frame loop while the stage is off screen.
- With motion off, `setTarget` draws the target immediately.

### The player (stage-player.js)

`runStagePlayer({ section, els: { caption, status, play, prev, next, seek, motionNote }, mount, caption(k), status(k), rate(k) })`.

- `mount(callbacks)` builds the stage and returns its clock.
- Autoplay: an `IntersectionObserver` starts playing when at least 55 percent of the stage is on screen and pauses when it leaves. It does not auto-resume once the reader has taken control.
- Playing an event: set the caption and status for event `k`, then `setTarget(k + 1, { rate: rate(k) })`.
- On arrival it waits long enough to read the caption, `max(700 ms, 110 ms x words)`, then plays the next event. After the last event it waits 4.5 seconds and starts again from zero.
- Pause, Back, Next, Left and Right arrow keys, and a range input used as a scrub bar (`step="0.01"`, `max` = number of events) all hand control to the reader.
- Reduced motion: nothing plays. A note says why and offers a "Turn on motion" button. The stage starts on event 1's end state. The Play button acts as Next.
- It measures the sticky header and sets `--header-h`, so the stage fills the screen under the header whatever height the header wraps to.

### Stage markup and layout

```html
<section class="stage" aria-labelledby="...">
  <div class="stage-pin">            <!-- height: calc(100svh - var(--header-h)) -->
    <div class="stage-inner">        <!-- column: text on top, scene grows, controls beneath -->
      <div class="stage-text">                       <!-- above the picture, so it is read first -->
        <p class="stage-step"></p>                   <!-- "Step 3 of 14" -->
        <p class="stage-caption-text" aria-live="polite"></p>
        <p class="stage-motion" hidden>... <button>Turn on motion</button></p>
      </div>
      <div class="stage-scene" id="..."></div>      <!-- the SVG goes here -->
      <div class="stage-foot">
        <div class="stage-controls">                 <!-- one row: legend, buttons, scrub bar -->
          <ul class="legend"></ul>
          <div class="stepper"> Play, Back, Next buttons </div>
          <label class="stage-seek"><input type="range" step="0.01"></label>
        </div>
      </div>
    </div>
  </div>
</section>
```

The stage is full width and one screen high. It follows the site theme through its own tokens (`--stage-bg`, `--stage-line`): warm paper in light, ink in dark. The SVG uses `preserveAspectRatio="xMidYMid meet"` and fills the scene area.

### How a stage renderer is written

Follow this shape (both existing stages do):

1. Two layout tables, `wide` (viewBox 1200 by 640) and `tall` (400 by 560), giving the position of every part. Choose by container width (under 620 pixels is tall). A `ResizeObserver` redraws only when the choice changes.
2. `draw()` builds every element once and stores handles in a `parts` object.
3. A plan built from the content before any drawing: for each event, what changes and from which value to which value.
4. `render(t)`:
   - `k = floor(t)`, `p = t - k`. If `p` is 0 and `k > 0`, use `k - 1` and `p = 1`, so a rest point shows the previous event finished, not the next one about to start.
   - Split `p` into named phases with a `span(p, a, b)` helper that maps a sub-range of `p` to 0..1, then ease it.
   - Set positions, sizes, opacities and text from those phase values.
   - Update the SVG's `aria-label` with a full sentence describing the state, only when it changes.
5. Moving particles come from a pool: create circles on demand, reuse them every frame, and set unused ones to zero opacity. Their paths are deterministic (a seeded pseudo-random function of event and index), so scrubbing back shows the same motion.
6. Skip attribute writes when nothing changed (keep a string key per element).
7. For glows use a radial gradient, not a blur filter; a filter is repainted every frame and makes the animation stutter.

### The agent loop stage

Picture: the harness holds the conversation as a ledger, a vertical stack with one bar per item, bar height proportional to tokens, coloured by role. "You" sits to the left, the outside world box below it, the model to the right. Beside the model are a large counter (tokens in the current request) and a skyline with one bar per request.

- Every item has a fixed slot computed once from the whole session, so nothing ever shifts.
- Event kinds: `ask`, `decide`, `run`, `return`, `answer`.
- On `ask`, the new item flies from You into its slot. On `return`, it flies in from the outside world. On `decide` and `answer`, dots stream from every ledger item into the model (this is the request), the counter counts up as they arrive, the model brightens, and then the model's one reply flies back into its slot.
- The skyline bar for the request grows with the share of dots that have arrived.
- The label on the outside world box comes from content (`world_label`), because it differs by scenario.

The controller (`loop.js`) turns the content into snapshots with `buildSession`: the conversation starts as the fixed items; each event appends its item; on `decide` and `answer` a request is recorded whose size is the sum of the conversation before the reply is added. It also runs a six-step guided tour, the per-event explanations, and a "What does the model see?" panel listing every item in the current request with its total.

Acceptance: the counter at each step equals the sum of the items in that panel.

### The context window stage

Picture: the window is a container exactly as tall as the limit. Fixed overhead sits at the bottom, the conversation above it, then every tool result stacked on top. The 80 percent line is drawn across the top of the blocks so it is never hidden.

- Time is in request units; the session has 15 requests.
- A plain request has two phases: arrive (a new result streams in from the outside world and the level rises), then send.
- A compacting request has three: arrive (the level rises past the line), squeeze (older results collapse to hatched stubs and particles drift out of the window and fade), then send.
- Block heights are interpolated `from` to `peak` during arrive and `peak` to `to` during squeeze.
- A banner appears between arrive and squeeze. The threshold line changes state when the level reaches it.
- The counter shows the request size and its share of the window. The skyline shows the sawtooth; for a compacted request, an outline above the bar keeps what compaction cut off.
- Rate is slower for compacting requests (0.3 events per second against 0.55).

---

## 8. Other interaction patterns

- **Predict, then reveal.** One unscored question before a key result; choosing an answer reveals the measured answer and the reason. At most one or two per page.
- **Sandbox with compare.** Controls change settings; the page shows the result and says in words what changed against the previous setting. When nothing changed it says so and gives the reason. Used by flows, finding the right data, and checking the answer.
- **Lenses.** Tabs following the ARIA tabs pattern (Left and Right move between tabs), each with its own play tour. Used by inside an extension and flow simulations.
- **Clickable diagram parts.** A group inside the SVG gets `role="button"`, `tabindex="0"`, `aria-pressed`, `aria-labelledby` pointing at its own text nodes, and Enter and Space handlers. Re-apply after every redraw, and keep focus on the control that was used.

---

## 9. The fourteen lessons

For each: the idea to teach, the moment the reader should remember, and how the page works.

### 1. Harness anatomy (`anatomy`)

- **Idea:** the model predicts text; the harness turns text into work.
- **Moment:** one request travels through all six parts and back; then the harness fades and the model is alone, writing a request nobody carries out.
- **Page:** a scenario block ("summarize yesterday's emails"), then a self-playing stage of twelve events. The request moves as a travelling dot from you through Interface, Memory, Instructions, Context, the model, Tools, Permissions and your mailbox, then back through Context and the model to you, leaving a trail; the part that has it is filled, and a card names what it is carrying. The last event fades the harness and shows the model's text going nowhere. Below, "Explore the parts": selecting a part fills a side panel (what it does, why it matters, which module covers it), and "Show model only" removes the harness.
- **Pairs with:** course README sections 2 to 4.

### 2. The agent loop (`loop`)

- **Idea:** the model remembers nothing; the harness re-sends the whole conversation on every request.
- **Moment:** by the fifth request the stream into the model is long, and the re-sending is obvious.
- **Page:** a scenario block (heading, one paragraph, four facts), then the stage of section 7, then a predict question and the knowledge check.
- **Scenario (illustrative, written for the page):** you ask an assistant to summarize yesterday's emails. Fixed items: system prompt with a one-line list of skills, 45 tokens; tool definitions (`load_skill`, `list_emails`, `read_email`), 115 tokens. Fourteen events: you ask; the model asks to load an Outlook skill; the harness loads it; the result returns; the model asks to list yesterday's mail; the harness asks your permission, then runs it; the list returns; the model reads one email; that returns; the model reads a second; that returns; the model answers. Five requests of 172, 462, 730, 900 and 1,090 tokens; 3,354 in total; the last request is about 6.3 times the first. The outside world box is labelled "Outlook, files".
- **Predict:** how much bigger is the last request than the first? The answer is "about six times as big".
- **Pairs with:** Module 1, Build a harness.

### 3. The context window (`context`)

- **Idea:** fixed overhead is paid on every request, tool results pile up, and compaction loses detail.
- **Moment:** the level crosses the 80 percent line, older results collapse to stubs, and their contents visibly drift away.
- **Page:** the stage of section 7 replaying a measured session, then a comparison of three measured runs ("Lab A"), takeaways and the knowledge check. There is no slider simulator; it was removed as redundant.
- **Measured session:** limit 2,500 tokens, compaction threshold 0.8. Request sizes: 423, 559, 743, 942, 1,069, 1,387, 1,679, 1,880, 1,213, 1,531, 1,798, 1,982, 1,636, 1,954, 2,086. Compactions happen before requests 9, 11, 13 and 15 (sizes before compacting: 2,026, 2,002, 2,274, 2,425). Total sent: 20,882.
- **Pairs with:** Module 3, Context engineering.

### 4. Token growth (`tokens`)

- **Idea:** total input over a session grows much faster than the final context size, because each request carries everything before it.
- **Moment:** a focused and a broad session side by side; the broad session's total towers over the focused one while their final context sizes look similar.
- **Page:** a stage (section 7) that plays both sessions side by side on shared scales, one request at a time: each request's bar rises, then a copy of it travels to that session's pile and becomes its top block while the total counts up. The focused session has 5 requests (425, 739, 986, 1,089, 1,273; total 4,512). The broad one has 15, the same session as the context window lesson (total 20,882), with a mark over each request that followed a compaction. One caption per request, with figures filled in from the data. Below it, a second stage for caching, one event per request: the previous request slides across and becomes the pale, dashed base of the next (read from cache), the new part grows solid on top, and two piles add up the full-rate work with caching (26,240) and without it (142,130). On request 7, after a ten-minute idle gap, the copy fades on the way and the whole 12,000-token bar is drawn in the danger colour. Readouts: final context, total input, and their ratio. "Request" on this page means one call made inside the loop; say so, and explain what caching is before showing it.
- **Pairs with:** Module 7, Token observability.

### 5. Choosing an extension (`extensions`)

- **Idea:** instructions files, skills, subagents, hooks, MCP servers and plugins differ in when they load, what they cost, who triggers them, and whether they are guaranteed to run.
- **Page, four parts:**
  - A stage (section 6) that plays one session in ten events. Left: two trigger nodes, "Model, chooses when" and "Harness, runs it regardless". Middle: rows for skill, MCP server, subagent and hook inside a dashed "plugin" outline, and the instructions file below it, each wired to its trigger. Right: a ledger, "what reached the context", in two groups with running totals: on every request (instructions file 193, skill description 50, MCP tool definitions 145, subagent description 28; 416 tokens) and only when used (skill body 171, script summary 55, query results 109, subagent summary 72; 407 tokens). Each event has two phases: dots travel from the trigger to the row, then the block it adds flies to its ledger slot. The hook runs twice and adds nothing. The subagent fills a small bar of its own (740 tokens, never sent on) and its summary flies from that bar. On a phone the rows show "×3" in place of "ran 3 times" and the totals drop the word "tokens".
  - A decision flow, one yes-or-no question at a time, with the path taken left visible and a restart at any point. Questions in order: must it happen every time whatever the model decides (yes: hook or permission rule); is it access to an external system or data; does a good command-line tool already exist for it (yes: use that tool, documented in the instructions file or a skill; no: MCP server); is it a fact needed by nearly every task (yes: instructions file); does it produce a lot of output or need an unbiased view (yes: subagent; no: skill). After any result: sharing with a team means packaging as a plugin.
  - A comparison grid of the mechanisms against five attributes. Selecting a column or row highlights it.
  - Seven scenario cards; the reader picks a mechanism and gets feedback in words.
- **Pairs with:** Module 5, Extensibility.

### 6. Inside an extension (`inside-extensions`)

- **Idea:** each mechanism changes a different part of the request. An MCP server adds tool definitions and a separate process; a skill adds a short description now and its body later; a subagent runs a second conversation in its own context; a plugin brings all of them.
- **Moment:** one session opened four ways. The main request bar is the same; what changes is which blocks each mechanism adds, when, and whether they stay on every later request.
- **Page:** a wide scene laid out left to right (You, Harness, Model) with a stacked request bar and an "outside the model" lane for the server process, the skills folder and the subagent's own window. Four lenses as tabs, each a play tour with a wire panel showing the real recorded messages. A meter shows two numbers: on every request, and on use. Below, a cost ledger with a toggle per mechanism and a stacked bar per request.
- **Play:** the four lenses are one timeline of 28 steps run by the shared stage clock and player (section 6), with the player watching the picture, not the whole section, for the 55% rule. When the step changes, the scene is redrawn in its resting state and any extra shapes the motion needs (pipe dots, ghost blocks, the plugin package and its four chips) are added; the motion is then a function of progress through the step, set with transforms and opacity. At progress 1 the picture is exactly the resting state. The tabs are chapters: choosing one cuts to that lens's first step and plays it. The side panel (meter, wire text) updates when the step changes.
- **Rule:** in every step the request bar's blocks sum to the meter's numbers, and the validator checks it.
- **Pairs with:** Module 5, Labs A to D.

### 7. Subagents (`subagents`)

- **Idea:** a subagent is a second loop with its own context window; it sees a brief and returns a summary, and nothing else crosses.
- **Page:**
  - A scenario block (why did customers complain last quarter: 40 emails and a month of delivery records), then a stage (section 5) of eight events. Three context windows drawn to one scale: the main conversation in the middle, a subagent on each side. Briefs travel out as squares, each subagent's window fills with what it reads, summaries travel back, the subagents' windows grey out as discarded. A counter at the top adds up all input sent to the model. At the answer a dashed line in the main window shows where it would have reached with no subagents. The last event is a follow-up question the summaries cannot answer.
  - "What delegating cost": a three-row table worked out in the page from the stage's numbers (`costs()` in `subagents-stage.js`): largest main window and input processed for the session, kept in one conversation against delegated, and the same for a small job where delegating costs more. A note says real delegated sessions often process more in total.
  - "When to delegate, and when not to" (two lists), "Writing the brief" (a weak and a stronger brief, and a checklist), "Caveats" (nine), and a six-item practice: delegate or keep.
- **Rule:** the sizes are illustrative and labelled so; every number in the text is computed, never typed. Do not state product-specific limits (nesting, concurrency) as general facts.
- **Pairs with:** Module 5 (Lab C), Module 3 (keeping verbose work out of the context), Module 4 (a reviewer that has not seen the conversation).

### 8. Guardrails (`guardrails`)

- **Idea:** a guardrail is only as strong as the layer that enforces it. The model can be asked; the harness, a filter and the operating system can refuse.
- **Page:**
  - A scenario block (clean up the old log files; the risk is a delete in the shared folder next to the project), then a stage (section 5) of eight events. The model sits at one end and two folders at the other, with three layers between them: content filter, harness rule, sandbox. A tool call travels toward the folders and either reaches one or is stopped at a layer and sent back; a tool result travels the other way and is redacted at the filter. A counter shows how many layers that can refuse are on, and a card under the track shows the command and what became of it. The events: the request; the call with only an instruction (it runs, the shared folder is deleted); the same call with a deny rule (refused); a reworded call (runs, the rule did not match); the same call with a sandbox (refused); a delete inside the project (passes every layer); a tool result with an API key (redacted); a closing frame.
  - "Where a guardrail lives decides how strong it is": a five-row table (the model's training, instructions, content filter, harness rules and hooks, around the harness) with who enforces each, what it decides from, and whether it can be talked around.
  - "How the harness handles one tool call" (six ordered steps, the order of Module 2's reference harness, with a link to Flow simulations), "Content filtering: guardrails on text" (what it can and cannot do), "Caveats" (eight), and a six-item practice: which layer.
- **Rule:** illustrative and labelled so. What each event says happened must agree with the layers that are on (`check_guardrails` enforces it). Do not state one product's order of checks as universal; the source note says whose order it is.
- **Pairs with:** Module 2 (hard controls), Module 6 (the gateway on an air-gapped system), and the permission lens of Flow simulations.

### 9. What the harness keeps (`storage`)

- **Idea:** the model remembers nothing; everything that lasts is something the harness, or a system behind it, wrote down.
- **Page, three parts:**
  - A stage (section 5) that follows one file's content through a session. Three zones: stores on this machine's disk (project files, instructions file, memory file, transcript, usage log), the context window (this session only), and stores elsewhere on the network (gateway log, model endpoint log, prompt cache, telemetry). Each thing written or sent is a small square that travels from its source to the store that now holds it; squares carrying the content of one sensitive file are red, a store holding one gets a red outline, and a counter shows how many places hold it. Twelve events: session start loads the instructions and memory files; your message goes to the context and transcript; the file is read; transcript and usage log are written; the request passes the gateway and endpoint; prompt cache and telemetry; a note quoting the file is saved to memory; compaction shrinks the context only; the session closes and the context empties; the cache entry expires; a new session reloads the memory file and sends the content out again; the spill is noticed. Build it with the stage modules; time `k + p`; each square is drawn once and its position and opacity are functions of time. On a phone the two store columns sit side by side above the context box and the wires run down a corridor between them.
  - A table of the stores: what each holds, how long, who can clear it.
  - "If something spills": six ordered steps and five preventive measures, with the statement that the organization's own procedure comes first.
- **Rule:** the session is illustrative and labelled so. Do not state product-specific storage paths or retention periods the written course does not state.
- **Pairs with:** Module 6, section 4.

### 10. Flow simulations (`flows`)

- **Idea:** three control flows that the other pages do not show.
  - Permissions: hook, then deny, then ask, then allow; a matching ask skips allow. An approved shell request can still fail at a network sandbox. A blocked request never reaches execution.
  - Verification: a real fix and a weakened test assertion produce the same green summary. Keeping the tests and removing the fix restores a failure. Missing evidence is shown as incomplete, never as a pass.
  - Network and data: a blocked public connection alongside copies still retained in local transcripts and internal logs. Transport and retention are different things.
- **Page:** three deep-linkable lenses (`#permissions`, `#verification`, `#network`). Each has a scenario block, then one stage that plays the trace for the current settings by itself, with the caption above the diagram. Gates and destinations in the diagram are buttons bound to the same settings as the panel under the stage. A change builds a new stage on the new trace, opens it on the first event that differs, and compares the outcome before and after.
- **Code split:** `flow-model.js` is pure (`permissionTrace`, `verificationTrace`, `networkTrace`, `buildTrace`, `flowOutcome`); `flow-stage.js` is the renderer; `flows.js` is the controller.
- **Pairs with:** Modules 2, 4 and 6.

### 11. Prompts across models (`prompt-lab`)

- **Opens with:** a scenario block and a seven-step stage that plays by itself (`prompt-lab-stage.js`). A prompt card names the prompt and ticks what it contains; the prompt travels to an older and a newer model; a bar per model rises to the mean check score and stays. Four steps paste everything into one message, three run in a harness. All numbers are read from the results file; captions report scores and do not assert a conclusion.

- **Idea:** how much the wording of a prompt matters depends on the model; information beats technique; a harness finds things by itself at a cost.
- **Page:** charts drawn from one study results file: how much the prompt matters on each model, technique against information, what a harness finds unaided and what that costs, where harness tokens go, cost per correct result, an AI judge against deterministic checks, and predictions with their outcomes. A task filter redraws every chart.
- **Honesty:** while the data is a synthetic sample from mock models, a banner says so. Every chart carries the study date, the number of tasks, and "not a benchmark". Costs across model families are shown in characters, because a token is a different size in each family.

### 12. Finding the right data (`discovery`)

- **Idea:** an agent cannot read 200 datasets. What its tools return decides whether it finds the right one and what the search costs.
- **Moment:** one question, three tool designs, drawn as three session budgets against the same limit. The first search returns every dataset; the result is cut at the size limit and re-sent on every later request until the budget is gone, with no answer. The second returns at most five matches, finishes cheaply and confidently, and is wrong, because the dataset it chose repeats rows. The third searches a catalogue with notes written by someone who knows the data, and is right.
- **Page:** a scenario block, then a self-playing stage of seven steps (three vessels as tall as the session limit; each request drops its input onto its design's pile; the answer appears when the session ends), with a panel beneath showing what the agent received at that step; one predict question; a sandbox with four groups of buttons (question; how much a search returns; whether results show notes; whether notes were written) showing the recorded session for that choice, with a stepper over its requests and a panel of outcome, requests, tokens and tool calls. A session that stopped at a limit shows its stop reason where an answer would be.
- **Drawn as:** a session budget, each request's input stacked onto the total so far, with the limit as a line. It is not a context window.
- **Data:** 24 recorded sessions (eight designs on three practice questions) from the course's own engine on a synthetic catalogue. The agent is a scripted stand-in and a banner says so.

### 13. Checking the answer (`verify`)

- **Idea:** a report with a wrong number reads exactly like one with a right number. Reading cannot tell them apart; a check that queries the data can.
- **Moment:** one report, three verifiers. A model reads it and approves. Re-running its query returns the same number, so that passes too. Re-running with the joined table reduced to one row per key makes the number drop, drawn as two bars on one scale.
- **Page:** a scenario block, then a six-step stage that plays by itself (`verify-stage.js`): a report card, one lane per verifier whose probe goes to the report or to the data and comes back with a verdict, then the two bars; the full report and each verifier's words sit in a panel below; one predict question (a verifier that flags all six reports gets half right); a sandbox of ten checkboxes in three groups with four presets. A report is flagged if any enabled check found something. A table shows each report's verdict, the truth, and the result (caught, missed, false alarm, correctly passed). A panel shows correct verdicts, catches, false alarms and cost.
- **Drawn as:** not a token scene. The report is shown as handed in, with one line per verifier beneath it.
- **Logic:** checks are independent, so a verifier's verdicts are the union of its checks' and its cost is their sum. `verify-model.js` computes this in the browser from recorded outcomes.

### 14. Final review (`review`)

A mixed knowledge check drawing at least one question from every section.

### Landing page

Title and two-sentence description; an interactive hero that reuses the anatomy diagram and content (selecting the model or a component updates the text beside it; slow ambient motion, off with reduced motion); a numbered course map with one card per section, each naming something to try; a curriculum explorer pairing each of the seven written modules with a visual, a prompt to investigate, and its written lab; a footer link to the written course. Cards show "Completed" when that section's knowledge check has been finished.

### Reader page

`doc.html?src=<path>` shows one of the written course's Markdown files as a formatted page. `markdown.js` is a small in-house renderer that builds DOM nodes only and never assigns HTML strings. `doc.js` accepts only a path on the same origin and under the folder that holds the site and the course, and refuses anything else. Links between Markdown files stay inside the reader. Diagram source blocks are shown as their source text.

---

## 10. Content files

Shapes that the controllers and the validator expect.

`site.json`:

```json
{
  "title": "...", "description": "...", "written_course_link": "../course/README.md",
  "sections": [ { "id": "loop", "page": "sections/loop.html", "title": "...", "summary": "...", "activity": "..." } ],
  "curriculum": [ { "id": "...", "title": "...", "concept": "...", "coverage": "...", "section": "loop",
                    "visual_label": "...", "prompt": "...", "lab_label": "...", "lab": "...",
                    "visual_link": "...", "module_link": "..." } ]
}
```

`loop.json`:

```json
{
  "id": "loop", "concept": "...", "module_link": "...", "source_note": "...",
  "scenario": { "heading": "...", "text": "...", "facts": [ { "label": "Your request", "value": "..." } ] },
  "world_label": "Outlook, files", "tokens_per_block": 10,
  "fixed":   [ { "id": "system", "role": "system", "label": "...", "tokens": 45 } ],
  "session": [ { "stage": "ask|decide|run|return|answer",
                 "item": { "id": "...", "role": "...", "label": "...", "tokens": 12 },
                 "explain": "..." } ],
  "steps":   [ { "text": "...", "state": { "session_step": 0 } } ],
  "predict": { "question": "...", "choices": ["..."], "reveal": "..." }
}
```

An event has an `item` only when something joins the conversation. The scenario has four facts: your request, what you see, what the harness can do, and what to watch.

`context.json`:

```json
{
  "id": "context", "concept": "...", "module_link": "...", "source_note": "...",
  "replay": {
    "title": "...", "intro": "...", "limit": 2500, "threshold": 0.8,
    "requests": [ {
      "n": 9, "reported": 1213,
      "parts": { "system": 100, "tools": 297, "instructions": 0, "conversation": 403 },
      "results": [ { "label": "read_file src/auth.py", "tokens": 26, "removed": true } ],
      "compacted": { "before": 2026, "after": 1213 },
      "call": "...", "caption": "..."
    } ]
  },
  "lab_a": { "title": "...", "intro": "...", "runs": [ ] },
  "findings": { "replay": "...", "lab_a": "..." },
  "takeaways": { "title": "...", "points": ["..."] }
}
```

`compacted` is present only on requests where compaction ran. `parts` plus the sum of `results` equals `reported`. `caption` is the sentence the stage shows for that request, and `call` names the tool call that produced its newest result. A `takeaways` block of this shape can appear in any section file; `initSection` renders it.

`quizzes.json`:

```json
{
  "review": { "concept": "...", "module_link": "...", "question_ids": ["..."], "takeaways": { } },
  "questions": [ { "id": "anatomy-harness-role", "section": "anatomy", "prompt": "...",
                   "choices": ["...", "...", "...", "..."], "answer": 2, "explanation": "..." } ]
}
```

`answer` is a zero-based index. Three to four questions per section. Keep wrong choices as long and specific as the right one.

Text files for data-driven pages (`discovery.json`, `verify.json`, `prompt-lab.json`) hold sentences with placeholders such as `{trap.input}` that are filled from the generated results file, so no figure is typed into prose.

---

## 11. Where the numbers come from

- Token counts are estimated at about 4 characters per token, the same convention the course's reference harness uses.
- The context window session and the token growth sessions were measured by running the course's small reference harness with its mock backend, so they reproduce exactly.
- The agent loop session is illustrative and its source note says so.
- "Inside an extension" sizes and wire messages come from a script that runs the course's own extension examples against a fresh copy of the practice project.
- The three results files are generated by import scripts from recordings made by the course's Python tools. The import scripts refuse a recording that is not from the committed synthetic data or that contains a held-back item. Do not edit generated files by hand.
- If the recording tools are not available when rebuilding, write small illustrative data files in the same shape and label every affected page as illustrative. Do not present written numbers as measured.

---

## 12. Checks and tests

`tools/check.py`, Python standard library only, exits non-zero on failure. It must:

1. Parse every JSON file in `content/` and validate required keys and types per file.
2. Confirm every relative link and asset reference in HTML points to an existing file.
3. Fail on any `http://` or `https://` in HTML, CSS, JS or JSON, except the three XML namespace strings for SVG, XLink and XHTML.
4. Fail on emoji or pictographic characters (use an explicit list of code point ranges) and on the word that describes novices, which the site must not use for its audience.
5. Confirm every `<img>` has `alt`, every inline `<svg>` is labelled or marked decorative, and every button has a text label.
6. Confirm every relative `import` in the JS files resolves.
7. Per-section arithmetic: quiz answer indexes are in range and the review covers every section; request parts sum to reported totals; the extension ledger's totals match its parts; every narrative step refers to a recorded request; the verification sandbox's score for named verifiers matches the recorded score.

Optional Node scripts (no packages) import the pure model modules and test every combination: all control combinations of the three flows, all 24 discovery sessions and every narrative step, and every combination of the ten verification checks.

Browser checks to run by hand or with a headless browser before calling a page done:

- Step through every event with Back and Next and compare each displayed number with the content file.
- Widths 1280, 1440 and 1920, plus a phone width of about 390.
- Light and dark themes.
- Reduced motion: no blank or half-drawn state, and the "Turn on motion" button works.
- No console errors and no failed requests.
- No horizontal page scroll.
- Keyboard only: every control reachable, focus always visible.

---

## 13. Running and deploying

- Serve over HTTP. Opening `index.html` from disk does not work: browsers block module scripts and `fetch` on `file://` pages. From the folder that holds `harness-site`, run `python3 -m http.server 8000` and open `/harness-site/index.html`.
- The written course sits beside the site in a `course` folder; content links such as `../course/modules/03-context-engineering/README.md` are relative to the site root.
- To deploy, copy the folder to any static host. Then run `tools/stamp.py <deployed copy> <version>` on the copy only, never on the source. It adds `?v=<version>` to every relative script, stylesheet and import address and sets the content version constant in `common.js`, so browsers do not mix new pages with cached scripts.
- A public build leaves out `tools/` and any course file whose name contains INSTRUCTOR.

---

## 14. Build order

Stop for review after each step.

1. Skeleton: design tokens, both themes, header and navigation, theme toggle, `common.js`, `scene.js`, `serve.py`, `check.py`, the landing page with placeholder cards, and `_style.html`. Get the design language approved.
2. One complete lesson as a vertical slice: the agent loop, with `stage-clock.js`, `stage-player.js`, its stage, reduced motion and keyboard support. Show it to a few people from the audience before building more.
3. Quiz component and `quizzes.json`.
4. Harness anatomy.
5. Context window (reusing the stage modules) and token growth.
6. Choosing an extension.
7. Inside an extension: data first, then the page. Then "Subagents" and "What the harness keeps".
8. Flow simulations: the pure model and its test first, then the scene.
9. The three data-driven pages: results file and import script first, then the page.
10. Final review, progress marking, the reader page.
11. Polish pass: accessibility, widths, themes, reduced motion, offline.

Keep changes small. After every change run `check.py` and load the page in a browser.

---

## 15. Mistakes already made, and their fixes

Each of these cost a round of rework. Avoid them from the start.

| What went wrong | What to do |
|---|---|
| The first animations were step-by-step diagrams that swapped state on a button press. The reaction was "choppy", "the graphics do not flow" | Build the stage of section 7: one persistent SVG, one time value, continuous motion along curves |
| A redesign changed the look but kept discrete steps, and was rejected again | Motion quality, not styling, was the problem. Solve motion first |
| It was not clear that a Play button had to be pressed | Autoplay when the stage is mostly on screen; loop at the end; keep Pause visible |
| Animation tied to scroll position felt jerky and was hard to control | Drive time from a clock, not from scroll. Offer a scrub bar for manual control |
| The stage was dark while the site was light | The stage follows the site theme |
| A separate step-by-step sandbox under the animation repeated it | Fold stepping into the stage. One visual per idea. The context page's slider simulator was removed for the same reason |
| The first scenario was a coding session; a wider audience could not follow it | Use an everyday task for the opening lesson, and add a short scenario block above the stage saying what is being replayed |
| The outside world box said "Files, shell", which read as the reader's own interface | Label it from content for the scenario, and state separately what the reader sees (a chat window) |
| An "unknown tool" error step was carried over from the old scenario and confused readers | Every event must earn its place in the scenario being told |
| A reader with reduced motion on saw nothing move and no explanation | Show a note that says why it is still, with a button to turn motion on |
| A blur filter on the model's glow made frames slow | Use a radial gradient |
| A label was struck through by the threshold line; removed blocks were solid grey while the legend showed a hatch; a total line was clipped on phones | Draw the threshold line above the blocks and move labels clear of it; make the scene match its legend exactly; check the tall layout |
| `role="img"` on an SVG with buttons hid the buttons from assistive technology | Use `role="group"` when a scene has interactive parts |
| Elements with the `hidden` attribute stayed visible because a class set `display` | `[hidden] { display: none !important; }` |
| After a release, browsers ran new pages with old cached scripts | Stamp a version onto asset addresses in the deployed copy |
| Links to the written course opened raw Markdown text | Route `.md` links through the reader page |
| One linked file was missing from the published build | Stage every file the site links to, and let the validator check links |
| Two numbers printed in the written course differed from what the reference harness produced | Show the measured values and record the difference for instructors |
| A font file transfer was blocked | The font stacks fall back to system fonts; the site still works. Remove a missing font's `@font-face` rule to stop the failed request |

---

## 16. Definition of done

A page is done when all of these hold:

- `python3 tools/check.py` passes.
- Every number on screen matches its content file at every step.
- It works with the keyboard alone, in both themes, at 1280, 1440 and 1920 pixels wide, and does not break at 390.
- With reduced motion, every step shows a complete picture.
- It loads with networking disabled and makes no request outside its own folder, apart from the reader page fetching course files beside it.
- The browser console is clean.
- Text on the page says whether its numbers are measured or illustrative.
- No instructor material, held-back question, answer key or real data appears.
