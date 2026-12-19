"""The first-day faults brief (K1): the collector cannot stop silently.

- nothing that can wait on another process runs under the history store's lock: a read of the board's record that
  never returns costs attributions, never the tick or the beat;
- the collector says what each of its threads is doing on request (names and stack frames only), and keeps its process
  id beside the beat, so the watcher can ask before it restarts it;
- a loop thread that ends says so.
Temp dirs only."""
import contextlib
import io
import os
import signal
import sqlite3
import tempfile
import threading
import time
import unittest

from _collector_support import REPO, collector

import history_store as H
from test_collector_history import T0, agent, iso


def meta(path, k):
    con = sqlite3.connect(path)
    try:
        row = con.execute("SELECT v FROM meta WHERE k = ?", (k,)).fetchone()
    finally:
        con.close()
    return row[0] if row else None


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fm-k1-")
        self.path = os.path.join(self.dir, "state", "history.sqlite3")
        self.t = [T0]
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.release = threading.Event()
        self.addCleanup(self.release.set)

    def tearDown(self):
        self.release.set()
        try:
            self.store.close()
        except Exception:
            pass

    def never_returns(self, agent_stem):
        self.release.wait(30)
        return "job-7"

    def call(self, aid="trade-a", session="s1", t=None):
        self.store.observe("tool_call", {"id": aid, "t": iso(self.t[0] if t is None else t), "session": session,
                                         "activity": "code", "tool": "Edit"})

    def in_thread(self, fn, bound=5.0):
        done = threading.Event()
        box = {}

        def run():
            try:
                box["value"] = fn()
            finally:
                done.set()
        threading.Thread(target=run, daemon=True).start()
        return done.wait(bound), box


class NothingWaitsUnderTheLock(Base):
    def test_a_record_read_that_never_returns_does_not_stop_the_beat(self):
        self.store.track_orders(self.never_returns)
        self.store.observe("agent", agent("trade-a", tokens={"input": 10, "output": 1}))
        self.in_thread(self.call, bound=0.2)          # the poll thread's event, its read stuck
        self.t[0] = T0 + 15
        finished, _ = self.in_thread(self.store.tick, bound=5.0)
        self.assertTrue(finished, "the tick waited on the stuck read")
        self.assertEqual(float(meta(self.path, "beat")), T0 + 15)

    def test_the_event_whose_read_is_stuck_is_kept_with_no_order_and_the_next_ones_do_not_wait(self):
        self.store.track_orders(self.never_returns)
        finished, _ = self.in_thread(self.call, bound=H.ORDER_WAIT + 2.0)
        self.assertTrue(finished, "the event waited on the stuck read past its bound")
        started = time.monotonic()
        for i in range(5):
            self.call(t=T0 + i)
        self.assertLess(time.monotonic() - started, 1.0, "each event waited again on the read already stuck")
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            calls = con.execute("SELECT SUM(calls) FROM session_minutes WHERE agent = 'trade-a' AND ord = ''") \
                .fetchone()[0]
        finally:
            con.close()
        self.assertEqual(calls, 6, "every call is kept, under no order")
        self.assertGreaterEqual(self.store.orders_unread, 1)

    def test_a_read_that_answers_is_used_as_before(self):
        self.store.track_orders(lambda stem: "job-7" if stem == "trade-a" else None)
        self.call()
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            got = con.execute("SELECT ord, SUM(calls) FROM session_minutes WHERE agent = 'trade-a' "
                              "GROUP BY ord").fetchall()
        finally:
            con.close()
        self.assertEqual(got, [("job-7", 1)])

    def test_the_read_is_never_made_while_the_lock_is_held(self):
        held = []
        self.store.track_orders(lambda stem: held.append(self.store.lock.locked()) or None)
        self.store.observe("agent", agent("trade-a", tokens={"input": 10, "output": 1}))
        self.t[0] = T0 + 60
        self.store.observe("agent", agent("trade-a", t=T0 + 60, tokens={"input": 50, "output": 9}))
        self.call()
        self.assertTrue(held, "the read was made")
        self.assertEqual(set(held), {False})


class SaysWhatEachThreadDoes(Base):
    def test_the_dump_names_each_thread_and_its_frames_and_nothing_else(self):
        stop = threading.Event()

        def stuck_in_a_named_place():
            secret = "a-local-value-never-printed"     # noqa: F841
            stop.wait(30)
        t = threading.Thread(target=stuck_in_a_named_place, name="history", daemon=True)
        t.start()
        self.addCleanup(stop.set)
        text = collector.thread_dump()
        self.assertIn('thread "history"', text)
        self.assertIn("stuck_in_a_named_place", text)
        self.assertIn('thread "MainThread"', text)
        self.assertNotIn("a-local-value-never-printed", text)

    def test_the_signal_writes_the_dump_beside_the_history(self):
        where = os.path.join(self.dir, "state", "threads.txt")
        old = signal.getsignal(signal.SIGUSR1)
        self.addCleanup(signal.signal, signal.SIGUSR1, old)
        import faulthandler                          # v20.6: on_thread_dump registers faulthandler on the signal too
        self.addCleanup(faulthandler.unregister, signal.SIGUSR1)
        self.addCleanup(lambda: [h.close() for h in getattr(collector, "_STACKS", [])])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            collector.on_thread_dump(where)
            os.kill(os.getpid(), signal.SIGUSR1)
            for _ in range(50):
                if os.path.exists(where):
                    break
                time.sleep(0.02)
        with open(where, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn('thread "MainThread"', text)
        self.assertEqual(os.stat(where).st_mode & 0o777, 0o600)
        self.assertIn("thread dump written to %s" % where, err.getvalue())

    def test_the_store_keeps_the_collector_s_process_id_beside_the_beat(self):
        self.assertEqual(int(meta(self.path, "pid")), os.getpid())


class ALoopThatEndsSaysSo(unittest.TestCase):
    def test_a_history_loop_ended_by_anything_says_so(self):
        class Stops:
            def tick(self):
                raise SystemExit(3)
        app = collector.App.__new__(collector.App)
        app.history, app.stop = Stops(), threading.Event()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                app.history_loop(interval=0.001)
        self.assertIn("history loop stopped: SystemExit", err.getvalue())


if __name__ == "__main__":
    unittest.main()
