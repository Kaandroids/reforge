#!/usr/bin/env python3
"""Reforge documentation lint.

Checks the rules marked (lint) in conventions.md on a target project's Reforge
documents. Standard library only.

    python3 lint.py <target>          target = project root containing .reforge.yml
    python3 lint.py <target> --file <document>
                                      only the findings in that document, e.g. a
                                      mapper checking its own as-is.md

Exit status: 0 no errors, 1 errors found, 2 usage or setup problem.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "templates"

GENERIC_STATUS = {"draft", "in-review", "approved"}
STATES = {"works", "defect", "incomplete", "risk", "unclear"}
NEEDS_DECISION = {"defect", "incomplete", "risk"}
IMPROVEMENT_KINDS = {"fix", "complete", "harden", "enhance", "modernize"}
DECISIONS = {"adopt", "keep", "later", "reject"}
MAX_NODES = 12
# HTML element names: a design document names them (<style>, <label>), and no
# template placeholder uses one.
HTML_TAGS = {"br", "b", "i", "em", "strong", "sub", "sup", "details", "summary",
             "code", "kbd", "p", "div", "span", "a", "img", "hr", "u", "s",
             "html", "head", "body", "title", "meta", "link", "style", "script", "noscript",
             "header", "footer", "main", "nav", "section", "article", "aside", "template",
             "form", "label", "input", "button", "select", "option", "textarea", "fieldset",
             "legend", "table", "thead", "tbody", "tr", "td", "th", "ul", "ol", "li", "dl",
             "dt", "dd", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "iframe", "svg", "canvas",
             "dialog", "picture", "source", "video", "audio", "small", "mark", "time"}

BEHAVIOUR_REF = re.compile(r"\b([a-z0-9]+(?:-[a-z0-9]+)*)#B(\d+)\b")
CODE_REF = re.compile(r"^([\w./@+-]+):(\d+)(?:-(\d+))?$")
LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)\)")
PLACEHOLDER = re.compile(r"<([A-Za-z][^<>\n]{0,60})>")
# Quoted text is content, not a template placeholder: a message such as
# "Letter not found: <id>" or a UI text such as "Willkommen, <ad>".
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|„[^“”\n]*[“”]|«[^»\n]*»')


# --------------------------------------------------------------------------- #
# Results

@dataclass
class Finding:
    level: str  # error | warning
    path: str
    line: int
    rule: str
    message: str


@dataclass
class Report:
    root: Path
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, path: Path | str, line: int, rule: str, message: str) -> None:
        rel = os.path.relpath(path, self.root) if isinstance(path, Path) else path
        self.findings.append(Finding(level, rel, line, rule, message))

    def error(self, *args) -> None:
        self.add("error", *args)

    def warn(self, *args) -> None:
        self.add("warning", *args)


# --------------------------------------------------------------------------- #
# Markdown parsing

@dataclass
class Heading:
    level: int
    text: str
    line: int


@dataclass
class Doc:
    path: Path
    text: str
    lines: list[str]
    frontmatter: dict[str, str]
    fm_lines: dict[str, int]
    body_start: int                # index into lines where the body starts
    code_mask: list[bool]          # True for lines inside ``` fences (and the fences)
    headings: list[Heading]

    def visible_lines(self):
        """(line number, text) for body lines outside code fences, HTML comments removed."""
        in_comment = False
        for i in range(self.body_start, len(self.lines)):
            if self.code_mask[i]:
                continue
            line = self.lines[i]
            out = ""
            pos = 0
            while pos < len(line):
                if in_comment:
                    end = line.find("-->", pos)
                    if end == -1:
                        pos = len(line)
                    else:
                        in_comment = False
                        pos = end + 3
                else:
                    start = line.find("<!--", pos)
                    if start == -1:
                        out += line[pos:]
                        pos = len(line)
                    else:
                        out += line[pos:start]
                        in_comment = True
                        pos = start + 4
            yield i + 1, out


def strip_inline_code(text: str) -> tuple[str, list[str]]:
    spans = re.findall(r"`([^`]+)`", text)
    return re.sub(r"`[^`]+`", "``", text), spans


def parse_doc(path: Path) -> Doc:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    fm: dict[str, str] = {}
    fm_lines: dict[str, int] = {}
    body_start = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                body_start = j + 1
                break
            m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", lines[j])
            if m:
                value = re.sub(r"\s+#.*$", "", m.group(2)).strip()
                fm[m.group(1)] = value
                fm_lines[m.group(1)] = j + 1
        else:
            body_start = 0
            fm = {}
    mask = [False] * len(lines)
    fence = None
    for i, line in enumerate(lines):
        s = line.strip()
        if fence is None and i >= body_start and s.startswith("```"):
            fence = i
            mask[i] = True
        elif fence is not None:
            mask[i] = True
            if s.startswith("```"):
                fence = None
    headings = []
    for i in range(body_start, len(lines)):
        if mask[i]:
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", lines[i])
        if m:
            headings.append(Heading(len(m.group(1)), m.group(2).strip(), i + 1))
    return Doc(path, text, lines, fm, fm_lines, body_start, mask, headings)


def mermaid_blocks(doc: Doc) -> list[tuple[int, list[str]]]:
    blocks = []
    i = doc.body_start
    while i < len(doc.lines):
        if doc.lines[i].strip().startswith("```mermaid"):
            start = i
            body = []
            i += 1
            while i < len(doc.lines) and not doc.lines[i].strip().startswith("```"):
                body.append(doc.lines[i])
                i += 1
            blocks.append((start + 1, body))
        i += 1
    return blocks


def section(doc: Doc, title: str) -> tuple[int, int] | None:
    """Line index range [start, end) of a section's content, including subsections."""
    for k, h in enumerate(doc.headings):
        if h.text == title:
            end = len(doc.lines)
            for later in doc.headings[k + 1:]:
                if later.level <= h.level:
                    end = later.line - 1
                    break
            return h.line, end
    return None


def tables_in(doc: Doc, start: int, end: int) -> list[tuple[list[str], list[tuple[int, list[str]]]]]:
    """Tables in lines[start:end]: (header cells, [(line number, cells)])."""
    tables = []
    i = start
    while i < end:
        if doc.code_mask[i] or not doc.lines[i].lstrip().startswith("|"):
            i += 1
            continue
        block = []
        while i < end and doc.lines[i].lstrip().startswith("|") and not doc.code_mask[i]:
            block.append((i + 1, doc.lines[i]))
            i += 1
        if len(block) >= 2 and re.match(r"^\s*\|[\s:|-]+\|\s*$", block[1][1]):
            header = split_row(block[0][1])
            rows = [(n, split_row(t)) for n, t in block[2:]]
            tables.append((header, rows))
    return tables


def split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells, cur, in_code = [], "", False
    for ch in s:
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def column(header: list[str], name: str) -> int | None:
    for i, h in enumerate(header):
        if h.strip().lower() == name.lower():
            return i
    return None


def cell(row: list[str], idx: int | None) -> str:
    if idx is None or idx >= len(row):
        return ""
    return row[idx].strip()


def plain(text: str) -> str:
    """A table cell without code ticks and surrounding emphasis. Underscores
    inside a value (SMTP_PASSWORD) are kept."""
    return text.replace("`", "").strip().strip("*_").strip()


# --------------------------------------------------------------------------- #
# Templates

def template_for(rel: Path) -> str | None:
    parts = rel.parts
    name = rel.name
    if len(parts) == 1:
        return {
            "STATUS.md": "status.md",
            "drivers.md": "drivers.md",
            "architecture.md": "architecture.md",
            "improvements.md": "improvements.md",
            "roadmap.md": "roadmap.md",
            "connections.md": "connections.md",
        }.get(name)
    if parts[0] == "history" and len(parts) == 2:
        return "history.md"
    if parts[0] == "features" and len(parts) == 3:
        return {"as-is.md": "feature-as-is.md", "to-be.md": "feature-to-be.md",
                "plan.md": "plan.md"}.get(name)
    if parts[0] == "phases" and len(parts) == 3:
        if parts[1] == "06-build" and re.match(r"^M\d+\.md$", name):
            return "milestone.md"
        if parts[1] == "06-build" and re.match(r"^R\d+\.md$", name):
            return "increment.md"
        return {"README.md": "phase-review.md", "APPROVAL.md": "approval.md",
                "HANDOFF.md": "handoff.md", "progress.md": "progress.md",
                "issues.md": "issues.md", "parity.md": "parity.md",
                "findings.md": "findings.md"}.get(name)
    return None


_template_cache: dict[str, Doc] = {}


