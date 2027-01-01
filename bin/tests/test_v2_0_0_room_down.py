#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): a room's agent that is dead or stuck is started again with its orders (bin/roomwatch.py), through the watcher's own turn,
a minute apart. The stand-in tmux says which sessions are up; the starts are recorded, and a session is up again when the test says it came.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_down.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v21_several as V  # noqa: E402

NOW, MIN, HOUR = V.NOW, V.MIN, 3600


class Rooms(V.Several):
    def setUp(self):
        super().setUp()
        with open(self.toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        import agentup
        import fleetagent
        import fleetfresh
        import floor
        import roomwatch
        self.rw, self.floor = roomwatch, floor
        old = (agentup.commands, fleetagent.tmux_created, floor.session_start, floor.session_stop, roomwatch.looked_at, fleetfresh.no_environment)
        self.addCleanup(lambda: [setattr(m, n, v) for (m, n), v in zip((
            (agentup, "commands"), (fleetagent, "tmux_created"), (floor, "session_start"), (floor, "session_stop"), (roomwatch, "looked_at"),
            (fleetfresh, "no_environment")), old)])
        self.began, self.command, self.comes_up, self.why, self.ended, self.watched_by = NOW - HOUR, False, True, None, [], False
        agentup.commands = lambda session: self.command
        fleetagent.tmux_created = lambda: {self.config().session(s): self.began for s in self.up}
        roomwatch.looked_at = lambda session: self.watched_by
        self.no_env = None
        fleetfresh.no_environment = lambda config, stem, dry_run=False: self.no_env
        floor.session_stop = lambda config, stem: (self.ended.append(stem), self.goes(stem))

        def start(config, stem, prompt, **more):
            self.launched.append((stem, prompt))
            if self.why is None and self.comes_up:
                self.up = list(self.up) + [stem]
                self.lane(stem, state="working", ctx=1000, last_call=self.now)
            return self.why
        floor.session_start = start
        self.lane("builders", state="working", ctx=20000, last_call=NOW)
        self.now = NOW

    def goes(self, stem="builders"):
        self.up = [s for s in self.up if s != stem]
        self.lanes.pop(stem, None)

    def minutes(self, first, last, step=1):
        """The watcher's turns; its own pace is a step of 2."""
        for n in range(first, last + 1, step):
            self.now = NOW + n * MIN
            self.turn(self.now)

    def restarts(self):
        return [p for s, p in self.launched if s == "builders"]

    def letters(self, box):
        at = os.path.join(self.config().correspondence, box)
        return sorted(f for f in (os.listdir(at) if os.path.isdir(at) else []) if "-down" in f)


class Dead(Rooms):
    def test_it_is_started_again_within_five_minutes_with_each_order_it_had_and_its_copy(self):
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 2)
        self.assertEqual(self.restarts(), [], "another's restart may be ending it and starting it")
        self.assertIn("its session is gone", str(self.results))
        self.minutes(3, 5)
        self.assertEqual(len(self.restarts()), 1)
        self.assertRegex(self.restarts()[0], r"started again by the kit: its session was gone.*%s \(picked.*factory board show" % self.wo)
        self.minutes(6, 12)
        self.assertEqual((len(self.restarts()), self.letters("issues")), (1, []))

    def test_the_line_names_the_copy(self):
        import board
        rec = board.load(self.vault)
        rec.orders[self.wo] = dict(rec.orders[self.wo], copy={"space": "alpha", "name": self.wo, "at_once": 2})
        self.assertIn(os.path.join("alpha", self.wo), self.rw.line(self.config(), rec, "builders", "x"))

    def test_the_owner_s_down_is_left_alone(self):
        self.minutes(0, 1)
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        with open(os.path.join(at, "builders.owner"), "w") as h:
            h.write("%d-12-34" % (NOW + 90))
        self.minutes(2, 2)                      # still up as its session is closed
        self.goes()
        self.minutes(3, 20)
        self.assertEqual(self.restarts(), [])

    def test_a_mark_from_before_the_session_began_is_no_down_of_it(self):
        self.assertFalse(self.rw.owner_took_it_down(self.config(), "builders", NOW))
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        with open(os.path.join(at, "builders.owner"), "w") as h:
            h.write("%d-12-34" % NOW)
        self.assertEqual([self.rw.owner_took_it_down(self.config(), "builders", t) for t in (NOW - 1, NOW + 1)], [True, False])

    def test_one_never_seen_up_and_one_with_nothing_to_do_are_not_started(self):
        self.goes()
        self.minutes(0, 8)
        self.assertEqual(self.restarts(), [])

    def test_a_restart_that_does_not_take_goes_to_the_millwright_and_the_owner_once(self):
        self.minutes(0, 1)
        self.goes()
        self.comes_up = False
        self.minutes(2, 9)
        self.assertEqual(len(self.restarts()), 1)
        self.assertEqual((len(self.letters("issues")), len(self.letters(self.config().owner_mailbox))), (1, 1))
        said = [f["what"] for f in self.floor.findings(self.config()) if self.floor.finding_kind(f) == "room down"]
        self.assertEqual(len(said), 1)
        self.assertIn("builders does not come back", said[0])
        for n in range(20, 200, 25):
            self.minutes(n, n)
        self.assertEqual((len(self.restarts()), len(self.letters("issues"))), (2, 1), "tried again after two hours, told once")
        self.up = list(self.up) + ["builders"]
        self.lane("builders", state="working", ctx=1000, last_call=NOW + 200 * MIN)
        self.began = NOW + 200 * MIN
        self.minutes(200, 201)
        self.assertTrue(self.rw.given_up(self.config(), "builders"), "up for a minute is not back yet")
        self.minutes(210, 211)
        self.assertFalse(self.rw.given_up(self.config(), "builders"))

    def test_a_start_that_fails_is_told_at_once(self):
        self.minutes(0, 1)
        self.goes()
        self.why = self.floor.START_FAILED
        self.minutes(2, 4)
        self.assertEqual((len(self.restarts()), len(self.letters("issues"))), (1, 1))

    def test_one_whose_environment_is_being_built_waits_for_it(self):
        self.minutes(0, 1)
        self.goes()
        self.no_env = "its environment is being built"
        self.minutes(2, 9)
        self.assertEqual((self.restarts(), self.letters("issues")), ([], []))
        self.no_env = None
        self.minutes(10, 10)
        self.assertEqual(len(self.restarts()), 1)

    def test_nothing_is_started_under_a_shut_gate(self):
        self.minutes(0, 1)
        self.goes()
        self.gate = True
        self.minutes(2, 9)
        self.assertEqual(self.restarts(), [])
        self.gate = False
        self.minutes(10, 12)
        self.assertEqual(len(self.restarts()), 1)

    def test_its_places_are_lent_meanwhile(self):
        import board
        import places
        import theloop
        rec = board.load(self.vault)
        held = lambda: places.share(self.config(), board.load(self.vault), 6, NOW)["wants"]["builders"]      # noqa: E731
        self.assertEqual(held(), 1)
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), down={"builders": {"since": NOW, "order": self.wo}},
                                                aside=["builders"]))
        self.assertEqual(held(), 0)
        self.assertEqual(rec.orders[self.wo]["status"], "picked")


