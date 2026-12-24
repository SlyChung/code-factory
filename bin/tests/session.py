#!/usr/bin/env python3
"""v20.3 (K3): the tests' way of running a command in an agent's session. The board knows its caller by the Claude Code
process among the command's parents and that process's own folder, never by where the shell stands or a variable; so a
test runs an agent's command under fakecli/claude, started in the agent's folder.

    session.command(cmd, folder, cd=None) -> the argv that runs cmd in a session started in folder (cd: where its
                                              shell stands, as after a `cd` in the Bash tool)
    session.factory(args, folder, env, cd=None, now=None)
                                           -> `factory <args>` run in such a session, its output captured as text; now:
                                              the clock the command reads (time.time)

v22.1 (K2): factory() asks a stand-in CLI that stands ready (fakecli/claude --serve), so a test's hundredth command does
not start two interpreters. With KIT_REAL_STANDINS set, inside standins.real(), or when that one is busy, it starts them.
"""
import atexit
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading

import standins

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "fakecli", "claude")


def command(cmd, folder=None, cd=None):
    """Run under the stand-in session; the caller's subprocess call sets cwd=folder (the session's folder)."""
    return [sys.executable, CLI] + (["--cd", cd] if cd else []) + ["--"] + list(cmd)


FACTORY = os.path.join(os.path.dirname(HERE), "factory")
# a command on a clock of the test's own: what time.time() says when it starts, and goes on saying
AT_THE_CLOCK = ("import runpy, sys, time\n"
                "t = float(sys.argv[1])\n"
                "time.time = lambda: t\n"
                "sys.argv = sys.argv[2:]\n"
                "runpy.run_path(sys.argv[0], run_name='__main__')\n")
HANDED_OVER = ("FACTORY_KIT_HANDOVER", "FACTORY_KIT_CHECKOUT")     # read as the kit is imported: not by one that has been
_ready = {"lock": threading.Lock(), "sock": None, "process": None, "of": None}


def _stop():
    sock, process = _ready["sock"], _ready["process"]
    if sock is not None and _ready["of"] == os.getpid():
        sock.close()
        process.wait()
    _ready.update(sock=None, process=None)


def _start():
    ours, its = socket.socketpair()
    env = {k: v for k, v in os.environ.items() if k not in HANDED_OVER}
    _ready["process"] = subprocess.Popen([sys.executable, CLI, "--serve", str(its.fileno()), os.path.dirname(FACTORY)],
                                         pass_fds=[its.fileno()], env=env, cwd=HERE, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL)
    its.close()
    if _ready["of"] is None:
        atexit.register(_stop)
    _ready.update(sock=ours, of=os.getpid())


def _ask(argv, folder, env, cd, now):
    """-> CompletedProcess from the session that stands ready; None when it is gone (the command never ran)."""
    data = json.dumps({"argv": argv, "cwd": folder, "env": env, "cd": cd, "now": now}).encode()
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err, open(os.devnull, "rb") as none:
        try:
            if _ready["sock"] is None or _ready["of"] != os.getpid():
                _start()
            socket.send_fds(_ready["sock"], [struct.pack("!I", len(data))], [none.fileno(), out.fileno(), err.fileno()])
            _ready["sock"].sendall(data)
        except OSError:
            _stop()
            return None
        said = b""
        while len(said) < 4:
            more = _ready["sock"].recv(4 - len(said))
            if not more:
                _stop()
                raise RuntimeError("the stand-in session ended without an answer: %s" % argv)
            said += more
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(argv, struct.unpack("!i", said)[0], out.read().decode(), err.read().decode())


def factory(args, folder, env, cd=None, now=None):
    argv = [FACTORY] + list(args)
    if not standins.are_real() and not any(k in env for k in HANDED_OVER) and _ready["lock"].acquire(blocking=False):
        try:
            done = _ask(argv, folder, dict(env), cd, now)
        finally:
            _ready["lock"].release()
        if done is not None:
            return done
    clock = [] if now is None else ["-c", AT_THE_CLOCK, repr(float(now))]
    return subprocess.run(command([sys.executable] + clock + argv, cd=cd), capture_output=True, text=True, env=env,
                          cwd=folder)
