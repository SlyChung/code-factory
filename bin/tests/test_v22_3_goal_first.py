#!/usr/bin/env python3
"""v22.3 (K2): goal work first. A room with a must-finish order ready is named no punch-list order and picks none; the
inspector takes must-finish reports first, and a punch-list one that has waited board.verdict_wait_minutes with them; extra
places open only for work that must finish; a room with nothing else ready does punch-list work; and punch-list work stops
at the week's line, must-finish work at the line plus its lead.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_goal_first.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402

NOW, MIN, HOUR, R1 = P.NOW, P.MIN, P.HOUR, P.R1


class Picking(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = self.punch(3)          # in gamma
        self.meter(5)
        self.give(3)

    def refusal(self, oid, stem, now=NOW):
        import theloop
        return theloop.pick_refused(self.config(), stem, oid, now)

    def punch_that_scores_higher(self, stem="smiths"):
        """A punch-list order three others come after, and a must-finish one nothing waits for."""
        first = self.work(self.a, stem)
        for t in (self.b, self.c):
            self.work(t, stem, after=[first])
        must = self.work("p5-t1001-smiths", stem)
        import score
        table = score.table(self.config(), self.rec())
        self.assertGreater(table[first]["total"], table[must]["total"], "the higher score is the punch-list order's")
        return first, must

    def test_a_room_with_a_must_finish_order_ready_is_named_and_picks_no_punch_list_one(self):
        punch, must = self.punch_that_scores_higher()
        self.assertEqual(self.offered()["smiths"][0], must)
        why = self.refusal(punch, "smiths")
        self.assertIn("%s comes first: it must finish, and %s is on the punch list" % (must, punch), why)
        self.assertIsNone(self.refusal(must, "smiths"))
        lines = self.cmd("smiths", "jobs", "smiths").splitlines()
        self.assertIn("%s · open · p5-t1001-smiths" % must, lines[0])
        self.assertIn("must finish", lines[0])
        self.assertIn("punch list", lines[1])

    def test_the_same_in_a_factory_with_one_order_at_a_time_and_with_the_score_off(self):
        punch, must = self.punch_that_scores_higher()
        for extra in ("", "score = false\n"):
            self.write_config(P.NONE + extra)
            self.assertIn("%s comes first" % must, self.refusal(punch, "smiths"), extra)
            self.assertIsNone(self.refusal(must, "smiths"), extra)
            self.assertIn(must, self.cmd("smiths", "jobs", "smiths").splitlines()[0])

    def test_within_one_list_the_score_is_unchanged(self):
        first = self.work(self.a, "smiths")
        self.work(self.b, "smiths", after=[first])         # it starts a chain; the other is a single order
        alone = self.work(self.c, "smiths")
        self.assertIn("%s comes first, score" % alone, self.refusal(first, "smiths"))

    def test_with_no_must_finish_order_ready_it_picks_punch_list_work(self):
        o = self.work(self.a, "smiths")
        self.assertEqual(self.offered(places=0), {"smiths": [o]})
        self.assertIsNone(self.refusal(o, "smiths"))
        self.cmd("smiths", "pick", o)
        self.assertEqual(self.o(o)["list"], "punch", "K8: kept from its pick")

    def test_a_must_finish_order_ready_while_punch_list_work_holds_the_places(self):
        held = self.work(self.a, "smiths")
        self.board.pick(self.vault, held, "smiths", NOW)
        must = self.work("p5-t1001-smiths", "smiths")
        self.assertIn("no place free", self.places.refusal(self.config(), self.rec(), "smiths", must, 0, NOW),
                      "an order under way is never stopped to make room")
        self.assertEqual(self.o(held)["status"], "picked")
        self.assertEqual(self.offered(places=2), {"smiths": [must]}, "the next place is the must-finish order's")

    def test_a_denied_punch_list_order_beside_a_ready_must_finish_one(self):
        denied = self.reported(self.work(self.a, "smiths"))
        must = self.work("p5-t1001-smiths", "smiths")
        self.rule(denied, "deny")                          # back in its agent's hands
        self.assertIsNone(self.refusal(must, "smiths"), "a denial on the punch list holds no goal work back")
        self.board.change(self.vault, denied, {"status": "open"}, "test", NOW)     # ... and back on its list
        self.assertIn("%s comes first: it must finish" % must, self.refusal(denied, "smiths"))
        self.assertEqual(self.offered()["smiths"][0], must)

    def test_a_denied_must_finish_order_is_still_worked_first(self):
        denied = self.reported(self.work("p5-t1001-smiths", "smiths"))
        self.rule(denied, "deny")
        other = self.work("p5-t1002-smiths", "smiths")
        self.assertIn("%s was denied and is back in work" % denied, self.refusal(other, "smiths"))

    def test_a_free_place_is_kept_for_another_room_s_must_finish_order(self):
        for t, stem in (("p5-t1001-smiths", "masons"), (self.a, "smiths")):
            self.board.pick(self.vault, self.work(t, stem), stem, NOW)
        must = self.work("p5-t1002-smiths", "masons")
        self.task("p5-t1030-smiths", "delta")
        punch = self.work("p5-t1030-smiths", "smiths")
        self.give(1)
        self.assertIn("kept for %s" % must, self.refusal(punch, "smiths"))
        self.assertIsNone(self.refusal(must, "masons"))


class Ruling(P.Phases):
    def test_must_finish_reports_first_and_a_late_punch_list_one_with_them(self):
        a, = self.punch(1)
        punch = self.reported(self.work(a, "smiths"), NOW)
        must = self.reported(self.work("p5-t1001-smiths", "masons"), NOW + 5 * MIN)
        self.write_config(P.CONFIG + "inspector_rulings = 1\n")

        def first(now):
            return [o["id"] for o in self.places.to_rule_now(self.config(), self.rec(), "inspector", now)[0]]
        self.assertEqual(first(NOW + 10 * MIN), [must])
        self.assertEqual(first(NOW + 31 * MIN), [punch], "past board.verdict_wait_minutes it holds its repository no longer")
        import board
        self.assertEqual([j["order"] for j in board.jobs(self.rec(), "inspector", True, self.config(), NOW + 10 * MIN)], [must, punch])
        self.assertEqual([j["order"] for j in board.jobs(self.rec(), "inspector", True, self.config(), NOW + 31 * MIN)], [punch, must])


class ExtraPlaces(P.Phases):
    """The landing gives three places past the baselines all along; what opens is what goal work could fill."""

    def setUp(self):
        super().setUp()
        import places
        self.places = places
        places.step = self.step_as_built
        import closing
        self.lent = closing.lent                          # v2.0.0 (part 4, K4): the others are at work on their own places
        busy = mock.patch.object(closing, "lent", lambda own, need, want: 0)
        busy.start()
        self.addCleanup(busy.stop)
        import supply
        used = mock.patch.object(supply, "in_use", return_value=99)      # K5: an estimate goes up only while every place is used
        used.start()
        self.addCleanup(used.stop)
        config = self.config()
        for m in range(0, 130, 10):                      # a slow week, read every ten minutes
            t = NOW - (130 - m) * MIN
            self.meter(20 + 0.0004 * m, t)
            places.step(config, t)

    def give(self, n):
        pass

    def step(self, now):
        self.meter(20.1, now)
        self.places.step(self.config(), now)
        st = self.places.read_state(self.config())
        own = self.places.baselines(self.config())
        return st["places"] - own, st["target"] - own, None if st.get("demand") is None else st["demand"] - own

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import places
        cls.step_as_built = staticmethod(places.step)

    def test_they_stop_at_the_must_finish_orders_that_could_fill_them(self):
        a, b = self.punch(2)
        self.work(a, "smiths")
        self.assertEqual(self.step(NOW), (0, 0, 0), "nothing must finish now")
        self.assertIn("paced", self.places.read_state(self.config()))
        one, two = self.work("p5-t1001-smiths", "masons"), self.work("p5-t1002-smiths", "masons")
        self.assertEqual(self.step(NOW + 2 * MIN), (1, 1, 1), "the second of one room needs a place, the first none")
        self.board.pick(self.vault, one, "masons", NOW)
        self.assertEqual(self.step(NOW + 4 * MIN)[0], 1)
        self.board.pick(self.vault, two, "masons", NOW)
        self.assertEqual(self.step(NOW + 6 * MIN)[0], 1, "in work, it holds the place")
        for o in (one, two):
            self.rule(self.reported(o))
        self.assertEqual(self.step(NOW + 8 * MIN), (0, 0, 0))

    def test_a_place_another_has_nothing_for_is_lent_before_one_is_opened(self):
        """The eighth review of part 4, K4."""
        import closing
        for t in ("p5-t1001-smiths", "p5-t1002-smiths"):
            self.work(t, "masons")
        self.assertEqual(self.step(NOW), (1, 1, 1))
        with mock.patch.object(closing, "lent", self.lent):
            self.assertEqual(self.step(NOW + 2 * MIN), (0, 0, 0))

    def test_a_punch_list_order_in_work_leaves_a_must_finish_one_its_place(self):
        a, = self.punch(1)
        self.board.pick(self.vault, self.work(a, "masons"), "masons", NOW)
        self.work("p5-t1001-smiths", "masons")
        self.assertEqual(self.step(NOW)[0], 1)

    def test_a_punch_list_order_in_work_asks_for_no_place_to_come(self):
        """The first review of v2.0.0's K5: it counted for as many places as an order takes, and lifted the cap with no must-finish work."""
        import closing
        a, = self.punch(1)
        self.board.pick(self.vault, self.work(a, "masons"), "masons", NOW)
        self.assertEqual(closing.demand(self.config(), self.rec(), 3.0), 0)
        self.work("p5-t1001-smiths", "masons")
        self.assertEqual(closing.demand(self.config(), self.rec(), 3.0), 3, "one held, three to come, one of its own")

    def test_a_punch_list_order_s_subagents_hide_none_of_a_must_finish_one_s(self):
        """The third review: three of it running stood for the three the other has still to take."""
        import closing
        import seats
        a, = self.punch(1)
        orders = [self.work(a, "masons"), self.work("p5-t1001-smiths", "masons")]
        for o in orders:
            self.board.pick(self.vault, o, "masons", NOW)
        busy = [{"id": "i%d" % n, "stem": "masons", "agent": "a%d" % n, "parent": None, "order": closing.naming.short(orders[0]), "type": "builder", "since": NOW}
                for n in range(3)]
        with mock.patch.object(seats, "running", return_value=busy), mock.patch.object(self.places, "_runs", return_value=busy):
            self.assertEqual(closing.demand(self.config(), self.rec(), 3.0), 5, "three held, three to take, one of its own")

    def test_one_order_s_refusals_hide_nothing_of_another_s(self):
        """The fifth review: two refused for one order stood for the two the other had still to take."""
        import closing
        import seats
        orders = [self.work("p5-t100%d-smiths" % n, "masons") for n in (1, 2)]
        for o in orders:
            self.board.pick(self.vault, o, "masons", NOW)
        one = closing.naming.short(orders[0])
        busy = [{"id": "i%d" % n, "stem": "masons", "agent": "a%d" % n, "parent": None, "order": one, "type": "builder", "since": NOW} for n in range(3)]
        line = [{"stem": "masons", "order": one, "since": NOW, "n": 2, "tier": 0, "score": 0}]
        with mock.patch.multiple(seats, running=lambda c: busy, waiting=lambda c: line), mock.patch.object(self.places, "_runs", return_value=busy):
            self.assertEqual(closing.demand(self.config(), self.rec(), 3.0), 7, "three and two refused, one and two to take, one of its own")

    def test_a_share_of_a_place_in_each_room_is_rounded_once(self):
        """The fourth review: each room rounded up for itself, and ten rooms at 1.05 asked for ten places."""
        import closing
        for stem in ("masons", "smiths"):
            self.board.pick(self.vault, self.work("p5-t100%d-smiths" % (1 + (stem == "smiths")), stem), stem, NOW)
        self.assertEqual(closing.demand(self.config(), self.rec(), 1.05), 1)

    def test_a_phase_held_by_its_list_opens_them_for_it(self):
        tasks = self.punch(2) + [self.task("p5-t1040-smiths", "delta")]
        self.write_config(P.CONFIG + "punch_limit = 0\n")
        self.goals_met()
        self.follow()
        for t in (tasks[0], tasks[2]):
            self.work(t, "smiths")
        self.assertEqual(self.step(NOW)[0], 1)

    def test_with_no_lists_nothing_caps_them(self):
        import board
        with board.locked(self.vault):
            rec = self.rec()
            p = dict(rec.phases["p5"])
            p.pop("lists")
            board._save(self.vault, rec, "phases", p, "test", NOW, "set", {})
        places, target, demand = self.step(NOW)
        self.assertIsNone(demand)
        self.assertGreaterEqual((places, target), (3, 3), "as many as the landing gives")
        self.assertNotIn("paced", self.places.read_state(self.config()))