class Stuck(Rooms):
    def told(self):
        return [l for l in self.typed_to("builders") if "ended" in l and self.wo in l]

    def test_told_within_two_minutes_and_started_again_within_five(self):
        self.minutes(0, 0)
        self.lane("builders", ctx=20000, session="s1", session_t0=NOW - HOUR)
        self.minutes(2, 2)
        self.assertEqual(len(self.told()), 1)
        self.assertEqual(self.restarts(), [])
        self.minutes(4, 4)
        self.assertEqual(([s for s in self.ended if s == "builders"], len(self.restarts())), (["builders"], 1))
        self.assertIn("did not go on when it was told", self.restarts()[0])

    def test_one_that_goes_on_is_left_alone_and_told_again_when_it_stops_later(self):
        self.minutes(0, 0)
        self.lane("builders", ctx=20000, session="s1", session_t0=NOW - HOUR)
        self.minutes(2, 2)
        self.lane("builders", state="working", ctx=20000, last_call=NOW + 4 * MIN, session="s1", session_t0=NOW - HOUR)
        self.minutes(4, 14, 2)
        self.lane("builders", ctx=20000, session="s1", session_t0=NOW - HOUR, last_call=NOW + 4 * MIN)
        self.minutes(16, 16)
        self.assertEqual((len(self.told()), self.restarts()), (2, []))

    def test_one_with_a_subagent_or_a_command_or_the_owner_at_it_is_not_stuck(self):
        self.minutes(0, 0)
        for more in ("subs", "command", "owner"):
            with self.subTest(more=more):
                self.command, self.watched_by = more == "command", more == "owner"
                self.lane("builders", state="working" if more == "subs" else "idle", own="idle", subs=1 if more == "subs" else 0, ctx=20000,
                          session="s1", session_t0=NOW - HOUR, last_call=NOW)
                self.minutes(1, 12)
                self.assertEqual(self.restarts(), [])

    def test_a_turn_that_stands_still(self):
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(0, 14)
        self.assertEqual(self.restarts(), [])
        self.command = True
        self.minutes(15, 20)
        self.assertEqual(self.restarts(), [], "a command of its own runs, however long")
        self.command = False                      # the first review: not at once, as the model reads what the command said
        self.minutes(21, 34)
        self.assertEqual(self.restarts(), [])
        self.minutes(35, 36)
        self.assertEqual(len(self.restarts()), 1)
        self.assertIn("stood still for 15 minutes", self.restarts()[0])


