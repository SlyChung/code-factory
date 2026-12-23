#!/usr/bin/env python3
"""usagecheck.py -- v21.6: one small session asked for a fresh usage reading before a hold lifts. Standard library only.

A hold lifts on the clock: the pace's line rises past the stored reading, or the week's reset time passes. While the
factory is held no agent runs, so that reading is as old as the hold, and the owner's own sessions may have spent since.
Before v21.6 the lift told full agents to go on, and the first response showed the truth. Now the watcher asks one
session with next to no context first.

  the session   <session_prefix>usage-check, in <meter's folder>/check. `factory up` starts it, `factory down` ends it.
                No tools, no connectors, no settings of the owner's or a project's (so no CLAUDE.md), a one-line system
                prompt, gate.check_model. The machine's managed hooks (the write fence) apply to it as to every session.
                Its name holds a hyphen, so it can never be an agent's stem: no mailbox, list, place or lane is its.
  before_lift   the watcher's, at the top of each turn of its loop: is a hold due to lift on the clock with an old
                reading? Then one check, waited for up to gate.check_wait_seconds
  waits         fleetwatch.pace_now's: a lift that is due stays a hold until the check is done, for every reader (an
                agent's pick too), but only while the watcher runs: with it down, the clock lifts the hold as before
  usage_body    `factory usage check`, the owner's: one check now, held or not

A check nobody answers never holds the factory: it is recorded, named on Health, and the clock decides.

Files, in <meter's folder>/check: settings.json (the session's), started.json (`factory up` made it), last.json (its
status line's, hooks/usage_gate/check_statusline.py), state.json (the last check and an unanswered one), checks.jsonl
(one line a check: the record, and the monitor's source for the ledger), lock.

    python3 bin/usagecheck.py start | stop | status      (factory-up's)
"""
import contextlib
import errno
import fcntl
import json
import os
import shlex
import shutil
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
NAME = "usage-check"                 # never an agent's stem: a stem holds no hyphen (naming.stem_pattern)
LINE = "usage check"
SYSTEM = "Reply with the single word ok."
CLEAR_SECONDS = 10                   # how long a /clear is given to show a new session
SLACK = 2.0                          # seconds a response may be dated before the check that it answers
HANGING = 60.0                       # past gate.check_wait_seconds, its clears included: a check that never ended
BEAT_SECONDS = 30.0                  # the watcher's sign of life is renewed this often while a check waits
RECORDS = 500                        # the lines checks.jsonl keeps
WATCHER_SECONDS = 600                # a watcher with no turn in this long is down: nothing would send the check
RESET_WAIT = 600                     # a week's reset waits no longer than this after an earlier check for its own
MARK = "watch/usage-check.json"       # beside the watcher's beat: the last check that failed {t, reset}
USAGE = "usage: factory usage check"


def lib():
    import fleetlib
    return fleetlib


def gate_module():
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    return usage_gate


def folder(config, *name):
    return os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "check", *name)


def session(config):
    return config.launcher["session_prefix"] + NAME


