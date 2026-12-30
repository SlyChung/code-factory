#!/usr/bin/env python3
"""v21 (K8): the record of installs dates each install by the day it was installed. `factory apply kit` writes the
install's time and day beside the pending install, and the read-back that passes (`kit verify`) takes them into the
record's line. The first factory's record held one install dated by the day its verify ran, a day late, and its
Roadmap drew it there.

    python3 -m unittest discover -s bin/tests -p 'test_v21_install_day.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit as T  # noqa: E402

RECORD = "_tools/fleet/installs.jsonl"
APPLIED = "_tools/fleet/applied.json"


class InstallDay(T.Kit):
    def lines(self):
        with open(self.P(RECORD)) as h:
            return [json.loads(l) for l in h if l.strip()]

    def test_a_verify_run_a_day_late_keeps_the_install_s_day(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")                    # v1 has a manifest: a window opens
        self.assertEqual(code, 0, out)
        with open(self.P(APPLIED)) as h:
            applied = json.load(h)
        self.assertRegex(applied.get("installed_day") or "", r"^\d{4}-\d\d-\d\d$", applied)
        # the install ran on an earlier day than the verify: stand in for it with the day apply wrote down
        applied.update(installed_day="2026-12-15", installed_at="2026-12-15T21:40:00Z")
        with open(self.P(APPLIED), "w") as h:
            json.dump(applied, h)
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        line = [l for l in self.lines() if not l.get("backfilled")][-1]
        self.assertEqual((line["release"], line["day"], line["at"]), ("v2.1.0", "2026-12-15", "2026-12-15T21:40:00Z"))
        self.assertRegex(line.get("verified_day") or "", r"^\d{4}-\d\d-\d\d$", "the verify's own day, beside it")

    def test_a_verify_the_same_day_writes_the_line_as_before(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        line = [l for l in self.lines() if not l.get("backfilled")][-1]
        self.assertNotIn("verified_day", line)
        self.assertRegex(line["day"], r"^\d{4}-\d\d-\d\d$")


if __name__ == "__main__":
    unittest.main()
