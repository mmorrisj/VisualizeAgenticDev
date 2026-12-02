/*
  discovery.js: the "Finding the right data" section.

  The page draws recorded sessions of the Dataset Discovery Challenge's
  engine (content/discovery-results.json). It runs nothing.

  The narrative puts three tool designs side by side on one question. Each
  column is a session's budget: every request adds its whole input to the
  total sent so far, and the engine stops the session when that total
  passes the limit. The pure logic lives in discovery-model.js.
*/

import { initPage, initSection, loadContent, showLoadError } from "./common.js";
import { BLOCK, el, text, createScene, legendSwatch, animate } from "./scene.js";
import { createScrolly } from "./scrolly.js";
import {
  PARTS, PART_ROLE, answerText, budgetSegments, fill, inputSoFar, narrativeVars, received, sessionById,
} from "./discovery-model.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");

/* Scene ------------------------------------------------------------------------- */

// Three columns. Blocks stack upward from the baseline, so a taller pile is a
// more expensive session and the limit is a line the pile can cross.
const SCENE = { width: 780, height: 286, column: 260, perRow: 20, baseline: 204, left: 10 };
const STEP = BLOCK.size + BLOCK.gap;

/** How many requests of a session a narrative step shows: a number, or "all". */
function shownRequests(session, shown) {
  return shown === "all" ? session.requests : shown;
}

/**
 * Draw the three budgets for one narrative step.
 * `previous` is the request counts drawn before this step, so only the blocks
 * that are new fade in. Passing null draws everything without motion.
 */
function drawBudgets(container, { results, content, sessions, counts, previous }) {
  const perBlock = content.tokens_per_block;
  const limitBlocks = Math.round(results.limits.max_input_tokens / perBlock);
  const limitY = SCENE.baseline - Math.ceil(limitBlocks / SCENE.perRow) * STEP;
  const svg = createScene(container, { width: SCENE.width, height: SCENE.height, label: "" });
  const summary = [];
  const fresh = [];

  content.narrative.designs.forEach((design, k) => {
    const session = sessions[design.key];
    const upto = counts[design.key];
    const before = previous ? previous[design.key] : upto;
    const x = SCENE.left + k * SCENE.column;
    const g = el("g", { class: "discovery-budget" }, svg);

    text(g, x, 14, design.label, { class: "label-strong", "font-size": 13 });
    text(g, x, 30, design.sub, { class: "label-muted", "font-size": 12 });

    // The limit: a line across the column at the height of the whole budget.
    const pileWidth = SCENE.perRow * STEP - BLOCK.gap;
    el("line", { class: "limit-line", x1: x - 4, y1: limitY - 1, x2: x + pileWidth + 4, y2: limitY - 1 }, g);
    el("line", { class: "axis", x1: x - 4, y1: SCENE.baseline + 1, x2: x + pileWidth + 4, y2: SCENE.baseline + 1 }, g);

    let index = 0;
    const alreadyDrawn = budgetSegments(session, before, perBlock).reduce((n, s) => n + s.blocks, 0);
    for (const segment of budgetSegments(session, upto, perBlock)) {
      for (let b = 0; b < segment.blocks; b += 1) {
        const col = index % SCENE.perRow;
        const row = Math.floor(index / SCENE.perRow);
        const block = el("rect", {
          class: `block role-${segment.role}`,
          x: x + col * STEP, y: SCENE.baseline - (row + 1) * STEP + BLOCK.gap,
          width: BLOCK.size, height: BLOCK.size, rx: 2,
        }, g);
        if (index >= alreadyDrawn) fresh.push(block);
        index += 1;
      }
    }

    // Under the pile: how far the session has got, in words.
    const finished = upto === session.requests;
    const requests = upto === 0 ? content.scene.no_requests
      : upto === 1 ? content.scene.one_request
      : fill(content.scene.requests, { requests: upto });
    const input = fill(content.scene.input, { input: fmt(inputSoFar(session, upto)) });
    const outcome = finished ? answerText(session, content, results) : upto === 0 ? "" : content.scene.running;
    // One short line each: a column is too narrow for a whole sentence.
    const lines = upto === 0 ? [requests] : [requests, input];
    lines.forEach((line, i) => text(g, x, SCENE.baseline + 20 + i * 16, line, { class: "mono", "font-size": 12 }));
    outcome.split(/(?<=\.) /).filter(Boolean).forEach((sentence, i) => {
      text(g, x, SCENE.baseline + 56 + i * 16, sentence,
        { class: `label-strong discovery-outcome is-${finished ? session.outcome : "running"}`, "font-size": 12 });
    });
    summary.push(`${design.label}, ${design.sub}: ${upto === 0 ? requests : `${requests}, ${input}`}${outcome ? `. ${outcome}` : "."}`);
  });

  text(svg, SCENE.width - 6, limitY - 7, fill(content.scene.limit, { limit: fmt(results.limits.max_input_tokens) }),
    { class: "limit-label", "text-anchor": "end" });
  svg.setAttribute("aria-label", `${content.scene.label} ${summary.join(" ")}`);

  // New blocks arrive; with reduced motion animate() jumps to the end state.
  fresh.forEach((block) => animate(block, [{ opacity: 0 }, { opacity: 1 }], { duration: 260 }));
}

