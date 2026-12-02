/*
  discovery.js: the "Finding the right data" section.

  The page draws recorded sessions of the Dataset Discovery Challenge's
  engine (content/discovery-results.json). It runs nothing.

  - The narrative puts three tool designs side by side on one question.
  - The sandbox lets a student change three settings and a question, and
    shows the recorded session for that choice.

  Every session is drawn the same way: as a budget. Each request adds its
  whole input to the total sent so far, and the engine stops the session
  when that total passes the limit. The pure logic lives in
  discovery-model.js.
*/

import { initPage, initSection, loadContent, showLoadError } from "./common.js";
import { BLOCK, el, text, createScene, legendSwatch, animate } from "./scene.js";
import { createScrolly } from "./scrolly.js";
import {
  PARTS, PART_ROLE, answerText, budgetSegments, callText, callsUpTo, compareKey, fill, inputSoFar, narrativeVars,
  received, sandboxVars, sessionById, sessionFor,
} from "./discovery-model.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");
const STEP = BLOCK.size + BLOCK.gap;

/* One budget ---------------------------------------------------------------------- */

/**
 * Draw one session's budget: blocks stacked upward from a baseline, a limit
 * line at the height of the whole budget, and a few lines of text.
 *
 * `upto` is how many requests are shown; `before` is how many were shown a
 * moment ago, so only the new blocks are returned in `fresh` for the caller
 * to fade in. Returns a sentence describing what was drawn.
 */
function drawBudget(g, { results, content, session, upto, before, x, baseline, perRow, textX, textY, heading }) {
  const perBlock = content.tokens_per_block;
  const limitBlocks = Math.round(results.limits.max_input_tokens / perBlock);
  const limitY = baseline - Math.ceil(limitBlocks / perRow) * STEP;
  const pileWidth = perRow * STEP - BLOCK.gap;
  el("line", { class: "limit-line", x1: x - 4, y1: limitY - 1, x2: x + pileWidth + 4, y2: limitY - 1 }, g);
  el("line", { class: "axis", x1: x - 4, y1: baseline + 1, x2: x + pileWidth + 4, y2: baseline + 1 }, g);

  const fresh = [];
  const alreadyDrawn = budgetSegments(session, before, perBlock).reduce((n, s) => n + s.blocks, 0);
  let index = 0;
  for (const segment of budgetSegments(session, upto, perBlock)) {
    for (let b = 0; b < segment.blocks; b += 1) {
      const block = el("rect", {
        class: `block role-${segment.role}`,
        x: x + (index % perRow) * STEP, y: baseline - (Math.floor(index / perRow) + 1) * STEP + BLOCK.gap,
        width: BLOCK.size, height: BLOCK.size, rx: 2,
      }, g);
      if (index >= alreadyDrawn) fresh.push(block);
      index += 1;
    }
  }

  // How far the session has got, in words: a pile is too narrow for a whole sentence per line.
  const finished = upto === session.requests;
  const requests = upto === 0 ? content.scene.no_requests
    : upto === 1 ? content.scene.one_request
    : fill(content.scene.requests, { requests: upto });
  const input = fill(content.scene.input, { input: fmt(inputSoFar(session, upto)) });
  const outcome = finished ? answerText(session, content, results) : upto === 0 ? "" : content.scene.running;
  const lines = upto === 0 ? [requests] : [requests, input];
  lines.forEach((line, i) => text(g, textX, textY + i * 16, line, { class: "mono", "font-size": 12 }));
  outcome.split(/(?<=\.) /).filter(Boolean).forEach((sentence, i) => {
    text(g, textX, textY + 36 + i * 16, sentence,
      { class: `label-strong discovery-outcome is-${finished ? session.outcome : "running"}`, "font-size": 12 });
  });
  return { fresh, limitY, summary: `${heading ? `${heading}: ` : ""}${lines.join(", ")}${outcome ? `. ${outcome}` : "."}` };
}

function fadeIn(blocks) {
  // With reduced motion animate() jumps straight to the end state.
  blocks.forEach((block) => animate(block, [{ opacity: 0 }, { opacity: 1 }], { duration: 260 }));
}

function limitLabel(svg, x, y, content, results) {
  text(svg, x, y, fill(content.scene.limit, { limit: fmt(results.limits.max_input_tokens) }),
    { class: "limit-label", "text-anchor": "end" });
}

