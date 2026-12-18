/*
  context-stage.js: the walkthrough at the top of the context window page.

  One persistent SVG. The picture is the section's idea made literal:
  - the window is a container of fixed height (the context limit);
  - fixed overhead sits at the bottom and never leaves;
  - every tool result is stacked on top, so the level only rises;
  - when the level crosses the 80% line the harness compacts: older results
    collapse to stubs and their contents drift away.

  Time is in request units: t = k + p means request k + 1 is p of the way
  through being built and sent. The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    world: { x: 118, y: 470, w: 164, h: 76 },
    win: { x: 330, w: 280, top: 96, height: 456, pad: 18 },
    counter: { x: 720, y: 150, anchor: "start", size: 60 },
    sky: { x: 720, base: 548, bw: 19, gap: 9, h: 150, title: 356 },
    labelSize: 12.5, labelChars: 27,
  },
  tall: {
    width: 400, height: 560,
    world: { x: 306, y: 512, w: 150, h: 48 },
    win: { x: 20, w: 168, top: 76, height: 440, pad: 10 },
    counter: { x: 388, y: 62, anchor: "end", size: 36 },
    sky: { x: 214, base: 420, bw: 8, gap: 4, h: 110, title: 276 },
    labelSize: 10.5, labelChars: 17,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;
const rnd = (n) => { const x = Math.sin(n * 12.9898) * 43758.5453; return x - Math.floor(x); };

/* Phases of one request. A compacting request has an extra act in the middle. */
const PLAIN = { arrive: [0.05, 0.58], send: [0.64, 0.94] };
const COMPACT = { arrive: [0.03, 0.32], squeeze: [0.44, 0.8], send: [0.84, 0.99] };

/**
 * The session as rows of block sizes. Blocks never move in the order:
 * system, tools, (instructions), conversation, then every tool result.
 *
 * For each request: `to` is what was sent; `peak` is what the harness held
 * just before it compacted (equal to `to` when it did not).
 */
export function buildPlan(replay) {
  const reqs = replay.requests;
  const count = Math.max(...reqs.map((r) => r.results.length));
  const last = reqs[reqs.length - 1];
  const blocks = [
    { role: "system", label: "System prompt" },
    { role: "tools", label: "Tool definitions" },
    { role: "instructions", label: "Instructions file" },
    { role: "model", label: "Conversation" },
    ...Array.from({ length: count }, (_, i) => ({ role: "result", label: last.results[i].label, result: i })),
  ];
  const row = (r) => [r.parts.system, r.parts.tools, r.parts.instructions, r.parts.conversation,
    ...Array.from({ length: count }, (_, i) => (r.results[i] ? r.results[i].tokens : 0))];
  const removedRow = (r) => blocks.map((b) => b.result !== undefined && Boolean(r.results[b.result] && r.results[b.result].removed));

  const empty = blocks.map(() => 0);
  const steps = reqs.map((r, k) => {
    const from = k ? row(reqs[k - 1]) : empty;
    const to = row(r);
    // Before compaction, results that are about to be removed still have
    // the size they had on the previous request.
    const peak = r.compacted ? to.map((v, i) => (removedRow(r)[i] && from[i] > v ? from[i] : v)) : to;
    return {
      n: r.n, from, to, peak,
      removedFrom: k ? removedRow(reqs[k - 1]) : blocks.map(() => false),
      removedTo: removedRow(r),
      sizeFrom: k ? reqs[k - 1].reported : 0,
      sizePeak: r.compacted ? r.compacted.before : r.reported,
      sizeTo: r.reported,
      compacted: Boolean(r.compacted),
      newResult: r.results.length > (k ? reqs[k - 1].results.length : 0) ? 4 + r.results.length - 1 : -1,
    };
  });
  return { blocks, steps };
}

/**
 * @param {HTMLElement} container
 * @param {object} replay  content.replay: { limit, threshold, requests }
 */
