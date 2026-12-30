#!/usr/bin/env python3
"""The review of #25 (v17.4), items 1, 3 and 4, each shown failing first (2 is the fence's group v17_5_page_delete, 5 the
read hook's MillwrightReadLimits, 6 monitor/tests/display_review25.test.js).

  1  #24's follow-up: "question" and "ruling" are no ask when the same clause says it is answered, settled, ruled or
     closed: "nothing; your question answered" is the orchestrator's usual notice
  3  nobody was told to commit the re-rendered pages: `factory apply kit` and `factory apply settings` file one letter to
     the vault, from `factory`, naming the pages and asking it to commit them as they are; an ask, not a notice
  4  the millwright could never be judged silent: its lane is its pane's last output, and the poke's own echo is output.
     Its pane's time says only whether it is idle; its sign of life is a first read

    python3 -m unittest discover -s bin/tests -p 'test_review25.py'
"""
import glob
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit as K  # noqa: E402
import test_fleetsettings as S  # noqa: E402
import test_millwright_wakes as MW  # noqa: E402
from test_fleetwatch import NOW  # noqa: E402

import fleetwatch  # noqa: E402
import mailclosed  # noqa: E402


class Notices(unittest.TestCase):
    def test_a_question_answered_is_a_notice(self):
        for ask in ("nothing; your question answered", "nothing; your placement question answered",
                    "nothing: the ruling settled", "none; your question closed", "nothing. Your question was answered"):
            self.assertTrue(mailclosed.is_notice(ask), ask)

    def test_a_question_still_open_asks(self):
        for ask in ("nothing for now; one question for you", "nothing; a ruling wanted", "nothing; your question",
                    "nothing; question answered, and a decision on the zone"):
            self.assertFalse(mailclosed.is_notice(ask), ask)


def vault_letters(box):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(box, "*.md")))


def from_factory(box):
    """The letters in `box` whose sender, as the name says it, is the kit's own `factory`."""
    return [n for n in vault_letters(box) if re.match(r"^\d{4}-\d\d-\d\d-factory-", n)]


def read(path):
    with open(path) as h:
        return h.read()


class PagesLetterKit(K.Kit):
    def test_apply_kit_asks_the_vault_to_commit_the_pages_it_wrote(self):
        with open(self.P("vault/_roots/builders.md"), "w") as h:
            h.write("# builders\n\n## This factory\n\n| | |\n| --- | --- |\n| **Kit** | `x`, release v0 |\n\n## Own\n\nx\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        box = self.P("correspondence/keeper")
        mine = from_factory(box)
        self.assertEqual(len(mine), 1, vault_letters(box))
        text = read(os.path.join(box, mine[0]))
        self.assertIn("**From:** factory", text)
        self.assertIn(self.P("vault/_roots/builders.md"), text)
        self.assertIn("commit", text)
        ask = mailclosed.head(os.path.join(box, mine[0]))["asking for"]
        self.assertTrue(ask.startswith("a vault update"), ask)
        self.assertFalse(mailclosed.is_notice(ask), "an ask, not a notice")
        self.assertIn("letter to keeper", out)

    def test_no_page_written_no_letter(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(from_factory(self.P("correspondence/keeper")), [])


class PagesLetterSettings(unittest.TestCase):
    setUp, env, factory, edit_toml = S.Settings.setUp, S.Settings.env, S.Settings.factory, S.Settings.edit_toml

    def test_apply_settings_asks_the_vault_to_commit_the_pages_it_wrote(self):
        box = os.path.join(self.root, "mail", "vault")          # factory init names the vault `vault` here
        before = set(vault_letters(box))
        self.edit_toml('name = "Owner"', 'name = "The Owner"')
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        new = [n for n in vault_letters(box) if n not in before]
        self.assertEqual(len(new), 1, new)
        self.assertEqual(new, from_factory(box))
        text = read(os.path.join(box, new[0]))
        self.assertIn(os.path.join(self.root, "vault", "_roots", "builders.md"), text)
        self.assertIn("as they are", text)


class MillwrightSilence(MW.Base):
    """Item 4: the pane's time says whether the millwright is idle; only a first read answers a poke."""

    def run_mail(self, now, pane, reads=None):
        first = {("wright", "2026-11-01-builders-a-stale-line.md")} if reads else set()   # a first read marks it read
        return fleetwatch.mail_pass(self.config(), now, lanes={}, poke=lambda s, l: self.poked.append((now, s, l)),
                                    running=lambda s: True, gate_shut=lambda: False, reads=first,
                                    read_times=reads or {}, activity=lambda stem: pane(now))

    def test_the_poke_s_echo_is_not_an_answer(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        echo = lambda now: (self.poked[-1][0] + 1) if self.poked else NOW - 3600   # noqa: E731  the poke prints itself
        for minutes in range(0, 40, 5):
            self.run_mail(NOW + minutes * 60, echo)
        kinds = [e["kind"] for e in self.log(every=True) if e.get("agent") == "wright"]
        self.assertIn("silent", kinds, kinds)

    def test_a_first_read_answers(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        echo = lambda now: (self.poked[-1][0] + 1) if self.poked else NOW - 3600   # noqa: E731
        self.run_mail(NOW, echo)
        for minutes in range(5, 40, 5):
            self.run_mail(NOW + minutes * 60, echo, reads={"wright": NOW + 120})
        kinds = [e["kind"] for e in self.log(every=True) if e.get("agent") == "wright"]
        self.assertNotIn("silent", kinds, kinds)

    def test_the_pane_still_says_busy(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.run_mail(NOW, lambda now: now - 30)
        self.assertEqual(self.poked, [], "it printed 30 s ago: busy, not poked")


if __name__ == "__main__":
    unittest.main()
