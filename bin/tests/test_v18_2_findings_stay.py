#!/usr/bin/env python3
"""The review of #35 (item 10): a floor finding stays on Health until its cause is gone, not for a day.

  letter   a letter the pass left stays named while it is in the orchestrator's mailbox; filed, it goes
  order    a number issued and never dispatched stays named while it is issued; withdrawn, it goes
  note     a note the kit cannot write stays named while the change waits; written, it goes
  once     a finding raised again, its hours grown, is the same finding: one line, its first time kept

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_findings_stay.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_task_state as TS  # noqa: E402

F = TS.F
NOW = F.NOW
HOUR = 3600


class FindingsStay(TS.TaskState):
    def floor(self):
        import floor
        return floor

    def about(self, needle):
        return [f for f in self.floor().findings(self.config()) if needle in f["letter"] or needle in f["what"]]

    def test_a_letter_s_finding_stays_until_it_is_filed(self):
        path = self.verdict("tests accepted", "abc1234", task="p1-t9-builders")            # names no order: left
        self.floor_pass()
        self.floor_pass(now=NOW + 72 * HOUR)
        self.assertEqual(len(self.about(os.path.basename(path))), 1, "three days on, still in the inbox")
        os.makedirs(os.path.join(self.root, "mail", "orchestrator", "handled"), exist_ok=True)
        os.rename(path, os.path.join(self.root, "mail", "orchestrator", "handled", os.path.basename(path)))
        self.floor_pass(now=NOW + 73 * HOUR)
        self.assertEqual(self.about(os.path.basename(path)), [], "filed: its cause is gone")

    def test_an_issued_number_s_finding_is_one_line_until_it_is_withdrawn(self):
        spare = self.floor().issue(self.config(), "p1-t2-builders", "builders", now=NOW)
        self.floor_pass(now=NOW + 25 * HOUR)
        self.floor_pass(now=NOW + 30 * HOUR)
        self.floor_pass(now=NOW + 60 * HOUR)
        got = self.about(spare)
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0]["t"], NOW + 25 * HOUR, "its first time kept")
        self.assertIn("60 h", got[0]["what"], "its hours as they are now")
        self.floor().withdraw(self.config(), spare, now=NOW + 61 * HOUR)
        self.floor_pass(now=NOW + 62 * HOUR)
        self.assertEqual(self.about(spare), [])

    def test_a_dirty_note_s_finding_stays_until_the_change_is_written(self):
        n = self.issue()
        with open(self.note, "a") as h:
            h.write("\nThe vault, halfway through an edit.\n")
        self.work_order(n)
        self.floor_pass()
        self.floor_pass(now=NOW + 25 * HOUR)
        self.floor_pass(now=NOW + 49 * HOUR)
        self.assertEqual(len(self.about("uncommitted")), 1)
        self.git("checkout", "--", os.path.relpath(self.note, self.vault))          # the vault's edit put away
        self.floor_pass(now=NOW + 50 * HOUR)
        self.assertEqual(self.props()[0]["state"], "claimed")
        self.assertEqual(self.about("uncommitted"), [], "written: its cause is gone")


for _name in dir(TS.TaskState):
    if _name.startswith("test_"):
        setattr(FindingsStay, _name, None)


if __name__ == "__main__":
    unittest.main()
