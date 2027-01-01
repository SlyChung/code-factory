"""roomwatch.py -- v2.0.0 (part 4, K6): a room's agent that is dead or stuck is started again, with its orders. Standard library only.

One session answers for many repositories, so one that is gone stops them all. At each turn of the watcher:

    dead     it was up, claude runs in its session no more, and the owner did not take it down (`factory down` leaves a mark: bin/factory-up)
    stuck    it holds an order picked, its turn is over, none of its subagents runs and the line that tells it to go on brought nothing
             (theloop.stopped_agents, which finds it); or its turn runs, and for watch.room_silent_minutes this has seen no tool call of it, no
             command and no subagent running

A stuck one is told to go on after watch.room_notice_minutes and started again at watch.room_restart_minutes; a dead one is started again at the
watcher's next turn. Its new session begins with a line that names each order it has in work, where it
stands and the copy its work is in. Its places are lent meanwhile (places.py, by theloop's own list of who is down).

One restart is made. Where it does not start, or it is dead or stuck again within an hour, the millwright has a letter in issues, the owner one and
watch.alarm_cmd, once; after that it is tried again every two hours. Nothing is started in a halt, under a shut gate, in an update's window, or
where the owner is looking at the session or has a program of their own in it.
"""
import json
import os
import subprocess
import time

import halt

STATE = os.path.join("watch", "rooms.json")
GONE = 45                     # seconds a session is gone before it is taken as dead: another's restart ends it and starts it at once
PASS = "*"                    # when the pass last ran, beside the rooms
AGAIN = 3600.0                # down or stuck again this soon after a restart: it did not take
SELDOM = 7200.0               # ... and then a try this often
IN_A_CALL = 4                 # times watch.room_silent_minutes, while a tool call is under way that is no command
KINDS = ("broke", "stood", "died")     # of a restart that did not take: claude did not start, the room stood still again, its session went again
MOMENT = 45.0                 # a turn or a subagent that ended so lately says nothing yet
FREED = 1800.0                # a subagent the count freed as silent (places.silent_minutes) is waited for this much longer
STEADY = 600.0                # up this long, it has come back: what was told of it is done with
GO_ON = ("Your session was started again by the kit: %s. %sfactory board jobs %s")
PICKED = ("You have in work: %s. The subagents you had are gone, and what they wrote is in each order's copy. For each, read `factory board show "
          "<wo>` and the copy as it stands, then give the rest of it to a subagent (method/the-loop.md). ")
REPORTED = "You have reported %s: wait for the verdict, and change nothing in the copy meanwhile. "


def path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], STATE))


def read(config):
    try:
        with open(path(config), encoding="utf-8") as h:
            got = json.load(h)
        return {k: v for k, v in got.items() if isinstance(v, dict)} if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(config, state):
    os.makedirs(os.path.dirname(path(config)), exist_ok=True)
    tmp = path(config) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(state, h, indent=1, sort_keys=True)
    os.replace(tmp, path(config))


def shut(config, now):
    """A turn with the usage gate shut: no room could go on, so what stood still meanwhile counts for nothing, however short the shut."""
    import places
    if places.rooms(config):
        state = read(config)
        state[PASS] = dict(state.get(PASS) or {}, shut=now)
        _write(config, state)


def shut_since(config, then):
    return ((read(config).get(PASS) or {}).get("shut") or 0) > (then or 0)


def spoken_to(config, stem, now):
    """Whether a line has just gone in, which its lane may not show yet, or words wait unsent in its box (as versions.at_rest)."""
    import typist
    import versions
    led, box = typist.read_ledger(config, stem), typist.box(typist.capture("tmux", config.session(stem) + ":"))
    left = led.get("unsent") or {}
    kits = box and (typist.own(box) or typist.digest(box) == left.get("hash") or left.get("pasted") and typist.pasted(box))      # a line of the kit's that did not go in
    # one that may have gone in, and no turn came of it (typist.DISPUTED), is typed again at each pass
    just = left.get("outcome") != typist.DISPUTED and abs(now - (led.get("typed") or 0)) < versions.TYPED_SECONDS
    return just or bool(box) and not kits


