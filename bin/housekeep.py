#!/usr/bin/env python3
"""v19.4 (K5): a room's housekeeper, bounded by the kit.

    factory housekeep start                 the room's: names the repository to tidy, or says none is due
    factory housekeep done [--fixed "<what>"]... [--behaviour "<path:line why>"]... [--security "<path: what>"]...

`start` is refused while the room has an order on its list, a run open, or a tree not clean. It names one crew
repository of the room's not tidied within housekeeping.every_days (never tidied first, then the longest untidied):
one a housekeeping. It records the run (when it started, the commit it starts from, its deadline: housekeeping.minutes)
and leaves a marker the repository's commit-msg hook reads. `done` records what the housekeeper returned: each
behaviour finding a gap for the planner (a work-order gap), each security finding outside its limits a gap escalated
to the owner at once (Health shows it); neither changes a file. A run past its deadline, at `done` or on the loop's
pass (overdue), is put back: what it changed is stashed, nothing lost and nothing committed.

The record: <tools_dir>/housekeeping/runs.json, {repository: {...the last run}}; the markers:
<tools_dir>/housekeeping/open/<repository with / as ~>, holding the deadline, or `stopped` once the kit
stopped the run past its time (until the next run's start).
"""
import contextlib
import fcntl
import halt
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import names as naming  # noqa: E402

DAY = 86400
LIVE = ("new", "open", "picked", "held", "reported", "confirmed")   # an order on a room's list, or waiting for its verdict
STOPPED = "stopped"         # a stopped run's marker: the commit-msg hook refuses its late housekeeping commit
STASH_MESSAGE = "factory: housekeeping past its time"
USAGE = ('factory housekeep start | factory housekeep done [--fixed "<what>"]... [--behaviour "<path:line why>"]... '
         '[--security "<path: what>"]...')


class Refused(Exception):
    pass


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "housekeeping"))


def open_dir(config):
    """The markers the commit-msg hook reads: one for each repository with a run open, holding its deadline."""
    return os.path.join(folder(config), "open")


def record_name(repo):
    return repo.replace("/", "~")


@contextlib.contextmanager
def _locked(config):
    os.makedirs(open_dir(config), exist_ok=True)
    with open(os.path.join(folder(config), ".lock"), "a") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        path = os.path.join(folder(config), "runs.json")
        try:
            with open(path, encoding="utf-8") as r:
                runs = json.load(r)
        except FileNotFoundError:
            runs = {}
        before = json.dumps(runs, sort_keys=True)
        yield runs
        if json.dumps(runs, sort_keys=True) != before:
            tmp = path + ".%d" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as w:
                json.dump(runs, w, indent=1, sort_keys=True)
            os.replace(tmp, path)


def last_runs(config):
    """{repository: its last run}: started, head, deadline, room, outcome (open, returned, stopped), returned, ended."""
    with _locked(config) as runs:
        return json.loads(json.dumps(runs))


def repositories(config, stem):
    import fleetkit
    return [repo for repo, _, room in fleetkit.crew(config) if room == stem]


def open_run(config, stem):
    """-> (repository, run) of the room's run open, or None."""
    for repo, run in last_runs(config).items():
        if run.get("room") == stem and run.get("outcome") == "open":
            return repo, run
    return None


def _git(repo, *args):
    import copies
    return copies.git(repo, *args)                 # the space's settings may name programs: they get nobody's rights


def _settings(config):
    h = getattr(config, "housekeeping", None) or {}
    return int(h.get("every_days", 7)), int(h.get("minutes", 20))


