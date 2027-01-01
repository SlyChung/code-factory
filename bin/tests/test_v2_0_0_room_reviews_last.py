#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): what the reviews of bin/roomwatch.py found, most of it a healthy room taken as stuck. The factory is test_v2_0_0_room_down's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_reviews_last.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_room_down as D  # noqa: E402
import test_v2_0_0_room_left_alone as A  # noqa: E402

NOW, MIN, HOUR = D.NOW, D.MIN, D.HOUR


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


class TheTwelfthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def reported(self):
        rec = self.board.load(self.vault)
        rec.orders[self.wo]["status"] = "reported"
        self.addCleanup(setattr, self.board, "load", self.board.load)
        self.board.load = lambda vault: rec

    def test_one_whose_turn_ended_unheard_of_the_monitor(self):
        """Its lane stays "stale", then "offline"; its Stop hook says the turn is over."""
        import theloop
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        self.reported()
        self.minutes(0, 0)
        theloop.turn_ended = lambda config, stem: NOW + 3 * MIN if stem == "builders" and self.now >= NOW + 3 * MIN else None
        self.stopped(state="stale")
        self.minutes(2, 6, 2)
        self.stopped(state="offline", session=None)
        self.minutes(8, 30, 2)
        self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))

    def test_a_turn_begun_since_that_hangs(self):
        import theloop
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        theloop.turn_ended = lambda config, stem: NOW - MIN if stem == "builders" else None
        self.stopped()
        self.minutes(0, 0)
        self.stopped(state="stale", last_call=NOW - 5 * MIN)
        self.minutes(2, 18, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_one_started_again_whose_first_turn_never_begins(self):
        """claude stands at a login: its process runs, and nothing else does."""
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 3)
        self.assertEqual(len(self.restarts()), 1)
        self.lane("builders", state="offline", ctx=0, last_call=NOW)
        self.minutes(4, 7)
        self.assertEqual(self.letters("issues"), [])
        self.minutes(8, 14, 2)
        self.assertEqual((len(self.restarts()), len(self.letters("issues")), len(self.found("room down"))), (1, 1, 1))

    def tell(self, state, now, stem):
        """One pass in which a room's start fails. -> whether letters went."""
        told = []
        self.why = self.floor.START_FAILED
        self.rw._write(self.config(), dict(state, **{"*": {"t": now}, stem: {"up": now - HOUR, "down": now - 5 * MIN}}))
        self.rw.room_pass(self.config(), now, lanes={}, running=lambda s: s != stem, holding=lambda: False,
                          tell=lambda config, stem, failed, now, letters=True: told.append(letters))
        return told, self.rw.read(self.config())

    def test_one_told_to_nobody_does_not_renew_the_hour(self):
        first, state = self.tell({}, NOW, "builders")
        self.assertEqual(first, [True])
        second, state = self.tell(state, NOW + 50 * MIN, "smiths")
        self.assertEqual(second, [False])
        third, state = self.tell(state, NOW + 100 * MIN, "masons")
        self.assertEqual(third, [True])

    def test_one_whose_line_is_disputed_each_time(self):
        import typist
        self.addCleanup(setattr, typist, "send", typist.send)
        self.addCleanup(setattr, typist, "read_ledger", typist.read_ledger)
        self.minutes(0, 0)
        self.stopped()
        typist.send = lambda config, stem, *a, **k: (typist.DISPUTED, "the box reads empty")
        typist.read_ledger = lambda config, stem: {"typed": self.now, "unsent": {"outcome": typist.DISPUTED, "hash": "x"}}
        self.minutes(2, 6, 2)
        self.assertEqual(len(self.restarts()), 1)

    def test_health_that_cannot_be_written_keeps_no_letter_back(self):
        self.addCleanup(setattr, self.floor, "find", self.floor.find)
        self.floor.find = lambda *a, **k: (_ for _ in ()).throw(OSError("full"))
        self.assertIn("health: OSError", self.rw._tell(self.config(), "builders", "it is down", NOW))
        self.assertEqual(len(self.letters("issues")), 1)


class TheThirteenthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_one_whose_subagent_has_just_ended(self):
        import seats
        self.addCleanup(setattr, seats.count, "read", seats.count.read)
        one = seats.count.remembered({"stem": "builders", "agent": "a1"}, None, None, NOW + 2 * MIN - 20)      # as the hook keeps it
        seats.count.read = lambda config: {"running": [], "waiting": [], "ended": [one]}
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertEqual(self.told(), [])
        self.minutes(4, 4)
        self.assertEqual(len(self.told()), 1)

    def test_one_whose_turn_has_just_ended(self):
        import theloop
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        theloop.turn_ended = lambda config, stem: NOW + 2 * MIN - 20 if stem == "builders" else None
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertEqual(self.told(), [])
        self.minutes(4, 4)
        self.assertEqual(len(self.told()), 1)

    def test_a_start_counts_from_when_it_was_made(self):
        import time
        was, self.late = time.monotonic, 0
        self.addCleanup(setattr, time, "monotonic", was)
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 2)
        time.monotonic = lambda: was() + self.late
        start = self.floor.session_start

        def slow(config, stem, prompt, **more):
            self.late += 240
            return start(config, stem, prompt, **more)
        self.floor.session_start = slow
        self.minutes(3, 3)
        e = self.rw.read(self.config())["builders"]
        self.assertEqual([round((t - NOW) / MIN) for t in (e["up"], e["begun"][0], e["tries"][-1])], [3, 7, 7])

    def test_a_stuck_one_the_owner_is_restarting(self):
        at = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(at, exist_ok=True)
        with open(os.path.join(at, "builders.restarting"), "w") as h:
            h.write("%d-%d" % (NOW, os.getpid()))
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 8, 2)
        self.assertEqual((self.restarts(), "builders" in self.ended), ([], False))


class TheFourteenthReview(D.Rooms):
    stopped, told, found = A.TheFirstReview.stopped, A.TheFirstReview.told, A.TheFirstReview.found

    def test_one_just_started_when_the_gate_shuts(self):
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 3)
        self.assertEqual(len(self.restarts()), 1)
        self.lane("builders", state="offline", ctx=0, last_call=NOW)
        self.gate = True
        self.minutes(4, 30, 2)
        self.gate = False
        self.minutes(32, 34, 2)
        self.assertEqual(self.letters("issues"), [])
        self.minutes(36, 38, 2)
        self.assertEqual(len(self.letters("issues")), 1)

    def test_a_subagent_that_ends_during_the_pass(self):
        import seats
        self.addCleanup(setattr, seats.count, "read", seats.count.read)
        one = seats.count.remembered({"stem": "builders", "agent": "a1"}, None, None, NOW + 2 * MIN + 8)
        seats.count.read = lambda config: {"running": [], "waiting": [], "ended": [one]}
        self.minutes(0, 0)
        self.stopped()
        self.minutes(2, 2)
        self.assertEqual(self.told(), [])

    def test_one_whose_start_line_is_owed(self):
        import theloop
        self.minutes(0, 0)
        self.stopped()
        theloop.write_state(self.config(), dict(theloop.read_state(self.config()), starts_owed={
            "builders": {"at": NOW, "why": "past its cap", "since": NOW, "old": "s1", "cleared": NOW}}))
        self.minutes(2, 2)
        self.assertEqual(self.told(), [])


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
        self.rw._write(self.config(), {"*": {"t": NOW}, "builders": {"up": NOW - HOUR, "tries": [NOW - 30 * MIN], "failing": NOW - 30 * MIN,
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


if __name__ == "__main__":
    unittest.main()
