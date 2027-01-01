#!/usr/bin/env python3
"""places.py -- the factory's places: how many there are, who may take one, which order goes next.

v2.0.0 (part 4, K3 and K4): a place is one running subagent (hooks/place_count/count.py counts them, and refuses one past the limit). An order
holds none by itself: one picked needs one place at least from its pick to its report, and one that waits for its verdict or its merge
needs none.

  baseline   the places each room (places.room, agents.<room>.places), and the inspection (places.inspection), has of its own
  places     the whole factory's, moved by the watcher: the burn the week still wants over what a place costs (bin/supply.py), never under the
             baselines, never past places.most, nor what Claude Code runs at once
  landing    where the week will land: the weekly reading now, plus the burn over the last board.burn_hours carried to the reset

They move gently: by one, at most every places.move_minutes, and only when the answer is more than one away. Nothing
running is stopped: with fewer places than run, nothing new starts until enough have ended.

A room picks an order on a place of its own baseline whoever has it now: it is the next to have one that frees. Past its baseline it picks on a
place nobody needs: free, and not wanted by a room under its baseline with an order to pick, nor by the inspection while reports wait. Those
go to the higher order (score.py), goal work before the punch list, a denial first. A space takes orders_at_once of them (clash).

places.most = 0: nothing is counted and nothing lent; each agent has one order in work, from its pick to its verdict.

Records, beside the loop's in <tools_dir>/floor/:
  places.json     the state: places, their target and why, when they last moved, what a place costs, the readings kept; for the hook, whether the factory
                  holds and how the orders rank
  subagents.json, subagents.jsonl   the count's own (hooks/place_count/count.py)
  places.jsonl    one line at each change of places: t, places, was, used, line, ceiling, burn (points an hour),
                  landing, the cost of a place, why
  place-events.jsonl  when a halt or a shut gate stopped the watcher's turns (bin/placelog.py)
  capacity.jsonl  K5: one line at each change and at least every MEASURE_EVERY seconds: places allowed and in use, the
                  agents with an order in work, idle with work on their list, idle with none, the reports waiting

v21.5: every order a room has a place for is worked out here, in the order to pick them (fill), so the kit can name them
all at once; how many places a room could fill now and does not, and for how long, is kept each turn (unfilled).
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
RUNS_SECONDS = 2              # how long one reading of the running subagents serves a record
CLASSES = ("a denied order back on its list", "a code order whose tests are confirmed", "a new tests order")


# ---------------------------------------------------------------- settings and records

def most(config):
    """The most places: places.most, and never past what Claude Code runs at once."""
    import factory_config
    n = (getattr(config, "places", None) or {}).get("most") or 0
    return min(n, factory_config.cli_subagents()) if n else 0


def enabled(config):
    """Whether subagents are counted: places.most 0, and each agent has one order in work."""
    return bool((getattr(config, "places", None) or {}).get("most"))


def baselines(config):
    """The places the rooms and the inspection have of their own, together: never past the most there are."""
    return min(most(config), sum(config.baseline(s) for s in config.agents))


def multi(config, stem):
    """An agent that may hold several orders in work: a room or the inspector, where subagents are counted."""
    return enabled(config) and (config.agents.get(stem) or {}).get("type") in ("room", "inspector")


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
    """The places the factory has now: the watcher's last turn's, never over the most. Enforcement fails closed: places the
    watcher has not worked out in STATE_STALE seconds (it stopped, or its step keeps raising) are the baselines, and none is lent (lends)."""
    mx = most(config)
    if not mx:
        return 0
    now = time.time() if now is None else now
    st = read_state(config)
    try:
        # without `own` the figure is an older kit's, of the places past the baselines (count.watched)
        return max(0, min(int(st["places"]), mx)) if turning(st, now) and "own" in st else baselines(config)
    except (KeyError, TypeError, ValueError):
        return baselines(config)


def lends(config, now=None):
    """Whether an unused place is anybody's: while the watcher turns and says how many there are."""
    st = read_state(config)
    return enabled(config) and turning(st, now) and type(st.get("places")) is int and not st.get("faulted")


def stopped(last, now):
    """v21.5: whether the watcher took no turn for longer than GAP between `last` and now (a halt, a shut gate, a stop)."""
    return last is not None and now - last > GAP


def missed(last, now, pace=None):
    """v2.0.0 (part 4, K6): whether the watcher took no turn for more than a turn's time since `last` (a shut gate, a halt), at its own pace.
    pace: how long it was between its last two turns, for one that a timer starts every seven minutes, say."""
    return last is None or not 0 <= now - last < max(0.6 * GAP, 2 * min(pace or 0, GAP))


def turning(st, now=None):
    """Whether this state is of a watcher that still turns: worked out within STATE_STALE seconds, or the longer stretch
    one told to turn seldom wrote with it (fleetwatch.turns_every)."""
    now = time.time() if now is None else now
    try:
        return now - float(st["t"]) <= max(STATE_STALE, float(st.get("gap") or 0))
    except (KeyError, TypeError, ValueError):
        return False