def lent(config, now):
    """The rooms the kit's restart did not bring back: their places are anybody's, but for a while after each new try."""
    return {s for s, e in read(config).items() if e.get("failing") and now - max(e.get("tries") or [0]) >= STEADY}


def given_up(config, stem):
    """Whether the kit's restart of this room did not take, and it has not gone on since."""
    return bool((read(config).get(stem) or {}).get("failing"))


def tried_again(config, stem, now):
    """Whether a room given up on is in a session begun since, by a later try, that has not had STEADY yet to show what it does."""
    import fleetagent
    failing, began = (read(config).get(stem) or {}).get("failing"), fleetagent.tmux_created().get(config.session(stem))
    return bool(failing and began) and began > failing and halt.elapsed(config, began, now) < STEADY


def has_it(config, stem, now):
    """Whether this starts a room that is down again, or tells of it: not one it never saw up, nor one it cannot start for now, nor while it does
    not look at the rooms at all (room_pass), as where a pass before it fails."""
    import places
    state = read(config)
    e, last = state.get(stem), state.get(PASS) or {}
    looked = max(last.get("t") or 0, last.get("shut") or 0)
    return e is not None and not e.get("waits") and halt.elapsed(config, looked, now) <= max(
        STEADY, 2 * min(last.get("pace") or 0, places.GAP))        # the first pass after a shut gate has all that time for its pace


def subagents(config, stem, now):
    """Whether a subagent of a room's or an inspector's runs by the count, or is silent for less than an hour. No where the count cannot be read."""
    import places
    import seats
    return places.enabled(config) and seats.counted(config)[2] is None and (stem in seats.live(config, now, silent=True) or freed(config, stem, now))


def rests_in_line(config, stem):
    """Whether a room stands in line for a place and ended its turn since, as it is told to: one whose turn hangs stands there too."""
    import seats
    import theloop
    ended = theloop.turn_ended(config, stem) or 0
    return any(w["stem"] == stem and not w.get("tidy") and ended >= w["since"] for w in seats.waiting(config))


def goes_on(config, stem, now, lane=None):
    """Whether a room the kit could not bring back, or that stopped, works after all, with no subagent of its (subagents). By the rooms' pass's own
    rules (silent): a call is under way, or it used a tool lately; since that was found, its turn not over since. Not by what is no sign of it: a
    command it left running, or a count nobody can read."""
    import theloop
    st, e, lane = theloop.read_state(config), read(config).get(stem) or {}, lane or {}
    found = max((st.get("stopped_looked") or now) if stem in (st.get("stopped_found") or {}) else 0, e.get("failing") or 0, theloop.turn_ended(config, stem) or 0)
    still, most = e.get("still") or {}, config.watch["room_silent_minutes"] * 60
    call = lane.get("in_call") or lane.get("session") is None and still.get("call")      # the monitor forgets a session after half an hour
    called = call and (lane.get("last_call") or (still.get("sig") or [None, None])[1]) or 0
    return any(t > found and halt.elapsed(config, t, now) < long for t, long in ((theloop.turn_worked(config, stem) or 0, most), (called, most * IN_A_CALL)))


def owner_took_it_down(config, stem, began):
    """Whether the owner's `factory down` came after this session began (factory-up's mark: <seconds>-<pid>-<a number>), and no start they asked for
    after it has undone it (<agent>.undone holds the mark then)."""
    def mark(kind):
        try:
            with open(config.at_root(os.path.join(config.layout["tools_dir"], "launch", "%s.%s" % (stem, kind))), encoding="utf-8") as h:
                return h.read().strip()
        except (OSError, ValueError):
            return ""
    said = mark("owner")
    try:
        return said != mark("undone") and float(said.split("-")[0]) > (began or 0)
    except ValueError:
        return False


