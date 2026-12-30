"""v17.2 (K1, K2): the Efficiency screen by activity and by release. efficiency.figures, computed, never stored.

  ByActivity  activity_by_agent {activity: {agent: {weighted, subs: {sub: w}, days: {day: w}}}} over the window; its
              sums per activity and day equal `days`; nothing outside the window
  ByRelease   one row per install in the installs record (upgrades with source "install"), each from its install's time
              to the next one's (to now for the current one), by the timestamp, not the day: two installs on one day
              get two windows; a window under a day is marked; per requirement, per task, the activities' shares (they
              sum to 1), rework and overhead, build gaps per requirement, per agent, and the change against the row
              before, withheld when either side proved fewer than JUDGE_MIN; the vault's notes when there is no record
"""
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import efficiency as E
from test_efficiency_figures import DAY, MW, TW, UTC, W0, d, records, row


def iso(t):
    import datetime
    return datetime.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def install(t, short, carried=(), backfilled=False):
    u = {"d": d(t), "at": iso(t), "short": short, "source": "install", "status": "",
         "carried": [{"release": r, "title": r + " title"} for r in carried]}
    if backfilled:
        u["backfilled"] = True
    return u


class ByActivity(unittest.TestCase):
    def setUp(self):
        self.rows = [row(W0 + DAY, "builders", "code", "p1-t1-builders", i=1000),
                     row(W0 + DAY + 60, "builders", "code", "p1-t1-builders", sub="test-maker", i=100),
                     row(W0 + DAY + 120, "vault", "mail", "", model="Opus", i=100),
                     row(W0 + 2 * DAY, "builders", "mail", "", i=200),
                     row(W0 - 9 * DAY, "builders", "code", "p1-t50-builders", i=5000)]      # outside the window

    def doc(self):
        return E.figures(self.rows, records(), [], TW, MW, now=W0 + 3 * DAY, tz=UTC, week_start=W0, frm=W0)

    def test_each_activity_by_agent_with_subagents_and_days(self):
        a = self.doc()["activity_by_agent"]
        self.assertEqual(sorted(a), ["code", "mail"])
        self.assertEqual(a["code"]["builders"], {"weighted": 3300, "subs": {"test-maker": 300},
                                                 "days": {d(W0 + DAY): 3300}})
        self.assertEqual(a["mail"]["vault"]["weighted"], 500)
        self.assertEqual(a["mail"]["builders"]["days"], {d(W0 + 2 * DAY): 600})

    def test_the_sums_equal_the_days(self):
        doc = self.doc()
        for day in doc["days"]:
            for act, w in day["by"].items():
                with self.subTest(day=day["day"], activity=act):
                    got = sum(x["days"].get(day["day"], 0) for x in doc["activity_by_agent"][act].values())
                    self.assertAlmostEqual(got, w)

    def test_an_empty_window(self):
        doc = E.figures([], records(), [], TW, MW, now=W0 + 3 * DAY, tz=UTC, week_start=W0, frm=W0)
        self.assertEqual(doc["activity_by_agent"], {})


