#!/usr/bin/env python3
"""v19.2 (K2): each ending and each link of an order is one form, one `factory board` command with named fields. A form
missing a field is refused with the field's name; "where it stopped" past board.where_stopped_words warns and is
accepted.

  done    --commit <sha> --test <requirement>=<test> ...   (a test for each requirement the order covers)
  stuck   --where "<where it stopped>" --why "<why nothing can be named>"
  wait    --on <wo> --where "<where it stopped>"

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_forms.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

W = C.W


class Forms(C.Board):
    @shapes.built_once("root")
    def setUp(self):
        super().setUp()
        self.write_config('\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\n')
        r = self.run_board("add", "order", "clock-t2", "builders", "--covers", "clock-t2-r1", where="planner")
        self.wo = r.stdout.split()[0]
        r = self.run_board("add", "order", "clock-t2", "builders", where="planner")
        self.other = r.stdout.split()[0]
        self.assertEqual(self.run_board("pick", self.wo, where="builders").returncode, 0)

    def order(self, oid=None):
        return self.board.load(self.vault).orders[oid or self.wo]

    def form(self, *args):
        return self.run_board(*args, where="builders")


class Done(Forms):
    def test_each_field_missing_is_refused_by_name(self):
        r = self.form("done", self.wo, "--test", "clock-t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--commit", r.stderr)
        r = self.form("done", self.wo, "--commit", "abc1234")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--test clock-t2-r1=", r.stderr)
        self.assertEqual(self.order()["status"], "picked", "nothing written")

    def test_the_form_whole(self):
        r = self.form("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.order()
        self.assertEqual((o["status"], o["report"]["commit"], o["report"]["tests"]),
                         ("reported", "abc1234", {"clock-t2-r1": "test_one_commit"}))


class Stuck(Forms):
    def test_each_field_missing_is_refused_by_name(self):
        for args, missing in ((["--why", "nothing names it"], "--where"), (["--where", "the build"], "--why")):
            r = self.form("stuck", self.wo, *args)
            self.assertEqual(r.returncode, 2)
            self.assertIn(missing, r.stderr)
        self.assertEqual(self.order()["status"], "picked")

    def test_the_form_whole_and_the_owner_sees_it(self):
        r = self.form("stuck", self.wo, "--where", "the build step", "--why", "it hangs and no log says why")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.order()
        self.assertEqual((o["status"], o["where"], o["stuck"]), ("stuck", "the build step", "it hangs and no log says why"))
        stuck = [x["order"] for x in self.board.for_owner(self.board.load(self.vault), W.NOW) if x["why"] == "stuck"]
        self.assertEqual(stuck, [self.wo])


class Wait(Forms):
    def test_each_field_missing_is_refused_by_name(self):
        r = self.form("wait", self.wo, "--where", "the parser")
        self.assertIn("--on", r.stderr)
        r = self.form("wait", self.wo, "--on", self.other)
        self.assertIn("--where", r.stderr)
        self.assertEqual(self.order()["status"], "picked")

    def test_the_form_whole(self):
        r = self.form("wait", self.wo, "--on", self.other, "--where", "the parser")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.order()
        self.assertEqual((o["status"], o["where"]), ("held", "the parser"))
        self.assertEqual(o["links"][-1]["id"], self.other)


class Ask(Forms):
    def test_each_field_missing_is_refused_by_name(self):
        whole = ["--to", "keeper", "--question", "Which clock?", "--where", "the store"]
        for i in range(0, len(whole), 2):
            args = whole[:i] + whole[i + 2:]
            r = self.form("ask", self.wo, *args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn(whole[i], r.stderr)
        self.assertEqual(self.order()["status"], "picked")

    def test_the_form_whole_with_a_default(self):
        r = self.form("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store",
                      "--default", "the one clock")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.board.load(self.vault)
        q = rec.questions[rec.orders[self.wo]["links"][-1]["id"]]
        self.assertEqual((q["asked"], q["to"], q["default"], q["where"]),
                         ("Which clock?", "keeper", "the one clock", "the store"))
        self.assertEqual(rec.orders[self.wo]["status"], "held")


class WhereStopped(Forms):
    def test_past_the_words_it_warns_and_accepts(self):
        self.write_config('\n[board]\nwhere_stopped_words = 5\n\n[board.may]\ntrade = ["pick", "stuck"]\n')
        r = self.form("stuck", self.wo, "--where", "one two three four five six", "--why", "nothing to name")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("6 words, over board.where_stopped_words (5)", r.stdout)
        self.assertEqual(self.order()["where"], "one two three four five six", "accepted whole")

    def test_the_default(self):
        self.assertEqual(self.config().board["where_stopped_words"], 150)


if __name__ == "__main__":
    unittest.main()
