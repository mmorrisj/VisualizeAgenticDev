/*
  verify.js: the "Checking the answer" section.

  The page draws recorded outcomes of the Verification Challenge's checks
  (content/verify-results.json). It runs nothing.

  - The narrative puts three verifiers on one wrong report, then shows what
    a blunt check costs on a right one.
  - The sandbox lets a student switch ten checks on and off and shows the
    verdict on each of six reports.

  The pure logic lives in verify-model.js.
*/

import { initPage, initSection, loadContent, showLoadError } from "./common.js";
import { el, text, createScene } from "./scene.js";
import { createScrolly } from "./scrolly.js";
import { compareKeys, changes, fill, fmt, outcome, score, textVars, verdicts } from "./verify-model.js";

function node(tag, className, content) {
  const made = document.createElement(tag);
  if (className) made.className = className;
  if (content !== undefined) made.textContent = content;
  return made;
}

/* A report, and what the key says about it ------------------------------------------- */

function renderReport(box, report, content) {
  const list = node("dl", "verify-fields");
  const add = (label, value, className) => {
    list.append(node("dt", "", label));
    list.append(node("dd", className, value));
  };
  add(content.report.question, report.question);
  add(content.report.datasets, report.datasets.join(", "), "mono");
  add(content.report.sql, report.sql, "mono verify-sql");
  add(content.report.value, fmt(report.value), "verify-value");
  add(content.report.writeup, report.writeup);
  box.replaceChildren(list);
}

function truthText(report, content) {
  if (report.right) return `${content.truth.right} ${report.note}`;
  return `${fill(content.truth.wrong, { fault: content.faults[report.fault], correct_value: fmt(report.correct_value) })} ${report.note}`;
}

/** One line per check: its name, the verdict it gave on this report, and what it did. */
function renderRows(list, results, content, report, checks, { queries = false } = {}) {
  list.replaceChildren();
  for (const id of checks) {
    const recorded = outcome(results, report.id, id);
    const words = content.checks[id];
    const item = node("li", `verify-row is-${recorded.finding ? "flag" : "pass"}`);
    const head = node("p", "verify-row-head");
    head.append(node("span", "verify-row-title", words.title));
    head.append(node("span", "verify-chip", content.verdict[recorded.finding ? "flag" : "pass"]));
    item.append(head);
    const said = recorded.finding ? fill(words.flag, { evidence: recorded.finding.evidence }) : words.pass;
    item.append(node("p", "verify-row-text", said));
    if (queries) {
      if (recorded.used.length === 0) {
        item.append(node("p", "note", content.sandbox.no_queries));
      } else {
        const details = node("details");
        details.append(node("summary", "", content.sandbox.queries_label));
        for (const use of recorded.used) details.append(node("pre", "wire", use.sql + (use.cut ? " ..." : "")));
        item.append(details);
      }
    }
    list.append(item);
  }
}

/* Narrative figures -------------------------------------------------------------------- */

/** Two horizontal bars on one scale: the reported number and the number with one row per join key. */
function drawBars(container, report, content) {
  const width = 620;
  const svg = createScene(container, { width, height: 86, label: "" });
  const rows = [[content.bars.reported, report.value, "verify-bar-reported"],
    [content.bars.corrected, report.correct_value, "verify-bar-corrected"]];
  const max = Math.max(...rows.map((r) => r[1]));
  rows.forEach(([label, value, className], i) => {
    const y = 10 + i * 38;
    text(svg, 0, y + 17, label, { class: "label-strong", "font-size": 13 });
    el("rect", { class: className, x: 130, y, width: Math.max(2, (value / max) * 360), height: 26, rx: 3 }, svg);
    text(svg, 130 + (value / max) * 360 + 8, y + 18, fmt(value), { class: "mono", "font-size": 13 });
  });
  svg.setAttribute("aria-label",
    `${content.bars.label} ${rows.map(([label, value]) => `${label}: ${fmt(value)}.`).join(" ")}`);
}

/** Correct verdicts for three named verifiers, as rows of six squares. A filled square is a correct verdict. */
function drawSummary(container, results, content) {
  const rows = content.summary.rows;
  const svg = createScene(container, { width: 620, height: 16 + rows.length * 34, label: "" });
  const said = [];
  rows.forEach((row, i) => {
    const verifier = results.verifiers[row.verifier];
    const y = 8 + i * 34;
    text(svg, 0, y + 17, row.label, { class: "label-strong", "font-size": 13 });
    for (let k = 0; k < verifier.reports; k += 1) {
      el("rect", { class: k < verifier.correct ? "verify-square is-correct" : "verify-square",
        x: 270 + k * 28, y, width: 22, height: 22, rx: 3 }, svg);
    }
    const count = fill(content.summary.of, { correct: verifier.correct, reports: verifier.reports });
    text(svg, 270 + verifier.reports * 28 + 8, y + 17, count, { class: "mono", "font-size": 13 });
    said.push(`${row.label}: ${count}.`);
  });
  svg.setAttribute("aria-label", `${fill(content.summary.label, { reports: results.reports.length })} ${said.join(" ")}`);
}

