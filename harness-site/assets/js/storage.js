/*
  storage.js: Where your data is kept.

  A. A stage that follows sensitive content through a session, entering
     three ways (typed, read from a file, printed by a script) and landing
     in stores on your machine, in the harness and at the model service.
  B. The three ways in, compared.
  C. The same stores as a table, grouped by who holds them.
  D. What to ask the people who run the model service.
  E. What to do, in order, when something spills, and how to make a spill
     smaller beforehand.
*/

import { initPage, initSection } from "./common.js";
import { holders, mountStorageStage } from "./storage-stage.js";
import { runStagePlayer } from "./stage-player.js";

const byId = (id) => document.getElementById(id);

function node(tag, textValue, cls) {
  const n = document.createElement(tag);
  if (textValue !== undefined) n.textContent = textValue;
  if (cls) n.className = cls;
  return n;
}

function createStage(content) {
  byId("storage-scenario-heading").textContent = content.scenario.heading;
  byId("storage-scenario-text").textContent = content.scenario.text;
  byId("storage-scenario-facts").replaceChildren(...content.scenario.facts.map((fact) => {
    const row = node("div");
    row.append(node("dt", fact.label), node("dd", fact.value));
    return row;
  }));
  byId("storage-note").textContent = content.source_note;

  const events = content.events;
  let stage = null;
  stage = runStagePlayer({
    section: byId("storage-scene").closest(".stage"),
    els: {
      caption: byId("storage-caption"), status: byId("storage-status"), play: byId("storage-play"),
      prev: byId("storage-prev"), next: byId("storage-next"), seek: byId("storage-seek"), motionNote: byId("storage-motion"),
    },
    mount: (callbacks) => { stage = mountStorageStage(byId("storage-scene"), content, callbacks); return stage; },
    caption: (k) => events[k].caption.replace("{places}", String(holders(stage.plan, k, 1).size)),
    status: (k) => `Step ${k + 1} of ${events.length}`,
    rate: (k) => ((events[k].moves || []).length > 2 ? 0.3 : 0.42),
  });
}

function createTable(content) {
  byId("table-title").textContent = content.table.title;
  byId("table-intro").textContent = content.table.intro;
  const zoneLabel = Object.fromEntries(content.zones.map((z) => [z.id, z.label]));
  const head = node("tr");
  for (const column of content.table.columns) {
    const th = node("th", column);
    th.scope = "col";
    head.append(th);
  }
  byId("store-head").replaceChildren(head);
  const rows = [];
  for (const zone of content.zones) {
    const group = node("tr", undefined, "store-group");
    const th = node("th", zoneLabel[zone.id]);
    th.scope = "colgroup";
    th.colSpan = content.table.columns.length;
    group.append(th);
    rows.push(group);
    for (const store of content.stores.filter((s) => s.zone === zone.id)) {
      const row = node("tr");
      const name = node("th");
      name.scope = "row";
      name.append(node("span", store.label, "store-name"));
      row.append(name, node("td", store.holds), node("td", store.how_long), node("td", store.cleared_by));
      rows.push(row);
    }
  }
  byId("store-body").replaceChildren(...rows);
}

function createRoutes(content) {
  const routes = content.routes;
  byId("routes-title").textContent = routes.title;
  byId("routes-intro").textContent = routes.intro;
  const head = node("tr");
  for (const column of routes.columns) {
    const th = node("th", column);
    th.scope = "col";
    head.append(th);
  }
  byId("routes-head").replaceChildren(head);
  byId("routes-body").replaceChildren(...routes.rows.map((route) => {
    const row = node("tr");
    const name = node("th");
    name.scope = "row";
    name.append(node("span", route.route, "store-name"), node("span", route.example, "store-zone"));
    row.append(name, node("td", route.local), node("td", route.harness), node("td", route.risk));
    return row;
  }));
  byId("routes-after").textContent = routes.after;
}

function createAsk(content) {
  byId("ask-title").textContent = content.ask.title;
  byId("ask-intro").textContent = content.ask.intro;
  byId("ask-list").replaceChildren(...content.ask.questions.map((line) => node("li", line)));
}

function createSpill(content) {
  const spill = content.spill;
  byId("spill-title").textContent = spill.title;
  byId("spill-intro").textContent = spill.intro;
  byId("spill-steps").replaceChildren(...spill.steps.map((step) => {
    const li = node("li");
    li.append(node("strong", step.title), ` ${step.text}`);
    return li;
  }));
  byId("prevent-title").textContent = spill.prevent_title;
  byId("prevent-list").replaceChildren(...spill.prevent.map((line) => node("li", line)));
}

async function main() {
  initPage();
  const content = await initSection("storage");
  if (!content) return;
  createStage(content);
  createRoutes(content);
  createTable(content);
  createAsk(content);
  createSpill(content);
}

main();
