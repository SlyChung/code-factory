"""v18.7 (K3): the factory's figures as small tools (factory_mcp/figures_tools.py), each against the dashboard's own
sample documents (monitor/samples, monitor/tools/serve_sample.py), so each answer is held equal to what the dashboard
shows for the same sample. At most 50 rows and 4 KB an answer, cut with the filter that narrows it; when the figures
were taken; the monitor down; counts, names and times only.

    python3 -m unittest discover -s tests -p 'test_factory_mcp_figures.py'
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MON = os.path.join(REPO, "monitor")
sys.path[:0] = [os.path.join(REPO, "factory_mcp"), os.path.join(MON, "tools"), os.path.join(MON, "collector")]


def sample_figures():
    """The figures file the collector would write for the dashboard's sample, through figures.gather's own strip."""
    import figures
    import serve_sample as S
    snap = S.load_sample()
    snap["mail_edges"] = S.sample_mail_edges(snap["now"])
    with open(os.path.join(MON, "samples", "fleet-monitor-board", "sample-board.json")) as h:
        board = json.load(h)
    eff = S.sample_efficiency(snap).doc({})
    eff = eff[1] if isinstance(eff, tuple) else eff
    health = S.load_health()
    health = health[1] if isinstance(health, tuple) else health
    health = health if isinstance(health, dict) else json.loads(health)
    return figures.strip({"taken": time.time(), "snapshot": snap, "health": health, "efficiency": eff, "board": board,
                          "roadmap": None, "design": None, "routes": None,
                          "times": {"spans": [{"kind": "letter to first read", "count": 3, "median": 1.5, "p90": 4.0,
                                               "oldest_open": None}],
                                    "tasks": {"p1-t2-builders": {"span": 30.0, "hours": {"with the trade": 20.0}, "done": True}}}})


class FiguresTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import figures_tools
        cls.F = figures_tools
        cls.doc = sample_figures()

    def call(self, name, **filters):
        return self.F.TOOLS[name](self.doc, **filters)

    def test_every_answer_says_when_and_is_small(self):
        for name in self.F.TOOLS:
            with self.subTest(tool=name):
                got = self.call(name)
                self.assertIn("taken", got)
                if name == "series":            # columns, not rows: its own caps (the review of #40, item 2)
                    self.assertLessEqual(len(json.dumps(got, separators=(",", ":"))), self.F.SERIES_BYTES)
                    continue
                self.assertLessEqual(len(got["rows"]), self.F.MAX_ROWS)
                self.assertLessEqual(len(json.dumps(got, separators=(",", ":"))), self.F.MAX_BYTES + 200)
                self.assertNotIn("monitor", got, "fresh figures: the monitor is up")

    def test_status_is_under_2_kb_and_names_who_is_up(self):
        got = self.call("status")
        self.assertLess(len(json.dumps(got, separators=(",", ":"))), 2048)
        snap = self.doc["snapshot"]
        want = sorted(a["id"] for a in snap["agents"] if a["state"] != "offline" and a["kind"] in ("core", "trade"))
        self.assertEqual(got["up"], want)
        self.assertEqual(got["gate"]["used_pct"], snap["usage"]["used_pct"])
        self.assertEqual(got["waiting_on_owner"]["requests"], self.doc["board"]["queue_counts"]["waiting"])
        self.assertTrue(self.F.DESCRIPTIONS["status"].startswith("Call this first"))

    def test_agents_equal_the_dashboard_s(self):
        got = self.call("agents")
        self.assertEqual([(r["agent"], r["state"], r["context_pct"]) for r in got["rows"]],
                         [(a["id"], a["state"], a.get("context_pct")) for a in self.doc["snapshot"]["agents"]])
        one = self.call("agents", agent=self.doc["snapshot"]["agents"][0]["id"])
        self.assertEqual(len(one["rows"]), 1)

    def test_usage_and_efficiency_equal_the_efficiency_screen_s(self):
        eff = self.doc["efficiency"]
        got = self.call("usage", group_by="agent")
        self.assertEqual([(r["agent"], r["weighted"]) for r in got["rows"]], [(a["agent"], a["weighted"]) for a in eff["agents"]])
        self.assertEqual(got["week"]["used_pct"], self.doc["snapshot"]["usage"]["used_pct"])
        for group in ("day", "model", "activity", "release", "phase"):
            with self.subTest(group=group):
                self.assertTrue(self.call("usage", group_by=group)["rows"])
        got = self.call("efficiency", group_by="release")
        self.assertEqual([r["release"] for r in got["rows"]], [r["release"] for r in reversed(eff["releases"])])
        self.assertEqual([r["per_task"] for r in self.call("efficiency")["rows"]], [a["per_task"] for a in eff["agents"]])
        with self.assertRaises(ValueError):
            self.call("usage", group_by="colour")

    def test_mail_flow_equals_the_mail_graph(self):
        got = self.call("mail_flow")
        edges = self.doc["snapshot"]["mail_edges"]
        self.assertEqual(sorted((r["from"], r["to"], r["count"]) for r in got["rows"]),
                         sorted((e["from"], e["to"], e["count"]) for e in edges))
        self.assertEqual(got["replies_owed"], sum(e["owed"] for e in edges))

    def test_tasks_and_runs_equal_the_board_s(self):
        board = self.doc["board"]
        got = self.call("tasks")
        self.assertEqual(sum(got["by_state"].values()), len(board["tasks"]))
        done = self.call("tasks", state="done")
        self.assertTrue(all(r["state"] == "done" for r in done["rows"]))
        runs = self.call("runs")
        self.assertEqual(runs["by_state"].get("waiting", 0), len(board["queue"]))
        self.assertNotIn("purpose", json.dumps(runs))

    def test_orders_from_the_board_s_tasks(self):
        doc = dict(self.doc, board=dict(self.doc["board"], tasks=[{"id": "p1-t2-builders", "orders": [
            {"number": "wo%d" % n, "stage": "tests out", "trade": "builders", "waits_on": "builders"} for n in (1, 2)]}]))
        got = self.F.orders(doc)
        self.assertEqual(got["by_stage"], {"tests out": 2})
        self.assertEqual([r["order"] for r in got["rows"]], ["wo1", "wo2"])
        self.assertEqual(self.F.orders(doc, trade="readers")["rows"], [])

    def test_times(self):
        got = self.call("times")
        self.assertEqual(got["rows"][0]["kind"], "letter to first read")
        self.assertEqual(self.call("times", task="p1-t2-builders")["rows"][0]["span"], 30.0)

    # ------------------------------------------------------------------ the review of #40, item 2 (K3.1)
    def test_usage_by_worker_sums_to_usage_by_agent(self):
        doc = dict(self.doc, efficiency=dict(self.doc["efficiency"], agents=[
            {"agent": "builders", "weighted": 100.0, "subs": [{"sub": "reader", "weighted": 30.0},
                                                             {"sub": "writer", "weighted": 50.0}]},
            {"agent": "keeper", "weighted": 40.0, "subs": []}]))
        got = self.F.usage(doc, group_by="worker")
        rows = {(r["agent"], r["worker"]): r["weighted"] for r in got["rows"]}
        self.assertEqual(rows, {("builders", "reader"): 30.0, ("builders", "writer"): 50.0,
                                ("builders", None): 20.0, ("keeper", None): 40.0})
        by_agent = self.F.usage(doc, group_by="agent")["rows"]
        self.assertEqual(sum(rows.values()), sum(r["weighted"] for r in by_agent))

    def test_times_by_agent_or_goal(self):
        spans = [{"kind": "letter to first read", "count": 3, "median": 1.5}]
        groups = {"agent": [{"kind": "letter to first read", "agent": "builders", "count": 2, "median": 1.0},
                            {"kind": "letter to first read", "agent": "keeper", "count": 1, "median": 4.0}],
                  "goal": [{"kind": "order in issued", "goal": "p1-clock1", "count": 1, "median": 2.0}]}
        doc = dict(self.doc, times={"spans": spans, "groups": groups, "tasks": {}})
        got = self.F.times(doc, group_by="agent", kind="letter to first read")
        self.assertEqual([r["agent"] for r in got["rows"]], ["builders", "keeper"])
        self.assertEqual(self.F.times(doc, group_by="goal")["rows"][0]["goal"], "p1-clock1")
        with self.assertRaises(ValueError):
            self.F.times(doc, group_by="weather")

    def test_the_times_description_says_only_what_it_answers(self):
        text = self.F.DESCRIPTIONS["times"]
        self.assertNotIn("tag to tag", text)
        for kind in ("a letter to its reply", "agent", "goal"):
            self.assertIn(kind, " ".join(text.split()))

    # ------------------------------------------------------------------ the review of #40, item 2 (K3.2)
    def series_doc(self, taken, usage_rows=None, letters_rows=None, runs_rows=None, keys=None):
        H = 3600
        return dict(self.doc, taken=taken, usage_hourly={"by": ["agent", "worker", "model", "activity"],
                                                         "keys": keys or [["builders", None, "m", "code"],
                                                                          ["keeper", None, "m", "mail"]],
                                                         "rows": usage_rows or []},
                    times={"tz": "Europe/Paris", "series_days": 92,
                           "spans": [{"kind": "request to its run", "count": sum(r[2] for r in runs_rows or []),
                                      "open": 0}],
                           "hourly": {"letters": {"by": ["sender", "mailbox"], "keys": [["keeper", "builders"]],
                                                  "rows": letters_rows or []},
                                      "runs": {"by": ["agent", "goal"], "keys": [["builders", "p1-clock1"]],
                                               "rows": runs_rows or []}}})

    def test_series_by_day_in_the_factory_s_zone(self):
        import datetime
        taken = datetime.datetime(2026, 11, 22, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
        late = int(datetime.datetime(2026, 11, 20, 23, 30, tzinfo=datetime.timezone.utc).timestamp() // 3600)
        doc = self.series_doc(taken, letters_rows=[[late, 0, 2], [late - 12, 0, 1]])
        got = self.F.series(doc, "letters", bucket="day", period="3d", now=taken)
        self.assertEqual(got["t"], ["2026-11-19", "2026-11-20", "2026-11-21", "2026-11-22"])
        self.assertEqual(got["total"], [0, 1, 2, 0], "23:30 UTC is the next day in Paris")
        self.assertEqual((got["unit"], got["tz"]), ("count", "Europe/Paris"))
        week = self.F.series(doc, "letters", bucket="week", period="2w", now=taken)
        self.assertEqual(week["t"][-1], "2026-11-16", "a week is named by its Monday")

    def test_a_series_sums_to_the_plain_figure(self):
        import datetime
        taken = datetime.datetime(2026, 11, 22, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
        h = int(taken // 3600)
        doc = self.series_doc(taken, usage_rows=[[h - 30, 0, 5.5], [h - 2, 0, 4.5], [h - 50, 1, 3.0]],
                              runs_rows=[[h - 5, 0, 1], [h - 70, 0, 2]])
        doc["efficiency"] = dict(doc["efficiency"], agents=[{"agent": "builders", "weighted": 10.0},
                                                             {"agent": "keeper", "weighted": 3.0}])
        got = self.F.series(doc, "usage", bucket="day", period="13w", by="agent", now=taken)
        plain = {r["agent"]: r["weighted"] for r in self.F.usage(doc, group_by="agent")["rows"]}
        self.assertEqual({k: sum(v) for k, v in got["columns"].items()}, plain)
        self.assertEqual(sum(got["total"]), sum(plain.values()))
        runs = self.F.series(doc, "runs", bucket="week", period="13w", now=taken)
        self.assertEqual(sum(runs["total"]), self.F.times(doc, kind="request to its run")["rows"][0]["count"])

    def test_series_caps(self):
        import datetime
        taken = datetime.datetime(2026, 11, 22, 12, 0, tzinfo=datetime.timezone.utc).timestamp()
        h = int(taken // 3600)
        with self.assertRaises(ValueError) as got:
            self.F.series(self.series_doc(taken), "usage", bucket="hour", period="30d", now=taken)
        self.assertIn("400", str(got.exception))
        keys = [["agent%02d" % i, None, "m", "code"] for i in range(40)]
        rows = [[h - d * 24, i, 1.0 + i] for i in range(40) for d in range(60)]
        doc = self.series_doc(taken, usage_rows=rows, keys=keys)
        got = self.F.series(doc, "usage", bucket="day", period="60d", by="agent", now=taken)
        points = len(got["t"]) * (1 + len(got["columns"]))
        self.assertLessEqual(points, self.F.MAX_POINTS)
        self.assertLessEqual(len(json.dumps(got, separators=(",", ":"))), self.F.SERIES_BYTES)
        self.assertIn("other", got["columns"])
        self.assertEqual(got["cut"]["of"], 40)
        self.assertAlmostEqual(sum(sum(v) for v in got["columns"].values()), sum(got["total"]), places=3)
        self.assertAlmostEqual(sum(got["total"]), sum(r[2] for r in rows), places=3)

    def test_series_refusals(self):
        doc = self.series_doc(time.time())
        for kwargs in ({"figure": "weather"}, {"figure": "usage", "bucket": "minute"},
                       {"figure": "usage", "by": "colour"}, {"figure": "usage", "period": "a while"}):
            with self.subTest(**kwargs):
                with self.assertRaises(ValueError):
                    self.F.series(doc, **kwargs)
        self.assertIn("series", self.F.TOOLS)
        self.assertIn("series", self.F.DESCRIPTIONS)

    def test_carried_figures_say_when_they_were_taken(self):
        """The review of #40, item 9: a slow source is taken less often; an answer from it says when."""
        taken = time.time()
        doc = dict(self.doc, taken=taken, as_of={"efficiency": taken - 120, "snapshot": taken})
        got = self.F.usage(doc)
        self.assertEqual(got["as_of"], self.F._iso(taken - 120))
        self.assertNotIn("as_of", self.F.mail_flow(doc), "fresh figures say nothing more")

    def test_the_cap_and_the_cut(self):
        doc = dict(self.doc, snapshot=dict(self.doc["snapshot"], agents=[
            {"id": "agent%03d" % i, "kind": "trade", "state": "idle", "model": "m", "context_pct": 1} for i in range(80)]))
        got = self.F.agents(doc)
        self.assertLess(len(got["rows"]), 80)
        self.assertEqual(got["cut"]["of"], 80)
        self.assertEqual(got["cut"]["shown"], len(got["rows"]))
        self.assertIn("agent=", got["cut"]["narrow"])
        self.assertLessEqual(len(json.dumps(got, separators=(",", ":"))), self.F.MAX_BYTES)

    def test_no_body_no_command_no_device(self):
        text = json.dumps([self.call(n) for n in self.F.TOOLS])
        for word in ("body_md", "block", "devices", "pairing", "purpose"):
            self.assertNotIn(word, text)


