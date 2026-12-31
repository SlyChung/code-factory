#!/usr/bin/env python3
"""v19.3 (K3, K9): the unplanned board, and when a goal opens.

The unplanned board is every open gap of the board's record (`gaps/<gap>.json`): its level (scope, goal, task, or
order: a task with no work orders), its phase, what is missing, its kind (the gap hunt's kinds), what it holds up, who
has it and since when; and the rows a kit check adds, computed at every read and never stored. Who has a gap is worked
out, never set: the owner for one the vault escalated, from its escalation; the planner for a work-order gap; the vault
for any other (it needs words in the spec), each from the gap's filing.

The kit check's rows, each the planner's: a requirement of a planned task (one with work orders, not done) that no
order covers; an order of such a task that covers no requirement; a requirement reported done (an order's done form
filed) that no order of its task names a test for.

K9: inside a phase the owner has signed open, a planned goal opens when it has tasks, every goal it comes after is
accomplished, and no open gap at goal or task level holds it. A gap holds the goals and tasks it names (a task holds
its goal), or, naming none, every goal of its phase. The kit works it out (`board.goal_state`, at each floor pass); a
goal already open is never closed by a gap filed after it. Standard library only.
"""
import datetime
import re

import board
import vaultnotes
import names as naming  # noqa: E402

LEVELS = ("scope", "goal", "task", "order")
OPENING = ("goal", "task")                  # the levels that hold a goal from opening (K9)
KINDS = vaultnotes.GAP_KINDS                # the gap hunt's (method/gap-hunt.md)
RULES = ("uncovered", "covers nothing", "untested", "no orders", "no must-finish")
WORK = ("tests", "code", "one", None)       # a task's work orders by kind; mail, issue, question and built are not
BY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:#/-]{0,79}$")
USAGE = ("usage: factory board gap add <phase> <level> \"<what is missing>\" [--kind <kind>] [--holds <id>,...] | "
         "gap close <gap> --by <change order or board change> | gap escalate <gap> --why \"<why the owner>\" "
         "[--default \"<yours>\"] [--choices \"<one> | <another>\"] | gap answer <gap> \"<the owner's answer>\"")


# ---------------------------------------------------------------- the gap commands

def _phase(text):
    p = naming.phase_number(text)
    if p is None:
        raise board.Refused("gap add: the phase is a number, with a letter for one added between two (8, 8b), not %r" % text)
    return p


def gap(vault, args, who, now):
    """`gap add`, `gap close --by`, `gap escalate`, `gap answer`. -> the gap's ID."""
    if args[:1] == ["close"]:
        rest, by = board._option(list(args), "--by")
        if len(rest) != 2:
            raise board.Refused(USAGE)
        if not by or not BY_RE.fullmatch(by):
            raise board.Refused("gap close: --by names what filled it, one name: the change order, or the board's part "
                                "or commit that landed (like --by co-3, --by p1-t4-builders)")
        # the review of #45 (spec 8): who settled it, from who closes it: an escalated gap was the owner's ruling
        return _settle(vault, rest[1], who, now, "gap close", lambda g: dict(
            g, closed=now, closed_by=by, settled_by="owner" if g.get("escalated") else who))
    if args[:1] == ["escalate"]:
        args, why = board._option(list(args), "--why")
        args, default = board._option(args, "--default")
        args, choices = board._option(args, "--choices")
        choices = board.choices_of(choices, "gap escalate")
        if len(args) != 2:
            raise board.Refused(USAGE)
        why = " ".join(str(why or "").split())      # the second review of #47, the owner's ruling: a reason, shown
        if not why:                                 # as "why it came" on the Board
            raise board.Refused("gap escalate: say why it is the owner's, --why \"<reason>\" (method/board.md)")

        def escalate(g):
            if g.get("escalated") and not g.get("answered"):
                raise board.Refused("gap escalate: %s is the owner's already" % g["id"])
            if g.get("level") == "order":
                raise board.Refused("gap escalate: %s is a work-order gap, the planner's; the vault escalates a gap that "
                                    "needs words in the spec" % g["id"])
            # v2.0.0 (part 5, K3): raised again after his answer, it waits on him again; the log keeps the answer
            g = {k: v for k, v in g.items() if k not in ("answer", "answered", "answered_by", "default", "choices")}
            return dict(g, escalated=now, escalated_why=why[:400], **({"default": " ".join(default.split())} if default else {}),
                        **({"choices": choices} if choices else {}))
        return _settle(vault, args[1], who, now, "gap escalate", escalate)
    if args[:1] == ["answer"]:                      # v2.0.0 (part 5, K3): the owner's; the gap is the vault's again, his
        if len(args) < 3 or not " ".join(args[2:]).strip():          # words on it, and a change order closes it
            raise board.Refused(USAGE)

        def answered(g):
            if not g.get("escalated"):
                raise board.Refused("gap answer: %s was not raised to the owner" % g["id"])
            if g.get("answered"):
                raise board.Settled(g["id"], g.get("answered_by"), g["answer"])
            return dict(g, answer=" ".join(args[2:]).strip(), answered=now, answered_by=who)
        return _settle(vault, args[1], who, now, "gap answer", answered)
    args, holds = board._option(list(args), "--holds")
    args, kind = board._option(args, "--kind")
    if args[:1] != ["add"] or len(args) != 4:
        raise board.Refused(USAGE)
    phase, level, missing = _phase(args[1]), args[2], " ".join(args[3].split())
    if level not in LEVELS:
        raise board.Refused("gap add: the level is one of %s (order: a task with no work orders), not %r"
                            % (", ".join(LEVELS), level))
    kind = kind or "other"
    if kind not in KINDS:
        raise board.Refused("gap add: --kind is one of %s (method/gap-hunt.md), not %r" % (", ".join(KINDS), kind))
    if not missing:
        raise board.Refused("gap add: say what is missing")
    return board.add(vault, "gaps", lambda rec: {
        "id": board._next(rec, "gaps", *_of(rec, board._names(holds), phase)), "phase": phase, "level": level, "kind": kind,
        "missing": missing, "holds": board._names(holds), "opened": now, "closed": None}, who, now)["id"]


