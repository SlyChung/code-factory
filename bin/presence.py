"""presence.py -- v18.4 (K6, K7): the owner says he is at the console, and pokes one agent.

`factory here [minutes]` opens a window: every agent with work in flight (an order in the kit's record not finished:
its trade, and whoever the order waits on) is told one fixed line, once per window. A second call while it is open
extends it and tells nobody; `factory here --end` closes it. With the usage gate shut nobody is told and no window
opens. The record is <tools_dir>/watch/here.json: since, until, who was told. The dashboard's button calls here() with
one of runs.here_lengths, and shows the time left on every page.

`factory poke <agent>` gives one agent the kit's own line to read its mailbox: an agent factory.toml names, at most once
a minute each (<tools_dir>/watch/owner-pokes.jsonl). With the usage gate shut it asks first: the poke is the owner's.
No text from anywhere else ever reaches an agent: both lines are fixed here.
"""
import json
import os
import time

HERE_RECORD = os.path.join("watch", "here.json")
POKES = os.path.join("watch", "owner-pokes.jsonl")
POKE_EVERY = 60
HERE_LINE = ("The owner is at the console until %s. File now what you will need him for, the most blocking first, "
             "requests of one shape in order with after:.")
POKE_LINE = "Read your mailbox: %s/"


class Refused(Exception):
    """Not done, and why."""


class Ask(Exception):
    """The usage gate is shut: the owner says yes first."""


def at(config, rel):
    return config.at_root(os.path.join(config.layout["tools_dir"], rel))


def _gate(config):
    import fleetwatch
    return lambda: fleetwatch.gate_is_shut(config)


def _poke(config, plain=False):
    import fleetagent
    return lambda stem, line: fleetagent.poke(config, stem, None, None, line=line, plain=plain)


def halted(config):
    """V20, the halt (H2): nothing gets through a halt, the owner's poke and "I'm here" included (the rulings of
    2026-12-10 evening, 11): he resumes first."""
    import halt
    refused = halt.door(config)
    if refused:
        raise Refused("nothing typed: " + refused)


def read(config):
    try:
        with open(at(config, HERE_RECORD), encoding="utf-8") as h:
            rec = json.load(h)
        return rec if isinstance(rec, dict) else {}
    except (OSError, ValueError):
        return {}


def write(config, rec):
    path = at(config, HERE_RECORD)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(rec, h, sort_keys=True)
    os.replace(tmp, path)


def in_flight(config):
    """The agents with work in flight: each order not finished, its trade and whoever it waits on now. Sorted."""
    import floor
    out = set()
    for o in floor.orders(config).values():
        if o.get("stage") in ("code done", floor.WITHDRAWN):
            continue
        for stem in (o.get("trade"), floor.waits_on(config, o)):
            if stem and stem in config.agents:
                out.add(stem)
    return sorted(out)


def clock(config, t):
    import fleetwatch
    return fleetwatch.clock_text(config, t)


def filed(config, since, until):
    """The run requests filed inside [since, until]: by their files' times, in the queue, handled/ and withdrawn/."""
    import fleetruns
    n = 0
    queue = fleetruns.queue(config)
    for d in (queue, os.path.join(queue, config.layout["handled"]), os.path.join(queue, fleetruns.WITHDRAWN)):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for name in names:
            if not name.endswith(".md") or name.endswith(".verdict.md"):
                continue
            try:
                t = os.lstat(os.path.join(d, name)).st_mtime
            except OSError:
                continue
            if since <= t <= until:
                n += 1
    return n


def state(config, now):
    """-> {open, since, until, told, filed}: told and filed count the window open now, or the last one."""
    rec = read(config)
    since, until = rec.get("since"), rec.get("until")
    if not isinstance(since, (int, float)) or not isinstance(until, (int, float)):
        return {"open": False, "since": None, "until": None, "told": 0, "filed": 0}
    return {"open": since <= now < until, "since": since, "until": until, "told": len(rec.get("told") or []),
            "filed": filed(config, since, min(now, until))}


