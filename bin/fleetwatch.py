"""fleetwatch.py -- v16.8 (K1): `factory watch`, no letter waits on an idle agent. Standard library only. The owner-side
loop v16.7 began with `factory fresh`; `factory up` starts it in its own tmux session. Never the agent, never the
monitor's collector. While the usage gate is shut it pokes no one and restarts no one.

  fresh   every 60 s: v16.7's pass (fleetfresh.pass_once), when fresh.enabled
  mail    every 2 minutes, when watch.mail_enabled. For each agent idle MAIL_IDLE (no tool call, from the monitor's
          lanes, as v16.7 reads them) with its session up: the letters waiting at the top of its mailbox (not its own,
          not handled/) longer than watch.mail_minutes and not poked about in that long get one line through
          fleetagent.poke, "N letters waiting: <slug>", naming the oldest unread letter first (the read hook's first
          reads, <tools_dir>/watch/reads.jsonl), and one line each in <tools_dir>/watch/pokes.jsonl {kind: poke, agent,
          letter, t}. A letter poked about watch.mail_pokes times and still waiting watch.mail_minutes after the last is
          stuck: one line {kind: stuck, agent, letter, t, pokes, since}, Health's red line (the monitor reads
          pokes.jsonl); it is never poked about again. v17.3 (K1): one letter a pass to the vault, from `factory`,
          listing what became stuck; only unread letters count (no first read), none about a closed task, no notice,
          none older than the watcher's first run (watch/started.json): "N unread letters: <slug>".
  open    every 2 minutes, when watch.open_enabled: the board's tasks open (unclaimed) for watch.open_minutes, by their
          notes' file times, poke an idle orchestrator, "open, unclaimed: p1-t45-builders, p1-t46-builders"; again only after
          watch.open_minutes. One line {kind: open, agent, tasks, t}.

  In a converted vault (the second review of #44, F6) the mail pass and its notice batches type nothing into an agent
  that works orders (a room, the inspector, the vault, the millwright): its letters are mail orders on its job list,
  and the loop alone types into its session.

  The order (v18, K2; v18.2: the floor pass, which files what it acts on before the mail pass would poke about it):
  every 60 s the fresh pass; every 2 minutes, after it, fresh, then runs, floor, loop, mail, open and morning; the
  notice batch, the stuck report and the roll call close the mail pass. The loop (bin/theloop.py) runs after the floor
  pass (the second review of #44, F1), all of them in turn(). So a fresh start is decided before the
  notice batch, and a restart counts as an agent's notice batch (v17.8). v17.9's idle compaction is Claude Code's
  own setting, apart from this loop: the fresh pass, when on, restarts a long-lived agent first; the millwright,
  never in it, compacts by its setting alone.

    factory watch                        the loop (`factory up` starts it)
    factory watch --once                 one turn of the loop: the fresh, runs, floor, loop, mail, open and morning passes, each
                                         outcome printed
    factory watch --once --dry-run       what the fresh pass would do; nothing changes, mail and open not run
"""
import contextlib
import halt
import json
import os
import re
import shutil
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

MAIL_IDLE = 180.0          # seconds without a tool call: idle enough to be poked (the brief's 3 minutes)
MAIL_EVERY = 120.0         # the mail and open passes
FRESH_EVERY = 60.0         # the fresh pass, as v16.7
POKES = os.path.join("watch", "pokes.jsonl")
READS = os.path.join("watch", "reads.jsonl")
STARTED = os.path.join("watch", "started.json")     # v17.3 (K1): when the watcher first ran in this factory
LOOP_STARTED = os.path.join("watch", "loop-started.json")   # v19: when this watcher's loop started (each factory up)
SENDER = "factory"                                  # v17.3 (K1): the watcher's letters are the kit's, never the owner's
ARCHIVED = os.path.join("watch", "archived.json")   # v17.3 (A4): the day the log was last archived
LAST_PASS = os.path.join("watch", "last-pass.json")  # v17.3 (A2): each turn of the loop, for Health's watcher-down line
ALARM_TIMEOUT = 20                                  # v17.3 (A2): seconds watch.alarm_cmd may take
FOLLOW_SECONDS = 1800.0    # v21.4 (K6): how long after a poke its outcome is written, where no clear came before
LINES = "lines-%s.log"     # v21.4 (K5): the watcher's printed lines, <tools_dir>/watch/lines-<day>.log
LINES_DAYS = 14            # the days they are kept
POKED = ("poke", "probe", "open")                    # the lines that ask an agent to act
SILENT_SKIP = "not: silent, waiting for it to answer a probe"
# The review of #24 (item 2): a probe asks for what leaves a sign of life (a tool call or a first read), mail or none
PROBE_ASK = "factory watch: list your mailbox, so the watcher knows you are here"
DAY = 86400.0


def lib():
    import fleetlib
    return fleetlib


def fresh():
    import fleetfresh
    return fleetfresh


def log_path(config, rel=POKES):
    return config.at_root(os.path.join(config.layout["tools_dir"], rel))


def beside(config, entry):
    """v21.4 (K4): a record's line with `at`, its time for a person to read."""
    import localtime
    return localtime.beside(entry, timezone=config.timezone)


def read_log(config, now=None):
    """The log's records. v17.3 (A4): given now, only those younger than watch.log_days, and every `stuck` line (a stuck
    letter stays stuck: archive_log keeps its line while the letter waits)."""
    out = []
    cutoff = None if now is None else now - config.watch["log_days"] * DAY
    try:
        with open(log_path(config), encoding="utf-8") as handle:
            for line in handle:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict):
                    continue
                if cutoff is not None and e.get("kind") != "stuck" and (e.get("t") or 0) <= cutoff:
                    continue
                out.append(e)
    except OSError:
        pass
    return out


def archive_log(config, now):
    """v17.3 (A4): once a day, the lines older than watch.log_days move to pokes-<year>-<month>.jsonl beside the log (by
    each line's own month, UTC), appended; nothing is deleted. A `stuck` line stays while its letter still waits at the
    top of its agent's mailbox, so the letter is never reported again."""
    path = log_path(config)
    mark = log_path(config, ARCHIVED)
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    try:
        with open(mark, encoding="utf-8") as handle:
            if json.load(handle).get("day") == day:
                return
    except (OSError, ValueError, AttributeError):
        pass
    cutoff = now - config.watch["log_days"] * DAY
    keep, move = [], {}
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            e = json.loads(line)
            t = float(e.get("t") or 0)
        except (ValueError, AttributeError, TypeError):
            keep.append(line)
            continue
        if t > cutoff or (e.get("kind") == "stuck" and still_waits(config, e)):
            keep.append(line)
        else:
            move.setdefault(time.strftime("%Y-%m", time.gmtime(t)), []).append(line)
    if move:
        for month, moved in sorted(move.items()):
            fd = os.open(log_path(config, os.path.join("watch", "pokes-%s.jsonl" % month)),
                         os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.writelines(moved)
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.writelines(keep)
        os.replace(tmp, path)
    os.makedirs(os.path.dirname(mark), mode=0o700, exist_ok=True)
    with open(mark, "w", encoding="utf-8") as handle:
        json.dump({"day": day}, handle)


def still_waits(config, e):
    stem, name = e.get("agent"), e.get("letter")
    if stem not in config.agents or not isinstance(name, str) or "/" in name:
        return False
    return os.path.isfile(os.path.join(config.correspondence, config.mailbox(stem), name))


def record(config, entry):
    path = log_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(beside(config, entry), sort_keys=True) + "\n")


def mailbox_count(config, stem):
    return sum(1 for n in fresh().inbox(config, stem) if not n.lower().startswith("readme"))


def waiting_now(config, stem):
    """mailbox_count, or None when it cannot be read: a poke does not wait on its record."""
    try:
        return mailbox_count(config, stem)
    except Exception:
        return None


def poked(config, stem, at, letters):
    """v21.4 (K6): a poke that went in, whoever sent it: {kind: poked, agent, t, letters}: when its sending began, and the
    letters at the top of its mailbox then. Never raises: a poke does not wait on its record."""
    try:
        record(config, {"kind": "poked", "agent": stem, "t": at, "letters": letters})
    except Exception:
        pass


def _cleared_since(config, stem, t):
    """The first clear of the agent after t, from the loop's record: its line, or None."""
    import places
    import theloop
    for e in places.read_lines(theloop.clears_path(config), t):
        if e.get("agent") == stem and e.get("what") == "cleared" and (e.get("t") or 0) > t:
            return e
    return None


def pokes_followed(config, now, lanes=None):
    """v21.4 (K6): what followed each poke, written once: at the agent's next clear, else FOLLOW_SECONDS after the poke.
    {kind: followed, agent, poked: the poke's t, t, turn: whether it took a turn since, before that clear (null when only
    a sign from after the clear is left, whose start line begins a turn too), letters_before, letters_after, cleared: the
    clear's reason or null, cleared_at}. -> [(stem, outcome)]."""
    import theloop
    log = read_log(config, now)
    done = {(e.get("agent"), e.get("poked")) for e in log if e.get("kind") == "followed"}
    out = []
    for e in log:
        stem, t = e.get("agent"), e.get("t")
        if e.get("kind") != "poked" or (stem, t) in done or stem not in config.agents:
            continue
        clear = _cleared_since(config, stem, t)
        if clear is None and halt.elapsed(config, t, now) < FOLLOW_SECONDS:
            continue
        lanes = fresh().read_lanes(config, now) if lanes is None else lanes
        last = (lanes.get(stem) or {}).get("last_call")
        signs = [x for x in (last, theloop.turn_ended(config, stem), theloop.turn_worked(config, stem))
                 if x is not None and x > t]
        turn_ = True if any(clear is None or x <= clear["t"] for x in signs) else None if signs else False
        left = mailbox_count(config, stem)
        record(config, {"kind": "followed", "agent": stem, "poked": t, "t": now, "turn": turn_,
                        "letters_before": e.get("letters"), "letters_after": left,
                        "cleared": clear and clear.get("why"), "cleared_at": clear and clear.get("t")})
        out.append((stem, "the poke of %s: %s; letters %s, now %s; %s" % (
            clock_text(config, t)[:5], {True: "a turn", False: "no turn"}.get(turn_, "a turn before its clear: not known"), e.get("letters"), left,
            "cleared: %s" % clear.get("why") if clear else "not cleared since")))
    return out


