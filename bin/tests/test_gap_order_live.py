#!/usr/bin/env python3
"""One gap, one unfinished gap order: a held or stuck order counts as the gap's order, extras already on the board are
closed, and a gap that closes closes its order whatever its status.

    python3 -m unittest discover -s bin/tests -p 'test_gap_order_live.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_vault_spec as V  # noqa: E402

NOW = V.NOW
VAULT = V.VAULT
W900, W901 = "wo-%d" % 900, "wo-%d" % 901       # built: no concrete order number in a fixture (test_agents' deny-list)


class OneOrderAGap(V.VaultSpec):
    def first(self):
        self.gid = self.gap()
        self.loop_orders()
        return self.vault_jobs()[0][0]

    def form(self, *args):
        r = self.run_board(*args, where="vault")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def held(self, oid):
        self.form("pick", oid)
        self.form("ask", oid, "--to", "claude_design", "--question", "how does a tick batch?", "--where", "read it")

    def statuses(self):
        return {i: s for i, _, _, s in self.vault_jobs()}

    def extra(self, number):
        import board
        return board.add_gap_order(self.vault, VAULT, self.gid, number, NOW)

    def close_gap(self):
        import unplanned
        unplanned.gap(self.vault, ["close", self.gid, "--by", "co-1"], VAULT, NOW)

    def test_a_held_order_gets_no_second(self):
        oid = self.first()
        self.held(oid)
        for k in range(1, 4):
            self.loop_orders(NOW + 130 * k)
        self.assertEqual(self.statuses(), {oid: "held"})

    def test_a_stuck_order_gets_no_second(self):
        oid = self.first()
        self.form("pick", oid)
        self.form("stuck", oid, "--where", "the page", "--why", "nothing to name")
        self.loop_orders(NOW + 130)
        self.assertEqual(self.statuses(), {oid: "stuck"})

    def test_a_held_order_is_done_when_its_gap_closes(self):
        oid = self.first()
        self.held(oid)
        self.close_gap()
        self.loop_orders(NOW + 130)
        self.assertEqual(self.statuses(), {oid: "done"})

    def test_extras_are_closed_and_the_one_that_asked_is_kept(self):
        oid = self.first()
        asked = self.extra(W900)
        self.extra(W901)
        self.held(asked)
        self.loop_orders(NOW + 130)
        self.assertEqual(self.statuses(), {oid: "done", asked: "held", W901: "done"})

    def test_a_picked_order_is_the_one_kept(self):
        oid = self.first()
        late = self.extra(W900)
        self.form("pick", late)
        self.loop_orders(NOW + 130)
        self.assertEqual(self.statuses(), {oid: "done", late: "picked"})


if __name__ == "__main__":
    unittest.main()
