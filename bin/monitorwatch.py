"""monitorwatch.py -- the first-day faults brief (K1, K6): the monitor's collector, read, started and restarted.
Standard library only. An owner-side tool: the watcher's pass and `factory up`/`factory status`, never an agent.

On the first factory's first afternoon on v20 the collector stopped ticking while its web server went on answering: the
heartbeat in the history database stopped, the loop read no lanes, and the fleet sat idle until the owner restarted the
monitor. No letter reached him. So:

  heartbeat(config)        (beat, pid) from the history database's meta, read-only; (None, None) without one
  monitor_pass(config, now)  the watcher's pass, every turn of its loop, halted or not (it uses no tokens): with the
                           monitor on (monitor.enabled) and the heartbeat older than the loop's own bound
                           (fleetfresh.LANES_STALE_SECONDS), the collector is asked what its threads are doing (SIGUSR1:
                           threads.txt beside its history), then restarted, at most RESTARTS_PER_HOUR times an hour and
                           not again within START_SECONDS of the last (it may still be opening its history); each restart
                           is a line in the watch log. One letter to the owner a stop, from `factory`, when the heartbeat
                           first goes stale past that bound, saying the monitor has stopped and what the watcher did,
                           written past the day's ceiling (one a stop) and sent to watch.alarm_cmd too, as the fleet alarm
                           is. Nothing is restarted or written while the install's window is open.
  restart(config)          the collector's tmux session (monitor.tmux_session) ended and started again
  start(config)            the session started as monitor/tools/factory-monitor.sh starts it: start-collector.sh in a
                           detached session with remain-on-exit, its exit status as the pane's last line. The login line
                           stays on the pane (factory-monitor.sh reads it there); nothing here reads or prints it.
  ask_dump(config, pid)    SIGUSR1 to the collector, only when that process is one (its command line names
                           collector.py), so a reused process id is never signalled. v20.6: twice the collector stopped
                           and the letter named a threads.txt never written: it waits DUMP_WAIT (10) seconds, not 2, for
                           threads.txt or faulthandler's threads-stuck.txt (written by a stuck interpreter too), and
                           says which were written; the letter names only those, or says nothing came
  keep_pane(config)        v20.6: the collector's pane kept beside the history before the restart ends it (its login
                           line left out), and named in the letter

    python3 bin/monitorwatch.py status     up or down, and the heartbeat's age (a line of factory status; none when off)
    python3 bin/monitorwatch.py start      started when its session is not up (factory up; nothing when off)
"""
import contextlib
import fcntl
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

RESTARTS_PER_HOUR = 3      # K1: the watcher restarts a stopped collector at most this often in an hour
START_SECONDS = 120        # K6: how long a started collector has to open its history and beat before it is judged
STATE = os.path.join("watch", "monitor.json")
OWNER_STATE = os.path.join("watch", "monitor-owner-restart.json")   # v21.2: `factory monitor restart`'s time
START_SCRIPT = os.path.join(KIT, "monitor", "tools", "start-collector.sh")
THREADS = "threads.txt"    # the collector's own name for it (collector.THREAD_DUMP)
STUCK = "threads-stuck.txt"   # v20.6: faulthandler's, written even by a stuck interpreter (collector.FAULT_DUMP)
PANE = "collector-pane.txt"   # v20.6: the collector's pane as it was before the restart, its login line left out
DUMP_WAIT = 10             # seconds the watcher waits for a dump before the restart (v20.6: 2 was too short to say)
PANE_LINES = 2000          # v20.6: how much of the pane's scrollback is kept


def bound():
    import fleetfresh
    return fleetfresh.LANES_STALE_SECONDS


def history_path(config):
    import fleetfresh
    return fleetfresh.history_db(config)


def heartbeat(config):
    """(beat, pid) from the history database's meta, read-only: (None, None) with no database; a beat or pid that
    cannot be read is None."""
    path = history_path(config)
    if not path or not os.path.exists(path):
        return None, None
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5)
        try:
            rows = dict(con.execute("SELECT k, v FROM meta WHERE k IN ('beat', 'pid')").fetchall())
        finally:
            con.close()
    except sqlite3.Error:
        return None, None
    try:
        beat = float(rows["beat"]) if "beat" in rows else None
    except (TypeError, ValueError):
        beat = None
    try:
        pid = int(rows["pid"]) if "pid" in rows else None
    except (TypeError, ValueError):
        pid = None
    return beat, pid


