/*
  flow-stage.js: the diagram on "Flow simulations".

  One persistent SVG for one trace (see flow-model.js). Every node of the
  flow is on screen from the start, dashed until something reaches it. A
  dot carries the request, or the file's contents, from node to node; the
  line it travelled stays inked. A node that stops the request, or a
  destination whose traffic is denied, turns red and says so in words.
  Nodes bound to a setting are buttons: pressing one changes that setting.

  Time is in step units: t = k + p means trace event k + 1 is p of the way
  through. The scene is a pure function of t.
*/

import { el, text, createScene, setSceneInteractive } from "./scene.js";
import { createClock } from "./stage-clock.js";

/** Trace events that stop a request at the node they reach. */
export const STOPS = new Set(["hook_block", "deny_block", "declined", "sandbox_block"]);

const WIDE = { width: 1020, height: 410, w: 166, h: 56, label: 15, state: 10.5, status: 12 };
const TALL = { width: 400, height: 410, w: 168, h: 44, label: 13, state: 9.5, status: 10.5 };

/** Phone positions: two columns, or a fan around the context for the data flow. */
const TALL_AT = {
  permissions: {
    request: [104, 34], hook: [104, 118], deny: [104, 202], ask: [104, 286], allow: [104, 370],
    approval: [296, 344], execution: [296, 236], result: [296, 136], return: [296, 34],
  },
  verification: {
    baseline: [104, 40], red: [104, 144], edit: [104, 248], green: [104, 352],
    diff: [296, 352], mutation: [296, 248], verdict: [296, 144], return: [296, 40],
  },
  network: {
    endpoint: [66, 34], files: [200, 34], gateway: [66, 124], public: [334, 124], context: [200, 208],
    transcript: [66, 300], telemetry: [200, 340], usage: [334, 300],
  },
};

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const span = (p, a, b) => clamp01((p - a) / (b - a));
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);

/** When, within its step, an event's node counts as reached. */
const TRAVEL = [0.08, 0.7];
const arrival = (step) => (step.from ? TRAVEL[1] : 0.3);

/**
 * The trace as steps: where each event's dot starts, if it travels at all.
 * @param {object} flow   one entry of flows.json "flows"
 * @param {Array} trace   from buildTrace(flow.id, settings)
 */
export function buildPlan(flow, trace) {
  return trace.map((event, i) => {
    const source = i === 0 ? null : flow.id === "network" ? event.from : trace[i - 1].node;
    const travels = source && source !== event.node && !event.disabled;
    return {
      ...event,
      from: travels ? source : null,
      stopped: Boolean(event.blocked) || STOPS.has(event.key),
    };
  });
}

/**
 * @param {HTMLElement} container
 * @param {object} flow      one entry of flows.json "flows"
 * @param {object} ui        flows.json "ui"
 * @param {Array} trace      from buildTrace(flow.id, settings)
 * @param {object} settings  the setup the trace was built from
 * @param {{onToggle: Function, onFrame: Function, onArrive: Function}} callbacks
 */
