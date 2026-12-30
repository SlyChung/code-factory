"""Token efficiency (v15): the figures the Efficiency screen shows, computed from the ledger and the records, never
stored. Pure functions here; the collector feeds them. Standard library only.

K1 · Weighted tokens
  A weighted token is each kind of token times its weight (monitor.token_weights: input 1, output 5, cache read 0.1,
  the API's price ratios) times the model's (monitor.model_weights: Opus 5, Sonnet 3, Haiku 1). v19.6 (K4): a cache
  write is weighed by its lifetime, the documented charges (five minutes 1.25, one hour 2); which lifetime a row's
  writes had is monitor.cache_lifetime (an agent's own session 1h, a subagent 5m: Claude Code's defaults on a
  subscription within its plan's usage). Applied here, when a figure is computed: changing a weight recomputes every
  week that has passed.

  The fit: weekly-limit points per million weighted tokens. Over each pair of consecutive meter readings in one week,
  the meter moved by Δ points while the fleet spent x weighted tokens in h hours:

      Δ = slope × x / 10^6 + rate × h

  fitted by least squares. `slope` is what a million of the fleet's weighted tokens costs of the week; `rate` soaks up
  the steady use outside the fleet (design and cloud sessions, which the plugin never sees) so it does not inflate the
  slope. r² and the number of intervals say how good it is; under MIN_READINGS intervals there is no fit, and the screen
  says why rather than guess.

  The residual: the meter's points minus slope × the fleet's tokens, the share outside the fleet. Shown as its own
  slice, never spread over the agents; when the fit gives the fleet more than the meter read, it reads 0 and says so.
"""
import bisect
import datetime
import math

import halt_source       # V20 (H5): the owner's halted spans, left out of the wake-ups and the days live

KINDS = ("input", "output", "cache_read", "cache_write")
KIND_NAMES = {"input": "input", "output": "output", "cache_read": "cache read", "cache_write": "cache write"}
MODELS = ("opus", "fable", "sonnet", "haiku")
MIN_READINGS = 8


def release_key(name):
    """A release's place (vN.N.N, numeric by part), as bin/fleetkit.py's number(); (-1,) for anything else."""
    import re
    m = re.match(r"^v(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\Z", name or "")
    return tuple(int(p) for p in m.groups()) if m else (-1,)


def model_changes(rows):
    """[{agent, sub, from, to, t}]: each time an agent's (or a subagent's) model in the ledger differs from its last."""
    seen, out = {}, []
    for r in sorted(rows, key=lambda r: r["minute"]):
        if not r.get("model"):
            continue
        key = (r["agent"], r["sub"])
        if key in seen and seen[key] != r["model"]:
            out.append({"agent": r["agent"], "sub": r["sub"], "from": seen[key], "to": r["model"], "t": r["minute"] * 60.0})
        seen[key] = r["model"]
    return out


def model_weight(model, model_weights):
    w = model_weights or {}
    return float(w.get((model or "").lower(), w.get("default", 3)))


# v19.6 (K4): which lifetime a cache write had: an agent's own session's, and a subagent's (monitor.cache_lifetime;
# the collector sets it from factory.toml)
CACHE_LIFETIME = {"agent": "1h", "subagent": "5m"}


def kind_weight(token_weights, kind, sub=""):
    """A kind's weight for a row of an agent's own session (sub "") or a subagent's: a cache write's is its lifetime's
    (cache_write_5m or cache_write_1h); a table that has only the single `cache_write` of v15 to v19.5 weighs every
    write with it."""
    if kind == "cache_write":
        key = "cache_write_" + CACHE_LIFETIME["subagent" if sub else "agent"]
        if key in token_weights:
            return float(token_weights[key])
    return float(token_weights.get(kind, 0))


def weigh(row, token_weights, model_weights):
    """One ledger row ({model, sub, input, output, cache_read, cache_write} or a weighted_only row with its `w`) ->
    weighted tokens."""
    if row.get("weighted_only"):
        return row.get("w") or 0
    sub = row.get("sub") or ""
    kinds = sum(kind_weight(token_weights, k, sub) * (row.get(k) or 0) for k in KINDS)
    return kinds * model_weight(row.get("model"), model_weights)


def _num(v):
    return ("%g" % v) if isinstance(v, (int, float)) else str(v)


