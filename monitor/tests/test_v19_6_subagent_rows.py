"""v19.6 (K2): each subagent type's start size and share of the week.

  Probes     `factory probe`'s rows (<tools_dir>/watch/probes.jsonl) join v19.4's start-size record, marked as probes
             and on no order: never an order's cost, and added once however often the file is read
  Days       per subagent type per day, in the factory's time zone: runs, tokens, and the tokens of the orders they
             served; a probe is not a run
  Health     a definition never measured (no run, no probe) is named; one whose last start is above
             agents.start_size_warn is named with its start

    python3 -m unittest discover -s tests -p 'test_v19_6_subagent_rows.py'     (in monitor/)
"""
import datetime
import json
import os
import sqlite3
import unittest

from _collector_support import REPO  # noqa: F401

import work_source
from test_v19_4_subagent_costs import Subagents
from test_v19_2_order_costs import T0, WHO

UTC = datetime.timezone.utc
DAY = 86400.0


def probe(name, size, t=T0 + 50, kind="trade", agent=WHO):
    return {"t": t, "agent": agent, "type": kind, "name": name, "model": "haiku", "start_size": size, "probe": True,
            "outcome": "measured" if size is not None else "no subagent message came"}


class Probes(Subagents):
    def test_a_probe_joins_the_start_size_record_on_no_order(self):
        oid = self.worked(["scout"])
        before = self.rows()[oid]
        self.store.add_probes([probe("triage", 8800), probe("review", None)])
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            got = con.execute("SELECT name, ord, start_size, probe FROM subagent_runs WHERE probe = 1 "
                              "ORDER BY name").fetchall()
        finally:
            con.close()
        self.assertEqual(got, [("review", "", None, 1), ("triage", "", 8800, 1)])
        self.assertEqual(self.rows()[oid], before, "a probe is never an order's cost")

    def test_read_twice_it_is_added_once(self):
        self.store.add_probes([probe("triage", 8800)])
        self.store.add_probes([probe("triage", 8800)])
        self.assertEqual([s for s in self.store.subagent_starts() if s["probe"]],
                         [{"name": "triage", "agent": WHO, "t": T0 + 50, "start_size": 8800, "probe": True}])


class Days(Subagents):
    def test_runs_tokens_and_served_tokens_by_type_by_day(self):
        self.worked(["scout", "scout", "test-maker"])
        self.store.add_probes([probe("scout", 9000)])
        got = {(d["day"], d["name"]): d for d in self.store.subagent_days(UTC)}
        day = datetime.datetime.fromtimestamp(T0, UTC).strftime("%Y-%m-%d")
        scout = got[(day, "scout")]
        self.assertEqual((scout["runs"], scout["tokens"], scout["served"]), (2, 980 + 981, 980 + 981))
        self.assertEqual(got[(day, "test-maker")]["runs"], 1)
        self.assertEqual(len(got), 2, "a probe is not a run")

    def test_the_day_is_the_factory_s(self):
        self.worked(["scout"])
        west = datetime.timezone(datetime.timedelta(hours=-10))
        (d,) = self.store.subagent_days(west)
        self.assertEqual(d["day"], datetime.datetime.fromtimestamp(T0, west).strftime("%Y-%m-%d"))

    def test_a_run_on_no_order_counts_its_tokens_but_serves_none(self):
        self.hello(0, "s-1")
        self.sub_start(5, "s-1", "w0", "triage")
        self.sub_context(6, "s-1", "w0", 300, 30)
        self.sub_stop(7, "s-1", "w0")
        (d,) = self.store.subagent_days(UTC)
        self.assertEqual((d["name"], d["runs"], d["tokens"], d["served"]), ("triage", 1, 330, 0))


class Health(unittest.TestCase):
    DEFS = [("trade", "scout"), ("trade", "review"), ("vault", "reader")]

    def test_never_measured_and_over_the_warning_are_named(self):
        starts = [{"name": "scout", "agent": "a", "t": 10.0, "start_size": 9000, "probe": False},
                  {"name": "scout", "agent": "a", "t": 20.0, "start_size": 41000, "probe": True},
                  {"name": "reader", "agent": "v", "t": 15.0, "start_size": 12000, "probe": False}]
        got = work_source.subagent_health(self.DEFS, starts, warn=30000)
        self.assertEqual(got["unmeasured"], ["trade/review"])
        self.assertEqual(got["over"], [{"definition": "trade/scout", "start": 41000, "probe": True}])
        self.assertEqual(got["warn"], 30000)

    def test_without_a_warning_only_the_unmeasured(self):
        got = work_source.subagent_health(self.DEFS, [], warn=None)
        self.assertEqual((got["unmeasured"], got["over"]), (["trade/scout", "trade/review", "vault/reader"], []))

    def test_a_probe_that_measured_nothing_is_not_a_measure(self):
        starts = [{"name": "review", "agent": "a", "t": 1.0, "start_size": None, "probe": True}]
        self.assertIn("trade/review", work_source.subagent_health(self.DEFS, starts, warn=None)["unmeasured"])



class Source(unittest.TestCase):
    """The work document carries them: the probes file is read into the store at each build; Health's subagents
    block names every definition the kit ships; spend.subagent_days holds fourteen days."""

    def setUp(self):
        import test_v19_5_work as T
        T.Source.setUp(self)
        root = self.vault
        self.config.layout = {"tools_dir": "tools"}
        self.config.at_root = lambda rel: os.path.join(root, rel)
        self.config.start_size_warn = 30000
        self.added = []
        added = self.added

        class Store:
            def order_rows(self):
                return []

            def add_probes(self, rows):
                added.extend(rows)

            def subagent_starts(self):
                return [{"name": "scout", "agent": "a", "t": 1.0, "start_size": 41000, "probe": True}]

            def subagent_days(self, tz, frm=None, to=None):
                return [{"day": "2026-11-20", "name": "scout", "runs": 2, "tokens": 900, "served": 800, "frm": frm}]
        self.store = Store()

    def doc(self):
        import test_v19_5_work as T
        code, doc = work_source.WorkSource(self.config, store=self.store, agents=lambda: T.AGENTS,
                                           clock=lambda: T.NOW).doc()
        self.assertEqual(code, 200, doc)
        return doc

    def test_the_probes_file_is_read_into_the_store(self):
        path = self.config.at_root("tools/watch/probes.jsonl")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as h:
            h.write(json.dumps(probe("triage", 8800)) + "\nnot json\n")
        self.doc()
        self.assertEqual([r["name"] for r in self.added], ["triage"])

    def test_health_names_every_definition_and_efficiency_has_the_days(self):
        import test_v19_5_work as T
        doc = self.doc()
        sub = doc["health"]["subagents"]
        self.assertEqual(sub["over"], [{"definition": "trade/scout", "start": 41000, "probe": True}])
        self.assertEqual(len(sub["unmeasured"]), 18, "every definition but the scout")
        (d,) = doc["spend"]["subagent_days"]
        self.assertEqual((d["name"], d["frm"]), ("scout", T.NOW - 14 * DAY))
        self.assertEqual(doc["spend"]["subagent_today"], "2026-11-20")


if __name__ == "__main__":
    unittest.main()
