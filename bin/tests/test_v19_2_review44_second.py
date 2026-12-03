#!/usr/bin/env python3
"""The second review of #44 (v19.2), each finding red first, each through the watcher's own pass (bin/tests/watched.py).

  F1  the watcher runs the loop: after the floor pass, under the usage gate, and in `factory watch --once`

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_second.py'
"""
import contextlib
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class F1TheWatcherRunsTheLoop(Wd.Watched):
    def ask(self):
        self.b("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        rec = self.board.load(self.vault)
        return rec.orders[self.wo]["links"][-1]["id"]

    def test_one_watch_once_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        config = self.config()
        with open(self.tmux_up, "w") as h:
            h.write("")
        fw = self.fleetwatch
        saved = fw.lib
        self.addCleanup(setattr, fw, "lib", saved)
        fw.lib = lambda: type("L", (), {"config": staticmethod(lambda: config), "letter_date": saved().letter_date})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(fw.main(["--once"]), 0)
        self.assertEqual(self.status(self.wo), "open", out.getvalue())

    def test_the_loop_runs_after_the_floor_pass(self):
        got = self.turn()
        self.assertEqual(list(got), ["runs", "floor", "loop", "mail", "open", "morning"])

    def test_one_turn_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.turn(NOW)
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.status(self.wo), "open")

    def test_nothing_runs_while_the_gate_is_shut(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        self.gate = True
        self.assertEqual(self.turn(NOW), {})
        self.assertEqual(self.status(self.wo), "held")


for _cls in (F1TheWatcherRunsTheLoop,):
    for _name in dir(Wd.L.Loop):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
