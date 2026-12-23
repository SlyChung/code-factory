#!/usr/bin/env python3
"""v21.5: a trade fills the places it is given.

K1  A trade at its own prompt, its background subagents running or not, is told every order it has a place for, in the
    order to pick them, once for a set.
K2  Past its context's threshold a trade is named no new order; its orders reach their verdicts, and it is cleared.
K3  The capacity record counts the places a trade could fill now, and for how long; Health's red item at 30 minutes.
K4  The watcher takes up a changed factory.toml, or says why not; `factory status` names settings behind it; the
    places line says what the next place waits for.

    python3 -m unittest discover -s bin/tests -p 'test_v21_5_fill.py'
"""
import os
import re
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_several as V  # noqa: E402

NOW, MIN, Wd = V.NOW, V.MIN, V.Wd
NUMBER = re.compile(r"\bwo-\d+\b")


class Fill(V.Several):
    """builders has the toy board's order in work, in the store."""
    board_set = "extra_places_max = 8\n"

    def setUp(self):
        import places
        self.real_step = places.step              # Several stands its own in: the places are the test's
        super().setUp()
        self.set_board(self.board_set)
        for stem in ("masons", "smiths"):
            self.up.add(stem) if isinstance(self.up, set) else self.up.append(stem)
            self.lane(stem, ctx=20000)

    def set_board(self, text):
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + text)

    def after(self, repo, agent, before):
        oid = self.board.add_order(self.vault, self.tasks[repo], agent, NOW, who="planner", after=before)
        self.board.settle(self.vault, NOW)
        return oid

    def repo(self, name):
        tid = "%s-t1" % name
        r = self.run_board("add", "task", tid, "clock-g1", "a piece in %s" % name, "--component", name, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.tasks[name] = tid

    def idle(self, stem):
        r = self.run_board("idle", stem, where=stem)
        self.assertEqual(r.returncode, 0, r.stderr)

    def confirmed(self, oid):
        """Confirmed and done with: the toy's one piece reports its tests, then its code."""
        while self.status(oid) != "done":
            if self.status(oid) == "picked":
                self.board.report_done(self.vault, oid, "abc1234", {}, "builders", NOW)
            self.board.rule(self.vault, oid, "confirm", None, "inspector", NOW)

    def at_its_prompt(self, stem="builders", ctx=20000, subs=2):
        """The session at its prompt, its background subagents running: the monitor reads the lane as working."""
        self.lane(stem, state="working", ctx=ctx, own="idle", subs=subs)

    def told(self, stem="builders"):
        """The lines that name orders to pick, each as the orders it names, in order."""
        return [NUMBER.findall(l.split("now: ")[1].split(". Pick")[0]) if "now: " in l else NUMBER.findall(l)[:1]
                for l in self.typed_to(stem) if "in the background, and end your turn" in l]

    def findings(self, kind):
        import floor
        return [f["what"] for f in floor.findings(self.config()) if floor.finding_kind(f) == kind]


class ToldOfEveryOrder(Fill):
    def the_day(self):
        """One in work with its subagents running, eight places, four pickable orders in four free repositories."""
        self.give(8)
        four = [self.order(r) for r in ("alpha", "beta", "gamma", "delta")]
        self.after("alpha", "masons", [four[2]])                  # the third frees an order of an idle trade: first
        self.at_its_prompt()
        return [four[2], four[0], four[1], four[3]]

    def test_the_day_s_board_all_four_named_in_score_order_on_that_pass(self):
        want = self.the_day()
        self.turn(NOW)
        self.assertEqual(self.told(), [want], self.typed_to("builders"))
        line = self.typed_to("builders")[-1]
        self.assertIn("%s (score 23: idle agent 20, frees 3)" % want[0], line)
        self.assertIn("%s (score 5: a single order 5)" % want[1], line)

    def test_picked_in_the_order_named_all_are_allowed_and_out_of_order_refused(self):
        want = self.the_day()
        self.turn(NOW)
        self.refused(want[1], "%s comes first" % want[0])
        for oid in self.told()[0]:
            self.picked(oid)

    def test_nothing_in_work_three_places_and_three_orders_told_of_three(self):
        self.give(3)
        three = [self.order(r, "smiths") for r in ("alpha", "beta", "gamma")]
        self.turn(NOW)
        self.assertEqual(self.told("smiths"), [three], self.typed_to("smiths"))

    def test_an_idle_agent_is_told_of_all_its_orders_at_once(self):
        self.turn(NOW - 2 * MIN)
        self.idle("smiths")
        self.turn(NOW)
        self.give(3)
        three = [self.order(r, "smiths") for r in ("alpha", "beta", "gamma")]
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told("smiths"), [three], self.typed_to("smiths"))

    def test_a_session_cleared_at_its_order_s_end_is_told_of_all_at_its_start_and_not_again(self):
        self.give(3)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        self.lane("builders", state="working", ctx=20000)
        self.confirmed(self.wo)
        three = [self.order(r) for r in ("alpha", "beta", "gamma")]
        self.lane("builders", ctx=20000)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.told()), 1, self.typed_to("builders"))
        self.assertEqual([i for i in self.told()[0] if i in three], three)
        self.assertIn("Your session is clear", self.typed_to("builders")[-1])
        self.turn(NOW + 5 * MIN)
        self.assertEqual(len(self.told()), 1, "not told the same set again")

    def test_no_more_than_its_free_places(self):
        self.give(2)
        four = [self.order(r) for r in ("alpha", "beta", "gamma", "delta")]
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [four[:2]])

    def test_places_given_to_one_trade_are_not_offered_to_the_next(self):
        self.give(3)
        self.picked(self.order("alpha", "smiths"), "smiths")
        for stem, repos in (("builders", ("alpha", "beta", "gamma")), ("smiths", ("beta", "gamma", "delta"))):
            for r in repos:
                self.order(r, stem)
            self.at_its_prompt(stem)
        self.turn(NOW)
        self.assertEqual(sum(len(x) for s in ("builders", "smiths") for x in self.told(s)), 3)

    def test_two_orders_in_one_repository_the_higher_alone(self):
        self.give(8)
        low, high = self.order("alpha"), self.order("alpha")
        self.after("beta", "masons", [high])
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [[high]])
        self.assertNotIn(low, self.typed_to("builders")[-1])

    def test_a_denial_back_on_the_list_is_named_alone(self):
        self.give(8)
        denied = self.order("alpha")
        self.board.pick(self.vault, denied, "builders", NOW)
        self.board.report_done(self.vault, denied, "abc1234", {}, "builders", NOW)
        self.board.rule(self.vault, denied, "deny", "no", "inspector", NOW, reopen=True)
        other = self.order("beta")
        self.at_its_prompt()
        self.turn(NOW)
        line = self.typed_to("builders")
        self.assertEqual(len(line), 1, line)
        self.assertIn("%s was denied after your session was cleared" % denied, line[0])    # with what failed
        self.assertNotIn(other, line[0])
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.typed_to("builders")), 1)

    def test_the_same_set_once_a_changed_set_once_more(self):
        want = self.the_day()
        for k in range(3):
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.told(), [want])
        self.picked(want[0])
        for k in range(3, 6):
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.told(), [want, want[1:]])

    def test_a_running_turn_or_a_question_is_not_typed_into(self):
        self.the_day()
        for own in ("working", "waiting"):
            self.lane("builders", state="working", ctx=20000, own=own, subs=1)
            self.turn(NOW)
            self.assertEqual(self.typed_to("builders"), [], own)

    def test_a_monitor_that_does_not_say_leaves_it_as_it_was(self):
        self.the_day()
        self.lane("builders", state="working", ctx=20000, subs=2)
        self.turn(NOW)
        self.assertEqual(self.typed_to("builders"), [])

    def test_a_line_that_did_not_go_in_is_owed_again(self):
        import typist
        want = self.the_day()
        old = typist.send
        self.addCleanup(lambda: setattr(typist, "send", old))
        typist.send = lambda *a, **k: (typist.HELD, "in the box")
        self.turn(NOW)
        typist.send = old
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.told(), [want])

    def test_a_hold_takes_the_offer_back_and_it_is_told_again_once_it_lifts(self):
        want = self.the_day()
        self.turn(NOW)
        old = self.fleetwatch.pace_holds
        self.addCleanup(lambda: setattr(self.fleetwatch, "pace_holds", old))
        self.fleetwatch.pace_holds = lambda config, now=None: True
        self.turn(NOW + 2 * MIN)
        self.fleetwatch.pace_holds = old
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told(), [want, want])

    def test_with_no_ceiling_nothing_new_is_told(self):
        self.set_board("")
        self.turn(NOW - 2 * MIN)                                   # the loop's first run replays nothing
        self.idle("smiths")
        self.the_day()
        self.turn(NOW)
        self.assertEqual(self.typed_to("builders"), [])
        for r in ("alpha", "beta"):
            self.order(r, "smiths")
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told("smiths"), [])
        self.assertIn("is open on your job list", self.typed_to("smiths")[-1])

    def test_with_the_score_off_v21_s_order(self):
        self.set_board("extra_places_max = 8\nscore = false\n")
        self.give(8)
        tests, code = self.order("alpha", kind="tests"), self.order("beta", kind="code")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [[code, tests]])
        self.picked(code)
        self.picked(tests)

    def test_every_line_the_kit_types_is_read_as_its_own(self):
        import typist
        self.the_day()
        self.turn(NOW)
        self.assertTrue(typist.own(self.typed_to("builders")[-1]))


class NonePicked(Fill):
    def test_told_and_none_picked_in_fifteen_minutes_is_on_health_and_not_told_again(self):
        self.give(8)
        oid = self.order("alpha")
        for k in range(8):                                         # 14 minutes
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
            self.places._write_state(self.config(), dict(self.places.read_state(self.config()), t=NOW + 2 * k * MIN))
        self.assertEqual(self.findings("not taken"), [])
        self.turn(NOW + 16 * MIN)
        self.assertEqual(len(self.findings("not taken")), 1)
        self.assertIn(oid, self.findings("not taken")[0])
        self.assertEqual(self.told(), [[oid]])
        self.picked(oid)
        self.turn(NOW + 18 * MIN)
        self.turn(NOW + 20 * MIN)
        self.assertEqual(self.findings("not taken"), [])


class AFreshSession(Fill):
    def test_past_the_threshold_nothing_new_is_told_then_cleared_then_told(self):
        self.give(8)
        self.turn(NOW)
        second = self.order("alpha")
        self.picked(second)
        self.at_its_prompt(ctx=95000)
        self.turn(NOW + 2 * MIN)
        new = self.order("beta")
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.typed_to("builders"), [])
        self.b("done", second, "--commit", "abc1235")
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.lane("builders", ctx=95000)                          # its subagents done: v21 cleared it here
        self.turn(NOW + 6 * MIN)
        self.assertEqual(self.typed_to("builders"), [], "its orders wait for their verdicts")
        for oid in (second, self.wo):
            self.confirmed(oid)
        self.turn(NOW + 8 * MIN)
        typed = self.typed_to("builders")
        self.assertEqual(typed[0], "/clear", typed)
        self.lane("builders", ctx=9000)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(len(self.told()), 1, self.typed_to("builders"))
        self.assertIn(new, self.told()[0])

    def test_under_the_threshold_it_is_told(self):
        self.give(8)
        oid = self.order("alpha")
        self.at_its_prompt(ctx=70000)
        self.turn(NOW)
        self.assertEqual(self.told(), [[oid]])


