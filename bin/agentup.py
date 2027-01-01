#!/usr/bin/env python3
"""agentup.py: whether Claude Code itself runs in an agent's tmux session. Standard library only.

v21.8 (K2). `factory up` starts the CLI from the session's shell, and the shell outlives it, so a session tmux lists may
hold nothing but bash: a launch that failed, or a CLI that ended. Until v21.8 the kit took such a session as up, waited
on it and typed into it. Here each session's panes are read (`tmux list-panes`) and the processes under them:

    claude    a Claude Code process runs in it (fleetlib's own test of one)
    stopped   one is there, stopped (Ctrl-Z): its conversation goes on once the owner brings it back. The agent is up, so
              nothing takes its session as gone; nothing is typed there, and `factory status` says shell(!)
    idle      none, and each pane is a shell with nothing under it: no job, stopped or in the background (what the shell
              had started for itself before claude came up, a prompt's helper, is not one: `helpers`; nor is the command
              that asks, typed at that very shell)
    other     none, and something else is there (an editor, a build, an environment being activated)

A session whose panes or processes cannot be read has no state here, and counts as up, as before v21.8.

    python3 bin/agentup.py                   (factory-up's: SESSION<TAB>STATE, a line each; exit 1: tmux or
                                              the processes could not be read)
    python3 bin/agentup.py helpers SESSION   (factory-up's, once claude is seen there: what else its shell holds, noted)
    python3 bin/agentup.py lock FD SECONDS   (factory-up's: a lock on its own open file, waited for that long at most)
"""
import os
import re
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
CLAUDE = "claude"
IDLE = "idle"
OTHER = "other"
STOPPED = "stopped"
SHELLS = ("bash", "sh", "zsh", "fish", "dash", "ksh", "tcsh", "csh")
RUNNERS = re.compile(r"node|nodejs|bun|deno|env|python[0-9.]*|-?(sh|bash|zsh|dash)")
KEPT = 1.0                           # seconds one reading stands for (`without`)
HELPERS = "@factory_helpers"         # the tmux session's own option the pids of its shell's helpers are kept in
_LAST = {}


def asked(config, stem):
    """v21.10: the environment that tells a later factory-up which of the owner's downs came before this moment, for a start
    made in more than one step (a try again, a stop and then an up): one typed in between ends it."""
    path = os.path.join(config.at_root(config.layout["tools_dir"]), "launch", stem + ".owner")
    try:
        with open(path, encoding="utf-8") as h:
            mark = h.read().strip()
    except OSError:
        mark = ""
    return {"FACTORY_ASKED": "%s\t%s" % (stem, mark)}


