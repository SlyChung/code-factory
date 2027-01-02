#!/usr/bin/env python3
"""closing.py -- v22.3: substantial completion. A phase closes once its goals are met; what is left rolls into the next.
Standard library only. The rules agents follow are method/closing-a-phase.md's.

Two lists (K1). Every task of a phase is on one: `must` (a goal's requirement cannot be proven without it, and it names
which) or `punch` (everything else). The planner sets them, the owner approves them by signing the phase open, or by
`factory board lists <phase> approve` for one open already. Until then a phase has no lists: every task of it counts as
must-finish and nothing here changes what the kit does (`Standing.on` is empty). What a must-finish task waits on is
must-finish too, worked out here at every read, never stored.

Where it is kept, all of it in the board's record:
  a task   list     {"on": must|punch, "for": [goal requirements], "because": an exception, "by", "at"}
           aside    {"order", "past", "at"}: its order ended without a replacement (K4)
           left     {"how": done elsewhere: merged|dropped|moved, "to", "why", "by", "at"} (K3)
           carried  [{"from", "to", "phase", "at"}]: each time a close rolled it over (K7)
           receiver the goal that takes it at the close
  a phase  lists    {"approved", "by"}; asked: the owner asked the planner to propose them
           limit, limits: the punch list's limit as the watcher last took it from factory.toml, and each change
           listed, days: the open punch list at the last pass, and what moved it each day (K8)
           held     [{"from", "to", "count"}]: the spans in which only the list held the phase (K5)
           check    the phase check (K6): state (settling, open, ended), order, items, budget, spent, left_out
"""
import datetime
import json
import os
import re
import time

import board
import specreqs
import vaultnotes
import names as naming  # noqa: E402

MUST, PUNCH = "must", "punch"
WAYS = ("merged", "dropped", "moved")
CARRIES = 2                                  # K7: carried this many times, a task is done or dropped before the next close
# K6: the areas of the security part, each an item of its own
SECURITY = (("sign-in", "who can sign in, and what is reachable without it"),
            ("keys", "keys and tokens: where each is kept, who can read it, what it opens"),
            ("reach", "what each part can reach: files, ports, other services, and whether it needs to"),
            ("secrets", "secrets and personal data in git, its history included, and in logs"),
            ("libraries", "outside libraries: known faults, and any that nothing uses"))
PARTS = ("goals", "security", "joins")       # goals and security first, then the joins
HOWS = ("running", "system tests", "read")
WEIGHTS = ("blocks", "punch", "dropped")
MODEL_STRENGTH = ("haiku", "sonnet", "opus", "fable")      # weakest first
# a finding never quotes a secret or a personal value: the shapes a program can tell; the rest is the page's rule
SECRET_RE = re.compile(r"-----BEGIN|\bAKIA[0-9A-Z]{12,}|\bgh[pousr]_[A-Za-z0-9]{16,}|\bsk-[A-Za-z0-9_-]{16,}|\bxox[abprs]-\S{8,}"
                       r"|(?i:(?:password|passwd|passphrase|secret|token|(?:api|access|private)[_-]?key)(?:[_-][\w-]*)?[\"'`]?\s*[=:]\s*\S{6,})"
                       r"|://[^\s/:@]*:[^\s/@]+@"
                       # a cloud's secret key, 40 characters, slashes and all; and base64 that says so by its end
                       r"|(?<![\w/+.-])(?=\S*[0-9])(?=\S*[A-Z])(?=\S*[a-z])[A-Za-z0-9/+]{40}(?![\w/+=.:-])|[A-Za-z0-9/+]{22,}={1,2}(?!\w)"
                       r"|\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b|\beyJ[A-Za-z0-9_-]{16,}")
# ... and a long word of mixed letters and digits, unless it is part of a file's path
LONG_RE = re.compile(r"\b(?=[A-Za-z0-9+/_-]*[0-9])(?=[A-Za-z0-9+/_-]*[A-Z])(?=[A-Za-z0-9+/_-]*[a-z])[A-Za-z0-9+_-]{32,}\b")
PATH_RE = re.compile(r"^\W*[\w./+-]*\.[a-z]{1,5}(?![\w/])(?:::[A-Za-z_]\w*)*")      # a file, and a test named in it; not what follows
ADDRESS_RE = re.compile(r"://|^\W*[\w-]+(?:\.[\w-]+)+/")
FINDING_FORM = """{"item": "<the item>", "how": %(hows)s, "said": "<what you did and saw, in a sentence or two>",
 "rows": [{"requirement": "<goal requirement>", "holds": true or false}]; a goal's item only, one for each,
 "findings": [{"weight": "blocks", "punch" or "dropped", "repository": "<name>", "where": "<path:line>", "what": "<the fault>",
               "breaks": "<goal requirement>" or "because": one of %(because)s; for "blocks", one of the two,
               "why": "<why it is dropped>"; for "dropped"}]}"""


def reads_as_secret(text):
    return bool(SECRET_RE.search(text) or any(LONG_RE.search(w if ADDRESS_RE.search(w) else PATH_RE.sub("", w)) for w in text.split()))


def exceptions():
    """The four that put a task on the must-finish list with no requirement to name (K1), the inspection's own (v22.2)."""
    import inspections
    return inspections.EXCEPTIONS


# ---------------------------------------------------------------- the lists, worked out from the record

def homes(rec, on=()):
    """{task: the goal it is worked under now}: its own, or the goal that received it last (`carried forward::`), by the
    rules of vaultnotes.carried_ways. One built and listed before a line written by hand sent on what is left of it, like
    the owner's run, `stays` where it was built. on: see ways."""
    out = {}
    for tid, way in ways(rec, on).items():
        stays = rec.tasks[tid].get("stays")
        out[tid] = stays if stays in rec.goals else way[-1]
    return out


def ways(rec, on=()):
    """{task: [its own goal, then each that received it, in order]}, by the goals' `carried forward::` lines. A goal of
    a phase with no lists gives a task on only once it is accomplished or the phase is closed: until then the task is worked
    there, as a line may carry one requirement of it (v21.11, K2). With lists it is given on at once: only a close, or the
    owner, writes such a line (board._homed). on: phases read as if they had lists."""
    over = over_or_listed(rec) | set(on)
    state = {gid: "accomplished" if str((g.get("front") or {}).get("phase") or "") in over else (g.get("front") or {}).get("state")
             for gid, g in rec.goals.items()}
    goals, out = {}, {tid: [board._goal_of(t)] for tid, t in rec.tasks.items()}
    for gid, g in rec.goals.items():
        text = [l for l in board.body_lines(g) if "carried forward::" in l]
        try:
            after = [vaultnotes.board_id(a) for a in (g.get("front") or {}).get("after") or []]
        except vaultnotes.Malformed:
            after = []
        goals[gid] = {"after": after, "carried": vaultnotes.parse_carried(text)[0]}
    for task, way in vaultnotes.carried_ways(goals, {t: w[0] for t, w in out.items() if w[0]}, state).items():
        out[task] += way
    return out


def over_or_listed(rec):
    """The phases whose goals give a task on whether or not they are accomplished (ways)."""
    return {str(p.get("number")) for p in rec.phases.values() if p.get("closed") or p.get("lists")}


def from_a_close(item):
    """Whether a closed phase's punch list left it, or it is a fault found on what one left; not one only sent on by hand."""
    return bool(item.get("carried") or item.get("brought") and item.get("list"))


def listed(item):
    """Whether somebody put a task on a list of its phase; what an earlier close brought along came with its own, until it is
    listed again there."""
    on = item.get("list") or {}
    if not on or not (item.get("carried") or item.get("brought")):
        return bool(on)
    came = max([c.get("at") or 0 for c in item.get("carried") or []] or [0])          # one brought was listed by the kit
    return on.get("by") != "kit" and (on.get("at") or 0) > came


def planned_goals(rec):
    """The goals with a task of their own: one carried into a goal, or found on work that was, is no plan for it, until the
    planner lists it there, on either list."""
    at = of(rec).homes                            # v2.0.0 (part 6, K4): nor is one that takes up what an older factory left
    return {board._goal_of(t) for t in rec.tasks.values() if not t.get("brought") and t.get("sorted") is not True} | {at[tid] for tid, t in rec.tasks.items() if listed(t) and t.get("sorted") is not True}


def is_live(p):
    return bool(p.get("opened")) and not p.get("closed")


class Standing:
    """What the lists say of one reading of the record: which phases have them, which tasks must finish, and what holds
    each phase. Everything here is worked out; nothing is written."""

    def __init__(self, rec):
        self.rec = rec
        self.homes = homes(rec)
        self.phases = {str(p.get("number")): p for p in rec.phases.values()}
        self.on = {n for n, p in self.phases.items() if p.get("lists")}
        self._done, self._waited = {}, None
        self.must = self._must() if self.on or any(t.get("list") for t in rec.tasks.values()) else set()
        self.held = {n for n in self.on if is_live(self.phases[n]) and self._held(n)}

    def phase(self, task):
        goal = self.rec.goals.get(self.homes.get(task) or "") or {}
        return str((goal.get("front") or {}).get("phase") or "")

    def tasks(self, number):
        return sorted((t for t in self.rec.tasks if self.phase(t) == number), key=naming.sort_key)

    def done(self, task):
        if task not in self._done:
            t = self.rec.tasks.get(task) or {}
            self._done[task] = (board.task_state(self.rec, task) or (t.get("front") or {}).get("state")) == "done"
        return self._done[task]

    def _waits(self):
        """{task: the tasks it waits on}: its `waits_for`, and the tasks whose orders its own come after or are held on."""
        out = {}
        for tid, t in self.rec.tasks.items():
            got = out.setdefault(tid, set())
            for w in (t.get("front") or {}).get("waits_for") or []:
                try:
                    got.add(vaultnotes.board_id(w))
                except vaultnotes.Malformed:
                    continue
        for o in self.rec.orders.values():
            if o.get("task") not in self.rec.tasks or o.get("status") == "withdrawn":
                continue
            todo, seen = list(board._waits(o)), set()
            while todo:
                kind, nid = todo.pop()
                on = self.rec.orders.get(board._stands_for(self.rec, nid)) or {} if kind == "order" else {}
                if on.get("kind") == "version" and on.get("status") not in ("done", "withdrawn") and on["id"] not in seen:
                    seen.add(on["id"])                   # of no task: what it waits on in turn
                    todo += board._waits(on)
                if on.get("task") and on["task"] != o["task"] and on.get("status") != "withdrawn" and (
                        on.get("status") != "done" or self.done(on["task"])):        # one done holds up nothing its task has left
                    out[o["task"]].add(on["task"])
        return out

    def _must(self, approved=None):
        """Every task on the must-finish list, those the kit adds included: whatever one of them waits on, in its own
        phase, and in any phase for one of a phase that is open (work under way counts before work planned). approved: a phase
        read as if the lists proposed for it were."""
        phase = {t: self.phase(t) for t in self.rec.tasks}
        live = {n for n, p in self.phases.items() if is_live(p)}
        seeds = {t for t, item in self.rec.tasks.items() if (item.get("list") or {}).get("on") == MUST}
        seeds |= {t for t in self.rec.tasks if phase[t] in live and phase[t] not in self.on and phase[t] != approved
                  or phase[t] == approved and self.done(t) and not self.rec.tasks[t].get("list")}
        return self._pulled(seeds, phase, live)

    def unlisted(self, number):
        """The phase's tasks not done that nobody has put on a list, those that a task put on must-finish waits on aside."""
        phase = {t: self.phase(t) for t in self.rec.tasks}
        said = {t for t in self.tasks(number) if (self.rec.tasks[t].get("list") or {}).get("on") == MUST}
        got = self._pulled(said, phase, set())
        return [t for t in self.tasks(number) if not self.done(t) and not self.rec.tasks[t].get("list") and t not in got]

    def _pulled(self, seeds, phase, live):
        """seeds, and what they wait on, as _must says."""
        waits = self._waits()
        out, todo = set(seeds), list(seeds)
        while todo:                       # one that is done waits on nothing more: it adds only what is done too
            t = todo.pop()
            for w in waits.get(t, ()):
                if w in self.rec.tasks and w not in out and not self.rec.tasks[w].get("left") and (phase[w] == phase[t] or phase[t] in live) and (
                        self.done(w) or not self.done(t)):
                    out.add(w)
                    todo.append(w)
        return out

    def added_by_kit(self, task):
        """Whether it must finish only because a must-finish task waits on it."""
        return task in self.must and ((self.rec.tasks[task].get("list") or {}).get("on")) != MUST

    def kind(self, task):
        """`must`, `punch`, or None for a task whose phase has no lists (it counts as must-finish)."""
        if task not in self.rec.tasks or self.phase(task) not in self.on:
            return None
        return MUST if task in self.must else PUNCH

    def goal_work(self, task):
        """Whether a task's orders count as goal work now: everything but the punch list of a phase its goals still hold, and
        what a closed phase left for one the owner has not opened."""
        return not self.left_over(task) and (self.kind(task) != PUNCH or self.phase(task) in self.held)

    def brought(self, task):
        """Whether this task came from another goal, left by a closed phase's punch list, found on what was, or by a line written
        by hand, and the lists here have not made it must-finish."""
        t = self.rec.tasks.get(task)
        return bool(t) and bool(t.get("carried") or t.get("brought") or self.homes.get(task) != board._goal_of(t)) and (t.get("list") or {}).get("on", PUNCH) == PUNCH and (
            self.phase(task) not in self.on or task not in self.must)

    def left_over(self, task):
        """Whether it is one a close brought to a phase that is not open yet."""
        t = self.rec.tasks.get(task) or {}
        return bool(t.get("carried") or t.get("brought")) and self.brought(task) and task not in self.must and not is_live(self.phases.get(self.phase(task)) or {})

    def working(self, task):
        """Whether its goal takes work on: it is working; or its goal is met (ready for review or signed off) and its phase,
        with lists, is still open: what is on the punch list, and what the phase check found must be done."""
        n = self.phase(task)
        state = ((self.rec.goals.get(self.homes.get(task) or "") or {}).get("front") or {}).get("state")
        return state == "working" or (state in ("ready for review", "accomplished") and self.kind(task) is not None
                                      and is_live(self.phases[n]))

    def punch(self, number):
        """The open tasks on a phase's punch list."""
        return [t for t in self.tasks(number) if self.kind(t) == PUNCH and not self.done(t)]

    def unfinished(self, number):
        return [t for t in self.tasks(number) if self.kind(t) == MUST and not self.done(t)]

    def uncovered(self, number):
        """[(goal, requirement)]: a goal's requirement with no must-finish task that names it; one the code meets already
        (`met::`) needs none."""
        named = {r for tid, t in self.rec.tasks.items() if (t.get("list") or {}).get("on") == MUST and self.phase(tid) == number and not t.get("left")
                 for r in t["list"].get("for") or []}
        out = []
        for gid in sorted(self.rec.goals, key=naming.sort_key):
            g = self.rec.goals[gid]
            if str((g.get("front") or {}).get("phase") or "") != number:
                continue
            out += [(gid, r["id"]) for r in board.requirements(g) if r["id"] not in named
                    and not any(l.strip().startswith("met::") for l in r.get("lines") or [])]
        return out

    def met(self, number):
        """Whether the phase's goals are met: every must-finish task confirmed, and every requirement has one or is met by the
        code already."""
        return bool(self.tasks(number)) and not self.unfinished(number) and not self.uncovered(number)

    def goal_met(self, goal):
        """Whether an open goal's work is done: with lists, every must-finish task of it, and every one that proves a
        requirement of it, confirmed, and no requirement without one; with none, or nothing to go by, all its tasks."""
        mine = [t for t in self.rec.tasks if self.homes[t] == goal]
        n = str((self.rec.goals[goal].get("front") or {}).get("phase") or "")
        reqs = {r["id"] for r in board.requirements(self.rec.goals[goal])}
        must = [t for t in self.must if self.kind(t) == MUST and (
            self.homes[t] == goal or reqs & set((self.rec.tasks[t].get("list") or {}).get("for") or []))]
        if n in self.on and (must or reqs):
            return all(self.done(t) for t in must) and goal not in {g for g, _ in self.uncovered(n)}
        own = [t for t, x in self.rec.tasks.items() if board._goal_of(x) == goal]       # all of it carried on; with no lists,
        gave = own and (n in self.on or all(self.done(t) for t in own))                 # built first, as v22.2 counted it
        return bool(mine or gave) and all(self.done(t) for t in mine)

    def limit(self, number):
        return self.phases[number].get("limit", 10)

    def _held(self, n, limit=None):
        """Whether its punch list alone holds a phase; while its check runs, the check does."""
        return self.met(n) and len(self.punch(n)) > (self.limit(n) if limit is None else limit) and (
            self.phases[n].get("check") or {}).get("state") not in ("settling", "open")

    def still(self, task, order=None):
        """K6: whether this task's orders wait for its phase's check: a punch-list one's, from when the kit makes ready to
        write the check until it has ended, so the code it reads holds still. order: one picked before goes on while the kit
        makes ready, and so does one that such an order waits on: the check waits for them."""
        n = self.phase(task)
        if order and (self.phases.get(n, {}).get("check") or {}).get("state") == "settling" and (
                order.get("picked_at") or order["id"] in self._waited_on()):
            return False
        return self.kind(task) == PUNCH and n in self.on and is_live(self.phases[n]) and (
            (self.phases[n].get("check") or {}).get("state") in ("settling", "open"))


    def _waited_on(self):
        """The orders that one under way waits on, and those they wait on in turn."""
        if self._waited is None:
            self._waited, more = set(), [o for o in self.rec.orders.values() if under_way(self.rec, o)]
            while more:
                new = {board._stands_for(self.rec, i) for kind, i in board._waits(more.pop()) if kind == "order"} - self._waited
                self._waited |= new
                more += [self.rec.orders[i] for i in new if i in self.rec.orders]
        return self._waited


