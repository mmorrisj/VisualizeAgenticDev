/*
  loop-stage.js: the full-screen walkthrough at the top of the agent loop page.

  One persistent SVG, pinned while the page scrolls. The picture is the
  section's idea made literal:
  - the harness owns a ledger, the conversation, which only ever grows;
  - on every request a copy of the WHOLE ledger streams into the model;
  - the model sends back one short reply, which joins the ledger.

  Every ledger item has a fixed slot (items are only appended), so a state
  is just "which items are visible". show(index) therefore restores any
  state exactly. Moving forward plays the events in between, in order.
*/

import { ROLES, el, text, createScene, prefersReducedMotion } from "./scene.js";

const fmt = (n) => n.toLocaleString("en-US");

const STAGE_TEXT = {
  ask: "You ask",
  decide: "The model asks for a tool",
  run: "The harness runs the tool",
  return: "The result joins the conversation",
  answer: "The model answers you",
};

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    you: { x: 112, y: 178, r: 38 },
    world: { x: 112, y: 486, w: 156, h: 76 },
    ledger: { x: 322, w: 212, top: 104, height: 452, gap: 3, pad: 22 },
    model: { cx: 880, cy: 300, s: 216 },
    counter: { x: 1040, y: 150, anchor: "start", size: 60 },
    sky: { x: 1040, base: 540, bw: 20, gap: 8, h: 150, title: 362 },
    labelSize: 13,
  },
  tall: {
    width: 400, height: 560,
    you: { x: 48, y: 48, r: 26 },
    world: { x: 318, y: 506, w: 136, h: 52 },
    ledger: { x: 22, w: 150, top: 124, height: 400, gap: 2, pad: 12 },
    model: { cx: 310, cy: 196, s: 128 },
    counter: { x: 388, y: 40, anchor: "end", size: 34 },
    sky: { x: 246, base: 430, bw: 18, gap: 8, h: 84, title: 322 },
    labelSize: 11,
  },
};

/** Points along a quadratic curve from a to b, bowed by `bow` user units. */
function curve(a, b, bow) {
  const mx = (a.x + b.x) / 2;
  const my = (a.y + b.y) / 2;
  const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
  const cx = mx + (-(b.y - a.y) / len) * bow;
  const cy = my + ((b.x - a.x) / len) * bow;
  return { d: `M${a.x} ${a.y} Q${cx} ${cy} ${b.x} ${b.y}`, c: { x: cx, y: cy } };
}

