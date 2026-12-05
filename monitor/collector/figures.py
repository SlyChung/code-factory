"""figures.py -- v18.7 (K3): the dashboard's figures in one owner file, for the factory's MCP server. Standard library.

Each poll the collector takes its documents at one moment, from its own sources (the snapshot, Health, Efficiency, the
Board, the Roadmap, the Design screen, the routes), strips every letter's body, every request's command, and everything
of devices, sign-in and pairing, and writes them whole to <tools_dir>/monitor/figures.json (0600; the read hook refuses
every agent). factory_mcp/figures_tools.py answers its small tools from it. A source that is off, or fails, is None.
"""
import json
import os
import sys
import tempfile
import time

# keys dropped wherever they are: a letter's body, a request's command, devices, sign-in, pairing, and what the
# dashboard holds only for its own buttons
STRIP = frozenset(("body_md", "body", "block", "command", "devices", "pairing", "data_stack", "reply", "here", "token",
                   "secret", "cookie", "login", "code_hash", "hash"))


def strip(value):
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in STRIP}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


def _doc(got):
    """A (status, body) pair's body when the status is 200; None otherwise."""
    if isinstance(got, tuple) and len(got) == 2:
        return got[1] if got[0] == 200 else None
    return got


def _work_of(got):
    """The work document; when it was not built, its reason, so a tool can say why it has no rows (the review of #47,
    10d)."""
    if isinstance(got, tuple) and len(got) == 2 and got[0] != 200:
        return {"error": (got[1] or {}).get("error") or "the work document was not built (%s)" % got[0]}
    return _doc(got)


SLOW = 1.0         # the review of #40, item 9: a source that takes longer than this, in seconds,
REPEAT = 30        # is taken again only after this many times its cost
MOST = 900         # and at most this many seconds after its last take


def wait_for(cost):
    """Seconds before a source that cost `cost` seconds is taken again: none for a fast one."""
    return 0 if cost <= SLOW else min(MOST, REPEAT * cost)


def gather(app, now=None, extra=None, state=None, timer=time.monotonic, base=True):
    """{taken, snapshot, health, efficiency, board, roadmap, design, routes, work, <extra>..., took, as_of}, stripped; took is
    each source's seconds this poll and all of them together, as_of when each source's figures were taken. state, kept
    by the caller from poll to poll, carries a slow source's last figures until wait_for(its cost) has passed."""
    taken = time.time() if now is None else now
    readers = {
        "snapshot": app.snapshot,
        "health": lambda: _doc(app.health_doc({})),
        "efficiency": lambda: _doc(app.efficiency_doc({})),
        "board": lambda: _doc(app.board_doc("board")),
        "roadmap": lambda: _doc(app.board_doc("roadmap")),
        "design": lambda: _doc(app.design_doc()),
        "routes": lambda: _doc(app.routes_doc({})),
        "work": lambda: _work_of(app.work_doc()) if hasattr(app, "work_doc") else None,     # v19.5 (K1)
    } if base else {}
    readers.update(extra or {})
    out = {"taken": taken}
    took, as_of = {}, {}
    start = timer()
    for name, read in readers.items():
        last = (state or {}).get(name)
        if last is not None and taken - last["at"] < wait_for(last["cost"]):
            out[name], as_of[name], took[name] = last["value"], last["at"], 0.0
            continue
        began = timer()
        try:
            out[name] = strip(read())
        except Exception as e:          # one source failing never stops the others; the type only
            sys.stderr.write("figures: %s failed: %s\n" % (name, type(e).__name__))
            out[name] = None
        took[name] = round(timer() - began, 3)
        as_of[name] = taken
        if state is not None:
            state[name] = {"value": out[name], "at": taken, "cost": took[name]}
    took["all"] = round(timer() - start, 3)
    out["took"] = took                  # the review of #40, item 9: each source's cost, in seconds, every poll
    out["as_of"] = as_of
    return out


def write(path, doc):
    """Written whole (a temp file, then a rename), the owner's (0600)."""
    folder = os.path.dirname(path)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".figures-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            json.dump(doc, h, ensure_ascii=False, separators=(",", ":"), default=str)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def loop(app, path, interval, stop, extra=None):
    """Every interval until stop: gather and write. A failure is the type only, and the next poll tries again."""
    state = {}
    while True:
        try:
            write(path, gather(app, extra=extra, state=state))
        except Exception as e:
            sys.stderr.write("figures: write failed: %s\n" % type(e).__name__)
        if stop.wait(interval):
            return
