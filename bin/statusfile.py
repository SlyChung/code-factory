"""statusfile.py -- v21.4 (K3): the factory's state in one file, and in one line, written by the watcher each pass for a
session outside the factory. Nobody inside it reads them, and no agent is woken by them. Standard library only.

  <tools_dir>/watch/status.json   {t, at, line, word, halted, gate, pace, places, meter, agents, counts, red, unread}
  <tools_dir>/watch/status.txt    the line: OK 11:49 | pace go 76/78 | working 2 | ready 5 | waiting 0 | meter 76% (4 stale) | flags 0

Every time but `t` is a local ISO time. The line's first word: RED when an item on Health is red (flags counts them, `red`
lists them, each with when it began), else UNREAD when a part could not be read (`unread` names it: a part that is not
known is never called well), else HALTED, else SHUT (the usage gate), else OK. A line that has not moved in five minutes
is a watcher that has stopped: its time says so.

  agents    {name: {state, orders, usage, context, last_turn, last_clear, clear_why, cli, cli_old}}; state: working (its
            turn runs, or an order of its own is picked), verdict (every order it has in work is reported), cleared (no
            turn since its last clear), idle, down (its session is not up), or unknown (no lane to read its turn from)
  usage     the agent's own figure: {used, at, responded, stale}, from readings.json
  cli_old   whether the Claude Code its session runs is older than the one installed (it starts the new one when it is
            next restarted); null when either is not known
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
STATUS = os.path.join("watch", "status.json")
LINE = os.path.join("watch", "status.txt")
VERSION_TIMEOUT = 10
_INSTALLED = {}                   # the claude on PATH, by its file and its time: its version, asked once


def paths(config):
    return tuple(config.at_root(os.path.join(config.layout["tools_dir"], rel)) for rel in (STATUS, LINE))


def _iso(config, t):
    import localtime
    return localtime.stamp(t, config.timezone)


def _tz(config):
    import localtime
    return localtime.zone(config.timezone) or datetime.timezone.utc


def _version(text):
    m = re.match(r"\s*(\d+(?:\.\d+)+)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def installed_cli():
    """The version of the claude on PATH, or None; asked again only when its file changes."""
    import shutil
    exe = shutil.which("claude")
    if not exe:
        return None
    try:
        key = (os.path.realpath(exe), os.stat(exe).st_mtime)
        if key not in _INSTALLED:
            r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=VERSION_TIMEOUT,
                               stdin=subprocess.DEVNULL)
            _INSTALLED.clear()
            _INSTALLED[key] = r.stdout.strip().split(" ")[0] if r.returncode == 0 and _version(r.stdout) else None
        return _INSTALLED[key]
    except (OSError, subprocess.SubprocessError):
        return None


def _record(config):
    import board
    return board.load_cached(config.vault_dir) if board.exists(config.vault_dir) else None


def pace(config, now):
    import fleetwatch
    got = fleetwatch.pace_now(config, now)
    return {"holding": got["holding"], "used": got["used"], "line": got["line"] and round(got["line"], 1),
            "ceiling": got["ceiling"], "resumes": _iso(config, got["resumes_at"]) if got["resumes_at"] else None}


def meter(config, now):
    """The weekly reading stored, whose it is, and the agents whose last response is older (readings of its writer)."""
    fleetwatch_gate()
    import usage_gate
    try:
        with open(config.at_root(config.gate["meter_file"]), encoding="utf-8") as h:
            text = h.read()
    except FileNotFoundError:
        return None                               # no reading yet: the gate itself decides on that
    week = usage_gate.parse_meter(text)["limits"].get(usage_gate.WEEK) or {}
    over = now >= week.get("resets_at", now + 1)    # v21.6: kept past its reset until the next week's comes: no figure now
    return {"used": None if over else week.get("used_percentage"), "agent": week.get("agent"), "at": _iso(config, week.get("observed_at")),
            "responded": _iso(config, week.get("responded_at")), "resets": _iso(config, week.get("resets_at")),
            "stale": [s for s in json.loads(text).get("stale") or [] if isinstance(s, str)]}


def fleetwatch_gate():
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]


def places_part(config, now):
    import places
    st = places.read_state(config)
    since = st.get("short_since")
    return {"places": places.allowed(config, now), "target": st.get("target"),
            "short_since": _iso(config, since) if since else None}


def counts(config, rec, now):
    if rec is None:
        return None                               # no board to count
    import places
    got = places.why_idle(config, rec, now)
    return {"ready": got["ready"], "waiting": len(places.to_rule(rec)), "longest_wait_minutes": got["longest_wait"],
            "lent": got["lent"], "queued": got["queued"]}


def agents(config, rec, now, lanes, running, stale=()):
    """Each agent's state and its own figures."""
    import fleetwatch
    import places
    import theloop
    fleetwatch_gate()
    import readings
    import usage_gate
    kept = readings.read(config.at_root(config.gate["meter_file"]))
    lanes = fleetwatch.with_millwright_lanes(config, lanes, None, now)
    clears = {}
    for e in places.read_lines(theloop.clears_path(config)):
        if e.get("what") == "cleared":
            clears[e.get("agent")] = e
    installed = installed_cli()
    out = {}
    for stem in config.agents:
        lane, mine, clear = lanes.get(stem) or {}, kept.get(stem) or {}, clears.get(stem) or {}
        work = places.busy(rec, stem) if rec is not None else []
        up = running(stem)
        call = None if lane.get("pane") else lane.get("last_call")      # a pane's is its last print, not a turn
        turn = max((t for t in (call, theloop.turn_ended(config, stem), theloop.turn_worked(config, stem))
                    if t is not None), default=None)
        if up is None:
            state = "unknown"                     # tmux could not be asked: whether its session is up cannot be told
        elif not up:
            state = "down"
        elif lane.get("state") not in (None, "idle") or lane.get("subs_running") or any(
                o["status"] == "picked" for o in work):
            state = "working"
        elif work:
            state = "verdict"
        elif lane.get("state") is None:
            state = "unknown"                     # no lane: whether its turn runs cannot be told
        elif clear and (turn is None or turn <= clear["t"]):
            state = "cleared"
        else:
            state = "idle"
        week = (mine.get("limits") or {}).get(usage_gate.WEEK) or {}
        has, new = _version(mine.get("version")), _version(installed)
        out[stem] = {"state": state, "orders": [{"id": o["id"], "status": o["status"]} for o in work],
                     "usage": {"used": week.get("used_percentage"), "at": _iso(config, mine.get("read_at")),
                               "responded": _iso(config, mine.get("responded_at")), "stale": stem in stale} if week else None,
                     "context": lane.get("context_tokens"), "last_turn": _iso(config, turn),
                     "last_clear": _iso(config, clear.get("t")), "clear_why": clear.get("why"),
                     "cli": mine.get("version"), "cli_old": has < new if has and new else None}
    return out


