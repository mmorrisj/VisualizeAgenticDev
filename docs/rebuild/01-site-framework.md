# 01. Site framework: the shared shell of "Inside the Harness"

This file is a component reference for the companion site's shared framework: the pages, scripts, styles, tools and pipeline that every lesson uses. It does not describe the individual lessons (their controllers, stage renderers and content files); those have their own reference files.

Read first: `docs/ENTERPRISE_REBUILD.md` (the map, section 6), then `docs/SITE_REBUILD_BRIEF.md` (sections 2 to 7 and 12 to 16 cover the intent of this component). This file cites those and adds the concrete details they leave out. Line numbers are for the files as committed when this was written.

---

## 1. Purpose and scope

**What it is.** A static, offline website with no build step and no runtime dependencies. The framework provides:

- the page shell (header, navigation, theme toggle, footer, skip link) and the landing page (`index.html`);
- the reader page for the written course's Markdown (`doc.html`, `doc.js`, `markdown.js`);
- shared ES modules: content loading, theme, progress, pager (`common.js`); SVG primitives and the shared visual world (`scene.js`); knowledge checks (`quiz.js`); the stage clock and player (`stage-clock.js`, `stage-player.js`); Present mode (`present.js`);
- the whole stylesheet (`site.css`): tokens, themes, layout, components, stage, responsive rules, reduced motion;
- the design-language reference page (`sections/_style.html`);
- three bundled fonts;
- the developer tools `check.py` (the validator and merge gate), `serve.py` (local server), `stamp.py` (cache-busting for deployed copies);
- the publish pipeline `.github/workflows/pages.yml`.

**What it is not.** Not the lesson controllers (`assets/js/<lesson>.js`), stage renderers (`*-stage.js`), pure models (`*-model.js`), lesson content files, import or measurement tools, or Node test scripts. Those are listed only where the framework touches them.

**Other components it touches.**

| Component | How |
|---|---|
| Lesson controllers and stages | Import `common.js`, `scene.js`, `stage-clock.js`, `stage-player.js`, `present.js`. Use the stage markup and CSS defined here |
| Lesson content files (`content/<id>.json`) | Loaded through `loadContent`; schema-checked by `check.py` |
| `course/` (written course, beside the site) | Linked via `resolveSiteLink`; shown by the reader page |
| `prompt-lab/` | `check.py` reads checksums of synthetic material there; `pages.yml` copies `prompt-lab/README.md` |
| `harness-site/tools/measure_inside_extensions.py` | Imported by `check.py` (`compose`) |

---

## 2. File inventory

| Path | Role |
|---|---|
| `harness-site/index.html` | Landing page: hero with the interactive world, course map cards, curriculum explorer. Inline module calls `initPage()` and `initLanding()` |
| `harness-site/doc.html` | Reader page shell for course files (`doc.html?src=<path>`); loads `assets/js/doc.js` |
| `harness-site/sections/_style.html` | Design-language reference: the world, role swatches, a context window, interface elements. Not linked from student pages |
| `harness-site/sections/<lesson>.html` | Fourteen lesson pages (out of scope except for the skeleton, section 5.6) |
| `harness-site/assets/js/common.js` | Theme toggle, storage, content loading, link resolution, load errors, progress, pager, scroll reveal, scenario and takeaway fillers, landing page |
| `harness-site/assets/js/scene.js` | SVG namespace, element helpers, roles, components, world drawing, token blocks, context window, arrows, `animate` |
| `harness-site/assets/js/quiz.js` | Knowledge checks; self-starts on import (`initQuizzes()`) |
| `harness-site/assets/js/stage-clock.js` | `createClock`: the time value every stage is drawn from |
| `harness-site/assets/js/stage-player.js` | `runStagePlayer`: autoplay, Play/Pause, Back, Next, arrows, scrub bar, reduced-motion note, header height |
| `harness-site/assets/js/present.js` | `addPresentMode`, `isPresenting`: full-screen clicker mode for a stage |
| `harness-site/assets/js/markdown.js` | `renderMarkdown`, `slug`: DOM-only Markdown renderer |
| `harness-site/assets/js/doc.js` | Reader page controller: path allow-listing, fetch, render, link rewriting |
| `harness-site/assets/css/site.css` | All styles (1827 lines) |
| `harness-site/assets/fonts/fraunces-latin.woff2` | Fraunces variable font, 67,304 bytes |
| `harness-site/assets/fonts/inter-latin.woff2` | Inter variable font, 48,256 bytes |
| `harness-site/assets/fonts/jetbrains-mono-latin.woff2` | JetBrains Mono variable font, 40,404 bytes |
| `harness-site/assets/fonts/LICENSE-{fraunces,inter,jetbrains-mono}.txt` | SIL Open Font License 1.1 texts |
| `harness-site/content/site.json` | Site title, description, course link, ordered section list, seven-module curriculum |
| `harness-site/content/quizzes.json` | All quiz questions and the Final review's set, concept, link and takeaways |
| `harness-site/tools/check.py` | Offline validator, standard library only; exit 1 on any error |
| `harness-site/tools/serve.py` | Local static server with correct MIME types and `no-store` |
| `harness-site/tools/stamp.py` | Adds `?v=<version>` to asset URLs in a deployed copy |
| `.github/workflows/pages.yml` | CI: run `check.py` on PRs and pushes; build and publish to GitHub Pages from `main` |

Font SHA-256 values, so a restored copy can be verified:

| File | SHA-256 |
|---|---|
| `fraunces-latin.woff2` | `7234ed860a9cc83045413c4faee63c960a8f2d1917adcf728119307d56e0d783` |
| `inter-latin.woff2` | `3100e775e8616cd2611beecfa23a4263d7037586789b43f035236a2e6fbd4c62` |
| `jetbrains-mono-latin.woff2` | `18be452724bfdc236c074ca94a249a7f41a86752c7d04ab258ce9ed5651f6a7e` |

Each file starts with the WOFF2 signature `wOF2`. `docs/ENTERPRISE_REBUILD.md` section 4 (transfer table) and 6.3 record that the font binaries do not survive the transfer; the hashes above identify the originals. Any OFL copy of the same family works (section 10).

---

## 3. Architecture and data flow

```text
 browser                                    harness-site/
 -------                                    -------------
 <head> inline script ── reads localStorage "harness-theme" ── sets <html data-theme>
 site.css (tokens -> components -> stage)   (?v=<ver> after stamp.py)
 <script type=module> lesson.js ──┬─ common.js ── initPage(): theme toggle, aria-current, pager, reveal
                                  │             └ initSection(id) ── loadContent(id) ── fetch content/<id>.json?v=<ASSET_VERSION>
                                  │                     │ ok: fill concept, module-link, findings, takeaways -> return data
                                  │                     └ fail: showLoadError() -> return null (controller stops)
                                  ├─ scene.js (SVG helpers, roles, world)
                                  ├─ <id>-stage.js ── createClock(container, {end, render, ...})
                                  └─ stage-player.js ── runStagePlayer({section, els, mount, caption, status, rate})
                                                          └ present.js addPresentMode(section, {play, prev, next})
 <script type=module> quiz.js ── initQuizzes() ── loadContent("quizzes") ── mountQuiz per [data-quiz]
                                                   └ finish -> markCompleted(id) -> localStorage "harness-progress"
 index.html ── initLanding() ── loadContent("site") -> cards (with "Completed"), curriculum; initHero() -> loadContent("anatomy")
 doc.html?src=P ── doc.js ── allowed(P) -> fetch P -> renderMarkdown(text, {link}) -> <article id="doc">
```

Paths: `SITE_ROOT = new URL("../../", import.meta.url)` in `common.js:17` (the `harness-site/` folder). The reader's `BASE = new URL("../", SITE_ROOT)` (`doc.js:16`) is the folder that holds both `harness-site/` and `course/`.

Developer and publish flow:

```text
edit -> python3 harness-site/tools/check.py (gate) -> serve.py (preview)
push main -> pages.yml: check job -> build job (stage _site, stamp.py, strip tools/ and *INSTRUCTOR*, root redirect) -> deploy job
```

---

## 4. Interfaces

### 4.1 `assets/js/common.js`

Module-level constants: `SITE_ROOT` (`:17`), `ASSET_VERSION = "dev"` (`:21`, rewritten by `stamp.py`), `THEME_KEY = "harness-theme"` (`:23`), `PROGRESS_KEY = "harness-progress"` (`:24`). Imports `mountWorld`, `setSceneInteractive` from `scene.js`.