function renderLegend(list, content) {
  list.replaceChildren();
  for (const part of PARTS) {
    const li = document.createElement("li");
    li.append(legendSwatch(PART_ROLE[part]), content.legend[part]);
    list.append(li);
  }
}

/* Narrative: three budgets side by side ------------------------------------------- */

const NARRATIVE = { width: 780, height: 286, column: 260, perRow: 20, baseline: 204, left: 10 };

function drawNarrative(container, { results, content, sessions, counts, previous }) {
  const svg = createScene(container, { width: NARRATIVE.width, height: NARRATIVE.height, label: "" });
  const summaries = [];
  let limitY = 0;
  content.narrative.designs.forEach((design, k) => {
    const x = NARRATIVE.left + k * NARRATIVE.column;
    const g = el("g", { class: "discovery-budget" }, svg);
    text(g, x, 14, design.label, { class: "label-strong", "font-size": 13 });
    text(g, x, 30, design.sub, { class: "label-muted", "font-size": 12 });
    const drawn = drawBudget(g, {
      results, content, session: sessions[design.key], upto: counts[design.key],
      before: previous ? previous[design.key] : counts[design.key],
      x, baseline: NARRATIVE.baseline, perRow: NARRATIVE.perRow, textX: x, textY: NARRATIVE.baseline + 20,
      heading: `${design.label}, ${design.sub}`,
    });
    summaries.push(drawn.summary);
    limitY = drawn.limitY;
    fadeIn(drawn.fresh);
  });
  limitLabel(svg, NARRATIVE.width - 6, limitY - 7, content, results);
  svg.setAttribute("aria-label", `${content.scene.label} ${summaries.join(" ")}`);
}

/** The panel under the narrative scene: the text a tool returned, or the agent's last message. */
function renderReceived(panel) {
  document.getElementById("received-heading").textContent = panel.heading;
  document.getElementById("received-call").textContent = panel.call;
  const box = document.getElementById("received-text");
  box.textContent = panel.text;
  box.scrollTop = 0;
  document.getElementById("received-size").textContent = panel.size;
}

function initNarrative(results, content, vars) {
  const narrative = content.narrative;
  const sessions = Object.fromEntries(narrative.designs.map((d) => [d.key, sessionById(results, d.id, narrative.question)]));
  const designIdFor = Object.fromEntries(narrative.designs.map((d) => [d.key, d.id]));
  document.getElementById("narrative-question").textContent = vars.question;
  renderLegend(document.getElementById("narrative-legend"), content);

  const stepsBox = document.getElementById("narrative-steps");
  stepsBox.replaceChildren();
  for (const step of content.steps) {
    const wrap = document.createElement("div");
    wrap.className = "step";
    const card = document.createElement("div");
    card.className = "step-card";
    const p = document.createElement("p");
    p.textContent = fill(step.text, vars);
    card.append(p);
    wrap.append(card);
    stepsBox.append(wrap);
  }

  const scene = document.getElementById("narrative-scene");
  const countsAt = (i) => Object.fromEntries(Object.entries(content.steps[i].state.shown)
    .map(([key, shown]) => [key, shown === "all" ? sessions[key].requests : shown]));
  let last = -1;
  const prev = document.getElementById("narrative-prev");
  const next = document.getElementById("narrative-next");
  createScrolly({
    steps: [...stepsBox.children],
    prev,
    next,
    status: document.getElementById("narrative-status"),
    onStep: (i) => {
      // The scene is rebuilt from the step alone, so Back restores it exactly.
      // Blocks fade in only when the narrative moves forward by one step.
      drawNarrative(scene, {
        results, content, sessions, counts: countsAt(i),
        previous: i === last + 1 && last >= 0 ? countsAt(last) : null,
      });
      const receive = content.steps[i].state.receive;
      renderReceived(received(results, content, narrative.question,
        receive && { ...receive, design: designIdFor[receive.design] }));
      last = i;
    },
  });
  stepKeys(scene.closest("section"), prev, next);
}

/** Desktop shortcut: the arrow keys step while focus is inside `section`. */
function stepKeys(section, prev, next) {
  section.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    // Leave the arrow keys to scrollable text when it has focus.
    if (event.target.tagName === "PRE") return;
    if (event.key === "ArrowRight" && !next.disabled) { event.preventDefault(); next.click(); }
    if (event.key === "ArrowLeft" && !prev.disabled) { event.preventDefault(); prev.click(); }
  });
}

/* Predict, then reveal ------------------------------------------------------------- */

