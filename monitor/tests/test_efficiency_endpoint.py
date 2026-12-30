"""GET /api/efficiency (v15, K5) and the ledger's task and rework (K3, K4): collector/efficiency_source.py on the toy
factory of test_efficiency_records.

  Hooks     a ledger row carries the agent's active task when it was spent; tokens on a task after its first rework
            event are rework
  Document  the screen's figures from the ledger, the records and the meter; the weights named; no subject, path or
            title in it
"""
import json
import os

from test_collector_history import iso
from test_efficiency_records import DAY, T0, UTC, Toy, day

import efficiency_source as ES
import history_store as H


class Endpoint(Toy):
    def setUp(self):
        super().setUp()
        self.store_repo = self.store                    # the toy's crew repository, before the name is the history's
        self.t = [T0 + 2 * DAY]
        self.store = H.HistoryStore(":memory:", iso, clock=lambda: self.t[0])
        self.src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"),
                                       roster=self.roster, owner="amelia", crew={self.store_path(): "builders"}, kit=self.kit,
                                       tz=UTC, store=self.store, clock=lambda: self.t[0], week_start=lambda: T0 + 2 * DAY)
        self.src.poll()

    def store_path(self):
        return self.store_repo

    def at(self, days):
        self.t[0] = T0 + days * DAY

    def spend(self, days, agent, i, activity="code"):
        self.at(days)
        self.store.observe("tool_call", {"id": agent, "t": iso(self.t[0]), "tool": "Edit", "activity": activity})
        self.store.observe("agent", {"id": agent, "kind": "trade", "model": "Sonnet", "state": "working",
                                     "last_update": iso(self.t[0]), "tokens": {"input": i, "output": 0}})

    def ledger(self):
        return [(r["agent"], r["activity"], r["task"], r["input"]) for r in self.store.ledger_rows()]

    def test_a_row_carries_the_active_task_and_rework_after_the_first_rework_event(self):
        self.spend(2.1, "builders", 0)                  # a baseline
        self.spend(2.5, "builders", 100)                # inside p1-t1-builders's work package (day 2 10:00 .. day 3 09:00)
        self.spend(3 + 10.5 / 24, "builders", 130)      # after its report: no task (overhead)
        got = self.ledger()
        self.assertIn(("builders", "code", "p1-t1-builders", 100), got)
        self.assertIn(("builders", "code", "", 30), got, "between tasks: overhead")

    def test_usage_by_the_hour_sums_to_the_agents_weighted(self):
        """The review of #40, item 2 (K3.2): the ledger's weighted tokens, one event a row, for the figures file's
        hourly rows; summed, they are the Efficiency screen's agents' weighted tokens."""
        self.spend(2.1, "builders", 0)
        self.spend(2.5, "builders", 100)
        self.spend(2.6, "keeper", 0)
        self.spend(2.7, "keeper", 70)
        self.spend(3 + 10.5 / 24, "builders", 130)
        events = self.src.usage_events(None)
        self.assertTrue(all(set(g) == {"agent", "worker", "model", "activity"} for _, _, g in events))
        code, doc = self.src.doc("")
        self.assertEqual(code, 200)
        self.assertGreater(sum(w for _, w, _ in events), 0)
        self.assertAlmostEqual(sum(w for _, w, _ in events), sum(a["weighted"] for a in doc["agents"]), places=6)
        later = self.src.usage_events(T0 + 3 * DAY)
        self.assertLess(len(later), len(events), "since leaves the earlier rows out")

    def test_tokens_on_a_task_after_its_first_rework_event_are_rework(self):
        self.src.records["active"]["builders"] = [(T0 + 3 * DAY, None, "p1-t1-builders")]   # back on the task, still open
        self.spend(3.1, "builders", 0)
        self.spend(3.6, "builders", 40)                 # after the rejection (day 3 11:00)
        self.assertIn(("builders", "rework", "p1-t1-builders", 40), self.ledger())

    def test_the_document_and_its_privacy(self):
        self.spend(2.1, "builders", 0)
        self.spend(2.5, "builders", 100)
        code, doc = self.src.doc("")
        self.assertEqual(code, 200)
        self.assertIn("input 1 · output 5", doc["weights"])
        self.assertEqual(doc["agents"][0]["agent"], "builders")
        text = json.dumps(doc)
        for needle in ("CANARY", self.root):
            self.assertNotIn(needle, text)
        self.assertEqual(self.src.doc("from=nope")[0], 400)

    def test_each_pass_records_the_day_s_base_measures_and_exports_them(self):
        out = os.path.join(self.root, "_tools", "monitor", "export")
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={self.store_repo: "builders"}, kit=self.kit, tz=UTC, store=self.store,
                                  clock=lambda: self.t[0], export_dir=out)
        self.at(10)
        src.poll()
        kept = {(d, m) for d, m, _, _ in self.store.base_rows()}
        self.assertIn((day(8), "tasks.done"), kept)
        self.assertIn((day(10), "store.ledger_rows"), kept, "what keeping everything costs, day by day")
        self.assertEqual(sorted(os.listdir(out)), ["base-%s.csv" % day(10), "ledger-%s.csv" % day(10),
                                                   "orders-%s.csv" % day(10),        # v19.2 addendum (A5): each order's cost
                                                   "wakeups-%s.csv" % day(10)])      # v17.9 (K3): the day's wake-ups

    def test_the_vault_the_planner_and_the_inspector_are_measured_against_the_fleet(self):
        # v15 re-review: by their roster type, so the screen can say so; v19.3 (the review of #45, planner 13): the
        # planner took the retired orchestrator's place
        self.src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"),
                                       roster=dict(self.roster, planner="planner"), owner="amelia",
                                       crew={self.store_path(): "builders"}, kit=self.kit, tz=UTC, store=self.store,
                                       clock=lambda: self.t[0], week_start=lambda: T0 + 2 * DAY)
        self.src.poll()
        st, d = self.src.doc("")
        self.assertEqual(st, 200)
        self.assertEqual(d["fleet_measured"], ["inspector", "planner", "vault"])

    def test_each_pass_records_the_kit_s_release_in_force_and_the_requirements(self):
        # v15 review: the release from the factory: lines Health reads, to today; the requirements from the vault
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={self.store_repo: "builders"}, kit=self.kit, tz=UTC, store=self.store,
                                  clock=lambda: self.t[0],
                                  upgrades=lambda: [{"d": day(1), "short": "v2.14.0", "name": "x", "status": ""}])
        self.at(10)
        src.poll()
        kept = {(d, m): n for d, m, n, _ in self.store.base_rows()}
        self.assertEqual((kept.get((day(10), "kit.release.v2.14.0")), kept.get((day(10), "kit.days on release"))), (1, 10))
        self.assertEqual(kept.get((day(0), "requirements.written")), 3, "each task's one requirement, written on day 0")

    def test_the_roadmap_s_estimates(self):
        # v15, K7: a planned goal is priced on its requirements, a working one on those left, a goal with no tasks is not
        self.spend(2.1, "builders", 0)
        self.spend(2.5, "builders", 1000)                # 3000 weighted (Sonnet), in the week p1-t3-builders and p1-t1-builders were done
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={self.store_repo: "builders"}, kit=self.kit, tz=UTC, store=self.store,
                                  clock=lambda: T0 + 16 * DAY, week_start=lambda: T0 + 16 * DAY)
        src.poll()
        got = src.estimates([{"id": "g-planned", "place": "planned", "req_total": 6, "req_left": 6},
                             {"id": "g-working", "place": "current", "req_total": 6, "req_left": 2},
                             {"id": "g-empty", "place": "planned", "req_total": None, "req_left": None},
                             {"id": "g-done", "place": "accomplished", "req_total": 3, "req_left": 0}])
        self.assertEqual(sorted(got), ["g-empty", "g-planned", "g-working"])
        self.assertEqual((got["g-planned"]["n"], got["g-working"]["n"]), (6, 2))
        self.assertEqual(got["g-empty"]["text"], "not broken down yet")
        self.assertEqual(got["g-planned"]["per_req"], 3000 / 4, "3000 weighted over the 4 requirements proven those weeks")

    def test_the_timeline(self):
        # v15, K9: the phases (as the Roadmap labels them), the releases, trials and model changes, where the ledger starts
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={self.store_repo: "builders"}, kit=self.kit, tz=UTC, store=self.store,
                                  clock=lambda: self.t[0],
                                  goals=lambda: [{"id": "p1-clock1", "phase": "1", "title": "The clock ticks", "started": "2026-11-02",
                                                  "accomplished": None}],
                                  upgrades=lambda: [{"d": "2026-11-04", "short": "v2.14.2", "name": "Point releases"},
                                                    {"d": "2026-11-04", "short": "v2.14.0", "name": "The owner designs"}],
                                  trials=lambda: [{"agent": "builders", "sub": "review", "during": "haiku", "before": "inherit",
                                                   "start": T0 + DAY, "end": T0 + 3 * DAY}])
        self.spend(2.1, "builders", 0)
        tl = src.timeline()
        self.assertEqual(tl["goals"][0]["title"], "The clock ticks")
        self.assertEqual([r["short"] for r in tl["releases"]], ["v2.14.0", "v2.14.2"], "one day's releases in release order")
        self.assertEqual([(m["kind"], m["label"]) for m in tl["marks"]],
                         [("trial", "trial: builders.review on haiku"), ("trial", "trial ends: builders.review")])
        self.assertIsNotNone(tl["ledger_since"])

    def test_off_without_a_history(self):
        off = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                                  owner="amelia", crew={}, kit=None, tz=UTC, store=None)
        self.assertEqual(off.doc("")[0], 503)
