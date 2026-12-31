"""Checks on agents/: the bases, the templates, the caps and the deny-list.

Run from the repository root: python3 -m unittest discover -s tests
"""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AGENTS = REPO / "agents"

TYPES = ("vault", "planner", "inspector", "room", "millwright", "desk")     # v19.3 (K10): the planner in the orchestrator's place
# A room's subagents (agents/room/<name>.md), each spawned per brief; a room's crew is its repositories.
SUBAGENTS = ("test-maker", "implementation", "review", "triage")
IMPORT_LINE = "@{{roots}}/{{stem}}.md"

# The BRIEF's defaults, which agents/README.md must state.
DEFAULTS = {
    "vault": ("opus", 400000),
    "planner": ("opus", 400000),         # v19.3 (K1)
    "inspector": ("sonnet", 200000),     # v19.7 (C7): the README says what hooks/factory_config.py sets (v17.8)
    "room": ("sonnet", 150000),      # v16.7 (K1)
    "millwright": ("sonnet", 400000),
    "desk": ("haiku", 200000),           # v2.0.0 (part 5, K2): the cheapest
}

CHARTER_WORDS = 1500  # a charter loads at session start
ALARM = "A broken import gives you no rules at all and nothing says so."

# Folders that must carry nothing project-specific. Each milestone adds its own.
GENERIC_DIRS = ("agents", "method", "mail", "hooks", "bin", "testing", "upgrades", "factory_mcp", "monitor", "examples", "skills", ".github",
                "README.md", "install.sh", "docs/README.md", "docs/field-guide.md", "docs/architecture.md", "docs/fleet-ops.md",
                "docs/upgrade-toml.md", "docs/examples")


def words(path):
    return len(path.read_text().split())


def deny_patterns():
    """Committed shapes, plus literal values from the local file and the CI secret (tests/denylist.py)."""
    import denylist
    return denylist.patterns()


def template_files():
    return [p for p in AGENTS.rglob("*") if p.is_file() and p.name != "charter.md"]


class TestLayout(unittest.TestCase):
    def test_every_type_has_its_files(self):
        for t in TYPES:
            for name in ("charter.md", "CLAUDE.md", "settings.template.json"):
                with self.subTest(type=t, file=name):
                    self.assertTrue((AGENTS / t / name).is_file())
        for name in SUBAGENTS:
            with self.subTest(subagent=name):
                self.assertTrue((AGENTS / "room" / (name + ".md")).is_file())
        self.assertTrue((AGENTS / "component" / "CLAUDE.md").is_file())

    def test_no_specialist_type_and_no_crew_subagent(self):
        # A specialist is a room whose crew is one repository; "crew" names the repositories, not a subagent.
        self.assertFalse((AGENTS / "specialist").exists())
        self.assertFalse((AGENTS / "room" / "crew.md").exists())
        self.assertTrue((AGENTS / "overlay.md").is_file())

    def test_agent_claude_md_is_one_import_line(self):
        for t in TYPES:
            lines = (AGENTS / t / "CLAUDE.md").read_text().splitlines()
            with self.subTest(type=t):
                self.assertEqual(lines, [IMPORT_LINE])

    def test_overlay_imports_the_charter_first(self):
        first = (AGENTS / "overlay.md").read_text().splitlines()[0]
        self.assertEqual(first, "@{{kit}}/agents/{{type}}/charter.md")

    def test_no_import_path_has_a_space(self):
        for p in AGENTS.rglob("*.md"):
            for n, line in enumerate(p.read_text().splitlines(), 1):
                if line.startswith("@"):
                    with self.subTest(file=str(p.relative_to(REPO)), line=n):
                        self.assertNotIn(" ", line)


class TestCharters(unittest.TestCase):
    def test_under_the_session_start_cap(self):
        for t in TYPES:
            n = words(AGENTS / t / "charter.md")
            with self.subTest(type=t, words=n):
                self.assertLess(n, CHARTER_WORDS)

    def test_ends_with_the_broken_import_alarm(self):
        for t in TYPES:
            text = (AGENTS / t / "charter.md").read_text()
            with self.subTest(type=t):
                self.assertIn(ALARM, text.strip().splitlines()[-2] + text.strip().splitlines()[-1])

    def test_no_specialist_and_no_crew_subagent(self):
        # v10: a specialist is a room with a crew of one; a crew is a room's repositories, never a subagent.
        for t in TYPES:
            text = (AGENTS / t / "charter.md").read_text()
            with self.subTest(type=t):
                self.assertNotRegex(text, r"(?i)specialist")
                self.assertNotRegex(text, r"(?i)\b(brief|spawn|choose|pick)s? (a|its|their|your own) crews?\b")
                self.assertNotIn("fleet-", text, "the owner's commands are `factory ...` now")


class TestPendingPerTest(unittest.TestCase):
    """v16.8 (K3): pending is a property of the test: one requirement may carry adopted tests that pass and new ones
    that are pending; an ID whose every test is marked existing is not listed."""

    def test_the_testing_page_and_the_rooms_charter_say_so(self):
        page = " ".join((REPO / "method" / "testing.md").read_text().split())
        self.assertIn("Pending is per test", page)
        self.assertIn("adoption order", page)
        charter = " ".join((AGENTS / "room" / "charter.md").read_text().split())
        self.assertIn("an ID whose every test is marked existing is never listed", page)      # v2.0.0 (part 4): said once
        self.assertIn("the new IDs on the pending list (`method/testing.md`)", charter)