| Export | Signature | Returns | Side effects / notes |
|---|---|---|---|
| `loadContent` (`:76`) | `async loadContent(name: string)` | Parsed JSON | Fetches `content/<name>.json?v=<ASSET_VERSION>`. Network error: throws `Error("Could not load <name>.json (<message>).")`. Non-2xx: throws `Error("Could not load <name>.json (HTTP <status>).")`. Invalid JSON: `response.json()` rejects with the browser's `SyntaxError` (not rewrapped) |
| `siteRoot` (`:91`) | `siteRoot()` | `URL` of the site root | none |
| `readerLink` (`:94`) | `readerLink(url: URL)` | string | `doc.html?src=<path relative to the site's parent folder>` plus the original hash |
| `resolveSiteLink` (`:105`) | `resolveSiteLink(path: string)` | string href | Resolves against `SITE_ROOT`; if the pathname ends in `.md` (case-insensitive) returns `readerLink(url)` |
| `showLoadError` (`:114`) | `showLoadError(error: Error)` | void | Prepends `<div class="load-error" role="alert"><strong>Content did not load. </strong>{message} </div>` to `<main>` (or `<body>`). On `file:` protocol it appends: "Pages opened directly from disk cannot load content. Run python3 tools/serve.py and open the address it prints." |
| `getCompleted` (`:136`) | `getCompleted()` | `string[]` | Reads `harness-progress`; returns `[]` on missing, invalid JSON, non-array or blocked storage |
| `markCompleted` (`:145`) | `markCompleted(sectionId: string)` | void | Adds the id to the set and writes back a JSON array; silently does nothing if storage throws |
| `initPage` (`:154`) | `initPage()` | void | Theme toggle; `aria-current="page"` on the `.site-nav a` whose `href` equals the current URL with search and hash removed; appends the pager; starts scroll reveal |
| `fillScenario` (`:208`) | `fillScenario({heading, text, facts: [{label, value}]})` | void | Fills `#scenario-heading`, `#scenario-text`, replaces children of `#scenario-facts` with `<div><dt>label</dt><dd>value</dd></div>` rows. Throws if an id is missing |
| `fillTakeaways` (`:226`) | `fillTakeaways(content)` | void | Each `[data-finding="name"]` gets `content.findings[name]` and its closest `.finding` is unhidden. `[data-content='takeaways']`: sets its `h2` to `takeaways.title`, its `ol` to one `li` per point, unhides it. No points: stays hidden |
| `initLanding` (`:259`) | `async initLanding()` | site data or `null` | Loads `site`; fills `[data-content='title']`, `[data-content='description']`, `[data-content='course-link']`; rebuilds `[data-content='cards']`; `initCurriculum(site.curriculum)`; `initHero()` (its errors go to `showLoadError`) |
| `initSection` (`:315`) | `async initSection(contentName, pick = (d) => d)` | full data, or `null` on failure | Loads the file; `pick(data)` selects the object holding `concept` and `module_link` (review uses `(d) => d.review`); fills `[data-content='concept']`, sets `[data-content='module-link']` href via `resolveSiteLink`; calls `fillTakeaways(pick(data))` |

Private functions: `storageGet`, `storageSet` (`:28`, `:36`, both `try/catch`), `currentTheme` (`:46`), `initThemeToggle` (`:52`), `revealOnScroll` (`:172`), `addPager` (`:189`), `completedMarker` (`:247`, the only `innerHTML` use: a fixed SVG check path), `initHero` (`:338`), `initCurriculum` (`:375`).

### 4.2 `assets/js/scene.js`

| Export | Signature | Notes |
|---|---|---|
| `SVG_NS` (`:18`) | `"http://www.w3.org/2000/svg"` | The only URL in JS; allow-listed by `check.py` |
| `ROLES` (`:21`) | `{system, tools, instructions, user, model, result, summary}` each `{label}` | Labels: System prompt, Tool definitions, Instructions file, Your message, Model message, Tool result, Compaction summary. Order is request order. `skill` and `subagent` have CSS tokens but no entry here |
| `COMPONENTS` (`:32`) | array of `{id, label}` | interface, instructions, context, tools, permissions, memory (ring order). Must equal `HARNESS_COMPONENTS` in `check.py:67` |
| `BLOCK` (`:42`) | `{ size: 10, gap: 2 }` | Token block size in SVG units |
| `prefersReducedMotion()` (`:48`) | boolean | `matchMedia("(prefers-reduced-motion: reduce)")` |
| `el(tag, attrs = {}, parent = null)` (`:53`) | SVGElement | Skips `undefined`/`null` attribute values |
| `text(parent, x, y, content, attrs = {})` (`:63`) | SVGTextElement | Sets `textContent` |
| `createScene(container, {width, height, label})` (`:73`) | SVGSVGElement | `class="scene"`, `viewBox`, `role="img"`, `aria-label`, `focusable="false"`; defines `<pattern id="hatch-N">` (6 by 6, rotated 45 degrees, `rect.hatch-bg` + `line.hatch-line`); stores id in `svg.dataset.hatch`; replaces container children |
| `setSceneLabel(svg, label)` (`:98`) | void | Sets `aria-label` |
| `setSceneInteractive(svg)` (`:107`) | void | Sets `role="group"` (required when the SVG contains focusable parts) |
| `drawModel(parent, {cx, cy, w = 150, h = 96, label = "Model", sublabel = "predicts text"})` (`:114`) | `<g class="model">` | `rect.model-box` (rx 14), `rect.model-core` (inset 10, rx 8), `text.label-strong` (17), `text.label-muted` |
| `drawComponent(parent, {cx, cy, label, id, w = 116, h = 32})` (`:128`) | `<g class="component" data-id>` | `rect.component-pill` (rx h/2), text size 15 |
| `drawWorld(container, {layout = "wide", label} = {})` (`:162`) | `{svg, model, components, you, world, layout, points, geometry}` | Layout tables `WORLD_LAYOUTS` (`:140`): wide 860 by 440, centre (430, 220), r 165, pill 116, angles interface 180, instructions 240, context 300, tools 0, permissions 60, memory 120; tall 400 by 600, centre (200, 300), r 150, pill 104, angles 270/330/30/90/150/210. Draws `g.links` (spokes `.spoke[data-for]`, links `.link[data-for]`), `circle.harness-ring`, "Harness" `.ring-label`, model, pills, `g.actor` (You, r 26), `g.world` (dashed rect "Your files, shell, APIs"). Default aria-label describes the whole world |
| `mountWorld(container, onDraw = () => {})` (`:240`) | void | `tall` when `container.clientWidth < 560`; redraws only when the layout changes (ResizeObserver) and calls `onDraw(handles)` each time |
| `drawBlocks(parent, {x, y, segments: [{role, blocks, className?}], perRow = 24, svg})` (`:259`) | `{group, width, height, count}` | Reading-order grid of `rect.block.role-<role>`; `summary` blocks get `fill=url(#hatch)` when `svg` is given |
| `legendSwatch(role)` (`:286`) | 12 by 12 `<svg aria-hidden="true">` | Summary swatch gets three diagonal strokes in `var(--surface)` |
| `renderLegend(list, roles, counts = {})` (`:298`) | void | One `li` per role: swatch, label, optional ` <count>` in `.mono` |
| `drawWindow(parent, {x, y, w, h, threshold = 0.8, limitLabel = "Limit", thresholdLabel = "Compaction at 80%"})` (`:320`) | `{group, inner}` | Horizontal window: `rect.window-bg`, `rect.window-frame`, dashed `.threshold-line` at `x + w*threshold`, `.limit-line` at right edge; labels |
| `drawSegment(parent, {x, y, w, h, role, svg})` (`:337`) | rect | `rect.block.role-<role>`, rx 3; summaries hatched with extra class `summary-tile` |
| `drawArrow(parent, {x1, y1, x2, y2, active = false, dashed = false})` (`:349`) | `<g>` | `line.arrow` shortened by head 8, `polygon.arrow-head`; classes `is-active`, `is-dashed` |
| `animate(node, keyframes, options = {})` (`:367`) | Promise | Web Animations API with defaults `duration 900`, `easing cubic-bezier(0.2, 0.7, 0.2, 1)`, `fill "forwards"`. Under reduced motion or without `node.animate`, copies the last keyframe into `node.style` (skipping `offset`, `easing`) and resolves. Cancelled animations resolve (errors swallowed) |

### 4.3 `assets/js/quiz.js`

| Export | Signature | Notes |
|---|---|---|
| `pickQuestions(data, sectionId)` (`:26`) | array | `"review"`: maps `data.review.question_ids` to questions by id, dropping unknown ids. Otherwise filters `questions` by `section` in file order |
| `mountQuiz(root, questions, {onFinish = () => {}, wasCompleted = false} = {})` (`:38`) | void | Renders `p.quiz-status` and `div.quiz-body` into `root` |
| `initQuizzes()` (`:148`) | async | For each `[data-quiz]`: picks questions; skips a root with none; mounts with `wasCompleted` from `getCompleted()` and `onFinish` = `markCompleted(sectionId)`. Load failure: `showLoadError` |

Module side effect: `initQuizzes()` runs on import (`:169`). Constant `LETTERS = "ABCDEFGH"` (so at most eight choices display a letter).

Quiz DOM per question: `p.quiz-prompt#<rootId>-prompt-<i>` (tabindex -1), `div.quiz-choices[role=group][aria-labelledby]` of `button.quiz-choice` (`span.quiz-letter`, `span.quiz-text`), `div.quiz-feedback[aria-live=polite]`. After an answer: all choices get `aria-disabled="true"` (not `disabled`, so focus stays); the right one gets `.is-answer` and `span.quiz-mark` "Correct answer"; the chosen one gets `aria-pressed="true"` and, if wrong, `.is-wrong` plus "Your answer". Feedback gets `.is-right` or `.is-wrong`, `p.quiz-verdict` ("Correct." or "Not quite."), `p.quiz-explanation`, and a primary button "Next question" or "See results" which receives focus. Results: status "Finished", `onFinish(score, total)` runs first, then `p.quiz-result` "You answered S of N correctly." and a note that reads storage back ("This section is marked complete on the course map." or "Progress could not be saved in this browser, so the course map will not show it."), and "Try again". If `wasCompleted`, a note "You finished this check before. Take it again any time." is inserted before the body. The quiz is never scored anywhere else.

