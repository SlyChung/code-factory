"""floor.py -- v18.2 (Part A): the kit holds the floor. Standard library only.

K1  One record of every work order and its stage, kept by the kit outside the vault, where no agent writes
    (<tools_dir>/floor/orders.json, behind a lock; each move one line in floor.jsonl). An order's stage is one of
    STAGES; it is "issued" from its number until its letter is filed.

    factory order new <task> <trade>          the orchestrator's: the next number, recorded against the task
    factory order place <number> <stage>      the orchestrator's, once, for an order the install could not place (K6)
    factory floor move <number> <stage>       the owner's alone (the managed settings deny it to every agent): a move
                                              by hand, for when the kit is stuck; logged

Numbers never repeat: the next is one above the highest in the record and in the mail folder's names, read under the
lock. A stage moves only on a typed line (K2), never on prose and never on a guess.
"""
import datetime
import fcntl
import json
import os
import re
import sys
import time

STAGES = ("tests out", "tests with the inspector", "tests returned", "code out", "code done")
ISSUED, UNPLACED = "issued", "unplaced"
WO_RE = re.compile(r"^wo-([0-9]+)$")
NAME_WO_RE = re.compile(r"-wo-([0-9]+)-")


class Refused(Exception):
    """Exit 2: nothing changed."""


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "floor"))


def record_path(config):
    return os.path.join(folder(config), "orders.json")


def log_path(config):
    return os.path.join(folder(config), "floor.jsonl")


class Locked:
    """The record, read and written under one lock (fcntl.flock on orders.lock)."""

    def __init__(self, config):
        self.config = config

    def __enter__(self):
        os.makedirs(folder(self.config), exist_ok=True)
        self.handle = open(os.path.join(folder(self.config), "orders.lock"), "a")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        self.data = read(self.config)
        return self.data

    def __exit__(self, kind, value, tb):
        try:
            if kind is None:
                tmp = record_path(self.config) + ".tmp"
                with open(tmp, "w", encoding="utf-8") as h:
                    json.dump(self.data, h, indent=1, sort_keys=True)
                os.replace(tmp, record_path(self.config))
        finally:
            fcntl.flock(self.handle, fcntl.LOCK_UN)
            self.handle.close()


def read(config):
    try:
        with open(record_path(config), encoding="utf-8") as h:
            data = json.load(h)
        if isinstance(data, dict) and isinstance(data.get("orders"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"orders": {}, "next": None}


def orders(config):
    """{number: order}, as recorded."""
    return read(config)["orders"]


def log(config, entry):
    os.makedirs(folder(config), exist_ok=True)
    with open(log_path(config), "a", encoding="utf-8") as h:
        h.write(json.dumps(dict(entry, t=entry.get("t", time.time())), sort_keys=True) + "\n")


def highest_in_mail(config):
    """The highest work-order number the mail folder's names hold, at any depth (handled/ included)."""
    top = 0
    for _, _, files in os.walk(config.correspondence):
        for name in files:
            m = NAME_WO_RE.search(name)
            if m:
                top = max(top, int(m.group(1)))
    return top


def number_of(text):
    m = WO_RE.match(text or "")
    return int(m.group(1)) if m else None


def waits_on(config, order):
    """Whom an order at its stage waits on: the trade, the inspector, or nobody once its code is done."""
    if order["stage"] == "tests with the inspector":
        return config.inspector
    if order["stage"] == "code done":
        return None
    if order["stage"] == UNPLACED:
        return config.orchestrator
    return order["trade"]


def issue(config, task, trade):
    """The next work-order number, recorded against task (and the trade it goes to): 'wo-N'."""
    if trade not in config.agents or config.agents[trade]["type"] != "trade":
        raise Refused("%s is not a trade of this factory" % trade)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*-[tg][0-9]+", task or ""):
        raise Refused("%r is not a task's ID (words and hyphens ending in t<n>, like clock-t2)" % task)
    with Locked(config) as data:
        used = [number_of(n) or 0 for n in data["orders"]]
        n = max([data.get("next") or 1] + [u + 1 for u in used] + [highest_in_mail(config) + 1])
        number = "wo-%d" % n
        now = time.time()
        order = {"number": number, "task": task, "trade": trade, "stage": ISSUED, "commits": {}, "issued_at": now,
                 "moved_at": now, "rejections": 0, "verdicts": [], "letter": None}
        order["waits_on"] = waits_on(config, order)
        data["orders"][number] = order
        data["next"] = n + 1
    log(config, {"kind": "issue", "order": number, "task": task, "trade": trade})
    return number


def move(config, number, stage, by, commit=None, why=None, **extra):
    """Move one order to stage; by: "kit", "owner" or "orchestrator". -> the order. Logged."""
    if stage not in STAGES:
        raise Refused("%r is not a stage (%s)" % (stage, ", ".join(STAGES)))
    with Locked(config) as data:
        order = data["orders"].get(number)
        if order is None:
            raise Refused("%s is not an order the kit issued" % number)
        before = order["stage"]
        order["stage"] = stage
        order["moved_at"] = time.time()
        if commit:
            order["commits"]["tests" if stage in ("tests with the inspector",) else
                             "code" if stage == "code done" else stage] = commit
        for k, v in extra.items():
            order[k] = v
        order["waits_on"] = waits_on(config, order)
    log(config, {"kind": "move", "order": number, "from": before, "to": stage, "by": by, "commit": commit, "why": why})
    return order


def owner_move(config, number, stage, commit=None):
    """`factory floor move`: the owner's, for when the kit is stuck. Logged as the owner's."""
    return move(config, number, stage, "owner", commit=commit, why="moved by hand")


def place(config, number, stage, commit=None):
    """`factory order place` (K6): the orchestrator places, once, an order the install could not place; the kit holds
    it from then on."""
    with Locked(config) as data:
        order = data["orders"].get(number)
        if order is None or order["stage"] != UNPLACED:
            raise Refused("%s is not an order waiting to be placed" % number)
    return move(config, number, stage, "orchestrator", commit=commit, why="placed")


# ---------------------------------------------------------------- the commands

USAGE = ("usage: factory order new <task> <trade> | factory order place <number> <stage> [--commit <hash>]\n"
         "       factory floor move <number> <stage> [--commit <hash>]   (the owner's)")


def lib():
    import fleetlib
    return fleetlib


def _commit(argv):
    if "--commit" in argv:
        i = argv.index("--commit")
        if i + 1 >= len(argv):
            raise Refused(USAGE)
        return argv[:i] + argv[i + 2:], argv[i + 1]
    return argv, None


def order_body(argv, ctx):
    config = lib().config()
    try:
        if argv[:1] == ["new"] and len(argv) == 3:
            print(issue(config, argv[1], argv[2]))
            return
        argv, commit = _commit(list(argv))
        if argv[:1] == ["place"] and len(argv) >= 3:
            o = place(config, argv[1], " ".join(argv[2:]), commit)
            print("%s placed: %s" % (o["number"], o["stage"]))
            return
    except Refused as problem:
        lib().refuse(str(problem))
    lib().refuse(USAGE)


def floor_body(argv, ctx):
    config = lib().config()
    try:
        argv, commit = _commit(list(argv))
        if argv[:1] == ["move"] and len(argv) >= 3:
            o = owner_move(config, argv[1], " ".join(argv[2:]), commit)
            print("%s moved to %s, by the owner; logged" % (o["number"], o["stage"]))
            return
    except Refused as problem:
        lib().refuse(str(problem))
    lib().refuse(USAGE)
