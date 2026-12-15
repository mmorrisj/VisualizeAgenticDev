/*
  extensions-stage.js: the walkthrough at the top of the extension chooser.

  One persistent SVG. The picture is the section's idea made literal:
  - each mechanism is a row; something has to trigger it;
  - the model chooses a skill, an MCP tool or a subagent; the harness runs
    the instructions file and the hook whether the model wants them or not;
  - what a mechanism adds to the context travels from its row to a ledger
    on the right, split into "on every request" and "only when used".

  Time is in event units: t = k + p means event k + 1 is p of the way
  through. The scene is a pure function of t.
*/

import { el, text, createScene } from "./scene.js";
import { createClock } from "./stage-clock.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

const LAYOUTS = {
  wide: {
    width: 1200, height: 640,
    row: { x: 400, w: 300, h: 58 },
    rowY: { skill: 122, mcp: 196, subagent: 270, hook: 344, instructions: 456 },
    bracket: { pad: 14, head: 26 },
    model: { x: 160, y: 226, w: 156, h: 92 },
    harness: { x: 160, y: 438, w: 156, h: 92 },
    own: { x: 730, y: 286, w: 112, h: 26 },
    ledger: { x: 900, w: 240, top: 96, height: 448, gap: 3, groupGap: 44 },
    labelSize: 12.5, sub: true,
  },
  tall: {
    width: 400, height: 560,
    row: { x: 94, w: 122, h: 42 },
    rowY: { skill: 84, mcp: 134, subagent: 184, hook: 234, instructions: 312 },
    bracket: { pad: 8, head: 18 },
    model: { x: 44, y: 150, w: 72, h: 50 },
    harness: { x: 44, y: 296, w: 72, h: 50 },
    own: { x: 94, y: 376, w: 122, h: 18 },
    ledger: { x: 240, w: 148, top: 66, height: 430, gap: 2, groupGap: 34 },
    labelSize: 9.5, sub: false,
  },
};

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

/* Phases of one event: the trigger reaches the row, then context travels. */
const PULSE = [0.04, 0.4];
const CARRY = [0.46, 0.94];

