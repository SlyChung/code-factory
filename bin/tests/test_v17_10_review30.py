#!/usr/bin/env python3
"""Review of #30 (v17.9), follow-up 1, carried in v17.10's pull request: a compaction with only notices waiting is
"between jobs", not "mid-job". The PostCompact hook counts the letters that ask (`inbox`) and the notices (`notices`,
mailclosed.is_notice) apart; a letter with no `Asking for:` line counts as asking. The collector's mark reads `inbox`.

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_review30.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v17_9_compactions as C  # noqa: E402

sys.path.insert(0, os.path.join(C.KIT, "monitor", "collector"))


class NoticesApart(C.Fixture):
    def put(self, stem, slug, ask):
        box = os.path.join(self.config().correspondence, self.config().mailbox(stem))
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, "2026-11-21-keeper-clock-t2-%s.md" % slug), "w") as h:
            h.write("**From:** keeper\n" + ("**Asking for:** %s\n" % ask if ask else "") + "\nBody\n")

    def compaction(self, stem):
        code, out, err = self.hook(stem, {"trigger": "auto", "hook_event_name": "PostCompact"})
        self.assertEqual((code, out), (0, ""), err)
        return self.record()[0][-1]

    def mark(self, line):
        import compactions
        return compactions.mark(line, None)

    def test_one_notice_waiting_is_between_jobs(self):
        stem = self.stem_of("vault")
        self.put(stem, "release-out", "awareness, no action: v17.9 is installed")
        line = self.compaction(stem)
        self.assertEqual((line["inbox"], line["notices"]), (0, 1))
        self.assertEqual(self.mark(line), "between")

    def test_one_asking_letter_is_mid_job(self):
        stem = self.stem_of("vault")
        self.put(stem, "release-out", "awareness, no action: v17.9 is installed")
        self.put(stem, "clock-zone", "a decision: which zone the clock uses")
        line = self.compaction(stem)
        self.assertEqual((line["inbox"], line["notices"]), (1, 1))
        self.assertEqual(self.mark(line), "mid")

    def test_a_letter_with_no_asking_line_counts_as_asking(self):
        stem = self.stem_of("vault")
        self.put(stem, "plain", None)
        line = self.compaction(stem)
        self.assertEqual((line["inbox"], line["notices"]), (1, 0))
        self.assertEqual(self.mark(line), "mid")


if __name__ == "__main__":
    unittest.main()