class TheLine(P.Phases):
    """Half the week gone: the line at 43.5 (half of 87), 55.5 with gate.pace_lead."""

    def setUp(self):
        super().setUp()
        self.a, = self.punch(1)
        self.punch_order, self.must = self.work(self.a, "smiths"), self.work("p5-t1001-smiths", "masons")
        self.give(3)

    def test_punch_list_work_stops_at_the_line_and_must_finish_work_goes_on_to_the_lead(self):
        import theloop
        self.meter(40)
        self.assertEqual(self.offered(), {"smiths": [self.punch_order], "masons": [self.must]})
        self.meter(46)
        self.assertEqual(self.offered(), {"masons": [self.must]})
        self.assertIn("the week's usage is at its line", theloop.pick_refused(self.config(), "smiths", self.punch_order, NOW))
        self.assertIsNone(theloop.pick_refused(self.config(), "masons", self.must, NOW))
        self.assertEqual(theloop.work_on_list(self.config(), self.rec(), "smiths", NOW), [], "nothing on its list to take up")
        self.assertIn("punch list, waits", self.cmd("smiths", "jobs", "smiths"))
        self.meter(60)
        self.assertIn("holds to its pace", theloop.pick_refused(self.config(), "masons", self.must, NOW))

    def test_one_picked_before_goes_on(self):
        import theloop
        self.rule(self.reported(self.punch_order), "deny")
        self.meter(46)
        self.assertEqual([o["id"] for o in theloop.work_on_list(self.config(), self.rec(), "smiths", NOW)], [self.punch_order])

    def test_with_no_reading_nothing_is_held(self):
        self.assertEqual(self.offered(), {"smiths": [self.punch_order], "masons": [self.must]})


if __name__ == "__main__":
    unittest.main()
