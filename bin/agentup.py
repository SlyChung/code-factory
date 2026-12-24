#!/usr/bin/env python3
"""agentup.py: whether Claude Code itself runs in an agent's tmux session. Standard library only.

v21.8 (K2). `factory up` starts the CLI from the session's shell, and the shell outlives it, so a session tmux lists may
hold nothing but bash: a launch that failed, or a CLI that ended. Until v21.8 the kit took such a session as up, waited
on it and typed into it. Here each session's panes are read (`tmux list-panes`) and the processes under them:

    claude    a Claude Code process runs in it (fleetlib's own test of one)
    idle      none, and each pane is a shell with nothing under it: no job, stopped or in the background
    other     none, and something else is there (an editor, a build, an environment being activated)

A session whose panes or processes cannot be read has no state here, and counts as up, as before v21.8.

    python3 bin/agentup.py             (factory-up's: SESSION<TAB>STATE, a line each)
"""
import os
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
CLAUDE = "claude"
IDLE = "idle"
OTHER = "other"
SHELLS = ("bash", "sh", "zsh", "fish", "dash", "ksh", "tcsh", "csh")
KEPT = 1.0                           # seconds one reading stands for (`without`)
_LAST = {}


def panes(tmux="tmux"):
    """-> {session: [the process of each of its panes]}, empty when tmux cannot be asked."""
    try:
        r = subprocess.run([tmux, "list-panes", "-a", "-F", "#{pane_pid} #{session_name}"], capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in r.stdout.splitlines() if r.returncode == 0 else ():
        pid, _, name = line.partition(" ")        # a space: tmux writes a tab as `_` where the locale is not UTF-8
        if name and pid.isdigit():
            out.setdefault(name, []).append(int(pid))
    return out


def _from_proc(proc):
    """-> {pid: (parent, its name)}, or {} with no /proc."""
    out = {}
    try:
        pids = [e for e in os.listdir(proc) if e.isdigit()]
    except OSError:
        return out
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, "stat"), encoding="utf-8", errors="replace") as h:
                text = h.read()
            out[int(pid)] = (int(text[text.rindex(")") + 2:].split()[1]), text[text.index("(") + 1:text.rindex(")")])
        except (OSError, ValueError, IndexError):
            continue                              # it ended as it was read
    return out


def _from_ps(ps):
    """The same from `ps` (macOS), each with the first two words of its command line in place of its name."""
    try:
        r = subprocess.run([ps, "-A", "-o", "pid=,ppid=,args="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in r.stdout.splitlines():
        words = line.split(None, 2)
        try:
            out[int(words[0])] = (int(words[1]), words[2].split()[:2])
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


def states(tmux="tmux", proc="/proc", ps="ps"):
    """-> {session: CLAUDE, IDLE or OTHER}; a session that cannot be read is not in it."""
    found = panes(tmux)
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
        todo, seen = list(pids), set()
        while todo:
            pid = todo.pop()
            if pid not in seen:
                seen.add(pid)
                todo += under.get(pid, ())
        if any(_claude(p, table[p][1], proc) for p in seen):
            out[session] = CLAUDE
        else:
            out[session] = IDLE if all(_shell(table[p][1]) and not under.get(p) for p in pids) else OTHER
    return out


def without(sessions, **how):
    """Those of sessions (names tmux lists) that hold no Claude Code process. One pass asks this many times over, so a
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
    return {s for s, state in found.items() if s in sessions and state != CLAUDE}


def main(argv):
    if argv:
        print("usage: agentup.py", file=sys.stderr)
        return 2
    for session, state in sorted(states().items()):
        print("%s\t%s" % (session, state))
    return 0


if __name__ == "__main__":
    sys.path[:0] = [p for p in (BIN,) if p not in sys.path]
    sys.exit(main(sys.argv[1:]))
