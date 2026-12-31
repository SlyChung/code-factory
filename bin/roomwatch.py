"""roomwatch.py -- v2.0.0 (part 4, K6): a room's agent that is dead or stuck is started again, with its orders. Standard library only.

One session answers for many repositories, so one that is gone stops them all. At each turn of the watcher:

    dead     it was up, claude runs in its session no more, and the owner did not take it down (`factory down` leaves a mark: bin/factory-up)
    stuck    it holds an order picked, its turn is over, none of its subagents runs and the line that tells it to go on brought nothing
             (theloop.stopped_agents, which finds it); or its turn runs, but no tool has for watch.room_silent_minutes, and it has none running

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

import halt

STATE = os.path.join("watch", "rooms.json")
GONE = 45                     # seconds a session is gone before it is taken as dead: another's restart ends it and starts it at once
AGAIN = 3600.0                # down or stuck again this soon after a restart: it did not take
SELDOM = 7200.0               # ... and then a try this often
GO_ON = ("Your session was started again by the kit: %s. You have in work: %s. The subagents you had are gone, and what they wrote is in each "
         "order's copy. For each, read `factory board show <wo>` and the copy as it stands, then give the rest of it to a subagent "
         "(method/the-loop.md). factory board jobs %s")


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


def given_up(config, stem):
    """Whether the kit's restart of this room did not take, and it has not gone on since."""
    return bool((read(config).get(stem) or {}).get("failing"))


def owner_took_it_down(config, stem, began):
    """Whether the owner's `factory down` came after this session began (factory-up's mark: <seconds>-<pid>-<a number>)."""
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "launch", stem + ".owner")), encoding="utf-8") as h:
            at = float(h.read().split("-")[0])
    except (OSError, ValueError):
        return False
    return at > (began or 0)


