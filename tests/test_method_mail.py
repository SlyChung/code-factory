"""Checks on the kit's method pages and mail protocol (M3).

The method pages are imported by path from every charter, so a missing or renamed page
breaks an agent silently; the protocol's stems must match what the mailroom enforces.
"""

import ast
import re
import unittest
from pathlib import Path

from test_agents import REPO, words

METHOD = REPO / "method"
MAIL = REPO / "mail"
PAGES = (
    "how-the-factory-works.md",
    "may-do-without-asking.md",
    "testing.md",
    "failure-modes.md",
    "naming.md",
    "code-style.md",
    "spec-system.md",
)
TEMPLATES = ("done.md", "blocked.md", "work-order.md", "report.md", "question.md", "issue.md")
PAGE_WORDS = 2000  # a method page or the protocol
HEADER = ("**From:**", "**To:**", "**Date:**", "**Subject:**", "**Asking for:**")


def protocol_stems():
    """The stems in the protocol's Asking-for table, in order."""
    text = (MAIL / "PROTOCOL.md").read_text()
    table = text.split("### Asking for", 1)[1].split("###", 1)[0]
    return re.findall(r"^\| `([^`]+)` \|", table, re.MULTILINE)


def mailroom_stems():
    """ASKING_FOR_STEMS as the mailroom defines it, read from its syntax tree."""
    tree = ast.parse((REPO / "mailroom" / "mailroom.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "ASKING_FOR_STEMS" for t in node.targets
        ):
            return [e.value for e in node.value.elts]
    raise AssertionError("mailroom.py defines no ASKING_FOR_STEMS")


class TestMethod(unittest.TestCase):
    def test_exactly_the_six_pages_and_a_readme(self):
        found = sorted(p.name for p in METHOD.iterdir())
        self.assertEqual(found, sorted(PAGES + ("README.md",)))

    def test_no_file_name_has_a_space(self):
        for d in (METHOD, MAIL):
            for p in d.rglob("*"):
                with self.subTest(path=str(p.relative_to(REPO))):
                    self.assertNotIn(" ", p.name)

    def test_under_the_page_cap(self):
        for p in list(METHOD.glob("*.md")) + [MAIL / "PROTOCOL.md"]:
            with self.subTest(page=p.name):
                self.assertLess(words(p), PAGE_WORDS)

    def test_every_kit_path_named_in_agents_method_and_mail_exists(self):
        # A charter that names a renamed page sends an agent to nothing.
        ref = re.compile(r"`((?:method|mail)/[a-z0-9_./-]+\.md)`")
        bare = re.compile(r"`([a-z0-9-]+\.md)`")
        for d in ("agents", "method", "mail"):
            for p in (REPO / d).rglob("*.md"):
                text = p.read_text()
                for target in ref.findall(text):
                    with self.subTest(file=str(p.relative_to(REPO)), target=target):
                        self.assertTrue((REPO / target).exists())
                if d == "method":
                    for target in bare.findall(text):
                        if target in ("README.md", "CLAUDE.md"):
                            continue
                        with self.subTest(file=p.name, target=target):
                            self.assertTrue((METHOD / target).exists())

    def test_crews_not_specialists_as_subagents(self):
        for p in METHOD.glob("*.md"):
            text = p.read_text()
            with self.subTest(page=p.name):
                self.assertNotRegex(text, r"(?i)\bspawns? (a |its )?specialist")
                self.assertNotRegex(text, r"(?i)specialist'?s? work is not done")


class TestDraft3(unittest.TestCase):
    """The shared rules and the protocol say what draft 3's charters say (V2)."""

    def page(self, rel):
        return (REPO / rel).read_text()

    def test_no_specialist_digest_or_fix_order_anywhere_shared(self):
        for rel in [str(p.relative_to(REPO)) for p in METHOD.glob("*.md")] + ["mail/PROTOCOL.md", "mail/README.md"] + \
                   [str(p.relative_to(REPO)) for p in (MAIL / "templates").glob("*.md")]:
            text = self.page(rel)
            with self.subTest(page=rel):
                self.assertNotRegex(text, r"(?i)specialist|daily digest|fix order|Agent\(crew\)")
                self.assertNotRegex(text, r"(?i)\bcrews? (has|have|is|are) (no|a) |a crew'?s work|brief a crew")

    def test_who_does_what_is_draft_3(self):
        text = self.page("method/how-the-factory-works.md")
        for needle in ("board", "test-maker", "three triggers", "only the inspector", "never blocks a merge",
                       "method/spec-system.md", "run request"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_done_reports_go_to_the_orchestrator_only(self):
        for rel in ("method/how-the-factory-works.md", "mail/PROTOCOL.md", "mail/templates/done.md"):
            text = self.page(rel)
            with self.subTest(page=rel):
                self.assertNotRegex(text, r"(?i)orchestrator, vault|both inboxes")

    def test_a_work_package_is_a_work_order_only(self):
        text = self.page("mail/PROTOCOL.md")
        table = text.split("### Asking for", 1)[1].split("###", 1)[0]
        row = next(l for l in table.splitlines() if l.startswith("| `a work package`"))
        self.assertIn("work order", row)
        self.assertRegex(row.rsplit("|", 2)[1], r"(?i)the orchestrator only")
        self.assertNotRegex(row, r"(?i)\ba task\b")

    def test_an_inspection_is_the_orchestrator_s_request_for_a_verdict(self):
        # the owner, 2026-10-29 (OPEN Q1, option 2): the tests commit and a task proposed done go as `an inspection`
        text = self.page("mail/PROTOCOL.md")
        table = text.split("### Asking for", 1)[1].split("###", 1)[0]
        row = next(l for l in table.splitlines() if l.startswith("| `an inspection`"))
        self.assertIn("verdict", row)
        self.assertRegex(row.rsplit("|", 2)[1], r"(?i)the orchestrator.*owner")
        self.assertNotIn("as `a reply`", text)
        method = self.page("method/how-the-factory-works.md")
        self.assertIn("an inspection", method)

    def test_a_work_order_carries_the_task_s_replaces(self):
        # the owner, 2026-10-29 (OPEN Q11): the orchestrator copies replaces: into the order, as it does requirements
        self.assertIn("**Replaces:**", self.page("mail/templates/work-order.md"))

    def test_the_templates_carry_the_task_id(self):
        for name in ("work-order.md", "report.md", "done.md", "blocked.md"):
            with self.subTest(template=name):
                self.assertIn("**Task:**", (MAIL / "templates" / name).read_text())


class TestSpecSystem(unittest.TestCase):
    """method/spec-system.md: how the spec and the board are written (V3, written ahead of V2's charters)."""

    def setUp(self):
        self.text = (METHOD / "spec-system.md").read_text()

    def test_the_spec_is_the_manual_with_a_state_and_a_block_id_per_section(self):
        for needle in ("state:: planned", "state:: built", "> [!pending]", "^clock-store-commits", "present tense"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_a_vault_chore_is_proven_by_the_vault_check(self):
        # v12: a requirement may name the check instead of a test; the inspector runs it and writes the row
        for needle in ("check:: vault", "factory check vault"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)
        self.assertRegex(self.text, r"provable by tests or the vault check")
        self.assertIn("`D-0042 Short Title`, four digits", self.text)     # the review of #3: what the check holds to
        # the owner's call of 2026-11-01: a vault chore is the vault's to claim and to send for inspection
        self.assertIn("**A `component: vault` chore is the vault's:**", self.text)
        self.assertIn("`check:: vault · <paths>`, or bare: the whole vault.", self.text)    # v13, the review of #4, 5
        self.assertNotIn("A task is what the orchestrator claims", self.text)
        protocol = (REPO / "mail" / "PROTOCOL.md").read_text()
        row = next(line for line in protocol.splitlines() if line.startswith("| `an inspection` |"))
        self.assertIn("the vault for its own `component: vault` chores", row)

    def test_requirements_tests_and_owner_runs(self):
        for needle in ('@pytest.mark.req("clock-t2-r1")', "existing=True", 'run="owner"', "run:: owner",
                       "clock-t2-r1", "untagged"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_the_pending_list_and_replaces(self):
        # The owner, 2026-10-29: unbuilt requirement IDs live in a list beside the tests, never in a test.
        # v11: the pending list's rules moved to method/testing.md, to make room for the conformance record
        self.assertIn("pending-requirements.txt", self.text)
        testing = (METHOD / "testing.md").read_text()
        self.assertIn("pending-requirements.txt", testing)
        self.assertRegex(testing, r"(?i)strict")
        # the owner, 2026-10-29 (OPEN Q11): tests follow the spec; a task's replaces: lists the requirements it changes
        self.assertIn("replaces:", self.text)
        self.assertIn("replaced by", self.text)
        self.assertRegex(self.text, r"(?i)retire")

    def test_the_conformance_record(self):
        # v11 (the owner, 2026-10-30): one table per task, which the monitor's board reads
        for needle in ("| Requirement | Test | Result | Commit |", "`passing`", "`failing`", "`pending`", "`owner run`",
                       "`replaced by", "accepted:", "type: conformance"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_a_goal_has_its_own_conformance_note(self):
        # review of #2, item 6
        self.assertIn("one per goal", self.text)

    def test_a_goal_carries_its_dates_and_an_upgrade_is_a_decision(self):
        # v11 (the owner, 2026-10-30): the roadmap's dates, and Health's upgrades read from Decisions/
        for needle in ("started:", "accomplished:", "factory: v", "kind:", "status: in force"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_goals_tasks_chores_states_and_phases(self):
        for needle in ("type: goal", "type: task", "type: chore", "waits_for:", "rank:", "proposed done", "held",
                       "sign", "Board/Goals/", "Board/Tasks/", "Conformance/"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_the_vault_layout(self):
        for folder in ("Home.md", "Rules.md", "Components.md", "Glossary.md", "Specs/", "Interfaces/", "Decisions/",
                       "Questions/", "Design/", "_roots/"):
            with self.subTest(folder=folder):
                self.assertIn(folder, self.text)

    def test_core_obsidian_only_and_generic(self):
        self.assertNotRegex(self.text, r"(?i)requires? dataview")
        self.assertNotRegex(self.text, r"\b(ELIOT|sandman|trunk|dragoman)\b")


class TestProtocol(unittest.TestCase):
    def test_stems_match_the_mailroom(self):
        self.assertEqual(protocol_stems(), mailroom_stems())

    def test_stem_count_is_stated_correctly(self):
        text = (MAIL / "PROTOCOL.md").read_text()
        self.assertIn("one of these seven stems", text)
        self.assertEqual(len(protocol_stems()), 7)

    def test_the_two_hard_rules_are_there(self):
        text = (MAIL / "PROTOCOL.md").read_text()
        self.assertIn("No component reads the mail folder", text)
        self.assertIn("Every letter is followed by a poke", text)


class TestTemplates(unittest.TestCase):
    def test_every_template_exists(self):
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertTrue((MAIL / "templates" / name).is_file())

    def test_header_block_in_order_and_a_known_stem(self):
        stems = protocol_stems()
        for name in TEMPLATES:
            lines = (MAIL / "templates" / name).read_text().splitlines()
            heads = [l for l in lines[:8] if l.startswith("**")]
            fields = [h.split(":**")[0] + ":**" for h in heads]
            with self.subTest(template=name):
                self.assertEqual([f for f in fields if f in HEADER], list(HEADER))
                if "**Component:**" in fields:
                    self.assertEqual(fields.index("**Component:**"), fields.index("**To:**") + 1)
                asking = next(h for h in heads if h.startswith("**Asking for:**"))
                value = asking.split(":**", 1)[1].strip()
                self.assertTrue(any(value.startswith(s) for s in stems), value)

    def test_the_readme_lists_every_template(self):
        text = (MAIL / "README.md").read_text()
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertIn(f"`{name}`", text)


if __name__ == "__main__":
    unittest.main()