### 4.4 `assets/js/stage-clock.js`

`createClock(container, { end, render, onFrame = () => {}, onArrive = () => {} })` (`:17`). Returns:

| Member | Behaviour |
|---|---|
| `setTarget(t, { rate = 0 } = {})` | Clamp `t` to `[0, end]`. `rate` > 0 fixes forward speed in units per second. Motion off: draw target at once (`render`, `onFrame`, no `onArrive`). Already there (gap < 0.0005): call `onArrive`. Else start frames |
| `snapTo(t)` | Set shown and target, `render`, `onFrame` |
| `allowMotion(on)` | Toggle motion; initial value `!prefersReducedMotion()` |
| `refresh()` | `render(shown)` after a rebuild |
| `dispose()` | Cancel frame, mark invisible, disconnect observer |
| `end` | The constructor value |
| `t` (getter) | Shown time |
| `moving` (getter) | `abs(target - shown) > 0.001` |

Frame step (`tick`, `:28`): `dt = min(0.05 s, elapsed)`; if `abs(gap) < 0.0005` snap, render, `onFrame`, `onArrive`, stop. Speed forward = `rate` or `max(0.7, gap)`; backward = `max(2.5, 4 * |gap|)`. Frames run only while visible: an `IntersectionObserver` with `threshold 0.25` on `container` sets visibility; without the API the clock is always visible.

### 4.5 `assets/js/stage-player.js`

`runStagePlayer({ section, els: { caption, status, play, prev, next, seek, motionNote }, mount, caption, status, rate = () => 0.5, watch = section, startAt = 0 })` (`:30`). Returns the stage (clock) with two added methods, `jumpTo(k)` and `destroy()`.

- `mount({ onFrame, onArrive })` must return a clock (`createClock` result). Event count = `stage.end`; last event index `last = end - 1`.
- `EPS = 0.001` (`:28`).
- `onFrame(t)`: updates `seek.value` unless the reader is dragging; `prev.disabled = t <= 1 + EPS`; `next.disabled = t >= end - EPS`.
- `show(k)`: sets status and caption text; restarts the `.is-fresh` caption animation by removing the class, forcing reflow, re-adding.
- `head()`: `k = min(last, floor(t + EPS))`, `show(k)`, `setTarget(k + 1, { rate: rate(k) })`.
- `onArrive` while playing: dwell `4500 ms` at the end (then `snapTo(0)` and continue), else `max(700, words * 110) ms` where words are the caption split on whitespace.
- Play button: under reduced motion it clicks Next; otherwise toggles playing; label becomes "Pause"/"Play", `aria-pressed` mirrors it. Pausing sets target to the current `t`.
- Next: `goEvent(min(last, floor(t + EPS)))`. Back: `goEvent(max(0, ceil(t - EPS) - 2))`. `goEvent` marks `userPaused`, stops, shows `k`, `setTarget(k + 1)`.
- Keys on `section`: ArrowRight and ArrowLeft click Next/Back unless modified, already handled, or focus is on the scrub bar.
- Scrub bar: `input` snaps to `Number(seek.value)` and shows `eventAt(t) = min(last, max(0, ceil(t - EPS) - 1))`; `change` ends dragging. `seek.max` is set to `end`.
- Reduced motion: `reduced() = matchMedia(reduce) && !motionOn`. `motionNote.hidden = !reduced()`; the note's button sets `motionOn = true`, re-enables motion and starts playing.
- Start: `first = clamp(startAt)`; snaps to `first + 1` when reduced (end state of the first event), else `first`.
- Autoplay: `IntersectionObserver` on `watch` with thresholds `[0, 0.55, 1]`. Ratio >= 0.55 and not playing, not `userPaused`, not reduced, not presenting: play. Ratio below: pause (without setting `userPaused`).
- Header height: sets `--header-h` on `<html>` to `.site-header` `offsetHeight` px, kept current by a ResizeObserver.
- `jumpTo(k)`: stop, `snapTo(k)` (or `k + 1` under reduced motion), show, `setTarget(k + 1)`.
- `destroy()`: stop, clear timer, abort every listener via one `AbortController`, disconnect observers, `stage.dispose?.()`. Present mode is not removed (it is idempotent per section).
- Calls `addPresentMode(section, { play, prev, next })` (`:137`).

Exception: the agent loop (`loop.js`) does not use `runStagePlayer`. It has its own player (tour mode plus all-events stepping) that reimplements autoplay, dwell, `--header-h` and calls `addPresentMode` itself (`loop.js:281`, `:327`, `:365`, `:375`). Changes to player behaviour must be made in both places.

### 4.6 `assets/js/present.js`

| Export | Signature | Notes |
|---|---|---|
| `isPresenting(section)` (`:30`) | boolean | `section.classList.contains("is-presenting")` |
| `addPresentMode(section, { play, prev, next })` (`:32`) | void | Idempotent: guarded by `section.dataset.present === "on"` |

Adds `button.button.present-toggle` "Present" after `next` (title "Full screen; a clicker or the arrow keys step through"), a `p.present-hint` in `.stage-controls`, and a hidden `div.present-blank` in the section. Enter: remember `scrollY`, click Play if it is pressed (stop), add `.is-presenting` to the section and `.is-presenting-stage` to `<html>`, label "Exit", focus the section (tabindex -1 if none), request full screen (standard or webkit; refusal is tolerated and the fixed layout still fills the window). Leave: undo all, exit full screen if this section owns it, focus the button, restore scroll. Leaving full screen by the browser's own Esc also leaves Present mode.

Key sets (`:22` to `:25`), handled on `document` in the capture phase, only while presenting and only without Alt/Ctrl/Meta:

| Action | Keys |
|---|---|
| Next | `PageDown`, `ArrowRight`, `ArrowDown`, `" "`, `Spacebar`, `n`, `N` |
| Back | `PageUp`, `ArrowLeft`, `ArrowUp`, `p`, `P` |
| Black screen | `b`, `B`, `.` |
| White screen | `w`, `W`, `,` |
| Leave | `Escape` |
| Swallowed | `F5` (some clickers send it) |

While blanked, any key unblanks (Esc also leaves). Next/Back click the stage's own buttons only if not disabled.

### 4.7 `assets/js/markdown.js` and `assets/js/doc.js`

`slug(s)` (`markdown.js:19`): lower case, drop characters other than word, space and hyphen, trim, spaces to hyphens. Used for heading ids.

