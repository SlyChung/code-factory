#!/usr/bin/env python3
"""run_tests.py: the kit's six suites, by one command, in parallel; one result.

    python3 run_tests.py                     # every suite, as many workers as the machine has cores
    python3 run_tests.py --workers 2         # two at a time; --max-workers caps the default instead
    python3 run_tests.py --suite fence       # one suite (kit, bin, fence, monitor, pages, mod); repeatable
    python3 run_tests.py --file bin/tests/test_v20_day.py   # one test file, in every suite that holds it
    python3 run_tests.py --failed            # only the pieces that failed in the last run
    python3 run_tests.py --serial            # each suite whole, one after another, as before this command
    python3 run_tests.py --changed v22-dev   # a quick run: what covers the changes since that commit, and a small core
    python3 run_tests.py --record            # as asked, then write the times into tests/durations.json

The Python suites (kit, bin, monitor) are cut into pieces: a test file each, or a test class each where a file is long
(SPLIT_AT seconds, from the recorded durations). Every piece runs in its own process, started through
tests/run_detached.py as every suite is, with a temporary folder of its own (TMPDIR and TMUX_TMPDIR point into it),
longest first. The write fence's suite is cut into its groups; the two node suites run whole, each one piece. A piece
fails if a test in it fails or errors, if it passes its time limit, or if it cannot be started or loaded; then so does
the command.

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

v22.1 (K1): the fence's suite names its groups and how many checks they make (run_suite.py --list); each group is a piece,
and a run of all of them whose checks do not add up to that number fails.

v22.1 (K6): --changed <base> is a quick run. It takes the files that differ from where this branch left <base>, committed
or not, and runs the test files that cover them (`covering`) and CORE. A file nothing is known to cover makes it run
everything, saying which. A quick run's result says `quick`, names every test file it left out, and its `passed` is false
whatever it found: `quick_passed` says how it went, and its exit code. --failed after a quick run is still a quick run.

v22.1 (K7): a test file over LINE seconds fails the run unless LONG names it with its reason: by its recorded time, or by
the time it took once that passes the line by SLOW_FACTOR and by however much slower than recorded the whole run was. The
result gives the work's total, the ten slowest files, and the change since the recorded times.

Standard library only. Refuses to run as root: fleet-seal's tests fail by design as root.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] in (["--piece"], ["--list"]):
    sys.path[0] = ""          # as `python -m unittest` does: the suite's working folder, not this file's, is importable

import argparse
import collections
import contextlib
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
SPLIT_AT = 15.0                          # a test file recorded at this many seconds or more runs one class a piece
LIMIT = 2400.0                           # seconds a piece with no recorded time may take (a day class ~565 s)
SERIAL_LIMIT = 10800.0                   # ... under --serial, where a piece is a whole suite
# v20.2 (K9): a piece is stopped for hanging, not for a slow machine. One with a recorded time may take FACTOR times it,
# and never less than FLOOR: a six-second piece that hangs is stopped in five minutes, a 500-second one at 3,000.
FLOOR = 300.0
FACTOR = 6.0                             # one CI runner took 2.1 times this machine's time on a day class
SLOW_FACTOR = 2.0                        # a piece that passes in more than this many times its recorded time ...
SLOW_MIN = 60.0                          # ... and at least this many seconds is reported slow, and still passes
LINE = 30.0                              # v22.1 (K7): a test file recorded over this many seconds fails the run ...
# ... unless it is named here with why it takes as long as it does. The seconds are those of a 4-core machine, 2026-12-24.
LONG = {
    "bin/tests/test_v20_day.py": "500: the simulated day, three times over; its length is what it tests",
    "bin/tests/test_v21_8_launch.py": "430: some 60 real starts of factory-up in a real tmux, each waited for until claude is up",
    "bin/tests/test_v20_wayback.py": "128: an install killed after each of its steps, taken back and made again",
    "bin/tests/test_v20_3_typist.py": "82: lines typed into a real tmux, fifty in a row among them, each waited for",
    "bin/tests/test_v19_catchup.py": "80: whole installs over several releases, and a real factory-up",
    "bin/tests/test_v21_5_fill.py": "80: a hundred turns of the watcher and more, one at a time",
    "bin/tests/test_factory_up.py": "56: 51 real runs of factory-up, which waits between its steps",
    "bin/tests/test_v21_7_placelog.py": "50: some hundred turns of the watcher with its record",
    "bin/tests/test_v21_6_usage_check.py": "45: checks sent through the watcher's loop, each a session's answer",
    "tests/test_v20_2_test_command.py": "42: whole suites at the longest folder name allowed, and limits waited out",
    "bin/tests/test_v20_review48_second.py": "42: installs broken part way and made again",
    "bin/tests/test_fleetkit.py": "41: 124 real runs of the installer",
    "hooks/read_fence/tests/test_read_fence.py": "39: the hook as a session runs it, a process a command",
    "tests/test_run_tests.py": "36: real runs of this file on small suites, some hung or interrupted",
    "bin/tests/test_factory_up_mcp.py": "32: real runs of factory-up with the factory's server",
    "tests/test_ci_without_secret.py": "32: every commit of the history read once, as CI does",
}
SLOWEST = 10                             # how many of the slowest test files a result names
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
# v22.1 (K6): what a quick run always runs: a few seconds of each part.
CORE = ("tests/test_agents.py", "bin/tests/test_v19_1_commands.py", "bin/tests/test_factory_cli.py",
        "monitor/tests/test_collector_http.py")
# ... and what covers a file besides the tests that name it: the tests that read every file of a folder. Each folder here
# that holds the file counts. A folder not here is covered only by name.
KIT_PAGES = ("tests/test_agents.py", "tests/test_method_mail.py", "tests/test_v19_2_templates.py", "tests/test_v19_7_step2.py",
             "tests/test_v20_names.py")
EVERY_DOOR = ("bin/tests/test_v20_halt_door.py",)
TEST_FILES = ("tests/test_test_names.py", "tests/test_v22_1_fast_tests.py")
COVERS = {
    "agents": KIT_PAGES + ("bin/tests/test_v19_6_probe.py",),
    "method": KIT_PAGES,
    "mail": KIT_PAGES,
    "examples": ("tests/test_v20_names.py", "tests/test_toy_factory.py"),
    "docs": ("tests/test_agents.py", "tests/test_public_docs.py"),
    "bin/letters": ("bin/tests/test_letter_time.py", "bin/tests/test_v2_0_0_merging.py"),
    "upgrades": ("bin/tests/test_v2_0_0_versions.py", "bin/tests/test_v20_install.py"),
    "run_tests.py": ("tests/test_run_tests.py", "tests/test_v20_2_test_command.py", "tests/test_v22_1_fast_tests.py"),
    ".github": ("tests/test_v22_1_fast_tests.py",),
}
# ... and the tests that hold one rule over all of a code folder: they run beside what covers a file there, and alone they
# do not cover it.
RULES = {
    "bin": EVERY_DOOR + ("bin/tests/test_v20_halt_clocks.py", "bin/tests/test_v20_health.py",
                         "bin/tests/test_v20_one_turn.py", "bin/tests/test_v19_2_orchestrator.py"),
    "hooks": EVERY_DOOR,
    "factory_mcp": EVERY_DOOR,
    "monitor": EVERY_DOOR + ("monitor/tests/test_v20_public_port.py",),
}
# ... and the test files whose text names files of the kit as examples, so that a name in it says nothing.
EXAMPLES = ("tests/test_v22_1_fast_tests.py",)
# ... and the suites that run whole for a folder's files: the longest folder that holds the file is the one that counts.
WHOLE_FOR = {"hooks/write_fence": ("fence",), "monitor/static": ("pages",), "monitor/tests": (), "monitor/mod": ("mod",),
             "hooks/factory_config.py": ("fence",)}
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


def load_durations(root, files=(SEED, os.path.join(STATE, "durations.json"))):
    """-> {piece: seconds}: the committed times, and over them this machine's own of its last runs."""
    out = {}
    for path in (os.path.join(root, f) for f in files):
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


