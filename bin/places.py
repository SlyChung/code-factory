#!/usr/bin/env python3
"""places.py -- v21 (K1, K2, K5): several orders in work at once, a moving limit set by the pace, inspections first.

The base is v20.6's rule: each trade and the inspector may have one order in work. On top of that the whole factory
has extra places, which the watcher moves each turn between 0 and board.extra_places_max (unset or 0: none, and
nothing changes from v20.6):

  landing    where the week will land: the weekly reading now, plus the burn over the last board.burn_hours (the
             readings this module keeps, one a turn) carried to the reset. No reading, or no burn to go by yet
             (readings spanning less than BURN_MIN_SPAN): no landing, and no extra place.
  target     one place for each board.place_step points by which the landing falls short of the pace's ceiling
             (gate.threshold - gate.owner_reserve), never over the ceiling of places; none at or over the weekly line
             (the pace's), and none in a hold.
  places     moves to the target gently: up by one a turn at most, and only once the target has stood above the places
             for board.shortfall_minutes; down at once. It keeps no memory of a past shortfall: an empty list for a day
             builds no claim to more places later (the proportional part of a control loop with a dead band, no more).

What an extra place is: a second or later work order in work (picked or reported) for one trade, or a second or later
report the inspector rules at once. Mail, issue, answer, gap, merge and check orders, the vault, the planner and the
millwright are outside the count. Reports waiting for a verdict, past the one the inspector is on, take the places
first (one a repository: the inspector rules two reports of one repository in turn); the trades' second and later
orders get the rest, in this order: an order denied and come back, a code order whose tests are confirmed, a new tests
order (K2). A trade has one order to a repository, from its pick to its verdict (K3).

Records, beside the loop's in <tools_dir>/floor/:
  places.json     the state: places, since when the target has stood above them, the readings kept
  places.jsonl    one line at each change of places: t, places, was, used, line, ceiling, burn (points an hour),
                  landing, why; the owner tunes board.place_step and board.burn_hours from it
  place-events.jsonl  v21.7: what happened to each place (bin/placelog.py, with place-log.json beside it)
  capacity.jsonl  K5: one line at each change and at least every MEASURE_EVERY seconds: places allowed and in use, the
                  agents with an order in work, idle with work on their list, idle with none, the reports waiting

v21.5: every order a trade has a place for is worked out here, in the order to pick them (fill), so the kit can name them
all at once; how many places a trade could fill now and does not, and for how long, is kept each turn (unfilled).
Standard library only.
"""
import copy
import json
import os
import sys
import time

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import names as naming  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NOT_WORK = ("mail", "issue", "question", "gap", "merge", "met", "built", "version")   # orders outside the count
BURN_MIN_SPAN = 3600          # the readings must span this long before a burn is read from them
STATE_STALE = 600             # review 1 of #57: places older than this (five watcher turns) are none
MEASURE_EVERY = 600           # K5: the capacity record's line at least this often
RECORD_FAILED = [None]        # v21.7: why the last turn's record of the places failed, for the status file
GAP = 600                     # v21.5 (K3): a stretch longer than this with no turn (a halt, a shut gate, a stop) is not counted
SAMPLES_MAX = 400             # readings kept at most (one a turn: two minutes; six hours is 180)
CLASSES = ("a denied order back on its list", "a code order whose tests are confirmed", "a new tests order")


# ---------------------------------------------------------------- settings and records

def settings(config):
    b = config.board
    return (b.get("extra_places_max") or 0, b.get("place_step", 10), b.get("burn_hours", 6),
            b.get("shortfall_minutes", 30))


def enabled(config):
    """Whether the factory has a ceiling of extra places: unset or 0, everything is as v20.6."""
    return bool(settings(config)[0])


def multi(config, stem):
    """An agent that may hold several orders in work: a trade or the inspector, in a factory with a ceiling."""
    return enabled(config) and (config.agents.get(stem) or {}).get("type") in ("trade", "inspector")


def _folder(config):
    import floor
    return floor.folder(config)


def state_path(config):
    return os.path.join(_folder(config), "places.json")


def record_path(config):
    return os.path.join(_folder(config), "places.jsonl")


def capacity_path(config):
    return os.path.join(_folder(config), "capacity.jsonl")