function initNarrative(results, content) {
  const reports = Object.fromEntries(results.reports.map((r) => [r.id, r]));
  const stepsBox = document.getElementById("narrative-steps");
  stepsBox.replaceChildren();
  for (const step of content.steps) {
    const wrap = node("div", "step");
    const card = node("div", "step-card");
    card.append(node("p", "", fill(step.text, textVars(results, step.state.report))));
    wrap.append(card);
    stepsBox.append(wrap);
  }
  const figure = document.getElementById("narrative-figure");
  const prev = document.getElementById("narrative-prev");
  const next = document.getElementById("narrative-next");
  createScrolly({
    steps: [...stepsBox.children],
    prev,
    next,
    status: document.getElementById("narrative-status"),
    onStep: (i) => {
      // Everything is rebuilt from the step alone, so Back restores it exactly.
      const state = content.steps[i].state;
      const report = reports[state.report];
      renderReport(document.getElementById("narrative-report"), report, content);
      document.getElementById("narrative-truth").textContent = state.truth ? truthText(report, content) : "";
      renderRows(document.getElementById("narrative-rows"), results, content, report, state.rows);
      if (state.bars) drawBars(figure, report, content);
      else if (state.summary) drawSummary(figure, results, content);
      else figure.replaceChildren();
    },
  });
  stepKeys(figure.closest("section"), prev, next);
}

/** Desktop shortcut: the arrow keys step while focus is inside `section`. */
function stepKeys(section, prev, next) {
  section.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key === "ArrowRight" && !next.disabled) { event.preventDefault(); next.click(); }
    if (event.key === "ArrowLeft" && !prev.disabled) { event.preventDefault(); prev.click(); }
  });
}

/* Predict, then reveal ------------------------------------------------------------------ */

function initPredict(content, vars) {
  const predict = content.predict;
  document.getElementById("predict-question").textContent = fill(predict.question_text, vars);
  const choices = document.getElementById("predict-choices");
  const reveal = document.getElementById("predict-reveal");
  choices.replaceChildren();
  for (const choice of predict.choices) {
    const label = fill(choice, vars);
    const button = node("button", "button", label);
    button.type = "button";
    button.addEventListener("click", () => {
      for (const b of choices.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === button));
      reveal.textContent = `You guessed: ${label}. ${fill(predict.reveal, vars)}`;
    });
    choices.append(button);
  }
}

/* Sandbox: a verifier is the set of checks that are switched on ---------------------------- */