`renderMarkdown(source, { link })` (`:187`) returns a `DocumentFragment`; never uses `innerHTML`. Supported: ATX headings (`#` to `######`, trailing `#`s dropped, id = slug), paragraphs, fenced code (``` or ~~~, optional language; `figure.doc-code` with a `figcaption` naming the language, "Diagram source (Mermaid)" for `mermaid`), block quotes (recursive), pipe tables (header row plus a `---` rule row, wrapped in `div.doc-table`, `\|` escapes), thematic breaks, nested ordered and unordered lists (ordered start number kept; lazy continuation; single-paragraph items unwrapped), inline code, links and images (images render as links; optional title ignored), `**bold**`, `*em*`, `_em_`, `<kbd>`, `<br>`, backslash escapes. Everything else is text. `link(href)` returns `{href, external?, note?}` or `null` (text without a link); `external` adds `rel="noopener noreferrer"`; `note` appends " (note)".

`doc.js`: `BASE = new URL("../", siteRoot())` (`:16`); `TEXT = /\.(md|markdown|txt|py|json|jsonl|toml|ya?ml|sh|cfg|ini|csv|sql)$/i` (`:17`). `allowed(target)` (`:20`) returns a URL only if same origin and under `BASE.pathname`. `main()` (`:35`):

1. `initPage()`.
2. Reads `src` from the query. Rejects a value with a URL scheme or starting with `//`, a path outside `BASE`, or a non-`TEXT` extension: shows "This page shows the course's written files. No file was named, or it is not one this page can open." as `p.load-error[role=alert]`.
3. Shows the decoded path in `#doc-path`; fetches. Failure or non-2xx: "The file <name> could not be loaded. It may not be part of this copy of the site."
4. Non-Markdown text files: shown in a `figure.doc-code > pre > code`; title `<name> | Inside the Harness`.
5. Markdown: link mapper: `#...` kept; `http(s):` and `mailto:` kept as external links; other schemes dropped; relative links resolved against the file, dropped if outside `BASE` or a folder; a link to the same file becomes its hash; other `TEXT` files go through `readerLink`; anything else links directly. Title from the first `h1`. Scrolls to the URL hash if an element has that id.

Note: the reader renders `http(s)` links found in course Markdown as live external links. On an air-gapped network these simply fail; the site itself makes no such request.

---

## 5. Data formats

### 5.1 `localStorage`

| Key | Written by | Value | Read by |
|---|---|---|---|
| `harness-theme` | `common.js` theme toggle | `"light"` or `"dark"` | The inline `<head>` script of every page; anything else is ignored |
| `harness-progress` | `markCompleted` | JSON array of section ids, e.g. `["loop","review"]` | `getCompleted` (landing cards, quiz notes) |

No other storage is used (no `sessionStorage`, cookies or IndexedDB). Every access is in `try/catch`.

The inline head script, identical on every page:

```html
<script>try{var t=localStorage.getItem('harness-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}</script>
```

### 5.2 URL parameters

| Where | Parameter | Meaning |
|---|---|---|
| any content fetch | `?v=<ASSET_VERSION>` | Cache key for content JSON (`"dev"` in source) |
| stamped HTML/JS | `?v=<version>` on `.js`/`.css` URLs and relative imports | Added by `stamp.py` |
| `doc.html` | `?src=<path relative to the folder holding harness-site>` and optional `#hash` | File to render |

### 5.3 `content/site.json`

| Field | Type | Required | Notes |
|---|---|---|---|
| `title` | string | yes | Landing `h1` |
| `description` | string | yes | Landing lede |
| `written_course_link` | string | yes | Relative to site root; currently `../course/README.md` (opens in the reader) |
| `sections` | array | yes | Ordered list of 14 |
| `sections[].id` | string | yes | Matches `quizzes.json` `section` values and `data-quiz` |
| `sections[].page` | string | yes | Must exist on disk, e.g. `sections/loop.html` |
| `sections[].title` | string | yes | Card title |
| `sections[].summary` | string | yes | Card text |
| `sections[].activity` | string | not checked | Card footer ("Predict the next request"); rendered with a CSS arrow |
| `curriculum` | array | not in root schema, but checked when present: exactly 7 | Modules `module-1` to `module-7`, each once |
| `curriculum[].{id,title,concept,prompt,lab,coverage,section,visual_link,module_link,visual_label,lab_label}` | string | yes, all eleven | `section` must be a section id and `visual_link`'s path must equal that section's `page`; `visual_link` and `module_link` targets must exist |

Example (committed):

```json
{ "id": "loop", "page": "sections/loop.html", "title": "The agent loop",
  "summary": "Watch the harness re-send the whole conversation on every request.",
  "activity": "Predict the next request" }
```

```json
{ "id": "module-1", "title": "Build a harness",
  "concept": "Follow the loop from a model request to a tool result.",
  "prompt": "Before you step forward, predict which earlier messages the next request must include.",
  "lab": "Complete the loop exercise, then compare its request bodies with the solution.",
  "coverage": "Visual walkthrough + coding lab", "section": "loop",
  "visual_link": "sections/loop.html", "module_link": "../course/modules/01-build-a-harness/README.md",
  "visual_label": "Try it in the visual", "lab_label": "Test it in the lab" }
```

Section order in `site.json`: anatomy, loop, context, tokens, extensions, inside-extensions, subagents, guardrails, storage, flows, prompt-lab, discovery, verify, review. This must match the hand-written `<nav>` in every page.

### 5.4 `content/quizzes.json`

| Field | Type | Notes |
|---|---|---|
| `review.concept` | string | Concept line on `review.html` |
| `review.module_link` | string | Currently `../course/README.md` |
| `review.question_ids` | string[] | Currently 15 ids: one from each of the 13 lessons plus 2 with `section: "review"` |
| `review.takeaways` | `{title: string, points: string[]}` | Currently "The course in eight ideas" |
| `questions[]` | object | 54 questions: 4 for each of 13 lessons, 2 for `review` |
| `questions[].id` | string | Unique, e.g. `anatomy-harness-role` |
| `questions[].section` | string | A `site.json` section id |
| `questions[].prompt` | string | |
| `questions[].choices` | string[] | At least 2, non-empty, no duplicates; all 54 have 4 |
| `questions[].answer` | int | Zero-based index |
| `questions[].explanation` | string | Shown after answering |

Example: `{"id": "anatomy-harness-role", "section": "anatomy", "prompt": "What does the harness do that the model cannot do on its own?", "choices": ["...", "...", "Runs tools, manages context, and enforces permissions", "..."], "answer": 2, "explanation": "..."}`.

### 5.5 Common lesson-file keys the framework reads

`initSection` reads `concept`, `module_link`, `findings` (object of name to sentence) and `takeaways` (`{title, points}`). Lesson files also carry `source_note`, `scenario` (`{heading, text, facts: [{label, value}]}`) and `id`; these are rendered by each controller, not by `common.js`. Exact per-lesson schemas are in `check.py` (section 8.3) and the lesson reference files.

### 5.6 Page skeleton (worked example: `sections/loop.html`)

| Lines | Part | Contract |
|---|---|---|
| 1-9 | `<!doctype html>`, `lang="en"`, charset, viewport, `<title>The agent loop \| Inside the Harness</title>`, theme script, `../assets/css/site.css` | Title format `<Lesson> \| Inside the Harness` |
| 11 | `a.skip-link[href="#main"]` | |
| 12-35 | `header.site-header > div.site-header-inner`: `a.site-name` (inline 22 by 22 SVG mark, `aria-hidden`), `nav.site-nav[aria-label="Sections"] > ul > li > a` (14 links, `../sections/<id>.html`), `button#theme-toggle.button` "Theme" | Nav order drives the pager. The SVG mark must keep `aria-hidden="true"` for `check.py` |
| 37 | `main#main.page` | Flows uses `class="page flow-page"` |
| 38-41 | `p.badge` "Section 2 of 14", `h1`, `p.concept[data-content=concept]`, a `p.note` with `span.badge` "Illustrative" and a sentence | The first `.badge` is restyled as a kicker |
| 44-50 | `section.scenario[aria-labelledby=scenario-heading]`: `h2#scenario-heading.scenario-kicker`, `p#scenario-text`, `dl#scenario-facts.scenario-facts` | Filled from `scenario` |
| 53-88 | `section.stage` (markup in section 6.4) | ids `narrative-*` here; each lesson uses its own prefix |
| 91-96 | Predict panel: `section.section-block.panel`, `#predict-question`, `div.choices[role=group]`, `p.reveal[aria-live]` | Optional per lesson |
| 98-101 | `section.section-block.panel.finding[data-content=takeaways][hidden]` with `h2#takeaways-title` and empty `ol` | Unhidden by `fillTakeaways` |
| 103-106 | `section.section-block.panel.quiz` with `h2#quiz-heading` "Check your understanding" and `div#quiz[data-quiz="loop"]` | |
| 108 | `p.section-block > a[data-content=module-link]` with fallback text and `href="../index.html"` | Fallback works without JS |
| 109 | `p.note#source-note` | Some lessons use another id (`walk-note`, `subagents-note`, ...) |
| 112-117 | `footer.site-footer`: "Numbers come from running the course harness unless marked illustrative." and "Course map" link | |
| 119-120 | `<script type="module" src="../assets/js/loop.js">`, then `quiz.js` | Review page: only `quiz.js` plus an inline module calling `initPage(); initSection("quizzes", (d) => d.review)` |

The pager is not in the HTML; `initPage` appends it as the last child of `<main>`.

---

## 6. Behaviour and algorithms

### 6.1 Theme

- First paint: the inline script applies a saved choice; with none, no `data-theme` is set and CSS follows `prefers-color-scheme`.
- `currentTheme()` returns `data-theme` if set, else the media query result.
- Toggle click: sets `data-theme` to the opposite, saves it, re-renders. The button text names the target theme ("Light theme" when dark, "Dark theme" when light); `aria-pressed` is `true` in dark. Before JS runs, it reads "Theme".
- Scripts never set colours. SVG elements receive classes; the stylesheet maps them to tokens, so no redraw is needed on theme change.

### 6.2 Navigation, `aria-current` and pager

1. `here` = current URL with hash and search cleared.
2. Every `.site-nav a` whose resolved `href` equals `here.href` gets `aria-current="page"`.
3. `addPager(links, index)`: if the current page is in the nav, append `nav.pager[aria-label="Previous and next section"]` with `a.pager-prev` "Previous: <link text>" and `a.pager-next` "Next: <link text>" where they exist. Not in the nav (landing, reader, `_style.html`): no pager. First lesson has only Next; Final review only Previous.
4. Matching is exact. A URL such as `.../sections/` (directory index) or with different case does not match.

### 6.3 Progress

`initQuizzes` marks a section complete when its last question is answered, whatever the score. The landing page shows a `span.card-done` (SVG check plus "Completed") in the card's `.card-meta`. Nothing is sent anywhere.

### 6.4 Stage markup contract

```html
<section class="stage" aria-labelledby="X-heading">
  <h2 id="X-heading" class="visually-hidden">Walkthrough</h2>
  <div class="stage-pin">
    <div class="stage-inner">
      <div class="stage-text">
        <p class="stage-step" id="X-status"></p>
        <p class="stage-caption-text" id="X-caption" aria-live="polite"></p>
        <p class="stage-motion" id="X-motion" hidden>Your device asks for reduced motion, so this stays still. <button type="button" class="button">Turn on motion</button></p>
      </div>
      <div class="stage-scene" id="X-scene"></div>
      <div class="stage-foot">
        <div class="stage-controls">
          <ul class="legend"></ul>
          <div class="stepper">
            <button type="button" class="button button-primary" id="X-play" aria-pressed="false">Play</button>
            <button type="button" class="button" id="X-prev">Back</button>
            <button type="button" class="button" id="X-next">Next</button>
          </div>
          <label class="stage-seek"><span class="visually-hidden">Position in the walkthrough</span>
            <input type="range" id="X-seek" min="0" max="N" step="0.01" value="0"></label>
        </div>
      </div>
    </div>
  </div>
</section>
```

`runStagePlayer` requires all of `caption`, `status`, `play`, `prev`, `next`, `seek`, `motionNote` (the `.stage-motion` element containing one `button`). The Present button is inserted after Next at runtime.

### 6.5 Scroll reveal

Skipped without `IntersectionObserver` or under reduced motion. Each `main > section` or `main > .section-block` whose top is below the first screen gets `.reveal` (opacity 0, translateY 14px) and is observed with `rootMargin "0px 0px -8% 0px"`; on first intersection it gets `.is-shown` (600 ms transition) and is unobserved. Content already on screen is never hidden. Print shows everything.

### 6.6 Landing page

- Static fallback: `index.html` ships 14 plain cards (`li > article.card > h3 > a`) so the map works without JS or if `site.json` fails; `initLanding` replaces them.
- Card: `div.card-meta` with the two-digit number (and the Completed marker), `h3 > a` (title link; `::after` covers the card so the whole card is clickable with one tab stop), `p` summary, `div.card-activity`.
- Hero (`initHero`): loads `anatomy.json`; `mountWorld(#hero-world)`; scene set to `role="group"`; the model and six components become `role="button"`, `tabindex="0"`, `aria-labelledby` pointing at their own text nodes (ids `hero-<id>-label-<n>`), class `is-selectable`, click and Enter/Space select. Selection (default `model`) sets `#hero-part-title` to `label` and `#hero-part-copy` to `what`, toggles `.is-active` and `aria-pressed`. It is re-applied after each layout redraw.
- Curriculum (`initCurriculum`): one `button.module-choice` per module (two-digit number plus title, `aria-controls="module-detail"`), first selected. Detail: `span.badge` coverage, `h3` title, `p` concept, two `div.module-task` (`visual_label`/`prompt`, `lab_label`/`lab`), and two links "Open the visual" (primary) and "Open the written lab".

### 6.7 Error handling when content fails to load

| Failure | Result |
|---|---|
| `fetch` rejects (e.g. `file://`, offline) | `loadContent` throws "Could not load X.json (message)."; `initSection`/`initLanding` call `showLoadError` and return `null`; controllers must check for `null` and stop. On `file:` the alert adds the serve instruction |
| HTTP error | "Could not load X.json (HTTP 404)." |
| Invalid JSON | Browser `SyntaxError` message in the same alert |
| `quizzes.json` fails | `quiz.js` shows its own alert; a page can show two alerts (lesson and quiz) |
| Hero `anatomy.json` fails | Alert; the rest of the landing page still works |
| Controllers that call `loadContent` directly (flows, discovery, verify, prompt-lab) | They import `showLoadError` and handle it themselves |
| Reader: bad `src` or failed fetch | `p.load-error[role=alert]` replaces the article |
| Missing font files | Browser falls back to the system stacks; one failed request per missing file; no error shown |
| No `localStorage` | Theme not remembered, progress not saved; quiz says so |

There is no retry and no offline cache (no service worker).

### 6.8 Reduced motion summary

| Mechanism | Reduced motion behaviour |
|---|---|
| `createClock` | Starts with motion off; `setTarget` draws the target at once |
| `runStagePlayer` | No autoplay; note shown; Play acts as Next; starts at end state of event 1; "Turn on motion" overrides for that stage only |
| `scene.animate` | Applies the last keyframe at once (does not honour the per-stage override) |
| CSS | Global rule zeroes transition and animation durations (`site.css:832`); explicit `animation: none` for `.stage-wire`, caption `.is-fresh`, landing ring/spoke/core, `.stage-model-box`; `.reveal` shown; `.card:hover` no lift |
| Scroll reveal | Disabled |

### 6.9 Asset versioning (`stamp.py`)

Regexes:

- `HTML_ASSET = ((?:src|href)=")((?!https?:|//|#)[^"?]+\.(?:js|css))(")`: double-quoted `src`/`href` ending `.js` or `.css` with no query, in HTML only.
- `JS_IMPORT = ((?:from|import)\s*\(?\s*["'])(\.{1,2}/[^"'?]+\.js)(["'])`: relative `.js` specifiers in `from "..."` and `import("...")`, in both `.js` files and HTML inline modules.
- `VERSION_CONST = const ASSET_VERSION = "[^"]*";`: replaced in any `.html`/`.js`.

`stamp(site, version)` walks `site.rglob("*")`, processes `.html` and `.js` only, writes changed files, returns the count (48 files on the current tree). `main()` requires exactly two arguments (else prints the docstring, exit 2) and a version matching `[A-Za-z0-9._-]+` (else exit 2). Because the patterns exclude URLs that already contain `?`, re-running does not double-stamp script URLs; `ASSET_VERSION` is overwritten.

Not stamped: font URLs inside `site.css`, content JSON URLs (handled by `ASSET_VERSION` in `loadContent`), and course files fetched by the reader.

### 6.10 Local server (`serve.py`)

`SITE_ROOT` = `harness-site/`. Options `--port` (default 8000), `--bind` (default `127.0.0.1`). If `harness-site/../course` is a directory, it serves the parent folder and prints `http://<bind>:<port>/harness-site/`; otherwise it serves the site folder. `ThreadingHTTPServer`; MIME overrides `.js`/`.mjs` `text/javascript`, `.json` `application/json`, `.css` `text/css`, `.svg` `image/svg+xml`; every response has `Cache-Control: no-store`. Ctrl+C prints "Stopped."

### 6.11 Publish pipeline (`.github/workflows/pages.yml`)

| Item | Value |
|---|---|
| Triggers | push to `main` and pull requests touching `harness-site/**`, `course/**`, `prompt-lab/README.md`, the workflow file; manual `workflow_dispatch` |
| Permissions | `contents: read` (deploy job adds `pages: write`, `id-token: write`) |
| Concurrency | group `pages-${{ github.ref }}`, `cancel-in-progress: false` |
| Job `check` | `actions/checkout@v4`, `actions/setup-python@v5` Python 3.12, `python3 harness-site/tools/check.py` |
| Job `build` | needs `check`; only when not a PR and ref is `refs/heads/main`. `actions/configure-pages@v5`; `mkdir _site`; `cp -r harness-site course _site/`; copy `prompt-lab/README.md` to `_site/prompt-lab/`; `stamp.py _site/harness-site "${GITHUB_SHA::12}"`; `rm -rf _site/harness-site/tools`; `find _site/course -iname '*INSTRUCTOR*' -delete`; write `_site/index.html` with a meta refresh to `harness-site/index.html`; `actions/upload-pages-artifact@v3` with `path: _site` |
| Job `deploy` | needs `build`; environment `github-pages`; `actions/deploy-pages@v4`. Separate from build because the artifact lookup failed when done in the same job (comment in file) |

On the enterprise network this workflow is GitHub-specific and is to be replaced by an internal job that performs the same build steps (`docs/ENTERPRISE_REBUILD.md` section 6.9).

---

## 7. Configuration

There are no environment variables. Configuration lives in files:

| Setting | Where | Default |
|---|---|---|
| Content version | `common.js:21` `ASSET_VERSION` | `"dev"` |
| Storage keys | `common.js:23-24` | `harness-theme`, `harness-progress` |
| Course location | `site.json` `written_course_link`, every `module_link`, `curriculum[].module_link` | `../course/...` relative to site root |
| Reader allowed root | `doc.js:16` | Parent of the site folder |
| Reader file types | `doc.js:17` | md, markdown, txt, py, json, jsonl, toml, yaml/yml, sh, cfg, ini, csv, sql |
| Server port/bind | `serve.py` flags | 8000, 127.0.0.1 |
| Deploy version | `stamp.py` argument | CI uses the first 12 characters of the commit SHA |

### 7.1 CSS tokens (`site.css:46-144`)

| Token | Light | Dark (system and manual) |
|---|---|---|
| `color-scheme` | light | dark |
| `--bg` | `#faf7f1` | `#0f1218` |
| `--surface` | `#ffffff` | `#171b23` |
| `--surface-2` | `#f0ece3` | `#1f2430` |
| `--text` | `#17181c` | `#e8eaef` |
| `--muted` | `#5a5f6b` | `#a3a9b6` |
| `--border` | `#ddd7ca` | `#2e3442` |
| `--accent` | `#0f766e` | `#2dd4bf` |
| `--accent-2` | `#4f46e5` | `#818cf8` |
| `--success` | `#15803d` | `#4ade80` |
| `--warning` | `#b45309` | `#fbbf24` |
| `--danger` | `#b91c1c` | `#f87171` |
| `--focus` | `#2563eb` | `#93c5fd` |
| `--role-system` | `#64748b` | `#94a3b8` |
| `--role-tools` | `#0284c7` | `#38bdf8` |
| `--role-instructions` | `#65a30d` | `#a3e635` |
| `--role-user` | `#db2777` | `#f472b6` |
| `--role-model` | `#4f46e5` | `#818cf8` |
| `--role-result` | `#d97706` | `#fbbf24` |
| `--role-summary` | `#94a3b8` | `#64748b` |
| `--role-skill` | `#0f766e` | `#2dd4bf` |
| `--role-subagent` | `#9333ea` | `#c084fc` |
| `--shadow` | `0 1px 2px rgb(40 30 10 / 0.04), 0 8px 28px rgb(40 30 10 / 0.06)` | `0 1px 2px rgb(0 0 0 / 0.4), 0 4px 16px rgb(0 0 0 / 0.3)` |

Theme-independent: `--font-display: "Fraunces", "Iowan Old Style", "Palatino Linotype", Georgia, serif`; `--font-text: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`; `--font-mono: "JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace`; `--radius: 10px`; `--radius-sm: 6px`; `--gutter: 32px`; `--max-width: 1560px`; `--dur-ui: 180ms`; `--dur-explain: 900ms`; `--ease: cubic-bezier(0.2, 0.7, 0.2, 1)`. Runtime: `--header-h` (set by the stage player; CSS default `80px`).

Dark values are written twice, under `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {...} }` and `:root[data-theme="dark"] {...}`. Both copies must be kept identical.

Stage tokens, defined on `.stage` (`site.css:1253-1293`), which also override some base tokens inside the stage:

| Token | Light | Dark |
|---|---|---|
| `--stage-bg` | `#f3eee3` | `#101116` |
| `--stage-glow-a` | `rgba(79, 70, 229, 0.10)` | `rgba(139, 140, 249, 0.16)` |
| `--stage-glow-b` | `rgba(15, 118, 110, 0.08)` | `rgba(45, 212, 191, 0.10)` |
| `--stage-line` | `#a8a294` | `#5b5e6c` |
| `--stage-quiet` | `#b9b3a5` | `#6d7080` |
| `--stage-track` | `rgba(23, 24, 28, 0.05)` | `rgba(255, 255, 255, 0.04)` |
| `--stage-frame` | `rgba(15, 118, 110, 0.06)` | `rgba(45, 212, 191, 0.05)` |
| `--stage-model` | `#ffffff` | `#17182a` |
| `--stage-on-role` | `#ffffff` | `#0c0d11` |
| `--stage-edge` | `rgba(23, 24, 28, 0.35)` | `rgba(255, 255, 255, 0.6)` |
| `--border` (in stage) | `#d5cebf` | `#2d2f38` |
| `--surface` (in stage) | `#fbf8f2` | `#191b22` |
| `--text`, `--muted` (in stage) | inherited | `#f6f2e9`, `#a7a295` |
| `--accent`, `--accent-2`, `--role-model` (in stage) | inherited | `#2dd4bf`, `#8b8cf9`, `#8b8cf9` |

### 7.2 Stylesheet architecture

Order in `site.css` (later rules intentionally override earlier ones):

| Lines | Block |
|---|---|
| 18-42 | 0. `@font-face` x3 (`font-display: swap`; weights 100-900, JetBrains Mono 100-800) |
| 44-144 | 1. Tokens, dark media copy, manual dark copy |
| 146-202 | 2. Base: `box-sizing`; `[hidden] { display: none !important; }`; body 1.0625rem/1.6 (1.125rem at >= 1600px); headings; links; `:focus-visible` 3px `--focus` outline offset 2px; `.visually-hidden`; `.skip-link` |
| 204-283 | 3. Chrome: sticky `.site-header` (z-index 5, translucent `color-mix` background, blur 8px), `.site-header-inner`, `.site-name`, `.site-nav`, `.site-footer`, `.load-error` |
| 285-325 | 4. Layouts: `.page` (max-width, padding 32px gutter), `.lede`, `.concept`, `.hero` (5fr/7fr grid), `.section-block` (48px margins), `.sandbox` (2fr / minmax(400px,1fr)) |
| 327-511 | 5. Components: `.button`, `.button-primary`, `[aria-pressed=true]`, `.stepper`, `.panel`, `.badge`, `.card-grid`, `.card`, `.card-meta`, `.card-done`, `.legend`, `.swatch-grid`, `.visual-frame` (svg max-height 72vh), `.note`, `.readouts`, `.stage-label`, `.seen-list`, `kbd`, `.keys`, `.choices`, `.reveal` (predict reveal box) |
| 513-600 | 6. Scene primitives: `.scene`, model, ring, pills, spokes, actor, world, `.role-*` fills, hatch, window, limit/threshold, arrows, selectable parts, `.is-gone` |
| 601-776 | Tabs, anatomy tour, wire, charts, token growth, extensions flow/grid/scenarios (shared and lesson classes mixed) |
| 777-806 | Quiz classes |
| 808-823 | Loop scene, `.is-stale` (dashed, faded) |
| 825-839 | 7. Motion and the global reduced-motion rule |
| 841-910 | Lesson block `ix-` (inside an extension) |
| 912-958 | Landing instrument panel (hero, cards, curriculum) |
| 960-1006 | `flow-` (flow simulations); also the nav flex fix (`.site-nav { flex: 1 1 0; min-width: 0 }`) |
| 1008-1110 | `lab-`/`chart-` (prompt lab), `discovery-`, `verify-` |
| 1113-1128 | `.finding`, `.pager`, `.explain` |
| 1130-1241 | 8. Editorial layer: serif display type, kicker badge, standfirst, hairline sections, pill buttons, pull-out takeaways with large counters, landing table-of-contents cards, `.stat-row`, chart scaffolding, `.reveal` scroll animation and its print and reduced-motion overrides |
| 1243-1512 | 9. Stage: tokens, `.stage-pin` (height `calc(100svh - var(--header-h, 80px))`, min 560px, `100vh` fallback first), `.stage-inner`, `.stage-scene`, `.stage-foot`, `.stage-step`, `.stage-caption-text` (+ `stage-rise` 520 ms), controls, Present mode, generic stage SVG classes (`.stage-svg`, wires with `stage-drift`, nodes, ledger, model, bars, dots, flyers), phone rules, nav phone rules, landing ambient motion, `.stage-motion`, `stage-breathe`, `.stage-seen` sheet, `.scenario` |
| 1514-1525 | Context stage classes (`stage-threshold`, `stage-banner`, `stage-bar-cut`, `stage-call`) |
| 1527-1549 | Reader (`.doc-page` max 860px, `.doc`, `.doc-code`, `.doc-table`) |
| 1551-1827 | Lesson blocks by prefix: `tk-` (token growth), `ex-` (extension chooser stage), `st-`/`store-` (storage), `an-` (anatomy walkthrough), `ca-` (caching), `dv-` (discovery stage), `.stage-text` rules (1656-1666), `vf-` (verify stage), `fl-` (flow stage), `pl-` (prompt-lab stage), `sa-` (subagents), `gr-` (guardrails) |

Rules that must not be lost: `[hidden] { display: none !important; }`; `.stage { overflow: clip; }` and full-bleed `width: 100vw; margin: 40px 0 72px calc(50% - 50vw)`; "no filters on anything that moves" (glows use radial gradients; the only filter is a static drop-shadow on `.stage-flyer`); Present mode `position: fixed; inset: 0; z-index: 1000; height: 100dvh` and `html.is-presenting-stage { overflow: hidden }`.

### 7.3 Breakpoints

| Value | Kind | Effect |
|---|---|---|
| >= 1600px | CSS min-width | Body font 1.125rem |
| <= 1350px | CSS | Landing hero gap and card grid adjustments |
| <= 900px | CSS | Flows workbench single column (rule appears twice, 1638 and 1729) |
| <= 760px | CSS, main phone breakpoint | Nav becomes one horizontally scrolling row (`order: 3`, hidden scrollbar); stage padding 12/16px; stage foot one column; caption 1.02rem; legend and `.only-wide` hidden; `.sandbox`, `.scenario`, `.ix-detail` stack; landing cards one column; `.stage-seen` full width; `.stage-call` hidden; lesson-specific tweaks |
| >= 761px | CSS | `.only-narrow` hidden |
| <= 640px | CSS | `.explain` one column |
| <= 619px | CSS | Present button hidden |
| < 620px container | JS (`*-stage.js`, inside-extensions) | Stage uses its tall layout |
| < 560px container | JS (`scene.mountWorld`) | World uses its tall layout |

Tested widths per the README and brief: 1280, 1440, 1920, and about 390.

### 7.4 Print

Only `@media print { .reveal { opacity: 1; transform: none; } }` (`site.css:1241`). There is no print stylesheet beyond this; printed stages will show the current frame. Not determined from the code whether print is a requirement.

---

## 8. Tests and checks

### 8.1 Running

```bash
python3 harness-site/tools/check.py        # from anywhere; resolves paths from its own location
```

Output: one line per group with `ok` or `N problem(s)`, then `WARN` lines, then `FAIL` lines, then either `check.py: all checks passed (W warning(s)).` (exit 0) or `check.py: N problem(s) found.` (exit 1). The committed tree passes with 0 warnings.

### 8.2 File walking

- `site_files(suffixes)` (`check.py:178`): every file under `harness-site/` with a matching suffix, sorted, skipping any path with a part in `SKIP_DIRS = {"tools", ".git", "node_modules"}`.
- `TEXT_SUFFIXES = {.html, .css, .js, .json, .md}` (characters check). The URL check uses `.html, .css, .js, .json` (not `.md`).
- `is_relative_reference(ref)`: false for empty, `#...`, `data:`, `mailto:`, `javascript:`, or anything with a scheme or netloc.
- `resolve(base, ref)`: path part of `ref` resolved against the referring file's folder.

### 8.3 Check groups (order in `main()`, `check.py:1562`)

1. **content JSON** (`check_content`, `:477`)
   - Every file named in `CONTENT_SCHEMAS` must exist.
   - Every `content/*.json` must parse. A file without a schema gives a warning only.
   - `check_keys`: each schema key present and of the given type (`int` excludes `bool`; a `float` schema rejects ints).
   - `check_takeaways` on every file: if `takeaways` present it needs `title` (str) and non-empty `points` of non-blank strings; `findings` (if present) must map names to non-blank strings.
   - `site.json`: section keys `id`, `page`, `title`, `summary` (str); page file exists; curriculum exactly 7 with ids `module-1`..`module-7`, all eleven string keys, unique, `visual_link` path equals its section's `page`, link targets exist.
   - Every `steps[]` entry anywhere at root: `{text: str, state: dict}`.
   - Per-file functions (below).
   - Links: every string value whose key ends in `link` or is `page` (`find_links`), if relative and missing on disk, is a warning ("is course/ copied in?").
2. **stated findings** (`check_finding_slots`, `:464`): every `data-finding="name"` in `sections/<stem>.html` must have `findings.name` in `content/<stem>.json`. It checks presence only, not that the sentence agrees with data.
3. **HTML references and accessibility** (`check_html`, `:494`, `PageParser`, `:1443`): for every `.html`: each `href`/`src` outside `<svg>` that is relative must exist; root-absolute paths (`/x`) are errors; `<img>` needs `alt`; each top-level `<svg>` needs `aria-hidden="true"` or `role="img"` with `aria-label` or `aria-labelledby`; `aria-labelledby` ids on top-level SVGs must exist in the page; each `<button>` needs `aria-label` or text outside nested SVG. CSS `url()` references (fonts) are not checked.
4. **absolute URLs** (`check_urls`, `:1514`): `https?://[^\s"'`)<>]+` on each line; allowed only the SVG, XLink and XHTML namespaces (trailing `.,;` stripped before comparison).
5. **characters and wording** (`check_characters`, `:1530`): any code point in `PICTOGRAPHIC_RANGES` is an error: U+2190-21FF arrows, U+2300-23FF technical, U+2460-24FF enclosed alphanumerics, U+25A0-25FF geometric shapes, U+2600-27BF symbols and dingbats, U+2900-297F, U+2B00-2BFF, U+3030, U+303D, U+3297-3299, U+FE0F, U+200D, U+1F000-1FAFF, U+E0020-E007F. Also the word `beginner`, case-insensitive. Consequence: write arrows in CSS as escapes (`content: "  \2192"` at `site.css:1210`), never as literal characters. Characters such as U+00B7 and U+00D7 are allowed.
6. **JS imports** (`check_imports`, `:1543`): `IMPORT_RE` finds `import|export ... from "x"` and `import("x")` in every `.js` and in every `.html` (inline modules); relative or root specifiers must resolve to files. Bare side-effect imports (`import "./x.js";`) are not matched. The pattern also matches `import("./loop.js")` inside a JSDoc comment in `loop-stage.js` (harmless while the file exists).

### 8.4 `CONTENT_SCHEMAS` (root keys and types)

| File | Required root keys |
|---|---|
| `site.json` | title str, description str, written_course_link str, sections list |
| `anatomy.json` | takeaways dict, id, concept, module_link str, walk dict, components list, model dict, model_only str, intro str, bubble dict |
| `loop.json` | id, concept, module_link str, steps list, tokens_per_block int, fixed list, session list, predict dict, scenario dict, takeaways dict |
| `context.json` | id, concept, module_link str, steps list, source_note str, scenario, replay, lab_a, findings, takeaways dict |
| `tokens.json` | id, concept, module_link str, steps list, source_note str, scenario, compare, caching, takeaways dict |
| `extensions.json` | id, concept, module_link str, steps list, mechanisms list, attributes list, flow dict, scenarios list, rules_of_thumb list, takeaways dict, source_note str |
| `quizzes.json` | review dict, questions list |
| `subagents.json` | id, concept, module_link, source_note str; scenario, stage dict; events list; cost, when, brief, caveats, practice, takeaways dict |
| `guardrails.json` | id, concept, module_link, source_note str; scenario, stage dict; events list; layers, handling, filtering, caveats, practice, takeaways dict |
| `storage.json` | id, concept, module_link, source_note str; scenario dict; zones, stores list; context dict; counter str; events list; routes, table, ask, spill, takeaways dict |
| `flows.json` | id, concept, module_link, source_note str; flows list; ui dict; takeaways dict |
| `inside-extensions.json` | id, concept, module_link, source_note, task str; scenario dict; lenses list; measured, session, ledger, takeaways dict |
| `prompt-lab.json` | id, concept, module_link, source_note, scope str; scenario, stage dict; synthetic str; variants, charts, predictions_text, outcomes, harness_codes dict; generations list; takeaways dict |
| `prompt-lab-results.json` | source, created str; synthetic bool; tasks, models list; one_shot, harness dict; per_correct list; judge dict; predictions list |
| `discovery-results.json` | generated_by, source, created str; agent, catalogue, limits dict; questions, designs, sessions list |
| `discovery.json` | id, concept, module_link, source_note str; tokens_per_block int; block_scale, banner, scope_note str; legend, scene, outcomes, received, narrative dict; steps list; predict, sandbox, takeaways, scenario, outcome_short dict |
| `verify-results.json` | generated_by, source, created str; reviewer, pack, budget dict; reports, checks, results list; verifiers dict |
| `verify.json` | id, concept, module_link, source_note, banner, scope_note str; faults, truth, report, checks, groups, verdict, results, bars, summary dict; steps list; predict, sandbox, scenario, stage, takeaways dict |

`context.json` and `tokens.json` carry empty `steps` arrays only because `SECTION_KEYS` requires the key.

### 8.5 Per-lesson functions (rules in brief)

| Function | Rules |
|---|---|
| `check_quizzes` (`:1019`) | review keys and takeaways; each question has the six keys; at least 2 non-empty, unique choices; answer in range; the correct choice may be the strictly longest in at most half the questions; ids unique; section ids known; each non-review section has 3 to 4 questions; review ids exist; review covers every non-review section |
| `check_loop` (`:1391`) | scenario facts `{label, value}`; session `stage` in ask/decide/run/return/answer; `explain` string; items `{id, role, label, tokens}` with role in the seven roles; `stale` names a known item; `steps[].state.session_step` indexes the session; predict `{question, choices, reveal}` |
| `check_anatomy` (`:1341`) | components exactly the six, each with seven string keys; model and bubble keys; walk keys; each event has title/carry/caption; paths move only along drawn lines (ring to ring, ring to model, you to interface, tools to world), start where the last ended, reach all six, end at you; a model-alone event only last |
| `check_context` (`:1326`) | scenario; replay `{title, limit int, threshold float, requests}`; each request's parts plus results equals `reported` |
| `check_tokens` (`:1278`) | scenario; compare with exactly two sessions, requests numbered 1..n with positive tokens; one caption per request of the longer session; allowed placeholders; caching keys, `stage` keys (`CACHE_STAGE_KEYS`), non-empty `explain`; `0 <= cached <= tokens` |
| `check_extensions` (`:1232`) and `check_extensions_timeline` (`:1178`) | mechanisms carry every attribute; decision flow nodes valid, every path ends at a result without loops; `share_yes` names a mechanism; scenarios name known mechanisms; timeline rows/triggers valid; every token size shown equals the measured figure from `inside-extensions.json`/`context.json`; caption placeholders only `{tokens}`/`{own}` when fillable |
| `check_inside_extensions` (`:1106`) | unique event ids; roles, `when` conditions, non-negative ints; `ctx` main or sub; `ledger.expected` has all 8 mechanism combinations and each equals `compose()` from `measure_inside_extensions.py`; triage char counts match texts; plugin always-on sum; lenses exactly mcp, skill, subagent, plugin; step `at`, `focus`, `effect`, `combo`, wire indexes valid; placeholders resolve to numbers |
| `check_subagents` (`:233`) | exactly two jobs; windows fit the limit; one each of ask/brief/start/return/answer; known kinds and placeholders; cost table three columns; practice answers among choices |
| `check_guardrails` (`:313`) | gates filter, rules, sandbox in order; tiles project and shared; legend kinds; events agree with gates that are on (a stopped call changes nothing; sandbox on never deletes shared); starts `ask`, ends `end`; table rows full; practice answers valid |
| `check_storage` (`:397`) | zones exactly local, harness, service; store keys; at most 4 harness stores; `files` present; at least 6 events; moves between known places and only via the context across holders; some move is sensitive; only `{places}` placeholder; table and routes column counts |
| `check_flows` (`:567`) | flows permissions, verification, network in order; required keys; fixed control and node id sets; node coordinates within x 82-938, y 40-365; bindings valid; at least two experiments that set every control to a valid value |
| `check_prompt_lab` (`:632`) | the seven chart texts and no others; result scores in 0..1; stage steps valid; a label for every variant; distinct harness letters; prediction texts and outcome labels; synthetic banner when results are synthetic |
| `check_discovery_results` (`:688`) | catalogue SHA-256 equals `prompt-lab/discovery/synthetic/catalog.yaml` (warning if absent); `synthetic: true`; agent kind mock or model; only practice question ids (prefix `p`); per-request parts sum to totals and session sums; result size limit; one session per design and question |
| `check_discovery` (`:780`) | no figure of three or more digits in text; labels and sentences for every part, outcome and compare key; placeholders known; `#agent-banner` in the page; sandbox options equal recorded design values; steps reference recorded requests and calls |
| `check_verify_results` (`:898`) | pack SHA-256 of practice reports plus their key; no held-back report id (ids read from the held-back file, never printed beyond the id); `synthetic: true`; reviewer kind; fault exactly when wrong; results and checks complete and ordered; query counts; named verifiers' scores equal `verify_score()` |
| `check_verify` (`:960`) | texts for all compare keys, verdicts, results, truth, groups; predict; `#reviewer-banner` in the page; check and fault texts; placeholders known; steps name recorded reports and checks; join bars only on the join fault; presets and summary name recorded verifiers |

