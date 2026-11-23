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
        out = migrate.migrate_text("features/orders/as-is.md", V1, 1)
        heads = [l for l in out.splitlines() if l.startswith("#")]
        self.assertEqual(heads, ["# orders: current state", "## Purpose", "## Expected behaviour",
                                 "## Diagram", "## Evidence", "### Entry points", "### Data",
                                 "### Dependencies", "## Open questions"])
        self.assertIn("| B1 | Returns 403 for anonymous users | - | `src/OrderController.java:3` | defect | verified |", out)
        self.assertIn("| B2 | Trims input | - | `src/OrderController.java:5` | works | verified |", out)
        self.assertIn("- Accept orders from signed-in users (`src/OrderController.java:2`, verified)", out)
        self.assertIn("POST /orders | endpoint", out)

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
        self.assertIn("version: 2", (self.p.root / ".reforge.yml").read_text())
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

    def test_newer_workspace_needs_a_newer_plugin(self):
        self.set_version(99)
        self.assertRule("format", text="newer than this Reforge")


if __name__ == "__main__":
    unittest.main()
