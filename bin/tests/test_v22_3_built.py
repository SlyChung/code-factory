#!/usr/bin/env python3
"""v22.3: what of a punch-list task is built or met when it leaves its list, and what becomes of that when the spec moves, the
words change or the inspector says no. Found by its reviews, a test each; each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_built.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import specpages  # noqa: E402
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402


class Built(C.Checking):
    DONE = "p5-t1020-smiths, done with it built: a new task takes cart-r0's place, if none has"

    def part_built(self):
        """self.a with two requirements of the spec, the first built and confirmed, the second with an order still open."""
        self.board.add_requirement(self.vault, self.a, "And one more", "planner", P.NOW)
        for n in (0, 1):
            self.of_spec(self.a, "cart-r%d" % n, n)
        first = self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=["cart-r0"], extra={"kind": "code"})
        self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=["cart-r1"], extra={"kind": "code"})
        self.board.settle(self.vault, P.NOW)
        self.rule(self.reported(first))

    def built_orders(self):
        import theloop
        return " ".join(w for _, w in theloop.vault_orders(self.config(), self.rec(), P.NOW, P.NOW) if "built order" in w)

    def test_the_vault_is_asked_of_what_nobody_built_only(self):
        self.part_built()
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["drop"]["holds"], ["cart-r1"])

    def test_the_planner_is_asked_for_no_order_the_space_would_refuse(self):
        specpages.put(self.vault, "cart-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^cart-r3")
        listed = lambda: "orders@" + self.a in [j["id"] for j in self.floor.planner_jobs(self.config())]      # noqa: E731
        self.assertTrue(listed())
        del self.spaces[self.t(self.a)["front"]["component"]]
        self.write_config()
        self.assertFalse(listed())

    def test_nobody_works_on_what_the_vault_is_asked_to_drop(self):
        specpages.put(self.vault, "cart-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^cart-r3")
        jobs = lambda: [j["task"] for j in self.floor.order_jobs(self.rec())]      # noqa: E731
        self.assertIn(self.a, jobs())
        self.cmd("planner", "drop", self.a, "--why", "nobody asked for green")
        self.assertNotIn(self.a, jobs(), "no orders are asked for")
        with self.assertRaisesRegex(self.board.Refused, "not until it has answered"):
            self.board.issue_order(self.config(), self.a, "smiths", P.NOW, "planner", covers=[P.rq(self.a, 1)])
        self.cmd("keeper", "answer", self.t(self.a)["drop"]["question"], "No: the owner asked for it.")
        self.assertIn(self.a, jobs())

    def test_an_order_written_before_waits_for_the_vault_s_word(self):
        specpages.put(self.vault, "cart-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^cart-r3")
        oid = self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=[P.rq(self.a, 1)],
                                   extra={"kind": "code", "status": "open"})
        waits = lambda: self.closing.waits(self.config(), self.rec(), self.o(oid), P.NOW)      # noqa: E731
        with mock.patch.object(self.closing, "over_line", return_value=False):
            self.assertIsNone(waits())
            self.cmd("planner", "drop", self.a, "--why", "nobody asked for green")
            self.assertIn("the vault is being asked whether p5-t1020-smiths may be dropped", waits())
            self.cmd("keeper", "answer", self.t(self.a)["drop"]["question"], "No: the owner asked for it.")
            self.assertIsNone(waits())

    def asked(self):
        """self.a's open order, its task one the vault is asked to drop."""
        specpages.put(self.vault, "cart-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^cart-r3")
        oid = self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=[P.rq(self.a, 1)],
                                   extra={"kind": "code", "status": "open"})
        self.cmd("planner", "drop", self.a, "--why", "nobody asked for green")
        return oid

    def test_a_trade_whose_orders_all_wait_has_nothing_to_pick(self):
        import places
        import score
        self.asked()
        self.assertIn("smiths", score.idle_agents(self.config(), self.rec()))
        self.assertEqual(places.trade_classes(self.config(), self.rec(), now=P.NOW)["smiths"], "no work")

    def test_freeing_what_must_wait_as_well_wakes_nobody(self):
        import score
        first = self.board.add_order(self.vault, self.b, "masons", P.NOW, who="planner", covers=[P.rq(self.b, 1)],
                                     extra={"kind": "code", "status": "open"})
        self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=[P.rq(self.a, 1)], after=[first],
                             extra={"kind": "code", "status": "held"})
        with mock.patch.object(self.closing, "over_line", return_value=False):
            self.assertEqual(score.table(self.config(), self.rec())[first]["idle"], 1)
        with mock.patch.object(self.closing, "over_line", return_value=True):
            self.assertEqual(score.table(self.config(), self.rec())[first]["idle"], 0)

    def test_one_that_must_finish_since_goes_on(self):
        oid = self.asked()
        self.cmd("planner", "list", self.a, "must", "--because", "loses data")
        self.assertIsNone(self.closing.waits(self.config(), self.rec(), self.o(oid), P.NOW))
        self.assertIn(self.a, [t for t in self.rec().tasks if self.closing.of(self.rec()).kind(t) == self.closing.MUST])

    def test_one_that_waits_for_the_vault_holds_back_no_other(self):
        self.asked()
        other = self.board.add_order(self.vault, self.b, "smiths", P.NOW, who="planner", covers=[P.rq(self.b, 1)],
                                     extra={"kind": "code", "status": "open"})
        only = lambda st, t: t == self.a      # noqa: E731
        with mock.patch.object(self.closing, "over_line", return_value=False), \
                mock.patch.object(self.closing.Standing, "goal_work", only):
            self.assertIsNone(self.closing.refusal(self.config(), self.rec(), "smiths", self.o(other), P.NOW))

    def test_what_was_built_of_one_moved_is_marked(self):
        self.part_built()
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers the rest")
        self.assertIn(": " + self.a, self.built_orders())
        order = next(o for o in self.rec().orders.values() if o.get("kind") == "built" and o["task"] == self.a)
        self.assertIn("only cart-r0 of it is built; cart-r1 was moved to p6-t1009-smiths", order["text"])
        self.assertIn(order["text"], self.cmd("owner", "show", order["id"]))
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0", "cart-r1"]), {
            "cart-r0": [self.DONE], "cart-r1": ["p6-t1009-smiths"]})

    def test_a_part_built_task_merged_is_named_once_where_the_spec_changes(self):
        self.part_built()
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [self.b]})

    def test_what_was_checked_and_then_said_otherwise_is_built_again(self):
        """v2.0.0 (K4), the fifty-eighth review of part 1: a check keeps the spec's words as `checked_on`."""
        specpages.put(self.vault, "cart-r0", "cart-r1")
        self.part_built()
        with self.board.locked(self.vault):
            rec = self.rec()
            for o in [o for o in rec.orders.values() if o.get("task") == self.a and "cart-r0" in (o.get("says") or {})]:
                o = dict(o, kind="met", checked_on=o["says"])
                o.pop("says")
                self.board._save(self.vault, rec, "orders", o, "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(self.board.unmeet(self.vault, P.NOW), [])
        specpages.put(self.vault, "cart-r0", "cart-r1", words={"cart-r0": "The page shall say so in other words."})
        self.assertEqual(self.board.unmeet(self.vault, P.NOW), [(self.b, "cart-r0")])

    def test_what_was_built_and_then_said_otherwise_is_built_again(self):
        specpages.put(self.vault, "cart-r0", "cart-r1")
        self.part_built()
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(self.board.unmeet(self.vault, P.NOW), [])
        old = next(r for r in self.board.requirements(self.t(self.b)) if any("met::" in l for l in r["lines"]))
        self.assertNotIn(old["id"], [r for _, r in self.board.unbuilt_requirements(self.vault)])
        specpages.put(self.vault, "cart-r0", "cart-r1", words={"cart-r0": "The page shall say so in other words."})
        self.assertEqual(self.board.unmeet(self.vault, P.NOW), [(self.b, "cart-r0")])
        new = next(r for r in self.board.requirements(self.t(self.b)) if r["id"] == old["id"])
        self.assertEqual(new["lines"], [l for l in old["lines"] if "met::" not in l])

    def test_what_was_met_and_then_said_otherwise_is_owed(self):
        rid = self.board.add_requirement(self.vault, self.a, "A second thing", "planner", P.NOW)
        self.cmd("planner", "met", rid, "--where", "gamma/x.py:9")
        self.assertEqual(self.board.owed(self.rec(), self.a), [])
        self.cmd("planner", "edit", self.a, "- A second thing ^" + rid, "- A second thing, said otherwise ^" + rid)
        self.assertEqual(self.board.owed(self.rec(), self.a), [rid])

    def test_a_new_task_for_what_was_built_is_the_one_the_next_change_names(self):
        self.part_built()
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers the rest")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [self.DONE]})
        specpages.put(self.vault, "cart-r0")
        self.board.add_requirement(self.vault, self.b, "", "planner", P.NOW, spec="cart-r0")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [self.DONE, self.b]})

    def test_what_a_task_built_for_one_merged_into_it_is_named_when_it_leaves_too(self):
        self.part_built()
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        rid = next(r["id"] for r in self.board.requirements(self.t(self.b)) if any("met::" in l for l in r["lines"]))
        self.cmd("planner", "move", self.b, "--to", "p6-t1009-smiths", "--why", "it covers the rest")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [
            "p5-t1021-smiths, done with it built: a new task takes %s's place, if none has" % rid]})

    def met_and_checked(self):
        """self.a's one requirement was met, and the inspector confirmed the kit's check order."""
        rid = P.rq(self.a, 1)
        self.cmd("planner", "met", rid, "--where", "gamma/x.py:9")
        oid = self.board.add_order(self.vault, self.a, "inspector", P.NOW, who="kit", covers=[rid], extra={
            "kind": "met", "status": "reported", "list": "punch", "report": {"met": {rid: "gamma/x.py:9"}}})
        self.rule(oid)
        text = self.board.requirements(self.t(self.a))[0]["text"]
        return rid, ("planner", "edit", self.a, "- %s ^%s" % (text, rid), "- It says so in other words ^" + rid)

    def test_what_a_check_order_confirmed_is_a_new_tasks_to_change(self):
        rid, edit = self.met_and_checked()
        with self.assertRaisesRegex(self.board.Refused, "p5-t1020-smiths is done with it: what the spec says now is a new task's .*, if none carries it yet"):
            self.board.edit_line(self.vault, *edit[2:], "planner", P.NOW)
        self.assertIn("  met:: gamma/x.py:9", self.board.requirements(self.t(self.a))[0]["lines"])

    def test_a_met_requirement_of_a_closed_phase_is_a_new_tasks_to_change(self):
        rid = P.rq(self.a, 1)
        self.cmd("planner", "met", rid, "--where", "gamma/x.py:9")
        old = "- %s ^%s" % (self.board.requirements(self.t(self.a))[0]["text"], rid)
        with self.board.locked(self.vault):
            rec = self.rec()
            phase = dict(rec.phases["p5"], closed=P.NOW)
            self.board._save(self.vault, rec, "phases", phase, "owner", P.NOW, "close", {})
        with self.assertRaisesRegex(self.board.Refused, "what the spec says now is a new task's"):
            self.board.edit_line(self.vault, self.a, old, "- It says so in other words ^" + rid, "planner", P.NOW)
        self.assertIn("  met:: gamma/x.py:9", self.board.requirements(self.t(self.a))[0]["lines"])

    def test_what_was_met_already_is_no_part_left_to_build(self):
        self.part_built()
        third = self.board.add_requirement(self.vault, self.a, "And a third", "planner", P.NOW)
        self.cmd("planner", "met", third, "--where", "gamma/x.py:9")
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers the rest")
        self.assertIn("only cart-r0, t1020-r3 of it is built; cart-r1 was moved", self.closing.part_built(self.rec(), self.a))
        self.assertEqual(self.board.unbuilt_requirements(self.vault), {(self.a, "cart-r1")})

    def denied_met(self, held=False):
        """self.a's two requirements both met, says the planner; the inspector denies the first."""
        self.board.add_requirement(self.vault, self.a, "And one more", "planner", P.NOW)
        both = [P.rq(self.a, 1), P.rq(self.a, 2)]
        for r in both:
            self.cmd("planner", "met", r, "--where", "gamma/x.py:3")
        oid = self.board.add_order(self.vault, self.a, "inspector", P.NOW, who="kit", covers=both, extra={
            "kind": "met", "status": "reported", "list": "punch", "report": {"met": {r: "gamma/x.py:3" for r in both}}})
        with mock.patch.object(self.closing.Standing, "goal_work", return_value=held):
            self.rule(oid, "deny")
        return self.o(oid)["status"], [any("met::" in l for l in r["lines"]) for r in self.board.requirements(self.t(self.a))]

    def test_only_what_the_inspector_denied_is_met_no_more(self):
        self.assertEqual(self.denied_met(), ("withdrawn", [False, True]))

    def test_nor_once_a_close_has_carried_the_task_on(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["carried"] = [{"from": "p5-shop1", "to": "p6-shop2", "phase": "5", "at": P.NOW}]
            rec.tasks[self.a]["front"]["goal"] = "[[p6-shop2]]"
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        self.assertIsNone(self.closing.of(self.rec()).kind(self.a))
        self.assertEqual(self.denied_met(), ("withdrawn", [False, True]))

    def test_nor_in_a_phase_with_no_lists(self):
        with mock.patch.object(self.closing.Standing, "kind", return_value=None):
            self.assertEqual(self.denied_met(held=True), ("stuck", [False, True]))

    def test_nor_is_it_met_where_the_list_holds_the_phase(self):
        self.assertEqual(self.denied_met(held=True), ("stuck", [False, True]))

    def test_what_the_inspector_says_is_not_met_is_met_no_more(self):
        self.cmd("planner", "met", P.rq(self.a, 1), "--where", "gamma/x.py:3")
        self.of_spec(self.a, "cart-r0")
        oid = self.board.add_order(self.vault, self.a, "inspector", P.NOW, who="kit", covers=["cart-r0"], extra={
            "kind": "met", "status": "reported", "list": "punch", "report": {"met": {"cart-r0": "gamma/x.py:3"}}})
        self.rule(oid, "deny")
        self.assertEqual(self.o(oid)["status"], "withdrawn")
        self.assertNotIn("met::", str(self.t(self.a)["body"]))
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["drop"]["holds"], ["cart-r0"], "the vault is asked")


if __name__ == "__main__":
    unittest.main()
