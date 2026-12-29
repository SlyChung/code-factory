#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 2: `factory board set` wrote any field of any item. For anything but a goal
or a task it set the fields as given, unchecked, so the vault could mark an order done, give it to another agent, or
open and sign a phase; on a task it could set the state, the orders and the holds the kit keeps, which the fence's
TASK_NOTE refused on main.

Now `set` takes a goal or a task only, and each other part is refused naming its own command. A caller other than the
owner is refused a task's kit fields: `state` (except `planned` to `open`, through the readiness gate, and the vault's
own chores), `orders`, `holds` and `log`, each refusal naming what moves it instead.

    python3 -m unittest discover -s bin/tests -p 'test_review43_set.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

ORDER, QUESTION, RUN = "wo3", "q1", "run4"


class Set(C.Board):
    def setUp(self):
        super().setUp()
        b, v = self.board, self.vault
        b.add_order(v, "p1-t2-builders", "builders", now=W.NOW, number=ORDER)
        b.add_phase(v, "1", who="owner", now=W.NOW)
        b.add(v, "questions", {"id": QUESTION, "asked": "which store?", "by": "builders", "to": "keeper", "answer": None,
                               "orders": [ORDER], "at": W.NOW}, who="kit", now=W.NOW)
        b.add(v, "runs", {"id": RUN, "by": "builders", "result": None, "orders": [ORDER]}, who="kit", now=W.NOW)

    def refused(self, nid, pair, *words):
        r = self.run_board("set", nid, pair)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        for w in words:
            self.assertIn(w, r.stderr)
        return r

    def test_an_order_is_refused_naming_its_commands(self):
        self.refused(ORDER, "status=done", "a goal or a task", "factory board rule")
        self.refused(ORDER, "agent=readers", "a goal or a task", "add order")
        self.assertEqual(self.board.load(self.vault).orders[ORDER]["status"], "new")
        self.assertEqual(self.board.load(self.vault).orders[ORDER]["agent"], "builders")

    def test_a_phase_is_refused_naming_sign(self):
        self.refused("p1", "signed=by me", "a goal or a task", "factory board sign")
        self.assertNotIn("signed", self.board.load(self.vault).phases["p1"])

    def test_a_question_and_a_run_request_are_refused(self):
        self.refused(QUESTION, "answer=yes", "a goal or a task", "factory board answer")
        self.refused(RUN, "result=passed", "a goal or a task", "factory board result")
        rec = self.board.load(self.vault)
        self.assertIsNone(rec.questions[QUESTION]["answer"])
        self.assertIsNone(rec.runs[RUN]["result"])

    def test_the_owner_too_sets_only_goals_and_tasks(self):
        r = self.run_board("set", ORDER, "status=done", where=".", session=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("a goal or a task", r.stderr)

    def test_a_task_s_kit_fields_are_refused_for_the_vault(self):
        self.refused("p1-t2-builders", "state=done", "state", "the kit moves")
        self.refused("p1-t2-builders", "orders=[%s]" % ORDER, "orders", "factory board add order")
        self.refused("p1-t2-builders", "holds=[]", "holds", "the kit")
        self.refused("p1-t2-builders", "log=claimed", "log", "the kit")
        front = self.front()
        self.assertEqual((front["state"], front["holds"]), ("held", ["[[2026-10-30-store-%s-lock-timeout]]" % (
            "wo7")]))

    def test_planned_to_open_still_goes_through_the_opening_gate(self):
        # v19.3 (K9): the gate is the kit's own rule (bin/unplanned.py), the readiness check retired; p1-t1301-builders's goal
        # is no goal of the board, so it does not open
        r = self.run_board("set", "p1-t1301-builders", "state=open")
        self.assertNotIn("the kit moves", r.stderr)
        self.assertEqual(r.returncode, 2)
        self.assertIn("p1-t1301-builders does not open", r.stderr)
        self.assertNotIn("--ready", r.stderr)

    def test_the_vault_s_own_chore_is_its_own(self):
        self.board.add_task(self.vault, "p1-t5-builders", "p1-clock1", "File the digest", who="keeper", now=W.NOW,
                            component="vault", kind="chore")
        r = self.run_board("set", "p1-t5-builders", "state=done")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front("p1-t5-builders")["state"], "done")

    def test_the_owner_sets_a_task_s_state(self):
        # v19.2 (K8): a task with orders has its state worked out from them, the owner's set too; one with none is set
        r = self.run_board("set", "p1-t2-builders", "state=done", where=".", session=False)        # it has ORDER
        self.assertEqual(r.returncode, 2)
        self.assertIn("worked out from its orders", r.stderr)
        self.board.add_task(self.vault, "p1-t5-builders", "p1-clock1", "The store", who="keeper", now=W.NOW)
        r = self.run_board("set", "p1-t5-builders", "state=done", where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front("p1-t5-builders")["state"], "done")

    def test_the_vault_still_sets_its_own_fields(self):
        r = self.run_board("set", "p1-t2-builders", "rank=3", "component=gauge")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.front()["rank"], self.front()["component"]), ("3", "gauge"))


class ComponentVault(C.Board):
    """The owner's third review of #43, item 1: `set <task> component=vault` was the vault's for any task, and a
    `component: vault` task is a chore whose kit fields the vault sets, so two commands set a held task's orders and
    holds. Now a caller other than the owner may not set `component` to or from `vault` on a task with orders or
    holds."""
    refused = Set.refused

    def test_the_two_command_sequence_is_refused_at_its_first_step(self):
        self.refused("p1-t2-builders", "component=vault", "component", "orders or holds")
        self.refused("p1-t2-builders", "orders=[]", "orders")
        self.refused("p1-t2-builders", "holds=[]", "holds")
        front = self.front()
        self.assertEqual(front["component"], "store")
        self.assertEqual((front["state"], front["orders"]), ("held", ["wo7", "wo8"]))
        self.assertEqual(len(front["holds"]), 1)

    def test_a_chore_with_an_order_is_not_made_a_task_s(self):
        self.board.add_task(self.vault, "p1-t5-builders", "p1-clock1", "File the digest", who="keeper", now=W.NOW,
                            component="vault", kind="chore")
        self.board.add_order(self.vault, "p1-t5-builders", "builders", now=W.NOW, number="wo9")
        self.refused("p1-t5-builders", "component=gauge", "component", "orders or holds")
        self.assertEqual(self.front("p1-t5-builders")["component"], "vault")

    def test_a_chore_made_as_a_chore_is_still_the_vault_s(self):
        self.board.add_task(self.vault, "p1-t5-keeper", "p1-clock1", "File the digest", who="keeper", now=W.NOW,
                            component="vault", kind="chore")
        r = self.run_board("set", "p1-t5-keeper", "state=done", "component=vault")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front("p1-t5-keeper")["state"], "done")

    def test_a_task_with_no_orders_or_holds_may_still_change_component(self):
        self.board.add_task(self.vault, "p1-t6-builders", "p1-clock1", "The gauge", who="keeper", now=W.NOW)
        r = self.run_board("set", "p1-t6-builders", "component=vault", "owner=keeper")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front("p1-t6-keeper")["component"], "vault")

    def test_the_owner_may(self):
        r = self.run_board("set", "p1-t2-builders", "component=vault", where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front()["component"], "vault")


if __name__ == "__main__":
    unittest.main()
