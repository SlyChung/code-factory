#!/usr/bin/env python3
"""The fourth review of #45 (v19.3), through the watcher's own turn().

- Blocking 1: an all-met task's check order is written on the inspector's list, reported, with the inspector as its
  agent, so the loop never told the inspector of it (it told only of an order reported by another). It is now told,
  once, with the rule line; and a check order unruled for floor.stall_hours is named on Health, until it is ruled.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_fourth.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_review45_third as T3  # noqa: E402

R = T3.R
NOW, MIN, HOUR = R.NOW, R.MIN, R.HOUR


class CheckOrderTold(T3.AllMet):
    def insp(self):
        return self.config().inspector

    def run_idle_inspector(self, until_min, step=10):
        insp = self.insp()
        for k in range(0, until_min, step):
            self.lane(insp, state="idle", last_call=NOW - 600)
            self.turn(NOW + k * MIN)

    def test_an_idle_inspector_is_told_of_the_check_order_once(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        self.run_idle_inspector(120)
        oid = self.checks("p1-t5-builders")[0]["id"]
        told = [t for t in self.typed_to(self.insp()) if oid in t]
        self.assertEqual(len(told), 1, self.typed_to(self.insp()))
        self.assertIn("to rule on", told[0])

    def test_once_it_confirms_the_task_is_done_and_the_goal_ready_for_review(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        self.run_idle_inspector(30)
        oid = self.checks("p1-t5-builders")[0]["id"]
        self.assertTrue([t for t in self.typed_to(self.insp()) if oid in t])
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 40 * MIN)
        self.turn(NOW + 50 * MIN)
        self.assertEqual(self.worked("p1-t5-builders"), "done")
        self.assertEqual(self.goal(), "ready for review")

    def health(self):
        """The check order's own line (the line for an agent told and still idle, the fifth review of #44, S4, may
        stand beside it: it names the same order once the inspector's session has sat idle board.stopped_minutes)."""
        import floor
        return [f["what"] for f in floor.findings(self.config()) if "the check order of" in f["what"]]

    def test_unruled_past_stall_hours_it_is_named_on_health_until_ruled(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        stall = self.config().floor["stall_hours"]
        self.run_idle_inspector(int(stall * 60) - 60, step=60)
        oid = self.checks("p1-t5-builders")[0]["id"]
        self.assertEqual([h for h in self.health() if oid in h], [], "not before floor.stall_hours")
        for k in range(int(stall * 60), int(stall * 60) + 121, 60):
            self.lane(self.insp(), state="idle", last_call=NOW - 600)
            self.turn(NOW + k * MIN)
        named = [h for h in self.health() if oid in h]
        self.assertEqual(len(named), 1, self.health())
        self.assertIn("p1-t5-builders", named[0])
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + (stall + 3) * HOUR)
        self.assertEqual([h for h in self.health() if oid in h], [], "gone once ruled")


for _n in dir(T3.AllMet):
    if _n.startswith("test_") and _n not in CheckOrderTold.__dict__:
        setattr(CheckOrderTold, _n, None)

