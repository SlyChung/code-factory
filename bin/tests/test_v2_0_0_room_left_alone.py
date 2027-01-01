#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): what the reviews of bin/roomwatch.py found, most of it a healthy room taken as stuck. The factory is test_v2_0_0_room_down's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_left_alone.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_room_down as D  # noqa: E402

NOW, MIN, HOUR = D.NOW, D.MIN, D.HOUR


class TheFirstReview(D.Rooms):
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
        self.lane("builders", state="working", ctx=1000, last_call=NOW + 21 * MIN)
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


class TheSecondReview(D.Rooms):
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


class TheThirdReview(D.Rooms):
    stopped, told, found = TheFirstReview.stopped, TheFirstReview.told, TheFirstReview.found

    def test_a_subagent_the_monitor_forgot_is_known_by_the_count(self):
        import seats
        self.addCleanup(setattr, seats, "counted", seats.counted)
        for got in (([{"stem": "builders", "order": "wo1", "agent": "a", "type": "builder", "id": "i", "since": NOW}], [], None), ([], [], "unreadable")):
            with self.subTest(got=got):
                seats.counted = lambda config: got
                self.minutes(0, 0)
                self.stopped()
                self.minutes(2, 8, 2)
                self.assertEqual((self.told(), self.restarts()), ([], []))
                self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s2", session_t0=NOW - HOUR)
                self.minutes(10, 30, 2)
                self.assertEqual(self.restarts(), [])

    def test_one_not_looked_at_has_not_come_back(self):
        self.minutes(0, 0)
        self.stopped(state="stale")
        self.comes_up = True
        self.minutes(1, 18)
        self.assertEqual(len(self.restarts()), 1)
        self.began = NOW + 18 * MIN
        self.lane("builders", state="stale", ctx=1000, last_call=NOW + 18 * MIN)
        self.minutes(19, 40)
        self.assertEqual((len(self.letters("issues")), len(self.found("room down"))), (1, 1))
        self.gate = True
        self.minutes(41, 60)
        self.gate = False
        self.minutes(61, 70)
        self.assertTrue(self.rw.given_up(self.config(), "builders"))
        self.assertEqual(len(self.letters("issues")), 1)

    def two_stuck(self):
        """builders and smiths stuck, and smiths goes on while builders is started."""
        import theloop
        oid = self.order("beta", "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": NOW - HOUR}, "smiths": {"up": NOW - HOUR}})
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), stuck={
            s: {"order": "x", "session": "s", "at": NOW} for s in ("builders", "smiths")}))
        lane = {"state": "idle", "own_state": "idle", "session": "s", "subs_running": 0, "last_call": NOW - HOUR}
        return theloop, {"builders": lane, "smiths": lane}

    def test_one_that_went_on_while_another_was_started_is_left_alone(self):
        theloop, lanes = self.two_stuck()
        reads = [lanes, dict(lanes, smiths=dict(lanes["smiths"], state="working", own_state="working", last_call=NOW + MIN))]
        self.addCleanup(setattr, theloop, "read_lanes", theloop.read_lanes)
        theloop.read_lanes = lambda config, now: reads.pop(0) if len(reads) > 1 else reads[0]
        self.rw.room_pass(self.config(), NOW, running=lambda s: True, holding=lambda: False)
        self.assertEqual(self.ended, ["builders"])

    def test_a_gate_that_shuts_during_the_turn(self):
        _, lanes = self.two_stuck()
        self.gate = True
        self.rw.room_pass(self.config(), NOW, lanes=lanes, running=lambda s: True, holding=lambda: False)
        self.assertEqual((self.ended, self.launched), ([], []))

    def test_a_watcher_told_to_look_seldom(self):
        import places
        self.addCleanup(setattr, places, "GAP", places.GAP)
        places.GAP = 1200                               # factory watch --every 600
        self.minutes(0, 0)
        self.stopped()
        self.minutes(10, 30, 10)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_room_its_owner_reads_is_not_typed_into(self):
        self.minutes(0, 0)
        self.watched_by = True
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual(self.told(), [])
        self.minutes(10, 14, 2)
        self.assertEqual(len(self.told()), 1, "after board.stopped_minutes, as ever")