class TheMeasure(Fill):
    def setUp(self):
        import places
        self.real_step = places.step              # the fixture puts the test's own places in its stead
        super().setUp()

    def stand(self, now, places=8):
        """The watcher's own turn of the places, the count given (the landing is test_v21_places's)."""
        st = self.places.read_state(self.config())
        st.update(places=places, t=now)
        self.places._fillable(self.config(), st, places, now)
        self.places._write_state(self.config(), st)
        self.places._name_unfilled(self.config(), st, now)
        self.places.measure(self.config(), now, None, places)
        import floor
        floor.clear_findings(self.config(), now)
        return self.places.read_lines(self.places.capacity_path(self.config()))[-1]

    def test_the_day_s_board_reads_four(self):
        for r in ("alpha", "beta", "gamma", "delta"):
            self.order(r)
        line = self.stand(NOW)
        self.assertEqual((line["fillable"], line["fillable_minutes"]), (4, 0))

    def test_places_and_no_pickable_order_reads_none(self):
        self.assertEqual(self.stand(NOW)["fillable"], 0)

    def test_a_red_item_at_thirty_minutes_that_clears_at_none(self):
        import floor
        oid = self.order("alpha")
        for k in range(15):
            self.stand(NOW + 2 * k * MIN)                          # 28 minutes
        self.assertEqual(self.findings("unfilled"), [])
        self.stand(NOW + 30 * MIN)
        self.assertEqual(len(self.findings("unfilled")), 1)
        self.assertIn("1 place a trade could fill, 30 minutes: builders %s" % oid, self.findings("unfilled")[0])
        self.assertIn("unfilled", floor.RED_FINDINGS)
        line = self.places.status_line(self.config(), now=NOW + 30 * MIN)
        self.assertIn("1 place a trade could fill, 30 minutes", line)
        self.picked(oid)
        self.stand(NOW + 32 * MIN)
        self.assertEqual(self.findings("unfilled"), [])

    def test_a_long_gap_between_two_turns_is_not_counted(self):
        self.order("alpha")
        self.stand(NOW)
        self.stand(NOW + 180 * MIN)
        self.assertEqual(self.findings("unfilled"), [])

    def test_the_step_itself_keeps_the_count(self):
        import test_v21_places as P
        self.order("alpha")
        step = self.real_step
        for k in range(4):
            P.write_meter(self.config(), 20, NOW + k * 5 * MIN)
            step(self.config(), NOW + k * 5 * MIN)
        st = self.places.read_state(self.config())
        self.assertEqual((st["fillable"]["n"], st["fillable"]["seconds"]), (0, 0), "no extra place, builders has its one")
        self.order("alpha", "smiths")                              # smiths has nothing in work: its own place is free
        for k in range(4, 7):
            P.write_meter(self.config(), 20, NOW + k * 5 * MIN)
            step(self.config(), NOW + k * 5 * MIN)
        st = self.places.read_state(self.config())
        self.assertEqual((st["fillable"]["n"], st["fillable"]["seconds"]), (1, 10 * MIN))
        self.assertEqual(st["max"], 8)

    def test_a_trade_past_its_threshold_is_not_counted(self):
        self.order("alpha")
        self.give(8)
        self.at_its_prompt(ctx=95000)
        self.turn(NOW)
        self.assertEqual(self.stand(NOW + MIN)["fillable"], 0)


class ReviewOne(Fill):
    """Review 1 of v21.5: places nobody can take, words that outlive the watcher, and a file taken up half."""
    def rival(self):
        """smiths has an order in work and a higher one to pick; builders has one in work and a lower one. One place."""
        self.give(1)
        self.picked(self.order("alpha", "smiths"), "smiths")
        high, low = self.order("beta", "smiths"), self.order("gamma")
        self.after("delta", "masons", [high])
        self.at_its_prompt()
        return high, low

    def test_a_place_is_not_kept_for_a_trade_named_no_new_order(self):
        high, low = self.rival()
        self.refused(low, "kept for %s" % high)
        self.at_its_prompt("smiths", ctx=95000)
        self.turn(NOW)
        self.assertEqual((self.told("smiths"), self.told()), ([], [[low]]))
        self.picked(low)

    def test_a_place_is_not_kept_for_a_trade_whose_session_is_down(self):
        high, low = self.rival()
        self.up.remove("smiths")
        self.turn(NOW)
        self.assertEqual(self.told(), [[low]])
        self.picked(low)

    def test_a_trade_s_first_order_still_takes_no_place_when_another_is_down(self):
        self.give(1)
        self.up.remove("smiths")
        self.order("alpha", "smiths")
        low = self.order("gamma")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [[low]])

    def test_registered_idle_past_its_threshold_a_report_waiting_it_is_told_of_nothing_new(self):
        self.give(8)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.lane("builders", ctx=95000)
        import theloop
        state = theloop.read_state(self.config())                  # registered idle before this order came
        state.setdefault("idle", {})["builders"] = NOW
        theloop.write_state(self.config(), state)
        oid = self.order("alpha")
        for k in (1, 2, 3):
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual([l for l in self.typed_to("builders") if oid in l], [])

    def test_the_ceiling_shown_is_the_watcher_s_while_it_turns_whatever_the_places(self):
        old = self.config()
        for mine, its, want in ((3, 8, 8), (None, 8, 8), (3, 0, 0)):
            old.board["extra_places_max"] = mine
            self.places._write_state(old, {"places": 0, "target": 0, "t": NOW, "max": its})
            self.assertEqual(self.places.lanes_view(old, now=NOW, follow=True)["max"], want, (mine, its))
        old.board["extra_places_max"] = 3
        self.places._write_state(old, {"places": 0, "target": 0, "t": NOW, "max": 8})
        self.assertEqual(self.places.lanes_view(old, now=NOW + 11 * MIN, follow=True)["max"], 3, "it stopped turning")
        self.assertEqual(self.places.lanes_view(old, now=NOW)["max"], 3, "factory status reads the file itself")

    def stood(self):
        st = {"places": 1, "target": 3, "short_since": NOW - 40 * MIN, "t": NOW, "max": 8,
              "fillable": {"n": 1, "seconds": 2400, "last": NOW, "orders": {"builders": [self.wo]}}}
        self.places._write_state(self.config(), st)

    def test_a_watcher_that_stopped_leaves_no_count_no_next_place_and_no_red_item(self):
        self.stood()
        line = self.places.status_line(self.config(), now=NOW)
        self.assertIn("could fill, 40 minutes", line)
        self.assertIn("more to come", line)
        self.assertTrue(self.places.unfilled(self.config(), now=NOW))
        line = self.places.status_line(self.config(), now=NOW + 11 * MIN)
        self.assertNotIn("could fill", line)
        self.assertNotIn("more to come", line)
        self.assertFalse(self.places.unfilled(self.config(), now=NOW + 11 * MIN))

    def test_a_step_that_raised_leaves_none_either(self):
        self.stood()
        self.places.close(self.config(), NOW)
        self.assertFalse(self.places.unfilled(self.config(), now=NOW))
        self.assertNotIn("could fill", self.places.status_line(self.config(), now=NOW))

    def test_with_no_box_to_read_and_its_subagents_running_nothing_is_sent_or_kept_as_unsent(self):
        import typist
        self.give(8)
        self.order("alpha")
        self.at_its_prompt()
        old = typist.box
        self.addCleanup(lambda: setattr(typist, "box", old))
        typist.box = lambda pane: None
        self.turn(NOW)
        self.assertEqual(self.typed_to("builders"), [])
        self.assertIsNone(typist.read_ledger(self.config(), "builders").get("unsent"))


class ReviewTwo(Fill):
    """Review 2 of v21.5: told of what its pick will take; told again after a stop; past the threshold it takes none."""
    def test_two_orders_of_another_trade_in_one_repository_hold_one_place(self):
        self.give(2)
        self.picked(self.order("alpha", "smiths"), "smiths")
        first, second = self.order("beta", "smiths"), self.order("beta", "smiths")     # one repository: one at a time
        for high in (first, second):
            self.after("delta", "masons", [high])
        low = self.order("gamma")
        self.at_its_prompt()
        self.at_its_prompt("smiths")
        self.turn(NOW)
        self.assertEqual((self.told("smiths"), self.told()), ([[first]], [[low]]))
        self.picked(low)
        self.picked(first, "smiths")

    def test_what_is_named_is_allowed_whichever_trade_picks_first_and_part_way(self):
        self.give(2)
        a, b, c = self.order("alpha", "smiths"), self.order("beta", "smiths"), self.order("beta", "smiths")
        for high in (a, b, c):
            self.after("delta", "masons", [high])
        low = self.order("gamma")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual((self.told("smiths"), self.told()), ([[a, b]], [[low]]))
        self.picked(a, "smiths")
        self.picked(low)
        self.picked(b, "smiths")

    def told_twice(self, between):
        self.give(8)
        oid = self.order("alpha")
        self.at_its_prompt()
        self.turn(NOW)
        between()
        self.assertEqual(self.told(), [[oid], [oid]])

    def test_told_again_after_a_halt_that_came_before_its_pick(self):
        import halt
        old = halt.last_resumed
        self.addCleanup(lambda: setattr(halt, "last_resumed", old))

        def resumed():
            halt.last_resumed = lambda config: NOW + MIN
            self.turn(NOW + 2 * MIN)
            self.turn(NOW + 4 * MIN)
        self.told_twice(resumed)

    def test_told_again_after_the_watcher_had_no_turn_for_a_while(self):
        def later():                                               # a shut gate: the watcher runs no pass at all
            for k in (60, 62, 64):
                self.places._write_state(self.config(), {"places": 8, "t": NOW + k * MIN})
                self.turn(NOW + k * MIN)
        self.told_twice(later)

    def past(self):
        """builders past its threshold with an order in work, its subagents running, and one it could pick."""
        self.give(8)
        oid = self.order("alpha")
        self.at_its_prompt(ctx=95000)
        self.turn(NOW)
        self.assertEqual(self.told(), [])
        return oid

    def test_past_its_threshold_a_pick_is_refused_until_a_new_session(self):
        import typist
        import watched
        oid = self.past()
        self.refused(oid, "past its threshold")
        stamps = watched.box_env(self.config())["FAKE_TMUX_STAMPS"]
        os.makedirs(stamps, exist_ok=True)
        path = os.path.join(stamps, "builders.session-started")
        with open(path, "w"):
            pass
        os.utime(path, (NOW + MIN, NOW + MIN))
        self.assertTrue(typist.new_session(self.config(), "builders", NOW, 0))
        self.picked(oid)

    def test_a_new_session_past_the_threshold_again_is_refused_again(self):
        """Review 25: the refusal ran from the first time, so a session begun since lifted it for good."""
        import board
        import theloop
        import watched
        oid = self.past()
        stamps = watched.box_env(self.config())["FAKE_TMUX_STAMPS"]
        os.makedirs(stamps, exist_ok=True)
        path = os.path.join(stamps, "builders.session-started")
        with open(path, "w"):
            pass
        os.utime(path, (NOW + MIN, NOW + MIN))
        for last, refused in ((NOW - MIN, False), (NOW + 90, True)):     # the lane as the old session left it; the new one's
            self.lane("builders", state="working", ctx=95000, own="idle", subs=2, last_call=last)
            self.turn(NOW + 2 * MIN)
            why = theloop.several_refused(self.config(), board.load(self.config().vault_dir), "builders", oid)
            self.assertEqual("past its threshold" in (why or ""), refused, why)

    def test_with_the_setting_off_it_is_v21_s_named_nothing_not_refused_and_cleared_at_its_turn_s_end(self):
        self.set_board("extra_places_max = 8\nfinish_before_clear = false\n")
        oid = self.past()
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.typed_to("builders"), [])
        self.picked(oid)
        self.lane("builders", ctx=95000)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.typed_to("builders")[0], "/clear")

    def test_health_drops_the_two_items_once_the_watcher_stops(self):
        import floor
        config = self.config()
        self.places._write_state(config, {"places": 1, "t": NOW, "max": 8})
        floor.find(config, "places", "1 place a trade could fill", NOW, cause={"kind": "unfilled"})
        floor.find(config, "builders", "told and none picked", NOW, cause={"kind": "not taken", "agent": "builders"})
        floor.find(config, "factory.toml", "another", NOW, cause={"kind": "config"})

        def kinds(now):
            return sorted(f["kind"] for f in floor.health(config, now)["findings"])
        self.assertEqual(kinds(NOW + MIN), ["config", "not taken", "unfilled"])
        self.assertEqual(kinds(NOW + 11 * MIN), ["config"])


