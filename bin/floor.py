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
    """The trade's "Passes when" lines, word for word: the **Passes when:** line's own text and the lines below it up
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
    """What the pass could not act on, for Health: [{t, letter, what}], newest kept, one per letter and reason."""
    try:
        with open(findings_path(config), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def find(config, letter, what, now):
    have = findings(config)
    if any(f.get("letter") == letter and f.get("what") == what for f in have):
        return
    os.makedirs(folder(config), exist_ok=True)
    tmp = findings_path(config) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump((have + [{"t": now, "letter": letter, "what": what}])[-200:], h, indent=1)
    os.replace(tmp, findings_path(config))


def render(template, values):
    with open(os.path.join(KIT, "mail", "templates", template), encoding="utf-8") as h:
        text = h.read()
    for k, v in values.items():
        text = text.replace("{{%s}}" % k, str(v))
    return text


def send(config, to, template, slug, task, number, values, poke=None):
    """One of the kit's letters, signed `factory`, from its template, in `to`'s mailbox, poked. -> its path."""
    import mailnames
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


def floor_pass(config, now, poke=None):
    """One pass. -> [(what, outcome)]. Never the owner's mailbox; never a letter signed `factory`; nothing before the
    watcher's first-run cutoff (K6: nothing is sent about the past)."""
    if not config.floor["enabled"]:
        return []
    import fleetwatch
    import mailnames
    since = fleetwatch.started_at(config, now)
    out = []
    recorded = orders(config)
    # 1. a work order filed in a trade's mailbox (or already in its handled/) under a number the kit issued: tests out
    for stem, a in config.agents.items():
        if a["type"] != "trade":
            continue
        box = os.path.join(config.correspondence, config.mailbox(stem))
        for where in (box, os.path.join(box, config.layout["handled"])):
            for name, path in letters_in(where):
                named = mailnames.parse(name)
                if not named or named["sender"] != config.orchestrator or not named["wo"]:
                    continue
                number = "wo-%d" % named["wo"]
                o = recorded.get(number)
                if o and o["stage"] == ISSUED and o["trade"] == stem:
                    move(config, number, "tests out", "kit", why="its work order filed", letter=name)
                    out.append((number, "tests out"))
    # 2. the typed letters in the orchestrator's mailbox
    box = os.path.join(config.correspondence, config.mailbox(config.orchestrator))
    for name, path in letters_in(box, since):
        f = typed(path)
        if f.get("From") == "factory" or (mailnames.parse(name) or {}).get("sender") == "factory":
            continue
        if "Order" in f or "Stage" in f:
            out += on_done(config, name, path, f, now, poke)
        elif "Verdict" in f:
            out += on_verdict(config, name, path, f, now, poke)
    return out


def on_done(config, name, path, f, now, poke):
    number, stage, commit = f.get("Order", ""), f.get("Stage", ""), f.get("Commit", "")
    o = orders(config).get(number)
    if o is None:
        find(config, name, "Order %r names no order the kit issued" % number, now)
        return [(name, "left: no such order")]
    if f.get("From") != o["trade"]:
        find(config, name, "%s is %s's order, not %s's" % (number, o["trade"], f.get("From")), now)
        return [(name, "left: not the order's trade")]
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
        move(config, number, "tests with the inspector", "kit", commit=commit, why=name)
        file_letter(config, path)
        return [(number, "tests with the inspector")]
    if o["stage"] != "code out":
        find(config, name, "a code done for %s, which is %s" % (number, o["stage"]), now)
        return [(name, "left: not at the code stage")]
    move(config, number, "code done", "kit", commit=commit, why=name)
    file_letter(config, path)
    return [(number, "code done")]


def on_verdict(config, name, path, f, now, poke):
    value, task, commit = f.get("Verdict", ""), f.get("Task", ""), f.get("Commit", "")
    if value not in VERDICTS:
        find(config, name, "Verdict %r is none of the four" % value, now)
        return [(name, "left: no verdict")]
    if value not in ("tests accepted", "tests rejected"):
        return []                                         # a task's verdict: K3
    # fail closed: the order's task, its tests commit as the trade reported it, and the order with the inspector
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
            send(config, o["trade"], "code-stage.md", "code-stage", task, number,
                 {"trade": o["trade"], "commit": commit, "verdict": name, "work_order": o.get("letter") or number}, poke)
        move(config, number, "code out", "kit", why=name)
        file_letter(config, path)
        return [(number, "code out")]
    verdicts = list(o.get("verdicts") or []) + [name]
    if len(verdicts) >= 2:                                # a second rejection is the orchestrator's
        if sent_once(config, number, "rejected-twice"):
            send(config, config.orchestrator, "rejected-twice.md", "rejected-twice", task, number,
                        {"trade": o["trade"], "orchestrator": config.orchestrator, "commit": commit,
                         "verdicts": "\n".join("- `%s`" % v for v in verdicts)},
                        poke)
        move(config, number, "tests returned", "kit", why=name, verdicts=verdicts, kit_stopped=True)
        return [(number, "tests rejected twice: the orchestrator's")]
    if sent_once(config, number, "tests-returned:%s" % commit):
        send(config, o["trade"], "tests-returned.md", "tests-returned", task, number,
             {"trade": o["trade"], "commit": commit, "verdict": name}, poke)
    move(config, number, "tests returned", "kit", why=name, verdicts=verdicts, rejections=o.get("rejections", 0) + 1)
    file_letter(config, path)
    return [(number, "tests returned")]
