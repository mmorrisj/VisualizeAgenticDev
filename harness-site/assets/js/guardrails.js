/*
  guardrails.js: section 8, Guardrails.

  A. A stage: one risky tool call tried against an instruction, a content
     filter, a harness rule and a sandbox, to show which of them can refuse.
  B. Where each kind of guardrail lives and who enforces it.
  C. How the harness handles one tool call; what a content filter can and
     cannot do; caveats.
  D. Practice: which layer would you rely on.
*/

import { fillScenario, initPage, initSection } from "./common.js";
import { mountGuardrailsStage } from "./guardrails-stage.js";
import { runStagePlayer } from "./stage-player.js";

const byId = (id) => document.getElementById(id);
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? ""));

function node(tag, textValue, cls) {
  const n = document.createElement(tag);
  if (textValue !== undefined) n.textContent = textValue;
  if (cls) n.className = cls;
  return n;
}

/** A list of { title, text } as items with the title in bold. */
function titled(list, items) {
  list.replaceChildren(...items.map((item) => {
    const li = node("li");
    li.append(node("strong", item.title), ` ${item.text}`);
    return li;
  }));
}

function createStage(content) {
  fillScenario(content.scenario);
  byId("guardrails-note").textContent = content.source_note;
  byId("guardrails-legend").replaceChildren(...content.stage.legend.map((entry) => {
    const li = node("li");
    const swatch = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    swatch.setAttribute("width", "12");
    swatch.setAttribute("height", "12");
    swatch.setAttribute("viewBox", "0 0 12 12");
    swatch.setAttribute("aria-hidden", "true");
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    for (const [key, value] of Object.entries({ x: 1, y: 1, width: 10, height: 10, rx: 2 })) rect.setAttribute(key, value);
    rect.setAttribute("class", `gr-packet is-${entry.kind}`);
    swatch.append(rect);
    li.append(swatch, entry.label);
    return li;
  }));

  const events = content.events;
  let stage = null;
  stage = runStagePlayer({
    section: byId("guardrails-scene").closest(".stage"),
    els: {
      caption: byId("guardrails-caption"), status: byId("guardrails-status"), play: byId("guardrails-play"),
      prev: byId("guardrails-prev"), next: byId("guardrails-next"), seek: byId("guardrails-seek"), motionNote: byId("guardrails-motion"),
    },
    mount: (callbacks) => { stage = mountGuardrailsStage(byId("guardrails-scene"), content, callbacks); return stage; },
    caption: (k) => stage.plan.caption(k),
    status: (k) => `Step ${k + 1} of ${events.length}`,
    rate: () => 0.36,
  });
}

function createLayers(content) {
  const layers = content.layers;
  byId("layers-title").textContent = layers.title;
  byId("layers-intro").textContent = layers.intro;
  const head = node("tr");
  for (const column of layers.columns) {
    const th = node("th", column);
    th.scope = "col";
    head.append(th);
  }
  byId("layers-head").replaceChildren(head);
  byId("layers-body").replaceChildren(...layers.rows.map((cells) => {
    const row = node("tr");
    cells.forEach((cell, i) => {
      const td = node(i === 0 ? "th" : "td", cell);
      if (i === 0) td.scope = "row";
      row.append(td);
    });
    return row;
  }));
}

function createGuidance(content) {
  const { handling, filtering, caveats } = content;
  byId("handling-title").textContent = handling.title;
  byId("handling-intro").textContent = handling.intro;
  titled(byId("handling-steps"), handling.steps);
  byId("handling-note").textContent = handling.note;

  byId("filtering-title").textContent = filtering.title;
  byId("filtering-intro").textContent = filtering.intro;
  byId("can-title").textContent = filtering.can_title;
  byId("cannot-title").textContent = filtering.cannot_title;
  titled(byId("can-list"), filtering.can);
  titled(byId("cannot-list"), filtering.cannot);
  byId("filtering-note").textContent = filtering.note;

  byId("caveats-title").textContent = caveats.title;
  byId("caveats-intro").textContent = caveats.intro;
  titled(byId("caveats-list"), caveats.items);
}

function createPractice(content) {
  const practice = content.practice;
  byId("practice-title").textContent = practice.title;
  byId("practice-intro").textContent = practice.intro;
  const score = byId("practice-score");
  const picks = {};
  const renderScore = () => {
    const answered = Object.keys(picks).length;
    const matched = practice.items.filter((item) => picks[item.id] === item.answer).length;
    score.textContent = answered ? fill(practice.score, { matched, answered, left: practice.items.length - answered }) : "";
  };
  byId("practice-list").replaceChildren(...practice.items.map((item, i) => {
    const li = node("li", undefined, "panel practice-item");
    const group = node("div", undefined, "choices");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", `Choice for requirement ${i + 1}`);
    const feedback = node("p", undefined, "feedback");
    feedback.setAttribute("aria-live", "polite");
    for (const [id, label] of Object.entries(practice.choices)) {
      const button = node("button", label, "chapter");
      button.type = "button";
      button.addEventListener("click", () => {
        picks[item.id] = id;
        group.querySelectorAll("button").forEach((other) => other.setAttribute("aria-pressed", String(other === button)));
        const right = id === item.answer;
        feedback.className = `feedback ${right ? "is-right" : "is-wrong"}`;
        feedback.replaceChildren(node("strong", right ? practice.right : practice.wrong), item.explanation);
        renderScore();
      });
      group.append(button);
    }
    li.append(node("p", `${i + 1}. ${item.text}`, "scenario-text"), group, feedback);
    return li;
  }));
}

async function main() {
  initPage();
  const content = await initSection("guardrails");
  if (!content) return;
  createStage(content);
  createLayers(content);
  createGuidance(content);
  createPractice(content);
}

main();
