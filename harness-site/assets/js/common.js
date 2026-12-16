import { mountWorld, setSceneInteractive } from "./scene.js";

/*
  common.js: shared behaviour for every page.

  - Theme toggle (light / dark, remembered when storage is available)
  - Content loading from content/*.json
  - Progress (which sections' knowledge checks are finished)
  - Landing page cards and section page header content

  Storage is optional. Every localStorage access is wrapped so the site
  works in private windows and on locked-down machines.
*/

// Site root, resolved from this file's location (assets/js/common.js).
// Resolving against import.meta.url keeps paths working from any subpath.
const SITE_ROOT = new URL("../../", import.meta.url);

// Replaced with the release version at deploy time (tools/stamp.py) so a
// new release never reads content cached from an old one.
const ASSET_VERSION = "dev";

const THEME_KEY = "harness-theme";
const PROGRESS_KEY = "harness-progress";

/* Storage ----------------------------------------------------------------- */

function storageGet(key) {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function storageSet(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Storage unavailable: the choice simply is not remembered.
  }
}

/* Theme ------------------------------------------------------------------- */

function currentTheme() {
  const chosen = document.documentElement.dataset.theme;
  if (chosen === "light" || chosen === "dark") return chosen;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function initThemeToggle() {
  const button = document.getElementById("theme-toggle");
  if (!button) return;

  // The button says what it will switch to, so its label is always accurate.
  const render = () => {
    const isDark = currentTheme() === "dark";
    button.textContent = isDark ? "Light theme" : "Dark theme";
    button.setAttribute("aria-pressed", String(isDark));
  };

  button.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    storageSet(THEME_KEY, next);
    render();
  });

  render();
}

/* Content ------------------------------------------------------------------ */

/** Load content/<name>.json. Throws with a readable message on failure. */
export async function loadContent(name) {
  const url = new URL(`content/${name}.json`, SITE_ROOT);
  url.searchParams.set("v", ASSET_VERSION);
  let response;
  try {
    response = await fetch(url);
  } catch (error) {
    throw new Error(`Could not load ${name}.json (${error.message}).`);
  }
  if (!response.ok) {
    throw new Error(`Could not load ${name}.json (HTTP ${response.status}).`);
  }
  return response.json();
}

export const siteRoot = () => SITE_ROOT;

/** The reader page's address for a written file (see doc.js). */
export function readerLink(url) {
  const reader = new URL("doc.html", SITE_ROOT);
  reader.searchParams.set("src", url.pathname.slice(new URL("../", SITE_ROOT).pathname.length));
  reader.hash = url.hash;
  return reader.href;
}

/**
 * Content links are written relative to the site root; resolve them.
 * Markdown files open in the reader, since a browser shows them as raw text.
 */
export function resolveSiteLink(path) {
  const url = new URL(path, SITE_ROOT);
  return /\.md$/i.test(url.pathname) ? readerLink(url) : url.href;
}

/**
 * Show a visible message when content fails to load. The most common cause
 * is opening the page from file://, where browsers block fetch.
 */
export function showLoadError(error) {
  const box = document.createElement("div");
  box.className = "load-error";
  box.setAttribute("role", "alert");

  const strong = document.createElement("strong");
  strong.textContent = "Content did not load. ";
  box.append(strong, error.message, " ");

  if (window.location.protocol === "file:") {
    box.append(
      "Pages opened directly from disk cannot load content. " +
        "Run python3 tools/serve.py and open the address it prints."
    );
  }

  const main = document.querySelector("main") || document.body;
  main.prepend(box);
}

/* Progress ------------------------------------------------------------------ */