def first_reads(config):
    """{(agent, letter)} from the read hook's record (K2); set() when there is none."""
    out = set()
    try:
        with open(log_path(config, READS), encoding="utf-8") as handle:
            for line in handle:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    out.add((r.get("agent"), r.get("letter")))
    except OSError:
        pass
    return out


def gate_is_shut(config, now=None):
    """The usage gate, as the fence reads it: shut unless its state is "ok" (a meter it cannot read is shut)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    try:
        import usage_gate
        g = config.gate
        return usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)["state"] != "ok"
    except Exception:
        return True


PACE_HOLDS = 50          # V20 addendum (A4): the last starts and lifts the pace's record keeps


def pace_path(config):
    """v19.6 (K1): the pace's own record beside the meter: {holding, resets_at, anchor, t, holds}; holds (V20 addendum,
    A4) the last PACE_HOLDS starts and lifts, [{t, holding, used, line}]."""
    return os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "pace.json")


def _pace_record(config):
    try:
        with open(pace_path(config), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_pace(config, data):
    path = pace_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(beside(config, data), h)
    os.replace(path + ".tmp", path)


def pace_now(config, now=None, write=False):
    """v19.6 (K1): the weekly limit against its pace line (usage_gate.pace) -> {line, ceiling, holding, resumes_at, used,
    state}. A hold lifts only gate.pace_resume under the line, so the last pass's holding is read from the record;
    write (the watcher's turn, once a pass) keeps it. With pace off, no weekly reading or a reading past its reset:
    never holding, as the gate decides today."""
    now = time.time() if now is None else now
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    g = config.gate
    info = usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)
    week = (info.get("limits") or {}).get(usage_gate.WEEK) or {}
    saved = _pace_record(config)
    wanted = saved.get("anchor_wanted")             # the second review of #48 (install 2): no fresh reading at install
    if isinstance(wanted, dict):
        if _fresh(week, g, now):
            if wanted.get("resets_at") is None or usage_gate.same_window(wanted["resets_at"], week["resets_at"]):
                saved = dict(saved, anchor={"resets_at": week["resets_at"], "t": now,
                                            "used": week["used_percentage"]})
            saved = {k: v for k, v in saved.items() if k != "anchor_wanted"}
            if write:
                _write_pace(config, saved)
        else:                                       # until the watcher's first fresh reading, the pace holds nothing
            return _until_checked(config, now, saved, {
                "line": None, "ceiling": g["threshold"] - g.get("owner_reserve", 0), "holding": False,
                "resumes_at": None, "used": week.get("used_percentage"), "state": info["state"], "changed": False})
    same = usage_gate.same_window(saved.get("resets_at"), week.get("resets_at"))
    was = bool(saved.get("holding")) and same
    got = usage_gate.pace(info, g, now, holding=was, anchor=saved.get("anchor"))
    if was:
        got = _until_checked(config, now, saved, got)
    changed = got["holding"] != was
    if write and (changed or not same):
        holds = [h for h in saved.get("holds") or [] if isinstance(h, dict)]
        reset = not same and bool(saved.get("holding")) and not got["holding"]     # a hold the week's reset ended
        if changed or reset:            # V20 addendum (A4): each start and lift, which the rehearsal's pace row reads
            holds = (holds + [beside(config, {"t": now, "holding": got["holding"], "used": got["used"],
                                              "line": got["line"]})])[-PACE_HOLDS:]
        _write_pace(config, dict(saved, holding=got["holding"], resets_at=week.get("resets_at"), t=now, holds=holds))
    if not was:                          # v21.6 (K1): the threshold's own hold, which no record keeps, ended by the reset
        got = _until_checked(config, now, saved, got)
    return dict(got, state=info["state"], changed=changed)


def _until_checked(config, now, saved, got):
    """v21.6 (K1): the pace, still holding where the clock alone would lift the hold and the usage check
    (bin/usagecheck.py) comes first; one that cannot be told holds nothing."""
    try:
        import usagecheck
        if got["holding"] or not usagecheck.waits(config, now, saved):
            return got
    except Exception:
        return got
    return dict(got, holding=True, line=got["ceiling"] if got["line"] is None else got["line"], resumes_at=now)


def check_pass(config, now):
    """v21.6 (K1): the watcher's, before any other pass, when neither halted nor shut: a hold due to lift on the clock
    is checked first. -> (lines, wait): wait True when this turn runs no pass."""
    import usagecheck
    start = time.monotonic()
    try:
        out = usagecheck.before_lift(config, now)
        own_failure("check")
        return out
    except Exception as problem:                  # the time it failed, not the time it began: its spacing runs from here
        own_failure("check", problem)
        usagecheck.failed(config, now + time.monotonic() - start, problem)
        return [("*", "the usage check failed: %s; the clock decides" % type(problem).__name__)], False


def _fresh(week, g, now):
    """A weekly reading the pace may anchor on: there, before its reset, and observed within gate.hold_seconds."""
    seen = (week or {}).get("observed_at")
    return bool(week) and now < week["resets_at"] and seen is not None and now - seen <= g["hold_seconds"]


def pace_anchor(config, now=None, out=None):
    """v19.6 (K1), at the install: the weekly reading now, so the line of the week the factory is installed in runs from
    it to the ceiling at the reset and a week already ahead of the line holds nothing. The second review of #48
    (install 2): with no weekly reading, or one older than gate.hold_seconds, no anchor is taken from it; the record
    asks for one at the watcher's first fresh reading, and until then the pace holds nothing. out, when given, is
    told which. -> the anchor, or None."""
    now = time.time() if now is None else now
    out = out or (lambda line: None)
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    g = config.gate
    info = usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)
    week = (info.get("limits") or {}).get(usage_gate.WEEK)
    if week and now >= week["resets_at"]:
        week = None                                 # a reading past its reset: no week to anchor
    if not _fresh(week, g, now):
        why = ("no weekly reading" if not week else "the weekly reading is %d h old (%s used)" % (
            (now - (week.get("observed_at") or 0)) // 3600, _pct(week["used_percentage"])))
        out("the pace: %s at the install, so this week's line is anchored at the watcher's first fresh reading; "
            "until then the pace holds nothing" % why)
        _write_pace(config, dict(_pace_record(config), anchor_wanted={
            "t": now, "resets_at": week["resets_at"] if week else None}))
        return None
    anchor = {"resets_at": week["resets_at"], "t": now, "used": week["used_percentage"]}
    record = {k: v for k, v in _pace_record(config).items() if k != "anchor_wanted"}
    _write_pace(config, dict(record, anchor=anchor))
    out("the pace: this week's line runs from %s at the install to %s at the reset (%s)" % (
        _pct(anchor["used"]), _pct(g["threshold"] - g.get("owner_reserve", 0)),
        time.strftime("%Y-%m-%d %H:%M", time.localtime(anchor["resets_at"]))))
    return anchor


def _pct(x):
    return ("%.1f" % x).rstrip("0").rstrip(".")


def pace_holds(config, now=None):
    """v19.6 (K1): whether the factory holds to its pace now (read only); a pace that cannot be read holds nothing:
    the gate itself decides then, as it does today."""
    try:
        return pace_now(config, now)["holding"]
    except Exception:
        return False


def starts_held(config, now=None):
    """Nothing new starts: the gate is shut, or the factory holds to its pace (v19.6, K1)."""
    return gate_is_shut(config, now) or pace_holds(config, now)


def pace_parts(config, got, now=None):
    """The pace in points of the weekly limit, and the time picking resumes in the factory's zone (with its day when
    that is not today; None when not holding). -> (head, when)."""
    head = "%d points of the week used, the line at %d, the ceiling %d" % (round(got["used"]), round(got["line"]),
                                                                              round(got["ceiling"]))
    if not got["holding"] or got.get("resumes_at") is None:
        return head, None
    day, stamp = lib().letter_date(config, got["resumes_at"])
    today = lib().letter_date(config, time.time() if now is None else now)[0]
    return head, stamp[11:16] if day == today else "%s %s" % (day, stamp[11:16])


def _threshold(config):
    """The gate's threshold as the gate reads it (its default when the setting is missing or out of range)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    return usage_gate.read_threshold((getattr(config, "gate", None) or {}).get("threshold"))


def pace_words(config, got, now=None):
    """The pace as the owner reads it: holding (and when picking resumes) or running under it; None without a line."""
    if got.get("line") is None:
        return None
    head, when = pace_parts(config, got, now)
    if got["holding"] and got.get("used") is not None and got["used"] >= max(got["ceiling"], _threshold(config)):
        return "the gate is shut until %s: %s" % (when, head)    # figures 7 of the first review of #49: at the ceiling
    if got["holding"]:                                          # with no reserve, the threshold; with one, a hold to it
        return "holding to the pace: %s; picking resumes at %s" % (head, when)
    return "running under the pace: %s" % head


def loop_started(config):
    """The review of #41: when the running watcher's loop started ({t}, written as the loop starts, so after each
    `factory up`); 0 when there is none."""
    try:
        with open(log_path(config, LOOP_STARTED), encoding="utf-8") as handle:
            t = json.load(handle).get("t")
        return float(t) if isinstance(t, (int, float)) else 0.0
    except (OSError, ValueError, AttributeError):
        return 0.0


def mark_loop_started(config, now):
    path = log_path(config, LOOP_STARTED)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump({"t": now}, handle)
    os.replace(path + ".tmp", path)


def started_at(config, now):
    """v17.3 (K1): when the watcher first ran here (<tools_dir>/watch/started.json), written on its first pass. A letter
    older than that is never poked about or reported: it is the sweep's and Health's."""
    path = log_path(config, STARTED)
    try:
        with open(path, encoding="utf-8") as handle:
            t = json.load(handle).get("t")
        if isinstance(t, (int, float)):
            return float(t)
    except (OSError, ValueError, AttributeError):
        pass
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"t": now}, handle)
    return float(now)