def close(config, now=None):
    """The watcher's step raised: the baselines, until a step works again (fails closed). Never raises."""
    try:
        st = read_state(config)
        now = time.time() if now is None else now
        if "faulted" not in st:                   # v21.7: the last capacity line stands no longer (placelog.stops)
            import placelog
            _append(placelog.events_path(config), _beside(config, {"t": now, "event": "stopped", "why": "fault"}))
            st.pop("measured", None)              # ... and the next turn that works writes one
            if type(st.get("paced")) is not int and type(st.get("places")) is int:
                st["paced"] = st["places"]        # v2.0.0 (part 4, K5): and goes on from the number there was: it climbs by one in ten minutes
        base = baselines(config)
        st.pop("rulings", None)                   # worked out while places were lent
        st.update(places=base, target=base, answer=base, fillable={}, t=now, gap=GAP, landing={"why": "the places cannot be worked out"},
                  why="the baselines: the places cannot be worked out", estimating=False, cost=None,
                  faulted=st.get("faulted") or now, holding=False)
        try:
            import fleetwatch
            st["holding"] = bool(fleetwatch.pace_holds(config, now))      # the hook goes by it, and a hold may have lifted
        except Exception:
            pass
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
    hours = config.board["burn_hours"]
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


def reading(config, now):
    """The week as it stands: {used, line, ceiling, holding, hours_left, age}, or None with no weekly reading."""
    week = _week(config, now)
    if week is None:
        return None
    import fleetwatch
    try:
        pace = fleetwatch.pace_now(config, now)
    except Exception:
        pace = {"line": None, "holding": False,
                "ceiling": config.gate["threshold"] - config.gate.get("owner_reserve", 0)}
    return {"used": week["used_percentage"], "line": pace.get("line"), "ceiling": pace.get("ceiling"), "holding": bool(pace.get("holding")),
            "hours_left": max(0.0, week["resets_at"] - now) / 3600, "age": max(0.0, now - _seen(config, week, now))}


