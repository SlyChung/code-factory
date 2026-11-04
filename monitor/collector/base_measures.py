"""Base measures (v15, K8): a daily count of everything the records hold, so a count over time is a lookup, not a walk
through git. Computed from efficiency_records.read() (and, when given, the ledger and the meter); the history store
keeps them in base_days, one row per day per measure, never pruned. Counts and names only: an agent's stem, a stem of
the protocol, a repository's folder name, a release; never a subject, a path, a title or a body.

Measures (a day's count of each):
  tasks.state.<state>              tasks in that state at the day's end
  tasks.opened|claimed|held|proposed done|done|done not accepted|parked|resumed
                                   changes of state that day (parked = to held; resumed = held -> claimed)
  requirements.proven              requirements proven that day (K3's rule)
  letters.stem.<stem>, letters.sender.<name>, letters.recipient.<mailbox>, letters.corrections, letters.digest
  inspector.inspections asked, inspector.tests rejected, inspector.done accepted, inspector.done not accepted
  work orders.issued               work packages sent
  runs.filed, runs.filed.kind.<kind>, runs.filed.batch.<batch>, runs.run, runs.failed, runs.denied, runs.not run,
  runs.seconds waiting             the owner's answers that day, and how long the requests had waited
  commits.<repository>, reverts.<repository>
  sessions.starts.<agent>          from the ledger
  meter.readings, meter.used_end   the meter's readings that day and the week's used share at the day's last one
"""
import datetime

STATES = ("planned", "open", "claimed", "held", "proposed done", "done")


def _day(t, tz):
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat()


def days(rec, tz, ledger_rows=None, samples=None):
    """-> {day: {measure: n}}."""
    out = {}

    def add(t, measure, n=1):
        if t is None:
            return
        d = out.setdefault(_day(t, tz), {})
        d[measure] = d.get(measure, 0) + n

    # tasks: their changes, and the states at each day's end from the first day the board knew to the last
    history = rec.get("history") or {}
    first = min((runs[0][0] for runs in history.values() if runs), default=None)
    last = max((runs[-1][0] for runs in history.values() if runs), default=None)
    for runs in history.values():
        for i, (t, s) in enumerate(runs):
            prev = runs[i - 1][1] if i else None
            if s == "open":
                add(t, "tasks.opened")
            if s in ("claimed", "held", "proposed done", "done"):
                add(t, "tasks." + s)
            if s == "held":
                add(t, "tasks.parked")
            if prev == "held" and s == "claimed":
                add(t, "tasks.resumed")
            if prev == "proposed done" and s == "open":
                add(t, "tasks.done not accepted")
                add(t, "inspector.done not accepted")
            if prev == "proposed done" and s == "done":
                add(t, "inspector.done accepted")
    if first is not None:
        day = datetime.datetime.fromtimestamp(first, tz).date()
        end = datetime.datetime.fromtimestamp(last, tz).date()
        while day <= end:
            stop = datetime.datetime(day.year, day.month, day.day, tzinfo=tz).timestamp() + 86400
            counts = {}
            for runs in history.values():
                state = None
                for t, s in runs:
                    if t < stop:
                        state = s
                if state:
                    counts[state] = counts.get(state, 0) + 1
            d = out.setdefault(day.isoformat(), {})
            for s, n in counts.items():
                d["tasks.state." + s] = n
            day += datetime.timedelta(days=1)

    for p in rec.get("proven") or []:
        d = out.setdefault(p["day"], {})
        d["requirements.proven"] = d.get("requirements.proven", 0) + p["n"]

    for L in rec.get("letters") or []:
        stem = (L.get("ask") or "").split(":")[0].strip()
        if stem:
            add(L["t"], "letters.stem." + stem)
        if L.get("sender"):
            add(L["t"], "letters.sender." + L["sender"])
        add(L["t"], "letters.recipient." + L["box"])
        if L.get("supersedes") or L.get("correction"):
            add(L["t"], "letters.corrections")
        if stem == "an inspection":
            add(L["t"], "inspector.inspections asked")
        if stem == "a work package":
            add(L["t"], "work orders.issued")
        if L.get("sender") == "inspector" and L.get("verdict") == "tests rejected":
            add(L["t"], "inspector.tests rejected")
        if L.get("sender") == "vault" and L.get("digest"):
            add(L["t"], "letters.digest")

    for r in rec.get("runs") or []:
        add(r.get("filed"), "runs.filed")
        if r.get("req_kind"):
            add(r.get("filed"), "runs.filed.kind." + r["req_kind"])
        if r.get("batch"):
            add(r.get("filed"), "runs.filed.batch." + r["batch"])
        kind = {"run": "runs.run", "run failed": "runs.failed", "run denied": "runs.denied", "not run": "runs.not run"}[r["kind"]]
        add(r.get("t"), kind)
        if r["kind"] == "run failed":
            add(r.get("t"), "runs.run")
        if r.get("t") is not None and r.get("filed") is not None and r["t"] >= r["filed"]:
            add(r["t"], "runs.seconds waiting", int(r["t"] - r["filed"]))

    for repo, commits in (rec.get("commits") or {}).items():
        for t, revert in commits:
            add(t, "commits." + repo)
            if revert:
                add(t, "reverts." + repo)

    for row in ledger_rows or []:
        if row.get("starts"):
            add(row["minute"] * 60.0, "sessions.starts." + row["agent"], row["starts"])
    for t, used, _ in samples or []:
        add(t, "meter.readings")
        out.setdefault(_day(t, tz), {})["meter.used_end"] = used     # the day's last reading, as they come in order
    return out
