"""v21.9: the Efficiency pass stays short however large the board and the mail, and there is one at a time
(collector/efficiency_records.py, efficiency_source.py). A real board passed 512 tasks; Python keeps that many compiled
patterns, so one a task was compiled again for every letter, and the collector stopped beating.

  Names     a letter's tasks are read from its name with no pattern a task, and are the ones the patterns found
  Letters   a pass looks at each letter a fixed number of times, not once more for each work package or task
  One pass  a request that finds a pass under way goes on with the records there are; only the first ones wait
"""
import os
import random
import re
import threading
import time
import traceback
import unittest
from unittest import mock

from test_collector_history import iso
from test_efficiency_records import DAY, T0, UTC, Toy

import collector
import efficiency_records as R
import efficiency_source as ES
import history_store as H


def by_patterns(task_ids, slug):
    """What v21.8 found: a pattern a task."""
    return [i for i in sorted(task_ids, key=len, reverse=True) if re.search(r"(?:^|-)%s(?:-|$)" % re.escape(i), slug)]


class Names(Toy):
    def test_no_pattern_is_compiled_for_a_task(self):
        for n in range(4):
            self.letter("builders", 2 + n, "orchestrator", "clock-t%d-extra-work" % (300 + n), "a work package")
        ids = {"clock-t%d" % n for n in range(700)}
        re.purge()
        compiler = getattr(re, "_compiler", None) or re.sre_compile      # 3.10 has it under its old name
        with mock.patch.object(compiler, "compile", side_effect=compiler.compile) as compiled:
            got = R.read_letters(self.mail, ids)
        self.assertIn(["clock-t303"], [L["tasks"] for L in got])
        self.assertLess(compiled.call_count, 50, "a pattern a task a letter")

    def test_the_tasks_a_name_carries_are_the_ones_the_patterns_found(self):
        rnd = random.Random(9)
        words = ["clock", "g1", "t1", "t11", "t2", "wo", "7", "store", "a.b", "", "x"]
        ids = {"-".join(rnd.choices(words, k=rnd.randint(1, 3))) for _ in range(150)} - {""}
        find = R.named_in(ids)
        carried = 0
        for _ in range(2000):
            slug = "-".join(rnd.choices(words + ["t12", "report"], k=rnd.randint(1, 7)))
            want = by_patterns(ids, slug)
            carried += len(want)
            self.assertEqual(sorted(find(slug)), sorted(want), slug)
            self.assertEqual([len(i) for i in find(slug)], [len(i) for i in want], slug)
        self.assertGreater(carried, 1000)
        self.assertEqual(R.named_in({"clock-t1", "clock-t1-b"})("re-clock-t1-b"), ["clock-t1-b", "clock-t1"],
                         "the longest first: a correction is counted on the first")
        self.assertEqual(R.named_in(set())("clock-t1"), [])


class Counted(list):
    looks = 0

    def __iter__(self):
        for x in super().__iter__():
            Counted.looks += 1
            yield x