def weights_text(token_weights, model_weights):
    """The weights in use, as the screen names them."""
    if "cache_write" in token_weights:
        kinds = " · ".join("%s %s" % (KIND_NAMES[k], _num(token_weights.get(k, 0))) for k in KINDS)
    else:
        kinds = " · ".join("%s %s" % (KIND_NAMES[k], _num(token_weights.get(k, 0))) for k in KINDS[:3])
        kinds += " · cache write 1h %s · cache write 5m %s (an agent's own writes %s, a subagent's %s)" % (
            _num(token_weights.get("cache_write_1h", 0)), _num(token_weights.get("cache_write_5m", 0)),
            CACHE_LIFETIME["agent"], CACHE_LIFETIME["subagent"])
    mw = model_weights or {}
    models = " · ".join("%s %s" % (m.capitalize(), _num(mw[m])) for m in MODELS if m in mw)
    other = (" · other %s" % _num(mw["default"])) if "default" in mw else ""
    return "%s; %s%s" % (kinds, models, other)


def intervals(samples, fleet_between, marked=()):
    """samples: [(t, used_pct, week)] meter readings in time order (week: anything naming the week, its reset time);
    fleet_between(t0, t1) -> the fleet's weighted tokens in (t0, t1]. -> [(hours, weighted tokens, Δ points)], one per
    pair of consecutive readings in the same week (a pair across a reset says nothing about the fleet). v19.2 (A8):
    marked, the epoch minutes holding a row the ledger fault wrote (marked, so not read): a pair whose interval holds
    one says nothing about the fleet either, and is left out."""
    marked = sorted(marked or ())
    out = []
    for (t0, u0, w0), (t1, u1, w1) in zip(samples, samples[1:]):
        if w0 != w1 or t1 <= t0:
            continue
        i = bisect.bisect_right(marked, t0 / 60.0 - 1)
        if i < len(marked) and marked[i] * 60.0 < t1:
            continue
        out.append(((t1 - t0) / 3600.0, float(fleet_between(t0, t1)), float(u1) - float(u0)))
    return out


def fit(ivs, min_n=MIN_READINGS):
    """Least squares Δ = slope × x/10^6 + rate × h. -> {slope, rate, r2, n, se} or {slope: None, n, reason}."""
    n = len(ivs)
    if n < min_n:
        return {"slope": None, "n": n, "reason": "too few readings to fit: %d of the %d needed" % (n, min_n)}
    xs = [x / 1e6 for _, x, _ in ivs]
    hs = [h for h, _, _ in ivs]
    ys = [y for _, _, y in ivs]
    if not any(xs):
        return {"slope": None, "n": n, "reason": "no fleet tokens in the readings' intervals"}
    sxx, shh, sxh = sum(x * x for x in xs), sum(h * h for h in hs), sum(x * h for x, h in zip(xs, hs))
    sxy, shy = sum(x * y for x, y in zip(xs, ys)), sum(h * y for h, y in zip(hs, ys))
    det = sxx * shh - sxh * sxh
    if abs(det) < 1e-12 * max(1.0, sxx * shh):
        # the fleet's tokens and the hours move together (every interval alike): the two cannot be told apart, so the
        # meter's movement is all given to the fleet
        slope, rate = sxy / sxx, 0.0
    else:
        slope = (sxy * shh - shy * sxh) / det
        rate = (shy * sxx - sxy * sxh) / det
    pred = [slope * x + rate * h for x, h in zip(xs, hs)]
    ss_res = sum((y - p) ** 2 for y, p in zip(ys, pred))
    mean = sum(ys) / n
    ss_tot = sum((y - mean) ** 2 for y in ys)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else (1.0 if ss_res < 1e-12 else 0.0)
    se = None
    if n > 2 and abs(det) >= 1e-12 * max(1.0, sxx * shh):
        se = math.sqrt(max(0.0, ss_res / (n - 2)) * shh / det)
    return {"slope": slope, "rate": rate, "r2": r2, "n": n, "se": se}


def residual(meter_pct, fleet_weighted, f):
    """The meter's points minus what the fit gives the fleet's tokens: the share outside the fleet. Never below 0
    without saying so (`over`: the fit gives the fleet more than the meter read). None when there is no fit."""
    if not f or f.get("slope") is None:
        return None
    r = float(meter_pct) - f["slope"] * fleet_weighted / 1e6
    return {"pct": round(max(0.0, r), 6), "over": r < 0}


def share_of_week(weighted, f):
    """What `weighted` tokens cost of the weekly limit, in points, with the fit's quality: {pct, err, r2, n}; `err` is
    one standard error of the slope, in the same points. None when there is no fit."""
    if not f or f.get("slope") is None:
        return None
    se = f.get("se")
    return {"pct": f["slope"] * weighted / 1e6, "err": None if se is None else se * weighted / 1e6,
            "r2": f["r2"], "n": f["n"]}


# ------------------------------------------------------------------ the screen's figures (K3, K5)
DAY_S, WEEK_S = 86400.0, 7 * 86400.0
JUDGE_MIN = 10        # requirements proven on each side of a model change before a before-and-after is a verdict

