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
)
TEMPLATES = ("done.md", "blocked.md", "task.md", "question.md", "issue.md")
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
