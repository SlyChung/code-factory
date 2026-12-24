#!/usr/bin/env python3
"""v22.1 (K2): the tests' stand-in programs answer inside the test's own process.

The watcher asks `tmux` thousands of times in a simulated day, and a stand-in that is a Python script costs a whole
interpreter a call: most of the day was spent starting them. Here `subprocess.run` looks at the program it is asked for,
found on the PATH the caller gave as ever; when that file is one of the tests' own stand-ins (its second line is MARK),
its text is run here, with the arguments, the environment and the output a process of its own would have. It is the same
file either way, so there is one set of answers (test_v22_1_standins.py plays a day's calls both ways and compares).

Everything else starts a real process: a program without the mark, a call with an option this does not know, a stand-in
called by a real child, and everything when KIT_REAL_STANDINS is set.

    MARK          the second line of a stand-in that may run here
    use()         from now on, in this process (a test module that writes stand-ins calls it when it is imported)
    real()        a context in which every stand-in is a real process again
"""
import builtins
import contextlib
import io
import os
import shutil
import subprocess
import sys
import traceback

MARK = "# a stand-in (standins.py): it may run inside the test that wrote it"
KNOWN = {"capture_output", "text", "universal_newlines", "encoding", "errors", "timeout", "stdout", "stderr", "stdin",
         "input", "check", "env"}
_run, _which = subprocess.run, shutil.which      # as they are now: a test may stand in for either
_real = [bool(os.environ.get("KIT_REAL_STANDINS"))]
_code = {}                         # path -> (its stat, its code, or None for a file that is no stand-in)


class _Proxy:
    """A module as the stand-in sees it: the real one, but for the names given here."""

    def __init__(self, module, **own):
        self.__dict__.update(own)
        self._module = module

    def __getattr__(self, name):
        return getattr(self._module, name)


def _compiled(path):
    try:
        st = os.stat(path)
        sig = (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if path not in _code or _code[path][0] != sig:
            with open(path, "rb") as h:
                text = h.read()
            marked = text.split(b"\n", 2)[1:2] == [MARK.encode()]
            _code[path] = (sig, compile(text, path, "exec") if marked else None)
        return _code[path][1]
    except (OSError, SyntaxError, ValueError):
        return None


def _answer(code, argv, env, given):
    """-> (the exit code, what it wrote to stdout, and to stderr), as text."""
    out, err = io.StringIO(), io.StringIO()
    sys_ = _Proxy(sys, argv=list(argv), stdin=io.StringIO(given), stdout=out, stderr=err)
    os_ = _Proxy(os, environ=dict(env))

    def import_(name, *args, **kw):
        return {"sys": sys_, "os": os_}.get(name) or builtins.__import__(name, *args, **kw)

    def print_(*args, **kw):
        kw["file"] = kw.get("file") or out
        print(*args, **kw)
    names = dict(vars(builtins), __import__=import_, print=print_)
    try:
        exec(code, {"__name__": "__main__", "__builtins__": names})
        status = 0
    except SystemExit as stop:
        status = stop.code
        if status is None:
            status = 0
        elif not isinstance(status, int):
            err.write("%s\n" % status)
            status = 1
    except Exception:
        err.write(traceback.format_exc())
        status = 1
    return status & 0xFF, out.getvalue(), err.getvalue()


def run(*popenargs, **kw):
    args = popenargs[0] if len(popenargs) == 1 else None
    if _real[0] or not isinstance(args, (list, tuple)) or not args or set(kw) - KNOWN:
        return _run(*popenargs, **kw)
    env = os.environ if kw.get("env") is None else kw["env"]
    pipes = (subprocess.PIPE, subprocess.DEVNULL)
    if kw.get("capture_output"):
        to_out = to_err = subprocess.PIPE
    else:
        to_out, to_err = kw.get("stdout"), kw.get("stderr")
    if (to_out not in pipes or to_err not in pipes + (subprocess.STDOUT,) or kw.get("stdin") not in (None,) + pipes[1:]
            or not all(isinstance(a, str) for a in args)):
        return _run(*popenargs, **kw)
    path = _which(args[0], path=env.get("PATH"))
    code = path and _compiled(path)
    if not code:
        return _run(*popenargs, **kw)
    text = bool(kw.get("text") or kw.get("universal_newlines") or kw.get("encoding") or kw.get("errors"))
    given = kw.get("input") or ""
    status, said, wrong = _answer(code, [path] + list(args[1:]), env, given if isinstance(given, str) else given.decode())
    if to_err == subprocess.STDOUT:
        said, wrong = said + wrong, None

    def handed(where, what):
        return None if where != subprocess.PIPE else (what if text else what.encode())
    done = subprocess.CompletedProcess(args, status, handed(to_out, said), handed(to_err, wrong))
    if kw.get("check"):
        done.check_returncode()
    return done


def are_real():
    return _real[0]


def use():
    subprocess.run = run


@contextlib.contextmanager
def real():
    before, _real[0] = _real[0], True
    try:
        yield
    finally:
        _real[0] = before
