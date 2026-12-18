/* Controller for the three scripted flows. The trace is rebuilt from the
   settings (flow-model.js) and handed to a stage that plays it by itself
   (flow-stage.js). Changing a setting builds a new stage on the new trace. */
import { fillTakeaways, initPage, loadContent, resolveSiteLink, showLoadError } from "./common.js";
import { runStagePlayer } from "./stage-player.js";
import { mountFlowStage } from "./flow-stage.js";
import { buildTrace, flowOutcome } from "./flow-model.js";

const get = (id) => document.getElementById(id);
function make(tag, className, copy) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (copy !== undefined) node.textContent = copy;
  return node;
}

async function main() {
  initPage();
  const data = await loadContent("flows");
  get("flow-concept").textContent = data.concept;
  get("flow-disclaimer").textContent = data.source_note;
  get("setup-heading").textContent = data.ui.settings;
  get("flow-situations-heading").textContent = data.ui.stage.situations;
  get("flow-controls-heading").textContent = data.ui.stage.controls;
  get("flow-legend-moving").textContent = data.ui.stage.legend_moving;
  get("flow-legend-stopped").textContent = data.ui.stage.legend_stopped;
  get("flow-legend-click").textContent = data.ui.stage.legend_click;
  fillTakeaways(data);

  let flow;
  let settings;
  let trace = [];
  let player = null;
  let experimentIndex = 0;
  let previous = null;
  const tabs = [];
  const section = get("flow-scene").closest(".stage");

  /** What a setting is currently set to, in the page's words. */
  function valueLabel(id) {
    const control = flow.defaults.find((c) => c.id === id);
    return flow.control_states[id]?.[String(settings[id])]
      || control.options?.find((o) => o.value === settings[id]).label
      || data.ui.live[settings[id] ? "on" : "off"];
  }

  function scenario() {
    get("scenario-heading").textContent = flow.scenario.heading;
    get("scenario-text").textContent = flow.scenario.text;
    get("scenario-question").textContent = `${data.ui.prediction}: ${flow.predict}`;
    get("scenario-facts").replaceChildren(...flow.scenario.facts.map((fact) => {
      const row = make("div");
      row.append(make("dt", "", fact.label), make("dd", "", valueLabel(fact.setting)));
      return row;
    }));
  }

  /** Build the stage for the current settings and open it on event `startAt`. */
  function rebuild(startAt = 0) {
    trace = buildTrace(flow.id, settings);
    player?.destroy();
    const message = (k) => flow.messages[trace[k].key];
    player = runStagePlayer({
      section,
      els: {
        caption: get("flow-caption"), status: get("flow-status"), play: get("flow-play"),
        prev: get("flow-prev"), next: get("flow-next"), seek: get("flow-seek"), motionNote: get("flow-motion"),
      },
      mount: (callbacks) => mountFlowStage(get("flow-scene"), flow, data.ui, trace, settings, { ...callbacks, onToggle: changeSetting }),
      caption: (k) => `${message(k).title} ${message(k).text}`,
      status: (k) => {
        get("flow-evidence").textContent = message(k).evidence.replace(/\n/g, "  ·  ");
        return `Step ${k + 1} of ${trace.length}`;
      },
      rate: () => 0.55,
      startAt,
    });
    scenario();
    comparison();
  }

  function controls() {
    const root = get("flow-settings");
    root.replaceChildren();
    flow.defaults.forEach((control) => {
      const field = make("div", "flow-field");
      const id = `setting-${flow.id}-${control.id}`;
      const label = make("label", "", control.label);
      label.htmlFor = id;
      const input = make(control.options ? "select" : "input");
      input.id = id;
      input.dataset.setting = control.id;
      if (control.options) {
        control.options.forEach((option) => {
          const node = make("option", "", option.label);
          node.value = option.value;
          input.append(node);
        });
        input.value = settings[control.id];
        field.append(label, input);
      } else {
        input.type = "checkbox";
        input.checked = settings[control.id];
        field.classList.add("flow-check");
        field.append(input, label);
      }
      input.addEventListener("change", () => {
        changeSetting(control.id, control.options ? input.value : input.checked);
      });
      root.append(field);
    });
  }

  function outcomeCopy(outcome) {
    const title = flow.outcomes?.[outcome.key] || flow.messages[outcome.key].title;
    const copies = outcome.copies.map((id) => flow.nodes.find((n) => n.id === id).label);
    const evidence = flow.id === "network"
      ? `${data.ui.live.copies}: ${copies.length ? copies.join(" · ") : data.ui.live.none}. ${flow.messages[outcome.extraTraffic].evidence}`
      : flow.messages[outcome.key].evidence;
    return { title, evidence };
  }

  function comparison() {
    const root = get("flow-comparison");
    root.replaceChildren();
    const now = flowOutcome(flow.id, trace);
    const entries = previous ? [[data.ui.live.before, previous], [data.ui.live.after, now]] : [[data.ui.live.state, now]];
    for (const [label, outcome] of entries) {
      const card = make("div", "flow-outcome");
      const copy = outcomeCopy(outcome);
      card.append(make("p", "eyebrow", label), make("h3", "", copy.title), make("p", "mono", copy.evidence));
      root.append(card);
    }
    const note = previous ? JSON.stringify(previous) === JSON.stringify(now) ? data.ui.live.unchanged : data.ui.live.changed : data.ui.live.initial;
    root.append(make("p", "flow-delta", note));
  }

  /** The first event at which two traces part ways. */
  function firstChange(before, after) {
    const same = (a, b) => a && b && a.node === b.node && a.key === b.key;
    let i = 0;
    while (i < after.length && same(before[i], after[i])) i += 1;
    return Math.min(i, after.length - 1);
  }

  function changeSetting(id, value) {
    const before = trace;
    // A gate pressed in the diagram is redrawn; keep the keyboard on it.
    const gate = document.activeElement?.closest?.("#flow-scene [data-control]")?.dataset.control;
    previous = flowOutcome(flow.id, trace);
    settings[id] = value;
    // The panel and the diagram are two views of the same state.
    const input = get("flow-settings").querySelector(`[data-setting="${id}"]`);
    if (input.type === "checkbox") input.checked = value;
    else input.value = value;
    rebuild(firstChange(before, buildTrace(flow.id, settings)));
    if (gate) get("flow-scene").querySelector(`[data-control="${gate}"]`)?.focus();
  }

  function experiments() {
    const root = get("flow-experiments");
    root.replaceChildren();
    flow.experiments.forEach((experiment, i) => {
      const button = make("button", "flow-experiment", experiment.title);
      button.type = "button";
      button.setAttribute("aria-pressed", String(i === experimentIndex));
      button.addEventListener("click", () => {
        previous = flowOutcome(flow.id, trace);
        experimentIndex = i;
        settings = { ...experiment.settings };
        for (const [j, node] of [...root.children].entries()) node.setAttribute("aria-pressed", String(j === i));
        get("flow-brief").textContent = experiment.prompt;
        controls();
        rebuild();
      });
      root.append(button);
    });
    get("flow-brief").textContent = flow.experiments[experimentIndex].prompt;
  }

  function selectFlow(id, updateHash = true) {
    flow = data.flows.find((f) => f.id === id) || data.flows[0];
    experimentIndex = 0;
    settings = { ...flow.experiments[0].settings };
    previous = null;
    tabs.forEach((tab) => {
      const selected = tab.dataset.flow === flow.id;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
    });
    get("flow-panel").setAttribute("aria-labelledby", `tab-${flow.id}`);
    section.setAttribute("aria-label", flow.label);
    get("flow-intro").textContent = flow.intro;
    get("flow-principle").textContent = flow.concept;
    get("flow-source").textContent = flow.source_note;
    get("flow-module").href = resolveSiteLink(flow.module_link);
    get("flow-module").textContent = `Go deeper: ${flow.label}`;
    experiments();
    controls();
    rebuild();
    if (updateHash) history.replaceState(null, "", `#${flow.id}`);
  }

  data.flows.forEach((item, i) => {
    const tab = make("button", "tab", item.label);
    tab.id = `tab-${item.id}`;
    tab.type = "button";
    tab.dataset.flow = item.id;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", "flow-panel");
    tab.addEventListener("click", () => selectFlow(item.id));
    tab.addEventListener("keydown", (event) => {
      const delta = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!delta && !["Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (i + delta + tabs.length) % tabs.length;
      selectFlow(data.flows[next].id);
      tabs[next].focus();
    });
    tabs.push(tab);
    get("flow-tabs").append(tab);
  });

  get("flow-reset").addEventListener("click", () => selectFlow(flow.id));
  // From the panel below the stage: go back up and play the current setup from the start.
  get("flow-watch").addEventListener("click", () => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    section.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
    rebuild();
  });
  window.addEventListener("hashchange", () => selectFlow(location.hash.slice(1), false));
  selectFlow(location.hash.slice(1), false);
}

main().catch(showLoadError);
