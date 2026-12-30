#!/usr/bin/env python3
"""v18.2 (K6): a running factory. The orders already in flight when the kit takes over are placed, not replayed:
read from the letters already filed, each at its stage where their lines can be read exactly; one it cannot place is
the orchestrator's to place, once, with `factory order place`. The install's plan lists them. Nothing is sent about
the past: the pass starts from the placing. Tasks already claimed, held or proposed done keep their state.

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_placement.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

NOW = F.NOW
A, B, C = ("p1-t%d-wo%d-work" % (n - 1, n) for n in (3, 4, 5))
a, b, c = (F.short(n) for n in (A, B, C))


class Placement(F.Floor):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "mail", "builders", "handled"), exist_ok=True)
        # A: its work order filed, nothing back yet                                        -> tests out
        self.work_order(A, task="p1-t2-builders", minutes=120)
        # B: tests reported in the typed lines, the inspector accepted them                 -> code out
        self.work_order(B, task="p1-t3-builders", minutes=120)
        self.handled("orchestrator", self.done(B, "tests", "abc1234", task="p1-t3-builders"))
        self.verdict_b = self.verdict("tests accepted", "abc1234", task="p1-t3-builders")   # still in the inbox
        # C: a done letter from before the typed lines                                       -> the orchestrator's
        self.work_order(C, task="p1-t4-builders", minutes=120)
        self.handled("orchestrator", self.put(
            "orchestrator", "2027-01-15-builders-%s-done.md" % c,
            [("From", "builders"), ("To", "orchestrator"), ("Asking for", "awareness, no action")], "Tests in.\n", 90))
        self.poked = []

    def work_order(self, number, task="p1-t2-builders", trade="builders", minutes=10):
        path = super().work_order(number, task=task, trade=trade)
        os.utime(path, (NOW - minutes * 60, NOW - minutes * 60))
        return path

    def handled(self, box, path):
        dest = os.path.join(self.root, "mail", box, "handled", os.path.basename(path))
        os.rename(path, dest)
        return dest

    def place(self, dry=False, now=NOW):
        import floor
        return floor.place(self.config(), now, dry=dry)

    def sent(self):
        return [x for b in ("builders", "inspector", "orchestrator") for x in self.box(b) if "-factory-" in x]

    def test_the_plan_lists_them_and_changes_nothing(self):
        got = self.place(dry=True)
        self.assertEqual([(p["order"], p["stage"]) for p in got], [(A, "tests out"), (B, "code out"), (C, None)])
        import floor
        self.assertEqual(floor.orders(self.config()), {})
        lines = floor.plan_lines(got)
        self.assertIn("work orders in flight: %s at tests out, %s at code out" % (A, B), lines[0])
        self.assertRegex(lines[1], r"^%s \(.*\): no stage the kit can read .*opens it on" % C)

    def test_two_placed_one_listed_for_the_orchestrator_no_letter_sent(self):
        self.place()
        self.assertEqual((self.order(A)["stage"], self.order(B)["stage"], self.order(C)["stage"]),
                         ("tests out", "code out", "unplaced"))
        self.assertEqual(self.order(B)["commits"]["tests"], "abc1234")
        self.assertEqual(self.order(C)["waits_on"], "orchestrator")
        self.floor_pass(now=NOW + 60)
        self.assertEqual(self.sent(), [], "nothing about the past")
        self.assertTrue(os.path.exists(self.verdict_b), "a letter from before the placing is never acted on")
        self.assertEqual(self.order(B)["stage"], "code out")

    def test_the_next_event_moves_each_correctly(self):
        import floor
        self.place()
        self.put("orchestrator", "2027-01-15-builders-%s-done-tests.md" % a,
                 [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Order", A), ("Stage", "tests"),
                  ("Commit", "aaa1111")], F.PASSES, minutes_old=-5)
        self.put("orchestrator", "2027-01-15-builders-%s-done-code.md" % b,
                 [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t3-builders"), ("Order", B), ("Stage", "code"),
                  ("Commit", "bbb2222")], minutes_old=-5)
        floor.place_order(self.config(), C, "tests with the inspector", commit="ccc3333")
        self.put("orchestrator", "2027-01-15-inspector-t4-tests-accepted.md",
                 [("From", "inspector"), ("To", "orchestrator"), ("Task", "p1-t4-builders"), ("Verdict", "tests accepted"),
                  ("Commit", "ccc3333")], minutes_old=-5)
        self.floor_pass(now=NOW + 600)
        self.assertEqual((self.order(A)["stage"], self.order(B)["stage"], self.order(C)["stage"]),
                         ("tests with the inspector", "code done", "code out"))
        with self.assertRaises(floor.Refused):            # once: the kit holds it from then on
            floor.place_order(self.config(), C, "tests out")

    def test_until_placed_the_kit_never_moves_it(self):
        self.place()
        self.put("orchestrator", "2027-01-15-builders-%s-done-tests-2.md" % c,
                 [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t4-builders"), ("Order", C), ("Stage", "tests"),
                  ("Commit", "ddd4444")], F.PASSES, minutes_old=-5)
        self.floor_pass(now=NOW + 600)
        self.assertEqual(self.order(C)["stage"], "unplaced")
        self.assertEqual([x for x in self.box("inspector")], [])

    def test_placing_twice_places_nothing_new(self):
        self.place()
        self.assertEqual(self.place(), [])

    def test_a_task_already_done_is_not_in_flight(self):
        note = os.path.join(self.root, "vault", "Board", "Tasks", "p1-clock1", "p1-t2-builders.md")
        with open(note, "w") as h:
            h.write("---\ntype: task\nid: p1-t2-builders\nstate: done\n---\n# p1-t2-builders\n")
        self.assertNotIn(A, [p["order"] for p in self.place(dry=True)])


for _name in dir(F.Floor):          # the stage tests run once, in their own file
    if _name.startswith("test_"):
        setattr(Placement, _name, None)


if __name__ == "__main__":
    unittest.main()
