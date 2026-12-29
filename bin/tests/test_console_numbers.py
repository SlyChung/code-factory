#!/usr/bin/env python3
"""v16.5 (K2): the console names every request by its number. A row leads with it after its position on screen (the
1-9 keys still pick positions, not names); a batch row lists its requests' numbers; the verdicts pane leads with them;
a request that refiles another says so. A row with no number (none given yet) reads as before.

    python3 -m unittest discover -s bin/tests -p 'test_console_numbers.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetconsole as T  # noqa: E402


def numbered(rid, n, **kw):
    refiles = kw.pop("refiles", None)
    e = T.entry(rid, **kw)
    e.update(number=n, name="run%d" % n, refiles=refiles)
    return e


class Numbers(T.Machine):
    def texts(self, width=140):
        return [t for t, _ in self.fc.render(self.st, width, 30)]

    def test_each_row_leads_with_its_number_after_its_position(self):
        self.load(numbered(T.A, 57), numbered(T.B, 58, problem="x"), numbered(T.C, 9, running="11-08 10:00"))
        rows = self.texts()[1:4]
        self.assertTrue(rows[0].startswith("     1  run57  p1-t2-builders"), rows[0])
        self.assertTrue(rows[1].startswith("     2  run58  %s  invalid: x" % T.B), rows[1])
        self.assertIn("run9", rows[2])
        self.keys("2")
        self.assertEqual(self.st.selected, T.B, "the 1-9 keys pick positions")

    def test_a_batch_row_lists_its_numbers(self):
        self.load(numbered(T.A, 57, batch="p1-clock1-close"), numbered(T.B, 58, batch="p1-clock1-close"))
        row = next(t for t in self.texts() if "BATCH" in t)
        self.assertIn("BATCH p1-clock1-close  run57, run58  2 requests", row)

    def test_the_verdicts_pane_leads_with_them(self):
        self.load(numbered(T.A, 57), handled=[{"id": T.C, "verdict": "ran, exit 0", "auto": False, "number": 12, "name": "run12"},
                                              {"id": T.B, "verdict": "denied: x. Fix.", "auto": True, "number": 13, "name": "run13"}])
        self.st.show_handled = True
        rows = [t for t in self.texts() if T.C in t or T.B in t]
        self.assertEqual(rows, ["    run12  %s  ran, exit 0" % T.C, "    run13  %s  auto  denied: x. Fix." % T.B])

    def test_a_refile_says_which_it_refiles(self):
        self.load(numbered(T.A, 58, refiles="run57"))
        self.assertIn("refiles run57", self.texts()[1])

    def test_no_number_reads_as_before(self):
        self.load(T.entry(T.A))
        self.assertNotIn("run5", self.texts()[1])


class TheVerdictFiles(unittest.TestCase):
    def test_a_verdict_s_number_is_read_from_its_file(self):
        import tempfile
        import shutil
        import fleetconsole
        import fleetruns
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)

        class Config:
            correspondence = tmp
            layout = {"runs": "runs", "handled": "handled"}
        os.makedirs(os.path.join(tmp, "runs", "handled"))
        with open(os.path.join(tmp, "runs", "handled", "x.verdict.md"), "w") as h:
            h.write("**Verdict:** ran, exit 0\n**When:** 2026-11-08T10:00:00Z\n**By:** owner\n**Fingerprint:** -\n"
                    "**Number:** run12\n")
        self.assertEqual(fleetconsole.handled_verdicts(Config, fleetruns)[0]["number"], 12)


if __name__ == "__main__":
    unittest.main()
