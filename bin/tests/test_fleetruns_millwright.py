#!/usr/bin/env python3
"""v15.2 (K6): the millwright may file a run request: `batch: fix` only, with no task or work order, naming the
`issues` letter the job came from (`letter:`). The console shows the letter in the task column, and the result letter
goes to the millwright's inbox, `issues`. A trade's request is unchanged.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns_millwright.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetruns as T  # noqa: E402

LETTER = "2026-11-05-builders-the-hook-path.md"


def fix_request(cwd, user, batch="fix", letter=LETTER, block="echo hello from the run\n"):
    lines = ["---", "from: wright"] + (["letter: %s" % letter] if letter else []) + [
        "purpose: re-point the builders' hook path", "cwd: %s" % cwd, "user: %s" % user, "changes: nothing",
        "undo: none", "batch: %s" % batch, "---", "", "```sh", block.rstrip("\n"), "```", ""]
    return "\n".join(lines)


class Millwright(T.Console):
    def setUp(self):
        T.CONFIG_SAVED = T.CONFIG
        T.CONFIG = T.CONFIG + '\n[agents.wright]\ntype = "millwright"\n'
        self.addCleanup(setattr, T, "CONFIG", T.CONFIG_SAVED)
        super().setUp()
        issues = self.P("correspondence/issues")
        os.makedirs(os.path.join(issues, "handled"), exist_ok=True)
        with open(os.path.join(issues, LETTER), "w") as h:
            h.write("**From:** builders\n**Asking for:** a rules edit\n")

    def millwright_file(self, text, slug="the-hook-path"):
        return self.file(text, name="2026-11-05-wright-%s.md" % slug)

    def test_a_fix_request_is_listed_by_its_letter_and_runs(self):
        rid, _ = self.millwright_file(fix_request(self.P("builders"), self.user))
        code, out = self.factory("runs")
        self.assertEqual(code, 0, out)
        line = next(l for l in out.splitlines() if l.startswith(rid))
        self.assertIn("2026-11-05-builders-the", line, "the letter in the task column")
        self.assertNotIn("invalid", line)
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("hello from the run", out)
        got = self.mailbox("issues")
        self.assertEqual(len([n for n in got if n != LETTER]), 1, "the result letter is in issues, the millwright's inbox")
        self.assertFalse(os.path.isdir(self.P("correspondence/wright")), "never a mailbox named for its stem")

    def test_its_held_request_is_asked_about_to_the_letter_whatever_order_it_is_of(self):
        first = self.file(T.request("p1-t1-builders", self.P("builders"), self.user), name="2026-11-05-builders-t1-first.md")[0]
        self.factory("runs")
        text = fix_request(self.P("builders"), self.user).replace("cwd:", "after: %s\ncwd:" % first, 1)
        self.file(text, name="2026-11-05-wright-%s-the-hook.md" % ("wo%d" % 31))
        self.assertEqual(self.factory("deny", first, "not now")[0], 0)
        got = [n for n in self.mailbox("issues") if n != LETTER]
        self.assertEqual(len(got), 1, got)
        with open(self.P("correspondence/issues/%s" % got[0])) as h:
            self.assertIn("**Asking for:** a reply to the letter the job came from: whether", h.read())

    def test_any_other_batch_is_refused(self):
        rid, _ = self.millwright_file(fix_request(self.P("builders"), self.user, batch="p1-clock3-open"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("batch: fix", out)

    def test_a_request_without_its_letter_is_refused(self):
        rid, _ = self.millwright_file(fix_request(self.P("builders"), self.user, letter=None))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("letter:", out)

    def test_a_letter_that_is_not_in_issues_is_refused(self):
        rid, _ = self.millwright_file(fix_request(self.P("builders"), self.user, letter="2026-11-05-builders-nothing.md"))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("not in issues", out)

    def test_a_trade_s_request_is_unchanged(self):
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.mailbox("builders")), 1)
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, extra="letter: %s\n" % LETTER), slug="with-a-letter")
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("letter: belongs to the millwright", out)


if __name__ == "__main__":
    unittest.main()
