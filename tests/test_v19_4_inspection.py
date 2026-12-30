#!/usr/bin/env python3
"""v19.4 (K2): the inspector rules from what its subagents return.

The procedures leave the charter for method/inspection.md, not read at start, and the three skills rendered from it.
The charter ends shorter than at the start (1,494 words) and keeps every rule it held then that was not moved to the
checklist (agents/inspector/test-inspector.md), the page or a definition; a rule retired says why.

    python3 -m unittest discover -s tests -p 'test_v19_4_inspection.py'
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bin"))

AT_START = 1494
# Every bold rule of agents/inspector/charter.md when this build began, in the words the signed v19.7 table
# (docs/build/v19.7/table.md) gave a rule it corrected or reasoned
RULES = (
    "These are your rules for being an inspector, the same in every factory.",
    "You measure the code against the spec.",
    "You accept the tests before any code is written, you judge whether a task is done, and you rerun the tests on every "
    "merge.",
    "Only you can say a task is done; you never block a merge.",
    "Everything marked done must be provable by tests at any moment.",
    "The conformance record is yours alone:",
    "You work one order at a time from your job list, `factory board jobs <you>`, by `method/the-loop.md`:",
    "The board holds where each order stopped; you keep no note of your own.",
    "Accept a test only if",                                    # v19.7 (C22)
    "Each new test must also be able to pass:",
    "A requirement that can't be tested as written is not accepted:",
    "Tests follow the spec.",
    "A changed or deleted frozen test is accepted only if every requirement tagged on it is one of those;",      # v2.0.0 (K4)
    "from then on those tests are frozen.",
    "a listed test that passes, or a listed ID with no test, is a red suite: report it.",
    "Write every requirement's row as it now stands, `failing` or `passing`, at that commit:",
    "tell the vault",
    "A test with no requirement tag shouldn't exist:",
    "A merge tied to no task is drift:",
    "Run `factory check citations` with these readings:",
    "None of the task's requirements is still on the pending list.",
    "Run `factory table check` on each generated file its orders carried",
    "On done, close each requirement in its `replaces:`",
    "When you confirm the last task in a phase, check its goal:",
    "write them in the goal's own conformance note, in the same table,",
    "A goal is ready for the owner's review only on your word;",
    "Read a spec section's current text when you judge a task against it.",
    "One exception:",
    "the verdict stays yours,",
    "A test that needs root, a network or real data is not yours to run.",
    "A run request is filed by its form, `factory board run`;",
    "A requirement waits on the owner (`owner run`) once its run request is in the goal's close batch; a task is done "
    "when every requirement passes or waits on the owner; a goal is accomplished only when none waits.",
    "A requirement marked `check:: vault · <paths>` (bare, the whole vault) has no test:",
    "say so before the findings.",
    "Mail is read at housekeeping, or as a mail order:",        # v19.7 (C20)
    "A letter never carries a status:",                         # v19.7: its reason follows (R0035)
    "Block, gate or hold a merge:",                             # v19.7 (R0036)
    "Fix anything,",
    "Commission work.",
    "Change a requirement or the spec.",
    "Install anything:",                                        # v19.7 (R0040)
    "Fix the factory.",
    # v19.7 (R0042, to code): "It cannot release code past tests you haven't accepted, and it cannot call a task
    # done." left the charter (tests/test_v19_2_pages.py REMOVED)
    "The shared rules are the kit's `method/how-the-factory-works.md`;",
    "Together they win over any other page.",
    "Read them.",
    "Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page,",
    "You never edit your own rules:",
    "An import that names a renamed page is an `issues` letter asking `a rules edit`.",  # v19.7 (C17)
    "A broken import gives you no rules at all and nothing says so.",
    "If you cannot see this section, an import did not resolve:",
)
# Rules whose words changed with what they say, and why
RETIRED = {
    "A git hook in each repository pokes you on every merge.": "a merge is an order on the list (K4)",
    "run that repository's tests at the newest.": "the test-runner runs them (K2): 'Brief the `test-runner`' on the page",
    "you rule.": "'Then rule' on the page, and the charter's 'rule from what your subagents return'",
    "Diff the task's tests against the commit you accepted.": "the test-runner's brief (K2): 'a frozen test that "
                                                              "changed fails the task'",
    "Run them.": "the test-runner (K2)",
    "Read the code against the spec sections the task builds.": "the code-checker (K2), one for each requirement",
    "Then rule on the board: confirm, or deny with why.": "'Then rule: confirm, or `deny --failed`' on the page (K3)",
    "Run them in a throwaway copy of the repository, never in the repository itself,": "every definition's and the "
                                                                                       "page's 'Running tests'",
    "Record the command and the commit you ran.": "each definition's, and the charter's 'with the command and the "
                                                  "commit recorded'",
    "You rule on the board, `factory board rule <wo> confirm`, or `deny` with your reasons as its notes;":
        "K3 names the requirement: `deny --failed <requirement>`",
    "The vault's conformance folder, which is its own repository and yours to commit, your own directory, and letters; "
    "the board only by your forms and rulings. Nothing else:": "unchanged; kept below by its first words",
}


def flat(text):
    return " ".join(re.sub(r"\n>? ?", " ", text).replace("**", "").split())


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as h:
        return h.read()


PLACES = ("agents/inspector/charter.md", "agents/inspector/test-inspector.md", "agents/inspector/test-runner.md",
          "agents/inspector/code-checker.md", "agents/inspector/order-inspector.md", "method/inspection.md")


def removed_by_v19_4(page, sentence):
    """For the earlier releases' "every rule stays" tests: where v19.4 took a rule of the inspector's charter (a
    definition or the page, by its words), or why it retired it; None if it did neither."""
    if page != "agents/inspector/charter.md":
        return None
    s = flat(sentence)
    for rule, why in RETIRED.items():
        if s and (s in flat(rule) or flat(rule) in s):
            return "retired by v19.4: %s" % why
    moved = [p for p in PLACES[1:] if s and s in flat(read(p))]
    return "moved by v19.4 to %s" % moved[0] if moved else None


class TheCharter(unittest.TestCase):
    def test_it_ends_shorter_than_at_the_start(self):
        n = len(read("agents/inspector/charter.md").split())
        self.assertLess(n, AT_START)
        self.assertLess(n, 1500)

    def test_every_rule_is_kept_moved_or_retired_with_why(self):
        texts = {p: flat(read(p)) for p in PLACES}
        for rule in RULES:
            with self.subTest(rule=rule[:60]):
                where = [p for p, t in texts.items() if flat(rule) in t]
                self.assertTrue(where, "a rule left: %s" % rule)
        self.assertIn(flat("Nothing else:"), texts["agents/inspector/charter.md"])
        for rule, why in RETIRED.items():
            with self.subTest(retired=rule[:60]):
                self.assertTrue(why)

    def test_it_says_the_inspector_reads_no_code_and_runs_no_suite_in_its_own_session(self):
        text = flat(read("agents/inspector/charter.md"))
        self.assertIn("you read no repository's code or tests there and run no suite there", text)
        self.assertIn("method/inspection.md", text)
        self.assertIn("the verdict stays yours,", text)
        self.assertNotIn("A git hook in each repository pokes you", text)

    def test_the_earlier_releases_find_where_each_rule_went(self):
        before = [r for r in RULES if flat(r) not in flat(read("agents/inspector/charter.md"))]
        self.assertTrue(before, "the charter's procedures moved")
        for rule in before:
            with self.subTest(rule=rule[:60]):
                self.assertTrue(removed_by_v19_4("agents/inspector/charter.md", rule))
        for rule in RETIRED:
            with self.subTest(retired=rule[:60]):
                self.assertIn("retired by v19.4", removed_by_v19_4("agents/inspector/charter.md", rule))
        self.assertIsNone(removed_by_v19_4("agents/trade/charter.md", "Run them."))

    def test_the_page_is_not_read_at_start(self):
        for page in ("agents/inspector/charter.md", "agents/inspector/CLAUDE.md"):
            self.assertNotRegex(read(page), r"@\S*inspection\.md", "the page is read when an order is picked")
        self.assertLess(len(read("method/inspection.md").split()), 2000)


class TheSkills(unittest.TestCase):
    def test_each_is_its_page_s_section(self):
        import kitskills
        for name in ("inspect-a-tests-order", "inspect-a-code-order", "work-a-merge"):
            with self.subTest(name=name):
                self.assertIn(("inspector", name), kitskills.SKILLS)
                self.assertEqual(read("agents/inspector/skills/%s/SKILL.md" % name),
                                 kitskills.render("inspector", name))

    def test_a_skill_that_differs_from_its_page_fails_the_check(self):
        import contextlib
        import io
        import tempfile
        from unittest import mock
        import kitskills
        with tempfile.TemporaryDirectory() as tmp:
            changed = os.path.join(tmp, "SKILL.md")
            with open(changed, "w", encoding="utf-8") as h:
                h.write(read("agents/inspector/skills/work-a-merge/SKILL.md").replace("checked", "verified"))
            real = kitskills.path_of
            out = io.StringIO()
            with mock.patch.object(kitskills, "path_of", lambda k, n: changed if n == "work-a-merge" else real(k, n)), \
                    contextlib.redirect_stdout(out):
                self.assertEqual(kitskills.main(["check"]), 1)
            self.assertIn("stale", out.getvalue())

    def test_the_inspector_is_installed_with_them(self):
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        import factory_config
        for name in ("inspect-a-tests-order", "inspect-a-code-order", "work-a-merge"):
            self.assertIn(name, factory_config.skills_of("inspector"))


class TheCheckOrder(unittest.TestCase):
    """#45's third review, ruling 1, merged in: an all-met task's check order (`kind: met`) has its procedure on the
    page, and the code-order skill carries it."""

    def test_the_page_says_how_a_check_order_is_inspected(self):
        text = flat(read("method/inspection.md"))
        self.assertIn("## Inspecting a check order (`kind: met`)", read("method/inspection.md"))
        self.assertIn("Brief one `code-checker` for each requirement, with its `met::` place", text)
        self.assertIn("Propose: confirm only if each meets", text)    # v22.2: the order-inspector proposes
        self.assertIn("the planner replaces it", text)

    def test_the_code_order_skill_carries_it(self):
        import kitskills
        self.assertIn("Inspecting a check order", kitskills.render("inspector", "inspect-a-code-order"))


if __name__ == "__main__":
    unittest.main()


class Review46(unittest.TestCase):
    """The review of #46 (finding 4): what the page asks before a ruling is read by a subagent, never by the inspector's
    own session, whose read hook refuses a repository's files: the pending list, the tests with no requirement tag and
    the frozen tests changed since the accepted commit are in the test-runner's brief and in what it returns."""

    def read(self, rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as h:
            return h.read()

    @staticmethod
    def words(text):
        return " ".join(text.split())

    def test_the_test_runner_returns_what_the_page_rules_on(self):
        text = self.read("agents/inspector/test-runner.md")
        returns = self.words(text.split("## What you return", 1)[1])
        for words in ("pending list", "no requirement tag", "frozen test"):
            with self.subTest(words=words):
                self.assertIn(words, returns)

    def test_the_page_has_a_subagent_read_the_pending_list(self):
        page = self.read("method/inspection.md")
        code = page.split("## Inspecting a code order", 1)[1].split("\n## ", 1)[0]
        first = code.split("\n1. ", 1)[1].split("\n2. ", 1)[0]
        self.assertIn("test-runner", self.words(first), "a code order's first step names who reads the pending list")
        merge = page.split("## Working a merge order", 1)[1].split("\n## ", 1)[0]
        self.assertIn("no requirement tag", self.words(merge.split("\n1. ", 1)[1].split("\n2. ", 1)[0]),
                      "the merge's brief asks the test-runner for the tests with no requirement tag")
