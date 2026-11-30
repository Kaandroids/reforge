"""Tests for the eval tools: eval/make_legacy.py and eval/score.py.

    python3 -m unittest discover -s tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EVAL = Path(__file__).resolve().parent.parent / "eval"
sys.path.insert(0, str(EVAL))
import score  # noqa: E402
import score_design  # noqa: E402

CONFIG = """version: 4
project_name: shoplite
doc_language: en
docs_dir: docs/reforge
sources:
  - name: backend
    path: ../src/shoplite-backend
  - name: frontend
    path: ../src/shoplite-frontend
new_project: ../next
adr_dir: docs/adr
"""

AS_IS = """---
feature: orders
state: as-is
status: draft
confidence: verified
date: 2026-11-27
---
# orders: current state

## Expected behaviour

| ID | Expected behaviour | Type | Evidence | State | Confidence |
|---|---|---|---|---|---|
| B1 | A password needs at least 8 characters; the API accepts 6 | rule | `backend/auth.py:13` | defect | verified |
| B2 | Orders of 100 EUR or more get a 10 % discount | rule | `backend/orders.py:16` | works | verified |
| B3 | Shipped orders link a PDF invoice; the endpoint does not exist | capability | `frontend/js/orders.js:14` | incomplete | verified |
| B4 | Staff can export all orders as CSV | capability | `backend/legacy_export.py:12` | works | verified |
"""


class Score(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name) / "ws"
        (self.ws / "docs/reforge/features/orders").mkdir(parents=True)
        (self.ws / ".reforge.yml").write_text(CONFIG)
        (self.ws / "docs/reforge/features/orders/as-is.md").write_text(AS_IS)

    def tearDown(self):
        self._tmp.cleanup()

    def result(self, s, bid):
        return next(r for r in s["results"] if r["id"] == bid)

    def test_rows_are_matched_and_judged(self):
        s = score.score(self.ws)
        self.assertEqual(s["rows"], 4)
        self.assertTrue(self.result(s, "K1")["right_state"])      # found, right state
        self.assertTrue(self.result(s, "K15")["found"])           # found ...
        self.assertFalse(self.result(s, "K15")["right_state"])    # ... but called "works"
        self.assertTrue(self.result(s, "K21")["right_state"])
        self.assertFalse(self.result(s, "K11")["found"])          # never mentioned
        self.assertEqual(s["found"], 3)

    def test_suspect_claims_are_listed(self):
        claims = {c["id"] for c in score.score(self.ws)["suspect_claims"]}
        self.assertEqual(claims, {"X3"})                          # the dead CSV export called a capability

    def test_rows_matching_nothing_are_listed(self):
        self.assertEqual(score.score(self.ws)["unmatched_rows"], ["orders#B4"])


IMPROVEMENTS = """# Improvements

## Decisions

| ID | Improvement | Kind | Source | Decision | Features | History | ADR |
|---|---|---|---|---|---|---|---|
| I1 | Enforce 8-character passwords in the API | fix | orders#B1 | adopt | orders | H0001 | 0001 |
| I2 | Invoices | fix | orders#B3 | later | orders | H0001 | - |
"""


class ScoreDesign(Score):
    def test_decisions_are_checked_against_the_key(self):
        (self.ws / "docs/reforge/improvements.md").write_text(IMPROVEMENTS)
        s = score_design.score_design(self.ws)
        by_id = {r["id"]: r for r in s["results"]}
        self.assertTrue(by_id["K1"]["ok"])                 # a defect, decided adopt
        self.assertTrue(by_id["K21"]["ok"])                # a judgement call, decided later
        self.assertFalse(by_id["K15"]["ok"])               # a defect nobody decided to fix
        self.assertEqual(s["improvements"], {"adopt": 1, "later": 1})


class MakeLegacy(unittest.TestCase):
    def test_every_file_is_committed_with_its_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "legacy"
            subprocess.run([sys.executable, str(EVAL / "make_legacy.py"), str(dest)], check=True,
                           capture_output=True)
            log = subprocess.run(["git", "-C", str(dest / "shoplite-backend"), "log", "--format=%ad",
                                  "--date=short"], capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(log[-1], "2019-03-04")
            status = subprocess.run(["git", "-C", str(dest / "shoplite-frontend"), "status", "--short"],
                                    capture_output=True, text=True, check=True).stdout
            self.assertEqual(status, "")


if __name__ == "__main__":
    unittest.main()