def _of(rec, holds, phase):
    """The task a gap's name says it is of, where it holds that one alone, and its phase."""
    return holds[0] if len(holds) == 1 and holds[0] in rec.tasks else None, phase


def _settle(vault, gid, who, now, what, apply):
    with board.locked(vault):
        rec = board.load(vault)
        gid = rec.known().now(gid)
        if gid not in rec.gaps:
            raise board.Refused("%s: %s is no gap of the board" % (what, gid))
        if rec.gaps[gid].get("closed"):
            raise board.Refused("%s: %s closed already (by %s)" % (what, gid, rec.gaps[gid].get("closed_by") or "-"))
        g = apply(dict(rec.gaps[gid]))
        board._save(vault, rec, "gaps", g, who, now, what, {k: g[k] for k in g if k not in rec.gaps[gid]
                                                           or g[k] != rec.gaps[gid][k]})
    return gid


# ---------------------------------------------------------------- the view

def _n(nid):
    """A gap's or an order's number, for order."""
    return naming.number_in("gaps", nid) or naming.number_in("orders", nid) or 10 ** 9


def _added(log):
    """{id: when it was added}, from the record's log."""
    out = {}
    for e in log or ():
        if e.get("what") in ("add", "add order") and e.get("id") not in out:
            out[e["id"]] = e.get("t")
    return out


def holder(g, added=None):
    """-> (who has the gap, since when): the owner from its escalation, the vault again from his answer; the planner (a
    work-order gap) or the vault from its filing."""
    if g.get("answered"):
        return "vault", g["answered"]
    if g.get("escalated"):
        return "owner", g["escalated"]
    since = g.get("opened") if g.get("opened") is not None else (added or {}).get(g["id"])
    return ("planner" if g.get("level") == "order" else "vault"), since


def gap_rows(rec, log=None, closed=False):
    added = _added(log)
    out = []
    for gid, g in rec.gaps.items():
        if bool(g.get("closed")) != closed:
            continue
        who, since = holder(g, added)
        out.append({"gap": gid, "rule": None, "level": g.get("level"), "phase": g.get("phase"),
                    "kind": g.get("kind") or "other", "missing": g.get("missing"), "holds": list(g.get("holds") or []),
                    "who": who, "since": since, "closed": g.get("closed"), "closed_by": g.get("closed_by"),
                    "why": g.get("escalated_why"), "answer": g.get("answer")})
    return out


def _phase_of_task(rec, task):
    import closing                              # v22.3 (K7): a carried task is its receiving goal's
    goal = rec.goals.get(closing.of(rec).homes.get(task["id"]) or "")
    return str((goal or {}).get("front", {}).get("phase") or "") or None


def _done(rec, tid):
    return rec.tasks[tid]["front"].get("state") == "done" or board.task_state(rec, tid) == "done"