def being_restarted(config, stem, now):
    """Whether a `factory restart` of it is under way (factory-up's mark: <seconds>-<pid>): it stops all it was given, then starts one after another."""
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "launch", stem + ".restarting")), encoding="utf-8") as h:
            at, pid = (int(x) for x in h.read().split("-"))
    except (OSError, ValueError):
        return False
    try:
        os.kill(pid, 0)
    except PermissionError:
        pass                                           # another user's: it runs
    except (OSError, OverflowError):
        return False
    return abs(now - at) < AGAIN


def looked_at(session):
    """Whether somebody has the session open: a room its owner is reading is theirs to go on with."""
    r = subprocess.run(["tmux", "list-clients", "-t", "=" + session, "-F", "#{client_activity}"], capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


def runs_a_tool(config, stem):
    """Whether a command of the room's own session runs, in the background too: not stuck then. Not read: it does."""
    import agentup
    return agentup.commands(config.session(stem)) is not False


def freed(config, stem, now):
    """Whether a subagent of its that the count freed as silent may run yet: an hour in all, as a call of the room's own has."""
    import seats
    try:
        ended = seats.count.read(config)["ended"]
    except (seats.count.Unreadable, OSError):
        return True
    return any(x.get("stem") == stem and x.get("entry") and now - (x.get("t") or x.get("silent") or 0) < FREED
               and not seats.count._dead(x["entry"].get("process")) for x in ended)


def at_work(config, stem, tool=None, now=None):
    """Whether something of the room's runs: a command, or a subagent by the kit's own count, as the monitor forgets one it hears nothing of for
    five minutes; or it stands in line for a place, which it would lose, but not for its housekeeping alone. What cannot be read runs, and with places.most 0 none is counted."""
    import places
    import seats
    runs, waits, unread = seats.counted(config)
    return not places.enabled(config) or bool(unread) or any(
        r["stem"] == stem for r in runs + [w for w in waits if not w.get("tidy")]) or freed(
        config, stem, time.time() if now is None else now) or (tool or (lambda s: runs_a_tool(config, s)))(stem)


def just_ended(config, stem, now):
    """Whether its turn, or a subagent of its, ended a moment ago: what a subagent found may not have reached it yet, and its lane is written each 15 s."""
    import seats
    import theloop
    ends = [theloop.turn_ended(config, stem)]
    try:
        ends += [x.get("t") for x in seats.count.read(config)["ended"] if x.get("stem") == stem]
    except (seats.count.Unreadable, OSError):
        pass
    return any(type(t) in (int, float) and now - t < MOMENT for t in ends)


def line(config, rec, stem, why):
    """What its new session begins with: its orders in work, each with its copy, or its list."""
    import copies
    import places
    import theloop
    work = places.busy(rec, stem) if rec is not None else []
    if not work:
        return theloop.start_line(config, stem, names=[])

    def said(status):
        each = [(o["id"], copies.path(config, o)) for o in work if (o["status"] == "picked") == (status == "picked")]
        return "; ".join("%s (%s%s)" % (oid, status, ", its copy %s" % at if at else "") for oid, at in each)
    picked, reported = said("picked"), said("reported")
    return GO_ON % (why, (PICKED % picked if picked else "") + (REPORTED % reported if reported else ""), stem)


def turn_is_over(config, e, stem, lane, worked):
    """Whether its Stop hook ended its last turn, whatever the monitor says, which may have missed it: nothing worked, went in or read idle since."""
    import theloop
    import typist
    ended = theloop.turn_ended(config, stem)
    return ended is not None and ended >= max(worked or 0, lane.get("last_call") or 0, typist.read_ledger(config, stem).get("typed") or 0,
                                              e.get("up") or 0, e.get("rested") or 0)


def not_begun(config, e, stem, lane, now, worked):
    """Whether a session the kit started (e["begun"]: when, the session before it, and from when it is waited for) shows no sign of a turn within watch.room_restart_minutes: it may
    stand at a login."""
    import theloop
    if not e.get("begun"):
        return False
    at, before, since = e["begun"]
    if max(worked or 0, lane.get("last_call") or 0, theloop.turn_ended(config, stem) or 0) >= at or lane.get("session") not in (None, before):
        e.pop("begun")
        return False
    return halt.elapsed(config, since, now) >= config.watch["room_restart_minutes"] * 60


def silent(config, e, lane, now, tool, worked=None, over=lambda: False, picked=False):
    """Whether its own turn has run for watch.room_silent_minutes with no tool call, no command and no subagent, as this has seen it turn after turn
    (e["still"]). The last call's own time says less: it is when a tool started, before a wait for a subagent or in a turn before this one. worked: when its hooks last saw a tool.
    The monitor calls a turn it hears nothing of "stale", then "offline": its session is up, so it is a turn that stands still, if it was under way when it was last heard, or an
    order is picked: with one, a turn that is over unheard of the monitor stands still too. One with a
    call under way, to an MCP server say, has longer."""
    if (lane.get("state") not in ("working", "stale", "offline") or lane.get("subs_running")
            or not picked and (lane["state"] == "offline" and not e.get("still") or over()) or tool()):      # one at its prompt goes "offline" too, when it is not heard of
        e.pop("still", None)
        if lane.get("state") == "idle":
            e["rested"] = now
        return False
    # the monitor forgets a session it hears nothing of for half an hour, and the call under way in it
    seen, sig = e.get("still") or {}, [lane.get("session"), lane.get("last_call"), worked]
    had = seen.get("sig") or [None]
    lost = sig[0] is None and had[0] is not None
    if had[1:] != sig[1:] or had[0] != sig[0] and not lost:
        seen = {"sig": sig, "since": now}
    call = lane.get("in_call", lane["state"] == "working") or lost and seen.get("call")
    seen = e["still"] = dict(seen, sig=seen["sig"] if lost else sig, call=bool(call))
    return halt.elapsed(config, seen["since"], now) >= config.watch["room_silent_minutes"] * 60 * (
        IN_A_CALL if call else 1)


def room_pass(config, now, lanes=None, running=None, start=None, stop=None, began=None, holding=None, looked=None, tool=None, tell=None,
              gate_shut=None, failed_at=None):
    """The watcher's, after the loop's own, which finds the rooms that stopped. failed_at: a list for what went wrong with one room. -> [(stem, what)]"""
    import agentup
    import board
    import fleetagent
    import fleetfresh
    import fleetwatch
    import floor
    import housekeep
    import monitorwatch
    import places
    import theloop
    import typist
    if halt.door(config) or monitorwatch.window_open(config, now):
        return []
    running = running or (lambda s: theloop.tmux_running(config, s))
    start = start or (lambda s, first, asked: floor.session_start(config, s, first, asked=asked))
    stop = stop or (lambda s: floor.session_stop(config, s))
    looked = looked or (lambda s: looked_at(config.session(s)))
    gate_shut = gate_shut or (lambda: fleetwatch.gate_is_shut(config, now + time.monotonic() - t0))
    t0, made = time.monotonic(), False
    holding = holding or (lambda: fleetwatch.pace_holds(config, now))
    began_now = began or (lambda s: fleetagent.tmux_created().get(config.session(s)))
    if began is None:
        created = fleetagent.tmux_created()
        began = lambda s: created.get(config.session(s))                                         # noqa: E731
    given, lanes = lanes, theloop.read_lanes(config, now) if lanes is None else lanes
    loop = theloop.read_state(config)
    rec = board.load(config.vault_dir) if board.exists(config.vault_dir) else None
    state, out, broke, failed_at = read(config), [], False, [] if failed_at is None else failed_at
    was = json.dumps(state, sort_keys=True)
    last = state.pop(PASS, None) or {}
    for stem in [s for s in state if s not in places.rooms(config)]:
        state.pop(stem)
    if places.missed(last.get("t"), now, last.get("pace")) or last.get("shut"):     # what stood still was not looked at meanwhile
        for e in state.values():
            if e.get("still"):
                e["still"]["since"] = now
            if e.get("begun"):
                e["begun"] = e["begun"][:2] + [now]
    state[PASS] = {"t": now, "pace": now - last["t"]} if last.get("t") else {"t": now}

    def one(stem):
        """-> True: the pass ends with this one."""
        nonlocal made, broke, lanes, rec
        asked = agentup.asked(config, stem)            # an owner's down from here on ends the start
        e, up = dict(state.get(stem) or {}), running(stem)
        tries = [t for t in e.get("tries") or [] if now - t < SELDOM]
        if made and given is None:                     # a start takes minutes, and the others went on meanwhile
            lanes, made = theloop.read_lanes(config, now + time.monotonic() - t0), False
            rec = board.load(config.vault_dir) if rec is not None else None
        if up:
            was, e = e.get("up"), dict(e, up=began(stem) or e.get("up") or now)
            if was and e["up"] != was:                 # another session: how the one before it stood says nothing of this one
                e.pop("still", None)
                e.pop("rested", None)
            e.pop("down", None)
            e.pop("waits", None)
            if "kits" in e and began(stem):
                if e["kits"] is None:
                    e["kits"] = e["up"]                # it could not be read when it was started
                elif e["up"] != e["kits"]:             # not the session the kit started: what befalls this one is its own
                    e, tries = {k: v for k, v in e.items() if k not in ("failing", "told", "begun", "kits") + KINDS}, []
            lane = lanes.get(stem) or {}
            if lane.get("pane"):                       # no monitor: nothing says whether its subagents run
                lane = {}
            held = (loop.get("stuck") or {}).get(stem)
            busy = rec is not None and any(o["status"] == "picked" for o in places.busy(rec, stem))
            worked = theloop.turn_worked(config, stem)
            still = silent(config, e, lane, now, lambda: at_work(config, stem, tool, now), worked,
                           lambda: turn_is_over(config, e, stem, lane, worked), busy)
            unbegun = not_begun(config, e, stem, lane, now, worked)
            worked = max(worked or 0, lane.get("last_call") or 0)
            if held and held.get("since", now) < e["up"]:
                held = None                            # a turn of the session before this one, which the monitor's lane may still show
            if held and worked <= held.get("at", now) and lane and held.get("session") == lane.get("session") and fleetwatch.turn_over(lane) and busy:
                why = "its turn was over with %s picked, and it did not go on when it was told" % held["order"]
            elif still:
                why = "its turn stood still for %d minutes" % (halt.elapsed(config, e["still"]["since"], now) // 60)
            elif unbegun:
                why = "it came up, and its first turn did not begin"
            else:
                why = None
            if why is not None and owner_took_it_down(config, stem, e["up"]):
                state.pop(stem, None)                  # the owner is closing it now
                return None
            nothing = why and fleetfresh.no_environment(config, stem)
            if nothing:                                # closed, it could not start: it keeps what it knows
                out.append((stem, "not: %s; not started again: %s" % (why, nothing)))
            # the owner's restart has come to it, or will; a prompt of its waits for them, or it is put in the background for a program of theirs; or its housekeeping runs, which ends in minutes
            theirs = why and (being_restarted(config, stem, now + time.monotonic() - t0) or typist.at_prompt(config, stem) or housekeep.open_run(config, stem)
                              or floor.session_holds(config, stem) in (agentup.STOPPED, agentup.OTHER))
            if why is None or nothing or theirs or looked(stem) or spoken_to(config, stem, now + time.monotonic() - t0) or at_work(config, stem, tool, now):
                if why is None and e.get("failing") and now - e["up"] >= STEADY and (
                        worked >= max(e["up"] + STEADY, e["failing"]) or rec is not None and not busy and fleetwatch.turn_over(lane)):
                    # it has worked, or has nothing to: it came back, and what is next is a fault of its own. One not looked at has not
                    e, tries = {k: v for k, v in e.items() if k not in ("failing", "told") + KINDS}, []
                if e.get("still") and looked(stem):
                    e["still"]["since"] = now          # its time begins when its owner leaves it
                state[stem] = dict(e, tries=tries)
                return None
        else:
            if e.get("up") is None or owner_took_it_down(config, stem, e["up"]):
                state.pop(stem, None)                  # never up while this was looking, or the owner's: theirs to start
                return None
            if stem in (loop.get("idle") or {}) and not (rec is not None and places.busy(rec, stem)):
                told = (loop.get("told") or {}).get(stem) or []
                if rec is None or not any(theloop.told_key(o) in told for o in theloop.work_on_list(config, rec, stem, now)):
                    state[stem].pop("waits", None)     # a look at it that failed is over too
                    return None                        # it had nothing to do: the loop starts it when something comes it was not told of
            first = "down" not in e
            e.pop("still", None)
            e.setdefault("down", now)
            state[stem] = dict(e, tries=tries)
            if first:
                out.append((stem, "its session is gone: started again if it is not back in %d s" % GONE))
                return None
            if being_restarted(config, stem, now + time.monotonic() - t0):
                return None
            why = "its session was gone"
            if halt.elapsed(config, e["down"], now) < GONE:
                return None
            long = ("somebody has its session open" if looked(stem) else "something else is open in its session (on Health)" if floor.session_holds(config, stem) == agentup.OTHER
                    else "its housekeeping run is open: it ends, or is put back, first" if housekeep.open_run(config, stem)
                    else fleetfresh.no_environment(config, stem))
            e.pop("waits", None)
            if long:                                   # nothing this does ends that, a terminal left open on it too: the millwright has a letter (has_it, restarts.tell_down)
                e["waits"] = long
            state[stem] = dict(e, tries=tries)
            wait = (long if long else "the factory holds to its pace, and it had nothing in work"
                    if holding() and not (rec is not None and places.busy(rec, stem))
                    else "another room's start has just failed" if broke else
                    "its last start failed minutes ago (on Health)" if not tries and floor.start_failed(config, stem, now) else None)
            if wait:
                out.append((stem, "not: down, not started again: %s" % wait))
                return None
        failed, unstarted, got = None, False, None
        if tries and now - tries[-1] < AGAIN and not e.get("told"):
            failed = "%s, %d minutes after the kit had started it again" % (why, (now - tries[-1]) // 60)
        elif e.get("told") and tries:                  # told already: the next try is in a while
            state[stem] = dict(e, tries=tries, failing=e.get("failing") or now)
            return None
        elif broke:
            out.append((stem, "not: %s; not started again yet: another room's start has just failed" % why))
            return None
        elif gate_shut():                              # since this turn began
            out.append((stem, "not: %s; not started again: the usage gate is shut" % why))
            return None
        elif halt.door(config) or monitorwatch.window_open(config, now + time.monotonic() - t0):
            out.append((stem, "not: %s; not started again: the factory was halted, or an update's window opened" % why))
            return True
        else:
            says = line(config, rec, stem, why)
            made, before = True, now + int(time.monotonic() - t0)      # a down of the owner's during the start is later than this
            e.pop("still", None)
            state[stem] = dict(e, tries=tries + [before], kits=None)   # a try from here on, whatever becomes of this
            _write(config, state)
            try:
                if up:
                    stop(stem)
                got = start(stem, says, asked)
            except Exception as problem:
                failed_at.append(problem)
                got = floor.START_FAILED
            at = now + int(time.monotonic() - t0)      # others' starts came before it
            try:
                kits = began_now(stem)
            except OSError:
                kits = None
            e = dict(e, tries=tries + [at], kits=kits or (0 if got else None))      # by tmux's own time of it, as `now` may lag
            broke = unstarted = got == floor.START_FAILED      # each may wait minutes, and the next would mostly fail of the same
            if got in (floor.START_FAILED, floor.OCCUPIED):
                failed = "%s, and it did not start again: %s" % (why, got)
            elif got:                                  # another start came first, the owner's down, a halt: no try of the kit's
                state[stem] = dict({k: v for k, v in e.items() if k != "kits"}, tries=tries)
                out.append((stem, "not started again: %s" % got))
                return None
            else:
                out.append((stem, "started again: %s" % why))
                e.pop("down", None)
                e["up"], e["begun"] = before, [at, (lanes.get(stem) or {}).get("session"), at]
                _up_again(config, stem)
        if failed and not e.get("told"):
            kind = "broke" if unstarted else None if got else "stood" if up else "died"
            same = kind and any(o.get(kind) and now - o[kind] < AGAIN for s, o in state.items() if s != stem)
            e.update(told=now, failing=now, **({kind: now} if kind and not same else {}))     # when a letter went, for the others
        state[stem] = e
        _write(config, state)                          # a start takes minutes at worst: what was done is on record, before it is told
        if failed and e["told"] == now:
            lost = (tell or _tell)(config, stem, failed, now, letters=not same)
            out.append((stem, "does not come back: %s (%s)%s" % ("on Health, as another room did the same" if same else
                                                                 "the millwright and the owner are told", failed, lost or "")))

    for stem in places.rooms(config):
        try:
            if one(stem):
                break
        except Exception as problem:                   # one room's: the others are looked at, and what is known is kept
            failed_at.append(problem)
            out.append((stem, "not: the look at it failed: %s" % type(problem).__name__))
            if stem in state:
                state[stem] = dict(state[stem], waits="the look at it failed")
    if json.dumps(state, sort_keys=True) != was:
        _write(config, state)
    return out


def _up_again(config, stem):
    """Its places are its own from now, not from the loop's next look (places._wants, places.set_aside), and nothing owed to the session before goes into
    this one."""
    import theloop
    loop = theloop.read_state(config)
    had = json.dumps(loop, sort_keys=True)
    for key in ("down", "stuck", "stopped", "clears_owed", "starts_owed", "clear_checks"):
        if isinstance(loop.get(key), dict):
            loop[key].pop(stem, None)
    if isinstance(loop.get("aside"), list):
        loop["aside"] = [s for s in loop["aside"] if s != stem]
    if json.dumps(loop, sort_keys=True) != had:
        theloop.write_state(config, loop)


def _tell(config, stem, failed, now, letters=True):
    """On Health; and a letter to the millwright, one to the owner and watch.alarm_cmd, but for a start that fails as another's did within the
    hour: one cause is told once. -> what could not be told, in words, or ""."""
    import fleetagent
    import fleetwatch
    import floor
    subject = "%s does not come back" % stem
    more = " Other rooms that fail the same way within the hour are on Health alone."

    def health():
        floor.find(config, stem, "%s does not come back: %s. Its orders wait; factory attach %s shows what is there" % (stem, failed, stem), now,
                   cause={"kind": "room down", "agent": stem})

    def millwright():
        for s, a in sorted(config.agents.items()):
            if a["type"] == "millwright":
                fleetagent.file_letter(config, s, "%s-down" % stem.replace("_", "-"), subject, "a reply: what brought it down",
                                       "The kit started the room %s again and it did not take: %s. Find out why, as your charter's Diagnose says. The "
                                       "kit tries again every two hours.%s" % (stem, failed, more), next_free=True, sender=fleetwatch.SENDER)

    def owner():
        fleetwatch.write_report(config, config.owner_mailbox, "%s-down" % stem.replace("_", "-"), subject,
                                "The kit started the room %s again and it did not take: %s. The millwright has a letter. The kit tries again every two "
                                "hours; `factory attach %s` shows what is there.%s" % (stem, failed, stem, more), 1, now, ceiling=False,
                                kind="room_report")

    def alarm():
        if config.watch.get("alarm_cmd"):
            problem = fleetwatch.run_alarm_cmd(config.watch["alarm_cmd"], "%s: %s" % (subject, failed))
            fleetwatch.record(config, {"kind": "alarm_cmd", "t": now, "ok": problem is None, "error": problem})     # Health shows one that failed
            return problem
    lost = []
    for what in (health, millwright, owner, alarm) if letters else (health,):
        try:
            problem = what()
            if what is alarm and problem:
                lost.append("alarm: %s" % problem)
        except Exception as problem:                   # one that cannot be told keeps nothing from the others
            lost.append("%s: %s" % (what.__name__, type(problem).__name__))
    return "; not told: " + ", ".join(lost) if lost else ""
