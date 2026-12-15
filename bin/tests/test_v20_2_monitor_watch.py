#!/usr/bin/env python3
"""The first-day faults brief (K1): the watcher restarts a collector whose heartbeat has stopped, and tells the owner.

  restart   the heartbeat (meta `beat`) older than the loop's own bound (fleetfresh.LANES_STALE_SECONDS) with the monitor
            on: the collector is asked what its threads are doing, then restarted; at most three restarts an hour, each
            recorded in the watch log; none while the install's window is open; a halt does not stop it
  letter    one letter to the owner a stop, from `factory`, when the heartbeat first goes stale past that bound, saying
            the monitor has stopped and what the watcher did; nothing more until it beats again

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_monitor_watch.py'
"""
import glob
import json
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

NOW = W.NOW
BOUND = 300


class Watch(W.Watch):
    def setUp(self):
        super().setUp()
        import monitorwatch
        self.M = monitorwatch
        self.restarts, self.asked = [], []
        self.restart_says = None

    def plant(self, beat, pid=4242):
        path = self.config().monitor["history_db"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
        con.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('beat', ?)", (repr(float(beat)),))
        con.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('pid', ?)", (str(pid),))
        con.commit()
        con.close()

    def look(self, now):
        def restart(config):
            self.restarts.append(now)
            return self.restart_says

        def ask(config, pid):
            self.asked.append(pid)
            return os.path.join(self.root, "state", "threads.txt")
        return self.M.monitor_pass(self.config(), now, restart=restart, ask_dump=ask)

    def letters(self):
        return sorted(glob.glob(os.path.join(self.root, "mail", "owner", "*monitor*")))

    def text(self, path):
        with open(path, encoding="utf-8") as h:
            return h.read()

    def logged(self, kind):
        import fleetwatch
        return [e for e in fleetwatch.read_log(self.config(), NOW + 86400) if e.get("kind") == kind]


class Restarts(Watch):
    def test_a_fresh_heartbeat_changes_nothing(self):
        self.plant(NOW - 20)
        self.assertEqual(self.look(NOW), [])
        self.assertEqual((self.restarts, self.letters()), ([], []))

    def test_a_stale_heartbeat_is_asked_restarted_and_recorded_and_the_owner_told_once(self):
        self.plant(NOW - BOUND - 1)
        out = self.look(NOW)
        self.assertEqual(self.restarts, [NOW])
        self.assertEqual(self.asked, [4242], "asked what its threads do, before the restart")
        self.assertEqual(len(self.logged("monitor restart")), 1)
        letters = self.letters()
        self.assertEqual(len(letters), 1, out)
        body = self.text(letters[0])
        self.assertIn("The monitor has stopped", body)
        self.assertIn("restarted it (1 of 3 this hour)", body)
        self.assertIn("threads.txt", body)
        self.assertIn("**From:** factory", body)

    def test_one_letter_a_stop_and_a_restart_waits_for_the_collector_to_start(self):
        self.plant(NOW - BOUND - 1)
        self.look(NOW)
        self.look(NOW + 60)                       # the collector has 120 seconds to beat: not restarted again
        self.assertEqual(self.restarts, [NOW])
        self.look(NOW + 180)                      # still no beat: restarted again, no second letter
        self.assertEqual(self.restarts, [NOW, NOW + 180])
        self.assertEqual(len(self.letters()), 1)

    def test_a_heartbeat_again_ends_the_stop_and_the_next_stop_has_its_own_letter(self):
        self.plant(NOW - BOUND - 1)
        self.look(NOW)
        self.plant(NOW + 50)
        self.look(NOW + 60)
        self.assertEqual(len(self.logged("monitor back")), 1)
        self.plant(NOW + 70)
        self.look(NOW + 70 + BOUND + 1)
        self.assertEqual(len(self.letters()), 2)

    def test_a_fourth_restart_in_the_hour_is_not_made_and_the_letter_says_so(self):
        t = NOW
        for i in range(3):                         # three stops in the hour, each restarted and back
            self.plant(t - BOUND - 1)
            self.look(t)
            self.plant(t + 30)
            self.look(t + 40)
            t += 600
        self.assertEqual(len(self.restarts), 3)
        self.plant(t - BOUND - 1)
        self.look(t)
        self.assertEqual(len(self.restarts), 3, "a fourth restart in the hour")
        letters = self.letters()
        self.assertEqual(len(letters), 4, "one letter a stop")
        said = [p for p in letters if "not restarted: it was restarted 3 times in the last hour" in self.text(p)]
        self.assertEqual(len(said), 1)
        self.assertEqual(len(self.logged("monitor restart refused")), 1)

    def test_a_failed_restart_is_said(self):
        self.restart_says = "tmux new-session failed (exit 1)"
        self.plant(NOW - BOUND - 1)
        self.look(NOW)
        self.assertIn("the restart failed: tmux new-session failed (exit 1)", self.text(self.letters()[0]))

    def test_nothing_while_the_install_s_window_is_open(self):
        where = os.path.join(self.root, self.config().ops["update_window"])
        os.makedirs(os.path.dirname(where), exist_ok=True)
        with open(where, "w") as h:
            json.dump({"release": "v20.2", "paths": [], "expires_at": NOW + 600}, h)
        self.plant(NOW - BOUND - 1)
        self.look(NOW)
        self.assertEqual((self.restarts, self.letters()), ([], []))

    def test_no_history_database_and_a_monitor_turned_off_change_nothing(self):
        self.assertEqual(self.look(NOW), [])
        self.plant(NOW - BOUND - 1)
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("[monitor]\n", "[monitor]\nenabled = false\n"))
        self.assertEqual(self.look(NOW), [])
        self.assertEqual(self.restarts, [])

    def test_a_halt_does_not_stop_it(self):
        import halt
        os.makedirs(halt.folder(self.config()), exist_ok=True)       # as `factory halt` writes it
        with open(halt.path(self.config()), "w") as h:
            json.dump({"since": halt.iso(NOW - 3600), "why": None, "now": False}, h)
        self.plant(NOW - BOUND - 1)
        import fleetwatch
        old = self.M.restart, self.M.ask_dump
        self.addCleanup(lambda: (setattr(self.M, "restart", old[0]), setattr(self.M, "ask_dump", old[1])))
        self.M.restart = lambda config: self.restarts.append("watch --once") and None
        self.M.ask_dump = lambda config, pid: None
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import fleetlib
        fleetlib._CONFIG = None                   # read once per process: this test's factory.toml, not an earlier one's
        self.addCleanup(setattr, fleetlib, "_CONFIG", None)
        clock = time.time
        self.addCleanup(setattr, time, "time", clock)
        time.time = lambda: NOW
        fleetwatch.main(["--once"])
        self.assertEqual(self.restarts, ["watch --once"])


