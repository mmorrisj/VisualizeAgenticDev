#!/usr/bin/env node
/*
  build_diagrams.cjs: draw the written course's Mermaid diagrams as SVG files.

  The reader page (doc.html) shows assets/diagrams/<key>.svg in place of each
  Mermaid block, where <key> is a hash of the block's source. The drawings are
  committed, so the site still has no build step, no dependencies and no
  network requests. Run this after adding or editing a diagram; check.py fails
  until the drawings match the course files.

  Development only. Needs Playwright (with Chromium) and a copy of Mermaid:

      MERMAID_JS=/path/to/mermaid/dist/mermaid.min.js node harness-site/tools/build_diagrams.cjs
*/
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const SITE = path.resolve(__dirname, "..");
const COURSE = path.resolve(SITE, "..", "course");
const OUT = path.join(SITE, "assets", "diagrams");

/** FNV-1a, 32 bits. doc.js and check.py use the same. */
function sourceKey(source) {
  let h = 0x811c9dc5;
  for (const byte of new TextEncoder().encode(source)) h = Math.imul(h ^ byte, 0x01000193) >>> 0;
  return h.toString(16).padStart(8, "0");
}

function sources(folder) {
  const found = new Map();
  for (const name of fs.readdirSync(folder, { recursive: true })) {
    if (!name.endsWith(".md")) continue;
    const text = fs.readFileSync(path.join(folder, name), "utf8").replace(/\r\n?/g, "\n");
    for (const m of text.matchAll(/^```mermaid\n([\s\S]*?)\n```$/gm)) found.set(sourceKey(m[1]), m[1]);
  }
  return found;
}

(async () => {
  if (!process.env.MERMAID_JS) throw new Error("set MERMAID_JS to the path of mermaid.min.js");
  const diagrams = sources(COURSE);
  const browser = await chromium.launch(
    process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  try {
    const page = await browser.newPage();
    await page.setContent("<!doctype html><body></body>");
    await page.addScriptTag({ path: process.env.MERMAID_JS });
    fs.rmSync(OUT, { recursive: true, force: true });
    fs.mkdirSync(OUT, { recursive: true });
    for (const [key, source] of diagrams) {
      const svg = await page.evaluate(async ([id, text]) => {
        window.mermaid.initialize({
          startOnLoad: false, theme: "neutral", securityLevel: "strict", deterministicIds: true,
          fontFamily: "Arial, Helvetica, sans-serif",
        });
        const { svg: markup } = await window.mermaid.render(id, text);
        const holder = document.createElement("div");
        holder.innerHTML = markup;
        const node = holder.querySelector("svg");
        const [, , w, h] = node.getAttribute("viewBox").split(/\s+/).map(Number);
        node.setAttribute("width", Math.ceil(w));
        node.setAttribute("height", Math.ceil(h));
        node.style.removeProperty("max-width");
        return new XMLSerializer().serializeToString(node); // valid XML, so <img> can show it
      }, [`d${key}`, source]);
      fs.writeFileSync(path.join(OUT, `${key}.svg`), `${svg}\n`);
    }
    console.log(`build_diagrams.cjs: drew ${diagrams.size} diagrams in ${path.relative(process.cwd(), OUT)}`);
  } finally {
    await browser.close();
  }
})().catch((err) => { console.error(`build_diagrams.cjs: ${err.message}`); process.exit(1); });
