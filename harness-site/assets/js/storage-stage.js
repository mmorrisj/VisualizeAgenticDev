/*
  storage-stage.js: the walkthrough on "What the harness keeps".

  One persistent SVG with three zones: stores on this machine's disk, the
  context window (this session only), and stores elsewhere on the network.
  Each thing written or sent is a small square that travels from where it
  came from to the store that now holds it. Squares that carry the content
  of the one sensitive file are red, so the eye can follow where it went.

  Time is in event units: t = k + p means event k + 1 is p of the way
  through. The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    zones: { disk: { x: 36, w: 336 }, memory: { x: 432, w: 336 }, network: { x: 828, w: 336 } },
    zoneY: 34, zoneH: 560,
    row: { h: 74, y0: 92, step: 92, pad: 14 },
    context: { x: 452, y: 196, w: 296, h: 236 },
    you: { x: 600, y: 122, r: 26 },
    chip: 13, block: { w: 30, h: 20, perRow: 7, gap: 6 },
    counter: { x: 600, y: 520 },
    sub: true,
  },
  tall: {
    width: 400, height: 580,
    zones: { disk: { x: 6, w: 186 }, network: { x: 208, w: 186 }, memory: { x: 60, w: 280 } },
    zoneY: 20, zoneH: 0,
    row: { h: 40, y0: 44, step: 48, pad: 6 },
    context: { x: 70, y: 352, w: 260, h: 136 },
    you: null,
    chip: 9, block: { w: 24, h: 16, perRow: 8, gap: 5 },
    counter: { x: 200, y: 530 },
    sub: false,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;
const FADE = [0.15, 0.8];

/** The session as a plan: every square that will ever exist, and when. */
export function buildPlan(content) {
  const chips = [];
  const alive = { context: [] };
  for (const store of content.stores) {
    alive[store.id] = [];
    (store.initial || []).forEach((sensitive) => {
      const chip = { store: store.id, sensitive, born: -1, dies: null, slot: alive[store.id].length, from: null };
      chips.push(chip);
      alive[store.id].push(chip);
    });
  }
  let open = true;
  const steps = content.events.map((event, k) => {
    if (event.open) open = true;
    const moves = event.moves || [];
    moves.forEach((move, j) => {
      const n = moves.length;
      const a = 0.06 + (0.84 * j) / n;
      const chip = {
        store: move.to, sensitive: Boolean(move.sensitive), born: k, dies: null, slot: alive[move.to].length,
        from: move.from, window: [a, Math.min(a + 0.5, 0.06 + (0.84 * (j + 1)) / n)],
      };
      chips.push(chip);
      alive[move.to].push(chip);
    });
    const kill = (id) => { alive[id].forEach((chip) => { chip.dies = k; }); alive[id] = []; };
    if (event.compact) {
      kill("context");
      const chip = { store: "context", sensitive: false, born: k, dies: null, slot: 0, from: null, window: [0.6, 0.95], summary: true };
      chips.push(chip);
      alive.context.push(chip);
    }
    if (event.close) { kill("context"); open = false; }
    (event.clears || []).forEach(kill);
    const touched = new Set(moves.flatMap((m) => [m.from, m.to]));
    return { open, highlight: Boolean(event.highlight), touched };
  });
  return { chips, steps };
}

/** Is this square in place at time (k, p)? Returns 0..1 presence. */
function presence(chip, k, p) {
  if (chip.born > k) return 0;
  if (chip.dies !== null && chip.dies < k) return 0;
  let shown = 1;
  if (chip.born === k && chip.window) shown = p >= chip.window[1] ? 1 : 0;
  if (chip.dies === k) shown = Math.min(shown, 1 - span(p, ...FADE));
  return shown;
}

/** Stores (and the context) that hold the file's content at time (k, p). The source file is not counted. */
export function holders(plan, k, p) {
  const held = new Set();
  for (const chip of plan.chips) {
    if (chip.sensitive && chip.store !== "files" && presence(chip, k, p) >= 1) held.add(chip.store);
  }
  return held;
}

function along(points, u) {
  let total = 0;
  const lengths = [];
  for (let i = 1; i < points.length; i += 1) {
    const d = Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y);
    lengths.push(d);
    total += d;
  }
  let left = u * total;
  for (let i = 0; i < lengths.length; i += 1) {
    if (left <= lengths[i] || i === lengths.length - 1) {
      const f = lengths[i] ? Math.min(1, left / lengths[i]) : 1;
      return { x: lerp(points[i].x, points[i + 1].x, f), y: lerp(points[i].y, points[i + 1].y, f) };
    }
    left -= lengths[i];
  }
  return points[points.length - 1];
}