VERDICT_NOTE = ("Tests rejected is read from the words of the inspector's letter about the task (its name or subject): no "
                "letter carries the Verdict line (v17.3) yet.")
APPROXIMATE = [
    "Tokens go to the activity of the call before them: a request's tokens follow the last tool call made before it.",
    "A turn's orientation (reading a repository) counts as code or tests when the turn makes an edit.",
    "Tokens on a task after its first rework event (tests rejected, done not accepted, resumed after parking) are rework.",
    VERDICT_NOTE,
    "An agent's active task runs from the work package (or inspection) it received to its next letter about that task; "
    "the orchestrator's from a task's claim to the task proposed done.",
    "The meter covers the whole account: the residual is outside the fleet (design and cloud sessions).",
]


def approximate(rec, tz):
    """The approximations, the verdict's dated (v17.3, K5): the words apply only to letters before the inspector's first
    letter with a Verdict line."""
    import datetime
    lined = [L["t"] for L in (rec or {}).get("letters") or []
             if L.get("sender") == "inspector" and L.get("verdict_from") == "line"]
    if not lined:
        return list(APPROXIMATE)
    since = datetime.datetime.fromtimestamp(min(lined), tz).date().isoformat()
    note = ("Before %s, tests rejected is read from the words of the inspector's letter about the task (its name or "
            "subject); since, from its Verdict line." % since)
    return [note if a == VERDICT_NOTE else a for a in APPROXIMATE]


def _days(t, tz):
    import datetime
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat()


def _day_start(day, tz):
    import datetime
    y, m, d = (int(x) for x in day.split("-"))
    return datetime.datetime(y, m, d, tzinfo=tz).timestamp()


def _per(a, b):
    return a / b if b else None


def _has_tokens(r):
    return any(r.get(k) for k in ("input", "output", "cache_read", "cache_write")) or bool(r.get("weighted_only") and r.get("w"))


