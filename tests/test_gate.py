"""Tests for skills/reforge/scripts/gate.py, the phase gate hook.

    python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_lint import ADR1, APPROVAL, ARCH_FIXTURE, Project

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "reforge" / "scripts"
GATE = SCRIPTS / "gate.py"
INTENT = SCRIPTS / "intent.py"


def say(prompt, session_id=None):
    """The user submits a prompt; the UserPromptSubmit hook sees it."""
    data = {"prompt": prompt, **({"session_id": session_id} if session_id else {})}
    subprocess.run([sys.executable, str(INTENT)], input=json.dumps(data),
                   capture_output=True, text=True, check=True)


def forget_intent():
    path = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "reforge" / "approve-intent.json"
    path.unlink(missing_ok=True)


class GateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.p = Project(Path(self._tmp.name))
        forget_intent()

    def tearDown(self):
        self._tmp.cleanup()

    def call(self, tool, rel, agent_id=None, session_id=None, **inp):
        path = rel if rel.startswith("/") else str(self.p.docs / rel)
        payload = {"tool_name": tool, "cwd": str(self.p.root),
                   "tool_input": {"file_path": path, **inp}}
        if agent_id:
            payload["agent_id"] = agent_id
        if session_id:
            payload["session_id"] = session_id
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
        self.p.approve(phase)


class OutsideReforge(GateTest):
    def test_file_outside_any_project(self):
        self.assertAllowed(self.write(str(Path(self._tmp.name) / "notes.md")))

    def test_sources_are_read_only(self):
        self.assertBlocked(self.write(str(self.p.root / "src" / "Other.java")), "only reads")

    def test_workspace_config_is_writable_inside_a_source(self):
        self.assertAllowed(self.write(str(self.p.root / ".reforge.yml"),
                                      (self.p.root / ".reforge.yml").read_text()))

    def test_other_tools_pass(self):
        self.assertAllowed(self.call("Read", "features/orders/as-is.md"))


class MapInProgress(GateTest):
    def test_map_documents_are_free(self):
        self.assertAllowed(self.edit("features/orders/as-is.md", "Handles orders.", "Handles all orders."))

    def test_architecture_waits_for_map(self):
        self.assertBlocked(self.write("features/shop/to-be.md"), "Map phase is not approved")
        self.assertBlocked(self.write("features/shop/prototypes/list.html"), "Map phase is not approved")
        self.assertBlocked(self.write("drivers.md"), "Map phase is not approved")
        self.assertBlocked(self.write(str(self.p.root / "new/docs/adr/0001-x.md")), "Map phase is not approved")

    def test_new_code_waits_for_connect(self):
        self.assertBlocked(self.write(str(self.p.root / "new" / "App.java")), "Connect phase is not approved")

    def test_worktrees_count_as_the_new_project(self):
        self.assertBlocked(self.write(str(self.p.root / ".worktrees" / "issue-1" / "App.java")),
                           "Connect phase is not approved")

    def test_status_and_handoff_are_free(self):
        self.assertAllowed(self.write("STATUS.md", "# Reforge status\n"))
        self.assertAllowed(self.write("phases/01-map/HANDOFF.md"))


class History(GateTest):
    def test_new_entry(self):
        self.assertAllowed(self.write("history/0003-new.md"))

    def test_committed_entry_is_frozen(self):
        self.assertBlocked(self.edit("history/0001-setup.md", "Use the defaults.", "Use custom."),
                           "committed history entry")

    def test_uncommitted_entry_can_be_finished(self):
        (self.p.docs / "history" / "0003-new.md").write_text("draft\n")
        self.assertAllowed(self.edit("history/0003-new.md", "draft", "final"))


class Shell(GateTest):
    def sh(self, command):
        payload = {"tool_name": "Bash", "cwd": str(self.p.root), "tool_input": {"command": command}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        return res.returncode, res.stderr

    def test_writes_to_documents_are_blocked(self):
        for cmd in ("cat > docs/reforge/features/orders/as-is.md <<'EOF'\nx\nEOF",
                    "echo more >> docs/reforge/STATUS.md",
                    "sed -i '' 's/a/b/' docs/reforge/STATUS.md",
                    "python3 - <<'EOF'\nopen('docs/reforge/x.md', 'w').write('x')\nEOF",
                    "cp /tmp/x.md docs/reforge/features/orders/as-is.md",
                    f"tee {self.p.docs}/STATUS.md < /tmp/x"):
            self.assertBlocked(self.sh(cmd), "Write or Edit tool")

    def test_reading_and_git_pass(self):
        for cmd in ("cat docs/reforge/STATUS.md",
                    "grep -rn foo docs/reforge 2>/dev/null",
                    "ls docs/reforge >/dev/null 2>&1",
                    "git add docs/reforge && git commit -m x",
                    f"python3 {SCRIPTS}/migrate.py . --apply",
                    f"python3 {SCRIPTS}/render.py . 01-map",
                    "mvn test > build.log"):
            self.assertAllowed(self.sh(cmd))

    def test_more_writes_to_documents_are_blocked(self):
        for cmd in ("find docs/reforge -name x.md -delete",
                    "ls docs/reforge | xargs rm",
                    "grep -rn foo src > docs/reforge/notes.md",
                    "python3 -c \"open('docs/reforge/x.md', 'w').write('x')\""):
            self.assertBlocked(self.sh(cmd), "Write or Edit tool")

    def test_searching_the_sources_is_not_a_write(self):
        """From a trial run: read-only searches were refused for words in
        their quoted pattern."""
        src = Path(self._tmp.name) / "old"   # a source outside the workspace: protected
        src.mkdir()
        cfg = self.p.root / ".reforge.yml"
        cfg.write_text(cfg.read_text().replace("path: .", f"path: {src}"))
        self.assertBlocked(self.sh(f"echo x > {src}/App.java"), "source 'app'")
        self.assertBlocked(self.sh(f"rm -rf {src}/x"), "source 'app'")
        for cmd in (f'grep -rn "length() > 500" {src}',
                    f'grep -rnE "rm -rf|cp " {src}',
                    f"grep -rn install {src}",
                    f"grep -rn token {src} > /tmp/hits.txt",
                    f"find {src} -name '*.java'"):
            self.assertAllowed(self.sh(cmd))

    def test_git_commands_that_change_files_are_blocked(self):
        for cmd in ("git checkout -- docs/reforge/STATUS.md",
                    "git restore docs/reforge/STATUS.md",
                    "git stash",
                    "git reset --hard HEAD~1",
                    f"git -C {self.p.root} apply /tmp/x.patch",
                    "git status && git checkout main"):
            self.assertBlocked(self.sh(cmd), "Write or Edit tool")

    def test_git_commands_that_leave_files_alone_pass(self):
        for cmd in ("git -C . log --oneline", "git diff HEAD", "git checkout -b reforge/next",
                    "git push origin main", f"git -C {self.p.root / 'new'} pull"):  # the new project
            self.assertAllowed(self.sh(cmd))

    def test_only_reforges_own_scripts_are_trusted(self):
        fake = Path(self._tmp.name) / "scripts" / "lint.py"
        self.assertBlocked(self.sh(f"python3 {fake} > docs/reforge/STATUS.md"), "Write or Edit tool")

    def test_outside_any_workspace_passes(self):
        payload = {"tool_name": "Bash", "cwd": self._tmp.name,
                   "tool_input": {"command": "echo x > notes.md"}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)


class OwnFiles(GateTest):
    """From a trial run: an agent blocked by the gate edited the gate to pass."""

    def test_workspace_session_cannot_edit_reforge(self):
        res = self.call("Write", str(GATE), content="# nothing\n")
        self.assertBlocked(res, "Reforge's own files")

    def test_workspace_session_cannot_edit_reforge_in_the_shell(self):
        payload = {"tool_name": "Bash", "cwd": str(self.p.root),
                   "tool_input": {"command": f"sed -i '' 's/a/b/' {GATE}"}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        self.assertBlocked((res.returncode, res.stderr), "Reforge's own files")

    def test_reforge_can_be_developed_outside_a_workspace(self):
        payload = {"tool_name": "Write", "cwd": self._tmp.name,
                   "tool_input": {"file_path": str(GATE), "content": "# nothing\n"}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)


class Approval(GateTest):
    def approval(self, commit="0" * 40):
        return APPROVAL.format(commit=commit)

    def test_approval_needs_the_users_command(self):
        commit = self.p.commit("clean")
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", self.approval(commit)),
                           "/reforge:approve")

    def test_other_prompts_do_not_count(self):
        commit = self.p.commit("clean")
        for prompt in ("approve it", "onaylıyorum", "/reforge:status", "please /reforge:approve", "/reforge approve"):
            say(prompt)
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", self.approval(commit)),
                           "/reforge:approve")

    def test_approval_allowed_after_the_command(self):
        commit = self.p.commit("clean")
        say("/reforge:approve")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", self.approval(commit)))

    def test_plugin_command_counts(self):
        commit = self.p.commit("clean")
        say("/approve")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", self.approval(commit)))

    def test_intent_expires(self):
        commit = self.p.commit("clean")
        say("/reforge:approve")
        path = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "reforge" / "approve-intent.json"
        data = json.loads(path.read_text())
        data["time"] -= 31 * 60
        path.write_text(json.dumps(data))
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", self.approval(commit)),
                           "/reforge:approve")

    def test_command_from_another_session_does_not_count(self):
        commit = self.p.commit("clean")
        say("/reforge:approve", session_id="other")
        res = self.call("Write", "phases/01-map/APPROVAL.md", session_id="this",
                        content=self.approval(commit))
        self.assertBlocked(res, "in this session")
        res = self.call("Write", "phases/01-map/APPROVAL.md", session_id="other",
                        content=self.approval(commit))
        self.assertAllowed(res)

    def test_one_command_approves_one_phase(self):
        commit = self.p.commit("clean")
        say("/reforge:approve")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", self.approval(commit)))
        # The same approval may be written again, e.g. after an interruption.
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", self.approval(commit)))
        self.assertBlocked(self.write("phases/02-architecture/APPROVAL.md", self.approval(commit)),
                           "already used")
        say("/reforge:approve")
        res = self.write("phases/02-architecture/APPROVAL.md", self.approval(commit))
        self.assertNotIn("already used", res[1])

    def test_blocked_approval_does_not_use_the_command(self):
        say("/reforge:approve")
        broken = self.p.docs / "features" / "orders" / "as-is.md"
        good = broken.read_text()
        broken.write_text("broken\n")
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", self.approval()), "lint reports")
        broken.write_text(good)
        res = self.write("phases/02-architecture/APPROVAL.md", self.approval())
        self.assertNotIn("already used", res[1])

    def test_documents_may_link_the_approval_being_written(self):
        """From a trial run: history entries linked APPROVAL.md before it existed,
        and the lint's broken-link errors blocked the approval itself."""
        entry = (self.p.docs / "history" / "0001-setup.md").read_text()
        (self.p.docs / "history" / "0001-setup.md").write_text(
            entry.rstrip() + "\n\nSee [the approval](../phases/01-map/APPROVAL.md).\n")
        commit = self.p.commit("clean")
        say("/reforge:approve")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", self.approval(commit)))

    def test_subagent_cannot_approve(self):
        commit = self.p.commit("clean")
        say("/reforge:approve")
        res = self.call("Write", "phases/01-map/APPROVAL.md", agent_id="agent-1",
                        content=self.approval(commit))
        self.assertBlocked(res, "subagent cannot record an approval")

    def test_approval_blocked_by_lint_errors(self):
        say("/reforge:approve")
        (self.p.docs / "features" / "orders" / "as-is.md").write_text("broken\n")
        self.assertBlocked(self.write("phases/01-map/APPROVAL.md", self.approval()), "lint reports")

    def test_changes_requested_needs_no_command(self):
        (self.p.docs / "features" / "orders" / "as-is.md").write_text("broken\n")
        text = self.approval().replace("status: approved", "status: changes-requested")
        self.assertAllowed(self.write("phases/01-map/APPROVAL.md", text))


