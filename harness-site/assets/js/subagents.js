/*
  subagents.js: section 7, Subagents.

  A. A stage: a main conversation hands two reading jobs to subagents, each
     with its own window, and gets two summaries back.
  B. What that cost, worked out from the same numbers, next to a small job
     where delegating costs more.
  C. When to delegate and when not to; how to write a brief; caveats.
  D. Practice: delegate or keep.
*/

import { fillScenario, initPage, initSection } from "./common.js";
import { fmt, mountSubagentsStage } from "./subagents-stage.js";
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
  byId("subagents-note").textContent = content.source_note;
  byId("subagents-legend").replaceChildren(...content.stage.legend.map((entry) => {
    const li = node("li");
    const swatch = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    swatch.setAttribute("width", "12");
    swatch.setAttribute("height", "12");
    swatch.setAttribute("viewBox", "0 0 12 12");
    swatch.setAttribute("aria-hidden", "true");
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    for (const [key, value] of Object.entries({ x: 1, y: 1, width: 10, height: 10, rx: 2 })) rect.setAttribute(key, value);
    rect.setAttribute("class", entry.role === "report" ? "sa-report" : `role-${entry.role}`);
    swatch.append(rect);
    li.append(swatch, entry.label);
    return li;
  }));

  const events = content.events;
  let stage = null;
  stage = runStagePlayer({
    section: byId("subagents-scene").closest(".stage"),
    els: {
      caption: byId("subagents-caption"), status: byId("subagents-status"), play: byId("subagents-play"),
      prev: byId("subagents-prev"), next: byId("subagents-next"), seek: byId("subagents-seek"), motionNote: byId("subagents-motion"),
    },
    mount: (callbacks) => { stage = mountSubagentsStage(byId("subagents-scene"), content, callbacks); return stage; },
    caption: (k) => stage.plan.caption(k),
    status: (k) => `Step ${k + 1} of ${events.length}`,
    rate: (k) => (events[k].kind === "read" ? 0.3 : 0.4),
  });
  return stage.plan;
}

function createCost(content, plan) {
  const cost = content.cost;
  const { session, small } = plan.cost;
  byId("cost-title").textContent = cost.title;
  byId("cost-intro").textContent = cost.intro;
  const head = node("tr");
  for (const column of cost.columns) {
    const th = node("th", column);
    th.scope = "col";
    head.append(th);
  }
  byId("cost-head").replaceChildren(head);
  const rows = [
    [cost.rows.peak, session.peakWithout, session.peakWith],
    [cost.rows.total, session.totalWithout, session.totalWith],
    [cost.rows.small, small.totalWithout, small.totalWith],
  ];
  byId("cost-body").replaceChildren(...rows.map(([label, kept, delegated]) => {
    const row = node("tr");
    const name = node("th", label);
    name.scope = "row";
    const cells = [kept, delegated].map((value) => node("td", fmt(value), `mono${value === Math.min(kept, delegated) ? " is-lower" : ""}`));
    row.append(name, ...cells);
    return row;
  }));
  byId("cost-finding").textContent = fill(cost.finding, plan.values);
  byId("cost-note").textContent = cost.note;
}

function createGuidance(content) {
  const { when, brief, caveats } = content;
  byId("when-title").textContent = when.title;
  byId("use-title").textContent = when.use_title;
  byId("avoid-title").textContent = when.avoid_title;
  titled(byId("use-list"), when.use);
  titled(byId("avoid-list"), when.avoid);

  byId("brief-title").textContent = brief.title;
  byId("brief-intro").textContent = brief.intro;
  for (const kind of ["weak", "strong"]) {
    byId(`brief-${kind}-label`).textContent = brief[`${kind}_label`];
    byId(`brief-${kind}`).textContent = brief[kind];
    byId(`brief-${kind}-note`).textContent = brief[`${kind}_note`];
  }
  byId("brief-checklist-title").textContent = brief.checklist_title;
  byId("brief-checklist").replaceChildren(...brief.checklist.map((line) => node("li", line)));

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
    group.setAttribute("aria-label", `Choice for job ${i + 1}`);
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
  const content = await initSection("subagents");
  if (!content) return;
  const plan = createStage(content);
  createCost(content, plan);
  createGuidance(content);
  createPractice(content);
}

main();
