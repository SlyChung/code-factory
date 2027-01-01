#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): what the reviews of bin/roomwatch.py found, most of it a healthy room taken as stuck. The factory is test_v2_0_0_room_down's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_at_work.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_room_down as D  # noqa: E402
import test_v2_0_0_room_left_alone as A  # noqa: E402

NOW, MIN, HOUR = D.NOW, D.MIN, D.HOUR


class TheFourthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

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
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.lanes["builders"]["in_call"] = True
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
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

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


class TheSixthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_a_turn_the_monitor_still_calls_working_with_no_call_under_way(self):
        """Its lane is written at an event alone, so one that hangs stays "working"."""
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.lanes["builders"]["in_call"] = False
        self.minutes(0, 14, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(16, 16)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_a_line_has_just_gone_into(self):
        import typist
        self.minutes(0, 0)
        self.stopped(state="stale")
        self.minutes(2, 14, 2)
        self.addCleanup(setattr, typist, "read_ledger", typist.read_ledger)
        ledger = typist.read_ledger
        typist.read_ledger = lambda config, stem: dict(ledger(config, stem), typed=NOW + 17 * MIN - 5)
        self.minutes(17, 17)
        self.assertEqual((self.restarts(), self.ended), ([], []))
        self.minutes(19, 19)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_with_words_waiting_in_its_box(self):
        import typist
        self.addCleanup(setattr, typist, "box", typist.box)
        self.minutes(0, 0)
        self.stopped(state="stale")
        typist.box = lambda pane: "wait, first look at"
        self.minutes(2, 20, 2)
        self.assertEqual(self.restarts(), [])

    def test_the_time_near_its_cap_when_a_new_session_is_past_it_too(self):
        import theloop
        import typist
        self.give(3)
        self.lane("builders", state="working", ctx=200000, last_call=NOW)
        self.minutes(0, 6, 2)
        self.addCleanup(setattr, typist, "new_session", typist.new_session)
        self.addCleanup(setattr, typist, "stamped", typist.stamped)
        typist.new_session, typist.stamped = (lambda *a: True), (lambda *a: 0)
        self.lane("builders", state="working", ctx=200000, last_call=NOW + 8 * MIN)
        self.minutes(8, 8)
        typist.new_session = lambda *a: False
        self.minutes(10, 10)
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 10 * MIN), {"builders": 10 * MIN})

    def test_an_alarm_that_failed_is_said(self):
        import fleetwatch
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("[watch]\n", "[watch]\nalarm_cmd = [\"false\"]\n") if "[watch]\n" in text else text + "\n[watch]\nalarm_cmd = [\"false\"]\n")
        self.assertRegex(self.rw._tell(self.config(), "builders", "it is down", NOW), "not told: alarm: ")
        self.assertEqual([e["ok"] for e in fleetwatch.read_log(self.config(), NOW) if e.get("kind") == "alarm_cmd"], [False])


class TheSeventhReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_one_that_takes_no_line(self):
        import typist
        self.addCleanup(setattr, typist, "send", typist.send)
        self.addCleanup(setattr, typist, "box", typist.box)
        self.minutes(0, 0)
        self.stopped()
        typist.send = lambda config, stem, *a, **k: (typist.BUSY, "its last line is still unsent")
        typist.box = lambda pane: "factory board jobs builders"
        self.addCleanup(setattr, typist, "own", typist.own)
        typist.own = lambda found: True
        self.minutes(2, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(4, 6, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_turn_that_stands_still_before_its_first_pick(self):
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "open"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.lanes["builders"]["in_call"] = False
        self.minutes(0, 16, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_the_places_of_one_whose_restart_did_not_take_are_lent(self):
        import places
        self.give(3)
        e = {"up": NOW - HOUR, "tries": [NOW - 5 * MIN], "failing": NOW, "told": NOW}
        wants = []
        for tries in ([NOW - 5 * MIN], [NOW - 30 * MIN]):
            self.rw._write(self.config(), {"*": {"t": NOW}, "builders": dict(e, tries=tries)})
            wants.append(places.share(self.config(), self.board.load(self.vault), 3, NOW)["wants"]["builders"])
        self.assertEqual(wants, [1, 0], "not for a while after a try")

    def test_one_cause_that_stops_each_room_is_told_once(self):
        import theloop
        oid = self.order("beta", "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        up = {"up": NOW - 20 * MIN, "tries": [NOW - 20 * MIN]}
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": dict(up), "smiths": dict(up)})
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), stuck={
            "builders": {"order": self.wo, "session": "s"}, "smiths": {"order": oid, "session": "s"}}))
        lane, told = {"state": "idle", "own_state": "idle", "session": "s", "subs_running": 0, "last_call": NOW - HOUR}, []
        self.began = NOW - 20 * MIN
        self.rw.room_pass(self.config(), NOW, lanes={"builders": dict(lane), "smiths": dict(lane)}, running=lambda s: True, holding=lambda: False,
                          tell=lambda config, stem, failed, now, letters=True: told.append((stem, letters)))
        self.assertEqual(sorted(t for t in told if t[0] in ("builders", "smiths")), [("builders", True), ("smiths", False)])

    def test_a_long_call_the_monitor_forgot(self):
        """It closes a session it hears nothing of for half an hour, and its lane then says neither a session nor a call."""
        self.sessions = True
        self.lane("builders", state="working", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.lanes["builders"]["in_call"] = True
        self.minutes(0, 28, 2)
        self.lane("builders", state="offline", ctx=20000, last_call=NOW, session=None)
        self.lanes["builders"]["in_call"] = False
        self.minutes(30, 58, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(60, 60)
        self.assertEqual(len(self.restarts()), 1)


class TheEighthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_one_at_its_prompt_the_monitor_hears_nothing_of(self):
        self.stopped()
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "reported"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec
        self.minutes(0, 2, 2)
        self.stopped(state="offline", session=None)
        self.minutes(4, 40, 2)
        self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))

    def test_one_whose_prompt_waits_for_the_owner(self):
        import typist
        self.addCleanup(setattr, typist, "send", typist.send)
        self.addCleanup(setattr, typist, "at_prompt", typist.at_prompt)
        typist.at_prompt = lambda config, stem: stem == "builders"
        typist.send = lambda config, stem, *a, **k: (typist.UNREAD, "a question or a prompt waits")
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual(self.restarts(), [])
        self.stopped(state="working")
        self.lanes["builders"]["in_call"] = False
        self.minutes(10, 30, 2)
        self.assertEqual(self.restarts(), [])

    def test_one_in_a_housekeeping_run(self):
        import housekeep
        self.addCleanup(setattr, housekeep, "open_run", housekeep.open_run)
        self.runs = True
        housekeep.open_run = lambda config, stem: ("alpha", {"room": stem}) if stem == "builders" and self.runs else None
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.minutes(0, 18, 2)
        self.assertEqual(self.restarts(), [], "standing still")
        self.goes()
        self.minutes(20, 26, 2)
        self.assertEqual(self.restarts(), [], "its session gone")
        self.assertIn("its housekeeping run is open", str(self.results))
        self.runs = False                         # the loop puts a run back after housekeeping.minutes
        self.minutes(28, 28)
        self.assertEqual(len(self.restarts()), 1)


class TheNinthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_one_the_owner_is_restarting_with_others(self):
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        mark = os.path.join(at, "builders.restarting")
        self.minutes(0, 0)
        with open(mark, "w") as h:
            h.write("%d-%d" % (NOW + MIN, os.getpid()))
        self.goes()
        self.minutes(2, 8, 2)
        self.assertEqual(self.restarts(), [])
        with open(mark, "w") as h:                # ended before its time: its process is gone
            h.write("%d-%d" % (NOW + MIN, 2 ** 22 + 1))
        self.minutes(10, 10)
        self.assertEqual(len(self.restarts()), 1)

    def test_a_restart_leaves_its_mark_while_it_runs(self):
        import subprocess
        up = os.path.join(os.path.dirname(HERE), "factory-up")
        with open(up) as h:
            body = h.read()
        fn = body[body.index("cmd_restart() {"):]
        fn = fn[:fn.index("\n}\n") + 3]
        at = os.path.join(self.root, "launch")
        os.makedirs(at)
        r = subprocess.run(["bash", "-c", 'LAUNCH_DIR=%s; die() { exit 1; }; read_asked() { :; }; put() { echo "$2" > "$1"; }; sleep() { :; }\n'
                            'selected() { printf "%%s\\tx\\n" "$@"; }\n'
                            'cmd_down() { ls "$LAUNCH_DIR"; }; cmd_up() { ls "$LAUNCH_DIR"; return 3; }\n%s\ncmd_restart a b' % (at, fn)],
                           capture_output=True, text=True)
        self.assertEqual((r.stdout.split(), r.returncode, os.listdir(at)), (["a.restarting", "b.restarting"] * 2, 3, []))

    def test_a_factory_that_is_down_is_near_no_cap(self):
        import theloop
        self.give(3)
        self.lane("builders", state="working", ctx=200000, last_call=NOW)
        self.minutes(0, 6, 2)
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 60 * HOUR), {"builders": 6 * MIN})
        self.lane("builders", state="working", ctx=200000, last_call=NOW + 60 * HOUR)
        self.minutes(3600, 3602, 2)
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + 60 * HOUR + 2 * MIN), {"builders": 8 * MIN})

    def test_a_line_that_did_not_go_in_once_is_forgotten(self):
        import typist
        self.addCleanup(setattr, typist, "send", typist.send)
        real = typist.send
        fails = lambda config, stem, *a, **k: (typist.HELD, "")                                   # noqa: E731
        self.minutes(0, 0)
        self.stopped()
        typist.send = fails
        self.minutes(2, 2)
        typist.send = real
        self.minutes(4, 4)
        self.assertEqual(len(self.told()), 1)
        self.stopped(last_call=NOW + 4 * MIN + 20)
        typist.send = fails
        self.minutes(6, 14, 2)
        self.assertEqual(len(self.restarts()), 1)


class TheTenthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def left(self, reads):
        """Told of its order long before, it is told again before it is taken as stuck."""
        self.minutes(0, 0)
        self.stopped()
        self.watched_by, self.command = reads, not reads
        self.minutes(2, 20, 2)
        before = len(self.told())
        self.watched_by = self.command = False
        self.minutes(22, 22)
        self.assertEqual((self.restarts(), len(self.told())), ([], before + 1))
        self.minutes(24, 26, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_its_owner_has_just_left(self):
        self.left(True)

    def test_one_whose_long_command_has_just_ended(self):
        self.left(False)

    def test_one_its_owner_has_just_left_in_a_turn(self):
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
        self.watched_by = True
        self.minutes(0, 20, 2)
        self.watched_by = False
        self.minutes(22, 34, 2)
        self.assertEqual(self.restarts(), [])
        self.minutes(36, 38, 2)
        self.assertEqual(len(self.restarts()), 1)


class TheEleventhReview(D.Rooms):
    def test_a_time_near_the_cap_written_twice_counts_once(self):
        """A pass that fails after the row is written writes it again at the next, with a later end."""
        import theloop
        at = theloop.near_cap_path(self.config())
        os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(at, "w") as h:
            for a, b in ((0, 10), (0, 12), (0, 14), (20, 25)):
                h.write('{"agent": "builders", "from": %d, "t": %d}\n' % (NOW + a * MIN, NOW + b * MIN))
        self.assertEqual(theloop.near_cap(self.config(), NOW - HOUR, NOW + HOUR), {"builders": 19 * MIN})


if __name__ == "__main__":
    unittest.main()
