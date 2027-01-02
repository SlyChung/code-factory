"""v21.5 (K1, K3): the monitor says whether a session is at its prompt, whatever its background subagents do; and the
export and Lanes carry the places a room could fill.

The board draws an idle session with live subagents as working. The kit's tell of places needs the session's own state,
so lanes_now keeps it beside the drawn one, and the kit's own reader (bin/fleetfresh.py) reads it back.

    python3 -m unittest discover -s tests -p 'test_v21_5_own_state.py'     (in monitor/)
"""
import json
import os
import sqlite3
import sys
import types
import unittest

from _collector_support import REPO

import base_export
import history_store as H
from test_collector_history import T0, iso
from test_v19_2_ledger_sessions import Sessions

sys.path.insert(0, os.path.join(REPO, "bin"))


class AtItsPrompt(Sessions):
    def read(self):
        import fleetfresh
        self.store.flush()
        config = types.SimpleNamespace(monitor={"history_db": self.path})
        return fleetfresh.read_lanes(config, self.t[0])["vault"]

    def test_a_turn_over_with_a_subagent_running_reads_idle_of_its_own(self):
        import fleetwatch
        self.hello(0, "s-1")
        self.send(1, event="state", session="s-1", state="working")
        self.send(2, event="subagent_start", session="s-1", subagent="a1", name="implementation")
        lane = self.read()
        self.assertEqual((lane["state"], lane["own_state"], lane["subs_running"]), ("working", "working", 1))
        self.assertFalse(fleetwatch.own_turn_over(lane))
        self.send(3, event="state", session="s-1", state="idle")          # the turn ends; its subagent works on
        self.send(4, event="tool", session="s-1", subagent="a1", tool="Bash")
        lane = self.read()
        self.assertEqual((lane["state"], lane["own_state"], lane["subs_running"]), ("working", "idle", 1))
        self.assertTrue(fleetwatch.own_turn_over(lane))
        self.assertFalse(fleetwatch.turn_over(lane), "every other use is unchanged")

    def test_a_subagent_s_permission_prompt_leaves_the_session_s_own_loop(self):
        self.hello(0, "s-1")
        self.send(1, event="subagent_start", session="s-1", subagent="a1", name="implementation")
        self.send(2, event="state", session="s-1", state="waiting", loop="idle")
        lane = self.read()
        self.assertEqual((lane["state"], lane["own_state"]), ("waiting", "idle"))
        self.send(3, event="state", session="s-1", state="waiting")       # its own prompt
        self.assertEqual(self.read()["own_state"], "waiting")

    def test_whether_a_call_is_under_way(self):
        """v2.0.0 (part 4, K6): a turn with a long call under way is not one that hangs."""
        self.hello(0, "s-1")
        self.send(1, event="state", session="s-1", state="working")
        self.assertIs(self.read()["in_call"], False)
        self.send(2, event="tool", session="s-1", tool="mcp__shop__load", call=1)
        self.assertIs(self.read()["in_call"], True)
        self.send(3, event="tool_done", session="s-1", call=1)
        self.assertIs(self.read()["in_call"], False)

    def test_a_new_session_s_state_not_an_older_one_s(self):
        self.hello(0, "s-old")
        self.send(1, event="state", session="s-old", state="idle")
        self.hello(60, "s-new")
        self.send(61, event="state", session="s-new", state="working")
        self.assertEqual(self.read()["own_state"], "working")

    def test_a_record_made_before_has_the_column_added(self):
        path = os.path.join(self.dir, "old.sqlite3")
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE lanes_now(id TEXT PRIMARY KEY, kind TEXT, parent TEXT, state TEXT, context_tokens "
                    "INTEGER, last_call REAL, t REAL, session TEXT, session_t0 REAL)")
        con.commit()
        con.close()
        store = H.HistoryStore(path, iso, clock=lambda: T0, repo=REPO)
        self.addCleanup(store.close)
        con = sqlite3.connect(path)
        self.addCleanup(con.close)
        self.assertIn("own_state", {r[1] for r in con.execute("PRAGMA table_info(lanes_now)")})


class TheExport(unittest.TestCase):
    def test_the_two_columns_and_an_old_line_not_measured(self):
        cols = base_export.CAPACITY_COLS
        self.assertEqual(cols[22:24], ("fillable", "fillable_minutes"))     # later releases add after them
        self.assertEqual(base_export.measured({"fillable": 4, "fillable_minutes": 40})[13:15], [4, 40])
        self.assertEqual(base_export.measured({"ready_idle": 1})[12:15], [1, "", ""])
        self.assertEqual(len(base_export.measured({})) + 9, len(cols))


if __name__ == "__main__":
    unittest.main()