class ReviewThree(Fill):
    """Review 3 of v21.5: the same rules where a clear is late, a session has died, or a part of the kit is off."""
    def test_past_its_threshold_a_clear_still_owed_holds_its_pick_back(self):
        self.give(8)
        self.at_its_prompt(ctx=95000)
        self.turn(NOW)
        self.lane("builders", state="working", ctx=95000, own="working")       # mid-turn: its last order ends
        self.b("stuck", self.wo, "--where", "the build", "--why", "it cannot be done as written")
        oid = self.order("alpha")
        self.turn(NOW + 2 * MIN)
        self.refused(oid, "past its threshold")
        self.lane("builders", ctx=95000)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.typed_to("builders")[0], "/clear")

    def test_a_trade_whose_clears_do_not_take_is_not_held_for_one(self):
        import theloop
        self.give(8)
        state = theloop.read_state(self.config())
        state["clear_failed"] = ["builders"]
        state["clear_failed_at"] = {"builders": {"at": NOW, "ctx": 95000, "session": None}}
        theloop.write_state(self.config(), state)
        oid = self.order("alpha")
        self.at_its_prompt(ctx=95000)
        self.turn(NOW)
        self.assertEqual(self.told(), [[oid]])
        self.picked(oid)

    def test_a_short_shut_of_the_gate_is_told_after(self):
        self.give(8)
        oid = self.order("alpha")
        self.at_its_prompt()
        self.turn(NOW)
        self.gate = True
        self.turn(NOW + 2 * MIN)
        self.gate = False
        self.turn(NOW + 4 * MIN)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(self.told(), [[oid], [oid]])

    def test_an_idle_trade_that_died_after_it_was_told_holds_no_place(self):
        self.give(1)
        for r in ("alpha", "beta"):
            self.after("delta", "masons", [self.order(r, "smiths")])
        self.turn(NOW - 2 * MIN)
        import theloop
        state = theloop.read_state(self.config())
        state.setdefault("idle", {})["smiths"] = NOW
        theloop.write_state(self.config(), state)
        self.turn(NOW)
        self.assertEqual(len(self.told("smiths")), 1, self.typed_to("smiths"))
        self.up.remove("smiths")
        low = self.order("gamma")
        self.at_its_prompt()
        for k in (1, 2, 3):                                        # started with its list, and down again
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.told(), [[low]])

    def test_two_trades_cleared_in_one_pass_share_the_places(self):
        import theloop
        self.give(2)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.confirmed(self.wo)
        for stem in ("builders", "smiths"):
            for r in ("alpha", "beta", "gamma"):
                self.order(r, stem)
        state = theloop.read_state(self.config())
        state.update(aside=["builders", "smiths"], finishing={"builders": NOW, "smiths": NOW})
        theloop.write_state(self.config(), state)
        named = [theloop.start_offer(self.config(), stem, NOW) for stem in ("builders", "smiths")]
        self.assertLessEqual(sum(max(0, len(n) - 1) for n in named), 2, named)
        self.assertTrue(any(named))

    def test_with_the_floor_off_the_red_item_still_goes(self):
        import floor
        with open(self.toml, "a") as h:
            h.write("\n[floor]\nenabled = false\n")
        config = self.config()
        self.assertFalse(config.floor["enabled"])
        floor.find(config, "places", "1 place a trade could fill", NOW, cause={"kind": "unfilled"})
        self.turn(NOW)
        self.assertEqual(self.findings("unfilled"), [])


class ReviewFour(Fill):
    """Review 4 of v21.5: a reading that goes missing, a line that did not go in, and places that fill each pass."""
    def test_a_context_not_read_for_a_pass_keeps_a_trade_past_its_threshold_so(self):
        self.give(8)
        oid = self.order("alpha")
        self.at_its_prompt(ctx=95000)
        self.turn(NOW)
        self.at_its_prompt(ctx=None)                               # the monitor restarted
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.told(), [])
        self.refused(oid, "past its threshold")
        self.at_its_prompt(ctx=20000)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told(), [[oid]])

    def test_a_trade_whose_idle_line_did_not_go_in_is_not_typed_to_again_that_pass(self):
        import theloop
        import typist
        self.give(8)
        self.turn(NOW - 2 * MIN)
        self.idle("smiths")
        self.turn(NOW)
        self.order("alpha", "smiths")
        old, tries = typist.send, []
        self.addCleanup(lambda: setattr(typist, "send", old))

        def waits(config, stem, text, *a, **k):
            tries.append((stem, text))
            return typist.WAITS, "its last line went in now: this one waits for the next pass"
        typist.send = waits
        self.assertIn("smiths", theloop.read_state(self.config()).get("idle") or {})
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len([t for s, t in tries if s == "smiths"]), 1, tries)

    def test_places_filled_within_a_pass_are_not_places_that_stood(self):
        old = self.places.fill
        self.addCleanup(lambda: setattr(self.places, "fill", old))
        config, st = self.config(), {}

        def minutes(k, orders):
            self.places.fill = lambda *a, **kw: {"smiths": orders}
            now = NOW + 2 * k * MIN
            self.places._fillable(config, st, 8, now)
            st["t"] = now
            return self.places.fillable(st, now)
        for k in range(20):                                        # each turn a new place opens, and is filled
            self.assertEqual(minutes(k, ["order-%d" % k]), (1, 0))
        for k in range(20, 24):                                    # one stands, others come and go
            self.assertEqual(minutes(k, ["order-19", "order-%d" % k]), (2, 2 * (k - 19)))


class ReviewFive(Fill):
    """Review 5 of v21.5: a clock starts again when something was picked, not when the orders named change."""
    def test_an_order_put_behind_a_higher_one_does_not_start_the_places_clock_again(self):
        old = self.places.fill
        self.addCleanup(lambda: setattr(self.places, "fill", old))
        a, b = self.order("alpha", "smiths"), self.order("beta", "smiths")
        config, st = self.config(), {}

        def minutes(k, orders):
            self.places.fill = lambda *x, **kw: {"smiths": orders} if orders else {}
            now = NOW + 2 * k * MIN
            self.places._fillable(config, st, 8, now)
            st["t"] = now
            return self.places.fillable(st, now)[1]
        self.assertEqual([minutes(0, [a]), minutes(1, [a]), minutes(2, [b]), minutes(3, [b])], [0, 2, 4, 6])
        self.board.pick(self.vault, b, "smiths", NOW)
        self.assertEqual(minutes(4, [a]), 0, "one was picked")
        self.assertEqual([minutes(5, []), minutes(6, [a])], [0, 0], "none could be filled in between")

    def test_told_of_a_new_set_each_pass_and_picking_none_is_still_named(self):
        self.give(8)
        for r in ("eps", "zeta", "eta", "theta", "iota"):
            self.repo(r)
        for k, r in enumerate(("alpha", "beta", "gamma", "delta", "eps", "zeta", "eta", "theta", "iota")):
            if k < 8:
                self.order(r)
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
            self.places._write_state(self.config(), dict(self.places.read_state(self.config()), t=NOW + 2 * k * MIN))
        self.assertGreater(len(self.told()), 5)
        self.assertEqual(len(self.findings("not taken")), 1)
        self.order("iota")                                        # a new one more: told, and still named
        self.turn(NOW + 18 * MIN)
        self.assertEqual(len(self.findings("not taken")), 1)


class ReviewSix(Fill):
    """Review 6 of v21.5: a trade that cannot be told now keeps nothing from one that can; an order ended between two
    passes ends its session too."""
    def test_places_offered_to_a_trade_in_housekeeping_are_told_to_the_next(self):
        import housekeep
        self.give(2)
        for r in ("alpha", "beta", "gamma"):
            self.after("delta", "masons", [self.order(r, "smiths")])
        two = [self.order("alpha"), self.order("beta")]
        self.at_its_prompt()
        old = housekeep.open_run
        self.addCleanup(lambda: setattr(housekeep, "open_run", old))
        housekeep.open_run = lambda config, stem: ("alpha", {}) if stem == "smiths" else None
        self.turn(NOW)
        self.assertEqual((self.told("smiths"), self.told()), ([], [two]))
        for oid in two:
            self.picked(oid)

    def test_an_order_picked_and_ended_between_two_passes_clears_its_session(self):
        self.give(8)
        self.turn(NOW - 2 * MIN)
        oid = self.order("alpha", "smiths")
        self.picked(oid, "smiths")
        r = self.run_board("stuck", oid, "--where", "the build", "--why", "it cannot be done as written", where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.order("beta", "smiths")
        self.lane("smiths", ctx=95000)
        self.turn(NOW)
        self.assertEqual(self.typed_to("smiths")[0], "/clear")

    def test_past_its_threshold_an_answer_asked_of_it_is_still_told(self):
        import theloop
        self.give(8)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.lane("builders", ctx=95000)
        self.turn(NOW + MIN)
        state = theloop.read_state(self.config())
        state.setdefault("idle", {})["builders"] = NOW + MIN
        theloop.write_state(self.config(), state)
        oid = self.order("alpha", kind="gap")
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(len([l for l in self.typed_to("builders") if oid in l]), 1, self.typed_to("builders"))


class ReviewSeven(Fill):
    """Review 7 of v21.5: what a pass has just told stands, for the next pass and for Health."""
    def three(self, stem="builders"):
        return [self.order(r, stem) for r in ("alpha", "beta", "gamma")]

    def test_told_at_its_clear_on_the_first_pass_after_a_stop_is_kept(self):
        import theloop
        self.give(3)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        self.confirmed(self.wo)
        three = self.three()
        self.places._write_state(self.config(), {"places": 3, "t": NOW + 40 * MIN})
        self.turn(NOW + 40 * MIN)                                  # no turn for a while, then cleared and told at once
        self.assertIn("Your session is clear", self.typed_to("builders")[-1])
        self.assertTrue(set(three) <= set(theloop.read_state(self.config())["places_told"]["builders"]["orders"]))
        self.turn(NOW + 42 * MIN)
        self.assertEqual(len(self.told()), 1)

    def test_part_way_through_its_picks_a_trade_keeps_its_places(self):
        self.give(2)
        three = self.three("smiths")
        self.turn(NOW)
        self.assertEqual(self.told("smiths"), [three])
        self.picked(three[0], "smiths")
        self.lane("smiths", state="working", ctx=20000, own="working")         # handing it over
        self.turn(NOW + 2 * MIN)
        self.order("delta")
        self.at_its_prompt()
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told(), [])
        for oid in three[1:]:
            self.picked(oid, "smiths")

    def test_an_idle_trade_cleared_and_told_in_one_pass_is_told_once(self):
        import theloop
        self.sessions = True
        self.give(3)
        self.lane("smiths", ctx=20000, session="s-old", session_t0=NOW - 60 * MIN)
        self.turn(NOW - 2 * MIN)
        self.idle("smiths")
        three = self.three("smiths")
        self.turn(NOW)
        self.assertEqual(self.typed_to("smiths")[0], "/clear")
        self.lane("smiths", ctx=9000, session="s-new", session_t0=NOW + 1)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.told("smiths"), [three], self.typed_to("smiths"))
        self.assertEqual(theloop.read_state(self.config())["places_told"]["smiths"]["session"], "s-new")

    def test_a_trade_told_by_the_new_line_is_no_trade_not_told(self):
        import theloop
        self.give(3)
        self.turn(NOW)
        state = theloop.read_state(self.config())
        state.setdefault("ended", {})["smiths"] = {"order": self.wo, "since": NOW}
        theloop.write_state(self.config(), state)
        self.three("smiths")
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.told("smiths")), 1)
        self.assertNotIn("smiths", theloop.read_state(self.config()).get("ended") or {})


class ReviewEight(Fill):
    """Review 8 of v21.5: one line a pass, whoever typed it; only a pick is an answer."""
    def test_a_stopped_trade_told_its_endings_is_told_its_places_at_the_next_pass(self):
        self.give(3)
        for k in range(5):                                         # stopped, its order picked: eight minutes
            self.lane("builders", state="idle", ctx=20000)
            self.turn(NOW + 2 * k * MIN)
        self.order("alpha")
        for k in (5, 6):                                           # ten: its endings fall due as a place opens for it
            before = len(self.typed_to("builders"))
            self.lane("builders", state="idle", ctx=20000)
            self.places._write_state(self.config(), {"places": 3, "t": NOW + 2 * k * MIN})
            self.turn(NOW + 2 * k * MIN)
            self.assertLessEqual(len(self.typed_to("builders")) - before, 1, self.typed_to("builders")[before:])
        self.assertEqual(len([l for l in self.typed_to("builders") if "in the background, and end your turn" not in l]), 1)
        self.assertEqual(len(self.told()), 1)

    def test_an_order_withdrawn_is_no_pick_and_the_clocks_run_on(self):
        self.give(8)
        first, other = self.order("alpha"), self.order("beta")
        for k in range(8):                                         # 14 minutes, none picked
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
            self.places._write_state(self.config(), dict(self.places.read_state(self.config()), t=NOW + 2 * k * MIN))
        self.assertEqual(self.findings("not taken"), [])
        self.board.withdraw(self.vault, first, self.order("alpha"), "planner", NOW + 14 * MIN)
        for k in (8, 9):
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(len(self.findings("not taken")), 1)
        self.assertIn(other, self.findings("not taken")[0])

    def test_an_order_withdrawn_does_not_start_the_measure_again(self):
        self.give(8)
        first = self.order("alpha")
        config, load = self.config(), lambda: self.board.load(self.vault)
        st = {"t": NOW}
        for k in range(8):
            self.places._fillable(config, st, 8, NOW + 2 * k * MIN, load())
        self.board.withdraw(self.vault, first, self.order("alpha"), "planner", NOW + 14 * MIN)
        self.places._fillable(config, st, 8, NOW + 16 * MIN, load())
        self.assertEqual(st["fillable"]["trades"]["builders"], 16 * MIN)


