"""v18.7 (K1.1, K4): the pages a reader meets say the factory's MCP server, not the mailroom, and the vault knows the
form a design session's ruling, confirmation, overturn or package arrives in, and applies it as written.

    python3 -m unittest discover -s tests -p 'test_v18_7_pages.py'
"""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as h:
        return h.read()


def words(rel):
    return len(read(rel).split())


AGENT_PAGES = ("mail/PROTOCOL.md", "method/handoff.md", "method/naming.md", "method/working-with-the-owner.md")


class TheName(unittest.TestCase):
    def test_no_agent_page_says_mailroom(self):
        for rel in AGENT_PAGES:
            with self.subTest(page=rel):
                self.assertNotRegex(read(rel).lower(), r"\bmailroom\b")

    def test_the_protocol_names_the_server_which_only_reads(self):
        text = " ".join(read("mail/PROTOCOL.md").split())
        self.assertIn("### The factory's MCP server", read("mail/PROTOCOL.md"))
        self.assertIn("**It only reads:** it files no letter and pokes nobody, and no chat has a mailbox.", text)
        self.assertNotIn("<design session>/", text)                     # v2.0.0 (part 5, K5): no outside sender

    def test_the_server_s_own_readme(self):
        text = read("factory_mcp/README.md")
        self.assertTrue(text.startswith("# The factory's MCP server"), text[:60])
        for needle in ("[mcp]", "factory up", "FACTORY_MCP_SECRET", "MAILROOM_SECRET", "mailroom.json"):
            self.assertIn(needle, text)

    def test_the_caps(self):
        self.assertLess(words("mail/PROTOCOL.md"), 2000)
        self.assertLess(words("method/working-with-the-owner.md"), 2000)


class TheRulingForm(unittest.TestCase):
    def test_the_template(self):
        text = read("mail/templates/ruling.md")
        for needle in ("**Rules:** [[", "**Confirms:** [[", "**Overturns:** [[", "```markdown", "provisional: confirmed",
                       "provisional: overturned", "overturned_by:"):
            self.assertIn(needle, text)

    def test_the_vault_applies_it_as_written(self):
        text = " ".join(read("method/working-with-the-owner.md").split())
        self.assertIn("`mail/templates/ruling.md`", text)
        self.assertIn("apply it as written, where your own rules allow", text)     # the owner's call on #40
        self.assertIn("where the vault's own rules allow", " ".join(read("mail/templates/ruling.md").split()))
        self.assertRegex(text, r"package")

    def test_the_kit_writes_and_reads_the_template_s_lines(self):
        src = read("bin/rulings.py")                                    # v2.0.0 (part 5): the dashboard's answers
        for line in ("**Rules:**", "**Place:**"):
            self.assertIn(line, src)


if __name__ == "__main__":
    unittest.main()
