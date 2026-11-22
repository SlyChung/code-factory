#!/usr/bin/env python3
"""Review of #31's follow-ups (v17.10, "Ready to merge"), the first commits of v17.11.

  1  a run with an exit other than 0 asks as a denial does (a corrected request with refiles:, or a letter to the
     orchestrator that it is no longer needed), never "the hold has cleared"
  2  tell_withdrawn records before it sends, so an unwritable record sends nothing, and waits AUTO_SETTLE_SECONDS on the
     withdrawn file, as supersede does, so a withdrawal about to be replaced is not told yet
  3  the replacements index is keyed on the request files' own times too: a refiles: line edited in place is seen by
     the same process at its next reading

    python3 -m unittest discover -s bin/tests -p 'test_v17_11_review31.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_v17_10_review31 as R  # noqa: E402


class Asks(R.Fixture):
    def asked(self, rid):
        slug = rid.rsplit("-", 1)[-1]
        name = next(n for n in self.letters("builders") if n.endswith("-run-%s.md" % slug))
        return self.asking("builders", name)

    def test_exit_0_exit_1_and_a_denial(self):
        import mailclosed
        ok, _ = self.req("ok")
        self.assertEqual(self.run_it(ok)[0], 0)
        self.assertEqual(self.asked(ok), "a reply to the orchestrator: the hold has cleared")
        bad, _ = self.req("bad", block="exit 1\n")
        self.run_it(bad)
        failed = self.asked(bad)
        self.assertEqual(failed, "a reply by a corrected request with `refiles:`, or a letter to the orchestrator "
                                 "that it is no longer needed")
        no, _ = self.req("no")
        self.assertEqual(self.factory("deny", no, "not now")[0], 0)
        self.assertEqual(self.asked(no), failed)
        for ask in (failed,):
            self.assertFalse(mailclosed.is_notice(ask))
        text = self.text("builders", next(n for n in self.letters("builders") if n.endswith("-run-bad.md")))
        self.assertNotIn("the hold has cleared", text, "a failed run clears no hold")


class Withdrawn(R.Fixture):
    def withdraw(self, rid, path, age):
        gone = self.P("correspondence/runs/withdrawn/%s.md" % rid)
        os.rename(path, gone)
        t = time.time() - age
        os.utime(gone, (t, t))
        return gone

    def test_a_withdrawal_younger_than_the_settle_time_is_not_told_yet(self):
        import fleetruns
        first, path = self.req("first")
        self.req("dep", sender="readers", after=first)
        self.withdraw(first, path, age=1)
        self.assertEqual(fleetruns.tell_withdrawn(self.config()), [])
        self.assertEqual(self.letters("readers"), [])

    def test_an_unwritable_record_sends_nothing(self):
        import fleetruns
        first, path = self.req("first")
        self.req("dep", sender="readers", after=first)
        self.withdraw(first, path, age=fleetruns.AUTO_SETTLE_SECONDS + 60)
        record = self.config().at_root(os.path.join(self.config().layout["tools_dir"], fleetruns.HELD_TOLD))
        os.makedirs(record, exist_ok=True)            # a folder where the record should be: it cannot be written
        try:
            fleetruns.tell_withdrawn(self.config())
        except OSError:
            pass
        self.assertEqual(self.letters("readers"), [])


class EditedInPlace(R.Fixture):
    def test_a_refiles_line_edited_in_place_is_seen(self):
        import fleetruns
        first, _ = self.req("first")
        self.handle(first, "ran, exit 1")
        fixed, path = self.req("fixed")
        config = self.config()
        self.assertEqual(fleetruns.followed(config, first), first)
        with open(path) as h:
            text = h.read()
        st = os.stat(self.P("correspondence/runs"))
        with open(path, "w") as h:                   # refiles: added in place; the folder's times stay as they were
            h.write(text.replace("---\n", "---\nrefiles: %s\n" % first, 1))
        os.utime(self.P("correspondence/runs"), ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual(fleetruns.followed(config, first), fixed)


if __name__ == "__main__":
    unittest.main()