def of(rec):
    """The Standing of a record, kept on it for the read it was built for (a copy with an order picked, places._with_picked,
    keeps it too: a pick moves no task between the lists)."""
    got = getattr(rec, "_standing", None)
    if got is None:
        got = rec._standing = Standing(rec)
    return got


def tier(rec, o):
    """0 for goal work and for every order the lists say nothing of; 1 for a punch-list order while the goals come first."""
    return 0 if not o.get("task") or of(rec).goal_work(o["task"]) else 1


# ---------------------------------------------------------------- goal work first (K2)

def over_line(config, rec, now=None):
    """Whether the week's usage is at the pace line itself, without its lead: punch-list work stops there. Read once for a
    reading of the record. A pace that cannot be read holds nothing: the gate decides, as for goal work."""
    now = time.time() if now is None else now
    kept = getattr(rec, "_over_line", None)
    if kept is not None and kept[0] == now:
        return kept[1]
    try:
        import copy
        import fleetwatch
        bare = copy.copy(config)
        bare.gate = dict(config.gate, pace_lead=0)
        got = fleetwatch.pace_now(bare, now)
        held = got["holding"] or got.get("line") is not None and got.get("used") is not None and got["line"] > 0 \
            and got["used"] >= got["line"]
    except Exception:
        held = False
    try:
        rec._over_line = (now, held)
    except AttributeError:
        pass
    return held


def report_key(config, rec, o, now=None):
    """The order the inspector takes reports in: goal work first, the longest waiting first; a punch-list report that has
    waited past board.verdict_wait_minutes counts with goal work, so it cannot hold its repository for ever."""
    since = o.get("since") or 0
    if config is None:
        return tier(rec, o), since
    import halt
    waited = halt.elapsed(config, since, time.time() if now is None else now)
    return (tier(rec, o) if waited <= 60 * config.board.get("verdict_wait_minutes", 30) else 0, since)


def waits(config, rec, o, now=None):
    """Why nobody may pick this open order now, or None: its space takes none; on the punch list, its phase is being checked, the vault is being asked
    whether its task may be dropped, or the week is at its line
    (one picked before, back on its list, goes on)."""
    st = of(rec)
    if not o.get("task") or o.get("status") != "open":
        return None
    import places
    import spaces                                   # v2.0.0 (part 2, K1): its space gone, or another's now. The vault's order for a
    held = places.is_work(o) and spaces.holds(      # built task, a verdict or an answer is no work in it
        config, (rec.tasks.get(o["task"]) or {}).get("front"), naming.owner(o["task"]), o["id"])
    if held:
        return held
    import versions                                 # ... (K2): its agent's session still on the versions before the last change
    held = versions.holds(config, rec, o.get("agent"), o)
    if held:
        return held
    asked = drop_asked(rec, o["task"])
    if asked and not o.get("picked_at"):
        return "%s waits: the vault is being asked whether %s may be dropped (%s)" % (o["id"], o["task"], asked)
    if not st.on:
        return None
    if st.still(o["task"], o):
        return "%s is on the punch list of phase %s, which is being checked: it waits for the check to end" % (
            o["id"], st.phase(o["task"]))
    if tier(rec, o) and not o.get("picked_at") and over_line(config, rec, now):
        return ("%s is on the punch list, and the week's usage is at its line: punch-list work waits, must-finish work goes "
                "on up to gate.pace_lead past it" % o["id"])
    return None


def refusal(config, rec, stem, o, now=None):
    """Why a room's pick of o waits: (waits), or a must-finish order of its own is ready."""
    why = waits(config, rec, o, now)
    if why or not tier(rec, o):
        return why
    import places
    first = [x for x in places.pickable(rec, stem) if x["id"] != o["id"] and not tier(rec, x)
             and not waits(config, rec, x, now)]
    if not first:
        return None
    import score
    scores = score.table(config, rec) if score.on(config) else {}
    top = min(first, key=lambda x: places.pick_key(config, rec, scores, x))
    return "%s comes first: it must finish, and %s is on the punch list" % (top["id"], o["id"])


def lent(own, need, want):
    """The places of its own that an agent has nothing for now: anybody's."""
    return max(0, own - max(need, want))


def open_items(rec):
    """The items of the phase checks under way that may start now."""
    st = of(rec)
    return sum(len(next_items(c)) for c in (st.phases[n].get("check") or {} for n in st.on if is_live(st.phases[n])) if c.get("state") == "open")


def unbegun(config, rec, mine, goal_only=False):
    """The reports to rule and the items of a phase check that none of these subagents of the inspection's is at, and that may be begun beside
    theirs (places.to_rule_now, at_once): a place each."""
    import places
    checks = {naming.short(i) for i, o in rec.orders.items() if o.get("kind") == "phase"}
    at, looked = {r.get("order") for r in mine}, sum(1 for r in mine if r.get("type") == "phase-checker" or r.get("order") in checks)
    under, ready = [o for o in places.to_rule(rec) if naming.short(o["id"]) in at], []
    for o in places.to_rule(rec):
        if o not in under and not (goal_only and tier(rec, o)) and places.clash(rec, o, under + ready) is None:
            ready.append(o)
    fit = places.session_cap(config)[0]
    most = min(fit, config.board.get("inspector_rulings") or fit)
    return max(0, min(len(ready), most - len(under))) + max(0, min(open_items(rec), most) - looked)


def demand(config, rec, takes=1.0):
    """K2: the places past the baselines that must-finish work could fill now, or None when no open phase has lists (nothing caps them): for
    each room its goal work ready, one to a repository, beside all it has in hand (a punch-list order in work keeps its place) and the
    subagents refused for want of a place, less its baseline; the reports to rule; and the items of a phase check still to run. Less the places
    of their own that the others have nothing for: they are lent. takes: the places an order holds while its
    subagents run (bin/supply.py)."""
    st = of(rec)
    if not any(is_live(st.phases[n]) for n in st.on) and not any(st.left_over(t) and not st.done(t) for t in rec.tasks):
        return None
    import math
    import places
    import seats
    total, idle = 0, 0
    counted = places.enabled(config)
    wants = places.share(config, rec, 0)["wants"] if counted else {}
    runs, line = (seats.running(config), seats.waiting(config)) if counted else ([], [])

    def refused(stem):
        return seats.refusals(config, rec, stem, runs, line, goal_only=True) if line else {}
    for t in places.rooms(config):
        ready, left = [], [o for o in places.pickable(rec, t) if not tier(rec, o) and not waits(config, rec, o)]
        for o in left:
            if places.clash(rec, o, places.in_work(rec, t) + ready) is None:
                ready.append(places.begun(config, rec, o))
        by = places.held(config, rec, t, runs)[0] if counted else {}      # one of the punch list keeps the places it holds, and asks for none to come
        come = refused(t)                         # for each order, what it was refused or has still to take
        for o in places.in_work(rec, t):
            i = naming.short(o["id"])
            if i in by and not tier(rec, o):
                come[i] = max(come.get(i, 0), takes - by[i])
        need = places.load(config, rec, t) + sum(come.values()) + takes * len(ready)
        own = config.baseline(t) if counted else 1
        total += max(0, need - own)
        idle += lent(own, need, wants.get(t, own))
    eyes = places.inspectors(config)
    if not counted:
        return math.ceil(total) + max(0, open_items(rec) - 1)
    left = unbegun(config, rec, [r for r in runs if r["stem"] in eyes], goal_only=True)       # beside all that runs, helpers too; those refused among them
    need, own = sum(seats.count.load(runs, s) for s in eyes) + max(left, sum(sum(refused(s).values()) for s in eyes)), sum(config.baseline(s) for s in eyes)
    # rounded up once, for the factory: a share of a place in each of ten rooms is not ten places
    return max(0, math.ceil(round(total + max(0, need - own) - idle - lent(own, need, sum(wants[s] for s in eyes)), 6)))


# ---------------------------------------------------------------- setting the lists (K1)

def _phase_of(rec, number):
    pid = board.phase_id(number)
    if pid not in rec.phases:
        raise board.Refused("%s is no phase of the board" % pid)
    return rec.phases[pid]


def _copy(item):
    return json.loads(json.dumps(item))


def _task(rec, tid, verb):
    if tid not in rec.tasks:
        raise board.Refused("%s: %s is no task of the board" % (verb, tid))
    return _copy(rec.tasks[tid])


def _day(now, fmt="%Y-%m-%d"):
    return datetime.datetime.fromtimestamp(now, datetime.timezone.utc).strftime(fmt)


def _said(item, now, words):
    item.setdefault("log", []).append("%s %s" % (_day(now, "%m-%d"), " ".join(words.split())))
    board.ensure_log(item)


def _requirements_in(rec, goal):
    """The requirements of the goals of one goal's phase."""
    phase = board._phase_of_goal(rec, goal)
    return [r for g in rec.goals.values() if str((g.get("front") or {}).get("phase") or "") == phase for r in board.requirements(g)]


