"""factory_req -- the kit's pytest plugin for requirement-tagged tests and the pending list.

Every test proves a requirement and says which (method/spec-system.md):

    @pytest.mark.req("clock-t2-r1")                   a requirement this test proves
    @pytest.mark.req("clock-t2-r2", existing=True)    one the code already meets: passes from the start
    @pytest.mark.req("clock-t2-r3", run="owner")      needs root, a network or real data: skipped unless --run-owner

A repository's pending list, pending-requirements.txt at its root (the ini option pending_requirements moves it),
holds one requirement ID a line for each accepted test whose code has not landed; `#` starts a comment. The list is
never in a test, so a frozen test is never edited to change it.

- A listed test runs as strictly expected to fail: the suite stays green while the code is unwritten, and a listed
  test that starts passing fails the suite, so the code cannot land without its ID coming off.
- Pending is a property of the test (v16.8): under a listed ID, a test marked existing still runs and passes, so one
  requirement may carry adopted tests that pass and new tests that are pending (an adoption order).
- A line may name tests after its ID (v21.11), `clock-t2-r1 tests/test_clock.py::test_new`, apart by spaces: only those are
  pending under it, and the ID's other tests, accepted when it was first built, run and pass. A name is a test's node ID, or a
  class's or a file's for every test in it; one that names no test tagged with the ID is an error.
- A listed ID with no test behind it is an error, whatever paths the run names; only --req-partial, a trade's quick
  targeted run, makes it a note (the v10 review: naming `.` or `tests` switched it off). The inspector's runs and the
  repository's own test command never pass it. A test deselected with -k or -m still counts as there.
- A malformed or doubled line, a listed ID whose every test is marked existing (nothing under it is pending), and a
  bad marker are errors.
- The summary counts the tagged tests, the IDs and the pending ones, and names every untagged test.

Load it with `-p factory_req` and the kit's testing/ folder on PYTHONPATH. It runs in the agents' environments, so it
keeps to Python 3.10 and needs nothing but pytest.
"""
import os
import re

import pytest

LIST = "pending-requirements.txt"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+")
KEYWORDS = ("existing", "run")


def pytest_addoption(parser):
    group = parser.getgroup("factory_req", "requirement-tagged tests (the code factory)")
    group.addoption("--run-owner", action="store_true", default=False,
                    help='also run the tests marked run="owner": the ones that need root, a network or real data')
    group.addoption("--req-partial", action="store_true", default=False,
                    help="a partial run: a pending ID whose test was not collected is noted, not an error")
    parser.addini("pending_requirements", "the pending list, relative to the root directory", default=LIST)


def pytest_configure(config):
    config.addinivalue_line("markers", 'req(id, existing=False, run=None): the requirement this test proves')
    config._factory_req = {"tagged": 0, "ids": set(), "pending": [], "untagged": [], "unchecked": []}


WORD = re.compile(r"(?:\[.*?\](?=\s|$|\[)|[^\s#\[])+")     # a word of a line; a test's [case] may hold spaces and a #


def words_of(line):
    """A line's words, up to its comment."""
    words, at = [], 0
    while True:
        at += len(line[at:]) - len(line[at:].lstrip())
        found = WORD.match(line, at)
        if not found:
            return words + ([line[at:].strip()] if line[at:at + 1] == "[" else [])      # a [ never closed: no test's name
        words.append(found.group())
        at = found.end()


def read_pending(config):
    """-> (the list's path relative to the root, {its IDs in order: the tests its line names, or none for them all}).
    Raises pytest.UsageError on a bad line."""
    rel = config.getini("pending_requirements") or LIST
    path = os.path.join(str(config.rootpath), rel)
    if not os.path.isfile(path):
        return rel, {}
    ids, problems = {}, []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            words = words_of(line)
            if not words:
                continue
            text, tests = words[0], words[1:]
            if not ID.fullmatch(text):
                problems.append("%s:%d: %r is not a requirement ID (like clock-t2-r1)" % (rel, number, text))
            elif text in ids:
                problems.append("%s:%d: %s is listed twice" % (rel, number, text))
            elif not all(".py" in t for t in tests):
                problems.append("%s:%d: after its ID a line names tests, like tests/test_clock.py::test_new" % (rel, number))
            else:
                ids[text] = tests
    if problems:
        raise pytest.UsageError("\n".join(problems))
    return rel, ids


