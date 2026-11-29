#!/usr/bin/env python3
"""Render a target project's Reforge documents into one HTML page for review.

    python3 render.py <target> [phase]     phase like 01-map; default: STATUS.md

Writes <docs_dir>/.review/<phase>.html (ignored by git) and prints its
file:// URL. The page embeds every document under docs_dir; Markdown and
Mermaid are rendered in the browser. The Markdown files stay the source of
truth.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint  # noqa: E402

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
__STYLE__
</style>
</head>
<body>
<div class="layout">
  <nav id="nav"></nav>
  <main><div class="page"><div class="path" id="path"></div><article id="doc"></article></div></main>
</div>
<script id="data" type="application/json">__DATA__</script>
<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/dompurify@3.1.6/dist/purify.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>
const DATA = JSON.parse(document.getElementById("data").textContent);
const docs = DATA.docs;
const css = getComputedStyle(document.documentElement);
const tok = name => css.getPropertyValue(name).trim();
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
if (window.mermaid) mermaid.initialize({
  startOnLoad: false, securityLevel: "strict", theme: "base",
  themeVariables: {
    darkMode: dark, fontFamily: tok("--font"), fontSize: "14px",
    background: tok("--surface"), primaryColor: tok("--accent-soft"),
    primaryBorderColor: tok("--brand-b"), primaryTextColor: tok("--text"),
    secondaryColor: tok("--panel"), tertiaryColor: tok("--surface"),
    lineColor: tok("--muted"), textColor: tok("--text"),
  },
});

const LOGO = '<svg viewBox="0 0 128 128" aria-hidden="true"><defs><linearGradient id="rfg" x1="0" y1="0" x2="1" y2="1">' +
  '<stop offset="0" stop-color="#f08c00"/><stop offset="1" stop-color="#d9480f"/></linearGradient></defs>' +
  '<rect width="128" height="128" rx="28" fill="url(#rfg)"/>' +
  '<rect x="20" y="42" width="34" height="44" rx="5" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="9 6" stroke-linecap="round" opacity="0.75"/>' +
  '<path d="M61 64 h10 M66 56 l8 8 -8 8" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>' +
  '<rect x="80" y="42" width="30" height="44" rx="5" fill="#fff"/>' +
  '<rect x="86" y="51" width="18" height="4" rx="2" fill="#d9480f"/><rect x="86" y="61" width="18" height="4" rx="2" fill="#f08c00"/>' +
  '<rect x="86" y="71" width="12" height="4" rx="2" fill="#d9480f"/></svg>';

// The tone of every status, state, result and decision word the templates use.
const TONES = {};
for (const [tone, words] of Object.entries({
  ok: ["approved", "accepted", "done", "works", "verified", "applied", "adopt", "keep", "changed-on-purpose", "live"],
  warn: ["in-review", "in review", "proposed", "in-progress", "in progress", "incomplete", "unsettled", "later", "accepted-gap"],
  bad: ["changes-requested", "changes requested", "defect", "risk", "missing", "failing", "superseded"],
  info: ["draft", "unclear", "rejected"],
})) for (const w of words) TONES[w] = tone;
const toneOf = v => TONES[String(v || "").trim().toLowerCase()] || "idle";
// Columns whose cells are one of those words, and what their rows count.
const STATE_COLUMNS = { state: "behaviours", result: "results", outcome: "findings",
                        status: "items", decision: "decisions" };
const CITE = /^[\w./@+-]+:\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*$/;

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function frontmatter(text) {
  const m = text.match(/^---\n([\s\S]*?)\n---\n?/);
  if (!m) return [{}, text];
  const fm = {};
  for (const line of m[1].split("\n")) {
    const kv = line.match(/^([\w-]+):\s*(.*?)\s*(#.*)?$/);
    if (kv) fm[kv[1]] = kv[2];
  }
  return [fm, text.slice(m[0].length)];
}

function resolve(from, href) {
  const parts = from.split("/").slice(0, -1);
  for (const p of href.split("/")) {
    if (p === "..") {
      if (parts.length && parts[parts.length - 1] !== "..") parts.pop(); else parts.push("..");
    } else if (p !== "." && p !== "") parts.push(p);
  }
  return parts.join("/");
}

function title(path) {
  const [, body] = frontmatter(docs[path] || "");
  const h = body.match(/^#\s+(.+)$/m);
  return h ? h[1] : path;
}

// Phase progress, read from the status table of STATUS.md.
function phases() {
  const text = docs[DATA.docsDir + "/STATUS.md"];
  if (!text) return null;
  const rows = [];
  for (const line of text.split("\n")) {
    const m = line.match(/^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|/);
    if (m) rows.push({ name: m[2], status: m[3].toLowerCase() });
  }
  return rows.length ? rows : null;
}

function buildNav(current) {
  const groups = [["Review", []], ["Workspace", []], ["Features", []],
                  ["Project ADRs", []], ["History", []], ["Other", []]];
  const g = Object.fromEntries(groups);
  const ws = DATA.docsDir + "/", adr = DATA.adrDir + "/";
  for (const key of Object.keys(docs).sort()) {
    if (key.startsWith(adr)) {
      const r = key.slice(adr.length);
      g["Project ADRs"].push([key, r === "README.md" ? "ADR index" : title(key)]);
      continue;
    }
    if (!key.startsWith(ws)) { g.Other.push([key, key]); continue; }
    const p = key.slice(ws.length);
    if (/^phases\/[^/]+\/README\.md$/.test(p)) g.Review.push([key, p.split("/")[1] + " review"]);
    else if (/^phases\//.test(p)) g.Review.push([key, p.split("/").slice(1).join(" / ").replace(".md", "")]);
    else if (/^features\//.test(p)) g.Features.push([key, p.split("/").slice(1).join(" / ").replace(".md", "")]);
    else if (/^history\//.test(p)) g.History.push([key, p.slice(8, 12) + " " + title(key)]);
    else if (p.indexOf("/") === -1) g.Workspace.push([key, p.replace(".md", "")]);
    else g.Other.push([key, p]);
  }
  const nav = document.getElementById("nav");
  nav.innerHTML = "";
  const brand = el("div", "brand");
  brand.innerHTML = LOGO;
  const names = el("div");
  names.appendChild(el("b", "", DATA.project));
  names.appendChild(el("span", "", "Reforge · " + DATA.generated));
  brand.appendChild(names);
  nav.appendChild(brand);

  const ph = phases();
  if (ph) {
    const box = el("div", "phases");
    box.appendChild(el("div", "label", "Phases"));
    const bar = el("div", "bar");
    let now = null, done = 0;
    for (const r of ph) {
      const s = el("span");
      s.title = r.name + ": " + r.status;
      if (r.status === "approved") { s.className = "done"; done++; }
      else if (r.status !== "not started" && !now) { s.className = "now"; now = r; }
      bar.appendChild(s);
    }
    box.appendChild(bar);
    const t = el("div", "now-text");
    if (now) {
      t.append((ph.indexOf(now) + 1) + " of " + ph.length + " · ");
      t.appendChild(el("strong", "", now.name));
      t.append(" " + now.status);
    } else t.textContent = done + " of " + ph.length + " approved";
    box.appendChild(t);
    nav.appendChild(box);
  }

  for (const [name, items] of groups) {
    if (!items.length) continue;
    const group = el("div", "group");
    group.appendChild(el("div", "label", name));
    for (const [p, label] of items) {
      const a = el("a");
      a.href = "#/" + p;
      a.appendChild(el("span", "", label));
      const status = frontmatter(docs[p] || "")[0].status;
      if (status) {
        const d = el("span", "dot tone-" + toneOf(status));
        d.title = status;
        a.appendChild(d);
      }
      if (p === current) a.className = "active";
      group.appendChild(a);
    }
    nav.appendChild(group);
  }
}

// Chips for the cells of state-like columns; counts for the first such table.
function decorateTables(doc) {
  let summary = null;
  for (const t of doc.querySelectorAll("table")) {
    const heads = [...t.querySelectorAll("thead th")].map(th => th.textContent.trim().toLowerCase());
    const cols = heads.map((h, i) => (h in STATE_COLUMNS ? i : -1)).filter(i => i >= 0);
    for (const tr of t.querySelectorAll("tbody tr")) {
      for (const i of cols) {
        const td = tr.children[i];
        if (!td || td.children.length) continue;
        const v = td.textContent.trim();
        const tone = toneOf(v);
        if (!v || tone === "idle" && !/^[a-z-]+$/.test(v)) continue;
        td.textContent = "";
        td.appendChild(el("span", "chip tone-" + tone, v));
      }
    }
    if (!summary && cols.length) {
      const col = cols.includes(heads.indexOf("state")) ? heads.indexOf("state") : cols[0];
      const counts = new Map();
      let total = 0;
      for (const tr of t.querySelectorAll("tbody tr")) {
        const v = (tr.children[col] || {}).textContent;
        if (!v || !v.trim()) continue;
        total++;
        const k = v.trim().toLowerCase();
        counts.set(k, (counts.get(k) || 0) + 1);
      }
      // Counts only for a column of a few short state words, not free text.
      const words = [...counts.keys()].every(k => /^[a-z][a-z -]{0,20}$/.test(k));
      if (total > 1 && words && counts.size <= 6) summary = { noun: STATE_COLUMNS[heads[col]], total, counts };
    }
  }
  return summary;
}

function summaryCards(s) {
  const box = el("div", "summary");
  const card = (n, label, tone) => {
    const d = el("div");
    d.appendChild(el("b", tone ? "tone-" + tone : "", String(n)));
    d.appendChild(el("span", "", label));
    box.appendChild(d);
  };
  card(s.total, s.noun);
  for (const [k, n] of s.counts) card(n, k, toneOf(k));
  return box;
}

async function show(path) {
  if (!(path in docs)) path = DATA.start;
  buildNav(path);
  document.getElementById("path").textContent = path;
  const [fm, body] = frontmatter(docs[path]);
  const doc = document.getElementById("doc");
  if (!window.marked) {
    doc.innerHTML = "";
    const pre = document.createElement("pre"); pre.textContent = body; doc.appendChild(pre);
    return;
  }
  const html = marked.parse(body.replace(/<!--[\s\S]*?-->/g, ""));
  doc.innerHTML = window.DOMPurify ? DOMPurify.sanitize(html) : html;
  const meta = el("div", "meta");
  for (const [k, v] of Object.entries(fm)) {
    if (k === "status") meta.appendChild(el("span", "chip status tone-" + toneOf(v), v));
    else meta.appendChild(el("span", "chip", k + ": " + v));
  }
  const counts = decorateTables(doc);
  const h1 = doc.querySelector("h1");
  const after = h1 ? h1.nextSibling : doc.firstChild;
  if (meta.children.length) doc.insertBefore(meta, after);
  if (counts) doc.insertBefore(summaryCards(counts), after);
  for (const c of doc.querySelectorAll("code")) {
    if (!c.closest("pre") && CITE.test(c.textContent.trim())) c.classList.add("cite");
  }
  for (const t of doc.querySelectorAll("table")) {
    const w = document.createElement("div"); w.className = "table-wrap";
    t.replaceWith(w); w.appendChild(t);
  }
  for (const a of doc.querySelectorAll("a[href]")) {
    const href = a.getAttribute("href");
    if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("#")) { a.target = "_blank"; continue; }
    const target = resolve(path, href.split("#")[0]);
    if (target in docs) a.href = "#/" + target;
    else { a.classList.add("missing"); a.title = "not found: " + target; a.removeAttribute("href"); }
  }
  const blocks = doc.querySelectorAll("pre code.language-mermaid");
  for (const code of blocks) {
    const div = document.createElement("div");
    div.className = "mermaid"; div.textContent = code.textContent;
    code.parentElement.replaceWith(div);
  }
  if (window.mermaid && blocks.length) {
    try { await mermaid.run({ nodes: doc.querySelectorAll(".mermaid") }); } catch (e) { console.warn(e); }
  }
  window.scrollTo(0, 0);
}

addEventListener("hashchange", () => show(decodeURIComponent(location.hash.slice(2))));
show(location.hash.length > 2 ? decodeURIComponent(location.hash.slice(2)) : DATA.start);
</script>
</body>
</html>
"""


