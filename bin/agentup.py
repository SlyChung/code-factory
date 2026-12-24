#!/usr/bin/env python3
"""agentup.py: whether Claude Code itself runs in an agent's tmux session. Standard library only.

v21.8 (K2). `factory up` starts the CLI from the session's shell, and the shell outlives it, so a session tmux lists may
hold nothing but bash: a launch that failed, or a CLI that ended. Until v21.8 the kit took such a session as up, waited
on it and typed into it. Here each session's panes are read (`tmux list-panes`) and the processes under them:

    claude    a Claude Code process runs in it (fleetlib's own test of one)
    stopped   one is there, stopped (Ctrl-Z): its conversation goes on once the owner brings it back. The agent is up, so
              nothing takes its session as gone; nothing is typed there, and `factory status` says shell(!)
    idle      none, and each pane is a shell with nothing under it: no job, stopped or in the background
    other     none, and something else is there (an editor, a build, an environment being activated)

A session whose panes or processes cannot be read has no state here, and counts as up, as before v21.8.

    python3 bin/agentup.py                   (factory-up's: SESSION<TAB>STATE, a line each; exit 1: no answer from tmux)
    python3 bin/agentup.py lock FD SECONDS   (factory-up's: a lock on its own open file, waited for that long at most)
"""
import os
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
CLAUDE = "claude"
IDLE = "idle"
OTHER = "other"
STOPPED = "stopped"
SHELLS = ("bash", "sh", "zsh", "fish", "dash", "ksh", "tcsh", "csh")
KEPT = 1.0                           # seconds one reading stands for (`without`)
_LAST = {}


def panes(tmux="tmux"):
    """-> {session: [the process of each of its panes]}, or None when tmux did not answer."""
    try:
        r = subprocess.run([tmux, "list-panes", "-a", "-F", "#{pane_pid} #{session_name}"], capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out = {}
    for line in r.stdout.splitlines():
        pid, _, name = line.partition(" ")        # a space: tmux writes a tab as `_` where the locale is not UTF-8
        if name and pid.isdigit():
            out.setdefault(name, []).append(int(pid))
    return out


def _from_proc(proc):
    """-> {pid: (parent, its name, whether it is stopped)}, or {} with no /proc."""
    out = {}
    try:
        pids = [e for e in os.listdir(proc) if e.isdigit()]
    except OSError:
        return out
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, "stat"), encoding="utf-8", errors="replace") as h:
                text = h.read()
            rest = text[text.rindex(")") + 2:].split()
            out[int(pid)] = (int(rest[1]), text[text.index("(") + 1:text.rindex(")")], rest[0] in "Tt")
        except (OSError, ValueError, IndexError):
            continue                              # it ended as it was read
    return out


def _from_ps(ps):
    """The same from `ps` (macOS), each with the first two words of its command line in place of its name."""
    try:
        r = subprocess.run([ps, "-A", "-o", "pid=,ppid=,stat=,args="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in r.stdout.splitlines():
        words = line.split(None, 3)
        try:
            out[int(words[0])] = (int(words[1]), words[3].split()[:2], words[2][:1] in "Tt")
        except (ValueError, IndexError):
            continue
    return out


def _claude(pid, name, proc):
    import fleetlib
    if isinstance(name, list):                    # from ps: its command line's first words
        return fleetlib._is_claude("", name)
    entry = fleetlib._proc_entry(pid, proc)
    return fleetlib._is_claude(name, entry[2] if entry else [])


def _shell(name):
    word = (name[0] if name else "") if isinstance(name, list) else name
    return os.path.basename(word).lstrip("-") in SHELLS


def states(tmux="tmux", proc="/proc", ps="ps", found=None):
    """-> {session: CLAUDE, STOPPED, IDLE or OTHER}; a session that cannot be read is not in it. found: panes' answer."""
    found = panes(tmux) if found is None else found
    if not found:
        return {}
    table = _from_proc(proc) or _from_ps(ps)
    under = {}
    for pid, row in table.items():
        under.setdefault(row[0], []).append(pid)
    out = {}
    for session, pids in found.items():
        if any(p not in table for p in pids):
            continue
        todo, seen, runs, stopped = list(pids), set(), False, False
        while todo and not runs:
            pid = todo.pop()
            if pid in seen:
                continue
            seen.add(pid)
            claude = _claude(pid, table[pid][1], proc)
            if claude and table[pid][2]:
                stopped = True
                continue
            runs = claude
            todo += under.get(pid, ())
        if runs:
            out[session] = CLAUDE
        elif stopped:
            out[session] = STOPPED
        else:
            out[session] = IDLE if all(_shell(table[p][1]) and not under.get(p) for p in pids) else OTHER
    return out


def without(sessions, stopped=False, **how):
    """Those of sessions (names tmux lists) that hold no Claude Code process, or with stopped none that runs. One pass asks this many times over, so a
    reading that found claude in all of them, or that could read none, stands for KEPT seconds; one that did not is
    never kept, so a session just started is seen at once."""
    if not sessions:
        return set()
    key = (os.environ.get("PATH"), os.environ.get("TMUX_TMPDIR"), os.environ.get("TMUX"), tuple(sorted(how.items())))
    if _LAST.get("key") == key and time.monotonic() - _LAST["at"] < KEPT and (
            not _LAST["states"] or all(_LAST["states"].get(s) == CLAUDE for s in sessions)):
        return set()
    found = states(**how)
    _LAST.update(key=key, at=time.monotonic(), states=found)
    up = (CLAUDE,) if stopped else (CLAUDE, STOPPED)
    return {s for s, state in found.items() if s in sessions and state not in up}


def lock(fd, seconds):
    """A lock on the file the caller holds open as fd, which keeps it when this process ends. -> whether it was got."""
    import fcntl
    end = time.monotonic() + seconds
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() >= end:
                return False
            time.sleep(0.2)


def main(argv):
    if argv[:1] == ["lock"] and len(argv) == 3:
        return 0 if lock(int(argv[1]), float(argv[2])) else 1
    if argv:
        print("usage: agentup.py [lock FD SECONDS]", file=sys.stderr)
        return 2
    found = panes()
    if found is None:                    # no answer from tmux, which is not an answer without the session
        return 1
    for session, state in sorted(states(found=found).items()):
        print("%s\t%s" % (session, state))
    return 0


if __name__ == "__main__":
    sys.path[:0] = [p for p in (BIN,) if p not in sys.path]
    sys.exit(main(sys.argv[1:]))