def panes(tmux="tmux"):
    """-> {session: [the process of each of its panes]}, or None when tmux did not answer. What a session's shells had
    started for themselves (`helpers`) is noted on the answer, as its .helpers."""
    try:
        r = subprocess.run([tmux, "list-panes", "-a", "-F", "#{pane_pid} #{%s} #{session_name}" % HELPERS], capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out = Panes()
    for line in r.stdout.splitlines():
        # spaces: tmux writes a tab as `_` where the locale is not UTF-8
        pid, kept, name = (line.split(" ", 2) + ["", ""])[:3]
        if name and pid.isdigit():
            out.setdefault(name, []).append(int(pid))
            out.helpers.update(int(p) for p in kept.split(",") if p.isdigit())
    return out


class Panes(dict):
    def __init__(self):
        super().__init__()
        self.helpers = set()


def _children(table):
    under = {}
    for pid, row in table.items():
        under.setdefault(row[0], []).append(pid)
    return under


def _below(pids, table, under, leave=lambda pid: False):
    """-> every process under these, but those `leave` names and what is under them."""
    out, todo = set(), [c for p in pids for c in under.get(p, ())]
    while todo:
        pid = todo.pop()
        if pid in out or leave(pid):
            continue
        out.add(pid)
        todo += under.get(pid, ())
    return out


def helpers(session, tmux="tmux", proc="/proc", ps="ps"):
    """Note on the session every process under its shells but claude and claude's own: asked as its launch has just come up
    or ended, so they are what the shell's own startup file left running (a prompt's helper, a shell in the shell), and
    no job of anybody's."""
    found = (panes(tmux) or {}).get(session)
    if not found:                         # gone: tmux would take its name for a longer one that begins with it
        return
    table = _from_proc(proc) or _from_ps(ps)
    kept = _below(found, table, _children(table), lambda pid: _claude(pid, table[pid][1], proc))
    try:
        subprocess.run([tmux, "set-option", "-t", session, HELPERS, ",".join(map(str, sorted(kept)))],
                       capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass                              # not noted: they read as somebody's, as with none noted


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
    # a `-o` for each: in POSIX (macOS), what follows a column's `=` is its heading, to the argument's end
    columns = [word for name in ("pid", "ppid", "stat", "args") for word in ("-o", name + "=")]
    try:
        r = subprocess.run([ps, "-A"] + columns, capture_output=True, text=True, timeout=5)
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
        name, argv = "", name
    else:
        entry = fleetlib._proc_entry(pid, proc)
        argv = entry[2] if entry else []
    # the file a program is given counts only where that program runs it: `less claude` is a pager
    runs = argv and RUNNERS.fullmatch(os.path.basename(argv[0]))
    return fleetlib._is_claude(name, argv[:2] if runs else argv[:1])


def _shell(name):
    word = (name[0] if name else "") if isinstance(name, list) else name
    return os.path.basename(word).lstrip("-") in SHELLS


def states(tmux="tmux", proc="/proc", ps="ps", found=None, table=None):
    """-> {session: CLAUDE, STOPPED, IDLE or OTHER}; a session that cannot be read is not in it. found, table: panes' answer and
    the processes, when the caller has read them."""
    found = panes(tmux) if found is None else found
    if not found:
        return {}
    table = table or _from_proc(proc) or _from_ps(ps)
    under, kept = _children(table), getattr(found, "helpers", set())
    asking, pid = set(), os.getpid()
    while pid in table and pid not in asking:
        asking.add(pid)
        pid = table[pid][0]
    asking -= kept                       # a noted shell in the shell is looked under all the same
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
            out[session] = IDLE if all(_shell(table[p][1]) for p in pids) and (
                _below(pids, table, under, asking.__contains__) <= kept) else OTHER
    return out


def sighted(session):
    """Whether claude was seen there, now: a session that cannot be read is no sight of it, though it counts as up."""
    return states().get(session) in (CLAUDE, STOPPED)


def commands(session, proc="/proc", ps="ps"):
    """v2.0.0 (part 4, K6): whether a command runs that this session's claude started itself: each is a shell right under it, but for
    those that came up with it, which hold its MCP servers. None: not read."""
    found = panes()
    table = found and session in found and (_from_proc(proc) or _from_ps(ps))
    if not table:
        return None
    under = _children(table)
    here = _below(found[session], table, under) | set(found[session])
    return any(_shell(table[c][1]) and not _with(p, c, proc, ps) for p in here if p in table and _claude(p, table[p][1], proc) for c in under.get(p, ()))


def _with(pid, child, proc, ps="ps", seconds=10):
    """Whether a child began within so many seconds of its parent. Not told: no."""
    def began(p):
        if not os.path.isdir(proc):               # macOS
            r = subprocess.run([ps, "-o", "lstart=", "-p", str(p)], capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL="C", TZ="UTC"))
            return time.mktime(time.strptime(" ".join(r.stdout.split()), "%a %b %d %H:%M:%S %Y"))
        with open(os.path.join(proc, str(p), "stat"), encoding="utf-8", errors="replace") as h:
            text = h.read()
        return int(text[text.rindex(")") + 2:].split()[19]) / os.sysconf("SC_CLK_TCK")
    try:
        return began(child) - began(pid) < seconds
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return False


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
        except (BlockingIOError, PermissionError):
            if time.monotonic() >= end:
                return False
            time.sleep(0.2)
        except OSError:
            return True                   # a filesystem that takes no locks (some network mounts): starts go on without


def main(argv):
    if argv[:1] == ["lock"] and len(argv) == 3:
        return 0 if lock(int(argv[1]), float(argv[2])) else 1
    if argv[:1] == ["helpers"] and len(argv) == 2:
        helpers(argv[1])
        return 0
    if argv:
        print("usage: agentup.py [helpers SESSION | lock FD SECONDS]", file=sys.stderr)
        return 2
    found = panes()
    table = (_from_proc("/proc") or _from_ps("ps")) if found else None
    if found is None or found and not table:
        return 1                         # no answer from tmux, or of the processes: not an answer without the session
    for session, state in sorted(states(found=found, table=table).items()):
        print("%s\t%s" % (session, state))
    return 0


if __name__ == "__main__":
    sys.path[:0] = [p for p in (BIN,) if p not in sys.path]
    sys.exit(main(sys.argv[1:]))