def fence_listing(root, python):
    """v22.1 (K1): -> the fence suite's own list of its groups and how many checks they make together, or None from a
    suite that gives none (it runs whole then: nothing is left out)."""
    argv = [a.replace("{python}", python) for a in SUITES["fence"]["argv"]]
    try:
        r = subprocess.run(argv + ["--list"], cwd=root, env=clean_env(os.environ), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=60)
        said = json.loads(r.stdout)
        groups, checks = said["groups"], said["checks"]
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not groups or len(set(groups)) != len(groups) or not isinstance(checks, int):
        return None
    return {"groups": groups, "checks": checks}


def fence_pieces(root, python, listing, durations):
    argv = [a.replace("{python}", python) for a in SUITES["fence"]["argv"]]
    out = []
    for group in listing["groups"]:
        name = "fence:" + group
        own = durations.get(name)
        out.append(Piece("fence", name, root, argv=argv + ["--group", group], estimate=5.0 if own is None else own,
                         reader=read_fence, recorded=own))
    return out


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
# v22.1 (K6): what covers a change.

def test_file(piece):
    """-> the test file a piece runs, relative to the root: a class's file, a fence group's suite, a node suite's name."""
    return piece.name.split(":", 1)[1].split("::")[0] if piece.spec is not None else piece.suite + ":"


