#!/usr/bin/env python3
"""Bring Build's work items in line with the pull requests on the forge.

    python3 progress.py <workspace>            show what is out of date; exit 1 if anything is
    python3 progress.py <workspace> --apply    write it into phases/06-build/progress.md
    python3 progress.py <workspace> --prs FILE read the pull requests from a JSON file
                                               (the output of the gh command below) instead

The forge is the truth: a pull request that is merged is merged, whatever the
table says. A session that stops between two steps, or forgets a row, leaves
`progress.md` behind; this script reads every pull request of the new project

    gh pr list --state all --limit 1000 --json number,state,headRefName,body,labels,mergeCommit

matches each to a work item (by its branch `issue/<n>-...` or `design/<M>`, or
`Closes #<n>` in its body), and moves the item forward: `merged`, `waiting for
merge` (label `waiting-for-user`) or `in review` (open). It never moves an item
back, and it adds a row for a published issue (from `phases/03-plan/issues.md`)
that has a pull request but no row yet.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint  # noqa: E402

# How far along each status is. An item only moves to a higher rank.
RANK = {
    "not started": 0, "designing": 1, "building": 1, "running": 1,
    "in review": 2, "changes requested": 3, "waiting for merge": 3,
    "blocked": 3, "merged": 9, "done": 9,
}
HEADER = ["Item", "Task", "Status", "Output"]
ISSUE_REF = re.compile(r"\(#(\d+)\)")
DESIGN_ITEM = re.compile(r"^(M\d+) design$")
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)\b", re.I)


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def join_row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def work_items(lines: list[str]) -> tuple[int, int]:
    """The line range [start, end) of the Work items table's body rows."""
    start = next((i for i, l in enumerate(lines) if l.strip() == "## Work items"), None)
    if start is None:
        raise SystemExit("progress.md has no 'Work items' section")
    i = start + 1
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        if lines[i].startswith("## "):
            raise SystemExit("the 'Work items' section has no table")
        i += 1
    if split_row(lines[i]) != HEADER:
        raise SystemExit(f"unexpected Work items header: {lines[i].strip()}")
    body = i + 2  # header and separator
    end = body
    while end < len(lines) and lines[end].lstrip().startswith("|"):
        end += 1
    return body, end


def published_issues(docs_dir: Path) -> list[tuple[str, int]]:
    """(plan id, tracker number) for every issue in phases/03-plan/issues.md.

    A row that lists several issues at once (against the template) still
    counts: its numbers get the plan id `issue`, so a merged one gets a row."""
    path = docs_dir / "phases" / "03-plan" / "issues.md"
    if not path.is_file():
        return []
    out = []
    section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if section != "Issues" or not line.lstrip().startswith("|"):
            continue
        cells = split_row(line)
        if len(cells) < 4 or cells[0] in ("Plan ID", "") or set(cells[0]) <= {"-"}:
            continue
        nums = [int(a or b) for a, b in re.findall(r"/issues/(\d+)|#(\d+)", cells[3])]
        single = re.match(r"^[a-z0-9-]+-\d+$", cells[0]) and len(nums) == 1
        out.extend((cells[0] if single else "issue", n) for n in nums)
    return out


def pr_targets(pr: dict) -> tuple[set[int], str | None]:
    """The issue numbers a pull request closes, and the milestone it designs."""
    head = pr.get("headRefName") or ""
    issues = {int(n) for n in CLOSES.findall(pr.get("body") or "")}
    m = re.match(r"^issue/(\d+)-", head)
    if m:
        issues.add(int(m.group(1)))
    d = re.match(r"^design/(M\d+)\b", head)
    return issues, d.group(1) if d else None


def pr_status(pr: dict) -> str | None:
    state = (pr.get("state") or "").upper()
    if state == "MERGED":
        return "merged"
    if state == "OPEN":
        labels = {l.get("name") for l in pr.get("labels") or []}
        return "waiting for merge" if "waiting-for-user" in labels else "in review"
    return None  # closed without merging: the user decides, never this script


def pr_output(pr: dict) -> str:
    sha = ((pr.get("mergeCommit") or {}).get("oid") or "")[:7]
    return f"pull request #{pr['number']}" + (f" ({sha})" if sha else "")


def best_pr(prs: list[dict]) -> dict | None:
    """Of several pull requests for one item, the merged one, else the newest open one."""
    ranked = sorted(prs, key=lambda p: (RANK.get(pr_status(p) or "", -1), p["number"]))
    ranked = [p for p in ranked if pr_status(p)]
    return ranked[-1] if ranked else None


