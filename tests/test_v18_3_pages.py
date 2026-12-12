"""v18.3 (K3): the vault's charter keeps the words and hands over the rest. Its "Subagents" section becomes the rules
below, a new method page holds the how, and the charter stays under 1,500 words: description is cut, never a rule.
Every bold sentence of the vault's charter as v18.2 shipped it (tests/fixtures/v18_2_vault_bold.json) that is not in
its "Subagents" section is still there, word for word.

    python3 -m unittest tests.test_v18_3_pages
"""
import json
import pathlib
import re
import unittest

import test_v19_2_pages as V19_2

ROOT = pathlib.Path(__file__).resolve().parent.parent
BEFORE = json.loads((ROOT / "tests" / "fixtures" / "v18_2_vault_bold.json").read_text())
CHARTER = ROOT / "agents" / "vault" / "charter.md"
PAGE = ROOT / "method" / "vault-workers.md"


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def flat(text):
    return " ".join(text.replace("**", "").split()).lower()


def section(text, heading):
    return text.split("## " + heading, 1)[1].split("\n## ", 1)[0]


class TheCharter(unittest.TestCase):
    def test_every_bold_sentence_not_about_subagents_stays(self):
        now = set(bold(CHARTER.read_text()))
        for s in BEFORE["all"]:
            if s in BEFORE["subagents"] or V19_2.removed_by_v19_2("agents/vault/charter.md", s):
                continue                    # v19.2 replaced it, and lists why (test_v19_2_pages)
            with self.subTest(sentence=s[:70]):
                self.assertIn(s, now)

    def test_under_its_cap(self):
        self.assertLess(len(CHARTER.read_text().split()), 1500)

    def test_the_subagents_rules(self):
        sub = flat(section(CHARTER.read_text(), "Subagents"))
        for needle in ("you keep, word for word, every requirement sentence, every decision, every ruling",
                       "the text of every letter you send", "write them into the brief", "hand over the rest",
                       "laying a page out", "moving text", "links and block ids", "marking sections built",
                       "front matter", "filing", "three or more tool calls",
                       "more into your context than you need afterwards", "a single call you make yourself",
                       "jobs of one kind go together in one brief", "a claim until its check line is in the result",
                       "run the check yourself", "one scribe at a time", "never name a model",
                       "a dirty tree after a worker", "method/vault-workers.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, sub)

    def test_the_page_is_not_read_at_start(self):
        governs = section(CHARTER.read_text(), "What governs")
        self.assertNotIn("vault-workers", governs)


class ThePage(unittest.TestCase):
    def test_it_exists_under_its_cap(self):
        self.assertTrue(PAGE.is_file())
        self.assertLess(len(PAGE.read_text().split()), 2000)

    def test_a_brief_for_each_worker_with_one_worked_example_each(self):
        text = PAGE.read_text()
        for worker in ("The reader", "The scribe", "The mail clerk"):
            with self.subTest(worker=worker):
                self.assertIn("## " + worker, text)
        # v19.7 (C60): the second reader is the planner's (v19.3), and its section left the vault's page
        self.assertNotIn("## The second reader", text)
        self.assertEqual(len(re.findall(r"(?m)^### Example", text)), 3, "one worked example each")

    def test_what_to_do_with_a_dirty_tree(self):
        self.assertIn("## A dirty tree", PAGE.read_text())
        self.assertIn("git status", PAGE.read_text())

    def test_the_one_exception_to_the_trade_commits_never_a_subagent(self):
        text = flat(PAGE.read_text())
        self.assertIn("the trade commits, never a subagent", text)
        self.assertIn("the one exception", text)


if __name__ == "__main__":
    unittest.main()