class HeldPlanner(T3.EndedWithoutIdle):
    def spec_starts(self, jid):
        return [s for s in self.planner_starts() if jid in s[1]]

    def hold(self, page="page-a", t0=NOW):
        """A spec job ended before `idle` twice in a row: held. -> (its id, the time)."""
        self.spec_commit(page, t0)
        self.turn(t0 + 10 * MIN)
        jid = [j["id"] for j in self.spec_jobs(t0 + 10 * MIN)][-1]
        t = self.ended_early(t0 + 12 * MIN)
        self.turn(t + 2 * HOUR + MIN)
        t = self.ended_early(t + 2 * HOUR + 3 * MIN)
        self.assertIn(jid, self.state().get("held") or {})
        return jid, t

    def clean_end(self, t):
        self.up.add("planner")
        self.lane("planner", state="working", last_call=t)
        self.turn(t)
        self.idle(t + MIN)
        self.lane("planner", state="idle", last_call=t + MIN)
        self.turn(t + 2 * MIN)

    def test_a_held_job_is_started_once_more_when_the_hold_lapses_and_a_clean_end_takes_it(self):
        self.phase_open()
        for args in (("add", "goal", "p1-clock9", "A goal"),
                     ("add", "task", "p1-clock9", "Its first task", "--component", "store")):
            r = self.run_board(*args, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        jid, t = self.hold()
        lapse = self.config().floor["grounding_hours"] * 12 * HOUR
        for k in range(0, int(lapse // MIN) - 30, 30):
            self.turn(t + k * MIN)
        self.assertEqual(len(self.spec_starts(jid)), 2, "held: not started again before the hold lapses")
        self.assertTrue([f for f in self.found("planner down") if jid in f["what"]], "named while held")
        for k in range(int(lapse // MIN) - 30, int(lapse // MIN) + 61, 10):
            if len(self.spec_starts(jid)) == 3:
                break
            self.turn(t + k * MIN)
        self.assertEqual(len(self.spec_starts(jid)), 3, "the hold lapsed: started once more")
        t2 = t + (k + 5) * MIN
        self.clean_end(t2)
        self.assertEqual(self.spec_jobs(t2 + 3 * MIN), [], "a clean end takes it")
        self.assertNotIn(jid, self.state().get("held") or {})   # (the goal's orders job, never brought up, is held too)
        for k in range(3, 40, 10):
            self.turn(t2 + k * MIN)
        self.assertEqual([f for f in self.found("planner down") if jid in f["what"]], [], "its finding goes")
        self.assertNotEqual(self.board.load(self.vault).goals["p1-clock9"]["front"].get("state"), "planned",
                            "the goal opens once no spec job holds openings")

    def test_a_later_spec_jobs_clean_end_does_not_take_the_held_one(self):
        a, t = self.hold()
        self.spec_commit("page-b", t + HOUR)
        k = 70
        while not [s for s in self.planner_starts() if "page-b" in s[1]] and k < 120:
            self.turn(t + k * MIN)
            k += 1
        self.assertTrue([s for s in self.planner_starts() if "page-b" in s[1]], "B is started past the held A")
        self.clean_end(t + (k + 1) * MIN)
        self.assertEqual([j["id"] for j in self.spec_jobs(t + (k + 4) * MIN)], [a], "A is still listed, B taken")
        self.assertIn(a, self.state().get("held") or {})
        self.assertTrue([f for f in self.found("planner down") if a in f["what"]], "A's finding stands")
        lapse = self.config().floor["grounding_hours"] * 12 * HOUR
        for k2 in range(k + 5, int((lapse + 2 * HOUR) // MIN), 30):
            if self.spec_starts(a)[2:]:
                break
            self.turn(t + k2 * MIN)
        self.assertEqual(len(self.spec_starts(a)), 3, "A, once its hold lapses")
        self.clean_end(t + (k2 + 5) * MIN)
        self.assertEqual(self.spec_jobs(t + (k2 + 9) * MIN), [], "A taken, and B with it: seen passes both")

    def test_two_jobs_down_are_two_findings(self):
        a, t = self.hold()
        self.spec_commit("page-b", t + HOUR)
        k = 70
        while not [s for s in self.planner_starts() if "page-b" in s[1]] and k < 120:
            self.turn(t + k * MIN)
            k += 1
        self.ended_early(t + (k + 1) * MIN)
        named = [f["what"] for f in self.found("planner down")]
        self.assertEqual(len(named), 2, named)
        self.assertTrue([w for w in named if a in w])


for _n in dir(T3.EndedWithoutIdle):
    if _n.startswith("test_") and _n not in HeldPlanner.__dict__:
        setattr(HeldPlanner, _n, None)


import test_v19_3_review45_spec as S  # noqa: E402


class TwoPendingAdds(S.Spec):
    """The fourth review of #45 (3): two change orders adding to one built section before its task is done give two
    IDs: the IDs a pending callout names are taken."""
    A1 = ("- When the store restarts, the store shall read its last commit first.\n"
          "  example:: when the store starts after a stop, then its first read is the last commit")
    A2 = ("- When the disk is full, the store shall refuse the commit.\n"
          "  example:: when the disk is full and a tick ends, then no commit is made and a line is logged")

    def test_the_second_gets_the_next_id(self):
        T = S.T
        g1 = self.apply(T.letter(T.section(added=[self.A1]), subject="restart"))
        g2 = S.CO().apply(self.config(), self.file(T.letter(T.section(added=[self.A2]), subject="disk full"),
                                                   name="2026-12-03-claude_design-disk-full.md"), now=T.W.NOW)
        self.assertEqual(g1["added"], ["clock-store-commits-r4"])
        self.assertEqual(g2["added"], ["clock-store-commits-r5"])
        self.assertEqual(self.page().count("Added, as clock-store-commits-r4:"), 1)


class MetPassTried(T3.AllMet):
    """The fourth review of #45 (10): the vault refusing while a check order is written skips only that: the rest of
    the floor's pass runs."""
    def test_a_failing_met_pass_leaves_the_rest_of_the_pass(self):
        import floor
        ran = []
        old = floor.met_pass, floor.overturned_pass
        self.addCleanup(lambda: (setattr(floor, "met_pass", old[0]), setattr(floor, "overturned_pass", old[1])))

        def refuses(config, now):
            raise OSError("the vault refused")
        floor.met_pass = refuses
        floor.overturned_pass = lambda config, now: ran.append(now) or []
        floor.floor_pass(self.config(), NOW)
        self.assertEqual(ran, [NOW])


for _n in dir(T3.AllMet):
    if _n.startswith("test_") and _n not in MetPassTried.__dict__:
        setattr(MetPassTried, _n, None)


import test_v19_3_planner as P  # noqa: E402


class ReplacesInTheStart(P.Planner):
    """The fourth review of #45 (4): a change order's `Replaces:` goes with the spec job, and its start says a built
    requirement's change is a new task that lists it."""
    def test_replaces_goes_with_the_job_and_into_its_start(self):
        import floor
        path = os.path.join(self.vault, "Specs", "clock.md")
        with open(path, "w") as h:
            h.write("A page.\n")
        self.vgit(NOW, "add", path)
        self.vgit(NOW, "commit", "-q", "-m", "spec: a change order applied\n\nChange-order: x.md\nMoved: "
                  "clock-store-commits-r1, clock-store-commits-r4\nReplaces: clock-store-commits-r1")
        job = self.jobs(NOW + 10 * MIN)[0]
        self.assertEqual(job["replaces"], ["clock-store-commits-r1"])
        words = floor.moved_words(job, {"clock-store-commits-r1": ["p1-t2-builders, done"]})
        self.assertIn("pending callout: clock-store-commits-r1, each changed by a new task", words)
        self.assertIn("a new task", words)
        self.assertIn("`add requirement <task> --spec <it>`", words)
        self.turn(NOW + 10 * MIN)
        self.assertIn("a new task", self.planner_starts()[-1][1])

    def test_replaces_none_is_none(self):
        path = os.path.join(self.vault, "Specs", "clock.md")
        with open(path, "w") as h:
            h.write("A page.\n")
        self.vgit(NOW, "add", path)
        self.vgit(NOW, "commit", "-q", "-m", "spec: x\n\nChange-order: x.md\nMoved: none\nReplaces: none")
        self.assertEqual(self.jobs(NOW + 10 * MIN)[0]["replaces"], [])


if __name__ == "__main__":
    unittest.main()