class Letters(Toy):
    def looks(self, packages):
        """How often a pass looks at a letter, each, with this many work packages nobody answered."""
        letters = [{"box": "builders", "sender": "orchestrator", "t": T0 + n, "ask": "a work package", "tasks": ["old-t%d" % n],
                    "words": 1, "wo": None, "supersedes": False, "correction": False, "verdict": None,
                    "verdict_from": None, "digest": False} for n in range(packages)]
        Counted.looks = 0
        history = {"old-t%d" % n: [(T0, "open")] for n in range(packages)}        # tasks of no known component
        with mock.patch.object(R, "read_letters", return_value=Counted(letters)), \
                mock.patch.object(R, "board_history", return_value=history):
            rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                         owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)
        self.assertEqual(len(rec["active"]["builders"]), packages)
        return Counted.looks / packages

    def test_a_pass_looks_at_each_letter_as_often_however_many_there_are(self):
        self.assertEqual(self.looks(50), self.looks(400))

    def test_a_package_runs_to_the_agent_s_next_letter_about_the_task_after_it(self):
        def letter(box, sender, t, ask, task):
            return {"box": box, "sender": sender, "t": t, "ask": ask, "tasks": [task], "words": 1, "wo": None,
                    "supersedes": False, "correction": False, "verdict": None, "verdict_from": None, "digest": False}
        letters = [letter("vault", "builders", 1, "a reply", "old-t1"),                 # before it
                   letter("builders", "orchestrator", 2, "a work package", "old-t1"),
                   letter("vault", "builders", 2, "a reply", "old-t1"),                 # the same moment: not after it
                   letter("vault", "builders", 3, "a reply", "old-t2"),                 # another task
                   letter("vault", "inspector", 4, "a reply", "old-t1"),                # another agent
                   letter("vault", "builders", 5, "a reply", "old-t1"), letter("vault", "builders", 6, "a reply", "old-t1"),
                   letter("builders", "orchestrator", 7, "a work package", "old-t1")]
        with mock.patch.object(R, "read_letters", return_value=letters), \
                mock.patch.object(R, "board_history", return_value={"old-t1": [(0, "open")]}):
            rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                         owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)
        self.assertEqual(rec["active"]["builders"], [(2, 5, "old-t1"), (7, None, "old-t1")])


