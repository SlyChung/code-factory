#!/usr/bin/env python3
"""v18.4 (K10): a notice when the queue needs the owner. runs.notice_cmd, a command he sets, is run once when the
number of requests waiting reaches runs.notice_waiting, and once for each request that has waited (holding its task)
longer than runs.notice_hours. Once per crossing, not per pass. Unset, nothing is run. What the command is given is the
counts, never a request's name or purpose.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_notice.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402

SECRET = "rotate-the-secret-store"


class Notice(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        self.ran = []

    def settings(self, text):
        with open(self.toml, "a") as h:
            h.write("\n[runs]\n" + text)

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def add(self, n, age_h=0):
        rid, path = self.file(T.request(cwd=self.P("builders"), user=self.user, purpose="%s %d" % (SECRET, n)),
                              slug="%s-%d" % (SECRET, n))
        t = time.time() - age_h * 3600
        os.utime(path, (t, t))
        return rid, path

    def notice(self, now=None):
        import runnotice
        return runnotice.notice_pass(self.config(), now or time.time(), run=lambda cmd, line: self.ran.append((cmd, line)))

    def test_once_per_crossing_not_per_pass(self):
        self.settings('notice_cmd = ["/usr/local/bin/tell-me"]\nnotice_waiting = 3\n')
        for n in range(1, 3):
            self.add(n)
        self.notice()
        self.assertEqual(self.ran, [])
        self.add(3)
        self.notice()
        self.notice()
        self.assertEqual(len(self.ran), 1, self.ran)
        self.assertEqual(self.ran[0][0], ["/usr/local/bin/tell-me"])
        self.assertIn("3 waiting", self.ran[0][1])

    def test_it_crosses_again_after_falling_below(self):
        self.settings('notice_cmd = ["/usr/local/bin/tell-me"]\nnotice_waiting = 2\n')
        _, first = self.add(1)
        self.add(2)
        self.notice()
        os.remove(first)
        self.notice()
        self.add(3)
        self.notice()
        self.assertEqual(len(self.ran), 2, self.ran)

    def test_a_request_held_too_long_once(self):
        self.settings('notice_cmd = ["/usr/local/bin/tell-me"]\nnotice_hours = 4\n')
        self.add(1, age_h=5)
        self.add(2, age_h=1)
        self.notice()
        self.notice()
        self.assertEqual(len(self.ran), 1, self.ran)
        self.assertIn("1 waiting over 4 h", self.ran[0][1])

    def test_unset_runs_nothing(self):
        for n in range(1, 7):
            self.add(n, age_h=9)
        self.assertEqual(self.notice(), [])
        self.assertEqual(self.ran, [])

    def test_only_the_counts_are_given(self):
        self.settings('notice_cmd = ["/usr/local/bin/tell-me"]\nnotice_waiting = 1\n')
        rid, _ = self.add(1, age_h=9)
        self.notice()
        given = " ".join(" ".join(c) + " " + l for c, l in self.ran)
        self.assertNotIn(SECRET, given)
        self.assertNotIn(rid, given)
        self.assertNotIn("p1-t2-builders", given)
        self.assertNotIn("builders", given)

    def test_the_defaults(self):
        import factory_config
        d = factory_config.DEFAULTS["runs"]
        self.assertEqual((d["notice_cmd"], d["notice_waiting"], d["notice_hours"]), (None, 5, 4))


if __name__ == "__main__":
    unittest.main()
