#!/usr/bin/env python3
"""v19.1 (K1, K5): the board as one record in the vault's repository (`Board/record/`), the source of the goal and task
notes, which the kit renders from it.

  layout     one file an item (a goal, a task, an order, a question, a run request, a gap, a phase), and `board.json`
             with the schema version; a change to one task rewrites no other goal's data
  round trip a note read into the record renders back with the same front matter, requirement lines and body
  write      one change sets named fields of one item, checks them, writes atomically and commits that change alone,
             with a line in the record's log; a write that dies half way leaves the record as it was (the next
             write undoes one killed half way)
  unreadable a record file that cannot be read stops every reader, by name

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_record.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)

import board  # noqa: E402
import vaultnotes  # noqa: E402

NOW = 1764400000.0
O7, O8 = "wo7", "wo8"          # an order's number, built: no concrete number in a fixture

GOAL = """---
type: goal
id: p1-clock1
phase: 1
spec: ["[[The Tick Clock]]"]
target: 2026-11
after: []
state: working
started: 2026-10-20
tags: [goal]
---

# p1-clock1 · The system runs off one clock

reviewed:: 2026-10-19

setup::
  - unit: store-sync · store
  - owner: install the fence key · fence-key · done 2026-11-20

## Requirements

- No scheduled job remains outside the clock. ^p1-clock1-r1
"""

TASK = """---
type: task
id: p1-t2-builders
goal: "[[p1-clock1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: ["[[p1-t1-builders]]"]
rank: 2
state: held
orders: [O7, O8]
replaces: []
holds: ["[[2026-10-30-store-O7-lock-timeout]]"]
tags: [task]
---

# p1-t2-builders · The store commits each tick

Some prose the vault wrote about the task, kept as it is.

## Requirements

- The store makes exactly one commit for each tick that has observations. ^t2-r1
- The store makes no commit on a tick with no observations. ^t2-r2
- A crash between ticks loses at most one tick's observations. ^t2-r3
  run:: owner · the test kills the store mid-batch, which needs root

## Log

- 10-29 claimed; orders O7, O8
- 10-30 held on the owner
""".replace("O7", O7).replace("O8", O8)

TASK_OTHER_GOAL = """---
type: task
id: p1-t1301-builders
goal: "[[p1-gauge2]]"
builds: []
component: gauge
waits_for: []
rank: 1
state: planned
orders: []
holds: []
tags: [task]
---

# p1-t1301-builders · The gauge reads the clock

## Requirements

