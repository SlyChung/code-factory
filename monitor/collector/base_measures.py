"""Base measures (v15, K8): a daily count of everything the records hold, so a count over time is a lookup, not a walk
through git. Computed from efficiency_records.read() (and, when given, the ledger and the meter); the history store
keeps them in base_days, one row per day per measure, never pruned. Counts and names only: an agent's stem, a stem of
the protocol, a repository's folder name, a release; never a subject, a path, a title or a body.

Measures (a day's count of each):
  tasks.state.<state>              tasks in that state at the day's end
  tasks.opened|claimed|held|proposed done|done|done not accepted|parked|resumed
                                   changes of state that day (parked = to held; resumed = held -> claimed)
  requirements.state.<status>      requirements in that status at the day's end: written (on the board), tests accepted,
                                   pending, passing, failing, owner run, replaced; and .proven, proven so far
  requirements.<status>            requirements that reached that status that day (efficiency_records.notes_history)
  requirements.proven              requirements proven that day (K3's rule)
  goals.state.<state>              goals in that state at the day's end; goals.reviewed (a `reviewed::` line written),
                                   goals.accomplished (reached accomplished that day)
  gaps.<found>.<kind>.<goal>       v17.1: design gaps filed that day (question notes in Questions/<goal>/, found: build
                                   or review, kind: as written, else other); gaps.backfilled.<goal>, those filed after the
                                   fact
  letters.stem.<stem>, letters.sender.<name>, letters.recipient.<mailbox>, letters.corrections, letters.digest
                                   (v17.3: a day's 20 most common stems, the rest letters.stem.other)
  letters.kind.notice|asks|unclassified
                                   v17.3: letters asking nothing (the kit's notice test), asking, or with no Asking for
  letters.words, letters.words.sender.<name>
                                   words sent that day, from each letter's size (bytes / 6.3, as Health: none is opened)
  inspector.inspections asked, inspector.tests rejected, inspector.done accepted, inspector.done not accepted,
  inspector.tests accepted         an `accepted:` written in a conformance note; v17.3 (K5): from the inspector's first
                                   letter with a Verdict line on, the four from the lines (a letter without one still
                                   counts tests rejected by its words)
  inspector.merges rerun           commits the inspector first read rows at, other than accepted ones (approximate: a
                                   ruling on a task proposed done also writes its rows at a commit)
  work orders.issued               work packages sent, but for a code stage (an order's first letter)
  work orders.tests stage released, work orders.code stage released
                                   a work package asking for that stage
  work orders.reported done        the trade's first letter about the task to the orchestrator after its code stage
  kit.release.<release>, kit.days on release
                                   the release in force at the day's end (the factory: lines, not proposed; two on one
                                   day, the later release) and its day on it, the first day 1
  runs.filed, runs.filed.kind.<kind>, runs.filed.batch.<batch>, runs.run, runs.failed, runs.denied, runs.not run,
  runs.seconds waiting             the owner's answers that day, and how long the requests had waited
  commits.<repository>, reverts.<repository>
  millwright.rules edits           v17.4: commits in a crew repository whose one path is CLAUDE.md (the millwright's form)
  sessions.starts.<agent>          from the ledger
  meter.readings, meter.used_end   the meter's readings that day and the week's used share at the day's last one
  halt.minutes, halt.halts, halt.resumes
                                   V20 (H5): whole minutes the owner had the factory halted that day (the open halt to
                                   now), and the halts begun and ended that day (halt_source.py's spans)
"""
import datetime

STATES = ("planned", "open", "claimed", "held", "proposed done", "done")
STEM_CAP = 20          # v17.3 (K2): a day's letters.stem.* names the 20 most common stems; the rest are letters.stem.other


def _notice_test():
    """The kit's one notice test (bin/mailclosed.is_notice), shared with the watcher, the drain and the sweep."""
    import os
    import sys
    kit_bin = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bin")
    if kit_bin not in sys.path:
        sys.path.insert(0, kit_bin)
    import mailclosed
    return mailclosed.is_notice


def _day(t, tz):
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat()


REQ_STATES = ("written", "tests accepted", "pending", "passing", "failing", "owner run", "replaced")


def _end_of_days(runs_by_id, tz, prefix, out, last_day=None):
    """States at each day's end, from the first change to the last (or last_day): {id: [(t, state)]}."""
    times = [r[0][0] for r in runs_by_id.values() if r] + [r[-1][0] for r in runs_by_id.values() if r]
    if not times:
        return
    day = datetime.datetime.fromtimestamp(min(times), tz).date()
    end = datetime.datetime.fromtimestamp(max(times), tz).date()
    if last_day is not None:
        end = max(end, datetime.date.fromisoformat(last_day))
    while day <= end:
        stop = datetime.datetime(day.year, day.month, day.day, tzinfo=tz).timestamp() + 86400
        counts = {}
        for runs in runs_by_id.values():
            state = None
            for t, s in runs:
                if t < stop:
                    state = s
            if state:
                counts[state] = counts.get(state, 0) + 1
        d = out.setdefault(day.isoformat(), {})
        for s, n in counts.items():
            d[prefix + s] = n
        day += datetime.timedelta(days=1)


