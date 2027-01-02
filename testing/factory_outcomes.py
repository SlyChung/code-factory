"""factory_outcomes -- the kit's pytest plugin that writes down how each test of a run ended, with the tags it carries.

Taking in a project under way (bin/takein.py) runs every space's suite once. The kit loads this beside whatever the space's own
command loads (PYTEST_PLUGINS) and reads what it wrote at $KIT_OUTCOMES.<process>, a line as each test ends, so a run that is stopped
has said what it did: {"root": <pytest's own folder>, "test": <node ID>, "tags": [...], "how": "left" | "passed" | "failed" | "skipped" | "pending",
"file": <its file>, "at": <the file and the name it is written under, a base class's perhaps>},
a test's worst line the one that counts ("left": it has a tag, and pytest found it and has not run it, for whatever reason); first {"root", "began": true}, and last {"root", "ended": <pytest's own exit>}. Under pytest-xdist each worker writes a file, and the process that leads them its end alone. It changes nothing of the run. Python 3.10, pytest alone.
"""
import inspect
import json
import os

import pytest

FOUND = {}
WORST = (None, "passed", "skipped", "pending", "failed")
ROOT = [""]
PATH = os.environ.get("KIT_OUTCOMES")
WRITE, OPEN, DUMPS = os.write, os.open, json.dumps          # as they were before any test: a test may put its own in their place while it runs
FILE, MINE, HOW = [None], [None], os.O_WRONLY | os.O_CREAT | os.O_APPEND


def named(here):
    """Its name among those a pytest begun from now on loads (PYTEST_PLUGINS): there between two runs of one process, and not while one goes on,
    as a pytest that is begun meanwhile may have a path of its own and not find it."""
    others = [p for p in os.environ.get("PYTEST_PLUGINS", "").split(",") if p and p != "factory_outcomes"]
    os.environ.pop("PYTEST_PLUGINS", None)
    if here or others:
        os.environ["PYTEST_PLUGINS"] = ",".join(["factory_outcomes"] * here + others)


named(False)
if PATH:                                         # that it was here at all: a conftest.py that raises ends pytest before its configuration
    os.close(OPEN("%s.%d" % (PATH, os.getpid()), HOW, 0o600))


def pytest_unconfigure():
    named(bool(PATH))


def pytest_configure(config):
    named(False)
    ROOT[0] = os.path.realpath(str(config.rootpath))
    if PATH:
        MINE[0] = "%s.%d" % (PATH, os.getpid())
        FILE[0] = OPEN(MINE[0], HOW, 0o600)
        write({"began": True})


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    """Every test with a tag that pytest found, before anything leaves one out."""
    for item in items:
        got = about(item)
        if got["tags"]:
            write(dict(got, test=item.nodeid, how="left"))


def about(item):
    return {"tags": sorted({m.args[0] for m in item.iter_markers("req") if m.args and isinstance(m.args[0], str)}), "how": None,
            "file": os.path.realpath(str(getattr(item, "path", None) or item.fspath)), "at": written(item)}


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol(item):
    """The test's tags, by the name its reports have. A pytest that a test starts is the test's own: it is not told of this plugin."""
    FOUND[item.nodeid] = about(item)
    CALLED.discard(item.nodeid)                  # of an earlier run in this process
    os.environ.pop("KIT_OUTCOMES", None)
    yield
    if PATH:
        os.environ["KIT_OUTCOMES"] = PATH


def written(item):
    """[the file, the name] a test's function is written under, its class before it (`Base::test_x`), or None."""
    f = inspect.unwrap(getattr(item, "function", None) or (lambda: None))
    code = getattr(f, "__code__", None)
    inside = getattr(f, "__qualname__", "").rsplit("<locals>.", 1)[-1].split(".")[:-1]
    return [os.path.realpath(code.co_filename), "::".join(inside + [code.co_name])] if code and hasattr(item, "function") else None


CALLED = set()                                   # the tests whose own part passed


def pytest_runtest_logreport(report):
    got = FOUND.get(report.nodeid)
    if got is None:                              # pytest-xdist's own process hears of what its workers run, and they say it themselves
        return
    if hasattr(report, "wasxfail"):
        how = "pending"                          # one that was to fail, whether it did or not: it proves nothing
    elif report.failed:
        how = "failed"
    elif report.skipped:
        how = "skipped"
    else:
        part = hasattr(report, "context")        # a subtest's own (pytest 9, pytest-subtests): the test itself goes on
        if report.when == "call" and not part:
            CALLED.add(report.nodeid)
        how = "passed" if report.when == "teardown" and report.nodeid in CALLED else None          # not before its clean-up is over: that may end the run
    if WORST.index(how) > WORST.index(got["how"]):          # a test is no better than the worst of its parts
        got["how"] = how
        write(dict(got, test=report.nodeid))


def pytest_sessionfinish(exitstatus):
    write({"ended": int(exitstatus)})


def write(line):
    """One line, whole, into this process's own file: a command may run pytest more than once."""
    if FILE[0] is None:
        return
    data = (DUMPS(dict(line, root=ROOT[0])) + "\n").encode("utf-8")
    try:
        WRITE(FILE[0], data)
    except OSError:                              # a test closed what it did not open
        FILE[0] = OPEN(MINE[0], HOW, 0o600)
        WRITE(FILE[0], data)