class ByRelease(unittest.TestCase):
    def setUp(self):
        # installs: v17 on day 0 at 10:00; v17.1 on day 2 at 09:00 and v17.2 the same day at 15:00 (6 hours later)
        self.ups = [install(W0 + 10 * 3600, "v2.17.0", carried=["v2.16.7", "v2.16.8"]),
                    install(W0 + 2 * DAY + 9 * 3600, "v2.17.1"), install(W0 + 2 * DAY + 15 * 3600, "v2.17.2")]
        self.rows = [row(W0 + DAY, "builders", "code", "p1-t1-builders", i=1000),                          # v17: 3000
                     row(W0 + DAY + 60, "builders", "mail", "", i=500),                              # v17: 1500 overhead
                     row(W0 + DAY + 120, "vault", "rework", "p1-t1-builders", model="Opus", i=100),        # v17: 500 rework
                     row(W0 + 2 * DAY + 10 * 3600, "builders", "tests", "p1-t2-builders", i=400),          # v17.1: 1200
                     row(W0 + 2 * DAY + 16 * 3600, "builders", "code", "p1-t3-builders", i=300)]           # v17.2: 900
        self.rec = records(proven=[(W0 + DAY, "p1-t1-builders", "builders", 12)], done=[(W0 + DAY, "p1-t1-builders", "builders")])
        self.rec["gaps"] = [(W0 + DAY + 5, "p1-clock1", "build", "silent", False),
                            (W0 + DAY + 6, "p1-clock1", "build", "interface", False),
                            (W0 + DAY + 7, "p1-clock1", "review", "silent", False),
                            (W0 + DAY + 8, "p1-clock1", "build", "ruling", True)]          # backfilled: not this window's
        self.now = W0 + 3 * DAY

    def doc(self, ups=None):
        return E.figures(self.rows, self.rec, [], TW, MW, now=self.now, tz=UTC, week_start=W0,
                         upgrades=self.ups if ups is None else ups)

    def rel(self, ups=None):
        return {r["release"]: r for r in self.doc(ups)["releases"]}

    def test_one_window_per_install_two_on_one_day_the_current_one_ending_now(self):
        rows = self.doc()["releases"]
        self.assertEqual([r["release"] for r in rows], ["v2.17.0", "v2.17.1", "v2.17.2"])
        self.assertEqual([(r["t0"], r["t1"]) for r in rows], [
            (W0 + 10 * 3600, W0 + 2 * DAY + 9 * 3600), (W0 + 2 * DAY + 9 * 3600, W0 + 2 * DAY + 15 * 3600),
            (W0 + 2 * DAY + 15 * 3600, self.now)])
        self.assertEqual([r["weighted"] for r in rows], [5000, 1200, 900])
        self.assertEqual(rows[1]["days"], 0.25)
        self.assertTrue(rows[1]["short"], "a window under a day is marked, its figures shown")
        self.assertFalse(rows[0]["short"])
        self.assertEqual([r["current"] for r in rows], [False, False, True])
        self.assertEqual(rows[0]["carried"], ["v2.16.7", "v2.16.8"])

    def test_per_requirement_per_task_shares_rework_overhead_and_gaps(self):
        r = self.rel()["v2.17.0"]
        self.assertEqual((r["proven"], r["tasks"], r["per_req"], r["per_task"]), (12, 1, 5000 / 12, 5000))
        self.assertAlmostEqual(sum(r["by_activity"].values()), 1.0)
        self.assertEqual(r["by_activity"], {"code": 0.6, "mail": 0.3, "rework": 0.1})
        self.assertEqual((r["rework_share"], r["overhead_share"]), (0.1, 0.3))
        self.assertEqual((r["gaps_build"], r["gaps_per_req"]), (2, 2 / 12))
        self.assertEqual(self.rel()["v2.17.1"]["gaps_per_req"], None, "no requirement proven: no figure")

    def test_per_agent(self):
        agents = {a["agent"]: a for a in self.rel()["v2.17.0"]["by_agent"]}
        self.assertEqual(sorted(agents), ["builders", "vault"])
        self.assertEqual((agents["builders"]["weighted"], agents["builders"]["by_activity"]), (4500, {"code": 3000 / 4500,
                                                                                                    "mail": 1500 / 4500}))
        self.assertEqual(agents["vault"]["rework_share"], 1.0)
        self.assertEqual(agents["builders"]["proven"], 12)

    def test_the_change_withheld_under_judge_min(self):
        rows = self.doc()["releases"]
        self.assertIsNone(rows[0]["change"], "nothing before it")
        self.assertIsNone(rows[1]["change"], "v2.17.1 proved 0, under %d" % E.JUDGE_MIN)
        self.rec["proven"] += [{"day": d(W0 + 2 * DAY), "task": "p1-t2-builders", "agent": "builders", "n": 10}]
        self.ups = [install(W0 + 10 * 3600, "v2.17.0"), install(W0 + 2 * DAY - 5 * 3600, "v2.17.1")]   # day 2's midnight
        rows = self.doc()["releases"]
        self.assertAlmostEqual(rows[1]["change"], (2100 / 10) / (5000 / 12) - 1)

    def test_the_vault_s_notes_without_a_record(self):
        notes = [{"d": d(W0), "short": "v2.17.0", "status": ""}, {"d": d(W0 + 2 * DAY), "short": "v2.17.1", "status": ""}]
        rows = self.doc(ups=notes)["releases"]
        mid = W0 - 5 * 3600                     # W0 is 05:00 UTC: a note starts at its day's midnight
        self.assertEqual([(r["release"], r["t0"]) for r in rows], [("v2.17.0", mid), ("v2.17.1", mid + 2 * DAY)])
        self.assertEqual(rows[1]["t1"], self.now)

    def test_two_notes_on_one_day_in_release_order(self):
        # notes carry a day only: on one day, the earlier release's window comes first, whatever order they are listed in
        notes = [{"d": d(W0), "short": "v2.9.2", "status": ""}, {"d": d(W0), "short": "v2.9.1", "status": ""}]
        self.assertEqual([r["release"] for r in self.doc(ups=notes)["releases"]], ["v2.9.1", "v2.9.2"])

    def test_a_backfilled_install_starts_on_its_day(self):
        ups = [install(W0 + 2 * DAY + 3600, "v2.17.0", backfilled=True)]
        ups[0]["d"] = d(W0)
        self.assertEqual(self.doc(ups)["releases"][0]["t0"], W0 - 5 * 3600, "its day's midnight")


if __name__ == "__main__":
    unittest.main()