def entry(rec, goal, on, needed, because, who, now):
    """A task's place on a list, checked: must-finish names the goal requirements it proves, or one of the exceptions."""
    if on not in (MUST, PUNCH):
        raise board.Refused("list: must or punch, not %r" % on)
    if on == PUNCH:
        if needed or because:
            raise board.Refused("list: a punch-list task names no --for and no --because")
        return {"on": PUNCH, "for": [], "because": None, "by": who, "at": now}
    if not needed and not because:
        raise board.Refused("list: a must-finish task names the goal requirement that cannot be proven without it, --for "
                            "<requirement>, or --because one of: %s" % ", ".join(exceptions()))
    if because and because not in exceptions():
        raise board.Refused("list: --because is one of %s, not %r" % (", ".join(exceptions()), because))
    phase = board._phase_of_goal(rec, goal)
    may = {r["id"] for r in _requirements_in(rec, goal)}
    wrong = [r for r in needed if r not in may]
    if wrong:
        raise board.Refused("list: %s is no requirement of a goal of phase %s (%s)" % (
            wrong[0], phase or "-", ", ".join(sorted(may)) or "its goals have none"))
    return {"on": MUST, "for": list(needed), "because": because or None, "by": who, "at": now}


def put(vault, tid, on, needed, because, who, now):
    """`list <task> must|punch`: the planner's. What the owner approved as must-finish leaves that list only by him."""
    with board.locked(vault):
        rec = board.load(vault)
        st, item = of(rec), _task(rec, tid, "list")
        if item.get("left"):
            raise board.Refused("list: %s is no longer worked: %s" % (tid, left_words(item)))
        if st.done(tid) and not (on == MUST and needed):       # what proves a requirement may have been done before the lists
            raise board.Refused("list: %s is done: it can only be named for what it proves, must --for <requirement>" % tid)
        goal = st.homes.get(tid)
        was = item.get("list") or {}
        if st.done(tid) and not item.get("stays") and (not was or was.get("before")):
            # built before the lists, named for nothing yet, and a line sent on what is left of it
            proved = [g for g in [goal] + ways(rec)[tid][::-1] if set(needed) <= {r["id"] for r in _requirements_in(rec, g)}]
            if proved and proved[0] != goal:
                goal = item["stays"] = proved[0]
        new = entry(rec, goal, on, needed, because, who, now)
        if who != "owner" and st.phase(tid) in st.on and (item.get("list") or {}).get("on") == MUST and on == PUNCH:
            raise board.Refused("list: the owner approved %s as must-finish: only he takes it off that list" % tid)
        item["list"] = new
        _said(item, now, "on the %s list%s" % ("must-finish" if on == MUST else "punch", ": for " + ", ".join(needed) if needed
                                              else ": it " + exceptions()[because][3:] if because else ""))
        board._save_many(vault, rec, [("tasks", item)], who, now, "list", {"on": on, "for": list(needed), "because": because})
    return of(board.load(vault)).kind(tid) or on


def unlisted(rec, number):
    """The phase's tasks not done that are on neither list, those a must-finish task waits on aside."""
    return of(rec).unlisted(number)


def _approve(rec, p, who, now, limit):
    """The phase and the tasks changed when its lists are approved. A task done before them is must-finish: it was."""
    st, n = of(rec), str(p["number"])
    left = st.unlisted(n)
    if left:
        raise board.Refused("phase %s: %d task%s on neither list (%s): the planner puts each on one, `factory board list "
                            "<task> must --for <requirement>` or `punch` (`factory board lists %s propose` asks it to)" % (n, len(left), " is" if len(left) == 1 else "s are",
                                                                            ", ".join(left[:12]), n))
    p.update(lists={"approved": now, "by": who}, limit=limit)
    p.pop("asked", None)
    out, goals, then = [], {}, homes(rec, on=(n,))
    for t in st.tasks(n):
        item, at = _copy(rec.tasks[t]), st.homes[t]
        if then[t] != at and st.done(t):          # an older line sends it on from here: listed here, it is worked here
            item["stays"] = at                    # built: what the line sends on is what is left of it (homes)
        elif then[t] != at:
            _unsaid(goals.setdefault(at, _copy(rec.goals[at])), t)
            _said(goals[at], now, "%s stays: its `carried forward::` line came off when phase %s's lists were approved" % (t, n))
        if st.done(t) and not item.get("list"):
            item["list"] = {"on": MUST, "for": [], "because": None, "by": "kit", "at": now, "before": True}
        if item != rec.tasks[t]:
            out.append(("tasks", item))
    return out + [("goals", g) for _, g in sorted(goals.items())]


def lists(vault, number, what, who, now, limit=10):
    """The owner's `lists <phase> propose|approve`, for a phase open already: propose asks the planner for them (a job on its
    list, and nothing else changes), approve turns them on."""
    if who != "owner":
        raise board.Refused("lists: %s is the owner's" % what)
    with board.locked(vault):
        rec = board.load(vault)
        p = _copy(_phase_of(rec, number))
        if p.get("closed"):
            raise board.Refused("lists: %s is closed" % p["id"])
        if p.get("lists"):
            raise board.Refused("lists: %s's are approved already" % p["id"])
        if what == "propose":
            p["asked"] = now
            board._save_many(vault, rec, [("phases", p)], who, now, "lists propose", {"lists": "asked"})
            return
        if not p.get("opened"):
            raise board.Refused("lists: %s is not open: signing it open approves its lists" % p["id"])
        items = _approve(rec, p, who, now, limit)
        board._save_many(vault, rec, [("phases", p)] + items, who, now, "lists approve", {"lists": "approved"})


def opening(rec, p, who, now, limit):
    """What signing a phase open writes beside it: its lists, approved, when the planner set any; none, and the phase opens
    without lists, as before v22.3. A task carried into it brings its own along, and sets none for the phase."""
    if not any(listed(rec.tasks[t]) for t in of(rec).tasks(str(p["number"]))):
        return []
    return _approve(rec, p, who, now, limit)


def lines(rec, number, config=None, now=None):
    """`factory board lists <phase>`: both lists, and what holds the phase."""
    p = _phase_of(rec, number)
    n, st = str(p["number"]), of(rec)
    on = n in st.on
    out = ["phase %s: %s" % (n, "its lists are approved" if on else "no lists in effect: every task counts as must-finish"
                             + ("; the planner has been asked for them" if p.get("asked") else ""))]
    proposed = not on and (p.get("asked") or any(listed(rec.tasks[t]) for t in st.tasks(n)))
    must = st._must(approved=n) if proposed else st.must
    for t in st.tasks(n):
        item = rec.tasks[t].get("list") or {}
        kind = MUST if t in must else PUNCH if on or item else None
        why = ("for " + ", ".join(item["for"]) if item.get("for") else item.get("because") or "") if item.get("on") == MUST else (
            "a must-finish task waits on it" if kind == MUST and item.get("on") != MUST and (on or proposed and item) else "")
        state = board.task_state(rec, t) or (rec.tasks[t].get("front") or {}).get("state")
        if rec.tasks[t].get("left"):
            state = left_words(rec.tasks[t])
        elif board.aside(rec, t):
            state = "set aside: %s ended without a replacement" % rec.tasks[t]["aside"]["order"]
        out.append("%s · %s · %s%s" % ({MUST: "must finish", PUNCH: "punch list", None: "on neither list"}[kind], t, state,
                                       " · " + why if why else ""))
    if on:
        out.append("punch list: %d open, limit %d" % (len(st.punch(n)), st.limit(n)))
        out += ["left: " + l for l in left_to_close(rec, p, most=len(rec.tasks) + len(st.uncovered(n)))] or [
            "nothing is left: the owner may sign it closed"]
        if p.get("check"):
            out += check_lines(rec, p)
        if config is not None and check_waits(config, rec, p, now):
            out.append("the phase check waits: " + check_waits(config, rec, p, now))
    return out


# ---------------------------------------------------------------- ways off the list (K3)

def left_words(item):
    l = item["left"]
    return "%s%s: %s" % (l["how"], " (%s)" % l["to"] if l.get("to") else "", l["why"])


def _under_way(rec, tid):
    """The first order of a task whose work is begun and not over (under_way)."""
    for o in sorted(rec.orders.values(), key=lambda o: naming.sort_key(o["id"])):
        if o.get("task") == tid and under_way(rec, o):
            return o
    return None


def _gaps(rec, tid):
    """The open gaps that hold a task."""
    return [g for _, g in sorted(rec.gaps.items(), key=naming.first_filed) if not g.get("closed") and tid in (g.get("holds") or [])]


def _gaps_follow(rec, tid, to):
    """A task merged or moved into another takes the open gaps that hold it along: the question is still open. One that holds
    nothing else in its phase is the other's phase's then."""
    st, out = of(rec), []
    for g in _gaps(rec, tid):
        holds = [to if h == tid else h for h in g["holds"] if h == tid or h != to]
        there = {st.phase(h) if h in rec.tasks else str(((rec.goals.get(h) or {}).get("front") or {}).get("phase") or "") for h in holds}
        out.append(("gaps", dict(g, holds=holds, phase=st.phase(to) if there == {st.phase(to)} else g.get("phase"))))
    return out


def _takes_up(rec, tid, item):
    """v2.0.0 (part 6, K4): what a task takes up of an older factory goes with its work to the task that has it now."""
    more = rec.tasks[tid].get("takes_up") or []
    if more:
        item["takes_up"] = list(dict.fromkeys((item.get("takes_up") or []) + more))


def _steps(item):
    """The owner's steps a task waits on, as its note names them."""
    return [w for w in (item.get("front") or {}).get("waits_for") or [] if str(w).strip("[] ").startswith("setup:")]


def _leaves(rec, tid, how, why, who, now, to=None):
    """A punch-list task leaves the list: its item, and its orders nobody holds ended. Refused while an order is under way,
    or while anything still waits on it. -> [(kind, item)], the task first."""
    st, item = of(rec), _task(rec, tid, how)
    verb = {"merged": "merge", "dropped": "drop", "moved": "move"}[how]
    if st.kind(tid) != PUNCH and not (how == "dropped" and st.kind(tid) is None and from_a_close(item) and (item.get("list") or {}).get("on") != MUST):     # asked before the close
        raise board.Refused("%s: %s is %s: only a punch-list task leaves the list" % (
            verb, tid, "must-finish" if st.kind(tid) else "in a phase with no lists"))
    if st.done(tid):
        raise board.Refused("%s: %s is done%s" % (verb, tid, " (%s)" % left_words(item) if item.get("left") else ""))
    if not (why or "").strip():
        raise board.Refused("%s: --why says why" % verb)
    if how == "dropped" and _gaps(rec, tid):
        raise board.Refused("drop: %s holds %s, and nobody has settled it: close it first, `factory board gap close %s --by <what "
                            "settled it>`" % (_gaps(rec, tid)[0]["id"], tid, _gaps(rec, tid)[0]["id"]))
    o = _under_way(rec, tid)
    if o is not None:
        raise board.Refused("%s: %s is %s by %s: %s stays until the order ends" % (verb, o["id"], o["status"], o.get("agent"), tid))
    on = sorted((t for t, w in st._waits().items() if tid in w and t != tid and not st.done(t)), key=naming.sort_key)
    if on:
        raise board.Refused("%s: %s waits on %s: change what it waits for first (`factory board set %s waits_for=[...]`, or a "
                            "replacement of its order)" % (verb, on[0], tid, on[0]))
    item["left"] = {"how": how, "to": to, "why": " ".join(why.split()), "by": who, "at": now}
    item["front"]["state"] = "done"
    _said(item, now, left_words(item))
    if _steps(item):                          # nobody needs them for it now, and a task done waits on no step of the owner's
        item["front"]["waits_for"] = [w for w in item["front"]["waits_for"] if w not in _steps(item)]
    out = [("tasks", item)]
    for x in rec.orders.values():
        if x.get("task") == tid and x.get("status") in ("new", "held", "open", "stuck"):
            x = _copy(x)
            x.update(status="withdrawn", since=now, ended="its task was " + how)
            out.append(("orders", x))
    return out + _versions_after(rec, {x["id"] for kind, x in out if kind == "orders"}, now)


def _versions_after(rec, ended, now):
    """v2.0.0 (part 2, K2): each change of version that comes after an order ended with no replacement would wait for good: it is stuck,
    which is the planner's to ask again or give up, and what waits on it goes on with that. -> [("orders", item)]"""
    out = []
    for i in sorted(rec.orders, key=naming.sort_key):
        x = rec.orders[i]
        on = sorted(ended & {board._stands_for(rec, w) for k, w in board._waits(x) if k == "order"})
        if on and x.get("kind") == "version" and x.get("status") in ("new", "held", "open"):
            x = _copy(x)
            x.update(status="stuck", since=now, stuck="it comes after %s, which ended: ask for it again without that, or give it up" % on[0],
                     stuck_by="version")
            out.append(("orders", x))
    return out


def _reaches(waits, start, end):
    """Whether start waits on end, through whatever is between."""
    seen, todo = set(), [start]
    while todo:
        t = todo.pop()
        if t == end:
            return True
        if t not in seen:
            seen.add(t)
            todo += waits.get(t, ())
    return False


def _built(rec, tid, requirement):
    """The order that built a requirement, once it and every other order covering it are done; its tests alone build nothing."""
    past = next((r.get("past", -1) for r in board.requirements(rec.tasks.get(tid) or {}) if r["id"] == requirement), -1)
    covering = [o for o in board.task_orders(rec, tid) if requirement in (o.get("covers") or []) and board.order_number(o["id"]) > past]
    done = [o["id"] for o in covering if o.get("kind") != "tests"]
    return done[-1] if done and all(o["status"] == "done" for o in covering) else None


