/*
  prompt-lab-stage.js: the walkthrough at the top of "Prompts across models".

  One persistent SVG. A prompt card on the left names the prompt being sent
  and ticks what it contains. Each step sends that prompt to an older and a
  newer model; a bar per model rises to the score the lab's checks gave it,
  and stays, so by the last step the bars can be compared across prompts.
  The first group of steps pastes everything into one message; the second
  runs the model in a harness.

  Every number comes from prompt-lab-results.json, averaged over all tasks.

  Time is in step units: t = k + p means step k + 1 is p of the way through.
  The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const LAYOUTS = {
  wide: {
    width: 1200, height: 520,
    card: { x: 40, y: 50, w: 330, h: 400, kicker: 36, title: 80, titleSize: 27, titleChars: 21, mode: 106, modeSize: 14,
      marks: [200, 290], box: 20, label: 14.5, chars: 30, status: 13 },
    rows: { x: 450, w: 710, top: 60, bottom: 468, name: 18, value: 13, bar: 46, groupGap: 34, foot: 500 },
  },
  tall: {
    width: 400, height: 600,
    card: { x: 12, y: 6, w: 376, h: 178, kicker: 22, title: 50, titleSize: 21, titleChars: 40, mode: 69, modeSize: 11.5,
      marks: [102, 142], box: 15, label: 12, chars: 50, status: 10.5 },
    rows: { x: 16, w: 368, top: 200, bottom: 566, name: 13, value: 10, bar: 26, groupGap: 14, foot: 592 },
  },
};

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const span = (p, a, b) => clamp01((p - a) / (b - a));
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const mean = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);
const f2 = (n) => (n === null ? "-" : n.toFixed(2));
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? ""));

function wrap(words, chars) {
  const lines = [""];
  for (const word of words.split(" ")) {
    const last = lines[lines.length - 1];
    if (last && (last + " " + word).length > chars) lines.push(word);
    else lines[lines.length - 1] = last ? `${last} ${word}` : word;
  }
  return lines;
}

/** The oldest and newest model of the family with the most generations. */
export function pickModels(results) {
  const families = new Map();
  for (const model of [...results.models].sort((a, b) => a.generation - b.generation)) {
    if (!families.has(model.family)) families.set(model.family, []);
    families.get(model.family).push(model);
  }
  let ladder = [...families.values()].sort((a, b) => b.length - a.length)[0] || [];
  if (ladder.length < 2) ladder = [...results.models].sort((a, b) => a.generation - b.generation);
  return [...new Set([ladder[0], ladder[ladder.length - 1]])].filter(Boolean);
}

/**
 * The steps the results can back, with each shown model's mean score.
 * A step whose prompt the results file does not contain is left out.
 */
export function buildPlan(results, content) {
  const models = pickModels(results);
  const labels = content.stage;
  const cellsFor = (mode, variant, model) => results[mode].cells.filter((c) => c.variant === variant && c.model === model.id);
  const tokens = (cells) => {
    const runs = cells.reduce((a, c) => a + (c.runs || 0), 0);
    return runs ? cells.reduce((a, c) => a + (c.tokens || 0) * c.runs, 0) / runs : null;
  };
  const steps = labels.steps
    .filter((step) => results[step.mode]?.variants.includes(step.variant))
    .map((step) => {
      const scores = models.map((model) => mean(cellsFor(step.mode, step.variant, model).flatMap((c) => c.scores)));
      // What the session cost against the full harness prompt, on the newest model.
      let cost = null;
      if (step.mode === "harness" && step.baseline) {
        const newest = models[models.length - 1];
        const mine = tokens(cellsFor("harness", step.variant, newest));
        const base = tokens(cellsFor("harness", step.baseline, newest));
        if (mine && base) cost = mine / base;
      }
      const said = models.map((model, i) => (scores[i] === null
        ? `${model.display}: ${labels.no_score}`
        : fill(labels.score, { model: model.display, score: f2(scores[i]) }))).join("; ");
      return {
        ...step, scores, cost,
        label: content.variants[step.variant] || step.variant,
        caption: fill(step.text, {
          scores: `${said}.`,
          cost: cost === null ? "-" : cost.toFixed(1),
          newest: models[models.length - 1]?.display ?? "",
        }),
      };
    });
  return { models, steps, end: steps.length };
}

