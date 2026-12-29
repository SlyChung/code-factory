"""v18 (K2): loose ends across v17.1 to v17.11 (claude_code_dev's V18 brief).

  commands  the three `factory table` commands, `factory mail sweep` (and --old-names), `factory fresh` and
            `factory run`'s --chain and --batch are in `factory`'s usage text and the README's command list
  one loop  the watcher's passes in one stated order, the fresh pass before the notice batch: the usage text, the
            watcher's own docstring and the v18 CHANGELOG entry say the order the code runs
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bin"))

import factorycli  # noqa: E402


def readme():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as h:
        text = h.read()
    return text[text.index("| `factory ...` | What it does |"):].split("\n\n", 1)[0]


class Commands(unittest.TestCase):
    WANT = ["table make", "table install", "table check", "mail sweep", "--old-names", "fresh", "--chain", "--batch"]

    def test_the_usage_text_names_each(self):
        for w in self.WANT:
            self.assertIn(w, factorycli.USAGE, w)
        self.assertRegex(factorycli.USAGE, r"run <number\|id> \[--chain\]")
        self.assertRegex(factorycli.USAGE, r"run --batch <name>")

    def test_the_readme_command_list_names_each(self):
        table = readme()
        for w in self.WANT:
            self.assertIn(w, table, w)

    def test_fresh_says_it_restarts_the_long_lived_agents_not_only_a_trade(self):
        line = factorycli.USAGE[factorycli.USAGE.index("  fresh --once"):].split("\n  mail", 1)[0]
        self.assertNotIn("an idle trade", line)
        # V20 (K3): every type the pass covered works orders and is cleared at each order's end (v19.2), so the line
        # says why none is restarted, and names no handoff note
        self.assertIn("why none is restarted", line)


ORDER = ["runs", "floor", "mail", "morning"]    # v18.2: the floor pass, before mail; V20 (K3): no fresh pass named


class OneLoop(unittest.TestCase):
    def test_the_usage_text_names_the_passes_in_the_order_they_run(self):
        line = factorycli.USAGE[factorycli.USAGE.index("  watch [--once"):].split("\n  fresh --once", 1)[0]
        found = [w for w in re.findall(r"\b(fresh|runs|floor|mail|open|morning)\b pass", line)]
        self.assertEqual(found, ORDER, line)

    def test_the_watcher_says_the_order_it_runs(self):
        with open(os.path.join(ROOT, "bin", "fleetwatch.py"), encoding="utf-8") as h:
            text = " ".join(h.read().split())          # the docstring's lines wrap
        # the second review of #44 (F1): the loop's pass after the floor pass
        self.assertIn("fresh, then runs, floor, loop, mail, open and morning; the notice batch, the stuck report and the "
                      "roll call close the mail pass", text)
        self.assertNotIn("fresh, then mail and open", text)


if __name__ == "__main__":
    unittest.main()
