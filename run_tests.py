#!/usr/bin/env python3
"""run_tests.py: the kit's six suites, by one command, in parallel; one result.

    python3 run_tests.py                     # every suite, as many workers as the machine has cores
    python3 run_tests.py --workers 2         # two at a time; --max-workers caps the default instead
    python3 run_tests.py --suite fence       # one suite (kit, bin, fence, monitor, pages, mod); repeatable
    python3 run_tests.py --file bin/tests/test_v20_day.py   # one test file, in every suite that holds it
    python3 run_tests.py --failed            # only the pieces that failed in the last run
    python3 run_tests.py --serial            # each suite whole, one after another, as before this command

The Python suites (kit, bin, monitor) are cut into pieces: a test file each, or a test class each where a file is long
(SPLIT_AT seconds, from the recorded durations). Every piece runs in its own process, started through
tests/run_detached.py as every suite is, with a temporary folder of its own (TMPDIR and TMUX_TMPDIR point into it),
longest first. The write fence's suite and the two node suites run whole, each one piece. A piece fails if a test in it
fails or errors, if it passes its time limit, or if it cannot be started or loaded; then so does the command.

The pieces run exactly the tests `unittest discover` finds in each suite: the plan is made from discover, per test
file, and refused when the union differs from discover's own list (tests/test_run_tests.py holds this). A piece that
must run alone is named in ALONE with its reason; the list is printed in every result.

The result is printed and written as JSON (.test-run/result.json, or --json): per suite the tests run, passed, failed,
errors, skipped and seconds; the workers; every skip with its reason; every failure with its traceback; the pieces run
alone; the commit. --skips-fail makes any skip a failure, except those --allow-skip names ("<id pattern>=<reason>").

v20.1 (K1): it never reads as passed when nothing passed. A run that selects nothing (no piece planned, a --file that
matches no test file, a node folder whose pattern matches no file) is refused, and a suite that runs 0 tests fails.
Review 1: every selected suite is judged, though another suite has tests (judged on the suites as selected, before
--file and --failed narrow the pieces), and a suite that passed no test (every one skipped) fails too. A refused
argument writes a refused result; the signal handler is set and the running marker written before git runs. A
node folder holding a test file the command would not run (another extension, a subfolder) stops the plan, as a Python
suite's does. The result file is replaced at the start by one that says running, and a refusal writes one too; its top
level says state (running, finished, interrupted, refused), started, finished, exit_code, passed (true only for a
finished run that exited 0), the selection and whether skips fail. --failed reads no result that says running, and a
serial piece's name (kit:whole) stands for every piece of its suite.

v20.2 (K9): a piece is stopped for hanging, not for a slow machine. A piece with a recorded time (tests/durations.json,
then .test-run/durations.json; a class with none of its own takes its file's) may take FACTOR times it and never less
than FLOOR; one with none recorded, LIMIT. --timeout gives every piece one limit, as before. A piece that passes in more
than SLOW_FACTOR times its recorded time is reported slow and passes. Each piece's scratch folder is TMPDIR/kXXXXXXXX/<n>
(n in hex): a TMPDIR longer than TMPDIR_MAX bytes would leave the tests' Unix socket paths longer than a socket holds,
and is refused at the start with the numbers. The mod suite runs test/*.test.js, not its helpers.

Standard library only. Refuses to run as root: fleet-seal's tests fail by design as root.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] in (["--piece"], ["--list"]):
    sys.path[0] = ""          # as `python -m unittest` does: the suite's working folder, not this file's, is importable

import argparse
import collections
import datetime
import fnmatch
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import traceback
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE = ".test-run"                      # under the root; ignored by git
SEED = os.path.join("tests", "durations.json")
SPLIT_AT = 60.0                          # a test file recorded at this many seconds or more runs one class a piece
LIMIT = 2400.0                           # seconds a piece with no recorded time may take (a day class ~565 s)
SERIAL_LIMIT = 10800.0                   # ... under --serial, where a piece is a whole suite
# v20.2 (K9): a piece is stopped for hanging, not for a slow machine. One with a recorded time may take FACTOR times it,
# and never less than FLOOR: a six-second piece that hangs is stopped in five minutes, a 500-second one at 3,000.
FLOOR = 300.0
FACTOR = 6.0                             # one CI runner took 2.1 times this machine's time on a day class
SLOW_FACTOR = 2.0                        # a piece that passes in more than this many times its recorded time ...
SLOW_MIN = 60.0                          # ... and at least this many seconds is reported slow, and still passes
# v20.2 (K9): a Unix socket path holds 107 bytes. Each piece's scratch folder is TMPDIR, /kXXXXXXXX (the run's) and
# /<the piece's number in hex> (up to fff): 14 bytes more. The longest socket path a test makes under it is monitor's
# tmux test, /eml-XXXXXXXX/tmux-<uid>/fm-XXXXXX, 39 bytes with a ten-digit uid: 40 allowed. A longer TMPDIR is refused.
SOCKET_BYTES = 107
RUNNER_ADDS = 14
TESTS_ADD = 40
TMPDIR_MAX = SOCKET_BYTES - RUNNER_ADDS - TESTS_ADD
ONLY_VAR = "KIT_RUN_TESTS_ONLY"          # tests/test_hooks.py loads only this file when it is set
MARK_VAR = "KIT_RUN_TESTS_PIECE"         # every process a piece starts carries it, so none outlives the piece
ROOT_REFUSAL = ("run_tests.py: refused: running as root. Run the suites as an ordinary user: fleet-seal's tests fail "
                "by design as root.")

# Pieces that must run with nothing beside them: {piece name or pattern: reason}. Empty: every piece runs beside others.
ALONE = {}

# The suites, as they are run one by one: name -> kind, working folder, and the start folder or the command.
SUITES = collections.OrderedDict([
    ("kit", {"kind": "python", "cwd": ".", "start": "tests"}),
    ("bin", {"kind": "python", "cwd": ".", "start": os.path.join("bin", "tests")}),
    ("fence", {"kind": "fence", "cwd": ".", "argv": ["{python}", os.path.join("hooks", "write_fence", "tests",
                                                                               "run_suite.py")]}),
    ("monitor", {"kind": "python", "cwd": "monitor", "start": "tests"}),
    ("pages", {"kind": "node", "cwd": "monitor", "argv": ["node", "--test", "--test-reporter=tap"],
               "glob": os.path.join("tests", "*.test.js")}),
    ("mod", {"kind": "node", "cwd": os.path.join("monitor", "mod"), "argv": ["node", "--test", "--test-reporter=tap"],
             "glob": os.path.join("test", "*.test.js")}),
])
PATTERN = "test*.py"                     # discover's own default, as `python -m unittest discover -s <start>` uses it


# ---------------------------------------------------------------------------------------------------------------------
# Inside a piece: load, keep the planned tests, run, write what happened.

def _flat(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from _flat(test)
        else:
            yield test


def _load_failed(test):
    return type(test).__module__ == "unittest.loader" or type(test).__name__ in ("_FailedTest", "ModuleImportFailure")


def _discover(start, pattern):
    return unittest.TestLoader().discover(start, pattern=pattern)


def _ids(start, name, only):
    if only is None:
        os.environ.pop(ONLY_VAR, None)
    else:
        os.environ[ONLY_VAR] = only
    try:
        return [(t.id(), "%s.%s" % (type(t).__module__, type(t).__qualname__), _load_failed(t))
                for t in _flat(_discover(start, name))]
    finally:
        os.environ.pop(ONLY_VAR, None)


def list_suite(start, pattern=PATTERN):
    """-> {"groups": [{entry, only, cls, ids}], "full": n, "missing": [...], "extra": [...]}: the suite's tests, per
    test file discover finds them in, against discover's own list of the whole suite.

    A test file that loads other files' tests by path (tests/test_hooks.py) names them in
    aggregated_files() and loads only the file KIT_RUN_TESTS_ONLY names when it is set; its tests are listed per such
    file, and its own classes with the variable set to a file that holds none (os.devnull)."""
    os.environ.pop(ONLY_VAR, None)
    names = sorted(n for n in os.listdir(start) if n.endswith(".py") and fnmatch.fnmatch(n, pattern))
    groups = collections.OrderedDict()

    def add(entry, only, rows):
        for test_id, cls, failed in rows:
            key = (entry, None if failed else only, cls)
            groups.setdefault(key, []).append(test_id)

    for name in names:
        entry = os.path.join(os.path.abspath(start), name)
        rows = _ids(start, name, None)
        module = sys.modules.get(name[:-3])
        files = getattr(module, "aggregated_files", None)
        if not callable(files):
            add(entry, None, rows)
            continue
        own = _ids(start, name, os.devnull)
        add(entry, os.devnull, own)
        for path in files():
            path = os.path.abspath(path)
            theirs = collections.Counter(r for r in _ids(start, name, path)) - collections.Counter(own)
            add(entry, path, list(theirs.elements()))
    full = collections.Counter(t.id() for t in _flat(_discover(start, pattern)))
    planned = collections.Counter(i for ids in groups.values() for i in ids)
    return {"groups": [{"entry": e, "only": o, "cls": c, "ids": ids} for (e, o, c), ids in groups.items()],
            "full": sum(full.values()), "missing": sorted((full - planned).elements()),
            "extra": sorted((planned - full).elements())}


class _Recording(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.skips = []

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.skips.append({"id": test.id(), "reason": reason})


def run_piece(spec):
    """Run the planned tests of one piece; write its result to spec["result"]; -> 0 if every test passed."""
    if spec.get("only"):
        os.environ[ONLY_VAR] = spec["only"]
    else:
        os.environ.pop(ONLY_VAR, None)
    loaded = _discover(spec["start"], spec.get("pattern") or PATTERN)
    missing = []
    if spec.get("ids") is not None:
        want, kept = collections.Counter(spec["ids"]), []
        for test in _flat(loaded):
            if want[test.id()] > 0:
                want[test.id()] -= 1
                kept.append(test)
            elif _load_failed(test):
                kept.append(test)
        missing = sorted((+want).elements())
        loaded = unittest.TestSuite(kept)
    runner = unittest.TextTestRunner(stream=sys.stderr, verbosity=1, resultclass=_Recording)
    result = runner.run(loaded)
    if missing:
        print("run_tests.py: planned but not found in this piece: %s" % ", ".join(missing), file=sys.stderr)
    bad = {}
    for kind, items in (("failure", result.failures), ("error", result.errors)):
        for test, text in items:
            bad.setdefault(kind, []).append({"id": test.id(), "traceback": text})
    for test in result.unexpectedSuccesses:
        bad.setdefault("failure", []).append({"id": test.id(), "traceback": "unexpected success"})
    for test_id in missing:
        bad.setdefault("error", []).append({"id": test_id, "traceback": "planned for this piece but not found"})
    not_passed = {i["id"] for k in bad.values() for i in k} | {s["id"] for s in result.skips}
    out = {"run": result.testsRun, "failed": len(bad.get("failure", [])), "errors": len(bad.get("error", [])),
           "skipped": len(result.skips), "passed": max(0, result.testsRun - len(not_passed)),
           "failures": bad.get("failure", []) + bad.get("error", []), "skips": result.skips}
    with open(spec["result"] + ".part", "w") as h:
        json.dump(out, h)
    os.replace(spec["result"] + ".part", spec["result"])
    return 0 if not bad else 1


# ---------------------------------------------------------------------------------------------------------------------
# Reading what a whole-suite command printed (the fence's count, node's TAP).

def read_fence(text):
    counts = re.findall(r"^write_fence suite: (\d+) checks, (\d+) failed$", text, re.M)   # v20.1: its own line
    if not counts:
        return None
    checks, failed = (int(n) for n in counts[-1])
    fails = [{"id": "fence: " + line[len("FAIL:"):].strip()[:200], "traceback": line}
             for line in text.splitlines() if line.startswith("FAIL:")]
    if failed and not fails:
        fails = [{"id": "fence", "traceback": "\n".join(text.splitlines()[-40:])}]
    return {"run": checks, "passed": checks - failed, "failed": failed, "errors": 0, "skipped": 0,
            "failures": fails, "skips": []}


def read_tap(text):
    summary = dict((k, int(v)) for k, v in re.findall(r"^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$", text,
                                                       re.M))
    if "tests" not in summary:
        return None
    lines, fails, skips = text.splitlines(), [], []
    for n, line in enumerate(lines):
        m = re.match(r"^(\s*)(not ok|ok) \d+ - (.*?)(?: # (SKIP|TODO)\b ?(.*))?$", line)
        if not m:
            continue
        indent, state, name, directive, why = m.groups()
        if directive == "SKIP":
            skips.append({"id": name, "reason": why or "skipped"})
        elif state == "not ok" and directive != "TODO":
            block = []
            for follow in lines[n + 1:]:
                if re.match(r"^\s*(not ok|ok) \d+ ", follow) or re.match(r"^\s*# Subtest:", follow):
                    break
                block.append(follow)
            if not any(f["id"] == name for f in fails):
                fails.append({"id": name, "traceback": "\n".join(block)})
    failed = summary.get("fail", 0) + summary.get("cancelled", 0)
    return {"run": summary["tests"], "passed": summary.get("pass", 0), "failed": failed, "errors": 0,
            "skipped": summary.get("skipped", 0), "failures": fails, "skips": skips}


# ---------------------------------------------------------------------------------------------------------------------
# The plan.

class Piece:
    def __init__(self, suite, name, cwd, argv=None, spec=None, estimate=1.0, reader=None, recorded=None):
        self.suite, self.name, self.cwd, self.argv, self.spec = suite, name, cwd, argv, spec
        self.estimate, self.reader = estimate, reader
        self.recorded = recorded           # v20.2 (K9): the seconds its limit follows; None: none recorded
        self.limit = None
        self.alone = next((why for pattern, why in ALONE.items() if fnmatch.fnmatchcase(name, pattern)), None)
        self.status, self.seconds, self.result, self.output, self.code = None, 0.0, None, "", None


def rel(root, path):
    return os.path.relpath(path, root)


def piece_limit(recorded, timeout=None, serial=False):
    """v20.2 (K9): -> the seconds a piece may take: --timeout's, when given; else FACTOR times its recorded time and no
    less than FLOOR; else, with no time recorded, LIMIT (SERIAL_LIMIT under --serial)."""
    if timeout:
        return float(timeout)
    if recorded is None:
        return SERIAL_LIMIT if serial else LIMIT
    return max(FLOOR, FACTOR * recorded)


def scratch_refusal():
    """v20.2 (K9): -> why the scratch folder is too long for the tests' Unix sockets, in one line; None when it is not."""
    tmp = tempfile.gettempdir()
    n = len(os.fsencode(tmp))
    if n <= TMPDIR_MAX:
        return None
    return ("the scratch folder %s is %d bytes long; the longest a run allows is %d (a Unix socket path holds %d bytes, "
            "and the runner adds %d and the tests %d). Set TMPDIR to a shorter folder." % (
                tmp, n, TMPDIR_MAX, SOCKET_BYTES, RUNNER_ADDS, TESTS_ADD))


