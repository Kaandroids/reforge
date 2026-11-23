"""Tests for the Connect phase: doctor.py, the connections lint and the gate."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_gate import say
from test_lint import APPROVAL, LintTest, Project

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import doctor  # noqa: E402

CONNECTIONS = """---
status: in-review
date: 2026-11-23
---
# Fixture: connections

## Connections

| ID | Connection | Check | Required | Needed for | Decided by |
|---|---|---|---|---|---|
| C1 | Python | tool:python3>=3.0 | yes | the lint | setup |
| C2 | Home | {spec} | {required} | tests | setup |

## Access and least privilege

None.

## Claude Code permissions

None.

## Open questions

None.
"""


class Specs(unittest.TestCase):
    def test_valid_specs(self):
        for spec in ("tool:git", "tool:java>=21", "gh-auth", "gh-repo:o/r:admin", "aws-identity:dev",
                     "gcloud-auth", "az-account", "docker-daemon", "kubectl-context:kind-dev",
                     "mcp:github", "env:HOME", "http:https://example.com"):
            self.assertTrue(doctor.valid(spec), spec)

    def test_free_text_is_never_run(self):
        for spec in ("tool:rm -rf /", "tool:x; rm -rf /", "$(whoami)", "bash -c x", "env:A B"):
            self.assertFalse(doctor.valid(spec), spec)
            self.assertFalse(doctor.check(spec).ok)

    def test_tool_and_version(self):
        self.assertTrue(doctor.check("tool:python3>=3.0").ok)
        self.assertFalse(doctor.check("tool:python3>=999").ok)
        self.assertFalse(doctor.check("tool:no-such-tool-xyz").ok)

    def test_env_value_is_never_shown(self):
        r = doctor.check("env:HOME")
        self.assertTrue(r.ok)
        self.assertNotIn(str(Path.home()), r.detail)

    def test_version_compare(self):
        self.assertTrue(doctor.at_least("21.0.2", "21"))
        self.assertFalse(doctor.at_least("17.0.9", "21"))
        self.assertTrue(doctor.at_least("3.10", "3.9"))


class ConnectionsDoc(LintTest):
    def write(self, spec="env:HOME", required="yes"):
        self.p.path("connections.md").write_text(CONNECTIONS.format(spec=spec, required=required))

    def test_valid_document(self):
        self.write()
        self.assertClean()

    def test_invalid_spec(self):
        self.write(spec="tool:x; rm -rf /")
        self.assertRule("connections", text="not a doctor.py check spec")

    def test_required_must_be_yes_or_no(self):
        self.write(required="maybe")
        self.assertRule("connections", text="yes or no")

    def test_doctor_reads_the_document(self):
        self.write(spec="env:NO_SUCH_VAR_XYZ", required="no")
        res = subprocess.run([sys.executable, str(SCRIPTS / "doctor.py"), str(self.p.root)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout)  # optional failures do not fail
        self.assertIn("warn  env:NO_SUCH_VAR_XYZ", res.stdout)


class ConnectApproval(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def approve(self, spec):
        self.p.path("connections.md").write_text(CONNECTIONS.format(spec=spec, required="yes"))
        commit = self.p.commit("connections")
        say("/reforge approve")
        payload = {"tool_name": "Write", "tool_input": {
            "file_path": str(self.p.docs / "phases" / "04-connect" / "APPROVAL.md"),
            "content": APPROVAL.replace("phase: 01-map", "phase: 04-connect").format(commit=commit)}}
        res = subprocess.run([sys.executable, str(SCRIPTS / "gate.py")], input=json.dumps(payload),
                             capture_output=True, text=True)
        return res.returncode, res.stderr

    def test_blocked_while_a_required_connection_fails(self):
        code, err = self.approve("env:NO_SUCH_VAR_XYZ")
        self.assertEqual(code, 2, err)
        self.assertIn("required connection", err)

    def test_allowed_when_everything_passes(self):
        code, err = self.approve("env:HOME")
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()
