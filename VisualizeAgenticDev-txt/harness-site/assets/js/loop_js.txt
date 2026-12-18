/*
  loop.js: the agent loop section.

  One recorded session, shown on one stage (loop-stage.js):
  - left alone, the stage plays a six-step tour with a caption per step;
  - Back, Next, the arrow keys and the scrub bar move through all fourteen
    events of the session, each with its own explanation;
  - "What does the model see?" lists every item in the current request.

  The session is turned into a list of snapshots up front (buildSession).
  Each snapshot is a complete, immutable description of one event, so any
  position can be shown from any other.
*/

import { initPage, initSection } from "./common.js";
import { ROLES, legendSwatch } from "./scene.js";
import { mountLoopStage } from "./loop-stage.js";
import { addPresentMode, isPresenting } from "./present.js";

const fmt = (n) => n.toLocaleString("en-US");
const sum = (items) => items.reduce((total, item) => total + item.tokens, 0);

/* Session model -------------------------------------------------------------- */

/**
 * Turn loop.json into snapshots.
 *
 * The rules, which are the concept the section teaches:
 * - The conversation starts as the fixed overhead (system prompt, tools,
 *   CLAUDE.md). Every event's item is appended to it.
 * - On "decide" and "answer" steps the harness sends a request. The request
 *   is the whole conversation so far, before the model's reply is added.
 * - A "stale" marker flags an earlier item as outdated. It stays in the
 *   conversation and keeps being sent; only its appearance changes.
 *
 * Items are copied when marked stale, so earlier snapshots keep their view.
 */
export function buildSession(content) {
  let conversation = content.fixed.map((item) => ({ ...item }));
  const requests = [];
  const snapshots = [];
  let current = null;

  content.session.forEach((event, index) => {
    const before = conversation.length;
    let sentCount = 0;

    if (event.stage === "decide" || event.stage === "answer") {
      const items = conversation.slice();
      requests.push(sum(items));
      current = { number: requests.length, items, total: sum(items), sent: true };
      sentCount = items.length;
    }

    if (event.stale) {
      conversation = conversation.map((item) =>
        item.id === event.stale ? { ...item, stale: true } : item
      );
    }
    if (event.item) conversation = [...conversation, { ...event.item }];

    // Before the first send, "the request" is the one being built.
    const shown = current || { number: 1, items: conversation.slice(), total: sum(conversation), sent: false };

    snapshots.push({
      index,
      stage: event.stage,
      explain: event.explain,
      conversation,
      current: shown,
      requests: requests.slice(),
      totalInput: requests.reduce((a, b) => a + b, 0),
      newFrom: before,
      sentCount,
    });
  });

  const allRequests = snapshots[snapshots.length - 1].requests;
  return {
    snapshots,
    maxRequest: Math.max(...allRequests),
    firstRequest: allRequests[0],
    lastRequest: allRequests[allRequests.length - 1],
    totalInput: allRequests.reduce((a, b) => a + b, 0),
    requestCount: allRequests.length,
  };
}

const STAGE_TEXT = {
  ask: "You ask",
  decide: "Model decides",
  run: "Harness runs the tool",
  return: "Result returns",
  answer: "Model answers you",
};

/* Legend -------------------------------------------------------------------------- */

/** Legend for the roles this session actually uses, in request order. */
function renderLegend(list, roles, hasStale) {
  list.replaceChildren();
  for (const role of roles) {
    const li = document.createElement("li");
    li.append(legendSwatch(role), ROLES[role].label);
    list.append(li);
  }
  if (!hasStale) return;
  const li = document.createElement("li");
  const swatch = legendSwatch("result");
  swatch.querySelector("rect").classList.add("is-stale");
  li.append(swatch, "Outdated, still sent");
  list.append(li);
}

/* What the model sees ------------------------------------------------------------------ */

/**
 * List exactly the items in the snapshot's request, so the total always
 * equals the request size the stage shows.
 */
function renderSeen(snap, els) {
  const r = snap.current;
  els.title.textContent = r.sent ? `Request ${r.number}, as the model read it` : "Request 1, as it will be sent";
  els.list.replaceChildren();
  for (const item of r.items) {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.className = "seen-label";
    name.append(legendSwatch(item.role), item.label);
    if (item.stale) {
      const tag = document.createElement("span");
      tag.className = "badge";
      tag.textContent = "outdated";
      name.append(" ", tag);
    }
    const size = document.createElement("span");
    size.className = "mono";
    size.textContent = fmt(item.tokens);
    li.append(name, size);
    els.list.append(li);
  }
  els.total.textContent = fmt(sum(r.items));
  els.conversation.textContent =
    `The conversation now holds ${fmt(sum(snap.conversation))} tokens. ` +
    `Total input sent so far: ${fmt(snap.totalInput)} tokens over ${snap.requests.length} request${snap.requests.length === 1 ? "" : "s"}.`;
}

