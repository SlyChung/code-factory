#!/usr/bin/env python3
"""v2.0.0 (part 4, K1): the room's rules page, and every rule of the one it took the place of.

    python3 -m unittest discover -s tests -p test_v2_0_0_room_rules.py
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARTER = ROOT / "agents" / "room" / "charter.md"


def flat(path):
    return " ".join(re.sub(r"\n> ?", "\n", path.read_text()).replace("**", "").split())


class TheRoomsPage(unittest.TestCase):
    def test_it_is_900_words_or_fewer(self):
        self.assertLessEqual(len(CHARTER.read_text().split()), 900)

    def test_the_five_rules_are_there(self):
        text = flat(CHARTER)
        for rule in ("Whoever wrote the tests does not write the code they test", "No agent passes its own work",
                     "Writes land only in the order's own copy", "No more subagents than there are places",
                     "No live data, no secret and no `.env` value goes in git, and nothing runs as root"):
            self.assertIn(rule, text)

    def test_no_named_subagent_is_a_step(self):
        self.assertIn("are tools you may use, never steps you must take", flat(CHARTER))

    def test_nothing_of_the_old_type_is_left(self):
        self.assertFalse((ROOT / "agents" / "trade").exists())
        import subprocess
        got = subprocess.run(["git", "-C", str(ROOT), "grep", "-ilw", "-E", "trades?", "--", "agents", "method", "mail", "hooks", "bin", "monitor", "testing",
                              "factory_mcp", "README.md", ":!bin/tests/fixtures", ":!monitor/static/fonts"], capture_output=True, text=True)
        self.assertEqual(got.stdout.split(), ["bin/tests/test_fleet_agent.py", "hooks/factory_config.py"], "the refusal that says what to write")

    def test_every_old_rule_is_listed_and_found_where_the_list_says(self):
        rows = [re.split(r"(?<!\\) \| ", line.strip()[2:-2]) for line in (ROOT / "docs" / "build" / "v2.0.0" / "ROOM-RULES.md").read_text().splitlines()
                if line.startswith("| ")][2:]
        self.assertEqual([r[0].replace("\\|", "|") for r in rows], json.loads((ROOT / "tests" / "fixtures" / "v2_0_0_trade_bold.json").read_text()))
        for rule, where, words in rows:
            with self.subTest(rule=rule[:60]):
                if where == "gone":
                    self.assertGreater(len(words.split()), 5, "why it is gone")
                else:
                    self.assertIn(words, flat(ROOT / where.strip("`")))


if __name__ == "__main__":
    unittest.main()