function renderLegend(list, content) {
  list.replaceChildren();
  for (const part of PARTS) {
    const li = document.createElement("li");
    li.append(legendSwatch(PART_ROLE[part]), content.legend[part]);
    list.append(li);
  }
}

/** The panel under the scene: the text a tool returned, or the agent's last message. */
function renderReceived(panel) {
  document.getElementById("received-heading").textContent = panel.heading;
  document.getElementById("received-call").textContent = panel.call;
  const box = document.getElementById("received-text");
  box.textContent = panel.text;
  box.scrollTop = 0;
  document.getElementById("received-size").textContent = panel.size;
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
  const narrative = content.narrative;
  const sessions = Object.fromEntries(narrative.designs.map((d) => [d.key, sessionById(results, d.id, narrative.question)]));
  const designIdFor = Object.fromEntries(narrative.designs.map((d) => [d.key, d.id]));

  document.getElementById("source-note").textContent = content.source_note;
  document.getElementById("scope-note").textContent = fill(content.scope_note, vars);
  document.querySelectorAll("[data-content='block-scale']").forEach((node) => {
    node.textContent = fill(content.block_scale, vars);
  });
  document.getElementById("narrative-question").textContent = vars.question;
  renderLegend(document.getElementById("narrative-legend"), content);

  // The agent is a script until a real study is imported; say so while that is true.
  const banner = document.getElementById("agent-banner");
  if (results.agent.kind === "mock") {
    banner.textContent = content.banner;
    banner.hidden = false;
  }

  // Narrative ------------------------------------------------------------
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
  const countsAt = (i) => Object.fromEntries(
    Object.entries(content.steps[i].state.shown).map(([key, shown]) => [key, shownRequests(sessions[key], shown)]));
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
      drawBudgets(scene, {
        results, content, sessions, counts: countsAt(i),
        previous: i === last + 1 && last >= 0 ? countsAt(last) : null,
      });
      const receive = content.steps[i].state.receive;
      renderReceived(received(results, content, narrative.question,
        receive && { ...receive, design: designIdFor[receive.design] }));
      last = i;
    },
  });

  // Desktop shortcut: the arrow keys step while focus is in the walkthrough.
  scene.closest("section").addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    // Leave the arrow keys to the scrollable result text when it has focus.
    if (event.target.id === "received-text") return;
    if (event.key === "ArrowRight" && !next.disabled) { event.preventDefault(); next.click(); }
    if (event.key === "ArrowLeft" && !prev.disabled) { event.preventDefault(); prev.click(); }
  });
}

main();
