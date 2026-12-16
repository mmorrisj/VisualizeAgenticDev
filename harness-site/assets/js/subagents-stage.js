/*
  subagents-stage.js: the walkthrough at the top of the subagents page.

  One persistent SVG with three context windows drawn to the same scale: the
  main conversation in the middle and one subagent on each side. The idea
  made literal: a brief travels out, the subagent's window fills with what
  it reads, a summary travels back, and the subagent's window is thrown
  away. A counter adds up every token sent to the model on the way.

  Time is in event units: t = k + p means event k is p of the way through.
  The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

export const fmt = (n) => Math.round(n).toLocaleString("en-US");
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? ""));

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;
const sum = (list) => list.reduce((a, b) => a + b, 0);

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    top: 172, height_: 372, w: 290, pad: 12,
    x: { left: 70, main: 455, right: 840 },
    total: { x: 600, kicker: 34, number: 86, size: 54 },
    title: 15, label: 12.5, foot: 13, dot: 7,
  },
  tall: {
    width: 400, height: 560,
    top: 150, height_: 340, w: 112, pad: 6,
    x: { left: 12, main: 144, right: 276 },
    total: { x: 200, kicker: 22, number: 62, size: 36 },
    title: 10.5, label: 9.5, foot: 10, dot: 5,
  },
};

/** Input processed by a loop that receives `results` equal slices of `tokens` on top of `base`. */
function readingCost(base, tokens, results) {
  let cost = 0;
  for (let i = 0; i <= results; i += 1) cost += base + (tokens * i) / results;
  return cost;
}

/**
 * The same work counted two ways. Delegated: each job runs in its own window
 * and the main conversation makes two requests. Kept: every result lands in
 * the one conversation and is sent again with each later request.
 */
export function costs(stage) {
  const mainBase = sum(stage.main.fixed.map((b) => b.tokens)) + stage.main.request.tokens;
  const count = (jobs) => {
    const briefs = sum(jobs.map((j) => j.brief));
    const summaries = sum(jobs.map((j) => j.summary));
    const peakWith = mainBase + briefs + summaries;
    const totalWith = mainBase + peakWith
      + sum(jobs.map((j) => readingCost(j.fixedTokens + j.brief, j.reads.tokens, j.reads.results)));
    let held = mainBase;
    let totalWithout = 0;
    jobs.forEach((j, n) => {
      // The request that opens the session is counted once, with the first job.
      totalWithout += readingCost(held, j.reads.tokens, j.reads.results) - (n ? held : 0);
      held += j.reads.tokens;
    });
    return { peakWith, totalWith, peakWithout: held, totalWithout };
  };
  const jobs = stage.jobs.map((j) => ({ ...j, fixedTokens: sum(j.fixed.map((b) => b.tokens)) }));
  const s = stage.small_job;
  const small = count([{ brief: s.brief, summary: s.summary, fixedTokens: s.fixed, reads: { tokens: s.tokens, results: s.results } }]);
  return { mainBase, session: count(jobs), small, jobs };
}

/**
 * Every window as a fixed list of blocks, with each block's size after each
 * event; plus the total input processed after each event.
 */
export function buildPlan(stage, events) {
  const cost = costs(stage);
  const jobs = cost.jobs;
  const L = stage.labels;
  const mainBlocks = [
    ...stage.main.fixed.map((b) => ({ ...b, on: "ask", size: b.tokens })),
    { role: "model", label: stage.main.request.label, on: "ask", size: stage.main.request.tokens },
    ...jobs.map((j) => ({ role: "model", label: L.brief, on: "brief", size: j.brief })),
    ...jobs.map((j) => ({ role: "report", label: L.summary, on: "return", size: j.summary })),
    { role: "model", label: stage.main.followup.label, on: "followup", size: stage.main.followup.tokens },
  ];
  const subBlocks = (j) => [
    ...j.fixed.map((b) => ({ ...b, on: "start", size: b.tokens })),
    { role: "model", label: L.brief, on: "start", size: j.brief },
    { role: "result", label: j.reads.label, on: `read:${j.id}`, size: j.reads.tokens },
  ];
  const windows = [
    { id: "main", label: stage.main.label, slot: "main", blocks: mainBlocks },
    ...jobs.map((j, i) => ({ id: j.id, label: j.label, slot: i === 0 ? "left" : "right", blocks: subBlocks(j) })),
  ];

  const seen = new Set();
  let total = 0;
  const steps = events.map((event) => {
    const key = event.kind === "read" ? `read:${event.job}` : event.kind;
    seen.add(key);
    if (event.kind === "ask") total += cost.mainBase;
    if (event.kind === "read") {
      const j = jobs.find((job) => job.id === event.job);
      total += readingCost(j.fixedTokens + j.brief, j.reads.tokens, j.reads.results);
    }
    if (event.kind === "answer") total += cost.session.peakWith;
    return {
      kind: event.kind, job: event.job || null, total,
      sizes: windows.map((w) => w.blocks.map((b) => (seen.has(b.on) ? b.size : 0))),
      // 0 not there yet, 1 waiting for its brief, 2 working, 3 discarded
      state: windows.map((w) => (w.id === "main" ? 2
        : seen.has("return") ? 3 : seen.has("start") ? 2 : seen.has("brief") ? 1 : 0)),
      ghost: seen.has("answer"),
    };
  });
  const values = {
    peak_with: fmt(cost.session.peakWith), peak_without: fmt(cost.session.peakWithout),
    total_with: fmt(cost.session.totalWith), total_without: fmt(cost.session.totalWithout),
    small_with: fmt(cost.small.totalWith), small_without: fmt(cost.small.totalWithout),
  };
  return { windows, steps, cost, values, end: steps.length, caption: (k) => fill(events[k].caption, values) };
}