class ReviewNine(Fill):
    """Review 9 of v21.5: a trade that takes nothing holds nothing back; a ceiling taken away under orders in work."""
    def test_a_trade_named_as_picking_none_holds_no_place_from_another(self):
        self.give(2)
        for r in ("alpha", "beta", "gamma"):
            self.order(r, "smiths")
        mine = self.order("delta")
        for k in range(12):
            self.at_its_prompt()
            self.places._write_state(self.config(), {"places": 2, "t": NOW + 2 * k * MIN})
            self.turn(NOW + 2 * k * MIN)
            if k == 6:
                self.assertEqual(self.told(), [])                  # smiths may still pick
        self.assertEqual(len(self.findings("not taken")), 1)
        self.assertEqual(self.told(), [[mine]])
        self.assertEqual(len(self.told("smiths")), 1)

    def test_a_trade_whose_line_does_not_go_in_holds_no_place_from_another(self):
        import typist
        self.give(2)
        for r in ("alpha", "beta", "gamma"):
            self.order(r, "smiths")
        mine, old = self.order("delta"), typist.send
        self.addCleanup(lambda: setattr(typist, "send", old))

        def not_smiths(config, stem, text, *a, **k):
            return (typist.WAITS, "someone's text is in its box") if stem == "smiths" else old(config, stem, text, *a, **k)
        typist.send = not_smiths
        for k in range(3):
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.told(), [[mine]])

    def test_an_idle_trade_that_cannot_be_told_holds_no_place_from_another(self):
        self.give(2)
        self.turn(NOW - 2 * MIN)
        self.lane("smiths", state="working", ctx=20000, own="working")
        self.idle("smiths")                                        # its turn still runs: its clear is owed
        for r in ("alpha", "beta", "gamma"):
            self.order(r, "smiths")
        mine = self.order("delta")
        for k in range(2):
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.typed_to("smiths"), [])
        self.assertEqual(self.told(), [[mine]])

    def test_a_ceiling_taken_away_leaves_the_orders_in_work_followed(self):
        import theloop
        self.give(3)
        second = self.order("alpha")
        self.picked(second)
        self.turn(NOW)
        self.set_board("")
        line = theloop.start_line(self.config(), "builders", NOW)
        self.assertIn(second, line)
        self.b("stuck", self.wo, "--where", "the build", "--why", "it cannot be done as written")
        self.lane("builders", ctx=20000)
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"))
        self.assertIn(second, theloop.read_state(self.config())["several"]["builders"])
        r = self.run_board("stuck", second, "--where", "the build", "--why", "it cannot be done as written", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 4 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))


class ReviewTen(Fill):
    """Review 10 of v21.5: no ceiling, as v20.6, a report still waiting or not; orders given under one, to their end."""
    def reported_past_its_wait(self):
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        for k in range(18):
            self.lane("builders", ctx=20000)
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 1)
        return NOW + 36 * MIN

    def test_with_no_ceiling_an_ending_clears_while_an_older_report_waits(self):
        import theloop
        self.set_board("")
        self.turn(NOW - 2 * MIN)
        t = self.reported_past_its_wait()
        second = self.order("alpha")
        self.picked(second)
        self.turn(t)
        self.b("stuck", second, "--where", "the build", "--why", "it cannot be done as written")
        self.turn(t + 2 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 2)
        self.assertEqual(theloop.read_state(self.config()).get("finishing") or {}, {})

    def test_a_ceiling_taken_away_an_ending_clears_while_an_older_report_waits(self):
        """Review 32: as with no ceiling all along: the report its session was cleared for holds nothing back."""
        self.give(3)
        self.turn(NOW - 2 * MIN)
        t = self.reported_past_its_wait()
        second = self.order("alpha")
        self.picked(second)
        self.turn(t)
        self.set_board("")
        self.b("stuck", second, "--where", "the build", "--why", "it cannot be done as written")
        for k in (1, 2):
            self.lane("builders", ctx=20000)
            self.turn(t + 2 * k * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 2)

    def test_with_no_ceiling_two_reports_waiting_change_no_start_line(self):
        import theloop
        self.set_board("")
        self.turn(NOW - 2 * MIN)
        t = self.reported_past_its_wait()
        second = self.order("alpha")
        self.picked(second)
        self.turn(t)
        self.b("done", second, "--commit", "abc1235", "--test", "alpha-t1-r1=test_one")
        self.assertEqual(theloop.start_line(self.config(), "builders", t), theloop.START_LINE % ("builders", "builders"))

    def test_a_ceiling_taken_away_gives_no_new_order_until_those_in_work_end(self):
        import theloop
        self.give(3)
        self.turn(NOW)
        self.set_board("")
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + 2 * MIN)
        self.assertIn(self.wo, theloop.pick_refused(self.config(), "builders", self.order("alpha"), NOW + 2 * MIN) or "")


class ReviewEleven(Fill):
    """Review 11 of v21.5: no trade left between a report's wait and its threshold; a line that never goes in."""
    def test_past_its_threshold_with_only_a_report_waited_out_it_is_cleared(self):
        self.give(3)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        for k in range(18):
            self.lane("builders", ctx=20000)
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 1)
        second = self.order("alpha")
        self.picked(second)
        self.lane("builders", ctx=95000)
        self.turn(NOW + 36 * MIN)
        self.b("stuck", second, "--where", "the build", "--why", "it cannot be done as written")
        self.turn(NOW + 38 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 2)

    def test_an_idle_trade_whose_line_does_not_go_in_holds_no_place_from_another(self):
        import typist
        self.give(2)
        self.turn(NOW - 4 * MIN)
        self.idle("smiths")
        self.turn(NOW - 2 * MIN)
        for r in ("alpha", "beta", "gamma"):
            self.order(r, "smiths")
        mine, old = self.order("delta"), typist.send
        self.addCleanup(lambda: setattr(typist, "send", old))

        def not_smiths(config, stem, text, *a, **k):
            return (typist.WAITS, "someone's text is in its box") if stem == "smiths" else old(config, stem, text, *a, **k)
        typist.send = not_smiths
        for k in range(3):
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(self.told(), [[mine]])


class ReviewTwelve(Fill):
    """Review 12 of v21.5: one place is told to one trade a pass."""
    def test_a_line_that_goes_in_again_is_not_told_the_place_another_is_told(self):
        import typist
        self.give(1)
        self.picked(self.order("alpha", "smiths"), "smiths")
        theirs, mine, old, busy = self.order("beta", "smiths"), self.order("gamma"), typist.send, ["smiths"]
        self.addCleanup(lambda: setattr(typist, "send", old))

        def some(config, stem, text, *a, **k):
            return (typist.WAITS, "someone's text is in its box") if stem in busy else old(config, stem, text, *a, **k)
        typist.send = some
        for k in range(3):
            self.at_its_prompt("smiths")
            self.at_its_prompt()
            self.turn(NOW + 2 * k * MIN)
            busy.clear()                                           # its box is free from the second pass on
        self.assertEqual(len(self.told("smiths") + self.told()), 1, (theirs, mine))


class ReviewThirteen(Fill):
    """Review 13 of v21.5: what is offered holds whoever picks first; a trade named stays named; K2 with an order gone."""
    def test_every_order_offered_may_be_picked_whoever_picks_first(self):
        import itertools
        self.give(2)
        for name in ("one", "two", "three", "four"):
            self.repo(name)
        a, b = self.order("alpha"), self.order("beta")
        c, d = self.order("gamma", "smiths"), self.order("delta", "smiths")
        for repo, before in (("one", a), ("two", a), ("three", c), ("four", d)):
            self.after(repo, "masons", [before])
        config, rec = self.config(), self.board.load(self.vault)
        got = self.places.fill(config, rec, NOW, 2)
        self.assertEqual(got["builders"][0], a, got)
        self.assertEqual(got["smiths"][0], c, got)
        named = [(s, i) for s, ids in got.items() for i in ids]
        self.assertEqual(len(named), 3, got)                       # smiths' own first place, and the two extra
        for way in itertools.permutations(named):
            if any([i for s, i in way if s == t] != ids for t, ids in got.items()):
                continue                                           # each trade picks its own in the order named
            now = rec
            for stem, oid in way:
                self.assertIsNone(self.places.refusal(config, now, stem, oid, 2, NOW, ()), (way, oid))
                now = self.places.with_picked(now, [oid])

    def test_a_trade_named_stays_named_while_another_is_offered_its_place(self):
        import theloop
        self.give(1)
        self.picked(self.order("alpha", "smiths"), "smiths")
        first, second = self.order("beta", "smiths"), self.order("gamma")
        for k in range(14):
            self.at_its_prompt("smiths")
            self.at_its_prompt()
            self.places._write_state(self.config(), {"places": 1, "t": NOW + 2 * k * MIN})
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual((self.told("smiths"), self.told()), ([[first]], [[second]]))
        self.assertTrue(theloop.read_state(self.config())["places_told"]["smiths"]["named"])
        self.assertEqual(len([w for w in self.findings("not taken") if w.startswith("smiths")]), 1)

    def test_past_its_threshold_a_trade_whose_last_order_was_withdrawn_is_cleared(self):
        self.give(3)
        self.at_its_prompt(ctx=95000, subs=0)
        self.turn(NOW)
        other = self.board.add_order(self.vault, "clock-t2", "builders", NOW, who="planner")
        rec = self.board.load(self.vault)
        path = os.path.join(self.vault, "Board", "record", "orders", self.wo + ".json")
        import json
        with open(path) as h:
            o = json.load(h)
        with open(path, "w") as h:
            json.dump(dict(o, status="withdrawn", replaced_by=other), h)
        self.lane("builders", ctx=95000)
        self.turn(NOW + 2 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))


class ReviewFourteen(Fill):
    """Review 14 of v21.5: a place gone is no trade's refusal; a watcher that turns seldom; v21's rule whole."""
    def test_a_trade_named_is_named_no_more_once_its_place_is_gone_and_told_again_when_it_is_back(self):
        self.give(1)
        oid = self.order("alpha")
        for k in range(12):
            n = 0 if k in (9, 10) else 1                           # named at 16 minutes; at 18 and 20 there is no place
            self.places._write_state(self.config(), {"places": n, "t": NOW + 2 * k * MIN})
            step, self.places.step = self.places.step, lambda *a, **kw: []
            try:
                self.at_its_prompt()
                self.turn(NOW + 2 * k * MIN)
            finally:
                self.places.step = step
            if k == 8:
                self.assertEqual(len(self.findings("not taken")), 1)
            if k == 10:
                self.assertEqual(self.findings("not taken"), [])
        self.assertEqual(self.told(), [[oid], [oid]])

    def test_a_watcher_turning_every_quarter_hour_tells_once_and_counts(self):
        self.addCleanup(setattr, self.places, "GAP", self.places.GAP)
        self.fleetwatch.turns_every(900)
        self.give(8)
        oid = self.order("alpha")
        for k in range(4):
            self.places._write_state(self.config(), {"places": 8, "t": NOW + 15 * k * MIN})
            self.at_its_prompt()
            self.turn(NOW + 15 * k * MIN)
        self.assertEqual(self.told(), [[oid]])
        self.assertEqual(len(self.findings("not taken")), 1)

    def test_the_places_of_a_watcher_that_turns_seldom_stand_between_its_turns(self):
        """Review 15: read by the pick, Health and Lanes, each a process of its own."""
        self.real_step(self.config(), NOW)
        st = self.places.read_state(self.config())
        self.assertFalse(self.places.turning(st, NOW + 14 * MIN), "at its own two minutes, a watcher that stopped")
        gap = self.places.GAP
        self.addCleanup(setattr, self.places, "GAP", gap)
        self.fleetwatch.turns_every(900)
        self.real_step(self.config(), NOW)
        self.places.GAP = gap                                      # another process
        st = self.places.read_state(self.config())
        self.assertTrue(self.places.turning(st, NOW + 14 * MIN))
        self.assertFalse(self.places.turning(st, NOW + 31 * MIN))
        self.real_step(self.config(), NOW + 32 * MIN)            # started again at two minutes
        self.assertFalse(self.places.turning(self.places.read_state(self.config()), NOW + 46 * MIN))

    def test_with_v21_s_rule_a_pick_mid_turn_past_the_threshold_is_not_refused(self):
        self.set_board("extra_places_max = 8\nfinish_before_clear = false\n")
        self.give(3)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        for k in range(18):
            self.lane("builders", ctx=20000)
            self.turn(NOW + 2 * k * MIN)
        second = self.order("alpha")
        self.lane("builders", state="working", ctx=95000, own="working")
        self.turn(NOW + 36 * MIN)
        self.places._write_state(self.config(), {"places": 3, "t": max(NOW, time.time())})
        self.picked(second)