def finished(rec, tid, r):
    """Whether a requirement of a task is in the code: an order that ended built it, or it was met already. One the spec dropped
    (v2.0.0, K4) is finished once its tests are retired, which a tests order does alone."""
    if specreqs.is_removed(r):
        covering = [o for o in board.task_orders(rec, tid) if r["id"] in board.coverable(rec, o)]
        return specreqs.settled(r) or bool(specreqs.retiring(rec, tid, r)) and all(o["status"] == "done" for o in covering)
    return bool(_built(rec, tid, r["id"])) or any(re.match(r"^\s*met::", l) for l in r.get("lines") or [])


def not_met(rec, o, failed, extra):
    """The parts a denial writes, extra, with each requirement that a check order said was met and the inspector says is not
    no longer `met::` on its task, with lists or without: it needs an order, a drop asks the vault about it, and a merge
    asks for it."""
    if o.get("kind") != "met":
        return extra
    item = next((x for k, x in extra if k == "tasks" and x["id"] == o["task"]), None)
    if item is None:
        item = _copy(rec.tasks[o["task"]])
        extra = extra + [("tasks", item)]
    for r in board.requirements(item):
        if r["id"] in (failed or o.get("covers") or []):
            specreqs.unmet(r)
    return extra


def part_built(rec, tid):
    """What the order to mark a task's sections built says of one that left before all of it was built, or None."""
    left, reqs = rec.tasks[tid].get("left"), [r["id"] for r in board.requirements(rec.tasks[tid])]
    rest = [r["id"] for r in board.requirements(rec.tasks[tid]) if not finished(rec, tid, r)]
    if not left or not rest:
        return None
    return "only %s of it is built; %s was %s%s: a section that still waits on that stays `planned`" % (
        ", ".join(r for r in reqs if r not in rest), ", ".join(rest), left["how"], " to %s" % left["to"] if left.get("to") else "")


def drop_asked(rec, tid):
    """The question the vault has not answered yet, whether this task may be dropped, or None: nobody works on it until then.
    One that must finish since is dropped by nobody, so it goes on."""
    asked = ((rec.tasks.get(tid) or {}).get("drop") or {}).get("question")
    if not asked or (rec.questions.get(asked) or {}).get("answer") or of(rec).kind(tid) == MUST:
        return None
    return asked


def _asked_to_drop(rec, tid, verb):
    asked = drop_asked(rec, tid)
    if asked:
        raise board.Refused("%s: the vault is being asked whether %s may be dropped (%s): not until it has answered" % (verb, tid, asked))


FOUND_RE = re.compile(r"^Found (?:by|ruling on) .*?, at (\S.*?): (.+)$")


def _said_as_one(item, rid):
    """The requirement of a task nobody gave one yet: what was found and where, whole, for a fault filed as found, else its
    title; one sentence."""
    found = next((m for l in board.body_lines(item) for m in [FOUND_RE.match(l)] if m), None)
    where, what = found.groups() if found else ("", board._title(item) or "What it asks for holds")
    what = re.sub(r"[.?!]+(\s+)(?=[A-Z0-9])", r";\1", board.one_line(what).rstrip(".?! "))
    return {"id": rid, "text": "%s%s (%s)." % ("Fixed: " if found else "", what, ", ".join(x for x in (where, item["id"]) if x)),
            "lines": []}


def _said_by(rec, oid, r):
    """What the spec said of a requirement (r, as its task has it) when that order proved it, for the task it is met on (board.unmeet)."""
    says = specreqs.judged_on(rec.orders[oid]).get(r["id"])
    return {k: r[k] for k in ("says", "said_at") if k in r} if says is None else {"says": says, "said_at": rec.orders[oid].get("said_at") or 0}


def merge(vault, tid, into, why, who, now, ticked=()):
    """Two tasks with one cause become one: `into` carries both tasks' requirements, and its orders cover them. ticked: the
    owner's steps that are done."""
    with board.locked(vault):
        rec = board.load(vault)
        st, target = of(rec), _task(rec, into, "merge")
        if tid == into or st.phase(tid) != st.phase(into) or st.done(into):
            raise board.Refused("merge: --into names another task of phase %s that is not done, not %s" % (st.phase(tid), into))
        _asked_to_drop(rec, into, "merge")
        a, b = ((rec.tasks[t].get("front") or {}).get("component") for t in (tid, into))
        if a != b:
            raise board.Refused("merge: %s is %s's and %s is %s's: one task works in one repository" % (tid, a, into, b))
        builds = (rec.tasks[tid].get("front") or {}).get("builds")
        if builds and target["front"].get("type") == "chore":           # with a section behind it, it is a chore no more
            if b == "vault":
                raise board.Refused("merge: %s builds %s of the spec, and %s is the vault's chore, which builds none" % (
                    tid, ", ".join(builds), into))
            target["front"].update(type="task", tags=["task" if x == "chore" else x for x in target["front"].get("tags") or []])
        out, waits = _leaves(rec, tid, "merged", why, who, now, to=into), st._waits()
        later = sorted((w for w in waits.get(tid, ()) if w in rec.tasks and w != into and w not in waits.get(into, ()) and not st.done(w)),
                       key=naming.sort_key)
        loop = [w for w in later if _reaches(waits, w, into)]
        if loop:
            raise board.Refused("merge: %s waits on %s, which waits on %s: merge them the other way round" % (tid, loop[0], into))
        steps = [w for w in _steps(rec.tasks[tid]) if w not in _steps(target) and str(w).strip("[] ")[len("setup:"):] not in ticked]
        if steps and [o for o in board.task_orders(rec, into) if o["status"] != "withdrawn"]:
            raise board.Refused("merge: %s waits on a step of the owner's (%s), and %s has its orders already: after the step, or merge "
                                "them the other way round" % (tid, ", ".join(map(str, steps)), into))
        bare = [t for t in (tid, into) if b == "vault" and not board.requirements(rec.tasks[t])]
        if bare:                                  # no test proves the vault's, and its check reads form only: the words are its own
            raise board.Refused("merge: %s has no requirement yet, and would be judged by its text no more: first `factory board add "
                                "requirement %s \"<one sentence>\"`" % (bare[0], bare[0]))
        used = [(naming.requirement_of(r["id"]) or (None, 0))[1] for r in board.requirements(target)] + [target.get("last") or 0]
        n, block = max([0] + used), next((b for b in target["body"] if "requirements" in b), None)
        moved = board.requirements(rec.tasks[tid]) or [_said_as_one(rec.tasks[tid], tid)]
        if block is None:
            block = {"requirements": []}
            target["body"] += [{"text": ["", "## Requirements", ""]}, block]
        old = specreqs.listed_old(vault)          # no new requirement takes an old tag's name (v2.0.0, K5)
        if not board.requirements(target):        # its own fault first
            n += 1
            while naming.requirement(into, n) in old:
                n += 1
            block["requirements"].insert(0, _said_as_one(target, naming.requirement(into, n)))
        own = [r["id"] for r in board.requirements(target)]       # what an order that covers none was written for, and is judged by
        orders = [("orders", dict(o, covers=own)) for o in board.task_orders(rec, into) if o["status"] != "withdrawn" and not o.get("covers")]
        listed = {r["id"]: r for r in board.requirements(target)}
        for r in moved:
            tests = specreqs.is_removed(r) and specreqs.to_retire(vault, rec, r["id"], target)          # whichever task they were accepted on
            if specreqs.is_removed(r) and finished(rec, tid, r) and r["id"] not in listed and not tests:          # nothing to bring
                continue
            if r["id"] in listed:                 # v2.0.0 (K4): one of the spec's, on both: it stands once
                had = listed[r["id"]]
                had["lines"] += [l for l in r.get("lines") or [] if l.strip().startswith("run::") and l not in had["lines"]]
                if specreqs.is_removed(r) and (not specreqs.is_removed(had) or tests and specreqs.settled(had)):
                    specreqs.drop(rec, target, had, tests=tests)          # the spec dropped it: its tests are to retire
                by = _built(rec, tid, r["id"])
                if by and not finished(rec, into, had) and not specreqs.is_removed(had):
                    had.update(lines=had["lines"] + ["  met:: built by %s, before the merge" % by], **_said_by(rec, by, r))
                elif not finished(rec, into, had) and not specreqs.is_removed(had):          # what the planner said met there is met here
                    had["lines"] += [l for l in r.get("lines") or [] if l.strip().startswith("met::")]
                    had.update({k: r[k] for k in specreqs.KEPT if k in r and k != "past"})
                continue
            n += not r.get("spec")
            while not r.get("spec") and naming.requirement(into, n) in old:
                n += 1
            at = max([i + 1 for i, x in enumerate(block["requirements"]) if "id" in x] or [0])
            by = _built(rec, tid, r["id"])
            r = dict(_copy(r), id=r["id"] if r.get("spec") else naming.requirement(into, n))
            r.pop("past", None)                   # it counted the other task's orders
            if specreqs.is_removed(r):
                specreqs.drop(rec, target, r, tests=tests)
            if by and not specreqs.is_removed(r):
                r.update(lines=list(r.get("lines") or []) + ["  met:: built by %s, before the merge" % by], **_said_by(rec, by, r))
            block["requirements"].insert(at, r)
            target.setdefault("gained", []).append(r["id"])
        if len(rec.tasks[tid].get("carried") or []) > len(target.get("carried") or []):
            had = {c.get("phase"): c.get("requirements") or 0 for c in target.get("carried") or []}         # merging starts no count again
            target["carried"] = [dict(c, requirements=had.pop(c.get("phase"), 0)) for c in rec.tasks[tid]["carried"]]
        target["last"] = n
        board.stands(rec, target, "merge")
        front = target["front"]
        for key in ("builds", "tables", "replaces"):          # what of the spec it was to build, and the tests it may replace
            more = [x for x in (rec.tasks[tid].get("front") or {}).get(key) or [] if x not in (front.get(key) or [])]
            if more:
                front[key] = list(front.get(key) or []) + more
        front["waits_for"] = list(front.get("waits_for") or []) + ["[[%s]]" % w for w in later] + steps
        _takes_up(rec, tid, target)
        if steps and front.get("state") == "open":
            front["state"] = "planned"                 # until the step is ticked, as any task that waits on one
        _said(target, now, "%s merged into it: %s" % (tid, why))
        board._save_many(vault, rec, out + [("tasks", target)] + orders + _gaps_follow(rec, tid, into), who, now, "merge", {"into": into})


def _spec_requirements(rec, tid):
    """The spec's requirements a task still answers for, those built or met aside: its own, and those of each task moved to it, or to one merged into it."""
    own = [r["id"] for r in board.requirements(rec.tasks[tid]) if r.get("spec") and not finished(rec, tid, r)]
    came = {t: x["left"]["how"] for t, x in sorted(rec.tasks.items(), key=naming.first_filed) if (x.get("left") or {}).get("to") == tid}
    out = own + [r for t in came for r in _spec_requirements(rec, t) if came[t] == "moved" or r not in {
        q["id"] for q in board.requirements(rec.tasks[t])}]          # a merged one's own are copied to the task already
    return list(dict.fromkeys(out))


def drop(vault, tid, why, who, now, keeper=None):
    """A punch-list task nobody will build. One that holds a requirement of the spec is dropped once the vault agrees: the
    spec would say something nobody builds. -> the question put to the vault, or None when it is dropped."""
    with board.locked(vault):
        rec = board.load(vault)
        out = _leaves(rec, tid, "dropped", why, who, now)
        held = _spec_requirements(rec, tid)
        if not held:
            board._save_many(vault, rec, out, who, now, "drop", {"why": "given"})
            return None
        asked = rec.tasks[tid].get("drop") or {}
        if asked and not (rec.questions.get(asked["question"]) or {}).get("answer"):
            raise board.Refused("drop: %s waits for the vault's word (%s)" % (tid, asked["question"]))
        if not keeper:
            raise board.Refused("drop: %s holds %s of the spec, and the factory has no vault to agree" % (tid, ", ".join(held)))
        qid = board._next(rec, "questions", tid)
        item = _copy(rec.tasks[tid])
        item["drop"] = {"question": qid, "holds": held, "why": " ".join(why.split()), "by": who, "at": now}
        q = {"id": qid, "asked": "May %s be dropped? It holds %s of the spec, which would then say something nobody builds. "
             "Why: %s. `factory board agree %s` drops it; an answer saying no keeps it." % (
                 tid, ", ".join(held), " ".join(why.split()), tid), "by": who, "to": keeper, "answer": None, "orders": [],
             "at": now, "default": None, "where": None}
        board._save_many(vault, rec, [("tasks", item), ("questions", q)], who, now, "drop asked", {"question": qid})
        return qid


def agree(vault, tid, who, now):
    """The vault agrees to a drop it was asked about: the task is dropped, for the reason the planner gave."""
    with board.locked(vault):
        rec = board.load(vault)
        asked = _task(rec, tid, "agree").get("drop") or {}
        q = rec.questions.get(asked.get("question") or "") or {}
        if not q or q.get("answer"):
            raise board.Refused("agree: nobody waits for the vault's word on dropping %s" % tid)
        more = sorted(set(_spec_requirements(rec, tid)) - set(asked["holds"]))
        if more:
            raise board.Refused("agree: %s holds %s too since it was asked: answer %s, and the planner asks again" % (
                tid, ", ".join(more), asked["question"]))
        out = _leaves(rec, tid, "dropped", asked["why"], asked["by"], now)
        out[0][1]["left"]["agreed"] = who
        q = dict(q, answer="agreed: it is dropped", answered_by=who, answered_at=now)
        board._save_many(vault, rec, out + [("questions", q)], who, now, "drop", {"agreed": who})


