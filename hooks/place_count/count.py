#!/usr/bin/env python3
"""count.py -- v2.0.0 (part 4, K3 and K4): a place is one running subagent, and a hook refuses one past the limit. Standard library only.

A room's and the inspector's settings run `count.py --config <factory.toml> <stem>` on seven of Claude Code's hook events
(code.claude.com/docs/en/hooks; what each says was read off Claude Code 2.1.358 on 2026-12-31):

  PreToolUse     Agent (Task, by its older name): may this subagent start? No: one line, and the start is refused. Yes: its place is taken
                 here, before it runs, so two rooms that ask for the last one at once cannot both have it. SendMessage to a subagent that
                 has ended starts it again, and asks the same way
  PostToolUseFailure, PermissionDenied   the call was let through and started nothing: its place is free, so it may be made again at once
  SubagentStart  the subagent runs: its id joins the place taken for it
  SubagentStop   it ended: its place is free
  SessionStart, SessionEnd   what an earlier session of this agent held is free

What is counted. A subagent's place is its own, but one that waits on a helper of its own lends it the place: a subagent with helpers running
costs what they cost, and one at least. So a parent and its first helper hold one place, and a parent waiting never stops the factory.

Who may start one. The factory has so many places (`places` in <tools_dir>/floor/places.json, the watcher's), and each room and the inspection
a baseline (config.baseline). Under its baseline an agent is an owner: its place may be lent, and then it has the very next one that frees.
Past it, it borrows what nobody waits for. Who waits stands in line (`waiting`): goal work before the punch list, then owners first, then
the higher score, then the longest wait; a place is kept for the one in front. The watcher tells it (bin/seats.py), and a claim not taken up in
places.claim_minutes after that is dropped. One whose agent cannot be told for as long (its turn runs) keeps its turn in line, and no place
empty. With no figure of the watcher's (it stopped), an agent has its baseline and no more.

No place is lost to a crash: at each question a place is freed whose session's process is gone, whose subagent Claude Code has marked
finished, whose transcript has said nothing for places.silent_minutes, or that was taken and never started.

Records, in <tools_dir>/floor/: subagents.json (what runs and who waits, under subagents.lock) and subagents.jsonl, one line for each start,
end, refusal and claim told, never trimmed: the state is read back from it where the first cannot be read. Where neither can, an agent's own
count is taken from its session's folder, and it has its baseline and no more; Health says so.
"""
import fcntl
import json
import os
import re
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [p for p in (os.path.dirname(HERE),) if p not in sys.path]
import names as naming  # noqa: E402  (hooks/)

STARTS = ("Agent", "Task")
LOCK_SECONDS = 4              # the hook has ten; a lock held longer than this is a count that cannot be read
UNSTARTED_SECONDS = 60        # a place taken for a start that never came (another hook or a rule refused it)
BACK_SECONDS = 2 * 86400      # how far back the log is read for the state
STALE = 600                   # as places.STATE_STALE: the watcher's figure older than this is none
ENDED_KEPT = 200              # the ended subagents remembered, for a message that starts one again
REMEMBERED = ("stem", "agent", "name", "order", "type", "parent", "folder")
CLAIM_MOST = 4                # the starts one claim stands for: an agent that asks again and again is not in line for more


class Unreadable(Exception):
    """What runs cannot be told."""


# ---------------------------------------------------------------- where it is kept

def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "floor"))


def state_path(config):
    return os.path.join(folder(config), "subagents.json")


def log_path(config):
    return os.path.join(folder(config), "subagents.jsonl")


