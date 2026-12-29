#!/usr/bin/env python3
"""V20 (K2): the catch-up through the watcher. The first factory's shape, mid-flight (seven orders in flight across the
stages, a verdict awaited, a question open, a run request open, tasks done before the conversion, the owner's chores, a
letter waiting in every mailbox) and at rest (no order in flight, no verdict awaited), each installs v20, verifies, goes
down and up, then lives a day through the watcher's own turn() with every agent type played by a script (bin/tests/
day.py). What holds at the end of the day, each a test:

  - every order in flight at the install reached an ending or is held on a named link, and none changed hands;
  - every agent type was told of its first job, the millwright and the planner among them, and no line was typed twice
    into one session;
  - no agent sat with work on its list and its session up, idle and waiting for no verdict, for longer than
    board.stopped_minutes twice over with no line typed and no finding on Health naming it;
  - nothing was typed into a session working an order, and nothing into a session that is no agent's;
  - the orchestrator was never started, and its waiting letters are counted for the owner;
  - every finding on Health names what to do, and goes when its cause goes;
  - V20, the halt addendum: halted at noon for an hour, from the end of the grace to the resume no line is typed, no
    session started and no turn worked.

One day a shape, run once for the class.

    python3 -m unittest discover -s bin/tests -p 'test_v20_day.py'
"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import day as D  # noqa: E402

TYPES = ("trade", "inspector", "vault", "millwright", "planner")
TO_DO = re.compile(r"factory \w+|look at|tmux |-> ")


class MidFlight(unittest.TestCase):
    SHAPE = D.Day

    @classmethod
    def setUpClass(cls):
        class Run(cls.SHAPE):
            def runTest(self):
                pass
        cls.day = Run()
        try:
            cls.day.setUp()
            cls.day.run_day()
        except BaseException:
            cls.day.doCleanups()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.day.doCleanups()

    def test_every_order_in_flight_reached_an_ending_or_is_held_on_a_named_link(self):
        if not self.day.AT_REST:
            self.assertEqual(sorted(D.names.short(o) for o in self.day.in_flight()), D.IN_FLIGHT)
        self.assertEqual(self.day.flight_not_ended(), [])

    def test_every_type_was_told_of_its_first_job_and_no_line_twice_in_a_session(self):
        told = {t for t, _, _ in self.day.told()}
        self.assertEqual([t for t in TYPES if t not in told], [])
        self.assertEqual(self.day.told_twice(), [])

    def test_no_agent_sat_with_work_past_twice_the_stopped_time_unseen(self):
        bound = 2 * self.day.config().board["stopped_minutes"] * 60
        self.assertEqual(self.day.sat(bound), [])

    def test_nothing_was_typed_into_a_working_session_or_the_owners(self):
        self.assertEqual(self.day.typed_into_working(), [])

    def test_every_tmux_call_is_of_a_form_the_stand_in_is_compared_on(self):
        with open(self.day.tmux_log) as h:
            forms = {D.form(json.loads(line)) for line in h}
        self.assertEqual(forms - D.DAYS_CALLS, set(), "v2.22.1 (K2): add it to day.py's DAYS_CALLS and to test_v22_1_standins")

    def test_the_orchestrator_was_never_started_and_its_letters_are_counted(self):
        self.assertNotIn("conductor", self.day.started_by_up)
        self.assertEqual([e for e in self.day.events if e[2] == "conductor"], [])
        import fleetmail
        letters = [n for n in os.listdir(self.day.P("correspondence/conductor")) if n.endswith(".md")]
        self.assertTrue(letters)
        self.assertIn(("conductor", len(letters)), [(stem, n) for stem, _, _, n in fleetmail.retired_waiting(self.day.config())])

    def test_halted_at_noon_nothing_is_typed_started_or_worked_from_the_grace_to_the_resume(self):
        import halt
        self.assertIsNotNone(self.day.resume_t, "the day halts at noon and resumes an hour later")
        self.assertEqual(self.day.in_the_halt(), [])
        self.assertIn("halted since", self.day.halt_said[0])
        self.assertIn("resumed", self.day.resume_said[0])
        self.assertIsNone(halt.read(self.day.config()))
        self.assertEqual(len(halt.spans(self.day.config())), 1)
        halted = [got for t, got in self.day.turns if self.day.halt_t <= t < self.day.resume_t]
        self.assertTrue(halted)
        self.assertEqual({tuple(got) for got in halted}, {("halt",)}, "a halted turn runs no pass")

    def test_every_finding_names_what_to_do_and_goes_when_its_cause_goes(self):
        seen = self.day.findings_by_cause()
        self.assertEqual(sorted(w for _, _, w in seen.values() if not TO_DO.search(w or "")), [])
        self.assertEqual(self.day.stale(), [])


class AtRest(MidFlight):
    class SHAPE(D.Day):
        AT_REST = True


class MidWeek(MidFlight):
    """V20 addendum (A3): installed with part of its week used, above where a full week's line would be. The line runs
    from the reading at the install to the ceiling at the reset, and no order open before the upgrade is held."""

    class SHAPE(D.Day):
        WEEK_USED = 70

    def gate(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "usage_gate"))
        import usage_gate
        return usage_gate

    def test_the_reading_is_above_a_full_weeks_line(self):
        ug, c = self.gate(), self.day.config()
        info = ug.state(c.at_root(c.gate["meter_file"]), c.gate["threshold"], self.day.T_UP)
        self.assertTrue(ug.pace(info, c.gate, self.day.T_UP)["holding"], "without the anchor the week would hold")

    def test_the_line_runs_from_the_reading_at_the_install(self):
        anchor = self.day.fleetwatch._pace_record(self.day.config()).get("anchor")
        self.assertIsNotNone(anchor, self.day.install_out[-2000:])
        self.assertEqual((anchor["used"], anchor["resets_at"]), (70.0, self.day.week["resets_at"]))
        ug, c = self.gate(), self.day.config()
        info = ug.state(c.at_root(c.gate["meter_file"]), c.gate["threshold"], self.day.T_UP)
        at = lambda t: ug.pace(info, c.gate, t, anchor=anchor)["line"]
        self.assertAlmostEqual(at(anchor["t"]), 70.0 + c.gate["pace_lead"], delta=0.01)
        self.assertAlmostEqual(at(anchor["resets_at"] - 1), c.gate["threshold"] - c.gate["owner_reserve"], delta=0.01)

    def test_no_order_open_before_the_upgrade_was_held(self):
        rec = self.day.fleetwatch._pace_record(self.day.config())
        self.assertEqual(rec.get("holds") or [], [])
        self.assertFalse(rec.get("holding"))
        said = [w for _, got in self.day.turns for _, w in got.get("pace", []) if "holding" in w]
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