const onCurve = (a, c, b, t) => ({
  x: (1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * c.x + t * t * b.x,
  y: (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * c.y + t * t * b.y,
});

/**
 * The session as a plan: every block the ledger will ever hold, in a fixed
 * order (always-on first), and for each event what fires and what it adds.
 */
export function buildPlan(timeline) {
  const blocks = [];
  timeline.events.forEach((event, k) => {
    for (const add of event.adds || []) blocks.push({ ...add, event: k });
  });
  blocks.sort((a, b) => Number(b.always) - Number(a.always) || a.event - b.event);
  const uses = timeline.rows.map(() => 0);
  let own = 0;
  const steps = timeline.events.map((event, k) => {
    if (event.own) own = event.own;
    const rows = event.rows.map((id) => timeline.rows.findIndex((r) => r.id === id));
    if (event.counts !== false) rows.forEach((r) => { uses[r] += event.times || 1; });
    const upTo = blocks.filter((b) => b.event <= k);
    return {
      trigger: event.trigger, rows, usesAfter: uses.slice(),
      adds: blocks.map((b, i) => (b.event === k ? i : -1)).filter((i) => i >= 0),
      own, fromOwn: Boolean(event.from_own),
      alwaysAfter: upTo.filter((b) => b.always).reduce((n, b) => n + b.tokens, 0),
      usedAfter: upTo.filter((b) => !b.always).reduce((n, b) => n + b.tokens, 0),
    };
  });
  return { blocks, steps };
}

/**
 * @param {HTMLElement} container
 * @param {object} timeline  content.timeline: { rows, plugin, events }
 */
export function mountExtensionsStage(container, timeline, { onFrame = () => {}, onArrive = () => {} } = {}) {
  const { blocks, steps } = buildPlan(timeline);
  const END = steps.length;
  const ownMax = Math.max(1, ...steps.map((s) => s.own));
  let layoutName = null;
  let parts = null;

  const pick = () => (container.clientWidth < 620 ? "tall" : "wide");

  function draw() {
    layoutName = pick();
    const L = LAYOUTS[layoutName];
    const svg = createScene(container, { width: L.width, height: L.height, label: "" });
    svg.classList.add("stage-svg");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    const R = L.row;
    const G = L.ledger;

    // The plugin: one package around the mechanisms it can ship.
    const members = timeline.plugin.members.map((id) => L.rowY[id]);
    const B = L.bracket;
    const top = Math.min(...members) - B.pad - B.head;
    el("rect", {
      class: "ex-plugin", x: R.x - B.pad, y: top, width: R.w + B.pad * 2,
      height: Math.max(...members) + R.h + B.pad - top, rx: 16,
    }, svg);
    text(svg, R.x, top + B.head - 6, timeline.plugin.label.toUpperCase(), { class: "stage-kicker" });
    if (L.sub) text(svg, R.x + R.w, top + B.head - 6, timeline.plugin.note, { "text-anchor": "end", class: "stage-caption" });

    // Who triggers: the model chooses, the harness guarantees.
    const node = (N, cls, title, sub) => {
      const g = el("g", { class: `stage-node ${cls}` }, svg);
      el("rect", { class: "ex-trigger-shape", x: N.x - N.w / 2, y: N.y - N.h / 2, width: N.w, height: N.h, rx: 16 }, g);
      text(g, N.x, N.y + (L.sub ? -2 : 5), title, { "text-anchor": "middle", class: "stage-node-label", style: L.sub ? "" : "font-size:13px" });
      if (L.sub) text(g, N.x, N.y + 20, sub, { "text-anchor": "middle", class: "stage-caption" });
      return g;
    };
    const triggers = {
      model: { g: node(L.model, "ex-model", "Model", "chooses when"), at: { x: L.model.x + L.model.w / 2, y: L.model.y } },
      harness: { g: node(L.harness, "ex-harness", "Harness", "runs it regardless"), at: { x: L.harness.x + L.harness.w / 2, y: L.harness.y } },
    };

    // Rows, each wired to whatever triggers it.
    const wires = el("g", { class: "stage-wires" }, svg);
    const rows = timeline.rows.map((row) => {
      const y = L.rowY[row.id];
      const from = triggers[row.trigger].at;
      const to = { x: R.x, y: y + R.h / 2 };
      const c = { x: (from.x + to.x) / 2, y: to.y };
      const wire = el("path", { class: "stage-wire", d: `M${from.x} ${from.y} Q${c.x} ${c.y} ${to.x} ${to.y}` }, wires);
      const g = el("g", { class: `ex-row ex-by-${row.trigger}` }, svg);
      el("rect", { class: "ex-row-shape", x: R.x, y, width: R.w, height: R.h, rx: 12 }, g);
      text(g, R.x + 14, y + (L.sub ? 25 : R.h / 2 + 5), row.label, { class: "stage-node-label", style: L.sub ? "" : "font-size:13px" });
      if (L.sub) text(g, R.x + 14, y + 44, row.when, { class: "stage-caption" });
      const uses = text(g, R.x + R.w - 14, y + (L.sub ? 25 : R.h / 2 + 4), "", { "text-anchor": "end", class: "ex-uses" });
      return { g, wire, uses, to, trigger: row.trigger, out: { x: R.x + R.w, y: y + R.h / 2 } };
    });

    // The subagent's own context: filled by its own reading, never sent on.
    const O = L.own;
    const own = el("g", { class: "ex-own" }, svg);
    el("rect", { class: "stage-ledger-track", x: O.x, y: O.y, width: O.w, height: O.h, rx: 5 }, own);
    const ownFill = el("rect", { class: "ex-own-fill role-subagent", x: O.x, y: O.y, width: 0, height: O.h, rx: 5 }, own);
    text(own, O.x, O.y - 8, "ITS OWN CONTEXT", { class: "stage-kicker" });
    const ownNumber = text(own, O.x, O.y + O.h + 16, "", { class: "stage-total" });
    const ownNote = text(own, O.x, O.y + O.h + 32, "", { class: "stage-caption" });

    // The ledger: fixed slots, always-on above, on-use below.
    const total = blocks.reduce((n, b) => n + b.tokens, 0);
    const minH = L.labelSize + 6;
    const scale = (G.height - G.groupGap - G.gap * blocks.length - minH * blocks.length) / total;
    const frame = el("g", { class: "stage-node stage-harness" }, svg);
    el("rect", { class: "stage-harness-frame", x: G.x - 14, y: G.top - 40, width: G.w + 28, height: G.height + 62, rx: 18 }, frame);
    text(frame, G.x, G.top - 18, L.sub ? "WHAT REACHED THE CONTEXT" : "IN THE CONTEXT", { class: "stage-kicker" });
    let y = G.top;
    let seenUse = false;
    const heads = {};
    const slots = blocks.map((block) => {
      if (!seenUse && !block.always) { seenUse = true; y += 6; }
      const key = block.always ? "always" : "used";
      if (!heads[key]) {
        heads[key] = {
          label: text(svg, G.x, y + 12, block.always ? "On every request" : "Only when used", { class: "ex-group" }),
          number: text(svg, G.x + G.w, y + 12, "", { "text-anchor": "end", class: "ex-group-number" }),
        };
        y += G.groupGap / 2;
      }
      const h = minH + block.tokens * scale;
      const g = el("g", { class: "stage-item" }, svg);
      const rect = el("rect", { class: `stage-item-bar role-${block.role}`, x: G.x, y, width: G.w, height: h, rx: 4 }, g);
      const ty = y + Math.min(h / 2 + L.labelSize * 0.36, L.labelSize + 6);
      text(g, G.x + 8, ty, block.label, { class: "stage-item-label", style: `font-size:${L.labelSize}px` });
      text(g, G.x + G.w - 8, ty, fmt(block.tokens), { class: "stage-item-label mono", "text-anchor": "end", style: `font-size:${L.labelSize}px` });
      const slot = { g, rect, x: G.x, y, w: G.w, h, row: timeline.rows.findIndex((r) => r.id === block.row) };
      y += h + G.gap;
      return slot;
    });

    const fx = el("g", {}, svg);
    parts = { svg, L, rows, triggers, slots, heads, own, ownFill, ownNumber, ownNote, fx };
  }

  let pool = [];
  function dotAt(n) {
    if (!pool[n]) pool[n] = el("circle", { class: "stage-dot", r: 4.5 }, parts.fx);
    return pool[n];
  }

  let lastLabel = "";
  function render(t) {
    // At rest on a whole number, show the event before it as finished.
    let k = Math.max(0, Math.min(END - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    const step = steps[k];
    const prev = k ? steps[k - 1] : null;
    const { L, rows, slots, heads } = parts;
    const pulse = span(p, ...PULSE);
    const carry = ease(span(p, ...CARRY));
    const reached = pulse >= 1;

    // Pulses along the wires of the rows this event fires.
    let used = 0;
    rows.forEach((row, r) => {
      const firing = step.rows.includes(r);
      row.wire.classList.toggle("is-live", firing && p < 1 && row.trigger === step.trigger);
      row.g.classList.toggle("is-active", firing && reached && p < 1);
      row.g.classList.toggle("is-used", (reached || !firing ? step : prev || { usesAfter: [] }).usesAfter[r] > 0);
      const n = firing && !reached && prev ? prev.usesAfter[r] : firing && !reached ? 0 : step.usesAfter[r];
      row.uses.textContent = !n ? "" : L.sub ? `ran ${n === 1 ? "once" : `${n} times`}` : `×${n}`;
      if (!firing || pulse <= 0 || pulse >= 1) return;
      for (let j = 0; j < 3; j += 1) {
        const u = clamp01(pulse * 1.3 - j * 0.15);
        if (u <= 0 || u >= 1) continue;
        // At session start the harness loads things the model will later choose to use.
        const from = parts.triggers[step.trigger].at;
        const pos = onCurve(from, { x: (from.x + row.to.x) / 2, y: row.to.y }, row.to, ease(u));
        const dot = dotAt(used);
        used += 1;
        dot.setAttribute("class", `stage-dot ex-pulse-${step.trigger}`);
        dot.setAttribute("cx", pos.x);
        dot.setAttribute("cy", pos.y);
        dot.style.opacity = String(Math.min(1, u * 5) * (1 - j * 0.25));
      }
    });
    for (let n = used; n < pool.length; n += 1) pool[n].style.opacity = "0";
    parts.triggers.model.g.classList.toggle("is-active", step.trigger === "model" && p < 1 && step.rows.length > 0);
    parts.triggers.harness.g.classList.toggle("is-active", step.trigger === "harness" && p < 1 && step.rows.length > 0);

    // The subagent's own context fills while it works.
    const ownFrom = prev ? prev.own : 0;
    const own = lerp(ownFrom, step.own, step.own > ownFrom ? ease(span(p, PULSE[1], 0.95)) : 1);
    parts.ownFill.setAttribute("width", (own / ownMax) * L.own.w);
    parts.ownNumber.textContent = own > 0 ? `${fmt(own)} tokens` : "";
    parts.ownNote.textContent = own > 0 ? "never sent on" : "";
    parts.own.style.opacity = own > 0 || step.own > 0 ? "1" : "0.35";

    // Blocks: settled, in flight from their row (or from the subagent), or not yet.
    const O = L.own;
    slots.forEach((slot, i) => {
      const mine = step.adds.includes(i);
      const done = blocks[i].event < k || (mine && carry >= 1);
      if (!mine && !done) { slot.g.classList.remove("is-present", "is-flying"); return; }
      if (done || carry <= 0) {
        slot.g.classList.toggle("is-present", done);
        slot.g.classList.remove("is-flying");
        if (done) { slot.rect.setAttribute("x", slot.x); slot.rect.setAttribute("y", slot.y); slot.rect.setAttribute("width", slot.w); slot.rect.setAttribute("height", slot.h); }
        return;
      }
      const from = step.fromOwn ? { x: O.x + O.w / 2, y: O.y + O.h / 2 } : rows[slot.row].out;
      const w = lerp(18, slot.w, carry);
      const h = lerp(14, slot.h, carry);
      slot.g.classList.add("is-present", "is-flying");
      slot.rect.setAttribute("x", lerp(from.x, slot.x + slot.w / 2, carry) - w / 2);
      slot.rect.setAttribute("y", lerp(from.y, slot.y + slot.h / 2, carry) - h / 2 - Math.sin(carry * Math.PI) * 22);
      slot.rect.setAttribute("width", w);
      slot.rect.setAttribute("height", h);
    });

    // Group totals count up as blocks land.
    const always = lerp(prev ? prev.alwaysAfter : 0, step.alwaysAfter, carry);
    const onUse = lerp(prev ? prev.usedAfter : 0, step.usedAfter, carry);
    const unit = L.sub ? " tokens" : "";
    if (heads.always) heads.always.number.textContent = `${fmt(always)}${unit}`;
    if (heads.used) heads.used.number.textContent = `${fmt(onUse)}${unit}`;

    const ran = timeline.rows.map((row, r) => `${row.label} ran ${step.usesAfter[r]} time${step.usesAfter[r] === 1 ? "" : "s"}`).join(", ");
    const label = `Event ${k + 1} of ${END}. ${ran}. In the context on every request: ${fmt(step.alwaysAfter)} tokens. Added only when used: ${fmt(step.usedAfter)} tokens.`;
    if (label !== lastLabel) { lastLabel = label; parts.svg.setAttribute("aria-label", label); }
  }

  const clock = createClock(container, { end: END, render, onFrame, onArrive });

  function redraw() {
    draw();
    pool = [];
    lastLabel = "";
    clock.refresh();
  }

  redraw();
  if ("ResizeObserver" in window) {
    new ResizeObserver(() => { if (pick() !== layoutName) redraw(); }).observe(container);
  }
  return Object.assign(clock, { steps, blocks });
}
