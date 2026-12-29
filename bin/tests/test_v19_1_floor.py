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
        goal = os.path.join(self.vault, "Board", "Goals", "p1-clock1.md")
        with open(goal) as h:
            text = h.read()
        with open(goal, "w") as h:          # a goal the board reads has its title, as `factory check vault` asks
            h.write(text.replace("# p1-clock1\n", "# p1-clock1 · The system runs off one clock\n"))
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



# v19.2 (K4): the stages go. In a converted vault no letter moves an order, holds it or sets a task's state: the forms
# do, and the floor works the state out (test_v19_2_no_stages, test_v19_2_kit_writes). The rows of v18.2's task states
# that a letter drove are retired here, with this class's own three (a question naming the task, a done not accepted, a
# dirty note); the two write rows (a hand edit, a held index) are carried onto the forms in test_v19_2_kit_writes.
RETIRED = ("test_a_chore_done_accepted_is_done_with_no_letter_to_mark_built", "test_a_done_accepted_a_trade_wrote_is_left",
           "test_a_done_letter_naming_the_order_in_capitals_moves_it", "test_a_failed_commit_puts_the_note_back_and_tries_again",
           "test_done_accepted_is_done_and_the_vault_gets_one_letter", "test_every_order_code_done_proposes_the_task_done",
           "test_the_first_order_dispatched_claims_the_task", "test_a_question_naming_the_task_holds_it_and_its_answer_releases_it",
           "test_done_not_accepted_reopens_it_with_the_verdict_linked", "test_a_dirty_note_is_left_then_reported_after_the_wait")
for _name in RETIRED:
    setattr(OnTheRecord, _name, None)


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

    def test_the_orders_live_in_the_record(self):
        # v19.2 (K4): the rest of this row (each stage's letter moving the status) retired with the stages; a letter
        # owed a reply no longer holds an order (test_v19_2_no_stages)
        n = self.issue()
        with open(os.path.join(self.root, "_tools", "floor", "orders.json")) as h:
            self.assertEqual(json.load(h)["orders"], {}, "no order kept twice")
        self.assertEqual((self.record(n)["status"], self.record(n)["agent"], self.record(n)["task"]),
                         ("open", "builders", "p1-t2-builders"))

    def test_the_kit_s_own_commits_to_the_record_start_nothing(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.poked.clear()
        self.floor_pass(now=NOW + 60)
        self.assertEqual(self.poked, [], "a pass after the kit's own commits pokes nobody")

    def test_health_reads_the_orders_from_the_record(self):
        n = self.issue()
        self.board.pick(self.vault, n, who="builders", now=NOW)
        self.floor_pass()
        import floor
        h = floor.health(self.config(), NOW + 3600)
        self.assertEqual(h["board"], {"for_owner": []})            # v19.2 (K8): the disagreements count went
        self.board.ask(self.vault, n, "keeper", "Which branch?", "builders", NOW)      # v19.2: held by the ask form
        self.floor_pass()
        held_at = self.board.load(self.vault).orders[n]["since"]
        h = floor.health(self.config(), held_at + 30 * 3600)
        self.assertEqual([o["order"] for o in h["held"]], [n], "held, read from the record (orders.json keeps none)")
        self.assertEqual([(o["order"], o["why"]) for o in h["board"]["for_owner"]], [(n, "held 30 h")])

for _name in dir(TS.TaskState):     # Orders adds only its own rows; OnTheRecord runs the task states again
    if _name.startswith("test_") and _name not in Orders.__dict__:
        setattr(Orders, _name, None)


if __name__ == "__main__":
    unittest.main()
