"""Checks on the kit's method pages and mail protocol (M3).

The method pages are imported by path from every charter, so a missing or renamed page
breaks an agent silently; the protocol's stems must match what the mailroom enforces.
"""

import ast
import re
import sys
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
    "planning.md",                  # v19.3 (K1): the planner's jobs
    "foundations.md",
    "working-with-the-owner.md",
    "vault-layout.md",
    "gap-hunt.md",
    "closing-a-phase.md",  # v22.3: a phase's two lists, its check and its close
    "generated-files.md",
    "handoff.md",
    "board.md",            # v19.1: the board's record and its commands, read when a command is needed
    "the-loop.md",         # v19.2: the loop and its forms, each form a skill
    "vault-workers.md",      # v18.3 (K3): how the vault briefs its workers
    "change-orders.md",      # v19.3 (K6): a change to the spec as a list of deltas, applied whole
    "inspection.md",         # v19.4 (K2): how the inspector works each kind of order, from what its subagents return
    "merging.md",            # v2.0.0 (part 3): an order's own copy, and the kit's merge
    "housekeeping.md",       # v19.4 (K5): a trade's housekeeper, bounded by the kit
)
TEMPLATES = ("issue.md", "install-report.md")   # v18.2: no report.md; v19.2 (K7): no done, blocked, work order or question
PAGE_WORDS = 2000  # a method page or the protocol
HEADER = ("**From:**", "**To:**", "**Date:**", "**Subject:**", "**Asking for:**")


def protocol_stems():
    """The stems in the protocol's Asking-for table, in order."""
    text = (MAIL / "PROTOCOL.md").read_text()
    table = text.split("### Asking for", 1)[1].split("###", 1)[0]
    return re.findall(r"^\| `([^`]+)` \|", table, re.MULTILINE)


