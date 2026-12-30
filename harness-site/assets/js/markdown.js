/*
  markdown.js: a small Markdown renderer for the course's written modules.

  It builds DOM nodes and never sets innerHTML, so nothing in a document can
  run as markup. It covers what the course files use: headings, paragraphs,
  lists (nested), block quotes, fenced code, tables, rules, and inline code,
  bold, italic and links. Anything else is shown as plain text.

  renderMarkdown(source, { link }) returns a DocumentFragment. `link(href)`
  maps a link target to { href } or null (null renders the text unlinked).
  `diagram(source)` may return a node to show in place of a Mermaid block.
*/

const make = (tag, textValue) => {
  const node = document.createElement(tag);
  if (textValue !== undefined) node.textContent = textValue;
  return node;
};

export const slug = (s) => s.toLowerCase().replace(/[^\w\s-]/g, "").trim().replace(/\s/g, "-"); // one hyphen per space, as GitHub does

const INLINE = new RegExp([
  "(`+)(.+?)\\1",                               // 1,2 code
  "!?\\[([^\\]]+)\\]\\(([^)\\s]+)(?:\\s+\"[^\"]*\")?\\)", // 3,4 link
  "\\*\\*(.+?)\\*\\*",                          // 5 bold
  "(?<![\\w*])\\*([^*\\s](?:[^*]*[^*\\s])?)\\*(?![\\w*])", // 6 italic *
  "(?<![\\w_])_([^_\\s](?:[^_]*[^_\\s])?)_(?![\\w_])",     // 7 italic _
  "<(kbd)>(.+?)</kbd>",                         // 8,9 kbd
  "<br\\s*/?>",                                 // line break
  "\\\\([\\\\`*_{}\\[\\]()#+\\-.!|<>])",        // 10 escape
].join("|"), "g");

function inline(parent, source, opts) {
  let at = 0;
  for (const m of source.matchAll(INLINE)) {
    if (m.index > at) parent.append(source.slice(at, m.index));
    at = m.index + m[0].length;
    if (m[2] !== undefined) parent.append(make("code", m[2]));
    else if (m[3] !== undefined) {
      const target = opts.link ? opts.link(m[4]) : { href: m[4] };
      if (m[0].startsWith("!") && target && !target.external) {
        const image = make("img");
        image.src = target.href;
        image.alt = m[3];
        parent.append(image);
        continue;
      }
      const node = target ? make("a") : make("span");
      if (target) {
        node.href = target.href;
        if (target.external) node.rel = "noopener noreferrer";
      }
      inline(node, m[3], opts);
      parent.append(node);
      if (target && target.note) parent.append(` (${target.note})`);
    } else if (m[5] !== undefined) inline(parent.appendChild(make("strong")), m[5], opts);
    else if (m[6] !== undefined) inline(parent.appendChild(make("em")), m[6], opts);
    else if (m[7] !== undefined) inline(parent.appendChild(make("em")), m[7], opts);
    else if (m[8] !== undefined) parent.append(make("kbd", m[9]));
    else if (m[10] !== undefined) parent.append(m[10]);
    else parent.append(make("br"));
  }
  if (at < source.length) parent.append(source.slice(at));
}

