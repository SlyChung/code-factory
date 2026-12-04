#!/usr/bin/env python3
"""v19.2 (K4): tests and code are two linked orders. For each trade's piece of a task the orchestrator writes two
orders, tests then code, the second linked after the first. The tests order is done when the inspector accepts the
tests, which freezes them onto the code order; the code order's done report names the commit at which they pass.
`board.tests_and_code = "one"` keeps a single order that reports tests, then code, as today.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_two_orders.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402

MAY = ('\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
       '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n')


class Two(C.Board):
    mode = None

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "inspector"), exist_ok=True)
        self.write_config(MAY + ('\n[board]\ntests_and_code = "%s"\n' % self.mode if self.mode else ""))

    def add(self):
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="orchestrator")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0:3]

    def o(self, oid):
        return self.board.load(self.vault).orders[oid]

    def b(self, *args, where="builders", code=0):
        r = self.run_board(*args, where=where)
        self.assertEqual(r.returncode, code, r.stderr)
        return r

    def settle(self):
        self.board.settle(self.vault, C.W.NOW)


class TwoOrders(Two):
    def test_the_default_is_two_and_add_order_writes_tests_then_code(self):
        self.assertEqual(self.config().board["tests_and_code"], "two")
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="orchestrator")
        tests, code = r.stdout.split()[0], r.stdout.split()[1]
        self.assertEqual((self.o(tests)["kind"], self.o(code)["kind"]), ("tests", "code"))
        self.assertEqual(self.o(code)["after"], [tests])
        self.assertEqual((self.o(tests)["covers"], self.o(code)["covers"]), (["clock-t2-r1"], ["clock-t2-r1"]))

    def test_the_order_s_text_is_written_with_it_and_shown(self):
        """K7 retired the work-order letter: the grounding (the repository, the paths, the sequence, how each
        requirement is verified) is the orders' text, given with --text and shown by `factory board show`."""
        text = "In the store repository: src/clock.py; prove r1 by a test of one commit per tick."
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", "--text", text,
                           where="orchestrator")
        self.assertEqual(r.returncode, 0, r.stderr)
        tests, code = r.stdout.split()[:2]
        self.assertEqual((self.o(tests)["text"], self.o(code)["text"]), (text, text))
        shown = self.run_board("show", tests, where="builders").stdout
        self.assertIn(text, shown)

    def test_the_code_order_cannot_be_picked_before_the_tests_order_is_done(self):
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="orchestrator")
        tests, code = r.stdout.split()[0], r.stdout.split()[1]
        self.settle()
        self.assertEqual((self.o(tests)["status"], self.o(code)["status"]), ("open", "held"))
        self.b("pick", code, code=2)
        self.b("pick", tests)
        self.b("done", tests, "--commit", "abc1234", "--test", "clock-t2-r1=tests/test_store.py::test_one")
        self.b("rule", tests, "confirm", where="inspector")
        self.assertEqual(self.o(tests)["status"], "done")
        self.assertEqual(self.o(code)["frozen"], {"commit": "abc1234",
                                                  "tests": {"clock-t2-r1": "tests/test_store.py::test_one"}},
                         "accepting the tests freezes them onto the code order")
        self.settle()
        self.b("pick", code)
        r = self.b("done", code, "--commit", "def5678")
        self.assertEqual(self.o(code)["report"]["commit"], "def5678", "the commit at which the frozen tests pass")

    def test_a_frozen_test_cannot_be_named_again_by_the_code_order(self):
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="orchestrator")
        tests, code = r.stdout.split()[0], r.stdout.split()[1]
        self.settle()
        self.b("pick", tests)
        self.b("done", tests, "--commit", "abc1234", "--test", "clock-t2-r1=tests/test_store.py::test_one")
        self.b("rule", tests, "confirm", where="inspector")
        self.settle()
        self.b("pick", code)
        r = self.b("done", code, "--commit", "def5678", "--test", "clock-t2-r1=tests/test_store.py::test_other", code=2)
        self.assertIn("frozen", r.stderr)


class OneOrder(Two):
    mode = "one"

    def test_one_keeps_a_single_order_that_reports_tests_then_code(self):
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="orchestrator")
        self.assertEqual(len(r.stdout.split(" added")[0].split()), 1)
        wo = r.stdout.split()[0]
        self.settle()
        self.assertEqual((self.o(wo)["kind"], self.o(wo)["phase"]), ("one", "tests"))
        self.b("pick", wo)
        self.b("done", wo, "--commit", "abc1234", "--test", "clock-t2-r1=tests/test_store.py::test_one")
        self.b("rule", wo, "confirm", where="inspector")
        self.assertEqual((self.o(wo)["status"], self.o(wo)["phase"]), ("picked", "code"), "tests accepted: the code next")
        self.b("done", wo, "--commit", "def5678")
        self.b("rule", wo, "confirm", where="inspector")
        self.assertEqual(self.o(wo)["status"], "done")

    def test_a_bad_mode_is_refused(self):
        import factory_config
        self.write_config(MAY + '\n[board]\ntests_and_code = "three"\n')
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn("tests_and_code", str(e.exception))


if __name__ == "__main__":
    unittest.main()