def move(vault, tid, to, why, who, now):
    """A punch-list task that a later phase's task covers already: refused with no such task there."""
    with board.locked(vault):
        rec = board.load(vault)
        st = of(rec)
        if to not in rec.tasks:
            raise board.Refused("move: --to names the later phase's task that covers it; %s is no task of the board" % (to or "none"))
        here, there = st.phases.get(st.phase(tid)) or {}, st.phases.get(st.phase(to)) or {}
        if not there or there.get("closed") or naming.phase_key(there["number"]) <= naming.phase_key(here.get("number") or 0):
            raise board.Refused("move: %s is in phase %s, not a later one that is still to close" % (to, st.phase(to) or "none"))
        if st.done(to):
            raise board.Refused("move: %s is done" % to)
        if len((rec.tasks.get(tid) or {}).get("carried") or []) >= CARRIES:
            raise board.Refused("move: %s was carried %d times already: it is done or dropped, not put off again" % (tid, CARRIES))
        _asked_to_drop(rec, to, "move")
        out = _leaves(rec, tid, "moved", why, who, now, to=to)
        if rec.tasks[tid].get("takes_up"):
            there = _copy(rec.tasks[to])
            _takes_up(rec, tid, there)
            out.append(("tasks", there))
        board._save_many(vault, rec, out + _gaps_follow(rec, tid, to), who, now, "move", {"to": to})


# ---------------------------------------------------------------- orders that keep coming back (K4)

def end_denied(rec, o, now, words):
    """A punch-list order denied past the setting ends, with no replacement, and so does every unfinished order that comes
    after it: what they build on is not coming. Each one's task is set aside. o is changed where it is. -> [(kind, item)]."""
    past = max(map(board.order_number, rec.orders), default=0)
    ended, todo, out, tasks = {o["id"]}, [o["id"]], [], {o["task"]: o["id"]}
    o["ended"] = words
    while todo:
        n = todo.pop()
        for i in sorted(rec.orders, key=naming.sort_key):
            x = rec.orders[i]
            if n not in {board._stands_for(rec, w) for k, w in board._waits(x) if k == "order"} or i in ended or not x.get("task") or x.get("status") not in ("new", "held", "open", "stuck"):
                continue
            ended.add(i)
            todo.append(i)
            x = _copy(x)
            x.update(status="withdrawn", since=now, ended="it comes after %s, which ended" % n)
            out.append(("orders", x))
            tasks.setdefault(x["task"], i)
    for t, i in sorted(tasks.items(), key=naming.first_filed):
        item = _copy(rec.tasks[t])
        item["aside"] = {"order": i, "past": past, "at": now}
        if item["front"].get("state") not in (None, "planned"):    # with no order left to work it out from
            item["front"]["state"] = "open"
        _said(item, now, "set aside: %s ended (%s)" % (i, "denied" if i == o["id"] else "after %s" % o["id"]))
        out.append(("tasks", item))
    return out + _versions_after(rec, ended, now)


def replaced(rec, o):
    """How many replacements led to this order since the vault last answered for it: orders denied past the setting."""
    n, seen = 0, set()
    while o is not None and o["id"] not in seen:
        seen.add(o["id"])
        if (rec.questions.get(o.get("asked") or "") or {}).get("answer"):
            break
        o = rec.orders.get(o.get("replaces") or "")
        if o is not None and o.get("stuck_by") == "denials":
            n += 1
    return n


def denied_out(o):
    """Whether an order is stuck by denials; one the stuck form made is not, and stays the owner's."""
    return o.get("status") == "stuck" and (o.get("stuck_by") == "denials" or (
        "stuck_by" not in o and str(o.get("stuck") or "").startswith("denied ")))


def in_question(rec, o):
    """Whether a stuck order is no longer the planner's to replace: a must-finish one whose order has been replaced
    `replacements` times is a question about its requirement, until the vault answers it."""
    st = of(rec)
    if not denied_out(o) or st.kind(o.get("task")) != MUST:
        return False
    if (rec.questions.get(o.get("asked") or "") or {}).get("answer"):
        return False
    return replaced(rec, o) >= st.phases[st.phase(o["task"])].get("replacements", 2)


def questions(config, now):
    """The question to the vault for each such order, asked once. -> [(order, what)]."""
    keeper = next((s for s, a in sorted(config.agents.items()) if a.get("type") == "vault"), None)
    out = []
    if keeper is None:
        return out
    seen = board.load(config.vault_dir)
    for oid in sorted((i for i, o in seen.orders.items() if not o.get("asked") and in_question(seen, o)), key=naming.sort_key):
        with board.locked(config.vault_dir):
            rec = board.load(config.vault_dir)
            o = rec.orders[oid]
            if o.get("asked") or not in_question(rec, o):
                continue
            o, qid = _copy(o), board._next(rec, "questions", o["task"])
            o["asked"] = qid
            q = {"id": qid, "asked": "Is the requirement right as it is written? %s of %s was denied, and so were the %d orders "
                 "before it: %s. The last denial: %s" % (oid, o["task"], replaced(rec, o), ", ".join(board.coverable(rec, o)) or
                                                       "it covers none", (o.get("notes") or ["-"])[-1][:600]),
                 "by": "kit", "to": keeper, "answer": None, "orders": [oid], "at": now, "default": None, "where": None}
            board._save_many(config.vault_dir, rec, [("orders", o), ("questions", q)], "kit", now, "ask", {"question": qid})
            out.append((oid, "its requirement is a question to the vault: %s" % qid))
    return out


# ---------------------------------------------------------------- the planner's jobs

JOB_WORDS = {
    "lists": "phase %(phase)s is open with no lists, and the owner asks for them: put each task not done on one",
    "uncovered": "phase %(phase)s: %(what)s with no must-finish task",
    "punch": "phase %(phase)s is held by its punch list alone: %(what)s",
    "twice": "phase %(phase)s cannot close: %(what)s, set aside: write the orders that end it, or drop it",
    "carry": "phase %(phase)s is ready to close: name the goal that receives %(what)s",
}


def _some(names, most, n):
    """The first of a phase's names, and how many more there are where they do not all fit."""
    more = len(names) - most
    return ", ".join(names[:most]) + (" and %d more (all: `factory board lists %s`)" % (more, n) if more > 0 else "")


def planner_jobs(rec):
    """What the lists ask of the planner: propose them, give every goal's requirement a must-finish task, bring a list that
    holds its phase within its limit (once each time it holds), and name who receives what is left."""
    import unplanned
    st, out = of(rec), []

    def job(kind, n, what=""):
        out.append({"id": "%s@%s" % (kind, n), "kind": "list", "about": kind, "phase": n,
                    "what": JOB_WORDS[kind] % {"phase": n, "what": what}})
    for n in sorted(st.phases, key=naming.phase_key):
        p = st.phases[n]
        if p.get("closed"):
            continue
        if p.get("asked") and not p.get("lists") and unlisted(rec, n):
            job("lists", n)
        if n not in st.on or not is_live(p):
            continue
        bare = [(g, r) for g, r in st.uncovered(n) if not unplanned.holding(rec, g)]       # a gap's answer comes first
        if bare:
            job("uncovered", n, _some([r for _, r in bare], 12, n))
        span = (p.get("held") or [{}])[-1]
        if n in st.held and p.get("looked") != span.get("from", 0):
            job("punch", n, "%d open, limit %d; merge, drop or move what it does not need" % (len(st.punch(n)), st.limit(n)))
        ended, later = (p.get("check") or {}).get("state") == "ended", any(_later(rec, p, g) for g in rec.goals)
        idle = [t for t in st.punch(n) if board.aside(rec, t) and not drop_asked(rec, t)]
        twice = [t for t in idle if len(rec.tasks[t].get("carried") or []) >= CARRIES]
        here = [t for t in idle if t not in twice] if ended and not later else []       # nobody after this phase takes it
        if (twice or here) and st.met(n):
            job("twice", n, "; ".join((["%s was carried twice" % ", ".join(twice)] if twice else []) + (
                ["no later phase takes %s" % ", ".join(here)] if here else [])))
        lost = no_receiver(rec, p)
        if lost and ended and later and st.met(n) and n not in st.held:
            job("carry", n, "%d task%s" % (len(lost), "" if len(lost) == 1 else "s"))
    return out


def looked(vault, number, now):
    """The planner's session for a list that holds its phase ended: it is asked again only the next time the list holds it."""
    with board.locked(vault):
        rec = board.load(vault)
        p = _copy(_phase_of(rec, number))
        p["looked"] = ((p.get("held") or [{}])[-1]).get("from", 0)
        board._save_many(vault, rec, [("phases", p)], "kit", now, "list looked at", {"looked": p["looked"]})


# ---------------------------------------------------------------- the phase check (K6)

def budget(config):
    """board.phase_check_points, never past what a week can give: no check would ever start."""
    return min(config.board.get("phase_check_points", 10), max(1, _ceiling(config) - WEEK_BEGUN))


def reading(config, now):
    """-> (the week's usage in points, its reset) or None."""
    import places
    week = places._week(config, now)
    return (week["used_percentage"], week["resets_at"]) if week else None


WEEK_BEGUN = 10                          # the points of a week other work has used by when a check may start


def _ceiling(config):
    import fleetwatch
    return fleetwatch._threshold(config) - config.gate.get("owner_reserve", 0)          # as the gate itself reads it


def no_room(config, now=None, points=None):
    """Why a check does not start now: too little of the week is left to finish inside the usage gate; or None. With no
    reading the gate itself is what there is to go by."""
    now = time.time() if now is None else now
    got = reading(config, now)
    if got is None:
        return None
    ceiling = _ceiling(config)
    need = budget(config) if points is None else points
    if got[0] + need <= ceiling:
        return None
    return "it may take %g points and %g of the week's %g are used: it starts after the reset" % (need, round(got[0], 1), ceiling)


def spent(config, rec, p, now):
    """The points of the week used while the check has been open, everything the factory did counted, whichever pass or
    command reads it. Kept beside the floor's record, never in the vault's."""
    import floor
    c = p.get("check") or {}
    if c.get("state") != "open":
        return c.get("spent") or 0
    got = reading(config, now)
    with floor.Locked(config, orders=False) as data:
        kept = data.setdefault("check_spent", {}).setdefault(p["id"], {"points": c.get("spent") or 0, "order": c.get("order")})
        if kept.get("order") != c.get("order"):
            kept.clear()
            kept.update(points=c.get("spent") or 0, order=c.get("order"))
        picked = (rec.orders.get(c.get("order")) or {}).get("status") != "open"
        if got is not None and picked:
            last = kept.get("last")
            if last is not None:
                import places
                same = places._gate().same_window(last[1], got[1])
                kept["points"] += max(0.0, got[0] - last[0]) if same else got[0]
            kept["last"] = list(got)
        return round(kept["points"], 2)


def _items(rec, n):
    """What the kit itself can say the check covers: each goal of the phase, each area of security."""
    out = {}
    for gid in sorted(g for g in rec.goals if str((rec.goals[g].get("front") or {}).get("phase") or "") == n):
        out["goal:" + gid] = {"part": "goals", "goal": gid, "what": "each requirement of %s holds on the running product" % gid}
    for name, what in SECURITY:
        out["security:" + name] = {"part": "security", "what": what}
    return out


def _needs(config, c):
    """The points a check may still take: its budget, less what one that goes on has used."""
    return max(0, c["budget"] - (c.get("spent") or 0)) if c.get("items") else budget(config)


def under_way(rec, o):
    """Whether an order's work is begun and not over: in its agent's hands or before the inspector, or picked once and held
    on what it asked, or back on its list."""
    return o.get("kind") != "built" and (o.get("status") in ("picked", "reported", "confirmed") or (
        o.get("status") in ("held", "open") and bool(o.get("picked_at"))))


def check_waits(config, rec, p, now=None):
    """Why the check of a phase that is ready for it is not written yet, or does not go on, or None."""
    st, n, c = of(rec), str(p["number"]), p.get("check") or {}
    if c.get("state") not in (None, "waits") or n not in st.on or not is_live(p) or not st.met(n) or len(st.punch(n)) > st.limit(n):
        return None
    return no_room(config, now, _needs(config, c)) if getattr(config, "inspector", None) else "the factory has no inspector to run it"


def check_pass(config, rec, p, now, number):
    """The check's own move for one phase this pass, or None: made ready once the goals are met and the list is within its
    limit; written once no order of the phase is under way; called off if that stops being so before it is written. number:
    asked for the check's order number only when it is to be written; it may say None, not yet.
    -> (the phase changed, [(kind, item)], what)."""
    st, n, c = of(rec), str(p["number"]), p.get("check") or {}
    if c.get("state") in ("open", "ended"):
        return None
    ready = st.met(n) and n not in st.held and len(st.punch(n)) <= st.limit(n) and getattr(config, "inspector", None)
    if not ready or no_room(config, now, _needs(config, c)):
        if c.get("items"):                    # one that goes on keeps what is recorded, and holds nobody up as it waits
            if c["state"] == "settling":
                c["state"] = "waits"
                return p, [], "the phase check waits again"
            return None
        if c:
            p.pop("check")
            return p, [], "the phase check waits again"
        return None
    if [o for o in rec.orders.values() if o.get("task") in rec.tasks and st.phase(o["task"]) == n and under_way(rec, o)]:
        if c.get("state") == "settling":
            return None
        p["check"] = dict(c, state="settling", since=now)
        return p, [], "the phase check waits for the orders under way"
    number = number()
    if number is None:
        return None
    p["check"] = dict(c, state="open", since=now, order=number) if c.get("items") else {
        "state": "open", "since": now, "order": number, "budget": budget(config), "spent": 0, "items": _items(rec, n),
        "planned": False, "blocks": []}
    return p, [("orders", check_order(config, number, n, now))], "phase check %s written" % number


