/*
  tokens-stage.js: the walkthrough at the top of the token growth page.

  One persistent SVG. The picture is the section's idea made literal:
  - two sessions run side by side, one bar per request to the model;
  - every bar, once sent, is added to that session's pile: the total input;
  - the bars of the two sessions end at a similar height, the piles do not.

  Time is in request units: t = k + p means request k + 1 is p of the way
  through being sent. A session with fewer requests simply stops early.
  The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    rows: [{ kicker: 44, base: 252 }, { kicker: 332, base: 548 }],
    chart: { x: 70, slot: 40, bw: 24, h: 150 },
    pile: { x: [800, 960], w: 110, base: 548, h: 430, kicker: 44, size: 34 },
    prompt: true, everyTick: true,
  },
  tall: {
    width: 400, height: 560,
    rows: [{ kicker: 20, base: 104 }, { kicker: 148, base: 232 }],
    chart: { x: 22, slot: 23.5, bw: 15, h: 62 },
    pile: { x: [80, 230], w: 90, base: 516, h: 206, kicker: 274, size: 24 },
    prompt: false, everyTick: false,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/* Phases of one request: the bar rises, then it is added to the pile. */
const GROW = [0.04, 0.42];
const FLY = [0.48, 0.94];

/** Round up to 1, 2, 2.5, or 5 times a power of ten, so the scales read cleanly. */
function niceMax(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  for (const step of [1, 2, 2.5, 5, 10]) if (step * power >= value) return step * power;
  return 10 * power;
}

/** The two sessions as rows of sizes and running totals, on shared scales. */
export function buildPlan(compare) {
  const rows = compare.sessions.map((s) => {
    const sizes = s.requests.map((r) => r.tokens);
    let run = 0;
    return {
      id: s.id, label: s.label, prompt: s.prompt, sizes,
      totals: sizes.map((n) => (run += n)),
      compacted: s.requests.map((r) => Boolean(r.compacted)),
    };
  });
  return {
    rows,
    end: Math.max(...rows.map((r) => r.sizes.length)),
    barMax: niceMax(Math.max(...rows.flatMap((r) => r.sizes))),
    pileMax: niceMax(Math.max(...rows.map((r) => r.totals[r.totals.length - 1]))),
  };
}

/**
 * @param {HTMLElement} container
 * @param {object} compare  content.compare: { sessions: [focused, broad] }
 */