export function mountContextStage(container, replay, { onFrame = () => {}, onArrive = () => {}, worldLabel = "Files, shell" } = {}) {
  const { blocks, steps } = buildPlan(replay);
  const END = steps.length;
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const wide = layoutName === "wide";
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const Wn = L.win;
    const bottom = Wn.top + Wn.height;
    const scale = Wn.height / replay.limit;
    const lineY = bottom - Wn.height * replay.threshold;

    // The wire results travel along, from the outside world into the window.
    const WB = L.world;
    const wireA = wide ? { x: WB.x + WB.w / 2, y: WB.y } : { x: WB.x - WB.w / 2, y: WB.y };
    const wireB = wide ? { x: Wn.x - Wn.pad, y: WB.y } : { x: Wn.x + Wn.w + Wn.pad, y: WB.y };
    const wire = el("path", { class: "stage-wire wire-run", d: `M${wireA.x} ${wireA.y} L${wireB.x} ${wireB.y}` }, svg);

    const world = el("g", { class: "stage-node stage-world" }, svg);
    el("rect", { class: "stage-world-shape", x: WB.x - WB.w / 2, y: WB.y - WB.h / 2, width: WB.w, height: WB.h, rx: 12 }, world);
    text(world, WB.x, WB.y + 5, worldLabel, { "text-anchor": "middle", class: "stage-node-label" });
    if (wide) text(svg, WB.x, WB.y + WB.h / 2 + 22, "every tool result lands here", { "text-anchor": "middle", class: "stage-caption" });

    // The window: a container exactly as tall as the limit.
    const frame = el("g", { class: "stage-node stage-harness" }, svg);
    el("rect", {
      class: "stage-harness-frame", x: Wn.x - Wn.pad, y: Wn.top - Wn.pad, width: Wn.w + Wn.pad * 2, height: Wn.height + Wn.pad * 2, rx: 18,
    }, frame);
    el("rect", { class: "stage-ledger-track", x: Wn.x, y: Wn.top, width: Wn.w, height: Wn.height, rx: 4 }, frame);
    text(svg, Wn.x - Wn.pad, Wn.top - Wn.pad - 12, "CONTEXT WINDOW", { class: "stage-kicker" });
    text(svg, Wn.x + Wn.w + Wn.pad, Wn.top - Wn.pad - 12, `limit ${fmt(replay.limit)}`, { "text-anchor": "end", class: "stage-caption" });

    const itemsLayer = el("g", { class: "stage-items" }, svg);
    const items = blocks.map((b) => {
      const g = el("g", { class: "stage-item is-present" }, itemsLayer);
      const rect = el("rect", { class: `stage-item-bar role-${b.role}`, x: Wn.x, width: Wn.w, y: bottom, height: 0 }, g);
      const short = b.label.length > L.labelChars ? `${b.label.slice(0, L.labelChars - 1)}…` : b.label;
      const name = text(g, Wn.x + 9, 0, short, { class: "stage-item-label", style: `font-size:${L.labelSize}px` });
      const size = text(g, Wn.x + Wn.w - 9, 0, "", { class: "stage-item-label mono", "text-anchor": "end", style: `font-size:${L.labelSize}px` });
      return { ...b, g, rect, name, size, key: "" };
    });

    // The 80% line, drawn over the blocks so it is never hidden.
    const line = el("g", { class: "stage-threshold" }, svg);
    el("line", { x1: Wn.x - Wn.pad - (wide ? 34 : 0), y1: lineY, x2: Wn.x + Wn.w + Wn.pad + (wide ? 34 : 6), y2: lineY }, line);
    const pctLabel = `${Math.round(replay.threshold * 100)}%`;
    if (wide) text(line, Wn.x - Wn.pad - 40, lineY + 4, `${pctLabel}: the harness compacts`, { "text-anchor": "end", class: "stage-threshold-label" });
    else text(line, Wn.x + Wn.w + Wn.pad + 10, lineY + 4, `${pctLabel}: compact`, { class: "stage-threshold-label" });
    const banner = text(svg, Wn.x + Wn.w / 2, lineY - 12, "COMPACTING", { "text-anchor": "middle", class: "stage-kicker stage-banner" });

    // Counter: the size of this request, and its share of the window.
    const C = L.counter;
    const kicker = text(svg, C.x, C.y - C.size + 4, "", { class: "stage-kicker", "text-anchor": C.anchor });
    const number = text(svg, C.x, C.y + 4, "", { class: "stage-number", "text-anchor": C.anchor, style: `font-size:${C.size}px` });
    const unit = text(svg, C.x, C.y + 28, "", { class: "stage-caption", "text-anchor": C.anchor });

    // Skyline: every request so far, on the window's own scale.
    const S = L.sky;
    const skyW = steps.length * (S.bw + S.gap) - S.gap;
    text(svg, S.x, S.title, wide ? "EVERY REQUEST SO FAR" : "REQUESTS SO FAR", { class: "stage-kicker" });
    el("line", { class: "stage-baseline", x1: S.x, y1: S.base, x2: S.x + skyW, y2: S.base }, svg);
    const skyLine = el("g", { class: "stage-threshold" }, svg);
    el("line", { x1: S.x - 4, y1: S.base - S.h * replay.threshold, x2: S.x + skyW + 4, y2: S.base - S.h * replay.threshold }, skyLine);
    text(skyLine, S.x + skyW + 8, S.base - S.h * replay.threshold + 4, pctLabel, { class: "stage-threshold-label" });
    const bars = steps.map((step, i) => {
      const x = S.x + i * (S.bw + S.gap);
      const g = el("g", { class: "stage-bar" }, svg);
      const hTo = (step.sizeTo / replay.limit) * S.h;
      const hPeak = (step.sizePeak / replay.limit) * S.h;
      // What compaction cut off this request, kept as an outline.
      const cut = step.compacted
        ? el("rect", { class: "stage-bar-cut", x: x + 0.5, y: S.base - hPeak, width: S.bw - 1, height: hPeak - hTo, rx: 2 }, g) : null;
      const rect = el("rect", { class: "stage-bar-rect", x, y: S.base - hTo, width: S.bw, height: hTo, rx: 3 }, g);
      if (wide || (i + 1) % 5 === 0 || i === 0) text(g, x + S.bw / 2, S.base + 16, String(step.n), { "text-anchor": "middle", class: "stage-tick" });
      return { g, rect, cut };
    });
    const totalLine = text(svg, S.x, S.base + 44, "", { class: "stage-total" });
    const countLine = wide ? null : text(svg, S.x, S.base + 62, "", { class: "stage-total" });

    const fx = el("g", { class: "stage-fx", "aria-hidden": "true" }, svg);
    parts = { svg, L, Wn, bottom, scale, lineY, wireA, wireB, wire, world, frame, items, line, banner, kicker, number, unit, bars, totalLine, countLine, fx };
  }

  /* Rendering ------------------------------------------------------------------- */

  let pool = [];
  function dotAt(n) {
    if (!pool[n]) pool[n] = el("circle", { class: "stage-dot" }, parts.fx);
    return pool[n];
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the request before it as sent.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const step = steps[k];
    const { L, Wn, bottom, scale, lineY } = parts;
    const ph = step.compacted ? COMPACT : PLAIN;
    const arrive = ease(span(p, ...ph.arrive));
    const squeeze = step.compacted ? ease(span(p, ...ph.squeeze)) : 0;
    const send = span(p, ...ph.send);

    // Blocks: from the last request, up to the peak, then down if compacting.
    let y = bottom;
    let used = 0;
    parts.items.forEach((item, i) => {
      const tokens = lerp(lerp(step.from[i], step.peak[i], arrive), step.to[i], squeeze);
      const h = tokens * scale;
      const removed = squeeze > 0.5 ? step.removedTo[i] : step.removedFrom[i];
      const squeezing = step.compacted && step.removedTo[i] && !step.removedFrom[i] && squeeze > 0 && squeeze < 1;
      y -= h;
      const key = `${y.toFixed(1)},${h.toFixed(1)},${removed},${squeezing}`;
      if (item.key !== key) {
        item.key = key;
        item.rect.setAttribute("y", y);
        item.rect.setAttribute("height", Math.max(0, h - (h > 3 ? 1.5 : 0.5)));
        item.rect.setAttribute("rx", Math.min(3, h / 2));
        item.g.classList.toggle("is-removed", removed);
        // Hatched, like the legend, so removal never relies on colour alone.
        item.rect.style.fill = removed ? `url(#${parts.svg.dataset.hatch})` : "";
        item.g.classList.toggle("is-squeezing", squeezing);
        const show = h >= L.labelSize + 4 && !removed;
        item.name.style.opacity = item.size.style.opacity = show ? "1" : "0";
        if (show) {
          let ty = y + Math.min(h / 2 + L.labelSize * 0.34, L.labelSize + 5);
          // Keep the label clear of the 80% line when the block sits under it.
          if (Math.abs(ty - 4 - lineY) < 9 && h > L.labelSize * 2 + 14) ty = lineY + L.labelSize + 6;
          item.name.setAttribute("y", ty);
          item.size.setAttribute("y", ty);
          item.size.textContent = fmt(tokens);
        }
      }
      // What a squeezed result loses drifts out of the window and fades.
      if (squeezing) {
        const hFrom = step.peak[i] * scale;
        for (let j = 0; j < 5; j += 1) {
          const seed = k * 500 + i * 10 + j;
          const u = clamp01((squeeze - rnd(seed) * 0.35) / 0.65);
          if (u <= 0 || u >= 1) continue;
          const node = dotAt(used);
          used += 1;
          node.setAttribute("class", "stage-dot role-result");
          node.setAttribute("cx", Wn.x + Wn.w * (0.7 + rnd(seed + 1) * 0.3) + u * (60 + rnd(seed + 2) * 120));
          node.setAttribute("cy", y + hFrom * rnd(seed + 3) - u * (30 + rnd(seed + 4) * 50));
          node.setAttribute("r", 3.4 * (1 - u * 0.6));
          node.style.opacity = String(Math.min(1, u * 5) * (1 - u));
        }
      }
    });
    const top = y;

    // A new result streams in from the outside world while the level rises.
    if (step.newResult >= 0 && arrive < 1) {
      const a = span(p, 0, ph.arrive[1]);
      for (let j = 0; j < 9; j += 1) {
        const u = clamp01((a - j * 0.07) / 0.4);
        if (u <= 0 || u >= 1) continue;
        const node = dotAt(used);
        used += 1;
        const e = ease(u);
        const mid = { x: (parts.wireA.x + parts.wireB.x) / 2, y: parts.wireA.y };
        const end = { x: Wn.x + Wn.w * 0.5, y: Math.max(top, Wn.top) + 6 };
        const q = e < 0.5
          ? { x: lerp(parts.wireA.x, mid.x, e * 2), y: parts.wireA.y }
          : { x: lerp(mid.x, end.x, (e - 0.5) * 2), y: lerp(mid.y, end.y, (e - 0.5) * 2) };
        node.setAttribute("class", "stage-dot role-result");
        node.setAttribute("cx", q.x);
        node.setAttribute("cy", q.y + Math.sin(u * Math.PI) * (rnd(k * 40 + j) - 0.5) * 12);
        node.setAttribute("r", 3.2);
        node.style.opacity = String(Math.min(1, u * 6) * (u > 0.85 ? (1 - u) / 0.15 : 1));
      }
    }
    for (let n = used; n < pool.length; n += 1) pool[n].style.opacity = "0";

    // Counter.
    const size = lerp(lerp(step.sizeFrom, step.sizePeak, arrive), step.sizeTo, squeeze);
    const sent = send >= 1;
    parts.kicker.textContent = step.compacted && squeeze > 0 && squeeze < 1 ? `REQUEST ${step.n}: COMPACTING`
      : sent ? `REQUEST ${step.n} SENT` : `BUILDING REQUEST ${step.n}`;
    parts.number.textContent = fmt(size);
    parts.unit.textContent = `tokens, ${Math.round((100 * size) / replay.limit)}% of the window`;

    // The line heats up when the level reaches it.
    const over = top <= lineY + 0.5 && !sent;
    parts.line.classList.toggle("is-hot", over);
    parts.banner.style.opacity = String(step.compacted ? span(p, ph.arrive[1], ph.squeeze[0]) * (1 - span(p, ph.squeeze[1] - 0.08, ph.squeeze[1])) : 0);
    parts.world.classList.toggle("is-active", step.newResult >= 0 && arrive > 0 && arrive < 1);
    parts.frame.classList.toggle("is-active", over);
    parts.svg.dataset.stage = step.newResult >= 0 && arrive < 1 ? "return" : "";

    // Skyline.
    let total = 0;
    let compactions = 0;
    parts.bars.forEach((bar, n) => {
      const grow = n < k ? 1 : n === k ? send : 0;
      total += steps[n].sizeTo * grow;
      if (steps[n].compacted && grow >= 1) compactions += 1;
      bar.rect.style.transform = `scaleY(${Math.max(0.03, grow)})`;
      bar.g.style.opacity = String(0.16 + 0.84 * Math.min(1, grow * 4));
      bar.rect.classList.toggle("is-latest", n === k && grow > 0);
      if (bar.cut) bar.cut.style.opacity = grow >= 1 ? "1" : "0";
    });
    const count = `${compactions} compaction${compactions === 1 ? "" : "s"}`;
    const sum = total > 0 ? `${fmt(total)} tokens sent in total` : "Nothing sent yet";
    if (parts.countLine) { parts.totalLine.textContent = sum; parts.countLine.textContent = count; }
    else parts.totalLine.textContent = total > 0 ? `${count} · ${sum}` : sum;

    const label = `Request ${step.n} of ${END}: ${fmt(step.sizeTo)} tokens, ${Math.round((100 * step.sizeTo) / replay.limit)}% of a ${fmt(replay.limit)}-token window.`
      + (step.compacted ? ` The harness compacted first, from ${fmt(step.sizePeak)} tokens.` : "")
      + ` ${step.removedTo.filter(Boolean).length} tool results removed so far.`;
    if (label !== lastLabel) { lastLabel = label; parts.svg.setAttribute("aria-label", label); }
  }

  const clock = createClock(container, { end: END, render, onFrame, onArrive });

  function redraw() {
    draw();
    pool = [];
    clock.refresh();
  }

  redraw();
  if ("ResizeObserver" in window) {
    new ResizeObserver(() => { if (pick() !== layoutName) redraw(); }).observe(container);
  }
  return Object.assign(clock, { steps });
}
