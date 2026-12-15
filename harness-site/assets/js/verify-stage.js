/*
  verify-stage.js: the walkthrough at the top of "Checking the answer".

  One persistent SVG. A report sits on the left: a question and one number.
  Verifiers arrive one at a time on the right.
  - a verifier that only reads sends its probe to the report and back;
  - a verifier that queries sends its probe to the data and comes back
    with a number;
  - each ends with a verdict: passed or flagged.
  A second report shows a blunt check raising a false alarm, and the last
  step scores three verifiers across every practice report.

  Time is in step units: t = k + p means narrative step k + 1 is p of the
  way through. The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";
import { fill, fmt, outcome } from "./verify-model.js";

const LAYOUTS = {
  wide: {
    width: 1200, height: 560,
    card: { x: 50, y: 40, w: 410, h: 470 },
    question: { y: 104, size: 16, chars: 44, lh: 22 },
    number: { kicker: 216, y: 274, size: 50 },
    bars: { y: 306, label: 118, w: 170, h: 22, gap: 12, size: 13 },
    truth: { y: 420, size: 15, chars: 46, lh: 21 },
    lanes: { x: 520, w: 400, h: 84, y: 96, gap: 26, title: 34, sub: 58, titleSize: 18 },
    data: { x: 1010, y: 180, w: 150, h: 150 },
    summary: { x: 300, y: 170, gap: 86, squares: 650, size: 30, labelSize: 19, stacked: false },
  },
  tall: {
    width: 400, height: 600,
    card: { x: 12, y: 8, w: 376, h: 236 },
    question: { y: 50, size: 12, chars: 56, lh: 16 },
    number: { kicker: 108, y: 142, size: 30 },
    bars: { y: 156, label: 96, w: 180, h: 12, gap: 6, size: 10 },
    truth: { y: 214, size: 11, chars: 62, lh: 14 },
    lanes: { x: 12, w: 376, h: 56, y: 276, gap: 12, title: 24, sub: 43, titleSize: 14 },
    data: { x: 130, y: 524, w: 140, h: 58 },
    summary: { x: 30, y: 130, gap: 120, squares: 30, size: 30, labelSize: 15, stacked: true },
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/** Break a sentence into lines of at most `chars` characters, at spaces. */
function wrap(sentence, chars) {
  const lines = [];
  let line = "";
  for (const word of sentence.split(" ")) {
    if (line && (line + " " + word).length > chars) { lines.push(line); line = word; } else line = line ? `${line} ${word}` : word;
  }
  if (line) lines.push(line);
  return lines;
}

/** Checks that run the report's query and come back with a number worth showing. */
const RETURNS_NUMBER = new Set(["check_number_matches", "check_join_fan_out"]);

/**
 * The steps as views. A view is one report with every verifier the
 * narrative puts on it, in order of first appearance; the summary is a
 * view of its own.
 */
export function buildPlan(results, content) {
  const reports = Object.fromEntries(results.reports.map((r) => [r.id, r]));
  const views = [];
  const steps = content.steps.map((step) => {
    const state = step.state;
    if (state.summary) return { view: "summary", rows: [], truth: false, bars: false };
    let view = views.find((v) => v.report.id === state.report);
    if (!view) { view = { report: reports[state.report], lanes: [] }; views.push(view); }
    for (const id of state.rows) {
      if (view.lanes.some((lane) => lane.id === id)) continue;
      const recorded = outcome(results, view.report.id, id);
      const flagged = Boolean(recorded.finding);
      view.lanes.push({
        id, flagged, queries: recorded.used.length,
        returned: RETURNS_NUMBER.has(id) ? (flagged ? view.report.correct_value : view.report.value) : null,
      });
    }
    return { view: view.report.id, rows: state.rows, truth: Boolean(state.truth), bars: Boolean(state.bars) };
  });
  const summary = content.summary.rows.map((row) => ({ label: row.label, ...results.verifiers[row.verifier] }));
  return { views, steps, summary, end: steps.length };
}

/**
 * @param {HTMLElement} container
 * @param {object} results  content/verify-results.json
 * @param {object} content  content/verify.json
 */