def _met(requirement):
    """v19.3 (K4): a requirement already true in the code (`met:: <where>` under it, `factory board met`) gets no
    order, so no order covering it is no gap; nor does one the spec dropped before it had a test (v2.0.0, K4)."""
    return any(l.strip().startswith("met::") for l in requirement.get("lines") or []) or board.specreqs.settled(requirement)


def coverage_rows(rec, log=None):
    """The kit check's rows: computed, never stored. Each the planner's, at work-order level."""
    added = _added(log)
    out = []

    def row(rule, task, missing, since):
        out.append({"gap": "kit", "rule": rule, "level": "order", "phase": _phase_of_task(rec, rec.tasks[task]),
                    "kind": "coverage", "missing": missing, "holds": [task], "who": "planner", "since": since,
                    "closed": None, "closed_by": None})

    import closing
    st = closing.of(rec)                       # v22.3 (K1): a goal's requirement no must-finish task proves
    for n in sorted((n for n, p in st.phases.items() if not p.get("closed") and (
            n in st.on or any(closing.listed(rec.tasks[t]) for t in st.tasks(n)))), key=naming.phase_key):
        out.extend({"gap": "kit", "rule": "no must-finish", "level": "goal", "phase": n, "kind": "coverage",
                    "missing": "%s: no must-finish task proves it" % r, "holds": [gid], "who": "planner", "since": None,
                    "closed": None, "closed_by": None} for gid, r in st.uncovered(n))
    for tid in sorted(rec.tasks, key=naming.sort_key):
        if board.aside(rec, tid):               # v22.3 (K4): set aside: no order is asked for it
            continue
        orders = sorted((o for o in board.task_orders(rec, tid) if o.get("kind") in WORK), key=lambda o: _n(o["id"]))
        front = rec.tasks[tid]["front"]
        if (not board.task_orders(rec, tid) and front.get("released") and front.get("state") in ("open", "claimed")
                and not _done(rec, tid)):     # the first-day faults brief (K4): released from held with no order
            row("no orders", tid, "%s: released from held with no order: close it, or write its order" % tid,
                None)
        if not orders or _done(rec, tid):
            continue
        covered = {c for o in orders for c in board.written_for(rec.tasks[tid], o)}
        tested = {r for o in orders for src in ((o.get("report") or {}).get("tests"), (o.get("frozen") or {}).get("tests"))
                  for r, t in (src or {}).items() if str(t or "").strip()}
        retired = {r["id"] for r in board.requirements(rec.tasks[tid]) if any(       # v2.0.0 (K4): the spec dropped it, and its tests go
            l.strip().startswith("removed::") for l in r.get("lines") or [])}
        first = min((added.get(o["id"]) for o in orders if added.get(o["id"]) is not None), default=None)
        for r in board.requirements(rec.tasks[tid]):
            if r["id"] not in covered and not _met(r):
                row("uncovered", tid, "%s: no order covers it" % r["id"], first)
        for rid, why in sorted(board.owed_why(rec, tid).items()):          # v2.0.0 (K4)
            if rid not in covered:
                continue
            row("uncovered", tid, "%s: %s" % (rid, why), first)
        for o in orders:
            if not o.get("covers"):
                row("covers nothing", tid, "%s covers no requirement" % o["id"], added.get(o["id"]))
        for o in orders:
            if o.get("report"):
                for r in o.get("covers") or []:
                    if r not in tested and r not in retired:
                        row("untested", tid, "%s: reported done by %s with no test" % (r, o["id"]), o["report"].get("at"))
    return out


def view(rec, log=None, phase=None, closed=False):
    """The unplanned board's rows, in phase, then level, then gap order; closed: the closed gaps instead (each with
    how it closed), and no kit rows."""
    rows = gap_rows(rec, log, closed) + ([] if closed else coverage_rows(rec, log))
    if phase is not None:
        rows = [r for r in rows if r["phase"] == _phase(phase)]

    def key(r):
        return (bool(r["phase"]), naming.phase_key(r["phase"]), LEVELS.index(r["level"]) if r["level"] in LEVELS else len(LEVELS), _n(r["gap"]),
                RULES.index(r["rule"]) if r["rule"] in RULES else -1, r["missing"])
    return sorted(rows, key=key)


def when(t):
    if t is None:
        return "-"
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def lines(rows):
    out = []
    for r in rows:
        parts = [r["gap"], r["level"] or "-", "phase %s" % (r["phase"] or "-"), r["kind"],
                 "the %s's since %s" % (r["who"], when(r["since"]))]
        if r["holds"]:
            parts.append("holds " + ", ".join(r["holds"]))
        parts.append(r["missing"] or "")
        if r.get("why"):
            parts.append("why: " + r["why"])
        if r.get("answer"):
            parts.append("the owner answered: " + " ".join(r["answer"].split()))
        if r["closed"]:
            parts.append("closed by %s, %s" % (r["closed_by"] or "-", when(r["closed"])))
        out.append(" · ".join(parts))
    return out


