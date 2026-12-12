/*
  loop-stage.js: the full-screen walkthrough at the top of the agent loop page.

  One persistent SVG, pinned while the page scrolls. The picture is the
  section's idea made literal:
  - the harness owns a ledger, the conversation, which only ever grows;
  - on every request a copy of the WHOLE ledger streams into the model;
  - the model sends back one short reply, which joins the ledger.

  Every ledger item has a fixed slot (items are only appended), and the whole
  scene is a function of one time value, so it can be scrubbed by scrolling:
  see "Time" below.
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
export function mountLoopStage(container, session, allItems, { onFrame = () => {}, onArrive = () => {}, worldLabel = "Files, shell" } = {}) {
  let layoutName = null;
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

    // The outside world (mailbox, files, shell): only the harness reaches it.
    const world = el("g", { class: "stage-node stage-world" }, svg);
    const WB = L.world;
    el("rect", { class: "stage-world-shape", x: WB.x - WB.w / 2, y: WB.y - WB.h / 2, width: WB.w, height: WB.h, rx: 12 }, world);
    text(world, WB.x, WB.y + 5, worldLabel, { "text-anchor": "middle", class: "stage-node-label" });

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
    // A gradient, not a blur filter: it costs nothing to repaint each frame.
    const glowId = `${svg.dataset.hatch}-glow`;
    const grad = el("radialGradient", { id: glowId }, svg.querySelector("defs"));
    el("stop", { offset: "45%", class: "stage-glow-stop", "stop-opacity": 1 }, grad);
    el("stop", { offset: "100%", class: "stage-glow-stop", "stop-opacity": 0 }, grad);
    el("circle", { class: "stage-model-glow", cx: M.cx, cy: M.cy, r: M.s * 0.95, fill: `url(#${glowId})` }, model);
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

    parts = {
      svg, L, items, anchors, W, you, world, harness, model, kicker, number, unit, bars, totalLine, fx,
      modelCore: model.querySelector(".stage-model-core"), modelGlow: model.querySelector(".stage-model-glow"),
    };
  }

  /* Time ---------------------------------------------------------------------- */

  /*
    The scene is a pure function of one number, t, in "event units":
    t = k + p means event k is p of the way through, and every event before
    it has fully happened. Scrolling moves a target; the shown t chases it at
    a watchable pace, so the picture is always in motion while you move and
    any position can be reached from any other.
  */

  const events = session.snapshots;
  const END = events.length;
  const clamp01 = (v) => Math.min(1, Math.max(0, v));
  const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
  const span = (p, a, b) => clamp01((p - a) / (b - a));
  const rnd = (n) => { const x = Math.sin(n * 12.9898) * 43758.5453; return x - Math.floor(x); };
  const STREAM_END = 0.62; // share of a request event spent sending
  const TRAVEL = 0.3;      // how long one token dot is in flight

  /** For each event, what it adds and (for requests) the dots it sends. */
  let plan = [];
  function buildPlan() {
    const { items, L, anchors } = parts;
    const slot = (id) => items.find((item) => item.id === id);
    const M = L.model;
    plan = events.map((snap, k) => {
      const before = k ? events[k - 1].conversation.length : 0;
      const added = snap.conversation.length > before
        ? slot(snap.conversation[snap.conversation.length - 1].id) : null;
      const entry = { stage: snap.stage, added, dots: [] };
      if (snap.stage === "decide" || snap.stage === "answer") {
        const sent = snap.current.items.map((item) => slot(item.id));
        const perDot = Math.max(4, snap.current.total / 200);
        let n = 0;
        const count = sent.reduce((sum, s) => sum + Math.max(1, Math.round(s.tokens / perDot)), 0);
        for (const s of sent) {
          const mine = Math.max(1, Math.round(s.tokens / perDot));
          for (let j = 0; j < mine; j += 1) {
            const seed = k * 1000 + n;
            const sy = s.y + ((j + 0.5) / mine) * s.h;
            const spread = (rnd(seed) - 0.5) * M.s * 0.5;
            entry.dots.push({
              role: s.role,
              start: (n / count) * (STREAM_END - TRAVEL) + rnd(seed + 7) * 0.02,
              p0: { x: s.x + s.w, y: sy },
              p1: { x: s.x + s.w + (anchors.modelIn.x - s.x - s.w) * 0.45, y: sy },
              p2: { x: anchors.modelIn.x - (anchors.modelIn.x - s.x - s.w) * 0.4, y: M.cy + spread },
              p3: { x: M.cx - M.s * 0.12, y: M.cy + spread * 0.25 },
              r: 2.6 + rnd(seed + 3) * 2.4,
            });
            n += 1;
          }
        }
      }
      if (snap.stage === "run") {
        const w = parts.W.run;
        for (let j = 0; j < 9; j += 1) {
          entry.dots.push({ role: "tools", start: j * 0.07, quad: w, wobble: (rnd(k * 50 + j) - 0.5) * 10, r: 3 });
        }
      }
      return entry;
    });
  }

  const cubic = (d, u) => {
    const v = 1 - u;
    return {
      x: v * v * v * d.p0.x + 3 * v * v * u * d.p1.x + 3 * v * u * u * d.p2.x + u * u * u * d.p3.x,
      y: v * v * v * d.p0.y + 3 * v * v * u * d.p1.y + 3 * v * u * u * d.p2.y + u * u * u * d.p3.y,
    };
  };

  /* Rendering ------------------------------------------------------------------- */

  let pool = [];
  function dotAt(n) {
    if (!pool[n]) pool[n] = el("circle", { class: "stage-dot" }, parts.fx);
    return pool[n];
  }

  function placeItem(item, box, landed) {
    const key = landed ? "landed" : `${box.x.toFixed(1)},${box.y.toFixed(1)},${box.w.toFixed(1)},${box.h.toFixed(1)}`;
    if (item.key === key) return;
    item.key = key;
    item.g.classList.toggle("is-present", true);
    item.g.classList.toggle("is-flying", !landed);
    const r = item.g.firstChild;
    r.setAttribute("x", box.x); r.setAttribute("y", box.y);
    r.setAttribute("width", box.w); r.setAttribute("height", box.h);
    r.setAttribute("rx", Math.min(4, box.h / 2));
  }

  function hideItem(item) {
    if (item.key === "hidden") return;
    item.key = "hidden";
    item.g.classList.remove("is-present", "is-flying");
  }

  /** Where an item is, `u` of the way from a point to its slot along a wire. */
  function flight(item, from, via, u) {
    const e = ease(u);
    const to = { x: item.x + item.w / 2, y: item.y + item.h / 2 };
    const c = onCurve(from, via, to, e);
    const w = 16 + (item.w - 16) * e;
    const h = 16 + (item.h - 16) * e;
    return { x: c.x - w / 2, y: c.y - h / 2, w, h };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the event before it as finished, not
    // the next one as about to start.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const snap = events[k];
    const step = plan[k];
    const { items, W, L, anchors } = parts;

    // Ledger: everything added before event k is in place.
    const settled = new Set(snap.conversation.map((i) => i.id));
    if (step.added) settled.delete(step.added.id);
    for (const item of items) {
      if (settled.has(item.id)) { placeItem(item, item, true); continue; }
      if (item !== step.added) { hideItem(item); continue; }
      let u = 0;
      let from = null;
      let via = null;
      if (step.stage === "ask") { u = span(p, 0.08, 0.9); from = W.ask.a; via = W.ask.c; }
      else if (step.stage === "return") { u = span(p, 0.05, 0.92); from = W.run.b; via = W.run.c; }
      else { u = span(p, STREAM_END + 0.08, 1); from = W.reply.a; via = W.reply.c; }
      if (u <= 0) hideItem(item);
      else if (u >= 1) placeItem(item, item, true);
      else placeItem(item, flight(item, from, via, u), false);
    }

    // Token dots in flight.
    let used = 0;
    let arrived = 0;
    for (const d of step.dots) {
      const u = (p - d.start) / TRAVEL;
      if (u >= 1) { arrived += 1; continue; }
      if (u <= 0) continue;
      let pos;
      if (d.quad) {
        pos = onCurve(d.quad.a, d.quad.c, d.quad.b, ease(u));
        pos.y += Math.sin(u * Math.PI) * d.wobble;
      } else {
        pos = cubic(d, ease(u));
      }
      const node = dotAt(used);
      used += 1;
      node.setAttribute("class", `stage-dot role-${d.role}`);
      node.setAttribute("cx", pos.x);
      node.setAttribute("cy", pos.y);
      node.setAttribute("r", d.r * (u > 0.8 ? 1 - (u - 0.8) * 3.5 : 1));
      node.style.opacity = String(Math.min(1, u * 6));
    }
    for (let n = used; n < pool.length; n += 1) pool[n].style.opacity = "0";

    // Counter and skyline.
    const isRequest = step.stage === "decide" || step.stage === "answer";
    const sentCount = snap.requests.length;
    if (isRequest) {
      const share = step.dots.length ? arrived / step.dots.length : 1;
      parts.kicker.textContent = share < 1 ? `SENDING REQUEST ${sentCount}` : `REQUEST ${sentCount} SENT`;
      parts.number.textContent = fmt(Math.round(snap.current.total * share));
    } else if (snap.current.sent) {
      parts.kicker.textContent = `REQUEST ${snap.current.number} SENT`;
      parts.number.textContent = fmt(snap.current.total);
    } else {
      parts.kicker.textContent = "REQUEST 1, BEING BUILT";
      const built = k === 0 && step.added ? snap.current.total - step.added.tokens * (1 - span(p, 0.08, 0.9)) : snap.current.total;
      parts.number.textContent = fmt(Math.round(built));
    }

    let total = 0;
    parts.bars.forEach((bar, n) => {
      const size = events[END - 1].requests[n];
      let grow = n < sentCount ? 1 : 0;
      if (isRequest && n === sentCount - 1) grow = step.dots.length ? arrived / step.dots.length : 1;
      total += size * grow;
      bar.rect.style.transform = `scaleY(${Math.max(0.04, grow)})`;
      bar.g.style.opacity = String(0.16 + 0.84 * Math.min(1, grow * 4));
      bar.rect.classList.toggle("is-latest", n === sentCount - 1 && grow > 0);
    });
    parts.totalLine.textContent = total > 0 ? `${fmt(Math.round(total))} tokens sent in total` : "Nothing sent yet";

    // The model brightens as a request pours in, and peaks while it replies.
    const heat = isRequest ? Math.max(span(p, 0.1, STREAM_END) * 0.7, 1 - Math.abs(p - (STREAM_END + 0.06)) * 6) : 0;
    parts.modelCore.style.opacity = String(0.16 + 0.34 * clamp01(heat));
    parts.modelGlow.style.opacity = String(0.1 + 0.4 * clamp01(heat));
    const worldHeat = step.stage === "run" ? span(p, 0.3, 0.9) : step.stage === "return" ? 1 - span(p, 0, 0.5) : 0;
    parts.world.classList.toggle("is-active", worldHeat > 0.3);
    parts.you.classList.toggle("is-active", step.stage === "ask" || (step.stage === "answer" && p > 0.9));
    parts.harness.classList.toggle("is-active", step.stage === "run" || step.stage === "return");
    parts.svg.dataset.stage = step.stage;

    const label = describe(snap);
    if (label !== lastLabel) { lastLabel = label; parts.svg.setAttribute("aria-label", label); }
  }

  function describe(snap) {
    const r = snap.current;
    const bits = [`${STAGE_TEXT[snap.stage]}.`];
    bits.push(`The conversation holds ${snap.conversation.length} items, ${fmt(snap.conversation.reduce((n, i) => n + i.tokens, 0))} tokens.`);
    bits.push(r.sent ? `Request ${r.number} sent the whole list: ${fmt(r.total)} tokens.` : "No request sent yet.");
    if (snap.requests.length) bits.push(`Total input sent so far: ${fmt(snap.totalInput)} tokens over ${snap.requests.length} requests.`);
    return bits.join(" ");
  }

  /* Clock ------------------------------------------------------------------------ */

  let shown = 0;
  let target = 0;
  let visible = false;
  let frame = 0;
  let last = 0;

  function tick(now) {
    frame = 0;
    const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
    last = now;
    const gap = target - shown;
    if (Math.abs(gap) < 0.0005) { shown = target; render(shown); onFrame(shown); onArrive(shown); return; }
    // Forward at a pace you can watch; faster only when far behind. Back is quick.
    const speed = gap > 0 ? (pace || Math.max(0.7, gap * 1.0)) : Math.max(2.5, -gap * 4);
    shown += Math.sign(gap) * Math.min(Math.abs(gap), speed * dt);
    render(shown);
    onFrame(shown);
    if (visible) frame = requestAnimationFrame(tick);
  }

  function wake() {
    if (frame || !visible) return;
    last = performance.now();
    frame = requestAnimationFrame(tick);
  }

  let motion = !prefersReducedMotion();
  let pace = 0; // events per second while playing; 0 means "catch up"
  function setTarget(t, { rate = 0 } = {}) {
    target = Math.min(END, Math.max(0, t));
    pace = rate;
    if (!motion) { shown = target; render(shown); onFrame(shown); return; }
    if (Math.abs(target - shown) < 0.0005) { onArrive(shown); return; }
    wake();
  }
  function allowMotion(on) { motion = on; }

  function snapTo(t) {
    target = shown = Math.min(END, Math.max(0, t));
    render(shown);
    onFrame(shown);
  }

  function redraw() {
    draw();
    pool = [];
    buildPlan();
    for (const item of parts.items) item.key = "";
    render(shown);
  }

  redraw();
  if ("ResizeObserver" in window) {
    new ResizeObserver(() => { if (pick() !== layoutName) redraw(); }).observe(container);
  }
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) wake(); }, { threshold: 0.25 })
      .observe(container);
  } else {
    visible = true;
  }

  return { setTarget, snapTo, allowMotion, end: END, get t() { return shown; }, get moving() { return Math.abs(target - shown) > 0.001; } };
}