class TheFirstReview(Rooms):
    def stopped(self, **more):
        self.lane("builders", **dict(dict(ctx=20000, session="s1", session_t0=NOW - HOUR, last_call=NOW), **more))

    def told(self):
        return [l for l in self.typed_to("builders") if "ended" in l and self.wo in l]

    def found(self, kind, stem="builders"):
        return [f["what"] for f in self.floor.findings(self.config()) if self.floor.finding_kind(f) == kind and stem in f["what"]]

    def test_a_turn_that_has_just_begun_is_not_still(self):
        """Its last tool call was forty minutes ago, before it waited for a subagent."""
        self.minutes(0, 0)
        self.lane("builders", state="working", ctx=20000, last_call=NOW - 40 * MIN, session="s1", session_t0=NOW - HOUR)
        self.minutes(1, 10)
        self.assertEqual(self.restarts(), [])

    def test_with_the_monitor_down_nothing_is_taken_as_stuck(self):
        import roomwatch
        self.minutes(0, 0)
        lanes = {"builders": {"state": "idle", "session": None, "subs_running": 0, "pane": True, "last_call": NOW, "context_tokens": None,
                              "session_t0": None}}
        import theloop
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), stuck={"builders": {"order": self.wo, "session": None}}))
        for n in range(1, 40):
            roomwatch.room_pass(self.config(), NOW + n * MIN, lanes=lanes, running=lambda s: True, holding=lambda: False)
        self.assertEqual((self.restarts(), self.ended), ([], []))

    def test_one_that_cannot_be_started_again_is_on_health(self):
        self.minutes(0, 0)
        self.watched_by = True
        self.stopped()
        self.minutes(1, 30)
        self.assertEqual(self.restarts(), [])
        self.assertEqual(len(self.found("stopped")), 1)

    def test_the_owner_s_down_during_the_stop_ends_the_start(self):
        import agentup
        given = []
        self.floor.session_start = lambda config, stem, prompt, model=None, asked=None: given.append(asked) if stem == "builders" else None
        self.addCleanup(setattr, agentup, "asked", agentup.asked)
        agentup.asked = lambda config, stem: {"FACTORY_ASKED": "%s\t%d" % (stem, len(self.ended))}
        self.minutes(0, 0)
        self.stopped()
        self.minutes(1, 6)
        self.assertEqual((given[:1], self.ended[:1]), ([{"FACTORY_ASKED": "builders\t0"}], ["builders"]), "as it was before the stop")

    def test_one_that_went_on_and_stopped_again_is_told_again(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertEqual(len(self.told()), 1)
        for n in (4, 8, 12):
            self.lane("builders", state="working", ctx=20000, last_call=NOW + n * MIN, session="s1", session_t0=NOW - HOUR)
            self.minutes(n, n)
            self.stopped(last_call=NOW + n * MIN)
            self.minutes(n + 2, n + 2)
            if n < 12:
                self.assertEqual(self.restarts(), [])
        self.assertEqual(len(self.told()), 3, "three times at most in a row")

    def test_one_that_waits_for_its_own_command_is_not_told_to_end_its_order(self):
        self.minutes(0, 0)
        self.command = True
        self.stopped()
        self.minutes(1, 8)
        self.assertEqual(self.told(), [])
        self.command = False
        self.minutes(9, 9)
        self.assertEqual(len(self.told()), 1)

    def test_one_that_ended_while_the_owner_is_at_it_waits(self):
        self.minutes(0, 1)
        self.goes()
        self.watched_by = True
        self.minutes(2, 9)
        self.assertEqual((self.restarts(), self.letters("issues")), ([], []))
        self.assertIn("somebody has its session open", str(self.results))
        self.watched_by = False
        self.minutes(10, 10)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_that_came_back_and_goes_down_again_is_a_fault_of_its_own(self):
        self.minutes(0, 1)
        self.goes()
        self.comes_up = False
        self.minutes(2, 9)
        self.began, self.comes_up = NOW + 10 * MIN, True
        self.up = list(self.up) + ["builders"]
        self.lane("builders", state="working", ctx=1000, last_call=NOW + 10 * MIN)
        self.minutes(10, 22)
        self.goes()
        self.minutes(40, 43)
        self.assertEqual(len(self.restarts()), 2)

    def test_a_start_that_fails_for_every_room_is_tried_once_a_turn_and_told_once(self):
        self.up = list(self.up) + [s for s in ("masons", "smiths") if s not in self.up]
        rooms = ("builders", "masons", "smiths")
        for s in rooms:
            self.lane(s, state="working", ctx=1000, last_call=NOW)
        self.order("alpha", "masons"), self.order("beta", "smiths")
        for s in ("masons", "smiths"):
            oid = next(o["id"] for o in self.board.load(self.vault).orders.values() if o["agent"] == s and o["status"] == "open")
            self.board.pick(self.vault, oid, s, NOW)
        self.minutes(0, 1)
        for s in rooms:
            self.goes(s)
        self.why = self.floor.START_FAILED
        each = []
        for n in range(2, 8):
            had = len(self.launched)
            self.minutes(n, n)
            each.append(len(self.launched) - had)
        self.assertEqual((max(each), sum(each)), (1, 3), each)
        self.assertEqual((len(self.letters("issues")), len(self.letters(self.config().owner_mailbox))), (1, 1))
        self.assertEqual([len(self.found("room down", s)) for s in rooms], [1, 1, 1])

    def test_a_reported_order_waits_for_its_verdict(self):
        rec = self.board.load(self.vault)
        other = self.order("alpha", "builders")
        rec = self.board.load(self.vault)
        rec.orders[self.wo] = dict(rec.orders[self.wo], status="reported")
        rec.orders[other] = dict(rec.orders[other], status="picked")
        said = self.rw.line(self.config(), rec, "builders", "x")
        self.assertRegex(said, r"in work: %s \(picked\).*You have reported %s \(reported[^)]*\): wait for the verdict" % (other, self.wo))

    def test_a_letter_that_cannot_be_written_forgets_no_try(self):
        import fleetwatch
        self.addCleanup(setattr, fleetwatch, "write_report", fleetwatch.write_report)
        fleetwatch.write_report = lambda *a, **k: (_ for _ in ()).throw(OSError("no such folder"))
        self.minutes(0, 1)
        self.goes()
        self.why = self.floor.START_FAILED
        self.minutes(2, 9)
        self.assertEqual((len(self.restarts()), len(self.letters("issues"))), (1, 1))

    def test_a_halted_factory_is_near_no_cap(self):
        import halt
        import theloop
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), finishing={"builders": NOW}))
        self.addCleanup(setattr, halt, "spans", halt.spans)
        halt.spans = lambda config: [(NOW + 10 * MIN, None)]
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 60 * HOUR), {"builders": 10 * MIN})


