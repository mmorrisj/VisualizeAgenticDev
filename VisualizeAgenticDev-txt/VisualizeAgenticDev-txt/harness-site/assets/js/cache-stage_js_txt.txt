/*
  cache-stage.js: the caching walkthrough on the token growth page.

  One persistent SVG. The picture is the idea made literal:
  - one bar per request to the model;
  - the previous request slides across and becomes the pale base of the
    next one: that part is read from the cache;
  - only the new part on top is processed at the full rate;
  - after an idle gap the copy expires on the way, and the whole bar is
    processed at the full rate;
  - two piles keep the running total of full-rate work, with caching and
    without it.

  Time is in request units: t = k + p means request k + 1 is p of the way
  through. The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

const LAYOUTS = {
  wide: {
    width: 1200, height: 560,
    chart: { x: 60, slot: 56, bw: 36, h: 330, base: 470, kicker: 44 },
    pile: { x: [800, 980], w: 120, base: 470, h: 360, kicker: 44, size: 30 },
    longNote: true,
  },
  tall: {
    width: 400, height: 580,
    chart: { x: 14, slot: 31, bw: 20, h: 170, base: 236, kicker: 20 },
    pile: { x: [60, 230], w: 110, base: 520, h: 170, kicker: 296, size: 22 },
    longNote: false,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/* Phases of one request: the cached copy arrives, the new part grows, the totals count. */
const CARRY = [0.04, 0.40];
const GROW = [0.42, 0.70];
const COUNT = [0.72, 0.96];

/** Round up to 1, 2, 2.5, or 5 times a power of ten, so the scales read cleanly. */
function niceMax(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  for (const step of [1, 2, 2.5, 5, 10]) if (step * power >= value) return step * power;
  return 10 * power;
}

/** The session as sizes, fresh parts and running totals. */
export function buildPlan(caching) {
  let fresh = 0;
  let all = 0;
  const requests = caching.requests.map((r, i) => {
    const part = r.tokens - r.cached;
    fresh += part;
    all += r.tokens;
    return {
      n: r.n, tokens: r.tokens, cached: r.cached, fresh: part,
      miss: i > 0 && r.cached === 0,
      minutes: r.gap_seconds ? Math.round(r.gap_seconds / 60) : 0,
      freshTotal: fresh, allTotal: all,
    };
  });
  return {
    requests,
    end: requests.length,
    barMax: Math.max(...requests.map((r) => r.tokens)) * 1.12, // no axis is drawn, so fill the height
    pileMax: niceMax(all),
    freshTotal: fresh, allTotal: all,
  };
}

/**
 * @param {HTMLElement} container
 * @param {object} caching  content.caching: { requests, stage }
 */
