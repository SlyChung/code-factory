#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 5: two races, latent until v19.2 hands the commands to the agents.
`ask` took its question's number under the lock, let it go, and wrote under a second lock, so two asks at once took
the same number: the second question's text was lost and both orders linked to the first. `idle` read the record's log
before it took the lock, so a change committed in between lost its log line. (`gap` had the first shape; `add` refused
the duplicate, so it failed noisily.)

Now each numbers and writes in one locked section, and reads the log inside it.

    python3 -m unittest discover -s bin/tests -p 'test_review43_races.py'
"""
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)

import board  # noqa: E402
import test_v19_1_record as R  # noqa: E402

N = 6


def together(calls):
    """Run each call on its own thread, released at once. -> the errors."""
    gate, errors = threading.Barrier(len(calls)), []

    def one(call):
        gate.wait()
        try:
            call()
        except Exception as problem:       # noqa: BLE001 - reported by the test
            errors.append(problem)
    threads = [threading.Thread(target=one, args=(c,)) for c in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    return errors


class Races(R.Base):
    def setUp(self):
        super().setUp()
        board.convert(self.vault, now=R.NOW)
        self.orders = []
        for n in range(1, N + 1):
            oid = board.add_order(self.vault, "p1-t2-builders", "builders", now=R.NOW, number="wo%d" % (20 + n))
            board.settle(self.vault, now=R.NOW)
            board.pick(self.vault, oid, who="builders", now=R.NOW)
            self.orders.append(oid)

    def test_asks_at_once_give_each_its_own_question(self):
        errors = together([(lambda o=o: board.ask(self.vault, o, "keeper", "question of %s" % o, who="builders",
                                                  now=R.NOW)) for o in self.orders])
        self.assertEqual(errors, [])
        rec = board.load(self.vault)
        self.assertEqual(len(rec.questions), N, sorted(rec.questions))
        for o in self.orders:
            q = [l["id"] for l in rec.orders[o]["links"] if l["kind"] == "question"]
            self.assertEqual(len(q), 1)
            self.assertEqual(rec.questions[q[0]]["asked"], "question of %s" % o)
            self.assertEqual(rec.questions[q[0]]["orders"], [o])

    def test_gaps_at_once_each_take_a_number(self):
        errors = together([(lambda n=n: board.gap(self.vault, ["add", "1", "scope", "the store's format %d" % n],
                                                  who="keeper", now=R.NOW)) for n in range(N)])
        self.assertEqual(errors, [])
        self.assertEqual(len(board.load(self.vault).gaps), N)

    def test_idle_beside_changes_keeps_every_log_line(self):
        before = len(board.log_entries(self.vault))
        calls = []
        for n in range(N):
            calls.append(lambda n=n: board.idle(self.vault, "builders", who="kit", now=R.NOW))
            calls.append(lambda n=n: board.change(self.vault, "p1-t1301-builders", {"rank": str(n + 1)}, who="keeper", now=R.NOW))
        errors = together(calls)
        self.assertEqual(errors, [])
        entries = board.log_entries(self.vault)[before:]
        self.assertEqual(sorted(e["what"] for e in entries), ["idle"] * N + ["set"] * N)


if __name__ == "__main__":
    unittest.main()
