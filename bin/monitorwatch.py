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
                           collector.py), so a reused process id is never signalled

    python3 bin/monitorwatch.py status     up or down, and the heartbeat's age (a line of factory status; none when off)
    python3 bin/monitorwatch.py start      started when its session is not up (factory up; nothing when off)
"""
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
START_SCRIPT = os.path.join(KIT, "monitor", "tools", "start-collector.sh")
THREADS = "threads.txt"    # the collector's own name for it (collector.THREAD_DUMP)
DUMP_WAIT = 2              # seconds the watcher waits for it before the restart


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
        r = tm("new-session", "-d", "-s", name, "-x", "200", "-y", "50", "-e", "FACTORY_TOML=%s" % config.path,
               *command, ";", "set-option", "-w", "-t", "=%s:" % name, "remain-on-exit", "on")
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


def ask_dump(config, pid):
    """SIGUSR1 to the collector, which writes what each thread is doing beside its history. -> that file's path, or None
    when pid is no collector's (or none)."""
    if not pid:
        return None
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            words = handle.read().split(b"\0")
    except OSError:
        return None
    if not any(os.path.basename(w) == b"collector.py" for w in words):
        return None
    where = os.path.join(os.path.dirname(history_path(config)), THREADS)
    before = os.path.getmtime(where) if os.path.exists(where) else None
    try:
        os.kill(pid, signal.SIGUSR1)
    except OSError:
        return None
    for _ in range(DUMP_WAIT * 10):             # written by the collector's main thread: a stuck one may never write it
        if os.path.exists(where) and os.path.getmtime(where) != before:
            break
        time.sleep(0.1)
    return where


def tell(config, now, stop, did, dump):
    """The stop's one letter, and watch.alarm_cmd with its first line."""
    import fleetwatch
    beat = stop["beat"]
    line = ("The monitor has stopped: its collector last wrote its heartbeat at %s, %d minutes ago, and the loop reads "
            "no lanes until it beats again, so no idle agent is told its next order and no clear is typed."
            % (at_text(config, beat), (now - beat) // 60))
    body = [line, "", "The watcher %s." % did]
    if dump:
        body.append("What its threads were doing is in %s." % dump)
    body += ["", "The watcher restarts it at most %d times an hour; this is the one letter for this stop. "
                 "factory-monitor shows its login line again." % RESTARTS_PER_HOUR]
    fleetwatch.write_report(config, config.owner_mailbox, "monitor-stopped", "The monitor has stopped",
                            "\n".join(body), 1, now, ceiling=False, kind="monitor_report")
    cmd = config.watch.get("alarm_cmd")
    if cmd:
        problem = fleetwatch.run_alarm_cmd(cmd, line)
        fleetwatch.record(config, {"kind": "alarm_cmd", "t": now, "ok": problem is None, "error": problem})


def monitor_pass(config, now, restart=None, ask_dump=None):
    """K1: the watcher's look at the collector's heartbeat, every turn, halted or not. -> [(who, what)]."""
    import fleetwatch
    restart = restart or globals()["restart"]
    ask_dump = ask_dump or globals()["ask_dump"]
    if not config.monitor.get("enabled"):
        return []
    beat, pid = heartbeat(config)
    if beat is None:
        return []
    if window_open(config, now):
        return [("monitor", "not: the install's window is open")]
    st = read_state(config)
    stop = st.get("stop")
    if now - beat <= bound():
        if not stop:
            return []
        fleetwatch.record(config, {"kind": "monitor back", "t": now, "beat": beat, "since": stop.get("beat")})
        st.pop("stop", None)
        write_state(config, st)
        return [("monitor", "beats again (stopped at %s)" % at_text(config, stop.get("beat") or beat))]
    out = []
    if not stop:
        stop = st["stop"] = {"beat": beat, "at": now, "told": False}
    hour = [t for t in st.get("restarts") or [] if now - t < 3600]
    last = stop.get("restarted_at")
    dump = None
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
        problem = restart(config)
        hour.append(now)
        stop["restarted_at"] = now
        fleetwatch.record(config, {"kind": "monitor restart", "t": now, "beat": beat, "n": len(hour),
                                   "dump": bool(dump), "error": problem})
        did = ("restarted it (%d of %d this hour)" % (len(hour), RESTARTS_PER_HOUR) if problem is None else
               "tried to restart it and the restart failed: %s" % problem)
        out.append(("monitor", "stopped since %s: %s" % (at_text(config, beat), did)))
    st["restarts"] = hour
    if not stop.get("told"):
        tell(config, now, stop, did, dump)
        stop["told"] = True
    write_state(config, st)
    return out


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