export function mountCacheStage(container, caching, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(caching);
  const labels = caching.stage;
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

    text(svg, C.x, C.kicker, labels.chart_label.toUpperCase(), { class: "stage-kicker" });
    el("line", { class: "stage-baseline", x1: C.x, y1: C.base, x2: C.x + END * C.slot, y2: C.base }, svg);
    text(svg, P.x[0], P.kicker, labels.pile_label.toUpperCase(), { class: "stage-kicker" });
    el("line", { class: "stage-baseline", x1: P.x[0] - 12, y1: P.base, x2: P.x[1] + P.w + 12, y2: P.base }, svg);

    const bars = plan.requests.map((r, i) => {
      const cx = C.x + i * C.slot + C.slot / 2;
      const ch = (r.cached / plan.barMax) * C.h;
      const fh = Math.max(2, (r.fresh / plan.barMax) * C.h);
      const g = el("g", {}, svg);
      const cached = el("rect", { class: "ca-cached", x: cx - C.bw / 2, y: C.base - ch, width: C.bw, height: ch }, g);
      const fresh = el("rect", { class: `ca-fresh${r.miss ? " is-miss" : ""}`, x: cx - C.bw / 2, y: C.base - ch - fh, width: C.bw, height: fh, rx: 2 }, g);
      text(svg, cx, C.base + 16, String(r.n), { "text-anchor": "middle", class: "stage-tick" });
      return { cached, fresh, cx, ch, fh, top: C.base - ch - fh, h: ch + fh };
    });

    // The previous request, on its way to become the cached base of this one.
    const ghost = el("rect", { class: "ca-ghost" }, svg);
    const value = text(svg, 0, 0, "", { class: "tk-value", "text-anchor": "middle" });

    // The idle gap that breaks the cache.
    const missAt = plan.requests.findIndex((r) => r.miss);
    let gap = null;
    if (missAt > 0) {
      const x = C.x + missAt * C.slot;
      const top = C.base - C.h + 18;
      gap = el("g", { class: "ca-gap" }, svg);
      el("line", { class: "ca-gap-line", x1: x, y1: top, x2: x, y2: C.base }, gap);
      const note = (L.longNote ? labels.gap_note : labels.gap_note_short).replace("{minutes}", plan.requests[missAt].minutes);
      text(gap, x, top - 8, note, { class: "ca-gap-text", "text-anchor": "middle" });
    }

    // Two piles of full-rate work: with caching, and without.
    const piles = [["fresh", labels.with], ["tokens", labels.without]].map(([key, label], j) => {
      const px = P.x[j];
      const g = el("g", {}, svg);
      let below = 0;
      const blocks = plan.requests.map((r, i) => {
        const size = r[key];
        const h = (size / plan.pileMax) * P.h;
        below += size;
        const y = P.base - (below / plan.pileMax) * P.h;
        const cls = j === 0 ? `ca-block${r.miss ? " is-miss" : ""}` : `tk-block${i % 2 ? " is-alt" : ""}`;
        return el("rect", { class: cls, x: px, y, width: P.w, height: Math.max(0.5, h - (j ? 1 : 0)) }, g);
      });
      const total = text(g, px + P.w / 2, P.base, "", { class: "tk-total", "text-anchor": "middle", style: `font-size:${P.size}px` });
      text(g, px + P.w / 2, P.base + 20, label, { "text-anchor": "middle", class: "stage-node-label", style: "font-size:14px" });
      return { blocks, total, key: j === 0 ? "freshTotal" : "allTotal", part: key };
    });

    parts = { svg, L, bars, ghost, value, gap, piles, missAt };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the request before it as sent.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const { L, bars, ghost, value, gap, piles, missAt } = parts;
    const C = L.chart;
    const P = L.pile;
    const now = plan.requests[k];
    const carry = ease(span(p, ...CARRY));
    const grow = ease(span(p, ...GROW));
    const count = span(p, ...COUNT);

    bars.forEach((bar, i) => {
      const past = i < k;
      // The cached base appears when the copy of the previous request lands.
      bar.cached.style.opacity = past || (i === k && carry >= 1) ? "1" : "0";
      const g = past ? 1 : i === k ? grow : 0;
      bar.fresh.style.transform = `scaleY(${Math.max(0.001, g)})`;
      bar.fresh.style.opacity = g > 0 ? "1" : "0";
      bar.fresh.classList.toggle("is-latest", i === k);
    });

    // The copy slides across from the previous bar. After an idle gap it fades on the way.
    const moving = k > 0 && carry > 0 && carry < 1;
    if (moving) {
      const from = bars[k - 1];
      const u = now.miss ? Math.min(carry, 0.5) : carry;
      ghost.setAttribute("x", lerp(from.cx, bars[k].cx, u) - C.bw / 2);
      ghost.setAttribute("y", C.base - from.h);
      ghost.setAttribute("width", C.bw);
      ghost.setAttribute("height", from.h);
      ghost.style.opacity = String(now.miss ? 1 - span(carry, 0.3, 0.85) : 1);
      ghost.classList.toggle("is-expired", now.miss);
    } else {
      ghost.style.opacity = "0";
    }

    if (gap) {
      const shown = k > missAt ? 1 : k === missAt ? span(p, 0.02, 0.2) : 0;
      gap.style.opacity = String(shown);
    }

    // The newest bar's new part, above it.
    const bar = bars[k];
    if (grow > 0) {
      value.textContent = `+${fmt(now.fresh * grow)}`;
      value.setAttribute("x", bar.cx);
      value.setAttribute("y", C.base - bar.ch - bar.fh * grow - 6);
      value.style.opacity = "1";
    } else {
      value.style.opacity = "0";
    }

    // Both piles take this request's full-rate work while the totals count up.
    const before = k ? plan.requests[k - 1] : { freshTotal: 0, allTotal: 0 };
    piles.forEach((pile) => {
      pile.blocks.forEach((block, i) => { block.style.opacity = i < k ? "" : i === k ? String(count * 0.85) : "0"; });
      const sent = before[pile.key] + now[pile.part] * count;
      pile.total.textContent = fmt(sent);
      pile.total.setAttribute("y", P.base - (Math.max(sent, 1) / plan.pileMax) * P.h - 10);
    });

    const settled = k + (p >= 1 ? 1 : 0);
    const upTo = settled ? plan.requests[settled - 1] : null;
    const label = upTo
      ? `${settled} of ${END} requests sent. Request ${upTo.n}: ${fmt(upTo.tokens)} tokens, ${fmt(upTo.cached)} read from cache, ${fmt(upTo.fresh)} processed at the full rate. `
        + `Full-rate work so far: ${fmt(upTo.freshTotal)} tokens with caching, ${fmt(upTo.allTotal)} without.`
      : "Nothing sent yet.";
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