def start(config, stem, now):
    """-> (repository, why): the repository to tidy, or (None, why none is due). Refused: a run open."""
    every_days, minutes = _settings(config)
    import fleetwatch
    refused = halt.door(config)                   # V20, the halt (H2): housekeeping coming due waits for the resume
    if refused:
        return None, "no housekeeper: " + refused
    if fleetwatch.pace_holds(config, now):        # v19.6 (K1): no housekeeping starts in a hold
        return None, "no housekeeper: the factory holds to its pace; housekeeping waits until the hold lifts"
    import restarts
    if restarts.quiet(config):                    # v2.0.0 (part 6, K1): its housekeeper would be refused, and its run's clock go by
        return None, "no housekeeper: the kit is starting the whole factory again; housekeeping waits until it is up"
    if open_run(config, stem):
        raise Refused("housekeep start: %s has a run open; `factory housekeep done` first" % open_run(config, stem)[0])
    import board
    import copies
    import spaces
    rec = board.load(config.vault_dir)
    live = sorted(oid for oid, o in rec.orders.items() if o.get("agent") == stem and o.get("status") in LIVE)
    if live:
        return None, ("no housekeeper: %s on your list is open or waits for its verdict; housekeeping is for a list "
                      "with nothing open" % ", ".join(live))
    last = last_runs(config)
    due = []
    for repo in repositories(config, stem):
        run = last.get(repo)
        if run and run.get("outcome") == "merging":
            continue                               # v2.0.0 (part 3): what it committed is not merged yet, and this record holds it
        if run and halt.elapsed(config, run["started"], now) < every_days * DAY:     # V20, the halt (H4)
            continue
        name = spaces.name_of(config, repo)
        if name and copies.on(config, name) and copies.commit(repo, "refs/heads/" + config.spaces[name]["branch"]) is None:
            continue                               # v2.0.0 (part 3): nothing in it yet
        due.append(((run or {}).get("started", -1), repo))
    if not due:
        return None, "no housekeeper: each of your repositories was tidied within housekeeping.every_days (%d)" % (
            every_days)
    repo = sorted(due)[0][1]
    if not copies.on(config, spaces.name_of(config, repo)) and copies.dirty(repo):       # with copies, the run's is made from the branch
        return None, "no housekeeper: %s is not clean; housekeeping starts from a clean tree" % repo
    import places
    import seats
    none = seats.no_place(config, stem, now) if places.enabled(config) else None
    if none:                                      # v2.0.0 (part 4, K3): the run's clock would go by while its housekeeper waits
        return None, "no housekeeper: no place is free for it (%s); you are in line, and told when one is" % none
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    try:
        own = _own_copy(config, repo, now)         # v2.0.0 (part 3, K1): the space's folder is the kit's alone
    except Exception:
        if places.enabled(config):
            seats.give_up(config, stem)
        raise
    head = own.get("head", head)
    deadline = now + minutes * 60
    with _locked(config) as runs:
        runs[repo] = {"room": stem, "started": now, "head": head, "deadline": deadline, "outcome": "open",
                      "returned": None, "ended": None, **own}
    marker = os.path.join(open_dir(config), record_name(repo))
    with open(marker + ".tmp", "w") as h:
        h.write("%d\n" % deadline)
    os.replace(marker + ".tmp", marker)
    return repo, "housekeeper: %s, from %s, until %s (housekeeping.minutes, %d)" % (
        "%s, in its own copy %s" % (repo, own["copy"]) if own else repo, head[:12], time.strftime("%H:%M", time.localtime(deadline)), minutes)


def _own_copy(config, repo, now):
    """The copy a run works in, where the space's orders have copies: {"copy": its folder, "space", "branch"}, or {}."""
    import copies
    import spaces
    name = spaces.name_of(config, repo)
    if name is None or not copies.on(config, name):
        return {}
    s, branch = config.spaces[name], "housekeeping-" + time.strftime("%Y%m%d-%H%M%S", time.gmtime(now))
    base = copies.commit(s["dir"], "refs/heads/" + s["branch"])
    if base is None:
        raise Refused("housekeep start: %s has no commit on its branch %s" % (name, s["branch"]))
    c = {"space": name, "name": branch, "base": base, "slot": copies.tidying_slot(config, name)}
    with copies.lock(config):
        try:
            copies._add(s, copies.path(config, {"copy": c}), c)
        except copies.Refused as problem:
            raise Refused("housekeep start: %s" % problem)
    return {"copy": copies.path(config, {"copy": c}), "space": name, "branch": branch, "slot": c["slot"], "head": base}


def as_order(run):
    """A run that worked in a copy, as copies.py and merging.py read an order."""
    return {"id": run["branch"], "status": "confirmed", "agent": run["room"], "since": run.get("ended"), "report": {"commit": run.get("commit")},
            "copy": {"space": run["space"], "name": run["branch"], "base": run["head"], "slot": run["slot"]}}


def to_merge(config, space):
    """The runs recorded whose commit the kit has still to merge there: [(repository, run)]."""
    return [(repo, run) for repo, run in sorted(last_runs(config).items()) if run.get("outcome") == "merging" and run.get("space") == space]


def merged(config, repo, now, why=None):
    """The kit has merged a run's commit, or will not: why."""
    import copies
    with _locked(config) as runs:
        run = runs[repo] = dict(runs[repo], outcome="returned", **({"not_merged": why, "untold": why} if why else {}))
    said = copies.take_away(config, as_order(run))
    if not why:
        with contextlib.suppress(OSError):
            os.remove(copies.merge_log(config, as_order(run)))
    if why and said:
        with _locked(config) as runs:
            runs[repo] = dict(runs[repo], untold="%s; %s" % (why, said))


