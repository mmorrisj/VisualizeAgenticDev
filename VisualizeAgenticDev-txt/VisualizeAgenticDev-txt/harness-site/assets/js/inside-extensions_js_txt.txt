/*
  inside-extensions.js: section 6.7, Inside an extension.

  One session (triage failing tests, fix them, add a regression test, check
  for empty passwords) seen through four lenses: MCP server, skill, subagent,
  and plugin. The lenses are one self-playing timeline over the same scene: You, the harness,
  and the model across the top; an "outside the model" lane with the MCP
  server process, the skills folder, and the subagent's own context; and the
  context the model receives, drawn as a bar of blocks along the bottom.

  Below the lenses, a cost ledger rebuilds every request of the session for
  any mix of mechanisms, with an illustrative control for test-suite size.

  All numbers come from content/inside-extensions.json, measured by
  tools/measure_inside_extensions.py. composeDetailed() mirrors compose() in
  that script, which check.py also runs, so all three agree on every total.
*/

import { initPage, initSection, fillScenario } from "./common.js";
import { el, text, createScene, setSceneLabel, setSceneInteractive } from "./scene.js";
import { createClock } from "./stage-clock.js";
import { runStagePlayer } from "./stage-player.js";

const MECHS = ["mcp", "skill", "subagent"];
const MECH_LABEL = { mcp: "MCP server", skill: "Skill", subagent: "Subagent" };
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const tokens = (n) => `${fmt(n)} token${Math.round(n) === 1 ? "" : "s"}`;

/* Data model --------------------------------------------------------------------------- */

function active(when, on) {
  if (when === null || when === undefined) return true;
  return when.startsWith("!") ? !on.has(when.slice(1)) : on.has(when);
}

const eventTokens = (ev, scale) => (ev.scales ? Math.round(ev.tokens * scale) : ev.tokens);

/** Every request of the main conversation, with its parts. Mirrors compose(). */
export function composeDetailed(session, on, scale = 1) {
  const always = Object.entries(session.always)
    .filter(([, b]) => active(b.when, on))
    .map(([id, b]) => ({ id, ...b }));
  const alwaysTotal = always.reduce((a, b) => a + b.tokens, 0);
  const conv = [];
  const requests = [];
  let subTotal = 0;
  let subRequests = 0;
  let subConv = 0;
  for (const ev of session.events) {
    if (!active(ev.when, on)) continue;
    const t = eventTokens(ev, scale);
    if (ev.ctx === "sub") {
      subConv += t;
      if (ev.request_after) { subRequests += 1; subTotal += subConv; }
      continue;
    }
    conv.push({ ...ev, tokens: t });
    if (ev.request_after) {
      const convTotal = conv.reduce((a, e) => a + e.tokens, 0);
      requests.push({ always, conv: conv.slice(), alwaysTotal, convTotal, total: alwaysTotal + convTotal });
    }
  }
  return {
    requests,
    totalInput: requests.reduce((a, r) => a + r.total, 0),
    finalContext: requests.length ? requests[requests.length - 1].total : 0,
    subRequests,
    subInput: subTotal,
  };
}

/** The same summary compose() stores in ledger.expected, for checking. */
export function composeLedger(session, on, scale = 1) {
  const d = composeDetailed(session, on, scale);
  return {
    requests: d.requests.length,
    request_sizes: d.requests.map((r) => r.total),
    total_input: d.totalInput,
    final_context: d.finalContext,
    sub_requests: d.subRequests,
    sub_input: d.subInput,
  };
}

/** What the scene shows at a step: context blocks, the subagent's state, and more. */
function contextAt(session, at, on) {
  // Before the first request the MCP server is running, but the harness has
  // not listed its tools yet, so their definitions are not in the context.
  const always = Object.entries(session.always)
    .filter(([id, b]) => active(b.when, on) && !(at === "start" && id === "mcp-tools"))
    .map(([id, b]) => ({ id, ...b }));
  const conv = [];
  const sub = [];
  let reached = at === "start";
  let summaryIn = false;
  if (!reached) {
    for (const ev of session.events) {
      if (active(ev.when, on)) {
        if (ev.ctx === "sub") sub.push(ev);
        else conv.push(ev);
        if (ev.id === "summary") summaryIn = true;
      }
      if (ev.id === at) break;
    }
  }
  const subState = !on.has("subagent") || sub.length === 0 ? "none" : summaryIn ? "done" : "open";
  const skillLoaded = conv.some((e) => e.id === "skill-body");
  const sum = (list) => list.reduce((a, e) => a + e.tokens, 0);
  return {
    always, conv, sub, subState, skillLoaded,
    alwaysTotal: sum(always), convTotal: sum(conv), subTotal: sum(sub),
    started: at !== "start",
  };
}

/** Replace {dotted.path} placeholders with formatted numbers from the content. */
function fill(textValue, data) {
  return textValue.replace(/\{([a-z_.]+)\}/g, (_, path) => {
    const value = path.split(".").reduce((o, k) => (o ? o[k] : undefined), data);
    return typeof value === "number" ? fmt(value) : `{${path}}`;
  });
}

/* Scene geometry ----------------------------------------------------------------------- */

/* Two layouts, like the other stages: a landscape one, and a tall one for narrow screens
   with larger shapes and shorter labels. G is whichever one the scene is using now. */