class TheRealCollector(Watch):
    def test_a_collector_whose_tick_is_blocked_is_restarted_and_beats_again(self):
        sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
        import history_store as H
        path = self.config().monitor["history_db"]
        t = [NOW - BOUND - 60]
        store = H.HistoryStore(path, lambda x: str(x), clock=lambda: t[0])
        store.tick()                               # it beats once, then its tick is held
        store.lock.acquire()
        self.addCleanup(store.lock.release)
        stuck = threading.Thread(target=store.tick, daemon=True)
        t[0] = NOW
        stuck.start()
        stuck.join(0.3)
        self.assertTrue(stuck.is_alive(), "the tick is blocked")
        fresh = []

        def restart(config):                       # the new collector opens the same history and beats
            new = H.HistoryStore(path, lambda x: str(x), clock=lambda: NOW + 20)
            new.tick()
            new.close()
            fresh.append(True)
        out = self.M.monitor_pass(self.config(), NOW, restart=restart, ask_dump=lambda config, pid: None)
        self.assertEqual(fresh, [True], out)
        self.assertEqual(self.M.heartbeat(self.config())[0], NOW + 20)
        self.M.monitor_pass(self.config(), NOW + 60, restart=restart, ask_dump=lambda config, pid: None)
        self.assertEqual(len(self.logged("monitor back")), 1)


class AskAndRestart(Watch):
    def test_the_dump_is_asked_of_a_collector_only(self):
        where = os.path.join(self.root, "state")
        os.makedirs(where, exist_ok=True)
        flag = os.path.join(where, "asked")
        code = ("import signal, sys, time\n"
                "signal.signal(signal.SIGUSR1, lambda *a: open(sys.argv[1], 'w').close())\n"
                "print('ready', flush=True)\n"
                "time.sleep(30)\n")
        p = subprocess.Popen([sys.executable, "-c", code, flag, "collector.py"], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.kill)
        p.stdout.readline()
        self.M.ask_dump(self.config(), p.pid)
        for _ in range(100):
            if os.path.exists(flag):
                break
            time.sleep(0.02)
        self.assertTrue(os.path.exists(flag), "a collector is asked")
        other = subprocess.Popen([sys.executable, "-c", code, flag + "-2", "something-else"], stdout=subprocess.PIPE,
                                 text=True)
        self.addCleanup(other.kill)
        other.stdout.readline()
        self.assertIsNone(self.M.ask_dump(self.config(), other.pid))
        time.sleep(0.2)
        self.assertFalse(os.path.exists(flag + "-2"), "a process that is no collector is never signalled")
        self.assertEqual(other.poll(), None)

    def test_the_restart_ends_the_session_and_starts_the_collector_as_the_start_script_does(self):
        fake = os.path.join(self.root, "fakebin")
        os.makedirs(fake, exist_ok=True)
        log = os.path.join(self.root, "tmux.log")
        with open(os.path.join(fake, "tmux"), "w") as h:
            h.write("#!/usr/bin/env python3\nimport json, os, sys\n"
                    "open(os.environ['FAKE_TMUX_LOG'], 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n")
        os.chmod(os.path.join(fake, "tmux"), 0o755)
        env = {k: os.environ.get(k) for k in ("PATH", "FAKE_TMUX_LOG")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in env.items()])
        os.environ["PATH"] = fake + os.pathsep + os.environ["PATH"]
        os.environ["FAKE_TMUX_LOG"] = log
        config = self.config()
        self.assertIsNone(self.M.restart(config))
        with open(log) as h:
            calls = [json.loads(line) for line in h]
        name = config.monitor["tmux_session"]
        self.assertEqual(calls[0], ["kill-session", "-t", "=" + name])
        new = calls[1]
        self.assertEqual(new[:4], ["new-session", "-d", "-s", name])
        self.assertIn(os.path.join(KIT, "monitor", "tools", "start-collector.sh"), new)
        self.assertEqual(new[new.index("--config") + 1], config.path)
        self.assertEqual(new[-7:], [";", "set-option", "-w", "-t", "=%s:" % name, "remain-on-exit", "on"])


if __name__ == "__main__":
    unittest.main()
