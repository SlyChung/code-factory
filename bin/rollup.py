#!/usr/bin/env python3
"""V20 (K1): one release, one walk, one window. What the install of a whole release adds to a point release's: one
manifest that carries the point releases' manifests (`carries`), the types it retires and the hooks each crew
repository ends with, each read back by `factory verify`; and the plan's lines for this factory: each agent's new files,
each order in flight and what it becomes, each repository whose hook changes, each setting a point release retired or
reads differently, and each agent's first job after `factory up`.
"""
import os

RETIRED_OK = "  ok   retired    %s (%s): no agent of the type runs"
RETIRED_NONE = "  ok   retired    %s: none in factory.toml"


def carriers(releases, manifest_of):
    """{a release in the walk whose manifest another release in the walk carries: the release that carries it}. A whole
    release's manifest gives the state each type ends in after the point releases it names, so their own manifests are
    not read again: one list, never two of the same change (V20, K1)."""
    out = {}
    for r in releases:
        manifest = manifest_of(r) or {}
        for carried in manifest.get("carries") or []:
            if carried in releases and carried != r:
                out[carried] = r
    return out


def carried_whole(releases, manifest_of, current):
    """v20.1 (K5): {a release in the walk whose manifest carries others: each release its `carries` names that is newer
    than the factory's release and older than the carrier, whether the walk holds it or not}. The walk comes from tags,
    so a release whose tag is missing is not in it, yet its changes come in with its carrier's: the plan and the vault's
    letter name it all the same. A factory with no release yet names none, as before."""
    import fleetkit
    if not fleetkit.RELEASE.match(current or ""):
        return {}
    out = {}
    for r in releases:
        whole = [c for c in (manifest_of(r) or {}).get("carries") or []
                 if fleetkit.RELEASE.match(c) and fleetkit.number(current) < fleetkit.number(c) < fleetkit.number(r)]
        if whole:
            out[r] = sorted(set(whole), key=fleetkit.number)
    return out


def installed(releases, whole):
    """v20.1 (K5): every release the install brings, in order: the walk's, and those its manifests carry. -> (list,
    {a carried release the walk does not hold: its carrier})."""
    import fleetkit
    extra = {}
    for carrier, rs in whole.items():
        for r in rs:
            if r not in releases:
                extra.setdefault(r, carrier)
    return sorted(set(releases) | set(extra), key=fleetkit.number), extra


def carries_lines(whole):
    """The plan's line for each carrying manifest: its whole list (v20.1, K5), not only the part the walk holds."""
    return ["upgrades/%s.toml carries %s: their changes are read from it, as one list" % (carrier, ", ".join(rs))
            for carrier, rs in sorted(whole.items())]


def new_files_lines(config, changes, agents=None):
    """Each agent's files the install brings that are not there yet: a change whose path is missing. -> lines."""
    by = {}
    for c in changes:
        if os.path.exists(c["path"]):
            continue
        by.setdefault(c["agent"], [])
        if c["path"] not in by[c["agent"]]:
            by[c["agent"]].append(c["path"])
    out = []
    every = agents if agents is not None else config.agents
    for stem in sorted(by):
        a = every.get(stem) or {}
        base = config.at_root(a.get("dir", stem))
        rels = [os.path.relpath(p, base) if (p + os.sep).startswith(base + os.sep) else p for p in by[stem]]
        out.append("new files for %s (%s): %s" % (a.get("type", "?"), stem, ", ".join(rels)))
    return out


def flight_lines(floor_orders, record):
    """Each order in flight at the install, at its stage, and the status the conversion gives it."""
    if not floor_orders:
        return []
    out = ["each order in flight, and what it becomes:"]
    for number, fo in sorted(floor_orders.items(), key=lambda kv: kv[0]):
        o = (record.orders if record is not None else {}).get(number) or {}
        out.append("  %-8s %-10s %-10s %s -> %s" % (number, fo.get("task") or "-", fo.get("trade") or "-",
                                                    fo.get("stage") or "unplaced", o.get("status") or "as it stands"))
    return out