# ---------------------------------------------------------------- K9: when a goal opens

def holding(rec, goal):
    """The open gaps at goal or task level that hold the goal: naming it or one of its tasks, or, naming nothing,
    of its phase."""
    g = rec.goals.get(goal)
    phase = str(((g or {}).get("front") or {}).get("phase") or "")
    import closing
    st = closing.of(rec)                       # what a closed phase's punch list left with it holds up only itself
    tasks = {tid for tid, g_ in st.homes.items() if g_ == goal and not st.brought(tid)}
    out = []
    for gid, gap_ in sorted(rec.gaps.items(), key=lambda kv: _n(kv[0])):
        if gap_.get("closed") or gap_.get("level") not in OPENING:
            continue
        holds = set(gap_.get("holds") or [])
        if (holds & ({goal} | tasks)) or (not holds and phase and str(gap_.get("phase")) == phase):
            out.append(gid)
    return out


def held_by(rec, gid):
    """What an open gap holds: what it names, or, naming nothing at goal or task level, each planned goal of its phase."""
    gap_ = rec.gaps[gid]
    named = list(gap_.get("holds") or [])
    if named or gap_.get("closed") or gap_.get("level") not in OPENING:
        return named
    return sorted((g for g, v in rec.goals.items() if v["front"].get("state") == "planned" and gid in holding(rec, g)),
                  key=naming.sort_key)


def why_not(rec, goal):
    """-> what keeps a planned goal from opening, one line each; empty when it opens."""
    g = rec.goals.get(goal)
    if g is None:
        return ["%s is no goal of the board" % goal]
    front = g["front"]
    out = []
    phase = str(front.get("phase") or "")
    p = rec.phases.get(board.phase_id(phase)) if phase else None
    if not phase:
        out.append("it names no phase")
    elif p is None:
        out.append("phase %s is no phase of the board (the owner adds it)" % phase)
    elif not p.get("opened") or p.get("closed"):
        out.append("phase %s is %s" % (phase, "closed" if p.get("closed") else "not signed open"))
    for a in front.get("after") or []:
        try:
            aid = vaultnotes.board_id(a)
        except vaultnotes.Malformed:
            aid = a
        state = ((rec.goals.get(aid) or {}).get("front") or {}).get("state")
        if state != "accomplished":
            out.append("it comes after %s, which is %s" % (aid, state or "no goal of the board"))
    import closing
    if goal not in closing.planned_goals(rec):    # its own: one carried into it is no plan for it
        out.append("it has no tasks")
    for gid in holding(rec, goal):
        out.append("%s (%s: %s) holds it" % (gid, rec.gaps[gid].get("level"), rec.gaps[gid].get("missing")))
    return out


def opens(rec, goal):
    return not why_not(rec, goal)


def held_tasks(rec):
    """The tasks an open task-level gap names: none of them opens while it is open, in an open goal too."""
    return {t for g in rec.gaps.values() if not g.get("closed") and g.get("level") == "task"
            for t in g.get("holds") or [] if t in rec.tasks}


def opening_refused(rec, nid, state):
    """Why a hand-set opening is refused (the vault's `set`, through board.ready_gate): a goal to working that K9 would
    not open, or a task from planned to open that a task gap holds, or whose goal is not open. None when it may."""
    kind, item = rec.find(nid)
    if kind == "goals" and state == "working" and item["front"].get("state") != "working":
        why = why_not(rec, nid)
        if why:
            return ("%s does not open: %s. The kit opens it at the floor pass once nothing holds it "
                    "(`factory board unplanned`)" % (nid, "; ".join(why)))
    elif kind == "tasks" and state == "open" and item["front"].get("state") in (None, "planned"):
        import closing
        goal = closing.of(rec).homes.get(nid)
        if nid in held_tasks(rec):
            return "%s does not open: an open task gap holds it (`factory board unplanned`)" % nid
        gstate = ((rec.goals.get(goal or "") or {}).get("front") or {}).get("state")
        if gstate not in ("working", "ready for review") and not closing.of(rec).working(nid) and not opens(rec, goal):
            return "%s does not open: its goal %s is %s and does not open: %s" % (
                nid, goal, gstate or "no goal of the board", "; ".join(why_not(rec, goal)))
    return None