def looked_at(session):
    """Whether somebody has the session open: a room its owner is reading is theirs to go on with."""
    r = subprocess.run(["tmux", "list-clients", "-t", "=" + session], capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


def runs_a_tool(config, stem):
    """Whether a command of the room's own session runs, in the background too: not stuck then. Not read: it does."""
    import agentup
    return agentup.commands(config.session(stem)) is not False


def line(config, rec, stem, why):
    """What its new session begins with: its orders in work, each with its copy, or its list."""
    import copies
    import places
    import theloop
    work = places.busy(rec, stem) if rec is not None else []
    if not work:
        return theloop.start_line(config, stem, names=[])
    said = []
    for o in work:
        at = copies.path(config, o)
        said.append("%s (%s%s)" % (o["id"], o["status"], ", its copy %s" % at if at else ""))
    return GO_ON % (why, "; ".join(said), stem)


def silent(config, lane, now):
    """Its own turn runs and no tool of it has for watch.room_silent_minutes."""
    lane = lane or {}
    last = max([t for t in (lane.get("last_call"), lane.get("session_t0")) if t is not None], default=None)
    return (lane.get("state") == "working" and not lane.get("subs_running") and last is not None
            and halt.elapsed(config, last, now) >= config.watch["room_silent_minutes"] * 60)


def room_pass(config, now, lanes=None, running=None, start=None, stop=None, began=None, holding=None, looked=None, tool=None, tell=None):
    """The watcher's, before the loop's own. -> [(stem, what)]"""
    import agentup
    import board
    import fleetagent
    import fleetfresh
    import fleetwatch
    import floor
    import monitorwatch
    import places
    import theloop
    if halt.door(config) or monitorwatch.window_open(config, now):
        return []
    running = running or (lambda s: theloop.tmux_running(config, s))
    start = start or (lambda s, first: floor.session_start(config, s, first))
    stop = stop or (lambda s: floor.session_stop(config, s))
    looked = looked or (lambda s: looked_at(config.session(s)))
    tool = tool or (lambda s: runs_a_tool(config, s))
    holding = holding or (lambda: fleetwatch.pace_holds(config, now))
    if began is None:
        made = fleetagent.tmux_created()
        began = lambda s: made.get(config.session(s))                                         # noqa: E731
    lanes = theloop.read_lanes(config, now) if lanes is None else lanes
    loop = theloop.read_state(config)
    rec = board.load(config.vault_dir) if board.exists(config.vault_dir) else None
    state, out = read(config), []
    was = json.dumps(state, sort_keys=True)
    for stem in [s for s in state if s not in places.rooms(config)]:
        state.pop(stem)
    for stem in places.rooms(config):
        e, up = state.get(stem) or {}, running(stem)
        tries = [t for t in e.get("tries") or [] if now - t < SELDOM]
        if up:
            e = dict(e, up=began(stem) or e.get("up") or now)
            e.pop("down", None)
            lane = lanes.get(stem) or {}
            held = (loop.get("stuck") or {}).get(stem)
            busy = rec is not None and any(o["status"] == "picked" for o in places.busy(rec, stem))
            if held and held.get("session") == lane.get("session") and fleetwatch.turn_over(lane) and busy:
                why = "its turn was over with %s picked, and it did not go on when it was told" % held["order"]
            elif busy and silent(config, lane, now):
                why = "its turn stood still for %d minutes" % config.watch["room_silent_minutes"]
            else:
                why = None
            if why is None or looked(stem) or tool(stem):
                if why is None:
                    e.pop("failing", None)
                    if not tries:                      # it has stayed up since the last try
                        e.pop("told", None)
                state[stem] = dict(e, tries=tries)
                continue
        else:
            if e.get("up") is None or owner_took_it_down(config, stem, e["up"]):
                state.pop(stem, None)                  # never up while this was looking, or the owner's: theirs to start
                continue
            if stem in (loop.get("idle") or {}) and not (rec is not None and places.busy(rec, stem)):
                continue                               # it had nothing to do: the loop starts it when something comes
            first = "down" not in e
            e.setdefault("down", now)
            state[stem] = dict(e, tries=tries)
            if first:
                out.append((stem, "its session is gone: started again if it is not back in %d s" % GONE))
                continue
            why = "its session was gone"
            if halt.elapsed(config, e["down"], now) < GONE:
                continue
            wait = ("something else is open in its session (on Health)" if floor.session_holds(config, stem) == agentup.OTHER else
                    "the factory holds to its pace, and it had nothing in work" if holding() and not (rec is not None and places.busy(rec, stem))
                    else fleetfresh.no_environment(config, stem))
            if wait:
                out.append((stem, "not: down, not started again: %s" % wait))
                continue
        failed = None
        if tries and now - tries[-1] < AGAIN and not e.get("told"):
            failed = "%s, %d minutes after the kit had started it again" % (why, (now - tries[-1]) // 60)
        elif e.get("told") and tries:                  # told already: the next try is in a while
            state[stem] = dict(e, tries=tries, failing=e.get("failing") or now)
            continue
        else:
            if up:
                stop(stem)
            got = start(stem, line(config, rec, stem, why))
            e = dict(e, tries=tries + [now])
            if got in (floor.START_FAILED, floor.OCCUPIED):
                failed = "%s, and it did not start again: %s" % (why, got)
            elif got:                                  # another start came first, the owner's down, a halt: no try of the kit's
                state[stem] = dict(e, tries=tries)
                out.append((stem, "not started again: %s" % got))
                continue
            else:
                out.append((stem, "started again: %s" % why))
                e.pop("down", None)
                e["up"] = now
        if failed and not e.get("told"):
            e["told"] = e["failing"] = now
            (tell or _tell)(config, stem, failed, now)
            out.append((stem, "does not come back: the millwright and the owner are told (%s)" % failed))
        state[stem] = e
        _write(config, state)                          # a start takes minutes at worst: what was done is on record
    if json.dumps(state, sort_keys=True) != was:
        _write(config, state)
    return out


def _tell(config, stem, failed, now):
    import fleetagent
    import fleetwatch
    import floor
    subject = "%s does not come back" % stem
    floor.find(config, stem, "%s does not come back: %s. Its orders wait; factory attach %s shows what is there" % (stem, failed, stem), now,
               cause={"kind": "room down", "agent": stem})
    for s, a in sorted(config.agents.items()):
        if a["type"] == "millwright":
            fleetagent.file_letter(config, s, "%s-down" % stem.replace("_", "-"), subject, "a reply: what brought it down",
                                   "The kit started the room %s again and it did not take: %s. Find out why, as your charter's Diagnose says. The "
                                   "kit tries again every two hours." % (stem, failed), next_free=True, sender=fleetwatch.SENDER)
    fleetwatch.write_report(config, config.owner_mailbox, "%s-down" % stem.replace("_", "-"), subject,
                            "The kit started the room %s again and it did not take: %s. The millwright has a letter. The kit tries again every two "
                            "hours; `factory attach %s` shows what is there." % (stem, failed, stem), 1, now, ceiling=False, kind="room_report")
    if config.watch.get("alarm_cmd"):
        fleetwatch.run_alarm_cmd(config.watch["alarm_cmd"], "%s: %s" % (subject, failed))
