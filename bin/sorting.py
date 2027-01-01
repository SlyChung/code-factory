"""sorting.py -- v2.0.0 (part 6, K4): what an older factory left unfinished, sorted by the planner. Standard library only.

before.json's `pile` (bin/takein.py) is what came in to be sorted: unfinished tasks about something built, goals not signed off,
requirements that failed, changes nobody built, suites that fail. Each is settled once, by `factory board sort`:

  --into <task>     taken up by a task of the new board, which is in a phase, on either of its lists. Items with one cause name one task
  --close "<why>"   closed, with its reason

What was settled is in Board/record/sorted.json, and Board/Sorted.md is the page of it for a person. The owner may put one back
(`sort back <item>`). Until nothing is left no phase is signed open (board.sign). What is not sorted is no task, so it counts toward no
phase and no limit.
"""
import copy
import hashlib
import json
import os
import re

import board
import takein

SORTED = os.path.join("Board", "record", "sorted.json")
PAGE = os.path.join("Board", "Sorted.md")
SESSION = 20                             # items the planner sorts in one session
NO_ORDER = "closed with no order: "      # as board.run writes it in the task's log
LIVE = ("requirement", "suite")          # what a later run of a suite may say something new of
USAGE = ("sort | sort <item>[,<item>...] --into <task>[,<task>...] | sort <item>[,<item>...] --close \"<why>\" | "
         "sort back <item> --why \"<why>\" (the owner's)")


def read(vault):
    """{"items": {key: how it was settled}, "back": [what the owner put back], "planned": [the goals a job has planned]}. A file that is there and cannot be read raises board.Unreadable:
    nothing is taken for sorted on a guess."""
    path = os.path.join(vault, SORTED)
    if not os.path.lexists(path):
        return {"items": {}, "back": []}
    got = board._read_json(path, SORTED)
    if not isinstance(got, dict) or not isinstance(got.get("items"), dict) or not isinstance(got.get("back"), list):
        raise board.Unreadable("%s is no record of what was sorted" % SORTED)
    return got


def before(vault):
    """before.json, or None: no project was taken in."""
    try:
        return takein.read(vault)
    except (OSError, ValueError) as problem:
        raise board.Unreadable("%s cannot be read: %s" % (takein.BEFORE, type(problem).__name__)) from None


def key(item):
    return "%s %s" % (item["kind"], item["id"])


def _settled(item, got):
    """How an item was settled, or None. What a suite's later run says otherwise of than when it was settled, or
    leaves without its tests' word, waits again."""
    s = got["items"].get(key(item))
    if s is None or item["kind"] in LIVE and s.get("said") != says(item):
        return None
    if (item["kind"] == "change" or "to" in s) and not set(item.get("fails") or []) <= set(s.get("fails") or []):
        return None                               # one closed as an older task leaves them on the list by themselves (takein.set_aside)
    return None if item["kind"] == "suite" and not set(item["requirements"]) <= set(s.get("about") or []) else s


def says(item):
    """What an item says of itself, without what differs from run to run: a suite's last lines, with their times."""
    return item.get("mark") or item.get("why")


def ended(rec, item):
    """Why a task was closed with no order (`factory board set <task> state=done why=...`), so that nobody did its work; None for any other."""
    if (item.get("front") or {}).get("state") != "done" or board.task_orders(rec, item["id"]):
        return None
    return item.get("nobody")


def left(vault, done=None, got=None):
    """The items still to be sorted, those of one space and one requirement side by side; [] where no project was taken in."""
    done = before(vault) if done is None else done
    if not done or not done.get("pile"):
        return []
    got = read(vault) if got is None else got
    out = [x for x in done["pile"] if _settled(x, got) is None]
    return sorted(out, key=lambda x: (x["space"] or "~", takein.naming_key(sorted(x["requirements"], key=takein.naming_key)[0]) if x["requirements"]
                                      else [(2, 0, "")], takein.naming_key(x["id"]), x["kind"]))


def job(vault):
    """The planner's job of it, or None. Its name says how many are left, and which: closing a task may put as many on the list as it takes
    off, and each session's work gives the next one another name."""
    items = left(vault)
    n, which = len(items), hashlib.sha256("\n".join(sorted(map(key, items))).encode("utf-8", "surrogateescape")).hexdigest()[:6]
    return {"id": "sorting@%d-%s" % (n, which), "kind": "sorting", "left": n, "what": "%d thing%s the older factory left unfinished: sort %s" % (
        n, "" if n == 1 else "s", "it" if n == 1 else "the first %d" % min(n, SESSION) if n > SESSION else "them")} if n else None