/* Predict, then reveal ---------------------------------------------------------------- */

function fill(template, session) {
  return template
    .replaceAll("{first_request}", fmt(session.firstRequest))
    .replaceAll("{last_request}", fmt(session.lastRequest))
    .replaceAll("{total_input}", fmt(session.totalInput))
    .replaceAll("{growth}", (session.lastRequest / session.firstRequest).toFixed(1));
}

function initPredict(predict, session) {
  document.getElementById("predict-question").textContent = fill(predict.question, session);
  const choices = document.getElementById("predict-choices");
  const reveal = document.getElementById("predict-reveal");
  choices.replaceChildren();
  predict.choices.forEach((choice) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button";
    button.textContent = choice;
    button.addEventListener("click", () => {
      for (const b of choices.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === button));
      reveal.textContent = `You guessed: ${choice.toLowerCase()}. ${fill(predict.reveal, session)}`;
    });
    choices.append(button);
  });
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("loop");
  if (!content) return;

  const session = buildSession(content);
  document.getElementById("source-note").textContent = content.source_note;
  document.getElementById("scenario-heading").textContent = content.scenario.heading;
  document.getElementById("scenario-text").textContent = content.scenario.text;
  const facts = document.getElementById("scenario-facts");
  content.scenario.facts.forEach((fact) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const value = document.createElement("dd");
    term.textContent = fact.label;
    value.textContent = fact.value;
    row.append(term, value);
    facts.append(row);
  });
  const hasStale = content.session.some((event) => event.stale);
  const used = new Set([...content.fixed, ...content.session.map((e) => e.item).filter(Boolean)].map((i) => i.role));
  const roles = Object.keys(ROLES).filter((role) => used.has(role));
  document.querySelectorAll(".loop-legend").forEach((list) => renderLegend(list, roles, hasStale));

  // Walkthrough: the stage plays by itself when it comes into view.
  const caption = document.getElementById("narrative-caption");
  const status = document.getElementById("narrative-status");
  const play = document.getElementById("narrative-play");
  const prev = document.getElementById("narrative-prev");
  const next = document.getElementById("narrative-next");
  const seek = document.getElementById("narrative-seek");
  const motionNote = document.getElementById("narrative-motion");
  const stageSection = document.querySelector(".stage");
  const seenToggle = document.getElementById("seen-toggle");
  const seenPanel = document.getElementById("seen-panel");
  const seenEls = {
    title: document.getElementById("seen-title"),
    list: document.getElementById("seen-list"),
    total: document.getElementById("seen-total"),
    conversation: document.getElementById("seen-conversation"),
  };

  const allItems = [...content.fixed, ...content.session.map((event) => event.item).filter(Boolean)];
  const events = session.snapshots;
  const lastEvent = events.length - 1;
  // Each tour step rests where its session event has fully happened.
  const anchors = content.steps.map((step) => step.state.session_step + 1);
  const lastStep = anchors.length - 1;
  const PACE = 0.62; // session events per second while playing
  const EPS = 0.001;

  let step = 0;             // tour step whose caption is showing while playing
  let playing = false;
  let userPaused = false;   // the reader took control; do not auto-resume
  let dwell = 0;
  let seeking = false;
  let seenEvent = -1;

  // The event that time t is in, or has just finished.
  const eventAt = (t) => Math.min(lastEvent, Math.max(0, Math.ceil(t - EPS) - 1));

  // The system's reduced-motion setting is honoured unless the reader turns
  // motion on here. The note makes the setting visible.
  let motionOn = false;
  const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches && !motionOn;

  function setCaption(textValue) {
    if (caption.textContent === textValue) return;
    caption.textContent = textValue;
    caption.classList.remove("is-fresh");
    void caption.offsetWidth; // restart the fade for the new text
    caption.classList.add("is-fresh");
  }

  /** Tour caption: one of the six steps, used while the stage plays. */
  function showStep(i) {
    step = i;
    status.textContent = `Step ${i + 1} of ${anchors.length}`;
    setCaption(content.steps[i].text);
  }

  /** Event caption: one of the fourteen events, used when stepping by hand. */
  function showEvent(k) {
    // Count in the same six steps the tour uses, so the label never changes scale.
    const tour = Math.max(0, anchors.findIndex((anchor) => anchor >= k + 1));
    status.textContent = `Step ${tour + 1} of ${anchors.length}: ${STAGE_TEXT[events[k].stage]}`;
    setCaption(events[k].explain);
  }

  const stage = mountLoopStage(document.getElementById("narrative-scene"), session, allItems, {
    worldLabel: content.world_label,
    onFrame: (t) => {
      if (!seeking) seek.value = String(t);
      prev.disabled = t <= 1 + EPS;
      next.disabled = t >= stage.end - EPS;
      const k = eventAt(t);
      if (k !== seenEvent) { seenEvent = k; renderSeen(events[k], seenEls); }
    },
    onArrive: () => {
      if (!playing) return;
      // Hold long enough to read the caption, then move on; loop at the end.
      const words = content.steps[step].text.split(/\s+/).length;
      window.clearTimeout(dwell);
      dwell = window.setTimeout(() => {
        if (!playing) return;
        if (step === lastStep) { stage.snapTo(0); showStep(0); } else showStep(step + 1);
        stage.setTarget(anchors[step], { rate: PACE });
      }, step === lastStep ? 4500 : Math.max(1400, words * 170));
    },
  });
  seek.max = String(stage.end);

  function setPlaying(on) {
    playing = on;
    window.clearTimeout(dwell);
    play.textContent = on ? "Pause" : "Play";
    play.setAttribute("aria-pressed", String(on));
    if (!on) { stage.setTarget(stage.t); return; }
    if (stage.t >= anchors[lastStep] - EPS) stage.snapTo(0);
    // Head for the first tour step that is still ahead.
    const ahead = anchors.findIndex((a) => a > stage.t + EPS);
    showStep(ahead < 0 ? lastStep : ahead);
    stage.setTarget(anchors[step], { rate: PACE });
  }

  /** Stop the tour and rest on event k. */
  function goEvent(k) {
    userPaused = true;
    if (playing) setPlaying(false);
    showEvent(k);
    stage.setTarget(k + 1);
  }

  play.addEventListener("click", () => {
    if (reduced()) { if (!next.disabled) next.click(); return; }
    userPaused = playing;
    setPlaying(!playing);
  });
  // Next finishes the event in progress, or plays the following one.
  next.addEventListener("click", () => goEvent(Math.min(lastEvent, Math.floor(stage.t + EPS))));
  prev.addEventListener("click", () => goEvent(Math.max(0, Math.ceil(stage.t - EPS) - 2)));

  // Arrow keys step while focus is in the stage (the bar handles its own).
  stageSection.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.target === seek) return;
    if (event.key === "ArrowRight" && !next.disabled) { event.preventDefault(); next.click(); }
    if (event.key === "ArrowLeft" && !prev.disabled) { event.preventDefault(); prev.click(); }
  });

  addPresentMode(stageSection, { play, prev, next });

  // The bar scrubs the whole session by hand.
  seek.addEventListener("input", () => {
    seeking = true;
    userPaused = true;
    if (playing) setPlaying(false);
    const t = Number(seek.value);
    stage.snapTo(t);
    showEvent(eventAt(t));
  });
  seek.addEventListener("change", () => { seeking = false; });

  seenToggle.addEventListener("click", () => {
    const open = seenToggle.getAttribute("aria-expanded") !== "true";
    seenToggle.setAttribute("aria-expanded", String(open));
    seenPanel.hidden = !open;
    // Reading the list needs the stage to hold still.
    if (open && playing) { userPaused = true; setPlaying(false); showEvent(eventAt(stage.t)); }
  });
  document.getElementById("seen-close").addEventListener("click", () => seenToggle.click());

  const syncMotion = () => {
    motionNote.hidden = !reduced();
    stage.allowMotion(!reduced());
  };
  motionNote.querySelector("button").addEventListener("click", () => {
    motionOn = true;
    syncMotion();
    userPaused = false;
    setPlaying(true);
  });

  stage.snapTo(reduced() ? anchors[0] : 0);
  showStep(0);
  syncMotion();

  // Start when most of the stage is on screen; stop when it leaves.
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      const inView = entry.intersectionRatio >= 0.55;
      if (inView && !playing && !userPaused && !reduced() && !isPresenting(stageSection)) setPlaying(true);
      if (!inView && playing) setPlaying(false);
    }, { threshold: [0, 0.55, 1] }).observe(stageSection);
  }

  // The stage pins just under the site header, whatever height that wraps to.
  const header = document.querySelector(".site-header");
  const setHeader = () => document.documentElement.style.setProperty("--header-h", `${header.offsetHeight}px`);
  setHeader();
  if ("ResizeObserver" in window) new ResizeObserver(setHeader).observe(header);

  // Predict --------------------------------------------------------------
  initPredict(content.predict, session);
}

main();