def mailroom_stems():
    """ASKING_FOR_STEMS as the mailroom defines it, read from its syntax tree."""
    tree = ast.parse((REPO / "factory_mcp" / "server.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "ASKING_FOR_STEMS" for t in node.targets
        ):
            return [e.value for e in node.value.elts]
    raise AssertionError("factory_mcp/server.py defines no ASKING_FOR_STEMS")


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


FOUNDATION_WORDS = 600  # v14, K1: the yardstick every rule and change is judged against
FOUNDATIONS = (
    "The owner decides", "widens its own permissions or edits its own rules", "Enforcement fails closed",
    "Done means proven", "The owner's data stays the owner's",       # v19.7 (C31)
    "One place per fact", "The kit is generic",
    "Every change is recorded and reversible",
)


class TestFoundations(unittest.TestCase):
    """v14, K1: method/foundations.md, what no change may break: the millwright's yardstick, the vault's escalation test."""

    def setUp(self):
        self.path = METHOD / "foundations.md"
        self.assertTrue(self.path.is_file(), "method/foundations.md is the kit's foundations page")
        self.text = self.path.read_text()

    def test_short(self):
        self.assertLess(words(self.path), FOUNDATION_WORDS)

    def test_the_eight_rules_in_order(self):
        numbered = re.findall(r"^([1-8])\. \*\*(.+?)\*\*", self.text, re.MULTILINE)
        self.assertEqual([n for n, _ in numbered], [str(i) for i in range(1, 9)])
        for (n, head), needle in zip(numbered, FOUNDATIONS):
            with self.subTest(rule=n):
                self.assertIn(needle, head)

    def test_rule_one_names_what_only_the_owner_decides(self):
        rule = self.text.split("1. ", 1)[1].split("\n2. ", 1)[0]
        for needle in ("irreversible", "data", "money", "worth building"):
            with self.subTest(needle=needle):
                self.assertIn(needle, rule)

    def test_the_millwright_judges_against_it(self):
        self.assertIn("method/foundations.md", (REPO / "agents" / "millwright" / "charter.md").read_text())

    def test_the_readme_lists_it(self):
        self.assertIn("foundations.md", (METHOD / "README.md").read_text())


class TestVaultLayout(unittest.TestCase):
    """v15.2, K1: the vault's folders, for a person browsing in Obsidian; spec-system.md says what a note is, this
    page where it lives. Under 1,200 words; the vault's and the inspector's charters cite it in one line each."""

    def setUp(self):
        self.path = METHOD / "vault-layout.md"
        self.assertTrue(self.path.is_file(), "method/vault-layout.md is v15.2's page")
        self.raw = self.path.read_text()
        self.text = " ".join(self.raw.split())

    def test_under_1200_words(self):
        self.assertLess(len(self.raw.split()), 1200)

    def test_where_each_note_lives(self):
        for needle in ("At most one level of folders", "`Board/Goals/<goal>.md`", "`Board/Tasks/<goal>/<task>.md`",
                       "never moves", "`Conformance/<goal>/<task>.md`", "`Questions/<goal>/<title>.md`",
                       "`Questions/Later/`", "`git mv`", "`settled::`", "`Decisions/<goal>/D-nnnn <Title>.md`",
                       "`Decisions/Before phases/`", "`Specs/<Area>/<Page>.md`", "`Specs/Interfaces/`",
                       "the owner approves them as a decision note",       # v19.3 (K9): the readiness review retired
                       "Nothing moves to an archive", "Links are by note name, never by path", "`layout.path-link`",
                       "`Specs/<Area>/<Area>.md`", "Goal folders sort by ID", "`Home.md`", "`layout.ungrouped`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_cited_by_the_vault_the_inspector_and_spec_system(self):
        for rel in ("agents/vault/charter.md", "agents/inspector/charter.md", "method/spec-system.md", "method/README.md"):
            with self.subTest(page=rel):
                self.assertIn("vault-layout.md", (REPO / rel).read_text())


class TestUpkeepCommit(unittest.TestCase):
    """v15.2, K3: the millwright commits its own rules edit in exactly one form, which the fence allows and the
    charter and the method page name."""

    FORM = '`git -C <repo> commit -m "<message>" -- CLAUDE.md`'

    def test_the_charter_and_the_method_page_name_the_one_form(self):
        for rel in ("agents/millwright/charter.md", "method/how-the-factory-works.md"):
            with self.subTest(page=rel):
                self.assertIn(self.FORM, " ".join((REPO / rel).read_text().split()))


class TestMillwrightLetters(unittest.TestCase):
    """v15.2, K5: the millwright's first letters had YAML front matter. Its charter names the template for its install
    report and its bug reports, and says a reply opens with the same block."""

    def test_the_charter_names_its_templates(self):
        text = " ".join((REPO / "agents" / "millwright" / "charter.md").read_text().split())
        for needle in ("`mail/templates/install-report.md`", "`mail/templates/issue.md`", "header block", "a reply"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_install_report_template(self):
        text = (MAIL / "templates" / "install-report.md").read_text()
        for needle in ("**Asking for:** awareness, no action", "**Release:**", "read back", "half-done"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class TestMillwrightRunRequest(unittest.TestCase):
    """v15.2, K6: the millwright may file a run request, `batch: fix`, naming its issues letter; its charter says
    when, in one line each, and what it never does through the owner."""

    def test_the_charter_says_when(self):
        text = " ".join((REPO / "agents" / "millwright" / "charter.md").read_text().split())
        for needle in ("`--batch fix`", "the kit names the `issues` letter", "the diff, verbatim, as the block",
                       "reading back the root-owned parts",
                       "`sudo` only where a file is root's", "a fix the owner approved that needs root",
                       "Never to do through the owner"):     # label, bold off (v19.7, R0141)
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_template_and_the_readme(self):
        # v19.2 (K9): the form names the issues letter the millwright's order came from (test_v19_2_lists)
        row = (MAIL / "README.md").read_text().split("`factory board run`", 1)[1].split("\n", 1)[0]
        self.assertIn("the millwright (whose request names its issues letter)", row)


class TestWorkingWithTheOwner(unittest.TestCase):
    """v14, K3: design is finished before a goal opens; the build asks nothing; one letter a day, the digest."""

    CHARTERS = ("vault", "planner", "trade", "inspector")       # v19.3: the planner in the orchestrator's place

    def setUp(self):
        self.path = METHOD / "working-with-the-owner.md"
        self.assertTrue(self.path.is_file(), "method/working-with-the-owner.md is K3's page")
        self.text = " ".join(self.path.read_text().split())
        self.lower = self.text.lower()

    def test_the_owner_s_rule_and_the_escalation_test(self):
        # v19.7 (C69): the rule in the owner's words, without one owner's pronouns
        self.assertIn("if a design question reaches the owner, not enough design was done before the build started",
                      self.text)
        self.assertIn("foundations.md", self.text)

    def test_a_section_is_ready_when(self):
        ready = self.text.split("A section is ready when", 1)[1].split(" ## ", 1)[0]
        for needle in ("testable or checkable", "`contracts::`", "`Specs/Interfaces/`", "shapes", "examples",
                       "failure behaviour", "`Questions/`", "`approved::`", "`by: owner`", "`setup::`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, ready)

    def test_a_goal_opens_when_it_is_planned(self):
        # v19.3 (K9): the readiness review, the phase gate before it, retired
        for needle in ("## A goal opens when it is planned", "`sign`", "Inside an open phase the kit opens a goal",
                       "no open gap at goal or task level holds it", "`factory board unplanned`",
                       "the owner for one the vault escalated", "A goal already open stays open",
                       "Nothing is signed before a goal opens."):      # v19.7 (C67)
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_the_build_asks_nothing(self):
        for needle in ("parks that task only", "`an emergency`", "decision note", "`by: vault`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_one_letter_a_day_the_digest(self):
        # v19.7 (C68): the digest's name says the vault's stem, not one project's
        for needle in ("`<date>-<vault stem>-daily-digest.md`", "decided for you", "setup waiting",
                       "built since yesterday", "gaps found in the build", "`path:line`", "no agent but the vault writes to the owner"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.lower)
        # R1403, R1404 (v19.7, to code; each sentence cut whole, ruled 2026-12-11): the fence and the drain hook
        self.assertNotIn("drain hook nudges", self.lower)
        self.assertNotIn("refuses a second vault letter", self.lower)

    def test_cited_from_four_charters(self):
        for t in self.CHARTERS:
            with self.subTest(charter=t):
                self.assertIn("method/working-with-the-owner.md", (REPO / "agents" / t / "charter.md").read_text())

    def test_no_charter_sends_a_rule_change_or_a_question_to_the_owner(self):
        for t in self.CHARTERS + ("millwright",):
            text = " ".join((REPO / "agents" / t / "charter.md").read_text().split())
            with self.subTest(charter=t):
                self.assertNotRegex(text, r"rule that should change is a letter to the owner")
                self.assertRegex(text, r"rule that should change is an `issues` letter asking `a rules edit`")
                self.assertNotRegex(text, r"(?i)(one letter to the owner's mailbox|parked to the owner|"
                                          r"the owner for anything only the owner decides|ask the owner,|"
                                          r"refuses writes to the owner|and write to the owner|"
                                          r"tell the owner it needs restarting|tell the owner in one line)")

    def test_the_shared_rules_park_with_the_vault(self):
        text = " ".join((METHOD / "how-the-factory-works.md").read_text().split())
        self.assertNotIn("one letter to the owner", text)
        self.assertIn("method/working-with-the-owner.md", text)
        may = " ".join((METHOD / "may-do-without-asking.md").read_text().split())
        self.assertNotIn("that one goes to the owner", may)

    def test_every_agent_s_settings_are_the_owner_s(self):
        """The review of #26 (item 2): since v17.5 no agent writes any agent's settings; they are the owner's, through
        factory.toml and `factory apply settings`."""
        may = " ".join((METHOD / "may-do-without-asking.md").read_text().split())
        part = may.split("## Still the owner's, and only these", 1)[1]
        self.assertNotIn("The orchestrator's own settings", part)
        self.assertIn("Every agent's settings, through `factory.toml` and `factory apply settings`", part)


class TestDraft3(unittest.TestCase):
    """The shared rules and the protocol say what draft 3's charters say (V2)."""

    def page(self, rel):
        return (REPO / rel).read_text()

    def test_no_specialist_digest_or_fix_order_anywhere_shared(self):
        for rel in [str(p.relative_to(REPO)) for p in METHOD.glob("*.md")] + ["mail/PROTOCOL.md", "mail/README.md"] + \
                   [str(p.relative_to(REPO)) for p in (MAIL / "templates").glob("*.md")]:
            text = self.page(rel)
            with self.subTest(page=rel):
                # v14: the vault's daily digest is K3's; the orchestrator's digest stays retired (v10)
                self.assertNotRegex(text, r"(?i)specialist|orchestrator'?s? (daily )?digest|fix order|Agent\(crew\)")
                self.assertNotRegex(text, r"(?i)\bcrews? (has|have|is|are) (no|a) |a crew'?s work|brief a crew")

    def test_who_does_what_is_draft_3(self):
        text = self.page("method/how-the-factory-works.md")
        for needle in ("board", "test-maker", "three triggers", "only the inspector", "never blocks a merge",
                       "method/spec-system.md", "run request"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_done_reports_go_to_the_orchestrator_only(self):
        for rel in ("method/how-the-factory-works.md", "mail/PROTOCOL.md"):      # v19.2: no done.md
            text = self.page(rel)
            with self.subTest(page=rel):
                self.assertNotRegex(text, r"(?i)orchestrator, vault|both inboxes")

    def test_v17_7_a_work_order_lists_its_generated_files(self):
        """v17.7 (K3): an order whose task names a marked table is a package; the work order is its cover letter and
        lists each file with its source_page, source_version and source_digest, or "none". The 400-word cap stays."""
        # v19.2 (K7): the work-order letter is retired; the package's own cover letter lists the files
        flat = " ".join((METHOD / "generated-files.md").read_text().replace("**", "").split())
        for needle in ("source_", "cover letter", "factory table make", "awareness, no action"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)

    def test_a_work_package_is_a_work_order_only(self):
        text = self.page("mail/PROTOCOL.md")
        table = text.split("### Asking for", 1)[1].split("###", 1)[0]
        row = next(l for l in table.splitlines() if l.startswith("| `a work package`"))
        self.assertIn("retired (v19.2)", row)          # work is an order on the board
        self.assertIn("factory board add order", row)
        self.assertNotRegex(row, r"(?i)\ba task\b")

    def test_an_inspection_is_the_orchestrator_s_request_for_a_verdict(self):
        # the owner, 2026-10-29 (OPEN Q1, option 2): the tests commit and a task proposed done go as `an inspection`
        text = self.page("mail/PROTOCOL.md")
        table = text.split("### Asking for", 1)[1].split("###", 1)[0]
        row = next(l for l in table.splitlines() if l.startswith("| `an inspection`"))
        self.assertIn("retired (v19.2)", row)          # the inspector's list, and its rule on the board
        self.assertIn("inspector's list", row)
        self.assertNotIn("as `a reply`", text)

    def test_a_work_order_carries_the_task_s_replaces(self):
        # the owner, 2026-10-29 (OPEN Q11): the orchestrator copies replaces: into the order, as it does requirements
        # v19.2 (K7): the work-order letter is retired; the orchestrator's charter says it of the order itself
        # v19.3 (K1): the planner writes the orders now, and its charter says it
        charter = " ".join(self.page("agents/planner/charter.md").split())
        # v19.7 (C23): `add order` has no field for it; the tests order's text names it
        self.assertIn("Name the task's `replaces:` in its tests order's `--text`.", charter)

    def test_the_templates_carry_the_task_id(self):
        for name in ("task-inspection.md", "mark-built.md"):   # v18.2; v19.2 (K7): the kit's own letters, the rest retired
            with self.subTest(template=name):
                self.assertIn("**Task:**", (REPO / "bin" / "letters" / name).read_text())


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
        self.assertIn("retired (v19.2)", row)          # a chore is an order on the vault's list (test_v19_2_lists)

    def test_requirements_tests_and_owner_runs(self):
        for needle in ('@pytest.mark.req("clock-store-commits-r1")', "existing=True", 'run="owner"', "run:: owner",
                       "`t212-r1`", "untagged"):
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


class TestSetup(unittest.TestCase):
    """v14, K4: a goal states its setup, and the trades file it in two batches."""

    def test_spec_system_describes_the_setup_block(self):
        text = " ".join((METHOD / "spec-system.md").read_text().split())
        for needle in ("`setup::`", "`setup:: none`", "factory board add version", "unit", "crontab", "promotion",
                       "method/working-with-the-owner.md"):              # v19.3 (K9): `reviewed::` retired
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_spec_system_describes_a_goal_s_phase(self):
        # v14.2, K2: the optional phase: the Roadmap labels a goal by
        text = " ".join((METHOD / "spec-system.md").read_text().split())
        # "`phase`": label, bold off (v19.7, R1172)
        for needle in ("phase: 1", "`phase`", "`8b`", "PHASE", "`factory check vault`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_run_request_template_names_its_batch(self):
        # v19.2 (K2, K7): the template is retired; the form takes the same fields, and the README's row says them
        text = (MAIL / "README.md").read_text().split("`factory board run`", 1)[1].split("\n", 1)[0]
        for needle in ("--batch", "<goal>-open", "<goal>-close", "fix", "--kind", "--check"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class TestProtocol(unittest.TestCase):
    def test_stems_match_the_mailroom(self):
        self.assertEqual(protocol_stems(), mailroom_stems())

    def test_stem_count_is_stated_correctly(self):
        text = (MAIL / "PROTOCOL.md").read_text()
        self.assertIn("one of these ten stems", text)
        self.assertEqual(len(protocol_stems()), 10)

    def test_v14_s_three_stems(self):
        # v14: a rules edit and a fix in the kit go to issues (K2); an emergency is the vault's to the owner (K3)
        text = (MAIL / "PROTOCOL.md").read_text()
        table = text.split("### Asking for", 1)[1].split("###", 1)[0]
        rows = {l.split("`")[1]: l for l in table.splitlines() if l.startswith("| `")}
        self.assertIn("issues", rows["a rules edit"])
        self.assertIn("issues", rows["a fix in the kit"])
        self.assertRegex(rows["an emergency"].rsplit("|", 2)[1], r"(?i)the vault only")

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


class TestDecisionBy(unittest.TestCase):
    """v16.2 (K1): `by:` on every decision note, with a marked default (`by: vault`, `by_default: true`)."""

    def setUp(self):
        self.template = REPO / "agents" / "vault" / "templates" / "decision.md"
        self.charter = " ".join((REPO / "agents" / "vault" / "charter.md").read_text().split())
        self.owner = " ".join((METHOD / "working-with-the-owner.md").read_text().split())

    def test_the_template_carries_by_and_its_values(self):
        self.assertTrue(self.template.is_file())
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import vaultnotes
        text = self.template.read_text()
        props, _ = vaultnotes.front_matter(text)
        self.assertEqual(props.get("type"), "decision")
        self.assertTrue(props.get("by"), "the template carries by:")
        flat = " ".join(text.split())
        for needle in ("owner", "vault", "design session", "agent", "by_default: true", "approved::"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)

    def test_the_vault_s_charter_carries_the_rule_and_the_default(self):
        for needle in ("`by:`", "`by: vault`", "`by_default: true`", "agents/vault/templates/decision.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.charter)

    def test_the_method_page_names_the_marked_default(self):
        self.assertIn("`by_default: true`", self.owner)
        self.assertIn("decision.by", self.owner)


class TestRunRequestsChecked(unittest.TestCase):
    """v16.3 (K1): a run request filed by the Write tool is checked as it is written; one by Bash is not, and the
    trades' charter and the run-request page say so in one line."""

    def test_the_trades_charter_and_the_page(self):
        for path in (REPO / "agents" / "trade" / "charter.md", METHOD / "how-the-factory-works.md"):
            text = " ".join(path.read_text().split())
            with self.subTest(page=path.name):         # v19.2 (K2): the form checks it as the console would
                self.assertIn("its form, `factory board run`", text)
                self.assertRegex(text, r"(?i)the console")
                if path.name == "how-the-factory-works.md":
                    # R0967 (v19.7, to code; its whole sentence cut, ruled 2026-12-11): the form refuses with the fix
                    self.assertNotIn("The form checks it as the console does", text)
                    continue
                self.assertIn("with its fix", text)


class TestRunNumbersNamed(unittest.TestCase):
    """v16.5 (K2): once a run request has a number, letters refer to it as run57. The protocol lists it with the other
    references a letter may use; the trades' charter and the run-request page say it in one line; the template carries
    the optional refiles: field. The mailroom's own reading of a name never takes run57 for a task."""

    def test_the_protocol_the_charter_and_the_page(self):
        protocol = " ".join((MAIL / "PROTOCOL.md").read_text().split())
        self.assertIn("`run57`", protocol)
        self.assertIn("`D-0042`", protocol)
        self.assertLess(words(MAIL / "PROTOCOL.md"), PAGE_WORDS)
        for path in (REPO / "agents" / "trade" / "charter.md", METHOD / "how-the-factory-works.md"):
            text = " ".join(path.read_text().split())
            with self.subTest(page=path.name):
                self.assertIn("`run57`", text)

    def test_the_template_names_refiles(self):
        sys.path.insert(0, str(REPO / "bin"))                   # v19.2: the form's own field
        import board
        self.assertIn("--refiles", board.RUN_FORM_OPTIONAL)

    def test_the_mailroom_never_reads_run57_as_a_task(self):
        sys.path.insert(0, str(REPO / "hooks"))
        import mailnames                       # v18.7 (K1.4): the server's one copy of the rules
        import names
        self.assertEqual((names.kind_of("run57"), names.kind_of("p1-t2-run57"), names.kind_of("D-0042")), ("runs", "runs", None))
        self.assertIsNone(mailnames.parse("2026-10-29-pipes-run57-denied.md"))


class TestLetterTime(unittest.TestCase):
    """v16.8 (K7): a time on every letter. The protocol's header block and every template carry the time with its zone;
    a letter's name keeps its date-only prefix, and a date without a time is still read (not a format error)."""

    FORM = "**Date:** YYYY-MM-DD HH:MM ±HH:MM"

    def test_the_protocol_and_every_template_carry_the_time(self):
        for path in [MAIL / "PROTOCOL.md"] + [MAIL / "templates" / t for t in TEMPLATES]:
            dated = [line for line in path.read_text().splitlines() if line.startswith("**Date:**")]
            self.assertEqual(dated, [self.FORM], path.name)

    def test_the_protocol_says_names_keep_the_date_and_a_date_alone_is_read(self):
        text = (MAIL / "PROTOCOL.md").read_text()
        self.assertIn("a date without a time is still read", text)
        self.assertIn("the name keeps the date alone", text)


class TestWithdrawn(unittest.TestCase):
    """v16.8 (K6): a run request can be withdrawn by its requester: the mail README's run-request row and the trades'
    charter say how (a plain `mv` into the queue's withdrawn/, then `withdrawn: <reason>` by the Edit tool)."""

    def test_the_readme_and_the_trades_charter_say_how(self):
        row = (MAIL / "README.md").read_text().split("`factory board run`", 1)[1].split("\n", 1)[0]   # v19.2: the form
        charter = " ".join((REPO / "agents" / "trade" / "charter.md").read_text().split())
        for text in (row, charter):
            self.assertIn("withdrawn/", text)
            self.assertIn("`withdrawn: <reason>`", text)
