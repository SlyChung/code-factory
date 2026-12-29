"""The Efficiency screen's figures (v15, K3 and K5): efficiency.figures, computed from the ledger's rows, the records
and the meter's readings, never stored.

  Headline   weighted tokens per requirement proven this week and last, overhead included; per task done beside it;
             the change; a requirement's share of the week through the fit, or why there is none
  Agents     per agent: model, tasks done, requirements proven, tokens per requirement and per task, rework share,
             mistakes per 10 tasks by kind, overhead share, a weekly series; a trade's subagents by type, summed into it
             once, each with its model and the mistakes counted to it
  Days       the share by activity per day, rework apart
  Models     a model change marked, with the weeks either side; fewer than 10 requirements on a side: not enough to judge
  Startup    weighted tokens per session start by agent, starts per day
  Residual   by week, never below 0 without saying so
  Timeline   per phase and per kit release
"""
import datetime
import unittest

from _collector_support import REPO  # noqa: F401

import efficiency as E

UTC = datetime.timezone.utc
W0 = datetime.datetime(2026, 11, 5, 5, 0, tzinfo=UTC).timestamp()    # this week's start (a Thursday 05:00 reset)
DAY, WEEK = 86400, 7 * 86400
TW = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write": 1.25}
MW = {"opus": 5, "fable": 5, "sonnet": 3, "haiku": 1, "default": 3}