def _release_key(name):
    import re
    m = re.match(r"^v(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\Z", name or "")
    return tuple(int(p) for p in m.groups()) if m else (-1,)


LINE_ONLY = ("tests accepted", "done accepted", "done not accepted")   # v17.3 (K5): what only the line gives


def days(rec, tz, ledger_rows=None, samples=None, upgrades=None, today=None, halts=None):
    """-> {day: {measure: n}}. upgrades: the factory: lines (Health's), for the kit's release; today: the factory's
    today (YYYY-MM-DD), so the states and the release run to it; halts: the owner's halted spans (halt_source.spans)."""
    out = {}

    def add(t, measure, n=1):
        if t is None:
            return
        d = out.setdefault(_day(t, tz), {})
        d[measure] = d.get(measure, 0) + n

    # v17.3 (K5): from the inspector's first letter with a Verdict line, its four counts come from the lines; before it,
    # from the board (done accepted, done not accepted), the conformance notes (tests accepted) and the words
    lined = [L["t"] for L in rec.get("letters") or [] if L.get("sender") == "inspector" and L.get("verdict_from") == "line"]
    since = min(lined) if lined else None

    def by_line(t):
        return since is not None and t is not None and t >= since

    # tasks: their changes, and the states at each day's end from the first day the board knew to the last
    history = rec.get("history") or {}
    first = min((runs[0][0] for runs in history.values() if runs), default=None)
    last = max((runs[-1][0] for runs in history.values() if runs), default=None)
    unbuilt, reopened = rec.get("unbuilt") or (), rec.get("reopened") or ()      # v22.3: left a punch list; open again for a merge
    for tid, runs in history.items():
        for i, (t, s) in enumerate(runs):
            prev = runs[i - 1][1] if i else None
            if s == "open":
                add(t, "tasks.opened")
            if s in ("claimed", "held", "proposed done", "done") and not (s == "done" and tid in unbuilt):
                add(t, "tasks." + s)
            if s == "held":
                add(t, "tasks.parked")
            if prev == "held" and s == "claimed":
                add(t, "tasks.resumed")
            if prev == "proposed done" and s == "open" and (tid, t) not in reopened:
                add(t, "tasks.done not accepted")
                if not by_line(t):
                    add(t, "inspector.done not accepted")
            if prev == "proposed done" and s == "done" and not by_line(t) and tid not in unbuilt:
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

    # requirements: each one's status at each day's end, the changes that day, and proven so far
    reqs = rec.get("requirements") or {}
    _end_of_days(reqs, tz, "requirements.state.", out, today)
    for runs in reqs.values():
        for t, st in runs:
            add(t, "requirements." + st)
    so_far = 0
    proven_by_day = {}
    for p in rec.get("proven") or []:
        proven_by_day[p["day"]] = proven_by_day.get(p["day"], 0) + p["n"]
    if proven_by_day:
        for d in sorted(set(out) | set(proven_by_day)):
            if d < min(proven_by_day):
                continue
            so_far += proven_by_day.get(d, 0)
            out.setdefault(d, {})["requirements.state.proven"] = so_far

    # goals: by state at each day's end, reviewed, accomplished
    goals = rec.get("goals") or {}
    _end_of_days(goals, tz, "goals.state.", out, today)
    for runs in goals.values():
        for i, (t, st) in enumerate(runs):
            if st == "accomplished" and (i == 0 or runs[i - 1][1] != "accomplished"):
                add(t, "goals.accomplished")
    for t, _ in rec.get("reviewed") or []:
        add(t, "goals.reviewed")
    # v17.1 (K1): design gaps, on the day each question note was first filed
    for t, goal, found, kind, backfilled in rec.get("gaps") or []:
        add(t, "gaps.%s.%s.%s" % (found, kind, goal))
        if backfilled:
            add(t, "gaps.backfilled." + goal)

    # the inspector's tests accepted, and the merges it reran (one per commit)
    for t, _ in rec.get("accepted") or []:
        if not by_line(t):
            add(t, "inspector.tests accepted")
    rerun = set()
    for t, commit in sorted(rec.get("reruns") or []):
        if commit not in rerun:
            rerun.add(commit)
            add(t, "inspector.merges rerun")

    notice = _notice_test()
    stems_by_day = {}
    for L in rec.get("letters") or []:
        stem = (L.get("ask") or "").split(":")[0].strip()
        if stem:      # v17.3 (K2): counted per day below, the 20 most common named and the rest as letters.stem.other
            sd = stems_by_day.setdefault(_day(L["t"], tz), {})
            sd[stem] = sd.get(stem, 0) + 1
        # v17.3 (K2): a notice (it asks nothing), an ask, or no Asking for line at all
        add(L["t"], "letters.kind." + ("unclassified" if not (L.get("ask") or "").strip()
                                       else "notice" if notice(L["ask"]) else "asks"))
        if L.get("sender"):
            add(L["t"], "letters.sender." + L["sender"])
        add(L["t"], "letters.recipient." + L["box"])
        if L.get("supersedes") or L.get("correction"):
            add(L["t"], "letters.corrections")
        if stem == "an inspection":
            add(L["t"], "inspector.inspections asked")
        if stem == "a work package":
            ask = L.get("ask") or ""
            if "code stage" in ask:
                add(L["t"], "work orders.code stage released")
            else:
                add(L["t"], "work orders.issued")
            if "tests stage" in ask:
                add(L["t"], "work orders.tests stage released")
        if L.get("words") is not None:
            add(L["t"], "letters.words", L["words"])
            if L.get("sender"):
                add(L["t"], "letters.words.sender." + L["sender"], L["words"])
        if L.get("sender") == "inspector" and L.get("verdict") == "tests rejected":
            add(L["t"], "inspector.tests rejected")
        elif L.get("sender") == "inspector" and L.get("verdict_from") == "line" and L.get("verdict") in LINE_ONLY:
            add(L["t"], "inspector." + L["verdict"])      # v17.3 (K5): the three the words never gave
        if L.get("sender") == "vault" and L.get("digest"):
            add(L["t"], "letters.digest")

    for d, stems in stems_by_day.items():
        ranked = sorted(stems.items(), key=lambda kv: (-kv[1], kv[0]))
        row = out.setdefault(d, {})
        for stem, n in ranked[:STEM_CAP]:
            row["letters.stem." + stem] = row.get("letters.stem." + stem, 0) + n
        rest = sum(n for _, n in ranked[STEM_CAP:])
        if rest:
            row["letters.stem.other"] = row.get("letters.stem.other", 0) + rest

    # a work order reported done: the trade's first letter about the task back to the orchestrator after its code stage
    letters = rec.get("letters") or []
    for L in letters:
        if not (L.get("ask") or "").startswith("a work package") or "code stage" not in L["ask"]:
            continue
        for tid in L["tasks"]:
            rep_ = next((M for M in letters if M["t"] > L["t"] and M["sender"] == L["box"] and M["box"] == L["sender"]
                         and tid in M["tasks"]), None)
            if rep_ is not None:
                add(rep_["t"], "work orders.reported done")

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

    for e in rec.get("rules_edits") or []:        # v17.4 (K4): a count; never its subject or its repository's paths
        add(e.get("t"), "millwright.rules edits")

    for row in ledger_rows or []:
        if row.get("starts"):
            add(row["minute"] * 60.0, "sessions.starts." + row["agent"], row["starts"])
    for t, used, _ in samples or []:
        add(t, "meter.readings")
        out.setdefault(_day(t, tz), {})["meter.used_end"] = used     # the day's last reading, as they come in order

    # the kit: the release in force at each day's end, and its day on it
    ups = sorted(((u["d"], _release_key(u.get("short")), u["short"]) for u in upgrades or []
                  if u.get("d") and u.get("short") and u.get("status") != "proposed"))
    if ups:
        day = datetime.date.fromisoformat(ups[0][0])
        end = datetime.date.fromisoformat(max(today or ups[-1][0], ups[-1][0]))
        while day <= end:
            ds = day.isoformat()
            cur = [u for u in ups if u[0] <= ds][-1]
            d = out.setdefault(ds, {})
            d["kit.release." + cur[2]] = 1
            d["kit.days on release"] = (day - datetime.date.fromisoformat(cur[0])).days + 1
            day += datetime.timedelta(days=1)
    # V20 (H5): the owner's halt, so a halted day is never read as a quiet one
    if halts:
        import halt_source
        for s in halts:
            add(s["from"], "halt.halts")
            if not s.get("open"):
                add(s["to"], "halt.resumes")
        for d, m in halt_source.minutes_by_day(halts, tz).items():
            out.setdefault(d, {})["halt.minutes"] = m
    for d in out.values():
        for k in [k for k in d if k.startswith("letters.words")]:
            d[k] = int(round(d[k]))
    return out