def moved_letters(config):
    """v17.3 (K4): {(mailbox, letter)} that `factory mail sweep --old-names` moved: the first-run cutoff spares them."""
    out = set()
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "mail-sweeps.jsonl")),
                  encoding="utf-8") as handle:
            for line in handle:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("rule") == "old-name":
                    out.add((r.get("mailbox"), r.get("letter")))
    except OSError:
        pass
    return out


def waiting(config, stem, reads=frozenset(), board=None, since=None, moved=frozenset(), notices=False):
    """[(name, mtime)] of the letters at the top of the agent's mailbox the watcher may poke about, oldest first: not its
    own; v17.3 (K1): not read (no first read on record: a read letter is the agent's to finish and file), about no
    closed task and no notice (bin/mailclosed.py, the drain's and the monitor's test), and not older than the watcher's
    first run (unless the old-name sweep moved it). v17.8 (K4): with notices, only the notices, by the same rules."""
    import mailclosed
    box = config.mailbox(stem)
    folder = os.path.join(config.correspondence, box)
    out = []
    import mailnames
    for name in fresh().inbox(config, stem):
        named = mailnames.parse(name)
        if name.lower().startswith("readme") or (named is not None and named["sender"] == stem):
            continue                                  # a letter the agent filed itself is not mail to it (the drain's rule)
        if named is not None and (named["sender"] == SENDER or (named["sender"] == config.owner_mailbox
                                                                and named["slug"].startswith("stuck-letter"))):
            continue                                  # v17.3 (A1): the watcher's own letters, and v16.8's, are never mail
        if (stem, name) in reads:
            continue
        path = os.path.join(folder, name)
        try:
            t = os.lstat(path).st_mtime
        except OSError:
            continue
        if since is not None and t < since and (box, name) not in moved:
            continue
        hd = mailclosed.head(path)
        if mailclosed.is_notice(hd.get("asking for")) != notices:
            continue
        if board is not None and mailclosed.closed(name, hd, board, config.owner_mailbox):
            continue
        out.append((name, t))
    return sorted(out, key=lambda nm: (nm[1], nm[0]))


def slug_of(name):
    """What the letter is about, as its name says it after the date and the sender: `p1-t4-builders-tests-ready`."""
    import mailnames
    named = mailnames.parse(name)
    if named is None:
        return name[:-3]
    return name[:-3][len(named["date"]) + 1 + len(named["sender"]) + 1:]


def turn_over(lane):
    """V20 (K3): the one notion of an agent's turn being over, the loop's and every pass's: its lane reads idle (the
    monitor's, from the Stop hook; the millwright's, theloop.pane_lanes) and none of its subagents is running."""
    lane = lane or {}
    return lane.get("state") == "idle" and not lane.get("subs_running")


def own_turn_over(lane):
    """v21.5 (K1): whether the session itself is at its prompt, its background subagents running or not (a result comes
    back as a turn of its own: code.claude.com/docs/en/sub-agents). The monitor reads a session with live subagents as
    working, so this goes by the session's own state (lanes_now.own_state); a monitor that does not write it says
    nothing of this, and the turn is over only as turn_over has it. For the tell of places alone."""
    lane = lane or {}
    own = lane.get("own_state")
    return own == "idle" if own else turn_over(lane)


def idle(lane, now):
    """Whether a line may be typed into an agent's session: its turn is over (turn_over). v17.3 (A3): an agent with no
    lane (no last call in the monitor's history) is idle: its session's running decides, and the answer to the poke
    (A2) says the rest. A lane that reads no state (a monitor before v19.2) is idle after MAIL_IDLE with no tool call."""
    lane = lane or {}
    if lane.get("state") is not None:
        return turn_over(lane)
    last = lane.get("last_call")
    return last is None or now - last >= MAIL_IDLE


def has_lane(lane):
    return (lane or {}).get("last_call") is not None


def reads_by_time(config):
    """{agent: the latest first read's time} from the read hook's record (A2: a first read is a sign of life)."""
    import calendar
    out = {}
    try:
        with open(log_path(config, READS), encoding="utf-8") as handle:
            for line in handle:
                try:
                    r = json.loads(line)
                    t = calendar.timegm(time.strptime(r["first_read"], "%Y-%m-%dT%H:%M:%SZ"))
                except (ValueError, KeyError, TypeError):
                    continue
                if isinstance(r.get("agent"), str):
                    out[r["agent"]] = max(out.get(r["agent"], 0), t)
    except OSError:
        pass
    return out


def watch_state(log):
    """What the log says now: {silent: {agent: since}, silent_at: {agent: t}, down: set, asked: {agent: [t]} (pokes,
    probes, open pokes), probes: {agent: last t}, alarm: the open alarm's line or None, lanes: {agent: nolane|lane},
    rollcall: this incident's roll call or None, bare: {agent: since when its session has held no claude} (v21.8)}."""
    st = {"silent": {}, "silent_at": {}, "down": set(), "asked": {}, "probes": {}, "alarm": None, "lanes": {},
          "rollcall": None, "clock_faults": set(), "bare": {}}
    for e in log:
        kind, agent = e.get("kind"), e.get("agent")
        t = e.get("t") or 0
        if kind in POKED and agent:
            st["asked"].setdefault(agent, []).append(t)
            if kind == "probe":
                st["probes"][agent] = t
        elif kind == "silent":
            st["silent"][agent], st["silent_at"][agent] = e.get("since") or t, t
        elif kind == "answered":
            st["silent"].pop(agent, None)
        elif kind == "down":
            st["down"].add(agent)
        elif kind == "up":
            st["down"].discard(agent)
        elif kind == "alarm":
            st["alarm"] = e
        elif kind == "alarm_clear":
            st["alarm"] = st["rollcall"] = None
        elif kind == "rollcall":
            st["rollcall"] = e
        elif kind == "rollcall_end":
            st["rollcall"] = None
        elif kind in ("nolane", "lane"):
            st["lanes"][agent] = kind
        elif kind == "bare":
            st["bare"][agent] = t
        elif kind == "bare_over":
            st["bare"].pop(agent, None)
        elif kind == "clock_fault" and agent:      # K7 (first-day faults): recorded once a stamp
            st["clock_faults"].add((agent, e.get("since")))
    return st


def silent_agents(config, now):
    """{agent: since} of the agents silent now (A2): the fresh and open passes leave them to the probe."""
    return dict(watch_state(read_log(config, now))["silent"])


def clock_text(config, t):
    """A time as the owner reads it, HH:MM in the factory's zone with its offset: "14:20 -05:00" (the first-day faults
    brief, K7: a time in a letter carries its offset)."""
    return lib().letter_date(config, t)[1][11:]


def stamp_text(config, t):
    """A time that may be another day's, as the owner reads it: "2026-12-03 15:30 -05:00" (K7: the alarm's since could
    be days old, and a bare HH:MM read as today's afternoon)."""
    return lib().letter_date(config, t)[1]


def day_clock_text(config, t):
    """A time days away as the owner reads it: "Monday 2026-12-14 at 08:00 -05:00", in the factory's zone."""
    import datetime
    stamp = lib().letter_date(config, t)[1]
    return "%s %s at %s" % (datetime.date.fromisoformat(stamp[:10]).strftime("%A"), stamp[:10], stamp[11:])


def monitor_stale(config, now):
    """The first-day faults brief (K7): the monitor's heartbeat is older than the lanes' own bound, so no session's
    answer can be seen; a database with no heartbeat (or none at all) is not stale. Read-only."""
    if not config.monitor.get("enabled", True):
        return False
    try:
        import monitorwatch
        beat, _ = monitorwatch.heartbeat(config)
    except Exception:
        return False
    return beat is not None and now - beat > fresh().LANES_STALE_SECONDS