class MonitorDown(unittest.TestCase):
    def setUp(self):
        import figures_tools
        self.F = figures_tools
        self.tmp = tempfile.mkdtemp(prefix="figures-tools-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.path = os.path.join(self.tmp, "figures.json")

    def test_no_figures(self):
        got = self.F.answer_from(self.path, "status")
        self.assertIn("down", got["monitor"])
        self.assertEqual(got["rows"], [])

    def test_old_figures_say_when_they_were_taken(self):
        doc = sample_figures()
        doc["taken"] = time.time() - 3600
        with open(self.path, "w") as h:
            json.dump(doc, h)
        got = self.F.answer_from(self.path, "agents")
        self.assertIn("down", got["monitor"])
        self.assertIn(got["taken"], got["monitor"])
        self.assertTrue(got["rows"], "the last figures are still answered")


class Served(unittest.TestCase):
    def test_the_server_serves_the_ten_with_these_descriptions(self):
        with open(os.path.join(REPO, "factory_mcp", "server.py")) as h:
            src = h.read()
        for name in ("status", "usage", "efficiency", "agents", "mail_flow", "tasks", "orders", "runs", "times",
                     "series"):
            with self.subTest(tool=name):
                self.assertIn('@_described("%s")' % name, src)

    def test_descriptions_name_no_project(self):
        import figures_tools
        text = " ".join(figures_tools.DESCRIPTIONS.values())
        import denylist                  # the kit's own deny-list: committed shapes, the local file, CI's secret
        for pat in denylist.patterns():
            self.assertIsNone(pat.search(text), pat.pattern)


if __name__ == "__main__":
    unittest.main()
