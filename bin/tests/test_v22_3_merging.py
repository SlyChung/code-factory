#!/usr/bin/env python3
"""v22.3: what a punch-list task takes along when it is merged, dropped or carried, and what the dashboard counts of it. Found by
its reviews, a test each; each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_merging.py'
"""
import datetime
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402


class WhatLeaves(C.Checking):
    def test_the_close_that_carries_tasks_changes_nothing_of_it(self):
        import work_source

        def per():
            doc = work_source.work(self.rec(), [], P.NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            return next(p for p in doc["phases"] if p["number"] == "5")["gaps"]["build_per_requirement"]
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)
        with self.board.locked(self.vault):
            rec = self.rec()
            gap, = rec.gaps.values()
            self.board._save(self.vault, rec, "gaps", dict(gap, closed=P.NOW, closed_by="keeper"), "test", P.NOW, "set", {})
        before = per()
        self.assertTrue(before)
        with self.board.locked(self.vault):
            rec = self.rec()
            p = rec.phases["phase-5"]
            items = self.closing.closing_items(rec, dict(p, receiver="shop-g2"), "owner", P.NOW, "2027-01-15")
            self.board._save_many(self.vault, rec, items + [("phases", dict(p, closed="2027-01-15")), (
                "phases", dict(rec.phases["phase-6"], opened="2027-01-15", lists={"approved": P.NOW, "by": "owner"}))], "test", P.NOW, "sign", {})
        self.assertEqual(self.closing.of(self.rec()).phase(self.b), "6")
        self.assertEqual(per(), before)
        self.board.add_requirement(self.vault, self.a, "One more", "planner", P.NOW)
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(per(), before, "nor what the next phase makes of them")

    def test_a_chore_that_a_task_with_a_section_is_merged_into_is_a_task(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["front"]["builds"] = ["[[Shop#^a]]"]
            rec.tasks[self.b]["front"].update(type="chore", builds=[])
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        front = self.t(self.b)["front"]
        self.assertEqual((front["type"], front["builds"]), ("task", ["[[Shop#^a]]"]))

    def test_a_fault_with_no_requirement_yet_is_not_lost_in_a_merge(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            for b in rec.tasks[self.a]["body"]:
                if "requirements" in b:
                    b["requirements"] = [r for r in b["requirements"] if "id" not in r]
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        self.reported(self.work(self.b, "smiths"))
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        last = self.board.requirements(self.t(self.b))[-1]
        self.assertIn("a piece in", last["text"])
        self.assertIn(self.a, last["text"])
        self.assertEqual(self.t(self.b)["gained"], [last["id"]], "its orders do not cover it: one more is owed")

    def test_two_faults_with_no_requirement_yet_are_each_kept(self):
        oid = self.work(self.b, "smiths")
        with self.board.locked(self.vault):
            rec = self.rec()
            for t in (self.a, self.b):
                for b in rec.tasks[t]["body"]:
                    if "requirements" in b:
                        b["requirements"] = [r for r in b["requirements"] if "id" not in r]
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)] + [
                ("orders", dict(rec.orders[oid], covers=[]))], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        own, other = self.board.requirements(self.t(self.b))
        self.assertIn(self.b, own["text"])
        self.assertTrue(own["text"].endswith("."))
        self.assertIn(self.a, other["text"])
        self.assertEqual(self.o(oid)["covers"], [own["id"]], "its order is judged by what it was written for")
        self.assertEqual(self.t(self.b)["gained"], [other["id"]])

    def test_an_order_that_names_no_requirement_is_judged_by_the_task_s_own(self):
        oid = self.work(self.b, "smiths")
        own = [r["id"] for r in self.board.requirements(self.t(self.b))]
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], covers=[]), "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        rec = self.rec()
        self.assertEqual(self.board.coverable(rec, rec.orders[oid]), own)

    def found(self, repository, where, what):
        """A fault as the phase check files it."""
        with self.board.locked(self.vault):
            rec = self.rec()
            f = {"repository": repository, "where": where, "what": what, "weight": "punch"}
            item = self.closing._found_task(rec, "5", f, "x", "goal:shop-g1", [], "inspector", P.NOW)
            self.board._save(self.vault, rec, "tasks", item, "test", P.NOW, "add", {})
        return item["id"]

    def wrong_of(self, tid):
        import fleetcheck
        return sorted(f["rule"] for f in fleetcheck.check_vault(self.config(), None) if tid in str(f))

    def test_two_faults_the_check_filed_are_merged_whole_and_pass_the_vault_s_check(self):
        what = "The bill rounds each line before it adds them up. A cart of three or more lines is a cent short"
        a, b = self.found("gamma", "store/bill.py:40", what), self.found("gamma", "store/bill.py:52", "The total is not rounded")
        self.assertEqual((self.wrong_of(a), self.wrong_of(b)), ([], []), "a task with no section behind it is a chore")
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        own, other = self.board.requirements(self.t(b))
        self.assertEqual(own["text"], "Fixed: The total is not rounded (store/bill.py:52, %s)." % b)
        self.assertEqual(other["text"], "Fixed: The bill rounds each line before it adds them up; A cart of three or more lines is a cent "
                         "short (store/bill.py:40, %s)." % a)
        self.assertEqual(self.wrong_of(b), [])

    def test_the_vault_s_own_are_merged_once_each_has_a_requirement(self):
        a, b = self.found("vault", "Home.md:3", "It names no store"), self.found("vault", "Home.md:9", "The hours are last year's")
        oid = self.work(a, "keeper")
        self.board.pick(self.vault, oid, "keeper", P.NOW)
        self.no("%s is picked by keeper" % oid, "planner", "merge", a, "--into", b, "--why", "one page")
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], status="withdrawn"), "test", P.NOW, "set", {})
        for t in (a, b):
            self.no("%s has no requirement yet" % t, "planner", "merge", a, "--into", b, "--why", "one page")
            self.board.add_requirement(self.vault, t, "Home says it as it is", "planner", P.NOW)
        self.cmd("planner", "merge", a, "--into", b, "--why", "one page")
        self.assertEqual(len(self.board.requirements(self.t(b))), 2)

    def test_a_fault_s_words_are_no_part_of_the_note_s_form(self):
        a = self.found("gamma", "store/run.sh:4", "Two faults:\n1. the script's [[ -z $STORE ]] test ^a\n2. it names [[Old Prices]]")
        self.assertEqual(self.wrong_of(a), [])
        self.cmd("planner", "merge", a, "--into", self.found("gamma", "store/run.sh:9", "It ends with 0"), "--why", "one cause")
        said = self.board.requirements(self.t("shop-t%d" % (int(a.rsplit("t", 1)[1]) + 1)))[-1]["text"]
        self.assertIn("Old Prices", said)
        self.assertNotIn("[[", said)

    def test_a_task_open_again_for_what_it_gained_is_nobody_s_mistake(self):
        import efficiency_records
        self.reported(self.work(self.b, "smiths"))
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")

        def mistakes():
            with mock.patch.object(efficiency_records, "board_history", return_value={
                    self.b: [(P.NOW, "proposed done"), (P.NOW + 300, "open")]}):
                got = efficiency_records.read(self.vault, os.path.join(self.root, "mail"), os.path.join(self.root, "runs"), {}, "owner", {})
            return [m["task"] for m in got["mistakes"] if m["kind"] == "done not accepted"]
        self.assertEqual(mistakes(), [])
        import base_measures
        with mock.patch.object(efficiency_records, "board_history", return_value={
                self.b: [(P.NOW, "proposed done"), (P.NOW + 300, "open")], self.a: [(P.NOW, "open"), (P.NOW + 300, "done")]}):
            got = efficiency_records.read(self.vault, os.path.join(self.root, "mail"), os.path.join(self.root, "runs"), {}, "owner", {})
        counted = {k for d in base_measures.days(got, datetime.timezone.utc).values() for k in d}
        self.assertFalse({"tasks.done not accepted", "inspector.done not accepted", "tasks.done"} & counted, counted)
        with self.board.locked(self.vault):
            rec = self.rec()
            o, = self.board.task_orders(rec, self.b)
            self.board._save(self.vault, rec, "orders", dict(o, status="withdrawn", rulings=[{"verdict": "deny", "at": P.NOW + 290}]), "test", P.NOW, "set", {})
        self.assertEqual(mistakes(), [self.b], "a report refused is one as before")

    def test_what_left_the_list_unbuilt_breaks_nothing(self):
        import board_source
        self.confirmed("shop-t2")
        self.reported(self.work(self.b, "smiths"))
        self.rule(self.board.task_orders(self.rec(), self.b)[0]["id"])
        self.board.add_requirement(self.vault, self.b, "And one more", "planner", P.NOW)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.b]["left"] = {"how": "dropped", "to": None, "why": "x", "by": "planner", "at": P.NOW}
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.b], "test", P.NOW, "set", {})
        self.assertEqual({r for r in self.board.unbuilt_requirements(self.vault)}, {self.b + "-r2"})
        self.board.derive(self.vault, P.NOW)
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        kept = board_source.read_vault

        def failing(*a, **k):
            v = kept(*a, **k)
            v["conformance"] = {"x": {"rows": {r["id"]: {"result": "failing", "by": [], "commit": None}
                                               for t in v["tasks"].values() for r in t["requirements"]}}}
            return v
        with mock.patch.object(board_source, "read_vault", failing):
            _, board, roadmap = board_source.BoardSource(self.vault, datetime.timezone.utc).build()
        broken = str([g.get("broken") for g in roadmap["goals"]]) + str(board.get("broken_elsewhere"))
        self.assertIn("shop-t2-r1", broken, "one that was built does")
        self.assertIn(self.b + "-r1", broken, "and what was built of one dropped after")
        self.assertNotIn(self.a + "-r1", broken)
        import theloop
        said = " ".join(w for _, w in theloop.vault_orders(self.config(), self.rec(), P.NOW, P.NOW))
        self.assertIn(": " + self.b, said, "the vault marks its section")
        self.assertNotIn(": " + self.a, said)

    def part_built(self):
        """self.a with two requirements of the spec, the first built and confirmed, the second with an order still open."""
        self.board.add_requirement(self.vault, self.a, "And one more", "planner", P.NOW)
        with self.board.locked(self.vault):
            rec = self.rec()
            for n, r in enumerate(self.board.requirements(rec.tasks[self.a])):
                r.setdefault("lines", []).append("  spec:: ^cart-r%d" % n)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        first = self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=[self.a + "-r1"], extra={"kind": "code"})
        self.board.add_order(self.vault, self.a, "smiths", P.NOW, who="planner", covers=[self.a + "-r2"], extra={"kind": "code"})
        self.board.settle(self.vault, P.NOW)
        self.rule(self.reported(first))

    def built_orders(self):
        import theloop
        return " ".join(w for _, w in theloop.vault_orders(self.config(), self.rec(), P.NOW, P.NOW) if "built order" in w)

    def test_the_vault_is_asked_of_what_nobody_built_only(self):
        self.part_built()
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["drop"]["holds"], [self.a + "-r2"])

    def test_what_was_built_of_one_moved_is_marked(self):
        self.part_built()
        self.cmd("planner", "move", self.a, "--to", "shop-t9", "--why", "it covers the rest")
        self.assertIn(": " + self.a, self.built_orders())
        order = next(o for o in self.rec().orders.values() if o.get("kind") == "built" and o["task"] == self.a)
        self.assertIn("only shop-t20-r1 of it is built; shop-t20-r2 was moved to shop-t9", order["text"])
        self.assertIn(order["text"], self.cmd("owner", "show", order["id"]))
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0", "cart-r1"]), {
            "cart-r0": ["shop-t20, which built it and is done: a new task replaces shop-t20-r1"], "cart-r1": ["shop-t9"]})

    def test_a_part_built_task_merged_is_named_once_where_the_spec_changes(self):
        self.part_built()
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [self.b]})

    def test_what_was_built_and_then_said_otherwise_is_built_again(self):
        self.part_built()
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        old = next(r for r in self.board.requirements(self.t(self.b)) if any("met::" in l for l in r["lines"]))
        self.assertNotIn(old["id"], self.board.unbuilt_requirements(self.vault))
        line = "- %s ^%s" % (old["text"], old["id"])
        self.cmd("planner", "edit", self.b, line, "- The page says so in other words ^" + old["id"])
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
        self.cmd("planner", "move", self.a, "--to", "shop-t9", "--why", "it covers the rest")
        self.assertIn("a new task replaces", self.floor.carriers(self.rec(), ["cart-r0"])["cart-r0"][0])
        self.board.add_requirement(self.vault, self.b, "The page says so in other words", "planner", P.NOW, spec="cart-r0")
        self.assertEqual(self.floor.carriers(self.rec(), ["cart-r0"]), {"cart-r0": [self.b]})

    def test_what_was_met_already_is_no_part_left_to_build(self):
        self.part_built()
        third = self.board.add_requirement(self.vault, self.a, "And a third", "planner", P.NOW)
        self.cmd("planner", "met", third, "--where", "gamma/x.py:9")
        self.cmd("planner", "move", self.a, "--to", "shop-t9", "--why", "it covers the rest")
        self.assertIn("only shop-t20-r1, shop-t20-r3 of it is built; shop-t20-r2 was moved", self.closing.part_built(self.rec(), self.a))
        self.assertEqual(self.board.unbuilt_requirements(self.vault), {self.a + "-r2"})

    def denied_met(self, held=False):
        """self.a's two requirements both met, says the planner; the inspector denies the first."""
        self.board.add_requirement(self.vault, self.a, "And one more", "planner", P.NOW)
        both = [self.a + "-r1", self.a + "-r2"]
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
            rec.tasks[self.a]["carried"] = [{"from": "shop-g1", "to": "shop-g2", "phase": "5", "at": P.NOW}]
            rec.tasks[self.a]["front"]["goal"] = "[[shop-g2]]"
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        self.assertIsNone(self.closing.of(self.rec()).kind(self.a))
        self.assertEqual(self.denied_met(), ("withdrawn", [False, True]))

    def test_nor_in_a_phase_with_no_lists(self):
        with mock.patch.object(self.closing.Standing, "kind", return_value=None):
            self.assertEqual(self.denied_met(held=True), ("stuck", [False, True]))

    def test_nor_is_it_met_where_the_list_holds_the_phase(self):
        self.assertEqual(self.denied_met(held=True), ("stuck", [False, True]))

    def test_what_the_inspector_says_is_not_met_is_met_no_more(self):
        self.cmd("planner", "met", self.a + "-r1", "--where", "gamma/x.py:3")
        with self.board.locked(self.vault):
            rec = self.rec()
            next(r for r in self.board.requirements(rec.tasks[self.a]))["lines"].append("  spec:: ^cart-r0")
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        oid = self.board.add_order(self.vault, self.a, "inspector", P.NOW, who="kit", covers=[self.a + "-r1"], extra={
            "kind": "met", "status": "reported", "list": "punch", "report": {"met": {self.a + "-r1": "gamma/x.py:3"}}})
        self.rule(oid, "deny")
        self.assertEqual(self.o(oid)["status"], "withdrawn")
        self.assertNotIn("met::", str(self.t(self.a)["body"]))
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["drop"]["holds"], [self.a + "-r1"], "the vault is asked")

    def test_a_merge_keeps_what_the_closed_phase_counted(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["carried"] = [{"phase": "3", "at": 1, "requirements": 2}, {"phase": "4", "at": 2, "requirements": 2}]
            rec.tasks[self.b]["carried"] = [{"phase": "4", "at": 2, "requirements": 5}]
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual([(c["phase"], c["requirements"]) for c in self.t(self.b)["carried"]], [("3", 0), ("4", 5)])

    def test_a_merge_brings_along_what_of_the_spec_the_task_builds(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["front"].update(builds=["[[Shop#^a]]", "[[Shop#^c]]"], tables=["carts"], replaces=["shop-t1-r1"])
            rec.tasks[self.b]["front"].update(builds=["[[Shop#^b]]", "[[Shop#^c]]"])
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        front = self.t(self.b)["front"]
        self.assertEqual((front["builds"], front["tables"], front["replaces"]),
                         (["[[Shop#^b]]", "[[Shop#^c]]", "[[Shop#^a]]"], ["carts"], ["shop-t1-r1"]))


if __name__ == "__main__":
    unittest.main()