export function getCompleted() {
  try {
    const parsed = JSON.parse(storageGet(PROGRESS_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function markCompleted(sectionId) {
  const done = new Set(getCompleted());
  done.add(sectionId);
  storageSet(PROGRESS_KEY, JSON.stringify([...done]));
}

/* Page setup ---------------------------------------------------------------- */

/** Run on every page: theme toggle and current-page marking in the nav. */
export function initPage() {
  initThemeToggle();

  const here = new URL(window.location.href);
  here.hash = "";
  here.search = "";
  const links = [...document.querySelectorAll(".site-nav a")];
  for (const link of links) {
    if (link.href === here.href) link.setAttribute("aria-current", "page");
  }
  addPager(links, links.findIndex((link) => link.href === here.href));
  revealOnScroll();
}

/**
 * Sections below the first screen rise into place when first scrolled to.
 * Skipped with reduced motion, and anything already on screen is left alone.
 */
function revealOnScroll() {
  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add("is-shown");
      observer.unobserve(entry.target);
    }
  }, { rootMargin: "0px 0px -8% 0px" });
  for (const block of document.querySelectorAll("main > section, main > .section-block")) {
    if (block.getBoundingClientRect().top < window.innerHeight) continue;
    block.classList.add("reveal");
    observer.observe(block);
  }
}

/** Section pages end with links to the sections before and after, in nav order. */
function addPager(links, at) {
  const main = document.querySelector("main");
  if (at < 0 || !main) return;
  const nav = document.createElement("nav");
  nav.className = "pager";
  nav.setAttribute("aria-label", "Previous and next section");
  for (const [offset, word, side] of [[-1, "Previous", "prev"], [1, "Next", "next"]]) {
    const target = links[at + offset];
    if (!target) continue;
    const link = document.createElement("a");
    link.className = `pager-${side}`;
    link.href = target.href;
    link.textContent = `${word}: ${target.textContent.trim()}`;
    nav.append(link);
  }
  if (nav.children.length) main.append(nav);
}

/** Fill the scenario block that introduces a page's animation: heading, text and fact rows. */
export function fillScenario(scenario) {
  document.getElementById("scenario-heading").textContent = scenario.heading;
  document.getElementById("scenario-text").textContent = scenario.text;
  document.getElementById("scenario-facts").replaceChildren(...scenario.facts.map((fact) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const value = document.createElement("dd");
    term.textContent = fact.label;
    value.textContent = fact.value;
    row.append(term, value);
    return row;
  }));
}

/**
 * Fill a page's stated findings and closing takeaways from its content.
 * Both stay hidden when the content has no text for them.
 */
export function fillTakeaways(content) {
  for (const slot of document.querySelectorAll("[data-finding]")) {
    const copy = content.findings?.[slot.dataset.finding];
    if (!copy) continue;
    slot.textContent = copy;
    const box = slot.closest(".finding");
    if (box) box.hidden = false;
  }
  const section = document.querySelector("[data-content='takeaways']");
  const points = content.takeaways?.points;
  if (!section || !points?.length) return;
  section.querySelector("h2").textContent = content.takeaways.title;
  section.querySelector("ol").replaceChildren(...points.map((point) => {
    const item = document.createElement("li");
    item.textContent = point;
    return item;
  }));
  section.hidden = false;
}

/** Small "completed" marker: an SVG check plus text, never color alone. */
function completedMarker() {
  const span = document.createElement("span");
  span.className = "card-done";
  span.innerHTML =
    '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" focusable="false">' +
    '<path d="M2 7.5 5.5 11 12 3.5" fill="none" stroke="currentColor" stroke-width="2.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/></svg>';
  span.append("Completed");
  return span;
}

/** Landing page: fill copy and section cards from content/site.json. */
export async function initLanding() {
  let site;
  try {
    site = await loadContent("site");
  } catch (error) {
    showLoadError(error);
    return null;
  }

  document.querySelector("[data-content='title']").textContent = site.title;
  document.querySelector("[data-content='description']").textContent = site.description;

  const courseLink = document.querySelector("[data-content='course-link']");
  if (courseLink) courseLink.href = resolveSiteLink(site.written_course_link);

  const done = new Set(getCompleted());
  const list = document.querySelector("[data-content='cards']");
  list.replaceChildren();

  site.sections.forEach((section, index) => {
    const item = document.createElement("li");
    const card = document.createElement("article");
    card.className = "card";

    const meta = document.createElement("div");
    meta.className = "card-meta";
    meta.textContent = String(index + 1).padStart(2, "0");
    if (done.has(section.id)) meta.append(completedMarker());

    const heading = document.createElement("h3");
    const link = document.createElement("a");
    link.href = resolveSiteLink(section.page);
    link.textContent = section.title;
    heading.append(link);

    const summary = document.createElement("p");
    summary.textContent = section.summary;

    const activity = document.createElement("div");
    activity.className = "card-activity";
    activity.textContent = section.activity;
    card.append(meta, heading, summary, activity);
    item.append(card);
    list.append(item);
  });

  initCurriculum(site.curriculum);
  initHero().catch(showLoadError);
  return site;
}