def check_order(config, number, n, now):
    return {"id": number, "kind": "phase", "agent": config.inspector, "task": None, "of_phase": n, "status": "open", "since": now,
            "after": [], "links": [], "covers": []}


def _check(rec, oid, who=None, state="picked"):
    """-> the phase whose open check this order is."""
    o = rec.orders.get(oid) or {}
    if o.get("kind") != "phase":
        raise board.Refused("check: %s is no phase check" % oid)
    if who not in (None, "owner", o.get("agent")):
        raise board.Refused("check: %s is %s's order" % (oid, o.get("agent")))
    if state and o.get("status") != state:
        raise board.Refused("check: %s is %s: pick it first" % (oid, o.get("status")))
    return _copy(_phase_of(rec, o["of_phase"]))


def plan(vault, oid, joins, none, who, now):
    """`check plan`: the joins the inspector will check, beside what the kit lists. Written before any item starts."""
    with board.locked(vault):
        rec = board.load(vault)
        p = _check(rec, oid, who)
        c = p["check"]
        if c["planned"]:
            raise board.Refused("check: %s is planned already" % oid)
        joins = [" ".join(j.split()) for j in joins if j.strip()]
        if bool(joins) == bool((none or "").strip()):
            raise board.Refused("check: name each join, --join \"<part> -> <part>: <what is handed over>\", or say why there is "
                                "none, --no-joins \"<why>\"")
        for i, j in enumerate(joins, 1):
            c["items"]["join:%d" % i] = {"part": "joins", "what": j}
        c.update(planned=True, no_joins=(none or "").strip() or None)
        board._save_many(vault, rec, [("phases", p)], who, now, "check plan", {"items": len(c["items"])})


def left_items(c):
    """The items with no answer yet, goals and security before the joins."""
    return sorted((i for i, x in c["items"].items() if not x.get("answer")), key=lambda i: (PARTS.index(c["items"][i]["part"]) > 1, i))


def next_items(c):
    """Those that may start now: no join before every goal and area of security has its answer."""
    left = left_items(c)
    first = [i for i in left if c["items"][i]["part"] != "joins"]
    return first or left


def at_once(config, rec, now=None):
    """How many items run side by side: the inspection's places and those nobody needs, within what one session
    may run."""
    import places
    if not places.enabled(config):
        return 1
    reports, items, free = places.inspection_rules(config, rec, now)
    fit = min(places.session_cap(config)[0], config.board.get("inspector_rulings") or places.session_cap(config)[0])
    first = max(0, len(places.to_rule_now(config, rec, now=now)[0]) - reports)      # the reports it is told to rule and has not begun
    return max(1, min(fit, items + max(0, free - first)))


def strongest(config):
    """The strongest model the factory uses, for the security items."""
    used = " ".join([str(a.get("model")) for a in config.agents.values()]
                    + [str(m) for a in config.agents.values() for m in (a.get("subagent_models") or {}).values()]
                    + [str(v) for k, v in (getattr(config, "planner_settings", None) or {}).items() if k.endswith("_model")])
    known = [m for m in MODEL_STRENGTH if m in used]
    return known[-1] if known else "opus"


def answer_path(config, oid, item):
    import inspections
    return os.path.join(os.path.dirname(inspections.answer_path(config, oid, 1)), "%s-%s.json" % (oid, item.replace(":", "-")))


def brief(config, oid, now, item=None, start=False):
    """What the inspector reads of its phase check, or one item's subagent of its item. start: the item is stamped begun."""
    rec = board.load(config.vault_dir)
    p = _check(rec, oid, state=None)
    c, n = p["check"], str(p["number"])
    used = spent(config, rec, p, now)
    over = used >= c["budget"]
    if item is None:
        out = ["%s: the check of phase %s (method/closing-a-phase.md)" % (oid, n)] + check_lines(rec, p, used)
        repos = sorted({(rec.tasks[t]["front"].get("component") or "") for t in of(rec).tasks(n)} - {"", "vault", "owner"})
        out.append("repositories: %s" % (", ".join(repos) or "none named"))
        begun = [i for i in left_items(c) if c["items"][i].get("began")]
        if over and begun:
            out.append("first: record the answer of each item begun as it comes: %s; after the end it is refused, and the item is not "
                       "covered" % ", ".join(begun))
        if not c["planned"]:
            out.append("first: name the joins, factory board check plan %s --join \"<part> -> <part>: <what is handed over>\" ..." % oid)
        elif over or not left_items(c):
            out.append("last: factory board check end %s%s" % (oid, " (its points are used)" if left_items(c) else ""))
        else:
            on = lambda i: i + (" on model " + strongest(config) if c["items"][i]["part"] == "security" else "")  # noqa: E731
            fresh, room = [i for i in next_items(c) if i not in begun], max(0, at_once(config, rec, now) - len(begun))
            if begun:
                out.append("begun, no answer yet: %s: start one again only if its phase-checker is gone" % "; ".join(map(on, begun)))
            if fresh:
                out.append("%s, a phase-checker each: %s" % (
                    "now, up to %d%s at once" % (room, " more" if begun else "") if room else "as those end", "; ".join(map(on, fresh))))
            out.append("brief each: \"%s: run factory board brief %s --item <item> first\"; file each: factory board check record %s "
                       "<item> --answer <its file>" % (oid, oid, oid))
        return out
    if item not in c["items"]:
        raise board.Refused("brief: %s has no item %s (%s)" % (oid, item, ", ".join(sorted(c["items"]))))
    x = c["items"][item]
    if not x.get("began"):
        if c["state"] != "open" or not c["planned"]:
            raise board.Refused("brief: %s is %s" % (oid, "not planned yet: check plan first" if c["state"] == "open" else "ended"))
        if over:
            raise board.Refused("brief: the check has used %g of its %g points: no further item starts; factory board check end %s" % (
                used, c["budget"], oid))
        if item not in next_items(c) and not x.get("answer"):
            raise board.Refused("brief: the goals and security come first: %s" % ", ".join(next_items(c)))
        if start:
            with board.locked(config.vault_dir):
                rec = board.load(config.vault_dir)
                p = _check(rec, oid, state=None)
                p["check"]["items"][item]["began"] = now
                board._save_many(config.vault_dir, rec, [("phases", p)], "kit", now, "check item", {"item": item})
    where = config.board.get("phase_check_where") or ""
    out = ["%s, item %s of the check of phase %s: %s" % (oid, item, n, x["what"])]
    if x["part"] == "goals":
        out += ["- ^%s %s" % (r["id"], r["text"]) for r in board.requirements(rec.goals[x["goal"]])]
        out.append("try each on the running product: %s. Never on the owner's data" % where if where else
                   "no place is set to try the running product (board.phase_check_where): run the system-level tests, `how` is \"system "
                   "tests\", and `said` says so")
    out += ["change nothing. Do not inspect finished orders again, or read all the code: check this item",
            "a fault blocks the phase only if it breaks a goal's requirement (`breaks`) or is one of: %s (`because`); any other is for the "
            "punch list, or dropped with a reason" % ", ".join(exceptions()),
            "never quote a secret or a personal value: say where it is and what kind it is",
            "answer: write this JSON to %s, then run `factory board brief %s --item %s --check <that file>` and put right what it "
            "refuses:" % (answer_path(config, oid, item), oid, item),
            FINDING_FORM % {"hows": " or ".join('"%s"' % h for h in HOWS), "because": ", ".join('"%s"' % e for e in exceptions())}]
    return out


def read_answer(config, rec, p, item, path):
    """An item's answer, checked: raises Refused with the first thing that is wrong. -> the answer."""
    c, n = p["check"], str(p["number"])

    def wrong(why):
        raise board.Refused("%s: %s; nothing was recorded" % (item, why))
    if item not in c["items"]:
        wrong("no item of this check (%s)" % ", ".join(sorted(c["items"])))
    try:
        with open(path, encoding="utf-8") as h:
            raw = h.read()
        doc = json.loads(raw)
    except (OSError, ValueError) as e:
        wrong("no answer can be read at %s (%s)" % (path, getattr(e, "strerror", None) or "no JSON"))
    if not isinstance(doc, dict) or set(doc) - {"item", "how", "said", "rows", "findings"}:
        wrong("the answer is one object with item, how, said, rows and findings")
    if doc.get("item") != item:
        wrong("it is the answer for %r" % doc.get("item"))
    if doc.get("how") not in HOWS:
        wrong("`how` is one of %s" % ", ".join(HOWS))
    x, words = c["items"][item], lambda v: isinstance(v, str) and bool(v.strip())
    if x["part"] == "goals" and doc["how"] == "running" and not config.board.get("phase_check_where"):
        wrong("board.phase_check_where names no place to try the running product, so `how` is \"system tests\"")
    if not words(doc.get("said")):
        wrong("`said` is missing: what was done and seen")
    rows, found = doc.get("rows") or [], doc.get("findings") or []
    if not isinstance(rows, list) or not isinstance(found, list) or [r for r in rows + found if not isinstance(r, dict)]:
        wrong("`rows` and `findings` are lists of objects")
    for i, r in enumerate(rows, 1):
        if set(r) != {"requirement", "holds"} or not words(r["requirement"]):
            wrong("row %d is a requirement and whether it holds, nothing else" % i)
    want = [r["id"] for r in board.requirements(rec.goals[x["goal"]])] if x["part"] == "goals" else []
    if sorted(str(r.get("requirement")).lstrip("^") for r in rows) != sorted(want) or [r for r in rows if type(r.get("holds")) is not bool]:
        wrong("`rows` has one row for each requirement (%s), `holds` true or false" % (", ".join(want) or "none: leave it out"))
    may = {r["id"] for g in rec.goals.values() if str((g.get("front") or {}).get("phase") or "") == n for r in board.requirements(g)}
    repos = {(t["front"].get("component") or "") for t in rec.tasks.values()} - {"", "owner"} | {"vault"}       # an earlier phase's too
    for i, f in enumerate(found, 1):
        if set(f) - {"weight", "repository", "where", "what", "breaks", "because", "why"}:
            wrong("finding %d holds a field the form does not take" % i)
        if [v for v in f.values() if v is not None and not isinstance(v, str)]:
            wrong("each field of finding %d is words" % i)
        if f.get("weight") not in WEIGHTS or not words(f.get("what")) or not words(f.get("where")):
            wrong("finding %d says its `weight` (%s), `where` and `what`" % (i, ", ".join(WEIGHTS)))
        if f.get("breaks"):
            f["breaks"] = str(f["breaks"]).lstrip("^")
        if f["weight"] != "dropped" and f.get("breaks") and f["breaks"] not in may:
            wrong("finding %d breaks %s, which is no requirement of a goal of phase %s" % (i, f["breaks"], n))
        if f["weight"] == "blocks" and not (f.get("breaks") in may) and f.get("because") not in exceptions():
            wrong("finding %d blocks, so it names the goal requirement it breaks, or one of %s: any other is for the punch list"
                  % (i, ", ".join(exceptions())))
        if f["weight"] == "dropped" and not words(f.get("why")):
            wrong("finding %d is dropped with a reason, `why`" % i)
        if f["weight"] != "dropped" and f.get("repository") not in repos:
            wrong("finding %d names the repository it is in (%s)" % (i, ", ".join(sorted(repos))))
    broken = {f.get("breaks") for f in found if f["weight"] == "blocks"}
    for r in rows:
        if r["holds"] is False and str(r["requirement"]).lstrip("^") not in broken:
            wrong("%s does not hold, and no finding that blocks names it in `breaks`" % r["requirement"])
        if r["holds"] and str(r["requirement"]).lstrip("^") in broken:
            wrong("a finding breaks %s, and its row says it holds" % r["requirement"])
    for text in [doc["said"]] + [v for f in rows + found for v in f.values() if isinstance(v, str)]:
        if reads_as_secret(text):
            wrong("it quotes what reads as a secret or a personal value: say where it is and what kind it is, never the value")
    return doc


def _keeper(config, rec, n, repository):
    """v2.0.0 (K2): the agent a finding's task goes to: the one whose room its space is in; where it is no space now, the one
    whose task was the last filed there, in phase n first."""
    try:
        return board.whose(config, repository)
    except board.Refused:
        here = set(of(rec).tasks(n))
        last = max((t for t in rec.tasks if rec.tasks[t]["front"].get("component") == repository),
                   key=lambda t: (t in here, naming.number_in("tasks", t) or 0), default=None)
        its = naming.owner(last) if last else None
        if its in config.agents:
            return its
        raise


