"""v19.2 addendum, A8: the rows the ledger fault wrote are marked, kept, and left out of every figure.

The rule (A6's bound applied backwards): one agent's (or one worker type's) tokens in one minute, its rows' four kinds
together, above monitor.ledger_minute_bound is a row the fault wrote, and every ledger row of that agent and minute is
marked. So are the history's weights for that minute (usage), the wake-ups (turns) and worker runs whose span holds it.
The true increases of those minutes are lost; nothing is invented for them, and nothing is deleted.

  The dry run    the default: the rows it would mark, by day and agent, and each day's total before and after; it writes
                 nothing (the file's bytes are unchanged)
  --apply        marks them; a second run finds nothing
  Every figure   leaves marked rows out: the ledger's reads, the Timeline's weights, the wake-ups, the meter's fit (an
                 interval holding a marked minute says nothing about the fleet) and Efficiency's days
  Shown          the daily export (ledger-<day>.csv: `marked`; base-<day>.csv: `incomplete`), Efficiency's days and the
                 timeline every chart over time draws, and the figures file's hours, which `usage` and `series` name

    python3 -m unittest discover -s tests -p 'test_v19_2_ledger_repair.py'     (in monitor/)
"""
import csv
import datetime
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

from _collector_support import REPO

import base_export
import efficiency
import history_store as H
try:
    import ledger_repair
except ImportError:            # before A8: every test here fails on its own line, not at import
    ledger_repair = None
from test_collector_history import T0, iso

sys.path.insert(0, os.path.join(os.path.dirname(REPO), "factory_mcp"))
import figures_tools  # noqa: E402

