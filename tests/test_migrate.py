"""Tests for skills/reforge/scripts/migrate.py, format migrations."""

import subprocess
import sys
import unittest
from pathlib import Path

from test_lint import LintTest

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import migrate  # noqa: E402

V1 = """---
feature: orders
state: as-is
status: in-review
confidence: verified
date: 2026-11-23
---
# orders: current state

## What it does

Handles orders.

## Intent

<!-- comment -->

| Intent | Evidence | Confidence |
|---|---|---|
| Accept orders from signed-in users | `src/OrderController.java:2` | verified |

## Diagram

```mermaid
flowchart LR
  api([POST /orders]) --> svc[Service]
```

## Entry points

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| POST /orders | endpoint | `src/OrderController.java:12` | verified |

## Data

None.

## Dependencies

None.

## Implicit behaviour and risks

| ID | Behaviour | Kind | Reference | Confidence |
|---|---|---|---|---|
| B1 | Returns 403 for anonymous users | defect | `src/OrderController.java:3` | verified |
| B2 | Trims input | intended | `src/OrderController.java:5` | verified |

## Open questions

None.
"""


class Steps(unittest.TestCase):
    def test_as_is_1_to_2(self):
        out = migrate.migrate_text("features/orders/as-is.md", V1, 1, 2)
        heads = [l for l in out.splitlines() if l.startswith("#")]
        self.assertEqual(heads, ["# orders: current state", "## Purpose", "## Expected behaviour",
                                 "## Diagram", "## Evidence", "### Entry points", "### Data",
                                 "### Dependencies", "## Open questions"])
        self.assertIn("| B1 | Returns 403 for anonymous users | - | `src/OrderController.java:3` | defect | verified |", out)
        self.assertIn("| B2 | Trims input | - | `src/OrderController.java:5` | works | verified |", out)
        self.assertIn("- Accept orders from signed-in users (`src/OrderController.java:2`, verified)", out)
        self.assertIn("POST /orders | endpoint", out)

    def test_3_to_4_adds_screens_and_milestone_sections(self):
        as_is = migrate.migrate_text("features/orders/as-is.md", V1, 1)
        heads = [l for l in as_is.splitlines() if l.startswith("## ")]
        self.assertEqual(heads[heads.index("## Screens and flows") + 1], "## Diagram")
        to_be = "# t\n\n## Changes from the current state\n\nNone.\n\n## Interfaces\n\nNone.\n"
        out = migrate.migrate_text("features/orders/to-be.md", to_be, 3)
        self.assertIn("## Screens and flows\n\nNone.\n\n## Interfaces", out)
        ms = "# M1\n\n## Parity covered\n\nNone.\n\n## Deviations from the plan\n\nNone.\n"
        out = migrate.migrate_text("phases/06-build/M1.md", ms, 3)
        self.assertIn("## End-to-end check\n\nNone.\n\n## Unsettled review findings\n\nNone.\n\n"
                      "## Deviations from the plan", out)
        self.assertEqual(migrate.migrate_text("phases/06-build/M1.md", out, 3), out)
        self.assertEqual(migrate.migrate_text("phases/06-build/R1.md", ms, 3), ms)
        pr = "# p\n\n## Work items\n\nNone.\n\n## Waiting for the user\n\nNone.\n"
        out = migrate.migrate_text("phases/06-build/progress.md", pr, 3)
        self.assertIn("## Running\n\nNone.\n\n## Waiting for the user", out)

    def test_idempotent(self):
        once = migrate.migrate_text("features/orders/as-is.md", V1, 1)
        self.assertEqual(migrate.migrate_text("features/orders/as-is.md", once, 1), once)

    def test_other_documents_untouched(self):
        self.assertEqual(migrate.migrate_text("drivers.md", V1, 1), V1)


class Workspace(LintTest):
    def set_version(self, v):
        migrate.set_version(self.p.root, v)

    def make_v1(self):
        self.p.path("features/orders/as-is.md").write_text(V1)
        self.set_version(1)

    def run_migrate(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "migrate.py"), str(self.p.root), *args],
                              capture_output=True, text=True)

    def test_lint_asks_for_the_migration_once(self):
        self.make_v1()
        code, findings, out = self.p.lint()
        self.assertEqual([f[3] for f in findings], ["format"], out)

    def test_migration_makes_the_workspace_clean(self):
        self.make_v1()
        self.assertIn("1 document(s) change", self.run_migrate().stdout)
        self.run_migrate("--apply")
        self.assertIn(f"version: {migrate.FORMAT}", (self.p.root / ".reforge.yml").read_text())
        self.assertClean()

    def test_approval_survives_the_migration(self):
        self.make_v1()
        self.p.approve("01-map")
        self.run_migrate("--apply")
        self.assertClean()

    def test_a_real_change_still_voids_the_approval(self):
        self.make_v1()
        self.p.approve("01-map")
        self.run_migrate("--apply")
        self.p.edit("features/orders/as-is.md", "Trims input", "Trims and lowercases input")
        self.assertRule("approval", text="changed after phase 01-map")

    def split_table(self):
        """The first real run's bug: a blank line inside the behaviour table."""
        self.p.edit("features/orders/as-is.md", "| B2 | Input is trimmed", "\n| B2 | Input is trimmed")

    def test_split_table_is_reported(self):
        self.split_table()
        self.assertRule("tables", text="outside any table")

    def test_split_table_is_repaired_without_voiding_the_approval(self):
        self.split_table()
        self.set_version(2)
        self.p.approve("01-map")
        self.assertIn("1 document(s) change", self.run_migrate().stdout)
        self.run_migrate("--apply")
        self.assertNotIn("\n\n| B2", self.p.path("features/orders/as-is.md").read_text())
        self.assertClean()

    def test_new_sections_are_added(self):
        out = migrate.migrate_text("roadmap.md", "## Order of work\n\nx\n\n## Milestones\n\ny\n", 2)
        self.assertIn("## Increments\n\nNone.\n\n## Milestones", out)
        out = migrate.migrate_text("architecture.md", "## Cross-cutting concerns\n\nx\n\n## Data migration\n", 2)
        self.assertIn("## Migration and coexistence\n\nNone.\n\n## Data migration", out)

    def test_old_version_without_changes_is_a_warning(self):
        self.set_version(2)
        self.assertRule("format", level="warning", text="Record it")
        self.run_migrate("--apply")
        self.assertClean()

    def test_config_template_is_the_current_format(self):
        """From the first real run: setup wrote format 2 while Reforge was at 3."""
        template = SCRIPTS.parent / "templates" / "config.yml"
        self.assertIn(f"\nversion: {migrate.FORMAT}\n", template.read_text())

    def test_newer_workspace_needs_a_newer_plugin(self):
        self.set_version(99)
        self.assertRule("format", text="newer than this Reforge")


if __name__ == "__main__":
    unittest.main()
