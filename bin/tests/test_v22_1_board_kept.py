#!/usr/bin/env python3
"""v22.1 (K3): the board is read once while nothing has changed, and never served old.

  at rest     a reader that asks again when no file of the record has changed gets the same record and opens none of it
  never old   what another process writes, replaces, adds, removes, breaks or closes is seen at the next read; a file
              changed too lately to be told from its next change is read again until it is old enough
  a copy      what one caller does to its record reaches no other
  one look    a loop inside board.look looks once; a write by this process inside it is seen

The watcher's own turn at rest is counted in test_v20_1_floor_reads.py.

    python3 -m unittest discover -s bin/tests -p 'test_v22_1_board_kept.py'
"""
import json
import os
import subprocess
import sys
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))

COUNTING, OPENED = [None], []


def _audit(event, args):
    if COUNTING[0] and event == "open" and isinstance(args[0], str) and args[0].startswith(COUNTING[0]) \
            and args[0].endswith(".json"):
        OPENED.append(os.path.basename(args[0]))


sys.addaudithook(_audit)     # inert unless a test is counting


class Kept(C.Board):
    def setUp(self):
        super().setUp()
        self.top = os.path.join(self.vault, "Board", "record")
        self.aged()

    def aged(self):
        """The record's files old enough to be trusted: the time after which a change must show is made none here."""
        patch = mock.patch.object(self.board, "SETTLED_NS", -10 ** 9, create=True)
        patch.start()
        self.addCleanup(patch.stop)

    def opened(self, fn, *args):
        del OPENED[:]
        COUNTING[0] = self.top
        try:
            self.got = fn(*args)
        finally:
            COUNTING[0] = None
        return sorted(OPENED)

    def path(self, tid="p1-t2-builders"):
        return os.path.join(self.vault, self.board.load(self.vault).rel[tid])

    def elsewhere(self, code, *args):
        """Run code in another process: its arguments are sys.argv[1:]."""
        r = subprocess.run([sys.executable, "-c", "import json, os, sys\n" + code] + list(args), capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def everything(self, rec):
        return json.dumps([[getattr(rec, k) for k in self.board.KINDS], rec.rel], sort_keys=True)


class AtRest(Kept):
    def test_a_second_read_opens_no_file_and_gives_the_same_record(self):
        first = self.everything(self.board.load(self.vault))
        for read in (self.board.load, self.board.load_cached):
            self.assertEqual(self.opened(read, self.vault), [], read.__name__)
            self.assertEqual(self.everything(self.got), first)

    def test_the_floor_s_orders_and_one_item_open_none_either(self):
        self.board.add_order(self.vault, "p1-t2-builders", "builders", C.W.NOW, who="planner")
        first = self.board.floor_orders(self.vault), self.board.load(self.vault).tasks["p1-t2-builders"]
        self.assertEqual(self.opened(self.board.floor_orders, self.vault), [])
        self.assertEqual(self.got, first[0])
        self.assertEqual(self.opened(self.board.item, self.vault, "tasks", "p1-t2-builders"), [])
        self.assertEqual(self.got, first[1])
        self.assertEqual(self.opened(self.board.note_item, self.vault, first[1]["note"]), [])
        self.assertEqual(self.got, first[1])
        self.assertIsNone(self.board.item(self.vault, "tasks", "p1-t999-builders"))

    def test_what_a_caller_changes_reaches_no_other(self):
        for read in (self.board.load, self.board.load_cached):
            mine = read(self.vault)
            mine.tasks["p1-t2-builders"]["front"]["state"] = "scribbled"
            del mine.goals["p1-clock1"]
            mine.rel.clear()
            other = read(self.vault)
            self.assertNotEqual(other.tasks["p1-t2-builders"]["front"]["state"], "scribbled")
            self.assertIn("p1-clock1", other.goals)
            self.assertTrue(other.rel)
        one = self.board.item(self.vault, "tasks", "p1-t2-builders")
        one["front"]["state"] = "scribbled"
        self.assertNotEqual(self.board.item(self.vault, "tasks", "p1-t2-builders")["front"]["state"], "scribbled")


SET_RANK = ("p = sys.argv[1]\nitem = json.load(open(p))\nitem['front']['rank'] = sys.argv[2]\n"
            "with open(p + '.tmp', 'w') as h:\n    json.dump(item, h)\nos.replace(p + '.tmp', p)\n")
IN_PLACE = "p = sys.argv[1]\nitem = json.load(open(p))\nitem['front']['rank'] = sys.argv[2]\njson.dump(item, open(p, 'w'))\n"


class NeverOld(Kept):
    def rank(self):
        ranks = {self.board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"],
                 self.board.load_cached(self.vault).tasks["p1-t2-builders"]["front"]["rank"],
                 self.board.item(self.vault, "tasks", "p1-t2-builders")["front"]["rank"]}
        self.assertEqual(len(ranks), 1)
        return ranks.pop()

    def test_a_write_by_a_second_process_is_seen_at_the_next_read(self):
        path = self.path()
        for how, rank in ((SET_RANK, "71"), (IN_PLACE, "72")):          # neither writes a line of the log
            self.rank()
            self.elsewhere(how, path, rank)
            self.assertEqual(self.rank(), rank)
        r = self.run_board("set", "p1-t2-builders", "rank=73", where="vault")
        if r.returncode == 0:
            self.assertEqual(self.rank(), "73")

    def test_only_the_file_that_changed_is_opened(self):
        path = self.path()
        self.board.load(self.vault)
        self.elsewhere(SET_RANK, path, "71")
        self.assertEqual(self.opened(self.board.load, self.vault), [os.path.basename(path)])

    def test_a_file_added_and_one_taken_away_are_seen(self):
        path = self.path()
        self.board.load(self.vault)
        new = os.path.join(os.path.dirname(path), "p1-t88-builders.json")
        self.elsewhere("item = json.load(open(sys.argv[1]))\nitem['id'] = 'p1-t88-builders'\n"
                       "json.dump(item, open(sys.argv[2], 'w'))\n", path, new)
        self.assertIn("p1-t88-builders", self.board.load(self.vault).tasks)
        os.remove(new)
        self.assertNotIn("p1-t88-builders", self.board.load(self.vault).tasks)
        self.assertIsNone(self.board.item(self.vault, "tasks", "p1-t88-builders"))

    def test_a_file_that_cannot_be_read_raises_by_name_every_time_and_is_read_once_mended(self):
        path = self.path()
        with open(path) as h:
            good = h.read()
        self.board.load(self.vault)
        breaks = {"half a file": lambda: self.put(path, good[:40]), "another's id": lambda: self.put(path, '{"id": "x"}')}
        if os.geteuid() != 0:
            breaks["closed to this user"] = lambda: os.chmod(path, 0)
        for name, do in breaks.items():
            with self.subTest(name):
                do()
                for read in (self.board.load, self.board.load_cached, self.board.load):
                    with self.assertRaises(self.board.Unreadable) as e:
                        read(self.vault)
                    self.assertIn("p1-t2-builders.json", str(e.exception))
                with self.assertRaises(self.board.Unreadable):      # one item too: the record is whole or is not read
                    self.board.item(self.vault, "goals", "p1-clock1")
                os.chmod(path, 0o644)
                self.put(path, good)
                self.assertIn("p1-t2-builders", self.board.load(self.vault).tasks)

    def put(self, path, text):
        with open(path, "w") as h:
            h.write(text)

    def test_a_schema_this_kit_does_not_read_is_refused_after_a_good_read(self):
        self.board.load(self.vault)
        self.put(os.path.join(self.top, "board.json"), json.dumps({"schema": self.board.SCHEMA + 1}))
        for _ in range(2):
            with self.assertRaises(self.board.Unreadable):
                self.board.load(self.vault)


class TwoWritesInOneTick(Kept):
    """Two writes inside the file system's time resolution, the file the same length and in the same place: nothing a
    stat says tells them apart. The stat here says so on purpose: every time on it is cut to its ten seconds."""

    def aged(self):
        pass

    def test_the_second_is_seen(self):
        path = self.path()
        self.put_rank(path, "71")
        real = os.stat

        def coarse(p, *args, **kw):
            st = real(p, *args, **kw)
            if p != path:
                return st
            cut = 10 * 10 ** 9
            return mock.Mock(st_dev=st.st_dev, st_ino=1, st_size=st.st_size, st_mode=st.st_mode, st_uid=st.st_uid,
                             st_gid=st.st_gid, st_mtime_ns=self.tick // cut * cut, st_ctime_ns=self.tick // cut * cut)
        self.tick = real(path).st_ctime_ns
        with mock.patch.object(self.board.os, "stat", coarse), \
                mock.patch.object(self.board, "SETTLED_NS", 20 * 10 ** 9, create=True):
            self.assertEqual(self.board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"], "71")
            self.put_rank(path, "72")
            self.assertEqual(self.board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"], "72")

    def put_rank(self, path, rank):
        with open(path) as h:
            item = json.load(h)
        item["front"]["rank"] = rank
        with open(path, "w") as h:
            json.dump(item, h)

    def test_a_file_just_written_is_opened_until_it_is_old_enough(self):
        name = os.path.basename(self.path())
        self.board.load(self.vault)
        self.assertIn(name, self.opened(self.board.load, self.vault))
        with mock.patch.object(self.board, "SETTLED_NS", -10 ** 9, create=True):
            self.board.load(self.vault)
            self.assertEqual(self.opened(self.board.load, self.vault), [])


class OneLook(Kept):
    def test_a_loop_looks_at_the_files_once(self):
        looks = []
        real = self.board._read_kept
        with mock.patch.object(self.board, "_read_kept", lambda *a: looks.append(a[1]) or real(*a)):
            with self.board.look(self.vault):
                for tid in sorted(self.board.load(self.vault).tasks):
                    self.assertEqual(self.board.item(self.vault, "tasks", tid)["id"], tid)
        self.assertEqual(len(looks), len(set(looks)))

    def test_another_process_s_write_inside_it_is_seen_after_it(self):
        path = self.path()
        with self.board.look(self.vault):
            before = self.board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"]
            self.elsewhere(SET_RANK, path, "71")
            self.assertEqual(self.board.item(self.vault, "tasks", "p1-t2-builders")["front"]["rank"], before)
        self.assertEqual(self.board.item(self.vault, "tasks", "p1-t2-builders")["front"]["rank"], "71")

    def test_this_process_s_own_write_inside_it_is_seen_inside_it(self):
        with self.board.look(self.vault):
            before = set(self.board.load(self.vault).orders)
            oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", C.W.NOW, who="planner")
            self.assertEqual(set(self.board.load(self.vault).orders) - before, {oid})
            self.assertEqual(self.board.item(self.vault, "orders", oid)["id"], oid)

    def test_a_write_inside_it_starts_from_the_record_as_it_is(self):
        """The second review of v22.1: a write is a read, an edit and a write back; from the look's old record, it took
        back what another process had changed since."""
        path = self.path()
        with self.board.look(self.vault):
            self.board.load(self.vault)
            self.elsewhere(SET_RANK, path, "71")
            self.board.change(self.vault, "p1-t2-builders", {"log": "a line"}, "planner", C.W.NOW)
        self.assertEqual(self.board.item(self.vault, "tasks", "p1-t2-builders")["front"]["rank"], "71")

    def test_the_floor_opens_no_task_from_a_look_that_is_over(self):
        """The second review of v22.1: opens_pass wrote inside its look."""
        import floor
        self.board.change(self.vault, "p1-t2-builders", {"state": "planned", "waits_for": []}, "planner", C.W.NOW, _derived=True)
        written = []

        def write(config, task, now, **change):
            import board
            self.assertEqual(board._looks(), {})
            written.append(task)
        with mock.patch.object(floor, "queue_write", write):
            self.assertIn(("p1-t2-builders", "open"), floor.opens_pass(self.config(), C.W.NOW))
        self.assertIn("p1-t2-builders", written)

    def test_the_floor_asks_everything_again_before_it_opens_a_task(self):
        """The third review of v22.1: only the task's own state was, so a wait added since the look was passed over."""
        import floor
        self.board.change(self.vault, "p1-t2-builders", {"state": "planned", "waits_for": []}, "planner", C.W.NOW, _derived=True)
        real, found = floor.may_open, floor.may_open(self.config())
        self.assertIn("p1-t2-builders", found)
        for field, value in (("waits_for", ["[[p1-t1301-builders]]"]), ("after", ["[[p1-gauge2]]"])):
            with self.subTest(field):
                if field == "after":
                    self.board.change(self.vault, "p1-t2-builders", {"waits_for": []}, "planner", C.W.NOW)
                rec = self.board.load(self.vault).tasks["p1-t2-builders"]
                rec["front"][field] = value
                with open(self.path(), "w") as h:
                    json.dump(rec, h)
                with mock.patch.object(floor, "may_open",
                                          lambda config, only=None: real(config, only) if only else found), \
                        mock.patch.object(floor, "queue_write") as write:
                    self.assertEqual(floor.opens_pass(self.config(), C.W.NOW), [])
                write.assert_not_called()

    def test_an_unreadable_record_raises_inside_it_too(self):
        path = self.path()
        with open(path, "w") as h:
            h.write("{")
        with self.board.look(self.vault):
            for _ in range(2):
                with self.assertRaises(self.board.Unreadable):
                    self.board.load(self.vault)

    def test_another_thread_that_finds_it_unreadable_leaves_a_look_what_it_read(self):
        """The review of v22.1: that thread emptied the record this one's look holds, and the next read here was a
        TypeError no reader expects."""
        path = self.path()
        with self.board.look(self.vault):
            first = self.everything(self.board.load(self.vault))
            with open(path, "w") as h:
                h.write("{")
            said = []

            def other():
                try:
                    self.board.load(self.vault)
                except self.board.Unreadable as e:
                    said.append(e)
            thread = threading.Thread(target=other)
            thread.start()
            thread.join()
            self.assertEqual(len(said), 1)
            self.assertEqual(self.everything(self.board.load(self.vault)), first)

    def test_a_reader_of_every_note_looks_once(self):
        """The review of v22.1: the monitor's readers looked at every file of the record once for each note."""
        import board_source
        import efficiency_records
        import factorytimes
        import fleetcheck
        import health_source
        config = self.config()
        readers = {"board_source.read_vault": lambda: board_source.read_vault(self.vault),
                   "health_source.vault_chores": lambda: health_source.vault_chores(self.vault),
                   "efficiency_records.read_tasks": lambda: efficiency_records.read_tasks(self.vault),
                   "efficiency_records.notes_history": lambda: efficiency_records.notes_history(self.vault),
                   "factorytimes._task_goals": lambda: factorytimes._task_goals(config),
                   "fleetcheck.Check.read": lambda: fleetcheck.Check(config).read()}
        real = self.board._read_kept
        for name, read in readers.items():
            looks = []
            with self.subTest(name), mock.patch.object(sys.modules["board"], "_read_kept",
                                                       lambda *a: looks.append(a[1]) or real(*a)):
                read()
                self.assertTrue(looks, "it reads the record")
                self.assertEqual(len(looks), len(set(looks)))


if __name__ == "__main__":
    unittest.main()
