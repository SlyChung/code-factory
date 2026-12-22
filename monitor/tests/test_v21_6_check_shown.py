"""v21.6 (K2): the usage check on the dashboard: who brought the week's reading, what each check cost in the ledger under
its own name, and a check nobody answered on Health, once, until one is.

    python3 -m unittest discover -s tests -p 'test_v21_6_check_shown.py'     (from monitor/)
"""
import copy
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import factory_site

import usage_source
import test_v19_4_subagent_costs as Costs
from test_health_source import Base

NAME = "usage-check"
RESETS = 1.7e9


class WhoBroughtTheReading(unittest.TestCase):
    def read_by(self, live=None, **week):
        d = tempfile.mkdtemp(prefix="read-by-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "meter.json")
        with open(path, "w") as h:
            json.dump(dict({"used_percentage": 40, "resets_at": RESETS, "observed_at": RESETS - 9000}, **week), h)
        return usage_source.UsageSource(path, clock=lambda: RESETS - 8000, threshold=87).poll(live=live)[0]["read_by"]

    def test_a_check_an_agent_and_a_meter_of_before(self):
        self.assertEqual(self.read_by(agent=NAME, responded_at=RESETS - 8500), "check")
        self.assertEqual(self.read_by(agent="builders", responded_at=RESETS - 8500), "turn")
        self.assertEqual(self.read_by(), "turn", "a v21.2 meter names nobody")

    def test_a_live_session_s_later_week_is_a_turn(self):
        self.assertEqual(self.read_by(agent=NAME, responded_at=RESETS - 8500,
                                      live={"pct": 3, "resets_at": RESETS + 7 * 86400, "at": RESETS - 8001}), "turn")

    def test_a_week_that_is_over_is_not_the_usage_now(self):
        d = tempfile.mkdtemp(prefix="over-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "meter.json")
        with open(path, "w") as h:
            json.dump({"used_percentage": 80, "resets_at": RESETS, "observed_at": RESETS - 900}, h)
        at = [RESETS - 1]
        source = usage_source.UsageSource(path, clock=lambda: at[0], threshold=87)
        self.assertEqual(source.poll()[0]["used_pct"], 80)
        at[0] = RESETS + 1
        over = (None, {"ok": False, "error": "the week reset, no reading since"})
        self.assertEqual(source.poll(), over)
        # review 12 of #61: a live figure that names no reset is not put on the week that ended
        self.assertEqual(source.poll(live={"pct": 1, "resets_at": None, "at": RESETS}), over)

    def test_a_check_s_reading_is_kept_at_its_own_time_where_no_agent_is_drawn(self):
        d = tempfile.mkdtemp(prefix="kept-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "meter.json")
        with open(os.path.join(d, "readings.json"), "w") as h:
            json.dump({"agents": {"builders": {"read_at": RESETS - 90000}}}, h)
        with open(path, "w") as h:
            json.dump({"used_percentage": 70, "resets_at": RESETS, "observed_at": RESETS - 8100,
                       "responded_at": RESETS - 8100, "agent": NAME}, h)
        source = usage_source.UsageSource(path, clock=lambda: RESETS - 8000, threshold=87)
        source.poll()
        self.assertEqual([p[0] for p in source.series], [RESETS - 8100])

    def test_the_check_s_own_status_line_does_not_say_the_agents_are_drawn(self):
        d = tempfile.mkdtemp(prefix="drawn-")
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, "readings.json"), "w") as h:
            json.dump({"agents": {"builders": {"read_at": 5}, NAME: {"read_at": 900}}}, h)
        self.assertEqual(usage_source.UsageSource(os.path.join(d, "meter.json"), threshold=87).drawings(), [5])


class InTheLedger(Costs.Subagents):
    def check(self, t, n=700, model="claude-haiku-5-5"):
        return {"t": t, "outcome": "answered", "model": model,
                "tokens": {"input": n, "output": 4, "cache_read": 0, "cache_write": 10}}

    def an_agent_s_row(self, minute):
        self.store.db.execute("INSERT INTO ledger(minute, agent, sub, model, activity, task, input, output, cache_read, "
                              "cache_write, calls, w) VALUES (?, 'builders', '', 'Opus', 'other', '', 1, 1, 0, 0, 1, 1)", (minute,))

    def rows_of(self):
        return [r for r in self.store.ledger_rows() if r["agent"] == NAME]

    def test_each_check_is_there_under_its_own_name_once(self):
        t = 1200060.0
        self.an_agent_s_row(1)
        first = [self.check(t), {"t": t + 5, "outcome": "unanswered", "tokens": None}]
        self.store.add_checks(NAME, first)
        self.store.add_checks(NAME, first)
        r, = self.rows_of()
        self.assertEqual((r["model"], r["task"], r["input"], r["output"], r["cache_write"], r["calls"]),
                         ("Haiku", "", 700, 4, 10, 1))
        self.assertGreater(r["w"], 0)
        self.store.add_checks(NAME, first + [self.check(t + 20), self.check(t + 600)])
        self.assertEqual([(r["calls"], r["input"]) for r in self.rows_of()], [(2, 1400), (1, 700)])


    def test_one_the_ledger_s_retention_let_go_does_not_come_back(self):
        t = 1200060.0
        self.an_agent_s_row(1)
        self.store.ledger_retention, self.store.clock = 86400.0, lambda: t + 3 * 86400
        self.store.add_checks(NAME, [self.check(t), self.check(t + 3 * 86400 - 600)])
        self.assertEqual([r["minute"] for r in self.rows_of()], [int((t + 3 * 86400 - 600) // 60)])

    def test_none_older_than_the_ledger_s_own_first_row(self):
        t = 1200060.0
        self.store.add_checks(NAME, [self.check(t)])
        self.assertEqual(self.rows_of(), [], "a ledger with no agent in it has not begun")
        self.an_agent_s_row(int(t // 60) + 10)
        self.store.add_checks(NAME, [self.check(t), self.check(t + 1200)])
        self.assertEqual([r["minute"] for r in self.rows_of()], [int(t // 60) + 20])

    def test_a_write_that_fails_leaves_no_transaction_open(self):
        import sqlite3
        self.an_agent_s_row(1)
        self.store.db.execute("CREATE TRIGGER no BEFORE INSERT ON ledger BEGIN SELECT RAISE(FAIL, 'no'); END")
        with self.assertRaises(sqlite3.Error):
            self.store.add_checks(NAME, [self.check(1200060.0)])
        self.assertFalse(self.store.db.in_transaction)


class InTheExport(unittest.TestCase):
    def test_the_day_s_checks_are_in_the_ledger_before_the_day_is_written(self):
        import efficiency_source
        done = []

        class Store:
            def add_checks(self, name, rows):
                done.append((name, rows))

            def ledger_rows(self, *a):
                done.append("ledger")
                raise KeyboardInterrupt            # far enough
        src = efficiency_source.EfficiencySource.__new__(efficiency_source.EfficiencySource)
        src.tz, src.store, src.upgrades, src.checks = None, Store(), lambda: [], lambda: [{"t": 1}]
        with self.assertRaises(KeyboardInterrupt):
            src.record_base({}, 1.7e9)
        self.assertEqual(done, [(NAME, [{"t": 1}]), "ledger"])


class OnHealth(Base):
    def setUp(self):
        super().setUp()
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.checks = self.state = os.path.join(self.tmp, "state.json")
        factory_site.use(site)

    def shown(self, state):
        with open(self.state, "w") as h:
            json.dump(state, h)
        src = self.source()
        src.compute()
        return src.document()[1]["usage_check"]

    def test_one_that_got_no_answer_is_named_until_one_does(self):
        got = self.shown({"sent": 1.7e9, "unanswered": {"since": 1.7e9, "why": "no response came"}})
        self.assertIn("the usage check got no answer at 2023-11-14", got["text"])
        self.assertIn("(no response came)", got["text"])
        self.assertIsNone(self.shown({"sent": 1.7e9}))
        os.unlink(self.state)
        src = self.source()
        self.assertIsNone(src.usage_check_now())


if __name__ == "__main__":
    unittest.main()