class APromptAtTheEnter(unittest.TestCase):
    """Review 16 of v21.5: a line may be typed while background subagents run, and one of them may ask a permission
    between the text and its Enter: an Enter into that prompt would answer it."""
    BOX = "%s\n❯ %%s\n%s\n" % ("─" * 60, "─" * 60)
    PROMPT = "Bash command\n  rm -r build\nDo you want to proceed?\n❯ 1. Yes\n  2. No\n"

    def typed(self, prompt, **more):
        import typist
        keys, box = [], self.BOX
        old = (typist.capture, typist._keys, typist.wait, typist.typing)
        self.addCleanup(lambda: [setattr(typist, n, f) for n, f in zip(("capture", "_keys", "wait", "typing"), old)])

        def capture(tmux, target):
            if keys and keys[-1] != ["Enter"]:
                return self.PROMPT if prompt else box % keys[-1][-1]
            return box % ""
        typist.capture, typist.wait, typist.typing = capture, lambda s: None, lambda *a: False
        typist._keys = lambda tmux, target, args: keys.append(args)
        return typist, typist.line("tmux", "x:", "x", "pick it now", **more), keys

    def test_no_enter_is_pressed_once_the_box_is_gone(self):
        typist, got, keys = self.typed(True)
        self.assertEqual(keys, [["-l", "pick it now"]])
        self.assertEqual(got[0], typist.UNREAD)
        self.assertIn("out of sight", got[1])

    def test_a_box_gone_after_its_enter_is_not_said_to_have_had_none(self):
        import typist
        keys, box = [], self.BOX
        for name, stand in (("capture", lambda *a: self.PROMPT if ["Enter"] in keys else box % (keys[-1][-1] if keys else "")),
                            ("_keys", lambda t, g, args: keys.append(args)), ("wait", lambda s: None),
                            ("typing", lambda *a: False)):
            self.addCleanup(setattr, typist, name, getattr(typist, name))
            setattr(typist, name, stand)
        got = typist.line("tmux", "x:", "x", "pick it now")
        self.assertEqual((got[0], ["Enter"] in keys), (typist.UNREAD, True))
        self.assertNotEqual(got[1], typist.OUT_OF_SIGHT)

    def test_no_word_is_typed_when_the_prompt_came_first(self):
        """Review 17: a digit of the line would choose an answer too, so the box is read again just before it."""
        import typist
        keys, seen, box = [], [], self.BOX % ""
        for name, stand in (("capture", lambda *a: seen.append(1) or (box if len(seen) == 1 else self.PROMPT)),
                            ("_keys", lambda t, g, args: keys.append(args)), ("wait", lambda s: None),
                            ("typing", lambda *a: False)):
            self.addCleanup(setattr, typist, name, getattr(typist, name))
            setattr(typist, name, stand)
        self.assertEqual(typist.line("tmux", "x:", "x", "pick 1 now")[0], typist.UNREAD)
        self.assertEqual(keys, [])

    def test_with_the_box_there_it_goes_in(self):
        typist, got, keys = self.typed(False)
        self.assertEqual((got[0], keys), (typist.SUBMITTED, [["-l", "pick it now"], ["Enter"]]))

    def test_the_owner_s_own_stop_is_typed_whatever_is_drawn(self):
        _, _, keys = self.typed(True, blind=True)
        self.assertIn(["Enter"], keys)


class ReviewSeventeen(Fill):
    """Review 17 of v21.5: a line left with no Enter is known for the kit's; the gate shut in a watch of one turn."""
    def test_a_line_typed_and_given_no_enter_is_in_the_ledger_as_the_kit_s(self):
        import typist
        self.turn(NOW)
        self.addCleanup(setattr, typist, "line", typist.line)
        self.addCleanup(setattr, typist, "running", typist.running)
        typist.line, typist.running = lambda *a, **k: (typist.UNREAD, typist.OUT_OF_SIGHT), lambda s: True
        text = "an order is held; another is free: take it up"
        typist.send(self.config(), "builders", text, now=NOW)
        led = typist.unsent(self.config(), "builders")
        self.assertEqual((led["hash"], led["pasted"]), (typist.digest(text), False), "a paste there may be the owner's")

    def test_one_turn_under_a_shut_gate_takes_the_offer_back(self):
        import theloop
        self.give(3)
        self.order("alpha")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertIn("builders", theloop.read_state(self.config())["places_told"])
        F, config = self.fleetwatch, self.config()
        import fleetlib
        lib = type("L", (), {"config": staticmethod(lambda: config), "letter_date": staticmethod(fleetlib.letter_date)})
        for name, stand in (("lib", lambda: lib), ("gate_is_shut", lambda *a: True), ("shut_letter", lambda *a: None),
                            ("monitor_pass", lambda *a: []), ("repair_pass", lambda *a: [])):
            self.addCleanup(setattr, F, name, getattr(F, name))
            setattr(F, name, stand)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            F.main(["--once"])
        self.assertEqual(theloop.read_state(self.config()).get("places_told") or {}, {})


class ReviewEighteen(Fill):
    """Review 18 of v21.5: with the score off the list's top and the pick's first may differ: the pick's is told."""
    board_set = "extra_places_max = 3\nscore = false\n"

    def first_named(self):
        """The order each such line names first: with the score off it has no score in words after it."""
        return [l.split(" ")[0] for l in self.typed_to("smiths") if "in the background, and end your turn" in l]

    def two(self):
        """A new tests order at the top of the list by its number, and a confirmed one's code order, which v21 picks first."""
        self.give(0)
        a, b = self.order("alpha", "smiths", kind="tests"), self.order("beta", "smiths", kind="code")
        import theloop
        self.assertEqual(theloop.work_on_list(self.config(), self.board.load(self.vault), "smiths")[0]["id"], a)
        return a, b

    def test_at_its_prompt_a_trade_is_told_the_one_its_pick_allows(self):
        _, b = self.two()
        self.at_its_prompt("smiths")
        self.turn(NOW)
        self.assertEqual(self.first_named(), [b])

    def test_idle_it_is_told_the_same(self):
        self.turn(NOW - 2 * MIN)
        self.idle("smiths")
        self.turn(NOW - MIN)
        _, b = self.two()
        self.turn(NOW)
        self.assertEqual(self.first_named(), [b])


class ReviewNineteen(Fill):
    """Review 19 of v21.5: a pick made while the pass that told of it still runs goes by what that pass went by."""
    def test_a_pick_right_after_the_line_goes_by_the_trades_set_aside_this_pass(self):
        import typist
        self.give(1)
        self.picked(self.order("alpha", "smiths"), "smiths")
        higher, mine = self.order("beta", "smiths"), self.order("gamma")
        self.after("delta", "masons", [higher])
        self.at_its_prompt("smiths")
        self.lane("builders", state="working", ctx=20000, own="working")
        self.turn(NOW)
        self.lane("smiths", state="working", ctx=95000, own="working", subs=2)       # past its threshold from this pass on
        self.at_its_prompt()
        old, got = typist.send, []
        self.addCleanup(setattr, typist, "send", old)

        def send(config, stem, text, *a, **k):
            said = old(config, stem, text, *a, **k)
            if stem == "builders" and mine in text:
                self.places._write_state(self.config(), {"places": 1, "t": max(NOW, time.time())})
                got.append(self.pick(mine, "builders"))
            return said
        typist.send = send
        self.turn(NOW + 2 * MIN)
        self.assertEqual([r.returncode for r in got], [0], [r.stderr for r in got])


class ReviewTwenty(Fill):
    """Review 20 of v21.5: a halt or a shut gate shorter than GAP is no time a place stood."""
    def stood(self, now):
        config = self.config()
        st = self.places.read_state(config)
        st.update(places=8, t=now)
        self.places._fillable(config, st, 8, now, self.board.load(self.vault))
        self.places._write_state(config, st)
        return st["fillable"]["seconds"]

    def test_a_short_halt_is_not_counted(self):
        import halt
        self.give(8)
        self.order("alpha")
        self.stood(NOW)
        self.assertEqual(self.stood(NOW + 2 * MIN), 2 * MIN)
        self.addCleanup(setattr, halt, "elapsed", halt.elapsed)
        halt.elapsed = lambda config, since, now: max(0, now - since - 7 * MIN)      # seven of the next nine minutes
        self.assertEqual(self.stood(NOW + 11 * MIN), 4 * MIN)

    def test_a_short_shut_gate_is_not_counted(self):
        self.give(8)
        self.order("alpha")
        self.stood(NOW)
        self.assertEqual(self.stood(NOW + 2 * MIN), 2 * MIN)
        self.fleetwatch.offers_back(self.config(), NOW + 4 * MIN)               # the gate shut at the next turn
        self.assertEqual(self.stood(NOW + 10 * MIN), 2 * MIN)
        self.assertEqual(self.stood(NOW + 12 * MIN), 4 * MIN)


class ReviewTwentyOne(Fill):
    """Review 21 of v21.5: no trade is named for an offer that is no more: the ceiling gone, or the trade."""
    def named(self):
        self.give(3)
        self.order("alpha", "smiths")
        self.order("beta", "smiths")
        for k in range(9):
            self.at_its_prompt("smiths")
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual(len(self.findings("not taken")), 1)

    def gone(self):
        self.turn(NOW + 18 * MIN)
        self.turn(NOW + 20 * MIN)
        self.assertEqual(self.findings("not taken"), [])

    def test_the_ceiling_taken_away_ends_it(self):
        self.named()
        self.set_board("")
        self.gone()

    def test_the_trade_retired_ends_it(self):
        self.named()
        with open(self.toml) as h:
            whole = h.read()
        self.up = [s for s in self.up if s != "smiths"]
        with open(self.toml, "w") as h:
            h.write(re.sub(r"\[agents\.smiths\]\n(?:.+\n)*", "", whole))
        self.assertNotIn("smiths", self.config().agents)
        self.gone()


class ReviewTwentyTwo(Fill):
    """Review 22 of v21.5: a line that names orders says their scores, so built again it may read otherwise: one the
    next pass's start sent is known by what was typed, and nothing is typed into the turn it began."""
    def held_then_sent(self, stem):
        """The loop's next line to `stem` stays in the box; at the pass after, settle gives it its Enter."""
        import typist
        self.boxed = []
        for name in ("send", "settle"):
            self.addCleanup(setattr, typist, name, getattr(typist, name))
        send = typist.send

        def held(config, s, text, *a, **k):
            if s != stem:
                return send(config, s, text, *a, **k)
            self.boxed.append(text)
            return (typist.HELD, "") if text != "/clear" else send(config, s, text, *a, **k)
        typist.send = held

        def settle(config, s, *a, **k):
            lines = [t for t in self.boxed if t != "/clear"]
            if s == stem and lines and not self.sent:
                self.sent = True
                return "sent", typist.digest(lines[-1])
            return "", "empty"
        self.sent = True                                           # until the test says the line is in the box
        typist.settle = settle

    def test_a_tell_sent_late_is_not_typed_again_with_other_words(self):
        import theloop
        self.give(8)
        a, b = self.order("alpha"), self.order("beta")
        self.held_then_sent("builders")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(len(self.boxed), 1)
        self.sent = False
        self.after("delta", "masons", [b])                         # b's score moves, and its words
        self.at_its_prompt()
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.boxed), 1, self.boxed)
        self.assertEqual(set(theloop.read_state(self.config())["places_told"]["builders"]["orders"]), {a, b})

    def test_a_start_line_sent_late_is_not_typed_again_with_other_words(self):
        import theloop
        self.give(8)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        self.confirmed(self.wo)
        a, b = self.order("alpha"), self.order("beta")
        self.held_then_sent("builders")
        self.lane("builders", ctx=20000)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.boxed[0], "/clear")
        self.assertEqual(len(self.boxed), 2, self.boxed)
        self.sent = False
        self.after("delta", "masons", [b])
        self.turn(NOW + 4 * MIN)
        self.assertEqual(len(self.boxed), 2, self.boxed)
        state = theloop.read_state(self.config())
        self.assertNotIn("builders", state.get("starts_owed") or {})
        self.assertTrue({a, b} <= set(state["places_told"]["builders"]["orders"]))


