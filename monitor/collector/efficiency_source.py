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
import glob
import json
import os
import threading
import time
from urllib.parse import parse_qs

import base_export
import base_measures
import efficiency
import efficiency_records
import history_store
import kept

LATE_DAYS = 31               # v21.7: the most days the watcher's first turn after a stop has written again
CACHE_SECONDS = 60.0
STUCK_SECONDS = 600.0    # v21.9: a pass under way for longer is said to be stuck, on Health
OLD_SECONDS = 180.0      # v21.9: records older than this make no new figures once a read has failed or a pass is stuck
KEPT_SECONDS = 30.0      # v21 (K8): a range's document is served this long before it is built again
KEPT_RANGES = 16         # ranges kept at once; the oldest asked goes first
FLEET_TYPES = ("vault", "planner", "inspector")   # serve every task: measured against the fleet's requirements


def goals_from_roadmap(doc):
    """The Roadmap's goals as Efficiency reads them: the timeline's fields, the requirement count and (v17.1, K1) the
    card's design score."""
    keys = ("id", "phase", "title", "started", "accomplished", "req_total", "design")
    return [{k: g.get(k) for k in keys} for g in (doc.get("goals") or [])]


class EfficiencySource:
    def __init__(self, vault, mail, runs, roster, owner, crew, kit, tz, store, clock=time.time, week_start=None,
                 goals=None, upgrades=None, trials=None, export_dir=None, capacity=None, wait=None, checks=None,
                 merged=None, rulings=None, names=None):
        """roster: {stem: type}; crew: {repository: room}; names: {repository: its space}; week_start(): this week's start (the meter's), or None;
        goals() and upgrades(): the Roadmap's goals and Health's upgrades, for the timeline; trials(): K6's."""
        self.args = dict(vault=vault, mail=mail, runs=runs, roster=roster, owner=owner, crew=crew, kit=kit, tz=tz, names=names)
        self.tz, self.store, self.clock = tz, store, clock
        self.week_start = week_start or (lambda: None)
        self.goals, self.upgrades, self.trials = goals or (lambda: []), upgrades or (lambda: []), trials or (lambda: [])
        self.records = {"active": {}, "rework_from": {}, "proven": [], "tasks_done": [], "mistakes": [], "history": {},
                        "done": {}}
        self.read_at = None
        self.export_dir = export_dir     # K8: <tools_dir>/monitor/export, or None: no CSV
        self.capacity = capacity         # v21 (K5): the watcher's capacity record, exported beside the ledger
        self.merged = merged             # v2.0.0 (part 3, K4): the merges' record (bin/merging.py), or None
        self.rulings = rulings           # v22.2 (K5): the inspections' record (bin/inspections.py), or None
        self.checks = checks or (lambda: [])   # v21.6 (K2): the usage checks on record (bin/usagecheck.py)
        self.turned_day = None           # v21.7: the day of the watcher's newest turn seen here
        self.lock = threading.Lock()
        self.reading = threading.Lock()  # v21.9: held for one whole pass, so there is never a second beside it
        self.ended, self.failed = 0, None    # v21.9: the passes ended, and what the last one failed with, or None
        self.began, self.unread = None, False    # v21.9: when the pass under way began, or None; the last read failed
        self.wait, self._kept = wait, {}    # v21 (K8): {(from, to): kept.Kept} when wait is set
        self._changes, self._changes_lock = None, threading.Lock()   # v21 (repair p4): (read_at, changes)
        self.costs = None
        if store is not None:
            store.task_of = self.task_of
            store.activity_of = self.activity_of
            if vault and hasattr(store, "track_orders"):        # v19.2 (A5): each token under the order picked now
                import factory_site
                import order_costs
                self.costs = order_costs.OrderCosts(vault, types=getattr(factory_site.SITE, "types", {}))
                store.track_orders(self.costs.order_of)

    def poll(self, serve=False):
        """Re-read the records when they are older than CACHE_SECONDS. v21.9: one pass at a time. The board's loop and
        every Roadmap and Efficiency request ask for it, and before it each began a whole pass of its own beside the
        others. One that finds a pass under way makes none.

        The board's loop never waits for another's pass. It is told that the last one failed until one has worked, whoever
        made it: Health reads a quiet poll as one that worked. A request (serve) goes on with the records there are; only
        while there are none yet does it wait for the first. A pass that never ends is not replaced (another would wait on
        the same disk): Health names it, and `factory monitor restart` ends it."""
        if not self._old():
            return self._no_pass(serve)
        ended = self.ended
        if not self.reading.acquire(timeout=self._patience(serve)):
            return self._no_pass(serve)
        try:
            if self.ended != ended:                # one ended while this one waited, however long it took
                return self._no_pass(serve)
            now = self.began = self.clock()
            try:
                try:
                    rec = efficiency_records.read(**self.args)
                except Exception:
                    self.unread = True
                    raise
                with self.lock:
                    self.records, self.read_at, self.unread = rec, now, False
                if self.store is not None:
                    self.record_base(rec, now)
                self.failed = None
            except Exception as problem:
                self.failed = problem
                if not serve or self.read_at is None:
                    raise
            finally:
                self.ended, self.began = self.ended + 1, None
        finally:
            self.reading.release()

    def _patience(self, serve):
        """How long a poll waits for a pass under way: only a request does, with no records yet, until it is stuck."""
        if not serve or self.read_at is not None:
            return 0
        began = self.began
        return STUCK_SECONDS if began is None else min(STUCK_SECONDS, max(0, began + STUCK_SECONDS - self.clock()))

    def _no_pass(self, serve):
        """What a poll that made no pass of its own ends with: nothing, or why there may be no fresh records."""
        if serve and self.read_at is not None:
            return
        if self.failed is not None:
            raise self._failure()
        if serve:
            raise TimeoutError("the first pass has not ended")

    def _failure(self):
        """What the last pass failed with, to be raised again: without its traceback, which would grow by a request's
        frames, and hold what is in them, each time it is raised."""
        return (self.failed or RuntimeError("the records could not be read")).with_traceback(None)

    def _no_longer_read(self):
        """Raises when the records are older than OLD_SECONDS because the last read failed or a pass is stuck: today's
        tokens against an old day's tasks and requirements make figures that are wrong. The Efficiency screen then has its
        last document with its age (kept.py), the Roadmap no estimates. A pass that is only slow stops neither."""
        if self.clock() - self.read_at > OLD_SECONDS:
            if self.unread:
                raise self._failure()
            if self.stuck() is not None:
                raise TimeoutError("a pass has not ended")

    def first_under_way(self):
        """Whether there are no records yet and a pass is reading them; no longer once it is stuck."""
        return self.read_at is None and self.reading.locked() and self.stuck() is None

    def stuck(self):
        """When the pass under way began, once it has run for STUCK_SECONDS; else None. Asked by Health's own reading of
        what fails (collector.failing_sources), as the board's loop may be the one that is in it."""
        began = self.began
        return began if began is not None and self.clock() - began >= STUCK_SECONDS else None

    def _old(self):
        return self.read_at is None or self.clock() - self.read_at >= CACHE_SECONDS

    def record_base(self, rec, now):
        """K8: the day's base measures (the records, the ledger's session starts, the meter, and what keeping it all
        costs) into base_days, and the day's CSV of base_days and the ledger into the export folder."""
        today = datetime.datetime.fromtimestamp(now, self.tz).date().isoformat()
        try:
            ups = self.upgrades() or []
        except Exception:
            ups = []
        try:                                 # v21.6 (K2): what each usage check cost, before the day is written
            self.store.add_checks("usage-check", self.checks())
        except Exception:
            pass
        days = base_measures.days(rec, self.tz, ledger_rows=self.store.ledger_rows(now - 2 * 86400.0, None),
                                  samples=self.store.meter_samples(), upgrades=ups, today=today, halts=self.halts(now))
        size = self.store.size()
        mine = days.setdefault(today, {})
        mine["store.ledger_rows"] = size["ledger_rows"]
        if size["bytes"] is not None:
            mine["store.bytes"] = size["bytes"]
        self.store.record_base(days, today)
        if self.costs is not None:              # v19.2 (A5): the order rows, from the board's log, before the export
            try:
                self.store.refresh_orders(self.costs.info())
            except Exception:
                pass
        if self.export_dir:
            self.export(now)

    def export(self, now):
        """The day's files. v21.7: and, once the watcher has turned in a new day, the floor's files again for each day
        since its turn before: it writes a day's last events at its first turn after them, a night's halt later or more."""
        late, turned = self.days_ended()
        if all([self.write(day, floor=True) for day in late]):       # else all of them again, at the next export
            self.turned_day = turned
        self.write(datetime.datetime.fromtimestamp(now, self.tz).date())

    def write(self, day, floor=False):
        """The day's files; whether they could be written."""
        try:
            base_export.write_csv(self.store, self.export_dir, day.isoformat(), self.tz, capacity=self.capacity, floor=floor)
            return True
        except OSError:
            return False

    def days_ended(self):
        """(the days whose files are to be written again, the day of the watcher's newest turn): from its turn last seen
        here to its newest one, that one's day left out; at the monitor's start
        from the last day the watcher turned in before it, or the last one this monitor wrote when that is earlier."""
        try:
            with open(os.path.join(os.path.dirname(self.capacity), "place-log.json"), encoding="utf-8") as h:
                log = json.load(h)
            open(self.capacity, "rb").close()     # moved aside, or not to be read: no day is written again from nothing
            for name in ("place-events.jsonl", "subagents.jsonl"):      # v2.0.0: none there says no halt, and no subagent yet
                path = os.path.join(os.path.dirname(self.capacity), name)
                if os.path.lexists(path):
                    open(path, "rb").close()
            day, before = (datetime.datetime.fromtimestamp(t, self.tz).date() for t in
                           (log["t"], log.get("day_before") or log["t"] - 86400))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return [], self.turned_day            # no watcher's record of the places: nothing comes late
        was = self.turned_day or min([before] + self.last_written())
        return [day - datetime.timedelta(days=n) for n in range(min((day - was).days, LATE_DAYS), 0, -1)], day

    def last_written(self):
        """[the newest day with a capacity file, before today's own are written], or []."""
        days = []
        for path in glob.glob(os.path.join(glob.escape(self.export_dir), "capacity-*.csv")):
            try:
                days.append(datetime.date.fromisoformat(os.path.basename(path)[9:-4]))
            except ValueError:
                pass
        return [max(days)] if days else []

    def task_of(self, agent, sub, t):
        return efficiency_records.task_at(self.records.get("active", {}), agent, t)

    def activity_of(self, agent, sub, task, t, activity):
        start = self.records.get("rework_from", {}).get(task) if task else None
        return "rework" if start is not None and t >= start else activity

    def doc(self, query):
        """GET /api/efficiency?from=YYYY-MM-DD&to=YYYY-MM-DD -> (status, body). v21 (K8): with self.wait set (the
        collector's), each range's document is kept KEPT_SECONDS and built on a thread of its own, so a request waits
        for the whole ledger's figures at most self.wait seconds and is otherwise given the last ones with their age."""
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
        if self.wait is None:
            return self._doc(frm, to)
        with self.lock:
            k = self._kept.get((frm, to))
            if k is None:
                if len(self._kept) >= KEPT_RANGES:
                    self._kept.pop(next(iter(self._kept)))
                k = self._kept[(frm, to)] = kept.Kept(lambda: self._doc(frm, to), KEPT_SECONDS, wait=self.wait,
                                                      clock=self.clock, name="efficiency")
        got, info = k.get()
        if got is None:
            return kept.pending(info, "the ledger", self.clock)
        code, doc = got
        if code == 200 and doc.get("read_at") is not None and self.clock() - doc["read_at"] > OLD_SECONDS:
            info = dict(info, as_of=doc["read_at"], age=self.clock() - doc["read_at"])      # v21.9: as old as its records
        if code == 200 and info["age"] is not None and info["age"] > KEPT_SECONDS:
            doc = kept.stamp(doc, info, self.clock)
        return code, doc

    def _doc(self, frm, to):
        self.poll(serve=True)
        self._no_longer_read()
        now, read_at = self.clock(), self.read_at
        ws = self.week_start()
        tw = dict(history_store.TOKEN_WEIGHT)
        mw = {k.lower(): v for k, v in history_store.MODEL_WEIGHT.items()}
        mw["default"] = history_store.DEFAULT_MODEL_WEIGHT
        doc = efficiency.figures(self.store.ledger_rows(), self.records, self.store.meter_samples(), tw, mw, now=now,
                                 tz=self.tz, week_start=ws if ws is not None else now - 7 * 86400.0, frm=frm, to=to,
                                 goals=self.goals(), upgrades=self.upgrades(), trials=self.trials(),
                                 fleet=[s for s, kind in (self.args["roster"] or {}).items() if kind in FLEET_TYPES],
                                 turns=self.store.turns() if hasattr(self.store, "turns") else [],
                                 marked=self.marked(), halts=self.halts(now))
        doc["vault_work"] = self.vault_work(tw, mw, frm, to)         # v18.3 (K4)
        doc["orders"] = self.store.order_rows() if hasattr(self.store, "order_rows") else []   # v19.4 (K6)
        doc["inspections"] = self.inspections(frm, to)                # v22.2 (K5)
        doc["merges"] = self.merges(now, frm, to)                    # v2.0.0 (part 3, K4)
        doc["timeline"] = self.timeline()
        doc["read_at"] = read_at                                     # v21.9: when its records were read (epoch seconds)
        self.add_compactions(doc, frm, to)
        doc["weights_rows"] = self.mark_fitted(doc.get("fit") or {})
        doc["from"] = None if frm is None else datetime.datetime.fromtimestamp(frm, self.tz).date().isoformat()
        doc["to"] = None if to is None else datetime.datetime.fromtimestamp(to - 1, self.tz).date().isoformat()
        return 200, doc

    def merges(self, now, frm, to):
        """v2.0.0 (part 3, K4): what was merged, sent back, and how long each space stood full (merge_figures)."""
        import merge_figures
        return merge_figures.figures(merge_figures.read(self.merged) if self.merged else [], now, self.halts(now), frm, to)

    def inspections(self, frm, to):
        """v22.2 (K5): the rulings by day, light beside strict (inspection_figures)."""
        import inspection_figures
        inspectors = {s for s, kind in (self.args["roster"] or {}).items() if kind == "inspector"}
        runs = self.store.about_runs(inspectors) if hasattr(self.store, "about_runs") else []
        return inspection_figures.figures(inspection_figures.read(self.rulings) if self.rulings else [], runs, self.tz,
                                          frm, to)

    @staticmethod
    def halts(now):
        """V20 (H5): the owner's halted spans (halt_source.spans), the open one to now; [] when never halted."""
        import factory_site
        import halt_source
        try:
            return halt_source.spans(getattr(factory_site.SITE, "halt", None), now)
        except Exception:
            return []

    def marked(self):
        """v19.2 (A8): the epoch minutes holding a row `factory ledger repair` marked (none on a store without them)."""
        return self.store.marked_minutes() if hasattr(self.store, "marked_minutes") else []

    def incomplete_hours(self, since=None):
        """v19.2 (A8): the epoch hours holding a marked row, since an epoch time: the figures file's usage names them."""
        return self.store.marked_hours(since) if hasattr(self.store, "marked_hours") else []

    def usage_events(self, since):
        """The review of #40, item 2 (K3.2): the ledger's rows since an epoch time (None: everything kept) as events
        [(time, weighted tokens, {agent, worker, model, activity})], weighed as the Efficiency screen weighs them; the
        figures file sums them by the hour."""
        if self.store is None:
            return []
        tw = dict(history_store.TOKEN_WEIGHT)
        mw = {k.lower(): v for k, v in history_store.MODEL_WEIGHT.items()}
        mw["default"] = history_store.DEFAULT_MODEL_WEIGHT
        return [(r["minute"] * 60.0, efficiency.weigh(r, tw, mw),
                 {"agent": r["agent"], "worker": r["sub"] or None, "model": r["model"], "activity": r["activity"]})
                for r in self.store.ledger_rows(since, None)]

    def vault_work(self, tw, mw, frm, to):
        """v18.3 (K4): the vault's work by day: its own calls by kind, its context, weighted tokens by the vault and each
        worker type, workers sent. From the history's records of events the plugin already sends."""
        import factory_config
        vaults = [s for s, kind in (self.args["roster"] or {}).items() if kind == "vault"]
        store = self.store
        if not vaults or not all(hasattr(store, m) for m in ("tool_rows", "context_rows", "run_rows")):
            return {"workers": list(factory_config.subagents_of("vault")), "days": []}
        return efficiency.vault_work(store.ledger_rows(frm, to), store.tool_rows(frm, to), store.context_rows(frm, to),
                                     store.run_rows(frm, to), vaults, factory_config.subagents_of("vault"), self.tz,
                                     frm=frm, to=to, token_weights=tw, model_weights=mw)

    def add_compactions(self, doc, frm, to):
        """v17.9 (K1): each agent's compactions and fresh starts over the window, beside its row; read from the hook's
        record and the fresh pass's, beside the watcher's pokes.jsonl. Nothing when there is no record."""
        import compactions
        import factory_site as site
        watch = os.path.dirname(site.SITE.pokes) if getattr(site.SITE, "pokes", None) else None
        recs = compactions.read(os.path.join(watch, "compactions.jsonl")) if watch else []
        fresh = compactions.read_fresh(os.path.join(watch, "fresh.jsonl")) if watch else []
        got = compactions.counts(recs, fresh, frm, to)
        doc["compaction_counts"] = got
        for a in doc.get("agents") or []:
            c = got.get(a["agent"], {})
            a["compactions"], a["fresh"] = c.get("compactions", 0), c.get("fresh", 0)

    def mark_fitted(self, f):
        """v16.7 (K2): with a fit, the ledger's rows between the first and the last meter reading it read are fitted;
        every other row's `w` stays estimated from the price ratios. -> {fitted, estimated}: how many rows are which."""
        if f.get("slope") is not None:
            samples = sorted(self.store.meter_samples())
            if samples:
                self.store.mark_fitted(samples[0][0], samples[-1][0])
        rows = self.store.ledger_rows()
        fitted = sum(1 for r in rows if r.get("estimated") == 0)
        return {"fitted": fitted, "estimated": len(rows) - fitted}

    def timeline(self):
        """K9: what History's and Efficiency's charts mark over time: the goals (as the Roadmap labels them), the kit's
        releases (one day's in release order), trials and model changes, and where the ledger starts."""
        rel = sorted(self.upgrades() or [], key=lambda u: (u.get("d") or "", efficiency.release_key(u.get("short"))))
        marks = []
        for t in self.trials() or []:
            name = t["agent"] + ("." + t["sub"] if t.get("sub") else "")
            marks.append({"kind": "trial", "t": self._iso(t["start"]), "label": "trial: %s on %s" % (name, t["during"])})
            marks.append({"kind": "trial", "t": self._iso(t["end"]), "label": "trial ends: %s" % name})
        if self.store is not None:
            for c in self.model_changes():
                marks.append({"kind": "model", "t": self._iso(c["t"]),
                              "label": "%s%s: %s \u2192 %s" % (c["agent"], "." + c["sub"] if c["sub"] else "", c["from"], c["to"])})
        marks.sort(key=lambda m: m["t"])
        since = self.store.size()["since"] if self.store is not None else None
        return {"goals": [{"id": g["id"], "phase": g.get("phase"), "title": g.get("title"), "started": g.get("started"),
                           "accomplished": g.get("accomplished")} for g in self.goals() or []],
                "releases": [{"d": u.get("d"), "short": u.get("short"), "name": u.get("name"),
                              "carried": list(u.get("carried") or [])} for u in rel],
                "marks": marks, "ledger_since": self._iso(since) if since is not None else None,
                "incomplete": self.incomplete_spans()}

    def model_changes(self):
        """v21 (repair p4): the model changes, read from the whole ledger at most once per CACHE_SECONDS. Before it,
        every History request read the whole ledger under the history store's lock, and the requests queued."""
        now = self.clock()
        with self._changes_lock:
            if self._changes is None or now - self._changes[0] >= CACHE_SECONDS:
                self._changes = (now, efficiency.model_changes(self.store.ledger_rows()))
            return self._changes[1]

    def incomplete_spans(self):
        """v19.2 (A8): the hours holding a marked row, as spans [{from, to}] (ISO, UTC; to is the end of the last hour):
        every chart over time draws them, so a gap is never read as a quiet time."""
        out = []
        for h in self.incomplete_hours():
            if out and out[-1][1] == h:
                out[-1][1] = h + 1
            else:
                out.append([h, h + 1])
        return [{"from": self._iso(a * 3600.0), "to": self._iso(b * 3600.0)} for a, b in out]

    def _iso(self, t):
        return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat()

    def estimates(self, goals):
        """K7: {goal id: estimate} for the Roadmap: a planned goal on its requirements, a working one on those left, a goal
        with no tasks `not broken down yet`; none for an accomplished goal. Priced at the last four complete weeks.
        v21.9: raises when the records are no longer read, and the Roadmap shows none."""
        if self.store is None:
            return {}
        self.poll(serve=True)
        self._no_longer_read()
        now = self.clock()
        ws = self.week_start()
        ws = ws if ws is not None else now
        tw = dict(history_store.TOKEN_WEIGHT)
        mw = {k.lower(): v for k, v in history_store.MODEL_WEIGHT.items()}
        mw["default"] = history_store.DEFAULT_MODEL_WEIGHT
        rows = self.store.ledger_rows(ws - 28 * 86400.0, ws)
        # v16.6 (K1): a requirement proven before the ledger began is not priced by tokens the ledger never saw
        began = self.store.size()["since"]
        began = None if began is None else self._day(datetime.datetime.fromtimestamp(began, self.tz).date().isoformat())
        weeks = []
        for i in range(4, 0, -1):
            a, b = ws - i * 7 * 86400.0, ws - (i - 1) * 7 * 86400.0
            w = sum(efficiency.weigh(r, tw, mw) for r in rows if a <= r["minute"] * 60.0 < b)
            n = sum(p["n"] for p in self.records.get("proven", [])
                    if began is not None and a <= self._day(p["day"]) < b and self._day(p["day"]) >= began)
            weeks.append((w, n))
        f = efficiency.fit(efficiency.intervals(sorted(self.store.meter_samples()), lambda a, b: sum(
            efficiency.weigh(r, tw, mw) for r in self.store.ledger_rows(a, b + 60)), self.marked()))
        out = {}
        for g in goals:
            if g.get("place") == "accomplished":
                continue
            n = g.get("req_left") if g.get("place") == "current" else g.get("req_total")
            out[g["id"]] = efficiency.estimate(n if g.get("req_total") is not None else None, weeks, f)
        return out

    def _day(self, s):
        if s is None:
            return None
        d = datetime.date.fromisoformat(s)
        return datetime.datetime(d.year, d.month, d.day, tzinfo=self.tz).timestamp()