def load_durations(root):
    out = {}
    for path in (os.path.join(root, SEED), os.path.join(root, STATE, "durations.json")):
        try:
            with open(path) as h:
                out.update({k: float(v) for k, v in json.load(h).items()})
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    return out


def known(durations, name, classes):
    """-> the recorded seconds of a test file's piece: its own, or the sum of its classes' when each is recorded."""
    if name in durations:
        return durations[name]
    parts = [durations.get(name + "::" + c) for c in classes]
    return sum(parts) if parts and None not in parts else None


def python_pieces(root, suite, listing, durations, split=True):
    conf = SUITES[suite]
    cwd = os.path.join(root, conf["cwd"])
    files = collections.OrderedDict()
    for g in listing["groups"]:
        files.setdefault((g["entry"], g["only"]), []).append(g)
    pieces = []
    for (entry, only), groups in files.items():
        name = "%s:%s" % (suite, rel(root, entry if only in (None, os.devnull) else only))
        whole = known(durations, name, [g["cls"] for g in groups])
        cut = split and len(groups) > 1 and whole is not None and whole >= SPLIT_AT
        parts = [(name + "::" + g["cls"], [g]) for g in groups] if cut else [(name, groups)]
        for pname, gs in parts:
            ids = [i for g in gs for i in g["ids"]]
            spec = {"start": conf["start"], "pattern": os.path.basename(entry), "only": only, "ids": ids}
            own = durations.get(pname)
            guess = own
            if guess is None:
                guess = (whole / len(groups)) if (cut and whole) else (whole if whole is not None else len(ids) * 0.5)
            # v20.2 (K9): a class with no time of its own is limited by its file's, which holds it
            pieces.append(Piece(suite, pname, cwd, spec=spec, estimate=guess, recorded=own if own is not None else whole))
    return pieces