### 8.6 What is not covered

- No automated browser test. Rendering, motion, keyboard, theme, widths, console errors and reduced motion are manual (brief section 12; `docs/BUILD_SPEC.md` section 8; README "Check").
- No unit test for `common.js`, `scene.js`, `quiz.js`, `stage-clock.js`, `stage-player.js`, `present.js`, `markdown.js` or `doc.js`. The three Node scripts cover lesson models only.
- Nav consistency across pages, "Section N of 14" badges, and `site.json` order are not checked against each other.
- CSS `url()` targets and font presence are not checked.
- `tools/` is excluded from every check.
- `serve.py` and `stamp.py` have no tests.

---

## 9. Invariants and rules

1. No network at runtime: no `http(s)` URL in HTML, CSS, JS or JSON except the three XML namespaces (`check.py`). No CDN, remote font, analytics or service worker.
2. No build step and no runtime dependency; plain ES modules. The source is never stamped.
3. Every path is relative; scripts resolve from `import.meta.url`; no root-absolute paths (`check.py` errors).
4. All explanatory text in `content/*.json`; only labels and navigation in HTML (brief section 2).
5. Scripts never set colours; classes map to tokens. Dark values exist twice and must match.
6. `[hidden]` always hides.
7. Every storage access in `try/catch`; the site works fully without storage.
8. Content errors are always visible (`role="alert"`), never silent; controllers stop on `null`.
9. An SVG with interactive children uses `role="group"`; others `role="img"` with a label; decorative inline SVG `aria-hidden="true"`.
10. Colour is never the only signal (quiz marks in text, hatched summaries, dashed stale blocks, "Completed" text).
11. Reduced motion: never a blank or half-drawn state; motion only after the reader asks for it.
12. No pictographic characters and not the word `beginner` in any site text file, including `harness-site/README.md`.
13. The nav lists all lessons in `site.json` order on every student page, plus `index.html` and `doc.html`; the badge says "Section N of 14".
14. `COMPONENTS` in `scene.js` equals `HARNESS_COMPONENTS` in `check.py`; `ROLES` keys equal `CONTENT_ROLES`.
15. Quiz: 3 to 4 questions per lesson; review covers every lesson; the right answer is not usually the longest.
16. Only synthetic data and practice items may be published; generated results files are not edited by hand.
17. Published copy: no `tools/`, no `*INSTRUCTOR*` course files, stamped asset URLs, `course/` and `prompt-lab/README.md` beside the site.

