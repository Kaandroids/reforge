"""Tests for skills/reforge/scripts/gate.py, the phase gate hook.

    python3 -m unittest discover -s tests
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_lint import APPROVAL, ARCH_FIXTURE, Project

GATE = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts" / "gate.py"


class GateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def call(self, tool, rel, **inp):
        path = rel if rel.startswith("/") else str(self.p.docs / rel)
        payload = {"tool_name": tool, "cwd": str(self.p.root),
                   "tool_input": {"file_path": path, **inp}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        return res.returncode, res.stderr

    def write(self, rel, content="x\n"):
        return self.call("Write", rel, content=content)

    def edit(self, rel, old, new):
        return self.call("Edit", rel, old_string=old, new_string=new)

    def assertAllowed(self, result):
        self.assertEqual(result[0], 0, result[1])

    def assertBlocked(self, result, text):
        self.assertEqual(result[0], 2, result[1])
        self.assertIn(text, result[1])

    def approve(self, phase):
        commit = self.p.commit(f"docs for {phase}")
        approval = APPROVAL.replace("phase: 01-map", f"phase: {phase}").format(commit=commit)
        target = self.p.docs / "phases" / phase / "APPROVAL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(approval)
        self.p.commit(f"approve {phase}")


class OutsideReforge(GateTest):
    def test_file_outside_any_project(self):
        self.assertAllowed(self.write(str(Path(self._tmp.name) / "notes.md")))

    def test_existing_code_is_not_gated(self):
        self.assertAllowed(self.write(str(self.p.root / "src" / "Other.java")))

    def test_other_tools_pass(self):
        self.assertAllowed(self.call("Read", "features/orders/as-is.md"))


class MapInProgress(GateTest):
    def test_map_documents_are_free(self):
        self.assertAllowed(self.edit("features/orders/as-is.md", "Handles orders.", "Handles all orders."))

    def test_architecture_waits_for_map(self):
        self.assertBlocked(self.write("features/shop/to-be.md"), "Map phase is not approved")
        self.assertBlocked(self.write("drivers.md"), "Map phase is not approved")
        self.assertBlocked(self.write("adr/0001-x.md"), "Map phase is not approved")

    def test_new_code_waits_for_plan(self):
        self.assertBlocked(self.write(str(self.p.root / "new" / "App.java")), "Plan phase is not approved")

    def test_status_and_handoff_are_free(self):
        self.assertAllowed(self.write("STATUS.md", "# Reforge status\n"))
        self.assertAllowed(self.write("phases/01-map/HANDOFF.md"))


class Log(GateTest):
    def test_append(self):
        text = (self.p.docs / "log.md").read_text()
        self.assertAllowed(self.write("log.md", text + "\n### L003 · new\n"))

    def test_append_with_edit(self):
        self.assertAllowed(self.edit("log.md", "- **Supersedes:** None.\n", "- **Supersedes:** None.\n"))
        text = (self.p.docs / "log.md").read_text()
        tail = text[-40:]
        self.assertAllowed(self.edit("log.md", tail, tail + "\n### L003 · new\n"))

    def test_rewrite_is_blocked(self):
        self.assertBlocked(self.edit("log.md", "use the defaults.", "use custom settings."), "append-only")

    def test_new_log_is_free(self):
        (self.p.docs / "log.md").unlink()
        self.assertAllowed(self.write("log.md", "anything"))


class Approval(GateTest):
    def test_approval_blocked_by_lint_errors(self):
        (self.p.docs / "features" / "orders" / "as-is.md").write_text("broken\n")
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", APPROVAL.format(commit="0" * 40)),
                           "lint reports")

    def test_approval_allowed_when_clean(self):
        commit = self.p.commit("clean")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", APPROVAL.format(commit=commit)))

    def test_changes_requested_is_not_linted(self):
        (self.p.docs / "features" / "orders" / "as-is.md").write_text("broken\n")
        text = APPROVAL.format(commit="0" * 40).replace("status: approved", "status: changes-requested")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", text))


class MapApproved(GateTest):
    def setUp(self):
        super().setUp()
        self.approve("01-map")

    def test_architecture_opens(self):
        self.assertAllowed(self.write("features/shop/to-be.md"))
        self.assertAllowed(self.write("drivers.md"))

    def test_approved_document_is_frozen(self):
        self.assertBlocked(self.edit("features/orders/as-is.md", "Handles orders.", "Handles all."),
                           "approved in the Map phase")

    def test_new_as_is_after_approval_is_blocked(self):
        self.assertBlocked(self.write("features/billing/as-is.md"), "approved in the Map phase")

    def test_reopen(self):
        self.assertAllowed(self.edit("phases/01-map/APPROVAL.md", "status: approved",
                                     "status: changes-requested"))
        path = self.p.docs / "phases" / "01-map" / "APPROVAL.md"
        path.write_text(path.read_text().replace("status: approved", "status: changes-requested", 1))
        self.assertAllowed(self.edit("features/orders/as-is.md", "Handles orders.", "Handles all."))
        self.assertBlocked(self.write("features/shop/to-be.md"), "Map phase is not approved")

    def test_tampered_approval_closes_next_phase(self):
        path = self.p.docs / "features" / "orders" / "as-is.md"
        path.write_text(path.read_text().replace("Handles orders.", "Handles all."))
        self.assertBlocked(self.write("drivers.md"), "Map phase is not approved")

    def test_multiedit(self):
        res = self.call("MultiEdit", "features/orders/as-is.md",
                        edits=[{"old_string": "Handles orders.", "new_string": "Handles all."}])
        self.assertBlocked(res, "approved in the Map phase")


class ArchitectureApproved(GateTest):
    def setUp(self):
        super().setUp()
        self.approve("01-map")
        shutil.copytree(ARCH_FIXTURE / "docs", self.p.root / "docs", dirs_exist_ok=True)
        with open(self.p.docs / "log.md", "a") as fh:
            fh.write((ARCH_FIXTURE / "log-append.md").read_text())
        self.approve("02-architecture")

    def test_adr_status_may_change(self):
        self.assertAllowed(self.edit("adr/0001-merge-orders-into-shop.md",
                                     "status: proposed", "status: superseded-by-0002"))

    def test_adr_body_is_frozen(self):
        self.assertBlocked(self.edit("adr/0001-merge-orders-into-shop.md",
                                     "Orders becomes shop.", "Orders stays."), "cannot change")

    def test_new_adr_is_allowed(self):
        self.assertAllowed(self.write("adr/0002-new.md"))

    def test_new_architecture_doc_after_approval_is_blocked(self):
        self.assertBlocked(self.write("features/extra/to-be.md"), "approved in the Architecture phase")

    def test_plan_phase_adr_is_not_frozen_by_architecture(self):
        adr = "---\nid: 0003\nstatus: proposed\nphase: 03-plan\n---\n# Plan decision\n"
        self.assertAllowed(self.write("adr/0003-plan-decision.md", adr))
        (self.p.docs / "adr" / "0003-plan-decision.md").write_text(adr)
        self.assertAllowed(self.edit("adr/0003-plan-decision.md", "# Plan decision", "# Plan decision v2"))

    def test_plan_opens(self):
        self.assertAllowed(self.write("features/shop/plan.md"))

    def test_new_code_still_waits_for_plan(self):
        self.assertBlocked(self.write(str(self.p.root / "new" / "App.java")), "Plan phase")


if __name__ == "__main__":
    unittest.main()
