#!/usr/bin/env python3
"""Reforge phase gate: a Claude Code PreToolUse hook for Write, Edit and MultiEdit.

Reads the hook input from stdin. Does nothing for files outside a Reforge
project (no .reforge.yml above them). Inside one, it blocks:

  - documents of a phase whose previous phase is not approved;
  - code in new_code_dir before the Plan phase is approved;
  - changes to documents of an approved phase (an accepted ADR may only
    change its status line);
  - changes to log.md other than appending;
  - an APPROVAL.md that says "approved" while the lint reports errors.

Exit 0 allows the call; exit 2 blocks it and tells Claude why on stderr.
Internal failures exit 1, which shows a warning and does not block.
"""

from __future__ import annotations

import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint  # noqa: E402

PHASES = ["01-map", "02-architecture", "03-plan", "04-platform", "05-build", "06-review"]
NAMES = {"01-map": "Map", "02-architecture": "Architecture", "03-plan": "Plan"}

# Documents written by each phase, relative to docs_dir.
WRITES = {
    "01-map": ["features/*/as-is.md", "phases/01-map/README.md"],
    "02-architecture": ["drivers.md", "improvements.md", "architecture.md",
                        "features/*/to-be.md", "adr/[0-9][0-9][0-9][0-9]-*.md",
                        "phases/02-architecture/README.md"],
    "03-plan": ["features/*/plan.md", "phases/03-plan/README.md"],
}


class Blocked(Exception):
    pass


def find_project(path: Path) -> Path | None:
    for parent in [path, *path.parents]:
        if (parent / ".reforge.yml").is_file():
            return parent
    return None


def new_content(tool: str, inp: dict, path: Path) -> str | None:
    """The file's content after the call, or None if it cannot be computed."""
    if tool == "Write":
        return inp.get("content", "")
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    edits = inp.get("edits") if tool == "MultiEdit" else [inp]
    for e in edits or []:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if old not in current:
            return None  # the tool will fail on its own
        current = current.replace(old, new) if e.get("replace_all") else current.replace(old, new, 1)
    return current


def phase_of(rel: str) -> str | None:
    for phase, patterns in WRITES.items():
        if any(fnmatch.fnmatch(rel, p) for p in patterns):
            return phase
    return None


def previous(phase: str) -> str | None:
    i = PHASES.index(phase)
    return PHASES[i - 1] if i > 0 else None


def name(phase: str) -> str:
    return NAMES.get(phase, phase)


def frontmatter_status(text: str) -> str:
    m = re.search(r"\A---\n.*?^status:\s*(\S+)", text, re.S | re.M)
    return m.group(1) if m else ""


def check(target: Path, path: Path, content: str | None) -> None:
    cfg = lint.read_config(target)
    docs_dir = (target / cfg.get("docs_dir", "docs/reforge")).resolve()
    new_code = (target / cfg.get("new_code_dir", "new")).resolve()
    approved = None  # computed lazily: it runs git

    def is_approved(phase: str) -> bool:
        nonlocal approved
        if approved is None:
            approved = lint.valid_approvals(target)
        return phase in approved

    if path == new_code or new_code in path.parents:
        if not is_approved("03-plan"):
            raise Blocked(f"{path.relative_to(target)} is in new_code_dir, which is built from the "
                          "Platform phase on; the Plan phase is not approved yet.")
        return

    if docs_dir not in path.parents:
        return
    rel = path.relative_to(docs_dir).as_posix()

    if rel == "log.md":
        if path.exists() and content is not None:
            old = path.read_text(encoding="utf-8").rstrip()
            if not content.rstrip().startswith(old):
                raise Blocked("log.md is append-only: add a new entry at the end instead of "
                              "changing earlier ones. A changed decision is a new entry with "
                              "'Supersedes'.")
        return

    m = re.match(r"^phases/([^/]+)/APPROVAL\.md$", rel)
    if m:
        if content is not None and frontmatter_status(content) == "approved":
            report = lint.lint(target)
            # Approval marks this phase's ADRs accepted before APPROVAL.md exists.
            pending = f"phase '{m.group(1)}' has no approval"
            errors = [f for f in report.findings
                      if f.level == "error" and not (f.rule == "adr" and pending in f.message)]
            if errors:
                listing = "\n".join(f"  {f.path}:{f.line} [{f.rule}] {f.message}" for f in errors[:15])
                more = f"\n  ... and {len(errors) - 15} more" if len(errors) > 15 else ""
                raise Blocked(f"Cannot record the approval of {m.group(1)}: the lint reports "
                              f"{len(errors)} error(s). Fix them first.\n{listing}{more}")
        return

    phase = phase_of(rel)
    if not phase:
        return
    is_adr = rel.startswith("adr/")
    if is_adr:
        # An ADR belongs to the phase that proposed it, from Architecture on.
        source = path.read_text(encoding="utf-8") if path.exists() else (content or "")
        m = re.search(r"\A---\n.*?^phase:\s*(\S+)", source, re.S | re.M)
        if m and m.group(1) in PHASES[1:]:
            phase = m.group(1)

    before = "01-map" if is_adr else previous(phase)
    if before and not is_approved(before):
        raise Blocked(f"{rel} belongs to the {name(phase)} phase, but the {name(before)} phase "
                      f"is not approved, or its approved documents changed since. Finish and "
                      f"approve {name(before)} first (/reforge approve).")

    if is_approved(phase) and (path.exists() or not is_adr):
        if content is not None and is_adr and path.exists():
            if lint.normalise(content, True) == lint.normalise(path.read_text(encoding="utf-8"), True):
                return  # only the status line changes, e.g. superseded-by-NNNN
        raise Blocked(f"{rel} was approved in the {name(phase)} phase and cannot change. If the "
                      f"user wants to change it, ask them to confirm reopening {name(phase)}; "
                      f"then set phases/{phase}/APPROVAL.md to 'status: changes-requested', add "
                      f"a History line and a log entry, and edit again. Later phases stay "
                      f"blocked until {name(phase)} is approved again. A changed accepted ADR "
                      f"is a new ADR that supersedes it.")


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name", "")
        inp = data.get("tool_input") or {}
        if tool not in ("Write", "Edit", "MultiEdit") or not inp.get("file_path"):
            return 0
        path = Path(inp["file_path"])
        if not path.is_absolute():
            path = Path(data.get("cwd") or ".") / path
        path = path.resolve()
        target = find_project(path.parent)
        if not target:
            return 0
        check(target, path, new_content(tool, inp, path))
        return 0
    except Blocked as b:
        print(f"Reforge gate: {b}", file=sys.stderr)
        return 2
    except Exception as e:  # never break editing because of a gate bug
        print(f"Reforge gate failed and did not check this edit: {e!r}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
