#!/usr/bin/env python3
"""v20.6: when the watcher restarts a stopped collector, the owner's letter says what it was stuck on, or that it
said nothing, and names only files that were written.

Twice the first factory's letter pointed at a threads.txt that did not exist: ask_dump returned the path whether or
not anything was written, and the watcher restarted the collector 2 seconds after asking.

  wait     the watcher waits DUMP_WAIT seconds (10, not 2) for a dump
  stuck    a collector stuck in one C call writes faulthandler's threads-stuck.txt at once and no threads.txt: ask_dump
           returns that one file, and the letter names it and not threads.txt
  nothing  asked, and nothing written: the letter names no file and says the interpreter was stuck
  pane     the collector's pane is kept beside the history before the restart ends it, owner-only, every line holding
           the login token left out, and the letter names it

    python3 -m unittest discover -s bin/tests -p 'test_v20_6_monitor_dump.py'
"""
import json
import os
import signal
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v20_2_monitor_watch as MW  # noqa: E402

KIT = MW.KIT
NOW, BOUND = MW.NOW, MW.BOUND
STUCK = r"""
import ctypes, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "monitor", "collector"))
import collector
collector.on_thread_dump(sys.argv[2])
libc, mutex = ctypes.PyDLL(None), ctypes.create_string_buffer(64)
libc.pthread_mutex_lock(mutex)
print("ready", flush=True)
libc.pthread_mutex_lock(mutex)
"""


class Dump(MW.Watch):
    def folder(self):
        return os.path.dirname(self.config().monitor["history_db"])

    def letter_text(self):
        letters = self.letters()
        self.assertEqual(len(letters), 1)
        return self.text(letters[0])

    def test_the_watcher_waits_ten_seconds_for_a_dump(self):
        self.assertGreaterEqual(self.M.DUMP_WAIT, 10)

    def test_a_stuck_collector_s_stacks_are_named_and_no_threads_txt(self):
        threads = os.path.join(self.folder(), "threads.txt")
        p = subprocess.Popen([sys.executable, "-c", STUCK, KIT, threads, "collector.py"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(lambda: (p.kill(), p.wait(), p.stdout.close()))
        self.assertEqual(p.stdout.readline().strip(), "ready")
        time.sleep(1.0)                    # past its last bytecode, into the second lock (a loaded machine is slow)
        self.M.DUMP_WAIT, old = 2, self.M.DUMP_WAIT             # the bound itself is checked above
        self.addCleanup(setattr, self.M, "DUMP_WAIT", old)
        got = self.M.ask_dump(self.config(), p.pid)
        self.assertEqual(got, [os.path.join(self.folder(), "threads-stuck.txt")])
        self.plant(NOW - BOUND - 60, pid=p.pid)
        self.M.monitor_pass(self.config(), NOW, restart=lambda config: None,
                            ask_dump=lambda config, pid: got, keep_pane=lambda config: None)
        body = self.letter_text()
        self.assertIn("threads-stuck.txt", body)
        self.assertNotIn("threads.txt.", body)
        self.assertNotIn("/threads.txt", body)

    def test_asked_and_nothing_written_names_no_file(self):
        self.plant(NOW - BOUND - 60)
        self.M.monitor_pass(self.config(), NOW, restart=lambda config: None, ask_dump=lambda config, pid: [],
                            keep_pane=lambda config: None)
        body = self.letter_text()
        self.assertNotIn("threads.txt", body)
        self.assertNotIn("threads-stuck.txt", body)
        self.assertIn("wrote nothing", body)

    def test_the_pane_is_kept_without_its_login_line_and_named(self):
        fake = os.path.join(self.root, "fakebin")
        os.makedirs(fake, exist_ok=True)
        with open(os.path.join(fake, "tmux"), "w") as h:
            h.write("#!/bin/sh\n[ \"$1\" = capture-pane ] || exit 0\n"
                    "printf 'collector starting\\nopen http://localhost:1/login#not-a-real-token\\n"
                    "Traceback (most recent call last):\\n  stuck here\\n\\n\\n'\n")
        os.chmod(os.path.join(fake, "tmux"), 0o755)
        path_was = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path_was)
        os.environ["PATH"] = fake + os.pathsep + path_was
        self.plant(NOW - BOUND - 60)
        self.M.monitor_pass(self.config(), NOW, restart=lambda config: None, ask_dump=lambda config, pid: None)
        kept = os.path.join(self.folder(), "collector-pane.txt")
        with open(kept) as h:
            text = h.read()
        self.assertIn("stuck here", text)
        self.assertNotIn("login#", text)
        self.assertNotIn("not-a-real-token", text)
        self.assertEqual(os.stat(kept).st_mode & 0o777, 0o600)
        self.assertIn(kept, self.letter_text())


if __name__ == "__main__":
    unittest.main()