def load_template(name: str) -> Doc:
    if name not in _template_cache:
        _template_cache[name] = parse_doc(TEMPLATES / name)
    return _template_cache[name]


def required_headings(tpl: Doc) -> list[str]:
    return [h.text for h in tpl.headings if h.level in (2, 3) and "<" not in h.text]


def allowed_status(tpl_name: str) -> set[str] | None:
    if tpl_name == "adr.md":
        return None  # checked separately
    if tpl_name == "history.md":
        return {"recorded"}
    if tpl_name == "approval.md":
        return {"approved", "changes-requested"}
    if tpl_name == "design.md":
        return {"proposed", "accepted"}
    if tpl_name == "progress.md":
        return {"in-progress", "done"}
    return GENERIC_STATUS


# --------------------------------------------------------------------------- #
# Checks: every document

def check_structure(r: Report, doc: Doc, tpl_name: str) -> None:
    tpl = load_template(tpl_name)
    if tpl.frontmatter:
        if not doc.frontmatter:
            r.error(doc.path, 1, "frontmatter", "frontmatter is missing")
        else:
            status = doc.frontmatter.get("status", "")
            line = doc.fm_lines.get("status", 1)
            allowed = allowed_status(tpl_name)
            if not status:
                r.error(doc.path, 1, "frontmatter", "frontmatter has no status")
            elif tpl_name == "adr.md":
                if not re.match(r"^(proposed|accepted|superseded-by-\d{4})$", status):
                    r.error(doc.path, line, "frontmatter",
                            f"ADR status '{status}' is not proposed, accepted or superseded-by-NNNN")
            elif allowed and status not in allowed:
                r.error(doc.path, line, "frontmatter",
                        f"status '{status}' is not one of {', '.join(sorted(allowed))}")
            for key in tpl.frontmatter:
                if key not in doc.frontmatter:
                    r.error(doc.path, 1, "frontmatter", f"frontmatter field '{key}' is missing")
            for key, value in doc.frontmatter.items():
                if PLACEHOLDER.search(value):
                    r.error(doc.path, doc.fm_lines[key], "placeholder",
                            f"frontmatter '{key}' still holds a template placeholder: {value}")

    # Sections present and in template order.
    wanted = required_headings(tpl)
    have = [h.text for h in doc.headings]
    pos = 0
    for title in wanted:
        try:
            pos = have.index(title, pos) + 1
        except ValueError:
            if title in have:
                r.error(doc.path, 1, "sections", f"section '{title}' is out of template order")
            else:
                r.error(doc.path, 1, "sections", f"section '{title}' is missing")

    # Empty sections must say None.
    for k, h in enumerate(doc.headings):
        if h.text not in wanted:
            continue
        nxt = doc.headings[k + 1] if k + 1 < len(doc.headings) else None
        if nxt and nxt.level > h.level:
            continue  # has subsections
        end = nxt.line - 1 if nxt else len(doc.lines)
        if section_is_empty(doc, h.line, end):
            r.error(doc.path, h.line, "empty-section",
                    f"section '{h.text}' is empty; write 'None.' if there is nothing to say")


def section_is_empty(doc: Doc, start: int, end: int) -> bool:
    content = []
    for n, text in doc.visible_lines():
        if start < n <= end and text.strip():
            content.append((n, text))
    for i in range(start, end):
        if doc.code_mask[i] and doc.lines[i].strip().startswith("```mermaid"):
            return False
    if not content:
        return True
    if any(not text.strip().startswith("|") for _, text in content):
        return False
    # Only tables: empty if every data row has only empty cells.
    tables = tables_in(doc, start, end)
    if not tables:
        return False
    return all(all(not any(c for c in row) for _, row in rows) for _, rows in tables)


def check_tables(r: Report, doc: Doc) -> None:
    """Rows that belong to no table: usually a blank line split a table, and every
    row after it silently stops being part of it."""
    i = doc.body_start
    while i < len(doc.lines):
        if doc.code_mask[i] or not doc.lines[i].lstrip().startswith("|"):
            i += 1
            continue
        start = i
        while i < len(doc.lines) and doc.lines[i].lstrip().startswith("|") and not doc.code_mask[i]:
            i += 1
        block = doc.lines[start:i]
        if len(block) < 2 or not re.match(r"^\s*\|[\s:|-]+\|\s*$", block[1]):
            r.error(doc.path, start + 1, "tables",
                    f"{len(block)} table row(s) outside any table; a blank line probably split the "
                    "table above, so these rows are not read")


def outside_code_spans(lines):
    """(line number, text without inline code) per line. A code span may wrap onto
    the next line of its paragraph; a blank line ends it."""
    in_code = False
    for n, text in lines:
        if not text.strip():
            in_code = False
        out = []
        for k, part in enumerate(re.split(r"(?<!\\)`", text)):  # \` is a literal backtick
            if k:
                in_code = not in_code
            if not in_code:
                out.append(part)
        yield n, " ".join(out)


def check_placeholders(r: Report, doc: Doc) -> None:
    for n, stripped in outside_code_spans(doc.visible_lines()):
        stripped = QUOTED.sub("", stripped)
        for m in PLACEHOLDER.finditer(stripped):
            tag = m.group(1).split()[0].strip("/").lower()
            if tag in HTML_TAGS:
                continue
            r.warn(doc.path, n, "placeholder", f"template placeholder left: <{m.group(1)}>")


def check_links(r: Report, doc: Doc) -> None:
    for n, text in doc.visible_lines():
        stripped, _ = strip_inline_code(text)
        for m in LINK.finditer(stripped):
            target = m.group(2)
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                continue
            if "<" in target:
                continue  # reported as a placeholder
            path = target.split("#", 1)[0]
            if not path:
                continue
            if not (doc.path.parent / path).exists():
                r.error(doc.path, n, "links", f"link target does not exist: {target}")


def check_code_refs(r: Report, doc: Doc, p: "Paths") -> None:
    cache: dict[Path, int | None] = {}
    for n, text in doc.visible_lines():
        _, spans = strip_inline_code(text)
        for span in spans:
            m = CODE_REF.match(span.strip())
            if not m:
                continue
            if "<" in span or span.startswith("path/"):
                continue
            name = m.group(1)
            file = resolve_ref(p, name)
            looks_like_path = "/" in name or re.search(r"\.[A-Za-z0-9]+$", name)
            if not looks_like_path and not file.is_file():
                continue  # host:port, time stamps and the like
            if file not in cache:
                try:
                    with open(file, "rb") as fh:
                        cache[file] = sum(1 for _ in fh)
                except OSError:
                    cache[file] = None
            count = cache[file]
            if count is None:
                r.error(doc.path, n, "code-refs",
                        f"`{span}` is not a path:line reference to an existing file")
                continue
            last = int(m.group(3) or m.group(2))
            first = int(m.group(2))
            if first < 1 or last > count:
                r.error(doc.path, n, "code-refs",
                        f"{span} points past the end of the file ({count} lines)")


# --------------------------------------------------------------------------- #
# Diagrams

EDGE = re.compile(r"<?(?:-{2,}|={2,}|-\.+-?)(?:>|o|x)?|&")


def count_nodes(body: list[str]) -> tuple[str, int]:
    lines = [l.split("%%", 1)[0].strip() for l in body]
    lines = [l for l in lines if l]
    if not lines:
        return "", 0
    kind = lines[0].split()[0]
    if kind == "sequenceDiagram":
        names = set()
        for l in lines[1:]:
            m = re.match(r"^(?:participant|actor)\s+(\S+)", l)
            if m:
                names.add(m.group(1))
                continue
            m = re.match(r"^([^\s:+-][^:]*?)\s*-[-)x>]*[>)x]\+?-?\s*([^:]+?)\s*:", l)
            if m:
                names.update({m.group(1).strip(), m.group(2).strip().lstrip("+-")})
        return kind, len(names)
    if kind not in ("flowchart", "graph"):
        return kind, -1
    ids = set()
    for l in lines[1:]:
        if re.match(r"^(subgraph|end\b|classDef|class\s|style\s|linkStyle|click\s|direction\s)", l):
            continue
        l = re.sub(r"\|[^|]*\|", " ", l)                       # edge labels |text|
        l = re.sub(r"--\s+[^->]+?\s+-->", "-->", l)              # -- text -->
        l = re.sub(r"-\.\s+[^.]+?\s+\.->", "-.->", l)           # -. text .->
        l = re.sub(r"==\s+[^=>]+?\s+==>", "==>", l)              # == text ==>
        l = re.sub(r'"[^"]*"', "", l)                            # quoted labels
        prev = None
        while prev != l:                                         # shape contents
            prev = l
            l = re.sub(r"(\(\[|\[\(|\[\[|\(\(|\{\{|\[/|\[\\|\[|\(|\{)[^\[\]\(\)\{\}]*(\]\)|\)\]|\]\]|\)\)|\}\}|/\]|\\\]|\]|\)|\})", "", l)
        l = re.sub(r":::\w+", "", l)
        for part in EDGE.split(l):
            token = part.strip()
            if re.match(r"^[A-Za-z_][\w-]*$", token):
                ids.add(token)
    return kind, len(ids)


