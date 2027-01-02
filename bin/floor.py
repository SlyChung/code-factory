"""floor.py -- v18.2 (Part A): the kit holds the floor. Standard library only.

K1  One record of every work order and its stage, kept by the kit outside the vault, where no agent writes
    (<tools_dir>/floor/orders.json, behind a lock; each move one line in floor.jsonl). An order's stage is one of
    STAGES; it is "issued" from its number until its letter is filed.

    factory order new <task> <room>          the orchestrator's: the next number, recorded against the task
    factory order place <number> <stage>      the orchestrator's: an order the install could not place (K6), or one
                                              the kit stopped (rejected twice), back in the kit's hands at that stage
    factory order withdraw <number>           the orchestrator's: an order of its own, issued or stopped by the kit,
                                              withdrawn; it no longer counts toward its task's "every order code done"
    factory floor move <order> <stage>       the owner's alone (the managed settings deny it to every agent): a move
                                              by hand, for when the kit is stuck; logged

Numbers never repeat: the next is one above the highest in the record and in the mail folder's names, read under the
lock. A stage moves only on a typed line (K2), never on prose and never on a guess.
"""
import contextlib
import datetime
import fcntl
import functools
import halt
import json
import os
import re
import sys
import time

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import mailnames  # noqa: E402
import names as naming  # noqa: E402

STAGES = ("tests out", "tests with the inspector", "tests returned", "code out", "code done")
ISSUED, UNPLACED, WITHDRAWN = "issued", "unplaced", "withdrawn"


class Refused(Exception):
    """Exit 2: nothing changed."""


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "floor"))


def record_path(config):
    return os.path.join(folder(config), "orders.json")


def log_path(config):
    return os.path.join(folder(config), "floor.jsonl")


def one_look(fn):
    """v22.1 (K3): fn(config, ...) reads the board's record as it is at its first read and once: for a function that goes
    through every task and only reads them (board.look)."""
    @functools.wraps(fn)
    def looking(config, *args, **kw):
        import board
        with board.look(config.vault_dir):
            return fn(config, *args, **kw)
    return looking


def _board(config):
    """v19.1 (K3): the board module when the vault has a record, else None. In a converted vault the work orders live
    in the record (Board/record/orders/), orders.json keeps the floor's own bookkeeping, and a task's state, orders,
    holds and log are written to the record and rendered at once."""
    import board
    try:
        return board if board.exists(config.vault_dir) else None
    except OSError:
        return None


class Locked:
    """The record, read and written under one lock (fcntl.flock on orders.lock)."""

    def __init__(self, config, who="kit", orders=True):
        self.config = config
        self.who = who                  # V20 (K2): whose command changed the orders, as the record's log names it
        self.orders = orders            # v20.1 (K4, Q33): False for a body that keeps only the floor's own bookkeeping

    def __enter__(self):
        os.makedirs(folder(self.config), exist_ok=True)
        self.handle = open(os.path.join(folder(self.config), "orders.lock"), "a")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        try:
            self.data = own(self.config)
            self.board = _board(self.config)
            # v20.1 (K4): the orders are read when the body needs them, or when a write the record did not take waits
            # to be tried again (it is tried at every lock, as before). Otherwise (review 1, finding 4) the lock still
            # confirms every order file reads, opening only one changed since this process last read it, so an
            # unreadable record stops this lock before its body runs, as it stopped every lock on v20.0.
            self.full = bool(self.board) and (self.orders or bool(self.data.get("orders_pending")))
            if self.full:
                _with_orders(self.board, self.config, self.data)
            elif self.board:
                self.board.orders_readable(self.config.vault_dir)
            self.before = json.loads(json.dumps(self.data["orders"])) if self.board else None
        except BaseException:
            fcntl.flock(self.handle, fcntl.LOCK_UN)      # __exit__ never runs for a failed __enter__: let go here
            self.handle.close()
            raise
        return self.data

    def __exit__(self, kind, value, tb):
        try:
            if kind is None and self.board and not self.full and self.data["orders"] != self.before:
                # fails closed: a body taken without the orders changed them; nothing is written
                raise RuntimeError("floor: the orders changed under a lock taken without them; nothing written")
            if kind is None:
                keep = self.data
                if self.board and self.full:   # v19.1: the orders that changed go to the record, status worked out
                    changed = {n: o for n, o in self.data["orders"].items() if self.before.get(n) != o}
                    pending = dict(self.data.get("orders_pending") or {})
                    pending.update(changed)
                    try:
                        self.board.put_floor_orders(self.config.vault_dir, pending, time.time(), who=self.who)
                        pending = {}
                    except (self.board.Refused, self.board.Unreadable, OSError):
                        pass            # the vault's repository did not take it (its index held): kept, tried again
                    keep = dict(self.data, orders={}, orders_pending=pending)
                    if not pending:
                        keep.pop("orders_pending")
                tmp = record_path(self.config) + ".tmp"
                with open(tmp, "w", encoding="utf-8") as h:
                    json.dump(keep, h, indent=1, sort_keys=True)
                os.replace(tmp, record_path(self.config))
        finally:
            fcntl.flock(self.handle, fcntl.LOCK_UN)
            self.handle.close()


def own(config):
    """The floor's own bookkeeping in orders.json (its queued task writes, the planner's state, the waits), read afresh
    and without the orders: v20.1 (K4, Q33), so a reader that needs no order reads no order file."""
    data = {"orders": {}, "next": None}
    try:
        with open(record_path(config), encoding="utf-8") as h:
            found = json.load(h)
        if isinstance(found, dict) and isinstance(found.get("orders"), dict):
            data = found
    except (OSError, ValueError):
        pass
    return data


def _with_orders(b, config, data):
    data["orders"] = b.floor_orders(config.vault_dir)
    data["orders"].update(json.loads(json.dumps(data.get("orders_pending") or {})))   # not yet committed: newest
    return data


def read(config):
    """own() with the orders: in a converted vault, the record's orders, newest pending writes over them."""
    data = own(config)
    b = _board(config)
    return _with_orders(b, config, data) if b else data


def orders(config):
    """{number: order}, as recorded."""
    return read(config)["orders"]


def log(config, entry):
    import localtime
    os.makedirs(folder(config), exist_ok=True)
    with open(log_path(config), "a", encoding="utf-8") as h:
        h.write(json.dumps(localtime.beside(dict(entry, t=entry.get("t", time.time())),              # v21.4 (K4)
                                            timezone=config.timezone), sort_keys=True) + "\n")


def highest_in_mail(config):
    """The highest work-order number the mail folder's names hold, at any depth (handled/ included)."""
    top = 0
    for _, _, files in os.walk(config.correspondence):
        for name in files:
            top = max(top, (mailnames.parse(name) or {}).get("wo") or 0)
    return top


def number_of(text):
    return naming.number_in("orders", text)


def order_key(value):
    """One reading of an order, shared by the record and every reader (the review of #39): its number, as an int or a string, or
    its name in either form and any case, all read as its identity, "wo27". None when it is none of these."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return naming.beside("orders", value) if value > 0 else None
    text = str(value).strip().lower()
    if text.isdigit():
        return naming.beside("orders", int(text)) if int(text) > 0 else None
    n = number_of(text)
    return naming.beside("orders", n) if n else None


def order_named(found, value):
    """The order among found (its orders by name) that value says, in any form order_key reads; None when none does."""
    return naming.find(found, "orders", value if value in found else order_key(value))


def legacy_orchestrator(config):
    """v19.3 (K10): the retired orchestrator's mailbox: the one a factory.toml still names, else `orchestrator`. Only an
    unconverted vault's letter stages read or write it; a converted factory sends it nothing."""
    return next((s for s, a in (getattr(config, "retired", None) or {}).items() if a.get("type") == "orchestrator"),
                "orchestrator")


def waits_on(config, order):
    """Whom an order at its stage waits on: the room, the inspector, or nobody once its code is done. v18.5 (K9): a
    held order waits on whoever holds it: the owner, or the reader of the letter it waits on."""
    if order.get("held") and order["stage"] not in ("code done", WITHDRAWN):
        return order["held"]["who"]
    if order["stage"] == "tests with the inspector":
        return config.inspector
    if order["stage"] in ("code done", WITHDRAWN):
        return None
    if order["stage"] == UNPLACED or order.get("kit_stopped"):     # rejected twice: the orchestrator's (K4)
        return legacy_orchestrator(config)
    return order["room"]


def reserve_number(config, what, task=None):
    """v19.2 (K7): the next work order's name, its number taken and not recorded as a floor order (a mail order is the board's
    alone, with no stage). what: what it does; task: the task it is of, if any: 'wo28-mail'."""
    naming.label(what, most=6)                    # five words, and `-tests` after them
    with Locked(config, orders=False) as data:
        n = max([data.get("next") or 1] + [u + 1 for u in used_numbers(config, data)] + [highest_in_mail(config) + 1])
        data["next"] = n + 1
    return naming.order(n, what, task)


def used_numbers(config, data):
    """Every number taken: the floor's orders, and (v19.2) every order of the board's record, a board-only one too."""
    used = [number_of(n) or 0 for n in list(data["orders"]) + list(data.get("orders_pending") or {})]
    b = _board(config)
    if b:
        used += [number_of(n) or 0 for n in b.order_ids(config.vault_dir)]     # v20.1 (K4): the names, no order read
        used.append(b.numbers_given(config.vault_dir).get("orders", 0))        # v2.0.0 (K2): one deleted is not given again
    return used


def issue(config, task, room, now=None, extra=None, record=None, who="kit", what="work"):
    """The next work order, recorded against task (and the room it goes to), named for it and for what it does. record: the board record's
    own fields of the new order (what it comes after, what it covers), in it before its status is first worked out.
    extra: the board's own fields of the order from its start (v19.2: kind, after, covers, phase). who: whose command
    issued it, as the record's log names it (V20, K2: the planner's `add order` is its own filing)."""
    if room not in config.agents or config.agents[room]["type"] != "room":
        raise Refused("%s is not a room of this factory" % room)
    if not naming.TASK_RE.fullmatch(task or "") and not naming.GOAL_RE.fullmatch(task or ""):
        raise Refused("%r is not a task's name (its phase, its number and its agent, like p3-t212-work_room)" % task)
    naming.label(what, most=6)                    # five words, and `-tests` after them
    with Locked(config, who=who) as data:
        n = max([data.get("next") or 1] + [u + 1 for u in used_numbers(config, data)] + [highest_in_mail(config) + 1])
        number = naming.order(n, what, task)
        now = time.time() if now is None else now
        order = {"number": number, "task": task, "room": room, "stage": ISSUED, "commits": {}, "issued_at": now,
                 "moved_at": now, "rejections": 0, "verdicts": [], "letter": None}
        order.update(record or {})
        order["waits_on"] = waits_on(config, order)
        order.update(extra or {})
        data["orders"][number] = order
        data["next"] = n + 1
    log(config, {"kind": "issue", "order": number, "task": task, "room": room})
    return number


def _in(found, number):
    """An order's name among found from any form a person or an agent gives it; what is none of them, as it stands."""
    return order_named(found, number) or number


def move(config, number, stage, by, commit=None, why=None, now=None, **extra):
    """Move one order to stage; by: "kit", "owner" or "orchestrator". -> the order. Logged. now: the pass's clock (the
    stall's wait starts here, K4)."""
    if stage not in STAGES:
        raise Refused("%r is not a stage (%s)" % (stage, ", ".join(STAGES)))
    with Locked(config) as data:
        number = _in(data["orders"], number)
        order = data["orders"].get(number)
        if order is None:
            raise Refused("%s is not an order the kit issued" % number)
        before = order["stage"]
        order["stage"] = stage
        order["moved_at"] = time.time() if now is None else now
        if commit:
            order["commits"]["tests" if stage in ("tests with the inspector",) else
                             "code" if stage == "code done" else stage] = commit
        for k, v in extra.items():
            order[k] = v
        order["waits_on"] = waits_on(config, order)
    entry = {"kind": "move", "order": number, "from": before, "to": stage, "by": by, "commit": commit, "why": why}
    log(config, entry if now is None else dict(entry, t=now))
    return order


def owner_move(config, number, stage, commit=None):
    """`factory floor move`: the owner's, for when the kit is stuck. Logged as the owner's."""
    return move(config, number, stage, "owner", commit=commit, why="moved by hand", kit_stopped=False)


def place_order(config, number, stage, commit=None):
    """`factory order place`: the orchestrator places an order the install could not place (K6), or returns one the
    kit stopped (rejected twice) at the stage it chooses (the review of #35, item 4); the kit holds it from then on.
    An order at any other stage is the kit's, and is refused."""
    with Locked(config) as data:
        number = _in(data["orders"], number)
        order = data["orders"].get(number)
        if order is None or not (order["stage"] == UNPLACED or order.get("kit_stopped")):
            raise Refused("%s is not an order waiting to be placed or stopped by the kit: the kit holds it" % number)
    return move(config, number, stage, "orchestrator", commit=commit, why="placed", kit_stopped=False)


def withdraw(config, number, now=None):
    """`factory order withdraw` (the review of #35, item 4): the orchestrator withdraws an order of its own, issued (its
    number taken, its letter never filed) or stopped by the kit. It waits on nobody and no longer counts toward its
    task's "every order code done"; the next pass looks at the task again. Logged."""
    now = time.time() if now is None else now
    with Locked(config) as data:
        number = _in(data["orders"], number)
        order = data["orders"].get(number)
        if order is None or not (order["stage"] == ISSUED or order.get("kit_stopped")):
            raise Refused("%s is not an order issued or stopped by the kit: only those are withdrawn" % number)
        before = order["stage"]
        order.update(stage=WITHDRAWN, moved_at=now, kit_stopped=False, waits_on=None)
        data.setdefault("recheck", [])
        if order["task"] not in data["recheck"]:
            data["recheck"].append(order["task"])
    log(config, {"kind": "move", "order": number, "from": before, "to": WITHDRAWN, "by": "orchestrator",
                 "why": "withdrawn", "t": now})
    return order


# ---------------------------------------------------------------- the commands

USAGE = ("usage: factory order new <task> <room> | factory order place <order> <stage> [--commit <hash>]\n"
         "       factory order withdraw <order>\n"
         "       factory floor move <order> <stage> [--commit <hash>]   (the owner's)")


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
            b = _board(config)
            task, rec = argv[1], b.load(config.vault_dir) if b else None
            if b:
                task = rec.known().now(task)
                try:
                    if task in rec.tasks:
                        b.takes_orders(config, rec, task, argv[2])          # v2.0.0 (K2): one task, one agent
                except b.Refused as e:
                    raise Refused(str(e))
            print(issue(config, task, argv[2]))
            return
        argv, commit = _commit(list(argv))
        if argv[:1] == ["place"] and len(argv) >= 3:
            o = place_order(config, argv[1], " ".join(argv[2:]), commit)
            print("%s placed: %s" % (o["number"], o["stage"]))
            return
        if argv[:1] == ["withdraw"] and len(argv) == 2:
            o = withdraw(config, argv[1])
            print("%s withdrawn" % o["number"])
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


# ---------------------------------------------------------------- K2: the pass that moves the stages

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPED_RE = re.compile(r"^\*\*([A-Za-z][A-Za-z ]*):\*\*[ \t]*(.*?)[ \t]*$")
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")
DONE_STAGES = ("tests", "code")
VERDICTS = ("tests accepted", "tests rejected", "done accepted", "done not accepted")


def typed(path):
    """The letter's typed lines, `**Key:** value`, each key's first, as written (outside fenced code). {} unreadable."""
    out, fence = {}, False
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            for line in h:
                if line.startswith("```"):
                    fence = not fence
                    continue
                m = None if fence else TYPED_RE.match(line.rstrip("\n"))
                if m and m.group(1) not in out:
                    out[m.group(1)] = m.group(2)
    except OSError:
        return {}
    return out


def passes_when(path):
    """The room's "Passes when" lines, word for word: the **Passes when:** line's own text and the lines below it up
    to the next typed line or a blank line followed by one."""
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            lines = h.read().split("\n")
    except OSError:
        return ""
    start = next((i for i, l in enumerate(lines) if l.startswith("**Passes when:**")), None)
    if start is None:
        return ""
    out = [lines[start][len("**Passes when:**"):].strip()]
    for l in lines[start + 1:]:
        if TYPED_RE.match(l) or l.startswith("<!--"):
            break
        out.append(l)
    return "\n".join(out).strip()


def findings_path(config):
    return os.path.join(folder(config), "findings.json")


