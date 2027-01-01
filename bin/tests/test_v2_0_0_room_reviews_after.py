#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): what the reviews of bin/roomwatch.py found, most of it a healthy room taken as stuck. The factory is test_v2_0_0_room_down's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_reviews_after.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_room_down as D  # noqa: E402
import test_v2_0_0_room_left_alone as A  # noqa: E402

NOW, MIN, HOUR = D.NOW, D.MIN, D.HOUR


class TheFifteenthReview(D.Rooms):
    def test_one_its_owner_takes_down_as_the_kit_starts_it(self):
        import time
        was, self.late = time.monotonic, 0
        self.addCleanup(setattr, time, "monotonic", was)
        time.monotonic = lambda: was() + self.late
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        start = self.floor.session_start

        def slow(config, stem, prompt, **more):
            with open(os.path.join(at, "builders.owner"), "w") as h:
                h.write("%d-12-34" % (self.now + 5))
            self.late += 8
            return start(config, stem, prompt, **more)
        self.minutes(0, 1)
        self.goes()
        self.floor.session_start = slow
        self.minutes(2, 3)
        self.assertEqual(len(self.restarts()), 1)
        self.goes()
        self.minutes(5, 11, 2)
        self.assertEqual((len(self.restarts()), self.letters("issues")), (1, []))

    def test_what_was_owed_to_the_session_before(self):
        import theloop
        owed = {k: {"builders": {"at": NOW}, "smiths": {"at": NOW}} for k in ("clears_owed", "starts_owed", "clear_checks")}
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), **owed))
        self.rw._up_again(self.config(), "builders")
        loop = theloop.read_state(self.config())
        self.assertEqual([sorted(loop[k]) for k in owed], [["smiths"]] * 3)