def repository_lines(repos, current_of, ours):
    """Each crew repository whose hook path changes: where it points now, and the trigger's folder."""
    return ["  %s: core.hooksPath %s -> %s" % (repo, current_of(repo) or "unset", ours)
            for repo, _ in repos if current_of(repo) != ours]


def settings_lines(config):
    """Every setting this factory gives that a point release retired, renamed or reads differently, each with what
    happens to it: the retired types' settings (factory_config, v19.3) and those a list-working type no longer reads
    (fleetcheck.check_ignored, v19.2)."""
    lines = ["ignored: " + line for line in getattr(config, "retired_lines", [])]
    try:                                    # the first-day faults brief (K8): a retired table, its letters, what to do
        import fleetmail
        for stem, kind, box, n in fleetmail.retired_waiting(config):
            lines.append("agents.%s: the retired %s still has a table in factory.toml; %s" % (
                stem, kind, "%s wait in %s/: `%s` files them to the vault, then delete the table" % (
                    fleetmail.letters_words(n), box, fleetmail.RETIRED_SWEEP) if n else "its mailbox is empty: delete the table"))
    except Exception as problem:            # the plan never stops on it
        lines.append("retired mailboxes cannot be read (%s: %s)" % (type(problem).__name__, problem))
    try:
        import fleetcheck
        lines += ["ignored: " + line for _, line in fleetcheck.check_ignored(config)]
    except Exception as problem:            # the plan never stops on it
        lines.append("cannot be read (%s: %s)" % (type(problem).__name__, problem))
    if not lines:
        return ["settings a point release retired, renamed or reads differently: none in factory.toml"]
    return ["settings a point release retired, renamed or reads differently:"] + ["  " + l for l in lines]


def _mail_job(config, stem, kind):
    """The letter the loop would make this agent's first mail order of (theloop.mail_orders' filter), or None."""
    import theloop
    folder = os.path.join(config.correspondence, config.mailbox(stem))
    names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
    for name in names:
        path = os.path.join(folder, name)
        if kind == "millwright":
            return "issue order for %s/%s" % (config.mailbox(stem), name)
        change = kind == "vault" and theloop.change_order(path)
        if not change and theloop.letter_sender(path) in ("factory", "kit"):
            continue
        if not change and theloop.asks_nothing(path):
            continue
        return "%s order for %s/%s" % ("change" if change else "mail", config.mailbox(stem), name)
    return None


def first_jobs(config, record, planner_found=None, window=False):
    """{stem: what its first job after `factory up` will be}, from the record as the install leaves it, in the order the
    kit gives them (V20, K2, the day): an order the board takes as new opens on its agent's list at the kit's first pass
    (board.settle) unless what it waits for holds it; the vault's chore order is made at once, before its mail waits
    watch.mail_minutes; the planner's first job is the first of its own list (floor.record_jobs)."""
    import board
    import floor
    import theloop
    out = {}
    for stem, a in sorted(config.agents.items()):
        kind = a["type"]
        job = None
        if record is not None and kind in theloop.LIST_TYPES:
            work = [o for o in theloop.work_on_list(config, record, stem)]
            opening = [o for o in sorted(record.orders.values(), key=lambda o: floor.number_of(o["id"]) or 0)
                       if o.get("agent") == stem and o.get("status") == "new" and not board.unresolved(record, o)]
            if work:
                o = work[0]
                job = "%s %s (%s)%s" % (o["id"], o["status"], o.get("task") or o.get("kind") or "-",
                                        "; %d more on its list" % (len(work) - 1) if len(work) > 1 else "")
            elif opening:
                job = "%s opens on the kit's first pass (%s)" % (opening[0]["id"], opening[0].get("task") or "-")
        if job is None and kind == "vault" and record is not None:
            chores = _vault_chores(record)
            if chores:
                job = "chore order for %s" % chores[0]
        if job is None and kind == "millwright" and window:
            job = "the update window: one list, then `factory window check`"
        if job is None and kind in theloop.LIST_TYPES:
            job = _mail_job(config, stem, kind)
        if job is None and kind == "planner" and planner_found:
            jobs = []
            if record is not None:
                jobs = floor.record_jobs(record, stem, planner_found.get("phases") or [])
            if jobs:
                j = jobs[0]
                job = ("plan phase %s" % j["phase"] if j["kind"] == "phase" else
                       "the replacement of %s" % j["order"] if j["kind"] == "stuck" else
                       "the answer to %s" % j["question"] if j["kind"] == "question" else
                       "the orders for %s (an `order` gap)%s" % (j["task"], "; %d more" % (len(jobs) - 1)
                                                                 if len(jobs) > 1 else ""))
            elif planner_found.get("phases"):
                job = "plan phase %s" % planner_found["phases"][0]
            elif planner_found.get("gaps"):
                job = "the orders for %s (an `order` gap)%s" % (
                    planner_found["gaps"][0], "; %d more" % (len(planner_found["gaps"]) - 1)
                    if len(planner_found["gaps"]) > 1 else "")
        out[stem] = job or "none yet: it is started when a job comes"
    return out