def refuse_opening(vault, phase):
    """Raises board.Refused while anything is left: no phase is signed open until then."""
    n = len(left(vault))
    if n:
        raise board.Refused("sign: %s does not open yet: %d thing%s of the older factory's %s not sorted (factory board sort lists them; the "
                            "planner sorts them)" % (phase, n, "" if n == 1 else "s", "is" if n == 1 else "are"))


def _find(pile, word):
    """The item a word names: its own name, or its kind before it, where two have one name."""
    word = " ".join(word.split())
    got = [x for x in pile if word in (x["id"], key(x))]
    if not got:
        raise board.Refused("sort: %s is nothing the older factory left to be sorted (factory board sort lists what is)" % word)
    if len(got) > 1:
        raise board.Refused("sort: %s names %d things: say which, %s" % (word, len(got), " or ".join('"%s"' % key(x) for x in got)))
    return got[0]


def _names(text):
    return list(dict.fromkeys(w.strip() for w in text.split(",") if w.strip()))


def settle(vault, words, who, now, into=(), close=None):
    """-> lines. What was settled already is refused: the owner puts it back first."""
    with board.locked(vault):
        rec, done, got = board.load(vault), before(vault), read(vault)
        if not done:
            raise board.Refused("sort: no project was taken in")
        items = [_find(done["pile"], w) for w in words]
        if not items or bool(into) == bool(close):
            raise board.Refused(USAGE)
        for x in items:
            was = _settled(x, got)
            if was:
                raise board.Refused("sort: %s is sorted already: %s. The owner may put it back" % (x["id"], said(rec, was)))
        import closing
        writes, tasks, st = [], [], closing.of(rec)
        for t in dict.fromkeys(rec.known().now(t) for t in into):
            task = rec.tasks.get(t)
            if task is None:
                raise board.Refused("sort: %s is no task of the board: add it first (factory board add task)" % t)
            closing._asked_to_drop(rec, t, "sort")
            if task.get("left") or st.done(t):         # one closed with no order too
                raise board.Refused("sort: %s is %s: what is still to be done goes into a task that is" % (t, "no longer worked" if task.get("left") else "done"))
            goal = st.homes.get(t) or board._goal_of(task)
            phase = rec.phases.get(board.phase_id(board._phase_of_goal(rec, goal))) or {}
            if phase.get("closed") or ((rec.goals.get(goal) or {}).get("front") or {}).get("state") == "accomplished":
                raise board.Refused("sort: %s is in %s, which is %s: add the task under a goal of a phase still to come" % (
                    t, phase["id"] if phase.get("closed") else goal, "closed" if phase.get("closed") else "signed off"))
            task = json.loads(json.dumps(task))
            task["takes_up"] = list(dict.fromkeys((task.get("takes_up") or []) + [key(x) for x in items]))
            if not phase.get("opened") and goal not in (got.get("planned") or []):
                task.setdefault("sorted", True)   # no plan of its goal by itself, until a job has planned that phase (closing.planned_goals)
            closing._said(task, now, "takes up, of the older factory: %s" % ", ".join(x["id"] for x in items))
            tasks.append(t)
            writes.append(("tasks", task))
        how = {"to": tasks} if tasks else {"closed": " ".join(close.split())}
        for x in items:
            got["items"][key(x)] = dict(how, at=now, by=who, said=says(x), **({"about": list(x["requirements"])} if x["kind"] == "suite" else {"fails": list(x["fails"])} if x.get("fails") else {}))
        again = takein.set_aside(done, closed_keys(rec, got))
        n = len(left(vault, done, got))
        _write(vault, rec, done, got, writes, who, now, "sort", {"items": [key(x) for x in items], **how, "left": n}, again)
        out = ["%s: %s; %d left" % (", ".join(x["id"] for x in items), said(rec, dict(how, by=who)), n)]
        named = {r["id"] for _, t in writes for r in board.requirements(t)}
        bare = [r for r in dict.fromkeys(r for x in items for r in x["requirements"]) if r not in named]
        if tasks and bare:
            out.append("no requirement of that task: %s. Where the work is to prove one, factory board add requirement %s --spec <it>" % (", ".join(bare), tasks[0]))
        return out