def row(t, agent, activity="code", task="", sub="", model="Sonnet", i=0, o=0, cr=0, cw=0, calls=0, starts=0):
    return {"minute": int(t // 60), "agent": agent, "sub": sub, "model": model, "activity": activity, "task": task,
            "input": i, "output": o, "cache_read": cr, "cache_write": cw, "calls": calls, "starts": starts,
            "weighted_only": 0, "w": 0}


def d(t):
    return datetime.datetime.fromtimestamp(t, UTC).date().isoformat()


def records(proven=(), done=(), mistakes=()):
    return {"proven": [{"day": d(t), "task": tk, "agent": a, "n": n} for t, tk, a, n in proven],
            "tasks_done": [{"day": d(t), "task": tk, "agent": a} for t, tk, a in done],
            "mistakes": [{"kind": k, "agent": a, "sub": s, "task": tk, "t": t} for t, k, a, s, tk in mistakes],
            "rework_from": {}, "active": {}, "history": {}, "done": {}}


class Figures(unittest.TestCase):
    def setUp(self):
        now = W0 + 3 * DAY
        # this week: builders 1000 input on p1-t1-builders (Sonnet: 3000), 200 input overhead (600); its test-maker 100 output
        # (Sonnet: 1500); the vault 100 input (Opus: 500) as startup with one start
        self.rows = [row(W0 + DAY, "builders", "code", "p1-t1-builders", i=1000),
                     row(W0 + DAY + 60, "builders", "mail", "", i=200),
                     row(W0 + DAY + 120, "builders", "tests", "p1-t1-builders", sub="test-maker", o=100),
                     row(W0 + 2 * DAY, "builders", "rework", "p1-t1-builders", i=100),
                     row(W0 + DAY, "vault", "startup", "", model="Opus", i=100, starts=1),
                     # last week: builders 2000 input on p1-t50-builders (6000)
                     row(W0 - 3 * DAY, "builders", "code", "p1-t50-builders", i=2000)]
        self.rec = records(proven=[(W0 + 2 * DAY, "p1-t1-builders", "builders", 3), (W0 - 2 * DAY, "p1-t50-builders", "builders", 2)],
                           done=[(W0 + 2 * DAY, "p1-t1-builders", "builders"), (W0 - 2 * DAY, "p1-t50-builders", "builders")],
                           mistakes=[(W0 + DAY, "tests rejected", "builders", "test-maker", "p1-t1-builders"),
                                     (W0 + DAY, "run failed", "builders", "", "p1-t1-builders")])
        self.doc = E.figures(self.rows, self.rec, [], TW, MW, now=now, tz=UTC, week_start=W0)

    def test_the_headline_is_tokens_per_requirement_this_week_and_last_overhead_included(self):
        h = self.doc["headline"]
        this = 3000 + 600 + 1500 + 300 + 500             # every token of the fleet this week, overhead and startup in
        self.assertEqual((h["this"]["weighted"], h["this"]["proven"], h["this"]["per_req"]), (this, 3, this / 3))
        self.assertEqual((h["this"]["tasks"], h["this"]["per_task"]), (1, this))
        self.assertEqual((h["last"]["weighted"], h["last"]["per_req"]), (6000, 3000))
        self.assertAlmostEqual(h["change"], (this / 3) / 3000 - 1)
        self.assertIsNone(h["this"]["share"], "no fit")
        self.assertEqual(self.doc["fit"]["reason"], "too few readings to fit: 0 of the 8 needed")

    def test_a_trade_s_row_sums_its_subagents_once_and_keeps_them_apart(self):
        b = next(a for a in self.doc["agents"] if a["agent"] == "builders")
        self.assertEqual(b["weighted"], 3000 + 600 + 1500 + 300 + 6000)
        self.assertEqual((b["tasks"], b["proven"]), (2, 5))
        self.assertEqual(b["model"], "Sonnet")
        tm = next(s for s in b["subs"] if s["sub"] == "test-maker")
        self.assertEqual((tm["weighted"], tm["model"], tm["per_req"]), (1500, "Sonnet", 1500 / 5))
        self.assertEqual(tm["mistakes"], {"tests rejected": 1})
        self.assertEqual(tm["activities"], {"tests": 1500})

    def test_rework_overhead_and_mistakes_per_10_tasks(self):
        b = next(a for a in self.doc["agents"] if a["agent"] == "builders")
        self.assertAlmostEqual(b["rework_share"], 300 / b["weighted"])
        self.assertAlmostEqual(b["overhead_share"], 600 / b["weighted"])
        self.assertEqual(b["mistakes"], {"tests rejected": 1, "run failed": 1})
        self.assertEqual(b["mistakes_per_10"], 10.0, "2 mistakes in 2 tasks")

    def test_the_share_by_activity_per_day_with_rework_apart(self):
        day1 = next(x for x in self.doc["days"] if x["day"] == d(W0 + DAY))
        self.assertEqual(day1["by"], {"code": 3000, "mail": 600, "tests": 1500, "startup": 500})
        day2 = next(x for x in self.doc["days"] if x["day"] == d(W0 + 2 * DAY))
        self.assertEqual(day2["by"], {"rework": 300})

    def test_startup_per_session_start(self):
        self.assertEqual(self.doc["startup"], [{"agent": "vault", "starts": 1, "per_start": 500}])
        self.assertEqual(self.doc["starts_by_day"], [{"day": d(W0 + DAY), "n": 1}])

    def test_a_changed_weight_recomputes_every_figure(self):
        doc = E.figures(self.rows, self.rec, [], dict(TW, input=2), MW, now=W0 + 3 * DAY, tz=UTC, week_start=W0)
        self.assertEqual(doc["headline"]["last"]["weighted"], 12000)
        self.assertIn("input 2", doc["weights"])

    def test_the_approximations_are_named(self):
        text = " ".join(self.doc["approximate"])
        for needle in ("call before them", "orientation", "rework", "tests rejected", "active task", "outside the fleet"):
            self.assertIn(needle, text)


class Models(unittest.TestCase):
    def test_a_model_change_with_the_weeks_either_side(self):
        rows, proven, done = [], [], []
        for w, model, n in ((-2, "Sonnet", 12), (-1, "Sonnet", 0), (0, "Haiku", 4)):
            rows.append(row(W0 + w * WEEK + DAY, "builders", "code", "x", model=model, i=1200))
            if n:
                proven.append((W0 + w * WEEK + DAY, "x%d" % w, "builders", n))
                done.append((W0 + w * WEEK + DAY, "x%d" % w, "builders"))
        doc = E.figures(rows, records(proven, done), [], TW, MW, now=W0 + 2 * DAY, tz=UTC, week_start=W0)
        ch = doc["models"]
        self.assertEqual([(c["agent"], c["sub"], c["from"], c["to"], c["day"]) for c in ch],
                         [("builders", "", "Sonnet", "Haiku", d(W0 + DAY))])
        self.assertEqual(ch[0]["before"]["proven"], 12)
        self.assertEqual(ch[0]["after"]["proven"], 4)
        self.assertEqual(ch[0]["verdict"], "not enough to judge yet", "fewer than 10 requirements after")


class TheFleetsOwn(unittest.TestCase):
    """v15 re-review: the vault, the orchestrator and the inspector serve every task, so they are measured against the
    whole fleet's requirements (and tasks); a trade is unchanged; the vault's own chores count once."""

    def doc(self, rows, proven, done=(), mistakes=(), now=W0 + 3 * DAY):
        return E.figures(rows, records(proven, done, mistakes), [], TW, MW, now=now, tz=UTC, week_start=W0,
                         fleet=("vault", "orchestrator", "inspector"))

    def test_a_fleet_with_requirements_proven_gives_the_orchestrator_a_number(self):
        rows = [row(W0 + DAY, "orchestrator", "mail", "", model="Opus", i=600),          # 3000 weighted
                row(W0 + DAY, "builders", "code", "p1-t1-builders", i=1000),
                row(W0 + DAY, "vault", "spec", "p1-t9-builders", model="Opus", i=200)]
        doc = self.doc(rows, [(W0 + DAY, "p1-t1-builders", "builders", 4), (W0 + DAY, "p1-t9-builders", "vault", 2)],
                       [(W0 + DAY, "p1-t1-builders", "builders"), (W0 + DAY, "p1-t9-builders", "vault")])
        a = {x["agent"]: x for x in doc["agents"]}
        self.assertEqual((a["orchestrator"]["proven"], a["orchestrator"]["per_req"]), (6, 3000 / 6))
        self.assertEqual((a["orchestrator"]["tasks"], a["orchestrator"]["per_task"]), (2, 3000 / 2))
        self.assertEqual(a["vault"]["proven"], 6, "the vault's own chore counted once, with the fleet's")
        self.assertEqual(a["builders"]["proven"], 4, "a trade is unchanged")
        self.assertEqual([w["per_req"] for w in a["orchestrator"]["weeks"]], [3000 / 6])
        self.assertTrue(a["orchestrator"]["fleet"] and not a["builders"]["fleet"])
        self.assertEqual(doc["fleet_measured"], ["inspector", "orchestrator", "vault"])

    def test_a_model_change_on_the_inspector_reaches_a_verdict_on_the_fleet_s_requirements(self):
        rows, proven, done = [], [], []
        for w, model in ((-1, "Opus"), (0, "Sonnet")):
            rows.append(row(W0 + w * WEEK + DAY, "inspector", "review", "x", model=model, i=500))
            proven.append((W0 + w * WEEK + DAY, "x%d" % w, "builders", 12))
            done.append((W0 + w * WEEK + DAY, "x%d" % w, "builders"))
        ch = self.doc(rows, proven, done)["models"]
        self.assertEqual([(c["agent"], c["from"], c["to"]) for c in ch], [("inspector", "Opus", "Sonnet")])
        self.assertEqual((ch[0]["before"]["proven"], ch[0]["after"]["proven"]), (12, 12))
        self.assertIsNone(ch[0]["verdict"], "10 or more on each side: judged")


class Residual(unittest.TestCase):
    def test_the_residual_by_week_and_the_fit(self):
        # readings every hour across this week: the meter moves 0.05 points per million weighted tokens plus 0.1 an hour
        rows, samples, used = [], [(W0, 0.0, W0 + WEEK)], 0.0
        for h in range(1, 13):
            x = (h % 5 + 1) * 1e6 / 3                       # Sonnet input: x × 3 weighted
            rows.append(row(W0 + h * 3600 - 30, "builders", "code", "t", i=int(x)))
            used += 0.05 * int(x) * 3 / 1e6 + 0.1
            samples.append((W0 + h * 3600, used, W0 + WEEK))
        doc = E.figures(rows, records(), samples, TW, MW, now=W0 + 13 * 3600, tz=UTC, week_start=W0)
        self.assertAlmostEqual(doc["fit"]["slope"], 0.05, places=3)
        self.assertEqual(doc["fit"]["n"], 12)
        res = next(r for r in doc["residual"] if r["week"] == d(W0))
        self.assertAlmostEqual(res["pct"], 1.2, places=2, msg="0.1 an hour for 12 hours, outside the fleet")
        self.assertFalse(res["over"])


class Timeline(unittest.TestCase):
    def test_per_phase_and_per_kit_release(self):
        rows = [row(W0 + DAY, "builders", "code", "a", i=1000), row(W0 + 4 * DAY, "builders", "code", "b", i=2000)]
        rec = records([(W0 + DAY, "a", "builders", 1), (W0 + 4 * DAY, "b", "builders", 2)])
        goals = [{"id": "p1-clock1", "phase": "1", "started": d(W0), "accomplished": d(W0 + 2 * DAY)},
                 {"id": "p1-clock2", "phase": None, "started": d(W0 + 3 * DAY), "accomplished": None}]
        ups = [{"d": d(W0 - DAY), "short": "v14"}, {"d": d(W0 + 3 * DAY), "short": "v14.2"}]
        doc = E.figures(rows, rec, [], TW, MW, now=W0 + 5 * DAY, tz=UTC, week_start=W0, goals=goals, upgrades=ups)
        self.assertEqual([(p["goal"], p["per_req"]) for p in doc["phases"]], [("p1-clock1", 3000), ("p1-clock2", 3000)])
        self.assertEqual([(r["release"], r["per_req"]) for r in doc["releases"]], [("v14", 3000), ("v14.2", 3000)])

    def test_design_gaps_per_requirement_phase_by_phase(self):
        # v17.1 (K1): each phase carries its goal's design score from the Roadmap card, so the next compares against it
        goals = [{"id": "p1-clock1", "phase": "1", "started": d(W0), "accomplished": d(W0 + 2 * DAY), "req_total": 11,
                  "design": {"build": 3, "review": 2, "per_req": 0.27, "frozen": True, "backfilled": 1}},
                 {"id": "p1-clock2", "phase": "2", "started": d(W0 + 3 * DAY), "accomplished": None, "req_total": None,
                  "design": None}]
        doc = E.figures([], records([]), [], TW, MW, now=W0 + 5 * DAY, tz=UTC, week_start=W0, goals=goals)
        self.assertEqual([(p["goal"], p["gaps_build"], p["gaps_review"], p["gaps_per_req"], p["requirements"],
                           p["frozen"], p["backfilled"]) for p in doc["phases"]],
                         [("p1-clock1", 3, 2, 0.27, 11, True, 1), ("p1-clock2", None, None, None, None, False, 0)])

    def test_the_roadmap_s_goals_as_efficiency_reads_them(self):
        import efficiency_source as ES
        doc = {"goals": [{"id": "p1-clock1", "phase": "1", "title": "The clock ticks", "started": "2026-09-01",
                          "accomplished": "2026-09-28", "req_total": 11, "progress": {}, "coverage": [],
                          "design": {"build": 3, "review": 2, "per_req": 0.27, "kinds": [["silent", 3]]}}]}
        self.assertEqual(ES.goals_from_roadmap(doc), [{
            "id": "p1-clock1", "phase": "1", "title": "The clock ticks", "started": "2026-09-01",
            "accomplished": "2026-09-28", "req_total": 11,
            "design": {"build": 3, "review": 2, "per_req": 0.27, "kinds": [["silent", 3]]}}])


if __name__ == "__main__":
    unittest.main()