def render(target: Path, phase: str | None) -> Path:
    cfg = lint.read_config(target)
    p = lint.paths_of(target)
    docs_dir = p.docs_dir
    import os
    rel = lambda path: Path(os.path.relpath(path, target)).as_posix()  # noqa: E731
    docs_rel = rel(docs_dir)
    adr_rel = rel(p.adr_dir)
    # Keys are paths relative to the workspace (with ".." for a new project
    # outside it), so links between the workspace and the ADRs resolve.
    docs = {rel(path): path.read_text(encoding="utf-8", errors="replace")
            for path in lint.load_docs(p)}
    start = f"{docs_rel}/phases/{phase}/README.md" if phase else f"{docs_rel}/STATUS.md"
    if start not in docs:
        start = f"{docs_rel}/STATUS.md" if f"{docs_rel}/STATUS.md" in docs else next(iter(docs), "")
    from datetime import datetime
    data = {
        "project": cfg.get("project_name", target.name),
        "docsDir": docs_rel,
        "adrDir": adr_rel,
        "start": start,
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "docs": docs,
    }
    # "<" only occurs inside JSON strings; as \u003c it can neither close the script
    # element nor open a comment, and it stays valid JSON ("<\\!--" was not).
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    title = f"{data['project']} review" if phase else f"{data['project']} docs"
    style = (Path(__file__).resolve().parent / "review.css").read_text(encoding="utf-8")
    html = PAGE.replace("__STYLE__", style).replace("__TITLE__", title).replace("__DATA__", payload)

    out_dir = docs_dir / ".review"
    out_dir.mkdir(exist_ok=True)
    ignore = docs_dir / ".gitignore"
    lines = ignore.read_text().splitlines() if ignore.exists() else []
    if ".review/" not in lines:
        ignore.write_text("\n".join(lines + [".review/"]) + "\n")
    out = out_dir / f"{phase or 'index'}.html"
    out.write_text(html, encoding="utf-8")
    return out


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3) or argv[1] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    target = Path(argv[1]).resolve()
    if not (target / ".reforge.yml").exists():
        print(f"error: {target}/.reforge.yml not found", file=sys.stderr)
        return 2
    out = render(target, argv[2] if len(argv) == 3 else None)
    print(out.as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
