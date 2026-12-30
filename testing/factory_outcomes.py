"""factory_outcomes -- the kit's pytest plugin that writes down how each test of a run ended, with the tags it carries.

Taking in a project under way (bin/takein.py) runs every space's suite once. The kit loads this beside whatever the space's own
command loads (PYTEST_ADDOPTS) and reads what it wrote: {"root": <pytest's own folder>, "tests": {<node ID>: {"tags": [...], "how":
"passed" | "failed" | "skipped" | "pending"}}} at $FACTORY_OUTCOMES.<process>. Under pytest-xdist each worker writes a file too, which has
the tags. It changes nothing of the run. Python 3.10, pytest alone.
"""
import json
import os

import pytest

FOUND = {}
PATH = os.environ.get("FACTORY_OUTCOMES")
OURS = ("FACTORY_OUTCOMES", "PYTEST_ADDOPTS")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items):
    for item in items:
        FOUND[item.nodeid] = {"tags": sorted({m.args[0] for m in item.iter_markers("req") if m.args and isinstance(m.args[0], str)}), "how": None}


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol():
    """A pytest that a test starts is the test's own: it is not told of this plugin."""
    kept = {k: os.environ.pop(k) for k in OURS if k in os.environ}
    yield
    os.environ.update(kept)


def pytest_runtest_logreport(report):
    got = FOUND.setdefault(report.nodeid, {"tags": [], "how": None})
    if hasattr(report, "wasxfail"):
        how = "pending"                          # one that was to fail, whether it did or not: it proves nothing
    elif report.failed:
        how = "failed"
    elif report.skipped:
        how = "skipped"
    else:
        how = "passed" if report.passed and report.when == "call" else None
    if how and got["how"] != "failed":
        got["how"] = how


def pytest_sessionfinish(session):
    if PATH:
        with open("%s.%d" % (PATH, os.getpid()), "w", encoding="utf-8") as h:       # a command may run pytest more than once
            json.dump({"root": os.path.realpath(session.config.rootpath), "tests": {t: g for t, g in FOUND.items() if g["how"]}}, h)