const curve = (a, c, b) => Array.from({ length: 17 }, (_, i) => {
  const t = i / 16;
  return {
    x: (1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * c.x + t * t * b.x,
    y: (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * c.y + t * t * b.y,
  };
});

export function mountStorageStage(container, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(content);
  const END = plan.steps.length;
  const label = Object.fromEntries([...content.stores.map((s) => [s.id, s.label]), ["context", content.context.label]]);
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const wide = layoutName === "wide";
    const C = L.context;

    // Zones: where a thing lives decides how long it lasts.
    for (const zone of content.zones) {
      const Z = L.zones[zone.id];
      if (wide) el("rect", { class: "st-zone", x: Z.x, y: L.zoneY, width: Z.w, height: L.zoneH, rx: 18 }, svg);
      const ty = zone.id === "memory" && !wide ? C.y - 12 : L.zoneY + (wide ? 26 : 12);
      text(svg, Z.x + (wide ? 16 : zone.id === "memory" ? 10 : 2), ty, zone.label.toUpperCase(), { class: "stage-kicker" });
      if (wide) text(svg, Z.x + 16, L.zoneY + 44, zone.note, { class: "stage-caption" });
    }

    const wires = el("g", { class: "stage-wires" }, svg);

    // The context window, and you.
    const context = el("g", { class: "st-context" }, svg);
    el("rect", { class: "st-context-shape", x: C.x, y: C.y, width: C.w, height: C.h, rx: 16 }, context);
    text(context, C.x + 16, C.y + (wide ? 30 : 22), content.context.label, { class: "stage-node-label", style: wide ? "" : "font-size:14px" });
    if (wide) text(context, C.x + 16, C.y + 50, content.context.note, { class: "stage-caption" });
    const closed = text(context, C.x + C.w / 2, C.y + C.h / 2 + 14, "session closed: nothing here", { "text-anchor": "middle", class: "stage-caption" });
    const side = {
      disk: wide ? { x: C.x, y: C.y + C.h / 2 } : { x: 200, y: C.y },
      network: wide ? { x: C.x + C.w, y: C.y + C.h / 2 } : { x: 200, y: C.y },
      you: { x: C.x + C.w / 2, y: C.y },
    };
    let youAt = { x: C.x + C.w / 2, y: C.y - 26 };
    if (L.you) {
      const g = el("g", { class: "stage-node actor" }, svg);
      el("circle", { class: "st-you", cx: L.you.x, cy: L.you.y, r: L.you.r }, g);
      text(g, L.you.x, L.you.y + 5, "You", { "text-anchor": "middle", class: "stage-node-label", style: "font-size:15px" });
      youAt = { x: L.you.x, y: L.you.y + L.you.r };
      el("path", { class: "stage-wire", d: `M${youAt.x} ${youAt.y} L${side.you.x} ${side.you.y}` }, wires);
    }

    // Stores, each wired to the context.
    const counts = {};
    const stores = {};
    for (const store of content.stores) {
      const Z = L.zones[store.zone];
      const i = counts[store.zone] = (counts[store.zone] ?? -1) + 1;
      const x = Z.x + L.row.pad;
      const w = Z.w - L.row.pad * 2;
      const y = L.row.y0 + i * L.row.step;
      const g = el("g", { class: "st-store" }, svg);
      el("rect", { class: "st-store-shape", x, y, width: w, height: L.row.h, rx: 12 }, g);
      text(g, x + (wide ? 14 : 8), y + (wide ? 28 : 17), wide ? store.label : store.short, { class: "stage-node-label", style: wide ? "" : "font-size:12.5px" });
      if (wide) text(g, x + 14, y + 50, store.kept, { class: "stage-caption" });
      const edge = { x: store.zone === "disk" ? x + w : x, y: y + L.row.h / 2 };
      const to = side[store.zone];
      const route = wide ? curve(edge, { x: (edge.x + to.x) / 2, y: edge.y }, to) : [edge, { x: 200, y: edge.y }, to];
      const wire = el("path", { class: "stage-wire", d: `M${route.map((pt) => `${pt.x} ${pt.y}`).join(" L")}` }, wires);
      const slot = (n) => (wide
        ? { x: x + w - 14 - L.chip - n * (L.chip + 4), y: y + 14 }
        : { x: x + 8 + n * (L.chip + 3), y: y + L.row.h - L.chip - 6 });
      stores[store.id] = { g, wire, edge, route, slot, zone: store.zone };
    }

    // Every square, drawn once and moved by render().
    const B = L.block;
    const blockSlot = (n) => ({
      x: C.x + 16 + (n % B.perRow) * (B.w + B.gap),
      y: C.y + (wide ? 68 : 34) + Math.floor(n / B.perRow) * (B.h + B.gap),
    });
    const layer = el("g", {}, svg);
    const chips = plan.chips.map((chip) => {
      const inContext = chip.store === "context";
      const size = inContext ? { w: B.w, h: B.h } : { w: L.chip, h: L.chip };
      const at = inContext ? blockSlot(chip.slot) : stores[chip.store].slot(chip.slot);
      const node = el("rect", {
        class: `st-chip${chip.sensitive ? " is-sensitive" : ""}${chip.summary ? " is-summary" : ""}`,
        x: at.x, y: at.y, width: size.w, height: size.h, rx: 3,
      }, layer);
      // Where it travels from: a store's edge, you, or the side of the context facing its store.
      let route = null;
      const centre = { x: at.x + size.w / 2, y: at.y + size.h / 2 };
      if (chip.from === "you") route = [youAt, side.you, centre];
      else if (chip.from === "context") route = [...stores[chip.store].route].reverse().concat([centre]);
      else if (chip.from) route = stores[chip.from].route.concat([centre]);
      return { node, at, size, route };
    });

    const N = L.counter;
    text(svg, N.x, N.y, content.counter, { "text-anchor": "middle", class: "stage-caption" });
    const number = text(svg, N.x, N.y + (wide ? 50 : 34), "0", { "text-anchor": "middle", class: "stage-number st-count", style: `font-size:${wide ? 46 : 30}px` });

    parts = { svg, L, stores, context, closed, chips, number };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the event before it as finished.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const step = plan.steps[k];
    const before = k ? plan.steps[k - 1] : { open: true };

    plan.chips.forEach((chip, i) => {
      const view = parts.chips[i];
      let opacity = chip.born < k ? 1 : chip.born > k ? 0 : 1;
      let x = view.at.x;
      let y = view.at.y;
      if (chip.born === k && chip.window) {
        const u = span(p, ...chip.window);
        if (view.route) {
          opacity = u <= 0 ? 0 : 1;
          const pos = along(view.route, ease(u));
          x = pos.x - view.size.w / 2;
          y = pos.y - view.size.h / 2;
        } else {
          opacity = u;
        }
      }
      if (chip.dies !== null && chip.dies < k) opacity = 0;
      if (chip.dies === k) opacity = Math.min(opacity, 1 - span(p, ...FADE));
      view.node.setAttribute("x", x);
      view.node.setAttribute("y", y);
      view.node.style.opacity = String(opacity);
    });

    const held = holders(plan, k, p);
    for (const [id, store] of Object.entries(parts.stores)) {
      store.g.classList.toggle("has-sensitive", held.has(id) || id === "files");
      store.g.classList.toggle("is-hot", step.highlight && p > 0.15 && held.has(id));
      store.g.classList.toggle("is-active", step.touched.has(id) && p < 1);
      store.wire.classList.toggle("is-live", step.touched.has(id) && p < 1);
    }
    // The session is open until the fade of a closing event finishes, and from the start of an opening one.
    const open = step.open || (before.open && p < FADE[1]);
    parts.context.classList.toggle("is-off", !open);
    parts.context.classList.toggle("has-sensitive", held.has("context"));
    parts.context.classList.toggle("is-hot", step.highlight && p > 0.15 && held.has("context"));
    parts.closed.style.opacity = open ? "0" : "1";
    parts.number.textContent = String(held.size);
    parts.number.classList.toggle("is-hot", held.size > 0);

    const names = [...held].map((id) => label[id]).join(", ");
    const text_ = `Event ${k + 1} of ${END}. ${held.size ? `The file's content is held in ${held.size} place${held.size === 1 ? "" : "s"}: ${names}.` : "No copy of the file's content has been made yet."} ${step.open ? "The session is open." : "The session is closed and the context is empty."}`;
    if (text_ !== lastLabel) { lastLabel = text_; parts.svg.setAttribute("aria-label", text_); }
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
