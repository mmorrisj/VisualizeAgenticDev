/*
  tokens.js: the token growth section.

  1. Two sessions (measured): a focused question and a broad task, as a
     stage that plays by itself (tokens-stage.js). Each request is a bar;
     once sent, it is added to that session's pile, the total input. The
     broad pile towers over the focused one while their final requests
     are close in size.
  2. Caching (the course's illustrative log): a second stage
     (cache-stage.js). The previous request slides across and becomes the
     cached base of the next; only the new part is processed at the full
     rate, except on the one request where an idle gap broke the cache.
*/

import { fillScenario, initPage, initSection } from "./common.js";
import { mountTokensStage } from "./tokens-stage.js";
import { mountCacheStage } from "./cache-stage.js";
import { runStagePlayer } from "./stage-player.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");
const sum = (xs) => xs.reduce((a, b) => a + b, 0);

function stats(session) {
  const sizes = session.requests.map((r) => r.tokens);
  const total = sum(sizes);
  const final = sizes[sizes.length - 1];
  return { total, final, ratio: total / final, count: sizes.length };
}

/* 1. Two sessions ------------------------------------------------------------------ */

/** Replace {name} placeholders; unknown names are left in place for check.py to find. */
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (whole, key) => (key in values ? values[key] : whole));

/** The two sessions as a stage that plays by itself, one request at a time. */
function createCompare(compare, ratios) {
  let stage = null;
  const values = (k) => {
    const [f, b] = stage.plan.rows;
    const at = (row) => Math.min(k, row.sizes.length - 1);
    return {
      ...ratios, n: k + 1,
      f_tokens: fmt(f.sizes[at(f)]), b_tokens: fmt(b.sizes[at(b)]),
      f_total: fmt(f.totals[at(f)]), b_total: fmt(b.totals[at(b)]),
    };
  };
  stage = runStagePlayer({
    section: document.getElementById("compare-scene").closest(".stage"),
    els: {
      caption: document.getElementById("compare-caption"),
      status: document.getElementById("compare-status"),
      play: document.getElementById("compare-play"),
      prev: document.getElementById("compare-prev"),
      next: document.getElementById("compare-next"),
      seek: document.getElementById("compare-seek"),
      motionNote: document.getElementById("compare-motion"),
    },
    mount: (callbacks) => {
      stage = mountTokensStage(document.getElementById("compare-scene"), compare, callbacks);
      return stage;
    },
    caption: (k) => fill(compare.captions[k], values(k)),
    status: (k) => `Request ${k + 1} of ${compare.captions.length}`,
    rate: () => 0.6,
  });

  // The two sessions in figures, under the stage.
  const readouts = document.getElementById("compare-readouts");
  readouts.replaceChildren(...compare.sessions.map((s) => {
    const st = stats(s);
    const card = document.createElement("div");
    card.className = "panel readout-card";
    const h = document.createElement("h3");
    h.textContent = s.label;
    const dl = document.createElement("dl");
    dl.className = "readouts";
    for (const [k, v] of [["Requests", String(st.count)], ["Final context", `${fmt(st.final)} tokens`],
      ["Total input", `${fmt(st.total)} tokens`], ["Total input / final context", `${st.ratio.toFixed(1)}x`]]) {
      const dt = document.createElement("dt"); dt.textContent = k;
      const dd = document.createElement("dd"); dd.textContent = v;
      dl.append(dt, dd);
    }
    card.append(h, dl);
    return card;
  }));
}

/* 2. Caching ------------------------------------------------------------------------ */