class ReviewTwentyThree(Fill):
    """Review 23 of v21.5: a kept line counts as told whenever its Enter comes, and only a line really typed is kept."""
    def boxed(self, *said):
        """What the typist says of each next line to builders, in turn; None: as it is."""
        import typist
        said, self.lines, old = list(said), [], typist.send
        self.addCleanup(setattr, typist, "send", old)

        def send(config, s, text, *a, **k):
            if s != "builders":
                return old(config, s, text, *a, **k)
            self.lines.append(text)
            got = said.pop(0) if said else None
            if got is None:
                return old(config, s, text, *a, **k)
            if got[0] == typist.WAITS:
                typist.WENT_IN[config.session(s)] = typist.digest(self.lines[got[2]])
            return got[:2]
        typist.send = send
        return typist

    def passes(self, *at):
        for k in at:
            self.at_its_prompt()
            self.turn(NOW + k * MIN)

    def test_a_kept_line_sent_by_a_later_one_counts_as_told(self):
        import theloop
        import typist
        self.give(8)
        a, b = self.order("alpha"), self.order("beta")
        self.boxed((typist.UNREAD, typist.OUT_OF_SIGHT), (typist.WAITS, "it went in now", 0))
        self.passes(0)
        self.after("delta", "masons", [b])
        self.passes(2, 4)
        self.assertEqual(len(self.lines), 2, self.lines)
        self.assertEqual(set(theloop.read_state(self.config())["places_told"]["builders"]["orders"]), {a, b})

    def test_a_line_not_typed_does_not_take_the_kept_one_s_place(self):
        import theloop
        import typist
        self.give(8)
        a, b = self.order("alpha"), self.order("beta")
        self.boxed((typist.HELD, ""), (typist.HELD, typist.LEFT_HELD), (typist.UNREAD, typist.NO_BOX))
        self.passes(0)
        self.after("delta", "masons", [b])
        self.passes(2, 4)
        self.assertEqual(len(self.lines), 3)
        self.assertEqual(theloop.read_state(self.config())["lines_unsent"]["builders"]["hash"], typist.digest(self.lines[0]))

    def test_a_clear_s_second_try_is_not_spent_on_a_line_that_waits(self):
        import theloop
        import typist
        self.give(8)
        self.turn(NOW)
        state = theloop.read_state(self.config())
        state["clear_checks"] = {"builders": {"at": NOW - 30 * MIN, "ctx": 90000, "session": None, "why": "an ending"}}
        theloop.write_state(self.config(), state)
        self.boxed((typist.WAITS, "it went in now", 0))
        self.lane("builders", ctx=90000)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.lines[:1], ["/clear"])
        self.assertFalse(theloop.read_state(self.config())["clear_checks"]["builders"].get("retried"))


class ReviewTwentyFour(Fill):
    """Review 24 of v21.5: a line left with no Enter is emptied before one is typed with no box to read."""
    def test_a_line_left_out_of_sight_is_emptied_before_the_next_is_typed_unread(self):
        import typist
        self.turn(NOW)
        keys = []
        said = [(typist.UNREAD, typist.OUT_OF_SIGHT), (typist.UNREAD, typist.NO_BOX), (typist.UNREAD, typist.NO_BOX)]
        for name, stand in (("line", lambda *a, **k: said.pop(0)), ("running", lambda s: True), ("capture", lambda *a: ""),
                            ("_keys", lambda t, g, args: keys.append(args)), ("wait", lambda s: None),
                            ("typing", lambda *a: False), ("turn_started", lambda *a: "its hook"),
                            ("turn_state", lambda *a: state[0])):
            self.addCleanup(setattr, typist, name, getattr(typist, name))
            setattr(typist, name, stand)
        for k, state in enumerate((["over"], ["working"], ["over"])):    # the box unread, first with its turn running
            typist.new_pass()
            typist.send(self.config(), "builders", "pick %d now" % k, now=NOW + k * MIN)
        self.assertEqual(keys[-2:], [["-l", "pick 2 now"], ["Enter"]])
        self.assertIn(["C-u"], keys[:-2], keys)


class ReviewTwentySeven(Fill):
    """Review 27 of v21.5: an idle trade is told only what it may pick; a verdict ruled as places are switched on."""
    def test_an_idle_trade_with_a_report_waiting_is_not_told_of_an_order_it_cannot_pick(self):
        self.give(0)
        self.reported("alpha", "smiths")
        self.turn(NOW - 4 * MIN)
        self.idle("smiths")
        self.turn(NOW - 2 * MIN)
        new = self.order("beta", "smiths")
        for k in range(2):
            self.turn(NOW + 2 * k * MIN)
        self.assertEqual([l for l in self.typed_to("smiths") if new in l], [])
        self.give(3)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(len([l for l in self.typed_to("smiths") if new in l]), 1, self.typed_to("smiths"))

    def test_a_letter_behind_an_order_it_cannot_pick_is_told(self):
        """Review 28: a denial back on its list heads it, no place for it, and a letter comes."""
        import floor
        self.give(0)
        self.reported("alpha", "smiths")
        denied = self.reported("beta", "smiths")
        self.turn(NOW - 4 * MIN)
        self.idle("smiths")
        self.turn(NOW - 2 * MIN)
        self.board.rule(self.vault, denied, "deny", "no", "inspector", NOW, reopen=True)
        self.assertEqual(self.status(denied), "open")
        self.turn(NOW)
        box = os.path.join(self.config().at_root(self.config().correspondence), "smiths")
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, "2026-12-22-readers-a-question.md"), "w") as h:
            h.write("# A question\n")
        letter = self.board.add_mail_order(self.vault, "smiths", "smiths/2026-12-22-readers-a-question.md",
                                           floor.reserve_number(self.config()), NOW)
        for k in (1, 2):
            self.turn(NOW + 2 * k * MIN)
        said = self.typed_to("smiths")
        self.assertEqual([l for l in said if l.startswith(denied + " is open")], [])
        self.assertEqual(len([l for l in said if letter in l]), 1, said)

    def ruled_as_places_come(self, verdict):
        self.set_board("")
        self.lane("builders", ctx=20000)
        self.turn(NOW - 4 * MIN)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW - 2 * MIN)
        self.board.rule(self.vault, self.wo, verdict, "it does not tick" if verdict == "deny" else None,
                        "inspector", NOW, failed=["clock-t2-r1"] if verdict == "deny" else None)
        self.set_board("extra_places_max = 3\n")
        self.turn(NOW)
        return self.typed_to("builders")

    def test_a_denial_ruled_just_before_places_are_switched_on_is_told(self):
        self.assertIn("%s was denied" % self.wo, " ".join(self.ruled_as_places_come("deny")))

    def test_an_order_ended_just_before_places_are_switched_on_clears_its_session(self):
        self.assertIn("/clear", self.ruled_as_places_come("confirm"))
        self.assertEqual(self.status(self.wo), "done")


class ReviewTwentyNine(Fill):
    """Review 29 of v21.5: nothing typed after a line left in the box; no place held by one that is not started."""
    def test_no_line_follows_one_left_in_the_box_in_the_same_pass(self):
        import typist
        self.give(8)
        a = self.order("alpha")
        self.board.pick(self.vault, a, "builders", NOW)
        self.board.report_done(self.vault, a, "abc1234", {}, "builders", NOW)
        self.lane("builders", ctx=20000)
        self.turn(NOW)
        with mock.patch.object(self.board, "phase_of", lambda o: "tests"):     # its tests confirmed, its code next
            self.board.rule(self.vault, a, "confirm", None, "inspector", NOW)
        self.assertEqual(self.status(a), "picked")
        self.order("beta")
        lines, old = [], typist.send
        self.addCleanup(setattr, typist, "send", old)

        def send(config, s, text, *x, **k):
            if s != "builders":
                return old(config, s, text, *x, **k)
            lines.append(text)
            return (typist.UNREAD, typist.OUT_OF_SIGHT) if len(lines) == 1 else (typist.SUBMITTED, "")
        typist.send = send
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("tests accepted", lines[0])

    def test_an_idle_trade_down_with_its_housekeeping_open_holds_no_place(self):
        import housekeep
        self.addCleanup(setattr, housekeep, "open_run", housekeep.open_run)
        housekeep.open_run = lambda config, stem: ("alpha", {}) if stem == "smiths" else None
        self.give(1)
        self.turn(NOW - 4 * MIN)
        self.idle("smiths")
        self.turn(NOW - 2 * MIN)
        self.up.remove("smiths")
        for r in ("alpha", "beta"):
            self.after("delta", "masons", [self.order(r, "smiths")])
        mine = self.order("gamma")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [[mine]])


class ReviewThirty(Fill):
    """Review 30 of v21.5: no place kept for a trade reworking a denial; nothing told beside a housekeeper at work."""
    def denied(self, reopen):
        self.give(3)
        oid = self.order("alpha", "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, "abc1234", {}, "smiths", NOW)
        self.board.rule(self.vault, oid, "deny", "no", "inspector", NOW, reopen=reopen)
        return oid

    def told_beside(self, places):
        self.repo("epsilon")
        for r in ("beta", "gamma"):                               # two higher ones that smiths may not pick now
            self.after("epsilon", "masons", [self.order(r, "smiths")])
        mine = self.order("delta")
        self.give(places)
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [[mine]])
        self.picked(mine)

    def test_no_place_is_kept_for_a_trade_with_a_denial_back_in_work(self):
        self.assertEqual(self.status(self.denied(False)), "picked")
        self.told_beside(1)

    def test_one_place_is_kept_for_a_trade_with_a_denial_back_on_its_list(self):
        self.repo("zeta")
        self.board.pick(self.vault, self.order("zeta", "smiths"), "smiths", NOW)
        self.assertEqual(self.status(self.denied(True)), "open")
        self.told_beside(2)

    def test_a_trade_with_work_in_hand_is_not_told_while_its_housekeeping_is_open(self):
        import housekeep
        self.addCleanup(setattr, housekeep, "open_run", housekeep.open_run)
        housekeep.open_run = lambda config, stem: ("alpha", {}) if stem == "builders" else None
        self.give(3)
        mine = self.order("alpha")
        self.at_its_prompt()
        self.turn(NOW)
        self.assertEqual(self.told(), [])
        housekeep.open_run = lambda config, stem: None
        self.at_its_prompt()
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.told(), [[mine]])


class ReviewThirtyThree(Fill):
    """Review 33 of v21.5: an order picked while the pass reads the board is no ending."""
    def test_a_pick_between_the_two_readings_clears_nothing(self):
        self.give(3)
        self.turn(NOW - 2 * MIN)
        oid = self.order("alpha", "smiths")
        self.lane("smiths", ctx=20000)
        old, todo = self.board.log_since, [oid]

        def log_since(vault, seen, *a, **k):
            if todo and sys._getframe(1).f_code.co_name == "loop_pass":     # its record read, its log not yet
                self.board.pick(self.vault, todo.pop(), "smiths", NOW)
            return old(vault, seen, *a, **k)
        with mock.patch.object(self.board, "log_since", log_since):
            self.turn(NOW)
        self.assertEqual((todo, self.status(oid)), ([], "picked"))
        self.assertNotIn("/clear", self.typed_to("smiths"))


class ReviewThirtyFive(Fill):
    """Review 35 of v21.5: a verdict that ends a trade's last order while the pass runs: cleared first, then told."""
    def test_an_order_confirmed_during_the_pass_clears_its_session_before_the_next_is_told(self):
        self.confirmed_during_the_pass(1)

    def test_nor_is_one_that_sat_at_its_prompt_past_the_stop_time(self):
        """Review 37: the stopped agents' tell took it up again."""
        self.confirmed_during_the_pass(8)

    def confirmed_during_the_pass(self, passes):
        self.give(3)
        done, new = self.reported("alpha", "smiths"), self.order("beta", "smiths")
        self.lane("smiths", ctx=20000)
        with mock.patch.object(self.places, "fill", lambda *a, **k: {}):       # told nothing yet
            for k in range(passes, 0, -1):
                self.turn(NOW - 2 * k * MIN)
        todo, real, reads = [done], self.board.load, []

        def load(*a, **k):
            if sys._getframe(1).f_code.co_name == "loop_pass":
                reads.append(1)
                if len(reads) == 2:
                    self.board.rule(self.vault, todo.pop(), "confirm", None, "inspector", NOW)
            return real(*a, **k)
        with mock.patch.object(self.board, "load", load):
            self.turn(NOW)
        self.assertEqual((todo, self.status(done)), ([], "done"))
        self.assertEqual([l for l in self.typed_to("smiths") if new in l], [])
        self.lane("smiths", ctx=20000)
        self.turn(NOW + 2 * MIN)
        self.assertIn("/clear", self.typed_to("smiths"))