class Secrets(GateTest):
    def test_known_format_is_blocked(self):
        key = "AIza" + "Sy" + "B" * 33
        self.assertBlocked(self.write("features/orders/as-is.md", f"Key: {key}\n"), "secret")

    def test_value_from_the_sources_is_blocked(self):
        (self.p.root / "src" / "application.yml").write_text("mail:\n  password: Tr0ub4dor-77\n")
        self.assertBlocked(self.write("features/orders/as-is.md", "SMTP uses Tr0ub4dor-77.\n"),
                           "sources' configuration")

    def test_reference_to_the_variable_is_fine(self):
        self.assertAllowed(self.edit("features/orders/as-is.md", "Handles orders.",
                                     "Reads `${SMTP_PASSWORD}` at `src/OrderController.java:3`."))

    def test_worktree_code_is_checked(self):
        self.assertBlocked(self.write(str(self.p.root / ".worktrees" / "issue-1" / "key.pem"),
                                      "-----BEGIN PRIVATE KEY-----\n"), "secret")

    def test_new_project_code_is_checked(self):
        self.assertBlocked(self.write(str(self.p.root / "new" / "docs" / "adr" / "0001-x.md"),
                                      "-----BEGIN PRIVATE KEY-----\n"), "secret")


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
        self.p.approve_map_and_add_architecture()
        self.approve("02-architecture")

    def adr(self, name):
        return str(self.p.root / "new" / "docs" / "adr" / name)

    def test_adr_status_may_change(self):
        self.assertAllowed(self.call("Edit", str(self.p.path(ADR1)),
                                     old_string="status: proposed", new_string="status: superseded-by-0002"))

    def test_adr_body_is_frozen(self):
        self.assertBlocked(self.call("Edit", str(self.p.path(ADR1)),
                                     old_string="Orders becomes shop.", new_string="Orders stays."),
                           "accepted in the Architecture phase")

    def test_new_adr_is_allowed(self):
        self.assertAllowed(self.write(self.adr("0002-new.md")))

    def test_adr_index_is_allowed(self):
        self.assertAllowed(self.write(self.adr("README.md"), "# ADRs\n"))

    def test_unlisted_adr_is_not_frozen(self):
        adr = "---\nid: 0003\nstatus: proposed\n---\n# Plan decision\n"
        (self.p.root / "new" / "docs" / "adr" / "0003-plan-decision.md").write_text(adr)
        self.assertAllowed(self.call("Edit", self.adr("0003-plan-decision.md"),
                                     old_string="# Plan decision", new_string="# Plan decision v2"))

    def test_new_architecture_doc_after_approval_is_blocked(self):
        self.assertBlocked(self.write("features/extra/to-be.md"), "approved in the Architecture phase")

    def test_prototype_after_approval_is_blocked(self):
        self.assertBlocked(self.write("features/shop/prototypes/list.html"), "approved in the Architecture phase")

    def test_plan_opens(self):
        self.assertAllowed(self.write("features/shop/plan.md"))

    def test_adr_in_a_worktree_is_frozen_too(self):
        accepted = self.p.path(ADR1)
        copy = self.p.root / ".worktrees" / "issue-1" / "docs" / "adr" / accepted.name
        copy.parent.mkdir(parents=True)
        copy.write_text(accepted.read_text())
        self.assertBlocked(self.call("Edit", str(copy), old_string="Orders becomes shop.",
                                     new_string="Orders stays."),
                           "accepted in the Architecture phase")
        self.assertBlocked(self.write(str(copy.with_name("0001-renamed.md")), "# Other\n"),
                           "accepted in the Architecture phase")

    def test_status_change_in_a_worktree_is_left_to_the_connect_rule(self):
        copy = self.p.root / ".worktrees" / "issue-1" / "docs" / "adr" / self.p.path(ADR1).name
        copy.parent.mkdir(parents=True)
        copy.write_text(self.p.path(ADR1).read_text())
        self.assertBlocked(self.call("Edit", str(copy), old_string="status: proposed",
                                     new_string="status: superseded-by-0002"), "Connect phase")

    def test_new_code_still_waits_for_connect(self):
        self.assertBlocked(self.write(str(self.p.root / "new" / "App.java")), "Connect phase")