def changed_since(root, base):
    """-> (the files that differ from where this branch left base, committed or not, and the new ones; why they cannot
    be told). One of the two is None."""
    def git(*args):
        r = subprocess.run(["git", "-C", root, "-c", "core.quotePath=false"] + list(args), capture_output=True, text=True)
        if r.returncode != 0:
            raise OSError((r.stderr.strip().splitlines() or ["git %s failed" % args[0]])[0][:300])
        return r.stdout
    try:
        left = git("merge-base", "--end-of-options", base, "HEAD").strip()
        # a rename is its old name and its new one: what covered the old name is run too
        names = git("diff", "--name-only", "--no-renames", "-z", left).split("\0")
        names += git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
    except OSError as error:
        return None, "what changed since %s cannot be told: %s" % (base, error)
    return sorted({n for n in names if n}), None


def read_tests(root):
    """-> {path relative to the root: text} of every Python file in the folders the suites' tests live in."""
    out = {}
    for top in ("tests", "bin/tests", "monitor/tests", "hooks"):
        for d, dirs, names in os.walk(os.path.join(root, top)):
            dirs[:] = [n for n in dirs if n not in ("__pycache__", "node_modules", "fixtures")]
            for n in names:
                if n.endswith(".py") and "tests" in rel(root, d).split(os.sep):
                    with open(os.path.join(d, n), encoding="utf-8", errors="replace") as h:
                        out[rel(root, os.path.join(d, n)).replace(os.sep, "/")] = h.read()
    return out


def outside_python(root):
    """-> [(suite, text)] of what names or loads the kit's files for a suite that runs whole: the
    fence's own files, and the node suites' tests."""
    out = []
    for suite, pattern in (("fence", "hooks/write_fence/*.py"), ("fence", "hooks/write_fence/tests/run_suite.py"),
                           ("pages", "monitor/tests/*.test.js"), ("mod", "monitor/mod/test/*.test.js")):
        for f in sorted(glob.glob(os.path.join(root, pattern))):
            with open(f, encoding="utf-8", errors="replace") as h:
                out.append((suite, h.read()))
    return out


def importers(texts, path):
    """-> path and every test-folder file that imports it, or imports one that does."""
    found, queue = set(), [path]
    while queue:
        p = queue.pop()
        if p in found:
            continue
        found.add(p)
        stem = os.path.basename(p)[:-3]
        queue += [q for q, text in texts.items() if q not in found and imports(text, stem)]
    return found


def imports(text, module):
    """-> whether a test's text imports the module, from its own folder or from tests."""
    return module in text and re.search(
        r"""^\s*(?:import\s+(?:[\w., ]+,\s*)?(?:tests\.)?%s\b|from\s+(?:tests\.)?%s\s+import\b)"""
        r"""|\b(?:__import__|import_module)\(["'](?:tests\.)?%s["']""" % ((re.escape(module),) * 3),
        text, re.M) is not None


def names_it(path, alone):
    """-> a pattern for a test's text that names a file of the kit: its path, its last folder and name as a path or as
    os.path.join's arguments, its name when no other file has it, and a module's name where it is imported or used."""
    parts = path.split("/")
    sep = r"""(?:/|["'],\s*["'])"""
    ways = [sep.join(re.escape(p) for p in parts[-2:])]
    if alone or len(parts) == 1:
        ways.append(r"(?<![\w.-])%s(?![\w-])" % re.escape(parts[-1]))
    stem, ext = os.path.splitext(parts[-1])
    if ext == ".py" and stem != "__init__":
        ways += [r"\b(?:import|from)\s[^\n#]*\b%s\b" % re.escape(stem), r"\b%s\.py\b" % re.escape(stem),
                 r"\b%s\.[A-Za-z_]\w*\(" % re.escape(stem)]
    return re.compile("|".join(ways))


