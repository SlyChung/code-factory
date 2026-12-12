"""V20 (H5): a daily count of minutes halted in the base measures, with the day's halts and resumes, so a halted day is
never read as a quiet one in the records; and Efficiency leaves halted time out of its wake-up and per-day rates.

  halt.minutes   whole minutes halted that day (the factory's day), the open halt to now
  halt.halts     halts begun that day;  halt.resumes   halts ended that day

    python3 -m unittest discover -s tests -p 'test_halt_measures.py'     (from monitor/)
"""
import copy
import datetime
import json
import os
import unittest

from test_efficiency_records import DAY, T0, UTC, Toy, day
import test_efficiency_endpoint as EP

import base_measures as B
import factory_site

H = 3600.0


def iso(t):
    return datetime.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Days(unittest.TestCase):
    def test_a_halt_across_midnight_counts_its_minutes_on_each_day(self):
        halts = [{"from": T0 + 1 * DAY + 20 * H, "to": T0 + 2 * DAY + 2.5 * H, "open": False}]
        got = B.days({}, UTC, halts=halts)
        self.assertEqual(got[day(1)]["halt.minutes"], 240)
        self.assertEqual(got[day(2)]["halt.minutes"], 150)
        self.assertEqual((got[day(1)].get("halt.halts"), got[day(1)].get("halt.resumes")), (1, None))
        self.assertEqual((got[day(2)].get("halt.halts"), got[day(2)].get("halt.resumes")), (None, 1))

    def test_an_open_halt_has_no_resume_yet(self):
        got = B.days({}, UTC, halts=[{"from": T0 + 3 * DAY + 10 * H, "to": T0 + 3 * DAY + 11 * H, "open": True}])
        self.assertEqual(got[day(3)], {"halt.minutes": 60, "halt.halts": 1})

    def test_no_halt_no_measure(self):
        self.assertEqual(B.days({}, UTC), {})
        self.assertEqual(B.days({}, UTC, halts=[]), {})


class Recorded(Toy):
    def setUp(self):
        Toy.setUp(self)
        self.store_repo = self.store
        self.t = [T0 + 2 * DAY]
        self.store = EP.H.HistoryStore(":memory:", EP.iso, clock=lambda: self.t[0])
        self.src = EP.ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"),
                                          roster=self.roster, owner="amelia", crew={self.store_path(): "builders"},
                                          kit=self.kit, tz=UTC, store=self.store, clock=lambda: self.t[0],
                                          week_start=lambda: T0 + 2 * DAY)
        self.src.poll()

    store_path = EP.Endpoint.store_path
    at = EP.Endpoint.at
    spend = EP.Endpoint.spend

    def halt(self, *spans):
        where = os.path.join(self.root, "_tools", "halt")
        os.makedirs(where, exist_ok=True)
        with open(os.path.join(where, "spans.jsonl"), "w") as h:
            for a, b in spans:
                h.write(json.dumps({"halted": iso(a), "resumed": iso(b), "why": None, "now": False}) + "\n")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.halt = where
        factory_site.use(site)

    def test_each_pass_records_the_minutes_halted(self):
        self.halt((T0 + 9 * DAY + 22 * H, T0 + 10 * DAY + 1 * H))
        self.at(10)
        self.src.read_at = None
        self.src.poll()
        kept = {(d, m): n for d, m, n, _ in self.store.base_rows()}
        self.assertEqual(kept.get((day(9), "halt.minutes")), 120)
        self.assertEqual(kept.get((day(10), "halt.minutes")), 60)
        self.assertEqual(kept.get((day(10), "halt.resumes")), 1)

    def test_a_wake_up_inside_a_halt_is_left_out_of_the_wake_up_rates(self):
        # a turn that began inside a halt is the halt's (a session finishing inside its grace): not a wake-up
        self.store.turns = lambda: [{"agent": "builders", "t0": T0 + 2.2 * DAY, "t1": T0 + 2.21 * DAY, "did": False, "w": 50},
                                    {"agent": "builders", "t0": T0 + 2.6 * DAY, "t1": T0 + 2.61 * DAY, "did": False, "w": 70}]
        self.halt((T0 + 2.5 * DAY, T0 + 2.7 * DAY))
        self.spend(2.1, "builders", 0)
        self.spend(2.8, "builders", 1000)
        st, d = self.src.doc("")
        self.assertEqual(st, 200)
        self.assertEqual((d["wakeups"]["fleet"]["wakeups"], d["wakeups"]["fleet"]["nothing"]), (1, 1))
        self.assertEqual(d["wakeups"]["agents"]["builders"]["wakeups"], 1)

    def test_a_release_s_days_live_leave_the_halted_time_out(self):
        self.src = EP.ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"),
                                          roster=self.roster, owner="amelia", crew={self.store_path(): "builders"},
                                          kit=self.kit, tz=UTC, store=self.store, clock=lambda: self.t[0],
                                          upgrades=lambda: [{"d": day(1), "short": "v14", "name": "x", "status": "",
                                                             "source": "install", "at": iso(T0 + 1 * DAY)}])
        self.halt((T0 + 3 * DAY, T0 + 5 * DAY))
        self.at(7)
        st, d = self.src.doc("")
        row = [r for r in d["releases"] if r["release"] == "v14"][0]
        self.assertEqual(row["days"], 4.0, "six days live, two of them halted")
        self.assertEqual(row["halted_days"], 2.0)


if __name__ == "__main__":
    unittest.main()
