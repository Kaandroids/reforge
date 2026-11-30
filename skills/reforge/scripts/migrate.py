#!/usr/bin/env python3
"""Reforge workspace format migrations.

A workspace records its document format in `.reforge.yml` (`version`). When the
plugin's format is newer, the documents are rewritten step by step. A migration
changes the form of a document, never its content: ids, texts and references
stay, so the lint can check that an approved document still says what was
approved (it applies the same migration to the approved text and compares).

    python3 migrate.py <workspace>            show what would change
    python3 migrate.py <workspace> --apply    rewrite the documents and the version

Format history:
    1  as-is documents with "What it does", "Intent" and "Implicit behaviour and risks"
    2  as-is documents with "Purpose", "Expected behaviour" and "Evidence" (Reforge 0.3.0)
    3  "Migration and coexistence" in architecture.md, "Increments" in roadmap.md;
       tables split by a stray blank line are joined again (Reforge 0.5.0)
    4  "Screens and flows" in as-is and to-be documents; "End-to-end check" and
       "Unsettled review findings" in milestone reports; "Running" in progress
       files (Reforge 0.6.0)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

FORMAT = 4


# --------------------------------------------------------------------------- #
# Helpers

def sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """(head, [(level-2 title, body)]). The head is everything before the first
    level-2 heading; a body keeps its trailing blank lines."""
    parts = re.split(r"(?m)^## (.+?)\s*$\n?", text)
    head, rest = parts[0], parts[1:]
    return head, [(rest[i].strip(), rest[i + 1]) for i in range(0, len(rest), 2)]


def table_rows(body: str) -> tuple[list[str], list[list[str]]]:
    lines = [l for l in body.splitlines() if l.lstrip().startswith("|")]
    if len(lines) < 2:
        return [], []

    def cells(line: str) -> list[str]:
        s = line.strip().strip("|")
        out, cur, code = [], "", False
        for ch in s:
            if ch == "`":
                code = not code
            if ch == "|" and not code:
                out.append(cur.strip())
                cur = ""
            else:
                cur += ch
        out.append(cur.strip())
        return out

    return cells(lines[0]), [cells(l) for l in lines[2:]]


def col(header: list[str], name: str) -> int | None:
    for i, h in enumerate(header):
        if h.strip().lower() == name.lower():
            return i
    return None


def get(row: list[str], i: int | None) -> str:
    return row[i].strip() if i is not None and i < len(row) else ""


def comments(body: str) -> str:
    return "".join(re.findall(r"<!--.*?-->\n?", body, re.S))


def without_comments(body: str) -> str:
    return re.sub(r"<!--.*?-->\n?", "", body, flags=re.S).strip()


# --------------------------------------------------------------------------- #
# 1 -> 2: as-is documents lead with expected behaviour

STATE = {"intended": "works"}


def as_is_1_to_2(text: str) -> str:
    head, secs = sections(text)
    titles = [t for t, _ in secs]
    if "Expected behaviour" in titles or "Implicit behaviour and risks" not in titles:
        return text  # already format 2, or a shape this step does not know
    body = dict(secs)

    purpose = without_comments(body.get("What it does", "")) or "None."
    intent = body.get("Intent")
    if intent is not None:
        header, rows = table_rows(intent)
        items = []
        for r in rows:
            what = get(r, col(header, "Intent"))
            if not what:
                continue
            ev, conf = get(r, col(header, "Evidence")), get(r, col(header, "Confidence"))
            items.append(f"- {what}" + (f" ({ev}" + (f", {conf}" if conf else "") + ")" if ev else ""))
        if items:
            purpose += "\n\nIntended, from the old documentation:\n\n" + "\n".join(items)

    header, rows = table_rows(body["Implicit behaviour and risks"])
    out = ["| ID | Expected behaviour | Type | Evidence | State | Confidence |",
           "|---|---|---|---|---|---|"]
    for r in rows:
        if not any(r):
            continue
        state = get(r, col(header, "Kind")).lower()
        out.append("| " + " | ".join([
            get(r, col(header, "ID")),
            get(r, col(header, "Behaviour")),
            "-",
            get(r, col(header, "Reference")),
            STATE.get(state, state),
            get(r, col(header, "Confidence")),
        ]) + " |")
    behaviour = "\n".join(out)
    if len(out) == 2:
        behaviour = without_comments(body["Implicit behaviour and risks"]) or "None."

    def keep(title: str) -> str:
        return body.get(title, "None.\n").strip() + "\n"

    parts = [head.rstrip() + "\n\n",
             "## Purpose\n\n", purpose, "\n\n",
             "## Expected behaviour\n\n", behaviour, "\n\n",
             "## Diagram\n\n", keep("Diagram"), "\n",
             "## Evidence\n\n",
             "### Entry points\n\n", keep("Entry points"), "\n",
             "### Data\n\n", keep("Data"), "\n",
             "### Dependencies\n\n", keep("Dependencies"), "\n",
             "## Open questions\n\n", keep("Open questions")]
    return "".join(parts)


# --------------------------------------------------------------------------- #
# 2 -> 3: increments, coexistence, and tables split by a blank line

def join_split_tables(text: str) -> str:
    """Join table rows that a blank line cut off from their table. Rows count as
    cut off when they follow a table after blank lines, have no header separator
    of their own, and have the table's number of cells. Content is unchanged."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    in_fence = False

    def is_row(l: str) -> bool:
        return l.lstrip().startswith("|")

    def is_sep(l: str) -> bool:
        return bool(re.match(r"^\s*\|[\s:|-]+\|\s*$", l))

    def ncells(l: str) -> int:
        return len(l.strip().strip("|").split("|"))

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            in_fence = not in_fence
        out.append(line)
        if not in_fence and is_row(line) and i + 1 < len(lines) and not lines[i + 1].strip():
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            orphan = (j < len(lines) and is_row(lines[j]) and not is_sep(lines[j])
                      and not (j + 1 < len(lines) and is_sep(lines[j + 1]))
                      and ncells(lines[j]) == ncells(line))
            # only when the row above belongs to a real table
            k = len(out) - 1
            while k >= 0 and is_row(out[k]):
                k -= 1
            has_header = len(out) - 1 - k >= 2 and is_sep(out[k + 2]) if k + 2 < len(out) else False
            if orphan and has_header:
                i = j
                continue
        i += 1
    return "\n".join(out)