/**
 * @param {HTMLElement} container
 * @param {object} results  content/prompt-lab-results.json
 * @param {object} content  content/prompt-lab.json
 */
export function mountPromptLabStage(container, results, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(results, content);
  const labels = content.stage;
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
    svg.classList.add("stage-svg", "pl-svg");
    const C = L.card;
    const R = L.rows;

    // The prompt card: one group per step, cross-faded.
    el("rect", { x: C.x, y: C.y, width: C.w, height: C.h, rx: 14, class: "pl-card" }, svg);
    text(svg, C.x + 22, C.y + C.kicker, labels.kicker.toUpperCase(), { class: "stage-kicker" });
    const cards = plan.steps.map((step) => {
      const g = el("g", {}, svg);
      const title = wrap(step.label, C.titleChars);
      const drop = (title.length - 1) * (C.titleSize + 3);
      title.forEach((line, n) => text(g, C.x + 22, C.y + C.title + n * (C.titleSize + 3), line,
        { class: "pl-title", style: `font-size:${C.titleSize}px` }));
      text(g, C.x + 22, C.y + C.mode + drop, labels.modes[step.mode], { class: "pl-mode", style: `font-size:${C.modeSize}px` });
      labels.marks[step.mode].forEach((mark, i) => {
        const on = step.marks[i];
        const y = C.y + C.marks[i];
        const box = el("g", { class: `pl-mark${on ? " is-on" : ""}` }, g);
        el("rect", { x: C.x + 22, y: y - C.box + 4, width: C.box, height: C.box, rx: 4 }, box);
        if (on) {
          const bx = C.x + 22, by = y - C.box + 4, s = C.box;
          el("path", { d: `M ${bx + s * 0.22} ${by + s * 0.52} L ${bx + s * 0.43} ${by + s * 0.72} L ${bx + s * 0.78} ${by + s * 0.28}`, class: "pl-tick" }, box);
        }
        const lines = wrap(mark, C.chars);
        lines.forEach((line, n) => text(g, C.x + 22 + C.box + 10, y + n * (C.label + 4), line,
          { class: "pl-mark-label", style: `font-size:${C.label}px` }));
        text(g, C.x + 22 + C.box + 10, y + lines.length * (C.label + 4) + 1, on ? labels.included : labels.left_out,
          { class: `pl-mark-status${on ? "" : " is-off"}`, style: `font-size:${C.status}px` });
      });
      return g;
    });

    // One row of bars per model; a wider gap where the mode changes.
    const groupBreaks = plan.steps.map((step, i) => (i > 0 && step.mode !== plan.steps[i - 1].mode ? 1 : 0));
    const breaks = groupBreaks.reduce((a, b) => a + b, 0);
    const slot = (R.w - breaks * R.groupGap) / Math.max(1, plan.steps.length);
    let offset = 0;
    const slotX = plan.steps.map((_, i) => { offset += groupBreaks[i] * R.groupGap; return R.x + offset + slot * (i + 0.5); });
    const rowH = (R.bottom - R.top) / Math.max(1, plan.models.length);
    const barMax = rowH - R.name - R.value - (tall ? 42 : 54);
    const start = { x: tall ? C.x + C.w / 2 : C.x + C.w, y: tall ? C.y + C.h : C.y + C.h / 2 };

    const trails = el("g", { "aria-hidden": "true" }, svg);
    const rows = plan.models.map((model, r) => {
      const top = R.top + r * rowH;
      const base = top + rowH - (tall ? 22 : 26);
      text(svg, R.x, top + R.name + 2, model.display, { class: "pl-model", style: `font-size:${R.name}px` });
      el("line", { x1: R.x, y1: base, x2: R.x + R.w, y2: base, class: "pl-base" }, svg);
      const bars = plan.steps.map((step, i) => {
        const x = slotX[i];
        const score = step.scores[r];
        const h = Math.max(2, (score ?? 0) * barMax);
        const rect = el("rect", { x: x - R.bar / 2, y: base - h, width: R.bar, height: h, rx: 3, class: `pl-bar is-${step.mode}` }, svg);
        const value = text(svg, x, base - h - 6, score === null ? "-" : f2(score), { "text-anchor": "middle", class: "pl-value", style: `font-size:${R.value}px` });
        text(svg, x, base + (tall ? 13 : 16), String(i + 1), { "text-anchor": "middle", class: "pl-step", style: `font-size:${tall ? 10 : 12}px` });
        // The prompt travels from the card to this bar's foot.
        const d = tall
          ? `M ${start.x} ${start.y} C ${start.x} ${(start.y + base) / 2}, ${x} ${(start.y + base) / 2}, ${x} ${base}`
          : `M ${start.x} ${start.y} C ${(start.x + x) / 2} ${start.y}, ${(start.x + x) / 2} ${base}, ${x} ${base}`;
        const trail = el("path", { d, class: "pl-trail", pathLength: 1 }, trails);
        trail.style.strokeDasharray = "1";
        const dot = el("circle", { r: tall ? 4 : 5.5, class: "pl-dot" }, svg);
        return { rect, value, trail, dot, length: trail.getTotalLength() };
      });
      return { bars };
    });

    // Name each group of steps under the last row.
    const groups = [];
    plan.steps.forEach((step, i) => {
      const last = groups[groups.length - 1];
      if (last && last.mode === step.mode) last.to = i;
      else groups.push({ mode: step.mode, from: i, to: i });
    });
    for (const group of groups) {
      const x1 = slotX[group.from] - slot / 2 + 6;
      const x2 = slotX[group.to] + slot / 2 - 6;
      el("line", { x1, y1: R.foot - (tall ? 12 : 14), x2, y2: R.foot - (tall ? 12 : 14), class: `pl-group is-${group.mode}` }, svg);
      text(svg, (x1 + x2) / 2, R.foot + (tall ? 2 : 4), labels.groups[group.mode], { "text-anchor": "middle", class: "pl-group-label", style: `font-size:${tall ? 10.5 : 12.5}px` });
    }

    parts = { svg, cards, rows };
  }

  function render(t) {
    const { svg, cards, rows } = parts;
    let k = Math.min(END - 1, Math.floor(t));
    let p = t - k;
    if (p === 0 && k > 0) { k -= 1; p = 1; }

    cards.forEach((g, i) => {
      const o = i === k ? (k === 0 ? 1 : span(p, 0.06, 0.2)) : i === k - 1 ? 1 - span(p, 0, 0.12) : 0;
      g.style.opacity = String(o);
    });

    const fly = ease(span(p, 0.24, 0.56));
    const grow = ease(span(p, 0.56, 0.86));
    rows.forEach((row) => {
      row.bars.forEach((bar, i) => {
        const g = i < k ? 1 : i === k ? grow : 0;
        bar.rect.style.transform = `scaleY(${Math.max(0.001, g)})`;
        bar.rect.style.opacity = String(i === k ? 1 : i < k ? 0.55 : 0);
        bar.value.style.opacity = String(i < k ? 0.75 : i === k ? span(p, 0.8, 0.94) : 0);
        const moving = i === k && fly > 0 && fly < 1;
        bar.trail.style.opacity = "0";
        bar.trail.style.strokeDashoffset = String(1 - fly);
        bar.dot.style.opacity = moving ? "1" : "0";
        if (moving) {
          const point = bar.trail.getPointAtLength(bar.length * fly);
          bar.dot.setAttribute("cx", point.x);
          bar.dot.setAttribute("cy", point.y);
        }
      });
    });

    const step = plan.steps[k];
    const label = `${step.label}. ${labels.modes[step.mode]}. ${p >= 0.86 ? step.caption : ""}`;
    if (label !== lastLabel) { lastLabel = label; svg.setAttribute("aria-label", label); }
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
