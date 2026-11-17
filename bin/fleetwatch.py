"""fleetwatch.py -- v16.8 (K1): `factory watch`, no letter waits on an idle agent. Standard library only. The owner-side
loop v16.7 began with `factory fresh`; `factory up` starts it in its own tmux session. Never the agent, never the
monitor's collector. While the usage gate is shut it pokes no one and restarts no one.

  fresh   every 60 s: v16.7's pass (fleetfresh.pass_once), when fresh.enabled
  mail    every 2 minutes, when watch.mail_enabled. For each agent idle MAIL_IDLE (no tool call, from the monitor's
          lanes, as v16.7 reads them) with its session up: the letters waiting at the top of its mailbox (not its own,
          not handled/) longer than watch.mail_minutes and not poked about in that long get one line through
          fleetagent.poke, "N letters waiting: <slug>", naming the oldest unread letter first (the read hook's first
          reads, <tools_dir>/watch/reads.jsonl), and one line each in <tools_dir>/watch/pokes.jsonl {kind: poke, agent,
          letter, t}. A letter poked about watch.mail_pokes times and still waiting watch.mail_minutes after the last is
          stuck: one line {kind: stuck, agent, letter, t, pokes, since}, Health's red line (the monitor reads
          pokes.jsonl); it is never poked about again. v17.3 (K1): one letter a pass to the vault, from `factory`,
          listing what became stuck; only unread letters count (no first read), none about a closed task, no notice,
          none older than the watcher's first run (watch/started.json): "N unread letters: <slug>".
  open    every 2 minutes, when watch.open_enabled: the board's tasks open (unclaimed) for watch.open_minutes, by their
          notes' file times, poke an idle orchestrator, "open, unclaimed: clock-t45, clock-t46"; again only after
          watch.open_minutes. One line {kind: open, agent, tasks, t}.

    factory watch                        the loop (`factory up` starts it)
    factory watch --once                 one turn of the loop: the fresh, mail and open passes, each outcome printed
    factory watch --once --dry-run       what the fresh pass would do; nothing changes, mail and open not run
"""
import json
import os
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

MAIL_IDLE = 180.0          # seconds without a tool call: idle enough to be poked (the brief's 3 minutes)
MAIL_EVERY = 120.0         # the mail and open passes
FRESH_EVERY = 60.0         # the fresh pass, as v16.7
POKES = os.path.join("watch", "pokes.jsonl")
READS = os.path.join("watch", "reads.jsonl")
STARTED = os.path.join("watch", "started.json")     # v17.3 (K1): when the watcher first ran in this factory
SENDER = "factory"                                  # v17.3 (K1): the watcher's letters are the kit's, never the owner's


def lib():
    import fleetlib
    return fleetlib


def fresh():
    import fleetfresh
    return fleetfresh


def log_path(config, rel=POKES):
    return config.at_root(os.path.join(config.layout["tools_dir"], rel))


def read_log(config):
    out = []
    try:
        with open(log_path(config), encoding="utf-8") as handle:
            for line in handle:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def record(config, entry):
    path = log_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")


def first_reads(config):
    """{(agent, letter)} from the read hook's record (K2); set() when there is none."""
    out = set()
    try:
        with open(log_path(config, READS), encoding="utf-8") as handle:
            for line in handle:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    out.add((r.get("agent"), r.get("letter")))
    except OSError:
        pass
    return out