def requirements_of(item):
    """-> [(id, existing, run)] for the item's req markers; raises pytest.UsageError naming the test on a bad one."""
    found = []
    for mark in item.iter_markers("req"):
        unknown = sorted(set(mark.kwargs) - set(KEYWORDS))
        if len(mark.args) != 1 or not isinstance(mark.args[0], str) or not ID.fullmatch(mark.args[0]) or unknown:
            raise pytest.UsageError("%s: a req marker takes one requirement ID (like clock-t2-r1) and only %s; got %r %r"
                                    % (item.nodeid, " and ".join(KEYWORDS), mark.args, mark.kwargs))
        run = mark.kwargs.get("run")
        if run not in (None, "owner"):
            raise pytest.UsageError('%s: run= may only be "owner"; got %r' % (item.nodeid, run))
        found.append((mark.args[0], bool(mark.kwargs.get("existing", False)), run))
    return found


def names(test, nodeid):
    """Whether a listed name is this test's: its node ID, or that of what holds it (its file, class or cases)."""
    return nodeid == test or nodeid.startswith((test + "::", test + "["))


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    """Runs before -k and -m deselect anything, so every collected test counts."""
    state = config._factory_req
    rel, pending = read_pending(config)
    state["pending"] = list(pending)
    found = {(rid, test): False for rid, tests in pending.items() for test in tests}
    run_owner = config.getoption("run_owner")
    pending_tests = set()           # v16.8: the listed IDs with a test not marked existing
    for item in items:
        reqs = requirements_of(item)
        if not reqs:
            state["untagged"].append(item.nodeid)
            continue
        state["tagged"] += 1
        for rid, existing, run in reqs:
            state["ids"].add(rid)
            named = [t for t in pending.get(rid, ()) if names(t, item.nodeid)]
            found.update({(rid, t): True for t in named})
            # v16.8: pending per test; an adopted (existing) one passes; v21.11: so does one a line with names leaves out
            if rid in pending and not existing and (named or not pending[rid]):
                pending_tests.add(rid)
                item.add_marker(pytest.mark.xfail(strict=True, reason="pending: %s" % rid))
            if run == "owner" and not run_owner:
                item.add_marker(pytest.mark.skip(reason="run:: owner: %s needs the owner's run (--run-owner)" % rid))
    unfound = ["%s for %s" % (t, rid) for (rid, t), there in found.items() if not there and rid in state["ids"]]
    if unfound and config.getoption("req_partial"):
        state["unchecked"] = unfound
    elif unfound:
        raise pytest.UsageError("%s names %s, and no such test is tagged with it" % (rel, ", ".join(unfound)))
    only_existing = [rid for rid in pending if rid in state["ids"] and rid not in pending_tests
                     and not any(not there for (r, _), there in found.items() if r == rid)]
    if only_existing:
        raise pytest.UsageError("%s lists %s, but every test of it is marked existing: nothing under it is pending, "
                                "so it comes off the list" % (rel, ", ".join(only_existing)))
    missing = [rid for rid in pending if rid not in state["ids"]]
    if missing and config.getoption("req_partial"):
        state["unchecked"] = state["unchecked"] + missing
    elif missing:
        raise pytest.UsageError("%s lists %s with no test behind it: a pending ID needs its test, or comes off the list"
                                % (rel, ", ".join(missing)))


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    state = getattr(config, "_factory_req", None)
    if state is None:
        return
    write = terminalreporter.write_line
    terminalreporter.section("requirements")
    write("requirements: %d tagged tests, %d IDs, %d pending, %d untagged"
          % (state["tagged"], len(state["ids"]), len(state["pending"]), len(state["untagged"])))
    for nodeid in state["untagged"]:
        write("untagged: %s" % nodeid)
    if state["unchecked"]:
        write("not checked (a partial run, --req-partial): %s" % ", ".join(state["unchecked"]))
