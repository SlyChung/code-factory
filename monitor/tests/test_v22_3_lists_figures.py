"""v22.3 (K8): the two lists' figures, once, in the collector: a goal's bar in its parts, the percentage that counts
must-finish work only, what each list cost the phase, the time the list alone held it, and each list's share of the
week's tokens (collector/work_lists.py, from tools/work_sample.py's lists_record).

    python3 -m unittest discover -s tests -p 'test_v22_3_lists_figures.py'     (from monitor/)
"""
import json
import os
import sys
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import work_sample as WS  # noqa: E402

NOW, H, DAY = WS.NOW, WS.H, WS.DAY


def build(rec, log=None, costs=None, **kw):
    import work_source
    return work_source.work(rec, WS.lists_log() if log is None else log, NOW, owners=("owner",), vault="keeper",
                            agents=WS.AGENTS, costs=WS.lists_costs() if costs is None else costs, **kw)


def row(rows, key, value):
    return next(r for r in rows if r[key] == value)


class TheFigures(unittest.TestCase):
    def setUp(self):
        self.rec = WS.lists_record()

    def phase(self, n="2", **kw):
        return row(build(self.rec, **kw)["phases"], "number", n)

    def test_the_parts_add_up_to_the_bar(self):
        doc = build(self.rec)
        goals = [g for g in doc["goals"] if g["lists"]]
        self.assertEqual(sorted(g["id"] for g in goals), ["gauge-g3", "store-g2"])
        for g in goals:
            total = {}
            for k in g["lists"]["kinds"].values():
                self.assertEqual(sum(k["bar"].values()), k["orders"])
                for s, n in k["bar"].items():
                    total[s] = total.get(s, 0) + n
            self.assertEqual(total, g["bar"])
            self.assertEqual(sum(k["held_on_you"] for k in g["lists"]["kinds"].values()), g["counts"]["held_on_you"])
        p = row(doc["phases"], "number", "2")["lists"]
        for k in ("must", "punch", "unrecorded"):
            self.assertEqual(p["kinds"][k]["orders"], sum(g["lists"]["kinds"][k]["orders"] for g in goals))

    def test_the_percentage_does_not_move_as_the_list_grows(self):
        before = self.phase()
        self.assertEqual((before["requirements"], before["proven"]), (9, 0))
        for n in range(20, 40):
            t = WS._task("store-t%d" % n, "store-g2", "One more", "open", n, reqs=("One more thing.",))
            t["list"] = {"on": "punch", "for": [], "because": None, "by": "planner"}
            self.rec.tasks[t["id"]] = t
        self.rec.__dict__.pop("_standing", None)
        after = self.phase()
        self.assertEqual((after["requirements"], after["proven"]), (9, 0))
        self.assertEqual(after["lists"]["punch"]["left"], before["lists"]["punch"]["left"] + 20)

    def test_what_was_picked_as_goal_work_stays_in_the_percentage(self):
        """A task that had to finish only for one of its orders goes back to the punch list when that one is done."""
        t = WS._task("store-t50", "store-g2", "One more", "open", 50, reqs=("One thing.", "Another."))
        t["list"] = {"on": "punch", "for": [], "because": None, "by": "planner"}
        self.rec.tasks[t["id"]] = t
        before = self.phase()
        import board
        first = board.requirements(t)[0]["id"]
        self.rec.orders["job-90"] = {"id": "job-90", "task": "store-t50", "agent": "builders", "status": "done", "kind": "code",
                                     "covers": [first], "after": [], "links": [], "since": NOW, "list": "must"}
        self.rec.orders["job-91"] = dict(self.rec.orders["job-90"], id="job-91", status="open", covers=[], list="punch")
        self.rec.__dict__.pop("_standing", None)
        after = self.phase()
        self.assertEqual((after["requirements"], after["proven"]), (before["requirements"] + 1, before["proven"] + 1))
        t["left"], t["front"]["state"] = {"how": "dropped", "to": None, "why": "x", "by": "planner", "at": NOW}, "done"
        self.rec.__dict__.pop("_standing", None)
        self.assertEqual(self.phase()["requirements"], before["requirements"], "what left counts for nothing")

    def test_a_task_that_changes_lists_keeps_its_order_s_kind(self):
        self.rec.tasks["gauge-t6"]["list"] = {"on": "must", "for": [], "because": "loses data", "by": "owner"}
        doc = build(self.rec)
        self.assertEqual(row(doc["tasks"], "id", "gauge-t6")["list"], "must")
        k = row(doc["goals"], "id", "gauge-g3")["lists"]["kinds"]
        self.assertEqual((k["punch"]["orders"], k["must"]["orders"]), (3, 2), "job-16 was picked as punch-list work")

    def test_an_order_from_before_the_lists_is_not_recorded_and_one_not_picked_goes_by_its_task(self):
        import closing
        import work_lists
        st = closing.of(self.rec)
        self.assertEqual({o: work_lists.kind_of(st, self.rec.orders[o]) for o in ("job-1", "job-3", "job-4", "job-7", "job-15")},
                         {"job-1": None, "job-3": "unrecorded", "job-4": "must", "job-7": "must", "job-15": "punch"})

    def test_what_each_list_cost_the_phase(self):
        k = self.phase()["lists"]["kinds"]
        self.assertEqual({n: (x["building"] / H, x["denials"]) for n, x in k.items()},
                         {"must": (3 + 3 + 12, 2), "punch": (2 + 3 + 3, 1), "unrecorded": (22, 0)})
        import work_source
        cost = sum(work_source.cost_of(r, None, None)["weighted"] for r in WS.lists_costs() if r["order"] in ("job-4", "job-10"))
        self.assertAlmostEqual(k["must"]["tokens"], cost, msg="a withdrawn order's tokens were spent too")

    def test_a_halt_is_no_building_time(self):
        halts = [{"from": NOW - 1.5 * H, "to": NOW - H}]
        self.assertEqual(self.phase(halts=halts)["lists"]["kinds"]["punch"]["building"] / H, 7.5)

    def test_the_list_s_days_and_the_time_it_alone_held_the_phase(self):
        self.rec.phases["phase-2"].update(held=[{"from": NOW - 5 * DAY, "to": NOW - 4 * DAY, "count": 5},
                                                {"from": NOW - 12 * H, "to": None, "count": 4}])
        l = self.phase()["lists"]
        self.assertEqual((l["held_seconds"], l["held_since"]), (1.5 * DAY, NOW - 12 * H))
        d = l["days"][-1]
        self.assertEqual((d["day"], d["added"], d["done"], d["merged"], d["open"]), ("2026-11-19", 3, 1, 1, 4))
        self.assertEqual((l["punch"], l["limit"]), ({"done": 1, "left": 4, "merged": 1, "dropped": 0, "moved": 0}, 3))

    def test_a_carried_task_s_orders_count_under_the_goal_it_is_worked_under(self):
        self.rec.phases["phase-3"]["lists"] = {"by": "owner", "at": NOW}
        self.rec.goals["gauge-g3"]["body"].append({"text": [
            "carried forward:: [[gauge-t6]] - left on the punch list when phase 2 closed · to [[relay-g4]]"]})
        doc = build(self.rec)
        self.assertEqual(row(doc["tasks"], "id", "gauge-t6")["goal"], "relay-g4")
        self.assertEqual(row(doc["goals"], "id", "relay-g4")["lists"]["kinds"]["punch"]["orders"], 1)
        self.assertEqual(row(doc["phases"], "number", "2")["lists"]["punch"]["left"], 3)

    def test_no_lists_no_figures(self):
        doc = build(WS.record(), log=WS.log(), costs=WS.costs())
        self.assertEqual([x["lists"] for x in doc["goals"] + doc["phases"]], [None] * 10)
        self.assertEqual(doc["spend"]["lists"], [])
        p = row(doc["phases"], "number", "2")
        self.assertEqual((p["requirements"], p["proven"]), (13, 1))

    def test_the_share_of_tokens_by_week(self):
        import work_lists
        spent = [("job-3", NOW - 16 * DAY, 100.0), ("job-4", NOW - 8 * DAY, 300.0), ("job-15", NOW - 8 * DAY, 100.0),
                 ("job-3", NOW, 50.0), ("job-14", NOW, 900.0), ("job-4", NOW, 0)]
        self.assertEqual(work_lists.by_week(self.rec, spent), [
            {"week": "2026-11-09", "tokens": 400.0, "shares": {"must": 0.75, "punch": 0.25, "unrecorded": 0.0}},
            {"week": "2026-11-16", "tokens": 50.0, "shares": {"must": 0.0, "punch": 0.0, "unrecorded": 1.0}}])
        w = build(self.rec)["spend"]["lists"]
        self.assertAlmostEqual(sum(w[-1]["shares"].values()), 1.0)

    def test_the_planner_s_jobs_on_the_lists_are_on_its_list(self):
        self.rec.phases["phase-4"]["asked"] = NOW
        doc = build(self.rec)
        jobs = {j["job_id"]: j for j in row(doc["agents"], "name", "planner")["jobs"]}
        self.assertIn("lists@4", jobs)
        self.assertTrue(jobs["lists@4"]["what"])

    def test_the_sample_is_the_one_the_screens_are_tested_with(self):
        with open(WS.LISTS_PATH, encoding="utf-8") as h:
            self.assertEqual(json.load(h), json.loads(WS.text(lists=True)), "tools/work_sample.py --write")


if __name__ == "__main__":
    unittest.main()
