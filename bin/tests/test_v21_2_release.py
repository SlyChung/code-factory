#!/usr/bin/env python3
"""v21.2 (Release): every command the upgrade notes name exists, `factory monitor restart` among them (v20.6's and
v21's notes named it, and the first factory did not have it).

    python3 -m unittest discover -s bin/tests -p 'test_v21_2_release.py'
"""
import io
import json
import os
import re
import sys
import threading
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]


def section(release, title):
    with open(os.path.join(KIT, "CHANGELOG.md"), encoding="utf-8") as h:
        text = h.read()
    entry = text.split("\n## %s\n" % release, 1)[1].split("\n## ", 1)[0]
    return entry.split("\n### %s\n" % title, 1)[1].split("\n### ", 1)[0]


class TheNotes(unittest.TestCase):
    def test_every_command_the_upgrading_section_names_exists(self):
        import factorycli
        named = re.findall(r"`(factory [^`]+)`", section("v21.2", "Upgrading"))
        self.assertIn("factory monitor restart", named)
        for cmd in named:
            with self.subTest(cmd=cmd):
                self.assertIn(cmd.split()[1], factorycli.COMMANDS)
        self.assertIn("monitor restart", factorycli.USAGE)

    def test_factory_monitor_restart_ends_the_collector_s_session_and_starts_it_again(self):
        import factory_config
        import monitordevices
        import monitorwatch
        done = []
        old = (factory_config.load, monitorwatch.owner_restart, monitorwatch.session)
        self.addCleanup(lambda: (setattr(factory_config, "load", old[0]), setattr(monitorwatch, "owner_restart", old[1]),
                                 setattr(monitorwatch, "session", old[2])))
        cfg = types.SimpleNamespace(monitor={"enabled": True, "tmux_session": "toy-monitor"})
        factory_config.load = lambda *a, **k: cfg
        monitorwatch.owner_restart = lambda config: done.append(config) or None
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(monitordevices.main(["restart"], out, err), 0, err.getvalue())
        self.assertEqual(done, [cfg])
        self.assertIn("monitor restarted (toy-monitor)", out.getvalue())
        monitorwatch.owner_restart = lambda config: "tmux new-session failed (exit 1)"
        self.assertEqual(monitordevices.main(["restart"], out, err), 1)
        cfg.monitor["enabled"] = False
        self.assertEqual(monitordevices.main(["restart"], out, err), 2)
        self.assertIn("the monitor is off", err.getvalue())

    def test_the_owner_s_restart_gives_the_new_collector_its_start_before_the_watcher_judges_it(self):
        """Review 1 of the v21.2 pull request (2): restarted by hand while its heartbeat is stale, the watcher's next
        turn waits for its first beat; it neither kills it nor writes the owner a letter."""
        import monitorwatch
        state, did, told = {}, [], []
        names = ("heartbeat", "read_state", "write_state", "restart", "tell", "window_open", "bound", "owner_path")
        old = {n: getattr(monitorwatch, n) for n in names}
        self.addCleanup(lambda: [setattr(monitorwatch, n, f) for n, f in old.items()])
        now = 1800000000.0
        monitorwatch.heartbeat = lambda config: (now - 900, 4242)
        monitorwatch.read_state = lambda config: dict(state)
        monitorwatch.write_state = lambda config, data: (state.clear(), state.update(data))
        monitorwatch.restart = lambda config: did.append("restart") or None
        monitorwatch.tell = lambda *a, **k: told.append(a)
        monitorwatch.window_open = lambda config, now: False
        monitorwatch.bound = lambda: 300
        import fleetwatch
        rec = fleetwatch.record
        self.addCleanup(lambda: setattr(fleetwatch, "record", rec))
        fleetwatch.record = lambda *a, **k: None
        import tempfile
        d = tempfile.mkdtemp(prefix="owner-restart-")
        monitorwatch.owner_path = lambda config: os.path.join(d, "monitor-owner-restart.json")
        cfg = types.SimpleNamespace(monitor={"enabled": True, "tmux_session": "toy-monitor"}, timezone="UTC")
        monitorwatch.heartbeat = lambda config: (now - 200, 4242)      # old, not yet past the bound (300)
        self.assertIsNone(monitorwatch.owner_restart(cfg, now))
        monitorwatch.heartbeat = lambda config: (now - 200, 4242)      # the new collector has not beaten yet
        got = monitorwatch.monitor_pass(cfg, now + 110, ask_dump=lambda c, p: None, keep_pane=lambda c: None)
        self.assertEqual(did, ["restart"], "the owner's restart only: the watcher waits")
        self.assertIn("restarted by the owner", got[0][1])
        self.assertEqual(told, [], "no letter while it starts")
        got = monitorwatch.monitor_pass(cfg, now + 130, ask_dump=lambda c, p: None, keep_pane=lambda c: None)
        self.assertEqual(did, ["restart", "restart"], "past its start and still no beat: judged as any")
        self.assertEqual(len(told), 1, "and the owner is told")

    def test_a_pass_waiting_on_its_dump_leaves_the_owner_s_new_collector_alone(self):
        import monitorwatch
        import tempfile
        state, did = {}, []
        names = ("heartbeat", "read_state", "write_state", "restart", "tell", "window_open", "bound", "owner_path")
        old = {n: getattr(monitorwatch, n) for n in names}
        self.addCleanup(lambda: [setattr(monitorwatch, n, f) for n, f in old.items()])
        now = 1800000000.0
        d = tempfile.mkdtemp(prefix="owner-race-")
        monitorwatch.owner_path = lambda config: os.path.join(d, "monitor-owner-restart.json")
        monitorwatch.heartbeat = lambda config: (now - 900, 4242)
        monitorwatch.read_state = lambda config: dict(state)
        monitorwatch.write_state = lambda config, data: (state.clear(), state.update(data))
        monitorwatch.restart = lambda config: did.append("restart") or None
        monitorwatch.tell = lambda *a, **k: None
        monitorwatch.window_open = lambda config, now: False
        monitorwatch.bound = lambda: 300
        cfg = types.SimpleNamespace(monitor={"enabled": True, "tmux_session": "toy-monitor"}, timezone="UTC")
        got = monitorwatch.monitor_pass(cfg, now, ask_dump=lambda c, p: monitorwatch.owner_restart(c, now + 10),
                                        keep_pane=lambda c: None)
        self.assertEqual(did, ["restart"], "the owner's, made while the pass waited; the pass does not kill it")
        self.assertIn("while this pass looked", got[0][1])

    def test_the_manifest_closes_the_repair_and_names_the_trade_by_type(self):
        import tomllib
        with open(os.path.join(KIT, "upgrades", "v21.2.toml"), "rb") as h:
            m = tomllib.load(h)
        self.assertEqual((m["release"], m["closes"]), ("v21.2", ["repair-p5"]))
        self.assertEqual([c["agents"] for c in m["change"]], ["type:trade"])


