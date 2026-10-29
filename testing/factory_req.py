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
- A listed ID with no test behind it is an error, unless the run was narrowed to some paths (then it is reported as
  not checked). A test deselected with -k or -m still counts as there.
- A malformed or doubled line, a listed requirement marked existing, and a bad marker are errors.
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
    parser.addini("pending_requirements", "the pending list, relative to the root directory", default=LIST)


def pytest_configure(config):
    config.addinivalue_line("markers", 'req(id, existing=False, run=None): the requirement this test proves')
    config._factory_req = {"tagged": 0, "ids": set(), "pending": [], "untagged": [], "unchecked": []}


def read_pending(config):
    """-> (the list's path relative to the root, its IDs in order). Raises pytest.UsageError on a bad line."""
    rel = config.getini("pending_requirements") or LIST
    path = os.path.join(str(config.rootpath), rel)
    if not os.path.isfile(path):
        return rel, []
    ids, problems = [], []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            text = line.split("#", 1)[0].strip()
            if not text:
                continue
            if not ID.fullmatch(text):
                problems.append("%s:%d: %r is not a requirement ID (like clock-t2-r1)" % (rel, number, text))
            elif text in ids:
                problems.append("%s:%d: %s is listed twice" % (rel, number, text))
            else:
                ids.append(text)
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


def narrowed(config):
    """True when the run was given paths: then not every test was collected, and a missing ID cannot be judged."""
    source = getattr(config, "args_source", None)
    kind = getattr(getattr(pytest, "Config", None), "ArgsSource", None)
    if source is not None and kind is not None:
        return source == kind.ARGS
    return any(not arg.startswith("-") for arg in config.invocation_params.args)


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    """Runs before -k and -m deselect anything, so every collected test counts."""
    state = config._factory_req
    rel, pending = read_pending(config)
    state["pending"] = pending
    listed = set(pending)
    run_owner = config.getoption("run_owner")
    for item in items:
        reqs = requirements_of(item)
        if not reqs:
            state["untagged"].append(item.nodeid)
            continue
        state["tagged"] += 1
        for rid, existing, run in reqs:
            state["ids"].add(rid)
            if rid in listed:
                if existing:
                    raise pytest.UsageError("%s: %s is listed in %s but marked existing: an existing requirement passes "
                                            "from the start and is never pending" % (item.nodeid, rid, rel))
                item.add_marker(pytest.mark.xfail(strict=True, reason="pending: %s" % rid))
            if run == "owner" and not run_owner:
                item.add_marker(pytest.mark.skip(reason="run:: owner: %s needs the owner's run (--run-owner)" % rid))
    missing = [rid for rid in pending if rid not in state["ids"]]
    if missing and narrowed(config):
        state["unchecked"] = missing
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
        write("not checked (the run was narrowed to some paths): %s" % ", ".join(state["unchecked"]))
