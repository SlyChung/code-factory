"""fleetfresh.py -- v16.7 (K3): `factory fresh`, a room starts fresh when it is idle and its context is large.
Standard library only. An owner-side watcher: never the agent, never the monitor's collector.

A room's context is a cache of files: tasks and orders are on the board, letters in its mailbox, code and tests in its
repositories, requests in the queue. So when its main session has gone quiet with a large context, a fresh session
costs less than the next call on the old one. The rule, for each agent fresh.agents names (every room by default):

  idle         no tool call for fresh.idle_minutes (5)
  large        its context over fresh.threshold (80,000 tokens)
  clear        its inbox empty, no subagent of it running, no request it filed running

Then: one line to its session ("Write your handoff note now (at most N words), then stop.", N its note_words), through the same tmux channel `factory`
pokes an agent by; the note's change awaited (NOTE_WAIT, 3 minutes); the clear conditions checked again (a letter that
arrived meanwhile cancels the restart, and the note stays for next time); `factory restart <agent>`; one line in
<tools_dir>/watch/fresh.jsonl (agent, the time, context before, the note's size, the outcome).

The lanes are read from the monitor's history database (monitor.history_db), read-only: the same agents, contexts and
calls the monitor's lanes show, kept there by the collector's history store (its lanes_now table).

    factory fresh --once [--dry-run]     one pass; --dry-run prints what it would do and changes nothing
    factory fresh --watch                the loop of `factory watch` (v16.8), which `factory up` starts in its own
                                         tmux session: this pass every 60 seconds, its mail and open passes too
"""
import halt
import json
import os
import sqlite3
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

LINE = "Write your handoff note now (at most %d words), then stop."   # v17.8: the note's cap, its type's or its own
NOTE = os.path.join(".factory", "handoff.md")
NOTE_WAIT = 180.0          # seconds the watcher waits for the note to change
LOG = os.path.join("watch", "fresh.jsonl")      # v17 (K2): the loop's one folder, beside pokes.jsonl and reads.jsonl
SUB_LIVE = 600.0           # a subagent's lane seen this recently and working counts as running
LANES_STALE_SECONDS = 300      # the fourth review of #44 (5): the collector beats every tick (15 s); five minutes
                               # without one, it has stopped


def lib():
    import fleetlib
    return fleetlib


def note_path(config, stem):
    """<agent dir>/.factory/handoff.md: at most 150 words, replaced each time, never committed."""
    return os.path.join(config.at_root(config.agents[stem]["dir"]), NOTE)


def prepare_note(config, stem):
    """The note's folder, ignoring itself (a .gitignore of `*`), so the note is never committed whatever the
    repository's own ignore rules say."""
    folder = os.path.dirname(note_path(config, stem))
    os.makedirs(folder, exist_ok=True)
    ignore = os.path.join(folder, ".gitignore")
    if not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8") as handle:
            handle.write("*\n")


def log_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], LOG))


def history_db(config):
    sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
    fallback = os.path.join(os.path.expanduser("~"), ".local", "state")
    path = config.monitor.get("history_db") or ""
    for var in ("XDG_RUNTIME_DIR", "XDG_STATE_HOME"):
        if not os.environ.get(var):
            path = path.replace("${%s}" % var, fallback).replace("$%s" % var, fallback)
    return os.path.expanduser(os.path.expandvars(path))


def read_lanes(config, now=None):
    """{stem: {context_tokens, last_call, state, subs_running, session, session_t0}} from the monitor's history
    database, read-only (v21.5: own_state too, the session's own loop whatever its subagents do; v2.0.0: in_call, whether a tool call is under way, where the monitor says); {} when it is missing or unreadable (then nothing is restarted). session and session_t0 (the
    lane's session id and when it began, A7) are None where the monitor writes no such column. The fourth review of
    #44 (5): {} too when the collector's heartbeat (meta `beat`, written every tick) is older than
    LANES_STALE_SECONDS: a monitor that has stopped leaves its last rows, which no longer say what a session does. A
    database with no heartbeat (a collector older than v19.2) is read as before."""
    path = history_db(config)
    if not os.path.isfile(path):
        return {}
    now = time.time() if now is None else now
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            try:                              # the fourth review of #44 (5): the collector's heartbeat, every tick
                beat = con.execute("SELECT v FROM meta WHERE k = 'beat'").fetchone()
            except sqlite3.Error:
                beat = None
            try:
                beat = float(beat[0]) if beat else None
            except (TypeError, ValueError):
                beat = 0.0                    # unreadable: stale
            if beat is not None and now - beat > LANES_STALE_SECONDS:
                return {}                     # the collector has stopped: its last rows say nothing now
            have = {r[1] for r in con.execute("PRAGMA table_info(lanes_now)")}
            extra = ", ".join(c if c in have else "NULL" for c in ("session", "session_t0", "own_state", "in_call"))
            rows = con.execute("SELECT id, kind, parent, state, context_tokens, last_call, t, %s FROM lanes_now"
                               % extra).fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return {}
    out = {}
    for aid, kind, parent, state, ctx, last_call, t, session, session_t0, own, in_call in rows:
        if kind != "subagent":
            out.setdefault(aid, {"subs_running": 0})
            out[aid].update(context_tokens=ctx, last_call=last_call, state=state, session=session,
                            session_t0=session_t0, own_state=own)     # v21.5 (K1): the session's own loop
            if in_call is not None:
                out[aid]["in_call"] = bool(in_call)
    for aid, kind, parent, state, ctx, last_call, t, _s, _t0, _own, _in in rows:
        if kind == "subagent" and parent in out and state == "working" and t is not None and now - t < SUB_LIVE:
            out[parent]["subs_running"] += 1
    return out