def findings(config):
    """What the pass could not act on, for Health: [{t, letter, what, cause}], each kept until its cause is gone
    (clear_findings), one per letter and cause."""
    try:
        with open(findings_path(config), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


# V20 (K3): the findings, most urgent first, by their cause's kind. Those in RED_FINDINGS are red: an agent that is not working
# (the loop reads no lanes, a session stopped with work, an ending untold, a line typed that has not gone in, a start
# refused, the planner down, a clear that did not take or is owed, the planner silent) or a board nothing can move;
# Health shows them with the watcher's lines. The rest are amber: what waits on someone. A kind not listed comes after
# them, and a letter's own finding last.
FINDING_RANK = ("board", "no lanes", "unreadable", "stopped", "untold", "unsent", "start refused",
                "room down",       # v2.0.0 (part 4, K6): a room the kit started again and that does not come back; red
                "no claude",       # v21.8: an agent's session with no claude in it; red
                "planner down", "clear", "clear owed",
                "hooks",           # v20.6: an agent's hooks write no stamp (its mail unchecked at a turn's end); red
                "uncounted",       # v2.0.0 (part 4, K3): the running subagents cannot be counted; red
                "config", "unfilled", "not taken",     # v21.5: a factory.toml not taken up; places no room fills; red
                "push red",        # v2.0.0 (part 3, K3): a space not pushed for a day, or held by the scan; a key that is over
                "kit not read",    # v2.0.0 (part 6, K1): a kit no merge and no push can begin on; red
                "grounding", "planner repeat", "planner up", "derive", "write", "note", "holds", "resolutions", "openings held",
                "versions", "behind", "planner wait", "planner gap", "escalated", "task", "order", "budget", "met wait", "met failing",
                "merge wait", "merging", "housekeeping", "retired letters", "elsewhere",
                "push", "push once",      # v2.0.0 (part 3, K3): a push that failed, a key or a setup that is missing; not red
                "version",         # v2.0.0 (K7): a repository without the tag of a version of the project; not red
                "clear held",      # v21.4 (K6): an idle clear a letter not read holds; not red
                "punch list", "lists failing",   # v22.3: a list that holds its phase and does not shrink; not red
                "repair")          # v20.5: a repair on the kit, or a kit file changed with no record; not red
RED_FINDINGS = FINDING_RANK[:19]      # v21.8: no claude; v21.5: config, unfilled, not taken; v20.6: hooks; the fourth review of #48 (2): a start refused, red; first-day faults (K3): untold;
#                                       v20.3 (K1): a line the kit typed that has not gone in


def config_fault_path(config):
    """v21.5 (K4): what is wrong with a changed factory.toml the watcher did not take up; no file: nothing."""
    return config.at_root(os.path.join(config.layout["tools_dir"], "watch", "config-fault"))


def finding_kind(f):
    cause = f.get("cause")
    return cause.get("kind") if isinstance(cause, dict) else None


def finding_rank(f):
    kind = finding_kind(f)
    return (FINDING_RANK.index(kind) if kind in FINDING_RANK else len(FINDING_RANK) + (kind is None), f.get("t") or 0)


def find(config, letter, what, now, cause=None):
    """A finding for Health, kept until its cause is gone (the review of #35, item 10). cause: what must still hold for
    it to stand (cause_stands); a letter's own finding needs none (the letter still in the orchestrator's mailbox). The
    same letter and cause raised again is the same finding: its words brought up to date, its first time kept."""
    have = findings(config)
    for f in have:
        if f.get("letter") == letter and f.get("cause") == cause and (cause is not None or f.get("what") == what):
            if f.get("what") == what:
                return
            f["what"] = what
            break
    else:
        have.append({"t": now, "letter": letter, "what": what, "cause": cause})
    write_findings(config, have[-200:])


def write_findings(config, items):
    os.makedirs(folder(config), exist_ok=True)
    tmp = findings_path(config) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(items, h, indent=1)
    os.replace(tmp, findings_path(config))


def cause_stands(config, f, now=None):
    """Whether a finding's cause is still there. A letter's: the letter in the orchestrator's mailbox, unfiled."""
    c = f.get("cause")
    if not c:
        if not str(f.get("letter", "")).endswith(".md"):
            return True                                        # nothing to look at: it stands, as before
        return os.path.exists(os.path.join(config.correspondence, legacy_orchestrator(config), f["letter"]))
    kind = c.get("kind")
    if kind == "kit not read":                                 # v2.0.0 (part 6, K1)
        import restarts
        return restarts.not_read(config) is not None
    if kind in ("push", "push red"):                           # v2.0.0 (part 3, K3)
        import pushing
        return pushing.stands(config, c, time.time() if now is None else now)
    if kind in ("budget", "housekeeping", "push once"):                     # the review of #45 (planner 14); v19.4 (K5): a day
        return (time.time() if now is None else now) < float(c.get("until") or 0)
    if kind == "order":                                        # an order still at the stage it was found at
        o = orders(config).get(c["order"])
        return bool(o) and o["stage"] == c["stage"]
    if kind == "task":                                         # a task still in the state it was found in
        return task_state(config, c["task"]) == c["state"]
    if kind == "write":                                        # a change to a task's note still queued
        return any(w["task"] == c["task"] for w in own(config).get("task_writes") or [])
    if kind == "note":                                         # a task whose note the kit cannot find
        return task_path(config, c["task"]) is None
    if kind == "elsewhere":                                    # tasks of goals that are not working, left
        return bool(left_elsewhere(config))
    if kind == "grounding":                                    # v19.3 (K1): the planner started, silent, not yet stopped
        return bool((own(config).get("planner") or {}).get("told"))
    if kind == "versions":                                     # v2.0.0 (part 2, K2): a change of version that waits
        import versions
        return bool(versions.read_state(config).get("waits"))
    if kind == "merging":                                      # v2.0.0 (part 3, K2): a merge that cannot go on
        import merging
        if c.get("space") not in config.spaces:                # its entry is gone from factory.toml, and an order of it is confirmed
            import board
            import housekeep
            if any(r.get("branch") == c.get("order") and r.get("outcome") == "merging" for r in housekeep.last_runs(config).values()):
                return True
            o = board.load(config.vault_dir).orders.get(c.get("order") or "") or {}
            return o.get("status") == "confirmed" and (o.get("copy") or {}).get("space") == c.get("space")
        waits = merging.read_state(config, c["space"]).get("waits") or {}
        return bool(waits) and (not c.get("order") or c["order"] in [w["order"] for w in [waits] + (waits.get("also") or [])])
    if kind == "behind":                                       # a session on the environment of before
        import versions
        return c.get("agent") in config.agents and versions.behind(config, c["agent"])
    if kind == "resolutions":                                  # v19.3 (K8): the resolution doc not yet written
        return bool(own(config).get("resolutions_failed"))
    if kind == "planner down":                                 # the review of #45: a job its session ended before filing
        st = own(config).get("planner") or {}
        if c.get("job"):                                       # the fourth review (2): one a job, while it is counted
            return c["job"] in (st.get("early") or {}) or c["job"] in (st.get("downs") or {})   # K8: or its restarts
        return bool(st.get("down"))
    if kind == "start refused":                                # the fourth review of #48 (2): until a start goes through
        return c.get("agent") in (own(config).get("start_refused") or {})
    if kind == "room down":                                    # v2.0.0 (part 4, K6)
        import roomwatch
        return c.get("agent") in config.agents and roomwatch.given_up(config, c["agent"])
    if kind == "no claude":                                    # v21.8: until claude runs there, or the session is gone
        import agentup
        import fleetagent
        if c.get("agent") not in config.agents:
            return False
        session = config.session(c["agent"])
        return session in fleetagent.tmux_sessions() and not agentup.sighted(session)
    if kind == "planner up":                                   # ... and its session up with no job of the kit's
        return bool((own(config).get("planner") or {}).get("up_since"))
    if kind == "planner repeat":                               # ... and a job filed for twice, still listed
        return ((own(config).get("planner") or {}).get("repeat") or {}).get(c.get("job"), 0) >= 2
    if kind == "escalated":                                    # ... (spec 6): a gap escalated, still open
        return c.get("gap") in (own(config).get("escalated") or [])
    if kind == "punch list":                                   # v22.3 (K5): a phase its punch list still holds
        import closing
        return closing.stands(config, c)
    if kind == "lists failing":                                # ... and the lists' own pass, not run since
        return "lists_failing" in own(config)
    if kind == "planner gap":                                  # the review of #45 (spec 3): a gap still open
        return c.get("gap") in (own(config).get("planner_gaps") or {})
    if kind == "openings held":                                # the third review of #45 (5): a goal still held
        return c.get("goal") in (own(config).get("openings_held") or {})
    if kind == "merge wait":                                   # the second review of #46 (4): still open
        return c.get("order") in (own(config).get("merge_waits") or {})
    if kind == "met wait":                                     # the fourth review of #45 (1): still unruled
        return c.get("order") in (own(config).get("met_waits") or {})
    if kind == "planner wait":                                 # v19.3: a task still waiting on the planner
        mine = own(config)                                     # v2.0.0: for the reason it was named for
        return c.get("task") in (mine.get("planner_waits") or {}) and c.get("why") == (mine.get("planner_waits_why") or {}).get(
            c.get("task"))
    if kind == "retired letters":                              # first-day faults (K8): letters still waiting there
        import fleetmail
        return any(stem == c.get("agent") and n for stem, _, _, n in fleetmail.retired_waiting(config))
    if kind == "holds":                                        # the holds unread at the last holds pass
        return bool(own(config).get("holds_unread"))
    if kind == "clear":                                        # v19.2, the review of #44: a clear that did not take
        import theloop
        return c.get("agent") in (theloop.read_state(config).get("clear_failed") or [])
    if kind == "clear owed":                                   # the second review of #44 (F8): that clear still owed
        import theloop
        o = (theloop.read_state(config).get("clears_owed") or {}).get(c.get("agent")) or {}
        return o.get("since") == c.get("since")
    if kind == "clear held":                                   # v21.4 (K6): that clear still held by a letter
        import theloop
        return (theloop.read_state(config).get("unread_held") or {}).get(c.get("agent")) == c.get("since")
    if kind == "stopped":                                      # the third review of #44 (2a): still picked, still stopped
        import theloop
        return (theloop.read_state(config).get("stopped_found") or {}).get(c.get("agent")) == c.get("order")
    if kind == "untold":                                       # first-day faults (K3): that ending still untold
        import theloop
        return ((theloop.read_state(config).get("ended") or {}).get(c.get("agent")) or {}).get("since") == c.get("since")
    if kind == "hooks":                                        # v20.6: that agent's SessionStart hook still silent
        import theloop
        return (theloop.read_state(config).get("hooks_silent") or {}).get(c.get("agent")) == c.get("since")
    if kind == "config":                                       # v21.5 (K4): factory.toml still not taken up
        return os.path.exists(config_fault_path(config))
    if kind == "unfilled":                                     # v21.5 (K3): places a room could fill still stand
        import places
        return places.unfilled(config, now=now)
    if kind == "uncounted":                                    # v2.0.0 (part 4, K3): the count still cannot be read
        import places
        return bool(places.read_state(config).get("uncounted"))
    if kind == "not taken":                                    # v21.5: told of orders, none picked, still so
        import theloop
        t = (theloop.read_state(config).get("places_told") or {}).get(c.get("agent")) or {}
        return bool(t.get("named")) and t.get("at") == c.get("since")
    if kind == "unsent":                                       # v20.3 (K1): that line still not seen to go in
        import typist
        return (typist.read_ledger(config, c.get("agent")).get("unsent") or {}).get("since") == c.get("since")
    if kind == "version":                                      # v2.0.0 (K7): that tag still owed
        import projectversion
        return projectversion.stands(config, c)
    if kind == "repair":                                       # v20.5 (K4): a repair, or a hand change, still there
        import repair
        return repair.cause_stands(config, c)
    if kind == "unreadable":                                   # v20.4 (K3): that agent's box still unread
        import theloop
        return (theloop.read_state(config).get("unreadable") or {}).get(c.get("agent")) == c.get("since")
    if kind == "no lanes":                                     # ... and the loop still without monitor lanes
        import theloop
        st = theloop.read_state(config)
        if c.get("agent"):                                     # K2 (first-day faults): and that agent's pane unread
            return st.get("no_lanes_since") == c.get("since") and c["agent"] in (st.get("paneless") or [])
        return st.get("no_lanes_since") == c.get("since")
    if kind == "derive":                                       # v19.2: the worked-out states still waiting
        return bool(own(config).get("derive_waiting"))
    if kind == "met failing":                                  # the fifth review of #45 (4): still refused
        return bool(own(config).get("met_failing"))
    if kind == "board":                                        # v19.1: the board's record unreadable
        b = _board(config)
        try:
            return bool(b and b.load(config.vault_dir) is None)
        except Exception:
            return True
    return True


def clear_findings(config, now=None, only=""):
    """Each finding whose cause is gone, cleared: the end of every pass. only: those whose letter begins so."""
    have = findings(config)
    keep = [f for f in have if not str(f.get("letter")).startswith(only) or cause_stands(config, f, now)]
    if len(keep) != len(have):
        write_findings(config, keep)


def render(template, values):
    # v19.2 (K7): the kit's own letters, for a vault not converted yet; no agent reads them, and none is a template
    with open(os.path.join(KIT, "bin", "letters", template), encoding="utf-8") as h:
        text = h.read()
    for k, v in values.items():
        text = text.replace("{{%s}}" % k, str(v))
    return text


def send(config, to, template, slug, task, number, values, poke=None):
    """One of the kit's letters, signed `factory`, from its template, in `to`'s mailbox, poked. -> its path."""
    import fleetagent
    today, stamp = fleetagent.lib().letter_date(config)
    box = os.path.join(config.correspondence, config.mailbox(to))
    os.makedirs(box, exist_ok=True)
    name = mailnames.build(today, "factory", slug, task=task, wo=number_of(number))
    path, n = os.path.join(box, name), 2
    while os.path.lexists(path):
        path, n = os.path.join(box, name[:-3] + "-%d.md" % n), n + 1
    text = render(template, dict(values, date=stamp, task=task, order=number))
    with open(path, "x", encoding="utf-8") as h:
        h.write(text)
    line = "a letter from the kit: %s" % os.path.basename(path)
    if poke is not None:
        poke(to, line)
    else:
        fleetagent.poke(config, to, None, path)
    return path


def file_letter(config, path):
    """Move a letter the pass acted on to its mailbox's handled/ (same name)."""
    handled = os.path.join(os.path.dirname(path), config.layout["handled"])
    os.makedirs(handled, exist_ok=True)
    os.rename(path, os.path.join(handled, os.path.basename(path)))


def sent_once(config, number, key):
    """True the first time key is claimed for this order (the record keeps it), so a pass run twice sends nothing
    twice even when filing the letter it acted on failed."""
    with Locked(config) as data:
        o = data["orders"].get(number)
        if o is None:
            return False
        sent = o.setdefault("sent", [])
        if key in sent:
            return False
        sent.append(key)
        return True


def letters_in(box, since=None):
    """The letters at the top of a mailbox (not handled/), oldest name first: [(name, path)]; since: none older."""
    out = []
    try:
        names = sorted(n for n in os.listdir(box) if n.endswith(".md") and not n.startswith("."))
    except OSError:
        return []
    for name in names:
        path = os.path.join(box, name)
        try:
            if not os.path.isfile(path) or os.path.islink(path) or (since is not None and os.stat(path).st_mtime < since):
                continue
        except OSError:
            continue
        out.append((name, path))
    return out


def retired_pass(config, now):
    """The first-day faults brief (K8): a retired agent's mailbox, which nothing reads, with letters at its top: Health
    counts them and names the command that files them to the vault, until the mailbox is empty. v21.4 (K7): the
    watcher's line about them is printed once a day (the factory's), Health's stands. -> [(what, outcome)]."""
    import fleetlib
    import fleetmail
    import fleetwatch
    day = fleetlib.letter_date(config, now)[0]
    out = []
    for stem, kind, box, n in fleetmail.retired_waiting(config):
        if n:
            find(config, "retired " + stem, "%s, the retired %s: %s wait in %s/ and nothing reads them: `%s` files them "
                 "to the vault" % (stem, kind, fleetmail.letters_words(n), box, fleetmail.RETIRED_SWEEP), now,
                 cause={"kind": "retired letters", "agent": stem})
            said = any(e.get("kind") == "retired" and e.get("agent") == stem and e.get("day") == day
                       for e in fleetwatch.read_log(config, now))
            if not said:
                fleetwatch.record(config, {"kind": "retired", "agent": stem, "day": day, "t": now})
            out.append((stem, "%s%s waiting in a retired mailbox" % ("not: said today: " if said else "",
                                                                    fleetmail.letters_words(n))))
    return out


def floor_pass(config, now, poke=None):
    """One pass. -> [(what, outcome)]. Never the owner's mailbox; never a letter signed `factory`; nothing before the
    watcher's first-run cutoff (K6: nothing is sent about the past)."""
    if not config.floor["enabled"]:
        return []
    b = _board(config)
    if b:                                   # v19.1: the record unreadable: nothing moves, the notes stay, Health says so
        try:
            b.load_cached(config.vault_dir)
        except (b.Unreadable, OSError) as problem:
            find(config, "board", "the board's record cannot be read, so the floor moves nothing: %s" % problem, now,
                 cause={"kind": "board"})
            return [("board", "the record cannot be read")]
    import fleetwatch
    since = max(fleetwatch.started_at(config, now), own(config).get("since") or 0)   # K6: from the placing
    out = []
    recorded = orders(config)
    # v19.2 (K4): in a converted vault an order's status is its only state, moved by the forms: no work-order letter,
    # typed letter or letter-held order moves it, and the job lists and the loop do what the free-order and idle passes did
    letters = not b
    # 1. a work order filed in a room's mailbox (or already in its handled/) under a number the kit issued: tests out
    for stem, a in config.agents.items() if letters else ():
        if a["type"] != "room":
            continue
        box = os.path.join(config.correspondence, config.mailbox(stem))
        for where in (box, os.path.join(box, config.layout["handled"])):
            for name, path in letters_in(where):
                named = mailnames.parse(name)
                if not named or named["sender"] != legacy_orchestrator(config) or not named["wo"]:
                    continue
                number = order_named(recorded, named["wo"])
                o = recorded.get(number)
                if o and o["stage"] == ISSUED and o["room"] == stem:
                    move(config, number, "tests out", "kit", why="its work order filed", letter=name, now=now)
                    on_dispatched(config, number, now)                # K3: open -> claimed, the order in `orders`
                    out.append((number, "tests out"))
    # 2. the typed letters in the orchestrator's mailbox
    box = os.path.join(config.correspondence, legacy_orchestrator(config))
    for name, path in letters_in(box, since) if letters else ():
        f = typed(path)
        if f.get("From") == "factory" or (mailnames.parse(name) or {}).get("sender") == "factory":
            continue
        sender = (mailnames.parse(name) or {}).get("sender")
        if "Order" in f or "Stage" in f:
            out += on_done(config, name, path, f, now, poke, sender)
        elif "Verdict" in f:
            # the review of #35 (item 1): the one independent check on the floor is the inspector's: its file name's
            # sender and its From line both, or the letter is left for the orchestrator with a finding
            if sender != config.inspector or f.get("From") != config.inspector:
                find(config, name, "a Verdict line from %s (named for %s), not the inspector: nothing moved" % (
                    f.get("From") or "nobody", sender or "nobody"), now)
                out.append((name, "left: a verdict not the inspector's"))
            else:
                out += on_verdict(config, name, path, f, now, poke)
        counted(config, "left" if os.path.exists(path) else "acted", name, now)   # K4: Health's daily counts
    out += recheck(config, now, poke)                                 # #35 (item 4): a task whose order was withdrawn
    if letters:
        out += holds_pass(config, now)                                # K3: held and released, the Board's reading;
        #                                                               v19 (K2): before the stall pokes
        out += stall_pass(config, now, poke)                          # K4: one poke per window
    out += opens_pass(config, now)                                    # K3.1: planned -> open, where the notes say
    out += retired_pass(config, now)                                  # first-day faults (K8): a retired mailbox
    if b:
        try:                                                          # the first-day faults brief (K4): a held task
            import heldtasks                                          # with no order released, as holds_pass did
            out += heldtasks.release_pass(config, now)                # before the record
            with Locked(config, orders=False) as data:
                data["holds_unread"] = False
        except Exception as problem:                                  # its sources unreadable: no change on a guess
            with Locked(config, orders=False) as data:
                data["holds_unread"] = True
            find(config, "holds", "the kit could not read what holds the tasks with no order: %s" % (
                type(problem).__name__), now, cause={"kind": "holds"})
        try:
            out += met_pass(config, now)                              # the third review of #45: nothing to build
            with Locked(config, orders=False) as data:
                data.pop("met_failing", None)
        except Exception as problem:                                  # the fourth (10): the vault refused; the pass
            with Locked(config, orders=False) as data:               # goes on, and it is tried on the next; the
                first = data.setdefault("met_failing", now)           # fifth (4): named after floor.stall_hours
            if halt.elapsed(config, first, now) >= config.floor["stall_hours"] * 3600:
                find(config, "board", "the kit's check orders (tasks whose every requirement is already met) have "
                     "not been written for %d h: %s" % (halt.elapsed(config, first, now) // 3600, str(problem)[:200]), now,
                     cause={"kind": "met failing"})
    if letters:
        out += free_order_pass(config, now, poke)                     # v18.5 (K10): a held order's room, its next
        try:
            out += idle_pass(config, now)                             # v18.5 (K12): a room idle with a free order
        except Exception:                                             # a measure: the pass goes on without it
            pass
    out += overturned_pass(config, now)                               # v18.5 (K1): an overturned default's task, again
    if b:
        try:                                                          # v19.3 (K8): the resolution doc, when it changed
            import resolutions
            resolutions.write(config, now)
            failed = False
        except Exception as problem:                                  # a page: the pass goes on, and Health says so
            failed = True
            find(config, "resolutions", "the kit could not write the resolution doc: %s" % str(problem)[:200], now,
                 cause={"kind": "resolutions"})
        with Locked(config, orders=False) as data:                   # the finding stands until a write succeeds
            data["resolutions_failed"] = failed
        try:
            planner_waits(config, now)                                # v19.3: a task the planner has not reached
        except Exception:
            pass
        try:
            planner_gaps(config, now)                                 # the review of #45 (spec 3): ... and its gaps
        except Exception:
            pass
        try:
            openings_waits(config, now)                               # the third review of #45 (5): the goals held
        except Exception:
            pass
        try:
            escalated_gaps(config, now)                               # ... (spec 6): and the owner's
        except Exception:
            pass
        try:
            met_waits(config, now)                                    # the fourth review of #45 (1): a check order
        except Exception:
            pass
    try:                                                              # the review of #41: a skipped task is never silent
        waits = waiting_open(config)
        with Locked(config, orders=False) as data:
            data["waiting"] = waits
    except Exception:
        pass
    out += apply_writes(config, now)                                  # K3: each note written and committed alone
    if b:
        try:
            b.commit_moved(config.vault_dir)                          # v21.11 (K5): moves made before it, once
        except (OSError, b.Unreadable):                               # the repository did not take it: next pass
            pass
    if b:                                       # v19.2 (K8): a task with orders, and a goal, at its worked-out state
        try:
            for c in b.derive(config.vault_dir, now, hold=planning(config)):
                out.append((c["id"], c["worked_out"]))
            with Locked(config, orders=False) as data:
                data.pop("derive_waiting", None)
        except OSError as problem:              # the vault's repository did not take it (its index held): next pass
            with Locked(config, orders=False) as data:
                first = data.setdefault("derive_waiting", now)
            if halt.elapsed(config, first, now) >= config.floor["stall_hours"] * 3600:
                find(config, "board", "the kit's worked-out states have waited %d h for the vault's repository: %s"
                     % (halt.elapsed(config, first, now) // 3600, str(problem)[:200]), now, cause={"kind": "derive"})
        import closing                          # v22.3: the two lists' own pass, on the states just worked out
        try:
            out += closing.follow(config, now)
            with Locked(config, orders=False) as data:
                data.pop("lists_failing", None)
        except Exception as problem:            # tried again at the next pass; named once it has failed floor.stall_hours
            with Locked(config, orders=False) as data:
                first = data.setdefault("lists_failing", now)
            if halt.elapsed(config, first, now) >= config.floor["stall_hours"] * 3600:
                find(config, "lists", "the kit's pass over the phases' two lists has failed for %d h: %s" % (
                    halt.elapsed(config, first, now) // 3600, str(problem)[:200]), now, cause={"kind": "lists failing"})
    clear_findings(config, now)                                       # #35 (item 10): until the cause is gone
    return out


def on_done(config, name, path, f, now, poke, sender=None):
    number = order_named(orders(config), f.get("Order"))                    # #35 (item 7); v19: the one reading
    stage, commit = f.get("Stage", ""), f.get("Commit", "")
    o = orders(config).get(number)
    if o is None:
        find(config, name, "Order %r names no order the kit issued" % number, now)
        return [(name, "left: no such order")]
    if f.get("From") != o["room"] or sender != o["room"]:      # the review of #35 (item 1): the name's sender too
        find(config, name, "%s is %s's order, not %s's (named for %s)" % (number, o["room"], f.get("From"), sender), now)
        return [(name, "left: not the order's room")]
    if stage not in DONE_STAGES:
        find(config, name, "Stage %r is neither tests nor code" % stage, now)
        return [(name, "left: no stage")]
    if not COMMIT_RE.match(commit):
        find(config, name, "Commit %r is not a commit" % commit, now)
        return [(name, "left: no commit")]
    if stage == "tests":
        if o["stage"] not in ("tests out", "tests returned") or o.get("kit_stopped"):
            find(config, name, "a tests done for %s, which is %s" % (number, o["stage"]), now)
            return [(name, "left: not at the tests stage")]
        if sent_once(config, number, "inspection:%s" % commit):
            send(config, config.inspector, "inspection.md", "inspection", o["task"], number,
                 {"inspector": config.inspector, "commit": commit, "done": name, "passes_when": passes_when(path)}, poke)
        move(config, number, "tests with the inspector", "kit", commit=commit, why=name, now=now)
        file_letter(config, path)
        return [(number, "tests with the inspector")]
    if o["stage"] != "code out":
        find(config, name, "a code done for %s, which is %s" % (number, o["stage"]), now)
        return [(name, "left: not at the code stage")]
    move(config, number, "code done", "kit", commit=commit, why=name, now=now)
    file_letter(config, path)
    on_code_done(config, number, now, poke)                           # K3: every order done: proposed done
    return [(number, "code done")]


def on_verdict(config, name, path, f, now, poke):
    value, task, commit = f.get("Verdict", ""), f.get("Task", ""), f.get("Commit", "")
    if value not in VERDICTS:
        find(config, name, "Verdict %r is none of the four" % value, now)
        return [(name, "left: no verdict")]
    if value not in ("tests accepted", "tests rejected"):
        return on_task_verdict(config, name, path, f, now, poke)          # K3: done accepted, done not accepted
    if any(name in (o.get("verdicts") or [])[1:] for o in orders(config).values()):      # #35 (D): placed back too
        return [(name, "left: the second rejection, the orchestrator's")]  # #35 (item 4): left on purpose, no finding
    # fail closed: the order's task, its tests commit as the room reported it, and the order with the inspector
    found = [o for o in orders(config).values() if o["task"] == task and o["commits"].get("tests") == commit
             and o["stage"] == "tests with the inspector"]
    if len(found) != 1:
        find(config, name, "%s names no order of %s with the inspector at tests commit %s: nothing released" % (
            value, task, commit), now)
        return [(name, "left: no order matches")]
    o = found[0]
    number = o["number"]
    if value == "tests accepted":
        if sent_once(config, number, "code-stage:%s" % commit):
            send(config, o["room"], "code-stage.md", "code-stage", task, number,
                 {"room": o["room"], "commit": commit, "verdict": name, "work_order": o.get("letter") or number}, poke)
        move(config, number, "code out", "kit", why=name, now=now)
        file_letter(config, path)
        return [(number, "code out")]
    verdicts = list(o.get("verdicts") or []) + [name]
    if len(verdicts) >= 2:                                # a second rejection is the orchestrator's
        if sent_once(config, number, "rejected-twice"):
            send(config, legacy_orchestrator(config), "rejected-twice.md", "rejected-twice", task, number,
                        {"room": o["room"], "orchestrator": legacy_orchestrator(config), "commit": commit,
                         "verdicts": "\n".join("- `%s`" % v for v in verdicts)},
                        poke)
        move(config, number, "tests returned", "kit", why=name, verdicts=verdicts, kit_stopped=True, now=now)
        return [(number, "tests rejected twice: the orchestrator's")]
    if sent_once(config, number, "tests-returned:%s" % commit):
        send(config, o["room"], "tests-returned.md", "tests-returned", task, number,
             {"room": o["room"], "commit": commit, "verdict": name}, poke)
    move(config, number, "tests returned", "kit", why=name, verdicts=verdicts, rejections=o.get("rejections", 0) + 1, now=now)
    file_letter(config, path)
    return [(number, "tests returned")]


# ---------------------------------------------------------------- K6: a running factory's orders in flight
def reports_on(name):
    """A room's letter that reports a stage of an order: the done template's names, -done or -commits."""
    stem = name[:-3]
    return stem.endswith("-done") or "-done-" in stem or stem.endswith("-commits") or "-commits-" in stem


def in_flight(config):
    """The work orders a running factory has in flight that the record does not hold: each work order the orchestrator
    filed in a room's mailbox (or its handled/), its task not done. Each is read from the letters already filed, the
    orchestrator's mailbox and its handled/, oldest first, as the pass reads them; where a room's report cannot be read
    exactly, stage None: the orchestrator's to place. -> [{order, task, room, stage, commits, letter, why}]"""
    recorded = orders(config)
    found = {}
    for stem, a in config.agents.items():
        if a["type"] != "room":
            continue
        box = os.path.join(config.correspondence, config.mailbox(stem))
        for where in (box, os.path.join(box, config.layout["handled"])):
            for name, path in letters_in(where):
                named = mailnames.parse(name)
                task = typed(path).get("Task") if named and named["wo"] else None        # its name carries the order alone
                if not task or named["sender"] != legacy_orchestrator(config) or not naming.TASK_RE.fullmatch(task):
                    continue
                number = naming.order(named["wo"], "work", task)
                if order_named(recorded, number) or number in found or task_state(config, task, pending=False) == "done":
                    continue
                found[number] = {"order": number, "task": task, "room": stem, "stage": "tests out",
                                 "commits": {}, "letter": name, "why": None}
    box = os.path.join(config.correspondence, legacy_orchestrator(config))
    about = []
    for where in (box, os.path.join(box, config.layout["handled"])):
        for name, path in letters_in(where):
            try:
                about.append((os.stat(path).st_mtime, name, path))
            except OSError:
                continue
    for _, name, path in sorted(about):
        named = mailnames.parse(name) or {}
        f = typed(path)
        if f.get("From") == "factory" or named.get("sender") == "factory":
            continue
        if "Verdict" in f:
            match = [p for p in found.values() if p["stage"] == "tests with the inspector" and p["task"] == f.get("Task")
                     and p["commits"].get("tests") == f.get("Commit")]
            if len(match) == 1 and f["Verdict"] in ("tests accepted", "tests rejected"):
                match[0]["stage"] = "code out" if f["Verdict"] == "tests accepted" else "tests returned"
            continue
        number = order_named(found, named["wo"] if named.get("wo") else f.get("Order"))
        p = found.get(number)
        if p is None or p["stage"] is None or named.get("sender") != p["room"] or not reports_on(name):
            continue
        stage, commit = f.get("Stage"), f.get("Commit", "")
        if order_named(found, f.get("Order")) != number or stage not in DONE_STAGES or not COMMIT_RE.match(commit):
            p["stage"], p["why"] = None, "%s has no Order, Stage and Commit lines the kit can read" % name
        elif stage == "tests":
            p["stage"], p["commits"]["tests"] = "tests with the inspector", commit
        else:
            p["stage"], p["commits"]["code"] = "code done", commit
    return [found[n] for n in sorted(found, key=lambda n: number_of(n) or 0)]


def place(config, now, dry=False):
    """K6, at install: the orders in flight placed at their stages, an unreadable one `unplaced` (the orchestrator's,
    once); nothing sent, and from now on the pass reads only letters filed after the placing. dry: the plan's list,
    nothing written. -> in_flight()'s list."""
    found = in_flight(config)
    if dry:
        return found
    with Locked(config) as data:
        for p in found:
            if p["order"] in data["orders"]:
                continue
            order = {"number": p["order"], "task": p["task"], "room": p["room"], "stage": p["stage"] or UNPLACED,
                     "commits": dict(p["commits"]), "issued_at": now, "moved_at": now, "rejections": 0, "verdicts": [],
                     "letter": p["letter"], "placed": True}
            order["waits_on"] = waits_on(config, order)
            data["orders"][p["order"]] = order
            data["next"] = max(data.get("next") or 1, (number_of(p["order"]) or 0) + 1)
        data.setdefault("since", now)
    for p in found:
        log(config, {"kind": "place", "order": p["order"], "stage": p["stage"] or UNPLACED, "why": p["why"], "t": now})
    return found


def plan_lines(found, resume=()):
    """The install plan's lines for in_flight()'s list, and the tasks to resume (to_resume): the board takes an
    order with no stage as new and opens it on its room's list, and a claimed task with no order is a job of the planner's."""
    placed = ["%s at %s" % (p["order"], p["stage"]) for p in found if p["stage"]]
    out = ["work orders in flight: %s (placed by the install; nothing sent about them)" % ", ".join(placed)] if placed else []
    for p in found:
        if p["stage"]:
            continue
        out.append("%s (%s, %s): no stage the kit can read (%s); the board takes it as new, and the kit's first "
                   "pass opens it on %s' job list, or holds it on what it waits for"
                   % (p["order"], p["task"], p["room"], p["why"], p["room"]))
    if resume:                               # the review of #35 (item 3)
        out.append("tasks claimed with no work order: %s (the planner writes their orders)" % ", ".join(resume))
    return out


ALREADY_UP = "its session is up already, or being started by another"          # v21.8: factory-up's exit 3
START_FAILED = "the start failed (on Health)"
CLOSED = "its session was closed during the start (factory down)"               # v21.8: factory-up's exit 5
OCCUPIED = "something else is open in its session (on Health)"                 # v21.8: factory-up's exit 4
START_AGAIN_MINUTES = 15          # v21.8: a start that failed is tried again by the job loop after this long


def session_start(config, stem, prompt, model=None, asked=None):
    """Start the agent's session fresh, `factory-up up <stem>`, with prompt as its first (CLAUDE_ARGS, one argument).
    asked (v2.0.0): agentup.asked's, taken before the stop this start follows: the owner's down since ends it.
    model (v19.3, K1): this start's model, in place of the agent's (FACTORY_START_MODEL). -> None, or why it did not
    start (v21.8): a job is told only to a session that started with it."""
    import shlex
    import subprocess
    if halt.door(config):                      # V20, the halt (H2): no session started for a job; the job waits
        return "the factory is halted"
    env = dict(os.environ, CLAUDE_ARGS=shlex.quote(prompt), FACTORY_START_WAIT="0")   # another start's lock: next pass
    env.update(asked or {})
    env.pop("FACTORY_START_MODEL", None)       # v21.11: none left over from another start
    if model:
        env["FACTORY_START_MODEL"] = model
    import fleetwatch
    with fleetwatch.beating(config):
        try:
            r = subprocess.run([os.path.join(KIT, "bin", "factory-up"), "up", "--job", stem], capture_output=True, text=True, env=env)
        except OSError as e:                   # a prompt past 128 KB, Linux's bound on one argument, is one
            start_result(config, stem, 1, "", "factory-up could not be run: %s" % (e.strerror or e))
            return START_FAILED
    if r.returncode == 3:                      # another start of it came first: no fault, and no start of ours
        return ALREADY_UP
    if r.returncode == 5:                      # the owner's `factory down`: no fault either
        return CLOSED
    if r.returncode != 0 and halt.door(config):    # it came after the look above, and factory-up refused: no fault
        return "the factory is halted"
    start_result(config, stem, r.returncode, r.stdout, r.stderr)
    return None if r.returncode == 0 else OCCUPIED if r.returncode == 4 else START_FAILED


def start_failed(config, stem, now, minutes=START_AGAIN_MINUTES):
    """v21.8: whether the kit's last start of this agent failed within so many minutes. Each try may wait a minute for
    claude, so the loop does not make one every pass."""
    last = (own(config).get("start_refused") or {}).get(stem) or {}
    return bool(last) and halt.elapsed(config, last.get("t") or 0, now) < minutes * 60


def starts_seen(config, running):
    """v21.8: a failed start named on Health is over once claude runs in that agent's session, whoever started it."""
    if any(running(stem) for stem in (own(config).get("start_refused") or {}) if stem in config.agents):
        with Locked(config, orders=False) as data:
            for stem in [s for s in data.get("start_refused") or {} if s in config.agents and running(s)]:
                data["start_refused"].pop(stem)


def start_result(config, stem, code, out, err, now=None):
    """The fourth review of #48 (2): a start factory-up refused (its own factory check, a port, settings) is a red
    finding on Health, with factory-up's words, kept until a start of that agent goes through."""
    now = time.time() if now is None else now
    with Locked(config, orders=False) as data:
        refused = data.setdefault("start_refused", {})
        if code == 0:
            refused.pop(stem, None)
            return
        lines = [ln.strip() for ln in ((err or "") + "\n" + (out or "")).splitlines() if ln.strip()]
        # v21.8: its own, not the stop's or conda's; a bare `not started` follows its environment's, which says why
        lines = [ln for ln in lines if not ln.startswith("!! one or more agents were killed")] or lines
        named = [ln for ln in lines if ln.startswith("!! %s:" % stem) and ln != "!! %s: not started" % stem]
        why = named[-1] if named else lines[0] if lines else "factory-up exited %s and said nothing" % code
        refused[stem] = {"t": now, "why": why[:400]}
    find(config, stem, "the kit could not start %s: %s" % (stem, why[:400]), now,
         cause={"kind": "start refused", "agent": stem})


def fleetagent_poke(config, stem, line):
    import fleetagent
    return fleetagent.poke(config, stem, None, None, line=line)


def session_stop(config, stem):
    import subprocess
    subprocess.run([os.path.join(KIT, "bin", "factory-up"), "close", stem], capture_output=True)    # v21.10: not the owner's down


def session_holds(config, stem):
    """v21.8: what the agent's session is read to hold (bin/agentup.py's states), or None: no session, or none read."""
    import agentup
    return agentup.states().get(config.session(stem))


def task_rank(props):
    try:
        return float(props.get("rank"))
    except (TypeError, ValueError):
        return float("inf")


def carried_home(config):
    """v18.5 (K6): {task: the goal it was carried to last}, from the goals' `carried forward::` lines (the receiver is
    the line's `to`; else the task's own goal when it is another goal's task; else the one goal whose after: names the
    giver). A line that names no receiver carries nothing."""
    import board
    return _carried_to([(os.path.basename(rel)[:-3], text) for rel, text in
                        board.note_texts(config.vault_dir, "Goals")],      # v19.1: from the record, once converted
                       lambda task: task_props(config, task).get("goal"))


def carried_now(config):
    """v21.11 (K2): board.carried_goals for a caller with no record in hand; carried_home in a vault that has no record."""
    b = _board(config)
    return b.carried_goals(b.load_cached(config.vault_dir)) if b else carried_home(config)


def _carried_to(texts, goal_of):
    import vaultnotes
    import board
    goals = board.carried_lines(texts)
    # the review of #39: a line naming another goal's task carries it into that goal, where it already lives
    names = {item["task"] for g in goals.values() for item in g["carried"]}
    task_goal = {t: vaultnotes.board_id(goal_of(t)) for t in names if goal_of(t)}
    out = {}
    for task, chain in vaultnotes.carried_chain(goals, task_goal).items():
        last = [to for _, to, _ in chain if to]
        if last:
            out[task] = last[-1]
    return out


def _standing(config):
    """v22.3: what the two lists say (bin/closing.py), or None where no phase has them."""
    b = _board(config)
    if not b:
        return None
    import closing
    st = closing.of(b.load_cached(config.vault_dir))
    return st if st.on else None


@one_look
def board_tasks(config):
    """Every task note but the vault's own chores: [(rank, task, state, its goal's state)]. v18.5 (K6): a carried
    task is its receiving goal's, and comes before that goal's own tasks."""
    import vaultnotes
    out, goals = [], {}
    import board
    try:
        carried = carried_now(config)
        found = board.note_texts(config.vault_dir, "Tasks")         # v19.1: from the record, once converted
    except board.Unreadable:
        return []                                                     # the record unreadable: nothing moves
    st = _standing(config)
    writes = own(config).get("task_writes") or []
    for rel, _ in found:
        task = os.path.basename(rel)[:-3]
        props = task_props(config, task)
        if props.get("component") == "vault":
            continue
        goal = vaultnotes.board_id(props["goal"]) if props.get("goal") else None
        goal = carried.get(task, goal)
        if goal not in goals:
            goals[goal] = goal_state(config, goal) if goal else None
        out.append((task_rank(props), task, task_state(config, task, props=props, writes=writes),
                    "working" if st is not None and st.working(task) else goals[goal]))
    return sorted(out, key=lambda r: (r[1] not in carried, r[0], naming.sort_key(r[1])))


def tasks_with_orders(config):
    """The tasks with an order not withdrawn: the kit's record (with_orders) and, in a converted vault, the board's."""
    import board
    have = set(with_orders(config))
    if board.exists(config.vault_dir):
        try:
            rec = board.load(config.vault_dir)
        except board.Unreadable:
            return have
        have |= {o.get("task") for o in rec.orders.values() if o.get("task") and o.get("status") != "withdrawn"}
    return have


NOT_A_ROOM = ("vault", "owner")      # v19: a chore of these components is never the kit's to hand out


def no_orders_for(task, rec=None):
    """Whether no work order is written for a task: a chore of the vault's or the owner's. v2.0.0 (K1): one of the owner's
    with a run of his to ask for (`run:: owner`), and no step he takes himself first, has one, for the agent that files the
    request: nobody was told. (K4): and one that owes the tests of a requirement the spec dropped (rec), which an order retires."""
    import board
    front = task.get("front") or {}
    left = left_of(board.requirements(task))
    if rec is not None and front.get("component") != "vault" and len(runs_of(left)) == len(left) and any(      # no step of his own first
            board.specreqs.is_removed(r) for r in board.requirements(task) if r["id"] in board.owed(rec, task["id"])):
        return False
    if front.get("type") != "chore" or front.get("component") not in NOT_A_ROOM:
        return False
    return front["component"] != "owner" or _asks(board.requirements(task)) != "run"


def run_asked(rec, tid):
    """Whether an owner's chore waits for him already: a run request for it, or held with no order (bin/heldtasks.py ends that)."""
    import board
    front = rec.tasks[tid].get("front") or {}
    return front.get("component") == "owner" and (
        front.get("state") == "held" and bool(front.get("holds")) and not board.task_orders(rec, tid)
        or any(not r.get("result") and board.run_task(rec, r) == tid for r in rec.runs.values()))


def left_of(requirements):
    """Those not recorded met, nor dropped by the spec (v2.0.0, K4)."""
    return [r for r in requirements if not any(str(l).strip().startswith(("met::", "removed::")) for l in r.get("lines") or [])]


def runs_of(requirements):
    """Those the owner runs."""
    return [r for r in requirements if any(re.match(r"\s*run::\s*owner\b", str(l)) for l in r.get("lines") or [])]


def _asks(requirements):
    """"run" when those not met are each the owner's to run (`run:: owner`); "rest" when a step of his own is among them, which no
    order can cover: his first; None when no run is left to ask for."""
    left = left_of(requirements)
    runs = runs_of(left)
    return None if not runs else "run" if len(runs) == len(left) else "rest"


def kit_hands(config, task):
    """v19 (the owner's default): the kit hands out no chore that is not a room's (a `component: vault` or
    `component: owner` chore: the vault's own, the owner's), and no task with a wait not met (unmet_waits)."""
    props = task_props(config, task)
    if props.get("type") == "chore" and props.get("component") in NOT_A_ROOM:
        return False
    return not unmet_waits(config, props)


def owner_steps(config):
    """{id: done (a date) or None} of every owner's step in the goals' `setup::` blocks, read as the check reads them."""
    import vaultnotes
    import board
    out = {}
    for _, text in board.note_texts(config.vault_dir, "Goals"):
        try:
            props, body = vaultnotes.front_matter(text)
            setup, _ = vaultnotes.parse_setup(body)
        except vaultnotes.Malformed:
            continue
        if True:
            for item in setup or []:
                if item.get("part") == "owner" and item.get("id"):
                    out[item["id"]] = item.get("done")
    return out


def unmet_waits(config, props, steps=None):
    """The review of #41: a task's waits not met, read as the check reads them: a task's, met when that task is done;
    `setup:<id>`, met when the owner's step is ticked. A wait the kit cannot read is not met."""
    import vaultnotes
    out = []
    for w in props.get("waits_for") or []:
        w = vaultnotes.board_id(w) or str(w).strip()             # a link or a bare name, as the check reads it
        if w.startswith("setup:"):
            steps = owner_steps(config) if steps is None else steps
            if not steps.get(w[len("setup:"):]):
                out.append(w)
        elif task_props(config, vaultnotes.board_id(w)).get("state") != "done":
            out.append(vaultnotes.board_id(w) or w)
    return out


@one_look
def waiting_open(config):
    """The review of #41: the working goal's open tasks the kit does not hand out for a wait not met, each with its
    waits ([{task, on}]); the owner's and the vault's chores are not among them (Health lists the owner's as his)."""
    steps = owner_steps(config)
    out = []
    for _, t, state, goal in board_tasks(config):
        if state != "open" or goal != "working":
            continue
        props = task_props(config, t)
        if props.get("type") == "chore" and props.get("component") in NOT_A_ROOM:
            continue
        on = unmet_waits(config, props, steps)
        if on:
            out.append({"task": t, "on": on})
    return out


def owner_chores_at(vault_dir):
    """v19: the owner's chores not done ({task, state, run}, by ID), read from the board's notes: Health lists them as his.
    run: _asks of it, whether what he does of it comes to him as an agent's run request."""
    import vaultnotes
    import board
    out = []
    try:
        found = board.note_texts(vault_dir, "Tasks")
    except board.Unreadable:
        found = []
    for rel, text in found:
        try:
            props, body = vaultnotes.front_matter(text)
        except vaultnotes.Malformed:
            continue
        if props.get("type") == "chore" and props.get("component") == "owner" and props.get("state") != "done":
            under = [[]]
            for line in body:
                if vaultnotes.REQ_LINE_RE.match(line) or vaultnotes.spec_line(line):
                    under.append([])
                else:
                    under[-1].append(line)
            out.append({"task": props.get("id") or os.path.basename(rel)[:-3], "state": props.get("state"),
                        "run": _asks([{"lines": lines} for lines in under[1:]])})
    return sorted(out, key=lambda c: naming.sort_key(c["task"]))


def with_orders(config):
    """The tasks with an order in the kit's record, a withdrawn one aside."""
    return {o["task"] for o in orders(config).values() if o["stage"] != WITHDRAWN}


@one_look
def left_elsewhere(config):
    """The tasks of goals that are not working that the kit leaves: open, or claimed or held with no order (the
    re-review of #35, B). Health counts them."""
    have = with_orders(config)
    return [t for _, t, state, goal in board_tasks(config) if goal != "working"
            and (state == "open" or (state in ("claimed", "held") and t not in have))]


@one_look
def to_resume(config, but=None):
    """The review of #35 (item 3), the re-review (B): the claimed tasks of the working goal with no order in the kit's
    record (claimed before the install, or whose grounding stopped before its first number, or whose hold has lifted),
    by the board's order: groundings to resume, each in turn, before any open task. A held task waits on someone else
    and blocks nothing; once its hold lifts it is here. but: the task under way, left out."""
    have = with_orders(config)
    return [t for _, t, state, goal in board_tasks(config)
            if state == "claimed" and goal == "working" and t not in have and t != but
            and task_props(config, t).get("component") not in NOT_A_ROOM]


def open_waits(config, now):
    """The review of #35 (item 5): an open task of a working goal that has waited floor.stall_hours unstarted is named
    on Health, once."""
    st = _standing(config)                       # v22.3 (K2): punch-list work waits its turn
    tasks = [t for _, t, state, goal in board_tasks(config) if state == "open" and goal == "working"
             and (st is None or st.goal_work(t))]
    with Locked(config, orders=False) as data:
        seen = data.setdefault("open_since", {})
        for t in list(seen):
            if t not in tasks:
                del seen[t]
        for t in tasks:
            seen.setdefault(t, now)
        since = dict(seen)
    for t in tasks:
        if halt.elapsed(config, since[t], now) >= config.floor["stall_hours"] * 3600:
            find(config, t, "%s has waited open %d h: no one has started it" % (t, (halt.elapsed(config, since[t], now)) // 3600), now,
                 cause={"kind": "task", "task": t, "state": "open"})


# ---------------------------------------------------------------- v19.3 (K1): the planner, one job a session
SPEC_DIR = "Specs"
PLANNER_PROMPTS = {
    "spec": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, the spec changed in "
             "%(n)d commit%(s)s (%(names)s)%(moved)s. Plan from it as method/planning.md says: the phases' goals and "
             "tasks it moves, and a gap for what you cannot plan. When your work is filed, `factory board idle "
             "%(stem)s`: you are stopped, and started fresh for the next job."),
    "orders": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, task %(task)s "
               "%(asks)s%(ran)s. Write its orders as method/planning.md says, or a gap for what you cannot "
               "write. When your work is filed, `factory board idle %(stem)s`: you are stopped, and started fresh for "
               "the next job."),
    "phase": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, phase %(phase)s "
              "%(what)s. Plan it as method/planning.md says (Planning a phase): its goals and "
              "tasks, and a gap for what you cannot plan. When your work is filed, `factory board idle %(stem)s`: you "
              "are stopped, and started fresh for the next job."),
    "list": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, %(what)s. Do it as "
             "method/closing-a-phase.md says; factory board lists %(phase)s shows both lists. When your work is filed, "
             "`factory board idle %(stem)s`: you are stopped, and started fresh for the next job."),
    "sorting": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, %(what)s. Do it as "
                "method/planning.md says (Sorting); factory board sort lists them. When about 20 are sorted, or none is left, "
                "`factory board idle %(stem)s`: you are stopped, and started fresh for the rest."),
    "stuck": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, order %(order)s of "
              "task %(task)s is stuck by denials%(failed)s%(ran)s. Read the inspector's notes (factory board show %(order)s) and write "
              "its replacement as method/planning.md says. When your work is filed, `factory board idle %(stem)s`: you "
              "are stopped, and started fresh for the next job."),
    "version": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, the %(version)s was not made, and "
                "nothing changed. Read why (factory board show %(order)s): it names each space that failed. Write the orders that make "
                "those spaces work on both versions, then ask again after them, `factory board add version ... --why \"<why>\" --after "
                "<wo>,...`, which takes its place; or give it up, `factory board withdraw %(order)s --why \"<why>\"`. When your work is "
                "filed, `factory board idle %(stem)s`: you are stopped, and started fresh for the next job."),
    "question": ("The kit started you for one job on your list (factory board jobs %(stem)s): %(id)s, a question %(by)s put to "
                 "you, which holds %(orders)s. Read it (factory board show %(question)s) and answer it, `factory board "
                 "answer %(question)s \"<answer>\"`; what only the vault or the owner can decide is a gap, and the answer names "
                 "it. When your work is filed, `factory board idle %(stem)s`: you are stopped, and started fresh for the "
                 "next job."),
}
PICKED_ONCE = ("picked", "reported", "confirmed", "done", "stuck")