def state_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], STATE))


def read_state(config):
    try:
        with open(state_path(config), encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(config, data):
    path = state_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.replace(tmp, path)


def window_open(config, now):
    """Whether the install's window is open now (fleetkit.open_window)."""
    import fleetkit
    found = fleetkit.open_window(config)
    return found is not None and found[3] > now


def at_text(config, t):
    """A time with its offset, as the owner's letters give it: `14:05 -05:00`."""
    import fleetlib
    return fleetlib.letter_date(config, t)[1][11:]


def tm(*args):
    return subprocess.run(["tmux"] + list(args), capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)


def session(config):
    return config.monitor["tmux_session"]


def running(config):
    """Whether the collector's session is up with its pane alive."""
    if not shutil.which("tmux"):
        return False
    try:
        r = tm("list-panes", "-t", "=%s:" % session(config), "-F", "#{pane_dead}")
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.split()[:1] == ["0"]


def start(config):
    """The collector in its session, as factory-monitor.sh starts it. -> None, or what went wrong (one line)."""
    name = session(config)
    command = ['bash', '-c', '"$0" "$@"; s=$?; printf "[collector exit status %s]\\n" "$s"; exit "$s"',
               START_SCRIPT, "--config", config.path]
    try:
        for again in (0.5, 0.5, None):            # tmux's server ends with its last session: one ended just now may take this one along
            r = tm("new-session", "-d", "-s", name, "-x", "200", "-y", "50", "-e", "FACTORY_TOML=%s" % config.path,
                   *command, ";", "set-option", "-w", "-t", "=%s:" % name, "remain-on-exit", "on")
            if r.returncode == 0 or again is None or running(config):
                break
            time.sleep(again)
    except (OSError, subprocess.SubprocessError) as problem:
        return "tmux cannot run (%s)" % type(problem).__name__
    return None if r.returncode == 0 else "tmux new-session failed (exit %d)" % r.returncode


def restart(config):
    """The session ended (a dead pane or a stuck collector alike) and started again. -> None or what went wrong."""
    try:
        tm("kill-session", "-t", "=" + session(config))
    except (OSError, subprocess.SubprocessError) as problem:
        return "tmux cannot run (%s)" % type(problem).__name__
    return start(config)


def owner_path(config):
    """v21.2: the owner's last restart, a file of its own so the watcher's writes of its state never undo it."""
    return config.at_root(os.path.join(config.layout["tools_dir"], OWNER_STATE))


def owner_restarted(config):
    try:
        with open(owner_path(config), encoding="utf-8") as handle:
            return float(json.load(handle)["t"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


LOCK_WAIT = 5      # v21.2 (review 4): seconds the watcher's turn waits for the restart lock before it takes it as the
                   # owner's restart in progress (a stopped `factory monitor restart` never holds the watcher's turn)


@contextlib.contextmanager
def restart_lock(config, wait=None):
    """v21.2 (review 3): the owner's restart and the watcher's, one at a time (flock beside OWNER_STATE), so neither
    kills the other's new session mid-start nor collides with it. `wait` None waits as long as it takes (the owner's);
    else up to `wait` seconds, and yields False when it is still held (the watcher's). A lock that cannot be opened is
    passed by (yields None): the owner's restart then finds its record unwritable too and says so; the watcher's goes
    ahead as before v21.2. -> True when held."""
    try:
        path = owner_path(config) + ".lock"
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        handle = open(path, "a", encoding="utf-8")
    except OSError:
        yield None
        return
    with handle:
        if wait is None:
            fcntl.flock(handle, fcntl.LOCK_EX)
        else:
            tries = max(1, int(wait / 0.1))
            for n in range(tries):
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if n == tries - 1:
                        yield False
                        return
                    time.sleep(0.1)
        try:
            yield True
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def restarted_by(config):
    """Whose restart OWNER_STATE holds: the owner's, or (v2.0.0, part 6) the kit's own worker's, waited for alike."""
    try:
        with open(owner_path(config), encoding="utf-8") as handle:
            return str(json.load(handle).get("by") or "the owner")
    except (OSError, ValueError, AttributeError):
        return "the owner"


def owner_restart(config, now=None, by=None, wait=None):
    """v21.2: `factory monitor restart`, the owner's: its time recorded first (OWNER_STATE), then the session ended and
    started again, under restart_lock. For START_SECONDS after it the watcher's pass neither restarts the collector nor
    writes a letter, whatever the heartbeat says (monitor_pass reads it at its start and again, under the lock, just
    before its own restart); after that it judges it as it judges any, as a new stop. Not counted against
    RESTARTS_PER_HOUR, which bounds the watcher's own. A record that cannot be written is not restarted (the watcher
    would not know to wait for it); a restart that fails takes its record back. by, wait: v2.0.0 (part 6), the kit's
    worker's, which names itself and waits so many seconds at most for another's. -> None or what went wrong."""
    now = time.time() if now is None else now
    path = owner_path(config)
    with restart_lock(config, wait=wait) as held:
        if held is False:
            return "another restart of it is going on"
        try:
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            with open(path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump(dict({"t": now}, **({"by": by} if by else {})), handle)
            os.replace(path + ".tmp", path)
        except OSError as problem:
            return "its record cannot be written at %s (%s), so the watcher would not wait for it" % (
                path, type(problem).__name__)
        problem = restart(config)
        if problem is not None:
            with contextlib.suppress(OSError):
                os.remove(path)
        return problem


OWNER_AHEAD = DUMP_WAIT + 60    # v21.2 (review 3): how far past a pass's start an owner's record is still one made
                                # while it looked; one further ahead (a clock stepped back, a bad record) is ignored


def owner_record(config, now):
    """The owner's restart's time when it can be one (no later than OWNER_AHEAD past `now`); else None."""
    t = owner_restarted(config)
    return t if t is not None and now - t > -OWNER_AHEAD else None


def drop_far_ahead(config, now):
    """v21.2 (review 4): an owner's record further than OWNER_AHEAD past `now` is taken away, so it never comes due
    later as a restart nobody made; (review 5) under the restart lock, and only while it still holds what was read, so
    an owner's restart that replaced it meanwhile stays."""
    t = owner_restarted(config)
    if t is None or now - t > -OWNER_AHEAD:
        return
    with restart_lock(config, wait=LOCK_WAIT) as held:
        if held and owner_restarted(config) == t:
            with contextlib.suppress(OSError):
                os.remove(owner_path(config))


def owner_waits(config, now):
    """The owner's restart, when it is under START_SECONDS old at `now` (or later than it: made while a pass looked):
    its time; else None."""
    t = owner_record(config, now)
    return t if t is not None and now - t < START_SECONDS else None


def ask_dump(config, pid):
    """SIGUSR1 to the collector, which writes what each thread is doing beside its history: threads.txt from its Python
    handler, and (v20.6) threads-stuck.txt from faulthandler's, which a stuck interpreter writes too. Waits up to
    DUMP_WAIT seconds for either. -> the paths written in that time ([] when asked and nothing came, which says its
    interpreter was stuck), or None when pid is no collector's (or none)."""
    if not pid:
        return None
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            words = handle.read().split(b"\0")
    except OSError:
        return None
    if not any(os.path.basename(w) == b"collector.py" for w in words):
        return None
    folder = os.path.dirname(history_path(config))
    files = [os.path.join(folder, THREADS), os.path.join(folder, STUCK)]

    def mark(path):
        try:
            st = os.stat(path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None
    before = [mark(f) for f in files]
    try:
        os.kill(pid, signal.SIGUSR1)
    except OSError:
        return None

    def written():
        return [f for f, b in zip(files, before) if mark(f) is not None and mark(f) != b]
    end = time.monotonic() + DUMP_WAIT
    while time.monotonic() < end:               # threads.txt is the main thread's: a stuck one may never write it
        if len(written()) == len(files):
            break
        time.sleep(0.1)
    if written() and files[0] not in written():  # faulthandler wrote at once: a moment more for the Python handler
        time.sleep(0.5)
    return written()


def keep_pane(config):
    """v20.6: the collector's pane, dead or stuck, kept before the restart ends it: up to PANE_LINES lines of its
    scrollback, every line holding the login token (`login#`) and blank padding left out, written owner-only beside the
    history. -> the path, or None when there is no pane to read."""
    try:
        r = tm("capture-pane", "-p", "-J", "-S", "-%d" % PANE_LINES, "-t", "=%s:" % session(config))
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    lines = [ln.rstrip() for ln in r.stdout.splitlines() if "login#" not in ln]
    while lines and not lines[-1]:
        lines.pop()
    path = os.path.join(os.path.dirname(history_path(config)), PANE)
    try:
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        os.replace(tmp, path)
    except OSError:
        return None
    return path


def tell(config, now, stop, did, dump, pane=None):
    """The stop's one letter, and watch.alarm_cmd with its first line. dump: what ask_dump returned (a path, the paths
    written, [] for asked and nothing written, None for not asked); v20.6: a file is named only when it was written.
    pane: where the pane was kept, or None."""
    import fleetwatch
    beat = stop["beat"]
    line = ("The monitor has stopped: its collector last wrote its heartbeat at %s, %d minutes ago, and the loop reads "
            "no lanes until it beats again, so no idle agent is told its next order and no clear is typed."
            % (at_text(config, beat), (now - beat) // 60))
    body = [line, "", "The watcher %s." % did]
    dumps = [dump] if isinstance(dump, str) else list(dump or [])
    if dumps:
        body.append("What its threads were doing is in %s." % " and ".join(dumps))
    elif dump is not None:
        body.append("Asked what its threads were doing, it wrote nothing in %d seconds: its interpreter was stuck, "
                    "not one thread." % DUMP_WAIT)
    if pane:
        body.append("Its pane as it was before the restart (the login line left out) is in %s." % pane)
    body += ["", "The watcher restarts it at most %d times an hour; this is the one letter for this stop. "
                 "factory-monitor shows its login line again." % RESTARTS_PER_HOUR]
    fleetwatch.write_report(config, config.owner_mailbox, "monitor-stopped", "The monitor has stopped",
                            "\n".join(body), 1, now, ceiling=False, kind="monitor_report")
    cmd = config.watch.get("alarm_cmd")
    if cmd:
        problem = fleetwatch.run_alarm_cmd(cmd, line)
        fleetwatch.record(config, {"kind": "alarm_cmd", "t": now, "ok": problem is None, "error": problem})


def monitor_pass(config, now, restart=None, ask_dump=None, keep_pane=None):
    """K1: the watcher's look at the collector's heartbeat, every turn, halted or not. -> [(who, what)]."""
    import fleetwatch
    restart = restart or globals()["restart"]
    ask_dump = ask_dump or globals()["ask_dump"]
    keep_pane = keep_pane or globals()["keep_pane"]
    if not config.monitor.get("enabled"):
        return []
    beat, pid = heartbeat(config)
    if beat is None:
        return []
    if window_open(config, now):
        return [("monitor", "not: the install's window is open")]
    drop_far_ahead(config, now)
    st = read_state(config)
    stop = st.get("stop")
    owner = owner_waits(config, now) if now - beat > bound() else None
    if owner is not None:                         # v21.2: the owner restarted it; its start is waited for
        return [("monitor", "restarted by %s at %s, waiting up to %d s for its first beat" % (
            restarted_by(config), at_text(config, owner), START_SECONDS))]
    if now - beat <= bound():
        if not stop:
            return []
        fleetwatch.record(config, {"kind": "monitor back", "t": now, "beat": beat, "since": stop.get("beat")})
        st.pop("stop", None)
        write_state(config, st)
        return [("monitor", "beats again (stopped at %s)" % at_text(config, stop.get("beat") or beat))]
    out = []
    own = owner_record(config, now)
    if stop and own is not None and own > (stop.get("at") or 0):
        stop = None                               # v21.2 (review 3): the owner restarted it since; this stop is new
    if not stop:
        stop = st["stop"] = {"beat": beat, "at": now, "told": False}
    hour = [t for t in st.get("restarts") or [] if now - t < 3600]
    last = stop.get("restarted_at")
    dump, pane = None, None
    if last is not None and now - last < START_SECONDS:
        did = "restarted it at %s and waits for its first beat" % at_text(config, last)
        out.append(("monitor", "restarted at %s, waiting up to %d s for its first beat" % (at_text(config, last),
                                                                                         START_SECONDS)))
    elif len(hour) >= RESTARTS_PER_HOUR:
        did = "left it stopped (not restarted: it was restarted %d times in the last hour, the most it does)" % len(hour)
        if not stop.get("refused"):
            fleetwatch.record(config, {"kind": "monitor restart refused", "t": now, "beat": beat, "restarts": hour})
            stop["refused"] = True
        out.append(("monitor", "stopped; not restarted: %d restarts in the last hour" % len(hour)))
    else:
        dump = ask_dump(config, pid)
        pane = keep_pane(config)                  # v20.6: before the restart ends the pane
        with restart_lock(config, wait=LOCK_WAIT) as held:     # v21.2 (review 3): the owner's and this, one at a time
            owner = owner_waits(config, now)      # review 6: read without the lock too: a slow owner's restart
            if held is not False and owner is None:
                problem = restart(config)
        if owner is not None:                     # v21.2: the owner restarted it while this pass waited on the dump
            return [("monitor", "restarted by the owner at %s while this pass looked; left to start" % at_text(
                config, owner))]
        if held is False:                         # v21.2 (reviews 4, 5): a `factory monitor restart` holds the lock
            did = ("left it stopped (not restarted: a `factory monitor restart` has held the restart lock for over "
                   "%d s without finishing; end it, then run it again)" % LOCK_WAIT)    # past its start: told once
            out.append(("monitor", "stopped; not restarted: the owner's restart holds the restart lock"))
        else:
            hour.append(now)
            stop["restarted_at"] = now
            fleetwatch.record(config, {"kind": "monitor restart", "t": now, "beat": beat, "n": len(hour),
                                       "dump": bool(dump), "error": problem})
            did = ("restarted it (%d of %d this hour)" % (len(hour), RESTARTS_PER_HOUR) if problem is None else
                   "tried to restart it and the restart failed: %s" % problem)
            out.append(("monitor", "stopped since %s: %s" % (at_text(config, beat), did)))
    st["restarts"] = hour
    if not stop.get("told"):
        tell(config, now, stop, did, dump, pane)
        stop["told"] = True
    write_state(config, st)
    return out


def front_door_line(config):
    """v21.1 (K3): `factory status`'s line for the front door: on, with how many users, or off and why. Never the
    secret."""
    sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
    import front_door
    mon = config.monitor
    door = front_door.FrontDoor(config.at_root(mon["front_door_secret_file"]), mon["front_door_users"],
                                mon["front_door_user_header"], mon["front_door_secret_header"])
    st = door.status()
    n = len(door.users)
    what = ("on, %d user%s listed" % (n, "" if n == 1 else "s")) if st["on"] else st["why"]
    return "%-14s %-10s %-22s %s" % ("front door", "on" if st["on"] else "off", "-", what)


def main(argv):
    sys.path.insert(0, BIN)
    import fleetlib
    config = fleetlib.config()
    what = argv[0] if argv else "status"
    if what == "status":
        if not config.monitor.get("enabled"):
            return 0          # K6: a monitor turned off is not named
        beat, _ = heartbeat(config)
        age = "no heartbeat" if beat is None else "heartbeat %d s ago" % max(0, time.time() - beat)
        # factory status's own columns: name, state, env, what
        print("%-14s %-10s %-22s %s" % ("monitor", "up" if running(config) else "down", "-",
                                        "%s, %s" % (session(config), age)))
        print(front_door_line(config))      # v21.1 (K3)
        return 0
    if what == "start":
        if not config.monitor.get("enabled"):
            return 0
        if running(config):
            print("=  monitor already up (%s)" % session(config))
            return 0
        problem = restart(config)
        if problem:
            print("!! monitor not started: %s" % problem, file=sys.stderr)
            return 1
        print("+  monitor started (%s); factory monitor shows its login line" % session(config))
        return 0
    print("usage: monitorwatch.py status|start", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
