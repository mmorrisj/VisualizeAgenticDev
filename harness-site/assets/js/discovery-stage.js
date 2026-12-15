/*
  discovery-stage.js: the walkthrough at the top of "Finding the right data".

  One persistent SVG. Three tool designs answer the same question, each in
  its own budget: a vessel as tall as the session's input limit.
  - every request drops its whole input onto that design's pile;
  - the pile is coloured by what the input was: fixed overhead,
    conversation, tool results;
  - a session ends with an answer, or when its pile reaches the limit.

  Time is in step units: t = k + p means narrative step k + 1 is p of the
  way through. A step moves one design from one request count to another.
  The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";
import { PARTS, PART_ROLE, fill, sessionById } from "./discovery-model.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

const LAYOUTS = {
  wide: {
    width: 1200, height: 600, cx: [220, 600, 980], w: 170, top: 132, base: 470,
    label: 44, sub: 70, limitLabel: 110, count: 498, outcome: 550, outcomeSize: 22, long: true,
  },
  tall: {
    width: 400, height: 580, cx: [72, 200, 328], w: 84, top: 96, base: 420,
    label: 24, sub: 0, limitLabel: 78, count: 442, outcome: 492, outcomeSize: 14, long: false,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/* Within a step the requests are sent between these two points. */
const SEND = [0.08, 0.92];
/* Within one request: its input drops onto the pile, then becomes part of it. */
const DROP = 0.55;

/** Each design's session, with running totals per part after every request. */
export function buildPlan(results, content) {
  const narrative = content.narrative;
  const designs = narrative.designs.map((design) => {
    const session = sessionById(results, design.id, narrative.question);
    const running = { fixed: 0, conversation: 0, tool_results: 0 };
    const cumulative = [{ ...running, total: 0 }];
    for (const request of session.per_request) {
      for (const part of PARTS) running[part] += request[part];
      cumulative.push({ ...running, total: PARTS.reduce((n, part) => n + running[part], 0) });
    }
    return { ...design, session, cumulative };
  });
  const counts = content.steps.map((step) => Object.fromEntries(designs.map((d) => {
    const shown = step.state.shown[d.key];
    return [d.key, shown === "all" ? d.session.requests : shown];
  })));
  return { designs, counts, end: content.steps.length, limit: results.limits.max_input_tokens };
}

/**
 * @param {HTMLElement} container
 * @param {object} results  content/discovery-results.json
 * @param {object} content  content/discovery.json
 */
export function mountDiscoveryStage(container, results, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(results, content);
  const END = plan.end;
  const scene = content.scene;
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const H = L.base - L.top;

    const columns = plan.designs.map((design, j) => {
      const cx = L.cx[j];
      const x = cx - L.w / 2;
      const g = el("g", { class: "dv-column" }, svg);
      text(g, cx, L.label, design.label.toUpperCase(), { class: "stage-kicker", "text-anchor": "middle" });
      if (L.sub) text(g, cx, L.sub, design.sub, { class: "dv-sub", "text-anchor": "middle" });
      el("rect", { class: "dv-vessel", x, y: L.top, width: L.w, height: H }, g);
      const rects = Object.fromEntries(PARTS.map((part) => [part,
        el("rect", { class: `dv-part role-${PART_ROLE[part]}`, x, width: L.w, y: L.base, height: 0 }, g)]));
      const limit = el("line", { class: "dv-limit", x1: x - 10, y1: L.top, x2: x + L.w + 10, y2: L.top }, g);
      el("line", { class: "stage-baseline", x1: x - 10, y1: L.base, x2: x + L.w + 10, y2: L.base }, g);
      const ghost = el("rect", { class: "dv-ghost", x: x + 6, width: L.w - 12, rx: 2 }, g);
      const count = text(g, cx, L.count, "", { class: "dv-count", "text-anchor": "middle" });
      const tokens = text(g, cx, L.count + 16, "", { class: "dv-count", "text-anchor": "middle" });
      const short = fill(content.outcome_short[design.session.outcome], { answer: design.session.answer ?? "" });
      const outcome = text(g, cx, L.outcome, short,
        { class: `dv-outcome is-${design.session.outcome}`, "text-anchor": "middle", style: `font-size:${L.outcomeSize}px` });
      return { g, rects, limit, ghost, count, tokens, outcome, x };
    });

    const last = L.cx[L.cx.length - 1] + L.w / 2 + 10;
    text(svg, last, L.limitLabel, fill(L.long ? scene.limit : scene.limit_short, { limit: fmt(plan.limit) }),
      { class: "dv-limit-label", "text-anchor": "end" });

    parts = { svg, L, H, columns };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the step before it as finished.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const { L, H, columns } = parts;
    const send = span(p, ...SEND);
    const summary = [];

    plan.designs.forEach((design, j) => {
      const column = columns[j];
      const session = design.session;
      const from = k ? plan.counts[k - 1][design.key] : 0;
      const to = plan.counts[k][design.key];
      const u = lerp(from, to, send);
      const whole = Math.min(session.requests, Math.floor(u + 1e-9));
      const f = whole >= to ? 0 : u - whole;           // how far through the request in flight
      const flying = f > 0 && f < DROP;
      const landed = span(f, DROP, 1);
      const before = design.cumulative[whole];
      const request = session.per_request[whole];

      // The pile, one band per part of the input.
      let below = 0;
      let total = 0;
      for (const part of PARTS) {
        const tokens = before[part] + (request ? request[part] * landed : 0);
        const h = (tokens / plan.limit) * H;
        column.rects[part].setAttribute("y", L.base - below - h);
        column.rects[part].setAttribute("height", Math.max(0, h));
        below += h;
        total += tokens;
      }

      // The request in flight drops from above the vessel onto the pile.
      column.ghost.style.opacity = flying ? "1" : "0";
      if (flying) {
        const gh = Math.max(3, (request.total / plan.limit) * H);
        const d = ease(f / DROP);
        column.ghost.setAttribute("height", gh);
        column.ghost.setAttribute("y", lerp(L.top - 34 - gh, L.base - below - gh, d));
      }

      const sent = whole + (f > 0 ? 1 : 0);
      const finished = whole >= session.requests;
      column.count.textContent = sent === 0 ? scene.no_requests
        : sent === 1 ? scene.one_request : fill(scene.requests, { requests: sent });
      column.tokens.textContent = sent === 0 ? "" : fill(L.long ? scene.input : scene.input_short, { input: fmt(total) });
      column.outcome.style.opacity = finished ? "1" : "0";
      column.limit.classList.toggle("is-hit", finished && session.outcome === "limit");
      column.g.classList.toggle("is-waiting", to === 0);
      column.g.classList.toggle("is-active", to !== from);

      const settled = p >= 1 ? to : from;
      summary.push(`${design.label}, ${design.sub}: ${settled === 0 ? scene.no_requests
        : `${settled} of ${session.requests} requests, ${fmt(design.cumulative[settled].total)} tokens sent`}`
        + `${settled >= session.requests ? `. ${column.outcome.textContent}` : ""}.`);
    });

    const label = `${scene.label} ${summary.join(" ")}`;
    if (label !== lastLabel) { lastLabel = label; parts.svg.setAttribute("aria-label", label); }
  }

  const clock = createClock(container, { end: END, render, onFrame, onArrive });

  function redraw() {
    draw();
    lastLabel = "";
    clock.refresh();
  }

  redraw();
  if ("ResizeObserver" in window) {
    new ResizeObserver(() => { if (pick() !== layoutName) redraw(); }).observe(container);
  }
  return Object.assign(clock, { plan });
}