def tell_not_merged(config, now):
    """The watcher's: Health says of each run what the kit did not merge. The merges' own process writes no finding: the watcher rewrites them."""
    import floor
    for repo, run in last_runs(config).items():
        if run.get("untold"):
            floor.find(config, "housekeeping " + repo, "what housekeeping committed in %s is not merged: %s" % (repo, run["untold"]), now,
                       cause={"kind": "housekeeping", "until": now + DAY})
            with _locked(config) as runs:
                if (runs.get(repo) or {}).get("untold") == run["untold"]:
                    runs[repo] = {k: v for k, v in runs[repo].items() if k != "untold"}


def _put_back(repo):
    """What a run changed, stashed: nothing lost, nothing committed. -> the words for Health: nothing changed,
    stashed, or not put back (the review of #46, 9: git's own refusal, a locked index, is said, never "stashed")."""
    import copies
    if not copies.dirty(repo):
        return "nothing changed"
    r = _git(repo, "stash", "push", "--include-untracked", "-m", STASH_MESSAGE)
    if r.returncode or copies.dirty(repo):
        why = " ".join((r.stderr or r.stdout or "git stash exit %d" % r.returncode).split())[:200]
        return "what it changed is not put back (git stash: %s): it is still in the tree, nothing committed" % why
    return "what it changed stashed (`git stash list` there), nothing committed"


def _close(config, repo, outcome, now, returned=None):
    with _locked(config) as runs:
        runs[repo] = dict(runs[repo], outcome=outcome, ended=now, returned=returned)
    with contextlib.suppress(FileNotFoundError):
        os.remove(os.path.join(open_dir(config), record_name(repo)))


def _stopped(config, repo, now):
    import board
    import floor
    room = (last_runs(config).get(repo) or {}).get("room")
    picked = sorted(oid for oid, o in board.load(config.vault_dir).orders.items()
                    if o.get("agent") == room and o.get("status") == "picked")
    run = last_runs(config).get(repo) or {}
    outcome = "stopped"
    if run.get("copy"):
        import copies
        there, newest = os.path.isdir(run["copy"]), copies.commit(repo, "refs/heads/" + run["branch"])
        if there:
            copies.unhide(run["copy"])
        said = _put_back(run["copy"]) if there else "its copy %s was gone, with whatever was not committed there" % run["copy"]
        if newest not in (None, run["head"]):         # committed in its time (the commit-msg hook), so merged as any
            if "not put back" in said:                # its merge cleans the copy: what is left there is kept beside it
                said = "what it changed since its commit could not be stashed, and is in %s" % copies.set_aside(run["copy"], now)
            outcome, said = "merging", said.removesuffix(", nothing committed") + "; what it committed is merged"
            with _locked(config) as runs:
                runs[repo] = dict(runs[repo], commit=newest)
        elif "not put back" not in said:
            left = copies.take_away(config, as_order(run))
            said += "; " + left if left else ""
    elif picked:                                  # the second review of #46 (3): the tree holds an order's work too
        said = "the tree left as it is: %s is picked there, so nothing is stashed" % ", ".join(picked)
    else:
        said = _put_back(repo)
    _close(config, repo, outcome, now)
    marker = os.path.join(open_dir(config), record_name(repo))    # the review of #46 (5): a late commit is refused
    with open(marker + ".tmp", "w") as h:
        h.write(STOPPED + "\n")
    os.replace(marker + ".tmp", marker)
    floor.find(config, "housekeeping " + repo, "housekeeping in %s ran past housekeeping.minutes: stopped, %s" % (
        repo, said), now, cause={"kind": "housekeeping", "until": now + DAY})


def _phase(rec):
    """The phase a housekeeping gap is filed under: the lowest of the goals'; None with no goal phased."""
    phases = [str(g.get("front", {}).get("phase") or "") for g in rec.goals.values()]
    phases = sorted((p for p in phases if p), key=naming.phase_key)
    return phases[0] if phases else None


