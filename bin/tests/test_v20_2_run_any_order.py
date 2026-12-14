#!/usr/bin/env python3
"""The first-day faults brief (K5): the run form takes an order that names no task.

  mail      an agent holding a mail order (or an answer or issue order) files the owner's run with --task of a real
            task: the request names that task, links to the order and holds it, as any run does
  unknown   --task naming no task of the board is refused with one line, and nothing is written
  none      a mail order's run with no --task is refused with one line naming the option (the console reads a trade's
            request by its task); the millwright's issue order still files with none, by its letter
  task      a task order behaves as today, and --task naming another task than its own is refused

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_run_any_order.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_run_form as R  # noqa: E402

NOW = R.NOW


class AnyOrder(R.RunForm):
    def as_readers(self, *args):
        return self.run_board(*args, where="readers")

    def mail_order(self, kind="mail"):
        rec = self.board.load(self.vault)
        oid = self.board._next(rec.orders, self.board.ORDER_RE, "wo-")
        self.board.add_mail_order(self.vault, "readers", "readers/2026-11-20-conductor-clock-t2-stage.md", oid, NOW,
                                  kind=kind)
        r = self.as_readers("pick", oid)
        self.assertEqual(r.returncode, 0, r.stderr)
        return oid

    def test_a_mail_order_with_a_real_task_files_and_is_held(self):
        oid = self.mail_order()
        r = self.as_readers("run", oid, "--task", "clock-t2", *self.whole())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        names = [n for n in self.queue() if "wo-%s" % oid[len("wo-"):] in n]
        self.assertEqual(len(names), 1, self.queue())
        import fleetruns
        f = fleetruns.parse(self.config(), os.path.join(self.root, "mail", "runs", names[0]))["fields"]
        self.assertEqual((f["task"], f["wo"]), ("clock-t2", oid[len("wo-"):]))
        o = self.order(oid)
        self.assertEqual(o["status"], "held")
        self.assertEqual((o["links"][-1]["kind"], o["links"][-1]["id"]), ("run", names[0][:-3]))

    def test_an_answer_order_files_with_its_task(self):
        rec = self.board.load(self.vault)
        oid = self.board._next(rec.orders, self.board.ORDER_RE, "wo-")
        self.board.add_question_order(self.vault, "readers", "q-9", oid, NOW)
        r = self.as_readers("pick", oid)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.as_readers("run", oid, "--task", "clock-t2", *self.whole())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.order(oid)["status"], "held")

    def test_a_task_that_does_not_exist_is_refused_in_one_line(self):
        oid = self.mail_order()
        before = self.queue()
        r = self.as_readers("run", oid, "--task", "clock-t999", *self.whole())
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn("clock-t999", r.stderr)
        self.assertEqual(self.queue(), before)
        self.assertEqual(self.order(oid)["status"], "picked")

    def test_a_mail_order_with_no_task_is_refused_naming_the_option(self):
        oid = self.mail_order()
        r = self.as_readers("run", oid, *self.whole())
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
        self.assertIn("--task", r.stderr)
        self.assertEqual(self.order(oid)["status"], "picked")

    def test_a_task_order_behaves_as_today_and_names_only_its_own_task(self):
        r = self.form("run", self.wo, "--task", "clock-t9", *self.whole())
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("clock-t2", r.stderr)
        r = self.form("run", self.wo, "--task", "clock-t2", *self.whole())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.order()["status"], "held")


for _name in [n for n in dir(R.RunForm) if n.startswith("test_")]:
    setattr(AnyOrder, _name, None)          # the base class's own tests run in their own file


if __name__ == "__main__":
    unittest.main()