class OwnersRestartRound3(unittest.TestCase):
    """Review 3 of the v21.2 pull request: the owner's restart and the watcher's, five ways they went wrong."""
    NOW = 1800000000.0

    def setUp(self):
        import fleetwatch
        import monitorwatch
        import tempfile
        self.mw = monitorwatch
        self.state, self.did, self.told = {}, [], []
        names = ("heartbeat", "read_state", "write_state", "restart", "tell", "window_open", "bound", "owner_path")
        old = {n: getattr(monitorwatch, n) for n in names}
        self.addCleanup(lambda: [setattr(monitorwatch, n, f) for n, f in old.items()])
        rec = fleetwatch.record
        self.addCleanup(lambda: setattr(fleetwatch, "record", rec))
        fleetwatch.record = lambda *a, **k: None
        self.dir = tempfile.mkdtemp(prefix="owner-r3-")
        monitorwatch.owner_path = lambda config: os.path.join(self.dir, "watch", "monitor-owner-restart.json")
        monitorwatch.heartbeat = lambda config: (self.NOW - 900, 4242)
        monitorwatch.read_state = lambda config: json.loads(json.dumps(self.state))
        monitorwatch.write_state = lambda config, data: (self.state.clear(), self.state.update(data))
        monitorwatch.restart = lambda config: self.did.append(threading.current_thread().name) or None
        monitorwatch.tell = lambda config, now, stop, did, *a: self.told.append(did)
        monitorwatch.window_open = lambda config, now: False
        monitorwatch.bound = lambda: 300
        self.cfg = types.SimpleNamespace(monitor={"enabled": True, "tmux_session": "toy-monitor"}, timezone="UTC")

    def look(self, at):
        return self.mw.monitor_pass(self.cfg, at, ask_dump=lambda c, p: None, keep_pane=lambda c: None)

    def test_an_owner_restart_that_never_beats_is_told_though_the_stop_before_it_was(self):
        n = self.NOW
        self.state.update({"stop": {"beat": n - 2000, "at": n - 1900, "told": True, "refused": True},
                           "restarts": [n - 300, n - 600, n - 900]})
        self.assertIsNone(self.mw.owner_restart(self.cfg, n))
        self.look(n + 130)
        self.assertEqual(len(self.told), 1, "the owner's restart failed to beat: a new stop, and the owner is told")
        self.assertIn("left it stopped", self.told[0])

    def test_an_owner_record_far_ahead_of_the_clock_does_not_hold_the_watcher(self):
        os.makedirs(os.path.dirname(self.mw.owner_path(self.cfg)))
        with open(self.mw.owner_path(self.cfg), "w") as h:
            json.dump({"t": self.NOW + 3600}, h)
        self.look(self.NOW)
        self.assertEqual(len(self.did), 1, "a record an hour ahead is no restart in progress: the watcher restarts")
        self.look(self.NOW + 30)
        self.assertEqual(len(self.told), 1, "and it writes its one letter, not one a pass")
        # review 4 (2): the record seen too far ahead is taken away, so it never comes due as a restart later
        self.assertFalse(os.path.exists(self.mw.owner_path(self.cfg)))
        got = self.look(self.NOW + 3550)
        self.assertEqual(len(self.did), 2, got)
        self.look(self.NOW + 3720)
        self.assertEqual(len(self.told), 1, "no second letter for the same stop")

    def test_a_record_that_cannot_be_written_is_said_not_raised(self):
        with open(os.path.join(self.dir, "watch"), "w") as h:
            h.write("a file where the folder goes")
        problem = self.mw.owner_restart(self.cfg, self.NOW)
        self.assertIn("cannot be written", problem or "")
        self.assertEqual(self.did, [], "not restarted: the watcher would not know to wait for it")

    def test_a_failed_owner_restart_leaves_the_watcher_free_to_restart(self):
        self.mw.restart = lambda config: self.did.append("owner") or "tmux new-session failed (exit 1)"
        self.assertEqual(self.mw.owner_restart(self.cfg, self.NOW), "tmux new-session failed (exit 1)")
        self.mw.restart = lambda config: self.did.append("watcher") or None
        self.look(self.NOW + 10)
        self.assertEqual(self.did, ["owner", "watcher"], "nothing is starting, so nothing is waited for")

    def test_a_restart_lock_held_by_a_stuck_owner_does_not_hold_the_watcher_s_turn(self):
        """Review 4 (1): the owner's command stopped (Ctrl-Z, a hung tmux) with the lock held: the watcher's pass waits
        a few seconds at most and restarts nothing under it (review 5: and says so, as a stop)."""
        import fcntl
        os.makedirs(os.path.join(self.dir, "watch"))
        held = open(self.mw.owner_path(self.cfg) + ".lock", "a")
        self.addCleanup(held.close)
        fcntl.flock(held, fcntl.LOCK_EX)
        old = getattr(self.mw, "LOCK_WAIT", None)
        self.addCleanup(lambda: setattr(self.mw, "LOCK_WAIT", old))
        self.mw.LOCK_WAIT = 0.3
        got = []
        t = threading.Thread(target=lambda: got.append(self.look(self.NOW)), daemon=True)
        t.start()
        t.join(8)
        fcntl.flock(held, fcntl.LOCK_UN)
        t.join(5)
        self.assertEqual(len(got), 1, "the pass came back while the lock was held")
        self.assertEqual(self.did, [], "nothing restarted under the owner's lock")
        self.assertIn("restart lock", got[0][0][1])

    def test_a_lock_held_past_the_owner_s_start_is_told_once(self):
        """Review 5 (1): the owner's command stopped with the lock held past its start: the stop is recorded and the
        owner told, once; nothing restarted under its lock."""
        import fcntl
        os.makedirs(os.path.join(self.dir, "watch"))
        with open(self.mw.owner_path(self.cfg), "w") as h:
            json.dump({"t": self.NOW - 600}, h)
        held = open(self.mw.owner_path(self.cfg) + ".lock", "a")
        self.addCleanup(held.close)
        fcntl.flock(held, fcntl.LOCK_EX)
        old = self.mw.LOCK_WAIT
        self.addCleanup(lambda: setattr(self.mw, "LOCK_WAIT", old))
        self.mw.LOCK_WAIT = 0.2
        self.look(self.NOW)
        self.look(self.NOW + 60)
        fcntl.flock(held, fcntl.LOCK_UN)
        self.assertEqual(self.did, [])
        self.assertEqual(len(self.told), 1, "told once that the owner's restart holds the lock")
        self.assertIn("restart lock", self.told[0])
        self.assertIn("stop", self.state)

    def test_a_slow_owner_restart_holding_the_lock_is_left_to_start_not_told(self):
        """Review 6: the owner's restart, still in its tmux calls past the lock wait, with its record fresh: left to
        start, no letter."""
        import fcntl
        os.makedirs(os.path.join(self.dir, "watch"))
        held = open(self.mw.owner_path(self.cfg) + ".lock", "a")
        self.addCleanup(held.close)
        old = self.mw.LOCK_WAIT
        self.addCleanup(lambda: setattr(self.mw, "LOCK_WAIT", old))
        self.mw.LOCK_WAIT = 0.2
        def dump(config, pid):                    # the owner's restart starts while the pass waits on its dump
            fcntl.flock(held, fcntl.LOCK_EX)
            with open(self.mw.owner_path(self.cfg), "w") as h:
                json.dump({"t": self.NOW + 8}, h)
        got = self.mw.monitor_pass(self.cfg, self.NOW, ask_dump=dump, keep_pane=lambda c: None)
        fcntl.flock(held, fcntl.LOCK_UN)
        self.assertEqual((self.did, self.told), ([], []))
        self.assertIn("left to start", got[0][1])

    def test_a_far_ahead_record_replaced_by_the_owner_s_is_not_taken_away(self):
        """Review 5 (2): the watcher read a far-ahead record, and the owner's restart replaced it before the watcher
        took it away: the owner's stays, and the watcher waits for its start."""
        os.makedirs(os.path.join(self.dir, "watch"))
        path = self.mw.owner_path(self.cfg)
        with open(path, "w") as h:
            json.dump({"t": self.NOW + 3600}, h)
        real = self.mw.owner_restarted
        self.addCleanup(lambda: setattr(self.mw, "owner_restarted", real))
        calls = []
        def read(config):
            t = real(config)
            if not calls:                         # the owner's restart lands just after this first read
                with open(path, "w") as h:
                    json.dump({"t": self.NOW + 5}, h)
            calls.append(t)
            return t
        self.mw.owner_restarted = read
        got = self.look(self.NOW + 6)
        self.assertTrue(os.path.exists(path), "the owner's record stays")
        self.assertEqual(self.did, [], got)

    def test_an_owner_restart_during_the_watcher_s_own_waits_for_it(self):
        events = []
        def owner():
            self.mw.owner_restart(self.cfg, self.NOW + 12)
            events.append("owner done")
        def restart(config):
            name = threading.current_thread().name
            events.append(name + " restarts")
            if name == "MainThread":
                t = threading.Thread(target=owner, name="owner")
                t.start()
                t.join(0.5)
                events.append("watcher done")
                self.addCleanup(t.join)
                self.thread = t
            return None
        self.mw.restart = restart
        self.look(self.NOW)
        self.thread.join(5)
        self.assertEqual(events, ["MainThread restarts", "watcher done", "owner restarts", "owner done"],
                         "the owner's restart waits for the watcher's: it neither kills it mid-start nor collides")


if __name__ == "__main__":
    unittest.main()