class ReviewThirtySix(Fill):
    """Review 36 of v21.5: an order picked, held and freed between two passes ended its session too."""
    def held_and_freed(self):
        self.give(3)
        self.turn(NOW - 2 * MIN)
        done, oid = self.reported("beta"), self.order("alpha", "smiths")
        self.confirmed(done) if self.status(done) != "done" else None
        self.picked(oid, "smiths")
        r = self.run_board("wait", oid, "--on", done, "--where", "the shared part it makes", where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("smiths", ctx=95000)
        return oid

    def test_its_session_is_cleared(self):
        oid = self.held_and_freed()
        self.turn(NOW)
        self.assertEqual(self.status(oid), "open")
        self.assertEqual(self.typed_to("smiths")[:1], ["/clear"])

    def test_not_one_that_picked_since(self):
        oid = self.held_and_freed()
        self.board.settle(self.vault, NOW)
        self.picked(oid, "smiths")
        self.turn(NOW)
        self.assertNotIn("/clear", self.typed_to("smiths"))


class ReviewThirtyEight(ReviewTen):
    """Review 38 of v21.5: an owed clear refuses new picks; the start line's own orders; a trade made an inspector."""
    test_with_no_ceiling_an_ending_clears_while_an_older_report_waits = None
    test_a_ceiling_taken_away_an_ending_clears_while_an_older_report_waits = None
    test_with_no_ceiling_two_reports_waiting_change_no_start_line = None
    test_a_ceiling_taken_away_gives_no_new_order_until_those_in_work_end = None

    def test_a_clear_that_did_not_go_in_refuses_new_picks_and_is_dropped_for_one_in_work(self):
        import theloop
        import typist
        self.give(3)
        self.turn(NOW - 2 * MIN)
        t = self.reported_past_its_wait()
        new, old = self.order("alpha"), typist.send
        self.addCleanup(setattr, typist, "send", old)
        typist.send = lambda config, s, text, *a, **k: (typist.BUSY, "someone types") if s == "builders" else old(
            config, s, text, *a, **k)
        self.lane("builders", ctx=95000)
        self.turn(t)
        state = theloop.read_state(self.config())
        self.assertIn("builders", state["clears_owed"])
        self.refused(new, "past its threshold")
        self.board.pick(self.vault, new, "builders", NOW)         # one that slipped in: never cleared away
        typist.send = old
        self.lane("builders", ctx=95000)
        self.turn(t + 2 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 1)

    def test_the_orders_told_at_a_start_are_those_its_line_names(self):
        import theloop
        self.give(8)
        a, b = self.order("alpha", "smiths"), self.order("beta", "smiths")
        with mock.patch.object(theloop, "start_offer", side_effect=[[a, b], []]):
            names = theloop.start_offer(self.config(), "smiths", NOW)
            self.assertIn(b, theloop.start_line(self.config(), "smiths", NOW, names))

    def test_a_trade_made_an_inspector_is_told_of_its_one_report(self):
        import theloop
        self.give(3)
        self.turn(NOW - 2 * MIN)
        state = theloop.read_state(self.config())
        state["several"]["inspector"] = {"wo-gone": {"status": "picked", "rulings": 0, "since": NOW}}
        theloop.write_state(self.config(), state)
        self.turn(NOW)
        self.assertNotIn("inspector", theloop.read_state(self.config())["several"])


class ReviewThirtyNine(Fill):
    """Review 39 of v21.5: a session started for an order whose tests were accepted is told that, not another order."""
    def test_a_start_says_the_tests_were_accepted_before_it_names_a_new_order(self):
        self.give(3)
        a = self.reported("alpha", "smiths")
        self.turn(NOW - 4 * MIN)
        self.idle("smiths")
        self.turn(NOW - 2 * MIN)
        self.up.remove("smiths")
        with mock.patch.object(self.board, "phase_of", lambda o: "tests"):
            self.board.rule(self.vault, a, "confirm", None, "inspector", NOW)
        self.assertEqual(self.status(a), "picked")
        self.order("beta", "smiths")
        import theloop
        with mock.patch.object(theloop, "places_line", side_effect=AssertionError("named a new order")):
            got = self.turn(NOW)["loop"]
        self.assertTrue([w for s, w in got if s == "smiths" and w.startswith("started: ")], got)


class ReviewForty(Fill):
    """Reviews 40 and 41 of v21.5: a trade served last is named its first order, which needs no extra place, and no more
    that would take from the others."""
    def test_a_trade_served_last_is_told_only_what_the_others_picks_leave_it(self):
        import typist
        self.give(2)
        self.turn(NOW - 6 * MIN)
        self.idle("smiths")
        self.turn(NOW - 4 * MIN)
        old, failing = typist.send, [True]
        self.addCleanup(setattr, typist, "send", old)
        typist.send = lambda config, s, text, *a, **k: (typist.UNREAD, "not typed") if s == "smiths" and failing else old(
            config, s, text, *a, **k)
        high, low = self.order("alpha"), self.order("beta")
        self.after("delta", "masons", [high])
        for r in ("gamma", "delta"):
            oid = self.order(r, "smiths")
            for n in range(2 if r == "gamma" else 1):
                self.after("alpha", "masons", [oid])
        self.at_its_prompt()
        self.lane("smiths", ctx=20000)
        fill = self.places.fill
        with mock.patch.object(self.places, "fill", lambda *a, **k: {
                s: ids for s, ids in fill(*a, **k).items() if s == "smiths"}):     # builders told nothing yet
            self.turn(NOW - 2 * MIN)
        failing.clear()
        self.at_its_prompt()
        self.lane("smiths", ctx=20000)
        self.turn(NOW)
        import theloop
        told = theloop.read_state(self.config())["places_told"]
        self.assertEqual(told["builders"]["orders"], [high, low])
        self.assertEqual(len(told["smiths"]["orders"]), 1)        # review 41: its first, with nothing in work: no more
        for s in ("builders", "smiths"):
            for oid in told[s]["orders"]:
                self.picked(oid, s)


class ReviewFortyTwo(Fill):
    """Review 42 of v21.5: a clear owed already keeps its own reason, and waits for a letter as it did."""
    def test_a_trade_past_its_threshold_that_went_idle_is_not_cleared_over_a_letter(self):
        import theloop
        self.give(3)
        self.turn(NOW - 8 * MIN)
        oid = self.order("alpha", "smiths")
        self.picked(oid, "smiths")
        self.lane("smiths", state="working", ctx=95000, own="working")
        self.turn(NOW - 6 * MIN)
        self.assertIn("smiths", theloop.read_state(self.config())["finishing"])
        r = self.run_board("stuck", oid, "--where", "the build", "--why", "it cannot be done as written", where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.idle("smiths")
        self.lane("smiths", state="working", ctx=95000, own="working")
        self.turn(NOW - 4 * MIN)
        why = theloop.read_state(self.config())["clears_owed"]["smiths"]["why"]
        self.lane("smiths", state="working", ctx=95000, own="working")
        with mock.patch.object(theloop, "unread", lambda config, stem: ["a letter"] if stem == "smiths" else []):
            self.turn(NOW - 2 * MIN)
            owed = theloop.read_state(self.config())["clears_owed"].get("smiths")
            self.assertIn((owed or {}).get("why"), (None, why))
            self.lane("smiths", ctx=95000)
            self.turn(NOW)
            self.assertTrue(why.startswith(theloop.IDLE_CLEAR), why)
            self.assertNotIn("/clear", self.typed_to("smiths"))


class ASettingChanged(Fill):
    def setUp(self):
        super().setUp()
        import fleetlib
        old = (fleetlib._CONFIG, fleetlib._LOOKED)

        def back():
            fleetlib._CONFIG, fleetlib._LOOKED = old
        self.addCleanup(back)
        fleetlib._CONFIG, fleetlib._LOOKED = self.config(), None
        self.sessions_up()

    def write(self, text, at):
        self.set_board(text)
        os.utime(self.toml, (at, at))

    def test_a_raised_ceiling_is_in_force_one_pass_later(self):
        self.write("extra_places_max = 3\n", time.time() - 60)
        self.assertEqual(self.fleetwatch.take_config(NOW).board["extra_places_max"], 3)
        self.write("extra_places_max = 8\n", time.time() - 30)
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).board["extra_places_max"], 8)

    def test_a_broken_file_keeps_the_old_ceiling_and_raises_the_item_until_it_is_put_right(self):
        import floor
        good = time.time() - 90
        self.write("extra_places_max = 3\n", good)
        self.fleetwatch.take_config(NOW)
        for n, bad in enumerate(('extra_places_max = "eight"\n', "extra_places_max = \n")):
            self.write(bad, good + 10 * (n + 1))
            for k in range(2):
                config = self.fleetwatch.take_config(NOW + (n + 1 + k) * MIN)
                self.assertEqual(config.board["extra_places_max"], 3)
                said = [f for f in floor.findings(config) if floor.finding_kind(f) == "config"]
                self.assertEqual(len(said), 1, said)
            floor.clear_findings(config, NOW)
            self.assertEqual(len([f for f in floor.findings(config) if floor.finding_kind(f) == "config"]), 1)
        self.assertIn("the watcher keeps the settings it had", said[0]["what"])
        self.assertIn("config", floor.RED_FINDINGS)
        self.write("extra_places_max = 5\n", good + 60)
        config = self.fleetwatch.take_config(NOW + 9 * MIN)
        self.assertEqual(config.board["extra_places_max"], 5)
        self.assertEqual([f for f in floor.findings(config) if floor.finding_kind(f) == "config"], [])

    def test_a_setting_the_running_sessions_were_started_with_is_not_taken_up_under_them(self):
        import floor
        good = time.time() - 90
        self.write("extra_places_max = 3\n", good)
        was = self.fleetwatch.take_config(NOW).session("builders")
        self.write("extra_places_max = 8\n", good + 10)
        with open(self.toml, "a") as h:
            h.write('\n[launcher]\nsession_prefix = "other-"\n')
        config = self.fleetwatch.take_config(NOW + MIN)
        self.assertEqual((config.session("builders"), config.board["extra_places_max"]), (was, 3))
        said = [f["what"] for f in floor.findings(config) if floor.finding_kind(f) == "config"]
        self.assertEqual(len(said), 1)
        self.assertIn("launcher.session_prefix", said[0])
        self.assertIn("factory down", said[0])

    def test_the_monitor_s_database_and_session_stay_the_running_one_s(self):
        good = time.time() - 90
        self.write("extra_places_max = 3\n", good)
        was = self.fleetwatch.take_config(NOW).monitor
        with open(self.toml) as h:
            whole = h.read()
        for n, (key, value) in enumerate((("history_db", "elsewhere/history.db"), ("tmux_session", "elsewhere"))):
            text = re.sub(r"(?m)^%s = .*\n" % key, "", whole)
            line = '[monitor]\n%s = "%s"\n' % (key, value)
            with open(self.toml, "w") as h:
                h.write(text.replace("[monitor]\n", line) if "[monitor]\n" in text else text + "\n" + line)
            os.utime(self.toml, (good + 10 * (n + 1),) * 2)
            self.assertIn("elsewhere", self.config().monitor[key])
            self.assertEqual(self.fleetwatch.take_config(NOW + MIN).monitor[key], was[key])

    def test_what_was_started_after_the_change_goes_by_the_new_value(self):
        """Review 25: an agent restarted on its new folder, and the monitor on its new database, are not behind."""
        import fleetagent
        good, name = time.time() - 90, self.config().session("smiths")
        self.write("extra_places_max = 3\n", good)
        held = self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            whole = re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', h.read())
        text = re.sub(r"(?m)^history_db = .*\n", "", whole)
        line = '[monitor]\nhistory_db = "elsewhere/history.db"\n'
        with open(self.toml, "w") as h:
            h.write(text.replace("[monitor]\n", line) if "[monitor]\n" in text else text + "\n" + line)
        os.utime(self.toml, (good + 30, good + 30))
        up, created = fleetagent.tmux_sessions(), {}
        self.addCleanup(setattr, fleetagent, "tmux_created", getattr(fleetagent, "tmux_created", None))
        fleetagent.tmux_created = lambda: dict({s: good for s in up}, **created)
        monitor = held.monitor["tmux_session"]
        for restarted, taken in (((), False), ((name,), False), ((name, monitor), True)):
            created.update({s: time.time() + 40 for s in restarted})
            config = self.fleetwatch.take_config(NOW + MIN)
            self.assertEqual(config.agents["smiths"]["dir"], "elsewhere" if taken else "smiths", restarted)
            self.assertEqual("elsewhere" in config.monitor["history_db"], taken, restarted)

    def test_a_link_pointed_at_another_file_is_a_changed_file(self):
        """Review 34: the file is looked at by the path given, not by where a link of that name led at the start."""
        import factory_config
        import fleetlib
        self.write("extra_places_max = 3\n", time.time() - 90)
        os.rename(self.toml, self.toml + ".a")
        os.symlink(self.toml + ".a", self.toml)
        fleetlib._CONFIG, fleetlib._LOOKED = factory_config.load(self.toml), None
        self.assertEqual(self.fleetwatch.take_config(NOW).board["extra_places_max"], 3)
        with open(self.toml + ".a") as h, open(self.toml + ".b", "w") as new:
            new.write(h.read().replace("extra_places_max = 3", "extra_places_max = 8"))
        os.remove(self.toml)
        os.symlink(self.toml + ".b", self.toml)
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).board["extra_places_max"], 8)

    def test_with_the_monitor_off_and_down_its_settings_hold_nothing_back(self):
        """Review 36: nothing runs on the old value."""
        self.write("extra_places_max = 3\n", time.time() - 90)
        with open(self.toml) as h:
            text = re.sub(r"(?m)^(tmux_session|enabled) = .*\n", "", h.read())
        parts = text.split("[monitor]\n") if "[monitor]\n" in text else [text + "\n", ""]

        def put(name, places):
            with open(self.toml, "w") as h:
                h.write((parts[0] + '[monitor]\nenabled = false\ntmux_session = "%s"\n' % name + parts[1]).replace(
                    "extra_places_max = 3", "extra_places_max = %d" % places))
        import fleetlib
        put("toy-a", 3)
        fleetlib._CONFIG, fleetlib._LOOKED = self.config(), None
        self.fleetwatch.take_config(NOW)
        put("toy-bb", 8)
        self.assertEqual(self.config().monitor["enabled"], False)
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).board["extra_places_max"], 8)

    def test_a_session_made_in_the_second_of_the_change_is_new(self):
        """Review 38: tmux says when in whole seconds, the file in parts of one."""
        import fleetagent
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            whole = re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', h.read())
        with open(self.toml, "w") as h:
            h.write(whole)
        at = float(int(os.stat(self.toml).st_ctime))
        self.addCleanup(setattr, fleetagent, "tmux_created", fleetagent.tmux_created)
        fleetagent.tmux_created = lambda: {self.config().session("smiths"): at}
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).agents["smiths"]["dir"], "elsewhere")

    def test_a_file_moved_into_place_is_as_new_as_its_move(self):
        """Review 28: a draft saved before the session's start keeps its older time as it is moved into place."""
        import fleetagent
        now, name = time.time(), self.config().session("smiths")
        self.write("extra_places_max = 3\n", now - 900)
        self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            draft = re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', h.read())
        with open(self.toml + ".draft", "w") as h:
            h.write(draft)
        os.utime(self.toml + ".draft", (now - 600, now - 600))
        self.addCleanup(setattr, fleetagent, "tmux_created", fleetagent.tmux_created)
        fleetagent.tmux_created = lambda: {name: now - 300}
        os.replace(self.toml + ".draft", self.toml)
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).agents["smiths"]["dir"], "smiths")

    def test_a_later_edit_does_not_make_a_restarted_agent_old_again(self):
        """Review 29: its start is held against when its own setting changed, not against the file's last change."""
        import fleetagent
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        name, up, made = self.config().session("smiths"), fleetagent.tmux_sessions(), {}
        self.addCleanup(setattr, fleetagent, "tmux_created", fleetagent.tmux_created)
        fleetagent.tmux_created = lambda: dict({s: 1.0 for s in up}, **made)
        with open(self.toml) as h:
            whole = h.read()
        moved = re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', whole)
        for text in (re.sub(r"(?m)^correspondence = .*$", 'correspondence = "post"', moved), moved):    # both, then one back
            time.sleep(0.05)
            with open(self.toml, "w") as h:
                h.write(text)
            config = self.fleetwatch.take_config(NOW + MIN)
            made[name] = made.get(name) or time.time()            # restarted after the first look
        self.assertEqual(config.agents["smiths"]["dir"], "elsewhere")
        self.assertEqual([f for f in floor.findings(config) if floor.finding_kind(f) == "config"], [])

    def test_an_agent_s_own_setting_says_to_restart_that_agent(self):
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            whole = re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', h.read())
        with open(self.toml, "w") as h:
            h.write(whole)
        config = self.fleetwatch.take_config(NOW + MIN)
        said, = [f["what"] for f in floor.findings(config) if floor.finding_kind(f) == "config"]
        self.assertIn("factory restart smiths", said)

    def test_a_monitor_setting_s_fault_says_to_end_the_monitor_too(self):
        """Review 16: factory down leaves the monitor running, and factory up starts it only when its session is gone."""
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        held = self.fleetwatch.take_config(NOW).monitor["tmux_session"]
        with open(self.toml) as h:
            whole = re.sub(r"(?m)^tmux_session = .*\n", "", h.read())
        line = '[monitor]\ntmux_session = "elsewhere"\n'
        with open(self.toml, "w") as h:
            h.write(whole.replace("[monitor]\n", line) if "[monitor]\n" in whole else whole + "\n" + line)
        config = self.fleetwatch.take_config(NOW + MIN)
        said, = [f["what"] for f in floor.findings(config) if floor.finding_kind(f) == "config"]
        self.assertIn("tmux kill-session -t %s" % held, said)
        self.assertLess(said.index("factory down"), said.index("tmux kill-session"))

    def test_a_fault_health_could_not_be_told_is_in_the_status_file_s_failures(self):
        import floor
        self.addCleanup(self.fleetwatch.FAILING.pop, "settings", None)
        self.addCleanup(setattr, floor, "find", floor.find)
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        self.write("extra_places_max = \n", time.time() - 60)
        find, floor.find = floor.find, lambda *a, **k: 1 / 0
        self.fleetwatch.take_config(NOW + MIN)
        self.assertEqual(self.fleetwatch.FAILING.get("settings"), "ZeroDivisionError")
        floor.find = find
        self.fleetwatch.take_config(NOW + 2 * MIN)
        self.assertNotIn("settings", self.fleetwatch.FAILING)

    def test_a_moved_folder_is_not_taken_up_and_a_new_agent_is(self):
        good = time.time() - 90
        self.write("extra_places_max = 3\n", good)
        was = self.fleetwatch.take_config(NOW).correspondence
        with open(self.toml) as h:
            whole = h.read()
        with open(self.toml, "w") as h:
            h.write(re.sub(r"(?m)^correspondence = .*$", 'correspondence = "post"', whole))
        self.assertNotEqual(self.config().correspondence, was)
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).correspondence, was)
        with open(self.toml, "w") as h:
            h.write(re.sub(r'(?m)^dir = "smiths"$', 'dir = "elsewhere"', whole))
        self.assertEqual(self.fleetwatch.take_config(NOW + 2 * MIN).agents["smiths"]["dir"], "smiths")
        with open(self.toml, "w") as h:
            h.write(whole + '\n[agents.weavers]\ntype = "trade"\ndir = "weavers"\n')
        self.assertIn("weavers", self.fleetwatch.take_config(NOW + 3 * MIN).agents)

    def test_a_time_zone_changed_is_taken_up_by_every_record(self):
        import localtime
        self.addCleanup(localtime._ZONE.__setitem__, 0, localtime._ZONE[0])
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            whole = re.sub(r"(?m)^timezone = .*\n", "", h.read())
        with open(self.toml, "w") as h:
            h.write(whole.replace("[project]\n", '[project]\ntimezone = "Asia/Tokyo"\n', 1))
        self.fleetwatch.take_config(NOW + MIN)
        self.assertIn("+09:00", localtime.beside({"t": NOW})["at"])

    def test_a_time_zone_that_is_none_is_a_fault(self):
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        held = self.fleetwatch.take_config(NOW).timezone
        with open(self.toml) as h:
            whole = re.sub(r"(?m)^timezone = .*\n", "", h.read())
        with open(self.toml, "w") as h:
            h.write(whole.replace("[project]\n", '[project]\ntimezone = "Nowhere/None"\n', 1))
        self.assertEqual(self.config().timezone, "Nowhere/None")
        config = self.fleetwatch.take_config(NOW + MIN)
        self.assertEqual(config.timezone, held)
        said = [f["what"] for f in floor.findings(config) if floor.finding_kind(f) == "config"]
        self.assertEqual(len(said), 1)
        self.assertIn("Nowhere/None", said[0])

    def test_an_agent_retired_with_its_session_down_is_taken_up(self):
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        self.up = [s for s in self.up if s != "smiths"]
        self.sessions_up()
        with open(self.toml) as h:
            whole = h.read()
        with open(self.toml, "w") as h:
            h.write(re.sub(r"\[agents\.smiths\]\n(?:.+\n)*", "", whole))
        config = self.fleetwatch.take_config(NOW + MIN)
        self.assertNotIn("smiths", config.agents)
        self.assertEqual([f for f in floor.findings(config) if floor.finding_kind(f) == "config"], [])

    def sessions_up(self):
        with open(self.tmux_up, "w") as h:
            h.write("".join(self.config().session(s) + "\n" for s in sorted(self.up)))

    def test_an_agent_gone_or_of_another_type_is_not_taken_up_under_its_session(self):
        import floor
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        with open(self.toml) as h:
            whole = h.read()
        self.assertIn("[agents.smiths]\n", whole)
        renamed = whole.replace("[agents.smiths]\n", "[agents.weavers]\n")
        retyped = re.sub(r'(\[agents\.smiths\]\n(?:.+\n)*?)type = "trade"', r'\1type = "millwright"', whole)
        self.assertNotEqual(retyped, whole)
        for k, text in enumerate((renamed, retyped)):
            with open(self.toml, "w") as h:
                h.write(text)
            config = self.fleetwatch.take_config(NOW + (k + 1) * MIN)
            self.assertEqual((config.agents.get("smiths") or {}).get("type"), "trade")
            said = [f["what"] for f in floor.findings(config) if floor.finding_kind(f) == "config"]
            self.assertEqual(len(said), 1)
            self.assertIn("agents.smiths", said[0])

    def test_a_fault_put_right_outside_the_file_is_seen_at_the_next_pass(self):
        import factory_config
        self.write("extra_places_max = 3\n", time.time() - 90)
        self.fleetwatch.take_config(NOW)
        self.write("extra_places_max = 8\n", time.time() - 60)
        old = factory_config.load
        self.addCleanup(lambda: setattr(factory_config, "load", old))

        def missing(*a, **k):
            raise factory_config.ConfigError("a folder it names is not there")
        factory_config.load = missing
        self.assertEqual(self.fleetwatch.take_config(NOW + MIN).board["extra_places_max"], 3)
        factory_config.load = old                                  # the folder made, the file untouched
        self.assertEqual(self.fleetwatch.take_config(NOW + 2 * MIN).board["extra_places_max"], 8)

    def test_an_agent_with_the_old_subagent_limit_is_listed_until_its_settings_are_remade(self):
        import fleetsettings
        config = self.config()
        for stem in config.agents:
            path = fleetsettings.settings_path(config, stem)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            data = fleetsettings.desired(config, stem)
            with open(path, "w") as h:
                h.write(fleetsettings.text_of(data))
            fleetsettings.write_record(config, stem, data)
        self.assertEqual(fleetsettings.behind_lines(config), [])
        self.set_board("extra_places_max = 2\n")
        config = self.config()
        lines = fleetsettings.behind_lines(config)
        self.assertEqual(len(lines), 1)
        self.assertIn("builders, masons, readers, smiths", lines[0])
        self.assertIn("factory apply settings", lines[0])
        for stem in ("builders", "masons", "readers", "smiths"):
            data = fleetsettings.desired(config, stem)
            with open(fleetsettings.settings_path(config, stem), "w") as h:
                h.write(fleetsettings.text_of(data))
        self.assertEqual(fleetsettings.behind_lines(config), [])

    def test_the_places_line_says_what_the_next_step_waits_for(self):
        config = self.config()
        st = {"places": 0, "target": 3, "short_since": NOW - 18 * MIN, "t": NOW, "max": 8}
        self.places._write_state(config, st)
        self.assertIn("3 more to come, the first in 12 min", self.places.status_line(config, now=NOW))
        self.places._write_state(config, dict(st, places=1, short_since=NOW - 32 * MIN))
        self.assertIn("2 more to come, one a pass", self.places.status_line(config, now=NOW))
        self.places._write_state(config, dict(st, places=3))
        self.assertNotIn("more to come", self.places.status_line(config, now=NOW))

    def test_lanes_go_by_the_ceiling_the_watcher_goes_by(self):
        """The monitor reads factory.toml at its own start: the watcher's newer ceiling is in the places' state."""
        old = self.config()
        old.board["extra_places_max"] = 3
        self.places._write_state(old, {"places": 6, "target": 6, "t": NOW, "max": 8})
        view = self.places.lanes_view(old, now=NOW, follow=True)
        self.assertEqual((view["max"], view["places"]), (8, 6))

    def test_the_new_settings_refuse_a_wrong_kind(self):
        import factory_config
        for bad in ("unfilled_minutes = 0", "told_pick_minutes = 1.5", "finish_before_clear = 1"):
            self.set_board(bad + "\n")
            with self.assertRaises(factory_config.ConfigError, msg=bad):
                factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