---

## 10. Gaps, ambiguities and decisions not to make alone

| Item | Detail | Who decides |
|---|---|---|
| Fonts | Binaries do not survive the transfer. Hashes in section 2 identify the originals. Restoring from an approved internal source is fine; substituting a different family is a design decision | Course owner |
| `_style.html` navigation is stale | Lists 8 of 14 lessons, in a different order. It is not a student page, so no check catches it | Fix freely (it is a mechanical sync), but record it |
| Two stage players | `loop.js` has its own player; behaviour changes must be duplicated or the loop migrated to `runStagePlayer`. Migration changes a lesson's behaviour (its six-step tour) | Course owner for behaviour changes |
| `ENTERPRISE_REBUILD.md` 6.5 describes "stated findings" as checking that sentences match the data | The code checks only that each `data-finding` slot has text | Correct the doc |
| `ENTERPRISE_REBUILD.md` 6.4 calls the schema table `SCHEMA` | It is `CONTENT_SCHEMAS` | Correct the doc |
| Duplicate definitions in `check.py` | `PLACEHOLDER_RE` and the verify constants and schemas are defined twice (identically) at `:119-137` and `:1084-1103` | Safe to deduplicate; keep identical values |
| `steps` on context and tokens | Empty arrays exist only for the schema | Leave unless the schema is changed |
| Font URLs not versioned | `stamp.py` ignores CSS `url()`; fonts change rarely | Not determined |
| Reader renders external links | Course Markdown `http(s)` links become live links in `doc.html` | Not determined whether they should be suppressed on the air-gapped network |
| Print | Only the reveal override exists | Not determined from the code |
| Brief section 10 says "Three to four questions per section" | Check enforces 3 to 4; content has exactly 4 everywhere; `ENTERPRISE_REBUILD.md` says four | Keep 4 |
| CSS comments are stale in places | `.card-grid` comment says "Six sections", phone nav comment says "eleven section links"; duplicate 900px flows rule | Cosmetic |
| CI | `pages.yml` is GitHub-specific; replacing it on the internal network changes publishing | Infrastructure owner (`ENTERPRISE_REBUILD.md` 6.9); publishing needs approval |