def gate_is_shut(config, now=None):
    """The usage gate, as the fence reads it: shut unless its state is "ok" (a meter it cannot read is shut)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    try:
        import usage_gate
        g = config.gate
        return usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)["state"] != "ok"
    except Exception:
        return True


def started_at(config, now):
    """v17.3 (K1): when the watcher first ran here (<tools_dir>/watch/started.json), written on its first pass. A letter
    older than that is never poked about or reported: it is the sweep's and Health's."""
    path = log_path(config, STARTED)
    try:
        with open(path, encoding="utf-8") as handle:
            t = json.load(handle).get("t")
        if isinstance(t, (int, float)):
            return float(t)
    except (OSError, ValueError, AttributeError):
        pass
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"t": now}, handle)
    return float(now)


def moved_letters(config):
    """v17.3 (K4): {(mailbox, letter)} that `factory mail sweep --old-names` moved: the first-run cutoff spares them."""
    out = set()
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "mail-sweeps.jsonl")),
                  encoding="utf-8") as handle:
            for line in handle:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("rule") == "old-name":
                    out.add((r.get("mailbox"), r.get("letter")))
    except OSError:
        pass
    return out


def waiting(config, stem, reads=frozenset(), board=None, since=None, moved=frozenset()):
    """[(name, mtime)] of the letters at the top of the agent's mailbox the watcher may poke about, oldest first: not its
    own; v17.3 (K1): not read (no first read on record: a read letter is the agent's to finish and file), about no
    closed task and no notice (bin/mailclosed.py, the drain's and the monitor's test), and not older than the watcher's
    first run (unless the old-name sweep moved it)."""
    import mailclosed
    box = config.mailbox(stem)
    folder = os.path.join(config.correspondence, box)
    out = []
    import mailnames
    prefix = config.mail.get("wo_prefix", "WO")
    for name in fresh().inbox(config, stem):
        named = mailnames.parse(name)
        if name.lower().startswith("readme") or (named is not None and named["sender"] == stem):
            continue                                  # a letter the agent filed itself is not mail to it (the drain's rule)
        if (stem, name) in reads:
            continue
        path = os.path.join(folder, name)
        try:
            t = os.lstat(path).st_mtime
        except OSError:
            continue
        if since is not None and t < since and (box, name) not in moved:
            continue
        hd = mailclosed.head(path)
        if mailclosed.is_notice(hd.get("asking for")):
            continue
        if board is not None and mailclosed.closed(name, hd, board, prefix):
            continue
        out.append((name, t))
    return sorted(out, key=lambda nm: (nm[1], nm[0]))


def slug_of(name):
    """What the letter is about, as its name says it after the date and the sender: `clock-t4-tests-ready`."""
    import mailnames
    named = mailnames.parse(name)
    if named is None:
        return name[:-3]
    return name[:-3][len(named["date"]) + 1 + len(named["sender"]) + 1:]


def idle(lane, now):
    last = (lane or {}).get("last_call")
    return last is not None and now - last >= MAIL_IDLE


def defaults(config, lanes, poke, running, gate_shut, now):
    lanes = fresh().read_lanes(config, now) if lanes is None else lanes
    poke = poke or (lambda stem, line: __import__("fleetagent").poke(config, stem, None, None, line=line))
    running = running or (lambda stem: fresh().is_running(config, stem))
    gate_shut = gate_shut or (lambda: gate_is_shut(config, now))
    return lanes, poke, running, gate_shut


def mail_pass(config, now, lanes=None, poke=None, running=None, gate_shut=None, reads=None, file_letter=None):
    """One mail pass. -> [(stem, outcome)]: "poked: <line>", "stuck: <letter>", or "not: <why>"."""
    w = config.watch
    if not w["mail_enabled"]:
        return []
    lanes, poke, running, gate_shut = defaults(config, lanes, poke, running, gate_shut, now)
    if gate_shut():
        return [("*", "not: the usage gate is shut")]
    reads = first_reads(config) if reads is None else reads
    every, most = w["mail_minutes"] * 60.0, w["mail_pokes"]
    since = started_at(config, now)
    moved = moved_letters(config)
    import mailclosed
    board = mailclosed.board(config.vault_dir)
    newly = []
    log = read_log(config)
    pokes, stuck = {}, set()
    for e in log:
        key = (e.get("agent"), e.get("letter"))
        if e.get("kind") == "poke":
            pokes.setdefault(key, []).append(e.get("t") or 0)
        elif e.get("kind") == "stuck":
            stuck.add(key)
    out = []
    for stem in config.agents:
        letters = waiting(config, stem, reads, board, since, moved)
        due = [(n, t) for n, t in letters if now - t >= every and (stem, n) not in stuck]
        if not due:
            continue
        for n, t in due:                              # poked mail_pokes times and still here: stuck, once
            times = pokes.get((stem, n), [])
            if len(times) >= most and now - max(times) >= every:
                record(config, {"kind": "stuck", "agent": stem, "letter": n, "t": now, "pokes": len(times), "since": t})
                newly.append((stem, n, t, len(times)))
                stuck.add((stem, n))
                out.append((stem, "stuck: %s" % n))
        pokable = [(n, t) for n, t in due if (stem, n) not in stuck and len(pokes.get((stem, n), [])) < most
                   and now - max(pokes.get((stem, n), [0])) >= every]
        if not pokable:
            continue
        if not idle(lanes.get(stem), now):
            out.append((stem, "not: busy" if lanes.get(stem) else "not: no lane in the monitor's history"))
            continue
        if not running(stem):
            out.append((stem, "not: its session is not running"))
            continue
        first = sorted(pokable, key=lambda nt: (nt[1], nt[0]))[0][0]
        line = "%d unread letter%s: %s" % (len(letters), "" if len(letters) == 1 else "s", slug_of(first))
        poke(stem, line)
        for n, _ in pokable:
            record(config, {"kind": "poke", "agent": stem, "letter": n, "t": now})
        out.append((stem, "poked: " + line))
    if newly:
        report_stuck(config, newly, now, file_letter)
    return out


def report_stuck(config, newly, now, file_letter=None):
    """v17.3 (K1): one letter a pass to the vault, from `factory` (never the owner), for its digest's "Mail nobody serves":
    a line per agent and letter newly stuck, its age and its pokes. The vault cannot read <tools_dir>, where the stuck
    lines are, so the letter stays; a pass with nothing newly stuck writes nothing."""
    vault = config.vault_stem
    if not vault or not newly:
        return
    import fleetagent

    def age(since):
        m = int((now - since) // 60)
        return "%d min" % m if m < 120 else "%d h" % (m // 60)
    lines = ["- %s: `%s` · waiting %s · %d pokes" % (stem, name, age(since), n) for stem, name, since, n in newly]
    body = ("Newly stuck: %d letter%s that `factory watch` poked about and that brought no answer; it stops poking "
            "about them. For the digest's \"Mail nobody serves\":\n\n%s"
            % (len(newly), "" if len(newly) == 1 else "s", "\n".join(lines)))
    (file_letter or fleetagent.file_letter)(config, vault, "stuck-letters", "Stuck: %d letter%s nobody has answered"
                                            % (len(newly), "" if len(newly) == 1 else "s"), "awareness, no action", body,
                                            next_free=True, sender=SENDER)


def board_tasks(config):
    """[(task id, state, mtime)] of the board's task notes (Board/Tasks, flat or in a goal's folder)."""
    import vaultnotes as vn
    found = vn.grouped_notes(os.path.join(config.vault_dir, vn.TASKS), vault=config.vault_dir)
    out = []
    for rel, path in (found if isinstance(found, list) else []):
        nid = vn.note_id(rel)
        try:
            with open(path, encoding="utf-8") as handle:
                task = vn.parse_task(handle.read(), nid)
            out.append((nid, task["state"], os.lstat(path).st_mtime))
        except Exception:
            continue
    return out


def open_pass(config, now, lanes=None, poke=None, running=None, gate_shut=None, tasks=None):
    """One open-task pass. -> [(orchestrator, outcome)]."""
    w = config.watch
    orch = next((s for s, a in config.agents.items() if a["type"] == "orchestrator"), None)
    if not w["open_enabled"] or orch is None:
        return []
    lanes, poke, running, gate_shut = defaults(config, lanes, poke, running, gate_shut, now)
    if gate_shut():
        return [("*", "not: the usage gate is shut")]
    every = w["open_minutes"] * 60.0
    due = sorted(t for t, state, at in (board_tasks(config) if tasks is None else tasks)
                 if state == "open" and now - at >= every)
    if not due:
        return []
    last = max([e.get("t") or 0 for e in read_log(config) if e.get("kind") == "open"] or [0])
    if now - last < every:
        return []
    if not idle(lanes.get(orch), now) or not running(orch):
        return [(orch, "not: busy or not running")]
    line = "open, unclaimed: %s" % ", ".join(due)
    poke(orch, line)
    record(config, {"kind": "open", "agent": orch, "tasks": due, "t": now})
    return [(orch, "poked: " + line)]


def main(argv):
    args = list(argv)
    dry = "--dry-run" in args
    every = MAIL_EVERY
    if "--every" in args:
        every = float(args[args.index("--every") + 1])
    if "--once" in args:                  # v17 (K2): one turn of the loop: fresh, then mail and open
        config = lib().config()
        now = time.time()
        if not dry and gate_is_shut(config, now):         # as the loop: a shut gate runs no pass
            print("the usage gate is shut: no pass runs")
            return 0
        for stem, outcome in fresh().pass_once(config, now, dry_run=dry):
            print("%-6s %-14s %s" % ("fresh", stem, outcome))
        if dry:
            print("mail and open passes: no dry run, not run")
            return 0
        for name, done in (("mail", mail_pass(config, now)), ("open", open_pass(config, now))):
            for stem, outcome in done:
                print("%-6s %-14s %s" % (name, stem, outcome))
        return 0
    last_mail = 0.0
    while True:
        try:
            config = lib().config()
            now = time.time()
            if not gate_is_shut(config, now):
                for stem, outcome in fresh().pass_once(config, now):
                    if not outcome.startswith("not:"):
                        print("%s fresh %-14s %s" % (time.strftime("%H:%M"), stem, outcome), flush=True)
                if now - last_mail >= every:
                    last_mail = now
                    for name, done in (("mail", mail_pass(config, now)), ("open", open_pass(config, now))):
                        for stem, outcome in done:
                            if not outcome.startswith("not:"):
                                print("%s %s %-14s %s" % (time.strftime("%H:%M"), name, stem, outcome), flush=True)
        except Exception as problem:          # a pass that fails is said, and the watcher carries on
            print("watch: a pass failed: %s" % type(problem).__name__, file=sys.stderr, flush=True)
        time.sleep(FRESH_EVERY)