def node_files(root, suite):
    """v20.1 (K1): -> (the files a node suite's command runs, relative to its folder; the test files under its folder,
    any depth and extension, named `*.test.*`, that it would not run). A file left out stops the plan."""
    conf = SUITES[suite]
    cwd = os.path.join(root, conf["cwd"])
    files = sorted(rel(cwd, f) for f in glob.glob(os.path.join(cwd, conf["glob"])))
    top = os.path.join(cwd, os.path.dirname(conf["glob"]))
    found = []
    for d, _, names in os.walk(top):
        found += [rel(cwd, os.path.join(d, n)) for n in names if ".test." in n]
    return files, sorted(set(found) - set(files))


def whole_pieces(root, suite, python, durations):
    """The suite as one piece: the fence, the node suites, and every suite under --serial."""
    conf = SUITES[suite]
    cwd = os.path.join(root, conf["cwd"])
    name = suite + ":whole"
    if conf["kind"] == "python":
        spec = {"start": conf["start"], "pattern": PATTERN, "only": None, "ids": None}
        return [Piece(suite, name, cwd, spec=spec, estimate=durations.get(name, 600.0),
                      recorded=durations.get(name))]
    argv = [a.replace("{python}", python) for a in conf["argv"]]
    if conf.get("glob"):
        argv += node_files(root, suite)[0]
    reader = read_fence if conf["kind"] == "fence" else read_tap
    return [Piece(suite, name, cwd, argv=argv, estimate=durations.get(name, 300.0), reader=reader,
                  recorded=durations.get(name))]