class TheSixteenthReview(D.Rooms):
    stopped = A.TheFirstReview.stopped

    def test_one_that_hangs_offline_when_its_owner_has_looked(self):
        self.minutes(0, 0)
        self.stopped(state="offline", session=None)
        self.minutes(2, 4, 2)
        self.watched_by = True
        self.minutes(6, 6)
        self.watched_by = False
        self.minutes(8, 20, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(22, 22)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_that_hangs_offline_before_its_first_pick_when_the_gate_was_shut(self):
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "open"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec
        self.minutes(0, 0)
        self.stopped(state="offline", session=None)
        self.minutes(2, 4, 2)
        self.gate = True
        self.minutes(6, 6)
        self.gate = False
        self.minutes(8, 24, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_whose_turn_ended_unheard_of_with_an_order_picked(self):
        import theloop
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        theloop.turn_ended = lambda config, stem: NOW + MIN if stem == "builders" and self.now >= NOW + MIN else None
        self.minutes(0, 0)
        self.stopped(state="stale")
        self.minutes(2, 6, 2)
        self.stopped(state="offline", session=None)
        self.minutes(8, 20, 2)
        self.assertEqual(len(self.restarts()), 1)


class TheSeventeenthReview(D.Rooms):
    def test_one_that_died_told_of_an_order_it_had_not_picked(self):
        """Registered idle, and told: the loop starts it for another order alone."""
        import theloop
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "open"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec
        self.minutes(0, 1)
        self.goes()
        key = theloop.told_key(rec.orders[self.wo])
        for told, count in (([], 0), ([key], 1)):
            self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": NOW - HOUR}})
            theloop.write_state(self.config(), dict(theloop.read_state(self.config()), idle={"builders": NOW}, told={"builders": told}))
            for n in (0, 2):
                self.rw.room_pass(self.config(), NOW + n * MIN, lanes={}, running=lambda s: s != "builders", holding=lambda: False)
            self.assertEqual(len(self.restarts()), count)


class TheEighteenthReview(D.Rooms):
    def test_one_that_worked_before_the_gate_shut(self):
        import theloop
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "reported"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 3)
        self.assertEqual(len(self.restarts()), 1)
        theloop.turn_ended = lambda config, stem: NOW + 3 * MIN + 40
        self.lane("builders", state="offline", ctx=0, last_call=NOW)
        self.gate = True
        self.minutes(4, 4)
        self.gate = False
        self.minutes(6, 20, 2)
        self.assertEqual(self.letters("issues"), [])

    def test_a_restarts_mark_that_cannot_be_read(self):
        import builtins
        real = builtins.open
        self.addCleanup(setattr, builtins, "open", real)

        def shut(path, *a, **k):
            if str(path).endswith(".restarting"):
                raise PermissionError(13, "Permission denied")
            return real(path, *a, **k)
        builtins.open = shut
        self.assertFalse(self.rw.being_restarted(self.config(), "builders", NOW))


class TheNineteenthReview(D.Rooms):
    stopped, told = A.TheFirstReview.stopped, A.TheFirstReview.told

    def test_one_its_owner_took_down_and_started_again_dies(self):
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        self.minutes(0, 0)
        for kind in ("owner", "undone"):
            with open(os.path.join(at, "builders." + kind), "w") as h:
                h.write("%d-12-34\n" % (NOW + 30))
        self.goes()
        self.minutes(2, 4, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_given_up_that_its_owner_started(self):
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": NOW - HOUR, "tries": [NOW - 30 * MIN], "kits": NOW - HOUR, "failing": NOW - 30 * MIN,
                                                                    "told": NOW - 30 * MIN, "stood": NOW - 30 * MIN}})
        self.assertEqual(self.rw.lent(self.config(), NOW), {"builders"})
        self.began = NOW - 30
        self.minutes(0, 0)
        self.assertEqual((self.rw.lent(self.config(), NOW), self.rw.given_up(self.config(), "builders")), (set(), False))

    def test_one_order_s_line_says_to_go_on(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertRegex(self.told()[0], "Dispatch each again to its subagents, or end it")


class TheTwentiethReview(D.Rooms):
    stopped, told = A.TheFirstReview.stopped, A.TheFirstReview.told

    def test_one_whose_silent_subagent_may_run_yet(self):
        import seats
        self.addCleanup(setattr, seats.count, "read", seats.count.read)
        its = {"stem": "builders", "agent": "a1", "process": None}
        one = seats.count.remembered(its, its, "silent for 30 minutes", NOW)
        seats.count.read = lambda config: {"running": [], "waiting": [], "ended": [one]}
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual((self.told(), self.restarts()), ([], []))
        self.minutes(32, 36, 2)
        self.assertEqual(len(self.restarts()), 1, "an hour in all")

    def test_one_given_up_hours_ago_that_its_owner_started(self):
        at = NOW - 10 * HOUR
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": at - HOUR, "tries": [at], "kits": at - HOUR, "failing": at, "told": at}})
        self.began = NOW - 30
        self.minutes(0, 0)
        self.assertFalse(self.rw.given_up(self.config(), "builders"))

    def test_a_record_that_cannot_be_written_stops_no_shut_turn(self):
        import fleetwatch
        import places
        self.addCleanup(setattr, self.rw, "_write", self.rw._write)
        self.addCleanup(setattr, places, "pause", places.pause)
        went = []
        places.pause = lambda config: went.append(1)
        self.rw._write = lambda *a: (_ for _ in ()).throw(OSError("full"))
        fleetwatch.offers_back(self.config(), NOW)
        self.assertEqual(went, [1])

    def test_a_pass_that_failed_is_not_said_while_the_gate_is_shut(self):
        import fleetwatch
        self.addCleanup(setattr, fleetwatch, "gate_is_shut", fleetwatch.gate_is_shut)
        fleetwatch.gate_is_shut = lambda *a: True
        fleetwatch.own_failure("rooms", OSError())
        self.addCleanup(fleetwatch.own_failure, "rooms")
        fleetwatch.status_written(self.config(), NOW)
        self.assertNotIn("rooms", fleetwatch.FAILING)


class TheTwentyFirstReview(D.Rooms):
    def test_one_room_s_error_stops_no_other(self):
        import fleetfresh
        import fleetwatch
        self.up = list(self.up) + ["smiths"]
        self.lane("smiths", state="working", ctx=1000, last_call=NOW)
        self.minutes(0, 1)
        self.goes("smiths")
        none = fleetfresh.no_environment
        fleetfresh.no_environment = lambda config, stem, dry_run=False: none(config, stem) if stem != "smiths" else [][0]
        self.minutes(2, 3)
        self.goes()
        self.minutes(4, 6)
        self.assertEqual(len(self.restarts()), 1)
        self.assertEqual(fleetwatch.FAILING.get("rooms"), "IndexError")
        self.addCleanup(fleetwatch.own_failure, "rooms")
        fleetfresh.no_environment = none
        self.minutes(7, 8)
        self.assertEqual([s for s, _ in self.launched if s in ("builders", "smiths")], ["builders", "smiths"])
        self.assertNotIn("rooms", fleetwatch.FAILING)

    def test_a_line_that_cannot_be_made_closes_no_session(self):
        self.addCleanup(setattr, self.rw, "line", self.rw.line)
        self.rw.line = lambda *a: [][0]
        self.minutes(0, 0)
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(2, 20, 2)
        self.assertNotIn("builders", self.ended)

    def test_one_given_up_whose_tries_are_forgotten(self):
        at = NOW - 10 * HOUR
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": at - HOUR, "tries": [], "kits": at - HOUR, "failing": at, "told": at}})
        self.began = NOW - 30
        self.minutes(0, 0)
        self.assertFalse(self.rw.given_up(self.config(), "builders"))


class TheTwentySecondReview(D.Rooms):
    def test_a_turn_that_lags_the_clock_takes_the_kit_s_session_for_its_own(self):
        """tmux dates a session by the clock, and the turn that started it may have begun half a minute before."""
        import floor
        start = floor.session_start                    # put back by the class

        def launched(config, stem, prompt, **more):
            got = start(config, stem, prompt, **more)
            self.began = self.now + 30
            self.lane(stem, state="stale", ctx=1000, last_call=self.now)
            return got
        floor.session_start = launched
        self.minutes(0, 0)
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(2, 80, 2)
        self.assertEqual(len(self.restarts()), 1, self.results)
        self.assertTrue(self.rw.given_up(self.config(), "builders"))

    def test_one_given_up_whose_later_try_hung_too_is_not_forgotten(self):
        at = NOW - 4 * HOUR
        self.began = at + 2 * HOUR
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": self.began, "tries": [], "kits": self.began, "failing": at, "told": at}})
        self.lane("builders", state="stale", ctx=1000, last_call=self.began)
        self.minutes(0, 0)
        self.assertTrue(self.rw.given_up(self.config(), "builders"))

    def test_its_housekeeping_in_line_is_no_work_of_its(self):
        import seats
        self.addCleanup(setattr, seats, "counted", seats.counted)
        for claim, works in (({"tidy": True, "order": None}, False), ({"order": "wo7"}, True)):
            seats.counted = lambda config: ([], [dict(claim, stem="builders", since=NOW, n=1)], None)
            self.assertEqual(self.rw.at_work(self.config(), "builders", lambda s: False, NOW), works)


class TheTwentyThirdReview(D.Rooms):
    def test_a_start_that_raises_is_a_start_that_failed(self):
        import fleetwatch
        import floor
        self.addCleanup(fleetwatch.own_failure, "rooms")

        start = floor.session_start

        def raises(config, stem, prompt, **more):
            if stem != "builders":
                return start(config, stem, prompt, **more)
            self.launched.append((stem, prompt))
            raise OSError("no room on the disk")
        floor.session_start = raises                   # put back by the class
        self.minutes(0, 0)
        self.goes()
        self.minutes(2, 30, 2)
        self.assertEqual((len(self.restarts()), len(self.letters("issues"))), (1, 1), self.results[-1])

    def test_a_try_is_on_record_before_it_is_made(self):
        import floor
        seen, start = [], floor.session_start

        def ended(config, stem, prompt, **more):
            if stem != "builders":
                return start(config, stem, prompt, **more)
            seen.append(self.rw.read(config)["builders"]["tries"])
            raise KeyboardInterrupt
        floor.session_start = ended
        self.minutes(0, 0)
        self.goes()
        self.minutes(2, 2)
        with self.assertRaises(KeyboardInterrupt):
            self.minutes(4, 4)
        self.assertEqual([len(s) for s in seen], [1])

    def test_a_watcher_that_a_timer_starts_every_seven_minutes(self):
        self.minutes(0, 7, 7)
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(14, 63, 7)
        self.assertEqual(len(self.restarts()), 1)

    def test_its_own_pace(self):
        import places
        for gap, pace, missed in ((300, None, False), (420, None, True), (420, 420, False), (1000, 420, True), (5 * HOUR, 5 * HOUR, True),
                                  (120, 5 * HOUR, False), (-5, 120, True)):
            self.assertEqual(places.missed(NOW, NOW + gap, pace), missed, (gap, pace))


if __name__ == "__main__":
    unittest.main()