def auth_status(run=subprocess.run, which=shutil.which):
    """v17.3 (A2, 6): "logged out" when the CLI says so: `claude auth status` exits 1 with its JSON (authMethod), as its
    documentation states (cli-reference: "Exits with code 0 if logged in, 1 if not"). Any other answer, an older CLI
    without the command, or no CLI: None, and the alarm says only "not answering"."""
    exe = which("claude")
    if not exe:
        return None
    try:
        r = run([exe, "auth", "status"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        doc = json.loads(r.stdout or "")
    except ValueError:
        return None
    return "logged out" if r.returncode == 1 and isinstance(doc, dict) and "authMethod" in doc else None


def _exec(argv, shell=False, timeout=ALARM_TIMEOUT):
    """Run the owner's alarm command: a list, never a shell. -> None, or what went wrong, one short line."""
    try:
        r = subprocess.run(argv, shell=False, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "timed out after %d s" % timeout
    except (OSError, subprocess.SubprocessError) as problem:
        return "cannot run: %s" % type(problem).__name__
    return None if r.returncode == 0 else "exit %d" % r.returncode


def run_alarm_cmd(cmd, line):
    """watch.alarm_cmd with the alarm's line as its last argument, ALARM_TIMEOUT seconds at most. -> None or the failure."""
    return _exec(list(cmd) + [line], shell=False, timeout=ALARM_TIMEOUT)


def beat(config, now, every):
    """v17.3 (A2, 7): <tools_dir>/watch/last-pass.json {t, every}, written each turn of the loop."""
    path = log_path(config, LAST_PASS)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"t": now, "every": every}, handle)
    os.replace(tmp, path)


WAITED = [0.0]               # the seconds this turn has waited on starts, which its later passes' time takes in
BEATING_SECONDS = 900.0      # how long a start is covered for (`beating`): one that never ends shows as a late watcher


@contextlib.contextmanager
def beating(config, seconds=30.0, most=BEATING_SECONDS):
    """v21.8: the watcher's sign of life renewed while it waits on a start (an environment slow to come up), so Health
    does not call it late, for `most` seconds. Nothing where no watcher's turn is on record."""
    import threading
    began = time.monotonic()
    end = began + most
    over = threading.Event()

    def renew():
        while not over.wait(seconds) and time.monotonic() < end:
            try:
                with open(log_path(config, LAST_PASS), encoding="utf-8") as handle:
                    every = json.load(handle)["every"]
                beat(config, time.time(), every)
            except (OSError, ValueError, KeyError, TypeError):
                pass
    thread = threading.Thread(target=renew, daemon=True)
    thread.start()
    try:
        yield
    finally:
        over.set()
        thread.join()
        WAITED[0] += time.monotonic() - began


def update_silence(config, stem, st, lane, read_t, now, running):
    """A2 (1): after a poke, watch.answer_minutes for a sign of life (a tool call in its lane after the poke, or a first
    read). With neither, `silent` since the first poke it left unanswered; any sign of life after that, `answered`."""
    # the review of #25 (item 4): a lane made from the millwright's pane is no sign of life (the poke's own echo is
    # output): its pane says only whether it is idle, and a first read answers
    call = None if (lane or {}).get("pane") else (lane or {}).get("last_call")
    life = max([t for t in (call, read_t) if t is not None] or [None])
    since = st["silent"].get(stem)
    if since is not None:
        if life is not None and life > since:
            record(config, {"kind": "answered", "agent": stem, "t": now, "since": since})
            st["silent"].pop(stem)
        return
    unanswered = [t for t in st["asked"].get(stem, []) if life is None or t > life]
    if unanswered and halt.elapsed(config, min(unanswered), now) >= config.watch["answer_minutes"] * 60 and running(stem):
        record(config, {"kind": "silent", "agent": stem, "since": min(unanswered), "t": now})
        st["silent"][stem], st["silent_at"][stem] = min(unanswered), now


def probe_line(config, stem, letters, tasks=None):
    """The review of #24 (item 2): the probe's ask, then what waits for the agent when anything does: its unread count
    and oldest letter, or, for the orchestrator, the board's open tasks."""
    line = PROBE_ASK
    if letters:
        first = sorted(letters, key=lambda nt: (nt[1], nt[0]))[0][0]
        line += "; %d unread letter%s: %s" % (len(letters), "" if len(letters) == 1 else "s", slug_of(first))
    if config.agents[stem]["type"] == "orchestrator":
        open_ = sorted(t for t, state, _ in (board_tasks(config) if tasks is None else tasks) if state == "open")
        if open_:
            line += "; open, unclaimed: %s" % ", ".join(open_)
    return line


def roll_call(config, st, now, up, lanes, poke, letters_of):
    """The review of #24 (item 1): two agents silent, so every other running session is asked once, a probe each, and
    the alarm is judged watch.answer_minutes later over sessions that have all been asked. One roll call an incident."""
    asked = [s for s in up if s not in st["silent"] and idle(lanes.get(s), now)]
    for stem in asked:
        poke(stem, probe_line(config, stem, letters_of(stem)))
        record(config, {"kind": "probe", "agent": stem, "t": now, "rollcall": True})
        st["probes"][stem] = now
        st["asked"].setdefault(stem, []).append(now)
    st["rollcall"] = {"kind": "rollcall", "t": now, "agents": asked}
    record(config, st["rollcall"])
    return asked


def bare_sessions(config, st, now, bare):
    """v21.8 (its second review): the agents whose session stands with no claude in it, recorded as each begins and ends.
    Nothing is typed there, so none of them turns silent; left out, the alarm would say nothing when claude ends in
    every session. Each of those that have stood watch.answer_minutes, as an unanswered line would have, is named on Health
    (one alone raises no alarm). -> {agent: since} of them."""
    import floor
    for stem in sorted(set(bare) - set(st["bare"])):
        record(config, {"kind": "bare", "agent": stem, "t": now})
        st["bare"][stem] = now
    for stem in sorted(set(st["bare"]) - set(bare)):
        record(config, {"kind": "bare_over", "agent": stem, "t": now})
        st["bare"].pop(stem)
    stood = {s: t for s, t in st["bare"].items() if halt.elapsed(config, t, now) >= config.watch["answer_minutes"] * 60}
    for stem in sorted(stood):
        floor.find(config, stem, "no claude runs in %s's session, so nothing reaches it: factory attach %s shows what is "
                   "there, factory up %s starts it" % (stem, stem, stem), now, cause={"kind": "no claude", "agent": stem})
    return stood


def fleet_alarm(config, st, now, running, file_letter, alarm_run, auth_check, lanes=None, poke=None, letters_of=None,
                bare=None):
    """A2 (5): the silent agents at least watch.alarm_share of the running sessions, and at least two: one alarm per
    incident (a record, a letter to the owner from `factory`, watch.alarm_cmd once); cleared when they fall under it.
    The review of #24 (item 1): only an agent with mail is ever poked, so at two silent the rest are asked first (a roll
    call), and the share is judged once they have had watch.answer_minutes to answer. bare (v21.8): bare_sessions'
    answer, silent agents too."""
    asked = [s for s, a in config.agents.items() if a["type"] != "desk" and running(s)]      # the desk is never typed to, so never silent
    silent = dict(bare or {}, **{s: t for s, t in st["silent"].items() if s in asked or s in st["bare"]})

    def judged(silent):
        up, quiet = [s for s in config.agents if s in asked or s in silent], sorted(silent)
        return up, quiet, len(quiet) >= 2 and up and len(quiet) / float(len(up)) >= config.watch["alarm_share"]
    up, quiet, raised = judged(silent)
    alarm = st["alarm"]
    if alarm and not raised:
        record(config, {"kind": "alarm_clear", "t": now, "since": alarm.get("since"), "lasted": now - (alarm.get("since") or now)})
        st["rollcall"] = None
        return
    if alarm:
        return
    stale = monitor_stale(config, now)
    if stale:
        # K7 (first-day faults): with the heartbeat stale the lanes say nothing, so every poked agent reads as silent; the
        # stop is the monitor's (K1: monitorwatch restarts it and writes its own letter), never "sessions not answering".
        # v21.8: a session with no claude in it is read from tmux and the processes, so those are judged all the same
        silent = dict(bare or {})
        up, quiet, raised = judged(silent)
        if not raised:
            return
    call = st["rollcall"]
    if len(quiet) < 2:
        if call:
            record(config, {"kind": "rollcall_end", "t": now})
            st["rollcall"] = None
        return
    if stale:
        pass                                     # no roll call: an answer to it could not be seen
    elif call is None:
        if roll_call(config, st, now, asked, lanes or {}, poke or (lambda stem, line: None),
                     letters_of or (lambda stem: waiting(config, stem))):
            return
    elif call.get("agents") and halt.elapsed(config, call["t"], now) < config.watch["answer_minutes"] * 60:
        return
    if not raised:
        return
    # K7 (first-day faults): a silence stamped later than now is never printed; it is recorded, once, for Health
    later = [s for s in quiet if silent[s] > now]
    for s in later:
        if (s, silent[s]) not in st.setdefault("clock_faults", set()):
            record(config, {"kind": "clock_fault", "agent": s, "since": silent[s], "t": now})
            st["clock_faults"].add((s, silent[s]))
    stamps = [silent[s] for s in quiet if s not in later]
    since = min(stamps) if stamps else None
    cause = (auth_check or auth_status)()
    line = "%d of %d sessions have not answered%s%s. Check the login, the network and the machine." % (
        len(quiet), len(up), " since %s" % stamp_text(config, since) if since is not None else "",
        (": " + cause) if cause else "")
    record(config, {"kind": "alarm", "t": now, "since": since if since is not None else now, "silent": len(quiet),
                    "running": len(up), "agents": quiet, "line": line, "cause": cause})
    body = "%s\n\n%s" % (line, "\n".join(
        "- %s: silent (its record is stamped later than now: the machine's clock or the watch log is wrong; on Health)"
        % s if s in later else "- %s: silent since %s" % (s, stamp_text(config, silent[s])) +
        (" (claude does not run in its session: factory up %s)" % s if s in st["bare"] else "") for s in quiet))
    write_report(config, config.owner_mailbox, "alarm", "Alarm: %d of %d sessions not answering" % (len(quiet), len(up)),
                 body, len(quiet), now, file_letter)
    cmd = config.watch.get("alarm_cmd")
    if cmd:
        problem = (alarm_run or _exec)(list(cmd) + [line], shell=False, timeout=ALARM_TIMEOUT)
        record(config, {"kind": "alarm_cmd", "t": now, "ok": problem is None, "error": problem})


def defaults(config, lanes, poke, running, gate_shut, now):
    lanes = fresh().read_lanes(config, now) if lanes is None else lanes
    poke = poke or (lambda stem, line: __import__("fleetagent").poke(config, stem, None, None, line=line))
    running = running or (lambda stem: fresh().is_running(config, stem))
    gate_shut = gate_shut or (lambda: gate_is_shut(config, now))
    return lanes, poke, running, gate_shut


def session_activity(config, stem):
    """v17.4 (K2): when the agent's tmux session last printed (#{window_activity}, epoch seconds), or None when tmux cannot
    say. The millwright has no lane in the monitor's history (it is outside the roster); this tells the watcher whether
    it is idle."""
    try:
        r = subprocess.run(["tmux", "display-message", "-p", "-t", config.session(stem) + ":", "#{window_activity}"],
                           capture_output=True, text=True, timeout=2)
        return float(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def with_millwright_lanes(config, lanes, activity, now=None):
    """The lanes, with each millwright that has none given its pane's lane (v17.4, K2), for whether its turn is over:
    marked `pane`, it is never a sign of life (the review of #25, item 4). V20 (K3): the loop's own reading
    (theloop.pane_lanes: quiet, and the Stop hook has let the turn end), so a poke waits for the turn's end as a clear
    does."""
    import theloop
    return theloop.pane_lanes(config, lanes, time.time() if now is None else now, activity=activity)


def issues_held(config):
    """-> (at the top, waiting on the kit, the oldest's mtime or None) of the factory's issues mailbox (v17.4, K3)."""
    box = os.path.join(config.correspondence, "issues")
    found = {"top": [], "waiting": []}
    for where, folder in (("top", box), ("waiting", os.path.join(box, "waiting"))):
        try:
            with os.scandir(folder) as it:
                for e in it:
                    if (e.name.endswith(".md") and not e.name.startswith(".") and not e.name.lower().startswith("readme")
                            and e.is_file(follow_symlinks=False)):
                        found[where].append(e.stat(follow_symlinks=False).st_mtime)
        except OSError:
            continue
    times = found["top"] + found["waiting"]
    return len(found["top"]), len(found["waiting"]), (min(times) if times else None)


def morning_pass(config, now, poke=None, running=None, gate_shut=None, lanes=None, activity=None):
    """v17.4 (K2): the charter's "each morning, read issues", given a clock. Once a day, from watch.morning in the project's
    time zone, when issues holds anything, an idle millwright is poked with one line: the count at the top, the count
    waiting on the kit, the oldest's age. Under the usage gate; a `morning` line in the log; never twice in a day."""
    stems = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if not stems:
        return []
    poke = poke or (lambda stem, line: __import__("fleetagent").poke(config, stem, None, None, line=line))
    running = running or (lambda stem: fresh().is_running(config, stem))
    gate_shut = gate_shut or (lambda: starts_held(config, now))      # v19.6 (K1): no morning pass in a hold
    day, stamp = lib().letter_date(config, now)
    if stamp[11:16] < config.watch["morning"]:
        return []
    if any(e.get("kind") == "morning" and e.get("day") == day for e in read_log(config, now)):
        return []
    if gate_shut():
        return [("*", "not: the usage gate is shut, or the factory holds to its pace")]
    top, waiting, oldest = issues_held(config)
    if not top and not waiting:
        return []
    stem = stems[0]
    if not running(stem):
        return [(stem, "not: its session is not running")]
    lanes = with_millwright_lanes(config, lanes, activity, now)
    if not idle(lanes.get(stem), now):
        return [(stem, "not: busy")]
    line = "issues: %d at the top, %d waiting on the kit, the oldest %d d" % (top, waiting, int((now - oldest) // 86400))
    poke(stem, line)
    record(config, {"kind": "morning", "agent": stem, "day": day, "t": now, "top": top, "waiting": waiting})
    return [(stem, "poked: " + line)]


def on_lists(config):
    """The second review of #44 (F6): in a converted vault, the agents that work orders (theloop.LIST_TYPES). Their
    letters are mail orders on their job lists (K7) and a notice waits for their housekeeping (A3), so the mail pass and
    its notice batches never type into their sessions; the loop alone does."""
    import theloop
    import floor
    planners = {s for s, a in config.agents.items() if a["type"] in ("planner", "desk")}     # v19.3 (K1): never typed to
    if not floor._board(config):
        return planners
    return planners | {s for s, a in config.agents.items() if a["type"] in theloop.LIST_TYPES}


def shut_letter(config, now, file_letter=None):
    """V20, the owner's decision on #49 (gate 2): a gate shut by a limit other than the week (the five-hour one) is one
    letter to the owner, from `factory`, once for that shut (the limit and its window's reset), where each working
    agent used to write one. The week's shut keeps each agent's own letter. -> True when written."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    g = config.gate
    try:
        info = usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)
    except Exception:
        return False
    limit = info.get("limit") or usage_gate.WEEK
    if info["state"] != "gated" or limit == usage_gate.WEEK:
        return False
    reading = (info.get("limits") or {}).get(limit) or {}
    key = "%s@%s" % (limit, reading.get("resets_at"))
    if any(e.get("kind") == "shut_letter" and e.get("key") == key for e in read_log(config, now)):
        return False
    used = reading.get("used_percentage")
    resets = reading.get("resets_at")
    import board
    try:
        picked = sorted((o["id"], o.get("agent")) for o in board.load(config.vault_dir).orders.values()
                        if o.get("status") == "picked")
    except Exception:
        picked = []
    week = (info.get("limits") or {}).get(usage_gate.WEEK) or {}       # the fourth review of #48 (4): the week too
    week_used, week_resets = week.get("used_percentage"), week.get("resets_at")
    week_over = (isinstance(week_used, (int, float)) and week_used >= g["threshold"]
                 and not (isinstance(week_resets, (int, float)) and now >= week_resets))    # v21.6: kept past its reset
    then = ("then the week, at %d%% and over the threshold too, keeps it shut until it resets%s, and no other "
            "letter comes for that." % (int(week_used), " on %s" % day_clock_text(config, week_resets)
                                          if isinstance(week_resets, (int, float)) else "")
            if week_over else "then the work goes on by itself.")
    body = ("The usage gate shut the factory at %s of its %s limit. Each agent's writes are refused, apart from "
            "letters, until the window resets%s; %s Nothing is asked of you.\n\n"
            "Orders picked when it shut:\n%s" % (
                "%d%%" % int(used) if isinstance(used, (int, float)) else "the threshold", limit,
                " at %s" % clock_text(config, resets) if isinstance(resets, (int, float)) else "", then,
                "\n".join("- %s (%s)" % p for p in picked) or "- none"))
    written = write_report(config, config.owner_mailbox, "stopped", "Factory stopped at its %s limit" % limit, body,
                           1, now, file_letter, ceiling=False)    # the fourth review of #48 (3): past the day's
    record(config, {"kind": "shut_letter", "t": now, "key": key, "limit": limit, "used": used})   # ceiling too, and
    return written                                                # recorded once written


def mail_pass(config, now, lanes=None, poke=None, running=None, gate_shut=None, reads=None, file_letter=None,
              read_times=None, alarm_run=None, auth_check=None, activity=None):
    """One mail pass. -> [(stem, outcome)]: "poked: <line>", "probed: <line>", "stuck: <letter>", or "not: <why>"."""
    w = config.watch
    if not w["mail_enabled"]:
        return []
    bare = lambda: set()                 # noqa: E731
    if running is None:                  # v20.2 (K9): tmux asked once a pass, not once an agent; each answer was
        sessions, there = [], set()      # already kept for the pass (asked, below), so nothing it decides changes

        def running(stem):
            if not sessions:
                import fleetagent
                there.update(fleetagent.tmux_sessions())
                sessions.append(fleetagent.agents_up(there))
            return config.session(stem) in sessions[0]

        def bare():
            on_demand = config.on_demand()
            running("")
            if not there:                # tmux did not answer (the watcher runs in it): this pass knows of none
                return None
            import agentup
            seen = agentup.states()      # one not read now stays as it was: no answer is no sight of claude
            empty = {s for s in config.agents if seen.get(config.session(s)) in (agentup.IDLE, agentup.OTHER)
                     or s in st["bare"] and config.session(s) not in seen}
            return {s for s in empty if s not in on_demand and config.session(s) in there}
    lanes, poke, running, gate_shut = defaults(config, lanes, poke, running, gate_shut, now)
    if gate_shut():
        return [("*", "not: the usage gate is shut")]
    lanes = with_millwright_lanes(config, lanes, activity, now)
    asked = {}
    ask_running = running
    running = lambda stem: asked[stem] if stem in asked else asked.setdefault(stem, bool(ask_running(stem)))  # noqa: E731
    reads = first_reads(config) if reads is None else reads
    read_times = reads_by_time(config) if read_times is None else read_times
    every, most = w["mail_minutes"] * 60.0, w["mail_pokes"]
    since = started_at(config, now)
    moved = moved_letters(config)
    import mailclosed
    board = mailclosed.board(config.vault_dir)
    newly = []
    archive_log(config, now)
    log = read_log(config, now)
    st = watch_state(log)
    pokes, stuck = {}, set()
    for e in log:
        key = (e.get("agent"), e.get("letter"))
        if e.get("kind") == "poke":
            pokes.setdefault(key, []).append(e.get("t") or 0)
        elif e.get("kind") == "stuck":
            stuck.add(key)
    out = []
    on_demand = config.on_demand()
    listed = on_lists(config)
    for stem in config.agents:
        if stem in on_demand and not running(stem):   # v18.2 (K8): stopped on demand: the floor starts it for its mail
            continue
        if config.agents[stem]["type"] in ("planner", "desk"):  # v19.3 (K1): started for one job, never typed to, mail or none
            continue
        no_lane(config, stem, lanes.get(stem), st["lanes"].get(stem), running, now)
        if stem in st["down"] and running(stem):
            record(config, {"kind": "up", "agent": stem, "t": now})
            st["down"].discard(stem)
        update_silence(config, stem, st, lanes.get(stem), read_times.get(stem), now, running)
        if stem in listed:                            # F6: its mail is on its job list; nothing typed into it here
            continue
        letters = waiting(config, stem, reads, board, since, moved)
        if stem in st["silent"] and running(stem):   # A2 (2), the review of #24 (item 2): the agent is the problem, not
            last = max(st["silent_at"].get(stem, 0), st["probes"].get(stem, 0))     # its letters: a probe on its own
            if now - last >= w["silent_minutes"] * 60 and idle(lanes.get(stem), now):  # clock, a letter due or not
                line = probe_line(config, stem, letters)
                poke(stem, line)
                record(config, {"kind": "probe", "agent": stem, "t": now})
                st["probes"][stem] = now
                out.append((stem, "probed: " + line))
            else:
                out.append((stem, SILENT_SKIP))
            continue
        due = [(n, t) for n, t in letters if now - t >= every and (stem, n) not in stuck]
        if not due:
            continue
        if not running(stem):                         # A2 (3): down is said once, and nothing goes stuck
            if stem not in st["down"]:
                record(config, {"kind": "down", "agent": stem, "t": now})
                st["down"].add(stem)
            out.append((stem, "not: its session is not running"))
            continue
        for n, t in due:                              # poked mail_pokes times and still here: stuck, once
            times = pokes.get((stem, n), [])
            if len(times) >= most and halt.elapsed(config, max(times), now) >= every:
                record(config, {"kind": "stuck", "agent": stem, "letter": n, "t": now, "pokes": len(times), "since": t})
                newly.append((stem, n, t, len(times)))
                stuck.add((stem, n))
                out.append((stem, "stuck: %s" % n))
        pokable = [(n, t) for n, t in due if (stem, n) not in stuck and len(pokes.get((stem, n), [])) < most
                   and now - max(pokes.get((stem, n), [0])) >= every]
        if not pokable:
            continue
        if not idle(lanes.get(stem), now):
            out.append((stem, "not: busy"))
            continue
        first = sorted(pokable, key=lambda nt: (nt[1], nt[0]))[0][0]
        line = "%d unread letter%s: %s" % (len(letters), "" if len(letters) == 1 else "s", slug_of(first))
        poke(stem, line)
        for n, _ in pokable:
            record(config, {"kind": "poke", "agent": stem, "letter": n, "t": now})
        st["asked"].setdefault(stem, []).append(now)
        out.append((stem, "poked: " + line))
    out += notice_batches(config, now, lanes, poke, running, reads, board, since, moved, log, st)
    if newly:
        report_stuck(config, newly, now, file_letter)
    empty = bare()
    if empty is not None:
        fleet_alarm(config, st, now, running, file_letter, alarm_run, auth_check, lanes=lanes, poke=poke,
                    letters_of=lambda stem: waiting(config, stem, reads, board, since, moved),
                    bare=bare_sessions(config, st, now, empty))
    return out


def fresh_restarts(config):
    """The fresh pass's restarts, from its record (fresh.jsonl): [{agent, t}]."""
    out = []
    try:
        with open(fresh().log_path(config), encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if (isinstance(e, dict) and e.get("outcome") == "restarted" and isinstance(e.get("agent"), str)
                        and isinstance(e.get("t"), (int, float))):
                    out.append({"agent": e["agent"], "t": e["t"]})
    except OSError:
        pass
    return out


def notice_batches(config, now, lanes, poke, running, reads, board, since, moved, log, st):
    """v17.8 (K4): a notice is filed and waits; it is not poked on its own. When an idle agent's oldest unread notice is
    older than watch.notice_minutes, one poke names the count, however many there are, and none again for as long.
    Written as `notice_batch`: never a `poke` on a letter, so it never makes one stuck nor counts toward the alarm. The
    millwright's `issues` is not batched (the owner's mailbox and the design sessions' are no agent's)."""
    every = config.watch["notice_minutes"] * 60.0
    last = {}
    for e in log:
        if e.get("kind") == "notice_batch":
            last[e.get("agent")] = max(last.get(e.get("agent"), 0), e.get("t") or 0)
    for e in fresh_restarts(config):     # review of #29: a fresh start counts as the batch: the new session reads them
        last[e["agent"]] = max(last.get(e["agent"], 0), e["t"])
    out = []
    listed = on_lists(config)
    for stem in config.agents:
        if config.mailbox(stem) == __import__("factory_config").ISSUES or stem in st["silent"] or stem in listed:
            continue
        ns = waiting(config, stem, reads, board, since, moved, notices=True)
        if not ns or now - ns[0][1] < every or now - last.get(stem, 0) < every:
            continue
        if not running(stem) or not idle(lanes.get(stem), now):
            continue
        n = len(ns)
        line = ("%d notices waiting: read each, then file it" % n) if n > 1 else "1 notice waiting: read it, then file it"
        poke(stem, line)
        record(config, {"kind": "notice_batch", "agent": stem, "t": now, "count": n})
        out.append((stem, "notices: %d" % n))
    return out


def no_lane(config, stem, lane, state, running, now):
    """v17.3 (A3): one `nolane` line when an agent whose session runs has no activity record (Health: "no activity record;
    its plugin may not be reporting"), one `lane` line when it has one again; nothing in between. The millwright is
    outside the monitor's roster and never has a lane: it is poked as idle, and no line is written for it."""
    if config.agents[stem]["type"] == "millwright":
        return
    if has_lane(lane):
        if state == "nolane":
            record(config, {"kind": "lane", "agent": stem, "t": now})
    elif state != "nolane" and running(stem):
        record(config, {"kind": "nolane", "agent": stem, "t": now})


def reports_today(config, now):
    """The reports (A1) written on now's day, in the factory's zone."""
    day = lib().letter_date(config, now)[0]
    return sum(1 for e in read_log(config, now) if e.get("kind") == "report"
               and lib().letter_date(config, e.get("t") or 0)[0] == day)


def report_stuck(config, newly, now, file_letter=None):
    """v17.3 (K1): one letter a pass to the vault, from `factory` (never the owner), for its digest's "Mail nobody serves":
    a line per agent and letter newly stuck, its age and its pokes. The vault cannot read <tools_dir>, where the stuck
    lines are, so the letter stays; a pass with nothing newly stuck writes nothing. v17.3 (A1): a report never goes to the
    mailbox it is about: the vault's own stuck letters go to the owner's mailbox, in one letter; and no more than
    watch.reports_per_day letters a day, both kinds counted. Past it, one `ceiling` line (Health's red line) and nothing
    written: Health carries the stuck lines."""
    vault_box = config.mailbox(config.vault_stem) if config.vault_stem else None

    def age(since):
        m = int((now - since) // 60)
        return "%d min" % m if m < 120 else "%d h" % (m // 60)
    groups = [(config.vault_stem, [x for x in newly if config.mailbox(x[0]) != vault_box],
               "For the digest's \"Mail nobody serves\""),
              (config.owner_mailbox, [x for x in newly if config.mailbox(x[0]) == vault_box],
               "They wait in the vault's own mailbox, so this goes to you, not to it")]
    for to, items, why in groups:
        if not to or not items:
            continue
        lines = ["- %s: `%s` · waiting %s · %d pokes" % (stem, name, age(since), n) for stem, name, since, n in items]
        body = ("Newly stuck: %d letter%s that `factory watch` poked about and that brought no answer; it stops poking "
                "about them. %s:\n\n%s" % (len(items), "" if len(items) == 1 else "s", why, "\n".join(lines)))
        write_report(config, to, "stuck-letters", "Stuck: %d letter%s nobody has answered"
                     % (len(items), "" if len(items) == 1 else "s"), body, len(items), now, file_letter)


def write_report(config, to, slug, subject, body, n, now, file_letter=None, ceiling=True, kind=None):
    """One of the watcher's letters, from `factory`, under the day's ceiling (watch.reports_per_day, every kind counted):
    past it, a `ceiling` line and nothing written. -> True when written. ceiling=False: the five-hour shut's one letter,
    written past the ceiling (it is one a shut) and recorded as its own kind, `shut_report`, which the ceiling does not
    count (the fifth review of #48, ruling 4). kind: the record's own kind for another such letter (the first-day faults
    brief, K1: the monitor's one letter a stop, `monitor_report`)."""
    import fleetagent
    limit = config.watch["reports_per_day"]
    if ceiling and reports_today(config, now) >= limit:
        record(config, {"kind": "ceiling", "t": now, "limit": limit, "n": n, "to": to})
        return False
    (file_letter or fleetagent.file_letter)(config, to, slug, subject, "awareness, no action", body, next_free=True,
                                            sender=SENDER)
    record(config, {"kind": kind or ("report" if ceiling else "shut_report"), "to": to, "t": now, "n": n})
    return True


def board_tasks(config):
    """[(task id, state, mtime)] of the board's task notes (Board/Tasks, flat or in a goal's folder)."""
    import board
    import vaultnotes as vn
    found = vn.grouped_notes(os.path.join(config.vault_dir, vn.TASKS), vault=config.vault_dir)
    out = []
    with board.look(config.vault_dir):                               # v22.1 (K3): every note from one look
        for rel, path in (found if isinstance(found, list) else []):
            nid = vn.note_id(rel)
            try:
                task = vn.parse_task(vn.read_note(path), nid)       # v19.1: from the record, once converted
                out.append((nid, task["state"], os.lstat(path).st_mtime))
            except Exception:
                continue
    return out


def open_pass(config, now, lanes=None, poke=None, running=None, gate_shut=None, tasks=None):
    """One open-task pass. -> [(orchestrator, outcome)]."""
    w = config.watch
    orch = next((s for s, a in config.agents.items() if a["type"] == "orchestrator"), None)
    if not w["open_enabled"] or orch is None or orch in config.on_demand():   # v18.2 (K7): the floor hands it tasks
        return []
    lanes, poke, running, gate_shut = defaults(config, lanes, poke, running, gate_shut, now)
    if gate_shut():
        return [("*", "not: the usage gate is shut")]
    every = w["open_minutes"] * 60.0
    import floor                                  # v19: never a chore that is not a room's, nor a task still waiting
    due = sorted(t for t, state, at in (board_tasks(config) if tasks is None else tasks)
                 if state == "open" and now - at >= every and floor.kit_hands(config, t))
    if not due:
        return []
    last = max([e.get("t") or 0 for e in read_log(config, now) if e.get("kind") == "open"] or [0])
    if now - last < every:
        return []
    if orch in silent_agents(config, now):        # v17.3 (A2): it waits for the probe's answer, on the mail pass's clock
        return [(orch, SILENT_SKIP)]
    if not idle(lanes.get(orch), now) or not running(orch):
        return [(orch, "not: busy or not running")]
    line = "open, unclaimed: %s" % ", ".join(due)
    poke(orch, line)
    record(config, {"kind": "open", "agent": orch, "tasks": due, "t": now})
    return [(orch, "poked: " + line)]


def floor_pass(config, now):
    """v18.2 (K2): the kit holds the floor: work orders' stages moved on typed letters (bin/floor.py)."""
    import floor
    import projectversion
    return (projectversion.tag_pass(config, now)                             # v2.0.0 (part 1, K7): a version's tags still owed
            + floor.floor_pass(config, now)                                  # v19.3 (K1): then the planner, none
            + floor.planner_pass(config, now, gate_shut=lambda: starts_held(config, now))   # in a hold (v19.6, K1)
            + floor.budget_pass(config, now))                                # v19.3 (K4): orders over budget


def runs_pass(config, now):
    """v17.9 (K6, K5): the run-request queue, kept: its withdrawn/ made when missing. -> [(id, outcome)]."""
    import fleetruns
    fleetruns.ensure_withdrawn(config)
    out = [(old, "withdrawn, superseded by %s" % new) for old, new in fleetruns.supersede(config, now=now)]
    # review of #31 (item 5): what a request withdrawn with no replacement holds is told, once
    out += [(rid, "its held requests told") for rid, _ in fleetruns.tell_withdrawn(config, now=now)]
    import standing
    out += standing.unasked_pass(config, now)                 # v18.4 (K2): what an open rerun window covers
    import runnotice
    return out + runnotice.notice_pass(config, now)          # v18.4 (K10): the owner's notice, at a crossing


def rooms_pass(config, now):
    """v2.0.0 (part 4, K6): a room's agent that is dead or stuck, started again. -> [(stem, outcome)]; a failure is one line,
    and the turn goes on."""
    try:
        import roomwatch
        wrong = []
        out = roomwatch.room_pass(config, now, failed_at=wrong)
        own_failure("rooms", wrong[0] if wrong else None)
        return out
    except Exception as problem:
        own_failure("rooms", problem)
        return [("*", "the rooms' pass failed: %s" % type(problem).__name__)]


def loop_pass(config, now):
    """v19.2 (K1, K3): the loop (bin/theloop.py): held orders freed, sessions cleared, idle agents told, and the mail,
    issue, answer, chore and built orders made. The second review of #44 (F1): nothing ran it before."""
    import theloop
    return theloop.loop_pass(config, now)


PASSES = ("runs", "floor", "loop", "rooms", "mail", "open", "morning")


def halt_pass(config, now, found=None):
    """V20, the halt (H2): what a halted factory's turn does: nothing typed, nothing started; one line saying so. H3:
    past halt.grace_minutes, each session still working is named, once for each change of who is (a turn under way
    finishes: nothing interrupts it), in the watch log ("halt working") and as a line of its own."""
    out = [("*", "not: " + (halt.door(config) or "the factory is halted"))]
    h = halt.read(config)
    if h is None or h["t"] is None or now - h["t"] < config.halt["grace_minutes"] * 60:
        return out
    try:
        working = (found or halt.sessions(config, now))["working"]
    except Exception:
        return out
    since = h["since"] or halt.iso(h["t"])
    said = [e for e in read_log(config, now) if e.get("kind") == "halt working" and e.get("since") == since]
    if (said[-1].get("agents") if said else []) != working:
        record(config, {"kind": "halt working", "since": since, "agents": working, "t": now})
        out += [(stem, "still working past the halt's grace (halt.grace_minutes): its turn finishes, nothing "
                       "interrupts it") for stem in working]
    return out


FAILING = {}             # v21.4 (K3): {part: the error's type} of the passes that say their own failure, until each runs


def own_failure(part, problem=None):
    """A pass that catches its own error, for the status file: failing with `problem`, or None: it ran."""
    if problem is None:
        FAILING.pop(part, None)
    else:
        FAILING[part] = type(problem).__name__


def repair_pass(config, now, loop=True):
    """v2.0.0 (part 6, K1): Health names every repair on the installed release and every file of it changed with no repair on
    record, and the owner is told of a repair no release has replaced; then the kit's part of what the millwright asks for
    (restarts.watch_over). Halted or not: it types nothing. -> [(stem, outcome)]; a failure is one line, and the turn goes on."""
    try:
        import repair
        import restarts
        out = [("repair", line) for line in restarts.watch_over(config, now, loop=loop)]      # first: a letter that cannot be written
        old = repair.health(config, now)          # holds up no start and no repair
        if old:
            with restarts.worker(config) as got:          # it writes the record the worker writes
                out += [("repair", line) for line in repair.tell_old(config, old, now)] if got else []
        own_failure("repair")
        return out
    except Exception as problem:
        own_failure("repair", problem)
        return [("repair", "the repair pass failed: %s" % type(problem).__name__)]


def monitor_pass(config, now):
    """The first-day faults brief (K1): the collector's heartbeat, every turn of the loop, before the halt and the gate
    are read: restarting it uses no tokens. -> [(stem, outcome)]; a failure is one line, and the turn goes on."""
    try:
        import monitorwatch
        out = monitorwatch.monitor_pass(config, now)
        own_failure("monitor")
        return out
    except Exception as problem:
        own_failure("monitor", problem)
        return [("monitor", "the monitor's pass failed: %s" % type(problem).__name__)]


def tracker_pass(config, now):
    """v2.0.0 (part 5, K1): what waits for the owner's tracker, sent by a process of its own beside the watcher: a
    tracker that takes a minute to answer holds no turn. Whatever the usage gate says, as it uses no tokens; not in a
    halt. -> [(stem, outcome)]; a failure is one line, and the turn goes on."""
    try:
        import startcheck
        import tracker
        startcheck.started(config)
        out = tracker.start_pass(config, now)
        own_failure("tracker")
        return out
    except Exception as problem:
        own_failure("tracker", problem)
        return [("tracker", "the tracker's pass failed: %s" % type(problem).__name__)]


def desk_pass(config, now):
    """v2.0.0 (part 5, K2): what waits on the owner, and the line of progress, brought up to the board as it is; the desk
    started for what is to be worded. Gated or not: the gate holds the desk's session, never a notice. Not in a halt.
    While the kit starts the whole factory again the desk is ended as ever, which that waits for, and none is started (settling).
    -> [(stem, outcome)]; a failure is one line, and the turn goes on."""
    try:
        import desk
        import tracker
        out = desk.desk_pass(config, now, starts=not settling(config))
        own_failure("desk")
        with contextlib.suppress(OSError, ValueError):
            tracker.desk_fault(config, None, now)
        return out
    except Exception as problem:
        own_failure("desk", problem)
        with contextlib.suppress(Exception):      # a record that cannot be read either says so itself
            tracker.desk_fault(config, problem, now)
        return [("desk", "the desk's pass failed: %s" % type(problem).__name__)]


def offers_back(config, now, why="gate"):
    """v21.5 (K1): the gate is shut, so a pick of the orders a room was told of is refused: told again once it opens,
    and the time until then is not counted against anyone. v21.7: and at a halt's start, as the loop's first pass after
    it does."""
    import places
    import roomwatch
    import theloop
    try:
        roomwatch.shut(config, now)       # v2.0.0 (part 4, K6): however short, no time that a room stood still
    except OSError as problem:
        print("watch: the rooms' record: %s" % type(problem).__name__, file=sys.stderr, flush=True)
    places_stop(config, now, why)
    places.pause(config)
    state = theloop.read_state(config)
    if state.get("places_told") or state.get("told_orders"):
        theloop.offers_end(state, now)
        theloop.write_state(config, state)


def places_stop(config, now, why):
    """v21.7: the record of the places says when a halt or a shut gate stopped the watcher's turns; a failure of it stops
    nothing."""
    try:
        import placelog
        placelog.note_stop(config, now, why)
    except Exception as problem:
        print("watch: the places' record: %s" % type(problem).__name__, file=sys.stderr, flush=True)


def settling(config):
    """v2.0.0 (part 6, K1): whether the kit is starting the whole factory again: nobody is told or started by a pass until it
    is done, so the work under way comes to its end."""
    import restarts
    return restarts.quiet(config)


def pushes(config, now):
    """v2.0.0 (part 3, K3): what was merged is pushed, whatever the usage gate says; a halt stops it, as it stops the turn."""
    try:                                  # v2.0.0 (part 3, K3): what was merged is pushed
        import pushing
        changed = pushing.pushing_pass(config, now)
        import floor
        floor.clear_findings(config, now, only="push")       # under a shut gate no other pass clears them
        own_failure("pushing")
    except Exception as problem:
        own_failure("pushing", problem)
        changed = [("*", "what waits to be pushed cannot be worked out: %s" % type(problem).__name__)]
    if changed:
        yield "pushing", changed


def turn(config, now):
    """The passes after the fresh pass, in order, each run when the one before it has finished; none while the usage
    gate is shut. -> [(name, [(stem, outcome)])], a generator, so a pass that raises stops the ones after it. V20, the
    halt (H2): while the factory is halted, the halt's own pass alone; a timer that comes due in a halt runs once after
    the resume (the rulings of 2026-12-10 evening, 3)."""
    if halt.read(config) is not None:
        try:
            offers_back(config, now, "halt")
        except Exception as problem:              # the halt's own pass waits on no record
            print("watch: the offers at a halt: %s" % type(problem).__name__, file=sys.stderr, flush=True)
        yield "halt", halt_pass(config, now)
        return
    if gate_is_shut(config, now):
        shut_letter(config, now)          # V20, the owner's decision on #49 (gate 2): one letter for a five-hour shut
        offers_back(config, now)
        return
    if settling(config):
        offers_back(config, now, "restart")
        return
    try:                                  # v19.6 (K1): the pace, kept once a turn; its line in the turn's record,
        got = pace_now(config, now, write=True)       # said when a hold starts or lifts ("not:" lines are not printed)
        words = pace_words(config, got, now)
        if words is None and got.get("changed") and not got["holding"]:     # the first review of #49 (gate 8): a
            words = "the hold lifted: the weekly limit reset"                # hold that ends at the reset is said
        words = words if got.get("changed") or not words else "not: " + words
        own_failure("pace")
    except Exception as problem:
        own_failure("pace", problem)
        words = "the pace cannot be read (%s): nothing holds" % type(problem).__name__
    if words:
        yield "pace", [("*", words)]
    try:                                  # v21 (K1, K5): the places, moved once a turn from the landing; the
        import places                     # capacity record's line
        moved = places.step(config, now)
        own_failure("places")
        own_failure("places-record", places.RECORD_FAILED[0])      # v21.7: a turn goes on without it, and says so
    except Exception as problem:
        own_failure("places", problem)
        moved = [("*", "the places cannot be worked out (%s): the baselines, and none is lent" % type(problem).__name__)]
        try:
            places.close(config, now)             # review 1 of #57: fails closed
        except Exception:
            pass
    if moved:
        yield "places", moved
    WAITED[0] = 0.0
    for name in PASSES:                   # v21.8: a pass after a start was waited for has its own time, not one before it
        yield name, globals()[name + "_pass"](config, now + (WAITED[0] if WAITED[0] >= 1 else 0))
    now += WAITED[0] if WAITED[0] >= 1 else 0
    try:                                  # v21.4 (K6): what followed each poke
        followed = pokes_followed(config, now)
        own_failure("pokes")
    except Exception as problem:
        own_failure("pokes", problem)
        followed = [("*", "what followed the pokes cannot be written: %s" % type(problem).__name__)]
    if followed:
        yield "pokes", followed
    try:                                  # v2.0.0 (part 2, K2): changes of version, and the sessions they move
        import versions
        changed = versions.versions_pass(config, now)
        own_failure("versions")
    except Exception as problem:
        own_failure("versions", problem)
        changed = [("*", "the changes of version cannot be worked out: %s" % type(problem).__name__)]
    if changed:
        yield "versions", changed
    try:                                  # v2.0.0 (part 3, K2): what is confirmed is merged, and the copies of what is over go
        import merging
        changed = merging.merging_pass(config, now)
        own_failure("merging")
    except Exception as problem:
        own_failure("merging", problem)
        changed = [("*", "what waits to be merged cannot be worked out: %s" % type(problem).__name__)]
    if changed:
        yield "merging", changed
    yield from pushes(config, now)
    if not config.floor["enabled"]:       # v21.5: the floor pass, which clears each finding once its cause is gone, is off
        import floor
        floor.clear_findings(config, now)


def status_written(config, now, failed=None):
    """v21.4 (K3): the status file and its line (statusfile.py), after every pass, halted, shut or failed (failed: the
    type of what stopped the last ones, until they run through), and with those that say their own failure (FAILING).
    -> None, or what went wrong."""
    if config is None:
        return None
    try:
        import statusfile
        if halt.read(config) is not None or gate_is_shut(config, now):
            for part in ("pace", "places", "places-record", "pokes", "check", "versions", "merging", "rooms") + (("pushing",) if halt.read(config) is not None else ()):          # they do not run now: whether they would is not known
                own_failure(part)
        parts = ([failed] if failed else []) + ["%s %s" % x for x in sorted(FAILING.items())]
        statusfile.write(config, now, failed=", ".join(parts) or None)
    except Exception as problem:
        return "the status file cannot be written: %s" % type(problem).__name__
    return None


def lines_name(config, now):
    return LINES % lib().letter_date(config, now)[0]


def keep_line(config, now, line):
    """v21.4 (K5): a line the watcher prints, into the day's file too (the factory's day); a day's first line takes the
    files past LINES_DAYS away. Never raises: the watcher does not wait on its own record."""
    try:
        path = log_path(config, os.path.join("watch", lines_name(config, now)))
        folder = os.path.dirname(path)
        os.makedirs(folder, mode=0o700, exist_ok=True)
        if not os.path.lexists(path):
            oldest = lines_name(config, now - (LINES_DAYS - 1) * DAY)
            for name in os.listdir(folder):
                if re.fullmatch(LINES.replace(".", r"\.") % r"\d{4}-\d\d-\d\d", name) and name < oldest:
                    os.unlink(os.path.join(folder, name))
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except Exception:
        pass


def take_config(now):
    """v21.5 (K4): the settings for this pass: a changed factory.toml taken up; one that cannot be read, or holds a value
    of the wrong kind, leaves the settings the watcher had and is a red item on Health until it is put right."""
    config, fault = lib().fresh_config()
    try:
        import floor
        path = floor.config_fault_path(config)
        if fault:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as h:
                h.write(fault + "\n")
            floor.find(config, "factory.toml", "the watcher keeps the settings it had: %s" % fault, now,
                       cause={"kind": "config"})
        elif os.path.exists(path):
            os.remove(path)
            floor.clear_findings(config, now)
        own_failure("settings")
    except Exception as problem:                  # what Health says never stops a pass; the status file says it failed
        own_failure("settings", problem)
    return config


def turns_every(every):
    """v21.5: a watcher told to turn seldom has not stopped between two turns: the clocks that count only while it turns
    (places.GAP) allow for two of them."""
    import places
    places.GAP = max(places.GAP, 2 * every)


def the_one_watcher(say):
    """v2.0.0 (part 6): (the settings, the lock held until this process ends), or (.., None): another watcher runs. No pass runs
    before that is known."""
    import restarts
    while True:
        try:
            config = lib().config()
            return config, restarts.one_watcher(config)
        except Exception as problem:
            say("watch: waits, as it cannot tell whether another watcher runs: %s" % type(problem).__name__)
            time.sleep(30)


def gated(config, now):
    """One turn while the usage gate is shut."""
    print("the usage gate is shut: no pass runs")
    offers_back(config, now)
    for name, done in pushes(config, now):
        for stem, outcome in done:
            print("%-6s %-14s %s" % (name, stem, outcome))
    status_written(config, now)


def main(argv):
    if lib().in_repair_tests():
        print("factory watch: refused: a repair's tests start and stop nothing of the factory", file=sys.stderr)
        return 2
    args = list(argv)
    dry = "--dry-run" in args
    every = MAIL_EVERY
    if "--every" in args:
        every = float(args[args.index("--every") + 1])
        turns_every(every)
    if "--once" in args:                  # v17 (K2), v18: one turn of the loop, in the loop's order
        config = lib().config()
        now = time.time()
        if not dry:                       # K1 (first-day faults): the monitor's pass, halted or gated or not
            for stem, outcome in monitor_pass(config, now):
                print("%-6s %-14s %s" % ("monitor", stem, outcome))
            for stem, outcome in repair_pass(config, now, loop=False):       # v20.5: halted or not
                print("%-6s %-14s %s" % ("repair", stem, outcome))
        halted = not dry and halt.read(config) is not None    # V20, the halt (H2): no pass, the fresh pass included
        for stem, outcome in desk_pass(config, now) + tracker_pass(config, now) if not (dry or halted) else ():      # v2.0.0
            print("%-6s %-14s %s" % ("notice", stem, outcome))
        if not (dry or halted):           # a desk's start, and the tracker, are waited for
            now, halted = time.time(), halt.read(config) is not None
        if not halted and not dry and gate_is_shut(config, now):     # as the loop: a shut gate runs no pass
            gated(config, now)
            return 0
        if not dry:                       # v21.6: a dry run sends no check, so it is no sign of a watcher that will
            beat(config, now, FRESH_EVERY)
        lines, wait = ([], False) if halted or dry else check_pass(config, now)      # v21.6 (K1)
        for stem, outcome in lines:
            print("%-6s %-14s %s" % ("usage", stem, outcome))
        now = time.time() if lines else now
        if wait:
            status_written(config, now)
            return 0
        if lines and gate_is_shut(config, now):      # what the check read may shut it
            gated(config, now)
            return 0
        done = [] if halted or not dry and settling(config) else fresh().pass_once(
            config, now, dry_run=dry, silent=silent_agents(config, now))
        for stem, outcome in done:
            print("%-6s %-14s %s" % ("fresh", stem, outcome))
        now = time.time() if done else now    # v21.8: a restart waits for its note and for claude
        if dry:
            print("mail and open passes: no dry run, not run")
            return 0
        for name, done in turn(config, now):
            for stem, outcome in done:
                print("%-6s %-14s %s" % (name, stem, outcome))
        problem = status_written(config, now)
        if problem:
            print("watch: " + problem, file=sys.stderr)
        return 0
    last_mail, config, failed = 0.0, None, None

    def say(line, err=False):             # v21.4 (K5): printed, and in the day's file
        print(line, file=sys.stderr if err else sys.stdout, flush=True)
        if config is not None:
            keep_line(config, time.time(), line)

    def said(name, done, every_line=False):
        for stem, outcome in done:
            if every_line or not outcome.startswith("not:"):
                say("%s %s %-14s %s" % (time.strftime("%H:%M"), name, stem, outcome))
    import restarts
    config, alone = the_one_watcher(lambda line: say(line, err=True))
    if alone is None:
        say("watch: another watcher runs: in its own session (tmux session %s), or in a shell of yours; end that one first"
            % restarts.watcher_session(config), err=True)
        return 2
    try:                                  # the review of #41: the idle count starts from this loop's start
        mark_loop_started(config, time.time())
    except Exception as problem:
        say("watch: cannot record the loop's start: %s" % type(problem).__name__, err=True)
    while True:
        try:
            now = time.time()
            config = take_config(now)
            with restarts.worker(config, "turn", wait=60):      # v2.0.0 (part 6): the kit ends no watcher in the middle of a turn
                beat(config, now, FRESH_EVERY)
                said("monitor", monitor_pass(config, now))           # K1 (first-day faults): halted or not
                said("repair", repair_pass(config, now), every_line=True)     # v20.5, v2.0.0: halted or not
                halted = halt.read(config) is not None    # V20, the halt (H2): no pass runs, the fresh pass included
                if not halted:
                    said("notice", desk_pass(config, now) + tracker_pass(config, now))        # v2.0.0: gated or not
                    now, halted = time.time(), halt.read(config) is not None      # a desk's start, and the tracker, are waited for
                wait = False
                if not halted and not gate_is_shut(config, now):         # v21.6 (K1): a hold due to lift is checked first
                    lines, wait = check_pass(config, now)
                    said("usage", lines)
                    if lines:                    # a check takes up to gate.check_wait_seconds: the turn goes on from now
                        now, halted = time.time(), halt.read(config) is not None
                if wait:
                    pass
                elif not halted and gate_is_shut(config, now):
                    shut_letter(config, now)  # V20, the owner's decision on #49 (gate 2): one letter for a five-hour shut
                    offers_back(config, now)
                    if now - last_mail >= every:      # what was merged costs no tokens to push
                        last_mail = now
                        for name, done in pushes(config, now):
                            said(name, done)
                    failed = None
                else:
                    if not halted and not settling(config):
                        done = fresh().pass_once(config, now, silent=silent_agents(config, now))
                        said("fresh", done)
                        now = time.time() if done else now    # v21.8: a restart waits for its note and for claude
                    if now - last_mail >= every:      # halted, turn() runs the halt's own pass alone
                        last_mail = now
                        for name, done in turn(config, now):
                            said(name, done)
                        failed = None         # every pass ran: a failure stands until then
        except Exception as problem:          # a pass that fails is said, and the watcher carries on
            failed = type(problem).__name__
            say("%s watch: a pass failed: %s" % (time.strftime("%H:%M"), type(problem).__name__), err=True)
        problem = status_written(config, time.time(), failed)
        if problem:
            say("%s watch: %s" % (time.strftime("%H:%M"), problem), err=True)
        time.sleep(FRESH_EVERY)