class ConnectPermissions(GateTest):
    """From the end-to-end run: Connect is told to write Build's permissions into
    the new project, which the gate refused until Connect was approved."""

    def test_permissions_file_opens_after_plan(self):
        settings = str(self.p.root / "new" / ".claude" / "settings.local.json")
        ignore = str(self.p.root / "new" / ".gitignore")
        self.p.approve_map_and_add_architecture()
        self.approve("02-architecture")
        self.assertBlocked(self.write(settings, "{}\n"), "Connect phase")
        self.approve("03-plan")
        self.assertAllowed(self.write(settings, "{}\n"))
        self.assertAllowed(self.write(ignore, ".claude/settings.local.json\n"))
        self.assertBlocked(self.write(str(self.p.root / "new" / "App.java")), "Connect phase")


class BranchRules(GateTest):
    """The new project's main branch changes only through pull requests once
    Platform is approved; force pushes are refused at any time."""

    def setUp(self):
        super().setUp()
        self.p.approve_map_and_add_architecture()
        for phase in ("02-architecture", "03-plan", "04-connect"):
            self.approve(phase)
        self.new = self.p.root / "new"
        for cmd in (["git", "init", "-q", "-b", "main"], ["git", "config", "user.email", "t@example.com"],
                    ["git", "config", "user.name", "T"], ["git", "commit", "-q", "--allow-empty", "-m", "init"]):
            subprocess.run(cmd, cwd=self.new, check=True, capture_output=True)
        self.wt = self.p.root / ".worktrees" / "issue-1"
        subprocess.run(["git", "worktree", "add", "-q", str(self.wt), "-b", "issue/1"],
                       cwd=self.new, check=True, capture_output=True)

    def sh(self, command, cwd=None):
        payload = {"tool_name": "Bash", "cwd": str(cwd or self.p.root), "tool_input": {"command": command}}
        res = subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload),
                             capture_output=True, text=True)
        return res.returncode, res.stderr

    def test_force_push_is_refused_at_any_time(self):
        self.assertBlocked(self.sh("git -C new push --force origin issue/1"), "force push")
        self.assertBlocked(self.sh("git push --force-with-lease", self.wt), "force push")
        self.assertBlocked(self.sh("git push origin +issue/1", self.wt), "force push")

    def test_platform_may_commit_and_push_main(self):
        self.assertAllowed(self.sh("git commit -m skeleton", self.new))
        self.assertAllowed(self.sh("git push -u origin main", self.new))

    def test_after_platform_main_changes_only_through_pull_requests(self):
        self.approve("05-platform")
        for cmd, cwd in (("git commit -m fix", self.new),
                         ("git -C new merge issue/1", None),
                         ("git add -A && git commit -m x", self.new),
                         ("git push origin main", self.wt),
                         ("git push origin HEAD:main", self.wt),
                         ("git push origin issue/1:refs/heads/main", self.wt),
                         ("git push", self.new),
                         ("git push --all origin", self.wt)):
            self.assertBlocked(self.sh(cmd, cwd), "main")

    def test_after_platform_issue_branches_pass(self):
        self.approve("05-platform")
        for cmd, cwd in (("git commit -m 'add orders'", self.wt),
                         ("git push -u origin issue/1", self.wt),
                         ("git push", self.wt),
                         ("git -C new fetch && git -C new pull", None),
                         ("gh pr merge 3 --squash", self.wt),
                         ("git merge --abort", self.new),
                         ("git commit -m 'docs for build'", None)):
            self.assertAllowed(self.sh(cmd, cwd))

    def test_main_branch_name_comes_from_the_config(self):
        cfg = self.p.root / ".reforge.yml"
        cfg.write_text(cfg.read_text() + "build:\n  main_branch: trunk\n")
        self.approve("05-platform")
        self.assertAllowed(self.sh("git commit -m x", self.new))
        self.assertBlocked(self.sh("git push origin issue/1:trunk", self.wt), "trunk")


if __name__ == "__main__":
    unittest.main()