const WIDE = {
  tall: false, W: 1200, H: 570, pad: 16, t1: 30, t2: 52, t3: 76,
  you: { cx: 64, cy: 95, r: 34 },
  harness: { x: 140, y: 30, w: 300, h: 130 },
  hook: { x: 160, y: 120, w: 260, h: 28 },
  model: { x: 780, y: 36, w: 260, h: 118 },
  lane: { y: 190, x1: 40, x2: 1160 },
  mcp: { x: 140, y: 222, w: 300, h: 100 },
  pipeOut: { x: 250, y1: 160, y2: 222 },
  pipeIn: { x: 320, y1: 222, y2: 160 },
  skills: { x: 470, y: 222, w: 260, h: 100 },
  sub: { x: 760, y: 214, w: 400, h: 156 },
  bar: { x: 40, y: 440, w: 1120, h: 44 },
  pkg: { x: 230, y: 366, w: 180, h: 44 },
};
const TALL = {
  tall: true, W: 400, H: 438, pad: 8, t1: 20, t2: 36, t3: 51,
  you: { cx: 30, cy: 44, r: 22 },
  harness: { x: 66, y: 8, w: 186, h: 72 },
  hook: { x: 76, y: 50, w: 166, h: 22 },
  model: { x: 296, y: 8, w: 96, h: 72 },
  lane: { y: 96, x1: 8, x2: 392 },
  mcp: { x: 8, y: 112, w: 124, h: 74 },
  pipeOut: { x: 88, y1: 80, y2: 112 },
  pipeIn: { x: 112, y1: 112, y2: 80 },
  skills: { x: 138, y: 112, w: 124, h: 74 },
  sub: { x: 268, y: 112, w: 124, h: 74 },
  bar: { x: 8, y: 300, w: 384, h: 40 },
  pkg: { x: 200, y: 218, w: 150, h: 36 },
};
let G = WIDE;

const ROLE_LABEL = {
  system: "System prompt", tools: "Tool definitions", user: "Your request", model: "Model's tool calls and text",
  result: "Tool results", skill: "Skill", subagent: "Subagent",
};

function box(parent, { x, y, w, h }, cls, title, sub) {
  const g = el("g", { class: cls }, parent);
  el("rect", { x, y, width: w, height: h, rx: G.tall ? 9 : 14, class: "ix-box" }, g);
  text(g, x + G.pad, y + G.t1, title, { class: "ix-box-title" });
  if (sub) text(g, x + G.pad, y + G.t2, sub, { class: "label-muted" });
  return g;
}

/** Draw the whole scene for one state. Returns handles the effects use. */
function drawScene(container, ctx, opts) {
  const { focus, on, maxTokens, lensId } = opts;
  const svg = createScene(container, { width: G.W, height: G.H, label: "" });
  svg.classList.add("ix-scene");
  svg.classList.toggle("ix-tall", G.tall);
  const h = { svg, segs: new Map(), subSegs: new Map() };
  const right = G.harness.x + G.harness.w;
  const mid = (right + G.model.x) / 2;
  const yOut = G.harness.y + G.harness.h * 0.34;
  const yBack = G.harness.y + G.harness.h * 0.68;

  // Top row: you, the harness, the model.
  const you = el("g", { class: "actor" }, svg);
  el("circle", { cx: G.you.cx, cy: G.you.cy, r: G.you.r, class: "actor-shape" }, you);
  text(you, G.you.cx, G.you.cy + 5, "You", { "text-anchor": "middle", class: "ix-box-title" });
  el("line", { x1: G.you.cx + G.you.r, y1: G.you.cy, x2: G.harness.x, y2: G.you.cy, class: "arrow" }, svg);

  h.harness = box(svg, G.harness, "ix-harness", "Harness", G.tall ? "runs tools" : "runs tools, checks permissions");
  const hookOn = MECHS.every((m) => on.has(m));
  h.hook = el("g", { class: `ix-hook${hookOn ? "" : " is-absent"}${focus === "hook" ? " is-focus" : ""}` }, svg);
  el("rect", { x: G.hook.x, y: G.hook.y, width: G.hook.w, height: G.hook.h, rx: G.hook.h / 2, class: "ix-hook-pill" }, h.hook);
  text(h.hook, G.hook.x + G.hook.w / 2, G.hook.y + G.hook.h / 2 + 4, "PreToolUse hook",
    { "text-anchor": "middle", class: "ix-small" });

  h.model = box(svg, G.model, "ix-model", "Model", "predicts text");
  el("line", { x1: right, y1: yOut, x2: G.model.x, y2: yOut, class: "arrow" }, svg);
  el("line", { x1: G.model.x, y1: yBack, x2: right, y2: yBack, class: "arrow is-dashed" }, svg);
  if (!G.tall) {
    text(svg, mid, yOut - 9, "request", { "text-anchor": "middle", class: "label-muted" });
    text(svg, mid, yBack + 20, "reply: text or a tool call", { "text-anchor": "middle", class: "label-muted" });
  }

  // Outside the model.
  el("line", { x1: G.lane.x1, y1: G.lane.y, x2: G.lane.x2, y2: G.lane.y, class: "ix-lane-rule" }, svg);
  if (!G.tall) text(svg, G.lane.x1, G.lane.y + 22, "Outside the model", { class: "label-muted" });

  const mcpOn = on.has("mcp");
  h.mcp = box(svg, G.mcp, `ix-mcp${mcpOn ? "" : " is-absent"}${focus === "mcp" ? " is-focus" : ""}`,
    "practice-db", G.tall ? "MCP server" : "MCP server: its own process");
  if (G.tall) {
    text(h.mcp, G.mcp.x + G.pad, G.mcp.y + G.t3, "its own process", { class: "ix-small" });
  } else {
    text(h.mcp, G.mcp.x + G.pad, G.mcp.y + G.t3, "list_tables, describe_table,", { class: "ix-small mono" });
    text(h.mcp, G.mcp.x + G.pad, G.mcp.y + G.t3 + 17, "run_select", { class: "ix-small mono" });
  }
  h.pipes = el("g", { class: `ix-pipes${mcpOn ? "" : " is-absent"}` }, svg);
  h.pipeOut = el("line", { x1: G.pipeOut.x, y1: G.pipeOut.y1, x2: G.pipeOut.x, y2: G.pipeOut.y2, class: "ix-pipe" }, h.pipes);
  h.pipeIn = el("line", { x1: G.pipeIn.x, y1: G.pipeIn.y1, x2: G.pipeIn.x, y2: G.pipeIn.y2, class: "ix-pipe" }, h.pipes);
  if (!G.tall) {
    text(h.pipes, G.pipeOut.x - 9, G.lane.y + 20, "stdin", { "text-anchor": "end", class: "ix-small" });
    text(h.pipes, G.pipeIn.x + 9, G.lane.y + 20, "stdout", { class: "ix-small" });
  }

  const skillOn = on.has("skill");
  h.skills = box(svg, G.skills, `ix-skills${skillOn ? "" : " is-absent"}${focus === "skill" ? " is-focus" : ""}`,
    "skills/", "practice-test-triage");
  const loaded = G.tall ? ["body on disk", "body in context"] : ["description in context; body on disk", "description and body in context"];
  text(h.skills, G.skills.x + G.pad, G.skills.y + G.t3 + (G.tall ? 0 : 2), loaded[ctx.skillLoaded ? 1 : 0], { class: "ix-small" });

  drawSubagent(svg, ctx, h, { on, focus, maxTokens });
  drawBar(svg, ctx, h, { focus, maxTokens, lensId });
  return h;
}

