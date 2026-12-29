#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 1: a reader of the board undid a write in flight, and a kill after the
commit undid a committed change. Every read ran the journal's undo, without the lock, so a reader that came during a
write put the files back under the writer, and a journal left by a kill after the commit was replayed over a change
already in the repository.

Now only a writer recovers, under the lock; a reader never does (it takes the lock shared, so it never sees a write
half done). A journal whose paths already match HEAD is a write that landed: it is dropped, nothing restored. "Nothing
to commit" with HEAD already holding the new text is success.

    python3 -m unittest discover -s bin/tests -p 'test_review43_writes.py'
"""
import os
import subprocess
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)

import board  # noqa: E402
import test_v19_1_record as R  # noqa: E402

TASK_JSON = "Board/record/tasks/p1-clock1/p1-t2-builders.json"
TASK_NOTE = "Board/Tasks/p1-clock1/p1-t2-builders.md"


class Writes(R.Base):
    def setUp(self):
        super().setUp()
        board.convert(self.vault, now=R.NOW)

    def head(self):
        return R.git(self.vault, "rev-parse", "HEAD").strip()

    def status(self):
        return R.git(self.vault, "status", "--porcelain").strip()

    def committed_rank(self):
        import json
        return json.loads(R.git(self.vault, "show", "HEAD:" + TASK_JSON))["front"]["rank"]

    def test_a_read_during_a_slow_commit_leaves_the_write_landed_and_the_tree_clean(self):
        real = board.git
        seen = {}

        def reader():
            try:
                seen["rank"] = board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"]
            except Exception as problem:       # noqa: BLE001 - reported below
                seen["error"] = problem

        def slow(vault, *args):
            if args[:1] == ("commit",):
                t = threading.Thread(target=reader)
                t.start()
                t.join(1.0)                    # a reader that waits on the lock is still waiting: the write goes on
                seen["thread"] = t
            return real(vault, *args)
        board.git = slow
        try:
            board.change(self.vault, "p1-t2-builders", {"rank": "5"}, who="vault", now=R.NOW)
        finally:
            board.git = real
        seen["thread"].join(10)
        self.assertNotIn("error", seen)
        self.assertEqual(self.committed_rank(), "5")
        self.assertEqual(self.status(), "")
        self.assertEqual(seen.get("rank"), "5", "the reader saw the write whole, after it")

    def test_a_kill_after_the_commit_keeps_the_change(self):
        real = os.remove
        journal = board._private(self.vault, "board-journal.json")

        def killed(path, *a, **k):
            if path == journal:
                raise SystemExit("killed")      # after the commit, before the journal goes
            return real(path, *a, **k)
        board.os.remove = killed
        try:
            with self.assertRaises(SystemExit):
                board.change(self.vault, "p1-t2-builders", {"rank": "5"}, who="vault", now=R.NOW)
        finally:
            board.os.remove = real
        self.assertEqual(self.committed_rank(), "5")
        self.assertEqual(board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"], "5", "the next read keeps it")
        self.assertEqual(self.status(), "")
        board.change(self.vault, "p1-t1301-builders", {"rank": "4"}, who="vault", now=R.NOW)     # the next write recovers
        self.assertEqual(self.committed_rank(), "5", "the landed write is not undone by the next one")
        self.assertFalse(os.path.exists(journal))
        self.assertEqual(self.status(), "")

    def test_nothing_to_commit_with_head_holding_the_text_is_success(self):
        text = self.read(TASK_JSON)
        head = self.head()
        board.write_files(self.vault, {TASK_JSON: text}, "board: the same text")
        self.assertEqual(self.head(), head)
        self.assertFalse(os.path.exists(board._private(self.vault, "board-journal.json")))

    def test_two_processes_every_write_lands_while_another_reads(self):
        stop = os.path.join(self.root, "stop")
        code = ("import os, sys, time\nsys.path.insert(0, %r)\nimport vaultnotes\nn = 0\n"
                "while not os.path.exists(%r):\n"
                "    vaultnotes.read_note(%r)\n    n += 1\n    time.sleep(0.01)\nprint(n)\n" % (
                    BIN, stop, os.path.join(self.vault, TASK_NOTE)))
        reader = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        errors, n, until = [], 0, time.time() + 1.5
        try:
            while time.time() < until:
                n += 1
                try:
                    board.change(self.vault, "p1-t2-builders", {"rank": str(n)}, who="vault", now=R.NOW)
                except Exception as problem:       # noqa: BLE001 - counted below
                    errors.append(problem)
        finally:
            open(stop, "w").close()
            out, err = reader.communicate(timeout=30)
        self.assertEqual(reader.returncode, 0, err)
        self.assertGreater(int(out.strip()), 0, "the reader read")
        self.assertEqual(errors, [], "%d of %d writes failed" % (len(errors), n))
        self.assertEqual(self.committed_rank(), str(n))
        self.assertEqual(board.load(self.vault).tasks["p1-t2-builders"]["front"]["rank"], str(n))
        self.assertEqual(self.status(), "")


if __name__ == "__main__":
    unittest.main()