def back(vault, word, why, who, now):
    """The owner puts one back. The task that took it up stays, and says so."""
    if who != "owner":
        raise board.Refused("sort back is the owner's")
    with board.locked(vault):
        rec, done, got = board.load(vault), before(vault), read(vault)
        x = _find((done or {}).get("pile") or [], word)
        was = got["items"].pop(key(x), None)
        if was is None:
            raise board.Refused("sort back: %s is not sorted yet" % x["id"])
        got["back"].append({"item": key(x), "was": was, "why": " ".join((why or "").split()), "at": now})
        writes = []
        for t in where(rec, was)[0]:
            if t in rec.tasks:
                import closing
                task = json.loads(json.dumps(rec.tasks[t]))
                task["takes_up"] = [k for k in task.get("takes_up") or [] if k != key(x)]
                closing._said(task, now, "the owner put %s back to be sorted" % x["id"])
                writes.append(("tasks", task))
        again = takein.set_aside(done, closed_keys(rec, got))
        n = len(left(vault, done, got))
        _write(vault, rec, done, got, writes, who, now, "sort back", {"items": [key(x)], "left": n}, again)
        return ["%s is to be sorted again; %d left. It was: %s" % (x["id"], n, said(rec, was))]


def overturned(vault, title, now):
    """A decision that was provisional when the project was taken in, and that a design session overturned since: what the older factory built on it is
    to be sorted again, whatever became of the task that took it up. -> whether it went back; once for each."""
    import provisional
    with board.locked(vault):
        rec, done = board.load(vault), before(vault)
        x = next((x for x in (done or {}).get("pile") or [] if key(x) == "decision " + provisional.plain(title)), None)
        if x is None or x.get("overturned"):
            return False
        got = read(vault)
        was = got["items"].pop(key(x), None)
        for y in [x] + [y for y in (done.get("came") or {}).get("pile") or [] if key(y) == key(x)]:          # as it came too: each judging begins there (takein.suites)
            y.update(overturned=True, why=y["why"].replace("it is provisional", "it was overturned", 1))
        if was is not None:
            got["back"].append({"item": key(x), "was": was, "why": "it was overturned", "at": now, "by": "kit"})
        takein.set_aside(done, closed_keys(rec, got))
        _write(vault, rec, done, got, [], "kit", now, "sort back", {"items": [key(x)], "left": len(left(vault, done, got))}, True)
        return True


def taken_up(vault):
    """{a decision, as its item has it (provisional.plain): the tasks that do what was built on it now}."""
    got = read(vault)["items"]
    mine = {k.partition(" ")[2]: s for k, s in got.items() if k.startswith("decision ")}
    rec = board.load(vault) if mine else None
    return {d: where(rec, s)[0] for d, s in mine.items()}


def worked(vault, rec, tasks):
    """Whether each of these older tasks is sorted, with nothing new said of it since, and what took it up is done."""
    import closing
    got, st, pile = read(vault), closing.of(rec), {x["id"]: x for x in (before(vault) or {}).get("pile") or [] if x["kind"] in takein.BESIDE}
    how = [_settled(pile[t], got) if t in pile else None for t in tasks]
    return all(s and all(st.done(n) for n in where(rec, s)[0]) for s in how)


def still(vault, rec, rid):
    """What the older factory left of a requirement that is still to be done: the older tasks that hold it, a change of its section, and its own failure or
    run, each until what took it up is done."""
    done = before(vault)
    if not done:
        return []
    import closing
    r, got, st = done["requirements"].get(rid) or {}, read(vault), closing.of(rec)
    own = [(x["id"], _settled(x, got)) for x in done["pile"] if x["kind"] in ("change", "requirement") and rid in x["requirements"]]
    return [t for t in r.get("open") or [] if "held" not in r and not worked(vault, rec, [t])] + [
        i for i, s in own if s is None or not all(st.done(n) for n in where(rec, s)[0])]


def closed_keys(rec, got):
    """The names of the items nobody works: what an older task, or a change, said of a requirement holds it no more (takein.set_aside)."""
    return {k for k, s in got["items"].items() if not where(rec, s)[0]}