function initSandbox(results, content) {
  const sandbox = content.sandbox;
  const vars = textVars(results);
  const reports = results.reports;
  let enabled = [...sandbox.default];
  let open = reports[0].id;
  const boxes = {};

  document.getElementById("sandbox-intro").textContent = sandbox.intro;
  document.getElementById("presets-label").textContent = sandbox.presets_label;
  document.getElementById("panel-budget").textContent = fill(sandbox.budget, vars);
  document.getElementById("detail-checks-heading").textContent = sandbox.detail_checks;

  // Presets set the whole verifier at once.
  const presets = document.getElementById("sandbox-presets");
  presets.replaceChildren();
  for (const preset of sandbox.presets) {
    const button = node("button", "button", preset.label);
    button.type = "button";
    button.addEventListener("click", () => change(results.verifiers[preset.verifier].checks));
    presets.append(button);
  }

  // One checkbox per check, grouped by what kind of check it is.
  const checksBox = document.getElementById("sandbox-checks");
  checksBox.replaceChildren();
  for (const [group, heading] of Object.entries(content.groups)) {
    const fieldset = node("fieldset", "verify-group");
    fieldset.append(node("legend", "", heading));
    for (const check of results.checks.filter((c) => c.group === group)) {
      const recorded = results.results.map((r) => r.checks.find((c) => c.check === check.id));
      const queries = recorded.reduce((n, c) => n + c.queries, 0);
      const tokens = recorded.reduce((n, c) => n + c.model_input_tokens, 0);
      const cost = tokens > 0 ? fill(sandbox.cost_tokens, { ...vars, tokens: fmt(tokens) })
        : queries > 0 ? fill(sandbox.cost_queries, { ...vars, queries }) : sandbox.cost_none;
      const label = node("label", "verify-check");
      const box = node("input");
      box.type = "checkbox";
      box.addEventListener("change", () => {
        change(box.checked ? [...enabled, check.id] : enabled.filter((id) => id !== check.id));
      });
      boxes[check.id] = box;
      const words = node("span");
      words.append(node("span", "verify-check-title", content.checks[check.id].title));
      words.append(node("span", "note", ` ${content.checks[check.id].does} (${cost})`));
      label.append(box, words);
      fieldset.append(label);
    }
    checksBox.append(fieldset);
  }

  function renderTable() {
    const table = document.getElementById("sandbox-table");
    const labels = sandbox.table;
    table.replaceChildren();
    table.append(node("caption", "note", labels.caption));
    const head = node("tr");
    for (const key of ["report", "value", "verdict", "truth", "result", "by"]) {
      const th = node("th", "", labels[key]);
      th.scope = "col";
      head.append(th);
    }
    const thead = node("thead");
    thead.append(head);
    const body = node("tbody");
    const rows = verdicts(results, enabled);
    reports.forEach((report, i) => {
      const row = rows[i];
      const tr = node("tr", `is-${row.result}`);
      const th = node("th");
      th.scope = "row";
      const button = node("button", "button verify-open", report.id);
      button.type = "button";
      button.setAttribute("aria-label", fill(labels.open_label, { id: report.id }));
      button.setAttribute("aria-pressed", String(report.id === open));
      button.addEventListener("click", () => {
        open = report.id;
        render();
        // The table was redrawn; put focus back on the button that was used.
        document.querySelector(`#sandbox-table [data-report="${report.id}"]`).focus();
      });
      button.dataset.report = report.id;
      th.append(button, node("span", "verify-question", ` ${report.question}`));
      tr.append(th);
      tr.append(node("td", "mono", fmt(report.value)));
      tr.append(node("td", "", content.verdict[row.flagged ? "flag" : "pass"]));
      tr.append(node("td", "", report.right ? labels.right : labels.wrong));
      tr.append(node("td", "verify-result", content.results[row.result]));
      tr.append(node("td", "", row.by.map((id) => content.checks[id].title).join(", ")));
      body.append(tr);
    });
    table.append(thead, body);
  }

  function renderReadouts() {
    const s = score(results, enabled);
    const of = (n, total) => fill(sandbox.of, { n, total });
    const values = [["correct", of(s.correct, s.reports)], ["catches", of(s.catches, s.wrong_reports)],
      ["alarms", of(s.false_alarms, s.right_reports)], ["named", of(s.named_fault, s.wrong_reports)],
      ["queries", fmt(s.queries_per_report)], ["tokens", fmt(s.model_tokens_per_report)]];
    const list = document.getElementById("panel-readouts");
    list.replaceChildren();
    for (const [key, value] of values) list.append(node("dt", "", sandbox.readouts[key]), node("dd", "", value));
    return s;
  }

  function renderDetail() {
    const report = reports.find((r) => r.id === open);
    document.getElementById("detail-heading").textContent = fill(sandbox.detail_heading, { id: report.id });
    renderReport(document.getElementById("detail-report"), report, content);
    document.getElementById("detail-truth").textContent = truthText(report, content);
    const ordered = results.checks.map((c) => c.id).filter((id) => enabled.includes(id));
    const rows = document.getElementById("detail-rows");
    renderRows(rows, results, content, report, ordered, { queries: true });
    if (ordered.length === 0) rows.append(node("li", "note", sandbox.detail_none));
  }

  function render() {
    for (const [id, box] of Object.entries(boxes)) box.checked = enabled.includes(id);
    renderTable();
    renderDetail();
    return renderReadouts();
  }

  // A change is compared with what it replaced, and "nothing changed" is said out loud.
  function change(next) {
    const before = enabled;
    enabled = results.checks.map((c) => c.id).filter((id) => next.includes(id));
    const s = render();
    const moved = changes(results, before, enabled);
    const sentences = compareKeys(results, before, enabled)
      .map((key) => fill(sandbox.compare[key], { ids: (moved[key] || []).join(", ") }));
    document.getElementById("panel-explain").textContent =
      `${sentences.join(" ")} ${fill(sandbox.first, { ...vars, correct: s.correct })}`;
  }

  const first = render();
  document.getElementById("panel-explain").textContent = fill(sandbox.first, { ...vars, correct: first.correct });
}

/* Page ------------------------------------------------------------------------------------ */

async function main() {
  initPage();
  const content = await initSection("verify");
  if (!content) return;
  let results;
  try {
    results = await loadContent("verify-results");
  } catch (error) {
    showLoadError(error);
    return;
  }
  const vars = textVars(results);
  document.getElementById("source-note").textContent = content.source_note;
  document.getElementById("scope-note").textContent = fill(content.scope_note, vars);

  // The reviewer is a script until a real model's review is recorded; say so while that is true.
  const banner = document.getElementById("reviewer-banner");
  if (results.reviewer.kind === "mock") {
    banner.textContent = content.banner;
    banner.hidden = false;
  }

  initNarrative(results, content);
  initPredict(content, vars);
  initSandbox(results, content);
}

main();