def sync(text: str, prs: list[dict], issues: list[tuple[str, int]]) -> tuple[str, list[str]]:
    """The progress.md text with its work items brought forward, and the changes made."""
    by_issue: dict[int, list[dict]] = {}
    by_design: dict[str, list[dict]] = {}
    for pr in prs:
        nums, design = pr_targets(pr)
        for n in nums:
            by_issue.setdefault(n, []).append(pr)
        if design:
            by_design.setdefault(design, []).append(pr)

    lines = text.splitlines()
    body, end = work_items(lines)
    changes: list[str] = []
    seen: set[int] = set()
    for i in range(body, end):
        cells = split_row(lines[i])
        if len(cells) != 4:
            continue
        item, _task, status, output = cells
        ref = ISSUE_REF.search(item)
        design = DESIGN_ITEM.match(item)
        if ref:
            seen.add(int(ref.group(1)))
            pr = best_pr(by_issue.get(int(ref.group(1)), []))
        elif design:
            pr = best_pr(by_design.get(design.group(1), []))
        else:
            continue
        if not pr:
            continue
        new = pr_status(pr)
        if RANK.get(new, 0) <= RANK.get(status, 0):
            continue
        cells[2] = new
        if new == "merged":  # the worktree is gone once merged
            output = re.sub(r"^worktree `[^`]*`(, )?", "", output).strip()
            cells[3] = output
        if f"#{pr['number']}" not in output:
            cells[3] = pr_output(pr) + (f", {output}" if output and output not in ("-", "None.") else "")
        elif new == "merged" and "(" not in output:
            cells[3] = output.replace(f"pull request #{pr['number']}", pr_output(pr), 1)
        lines[i] = join_row(cells)
        changes.append(f"{item}: {status} -> {new} ({pr_output(pr)})")

    added = []
    for plan_id, n in issues:
        if n in seen:
            continue
        pr = best_pr(by_issue.get(n, []))
        if not pr:
            continue
        added.append(join_row([f"{plan_id} (#{n})", "build", pr_status(pr), pr_output(pr)]))
        changes.append(f"{plan_id} (#{n}): no row -> {pr_status(pr)} ({pr_output(pr)})")
    if added:
        # Replace a lone placeholder row rather than keeping it above the new ones.
        if end - body == 1 and not ISSUE_REF.search(lines[body]) and not DESIGN_ITEM.match(split_row(lines[body])[0]):
            if split_row(lines[body])[0].startswith("<") or split_row(lines[body])[0] in ("", "None."):
                del lines[body]
                end -= 1
        lines[end:end] = added

    if changes:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        for i, line in enumerate(lines[:10]):
            if line.startswith("updated:"):
                lines[i] = f"updated: {stamp}"
                break
    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), changes


def fetch_prs(new_project: Path) -> list[dict]:
    cmd = ["gh", "pr", "list", "--state", "all", "--limit", "1000",
           "--json", "number,state,headRefName,body,labels,mergeCommit"]
    try:
        res = subprocess.run(cmd, cwd=new_project, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit(f"could not run gh: {e}")
    if res.returncode != 0:
        raise SystemExit(f"gh pr list failed: {res.stderr.strip()}")
    return json.loads(res.stdout or "[]")


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    apply = "--apply" in argv
    prs_file = None
    if "--prs" in argv:
        i = argv.index("--prs")
        prs_file = Path(argv[i + 1]) if i + 1 < len(argv) else None
        args = [a for a in args if a != str(prs_file)]
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    workspace = Path(args[0]).resolve()
    cfg = lint.read_config(workspace)
    docs_dir = workspace / cfg.get("docs_dir", "docs/reforge")
    path = docs_dir / "phases" / "06-build" / "progress.md"
    if not path.is_file():
        print(f"no Build progress yet: {path}")
        return 0
    prs = (json.loads(prs_file.read_text(encoding="utf-8")) if prs_file
           else fetch_prs((workspace / cfg.get("new_project", "")).resolve()))
    text, changes = sync(path.read_text(encoding="utf-8"), prs, published_issues(docs_dir))
    if not changes:
        print("progress.md matches the pull requests")
        return 0
    for c in changes:
        print(c)
    if apply:
        path.write_text(text, encoding="utf-8")
        print(f"updated {path}")
        return 0
    print("run again with --apply to write these into progress.md")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