export function mountVerifyStage(container, results, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(results, content);
  const labels = content.stage;
  const END = plan.end;
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const tall = layoutName === "tall";
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const C = L.card;
    const D = L.data;
    const N = L.lanes;

    // The data every querying verifier goes to.
    const data = el("g", { class: "vf-data" }, svg);
    el("rect", { class: "vf-data-box", x: D.x, y: D.y, width: D.w, height: D.h, rx: 12 }, data);
    text(data, D.x + D.w / 2, D.y + D.h / 2 - 2, labels.data.toUpperCase(), { class: "stage-kicker", "text-anchor": "middle" });
    text(data, D.x + D.w / 2, D.y + D.h / 2 + 18, labels.data_sub, { class: "vf-sub", "text-anchor": "middle" });

    const views = plan.views.map((view) => {
      const report = view.report;
      const g = el("g", { class: "vf-view" }, svg);
      const card = el("g", {}, g);
      el("rect", { class: "vf-card", x: C.x, y: C.y, width: C.w, height: C.h, rx: 10 }, card);
      const pad = tall ? 14 : 26;
      text(card, C.x + pad, C.y + (tall ? 24 : 38), labels.report.toUpperCase(), { class: "stage-kicker" });
      wrap(report.question, L.question.chars).forEach((line, i) => {
        text(card, C.x + pad, L.question.y + i * L.question.lh, line, { class: "vf-question", style: `font-size:${L.question.size}px` });
      });
      text(card, C.x + pad, L.number.kicker, labels.number.toUpperCase(), { class: "stage-kicker" });
      const number = text(card, C.x + pad, L.number.y, fmt(report.value), { class: "vf-number", style: `font-size:${L.number.size}px` });

      // The reported number beside the number with one row per join key.
      const B = L.bars;
      const barRows = [[content.bars.reported, report.value, "vf-bar-reported"], [content.bars.corrected, report.correct_value, "vf-bar-corrected"]];
      const max = Math.max(report.value, report.correct_value);
      const bars = el("g", { class: "vf-bars" }, card);
      const barRects = barRows.map(([label, value, className], i) => {
        const y = B.y + i * (B.h + B.gap);
        text(bars, C.x + pad, y + B.h - (tall ? 2 : 6), label, { class: "vf-bar-label", style: `font-size:${B.size}px` });
        const rect = el("rect", { class: className, x: C.x + pad + B.label, y, width: (value / max) * B.w, height: B.h, rx: 3 }, bars);
        text(bars, C.x + pad + B.label + (value / max) * B.w + 8, y + B.h - (tall ? 2 : 6), fmt(value), { class: "vf-bar-value", style: `font-size:${B.size}px` });
        return rect;
      });

      const said = report.right ? content.truth.right
        : fill(content.truth.wrong, { fault: content.faults[report.fault], correct_value: fmt(report.correct_value) });
      const truth = el("g", { class: `vf-truth ${report.right ? "is-right" : "is-wrong"}` }, card);
      wrap(said, L.truth.chars).forEach((line, i) => {
        text(truth, C.x + pad, L.truth.y + i * L.truth.lh, line, { style: `font-size:${L.truth.size}px` });
      });

      const lanes = view.lanes.map((lane, i) => {
        const y = N.y + i * (N.h + N.gap);
        const lg = el("g", { class: "vf-lane" }, g);
        el("rect", { class: "vf-lane-box", x: N.x, y, width: N.w, height: N.h, rx: 10 }, lg);
        text(lg, N.x + 18, y + N.title, content.checks[lane.id].title, { class: "vf-lane-title", style: `font-size:${N.titleSize}px` });
        const sub = text(lg, N.x + 18, y + N.sub, "", { class: "vf-sub" });
        const chip = el("g", { class: `vf-chip ${lane.flagged ? "is-flag" : "is-pass"}` }, lg);
        const word = content.verdict[lane.flagged ? "flag" : "pass"];
        const cw = word.length * 8 + 26;
        el("rect", { x: N.x + N.w - cw - 14, y: y + N.h / 2 - 14, width: cw, height: 28, rx: 14 }, chip);
        text(chip, N.x + N.w - 14 - cw / 2, y + N.h / 2 + 5, word, { "text-anchor": "middle" });

        // Where this verifier's probe goes: to the data if it queries, to the report if it only reads.
        const reads = lane.queries === 0;
        const from = tall
          ? (reads ? { x: N.x + 44, y } : { x: N.x + N.w - 70, y: y + N.h })
          : (reads ? { x: N.x, y: y + N.h / 2 } : { x: N.x + N.w, y: y + N.h / 2 });
        const to = tall
          ? (reads ? { x: N.x + 44, y: C.y + C.h } : { x: D.x + D.w / 2, y: D.y })
          : (reads ? { x: C.x + C.w, y: y + N.h / 2 } : { x: D.x, y: D.y + D.h / 2 });
        const wire = el("line", { class: "vf-wire", x1: from.x, y1: from.y, x2: to.x, y2: to.y }, lg);
        const dot = el("circle", { class: "vf-dot", r: tall ? 5 : 7 }, lg);
        const carried = text(lg, 0, 0, lane.returned === null ? "" : fmt(lane.returned), { class: "vf-carried", "text-anchor": "middle" });
        return { g: lg, sub, chip, wire, dot, carried, from, to, lane };
      });
      return { g, card, number, bars, barRects, truth, lanes, view };
    });

    // The last step: correct verdicts for three verifiers, one square per report.
    const S = L.summary;
    const summary = el("g", { class: "vf-view" }, svg);
    text(summary, S.x, S.y - (S.stacked ? 60 : 70), fill(content.summary.label, { reports: results.reports.length }).toUpperCase(), { class: "stage-kicker" });
    const summaryRows = plan.summary.map((row, i) => {
      const y = S.y + i * S.gap;
      text(summary, S.x, y, row.label, { class: "vf-lane-title", style: `font-size:${S.labelSize}px` });
      const sy = S.stacked ? y + 16 : y - S.size + 8;
      const squares = [];
      for (let n = 0; n < row.reports; n += 1) {
        squares.push(el("rect", { class: "vf-square", x: S.squares + n * (S.size + 8), y: sy, width: S.size, height: S.size, rx: 4 }, summary));
      }
      const count = text(summary, S.squares + row.reports * (S.size + 8) + 10, sy + S.size - 9,
        fill(content.summary.of, { correct: row.correct, reports: row.reports }), { class: "vf-sub" });
      return { squares, count, row };
    });

    parts = { svg, L, data, views, summary, summaryRows };
  }

  /** How far each verifier new at step k has got, 0 to 1, when the step is p of the way through. */
  function laneProgress(k, p, laneIndex, view) {
    const step = plan.steps[k];
    const id = view.lanes[laneIndex].id;
    if (!step.rows.includes(id)) return -1;                       // not on stage at this step
    const before = k > 0 && plan.steps[k - 1].view === step.view ? plan.steps[k - 1].rows : [];
    if (before.includes(id)) return 1;                            // already finished
    const fresh = step.rows.filter((row) => !before.includes(row));
    const start = before.length === 0 && k > 0 && plan.steps[k - 1].view !== step.view ? 0.22 : 0.04;
    const width = (0.96 - start) / fresh.length;
    const a = start + fresh.indexOf(id) * width;
    return span(p, a, a + width);
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the step before it as finished.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const { views, summary, summaryRows, data } = parts;
    const step = plan.steps[k];
    const prev = k > 0 ? plan.steps[k - 1] : null;
    const changed = !prev || prev.view !== step.view;

    // Views cross-fade when the report changes.
    const fadeIn = changed ? span(p, k === 0 ? 0 : 0.1, 0.26) : 1;
    const fadeOut = changed ? 1 - span(p, 0, 0.12) : 0;
    const opacityOf = (name) => (name === step.view ? fadeIn : prev && name === prev.view ? fadeOut : 0);
    data.style.opacity = String(step.view === "summary" ? 1 - span(p, 0, 0.12) : prev && prev.view === "summary" ? fadeIn : 1);

    const said = [];
    views.forEach((drawn) => {
      const name = drawn.view.report.id;
      drawn.g.style.opacity = String(opacityOf(name));
      const mine = step.view === name ? step : prev && prev.view === name ? prev : null;
      if (!mine) return;
      const current = step.view === name;
      const stepIndex = current ? k : k - 1;
      const at = current ? p : 1;
      const hadTruth = stepIndex > 0 && plan.steps[stepIndex - 1].view === name && plan.steps[stepIndex - 1].truth;
      const hadBars = stepIndex > 0 && plan.steps[stepIndex - 1].view === name && plan.steps[stepIndex - 1].bars;
      const truth = mine.truth ? (hadTruth ? 1 : span(at, 0.86, 1)) : 0;
      const bars = mine.bars ? (hadBars ? 1 : ease(span(at, 0.8, 1))) : 0;
      drawn.truth.style.opacity = String(truth);
      drawn.bars.style.opacity = String(mine.bars ? Math.min(1, bars * 2) : 0);
      drawn.barRects.forEach((rect) => { rect.style.transform = `scaleX(${Math.max(0.001, bars)})`; });
      drawn.number.classList.toggle("is-wrong", truth > 0.5 && !drawn.view.report.right);

      drawn.lanes.forEach((lane, i) => {
        const q = laneProgress(stepIndex, at, i, drawn.view);
        lane.g.style.opacity = String(q < 0 ? 0 : span(q, 0, 0.14));
        if (q < 0) return;
        const out = ease(span(q, 0.18, 0.5));
        const back = ease(span(q, 0.56, 0.8));
        const travelling = q > 0.18 && q < 0.8;
        const u = back > 0 ? 1 - back : out;
        const x = lerp(lane.from.x, lane.to.x, u);
        const y = lerp(lane.from.y, lane.to.y, u);
        lane.wire.style.opacity = travelling ? "1" : q >= 0.8 ? "0.35" : "0";
        lane.dot.style.opacity = travelling ? "1" : "0";
        lane.dot.setAttribute("cx", x);
        lane.dot.setAttribute("cy", y);
        lane.carried.style.opacity = back > 0 && back < 1 ? "1" : "0";
        lane.carried.setAttribute("x", x);
        lane.carried.setAttribute("y", y - 14);
        const answered = q >= 0.8 && lane.lane.returned !== null;
        lane.sub.textContent = `${labels.queries} ${lane.lane.queries}${answered ? `, ${labels.returned} ${fmt(lane.lane.returned)}` : ""}`;
        lane.chip.style.opacity = String(span(q, 0.84, 0.96));
        if (current && q >= 1) said.push(`${content.checks[lane.lane.id].title}: ${content.verdict[lane.lane.flagged ? "flag" : "pass"]}.`);
      });
    });

    // The summary fills one row of squares at a time.
    summary.style.opacity = String(opacityOf("summary"));
    summaryRows.forEach((drawn, i) => {
      const q = step.view === "summary" ? span(p, 0.26 + i * 0.22, 0.26 + (i + 1) * 0.22) : 0;
      drawn.squares.forEach((square, n) => {
        const on = q > (n + 0.5) / drawn.squares.length;
        square.style.opacity = on ? "1" : "0.25";
        square.classList.toggle("is-correct", on && n < drawn.row.correct);
      });
      drawn.count.style.opacity = String(span(q, 0.9, 1));
    });

    let label;
    if (step.view === "summary") {
      label = `${fill(content.summary.label, { reports: results.reports.length })} `
        + plan.summary.map((row) => `${row.label}: ${fill(content.summary.of, { correct: row.correct, reports: row.reports })}.`).join(" ");
    } else {
      const report = plan.views.find((v) => v.report.id === step.view).report;
      label = `${labels.report}: ${report.question} ${labels.number}: ${fmt(report.value)}. ${said.join(" ")}`
        + `${step.truth && p >= 1 ? ` ${report.right ? content.truth.right : fill(content.truth.wrong, { fault: content.faults[report.fault], correct_value: fmt(report.correct_value) })}` : ""}`;
    }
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