class locked:
    """The count's lock, for a read and the write that follows it."""

    def __init__(self, config, seconds=LOCK_SECONDS):
        self.path, self.seconds = os.path.join(folder(config), "subagents.lock"), seconds

    def __enter__(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.h = open(self.path, "a")
        except OSError as problem:
            raise Unreadable("no lock: %s" % problem)
        until = time.monotonic() + self.seconds
        while True:
            try:
                fcntl.flock(self.h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.monotonic() > until:
                    self.h.close()
                    raise Unreadable("another hook has held the lock for %d seconds" % self.seconds)
                time.sleep(0.02)

    def __exit__(self, *_):
        self.h.close()


def _sound(state):
    return (isinstance(state, dict) and all(isinstance(state.get(k), list) and all(isinstance(e, dict) and e.get("stem") for e in state[k])
                                            for k in ("running", "waiting")) and isinstance(state.get("ended"), list))


def read(config):
    """What runs and who waits: {running, waiting, ended}. From the log where the state cannot be read; Unreadable where neither can."""
    path = state_path(config)
    try:
        with open(path, encoding="utf-8") as h:
            state = json.load(h)
        if _sound(state):
            return dict(state, line=json.dumps(state["waiting"], sort_keys=True))
        why = "%s is not what this hook writes" % path
    except FileNotFoundError:
        if not os.path.exists(log_path(config)):
            if not os.path.isdir(folder(config)):
                raise Unreadable("no %s" % folder(config))
            return {"running": [], "waiting": [], "ended": []}
        why = "%s is gone" % path
    except (OSError, ValueError) as problem:
        why = str(problem)
    try:
        return dict(replay(config), read_back=why)
    except OSError as problem:
        raise Unreadable("%s; %s" % (why, problem))


def lines(path, since=None):
    """The log's lines, one that cannot be read passed over; the last few megabytes where only what is recent is asked for."""
    out = []
    with open(path, "rb") as h:
        if since is not None:
            h.seek(max(0, os.path.getsize(path) - 8 * 1024 * 1024))
        for raw in h:
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            if isinstance(e, dict) and (since is None or (e.get("t") or 0) >= since):
                out.append(e)
    return out


def replay(config, now=None):
    """The state as the log tells it."""
    now = time.time() if now is None else now
    running, waiting, ended = [], [], []
    for e in lines(log_path(config), now - BACK_SECONDS):
        if e.get("event") == "taken" and isinstance(e.get("entry"), dict) and e["entry"].get("stem"):
            running.append(dict(e["entry"]))
        elif e.get("event") == "started":
            for r in running:
                if r.get("id") == e.get("id"):
                    r.update({k: e[k] for k in ("agent", "order", "parent") if k in e})
        elif e.get("event") == "ended":
            its = next((r for r in running if r.get("id") == e.get("id")), None)
            running = [r for r in running if r.get("id") != e.get("id")]
            ended.append(remembered(e, its, e.get("why"), e.get("t")))
        elif e.get("event") == "line":
            waiting = [c for c in e.get("waiting") or [] if isinstance(c, dict) and c.get("stem")]
    return {"running": running, "waiting": waiting, "ended": [e for e in ended if e["agent"]][-ENDED_KEPT:]}


def write(config, state, events=(), now=None):
    """The events on the log, then the state: a crash between the two is read back from the log only if the state is broken, and the next question
    frees what has ended."""
    now = time.time() if now is None else now
    if json.dumps(state["waiting"], sort_keys=True) != state.get("line", "[]"):      # who waits is on the log too, to be read back
        events = list(events) + [{"event": "line", "waiting": state["waiting"]}]
    if events:
        with open(log_path(config), "a", encoding="utf-8") as h:
            h.write("".join(json.dumps(dict(e, t=now), sort_keys=True) + "\n" for e in events))
    path = state_path(config)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump({k: state[k] for k in ("running", "waiting", "ended")}, h, sort_keys=True)
    os.replace(path + ".tmp", path)


# ---------------------------------------------------------------- what runs still

def _process(pid, proc="/proc", ps="ps"):
    """(parent, name and first arguments, when it started) of a process; None: it is gone; False: it cannot be told (no /proc and no `ps`)."""
    if os.path.isdir(os.path.join(proc, "self")):
        try:
            with open("%s/%d/stat" % (proc, pid), encoding="utf-8", errors="replace") as h:
                text = h.read()
            rest = text[text.rindex(")") + 2:].split()
            if rest[0] in "ZX":
                return None
            with open("%s/%d/cmdline" % (proc, pid), "rb") as h:
                argv = [a.decode("utf-8", "replace") for a in h.read().split(b"\0")[:2] if a]
            return int(rest[1]), [text[text.index("(") + 1:text.rindex(")")]] + argv, rest[19]
        except (OSError, ValueError, IndexError):
            return None
    import subprocess                             # a Mac
    try:
        r = subprocess.run([ps, "-ww", "-o", "ppid=,stat=,lstart=,args=", "-p", str(pid)], capture_output=True, text=True, errors="replace", timeout=2,
                           env=dict(os.environ, LC_ALL="C", TZ="UTC"))
        said = r.stdout.split()
        return None if not said or said[1][0] in "ZX" else (int(said[0]), said[7:9], " ".join(said[2:7]))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return False


def _dead(p):
    """Whether the process of an entry is known to be gone, or its number another's now."""
    there = _process(p[0]) if p else False
    return there is None or there is not False and there[2] != p[1]


def session_process():
    """(pid, when it started) of the Claude Code process this hook runs under, or None: it cannot be told."""
    pid, seen = os.getppid(), 0
    while pid > 1 and seen < 64:
        got = _process(pid)
        if not got:
            return None
        if "claude" in {os.path.basename(w) for w in got[1]} or any("@anthropic-ai/claude-code" in w for w in got[1]):
            return [pid, got[2]]
        pid, seen = got[0], seen + 1
    return None


def gone(e, now, silent):
    """Why this place is nobody's any more, or None."""
    if not e.get("agent") and now - (e.get("since") or 0) > UNSTARTED_SECONDS:
        return "never started"
    if _dead(e.get("process")):
        return "its session is gone"
    if e.get("agent"):
        base, said = os.path.join(e.get("folder") or "", "agent-%s" % e["agent"]), 0
        try:
            with open(base + ".meta.json", encoding="utf-8") as h:
                if json.load(h).get("finished") is True and os.path.getmtime(base + ".meta.json") >= (e.get("since") or 0):
                    return "Claude Code has marked it finished"
        except (OSError, ValueError, AttributeError):
            pass
        try:
            said = os.path.getmtime(base + ".jsonl")
        except OSError:
            pass                                  # no transcript to be found: silent since it started
        if now - max(said, e.get("since") or 0, e.get("woke") or 0) > silent * 60:
            return "silent for %d minutes" % silent
    return None


def sweep(config, state, now):
    """Free the places nobody holds any more. -> the events."""
    out, silent = [], config.places["silent_minutes"]
    waits = {r.get("parent") for r in state["running"] if r.get("parent")}
    for e in list(state["running"]):
        if not e.get("agent") and now - (e.get("since") or 0) > UNSTARTED_SECONDS:       # its SubagentStart may not have been heard
            e["agent"] = started_as(e, {r.get("agent") for r in state["running"]})
            if e["agent"]:
                out.append({"event": "started", "id": e["id"], "agent": e["agent"], "stem": e["stem"], "order": e.get("order")})
        why = gone(e, now, silent)
        if why and why.startswith("silent") and e.get("agent") in waits:
            continue                              # it waits on a helper of its own that still runs
        if why:
            out.append(_end(state, e, why, now))
    out += heard_again(state, now, silent)
    out += righted(state, now)
    out += [e for r in state["running"] if str(r.get("id")).startswith("start-") and r.get("order") is None and r.get("folder") and not r.get("sure")
            for e in [came_late(config, r, state["running"])] if e]
    st = watched(config, now) if any(c.get("told") for c in state["waiting"]) else None
    for c in list(state["waiting"]):              # one told and not taken up, or whose session is gone, stands in nobody's way
        told = c.get("told")
        if (told and st is not None and st["t"] - told > config.places["claim_minutes"] * 60) or _dead(c.get("process")):
            state["waiting"].remove(c)
            out.append({"event": "dropped", "stem": c["stem"], "order": c.get("order"), "why": "not taken up" if told else "its session is gone"})
    return out


def started_as(e, known):
    """The subagent this place's call started, by Claude Code's own file of it, or None: none did."""
    if e.get("again"):                            # started again by a message: the same one, if its transcript has gone on since
        try:
            on = os.path.getmtime(os.path.join(e.get("folder") or "", "agent-%s.jsonl" % e["again"])) >= e["since"]
        except OSError:
            return None
        return e["again"] if on and e["again"] not in known else None
    try:
        names = [n for n in os.listdir(e.get("folder") or "") if n.startswith("agent-") and n.endswith(".meta.json")]
    except OSError:
        return None
    for name in names:
        agent = name[len("agent-"):-len(".meta.json")]
        try:
            with open(os.path.join(e["folder"], name), encoding="utf-8") as h:
                if agent not in known and json.load(h).get("toolUseId") == e["id"]:
                    return agent
        except (OSError, ValueError, AttributeError):
            continue
    return None


def called_by(folder, agent):
    """The call that started a subagent, by Claude Code's own file of it, or None."""
    try:
        with open(os.path.join(folder or "", "agent-%s.meta.json" % agent), encoding="utf-8") as h:
            return json.load(h).get("toolUseId")
    except (OSError, ValueError, AttributeError):
        return None


def came_late(config, r, running):
    """One that started when its place had been given back (a permission asked for, say), or was let start while the count could not be read:
    its order and its parent, by the call that Claude Code's own file names and that the log has, or by the parent that file names. -> its
    event, or None."""
    try:
        with open(os.path.join(r["folder"], "agent-%s.meta.json" % r["agent"]), encoding="utf-8") as h:
            got = json.load(h)
        call, parent = got.get("toolUseId"), next((o for o in running if got.get("parentAgentId") and ident(o) == got["parentAgentId"]), None)
        was = next((e["entry"] for e in reversed(lines(log_path(config), (r.get("since") or 0) - BACK_SECONDS))
                    if call and e.get("event") == "taken" and e.get("id") == call and isinstance(e.get("entry"), dict)), None)
    except (OSError, ValueError, AttributeError):
        return None
    r["sure"] = True                              # looked up once
    if was is None and parent is not None:
        was = {"stem": parent["stem"], "order": parent.get("order"), "parent": ident(parent)}
    if was is None or was.get("stem") != r["stem"]:
        return None
    r.update(order=was.get("order"), parent=was.get("parent"))
    return {"event": "started", "id": r["id"], "agent": r["agent"], "stem": r["stem"], "order": r["order"], "parent": r["parent"], "again": True}


def righted(state, now):
    """Two subagents of one kind asked for together may start in the other order, so each has the other's place: Claude Code's own file of a
    subagent names the call that started it. Read once for each. -> the events."""
    out = []
    for r in state["running"]:
        if not r.get("agent") or not r.get("folder") or r.get("sure") or str(r["id"]).startswith(("again-", "start-", "at-")):
            continue
        try:
            with open(os.path.join(r["folder"], "agent-%s.meta.json" % r["agent"]), encoding="utf-8") as h:
                call = json.load(h).get("toolUseId")
        except (OSError, ValueError, AttributeError):
            continue
        its = next((o for o in state["running"] if o.get("id") == call and o["stem"] == r["stem"]), None)
        if its is None or its is r:
            r["sure"] = bool(its)
            continue
        for k in ("agent", "woke"):
            r[k], its[k] = its.get(k), r.get(k)
        for r_ in (r, its):
            if r_.get("agent"):
                out.append({"event": "started", "id": r_["id"], "agent": r_["agent"], "stem": r_["stem"], "order": r_.get("order"), "again": True})
        its["sure"] = True
    return out


def remembered(e, its, why, now):
    """What is kept of one that ended; of one freed as silent, its whole entry: it may go on yet (heard_again)."""
    got = dict({k: e.get(k) for k in REMEMBERED}, t=now)      # t: when it ended (bin/roomwatch.py)
    return dict(got, silent=now, entry=dict(its)) if its and str(why or "").startswith("silent") else got


def heard_again(state, now, silent):
    """One freed as silent whose transcript goes on (a question was answered after an hour): nothing starts it again, so it is counted again
    here. -> the events."""
    out, last = [], {x.get("agent"): x for x in state["ended"]}
    for agent, x in last.items():
        if not x.get("entry") or any(ident(r) == agent for r in state["running"]):
            continue
        try:
            said = os.path.getmtime(os.path.join(x["entry"].get("folder") or "", "agent-%s.jsonl" % agent))
        except OSError:
            continue
        if said <= x["silent"]:
            continue
        e = x["entry"]
        why = gone(e, now, silent)
        if why and why.startswith("silent"):
            x["silent"] = said                    # it said something and is quiet again: it may go on yet
            continue
        x.pop("entry")
        if why is None:
            rejoin(state["running"], agent).append(e)
            out.append({"event": "taken", "id": e["id"], "stem": e["stem"], "order": e.get("order"), "entry": e})
    return out


def _end(state, e, why=None, now=None):
    now = time.time() if now is None else now
    state["running"] = [r for r in state["running"] if r is not e]
    for r in state["running"]:                    # a helper left behind holds a place of its own
        if e.get("agent") and r.get("parent") == e["agent"]:
            r["parent"], r["above"] = e.get("parent"), (r.get("above") or []) + [e["agent"]]      # its again, if that one goes on (rejoin)
    if e.get("agent"):
        state["ended"] = (state["ended"] + [remembered(e, e, why, now)])[-ENDED_KEPT:]
    for r in state["running"]:                    # it goes on now: its silence is counted from here
        if e.get("parent") and r.get("agent") == e["parent"]:
            r["woke"] = now
    return dict({"event": "ended", "id": e.get("id"), "agent": e.get("agent"), "stem": e["stem"], "order": e.get("order"), "type": e.get("type"), "name": e.get("name"),
                 "parent": e.get("parent"), "folder": e.get("folder")}, **({"why": why} if why else {}))


# ---------------------------------------------------------------- the count

def ident(r):
    """The subagent's ID: of one a message starts again, before its start is heard, the one it had."""
    return r.get("agent") or r.get("again")


def rejoin(running, agent):
    """A subagent goes on: the helpers it left running are its own again."""
    for r in running:
        above = r.get("above") or []
        if agent in above:
            r["parent"], r["above"] = agent, above[:above.index(agent)]
    return running


def load(running, stem=None):
    """The places these hold: a subagent with helpers running costs what they cost, and one at least."""
    mine = [r for r in running if stem is None or r["stem"] == stem]
    ids = {ident(r) for r in mine if ident(r)}
    below = {}
    for r in mine:
        below.setdefault(r.get("parent") if r.get("parent") in ids else None, []).append(r)

    def cost(r, seen=()):
        helpers = below.get(ident(r), []) if ident(r) and ident(r) not in seen else []
        met.update(id(h) for h in helpers)
        return max(1, sum(cost(h, seen + (ident(r),)) for h in helpers))
    met = {id(r) for r in below.get(None, [])}
    total = sum(cost(r) for r in below.get(None, []))
    for r in mine:                                # two that are each other's parent are under nobody, and run all the same
        if id(r) not in met:
            met.add(id(r))
            total += cost(r)
    return total


def watched(config, now):
    """The watcher's figures: {places, holding, ranks: {order: [tier, 0 if denied, -score]}}, or None: it stopped, or never said."""
    try:
        with open(os.path.join(folder(config), "places.json"), encoding="utf-8") as h:
            st = json.load(h)
        # without `own` it is an older kit's, whose `places` were those past the baselines: none of this one's until its first turn
        if now - float(st["t"]) > max(STALE, float(st.get("gap") or 0)) or type(st.get("places")) is not int or "own" not in st:
            return None
        return st
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


STARTING_AGAIN = "the kit starts the whole factory again once the work under way ends, and no subagent starts before that"


def settling(config):
    """Whether the kit waits for the work under way to end, to start the whole factory again (bin/restarts.py): what started now would be cut short."""
    if not os.path.lexists(config.at_root(os.path.join(config.layout["tools_dir"], "repair", "restart.json"))):
        return False
    at = os.path.join(os.path.dirname(os.path.dirname(HERE)), "bin")
    sys.path[:0] = [p for p in (at,) if p not in sys.path]
    import restarts
    return restarts.settling(config)


def put_off(config, stem, line):
    """The line, and where it refuses for that restart, the agent is told of its work again once it is over, however it ended (bin/theloop.py)."""
    if line and STARTING_AGAIN in line:
        import restarts                           # settling has loaded it
        restarts.put_off(config, stem)
    return line


def worth(claim, st):
    """Goal work first, then an order denied and back in work, then the higher score, then the longest wait: the lowest is the first. An
    order's rank is the watcher's of now (seats.ranks)."""
    return tuple(((st or {}).get("ranks") or {}).get(claim.get("order")) or [1, 1, 0]) + (claim.get("since") or 0,)


def rank(config, st, claim, tier, owner, told):
    """-> (an owner told of its place before all; then must-finish work before the punch list, wherever the place came from, 0 an owner, 1 a
    borrower told of a place, 2 a borrower). The inspection's own places are for its reports of either list: reports never wait behind a borrower. An
    owner's start for no order the watcher ranks (its housekeeping) is no punch-list work either."""
    if owner and told:
        return -1, 0
    first = owner and ((config.agents.get(claim["stem"]) or {}).get("type") == "inspector" or claim.get("order") not in ((st or {}).get("ranks") or {}))
    return 0 if first else tier, 0 if owner else 1 if told else 2


def in_line(waiting, running, config, st):
    """The claims as they stand in line: [((*rank, *worth), claim)], the first one
    first, and as often as the starts it stands for. An agent is an owner for as many of them as its baseline has room for, and a borrower for the
    rest."""
    out = []
    for stem in sorted({c["stem"] for c in waiting}):
        left = config.baseline(stem) - load(running, stem)
        mine = sorted((c for c in waiting if c["stem"] == stem), key=lambda c: (not c.get("told"),) + worth(c, st))      # told first, whatever ranks now
        starts = [(c, n) for c in mine for n in range(c.get("n") or 1)]
        out += [(rank(config, st, c, worth(c, st)[0], i < left, bool(c.get("told")) and not n) + worth(c, st), c) for i, (c, n) in enumerate(starts)]
    return sorted(out, key=lambda x: x[0])


def reserved(config, st, running, waiting):
    """The places the inspection needs for the reports that wait and has asked for none yet: no borrower's (places.json `kept`, the watcher's)."""
    out = 0
    for stem, n in ((st or {}).get("kept") or {}).items():
        mine = sum(c.get("n") or 1 for c in waiting if c["stem"] == stem)
        out += max(0, min(n, config.baseline(stem)) - load(running, stem) - mine)
    return out


def gets(free, kept, line):
    """Of this line, [(key, claim)], first in line first: those a place is free for. An owner and one told of its place have it first; any other
    borrower only past the `kept` ones, and nobody waits behind one that may not have it."""
    got = []
    for key, claim in line:
        if free - len(got) > (0 if key[1] <= 1 else kept):
            got.append(claim)
    return got


def keeps(claim, config, now):
    """Whether a free place is kept for it: not once its agent could not be told of one for places.claim_minutes (seats.tells)."""
    return bool(claim.get("told")) or not claim.get("busy") or now - claim["busy"] <= config.places["claim_minutes"] * 60


def not_in_line(picked, claims, rules=False):
    """Of the orders an agent has picked, those that no subagent of its waits for a place for: their endings are asked for. None is where a
    claim names no order of these: which of them it holds up is not known. claims: what each of the agent's claims names. rules: the
    inspector, whose claim names a report to rule, and holds up none of what it has picked."""
    short = {naming.short(i): i for i in picked}
    if rules:
        claims = [c for c in claims if c in short or c in (None, "-")]
    if any(c not in short for c in claims):
        return []
    return [i for n, i in short.items() if n not in claims]


def claim_of(state, stem, new):
    """-> (the claim this start takes up, or None; whether its agent has been told of a place, whichever of its orders it was told for). A
    helper takes up none."""
    mine = [] if new["helper"] else [c for c in state["waiting"] if c["stem"] == stem]
    same, told = [c for c in mine if c.get("order") == new["order"]], [c for c in mine if c.get("told")]
    return (same or told or [None])[0], bool(told)


def adds(running, stem, new):
    """The places this start takes: none for a parent's first helper, or for a parent whose helper still runs."""
    return load(rejoin([dict(r) for r in running], new.get("again")) + [new], stem) - load(running, stem)


def may_start(config, state, stem, new, st):
    """-> None, or why not: (short, whether it stands in line). new: the entry as it would run."""
    running = state["running"]
    mine, all_ = load(running, stem), load(running)
    more = adds(running, stem, new)
    base = config.baseline(stem)
    if more <= 0:
        return None                               # its parent waits, and lends it the place: in a hold too, or its parent could not finish
    if st is not None and st.get("holding"):
        return "the factory holds: the week is at its pace line, and no subagent starts until it is back under it", True
    if st is None or st.get("faulted"):           # the watcher's step fails: its figure is the baselines, for no one to lend
        if all_ + more > config.places["most"]:
            return "%d run and the factory has %d at most" % (all_, config.places["most"]), True
        return None if mine + more <= base else ("%d of its own %d run, and with the watcher %s none is lent" % (
            mine, base, "silent" if st is None else "failing"), True)
    free = st["places"] - all_
    if free < more:
        return "%d run and the factory has %d" % (all_, st["places"]), True
    claim, told = claim_of(state, stem, new)
    mine_ = min([worth(dict(new, since=claim["since"] if claim else new["since"]), st)] + [
        worth(c, st) for c in state["waiting"] if told and c["stem"] == stem and c.get("told")])      # it was told for that one, and may start another
    me = rank(config, st, new, mine_[0], mine < base, told) + mine_
    kept = reserved(config, st, running, state["waiting"])
    ahead = gets(free, kept, [(k, c) for k, c in in_line(state["waiting"], running, config, st) if c["stem"] != stem and k < me and keeps(c, config, new["since"])])
    if free - len(ahead) < more:
        return "the one free is kept for %s, which waited first" % (ahead[0].get("order") or ahead[0]["stem"]), True
    if me[1] > 1 and free - len(ahead) - kept < more:
        return "the one free is the inspection's, and reports wait", True
    return None


def ended_in(where, to):
    """Whether `to`, an ID or a name, is a subagent of this session that Claude Code has marked finished, and none that runs."""
    try:
        names = [n for n in os.listdir(where) if n.startswith("agent-") and n.endswith(".meta.json")]
    except FileNotFoundError:
        return False
    found = []
    for name in names:
        try:
            with open(os.path.join(where, name), encoding="utf-8") as h:
                got = json.load(h)
        except (OSError, ValueError):
            got = {}
        if to and to in (name[len("agent-"):-len(".meta.json")], got.get("name")):
            found.append(got.get("finished") is True)
    return bool(found) and all(found)


def from_folder(where, now, silent):
    """A session's own subagents that run, by what Claude Code keeps of them beside its transcript: one killed with its session is never marked
    finished, so one silent for so many minutes is not counted (gone)."""
    running = []
    try:
        names = os.listdir(where)
    except FileNotFoundError:
        return []                                 # it has started none
    except OSError as problem:
        raise Unreadable(str(problem))
    for name in names:
        m = re.fullmatch(r"agent-(.+)\.meta\.json", name)
        if not m:
            continue
        said = os.path.join(where, "agent-%s.jsonl" % m.group(1))
        try:
            if now - os.path.getmtime(said if os.path.exists(said) else os.path.join(where, name)) > silent * 60:
                continue
        except OSError:
            pass
        try:
            with open(os.path.join(where, name), encoding="utf-8") as h:
                got = json.load(h)
        except (OSError, ValueError):
            got = {}
        if got.get("finished") is not True:
            running.append({"stem": "", "agent": m.group(1), "parent": got.get("parentAgentId")})
    return running


# ---------------------------------------------------------------- the hook

def named(text):
    """The first order a description names, by its number (wo27), or None."""
    return next((naming.short(w) for w in re.findall(r"[\w-]+", str(text or "")[:200]) if naming.number_in("orders", w) is not None), None)


def started_under(running, agent):
    """Every subagent this one was started under, those that have ended too."""
    out, todo = set(), [agent]
    while todo:
        r = next((r for r in running if ident(r) == todo[0]), None)
        for up in ((r.get("above") or []) + [r.get("parent")]) if r else ():
            if up and up not in out:
                out.add(up)
                todo.append(up)
        todo.pop(0)
    return out


def entry(payload, stem, now, running, before=None):
    """The place this start would take. before: what it was, for one that ended and is started again."""
    said = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    by = parent = payload.get("agent_id") or None
    if before and by and before.get("agent") in started_under(running, by):      # a helper writes to the one that started it: that one's again, not its own
        parent = before.get("parent")
    above = next((r.get("order") for r in running if parent and r.get("agent") == parent), None)      # a helper works on its parent's order
    order = (before or {}).get("order") or above or named(said.get("description"))
    path = str(payload.get("transcript_path") or "")
    return {"id": str(payload.get("tool_use_id") or "at-%f" % now), "stem": stem, "session": payload.get("session_id"), "parent": parent, "helper": bool(by), "agent": None,
            "type": str((before or said).get("type" if before else "subagent_type") or "general-purpose"), "order": order, "since": now, "process": session_process(),
            # one that ended goes on writing where it wrote, after a /clear too
            "folder": (before or {}).get("folder") or (os.path.join(path[:-len(".jsonl")], "subagents") if path.endswith(".jsonl") else None),
            "name": (before or said).get("name")}


def refusal(stem, new, why, waits):
    if new["helper"]:
        return ("REFUSED: no place is free for another helper (%s). Your first helper runs on your own place, so start this one when a helper of "
                "yours has ended, or do its work yourself." % why)
    what = new["order"] or "this subagent"
    if not waits:
        return "REFUSED: no place for %s: %s. Do not try again: go on with what runs, or end your turn." % (what, why)
    return ("REFUSED: no place is free for %s: %s. You are in line and are told when one frees. Do not try again before that: go on with what runs, "
            "or end your turn." % (what, why))


def ask(config, stem, payload, now):
    """PreToolUse: -> None, or the line it is refused with."""
    st = watched(config, now)
    try:
        with locked(config):
            state = read(config)
            events = sweep(config, state, now)
            again = str((payload.get("tool_input") or {}).get("to") or "") if payload.get("tool_name") == "SendMessage" else None
            called = lambda e: bool(again) and e["stem"] == stem and again in (ident(e), e.get("name"))      # noqa: E731  (its ID or its name)
            before = next((e for e in reversed(state["ended"]) if called(e)), None)
            if again is not None and (before is None or any(called(r) for r in state["running"])):
                return None                       # a letter to a session, or to a subagent that runs: no start
            if before and before.get("entry") and before["entry"].get("process") in (None, session_process()) and not ended_in(before["entry"].get("folder") or "", before["agent"]):
                return None                       # freed as silent, and never said to have ended, in this same process: it runs, and is counted once it goes on
            again = before["agent"] if before else None
            new = entry(payload, stem, now, state["running"], before)
            if again is not None:
                new["call"], new["id"], new["again"] = new["id"], "again-%s-%f" % (again, now), again
            why, waits = ((STARTING_AGAIN, True) if adds(state["running"], stem, new) > 0 and settling(config) else None) or may_start(
                config, state, stem, new, st) or (None, False)
            same = [c for c in state["waiting"] if c["stem"] == stem and c.get("order") == new["order"]]
            # the same start tried again is one start, however it is worded: by its type; the checkers of one phase, by their item
            what = str(again or (payload.get("tool_input") or {}).get("description") or "")
            piece = [new["type"]] + ([what] if new["type"] == "phase-checker" else [])
            if why is None:                       # it was told of a place, or waited for this one; a helper answers no claim
                claim, told = claim_of(state, stem, new)
                if claim and adds(state["running"], stem, new) > 0:
                    if new["order"] in (None, claim.get("order")):        # the place told of may go to another order: this one waits on for the next
                        claim["n"] = (claim.get("n") or 1) - 1
                        asked = claim.get("asked") or [piece]
                        asked.remove(piece if piece in asked else asked[0])
                    # the place it was told of is taken: one more that was refused, of this order or another, is told of the next
                    (claim if claim.get("told") else next((c for c in state["waiting"] if told and c["stem"] == stem and c.get("told")), claim)).pop("told", None)
                state["waiting"] = [c for c in state["waiting"] if c.get("n") != 0]
                rejoin(state["running"], new.get("again")).append(new)
                write(config, state, events + [{"event": "taken", "id": new["id"], "stem": stem, "order": new["order"], "entry": new}], now)
                return None
            if waits and not new["helper"] and not same:
                state["waiting"].append({"stem": stem, "order": new["order"], "since": now, "n": 1, "session": new["session"],
                                         "process": new["process"], "asked": [piece]})
            told = [c for c in state["waiting"] if c["stem"] == stem and c.get("told") and c not in same]
            for c in told if waits and not new["helper"] else ():
                c.pop("told")                     # the place it was told of for another order is gone too: it is told again
            for c in same if waits and not new["helper"] else ():
                told = c.pop("told", None)
                if c.pop("tidy", None):           # its housekeeping's claim is this subagent's now
                    c.update(session=new["session"], process=new["process"], asked=[piece])
                elif told is None and piece not in c.get("asked", []):
                    # another has the place it was told of: it is told again; else one start more
                    c["n"], c["asked"] = min((c.get("n") or 1) + 1, CLAIM_MOST), (c.get("asked", []) + [piece])[:CLAIM_MOST]
            write(config, state, events + [{"event": "refused", "stem": stem, "order": new["order"], "type": new["type"], "why": why}], now)
            return refusal(stem, new, why, waits)
    except (Unreadable, OSError) as problem:
        return by_baseline(config, stem, payload, now, problem, STARTING_AGAIN if settling(config) else "the factory holds at its pace line" if (
            st or {}).get("holding") else None)


def from_folders(where, now, silent):
    """The subagents of every session of this agent's that run: those of one before a /clear run on in its own folder."""
    top, out = os.path.dirname(os.path.dirname(where)), from_folder(where, now, silent)
    try:
        others = [os.path.join(top, name, "subagents") for name in os.listdir(top)]
    except OSError:
        others = []
    for other in others:
        if other != where and os.path.isdir(other):
            out += from_folder(other, now, silent)
    return out


def let_start(new, now):
    """The starts let through while the count cannot be read, this one among them, are kept beside the session's own subagents until Claude Code
    has a file of theirs: several asked for in one message are asked about before any has started. Where nothing can be written, what has
    started is all there is to go by. -> (this one's file, those before it)."""
    mark = os.path.join(new["folder"], "place-%s.json" % re.sub(r"[^\w.-]", "_", new["id"]))
    try:
        os.makedirs(new["folder"], exist_ok=True)
        with open(mark, "w", encoding="utf-8") as h:
            json.dump({"id": new["id"], "parent": new["parent"]}, h)
        mine, calls, before = (os.stat(mark).st_mtime_ns, os.path.basename(mark)), set(), []
        for name in os.listdir(new["folder"]):
            path = os.path.join(new["folder"], name)
            try:
                if name.startswith("agent-") and name.endswith(".meta.json"):
                    with open(path, encoding="utf-8") as h:
                        calls.add(json.load(h).get("toolUseId"))
                elif name.startswith("place-") and name.endswith(".json"):
                    at = os.stat(path).st_mtime_ns
                    if now - at / 1e9 > UNSTARTED_SECONDS:
                        os.remove(path)
                    elif (at, name) < mine:
                        with open(path, encoding="utf-8") as h:
                            before.append(json.load(h))
            except (OSError, ValueError, AttributeError):
                continue
    except OSError:
        return mark, []
    return mark, [{"stem": "", "agent": None, "parent": b.get("parent")} for b in before if b.get("id") not in calls]


def by_baseline(config, stem, payload, now, problem, holding=None):
    """The count cannot be read or written: the agent's own subagents, by its session's folder, up to its baseline; none more in a hold (holding: why)."""
    new = entry(payload, stem, now, [])
    try:
        if not new["folder"]:
            raise Unreadable("the session names no folder")
        if payload.get("tool_name") == "SendMessage" and not ended_in(new["folder"], str((payload.get("tool_input") or {}).get("to") or "")):
            return None                           # a letter to a session, or to a subagent that runs: no start
        running = from_folders(new["folder"], now, config.places["silent_minutes"])
        mark, before = let_start(new, now)
        running += before
        mine, then = load(running), load(running + [dict(new, stem="")])
        if then <= (mine if holding else max(mine, config.baseline(stem))):
            return None
        try:
            os.remove(mark)                       # refused: it holds nothing up
        except OSError:
            pass
        why = holding if holding else "%d of its own %d run" % (mine, config.baseline(stem))
    except Unreadable as more:
        why = str(more)
    return refusal(stem, new, "%s, and the count of the factory's cannot be read (%s)" % (why, problem), False)


def follow(config, stem, payload, now):
    """The other events: what started, what ended."""
    event, agent, session = payload.get("hook_event_name"), payload.get("agent_id"), payload.get("session_id")
    with locked(config):
        state = read(config)
        events = []
        if event == "SubagentStart" and agent:
            if any(r.get("agent") == agent for r in state["running"]):
                return
            mine = [r for r in state["running"] if r["stem"] == stem and r.get("session") == session and not r.get("agent")]
            kind = str(payload.get("agent_type") or "")
            before = next((e for e in reversed(state["ended"]) if (e["stem"], e.get("agent")) == (stem, agent)), None)
            asked = [r for r in mine if not r.get("again")] if before is None else []
            call = called_by(entry(payload, stem, now, [])["folder"], agent) if asked else None      # else by the type; a call may name another than starts
            taken = next((r for r in mine if r.get("again") == agent), None) or next((r for r in asked if r["id"] == call), None) or next(
                (r for r in asked if r["type"] == kind), None) or (asked[0] if len(asked) == 1 else None)
            if not taken:                         # nobody asked (Claude Code goes on with one whose own run ended): it is counted all the same
                taken = dict(entry(payload, stem, now, state["running"], before), id="start-%s" % agent, type=kind, parent=(before or {}).get("parent"))
                state["running"].append(taken)
                events.append({"event": "taken", "id": taken["id"], "stem": stem, "order": taken["order"], "entry": taken})
            taken["agent"], taken["since"] = agent, now
            rejoin(state["running"], agent)
            events.append({"event": "started", "id": taken["id"], "agent": agent, "stem": stem, "order": taken["order"]})
        elif event in ("PostToolUseFailure", "PermissionDenied"):
            call = payload.get("tool_use_id")
            events += [_end(state, r, "it did not start", now) for r in state["running"] if call and not r.get("agent") and call in (r.get("id"), r.get("call"))]
        elif event == "SubagentStop" and agent:
            for x in state["ended"]:              # one freed as silent has ended now
                if x.get("agent") == agent and x.pop("entry", None):
                    x["t"] = now
                    events.append(dict({k: x.get(k) for k in REMEMBERED}, event="ended", again=True))
            events += [_end(state, r, None, now) for r in state["running"] if r.get("agent") == agent]
        elif event in ("SessionStart", "SessionEnd"):
            here = session_process()
            how = {payload.get("reason"), payload.get("source")}
            # in the same process (a /clear, a /resume, a compaction) its background subagents run on, and only what waits is forgotten
            goes_on = lambda r: bool(how & {"clear", "compact"}) or "startup" not in how and (                                                   # noqa: E731
                event == "SessionStart" or "resume" in how) and here is not None and r.get("process") == here

            def over(r):                          # another session of the agent's, open beside it, ends nothing of this one's
                other = r.get("session") != session and (here is None or r.get("process") in (None, here))
                return r["stem"] == stem and (r.get("session") == session if event == "SessionEnd" else other)
            for r in list(state["running"]):
                if over(r) and not goes_on(r):
                    events.append(_end(state, r, "its session ended", now))
            state["waiting"] = [c for c in state["waiting"] if c.get("tidy") or not over(c)]      # the watcher's word brings its room back to it
        write(config, state, events + sweep(config, state, now), now)


def main(argv, text, now=None):
    now = time.time() if now is None else now
    if len(argv) != 3 or argv[0] != "--config":
        raise SystemExit("usage: count.py --config <factory.toml> <stem>")
    payload = json.loads(text)
    import factory_config
    config = factory_config.load(argv[1])
    stem = argv[2]
    if (config.agents.get(stem) or {}).get("type") not in ("room", "inspector"):
        return None
    if not config.places["most"]:                 # nothing is counted; a helper is let start, as the one that runs could not finish without it
        new = entry(payload, stem, now, [])
        if payload.get("hook_event_name") == "PreToolUse" and not new["helper"] and (
                payload.get("tool_name") in STARTS or payload.get("tool_name") == "SendMessage" and new["folder"]
                and ended_in(new["folder"], str((payload.get("tool_input") or {}).get("to") or ""))) and settling(config):
            return put_off(config, stem, refusal(stem, new, STARTING_AGAIN, False))
        return None
    if payload.get("hook_event_name") == "PreToolUse":
        if payload.get("tool_name") in STARTS + ("SendMessage",):
            return put_off(config, stem, ask(config, stem, payload, now))
        return None
    try:
        follow(config, stem, payload, now)
    except (Unreadable, OSError) as problem:
        print("place_count: %s" % problem, file=sys.stderr)      # recorded nowhere: the next question frees what has ended
    return None


if __name__ == "__main__":
    signal.alarm(8)                               # ends it, and the hook's line refuses; no `timeout`, which a Mac does not have
    text = sys.stdin.read()
    try:
        line = main(sys.argv[1:], text)
    except SystemExit:
        raise
    except Exception as problem:                  # fails closed: no subagent starts on a count that does not work
        if re.search(r'"hook_event_name"\s*:\s*"(Subagent|Session)', text):       # exit 2 there would keep a subagent from ending
            print("place_count: %s: %s" % (type(problem).__name__, problem), file=sys.stderr)
            sys.exit(1)
        line = "REFUSED: the count of the factory's places failed (%s: %s). Do not try again: write to issues, and go on without it." % (type(problem).__name__, problem)
    if line:
        print(line, file=sys.stderr)
        sys.exit(2)