function drawSubagent(svg, ctx, h, { on, focus }) {
  const S = G.sub;
  const present = on.has("subagent");
  const open = ctx.subState === "open";
  const state = G.tall
    ? (open ? "its own context" : ctx.subState === "done" ? "finished" : "waiting")
    : (open ? "subagent: its own context window" : ctx.subState === "done" ? "finished: only its summary returned" : "subagent: waiting to be delegated to");
  h.sub = el("g", { class: `ix-sub${present ? "" : " is-absent"}${open ? " is-open" : ""}${focus === "subagent" ? " is-focus" : ""}` }, svg);
  el("rect", { x: S.x, y: S.y, width: S.w, height: S.h, rx: G.tall ? 9 : 14, class: "ix-box" }, h.sub);
  text(h.sub, S.x + G.pad, S.y + G.t1, "test-reviewer", { class: "ix-box-title" });
  text(h.sub, S.x + G.pad, S.y + G.t2, state, { class: "label-muted" });
  // Tools: allowed versus locked, in text as well as style.
  if (G.tall) {
    if (!open) text(h.sub, S.x + G.pad, S.y + G.t3, "read-only tools", { class: "ix-small" });
  } else {
    const tools = [["Read", true], ["Grep", true], ["Glob", true], ["Edit", false], ["Write", false], ["Bash", false]];
    tools.forEach(([name, ok], i) => {
      const x = S.x + G.pad + i * 62;
      const g = el("g", { class: `ix-chip${ok ? "" : " is-locked"}` }, h.sub);
      el("rect", { x, y: S.y + 62, width: 56, height: 24, rx: 7 }, g);
      text(g, x + 28, S.y + 79, name, { "text-anchor": "middle", class: "ix-small" });
    });
    text(h.sub, S.x + G.pad, S.y + 104, "Edit, Write, Bash: locked", { class: "ix-small" });
  }
  // Its own context bar.
  h.subBar = el("g", {}, h.sub);
  if (open) {
    const barY = S.y + (G.tall ? 43 : 114);
    const barH = G.tall ? 12 : 20;
    const scaleX = (S.w - 2 * G.pad) / Math.max(1, ctx.subTotal);
    let x = S.x + G.pad;
    for (const ev of ctx.sub) {
      const w = Math.max(2, ev.tokens * scaleX);
      const r = el("rect", { x, y: barY, width: Math.max(1, w - 1.5), height: barH, rx: 3,
        class: `ix-seg block role-${ev.role}` }, h.subBar);
      h.subSegs.set(ev.id, r);
      x += w;
    }
    text(h.subBar, S.x + G.pad, barY + barH + (G.tall ? 13 : 15), G.tall ? fmt(ctx.subTotal) + " tokens" : `its context: ${tokens(ctx.subTotal)}`, { class: "ix-small" });
  }
}

function segMatches(seg, focus) {
  if (!focus) return false;
  if (seg.id === focus) return true;
  if (focus === "plugin") return MECHS.includes(seg.mechanism);
  return seg.mechanism === focus;
}

function drawBar(svg, ctx, h, { focus, maxTokens }) {
  const B = G.bar;
  const scaleX = B.w / maxTokens;
  text(svg, B.x, B.y - 14, ctx.started ? "Context the model receives" : "Context before the first request",
    { class: "ix-bar-title" });
  el("rect", { x: B.x, y: B.y, width: B.w, height: B.h, rx: 6, class: "ix-bar-track" }, svg);
  const segs = [...ctx.always.map((b) => ({ ...b, kind: "always" })),
    ...ctx.conv.map((e) => ({ ...e, kind: "conv" }))];
  const anyFocus = segs.some((s) => segMatches(s, focus));
  let x = B.x;
  let alwaysEnd = B.x;
  const g = el("g", { class: "ix-bar" }, svg);
  for (const s of segs) {
    const w = s.tokens * scaleX;
    const hit = segMatches(s, focus);
    const r = el("rect", {
      x, y: B.y, width: Math.max(1, w - 1.5), height: B.h, rx: 3,
      class: `ix-seg block role-${s.role}${hit ? " is-focus" : ""}${anyFocus && !hit ? " is-dim" : ""}`,
    }, g);
    const tip = el("title", {}, r);
    tip.textContent = `${s.label}: ${tokens(s.tokens)}`;
    if (w > 92) text(g, x + 6, B.y + B.h / 2 + 5, s.label.length * 6.6 < w - 10 ? s.label : `${fmt(s.tokens)}`, { class: "ix-seg-label" });
    h.segs.set(s.id, { node: r, x, w, seg: s });
    x += w;
    if (s.kind === "always") alwaysEnd = x;
  }
  // Brackets: what is paid on every request, and the conversation so far.
  // On the tall layout the two labels stack at the left, so they cannot run into each other.
  const bracket = (x1, x2, label, row) => {
    if (x2 - x1 < 4) return;
    el("path", { d: `M${x1},${B.y + B.h + 6} v6 H${x2 - 1.5} v-6`, class: "ix-bracket" }, svg);
    text(svg, G.tall ? B.x : x1, B.y + B.h + 28 + (G.tall ? row * 15 : 0), label, { class: "ix-small" });
  };
  bracket(B.x, alwaysEnd, `on every request: ${tokens(ctx.alwaysTotal)}`, 0);
  if (ctx.convTotal) bracket(alwaysEnd, x, `conversation so far: ${tokens(ctx.convTotal)}`, 1);

  // Callout for the focused block(s), below the brackets.
  const hits = segs.filter((s) => segMatches(s, focus));
  if (hits.length) {
    const first = h.segs.get(hits[0].id);
    const last = h.segs.get(hits[hits.length - 1].id);
    const edge = G.tall ? 150 : 160;
    const drop = G.tall ? 16 : 0;
    const cx = Math.min(Math.max((first.x + last.x + last.w) / 2, B.x + edge), B.x + B.w - edge);
    const total = hits.reduce((a, s) => a + s.tokens, 0);
    const owner = { mcp: "the MCP server", skill: "the skill", subagent: "the subagent", plugin: "the plugin" }[focus];
    const label = hits.length === 1 ? `${hits[0].label}: ${tokens(total)}`
      : `${hits.length} blocks from ${owner || "this mechanism"}: ${tokens(total)}`;
    el("line", { x1: (first.x + last.x + last.w) / 2, y1: B.y + B.h + 34 + drop, x2: cx, y2: B.y + B.h + 50 + drop, class: "ix-callout-line" }, svg);
    text(svg, cx, B.y + B.h + 68 + drop, label, { "text-anchor": "middle", class: "ix-callout" });
  }
  h.barEnd = x;
}

