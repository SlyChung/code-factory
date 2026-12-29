#!/usr/bin/env python3
"""v18.5 (K7): a task's time, by what it waited on. Per task and summed per goal, the hours spent waiting to start, in
grounding (the orchestrator's: grounding, and between orders), with the trade, with the inspector, held on a design
session, held on the owner, held on another agent. Read from the floor's log (<tools_dir>/floor/floor.jsonl): from
v18.5 every change of a task's state is a line there, a hold with whom it waits on; the orders' issues and moves and
the orchestrator's starts and hands were there already. Counts and times only.

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_task_time.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

H = 3600.0
T0 = 1_800_000_000.0


def at(hours):
    return T0 + hours * H


def task(t, state, on=None, name="p1-t2-builders"):
    e = {"kind": "task", "task": name, "state": state, "t": at(t)}
    if on is not None:
        e["on"] = on
    return e


# opened at 0; started at 2; order issued at 3 (with the trade); held on the owner 5-6; tests with the inspector at 7;
# tests returned (the trade) at 8; held on a design session 9-11, then the trade again; code done at 12; proposed done (the inspector) at 12;
# done at 13. And another task's lines, which do not count.
RECORD = [
    task(0, "open"),
    {"kind": "start", "agent": "orchestrator", "for": "p1-t2-builders", "t": at(2)},
    task(2, "claimed"),
    {"kind": "issue", "order": "job-1", "task": "p1-t2-builders", "trade": "builders", "t": at(3)},
    task(5, "held", on=["owner"]),
    task(6, "claimed"),
    {"kind": "move", "order": "job-1", "from": "issued", "to": "tests with the inspector", "t": at(7)},
    {"kind": "move", "order": "job-1", "from": "tests with the inspector", "to": "tests returned", "t": at(8)},
    task(9, "held", on=["design", "agent"]),
    task(11, "claimed"),
    {"kind": "move", "order": "job-1", "from": "tests returned", "to": "code done", "t": at(12)},
    task(12, "proposed done"),
    task(13, "done"),
    task(1, "open", name="p1-t9-builders"),
    {"kind": "issue", "order": "job-2", "task": "p1-t9-builders", "trade": "builders", "t": at(4)},
]


class Buckets(unittest.TestCase):
    def times(self, record=RECORD, name="p1-t2-builders", now=at(20)):
        import tasktime
        return tasktime.of_task(record, name, now)

    def test_each_bucket_from_a_sample_record(self):
        got = self.times()
        self.assertEqual(got["hours"], {"waiting": 2.0, "grounding": 1.0, "trade": 5.0, "inspector": 2.0,
                                        "design": 2.0, "owner": 1.0, "agent": 0.0})

    def test_the_buckets_sum_to_the_span(self):
        got = self.times()
        self.assertEqual(got["span"], 13.0)
        self.assertEqual(sum(got["hours"].values()), got["span"])
        self.assertTrue(got["done"])
        self.assertIsNone(got["unknown_before"])

    def test_a_task_not_done_runs_to_now(self):
        got = self.times(record=RECORD[:6], now=at(7))
        self.assertEqual(got["span"], 7.0)
        self.assertEqual(got["hours"]["trade"], 3.0)        # 3-5 and 6-7
        self.assertFalse(got["done"])

    def test_another_agent_s_hold(self):
        got = self.times(record=[task(0, "open"), task(1, "claimed"), task(2, "held", on=["agent"]), task(4, "done")])
        self.assertEqual(got["hours"]["agent"], 2.0)

    def test_a_task_from_before_the_floor_record_shows_what_is_known(self):
        # no "open" line: the task was open before the record; its time counts from the first line the record has
        record = [r for r in RECORD if not (r.get("kind") == "task" and r["state"] == "open")]
        got = self.times(record=record)
        self.assertEqual(got["unknown_before"], at(2))
        self.assertEqual(got["span"], 11.0)
        self.assertEqual(sum(got["hours"].values()), 11.0)
        self.assertEqual(got["hours"]["waiting"], 0.0)
        import tasktime
        self.assertIn("not recorded before", tasktime.line(got, lambda t: "11-25 09:00"))

    def test_a_task_the_record_does_not_name(self):
        self.assertIsNone(self.times(name="p1-t5-builders"))

    def test_summed_per_goal(self):
        import tasktime
        got = tasktime.of_goal(RECORD, ["p1-t2-builders", "p1-t9-builders", "p1-t5-builders"], at(20))
        self.assertEqual(got["tasks"], 2)
        self.assertEqual(got["hours"]["trade"], 5.0 + 16.0)
        self.assertEqual(got["hours"]["waiting"], 2.0 + 3.0)
        self.assertEqual(got["unknown"], 1, "p1-t5-builders has no line in the record")


class TheFloorWritesIt(unittest.TestCase):
    def test_a_queued_task_change_is_a_line_in_the_log(self):
        import test_v18_2_on_demand as OD
        t = OD.OnDemand("test_a_task_claimed_before_the_install_with_no_order_is_found_to_resume")
        t.setUp()
        self.addCleanup(t.doCleanups)
        import floor
        floor.queue_write(t.config(), "p1-t2-builders", at(1), state="held", on=["owner"], holds=["[[x]]"], log="11-25 held")
        with open(floor.log_path(t.config())) as h:
            lines = [json.loads(l) for l in h]
        mine = [l for l in lines if l.get("kind") == "task"]
        self.assertEqual(mine, [{"kind": "task", "task": "p1-t2-builders", "state": "held", "on": ["owner"], "t": at(1),
                                 "at": "2027-01-15T09:00:00+00:00"}])   # v21.4 (K4)

    def test_the_kinds_of_a_task_s_holds(self):
        import floor
        found = [{"kind": "you", "source": "letter"}, {"kind": "agent", "to": "claude_design", "design": True},
                 {"kind": "agent", "to": "keeper", "design": False}, {"kind": "you", "source": "run"}]
        self.assertEqual(floor.hold_kinds(found), ["owner", "design", "agent"])


if __name__ == "__main__":
    unittest.main()
