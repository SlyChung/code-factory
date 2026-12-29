#!/usr/bin/env python3
"""v18.4 (K9): the console leads with what unblocks the most. Each waiting request shows what it holds up: the tasks
held on it (its own and those of every request waiting after: it) and the requests waiting after: it, followed through
after: to the end. The console orders by that, then by age; a sequence counts everything in it.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_unblock.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetconsole as C  # noqa: E402
import test_fleetruns as T  # noqa: E402


def item(rid, task, after=()):
    return {"id": rid, "task": task, "after_ids": list(after)}


OLD = "2026-10-28-builders-t1-x-old"
HEAD = "2026-10-29-builders-t2-a-head"
ONE = "2026-10-29-builders-t3-b-one"
TWO = "2026-10-29-builders-t3-c-two"
THREE = "2026-10-29-builders-t2-d-three"


class Counting(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, T.BIN)
        import fleetruns
        self.fr = fleetruns
        self.items = [item(OLD, "p1-t1-builders"), item(HEAD, "p1-t2-builders"), item(ONE, "p1-t3-builders", [HEAD]),
                      item(TWO, "p1-t3-builders", [ONE]), item(THREE, "p1-t2-builders", [HEAD])]

    def test_the_count_shown_is_the_count_held(self):
        held = self.fr.holds_up(self.items)
        self.assertEqual(held[HEAD], {"tasks": 2, "requests": 3})
        self.assertEqual(held[ONE], {"tasks": 1, "requests": 1})
        self.assertEqual(held[OLD], {"tasks": 1, "requests": 0})
        self.assertEqual(held[TWO], {"tasks": 1, "requests": 0})

    def test_what_holds_most_sorts_above_an_older_one_holding_nothing_behind_it(self):
        order = [i["id"] for i in self.fr.unblock_order(self.items)]
        self.assertLess(order.index(HEAD), order.index(OLD))
        self.assertLess(order.index(ONE), order.index(TWO), "a request comes before what waits after it")

    def test_ties_keep_the_queue_s_order(self):
        items = [item("a", "t1"), item("b", "t2"), item("c", "t3")]
        self.assertEqual([i["id"] for i in self.fr.unblock_order(items)], ["a", "b", "c"])

    def test_a_request_with_no_task_holds_no_task(self):
        self.assertEqual(self.fr.holds_up([item("m", None)])["m"], {"tasks": 0, "requests": 0})


class TheQueue(T.Console):
    def test_entries_come_in_that_order_and_carry_the_count(self):
        sys.path[:0] = [T.BIN, os.path.join(T.KIT, "hooks")]
        old, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, task="p1-t1-builders"), task="p1-t1-builders",
                           slug="x-old", name="2026-10-28-builders-%s-x-old.md" % T.WO)
        head, _ = self.file(T.request(cwd=self.P("builders"), user=self.user), slug="a-head")
        one, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, task="p1-t3-builders",
                                     extra="after: %s\n" % head), task="p1-t3-builders", slug="b-one")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        import fleetruns
        got = fleetruns.entries(factory_config.load(self.toml))
        ids = [e["id"] for e in got]
        self.assertLess(ids.index(head), ids.index(old))
        self.assertEqual(got[ids.index(head)]["holds"], {"tasks": 2, "requests": 1})
        code, out = self.factory("runs", "--list")
        self.assertLess(out.index(head), out.index(old), out)


class TheScreen(C.Machine):
    def text(self):
        return "\n".join("".join(s for s, _ in l["spans"]) for l in self.fc.render_spans(self.st, 200, 40))

    def test_a_request_says_what_it_holds(self):
        e = C.entry(C.A)
        e["holds"] = {"tasks": 2, "requests": 3}
        self.load(e, C.entry(C.B))
        lines = [l for l in self.text().splitlines() if "holds" in l]
        self.assertEqual(len(lines), 1, self.text())
        self.assertIn("holds 2 tasks · 3 requests", lines[0])

    def test_a_sequence_counts_everything_in_it(self):
        a, b, c = C.entry(C.A), C.entry(C.B, task="p1-t3-builders"), C.entry(C.C, task="p1-t4-builders")
        a["after_ids"], b["after_ids"], c["after_ids"] = [], [C.A], [C.B]
        self.load(a, b, c)
        line = [l for l in self.text().splitlines() if "SEQUENCE" in l][0]
        self.assertIn("holds 3 tasks · 3 requests", line)

    def test_one_holding_only_its_own_task_says_nothing_more(self):
        e = C.entry(C.A)
        e["holds"] = {"tasks": 1, "requests": 0}
        self.load(e)
        self.assertNotIn("holds", self.text())


if __name__ == "__main__":
    unittest.main()