def add_section(text: str, title: str, before: str, body: str = "None.") -> str:
    if re.search(rf"(?m)^## {re.escape(title)}\s*$", text):
        return text
    m = re.search(rf"(?m)^## {re.escape(before)}\s*$", text)
    if not m:
        return text
    return text[:m.start()] + f"## {title}\n\n{body}\n\n" + text[m.start():]


def architecture_2_to_3(text: str) -> str:
    return add_section(text, "Migration and coexistence", "Data migration")


def roadmap_2_to_3(text: str) -> str:
    # "None." means one increment holding every feature: a big bang.
    return add_section(text, "Increments", "Milestones")


def as_is_3_to_4(text: str) -> str:
    return add_section(text, "Screens and flows", "Diagram")


def to_be_3_to_4(text: str) -> str:
    return add_section(text, "Screens and flows", "Interfaces")


def milestone_3_to_4(text: str) -> str:
    text = add_section(text, "End-to-end check", "Deviations from the plan")
    return add_section(text, "Unsettled review findings", "Deviations from the plan")


def progress_3_to_4(text: str) -> str:
    return add_section(text, "Running", "Waiting for the user")


STEPS = {
    1: [("features/*/as-is.md", as_is_1_to_2)],
    2: [("*.md", join_split_tables), ("**/*.md", join_split_tables),
        ("architecture.md", architecture_2_to_3), ("roadmap.md", roadmap_2_to_3)],
    3: [("features/*/as-is.md", as_is_3_to_4), ("features/*/to-be.md", to_be_3_to_4),
        ("phases/06-build/M[0-9]*.md", milestone_3_to_4), ("phases/*/progress.md", progress_3_to_4)],
}


def migrate_text(rel: str, text: str, from_version: int, to_version: int = FORMAT) -> str:
    """The document at `rel` (relative to docs_dir) rewritten from one format to another."""
    from fnmatch import fnmatch
    for v in range(from_version, to_version):
        done = set()
        for pattern, step in STEPS.get(v, []):
            if fnmatch(rel, pattern) and step not in done:
                done.add(step)
                text = step(text)
    return text


# --------------------------------------------------------------------------- #
# Workspace

def workspace_version(cfg: dict) -> int:
    try:
        return int(str(cfg.get("version") or 1))
    except ValueError:
        return 1


def plan(workspace: Path) -> tuple[int, list[tuple[Path, str]]]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lint
    cfg = lint.read_config(workspace)
    p = lint.paths_of(workspace)
    version = workspace_version(cfg)
    changes = []
    for path in sorted(p.docs_dir.rglob("*.md")):
        rel = path.relative_to(p.docs_dir).as_posix()
        text = path.read_text(encoding="utf-8")
        new = migrate_text(rel, text, version)
        if new != text:
            changes.append((path, new))
    return version, changes


def set_version(workspace: Path, version: int) -> None:
    path = workspace / ".reforge.yml"
    text = path.read_text(encoding="utf-8")
    if re.search(r"(?m)^version:", text):
        text = re.sub(r"(?m)^version:.*$", f"version: {version}", text, count=1)
    else:
        text = f"version: {version}\n" + text
    path.write_text(text, encoding="utf-8")


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a != "--apply"]
    if len(args) != 1 or args[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    workspace = Path(args[0]).resolve()
    version, changes = plan(workspace)
    if version > FORMAT:
        print(f"The workspace is format {version}; this Reforge knows up to {FORMAT}. Update the plugin.")
        return 1
    if version == FORMAT and not changes:
        print(f"The workspace is at format {FORMAT}; nothing to migrate.")
        return 0
    print(f"Format {version} -> {FORMAT}: {len(changes)} document(s) change.")
    for path, _ in changes:
        print(f"  {path.relative_to(workspace)}")
    if "--apply" in argv:
        for path, new in changes:
            path.write_text(new, encoding="utf-8")
        set_version(workspace, FORMAT)
        print("Applied. Review the diff, then commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