def check_diagrams(r: Report, doc: Doc, require_one: bool, strict_size: bool) -> None:
    blocks = mermaid_blocks(doc)
    if require_one and len(blocks) != 1:
        r.error(doc.path, 1, "diagram", f"expected exactly one Mermaid diagram, found {len(blocks)}")
    for line, body in blocks:
        kind, n = count_nodes(body)
        if n == 0:
            r.error(doc.path, line, "diagram", "diagram is empty")
        elif n < 0:
            r.warn(doc.path, line, "diagram", f"diagram type '{kind}' is not checked; use flowchart or sequenceDiagram")
        elif n > MAX_NODES:
            msg = f"diagram has {n} nodes; at most {MAX_NODES}"
            (r.error if strict_size else r.warn)(doc.path, line, "diagram", msg)


# --------------------------------------------------------------------------- #
# Feature documents

def behaviour_rows(doc: Doc):
    """[(line, id, state)] from the 'Expected behaviour' table."""
    sec = section(doc, "Expected behaviour")
    if not sec:
        return None
    out = []
    for header, rows in tables_in(doc, sec[0], sec[1]):
        id_col, kind_col = column(header, "ID"), column(header, "State")
        if id_col is None or kind_col is None:
            return None
        for n, row in rows:
            if not any(row):
                continue
            out.append((n, plain(cell(row, id_col)), plain(cell(row, kind_col)).lower()))
    return out


def check_as_is(r: Report, doc: Doc) -> list[tuple[str, str, int]]:
    """Returns [(behaviour id, kind, line)]."""
    rows = behaviour_rows(doc)
    sec = section(doc, "Expected behaviour")
    if rows is None:
        if sec and not section_is_empty(doc, sec[0], sec[1]) and \
                "None." not in "\n".join(doc.lines[sec[0]:sec[1]]):
            r.error(doc.path, sec[0], "behaviour",
                    "'Expected behaviour' needs a table with ID and State columns")
        return []
    seen = set()
    result = []
    for n, bid, kind in rows:
        if not re.match(r"^B\d+$", bid):
            r.error(doc.path, n, "behaviour", f"behaviour id '{bid}' is not B<number>")
            continue
        if bid in seen:
            r.error(doc.path, n, "behaviour", f"behaviour id {bid} is used twice")
        seen.add(bid)
        if kind not in STATES:
            r.error(doc.path, n, "behaviour",
                    f"{bid}: state '{kind}' is not one of {', '.join(sorted(STATES))}")
        result.append((bid, kind, n))
    return result


