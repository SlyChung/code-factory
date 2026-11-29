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


def gather(app, now=None, extra=None):
    """{taken, snapshot, health, efficiency, board, roadmap, design, routes, <extra>..., took}, stripped; took is each
    source's seconds and all of them together."""
    taken = time.time() if now is None else now
    readers = {
        "snapshot": app.snapshot,
        "health": lambda: _doc(app.health_doc({})),
        "efficiency": lambda: _doc(app.efficiency_doc({})),
        "board": lambda: _doc(app.board_doc("board")),
        "roadmap": lambda: _doc(app.board_doc("roadmap")),
        "design": lambda: _doc(app.design_doc()),
        "routes": lambda: _doc(app.routes_doc({})),
    }
    readers.update(extra or {})
    out = {"taken": taken}
    took = {}
    start = time.monotonic()
    for name, read in readers.items():
        began = time.monotonic()
        try:
            out[name] = strip(read())
        except Exception as e:          # one source failing never stops the others; the type only
            sys.stderr.write("figures: %s failed: %s\n" % (name, type(e).__name__))
            out[name] = None
        took[name] = round(time.monotonic() - began, 3)
    took["all"] = round(time.monotonic() - start, 3)
    out["took"] = took                  # the review of #40, item 9: each source's cost, in seconds, every poll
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
    while True:
        try:
            write(path, gather(app, extra=extra))
        except Exception as e:
            sys.stderr.write("figures: write failed: %s\n" % type(e).__name__)
        if stop.wait(interval):
            return
