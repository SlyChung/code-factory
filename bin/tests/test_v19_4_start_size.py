#!/usr/bin/env python3
"""v19.4 (K6): a bare `factory check` warns when an agent's own session or a subagent started larger than
`agents.start_size_warn` tokens, from the monitor's history (monitor.history_db, read-only): sessions and subagent
runs that began within the last week, each agent's sessions and each of its subagent types on one line, with the count
and the largest. Unset (the default) warns of nothing: the owner sets it from a month of figures. A history that is
missing, or older than this release, says nothing either.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_start_size.py'
"""
import os
import sqlite3
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_check_mail as M  # noqa: E402

import fleetcheck  # noqa: E402

DAY = 86400.0
ORDER = "wo-%d" % 7          # an order's number, never written whole (the deny-list's shapes)


class StartSizes(M.CheckMail):
    def history(self, sessions=(), runs=()):
        """A history database with the two tables the monitor writes (the columns the check reads)."""
        path = os.path.join(self.root, "state", "history.sqlite3")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE sessions(session TEXT PRIMARY KEY, agent TEXT NOT NULL, t0 REAL, start_size INTEGER)")
        con.execute("CREATE TABLE subagent_runs(key TEXT PRIMARY KEY, ord TEXT NOT NULL, agent TEXT NOT NULL, name TEXT, "
                    "model TEXT, t0 REAL NOT NULL, start_size INTEGER)")
        con.executemany("INSERT INTO sessions VALUES (?, ?, ?, ?)", sessions)
        con.executemany("INSERT INTO subagent_runs(key, ord, agent, name, model, t0, start_size) VALUES "
                        "(?, ?, ?, ?, ?, ?, ?)", runs)
        con.commit()
        con.close()

    def given(self, warn=None):
        extra = M.EXTRA + '\n[monitor]\nhistory_db = "%s/state/history.sqlite3"\n' % self.root
        if warn is not None:
            extra += "\n[agents]\nstart_size_warn = %s\n" % warn
        self.settings(extra)

    def sizes(self, out):
        return [l for l in out.splitlines() if l.startswith("start.size:")]

    def fill(self):
        now = time.time()
        self.history(sessions=[("s-1", "builders", now - 3600, 61000), ("s-2", "builders", now - 7200, 44000),
                               ("s-3", "builders", now - 9 * DAY, 90000), ("s-4", "assessor", now - 60, 12000),
                               ("s-5", "assessor", now - 60, None)],
                     runs=[("builders/scout@1", ORDER, "builders", "scout", "Haiku", now - 100, 52000),
                           ("builders/scout@2", "", "builders", "scout", "Haiku", now - 50, 58000),
                           ("builders/review@1", ORDER, "builders", "review", "Sonnet", now - 50, 20000)])

    def test_a_factory_with_no_setting_warns_of_nothing(self):
        self.given()
        self.fill()
        code, out, err = self.run_check()
        self.assertEqual(self.sizes(out), [], out)

    def test_sessions_and_subagents_past_the_setting_are_named(self):
        self.given(50000)
        self.fill()
        code, out, err = self.run_check()
        self.assertEqual(code, 1, err)
        self.assertEqual(self.sizes(out), [
            "start.size: builders: 1 session in the last 7 days started over 50000 tokens (largest 61000)",
            "start.size: builders/scout: 2 subagent runs in the last 7 days started over 50000 tokens (largest 58000)"])

    def test_the_mail_check_alone_says_nothing_of_it(self):
        self.given(50000)
        self.fill()
        self.assertEqual(self.sizes(self.run_check("mail")[1]), [])

    def test_no_history_says_nothing(self):
        self.given(50000)
        self.assertEqual(self.sizes(self.run_check()[1]), [])

    def test_a_history_older_than_this_release_reads_its_sessions(self):
        self.given(50000)
        path = os.path.join(self.root, "state", "history.sqlite3")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE sessions(session TEXT PRIMARY KEY, agent TEXT NOT NULL, t0 REAL, start_size INTEGER)")
        con.execute("INSERT INTO sessions VALUES ('s-1', 'builders', ?, 70000)", (time.time(),))
        con.commit()
        con.close()
        self.assertEqual(self.sizes(self.run_check()[1]), [
            "start.size: builders: 1 session in the last 7 days started over 50000 tokens (largest 70000)"])

    def test_the_setting_is_a_positive_whole_number(self):
        for bad in ("0", "-5", '"big"', "1.5", "true"):
            self.given(bad)
            code, out, err = self.run_check()
            self.assertEqual(code, 2, bad)
            self.assertIn("agents.start_size_warn", err, bad)


for _name in dir(M.CheckMail):          # the mail check's own tests run in test_check_mail.py
    if _name.startswith("test_"):
        setattr(StartSizes, _name, None)

if __name__ == "__main__":
    unittest.main()