def parse_list(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [v.strip().strip("'\"") for v in value.split(",") if v.strip()]


# --------------------------------------------------------------------------- #
# ADRs

def check_adrs(r: Report, adr_dir: Path, docs: dict[Path, Doc]) -> dict[str, Doc]:
    adrs: dict[str, Doc] = {}
    for path, doc in docs.items():
        if path.parent == adr_dir and path.name != "README.md":
            m = re.match(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$", path.name)
            if not m:
                r.error(path, 1, "adr", "ADR file name must be NNNN-kebab-case-slug.md")
                continue
            adrs[m.group(1)] = doc
            fid = doc.frontmatter.get("id", "")
            if fid and fid != m.group(1):
                r.error(path, doc.fm_lines.get("id", 1), "adr",
                        f"frontmatter id {fid} does not match the file name")
    for num, doc in adrs.items():
        status = doc.frontmatter.get("status", "")
        m = re.match(r"^superseded-by-(\d{4})$", status)
        if m:
            other = adrs.get(m.group(1))
            if not other:
                r.error(doc.path, doc.fm_lines["status"], "adr",
                        f"superseded by ADR {m.group(1)}, which does not exist")
            elif other.frontmatter.get("supersedes") != num:
                r.warn(other.path, other.fm_lines.get("supersedes", 1), "adr",
                       f"ADR {num} says it is superseded by this one, but 'supersedes' is not {num}")

    index = adr_dir / "README.md"
    if adrs and not index.exists():
        r.error(index, 1, "adr-index", "the ADR index README.md is missing")
    elif index.exists():
        idx = docs[index]
        listed = {}
        for header, rows in tables_in(idx, idx.body_start, len(idx.lines)):
            status_col = column(header, "Status")
            for n, row in rows:
                for m in LINK.finditer(" ".join(row)):
                    fm = re.match(r"^(\d{4})-", m.group(2))
                    if fm:
                        listed[fm.group(1)] = (n, cell(row, status_col))
        for num in sorted(set(adrs) - set(listed)):
            r.error(index, 1, "adr-index", f"ADR {num} is not listed in the index")
        for num in sorted(set(listed) - set(adrs)):
            r.error(index, listed[num][0], "adr-index", f"index lists ADR {num}, but its file does not exist")
        for num in sorted(set(adrs) & set(listed)):
            want = adrs[num].frontmatter.get("status", "")
            got = plain(listed[num][1])
            if got and want and got != want:
                r.error(index, listed[num][0], "adr-index",
                        f"index says ADR {num} is '{got}', the file says '{want}'")
    return adrs


WORKSPACE_ID = re.compile(r"\b(?:H\d{4}|[DI]\d+)\b")


def check_adr_standalone(r: Report, p: Paths, doc: Doc) -> None:
    """Project ADRs must read correctly once the project is exported without the workspace."""
    for n, target in links_from(doc):
        if p.new_code not in target.parents:
            r.error(doc.path, n, "adr-standalone",
                    "links outside the new project; project ADRs must not depend on the Reforge workspace")
    docs_rel = p.docs_dir.relative_to(p.target).as_posix()
    for n, text in doc.visible_lines():
        if docs_rel in text or ".reforge" in text:
            r.error(doc.path, n, "adr-standalone", "refers to the Reforge workspace")
        for m in BEHAVIOUR_REF.finditer(text):
            r.error(doc.path, n, "adr-standalone",
                    f"uses the Reforge id {m.group(0)}; state the behaviour in words")
        for m in WORKSPACE_ID.finditer(text):
            r.error(doc.path, n, "adr-standalone",
                    f"uses the Reforge id {m.group(0)}; state it in words")
    for key in ("log", "phase"):
        if key in doc.frontmatter:
            r.error(doc.path, doc.fm_lines[key], "adr-standalone",
                    f"frontmatter '{key}' refers to the Reforge process")


# --------------------------------------------------------------------------- #
# Architecture: feature map and improvements

def link_targets(text: str) -> list[str]:
    return [m.group(2) for m in LINK.finditer(text)]


def feature_from_link(target: str, filename: str) -> str | None:
    m = re.search(r"(?:^|/)features/([^/]+)/" + re.escape(filename) + r"$", target)
    return m.group(1) if m else None


def check_feature_map(r: Report, docs_dir: Path, docs: dict[Path, Doc],
                      old: set[str], to_be: dict[str, Doc]) -> None:
    arch_path = docs_dir / "architecture.md"
    arch = docs.get(arch_path)
    if not arch:
        if to_be:
            r.error(arch_path, 1, "feature-map", "to-be documents exist but architecture.md does not")
        return

    sec = section(arch, "Old to new")
    mapped_old = set()
    if sec:
        for _, rows in tables_in(arch, sec[0], sec[1]):
            for n, row in rows:
                for t in link_targets(" ".join(row[:1])):
                    f = feature_from_link(t, "as-is.md")
                    if f:
                        mapped_old.add(f)
    for f in sorted(old - mapped_old):
        r.error(arch_path, sec[0] if sec else 1, "feature-map",
                f"old feature '{f}' is missing from 'Old to new'")

    sec = section(arch, "Target features")
    targets: dict[str, tuple[int, set[str]]] = {}
    if sec:
        for header, rows in tables_in(arch, sec[0], sec[1]):
            from_col = column(header, "From")
            for n, row in rows:
                name = None
                for t in link_targets(row[0] if row else ""):
                    name = feature_from_link(t, "to-be.md")
                if not name:
                    if any(row) and "<" not in row[0]:
                        r.error(arch_path, n, "feature-map",
                                "target feature row must link features/<name>/to-be.md")
                    continue
                src = {s for s in re.split(r"[,\s]+", plain(cell(row, from_col))) if s and s != "new"}
                targets[name] = (n, src)
    for name, (n, src) in targets.items():
        if name not in to_be:
            r.error(arch_path, n, "feature-map", f"target feature '{name}' has no to-be.md")
        for s in src - old:
            r.error(arch_path, n, "feature-map", f"'{name}' comes from '{s}', which has no as-is.md")
    for name, doc in to_be.items():
        line = doc.fm_lines.get("from", 1)
        declared = set(parse_list(doc.frontmatter.get("from", "")))
        for s in sorted(declared - old):
            r.error(doc.path, line, "feature-map", f"from: '{s}' has no as-is.md")
        if name not in targets:
            r.error(doc.path, 1, "feature-map", f"'{name}' is not in the feature map in architecture.md")
        elif declared != targets[name][1]:
            r.error(doc.path, line, "feature-map",
                    f"from: {sorted(declared)} does not match the feature map {sorted(targets[name][1])}")


def check_improvements(r: Report, p: Paths, docs: dict[Path, Doc],
                       behaviours: dict[str, list[tuple[str, str, int]]],
                       to_be: dict[str, Doc]) -> None:
    docs_dir = p.docs_dir
    imp_path = docs_dir / "improvements.md"
    imp = docs.get(imp_path)
    all_refs = {f"{f}#{b}" for f, rows in behaviours.items() for b, _, _ in rows}

    if imp:
        final = imp.frontmatter.get("status") in ("in-review", "approved")
        cited = set()
        sec = section(imp, "Decisions")
        ids = set()
        if sec:
            for header, rows in tables_in(imp, sec[0], sec[1]):
                cols = {k: column(header, k) for k in ("ID", "Kind", "Source", "Decision", "History", "ADR")}
                for n, row in rows:
                    if not any(row):
                        continue
                    iid = plain(cell(row, cols["ID"]))
                    if not re.match(r"^I\d+$", iid):
                        r.error(imp_path, n, "improvements", f"improvement id '{iid}' is not I<number>")
                    elif iid in ids:
                        r.error(imp_path, n, "improvements", f"improvement id {iid} is used twice")
                    ids.add(iid)
                    kind = plain(cell(row, cols["Kind"])).lower()
                    if kind not in IMPROVEMENT_KINDS:
                        r.error(imp_path, n, "improvements",
                                f"{iid}: kind '{kind}' is not one of {', '.join(sorted(IMPROVEMENT_KINDS))}")
                    decision = plain(cell(row, cols["Decision"])).lower()
                    if not decision:
                        (r.error if final else r.warn)(imp_path, n, "improvements", f"{iid} has no decision yet")
                    elif decision not in DECISIONS:
                        r.error(imp_path, n, "improvements",
                                f"{iid}: decision '{decision}' is not one of {', '.join(sorted(DECISIONS))}")
                    else:
                        if decision in ("adopt", "keep") and not re.search(r"\d{4}", cell(row, cols["ADR"])):
                            r.error(imp_path, n, "improvements",
                                    f"{iid} is decided '{decision}' but links no project ADR")
                        if not re.search(r"\bH\d{4}\b", cell(row, cols["History"])):
                            r.error(imp_path, n, "improvements", f"{iid} is decided but links no history entry")
                    for m in BEHAVIOUR_REF.finditer(cell(row, cols["Source"])):
                        ref = f"{m.group(1)}#B{m.group(2)}"
                        cited.add(ref)
                        if ref not in all_refs:
                            r.error(imp_path, n, "improvements", f"{ref} does not exist")
        for f, rows in behaviours.items():
            for bid, kind, line in rows:
                if kind in NEEDS_DECISION and f"{f}#{bid}" not in cited:
                    r.error(docs_dir / "features" / f / "as-is.md", line, "improvements",
                            f"{f}#{bid} is a {kind} with no row in improvements.md")

    # Every behaviour row ends up in a to-be.md or under Dropped.
    if to_be:
        covered = set()
        for doc in to_be.values():
            covered.update(f"{m.group(1)}#B{m.group(2)}" for m in BEHAVIOUR_REF.finditer(doc.text))
        arch = docs.get(docs_dir / "architecture.md")
        if arch:
            sec = section(arch, "Dropped")
            if sec:
                text = "\n".join(arch.lines[sec[0]:sec[1]])
                covered.update(f"{m.group(1)}#B{m.group(2)}" for m in BEHAVIOUR_REF.finditer(text))
        for f, rows in behaviours.items():
            for bid, _, line in rows:
                if f"{f}#{bid}" not in covered:
                    r.error(docs_dir / "features" / f / "as-is.md", line, "behaviour-coverage",
                            f"{f}#{bid} is not cited in any to-be.md nor under Dropped in architecture.md")


# --------------------------------------------------------------------------- #
# Plan

def check_increments(r: Report, path: Path, roadmap: Doc, milestones: set[str], targets: set[str]) -> None:
    """Every target feature and every milestone in exactly one increment. A
    section that says None. is one increment holding everything (a big bang)."""
    sec = section(roadmap, "Increments")
    if not sec:
        return
    tables = tables_in(roadmap, sec[0], sec[1])
    if not tables:
        return
    feature_in: dict[str, str] = {}
    milestone_in: dict[str, str] = {}
    for header, rows in tables:
        for n, row in rows:
            rid = plain(cell(row, column(header, "ID")))
            if not rid or "<" in rid:
                continue
            if not re.match(r"^R\d+$", rid):
                r.error(path, n, "increments", f"increment id '{rid}' is not R<number>")
            for f in split_ids(cell(row, column(header, "Features"))):
                if f not in targets:
                    r.error(path, n, "increments", f"{rid}: '{f}' is not a target feature")
                elif f in feature_in:
                    r.error(path, n, "increments", f"'{f}' is in both {feature_in[f]} and {rid}")
                feature_in.setdefault(f, rid)
            for m in split_ids(cell(row, column(header, "Milestones"))):
                if m not in milestones:
                    r.error(path, n, "increments", f"{rid}: milestone '{m}' is not in the Milestones table")
                elif m in milestone_in:
                    r.error(path, n, "increments", f"milestone {m} is in both {milestone_in[m]} and {rid}")
                milestone_in.setdefault(m, rid)
    final = roadmap.frontmatter.get("status") in ("in-review", "approved")
    for f in sorted(targets - set(feature_in)):
        (r.error if final else r.warn)(path, sec[0], "increments", f"target feature '{f}' is in no increment")
    for m in sorted(milestones - set(milestone_in)):
        (r.error if final else r.warn)(path, sec[0], "increments", f"milestone {m} is in no increment")


def split_ids(text: str) -> list[str]:
    return [t for t in re.split(r"[,\s]+", plain(text)) if t and t not in ("-", "None", "None.")]


def check_plans(r: Report, p: Paths, docs: dict[Path, Doc], to_be: dict[str, Doc]) -> None:
    docs_dir = p.docs_dir
    roadmap_path = docs_dir / "roadmap.md"
    roadmap = docs.get(roadmap_path)
    plans = {p.parent.name: d for p, d in docs.items()
             if p.name == "plan.md" and p.parent.parent == docs_dir / "features"}
    if not plans and not roadmap:
        return
    if plans and not roadmap:
        r.error(roadmap_path, 1, "plan", "feature plans exist but roadmap.md does not")

    milestones = set()
    if roadmap:
        sec = section(roadmap, "Milestones")
        if sec:
            for header, rows in tables_in(roadmap, sec[0], sec[1]):
                for n, row in rows:
                    mid = plain(cell(row, column(header, "ID")))
                    if re.match(r"^M\d+$", mid):
                        milestones.add(mid)
                    elif any(row):
                        r.error(roadmap_path, n, "plan", f"milestone id '{mid}' is not M<number>")
                    dcol = column(header, "Design review")
                    review = plain(cell(row, dcol)).lower() if dcol is not None else ""
                    if dcol is not None and any(row) and review not in ("user", "auto"):
                        r.error(roadmap_path, n, "plan",
                                f"{mid}: Design review '{review}' is not user or auto")
        final = roadmap.frontmatter.get("status") in ("in-review", "approved")
        for name in sorted(set(to_be) - set(plans)):
            (r.error if final else r.warn)(roadmap_path, 1, "plan", f"target feature '{name}' has no plan.md")

    if roadmap:
        check_increments(r, roadmap_path, roadmap, milestones, set(to_be))

    # Adopted improvements per feature.
    adopted: dict[str, set[str]] = {}
    imp = docs.get(docs_dir / "improvements.md")
    if imp:
        sec = section(imp, "Decisions")
        if sec:
            for header, rows in tables_in(imp, sec[0], sec[1]):
                for _, row in rows:
                    if plain(cell(row, column(header, "Decision"))).lower() != "adopt":
                        continue
                    iid = plain(cell(row, column(header, "ID")))
                    for f in split_ids(cell(row, column(header, "Features"))):
                        adopted.setdefault(f, set()).add(iid)

    issues: dict[str, tuple[Path, int, list[str]]] = {}
    for feature, doc in sorted(plans.items()):
        if not links_adr(doc, p.adr_dir):
            r.error(doc.path, 1, "plan", "plan.md links no project ADR")
        details = {}
        for k, h in enumerate(doc.headings):
            m = re.match(r"^([a-z0-9-]+-\d+):", h.text)
            if h.level == 3 and m:
                end = doc.headings[k + 1].line - 1 if k + 1 < len(doc.headings) else len(doc.lines)
                details[m.group(1)] = "\n".join(doc.lines[h.line:end])
        covered = ""
        sec = section(doc, "Issues")
        if not sec:
            continue
        for header, rows in tables_in(doc, sec[0], sec[1]):
            cols = {k: column(header, k) for k in ("ID", "Milestone", "Covers", "Depends on", "Merge")}
            for n, row in rows:
                if not any(row):
                    continue
                iid = plain(cell(row, cols["ID"]))
                if not re.match(r"^" + re.escape(feature) + r"-\d+$", iid):
                    r.error(doc.path, n, "plan", f"issue id '{iid}' is not {feature}-<number>")
                    continue
                if iid in issues:
                    r.error(doc.path, n, "plan", f"issue id {iid} is used twice")
                issues[iid] = (doc.path, n, split_ids(cell(row, cols["Depends on"])))
                ms = plain(cell(row, cols["Milestone"]))
                if ms not in milestones:
                    r.error(doc.path, n, "plan", f"{iid}: milestone '{ms}' is not in roadmap.md")
                if iid not in details:
                    r.error(doc.path, n, "plan", f"{iid} has no subsection under 'Issue details'")
                elif "Acceptance criteria" not in details[iid]:
                    r.error(doc.path, n, "plan", f"{iid} has no acceptance criteria")
                merge = plain(cell(row, cols["Merge"])).lower() if cols["Merge"] is not None else ""
                if cols["Merge"] is not None and merge not in ("user", "auto"):
                    r.error(doc.path, n, "plan", f"{iid}: Merge '{merge}' is not user or auto")
                covered += " " + cell(row, cols["Covers"])

        needed = set()
        if feature in to_be:
            needed |= {f"{m.group(1)}#B{m.group(2)}" for m in BEHAVIOUR_REF.finditer(to_be[feature].text)}
        needed |= adopted.get(feature, set())
        have = {f"{m.group(1)}#B{m.group(2)}" for m in BEHAVIOUR_REF.finditer(covered)}
        have |= set(re.findall(r"\bI\d+\b", covered))
        for ref in sorted(needed - have):
            r.error(doc.path, sec[0], "plan-coverage", f"{ref} is not covered by any issue")

    for iid, (path, n, deps) in issues.items():
        for dep in deps:
            if dep not in issues:
                r.error(path, n, "plan", f"{iid} depends on {dep}, which does not exist")

    # Dependency cycles.
    state: dict[str, int] = {}

    def visit(iid: str, trail: list[str]) -> None:
        state[iid] = 1
        for dep in issues[iid][2]:
            if dep not in issues:
                continue
            if state.get(dep) == 1:
                cycle = trail[trail.index(dep):] + [dep] if dep in trail else [iid, dep]
                r.error(issues[iid][0], issues[iid][1], "plan",
                        "dependency cycle: " + " -> ".join(cycle))
            elif dep not in state:
                visit(dep, trail + [dep])
        state[iid] = 2

    for iid in sorted(issues):
        if iid not in state:
            visit(iid, [iid])


# --------------------------------------------------------------------------- #
# History

def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def check_history(r: Report, docs_dir: Path, docs: dict[Path, Doc], git_root: Path | None) -> None:
    hist_dir = docs_dir / "history"
    entries: dict[int, Doc] = {}
    for path, doc in docs.items():
        if path.parent != hist_dir:
            continue
        m = re.match(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$", path.name)
        if not m:
            r.error(path, 1, "history", "history file name must be NNNN-kebab-case-slug.md")
            continue
        entries[int(m.group(1))] = doc
        if doc.frontmatter.get("id") not in (None, m.group(1)):
            r.error(path, doc.fm_lines.get("id", 1), "history",
                    f"frontmatter id {doc.frontmatter.get('id')} does not match the file name")
    if not entries:
        r.warn(hist_dir, 1, "history", "history/ has no entries")
        return
    for k, num in enumerate(sorted(entries), start=1):
        if num != k:
            r.error(entries[num].path, 1, "history", f"entry {num:04d} is out of sequence; expected {k:04d}")
            break

    if git_root:
        for doc in entries.values():
            rel = doc.path.resolve().relative_to(git_root).as_posix()
            old = git(git_root, "show", f"HEAD:{rel}")
            if old.returncode == 0 and old.stdout.rstrip() != doc.text.rstrip():
                r.error(doc.path, 1, "history",
                        "a committed history entry was changed; write a new entry that supersedes it")

    for path, doc in docs.items():
        if docs_dir not in path.parents:
            continue
        for n, text in doc.visible_lines():
            for m in re.finditer(r"\bH(\d{4})\b", text):
                if int(m.group(1)) not in entries:
                    r.error(path, n, "history", f"H{m.group(1)} does not exist in history/")


# --------------------------------------------------------------------------- #
# Approvals

PHASE_DOCS = {
    "01-map": ["features/*/as-is.md", "phases/01-map/README.md", "phases/01-map/findings.md"],
    "02-architecture": ["drivers.md", "improvements.md", "architecture.md",
                        "features/*/to-be.md", "phases/02-architecture/README.md",
                        "phases/02-architecture/findings.md"],
    "03-plan": ["roadmap.md", "features/*/plan.md", "phases/03-plan/README.md"],
    "04-connect": ["phases/04-connect/README.md"],
    "05-platform": ["phases/05-platform/README.md"],
    "06-build": ["phases/06-build/README.md", "phases/06-build/M*.md", "phases/06-build/R*.md",
                 "phases/06-build/findings.md"],
    "07-review": ["phases/07-review/README.md", "phases/07-review/parity.md",
                  "phases/07-review/findings.md"],
}


def normalise(text: str, is_adr: bool) -> str:
    if is_adr:
        text = re.sub(r"^status:.*$", "status:", text, count=1, flags=re.M)
    return text.rstrip()


def format_at(root: Path, commit: str, workspace: Path) -> int:
    """The workspace format recorded in .reforge.yml at a commit (1 if absent)."""
    import migrate
    try:
        rel = (workspace / ".reforge.yml").resolve().relative_to(root).as_posix()
    except ValueError:
        return 1
    res = git(root, "show", f"{commit}:{rel}")
    return migrate.workspace_version(parse_config(res.stdout)) if res.returncode == 0 else 1


def migrated(text: str, rel: str, from_version: int) -> str:
    import migrate
    return migrate.migrate_text(rel, text, from_version)


def check_format(r: Report, p: Paths) -> bool:
    """False when the workspace needs a migration; the other checks would only
    repeat what the migration fixes."""
    import migrate
    version, changes = migrate.plan(p.target)
    if version > migrate.FORMAT:
        r.error(".reforge.yml", 1, "format",
                f"the workspace is format {version}, newer than this Reforge ({migrate.FORMAT}); update the plugin")
        return False
    if changes:
        r.error(".reforge.yml", 1, "format",
                f"the workspace is format {version}, this Reforge expects {migrate.FORMAT}: {len(changes)} "
                f"document(s) need migrating. Run: python3 <skill dir>/scripts/migrate.py {p.target}")
        return False
    if version < migrate.FORMAT:
        r.warn(".reforge.yml", 1, "format",
               f"the workspace says format {version}, this Reforge writes {migrate.FORMAT}; no document "
               f"needs changing. Record it: python3 <skill dir>/scripts/migrate.py {p.target} --apply")
    return True


def check_approvals(r: Report, p: Paths, docs: dict[Path, Doc],
                    adrs: dict[str, Doc], git_root: Path | None) -> set[str]:
    """Checks every approval; returns the phases whose approval still holds."""
    docs_dir = p.docs_dir
    listed = adr_phases(docs_dir, docs, p.adr_dir)
    approved_phases = set()
    valid = set()
    for path, doc in docs.items():
        if path.name != "APPROVAL.md" or path.parent.parent != docs_dir / "phases":
            continue
        phase = path.parent.name
        if doc.frontmatter.get("status") != "approved":
            continue
        approved_phases.add(phase)
        errors_before = sum(f.level == "error" for f in r.findings)
        # One commit per repository: the workspace's, and the new project's
        # when its ADRs live in another repository.
        commits: dict[str, tuple[int, str]] = {}
        for _, rows in tables_in(doc, doc.body_start, len(doc.lines)):
            for n, row in rows:
                label = plain(row[0]).lower() if row else ""
                if label in ("commit", "new project commit"):
                    commits[label] = (n, plain(cell(row, 1)))
        if not git_root:
            r.warn(path, 1, "approval", "the workspace is not a git repository; cannot check the approval")
            continue
        files = set()
        for pattern in PHASE_DOCS.get(phase, []):
            files.update(docs_dir.glob(pattern))
        files.update(d.path for num, d in adrs.items() if listed.get(num) == phase)
        for f in sorted(files):
            root = git_root_of(f.parent)
            label = "commit" if root == git_root else "new project commit"
            if label not in commits or not re.match(r"^[0-9a-f]{7,40}$", commits[label][1]):
                r.error(path, commits.get(label, (1,))[0], "approval",
                        f"approval has no '{label.capitalize()}' hash, needed for {f.name}")
                break
            line, commit = commits[label]
            if git(root, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
                r.error(path, line, "approval", f"commit {commit} does not exist in {root}")
                break
            rel = f.resolve().relative_to(root).as_posix()
            old = git(root, "show", f"{commit}:{rel}")
            is_adr = f.parent == p.adr_dir
            approved_text = old.stdout
            if old.returncode == 0 and docs_dir in f.parents:
                # A format migration since the approval changes form, not content:
                # compare with the approved text migrated the same way.
                approved_text = migrated(approved_text, f.relative_to(docs_dir).as_posix(),
                                         format_at(root, commit, p.target))
            if old.returncode != 0:
                r.error(f, 1, "approval",
                        f"added after phase {phase} was approved at {commit[:10]}; the approval is void")
            elif normalise(approved_text, is_adr) != normalise(f.read_text(encoding="utf-8"), is_adr):
                r.error(f, 1, "approval",
                        f"changed after phase {phase} was approved at {commit[:10]}; the approval is void")
        if sum(f.level == "error" for f in r.findings) == errors_before:
            valid.add(phase)

    for num, doc in adrs.items():
        phase = listed.get(num)
        if doc.frontmatter.get("status") == "accepted" and phase not in approved_phases:
            where = f"phase '{phase}' has no approval" if phase else "no phase review page lists it"
            r.error(doc.path, doc.fm_lines.get("status", 1), "adr",
                    f"ADR {num} is accepted but {where}")
    return valid


# --------------------------------------------------------------------------- #
# Main

def parse_config(text: str) -> dict:
    """The subset of YAML .reforge.yml uses: scalars, one nested map level, and
    lists of flat maps."""
    cfg: dict = {}
    key = None
    item = None
    for raw in text.splitlines():
        line = re.sub(r"\s+#.*$", "", raw) if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        m = re.match(r"^\s*(-\s+)?([A-Za-z_][\w-]*):\s*(.*?)\s*$", line)
        if not m:
            continue
        dash, k, v = m.group(1), m.group(2), m.group(3).strip("'\"")
        if indent == 0 and not dash:
            key, item = k, None
            cfg[k] = v if v else None
        elif key and dash:
            if not isinstance(cfg[key], list):
                cfg[key] = []
            item = {k: v}
            cfg[key].append(item)
        elif key and item is not None and isinstance(cfg[key], list):
            item[k] = v
        elif key:
            if not isinstance(cfg[key], dict):
                cfg[key] = {}
            cfg[key][k] = v
    return cfg


def check_settings(r: Report, target: Path) -> None:
    """Settings the phases read and nothing else checks."""
    cfg = read_config(target)
    limit = cfg.get("max_agents")
    if limit not in (None, "none") and not (str(limit).isdigit() and int(limit) > 0):
        r.error(".reforge.yml", 1, "settings",
                f"max_agents is '{limit}': a whole number of 1 or more, or none")
    models = cfg.get("models")
    if isinstance(models, dict):
        cheap = [n for n in ("map-verifier", "architecture-reviewer", "code-reviewer",
                             "security-reviewer", "parity-reviewer")
                 if str(models.get(n, "")).lower() in ("haiku", "sonnet")]
        if len(cheap) == 5:
            r.warn(".reforge.yml", 1, "settings",
                   "every checking agent runs on a smaller model; errors they miss reach later "
                   "phases. Prefer a lower max_agents to save usage")


def read_config(target: Path) -> dict:
    return parse_config((target / ".reforge.yml").read_text(encoding="utf-8"))


@dataclass
class Paths:
    target: Path                      # the workspace: the folder holding .reforge.yml
    docs_dir: Path
    new_code: Path                    # the new project
    adr_dir: Path
    sources: dict[str, Path] = field(default_factory=dict)
    worktrees: Path | None = None     # checkouts of the new project, one per issue
    design_dir: Path | None = None    # the new project's technical designs


def resolve_from(base: Path, value: str) -> Path:
    return (base / Path(value).expanduser()).resolve()


def paths_of(target: Path) -> Paths:
    cfg = read_config(target)
    new_code = resolve_from(target, cfg.get("new_project") or "new")
    sources = {}
    for src in cfg.get("sources") or []:
        if isinstance(src, dict) and src.get("name") and src.get("path"):
            sources[src["name"]] = resolve_from(target, src["path"])
    return Paths(target, resolve_from(target, cfg.get("docs_dir") or "docs/reforge"), new_code,
                 (new_code / (cfg.get("adr_dir") or "docs/adr")).resolve(), sources,
                 (target / ".worktrees").resolve(),
                 (new_code / (cfg.get("design_dir") or "docs/design")).resolve())


def resolve_ref(p: Paths, name: str) -> Path:
    """<source>/<path> -> that source's file. Without a source prefix, a path is
    looked up in the only source, then in the workspace."""
    first, _, rest = name.partition("/")
    if first in p.sources and rest:
        return p.sources[first] / rest
    if len(p.sources) == 1:
        only = next(iter(p.sources.values())) / name
        if only.exists():
            return only
    return p.target / name


def adr_template_for(path: Path, adr_dir: Path) -> str | None:
    if path.parent != adr_dir:
        return None
    if path.name == "README.md":
        return "adr-index.md"
    return "adr.md"


def links_from(doc: Doc) -> list[tuple[int, Path]]:
    out = []
    for n, text in doc.visible_lines():
        stripped, _ = strip_inline_code(text)
        for m in LINK.finditer(stripped):
            t = m.group(2).split("#", 1)[0]
            if t and "<" not in t and not re.match(r"^[a-z][a-z0-9+.-]*:", t):
                out.append((n, (doc.path.parent / t).resolve()))
    return out


def links_adr(doc: Doc, adr_dir: Path) -> bool:
    return any(p.parent == adr_dir and re.match(r"^\d{4}-", p.name) for _, p in links_from(doc))


def adr_phases(docs_dir: Path, docs: dict[Path, Doc], adr_dir: Path) -> dict[str, str]:
    """ADR number -> the phase whose review page lists it (the earliest one)."""
    out: dict[str, str] = {}
    for path in sorted(docs):
        if path.name == "README.md" and path.parent.parent == docs_dir / "phases":
            for _, target in links_from(docs[path]):
                m = re.match(r"^(\d{4})-", target.name)
                if target.parent == adr_dir and m:
                    out.setdefault(m.group(1), path.parent.name)
    return out


def git_root_of(target: Path) -> Path | None:
    top = git(target, "rev-parse", "--show-toplevel")
    return Path(top.stdout.strip()).resolve() if top.returncode == 0 else None


def load_docs(p: Paths) -> dict[Path, Doc]:
    docs = {}
    for path in sorted(p.docs_dir.rglob("*.md")):
        if not any(part.startswith(".") for part in path.relative_to(p.docs_dir).parts):
            docs[path] = parse_doc(path)
    for d in (p.adr_dir, p.design_dir):
        if d and d.is_dir():
            for path in sorted(d.glob("*.md")):
                docs[path] = parse_doc(path)
    return docs


def valid_approvals(target: Path) -> set[str]:
    """Phases whose APPROVAL.md is approved and whose documents are unchanged since."""
    p = paths_of(target)
    if not p.docs_dir.is_dir():
        return set()
    docs = load_docs(p)
    r = Report(target)
    adrs = check_adrs(r, p.adr_dir, docs)
    return check_approvals(r, p, docs, adrs, git_root_of(target))


def check_backup(r: Report, p: Paths) -> None:
    """The workspace holds every decision; warn while it exists only on this disk."""
    root = git_root_of(p.target)
    if not root:
        return
    if not git(root, "remote").stdout.strip():
        r.warn(".reforge.yml", 1, "backup",
               "the workspace has no git remote: its history and decisions exist only on this disk")
        return
    upstream = git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream.returncode != 0:
        r.warn(".reforge.yml", 1, "backup", "the workspace's branch is not pushed to its remote")
        return
    ahead = git(root, "rev-list", "--count", "@{u}..HEAD").stdout.strip()
    if ahead and ahead != "0":
        r.warn(".reforge.yml", 1, "backup", f"the workspace has {ahead} unpushed commit(s)")


def check_sources(r: Report, p: Paths) -> None:
    cfg = read_config(p.target)
    if not p.sources:
        r.error(".reforge.yml", 1, "setup", "no sources: list the old system's repositories or folders")
    for src in cfg.get("sources") or []:
        if not isinstance(src, dict):
            continue
        name, path = src.get("name", ""), p.sources.get(src.get("name", ""))
        if path is None or not path.exists():
            r.error(".reforge.yml", 1, "setup", f"source '{name}' path does not exist: {src.get('path')}")
            continue
        if path == p.new_code or p.new_code in path.parents:
            r.error(".reforge.yml", 1, "setup", f"source '{name}' is inside the new project")
        recorded = src.get("commit", "")
        if re.match(r"^[0-9a-f]{7,40}$", recorded or ""):
            head = git(path, "rev-parse", "HEAD")
            if head.returncode == 0 and not head.stdout.strip().startswith(recorded):
                r.warn(".reforge.yml", 1, "sources",
                       f"source '{name}' moved from {recorded[:10]} to {head.stdout.strip()[:10]} since "
                       "it was mapped; the map may be out of date")


def check_secrets(r: Report, p: Paths, docs: dict[Path, Doc]) -> None:
    import leaks
    hashes = leaks.known_hashes(p.target, p.sources)
    for path, doc in docs.items():
        for hit in leaks.scan(doc.text, hashes):
            (r.error if hit.level == "error" else r.warn)(path, hit.line, "secrets", leaks.message(hit))


def check_connections(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    import doctor
    path = docs_dir / "connections.md"
    doc = docs.get(path)
    if not doc:
        return
    sec = section(doc, "Connections")
    if not sec:
        return
    for header, rows in tables_in(doc, sec[0], sec[1]):
        c_check, c_req = column(header, "Check"), column(header, "Required")
        for n, row in rows:
            spec = cell(row, c_check).strip().strip("`").strip()  # plain() would drop underscores
            if not spec or "<" in spec:
                continue
            if not doctor.valid(spec):
                r.error(path, n, "connections", f"'{spec}' is not a doctor.py check spec")
            if plain(cell(row, c_req)).lower() not in ("yes", "no"):
                r.error(path, n, "connections", "Required must be yes or no")


PARITY_RESULTS = {"verified", "changed-on-purpose", "accepted-gap", "missing", "failing"}


def check_parity(r: Report, docs_dir: Path, docs: dict[Path, Doc], to_be: dict[str, Doc]) -> None:
    path = docs_dir / "phases" / "07-review" / "parity.md"
    doc = docs.get(path)
    if not doc:
        return
    final = doc.frontmatter.get("status") in ("in-review", "approved")
    rows: dict[str, tuple[int, str, str]] = {}
    for title in ("Behaviour", "Improvements"):
        sec = section(doc, title)
        if not sec:
            continue
        for header, table in tables_in(doc, sec[0], sec[1]):
            c_res, c_notes = column(header, "Result"), column(header, "Notes")
            for n, row in table:
                key = plain(row[0]) if row else ""
                if not key or "<" in key:
                    continue
                result = plain(cell(row, c_res)).lower()
                rows[key] = (n, result, cell(row, c_notes))
                if result not in PARITY_RESULTS:
                    r.error(path, n, "parity", f"{key}: result '{result}' is not one of "
                            + ", ".join(sorted(PARITY_RESULTS)))
                elif final and result in ("missing", "failing"):
                    r.error(path, n, "parity", f"{key} is {result}; fix it or have the user accept the gap")
                elif result == "accepted-gap" and not re.search(r"\bH\d{4}\b", cell(row, c_notes)):
                    r.error(path, n, "parity", f"{key} is an accepted gap without the history entry that accepted it")
    if not final:
        return
    needed = set()
    for d in to_be.values():
        needed |= {f"{m.group(1)}#B{m.group(2)}" for m in BEHAVIOUR_REF.finditer(d.text)}
    imp = docs.get(docs_dir / "improvements.md")
    if imp:
        sec = section(imp, "Decisions")
        for header, table in (tables_in(imp, sec[0], sec[1]) if sec else []):
            for _, row in table:
                if plain(cell(row, column(header, "Decision"))).lower() == "adopt":
                    needed.add(plain(cell(row, column(header, "ID"))))
    for key in sorted(needed - set(rows)):
        r.error(path, 1, "parity", f"{key} has no row in the parity report")


FINDING_OUTCOMES = {"applied", "rejected", "unsettled"}
EVIDENCE = re.compile(r"[\w./-]+\.\w+:\d+|\b[a-z0-9]+(?:-[a-z0-9]+)*#B\d+\b|\bADR\s*\d{4}\b|"
                      r"\b[0-9a-f]{7,40}\b|[\w./-]+\.md\b")
# Phases whose reviewers' findings must be recorded before the review page.
FINDINGS_PHASES = {"01-map": "the map verifiers", "02-architecture": "the architecture reviewer"}


def check_findings(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    """Every finding has an outcome, and an applied or rejected one the
    evidence read to settle it."""
    for path, doc in docs.items():
        if path.name != "findings.md" or path.parent.parent != docs_dir / "phases":
            continue
        for header, rows in tables_in(doc, doc.body_start, len(doc.lines)):
            out_col, ev_col, id_col = column(header, "Outcome"), column(header, "Evidence"), column(header, "ID")
            if out_col is None or ev_col is None:
                continue
            for n, row in rows:
                if not any(row):
                    continue
                fid = plain(cell(row, id_col)) or f"line {n}"
                outcome = plain(cell(row, out_col)).lower()
                evidence = cell(row, ev_col)
                if outcome not in FINDING_OUTCOMES:
                    r.error(path, n, "findings",
                            f"{fid}: outcome '{outcome}' is not one of applied, rejected, unsettled")
                elif outcome != "unsettled" and not EVIDENCE.search(evidence):
                    r.error(path, n, "findings",
                            f"{fid}: {outcome} without evidence; name the path:line, row, ADR or "
                            "document read to settle it, or mark it unsettled")
    for phase, who in FINDINGS_PHASES.items():
        review = docs.get(docs_dir / "phases" / phase / "README.md")
        if review and review.frontmatter.get("status") in ("in-review", "approved") \
                and (docs_dir / "phases" / phase / "findings.md") not in docs:
            r.warn(review.path, 1, "findings",
                   f"no phases/{phase}/findings.md: how {who}' findings were settled is not recorded")


def check_waiting(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    """An approved phase waits for nothing: an answered question left under
    'Waiting for the user' is asked again on resume."""
    for path, doc in docs.items():
        if path.name != "progress.md" or path.parent.parent != docs_dir / "phases":
            continue
        approval = docs.get(path.parent / "APPROVAL.md")
        if not approval or approval.frontmatter.get("status") != "approved":
            continue
        sec = section(doc, "Waiting for the user")
        if not sec:
            continue
        # section() gives line indexes; visible_lines() numbers from 1.
        text = " ".join(s.strip() for n, s in doc.visible_lines() if sec[0] < n <= sec[1] and s.strip())
        if text and text != "None.":
            r.warn(path, sec[0], "waiting",
                   f"phase {path.parent.name} is approved but 'Waiting for the user' still holds a "
                   "question; set it to None. once the answer is logged")


def check_issue_sizes(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    """Many small issues multiply reviews and agent runs; M is the default."""
    for path, doc in docs.items():
        if path.name != "plan.md" or path.parent.parent != docs_dir / "features":
            continue
        sec = section(doc, "Issues")
        if not sec:
            continue
        sizes = []
        for header, rows in tables_in(doc, sec[0], sec[1]):
            col = column(header, "Size")
            sizes += [plain(cell(row, col)).upper() for _, row in rows if any(row)]
        small = sizes.count("S")
        if len(sizes) >= 6 and small * 10 > len(sizes) * 4:
            r.warn(path, sec[0], "issue-size",
                   f"{small} of {len(sizes)} issues are S; fold small work into the issue it belongs "
                   "to and aim for M")


def stems(text: str) -> set[str]:
    """Five-letter prefixes of the words of a cell: crude, but enough to tell
    two rows about different things apart across inflections."""
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", plain(text).lower())}


def behaviour_texts(doc: Doc) -> dict[str, str]:
    sec = section(doc, "Expected behaviour")
    out: dict[str, str] = {}
    if not sec:
        return out
    for header, rows in tables_in(doc, sec[0], sec[1]):
        id_col, text_col = column(header, "ID"), column(header, "Expected behaviour")
        if id_col is None or text_col is None:
            continue
        for _, row in rows:
            out[plain(cell(row, id_col))] = cell(row, text_col)
    return out


def check_citations(r: Report, docs_dir: Path, docs: dict[Path, Doc], to_be: dict[str, Doc]) -> None:
    """A parity row that cites exactly one behaviour row should talk about the
    same thing: no shared word at all usually means the wrong row number."""
    texts = {p.parent.name: behaviour_texts(d) for p, d in docs.items()
             if p.name == "as-is.md" and p.parent.parent == docs_dir / "features"}
    for doc in to_be.values():
        sec = section(doc, "Parity requirements")
        if not sec:
            continue
        for header, rows in tables_in(doc, sec[0], sec[1]):
            b_col, s_col = column(header, "Behaviour"), column(header, "Source")
            if b_col is None or s_col is None:
                continue
            for n, row in rows:
                refs = list(BEHAVIOUR_REF.finditer(cell(row, s_col)))
                if len(refs) != 1:
                    continue
                old, num = refs[0].group(1), refs[0].group(2)
                cited = texts.get(old, {}).get(f"B{num}")
                mine = stems(cell(row, b_col))
                if cited and len(mine) >= 3 and len(stems(cited)) >= 3 and not (mine & stems(cited)):
                    r.warn(doc.path, n, "citation",
                           f"{old}#B{num} shares no word with this row; is it the right behaviour row?")


def check_increment_reports(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    build = docs_dir / "phases" / "06-build"
    for path, doc in docs.items():
        if path.parent != build or not re.match(r"^R\d+\.md$", path.name):
            continue
        if doc.frontmatter.get("status") not in ("in-review", "approved"):
            continue
        sec = section(doc, "Scope")
        for header, rows in (tables_in(doc, sec[0], sec[1]) if sec else []):
            for n, row in rows:
                for m in split_ids(cell(row, column(header, "Milestones"))):
                    report = docs.get(build / f"{m}.md")
                    if not report:
                        r.error(path, n, "increment", f"milestone {m} has no report")
                    elif report.frontmatter.get("status") != "approved":
                        r.error(path, n, "increment", f"milestone {m} is not accepted yet")


def check_milestones(r: Report, docs_dir: Path, docs: dict[Path, Doc]) -> None:
    """A milestone report in review lists every issue the plans give that milestone."""
    planned: dict[str, set[str]] = {}
    for path, doc in docs.items():
        if path.name != "plan.md" or path.parent.parent != docs_dir / "features":
            continue
        sec = section(doc, "Issues")
        if not sec:
            continue
        for header, rows in tables_in(doc, sec[0], sec[1]):
            for _, row in rows:
                iid, ms = plain(cell(row, column(header, "ID"))), plain(cell(row, column(header, "Milestone")))
                if iid and ms:
                    planned.setdefault(ms, set()).add(iid)
    for path, doc in docs.items():
        if path.parent != docs_dir / "phases" / "06-build" or not re.match(r"^M\d+\.md$", path.name):
            continue
        if doc.frontmatter.get("status") not in ("in-review", "approved"):
            continue
        listed: dict[str, str] = {}
        sec = section(doc, "Issues")
        if sec:
            for header, rows in tables_in(doc, sec[0], sec[1]):
                for _, row in rows:
                    iid = plain(cell(row, column(header, "Plan ID")))
                    if iid:
                        listed[iid] = plain(cell(row, column(header, "Status"))).lower()
        ms = path.stem
        for iid in sorted(planned.get(ms, set()) - set(listed)):
            r.error(path, sec[0] if sec else 1, "milestone", f"{iid} is planned for {ms} but not in the report")
        for iid, status in sorted(listed.items()):
            if status not in ("merged", "dropped"):
                r.error(path, 1, "milestone", f"{iid} is '{status}'; a milestone closes with every issue merged or dropped")


def lint(target: Path) -> Report:
    p = paths_of(target)
    docs_dir = p.docs_dir
    r = Report(target)
    if not docs_dir.is_dir():
        r.error(".reforge.yml", 1, "setup", f"docs_dir {docs_dir.relative_to(target)} does not exist")
        return r
    if docs_dir == p.new_code or p.new_code in docs_dir.parents or docs_dir in p.new_code.parents:
        r.error(".reforge.yml", 1, "setup",
                "docs_dir and new_code_dir overlap; the new project must be exportable without the workspace")

    git_root = git_root_of(target)
    if not check_format(r, p):
        return r
    docs = load_docs(p)
    check_sources(r, p)
    check_backup(r, p)
    check_settings(r, target)

    old: set[str] = set()
    behaviours: dict[str, list[tuple[str, str, int]]] = {}
    to_be: dict[str, Doc] = {}

    for path, doc in docs.items():
        if docs_dir in path.parents:
            rel = path.relative_to(docs_dir)
            tpl = template_for(rel)
        elif p.design_dir and path.parent == p.design_dir:
            rel = None
            tpl = "design.md"
        else:
            rel = None
            tpl = adr_template_for(path, p.adr_dir)
            if tpl == "adr.md" and not re.match(r"^\d{4}-", path.name):
                tpl = None
        if tpl is None:
            r.warn(path, 1, "template", "no template matches this file")
        else:
            check_structure(r, doc, tpl)
        check_placeholders(r, doc)
        check_tables(r, doc)
        check_links(r, doc)
        check_code_refs(r, doc, p)
        if tpl in ("adr.md", "adr-index.md", "design.md"):
            check_adr_standalone(r, p, doc)
        if tpl == "feature-as-is.md":
            check_diagrams(r, doc, require_one=True, strict_size=True)
            old.add(rel.parts[1])
            behaviours[rel.parts[1]] = check_as_is(r, doc)
        elif tpl == "feature-to-be.md":
            check_diagrams(r, doc, require_one=True, strict_size=True)
            to_be[rel.parts[1]] = doc
            if not links_adr(doc, p.adr_dir):
                r.error(path, 1, "adr", "to-be.md links no project ADR")
        elif tpl == "architecture.md":
            check_diagrams(r, doc, require_one=False, strict_size=True)
        else:
            check_diagrams(r, doc, require_one=False, strict_size=False)
        if rel and rel.parts[0] == "features" and not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", rel.parts[1]):
            r.warn(path, 1, "naming", f"feature name '{rel.parts[1]}' is not kebab-case")

    adrs = check_adrs(r, p.adr_dir, docs)
    check_feature_map(r, docs_dir, docs, old, to_be)
    check_improvements(r, p, docs, behaviours, to_be)
    check_plans(r, p, docs, to_be)
    check_connections(r, docs_dir, docs)
    check_milestones(r, docs_dir, docs)
    check_increment_reports(r, docs_dir, docs)
    check_parity(r, docs_dir, docs, to_be)
    check_findings(r, docs_dir, docs)
    check_waiting(r, docs_dir, docs)
    check_issue_sizes(r, docs_dir, docs)
    check_citations(r, docs_dir, docs, to_be)
    check_history(r, docs_dir, docs, git_root)
    check_secrets(r, p, docs)
    check_approvals(r, p, docs, adrs, git_root)
    return r


def main(argv: list[str]) -> int:
    args = argv[1:]
    only = None
    if "--file" in args:
        i = args.index("--file")
        if i + 1 >= len(args):
            print(__doc__.strip(), file=sys.stderr)
            return 2
        only = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1 or args[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    target = Path(args[0]).resolve()
    if not (target / ".reforge.yml").exists():
        print(f"error: {target}/.reforge.yml not found; run /reforge:start there first", file=sys.stderr)
        return 2
    report = lint(target)
    findings = report.findings
    if only is not None:
        rel = os.path.relpath(Path(only).resolve(), target)
        findings = [f for f in findings if f.path == rel]
    order = {"error": 0, "warning": 1}
    for f in sorted(findings, key=lambda f: (order[f.level], f.path, f.line)):
        print(f"{f.level:7}  {f.path}:{f.line}  [{f.rule}] {f.message}")
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    print(f"\n{errors} error(s), {warnings} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