def _found_task(rec, n, f, oid, item, taken, who, now, whose):
    """A finding, as a task: must-finish when it blocks, on the punch list otherwise. whose: the agent of its repository."""
    st = of(rec)
    goals = sorted(g for g in rec.goals if str((rec.goals[g].get("front") or {}).get("phase") or "") == n)
    goal = next((g for g in goals if f.get("breaks") in {r["id"] for r in board.requirements(rec.goals[g])}), None)
    goal = goal or next((st.homes[t] for t in st.tasks(n) if rec.tasks[t]["front"].get("component") == f["repository"]
                         and st.homes[t] in goals), goals[0])
    tid, plain = naming.task(n, board.next_number(rec, "tasks", taken), whose), board.one_line(f["what"])
    vaults = f["repository"] == "vault"                   # the vault's own: the loop orders it from there, nobody plans it
    kind = "chore"                                        # no section of the spec behind it (method/spec-system.md)
    front = {"type": kind, "id": tid, "goal": "[[%s]]" % goal, "builds": [], "component": f["repository"], "waits_for": [],
             "rank": "0", "state": "open" if vaults else "planned", "orders": [], "replaces": [], "holds": [], "tags": [kind]}
    body = "\n\n## Found by the phase check\n\nFound by %s, item %s, at %s: %s\n" % (oid, item, board.one_line(f["where"]), plain)
    task = board._note_item("tasks", tid, front, " ".join(plain.split()[:12]), body)
    task["from_check"] = oid
    blocks = f["weight"] == "blocks"
    task["list"] = {"on": MUST if blocks else PUNCH, "for": [f["breaks"]] if blocks and f.get("breaks") else [],
                    "because": f.get("because") if blocks and not f.get("breaks") else None, "by": who, "at": now}
    return task


def record(config, oid, item, path, who, now):
    """`check record`: one item's answer, and a task for each finding not dropped, written together. -> [the tasks]."""
    vault = config.vault_dir
    with board.locked(vault):
        rec = board.load(vault)
        p = _check(rec, oid, who)
        c = p["check"]
        doc = read_answer(config, rec, p, item, path)
        x = c["items"][item]
        if x.get("answer"):
            raise board.Refused("check: %s is recorded already" % item)
        if not x.get("began"):
            raise board.Refused("check: %s was not begun: its subagent runs `factory board brief %s --item %s` first" % (item, oid, item))
        made = []
        for f in doc.get("findings") or []:
            if f["weight"] != "dropped":
                made.append(_found_task(rec, str(p["number"]), f, oid, item, [t["id"] for t in made], who, now,
                                        _keeper(config, rec, str(p["number"]), f["repository"])))
                f["task"] = made[-1]["id"]
        x["answer"] = {k: doc.get(k) for k in ("how", "said", "rows", "findings") if doc.get(k)}
        x["at"] = now
        c["blocks"] += [t["id"] for t in made if t["list"]["on"] == MUST]
        board._save_many(vault, rec, [("phases", p)] + [("tasks", t) for t in made], who, now, "check record", {"item": item})
    return made


def end(config, oid, who, now):
    """`check end`: every item has its answer, or its points are used: then what was not covered is listed. -> those items."""
    vault = config.vault_dir
    used = spent(config, board.load(vault), _check(board.load(vault), oid, who), now)
    with board.locked(vault):
        rec = board.load(vault)
        p = _check(rec, oid, who)
        c = p["check"]
        left = left_items(c)
        if not c["planned"]:
            raise board.Refused("check: %s names no joins yet: `check plan` first" % oid)
        if left and used < c["budget"]:
            raise board.Refused("check: %s still to check: %s" % (oid, ", ".join(left)))
        c.update(state="ended", ended=now, spent=used, left_out=left)
        o = _copy(rec.orders[oid])
        board._move(o, "done", "checked", now)
        o["checked"] = "phase %s" % p["number"]
        board._save_many(vault, rec, [("phases", p), ("orders", o)], who, now, "check end", {"left_out": len(left)})
    return left


def points(config, number, more, who, now):
    """The owner's `points <phase> <n>`: more for its check. One that ended with items not covered goes on from there, once it
    may (check_pass): no order of the phase under way, and room in the week. 0 ends one that waits to go on, as it was."""
    vault = config.vault_dir
    if who != "owner":
        raise board.Refused("points: a phase check's points are the owner's to add")
    if not re.fullmatch(r"0|[1-9][0-9]*", str(more)):
        raise board.Refused("points: a whole number of points of the week, not %r" % more)
    rec = board.load(vault)
    used = spent(config, rec, _phase_of(rec, number), now)
    with board.locked(vault):
        rec = board.load(vault)
        p = _copy(_phase_of(rec, number))
        c = p.get("check") or {}
        if not c.get("items") or p.get("closed"):
            raise board.Refused("points: phase %s has no check to go on with" % p["number"])
        if c["state"] == "ended" and not c.get("left_out"):
            raise board.Refused("points: the check of phase %s covered everything: it runs once" % p["number"])
        if not int(more):
            if c["state"] not in ("waits", "settling"):
                raise board.Refused("points: 0 ends a check that waits to go on, and this one is %s" % c["state"])
            c.update(state="ended", left_out=left_items(c), budget=used)
            board._save_many(vault, rec, [("phases", p)], who, now, "points", {"budget": used})
            return used, None
        c["budget"] = max(c["budget"], used) + int(more)      # past its budget already, they would buy nothing
        most = _ceiling(config) - WEEK_BEGUN
        if c["budget"] - used > most:
            raise board.Refused("points: the check could then use %g more points, and a week has %g to give it inside the usage gate: "
                                "it would hardly ever go on; add %d at most" % (
                                    c["budget"] - used, most, max(0, int(most - (c["budget"] - int(more) - used)))))
        if c["state"] == "ended":
            c["state"] = "waits"
            for i in c.pop("left_out"):
                c["items"][i].pop("began", None)
        board._save_many(vault, rec, [("phases", p)], who, now, "points", {"budget": c["budget"]})
        return c["budget"], c["order"] if c["state"] == "open" else None


def check_lines(rec, p, used=None):
    c = p["check"]
    if c["state"] == "waits":
        return ["phase check: it goes on once no order of the phase is under way and the week has room (%d of %d items to check)" % (
            len(left_items(c)), len(c["items"]))]
    if c["state"] == "settling":
        return ["phase check: it starts once the orders under way have ended"]
    got = [i for i, x in c["items"].items() if x.get("answer")]
    out = ["phase check %s: %s, %d of %d items checked, %g of %g points used" % (
        c["order"], "ended" if c["state"] == "ended" else "open", len(got), len(c["items"]),
        c.get("spent") or 0 if used is None else used, c["budget"])]
    for i in sorted(c["items"], key=lambda i: (PARTS.index(c["items"][i]["part"]), i)):
        x = c["items"][i]
        a = x.get("answer")
        found = (a or {}).get("findings") or []
        out.append("  %s: %s" % (i, "not covered" if c["state"] == "ended" and not a else "begun, no answer yet" if x.get("began") and not a
                                 else "to check" if not a else "%s; %s" % (a["how"], ", ".join(
                                     "%s %s" % (f["weight"], f.get("task") or "") for f in found).strip() or "no fault")))
    return out


# ---------------------------------------------------------------- closing and rolling over (K7)

def no_receiver(rec, p):
    """The open punch-list tasks with no goal of a later phase named to take them."""
    st = of(rec)
    return [t for t in st.punch(str(p["number"])) if not _receiver(rec, p, t)]


def _later(rec, p, goal):
    g = rec.goals.get(goal or "") or {}
    q = of(rec).phases.get(str((g.get("front") or {}).get("phase") or "")) or {}
    return bool(q) and not q.get("closed") and naming.phase_key(q["number"]) > naming.phase_key(p["number"]) \
        and g["front"].get("state") != "accomplished"


def _receiver(rec, p, tid):
    goal = rec.tasks[tid].get("receiver") or p.get("receiver")
    return goal if _later(rec, p, goal) else None


def receive(vault, what, goal, who, now):
    """`carry <phase|task> --to <goal>`: who takes what is left at the close; a task's own comes before its phase's."""
    with board.locked(vault):
        rec = board.load(vault)
        if what in rec.tasks:
            item, kind = _copy(rec.tasks[what]), "tasks"
            p = of(rec).phases.get(of(rec).phase(what)) or {"number": of(rec).phase(what)}
        else:
            item, kind = _copy(_phase_of(rec, what)), "phases"
            p = item
        if not _later(rec, p, goal):
            raise board.Refused("carry: --to names an unfinished goal of a phase after %s, not %s" % (p.get("number"), goal))
        item["receiver"] = goal
        board._save_many(vault, rec, [(kind, item)], who, now, "carry", {"to": goal})


def left_to_close(rec, p, most=12):
    """Everything that keeps a phase with lists from closing, a line each; empty when the owner may sign it closed. most: how many
    names a line gives."""
    st, n, c, out = of(rec), str(p["number"]), p.get("check") or {}, []
    todo, bare, punch = st.unfinished(n), st.uncovered(n), st.punch(n)
    if todo:
        blocks = [t for t in todo if t in (c.get("blocks") or [])]
        out.append("%d must-finish task%s not confirmed: %s%s" % (len(todo), "" if len(todo) == 1 else "s", _some(todo, most, n),
                                                               " (the phase check found %s)" % ", ".join(blocks) if blocks else ""))
    if bare:
        out.append("a goal's requirement has no must-finish task: %s" % _some([r for _, r in bare], most, n))
    if len(punch) > st.limit(n):
        out.append("the punch list holds %d, over its limit of %d" % (len(punch), st.limit(n)))
    if c.get("state") != "ended":
        out.append("the phase check has not %s" % ("ended" if c.get("state") == "open" else "run"))
    twice = [t for t in punch if len(rec.tasks[t].get("carried") or []) >= CARRIES]
    if twice:
        out.append("carried twice already, so done or dropped first: %s" % ", ".join(twice))
    lost = no_receiver(rec, p)
    if lost and any(_later(rec, p, g) for g in rec.goals):
        out.append("no goal of a later phase is named to receive %s (the planner: factory board carry %s --to <goal>)" % (
            _some(lost, most, n), n))
    elif lost:
        out.append("no later phase has an unfinished goal to receive %s: they are done or dropped first, or the next phase is "
                   "given a goal" % _some(lost, most, n))
    return out                            # an order under way is carried with its task, and goes on under the next phase


def shown(rec, p):
    """What the owner reads before he closes a phase: carried, dropped, moved, merged, and what the check did not cover."""
    st, n = of(rec), str(p["number"])
    going = {t: _under_way(rec, t) for t in st.punch(n)}
    out = ["carried: %s to %s%s" % (t, _receiver(rec, p, t), "; %s goes on (%s)" % (o["id"], o.get("agent")) if o else "")
           for t, o in going.items()]
    for how in WAYS[::-1]:
        out += ["%s: %s" % (t, left_words(rec.tasks[t])) for t in st.tasks(n) if (rec.tasks[t].get("left") or {}).get("how") == how]
    c = p.get("check") or {}
    out += ["not covered by the phase check: %s (%s)" % (i, c["items"][i]["what"]) for i in c.get("left_out") or []]
    how = sorted(i for i, x in (c.get("items") or {}).items() if x["part"] == "goals" and (x.get("answer") or {}).get("how") == "system tests")
    read = sorted(i for i, x in (c.get("items") or {}).items() if x["part"] == "goals" and (x.get("answer") or {}).get("how") == "read")
    if read:
        out.append("only read, nothing was run: %s" % ", ".join(read))
    if how:
        out.append("not tried on the running product, only by its tests: %s" % ", ".join(how))
    return out or ["nothing is carried, dropped or moved, and the check covered everything"]


def _unsaid(goal, tid):
    """A goal's item without its `carried forward::` lines for one task, wherever they stand in the note."""
    def other(line):
        return not any(c["task"] == tid for c in vaultnotes.parse_carried([line])[0])
    for b in goal["body"]:
        if b.get("text"):
            b["text"] = [l for l in b["text"] if other(l)]
        if "requirements" in b:
            b["requirements"] = [r for r in b["requirements"] if "raw" not in r or other(r["raw"])]
            for r in b["requirements"]:
                if r.get("lines"):
                    r["lines"] = [l for l in r["lines"] if other(l)]


def closing_items(rec, p, who, now, day):
    """What signing the phase closed writes beside it: each task left, carried to its receiving goal. In p, its last figures:
    no pass of the kit comes by a closed phase again."""
    st, n, goals, out = of(rec), str(p["number"]), {}, []
    left = st.punch(n)
    _moves(rec, p, left, day)
    if left:
        d = p.setdefault("days", {}).setdefault(day, {})
        d["carried"] = (d.get("carried") or []) + left
        d["open"], p["listed"] = 0, []
    for span in p.get("held") or []:
        if span.get("to") is None:
            span["to"] = now
    phase = {t: str((rec.goals[_receiver(rec, p, t)].get("front") or {}).get("phase") or "") for t in left}
    for _, g in sorted(rec.gaps.items(), key=naming.first_filed):         # an open gap on nothing but what is carried is the later phase's to see
        there = {phase.get(h) for h in g.get("holds") or []}
        if not g.get("closed") and len(there) == 1 and None not in there:
            out.append(("gaps", dict(g, phase=there.pop())))
    for t in left:
        to, giver, item = _receiver(rec, p, t), st.homes[t], _copy(rec.tasks[t])
        g = goals.setdefault(giver, _copy(rec.goals[giver]))
        _unsaid(g, t)                             # an older line of its own for this task would be read in place of this one
        g["body"].append({"text": ["carried forward:: [[%s]] - left on the punch list when phase %s closed · to [[%s]]" % (t, n, to)]})
        item.setdefault("carried", []).append({"from": giver, "to": to, "phase": n, "at": now,
                                                   "requirements": len(board.requirements(item))})
        item.pop("receiver", None)
        item.pop("stays", None)
        if not item.get("list"):                  # one an inspection filed, on the list by default: the next phase reads it
            item["list"] = {"on": PUNCH, "for": [], "because": None, "by": "kit", "at": now}
        _said(item, now, "carried to %s at the close of phase %s" % (to, n))
        out.append(("tasks", item))
    return out + [("goals", g) for _, g in sorted(goals.items())]