def covering(root, changed, tests, texts=None, tracked=None):
    """-> ({test file or "suite:": why it is run}, why everything must run or None). tests: every test file there is."""
    texts = read_tests(root) if texts is None else texts
    if tracked is None:
        r = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True)
        tracked = r.stdout.split("\n")
    count = collections.Counter(os.path.basename(p) for p in tracked)
    others = outside_python(root)
    run = {}
    for path in changed:
        got, in_tests = set(), "tests" in path.split("/")[:-1]
        top = max((f for f in WHOLE_FOR if path == f or path.startswith(f + "/")), key=len, default=None)
        got |= {s + ":" for s in WHOLE_FOR.get(top, ())}
        if path.startswith("monitor/tests/") and path.endswith((".js", ".mjs", ".cjs")):
            got.add("pages:")
        says = names_it(path, count[os.path.basename(path)] <= 1)
        stem = os.path.splitext(os.path.basename(path))[0]            # every way of naming the file holds it
        got |= {suite + ":" for suite, text in others if stem in text and says.search(text)}
        named = {t for t in texts if t != path and t not in EXAMPLES and stem in texts[t] and says.search(texts[t])}
        got |= named & tests                           # ... and what is built on a helper that names it
        got |= {q for t in sorted(named - tests) for q in importers(texts, t)} & tests
        if path.endswith(".py"):                       # a fixture that imports the file is used by other files too
            got |= {q for t in sorted(got) if imports(texts.get(t, ""), stem) for q in importers(texts, t)} & tests
        if in_tests and path.endswith(".py"):
            got |= importers(texts, path) & tests
            if not got and path in texts and path not in tests:
                return run, "no test file is known to use %s" % path
            if path not in texts:                      # a test file taken away covers nothing any more
                got |= set(CORE) & tests
        if in_tests:
            got |= set(TEST_FILES) & tests if got else set()          # beside what covers it: they read every name and time
        else:
            got |= {t for f, them in COVERS.items() if path == f or path.startswith(f + "/") for t in them} & tests
        if not got:
            return run, "nothing is known to cover %s" % path
        if not in_tests:
            got |= set(RULES.get(path.split("/")[0], ())) & tests
        for t in got:
            run.setdefault(t, path)
    for t in CORE:
        if t in tests:
            run.setdefault(t, "the core")
    return run, None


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


def clear(folder):
    """Remove a scratch folder, with the read-only folders a test left in it (v2.0.0: a built version of an environment is one)."""
    for at, dirs, _files in os.walk(folder):         # it follows no link; a folder is opened up before it is listed
        for name in [at] + [os.path.join(at, d) for d in dirs]:
            if not os.path.islink(name):
                try:
                    os.chmod(name, 0o700)
                except OSError:
                    pass
    shutil.rmtree(folder, ignore_errors=True)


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
        clear(tmp)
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
            clear(self.base)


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


def by_file(pieces, committed):
    """v22.1 (K7): -> {test file (a fence group's or a node suite's piece by its own name): (its suite, the seconds its
    pieces took, the seconds committed for it in tests/durations.json or None, whether every one of them passed)}.
    Never against this machine's own times (.test-run): a slow one would then be over the line at its second run."""
    out, times = {}, collections.defaultdict(float)
    for name, seconds in committed.items():
        times[name.split("::")[0]] += seconds
    for p in pieces:
        name = p.name.split("::")[0]
        suite, took, _, ok = out.get(name, (p.suite, 0.0, None, True))
        out[name] = (suite, took + p.seconds, times.get(name), ok and p.status == "ok")
    return out


def compared(files, but=None):
    """-> (the seconds the files that passed and have a committed time took, the seconds committed for them)."""
    both = [(took, recorded) for n, (_, took, recorded, ok) in files.items() if ok and recorded is not None and n != but]
    return sum(t for t, _ in both), sum(r for _, r in both)


def slowness(files, but=None):
    """-> how many times its recorded time this run's work took, never under 1: a busy machine is slow at everything.
    but: the file judged, which does not excuse itself."""
    took, recorded = compared(files, but)
    return max(1.0, took / recorded) if recorded else 1.0


