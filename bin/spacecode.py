#!/usr/bin/env python3
"""Runs a command that may run a space's own code (a suite, a library's build) for the kit, with nobody's rights in the factory.

    spacecode.py <command> [arguments]

The kit starts it outside every session, where a `factory` command takes its caller for the owner. This process stays among the
command's parents, and fleetlib reads it there: who asks cannot be told, so what is the owner's or an agent's is refused. What the
command detaches becomes this process's child, and none is left running when it ends (Linux; another system has no such thing).
"""
import contextlib
import os
import signal
import subprocess
import sys

PR_SET_CHILD_SUBREAPER = 36
LOOK = 0.1                       # seconds


def adopt():
    with contextlib.suppress(Exception):
        import ctypes
        ctypes.CDLL(None).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)


def left_running(proc="/proc"):
    """The processes that are this one's children now."""
    for pid in filter(str.isdigit, os.listdir(proc) if os.path.isdir(proc) else ()):
        with contextlib.suppress(OSError, ValueError, IndexError), open(os.path.join(proc, pid, "stat"), "rb") as h:
            if int(h.read().rpartition(b")")[2].split()[1]) == os.getpid():
                yield int(pid)


def clear():
    """Kill what is left, and what that leaves, until there is none (another user's, which this one may not end, aside)."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    spared = set()
    while True:
        pids = set(left_running()) - spared
        if not pids:
            return
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            except OSError:
                spared.add(pid)


def main(argv):
    adopt()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))           # it took too long: what it started ends with it
    try:
        return run(argv)
    finally:
        clear()


def reap(own):
    """Let go of each adopted process that has ended, as a system's first process does: who waits for one it stopped to be gone would wait
    for ever. own: the command's own, whose end is run's."""
    with contextlib.suppress(OSError, AttributeError):           # none; or a system that adopts none
        while True:
            ended = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if ended is None or ended.si_pid == own:
                return
            os.waitpid(ended.si_pid, 0)


def run(argv):
    kit = os.getppid()
    env = {k: v for k, v in os.environ.items() if not k.startswith("FACTORY_")}
    try:
        p = subprocess.Popen(argv, env=dict(env, CLAUDECODE="1"))
    except OSError as problem:
        print("spacecode: %s" % problem, file=sys.stderr)
        return 127
    code = None
    while code is None:
        try:
            code = p.wait(LOOK)
        except subprocess.TimeoutExpired:
            reap(p.pid)
            if os.getppid() != kit:                        # the kit was stopped: nobody waits for this, and another may begin it anew
                return 143
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