class OnePass(unittest.TestCase):
    def setUp(self):
        self.now, self.passes = T0, 0
        self.begun, self.go = threading.Event(), threading.Event()
        self.addCleanup(self.go.set)
        self.src = ES.EfficiencySource(vault=None, mail=None, runs=None, roster={}, owner="amelia", crew={}, kit=None, tz=UTC,
                                       store=None, clock=lambda: self.now)
        patch = mock.patch.object(ES.efficiency_records, "read", side_effect=self.read)
        patch.start()
        self.addCleanup(patch.stop)

    def read(self, **_):
        self.passes += 1
        n = self.passes
        self.begun.set()
        self.go.wait(20)
        return {"pass": n}

    def ask(self, serve=True):
        t = threading.Thread(target=self.src.poll, args=(serve,), daemon=True)
        t.start()
        return t

    def test_a_request_during_a_pass_starts_no_second_one_and_does_not_wait(self):
        self.go.set()
        self.src.poll()
        self.go.clear()
        self.begun.clear()
        self.now += DAY
        first = self.ask()
        self.assertTrue(self.begun.wait(10))
        second = self.ask()
        second.join(5)
        self.assertFalse(second.is_alive(), "it goes on with the records there are")
        self.assertEqual((self.passes, self.src.records), (2, {"pass": 1}))
        self.go.set()
        first.join(10)
        self.assertEqual(self.src.records, {"pass": 2})

    def test_with_no_records_yet_a_request_waits_for_the_first_pass_and_reads_none_of_its_own(self):
        first = self.ask()
        self.assertTrue(self.begun.wait(10))
        second = self.ask()
        second.join(0.3)
        self.assertTrue(second.is_alive())
        self.now += DAY                           # a pass so slow its records are old as it ends
        self.go.set()
        first.join(10)
        second.join(10)
        self.assertEqual((self.passes, self.src.records), (1, {"pass": 1}))

    def test_the_board_s_loop_never_waits_for_a_request_s_pass(self):
        """It rebuilds the board and the lanes too: with the first pass under way it goes on."""
        self.ask()
        self.assertTrue(self.begun.wait(10))
        loop = self.ask(serve=False)
        loop.join(5)
        self.assertFalse(loop.is_alive())
        self.src.poll()                           # quiet: that pass may yet end
        self.now += ES.STUCK_SECONDS
        self.src.poll()
        self.assertRaises(TimeoutError, self.src.poll, serve=True)      # at once: it has had its time
        self.assertEqual(self.passes, 1)

    def test_a_request_during_a_pass_is_told_the_last_one_failed(self):
        """The board's loop takes a poll that says nothing as one that worked, and clears Health's failing line."""
        self.go.set()
        self.src.poll()
        self.now += DAY
        with mock.patch.object(ES.efficiency_records, "read", side_effect=OSError):
            self.assertRaises(OSError, self.src.poll)
            self.src.poll(serve=True)             # a request whose own pass fails is served too
        self.assertEqual(self.src.records, {"pass": 1})
        self.go.clear()
        self.begun.clear()
        first = self.ask()
        self.assertTrue(self.begun.wait(10))
        self.assertRaises(OSError, self.src.poll)
        self.src.poll(serve=True)                 # a request goes on with the records there are
        self.go.set()
        first.join(10)
        self.now += DAY
        self.src.poll()                           # and no longer once one has worked
        self.assertEqual(self.passes, 3)

    def test_the_screens_ask_to_be_served_whatever_the_last_pass_did(self):
        class Asked(Exception):
            pass
        with mock.patch.object(self.src, "poll", side_effect=Asked) as poll:
            self.src.store = mock.Mock()
            self.assertRaises(Asked, self.src.estimates, [])
            self.assertRaises(Asked, self.src._doc, None, None)
        self.assertEqual(poll.call_args_list, [mock.call(serve=True)] * 2)

    def test_the_lanes_lines_wait_for_the_first_records(self):
        """Made from none they would show an agent at work as idle; a stuck pass keeps them back no longer."""
        app = collector.App.__new__(collector.App)
        app.lock, app.failing, app.efficiency, app.board = threading.Lock(), {}, self.src, None
        with mock.patch.object(app, "poll_lanes") as lines:
            first = self.ask()
            self.assertTrue(self.begun.wait(10))
            app.poll_board()
            self.assertEqual(lines.call_count, 0)
            self.now += ES.STUCK_SECONDS
            app.poll_board()
            self.assertEqual(lines.call_count, 1)
            self.go.set()
            first.join(10)
            app.poll_board()
            self.assertEqual(lines.call_count, 2)

    def test_a_pass_that_does_not_end_is_said(self):
        self.go.set()
        self.src.poll()
        self.go.clear()
        self.begun.clear()
        self.now += DAY
        self.ask()
        self.assertTrue(self.begun.wait(10))
        self.now += ES.STUCK_SECONDS - 1
        app = collector.App.__new__(collector.App)
        app.lock, app.failing, app.efficiency, app.iso = threading.Lock(), {}, self.src, iso
        self.assertEqual(app.failing_sources(), [])
        self.now += 1
        self.assertEqual(app.failing_sources(), [{"source": "efficiency", "since": iso(T0 + DAY), "error": "TimeoutError"}])
        app.failing["efficiency"] = {"since": T0, "error": "OSError"}       # the pass before it failed: this one is stuck
        self.assertEqual(app.failing_sources(), [{"source": "efficiency", "since": iso(T0), "error": "TimeoutError"}])
        app.failing.clear()
        self.src.poll()                           # nobody waits for it
        self.src.poll(serve=True)
        self.go.set()
        while self.src.stuck() is not None:
            time.sleep(0.01)
        self.assertEqual(app.failing_sources(), [])

    def test_a_pass_that_fails_after_its_read_is_told_until_one_has_worked(self):
        """The records are fresh then, whoever's pass it was: the day's measures and files are what is missing."""
        self.go.set()
        self.src.store = mock.Mock()
        with mock.patch.object(self.src, "record_base", side_effect=ValueError):
            self.src.poll(serve=True)             # a request's
        for _ in range(2):
            self.assertRaises(ValueError, self.src.poll)
            self.src.poll(serve=True)
        self.now += DAY
        with mock.patch.object(self.src, "record_base"):
            self.src.poll()
        self.src.poll()

    def test_a_first_pass_that_does_not_end_is_not_waited_for_for_ever(self):
        self.ask()
        self.assertTrue(self.begun.wait(10))
        with mock.patch.object(ES, "STUCK_SECONDS", 0.2):
            self.assertRaises(TimeoutError, self.src.poll, serve=True)

    def test_a_pass_that_fails_leaves_the_next_one_free(self):
        with mock.patch.object(ES.efficiency_records, "read", side_effect=OSError):
            self.assertRaises(OSError, self.src.poll)
        self.go.set()
        self.src.poll()
        self.assertEqual(self.src.records, {"pass": 1})