/* Effects ------------------------------------------------------------------------------
   Each step's motion is a pure function of how far through the step we are (p, 0 to 1).
   buildEffect() adds whatever extra shapes the motion needs to a freshly drawn scene and
   returns apply(p). At p = 1 the scene is exactly the step's resting picture. */

const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
const span = (p, a, b) => clamp01((p - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;

function place(node, { dx = 0, dy = 0, sx = 1, sy = 1, opacity = 1, origin = "" } = {}) {
  if (!node) return;
  if (origin) { node.style.transformBox = "fill-box"; node.style.transformOrigin = origin; }
  const moved = dx || dy || sx !== 1 || sy !== 1;
  node.style.transform = moved ? `translate(${dx}px,${dy}px) scale(${sx},${sy})` : "";
  node.style.opacity = opacity >= 1 ? "" : String(opacity);
}

const dropIn = (node, u, dx = 0) => {
  const e = ease(u);
  place(node, { dx, dy: -46 * (1 - e), opacity: e });
};

/** The plugin's package and its four parts, which travel to where they live. */
function buildPlugin(h, withPackage) {
  const P = G.pkg;
  const centre = (b, fy = 0.5) => ({ x: b.x + b.w / 2, y: b.y + b.h * fy });
  const parts = [
    { label: "skill", ...centre(G.skills) },
    { label: "subagent", ...centre(G.sub, 0.3) },
    { label: "hook", ...centre(G.hook) },
    { label: "MCP server", ...centre(G.mcp) },
  ];
  let pkg = null;
  if (withPackage) {
    pkg = el("g", { class: "ix-package" }, h.svg);
    el("rect", { x: P.x - P.w / 2, y: P.y - P.h / 2, width: P.w, height: P.h, rx: 10 }, pkg);
    text(pkg, P.x, P.y + 5, "practice-toolkit", { "text-anchor": "middle", class: "ix-box-title" });
  }
  // The parts sit beside the package on the wide layout and under it on the tall one.
  const cw = G.tall ? 84 : 96;
  const ch = G.tall ? 22 : 28;
  const chips = parts.map((part, i) => {
    const g = el("g", { class: "ix-part" }, h.svg);
    const cx = G.tall ? P.x + (i - 1.5) * (cw + 8) : P.x + P.w / 2 + 24 + cw / 2 + i * (cw + 10);
    const cy = G.tall ? P.y + P.h / 2 + 10 + ch / 2 : P.y;
    el("rect", { x: cx - cw / 2, y: cy - ch / 2, width: cw, height: ch, rx: 8 }, g);
    text(g, cx, cy + 4, part.label, { "text-anchor": "middle", class: "ix-small" });
    return { g, dx: part.x - cx, dy: part.y - cy };
  });
  return { pkg, chips };
}

function buildEffect(effect, h, step, ctxs, data) {
  const focus = [...h.segs.values()].filter((s) => s.node.classList.contains("is-focus"));
  const dropFocus = (p, a, b) => focus.forEach((s, i) => dropIn(s.node, span(p, a + i * 0.04, b)));

  // Dots that cross the pipes, one after another: out is harness to server, in is the reply.
  const wires = (step.wire || []).map((i) => data.measured.wire[i]);
  const dots = wires.map((w) => {
    const line = w.dir === "out" ? G.pipeOut : G.pipeIn;
    const bad = effect === "refuse" && w.dir === "in";
    return { line, node: el("circle", { cx: line.x, cy: line.y1, r: G.tall ? 5 : 8, class: `ix-packet${bad ? " is-error" : ""}` }, h.svg) };
  });
  const packets = (p, a, b) => dots.forEach((dot, i) => {
    const u = span(p, lerp(a, b, i / dots.length), lerp(a, b, (i + 1) / dots.length));
    dot.node.setAttribute("cy", lerp(dot.line.y1, dot.line.y2, ease(u)));
    dot.node.style.opacity = u <= 0 || u >= 1 ? "0" : String(0.2 + 0.8 * Math.min(1, u * 3));
  });

  switch (effect) {
    case "launch":
      return (p) => {
        const e = ease(span(p, 0.05, 0.5));
        place(h.mcp, { dy: 16 * (1 - e), opacity: e });
        const u = span(p, 0.45, 0.9);
        for (const pipe of [h.pipeOut, h.pipeIn]) {
          const len = Math.abs(G.pipeOut.y2 - G.pipeOut.y1);
          pipe.style.strokeDasharray = u >= 1 ? "" : String(len);
          pipe.style.strokeDashoffset = u >= 1 ? "" : String(len * (1 - u));
        }
      };
    case "packet":
    case "drop-in":
    case "refuse": {
      const start = dots.length ? 0.55 : 0.08;
      const landed = effect === "refuse" ? 0.8 : 0.95;
      return (p) => {
        packets(p, 0.05, start);
        // A refused call arrives, then shakes.
        const s = effect === "refuse" ? span(p, 0.8, 0.98) : 0;
        const shake = s > 0 && s < 1 ? Math.sin(s * Math.PI * 4) * 5 * (1 - s) : 0;
        focus.forEach((seg, i) => dropIn(seg.node, span(p, start + i * 0.04, landed), shake));
      };
    }
    case "unfold":
      return (p) => focus.forEach((s) => place(s.node, { sx: Math.max(0.001, ease(span(p, 0.08, 0.9))), origin: "left center" }));
    case "condense": {
      // The full output appears at full width, then shrinks into the two lines that enter.
      const t = data.measured.triage;
      const seg = focus[0];
      if (!seg) return () => {};
      const full = (t.full_tokens / t.condensed_tokens) * seg.w;
      const gh = G.tall ? 28 : 40;
      const rise = gh + 30;
      const ghost = el("rect", { x: seg.x, y: G.bar.y - rise, width: Math.min(full, G.bar.x + G.bar.w - seg.x), height: gh, rx: 4, class: "ix-ghost" }, h.svg);
      const label = text(h.svg, G.tall ? G.bar.x : seg.x, G.bar.y - rise - 8,
        `full test output: ${fmt(t.full_chars)} characters, ${tokens(t.full_tokens)}`, { class: "ix-small" });
      return (p) => {
        const shown = span(p, 0.05, 0.2);
        const s = ease(span(p, 0.45, 0.75));
        place(ghost, { dy: (rise - 18) * s, sx: lerp(1, seg.w / Math.min(full, G.bar.x + G.bar.w - seg.x), s), sy: lerp(1, 1.15, s), origin: "left top",
          opacity: s >= 1 ? 0 : 0.85 * shown * (1 - 0.7 * s) });
        ghost.style.opacity = String(s >= 1 ? 0 : 0.85 * shown * (1 - 0.7 * s));
        label.style.opacity = String(shown * (1 - s));
        dropIn(seg.node, span(p, 0.75, 0.95));
      };
    }
    case "split":
      return (p) => {
        const e = ease(span(p, 0.08, 0.85));
        place(h.sub, { dx: -0.3 * G.sub.w * (1 - e), dy: -0.4 * G.sub.h * (1 - e), sx: lerp(0.6, 1, e), sy: lerp(0.6, 1, e), opacity: e, origin: "center" });
      };
    case "sub-grow": {
      const nodes = [...h.subSegs.values()];
      return (p) => nodes.forEach((n, i) => {
        const a = 0.08 + (i * 0.5) / Math.max(1, nodes.length);
        dropIn(n, span(p, a, a + 0.38));
      });
    }
    case "collapse": {
      // The subagent's whole context shrinks into the one block that comes back.
      const seg = [...h.segs.values()].find((s) => s.seg.id === "summary");
      if (!seg) return () => {};
      const ghost = el("rect", { x: G.sub.x, y: G.sub.y, width: G.sub.w, height: G.sub.h, rx: 12, class: "ix-ghost is-sub" }, h.svg);
      return (p) => {
        const s = ease(span(p, 0.05, 0.7));
        place(ghost, { dx: (seg.x - G.sub.x) * s, dy: (G.bar.y - G.sub.y) * s,
          sx: lerp(1, Math.max(0.02, seg.w / G.sub.w), s), sy: lerp(1, G.bar.h / G.sub.h, s), origin: "left top" });
        ghost.style.opacity = String(p < 0.03 || s >= 1 ? 0 : lerp(0.9, 0.6, s));
        dropIn(seg.node, span(p, 0.7, 0.95));
      };
    }
    case "unpack": {
      // The opened package stays: it is part of this step's resting picture.
      const { pkg, chips } = buildPlugin(h, true);
      return (p) => {
        const e = ease(span(p, 0.05, 0.35));
        place(pkg, { sx: lerp(0.8, 1, e), sy: lerp(0.8, 1, e), opacity: e, origin: "center" });
        chips.forEach((c, i) => {
          const u = ease(span(p, 0.3 + i * 0.12, 0.6 + i * 0.12));
          place(c.g, { dy: -30 * (1 - u), opacity: u });
        });
      };
    }
    case "fly": {
      const { chips } = buildPlugin(h, false);
      return (p) => {
        chips.forEach((c, i) => {
          const u = ease(span(p, 0.05 + i * 0.06, 0.6 + i * 0.06));
          place(c.g, { dx: c.dx * u, dy: c.dy * u, opacity: 1 - u });
          c.g.style.opacity = String(1 - u);
        });
        dropFocus(p, 0.7, 0.95);
      };
    }
    case "hook-fire":
      return (p) => { h.hook.style.opacity = p >= 1 ? "" : String(1 - 0.65 * Math.abs(Math.sin(p * Math.PI * 2))); };
    case "toggle-off": {
      // Ghosts of what the plugin added fall out of the bar.
      const before = ctxs.full;
      const scaleX = G.bar.w / h.maxTokens;
      let x = G.bar.x;
      const ghosts = [];
      for (const b of before.always) {
        const w = b.tokens * scaleX;
        if (MECHS.includes(b.mechanism)) ghosts.push(el("rect", { x, y: G.bar.y, width: w - 1.5, height: G.bar.h, rx: 3, class: `ix-seg block role-${b.role}` }, h.svg));
        x += w;
      }
      return (p) => {
        const u = ease(span(p, 0.1, 0.9));
        ghosts.forEach((n) => { place(n, { dy: 30 * u }); n.style.opacity = String(1 - u); });
      };
    }
    default:
      return () => {};
  }
}

/* Wire panel --------------------------------------------------------------------------- */

function renderWire(box, titleEl, step, data, focusEvent) {
  box.replaceChildren();
  const m = data.measured;
  const pre = (content, cls = "") => {
    const p = document.createElement("pre");
    p.className = `ix-wire-text ${cls}`;
    p.textContent = content;
    return p;
  };
  const caption = (content) => {
    const c = document.createElement("p");
    c.className = "ix-wire-caption";
    c.textContent = content;
    return c;
  };
  if (step.wire?.length) {
    titleEl.textContent = "On the wire (recorded)";
    for (const i of step.wire) {
      const w = m.wire[i];
      box.append(caption(w.dir === "out" ? `harness to server: ${w.method}` : `server to harness: reply to ${w.method}`),
        pre(w.line, w.dir === "in" && w.line.includes('"isError": true') ? "is-error" : ""));
    }
    return;
  }
  const effect = step.state.effect;
  if (effect === "condense") {
    titleEl.textContent = "What the script did";
    box.append(caption(`Full test output: ${fmt(m.triage.full_chars)} characters (not sent)`), pre(m.triage.full_text),
      caption(`What failures.py printed: ${fmt(m.triage.condensed_chars)} characters (sent)`), pre(m.triage.condensed_text));
    return;
  }
  if (effect === "unpack") {
    titleEl.textContent = ".claude-plugin/plugin.json";
    box.append(pre(m.plugin.manifest));
    return;
  }
  if (effect === "fly") {
    titleEl.textContent = "Where the parts register";
    box.append(caption("hooks/hooks.json"), pre(m.plugin.hooks_json), caption(".mcp.json"), pre(m.plugin.mcp_json));
    return;
  }
  if (effect === "hook-fire") {
    titleEl.textContent = "The hook, run on each edit (recorded)";
    for (const r of m.hook.runs) box.append(caption(`Edit ${r.file}: exit code ${r.exit_code}, allowed`));
    const b = m.hook.blocked_example;
    box.append(caption(`A weakening edit to ${b.file}: exit code ${b.exit_code}, blocked. The model would see:`), pre(b.stderr, "is-error"));
    return;
  }
  if (step.state.focus === "skill-listing" || (step.state.focus === "skill" && !focusEvent)) {
    titleEl.textContent = "In context on every request";
    box.append(pre(m.skill.listing));
    return;
  }
  if (step.state.focus === "agent-listing") {
    titleEl.textContent = "In context on every request";
    box.append(pre(m.subagent.listing));
    return;
  }
  if (effect === "split" || (step.state.focus === "subagent" && step.state.at === "summary")) {
    titleEl.textContent = "The subagent's system prompt (agents/test-reviewer.md)";
    box.append(pre(m.subagent.system_prompt));
    return;
  }
  if (focusEvent?.show) {
    titleEl.textContent = focusEvent.scripted ? `${focusEvent.label} (scripted)` : `${focusEvent.label} (recorded)`;
    box.append(pre(focusEvent.show));
    return;
  }
  titleEl.textContent = "";
}

/* Lenses ------------------------------------------------------------------------------- */

function lensOn(state) {
  return new Set(state.combo ?? MECHS);
}

function createLenses(data) {
  const els = {
    section: document.getElementById("lens-scene").closest("section"),
    tabs: document.getElementById("lens-tabs"),
    intro: document.getElementById("lens-intro"),
    scene: document.getElementById("lens-scene"),
    status: document.getElementById("lens-status"),
    text: document.getElementById("lens-text"),
    play: document.getElementById("lens-play"),
    back: document.getElementById("lens-back"),
    next: document.getElementById("lens-next"),
    seek: document.getElementById("lens-seek"),
    motion: document.getElementById("lens-motion"),
    wire: document.getElementById("lens-wire"),
    wireTitle: document.getElementById("wire-title"),
    always: document.getElementById("meter-always"),
    conv: document.getElementById("meter-conv"),
    total: document.getElementById("meter-total"),
    sub: document.getElementById("meter-sub"),
    subLabel: document.getElementById("meter-sub-label"),
  };
  const session = data.session;
  const lenses = data.lenses;
  const eventById = new Map(session.events.map((e) => [e.id, e]));

  // The four lenses are one timeline: time k + p is p of the way through step k.
  const flat = [];
  lenses.forEach((lens) => lens.steps.forEach((step, i) => flat.push({ lens, step, i })));
  const starts = lenses.map((lens) => flat.findIndex((f) => f.lens === lens));

  // One horizontal scale for every lens, so block widths are comparable.
  let maxTokens = 1;
  for (const { step } of flat) {
    const c = contextAt(session, step.state.at, lensOn(step.state));
    maxTokens = Math.max(maxTokens, c.alwaysTotal + c.convTotal);
  }

  let player = null;
  const tabs = lenses.map((l, li) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "tab";
    b.id = `lens-tab-${l.id}`;
    b.setAttribute("role", "tab");
    b.setAttribute("aria-controls", "lens-scene");
    b.textContent = l.label;
    b.addEventListener("click", () => player.jumpTo(starts[li]));
    b.addEventListener("keydown", (event) => {
      const d = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!d) return;
      event.preventDefault();
      const to = (li + d + lenses.length) % lenses.length;
      player.jumpTo(starts[to]);
      tabs[to].focus();
    });
    return b;
  });
  els.tabs.replaceChildren(...tabs);

  function describe({ lens, step, i }, ctx) {
    const parts = [`${lens.label} lens, step ${i + 1} of ${lens.steps.length}.`];
    parts.push(ctx.started
      ? `The model's context is ${tokens(ctx.alwaysTotal + ctx.convTotal)}: ${tokens(ctx.alwaysTotal)} on every request and ${tokens(ctx.convTotal)} of conversation.`
      : `Before the first request: ${tokens(ctx.alwaysTotal)} will be sent on every request.`);
    const on = lensOn(step.state);
    parts.push(`Enabled: ${MECHS.filter((m) => on.has(m)).map((m) => MECH_LABEL[m]).join(", ") || "none"}.`);
    if (ctx.subState === "open") parts.push(`The subagent's own context holds ${tokens(ctx.subTotal)}; the main context does not grow while it works.`);
    if (ctx.subState === "done") parts.push("The subagent has finished; only its summary is in the main context.");
    return parts.join(" ");
  }

  let drawn = -1;
  let effect = () => {};

  /** Draw step k at rest, set up its motion, and bring the panel beside it up to date. */
  function drawStep(k) {
    drawn = k;
    G = els.scene.clientWidth < 620 ? TALL : WIDE;
    const at = flat[k];
    const { lens, step } = at;
    const on = lensOn(step.state);
    const ctx = contextAt(session, step.state.at, on);
    const h = drawScene(els.scene, ctx, { focus: step.state.focus, on, maxTokens, lensId: lens.id });
    h.maxTokens = maxTokens;
    setSceneLabel(h.svg, describe(at, ctx));
    const full = contextAt(session, step.state.at, new Set(MECHS));
    effect = buildEffect(step.state.effect, h, step, { full }, data);

    tabs.forEach((b, li) => {
      const selected = lenses[li] === lens;
      b.setAttribute("aria-selected", String(selected));
      b.tabIndex = selected ? 0 : -1;
    });
    els.scene.setAttribute("aria-labelledby", `lens-tab-${lens.id}`);
    els.intro.textContent = lens.intro;
    els.always.textContent = tokens(ctx.alwaysTotal);
    els.conv.textContent = tokens(ctx.convTotal);
    els.total.textContent = tokens(ctx.alwaysTotal + ctx.convTotal);
    const showSub = ctx.subState === "open";
    els.sub.hidden = !showSub;
    els.subLabel.hidden = !showSub;
    els.sub.textContent = tokens(ctx.subTotal);
    renderWire(els.wire, els.wireTitle, step, data, eventById.get(step.state.focus));
  }

  let lastT = 0;
  function render(t) {
    lastT = t;
    // At rest on a whole number, show the step before it as finished.
    let k = Math.max(0, Math.min(flat.length - 1, Math.floor(t)));
    let p = clamp01(t - k);
    if (p === 0 && k > 0) { k -= 1; p = 1; }
    if (k !== drawn) drawStep(k);
    effect(p);
  }

  player = runStagePlayer({
    section: els.section,
    watch: els.scene,
    els: { caption: els.text, status: els.status, play: els.play, prev: els.back, next: els.next, seek: els.seek, motionNote: els.motion },
    mount: (callbacks) => createClock(els.scene, { end: flat.length, render, ...callbacks }),
    caption: (k) => fill(flat[k].step.text, data),
    status: (k) => `Step ${flat[k].i + 1} of ${flat[k].lens.steps.length}`,
    rate: () => 0.45,
  });

  // Crossing the width where the layout changes redraws the current step in the other layout.
  new ResizeObserver(() => {
    if ((els.scene.clientWidth < 620) !== G.tall) { drawn = -1; render(lastT); }
  }).observe(els.scene);

  els.section.addEventListener("keydown", (event) => {
    if (event.key !== " " || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    if (["BUTTON", "INPUT", "A"].includes(event.target.tagName)) return;
    event.preventDefault();
    els.play.click();
  });
}

function renderLegend(list, roles) {
  list.replaceChildren();
  for (const role of roles) {
    const li = document.createElement("li");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", "14");
    svg.setAttribute("height", "14");
    svg.setAttribute("aria-hidden", "true");
    el("rect", { x: 1, y: 1, width: 12, height: 12, rx: 2, class: `ix-seg block role-${role}` }, svg);
    li.append(svg, ROLE_LABEL[role]);
    list.append(li);
  }
}

/* Cost ledger --------------------------------------------------------------------------- */

function createLedger(data) {
  const session = data.session;
  const els = {
    toggles: document.getElementById("ledger-toggles"),
    scale: document.getElementById("ledger-scale"),
    scaleOut: document.getElementById("ledger-scale-out"),
    scene: document.getElementById("ledger-scene"),
    summary: document.getElementById("ledger-summary"),
    breakeven: document.getElementById("ledger-breakeven"),
    requests: document.getElementById("ledger-requests"),
    total: document.getElementById("ledger-total"),
    delta: document.getElementById("ledger-delta"),
    final: document.getElementById("ledger-final"),
    sub: document.getElementById("ledger-sub"),
    partsTitle: document.getElementById("ledger-parts-title"),
    parts: document.getElementById("ledger-parts"),
  };
  const on = new Set(MECHS);
  let scale = 1;
  let selected = -1;
  const fullTokens = data.measured.triage.full_tokens;

  const buttons = {};
  const addToggle = (id, label) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "button";
    b.textContent = label;
    b.addEventListener("click", () => {
      if (id === "plugin") {
        const all = MECHS.every((m) => on.has(m));
        MECHS.forEach((m) => (all ? on.delete(m) : on.add(m)));
      } else if (on.has(id)) on.delete(id);
      else on.add(id);
      selected = -1;
      render();
    });
    buttons[id] = b;
    els.toggles.append(b);
  };
  MECHS.forEach((m) => addToggle(m, MECH_LABEL[m]));
  addToggle("plugin", "Plugin: all three, plus the hook");

  els.scale.addEventListener("input", () => {
    scale = Number(els.scale.value);
    render();
  });

  function breakEven() {
    const others = new Set([...on].filter((m) => m !== "skill"));
    const withSkill = new Set([...others, "skill"]);
    for (let k = 1; k <= 40; k += 1) {
      if (composeDetailed(session, withSkill, k).totalInput <= composeDetailed(session, others, k).totalInput) return k;
    }
    return null;
  }

  function render() {
    for (const m of MECHS) buttons[m].setAttribute("aria-pressed", String(on.has(m)));
    buttons.plugin.setAttribute("aria-pressed", String(MECHS.every((m) => on.has(m))));
    els.scaleOut.textContent = scale === 1
      ? `1x: the practice app as measured (full test output ${tokens(fullTokens)})`
      : `${scale}x the practice app: full test output about ${tokens(fullTokens * scale)}`;

    const d = composeDetailed(session, on, scale);
    const none = composeDetailed(session, new Set(), scale);
    // A fixed vertical scale for this suite size, so toggling never rescales the chart.
    let yMax = 1;
    for (let n = 0; n < 8; n += 1) {
      const combo = new Set(MECHS.filter((_, i) => n & (1 << i)));
      for (const r of composeDetailed(session, combo, scale).requests) yMax = Math.max(yMax, r.total);
    }
    if (selected < 0 || selected >= d.requests.length) selected = d.requests.length - 1;
    drawLedger(els.scene, d, yMax, selected, (i) => { selected = i; render(); });

    els.requests.textContent = String(d.requests.length);
    els.total.textContent = tokens(d.totalInput);
    const delta = d.totalInput - none.totalInput;
    els.delta.textContent = delta === 0 ? "the same" : `${delta > 0 ? "+" : "-"}${tokens(Math.abs(delta))}`;
    els.final.textContent = tokens(d.finalContext);
    els.sub.textContent = on.has("subagent") ? `${tokens(d.subInput)} over ${d.subRequests} requests` : "none";

    const names = { mcp: "the MCP server", skill: "the skill", subagent: "the subagent" };
    const list = MECHS.filter((m) => on.has(m)).map((m) => names[m]);
    const enabled = list.length > 2 ? [`${list.slice(0, -1).join(", ")}, and ${list[list.length - 1]}`]
      : list.length === 2 ? [`${list[0]} and ${list[1]}`] : list;
    const alwaysExt = d.requests[0]?.always.filter((b) => MECHS.includes(b.mechanism)).reduce((a, b) => a + b.tokens, 0) || 0;
    els.summary.textContent = enabled.length
      ? `With ${enabled[0]} enabled, every request carries ${tokens(alwaysExt)} of descriptions and tool definitions before any work happens.`
      : "No extensions: every request carries only the system prompt and the built-in tools.";
    const k = breakEven();
    els.breakeven.textContent = k === 1
      ? "At this setup, the skill already saves more than it costs at the measured test-suite size."
      : k
        ? `The skill pays for itself once the full test output is about ${k}x the practice app's (about ${tokens(fullTokens * k)}). ${scale >= k ? "At this size it saves tokens." : "At this size it still costs more than it saves."}`
        : "Within 40x the practice app, the skill never pays for itself in this setup.";

    const r = d.requests[selected];
    els.partsTitle.textContent = `Request ${selected + 1}: ${tokens(r.total)}`;
    els.parts.replaceChildren(...[...r.always, ...r.conv].map((p) => {
      const li = document.createElement("li");
      li.innerHTML = "";
      const name = document.createElement("span");
      name.textContent = p.label;
      const n = document.createElement("span");
      n.className = "mono";
      n.textContent = fmt(p.tokens);
      li.append(name, n);
      if (p.kind !== "conv" && r.always.includes(p)) li.classList.add("is-always");
      return li;
    }));
  }

  els.scene.closest("section").addEventListener("keydown", (event) => {
    if (event.target.tagName === "INPUT" || event.altKey || event.ctrlKey || event.metaKey) return;
    const n = composeDetailed(session, on, scale).requests.length;
    if (event.key === "ArrowLeft" && selected > 0) { event.preventDefault(); selected -= 1; render(); }
    if (event.key === "ArrowRight" && selected < n - 1) { event.preventDefault(); selected += 1; render(); }
  });

  render();
}

