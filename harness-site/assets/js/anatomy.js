/*
  anatomy.js: the harness anatomy section.

  Two parts:
  - a stage (anatomy-stage.js) that plays by itself: one request travels
    through the six harness parts and back, then the harness is taken away
  - a sandbox on the shared world from scene.js, where each part (and the
    model) can be selected to read what it does, plus "Show model only"
*/

import { initPage, initSection, resolveSiteLink } from "./common.js";
import { COMPONENTS, el, text, mountWorld, setSceneLabel, setSceneInteractive } from "./scene.js";
import { mountAnatomyStage } from "./anatomy-stage.js";
import { runStagePlayer } from "./stage-player.js";

/* Making parts selectable ------------------------------------------------------ */

/**
 * Make the components and the model keyboard-operable buttons. Called after
 * every redraw, because a redraw replaces the SVG.
 */
function makeSelectable(handles, onSelect, tooltip = null) {
  const targets = [
    ...COMPONENTS.map((c) => [c.id, handles.components[c.id], c.label]),
    ["model", handles.model, "The model"],
  ];
  setSceneInteractive(handles.model.ownerSVGElement);
  for (const [id, node, label] of targets) {
    node.dataset.id = id;
    node.setAttribute("tabindex", "0");
    node.setAttribute("role", "button");
    // Name the control from its visible SVG text; tooltip text is supplementary.
    const labels = [...node.querySelectorAll("text")];
    labels.forEach((text, index) => { text.id = `${handles.svg.dataset.hatch}-${id}-label-${index}`; });
    node.setAttribute("aria-labelledby", labels.map((text) => text.id).join(" "));
    node.classList.add("is-selectable");
    node.setAttribute("aria-description", tooltip ? tooltip(label) : label);
    node.addEventListener("click", () => onSelect(id));
    node.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onSelect(id);
      }
    });
  }
}


/* Sandbox ----------------------------------------------------------------------------- */

/** The model writes a request, and nothing carries it out. */
function drawBubble(handles, bubble) {
  const P = handles.points.model;
  const wide = handles.layout === "wide";
  const g = el("g", { class: "bubble" }, handles.svg);
  const x = wide ? P.x + 95 : P.x;
  const y = wide ? P.y - 70 : P.y - 110;
  text(g, x, y, bubble.text, { class: "mono bubble-text", "text-anchor": wide ? "start" : "middle" });
  text(g, x, y + 20, bubble.caption, { class: "label-muted", "text-anchor": wide ? "start" : "middle" });
}

function applySandbox(handles, { alone, selected }, content) {
  const svg = handles.svg;
  for (const [id, node] of Object.entries(handles.components)) {
    node.classList.toggle("is-gone", alone);
    node.classList.toggle("is-active", !alone && selected === id);
  }
  handles.model.classList.toggle("is-active", alone || selected === "model");
  svg.querySelectorAll("[data-for], .harness-ring, .ring-label").forEach((n) => n.classList.toggle("is-gone", alone));
  svg.querySelector(".bubble")?.remove();
  if (alone) drawBubble(handles, content.bubble);

  for (const node of svg.querySelectorAll("[role='button']")) {
    const id = node.dataset.id;
    node.setAttribute("aria-pressed", String(!alone && selected === id));
    // Faded parts leave the tab order, so keyboard users do not land on
    // things they cannot see.
    node.setAttribute("tabindex", alone && id !== "model" ? "-1" : "0");
  }
  setSceneLabel(svg, alone
    ? "The model alone. Every harness component is gone, so nothing connects it to you or to your files. It writes a request that nobody carries out."
    : "The model in the center, surrounded by the harness: Interface, Instructions, Context, Tools, Permissions, and Memory. Select any part to learn what it does.");
}

function renderPanel(panel, content, selection) {
  const { title, example, what, why, link } = panel;
  link.hidden = true;
  example.hidden = true;

  if (selection === "model-only") {
    title.textContent = "The model alone";
    what.textContent = content.model_only;
    why.textContent = "";
    return;
  }
  if (selection === "model") {
    title.textContent = content.model.label;
    what.textContent = content.model.what;
    why.textContent = content.model.why;
    return;
  }
  const comp = content.components.find((c) => c.id === selection);
  if (!comp) {
    title.textContent = "The harness";
    what.textContent = content.intro;
    why.textContent = "";
    return;
  }
  title.textContent = comp.label;
  example.textContent = comp.example;
  example.hidden = false;
  what.textContent = comp.what;
  why.textContent = `Why it matters: ${comp.why}`;
  link.href = resolveSiteLink(comp.module_link);
  link.textContent = `Covered in ${comp.module_title}`;
  link.hidden = false;
}

function createSandbox(content) {
  const panel = {
    title: document.getElementById("panel-title"),
    example: document.getElementById("panel-example"),
    what: document.getElementById("panel-what"),
    why: document.getElementById("panel-why"),
    link: document.getElementById("panel-link"),
  };
  const aloneButton = document.getElementById("model-only");
  const state = { alone: false, selected: null };
  let handles = null;

  const render = () => {
    applySandbox(handles, state, content);
    aloneButton.setAttribute("aria-pressed", String(state.alone));
    renderPanel(panel, content, state.alone ? "model-only" : state.selected);
  };

  mountWorld(document.getElementById("sandbox-scene"), (h) => {
    handles = h;
    makeSelectable(h, (id) => { state.alone = false; state.selected = id; render(); },
      (label) => `${label}: what it does`);
    render();
  });

  aloneButton.addEventListener("click", () => {
    state.alone = !state.alone;
    if (state.alone) state.selected = null;
    render();
  });
}

/* Walkthrough ------------------------------------------------------------------------ */

function createWalk(content) {
  const walk = content.walk;
  const byId = (id) => document.getElementById(id);
  byId("walk-scenario-heading").textContent = walk.scenario.heading;
  byId("walk-scenario-text").textContent = walk.scenario.text;
  byId("walk-scenario-facts").replaceChildren(...walk.scenario.facts.map((fact) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    term.textContent = fact.label;
    const value = document.createElement("dd");
    value.textContent = fact.value;
    row.append(term, value);
    return row;
  }));
  byId("walk-note").textContent = walk.source_note;
  runStagePlayer({
    section: byId("walk-scene").closest(".stage"),
    els: {
      caption: byId("walk-caption"), status: byId("walk-status"), play: byId("walk-play"),
      prev: byId("walk-prev"), next: byId("walk-next"), seek: byId("walk-seek"), motionNote: byId("walk-motion"),
    },
    mount: (callbacks) => mountAnatomyStage(byId("walk-scene"), content, callbacks),
    caption: (k) => walk.events[k].caption,
    status: (k) => `Step ${k + 1} of ${walk.events.length}`,
    rate: (k) => ((walk.events[k].path || []).length > 2 ? 0.36 : 0.45),
  });
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("anatomy");
  if (!content) return;

  createWalk(content);
  createSandbox(content);
}

main();
