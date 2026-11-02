#!/usr/bin/env python3
"""Tests for claiming a run request (the review of #4, item 1): a request is moved into the queue's running/ before it
is read the second time, so it runs once however many consoles or `factory run`s reach for it, a denial cannot take it
from under a run, and one a crash leaves in running/ is listed, not lost. The throwaway factory is test_fleetruns.py's.

Each block holds itself open on a gate file the test creates, so the order of events is fixed, not raced.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns_running.py'
"""
import glob
import os
import select
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from test_fleetruns import Console, request  # noqa: E402  (Console has no tests of its own)


class Claimed(Console):
    def setUp(self):
        super().setUp()
        self.started, self.gate, self.count = (os.path.join(self.tmp, n) for n in ("started", "gate", "count"))
        block = ("touch %s\nn=0\nwhile [ ! -f %s ] && [ $n -lt 600 ]; do sleep 0.05; n=$((n+1)); done\n"
                 "echo ran >> %s\n" % (self.started, self.gate, self.count))
        self.rid, self.path = self.file(request(cwd=self.P("builders"), user=self.user, block=block))

    def start(self, *args):
        p = subprocess.Popen([os.path.join(BIN, "factory")] + list(args), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=self.env(), cwd=self.root)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        return p

    def read_until(self, p, text, timeout=30):
        got, deadline = b"", time.time() + timeout
        while text.encode() not in got:
            self.assertGreater(deadline - time.time(), 0, "%r never came: %r" % (text, got[-1000:]))
            ready, _, _ = select.select([p.stdout], [], [], 0.2)
            if ready:
                chunk = os.read(p.stdout.fileno(), 65536)
                if not chunk:
                    break
                got += chunk
        self.assertIn(text.encode(), got)
        return got.decode("utf-8", "replace")

    def wait_for(self, path, timeout=30):
        deadline = time.time() + timeout
        while not os.path.exists(path):
            self.assertGreater(deadline - time.time(), 0, "%s never appeared" % path)
            time.sleep(0.05)

    def finish(self, p):
        out, _ = p.communicate(timeout=60)
        return p.returncode, out.decode("utf-8", "replace")

    def ran(self):
        try:
            with open(self.count) as h:
                return len(h.read().splitlines())
        except FileNotFoundError:
            return 0

    def test_two_runs_shown_the_same_request_run_it_once(self):
        second = self.start("run", self.rid)
        self.read_until(second, "Run it?")                    # shown, waiting for its answer
        first = self.start("run", self.rid)
        first.stdin.write(b"y\n")
        first.stdin.flush()
        self.wait_for(self.started)                           # the first holds the request, its block running
        second.stdin.write(b"y\n")
        second.stdin.flush()
        code, out = self.finish(second)
        self.assertEqual(code, 2, out)
        self.assertIn("already being run or denied; nothing ran", out)
        open(self.gate, "w").close()
        code, out = self.finish(first)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ran(), 1, "the block ran once")
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % self.rid)))
        self.assertEqual(glob.glob(self.P("correspondence/runs/running/*")), [])

    def test_a_denial_while_it_runs_is_refused_and_the_run_closes_with_its_letter(self):
        first = self.start("run", self.rid)
        first.stdin.write(b"y\n")
        first.stdin.flush()
        self.wait_for(self.started)
        code, out = self.factory("deny", self.rid, "changed my mind")
        self.assertEqual(code, 2, out)
        self.assertIn("being run", out)
        # the console's denial carries the path it saw in the queue: refused the same way
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport fleetlib, fleetruns\n"
                            "try:\n    fleetruns.deny(fleetlib.config(), %r, %r, 'changed my mind')\n"
                            "except fleetlib.Refused as e:\n    print('refused:', e)\n"
                            % ([BIN, os.path.join(os.path.dirname(BIN), "hooks")], self.rid, self.path)],
                           capture_output=True, text=True, env=self.env(), cwd=self.root, timeout=60)
        self.assertIn("refused: ", r.stdout, r.stderr)
        self.assertIn("already being run or denied", r.stdout)
        open(self.gate, "w").close()
        code, out = self.finish(first)
        self.assertEqual(code, 0, out)
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % self.rid)) as h:
            self.assertIn("ran, exit 0", h.read())
        self.assertEqual(len(self.mailbox("builders")), 1, "the run's letter, and no denial's")

    def test_an_interrupted_or_changed_one_goes_back_to_the_queue(self):
        with open(self.path, "a") as h:
            h.write("\n")
        with open(self.path, "rb") as h:
            data = h.read()
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport fleetlib, fleetruns\n"
                            "config = fleetlib.config()\nreq = fleetruns.parse(config, %r)\n"
                            "try:\n    fleetruns.execute(config, req, %r, 'not-the-shown-print')\n"
                            "except fleetlib.Refused as e:\n    print('refused:', e)\n"
                            % ([BIN, os.path.join(os.path.dirname(BIN), "hooks")], self.path, self.path)],
                           capture_output=True, text=True, env=self.env(), cwd=self.root, timeout=60)
        self.assertIn("changed since it was shown", r.stdout, r.stderr)
        self.assertTrue(os.path.isfile(self.path), "it is back in the queue")
        with open(self.path, "rb") as h:
            self.assertEqual(h.read(), data)
        self.assertEqual(glob.glob(self.P("correspondence/runs/running/*")), [])

    def test_one_left_in_running_is_listed_and_not_run_again(self):
        os.makedirs(self.P("correspondence/runs/running"))
        os.rename(self.path, self.P("correspondence/runs/running/%s.md" % self.rid))
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        line = next(l for l in out.splitlines() if self.rid in l)
        self.assertIn("running since", line)
        code, out = self.factory("run", self.rid, answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("being run", out)
        self.assertEqual(self.ran(), 0)
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport fleetlib, fleetruns\n"
                            "print([(e['id'], bool(e['running'])) for e in fleetruns.entries(fleetlib.config())])"
                            % ([BIN, os.path.join(os.path.dirname(BIN), "hooks")],)],
                           capture_output=True, text=True, env=self.env(), cwd=self.root, timeout=60)
        self.assertEqual(r.stdout.strip(), repr([(self.rid, True)]), r.stderr)

if __name__ == "__main__":
    unittest.main()
