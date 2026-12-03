#!/usr/bin/env python3
"""v19.2 (K3): held, stuck, and being told. A held order is freed on the pass after its last link resolves, returns to
its agent's list at its priority, and the agent is told in one line through its session; never by a letter, and the
telling changes nothing on the board. The review of #44: only an idle agent is told (started, or its line typed into
its emptied session; not while the usage gate is shut); a working or down one reads its list at its next clear or start. A stuck order is on the owner's list at once.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_told.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN


class Told(L.Loop):
    def setUp(self):
        super().setUp()
        self.started = []
        self.gate = False

    def run_pass(self, now=NOW):
        lanes = {s: {"state": "idle", "context_tokens": None, "last_call": now, "subs_running": 0} for s in self.up}
        return self.loop.loop_pass(self.config(), now, send=lambda stem, keys: self.typed.append((stem, keys)),
                                   running=lambda stem: stem in self.up,
                                   start=lambda stem, line: self.started.append((stem, line)),
                                   gate_shut=lambda: self.gate, lanes=lanes)

    def held_on_both(self):
        q = self.board.ask(self.vault, self.wo, "keeper", "Which clock?", who="builders", now=NOW)
        self.board.file_run(self.vault, self.wo, "R-%d" % 3, who="builders", now=NOW)
        return q

    def told(self, stem="builders"):
        return [k for s, k in self.typed if s == stem and "is free" in k]

    def test_an_order_held_on_a_question_and_a_run_frees_only_when_both_resolve_and_is_told_once(self):
        q = self.held_on_both()
        self.run_pass()
        # the review of #44 (4): only an idle agent is told; this one has nothing else open, so it registers idle
        # (the second review of #44, F3: idle is refused with an order open; builders' other order is readers' here)
        self.board.change(self.vault, self.other, {"agent": "readers"}, who="kit", now=NOW)
        self.assertEqual(self.run_board("idle", "builders", where="builders").returncode, 0)
        self.board.answer(self.vault, q, "The one clock.", who="keeper", now=NOW)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.board.load(self.vault).orders[self.wo]["status"], "held")
        self.assertEqual(self.told(), [])
        self.board.result(self.vault, "R-%d" % 3, "passed", who="kit", now=NOW)
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.board.load(self.vault).orders[self.wo]["status"], "open")
        self.assertEqual(len(self.told()), 1)
        self.assertIn(self.wo, self.told()[0])
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual(len(self.told()), 1, "once")

    def test_being_told_changes_nothing_on_the_board(self):
        q = self.held_on_both()
        self.board.answer(self.vault, q, "yes", who="keeper", now=NOW)
        self.board.result(self.vault, "R-%d" % 3, "passed", who="kit", now=NOW)
        self.run_pass()
        log = self.board.log_entries(self.vault)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.board.log_entries(self.vault), log)

    def test_an_agent_down_and_not_idle_is_never_told_its_next_start_reads_its_list(self):
        # the review of #44 (4), retargeted from "an agent down is told when it is next up"
        self.up.discard("builders")
        q = self.held_on_both()
        self.board.answer(self.vault, q, "yes", who="keeper", now=NOW)
        self.board.result(self.vault, "R-%d" % 3, "passed", who="kit", now=NOW)
        self.run_pass()
        self.assertEqual(self.told(), [])
        self.up.add("builders")
        self.run_pass(NOW + MIN)
        self.assertEqual(self.told(), [])
        self.assertEqual(self.started, [])

    def test_an_idle_agent_is_started_but_not_while_the_gate_is_shut(self):
        self.run_pass(NOW - MIN)                   # the second review of #44 (F10): no idle before the first run replayed
        self.board.change(self.vault, self.other, {"status": "held"}, who="kit", now=NOW)   # readers' order, freed below
        self.board.change(self.vault, self.other, {"agent": "readers", "links": []}, who="kit", now=NOW)
        r = self.run_board("idle", "readers", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.up.discard("readers")
        self.gate = True
        self.run_pass()
        self.assertEqual(self.started, [], "nobody is started while the gate is shut")
        self.gate = False
        self.run_pass(NOW + MIN)
        self.assertEqual([s for s, _ in self.started], ["readers"])
        self.assertIn(self.other, self.started[0][1])


if __name__ == "__main__":
    unittest.main()