class TheSecondReview(Rooms):
    stopped, told, found = TheFirstReview.stopped, TheFirstReview.told, TheFirstReview.found

    def each(self, *minutes):
        for n in minutes:
            self.minutes(n, n)

    def test_a_short_turn_between_two_looks_is_going_on(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(1, 1)
        self.assertEqual(len(self.told()), 1)
        self.stopped(last_call=NOW + MIN + 20)          # thirty seconds of work, over before the next look
        self.minutes(2, 2)
        self.assertEqual((len(self.told()), self.restarts()), (2, []))

    def test_a_turn_the_monitor_hears_nothing_of(self):
        for state in ("stale", "offline"):
            with self.subTest(state=state):
                self.launched.clear()
                self.rw._write(self.config(), {})
                self.lane("builders", state="working", ctx=20000, last_call=NOW, session=state, session_t0=NOW - HOUR)
                self.minutes(0, 2)
                self.lane("builders", state=state, ctx=20000, last_call=NOW, session=state, session_t0=NOW - HOUR)
                self.minutes(3, 17)
                self.assertEqual(len(self.restarts()), 1)

    def test_the_owner_closing_it_now(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(1, 1)
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        with open(os.path.join(at, "builders.owner"), "w") as h:
            h.write("%d-12-34" % (NOW + 90))
        self.minutes(2, 9)
        self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))

    def test_one_with_nothing_to_start_on_keeps_its_session(self):
        self.minutes(0, 0)
        self.stopped()
        self.no_env = "its environment is being built"
        self.minutes(1, 9)
        self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))
        self.no_env = None
        self.minutes(10, 11)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_fault_of_its_own_beside_a_failed_start_is_told(self):
        """smiths is stuck again in the turn builders' start fails."""
        import roomwatch
        import theloop
        oid = self.order("beta", "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        roomwatch._write(self.config(), {"*": {"t": NOW}, "builders": {"up": NOW - HOUR, "down": NOW - 5 * MIN},
                                         "smiths": {"up": NOW - 20 * MIN, "tries": [NOW - 20 * MIN]}})
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), stuck={"smiths": {"order": oid, "session": "s"}}))
        lanes = {"smiths": {"state": "idle", "own_state": "idle", "session": "s", "subs_running": 0, "last_call": NOW - HOUR}}
        self.why, told = self.floor.START_FAILED, []
        roomwatch.room_pass(self.config(), NOW, lanes=lanes, running=lambda s: s != "builders", holding=lambda: False,
                            tell=lambda config, stem, failed, now, letters=True: told.append((stem, letters)))
        self.assertEqual(sorted(t for t in told if t[0] in ("builders", "smiths")), [("builders", True), ("smiths", True)])

    def test_a_gate_shut_meanwhile_is_no_time_it_stood(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(1, 1)
        self.gate = True
        self.each(2, 60, 120)
        self.gate = False
        self.each(180)
        self.assertEqual(self.restarts(), [])
        self.each(182)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_turn_seen_before_a_shut_gate_and_after(self):
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(0, 2)
        self.gate = True
        self.each(3, 60)
        self.gate = False
        self.minutes(61, 70)
        self.assertEqual(self.restarts(), [])

    def test_two_and_five_minutes_at_the_watcher_s_own_pace(self):
        import fleetwatch
        self.assertEqual(fleetwatch.MAIL_EVERY, 2 * MIN)
        self.minutes(0, 0)
        self.stopped()                                  # its turn ends just after a look
        self.each(2)
        self.assertEqual((len(self.told()), self.restarts()), (1, []))
        self.each(4)
        self.assertEqual(len(self.restarts()), 1)


class NearItsCap(Rooms):
    def test_how_long_a_room_takes_no_new_order_is_on_record(self):
        import theloop
        self.give(3)
        self.lane("builders", state="working", ctx=200000, last_call=NOW)
        self.minutes(0, 6)
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 6 * MIN), {"builders": 6 * MIN}, "under way")
        self.lane("builders", state="working", ctx=20000, last_call=NOW + 7 * MIN)
        self.minutes(7, 9)
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 9 * MIN), {"builders": 7 * MIN})
        self.assertEqual(theloop.near_cap(self.config(), NOW + 4 * MIN, NOW + 9 * MIN), {"builders": 3 * MIN}, "the part since then")


class TheSettings(Rooms):
    def test_too_little_time_to_go_on_is_refused(self):
        import factory_config
        self.write_config(V.Wd.CONFIG + "\n[watch]\nroom_restart_minutes = 4\n")
        with self.assertRaisesRegex(factory_config.ConfigError, "room_restart_minutes is at least 3 more"):
            factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
