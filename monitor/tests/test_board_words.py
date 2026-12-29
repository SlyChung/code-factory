"""v16.6 (K1): one snapshot, one meaning per word (claude_code_dev's V16.6-BRIEF).

  Snapshot  the Board and the Roadmap come from one build and carry its stamp; a change in the vault makes a new stamp,
            and the collector sends a `board` event with it, once per change
  Stuck     the summary splits "stuck" into waiting on a stale agent and in a loop, each naming its agents; the bar's
            red segment counts the same tasks whatever their state, and the held segment only the held ones not stuck
  Estimate  no requirement proven since the ledger began, or a rate of 0: no figure, never a product with 0
"""
import datetime
import os
import unittest

from _collector_support import Tree
from test_board_source import NOON, TZ, Board
from test_efficiency_records import DAY, T0, UTC, Toy

import efficiency as E
import efficiency_source as ES
import history_store as H
from test_collector_history import iso

NO_FIGURE = "no figure yet (no requirement proven since the ledger began)"


class Snapshot(Board):
    def test_both_documents_carry_the_same_stamp(self):
        src = self.source()
        _, board = src.board_doc()
        _, road = src.roadmap_doc()
        self.assertIsInstance(board["snapshot"], str)
        self.assertTrue(board["snapshot"])
        self.assertEqual(board["snapshot"], road["snapshot"], "one build, one stamp")

    def test_a_task_claimed_between_two_builds_makes_a_new_stamp_and_time_alone_does_not(self):
        src = self.source()
        first = src.board_doc()[1]["snapshot"]
        self.clock.t += 30
        self.assertEqual(src.board_doc()[1]["snapshot"], first, "nothing changed: the same snapshot")
        self.edit("vault/Board/Tasks/p1-t7-builders.md", "state: open", "state: claimed")
        board, road = src.board_doc()[1], src.roadmap_doc()[1]
        self.assertNotEqual(board["snapshot"], first)
        self.assertEqual(board["snapshot"], road["snapshot"])
        card = next(g for g in road["goals"] if g["place"] == "current")
        self.assertEqual(card["progress"], board["goal"]["progress"], "the same counts on both")

    def test_the_collector_sends_a_board_event_once_per_change(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        app = t.app(clock=self.clock, board=self.source())
        sent = []
        app.broadcast = lambda event, data: sent.append((event, data)) if event == "board" else None   # K2's agents aside
        app.poll_board()
        stamp = app.board.board_doc()[1]["snapshot"]
        self.assertEqual(sent, [("board", {"snapshot": stamp})], "the first build is news")
        app.poll_board()
        self.assertEqual(len(sent), 1, "an unchanged build is not")
        self.edit("vault/Board/Tasks/p1-t7-builders.md", "state: open", "state: claimed")
        app.poll_board()
        self.assertEqual(sent[-1], ("board", {"snapshot": app.board.board_doc()[1]["snapshot"]}))
        self.assertEqual(len(sent), 2)


class Stuck(Board):
    def stale_parcels(self):
        long_ago = datetime.datetime.fromtimestamp(NOON - 600, TZ).isoformat()
        self.agents = [{"name": "parcels", "kind": "trade", "state": "working", "last_update": long_ago}]

    def stuck_rows(self, rows):
        return [r for r in rows if r["holds"] and r["holds"][0]["kind"] in ("loop", "stale")]

    def test_the_summary_splits_stuck_and_names_its_agents(self):
        self.stale_parcels()
        self.loops = [["orchestrator", "vault"]]
        doc = self.board()
        s = doc["summary"]
        stale = [r for r in doc["tasks"] if r["holds"] and r["holds"][0]["kind"] == "stale"]
        loop = [r for r in doc["tasks"] if r["holds"] and r["holds"][0]["kind"] == "loop"]
        self.assertTrue(stale and loop, "the fixture has both")
        self.assertEqual((s["stale"], s["loop"]), (len(stale), len(loop)))
        self.assertEqual(s["stuck"], len(stale) + len(loop))
        self.assertEqual(s["stale_agents"], ["parcels"])
        self.assertEqual(s["loop_agents"], ["orchestrator", "vault"])

    def test_nothing_stuck_names_no_one(self):
        s = self.board()["summary"]
        self.assertEqual((s["stale"], s["loop"], s["stale_agents"], s["loop_agents"]), (0, 0, [], []))

    def test_the_bar_s_segments_and_the_summary_count_the_same_tasks(self):
        self.stale_parcels()
        doc = self.board()
        rows, p = doc["tasks"], doc["goal"]["progress"]
        stuck = self.stuck_rows(rows)
        self.assertTrue(any(r["state"] != "held" for r in stuck), "a claimed or planned task waiting on a stale agent")
        self.assertEqual(p["stuck"], len(stuck))
        self.assertEqual(p["stuck"], doc["summary"]["stuck"], "one word, one count")
        rest = [r for r in rows if r not in stuck]
        self.assertEqual(p["held"], sum(r["state"] == "held" for r in rest), "held: the held ones not stuck")
        self.assertEqual(p["in_progress"], sum(r["state"] in ("claimed", "proposed done") for r in rest))
        self.assertEqual(p["to_do"], sum(r["state"] in ("planned", "open") for r in rest))
        self.assertEqual(p["done"], sum(r["state"] == "done" for r in rows))
        self.assertEqual(p["done"] + p["in_progress"] + p["stuck"] + p["held"] + p["to_do"], p["total"])

    def test_the_roadmap_s_card_counts_the_same(self):
        self.stale_parcels()
        board, road = self.board(), self.roadmap()
        card = next(g for g in road["goals"] if g["place"] == "current")
        self.assertEqual(card["progress"], board["goal"]["progress"])

    def test_nothing_stuck_leaves_the_bar_as_before(self):
        p = self.board()["goal"]["progress"]
        self.assertEqual({k: p[k] for k in ("done", "in_progress", "stuck", "held", "to_do", "total")},
                         {"done": 2, "in_progress": 3, "stuck": 0, "held": 2, "to_do": 2, "total": 9})


class NoRate(unittest.TestCase):
    FIT = {"slope": 0.05, "rate": 0.1, "r2": 0.97, "n": 40}

    def test_no_requirement_proven_is_no_figure(self):
        self.assertEqual(E.estimate(165, [(1e6, 0), (2e6, 0)], self.FIT), {"label": "estimate", "text": NO_FIGURE})

    def test_a_rate_of_0_is_no_figure_never_165_times_0(self):
        e = E.estimate(165, [(0, 3), (0, 4)], self.FIT)
        self.assertEqual(e, {"label": "estimate", "text": NO_FIGURE})

    def test_not_broken_down_yet_is_unchanged(self):
        self.assertEqual(E.estimate(None, [(0, 3)], self.FIT)["text"], "not broken down yet")


class SinceTheLedger(Toy):
    """The toy's tasks were proven on days 7 to 9 (test_efficiency_records)."""

    def source(self, spend_day):
        store = H.HistoryStore(":memory:", iso, clock=lambda: T0 + (spend_day or 0) * DAY)
        if spend_day is not None:
            for i, d in ((0, spend_day), (1000, spend_day + 0.1)):
                store.observe("tool_call", {"id": "builders", "t": iso(T0 + d * DAY), "tool": "Edit", "activity": "code"})
                store.observe("agent", {"id": "builders", "kind": "trade", "model": "Sonnet", "state": "working",
                                        "last_update": iso(T0 + d * DAY), "tokens": {"input": i, "output": 0}})
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC, store=store,
                                  clock=lambda: T0 + 16 * DAY, week_start=lambda: T0 + 16 * DAY)
        src.poll()
        return src

    GOALS = [{"id": "g", "place": "planned", "req_total": 165, "req_left": 165}]

    def test_an_empty_ledger_is_no_figure(self):
        self.assertEqual(self.source(None).estimates(self.GOALS)["g"], {"label": "estimate", "text": NO_FIGURE})

    def test_requirements_proven_before_the_ledger_began_do_not_price_it(self):
        self.assertEqual(self.source(12).estimates(self.GOALS)["g"], {"label": "estimate", "text": NO_FIGURE})

    def test_requirements_proven_after_it_began_still_do(self):
        e = self.source(2.1).estimates(self.GOALS)["g"]
        self.assertEqual(e["n"], 165)
        self.assertGreater(e["per_req"], 0)


if __name__ == "__main__":
    unittest.main()
