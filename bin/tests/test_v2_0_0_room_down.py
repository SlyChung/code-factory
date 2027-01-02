#!/usr/bin/env python3
"""v2.0.0 (part 4, K6): a room's agent that is dead or stuck is started again with its orders (bin/roomwatch.py), through the watcher's own turn,
a minute apart. The stand-in tmux says which sessions are up; the starts are recorded, and a session is up again when the test says it came.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_room_down.py'
"""
import os
import sys
import time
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
        self.rw, self.floor, self.fleetagent = roomwatch, floor, fleetagent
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
                if stem == "builders":                 # tmux's own time of it
                    self.began = self.now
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

    def test_one_it_cannot_start_is_the_millwright_s_to_hear_of(self):
        self.assertFalse(self.rw.has_it(self.config(), "builders", self.now), "never seen up")
        self.minutes(0, 1)
        self.goes()
        self.no_env = "its environment is being built"
        self.minutes(2, 5)
        self.assertEqual((self.restarts(), self.rw.has_it(self.config(), "builders", self.now)), ([], False))
        self.no_env = None
        self.minutes(6, 7)
        has = lambda after=0: self.rw.has_it(self.config(), "builders", self.now + after)          # noqa: E731
        self.assertEqual((len(self.restarts()), has(), has(HOUR)), (1, True, False), "and not while it takes no look")
        self.rw.shut(self.config(), self.now + HOUR)
        self.assertTrue(has(HOUR + MIN), "a shut gate: it has it once that opens")
        self.minutes(48 * 60, 48 * 60)
        self.assertEqual((has(MIN), has(HOUR)), (True, False), "the first look after two days has no such pace")
        import fleetfresh

        def breaks(*a, **k):
            raise ValueError("no record")
        fleetfresh.no_environment = breaks
        self.goes()
        self.minutes(8, 10)
        self.assertFalse(has(), "its look fails")

    def test_a_look_that_failed_once_makes_no_idle_room_the_millwright_s(self):
        import fleetfresh
        import theloop
        self.up = ["builders"]
        self.minutes(0, 1)
        self.goes()
        self.minutes(2, 2)
        c = self.config()
        was, fleetfresh.no_environment = fleetfresh.no_environment, lambda *a, **k: 1 / 0
        self.minutes(5, 5)
        self.assertFalse(self.rw.has_it(c, "builders", self.now))
        fleetfresh.no_environment = was
        for n, v in (("work_on_list", lambda *a: []), ("read_state", lambda c: {"idle": {"builders": {}}})):
            self.addCleanup(setattr, theloop, n, getattr(theloop, n))
            setattr(theloop, n, v)
        import places
        self.addCleanup(setattr, places, "busy", places.busy)
        places.busy = lambda *a: []
        self.rw.room_pass(c, self.now + MIN)
        self.assertTrue(self.rw.has_it(c, "builders", self.now + MIN))

    def test_one_down_with_a_terminal_left_open_on_it_is_the_millwright_s_to_hear_of(self):
        self.up = ["builders"]
        self.minutes(0, 1)
        self.goes()
        self.watched_by = True
        self.minutes(2, 8)
        self.assertEqual((self.restarts(), self.rw.has_it(self.config(), "builders", self.now)), ([], False))

    def test_one_given_up_on_that_works_is_not_down_to_the_millwright(self):
        import agentup
        import restarts
        import theloop
        c = self.config()
        session = c.session("builders")
        for m, n, v in ((agentup, "states", lambda: {session: agentup.CLAUDE}), (self.fleetagent, "tmux_sessions", lambda: {session}), (theloop, "turn_worked", lambda c, s: self.worked)):
            self.addCleanup(setattr, m, n, getattr(m, n))
            setattr(m, n, v)
        self.worked = NOW - HOUR
        claude, agentup.states = agentup.states, lambda: {session: agentup.IDLE}
        for self.watched_by in (True, False):
            self.assertEqual(restarts.agent_down(c, "builders", NOW), ("no claude runs in its session", self.watched_by))
        agentup.states = claude
        self.rw._write(c, {"builders": {"up": NOW - HOUR, "failing": NOW - 10 * MIN}})
        down = ("the watcher started it again, and that did not take", False)
        self.assertEqual(restarts.agent_down(c, "builders", NOW), down)
        for self.began, is_down in ((NOW - 5 * MIN, (None, False)), (NOW - 11 * MIN, down)):
            self.assertEqual(restarts.agent_down(c, "builders", NOW), is_down, "a later try brought it up")
        self.began = NOW - HOUR
        self.worked = NOW - MIN
        self.assertEqual(restarts.agent_down(c, "builders", NOW), (None, False))
        self.worked = NOW - HOUR
        self.watched_by = True
        self.assertEqual(restarts.agent_down(c, "builders", NOW), (down[0], True), "its owner reads it")
        self.watched_by, self.command = False, True
        self.assertEqual(restarts.agent_down(c, "builders", NOW), down, "a server it left running")
        self.worked, ended = NOW - MIN, NOW - 30
        self.addCleanup(setattr, theloop, "turn_ended", theloop.turn_ended)
        theloop.turn_ended = lambda c, s: ended
        self.assertEqual(restarts.agent_down(c, "builders", NOW), down, "its turn is over since")
        ended = NOW - HOUR
        self.addCleanup(setattr, theloop, "read_state", theloop.read_state)
        theloop.read_state = lambda c: {"stopped_found": {"builders": self.wo}, "stopped_looked": NOW - 20}
        self.assertEqual(restarts.agent_down(c, "builders", NOW), down, "the loop found it stopped since")
        self.worked = NOW - 10
        self.assertEqual(restarts.agent_down(c, "builders", NOW), (None, False))
        self.worked = NOW - HOUR
        theloop.read_state = lambda c: {}
        self.addCleanup(setattr, restarts, "lanes_now", restarts.lanes_now)
        restarts.lanes_now = lambda c, now: {"builders": {"state": "working", "session": "x", "in_call": self.call, "last_call": self.called}}
        self.rw._write(c, {"builders": {"up": NOW - HOUR, "failing": NOW - 50 * MIN}})
        for self.call, self.called, is_down in ((True, NOW - 20 * MIN, (None, False)), (False, NOW - 20 * MIN, down), (True, NOW - 55 * MIN, down)):
            self.assertEqual(restarts.agent_down(c, "builders", NOW), is_down, "a call under way")
        was, restarts.lanes_now = restarts.lanes_now, lambda c, now: {"builders": {"state": "offline", "session": None, "in_call": False, "last_call": NOW - 35 * MIN}}
        for call, is_down in ((True, (None, False)), (False, down)):
            self.rw._write(c, {"builders": {"up": NOW - HOUR, "failing": NOW - 50 * MIN, "still": {"sig": ["x", NOW - 35 * MIN, None], "since": NOW - 35 * MIN, "call": call}}})
            self.assertEqual(restarts.agent_down(c, "builders", NOW), is_down, "a call the monitor has forgotten")
        restarts.lanes_now = was
        import typist
        self.addCleanup(setattr, typist, "at_prompt", typist.at_prompt)
        typist.at_prompt = lambda c, s: True
        self.assertEqual(restarts.agent_down(c, "builders", NOW), (down[0], True), "a prompt is its owner's to answer")
        typist.at_prompt = lambda c, s: False
        seats = self.seats()
        seats.counted = lambda config: ([], [], "no count")
        self.assertEqual(restarts.agent_down(c, "builders", NOW), down, "a count nobody can read says nothing")
        import fleetwatch
        self.addCleanup(setattr, fleetwatch, "silent_agents", fleetwatch.silent_agents)
        restarts.lanes_now = lambda c, now: {"builders": {"state": "idle", "session": "x", "last_call": self.worked}}
        ended = NOW - 20 * MIN
        for tidy, since, silent, is_down in ((False, NOW - 21 * MIN, (), (None, False)), (True, NOW - 21 * MIN, (), down), (False, NOW - 19 * MIN, (), down), (False, NOW - 21 * MIN, ("builders",), down)):
            seats.counted = lambda config: ([], [{"stem": "builders", "order": None, "since": since, "tidy": tidy}], None)
            fleetwatch.silent_agents = lambda config, now: silent
            self.assertEqual(restarts.agent_down(c, "builders", NOW), is_down, "it stands in line for a place")
        seats.counted = lambda config: ([], [], None)
        self.rw._write(c, {"builders": {"up": NOW - HOUR}})
        for silent, found, why in ((("builders",), {}, "it does not answer"), ((), {"builders": self.wo}, "it stopped in the middle of an order")):
            fleetwatch.silent_agents = lambda config, now: silent
            theloop.read_state = lambda c: {"stopped_found": found}
            for self.watched_by in (True, False):
                self.assertEqual(restarts.agent_down(c, "builders", NOW), (why, self.watched_by), "its owner has it open")
        fleetwatch.silent_agents = lambda config, now: ()
        c.agents["inspector"] = dict(c.agents["readers"], type="inspector")
        self.fleetagent.tmux_sessions = lambda: {c.session("inspector")}
        agentup.states = lambda: {c.session("inspector"): agentup.CLAUDE}
        theloop.read_state = lambda c: {"stopped_found": {"inspector": self.wo}}
        restarts.lanes_now = lambda c, now: {"inspector": {"state": "idle", "session": "x", "last_call": NOW - HOUR}}
        for runs, is_down in (([], ("it stopped in the middle of an order", False)), ([{"stem": "inspector", "agent": "a1", "since": NOW - 20 * MIN}], (None, False))):
            seats.counted = lambda config: (runs, [{"stem": "inspector", "order": None, "since": NOW - HOUR}], None)
            self.assertEqual(restarts.agent_down(c, "inspector", NOW), is_down, "a checker of the inspector's in a long suite")
        seats.counted = lambda config: ([], [], "no count")
        for self.command, is_down in ((True, (None, False)), (False, ("it stopped in the middle of an order", False))):
            self.assertEqual(restarts.agent_down(c, "inspector", NOW), is_down, "no count, and a command runs")
        self.fleetagent.tmux_sessions = lambda: {session}
        agentup.states = claude
        for ago in (MIN, 50 * MIN):
            seats.counted = lambda config: ([{"stem": "builders", "agent": "a1", "since": NOW - ago}], [], None)
            self.assertEqual(restarts.agent_down(c, "builders", NOW), (None, False), "one in a long command of its own too")

    def seats(self):
        import seats
        self.addCleanup(setattr, seats, "counted", seats.counted)
        return seats

    def test_a_whole_restart_waits_for_a_subagent_the_monitor_forgot(self):
        import halt
        import restarts
        seats = self.seats()
        self.lane("builders", state="idle", ctx=20000)
        for m, n, v in ((restarts, "lanes_now", lambda c, now: {s: {"state": "idle", "session": "x", "t": now} for s in c.agents}), (restarts, "up_now", lambda: {self.config().session("builders")}),
                        (self.rw, "just_ended", lambda *a: False), (halt, "sessions", lambda *a: {"idle": ["builders"], "working": [], "down": []})):
            self.addCleanup(setattr, m, n, getattr(m, n))
            setattr(m, n, v)
        runs = []
        seats.counted = lambda config: (runs, [], None)
        self.assertNotIn("builders", restarts.working_now(self.config())[0])
        now = time.time()
        runs.append({"stem": "builders", "agent": "a1", "since": now - 2 * HOUR})
        self.assertIn("builders", restarts.working_now(self.config())[0], "silent for long")
        runs[:] = [{"stem": "builders", "id": "i1", "agent": None, "since": now - 900}]
        self.assertNotIn("builders", restarts.working_now(self.config())[0], "one that never started")
        folder = os.path.join(self.root, "subagents")
        os.makedirs(folder)
        for finished, known in ((False, True), (True, False)):
            with open(os.path.join(folder, "agent-a7.meta.json"), "w") as h:
                h.write('{"toolUseId": "i1", "finished": %s}' % str(finished).lower())
            runs[:] = [{"stem": "builders", "id": "i1", "agent": None, "since": now - 900, "folder": folder}]
            self.assertEqual("builders" in restarts.working_now(self.config())[0], known, "one whose start was not heard")
        runs.clear()
        self.command = True
        self.assertIn("builders", restarts.working_now(self.config())[0], "a command of its own")
        self.command, seats.counted = False, lambda config: ([], [], "no count")
        self.assertIn("builders", restarts.working_now(self.config())[0], "what cannot be read runs")
        import places
        self.addCleanup(setattr, places, "enabled", places.enabled)
        places.enabled = lambda config: False
        self.assertIn("builders", restarts.working_now(self.config())[0], "nor is what is not counted over")
        self.addCleanup(setattr, places, "busy", places.busy)
        places.busy = lambda rec, stem: []
        self.assertNotIn("builders", restarts.working_now(self.config())[0], "it has nothing in work")

    def test_an_agent_whose_pick_a_whole_restart_refused_is_told_of_it_again_however_that_ended(self):
        import restarts
        import theloop
        c = self.config()
        restarts.begin(c, "settle", ["builders"])
        self.assertIn("starting the whole factory", theloop.pick_refused(c, "builders", self.wo))
        os.remove(restarts.restart_path(c))        # nothing was closed: the owner was typing somewhere
        state = dict(theloop.read_state(c), told={"builders": ["%s@1" % self.wo], "readers": ["x"]}, told_session={"builders": "s1"})
        theloop.write_state(c, state)
        seen = []
        self.addCleanup(setattr, theloop, "resolve_runs", theloop.resolve_runs)
        theloop.resolve_runs = lambda *a: seen.append(theloop.read_state(c))
        for _ in range(2):
            self.goes()
            self.turn(NOW)
        self.assertEqual((seen[0]["told"], seen[0]["told_session"]), ({"readers": ["x"]}, {}))
        self.assertEqual(os.listdir(restarts.at(c, "put-off")), [])

    def test_a_whole_restart_waits_for_the_second_reader_of_a_repair(self):
        import repair
        import restarts
        c, now = self.config(), time.time()
        for m, n, v in ((restarts, "up_now", lambda: {c.session("wright")}), (repair, "filed", lambda config: self.filed)):
            self.addCleanup(setattr, m, n, getattr(m, n))
            setattr(m, n, v)
        for state, at, waits in (("filed", now - MIN, ["wright"]), ("read", now - MIN, []), ("filed", now - 24 * HOUR, [])):
            self.filed = [{"id": "p1", "state": state, "filed_at": at}]
            self.assertEqual(restarts.subagents_of(c, now), waits, state)

    def test_a_restart_by_the_kit_says_where_each_order_s_work_is(self):
        import board
        import restarts
        rec = board.load(self.vault)
        rec.orders[self.wo] = dict(rec.orders[self.wo], copy={"space": "alpha", "name": self.wo, "at_once": 2})
        self.addCleanup(setattr, board, "load", board.load)
        board.load = lambda vault: rec
        said = restarts.go_on_prompt(self.config(), "builders")
        self.assertIn(os.path.join("alpha", self.wo), said)
        self.assertIn("The subagents you had are gone", said)
        self.assertNotIn("working copy", said)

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
        for n in range(20, 121, 25):
            self.minutes(n, n)
        self.comes_up, self.began = True, NOW + 145 * MIN
        self.minutes(145, 146)
        self.assertEqual((len(self.restarts()), len(self.letters("issues"))), (2, 1), "tried again after two hours, told once")
        self.assertTrue(self.rw.given_up(self.config(), "builders"), "up for a minute is not back yet")
        self.lane("builders", state="working", ctx=1000, last_call=NOW + 156 * MIN)
        self.minutes(155, 156)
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

    def test_one_the_millwright_had_started_again_meanwhile_is_not_ended_by_the_old_session_s_lane(self):
        self.minutes(0, 0)
        self.lane("builders", ctx=20000, session="s1", session_t0=NOW - HOUR)
        self.minutes(2, 2)
        self.began = NOW + 4 * MIN - 20
        self.minutes(4, 4)
        self.assertEqual(([s for s in self.ended if s == "builders"], self.restarts()), ([], []))

    def test_nor_by_how_long_the_old_session_stood_still(self):
        self.lane("builders", state="working", ctx=20000, session="s1", session_t0=NOW - HOUR, last_call=NOW)
        self.lanes["builders"]["in_call"] = False
        self.minutes(0, 14, 2)
        self.began = NOW + 16 * MIN - 20
        self.minutes(16, 16)
        self.assertEqual(([s for s in self.ended if s == "builders"], self.restarts()), ([], []))
        self.minutes(18, 34, 2)
        self.assertEqual(len(self.restarts()), 1, "its own standing still")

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
        self.lane("builders", state="stale", ctx=20000, last_call=NOW, session="s1", session_t0=NOW - HOUR)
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
