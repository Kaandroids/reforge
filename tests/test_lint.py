"""Tests for skills/reforge/scripts/lint.py.

    python3 -m unittest discover -s tests

Each test copies the fixture project into a temporary git repository, breaks
one rule and checks that the lint reports it under the expected rule id.
"""

import atexit
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Keep the tests away from the real Claude config: registry, caches, intent.
_CONFIG = tempfile.TemporaryDirectory()
atexit.register(_CONFIG.cleanup)
os.environ["CLAUDE_CONFIG_DIR"] = _CONFIG.name
LINT = HERE.parent / "skills" / "reforge" / "scripts" / "lint.py"
MAP_FIXTURE = HERE / "fixture"
ARCH_FIXTURE = HERE / "fixture-architecture"
PLAN_FIXTURE = HERE / "fixture-plan"
ADR1 = "new/docs/adr/0001-merge-orders-into-shop.md"
ADR_INDEX = "new/docs/adr/README.md"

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
        self.approve("01-map")
        self.overlay(ARCH_FIXTURE)

    def approve(self, phase):
        commit = self.commit(f"docs for {phase}")
        target = self.docs / "phases" / phase / "APPROVAL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(APPROVAL.replace("phase: 01-map", f"phase: {phase}").format(commit=commit))
        self.commit(f"approve {phase}")

    def overlay(self, fixture):
        shutil.copytree(fixture, self.root, dirs_exist_ok=True)

    def add_plan(self):
        self.approve_map_and_add_architecture()
        self.approve("02-architecture")
        self.edit(ADR1, "status: proposed", "status: accepted")
        self.overlay(PLAN_FIXTURE)

    def path(self, rel):
        return self.root / rel if rel.startswith("new/") else self.docs / rel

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
        # Test projects have no remote; the backup warning has its own tests.
        findings = [f for f in findings if f[3] != "backup"]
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

    def test_finding_needs_evidence(self):
        self.p.edit("phases/01-map/findings.md", "| applied | `src/OrderController.java:5` |",
                    "| applied | checked |")
        self.assertRule("findings", text="without evidence")

    def test_unsettled_finding_needs_no_evidence(self):
        self.p.edit("phases/01-map/findings.md", "| applied | `src/OrderController.java:5` |",
                    "| unsettled | only visible at runtime |")
        self.assertClean()

    def test_finding_outcome_is_checked(self):
        self.p.edit("phases/01-map/findings.md", "| applied |", "| done |")
        self.assertRule("findings", text="not one of")

    def test_missing_findings_record_is_a_warning(self):
        self.p.path("phases/01-map/findings.md").unlink()
        self.assertRule("findings", level="warning", text="not recorded")

    def test_missing_section(self):
        self.p.edit("features/orders/as-is.md", "## Open questions\n\nNone.\n", "")
        self.assertRule("sections", text="Open questions")

    def test_empty_section(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "<!-- nothing -->")
        self.assertRule("empty-section", text="Purpose")

    def test_empty_table_counts_as_empty(self):
        self.p.edit("features/orders/as-is.md",
                    "| orders | read / write | orders | name, delivery address | `src/OrderController.java:20-25` |", "| | | | | |")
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
        self.p.edit("features/orders/as-is.md", "## Open questions",
                    "```mermaid\nflowchart LR\n  a --> b\n```\n\n## Open questions")
        self.assertRule("diagram", text="exactly one")

    def test_too_many_nodes(self):
        edges = "\n".join(f"  n{i}[N{i}] --> n{i + 1}[N{i + 1}]" for i in range(13))
        self.p.edit("features/orders/as-is.md", "  api([POST /orders]) --> svc[Service]", edges)
        self.assertRule("diagram", text="17 nodes")

    def test_bad_state(self):
        self.p.edit("features/orders/as-is.md", "| defect |", "| bug |")
        self.assertRule("behaviour", text="state 'bug'")

    def test_duplicate_behaviour_id(self):
        self.p.edit("features/orders/as-is.md", "| B2 |", "| B1 |")
        self.assertRule("behaviour", text="used twice")

    def test_behaviour_table_without_state(self):
        self.p.edit("features/orders/as-is.md", "| Evidence | State |", "| Evidence | Status |")
        self.assertRule("behaviour", text="ID and State")

    def test_history_gap(self):
        self.p.path("history/0002-feature-list.md").rename(self.p.path("history/0004-feature-list.md"))
        self.assertRule("history", text="out of sequence")

    def test_history_entry_missing_section(self):
        self.p.edit("history/0002-feature-list.md", '## User said\n\n"ok"\n\n', "")
        self.assertRule("sections", text="User said")

    def test_unknown_history_reference(self):
        self.p.edit("phases/01-map/README.md", "agreed in H0002", "agreed in H0009")
        self.assertRule("history", text="H0009")

    def test_committed_history_entry_is_immutable(self):
        self.p.edit("history/0001-setup.md", "Use the defaults.", "Use custom settings.")
        self.assertRule("history", text="committed history entry was changed")

    def test_new_history_entry_is_fine(self):
        text = self.p.path("history/0002-feature-list.md").read_text().replace("id: 0002", "id: 0003")
        self.p.path("history/0003-another.md").write_text(text)
        self.assertClean()

    def test_placeholder_is_a_warning(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles <name>.")
        self.assertRule("placeholder", level="warning")

    def test_max_agents_must_be_a_number_or_none(self):
        cfg = self.p.root / ".reforge.yml"
        cfg.write_text(cfg.read_text() + "max_agents: two\n")
        self.assertRule("settings", text="max_agents")
        cfg.write_text(cfg.read_text().replace("max_agents: two", "max_agents: 3"))
        self.assertClean()

    def test_quoted_text_is_not_a_placeholder(self):
        """From the first real run: messages and UI texts quoted in a row."""
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    'Returns "Letter not found: <id>" and greets with „Willkommen, <ad>“.')
        self.assertClean()

    def test_html_element_names_are_not_placeholders(self):
        """From the end-to-end run: a design names <style> and quotes a message
        template "<label> must be" across a line break."""
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    'Handles orders; no <style> elements; errors read "<label> must be\ntext".')
        self.assertClean()

    def test_code_span_across_a_line_break_is_not_a_placeholder(self):
        """From the end-to-end run: design documents wrap inline code, with
        escaped backticks inside it."""
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    "Handles orders; exits with `Error: <message>. Nothing\nwas changed` and calls "
                    "`api(\\`/orders/${id}/<action>\\`)`.")
        self.assertClean()

    def test_placeholder_after_a_wrapped_code_span_is_found(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    "Handles orders; `one\nspan` and then <name>.")
        self.assertRule("placeholder", level="warning", text="<name>")

    def test_file_option_shows_one_document(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Handles <name>.")
        lint = [sys.executable, str(LINT), str(self.p.root), "--file"]
        res = subprocess.run([*lint, str(self.p.path("features/orders/as-is.md"))],
                             capture_output=True, text=True)
        self.assertIn("[placeholder]", res.stdout)
        res = subprocess.run([*lint, str(self.p.path("STATUS.md"))], capture_output=True, text=True)
        self.assertNotIn("[placeholder]", res.stdout)

    def test_placeholder_in_frontmatter_is_an_error(self):
        self.p.edit("features/orders/as-is.md", "date: 2026-11-23", "date: <YYYY-MM-DD>")
        self.assertRule("placeholder")


class Secrets(LintTest):
    SECRET = "Tr0ub4dor-77"

    def setUp(self):
        super().setUp()
        (self.p.root / "src" / "application.yml").write_text(
            f"spring:\n  mail:\n    password: {self.SECRET}\n  ai:\n    key: ${{GEMINI_KEY:AIza{'C' * 35}}}\n")

    def test_value_from_the_sources(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", f"Mails with `{self.SECRET}`.")
        self.assertRule("secrets", text="sources' configuration")

    def test_spring_default_value(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", f"Key AIza{'C' * 35} is used.")
        self.assertRule("secrets")

    def test_secret_inside_a_code_block(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    f"Handles orders.\n\n```yaml\npassword: {self.SECRET}\n```")
        self.assertRule("secrets")

    def test_credentials_in_a_url(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Uses postgres://app:Xy9pQ2r@db/x.")
        self.assertRule("secrets", text="credentials in a URL")

    def test_placeholders_are_fine(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.",
                    "Uses postgres://app:${DB_PASSWORD}@db/x and `spring.mail.password` from `SMTP_PASSWORD`.")
        self.assertClean()

    def test_generic_assignment_is_a_warning(self):
        self.p.edit("features/orders/as-is.md", "Handles orders.", "Example: api_key = abc123def456.")
        self.assertRule("secrets", level="warning")

    def test_cache_holds_hashes_only(self):
        self.p.lint()
        caches = list((Path(os.environ["CLAUDE_CONFIG_DIR"]) / "reforge" / "cache").glob("*.json"))
        self.assertTrue(caches)
        for c in caches:
            self.assertNotIn(self.SECRET, c.read_text())

    def test_issue_body_check(self):
        body = self.p.root / "issue.md"
        body.write_text(f"Configure the mailer with {self.SECRET}.\n")
        res = subprocess.run([sys.executable, str(LINT.parent / "leaks.py"), str(self.p.root), str(body)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertNotIn(self.SECRET, res.stdout)


class Backup(LintTest):
    def warnings(self):
        code, findings, out = self.p.lint()
        return [f[4] for f in findings if f[3] == "backup"]

    def test_no_remote(self):
        self.assertIn("no git remote", " ".join(self.warnings()))

    def test_pushed_workspace_is_quiet(self):
        bare = self.p.root.parent / "remote.git"
        run(["git", "init", "-q", "--bare", str(bare)], self.p.root)
        run(["git", "remote", "add", "origin", str(bare)], self.p.root)
        run(["git", "push", "-q", "-u", "origin", "HEAD"], self.p.root)
        self.assertEqual(self.warnings(), [])
        self.p.commit("later")
        self.assertIn("1 unpushed commit", " ".join(self.warnings()))

    def test_backup_is_a_warning_only(self):
        code, findings, out = self.p.lint()
        self.assertEqual(code, 0, out)


class ArchitecturePhase(LintTest):
    def setUp(self):
        super().setUp()
        self.p.approve_map_and_add_architecture()

    def test_valid_architecture_is_clean(self):
        self.assertClean()

    def test_answered_question_left_waiting_after_approval(self):
        """From a trial run: approved phases still listed answered questions."""
        progress = self.p.path("phases/01-map/progress.md")
        progress.write_text(progress.read_text().replace("None.", "Six questions wait for answers.")
                            if progress.exists() else
                            "---\nphase: 01-map\nstatus: done\nupdated: 2026-11-26 10:00\n---\n"
                            "# Map: progress\n\n## Steps\n\nNone.\n\n## Work items\n\nNone.\n\n"
                            "## Waiting for the user\n\nSix questions wait for answers.\n")
        self.assertRule("waiting", level="warning", text="still holds a question")

    def test_parity_row_citing_an_unrelated_behaviour(self):
        """From a trial run: a to-be cited B36 (microphone errors) for a stuck request."""
        self.p.edit("features/shop/to-be.md", "| Trims input | orders#B2 |",
                    "| Trims input before storing it | orders#B1 |")
        self.assertRule("citation", level="warning", text="orders#B1")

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
        s = self.p.path("improvements.md").read_text()
        self.p.path("improvements.md").write_text(
            "\n".join(l for l in s.splitlines() if not l.startswith("| I1 ")) + "\n")
        self.assertRule("improvements", text="orders#B1 is a defect")

    def test_improvement_cites_unknown_behaviour(self):
        self.p.edit("improvements.md", "| orders#B1 |", "| orders#B9 |")
        self.assertRule("improvements", text="orders#B9 does not exist")

    def test_undecided_improvement_in_review(self):
        self.p.edit("improvements.md", "| adopt |", "| |")
        self.assertRule("improvements", text="no decision")

    def test_decision_without_adr(self):
        self.p.edit("improvements.md", "| [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |", "| |")
        self.assertRule("improvements", text="links no project ADR")

    def test_rejected_improvement_needs_no_adr(self):
        self.p.edit("improvements.md", "| adopt | shop | [H0003](history/0003-improvements.md) | [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |",
                    "| reject | shop | [H0003](history/0003-improvements.md) | |")
        self.p.edit("features/shop/to-be.md", "| Auth | 403 | 401 | orders#B1 | I1 |", "| Auth | 403 | 403 | orders#B1 | H0003 |")
        self.assertClean()

    def test_decision_without_history(self):
        self.p.edit("improvements.md", "| [H0003](history/0003-improvements.md) |", "| |")
        self.assertRule("improvements", text="links no history entry")

    def test_adr_links_the_workspace(self):
        self.p.edit(ADR1, "Orders becomes shop.", "Orders becomes shop, see [map](../../../docs/reforge/features/orders/as-is.md).")
        self.assertRule("adr-standalone", text="outside the new project")

    def test_adr_uses_workspace_ids(self):
        self.p.edit(ADR1, "The code must be easy to maintain.", "Serves D1 and fixes orders#B1 (H0003).")
        code, findings, out = self.p.lint()
        hits = {f[4].split("id ")[1].split(";")[0] for f in findings if f[3] == "adr-standalone"}
        self.assertEqual(hits, {"D1", "orders#B1", "H0003"}, out)

    def test_adr_names_the_workspace(self):
        self.p.edit(ADR1, "Orders becomes shop.", "Orders becomes shop as decided in docs/reforge.")
        self.assertRule("adr-standalone", text="refers to the Reforge workspace")

    def test_adr_frontmatter_phase(self):
        self.p.edit(ADR1, "supersedes: none", "supersedes: none\nphase: 02-architecture")
        self.assertRule("adr-standalone", text="'phase'")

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
                    "| Trimming | orders#B2 | not needed | [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |")
        self.assertClean()

    def test_adr_missing_from_index(self):
        shutil.copy(self.p.path(ADR1), self.p.path("new/docs/adr/0002-second.md"))
        self.p.edit("new/docs/adr/0002-second.md", "id: 0001", "id: 0002")
        self.assertRule("adr-index", text="ADR 0002")

    def test_adr_index_status_mismatch(self):
        self.p.edit(ADR_INDEX, "| proposed |", "| accepted |")
        self.assertRule("adr-index", text="'accepted'")

    def test_adr_bad_file_name(self):
        shutil.move(self.p.path(ADR1), self.p.path("new/docs/adr/1-Merge.md"))
        self.assertRule("adr", text="NNNN-kebab-case")

    def test_accepted_adr_without_approval(self):
        self.p.edit(ADR1, "status: proposed", "status: accepted")
        self.p.edit(ADR_INDEX, "| proposed |", "| accepted |")
        self.assertRule("adr", text="has no approval")

    def test_accepted_adr_not_on_any_review_page(self):
        shutil.copy(self.p.path(ADR1), self.p.path("new/docs/adr/0002-second.md"))
        self.p.edit("new/docs/adr/0002-second.md", "id: 0001", "id: 0002")
        self.p.edit("new/docs/adr/0002-second.md", "status: proposed", "status: accepted")
        with open(self.p.path(ADR_INDEX), "a") as fh:
            fh.write("| [0002](0002-second.md) | Second | accepted | shop |\n")
        self.assertRule("adr", text="no phase review page lists it")

    def test_to_be_without_adr(self):
        self.p.edit("features/shop/to-be.md",
                    "- [ADR 0001](../../../../new/docs/adr/0001-merge-orders-into-shop.md): rename", "None.")
        self.assertRule("adr", text="links no project ADR")

    def test_adr_superseded_by_missing(self):
        self.p.edit(ADR1, "status: proposed", "status: superseded-by-0007")
        self.p.edit(ADR_INDEX, "| proposed |", "| superseded-by-0007 |")
        self.assertRule("adr", text="0007")


class PlanPhase(LintTest):
    def setUp(self):
        super().setUp()
        self.p.add_plan()

    def test_valid_plan_is_clean(self):
        self.assertClean()

    def test_mostly_small_issues_is_a_warning(self):
        rows = "".join(f"| shop-{n} | Part {n} | M2 | orders#B2 | - | S |\n" for n in range(3, 9))
        self.p.edit("features/shop/plan.md", "| shop-2 | Rules | M2 | orders#B2 | shop-1, notify-1 | M |\n",
                    "| shop-2 | Rules | M2 | orders#B2 | shop-1, notify-1 | M |\n" + rows)
        self.assertRule("issue-size", level="warning", text="aim for M")

    def test_behaviour_not_covered(self):
        self.p.edit("features/shop/plan.md", "| orders#B2 |", "| |")
        self.assertRule("plan-coverage", text="orders#B2")

    def test_adopted_improvement_not_covered(self):
        self.p.edit("features/shop/plan.md", "orders#B1, I1", "orders#B1")
        self.assertRule("plan-coverage", text="I1")

    def test_unknown_milestone(self):
        self.p.edit("features/shop/plan.md", "| M2 |", "| M9 |")
        self.assertRule("plan", text="'M9'")

    def test_bad_issue_id(self):
        self.p.edit("features/shop/plan.md", "| shop-1 | Endpoint", "| cart-1 | Endpoint")
        self.assertRule("plan", text="not shop-<number>")

    def test_unknown_dependency(self):
        self.p.edit("features/shop/plan.md", "shop-1, notify-1", "shop-1, notify-7")
        self.assertRule("plan", text="notify-7")

    def test_dependency_cycle(self):
        self.p.edit("features/notify/plan.md", "| notify-1 | Endpoint | M1 | mail#B1 | - |",
                    "| notify-1 | Endpoint | M1 | mail#B1 | notify-2 |")
        self.assertRule("plan", text="dependency cycle")

    def test_bad_merge_value(self):
        self.p.edit("features/notify/plan.md", "| M | user |", "| M | maybe |")
        self.assertRule("plan", text="Merge 'maybe' is not user or auto")

    def test_bad_design_review_value(self):
        self.p.edit("roadmap.md", "| shop | auto |", "| shop | always |")
        self.assertRule("plan", text="Design review 'always' is not user or auto")

    def test_issue_without_details(self):
        self.p.edit("features/shop/plan.md", "### shop-2: Rules", "### Rules")
        self.assertRule("plan", text="shop-2 has no subsection")

    def test_issue_without_acceptance_criteria(self):
        self.p.edit("features/shop/plan.md", "- **Acceptance criteria:**\n  - [ ] rules hold", "- **Done:** yes")
        self.assertRule("plan", text="no acceptance criteria")

    def test_plan_without_adr(self):
        self.p.edit("features/shop/plan.md", "- [ADR 0002](../../../../new/docs/adr/0002-notify-first.md): order", "None.")
        self.assertRule("plan", text="links no project ADR")

    def test_feature_without_plan(self):
        (self.p.path("features/notify/plan.md")).unlink()
        self.p.edit("roadmap.md", "| 1 | [notify](features/notify/plan.md) |", "| 1 | notify |")
        self.assertRule("plan", text="'notify' has no plan.md")

    def test_plan_changed_after_approval(self):
        self.p.approve("03-plan")
        self.p.edit("features/shop/plan.md", "Build as in", "Build roughly as in")
        self.assertRule("approval", text="changed after phase 03-plan")


DESIGN = """---
milestone: M1
status: accepted
date: 2026-11-23
---
# Foundation: technical design

## Scope

The notify module.

## Modules and responsibilities

notify.

## Diagram

```mermaid
flowchart LR
  api([POST /notify]) --> svc[NotifyService]
```

## Interfaces

POST /notify.

## Data

None.

## Error handling and edge cases

None.

## Testing approach

Unit tests.

## Decisions

None.

## Open questions

None.
"""

MILESTONE = """---
milestone: M1
status: in-review
date: 2026-11-23
---
# M1: Foundation

## Summary

Notify works.

## Technical design

Accepted.

## Issues

| Plan ID | Tracker | Pull request | Status | Review rounds |
|---|---|---|---|---|
{rows}

## Parity covered

| Behaviour | Test | Status |
|---|---|---|
| mail#B1 | `src/test/NotifyTest.java` | passing |

## End-to-end check

None; the milestone has no user interface.

## Unsettled review findings

None.

## Deviations from the plan

None.

## Open items

None.
"""


class Increments(LintTest):
    def setUp(self):
        super().setUp()
        self.p.add_plan()

    def test_valid_increments(self):
        self.assertClean()

    def test_feature_in_two_increments(self):
        self.p.edit("roadmap.md", "| R2 | shop |", "| R2 | shop, notify |")
        self.assertRule("increments", text="'notify' is in both R1 and R2")

    def test_feature_in_no_increment(self):
        self.p.edit("roadmap.md", "| R2 | shop |", "| R2 | |")
        self.assertRule("increments", text="'shop' is in no increment")

    def test_unknown_milestone(self):
        self.p.edit("roadmap.md", "| R2 | shop | M2 |", "| R2 | shop | M2, M7 |")
        self.assertRule("increments", text="'M7'")

    def test_big_bang_is_none(self):
        text = self.p.path("roadmap.md").read_text()
        a, b = text.index("## Increments"), text.index("## Milestones")
        self.p.path("roadmap.md").write_text(text[:a] + "## Increments\n\nNone.\n\n" + text[b:])
        self.assertClean()

    def test_increment_report_needs_accepted_milestones(self):
        d = self.p.path("phases/06-build")
        d.mkdir(parents=True, exist_ok=True)
        tpl = (HERE.parent / "skills/reforge/templates/increment.md").read_text()
        tpl = (tpl.replace("<R1>", "R1").replace("<increment title>", "Notify").replace("<YYYY-MM-DD>", "2026-11-23")
                  .replace("status: draft", "status: in-review")
                  .replace("| <feature> | M1, M2 | [M1](M1.md) |", "| notify | M1 | |")
                  .replace("| <old>#B<n> / I<n> | `<path in the new project>` | verified | |", "| mail#B1 | `t` | verified | |"))
        (d / "R1.md").write_text(tpl)
        self.assertRule("increment", text="milestone M1 has no report")


class BuildPhase(LintTest):
    def setUp(self):
        super().setUp()
        self.p.add_plan()
        (self.p.root / "new" / "docs" / "design").mkdir(parents=True)

    def design(self, text=DESIGN):
        (self.p.root / "new" / "docs" / "design" / "M1-foundation.md").write_text(text)

    def report(self, rows):
        d = self.p.path("phases/06-build")
        d.mkdir(parents=True, exist_ok=True)
        (d / "M1.md").write_text(MILESTONE.format(rows=rows))

    def test_design_is_clean(self):
        self.design()
        self.assertClean()

    def test_design_must_stand_alone(self):
        self.design(DESIGN.replace("The notify module.", "The notify module, see notify-1 and mail#B1."))
        self.assertRule("adr-standalone", text="mail#B1")

    def test_milestone_report_complete(self):
        self.report("| notify-1 | #1 | #10 | merged | 1 |\n| notify-2 | #2 | #11 | merged | 0 |")
        self.assertClean()

    def test_milestone_report_missing_issue(self):
        self.report("| notify-1 | #1 | #10 | merged | 1 |")
        self.assertRule("milestone", text="notify-2 is planned for M1")

    def test_milestone_report_without_new_sections(self):
        self.report("| notify-1 | #1 | #10 | merged | 1 |\n| notify-2 | #2 | #11 | merged | 0 |")
        m1 = self.p.path("phases/06-build/M1.md")
        m1.write_text(m1.read_text().replace("## End-to-end check\n", "## Removed\n"))
        self.assertRule("sections", text="End-to-end check")

    def test_milestone_with_open_issue(self):
        self.report("| notify-1 | #1 | #10 | merged | 1 |\n| notify-2 | #2 | #11 | open | 0 |")
        self.assertRule("milestone", text="'open'")


PARITY = """---
status: in-review
date: 2026-11-23
---
# Fixture: parity report

## Summary

All kept.

## Behaviour

| Behaviour | Expected | Test | Result | Notes |
|---|---|---|---|---|
{behaviour}

## Improvements

| Improvement | Expected | Test | Result | Notes |
|---|---|---|---|---|
| I1 | 401 for anonymous users | `src/test/AuthTest.java` | changed-on-purpose | |

## Non-functional requirements

None.

## Security review

None.

## Gaps

None.

## Open questions

None.
"""

ALL_ROWS = """| orders#B1 | 401 | `t` | changed-on-purpose | |
| orders#B2 | trims | `t` | verified | |
| mail#B1 | 403 | `t` | verified | |
| mail#B2 | trims | `t` | verified | |"""


class ReviewPhase(LintTest):
    def setUp(self):
        super().setUp()
        self.p.add_plan()

    def report(self, behaviour=ALL_ROWS):
        d = self.p.path("phases/07-review")
        d.mkdir(parents=True, exist_ok=True)
        (d / "parity.md").write_text(PARITY.format(behaviour=behaviour))

    def test_complete_report_is_clean(self):
        self.report()
        self.assertClean()

    def test_missing_row(self):
        self.report(ALL_ROWS.replace("| mail#B2 | trims | `t` | verified | |", ""))
        self.assertRule("parity", text="mail#B2 has no row")

    def test_failing_row_blocks_review(self):
        self.report(ALL_ROWS.replace("| mail#B2 | trims | `t` | verified |", "| mail#B2 | trims | `t` | failing |"))
        self.assertRule("parity", text="mail#B2 is failing")

    def test_accepted_gap_needs_history(self):
        self.report(ALL_ROWS.replace("| mail#B2 | trims | `t` | verified | |", "| mail#B2 | trims | | accepted-gap | not needed |"))
        self.assertRule("parity", text="without the history entry")

    def test_accepted_gap_with_history(self):
        self.report(ALL_ROWS.replace("| mail#B2 | trims | `t` | verified | |", "| mail#B2 | trims | | accepted-gap | H0004 |"))
        self.assertClean()


if __name__ == "__main__":
    unittest.main()
