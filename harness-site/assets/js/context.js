/*
  context.js: the context window section.

  1. Replay: Module 3 Lab B, measured by running the course's mini-harness.
     It is drawn by context-stage.js as a stage that plays by itself.
  2. Lab A: what an instructions file costs across a session (measured).
*/

import { fillScenario, initPage, initSection } from "./common.js";
import { el, text, createScene, renderLegend } from "./scene.js";
import { mountContextStage } from "./context-stage.js";
import { runStagePlayer } from "./stage-player.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");
const pct = (part, whole) => `${Math.round((100 * part) / Math.max(whole, 1))}%`;

/* 1. Replay ------------------------------------------------------------------------- */

function createReplay(replay) {
  const reqs = replay.requests;
  const call = document.getElementById("replay-call");
  runStagePlayer({
    section: document.getElementById("replay-scene").closest(".stage"),
    els: {
      caption: document.getElementById("replay-caption"),
      status: document.getElementById("replay-status"),
      play: document.getElementById("replay-play"),
      prev: document.getElementById("replay-prev"),
      next: document.getElementById("replay-next"),
      seek: document.getElementById("replay-seek"),
      motionNote: document.getElementById("replay-motion"),
    },
    mount: (callbacks) => mountContextStage(document.getElementById("replay-scene"), replay, callbacks),
    caption: (k) => reqs[k].caption,
    status: (k) => {
      call.textContent = reqs[k].call ? `Then the model asks for: ${reqs[k].call}` : "Then the model answers, and the session ends.";
      return `Request ${reqs[k].n} of ${reqs.length}${reqs[k].compacted ? ": compaction" : ""}`;
    },
    // A compacting request has more to show, so it plays more slowly.
    rate: (k) => (reqs[k].compacted ? 0.3 : 0.55),
  });
}

/* 2. Lab A -------------------------------------------------------------------------- */

function drawLabA(lab) {
  const runs = lab.runs;
  const max = Math.max(...runs.map((r) => r.session_total));
  const W = 900, rowH = 64, top = 28, left = 190, right = 120;
  const svg = createScene(document.getElementById("laba-scene"), {
    width: W, height: top + rowH * runs.length + 34,
    label: "Total input over a five-request session. " + runs.map((r) =>
      `${r.label}: ${fmt(r.session_total)} tokens, of which the instructions file is ${fmt(r.instructions_tokens * r.requests)}.`).join(" "),
  });
  const scale = (W - left - right) / max;
  text(svg, left, 16, "Input tokens across the whole session (5 requests)", { class: "label-muted" });
  runs.forEach((r, i) => {
    const y = top + i * rowH + 10;
    const instr = r.instructions_tokens * r.requests;
    text(svg, left - 12, y + 18, r.label, { "text-anchor": "end", class: "label-strong" });
    text(svg, left - 12, y + 36, r.lines ? `${r.lines} lines, ${fmt(r.instructions_tokens)} tokens` : "nothing loaded", { "text-anchor": "end", class: "label-muted" });
    el("rect", { class: "block role-system", x: left, y, width: (r.session_total - instr) * scale, height: 30, rx: 3 }, svg);
    if (instr) el("rect", { class: "block role-instructions", x: left + (r.session_total - instr) * scale, y, width: instr * scale, height: 30, rx: 3 }, svg);
    text(svg, left + r.session_total * scale + 10, y + 20, `${fmt(r.session_total)}`, { class: "mono label-strong" });
    if (instr) {
      text(svg, left + r.session_total * scale + 10, y + 38, `${pct(instr, r.session_total)} instructions`, { class: "label-muted" });
    }
  });
  renderLegend(document.getElementById("laba-legend"), ["system", "instructions"]);
  const legendItems = document.querySelectorAll("#laba-legend li");
  legendItems[0].lastChild.textContent = "Everything else";
  legendItems[1].lastChild.textContent = "Instructions file, sent on every request";
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("context");
  if (!content) return;

  for (const [id, part] of [["replay", content.replay], ["laba", content.lab_a]]) {
    document.getElementById(`${id}-title`).textContent = part.title;
    if (part.intro) document.getElementById(`${id}-intro`).textContent = part.intro;
  }
  fillScenario(content.scenario);
  document.getElementById("source-note").textContent = content.source_note;
  const legendRoles = ["system", "tools", "instructions", "model", "result", "summary"];
  document.querySelectorAll(".context-legend").forEach((list) => {
    renderLegend(list, legendRoles);
    list.querySelectorAll("li")[3].lastChild.textContent = "Conversation";
    list.querySelectorAll("li")[5].lastChild.textContent = "Removed by compaction";
  });

  createReplay(content.replay);
  drawLabA(content.lab_a);
}

if (document.getElementById("replay-scene")) main();