UTC = datetime.timezone.utc
BOUND = 50000000
DAY0 = T0 - T0 % 86400 + 86400          # a whole UTC day, after T0
M0 = int(DAY0 // 60) + 600              # 10:00 that day
ORDINARY = (1000, 100, 50000, 0)        # one ordinary minute: 51,100 tokens
FAULT = [18500000000, 592000000, 596000000, 598000000, 600000000]     # cache reads the fault added as one minute's


def sha(path):
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()


class Repair(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fm-a8-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.path = os.path.join(self.dir, "history.sqlite3")
        self.t = [DAY0 + 86400]
        H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO).close()     # the schema, as the monitor makes it
        con = sqlite3.connect(self.path)
        ledger, usage = [], []
        for k in range(10):                                              # the vault's ordinary minutes, and the orchestrator's
            for agent in ("vault", "orchestrator"):
                ledger.append((M0 + k, agent, "", "Opus", "code", "") + ORDINARY + (1, 10))
                usage.append((M0 + k, agent, 10))
        for k, cr in enumerate(FAULT):                                   # the fault's rows, among them
            ledger.append((M0 + 20 + k, "vault", "", "Opus", "code", "", 0, 0, cr, 0, 1, cr // 10))
            usage.append((M0 + 20 + k, "vault", cr // 10))
        ledger.append((M0 + 30, "vault", "", "Opus", "code", "", 0, 0, 30000000, 0, 1, 3))      # 30 M + 30 M in one minute:
        ledger.append((M0 + 30, "vault", "", "Opus", "other", "", 0, 0, 30000000, 0, 1, 3))     # the activities summed
        usage.append((M0 + 30, "vault", 6))
        ledger.append((M0 + 40, "vault", "vault-scribe", "Sonnet", "code", "") + ORDINARY + (1, 10))   # a worker's ordinary row
        con.executemany("INSERT INTO ledger(minute, agent, sub, model, activity, task, input, output, cache_read, "
                        "cache_write, calls, w) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", ledger)
        con.executemany("INSERT INTO usage(minute, agent, w) VALUES (?, ?, ?)", usage)
        con.executemany("INSERT INTO agents(id, kind, parent, name, model) VALUES (?, ?, NULL, ?, 'Opus')",
                        [("vault", "vault", "vault"), ("orchestrator", "orchestrator", "orchestrator")])
        con.executemany("INSERT INTO turns(agent, t0, t1, did, calls, w) VALUES (?, ?, ?, ?, ?, ?)",
                        [("vault", (M0 + 19) * 60.0, (M0 + 26) * 60.0, 0, 5, 99999999),     # spans the fault: marked
                         ("vault", (M0 + 1) * 60.0, (M0 + 3) * 60.0, 0, 2, 20)])           # an ordinary one: kept
        con.commit()
        con.close()

    def store(self):
        s = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.addCleanup(s.close)
        return s

    def run_repair(self, *argv):
        out = io.StringIO()
        code = ledger_repair.repair(self.path, BOUND, UTC, apply="--apply" in argv, out=out)
        return code, out.getvalue()

    def day_total(self, s):
        return sum(r["input"] + r["output"] + r["cache_read"] + r["cache_write"]
                   for r in s.ledger_rows(DAY0, DAY0 + 86400))


class DryRun(Repair):
    def test_it_lists_exactly_the_fault_s_rows_and_writes_nothing(self):
        before = sha(self.path)
        code, text = self.run_repair()
        self.assertEqual(code, 0)
        self.assertEqual(sha(self.path), before, "a dry run writes nothing")
        day = datetime.datetime.fromtimestamp(DAY0, UTC).date().isoformat()
        self.assertIn("%s  vault  7 rows  %d tokens" % (day, sum(FAULT) + 60000000), text)
        self.assertNotIn("orchestrator", text.split("before")[0])
        ordinary = 20 * sum(ORDINARY) + sum(ORDINARY)
        self.assertIn("%s  before %d  after %d" % (day, ordinary + sum(FAULT) + 60000000, ordinary), text)
        self.assertIn("dry run: nothing marked; --apply marks them", text)

    def test_the_monitor_s_first_start_marks_nothing(self):
        s = self.store()
        self.assertGreater(self.day_total(s), sum(FAULT), "nothing is marked unasked")


class Apply(Repair):
    def test_the_day_s_total_is_the_ordinary_rows_and_a_second_run_finds_nothing(self):
        code, text = self.run_repair("--apply")
        self.assertEqual(code, 0)
        self.assertIn("marked 7 rows", text)
        s = self.store()
        self.assertEqual(self.day_total(s), 21 * sum(ORDINARY))
        everything = s.ledger_rows(DAY0, DAY0 + 86400, marked=True)
        self.assertEqual(len(everything), 28, "nothing is deleted")
        self.assertEqual(sum(1 for r in everything if r["marked"]), 7)
        s.close()
        code, text = self.run_repair("--apply")
        self.assertEqual(code, 0)
        self.assertIn("nothing to mark", text)

    def test_the_weights_and_the_wake_ups_leave_them_out(self):
        self.run_repair("--apply")
        s = self.store()
        self.assertEqual([t["w"] for t in s.turns()], [20])
        doc = s.query(DAY0, DAY0 + 86400, 60)
        vault = [a for a in doc["agents"] if a["id"] == "vault"][0]
        self.assertEqual(vault["weighted_tokens"], 100)

    def test_the_export_carries_the_mark(self):
        self.run_repair("--apply")
        s = self.store()
        day = datetime.datetime.fromtimestamp(DAY0, UTC).date().isoformat()
        s.record_base({day: {"tasks_done": 1}}, day)
        out = os.path.join(self.dir, "export")
        base_export.write_csv(s, out, day, UTC)
        with open(os.path.join(out, "ledger-%s.csv" % day), newline="") as h:
            rows = list(csv.DictReader(h))
        self.assertEqual(len(rows), 28)
        self.assertEqual(sum(int(r["marked"]) for r in rows), 7)
        with open(os.path.join(out, "base-%s.csv" % day), newline="") as h:
            base = list(csv.DictReader(h))
        self.assertEqual({r["incomplete"] for r in base}, {"1"})

    def test_efficiency_and_the_timeline_name_the_marked_hours(self):
        self.run_repair("--apply")
        s = self.store()
        hours = s.marked_hours()
        self.assertEqual(hours, [M0 // 60])
        tw, mw = dict(H.TOKEN_WEIGHT), {"default": H.DEFAULT_MODEL_WEIGHT}
        doc = efficiency.figures(s.ledger_rows(), {}, [], tw, mw, now=self.t[0], tz=UTC, week_start=DAY0,
                                 marked=s.marked_minutes())
        day = datetime.datetime.fromtimestamp(DAY0, UTC).date().isoformat()
        self.assertEqual([d["day"] for d in doc["days"] if d.get("incomplete")], [day])
        self.assertEqual(doc["incomplete_days"], [day])


class TheFit(unittest.TestCase):
    def test_an_interval_holding_a_marked_minute_is_left_out(self):
        tw, mw = dict(H.TOKEN_WEIGHT), {"default": H.DEFAULT_MODEL_WEIGHT}
        rows, samples = [], []
        for h in range(12):                                              # a reading an hour; each hour's tokens move it
            t = DAY0 + h * 3600.0
            n = 2000000 * (1 + h % 3)
            rows.append({"minute": int(t // 60) + 30, "agent": "vault", "sub": "", "model": "Opus", "activity": "code",
                         "task": "", "input": n, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 1, "starts": 0,
                         "weighted_only": 0, "w": 0, "estimated": 1, "no_usage": 0})
        used = 0.0
        for h in range(13):
            samples.append((DAY0 + h * 3600.0, used, DAY0 + 7 * 86400))
            if h < 12:
                used += efficiency.weigh(rows[h], tw, mw) / 1e6 * 0.5
        clean = efficiency.figures(rows, {}, samples, tw, mw, now=DAY0 + 13 * 3600, tz=UTC, week_start=DAY0)["fit"]
        lost = rows[5]                                                   # the fault's hour: its row is marked, so not read
        kept = [r for r in rows if r is not lost]
        skewed = efficiency.figures(kept, {}, samples, tw, mw, now=DAY0 + 13 * 3600, tz=UTC, week_start=DAY0)["fit"]
        fixed = efficiency.figures(kept, {}, samples, tw, mw, now=DAY0 + 13 * 3600, tz=UTC, week_start=DAY0,
                                   marked=[lost["minute"]])["fit"]
        self.assertEqual((clean["n"], fixed["n"]), (12, 11))
        self.assertNotAlmostEqual(skewed["slope"], clean["slope"], places=3)
        self.assertAlmostEqual(fixed["slope"], clean["slope"], places=6)


class TheFiguresTools(unittest.TestCase):
    def test_usage_and_series_name_the_incomplete_hours(self):
        h0 = int(DAY0 // 3600) + 10
        doc = {"taken": DAY0 + 86400, "efficiency": {"agents": [], "days": [
            {"day": datetime.datetime.fromtimestamp(DAY0, UTC).date().isoformat(), "by": {"code": 5}, "incomplete": True}]},
               "snapshot": {}, "times": {"tz": "UTC"},
               "usage_hourly": {"by": ["agent"], "keys": [["vault"]], "rows": [[h0 - 1, 0, 4.0], [h0 + 2, 0, 3.0]],
                                "incomplete": [h0, h0 + 1, h0 + 5]}}
        got = figures_tools.series(doc, "usage", bucket="hour", period="48h", now=DAY0 + 86400)
        day = datetime.datetime.fromtimestamp(DAY0, UTC).date().isoformat()
        self.assertEqual(got["incomplete"], ["%sT10" % day, "%sT11" % day, "%sT15" % day])
        got = figures_tools.series(doc, "usage", bucket="day", period="2d", now=DAY0 + 86400)
        self.assertEqual(got["incomplete"], [day])
        u = figures_tools.usage(doc, "agent", now=DAY0 + 86400)
        self.assertEqual(u["incomplete_hours"], [["%sT10" % day, "%sT11" % day], ["%sT15" % day, "%sT15" % day]])
        u = figures_tools.usage(doc, "day", now=DAY0 + 86400)
        self.assertEqual([r["incomplete"] for r in u["rows"]], [True])


if __name__ == "__main__":
    unittest.main()
