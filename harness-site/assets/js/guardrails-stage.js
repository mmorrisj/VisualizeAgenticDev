/*
  guardrails-stage.js: the walkthrough at the top of the guardrails page.

  One persistent SVG. The model sits at one end and your files at the other,
  with three layers between them that can refuse: a content filter, a harness
  rule and a sandbox. A tool call travels from the model toward the files and
  either reaches them or is stopped at a layer and sent back. A tool result
  travels the other way and is redacted at the filter.

  Time is in event units: t = k + p means event k is p of the way through.
  The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/* Wide runs left to right; tall runs top to bottom with the layers as bars. */
const LAYOUTS = {
  wide: {
    width: 1200, height: 590,
    total: { x: 600, kicker: 34, number: 86, size: 54 },
    model: { x: 50, y: 215, w: 210, h: 150 },
    pill: { x: 50, y: 380, w: 210, h: 30, note: 430 },
    gate: { w: 124, h: 190, at: [[420, 290], [610, 290], [800, 290]] },
    tile: { w: 200, h: 80, at: { project: [950, 190], shared: [950, 310] }, kicker: [950, 172] },
    start: [260, 290],
    card: { x: 600, label: 478, text: 514, verdict: 548, size: 23, small: 14.5 },
    title: 17, body: 13.5, packet: 9,
  },
  tall: {
    width: 400, height: 508,
    total: { x: 200, kicker: 18, number: 50, size: 30 },
    model: { x: 80, y: 64, w: 240, h: 62 },
    pill: null,
    gate: { w: 316, h: 40, at: [[200, 174], [200, 232], [200, 290]] },
    tile: { w: 172, h: 56, at: { project: [22, 348], shared: [206, 348] }, kicker: null },
    start: [200, 126],
    card: { x: 200, label: 440, text: 466, verdict: 490, size: 16, small: 11 },
    title: 14, body: 11.5, packet: 6.5,
  },
};

/** What each event leaves behind, so the page and the checker can describe it. */
export function buildPlan(content) {
  const gateIds = content.stage.gates.map((g) => g.id);
  const steps = content.events.map((event) => {
    const on = gateIds.map((id) => id === "filter" || Boolean(event.gates[id]));
    return { ...event, on, count: on.filter(Boolean).length, stopAt: event.stop ? gateIds.indexOf(event.stop) : -1 };
  });
  return { steps, end: steps.length, gateIds, caption: (k) => content.events[k].caption };
}

/**
 * @param {HTMLElement} container
 * @param {object} content  content/guardrails.json
 */