def landing(config, now, samples=None):
    """-> ({used, line, ceiling, holding, burn (points an hour), landing, hours_left}, None) or (None, why)."""
    week = _week(config, now)
    if week is None:
        return None, "no weekly reading"
    hours, ug = config.board["burn_hours"], _gate()
    seen, used = _seen(config, week, now), week["used_percentage"]
    window = [s for s in (samples if samples is not None else read_state(config).get("samples") or [])
              if ug.same_window(s[2], week["resets_at"]) and now - hours * 3600 <= s[0] <= seen]
    if not window or seen - min(s[0] for s in window) < BURN_MIN_SPAN:
        return None, "no burn to go by yet (the readings span under %d min)" % (BURN_MIN_SPAN // 60)
    burn = points_a_second(sorted(window, key=lambda s: s[0]), seen, used)
    left = max(0.0, week["resets_at"] - now)
    return dict(reading(config, now), burn=round(burn * 3600, 3), landing=round(used + burn * left, 2), hours_left=round(left / 3600, 1)), None


def _read(config, rec):
    import board
    return board.load(config.vault_dir) if rec is None and board.exists(config.vault_dir) else rec


def _demand(config, rec, takes=1.0):
    """v22.3 (K2): -> (the record read, the places goal work could fill now, or None: no phase has lists)."""
    import closing
    rec = _read(config, rec)
    more = None if rec is None else closing.demand(config, rec, takes)
    return rec, None if more is None else baselines(config) + more


def _ranked(config, st, rec, places, now):
    """What the hook goes by: how the orders rank; and the reports the inspector may rule at once. -> the record read."""
    import seats
    rec = _read(config, rec)
    st["ranks"] = seats.ranks(config, rec) if rec is not None else {}
    reports, _, free = inspection_rules(config, rec, now, places, st.get("uncounted")) if rec is not None else (None, 0, 0)
    st["rulings"] = None if reports is None else reports + free
    wants = share(config, rec, places, now)["wants"] if rec is not None else {}
    st["kept"] = {s: min(config.baseline(s), wants[s]) for s in inspectors(config) if s in wants}      # not lent past while reports wait
    return rec


def waited(config, since, now):
    """The seconds a clock has stood, the halted spans left out (the rulings of 2026-12-10 evening, 2: a clock that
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
    import supply
    mx, base = most(config), baselines(config)
    st = read_state(config)
    samples = keep_reading(config, st, now)
    land, why = landing(config, now, samples)
    before, cap = max(0, min(st["places"], mx)) if type(st.get("places")) is int else base, None
    if type(st.get("paced")) is int:
        st["places"] = st["paced"]
    st.setdefault("places", before)
    st["uncounted"] = None
    if mx:
        import seats
        rec = _read(config, rec)
        st["uncounted"] = seats.turn(config, now, rec)            # v2.0.0 (part 4, K3): why the count cannot be read; what ended is freed first
        if rec is not None:
            rec._seats = None
        new, want, because = supply.turn(config, st, reading(config, now), base, mx, now, rec)
        if new < st["places"] and not st.get("faulted"):
            # down: by one from the number in force where that is too many; the one behind the cap of goal work goes to the answer at once
            over = st["estimating"] or st["answer"] < before - 1
            new = max(base, min(new, before - 1 if over else max(before, st["answer"])))
        rec, cap = _demand(config, rec, st.get("takes") or 1.0)   # v22.3 (K2): and no more than goal work could fill now
    else:
        new = want = 0
        because = "nothing is counted"
    st.pop("paced", None)
    st.pop("faulted", None)
    if cap is not None:
        st["paced"], new, want = new, min(new, cap), min(want, cap)
        because = "goal work could fill %d" % cap if new < st["paced"] or want == cap else because
    st["demand"] = cap
    st["places"], st["t"], st["gap"], st["why"] = new, now, GAP, because
    st["landing"] = land if land is not None else {"why": why}
    st["target"], st["max"] = want, mx                            # v21.5 (K4): the ceiling the watcher goes by now
    st["board"] = {k: v for k, v in config.board.items()          # v21.7: and the board's other settings, but board.may
                   if v is None or isinstance(v, (bool, int, float, str))}      # (a table) and any JSON cannot write
    st["agents"] = {s: a["type"] for s, a in config.agents.items() if a.get("type") in ("room", "inspector")}
    st["settings"] = dict(config.places)                          # v2.0.0 (part 4): and the places' settings, each agent's own too
    st["own"] = {s: config.baseline(s) for s in st["agents"]}
    st["spaces"] = config.spaces                                  # v2.0.0 (part 2, K1): an order's space, by them too
    import fleetwatch
    st["holding"] = bool(fleetwatch.pace_holds(config, now))      # ... and the pace it goes by
    if rec is not None or mx:
        rec = _ranked(config, st, rec, new, now)
    rec = _fillable(config, st, new, now, rec)                    # v21.5 (K3)
    _write_state(config, st)
    try:                                          # v21.7: the watcher turns again after a halt or a shut gate
        import placelog
        resumed, RECORD_FAILED[0] = placelog.turned(config, now), None
    except Exception as problem:
        resumed, RECORD_FAILED[0] = False, problem     # a record: a turn never waits on it, and the turn says so
    out = _name_unfilled(config, st, now) + _name_uncounted(config, st, now)
    if RECORD_FAILED[0] is not None:
        out.append(("*", "the places' record failed: %s" % type(RECORD_FAILED[0]).__name__))
    if new != before:
        line = {"t": now, "places": new, "was": before, "target": want, "why": because, "cost": (st.get("cost") or {}).get("cost")}
        for k in ("used", "line", "ceiling", "burn", "landing", "hours_left"):
            line[k] = (land or {}).get(k)
        _append(record_path(config), _beside(config, line))
        out.append(("*", "places %d -> %d (%s)" % (before, new, line["why"])))
    elif mx:
        out.append(("*", "not: places %d (target %d; %s)" % (new, want, because)))
    try:
        measure(config, now, rec, new, changed=new != before or resumed)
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
    return None if name == "owner" else name or None         # v2.0.0: an owner's chore, whose run a room asks for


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


def rooms(config):
    return sorted(s for s, a in config.agents.items() if a.get("type") == "room")


def inspectors(config):
    return sorted(s for s, a in config.agents.items() if a.get("type") == "inspector")


def pickable(rec, stem):
    """A room's open work orders it could take now: nothing unresolved, its repository free of its own orders, and none on
    the punch list of a phase being checked (v22.3, K6)."""
    import board
    import closing
    mine, st = in_work(rec, stem), closing.of(rec)
    return [o for o in sorted(rec.orders.values(), key=lambda o: naming.sort_key(o["id"]))
            if o.get("agent") == stem and o.get("status") == "open" and is_work(o) and not board.unresolved(rec, o)
            and clash(rec, o, mine) is None and not (st.on and st.still(o.get("task"), o))]


def load(config, rec, stem, runs=None):
    """The places an agent's work needs now: for a room, each order picked its running subagents' and one at least, and each other subagent
    of its own; for the inspector, what its subagents hold."""
    import seats
    runs = _runs(config, rec) if runs is None else runs
    if not enabled(config):
        return len(in_work(rec, stem))
    if stem in inspectors(config):
        return seats.count.load(runs, stem)       # a phase's check is an order of its own, and holds no place
    by, others = held(config, rec, stem, runs)
    return sum(by.values()) + others


def held(config, rec, stem, runs):
    """-> ({wo27: the places a room's order picked holds: its running subagents', one at least between two of them}, its other subagents')."""
    import seats
    mine = [r for r in runs if r["stem"] == stem]
    ident = seats.count.ident
    top, said = {ident(r): r for r in mine if ident(r)}, {r.get("order") for r in mine}

    def under(r, seen=()):                        # a helper is part of its parent's cost, whatever order it names
        p = top.get(r.get("parent"))
        return r.get("order") if p is None or ident(p) in seen else under(p, seen + (ident(p),))
    by = {naming.short(o["id"]): 0 for o in in_work(rec, stem) if o["status"] == "picked"}
    for i in by:
        by[i] = max(0 if i in said else 1, seats.count.load([r for r in mine if under(r) == i]))
    return by, seats.count.load([r for r in mine if under(r) not in by])


def _runs(config, rec):
    """What runs, read once in RUNS_SECONDS for a record and its copies (_with_picked)."""
    got = getattr(rec, "_seats", None)
    if got is None or time.monotonic() - got[0] > RUNS_SECONDS:
        import seats
        got = rec._seats = (time.monotonic(), seats.running(config) if enabled(config) else [])
        rec._wants = {}
    return got[1]


def share(config, rec, places=None, now=None, aside=None):
    """v2.0.0 (part 4, K4): who has the places, and how many are anybody's. -> {places, loads and wants ({agent: n}: what it holds or
    needs for what it picked; and with what it could pick or rule now, up to its baseline), free, used, waiting}. free: past every agent's
    want, so a room under its baseline with an order to pick, and the inspection while reports wait, are never lent out of theirs."""
    places = allowed(config, now) if places is None else places
    aside = set_aside(config) if aside is None else aside
    _runs(config, rec)
    kept = getattr(rec, "_wants", None)
    if kept is None:
        kept = rec._wants = {}
    key = (tuple(sorted(aside)), tuple(rooms(config)), None if now is None else int(now))
    if key not in kept:
        kept[key] = _wants(config, rec, now, aside)
    waiting, loads, wants = kept[key]
    return {"places": places, "loads": loads, "wants": wants, "free": places - sum(wants.values()), "used": sum(loads.values()),
            "waiting": len(waiting)}


def _wants(config, rec, now, aside):
    import closing
    import seats
    waiting, loads, wants, line = to_rule(rec), {}, {}, seats.waiting(config) if enabled(config) else []
    at = time.time() if now is None else now
    line = [c for c in line if seats.count.keeps(c, config, at)]      # the hook keeps no place for one that cannot be told
    import theloop
    import roomwatch
    # v2.0.0 (part 4, K6): a room whose session is gone, or whose restart did not take, lends all it has
    down = set(theloop.read_state(config).get("down") or ()) | roomwatch.lent(config, at)
    for t in rooms(config):
        loads[t] = n = load(config, rec, t) if t not in down or not enabled(config) else seats.count.load([r for r in _runs(config, rec) if r["stem"] == t])
        base = config.baseline(t)
        wants[t] = n if n >= base or t in aside or t in down and enabled(config) else max(n, n + picks(config, rec, t, base - n, now))
    for s in inspectors(config):
        loads[s] = n = load(config, rec, s)
        wants[s] = max(n, min(config.baseline(s), n + closing.unbegun(config, rec, [r for r in _runs(config, rec) if r["stem"] == s])))
    for s in loads if line else ():               # a place is kept for a subagent in line: it is no order's to pick on
        wants[s] = max(wants[s], loads[s] + seats.refused(config, rec, s, _runs(config, rec), line))      # set aside too: it finishes what it has
    return waiting, loads, wants


def inspection_has(config, rec, stem, places=None, now=None, uncounted=None):
    """The places the inspection may fill now: its baseline, or what it holds and those nobody needs."""
    if not enabled(config):
        return 1
    if (places is None and not lends(config, now)) or (uncounted or read_state(config).get("uncounted")):
        return config.baseline(stem)              # as the hook lets start
    sh = share(config, rec, places, now)
    return max(config.baseline(stem), sh["wants"][stem] + max(0, sh["free"]))


def inspection_rules(config, rec, now=None, places=None, uncounted=None):
    """-> (the reports its subagents are at, the items of a phase check they are at, the places still free to the inspection). A ruling with
    three helpers holds three places, and is one report; a merge order's subagent is neither. uncounted: why the count cannot be read this turn."""
    import seats
    checks = {naming.short(i) for i, o in rec.orders.items() if o.get("kind") == "phase"}
    due = {naming.short(o["id"]) for o in to_rule(rec)}
    reports = items = free = 0
    for s in inspectors(config):
        mine = [r for r in _runs(config, rec) if r["stem"] == s]
        ids = {seats.count.ident(r) for r in mine}
        for r in mine:
            if not r.get("parent") or r["parent"] not in ids:
                item = r.get("type") == "phase-checker" or r.get("order") in checks
                reports, items = reports + (not item and r.get("order") in due), items + item
        free += max(0, inspection_has(config, rec, s, places, now, uncounted) - seats.count.load(mine))
    return reports, items, free


def rulings_limit(config, now=None):
    """v21.2 (K2): the most reports the inspector rules at once, where subagents are counted; one, as v20.6, where they are not.
    v22.2 (K2): no fixed number: every place holding a report, up to rulings_cap."""
    return rulings_cap(config, now)[0]


def session_cap(config):
    """-> (the reports or items one session of the inspector's may have in hand, as Claude Code runs so many subagents at once; those; and what
    one takes up to, its helpers counted)."""
    import factory_config
    limits = (getattr(config, "subagent_limits", None) or {}).get("inspector") or factory_config.SUBAGENT_LIMITS
    each, most = 1 + limits["concurrent"], factory_config.cli_subagents()
    return max(1, most // each), most, each


def rulings_cap(config, now=None):
    """v22.2 (K2): -> (the most reports ruled at once, why no more): a number the owner has written
    (board.inspector_rulings), never past what the CLI runs at once in one session (factory_config.cli_subagents), each
    report's order-inspector and its helpers counted."""
    if not enabled(config):
        return 1, "a factory that counts no places rules one at a time"
    (fit, most, each), written = session_cap(config), config.board.get("inspector_rulings")
    st = read_state(config)                       # v2.0.0 (part 4, K4): and no more than it has places for
    has = st["rulings"] if turning(st, now) and type(st.get("rulings")) is int else sum(config.baseline(s) for s in inspectors(config))
    if written and written <= min(fit, max(1, has)):
        return written, "board.inspector_rulings is %d" % written
    if has < fit:
        return max(1, has), "the inspection has %d place%s now" % (has, "" if has == 1 else "s")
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
    limit, first = rulings_limit(config, now), []
    for o in waiting:
        if len(first) >= limit:
            break
        if clash(rec, o, first) is None:
            first.append(o)
    rest = [o for o in waiting if o not in first]
    queued = max(0, at_once(rec, waiting) - len(first))
    return first, queued, rest


def refusal(config, rec, stem, oid, places=None, now=None, aside=None):
    """K2, K3: why a room's pick of a work order needs what it may not have, or None. One order to a repository; a
    denial back on its list worked first; an order past its baseline only on a free place, the reports waiting
    served first and the rooms' orders in K2's order. aside: the rooms no place is kept for (set_aside)."""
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
    if not mine:                                  # its own place, whoever has it: it is the next to have one
        return None
    if not enabled(config):
        return "one order at a time: %s is in work until its verdict (places.most is 0)" % mine[0]["id"]
    if load(config, rec, stem) < config.baseline(stem):
        return None
    if places is None and not lends(config, now):
        return "no place is lent while the watcher does not turn: %s has %d of its own" % (stem, config.baseline(stem))
    if read_state(config).get("uncounted"):       # v2.0.0 (part 4, K3): its own and no more, as the hook lets start
        return "no place is lent while the running subagents cannot be counted: %s has %d of its own" % (stem, config.baseline(stem))
    aside = set_aside(config) if aside is None else aside
    sh = share(config, rec, places, now, aside)
    free = sh["free"]
    if free <= 0:
        return holds(config, rec, sh, now)
    ahead = kept_for(config, rec, stem, o, aside, now)
    if len(ahead) >= free:
        return ("the %s free place%s %s kept for %s (%s, on %s's list)" % (
            free, "" if free == 1 else "s", "is" if free == 1 else "are", ahead[0]["id"],
            ahead_words(config, rec, ahead[0]), ahead[0].get("agent")))
    return None


def set_aside(config):
    """v21.5: the rooms the loop's last pass named no order to, so no place is kept for one: past its context's
    threshold with orders in work, or its session down."""
    import theloop
    return theloop.read_state(config).get("aside") or ()


def kept_for(config, rec, stem, o, aside=(), now=None):
    """The orders on other rooms' lists, each of a room at its baseline or past it, that a free
    place is kept for ahead of `o`: v21, a lower order class; v21.2 (K1) with the score on, a denial back on its list,
    or a higher score across the factory, the highest first. v21.5: a place is kept only for what its pick would allow: none for a room in `aside`, which can take
    none now, or with a denial back in work, worked first; one alone for a denial back on its list; one between two
    orders of one room in one repository."""
    import closing
    import score
    cls, tier = order_class(rec, o), closing.tier(rec, o)
    scores = score.table(config, rec) if score.on(config) else {}

    def may(t):
        working, found = in_work(rec, t), may_pick(config, rec, t, now)
        found = [x for x in found if closing.tier(rec, x) == min(closing.tier(rec, y) for y in found)]
        if load(config, rec, t) < config.baseline(t) or not found or [x for x in working if x["status"] == "picked" and order_class(rec, x) == 0
                                        and closing.tier(rec, x) <= closing.tier(rec, found[0])]:
            return []
        denied = [x for x in found if order_class(rec, x) == 0]
        return [min(denied, key=lambda x: pick_key(config, rec, scores, x))] if denied else found

    others = [x for t in rooms(config) if t != stem and t not in aside for x in may(t)]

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


# ---------------------------------------------------------------- every order a room may take now (v21.5, K1)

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
    new._wants = None
    return new


def pick_key(config, rec, scores, o):
    """The order in which a room's pickable orders are picked: a denial back on its list first; then the higher score,
    or with the score off v21's class; ties by the planner's rank, then the lower number."""
    import board
    import closing
    import score
    tier = (closing.tier(rec, o),)                # v22.3 (K2)
    if score.on(config):
        return tier + (0 if order_class(rec, o) == 0 else 1,) + score.sort_key(rec, o["id"], scores)
    return tier + (order_class(rec, o), board._rank(rec, o.get("task")), board.order_number(o["id"]) or 0)


def fill(config, rec, now=None, places=None, skip=(), later=()):
    """v21.5 (K1): {room: [order ids]}: every order each room may pick now, in the order to pick them. Each is allowed
    by the pick's own rules (refusal) once those named to it before are picked, whether or not the other rooms have
    picked theirs: one to a repository, a denial first, the higher score first, no more than the free places, a place
    kept for a higher order elsewhere (so an order those rules hold back is named once they do not). The room with the highest
    order goes first, and a place given to one is not offered to the next. Rooms in `skip` are offered nothing, and no place
    is kept for them; those in `later` are served once the others are, of what is left and takes nothing from them, but
    for the first order of one with nothing in work: it is always its to pick. Among the others, whoever picks
    first, each may be picked: one that would be refused once the others' are is not named (review 13). Nothing is
    written."""
    barred = set()                                # places None: the factory's now, and none lent where the watcher is silent (refusal)

    def refused(out):
        """The first order of each room that is refused once the others in `out` have picked theirs."""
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
    for t in [t for t in out if t in later]:      # what its picks would take from those before it is not named to it,
        ids, before = list(out[t]), set(refused(kept))     # but for those its own places hold
        own = max(0 if in_work(rec, t) else 1, (config.baseline(t) if enabled(config) else 1) - load(config, rec, t))
        while len(ids) > own and set(refused(dict(kept, **{t: ids}))) - before:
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

    first = {t: open_to(rec, t) for t in rooms(config) if t not in skip}
    for stem in sorted((t for t in first if first[t]), key=lambda t: (t in later, first[t][0], t)):
        got, alone = [], rec                      # alone: the record with this room's own picks and no other's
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


# ---------------------------------------------------------------- places a room could fill and does not (v21.5, K3)

def unpicked(o):
    """Whether an order named to a room is one it has not picked: still open, or held or withdrawn from its list since,
    which is no answer of the room's."""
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
    """The state's `fillable`: {n, seconds, last, orders, stood, rooms}: the places a room could fill now (fill),
    and how long that has stood: the longest any order in it has been one of them, or a room offered some has picked
    none. None in a hold, with no ceiling, or while the board cannot be read; a room the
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
    offered, before = {}, was.get("orders") or {}  # are not places that stood; and each room's, while it is offered
    for t in got:                                 # some and has picked none: a higher order arriving does not start it again
        none = before.get(t) and all(unpicked(rec.orders.get(i)) for i in before[t])
        offered[t] = counted(config, (was.get("rooms") or {}).get(t), was.get("last"), now) if none else 0
    st["fillable"] = {"n": n, "orders": got, "last": now, "stood": stood, "rooms": offered,
                      "seconds": max([*stood.values(), *offered.values()], default=0)}
    return rec


def fillable(st, now=None):
    """-> (the places a room could fill now, the whole minutes that has stood); none once the watcher stopped turning."""
    f = (st.get("fillable") or {}) if turning(st, now) else {}
    return f.get("n") or 0, int((f.get("seconds") or 0) // 60)


def fillable_words(n, minutes):
    return "%d place%s a room could fill, %d minute%s" % (n, "" if n == 1 else "s", minutes, "" if minutes == 1 else "s")


def unfilled(config, st=None, now=None):
    """Whether places a room could fill have stood unfilled board.unfilled_minutes: Health's red item, while it holds."""
    n, minutes = fillable(read_state(config) if st is None else st, now)
    return bool(enabled(config) and n and minutes >= config.board.get("unfilled_minutes", 30))


def _name_unfilled(config, st, now):
    if not unfilled(config, st, now):
        return []
    try:
        import floor
        words = fillable_words(*fillable(st, now))
        floor.find(config, "places", "%s: %s; look at the sessions named, or factory board jobs <room>" % (
            words, "; ".join("%s %s" % (s, ", ".join(ids)) for s, ids in sorted(st["fillable"]["orders"].items()))),
            now, cause={"kind": "unfilled"})
        return [("*", "not: %s: on Health" % words)]
    except Exception:
        return []


def next_step(config, st, now):
    """v21.5 (K4): when the next place comes or goes, in words, or None when none is to. None once the watcher stopped turning."""
    if not turning(st, now):
        return None
    try:
        want, have = int(st.get("target") or 0), int(st.get("places") or 0)
        answer = st["answer"] if type(st.get("answer")) is int else want      # before its bounds (supply.move)
        if want == have or not st.get("estimating") and abs(answer - have) <= 1:
            return None
        left = config.places["move_minutes"] * 60 - (now - st["moved"]) if st.get("moved") else 0
    except (TypeError, ValueError):
        return None
    return "one %s %s" % ("more" if want > have else "less", "in %d min" % -(-left // 60) if left > 0 else "at the next pass")


def holds(config, rec, sh=None, now=None):
    """One line: what holds the places."""
    sh = sh or share(config, rec, now=now)
    land = read_state(config).get("landing") or {}
    why = ("the week lands at %s of a ceiling of %s" % (land.get("landing"), land.get("ceiling"))
           if "landing" in land else land.get("why") or "no landing yet")
    return "no place free: %d now (%s), held or wanted by %s" % (
        sh["places"], why, ", ".join("%s %d" % (s, n) for s, n in sorted(sh["wants"].items()) if n) or "nobody")


def _name_uncounted(config, st, now):
    """Health's line while the count of the running subagents cannot be read: each agent has its baseline and no more."""
    if not st.get("uncounted"):
        return []
    try:
        import floor
        floor.find(config, "places", "the count of the running subagents cannot be read (%s): each room has its own places and no more; look at "
                   "%s" % (st["uncounted"], os.path.join(_folder(config), "subagents.json")), now, cause={"kind": "uncounted"})
    except Exception:
        pass
    return [("*", "not: the running subagents cannot be counted: on Health")]


# ---------------------------------------------------------------- the measure (K5)

def measure(config, now, rec=None, places=None, changed=False):
    """K5: one line in the capacity record at every change and at least every MEASURE_EVERY seconds. v2.0.0 (part 4): `places` says each
    of them by its state and `held` who has them (placelog.standing)."""
    import board
    if not board.exists(config.vault_dir):
        return None
    rec = rec or board.load(config.vault_dir)
    import theloop
    places = allowed(config, now) if places is None else places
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
    line = {"allowed": places, "working": working, "idle_with_work": idle_work, "idle_without": idle_none, "waiting": len(to_rule(rec)),
            "orders": {s: [o["id"] for o in busy(rec, s)] for s in working}}
    line.update(why_idle(config, rec, now))          # v21.2 (K3)
    st = read_state(config)
    line["fillable"], line["fillable_minutes"] = fillable(st, now)   # v21.5 (K3)
    moving = {}
    if enabled(config):
        import placelog
        import seats
        land = st.get("landing") or {}
        runs, waits, why = seats.counted(config)
        if why or st.get("uncounted"):                # what cannot be counted is not measured: never 0 in use
            line["counted"] = False
        else:
            got = placelog.standing(config, runs, waits, places, now, bool(st.get("holding")))
            line.update(places=got["states"], held=got["held"], in_line=got["in_line"], in_use=got["running"])
        line.update(max=most(config), target=st.get("target") or 0,
                    holding=bool(st.get("holding")))
        moving = dict({"gap": GAP} if GAP > placelog.LINE_HOLDS else {}, week_used=land.get("used"), week_landing=land.get("landing"))
    else:
        line["counted"] = False
    last = st.get("measured") or {}
    same = {k: v for k, v in line.items()                            # v21.2 (K3): a wait growing is no change
            if k not in ("longest_wait", "fillable_minutes")}
    if not changed and last.get("line") == same and now - (last.get("t") or 0) < MEASURE_EVERY:
        return None
    _append(capacity_path(config), _beside(config, dict(line, t=now, **moving)))
    st["measured"] = {"t": now, "line": same}
    _write_state(config, st)
    return line


ROOM_CLASSES = ("working", "verdict", "can pick", "behind", "question", "no work")   # v21.2 (K3), in precedence
CLASS_WORDS = {"working": "working", "verdict": "waiting on a verdict", "can pick": "idle with an order it could pick",
               "behind": "idle, held behind another agent's order", "question": "idle, held on a question or a run request",
               "no work": "idle with no work"}


def may_pick(config, rec, stem, now=None):
    """v22.3 (K2): a room's pickable work orders less those that the lists hold back now (closing.waits)."""
    import closing
    now = time.time() if now is None else now
    return [o for o in pickable(rec, stem) if not closing.waits(config, rec, o, now)]


def picks(config, rec, stem, most, now=None):
    """How many orders a room could take one after another, `most` at the most: none past a denied one of the same list in work or first on
    its list (refusal), and one of those that clash in a space."""
    import closing
    mine, n = in_work(rec, stem), 0
    first = lambda o: (closing.tier(rec, o), order_class(rec, o) != 0, naming.sort_key(o["id"]))      # noqa: E731
    for o in sorted(may_pick(config, rec, stem, now), key=first):
        if n >= most:
            break
        if clash(rec, o, mine) is None and not any(x["status"] == "picked" and order_class(rec, x) == 0 and closing.tier(rec, x) <= closing.tier(rec, o)
                                                   for x in mine):
            mine, n = mine + [begun(config, rec, o)], n + 1
    return n


def room_classes(config, rec, info=None, now=None):
    """v21.2 (K3): every room in exactly one class, the first that fits (ROOM_CLASSES): working (a picked work order);
    waiting on a verdict (every work order in work reported); idle with an order it could pick; idle, held behind
    another agent's order (an order of its own needs one, all the way down); idle, held on a question or a run request
    (one waits on that, itself or through what it needs); idle with no work. -> {stem: class}"""
    import score
    info = score.needs(rec) if info is None else info
    out = {}
    for stem in rooms(config):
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
    """v21.2 (K3): the capacity record's new fields: each room's class, the reports queued past the inspector's limit, the longest a report has waited (minutes), the ready orders by kind and how many of them
    carry idle-agent points."""
    import score
    info = score.needs(rec)
    scores = score.table(config, rec)
    waiting = to_rule(rec)
    _, queued, _ = to_rule_now(config, rec, now=now)
    return {"rooms": room_classes(config, rec, info, now), 
            "queued": queued if enabled(config) else 0,
            "queued_why": rulings_cap(config)[1] if queued and enabled(config) else None,      # v22.2 (K2)
            "longest_wait": max((round((now - (o.get("since") or now)) / 60.0, 1) for o in waiting), default=0),
            "ready": {k: sum(1 for s in scores.values() if s["kind"] == k) for k in score.KINDS},
            "ready_idle": sum(1 for s in scores.values() if s["idle"])}


def as_watched(config, st, now=None, still=None):
    """The settings with the ceiling, the board's other settings and the rooms the watcher goes by now (its state's),
    while it turns: for the monitor, whose own are its start's. still: a halt or a shut gate, in which the watcher runs
    and works out no places: the ones it went by before it."""
    if type(st.get("max")) is not int or not (still or turning(st, now)):
        return config
    config = copy.copy(config)
    board = st.get("board")                       # v21.7; none from a watcher of an earlier kit
    config.board = dict(config.board, **(board if isinstance(board, dict) else {}))
    config.places = dict(config.places, **(st["settings"] if isinstance(st.get("settings"), dict) else {}))
    own = st["own"] if isinstance(st.get("own"), dict) else {}
    if isinstance(st.get("agents"), dict):        # v21.7: a room added or retired since the monitor's start
        config.agents = dict({s: a for s, a in config.agents.items() if a.get("type") not in ("room", "inspector")},
                             **{s: dict(config.agents.get(s) or {}, type=t, **({"places": own[s]} if own.get(s) else {}))
                                for s, t in st["agents"].items()})
    if isinstance(st.get("spaces"), dict):        # v2.0.0 (part 2, K1): one added since then
        config.spaces = st["spaces"]
    return config


def helpers(runs, stem, order):
    """v2.0.0 (part 4, K7): the types of the subagents that run on this order of the agent's, in the order they started."""
    n = naming.number_in("orders", order)
    return [r.get("type") or "subagent" for r in sorted(runs, key=lambda r: r.get("since") or 0)
            if r.get("stem") == stem and n is not None and naming.number_in("orders", r.get("order")) == n]


def lanes_view(config, rec=None, now=None, follow=False):
    """K5: what Lanes and `factory status` show now: the places, their landing, who has them, each agent's orders in work. follow
    (v21.5, K4): for the monitor, whose settings are its start's: the watcher's own are taken from its file as it turns.
    `factory status` reads factory.toml itself."""
    import board
    import placelog
    import seats
    rec = rec or (board.load(config.vault_dir) if board.exists(config.vault_dir) else None)
    st = read_state(config)
    config = as_watched(config, st, now) if follow else config
    mx = most(config)
    n = allowed(config, now)                  # review 2 of #57: at the caller's time, not the wall clock
    free, minutes = fillable(st, now) if mx else (0, 0)
    runs, waits, unread = seats.counted(config) if mx else ([], [], None)
    got = placelog.standing(config, runs, waits, n, time.time() if now is None else now, bool(st.get("holding")))
    if unread:                                # never 0 running: not known
        got.update(running=None, in_line=None, held={}, states=dict.fromkeys(got["states"]))
    agents, idle = {}, {}
    extra = {"waiting": 0, "queued": 0, "queued_why": None, "longest_wait": 0}
    if rec is not None:
        for stem in sorted(config.agents):
            mine = [{"order": o["id"], "status": o["status"], "repo": repo_of(rec, o), "subagents": helpers(runs, stem, o["id"])}
                    for o in busy(rec, stem)]
            if mine:
                agents[stem] = mine
        why = why_idle(config, rec, time.time() if now is None else now)    # v21.2 (K3)
        idle = {s: CLASS_WORDS[c] for s, c in why["rooms"].items() if c not in ("working", "verdict")}
        extra = dict({k: why[k] for k in ("queued", "queued_why", "longest_wait")}, waiting=len(to_rule(rec)))
    return dict({"max": mx, "next": next_step(config, st, time.time() if now is None else now) if mx else None,
                 "fillable": free, "fillable_minutes": minutes, "places": n, "used": got["running"], "borrowed": got["states"]["borrowed"],
                 "in_line": got["in_line"], "held": got["held"], "own": got["own"], "uncounted": unread or st.get("uncounted"),
                 "landing": st.get("landing"), "target": st.get("target"), "agents": agents, "idle": idle}, **extra)


def status_line(config, rec=None, now=None):
    """`factory status`'s one line."""
    v = lanes_view(config, rec, now)
    if not v["max"]:
        return "places: not counted, one order in work an agent (places.most is 0)"
    land = v["landing"] or {}
    said = ("the week lands at %s of %s" % (land["landing"], land["ceiling"]) if "landing" in land
            else land.get("why") or "no landing yet")
    if v["next"]:
        said += "; " + v["next"]
    if v["fillable"]:
        said += "; " + fillable_words(v["fillable"], v["fillable_minutes"])
    runs = "the running subagents cannot be counted (%s)" % v["uncounted"] if v["used"] is None else (
        "%d subagent%s running, %d on a borrowed place, %d in line" % (v["used"], "" if v["used"] == 1 else "s", v["borrowed"], v["in_line"]))
    return ("places: %d of %d at most, %s, %s; %d agent%s with an order in work; "
            "%d report%s queued%s, the longest waiting %s min" % (
                v["places"], v["max"], runs, said, len(v["agents"]),
                "" if len(v["agents"]) == 1 else "s", v["queued"], "" if v["queued"] == 1 else "s",
                " (%s)" % v["queued_why"] if v["queued_why"] else "", v["longest_wait"]))