# ---------------------------------------------------------------- the commands (`factory board`, bin/board.py)

def _flags(a, *names):
    out = []
    for name in names:
        a, v = board._option(a, name)
        out.append(v)
    return [a] + out


def command(name, a, config, who, now):
    """One of board.CLOSING's commands. -> the lines it says."""
    vault = config.vault_dir

    def need(ok, words):
        if not ok:
            raise board.Refused("usage: factory board " + words)
    if name == "list":
        a, needed, because = _flags(list(a), "--for", "--because")
        need(len(a) == 3 and a[2] in (MUST, PUNCH), 'list <task> must --for <goal requirement>,... | must --because "<exception>" '
             "| punch")
        kind = put(vault, a[1], a[2], [n.lstrip("^") for n in board._names(needed)], because, who, now)
        return ["%s: %s (%s)%s" % (a[1], "must finish" if a[2] == MUST else "punch list", who,
                                   "; a must-finish task waits on it, so it must finish" if a[2] == PUNCH and kind == MUST else "")]
    if name == "lists":
        need(len(a) == 2 or len(a) == 3 and a[2] in ("propose", "approve"), "lists <phase> [propose|approve]")
        if len(a) == 2:
            return lines(board.load(vault), a[1], config, now)
        lists(vault, a[1], a[2], who, now, limit=config.board["punch_limit"])
        return ["phase %s: %s" % (a[1], "its lists are approved" if a[2] == "approve" else
                                  "the planner is asked for its two lists; nothing changes until you approve them")]
    if name == "merge":
        a, into, why = _flags(list(a), "--into", "--why")
        need(len(a) == 2 and into, 'merge <task> --into <task> --why "<why>"')
        import floor
        merge(vault, a[1], into, why, who, now, [s for s, done in floor.owner_steps(config).items() if done])
        return ["%s merged into %s (%s)" % (a[1], into, who)]
    if name == "drop":
        a, why = _flags(list(a), "--why")
        need(len(a) == 2, 'drop <task> --why "<why>"')
        keeper = next((s for s, x in sorted(config.agents.items()) if x.get("type") == "vault"), None)
        qid = drop(vault, a[1], why, who, now, keeper=keeper)
        return ["%s dropped (%s)" % (a[1], who) if qid is None else
                "%s holds a requirement of the spec: the vault is asked (%s), and it is dropped once the vault agrees" % (a[1], qid)]
    if name == "agree":
        need(len(a) == 2, "agree <task>")
        agree(vault, a[1], who, now)
        return ["%s dropped: agreed by %s" % (a[1], who)]
    if name == "move":
        a, to, why = _flags(list(a), "--to", "--why")
        need(len(a) == 2, 'move <task> --to <a later phase\'s task> --why "<why>"')
        move(vault, a[1], to, why, who, now)
        return ["%s moved: %s covers it (%s)" % (a[1], to, who)]
    if name == "carry":
        a, to = _flags(list(a), "--to")
        need(len(a) == 2 and to, "carry <phase|task> --to <a later phase's goal>")
        receive(vault, a[1], to, who, now)
        return ["%s: what is left at the close goes to %s (%s)" % (a[1], to, who)]
    if name == "points":
        need(len(a) == 3, "points <phase> <n> (0 ends a check that waits to go on)")
        total, order = points(config, a[1], a[2], who, now)
        if int(a[2]) == 0:
            return ["phase %s: its check is ended; what it did not cover is listed for the close" % a[1]]
        return ["phase %s: its check may use %g points in all; it goes on %s" % (a[1], total, "as " + order if order else
                "as a new order once no order of the phase is under way and the week has room")]
    return _check_command(a, config, who, now, need)


def _check_command(a, config, who, now, need):
    forms = ('check plan <wo> --join "<part> -> <part>: <what is handed over>" ... | check plan <wo> --no-joins "<why>" | check '
             "record <wo> <item> --answer <file> | check end <wo>")
    what, a = a[1] if len(a) > 1 else None, list(a)
    if what == "plan":
        joins = []
        while "--join" in a:
            a, j = board._option(a, "--join")
            joins.append(j)
        a, none = _flags(a, "--no-joins")
        need(len(a) == 3, forms)
        plan(config.vault_dir, a[2], joins, none, who, now)
        return ["%s planned (%s)" % (a[2], who)] + brief(config, a[2], now)[-2:]
    if what == "record":
        a, path = _flags(a, "--answer")
        need(len(a) == 4 and path, forms)
        made = record(config, a[2], a[3], path, who, now)
        return ["%s %s recorded (%s)%s" % (a[2], a[3], who, "; filed: " + ", ".join("%s (%s)" % (
            t["id"], "must finish" if t["list"]["on"] == MUST else "punch list") for t in made) if made else "")]
    need(what == "end" and len(a) == 3, forms)
    left = end(config, a[2], who, now)
    return ["%s ended (%s)%s" % (a[2], who, "; not covered: " + ", ".join(left) if left else "; every item checked")]


def brief_command(a, config, who, now):
    """`factory board brief <the phase check's wo> [--item <item> [--check <file>]]`."""
    a, item, path = _flags(list(a), "--item", "--check")
    if len(a) != 2 or path and not item:
        raise board.Refused("usage: factory board brief <wo> [--item <item> [--check <the answer's file>]]")
    if path:
        rec = board.load(config.vault_dir)
        read_answer(config, rec, _check(rec, a[1], state=None), item, path)
        return ["%s %s: the answer at %s is in the form: return it" % (a[1], item, path)]
    rules = who != "owner" and (config.agents.get(who) or {}).get("type") == "inspector"
    return brief(config, a[1], now, item=item, start=rules)


# ---------------------------------------------------------------- the kit's pass

def today(config, now):
    import localtime
    return (localtime.stamp(now, config.timezone) or _day(now))[:10]


def _gone(rec, st, n, t):
    """Why a task is no longer open on the list."""
    item = rec.tasks.get(t) or {}
    if item.get("left"):
        return item["left"]["how"]
    if st.phase(t) != n:
        return "carried"
    return "done" if st.done(t) else "must"


def _moves(rec, p, open_now, day):
    """What moved the list since it was last looked at, kept under the day, in p."""
    was = p.get("listed")
    if was == open_now:
        return
    d = p.setdefault("days", {}).setdefault(day, {})
    if was is None:
        d["start"] = len(open_now)
    else:
        for t in open_now:
            if t not in was:
                d.setdefault("added", []).append(t)
        for t in was:
            if t not in open_now:
                d.setdefault(_gone(rec, of(rec), str(p["number"]), t), []).append(t)
    d["open"] = len(open_now)
    p["listed"] = open_now


def _follow(config, rec, p, now):
    """One phase's own bookkeeping, changed in p: the limit as factory.toml has it, what moved the list since the last pass,
    and the spans the list alone held it. -> [what was said]."""
    st, n, said = of(rec), str(p["number"]), []
    limit, day = config.board["punch_limit"], today(config, now)
    if p.get("limit") != limit:
        p.setdefault("limits", []).append({"day": day, "at": now, "was": p.get("limit"), "now": limit})
        said.append("phase %s: the punch list's limit %s -> %d" % (n, p.get("limit"), limit))
        p["limit"] = limit
    if p.get("replacements") != config.board["replacements_before_question"]:
        p["replacements"] = config.board["replacements_before_question"]
    open_now = st.punch(n)
    _moves(rec, p, open_now, day)
    held = st._held(n, limit)
    spans = p.setdefault("held", [])
    if held and not (spans and spans[-1].get("to") is None):
        spans.append({"from": now, "to": None, "count": len(open_now),       # and what the day had seen before it
                      "before": {k: len(v) for k, v in ((p.get("days") or {}).get(day) or {}).items() if isinstance(v, list)}})
        said.append("phase %s is held by its punch list: %d open, limit %d" % (n, len(open_now), limit))
    elif not held and spans and spans[-1].get("to") is None:
        spans[-1]["to"] = now
        said.append("phase %s is no longer held by its punch list" % n)
    return said


def moved_since(p, since_day, before=None):
    """{what moved the list: [tasks]} from a day on, that day included, but for the first of each it had `before`."""
    out = {}
    for day, d in sorted((p.get("days") or {}).items()):
        if day >= since_day:
            for k, v in d.items():
                if isinstance(v, list):
                    out.setdefault(k, []).extend(v[(before or {}).get(k, 0):] if day == since_day else v)
    return out


def source(rec, t):
    """What put a task on the list, in words."""
    item = rec.tasks.get(t) or {}
    if item.get("from_check"):
        return "the phase check"
    if item.get("from_order"):
        return "an inspection"
    return "the %s" % ((item.get("list") or {}).get("by") or "planner")


def _stalled(config, rec, p, now, holding):
    """K5: a list that holds its phase and has not shrunk in board.punch_stall_hours, no halt and no usage hold counted, is
    told to the owner, once each time it holds. The clock is the floor's own, so counting writes nothing to the vault."""
    import floor
    import places
    n, span, st = str(p["number"]), (p.get("held") or [{}])[-1], of(rec)
    with floor.Locked(config, orders=False) as data:
        clocks = data.setdefault("punch_clock", {})
        if not span or span.get("to") is not None:
            clocks.pop(p["id"], None)
            return []
        c = clocks.get(p["id"])
        if not c or c.get("from") != span["from"]:
            c = clocks[p["id"]] = {"from": span["from"], "seconds": 0, "last": now, "count": len(st.punch(n)), "told": False,
                                   "found": False}
        if len(st.punch(n)) < c["count"]:
            c.update(count=len(st.punch(n)), seconds=0, last=now)
        if holding:
            c["last"] = now
        c["seconds"] = places.counted(config, c["seconds"], c["last"], now)
        c["last"] = now
        hours = config.board["punch_stall_hours"]
        if c["told"] or c["seconds"] < hours * 3600:
            return []
        first, c["found"] = not c["found"], True
    moved = moved_since(p, today(config, span["from"]), span.get("before"))
    added, by = moved.get("added") or [], {}
    for t in added:
        by.setdefault(source(rec, t), []).append(t)
    cleared = sum(len(moved.get(k) or []) for k in ("done",) + WAYS)
    found = [t for t in st.punch(n) if rec.tasks[t].get("from_check") and t not in added]
    what = ("phase %s is held by its punch list alone, and in %g hours of work it has not shrunk: %d open, limit %d. Since it was "
            "held, %d added and %d cleared%s%s. Raise board.punch_limit, or have the planner merge, drop or move some (factory board "
            "lists %s)" % (n, hours, len(st.punch(n)), st.limit(n), len(added), cleared, "; added by " + "; by ".join(
                "%s: %s" % (k, ", ".join(v[:8])) for k, v in sorted(by.items())) if by else "", "; the phase check had put %d on it before: %s" % (
                    len(found), ", ".join(found[:8])) if found else "", n))
    floor.find(config, p["id"], what, now, cause={"kind": "punch list", "phase": n, "from": span["from"]})
    try:
        import theloop
        told = theloop.owner_letter(config, "punch-list", "phase %s waits on its punch list" % n, what + ".", now)
    except Exception:
        told = False                              # Health has it, and the letter is tried again at the next pass
    if told:
        with floor.Locked(config, orders=False) as data:
            data["punch_clock"][p["id"]]["told"] = True
    return [("phase %s" % n, "held by its punch list %g h, not shrunk: on Health" % hours)] if first else []


def stands(config, cause):
    """Whether the finding of a list that holds its phase still stands (floor.cause_stands)."""
    rec = board.load(config.vault_dir)
    p = of(rec).phases.get(cause.get("phase")) or {}
    span = (p.get("held") or [{}])[-1]
    return span.get("from") == cause.get("from") and span.get("to") is None and is_live(p)


def follow(config, now):
    """The kit's pass over every open phase with lists. -> [(phase, what)]. Writes a phase only when something moved."""
    out, vault = [], config.vault_dir
    rec = board.load(vault)
    if not any(is_live(of(rec).phases[n]) for n in of(rec).on):
        return out
    import fleetwatch
    out += questions(config, now)
    import floor
    holding = fleetwatch.starts_held(config, now)
    for n in sorted(of(rec).on):
        for step in ("follow", "check"):
            fresh = None
            if step == "check":        # a number is taken before the board's lock, as everywhere: the orders' lock is the outer
                rec, wanted = board.load(vault), []
                check_pass(config, rec, _copy(of(rec).phases[n]), now, lambda: wanted.append(n))
                fresh = floor.reserve_number(config, "phase-check") if wanted else None
            with board.locked(vault):
                rec = board.load(vault)
                p = _copy(of(rec).phases[n])
                if not is_live(p):
                    break
                before, items, said = json.dumps(p, sort_keys=True), [], []
                if step == "follow":
                    said = _follow(config, rec, p, now)
                else:
                    got = check_pass(config, rec, p, now, lambda: fresh)
                    if got:
                        p, items, words = got
                        said = ["phase %s: %s" % (n, words)]
                if json.dumps(p, sort_keys=True) != before:
                    board._save_many(vault, rec, [("phases", p)] + items, "kit", now, "phase " + step, {"phase": n})
                out += [("phase %s" % n, s) for s in said]
        rec = board.load(vault)
        p = of(rec).phases[n]
        out += _stalled(config, rec, p, now, holding)
        spent(config, rec, p, now)
    return out