class TheFourthReview(D.Rooms):
    stopped, told, found = TheFirstReview.stopped, TheFirstReview.told, TheFirstReview.found

    def test_a_room_its_owner_put_in_the_background(self):
        import agentup
        self.addCleanup(setattr, self.floor, "session_holds", self.floor.session_holds)
        self.minutes(0, 0)
        for self.holds in (agentup.STOPPED, agentup.OTHER):
            self.floor.session_holds = lambda config, stem: self.holds
            self.stopped(state="stale")
            self.minutes(2, 40, 2)
            self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))

    def test_its_places_are_its_own_once_it_is_started(self):
        import theloop
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 2)
        self.assertIn("builders", theloop.read_state(self.config()).get("down") or {})
        self.minutes(3, 3)
        self.assertEqual(len(self.restarts()), 1)
        loop = theloop.read_state(self.config())
        self.assertNotIn("builders", loop.get("down") or {})
        self.assertNotIn("builders", loop.get("aside") or [])

    def test_one_in_line_for_a_place_keeps_its_session(self):
        import theloop
        other = self.order("alpha", "builders")
        self.board.pick(self.vault, other, "builders", NOW)
        self.addCleanup(setattr, theloop, "in_line", theloop.in_line)
        theloop.in_line = lambda config: {"builders": {other}}
        self.addCleanup(setattr, theloop, "not_in_line", theloop.not_in_line)
        theloop.not_in_line = lambda config, picked, stem, line: [o for o in picked if o != other]
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual((self.told(), self.restarts()), ([], []))

    def test_a_long_call_that_is_no_command(self):
        """The monitor calls a turn with a call under way "working", and one it hears nothing of "stale"."""
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(0, 58, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(60, 62, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_shell_that_came_up_with_claude_is_no_command(self):
        import importlib
        import tempfile
        import agentup
        commands = importlib.util.spec_from_file_location("agentup_as_built", agentup.__file__)
        built = importlib.util.module_from_spec(commands)
        commands.loader.exec_module(built)
        tick = os.sysconf("SC_CLK_TCK")
        built.panes = lambda tmux="tmux": {"s": [10]}
        built._claude = lambda pid, name, proc: name == "claude"
        for began, said in ((3, False), (60, True)):
            with tempfile.TemporaryDirectory() as proc:
                for pid, parent, name, at in ((10, 1, "bash", 0), (11, 10, "claude", 100), (12, 11, "bash", 100 + began)):
                    os.makedirs(os.path.join(proc, str(pid)))
                    with open(os.path.join(proc, str(pid), "stat"), "w") as h:
                        h.write("%d (%s) S %d %s %d 0" % (pid, name, parent, " ".join("0" * 17), at * tick))
                self.assertIs(built.commands("s", proc=proc), said)

    def test_a_gate_shut_for_a_turn_or_two(self):
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertEqual(len(self.told()), 1)
        self.gate = True
        self.minutes(4, 4)
        self.gate = False
        self.minutes(6, 6)
        self.assertEqual(self.restarts(), [])
        self.minutes(8, 8)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_turn_that_stands_still_while_the_gate_was_shut_a_moment(self):
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(0, 12, 2)
        self.gate = True
        self.minutes(14, 14)
        self.gate = False
        self.minutes(16, 30, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(32, 32)
        self.assertEqual(len(self.restarts()), 1)


class TheFifthReview(D.Rooms):
    stopped, told, found = TheFirstReview.stopped, TheFirstReview.told, TheFirstReview.found

    def test_the_watchers_own_loop_says_the_gate_was_shut(self):
        """It takes another way than turn() under a shut gate, and --once a third: all three go through offers_back."""
        import fleetwatch
        fleetwatch.offers_back(self.config(), NOW + 30)
        self.assertTrue(self.rw.shut_since(self.config(), NOW))
        self.assertFalse(self.rw.shut_since(self.config(), NOW + 30))

    def test_a_halt_during_anothers_start_leaves_the_rest(self):
        import halt
        self.up = list(self.up) + ["smiths"]
        oid = self.order("beta", "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.lane("smiths", state="stale", ctx=20000, last_call=NOW, session="s2", session_t0=NOW - HOUR)
        self.stopped(state="stale")
        self.minutes(0, 14, 2)
        was, real = self.floor.session_start, halt.door
        self.addCleanup(setattr, halt, "door", real)

        def start(config, stem, prompt, **more):
            halt.door = lambda config: "the factory is halted"
            return was(config, stem, prompt, **more)
        self.floor.session_start = start
        self.minutes(16, 16)
        self.assertEqual(self.ended, ["builders"])

    def test_a_turn_that_stands_still_with_one_in_line(self):
        import seats
        self.addCleanup(setattr, seats, "counted", seats.counted)
        seats.counted = lambda config: ([], [{"stem": "builders", "order": "wo1"}], None)
        self.minutes(0, 0)
        self.stopped(state="stale")
        self.minutes(2, 40, 2)
        self.assertEqual(self.restarts(), [])

    def test_where_no_subagent_is_counted_no_live_room_is_restarted(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("most = 24", "most = 0", 1))
        self.assertEqual(self.config().places["most"], 0)
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual((self.told(), self.restarts()), ([], []))

    def test_on_a_mac_when_a_process_began_is_read_from_ps(self):
        import tempfile
        import agentup
        with tempfile.TemporaryDirectory() as d:
            ps = os.path.join(d, "ps")
            with open(ps, "w") as h:
                h.write("#!/bin/sh\ncase $4 in 11) echo 'Fri Jan  1 06:00:00 2027';; 12) echo 'Fri Jan  1 06:00:04 2027';; 13) echo 'Fri Jan  1 06:09:00 2027';; esac\n")
            os.chmod(ps, 0o755)
            self.assertEqual([agentup._with(11, n, os.path.join(d, "no-proc"), ps) for n in (12, 13, 14)], [True, False, False])


if __name__ == "__main__":
    unittest.main()
