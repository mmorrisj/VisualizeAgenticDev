/*
  doc.js: the reader for the course's written files.

  Links to the written course point at Markdown files. A browser shows those
  as raw text, so the site routes them here: doc.html?src=<path> fetches the
  file and shows it as a formatted page. Links inside the document that lead
  to other course files stay in the reader.

  Only files under the site's parent folder (the site and the course beside
  it) can be opened, and only from this origin.
*/

import { initPage, siteRoot, readerLink } from "./common.js";
import { renderMarkdown } from "./markdown.js";

const BASE = new URL("../", siteRoot()); // the folder holding the site and the course
const TEXT = /\.(md|markdown|txt|py|json|jsonl|toml|ya?ml|sh|cfg|ini|csv|sql)$/i;

/** The file a link or the address bar names, or null if it is not allowed. */
function allowed(target) {
  let url;
  try { url = new URL(target, BASE); } catch { return null; }
  if (url.origin !== window.location.origin || !url.pathname.startsWith(BASE.pathname)) return null;
  return url;
}

// Written files that a published copy leaves out, or that are for instructors.
const PUBLISHED = /^(harness-site\/|course\/|prompt-lab\/README\.md$)/;

/** FNV-1a, 32 bits: names a diagram after its source. tools/build_diagrams.cjs uses the same. */
function sourceKey(source) {
  let h = 0x811c9dc5;
  for (const byte of new TextEncoder().encode(source)) h = Math.imul(h ^ byte, 0x01000193) >>> 0;
  return h.toString(16).padStart(8, "0");
}

/** A drawn Mermaid diagram, with its source underneath. If the drawing is missing, the source opens. */
function diagram(source) {
  const figure = document.createElement("figure");
  figure.className = "doc-diagram";
  const image = document.createElement("img");
  image.src = new URL(`assets/diagrams/${sourceKey(source)}.svg`, siteRoot()).href;
  image.alt = "Diagram, opens at full size. Its text is in the source below.";
  const details = document.createElement("details");
  details.append(Object.assign(document.createElement("summary"), { textContent: "Diagram source" }));
  const pre = document.createElement("pre");
  pre.append(Object.assign(document.createElement("code"), { textContent: source }));
  details.append(pre);
  const full = document.createElement("a"); // wide diagrams are easier to read at full size
  full.href = image.src;
  full.title = "Open the diagram at full size";
  full.append(image);
  image.addEventListener("error", () => { full.remove(); details.open = true; });
  figure.append(full, details);
  return figure;
}

function fail(article, message) {
  const box = document.createElement("p");
  box.className = "load-error";
  box.setAttribute("role", "alert");
  box.textContent = message;
  article.replaceChildren(box);
}

async function main() {
  initPage();
  const article = document.getElementById("doc");
  const src = new URLSearchParams(window.location.search).get("src") || "";
  const url = src && !/^[a-z][a-z0-9+.-]*:/i.test(src) && !src.startsWith("//") ? allowed(src) : null;
  if (!url || !TEXT.test(url.pathname)) { fail(article, "This page shows the course's written files. No file was named, or it is not one this page can open."); return; }

  const name = decodeURIComponent(url.pathname.slice(BASE.pathname.length));
  document.getElementById("doc-path").textContent = name;

  let source;
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error(String(response.status));
    source = await response.text();
  } catch {
    fail(article, `The file ${name} could not be loaded. It may not be part of this copy of the site.`);
    return;
  }

  if (!/\.(md|markdown)$/i.test(url.pathname)) {
    const pre = document.createElement("pre");
    pre.append(Object.assign(document.createElement("code"), { textContent: source }));
    const figure = document.createElement("figure");
    figure.className = "doc-code";
    figure.append(pre);
    article.replaceChildren(figure);
    document.title = `${name} | Inside the Harness`;
    return;
  }

  // Links: course files open in the reader; folders cannot be listed.
  const link = (href) => {
    if (href.startsWith("#")) return { href };
    if (/^(https?:|mailto:)/i.test(href)) return { href, external: true };
    if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return null;
    const target = new URL(href, url);
    if (!allowed(target.href)) return null;
    if (target.pathname.endsWith("/")) return null;
    const file = target.pathname.slice(BASE.pathname.length);
    if (!PUBLISHED.test(file) || /instructor/i.test(file)) return null;
    if (target.pathname === url.pathname) return { href: target.hash || "#" };
    return TEXT.test(target.pathname) ? { href: readerLink(target) } : { href: target.href };
  };
  article.replaceChildren(renderMarkdown(source, { link, diagram }));
  // Notes for the person teaching stay in the file, not on the student page.
  for (const quote of article.querySelectorAll("blockquote")) {
    if (/^\s*Instructor notes/.test(quote.textContent)) quote.remove();
  }

  const title = article.querySelector("h1");
  document.title = `${title ? title.textContent : name} | Inside the Harness`;
  if (window.location.hash) {
    const target = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
    if (target) target.scrollIntoView();
  }
}

main();