function initPredict(content, vars) {
  const predict = content.predict;
  document.getElementById("predict-question").textContent = fill(predict.question_text, vars);
  const choices = document.getElementById("predict-choices");
  const reveal = document.getElementById("predict-reveal");
  choices.replaceChildren();
  predict.choices.forEach((choice) => {
    const label = fill(choice, vars);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button";
    button.textContent = label;
    button.addEventListener("click", () => {
      for (const b of choices.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === button));
      reveal.textContent = `You guessed: ${label}. ${fill(predict.reveal, vars)}`;
    });
    choices.append(button);
  });
}

/* Sandbox: one budget, chosen by the student --------------------------------------- */

const SANDBOX = { width: 780, height: 150, perRow: 40, baseline: 116, left: 10, textX: 510 };

function initSandbox(results, content) {
  const sandbox = content.sandbox;
  const questions = Object.fromEntries(results.questions.map((q) => [q.id, q]));
  const scene = document.getElementById("sandbox-scene");
  const els = Object.fromEntries(["sandbox-question", "sandbox-status", "sandbox-prev", "sandbox-next", "sandbox-first",
    "sandbox-all", "panel-design", "panel-explain", "panel-outcome", "panel-readouts", "panel-calls-heading", "panel-calls",
    "panel-final-heading", "panel-final", "panel-expected"].map((id) => [id, document.getElementById(id)]));
  document.getElementById("sandbox-intro").textContent = sandbox.intro;
  renderLegend(document.getElementById("sandbox-legend"), content);
  els["panel-calls-heading"].textContent = sandbox.calls_heading;
  els["panel-final-heading"].textContent = sandbox.final_heading;

  let chosen = { ...sandbox.default };
  let upto = 0;
  const settingsOf = (c) => ({ results: c.results, shows_notes: c.shows_notes, has_notes: c.has_notes });
  const current = () => sessionFor(results, settingsOf(chosen), chosen.question);

  // Controls: one labelled group of buttons per setting. The pressed button is the current value.
  const groups = [
    ["question", results.questions.map((q) => ({ value: q.id, label: sandbox.controls.question.kinds[q.kind] }))],
    ...["results", "shows_notes", "has_notes"].map((id) => [id, sandbox.controls[id].options]),
  ];
  const buttons = [];
  const controls = document.getElementById("sandbox-controls");
  controls.replaceChildren();
  for (const [id, options] of groups) {
    const group = document.createElement("div");
    group.className = "discovery-control";
    group.setAttribute("role", "group");
    const label = document.createElement("span");
    label.className = "discovery-control-label";
    label.id = `control-${id}`;
    label.textContent = sandbox.controls[id].label;
    group.setAttribute("aria-labelledby", label.id);
    const row = document.createElement("div");
    row.className = "choices";
    for (const option of options) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button";
      button.textContent = option.label;
      button.addEventListener("click", () => choose(id, option.value));
      buttons.push({ id, value: option.value, button });
      row.append(button);
    }
    group.append(label, row);
    controls.append(group);
  }

  function readout(label, value) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.textContent = value;
    els["panel-readouts"].append(dt, dd);
  }

  /** Everything about the chosen session that does not depend on the request being shown. */
  function renderSession(explanation) {
    const session = current();
    const vars = sandboxVars(results, session);
    for (const { id, value, button } of buttons) button.setAttribute("aria-pressed", String(chosen[id] === value));
    els["sandbox-question"].textContent = questions[chosen.question].text;
    els["panel-design"].textContent = ["results", "shows_notes", "has_notes"]
      .map((id) => sandbox.controls[id].options.find((o) => o.value === chosen[id]).label).join(" / ");
    els["panel-explain"].textContent = explanation;

    els["panel-readouts"].replaceChildren();
    // The outcome is a sentence, too long for the readout grid; it gets a line of its own.
    els["panel-outcome"].textContent = `${sandbox.readouts.outcome}: ${answerText(session, content, results)}`;
    readout(sandbox.readouts.requests, String(session.requests));
    readout(sandbox.readouts.input, vars.input);
    readout(sandbox.readouts.results, vars.results_tokens);
    readout(sandbox.readouts.largest, fill(sandbox.largest, vars));

    // A session that stopped has no last message; say why instead of leaving a gap.
    els["panel-final"].textContent = session.final_message || answerText(session, content, results);
    els["panel-final"].scrollTop = 0;
    const wrong = session.outcome === "trap" || session.outcome === "wrong";
    els["panel-expected"].textContent = wrong ? fill(sandbox.expected, vars) : "";
    els["panel-expected"].hidden = !wrong;
  }

  /** The scene, the status line and the tool calls for the request being shown. */
  function renderRequest(before) {
    const session = current();
    const svg = createScene(scene, { width: SANDBOX.width, height: SANDBOX.height, label: "" });
    const drawn = drawBudget(el("g", { class: "discovery-budget" }, svg), {
      results, content, session, upto, before,
      x: SANDBOX.left, baseline: SANDBOX.baseline, perRow: SANDBOX.perRow, textX: SANDBOX.textX, textY: 44, heading: "",
    });
    limitLabel(svg, SANDBOX.left + SANDBOX.perRow * STEP, drawn.limitY - 7, content, results);
    svg.setAttribute("aria-label", `${content.scene.sandbox_label} ${drawn.summary}`);
    fadeIn(drawn.fresh);

    const request = session.per_request[upto - 1];
    els["sandbox-status"].textContent = fill(sandbox.status, { n: upto, requests: session.requests, total: fmt(request.total) });
    els["sandbox-prev"].disabled = upto <= 1;
    els["sandbox-first"].disabled = upto <= 1;
    els["sandbox-next"].disabled = upto >= session.requests;
    els["sandbox-all"].disabled = upto >= session.requests;

    const list = els["panel-calls"];
    list.replaceChildren();
    const calls = callsUpTo(session, upto);
    if (!calls.length) {
      const li = document.createElement("li");
      li.textContent = sandbox.no_calls;
      list.append(li);
    }
    for (const call of calls) {
      const li = document.createElement("li");
      const name = document.createElement("span");
      name.className = "mono";
      name.textContent = callText(call);
      const size = document.createElement("span");
      size.className = "note";
      const sizeText = fill(call.cut ? sandbox.call_cut : sandbox.call_size, { chars: fmt(call.result_chars) });
      size.textContent = ` ${sizeText}${call.failed ? `, ${sandbox.call_failed}` : ""}`;
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = sandbox.excerpt_label;
      const pre = document.createElement("pre");
      pre.className = "wire";
      pre.textContent = call.excerpt + (call.excerpt.length < call.result_chars ? content.received.more : "");
      details.append(summary, pre);
      li.append(name, size, details);
      list.append(li);
    }
  }

  function show(next) {
    const before = Math.min(upto, next);
    upto = next;
    renderRequest(before);
  }

  function choose(id, value) {
    if (chosen[id] === value) return;
    const before = { settings: settingsOf(chosen), session: current() };
    chosen = { ...chosen, [id]: value };
    const session = current();
    const vars = sandboxVars(results, session);
    const outcome = fill(sandbox.explain[session.outcome], vars);
    // A new question starts afresh. A changed setting is compared with what it replaced,
    // and an unchanged outcome is said out loud, with its reason.
    const comparison = id === "question" ? ""
      : `${fill(sandbox.compare[compareKey(before, { settings: settingsOf(chosen), session }, questions[chosen.question])], vars)} `;
    renderSession(`${comparison}${outcome}`);
    upto = session.requests;
    renderRequest(upto);
  }

  els["sandbox-prev"].addEventListener("click", () => show(upto - 1));
  els["sandbox-next"].addEventListener("click", () => show(upto + 1));
  els["sandbox-first"].addEventListener("click", () => show(1));
  els["sandbox-all"].addEventListener("click", () => show(current().requests));
  stepKeys(scene.closest("section"), els["sandbox-prev"], els["sandbox-next"]);

  const first = current();
  renderSession(fill(sandbox.explain[first.outcome], sandboxVars(results, first)));
  upto = first.requests;
  renderRequest(upto);
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("discovery");
  if (!content) return;
  let results;
  try {
    results = await loadContent("discovery-results");
  } catch (error) {
    showLoadError(error);
    return;
  }

  const vars = narrativeVars(results, content);
  document.getElementById("source-note").textContent = content.source_note;
  document.getElementById("scope-note").textContent = fill(content.scope_note, vars);
  document.querySelectorAll("[data-content='block-scale']").forEach((node) => {
    node.textContent = fill(content.block_scale, vars);
  });

  // The agent is a script until a real study is imported; say so while that is true.
  const banner = document.getElementById("agent-banner");
  if (results.agent.kind === "mock") {
    banner.textContent = content.banner;
    banner.hidden = false;
  }

  initNarrative(results, content, vars);
  initPredict(content, vars);
  initSandbox(results, content);
}

main();
