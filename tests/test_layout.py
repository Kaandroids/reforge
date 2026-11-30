"""The separate layout: the old system, the Reforge workspace and the new project
are three folders, each its own git repository.

    python3 -m unittest discover -s tests
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_lint import APPROVAL, ARCH_FIXTURE, MAP_FIXTURE, run

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"

CONFIG = """version: 4
project_name: shop
doc_language: en
docs_dir: docs/reforge
sources:
  - name: app
    path: ../old-app
    url: none
    commit: {commit}
new_project: ../shop-next
adr_dir: docs/adr
workspace_branch: main
new_project_branch: main
"""


def git_repo(path: Path) -> None:
    run(["git", "init", "-q"], path)
    run(["git", "config", "user.email", "test@example.com"], path)
    run(["git", "config", "user.name", "Tester"], path)


def commit(path: Path, message: str) -> str:
    run(["git", "add", "-A"], path)
    run(["git", "commit", "-q", "--allow-empty", "-m", message], path)
    return run(["git", "rev-parse", "HEAD"], path).stdout.strip()


class SeparateLayout(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.src, self.ws, self.new = base / "old-app", base / "shop-reforge", base / "shop-next"
        self.config_dir = base / "claude"
        for d in (self.src, self.ws, self.new):
            d.mkdir()
            git_repo(d)
        shutil.copytree(MAP_FIXTURE / "src", self.src / "src")
        self.src_commit = commit(self.src, "old system")
        shutil.copytree(MAP_FIXTURE / "docs", self.ws / "docs")
        (self.ws / ".reforge.yml").write_text(CONFIG.format(commit=self.src_commit))
        commit(self.ws, "setup")
        self.docs = self.ws / "docs" / "reforge"
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.config_dir)}
        subprocess.run([sys.executable, str(SCRIPTS / "register.py"), str(self.ws)],
                       env=self.env, check=True, capture_output=True)

    def tearDown(self):
        self._tmp.cleanup()

    def lint(self):
        res = subprocess.run([sys.executable, str(SCRIPTS / "lint.py"), str(self.ws)],
                             capture_output=True, text=True)
        return res.returncode, res.stdout

    def gate(self, path, content="x\n", tool="Write", **extra):
        inp = {"file_path": str(path), "content": content} if tool == "Write" else {"file_path": str(path), **extra}
        res = subprocess.run([sys.executable, str(SCRIPTS / "gate.py")], env=self.env,
                             input=json.dumps({"tool_name": tool, "tool_input": inp}),
                             capture_output=True, text=True)
        return res.returncode, res.stderr

    def approve(self, phase, new_commit=None):
        ws_commit = commit(self.ws, f"docs for {phase}")
        text = APPROVAL.replace("phase: 01-map", f"phase: {phase}").format(commit=ws_commit)
        if new_commit:
            text = text.replace(f"| Commit | {ws_commit} |",
                                f"| Commit | {ws_commit} |\n| New project commit | {new_commit} |")
        target = self.docs / "phases" / phase / "APPROVAL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        commit(self.ws, f"approve {phase}")

    def add_architecture(self):
        """Architecture documents in the workspace, the ADR in the new project."""
        shutil.copytree(ARCH_FIXTURE / "docs", self.ws / "docs", dirs_exist_ok=True)
        shutil.copytree(ARCH_FIXTURE / "new", self.new, dirs_exist_ok=True)
        # Workspace links point at ../../new/...; here the new project is ../shop-next.
        for f in self.docs.rglob("*.md"):
            t = f.read_text()
            f.write_text(t.replace("../../../../new/docs/adr/", "../../../../../shop-next/docs/adr/")
                          .replace("../../../new/docs/adr/", "../../../../shop-next/docs/adr/")
                          .replace("../../new/docs/adr/", "../../../shop-next/docs/adr/"))

    def test_clean(self):
        code, out = self.lint()
        self.assertEqual(code, 0, out)

    def test_source_moved_since_mapping(self):
        (self.src / "src" / "New.java").write_text("x\n")
        commit(self.src, "later change")
        code, out = self.lint()
        self.assertIn("[sources] source 'app' moved", out)
        self.assertEqual(code, 0, out)  # a warning, not an error

    def test_source_is_read_only_through_the_registry(self):
        code, err = self.gate(self.src / "src" / "OrderController.java")
        self.assertEqual(code, 2, err)
        self.assertIn("only reads", err)

    def test_shell_write_to_a_source_is_blocked(self):
        payload = {"tool_name": "Bash", "cwd": str(self.ws),
                   "tool_input": {"command": f"echo x > {self.src}/src/OrderController.java"}}
        res = subprocess.run([sys.executable, str(SCRIPTS / "gate.py")], env=self.env,
                             input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIn("source 'app'", res.stderr)

    def test_unregistered_files_are_free(self):
        code, err = self.gate(Path(self._tmp.name) / "elsewhere.txt")
        self.assertEqual(code, 0, err)

    def test_adr_in_new_project_waits_for_map(self):
        code, err = self.gate(self.new / "docs" / "adr" / "0001-x.md")
        self.assertEqual(code, 2, err)
        self.assertIn("Map phase is not approved", err)

    def test_architecture_with_adrs_in_the_new_project(self):
        self.approve("01-map")
        code, err = self.gate(self.new / "docs" / "adr" / "0001-x.md")
        self.assertEqual(code, 0, err)
        self.add_architecture()
        code, out = self.lint()
        self.assertEqual(code, 0, out)

        new_commit = commit(self.new, "adrs")
        self.approve("02-architecture", new_commit)
        code, out = self.lint()
        self.assertEqual(code, 0, out)

        adr = self.new / "docs" / "adr" / "0001-merge-orders-into-shop.md"
        code, err = self.gate(adr, tool="Edit", old_string="Orders becomes shop.", new_string="No.")
        self.assertEqual(code, 2, err)

        adr.write_text(adr.read_text().replace("Orders becomes shop.", "No."))
        code, out = self.lint()
        self.assertIn("changed after phase 02-architecture", out)

    def test_approval_needs_the_new_project_commit(self):
        self.approve("01-map")
        self.add_architecture()
        commit(self.new, "adrs")
        self.approve("02-architecture")  # no new project commit recorded
        code, out = self.lint()
        self.assertIn("no 'New project commit' hash", out)

    def test_render_reaches_the_new_project(self):
        self.approve("01-map")
        self.add_architecture()
        res = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), str(self.ws), "02-architecture"],
                             capture_output=True, text=True, check=True)
        html = Path(res.stdout.strip()[len("file://"):]).read_text()
        self.assertIn('"../shop-next/docs/adr/0001-merge-orders-into-shop.md"', html)


if __name__ == "__main__":
    unittest.main()


class SectionReferences(unittest.TestCase):
    """Instructions that send the reader to a section ("Lint" in `router.md`)
    point to a section that exists. A trial run found phases still sending
    readers to sections moved out of SKILL.md."""

    def test_every_section_reference_resolves(self):
        root = Path(__file__).resolve().parent.parent
        skill = root / "skills" / "reforge"
        homes = [skill, skill / "templates", skill / "phases", root / "agents"]
        files = [*root.glob("agents/*.md"), *skill.rglob("*.md")]
        missing = []
        for f in files:
            text = f.read_text(encoding="utf-8")
            for m in re.finditer(r'"([^"\n]{3,60})"\s+in\s+`([\w./-]+\.md)`', text):
                section, name = m.group(1), m.group(2)
                target = next((h / name for h in homes if (h / name).is_file()), None)
                headings = re.findall(r"^#+\s+(.*)$", target.read_text(encoding="utf-8"), re.M) if target else []
                if not any(section in h for h in headings):
                    line = text.count("\n", 0, m.start()) + 1
                    missing.append(f"{f.relative_to(root)}:{line}: \"{section}\" in {name}")
        self.assertEqual(missing, [])