def read_log(config):
    """The floor's log, oldest first."""
    try:
        with open(log_path(config), encoding="utf-8") as h:
            return [json.loads(line) for line in h if line.strip()]
    except (OSError, ValueError):
        return []


def _vault_git(config, *args):
    import subprocess
    r = subprocess.run(["git", "-C", config.vault_dir] + list(args), capture_output=True, encoding="utf-8",
                       errors="replace")
    return r.stdout if r.returncode == 0 else None


def vault_head(config):
    out = _vault_git(config, "rev-parse", "HEAD")
    return out.strip() if out else None


def spec_jobs(config, seen, now=None):
    """The spec commits since seen, oldest first, grouped: a commit within planner.settle_minutes of the one before it
    joins its job; a job is on the list once its last commit is settle_minutes old. A commit that touches no spec page
    (the board's record, a note the kit renders, a decision) is none of them. `Moved: <id>, ...` lines in a commit's
    message (the vault's change-order command writes them) name the requirements it moved."""
    if not seen:
        return []
    out = _vault_git(config, "-c", "core.quotepath=off", "log", "--no-renames", "--reverse", "--format=%x1e%H%x1f%ct%x1f%B%x1f", "--name-only",
                     "%s..HEAD" % seen, "--not", "--glob=refs/factory/befor[e]", "--", SPEC_DIR)     # not an older factory's own (bin/takein.py)
    if not out:
        return []
    import board
    settle = config.planner_settings["settle_minutes"] * 60
    groups = []
    for chunk in out.split("\x1e")[1:]:
        parts = chunk.split("\x1f")
        if len(parts) < 4:
            continue
        sha, t, body, names = parts[0], int(parts[1]), parts[2], [n for n in parts[3].split("\n") if n.strip()]
        if board.is_renaming(body):
            continue                          # v2.0.0 (K2): the kit gave a goal or a task its new name in a spec's page
        moved, replaces = ([m.strip() for line in body.splitlines() if line.startswith(key)
                            for m in line[len(key):].split(",") if m.strip() and m.strip() != "none"]
                           for key in ("Moved:", "Replaces:"))   # the fourth review of #45 (4): and Replaces
        if groups and t - groups[-1]["t"] <= settle:
            g = groups[-1]
        else:
            g = {"commits": [], "names": [], "moved": [], "replaces": [], "t": t, "hand": 0}
            groups.append(g)
        if not any(line.startswith("Change-order:") for line in body.splitlines()):
            g["hand"] += 1                    # the review of #45 (spec 9): a commit whose Moved list the kit cannot know
        g["commits"].append(sha)
        g["t"] = t
        g["names"] += [n for n in names if n not in g["names"]]
        g["moved"] += [m for m in moved if m not in g["moved"]]
        g["replaces"] += [m for m in replaces if m not in g["replaces"]]
    return [{"id": "spec@" + g["commits"][-1][:8], "kind": "spec", "commits": g["commits"], "names": g["names"],
             "moved": g["moved"], "replaces": g["replaces"], "hand": g["hand"], "settled_at": g["t"] + settle}
            for g in groups if now is None or now - g["t"] >= settle]