def list_python(root, suite, python, base):
    """-> the suite's listing, made in a process of its own (through run_detached.py, as every test process is)."""
    conf = SUITES[suite]
    out = os.path.join(base, "list-%s.json" % suite)
    spec = os.path.join(base, "list-%s.spec.json" % suite)
    with open(spec, "w") as h:
        json.dump({"start": conf["start"], "pattern": PATTERN, "result": out}, h)
    env = clean_env(os.environ)
    r = subprocess.run([sys.executable, os.path.join(root, "tests", "run_detached.py"), python,
                        os.path.join(root, "run_tests.py"), "--list", spec],
                       cwd=os.path.join(root, conf["cwd"]), env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        with open(out) as h:
            return json.load(h), r.stdout
    except (OSError, ValueError):
        return None, r.stdout


def clean_env(environ):
    env = dict(environ)
    env.pop(ONLY_VAR, None)
    env.pop(MARK_VAR, None)
    return env


# ---------------------------------------------------------------------------------------------------------------------
# Running pieces.

def marked_pids(prefix):
    """-> pids of processes whose environment carries MARK_VAR starting with prefix (Linux; [] elsewhere)."""
    needle = ("%s=%s" % (MARK_VAR, prefix)).encode()
    pids = []
    for entry in glob.glob("/proc/[0-9]*/environ"):
        try:
            with open(entry, "rb") as h:
                if any(v.startswith(needle) for v in h.read().split(b"\0")):
                    pids.append(int(entry.split("/")[2]))
        except (OSError, ValueError):
            pass
    return [p for p in pids if p != os.getpid()]


def stop_processes(pgid, prefix):
    """Stop a piece's process group and every process carrying its mark; -> how many marked ones were left."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if pgid:
            try:
                os.killpg(pgid, sig)
            except (ProcessLookupError, PermissionError):
                pass
        left = marked_pids(prefix)
        for pid in left:
            try:
                os.kill(pid, sig)
            except (ProcessLookupError, PermissionError):
                pass
        if sig == signal.SIGTERM:
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline and marked_pids(prefix):
                time.sleep(0.1)
    return len(marked_pids(prefix))


def stop_tmux(tmp):
    for sock in glob.glob(os.path.join(tmp, "tmux-*", "*")):
        try:
            subprocess.run(["tmux", "-S", sock, "kill-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass


class Run:
    def __init__(self, root, pieces, workers, timeout, python, quiet=False, out=sys.stdout, serial=False):
        self.root, self.pieces, self.workers, self.timeout, self.python = root, pieces, workers, timeout, python
        self.quiet, self.out = quiet, out
        for p in pieces:                  # v20.2 (K9): each piece its own limit
            p.limit = piece_limit(p.recorded, timeout, serial)
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.running = {}                 # piece name -> pgid
        self.base = tempfile.mkdtemp(prefix="k")    # v20.2 (K9): short, for the tests' Unix sockets (RUNNER_ADDS)
        self.mark = "%d-%d-" % (os.getpid(), int(time.time() * 1000))
        self.done = 0

    def piece_mark(self, n):
        """-> piece n's mark: the run's, its number and a full stop, so no piece's mark begins another's."""
        return "%s%d." % (self.mark, n)

    def say(self, text):
        with self.lock:
            print(text, file=self.out, flush=True)

    def command(self, piece, where):
        detach = [sys.executable, os.path.join(self.root, "tests", "run_detached.py")]
        if piece.spec is not None:
            spec = dict(piece.spec, result=os.path.join(where, "result.json"))
            with open(os.path.join(where, "spec.json"), "w") as h:
                json.dump(spec, h)
            return detach + [self.python, os.path.join(self.root, "run_tests.py"), "--piece",
                             os.path.join(where, "spec.json")]
        return detach + piece.argv

    def run_one(self, n, piece):
        # v20.2 (K9): the piece's scratch folder is <base>/<n in hex>, nothing longer; its own files lie beside it
        tmp = os.path.join(self.base, "%x" % n)
        where = tmp + ".run"
        os.makedirs(tmp)
        os.makedirs(where)
        mark = self.piece_mark(n)
        env = clean_env(os.environ)
        env.update(TMPDIR=tmp, TMP=tmp, TEMP=tmp, TMUX_TMPDIR=tmp)
        env[MARK_VAR] = mark
        if piece.spec is not None and piece.spec.get("only"):
            env[ONLY_VAR] = piece.spec["only"]
        log_path = os.path.join(where, "output.log")
        started = time.monotonic()
        proc = None
        with open(log_path, "wb") as log:
            try:
                proc = subprocess.Popen(self.command(piece, where), cwd=piece.cwd, env=env, stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as error:
                piece.status, piece.output = "error", "could not be started: %s" % error
            if proc is not None:
                with self.lock:
                    self.running[piece.name] = (proc.pid, mark)
                try:
                    piece.code = proc.wait(timeout=piece.limit)
                except subprocess.TimeoutExpired:
                    piece.status = "timeout"
                stop_processes(proc.pid, mark)
                try:
                    proc.wait(timeout=10)       # v20.2 (K9): reaped, a stopped piece's process left no zombie
                except subprocess.TimeoutExpired:
                    pass
                stop_tmux(tmp)
                with self.lock:
                    self.running.pop(piece.name, None)
        piece.seconds = time.monotonic() - started
        try:
            with open(log_path, errors="replace") as h:
                piece.output = (piece.output + "\n" + h.read()).strip()
        except OSError:
            pass
        if self.stopping.is_set() and piece.status is None:
            piece.status = "interrupted"
        if piece.status is None:
            piece.result = self.read_result(piece, where)
            if piece.result is None:
                piece.status = "error"
            elif piece.code != 0 or piece.result["failures"] or piece.result["failed"] or piece.result["errors"]:
                piece.status = "fail"
            else:
                piece.status = "ok"
        shutil.rmtree(where, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)
        self.report(piece)

    def read_result(self, piece, where):
        if piece.reader is not None:
            return piece.reader(piece.output)
        try:
            with open(os.path.join(where, "result.json")) as h:
                return json.load(h)
        except (OSError, ValueError):
            return None

    def report(self, piece):
        with self.lock:
            self.done += 1
            line = "[%d/%d] %-7s %s (%.1fs)" % (self.done, len(self.pieces), piece.status, piece.name, piece.seconds)
            if piece.status == "interrupted":
                print(line, file=self.out, flush=True)
            elif piece.status != "ok":
                why = {"timeout": "passed its limit of %ds" % piece.limit, "error": "ended without a result",
                       "interrupted": "interrupted"}.get(piece.status, "")
                bar = "=" * 100
                print("%s\n%s %s\n%s\n%s\n%s" % (bar, line, why, bar, piece.output[-20000:], bar), file=self.out,
                      flush=True)
            elif not self.quiet:
                print(line, file=self.out, flush=True)
            if piece.status == "ok" and is_slow(piece):
                print("slow: %s took %.0fs, %.1f times its recorded %.0fs (its limit %.0fs)" % (
                    piece.name, piece.seconds, piece.seconds / piece.recorded, piece.recorded, piece.limit),
                    file=self.out, flush=True)

    def go(self):
        queue = sorted((p for p in self.pieces if not p.alone), key=lambda p: -p.estimate)
        alone = [p for p in self.pieces if p.alone]
        numbered = {id(p): n for n, p in enumerate(self.pieces)}
        take = threading.Lock()

        def worker():
            while not self.stopping.is_set():
                with take:
                    if not queue:
                        return
                    piece = queue.pop(0)
                self.run_one(numbered[id(piece)], piece)

        try:
            threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, self.workers))]
            for t in threads:
                t.start()
            for t in threads:
                while t.is_alive():
                    t.join(0.2)
            for piece in alone:
                if self.stopping.is_set():
                    break
                self.run_one(numbered[id(piece)], piece)
        except KeyboardInterrupt:
            self.stopping.set()
            with self.lock:
                running = list(self.running.values())
            for pgid, mark in running:
                stop_processes(pgid, mark)
            stop_processes(None, self.mark)
            for t in threads:
                t.join(30)
            raise
        finally:
            stop_processes(None, self.mark)
            shutil.rmtree(self.base, ignore_errors=True)


# ---------------------------------------------------------------------------------------------------------------------
# The result.

def commit(root):
    """-> the checkout's commit, marked when it has uncommitted changes; "unknown (<why>)" when git cannot say."""
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True)
        dirty = subprocess.run(["git", "-C", root, "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True).stdout.strip()
    except OSError as error:
        return "unknown (git could not be run: %s)" % error
    head = r.stdout.strip()
    if r.returncode != 0 or not head:
        said = [l.strip() for l in r.stderr.splitlines() if l.strip()]
        why = next((l for l in said if l.startswith("fatal:")), said[0] if said else "git rev-parse HEAD named none")
        return "unknown (%s)" % why[:300]
    return head + (" (with uncommitted changes)" if dirty else "")


def is_slow(piece):
    """v20.2 (K9): a piece that passed in more than SLOW_FACTOR times its recorded time, and SLOW_MIN seconds or more."""
    return bool(piece.recorded) and piece.seconds > SLOW_FACTOR * piece.recorded and piece.seconds >= SLOW_MIN


def tally(pieces, suites, allowed, skips_fail):
    per = collections.OrderedDict((s, {"run": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "seconds": 0.0})
                                  for s in suites)
    skips, failures = [], []
    for p in pieces:
        row = per[p.suite]
        row["seconds"] = round(row["seconds"] + p.seconds, 1)
        r = p.result
        if r:
            for k in ("run", "passed", "failed", "errors", "skipped"):
                row[k] += r[k]
            for s in r["skips"]:
                why = next((reason for pattern, reason in allowed if fnmatch.fnmatchcase(s["id"], pattern)), None)
                skips.append({"suite": p.suite, "piece": p.name, "id": s["id"], "reason": s["reason"],
                              "allowed": why})
            for f in r["failures"]:
                failures.append({"suite": p.suite, "piece": p.name, "id": f["id"], "traceback": f["traceback"]})
        if p.status in ("timeout", "error", "interrupted") or (p.status == "fail" and not (r and r["failures"])):
            row["errors"] += 1
            failures.append({"suite": p.suite, "piece": p.name, "id": p.name,
                             "traceback": "%s: %s" % (p.status, p.output[-4000:])})
    unallowed = [s for s in skips if s["allowed"] is None] if skips_fail else []
    return per, skips, failures, unallowed


def write_result(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    part = "%s.%d.part" % (path, os.getpid())          # one run's own: two runs never share it
    with open(part, "w") as h:
        json.dump(doc, h, indent=1)
    os.replace(part, path)


def save_durations(root, pieces):
    path = os.path.join(root, STATE, "durations.json")
    old = {}
    try:
        with open(path) as h:
            old = json.load(h)
    except (OSError, ValueError):
        pass
    for p in pieces:
        if p.status in ("ok", "fail"):
            old[p.name] = round(p.seconds, 1)
            if "::" not in p.name:                  # a whole file now: its classes' old figures no longer add up
                for k in [k for k in old if k.startswith(p.name + "::")]:
                    del old[k]
            else:
                old.pop(p.name.split("::")[0], None)
    write_result(path, old)


# ---------------------------------------------------------------------------------------------------------------------

def parse(argv):
    ap = argparse.ArgumentParser(prog="run_tests.py", description="The kit's six suites, in parallel, one result.")
    ap.add_argument("--workers", type=int, help="pieces at a time (default: the machine's cores)")
    ap.add_argument("--max-workers", type=int, help="a cap on the workers, the default included")
    ap.add_argument("--suite", action="append", choices=list(SUITES), help="run only this suite (repeatable)")
    ap.add_argument("--file", action="append", help="run only this test file, in every suite holding it (repeatable)")
    ap.add_argument("--failed", action="store_true", help="run only the pieces that failed in the last run")
    ap.add_argument("--serial", action="store_true", help="each suite whole, one after another, as before")
    ap.add_argument("--timeout", type=float,
                    help="seconds every piece may take (default: %d times its recorded time, at least %d; %d with none "
                         "recorded, %d under --serial)" % (FACTOR, FLOOR, LIMIT, SERIAL_LIMIT))
    ap.add_argument("--python", default=sys.executable, help="the Python the suites run with (default: this one)")
    ap.add_argument("--json", help="where the result goes (default .test-run/result.json)")
    ap.add_argument("--skips-fail", action="store_true", help="any skip fails the run, except --allow-skip's")
    ap.add_argument("--allow-skip", action="append", default=[], metavar="PATTERN=REASON",
                    help="a skip this run accepts under --skips-fail, with the reason (repeatable)")
    ap.add_argument("--root", default=ROOT, help=argparse.SUPPRESS)
    ap.add_argument("--quiet", action="store_true", help="print only failing pieces and the result")
    return ap.parse_args(argv)


def cores():
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def picked_again(piece, last_failed):
    """--failed: a piece that failed, a class of a file that failed whole, a file one of whose classes failed, and
    (v20.1) every piece of a suite whose serial piece (suite:whole) failed, or under --serial, a suite's whole piece
    when any piece of it failed. Review 2 (finding 1): a suite that failed as a suite is named suite:whole too."""
    for f in last_failed:
        head = f.split("::")[0]
        if f == piece.name or head == piece.name or piece.name.split("::")[0] == f:
            return True
        if f == piece.suite + ":whole" or (piece.name == piece.suite + ":whole" and f.split(":")[0] == piece.suite):
            return True
    return False


def result_path_of(argv):
    """-> where a run given these arguments writes its result, read leniently: for arguments the parser refuses."""
    loose = argparse.ArgumentParser(add_help=False)
    loose.add_argument("--json")
    loose.add_argument("--root", default=ROOT)
    try:
        known, _ = loose.parse_known_args(argv)
    except SystemExit:
        known = argparse.Namespace(json=None, root=ROOT)
    return known.json or os.path.join(os.path.abspath(known.root), STATE, "result.json")


def main(argv=None, out=sys.stdout):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parse(argv)
    except SystemExit as stop:
        if stop.code not in (0, None) and os.geteuid() != 0:
            # Review 1 of v20.1 (finding 3): a refused argument takes the last run's pass away. argparse said why.
            try:
                write_result(result_path_of(argv), {
                    "state": "refused", "passed": False, "exit_code": stop.code, "started": now_iso(),
                    "finished": now_iso(), "reason": "the arguments were refused: %s" % " ".join(argv)})
            except OSError:
                pass
        raise
    if os.geteuid() == 0:
        print(ROOT_REFUSAL, file=sys.stderr)      # nothing written: a file made as root would outlast every later run
        return 2
    # Review 1 of v20.1 (finding 3): the handler first, then the running marker, then git; a signal at any point from
    # here on leaves a file that says interrupted or running, never the last run's pass.
    original = signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        return run_main(args, out)
    finally:
        signal.signal(signal.SIGINT, original)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)


def run_main(args, out):
    root = os.path.abspath(args.root)
    result_path = args.json or os.path.join(root, STATE, "result.json")
    suites = args.suite or list(SUITES)
    head = {"state": "running", "passed": False, "exit_code": None, "started": now_iso(), "finished": None,
            "selection": {"suites": suites, "files": args.file or [], "failed": bool(args.failed),
                          "serial": bool(args.serial)},
            "skips_fail": bool(args.skips_fail), "commit": "not read yet"}

    def refuse(text, code=2, state="refused"):
        """v20.1 (K1): said, and written: the result file never keeps the last run's pass through a refusal."""
        print("run_tests.py: " + text, file=sys.stderr)
        write_result(result_path, dict(head, state=state, exit_code=code, finished=now_iso(), reason=text))
        return code

    try:
        return run_body(args, out, root, result_path, suites, head, refuse)
    except KeyboardInterrupt:
        return refuse("interrupted before the run", 130, state="interrupted")


def run_body(args, out, root, result_path, suites, head, refuse):
    last_failed = None
    if args.failed:                                  # read before the marker below takes the last result's place
        try:
            with open(result_path) as h:
                last = json.load(h)
            if last.get("state") == "running":
                return refuse("the last run did not finish (%s says running): no result to take the failed pieces "
                              "from" % result_path)
            last_failed = {p["name"] for p in last["pieces"] if p["status"] != "ok"}
            # review 2 (finding 1): a suite that failed as a suite is picked again whole, and judged again
            last_failed |= {s + ":whole" for s in last.get("suites_failed", [])}
            last_failed |= {f["suite"] + ":whole" for f in last.get("failures", [])
                            if f.get("id") == f.get("suite") == f.get("piece")}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return refuse("no last run to read (%s)" % result_path)
    write_result(result_path, head)                  # v20.1 (K1): from here until the end, the file says running
    head["commit"] = commit(root)
    allowed = []
    for item in args.allow_skip:
        if "=" not in item or not item.split("=", 1)[1].strip():
            return refuse("--allow-skip needs a pattern and a reason: %r" % item)
        allowed.append(tuple(s.strip() for s in item.split("=", 1)))
    missing = [s for s in suites if not os.path.isdir(os.path.join(root, SUITES[s]["cwd"],
                                                                   SUITES[s].get("start", ".")))]
    if missing:
        return refuse("no such suite folder for %s" % ", ".join(missing))
    workers = 1 if args.serial else (args.workers or cores())
    if args.max_workers:
        workers = min(workers, args.max_workers)
    too_long = scratch_refusal()                 # v20.2 (K9): before anything is made in it
    if too_long:
        return refuse(too_long)
    durations = load_durations(root)

    started = time.monotonic()
    pieces, problems = [], []
    previous = signal.signal(signal.SIGINT, signal.default_int_handler)   # a caught signal is SIG_DFL in each child
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    plan_base = tempfile.mkdtemp(prefix="kit-plan-")
    try:
        listings = {}
        listed = [s for s in suites if SUITES[s]["kind"] == "python" and not args.serial]
        threads = [threading.Thread(target=lambda s=s: listings.__setitem__(s, list_python(root, s, args.python,
                                                                                          plan_base)), daemon=True)
                   for s in listed]
        for t in threads:
            t.start()
        for t in threads:
            while t.is_alive():
                t.join(0.2)
        for s in suites:
            if SUITES[s]["kind"] == "node":
                files, left_out = node_files(root, s)
                if not files:
                    problems.append("%s: %s matches no file" % (s, SUITES[s]["glob"]))
                    continue
                if left_out:
                    problems.append("%s: test files the command would not run (%s runs %s): %s"
                                    % (s, SUITES[s]["glob"], len(files), ", ".join(left_out)))
                    continue
            if s in listed:
                listing, said = listings[s]
                if listing is None:
                    problems.append("%s: the suite could not be listed:\n%s" % (s, said[-4000:]))
                    continue
                if listing["missing"] or listing["extra"]:
                    problems.append("%s: the pieces' tests differ from discover's: missing %s, extra %s"
                                    % (s, listing["missing"][:20], listing["extra"][:20]))
                    continue
                pieces += python_pieces(root, s, listing, durations)
            else:
                pieces += whole_pieces(root, s, args.python, durations)
    except KeyboardInterrupt:
        signal.signal(signal.SIGINT, previous)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        return refuse("interrupted while planning", 130, state="interrupted")
    finally:
        shutil.rmtree(plan_base, ignore_errors=True)
    signal.signal(signal.SIGINT, previous)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    if problems:
        return refuse("\nrun_tests.py: ".join(problems), 1)
    found_nothing = [s for s in suites if not any(p.suite == s for p in pieces)]   # judged before any narrowing
    if args.file:
        wanted = [os.path.abspath(f) for f in args.file]

        def holds(p, w):
            return p.spec and (os.path.abspath(os.path.join(p.cwd, p.spec["start"], p.spec["pattern"])) == w
                               or p.spec.get("only") == w)
        unmatched = [f for f, w in zip(args.file, wanted) if not any(holds(p, w) for p in pieces)]
        node = [f for f in unmatched if f.endswith((".js", ".mjs", ".cjs"))]
        if node:
            return refuse("node test files are not selectable with --file (%s): run their suite, --suite pages or "
                          "--suite mod" % ", ".join(node))
        if unmatched:
            return refuse("nothing selected: --file %s matches no test file of %s"
                          % (", ".join(unmatched), ", ".join(suites)))
        pieces = [p for p in pieces if any(holds(p, w) for w in wanted)]
    if last_failed is not None:
        pieces = [p for p in pieces if picked_again(p, last_failed)]
        if not pieces:
            return refuse("nothing selected: no piece of %s failed in the last run (%s)" % (", ".join(suites),
                                                                                           result_path))
    if not pieces:
        return refuse("nothing selected: %s plan no piece" % ", ".join(suites))

    mode = "serial" if args.serial else "parallel"
    print("run_tests.py: %d pieces from %s, %d workers, %s; run alone: %s" % (
        len(pieces), ", ".join(suites), workers, mode,
        "; ".join("%s (%s)" % (p.name, p.alone) for p in pieces if p.alone) or "none"), file=out, flush=True)
    run = Run(root, pieces, workers, args.timeout, args.python, quiet=args.quiet, out=out, serial=bool(args.serial))
    interrupted = False
    previous = signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run.go()
    except KeyboardInterrupt:
        interrupted = True
    finally:
        signal.signal(signal.SIGINT, previous)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
    wall = time.monotonic() - started

    per, skips, failures, unallowed = tally(pieces, suites, allowed, args.skips_fail)
    # v20.1 (K1), and review 1 (findings 1, 2): every selected suite runs a test and passes one. A suite that found
    # no test is judged though --file or --failed left it no piece; one they narrowed away is not.
    judged = [s for s in suites if s in found_nothing or any(p.suite == s for p in pieces)]
    suites_failed = []
    if not interrupted:
        for s in judged:
            said = None
            if per[s]["run"] == 0:
                said = "%s ran 0 tests" % s
            elif per[s]["passed"] == 0 and not (per[s]["failed"] or per[s]["errors"]):
                said = "%s passed no test (%d skipped)" % (s, per[s]["skipped"])
            if said:
                per[s]["errors"] += 1
                failures.append({"suite": s, "piece": s, "id": s, "traceback": said})
                suites_failed.append(s)
    longest = max(pieces, key=lambda p: p.seconds, default=None)
    bad = failures or unallowed or any(p.status != "ok" for p in pieces)
    code = 130 if interrupted else (1 if bad else 0)
    doc = dict(head, state="interrupted" if interrupted else "finished", exit_code=code, passed=code == 0,
               finished=now_iso())
    doc.update({"commit": commit(root), "mode": mode, "workers": workers, "wall_seconds": round(wall, 1),
                "python": args.python, "suites": per, "skips": skips, "failures": failures,
                "alone": [{"piece": p.name, "reason": p.alone} for p in pieces if p.alone] or
                         [{"pattern": k, "reason": v} for k, v in ALONE.items()],
                "longest_piece": {"name": longest.name, "seconds": round(longest.seconds, 1)} if longest else None,
                "pieces": [{"name": p.name, "suite": p.suite, "status": p.status or "not run",
                            "seconds": round(p.seconds, 1), "limit": p.limit} for p in pieces],
                "slow": [{"piece": p.name, "seconds": round(p.seconds, 1), "recorded": p.recorded, "limit": p.limit}
                         for p in pieces if p.status == "ok" and is_slow(p)],
                "suites_failed": suites_failed,          # review 2 (finding 1): --failed picks these again
                "interrupted": interrupted})
    write_result(result_path, doc)
    if not interrupted:
        save_durations(root, pieces)

    print("", file=out)
    print("%-8s %6s %6s %6s %6s %6s %9s" % ("suite", "run", "passed", "failed", "errors", "skipped", "seconds"),
          file=out)
    for s, row in per.items():
        print("%-8s %6d %6d %6d %6d %6d %9.1f" % (s, row["run"], row["passed"], row["failed"], row["errors"],
                                                 row["skipped"], row["seconds"]), file=out)
    total = {k: sum(r[k] for r in per.values()) for k in ("run", "passed", "failed", "errors", "skipped")}
    print("%-8s %6d %6d %6d %6d %6d" % ("total", total["run"], total["passed"], total["failed"], total["errors"],
                                        total["skipped"]), file=out)
    print("commit %s; %s, %d workers, %.0fs wall; longest piece %s" % (
        doc["commit"], mode, workers, wall,
        "%s (%.0fs)" % (longest.name, longest.seconds) if longest else "none"), file=out)
    print("run alone: %s" % ("; ".join("%s (%s)" % (a.get("piece") or a.get("pattern"), a["reason"])
                                       for a in doc["alone"]) or "none"), file=out)
    for f in failures:
        print("FAILED %s: %s" % (f["piece"], f["traceback"] if f["id"] == f["suite"] else f["id"]), file=out)
    if interrupted:
        print("interrupted: every piece stopped", file=out)
    for s in doc["slow"]:
        print("slow: %s took %.0fs against %.0fs recorded (limit %.0fs)" % (s["piece"], s["seconds"], s["recorded"],
                                                                          s["limit"]), file=out)
    print("skipped: %d" % len(skips), file=out)
    for s in skips:
        print("  %s: %s%s" % (s["id"], s["reason"], " (allowed: %s)" % s["allowed"] if s["allowed"] else ""),
              file=out)
    if unallowed:
        print("--skips-fail: %d skip(s) not allowed by name" % len(unallowed), file=out)
    print("passed: %s" % ("yes" if code == 0 else "no"), file=out)
    print("result: %s" % result_path, file=out, flush=True)
    return code


def _piece_main(argv):
    with open(argv[0]) as h:
        spec = json.load(h)
    return run_piece(spec)


def _list_main(argv):
    with open(argv[0]) as h:
        spec = json.load(h)
    try:
        out = list_suite(spec["start"], spec.get("pattern") or PATTERN)
    except Exception:
        traceback.print_exc()
        return 1
    with open(spec["result"], "w") as h:
        json.dump(out, h)
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--piece"]:
        sys.exit(_piece_main(sys.argv[2:]))
    if sys.argv[1:2] == ["--list"]:
        sys.exit(_list_main(sys.argv[2:]))
    sys.exit(main())