def over_the_line(files, long=None, record=False):
    """v22.1 (K7): files: by_file's. -> [(piece name, its suite, what is wrong)] for each test file over LINE that LONG
    does not name. record: the times just taken are the ones to be committed, and are judged in the old ones' place."""
    long = LONG if long is None else long
    out = []
    for name, (suite, took, recorded, ok) in sorted(files.items()):
        if not ok or name.split(":", 1)[1] in long:
            continue
        said = None
        allowed = LINE * SLOW_FACTOR * slowness(files, name)
        if record:
            if took > LINE:
                said = "%s took %.0fs, over the %.0fs a test file may take, so no time is recorded" % (name, took, LINE)
        elif recorded is not None and recorded > LINE:
            said = "%s is recorded at %.0fs, over the %.0fs a test file may take" % (name, recorded, LINE)
        elif took > allowed:
            said = ("%s took %.0fs, over the %.0fs a test file may take and the %.0fs this run allowed for a slow machine"
                    % (name, took, LINE, allowed))
        if said:
            out.append((name, suite, said + ": make it faster, cut it in two, or name it in run_tests.py's LONG with its "
                        "reason"))
    return out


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


def record_durations(root, pieces, everything):
    """v22.1 (K7): write what these pieces took into tests/durations.json (--record). A run of everything leaves only
    what it ran; a narrower one changes its own files' lines and no other."""
    path = os.path.join(root, SEED)
    old = {}
    if not everything:
        with contextlib.suppress(OSError, ValueError), open(path) as h:
            old = json.load(h)
    ran = {p.name.split("::")[0] for p in pieces}
    new = {k: v for k, v in old.items() if k.split("::")[0] not in ran}
    new.update((p.name, round(p.seconds, 1)) for p in pieces)
    write_result(path, dict(sorted(new.items())))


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
    ap.add_argument("--changed", metavar="BASE", help="a quick run: what covers the changes since BASE, and a small core")
    ap.add_argument("--record", action="store_true", help="write the times into tests/durations.json, if the run passes")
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
    if args.changed:
        head["selection"]["changed"] = args.changed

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
    last_failed = was_quick = None
    if args.failed:                                  # read before the marker below takes the last result's place
        try:
            with open(result_path) as h:
                last = json.load(h)
            if last.get("state") == "running":
                return refuse("the last run did not finish (%s says running): no result to take the failed pieces "
                              "from" % result_path)
            was_quick = last.get("quick")            # what it left out is still not run
            last_failed = {p["name"] for p in last["pieces"] if p["status"] != "ok"} | set(last.get("over_the_line", []))
            # review 2 (finding 1): a suite that failed as a suite is picked again whole, and judged again
            last_failed |= {s + ":whole" for s in last.get("suites_failed", [])}
            last_failed |= {f["suite"] + ":whole" for f in last.get("failures", [])
                            if f.get("id") == f.get("suite") == f.get("piece")}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return refuse("no last run to read (%s)" % result_path)
    write_result(result_path, head)                  # v20.1 (K1): from here until the end, the file says running
    head["commit"] = commit(root)
    if args.changed and (args.serial or args.file or args.failed or args.suite):
        return refuse("--changed picks what runs: it goes with none of --suite, --file, --failed and --serial")
    if args.record and (args.serial or args.failed):
        return refuse("--record goes with neither --serial nor --failed: they do not time each test file")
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
    pieces, problems, fence_checks = [], [], None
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
                continue
            groups = fence_listing(root, args.python) if SUITES[s]["kind"] == "fence" and not args.serial else None
            if groups:
                fence_checks = groups["checks"]
                pieces += fence_pieces(root, args.python, groups, durations)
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
    planned, fence_planned = len(pieces), sum(p.suite == "fence" for p in pieces)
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
    quick = was_quick
    if args.changed:
        changed, unknown = changed_since(root, args.changed)
        run_these = {}
        if unknown is None:
            run_these, unknown = covering(root, changed, {test_file(p) for p in pieces if p.spec is not None})
        if unknown is not None:
            print("run_tests.py: --changed %s: everything runs: %s" % (args.changed, unknown), file=out, flush=True)
        else:
            left_out = sorted({p.name.split("::")[0] for p in pieces if test_file(p) not in run_these})
            pieces = [p for p in pieces if test_file(p) in run_these]
            if left_out:                             # nothing left out is a run of everything, and says so
                quick = {"base": args.changed, "changed": changed, "ran": run_these, "left_out": left_out}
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
        fence_run = [p for p in pieces if p.suite == "fence" and p.result]
        if fence_checks is not None and len(fence_run) == fence_planned > 0 and per["fence"]["run"] != fence_checks:
            per["fence"]["errors"] += 1
            failures.append({"suite": "fence", "piece": "fence", "id": "fence", "traceback":
                             "the fence's pieces made %d checks and its suite names %d" % (per["fence"]["run"],
                                                                                         fence_checks)})
            suites_failed.append("fence")
    files = by_file(pieces, load_durations(root, (SEED,)))
    over = [] if interrupted or args.serial else over_the_line(files, record=args.record)
    for name, suite, said in over:
        per[suite]["errors"] += 1
        failures.append({"suite": suite, "piece": name, "id": said, "traceback": said})
    longest = max(pieces, key=lambda p: p.seconds, default=None)
    bad = failures or unallowed or any(p.status != "ok" for p in pieces)
    code = 130 if interrupted else (1 if bad else 0)
    doc = dict(head, state="interrupted" if interrupted else "finished", exit_code=code, passed=code == 0 and not quick,
               finished=now_iso())
    if quick:                                    # v22.1 (K6): never read as a full pass, whatever reads `passed`
        doc.update(quick=quick, quick_passed=code == 0)
    timed, recorded = compared(files)
    work = {"seconds": round(sum(p.seconds for p in pieces), 1), "recorded": round(recorded, 1),
            "of_which_recorded": round(timed, 1),
            "not_recorded": sorted(n for n, f in files.items() if f[2] is None)}
    slowest = [{"file": n, "seconds": round(f[1], 1), "recorded": f[2] if f[2] is None else round(f[2], 1)}
               for n, f in sorted(files.items(), key=lambda i: -i[1][1])[:SLOWEST]]
    doc.update({"commit": commit(root), "mode": mode, "workers": workers, "wall_seconds": round(wall, 1),
                "python": args.python, "suites": per, "skips": skips, "failures": failures,
                "alone": [{"piece": p.name, "reason": p.alone} for p in pieces if p.alone] or
                         [{"pattern": k, "reason": v} for k, v in ALONE.items()],
                "longest_piece": {"name": longest.name, "seconds": round(longest.seconds, 1)} if longest else None,
                "pieces": [{"name": p.name, "suite": p.suite, "status": p.status or "not run",
                            "seconds": round(p.seconds, 1), "limit": p.limit} for p in pieces],
                "slow": [{"piece": p.name, "seconds": round(p.seconds, 1), "recorded": p.recorded, "limit": p.limit}
                         for p in pieces if p.status == "ok" and is_slow(p)],
                "work": work, "slowest": slowest, "over_the_line": [o[0] for o in over],
                "suites_failed": suites_failed,          # review 2 (finding 1): --failed picks these again
                "interrupted": interrupted})
    write_result(result_path, doc)
    if not interrupted:
        save_durations(root, pieces)
        if args.record and code == 0:
            record_durations(root, pieces, everything=len(pieces) == planned and not args.suite)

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
    since = (" (%+.0f%% on the recorded %.0fs)" % (100.0 * (work["of_which_recorded"] / work["recorded"] - 1),
                                                   work["recorded"])) if work["recorded"] else ""
    print("work: %.0fs in %d test files%s; %d with no recorded time%s" % (
        work["seconds"], len(files), since, len(work["not_recorded"]),
        ": " + ", ".join(work["not_recorded"][:5]) + (" ..." if len(work["not_recorded"]) > 5 else "")
        if work["not_recorded"] else ""), file=out)
    print("slowest: %s" % ", ".join("%s %.0fs" % (r["file"], r["seconds"]) for r in slowest), file=out)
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
    if quick:
        print("quick run since %s: %d changed files; %d test files left out: %s" % (
            quick["base"], len(quick["changed"]), len(quick["left_out"]), ", ".join(quick["left_out"])), file=out)
        print("quick: %s; not a full run, so not passed" % ("clear" if code == 0 else "failed"), file=out)
    else:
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