def here(config, minutes, now, gate_shut=None, poke=None):
    """Open a window of minutes (runs.here_minutes when None), or extend the one open. -> {until, told, extended,
    refused}."""
    minutes = config.runs["here_minutes"] if minutes is None else minutes
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not 1 <= minutes <= 480:
        raise Refused("the minutes are a number from 1 to 480")
    gate_shut = gate_shut or _gate(config)
    poke = poke or _poke(config)
    halted(config)
    rec = read(config)
    if isinstance(rec.get("until"), (int, float)) and rec.get("since", now + 1) <= now < rec["until"]:
        rec["until"] = max(rec["until"], now + minutes * 60)
        write(config, rec)
        return {"until": rec["until"], "told": [], "extended": True, "refused": None}
    if gate_shut():
        return {"until": None, "told": [], "extended": False,
                "refused": "the usage gate is shut: nobody was told, and no window is open"}
    until = now + minutes * 60
    line = HERE_LINE % clock(config, until)
    told = in_flight(config)
    for stem in told:
        poke(stem, line)
    write(config, {"since": now, "until": until, "told": told})
    return {"until": until, "told": told, "extended": False, "refused": None}


def end(config, now):
    rec = read(config)
    if isinstance(rec.get("until"), (int, float)) and rec["until"] > now:
        rec["until"] = now
        write(config, rec)
        return True
    return False


def last_pokes(config):
    out = {}
    try:
        with open(at(config, POKES), encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                    out[e["agent"]] = max(out.get(e["agent"], 0), float(e["t"]))
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return out


def poke_agent(config, stem, now, anyway=False, gate_shut=None, poke=None, by="terminal"):
    """One agent, the kit's line. Raises Refused (not in factory.toml, poked inside the minute) or Ask (the gate is shut
    and the owner has not said yes). -> what fleetagent.poke said."""
    if not isinstance(stem, str) or stem not in config.agents:
        raise Refused("%r is not an agent of factory.toml" % (stem,))
    halted(config)                         # V20, the halt (H2): before the gate; `anyway` does not get through
    last = last_pokes(config).get(stem)
    if last is not None and now - last < POKE_EVERY:
        raise Refused("%s was poked %d s ago: once a minute" % (stem, int(now - last)))
    if not anyway and (gate_shut or _gate(config))():
        raise Ask("the usage gate is shut: poke %s anyway?" % stem)
    # v20.4 (K3): the owner's poke is answered in plain words: sent, or not sent and why
    said = (poke or _poke(config, plain=True))(stem, POKE_LINE % os.path.join(config.correspondence, config.mailbox(stem)))
    path = at(config, POKES)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "a", encoding="utf-8") as h:
        h.write(json.dumps({"t": now, "agent": stem, "by": by}) + "\n")
    return said


def lib():
    import fleetlib
    return fleetlib


def here_body(argv, ctx):
    """factory here [minutes] | factory here --end"""
    config = lib().config()
    now = time.time()
    if argv == ["--end"]:
        print("the window is closed" if end(config, now) else "no window was open")
        return
    if len(argv) > 1 or (argv and not argv[0].isdigit()):
        lib().refuse("usage: factory here [minutes] | factory here --end")
    try:
        got = here(config, int(argv[0]) if argv else None, now)
    except Refused as problem:
        lib().refuse(str(problem))
    if got["refused"]:
        lib().refuse(got["refused"])
    if got["extended"]:
        print("here until %s; told nobody again" % clock(config, got["until"]))
    else:
        print("here until %s; told %s" % (clock(config, got["until"]), ", ".join(got["told"]) or "nobody (no work in flight)"))


def poke_body(argv, ctx):
    """factory poke <agent>"""
    config = lib().config()
    if len(argv) != 1:
        lib().refuse("usage: factory poke <agent>")
    now = time.time()
    try:
        print(poke_agent(config, argv[0], now))
        return
    except Refused as problem:
        lib().refuse(str(problem))
    except Ask as question:
        try:
            answer = input("%s [y/N] " % question)
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            lib().refuse("not poked: %s" % question)
    try:
        print(poke_agent(config, argv[0], now, anyway=True))
    except Refused as problem:
        lib().refuse(str(problem))