/**
 * Section pages: fill the concept line and the "Go deeper" link.
 * `pick` selects the part of the file holding concept and module_link;
 * the review page keeps its copy inside quizzes.json.
 */
export async function initSection(contentName, pick = (data) => data) {
  let data;
  try {
    data = await loadContent(contentName);
  } catch (error) {
    showLoadError(error);
    return null;
  }
  const content = pick(data);

  const concept = document.querySelector("[data-content='concept']");
  if (concept) concept.textContent = content.concept;

  const deeper = document.querySelector("[data-content='module-link']");
  if (deeper) deeper.href = resolveSiteLink(content.module_link);

  fillTakeaways(content);

  return data;
}


/** Reuse the anatomy's content and world; selection is preserved on resize. */
async function initHero() {
  const content = await loadContent("anatomy");
  let selected = "model";
  mountWorld(document.getElementById("hero-world"), (handles) => {
    setSceneInteractive(handles.svg);
    const targets = { model: handles.model, ...handles.components };
    const render = () => {
      const part = selected === "model" ? content.model : content.components.find((c) => c.id === selected);
      document.getElementById("hero-part-title").textContent = part.label;
      document.getElementById("hero-part-copy").textContent = part.what;
      for (const [id, node] of Object.entries(targets)) {
        node.classList.toggle("is-active", id === selected);
        node.setAttribute("aria-pressed", String(id === selected));
      }
    };
    for (const [id, node] of Object.entries(targets)) {
      const part = id === "model" ? content.model : content.components.find((c) => c.id === id);
      node.setAttribute("role", "button");
      node.setAttribute("tabindex", "0");
      const labels = [...node.querySelectorAll("text")];
      labels.forEach((text, index) => { text.id = `hero-${id}-label-${index}`; });
      node.setAttribute("aria-labelledby", labels.map((text) => text.id).join(" "));
      node.classList.add("is-selectable");
      const select = () => { selected = id; render(); };
      node.addEventListener("click", select);
      node.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          select();
        }
      });
    }
    render();
  });
}

/** Module choices connect existing visuals with the curriculum's real labs. */
function initCurriculum(modules) {
  const picker = document.getElementById("module-picker");
  const detail = document.getElementById("module-detail");
  const buttons = [];
  const select = (module, index) => {
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    detail.replaceChildren();
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = module.coverage;
    const heading = document.createElement("h3");
    heading.textContent = module.title;
    const concept = document.createElement("p");
    concept.textContent = module.concept;
    detail.append(badge, heading, concept);
    for (const [label, copy] of [[module.visual_label, module.prompt], [module.lab_label, module.lab]]) {
      const block = document.createElement("div");
      block.className = "module-task";
      const title = document.createElement("h4");
      title.textContent = label;
      const text = document.createElement("p");
      text.textContent = copy;
      block.append(title, text);
      detail.append(block);
    }
    const actions = document.createElement("div");
    actions.className = "hero-actions";
    for (const [label, path, primary] of [["Open the visual", module.visual_link, true], ["Open the written lab", module.module_link, false]]) {
      const link = document.createElement("a");
      link.className = primary ? "button button-primary" : "button";
      link.href = resolveSiteLink(path);
      link.textContent = label;
      actions.append(link);
    }
    detail.append(actions);
  };
  modules.forEach((module, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "module-choice";
    button.setAttribute("aria-controls", "module-detail");
    const number = document.createElement("span");
    number.textContent = String(index + 1).padStart(2, "0");
    button.append(number, module.title);
    button.addEventListener("click", () => select(module, index));
    buttons.push(button);
    picker.append(button);
  });
  select(modules[0], 0);
}