const FENCE = /^(\s*)(```+|~~~+)\s*([\w-]*)\s*$/;
const HEADING = /^(#{1,6})\s+(.*?)\s*#*\s*$/;
const RULE = /^\s*([-*_])(\s*\1){2,}\s*$/;
const ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const TABLE_RULE = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
const indentOf = (line) => line.match(/^\s*/)[0].length;

function blocks(parent, lines, opts) {
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i += 1; continue; }

    const fence = line.match(FENCE);
    if (fence) {
      const body = [];
      i += 1;
      while (i < lines.length && !(lines[i].trim().startsWith(fence[2]) && !lines[i].trim().slice(fence[2].length).trim())) {
        body.push(lines[i].slice(Math.min(fence[1].length, indentOf(lines[i]))));
        i += 1;
      }
      i += 1;
      const lang = fence[3];
      const drawn = lang === "mermaid" && opts.diagram ? opts.diagram(body.join("\n")) : null;
      if (drawn) { parent.append(drawn); continue; }
      const figure = make("figure");
      figure.className = "doc-code";
      if (lang) figure.append(make("figcaption", lang === "mermaid" ? "Diagram source (Mermaid)" : lang));
      figure.appendChild(make("pre")).append(make("code", body.join("\n")));
      parent.append(figure);
      continue;
    }

    const heading = line.match(HEADING);
    if (heading) {
      const node = make(`h${heading[1].length}`);
      inline(node, heading[2], opts);
      node.id = slug(node.textContent);
      parent.append(node);
      i += 1;
      continue;
    }

    if (RULE.test(line)) { parent.append(make("hr")); i += 1; continue; }

    if (/^\s*>/.test(line)) {
      const inner = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) { inner.push(lines[i].replace(/^\s*>\s?/, "")); i += 1; }
      blocks(parent.appendChild(make("blockquote")), inner, opts);
      continue;
    }

    if (line.includes("|") && i + 1 < lines.length && TABLE_RULE.test(lines[i + 1]) && lines[i + 1].includes("-")) {
      const wrap = make("div");
      wrap.className = "doc-table";
      const table = wrap.appendChild(make("table"));
      const head = table.appendChild(make("thead")).appendChild(make("tr"));
      for (const c of cells(line)) inline(head.appendChild(make("th")), c, opts);
      const body = table.appendChild(make("tbody"));
      i += 2;
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) {
        const row = body.appendChild(make("tr"));
        for (const c of cells(lines[i])) inline(row.appendChild(make("td")), c, opts);
        i += 1;
      }
      parent.append(wrap);
      continue;
    }

    const first = line.match(ITEM);
    if (first) {
      const base = first[1].length;
      const ordered = /\d/.test(first[2]);
      const list = make(ordered ? "ol" : "ul");
      if (ordered && parseInt(first[2], 10) !== 1) list.start = parseInt(first[2], 10);
      while (i < lines.length) {
        const m = lines[i].match(ITEM);
        if (!m || m[1].length !== base || /\d/.test(m[2]) !== ordered) break;
        const content = [m[3]];
        const inner = base + m[2].length + 1;
        i += 1;
        // The item runs on through indented lines, and through blank lines
        // that are followed by more indented content.
        while (i < lines.length) {
          const next = lines[i];
          if (!next.trim()) {
            let j = i + 1;
            while (j < lines.length && !lines[j].trim()) j += 1;
            if (j < lines.length && indentOf(lines[j]) > base) { content.push(""); i += 1; continue; }
            break;
          }
          if (indentOf(next) <= base) {
            if (ITEM.test(next) || HEADING.test(next) || FENCE.test(next) || /^\s*>/.test(next)) break;
            content.push(next.trim()); // a lazy continuation of the paragraph
          } else {
            content.push(next.slice(Math.min(inner, indentOf(next))));
          }
          i += 1;
        }
        const item = list.appendChild(make("li"));
        blocks(item, content, opts);
        // A one-paragraph item reads better without the paragraph wrapper.
        if (item.children.length === 1 && item.firstElementChild.tagName === "P") {
          item.replaceChildren(...item.firstElementChild.childNodes);
        } else if (item.firstElementChild && item.firstElementChild.tagName === "P" && !content.includes("")) {
          const p = item.firstElementChild;
          p.replaceWith(...p.childNodes);
        }
        while (i < lines.length && !lines[i].trim()) {
          let j = i;
          while (j < lines.length && !lines[j].trim()) j += 1;
          const m2 = j < lines.length ? lines[j].match(ITEM) : null;
          if (m2 && m2[1].length === base && /\d/.test(m2[2]) === ordered) i = j; else break;
        }
      }
      parent.append(list);
      continue;
    }

    const para = [line.trim()];
    i += 1;
    while (i < lines.length && lines[i].trim() && !FENCE.test(lines[i]) && !HEADING.test(lines[i])
      && !/^\s*>/.test(lines[i]) && !ITEM.test(lines[i]) && !RULE.test(lines[i])) {
      para.push(lines[i].trim());
      i += 1;
    }
    inline(parent.appendChild(make("p")), para.join(" "), opts);
  }
}

export function renderMarkdown(source, opts = {}) {
  const fragment = document.createDocumentFragment();
  blocks(fragment, source.replace(/\r\n?/g, "\n").split("\n"), opts);
  return fragment;
}