export function mountTokensStage(container, compare, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(compare);
  const END = plan.end;
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const C = L.chart;
    const P = L.pile;

    text(svg, P.x[0], P.kicker, "TOTAL INPUT SENT", { class: "stage-kicker" });
    el("line", { class: "stage-baseline", x1: P.x[0] - 12, y1: P.base, x2: P.x[1] + P.w + 12, y2: P.base }, svg);

    const rows = plan.rows.map((row, r) => {
      const R = L.rows[r];
      const g = el("g", { class: "tk-row" }, svg);
      text(g, C.x, R.kicker, row.label.toUpperCase(), { class: "stage-kicker" });
      if (L.prompt) text(g, C.x, R.kicker + 24, `"${row.prompt}"`, { class: "tk-prompt" });
      el("line", { class: "stage-baseline", x1: C.x, y1: R.base, x2: C.x + END * C.slot, y2: R.base }, g);

      const bars = row.sizes.map((size, i) => {
        const cx = C.x + i * C.slot + C.slot / 2;
        const h = (size / plan.barMax) * C.h;
        const rect = el("rect", { class: "tk-bar", x: cx - C.bw / 2, y: R.base - h, width: C.bw, height: h, rx: 3 }, g);
        const mark = row.compacted[i]
          ? el("path", { class: "tk-mark", d: `M${cx - 5} ${R.base - h - 13} L${cx + 5} ${R.base - h - 13} L${cx} ${R.base - h - 5} Z` }, g)
          : null;
        return { rect, mark, cx, h, top: R.base - h };
      });
      for (let i = 0; i < END; i += 1) {
        if (L.everyTick || i === 0 || (i + 1) % 5 === 0) {
          text(g, C.x + i * C.slot + C.slot / 2, R.base + 16, String(i + 1), { "text-anchor": "middle", class: "stage-tick" });
        }
      }
      // The size of the newest bar, which is the context at that moment.
      const value = text(g, 0, 0, "", { class: "tk-value", "text-anchor": "middle" });
      const done = text(g, C.x + row.sizes.length * C.slot + 10, R.base - 8, `answered on request ${row.sizes.length}`, { class: "stage-caption" });
      if (row.sizes.length === END || !L.prompt) done.remove();

      // The pile: one block per request, oldest at the bottom.
      const px = P.x[r];
      const pile = el("g", { class: "tk-pile" }, svg);
      let below = 0;
      const blocks = row.sizes.map((size, i) => {
        const h = (size / plan.pileMax) * P.h;
        const y = P.base - ((below + size) / plan.pileMax) * P.h;
        below += size;
        const rect = el("rect", { class: `tk-block${i % 2 ? " is-alt" : ""}`, x: px, y, width: P.w, height: Math.max(0.5, h - 1) }, pile);
        return { rect, y, h };
      });
      const total = text(pile, px + P.w / 2, P.base, "", { class: "tk-total", "text-anchor": "middle", style: `font-size:${P.size}px` });
      text(pile, px + P.w / 2, P.base + 20, row.label, { "text-anchor": "middle", class: "stage-node-label", style: "font-size:14px" });
      const last = text(pile, px + P.w / 2, P.base + 38, "", { "text-anchor": "middle", class: "stage-total" });
      const ghost = el("rect", { class: "tk-ghost", rx: 3 }, svg);
      return { g, bars, blocks, value, done, total, last, ghost, px };
    });

    parts = { svg, L, rows };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the request before it as sent.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const { L, rows } = parts;
    const P = L.pile;
    const grow = ease(span(p, ...GROW));
    const fly = ease(span(p, ...FLY));
    const summary = [];

    rows.forEach((row, r) => {
      const data = plan.rows[r];
      const count = data.sizes.length;
      const active = k < count;
      // How many bars are up, and how many blocks have landed.
      const up = active ? k + (grow > 0 ? 1 : 0) : count;
      const landed = active ? k + (fly >= 1 ? 1 : 0) : count;

      row.bars.forEach((bar, i) => {
        const g = i < k || !active ? 1 : i === k ? grow : 0;
        bar.rect.style.transform = `scaleY(${Math.max(0.001, g)})`;
        bar.rect.style.opacity = g > 0 ? "1" : "0";
        bar.rect.classList.toggle("is-latest", i === up - 1);
        if (bar.mark) bar.mark.style.opacity = String(g);
      });
      row.blocks.forEach((block, i) => { block.rect.style.opacity = i < landed ? "" : "0"; });

      // The newest bar's size, above it.
      const newest = row.bars[up - 1];
      if (newest) {
        const shownSize = active && up - 1 === k ? data.sizes[k] * grow : data.sizes[up - 1];
        row.value.textContent = fmt(shownSize);
        row.value.setAttribute("x", newest.cx);
        row.value.setAttribute("y", newest.top + newest.h * (1 - (active && up - 1 === k ? grow : 1)) - (newest.mark ? 18 : 6));
        row.value.style.opacity = "1";
      } else {
        row.value.style.opacity = "0";
      }

      // A copy of the bar travels to the pile and becomes its top block.
      const flying = active && fly > 0 && fly < 1;
      row.ghost.style.opacity = flying ? "1" : "0";
      if (flying) {
        const bar = row.bars[k];
        const block = row.blocks[k];
        const from = { x: bar.cx, y: bar.top + bar.h / 2 };
        const to = { x: row.px + P.w / 2, y: block.y + block.h / 2 };
        const lift = Math.sin(fly * Math.PI) * -46;
        const w = lerp(L.chart.bw, P.w, fly);
        const h = lerp(bar.h, block.h, fly);
        row.ghost.setAttribute("x", lerp(from.x, to.x, fly) - w / 2);
        row.ghost.setAttribute("y", lerp(from.y, to.y, fly) + lift - h / 2);
        row.ghost.setAttribute("width", w);
        row.ghost.setAttribute("height", Math.max(1, h));
      }

      // The running total counts up while the copy is in flight.
      const before = active ? (k ? data.totals[k - 1] : 0) : data.totals[count - 1];
      const sent = before + (active ? data.sizes[k] * span(p, FLY[0], FLY[1]) : 0);
      row.total.textContent = fmt(sent);
      row.total.setAttribute("y", P.base - (Math.max(sent, 1) / plan.pileMax) * P.h - 12);
      row.last.textContent = up ? `newest request ${fmt(data.sizes[up - 1])}` : "";

      const finished = !active || (k === count - 1 && p >= 1);
      row.g.classList.toggle("is-done", finished && count < END);
      if (row.done.isConnected) row.done.style.opacity = finished ? "1" : "0";

      const settled = active ? k + (p >= 1 ? 1 : 0) : count;
      summary.push(settled
        ? `${data.label}: ${settled} of ${count} requests sent, newest ${fmt(data.sizes[settled - 1])} tokens, ${fmt(data.totals[settled - 1])} tokens sent in total.`
        : `${data.label}: nothing sent yet.`);
    });

    const label = summary.join(" ");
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
