"""Tests for skills/reforge/scripts/lint.py.

    python3 -m unittest discover -s tests

Each test copies the fixture project into a temporary git repository, breaks
one rule and checks that the lint reports it under the expected rule id.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINT = HERE.parent / "skills" / "reforge" / "scripts" / "lint.py"
MAP_FIXTURE = HERE / "fixture"
ARCH_FIXTURE = HERE / "fixture-architecture"

APPROVAL = """---
phase: 01-map
status: approved
---
# Map: approval

| Field | Value |
|---|---|
| Decision | approved |
| Date | 2026-11-23 |
| Approved by | Tester |
| Reviewed revision | 1 |
| Commit | {commit} |

## Answers to questions

None.

## Notes

None.

## History

None.
"""


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)


class Project:
    def __init__(self, tmp: Path):
        self.root = tmp / "project"
        shutil.copytree(MAP_FIXTURE, self.root)
        self.docs = self.root / "docs" / "reforge"
        run(["git", "init", "-q"], self.root)
        run(["git", "config", "user.email", "test@example.com"], self.root)
        run(["git", "config", "user.name", "Tester"], self.root)
        self.commit("map")

    def commit(self, message):
        run(["git", "add", "-A"], self.root)
        run(["git", "commit", "-q", "--allow-empty", "-m", message], self.root)
        return run(["git", "rev-parse", "HEAD"], self.root).stdout.strip()

    def approve_map_and_add_architecture(self):
        commit = run(["git", "rev-parse", "HEAD"], self.root).stdout.strip()
        (self.docs / "phases" / "01-map" / "APPROVAL.md").write_text(APPROVAL.format(commit=commit))
        self.commit("approve map")
        shutil.copytree(ARCH_FIXTURE / "docs", self.root / "docs", dirs_exist_ok=True)
        with open(self.docs / "log.md", "a") as fh:
            fh.write((ARCH_FIXTURE / "log-append.md").read_text())

    def path(self, rel):
        return self.docs / rel

    def edit(self, rel, old, new, count=1):
        p = self.path(rel)
        text = p.read_text()
        assert old in text, f"{old!r} not in {rel}"
        p.write_text(text.replace(old, new, count))

    def lint(self):
        res = subprocess.run([sys.executable, str(LINT), str(self.root)],
                             capture_output=True, text=True)
        findings = []
        for line in res.stdout.splitlines():
            m = re.match(r"^(error|warning)\s+(\S+):(\d+)\s+\[([\w-]+)\]\s+(.*)$", line)
            if m:
                findings.append(m.groups())
        return res.returncode, findings, res.stdout


class LintTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def assertClean(self):
        code, findings, out = self.p.lint()
        self.assertEqual(findings, [], out)
        self.assertEqual(code, 0)

    def assertRule(self, rule, level="error", text=None):
        code, findings, out = self.p.lint()
        hits = [f for f in findings if f[3] == rule and f[0] == level
                and (text is None or text in f[4])]
        self.assertTrue(hits, f"expected {level} [{rule}]{' ' + text if text else ''}\n{out}")
        if level == "error":
            self.assertEqual(code, 1)


class MapPhase(LintTest):
    def test_valid_map_is_clean(self):
        self.assertClean()

    def test_missing_section(self):
        self.p.edit("features/orders/as-is.md", "## Open questions\n\nNone.\n", "")
        self.assertRule("sections", text="Open questions")

    def test_empty_section(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "<!-- nothing -->")
        self.assertRule("empty-section", text="What it does")

    def test_empty_table_counts_as_empty(self):
        self.p.edit("features/orders/as-is.md",
                    "| orders | read / write | orders | `src/OrderController.java:20-25` |", "| | | | |")
        self.assertRule("empty-section", text="Data")

    def test_bad_status(self):
        self.p.edit("features/orders/as-is.md", "status: in-review", "status: done")
        self.assertRule("frontmatter")

    def test_broken_link(self):
        self.p.edit("features/orders/as-is.md", "../mail/as-is.md", "../email/as-is.md")
        self.assertRule("links")

    def test_code_ref_past_end(self):
        self.p.edit("features/orders/as-is.md", "src/OrderController.java:12", "src/OrderController.java:999")
        self.assertRule("code-refs", text="past the end")

    def test_code_ref_missing_file(self):
        self.p.edit("features/orders/as-is.md", "src/OrderController.java:12", "src/Gone.java:12")
        self.assertRule("code-refs", text="not a path:line reference")

    def test_code_ref_extensionless_file(self):
        (self.p.root / "Dockerfile").write_text("FROM x\n")
        self.p.edit("features/orders/as-is.md", "src/OrderController.java:12", "Dockerfile:5")
        self.assertRule("code-refs", text="past the end")

    def test_host_port_is_not_a_code_ref(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Listens on `localhost:8080`.")
        self.assertClean()

    def test_two_diagrams(self):
        self.p.edit("features/orders/as-is.md", "## Entry points",
                    "```mermaid\nflowchart LR\n  a --> b\n```\n\n## Entry points")
        self.assertRule("diagram", text="exactly one")

    def test_too_many_nodes(self):
        edges = "\n".join(f"  n{i}[N{i}] --> n{i + 1}[N{i + 1}]" for i in range(13))
        self.p.edit("features/orders/as-is.md", "  api([POST /orders]) --> svc[Service]", edges)
        self.assertRule("diagram", text="17 nodes")

    def test_bad_kind(self):
        self.p.edit("features/orders/as-is.md", "| defect |", "| bug |")
        self.assertRule("behaviour", text="kind 'bug'")

    def test_duplicate_behaviour_id(self):
        self.p.edit("features/orders/as-is.md", "| B2 |", "| B1 |")
        self.assertRule("behaviour", text="used twice")

    def test_behaviour_table_without_kind(self):
        self.p.edit("features/orders/as-is.md", "| ID | Behaviour | Kind |", "| ID | Behaviour | Type |")
        self.assertRule("behaviour", text="ID and Kind")

    def test_log_gap(self):
        self.p.edit("log.md", "### L002", "### L004")
        self.assertRule("log", text="out of sequence")

    def test_log_entry_missing_field(self):
        self.p.edit("log.md", "- **User said:** \"ok\"\n", "")
        self.assertRule("log", text="'User said'")

    def test_unknown_log_reference(self):
        self.p.edit("phases/01-map/README.md", "agreed in L002", "agreed in L009")
        self.assertRule("log", text="L009")

    def test_log_is_append_only(self):
        self.p.edit("log.md", "use the defaults.", "use custom settings.")
        self.assertRule("log", text="append-only")

    def test_log_append_is_fine(self):
        with open(self.p.path("log.md"), "a") as fh:
            fh.write((ARCH_FIXTURE / "log-append.md").read_text().replace(
                "[improvements](improvements.md)", "None."))
        self.assertClean()

    def test_placeholder_is_a_warning(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles <name>.")
        self.assertRule("placeholder", level="warning")

    def test_placeholder_in_frontmatter_is_an_error(self):
        self.p.edit("features/orders/as-is.md", "date: 2026-11-23", "date: <YYYY-MM-DD>")
        self.assertRule("placeholder")


class ArchitecturePhase(LintTest):
    def setUp(self):
        super().setUp()
        self.p.approve_map_and_add_architecture()

    def test_valid_architecture_is_clean(self):
        self.assertClean()

    def test_as_is_changed_after_approval(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles all orders.")
        self.assertRule("approval", text="changed after phase 01-map")

    def test_feature_added_after_approval(self):
        shutil.copytree(self.p.path("features/mail"), self.p.path("features/billing"))
        self.p.edit("features/billing/as-is.md", "feature: mail", "feature: billing")
        self.assertRule("approval", text="added after phase 01-map")

    def test_old_feature_missing_from_map(self):
        self.p.edit("architecture.md", "| [mail](features/mail/as-is.md) | notify | |\n", "")
        self.assertRule("feature-map", text="'mail'")

    def test_from_does_not_match_map(self):
        self.p.edit("features/shop/to-be.md", "from: [orders]", "from: [orders, mail]")
        self.assertRule("feature-map", text="does not match")

    def test_from_unknown_feature(self):
        self.p.edit("features/shop/to-be.md", "from: [orders]", "from: [carts]")
        self.assertRule("feature-map", text="'carts' has no as-is.md")

    def test_target_without_to_be(self):
        shutil.rmtree(self.p.path("features/notify"))
        self.assertRule("feature-map", text="'notify' has no to-be.md")

    def test_defect_without_improvement(self):
        self.p.edit("improvements.md",
                    "| I1 | Return 401 for anonymous users | fix | orders#B1 | adopt | shop | L003 | |\n", "")
        self.assertRule("improvements", text="orders#B1 is a defect")

    def test_improvement_cites_unknown_behaviour(self):
        self.p.edit("improvements.md", "| orders#B1 |", "| orders#B9 |")
        self.assertRule("improvements", text="orders#B9 does not exist")

    def test_undecided_improvement_in_review(self):
        self.p.edit("improvements.md", "| adopt |", "| |")
        self.assertRule("improvements", text="no decision")

    def test_bad_decision(self):
        self.p.edit("improvements.md", "| adopt |", "| maybe |")
        self.assertRule("improvements", text="'maybe'")

    def test_behaviour_not_covered(self):
        self.p.edit("features/shop/to-be.md", "| Trims input | orders#B2 | characterization test |", "| Trims input | | characterization test |")
        self.assertRule("behaviour-coverage", text="orders#B2")

    def test_behaviour_covered_by_dropped(self):
        self.p.edit("features/shop/to-be.md", "| Trims input | orders#B2 | characterization test |", "| Trims input | | characterization test |")
        self.p.edit("architecture.md", "### Dropped\n\nNone.",
                    "### Dropped\n\n| What | From | Reason | ADR |\n|---|---|---|---|\n"
                    "| Trimming | orders#B2 | not needed | [0001](adr/0001-merge-orders-into-shop.md) |")
        self.assertClean()

    def test_adr_missing_from_index(self):
        shutil.copy(self.p.path("adr/0001-merge-orders-into-shop.md"), self.p.path("adr/0002-second.md"))
        self.p.edit("adr/0002-second.md", "id: 0001", "id: 0002")
        self.assertRule("adr-index", text="ADR 0002")

    def test_adr_index_status_mismatch(self):
        self.p.edit("adr/README.md", "| proposed |", "| accepted |")
        self.assertRule("adr-index", text="'accepted'")

    def test_adr_bad_file_name(self):
        shutil.move(self.p.path("adr/0001-merge-orders-into-shop.md"), self.p.path("adr/1-Merge.md"))
        self.assertRule("adr", text="NNNN-kebab-case")

    def test_accepted_adr_without_approval(self):
        self.p.edit("adr/0001-merge-orders-into-shop.md", "status: proposed", "status: accepted")
        self.p.edit("adr/README.md", "| proposed |", "| accepted |")
        self.assertRule("adr", text="has no approval")

    def test_to_be_without_adr(self):
        self.p.edit("features/shop/to-be.md",
                    "- [ADR 0001](../../adr/0001-merge-orders-into-shop.md): rename", "None.")
        self.assertRule("adr", text="links no ADR")

    def test_adr_superseded_by_missing(self):
        self.p.edit("adr/0001-merge-orders-into-shop.md", "status: proposed", "status: superseded-by-0007")
        self.p.edit("adr/README.md", "| proposed |", "| superseded-by-0007 |")
        self.assertRule("adr", text="0007")


if __name__ == "__main__":
    unittest.main()