class Stopped(Exception):
    """The monitor's collector is not running."""


def _collectors(config, now):
    """What only the monitor's collector knows, from its database, read-only: the parts of it that keep failing, and the
    sessions whose tokens it cannot count. Raises Stopped when the factory runs a monitor and its heartbeat is old, or
    there is none: these are not known then, nor whether an agent's turn runs."""
    import fleetfresh
    import history_store
    import sqlite3
    path = fleetfresh.history_db(config)
    out = {"failing": [], "not_counted": []}
    if not config.monitor.get("enabled", True):
        return out
    if not os.path.isfile(path):
        raise Stopped
    con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        meta = dict(con.execute("SELECT k, v FROM meta WHERE k IN ('beat', 'failing')").fetchall())
        if now - float(meta.get("beat") or 0) > fleetfresh.LANES_STALE_SECONDS:
            raise Stopped
        out["failing"] = json.loads(meta.get("failing") or "[]")
        out["not_counted"] = history_store.not_counted_in(con, now, _tz(config))
    finally:
        con.close()
    return out


def _sessions():
    collector = os.path.join(KIT, "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import health_source
    return health_source.agent_sessions()


def _unreadable(config):
    """The records behind Health's red items that are there and cannot be read, [what each says]: Health's own readers take
    such a file as an empty one, and an item in it would be gone from the line without a word."""
    import fleetwatch
    import floor
    import permstops
    refusals, prompts = permstops.paths(config)
    out = []
    for path, whole in ((floor.findings_path(config), True), (floor.record_path(config), True), (prompts, True),
                        (refusals, False), (fleetwatch.log_path(config), False)):
        try:
            with open(path, encoding="utf-8", errors="strict" if whole else "replace") as h:
                json.load(h) if whole else h.read(1)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as problem:
            out.append("%s: %s" % (os.path.basename(path), type(problem).__name__))
    return out


def red(config, rec, now, was=(), collected=None):
    """Every red item on Health now, [{kind, text, since}], worked out as the dashboard does it, from the same records
    (monitor/collector/health_source.py) and never by asking it. since: when it began; where nothing says, when this
    file first listed it (`was`, the last one's). collected: what only the collector knows (_collectors)."""
    collector = os.path.join(KIT, "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import factory_site
    import floor
    import health_source
    import permstops
    import red_lines
    before, tz = factory_site.SITE, _tz(config)
    factory_site.use(factory_site.from_config(config))
    try:
        hs = health_source.HealthSource(config.correspondence, tz, vault=config.vault_dir, clock=lambda: now,
                                        sessions=health_source.agent_sessions)
        here = factory_site.SITE                  # the floor and the prompts by their own readers: one that cannot be
        doc = {"now": _iso(config, now), "watch": hs.watch_now(), "stuck": hs.stuck_now(),     # read is said, where
               "floor": health_source.hold_floor(floor.health_at(                              # Health shows nothing
                   here.floor, here.stall_hours, tz, now, vault=here.vault_dir, held_limit=here.held_limit_hours),
                   hs.holder()),
               "permissions": permstops.health_at(here.permissions["refusals"], here.permissions["prompts"], now),
               "usage_check": hs.usage_check_now(), "mcp": hs.mcp_now(), "tracker": hs.tracker_now(), "issues": hs.issues_now()}
        doc.update(collected or {})
        records = hs.watch_records()
    finally:
        factory_site.use(before)
    began = {(x.get("kind"), x.get("text")): x.get("since") for x in was if isinstance(x, dict)}
    down = {e.get("agent"): e["t"] for e in records if e.get("kind") == "down"}
    out = []
    for x in red_lines.items(doc):
        since = x["since"]
        if since is None and x["kind"] == "watch" and x["text"].endswith(": session down"):
            since = _iso(config, down.get(x["text"][:-len(": session down")]))
        if since is None and x["kind"] == "floor" and rec is not None:
            named = [o for o in rec.orders.values() if o["id"] in re.findall(r"[\w-]+", x["text"])]
            since = _iso(config, named[0].get("since")) if named else None
        out.append(dict(x, since=since or began.get((x["kind"], x["text"])) or doc["now"]))
    return out


def line_of(doc, clock):
    """The one line."""
    def pct(x):
        return "?" if x is None else ("%.1f" % x).rstrip("0").rstrip(".")
    p, m, c = doc["pace"], doc["meter"], doc["counts"]
    if p is None:
        said = "pace ?"
    elif p["line"] is None:
        said = "pace off"
    else:
        said = "pace %s %s/%s" % ("hold" if p["holding"] else "go", pct(p["used"]), pct(round(p["line"])))
        if p["holding"] and p["resumes"]:
            said += " until %s" % p["resumes"][11:16]
    working = "?" if doc["agents"] is None else sum(1 for a in doc["agents"].values() if a["state"] == "working")
    return "%s %s | %s | working %s | ready %s | waiting %s | meter %s%% (%s stale) | flags %s" % (
        doc["word"], clock, said, working, sum(c["ready"].values()) if c else "?", c["waiting"] if c else "?",
        pct(m and m["used"]), len(m["stale"]) if m else "?", len(doc["red"]) if doc["red"] is not None else "?")


def build(config, now, lanes=None, running=None, failed=None):
    """The status document. failed: what stopped the watcher's own passes, when something did. running(stem): whether its
    session is up, None when that cannot be told. A part that cannot be read is null and named in `unread`; it stops no
    other."""
    import fleetfresh
    import fleetwatch
    import halt
    unread = ["a pass of the watcher: %s" % failed] if failed else []

    def part(name, make):
        try:
            return make()
        except Exception as problem:              # the type only: never what a record says
            unread.append("%s: %s" % (name, type(problem).__name__))
            return None
    if running is None:
        up = part("sessions", _sessions)          # as Health reads them: None when tmux cannot be asked
        if up is None:
            unread.append("sessions: not known")

        def running(stem):
            return None if up is None else config.session(stem) in up
    try:
        with open(paths(config)[0], encoding="utf-8") as h:
            was = json.load(h)
            was = (was.get("last_red") if was.get("red") is None else was["red"]) or ()
    except (OSError, ValueError, AttributeError):
        was = ()
    rec = part("board", lambda: _record(config))
    try:
        collected = _collectors(config, now)
    except Stopped:
        collected = None
        unread.append("monitor: stopped")
    except Exception as problem:
        collected = None
        unread.append("monitor: %s" % type(problem).__name__)
    lanes = part("lanes", lambda: fleetfresh.read_lanes(config, now)) if lanes is None else lanes
    doc = {"t": now, "at": _iso(config, now), "halted": halt.read(config) is not None,
           "gate": "shut" if fleetwatch.gate_is_shut(config, now) else "open",
           "pace": part("pace", lambda: pace(config, now)), "places": part("places", lambda: places_part(config, now)),
           "meter": part("meter", lambda: meter(config, now)), "counts": part("counts", lambda: counts(config, rec, now)),
           "red": part("health", lambda: red(config, rec, now, was, collected))}
    unread += part("records", lambda: _unreadable(config)) or []
    if doc["red"] is None:                        # when an item began is kept for the pass that reads it again
        doc["last_red"] = list(was)
    stale = (doc["meter"] or {}).get("stale") or ()
    doc["agents"] = part("agents", lambda: agents(config, rec, now, lanes or {}, running, stale))
    doc["unread"] = unread
    doc["word"] = ("RED" if doc["red"] else "UNREAD" if unread else "HALTED" if doc["halted"]
                   else "SHUT" if doc["gate"] == "shut" else "OK")
    doc["line"] = line_of(doc, (doc["at"] or "")[11:16])
    return doc


def _put(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        h.write(text)
    os.replace(tmp, path)


def write(config, now=None, **given):
    """Both files, each whole or as it was. -> the document."""
    doc = build(config, time.time() if now is None else now, **given)
    where, line = paths(config)
    _put(where, json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    _put(line, doc["line"] + "\n")
    return doc