def moved_words(job, carried):
    """The spec job's start, on what moved (the review of #45, spec 9): the change orders' Moved lists, each with the
    tasks that carry it; exactly those only when no commit came by hand; and a change order that moved nothing says
    so, which no list cannot."""
    built = [i for i in job.get("replaces") or [] if all(", done" in t for t in carried.get(i) or [])]       # an open one has it already
    # the fourth review of #45 (4): a built section's change waits in a callout
    tail = ("; built, so its change waits in the page's pending callout: %s, each changed by a new task that "
            "lists it (`add requirement <task> --spec <it>`), never by the done task that carries it" % ", ".join(built)) if built else ""
    return _moved_words(job, carried) + tail


def _moved_words(job, carried):
    hand = job.get("hand") or 0
    n = len(job.get("commits") or [])
    by_hand = "%d commit%s by hand, which name nothing moved: read %s diff%s too" % (
        hand, "" if hand == 1 else "s", "its" if hand == 1 else "their", "" if hand == 1 else "s")
    if job.get("moved"):
        again = [i for i, to_do in (job.get("dropped") or {}).items() if to_do]
        listed = ", ".join("%s (on %s)%s" % (m, ", ".join(carried.get(m) or []) or "no task", "" if (job.get("dropped") or {}).get(m, True)
                                             else ": dropped, nothing to do") for m in job["moved"])
        gone = "; dropped by the spec, each to be listed again on its open task, or on a new one where that is done (`add requirement " \
               "<task> --spec <it>`), so that its tests are retired: %s" % ", ".join(again) if again else ""
        if hand:
            return "; the requirements its change orders moved, each with the tasks that carry it: %s%s; and %s" % (
                listed, gone, by_hand)
        return "; the requirements it moved, each with the tasks that carry it: %s (no other task changes; one still open reads the new words " \
               "by itself, and a done one is never changed: a new task lists it, `add requirement <task> --spec <it>`)%s" % (listed, gone)
    if n and not hand:
        return "; its change order%s moved no requirement (prose only): read the diff for what else it changes" % (
            "" if n == 1 else "s")
    return ""


def _picked_once(o):
    if o.get("picked_at") or o.get("status") in PICKED_ONCE:
        return True
    return o.get("status") == "held" and any(l.get("kind") in ("question", "run") or
                                             (l.get("kind") == "order" and l.get("id") not in (o.get("after") or []))
                                             for l in o.get("links") or [])


def _last_orders(orders):
    """A task's last orders: those no other order of the task comes after (its code orders, in tests-and-code)."""
    before = {a for o in orders for a in o.get("after") or []}
    return [o for o in orders if o["id"] not in before]


def phase_open(rec, goal):
    """Whether a goal's phase is signed open and not closed; a goal that names no phase the board has, or a board with
    no phases, goes by the goal working (a factory before phases were signed)."""
    g = rec.goals.get(goal) or {}
    number = str((g.get("front") or {}).get("phase") or "")
    p = next((p for p in rec.phases.values() if str(p.get("number")) == number), None) if number else None
    if p is None:
        return (g.get("front") or {}).get("state") == "working"
    return bool(p.get("opened")) and not p.get("closed")


def order_jobs(rec, config=None):
    """The tasks nearing opening with no work orders: in an open phase, not done, not a chore of the vault's or the
    owner's (no_orders_for), with no order and no open gap holding it, and every task it waits for with its last order picked (each of
    its last orders: none comes after them); none waiting: near once its phase opens. By rank. v21.11 (K2): a carried task's
    phase is its receiving goal's, as opens_pass has it: its own is over once that goal is accomplished. config (v2.0.0, part 2):
    a task whose space takes no order is left out, since the board would refuse it; `factory check` names it."""
    import board
    by_task = {}
    for o in rec.orders.values():
        if o.get("task") and o.get("status") != "withdrawn":
            by_task.setdefault(o["task"], []).append(o)
    gapped = {h for g in rec.gaps.values() if not g.get("closed") for h in g.get("holds") or []}
    out = []

    import closing                  # v22.3 (K1, K4, K7): goal work first; a carried task is its receiving goal's; one
    st = closing.of(rec)            # set aside waits until the list is what holds its phase

    def passed(w):                   # the review of #45: done, or every last order picked, or nothing to order
        front = (rec.tasks[w].get("front") or {})
        if front.get("state") in ("done", "proposed done"):
            return True
        if by_task.get(w):
            return all(_picked_once(o) for o in _last_orders(by_task[w]))
        return all_met(rec.tasks[w])

    for tid, t in rec.tasks.items():
        front = t.get("front") or {}
        aside = board.aside(rec, tid)
        if aside and not st.goal_work(tid) or closing.drop_asked(rec, tid):
            continue
        if (front.get("state") in ("done", "proposed done") or (tid in by_task and not half_planned(t, by_task[tid]) and not aside
                                                                 and not board.owed(rec, tid))
                or tid in gapped or (all_met(t) and not aside)):
            continue
        if no_orders_for(t, rec) or run_asked(rec, tid):
            continue
        if not phase_open(rec, st.homes[tid]):
            continue
        if held_on_others(config, rec, tid):
            continue
        waits = [w.strip("[]") for w in front.get("waits_for") or [] if not str(w).startswith("setup:")]
        if all(w in rec.tasks and passed(w) for w in waits):
            out.append((0 if st.goal_work(tid) else 1, board._rank(rec, tid), tid))
    jobs = [{"id": "orders@" + tid, "kind": "orders", "task": tid} for _, _, tid in sorted(out, key=lambda x: (*x[:2], naming.sort_key(x[2])))]
    for j in jobs:
        why = board.owed_why(rec, j["task"])
        if why:
            j["owes"] = why
    for j in jobs:                    # v2.0.0: a run of the owner's asked for from a letter, which nothing else here names
        ran = [r["id"] for r in board.runs_ended_well(rec, j["task"])]
        if ran and not board.task_orders(rec, j["task"]):
            j["ran"] = ran
        j.update(first_fix(config, rec, j["task"]))
    return jobs


def held_on_others(config, rec, tid):
    """v2.0.0 (part 2, K1): why a task's space takes no order where the planner cannot put that right (spaces.to_put_right), or while
    an order of the task is in hand, as a task is given away only then; or None. Its job waits, and planner_waits names it. No
    config: None."""
    import spaces
    if config is None:
        return None
    front, who = (rec.tasks.get(tid) or {}).get("front"), naming.owner(tid or "")
    held = spaces.holds(config, front, who, tid)
    in_hand = any(o.get("task") == tid and o.get("status") in ("picked", "reported", "confirmed") for o in rec.orders.values())
    return held if held and (in_hand or not spaces.to_put_right(config, front, who, tid)) else None


def first_fix(config, rec, tid):
    """{"fix": what the planner puts right about a task's space before its job}, or {}."""
    import spaces
    fix = config is not None and spaces.to_put_right(config, (rec.tasks.get(tid) or {}).get("front"), naming.owner(tid or ""), tid)
    return {"fix": fix} if fix else {}


def asks_words(job):
    """Why a task is on the planner's list, with each requirement it owes though it has an order (v2.0.0, K4)."""
    return "owes " + "; ".join("^%s: %s" % x for x in sorted(job["owes"].items())) if job.get("owes") else "nears opening with no work orders"


def ran_words(job):
    return ("; " + job["fix"] if job.get("fix") else "") + ("; the owner ran %s for it with exit 0: record what that proves met, and order only what is left" % ", ".join(
        job["ran"]) if job.get("ran") else "")


def half_planned(task, orders):
    """The third review of #45 (the second review's planner 3): the planner wrote orders for the task (each covering
    requirements, as since v19.3) and left a requirement neither covered nor met: its orders job is not done. An order
    covering nothing (before v19.3) leaves the task to whoever wrote it, as before."""
    import board
    import unplanned
    work = [o for o in orders if o.get("kind") in unplanned.WORK and o.get("status") != "withdrawn"]
    if not any(o.get("covers") for o in work):
        return False
    covered = {c for o in orders for c in board.written_for(task, o)}
    return any(r["id"] not in covered and not unplanned._met(r) for r in board.requirements(task))


