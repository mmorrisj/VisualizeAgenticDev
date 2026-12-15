/*
  tokens.js: the token growth section.

  1. Two sessions (measured): a focused question and a broad task, as a
     stage that plays by itself (tokens-stage.js). Each request is a bar;
     once sent, it is added to that session's pile, the total input. The
     broad pile towers over the focused one while their final requests
     are close in size.
  2. Caching (the course's illustrative log): each request split into the
     part read from cache and the part processed fresh, with the one
     request where an idle gap broke the cache.
*/

import { initPage, initSection } from "./common.js";
import { el, text, createScene, setSceneLabel } from "./scene.js";
import { mountTokensStage } from "./tokens-stage.js";
import { runStagePlayer } from "./stage-player.js";

const fmt = (n) => Math.round(n).toLocaleString("en-US");
const sum = (xs) => xs.reduce((a, b) => a + b, 0);

/** Round up to 1, 2, 2.5, or 5 times a power of ten, for readable axes. */
function niceMax(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  for (const step of [1, 2, 2.5, 5, 10]) if (step * power >= value) return step * power;
  return 10 * power;
}

function stats(session) {
  const sizes = session.requests.map((r) => r.tokens);
  const total = sum(sizes);
  const final = sizes[sizes.length - 1];
  return { total, final, ratio: total / final, count: sizes.length };
}

/* Shared chart pieces --------------------------------------------------------- */

function yAxis(g, { x, y, h, max, label, side = "left" }) {
  const anchor = side === "left" ? "end" : "start";
  const dx = side === "left" ? -8 : 8;
  for (const t of [0, 0.5, 1]) {
    const yy = y + h - t * h;
    text(g, x + dx, yy + 4, fmt(max * t), { "text-anchor": anchor, class: "label-muted mono" });
  }
  text(g, x, y - 14, label, { "text-anchor": side === "left" ? "start" : "end", class: "label-muted" });
}

function gridlines(g, { x, y, w, h }) {
  for (const t of [0, 0.5, 1]) {
    const yy = y + h - t * h;
    el("line", { class: t === 0 ? "axis" : "gridline", x1: x, y1: yy, x2: x + w, y2: yy }, g);
  }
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

function createCaching(caching) {
  const box = document.getElementById("cache-scene");
  const toggle = document.getElementById("cache-toggle");
  const note = document.getElementById("cache-note");
  const share = document.getElementById("cache-share");
  const reqs = caching.requests;
  const miss = reqs.find((r, i) => i > 0 && r.cached === 0);
  let showCache = true;

  function render() {
    toggle.setAttribute("aria-pressed", String(showCache));
    toggle.textContent = showCache ? "Hide caching" : "Show caching";
    const svg = createScene(box, { width: 1200, height: 380, label: "" });
    const area = { x: 80, y: 50, w: 1060, h: 270 };
    const max = niceMax(Math.max(...reqs.map((r) => r.tokens)));
    const g = el("g", {}, svg);
    gridlines(g, area);
    yAxis(g, { ...area, max, label: "Input per request" });
    const slot = area.w / reqs.length;
    const barW = Math.min(46, slot * 0.6);

    reqs.forEach((r, i) => {
      const cx = area.x + slot * i + slot / 2;
      const fresh = r.tokens - r.cached;
      const yTop = area.y + area.h - (r.tokens / max) * area.h;
      text(g, cx, area.y + area.h + 16, String(r.n), { "text-anchor": "middle", class: "label-muted mono" });
      const label = `Request ${r.n}: ${fmt(r.tokens)} tokens, ${fmt(r.cached)} read from cache, ${fmt(fresh)} processed fresh`;
      const grp = el("g", { "aria-label": label }, g);
      const tip = el("title", {}, grp);
      tip.textContent = r === miss
        ? `${label}. Cache miss: ${caching.miss_note.replace("{n}", r.n).replace("{tokens}", fmt(r.tokens))}`
        : label;
      if (showCache) {
        // Cached part below (dimmed, dashed edge), fresh part on top (solid).
        const ch = (r.cached / max) * area.h;
        const fh = (fresh / max) * area.h;
        if (ch > 0) el("rect", { class: "token-bar is-cached", x: cx - barW / 2, y: area.y + area.h - ch, width: barW, height: ch }, grp);
        el("rect", { class: `token-bar${r === miss ? " is-miss" : ""}`, x: cx - barW / 2, y: yTop, width: barW, height: Math.max(1, fh) }, grp);
      } else {
        el("rect", { class: "token-bar", x: cx - barW / 2, y: yTop, width: barW, height: (r.tokens / max) * area.h }, grp);
      }
    });
    text(g, area.x + area.w / 2, area.y + area.h + 34, "Request", { "text-anchor": "middle", class: "label-muted" });

    // Call out the cache miss.
    if (showCache && miss) {
      const i = reqs.indexOf(miss);
      const cx = area.x + slot * i + slot / 2;
      const yTop = area.y + area.h - (miss.tokens / max) * area.h;
      el("line", { class: "callout-line", x1: cx, y1: yTop - 4, x2: cx, y2: area.y - 18 }, g);
      text(g, cx + 8, area.y - 22, `Request ${miss.n}: idle ${Math.round(miss.gap_seconds / 60)} minutes, cache expired, all ${fmt(miss.tokens)} tokens processed fresh`, { class: "callout-text" });
    }

    const totalIn = sum(reqs.map((r) => r.tokens));
    const totalCached = sum(reqs.map((r) => r.cached));
    share.textContent = `${Math.round((100 * totalCached) / totalIn)}% of this session's ${fmt(totalIn)} input tokens were read from cache.`;
    note.textContent = miss ? caching.miss_note.replace("{n}", miss.n).replace("{tokens}", fmt(miss.tokens)) : "";
    setSceneLabel(svg, `Cached session, ${reqs.length} requests. ${share.textContent} `
      + (miss ? `Cache miss at request ${miss.n}: ${fmt(miss.tokens)} tokens processed fresh after a ${Math.round(miss.gap_seconds / 60)}-minute idle gap.` : ""));
  }

  toggle.addEventListener("click", () => { showCache = !showCache; render(); });
  render();
}

/* Page ---------------------------------------------------------------------------------- */

async function main() {
  initPage();
  const content = await initSection("tokens");
  if (!content) return;
  for (const [id, part] of [["compare", content.compare], ["cache", content.caching]]) {
    document.getElementById(`${id}-title`).textContent = part.title;
    document.getElementById(`${id}-intro`).textContent = part.intro;
  }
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