def _write(vault, rec, done, got, writes, who, now, what, fields, again=False):
    """The record of it, the page, the tasks and the log's line, in one commit. Under the lock. again: before.json is changed too."""
    files = {SORTED: json.dumps(got, indent=1, sort_keys=True, ensure_ascii=False) + "\n", PAGE: page(rec, done, got)}
    if again:
        files[takein.BEFORE] = takein._dump(done)
    for kind, item in writes:
        files[board.item_rel(kind, item)] = board._dump(item)
        files.update(board._notes_of(kind, item))
    rel, text = board._log_line(vault, now, {"what": what, "kind": "board", "id": "board", "who": who, "fields": fields})
    files[rel] = text
    board.write_files(vault, files, "board: %s %s (%s)" % (what, ", ".join(fields["items"][:6]), who))


def unplanned(vault, rec, goal):
    """Whether a task added to a goal now is there for what is sorted, as far as can be told: something is left to sort, and no job has planned the
    goal's phase, which is not open."""
    if (rec.phases.get(board.phase_id(board._phase_of_goal(rec, goal))) or {}).get("opened"):
        return False
    done = before(vault)
    if not done:
        return False
    got = read(vault)
    return goal not in (got.get("planned") or []) and bool(left(vault, done, got))


def planned(vault, phase, now):
    """A job has planned this phase: what was sorted into its goals is part of that plan now, and so is what will be. phase None: another
    job ended; the goals with a plan of their own (a spec job's, or of a session cut short) are remembered as planned, no more, and not while
    something is left to sort: a task may be there only to take that up, its sorting cut short, and planning a goal once more loses nothing."""
    import closing
    with board.locked(vault):
        done = before(vault)
        if not done:                              # nothing was taken in, so nothing is sorted
            return
        rec, got, items = board.load(vault), read(vault), []
        if phase is None and left(vault, done, got):
            return
        homes = {t: g or board._goal_of(rec.tasks[t]) for t, g in closing.of(rec).homes.items()}          # one carried here is this phase's
        goals = closing.planned_goals(rec) if phase is None else {g for g in homes.values() if board._phase_of_goal(rec, g) == str(phase)}
        new = sorted(g for g in goals if g in rec.goals and g not in (got.get("planned") or []))
        for tid, t in rec.tasks.items():
            if t.get("sorted") is True and phase is not None and board._phase_of_goal(rec, homes.get(tid)) == str(phase):
                items.append(("tasks", dict(json.loads(json.dumps(t)), sorted="planned")))
        if items or new:
            got["planned"] = (got.get("planned") or []) + new
            _write(vault, rec, done, got, items, "kit", now, "planned", {"items": [t["id"] for _, t in items] or new, "phase": str(phase or "")})


def where(rec, how):
    """-> (the tasks that do an item's work now, why nobody will): a task merged or moved is followed to the one that has its work, and
    one that was dropped, or closed with no order, does none. ([], its reason) of what was closed."""
    if "closed" in how:
        return [], how["closed"]
    tasks, dropped = [], []
    for t in how["to"]:
        t, seen = rec.known().now(t), set()
        while t not in seen and (rec.tasks.get(t) or {}).get("left"):
            seen.add(t)
            went = rec.tasks[t]["left"]
            if not went.get("to"):
                dropped.append("%s was dropped: %s" % (t, went.get("why") or "no reason given"))
                t = None
                break
            t = rec.known().now(went["to"])
        why = ended(rec, rec.tasks[t]) if t in rec.tasks else None
        if why:
            dropped.append("%s was closed with no order: %s" % (t, why))
            t = None
        if t and t not in tasks:
            tasks.append(t)
    return tasks, None if tasks else "; ".join(dropped)


def said(rec, how):
    tasks, why = where(rec, how)
    return "into %s" % ", ".join(tasks) if tasks else "closed: %s" % why


def closed(rec, done, got):
    """The items that nobody works: closed by the planner, or taken up by a task that was dropped since."""
    return [x for x in done["pile"] for s in [_settled(x, got)] if s and not where(rec, s)[0]]