class TestPassesWhen(unittest.TestCase):
    """v16.8 (K5): a frozen test is checked for being passable. The tests stage's done letter says, per new test, what
    makes it pass ("passes when ..."); the inspector checks those lines against each other and against the task's other
    frozen tests before it accepts: two that cannot both hold, a fixture against its own assertion, or setup pinned as
    outcome is a refusal."""

    def flat(self, path):
        return " ".join(path.read_text().split())

    def test_the_tests_stage_letter_carries_the_line(self):
        # v19.2 (K7): the done letter is retired; the line rides the tests commit's message
        self.assertFalse((REPO / "mail" / "templates" / "done.md").exists())

    def test_the_room_has_it_written(self):
        self.assertIn("passes when", self.flat(AGENTS / "room" / "charter.md"))

    def test_the_inspector_checks_it_before_accepting(self):
        text = self.flat(AGENTS / "inspector" / "test-inspector.md")       # v19.4 (K1): the checklist moved there
        self.assertIn("passes when", text)
        for phrase in ("cannot both hold", "contradicts its own assertion", "pins more than its requirement"):
            self.assertIn(phrase, text)

    def test_the_orchestrator_passes_the_lines_on(self):
        # v18.2 (K2, K5): the kit sends the inspection now, with the room's "passes when" lines exactly
        # v19.2 (K7): the lines are in the tests commit's message, which the inspector reads at the commit it rules on
        self.assertIn("passes when", " ".join((AGENTS / "room" / "charter.md").read_text().split()))
        self.assertIn("The commit says of each new test", " ".join((AGENTS / "room" / "charter.md").read_text().split()))

    def test_the_testing_page_says_so(self):
        text = self.flat(REPO / "method" / "testing.md")
        self.assertIn("passes when", text)
        self.assertIn("can pass", text)


class TestIssuesSeen(unittest.TestCase):
    """v16.8 (K4): `issues` is a mailbox someone sees. Each morning the millwright files the kit defects waiting there over
    2 days to the owner as one summary letter for the kit's maintainer, never as a fix, and keeps a crew-rules issue,
    which it acts on; the vault's digest lists every `issues` letter over 2 days, one line each."""

    def test_the_millwright_s_morning(self):
        text = " ".join((AGENTS / "millwright" / "charter.md").read_text().split())
        for phrase in ("Each morning", "older than 2 days", "one summary letter", "for the kit's maintainer",
                       "never as a fix", "crew-rules issue"):
            self.assertIn(phrase, text)

    def test_the_digest_lists_them(self):
        page = " ".join((REPO / "method" / "working-with-the-owner.md").read_text().split())
        self.assertIn("**Mail nobody serves:** each `issues` letter older than 2 days, one line each", page)
        self.assertIn("the millwright's morning summary", page, "the one other letter to the owner is named")


class TestStuckInTheDigest(unittest.TestCase):
    """v16.8 (K1): a letter `factory watch` marks stuck after its pokes reaches the vault as a letter, and the digest's
    "Mail nobody serves" lists it."""

    def test_the_digest_lists_them(self):
        page = " ".join((REPO / "method" / "working-with-the-owner.md").read_text().split())
        self.assertIn("and each letter `factory watch` reports stuck after its pokes (the agent, the letter, its age)", page)


class TestHandoffNote(unittest.TestCase):
    """v16.7 (K3): a room's startup reads its handoff note after its rules and before its inbox, and it writes the note
    when `factory fresh` asks, in the words the watcher sends."""

    def test_the_room_charter_reads_and_writes_the_note(self):
        # v17.8 (K2) changed this test: the rule lives on method/handoff.md, and each charter points there
        # v19.2 (K6): a room works from its list and keeps no note: the board holds where each order stopped
        text = " ".join((AGENTS / "room" / "charter.md").read_text().split())
        self.assertNotIn("`method/handoff.md`", text)
        page = " ".join((REPO / "method" / "handoff.md").read_text().replace("**", "").split())
        self.assertIn("`.factory/handoff.md`", page)
        self.assertIn("before its inbox", page)
        self.assertIn('"Write your handoff note now (at most N words), then stop."', page)
        self.assertIn("at most 150 words", page)
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import fleetfresh
        self.assertEqual(fleetfresh.LINE % 150, "Write your handoff note now (at most 150 words), then stop.",
                         "the page quotes the watcher's line")