def met_pass(config, now):
    """The third review of #45 (the owner's ruling, 2026-12-04): a task whose every requirement the planner recorded as
    already met (`met::`), open in a working goal, with no work order, reaches done through the inspector. The kit
    writes it one check order (`kind: met`), on the inspector's list and already reported, covering each requirement
    with where it is met: the task is proposed done. Confirmed, it is done; denied, the order is stuck by denials at
    once and the planner writes its replacement. -> [(order, what)]"""
    import board
    import closing
    import specreqs
    if not getattr(config, "inspector", None):
        return []
    rec = board.load(config.vault_dir)
    out = []
    for tid in sorted(rec.tasks, key=naming.sort_key):
        t = rec.tasks[tid]
        if t["front"].get("state") != "open" or board.task_orders(rec, tid) or not all_met(t) or board.aside(rec, tid):
            continue                            # v22.3 (K4): one set aside was denied so: its next order is the planner's
        gid = closing.of(rec).homes[tid]
        g = rec.goals.get(gid)
        if not g or (board.goal_state(rec, gid) or g["front"].get("state")) != "working" and not closing.of(rec).working(tid):
            continue
        reqs = board.requirements(t)
        where = {r["id"]: ([str(l).strip()[len("met::"):].strip() for l in r.get("lines") or [] if str(l).strip().startswith("met::")]
                           or ["the spec dropped it: " + specreqs.NO_TESTS])[-1] for r in reqs}
        oid = board.add_order(config.vault_dir, tid, config.inspector, now, who="kit", number=reserve_number(config, "met", tid),
                              covers=[r["id"] for r in reqs],
                              extra=dict({"kind": "met", "status": "reported", "report": {"met": where}}, **(
                                  {"list": closing.of(rec).kind(tid)} if closing.of(rec).kind(tid) else {})))   # v22.3 (K8)
        log(config, {"kind": "met", "task": tid, "order": oid, "t": now})
        out.append((oid, "check order for %s: every requirement already met" % tid))
    return out


def all_met(task):
    """The review of #45: a task with requirements, each already met by the code (`met::`, K4): no order to write."""
    import board
    import unplanned
    reqs = board.requirements(task)
    return bool(reqs) and all(unplanned._met(r) for r in reqs)


