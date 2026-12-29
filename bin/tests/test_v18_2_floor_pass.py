#!/usr/bin/env python3
"""v18.2 (K2): a pass that moves the stages. It reads the typed letters in the orchestrator's mailbox and each newly
filed work order, acts on each, and files what it read from that mailbox; the orchestrator's inbox then holds only
what needs judgment.

  filed     a work order filed in a trade's mailbox under a number the kit issued: tests out
  tests     a trade's `done` for the tests stage: the inspector gets `an inspection` with the commit and the trade's
            "passes when" lines, exactly: tests with the inspector
  accepted  Verdict `tests accepted`: the code stage released to the trade: code out; only when the verdict names the
            order's task, its commit is the tests commit the trade reported, and the order is with the inspector
  rejected  Verdict `tests rejected`: the tests stage returned to the trade, linking the verdict: tests returned; a
            second rejection is the orchestrator's, told with both verdicts
  code      a trade's `done` for the code stage: code done
  left      a letter with no typed line, one signed `factory`, the owner's mailbox; nothing sent twice

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_floor_pass.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
from names import short  # noqa: E402

NOW = W.NOW
INSPECTOR = '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
PASSES = ("**Passes when:**\n- `test_one_commit_per_tick`: passes when the store makes exactly one commit for each tick\n"
          "- `test_no_commit_without_observations`: passes when a tick with nothing observed makes no commit\n")


class Floor(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config(INSPECTOR)
        for d in ("inspector", "mail/inspector", "mail/orchestrator/handled"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.poked = []

    # -------------------------------------------------------------- the letters
    def put(self, box, name, header, body="", minutes_old=10):
        path = os.path.join(self.root, "mail", box, name)
        with open(path, "w") as h:
            h.write("".join("**%s:** %s\n" % kv for kv in header) + "\n" + body)
        os.utime(path, (NOW - minutes_old * 60, NOW - minutes_old * 60))
        return path

    def work_order(self, number, task="p1-t2-builders", trade="builders"):
        return self.put(trade, "2026-11-13-orchestrator-%s-the-store.md" % short(number),
                        [("From", "orchestrator"), ("To", trade), ("Asking for", "a work package: the tests stage"),
                         ("Task", task)])

    def done(self, number, stage, commit, task="p1-t2-builders", trade="builders", body=PASSES, slug=None):
        return self.put("orchestrator", "2026-11-13-%s-%s-%s.md" % (trade, short(number), slug or "done-" + stage),
                        [("From", trade), ("To", "orchestrator"), ("Asking for", "awareness, no action"), ("Task", task),
                         ("Order", number), ("Stage", stage), ("Commit", commit)], body)

    def verdict(self, value, commit, task="p1-t2-builders", slug=None):
        return self.put("orchestrator", "2026-11-13-inspector-%s-%s.md" % (short(task), slug or value.replace(" ", "-")),
                        [("From", "inspector"), ("To", "orchestrator"), ("Asking for", "awareness, no action"),
                         ("Task", task), ("Verdict", value), ("Commit", commit)], "**Reasons:** what ran.\n")

    # -------------------------------------------------------------- the pass and the record
    def floor_pass(self, now=NOW):
        import floor
        return floor.floor_pass(self.config(), now, poke=lambda stem, line: self.poked.append((stem, line)))

    def order(self, number):
        import floor
        return floor.orders(self.config())[number]

    def issue(self, task="p1-t2-builders", trade="builders"):
        import floor
        return floor.issue(self.config(), task, trade)

    def box(self, stem, handled=False):
        d = os.path.join(self.root, "mail", stem, "handled") if handled else os.path.join(self.root, "mail", stem)
        return sorted(n for n in os.listdir(d) if n.endswith(".md")) if os.path.isdir(d) else []

    def read(self, stem, name):
        with open(os.path.join(self.root, "mail", stem, name)) as h:
            return h.read()

    def at_inspector(self, number="wo1", commit="abc1234"):
        """An order as far as `tests with the inspector`."""
        self.work_order(number)
        self.floor_pass()
        self.done(number, "tests", commit)
        self.floor_pass()
        self.poked = []

    # -------------------------------------------------------------- each row of the table
    def test_a_work_order_filed_under_an_issued_number_is_tests_out(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests out")
        self.assertEqual(self.box("builders"), ["2026-11-13-orchestrator-%s-the-store.md" % short(n)],
                         "the trade's letter stays the trade's")

    def test_a_work_order_under_a_number_the_kit_never_issued_is_not_recorded(self):
        self.work_order("wo7")
        self.floor_pass()
        import floor
        self.assertNotIn("wo7", floor.orders(self.config()))

    def test_a_tests_done_sends_the_inspection_with_the_commit_and_the_passes_when_lines_exactly(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        done = self.done(n, "tests", "abc1234")
        self.floor_pass()
        o = self.order(n)
        self.assertEqual((o["stage"], o["commits"].get("tests"), o["waits_on"]), ("tests with the inspector", "abc1234", "inspector"))
        letters = self.box("inspector")
        self.assertEqual(len(letters), 1, letters)
        text = self.read("inspector", letters[0])
        self.assertIn("**From:** factory", text)
        self.assertIn("**Asking for:** an inspection", text)
        self.assertIn("**Commit:** abc1234", text)
        self.assertIn("**Order:** %s" % n, text)
        self.assertIn(PASSES.split("\n", 1)[1].strip(), text, "the trade's passes-when lines, exactly")
        self.assertFalse(os.path.exists(done), "the done letter is filed")
        self.assertIn(os.path.basename(done), self.box("orchestrator", handled=True))
        self.assertIn(("inspector", ), [(p[0],) for p in self.poked], "the inspector is poked")

    def test_tests_accepted_releases_the_code_stage(self):
        n = self.issue()
        self.at_inspector(n)
        v = self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        o = self.order(n)
        self.assertEqual((o["stage"], o["waits_on"]), ("code out", "builders"))
        code = [x for x in self.box("builders") if "code-stage" in x]
        self.assertEqual(len(code), 1, self.box("builders"))
        text = self.read("builders", code[0])
        self.assertIn("**Asking for:** a work package: the code stage", text)
        self.assertIn("**Order:** %s" % n, text)
        self.assertFalse(os.path.exists(v), "the verdict is filed")

    def test_tests_rejected_returns_the_tests_stage_linking_the_verdict(self):
        n = self.issue()
        self.at_inspector(n)
        v = self.verdict("tests rejected", "abc1234")
        self.floor_pass()
        o = self.order(n)
        self.assertEqual((o["stage"], o["waits_on"], o["rejections"]), ("tests returned", "builders", 1))
        back = [x for x in self.box("builders") if "tests-returned" in x]
        self.assertEqual(len(back), 1, self.box("builders"))
        self.assertIn(os.path.basename(v), self.read("builders", back[0]), "the verdict linked")

    def test_a_code_done_is_code_done(self):
        n = self.issue()
        self.at_inspector(n)
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        o = self.order(n)
        self.assertEqual((o["stage"], o["commits"].get("code"), o["waits_on"]), ("code done", "def5678", None))

    # -------------------------------------------------------------- fail closed before releasing code
    def assert_nothing_released(self, n, v):
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests with the inspector")
        self.assertEqual([x for x in self.box("builders") if "code-stage" in x], [])
        self.assertTrue(os.path.exists(v), "the letter stays for the orchestrator")
        import floor
        self.assertTrue(floor.findings(self.config()), "Health says so")

    def test_a_verdict_naming_another_task_releases_nothing(self):
        n = self.issue()
        self.at_inspector(n)
        self.assert_nothing_released(n, self.verdict("tests accepted", "abc1234", task="p1-t9-builders"))

    def test_a_verdict_on_another_commit_releases_nothing(self):
        n = self.issue()
        self.at_inspector(n)
        self.assert_nothing_released(n, self.verdict("tests accepted", "fff0000"))

    def test_a_verdict_for_an_order_not_with_the_inspector_releases_nothing(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()                                                # tests out: the trade has not reported
        v = self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests out")
        self.assertTrue(os.path.exists(v))

    # -------------------------------------------------------------- what the pass leaves
    def test_a_done_with_a_stage_that_is_neither_is_a_finding_never_a_guess(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        d = self.done(n, "tests and code", "abc1234", slug="done-both")      # a name that parses (#35, item 1)
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests out")
        self.assertTrue(os.path.exists(d))
        import floor
        self.assertTrue(any("tests and code" in f["what"] for f in floor.findings(self.config())))

    def test_a_second_rejection_is_the_orchestrator_s_with_both_verdicts(self):
        n = self.issue()
        self.at_inspector(n)
        first = self.verdict("tests rejected", "abc1234", slug="tests-rejected-1")
        self.floor_pass()
        self.done(n, "tests", "abc9999", slug="done-tests-2")
        self.floor_pass()
        second = self.verdict("tests rejected", "abc9999", slug="tests-rejected-2")
        self.floor_pass()
        self.assertTrue(os.path.exists(second), "left for the orchestrator")
        told = [x for x in self.box("orchestrator") if "rejected-twice" in x]
        self.assertEqual(len(told), 1, self.box("orchestrator"))
        text = self.read("orchestrator", told[0])
        self.assertIn(os.path.basename(first), text)
        self.assertIn(os.path.basename(second), text)
        self.assertEqual(len([x for x in self.box("builders") if "tests-returned" in x]), 1, "returned once, by the kit")

    def test_a_letter_signed_factory_is_never_acted_on(self):
        n = self.issue()
        self.at_inspector(n)
        v = self.put("orchestrator", "2026-11-13-factory-t2-tests-accepted.md",
                     [("From", "factory"), ("Task", "p1-t2-builders"), ("Verdict", "tests accepted"), ("Commit", "abc1234")])
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests with the inspector")
        self.assertTrue(os.path.exists(v))

    # -------------------------------------------------------------- the review of #35 (item 1): who wrote it
    def test_a_verdict_a_trade_wrote_releases_nothing(self):
        n = self.issue()
        self.at_inspector(n)
        v = self.put("orchestrator", "2027-01-15-builders-t2-tests-accepted.md",
                     [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Verdict", "tests accepted"),
                      ("Commit", "abc1234")])
        self.assert_nothing_released(n, v)

    def test_a_verdict_named_for_the_inspector_but_from_a_trade_releases_nothing(self):
        n = self.issue()
        self.at_inspector(n)
        v = self.put("orchestrator", "2027-01-15-inspector-t2-tests-accepted.md",
                     [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Verdict", "tests accepted"),
                      ("Commit", "abc1234")])
        self.assert_nothing_released(n, v)

    def test_a_done_named_for_another_agent_moves_nothing(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        d = self.put("orchestrator", "2027-01-15-readers-%s-done-tests.md" % short(n),
                     [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Order", n), ("Stage", "tests"),
                      ("Commit", "abc1234")], PASSES)
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests out")
        self.assertTrue(os.path.exists(d))
        import floor
        self.assertTrue(floor.findings(self.config()), "Health says so")

    def test_a_letter_with_no_typed_line_is_left(self):
        q = self.put("orchestrator", "2026-11-13-builders-t2-a-question.md",
                     [("From", "builders"), ("Asking for", "a decision"), ("Task", "p1-t2-builders")], "Which branch?\n")
        self.floor_pass()
        self.assertTrue(os.path.exists(q))

    def test_a_pass_that_runs_twice_sends_nothing_twice(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.floor_pass()
        self.assertEqual(len(self.box("inspector")), 1)

    def test_nothing_about_the_past(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        old = self.done(n, "tests", "abc1234")
        os.utime(old, (NOW - 3 * 86400, NOW - 3 * 86400))      # before the watcher's first run (a day ago)
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests out")
        self.assertTrue(os.path.exists(old))


if __name__ == "__main__":
    unittest.main()