def tokenless(rows):
    """v17.8 (K1): -> the set of ids of the rows whose calls had no tokens: their agent (or subagent type) recorded no
    token change in that clock hour, the rule Health's "not counted" uses for the last hour. Nothing is backfilled."""
    counted = {(r["agent"], r["sub"], r["minute"] // 60) for r in rows if _has_tokens(r)}
    return {id(r) for r in rows if r.get("calls") and (r["agent"], r["sub"], r["minute"] // 60) not in counted}


def _undercounted(calls, blind):
    """The share of calls with no tokens, or None when every call had them (no mark)."""
    return blind / calls if calls and blind else None


def task_line(in_range, done, blind, upgrades, tz):
    """v17.9 (K4): weighted tokens per task done, by day, as a line: {days: [{day, weighted, tasks, per_task,
    undercounted}], releases: [{release, day}]}. A day with no task done has no point (per_task None); a day holding
    calls in an hour that recorded no tokens is undercounted (drawn hollow). The marks are the installs' days (the
    vault's notes where the record has none), as the "By release" table takes them."""
    days = {}
    for r, x, t in in_range:
        d = days.setdefault(_days(t, tz), {"weighted": 0, "tasks": 0, "undercounted": False})
        d["weighted"] += x
        d["undercounted"] = d["undercounted"] or (id(r) in blind and bool(r.get("calls")))
    lo = min(days) if days else None
    for t, x in done:
        day = _days(t, tz)
        if lo is not None and day >= lo:
            days.setdefault(day, {"weighted": 0, "tasks": 0, "undercounted": False})["tasks"] += 1
    ups = [u for u in upgrades if u.get("d")]
    if any(u.get("source") == "install" for u in ups):
        ups = [u for u in ups if u.get("source") == "install"]
    return {"days": [{"day": k, "weighted": v["weighted"], "tasks": v["tasks"],
                      "per_task": _per(v["weighted"], v["tasks"]) if v["tasks"] else None,
                      "undercounted": v["undercounted"]} for k, v in sorted(days.items())],
            "releases": sorted(({"release": u["short"], "day": u["d"]} for u in ups),
                               key=lambda m: (m["day"], release_key(m["release"])))}


def wakeups(turns, rows, agents, token_weights=None, model_weights=None):
    """v17.9 (K3): the wake-ups that did nothing, per agent and for the fleet: {agents: {agent: {wakeups, nothing, cost,
    share}}, fleet: {...}}. cost: the weighted tokens of the turns that did nothing; share: of the agent's (the fleet's)
    weighted tokens in rows. agents: {agent: its undercounted share or None}; an agent marked undercounted shows the
    counts and no cost (None), and so does the fleet then. rows are weighed as figures weighs them, else by their w."""
    def wt(r):
        return weigh(r, token_weights, model_weights) if token_weights is not None else (r.get("w") or 0)
    spent = {}
    for r in rows:
        spent[r["agent"]] = spent.get(r["agent"], 0) + wt(r)
    out, fleet = {}, {"wakeups": 0, "nothing": 0, "cost": 0, "share": None}
    blind = False
    for name in sorted(set(agents) | {t["agent"] for t in turns}):
        mine = [t for t in turns if t["agent"] == name]
        if not mine:
            continue
        nothing = [t for t in mine if not t["did"]]
        cost = sum(t["w"] for t in nothing)
        under = bool(agents.get(name))
        blind = blind or under
        out[name] = {"wakeups": len(mine), "nothing": len(nothing), "cost": None if under else cost,
                     "share": None if under else _per(cost, spent.get(name, 0))}
        fleet["wakeups"] += len(mine)
        fleet["nothing"] += len(nothing)
        fleet["cost"] += cost
    total = sum(spent.values())
    fleet["share"] = None if blind else _per(fleet["cost"], total)
    if blind:
        fleet["cost"] = None
    return {"agents": out, "fleet": fleet}


CALL_KINDS = (("reads", ("Read", "Grep", "Glob", "LS", "NotebookRead")),
              ("writes", ("Write", "Edit", "MultiEdit", "NotebookEdit")),
              ("shell", ("Bash",)), ("sends", ("Agent", "Task")))


def call_kind(name):
    """v18.3 (K4): a tool's name -> reads, writes, shell, sends (of a worker) or other."""
    for kind, names in CALL_KINDS:
        if name in names:
            return kind
    return "other"


def vault_work(rows, tools, samples, runs, vaults, workers, tz, frm=None, to=None, token_weights=None,
               model_weights=None):
    """v18.3 (K4): the vault's work by day, from what the plugin already sends (tool names and the subagent; never an
    argument or a result): {workers: [type], days: [{day, calls: {reads, writes, shell, sends, other}, context: {median,
    largest}, weighted: {vault, <type>: ...}, workers: {<type>: {sent, no_check}}}]}. calls are the vault's own (no
    subagent); context, its own samples; weighted, the ledger's rows (weighed as figures weighs them, else by their w);
    workers sent, the runs whose parent is a vault; no_check (the scribe only): a scribe run with no shell call, so no
    `factory check vault` (none for a type with no check line). A day the vault worked with no worker reads zero."""
    vaults, workers = set(vaults or ()), list(workers or ())
    lo = frm if frm is not None else float("-inf")
    hi = to if to is not None else float("inf")
    days = {}

    def day(t):
        if not lo <= t < hi:
            return None
        d = _days(t, tz)
        if d not in days:
            days[d] = {"day": d, "calls": {k: 0 for k, _ in CALL_KINDS} | {"other": 0}, "ctx": [],
                       "weighted": dict({"vault": 0}, **{w: 0 for w in workers}),
                       "workers": {w: {"sent": 0, "no_check": 0 if w == "scribe" else None} for w in workers}}
        return days[d]
    for r in rows:
        if r.get("agent") not in vaults or (r.get("sub") and r["sub"] not in workers):
            continue
        d = day(r["minute"] * 60.0)
        if d is not None:
            x = weigh(r, token_weights, model_weights) if token_weights is not None else (r.get("w") or 0)
            d["weighted"][r["sub"] or "vault"] += x
    shell = {}                           # (agent, sub) -> [minute] with a shell call, for the scribe's check
    for r in tools:
        if r.get("agent") not in vaults:
            continue
        if r.get("sub"):
            if r.get("tool") == "Bash":
                shell.setdefault((r["agent"], r["sub"]), []).append(r["minute"])
            continue
        d = day(r["minute"] * 60.0)
        if d is not None:
            d["calls"][call_kind(r.get("tool"))] += r.get("n") or 0
    for s in samples:
        if s.get("agent") in vaults:
            d = day(s["t"])
            if d is not None:
                d["ctx"].append(s["tokens"])
    for r in runs:
        if r.get("parent") not in vaults or r.get("name") not in workers:
            continue
        d = day(r["t0"])
        if d is None:
            continue
        w = d["workers"][r["name"]]
        w["sent"] += 1
        if r["name"] == "scribe":
            a, b = int(r["t0"] // 60), int((r["t1"] if r.get("t1") is not None else r["t0"]) // 60)
            if not any(a <= m <= b for m in shell.get((r["parent"], "scribe"), ())):
                w["no_check"] += 1
    out = []
    for k in sorted(days):
        d = days.pop(k)
        ctx = sorted(d.pop("ctx"))
        n = len(ctx)
        d["context"] = {"median": (ctx[n // 2] if n % 2 else (ctx[n // 2 - 1] + ctx[n // 2]) / 2) if n else None,
                        "largest": ctx[-1] if n else None}
        out.append(d)
    return {"workers": workers, "days": out}


def figures(rows, rec, samples, token_weights, model_weights, now, tz, week_start, frm=None, to=None, goals=(),
            upgrades=(), trials=(), fleet=(), turns=(), marked=(), halts=()):
    """The Efficiency document. rows: the ledger's rows (dicts); rec: efficiency_records.read(); samples: the meter's
    readings [(t, used_pct, resets_at)]; week_start: this week's start (the meter's). frm/to bound the agents' table and
    the days (None: everything kept). fleet: the agents that serve every task (the vault, the orchestrator, the
    inspector), measured against the whole fleet's requirements and tasks done; the vault's own chores are among them,
    so they count once. Every figure is computed here; nothing is stored. halts (V20, H5): the owner's halted spans
    ([{from, to}], halt_source.spans): a turn begun inside one is not a wake-up, and a release's days live leave them
    out."""
    fleet = set(fleet or ())
    halts = list(halts or ())
    turns = [t for t in turns or () if not halt_source.inside(halts, t["t0"])]

    def mine(name, x):
        return name in fleet or x["agent"] == name
    lo = frm if frm is not None else float("-inf")
    hi = to if to is not None else float("inf")
    wt = [(r, weigh(r, token_weights, model_weights), r["minute"] * 60.0) for r in rows]
    proven = [(_day_start(p["day"], tz), p) for p in rec.get("proven", [])]
    done = [(_day_start(x["day"], tz), x) for x in rec.get("tasks_done", [])]
    mistakes = rec.get("mistakes", [])

    def span(a, b):
        w = sum(x for _, x, t in wt if a <= t < b)
        n = sum(p["n"] for t, p in proven if a <= t < b)
        k = sum(1 for t, _ in done if a <= t < b)
        return {"weighted": w, "proven": n, "tasks": k, "per_req": _per(w, n), "per_task": _per(w, k)}

    # the fit and the residual (K1)
    def fleet_between(a, b):
        return sum(x for _, x, t in wt if a < t <= b)
    f = fit(intervals(sorted(samples), fleet_between, marked))

    this, last = span(week_start, now + 1), span(week_start - WEEK_S, week_start)
    for h in (this, last):
        h["share"] = share_of_week(h["per_req"], f) if h["per_req"] is not None else None
    change = (this["per_req"] / last["per_req"] - 1) if this["per_req"] and last["per_req"] else None

    blind = tokenless(rows)          # v17.8 (K1): the calls whose hour recorded no tokens
    in_range = [(r, x, t) for r, x, t in wt if lo <= t < hi]
    by_day = {}
    for r, x, t in in_range:
        day = by_day.setdefault(_days(t, tz), {})
        day[r["activity"]] = day.get(r["activity"], 0) + x
    # v19.2 (A8): a day holding a marked minute is incomplete: its figures leave out what the ledger fault wrote, and the
    # true use of those minutes is lost; a chart says so instead of showing a quiet day
    incomplete = sorted({_days(m * 60.0, tz) for m in marked or () if lo <= m * 60.0 < hi})
    for k in incomplete:
        by_day.setdefault(k, {})
    days = [dict({"day": k, "by": v}, **({"incomplete": True} if k in incomplete else {})) for k, v in sorted(by_day.items())]

    # v17.2 (K1): each activity by agent over the window, its subagents and its days; per activity and day it sums to `days`
    activity_by_agent = {}
    for r, x, t in in_range:
        a = activity_by_agent.setdefault(r["activity"], {}).setdefault(r["agent"], {"weighted": 0, "subs": {}, "days": {}})
        a["weighted"] += x
        if r["sub"]:
            a["subs"][r["sub"]] = a["subs"].get(r["sub"], 0) + x
        dd = _days(t, tz)
        a["days"][dd] = a["days"].get(dd, 0) + x

    # agents, and a trade's subagents by type
    agents = {}
    for r, x, t in in_range:
        a = agents.setdefault(r["agent"], {"agent": r["agent"], "weighted": 0, "rework": 0, "overhead": 0, "models": {},
                                           "subs": {}, "weeks": {}, "calls": 0, "blind": 0})
        a["weighted"] += x
        a["calls"] += r.get("calls") or 0
        a["blind"] += (r.get("calls") or 0) if id(r) in blind else 0
        a["rework"] += x if r["activity"] == "rework" else 0
        a["overhead"] += x if not r["task"] else 0
        wk = int((t - week_start) // WEEK_S)
        a["weeks"][wk] = a["weeks"].get(wk, 0) + x
        if r["sub"]:
            s = a["subs"].setdefault(r["sub"], {"sub": r["sub"], "weighted": 0, "models": {}, "activities": {}})
            s["weighted"] += x
            s["models"][r["model"]] = s["models"].get(r["model"], 0) + x
            s["activities"][r["activity"]] = s["activities"].get(r["activity"], 0) + x
        else:
            a["models"][r["model"]] = a["models"].get(r["model"], 0) + x
    out_agents = []
    top = lambda m: max(m.items(), key=lambda kv: kv[1])[0] if m else None  # noqa: E731
    for name, a in sorted(agents.items()):
        n = sum(p["n"] for t, p in proven if mine(name, p) and lo <= t < hi)
        k = sum(1 for t, x in done if mine(name, x) and lo <= t < hi)
        own = [m for m in mistakes if m["agent"] == name and (m["t"] is None or lo <= m["t"] < hi)]
        kinds = {}
        for m in own:
            kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
        weeks = []
        for wk in sorted(a["weeks"]):
            ws = week_start + wk * WEEK_S
            pn = sum(p["n"] for t, p in proven if mine(name, p) and ws <= t < ws + WEEK_S)
            weeks.append({"week": _days(ws, tz), "per_req": _per(a["weeks"][wk], pn)})
        subs = []
        for sname, s in sorted(a["subs"].items()):
            sk = {}
            for m in own:
                if m["sub"] == sname:
                    sk[m["kind"]] = sk.get(m["kind"], 0) + 1
            subs.append({"sub": sname, "model": top(s["models"]), "weighted": s["weighted"], "per_req": _per(s["weighted"], n),
                         "activities": s["activities"], "mistakes": sk})
        out_agents.append({"agent": name, "model": top(a["models"]) or (subs[0]["model"] if subs else None),
                           "weighted": a["weighted"], "tasks": k, "proven": n, "per_req": _per(a["weighted"], n),
                           "per_task": _per(a["weighted"], k), "rework_share": _per(a["rework"], a["weighted"]),
                           "overhead_share": _per(a["overhead"], a["weighted"]), "mistakes": kinds,
                           "mistakes_per_10": (10.0 * len(own) / k) if k else None, "weeks": weeks, "subs": subs,
                           "fleet": name in fleet, "undercounted": _undercounted(a["calls"], a["blind"])})

    # model changes, with the weeks either side
    seen, models = {}, []
    for r, x, t in sorted(wt, key=lambda z: z[2]):
        key = (r["agent"], r["sub"])
        if not r["model"]:
            continue
        if key in seen and seen[key] != r["model"]:
            models.append({"agent": r["agent"], "sub": r["sub"], "from": seen[key], "to": r["model"], "t": t,
                           "day": _days(t, tz)})
        seen[key] = r["model"]
    for i, ch in enumerate(models):
        nxt = next((c["t"] for c in models[i + 1:] if (c["agent"], c["sub"]) == (ch["agent"], ch["sub"])), float("inf"))
        prev = max([c["t"] for c in models[:i] if (c["agent"], c["sub"]) == (ch["agent"], ch["sub"])] or [float("-inf")])

        def side(a, b, agent=ch["agent"], sub=ch["sub"]):
            w = sum(x for r, x, t in wt if r["agent"] == agent and (not sub or r["sub"] == sub) and a <= t < b)
            rw = sum(x for r, x, t in wt if r["agent"] == agent and (not sub or r["sub"] == sub) and a <= t < b
                     and r["activity"] == "rework")
            n = sum(p["n"] for t, p in proven if mine(agent, p) and a <= t < b)
            k = sum(1 for t, x in done if mine(agent, x) and a <= t < b)
            m = sum(1 for x in mistakes if x["agent"] == agent and (not sub or x["sub"] == sub) and x["t"] is not None
                    and a <= x["t"] < b)
            return {"proven": n, "per_req": _per(w, n), "rework_share": _per(rw, w), "mistakes_per_10": (10.0 * m / k) if k else None}
        # requirements and tasks are placed by day: the sides split at the start of the change's day
        at = _day_start(ch["day"], tz)
        ch["before"], ch["after"] = side(prev, at), side(at, nxt)
        ch["verdict"] = None if min(ch["before"]["proven"], ch["after"]["proven"]) >= JUDGE_MIN else "not enough to judge yet"

    # startup: per session start, and starts per day
    st, starts_day = {}, {}
    for r, x, t in in_range:
        if r["activity"] == "startup":
            s = st.setdefault(r["agent"], [0, 0])
            s[0] += x
            s[1] += r["starts"]
            if r["starts"]:
                dd = _days(t, tz)
                starts_day[dd] = starts_day.get(dd, 0) + r["starts"]
    startup = [{"agent": a, "starts": s[1], "per_start": s[0] / s[1]} for a, s in sorted(st.items()) if s[1]]

    # the residual, by week: the meter's points in the week minus the fit's share for the fleet's tokens
    res_weeks = []
    weeks = sorted({w for _, _, w in samples})
    for wk in weeks:
        pts = sorted((t, u) for t, u, w in samples if w == wk)
        if len(pts) < 2:
            continue
        r = residual(pts[-1][1] - pts[0][1], fleet_between(pts[0][0], pts[-1][0]), f)
        if r is not None:
            res_weeks.append(dict(r, week=_days(wk - WEEK_S, tz)))

    # per phase and per kit release
    def window(a_day, b_day):
        a = _day_start(a_day, tz)
        b = _day_start(b_day, tz) + DAY_S if b_day else now + 1
        return span(a, b)
    phases = []
    for g in goals:
        if not g.get("started"):
            continue
        p = window(g["started"], g.get("accomplished"))
        de = g.get("design") or {}           # v17.1 (K1): the Roadmap card's design score, frozen at accomplished
        phases.append({"goal": g["id"], "phase": g.get("phase"), "per_req": p["per_req"], "per_task": p["per_task"],
                       "proven": p["proven"], "requirements": g.get("req_total"), "gaps_build": de.get("build"),
                       "gaps_review": de.get("review"), "gaps_per_req": de.get("per_req"),
                       "frozen": bool(de.get("frozen")), "backfilled": de.get("backfilled") or 0})
    releases = release_rows(upgrades, wt, proven, done, mistakes, rec.get("gaps") or [], fleet, now, tz, blind, halts)
    # v17.9 (K3): the wake-ups that did nothing, over the window, and each release's share of them
    in_turns = [t for t in turns if lo <= t["t0"] < hi]
    wake = wakeups(in_turns, [r for r, _, t in in_range], {a["agent"]: a["undercounted"] for a in out_agents},
                   token_weights, model_weights)
    for a in out_agents:
        a["wakeups"] = wake["agents"].get(a["agent"])
    for row in releases:
        cost = sum(t["w"] for t in turns if not t["did"] and row["t0"] <= t["t0"] < row["t1"])
        row["nothing_share"] = _per(cost, row["weighted"]) if row["undercounted"] is None else None
    return {"weights": weights_text(token_weights, model_weights), "approximate": approximate(rec, tz),
            "fit": f, "headline": {"this": this, "last": last, "change": change}, "days": days, "agents": out_agents,
            "models": models, "startup": startup, "starts_by_day": [{"day": k, "n": v} for k, v in sorted(starts_day.items())],
            "residual": res_weeks, "phases": phases, "releases": releases, "trials": list(trials),
            "activity_by_agent": activity_by_agent, "wakeups": wake,
            "task_line": task_line(in_range, [(t, x) for t, x in done if lo <= t < hi], blind, upgrades, tz),
            "fleet_measured": sorted(fleet), "incomplete_days": incomplete}


# ------------------------------------------------------------------ v17.2 (K2): tokens per release
def _install_time(u, tz):
    """When a release came into force: an install's own time (the record's `at`, UTC), by the timestamp, so two
    installs on one day each get their window; a backfilled install, or a vault note, at the start of its day."""
    if u.get("source") == "install" and u.get("at") and not u.get("backfilled"):
        try:
            return datetime.datetime.strptime(u["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            pass
    return _day_start(u["d"], tz)


def _shares(by, total):
    return {a: w / total for a, w in sorted(by.items())} if total else {}


def release_rows(upgrades, wt, proven, done, mistakes, gaps, fleet, now, tz, blind=frozenset(), halts=()):
    """One row per install in the installs record (the upgrades whose source is "install"); the vault's notes when there
    is none. A row runs from its install to the next one's (to now for the current one). -> rows, oldest first:
    {release, carried, t0, t1, days, short, current, weighted, proven, tasks, per_req, per_task, by_activity,
    rework_share, overhead_share, gaps_build, gaps_per_req, by_agent, change, undercounted}. blind: the ids of the
    rows whose calls had no tokens (tokenless); undercounted is their share of the window's calls, None for none. Requirements and tasks are placed by
    day (their records carry a day), so a window under a day counts those of its day only if it holds the day's start."""
    ups = [u for u in upgrades if u.get("d")]
    if any(u.get("source") == "install" for u in ups):
        ups = [u for u in ups if u.get("source") == "install"]
    rel = sorted(({"release": u["short"], "t0": _install_time(u, tz),
                   "carried": [c["release"] for c in u.get("carried") or []]} for u in ups),
                 key=lambda u: (u["t0"], release_key(u["release"])))     # one day's notes in release order
    out, prev = [], None
    for i, u in enumerate(rel):
        a, b = u["t0"], rel[i + 1]["t0"] if i + 1 < len(rel) else now
        rows = [(r, x) for r, x, t in wt if a <= t < b]
        w = sum(x for _, x in rows)
        n = sum(p["n"] for t, p in proven if a <= t < b)
        k = sum(1 for t, _ in done if a <= t < b)
        by, rework, overhead, agents, calls, nb = {}, 0, 0, {}, 0, 0
        for r, x in rows:
            c = r.get("calls") or 0
            calls += c
            nb += c if id(r) in blind else 0
            by[r["activity"]] = by.get(r["activity"], 0) + x
            rework += x if r["activity"] == "rework" else 0
            overhead += x if not r["task"] else 0
            g = agents.setdefault(r["agent"], {"agent": r["agent"], "weighted": 0, "by": {}, "rework": 0, "overhead": 0,
                                               "calls": 0, "blind": 0})
            g["weighted"] += x
            g["calls"] += c
            g["blind"] += c if id(r) in blind else 0
            g["by"][r["activity"]] = g["by"].get(r["activity"], 0) + x
            g["rework"] += x if r["activity"] == "rework" else 0
            g["overhead"] += x if not r["task"] else 0
        by_agent = []
        for name, g in sorted(agents.items()):
            mine = lambda p: name in fleet or p["agent"] == name  # noqa: E731
            gn = sum(p["n"] for t, p in proven if a <= t < b and mine(p))
            gk = sum(1 for t, x in done if a <= t < b and mine(x))
            by_agent.append({"agent": name, "weighted": g["weighted"], "proven": gn, "tasks": gk,
                             "per_req": _per(g["weighted"], gn), "per_task": _per(g["weighted"], gk),
                             "by_activity": _shares(g["by"], g["weighted"]), "rework_share": _per(g["rework"], g["weighted"]),
                             "overhead_share": _per(g["overhead"], g["weighted"]),
                             "undercounted": _undercounted(g["calls"], g["blind"])})
        gaps_build = sum(1 for t, _, found, _, back in gaps if found == "build" and not back and a <= t < b)
        halted = halt_source.overlap(halts, a, b)      # V20 (H5): a halted day is not a day live
        days = (b - a - halted) / DAY_S
        row = {"release": u["release"], "carried": u["carried"], "t0": a, "t1": b, "days": round(days, 2),
               "halted_days": round(halted / DAY_S, 2),
               "short": days < 1, "current": i == len(rel) - 1, "weighted": w, "proven": n, "tasks": k,
               "per_req": _per(w, n), "per_task": _per(w, k), "by_activity": _shares(by, w),
               "rework_share": _per(rework, w), "overhead_share": _per(overhead, w), "gaps_build": gaps_build,
               "gaps_per_req": _per(gaps_build, n), "by_agent": by_agent, "change": None,
               "undercounted": _undercounted(calls, nb)}
        if prev is not None and min(prev["proven"], n) >= JUDGE_MIN and prev["per_req"] and row["per_req"] is not None:
            row["change"] = row["per_req"] / prev["per_req"] - 1
        out.append(row)
        prev = row
    return out


# ------------------------------------------------------------------ what a phase will cost (K7)
NO_FIGURE = "no figure yet (no requirement proven since the ledger began)"


def estimate(n, weeks, f):
    """n: a goal's requirements (None: its tasks are not written yet); weeks: the last four complete weeks'
    [(weighted, proven)]; f: the fit. -> {label: "estimate", n, per_req, tokens, range: [lo, hi], share_pct, weeks} or
    {label, text} when there is nothing to price. The range is n times the weekly spread of tokens per requirement."""
    if n is None:
        return {"label": "estimate", "text": "not broken down yet"}
    w = sum(x for x, _ in weeks)
    p = sum(k for _, k in weeks)
    if not p or not w:            # v16.6 (K1): no rate, no estimate: never a product with 0
        return {"label": "estimate", "text": NO_FIGURE}
    per = w / p
    each = [x / k for x, k in weeks if k]
    tokens = n * per
    weekly = w / len(weeks) if weeks else 0
    share = share_of_week(tokens, f)
    return {"label": "estimate", "n": n, "per_req": per, "tokens": tokens, "range": [n * min(each), n * max(each)],
            "share_pct": share["pct"] if share else None, "weeks": tokens / weekly if weekly else None}