class Age(Toy):
    GOAL = [{"id": "g-planned", "place": "planned", "req_total": 6, "req_left": 6}]

    def source(self, now, **more):
        return ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                   owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC,
                                   store=H.HistoryStore(":memory:", iso, clock=lambda: now[0]), clock=lambda: now[0], **more)

    def test_records_no_longer_read_make_no_new_figures(self):
        """Today's tokens against an old day's requirements: the last document stays, with its age."""
        now = [T0 + 2 * DAY]
        src = self.source(now, wait=20)
        first = src.doc("")[1]
        self.assertNotIn("kept", first)
        with mock.patch.object(ES.efficiency_records, "read", side_effect=OSError):
            now[0] += 100                         # one read that failed takes nothing away yet
            self.assertNotIn("kept", src.doc("")[1])
            self.assertEqual(list(src.estimates(self.GOAL)), ["g-planned"])
            now[0] += 6 * 3600
            code, doc = src.doc("")
            self.assertEqual((code, doc["kept"]["age_seconds"]), (200, 6 * 3600 + 100))
            self.assertRaises(OSError, src.estimates, self.GOAL)
            self.assertEqual(src.doc("from=" + iso(T0)[:10])[0], 503, "a range with no document yet")
        now[0] += ES.KEPT_SECONDS
        self.assertNotIn("kept", src.doc("")[1], "read again")
        self.assertEqual(list(src.estimates(self.GOAL)), ["g-planned"])

    def test_a_failure_told_again_holds_nothing_of_the_requests_before(self):
        now = [T0 + 2 * DAY]
        src = self.source(now)
        src.poll()
        now[0] += 6 * 3600
        with mock.patch.object(ES.efficiency_records, "read", side_effect=OSError):
            self.assertRaises(OSError, src.poll)
        depths = []
        with mock.patch.object(src, "poll"):      # the next pass is under way
            for _ in range(3):
                try:
                    src.estimates(self.GOAL)
                except OSError as e:
                    depths.append(len(traceback.extract_tb(e.__traceback__)))
        self.assertEqual(len(set(depths)), 1, depths)
        self.assertEqual(len(depths), 3)

    def test_figures_made_during_a_slow_pass_say_how_old_their_records_are(self):
        now = [T0 + 2 * DAY]
        src = self.source(now, wait=20)
        src.poll()
        now[0] += 300
        with mock.patch.object(src, "poll"):      # one is under way
            self.assertEqual(src.doc("")[1]["kept"]["age_seconds"], 300)

    def test_a_slow_pass_that_works_keeps_the_roadmap_s_estimates(self):
        """Its records are as old as it was long when it ends, and older before the next one's are there."""
        now, read = [T0 + 2 * DAY], R.read
        src = self.source(now)

        def slow(**args):
            now[0] += 240
            return read(**args)
        with mock.patch.object(ES.efficiency_records, "read", side_effect=slow):
            self.assertEqual(list(src.estimates(self.GOAL)), ["g-planned"])
        now[0] += 500                             # the next one is slower still, but at work
        src.began = now[0] - 300
        with mock.patch.object(src, "poll"):
            self.assertEqual(list(src.estimates(self.GOAL)), ["g-planned"])
            now[0] += ES.STUCK_SECONDS
            self.assertRaises(TimeoutError, src.estimates, self.GOAL)


if __name__ == "__main__":
    unittest.main()