/** The cached session as a stage: what is reused, what is new, and the one miss. */
function createCaching(caching) {
  let stage = null;
  const labels = caching.stage;
  const caption = (k) => {
    const { requests, freshTotal, allTotal } = stage.plan;
    const r = requests[k];
    const missed = requests.find((q) => q.miss);
    const values = {
      n: r.n, prev: r.n - 1, tokens: fmt(r.tokens), cached: fmt(r.cached), fresh: fmt(r.fresh), minutes: r.minutes,
      fresh_total: fmt(freshTotal), total: fmt(allTotal), miss_tokens: missed ? fmt(missed.tokens) : "0",
    };
    const kind = k === 0 ? "first" : r.miss ? "miss" : requests[k - 1].miss ? "rewarm" : "hit";
    return fill(k === requests.length - 1 ? labels.last : labels[kind], values);
  };
  stage = runStagePlayer({
    section: document.getElementById("cache-scene").closest(".stage"),
    els: {
      caption: document.getElementById("cache-caption"),
      status: document.getElementById("cache-status"),
      play: document.getElementById("cache-play"),
      prev: document.getElementById("cache-prev"),
      next: document.getElementById("cache-next"),
      seek: document.getElementById("cache-seek"),
      motionNote: document.getElementById("cache-motion"),
    },
    mount: (callbacks) => {
      stage = mountCacheStage(document.getElementById("cache-scene"), caching, callbacks);
      return stage;
    },
    caption,
    status: (k) => `Request ${k + 1} of ${caching.requests.length}`,
    rate: () => 0.5,
  });

  const { requests, freshTotal, allTotal } = stage.plan;
  const missed = requests.find((r) => r.miss);
  document.getElementById("cache-share").textContent =
    `${Math.round((100 * (allTotal - freshTotal)) / allTotal)}% of this session's ${fmt(allTotal)} input tokens were read from cache.`;
  document.getElementById("cache-note").textContent =
    missed ? fill(caching.miss_note, { n: missed.n, tokens: fmt(missed.tokens) }) : "";
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("tokens");
  if (!content) return;
  for (const [id, part] of [["compare", content.compare], ["cache", content.caching]]) {
    document.getElementById(`${id}-title`).textContent = part.title;
    if (part.intro) document.getElementById(`${id}-intro`).textContent = part.intro;
  }
  fillScenario(content.scenario);
  document.getElementById("source-note").textContent = content.source_note;

  // The stated finding, with its numbers worked out from the sessions shown.
  const [focused, broad] = content.compare.sessions.map(stats);
  const values = { final: (broad.final / focused.final).toFixed(1), total: (broad.total / focused.total).toFixed(1),
    broad_n: broad.count, focused_n: focused.count };
  document.getElementById("compare-finding").textContent =
    content.compare.finding.replace(/\{(\w+)\}/g, (whole, key) => (key in values ? values[key] : whole));
  document.getElementById("compare-compaction").textContent = content.compare.compaction_note;

  // The comparison in three large figures, above the chart that shows it.
  const figures = [
    [`${focused.count}<small>to</small>${broad.count}`, "requests to the model, focused question against broad task", false],
    [`${values.final}<small>times</small>`, "the final context of the focused question", false],
    [`${values.total}<small>times</small>`, "the total input sent, which is what is paid for", true],
  ];
  document.getElementById("compare-stats").replaceChildren(...figures.map(([number, label, key]) => {
    const box = document.createElement("div");
    box.className = key ? "stat is-key" : "stat";
    const big = document.createElement("span");
    big.className = "stat-number";
    for (const [i, part] of number.split(/<small>|<\/small>/).entries()) {
      if (!part) continue;
      const piece = document.createElement(i % 2 ? "small" : "span");
      piece.textContent = part;
      big.append(piece);
    }
    const caption = document.createElement("span");
    caption.className = "stat-label";
    caption.textContent = label;
    box.append(big, caption);
    return box;
  }));
  document.getElementById("cache-finding").textContent = content.caching.finding;
  // What caching is, before the chart that shows its effect.
  document.getElementById("cache-explain").replaceChildren(...content.caching.explain.flatMap((item) => {
    const term = document.createElement("dt");
    term.textContent = item.term;
    const copy = document.createElement("dd");
    copy.textContent = item.text;
    return [term, copy];
  }));
  createCompare(content.compare, values);
  createCaching(content.caching);
}

main();
