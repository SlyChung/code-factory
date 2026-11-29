#!/usr/bin/env python3
"""v19.1 (K3): the kit keeps the record true while agents still work by letters. In a converted vault the floor's work
orders live in the record (orders.json keeps the floor's own bookkeeping, no order), each order's status follows its
stage and holds through the status commands, and a task's state, orders, holds and log are written to the record and
rendered, at once: a kit write never waits on a vault edit.

v18.2's task-state tests run again here on a converted vault: each gives the same answer from the record.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_floor.py'
"""
import json
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_task_state as TS  # noqa: E402

NOW = TS.NOW


class OnTheRecord(TS.TaskState):
    """Every row of v18.2's task states, with the vault converted."""

    def setUp(self):
        super().setUp()
        self.reconvert()

    def reconvert(self):
        import board
        rec = os.path.join(self.vault, "Board", "record")
        if os.path.isdir(rec):
            shutil.rmtree(rec)
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "the notes by hand, for the test")
        board.convert(self.vault, now=NOW)

    def last_commit_paths(self):
        return [p for p in super().last_commit_paths() if not p.startswith("Board/record/")]

    def planned(self, *args, **kw):
        super().planned(*args, **kw)
        goal = os.path.join(self.vault, "Board", "Goals", "clock-g1.md")
        with open(goal) as h:
            text = h.read()
        with open(goal, "w") as h:          # a goal the board reads has its title, as `factory check vault` asks
            h.write(text.replace("# clock-g1\n", "# clock-g1 · The system runs off one clock\n"))
        self.reconvert()

    def chore(self, state):
        super().chore(state)
        self.reconvert()

    def test_an_order_number_in_capitals_is_the_same_order(self):
        with open(self.note, "w") as h:
            h.write(TS.TASK.replace("orders: []", "orders: [%s]" % ("WO-%d" % 1)))
        self.git("commit", "-q", "-am", "the vault's spelling")
        self.reconvert()
        n = self.claimed()
        self.assertEqual(self.props()[0]["orders"], ["WO-%d" % 1], "one order, in the note's own spelling: %s" % n)

    def test_a_dirty_note_is_left_then_reported_after_the_wait(self):
        """Replaced: a kit write never waits on a vault edit (the brief, K3)."""
        n = self.issue()
        with open(self.note, "a") as h:
            h.write("\nA hand edit the fence would have refused.\n")
        self.work_order(n)
        self.floor_pass()
        props, text = self.props()
        self.assertEqual(props["state"], "claimed", "at once")
        self.assertNotIn("A hand edit", text, "the note is the record's")
        import floor
        self.assertFalse([f for f in floor.findings(self.config()) if "clock-t2" in f["what"]], "no wait, no Health line")
        import board
        replaced = [e for e in board.log_entries(self.vault) if e.get("id") == "clock-t2" and e.get("replaced")]
        self.assertTrue(replaced, "the record's log says a hand edit was replaced")


class Orders(TS.TaskState):
    def setUp(self):
        super().setUp()
        import board
        self.board = board
        board.convert(self.vault, now=NOW)

    def record(self, n):
        return self.board.load(self.vault).orders[n]

    def test_every_floor_stage_maps_to_exactly_one_status(self):
        import floor
        stages = list(floor.STAGES) + [floor.ISSUED, floor.UNPLACED, floor.WITHDRAWN]
        self.assertEqual(sorted(self.board.STAGE_STATUS), sorted(stages))
        for stage, status in self.board.STAGE_STATUS.items():
            self.assertIn(status, self.board.STATUSES + ("withdrawn",), stage)

    def test_the_orders_live_in_the_record_and_their_status_follows_the_stage(self):
        n = self.issue()
        with open(os.path.join(self.root, "_tools", "floor", "orders.json")) as h:
            self.assertEqual(json.load(h)["orders"], {}, "no order kept twice")
        self.assertEqual((self.record(n)["status"], self.record(n)["agent"], self.record(n)["task"]),
                         ("open", "builders", "clock-t2"))
        self.work_order(n)
        self.floor_pass()
        self.assertEqual((self.record(n)["stage"], self.record(n)["status"]), ("tests out", "picked"))
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "reported")
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.assertEqual((self.record(n)["stage"], self.record(n)["status"]), ("code out", "picked"))
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "reported")
        self.verdict("done accepted", "def5678")
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "done")
        self.assertEqual(self.board.rollup(self.board.load(self.vault), "clock-t2"), "done")
        self.assertEqual(self.board.disagreements(self.board.load(self.vault)), [])

    def test_a_letter_owed_holds_the_order_on_a_question_and_its_answer_frees_it(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        q = self.put("keeper", "2026-11-13-builders-clock-t2-%s-which-branch.md" % n,
                     [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision"), ("Task", "clock-t2")],
                     "Which branch?\n")
        self.floor_pass()
        o = self.record(n)
        self.assertEqual(o["status"], "held")
        rec = self.board.load(self.vault)
        (kind, qid), = [(l["kind"], l["id"]) for l in o["links"]]
        self.assertEqual(kind, "question")
        self.assertEqual((rec.questions[qid]["to"], rec.questions[qid]["letter"]), ("keeper", os.path.basename(q)[:-3]))
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)
        os.rename(q, os.path.join(self.root, "mail", "keeper", "handled", os.path.basename(q)))
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "picked", "freed, and back with its trade at its stage")
        self.assertTrue(self.board.load(self.vault).questions[qid]["answer"])

    def test_the_kit_s_own_commits_to_the_record_start_nothing(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.poked.clear()
        self.floor_pass(now=NOW + 60)
        self.assertEqual(self.poked, [], "a pass after the kit's own commits pokes nobody")

    def test_health_reads_the_orders_from_the_record_and_counts_what_disagrees(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        import floor
        h = floor.health(self.config(), NOW + 3600)
        self.assertEqual(h["board"], {"disagreements": [], "for_owner": []})
        self.put("keeper", "2026-11-13-builders-clock-t2-%s-which-branch.md" % n,
                 [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision"), ("Task", "clock-t2")], "Which?\n")
        self.floor_pass()
        held_at = self.board.load(self.vault).orders[n]["since"]
        h = floor.health(self.config(), held_at + 30 * 3600)
        self.assertEqual([o["order"] for o in h["held"]], [n], "held, read from the record (orders.json keeps none)")
        self.assertEqual([(o["order"], o["why"]) for o in h["board"]["for_owner"]], [(n, "held 30 h")])
        self.board.change(self.vault, "clock-t2", {"state": "done"}, who="kit", now=NOW)      # kept done, orders not
        h = floor.health(self.config(), held_at + 3600)
        self.assertEqual(h["board"]["disagreements"], [{"task": "clock-t2", "kept": "done", "worked_out": "not done"}])

for _name in dir(TS.TaskState):     # Orders adds only its own rows; OnTheRecord runs the task states again
    if _name.startswith("test_") and _name not in Orders.__dict__:
        setattr(Orders, _name, None)


if __name__ == "__main__":
    unittest.main()