def read_state(config):
    try:
        with open(state_path(config), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(config, data):
    path = state_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(_beside(config, data), h, sort_keys=True)
    os.replace(path + ".tmp", path)


def _beside(config, line):
    """v21.4 (K4): the line with `at`, its time for a person to read."""
    import localtime
    return localtime.beside(line, timezone=config.timezone)


def _append(path, line):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as h:
            h.write(json.dumps(line, sort_keys=True) + "\n")
    except OSError:
        pass                                      # a record is for reading back; nothing waits on it


def _from(h, since):
    """Moves an open record to a line's start at or before the first line of `since` (a day's slack for lines written out
    of turn): the records are never trimmed, so a reader of the last days does not read the years before them."""
    lo, hi = 0, h.seek(0, os.SEEK_END)
    while hi - lo > 65536:
        mid = (lo + hi) // 2
        h.seek(mid)
        h.readline()
        try:
            t = json.loads(h.readline()).get("t")
        except (ValueError, AttributeError):
            break
        if not isinstance(t, (int, float)):
            break
        lo, hi = (mid, hi) if t < since - 86400 else (lo, mid)
    h.seek(lo)
    if lo:
        h.readline()


def read_lines(path, since=None):
    out = []
    try:
        with open(path, "rb") as h:
            if since is not None:
                _from(h, since)
            for raw in h:
                try:
                    line = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(line, dict) and (since is None or (line.get("t") or 0) >= since):
                    out.append(line)
    except OSError:
        pass
    return out


def allowed(config, now=None):
    """The extra places the factory has now: the watcher's last turn's, never over the ceiling. Review 1 of #57:
    enforcement fails closed, so places the watcher has not worked out in STATE_STALE seconds (it stopped, or its step
    keeps raising), or a state that says no time, are none."""
    mx = settings(config)[0]
    if not mx:
        return 0
    now = time.time() if now is None else now
    st = read_state(config)
    try:
        return max(0, min(int(st.get("places") or 0), mx)) if turning(st, now) else 0
    except (TypeError, ValueError):
        return 0


def stopped(last, now):
    """v21.5: whether the watcher took no turn for longer than GAP between `last` and now (a halt, a shut gate, a stop)."""
    return last is not None and now - last > GAP


def turning(st, now=None):
    """Whether this state is of a watcher that still turns: worked out within STATE_STALE seconds, or the longer stretch
    one told to turn seldom wrote with it (fleetwatch.turns_every)."""
    now = time.time() if now is None else now
    try:
        return now - float(st["t"]) <= max(STATE_STALE, float(st.get("gap") or 0))
    except (KeyError, TypeError, ValueError):
        return False


def close(config, now=None):
    """The watcher's step raised: no extra place until a step works again (fails closed). Never raises."""
    try:
        st = read_state(config)
        now = time.time() if now is None else now
        if not st.get("record_failed"):           # v21.7: the last capacity line stands no longer (placelog.stops)
            import placelog
            _append(placelog.events_path(config), _beside(config, {"t": now, "event": "stopped", "why": "fault"}))
            st.pop("measured", None)              # ... and the next turn that works writes one
        st.update(places=0, target=0, fillable={}, t=now, gap=GAP, landing={"why": "the places cannot be worked out"},
                  record_failed=st.get("record_failed") or now)      # v21.7: no turn, so no record of one either
        _write_state(config, st)
    except Exception:
        pass


# ---------------------------------------------------------------- the landing (K1)

def _gate():
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    return usage_gate


def _week(config, now):
    ug = _gate()
    info = ug.state(config.at_root(config.gate["meter_file"]), config.gate["threshold"], now)
    week = (info.get("limits") or {}).get(ug.WEEK)
    if not week or now >= week["resets_at"]:
        return None
    return week


RESET_DROP = 5.0              # v21.3: the week's figure this many points to one under it is a reset


def _seen(config, week, now):
    """v21.3: when a reading stands from. One that says when its response came is every session's newest until a later
    response replaces it, and a factory that gets no response uses nothing: it stands now, while any agent's status
    line is still drawn (within STATE_STALE, either way: the turn's time is taken before its first passes). One that
    does not say, or one nothing writes any more, stands from when it was written, as before: a meter that stopped is
    no slow week."""
    if week.get("responded_at") is not None:
        _gate()
        import readings
        drawn = readings.last_drawn(config.at_root(config.gate["meter_file"]), now + STATE_STALE)
        if drawn is not None and now - drawn <= STATE_STALE:
            return now
    return week.get("observed_at") or now


def last_reset(window):
    """v21.3: the reading a mid-week reset shows at, or None: the first at the window's lowest figure, when that is near
    0 (under RESET_DROP), where a reset leaves the week, and the figure stood RESET_DROP over it before. No old figure
    of another session's moves it: one from before the reset is higher, and one since is no lower. Not seen, by choice:
    a reset that first reads higher than that, and a second one within the window. The burn is then v21.2's, or counts from
    the first; the figure, the gate and the pace are right all the same. Only the readings that say when their response
    came, after the last that does not, can show one: any others may be two sessions' old figures, in turn."""
    n = max((i + 1 for i, s in enumerate(window) if len(s) < 4 or s[3] is None), default=0)
    at = min(range(n, len(window)), key=lambda i: window[i][1], default=0)         # the first of the lowest
    low = window[at][1]
    return window[at] if at and low < RESET_DROP and max(s[1] for s in window[:at]) - low >= RESET_DROP else None


def points_a_second(window, seen, used):
    """The burn: the figure now less the window's first, over the time between, as v21.2. v21.3: or, when it is more,
    the same from the last mid-week reset, over BURN_MIN_SPAN at least, so what is used after a reset is not hidden
    behind the figure before it. window: [[seen, used, resets_at, responded_at]], in time order."""
    burn, reset = max(0.0, used - window[0][1]) / (seen - window[0][0]), last_reset(window)
    return burn if reset is None else max(burn, (used - reset[1]) / max(seen - reset[0], BURN_MIN_SPAN))


def keep_reading(config, st, now):
    """One reading a turn into the state's samples [[seen, used, resets_at, responded_at]] (_seen;
    responded_at None where it does not say), of this week only, the last board.burn_hours (and an hour more) kept."""
    hours = settings(config)[2]
    week = _week(config, now)
    samples = [s for s in st.get("samples") or [] if isinstance(s, list) and len(s) in (3, 4)]
    if week is not None:
        ug = _gate()
        samples = [s for s in samples if ug.same_window(s[2], week["resets_at"])]
        seen = _seen(config, week, now)
        if not samples or seen > samples[-1][0]:
            samples.append([seen, week["used_percentage"], week["resets_at"], week.get("responded_at")])
    samples = [s for s in samples if s[0] >= now - hours * 3600 - 3600][-SAMPLES_MAX:]
    st["samples"] = samples
    return samples


def landing(config, now, samples=None):
    """-> ({used, line, ceiling, holding, burn (points an hour), landing, hours_left}, None) or (None, why)."""
    week = _week(config, now)
    if week is None:
        return None, "no weekly reading"
    import fleetwatch
    try:
        pace = fleetwatch.pace_now(config, now)
    except Exception:
        pace = {"line": None, "holding": False,
                "ceiling": config.gate["threshold"] - config.gate.get("owner_reserve", 0)}
    hours = settings(config)[2]
    ug = _gate()
    seen, used = _seen(config, week, now), week["used_percentage"]
    window = [s for s in (samples if samples is not None else read_state(config).get("samples") or [])
              if ug.same_window(s[2], week["resets_at"]) and now - hours * 3600 <= s[0] <= seen]
    if not window or seen - min(s[0] for s in window) < BURN_MIN_SPAN:
        return None, "no burn to go by yet (the readings span under %d min)" % (BURN_MIN_SPAN // 60)
    burn = points_a_second(sorted(window, key=lambda s: s[0]), seen, used)
    left = max(0.0, week["resets_at"] - now)
    return {"used": used, "line": pace.get("line"), "ceiling": pace.get("ceiling"), "holding": bool(pace.get("holding")),
            "burn": round(burn * 3600, 3), "landing": round(used + burn * left, 2),
            "hours_left": round(left / 3600, 1)}, None


def target(config, land):
    """The places the landing gives, before the gentle move: 0 with no landing, at or over the weekly line, or in a
    hold; else one for each board.place_step points short of the ceiling, never over board.extra_places_max."""
    mx, step, _, _ = settings(config)
    if not mx or land is None or land["holding"]:
        return 0
    if land["line"] is not None and land["used"] >= land["line"]:
        return 0
    short = (land["ceiling"] or 0) - land["landing"]
    if short <= 0:
        return 0
    return min(mx, int(short // step))


def _demand(config, rec):
    """v22.3 (K2): -> (the record read, the extra places goal work could fill now, or None: no phase has lists)."""
    import board
    import closing
    if rec is None and board.exists(config.vault_dir):
        rec = board.load(config.vault_dir)
    return rec, None if rec is None else closing.demand(config, rec)


def waited(config, since, now):
    """The seconds a shortfall has stood, the halted spans left out (the rulings of 2026-12-10 evening, 2: a clock that
    waits reads halt.elapsed); the wall clock where the halt record cannot be read."""
    try:
        import halt
        return halt.elapsed(config, since, now)
    except Exception:
        return now - since


def step(config, now=None, rec=None):
    """The watcher's turn: keep a reading, work out the landing and move the places. -> [(stem, what)], a line when
    the places changed ("not: ..." otherwise). Writes the K5 measure too."""
    now = time.time() if now is None else now
    mx, _, _, hold = settings(config)
    st = read_state(config)
    samples = keep_reading(config, st, now)
    land, why = landing(config, now, samples)
    want = target(config, land)

    def kept(name):
        try:
            return max(0, min(int(st.get(name) or 0), mx))
        except (TypeError, ValueError):
            return 0
    held_to, before, cap = want, kept("places"), None
    was = kept("paced") if "paced" in st else before
    new = was
    if want < was:
        new, st["short_since"] = want, None                       # down at once
    elif want > was:
        since = st.get("short_since")
        if since is None or since > now:
            since = st["short_since"] = now
        if waited(config, since, now) >= hold * 60:               # a halt is no shortfall held (halt.elapsed)
            new = was + 1                                         # up by one a turn, once the shortfall has held
    else:
        st["short_since"] = None
    if mx:                                                        # v22.3 (K2): and no more than goal work could fill now
        rec, cap = _demand(config, rec)
    st.pop("paced", None)
    if cap is not None:
        st["paced"], new, want = new, min(new, cap), min(want, cap)
    st["demand"] = cap
    st["places"], st["t"], st["gap"] = new, now, GAP
    st["landing"] = land if land is not None else {"why": why}
    st["target"], st["max"] = want, mx                            # v21.5 (K4): the ceiling the watcher goes by now
    st["board"] = {k: v for k, v in config.board.items()          # v21.7: and the board's other settings, but board.may
                   if v is None or isinstance(v, (bool, int, float, str))}      # (a table) and any JSON cannot write
    st["agents"] = {s: a["type"] for s, a in config.agents.items() if a.get("type") in ("trade", "inspector")}
    st["spaces"] = config.spaces                                  # v2.0.0 (part 2, K1): an order's space, by them too
    import fleetwatch
    st["holding"] = bool(fleetwatch.pace_holds(config, now))      # ... and the pace it goes by
    rec = _fillable(config, st, new, now, rec)                    # v21.5 (K3)
    _write_state(config, st)
    record_failed = None
    try:                                          # v21.7: what happened to each place since the last turn, on its record
        import placelog
        log = placelog.follow(config, st, now)
    except Exception as problem:
        log, record_failed = None, problem        # a record: a turn never waits on it, and the turn says so
    if (record_failed is None) != (st.get("record_failed") is None):      # since when, for the Places screen
        st["record_failed"] = None if record_failed is None else now
        _write_state(config, st)
    out = _name_unfilled(config, st, now)
    if record_failed is not None:
        out.append(("*", "the places' record failed: %s" % type(record_failed).__name__))
    RECORD_FAILED[0] = record_failed
    if new != before:
        line = {"t": now, "places": new, "was": before, "target": want, "why": why if land is None else (
            "goal work could fill %d" % cap if cap is not None and new == cap < st["paced"] else "the landing reaches the ceiling" if held_to == 0 and land else "the landing short by %s points" % round(
                (land["ceiling"] or 0) - land["landing"], 1))}
        for k in ("used", "line", "ceiling", "burn", "landing", "hours_left"):
            line[k] = (land or {}).get(k)
        _append(record_path(config), _beside(config, line))
        out.append(("*", "extra places %d -> %d (%s)" % (before, new, line["why"])))
    elif mx:
        out.append(("*", "not: extra places %d (target %d%s)" % (new, want, "; " + why if not land else
                                                                 "; goal work could fill %d" % cap if want < held_to else "")))
    try:
        measure(config, now, rec, new, changed=new != before, log=log)
    except Exception:
        pass                                      # the measure is a record; a turn never waits on it
    return out


# ---------------------------------------------------------------- what is in work (K2, K3)

def repo_of(rec, o):
    """The repository an order works in: its `repo` (a merge order's, or one of an owner's chore), else that of its copy, else its
    task's `component`; None: not known, which counts as every repository."""
    if o.get("repo") or o.get("copy"):
        return o.get("repo") or o["copy"]["space"]
    t = rec.tasks.get(o.get("task") or "") or {}
    name = (t.get("front") or {}).get("component")
    return None if name == "owner" else name or None         # v2.0.0: an owner's chore, whose run a trade asks for


def is_work(o):
    return o.get("kind") not in NOT_WORK


def in_work(rec, stem):
    """The agent's work orders from its pick to its verdict: picked or reported. -> [order]"""
    return sorted((o for o in rec.orders.values() if o.get("agent") == stem and is_work(o)
                   and o.get("status") in ("picked", "reported")), key=lambda o: naming.sort_key(o["id"]))


def busy(rec, stem):
    """Everything the agent has in work: any order of its own picked, and its work orders reported."""
    return sorted((o for o in rec.orders.values() if o.get("agent") == stem and (
        o.get("status") == "picked" or (o.get("status") == "reported" and is_work(o)))), key=lambda o: naming.sort_key(o["id"]))


def to_rule(rec):
    """The reports waiting for the inspector's verdict."""
    return sorted((o for o in rec.orders.values() if o.get("status") == "reported"), key=lambda o: naming.sort_key(o["id"]))


def at_once(rec, orders):
    """How many of these may be in work at once: one to a repository (an unknown repository is all of them), or, where each has a copy of its
    own (v2.0.0, part 3), as many as its space takes."""
    by = {}
    for o in orders:
        by.setdefault(repo_of(rec, o), []).append(o)
    return sum(min([len(those)] + [o["copy"].get("at_once") or 1 for o in those]) if repo and all(o.get("copy") for o in those) else 1
               for repo, those in by.items())


def clash(rec, o, others):
    """The first of `others` in the same repository as `o` (either not known: every repository), or None. v2.0.0 (part 3): a space whose
    orders each work in a copy of their own takes orders_at_once of them, from the pick to the merge, so one confirmed and not yet merged
    counts too; `at_once` on a copy is the setting at its pick."""
    r = repo_of(rec, o)
    if r is not None:
        there = [x for x in others if x["id"] != o["id"] and repo_of(rec, x) in (None, r)]
        merging = [x for x in rec.orders.values() if o.get("status") != "reported" and x.get("status") == "confirmed" and x["id"] != o["id"] and repo_of(rec, x) == r]
        there += [x for x in merging if x["id"] not in {y["id"] for y in there}]
        if there and all(x.get("copy") for x in there):
            most = min(x["copy"].get("at_once") or 1 for x in there)
            red = [x for x in there if x.get("status") == "confirmed" and (x.get("merge") or {}).get("red")]
            # those that wait because the space's branch is red leave a place for the order that puts it right
            return there[0] if len(there) - len(red) + min(len(red), most - 1) >= most else None
    for x in others:
        if x["id"] == o["id"]:
            continue
        rx = repo_of(rec, x)
        if r is None or rx is None or rx == r:
            return x
    return None


def order_class(rec, o):
    """K2: 0 an order denied and come back; 1 a code order whose tests are confirmed; 2 a new tests order (or any
    other)."""
    import board
    import score
    if score.denied_back(o):                          # or one its merge sent back (v2.0.0, part 3)
        return 0
    if o.get("kind") == "code" or board.phase_of(o) == "code":
        return 1
    return 2


def trades(config):
    return sorted(s for s, a in config.agents.items() if a.get("type") == "trade")


def inspectors(config):
    return sorted(s for s, a in config.agents.items() if a.get("type") == "inspector")


def pickable(rec, stem):
    """A trade's open work orders it could take now: nothing unresolved, its repository free of its own orders, and none on
    the punch list of a phase being checked (v22.3, K6)."""
    import board
    import closing
    mine, st = in_work(rec, stem), closing.of(rec)
    return [o for o in sorted(rec.orders.values(), key=lambda o: naming.sort_key(o["id"]))
            if o.get("agent") == stem and o.get("status") == "open" and is_work(o) and not board.unresolved(rec, o)
            and clash(rec, o, mine) is None and not (st.on and st.still(o.get("task"), o))]


def share(config, rec, places=None, now=None):
    """How the places split now. -> {places, inspector, trades, waiting, trades_used, used, lent}. v21.2 (K2): a
    ruling takes no place of its own; a reported order keeps the place it was picked on, lent to the inspector
    (lent: the trades' reports waiting), so every extra place is the trades' (inspector stays 0, for old readers)."""
    places = allowed(config, now) if places is None else places
    waiting = to_rule(rec)
    used = sum(max(0, len(in_work(rec, t)) - 1) for t in trades(config))
    return {"places": places, "inspector": 0, "trades": places, "waiting": len(waiting),
            "trades_used": used, "used": used, "lent": len([o for o in waiting if is_work(o)])}


def rulings_limit(config):
    """v21.2 (K2): the most reports the inspector rules at once, in a factory with extra places; one, as v20.6, without.
    v22.2 (K2): no fixed number: every place holding a report, up to rulings_cap."""
    return rulings_cap(config)[0]


def rulings_cap(config):
    """v22.2 (K2): -> (the most reports ruled at once, why no more): a number the owner has written
    (board.inspector_rulings), never past what the CLI runs at once in one session (factory_config.cli_subagents), each
    report's order-inspector and its helpers counted."""
    import factory_config
    if not enabled(config):
        return 1, "a factory without extra places rules one at a time"
    limits = (getattr(config, "subagent_limits", None) or {}).get("inspector") or factory_config.SUBAGENT_LIMITS
    each = 1 + limits["concurrent"]
    most = factory_config.cli_subagents()
    fit, written = max(1, most // each), config.board.get("inspector_rulings")
    if written and written <= fit:
        return written, "board.inspector_rulings is %d" % written
    return fit, "Claude Code runs %d subagents at once here, and a ruling takes up to %d" % (most, each)


def to_rule_now(config, rec, stem=None, now=None):
    """v21.2 (K2): -> (the reports the inspector is to rule now, how many are queued past its limit, the rest). Up to
    rulings_limit at once, one to a repository (an unknown repository is every repository) or, where each has a copy of its own, as many as
    the space takes, the longest waiting first;
    the rest wait their turn: a second report of a repository told is ruled after it, and a report of a repository past
    the limit is queued, its place parked (counted by repository, as the inspector rules them)."""
    waiting = [o for o in to_rule(rec) if stem is None or o.get("agent") != stem or o.get("kind") == "met"]
    import closing                                # v22.3 (K2): goal work's reports first, then as before
    waiting.sort(key=lambda o: (closing.report_key(config, rec, o, now), naming.sort_key(o["id"])))
    limit, first = rulings_limit(config), []
    for o in waiting:
        if len(first) >= limit:
            break
        if clash(rec, o, first) is None:
            first.append(o)
    rest = [o for o in waiting if o not in first]
    queued = max(0, at_once(rec, waiting) - len(first))
    return first, queued, rest


def refusal(config, rec, stem, oid, places=None, now=None, aside=None):
    """K2, K3: why a trade's pick of a work order needs what it may not have, or None. One order to a repository; a
    denial back on its list worked first; a second or later order only on a free extra place, the reports waiting
    served first and the trades' orders in K2's order. aside: the trades no place is kept for (set_aside)."""
    o = rec.orders.get(oid)
    if o is None or not is_work(o):
        return None
    mine = [x for x in in_work(rec, stem) if x["id"] != oid]
    other = clash(rec, o, mine)
    if other is not None:
        if repo_of(rec, o) is None:
            return ("one order to a repository: %s's task names no repository, which counts as every repository, "
                    "and %s is in work until its verdict" % (oid, other["id"]))
        if other.get("copy"):                     # v2.0.0 (part 3)
            return "%s takes %d order%s at once, from the pick to the merge (spaces.%s.orders_at_once): %s is %s" % (
                repo_of(rec, other), other["copy"].get("at_once") or 1, "" if other["copy"].get("at_once") == 1 else "s", repo_of(rec, other), other["id"],
                "being merged" if other["status"] == "confirmed" else "in work")
        return ("one order to a repository: %s is in work in %s until its verdict"
                % (other["id"], repo_of(rec, other) or "every repository (its task names none)"))
    import closing
    import score
    tier = closing.tier(rec, o)                   # v22.3 (K2): goal work first; each rule below holds within one list
    back = [x for x in mine if x["status"] == "picked" and order_class(rec, x) == 0 and closing.tier(rec, x) <= tier]
    if back:                                      # v21.2 (K2): a denial back in work is worked before any new pick
        return ("%s was denied and is back in work on its place: work it and report it again before a new pick"
                % back[0]["id"])
    why = closing.refusal(config, rec, stem, o, now)
    if why:
        return why
    cls = order_class(rec, o)
    others = [x for x in pickable(rec, stem) if x["id"] != oid and closing.tier(rec, x) == tier and not closing.waits(config, rec, x, now)]
    if score.on(config):                          # v21.2 (K1): a denial first, as v21; then the higher score
        first = [x for x in others if order_class(rec, x) == 0 < cls]
        if first:
            return "%s comes first: %s" % (first[0]["id"], CLASSES[0])
        why = score.refusal(config, rec, stem, oid, now)
        if why:
            return why
    else:
        first = [x for x in others if order_class(rec, x) < cls]
        if first:
            return "%s comes first: %s" % (first[0]["id"], CLASSES[order_class(rec, first[0])])
    if not mine:
        return None
    sh = share(config, rec, places, now)
    free = sh["trades"] - sh["trades_used"]
    if free <= 0:
        return holds(config, rec, sh, now)
    ahead = kept_for(config, rec, stem, o, set_aside(config) if aside is None else aside, now)
    if len(ahead) >= free:
        return ("the %s free extra place%s %s kept for %s (%s, on %s's list)" % (
            free, "" if free == 1 else "s", "is" if free == 1 else "are", ahead[0]["id"],
            ahead_words(config, rec, ahead[0]), ahead[0].get("agent")))
    return None


def set_aside(config):
    """v21.5: the trades the loop's last pass named no order to, so no place is kept for one: past its context's
    threshold with orders in work, or its session down."""
    import theloop
    return theloop.read_state(config).get("aside") or ()


def kept_for(config, rec, stem, o, aside=(), now=None):
    """The orders on other trades' lists, each beside an order in work (so needing an extra place), that a free extra
    place is kept for ahead of `o`: v21, a lower order class; v21.2 (K1) with the score on, a denial back on its list,
    or a higher score across the factory, the highest first. v21.5: a place is kept only for what its pick would allow: none for a trade in `aside`, which can take
    none now, or with a denial back in work, worked first; one alone for a denial back on its list; one between two
    orders of one trade in one repository."""
    import closing
    import score
    cls, tier = order_class(rec, o), closing.tier(rec, o)
    scores = score.table(config, rec) if score.on(config) else {}

    def may(t):
        working, found = in_work(rec, t), may_pick(config, rec, t, now)
        found = [x for x in found if closing.tier(rec, x) == min(closing.tier(rec, y) for y in found)]
        if not working or not found or [x for x in working if x["status"] == "picked" and order_class(rec, x) == 0
                                        and closing.tier(rec, x) <= closing.tier(rec, found[0])]:
            return []
        denied = [x for x in found if order_class(rec, x) == 0]
        return [min(denied, key=lambda x: pick_key(config, rec, scores, x))] if denied else found

    others = [x for t in trades(config) if t != stem and t not in aside for x in may(t)]

    def one_each(orders):
        kept = []
        for x in orders:
            if clash(rec, x, in_work(rec, x.get("agent")) + [k for k in kept if k.get("agent") == x.get("agent")]) is None:
                kept.append(begun(config, rec, x))
        return [rec.orders[k["id"]] for k in kept]

    goals = sorted((x for x in others if closing.tier(rec, x) < tier), key=lambda x: pick_key(config, rec, scores, x))
    others = [x for x in others if closing.tier(rec, x) == tier]
    if not score.on(config):
        return one_each(goals + [x for x in others if order_class(rec, x) < cls])
    mine = (scores.get(o["id"]) or {}).get("total")
    denied = [x for x in others if order_class(rec, x) == 0 < cls]
    higher = [x for x in others if x["id"] in scores and mine is not None and scores[x["id"]]["total"] > mine]
    return one_each(goals + denied + sorted((x for x in higher if x not in denied),
                                            key=lambda x: score.sort_key(rec, x["id"], scores)))


def ahead_words(config, rec, x):
    import score
    if score.on(config) and order_class(rec, x) != 0 and x["id"] in score.table(config, rec):
        return score.words(score.table(config, rec)[x["id"]])
    return CLASSES[order_class(rec, x)]


# ---------------------------------------------------------------- every order a trade may take now (v21.5, K1)

def begun(config, rec, o):
    """An open order as its pick leaves it, the copy it would have too: clash counts by those (v2.0.0, part 3)."""
    import order_copies
    name = repo_of(rec, o)
    out = dict(o, status="picked")
    if is_work(o) and not o.get("copy") and not o.get("picked_at") and order_copies.on(config, name):
        out["copy"] = {"space": name, "name": o["id"], "at_once": config.spaces[name]["orders_at_once"]}
    return out


def _with_picked(config, rec, oid):
    """The record as it would read with oid picked: a copy, the caller's left as it is."""
    new = copy.copy(rec)
    new.orders = dict(rec.orders)
    new.orders[oid] = begun(config, rec, rec.orders[oid])
    new._score_table = None                       # worked out again: an order picked is scored no more
    return new


def pick_key(config, rec, scores, o):
    """The order in which a trade's pickable orders are picked: a denial back on its list first; then the higher score,
    or with the score off v21's class; ties by the planner's rank, then the lower number."""
    import board
    import closing
    import score
    tier = (closing.tier(rec, o),)                # v22.3 (K2)
    if score.on(config):
        return tier + (0 if order_class(rec, o) == 0 else 1,) + score.sort_key(rec, o["id"], scores)
    return tier + (order_class(rec, o), board._rank(rec, o.get("task")), board.order_number(o["id"]) or 0)


def fill(config, rec, now=None, places=None, skip=(), later=()):
    """v21.5 (K1): {trade: [order ids]}: every order each trade may pick now, in the order to pick them. Each is allowed
    by the pick's own rules (refusal) once those named to it before are picked, whether or not the other trades have
    picked theirs: one to a repository, a denial first, the higher score first, no more than the free places, a place
    kept for a higher order elsewhere (so an order those rules hold back is named once they do not). The trade with the highest
    order goes first, and a place given to one is not offered to the next. Trades in `skip` are offered nothing, and no place
    is kept for them; those in `later` are served once the others are, of what is left and takes nothing from them, but
    for the first order of one with nothing in work: it is always its to pick. Among the others, whoever picks
    first, each may be picked: one that would be refused once the others' are is not named (review 13). Nothing is
    written."""
    places = allowed(config, now) if places is None else places
    barred = set()

    def refused(out):
        """The first order of each trade that is refused once the others in `out` have picked theirs."""
        found = []
        for stem, ids in out.items() if len(out) > 1 else ():
            read = with_picked(config, rec, [i for t in out if t != stem for i in out[t]])
            for oid in ids:
                if refusal(config, read, stem, oid, places, now, skip) is not None:
                    found.append(oid)
                    break
                read = _with_picked(config, read, oid)
        return found

    while True:
        out = _fill(config, rec, now, places, skip, later, barred)
        kept = {t: ids for t, ids in out.items() if t not in later}
        no = refused(kept)
        if not no:
            break
        barred.add(no[-1])
    for t in [t for t in out if t in later]:      # what its picks would take from those before it is not named to it
        ids, before = list(out[t]), set(refused(kept))     # but its first with nothing in work, which needs no extra place
        while len(ids) > (0 if in_work(rec, t) else 1) and set(refused(dict(kept, **{t: ids}))) - before:
            ids.pop()
        if ids:
            kept[t] = ids
    return kept


def _fill(config, rec, now, places, skip, later, barred):
    """One reading of fill, with the orders in `barred` named to nobody."""
    import score
    out, read = {}, rec

    def open_to(rec, stem):
        scores = score.table(config, rec) if score.on(config) else {}
        return sorted(((pick_key(config, rec, scores, o), o["id"]) for o in pickable(rec, stem)))

    first = {t: open_to(rec, t) for t in trades(config) if t not in skip}
    for stem in sorted((t for t in first if first[t]), key=lambda t: (t in later, first[t][0], t)):
        got, alone = [], rec                      # alone: the record with this trade's own picks and no other's
        while True:
            oid = next((i for _, i in open_to(read, stem) if i not in barred and refusal(config, read, stem, i, places, now, skip) is None
                        and (alone is read or refusal(config, alone, stem, i, places, now, skip) is None)), None)
            if oid is None:
                break
            got.append(oid)
            alone, read = _with_picked(config, alone, oid), _with_picked(config, read, oid)
        if got:
            out[stem] = got
    return out


def order_words(config, rec, oid):
    """An order as the tell names it: its number, and its score in words (a denial back: that it is one)."""
    import score
    o = rec.orders[oid]
    if order_class(rec, o) == 0:
        return "%s (%s)" % (oid, CLASSES[0])
    if not score.on(config):
        return oid
    s = score.table(config, rec).get(oid)
    return "%s (%s)" % (oid, score.words(s)) if s else oid


# ---------------------------------------------------------------- places a trade could fill and does not (v21.5, K3)

def unpicked(o):
    """Whether an order named to a trade is one it has not picked: still open, or held or withdrawn from its list since,
    which is no answer of the trade's."""
    o = o or {}
    return o.get("status") in ("open", "new", "withdrawn") or (o.get("status") == "held" and not o.get("picked_at"))


def with_picked(config, rec, ids):
    """The record as it would read with each of these picked."""
    for oid in ids:
        rec = _with_picked(config, rec, oid)
    return rec


def pause(config):
    """The gate is shut: no time from the last turn to the next one that runs is time a place stood unfilled."""
    st = read_state(config)
    if (st.get("fillable") or {}).get("last") is not None:
        st["fillable"]["last"] = None
        _write_state(config, st)


def counted(config, seconds, last, now, gap=None):
    """A clock that counts only while the watcher turns: `seconds` so far, and the time since the last turn when that is
    no longer than GAP (gap: the watcher's own, for a reader in another process). A halt, a shut gate or a stopped watcher adds nothing."""
    try:
        gone = now - float(last)
    except (TypeError, ValueError):
        return seconds or 0
    return (seconds or 0) + (max(0, waited(config, float(last), now)) if 0 < gone <= (gap or GAP) else 0)


def _fillable(config, st, places, now, rec=None):
    """The state's `fillable`: {n, seconds, last, orders, stood, trades}: the places a trade could fill now (fill),
    and how long that has stood: the longest any order in it has been one of them, or a trade offered some has picked
    none. None in a hold, with no ceiling, or while the board cannot be read; a trade the
    kit names no order to (set_aside) is not counted. -> the record read, for the measure."""
    was, got = st.get("fillable") or {}, {}
    try:
        import board
        import fleetwatch
        if enabled(config) and board.exists(config.vault_dir) and not fleetwatch.pace_holds(config, now):
            rec = rec or board.load(config.vault_dir)
            got = fill(config, rec, now, places, set_aside(config))
    except Exception:
        got = {}                                  # a measure: the turn never waits on it
    n = sum(len(ids) for ids in got.values())
    had = was.get("stood") or {}                  # each order's own time: places filled each pass, new ones opening,
    stood = {i: counted(config, had[i], was.get("last"), now) if i in had else 0 for ids in got.values() for i in ids}
    offered, before = {}, was.get("orders") or {}  # are not places that stood; and each trade's, while it is offered
    for t in got:                                 # some and has picked none: a higher order arriving does not start it again
        none = before.get(t) and all(unpicked(rec.orders.get(i)) for i in before[t])
        offered[t] = counted(config, (was.get("trades") or {}).get(t), was.get("last"), now) if none else 0
    st["fillable"] = {"n": n, "orders": got, "last": now, "stood": stood, "trades": offered,
                      "seconds": max([*stood.values(), *offered.values()], default=0)}
    return rec


def fillable(st, now=None):
    """-> (the places a trade could fill now, the whole minutes that has stood); none once the watcher stopped turning."""
    f = (st.get("fillable") or {}) if turning(st, now) else {}
    return f.get("n") or 0, int((f.get("seconds") or 0) // 60)


def fillable_words(n, minutes):
    return "%d place%s a trade could fill, %d minute%s" % (n, "" if n == 1 else "s", minutes, "" if minutes == 1 else "s")


def unfilled(config, st=None, now=None):
    """Whether places a trade could fill have stood unfilled board.unfilled_minutes: Health's red item, while it holds."""
    n, minutes = fillable(read_state(config) if st is None else st, now)
    return bool(enabled(config) and n and minutes >= config.board.get("unfilled_minutes", 30))


def _name_unfilled(config, st, now):
    if not unfilled(config, st, now):
        return []
    try:
        import floor
        words = fillable_words(*fillable(st, now))
        floor.find(config, "places", "%s: %s; look at the sessions named, or factory board jobs <trade>" % (
            words, "; ".join("%s %s" % (s, ", ".join(ids)) for s, ids in sorted(st["fillable"]["orders"].items()))),
            now, cause={"kind": "unfilled"})
        return [("*", "not: %s: on Health" % words)]
    except Exception:
        return []


def next_step(config, st, now):
    """v21.5 (K4): what the next extra place waits for, in words, or None when none is to come: the minutes left of the
    first wait (board.shortfall_minutes), or one a pass once that has run. None once the watcher stopped turning."""
    if not turning(st, now):
        return None
    try:
        want, have = int(st.get("target") or 0), int(st.get("places") or 0)
        if want <= have:
            return None
        left = settings(config)[3] * 60 - (waited(config, st["short_since"], now) if st.get("short_since") else 0)
    except (TypeError, ValueError):
        return None
    if left > 0:
        return "%d more to come, the first in %d min" % (want - have, -(-left // 60))
    return "%d more to come, one a pass" % (want - have)


def holds(config, rec, sh=None, now=None):
    """One line: what holds the places."""
    sh = sh or share(config, rec, now=now)
    st = read_state(config)
    land = st.get("landing") or {}
    why = ("the week lands at %s of a ceiling of %s" % (land.get("landing"), land.get("ceiling"))
           if "landing" in land else land.get("why") or "no landing yet")
    seconds = ["%s %s" % (t, ", ".join(x["id"] for x in in_work(rec, t)[1:]))
               for t in trades(config) if len(in_work(rec, t)) > 1]
    if not settings(config)[0]:
        return "no extra places: board.extra_places_max is unset"
    return ("no extra place free: %d now (%s), %d held by trades' second orders%s" % (
        sh["places"], why, sh["trades_used"], (" (%s)" % "; ".join(seconds)) if seconds else ""))


# ---------------------------------------------------------------- the measure (K5)

def measure(config, now, rec=None, places=None, changed=False, log=None):
    """K5: one line in the capacity record at every change and at least every MEASURE_EVERY seconds. log (v21.7):
    placelog.follow's, for the places by state; none this turn, and the line does not say them (not measured)."""
    import board
    if not board.exists(config.vault_dir):
        return None
    rec = rec or board.load(config.vault_dir)
    import theloop
    places = allowed(config, now) if places is None else places
    sh = share(config, rec, places, now)
    working, idle_work, idle_none = [], [], []
    for stem, a in sorted(config.agents.items()):
        if a.get("type") not in theloop.LIST_TYPES:
            continue
        if busy(rec, stem):
            working.append(stem)
        elif theloop.work_on_list(config, rec, stem, now):
            idle_work.append(stem)
        else:
            idle_none.append(stem)
    line = {"allowed": places, "in_use": min(places, sh["used"]), "working": working, "idle_with_work": idle_work,
            "idle_without": idle_none, "waiting": sh["waiting"],
            "orders": {s: [o["id"] for o in busy(rec, s)] for s in working}}
    line.update(why_idle(config, rec, now))          # v21.2 (K3)
    st = read_state(config)
    line["fillable"], line["fillable_minutes"] = fillable(st, now)   # v21.5 (K3)
    moving = {}
    if log is not None:                                              # v21.7: every open place, in its state
        import placelog
        changed = changed or bool(log[0].get("resumed"))             # after a halt or a shut gate: from here again
        parts, moving = placelog.line_parts(config, st, log[0], log[1], now)
        line.update(parts)
    last = st.get("measured") or {}
    same = {k: v for k, v in line.items()                            # v21.2 (K3): a wait growing is no change
            if k not in ("longest_wait", "fillable_minutes")}
    if not changed and last.get("line") == same and now - (last.get("t") or 0) < MEASURE_EVERY:
        return None
    _append(capacity_path(config), _beside(config, dict(line, t=now, **moving)))
    st["measured"] = {"t": now, "line": same}
    _write_state(config, st)
    return line


TRADE_CLASSES = ("working", "verdict", "can pick", "behind", "question", "no work")   # v21.2 (K3), in precedence
CLASS_WORDS = {"working": "working", "verdict": "waiting on a verdict", "can pick": "idle with an order it could pick",
               "behind": "idle, held behind another agent's order", "question": "idle, held on a question or a run request",
               "no work": "idle with no work"}


def may_pick(config, rec, stem, now=None):
    """v22.3 (K2): a trade's pickable work orders less those that the lists hold back now (closing.waits)."""
    import closing
    now = time.time() if now is None else now
    return [o for o in pickable(rec, stem) if not closing.waits(config, rec, o, now)]


def trade_classes(config, rec, info=None, now=None):
    """v21.2 (K3): every trade in exactly one class, the first that fits (TRADE_CLASSES): working (a picked work order);
    waiting on a verdict (every work order in work reported); idle with an order it could pick; idle, held behind
    another agent's order (an order of its own needs one, all the way down); idle, held on a question or a run request
    (one waits on that, itself or through what it needs); idle with no work. -> {stem: class}"""
    import score
    info = score.needs(rec) if info is None else info
    out = {}
    for stem in trades(config):
        work = in_work(rec, stem)
        if any(o["status"] == "picked" for o in work):
            out[stem] = "working"
        elif work:
            out[stem] = "verdict"
        elif may_pick(config, rec, stem, now):
            out[stem] = "can pick"
        else:
            held = [info[o["id"]] for o in rec.orders.values() if o.get("agent") == stem and is_work(o)
                    and o.get("status") in score.FREEABLE and o["id"] in info]
            if any(agents - {stem} for _, agents, _ in held):
                out[stem] = "behind"
            elif any(blocked for _, _, blocked in held):
                out[stem] = "question"
            else:
                out[stem] = "no work"
    return out


def why_idle(config, rec, now):
    """v21.2 (K3): the capacity record's new fields: each trade's class, the places lent to the inspector, the reports
    queued past its limit, the longest a report has waited (minutes), the ready orders by kind and how many of them
    carry idle-agent points."""
    import score
    info = score.needs(rec)
    scores = score.table(config, rec)
    waiting = to_rule(rec)
    _, queued, _ = to_rule_now(config, rec, now=now)
    return {"trades": trade_classes(config, rec, info, now), "lent": len([o for o in waiting if is_work(o)]),
            "queued": queued if enabled(config) else 0,
            "queued_why": rulings_cap(config)[1] if queued and enabled(config) else None,      # v22.2 (K2)
            "longest_wait": max((round((now - (o.get("since") or now)) / 60.0, 1) for o in waiting), default=0),
            "ready": {k: sum(1 for s in scores.values() if s["kind"] == k) for k in score.KINDS},
            "ready_idle": sum(1 for s in scores.values() if s["idle"])}


def as_watched(config, st, now=None, still=None):
    """The settings with the ceiling, the board's other settings and the trades the watcher goes by now (its state's),
    while it turns: for the monitor, whose own are its start's. still: a halt or a shut gate, in which the watcher runs
    and works out no places: the ones it went by before it."""
    if type(st.get("max")) is not int or not (still or turning(st, now)):
        return config
    config = copy.copy(config)
    board = st.get("board")                       # v21.7; none from a watcher of an earlier kit
    config.board = dict(config.board, **(board if isinstance(board, dict) else {}))
    config.board["extra_places_max"] = st["max"]
    if isinstance(st.get("agents"), dict):        # v21.7: a trade added or retired since the monitor's start
        config.agents = dict({s: a for s, a in config.agents.items() if a.get("type") not in ("trade", "inspector")},
                             **{s: dict(config.agents.get(s) or {}, type=t) for s, t in st["agents"].items()})
    if isinstance(st.get("spaces"), dict):        # v2.0.0 (part 2, K1): one added since then
        config.spaces = st["spaces"]
    return config


def lanes_view(config, rec=None, now=None, follow=False):
    """K5: what Lanes and `factory status` show now: the places, their landing, each agent's orders in work. follow
    (v21.5, K4): for the monitor, whose settings are its start's: the ceiling is the one the watcher goes by, taken from
    the file as it changes, while it turns. `factory status` reads the file itself."""
    import board
    rec = rec or (board.load(config.vault_dir) if board.exists(config.vault_dir) else None)
    st = read_state(config)
    config = as_watched(config, st, now) if follow else config
    mx = settings(config)[0]
    n = allowed(config, now)                  # review 2 of #57: at the caller's time, not the wall clock
    free, minutes = fillable(st, now) if mx else (0, 0)
    sh = share(config, rec, n, now) if rec is not None else {"places": n, "used": 0, "waiting": 0, "inspector": 0,
                                                               "trades": n, "trades_used": 0}
    agents = {}
    idle = {}
    extra = {"lent": 0, "queued": 0, "queued_why": None, "longest_wait": 0}
    if rec is not None:
        for stem in sorted(config.agents):
            got = [{"order": o["id"], "status": o["status"], "repo": repo_of(rec, o)} for o in busy(rec, stem)]
            if got:
                agents[stem] = got
        why = why_idle(config, rec, time.time() if now is None else now)    # v21.2 (K3)
        idle = {s: CLASS_WORDS[c] for s, c in why["trades"].items() if c not in ("working", "verdict")}
        extra = {k: why[k] for k in extra}
    return dict({"max": mx, "next": next_step(config, st, time.time() if now is None else now) if mx else None,
                 "fillable": free, "fillable_minutes": minutes, "places": sh["places"], "used": min(sh["places"], sh["used"]),
                 "inspector": sh["inspector"], "waiting": sh["waiting"], "landing": st.get("landing"),
                 "target": st.get("target"), "agents": agents, "idle": idle}, **extra)


def status_line(config, rec=None, now=None):
    """`factory status`'s one line."""
    v = lanes_view(config, rec, now)
    if not v["max"]:
        return "places: one order in work an agent (board.extra_places_max unset)"
    land = v["landing"] or {}
    said = ("the week lands at %s of %s" % (land["landing"], land["ceiling"]) if "landing" in land
            else land.get("why") or "no landing yet")
    if v["next"]:
        said += "; " + v["next"]
    if v["fillable"]:
        said += "; " + fillable_words(v["fillable"], v["fillable_minutes"])
    return ("places: %d extra of %d allowed, %d in use, %s; %d agent%s with an order in work; %d lent to the inspector, "
            "%d report%s queued%s, the longest waiting %s min" % (
                v["places"], v["max"], v["used"], said, len(v["agents"]), "" if len(v["agents"]) == 1 else "s",
                v["lent"], v["queued"], "" if v["queued"] == 1 else "s",
                " (%s)" % v["queued_why"] if v["queued_why"] else "", v["longest_wait"]))
