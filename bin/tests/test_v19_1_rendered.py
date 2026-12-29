#!/usr/bin/env python3
"""v19.1 (K5): the goal and task notes are rendered by the kit from the record at every change, at today's paths and
block IDs, so every link in the vault still resolves; each says it is generated; `factory check vault` finds nothing on a
rendered board it did not find on the notes it replaced. (A hand edit is the fence's to refuse: run_suite.py, BOARD.)

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_rendered.py'
"""
import os
import re
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_record as R  # noqa: E402

SPEC = """---
type: spec
---

# The Tick Clock

The store commits each tick. ^clock-store-commits
"""
DECISION = """---
type: decision
by: owner
---

# D-0001 One commit a tick

Proven by [[p1-t2-builders#^t2-r1]] and [[p1-clock1#^p1-clock1-r1]].
"""
CONFORMANCE = """---
type: conformance
task: "[[p1-t2-builders]]"
---

# p1-t2-builders conformance

| Requirement | Test | Result |
| --- | --- | --- |
| [[p1-t2-builders#^t2-r1]] | test_one_commit | passing |
"""
LINK_RE = re.compile(r"\[\[([^\]|#]+)#\^([^\]|]+)\]\]")


class Rendered(W.Watch):
    def setUp(self):
        super().setUp()
        shutil.rmtree(os.path.join(self.root, "vault"))
        self.vault = R.toy_vault(self.root)
        for rel, text in (("Specs/The Tick Clock.md", SPEC), ("Decisions/p1-clock1/D-0001 One commit a tick.md", DECISION),
                          ("Conformance/p1-clock1/p1-t2-builders.md", CONFORMANCE)):
            path = os.path.join(self.vault, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(text)
        R.git(self.vault, "add", "-A")
        R.git(self.vault, "commit", "-q", "-m", "the spec, a decision, a conformance note")
        import board
        import fleetcheck
        self.board, self.fleetcheck = board, fleetcheck

    def check(self):
        return sorted((f["path"], f["rule"], f["found"]) for f in self.fleetcheck.check_vault(self.config()))

    def links_resolve(self):
        """Every [[note#^block]] in the spec, the decision and the conformance note names a block its note holds."""
        missing = []
        for rel in ("Decisions/p1-clock1/D-0001 One commit a tick.md", "Conformance/p1-clock1/p1-t2-builders.md"):
            with open(os.path.join(self.vault, rel)) as h:
                for note, block in LINK_RE.findall(h.read()):
                    hits = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(self.vault, "Board")) for f in fs
                            if f == note + ".md"]          # a board note's ID (Conformance/ files share the name)
                    text = open(hits[0]).read() if hits else ""
                    if not re.search(r"(?m)\^%s\s*$" % re.escape(block), text):
                        missing.append((rel, note, block))
        return missing

    def test_check_vault_finds_nothing_new_on_a_rendered_board(self):
        before = self.check()
        self.board.convert(self.vault, now=W.NOW)
        self.assertEqual(self.check(), before)
        self.board.change(self.vault, "p1-t2-builders", {"rank": "4", "log": "11-29 ranked"}, who="vault", now=W.NOW)
        self.board.add_requirement(self.vault, "p1-t2-builders", "The store keeps every tick.", who="vault", now=W.NOW)
        self.assertEqual(self.check(), before)

    def test_links_to_requirements_resolve_after_a_change(self):
        self.assertEqual(self.links_resolve(), [])
        self.board.convert(self.vault, now=W.NOW)
        self.board.change(self.vault, "p1-t2-builders", {"rank": "4"}, who="vault", now=W.NOW)
        self.board.add_requirement(self.vault, "p1-t2-builders", "The store keeps every tick.", who="vault", now=W.NOW)
        self.board.change(self.vault, "p1-clock1", {"target": "2026-12"}, who="vault", now=W.NOW)
        self.assertEqual(self.links_resolve(), [])
        self.assertTrue(os.path.isfile(os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t2-builders.md")), "today's path")

    def test_each_rendered_note_says_it_is_generated(self):
        self.board.convert(self.vault, now=W.NOW)
        for rel in ("Board/Tasks/p1-clock1/p1-t2-builders.md", "Board/Tasks/p1-gauge2/p1-t1301-builders.md", "Board/Goals/p1-clock1.md"):
            with open(os.path.join(self.vault, rel)) as h:
                self.assertIn(self.board.GENERATED, h.read(), rel)

    def test_a_rendered_note_is_never_read_back_as_the_source(self):
        self.board.convert(self.vault, now=W.NOW)
        note = os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t2-builders.md")
        with open(note) as h:
            text = h.read()
        with open(note, "w") as h:            # a hand edit past the fence
            h.write(text.replace("rank: 2", "rank: 99"))
        import floor
        self.assertEqual(floor.task_props(self.config(), "p1-t2-builders")["rank"], "2")
        self.assertEqual(dict(self.board.note_texts(self.vault, "Tasks"))["Board/Tasks/p1-clock1/p1-t2-builders.md"].count(
            "rank: 2"), 1)


class EveryReader(Rendered):
    """v19.1 (K7): the vault's one note reader (vaultnotes, under the check, the monitor's Board, citations and the
    data tools) reads a board note from the record in a converted vault, and lists the board from it."""

    def test_the_shared_reader_reads_the_record_not_the_file(self):
        import vaultnotes
        self.board.convert(self.vault, now=W.NOW)
        note = os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t2-builders.md")
        with open(note) as h:
            text = h.read()
        with open(note, "w") as h:            # a hand edit past the fence
            h.write(text.replace("rank: 2", "rank: 99"))
        self.assertIn("rank: 2", vaultnotes.read_note(note))
        stray = os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t9-builders.md")
        with open(stray, "w") as h:
            h.write(text.replace("p1-t2-builders", "p1-t9-builders"))
        listed = [rel for rel, _ in vaultnotes.grouped_notes(os.path.join(self.vault, "Board", "Tasks"), vault=self.vault)]
        self.assertNotIn(os.path.join("p1-clock1", "p1-t9-builders.md"), listed, "a note the record does not hold is not read")
        self.assertIn(os.path.join("p1-clock1", "p1-t2-builders.md"), listed)
        with self.assertRaises(vaultnotes.Malformed):
            vaultnotes.read_note(stray)

    def test_an_unreadable_record_moves_nothing_and_says_so(self):
        import vaultnotes
        self.board.convert(self.vault, now=W.NOW)
        with open(os.path.join(self.vault, "Board/record/tasks/p1-clock1/p1-t2-builders.json"), "w") as h:
            h.write("{ not json")
        with self.assertRaises(vaultnotes.Malformed) as e:
            vaultnotes.read_note(os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t2-builders.md"))
        self.assertIn("record", str(e.exception))
        import floor
        # v19.3 (K1): the planner's list, where the orchestrator's was
        self.assertEqual(floor.planner_jobs(self.config(), W.NOW), [], "nothing moves")   # v19.2 (K9)


if __name__ == "__main__":
    unittest.main()