export function mountFlowStage(container, flow, ui, trace, settings, { onToggle = () => {}, onFrame = () => {}, onArrive = () => {} } = {}) {
  const plan = buildPlan(flow, trace);
  const END = plan.length;
  let layoutName = null;
  let parts = null;
  let lastLabel = "";

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function stateLabel(binding) {
    const control = flow.defaults.find((c) => c.id === binding);
    return flow.control_states[binding]?.[String(settings[binding])]
      || control.options.find((o) => o.value === settings[binding]).label;
  }

  function draw() {
    layoutName = pick();
    const tall = layoutName === "tall";
    const L = tall ? TALL : WIDE;
    const narrow = tall && flow.id === "network";
    const w = narrow ? 124 : L.w;
    const svg = createScene(container, { width: L.width, height: L.height, label: flow.label });
    svg.classList.add("stage-svg", "fl-svg");
    setSceneInteractive(svg);

    const at = Object.fromEntries(flow.nodes.map((n) => {
      const [x, y] = tall ? TALL_AT[flow.id][n.id] : [n.x, n.y - 20];
      return [n.id, { x, y }];
    }));

    const marker = `fl-arrow-${svg.dataset.hatch}`;
    const head = el("marker", { id: marker, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 6, markerHeight: 6, orient: "auto" }, svg.querySelector("defs"));
    el("path", { d: "M 0 0 L 10 5 L 0 10 z", class: "fl-arrow" }, head);

    const edgeLayer = el("g", { "aria-hidden": "true" }, svg);
    const nodeLayer = el("g", {}, svg);
    const dotLayer = el("g", { "aria-hidden": "true" }, svg);

    // One line per travelling step. The same pair of nodes shares its track.
    const tracks = new Set();
    const edges = plan.map((step) => {
      if (!step.from) return null;
      const a = at[step.from];
      const b = at[step.node];
      const across = Math.abs(b.x - a.x) > Math.abs(b.y - a.y);
      const dx = across ? Math.sign(b.x - a.x) * (w / 2 + 2) : 0;
      const dy = across ? 0 : Math.sign(b.y - a.y) * (L.h / 2 + 2);
      const x1 = a.x + dx, y1 = a.y + dy, x2 = b.x - dx, y2 = b.y - dy;
      const d = across
        ? `M ${x1} ${y1} C ${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}`
        : `M ${x1} ${y1} C ${x1} ${(y1 + y2) / 2}, ${x2} ${(y1 + y2) / 2}, ${x2} ${y2}`;
      const pair = `${step.from}>${step.node}`;
      if (!tracks.has(pair)) {
        tracks.add(pair);
        el("path", { d, class: "fl-track", "marker-end": `url(#${marker})` }, edgeLayer);
      }
      const ink = el("path", { d, class: `fl-ink${step.stopped ? " is-stopped" : ""}`, pathLength: 1 }, edgeLayer);
      ink.style.strokeDasharray = "1";
      const measure = el("path", { d, fill: "none", stroke: "none" }, edgeLayer);
      const dot = el("g", { class: `fl-dot${step.stopped ? " is-stopped" : ""}` }, dotLayer);
      el("circle", { r: tall ? 8 : 10, class: "fl-dot-halo" }, dot);
      el("circle", { r: tall ? 3.6 : 4.5, class: "fl-dot-core" }, dot);
      return { ink, dot, measure, length: measure.getTotalLength() };
    });

    const nodes = new Map(flow.nodes.map((node) => {
      const { x, y } = at[node.id];
      const binding = flow.bindings[node.id];
      const g = el("g", { class: `fl-node${node.kind === "model" ? " is-model" : ""}`, "data-node": node.id }, nodeLayer);
      el("rect", { x: x - w / 2, y: y - L.h / 2, width: w, height: L.h, rx: node.kind === "model" ? 10 : L.h / 2, class: "fl-shape" }, g);
      text(g, x, y + (binding ? -3 : L.label * 0.35), node.label, { "text-anchor": "middle", class: "fl-label", style: `font-size:${narrow ? 11.5 : L.label}px` });
      if (binding) {
        const control = flow.defaults.find((c) => c.id === binding);
        const state = stateLabel(binding);
        text(g, x, y + L.h / 2 - (tall ? 9 : 12), state, { "text-anchor": "middle", class: "fl-state", style: `font-size:${narrow ? 8.5 : L.state}px` });
        g.classList.add("is-operable");
        g.dataset.control = binding;
        g.setAttribute("role", "button");
        g.setAttribute("tabindex", "0");
        g.setAttribute("aria-label", `${node.label}. ${control.label}: ${state}. ${ui.live.toggle}`);
        if (!control.options) g.setAttribute("aria-pressed", String(settings[binding]));
        const toggle = () => {
          const values = control.options?.map((o) => o.value);
          onToggle(binding, values ? values[(values.indexOf(settings[binding]) + 1) % values.length] : !settings[binding]);
        };
        g.addEventListener("click", toggle);
        g.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") { event.preventDefault(); toggle(); }
        });
      }
      const status = text(nodeLayer, x, y + L.h / 2 + L.status + 3, "", { "text-anchor": "middle", class: "fl-status", style: `font-size:${L.status}px` });
      return [node.id, { g, status }];
    }));

    parts = { svg, edges, nodes };
  }

  /** The words under a node once an event has reached it. */
  function statusFor(step) {
    if (step.node === "public") return ui.status[step.disabled ? "disabled" : step.blocked ? "blocked" : "sent"];
    if (step.retain) return ui.status.retained;
    if (step.stopped) return ui.status.stopped;
    return "";
  }

  function render(t) {
    const { svg, edges, nodes } = parts;

    edges.forEach((edge, i) => {
      if (!edge) return;
      const f = ease(span(t - i, TRAVEL[0], TRAVEL[1]));
      edge.ink.style.strokeDashoffset = String(1 - f);
      edge.ink.style.opacity = f > 0 ? "1" : "0";
      const moving = f > 0 && f < 1;
      edge.dot.style.opacity = moving ? String(Math.min(1, f * 10, (1 - f) * 10)) : "0";
      if (moving) {
        const point = edge.measure.getPointAtLength(edge.length * f);
        edge.dot.setAttribute("transform", `translate(${point.x} ${point.y})`);
      }
    });

    // A node shows the latest event that has reached it.
    const reached = new Map();
    let latest = -1;
    plan.forEach((step, i) => {
      if (t >= i + arrival(step) - 0.0005) { reached.set(step.node, step); latest = i; }
    });
    for (const [id, node] of nodes) {
      const step = reached.get(id);
      node.g.classList.toggle("is-pending", !step);
      node.g.classList.toggle("is-active", Boolean(step) && plan[latest] === step);
      node.g.classList.toggle("is-stopped", Boolean(step?.stopped));
      node.g.classList.toggle("is-retained", Boolean(step?.retain));
      const words = step ? statusFor(step) : "";
      if (node.status.textContent !== words) node.status.textContent = words;
    }

    const label = `${flow.label}. ${flow.messages[plan[Math.max(0, latest)].key].title}`;
    if (label !== lastLabel) { lastLabel = label; svg.setAttribute("aria-label", label); }
  }

  const clock = createClock(container, { end: END, render, onFrame, onArrive });

  function redraw() {
    draw();
    lastLabel = "";
    clock.refresh();
  }

  redraw();
  let resize = null;
  if ("ResizeObserver" in window) {
    resize = new ResizeObserver(() => { if (pick() !== layoutName) redraw(); });
    resize.observe(container);
  }
  const stop = clock.dispose;
  return Object.assign(clock, { plan, dispose() { resize?.disconnect(); stop(); } });
}
