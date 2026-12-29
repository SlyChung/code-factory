#!/usr/bin/env python3
"""v19.4 (K5): a trade's housekeeper, bounded by the kit.

    factory housekeep start                 the trade's: names the repository to tidy, or says none is due
    factory housekeep done [--fixed "<what>"]... [--behaviour "<path:line why>"]... [--security "<path: what>"]...

`start` is refused while the trade has an order on its list, a run open, or a tree not clean. It names one crew
repository of the trade's not tidied within housekeeping.every_days (never tidied first, then the longest untidied):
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
LIVE = ("new", "open", "picked", "held", "reported")   # an order on a trade's list, or waiting for its verdict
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
    """{repository: its last run}: started, head, deadline, trade, outcome (open, returned, stopped), returned, ended."""
    with _locked(config) as runs:
        return json.loads(json.dumps(runs))


def repositories(config, stem):
    import fleetkit
    return [repo for repo, _, trade in fleetkit.crew(config) if trade == stem]


def open_run(config, stem):
    """-> (repository, run) of the trade's run open, or None."""
    for repo, run in last_runs(config).items():
        if run.get("trade") == stem and run.get("outcome") == "open":
            return repo, run
    return None


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)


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
    if open_run(config, stem):
        raise Refused("housekeep start: %s has a run open; `factory housekeep done` first" % open_run(config, stem)[0])
    import board
    rec = board.load(config.vault_dir)
    live = sorted(oid for oid, o in rec.orders.items() if o.get("agent") == stem and o.get("status") in LIVE)
    if live:
        return None, ("no housekeeper: %s on your list is open or waits for its verdict; housekeeping is for a list "
                      "with nothing open" % ", ".join(live))
    last = last_runs(config)
    due = []
    for repo in repositories(config, stem):
        run = last.get(repo)
        if run and halt.elapsed(config, run["started"], now) < every_days * DAY:     # V20, the halt (H4)
            continue
        due.append(((run or {}).get("started", -1), repo))
    if not due:
        return None, "no housekeeper: each of your repositories was tidied within housekeeping.every_days (%d)" % (
            every_days)
    repo = sorted(due)[0][1]
    if _git(repo, "status", "--porcelain").stdout.strip():
        return None, "no housekeeper: %s is not clean; housekeeping starts from a clean tree" % repo
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    deadline = now + minutes * 60
    with _locked(config) as runs:
        runs[repo] = {"trade": stem, "started": now, "head": head, "deadline": deadline, "outcome": "open",
                      "returned": None, "ended": None}
    marker = os.path.join(open_dir(config), record_name(repo))
    with open(marker + ".tmp", "w") as h:
        h.write("%d\n" % deadline)
    os.replace(marker + ".tmp", marker)
    return repo, "housekeeper: %s, from %s, until %s (housekeeping.minutes, %d)" % (
        repo, head[:12], time.strftime("%H:%M", time.localtime(deadline)), minutes)


def _put_back(repo):
    """What a run changed, stashed: nothing lost, nothing committed. -> the words for Health: nothing changed,
    stashed, or not put back (the review of #46, 9: git's own refusal, a locked index, is said, never "stashed")."""
    if not _git(repo, "status", "--porcelain").stdout.strip():
        return "nothing changed"
    r = _git(repo, "stash", "push", "--include-untracked", "-m", STASH_MESSAGE)
    if r.returncode or _git(repo, "status", "--porcelain").stdout.strip():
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
    trade = (last_runs(config).get(repo) or {}).get("trade")
    picked = sorted(oid for oid, o in board.load(config.vault_dir).orders.items()
                    if o.get("agent") == trade and o.get("status") == "picked")
    if picked:                                    # the second review of #46 (3): the tree holds an order's work too
        said = "the tree left as it is: %s is picked there, so nothing is stashed" % ", ".join(picked)
    else:
        said = _put_back(repo)
    _close(config, repo, "stopped", now)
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
    _close(config, repo, "returned", now, {"fixed": [" ".join(str(f).split()) for f in fixed],
                                           "behaviour": list(behaviour), "security": list(security), "gaps": filed})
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
    """The loop's pass: each run past its deadline, put back and closed. -> [(repository, trade)]"""
    out = []
    for repo, run in sorted(last_runs(config).items()):
        if run.get("outcome") == "open" and past_time(config, run, now):
            _stopped(config, repo, now)
            out.append((repo, run.get("trade")))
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
    """`factory housekeep`, through the guard every fleet command shares: a trade's, in its own session."""
    import board
    import fleetlib
    config = fleetlib.config()
    try:
        who, kind = board.caller(config)
        if kind != "trade":
            raise Refused("`factory housekeep` is a trade's: it runs in a trade's own session")
        body(config, argv, who)
    except (Refused, board.Refused, board.Unreadable) as problem:
        fleetlib.refuse(str(problem))