function drawLedger(container, d, yMax, selected, onSelect) {
  const LW = 1000;
  const LH = 380;
  const C = { x: 70, y: 30, w: 900, h: 290 };
  const svg = createScene(container, { width: LW, height: LH, label: "" });
  setSceneInteractive(svg);
  const y = (t) => C.y + C.h - (t / yMax) * C.h;
  el("line", { x1: C.x, y1: C.y + C.h, x2: C.x + C.w, y2: C.y + C.h, class: "axis" }, svg);
  for (const f of [0.5, 1]) {
    el("line", { x1: C.x, y1: y(yMax * f), x2: C.x + C.w, y2: y(yMax * f), class: "gridline" }, svg);
    text(svg, C.x - 8, y(yMax * f) + 4, fmt(yMax * f), { "text-anchor": "end", class: "label-muted mono" });
  }
  text(svg, C.x, C.y - 12, "Tokens in each request of the main conversation", { class: "label-muted" });
  text(svg, C.x + C.w / 2, LH - 14, "Request", { "text-anchor": "middle", class: "label-muted" });
  const slot = C.w / Math.max(d.requests.length, 1);
  const bw = Math.min(54, slot * 0.68);
  d.requests.forEach((r, i) => {
    const cx = C.x + slot * i + slot / 2;
    const g = el("g", { class: `chart-bar${i === selected ? " is-selected" : ""}`, role: "button", tabindex: "-1",
      "aria-label": `Request ${i + 1}: ${tokens(r.total)}, of which ${tokens(r.alwaysTotal)} on every request` }, svg);
    el("rect", { x: cx - slot / 2, y: C.y, width: slot, height: C.h, class: "hit" }, g);
    let base = 0;
    for (const b of r.always) {
      el("rect", { x: cx - bw / 2, y: y(base + b.tokens), width: bw, height: (b.tokens / yMax) * C.h,
        class: `ix-seg block role-${b.role}` }, g);
      base += b.tokens;
    }
    el("rect", { x: cx - bw / 2, y: y(base + r.convTotal), width: bw, height: (r.convTotal / yMax) * C.h, class: "ix-conv" }, g);
    text(g, cx, C.y + C.h + 16, String(i + 1), { "text-anchor": "middle", class: "label-muted mono" });
    g.addEventListener("click", () => onSelect(i));
  });
  setSceneLabel(svg, `Bar chart of ${d.requests.length} requests. Total input ${tokens(d.totalInput)}; the final request is ${tokens(d.finalContext)}. Request ${selected + 1} is selected.`);
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const data = await initSection("inside-extensions");
  if (!data) return;
  fillScenario({
    ...data.scenario,
    facts: data.scenario.facts.map((fact) => ({ ...fact, value: fact.value.replace("{task}", data.task) })),
  });
  document.getElementById("source-note").textContent = data.source_note;
  renderLegend(document.getElementById("lens-legend"), ["system", "tools", "user", "model", "result", "skill", "subagent"]);
  renderLegend(document.getElementById("ledger-legend"), ["system", "tools", "skill", "subagent"]);
  const conv = document.createElement("li");
  conv.innerHTML = '<svg width="14" height="14" aria-hidden="true"><rect x="1" y="1" width="12" height="12" rx="2" class="ix-conv"></rect></svg>';
  conv.append("Conversation so far");
  document.getElementById("ledger-legend").append(conv);
  createLenses(data);
  createLedger(data);
}

main();