def followed(vault, rec, items):
    """The files that change with it where a task that takes one up leaves its list, changes its state, or is given an order or loses one, by this
    write (board._save, _save_many): the page says where the item went, and what a dropped one held is judged by its tests. {} else."""
    now, orders = {i["id"]: i for kind, i in items if kind == "tasks"}, {i["id"]: i for kind, i in items if kind == "orders"}
    gone = lambda o: (o or {"status": "withdrawn"}).get("status") == "withdrawn"          # noqa: E731
    given = any((now.get(o.get("task")) or rec.tasks.get(o.get("task")) or {}).get("takes_up") and gone(o) != gone(rec.orders.get(n)) for n, o in orders.items())
    state = lambda i: (i.get("front") or {}).get("state")          # noqa: E731
    if not given and not any(i.get("takes_up") and (i.get("left") or state(i) != state(rec.tasks.get(t) or {})) for t, i in now.items()):
        return {}
    done = before(vault)
    if not done:
        return {}
    then = copy.copy(rec)
    then.tasks, then.orders = dict(rec.tasks, **now), dict(rec.orders, **orders)
    got = read(vault)
    again = takein.set_aside(done, closed_keys(then, got))
    return dict({PAGE: page(then, done, got)}, **({takein.BEFORE: takein._dump(done)} if again else {}))


# ---------------------------------------------------------------- what is shown

def _cell(text):
    """One cell: a link in an older title, or in a reason, may lead to what stayed there, so its words alone stand here."""
    return re.sub(r"\[\[|\]\]", "", re.sub(r"\s+", " ", str(text or ""))).replace("|", "\\|")


def page(rec, done, got):
    """Board/Sorted.md: what was closed first, as that is what the owner may put back."""
    rows = {"closed": [], "to": []}
    for x in done["pile"]:
        s = _settled(x, got)
        if s:
            tasks, why = where(rec, s)
            rows["to" if tasks else "closed"].append("| `%s` | %s | %s |" % (
                _cell(x["id"]), _cell(x["title"]), ", ".join("[[%s]]" % t for t in tasks) if tasks else _cell(why)))
    n = len(left(None, done, got))
    return "\n".join(["---", "type: sorted", "tags: [board]", "---", "", "# Sorted", "",
                      "What the older factory left unfinished, and what became of each. %d of %d still to be sorted. The kit writes this page." % (n, len(done["pile"])),
                      "", "## Closed", "", "One that was closed wrongly goes back: `factory board sort back <item> --why \"<why>\"`, the owner's.", "",
                      "| Item | What it was | Why it was closed |", "| --- | --- | --- |"] + rows["closed"] + [
                          "", "## Taken up", "", "| Item | What it was | Now in |", "| --- | --- | --- |"] + rows["to"]) + "\n"


def lines(vault, every=False):
    """`factory board sort`: the first of what is left, and the counts."""
    done = before(vault)
    if not done:
        return ["no project was taken in"]
    rec, got = board.load(vault), read(vault)
    rest = left(vault, done, got)
    put_back = {b["item"]: b for b in got["back"]}
    shown = rest if every else rest[:SESSION]
    out = ["%d of %d sorted (%d closed), %d left%s" % (len(done["pile"]) - len(rest), len(done["pile"]), len(closed(rec, done, got)), len(rest), "; the first %d:" % len(shown) if len(shown) < len(rest) else ":" if rest else "")]
    for x in shown:
        out.append("%s · %s: %s%s%s%s" % (key(x), x["title"], x["why"], "; of %s" % x["space"] if x["space"] else "",
                                          "; goal %s" % rec.known().now(x["goal"]) if x["goal"] else "",
                                          "; about %s" % ", ".join(x["requirements"][:8]) + (" and %d more" % (len(x["requirements"]) - 8) if x["requirements"][8:] else "")
                                          if x["requirements"] else ""))
        if key(x) in put_back:
            b = put_back[key(x)]
            out.append("   %s put it back%s; it was %s" % ("the kit" if b.get("by") == "kit" else "the owner", ": " + b["why"] if b["why"] else "", said(rec, b["was"])))
    if rest:
        out.append("what an older task or goal said: factory board before <its name>")
    return out


def command(argv, who, now, vault):
    """`factory board sort ...` -> lines."""
    a = list(argv)
    if a in (["sort"], ["sort", "--all"]):
        return lines(vault, every=len(a) == 2)
    if a[1:2] == ["back"]:
        a, why = board._option(a, "--why")
        if len(a) != 3:
            raise board.Refused(USAGE)
        return back(vault, a[2], why, who, now)
    a, into = board._option(a, "--into")
    a, close = board._option(a, "--close")
    if len(a) != 2 or a[1].startswith("-"):
        raise board.Refused(USAGE)
    if close is not None and not close.strip():
        raise board.Refused("sort: say why it is closed, --close \"<why>\"")
    return settle(vault, _names(a[1]), who, now, into=_names(into or ""), close=close)