const onCurve = (a, c, b, t) => ({
  x: (1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * c.x + t * t * b.x,
  y: (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * c.y + t * t * b.y,
});

/**
 * @param {HTMLElement} container
 * @param {ReturnType<import("./loop.js").buildSession>} session
 * @param {object[]} allItems  every item the session ever holds, in order
 */
export function mountLoopStage(container, session, allItems) {
  let layoutName = null;
  let index = 0;
  let generation = 0; // bumped to cancel a sequence that is still playing
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  /* Drawing ---------------------------------------------------------------- */

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");

    const total = allItems.reduce((n, item) => n + item.tokens, 0);
    const scale = (L.ledger.height - L.ledger.gap * (allItems.length - 1)) / total;
    const G = L.ledger;
    const M = L.model;

    // Fixed slots: an item's place never changes once it exists.
    let y = G.top;
    const slots = allItems.map((item) => {
      const h = Math.max(3, item.tokens * scale);
      const slot = { id: item.id, role: item.role, tokens: item.tokens, x: G.x, y, w: G.w, h };
      y += h + G.gap;
      return slot;
    });
    const ledgerBottom = y - G.gap;

    const anchors = {
      you: { x: L.you.x, y: L.you.y },
      world: { x: L.world.x, y: L.world.y },
      model: { x: M.cx, y: M.cy },
      modelIn: { x: M.cx - M.s / 2, y: M.cy - M.s * 0.18 },
      modelOut: { x: M.cx - M.s / 2, y: M.cy + M.s * 0.22 },
      ledgerOut: { x: G.x + G.w + G.pad, y: G.top + 70 },
      ledgerIn: { x: G.x + G.w + G.pad, y: Math.min(ledgerBottom, M.cy + M.s * 0.9) },
      ledgerYou: layoutName === "wide"
        ? { x: G.x - G.pad, y: L.you.y }
        : { x: G.x + 40, y: G.top - G.pad - 14 },
      ledgerWorld: layoutName === "wide"
        ? { x: G.x - G.pad, y: L.world.y }
        : { x: G.x + G.w + G.pad, y: L.world.y },
    };

    // Wires: faint, always drifting in the direction things travel.
    const wires = el("g", { class: "stage-wires" }, svg);
    const wire = (name, a, b, bow) => {
      const c = curve(a, b, bow);
      const path = el("path", { class: `stage-wire wire-${name}`, d: c.d }, wires);
      return { path, a, b, c: c.c };
    };
    const youEdge = layoutName === "wide"
      ? { x: L.you.x + L.you.r, y: L.you.y } : { x: L.you.x + L.you.r, y: L.you.y + 6 };
    const worldEdge = layoutName === "wide"
      ? { x: L.world.x + L.world.w / 2, y: L.world.y } : { x: L.world.x - L.world.w / 2, y: L.world.y };
    const W = {
      ask: wire("ask", youEdge, anchors.ledgerYou, layoutName === "wide" ? 0 : -18),
      request: wire("request", anchors.ledgerOut, anchors.modelIn, layoutName === "wide" ? -46 : -20),
      reply: wire("reply", anchors.modelOut, anchors.ledgerIn, layoutName === "wide" ? -46 : -20),
      run: wire("run", anchors.ledgerWorld, worldEdge, layoutName === "wide" ? 0 : 14),
    };

    // Wire captions, wide only: there is no room for them on a phone.
    if (layoutName === "wide") {
      const cap = (w, label, dy) => {
        const p = onCurve(w.a, w.c, w.b, 0.5);
        text(svg, p.x, p.y + dy, label, { "text-anchor": "middle", class: "stage-caption" });
      };
      cap(W.request, "every request: the whole list", -34);
      cap(W.reply, "one short reply", 40);
    }

    // You.
    const you = el("g", { class: "stage-node stage-you" }, svg);
    el("circle", { class: "stage-you-halo", cx: L.you.x, cy: L.you.y, r: L.you.r + 9 }, you);
    el("circle", { class: "stage-you-shape", cx: L.you.x, cy: L.you.y, r: L.you.r }, you);
    text(you, L.you.x, L.you.y + 6, "You", { "text-anchor": "middle", class: "stage-node-label" });

    // Files and shell: only the harness reaches them.
    const world = el("g", { class: "stage-node stage-world" }, svg);
    const WB = L.world;
    el("rect", { class: "stage-world-shape", x: WB.x - WB.w / 2, y: WB.y - WB.h / 2, width: WB.w, height: WB.h, rx: 12 }, world);
    text(world, WB.x, WB.y + 5, "Files, shell", { "text-anchor": "middle", class: "stage-node-label" });

    // The harness and its ledger.
    const harness = el("g", { class: "stage-node stage-harness" }, svg);
    el("rect", {
      class: "stage-harness-frame",
      x: G.x - G.pad, y: G.top - G.pad - 28, width: G.w + G.pad * 2,
      height: ledgerBottom - G.top + G.pad * 2 + 28, rx: 18,
    }, harness);
    text(harness, G.x, G.top - G.pad + 2, "HARNESS", { class: "stage-kicker" });
    if (layoutName === "wide") {
      text(harness, G.x + G.w, G.top - G.pad + 2, "the conversation", { "text-anchor": "end", class: "stage-caption" });
    }
    el("rect", { class: "stage-ledger-track", x: G.x, y: G.top, width: G.w, height: ledgerBottom - G.top, rx: 4 }, harness);

    const itemsLayer = el("g", { class: "stage-items" }, svg);
    const items = slots.map((slot) => {
      const g = el("g", { class: "stage-item", "data-id": slot.id }, itemsLayer);
      el("rect", { class: `stage-item-bar role-${slot.role}`, x: slot.x, y: slot.y, width: slot.w, height: slot.h, rx: Math.min(4, slot.h / 2) }, g);
      if (slot.h >= L.labelSize + 5) {
        const ty = slot.y + Math.min(slot.h / 2 + L.labelSize * 0.36, L.labelSize + 6);
        text(g, slot.x + 9, ty, ROLES[slot.role].label, { class: "stage-item-label", style: `font-size:${L.labelSize}px` });
        text(g, slot.x + slot.w - 9, ty, fmt(slot.tokens), { class: "stage-item-label mono", "text-anchor": "end", style: `font-size:${L.labelSize}px` });
      }
      return { ...slot, g };
    });

    // The model: sealed, bright, and empty between requests.
    const model = el("g", { class: "stage-node stage-model" }, svg);
    el("rect", { class: "stage-model-glow", x: M.cx - M.s / 2 - 16, y: M.cy - M.s / 2 - 16, width: M.s + 32, height: M.s + 32, rx: 40 }, model);
    el("rect", { class: "stage-model-box", x: M.cx - M.s / 2, y: M.cy - M.s / 2, width: M.s, height: M.s, rx: 28 }, model);
    el("rect", { class: "stage-model-core", x: M.cx - M.s / 2 + 14, y: M.cy - M.s / 2 + 14, width: M.s - 28, height: M.s - 28, rx: 18 }, model);
    text(model, M.cx, M.cy + 2, "Model", { "text-anchor": "middle", class: "stage-model-label", style: `font-size:${M.s * 0.2}px` });
    text(model, M.cx, M.cy + M.s * 0.17, "remembers nothing", { "text-anchor": "middle", class: "stage-caption" });

    // Counter: the size of the request that was just sent.
    const C = L.counter;
    const kicker = text(svg, C.x, C.y - C.size + 4, "", { class: "stage-kicker", "text-anchor": C.anchor });
    const number = text(svg, C.x, C.y + 4, "", { class: "stage-number", "text-anchor": C.anchor, style: `font-size:${C.size}px` });
    const unit = text(svg, C.x, C.y + 28, "tokens in this request", { class: "stage-caption", "text-anchor": C.anchor });

    // Skyline: one bar per request sent, on one scale.
    const S = L.sky;
    text(svg, S.x, S.title, layoutName === "wide" ? "EVERY REQUEST SO FAR" : "REQUESTS SO FAR", { class: "stage-kicker" });
    el("line", { class: "stage-baseline", x1: S.x, y1: S.base, x2: S.x + session.requestCount * (S.bw + S.gap) - S.gap, y2: S.base }, svg);
    const sizes = session.snapshots[session.snapshots.length - 1].requests;
    const bars = sizes.map((size, i) => {
      const h = Math.max(4, (size / session.maxRequest) * S.h);
      const x = S.x + i * (S.bw + S.gap);
      const g = el("g", { class: "stage-bar" }, svg);
      const rect = el("rect", { class: "stage-bar-rect", x, y: S.base - h, width: S.bw, height: h, rx: 3 }, g);
      text(g, x + S.bw / 2, S.base + 16, String(i + 1), { "text-anchor": "middle", class: "stage-tick" });
      return { g, rect };
    });
    const totalLine = text(svg, S.x, S.base + 44, "", { class: "stage-total" });

    const fx = el("g", { class: "stage-fx", "aria-hidden": "true" }, svg);

    parts = { svg, L, items, anchors, W, you, world, harness, model, kicker, number, unit, bars, totalLine, fx };
  }

  /* State -------------------------------------------------------------------- */

  function describe(snap) {
    const r = snap.current;
    const bits = [`${STAGE_TEXT[snap.stage]}.`];
    bits.push(`The conversation holds ${snap.conversation.length} items, ${fmt(snap.conversation.reduce((n, i) => n + i.tokens, 0))} tokens.`);
    bits.push(r.sent ? `Request ${r.number} sent the whole list: ${fmt(r.total)} tokens.` : "No request sent yet.");
    if (snap.requests.length) bits.push(`Total input sent so far: ${fmt(snap.totalInput)} tokens over ${snap.requests.length} requests.`);
    return bits.join(" ");
  }

  function setCounter(snap, value) {
    const r = snap.current;
    parts.kicker.textContent = r.sent ? `REQUEST ${r.number} SENT` : "REQUEST 1, BEING BUILT";
    parts.number.textContent = fmt(value ?? r.total);
  }

  /** Put the scene in the exact state of snapshot `i`, without motion. */
  function apply(i) {
    const snap = session.snapshots[i];
    const present = new Set(snap.conversation.map((item) => item.id));
    for (const item of parts.items) item.g.classList.toggle("is-present", present.has(item.id));
    parts.bars.forEach((bar, n) => bar.g.classList.toggle("is-present", n < snap.requests.length));
    parts.bars.forEach((bar, n) => bar.g.classList.toggle("is-latest", n === snap.requests.length - 1));
    setCounter(snap);
    parts.totalLine.textContent = snap.requests.length
      ? `${fmt(snap.totalInput)} tokens sent in total`
      : "Nothing sent yet";
    const active = {
      ask: ["you"], decide: ["model"], run: ["world", "harness"], return: ["harness"], answer: ["model", "you"],
    }[snap.stage];
    for (const name of ["you", "world", "harness", "model"]) {
      parts[name].classList.toggle("is-active", active.includes(name));
    }
    parts.svg.dataset.stage = snap.stage;
    parts.svg.setAttribute("aria-label", describe(snap));
  }

  /* Motion ---------------------------------------------------------------------- */

  const run = (node, keyframes, options) =>
    node.animate(keyframes, { fill: "both", easing: "cubic-bezier(0.45, 0, 0.2, 1)", ...options }).finished.catch(() => {});

  /** A block travelling along a wire between two boxes ({x, y, w, h}). */
  function fly(role, from, to, via, duration, { fade = false, delay = 0 } = {}) {
    const rect = el("rect", {
      class: `stage-flyer role-${role}`, x: to.x, y: to.y, width: to.w, height: to.h, rx: Math.min(4, to.h / 2),
    }, parts.fx);
    const at = (box) => `translate(${box.x - to.x}px, ${box.y - to.y}px) scale(${box.w / to.w}, ${box.h / to.h})`;
    const mid = {
      x: via.x - (from.w + to.w) / 4, y: via.y - (from.h + to.h) / 4,
      w: (from.w + to.w) / 2, h: (from.h + to.h) / 2,
    };
    return run(rect, [
      { transform: at(from), opacity: 0.95 },
      { transform: at(mid), opacity: 0.95 },
      { transform: at(to), opacity: fade ? 0 : 1 },
    ], { duration, delay }).then(() => rect.remove());
  }

  const dot = (p, s = 10) => ({ x: p.x - s / 2, y: p.y - s / 2, w: s, h: s });

  function pulse(node, duration = 520) {
    return run(node, [
      { transform: "scale(1)" }, { transform: "scale(1.045)" }, { transform: "scale(1)" },
    ], { duration, fill: "none" });
  }

  function countTo(snap, from, duration, alive) {
    const to = snap.current.total;
    const start = performance.now();
    const tick = (now) => {
      if (!alive()) return;
      const t = Math.min(1, (now - start) / duration);
      setCounter(snap, Math.round(from + (to - from) * (1 - Math.pow(1 - t, 3))));
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  /** Play the event that leads to snapshot `i`. Resolves when it lands. */
  async function playEvent(i, speed, alive) {
    const snap = session.snapshots[i];
    const prev = session.snapshots[i - 1];
    const { W, items, anchors, L } = parts;
    const slot = (id) => items.find((item) => item.id === id);
    const added = snap.conversation.length > (prev ? prev.conversation.length : 0)
      ? slot(snap.conversation[snap.conversation.length - 1].id) : null;
    const T = (ms) => ms * speed;
    parts.svg.dataset.stage = snap.stage;

    if (snap.stage === "ask" && added) {
      await fly(added.role, dot(W.ask.a, 14), added, W.ask.c, T(900));
      return;
    }

    if (snap.stage === "decide" || snap.stage === "answer") {
      // The whole list leaves for the model, item by item, top to bottom.
      const sent = snap.current.items.map((item) => slot(item.id));
      const M = L.model;
      const target = { x: M.cx - 8, y: M.cy - 8, w: 16, h: 16 };
      setCounter(snap, prev ? prev.current.total : 0);
      countTo(snap, prev && prev.current.sent ? prev.current.total : 0, T(900), alive);
      const stream = sent.map((s, n) =>
        fly(s.role, s, target, W.request.c, T(820), { fade: true, delay: T(Math.min(n * 70, 560)) }));
      await Promise.all(stream);
      if (!alive()) return;
      const bar = parts.bars[snap.requests.length - 1];
      bar.g.classList.add("is-present");
      parts.bars.forEach((b) => b.g.classList.toggle("is-latest", b === bar));
      await pulse(parts.model, T(460));
      if (!alive()) return;
      if (added) await fly(added.role, dot(W.reply.a, 16), added, W.reply.c, T(760));
      if (snap.stage === "answer" && alive()) {
        added?.g.classList.add("is-present");
        await fly("model", dot(anchors.ledgerYou, 14), dot(W.ask.a, 14), W.ask.c, T(700), { fade: true });
      }
      return;
    }

    if (snap.stage === "run") {
      await fly("tools", dot(W.run.a, 12), dot(W.run.b, 12), W.run.c, T(620), { fade: true });
      if (alive()) await pulse(parts.world, T(380));
      return;
    }

    if (snap.stage === "return" && added) {
      await fly(added.role, dot(W.run.b, 16), added, W.run.c, T(820));
    }
  }

  async function show(next, { animateFrom = null } = {}) {
    const mine = ++generation;
    const alive = () => mine === generation;
    parts.fx.replaceChildren();
    // A sequence cut short by a new step still counts as having happened.
    apply(index);
    const steps = animateFrom === null ? 0 : next - animateFrom;

    if (prefersReducedMotion() || steps < 1 || steps > 6 || typeof parts.svg.animate !== "function") {
      index = next;
      apply(next);
      return;
    }

    index = next;
    const speed = steps > 2 ? 0.5 : 1;
    for (let i = animateFrom + 1; i <= next; i += 1) {
      await playEvent(i, speed, alive);
      if (!alive()) return;
      apply(i);
    }
  }

  draw();
  apply(0);
  if ("ResizeObserver" in window) {
    new ResizeObserver(() => {
      if (pick() === layoutName) return;
      generation += 1;
      draw();
      apply(index);
    }).observe(container);
  }

  return { show, get index() { return index; } };
}