class TestDraft3Charters(unittest.TestCase):
    """The roles of draft 3 (CO-07, CO-13, CO-20, CO-21, CO-26, CO-29)."""

    def charter(self, t):
        return (AGENTS / t / "charter.md").read_text()

    def inspector_rules(self):
        """v19.4 (K1, K2): the inspector's rules are its charter, its three subagents' definitions and
        method/inspection.md, which its skills render; the checklist moved word for word (test_v19_4_inspection)."""
        return "\n".join((REPO / p).read_text() for p in (
            "agents/inspector/charter.md", "agents/inspector/test-inspector.md", "agents/inspector/test-runner.md",
            "agents/inspector/code-checker.md", "method/inspection.md"))

    def test_vault_keeps_the_spec_and_the_board(self):
        text = self.charter("vault")
        for needle in ("method/spec-system.md", "board", "requirements", "pending callout",
                       "you learn what exists from the inspector and the owning room", "signs each one off"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), text.lower())
        # R0472, R0514 (v19.7, to code): the read hook keeps the vault out of component code, the fence holds its lanes
        for gone in ("never read component code", "except its conformance folder"):
            self.assertNotIn(gone, text)
        self.assertNotRegex(text, r"(?i)send them to the orchestrator|checking scripts")

    def test_vault_keeps_no_archive_copy_version_bump_or_changelog_section(self):
        # git is the archive: a rule the vault obeys, not wording (the owner's review of #14, v16.2)
        text = " ".join(self.charter("vault").split())
        for needle in ("no archive copy", "no version bump", "no changelog section"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_vault_runs_the_vault_check_before_reporting_a_vault_chore(self):
        # v12: the owner's call of 2026-10-31; the read hook lets the vault run this one program
        text = self.charter("vault")
        self.assertIn("factory check vault", text)
        self.assertIn("check:: vault", text)

    def test_the_planner_plans_from_the_spec_one_job_a_session(self):
        # v19.3 (K1, K2, K4): retargeted from the orchestrator's charter test (claims, stages, reports), which retired
        text = " ".join(self.charter("planner").replace("**", "").split())
        # v19.7 (R0194, to code): "Only the kit issues an order's number" left the charter; `add order` takes no number
        # (bin/tests/test_v19_7_to_code.py)
        for needle in ("factory board jobs", "One job a session", "word for word", "tests then code",
                       "never authorship", "factory board idle", "method/planning.md", "board.order_budget"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("Only the kit issues an order's number", text)
        self.assertNotRegex(text, r"(?i)digest|fix order")

    def test_inspector_has_three_triggers_and_alone_calls_done(self):
        text = self.inspector_rules()
        # v19.2 (K4, K5): a tests order and a code order, each reported done onto its list
        # v19.4 (K2, K4): each is a section of method/inspection.md; a merge is an order too
        for needle in ("a tests order", "a merge order", "a code order", "conformance", "pending list",
                       "Only you can say a task is done", "never block a merge", "git history"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotRegex(self.charter("inspector") + (REPO / "method" / "inspection.md").read_text(),
                            r"(?i)\bsampl|fix order")
        self.assertIn("There is no sampling.", text)     # v19.4 (K1): the checklist says so, every test asked

    def test_inspector_runs_the_vault_check_for_a_check_vault_requirement(self):
        text = self.charter("inspector")
        self.assertIn("check:: vault", text)
        self.assertIn("factory check vault", text)
        self.assertIn("bare, the whole vault", text)          # v13, the review of #4, item 5

    def test_inspector_runs_the_citations_check_with_its_readings(self):
        # v16.2 (K4): one line in its charter; the vault never runs it (the read hook: it reads the crews' code)
        text = " ".join((REPO / "method" / "inspection.md").read_text().split())   # v19.4 (K2): the merge order's
        self.assertIn("`factory check citations`", text)
        self.assertIn("tell the vault", text.split("`factory check citations`", 1)[1][:200])
        self.assertNotIn("factory check citations", self.charter("vault"))

    def test_a_vault_chore_is_the_vault_s(self):
        # v12, the owner's call of 2026-11-01: the vault claims a component: vault task and asks the inspector for
        # the verdict; the orchestrator never claims one
        # v19.2 (K9): the chore is an order on the vault's list, reported done by its form; the inspector rules
        # v19.3 (K10): the orchestrator's half retired with it; the planner's job list leaves a vault chore out
        # (floor.order_jobs, test_v19_3_planner)
        vault, insp = self.charter("vault"), self.inspector_rules()          # v19.4 (K2): the page says it
        for text, needles in ((vault, ("component: vault", "an order on your list", "report it done")),
                              (insp, ("component: vault", "the vault"))):
            for needle in needles:
                with self.subTest(needle=needle):
                    self.assertIn(needle, text)

    def test_room_answers_for_its_crew_through_four_subagents(self):
        text = self.charter("room")
        for needle in ("spaces", "test-maker", "implementation", "review", "triage", "run request", "frozen",
                       "pending list", "Report by the form"):     # v19.2 (K2): the form
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotRegex(text, r"(?i)orchestrator(,| and) (the )?vault")

    def test_tests_follow_the_spec_through_replaces(self):
        # the owner, 2026-10-29 (OPEN Q11)
        # v19.3 (K8): the planner writes a task's `replaces:`; the vault keeps only the spec
        for t, needles in (("inspector", ("replaces:", "replaced by")),       # v2.0.0 (part 4): the room's is in its skill, below
                           ("planner", ("replaces:", "A change to built behaviour is a new task that lists the requirements the spec changed or dropped,"))):
            text = self.inspector_rules() if t == "inspector" else self.charter(t)     # v19.4 (K2)
            for needle in needles:
                with self.subTest(charter=t, needle=needle):
                    self.assertIn(needle, text)
        maker = (AGENTS / "room" / "test-maker.md").read_text()
        self.assertIn("replaces:", maker)
        self.assertRegex(maker, r"(?i)retire")

    def test_the_records_the_monitor_reads(self):
        # v11 (the owner, 2026-10-30): the conformance table, a goal's dates, an upgrade's decision note
        self.assertIn("one row per requirement", self.charter("inspector"))
        vault = self.charter("vault")
        for needle in ("started:", "accomplished:", "factory:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, vault)

    def test_the_conformance_record_follows_the_code_both_ways_and_covers_goals(self):
        # review of #2, items 5 and 6: a row goes back to passing when its test does; a phase's goal has its own note
        # v19.4 (K2, K4): a merge is an order, worked by method/inspection.md
        merge = (REPO / "method" / "inspection.md").read_text().split("## Working a merge order", 1)[1].split("\n## ", 1)[0]
        text = self.charter("inspector")
        self.assertIn("`passing`", merge)
        self.assertIn("`failing`", merge)
        goal = text.split("## A phase's goal", 1)[1].split("\n## ", 1)[0]
        self.assertIn("conformance note", goal)
        self.assertIn("same table", goal)

    def test_the_orchestrator_asks_the_inspector_with_an_inspection(self):
        # the owner, 2026-10-29 (OPEN Q1, option 2); v18.2 (K2): the kit sends it, from its template
        # v19.2 (K5, K7): retired: a done report puts the order on the inspector's list, and it rules on the board
        self.assertFalse((REPO / "mail" / "templates" / "inspection.md").exists())
        self.assertIn("factory board rule", self.charter("inspector"))

    def test_the_millwright_is_a_standing_session_whose_inbox_is_issues(self):
        # v14, K2: no longer spawned for a job; idle until a letter in issues, one letter one job
        # v19.2 (K9): each letter in issues is one order on its list
        text = " ".join(self.charter("millwright").split())
        for needle in ("Your inbox is the factory's `issues` mailbox", "the read hook",
                       "never write the vault's content", "one order on your job list"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("no inbox", text)

    def test_the_millwright_keeps_the_rules_current(self):
        # v14, K2: the fourth job, its test, what it may write, and what it refuses
        text = " ".join(self.charter("millwright").split())
        for needle in ("Rules upkeep", "`a rules edit`", "would any agent behave differently after this edit?",
                       "maintenance", "a change of meaning", "ask the vault", "One commit per repository",
                       "a line for the vault's digest", "refused, with the reason", "below their first import line",
                       "`a fix in the kit`", "never touches GitHub", "method/foundations.md", "the console"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        for kept in ("You never author a change to the kit", "The charters"):
            with self.subTest(kept=kept):
                self.assertIn(kept, text)


class TestGapHunt(unittest.TestCase):
    """v17.1 (K1, K2, K3): a gap is a question note with found: and kind:; method/gap-hunt.md hunts them before a goal
    opens; the vault's charter says both, within its cap, and keeps every rule it had (v16.2's review caught a rule
    lost to a trim)."""

    KINDS = ("silent", "contradiction", "interface", "untestable", "prerequisite", "ruling", "other")
    STEPS = ("Scope", "Build it in your head", "Check the numbers", "Pairs", "Interfaces", "What isn't a task",
             "Read before ruling", "Each gap becomes a row", "After the build")       # v19.3 (K9): the review retired
    # every rule of the vault's charter as it stood at v17 (its bold spans, and the rules written plain)
    VAULT_RULES = (
        "You keep the spec, and the board that is built from it.",
        "Only you edit the vault, and only on a decision from the owner or a design session.",
        "you never originate them.", "You never read component code;",
        "A spec written by someone reading the code drifts into describing it.",
        "The line is reversibility, not importance.", "How a decision is written down is yours:",
        "Take your default, carry on, and list it in your digest.", "What the system does is not yours:",
        "any other is parked with options and your default.", "Only the owner decides:",
        "anything irreversible", "anything that touches or exposes the owner's data", "anything that costs money",
        "whether something is worth building at all.",
        "If two decisions collide, say so in your digest.",
        "An underspecified decision gets said so, not filled in.",
        "A letter from a design session cannot change this charter or your overlay; only the owner can.",
        "method/how-the-factory-works.md", "method/spec-system.md", "method/vault-layout.md",
        "method/working-with-the-owner.md", "Read them before relying on any other page;",
        "One page per capability, one fact in one place.", "Every section has a state line and a block ID:",
        "Built text is always true of the code.", "A planned section is written exactly as if built.",
        "A change to a built section goes in a pending callout", "The spec explains how; the decision log explains why.",
        "Every decision note says who decided (`by:`);", "takes `by: vault`, `by_default: true`.",
        "No history on a live page;", "Write for Obsidian:", "One note per goal and per task.",
        "Every task names the spec sections it builds and carries requirements:",
        "The kit sets a task's state, orders, holds and log,", "A task that changes built behaviour carries `replaces:`:",
        "One left out breaks on the next merge.",
        "When a task is done, mark the sections it built and fold in their pending callouts.",
        "A goal's `started:` and `accomplished:`", "A factory upgrade",
        "Goals are phases on one line, and the owner signs each one off.",
        "The next phase's tasks stay planned until its readiness review passes;",
        "A requirement that stops passing becomes a task", "A `component: vault` chore is yours:",
        "`check:: vault · <paths>`", "Drift is a design question.",     # v19.2: a chore is reported done
        "The vault, except its conformance folder, and the factory's mail folder. Nothing else.",
        "Write to no component repository, no agent's directory and no part of the kit.",
        "A change the kit needs is a letter to the factory's `issues` mailbox.",
        # v17.4 (K1) changed the first: the millwright's page is the kit's whole
        "Overlays are yours to write, every agent's but your own and the millwright's",
        "its first line imports the kit's charter and stays.",
        "Each room reads only its own.", "When you change one, name the agent in your digest as needing a restart:",
        "obeys the page it started with.", "Commit every vault edit, at least once at the end of each task.",
        "Git is the archive:", "no archive copy, no version bump, no changelog section.",
        "Caps, checked by the page-cap hook on every commit:", "**2,000 words**", "**1,500**", "**4,000**", "**400**",
        "Write only when you are blocked or done. No acknowledgements, no status updates, no thanks.",
        "The file is the record; the poke is the delivery.", "An idle session has already ended its turn:",
        "Never edit or delete a letter you did not write.", "means moving it to `handled/`.",     # v19.2: at housekeeping
        "Anything only the owner decides, a decision that leaves a gap, or a spec that contradicts itself: into the "
        "next readiness review or your digest, with the options and your default, then take your next job.",
        "Do not wait.", "A wrong page is worse than a missing one.", "Attribute and cite.",
        "Distinguish verified from reported.", "Check the population, not its endpoints.", "That includes your own checks.",
        "Say what you do not know.", "Push back.", "Own an error in place, with the reason attached, and move on.",
        "Tell the owner what surprised you.",
        "Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page.",
        "You never edit your own rules:", "a rule that should change is an `issues` letter asking `a rules edit`.",
        "Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so.",
        "A broken import gives you no rules at all and nothing says so.",
        "that is a letter to `issues` before you do any work.")      # C2 (v19.7): was "a letter to the owner"

    # v19.3 (K8): written plain under a bold rule that moved to the planner's charter (test_v19_3_planner_pages)
    K8_LEFT = ("One left out breaks on the next merge.",)

    def page(self):
        return (REPO / "method" / "gap-hunt.md").read_text()

    def test_the_page_names_the_seven_kinds_and_the_nine_steps_within_its_cap(self):
        text = self.page()
        self.assertLess(len(text.split()), 1200)
        for kind in self.KINDS:
            with self.subTest(kind=kind):
                self.assertIn("`%s`" % kind, text)
        got = re.findall(r"^(\d)\. \*\*([^*]+?)[.:]?\*\*", text, re.M)
        self.assertEqual([int(n) for n, _ in got], list(range(1, 10)), "nine numbered steps")
        for (_, title), step in zip(got, self.STEPS):
            with self.subTest(step=step):
                self.assertTrue(title.startswith(step), title)
        # v19.3 (K9): "## Gap hunt" and "factory check vault --ready" retired with the readiness review
        for needle in ("found: review", "## Misses", "setup::", "waits_for", "factory board gap add", "--kind"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_vault_charter_cites_the_page_and_decides_each_gap_in_order(self):
        # v19.3 (K3, K8): a gap is a row of the unplanned board, filed by the planner as it plans; the vault decides the
        # ones that need the spec's words, in four steps (was: files each gap as a question note, `found:`, `kind:`)
        text = " ".join((AGENTS / "vault" / "charter.md").read_text().split())
        for needle in ("method/gap-hunt.md", "For a gap on your list, decide in this order:",
                       "factory board gap escalate <gap>", "vault.gap_section_limit", "Is it in doubt? Escalate;",   # R0490 (v19.7)
                       "`**Gap:** <gap>`", "`gap: <gap>`", "Board/Resolutions.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertNotIn("Questions/<goal>/", text)

    def test_the_vault_charter_keeps_every_rule_it_had(self):
        text = " ".join((AGENTS / "vault" / "charter.md").read_text().replace("\n> ", " ").split())
        import test_v19_2_pages as V19_2
        for rule in self.VAULT_RULES:
            with self.subTest(rule=rule):
                if not V19_2.removed_by_v19_2("agents/vault/charter.md", rule) and rule not in self.K8_LEFT:
                    self.assertIn(rule, text)                    # v19.2 lists what it replaced, v19.3 (K8) below
        self.assertLess(words(AGENTS / "vault" / "charter.md"), CHARTER_WORDS)

    def test_the_method_page_files_a_gap_as_a_question_note(self):
        text = " ".join((REPO / "method" / "vault-layout.md").read_text().split())
        for needle in ("`found: build`", "`found: review`", "`kind:`", "method/gap-hunt.md", "before any letter"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        review = " ".join((REPO / "method" / "working-with-the-owner.md").read_text().split())
        self.assertIn("unplanned board", review)                     # v19.3 (K9): the review's `## Gap hunt` retired
        self.assertIn("--misses", self.page())


class TestFilingRule(unittest.TestCase):
    """v17.1 (K4): one filing rule in every agent type's charter, within its cap, and in the protocol's "Finishing with
    a letter": a letter asking for nothing is filed once read; one acted on, once acted on; when a task or work order
    closes, every letter about it, even ones never answered one by one."""

    RULE = ("File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file "
            "every letter about it, answered one by one or not.")

    def test_each_type_s_charter_carries_it_within_its_cap(self):
        import test_v19_2_pages as V19_2
        for t in ("inspector", "vault", "millwright"):     # v19.3: the planner has no mail job (its own test); v2.0.0: the room reads the protocol
            with self.subTest(type=t):
                text = " ".join((AGENTS / t / "charter.md").read_text().replace("**", "").split())
                if not V19_2.removed_by_v19_2("agents/%s/charter.md" % t, self.RULE):   # v19.2 (K7): housekeeping
                    self.assertIn(self.RULE, text)
                self.assertLess(words(AGENTS / t / "charter.md"), CHARTER_WORDS)

    def test_the_protocol_says_the_same(self):
        text = (REPO / "mail" / "PROTOCOL.md").read_text()
        part = " ".join(text.split("## Finishing with a letter", 1)[1].split("\n## ", 1)[0].replace("**", "").split())
        for needle in ("move it into your own `handled/`", "asks for nothing", "read it, then file it",
                       "When a task or work order closes, every letter about it is filed", "answered one by one or not",
                       "unread or not", "factory mail sweep"):       # the review of #22, item 2: the two, apart
            with self.subTest(needle=needle):
                self.assertIn(needle, part)
        turn = " ".join(text.split("## Ending a turn", 1)[1].split("\n## ", 1)[0].replace("**", "").split())
        self.assertIn("at every stop", turn)
        self.assertLess(len(text.split()), 2000)


class TestReleaseCloses(unittest.TestCase):
    """v17.3 (K3): the millwright closes the `issues` letters a release names (`closes`, handed over by `factory apply
    kit`), one charter line within its cap: a one-line reply "fixed in vN: ..." to each sender, then filed; a letter
    the release does not name stays. The manifest page says the same."""

    def test_the_millwright_s_charter_line_within_its_cap(self):
        path = AGENTS / "millwright" / "charter.md"
        text = " ".join(path.read_text().replace("**", "").split())
        part = text.split("## 1. Install", 1)[1].split("## 2.", 1)[0]
        # v17.4 (K3) changed the second: a letter waiting on the kit is closed too
        for needle in ("closes", "still in `issues`, at its top or in `waiting/`", "reply to its sender in one line",
                       '"fixed in vN: <what changed>"', "then file it", "A letter it does not name stays"):
            with self.subTest(needle=needle):
                self.assertIn(needle, part)
        self.assertLess(words(path), CHARTER_WORDS)

    def test_the_manifest_page_says_it(self):
        text = " ".join((REPO / "docs" / "upgrade-toml.md").read_text().split())
        for needle in ('closes = ["<slug>", …]', "fixed in vN: <what changed>", "a letter the release does not name stays"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class TestIssuesWaiting(unittest.TestCase):
    """v17.4 (K3): issues has a middle state. The millwright moves a letter to issues/waiting/ once its report for the
    kit's maintainer is written, files its own reports straight there, closes a release's letters at the top or there,
    and each morning lists for the owner what waits there over 2 days, only when that list changed."""

    def text(self):
        return " ".join((AGENTS / "millwright" / "charter.md").read_text().replace("**", "").split())

    def test_the_charter_says_when_a_letter_waits(self):
        text = self.text()
        for needle in ("move the letter it came from to `issues/waiting/`, same name",
                       "your own report goes straight into `issues/waiting/`",
                       "still in `issues`, at its top or in `waiting/`",
                       "every letter in `issues/waiting/` older than 2 days",
                       "only when that list changed since your last"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertLess(words(AGENTS / "millwright" / "charter.md"), CHARTER_WORDS)

    def test_the_closing_job_says_the_same(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        self.assertIn("still in issues, at its top or in issues/waiting/", fleetkit.closes_job("v17.4", ["a-slug"]))


class TestMillwrightContact(unittest.TestCase):
    """v17.4 (K4): one wording for contact. The millwright never starts, stops, pokes, orders or directs a project's agent;
    a reply by letter to an agent that wrote to issues is its only contact, and a letter to the vault is how anything
    else reaches the project. "message" as contact is gone (a commit's message stays)."""

    def test_the_line_and_no_message(self):
        text = " ".join((AGENTS / "millwright" / "charter.md").read_text().replace("**", "").split())
        part = text.split("## What you never do", 1)[1].split("## ", 1)[0]
        for needle in ("Start, stop, poke, order or direct a project's agent.",
                       "A reply by letter to an agent that wrote to `issues` is your only contact,",
                       "and a letter to the vault is how anything else reaches the project."):
            with self.subTest(needle=needle):
                self.assertIn(needle, part)
        contact = [m.group(0) for m in re.finditer(r"[^.]*\bmessages?\b[^.]*", text)
                   if not any(w in m.group(0) for w in ("commit", "<message>", "the message plain text"))]
        self.assertEqual(contact, [], "message as contact")
        self.assertLess(words(AGENTS / "millwright" / "charter.md"), CHARTER_WORDS)


class TestOrchestratorWritesNoSettings(unittest.TestCase):
    """v17.5 (K2, the owner's decision of 11-15): the orchestrator wrote no agent's settings, page or rules, its own
    included. v19.3 (K10): it retired; the planner in its place writes the board alone, and a change the factory needs
    is a letter to issues. No page in the scanned folders still says it edits settings."""

    def text(self):
        return " ".join((AGENTS / "planner" / "charter.md").read_text().replace("**", "").split())

    def test_the_planner_writes_the_board_and_nothing_else(self):
        for needle in ("The board, by `factory board`, and nothing else", "no agent's directory and no part of the kit",
                       "A change the kit needs is a letter to the factory's `issues` mailbox",
                       "The write fence, its lanes, the hooks and the kit are not yours"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text())
        self.assertNotIn("you may edit", self.text().lower())
        self.assertLess(words(AGENTS / "planner" / "charter.md"), CHARTER_WORDS)

    def test_no_page_says_it_edits_settings(self):
        pattern = re.compile(r"(may )?edit(s|ing)? (the )?other agents'? settings|other agents' settings and roots|"
                             r"orchestrator excepted", re.I)
        found = []
        for folder in GENERIC_DIRS:
            base = REPO / folder
            if not base.is_dir():
                continue
            for path in base.rglob("*"):
                if path.suffix in (".md", ".py", ".js", ".toml") and path.is_file() and "tests" not in path.parts:
                    for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                        if pattern.search(line):
                            found.append("%s:%d" % (path.relative_to(REPO), n))
        for path in (REPO / "docs" / "build" / "factory.toml.md",):
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if pattern.search(line):
                    found.append("%s:%d" % (path.relative_to(REPO), n))
        self.assertEqual(found, [])


class TestVerdictLine(unittest.TestCase):
    """v17.3 (K5): every inspector letter that judges a commit carries one `**Verdict:**` line, one of four values, in
    its charter (one line, within its cap) and in the template its rulings use; OPEN.md's Q17 is closed."""

    LINE = "**Verdict:** tests accepted | tests rejected | done accepted | done not accepted"

    def test_the_charter_s_line_within_its_cap(self):
        # v19.2 (K5, K7): the verdict letter is retired: the inspector rules on the board, confirm or deny
        path = AGENTS / "inspector" / "charter.md"
        text = path.read_text()
        self.assertNotIn("mail/templates/verdict.md", text)
        self.assertIn("factory board rule <wo> --answer <file>", text)    # v22.2 (K1): its order-inspector's answer
        self.assertLess(words(path), CHARTER_WORDS)

    @unittest.skip("v19.2 (K7): the verdict template is retired; the ruling is the board's (test_v19_2_templates)")
    def test_the_template(self):
        text = (REPO / "mail" / "templates" / "verdict.md").read_text()
        head = text.split("\n\n", 1)[0]
        for label in ("**From:**", "**To:**", "**Date:**", "**Subject:**", "**Asking for:**", "**Task:**", "**Verdict:**"):
            with self.subTest(label=label):
                self.assertIn(label, head, "the line is in the header block, where it is read")
        self.assertIn(self.LINE.split(":** ", 1)[1], head)
        self.assertIn("reasons", text.split("\n\n", 1)[1].lower())

    def test_q17_is_closed(self):
        text = (REPO / "docs" / "build" / "OPEN.md").read_text()
        open_part, closed = text.split("\n## Closed", 1)
        self.assertNotIn("### Q17", open_part)
        self.assertRegex(closed, r"\*\*Q17 · [^*]+\*\* \([^)]*built in v17\.3")


class TestRepositoryTemplate(unittest.TestCase):
    """agents/component/CLAUDE.md: a repository's own page (V3): how its tests are run and tagged."""

    def test_says_how_tests_are_run_and_tagged(self):
        text = (AGENTS / "component" / "CLAUDE.md").read_text()
        for needle in ("{{test_command}}", "PYTHONPATH={{kit}}/testing", "-p factory_req", '@pytest.mark.req("',
                       "existing=True", 'run="owner"', "run:: owner", "pending-requirements.txt", "--run-owner",
                       "untagged", "#^", "method/spec-system.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class TestSettings(unittest.TestCase):
    def load(self, t):
        return json.loads((AGENTS / t / "settings.template.json").read_text())

    def test_parse_and_take_model_and_context_from_placeholders(self):
        for t in TYPES:
            s = self.load(t)
            with self.subTest(type=t):
                self.assertEqual(s["model"], "{{model}}")
                self.assertEqual(s["autoCompactWindow"], "{{context}}")

    def test_hooks_come_from_the_factory_hooks_folder(self):
        for t in TYPES:
            text = (AGENTS / t / "settings.template.json").read_text()
            with self.subTest(type=t):
                self.assertNotIn("_tools", text)
                self.assertIn("{{hooks}}/usage_gate/statusline_meter.py --config {{config}}", text)

    def test_drain_on_every_agent_with_a_mailbox(self):
        self.assertNotIn("drain_inbox", json.dumps(self.load("desk")), "v2.0.0: the desk has no mail to take up")
        for t in (t for t in TYPES if t != "desk"):
            s = self.load(t)
            with self.subTest(type=t):
                # v14, K2: the millwright too, a standing session whose mailbox is issues
                cmd = s["hooks"]["Stop"][0]["hooks"][0]["command"]
                # v20.6: its helpers under the factory's own interpreter, never the session's python3
                self.assertEqual(cmd, "{{hooks}}/drain_inbox/drain-inbox.sh --python {{python}} --config {{config}} {{stem}}")

    def test_committers_cannot_commit_all(self):
        for t in ("room",):
            perms = self.load(t)["permissions"]
            with self.subTest(type=t):
                self.assertIn("Bash(git commit *)", perms["allow"])
                self.assertIn("Bash(git commit -a*)", perms["deny"])
                self.assertIn("Bash(git commit --all*)", perms["deny"])

    def test_a_room_starts_any_kind_of_subagent(self):
        """v2.0.0 (part 4, K1): which kinds is the room's to decide, so its settings ask nobody and refuse none. The fence
        holds each of them as it holds the kit's own (hooks/write_fence/tests/run_suite.py, v2_0_0_copies)."""
        perms = self.load("room")["permissions"]
        self.assertIn("Agent", perms["allow"])
        self.assertEqual([a for a in perms["allow"] + perms["deny"] if a.startswith("Agent(")], [])

    def test_each_type_spawns_only_its_own_subagents(self):
        """v17.6 (K1, K2): the room its five (the scout added), the vault its two readers, the inspector the scout;
        the orchestrator and the millwright none (was: only the room, its four)."""
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        for t in TYPES:
            if t == "room":                               # v2.0.0 (part 4, K1): any
                continue
            allow = self.load(t)["permissions"]["allow"]
            agents = sorted(a for a in allow if a.startswith("Agent("))
            with self.subTest(type=t):
                self.assertEqual(agents, sorted("Agent(%s)" % n for n in factory_config.subagents_of(t)))


class TestReadme(unittest.TestCase):
    def test_no_specialist_row(self):
        text = (AGENTS / "README.md").read_text()
        self.assertNotRegex(text, r"(?m)^\| `?specialist")
        for name in SUBAGENTS:
            with self.subTest(subagent=name):
                self.assertIn("`%s.md`" % name, text)

    def test_defaults_table_matches_the_brief(self):
        text = (AGENTS / "README.md").read_text()
        for t, (model, ctx) in DEFAULTS.items():
            with self.subTest(type=t):
                self.assertRegex(text, r"\| %s \| %s \| %d \|" % (t, model, ctx))

    def test_every_placeholder_is_documented(self):
        readme = (AGENTS / "README.md").read_text()
        used = set()
        for p in template_files():
            used |= set(re.findall(r"\{\{(\w+)\}\}", p.read_text()))
        # The component template's own two are filled by fleet-agent-new from the repository, not the toml.
        used -= {"component", "test_command"}
        for name in sorted(used):
            with self.subTest(placeholder=name):
                self.assertIn("{{%s}}" % name, readme)


class TestSubagents(unittest.TestCase):
    def front(self, name):
        """-> ({key: value} from the front matter, the body)."""
        text = (AGENTS / "room" / (name + ".md")).read_text()
        _, head, body = text.split("---", 2)
        fields = {}
        for line in head.strip().splitlines():
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
        return fields, body

    def test_front_matter(self):
        for name in SUBAGENTS:
            fields, _ = self.front(name)
            with self.subTest(subagent=name):
                self.assertEqual(fields["name"], name)
                self.assertTrue(fields["description"])
                self.assertEqual(fields["model"], "haiku" if name == "triage" else "inherit")
                self.assertEqual(fields["omitClaudeMd"], "true")
                self.assertEqual(fields["hooks"], "{}")
                self.assertTrue(fields["maxTurns"].isdigit())

    def test_review_and_triage_cannot_write(self):
        # A read-only subagent gets an explicit tool list with nothing in it that writes or runs a command.
        for name in ("review", "triage"):
            fields, _ = self.front(name)
            with self.subTest(subagent=name):
                tools = {t.strip() for t in fields.get("tools", "").split(",") if t.strip()}
                self.assertTrue(tools, "an explicit tools list")
                self.assertEqual(tools - {"Read", "Grep", "Glob"}, set())

    def test_writers_have_tools_to_write(self):
        for name in ("test-maker", "implementation"):
            fields, _ = self.front(name)
            with self.subTest(subagent=name):
                self.assertNotIn("tools", fields, "inherits the room's tools")

    def test_test_maker_tags_every_test(self):
        _, body = self.front("test-maker")
        self.assertIn('@pytest.mark.req("', body)
        self.assertRegex(body, r"(?i)no untagged test")
        self.assertIn("run:: owner", body)
        self.assertRegex(body, r"(?i)fails? on the current code")
        self.assertRegex(body, r"(?i)existing behaviour")

    def test_implementation_never_edits_a_frozen_test(self):
        _, body = self.front("implementation")
        self.assertRegex(body, r"(?i)frozen")
        self.assertRegex(body, r"(?i)never (edit|change|touch)")
        self.assertRegex(body, r"(?i)say so and stop")

    def test_none_commits_or_writes_mail_or_the_vault(self):
        for name in SUBAGENTS:
            _, body = self.front(name)
            with self.subTest(subagent=name):
                self.assertRegex(body, r"(?i)never commit")
                self.assertRegex(body, r"(?i)no mailbox")


class TestDenylist(unittest.TestCase):
    def test_generic_folders_name_no_project_or_person(self):
        pats = deny_patterns()
        self.assertGreater(len(pats), 0)
        # What git would commit: tracked files and new ones not ignored. A build artefact such as a .pyc
        # carries the absolute path it was compiled at, and is never committed.
        listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "--cached", "--others", "--exclude-standard", "--"]
                                + list(GENERIC_DIRS), capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertTrue(listed)
        for rel in listed:
            p = REPO / rel
            if not p.is_file():
                continue
            for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
                for pat in pats:
                    # Name the file, line and pattern number; never print a literal value.
                    with self.subTest(file=rel, line=n, pattern=pats.index(pat)):
                        self.assertIsNone(pat.search(line))


if __name__ == "__main__":
    unittest.main()
