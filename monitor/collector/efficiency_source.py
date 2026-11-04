"""The Efficiency screen's source (v15, K5): GET /api/efficiency, and the ledger's task and rework (K3, K4).

It re-reads what the factory records (efficiency_records.read: the board's history, conformance, letters' header lines,
run verdicts, the repositories' logs) at most every CACHE_SECONDS, and gives the history store two hooks so every ledger
row is written with what it was spent on:

  task_of(agent, sub, t)      the agent's active task at t (a subagent's is its parent's), or None: overhead
  activity_of(..., activity)  `rework` for tokens on a task after its first rework event; rework replaces the activity,
                              never adds to it, so no token is counted twice

The document is efficiency.figures over the ledger, the records and the meter's readings, with the weights the history
uses (monitor.token_weights and monitor.model_weights). It holds counts, names, IDs and times only.
"""
import datetime
import threading
import time
from urllib.parse import parse_qs

import efficiency
import efficiency_records
import history_store

CACHE_SECONDS = 60.0


class EfficiencySource:
    def __init__(self, vault, mail, runs, roster, owner, crew, kit, tz, store, clock=time.time, week_start=None,
                 goals=None, upgrades=None, trials=None):
        """roster: {stem: type}; crew: {repository: trade}; week_start(): this week's start (the meter's), or None;
        goals() and upgrades(): the Roadmap's goals and Health's upgrades, for the timeline; trials(): K6's."""
        self.args = dict(vault=vault, mail=mail, runs=runs, roster=roster, owner=owner, crew=crew, kit=kit, tz=tz)
        self.tz, self.store, self.clock = tz, store, clock
        self.week_start = week_start or (lambda: None)
        self.goals, self.upgrades, self.trials = goals or (lambda: []), upgrades or (lambda: []), trials or (lambda: [])
        self.records = {"active": {}, "rework_from": {}, "proven": [], "tasks_done": [], "mistakes": [], "history": {},
                        "done": {}}
        self.read_at = None
        self.lock = threading.Lock()
        if store is not None:
            store.task_of = self.task_of
            store.activity_of = self.activity_of

    def poll(self):
        """Re-read the records when they are older than CACHE_SECONDS."""
        now = self.clock()
        if self.read_at is not None and now - self.read_at < CACHE_SECONDS:
            return
        rec = efficiency_records.read(**self.args)
        with self.lock:
            self.records, self.read_at = rec, now

    def task_of(self, agent, sub, t):
        return efficiency_records.task_at(self.records.get("active", {}), agent, t)

    def activity_of(self, agent, sub, task, t, activity):
        start = self.records.get("rework_from", {}).get(task) if task else None
        return "rework" if start is not None and t >= start else activity

    def doc(self, query):
        """GET /api/efficiency?from=YYYY-MM-DD&to=YYYY-MM-DD -> (status, body)."""
        if self.store is None:
            return 503, {"error": "history is off"}
        q = parse_qs(query or "")
        try:
            frm = self._day(q.get("from", [None])[0])
            to = self._day(q.get("to", [None])[0])
        except ValueError:
            return 400, {"error": "from and to are YYYY-MM-DD"}
        if to is not None:
            to += 86400.0
        self.poll()
        now = self.clock()
        ws = self.week_start()
        tw = dict(history_store.TOKEN_WEIGHT)
        mw = {k.lower(): v for k, v in history_store.MODEL_WEIGHT.items()}
        mw["default"] = history_store.DEFAULT_MODEL_WEIGHT
        doc = efficiency.figures(self.store.ledger_rows(), self.records, self.store.meter_samples(), tw, mw, now=now,
                                 tz=self.tz, week_start=ws if ws is not None else now - 7 * 86400.0, frm=frm, to=to,
                                 goals=self.goals(), upgrades=self.upgrades(), trials=self.trials())
        doc["from"] = None if frm is None else datetime.datetime.fromtimestamp(frm, self.tz).date().isoformat()
        doc["to"] = None if to is None else datetime.datetime.fromtimestamp(to - 1, self.tz).date().isoformat()
        return 200, doc

    def _day(self, s):
        if s is None:
            return None
        d = datetime.date.fromisoformat(s)
        return datetime.datetime(d.year, d.month, d.day, tzinfo=self.tz).timestamp()