def inbox(config, stem):
    """The letters waiting in the agent's mailbox (its handled/ is not waiting)."""
    folder = os.path.join(config.correspondence, config.mailbox(stem))
    try:
        return sorted(n for n in os.listdir(folder) if n.endswith(".md") and os.path.isfile(os.path.join(folder, n)))
    except OSError:
        return []


def running_requests(config, stem):
    """The run requests the agent filed that are running now (<runs>/running/, its `from:`)."""
    folder = os.path.join(config.correspondence, config.layout["runs"], "running")
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for name in names:
        if not name.endswith(".md"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                head = handle.read(4096)
        except OSError:
            continue
        for line in head.splitlines():
            if line.strip().lower().startswith("from:") and line.split(":", 1)[1].strip() == stem:
                out.append(name)
                break
    return out


COVERED = ("room", "vault", "inspector")     # v17.8 (K2): the millwright is never restarted fresh; v19.3: nor the planner


def agents(config):
    """fresh.agents, else every room, the vault and the inspector (v17.8, K2; v19.3: the planner never), in factory.toml's
    order."""
    named = config.fresh.get("agents")
    if named is not None:
        return [s for s in config.agents if s in named]
    return [s for s, a in config.agents.items() if a["type"] in COVERED]


def blocker(config, stem, lane, now):
    """-> None when the agent may start fresh, else why not (one phrase)."""
    if lane is None:
        return "no lane in the monitor's history"
    last = lane.get("last_call")
    numbers = config.fresh_for(stem)                  # v17.8 (K2): by type, then the agent's own
    idle = numbers["idle_minutes"] * 60.0
    if last is None or halt.elapsed(config, last, now) < idle:
        return "busy (a tool call %s)" % ("never seen" if last is None else "%d min ago" % (halt.elapsed(config, last, now) // 60))
    ctx = lane.get("context_tokens") or 0
    if ctx <= numbers["threshold"]:
        return "small (context %dk)" % (ctx // 1000)
    return clear(config, stem, lane)


def clear(config, stem, lane):
    waiting = inbox(config, stem)
    if waiting and config.agents[stem]["type"] == "inspector" and any(inspection(config, stem, n) for n in waiting):
        return "an inspection in hand"               # v17.8 (K2): the inspector finishes it first
    if any(not notice(config, stem, n) for n in waiting):
        return "a letter waiting"                    # review of #29: a notice waits for the new session, not this one
    if lane.get("subs_running"):
        return "a subagent running"
    if running_requests(config, stem):
        return "a request running"
    return None


def notice(config, stem, name):
    """Review of #29: a letter that asks nothing (mailclosed.is_notice), which K4 leaves unpoked in the inbox. It does not
    keep the agent from starting fresh: the new session reads its inbox after its note. A letter with no `Asking for:`
    line is not a notice."""
    import mailclosed
    return mailclosed.is_notice(mailclosed.head(os.path.join(config.correspondence, config.mailbox(stem), name)).get("asking for"))


def inspection(config, stem, name):
    """v17.8 (K2): a letter at the inspector's inbox's top asking `an inspection`: one it has not ruled."""
    import mailclosed
    hd = mailclosed.head(os.path.join(config.correspondence, config.mailbox(stem), name))
    return str(hd.get("asking for") or "").strip().lower().startswith("an inspection")


def note_words(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return len(handle.read().split())
    except OSError:
        return 0


def mtime(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def wait_for_note(path, before, timeout=NOTE_WAIT, every=5.0):
    """True once the note's modification time differs from `before` (None: it did not exist), within timeout."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if mtime(path) != before:
            return True
        time.sleep(every)
    return mtime(path) != before


def say(config, stem, line):
    """One line in the agent's tmux session, as `factory` pokes an agent (fleetagent.poke's channel); none while the
    factory is halted (V20, H2)."""
    if halt.door(config):
        return
    import typist                             # v20.3 (K1): through the one sender, read back
    return typist.send(config, stem, line, "fresh", follow=True)   # one shot: the note is waited for now


START_TRIES, START_TRY_SECONDS = 2, 5.0    # v21.8: a restart that met another start of the agent


BUILDS = "its environment is being built"


def no_environment(config, stem, dry_run=False):
    """v2.0.0 (part 2, K2): why a session is not closed to be started again: there is nothing to start it on. None: there is."""
    import versions
    if config.agents[stem]["env"] != "auto" or versions.there_for(config, stem):
        return None
    return not dry_run and versions.begin(config) or BUILDS


def restart(config, stem):
    """-> None, or why it did not come up again (v21.8), which Health names too when the start failed."""
    if halt.door(config):                     # V20, the halt (H2)
        return
    import agentup
    import fleetwatch
    how = dict(capture_output=True, text=True,     # v21.8: the watcher's turn waits for no other start, and beats
               env=dict(os.environ, FACTORY_START_WAIT="0", **agentup.asked(config, stem)))
    with fleetwatch.beating(config):
        r = subprocess.run([os.path.join(BIN, "factory-up"), "restart", stem], **how)
        for _ in range(START_TRIES):
            if r.returncode != 3:
                break
            time.sleep(START_TRY_SECONDS)     # another start had the lock, and its session is the one just closed: it
            r = subprocess.run([os.path.join(BIN, "factory-up"), "up", stem], **how)     # ends within seconds
    import floor
    if r.returncode == 0 or agentup.sighted(config.session(stem)):        # its exit is that of the start
        floor.starts_seen(config, lambda s: s == stem)
        return None
    if r.returncode == 5:                 # no fault of the start's, so no red line
        return "factory down closed it meanwhile"
    floor.start_result(config, stem, r.returncode or 1, "", r.stderr)
    return "its session did not start again (on Health)"


def record(config, entry):
    import localtime
    path = log_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(localtime.beside(entry, timezone=config.timezone), sort_keys=True) + "\n")   # v21.4 (K4)


def is_running(config, stem):
    """The agent's tmux session is up (after `factory down` the history still holds its last lane), and claude runs in it
    (v21.8, K2: a session left with only its shell is down)."""
    import agentup
    session = config.session(stem)
    r = subprocess.run(["tmux", "has-session", "-t", "=" + session], capture_output=True)
    return r.returncode == 0 and not agentup.without({session})


def pass_once(config, now, lanes=None, dry_run=False, say=None, restart=None, wait_for_note=None, running=None, silent=None):
    """One pass over the agents. -> [(stem, outcome)]: "would restart (context Nk)" (dry run), "restarted",
    "cancelled: a letter arrived" (or what else came), "timed out: no handoff note", or "not: <why>"."""
    if not config.fresh["enabled"]:
        return []
    refused = halt.door(config)              # V20, the halt (H2): no restart, no line, while halted
    if refused:
        return [("*", "not: " + refused)]
    live = lanes is None                     # read the lanes again before a restart, when they are the real ones
    lanes = read_lanes(config, now) if live else lanes
    say = say or (lambda stem, line: globals()["say"](config, stem, line))
    restart = restart or (lambda stem: globals()["restart"](config, stem))
    wait_for_note = wait_for_note or globals()["wait_for_note"]
    running = running or (lambda stem: is_running(config, stem))
    out = []
    on_demand = config.on_demand()
    import theloop
    for stem in agents(config):
        if config.agents[stem]["type"] in theloop.LIST_TYPES:   # v19.2 (K6): cleared by the kit at every order's end
            out.append((stem, "not: it works from its job list, and the kit clears its session at each order's end"))
            continue
        if stem in on_demand:                # v18.2 (K7): started fresh per task; stopped by the floor pass, never restarted
            out.append((stem, "not: on demand, no handoff note: the floor pass stops it"))
            continue
        lane = lanes.get(stem)
        why = ("silent, waiting for it to answer a probe" if stem in (silent or ()) else None) or \
            blocker(config, stem, lane, now) or (None if running(stem) else "its session is not running") or no_environment(config, stem, dry_run)
        if why:
            out.append((stem, "not: " + why))
            continue
        ctx = lane.get("context_tokens") or 0
        if dry_run:
            out.append((stem, "would restart (context %dk)" % (ctx // 1000)))
            continue
        prepare_note(config, stem)
        path = note_path(config, stem)
        before = mtime(path)
        say(stem, LINE % config.fresh_for(stem)["note_words"])
        entry = {"agent": stem, "type": config.agents[stem]["type"], "t": now, "context_before": ctx}
        if not wait_for_note(path, before, NOTE_WAIT):
            outcome = "timed out: no handoff note"
        else:
            after = read_lanes(config).get(stem) if live else lanes.get(stem)
            again = clear(config, stem, after or {})
            outcome = ("cancelled: " + ("a letter arrived" if again in ("a letter waiting", "an inspection in hand") else again)
                       ) if again else "restarted"
            if outcome == "restarted":
                failed = restart(stem)
                outcome = "stopped, and not started again: %s" % failed if failed else outcome
        entry.update(note_words=note_words(path), outcome=outcome)
        record(config, entry)
        out.append((stem, outcome))
    return out


def main(argv):
    args = list(argv)
    dry = "--dry-run" in args
    if "--once" in args:
        config = lib().config()
        for stem, outcome in pass_once(config, time.time(), dry_run=dry):
            print("%-14s %s" % (stem, outcome))
        return 0
    if "--watch" in args:                 # v16.8 (K1): the loop is `factory watch`'s, its fresh pass this one
        import fleetwatch
        return fleetwatch.main([a for a in args if a != "--watch"])
    print("usage: factory fresh --once [--dry-run] | --watch [--every SECONDS]", file=sys.stderr)
    return 2