---

## 11. Rebuild checklist

Run `python3 harness-site/tools/check.py` after every step; it must pass except where a step says otherwise.

1. **Folders.** Create `harness-site/{assets/{css,fonts,js},content,sections,tools}`. Verify: tree matches section 2.
2. **Tools first.** Write `serve.py` (section 6.10) and `check.py` with the six groups and the generic helpers (sections 8.2, 8.3). Add `CONTENT_SCHEMAS` entries only as files are created (a missing required file is an error). Verify: `check.py` runs and reports cleanly on an empty site once the schema table is empty or files exist.
3. **Fonts.** Place the three WOFF2 files and licences (or leave them absent and record the gap). Verify: hashes (section 2) if originals; pages render with fallbacks otherwise.
4. **Stylesheet core.** Write blocks 0 to 7 of `site.css` with every token in section 7.1 and both dark copies. Verify: toggling `data-theme` on `<html>` in devtools switches every colour; no hard-coded colour outside tokens except Present blank black/white and stage shadows.
5. **`common.js`** with every export in 4.1 and the two storage keys. Verify in a browser: theme survives reload; storage blocked (private mode or devtools) still works; a deliberately misnamed content file shows the alert; opening from `file://` shows the serve instruction.
6. **`scene.js`** (4.2). Verify with `_style.html`: the world in both layouts (resize below 560px container), seven role swatches, hatch on the summary, the context window primitive.
7. **`index.html`, `doc.html`, `site.json`.** Verify: cards and curriculum render; course map fallback present without JS; `doc.html?src=course/README.md` renders; `doc.html?src=https://x`, `?src=../../etc/passwd` and a `.html` file are refused with the message.
8. **`markdown.js`, `doc.js`.** Verify on several course files: headings with ids, nested lists, tables, fenced code with language captions, links between course files stay in the reader, hash scrolling.
9. **`quiz.js`, `quizzes.json`.** Verify: one question at a time; focus moves to Next then to the new prompt; finishing marks the card Completed; `check_quizzes` passes.
10. **`stage-clock.js`, `stage-player.js`, `present.js`** and stage CSS (block 9). Build one lesson stage on them. Verify: autoplay at 55% visibility; pause when scrolled away; dwell timing; loop after 4.5 s; Back/Next/arrows/scrub; disabled states at the ends; reduced motion note and "Turn on motion"; Present mode keys including blanking and Esc; stage fills the screen under the header at 1280, 1440, 1920 and 390.
11. **Lesson pages** following the skeleton in 5.6 (other reference files). Update the nav in every page, `index.html`, `doc.html`; badges "Section N of 14"; pager appears automatically.
12. **Remaining CSS blocks** (editorial layer, landing, reader, lesson prefixes). Verify: no horizontal page scroll at 390; nav scrolls sideways on phones.
13. **`stamp.py`.** Verify on a copy: `python3 harness-site/tools/stamp.py <copy> test1` reports changed files; every `src`/`href`/import has `?v=test1`; `ASSET_VERSION` is `"test1"`; a version with a space exits 2; the source tree is unchanged.
14. **Publish job.** Reproduce the build steps of 6.11 in the internal CI (check, stage `_site` with `harness-site`, `course`, `prompt-lab/README.md`, stamp, remove `tools/`, delete `*INSTRUCTOR*`, root redirect). Verify: published copy loads with networking to anything else disabled; no request leaves the site folder except reader fetches of course files; browser console is clean.
15. **Final pass.** Definition of done in brief section 16 for every page.
