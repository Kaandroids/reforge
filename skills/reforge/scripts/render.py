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
<style>
:root {
  --bg: #fbfaf8; --panel: #f2f0ec; --text: #1f1d1a; --muted: #6b665f;
  --line: #dedad3; --accent: #2f5fb3; --code: #efece6;
  --ok: #2d7a46; --warn: #a36a00; --info: #2f5fb3; --bad: #b3261e;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #171614; --panel: #1f1e1b; --text: #ebe8e2; --muted: #a29d94;
    --line: #34322e; --accent: #8fb0ef; --code: #26241f;
    --ok: #6cc28a; --warn: #e0a84a; --info: #8fb0ef; --bad: #f08a80;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
.layout { display: grid; grid-template-columns: 280px 1fr; min-height: 100vh; }
nav { background: var(--panel); border-right: 1px solid var(--line); padding: 20px 16px;
  position: sticky; top: 0; height: 100vh; overflow-y: auto; }
nav h1 { font-size: 15px; margin: 0 0 4px; }
nav .sub { color: var(--muted); font-size: 12px; margin-bottom: 16px; }
nav h2 { font-size: 11px; text-transform: uppercase; letter-spacing: .06em;
  color: var(--muted); margin: 18px 0 6px; }
nav a { display: block; padding: 3px 8px; border-radius: 6px; color: var(--text);
  text-decoration: none; font-size: 13.5px; }
nav a:hover { background: var(--line); }
nav a.active { background: var(--accent); color: var(--bg); }
main { padding: 32px 16px 80px; max-width: 980px; width: 100%; margin: 0 auto; min-width: 0; }
.path { color: var(--muted); font-size: 12px; font-family: ui-monospace, monospace; }
.meta { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 20px; }
.chip { font-size: 12px; padding: 2px 8px; border-radius: 999px; border: 1px solid var(--line);
  color: var(--muted); }
.chip.status { font-weight: 600; }
.chip.s-approved, .chip.s-accepted, .chip.s-done { color: var(--ok); border-color: var(--ok); }
.chip.s-in-review, .chip.s-proposed, .chip.s-in-progress { color: var(--warn); border-color: var(--warn); }
.chip.s-draft { color: var(--info); border-color: var(--info); }
.chip.s-changes-requested { color: var(--bad); border-color: var(--bad); }
article h1 { font-size: 26px; line-height: 1.25; margin: 4px 0 0; }
article h2 { font-size: 19px; margin: 32px 0 8px; padding-bottom: 4px; border-bottom: 1px solid var(--line); }
article h3 { font-size: 16px; margin: 24px 0 6px; }
article a { color: var(--accent); }
article code { background: var(--code); padding: 1px 5px; border-radius: 4px; font-size: 13px; }
article pre { background: var(--code); padding: 12px; border-radius: 8px; overflow-x: auto; }
article pre code { padding: 0; }
.table-wrap { overflow-x: auto; margin: 12px 0; }
article table { border-collapse: collapse; font-size: 13.5px; min-width: 100%; }
article th, article td { border: 1px solid var(--line); padding: 6px 10px; text-align: left; vertical-align: top; }
article th { background: var(--panel); }
.mermaid { background: #fff; border-radius: 8px; padding: 12px; margin: 12px 0; overflow-x: auto; text-align: center; }
.missing { color: var(--bad); }
@media (max-width: 760px) {
  .layout { grid-template-columns: 1fr; }
  nav { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }
}
</style>
</head>
<body>
<div class="layout">
  <nav id="nav"></nav>
  <main><div class="path" id="path"></div><div class="meta" id="meta"></div><article id="doc"></article></main>
</div>
<script id="data" type="application/json">__DATA__</script>
<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/dompurify@3.1.6/dist/purify.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>
const DATA = JSON.parse(document.getElementById("data").textContent);
const docs = DATA.docs;
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
if (window.mermaid) mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "default" });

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
  const h = document.createElement("h1"); h.textContent = DATA.project; nav.appendChild(h);
  const sub = document.createElement("div"); sub.className = "sub";
  sub.textContent = "Reforge documents, " + DATA.generated; nav.appendChild(sub);
  for (const [name, items] of groups) {
    if (!items.length) continue;
    const hh = document.createElement("h2"); hh.textContent = name; nav.appendChild(hh);
    for (const [p, label] of items) {
      const a = document.createElement("a");
      a.href = "#/" + p; a.textContent = label;
      if (p === current) a.className = "active";
      nav.appendChild(a);
    }
  }
}

async function show(path) {
  if (!(path in docs)) path = DATA.start;
  buildNav(path);
  document.getElementById("path").textContent = path;
  const [fm, body] = frontmatter(docs[path]);
  const meta = document.getElementById("meta");
  meta.innerHTML = "";
  for (const [k, v] of Object.entries(fm)) {
    const c = document.createElement("span");
    c.className = "chip" + (k === "status" ? " status s-" + v : "");
    c.textContent = k === "status" ? v : k + ": " + v;
    meta.appendChild(c);
  }
  const doc = document.getElementById("doc");
  if (!window.marked) {
    doc.innerHTML = "";
    const pre = document.createElement("pre"); pre.textContent = body; doc.appendChild(pre);
    return;
  }
  const html = marked.parse(body.replace(/<!--[\s\S]*?-->/g, ""));
  doc.innerHTML = window.DOMPurify ? DOMPurify.sanitize(html) : html;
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
    html = PAGE.replace("__TITLE__", title).replace("__DATA__", payload)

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
