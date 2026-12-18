#!/usr/bin/env python3
"""v20.4 (K1): the input box is found on the screen the factory actually makes.

On v20.3 the first factory typed nothing to any agent: `factory up` starts every agent named (`claude -n <name>`), the
CLI prints that name at the right end of the box's top rule, and `typist.box()` took a rule to be a line of `─` and
nothing else. These fixtures are captures of the real CLI (v2.1.352, `capture-pane -e -J -p`, 2026-12-18), started as
`factory up` starts an agent, named; their words are invented, their drawing kept (bin/tests/fixtures/cli-2.1.352/).

    python3 -m unittest discover -s bin/tests -p 'test_v20_4_box.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)
import typist  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "cli-2.1.352")


def pane(name):
    with open(os.path.join(FIX, name + ".txt"), encoding="utf-8") as h:
        return h.read()


class RealCli(unittest.TestCase):
    """Each capture of the real CLI, as `factory up` starts an agent: the box is read."""

    def test_named_with_an_empty_box(self):
        self.assertEqual(typist.box(pane("named-empty")), "")

    def test_named_with_the_hint_in_an_empty_box_and_a_notice_above(self):
        self.assertEqual(typist.box(pane("named-notice-and-hint")), "")

    def test_named_with_text_typed(self):
        self.assertEqual(typist.box(pane("named-typed")), "Open the stock list for store nine")

    def test_named_with_a_wrapped_line(self):
        self.assertEqual(" ".join(typist.box(pane("named-wrapped")).split()),
                         " ".join("word%d" % i for i in range(40)))

    def test_named_with_a_status_line_below(self):
        self.assertEqual(typist.box(pane("named-status-line")), "")

    def test_the_pane_of_the_brief_is_an_empty_box_where_v20_3_read_none(self):
        # v20.3 read this pane as no box (`unread`) and typed nothing: the box is there and empty
        self.assertEqual(typist.box(pane("named-the-brief-pane")), "")

    def test_a_dialog_with_a_prompt_mark_is_no_box(self):
        # the trust dialog draws `❯ No, exit` under a rule, with no rule under it: an Enter there would answer it
        self.assertIsNone(typist.box(pane("dialog-trust")))


class NamedRule(unittest.TestCase):
    """A box's top rule may carry text, at either end; the box is the prompt line with a rule under it and a line that
    is mostly rule over it."""
    GREY = "\x1b[38;5;244m%s\x1b[39m"

    def read(self, top, bottom=None):
        bottom = bottom or self.GREY % ("─" * 80)
        return typist.box("\n".join(["transcript", "", top, "❯\xa0typed here\x1b[7m \x1b[0m", bottom, "  footer"]))

    def test_a_name_at_the_right_end(self):
        self.assertEqual(self.read(self.GREY % ("─" * 70) + " " + self.GREY % "vault" + " " + self.GREY % "─"),
                         "typed here")

    def test_a_name_at_the_left_end(self):
        self.assertEqual(self.read(self.GREY % "─" + " job-7 " + self.GREY % ("─" * 70)), "typed here")

    def test_a_long_name_still_leaves_the_line_mostly_rule(self):
        self.assertEqual(self.read("─" * 60 + " a-rather-long-session-name ─"), "typed here")

    def test_a_line_that_is_mostly_words_is_no_rule(self):
        self.assertIsNone(self.read("─── a heading that is mostly words, not a rule at all ───"))

    def test_the_plain_rule_of_v20_3_is_still_a_rule(self):
        self.assertEqual(self.read("─" * 80), "typed here")


if __name__ == "__main__":
    unittest.main()
