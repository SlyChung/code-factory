#!/usr/bin/env python3
"""v2.0.0 (part 2, K3): a space's page, its repository's CLAUDE.md: what it does, what others rely on, what is forbidden, how it is
tested, known traps. At most board.page_words; read by every subagent sent there; true at each commit.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_pages.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as Wd  # noqa: E402

NOW = W.NOW
PAGE = "# store\n\nIt keeps the parts.\n\n## What is forbidden\n\nNever delete a part.\n"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class Pages(Wd.Board):
    def setUp(self):
        super().setUp()
        self.repo = os.path.join(os.path.realpath(self.root), "builders", "store")

    def write(self, text, commit=True):
        with open(os.path.join(self.repo, "CLAUDE.md"), "w", encoding="utf-8") as h:
            h.write(text)
        if commit:
            git(self.repo, "add", "CLAUDE.md")
            git(self.repo, "commit", "-q", "-m", "the page")

    def rules(self, name="store"):
        import spaces
        return [(rule, line) for rule, line in spaces.check(self.config()) if ".page" in rule or "-page" in rule
                if "spaces.%s" % name in line]

    def picked(self):
        tid = self.new_task("Keep the store", component="store")
        r = self.run_board("add", "requirement", tid, "The store keeps every part", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-the-store", covers=["%s-r1" % tid.split("-")[1]])
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "builders", NOW)
        return oid

    def test_a_page_that_is_missing_is_named(self):
        self.assertEqual([r for r, _ in self.rules()], ["space.no-page"])
        self.write(PAGE)
        self.assertEqual(self.rules(), [])

    def test_the_cap(self):
        self.write("@/roots/builders.md\n\n" + "word " * 600)           # a room's own import line is no word of the page
        self.assertEqual(self.rules(), [])
        self.write("@/roots/builders.md\n\n" + "word " * 601)
        self.assertEqual([r for r, _ in self.rules()], ["space.page-long"])
        self.assertIn("601 words, past board.page_words, 600", self.rules()[0][1])
        self.write_config("\n[board]\npage_words = 700\n")
        self.assertEqual(self.rules(), [])
        import factory_config
        self.write_config("\n[board]\npage_words = 0\n")
        with self.assertRaisesRegex(factory_config.ConfigError, "board.page_words"):
            self.config()

    def test_a_page_that_is_not_on_the_branch_is_named(self):
        self.OWN_COPIES = True
        self.write_config("")
        self.write("# store\n", commit=False)
        self.assertEqual([r for r, _ in self.rules()], ["space.page-uncommitted"])
        self.write("# store\n")
        self.assertEqual(self.rules(), [])
        self.write("@/roots/builders.md\n\n# store\n", commit=False)
        self.assertEqual(self.rules(), [], "the import line is its agent's own")
        self.write("# store, more\n", commit=False)
        self.assertIn("is not on its branch main", self.rules()[0][1])
        self.OWN_COPIES = False
        self.write_config("")
        self.assertEqual(self.rules(), [])

    def test_a_page_with_the_template_s_blanks_left_in_it_is_named(self):
        self.write("# store\n\n## What this produces\n\n_(One paragraph.)_\n")
        self.assertEqual([r for r, _ in self.rules()], ["space.page-blank"])
        self.write("# store\n\n## How to test it\n\n`pytest`. _(What the suite does not cover.)_\n")
        self.assertEqual([r for r, _ in self.rules()], ["space.page-blank"], "in the middle of a line")

    def test_the_template_is_within_the_cap_and_asks_for_the_five_things(self):
        with open(os.path.join(KIT, "agents", "component", "CLAUDE.md"), encoding="utf-8") as h:
            text = h.read()
        self.assertLess(len(text.split()), 450, "a page needs room for its own words")
        for heading in ("What it does", "What others rely on", "What is forbidden", "How to test it", "Known traps"):
            self.assertIn("## " + heading, text)

    def test_the_brief_a_subagent_gets_holds_the_page(self):
        self.write(PAGE)
        oid = self.picked()
        r = self.run_board("brief", oid, where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        for words in ("Never delete a part.", "The store keeps every part", self.repo, "branch: main"):
            self.assertIn(words, r.stdout)
        os.unlink(os.path.join(self.repo, "CLAUDE.md"))
        self.assertIn("its page: none", self.run_board("brief", oid, where="builders").stdout)

    def test_the_brief_says_what_a_requirement_s_marks_ask(self):
        self.write(PAGE)
        oid = self.picked()
        requirements = self.board.requirements
        self.addCleanup(setattr, self.board, "requirements", requirements)
        self.board.requirements = lambda task: [dict(r, lines=list(r.get("lines") or []) + ["  run:: owner"]) for r in requirements(task)]
        import inspections
        rec = self.board.load(self.vault)
        self.assertIn('its test is marked `run="owner"`', "\n".join(inspections.work_brief(self.config(), rec, rec.orders[oid])))

    def test_the_brief_says_the_spec_s_words_as_they_are_now(self):
        import specpages
        self.write(PAGE)
        rid = "parts-kept-r1"
        specpages.put(self.vault, rid, words={rid: "The store keeps every part a year."})
        tid = self.new_task("Keep the store", component="store")
        r = self.run_board("add", "requirement", tid, "--spec", rid, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-the-store", covers=[rid])
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "builders", NOW)
        self.assertIn("^%s The store keeps every part a year." % rid, self.run_board("brief", oid, where="builders").stdout)
        specpages.put(self.vault, rid, words={rid: "The store keeps every part two years."})
        self.assertIn("^%s The store keeps every part two years." % rid, self.run_board("brief", oid, where="builders").stdout)

    def test_an_order_nobody_has_picked_has_no_brief(self):
        tid = self.new_task("Keep the store", component="store")
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-the-store")
        r = self.run_board("brief", oid, where="builders")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("only an order in work, or a reported one", r.stderr)

    def test_the_inspection_reads_the_page_as_the_commit_leaves_it(self):
        import inspections
        self.write(PAGE)
        rec = self.board.load(self.vault)
        old = git(self.repo, "rev-parse", "HEAD")
        self.write(PAGE.replace("Never delete", "Never move"))
        o = {"id": "wo7", "task": self.new_task("Keep it", component="store")}
        rec = self.board.load(self.vault)
        said = "\n".join(inspections.page_lines(self.config(), rec, o, old))
        self.assertIn("Never delete a part.", said)
        self.assertNotIn("Never move", said)

    def test_a_page_left_false_may_be_denied_for(self):
        import inspections
        self.assertIn("page false", inspections.QUESTIONS)
        kinds, strict, words = inspections.QUESTIONS["page false"]
        self.assertEqual((set(kinds), strict), ({inspections.TESTS, inspections.CODE}, False))
        self.assertIn("could say more", words)


if __name__ == "__main__":
    unittest.main()