def read_json(path):
    try:
        with open(path, encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def write_json(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(data, h)
    os.replace(path + ".tmp", path)


def state(config):
    return read_json(folder(config, "state.json"))


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def started(config):
    return bool(config.gate["usage_check"]) and os.path.isfile(folder(config, "started.json"))


# ---------------------------------------------------------------- the session

def settings_doc(config):
    """The session's own settings: the meter's status line, and nothing it could use a tool for."""
    line = " ".join(shlex.quote(a) for a in (config.ops["system_python"],
                                             os.path.join(KIT, "hooks", "usage_gate", "check_statusline.py"),
                                             "--config", config.path))
    return {"statusLine": {"type": "command", "command": line, "refreshInterval": 60}, "permissions": {"deny": ["*"]}}


def command(config, claude):
    """The CLI's flags for the smallest session that still signs in to the plan (code.claude.com/docs/en/cli-reference;
    --bare is smaller and reads no plan sign-in)."""
    return [claude, "-n", session(config), "--model", config.gate["check_model"], "--effort", "low",
            "--permission-mode", "dontAsk", "--settings", folder(config, "settings.json"), "--setting-sources", "",
            "--strict-mcp-config", "--tools", "", "--system-prompt", SYSTEM]


def shell():
    """The shell tmux opens for an agent, a login one: the sign-in and the proxy the owner's own files set are there."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        got = subprocess.run(["tmux", "show-options", "-gv", "default-shell"], capture_output=True, text=True, timeout=10)
        if got.returncode == 0 and os.path.isabs(got.stdout.strip()):
            return got.stdout.strip()
    return os.environ.get("SHELL") or "/bin/sh"


def start(config, say=print):
    """`factory up`'s. A check session that cannot start stops nothing: lifts go by the clock, as before v21.6."""
    if not config.gate["usage_check"]:
        stop(config, say)
        forget(config)
        return 0
    import typist
    if typist.running(session(config)):
        if read_json(folder(config, "started.json")).get("model") == config.gate["check_model"]:
            say("=  usage check already up")
            return 0
        stop(config, say)                         # another model is asked now: a new session
    with contextlib.suppress(OSError):            # left by a run that no `factory down` ended: up only once it is
        os.unlink(folder(config, "started.json"))
    claude = shutil.which("claude")
    if claude is None:
        say("!! usage check: claude is not on this PATH; not started, so a hold lifts by the clock")
        return 0
    write_json(folder(config, "settings.json"), settings_doc(config))
    line = "export FACTORY_TOML=%s %s=%s PATH=%s && exec %s" % (
        shlex.quote(config.path), config.launcher["agent_env_var"], NAME, shlex.quote(os.environ.get("PATH", "")),
        " ".join(shlex.quote(a) for a in command(config, claude)))
    try:                                          # several words: tmux runs them as they are, whatever the shell reads
        got = subprocess.run(["tmux", "new-session", "-d", "-s", session(config), "-c", folder(config),
                              shell(), "-l", "-i", "-c", line], capture_output=True, timeout=20).returncode
    except (OSError, subprocess.SubprocessError):
        got = 1
    if got:
        say("!! usage check: tmux new-session failed; a hold lifts by the clock")
        return 0
    write_json(folder(config, "started.json"), {"t": time.time(), "model": config.gate["check_model"]})
    keep = state(config)
    keep.pop("dirty", None)                       # a new session: nothing to clear
    write_json(folder(config, "state.json"), keep)
    say("+  usage check started (%s)" % session(config))
    return 0


def stop(config, say=print):
    import typist
    with contextlib.suppress(OSError):
        os.unlink(folder(config, "started.json"))
    if typist.running(session(config)):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(["tmux", "kill-session", "-t", "=" + session(config)], capture_output=True, timeout=20)
        say("x  usage check stopped (%s)" % session(config))
    return 0


def status(config, say=print):
    """Its line in `factory status`, beside the agents and never one of them."""
    if config.gate["usage_check"]:
        import typist
        say("%-14s %-10s %-22s %s" % (NAME, "up" if typist.running(session(config)) else "down", "-", session(config)))
    return 0


# ---------------------------------------------------------------- when

def spacing(config):
    return config.gate["check_minutes"] * 60.0


def response_time(week):
    """When the reading's session got it from Claude (v21.3's responded_at; without one, when it was written)."""
    return week.get("responded_at") or week["observed_at"]


def settled(config, now, st, within=None):
    """A check ended, or failed, within gate.check_minutes: the clock may lift the hold with no other. Counted from its
    end, so one waited for as long as the spacing still lets the hold lift; one cut off (no end) counts as none.
    within: another span in place of the spacing."""
    within = spacing(config) if within is None else within
    return any(t is not None and 0 <= now - t < within for t in (number(st.get("done")), number(mark(config).get("t"))))


def mark(config):
    return read_json(config.at_root(os.path.join(config.layout["tools_dir"], MARK)))


def failed(config, now, problem):
    """A check that raised: every reader lets the lift go, none is sent within the spacing, and Health says so. Kept
    beside the watcher's beat too: where the check's own folder cannot be written, no hold may wait on it."""
    week = stored_week(config, now)
    reset = week["resets_at"] if week and now >= week["resets_at"] else None
    path = config.at_root(os.path.join(config.layout["tools_dir"], MARK))
    with contextlib.suppress(OSError):
        with open(path + ".tmp", "w", encoding="utf-8") as h:
            json.dump({"t": now, "reset": reset}, h)
        os.replace(path + ".tmp", path)
    with contextlib.suppress(Exception):
        st = state(config)
        st.update(sent=now, done=now)
        st.setdefault("unanswered", {"since": now})["why"] = "it failed: %s" % type(problem).__name__
        if reset is not None:
            st["reset"] = reset
        write_json(folder(config, "state.json"), st)


def forget(config):
    """The check is off: Health has nothing left to wait for."""
    keep = state(config)
    if keep.pop("unanswered", None):
        write_json(folder(config, "state.json"), keep)


def due(config, now, saved=None):
    """-> "lift" (the line has passed the stored reading), "reset" (the week it held for has ended), "soon" (that, and a
    check made before it is under RESET_WAIT old: the hold stays until the next may be sent) or None: whether a hold
    would lift now on the clock alone, its reading old and no check settled."""
    if not started(config):
        return None
    import fleetwatch
    ug = gate_module()
    g = config.gate
    info = ug.state(config.at_root(g["meter_file"]), g["threshold"], now)
    week = info["limits"].get(ug.WEEK)
    if info["state"] != "ok" or week is None:       # shut by another limit, or unreadable: nothing lifts now
        return None
    saved = fleetwatch._pace_record(config) if saved is None else saved
    st = state(config)
    holding = bool(saved.get("holding")) and ug.same_window(saved.get("resets_at"), week["resets_at"]) \
        and g["pace"] and not saved.get("anchor_wanted")
    if now >= week["resets_at"]:
        if any(ug.same_window(r, week["resets_at"]) for r in (st.get("reset"), mark(config).get("reset"))):
            return None                              # this one was asked about, whatever came of it
        shut = week["used_percentage"] >= ug.read_threshold(g["threshold"])
        if not (holding or shut):
            return None
        return "soon" if settled(config, now, st, min(spacing(config), RESET_WAIT)) else "reset"
    came = week.get("responded_at")              # without one, only the time it was drawn is known: it may be hours old
    if not holding or settled(config, now, st) or (came is not None and now - came < spacing(config)):
        return None
    got = ug.pace(info, g, now, holding=True, anchor=saved.get("anchor"))
    return "lift" if got["line"] is not None and not got["holding"] else None


def waits(config, now, saved):
    """pace_now's: whether a hold the clock would lift stays until the watcher's check. False with the watcher down."""
    import fleetwatch
    beat = number(read_json(fleetwatch.log_path(config, fleetwatch.LAST_PASS)).get("t"))
    if beat is None or abs(now - beat) > WATCHER_SECONDS:
        return False
    return due(config, now, saved) is not None


# ---------------------------------------------------------------- one check

def lock(handle, how):
    """-> whether it is held now. A folder that takes no locks (some network mounts) is used without one, as the meter
    beside it is (hooks/usage_gate/readings.py, hold)."""
    try:
        fcntl.flock(handle, how)
    except OSError as problem:
        return problem.errno not in (errno.EAGAIN, errno.EACCES)
    return True


@contextlib.contextmanager
def only_one(config):
    """-> True when this is the one check running."""
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    with open(folder(config, "lock"), "a", encoding="utf-8") as h:
        if not lock(h, fcntl.LOCK_EX | fcntl.LOCK_NB):
            yield False
            return
        os.utime(h.fileno())                      # when this check began
        yield True


def left_hanging(config):
    """Whether the check under way began longer ago than any takes: its process is stopped or stuck."""
    try:
        began = os.stat(folder(config, "lock")).st_mtime
    except OSError:
        return False
    return time.time() - began > config.gate["check_wait_seconds"] + HANGING


def fresh_answer(config, before):
    """The check session's status line, once it holds a response later than `before`, with the week's figure in it."""
    last = read_json(folder(config, "last.json"))
    if not last.get("api_ms") or last.get("tokens") is None or number(last.get("used")) is None:
        return None
    same = last.get("session") == before.get("session")
    return last if not same or last["api_ms"] > (before.get("api_ms") or 0) else None


def later_response(config, sent):
    """The stored week's reading when its response is later than the check was sent, whoever brought it: a response is
    dated by its request, as near as the status line tells (hooks/usage_gate/readings.py), hence SLACK."""
    week = stored_week(config, sent)
    return week if week and (week.get("responded_at") or 0) > sent - SLACK else None


def type_line(config, text):
    """-> (whether it went in, why not). Read back by the kit's one sender; a line of its own left there is finished."""
    import halt
    import typist
    refused = halt.door(config)
    if refused:
        return False, refused
    s = typist.settings(config)
    name = session(config)
    # a check's line left in this box is emptied before a /clear; left before a check, it gets its Enter
    outcome, detail = typist.line("tmux", name + ":", name, text, s["pause"], s["tries"], pending=typist.digest(LINE),
                                  enter_left=text == LINE)
    # typed, and no box drawn since: a turn beginning, or its Enter not sent yet (finish); never typed twice
    went = outcome == typist.SUBMITTED or (
        outcome == typist.UNREAD and detail in ("", typist.OUT_OF_SIGHT, typist.LEFT_HELD))
    return went, detail or outcome


def finish(config, text):
    """A line typed whose box went out of sight before its Enter: once the box shows it still there, the Enter."""
    import typist
    if typist.holds(typist.box(typist.capture("tmux", session(config) + ":")), text):
        type_line(config, text)


def clear(config, pause):
    """The session's context emptied. -> whether a new session was seen."""
    before = read_json(folder(config, "last.json")).get("session")
    went, _ = type_line(config, "/clear")
    end = time.monotonic() + CLEAR_SECONDS
    while went and time.monotonic() < end:
        last = read_json(folder(config, "last.json"))
        if last.get("session") != before and last.get("tokens") is None:
            return True
        finish(config, "/clear")
        time.sleep(pause)
    return False


def ask(config, now, st, kind, pause, alive=None):
    """The line typed and its answer waited for. -> (outcome, why, answer). outcome: answered, unanswered, halted.
    alive(now): called every BEAT_SECONDS of the wait."""
    import halt
    import typist
    start = beaten = time.monotonic()
    end = start + config.gate["check_wait_seconds"]
    why, asked, before = "its session is not up", False, None
    while True:
        if alive is not None and time.monotonic() - beaten >= BEAT_SECONDS:
            beaten = time.monotonic()
            alive(now + beaten - start)
        if halt.read(config) is not None:
            return "halted", halt.words(config), None
        if not typist.running(session(config)):
            return "unanswered", "its session is not up", None
        if not asked:
            if st.get("dirty") and clear(config, pause):
                st.pop("dirty")
            before = read_json(folder(config, "last.json"))
            if st.get("dirty"):
                why = "its context could not be cleared"
            else:
                asked, why = type_line(config, LINE)
                if asked:
                    st["dirty"] = True
                    write_json(folder(config, "state.json"), st)      # there whatever becomes of this process
                    why = "no response came"
        got = fresh_answer(config, before) if asked else None
        week = later_response(config, now)
        if got and week:                          # the meter holds it too: what is decided is decided on the meter
            return "answered", None, got
        over = time.monotonic() >= end
        if week and week.get("agent") != NAME and kind != "owner" and (over or not asked):
            # an agent's own response: it decides a lift; a check already typed is still waited for, its tokens spent
            return "answered", None, {"used": week["used_percentage"], "resets_at": week["resets_at"], "tokens": None}
        if over:
            if why == typist.NO_BOX:
                why += " (a question may be up: tmux attach -t %s)" % session(config)
            return "unanswered", why, None
        if asked:
            finish(config, LINE)
        time.sleep(pause)


def check(config, now, kind, pause=1.0, alive=None):
    """One check, its state and its record line. kind: lift, reset or owner. -> {outcome, why, used, resets_at, tokens,
    ...}, or None when another check runs already."""
    with only_one(config) as mine:
        if not mine:
            return None
        path = folder(config, "state.json")
        st = state(config)
        held_for = (gate_module().state(config.at_root(config.gate["meter_file"]), config.gate["threshold"], now)
                    .get("resets_at"))            # the week asked about, before the answer brings the next one
        sent_before = {k: st.get(k) for k in ("sent", "done")}
        st.update(sent=now, done=None)
        write_json(path, st)
        clock = time.monotonic()
        try:
            outcome, why, got = ask(config, now, st, kind, pause, alive)
        except BaseException:                     # the owner's Ctrl-C too: no check was made, and its line may be there
            st.update(sent_before)
            write_json(path, st)
            raise
        took = time.monotonic() - clock
        got = got or {}
        if outcome == "halted":                   # a halt cut it short: the next lift is checked
            st.update(sent_before)
        else:
            st["done"] = now + took
            if held_for is not None and now >= held_for:      # whoever asked: the new week has been asked about
                same = gate_module().same_window
                late = outcome == "answered" and same(got.get("resets_at"), held_for)
                if late and not same(st.get("again"), held_for):
                    st["again"] = held_for        # the service's week had not turned yet: asked once more, never held on
                else:
                    st["reset"] = held_for
        if outcome == "answered" and got.get("tokens") is not None:      # its own answer, not an agent's response
            st.pop("unanswered", None)
        elif outcome == "unanswered":
            st.setdefault("unanswered", {"since": now})["why"] = why
        write_json(path, st)                      # before the clear: what came stands, whatever stops it
        try:
            if st.get("dirty") and outcome == "answered" and got.get("tokens") is not None and clear(config, pause):
                st.pop("dirty")
                write_json(path, st)
        except KeyboardInterrupt:                 # the owner's own command still says what it read; the next one clears
            if kind != "owner":
                raise
        return {"t": now, "kind": kind, "outcome": outcome, "why": why,
                "took": took, "used": got.get("used"), "resets_at": got.get("resets_at"),
                "model": got.get("model"), "tokens": got.get("tokens")}


def record(config, entry):
    """One line a check, the last RECORDS kept, whole or as it was."""
    import localtime
    path = folder(config, "checks.jsonl")
    entry = localtime.beside(dict(entry, took=round(entry["took"], 1)), timezone=config.timezone)
    with open(folder(config, "records.lock"), "a", encoding="utf-8") as turn:     # the watcher's and the owner's at once
        lock(turn, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8", errors="replace") as h:
                lines = h.read().splitlines()[-(RECORDS - 1):]
        except OSError:
            lines = []
        with open(path + ".tmp", "w", encoding="utf-8") as h:
            h.write("\n".join(lines + [json.dumps(entry, sort_keys=True)]) + "\n")
        os.replace(path + ".tmp", path)


def records(config):
    """The checks on record, oldest first."""
    out = []
    try:
        with open(folder(config, "checks.jsonl"), encoding="utf-8", errors="replace") as h:
            for line in h:
                with contextlib.suppress(ValueError):
                    out.append(json.loads(line))
    except OSError:
        pass
    return [e for e in out if isinstance(e, dict)]


def quiet(config, now, kind):
    """Whether this turn runs no pass: a shut gate ran none before its reset, and runs none until it is asked about."""
    return (kind == "soon" and stored_week(config, now)["used_percentage"]
            >= gate_module().read_threshold(config.gate["threshold"]))


def before_lift(config, now, pause=1.0):
    """The watcher's, before its passes. -> (lines, wait): wait True when this turn runs no pass (another check is
    under way, or the factory was halted during this one)."""
    kind = due(config, now)
    if kind in (None, "soon"):
        if not config.gate["usage_check"]:        # turned off in the file, taken up with no restart
            forget(config)
        return [], quiet(config, now, kind)
    import fleetwatch
    entry = check(config, now, kind, pause, lambda t: fleetwatch.beat(config, t, fleetwatch.FRESH_EVERY))
    if entry is None:
        if left_hanging(config):                  # as any check that fails (fleetwatch.check_pass): the clock decides
            raise TimeoutError("another usage check has not ended")
        return [("*", "not: another usage check is under way")], True
    after = now + entry["took"]
    if entry["outcome"] == "halted":
        record(config, dict(entry, held=True))
        return [("*", "the usage check stopped: the factory was halted")], True
    got = fleetwatch.pace_now(config, after)
    held = got["holding"] or fleetwatch.gate_is_shut(config, after)
    record(config, dict(entry, held=held, resumes_at=got["resumes_at"]))
    if entry["outcome"] == "unanswered":
        said = "the usage check got no answer (%s): %s" % (
            entry["why"], "the hold stays" if held else "the hold lifts on the stored reading")
    else:
        said = "the usage check read %s%%: %s" % (fleetwatch._pct(entry["used"]),
                                                  "the hold stays" if held else "the hold lifts")
    if got["holding"] and (got["resumes_at"] or 0) > after:
        said += ", picking resumes at %s" % fleetwatch.pace_parts(config, got, after)[1]
    return [("*", said)], quiet(config, after, due(config, after))


# ---------------------------------------------------------------- shown

def ago(seconds):
    seconds = max(0, int(seconds))
    if seconds < 90:
        return "%d s ago" % seconds
    if seconds < 5400:
        return "%d min ago" % round(seconds / 60)
    return "%d h ago" % round(seconds / 3600)


def brought_by(week):
    """Who brought a stored reading, as the owner reads it; a meter from before v21.3 names nobody: an agent's turn."""
    return "a check" if week.get("agent") == NAME else "an agent's turn"


def read_words(config, now):
    """The stored week's reading as `read 14:02 (3 min ago) by a check`; `read before 14:02` for one drawn then by a
    session whose response was never seen (v21.3's unproven). None without one."""
    week = stored_week(config, now)
    if week is None or now >= week["resets_at"]:
        return None
    at = response_time(week)
    day, stamp = lib().letter_date(config, at)
    today = lib().letter_date(config, now)[0]
    return "read %s%s (%s) by %s" % ("before " if week.get("unproven") else "", stamp[11:16] if day == today else stamp[:16], ago(now - at), brought_by(week))


def stored_week(config, now):
    ug = gate_module()
    return ug.state(config.at_root(config.gate["meter_file"]), config.gate["threshold"], now)["limits"].get(ug.WEEK)


def week_line(config, now=None):
    """The week's usage in one line for `factory status`, with when it was read and what brought it; None without one."""
    now = time.time() if now is None else now
    week = stored_week(config, now)
    if week is None:
        return None
    if now >= week["resets_at"]:
        return "the week: reset, no reading since"
    import fleetwatch
    return "the week: %s%% used, %s" % (fleetwatch._pct(week["used_percentage"]), read_words(config, now))


def usage_body(argv, ctx):
    """`factory usage check`: refused (2) in a halt, failed (1) when no reading came."""
    import halt
    config = lib().config()
    if list(argv) != ["check"]:
        lib().refuse(USAGE)
    refused = halt.door(config)
    if refused:
        lib().refuse(refused)
    if not started(config):
        raise lib().Failed("the check session was never started here: `factory up` starts it (gate.usage_check)")
    entry = check(config, time.time(), "owner")
    if entry is None:
        lib().refuse("another usage check is under way")
    record(config, entry)
    if entry["outcome"] == "halted":
        lib().refuse("the factory was halted during the check")
    if entry["outcome"] != "answered":
        raise lib().Failed("no reading came: %s" % entry["why"])
    print(week_line(config))
    if entry["tokens"]:
        print("the check: %d tokens read, %d written (%s)" % (
            sum(entry["tokens"][k] for k in ("input", "cache_read", "cache_write")), entry["tokens"]["output"],
            entry["model"]))


def main(argv):
    does = {"start": start, "stop": stop, "status": status}
    if len(argv) != 1 or argv[0] not in does:
        print("usage: usagecheck.py start|stop|status", file=sys.stderr)
        return 2
    return does[argv[0]](lib().config())


if __name__ == "__main__":
    sys.path.insert(0, BIN)
    sys.exit(main(sys.argv[1:]))
