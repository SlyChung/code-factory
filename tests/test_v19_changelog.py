"""v19 (K3): the CHANGELOG's v19 entry, the release the first factory installs: its headline, one line per point
release it carries, the defaults and what no hook enforces gathered from them, what each agent type will notice, the
first day, and one upgrading list in the order the catch-up test proves (bin/tests/test_v19_catchup.py).

    python3 -m unittest discover -s tests -p 'test_v19_changelog.py'
"""
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def entry():
    with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as h:
        text = h.read()
    start = text.index("\n## v19\n")
    return text[start:text.index("\n## ", start + 5)]


def section(name):
    e = entry()
    start = e.index("\n### %s" % name)
    end = e.find("\n### ", start + 5)
    return e[start:end if end != -1 else len(e)]


class TheEntry(unittest.TestCase):
    def test_the_headline(self):
        self.assertIn("v19: the release the first factory installs, carrying v18.1 to v18.7.", " ".join(entry().split()))

    def test_one_line_per_point_release(self):
        text = " ".join(section("The point releases it carries").split())
        for release, words in (("v18.1", "an install the millwright can finish"),
                               ("v18.2", "the kit holds the stages and the board's task states"),
                               ("v18.3", "the vault decides"), ("v18.4", "fewer trips to the owner"),
                               ("v18.5", "a question no longer stops a task"), ("v18.6", "ready to be read by strangers"),
                               ("v18.7", "the factory's MCP server")):
            with self.subTest(release=release):
                self.assertRegex(text, r"\*\*%s:\*\* %s" % (re.escape(release), re.escape(words)))

    def test_the_sections(self):
        for name in ("The point releases it carries", "What the catch-up test found", "One loop, one order",
                     "Defaults one edit can undo", "What no hook enforces", "What each agent will notice",
                     "The first day", "Upgrading from v18"):
            with self.subTest(section=name):
                self.assertIn("\n### %s" % name, entry())

    def test_the_defaults_gathered(self):
        text = section("Defaults one edit can undo")
        for key in ("floor.enabled", "floor.stall_hours", "questions.provisional", "runs.standing", "runs.suggest_min",
                    "runs.standing_watch", "mcp.enabled", "mcp.name", "scribe", "mail-clerk"):
            with self.subTest(key=key):
                self.assertIn(key, text)

    def test_each_agent_type_one_line_and_the_orchestrator_no_longer_stands(self):
        text = section("What each agent will notice")
        for kind in ("The vault", "The orchestrator", "The inspector", "A trade", "The millwright"):
            with self.subTest(kind=kind):
                self.assertEqual(text.count("**%s:**" % kind), 1)
        self.assertIn("no longer stands", text)

    def test_the_upgrading_list_in_order(self):
        text = section("Upgrading from v18")
        steps = re.findall(r"(?m)^(\d+)\. ", text)
        self.assertEqual(steps, [str(n) for n in range(1, len(steps) + 1)], "one list, numbered in order")
        flat = " ".join(text.split())
        order = ["git -C", "factory apply kit v19", "factory verify", "factory mcp settings", "systemctl disable --now",
                 "factory down", "factory up", "status", "factory-monitor.sh",
                 "factory standing candidates", "factory mail sweep"]
        at = [flat.find(w) for w in order]
        self.assertNotIn(-1, at, dict(zip(order, at)))
        self.assertEqual(at, sorted(at), "the steps in the order the catch-up proves: %s" % dict(zip(order, at)))
        self.assertNotIn("factory apply settings", flat, "the install writes the settings itself (v18.1)")
        self.assertNotIn("factory monitor restart", flat, "no such command")
        self.assertNotIn("carried forward::", flat, "the accomplished goal has nothing undone: the vault adds no line")
        self.assertNotIn("factory restart", flat, "factory up has started the vault on its workers already (#41, item 4)")
        first = " ".join(section("The first day").split())
        self.assertNotIn("carried forward::", first)
        self.assertNotIn("not carried", first)
        self.assertIn("your chores", first, "the owner's chores on Health, his")

    def test_the_owner_s_default(self):
        text = " ".join(section("Defaults one edit can undo").split())
        self.assertIn("no chore that is not a trade's", text)
        self.assertIn("no task that waits on a task not done", text)

    def test_the_row(self):
        with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as h:
            self.assertRegex(h.read(), r"(?m)^\| v19 \| at the tag \| The release the first factory installs, carrying "
                                       r"v18\.1 to v18\.7 \|")


if __name__ == "__main__":
    unittest.main()
