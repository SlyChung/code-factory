"""heldtasks.py -- the first-day faults brief (K4): no task is left that nothing can move. Standard library only.

Before the record (v19.1) the floor's `holds_pass` released a held task once nothing held it. In a converted vault the
floor reads no letters, so that pass no longer runs, and a task carried into the record as held, with no order, stayed
held after what held it was answered or ran: only the owner's `factory board set` moved it. Here, at each of the
floor's passes in a converted vault:

  - a held task with no work order is read as the Board reads it (taskholds: a letter owed a reply, a run request
    waiting); while one holds it, its `holds` are kept as the files' links;
  - once none does it is released: open, with a `released` day, on the unplanned board for the planner (a task without
    orders: it closes it or writes its order); or, when everything that held it was the owner's run requests and each
    ran with exit 0, proposed done through one check order on the inspector's list (`kind: met`, already reported,
    as the kit writes for a task whose requirements are all met), for the inspector to rule as any task.

`stuck(config)` names the tasks no command of an agent or the kit can move, for `factory check`. Each change is the
record's own and is made once: a pass run again (the install's catch-up runs it) changes nothing.
"""
import datetime
import os


def _day(now, fmt="%Y-%m-%d"):
    return datetime.datetime.fromtimestamp(now, datetime.timezone.utc).strftime(fmt)


def _bare(link):
    return str(link).strip().strip("[]")


def candidates(rec):
    """The tasks this reads: held, with no work order, not the vault's."""
    import board
    return [tid for tid in sorted(rec.tasks)
            if rec.tasks[tid]["front"].get("state") == "held" and not board.task_orders(rec, tid)
            and rec.tasks[tid]["front"].get("component") != "vault"]


def holding(config, rec, tid, owed, waiting):
    """-> the links of what holds tid now, as the Board reads them."""
    import taskholds
    found = taskholds.holds(tid, "held", owed, waiting, config.owner_mailbox, list(config.agents))
    links = taskholds.names(taskholds.for_state(found, config.correspondence))
    # fails closed: a letter naming the task at the top of the owner's mailbox holds it, whoever sent it (the Board
    # reads one from a retired agent as no agent's, never owed: not a reason to release)
    import floor
    import mailnames
    for name, _ in floor.letters_in(os.path.join(config.correspondence, config.owner_mailbox)):
        link = "[[%s]]" % name[:-3]
        if (mailnames.parse(name) or {}).get("task") == tid and link not in links:
            links.append(link)
    # a run request the console has claimed (moved to runs/running/) is no longer in the queue the Board reads, but it
    # holds the task until its verdict is written: released now, its exit 0 would never be read. Read by the task its
    # name carries (one filed and claimed between two passes was never in holds) and by the links the task keeps.
    import fleetruns
    for name in claimed(config):
        link = "[[%s]]" % name
        if (mailnames.parse(name + ".md") or {}).get("task") == tid and link not in links:
            links.append(link)
    for h in rec.tasks[tid]["front"].get("holds") or []:
        link = "[[%s]]" % _bare(h)
        if link not in links and fleetruns.state_of(config, _bare(h))[0] in ("waiting", "running"):
            links.append(link)
    return links


def claimed(config):
    """-> the ids of the run requests in runs/running/: being run, or left there by a run that stopped short."""
    import fleetruns
    folder = fleetruns.running_dir(config)
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return sorted(n[:-3] for n in names if n.endswith(".md") and os.path.isfile(os.path.join(folder, n)))


ORDER_REFUSED = "nothing holds it and"   # words of the finding for a refused check order (drop_refused finds them)


def refused(f, tid=None):
    """Whether finding f is the one for a refused check order (of tid, when named)."""
    if not isinstance(f, dict) or not isinstance(f.get("cause"), dict):     # an older or hand-edited finding
        return False
    task = f["cause"].get("task")
    return (f.get("letter") == "holds" and ORDER_REFUSED in (f.get("what") or "") and task is not None
            and (tid is None or task == tid))


def drop_refused(config, tid):
    """The finding for tid's refused check order, dropped once the task is held on something again. A findings file
    that cannot be written leaves it for the next pass: never a reason to stop releasing the other tasks."""
    import floor
    have = floor.findings(config)
    keep = [f for f in have if not refused(f, tid)]
    if len(keep) != len(have):
        try:
            floor.write_findings(config, keep)
        except OSError:
            pass


LEFT_HOURS = 24     # the review of #52: a request in runs/running/ this long is named by `factory check` as maybe left


def ran_clean(config, had):
    """-> the run requests that held the task, when each link was one and each ran with exit 0; else []."""
    import fleetruns
    runs = [_bare(h) for h in had]
    if not runs or any(fleetruns.state_of(config, r)[0] is None for r in runs):
        return []
    return runs if all(fleetruns.after_state(config, r)[1] is None for r in runs) else []


