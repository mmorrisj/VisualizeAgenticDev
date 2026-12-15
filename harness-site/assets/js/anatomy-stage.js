/*
  anatomy-stage.js: the walkthrough at the top of "Harness anatomy".

  One persistent SVG: the model in the middle, the six harness parts on a
  ring around it, you on one side and your mailbox on the other. One
  request travels from part to part: along the ring between parts, down a
  spoke to the model and back. The last event takes the harness away.

  Time is in event units: t = k + p means event k + 1 is p of the way
  through. The scene is a pure function of t.
*/

import { COMPONENTS, el, text, createScene, drawModel, drawComponent } from "./scene.js";
import { createClock } from "./stage-clock.js";

// Angles are degrees, 0 = right, clockwise (SVG y points down).
const LAYOUTS = {
  wide: {
    width: 1200, height: 640, cx: 600, cy: 282, r: 208, pill: { w: 150, h: 40 }, model: { w: 176, h: 108 },
    angles: { interface: 180, instructions: 240, context: 300, tools: 0, permissions: 60, memory: 120 },
    you: { x: 150, y: 282, r: 34 }, world: { x: 1050, y: 282, w: 160, h: 84 },
    ring: { x: 600, y: 40 }, card: { x: 600, y: 572 }, bubble: { x: 720, y: 196, anchor: "start" },
  },
  tall: {
    width: 400, height: 660, cx: 200, cy: 300, r: 150, pill: { w: 108, h: 32 }, model: { w: 136, h: 88 },
    angles: { interface: 270, instructions: 330, context: 30, tools: 90, permissions: 150, memory: 210 },
    you: { x: 200, y: 44, r: 26 }, world: { x: 200, y: 556, w: 170, h: 52 },
    ring: { x: 372, y: 304 }, card: { x: 200, y: 618 }, bubble: { x: 200, y: 214, anchor: "middle" },
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const TRAVEL = [0.06, 0.88];
const RING = new Set(COMPONENTS.map((c) => c.id));
const NAME = { you: "you", model: "the model", world: "your mailbox", ...Object.fromEntries(COMPONENTS.map((c) => [c.id, c.label])) };

/** Points along a polyline up to fraction u of its length; the last one is the head. */
function upTo(points, u) {
  const lengths = [];
  let total = 0;
  for (let i = 1; i < points.length; i += 1) {
    const d = Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y);
    lengths.push(d);
    total += d;
  }
  let left = clamp01(u) * total;
  const out = [points[0]];
  for (let i = 0; i < lengths.length; i += 1) {
    if (left >= lengths[i]) { out.push(points[i + 1]); left -= lengths[i]; continue; }
    const f = lengths[i] ? left / lengths[i] : 0;
    out.push({ x: points[i].x + (points[i + 1].x - points[i].x) * f, y: points[i].y + (points[i + 1].y - points[i].y) * f });
    break;
  }
  return out;
}

const toPath = (points) => (points.length > 1 ? `M${points.map((pt) => `${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`).join(" L")}` : "");

export function mountAnatomyStage(container, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const walk = content.walk;
  const events = walk.events;
  const END = events.length;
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

    const onRing = (deg, r = L.r) => {
      const rad = (deg * Math.PI) / 180;
      return { x: L.cx + r * Math.cos(rad), y: L.cy + r * Math.sin(rad) };
    };
    const at = { you: { x: L.you.x, y: L.you.y }, model: { x: L.cx, y: L.cy }, world: { x: L.world.x, y: L.world.y } };
    for (const c of COMPONENTS) at[c.id] = onRing(L.angles[c.id]);

    /** The way from one place to the next: round the ring between parts, straight otherwise. */
    const leg = (a, b) => {
      if (!RING.has(a) || !RING.has(b)) return [at[a], at[b]];
      const from = L.angles[a];
      let delta = ((L.angles[b] - from + 540) % 360) - 180;
      if (delta === -180) delta = 180;
      const n = Math.max(2, Math.round(Math.abs(delta) / 5));
      return Array.from({ length: n + 1 }, (_, i) => onRing(from + (delta * i) / n));
    };
    const routes = events.map((event) => {
      const path = event.path || [];
      let points = [];
      for (let i = 1; i < path.length; i += 1) points = points.concat(leg(path[i - 1], path[i]).slice(points.length ? 1 : 0));
      return points;
    });

    // Everything except the model sits in one group, so the last event can take it away.
    const rest = el("g", { class: "an-rest" }, svg);
    el("circle", { class: "harness-ring", cx: L.cx, cy: L.cy, r: L.r }, rest);
    text(rest, L.ring.x, L.ring.y, "HARNESS", { "text-anchor": wide ? "middle" : "end", class: "stage-kicker" });
    for (const c of COMPONENTS) {
      const p = onRing(L.angles[c.id], L.r - L.pill.h / 2);
      el("line", { class: "spoke", x1: L.cx, y1: L.cy, x2: p.x, y2: p.y }, rest);
    }
    el("line", { class: "link", x1: at.you.x, y1: at.you.y, x2: at.interface.x, y2: at.interface.y }, rest);
    el("line", { class: "link", x1: at.tools.x, y1: at.tools.y, x2: at.world.x, y2: at.world.y }, rest);

    const trails = routes.map(() => el("path", { class: "an-trail" }, rest));

    const nodes = {};
    const you = el("g", { class: "actor" }, rest);
    el("circle", { class: "actor-shape", cx: L.you.x, cy: L.you.y, r: L.you.r }, you);
    text(you, L.you.x, L.you.y + 6, "You", { "text-anchor": "middle", class: "stage-node-label" });
    nodes.you = you;
    const world = el("g", { class: "world" }, rest);
    const W = L.world;
    el("rect", { class: "world-shape", x: W.x - W.w / 2, y: W.y - W.h / 2, width: W.w, height: W.h, rx: 10 }, world);
    text(world, W.x, W.y + 6, walk.world_label, { "text-anchor": "middle", class: "stage-node-label", style: wide ? "" : "font-size:15px" });
    nodes.world = world;
    for (const c of COMPONENTS) {
      nodes[c.id] = drawComponent(rest, { cx: at[c.id].x, cy: at[c.id].y, label: c.label, id: c.id, w: L.pill.w, h: L.pill.h });
    }
    const dots = [0, 1, 2].map(() => el("circle", { class: "an-dot", r: wide ? 7 : 5.5 }, rest));

    nodes.model = drawModel(svg, { cx: L.cx, cy: L.cy, w: L.model.w, h: L.model.h });

    const bubble = el("g", { class: "bubble" }, svg);
    text(bubble, L.bubble.x, L.bubble.y, content.bubble.text, { class: "mono bubble-text", "text-anchor": L.bubble.anchor });

    const title = text(svg, L.card.x, L.card.y, "", { "text-anchor": "middle", class: "stage-kicker" });
    const carry = text(svg, L.card.x, L.card.y + (wide ? 34 : 26), "", { "text-anchor": "middle", class: "an-carry", style: `font-size:${wide ? 24 : 17}px` });

    parts = { svg, rest, routes, trails, nodes, dots, bubble, title, carry };
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the event before it as finished.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const event = events[k];
    const u = ease(span(p, ...TRAVEL));

    // The path so far, and the head of the request on the leg in progress.
    let head = null;
    parts.trails.forEach((trail, i) => {
      const route = parts.routes[i];
      if (i > k || route.length < 2) { trail.setAttribute("d", ""); return; }
      const shown = i < k ? route : upTo(route, u);
      trail.setAttribute("d", toPath(shown));
      trail.classList.toggle("is-current", i === k);
      if (i === k) head = { route, u };
    });
    parts.dots.forEach((dot, j) => {
      const uj = head ? head.u - j * 0.035 : -1;
      const travelling = head && head.u > 0 && head.u < 1 && uj > 0;
      if (!travelling) { dot.style.opacity = "0"; return; }
      const pos = upTo(head.route, uj).pop();
      dot.setAttribute("cx", pos.x);
      dot.setAttribute("cy", pos.y);
      dot.style.opacity = String(1 - j * 0.3);
    });

    // Which part has the request now, and which have had it.
    const arrived = event.alone || u > 0.9;
    const path = event.path || [];
    const now = event.alone ? "model" : arrived ? path[path.length - 1] : path[0];
    const visited = new Set();
    events.forEach((e, i) => {
      if (i > k || !e.path) return;
      (i < k || arrived ? e.path : e.path.slice(0, 1)).forEach((id) => visited.add(id));
    });
    for (const [id, node] of Object.entries(parts.nodes)) {
      node.classList.toggle("is-active", id === now);
      node.classList.toggle("is-visited", visited.has(id));
    }

    // The last event: the harness fades, and the model's request hangs in the air.
    const gone = event.alone ? ease(span(p, 0.1, 0.7)) : 0;
    parts.rest.style.opacity = String(1 - 0.9 * gone);
    parts.bubble.style.opacity = String(event.alone ? ease(span(p, 0.5, 0.9)) : 0);

    if (parts.title.textContent !== event.title.toUpperCase()) parts.title.textContent = event.title.toUpperCase();
    const carrying = event.alone ? event.carry : `${walk.carrying}: ${event.carry}`;
    if (parts.carry.textContent !== carrying) parts.carry.textContent = carrying;

    const label = event.alone
      ? `Step ${k + 1} of ${END}. The model alone: the harness is gone, and the model writes a request that nobody carries out.`
      : `Step ${k + 1} of ${END}: ${event.title}. The request goes from ${path.map((id) => NAME[id]).join(" to ")}, carrying ${event.carry}.`;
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
  return clock;
}