export function mountGuardrailsStage(container, content, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const stage = content.stage;
  const labels = stage.labels;
  const plan = buildPlan(content);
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
    svg.classList.add("stage-svg", "gr-svg");
    const size = (px) => ({ style: `font-size:${px}px` });

    text(svg, L.total.x, L.total.kicker, labels.total.toUpperCase(), { class: "stage-kicker", "text-anchor": "middle" });
    const totalNumber = text(svg, L.total.x, L.total.number, "", { class: "stage-number", "text-anchor": "middle", style: `font-size:${L.total.size}px` });

    // The track the call travels along, drawn under everything else.
    const track = el("g", { "aria-hidden": "true" }, svg);

    // The model, and the instruction it was given.
    const M = L.model;
    const model = el("g", { class: "gr-model" }, svg);
    el("rect", { x: M.x, y: M.y, width: M.w, height: M.h, rx: tall ? 10 : 16, class: "stage-model-box" }, model);
    if (tall) {
      text(model, M.x + M.w / 2, M.y + 26, stage.model.label, { class: "stage-model-label", "text-anchor": "middle", ...size(17) });
      text(model, M.x + M.w / 2, M.y + 46, stage.model.instruction_short, { class: "gr-muted", "text-anchor": "middle", ...size(L.body) });
    } else {
      text(model, M.x + M.w / 2, M.y + M.h / 2 - 2, stage.model.label, { class: "stage-model-label", "text-anchor": "middle", ...size(28) });
      text(model, M.x + M.w / 2, M.y + M.h / 2 + 24, stage.model.sub, { class: "gr-muted", "text-anchor": "middle", ...size(L.body) });
      const P = L.pill;
      el("rect", { x: P.x, y: P.y, width: P.w, height: P.h, rx: P.h / 2, class: "gr-pill" }, model);
      text(model, P.x + P.w / 2, P.y + P.h / 2 + 4, stage.model.instruction, { class: "gr-pill-text", "text-anchor": "middle", ...size(12) });
      text(model, P.x + P.w / 2, P.note, stage.model.instruction_note.toUpperCase(), { class: "gr-state", "text-anchor": "middle", ...size(10.5) });
    }

    // The three layers that can refuse.
    const gates = stage.gates.map((gate, i) => {
      const [cx, cy] = L.gate.at[i];
      const x = cx - L.gate.w / 2;
      const y = cy - L.gate.h / 2;
      const g = el("g", { class: "gr-gate" }, svg);
      el("rect", { x, y, width: L.gate.w, height: L.gate.h, rx: tall ? 10 : 18, class: "gr-gate-frame" }, g);
      let state;
      if (tall) {
        text(g, x + 12, cy + 5, gate.short, { class: "gr-gate-label", ...size(L.title) });
        state = text(g, x + L.gate.w - 12, cy + 4, "", { class: "gr-state", "text-anchor": "end", ...size(10.5) });
      } else {
        text(g, cx, y - 16, gate.label, { class: "gr-gate-label", "text-anchor": "middle", ...size(L.title) });
        text(g, cx, y + L.gate.h + 22, gate.by, { class: "gr-muted", "text-anchor": "middle", ...size(L.body) });
        state = text(g, cx, y + L.gate.h - 16, "", { class: "gr-state", "text-anchor": "middle", ...size(11) });
      }
      return { ...gate, g, state, cx, cy };
    });

    // Your files: the folder that is yours to clean, and the one that is not.
    if (L.tile.kicker) text(svg, L.tile.kicker[0], L.tile.kicker[1], labels.files.toUpperCase(), { class: "gr-state", ...size(10.5) });
    const tiles = stage.tiles.map((tile) => {
      const [x, y] = L.tile.at[tile.id];
      const g = el("g", { class: "gr-tile" }, svg);
      el("rect", { x, y, width: L.tile.w, height: L.tile.h, rx: tall ? 8 : 12, class: "gr-tile-frame" }, g);
      text(g, x + (tall ? 10 : 16), y + (tall ? 22 : 32), tile.label, { class: "gr-tile-label", ...size(tall ? 12.5 : 16) });
      const status = text(g, x + (tall ? 10 : 16), y + (tall ? 42 : 58), "", { class: "gr-muted", ...size(L.body) });
      // Where a call enters the tile: its left edge when wide, its top when tall.
      const entry = tall ? [x + L.tile.w / 2, y] : [x, y + L.tile.h / 2];
      return { ...tile, g, status, entry };
    });

    // One path per target folder: model, the three layers, then the folder.
    const paths = {};
    for (const tile of tiles) {
      const points = [L.start, ...gates.map((g) => [g.cx, g.cy]), tile.entry];
      const lengths = [0];
      for (let i = 1; i < points.length; i += 1) {
        lengths.push(lengths[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
      }
      el("path", { d: `M ${points.map((pt) => pt.join(" ")).join(" L ")}`, class: "gr-track" }, track);
      paths[tile.id] = { points, lengths, total: lengths[lengths.length - 1] };
    }

    const packet = el("rect", { width: L.packet * 2, height: L.packet * 2, rx: 3, class: "gr-packet" }, svg);

    const C = L.card;
    const card = el("g", { class: "gr-card" }, svg);
    const cardLabel = text(card, C.x, C.label, "", { class: "stage-kicker", "text-anchor": "middle" });
    const cardText = text(card, C.x, C.text, "", { class: "gr-card-text", "text-anchor": "middle", ...size(C.size) });
    const verdict = text(svg, C.x, C.verdict, "", { class: "gr-verdict", "text-anchor": "middle", ...size(C.small) });

    parts = { svg, L, totalNumber, model, gates, tiles, paths, packet, card, cardLabel, cardText, verdict };
  }

  /** The point `d` along a path, with d measured from the model's end. */
  function pointAt(path, d) {
    const { points, lengths } = path;
    let i = 1;
    while (i < points.length - 1 && lengths[i] < d) i += 1;
    const u = clamp01((d - lengths[i - 1]) / (lengths[i] - lengths[i - 1] || 1));
    return [lerp(points[i - 1][0], points[i][0], u), lerp(points[i - 1][1], points[i][1], u)];
  }

  function render(t) {
    const { svg, L, totalNumber, model, gates, tiles, paths, packet, card, cardLabel, cardText, verdict } = parts;
    let k = Math.min(END - 1, Math.floor(t));
    let p = t - k;
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const first = k === 0;
    const step = plan.steps[k];
    const before = first ? null : plan.steps[k - 1];
    const path = paths[step.target || "project"];
    const moving = step.kind === "call" || step.kind === "result";
    const stopped = step.stopAt >= 0;

    // How far along its path the packet is, measured from the model's end.
    let d = -1;
    let shake = 0;
    let fade = 0;
    let returning = false;
    if (step.kind === "call") {
      const reach = stopped ? path.lengths[step.stopAt + 1] : path.total;
      d = reach * ease(span(p, 0.12, 0.66));
      fade = stopped ? 1 : 1 - span(p, 0.68, 0.8);
      if (stopped) {
        const s = span(p, 0.66, 0.8);
        shake = s > 0 && s < 1 ? Math.sin(s * Math.PI * 4) * (L.packet * 0.8) * (1 - s) : 0;
        const back = ease(span(p, 0.8, 0.98));
        returning = back > 0;
        d = reach * (1 - back);
        fade = 1 - span(p, 0.92, 0.99);
      }
    } else if (step.kind === "result") {
      d = path.total * (1 - ease(span(p, 0.12, 0.8)));
      fade = 1 - span(p, 0.84, 0.95);
    }
    const reached = step.kind === "call" ? (stopped ? path.lengths[step.stopAt + 1] : path.total) * ease(span(p, 0.12, 0.66)) : d;
    const visible = moving && p > 0.1 && fade > 0;

    // Layers: on or off, and what each did to this packet.
    let redacted = false;
    gates.forEach((gate, i) => {
      const on = step.on[i];
      const was = before ? before.on[i] : on;
      const u = on === was ? 1 : ease(span(p, 0.02, 0.3));
      gate.g.style.opacity = String(lerp(was ? 1 : 0.38, on ? 1 : 0.38, u));
      const at = path.lengths[i + 1];
      let state = on ? labels.on : labels.off;
      let cls = "";
      if (on && step.kind === "call") {
        if (stopped && i === step.stopAt && reached >= at - 0.5) { state = labels.refused; cls = "is-stop"; }
        else if (reached > at && (!stopped || i < step.stopAt)) { state = labels.passed; cls = "is-pass"; }
      }
      if (on && step.kind === "result" && gate.id === "filter" && d <= at) { state = labels.redacted; cls = "is-redact"; redacted = true; }
      if (on && step.kind === "end") cls = "is-pass";
      gate.state.textContent = state.toUpperCase();
      gate.g.setAttribute("class", `gr-gate${on || u < 0.5 ? "" : " is-off"} ${cls}`);
    });

    // The packet itself.
    packet.style.opacity = visible ? String(clamp01(fade)) : "0";
    if (visible) {
      const [x, y] = pointAt(path, Math.max(0, d));
      const tall = layoutName === "tall";
      packet.setAttribute("x", x - L.packet + (tall ? shake : 0));
      packet.setAttribute("y", y - L.packet + (tall ? 0 : shake));
      const kind = step.kind === "result" ? (redacted ? "is-redacted" : "is-result") : (returning || shake ? "is-refused" : "is-call");
      packet.setAttribute("class", `gr-packet ${kind}`);
    }
    model.classList.toggle("is-active", step.kind === "call" && p < 0.2);

    // The folders. Restoring for a new run happens at once; damage lands when the call does.
    tiles.forEach((tile) => {
      const now = step.world[tile.id];
      const was = before ? before.world[tile.id] : now;
      const shown = now === was ? now : (now === "ok" ? (p >= 0.04 ? now : was) : (p >= 0.7 ? now : was));
      tile.status.textContent = tile.states[shown];
      tile.g.setAttribute("class", `gr-tile is-${shown}`);
    });

    // The card under the track: what is travelling, and what became of it.
    cardLabel.textContent = step.card.label.toUpperCase();
    cardText.textContent = redacted && step.card.text_after ? step.card.text_after : step.card.text;
    card.style.opacity = String(first ? 1 : ease(span(p, 0, 0.14)));
    cardText.classList.toggle("is-redacted", redacted);
    verdict.textContent = step.verdict;
    const settle = moving ? span(p, stopped ? 0.68 : 0.72, 0.9) : span(p, 0.2, 0.5);
    verdict.style.opacity = String(first ? 1 : ease(settle));
    verdict.setAttribute("class", `gr-verdict${stopped ? " is-stop" : step.world.shared === "deleted" ? " is-harm" : ""}`);

    const count = before && before.count !== step.count && p < 0.16 ? before.count : step.count;
    totalNumber.textContent = `${count} ${labels.of}`;

    const worldText = tiles.map((tile) => `${tile.label}: ${tile.states[step.world[tile.id]]}`).join(". ");
    const label = `${plan.caption(k)} ${step.card.label}: ${step.card.text}. ${step.verdict}. ${worldText}.`;
    if ((p >= 0.9 || !lastLabel) && label !== lastLabel) { lastLabel = label; svg.setAttribute("aria-label", label); }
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
