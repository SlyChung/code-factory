#!/usr/bin/env python3
"""v19.4 (K3): a denial names the requirement that failed.

`factory board rule <wo> deny --failed <requirement>[,...] "<notes>"`: a denial without one is refused by name, and so
is one naming a requirement the order does not cover (an order that covers none: one of its task's). The field goes
where the notes go: the agent's line, a stuck order, the planner's job for an order stuck by denials. A ruling filed
before this release has none, and nothing requires one of it.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_denial.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_lists as Ls  # noqa: E402

NOW = Ls.NOW


class Denial(Ls.Lists):
    def report(self, oid=None):
        r = self.form("done", oid or self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 0, r.stderr)

    def deny(self, *args, oid=None):
        return self.run_board("rule", oid or self.wo, "deny", *args, where="inspector")


class Refused(Denial):
    def test_a_denial_with_no_requirement_is_refused_by_name(self):
        self.report()
        r = self.deny("the test pins setup")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("(none) is no requirement", r.stderr + r.stdout)      # v22.2 (K1): the answer's fault names none
        self.assertEqual(self.order()["status"], "reported")

    def test_one_naming_a_requirement_the_order_does_not_cover_is_refused(self):
        self.report()
        r = self.deny("--failed", "clock-t2-r9", "the test pins setup")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("clock-t2-r9", r.stderr + r.stdout)
        self.assertEqual(self.order()["status"], "reported")

    def test_an_order_with_no_requirement_to_name_is_denied_without_one(self):
        # a chore's order: no requirement covered, none on its task; a denial cannot name one, so none is asked
        goal = str(self.board.load(self.vault).tasks["clock-t2"]["front"]["goal"]).strip("[]\"' ")
        r = self.run_board("add", "task", "clock-t9", goal, "a chore", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("add", "order", "clock-t9", "readers", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = [o for o in self.board.load(self.vault).orders.values() if o.get("task") == "clock-t9"][0]["id"]
        self.run_pass()
        r = self.run_board("pick", oid, where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("done", oid, "--commit", "abc1234", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(self.deny("--failed", "clock-t2-r1", "not this", oid=oid).returncode, 0)
        r = self.deny("the chore is half done", oid=oid)
        self.assertEqual(r.returncode, 0, r.stderr)
        # the review of #46: denied again, it is stuck, and its text names no empty list of requirements
        self.assertEqual(self.board.load(self.vault).orders[oid]["status"], "picked", "a denial returns it to its trade")
        r = self.run_board("done", oid, "--commit", "abc1235", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.deny("still half done", oid=oid)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.board.load(self.vault).orders[oid]
        self.assertEqual(o["status"], "stuck")
        self.assertNotIn("(failed", o["stuck"])
        self.assertIn("still half done", o["stuck"])

    def test_a_confirm_needs_none(self):
        self.report()
        r = self.run_board("rule", self.wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)


class Carried(Denial):
    def test_the_agent_s_line_carries_it(self):
        import theloop
        self.report()
        r = self.deny("--failed", "clock-t2-r1", "the test pins setup")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.board.load(self.vault)
        o = rec.orders[self.wo]
        self.assertEqual(o["status"], "picked")
        self.assertEqual(o["rulings"][-1]["failed"], ["clock-t2-r1"])
        line = theloop.tell_line(rec, o, "builders")
        self.assertIn("clock-t2-r1", line)
        self.assertIn("the test pins setup", line)

    def test_the_stuck_order_and_the_planner_s_job_carry_it(self):
        import floor
        self.report()
        self.assertEqual(self.deny("--failed", "clock-t2-r1", "pins setup").returncode, 0)
        self.report()
        r = self.deny("--failed", "clock-t2-r1", "still pins setup")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.order()
        self.assertEqual(o["status"], "stuck")
        self.assertIn("clock-t2-r1", o["stuck"])
        jobs = floor.stuck_jobs(self.board.load(self.vault))
        self.assertEqual([(j["order"], j.get("failed")) for j in jobs], [(self.wo, ["clock-t2-r1"])])
        r = self.run_board("jobs", "planner", where="planner")
        self.assertIn("clock-t2-r1", r.stdout, r.stderr)


class Old(Denial):
    def test_an_old_ruling_with_none_still_reads(self):
        import theloop
        self.report()
        rec = self.board.load(self.vault)
        o = rec.orders[self.wo]
        o["status"] = "picked"
        o["rulings"] = [{"verdict": "deny", "by": "inspector", "at": NOW}]
        o["notes"] = ["an old denial"]
        line = theloop.tell_line(rec, o, "builders")
        self.assertIn("an old denial", line)
        o["status"], o["stuck_by"], o["stuck"] = "stuck", "denials", "denied twice: an old denial"
        self.assertEqual([j.get("failed") for j in floor_jobs(rec)], [[]])


def floor_jobs(rec):
    import floor
    return floor.stuck_jobs(rec)


class StuckOrder(unittest.TestCase):
    def test_the_stuck_jobs_go_by_number_and_any_prefix_reads(self):
        # the review of #47 (data 5): order_key gave strings, so the tenth sorted before the ninth, and an order
        # numbered otherwise (the dashboard's sample, job-N) gave None and the sort raised
        import types
        import floor
        stuck = lambda oid: {"id": oid, "status": "stuck", "stuck_by": "denials", "task": "clock-t2"}  # noqa: E731
        rec = types.SimpleNamespace(orders={oid: stuck(oid) for oid in ("wo-%d" % n for n in (10, 9, 2))},
                                    tasks={}, goals={}, phases={})      # v22.3: the lists are read too
        self.assertEqual([j["order"] for j in floor.stuck_jobs(rec)], ["wo-%d" % n for n in (2, 9, 10)])
        rec = types.SimpleNamespace(orders={oid: stuck(oid) for oid in ("job-12", "job-3")},
                                    tasks={}, goals={}, phases={})
        self.assertEqual([j["order"] for j in floor.stuck_jobs(rec)], ["job-3", "job-12"])


if __name__ == "__main__":
    unittest.main()