/**
 * @param {HTMLElement} container
 * @param {object} content  content/subagents.json
 */
export function mountSubagentsStage(container, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const stage = content.stage;
  const labels = stage.labels;
  const plan = buildPlan(stage, content.events);
  const END = plan.end;
  let layoutName = null;
  let parts = null;
  let lastLabel = "";

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const tall = layoutName === "tall";
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg", "sa-svg");
    const bottom = L.top + L.height_;
    const scale = L.height_ / stage.limit;

    // The running total, top centre.
    text(svg, L.total.x, L.total.kicker, labels.total.toUpperCase(), { class: "stage-kicker", "text-anchor": "middle" });
    const totalNumber = text(svg, L.total.x, L.total.number, "0", { class: "stage-number", "text-anchor": "middle", style: `font-size:${L.total.size}px` });

    // Wires between the main window and each subagent, drawn under the windows.
    const wires = el("g", { "aria-hidden": "true" }, svg);
    const mainX = L.x.main;
    const wireFor = (slot) => {
      const out = slot === "left";
      const x1 = out ? mainX - L.pad : mainX + L.w + L.pad;
      const x2 = out ? L.x.left + L.w + L.pad : L.x.right - L.pad;
      const y = L.top + L.height_ * (tall ? 0.5 : 0.42);
      const lift = tall ? 26 : 46;
      const path = el("path", { d: `M ${x1} ${y} C ${lerp(x1, x2, 0.35)} ${y - lift}, ${lerp(x1, x2, 0.65)} ${y - lift}, ${x2} ${y}`, class: "sa-wire" }, wires);
      return { path, length: path.getTotalLength() };
    };

    const windows = plan.windows.map((w) => {
      const x = L.x[w.slot];
      const g = el("g", { class: `sa-window${w.id === "main" ? " is-main" : ""}` }, svg);
      el("rect", { x: x - L.pad, y: L.top - L.pad, width: L.w + L.pad * 2, height: L.height_ + L.pad * 2, rx: tall ? 10 : 16, class: "sa-frame" }, g);
      const words = w.label.split(": ");
      const titleLines = tall && words.length > 1 ? [`${words[0]}:`, words[1]] : [w.label];
      titleLines.forEach((line, n) => text(g, x + L.w / 2, L.top - L.pad - 10 - (titleLines.length - 1 - n) * (L.title + 3), line,
        { class: "sa-title", "text-anchor": "middle", style: `font-size:${L.title}px` }));
      const blocks = w.blocks.map((b) => {
        const bg = el("g", {}, g);
        const rect = el("rect", { x, width: L.w, y: bottom, height: 0, class: `sa-block ${b.role === "report" ? "sa-report" : `role-${b.role}`}` }, bg);
        const name = text(bg, x + (tall ? 5 : 10), 0, b.label, { class: "stage-item-label", style: `font-size:${L.label}px` });
        return { rect, name, fits: name.getComputedTextLength() < L.w - (tall ? 10 : 20) };
      });
      const foot = text(g, x + L.w / 2, bottom + L.pad + L.foot + 6, "", { class: "sa-foot", "text-anchor": "middle", style: `font-size:${L.foot}px` });
      const note = text(g, x + L.w / 2, L.top + L.height_ / 2, "", { class: "sa-note", "text-anchor": "middle", style: `font-size:${L.title}px` });
      const wire = w.id === "main" ? null : wireFor(w.slot);
      const dot = w.id === "main" ? null : el("rect", { width: L.dot * 2, height: L.dot * 2, rx: 2, class: "sa-dot" }, svg);
      return { ...w, x, g, blocks, foot, note, wire, dot };
    });

    // Where the main window would have reached with no subagents.
    const main = windows[0];
    const ghostY = bottom - plan.cost.session.peakWithout * scale;
    const ghost = el("g", { class: "sa-ghost" }, svg);
    el("rect", { x: main.x, y: ghostY, width: L.w, height: bottom - ghostY, class: "sa-ghost-fill" }, ghost);
    el("line", { x1: main.x - L.pad, y1: ghostY, x2: main.x + L.w + L.pad, y2: ghostY, class: "sa-ghost-line" }, ghost);
    const ghostLabel = fill(labels.without, { tokens: fmt(plan.cost.session.peakWithout) });
    const ghostWords = ghostLabel.split(" ");
    const half = Math.ceil(ghostWords.length / 2);
    const ghostLines = tall ? [ghostWords.slice(0, half).join(" "), ghostWords.slice(half).join(" ")] : [ghostLabel];
    ghostLines.forEach((line, n) => text(ghost, main.x + L.w / 2, ghostY + 22 + n * (L.label + 4), line,
      { class: "sa-ghost-label", "text-anchor": "middle", style: `font-size:${tall ? L.label : 13}px` }));

    parts = { svg, L, bottom, scale, totalNumber, windows, ghost };
  }

  function render(t) {
    const { svg, L, bottom, scale, totalNumber, windows, ghost } = parts;
    let k = Math.min(END - 1, Math.floor(t));
    let p = t - k;
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const step = plan.steps[k];
    const before = k > 0 ? plan.steps[k - 1] : null;

    const travel = step.kind === "brief" || step.kind === "return";
    const fly = ease(span(p, 0.1, 0.55));
    const grow = ease(travel ? span(p, 0.5, 0.9) : span(p, 0.12, 0.88));
    // The brief leaves the main window as it is written; a summary lands after its flight.
    const mainGrow = step.kind === "brief" ? ease(span(p, 0.02, 0.3)) : grow;

    windows.forEach((w, wi) => {
      const from = before ? before.sizes[wi] : step.sizes[wi].map(() => 0);
      const to = step.sizes[wi];
      const u = wi === 0 ? mainGrow : grow;
      let y = bottom;
      let held = 0;
      w.blocks.forEach((b, bi) => {
        const size = lerp(from[bi], to[bi], k === 0 ? 1 : u);
        held += size;
        const h = size > 0 ? Math.max(3, size * scale) : 0;
        y -= h;
        b.rect.setAttribute("y", y);
        b.rect.setAttribute("height", h);
        const show = b.fits && h >= L.label + 5;
        b.name.setAttribute("y", y + h / 2 + L.label * 0.36);
        b.name.style.opacity = show ? "1" : "0";
      });

      const was = before ? before.state[wi] : (wi === 0 ? 2 : 0);
      const now = step.state[wi];
      const fade = now === was ? 1 : ease(span(p, now === 3 ? 0.6 : 0.05, now === 3 ? 0.95 : 0.4));
      const level = (s) => (s === 0 ? 0 : s === 1 ? 0.55 : s === 3 ? 0.28 : 1);
      w.g.style.opacity = String(k === 0 && wi > 0 ? 0 : lerp(level(was), level(now), fade));
      w.g.classList.toggle("is-waiting", now === 1);
      w.g.classList.toggle("is-discarded", now === 3 && fade > 0.5);
      w.foot.textContent = now === 3 && fade > 0.5 ? "" : fill(labels.window, { tokens: fmt(held) });
      w.note.textContent = now === 1 ? labels.waiting : now === 3 && fade > 0.5 ? labels.discarded : "";

      if (w.dot) {
        const moving = travel && fly > 0 && fly < 1;
        w.dot.style.opacity = moving ? "1" : "0";
        w.wire.path.classList.toggle("is-live", travel && fly > 0);
        if (moving) {
          const at = w.wire.path.getPointAtLength(w.wire.length * (step.kind === "brief" ? fly : 1 - fly));
          w.dot.setAttribute("x", at.x - L.dot);
          w.dot.setAttribute("y", at.y - L.dot);
          w.dot.setAttribute("class", `sa-dot ${step.kind === "brief" ? "is-brief" : "is-report"}`);
        }
      }
    });

    const totalNow = lerp(before ? before.total : 0, step.total, k === 0 ? ease(span(p, 0.1, 0.7)) : ease(span(p, 0.12, 0.9)));
    totalNumber.textContent = fmt(totalNow);

    const ghostOn = step.ghost ? (before && before.ghost ? 1 : ease(span(p, 0.35, 0.8))) : 0;
    ghost.style.opacity = String(ghostOn);
    svg.classList.toggle("is-followup", step.kind === "followup" && p > 0.3);

    const held = step.sizes.map((sizes) => fmt(sum(sizes)));
    const label = `${plan.caption(k)} ${labels.total}: ${fmt(step.total)} ${labels.tokens}. `
      + plan.windows.map((w, wi) => `${w.label}: ${step.state[wi] === 3 ? labels.discarded : step.state[wi] < 2 ? labels.waiting : `${held[wi]} ${labels.tokens}`}`).join(". ");
    if (p >= 0.9 && label !== lastLabel) { lastLabel = label; svg.setAttribute("aria-label", label); }
    if (!lastLabel) { lastLabel = label; svg.setAttribute("aria-label", label); }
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
