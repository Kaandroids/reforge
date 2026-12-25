"""Tests for progress.py: Build's work items follow the pull requests.

The Shortforge run's progress.md said "M2 design in progress" while five M2
issues were merged, and its resume trusted that table over GitHub."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import progress  # noqa: E402

PROGRESS = """---
phase: 06-build
status: in-progress
updated: 2026-12-01 10:00
---
# Build: progress

## Steps

| # | Step | Status | Output |
|---|---|---|---|
| 1 | M1: technical design | done | x |

## Work items

| Item | Task | Status | Output |
|---|---|---|---|
| M1 design | design | designing | worktree `design/M1` |
| links-1 (#11) | build | building | worktree `issue/11-rules` |
| links-2 (#12) | build | changes requested | pull request #21, 1 fix round |
| links-3 (#13) | build | merged | pull request #22 (abc1234) |
| links-4 (#14) | build | building | |

## Running

None.

## Waiting for the user

None.
"""

ISSUES = """---
status: approved
date: 2026-12-01
---
# Fixture: published issues

## Milestones

| ID | Title | Tracker link |
|---|---|---|
| M1 | M1 Links | https://github.com/o/r/milestone/1 |

## Issues

| Plan ID | Title | Milestone | Tracker link |
|---|---|---|---|
| links-1 | Rules | M1 | https://github.com/o/r/issues/11 |
| links-5 | Search | M1 | https://github.com/o/r/issues/15 |
| links-6 to links-7 | (see plan) | M1 | #16, #17 |
"""


def pr(number, state, head, body="", labels=(), sha=None):
    return {"number": number, "state": state, "headRefName": head, "body": body,
            "labels": [{"name": l} for l in labels],
            "mergeCommit": {"oid": sha} if sha else None}


PRS = [
    pr(20, "MERGED", "design/M1", sha="1111111aaaa"),
    pr(23, "MERGED", "issue/11-rules", "Closes #11", sha="2222222bbbb"),
    pr(21, "OPEN", "issue/12-edit", "Closes #12", labels=["waiting-for-user"]),
    pr(22, "MERGED", "issue/13-delete", "Closes #13", sha="abc1234ffff"),
    pr(24, "CLOSED", "issue/14-list", "Closes #14"),
    pr(25, "OPEN", "issue/15-search", "Fixes #15"),
    pr(26, "MERGED", "feature-x", "Resolves #16", sha="3333333cccc"),
]


def rows(text):
    body, end = progress.work_items(text.splitlines())
    return {progress.split_row(l)[0]: progress.split_row(l)[1:]
            for l in text.splitlines()[body:end]}


class Sync(unittest.TestCase):
    def setUp(self):
        issues = []
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "phases" / "03-plan"
            p.mkdir(parents=True)
            (p / "issues.md").write_text(ISSUES)
            issues = progress.published_issues(Path(d))
        self.issues = issues
        self.text, self.changes = progress.sync(PROGRESS, PRS, issues)
        self.rows = rows(self.text)

    def test_published_issues_reads_single_and_grouped_rows(self):
        self.assertEqual(self.issues, [("links-1", 11), ("links-5", 15), ("issue", 16), ("issue", 17)])

    def test_merged_pull_request_marks_the_item_merged_with_its_commit(self):
        self.assertEqual(self.rows["links-1 (#11)"], ["build", "merged", "pull request #23 (2222222)"])
        self.assertEqual(self.rows["M1 design"], ["design", "merged", "pull request #20 (1111111)"])

    def test_never_moves_an_item_back(self):
        # changes requested outranks an open pull request waiting for the user
        self.assertEqual(self.rows["links-2 (#12)"], ["build", "changes requested", "pull request #21, 1 fix round"])
        self.assertEqual(self.rows["links-3 (#13)"], ["build", "merged", "pull request #22 (abc1234)"])

    def test_closed_without_merging_is_left_to_the_user(self):
        self.assertEqual(self.rows["links-4 (#14)"], ["build", "building", ""])

    def test_missing_rows_are_added_for_published_issues(self):
        self.assertEqual(self.rows["links-5 (#15)"], ["build", "in review", "pull request #25"])
        self.assertEqual(self.rows["issue (#16)"], ["build", "merged", "pull request #26 (3333333)"])
        self.assertNotIn("issue (#17)", self.rows)

    def test_updated_stamp_changes_and_second_run_is_quiet(self):
        self.assertNotIn("updated: 2026-12-01 10:00", self.text)
        again, changes = progress.sync(self.text, PRS, self.issues)
        self.assertEqual(changes, [])
        self.assertEqual(again, self.text)

    def test_other_sections_are_untouched(self):
        self.assertIn("| 1 | M1: technical design | done | x |", self.text)
        self.assertTrue(self.text.endswith("## Waiting for the user\n\nNone.\n"))


class Command(unittest.TestCase):
    def test_reports_then_applies(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            (ws / ".reforge.yml").write_text("version: 4\ndocs_dir: docs/reforge\nnew_project: next\n")
            build = ws / "docs/reforge/phases/06-build"
            build.mkdir(parents=True)
            (build / "progress.md").write_text(PROGRESS)
            prs = ws / "prs.json"
            prs.write_text(json.dumps(PRS))
            run = lambda *a: subprocess.run([sys.executable, str(SCRIPTS / "progress.py"), str(ws), "--prs", str(prs), *a],
                                            capture_output=True, text=True)
            first = run()
            self.assertEqual(first.returncode, 1)
            self.assertIn("M1 design: designing -> merged", first.stdout)
            self.assertEqual((build / "progress.md").read_text(), PROGRESS)
            self.assertEqual(run("--apply").returncode, 0)
            self.assertEqual(run().returncode, 0)

    def test_no_build_progress_yet(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".reforge.yml").write_text("version: 4\ndocs_dir: docs/reforge\n")
            res = subprocess.run([sys.executable, str(SCRIPTS / "progress.py"), d], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0)
            self.assertIn("no Build progress yet", res.stdout)


if __name__ == "__main__":
    unittest.main()
