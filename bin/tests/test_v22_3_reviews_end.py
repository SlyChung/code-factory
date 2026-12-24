#!/usr/bin/env python3
"""v22.3: what its thirteenth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_end.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, R1 = P.NOW, P.MIN, P.R1


class TheCheck(C.Checking):
    def test_with_no_extra_places_each_report_that_comes_in_beside_it_is_told(self):
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        self.lane("inspector", ctx=20000)
        self.turn(NOW)
        told = []
        for n, (task, repo, trade) in enumerate((("shop-t70", "delta", "masons"), ("shop-t71", "gamma", "smiths"))):
            at = NOW + (n * 10 + 5) * MIN
            oid = self.reported(self.work(self.task(task, repo, needed=R1), trade, at=at), at)
            self.lane("inspector", ctx=20000)
            self.turn(at + MIN)
            self.turn(at + 2 * MIN)                   # a line saying its check is still picked may go first
            told.append(oid in "\n".join(self.typed_to("inspector")))
            self.rule(oid, at=at + 3 * MIN)
            self.turn(at + 4 * MIN)
        self.assertEqual(told, [True, True])
        self.assertNotIn("/clear", self.typed_to("inspector"), "its check goes on in the session it has")


class Closing(C.Checking):
    def test_a_fault_an_inspection_filed_is_carried_with_its_list(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a].pop("list", None)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.assertIsNone(self.t(self.a).get("list"))
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        self.assertEqual(self.t(self.a)["list"]["on"], "punch")
        self.assertNotIn(self.a, self.closing.of(self.rec()).unlisted("6"))


if __name__ == "__main__":
    unittest.main()
