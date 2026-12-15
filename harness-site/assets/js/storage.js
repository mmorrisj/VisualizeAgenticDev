/*
  storage.js: section 7, What the harness keeps.

  A. A stage that follows one file's content through a session: into the
     context, the transcript, the logs, the cache and the memory file, and
     back into the next session.
  B. The same stores as a table: what each holds, for how long, who clears it.
  C. What to do, in order, when something spills, and how to make a spill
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
    status: (k) => `Event ${k + 1} of ${events.length}`,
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
  byId("store-body").replaceChildren(...content.stores.map((store) => {
    const row = node("tr");
    const name = node("th");
    name.scope = "row";
    name.append(node("span", store.label, "store-name"), node("span", zoneLabel[store.zone], "store-zone"));
    row.append(name, node("td", store.holds), node("td", store.how_long), node("td", store.cleared_by));
    return row;
  }));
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
  createTable(content);
  createSpill(content);
}

main();