def done(config, stem, now, fixed=(), behaviour=(), security=()):
    """Records what the housekeeper returned; a run past its time is put back. -> the gaps filed."""
    import board
    run = open_run(config, stem)
    if not run:
        raise Refused("housekeep done: %s has no run open; `factory housekeep start` names one" % stem)
    repo, r = run
    if past_time(config, r, now):
        _stopped(config, repo, now)
        return []
    if r.get("copy"):                              # v2.0.0 (part 3): what it did not commit is no part of it, and is not lost either
        import copies
        copies.unhide(r["copy"])
        left = copies.dirty(r["copy"]).split("\n")[0]
        if left:
            raise Refused("housekeep done: %s holds what is not committed (%s): only what is committed there is merged. Commit it, or put it "
                          "back, then record the run again" % (r["copy"], left))
    filed = []
    for words, security_finding in [(w, False) for w in behaviour] + [(w, True) for w in security]:
        words = " ".join(str(words).split())
        if not words:
            continue
        kind = "security" if security_finding else "behaviour"

        def make(rec, words=words, kind=kind, security_finding=security_finding):
            g = {"id": board._next(rec, "gaps", phase=_phase(rec)), "phase": _phase(rec),
                 "level": "task" if security_finding else "order", "kind": "other",
                 "missing": "%s, housekeeping in %s: %s" % (kind, repo, words), "holds": [], "opened": now,
                 "closed": None, "housekeeping": repo}
            if security_finding:
                g["escalated"] = now               # quarantined: the owner's at once, nothing deleted or rewritten
                g["escalated_why"] = ("a security finding of housekeeping in %s, outside the housekeeper's limits: "
                                      "quarantined, nothing changed" % repo)
            return g
        filed.append(board.add(config.vault_dir, "gaps", make, stem, now, why="housekeeping")["id"])
    if r.get("copy"):                              # v2.0.0 (part 3, K2): the kit merges what the room committed there
        import copies
        newest = copies.commit(r["copy"], "refs/heads/" + r["branch"])
        with _locked(config) as runs:
            runs[repo] = dict(runs[repo], commit=newest)
    _close(config, repo, "merging" if r.get("copy") and newest not in (None, r["head"]) else "returned", now, {"fixed": [" ".join(str(f).split()) for f in fixed],
                                           "behaviour": list(behaviour), "security": list(security), "gaps": filed})
    if r.get("copy") and newest in (None, r["head"]):
        copies.take_away(config, as_order(r))
    return filed


def past_time(config, run, now):
    """V20, the halt (H4): a run is past housekeeping.minutes on elapsed time, the halts left out. Its limit is its
    deadline less its start, less what a resume moved the deadline by (`halted`)."""
    limit = run["deadline"] - run["started"] - (run.get("halted") or 0)
    return halt.elapsed(config, run["started"], now) > limit


def resumed(config, since, now):
    """At the resume: each run open moves its deadline by the halt's time since it started, in the record (the fence
    reads it) and in its marker (the commit-msg hook reads it), so all three agree on the time left. -> [repository]."""
    moved = []
    with _locked(config) as runs:
        for repo, run in sorted(runs.items()):
            if run.get("outcome") != "open" or not isinstance(run.get("deadline"), (int, float)):
                continue
            by = now - max(since, run.get("started") or since)
            if by <= 0:
                continue
            runs[repo] = dict(run, deadline=run["deadline"] + by, halted=(run.get("halted") or 0) + by)
            moved.append((repo, runs[repo]["deadline"]))
    for repo, deadline in moved:
        marker = os.path.join(open_dir(config), record_name(repo))
        try:
            with open(marker, encoding="utf-8") as h:
                if h.read().strip() == STOPPED:
                    continue
        except FileNotFoundError:
            continue
        with open(marker + ".tmp", "w") as h:
            h.write("%d\n" % deadline)
        os.replace(marker + ".tmp", marker)
    return [repo for repo, _ in moved]


def overdue(config, now):
    """The loop's pass: each run past its deadline, put back and closed. -> [(repository, room)]"""
    out = []
    for repo, run in sorted(last_runs(config).items()):
        if run.get("outcome") == "open" and past_time(config, run, now):
            _stopped(config, repo, now)
            out.append((repo, run.get("room")))
    return out


def _options(args):
    found = {"fixed": [], "behaviour": [], "security": []}
    rest = []
    i = 0
    while i < len(args):
        name = args[i][2:] if args[i].startswith("--") else None
        if name in found:
            if i + 1 >= len(args):
                raise Refused("housekeep done: --%s takes one value\n%s" % (name, USAGE))
            found[name].append(args[i + 1])
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return rest, found


def body(config, argv, who, now=None):
    now = int(time.time()) if now is None else now
    if argv[:1] == ["start"] and len(argv) == 1:
        repo, why = start(config, who, now)
        print(why)
        return 0
    if argv[:1] == ["done"]:
        rest, found = _options(argv[1:])
        if rest:
            raise Refused(USAGE)
        gaps = done(config, who, now, **found)
        print("housekeeping recorded%s" % (": filed " + ", ".join(gaps) if gaps else ""))
        return 0
    raise Refused(USAGE)


def housekeep_body(argv, ctx):
    """`factory housekeep`, through the guard every fleet command shares: a room's, in its own session."""
    import board
    import fleetlib
    config = fleetlib.config()
    try:
        who, kind = board.caller(config)
        if kind != "room":
            raise Refused("`factory housekeep` is a room's: it runs in a room's own session")
        body(config, argv, who)
    except (Refused, board.Refused, board.Unreadable) as problem:
        fleetlib.refuse(str(problem))