def _vault_chores(record):
    """The working goal's chores of the vault's, open or claimed, with no order: each one the loop's first pass makes
    an order of (theloop.vault_orders)."""
    import board
    import floor
    carried = floor.carried_goals(record)
    have = {o.get("task") for o in record.orders.values() if o.get("status") != "withdrawn"}
    out = []
    for tid, t in sorted(record.tasks.items()):
        f = t.get("front") or {}
        if f.get("type") == "chore" and f.get("component") == "vault" and f.get("state") in ("open", "claimed"):
            goal = (record.goals.get(carried.get(tid) or board._goal_of(t)) or {}).get("front") or {}
            if goal.get("state") == "working" and tid not in have:
                out.append(tid)
    return out


def first_job_lines(jobs):
    return ["each agent's first job after `factory up`:"] + ["  %-12s first job: %s" % (s, j)
                                                             for s, j in sorted(jobs.items())]


# ---------------------------------------------------------------- verify's read-back of what a whole release ends in

def retired_read_back(config, manifest, running):
    """Each type the manifest retires: no agent of it in config.agents (its table read as retired), no session of it up.
    -> (lines, failures). running(stem) -> whether its session is up."""
    lines, failures = [], []
    for r in manifest.get("retired") or []:
        kind = r.get("type") if isinstance(r, dict) else None
        if not kind:
            continue
        live = [s for s, a in config.agents.items() if a["type"] == kind]
        old = sorted(s for s, a in getattr(config, "retired", {}).items() if a.get("type") == kind)
        up = [s for s in old if running(s)]
        if live:
            lines.append("  FAIL retired    %s: %s still read as an agent  -> the owner: the kit reads its table as "
                         "retired; report it to the kit (`issues`)" % (kind, ", ".join(live)))
            failures.append("retired %s" % kind)
        elif up:
            lines.append("  FAIL retired    %s (%s): its session is up  -> the owner: tmux kill-session -t %s"
                         % (kind, ", ".join(up), config.session(up[0])))
            failures.append("retired %s" % kind)
        elif old:
            lines.append(RETIRED_OK % (kind, ", ".join(old)))
        else:
            lines.append(RETIRED_NONE % kind)
    return lines, failures


def repositories_read_back(manifest, repos, ours, current_of, fix):
    """Each crew repository: its hook path the trigger's folder, and each hook the manifest names there. -> (lines,
    failures)."""
    want = (manifest.get("repositories") or {}).get("hooks") or []
    lines, failures = [], []
    if not want:
        return lines, failures
    for repo, _ in repos:
        missing = [h for h in want if not os.path.isfile(os.path.join(ours, h))]
        current = current_of(repo)
        if current != ours or missing:
            why = ("core.hooksPath is %s" % (current or "unset")) if current != ours else "no %s in %s" % (
                ", ".join(missing), ours)
            lines.append("  FAIL repository %s: %s  -> %s" % (repo, why, fix))
            failures.append(repo)
        else:
            lines.append("  ok   repository %s: %s" % (repo, ", ".join(want)))
    return lines, failures
