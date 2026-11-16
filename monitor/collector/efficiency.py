"""Token efficiency (v15): the figures the Efficiency screen shows, computed from the ledger and the records, never
stored. Pure functions here; the collector feeds them. Standard library only.

K1 · Weighted tokens
  A weighted token is each kind of token times its weight (monitor.token_weights: input 1, output 5, cache read 0.1,
  cache write 1.25, the API's price ratios as a stand-in) times the model's (monitor.model_weights: Opus 5, Sonnet 3,
  Haiku 1). Applied here, when a figure is computed: changing a weight recomputes every week that has passed.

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
import math

KINDS = ("input", "output", "cache_read", "cache_write")
KIND_NAMES = {"input": "input", "output": "output", "cache_read": "cache read", "cache_write": "cache write"}
MODELS = ("opus", "fable", "sonnet", "haiku")
MIN_READINGS = 8


def release_key(name):
    """A release's place (vN or vN.M, numeric by part), as bin/fleetkit.py's number(); (-1,) for anything else."""
    import re
    m = re.match(r"^v([0-9]{1,4})(?:\.([0-9]{1,4}))?\Z", name or "")
    return tuple(int(p) for p in m.groups() if p is not None) if m else (-1,)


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


def weigh(row, token_weights, model_weights):
    """One ledger row ({model, input, output, cache_read, cache_write} or a weighted_only row with its `w`) -> weighted
    tokens."""
    if row.get("weighted_only"):
        return row.get("w") or 0
    kinds = sum(float(token_weights.get(k, 0)) * (row.get(k) or 0) for k in KINDS)
    return kinds * model_weight(row.get("model"), model_weights)


def _num(v):
    return ("%g" % v) if isinstance(v, (int, float)) else str(v)


def weights_text(token_weights, model_weights):
    """The weights in use, as the screen names them."""
    kinds = " · ".join("%s %s" % (KIND_NAMES[k], _num(token_weights.get(k, 0))) for k in KINDS)
    mw = model_weights or {}
    models = " · ".join("%s %s" % (m.capitalize(), _num(mw[m])) for m in MODELS if m in mw)
    other = (" · other %s" % _num(mw["default"])) if "default" in mw else ""
    return "%s; %s%s" % (kinds, models, other)


def intervals(samples, fleet_between):
    """samples: [(t, used_pct, week)] meter readings in time order (week: anything naming the week, its reset time);
    fleet_between(t0, t1) -> the fleet's weighted tokens in (t0, t1]. -> [(hours, weighted tokens, Δ points)], one per
    pair of consecutive readings in the same week (a pair across a reset says nothing about the fleet)."""
    out = []
    for (t0, u0, w0), (t1, u1, w1) in zip(samples, samples[1:]):
        if w0 != w1 or t1 <= t0:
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

APPROXIMATE = [
    "Tokens go to the activity of the call before them: a request's tokens follow the last tool call made before it.",
    "A turn's orientation (reading a repository) counts as code or tests when the turn makes an edit.",
    "Tokens on a task after its first rework event (tests rejected, done not accepted, resumed after parking) are rework.",
    "Tests rejected is read from the inspector's letter about the task, whose name or subject says so.",
    "An agent's active task runs from the work package (or inspection) it received to its next letter about that task; "
    "the orchestrator's from a task's claim to the task proposed done.",
    "The meter covers the whole account: the residual is outside the fleet (design and cloud sessions).",
]


def _days(t, tz):
    import datetime
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat()


def _day_start(day, tz):
    import datetime
    y, m, d = (int(x) for x in day.split("-"))
    return datetime.datetime(y, m, d, tzinfo=tz).timestamp()


def _per(a, b):
    return a / b if b else None


def figures(rows, rec, samples, token_weights, model_weights, now, tz, week_start, frm=None, to=None, goals=(),
            upgrades=(), trials=(), fleet=()):
    """The Efficiency document. rows: the ledger's rows (dicts); rec: efficiency_records.read(); samples: the meter's
    readings [(t, used_pct, resets_at)]; week_start: this week's start (the meter's). frm/to bound the agents' table and
    the days (None: everything kept). fleet: the agents that serve every task (the vault, the orchestrator, the
    inspector), measured against the whole fleet's requirements and tasks done; the vault's own chores are among them,
    so they count once. Every figure is computed here; nothing is stored."""
    fleet = set(fleet or ())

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
    f = fit(intervals(sorted(samples), fleet_between))

    this, last = span(week_start, now + 1), span(week_start - WEEK_S, week_start)
    for h in (this, last):
        h["share"] = share_of_week(h["per_req"], f) if h["per_req"] is not None else None
    change = (this["per_req"] / last["per_req"] - 1) if this["per_req"] and last["per_req"] else None

    in_range = [(r, x, t) for r, x, t in wt if lo <= t < hi]
    by_day = {}
    for r, x, t in in_range:
        day = by_day.setdefault(_days(t, tz), {})
        day[r["activity"]] = day.get(r["activity"], 0) + x
    days = [{"day": k, "by": v} for k, v in sorted(by_day.items())]

    # agents, and a trade's subagents by type
    agents = {}
    for r, x, t in in_range:
        a = agents.setdefault(r["agent"], {"agent": r["agent"], "weighted": 0, "rework": 0, "overhead": 0, "models": {},
                                           "subs": {}, "weeks": {}})
        a["weighted"] += x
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
                           "fleet": name in fleet})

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
    rel = sorted(({"release": u["short"], "d": u["d"]} for u in upgrades if u.get("d")), key=lambda u: u["d"])
    releases = []
    for i, u in enumerate(rel):
        a = _day_start(u["d"], tz)
        b = _day_start(rel[i + 1]["d"], tz) if i + 1 < len(rel) else now + 1
        s = span(a, b)
        releases.append({"release": u["release"], "per_req": s["per_req"], "per_task": s["per_task"], "proven": s["proven"]})

    return {"weights": weights_text(token_weights, model_weights), "approximate": list(APPROXIMATE),
            "fit": f, "headline": {"this": this, "last": last, "change": change}, "days": days, "agents": out_agents,
            "models": models, "startup": startup, "starts_by_day": [{"day": k, "n": v} for k, v in sorted(starts_day.items())],
            "residual": res_weeks, "phases": phases, "releases": releases, "trials": list(trials),
            "fleet_measured": sorted(fleet)}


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