def planner_waits(config, now):
    """v19.3 (the brief's "nobody answers"): with the planner down, a task nearing opening with no work orders waits on
    its list; once it has waited floor.stall_hours, it is named on Health, once, until its orders land or it leaves the
    list. The kit writes nothing for it: the planner, or the owner, writes its orders. v2.0.0: so is one whose space takes no
    order, with why."""
    b = _board(config)
    rec = b.load(config.vault_dir) if b else None
    if rec is None:
        return []
    asks = {j["task"]: asks_words(j) for j in order_jobs(rec, config)}
    near = dict.fromkeys(asks)
    for j in order_jobs(rec) + stuck_jobs(rec):                    # v2.0.0 (part 2, K1): those its space holds, listed for nobody
        why = held_on_others(config, rec, j["task"])
        if why:
            near[j["task"]] = why
    import places
    import spaces
    for o in rec.orders.values():                                  # and those with an order written that nobody may pick for it
        if o.get("status") == "open" and o.get("task") in rec.tasks and places.is_work(o):
            why = spaces.holds(config, rec.tasks[o["task"]].get("front"), naming.owner(o["task"]), o["task"])
            if why:
                near[o["task"]] = why
    with Locked(config, orders=False) as data:
        was = data.get("planner_waits_why") or {}
        seen = {t: s for t, s in (data.get("planner_waits") or {}).items() if t in near and was.get(t) == near[t]}      # what it
        for t in near:
            seen.setdefault(t, now)
        data["planner_waits"] = seen                                # waits for changed: counted from here
        data["planner_waits_why"] = {t: why for t, why in near.items() if why}
    out = []
    for t in near:
        hours = int(halt.elapsed(config, seen[t], now) // 3600)
        if halt.elapsed(config, seen[t], now) >= config.floor["stall_hours"] * 3600:
            find(config, t, "%s, and has for %d h; no order of it is written or picked until then" % (near[t], hours) if near[t] else
                 "%s %s and has waited %d h for the planner" % (t, asks[t], hours),
                 now, cause=dict({"kind": "planner wait", "task": t}, **({"why": near[t]} if near[t] else {})))
            out.append((t, "waited on the planner"))
    return out


def merge_waits(config, now):
    """The second review of #46 (4): verdicts rank above merge orders, so a merge order can wait behind them; once one
    has been open floor.stall_hours, it is named on Health, once, until it is picked or closed. The kit writes nothing
    for it."""
    b = _board(config)
    rec = b.load(config.vault_dir) if b else None
    if rec is None:
        return []
    open_ = {oid: o for oid, o in rec.orders.items() if o.get("kind") == "merge" and o.get("status") == "open"}
    with Locked(config, orders=False) as data:
        seen = {k: s for k, s in (data.get("merge_waits") or {}).items() if k in open_}
        for k in open_:
            seen.setdefault(k, now)
        data["merge_waits"] = seen
    out = []
    for k in sorted(open_):
        if halt.elapsed(config, seen[k], now) >= config.floor["stall_hours"] * 3600:
            find(config, k, "%s, the merge order on %s, has waited %d h open on %s's list behind its verdicts" % (
                k, open_[k].get("repository") or open_[k].get("repo") or "a crew repository",
                int(halt.elapsed(config, seen[k], now) // 3600), open_[k].get("agent") or "the inspector"), now,
                cause={"kind": "merge wait", "order": k})
            out.append((k, "a merge order waiting"))
    return out


def met_waits(config, now):
    """The fourth review of #45 (blocking 1): an all-met task's check order is on the inspector's list, reported, from
    the moment the kit writes it. Unruled for floor.stall_hours, it is named on Health, once, with its task, until it
    is ruled. -> [(order, what)]"""
    b = _board(config)
    rec = b.load(config.vault_dir) if b else None
    if rec is None:
        return []
    waiting = {oid: o for oid, o in rec.orders.items() if o.get("kind") == "met" and o.get("status") == "reported"}
    with Locked(config, orders=False) as data:
        seen = {k: s for k, s in (data.get("met_waits") or {}).items() if k in waiting}
        for k, o in waiting.items():
            seen.setdefault(k, o.get("since") or now)
        data["met_waits"] = seen
    out = []
    for k in sorted(waiting):
        if halt.elapsed(config, seen[k], now) >= config.floor["stall_hours"] * 3600:
            o = waiting[k]
            find(config, k, "%s, the check order of %s (every requirement already met), has waited %d h for %s to "
                 "rule on it: factory board rule %s confirm, or deny" % (
                     k, o.get("task"), int(halt.elapsed(config, seen[k], now) // 3600), o.get("agent") or "the inspector", k), now,
                 cause={"kind": "met wait", "order": k})
            out.append((k, "a check order waiting"))
    return out


def planner_gaps(config, now):
    """The review of #45 (spec 3): an `order` gap, the planner's on the unplanned board, makes no job, so nothing
    brings the planner back to it. Once it has been open floor.stall_hours, it is named on Health, once, until it
    closes. The kit writes nothing for it. The kit's coverage rows stay on the board only: every order written before
    v19.3 covers nothing, and Health would fill at the install."""
    import unplanned
    b = _board(config)
    rec = b.load(config.vault_dir) if b else None
    if rec is None:
        return []
    rows = {r["gap"]: r for r in unplanned.gap_rows(rec) if r["who"] == "planner"}
    with Locked(config, orders=False) as data:
        seen = {k: s for k, s in (data.get("planner_gaps") or {}).items() if k in rows}
        for k, r in rows.items():
            seen.setdefault(k, now)                           # from the first pass that saw it, as planner_waits
        data["planner_gaps"] = seen
    out = []
    for k, r in sorted(rows.items()):
        if halt.elapsed(config, seen[k], now) >= config.floor["stall_hours"] * 3600:
            what = "%s (%s, holds %s): %s; it has been the planner's %d h and no job of the kit's brings the planner " \
                   "back to it: close it, or escalate it to the owner" % (
                       r["gap"], r["level"],
                       ", ".join(r["holds"]) or "nothing", r["missing"], int(halt.elapsed(config, seen[k], now) // 3600))
            find(config, k, what, now, cause={"kind": "planner gap", "gap": k})
            out.append((k, "the planner's, no job"))
    return out


def escalated_gaps(config, now):
    """The review of #45 (spec 6): each gap escalated to the owner, one line on Health until he answers or it closes; the design
    tool `questions` lists them too. The kit writes nothing for it."""
    import unplanned
    b = _board(config)
    rec = b.load(config.vault_dir) if b else None
    if rec is None:
        return []
    import rulings
    sent = rulings.in_his_change_order(config, rec)
    rows = [r for r in unplanned.gap_rows(rec) if r["who"] == "owner" and r["gap"] not in sent]
    with Locked(config, orders=False) as data:
        data["escalated"] = [r["gap"] for r in rows]
    out = []
    for r in rows:
        find(config, r["gap"], "%s (%s, holds %s): %s; escalated to the owner: answer it on the dashboard's Board, "
             "or `factory board gap answer %s \"<answer>\"`, and the vault closes it with the change order" % (
                 r["gap"], r["level"], ", ".join(r["holds"]) or "nothing", r["missing"], r["gap"]),
             now, cause={"kind": "escalated", "gap": r["gap"]})
        out.append((r["gap"], "escalated"))
    return out


def _by_number(oid):
    """The review of #47: an order's or a question's place by its number (order 9 before order 10); what is no name, last."""
    n = naming.number_in("orders", oid) or naming.number_in("questions", oid)
    return (0, n, "") if n else (1, 0, str(oid))


def stuck_jobs(rec, config=None):
    """The orders made stuck by denials (K4), not yet replaced; one the stuck form made stays the owner's. v22.3 (K4): one
    replaced as often as it may be is a question to the vault, not the planner's, until it is answered. v2.0.0: with the factory's
    config, one whose space takes no order waits for it, as its replacement would be refused, unless the planner can put it right."""
    import closing
    return [{"id": "stuck@" + o["id"], "kind": "stuck", "order": o["id"], "task": o.get("task"),
             "failed": list(((o.get("rulings") or [{}])[-1]).get("failed") or []),       # v19.4 (K3)
             **({"version": closing.board.subject(o)} if o.get("kind") == "version" else {}), **first_fix(config, rec, o.get("task"))}
            for o in sorted(rec.orders.values(), key=lambda o: _by_number(o["id"]))
            if o.get("kind") == "version" and o.get("status") == "stuck" or          # v2.0.0 (part 2, K2): a change of version
            closing.denied_out(o) and not closing.in_question(rec, o) and not closing.drop_asked(rec, o.get("task"))
            and not held_on_others(config, rec, o.get("task"))]


def question_jobs(rec, planner):
    """v21.11 (K3): the questions put to the planner and not answered, each holding an order not over: it has no list of orders
    for an answer order to be on, so its question is a job."""
    out = []
    for qid in sorted(rec.questions, key=_by_number):
        q = rec.questions[qid]
        held = [o for o in q.get("orders") or [] if (rec.orders.get(o) or {}).get("status") not in (None, "done", "withdrawn")]
        if planner and q.get("to") == planner and not q.get("answer") and held:
            out.append({"id": "question@" + qid, "kind": "question", "question": qid, "by": q.get("by") or "an agent",
                        "orders": ", ".join(held)})
    return out


def planner_jobs(config, now=None, state=None):
    """v19.3 (K1): the planner's job list. v21.11 (K2): the questions put to it and the orders stuck by denials first, as
    each stops work; then spec jobs, the phases the install left it (K10), and the tasks nearing opening. While spec jobs
    keep coming the rest take turns with them (in_turn); a task one of them changes waits for it (moving). With now: a task of a goal that is not working, left (left_elsewhere), is
    counted on Health once, as the orchestrator's list counted it until v19.3."""
    import board
    if now is not None:
        elsewhere, home = left_elsewhere(config), {}
        if elsewhere and board.exists(config.vault_dir):      # v22.3 (K7): one carried on is its receiving goal's, and waits
            import closing                                    # for that goal's phase to open
            rec = board.load_cached(config.vault_dir)
            home = {t: g for t, g in closing.of(rec).homes.items() if g != board._goal_of(rec.tasks[t])}
            elsewhere = [t for t in elsewhere if t not in home or phase_open(rec, home[t])]
        if elsewhere:
            import vaultnotes
            goals = sorted({home.get(t) or vaultnotes.board_id(task_props(config, t).get("goal") or "") or "?" for t in elsewhere})
            find(config, "open tasks", "%d task%s of goals that are not working, open or claimed or held with no work "
                 "order (%s): the kit starts none of them -> the owner: open the goal once it is planned, %s" % (
                     len(elsewhere), "" if len(elsewhere) == 1 else "s", ", ".join(elsewhere),
                     "; ".join("`factory board set %s state=working`" % g for g in goals)),   # V20 (K2): what to do
                 now, cause={"kind": "elsewhere"})
    st = state if state is not None else (own(config).get("planner") or {})
    taken = st.get("taken") or []              # the fourth review of #45 (2): ended cleanly, behind one not taken
    waiting = [j for j in spec_jobs(config, st.get("seen")) if j["id"] not in taken]      # the last not settled too
    jobs = [j for j in waiting if now is None or j["settled_at"] <= now]
    if board.exists(config.vault_dir):
        try:
            rec = board.load(config.vault_dir)
        except board.Unreadable:
            return jobs
        for j in waiting:                       # K2: each moved requirement with the tasks that carry it
            if j.get("moved"):
                j["carried"] = carriers(rec, j["moved"])
                j["dropped"] = dropped(config, rec, j["moved"], j["carried"])
        import closing                          # v22.3: what the two lists ask of the planner
        rest = phase_jobs(rec, st.get("first") or []) + closing.planner_jobs(rec) + order_jobs(rec, config)
        stuck, behind = stuck_jobs(rec, config), moving(config, rec, waiting)
        for j in stuck + rest:
            if j.get("task") in behind:
                j["behind"] = True              # listed, and not started while that spec job waits (planner_pass)
        sort, rest = sorting_jobs(config, rec, rest)
        jobs = sorting_jobs(config, rec, jobs)[1]
        jobs = (question_jobs(rec, getattr(config, "planner", None)) + [j for j in stuck if not j.get("behind")]
                + sort + in_turn(jobs, [j for j in stuck if j.get("behind")] + rest, st.get("last")))
    return jobs


def record_jobs(rec, planner, first=(), config=None):
    """The planner's jobs that the record alone holds, in the order planner_jobs gives them with no spec job waiting: for the
    install's plan and the monitor. config: the factory's, for the tasks whose space takes no order."""
    import closing                              # v22.3: what the two lists ask of the planner
    sort, rest = sorting_jobs(config, rec, phase_jobs(rec, first) + closing.planner_jobs(rec) + order_jobs(rec, config))
    return question_jobs(rec, planner) + stuck_jobs(rec, config) + sort + rest


def sorting_jobs(config, rec, rest):
    """v2.0.0 (part 6, K4): what an older factory left unfinished, sorted before anything is planned: while no phase is open, none is
    planned while any of it is left. -> (the job of it, in a list, the other jobs)."""
    if config is None:
        return [], rest
    import sorting
    if any(r["kind"] == "phase" for r in rest) and sorting.before(config.vault_dir):
        rest = one_phase(rec, rest)
    j = sorting.job(config.vault_dir)
    if j is None:
        return [], rest
    return [j], [r for r in rest if r["kind"] not in ("phase", "spec") or any(p.get("opened") and not p.get("closed") for p in rec.phases.values())]


def one_phase(rec, jobs):
    """Of a project taken in, whose every unfinished goal came in unplanned: the phases are planned one at a time, the next once the owner signed the one
    before it open. A phase the install named, with no goal yet, is the owner's word."""
    having = {str((g.get("front") or {}).get("phase") or "") for g in rec.goals.values() if (g.get("front") or {}).get("state") != "accomplished"}
    wait = sorted((str(p["number"]) for p in rec.phases.values() if not p.get("opened") and not p.get("closed") and str(p["number"]) in having), key=naming.phase_key)
    later = set(wait[1:])
    return [j for j in jobs if j["kind"] != "phase" or not j["goals"] or j["phase"] not in later]


def in_turn(spec, rest, last):
    """v21.11 (K2): the spec jobs and the planner's other jobs, spec first; but once the last of them it ended was a spec
    job, the others come before the next, so a spec that keeps changing starves none of them. The job of a task
    that a waiting spec job changes (moving) stays behind the spec jobs."""
    if last != "spec" or not spec:
        return spec + rest
    return [j for j in rest if not j.get("behind")] + spec + [j for j in rest if j.get("behind")]


def moving(config, rec, spec):
    """The tasks whose requirements a waiting spec job changes: their orders would be written on words about to change. Those
    its change orders moved; and, as a commit by hand names nothing moved, those of each page such a job touched, as the
    page is and as it was before the job."""
    out = {t for j in spec for tasks in (j.get("carried") or {}).values() for t in tasks}
    ids = set()
    for j in spec:
        for name in [n for n in j.get("names") or [] if n.endswith(".md")] if j.get("hand") else []:
            for at in (j["commits"][0] + "^", j["commits"][-1]):
                ids.update(re.findall(r"\^([\w-]+)[ \t]*$", _vault_git(config, "show", "%s:%s" % (at, name)) or "", re.M))
    return out | {t for tasks in carriers(rec, sorted(ids)).values() for t in tasks}


def dropped(config, rec, spec_ids, carried):
    """{those of them the spec no longer has, or has in a pending removal: whether a task is to list it again}: one no open
    task lists and no test ever proved asks for nothing (board._listed refuses it), but where a page's callout waits on its removal."""
    import specreqs
    spec = specreqs.read(config.vault_dir)
    before = specreqs.proved_before(config.vault_dir)
    return {i: bool(i in spec or any(t in rec.tasks for t in carried.get(i) or ()) or i in before or specreqs.accepted(rec, i) is not None)
            for i in spec_ids if specreqs.digest(spec.get(i)) == ""}


def carriers(rec, spec_ids):
    """{spec requirement ID: [the tasks that list it]}, in the order given. A task merged or
    moved into another (v22.3) is worked as that one, and one dropped by nobody; what one had built when it was
    moved or dropped takes a new task."""
    import board
    import closing
    want = {i: [] for i in spec_ids}

    def carried(tid):
        for r in board.requirements(rec.tasks[tid]):
            if r.get("spec") and r["id"] in want:
                yield r["id"], r

    def built(tid, spec_id):
        """The requirement of a task moved or dropped that had built what spec_id says, or None."""
        if (rec.tasks[tid].get("left") or {}).get("how") not in ("moved", "dropped"):
            return None
        return next((r["id"] for i, r in carried(tid) if i == spec_id and closing.finished(rec, tid, r)), None)

    for tid in sorted(rec.tasks, key=naming.sort_key):
        for spec_id in dict.fromkeys(i for i, _ in carried(tid)):
            at, seen = tid, set()
            while at in rec.tasks and rec.tasks[at].get("left") and at not in seen and not built(at, spec_id):
                seen.add(at)
                at = rec.tasks[at]["left"].get("to")
            if at not in rec.tasks or at in seen:
                continue
            done = built(at, spec_id)
            says = "%s, done with it built: a new task takes %s's place, if none has" % (at, done) if done else at + (
                ", done" if (board.task_state(rec, at) or rec.tasks[at]["front"].get("state")) == "done" else "")
            if says not in want[spec_id]:
                want[spec_id].append(says)
    return want


def first_phases(rec):
    """The phases not yet open that no goal names. A phase with goals is planned."""
    named = {str((g.get("front") or {}).get("phase") or "") for g in rec.goals.values()}
    return [p["number"] for p in sorted(rec.phases.values(), key=lambda p: (p.get("order") or 0, naming.phase_key(p["number"])))
            if not p.get("opened") and str(p["number"]) not in named]


def phase_jobs(rec, first):
    """K10: each phase of first (the planner's first jobs) not yet open with no goals, until a goal names it or it opens. The review of
    #45 (planner 6): and each phase not closed with a goal not yet open that has no task and no open gap holding it (a
    phase job that ended half planned)."""
    still = set(first_phases(rec))
    out = [n for n in first if n in still]
    bare = {}
    for phase, gid in taskless_goals(rec):
        bare.setdefault(phase, []).append(gid)
        if phase not in out:
            out.append(phase)
    return [{"id": "phase@" + n, "kind": "phase", "phase": n, "goals": bare.get(n, []),
             "what": ("has goals with no task and no gap holding them (%s)" % ", ".join(bare[n])) if n in bare
             else "is not yet open and has no goals"} for n in out]


def taskless_goals(rec):
    """The goals not yet open, of a phase not closed, with no task and no open gap holding them. -> [(phase, goal)]."""
    import board
    import unplanned
    import closing
    have = closing.planned_goals(rec)             # its own: one carried into it is no plan for it
    out = []
    for gid in sorted(rec.goals, key=naming.sort_key):
        front = rec.goals[gid]["front"]
        phase = str(front.get("phase") or "")
        p = rec.phases.get(board.phase_id(phase)) if phase else None
        if (front.get("state") in (None, "planned") and p is not None and not p.get("closed") and gid not in have
                and not unplanned.holding(rec, gid)):
            out.append((phase, gid))
    return out


def planning(config):
    """The review of #45 (spec 7): while the planner writes a phase, none of its goals opens on a first task. -> "all"
    while a spec job runs or waits (its phases are not known), else the phases with a phase job running or waiting,
    else None."""
    stem = getattr(config, "planner", None)
    if not stem or stem not in config.on_demand():
        return None
    st = own(config).get("planner") or {}
    jobs = [st["job"]] if st.get("job") else []
    try:
        jobs += planner_jobs(config, None, st)
    except Exception:
        return "all"                           # it cannot tell: no goal opens on a guess (fails closed)
    if any(j.get("kind") == "spec" for j in jobs):
        return "all"
    phases = {str(j.get("phase")) for j in jobs if j.get("kind") == "phase"}
    return phases or None


def openings_held(config, rec=None):
    """The third review of #45 (5): the planned goals that would open now but wait while the planner writes
    (planning()), and the planner's jobs that hold them. -> (goals, job ids); ([], []) when no goal waits."""
    hold = planning(config)
    if not hold:
        return [], []
    import board
    import unplanned
    rec = rec if rec is not None else board.load_cached(config.vault_dir)
    goals = sorted((gid for gid, g in rec.goals.items() if g["front"].get("state") in (None, "planned")
                    and (hold == "all" or str(g["front"].get("phase") or "") in hold) and unplanned.opens(rec, gid)),
                   key=naming.sort_key)
    if not goals:
        return [], []
    st = own(config).get("planner") or {}
    jobs = [st["job"]] if st.get("job") else []
    try:
        jobs += planner_jobs(config, None, st)
    except Exception:
        pass
    kinds = ("spec",) if hold == "all" else ("phase",)
    ids = []
    for j in jobs:
        if j.get("kind") in kinds and j.get("id") not in ids:
            ids.append(j.get("id"))
    return goals, ids


def openings_waits(config, now):
    """The third review of #45 (5): a goal ready to open that the planner's job has held floor.stall_hours is a line
    on Health, naming the job, until it opens or the hold lifts."""
    goals, jobs = openings_held(config)
    with Locked(config, orders=False) as data:
        seen = {g: t for g, t in (data.get("openings_held") or {}).items() if g in goals}
        for g in goals:
            seen.setdefault(g, now)
        data["openings_held"] = seen
    planner = getattr(config, "planner", None) or "planner"
    for g in goals:
        if halt.elapsed(config, seen[g], now) >= config.floor["stall_hours"] * 3600:
            find(config, g, "%s is ready to open and has waited %d h: no goal opens while the planner's job %s waits "
                 "(factory board jobs %s names it)" % (                # the fifth review of #45 (1): one advice
                     g, (halt.elapsed(config, seen[g], now)) // 3600, ", ".join(jobs) or "(none listed)", planner),
                 now, cause={"kind": "openings held", "goal": g})


def _since_start(config, st):
    """The record's log entries written since the planner's start (by position, not by clock)."""
    import board
    return board.log_since(config.vault_dir, st.get("log_at_start") or {})[0]


def _planner_filed(entries, stem):
    """The planner's own writes to the record among entries, its `idle` and the kit's job lines aside."""
    return [e for e in entries if e.get("who") == stem and e.get("what") != "idle" and e.get("kind") != "job"]


def _planner_ended(config, stem, entries, since, lane, now):
    """It registered idle since its start, or its lane has read idle board.stopped_minutes since it started."""
    if any(e.get("kind") == "agent" and e.get("what") == "idle" and e.get("id") == stem for e in entries):
        return "idle"
    last = (lane or {}).get("last_call")
    wait = config.board["stopped_minutes"] * 60
    if (lane or {}).get("state") == "idle" and isinstance(last, (int, float)) and last >= since and halt.elapsed(config, last, now) >= wait:
        return "stopped"
    if (lane or {}).get("state") == "offline" and halt.elapsed(config, since, now) >= wait and not (
            isinstance(last, (int, float)) and halt.elapsed(config, last, now) < wait):
        return "down"                    # the review of #45: Claude gone from a session still up
    return None


HELD_ROUNDS = 12   # the fourth review of #45 (2): a held planner job is started once more after 12 x grounding_hours


def take_spec(config, st, cur):
    """The fourth review of #45 (2): a spec job ended cleanly is taken. `seen` (a high-water mark) moves past it, and
    past each taken job after it, only when no job before it is still listed (held, parked or waiting); otherwise it
    is noted taken and `seen` stays, so the earlier job is never passed over."""
    taken = [j for j in st.get("taken") or [] if j != cur["id"]] + [cur["id"]]
    seen = st.get("seen")
    for j in spec_jobs(config, seen):
        if j["id"] not in taken:
            break
        seen = j["commits"][-1]
        taken.remove(j["id"])
    else:
        if cur["id"] in taken:                 # not among the groups (none listed since seen): as before
            seen = cur["commits"][-1]
            taken.remove(cur["id"])
    st["seen"] = seen
    if taken:
        st["taken"] = taken
    else:
        st.pop("taken", None)


def planner_pass(config, now, running=None, start=None, stop=None, lanes=None, gate_shut=None, alarm=None):
    """v19.3 (K1): the planner, started fresh for the job at the top of its list (planner_jobs), never while the usage
    gate is shut, the start naming the job and taking its model; never typed to or cleared mid-job. It is stopped once
    it registers idle (or its lane has read idle board.stopped_minutes), and started fresh for the next job. Started and
    nothing filed in floor.grounding_hours: a finding and the alarm path, once. A session that files nothing is counted
    (an `empty` line in the floor's log) and its job waits floor.grounding_hours before it is started for it again; a
    spec job is taken either way. Each start and stop is a line in the record's log against the job. -> [(stem, what)]."""
    import board
    stem = getattr(config, "planner", None)
    if not config.floor["enabled"] or stem not in config.on_demand() or not board.exists(config.vault_dir):
        return []
    import fleetwatch
    running = running or (lambda s: fleetwatch.fresh().is_running(config, s))
    start = start or (lambda s, prompt, model=None: session_start(config, s, prompt, model=model))
    stop = stop or (lambda s: session_stop(config, s))
    gate_shut = gate_shut or (lambda: fleetwatch.gate_is_shut(config, now))
    alarm = alarm or (lambda s, since: fleetwatch.record(config, {"kind": "silent", "agent": s, "since": since, "t": now}))
    st = dict(own(config).get("planner") or {})

    def save():
        with Locked(config, orders=False) as data:
            data["planner"] = st

    if "seen" not in st:                       # the first look: the vault as it is makes no spec job
        st["seen"] = vault_head(config)
        save()
    open_waits(config, now)
    cur = st.get("job")
    up = running(stem)
    if cur:
        import agentup
        holds = None if up else session_holds(config, stem)     # v21.8: one look that did not find it is no end of it
        up = up or holds in (agentup.CLAUDE, agentup.STOPPED)
        if lanes is None:
            lanes = fleetwatch.fresh().read_lanes(config)
        started = st.get("started_at") or now
        entries = _since_start(config, st)
        # v21.8: `idle` registered is a clean end, whether or not its session outlived it
        ended = _planner_ended(config, stem, entries, started, lanes.get(stem) if up else None, now) or (
            None if up else "down" if halt.elapsed(config, started, now) >= 120 else None)
        filed = _planner_filed(entries, stem)
        if not ended:
            if not filed and not st.get("told") and halt.elapsed(config, started, now) >= config.floor["grounding_hours"] * 3600:
                find(config, "planner", "the planner, started for %s, has filed nothing in %s hours" % (
                    cur["id"], config.floor["grounding_hours"]), now, cause={"kind": "grounding"})
                alarm(stem, started)
                st["told"] = True
                save()
            return []
        if up:                                 # v21.8: else what claude left (its bare shell, a program of the owner's) is
            stop(stem)                         # the next start's to look at (factory-up's taken)
        down = ended in ("down", "stopped")    # the third review of #45: ended without `idle`, as a session gone down
        if cur["kind"] == "spec" and not down:
            take_spec(config, st, cur)
        if not down and cur["kind"] in ("spec", "phase", "orders", "list"):
            st["last"] = cur["kind"]           # v21.11 (K2): whose turn is next (in_turn); a job cut short had none, and a
            #                                    question or a stuck order, ahead of both, takes nobody's
        if cur["kind"] == "phase" and filed and not down:   # K10: planned, or its scope gap filed: off the list
            st["first"] = [p for p in st.get("first") or [] if p != cur["phase"]]
        if cur["kind"] != "sorting":
            import sorting                      # v2.0.0 (part 6, K4): also where what was sorted into it was all it needed
            sorting.planned(config.vault_dir, cur["phase"] if cur["kind"] == "phase" and not down else None, now)
        if cur["kind"] == "list" and cur.get("about") == "punch" and not down:     # v22.3 (K5): asked once each time
            import closing                      # the list holds its phase, whatever could be taken off it
            closing.looked(config.vault_dir, cur["phase"], now)
        how = "filed" if filed else "nothing filed"
        early = st.setdefault("early", {})
        downs = st.setdefault("downs", {})
        # the first-day faults brief (K8): down with nothing filed, started again after 15 minutes; never a job already
        # counted as ending early (its own hold stands, as the third review of #45 gave it)
        restart = ended == "down" and not filed and cur["id"] not in early
        if not filed:
            log(config, {"kind": "empty", "agent": stem, "job": cur["id"], "t": now})
            if (cur["kind"] != "spec" or down) and not restart:
                st.setdefault("parked", {})[cur["id"]] = now
        elif down:                              # the third review of #45 (planner 4): filed, then down: it waits too
            st.setdefault("parked", {})[cur["id"]] = now
        elif not down:                          # the review of #45 (planner 3): filed, and still on the list
            repeat = st.setdefault("repeat", {})
            if cur["id"] in [j["id"] for j in planner_jobs(config, None, st)]:
                st.setdefault("parked", {})[cur["id"]] = now
                repeat[cur["id"]] = repeat.get(cur["id"], 0) + 1
                if repeat[cur["id"]] >= 2:
                    find(config, "planner", "the planner has filed for %s %d sessions in a row and it is still on "
                         "its list: what it files does not take the job off (a gap with no --holds, a replacement not "
                         "withdrawn, a goal with no task); it is started again every floor.grounding_hours. "
                         "factory board unplanned, and factory board jobs planner" % (cur["id"], repeat[cur["id"]]),
                         now, cause={"kind": "planner repeat", "job": cur["id"]})
            else:
                repeat.pop(cur["id"], None)
        if restart:     # K8: its session gone with nothing filed: started again after floor.planner_restart_minutes,
            n = downs.get(cur["id"], 0) + 1       # floor.planner_restarts times at most, then Health and one letter
            downs[cur["id"]] = n
            tries, mins = config.floor["planner_restarts"], config.floor["planner_restart_minutes"]
            st["down"] = {"job": cur["id"], "t": now}
            if n <= tries:
                st.setdefault("retry", {})[cur["id"]] = now
                find(config, "planner", "the planner's session for %s went down with nothing filed: the kit starts it "
                     "again after %d min (try %d of %d)" % (cur["id"], mins, n, tries),
                     now, cause={"kind": "planner down", "job": cur["id"]})
            else:                                 # spent: held, and after each lapse held again at its first down
                st.setdefault("held", {})[cur["id"]] = now
                what = ("the planner's session for %s was started again %d times and went down each time with "
                        "nothing filed: the kit starts it no more for %d h (%d x floor.grounding_hours); factory "
                        "board jobs planner names the job, and factory up planner starts a session that is yours" % (
                            cur["id"], tries, HELD_ROUNDS * config.floor["grounding_hours"], HELD_ROUNDS))
                find(config, "planner", what, now, cause={"kind": "planner down", "job": cur["id"]})
                if n == tries + 1:                # one letter, when its tries are first spent
                    import theloop
                    theloop.owner_letter(config, "planner-down", "the planner's session keeps going down", what + ".",
                                         now)
        elif down:      # the review of #45: ended before it registered idle; the job is not taken, and is named
            early[cur["id"]] = early.get(cur["id"], 0) + 1
            st["down"] = {"job": cur["id"], "t": now}
            how_ended = ("its lane read idle board.stopped_minutes with no `factory board idle`" if ended == "stopped"
                         else "its session went down")
            if early[cur["id"]] >= 2:          # the third review of #45: twice in a row, held until it leaves the list
                st.setdefault("held", {})[cur["id"]] = now
                find(config, "planner", "the planner's session for %s ended before `factory board idle` %d times "
                     "in a row (%s; %s): the job stays on its list and the kit starts it no more for %d h (%d x "
                     "floor.grounding_hours), then once again; factory board jobs planner names it. A session you "
                     "bring up with factory up planner is yours: it does not take the job" % (
                         cur["id"], early[cur["id"]], how_ended, "something filed" if filed else "nothing filed",
                         HELD_ROUNDS * config.floor["grounding_hours"], HELD_ROUNDS),
                     now, cause={"kind": "planner down", "job": cur["id"]})
            else:
                find(config, "planner", "the planner's session for %s ended before `factory board idle` (%s; %s): "
                     "the job stays on its list and is started again after floor.grounding_hours" % (
                         cur["id"], how_ended, "something filed" if filed else "nothing filed"),
                     now, cause={"kind": "planner down", "job": cur["id"]})
        else:
            st.pop("down", None)
            early.pop(cur["id"], None)          # a clean end: the count starts again
            downs.pop(cur["id"], None)
            (st.get("held") or {}).pop(cur["id"], None)
        board.job_log(config.vault_dir, "stop", cur["id"], stem, now, how=how if ended != "down" else "down")
        log(config, {"kind": "stop", "agent": stem, "job": cur["id"], "how": how, "t": now})
        for k in ("job", "started_at", "told", "log_at_start"):
            st.pop(k, None)
        save()
        return [(stem, "stopped: %s, %s (%s)" % (cur["id"], how, ended))]
    parked = st.get("parked") or {}
    wait = config.floor["grounding_hours"] * 3600
    held = st.get("held") or {}
    retry, again = st.get("retry") or {}, config.floor["planner_restart_minutes"] * 60     # K8 (first-day faults)
    jobs = [j for j in planner_jobs(config, now, st) if not j.get("behind") and halt.elapsed(config, parked.get(j["id"], -wait), now) >= wait
            and halt.elapsed(config, held.get(j["id"], -HELD_ROUNDS * wait), now) >= HELD_ROUNDS * wait   # the fourth review: it lapses
            and (j["id"] not in retry or halt.elapsed(config, retry[j["id"]], now) >= again)]
    listed = [j["id"] for j in planner_jobs(config, None, st)]
    all_spec = [j["id"] for j in spec_jobs(config, st.get("seen"))]
    if st.get("down") and st["down"]["job"] not in listed:
        st.pop("down", None)                   # the job it ended in left the list another way
        save()
    if any(j not in all_spec for j in st.get("taken") or []):   # a taken job seen passed, or regrouped
        st["taken"] = [j for j in st["taken"] if j in all_spec]
        save()
    for key in ("early", "held", "downs", "retry"):   # the third review of #45: a job off the list is counted afresh
        if any(j not in listed for j in st.get(key) or {}):
            st[key] = {j: n for j, n in st[key].items() if j in listed}
            save()
    if any(j not in listed for j in st.get("repeat") or {}):
        st["repeat"] = {j: n for j, n in st["repeat"].items() if j in listed}
        save()
    if up:                                     # up with no job of the kit's: the owner's session; nothing typed
        if jobs and not st.get("up_since"):
            st["up_since"] = now
            save()
        elif not jobs and st.get("up_since"):
            st.pop("up_since", None)
            save()
        if st.get("up_since") and halt.elapsed(config, st["up_since"], now) >= config.board["stopped_minutes"] * 60:
            find(config, "planner", "the planner's session is up with no job of the kit's, and %d job%s wait (%s): "
                 "the kit starts none while it is up; factory down planner ends it" % (
                     len(jobs), "" if len(jobs) == 1 else "s", ", ".join(j["id"] for j in jobs[:5])),
                 now, cause={"kind": "planner up"})
        return []
    if st.pop("up_since", None) is not None:
        save()
    if not jobs:
        return []
    refused = halt.door(config)           # V20, the halt (H2): a spec commit's job waits, kept, until the resume
    if refused:
        return [(stem, "not started: " + refused)]
    if gate_shut():                       # the first review of #49 (gate 8): a hold is named as the pace's
        held = "the usage gate is shut" if fleetwatch.gate_is_shut(config, now) else "the factory holds to its pace"
        return [(stem, "not started: %s" % held)]
    # v21.8: a start that failed is tried again in a while, as the job loop does, and named on Health; after
    # floor.planner_restarts more, every floor.grounding_hours, for each job on the list in turn, as one of them may be
    # what does not start. The count is over once a start goes through, or claude is seen there (starts_seen)
    fails = st.get("start_fails", 0) if stem in (own(config).get("start_refused") or {}) else 0
    tries = config.floor["planner_restarts"]
    job = jobs[max(0, fails - tries) % len(jobs)]
    if start_failed(config, stem, now, wait / 60 if fails > tries else START_AGAIN_MINUTES):
        return [(stem, "not started: its last start failed (on Health)")]
    model = config.planner_settings["spec_model" if job["kind"] in ("spec", "phase", "sorting") else "orders_model"]
    n = len(job.get("commits") or [])
    carried = job.get("carried") or {}
    prompt = PLANNER_PROMPTS["version" if job.get("version") else job["kind"]] % dict(
        job, stem=stem, n=n, ran=ran_words(job), asks=asks_words(job), s="" if n == 1 else "s", names=", ".join(job.get("names") or []) or "-",
        moved=moved_words(job, carried), failed=" (failed %s)" % ", ".join(job["failed"]) if job.get("failed") else "")
    # v21.8: on record before the start, which waits for claude: a watcher ended meanwhile leaves the planner at work, and
    # what it files in its first seconds is its job's
    log_at_start = board.log_since(config.vault_dir, None)[1]
    board.job_log(config.vault_dir, "start", job["id"], stem, now)     # its tokens are booked to the job by this line; a
    st.update(job=job, started_at=now, log_at_start=log_at_start)      # record that takes none starts nothing
    st.pop("told", None)
    save()

    def not_started():                        # v21.8: no session has this job, so none is waited for
        for k in ("job", "started_at", "log_at_start"):
            st.pop(k, None)
        save()
        board.job_log(config.vault_dir, "stop", job["id"], stem, now, how=board.NOT_STARTED)
    try:
        why = start(stem, prompt, model)
    except BaseException:                     # cut short (Ctrl-C too): with its session up, claude may be at the job
        import fleetagent
        if config.session(stem) not in fleetagent.tmux_sessions():
            not_started()
        raise
    if why:
        not_started()
        if why == START_FAILED:               # no fault of the job's, as one login expired fails them all: none is held
            if not fails:
                st.pop("start_lettered", None)
            fails = st["start_fails"] = fails + 1
            if fails > tries and not st.get("start_lettered"):       # one letter, at the first pass that can write it
                import theloop
                st["start_lettered"] = bool(theloop.owner_letter(config, "planner-down", "the planner's session does not start",
                                     "the planner's session did not start, %d times in a row, last for %s: the kit tries "
                                     "again every %s h (floor.grounding_hours), and at once when it has seen claude run in "
                                     "that session. Health says what factory-up said; factory up planner tries it by hand, "
                                     "and that session is yours: factory down planner ends it." % (
                                         fails, job["id"], config.floor["grounding_hours"]), now))
            save()
        return [(stem, "not started: " + why)]
    (st.get("retry") or {}).pop(job["id"], None)
    st.pop("start_fails", None)
    save()
    log(config, {"kind": "start", "agent": stem, "job": job["id"], "model": model, "t": now})
    return [(stem, "started for %s (%s)" % (job["id"], model))]


# ---------------------------------------------------------------- v19.3 (K4): the order budget
BUDGET_SHOWN_SECONDS = 86400      # the review of #45 (planner 14): a budget line stands a day, once an order


def budget_findings(config, costs, now):
    """costs: {order: (its kind, the tokens it ended with)}. With board.order_budget set, each order that ended over its
    kind's budget is one finding on Health, standing BUDGET_SHOWN_SECONDS and never found again; with none set,
    nothing. Nothing is refused or stopped. -> [the findings]."""
    budget = config.board.get("order_budget") or {}
    out = []
    with Locked(config, orders=False) as data:
        told = data.setdefault("budget_told", [])
        for oid, (kind, tokens) in sorted(costs.items(), key=lambda kv: order_key(kv[0])):
            cap = budget.get(kind)
            if cap and tokens > cap and oid not in told:
                told.append(oid)
                out.append({"letter": oid, "what": "%s, a %s order, ended at %d tokens, over board.order_budget's %d"
                            % (oid, kind, tokens, cap)})
        del told[:-5000]
    for f in out:
        find(config, f["letter"], f["what"], now,
             cause={"kind": "budget", "order": f["letter"], "until": now + BUDGET_SHOWN_SECONDS})
    return out


def budget_pass(config, now):
    """The orders that ended, from the monitor's record of each order's cost (v19.2's addendum), against the budget:
    tokens are a row's input, output, cache reads and cache writes together. No budget, no monitor record: nothing."""
    import board
    if not config.board.get("order_budget") or not board.exists(config.vault_dir):
        return []
    import sqlite3
    import fleetfresh
    path = fleetfresh.history_db(config)
    if not path or not os.path.exists(path):
        return []
    try:
        con = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            rows = con.execute("SELECT ord, input + output + cache_read + cache_write FROM orders "
                               "WHERE ended IS NOT NULL").fetchall()
        finally:
            con.close()
        rec = board.load(config.vault_dir)
    except Exception:
        return []
    costs = {}
    for oid, tokens in rows:
        o = rec.orders.get(oid)
        if o is not None:
            costs[oid] = (o.get("kind") or "single", int(tokens or 0))
    return [(f["letter"], "over budget") for f in budget_findings(config, costs, now)]


# ---------------------------------------------------------------- K4: stalls, and what Health counts
def counted(config, kind, name, now):
    """One line in the log for a letter of the orchestrator's mailbox the pass acted on (filed) or left, once each."""
    with Locked(config, orders=False) as data:
        seen = data.setdefault("counted", [])
        key = "%s %s" % (kind, name)
        if key in seen:
            return
        seen.append(key)
        del seen[:-2000]
    log(config, {"kind": kind, "letter": name, "t": now})


def stalled_for(stall_hours, order, now, config=None):
    """How many whole stall_hours windows an order has waited at its stage; 0 for one that waits on nobody, or one
    held (v18.5, K9: a held order's stall is never its room's). The clock runs from the stage's move, or from the
    hold's release when that is later."""
    if order.get("stage") not in STAGES + ("picked",) or order["stage"] == "code done" or not order.get("waits_on") \
            or order.get("held"):
        return 0
    since = max([t for t in (order.get("moved_at"), order.get("stall_from")) if isinstance(t, (int, float))] or [None],
                key=lambda t: t or 0)
    if not isinstance(since, (int, float)):
        return 0
    waited = halt.elapsed(config, since, now) if config is not None else now - since   # V20, the halt (H4)
    return max(0, int(waited // (float(stall_hours) * 3600)))


def stall_pass(config, now, poke=None):
    """K4: an order whose stage has not moved in floor.stall_hours: one poke to whoever it waits on, once per window."""
    out = []
    for number, o in sorted(orders(config).items(), key=naming.first_filed):
        if o["stage"] == ISSUED and halt.elapsed(config, o.get("issued_at") or now, now) >= config.floor["stall_hours"] * 3600:
            out += issued_too_long(config, number, o, now, poke)
            continue
        k = stalled_for(config.floor["stall_hours"], o, now, config=config)
        if k < 1:
            continue
        with Locked(config) as data:
            rec = data["orders"][number]
            mark = [rec.get("moved_at"), k]
            if rec.get("stall_window") == mark:
                continue
            rec["stall_window"] = mark
        line = "%s (%s) has waited at %s on you for %d hours" % (
            number, o["task"], o["stage"], int(halt.elapsed(config, o["moved_at"], now) // 3600))
        if poke is not None:
            poke(o["waits_on"], line)
        else:
            import fleetagent
            fleetagent.poke(config, o["waits_on"], None, None, line=line)
        log(config, {"kind": "stall", "order": number, "window": k, "waits_on": o["waits_on"], "t": now})
        out.append((number, "stalled, window %d" % k))
    return out


def issued_too_long(config, number, o, now, poke):
    """The review of #35 (item 4): a number taken and its work order not filed in floor.stall_hours: named on Health,
    and the orchestrator told once."""
    hours = int(halt.elapsed(config, o["issued_at"], now) // 3600)
    find(config, number, "%s, issued for %s %d h ago, has no work order filed: dispatch it or withdraw it "
         "(`factory order withdraw %s`)" % (number, o["task"], hours, number), now,
         cause={"kind": "order", "order": number, "stage": ISSUED})
    with Locked(config) as data:
        rec = data["orders"][number]
        if rec.get("issued_told"):
            return []
        rec["issued_told"] = True
    line = "%s (%s) was issued %d hours ago and its work order is not filed: dispatch it or withdraw it" % (
        number, o["task"], hours)
    if poke is not None:
        poke(legacy_orchestrator(config), line)
    else:
        fleetagent_poke(config, legacy_orchestrator(config), line)
    log(config, {"kind": "issued", "order": number, "t": now})
    return [(number, "issued too long: the orchestrator told")]


def health(config, now):
    import datetime
    import zoneinfo
    try:
        tz = zoneinfo.ZoneInfo(config.timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        tz = datetime.timezone.utc
    return health_at(folder(config), config.floor["stall_hours"], tz, now, vault=config.vault_dir,
                     held_limit=config.board["held_limit_hours"])


def health_at(where, stall_hours, tz, now, vault=None, held_limit=24):
    """What Health shows of the floor, read from its folder (the collector has no factory config): {stuck: the orders
    two windows or more at one stage, oldest first, [{order, task, stage, waits_on, since}]; held (v18.5, K9): the
    orders held, [{order, task, stage, on, who, since}]; days: [{d, acted, left,
    stalled}]; findings: [{letter, what, since}], what the pass could not decide}. Names and times only."""
    import datetime
    iso = lambda t: datetime.datetime.fromtimestamp(t, tz).replace(microsecond=0).isoformat()  # noqa: E731

    def load(name, default):
        try:
            with open(os.path.join(where, name), encoding="utf-8") as h:
                return json.load(h)
        except (OSError, ValueError):
            return default
    recorded = load("orders.json", {}).get("orders") or {}
    board_doc = None
    if vault:                                         # v19.1: the orders are the board record's once converted
        import board
        if board.exists(vault):
            try:
                rec = board.load(vault)
                recorded = board.floor_orders(vault)
                for oid, o in rec.orders.items():             # v19.2 (K4): a stall is read from the status
                    if o.get("status") == "picked" and isinstance(o.get("since"), (int, float)):
                        recorded[oid] = dict(o, number=oid, room=o.get("agent"), stage="picked",
                                             moved_at=o["since"], waits_on=o.get("agent"))
                    elif o.get("status") == "held":           # and a hold from the links it waits on
                        waits = board.unresolved(rec, o)
                        who = [(rec.questions.get(i) or {}).get("to") if k == "question" else "owner" if k == "run"
                               else (rec.orders.get(i) or {}).get("agent") for k, i in waits]
                        recorded[oid] = dict(o, number=oid, room=o.get("agent"), stage="held",
                                             held={"on": [i for _, i in waits], "who": ", ".join(w for w in who if w)
                                                   or None, "since": o.get("since")})
                    elif oid in recorded:
                        recorded[oid] = dict(recorded[oid], stage=o.get("status"), moved_at=o.get("since") or 0,
                                             waits_on=o.get("agent"))
                board_doc = {"for_owner": board.for_owner(rec, now, held_limit, config=halt.beside(where))}       # v19.2 (K8): no count
            except (board.Unreadable, OSError) as problem:
                recorded, board_doc = {}, {"unreadable": str(problem)[:300]}
    stuck = [{"order": n, "task": o.get("task"), "stage": o["stage"], "waits_on": o["waits_on"], "since": iso(o["moved_at"]),
              "_t": o["moved_at"]} for n, o in recorded.items() if isinstance(o, dict) and stalled_for(stall_hours, o, now, config=halt.beside(where)) >= 2]
    stuck.sort(key=lambda r: (r.pop("_t"), r["order"]))
    held = [{"order": n, "task": o.get("task"), "stage": o.get("stage"), "on": o["held"].get("on"),
             "who": o["held"].get("who"), "since": iso(o["held"]["since"]) if isinstance(o["held"].get("since"), (int, float))
             else None} for n, o in sorted(recorded.items(), key=naming.first_filed) if isinstance(o, dict) and isinstance(o.get("held"), dict)]
    days = {}
    try:
        with open(os.path.join(where, "floor.jsonl"), encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                kind = {"acted": "acted", "left": "left", "stall": "stalled"}.get(e.get("kind")) if isinstance(e, dict) else None
                if kind and isinstance(e.get("t"), (int, float)):
                    d = datetime.datetime.fromtimestamp(e["t"], tz).date().isoformat()
                    days.setdefault(d, {"d": d, "acted": 0, "left": 0, "stalled": 0})[kind] += 1
    except OSError:
        pass
    found = load("findings.json", [])
    import places
    if not places.turning(load("places.json", {}), now):       # v21.5 (K3): a watcher that stopped clears no finding, and
        found = [f for f in (found if isinstance(found, list) else [])      # these two are of its own last turn
                 if not (isinstance(f, dict) and finding_kind(f) in ("unfilled", "uncounted", "not taken"))]
    idle_free = []                                    # v18.5 (K12): a room idle past stall_hours with a free order
    for room, st in sorted((load("orders.json", {}).get("idle_free") or {}).items()):
        idle_for = halt.elapsed(halt.beside(where), st["since"], now) if isinstance(st, dict) and isinstance(
            st.get("since"), (int, float)) else None     # V20, the halt (H4): the halt left out
        if idle_for is not None and idle_for > stall_hours * 3600:
            idle_free.append({"room": room, "free": st.get("free"), "hours": int(idle_for // 3600)})
    today = datetime.datetime.fromtimestamp(now, tz).date().isoformat()
    rooms_today = {t: d[today] for t, d in room_numbers_at(where, tz, now).items() if today in d}
    waiting = [w for w in load("orders.json", {}).get("waiting") or [] if isinstance(w, dict)]    # the review of #41
    return {"stuck": stuck, "held": held, "idle_free": idle_free, "rooms_today": rooms_today,             # v18.5
            "waiting": waiting, "board": board_doc,
            "days": [days[d] for d in sorted(days)],
            "findings": [{"letter": f.get("letter"), "what": f.get("what"), "since": iso(f["t"]),   # V20 (K3)
                          "kind": finding_kind(f), "tone": "red" if finding_kind(f) in RED_FINDINGS else "amber"}
                         for f in sorted((f for f in (found if isinstance(found, list) else [])
                                          if isinstance(f, dict) and isinstance(f.get("t"), (int, float))),
                                         key=finding_rank)]}


# ---------------------------------------------------------------- K3: the kit sets a task's state

FLOOR_KEYS = ("state", "orders", "holds")


def task_path(config, task):
    """The task note's path in the vault's board, at any depth below Board/Tasks/, or None. v19.1: in a converted vault,
    the note the record renders for the task."""
    b = _board(config)
    if b:
        t = b.item(config.vault_dir, "tasks", task)
        return os.path.join(config.vault_dir, t["note"]) if t else None
    base = os.path.join(config.vault_dir, "Board", "Tasks")
    for d, _, files in os.walk(base):
        if task + ".md" in files:
            return os.path.join(d, task + ".md")
    return None


def task_props(config, task):
    """The note's front matter ({} when there is no readable note). v19.1: from the record, never the rendered note."""
    import vaultnotes
    b = _board(config)
    if b:
        t = b.item(config.vault_dir, "tasks", task)
        return dict(t["front"]) if t else {}
    path = task_path(config, task)
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as h:
            return vaultnotes.front_matter(h.read())[0]
    except (OSError, vaultnotes.Malformed):
        return {}


def git_vault(config, *args):
    import subprocess
    return subprocess.run(["git", "-C", config.vault_dir, "-c", "user.name=factory", "-c", "user.email=factory@localhost"]
                          + list(args), capture_output=True, text=True)


def list_text(values, link=False):
    return "[%s]" % ", ".join(('"%s"' % v) if link else v for v in values)


def edit_note(text, state=None, orders=None, holds=None, log=None):
    """The note with its kit-owned parts set (state, orders, holds) and one log line added; nothing else touched."""
    lines = text.split("\n")
    close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    want = {}
    if state is not None:
        want["state"] = state
    if orders is not None:
        want["orders"] = list_text(orders)
    if holds is not None:
        want["holds"] = list_text(holds, link=True)
    seen = set()
    for i in range(1, close):
        key = lines[i].split(":", 1)[0].strip()
        if key in want:
            lines[i] = "%s: %s" % (key, want[key])
            seen.add(key)
    for key in [k for k in FLOOR_KEYS if k in want and k not in seen]:
        lines.insert(close, "%s: %s" % (key, want[key]))
        close += 1
    text = "\n".join(lines)
    if log:
        if "\n## Log\n" not in text:
            text = text.rstrip("\n") + "\n\n## Log\n"
        head, tail = text.split("\n## Log\n", 1)
        body = tail.rstrip("\n")
        text = head + "\n## Log\n" + (body + "\n" if body else "") + "- " + log + "\n"
    return text


def today_mmdd(config, now):
    import zoneinfo
    try:
        tz = zoneinfo.ZoneInfo(config.timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        tz = datetime.timezone.utc
    return datetime.datetime.fromtimestamp(now, tz).strftime("%m-%d")


def record_write(config, w, now):
    """v19.1 (K3): one queued task change, written to the record and its note rendered, at once (never waits on a vault
    edit). Raises board.Refused or OSError when it cannot be written; the change then stays queued."""
    import board
    fields, rec = {}, board.load(config.vault_dir)
    if w.get("state") and not board.task_orders(rec, rec.known().now(w["task"])):           # v19.2 (K8): else worked out
        fields["state"] = w["state"]
    if w.get("orders") is not None:
        fields["orders"] = list(w["orders"])
    if w.get("holds") is not None:
        fields["holds"] = list(w["holds"])
    if w.get("log"):
        fields["log"] = w["log"]
    if fields:
        board.change(config.vault_dir, w["task"], fields, who="kit", now=now)


def _same(one, other):
    """v2.0.0 (K2): whether two names are of one task, whatever agent each says it is: a change queued before it was given away."""
    return naming.short(one) == naming.short(other)


def queue_write(config, task, now, on=None, **change):
    """A change of a task note, queued: written by apply_writes, in order, when the note is clean. v18.5 (K7): a change
    of state is a `task` line in the log, with its time, and a hold with whom it waits on (on: hold_kinds). v19.1: in a
    converted vault it is written to the record at once; only one that cannot be written waits in the queue."""
    b = _board(config)
    written = False
    if b and not (own(config).get("task_writes") and any(_same(w["task"], task) for w in own(config)["task_writes"])):
        try:
            record_write(config, dict(change, task=task), now)
            written = True
        except (b.Refused, b.Unreadable, OSError):
            written = False
    if not written:
        with Locked(config, orders=False) as data:
            data.setdefault("task_writes", []).append(dict(change, task=task, since=now))
    if change.get("state"):
        entry = {"kind": "task", "task": task, "state": change["state"], "t": now}
        if on is not None:
            entry["on"] = list(on)
        log(config, entry)


def overturned_pass(config, now):
    """v18.5 (K1): a provisional decision a design session overturned: each task its questions name that is done or
    proposed done is opened again for the rework, once a decision. -> [(task, "open")]"""
    import provisional
    out = []
    try:
        found = [d for d in provisional.read(config.vault_dir)["decisions"].values() if d["provisional"] == "overturned"]
    except Exception:
        return out
    import board
    import sorting
    for d in found:                                 # v2.0.0 (part 6, K4): of a project taken in, the planner sorts what rested on it again
        with contextlib.suppress(board.Refused, board.Unreadable, OSError):          # the next turn tries again
            sorting.overturned(config.vault_dir, d["title"], now)
    now_called = board.names_now(config.vault_dir).now            # v2.0.0 (K2): a question keeps the name its task had
    with Locked(config, orders=False) as data:
        seen = set(data.get("overturned") or [])
        data["overturned"] = sorted(seen | {d["title"] for d in found})
    for d in found:
        if d["title"] in seen:
            continue
        if d.get("gap"):                            # v19.3 (K8): an overturned resolution reopens the gap it settled
            reopen_gap(config, d["gap"], d["title"], now)
        for task in dict.fromkeys(now_called(t) for t in d["tasks"]):
            if task_state(config, task) in ("done", "proposed done"):
                queue_write(config, task, now, state="open", log="%s open: %s overturned" % (today_mmdd(config, now),
                                                                                                d["title"][:6]))
                out.append((task, "open"))
    return out


def reopen_gap(config, gid, title, now):
    """v19.3 (K8): the gap a provisional decision settled, opened again when a design session overturns it: the vault
    has it again (a gap order on its list), and the change order that overturns it closes it. -> True when reopened."""
    b = _board(config)
    if not b:
        return False
    with b.locked(config.vault_dir):
        rec = b.load(config.vault_dir)
        g = rec.gaps.get(rec.known().now(gid))         # a decision names it in either form
        if g is None or not g.get("closed"):
            return False
        new = dict(g, closed=None, closed_by=None, opened=now, reopened_by=title,
                   was_closed_by=g.get("closed_by"))
        new.pop("settled_by", None)
        if new.get("answered"):                        # v2.0.0 (part 5, K3): his answer went with the decision overturned
            for k in ("answer", "answered", "answered_by", "default", "choices", "escalated", "escalated_why"):
                new.pop(k, None)
        b._save(config.vault_dir, rec, "gaps", new, "kit", now, "gap reopen",
                {"reopened_by": title, "was_closed_by": g.get("closed_by")})
    return True


def hold_kinds(found):
    """v18.5 (K7): whom a task's holds wait on, in order, once each: owner (a letter to the owner, a run request),
    design (a letter to a design session), agent (a letter to another agent)."""
    out = []
    for h in found:
        k = "owner" if h.get("kind") == "you" else "design" if h.get("design") else "agent"
        if k not in out:
            out.append(k)
    return out


def apply_writes(config, now):
    """Write the queued task changes whose note is clean, each committed alone in the vault's repository; a dirty note
    waits (never someone else's half-written text), and after floor.stall_hours Health says so, once. -> [(task, what)]"""
    out = []
    with Locked(config, orders=False) as data:
        queued = list(data.get("task_writes") or [])
    left, held = [], set()
    b = _board(config)
    for w in queued:
        if naming.short(w["task"]) in held:                  # an earlier change of this note is still waiting: keep the order
            left.append(w)
            continue
        if b:                                    # v19.1: the record takes it at once; no wait on a vault edit
            try:
                record_write(config, w, now)
                out.append((w["task"], w.get("state") or "holds"))
            except (b.Refused, b.Unreadable, OSError) as problem:
                left.append(w)
                held.add(naming.short(w["task"]))
                if halt.elapsed(config, w["since"], now) >= config.floor["stall_hours"] * 3600:
                    find(config, w["task"], "the kit could not write %s to the board's record for %d h: %s" % (
                        w["task"], (halt.elapsed(config, w["since"], now)) // 3600, str(problem)[:200]), now,
                        cause={"kind": "write", "task": w["task"]})
            continue
        path = task_path(config, w["task"])
        if not path:
            find(config, w["task"], "the kit cannot find %s's note to set its state" % w["task"], now,
                 cause={"kind": "note", "task": w["task"]})
            continue
        rel = os.path.relpath(path, config.vault_dir)
        dirty = git_vault(config, "status", "--porcelain", "--", rel)
        if dirty.returncode != 0 or dirty.stdout.strip():
            left.append(w)
            held.add(naming.short(w["task"]))
            if halt.elapsed(config, w["since"], now) >= config.floor["stall_hours"] * 3600:
                find(config, w["task"], "%s's note has uncommitted changes: the kit has waited %d h to set it %s" % (
                    w["task"], (halt.elapsed(config, w["since"], now)) // 3600, w.get("state") or "its holds"), now,
                    cause={"kind": "write", "task": w["task"]})
            continue
        with open(path, encoding="utf-8") as h:
            text = h.read()
        new = edit_note(text, w.get("state"), w.get("orders"), w.get("holds"), w.get("log"))
        if new != text:
            with open(path + ".tmp", "w", encoding="utf-8") as h:
                h.write(new)
            os.replace(path + ".tmp", path)
            r = git_vault(config, "add", "--", rel)
            if r.returncode == 0:
                r = git_vault(config, "commit", "-q", "-m", "factory: %s %s" % (w["task"], w.get("log") or "holds"), "--", rel)
            if r.returncode != 0:
                # the review of #35 (item 6): never leave the kit's own change half-written: the note as it was, the
                # change kept in the queue for the next pass
                with open(path + ".tmp", "w", encoding="utf-8") as h:
                    h.write(text)
                os.replace(path + ".tmp", path)
                git_vault(config, "reset", "-q", "--", rel)
                left.append(w)
                held.add(naming.short(w["task"]))
                if halt.elapsed(config, w["since"], now) >= config.floor["stall_hours"] * 3600:
                    find(config, w["task"], "the kit could not commit %s's note for %d h: %s" % (
                        w["task"], (halt.elapsed(config, w["since"], now)) // 3600, r.stderr.strip()[:200]), now,
                        cause={"kind": "write", "task": w["task"]})
                continue
        out.append((w["task"], w.get("state") or "holds"))
    with Locked(config, orders=False) as data:
        done = [w for w in queued if w not in left]
        data["task_writes"] = [w for w in data.get("task_writes") or [] if w not in done]
    return out


def task_state(config, task, pending=True, props=None, writes=None):
    """The state the note will have once the queued writes are in. props, writes: the task's and the queue as the caller
    has just read them, for one that asks of every task (v22.1, K3)."""
    state = (task_props(config, task) if props is None else props).get("state")
    if pending:
        for w in (own(config).get("task_writes") or []) if writes is None else writes:
            if _same(w["task"], task) and w.get("state"):
                state = w["state"]
    return state


def task_orders(config, task):
    orders_now = list(task_props(config, task).get("orders") or [])
    for w in own(config).get("task_writes") or []:
        if _same(w["task"], task) and w.get("orders") is not None:
            orders_now = list(w["orders"])
    return orders_now


def on_dispatched(config, number, now):
    """The first order dispatched (its work order filed): open -> claimed; any order joins `orders`."""
    o = orders(config)[number]
    task = o["task"]
    have = task_orders(config, task)
    if number_of(number) in [number_of(h) for h in have]:    # one order, whatever its label says
        return
    have.append(number)
    state = task_state(config, task)
    if state == "open":
        queue_write(config, task, now, state="claimed", orders=have, log="%s claimed; orders %s" % (
            today_mmdd(config, now), ", ".join(have)))
    else:
        queue_write(config, task, now, orders=have, log="%s orders %s" % (today_mmdd(config, now), ", ".join(have)))


def recheck(config, now, poke):
    """A task whose order was withdrawn: its other orders may all be code done now (on_code_done)."""
    with Locked(config, orders=False) as data:
        tasks, data["recheck"] = list(data.get("recheck") or []), []
    for task in tasks:
        mine = [n for n, o in orders(config).items() if o["task"] == task and o["stage"] != WITHDRAWN]
        if mine and task_state(config, task) in ("claimed", "held"):
            on_code_done(config, mine[0], now, poke)
    return [(task, "looked at again: an order withdrawn") for task in tasks]


def task_once(config, task, key):
    with Locked(config, orders=False) as data:
        sent = data.setdefault("task_sent", {}).setdefault(task, [])
        if key in sent:
            return False
        sent.append(key)
        return True


def on_code_done(config, number, now, poke):
    """Every order of the task code done: the inspector gets `an inspection` for the task: claimed -> proposed done."""
    task = orders(config)[number]["task"]
    mine = [o for o in orders(config).values() if o["task"] == task and o["stage"] != WITHDRAWN]   # #35 (item 4)
    if not mine or any(o["stage"] != "code done" for o in mine):
        return
    if task_once(config, task, "task-inspection"):
        send(config, config.inspector, "task-inspection.md", "task-inspection", task, None,
             {"inspector": config.inspector, "orders": ", ".join(sorted((o["number"] for o in mine), key=naming.sort_key)),
              "commits": ", ".join("%s at %s" % (o["number"], o["commits"].get("code")) for o in mine)}, poke)
    queue_write(config, task, now, state="proposed done", log="%s proposed done: every order's code done" % today_mmdd(config, now))


def on_task_verdict(config, name, path, f, now, poke):
    value, task = f.get("Verdict"), f.get("Task", "")
    if task_state(config, task) != "proposed done":
        find(config, name, "%s for %s, which is not proposed done" % (value, task), now)
        return [(name, "left: the task is not proposed done")]
    if value == "done accepted":
        if task_props(config, task).get("builds") and task_once(config, task, "mark-built"):   # a chore builds none
            send(config, config.vault_stem, "mark-built.md", "mark-built", task, None,
                 {"vault": config.vault_stem, "verdict": name}, poke)
        queue_write(config, task, now, state="done", holds=[], log="%s done (%s)" % (today_mmdd(config, now), name[:-3]))
        b = _board(config)
        if b:                                              # v19.1: its orders reported are confirmed done
            b.orders_done(config.vault_dir, task, now)
    else:
        queue_write(config, task, now, state="open", log="%s done not accepted: [[%s]]" % (today_mmdd(config, now), name[:-3]))
        with Locked(config, orders=False) as data:        # a reopened task may be proposed done again
            data.setdefault("task_sent", {}).pop(task, None)
    file_letter(config, path)
    return [(task, value)]


def goal_state(config, goal):
    """A goal note's state, read from Board/Goals at any depth; None when there is no readable note."""
    import vaultnotes
    b = _board(config)
    if b:
        g = b.item(config.vault_dir, "goals", goal)
        return g["front"].get("state") if g else None
    base = os.path.join(config.vault_dir, "Board", "Goals")
    for d, _, files in os.walk(base):
        if goal + ".md" in files:
            try:
                with open(os.path.join(d, goal + ".md"), encoding="utf-8") as h:
                    return vaultnotes.front_matter(h.read())[0].get("state")
            except (OSError, vaultnotes.Malformed):
                return None
    return None


def opens_pass(config, now):
    """K3.1: the method's first row where the notes say it: a planned task whose goal is working and everything it
    waits for is a task note that is done -> open. A wait the kit cannot read as a task (setup:, after:, a note it
    cannot find) leaves the row to the vault (OPEN.md). v22.1 (K3): found in one look over every task; then each is asked
    about again, all of it, as the record is just before its write."""
    out = []
    for task in may_open(config):
        if may_open(config, task):
            queue_write(config, task, now, state="open", log="%s open" % today_mmdd(config, now))
            out.append((task, "open"))
    return out


@one_look
def may_open(config, only=None):
    """The planned tasks opens_pass opens, in the order it finds them. only: that task, when it is one of them."""
    import vaultnotes
    out = []
    carried = carried_now(config)               # v18.5 (K6): a carried task opens when its receiving goal is working
    import unplanned                            # v19.3 (K9): a task an open task gap names does not open
    b = _board(config)
    held, st = unplanned.held_tasks(b.load_cached(config.vault_dir)) if b else set(), _standing(config)
    base = os.path.join(config.vault_dir, "Board", "Tasks")
    for d, _, files in os.walk(base):
        for f in sorted(files):
            if not f.endswith(".md") or only not in (None, f[:-3]):
                continue
            task = f[:-3]
            if task_state(config, task) != "planned" or task in held:
                continue
            props = task_props(config, task)
            if props.get("after") or not props.get("goal") or props.get("component") == "vault":   # a chore: the vault's
                continue
            if goal_state(config, carried.get(task, vaultnotes.board_id(props["goal"]))) != "working" and not (
                    st is not None and st.working(task)):
                continue
            waits = [vaultnotes.board_id(w) for w in props.get("waits_for") or []]
            if all(task_path(config, w) and task_props(config, w).get("state") == "done" for w in waits):
                out.append(task)
    return out


def work_package(config, box, name):
    """True when the letter at <mail>/<box>/<name> asks for a work package (its header block only, never its body), as
    taskholds.for_state reads it. A header that cannot be read is not one: it stays a hold, no release on a guess."""
    if not (box and name):
        return False
    collector = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import letters_source
    got = letters_source.read_headers(os.path.join(config.correspondence, box, name), labels=("asking for",)) or {}
    return any(v.strip().lower().startswith("a work package") for v in got.get("asking for") or [])


def held_orders_pass(config, now, owed, waiting):
    """v18.5 (K9): an order named by a waiting run request, or by a letter owed a reply (its name's `wo27`), is held,
    on the owner (a run request; a letter to the owner), a design session or an agent (the letter's reader). Its stage
    does not change. When the hold lifts it waits on its room again and its stall clock starts fresh. A hold naming
    only its task holds no order. -> [(order, "held on <who>" | "released")]"""
    roster = set(config.agents)
    rooms = {order_key(n): o.get("room") for n, o in orders(config).items()}
    holds = {}
    for r in waiting:
        key = order_key(r.get("wo"))
        if key:
            number = r.get("number")
            holds.setdefault(key, dict({"on": "owner", "who": "owner"},
                                       **({"run": naming.beside("runs", number)} if isinstance(number, int) else {})))
    for o in owed:
        key, box = order_key(o.get("wo")), o.get("box")
        # the review of #39: a hold is a letter the order's room waits on someone else to answer; never a letter in
        # the room's own mailbox (its work order among them), and never a work package wherever it lies
        if not key or box == rooms.get(key) or work_package(config, box, o.get("name")):
            continue
        kind = "owner" if box == config.owner_mailbox else "agent" if box in roster else "design"
        holds.setdefault(key, {"on": kind, "who": "owner" if kind == "owner" else box,
                               "letter": (o.get("name") or "")[:-3] or None})
    out, entries = [], []
    with Locked(config) as data:
        for number, o in data["orders"].items():
            want = holds.get(order_key(number)) if o["stage"] not in ("code done", WITHDRAWN) else None
            have = o.get("held")
            if want and (not have or (have["on"], have["who"]) != (want["on"], want["who"])):
                o["held"] = dict(want, since=(have or {}).get("since", now))      # a new holder: told afresh
                o["waits_on"] = waits_on(config, o)
                entries.append({"kind": "held", "order": number, "on": want["on"], "t": now})
                out.append((number, "held on %s" % want["who"]))
            elif not want and have:
                del o["held"]
                o["stall_from"] = now
                o["waits_on"] = waits_on(config, o)
                entries.append({"kind": "released", "order": number, "t": now})
                out.append((number, "released"))
    for e in entries:
        log(config, e)
    return out


FREE_STAGES = ("tests out", "tests returned", "code out")       # the stages that are the room's to move


def free_order_pass(config, now, poke=None, gate_shut=None):
    """v18.5 (K10): an order held while its room has another that is free (dispatched to it, at a stage that is the
    room's to move, not held, not stopped by the kit): one fixed line to the room naming the free one, once per hold,
    never while the usage gate is shut; by the poke's usual rules for a session busy or down. No free order: nothing
    is said. -> [(order, "told of <free>")]"""
    if gate_shut is None:
        import fleetwatch
        gate_shut = lambda: fleetwatch.gate_is_shut(config, now)    # noqa: E731
    recorded = orders(config)
    out = []
    for number, o in sorted(recorded.items(), key=lambda kv: (number_of(kv[0]) or 0)):
        held = o.get("held")
        if not held or held.get("told") or o["stage"] in ("code done", WITHDRAWN):
            continue
        free = [n for n, f in sorted(recorded.items(), key=lambda kv: (number_of(kv[0]) or 0))
                if n != number and f.get("room") == o.get("room") and f.get("stage") in FREE_STAGES
                and not f.get("held") and not f.get("kit_stopped")]
        if not free or gate_shut():
            continue
        line = "%s (%s) is held on %s; %s (%s) is free: take it up" % (
            number, o["task"], "the owner" if held["who"] == "owner" else held["who"], free[0], recorded[free[0]]["task"])
        if poke is not None:
            poke(o["room"], line)
        else:
            import fleetagent
            fleetagent.poke(config, o["room"], None, None, line=line)
        with Locked(config) as data:
            if data["orders"].get(number, {}).get("held"):
                data["orders"][number]["held"]["told"] = free[0]
        log(config, {"kind": "free", "order": number, "free": free[0], "room": o["room"], "t": now})
        out.append((number, "told of %s" % free[0]))
    return out


def free_orders(recorded, room):
    """The room's free orders (K10's: dispatched to it, at a stage that is its to move, not held, not stopped), by
    number."""
    return [n for n, f in sorted(recorded.items(), key=lambda kv: (number_of(kv[0]) or 0))
            if f.get("room") == room and f.get("stage") in FREE_STAGES and not f.get("held") and not f.get("kit_stopped")]


def idle_pass(config, now, lanes=None):
    """v18.5 (K12): each room idle while it has a free order: since when, kept in the record (`idle_free`), and each
    such stretch a line in the log when it ends ({room, from, to}). Idle as the watcher reads it (no tool call for
    its mail-idle minutes, or no lane at all). -> [(room, "idle with <order>" | "busy again")]"""
    import fleetwatch
    if lanes is None:
        import fleetfresh
        lanes = fleetfresh.read_lanes(config, now)
    recorded = orders(config)
    # the review of #41: from the later of the kit's placing and the watcher's own start (each `factory up` starts it)
    since = max(own(config).get("since") or 0, fleetwatch.loop_started(config))
    out, ended = [], []
    with Locked(config, orders=False) as data:
        state = data.setdefault("idle_free", {})
        for stem, a in config.agents.items():
            if a["type"] != "room":
                continue
            free = free_orders(recorded, stem)
            lane = lanes.get(stem)
            # v19 (K1): a room whose session has made no call since the kit placed its orders is starting and being
            # handed them, not idle with free work (a session that never calls is the silence alarm's)
            called = isinstance((lane or {}).get("last_call"), (int, float)) and lane["last_call"] >= since
            idle = free and called and lane.get("state") != "working" and fleetwatch.idle(lane, now)
            if idle and stem not in state:
                state[stem] = {"since": now, "free": free[0]}
                out.append((stem, "idle with %s" % free[0]))
            elif not idle and stem in state:
                ended.append({"kind": "idle_free", "room": stem, "from": state[stem]["since"], "to": now, "t": now})
                del state[stem]
                out.append((stem, "busy again"))
    for e in ended:
        log(config, e)
    return out


def room_numbers_at(where, tz, now):
    """v18.5 (K12): per room, per day: {idle_free_hours, holds_first_hour, holds_later}, from the floor's log (and the
    stretch still open in its record, to now). A hold counts in its order's first hour when it was filed within an
    hour of the order reaching its room (tests out). Counts and times only."""
    import datetime
    day = lambda t: datetime.datetime.fromtimestamp(t, tz).date().isoformat()    # noqa: E731
    out = {}

    def row(room, d):
        return out.setdefault(room, {}).setdefault(d, {"idle_free_hours": 0.0, "holds_first_hour": 0, "holds_later": 0})
    entries = []
    try:
        with open(os.path.join(where, "floor.jsonl"), encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                    entries.append(e)
    except OSError:
        pass
    room_of = {e["order"]: e.get("room") for e in entries if e.get("kind") == "issue" and e.get("order")}
    out_at = {}
    for e in entries:
        if e.get("kind") == "move" and e.get("to") == "tests out":
            out_at.setdefault(e.get("order"), e["t"])
    for e in entries:
        if e.get("kind") == "idle_free" and isinstance(e.get("from"), (int, float)) and e.get("room"):
            row(e["room"], day(e["from"]))["idle_free_hours"] += (e.get("to", e["t"]) - e["from"]) / 3600.0
        elif e.get("kind") == "held" and room_of.get(e.get("order")):
            first = out_at.get(e["order"])
            key = "holds_first_hour" if first is not None and e["t"] - first <= 3600 else "holds_later"
            row(room_of[e["order"]], day(e["t"]))[key] += 1
    try:
        with open(os.path.join(where, "orders.json"), encoding="utf-8") as h:
            open_ = json.load(h).get("idle_free") or {}
    except (OSError, ValueError, AttributeError):
        open_ = {}
    for room, st in open_.items():
        if isinstance(st, dict) and isinstance(st.get("since"), (int, float)) and now > st["since"]:
            row(room, day(st["since"]))["idle_free_hours"] += (now - st["since"]) / 3600.0
    for days in out.values():
        for r in days.values():
            r["idle_free_hours"] = round(r["idle_free_hours"], 2)
    return out


def holds_pass(config, now):
    """Each claimed or held task's holds, read as the Board reads them: claimed -> held while one waits, held ->
    claimed once none does; `holds` kept as the files' links."""
    import taskholds
    import vaultnotes
    try:
        owed, waiting = taskholds.inputs(config, now)
    except Exception as problem:                 # the Board's sources unreadable: no change on a guess
        with Locked(config, orders=False) as data:
            data["holds_unread"] = True
        find(config, "holds", "the kit could not read what holds the tasks: %s" % type(problem).__name__, now,
             cause={"kind": "holds"})
        return []
    if own(config).get("holds_unread"):
        with Locked(config, orders=False) as data:
            data["holds_unread"] = False
    out = held_orders_pass(config, now, owed, waiting)              # v18.5 (K9): which order is held, and on whom
    base = os.path.join(config.vault_dir, "Board", "Tasks")
    for d, _, files in os.walk(base):
        for f in files:
            if not f.endswith(".md"):
                continue
            task = f[:-3]
            state = task_state(config, task)
            if state not in ("claimed", "held") or task_props(config, task).get("component") == "vault":
                continue
            found = taskholds.holds(task, state, owed, waiting, config.owner_mailbox,
                                    [s for s in config.agents])
            links = taskholds.names(taskholds.for_state(found, config.correspondence))
            have = list(task_props(config, task).get("holds") or [])
            want = "held" if links else "claimed"
            if want != state or links != have:
                what = ("held on %s" % ", ".join(l.strip("[]") for l in links)) if links else "released"
                queue_write(config, task, now, state=want, holds=links, on=hold_kinds(taskholds.for_state(
                    found, config.correspondence)) if links else None, log="%s %s" % (today_mmdd(config, now), what))
                out.append((task, want))
    return out