- The gauge reads one tick a second. ^t1301-r1
"""


def git(where, *args):
    r = subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return r.stdout


def toy_vault(root):
    vault = os.path.join(root, "vault")
    for rel, text in (("Board/Goals/p1-clock1.md", GOAL), ("Board/Tasks/p1-clock1/p1-t2-builders.md", TASK),
                      ("Board/Tasks/p1-gauge2/p1-t1301-builders.md", TASK_OTHER_GOAL)):
        path = os.path.join(vault, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as h:
            h.write(text)
    git(vault, "init", "-q", "-b", "main")
    git(vault, "add", "-A")
    git(vault, "commit", "-q", "-m", "the board")
    return vault


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.vault = toy_vault(self.root)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def read(self, rel):
        with open(os.path.join(self.vault, rel), encoding="utf-8") as h:
            return h.read()


class RoundTrip(Base):
    def test_a_task_note_reads_into_one_item_and_renders_back(self):
        item = board.task_from_note(TASK, "Board/Tasks/p1-clock1/p1-t2-builders.md")
        self.assertEqual(item["id"], "p1-t2-builders")
        self.assertEqual(item["front"]["waits_for"], ["[[p1-t1-builders]]"])
        self.assertEqual([r["id"] for r in board.requirements(item)], ["t2-r1", "t2-r2", "t2-r3"])
        self.assertEqual(item["log"], ["10-29 claimed; orders %s, %s" % (O7, O8), "10-30 held on the owner"])
        text = board.render(item)
        self.assertEqual(vaultnotes.front_matter(text)[0], vaultnotes.front_matter(TASK)[0])
        self.assertIn(board.GENERATED, text)
        self.assertEqual(text.replace(board.GENERATED + "\n", ""), TASK, "the body comes back line for line")

    def test_a_goal_note_round_trips(self):
        item = board.goal_from_note(GOAL, "Board/Goals/p1-clock1.md")
        self.assertEqual(item["id"], "p1-clock1")
        self.assertEqual(board.render(item).replace(board.GENERATED + "\n", ""), GOAL)

    def test_a_rendered_note_reads_as_the_same_task(self):
        text = board.render(board.task_from_note(TASK, "x.md"))
        self.assertEqual(vaultnotes.parse_task(text, "p1-t2-builders"), vaultnotes.parse_task(TASK, "p1-t2-builders"))


class Layout(Base):
    def setUp(self):
        super().setUp()
        board.convert(self.vault, now=NOW)

    def test_one_file_an_item_and_a_schema_version(self):
        rec = os.path.join(self.vault, "Board", "record")
        with open(os.path.join(rec, "board.json")) as h:
            self.assertEqual(json.load(h)["schema"], board.SCHEMA)
        self.assertTrue(os.path.isfile(os.path.join(rec, "goals", "p1-clock1.json")))
        self.assertTrue(os.path.isfile(os.path.join(rec, "tasks", "p1-clock1", "p1-t2-builders.json")))
        self.assertTrue(os.path.isfile(os.path.join(rec, "tasks", "p1-gauge2", "p1-t1301-builders.json")))

    def test_a_person_can_read_a_task(self):
        with open(os.path.join(self.vault, "Board", "record", "tasks", "p1-clock1", "p1-t2-builders.json")) as h:
            text = h.read()
        self.assertIn('"id": "p1-t2-builders"', text)
        self.assertIn("The store makes exactly one commit for each tick", text)
        self.assertGreater(text.count("\n"), 10, "one field a line, not one long line")

    def test_a_change_to_one_task_rewrites_no_other_goal(self):
        before = git(self.vault, "rev-parse", "HEAD").strip()
        board.change(self.vault, "p1-t2-builders", {"rank": "3"}, who="vault", now=NOW)
        paths = git(self.vault, "diff", "--name-only", before, "HEAD").split()
        self.assertNotIn("Board/record/tasks/p1-gauge2/p1-t1301-builders.json", paths)
        self.assertFalse([p for p in paths if "gauge" in p], paths)

    def test_the_record_loads_whole(self):
        rec = board.load(self.vault)
        self.assertEqual(sorted(rec.tasks), ["p1-t1301-builders", "p1-t2-builders"])
        self.assertEqual(sorted(rec.goals), ["p1-clock1"])


class Write(Base):
    def setUp(self):
        super().setUp()
        board.convert(self.vault, now=NOW)
        self.head = git(self.vault, "rev-parse", "HEAD").strip()

    def test_one_change_one_commit_with_the_record_note_and_log(self):
        board.change(self.vault, "p1-t2-builders", {"rank": "5"}, who="vault", now=NOW)
        paths = sorted(git(self.vault, "show", "--name-only", "--format=", "HEAD").split())
        self.assertEqual(git(self.vault, "rev-list", "--count", "%s..HEAD" % self.head).strip(), "1")
        self.assertIn("Board/record/tasks/p1-clock1/p1-t2-builders.json", paths)
        self.assertIn("Board/Tasks/p1-clock1/p1-t2-builders.md", paths)
        self.assertTrue([p for p in paths if p.startswith("Board/record/log/")], paths)
        self.assertEqual(vaultnotes.front_matter(self.read("Board/Tasks/p1-clock1/p1-t2-builders.md"))[0]["rank"], "5")
        entry = board.log_entries(self.vault)[-1]
        self.assertEqual((entry["id"], entry["who"], entry["fields"]), ("p1-t2-builders", "vault", {"rank": "5"}))

    def test_the_commit_holds_that_change_alone(self):
        with open(os.path.join(self.vault, "Specs.md"), "w") as h:
            h.write("the vault's own edit, not committed\n")
        git(self.vault, "add", "Specs.md")
        board.change(self.vault, "p1-t2-builders", {"rank": "5"}, who="vault", now=NOW)
        self.assertNotIn("Specs.md", git(self.vault, "show", "--name-only", "--format=", "HEAD").split())
        self.assertIn("Specs.md", git(self.vault, "diff", "--cached", "--name-only"), "the vault's staged edit is kept")

    def test_two_changes_to_different_fields_of_one_task_both_land(self):
        import threading
        errors = []

        def one(field, value):
            try:
                board.change(self.vault, "p1-t2-builders", {field: value}, who="vault", now=NOW)
            except Exception as e:      # noqa: BLE001 - reported below
                errors.append(e)
        a = threading.Thread(target=one, args=("rank", "9"))
        b = threading.Thread(target=one, args=("component", "gauge"))
        a.start(), b.start(), a.join(), b.join()
        self.assertEqual(errors, [])
        front = board.load(self.vault).tasks["p1-t2-builders"]["front"]
        self.assertEqual((front["rank"], front["component"]), ("9", "gauge"))

    def test_a_bad_value_is_refused_with_its_fix(self):
        with self.assertRaises(board.Refused) as e:
            board.change(self.vault, "p1-t2-builders", {"rank": "soon"}, who="vault", now=NOW)
        self.assertIn("rank", str(e.exception))
        self.assertIn("a whole number", str(e.exception))
        with self.assertRaises(board.Refused) as e:
            board.change(self.vault, "p1-t2-builders", {"waits_for": ["[[p1-t9-builders]]"]}, who="vault", now=NOW)
        self.assertIn("p1-t9-builders", str(e.exception))
        self.assertEqual(git(self.vault, "rev-parse", "HEAD").strip(), self.head, "nothing written")

    def test_an_unknown_item_is_refused_by_name(self):
        with self.assertRaises(board.Refused) as e:
            board.change(self.vault, "p1-t99-builders", {"rank": "1"}, who="vault", now=NOW)
        self.assertIn("p1-t99-builders", str(e.exception))

    def test_a_write_that_dies_half_way_leaves_the_record_as_it_was(self):
        before = {p: self.read(p) for p in ("Board/record/tasks/p1-clock1/p1-t2-builders.json",
                                            "Board/Tasks/p1-clock1/p1-t2-builders.md")}
        real = os.replace
        calls = []

        def dies(src, dst):
            calls.append(dst)
            if len(calls) == 2:
                raise OSError("the disk went away")
            return real(src, dst)
        board.os.replace = dies
        try:
            with self.assertRaises(OSError):
                board.change(self.vault, "p1-t2-builders", {"rank": "7"}, who="vault", now=NOW)
        finally:
            board.os.replace = real
        for p, text in before.items():
            self.assertEqual(self.read(p), text, p)
        self.assertEqual(git(self.vault, "rev-parse", "HEAD").strip(), self.head)
        self.assertEqual(git(self.vault, "status", "--porcelain").strip(), "")

    def test_a_write_killed_half_way_is_undone_by_the_next_write(self):
        """The second review of #43 (finding 1): only a writer undoes it, under the lock; a reader never does."""
        before = self.read("Board/record/tasks/p1-clock1/p1-t2-builders.json")
        real = os.replace
        calls = []

        def killed(src, dst):
            calls.append(dst)
            if len(calls) == 2:
                raise SystemExit("killed")          # no except clause runs: as a kill between two files
            return real(src, dst)
        board.os.replace = killed
        board._ROLLBACK_ON_ERROR = False
        try:
            with self.assertRaises(SystemExit):
                board.change(self.vault, "p1-t2-builders", {"rank": "7"}, who="vault", now=NOW)
        finally:
            board.os.replace = real
            board._ROLLBACK_ON_ERROR = True
        board.change(self.vault, "p1-t1301-builders", {"rank": "4"}, who="vault", now=NOW)
        self.assertEqual(self.read("Board/record/tasks/p1-clock1/p1-t2-builders.json"), before)
        self.assertEqual(git(self.vault, "status", "--porcelain").strip(), "")


class Unreadable(Base):
    def test_a_record_file_that_cannot_be_read_is_named(self):
        board.convert(self.vault, now=NOW)
        path = os.path.join(self.vault, "Board", "record", "tasks", "p1-clock1", "p1-t2-builders.json")
        with open(path, "w") as h:
            h.write("{ not json")
        with self.assertRaises(board.Unreadable) as e:
            board.load(self.vault)
        self.assertIn("tasks/p1-clock1/p1-t2-builders.json", str(e.exception))

    def test_a_newer_schema_is_not_read(self):
        board.convert(self.vault, now=NOW)
        path = os.path.join(self.vault, "Board", "record", "board.json")
        with open(path, "w") as h:
            json.dump({"schema": board.SCHEMA + 1}, h)
        with self.assertRaises(board.Unreadable) as e:
            board.load(self.vault)
        self.assertIn("schema", str(e.exception))


if __name__ == "__main__":
    unittest.main()