def release_pass(config, now):
    """-> [(task, what)]: each held, orderless task's holds read again; released once none holds it."""
    import board
    import taskholds
    rec = board.load(config.vault_dir)
    tasks = candidates(rec)
    if not tasks:
        return []
    owed, waiting = taskholds.inputs(config, now)
    import floor
    retried = {f["cause"]["task"] for f in floor.findings(config) if refused(f)}     # read once a pass
    out = []
    for tid in tasks:
        try:
            out += _release_one(config, rec, tid, owed, waiting, retried, now)
        except (board.Refused, board.Unreadable, OSError) as problem:     # this task only: the others go on
            try:
                floor.find(config, "holds", "%s: the kit could not change this held task (%s): it stays as it is, and "
                           "the next pass tries again" % (tid, problem), now,
                           cause={"kind": "task", "task": tid, "state": "held"})
            except OSError:                                  # the findings file too: named at the next pass
                pass
            out.append((tid, "not changed: %s" % type(problem).__name__))
    return out


def _release_one(config, rec, tid, owed, waiting, retried, now):
    """One held, orderless task's holds read again; released once none holds it. -> [(task, what)]"""
    import board
    import floor
    out = []
    front = rec.tasks[tid]["front"]
    had = list(front.get("holds") or [])
    links = holding(config, rec, tid, owed, waiting)
    if links:
        if tid in retried:                     # held on something again: no order is being retried for it
            drop_refused(config, tid)
        if links != had:
            board.change(config.vault_dir, tid, {"holds": links, "log": "%s held on %s" % (
                _day(now, "%m-%d"), ", ".join(_bare(l) for l in links))}, who="kit", now=now)
            out.append((tid, "held on %s" % ", ".join(_bare(l) for l in links)))
        return out
    runs = ran_clean(config, had)
    inspector = getattr(config, "inspector", None)
    done = bool(runs and inspector)
    oid = None
    if done:          # the check order first: if it cannot be written, the task stays held and the next pass tries
        reqs = board.requirements(rec.tasks[tid])
        place = "the owner's run %s, which ran with exit 0" % ", ".join(runs)
        try:
            oid = board.add_order(config.vault_dir, tid, inspector, now, who="kit", covers=[r["id"] for r in reqs],
                                  extra={"kind": "met", "status": "reported",
                                         "report": {"met": {r["id"]: place for r in reqs}, "ran": runs}})
        except (board.Refused, board.Unreadable, OSError) as problem:  # held, named, tried next pass
            try:
                floor.find(config, "holds", "%s: %s %s ran with exit 0, but its check order for %s could not be "
                           "written (%s): it stays held, and the next pass tries again" % (
                               tid, ORDER_REFUSED, ", ".join(runs), inspector, problem), now,
                           cause={"kind": "task", "task": tid, "state": "held"})
            except OSError:                              # the findings file too: named at the next pass
                pass
            out.append((tid, "not released: its check order could not be written"))
            return out
    board.change(config.vault_dir, tid, {
        "state": "proposed done" if done else "open", "holds": [], "released": _day(now),
        "log": "%s released: nothing holds it%s" % (_day(now, "%m-%d"), (
            "; %s ran with exit 0, proposed done" % ", ".join(runs)) if done else "")}, who="kit", now=now,
        _derived=done)                      # with its check order written, its state is the order's
    if done:
        out.append((tid, "released: proposed done, check order %s for %s" % (oid, inspector)))
    else:
        out.append((tid, "released: open, with no order (on the unplanned board)"))
    return out


def stuck(config, now=None):
    """`factory check`: -> [(task, why)] for each task no command of an agent or the kit can move: held with no order
    and nothing holding it (the floor's pass releases it: named while it has not), or held on what no longer exists;
    proposed done with no order, which nobody rules."""
    import board
    import time
    import taskholds
    rec = board.load(config.vault_dir)
    out = []
    tasks = candidates(rec)
    if tasks:
        owed, waiting = taskholds.inputs(config, now or time.time())
        import fleetruns
        folder = fleetruns.running_dir(config)
        for tid in tasks:
            links = holding(config, rec, tid, owed, waiting)
            if not links:
                had = rec.tasks[tid]["front"].get("holds") or []
                out.append((tid, "held with no order and nothing holding it%s: no agent's command moves it; the "
                                 "floor's next pass releases it" % (
                                     " (it names %s)" % ", ".join(_bare(h) for h in had) if had else "")))
                continue
            left = []            # the review of #52: held only on requests in runs/running/ for over LEFT_HOURS
            for link in links:
                path = os.path.join(folder, _bare(link) + ".md")
                try:             # ctime: the claim is a rename, which keeps the filing mtime and stamps ctime
                    st = os.lstat(path)
                    old = (now or time.time()) - max(st.st_mtime, st.st_ctime) > LEFT_HOURS * 3600
                except OSError:
                    old = False
                if not old:
                    break
                left.append(_bare(link))
            else:
                out.append((tid, "held only on %s, in %s for over %d h: being run, or a run that stopped short left "
                                 "it there; move it back into the queue to run it again" % (
                                     ", ".join(left), folder, LEFT_HOURS)))
    for tid in sorted(rec.tasks):
        t = rec.tasks[tid]["front"]
        if t.get("state") == "proposed done" and not board.task_orders(rec, tid):
            out.append((tid, "proposed done with no order: nothing for the inspector to rule; the planner writes its "
                             "order, or the owner sets it"))
    return out
