"""v20.6: a collector stuck so hard that its Python handler never runs still says what it was doing.

Twice the first factory's collector stopped beating, and the watcher's SIGUSR1 wrote no threads.txt in its 2 seconds:
its Python handler runs only between two bytecodes of the main thread, so an interpreter stuck in one C call never runs
it. faulthandler's handler is C. On the same signal the collector writes every thread's stack to threads-stuck.txt at
once, then the Python handler runs as before when it can. A later start appends to that file, so the collector the
watcher starts next keeps what the stuck one wrote. Temp dirs only; the stuck collector is a child process."""
import faulthandler
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from _collector_support import REPO, collector

STUCK = r"""
import ctypes, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "collector"))
import collector
collector.on_thread_dump(sys.argv[2])
libc, mutex = ctypes.PyDLL(None), ctypes.create_string_buffer(64)
libc.pthread_mutex_lock(mutex)
print("ready", flush=True)
libc.pthread_mutex_lock(mutex)     # a C call that never returns, the GIL held (PyDLL): Python handlers never run
"""


class Stuck(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fm-v20-6-")
        self.threads = os.path.join(self.dir, "state", "threads.txt")
        self.stuck = os.path.join(self.dir, "state", collector.FAULT_DUMP)

    def start(self):
        p = subprocess.Popen([sys.executable, "-c", STUCK, REPO, self.threads], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(lambda: (p.kill(), p.wait(), p.stdout.close()))
        self.assertEqual(p.stdout.readline().strip(), "ready")
        time.sleep(1.0)                    # past its last bytecode, into the second lock (a loaded machine is slow)
        return p

    def size(self, path):
        return os.path.getsize(path) if os.path.exists(path) else 0

    def test_a_stuck_interpreter_writes_its_stacks_on_the_signal(self):
        p = self.start()
        before = self.size(self.stuck)
        os.kill(p.pid, signal.SIGUSR1)
        end = time.monotonic() + 5
        while time.monotonic() < end and self.size(self.stuck) <= before:
            time.sleep(0.05)
        with open(self.stuck, encoding="utf-8", errors="replace") as h:
            text = h.read()
        self.assertIn("most recent call first", text)
        self.assertIn("<string>", text, "the stuck frame")
        self.assertFalse(os.path.exists(self.threads), "the Python handler cannot run: the stack dump is the only word")
        self.assertEqual(os.stat(self.stuck).st_mode & 0o777, 0o600)

    def test_the_next_start_keeps_what_the_stuck_one_wrote(self):
        p = self.start()
        os.kill(p.pid, signal.SIGUSR1)
        end = time.monotonic() + 5
        while time.monotonic() < end and "most recent call first" not in open(self.stuck, errors="replace").read():
            time.sleep(0.05)
        p.kill()
        p.wait()
        self.start()                                       # the watcher's restart
        with open(self.stuck, encoding="utf-8", errors="replace") as h:
            text = h.read()
        self.assertIn("most recent call first", text)
        self.assertEqual(text.count("--- collector "), 2, "each start names itself")

    def test_in_process_the_python_handler_still_runs_after_it(self):
        old = signal.getsignal(signal.SIGUSR1)
        self.addCleanup(signal.signal, signal.SIGUSR1, old)
        self.addCleanup(faulthandler.unregister, signal.SIGUSR1)
        collector.on_thread_dump(self.threads)
        self.addCleanup(lambda: [h.close() for h in collector._STACKS])
        os.kill(os.getpid(), signal.SIGUSR1)
        for _ in range(100):
            if os.path.exists(self.threads):
                break
            time.sleep(0.02)
        self.assertTrue(os.path.exists(self.threads), "chained: the Python handler's threads.txt as before")
        self.assertGreater(self.size(self.stuck), 0)


if __name__ == "__main__":
    unittest.main()
