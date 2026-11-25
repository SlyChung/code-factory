"""standing.py -- what runs without the owner reading it again (v18.4).

A rerun window (K2). When the owner runs a request he may also allow it again for a while: `factory run <id> --again`,
or yes to the console's question after a clean run. Until the window closes, a new request from the same sender whose
block, folder and user are byte for byte the same runs at the watcher's next pass, unasked; the name, the task and the
purpose may differ. Only as the owner's own user and with no sudo: a block that runs as anyone else, or calls sudo, is
never offered one. A window ends at runs.rerun_minutes, after runs.rerun_max runs, or at the first non-zero exit,
whichever comes first. It is the owner's record, <tools_dir>/watch/rerun-windows.json, where no agent writes (the
write fence lets an agent write only in its own lanes) and which no agent reads (the read hook's owner files).

A run by a window goes through fleetruns.execute, the one way a request runs: the same log, the same verdict beside the
request in handled/, its By: naming the window, and the usual result letter, which says it ran unasked. after: is
honoured: a request held by what it is after is not run.
"""
import contextlib
import fcntl
import getpass
import hashlib
import json
import os
import time

WINDOWS = os.path.join("watch", "rerun-windows.json")


def windows_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], WINDOWS))


@contextlib.contextmanager
def locked(path):
    """The record, read under an exclusive lock and written back when the block ends. -> the record (a dict)."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
            if not isinstance(record, dict) or not isinstance(record.get("windows"), list):
                raise ValueError("not a windows record")
        except FileNotFoundError:
            record = {"next": 1, "windows": []}
        before = json.dumps(record, sort_keys=True)
        yield record
        if json.dumps(record, sort_keys=True) != before:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(record, handle, indent=1, sort_keys=True)
                handle.write("\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)


def block_print(block):
    return hashlib.sha256(block.encode("utf-8")).hexdigest()


def never(req, owner=None):
    """-> why this request may never run unasked, or None: it runs as a user not the owner's, or its block calls sudo."""
    import fleetruns
    owner = owner or getpass.getuser()
    if req["fields"]["user"] != owner:
        return "it runs as %s, not as the owner's own user %s" % (req["fields"]["user"], owner)
    if fleetruns.SUDO_RE.search(req["block"]):
        return "its block calls sudo"
    return None


def offer(config, req, code, now=None):
    """`factory run <id> --again`, and the console's yes: open a window for the request just run. -> the line to print."""
    import fleetruns
    why = never(req)
    if why:
        return "no rerun window: %s" % why
    if code != 0:
        return "no rerun window: it exited %d" % code
    now = time.time() if now is None else now
    minutes, most = config.runs["rerun_minutes"], config.runs["rerun_max"]
    import runnumbers
    number = runnumbers.numbers_by_id(config).get(req["id"])
    with locked(windows_path(config)) as record:
        n = record.get("next", 1)
        record["next"] = n + 1
        record["windows"].append({"id": "W-%d" % n, "from": req["fields"]["from"], "cwd": req["fields"]["cwd"],
                                  "user": req["fields"]["user"], "block": block_print(req["block"]),
                                  "after_run": "R-%d" % number if number else req["id"], "opened": now,
                                  "until": now + minutes * 60, "max": most, "used": 0, "closed": None})
    until = time.strftime("%H:%M", time.localtime(now + minutes * 60))
    return fleetruns.shown("rerun window W-%d open until %s, up to %d runs: the same block from %s, in %s, as %s, runs "
                           "unasked at the next pass" % (n, until, most, req["fields"]["from"], req["fields"]["cwd"],
                                                         req["fields"]["user"]))


def is_open(w, now):
    return w.get("closed") is None and now < w["until"] and w["used"] < w["max"]


def open_windows(config, now=None):
    """-> the windows still open, for the console and the Board."""
    now = time.time() if now is None else now
    try:
        with open(windows_path(config), encoding="utf-8") as handle:
            record = json.load(handle)
        return [w for w in record.get("windows", []) if is_open(w, now)]
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return []


def window_for(windows, req, now):
    p = block_print(req["block"])
    f = req["fields"]
    for w in windows:
        if is_open(w, now) and (w["from"], w["cwd"], w["user"], w["block"]) == (f["from"], f["cwd"], f["user"], p):
            return w
    return None


def unasked_pass(config, now):
    """The watcher's runs pass: each waiting request an open window covers runs, in the queue's order, after: honoured.
    -> [(id, outcome)]."""
    import fleetlib
    import fleetruns
    if not open_windows(config, now):
        return []
    out = []
    owner = getpass.getuser()
    for e in fleetruns.entries(config):
        if e["running"] or e["problem"] is not None or e["held"]:
            continue
        try:
            req = fleetruns.parse(config, e["path"])
        except fleetruns.Invalid:
            continue
        if never(req, owner):
            continue
        with locked(windows_path(config)) as record:
            w = window_for(record["windows"], req, now)
            if w is None:
                continue
            w["used"] += 1                    # counted before it runs: a run that dies still used its turn
            wid = w["id"]
        try:
            code = fleetruns.execute(config, req, e["path"], fleetruns.fingerprint(req["raw"]),
                                     ran_by="rerun window %s" % wid)
        except (fleetlib.Refused, fleetlib.Failed) as problem:
            out.append((e["id"], "not run by rerun window %s: %s" % (wid, problem)))
            continue
        with locked(windows_path(config)) as record:
            for w in record["windows"]:
                if w["id"] == wid and w.get("closed") is None:
                    if code != 0:
                        w["closed"] = "exit %d" % code
                    elif w["used"] >= w["max"]:
                        w["closed"] = "count"
        out.append((e["id"], "ran by rerun window %s, exit %d" % (wid, code)))
    return out
