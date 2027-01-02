#!/usr/bin/env python3
"""theloop.py -- v19.2 (K1, K5, K6): every agent that works orders (room, inspector, vault, millwright) runs one loop,
and the kit keeps its sessions clean. Standard library only.

  1. the session starts clear and reads its job list (`factory board jobs <stem>`)
  2. it picks the top open order: one order a session
  3. the order ends one of three ways: reported done, held on a link it filed, or reported stuck
  4. the kit clears the session (`/clear`, then one line naming the job list); back to 1
  5. with nothing open: housekeeping, `factory board idle <stem>`, and the kit clears it a second time

The inspector's order ends with each ruling (`factory board rule`, by the board's log): its session is cleared too.
After a done report the session waits for the verdict: confirmed, it is cleared; denied, the notes reach the same
session, which works on; past board.verdict_wait_minutes it is cleared, and a later denial returns the order open with
its notes. The pass writes no letter and changes nothing on the board: its own state is <tools_dir>/floor/loop.json.
"""
import halt
import json
import os
import sys
import time

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import names as naming  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LIST_TYPES = ("room", "inspector", "vault", "millwright")
CLEAR = "/clear"
START_LINE = ("Your session is clear. Read your job list, factory board jobs %s, and pick the top open order "
              "(method/the-loop.md); with nothing open: housekeeping, then factory board idle %s.")
START_INSPECTOR_LINE = ("Your session is clear. Read your job list, factory board jobs %s: a reported order at the top, "
                        "rule on it first; otherwise pick the top open order (method/the-loop.md); with nothing on it: "
                        "housekeeping, then factory board idle %s.")   # the second review of #46 (1): verdicts before merges
DENIED_LINE = "%s was denied: %s Work on it in this session, then report done again."
TESTS_ACCEPTED_LINE = ("%s: tests accepted, code next. The tests are frozen; write the code in this session, then "
                       "report done again with the commit they pass at.")
CLEAR_TOOK = 0.5               # the review of #44 (3): with no session id on the lane (A7), a clear took when a call
                               # since it ran at under half the context
CLEAR_CHECK_MINUTES = 10       # ... and Health says, once, when none has in this long
PANE_QUIET_SECONDS = 120       # the fourth review of #44 (1): an agent the monitor leaves out (the millwright) has its
                               # tmux pane for a lane, its turn over once the pane has printed nothing this long
FREE_LINE = ("%s is free (%s): every link it waited on is resolved, and it is back on your list at its priority. "
             "factory board jobs %s")
FAILED_LINE = ("%s: the kit could not clear your session. Read your job list, factory board jobs %s, and pick the top "
               "open order (method/the-loop.md); this session goes on.")    # v20.3 (K1): its clears do not take
STOPPED_LINE = ("%s is still picked and your turn has ended with nothing filed for it. End it one of three ways "
                "(method/the-loop.md): factory board done %s --commit <sha> --test <requirement>=<test>; held on a link "
                "you file: ask (a question), run (a run request) or wait (on another order); or factory board stuck %s "
                "--where \"<where it stopped>\" --why \"<why>\".")


# v22.3 (K6): a phase's check has no such ending: its items' answers are recorded, and it ends itself
CHECK_LINE = ("%s, the phase check, is still picked and your turn has ended. Go on with it: factory board brief %s says what "
              "comes next (record each answer that has come back, dispatch the items left, then factory board check end %s). "
              "If its subagents are still running, end your turn.")
CHECK_RESUMED = "The factory is resumed. " + CHECK_LINE


def state_path(config):
    import floor
    return os.path.join(floor.folder(config), "loop.json")


def clears_path(config):
    """V20 (K4): one line for each clear the loop types and each it finds did not take, {t, agent, what, why}: what the
    rehearsal's checklist reads a clear off (bin/rehearsal.py)."""
    import floor
    return os.path.join(floor.folder(config), "clears.jsonl")


def record_clear(config, stem, what, why, now, typed=None):
    """typed: when /clear was typed (v21.4: after the pass began, so after a poke that same pass typed before it)."""
    import localtime
    try:
        path = clears_path(config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as h:
            h.write(json.dumps(localtime.beside({"t": max(now, typed or now), "agent": stem, "what": what, "why": why},     # v21.4 (K4)
                                                timezone=config.timezone), sort_keys=True) + "\n")
    except OSError:
        pass                                      # the record is for reading back; a clear never waits on it


IDLE_CLEAR = "idle after housekeeping"


def unread(config, stem):
    """v21.4 (K6): the letters at the top of the agent's mailbox it has not read (no first read by it in the read hook's
    record), by name. Its own letters, a README and a letter about work that is closed (the sweep's to file) are none."""
    import fleetfresh
    import fleetwatch
    import mailclosed
    import mailnames
    reads = fleetwatch.first_reads(config)
    brd, out = None, []
    box = os.path.join(config.correspondence, config.mailbox(stem))
    for name in fleetfresh.inbox(config, stem):
        named = mailnames.parse(name)
        if (stem, name) in reads or name.lower().startswith("readme") or (named is not None and named["sender"] == stem):
            continue
        brd = mailclosed.board(config.vault_dir) if brd is None else brd
        if mailclosed.closed(name, mailclosed.head(os.path.join(box, name)), brd, config.owner_mailbox):
            continue
        out.append(name)
    return out


def read_state(config):
    try:
        with open(state_path(config), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(config, data):
    path = state_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(data, h, indent=1, sort_keys=True)
    os.replace(path + ".tmp", path)


def tmux_send(config, stem, keys, enter_left=None, lane=None):
    """v20.3 (K1): one line through the kit's one sender (bin/typist.py): its text, its Enter after a pause, and the
    box read back. -> (outcome, detail); "submitted" only when the look says the line went in. V20, the halt (H2):
    the door is the typist's, in front of every line."""
    import typist
    if halt.door(config):                         # V20, the halt (H2): the loop's tell and clear type nothing
        return typist.HALTED, "the factory is halted"
    kind = "clear" if keys == CLEAR else "start" if keys == start_line(config, stem) else "tell"
    return typist.send(config, stem, keys, kind, enter_left=enter_left, lane=lane)   # v20.4 (K2): the pass's lane


def went_in(got):
    """Whether a line went in: the typist's look said so. A test's own send returns None: taken as gone in."""
    return got is None or (isinstance(got, tuple) and got[:1] == ("submitted",))


def not_in(got):
    return "%s%s" % (got[0], ": " + got[1] if len(got) > 1 and got[1] else "") if isinstance(got, tuple) else str(got)


def tmux_running(config, stem):
    import fleetagent
    return config.session(stem) in fleetagent.agents_up()


def cleared_waiting(config, order):
    """Whether the reporter's session was cleared past the verdict wait for this order: its denial then returns the
    order open, not to the session."""
    return order in (read_state(config).get("cleared_waiting") or [])


def letter_sender(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            for line in h.read(4096).splitlines():
                if line.lower().startswith("**from:**"):
                    return line.split(":**", 1)[1].strip().lower()
    except OSError:
        pass
    return None


def named_sender(name):
    """The sender a letter's NAME gives (mailnames), which the fence holds to the letter's writer; None when the name
    does not parse. The fourth review of #48 (blocking 1): the owner's mark is taken from this, never from a
    `**From:**` line alone, which nothing checks; the fifth (ruling 5): both must name the owner."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks"),) if p not in sys.path]
    import mailnames
    found = mailnames.parse(os.path.basename(name))
    return found["sender"].lower() if found else None


def asks_nothing(path):
    """A letter whose `Asking for:` asks nothing (mailclosed.is_notice): an awareness letter."""
    import mailclosed
    try:
        return mailclosed.is_notice(mailclosed.head(path).get("asking for"))
    except OSError:
        return False


def change_order(path):
    """v19.3 (K6): a letter whose first heading is `# Change order` (method/change-orders.md)."""
    import changeorder
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            return changeorder.is_change_order(h.read(65536))
    except OSError:
        return False


def mail_orders(config, rec, now, first):
    """v19.2 (K7): each letter at the top of a list-working agent's mailbox that has waited watch.mail_minutes (counted
    from the loop's first run at most) becomes one mail order; a mail order whose letter left the top is done (stuck
    too: the fifth review of #44, H1, filing the letter ends it whatever was filed). The
    owner's mailbox has no agent, so it is never given one; a letter the kit wrote (`factory`) is never one."""
    import board
    import desk
    import floor
    out = []
    have = {o.get("letter"): o for o in rec.orders.values() if o.get("kind") in ("mail", "issue")}
    for stem, a in sorted(config.agents.items()):
        if a["type"] not in LIST_TYPES:
            continue
        issues = a["type"] == "millwright"       # K9: each letter in `issues` is a job, an order at once, the kit's too
        wait = 0 if issues else config.watch["mail_minutes"] * 60
        box = config.mailbox(stem)
        folder = os.path.join(config.correspondence, box)
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []
        for name in names:
            rel = "%s/%s" % (box, name)
            if rel in have:
                continue
            path = os.path.join(folder, name)
            document = a["type"] == "vault" and desk.is_delivery(config, path)      # v2.0.0 (part 5, K4): the owner's
            change = document or a["type"] == "vault" and change_order(path)    # v19.3 (K6): an order at once
            if not issues and not change and letter_sender(path) in ("factory", "kit"):
                continue
            if not change and asks_nothing(path):  # v19.2's addendum (A3): a notice waits for housekeeping
                continue
            try:
                since = max(os.path.getmtime(path), first)
            except OSError:
                continue
            if issues or change or halt.elapsed(config, since, now) >= wait:
                extra = dict({"change": True} if change else {})
                owner = config.owner_mailbox.lower()      # V20: it goes on in a pace hold; the fifth review of #48
                if document or named_sender(name) == owner and letter_sender(path) == owner:      # (ruling 5): name and From:
                    extra["owner"] = True
                number = board.add_mail_order(config.vault_dir, stem, rel, floor.reserve_number(config, "issue" if issues else "change" if change else "mail"), now,
                                              kind="issue" if issues else "mail", extra=extra or None)
                out.append((stem, "%s order %s: %s" % ("issue" if issues else "change" if change else "mail",
                                                       number, rel)))
        for rel, o in have.items():
            if o["agent"] == stem and o["status"] in ("open", "picked", "stuck") and not os.path.exists(
                    os.path.join(config.correspondence, rel)):
                board.close_mail_order(config.vault_dir, o["id"], now)
                out.append((stem, "mail order %s done: filed" % o["id"]))
    return out


def merges_dir(config):
    """v19.4 (K4): where the merge trigger records each crew repository's newest commit on its tracked branch, one file
    for each repository, "<commit> <repository>"."""
    return config.at_root(os.path.join(config.layout["tools_dir"], "merges"))


def merge_records(config):
    """{repository: commit} from the merge trigger's records: a record naming no crew repository, or no commit, is
    passed over."""
    import board
    import fleetkit
    crew = {repo for repo, _ in fleetkit.crew_repositories(config)}
    folder, out = merges_dir(config), {}
    names = sorted(n for n in os.listdir(folder) if not n.startswith(".")) if os.path.isdir(folder) else []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as h:
                parts = h.read(4096).split()
        except (OSError, UnicodeDecodeError):
            continue
        if len(parts) == 2 and board.COMMIT_RE.match(parts[0]) and parts[1] in crew:
            out[parts[1]] = parts[0]
    return out


def baseline_path(config):
    """v19.4 (K4): {repository: the commit the inspector last checked there before the factory took it on}, where one is given."""
    return os.path.join(merges_dir(config), ".baseline.json")


def baselines(config):
    """The baselines given; {} with none, or one that cannot be read (a merge order then starts from nothing)."""
    try:
        with open(baseline_path(config), encoding="utf-8") as h:
            got = json.load(h)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(got, dict) else {}


def housekeeping_overdue(config, now):
    """v19.4 (K5): each housekeeping run past housekeeping.minutes, put back (what it changed stashed) and closed, with
    a Health finding for a day. -> [(stem, what)]"""
    import housekeep
    return [(room, "housekeeping in %s past its time: put back" % repo) for repo, room in housekeep.overdue(config, now)]


def merge_orders(config, rec, now):
    """v19.4 (K4): each crew repository whose newest commit the inspector has not checked is one merge order on its
    list, as a mail order is made: one for each repository, naming that commit and the one it last checked there
    (`from`). A merge before the order is picked moves its commit and makes no second; one after waits for the order to
    close, and the next starts from the commit it checked. -> [(stem, what)]"""
    import board
    import floor
    stem = config.inspector
    if not stem or stem not in config.agents:
        return []
    out = []
    base = baselines(config)            # what the inspector checked before this factory
    import merging
    done = merging.merged(config)       # v2.0.0 (part 3, K2): the kit's own merges are of what it ruled on, and none makes an order
    for repo, commit in sorted(merge_records(config).items()):
        mine = sorted((o for o in rec.orders.values() if o.get("kind") == "merge" and o.get("repo") == repo),
                      key=lambda o: floor.number_of(o["id"]) or 0)
        live = [o for o in mine if o["status"] not in ("done", "withdrawn")]
        last = ([o.get("checked") for o in mine if o["status"] == "done" and o.get("checked")] or [base.get(repo)])[-1]
        if live:
            o = live[-1]
            if o["status"] == "open" and o.get("commit") != commit:
                try:
                    board.move_merge_order(config.vault_dir, o["id"], commit, now)
                except board.Refused:
                    continue        # the review of #46 (8): picked since the pass read the record; the next order follows
                out.append((stem, "merge order %s moved to %s" % (o["id"], commit[:12])))
        elif commit != last:
            number = board.add_merge_order(config.vault_dir, stem, repo, commit, merging.past(done, repo, last), floor.reserve_number(config, "merge"), now)
            out.append((stem, "merge order %s: %s at %s" % (number, repo, commit[:12])))
    return out


def resolve_runs(config, vault, now):
    """v19.2 (K2, K3): a run request the form filed is resolved by the console's verdict beside it in handled/ (run,
    denied or refused) or by its requester's withdrawal. -> [request id]."""
    import board
    import fleetruns
    out = []
    for rid, r in sorted(board.load(vault).runs.items()):
        if r.get("result") or not r.get("request"):
            continue
        state, verdict, _ = fleetruns.state_of(config, rid)
        if state in ("run", "denied", "refused"):
            text = verdict or state
        elif state == "withdrawn":
            text = "withdrawn: %s" % (verdict or "by its requester")
        else:
            continue
        board.result(vault, rid, text, "kit", now, ended=fleetruns.ended_at(config, rid))
        out.append(rid)
    return out


def question_orders(config, rec, now):
    """v19.2 (K9): a question put to an agent that works orders is one answer order on its list; the order is done on
    the pass after the question is answered. The owner's and a design session's questions are on the record only."""
    import board
    import floor
    out = []
    have = {o.get("question"): o for o in rec.orders.values() if o.get("kind") == "question"}
    for qid, q in sorted(rec.questions.items(), key=naming.first_filed):
        to = q.get("to")
        o = have.get(qid)
        if o is None and not q.get("answer") and (config.agents.get(to) or {}).get("type") in LIST_TYPES:
            number = board.add_question_order(config.vault_dir, to, qid, floor.reserve_number(config, "answer"), now)
            out.append((to, "answer order %s: %s" % (number, qid)))
        elif o is not None and q.get("answer") and o["status"] in ("open", "picked"):
            board.close_mail_order(config.vault_dir, o["id"], now)
            out.append((o["agent"], "answer order %s done: answered" % o["id"]))
    return out


def gap_orders(config, rec, now):
    """v19.3 (K8): each open gap that needs the spec's words (unplanned.holder: the vault's; the planner's `order` gap
    and an escalated one are not) is one gap order on the vault's list; the order is done on the pass after its gap
    closes or leaves the vault. A gap reopened (an overturned decision) is a new order. A gap has one unfinished order,
    whatever its status; extras are closed, keeping the picked one, else one that asked or filed a run, else the
    oldest. -> [(stem, what)]"""
    import board
    import floor
    import unplanned
    stems = sorted(s for s, a in config.agents.items() if a["type"] == "vault")
    if len(stems) != 1:
        return []
    keeper, out = stems[0], []
    live = {}
    for o in rec.orders.values():
        if o.get("kind") == "gap" and o["status"] not in ("done", "withdrawn"):
            live.setdefault(o.get("gap"), []).append(o)
    for gid, g in sorted(rec.gaps.items(), key=lambda kv: naming.sort_key(kv[0])):
        vaults = not g.get("closed") and unplanned.holder(g)[0] == "vault"
        mine = sorted(live.get(gid, []), key=lambda o: (
            o["status"] != "picked", not any(l["kind"] in ("question", "run") for l in o.get("links") or []),
            floor.number_of(o["id"]) or 0))
        if vaults and g.get("answered"):          # v2.0.0 (part 5, K3): the order it had when it raised the gap does not say
            for o in [o for o in mine if o.get("answered") != g["answered"]]:      # that he answered, nor one of an earlier answer: a new one does
                board.close_mail_order(config.vault_dir, o["id"], now)
                out.append((keeper, "gap order %s done: %s answered" % (o["id"], gid)))
            mine = [o for o in mine if o.get("answered") == g["answered"]]
        if vaults and not mine:
            number = board.add_gap_order(config.vault_dir, keeper, gid, floor.reserve_number(config, "gap"), now,
                                         answered=g.get("answered"))
            out.append((keeper, "gap order %s: %s" % (number, gid)))
        for o in mine[1:] if vaults else mine:
            board.close_mail_order(config.vault_dir, o["id"], now)
            why = "has %s" % mine[0]["id"] if vaults else "closed" if g.get("closed") else "escalated"
            out.append((keeper, "gap order %s done: %s %s" % (o["id"], gid, why)))
    return out


def letter_waiting(config, letter):
    """Whether a letter (its name, with or without .md) is still at the top of any mailbox."""
    name = letter if letter.endswith(".md") else letter + ".md"
    top = config.correspondence
    return any(os.path.isfile(os.path.join(top, box, name)) for box in (os.listdir(top) if os.path.isdir(top) else []))


def resolve_kit_links(config, vault, now):
    """v19.2 (K4): the stages are gone, so the floor no longer lifts a hold. An order the v19.1 install converted while
    a letter or a waiting run request held it carries a kit-filed link, resolved here: a question when its letter has
    left the top of its mailbox; a run request when it has left the queue (by its number's request; a number the kit
    cannot match to a request is never guessed). -> [the links resolved]."""
    import board
    rec = board.load(vault)
    kit = sorted({(l["kind"], l["id"]) for o in rec.orders.values() if o.get("status") == "held"
                  for l in o.get("links") or [] if l.get("by") == "kit"})
    ids, out = None, []
    for kind, nid in kit:
        if kind == "question":
            q = rec.questions.get(nid) or {}
            if q.get("answer") or not q.get("letter") or letter_waiting(config, q["letter"]):
                continue
            board.answer(vault, nid, "answered: the letter left its mailbox", "kit", now)
        elif kind == "run":
            if (rec.runs.get(nid) or {}).get("result"):
                continue
            if ids is None:
                import runnumbers
                ids = {runnumbers.label(n): i for i, n in runnumbers.ensure(config).items()}
            rid = ids.get(nid)
            if rid is None:
                continue
            import fleetruns
            if fleetruns.state_of(config, rid)[0] in ("waiting", "running"):
                continue
            board.result(vault, nid, "run or withdrawn: it left the queue", "kit", now)
        else:
            continue
        out.append(nid)
    return out


def vault_orders(config, rec, now, first):
    """v19.2 (K9; K7 retired the mark-built letter): the vault's work on its list. A `component: vault` chore of the
    working goal, open or claimed, with no order, is one order for the vault, covering the chore's requirements and
    ruled on like any other. A task worked out done, whose last order went done since the loop's first run, is one
    `built` order: the vault marks the sections it built, and its done form closes it. -> [(stem, what)]."""
    import board
    import floor
    stems = sorted(s for s, a in config.agents.items() if a["type"] == "vault")
    if len(stems) != 1:
        return []
    import closing as lists                       # v22.3 (K1, K7): a task's goal is the one that received it
    keeper, out, st = stems[0], [], lists.of(rec)
    live = [o for o in rec.orders.values() if o.get("status") != "withdrawn"]
    have = {o.get("task") for o in live}
    built = {}                                    # {task: its newest one's number}: work done after it is marked by another (v2.0.0, K4)
    for o in live:
        if o.get("kind") == "built":
            built[o.get("task")] = max(built.get(o.get("task"), 0), board.order_number(o["id"]))
    for tid, t in sorted(rec.tasks.items(), key=naming.first_filed):
        f = t.get("front") or {}
        if f.get("type") == "chore" and f.get("component") == "vault":
            owes = board.owed(rec, tid)            # v22.3 (K3): what a merge gave it, once its own order has ended
            if f.get("state") in ("open", "claimed") and st.working(tid) and (
                    tid not in have or owes and all(o["status"] == "done" for o in board.task_orders(rec, tid))) and (
                    not board.aside(rec, tid) or st.goal_work(tid)):
                oid = board.add_order(config.vault_dir, tid, keeper, now, who="kit", number=floor.reserve_number(config, "vault-work", tid),
                                      covers=owes if tid in have else [r["id"] for r in board.requirements(t)])
                out.append((keeper, "chore order %s: %s" % (oid, tid)))
            continue
        mine = board.task_orders(rec, tid)
        if t.get("left") and not (                # v22.3 (K3): merged, dropped or moved: nothing of it was built, but what an
                t["left"].get("how") != "merged" and any(lists.finished(rec, tid, r) for r in board.requirements(t))):
            continue                              # order had ended before; one merged gave its sections to the other
        if not mine or built.get(tid, -1) > max(board.order_number(o["id"]) for o in mine) or board.task_state(rec, tid) != "done":
            continue
        if max(o.get("since") or 0 for o in mine) < first:
            continue                              # done before the loop began: marked by the letters of its day
        oid = board.add_order(config.vault_dir, tid, keeper, now, who="kit", number=floor.reserve_number(config, "mark-built", tid),
                              extra=dict({"kind": "built"}, **({"text": lists.part_built(rec, tid)} if lists.part_built(rec, tid) else {})))
        out.append((keeper, "built order %s: %s" % (oid, tid)))
    return out


WORKED = ("pick", "done", "ask", "run", "wait", "stuck", "answer", "rule confirm", "rule deny")   # an agent at work
ENDINGS = ("done", "ask", "run", "wait", "stuck")      # the forms that end an order (and a ruling, the inspector's)
ONE_A_SESSION = ("pick: one order a session (method/the-loop.md): %s; stop now, and the kit clears your session when "
                 "your turn ends (/clear, then a line naming your job list); your next session picks")


HALT_REFUSED = ("pick: the factory is %s: stop now; nothing is picked until the owner runs factory resume, and %s "
                "stays open on your job list (V20, the halt)")

RESTART_REFUSED = ("pick: the kit is starting the whole factory again, once each turn is over: end yours now; %s stays open on "
                   "your job list, and the session started after it is told of it (v2.0.0, part 6)")

PACE_REFUSED = ("the factory holds to its pace (%s); an order picked before the hold goes on, a new one "
                "waits; picking resumes at %s, or when the reading is under the line (gate.pace_resume)")


def goes_on(o):
    """v19.6 (K1): what a hold lets go on: an order picked before it (its verdict, its fix after a denial), one waiting
    for its verdict, and a merge order (an accepted order's merge). The owner's decision on #49 (V20): an answer order
    (a question put to the agent), and an order made from the owner's own letter, or from his answer to a gap (v2.0.0). Anything else is new work, and
    waits."""
    return (bool(o.get("picked_at")) or o.get("status") in ("picked", "reported", "confirmed")
            or o.get("kind") in ("merge", "question") or bool(o.get("owner") or o.get("answered")))


def pace_refused(config, oid, now=None):
    """v19.6 (K1): why a pick of `oid` waits for the pace, or None."""
    import board
    import fleetwatch
    try:
        got = fleetwatch.pace_now(config, now)
    except Exception:
        return None
    if not got["holding"]:
        return None
    o = board.load(config.vault_dir).orders.get(oid)
    if o is None or goes_on(o):
        return None
    return PACE_REFUSED % fleetwatch.pace_parts(config, got, now)


def winding_down(config, state):
    """v21.5 (K4): {room: the orders it was given under a ceiling since taken away}: followed as several until they end
    (a report past its wait, the session cleared for it, is followed no more). {} with a ceiling, or where none was."""
    import places
    if places.enabled(config):
        return {}
    waited = set(state.get("cleared_waiting") or ())
    return {s: sorted(t) for s, t in (state.get("several") or {}).items()
            if s in config.agents and set(t or ()) - waited}


def merging_ahead(rec, o):
    """v2.0.0 (part 3): the order reported, or confirmed and not merged yet, that fills an open order's space, or None."""
    import places
    held = places.clash(rec, o, [x for x in places.in_work(rec, o.get("agent")) if x.get("copy") and x["status"] == "reported"]) if o.get("status") == "open" and places.is_work(o) and not o.get("copy") else None
    return held["id"] if held else None


def pick_refused(config, stem, oid, now=None):
    """The second review of #44 (F4): why `factory board pick` is refused to an agent's session, or None. One order a
    session: not while another order of its own is picked; not once its session has ended an order (a form, or a
    ruling, in the board's log since the loop's last pass), nor while the loop owes it a clear or the order its session
    worked waits for its verdict or has moved off it. V20, the first review of #48 (H-3): the door first; while the
    factory is halted no pick goes through (a turn under way ends with the order in hand, if any)."""
    import board
    if halt.read(config) is not None:
        return HALT_REFUSED % (halt.words(config), oid)
    import restarts
    if restarts.quiet(config):
        restarts.put_off(config, stem)
        return RESTART_REFUSED % oid
    paced = pace_refused(config, oid, now)
    if paced:
        return paced
    rec = board.load(config.vault_dir)
    import places
    if places.multi(config, stem):                # v21 (K2, K3): several orders in work, one to a repository
        return several_refused(config, rec, stem, oid, now)
    other = sorted(o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "picked"
                   and o["id"] != oid and (o.get("kind") != "phase" or (rec.orders.get(oid) or {}).get("kind") == "phase"))
    if other:                                     # v22.3 (K6): a phase's check is hours long: beside it the rest goes on
        return ONE_A_SESSION % ("%s is picked: end it on a form first" % other[0])
    held = merging_ahead(rec, rec.orders.get(oid) or {})
    if held:
        return "%s takes no more orders until %s is merged (spaces.<name>.orders_at_once), which the kit does once the inspector confirms it" % (places.repo_of(rec, rec.orders[oid]), held)
    if any(x.get("kind") == "phase" and x["id"] != oid for x in places.busy(rec, stem)):
        return score_refused(config, rec, stem, oid, now)      # nor is its session cleared for an ending beside the check
    state = read_state(config)
    if not state:                                 # the loop has not run: nothing it owes
        return score_refused(config, rec, stem, oid, now)
    if stem in (state.get("clear_failed") or []):  # the third review of #44 (1): the kit clears this session no more,
        return score_refused(config, rec, stem, oid, now)   # so nothing it would clear holds a pick back
    given = [i for i in winding_down(config, state).get(stem) or () if i != oid
             and (rec.orders.get(i) or {}).get("status") in ("picked", "reported")]
    if given:                                     # v21.5: the ceiling gone, its orders end before a new one
        return ONE_A_SESSION % ("%s is in work in this session" % given[0])
    owed = (state.get("clears_owed") or {}).get(stem)
    if owed:
        return ONE_A_SESSION % ("this session ended %s" % owed.get("why"))
    st = (state.get("agents") or {}).get(stem) or {}
    o = rec.orders.get(st.get("order") or "")
    if o is not None and o["id"] != oid:
        if o["status"] == "reported":
            return ONE_A_SESSION % ("%s waits for its verdict in this session" % o["id"])
        if o["status"] != "picked":
            return ONE_A_SESSION % ("this session ended %s (%s)" % (o["id"], o["status"]))
    log, _ = board.log_since(config.vault_dir, state.get("log_seen"))
    ended = [e for e in log if e.get("who") == stem and (e.get("what") in ENDINGS or str(e.get("what")).startswith("rule "))]
    if ended:
        return ONE_A_SESSION % ("this session ended %s (%s)" % (ended[-1].get("id"), ended[-1].get("what")))
    return score_refused(config, rec, stem, oid, now)


def score_refused(config, rec, stem, oid, now=None):
    """v21.2 (K1): a room's pick of a ready work order, refused when another ready order of its own scores higher
    (bin/score.py); with the score off, or for any other agent, never. The owner's pick never comes here."""
    import closing as lists
    import score
    o = rec.orders.get(oid)                       # v22.3 (K2): goal work first, whatever the score
    if (config.agents.get(stem) or {}).get("type") != "room":       # ... and (K6) the vault's chores wait for the check too
        why = lists.waits(config, rec, o, now) if o is not None else None
        return (SEVERAL_REFUSED % why) if why else None
    why = (lists.refusal(config, rec, stem, o, now) if o is not None else None) or score.refusal(config, rec, stem, oid, now)
    return (SEVERAL_REFUSED % why) if why else None


def several_refused(config, rec, stem, oid, now=None):
    """v21 (K2, K3): a room's or the inspector's pick, where subagents are counted. A work order: as many to a space as it takes
    (places.clash), a denial back on the list first, and one past the room's baseline only on a free place (places.refusal). An order outside the count (mail, issue, answer, gap, merge): one such at a time,
    needing no place. A reported order no longer makes the session wait, and an ending no longer ends the session: the
    kit clears it only when nothing is in work, or past its context's cap."""
    import places
    o = rec.orders.get(oid)
    if o is None:
        return None                               # the board refuses an order it does not have, by its own words
    since = finishing_since(read_state(config), stem)
    if since is not None and places.is_work(o) and not _new_session(config, stem, since):
        return SEVERAL_REFUSED % ("your session is past its threshold and takes no new order: end those it has in work, "
                                  "and the kit clears it and tells you of this one")
    if (config.agents.get(stem) or {}).get("type") == "room" and places.is_work(o):
        why = places.refusal(config, rec, stem, oid, now=now)
        return (SEVERAL_REFUSED % why) if why else None
    other = sorted(x["id"] for x in rec.orders.values() if x.get("agent") == stem and x["status"] == "picked"
                   and x["id"] != oid and not places.is_work(x)
                   and x.get("kind") != "phase")      # v22.3 (K6): a phase's check runs beside the inspector's others
    if other and not places.is_work(o):
        return SEVERAL_REFUSED % ("%s is picked: one mail, answer, gap or merge order at a time; end it first" % other[0])
    import closing as lists
    why = lists.waits(config, rec, o, now)        # v22.3 (K2, K6): the vault's chore on the punch list
    return (SEVERAL_REFUSED % why) if why else None


def finishing_since(state, stem):
    """v21.5 (K2): since when a room has been past its context's threshold with orders in work, or None."""
    got = state.get("finishing")
    return got.get(stem) if isinstance(got, dict) else None


def near_cap_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "watch", "near-cap.jsonl"))


def _note_near_cap(config, state, now):
    """v2.0.0 (part 4, K6): each time a room near its context's cap took no new order, on record: much of it is the sign that a room needs a
    second session. state["near_cap"]: since when, of those that are; a time with no turn of the watcher in it is none."""
    import places
    near, last = state.get("near_cap") or {}, state.get("stopped_looked")
    gap = last is not None and places.missed(last, now, state.get("looked_pace"))
    state["near_cap"] = {s: now if gap else near.get(s, now) for s in state["finishing"]}
    try:
        for stem, since in sorted(near.items()):
            until = last if gap else now
            if state["near_cap"].get(stem) == since or until <= since:
                continue
            os.makedirs(os.path.dirname(near_cap_path(config)), exist_ok=True)
            with open(near_cap_path(config), "a", encoding="utf-8") as h:
                h.write(json.dumps({"agent": stem, "from": since, "t": until}, sort_keys=True) + "\n")
    except OSError:
        pass                                      # a record: the pass never waits on it


def near_cap(config, since, now):
    """{agent: the seconds it was near its cap, taking no new order, since then}, the one under way too."""
    import places
    state = read_state(config)
    last = state.get("stopped_looked")
    until = last if last is not None and places.missed(last, now, state.get("looked_pace")) else now
    rows = [(s, t, until) for s, t in (state.get("near_cap") or {}).items()]
    try:
        with open(near_cap_path(config), encoding="utf-8") as h:
            for line in h:
                try:
                    r = json.loads(line)
                    rows.append((r["agent"], float(r["from"]), float(r["t"])))
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    out, ends = {}, {}
    for stem, a, b in sorted(rows):               # a pass that failed after its row wrote the same time again, longer: counted once
        a, b = max(a, since, ends.get(stem, since)), min(b, now)
        if b > a:                                 # a halted factory is near nothing
            out[stem], ends[stem] = out.get(stem, 0) + halt.elapsed(config, a, b), b
    return out


def _new_session(config, stem, since):
    import typist
    return typist.new_session(config, stem, since, 0)


SEVERAL_REFUSED = ("pick: %s (method/the-loop.md). Go on with what you have in work; the kit tells you when this "
                   "can be picked")
GO_ON_LINE = ("The factory is resumed: %s is still picked by you. Go on with it where you left it (factory board show "
              "%s), and end it one of the ways method/the-loop.md names.")
OPEN_LINE = "%s is open on your job list (%s). factory board jobs %s, and pick the top open order (method/the-loop.md)."
OPEN_INSPECTOR_LINE = ("%s is open on your job list (%s). factory board jobs %s: a reported order at the top, rule on "
                       "it first; otherwise pick the top open order (method/the-loop.md).")
REOPENED_LINE = ("%s was denied after your session was cleared: %s It is open on your job list again. "
                 "factory board jobs %s")
BACK_LINE = ("%s was confirmed, and could not be merged: %s It is no denial: make it fit, change no more than that, and report it again "
             "(method/merging.md); %s")
CODE_OPEN_LINE = ("%s is open on your job list again (%s), its tests accepted and frozen: write its code. factory board show "
                  "%s names the commit; factory board jobs %s")
RULE_LINE = "%s is reported, on your job list to rule on (%s). factory board jobs %s"


def closing(config, rec, o):
    """A mail, issue or answer order the kit closes on its next pass: its letter left the top of its mailbox, or its
    question has its answer. It is no work on a list."""
    if o.get("kind") in ("mail", "issue") and o.get("letter"):
        return not os.path.exists(os.path.join(config.correspondence, o["letter"]))
    if o.get("kind") == "question":
        return bool((rec.questions.get(o.get("question")) or {}).get("answer"))
    return False


def work_on_list(config, rec, stem, now=None):
    """The second review of #44 (F3): what an agent's job list has for it to take up: each order of its own open or
    picked, and for the inspector each order reported by another, and each check order (`kind: met`) the kit wrote
    on its list, already reported (the fourth review of #45, blocking 1); none the kit is about to close."""
    import board
    import closing as lists
    rules = (config.agents.get(stem) or {}).get("type") == "inspector"
    place = {j["order"]: n for n, j in enumerate(board.jobs(rec, stem, rules, config, now))}   # the second review of #46 (1): in
    out = []                                                                    # the list's rank, not by number
    for o in sorted(rec.orders.values(), key=lambda o: (place.get(o["id"], len(place)), naming.sort_key(o["id"]))):
        mine = o.get("agent") == stem and o["status"] in ("open", "picked")
        to_rule = rules and o["status"] == "reported" and (o.get("agent") != stem or o.get("kind") == "met")
        if (mine or to_rule) and not merging_ahead(rec, o) and not closing(config, rec, o) and not lists.waits(config, rec, o, now):     # v22.3 (K2, K6)
            out.append(o)
    return out


def told_key(o):
    """An order, as it stands since it last moved: told once as it is, again once it moves back to the list."""
    return "%s@%s" % (o["id"], o.get("since"))


def _came_back(o):
    import score
    return score.came_back(o)


def _back_line(o, how=None):
    return BACK_LINE % (o["id"], o["merge"]["why"].rstrip(".") + ".", how or "work it on")


def tell_line(rec, o, stem, freed=False, rules=False):
    import board
    import score
    task = board.subject(o)
    last = ((o.get("rulings") or [{}])[-1]).get("verdict")
    note = board.failed_words(o)                        # v19.4 (K3): led by the requirements that failed
    if score.came_back(o) and o["status"] in ("open", "picked"):      # v2.0.0 (part 3): confirmed, and its merge sent it back
        return _back_line(o, None if o["status"] == "picked" else "`factory board jobs %s`" % stem)
    if o["status"] == "reported":
        return RULE_LINE % (o["id"], task, stem)
    if o["status"] == "picked" and last == "confirm":
        return TESTS_ACCEPTED_LINE % o["id"]
    if o["status"] == "picked" and last == "deny":
        return DENIED_LINE % (o["id"], note)
    if o["status"] == "open" and last == "deny":
        return REOPENED_LINE % (o["id"], note, stem)
    if freed:
        return FREE_LINE % (o["id"], task, stem)
    if o["status"] == "open" and last == "confirm" and board.phase_of(o) == "code":     # v22.2: ruled on after it was stuck
        return CODE_OPEN_LINE % (o["id"], task, o["id"], stem)
    return (OPEN_INSPECTOR_LINE if rules else OPEN_LINE) % (o["id"], task, stem)


def overdue(config, state, lanes, failed, now, running=lambda stem: False):
    """The second review of #44 (F8): a clear owed past board.clear_owed_minutes is one finding on Health, kept while
    that clear is owed; so are that many minutes with no monitor lanes at all (no database, an unreadable one, or an
    empty table), kept while there are none. A clear that did not take has its own finding. -> [(stem, what)]."""
    import floor
    bound = config.board.get("clear_owed_minutes", 60)
    out = []
    for stem, o in sorted((state.get("clears_owed") or {}).items()):
        since = o.setdefault("since", now)
        if stem in failed or halt.elapsed(config, since, now) < bound * 60:
            continue
        lane = lanes.get(stem) or {}
        if not lane:                              # the fourth review of #44 (1): no lane, the kit cannot tell when its
            failed.add(stem)                      # turn ends: as a clear that did not take, it holds back no pick
            state.setdefault("clear_failed_at", {})[stem] = {"at": now, "ctx": None, "session": None, "no_lane": True,
                                                             "why": o.get("why")}
            if o.get("force"):                    # review 3 of #57 (2): owed again forced when the lane comes back
                state["clear_failed_at"][stem]["force"] = o["force"]
            state["clears_owed"].pop(stem, None)
            floor.find(config, stem, "a clear of %s (%s) has been owed over %d min and the kit reads no lane for it: it "
                       "cannot tell when its turn ends, so it types it no clear and holds back no pick; factory restart "
                       "%s starts a clean session" % (stem, o.get("why"), bound, stem), now,
                       cause={"kind": "clear", "agent": stem})
            out.append((stem, "clear owed over %d min, no lane: on Health" % bound))
            continue
        floor.find(config, stem, "a clear of %s (%s) has been owed over %d min: the kit types it only once its turn "
                   "has ended, and the monitor's lane reads %s" % (stem, o.get("why"), bound, lane.get("state") or
                                                                  "nothing"), now,
                   cause={"kind": "clear owed", "agent": stem, "since": since})
        out.append((stem, "clear owed over %d min: on Health" % bound))
    for stem, since in sorted((state.get("unread_held") or {}).items()):     # v21.4 (K6): nothing asks it to read a
        letters = unread(config, stem)                                     # letter that asks nothing, so Health does
        if letters and halt.elapsed(config, since, now) >= bound * 60:
            floor.find(config, stem, "%s is idle and has not been cleared for over %d min: %s in its mailbox (the first %s) "
                       "not read since it came; it is cleared once they are read or filed" % (
                           stem, bound, "1 letter" if len(letters) == 1 else "%d letters" % len(letters), letters[0]),
                       now, cause={"kind": "clear held", "agent": stem, "since": since})
    if any(not v.get("pane") for v in lanes.values()) or not any(a["type"] in LIST_TYPES for a in config.agents.values()):
        state.pop("no_lanes_since", None)
        state.pop("paneless", None)
        return out
    since = state.setdefault("no_lanes_since", now)
    # K2 (first-day faults): the loop goes by each session's pane and the Stop hook; one whose pane cannot be read is
    # left alone (no clear, no tell), named on its own while that holds
    paneless = sorted(stem for stem, a in config.agents.items() if a["type"] in LIST_TYPES and not lanes.get(stem)
                      and running(stem))
    state["paneless"] = paneless
    for stem in paneless:
        floor.find(config, stem, "the loop reads no monitor lanes and %s's pane cannot be read: it cannot tell when its "
                   "turn ends, so it types it no clear and tells it nothing until one of them is read" % stem, now,
                   cause={"kind": "no lanes", "since": since, "agent": stem})
        out.append((stem, "no lane and no pane: on Health"))
    if halt.elapsed(config, since, now) >= bound * 60:
        floor.find(config, "loop", "the loop has read no monitor lanes for over %d min: it goes by each session's pane "
                   "and the Stop hook's stamp meanwhile (the monitor's history database, monitor.history_db)" % bound,
                   now, cause={"kind": "no lanes", "since": since})
        out.append(("loop", "no monitor lanes over %d min: on Health" % bound))
    return out


def places_line(config, rec, stem, names, start=False):
    """v21.5 (K1): the one line that names every order a room has a place for, in the order to pick them."""
    import places
    said = "; ".join(places.order_words(config, rec, i) for i in names)
    if start:
        return START_PLACES_LINE % (len(names), said, stem)
    if len(names) == 1:
        busy = ", ".join(o["id"] for o in places.busy(rec, stem))
        return PLACE_LINE % (said, " beside what you have in work (%s)" % busy if busy else "", stem)
    return PLACES_LINE % (len(names), said, stem)


def places_key(rec, names):
    """The set of orders a line names, each as it stands since it last moved; the order they are named in is no part."""
    return ",".join(sorted(told_key(rec.orders[i]) for i in names))


TELLS_KEPT = 200                  # v21.7: of the tells and of their ends: far more than one turn's, which is all that is read


def tell_said(state, stem, ids, now):
    """v21.7: a line that names these orders to be picked, or ruled on, went in: for the record of the tells."""
    state["tells_said"] = ((state.get("tells_said") or []) + [[now, stem, i] for i in ids])[-TELLS_KEPT:]


def told_since_report(state, stem, o, lane):
    """v22.2 (K2): whether a line named this report to the inspector since it was reported, and in the session it has now:
    one cleared or restarted since knows of its list's top alone."""
    since = max(o.get("since") or 0, (lane or {}).get("session_t0") or 0)
    return any(s == stem and i == o["id"] and t >= since for t, s, i in state.get("tells_said") or [])


def tells_end(state, ids, now, rec=None):
    """v21.7: these orders are offered no longer (their session cleared or down, no place, a hold, a halt, a shut gate):
    kept for the record of the tells (bin/placelog.py), so a pick after it is not timed from an offer that was gone. rec:
    only those not picked since: a pick answered it."""
    import places
    ended = state.setdefault("tells_ended", {})
    for i in ids:
        if rec is None or places.unpicked(rec.orders.get(i)):
            ended[i] = now
    for i in sorted(ended, key=lambda i: (ended[i], i))[:-TELLS_KEPT]:       # the oldest: the file keeps no order
        ended.pop(i)


def offers_end(state, now, rec=None, stem=None, held=False, off=False):
    """v21.7: tells_end for what one room was told it has places for, taken off its record. stem None: every room, and
    what each was told at its idle too. held: only a pace hold ends them, and what it lets go on is still to be picked
    by a room with nothing in work. off: subagents are no longer counted, so only those end."""
    import places

    def stays(s, i):
        return ((held or off) and i in rec.orders and (off or goes_on(rec.orders[i]))
                and not places.in_work(rec, s))
    for part in ("places_told",) + (("told_orders",) if stem is None else ()):
        offers = state.get(part) or {}
        for s in [s for s in offers if stem in (None, s)]:
            t = offers.pop(s)
            kept = [i for i in t.get("orders") or [] if stays(s, i)]
            tells_end(state, [i for i in t.get("orders") or [] if i not in kept], now, rec)
            if kept:                              # of either kind: ended with its session, as what an idle was told
                by = state.setdefault("told_orders", {})
                more = [i for i in (by.get(s) or {}).get("orders") or [] if i not in kept]
                by[s] = {"session": t.get("session"), "old": t.get("old"), "orders": kept + more}


def tells_of_gone(state, rec, lanes, running, now):
    """v21.7: tells_end for what a room's session was told, when that session is gone: down, or another in its place. An
    offer stays on its own record (places_told), where room_tell and not_taken find it."""
    by = state.setdefault("told_orders", {})
    for part in (by, state.get("places_told") or {}):
        for stem, t in list(part.items()):
            session = (lanes.get(stem) or {}).get("session")
            if t.get("session") is None and session != t.get("old"):
                t["session"] = session            # typed into a session just begun: the first one seen
            if t.get("ended") or running(stem) and (session is None or t.get("session") in (None, session)):
                continue
            tells_end(state, t.get("orders") or [], now, rec)
            t["ended"] = True
            if part is by:
                part.pop(stem)


def not_cleared(state, lanes):
    """v21.7: state["cleared_from"], {agent: [the session it was cleared in, when]}: while its lane still shows that one, or
    none (the monitor down), a line typed is the next session's. It ends when the lane shows another, or when the clear did
    not take: named so, or the old session has made a call since. What was told meanwhile was then told to the old one."""
    by, parts = {}, [state.get(part) or {} for part in ("places_told", "told_orders")]
    for s, (was, at) in (state.get("cleared_from") or {}).items():
        lane = lanes.get(s) or {}
        shown, told = lane.get("session"), [p[s] for p in parts if s in p and p[s].get("session") is None]
        if was is None and shown is not None and (lane.get("session_t0") or at) < at:
            was = shown                           # its lane named none when it was cleared: begun before that, so this one
            for t in told:
                t["old"] = was
        if shown is not None and (s in (state.get("clear_failed") or ()) or (lane.get("last_call") or 0) > at):
            for t in told:
                if t.get("old") == was == shown:
                    t["session"] = was
        elif shown in (None, was):
            by[s] = [was, at]
    state["cleared_from"] = by


def told_session(state, stem, session):
    """v21.7: (the session a line typed now is told in, the one it is not): None and the one cleared, behind a clear."""
    at = (state.get("cleared_from") or {}).get(stem)
    return (session, None) if at is None else (None, at[0])


def gone_since(state, lanes):
    """v21.7: [(when, order)]: what a room's session was told and another has taken the place of since, from that one's
    start: for the record of the tells, which reads the new session's picks before the loop's pass ends the offer."""
    out = []
    for part in ("told_orders", "places_told"):
        for stem, t in (state.get(part) or {}).items():
            lane = lanes.get(stem) or {}
            if t.get("session") and lane.get("session") not in (None, t["session"]) and lane.get("session_t0"):
                out += [(lane["session_t0"], i) for i in t.get("orders") or []]
    return out


def told_places(state, rec, stem, names, session, now, old=None):
    """The set told, once the line went in. session None (a line typed into a session just begun): the lane's next
    session that is not `old` is taken as the one told. Told of a changed set with none of the last one picked, its clock
    (not_taken) runs on."""
    import places
    was = (state.get("places_told") or {}).get(stem) or {}
    begun = (session is None and old is not None    # typed into a session just begun: its clock is its own, and runs on
             and not (was.get("session") is None and was.get("old") == old))      # at a second tell of the same one
    runs_on = was and not was.get("answered") and not begun and was.get("session") in (None, session) and all(
        places.unpicked(rec.orders.get(i)) for i in was.get("orders") or [])
    tells_end(state, [i for i in was.get("orders") or [] if i not in names], now, rec)
    tell_said(state, stem, [i for i in names if places.unpicked(rec.orders.get(i))], now)    # a late line's may be picked
    state.setdefault("places_told", {})[stem] = {"key": places_key(rec, names), "orders": list(names), "at": now,
                                                 "last": now, "waited": 0, "session": session, "old": old}
    if runs_on:
        state["places_told"][stem].update({k: was[k] for k in ("at", "last", "waited", "named") if k in was})


def left_there(got):
    """Whether a line was typed and not seen to go in: it may be what fills the box. Else it was not typed at all."""
    import typist
    return not went_in(got) and (got[0] in (typist.UNSEEN, typist.DISPUTED) or (
        got[0] in (typist.HELD, typist.UNREAD) and got[1:] in (("",), (typist.OUT_OF_SIGHT,))))


def line_unsent(state, stem, got, line, names, start=False, old=None):
    """Kept of a line that names orders, or a start line, while it has not gone in: its hash and what it named, so that
    once the next pass's start gives it its Enter it counts as told, whatever the same line would say by then."""
    kept = state.setdefault("lines_unsent", {})
    import typist
    if went_in(got):
        kept.pop(stem, None)
    elif left_there(got):                         # else not typed: the one kept may be what fills the box
        kept[stem] = {"hash": typist.digest(line), "names": list(names), "start": start, "old": old}


def same_places(state, rec, stem, names, session):
    """Whether this set is the one this session was last told, or what is left of it once it is named as picking none."""
    t = (state.get("places_told") or {}).get(stem)
    if not t or t.get("key") != places_key(rec, names) and not (
            t.get("named") and set(names) <= set(t.get("orders") or ())):
        return False
    if t.get("session") is None and session is not None and session != t.get("old"):
        t["session"] = session
    return t.get("session") is None or session is None or session == t["session"]


def start_offer(config, stem, now=None):
    """v21.5 (K1): two or more orders a room's new session may take at once, told by its start line; [] for one with an
    order in work (told what it has first), with something else at the top of its list, or in a hold."""
    import board
    import fleetwatch
    import places
    if (config.agents.get(stem) or {}).get("type") != "room" or not places.multi(config, stem):
        return []
    if not board.exists(config.vault_dir) or fleetwatch.pace_holds(config, now):
        return []
    rec = board.load(config.vault_dir)
    if places.busy(rec, stem):
        return []
    # one past its threshold whose orders have ended is cleared in this pass too, and told its own share
    done = {t for t in read_state(config).get("finishing") or () if not places.busy(rec, t)}
    skip = set(places.set_aside(config)) - done - {stem}
    names = places.fill(config, rec, now, skip=skip).get(stem) or []
    top = work_on_list(config, rec, stem, now)
    return names if len(names) > 1 and top and places.is_work(top[0]) else []


def start_line(config, stem, now=None, names=None):
    """The line a new session begins with. names: start_offer's, where the caller has them."""
    line = (START_INSPECTOR_LINE if (config.agents.get(stem) or {}).get("type") == "inspector" else START_LINE) % (stem, stem)
    try:
        import board
        import places
        if board.exists(config.vault_dir):
            work = places.busy(board.load(config.vault_dir), stem)
            if work and (places.multi(config, stem) or stem in winding_down(config, read_state(config))):                              # v21 (K3): a session cleared with orders in work takes each up
                count = "%d order%s" % (len(work), "" if len(work) == 1 else "s")
                line = RESUME_LINE % (count, ", ".join("%s (%s)" % (o["id"], o["status"]) for o in work), stem)
        if names is None:
            names = start_offer(config, stem, now)    # v21.5 (K1): every order it has a place for, at once
        if names:
            line = places_line(config, board.load(config.vault_dir), stem, names, start=True)
    except Exception:
        pass
    return line


RESUME_LINE = ("Your session is clear, with %s in work: %s. Read where each stands (factory board show <wo>) and "
               "take each up: dispatch a picked one to its subagents again, and wait for a reported one's verdict "
               "(method/the-loop.md); then factory board jobs %s for the rest.")
PLACE_LINE = ("%s can be picked now%s: pick it, hand it to its own subagents in the background, and end your turn "
              "(method/the-loop.md). factory board jobs %s")
PLACES_LINE = ("You have a place for each of these %d orders now: %s. Pick each in that order, hand each to its own "
               "subagents in the background, and end your turn (method/the-loop.md). factory board jobs %s")
START_PLACES_LINE = ("Your session is clear, and you have a place for each of these %d orders now: %s. Pick each in that "
                     "order, hand each to its own subagents in the background, and end your turn (method/the-loop.md). "
                     "factory board jobs %s")
RULE_SEVERAL_LINE = ("%d reports wait for your verdict: rule these %d at once, the longest waiting first, "
                     "each through its own order-inspector (%s), and file each verdict by itself; any "
                     "other waits its turn (method/inspection.md). factory board jobs %s")
RULE_ONE_LINE = ("%s waits for your verdict: rule it now, through an order-inspector of its own, beside your check; the check goes on "
                 "as it is (method/closing-a-phase.md). factory board jobs %s")
CHECK_BESIDE_LINE = "%s came in while your check runs: pick and end each beside it; the check goes on as it is. factory board jobs %s"
RULE_BESIDE_LINE = ("Those your order-inspectors are on go on as they are: start one for each of the others, and end your "
                    "turn")
NOBODY_LINE = ("%s: %s picked and none of your subagents is running, and your turn has ended with nothing filed for "
               "%s. Dispatch each again to its subagents, or end it on a form (method/the-loop.md).")


UNREADABLE_LETTER = (
    "The kit cannot read the input box in any agent's session (%s) since %s, so it types nothing that it can check: no "
    "line it sends is counted told, and the factory does little or no work.\n\nThe likely cause is a change in how the "
    "CLI draws its screen (it updates itself). Two ways through:\n\n- a restart: `factory restart <agent>` for each, or "
    "`factory down` then `factory up`; if the CLI updated itself, a restart runs the new version;\n- the release's way "
    "back: `factory down`, then `python3 %s` (it says what it would do; `--apply` goes back).\n\nHealth names each "
    "agent whose box cannot be read. This letter is one for this stall; the next stall gets its own.\n")


def unreadable(config, state, boxes, lanes, now):
    """v20.4 (K3): a screen the kit cannot read is said at once. boxes: {stem: whether its box was read}, for each
    list-working agent whose session is up. Each whose turn is over and whose box cannot be found is one Health finding
    from the first pass, kept while that holds. When no agent's box can be read (two or more up, none read), the owner
    gets one letter for that stall once it has stood launcher.unreadable_letter_minutes. -> [(stem, what)]."""
    import fleetwatch
    import floor
    out = []
    seen = state.setdefault("unreadable", {})
    for stem in list(seen):
        if stem not in boxes or boxes[stem] or not fleetwatch.turn_over(lanes.get(stem)):
            seen.pop(stem)
    for stem, read in sorted(boxes.items()):
        if read or not fleetwatch.turn_over(lanes.get(stem)):
            continue
        since = seen.setdefault(stem, now)
        floor.find(config, stem, "the kit cannot read %s's input box (its turn is over): lines to it are typed only "
                   "where its own sign of a turn can judge them, and anything it is sent may not go in; look at the "
                   "session (tmux attach -t %s); a restart may draw it again" % (stem, config.session(stem)), now,
                   cause={"kind": "unreadable", "agent": stem, "since": since})
        out.append((stem, "its input box cannot be read: on Health"))
    stall = state.get("stall") or {}
    if len(boxes) >= 2 and not any(boxes.values()):
        stall = state["stall"] = stall or {"since": now}
        bound = float(config.launcher.get("unreadable_letter_minutes", 5)) * 60
        if not stall.get("lettered") and halt.elapsed(config, stall["since"], now) >= bound:
            import wayback
            body = UNREADABLE_LETTER % (", ".join(sorted(boxes)), time.strftime("%Y-%m-%d %H:%M", time.localtime(
                stall["since"])), os.path.join(wayback.point_dir(config), "back.py"))
            if fleetwatch.write_report(config, config.owner_mailbox, "screens-unreadable",
                                       "the kit cannot read any agent's screen", body, len(boxes), now,
                                       ceiling=False, kind="unreadable_report"):
                stall["lettered"] = now
                out.append(("*", "no agent's input box can be read: the owner's letter"))
    else:
        state.pop("stall", None)
    return out


def owner_letter(config, slug, subject, body, now):
    """The first-day faults brief (K3): one of the loop's letters to the owner, from `factory`, under the day's ceiling.
    None while the monitor's heartbeat is stale: a stop of the monitor gets its one letter, K1's, and the rest is on
    Health. -> True when written."""
    import fleetwatch
    if fleetwatch.monitor_stale(config, now):
        return False
    return fleetwatch.write_report(config, config.owner_mailbox, slug, subject, body, 1, now)


def ends_untold(config, rec, state, ends, told_now, holding, gate_shut, now):
    """The first-day faults brief (K3): an agent whose order ended (done, stuck or held) with work left on its list is
    cleared and told. Done with once it has been (a start line or a tell typed), has picked again, or has nothing left
    to take up (in a pace hold, nothing that goes on); past board.told_minutes, counted on the halt's clock, Health
    names it (red, kept while that holds) and the owner gets one letter. Nothing is named while the usage gate is shut:
    nothing can be typed then. -> [(stem, what)]."""
    import floor
    bound = config.board.get("told_minutes", 10)
    out = []
    for stem, e in sorted(ends.items()):
        picked = any(o.get("agent") == stem and o["status"] == "picked" for o in rec.orders.values())
        work = [o for o in work_on_list(config, rec, stem, now) if not holding() or goes_on(o)]
        if stem in told_now or picked or not work:
            ends.pop(stem)
            continue
        if e.get("named") or halt.elapsed(config, e["since"], now) < bound * 60 or gate_shut():
            continue
        e["named"] = True
        floor.find(config, stem, "%s's order %s ended over %d min ago and %s has not been cleared and told of %s on its "
                   "job list: look at its session, or factory restart %s starts a clean one that reads its list"
                   % (stem, e.get("order"), bound, stem, work[0]["id"], stem), now,
                   cause={"kind": "untold", "agent": stem, "since": e["since"]})
        owner_letter(config, "not-told", "%s not told after %s ended" % (stem, e.get("order")),
                     "%s's order %s ended over %d minutes ago and the kit has not cleared it and told it of %s, on its "
                     "job list. It is on Health while that holds. Look at its session, or factory restart %s."
                     % (stem, e.get("order"), bound, work[0]["id"], stem), now)
        out.append((stem, "not cleared and told %d min after %s ended: on Health" % (bound, e.get("order"))))
    return out


def took(check, lane):
    """Whether the clear a check records took (A7). With the monitor's session id on the lane: a session other than
    the one the clear was typed into, begun at or after it; a reading of the old session says nothing (it may still
    be arriving after the new one began), and the check stays open. With no session id: the context check, a call
    since the clear at under CLEAR_TOOK of the context before (F7: a short order's clear can fail it). Once a check
    is judged it is gone, so a later reading of the old session never undoes a clear that took."""
    session, t0 = lane.get("session"), lane.get("session_t0")
    if session is not None:
        return session != check.get("session") and t0 is not None and t0 >= check["at"]
    return (lane.get("last_call") or 0) > check["at"] and (
        check.get("ctx") is None or (lane.get("context_tokens") or 0) < check["ctx"] * CLEAR_TOOK)


def in_line(config):
    """v2.0.0 (part 4, K3): {agent: what each of its subagents in line for a place is for}: told when one is free (place_tells)."""
    import places
    import seats
    out = {}
    for c in seats.waiting(config) if places.enabled(config) else ():
        if c.get("tidy"):
            continue                              # its housekeeping holds up no order
        out.setdefault(c["stem"], []).append(c.get("order"))
    return out


def not_in_line(config, picked, stem, line):
    """The orders of an agent's picked that wait for no place: the others are not to be tried again before the kit tells it."""
    import seats
    return seats.count.not_in_line(picked, line[stem], config.agents[stem]["type"] == "inspector") if stem in line else picked


def resume_tells(config, rec, state, lanes, running, gate_shut, send, skip, typed_now, now):
    """V20, the halt (H4): after a resume, each list-working agent with an order picked whose turn is over is told once
    to go on with it, in turn (launcher.stagger_seconds between two tells, as factory up starts sessions), before the
    mail pass's lines. The tell is the loop's own record of the order told in that session (`nudged`), so the stopped
    line is not typed for it too: one tell for each order, counting the resume's own (the rulings of 2026-12-10
    evening, 8). Under a shut gate nothing is typed, and the tells wait until it opens. -> [(stem, what)]."""
    import fleetwatch
    resumed = halt.last_resumed(config)
    only = None
    if resumed is not None and state.get("resume_told") == resumed:
        only = set(state.get("resume_owed") or [])    # the review of #53: only the tells that did not go in
        if not only:
            return []
    if resumed is None:
        return []
    if gate_shut():
        return [("*", "not told to go on after the resume at %s: the usage gate is shut" % resumed)]
    nudged = state.setdefault("nudged", {})
    out, first, owed, line = [], True, [], in_line(config)
    for stem, a in sorted(config.agents.items()):
        if a["type"] not in LIST_TYPES or stem in skip or (only is not None and stem not in only):
            continue
        picked = sorted((o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "picked"), key=naming.sort_key)
        picked = not_in_line(config, picked, stem, line)
        if not picked:
            continue
        oid, lane = picked[0], lanes.get(stem) or {}
        key = "%s@%s" % (oid, lane.get("session"))
        if not running(stem):
            out.append((stem, "%s picked, its session is not up: not told to go on" % oid))
        elif (nudged.get(stem) or {}).get("key") == key:
            out.append((stem, "%s picked, already told in this session: not told again" % oid))
        elif not fleetwatch.turn_over(lane):
            out.append((stem, "%s picked, its turn runs: not told to go on" % oid))
        else:
            if not first:
                halt.pause(config.launcher["stagger_seconds"])
            first = False
            check = next((i for i in picked if rec.orders[i].get("kind") == "phase"), None)     # v22.3 (K6): its own ending
            rest = [i for i in picked if i != check]
            said = [CHECK_RESUMED % (check, check, check)] if check else []
            got = send(stem, " ".join(said + ([GO_ON_LINE % (rest[0], rest[0])] if rest else [])))
            if not went_in(got):                  # v20.3 (K1): told only when it went in; the review of #53: and the
                out.append((stem, "not told to go on with %s: did not go in (%s)" % (oid, not_in(got))))
                owed.append(stem)                 # resume's tells are owed until every one has gone in
                continue
            nudged[stem] = {"key": key, "at": now, "order": oid}
            typed_now.add(stem)
            out.append((stem, "told to go on with %s after the resume" % oid))
    state["resume_told"], state["resume_owed"] = resumed, owed
    return out


def can_be_told(config, rec, state, lane, stem):
    """v21.5 (K1): whether a room's session can be told of orders now: at its own prompt (its subagents' turns do not hold
    the tell back), no clear or start line owed first, no housekeeping run open, which is never typed into, and with
    nothing in work, a work order at the top of its list (the idle tell's rules)."""
    import fleetwatch
    import housekeep
    import places
    if not fleetwatch.own_turn_over(lane):
        return False
    if stem in (state.get("starts_owed") or {}) or stem in (state.get("clears_owed") or {}):
        return False
    if places.busy(rec, stem):
        return not housekeep.open_run(config, stem)
    return work_first(config, rec, stem)


def work_first(config, rec, stem):
    """v21.5 (K1): a work order at the top of its list and no housekeeping run open: what the idle tell names, or starts a
    session with."""
    import housekeep
    import places
    top = work_on_list(config, rec, stem)
    return bool(top) and places.is_work(top[0]) and not housekeep.open_run(config, stem)


def room_tell(config, rec, state, lane, stem, names, send, now, box=True):
    """v21.5 (K1): a room at its own prompt told, once for a set, every order it has a place for. box:
    whether its input box could be read this pass. -> [(stem, what)]"""
    import fleetwatch
    import places
    if not names:                                 # nothing to take: the same set, offered again later, is told again;
        # not to one named on Health while its place is only offered to another
        if not (same_places(state, rec, stem, names, lane.get("session")) and still_its(config, rec, state, stem, now)):
            offers_end(state, now, rec, stem)
        return []
    if not can_be_told(config, rec, state, lane, stem):
        return []
    unsent = state["places_unsent"] = [s for s in state.get("places_unsent") or () if s != stem]
    if same_places(state, rec, stem, names, lane.get("session")):
        return []
    if not places.busy(rec, stem):                # nothing in work: what tops its list comes first, and a
        top = work_on_list(config, rec, stem, now)     # housekeeping run is never typed into (can_be_told); a work order
        if not top or not places.is_work(top[0]):    # there is no bar: with the score off the pick's first may differ
            return []
    if not box and not fleetwatch.turn_over(lane):    # nothing to judge the line by while its subagents run
        unsent.append(stem)
        return [(stem, "not told, its input box cannot be read and its subagents run: %s" % ", ".join(names))]
    o = rec.orders[names[0]]                      # a denial back on its list is named alone, with what failed
    line = places_line(config, rec, stem, names) if places.order_class(rec, o) else tell_line(rec, o, stem)
    got = send(stem, line)
    line_unsent(state, stem, got, line, names)
    if not went_in(got):
        unsent.append(stem)
        return [(stem, "not told, its line did not go in (%s): %s" % (not_in(got), ", ".join(names)))]
    session, old = told_session(state, stem, lane.get("session"))
    told_places(state, rec, stem, names, session, now, old)
    return [(stem, "told of %d it has places for: %s" % (len(names), ", ".join(names)))]


def still_its(config, rec, state, stem, now):
    """Of the orders a room was told, those it may still pick, whether or not this pass offers their places to another."""
    import places
    if stem in (state.get("aside") or ()):
        return []
    return [i for i in ((state.get("places_told") or {}).get(stem) or {}).get("orders") or ()
            if (rec.orders.get(i) or {}).get("status") == "open"
            and places.refusal(config, rec, stem, i, None, now, state.get("aside") or ()) is None]


def not_taken(config, rec, state, offer, holding, now):
    """v21.5: a room told of orders it has places for that picks none of them in board.told_pick_minutes is named on
    Health, while that holds; it is not told the same set again. Counted only while the watcher turns, no hold stands and
    an order named is still its to pick. -> [(stem, what)]"""
    import floor
    import places
    out = []
    for stem, t in sorted((state.get("places_told") or {}).items()):
        left = [i for i in t.get("orders") or [] if i in (offer.get(stem) or [])]
        if any(not places.unpicked(rec.orders.get(i)) for i in t.get("orders") or []):
            t["answered"] = True
        if t.get("named") and not t.get("answered") and not left and not holding():    # its place offered to another
            left = still_its(config, rec, state, stem, now)
        if t.get("answered") or not left or holding():
            t.update(waited=0, last=now, named=False)
            continue
        t.update(waited=places.counted(config, t.get("waited"), t.get("last"), now), last=now)
        bound = config.board.get("told_pick_minutes", 15)
        if t["waited"] >= bound * 60 and not t.get("named"):
            t["named"] = True
            floor.find(config, stem, "%s was told of %s, each with a place for it, and has picked none in over %d min: "
                       "look at its session, or factory restart %s starts a clean one that reads its list"
                       % (stem, ", ".join(left), bound, stem), now,
                       cause={"kind": "not taken", "agent": stem, "since": t["at"]})
            out.append((stem, "told of %s, none picked in %d min: on Health" % (", ".join(left), bound)))
    return out


def several_tells(config, rec, state, lanes, running, gate_shut, holding, send, busy_now, listening, now, offer,
                  boxes=None, reached=None):
    """v21 (K2, K4): told once, between its turns, what a place lets it take beside what it has in work: a room every
    order it has a place for (v21.5, K1: offer, places.fill's), the inspector how many reports it may rule at once
    when that is more than one; v22.2 (K2): and each report that comes in while its order-inspectors are at work, at its
    own prompt, so a report never waits for another's inspection to end. reached: each agent told is added to it."""
    import fleetwatch
    import housekeep
    import places
    out = []
    told = state.setdefault("several_told", {})
    if gate_shut():
        return out
    hold = holding()
    for stem, a in sorted(config.agents.items()):
        checking = any(o.get("agent") == stem and o.get("kind") == "phase" and o.get("status") == "picked" for o in rec.orders.values())
        if hold and not checking:                 # v22.3 (K6): beside a check, what a hold lets go on is told in a hold too
            continue
        if a["type"] == "room" and places.multi(config, stem):
            if not running(stem):                 # down: its next session is told afresh
                offers_end(state, now, rec, stem)
            elif stem not in busy_now:
                before = (state.get("places_told") or {}).get(stem)
                out.extend(room_tell(config, rec, state, lanes.get(stem) or {}, stem, offer.get(stem) or [], send, now,
                                      (boxes or {}).get(stem, True)))
                after = (state.get("places_told") or {}).get(stem)
                if reached is not None and after and after is not before:
                    reached.add(stem)             # told of its next order: no ending is left untold (ends_untold)
            continue
        if not (places.multi(config, stem) or checking) or stem in busy_now or stem in listening or not running(stem):
            told.pop(stem, None) if not running(stem) else None
            continue
        lane = lanes.get(stem)
        at_work = not fleetwatch.turn_over(lane)     # its subagents, or itself: only at its own prompt is it told
        cap = config.fresh_for(stem).get("threshold")
        if at_work and cap and ((lane or {}).get("context_tokens") or 0) > cap:
            continue                              # past its context's threshold: those it is on end, and it is cleared
        if at_work and (not fleetwatch.own_turn_over(lane) or not (boxes or {}).get(stem, True)
                        or stem in (state.get("starts_owed") or {}) or stem in (state.get("clears_owed") or {})
                        or housekeep.open_run(config, stem)):
            continue
        fresh = [o for o in sorted(rec.orders.values(), key=lambda o: naming.sort_key(o["id"])) if checking and o.get("agent") == stem
                 and o.get("status") == "open" and o.get("kind") != "phase" and (goes_on(o) or not hold)
                 and "beside:" + told_key(o) not in (told.get(stem) or [])]
        if fresh:                                 # v22.3 (K6): a merge or a question does not wait out a phase's check
            names = ", ".join(o["id"] for o in fresh)
            got = send(stem, CHECK_BESIDE_LINE % (names, stem))
            if went_in(got):
                told[stem] = ((told.get(stem) or []) + ["beside:" + told_key(o) for o in fresh])[-20:]
                reached is None or reached.add(stem)
                out.append((stem, "told: beside its check, " + names))
            else:
                out.append((stem, "not told, its line did not go in (%s): %s" % (not_in(got), names)))
            continue
        waiting = [o for o in places.to_rule(rec) if o.get("agent") != stem or o.get("kind") == "met"]
        ruling, queued, _ = places.to_rule_now(config, rec, stem, now)   # v21.2 (K2): up to board.inspector_rulings,
        n = len(ruling)                                              # on the places the reports hold
        if n < (1 if checking else 2):               # v22.3 (K6): beside a phase's check, hours long, one is told too
            continue
        key = "rule:" + ",".join(o["id"] for o in ruling)
        if (at_work or key in (told.get(stem) or [])) and all(
                told_since_report(state, stem, o, lane) for o in ruling):
            continue
        line = RULE_SEVERAL_LINE % (len(waiting), n, ", ".join(o["id"] for o in ruling), stem) if n > 1 else (
            RULE_ONE_LINE % (ruling[0]["id"], stem))
        if at_work:
            line += ". " + RULE_BESIDE_LINE
        got = send(stem, line)
        if not went_in(got):
            out.append((stem, "not told, its line did not go in (%s): %s" % (not_in(got), key)))
            continue
        told[stem] = ((told.get(stem) or []) + [key])[-20:]
        tell_said(state, stem, [o["id"] for o in ruling], now)
        reached is None or reached.add(stem)      # v2.0.0 (part 4): no second line in this pass, of a place for one of those
        out.append((stem, "told: " + key))
    return out


def place_tells(config, state, lanes, running, gate_shut, send, busy_now, now, boxes=None):
    """v2.0.0 (part 4, K3): an agent whose subagent was refused for want of a place is told when one is free for it, at its own prompt
    (its other subagents may run). -> [(stem, what)]"""
    import fleetwatch
    import housekeep
    import places
    import seats
    if not places.enabled(config) or gate_shut():
        return []

    keeper = {c["stem"] for c in seats.waiting(config) if not c.get("order")}      # the run's own housekeeper may be what waits
    def may(stem):
        """Why it cannot be told in this pass, or None."""
        if not running(stem):
            return "its session is down"
        if stem in busy_now or stem in (state.get("starts_owed") or {}) or stem in (state.get("clears_owed") or {}):
            return "another line goes to it first"
        if not fleetwatch.own_turn_over(lanes.get(stem)):
            return "its turn is not over"
        if not (boxes or {}).get(stem, True):
            return "its input box cannot be read"
        return "its housekeeping runs" if stem not in keeper and housekeep.open_run(config, stem) else None
    return seats.tells(config, now, send, may)


def stopped_agents(config, rec, state, lanes, running, gate_shut, send, cleared_now, bound, now, listening,
                   holding=lambda: False, typed_now=None, other_line=()):
    """The third review of #44 (2): the kit goes by the monitor's lane and the board, not only by what an agent
    registers. A list-working agent whose session is up and whose lane has read idle (its turn over) for
    board.stopped_minutes has stopped:
      - with no order picked or awaiting its verdict, it listens as an agent registered idle does (2b: added to
        `listening`, told once of the work on its list); told, then stopped the same time again with that work still
        on its list, it is one finding on Health, kept while that holds (the fifth review of #44, S4);
      - with an order picked, it is typed STOPPED_LINE (a room with nothing running NOBODY_LINE, to go on), once for that order in that session; still picked and stopped
        the same time again, it is one finding on Health, kept while that holds (2a).
    A session not up with an order picked is a finding after the same time. Nothing is typed while the gate is shut.
    v20.4 (K5): an idle lane first seen is counted from its turn's end (the Stop hook's stamp, in this session), where
    that is known and later than the loop last saw it working or typed into it, so a watcher restart does not cost
    board.stopped_minutes again and a line typed still starts the count again. typed_now: each agent typed to is added
    to it (v21.5). other_line: each a start's line went to in this pass, or is owed: a room among them is not hurried. -> [(stem, what)]."""
    import floor
    stopped = state.setdefault("stopped", {})
    stuck = state["stuck"] = {}                       # v2.0.0 (part 4, K6): the rooms told to go on that did not (bin/roomwatch.py)
    reset = state.setdefault("stopped_reset", {})     # v20.4 (K5): when the loop last saw it busy, or typed into it
    down = state.setdefault("down", {})
    nudged = state.setdefault("nudged", {})
    looked_at, state["stopped_looked"] = state.get("stopped_looked"), now
    import places
    import roomwatch
    import typist
    missed = places.missed(looked_at, now, state.get("looked_pace")) or roomwatch.shut_since(config, looked_at)
    state["looked_pace"] = now - looked_at if looked_at is not None else None
    line = in_line(config)
    found = {}
    out = []
    for stem, a in sorted(config.agents.items()):
        if a["type"] not in LIST_TYPES:
            continue
        lane = lanes.get(stem) or {}
        up = running(stem)
        picked = sorted((o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "picked"), key=naming.sort_key)
        busy = picked or [o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "reported"
                          and o.get("kind") != "met"]    # a check order waits on its own ruling (#45, fourth review)
        if not up:
            stopped.pop(stem, None)
            if picked:
                since = down.setdefault(stem, {"since": now, "order": picked[0]})["since"]
                if halt.elapsed(config, since, now) >= bound:
                    floor.find(config, stem, "%s has %s picked and its session is not up (for over %d min): nothing "
                               "works it; factory restart %s, or factory board stuck %s --where ... --why ..., then factory board "
                               "free %s" % (stem, picked[0], bound // 60, stem, picked[0], picked[0]), now,
                               cause={"kind": "stopped", "agent": stem, "order": picked[0]})
                    found[stem] = picked[0]
            else:
                down.pop(stem, None)
            continue
        down.pop(stem, None)
        if stem in line:                          # another order of its, with none in line, is asked for its ending as ever
            picked = busy = not_in_line(config, picked, stem, line)
        if lane.get("state") != "idle" or lane.get("subs_running") or stem in cleared_now or stem in line and not picked:
            stopped.pop(stem, None)
            reset[stem] = now                     # v20.4 (K5): its count starts again after this pass, not before
            continue
        s = stopped.get(stem)
        if not s or s.get("session") != lane.get("session"):
            since, ended, t0 = now, turn_ended(config, stem), lane.get("session_t0")
            if (ended is not None and ended <= now and (t0 is None or ended >= t0)
                    and ended >= reset.get(stem, ended)):
                since = ended                     # v20.4 (K5): from its turn's end, not the watcher's start
            s = stopped[stem] = {"since": since, "session": lane.get("session")}
        soon = again = bound
        quick = bool(picked) and a["type"] == "room" and not lane.get("pane") and stem not in line
        quick = quick and not typist.at_prompt(config, stem)      # the owner answers that
        if stem in other_line and halt.elapsed(config, s["since"], now) < bound:
            quick = False
        # a pane's lane does not say whether subagents run; one in line for a place would lose it with its session
        if quick:                                 # v2.0.0 (part 4, K6): one session answers for many repositories
            if roomwatch.at_work(config, stem, now=now) or roomwatch.looked_at(config.session(stem)):       # it waits for what runs, or its owner reads it
                quick, s["held"] = False, now
                if halt.elapsed(config, s["since"], now) < bound:
                    continue
        if quick:
            # told, and started again, within so many, by a watcher that looks each MAIL_EVERY seconds
            import fleetwatch
            told_in_, over_in = config.watch["room_notice_minutes"] * 60, config.watch["room_restart_minutes"] * 60
            soon, again = max(0, told_in_ - fleetwatch.MAIL_EVERY), max(60, over_in - told_in_ - fleetwatch.MAIL_EVERY)
            n = nudged.get(stem) or {}
            if s["since"] <= n.get("at", 0) < (lane.get("last_call") or 0):      # it went on, and ended, between two looks
                s["since"] = max(lane["last_call"], min(now, turn_ended(config, stem) or 0))
                s.pop("tried", None)
        held = quick and s.get("held") or 0       # until then something of its ran, or its owner read it: it is told from there, afresh
        if quick and roomwatch.just_ended(config, stem, now):      # the next turn may begin by itself
            continue
        idle_for = halt.elapsed(config, max(s["since"], held), now)
        if idle_for < soon:
            continue
        if not busy:
            listening.add(stem)
            told_at = (state.get("told_at") or {}).get(stem)
            if ((state.get("told_session") or {}).get(stem) == lane.get("session") and told_at is not None
                    and halt.elapsed(config, max(told_at, s["since"]), now) >= bound):
                work = [o["id"] for o in work_on_list(config, rec, stem, now)    # the first review of #49 (gate 2): in a
                        if not holding() or goes_on(o)]                      # hold, only what goes on is its to take
                if work:                              # the fifth review of #44 (S4): told once, nothing taken since
                    floor.find(config, stem, "%s was told of %s on its job list and its turn ended with nothing "
                               "picked: its session has sat idle over %d min since, and it is told once a session; "
                               "look at the session, or factory restart %s starts a clean one that reads its list"
                               % (stem, work[0], bound // 60, stem), now,
                               cause={"kind": "stopped", "agent": stem, "order": "told:" + work[0]})
                    found[stem] = "told:" + work[0]
                    out.append((stem, "told of %s, nothing picked: on Health" % work[0]))
            continue
        if not picked:
            continue
        oid = picked[0]
        several = len(picked) > 1                 # v21 (K3): nobody answers for several orders in work: named all
        if several:
            oid = ", ".join(picked)
        key = "%s@%s" % (oid, lane.get("session"))
        n = nudged.get(stem) or {}
        # it went on when told, and stopped again: told again, three times at most in a row
        went_on = quick and s["since"] > n.get("at", 0) and (lane.get("last_call") or 0) > n.get("at", 0)
        afresh = n.get("key") != key or held > n.get("at", 0) or went_on and s["since"] - n["at"] >= bound
        if afresh or went_on and n.get("times", 1) < 3:
            if gate_shut():
                out.append((stem, "stopped with %s picked; not typed, the usage gate is shut" % oid))
                continue
            if typed_now is not None:
                typed_now.add(stem)               # gone in or not: no second line this pass
            check = next((i for i in picked if (rec.orders.get(i) or {}).get("kind") == "phase"), None)     # v22.3 (K6): it has
            rest = [i for i in picked if i != check]                                                      # its own ending
            said = [CHECK_LINE % (check, check, check)] if check else []
            said += [NOBODY_LINE % (stem, ", ".join(rest), "any of them" if len(rest) > 1 else "it") if len(rest) > 1 or quick else STOPPED_LINE % ((rest[0],) * 3)] if rest else []
            got = send(stem, " ".join(said))
            if not went_in(got):                  # v20.3 (K1): told only when it went in
                out.append((stem, "stopped with %s picked: its line did not go in (%s)" % (oid, not_in(got))))
                if quick and got[0] in (typist.HELD, typist.BUSY, typist.UNREAD, typist.UNSEEN, typist.DISPUTED):      # it takes no line: nothing else would say so
                    tried = s["tried"] = now if missed or held > s.get("tried", now) else s.get("tried", now)
                    if halt.elapsed(config, tried, now) >= again:
                        stuck[stem] = {"order": oid, "session": lane.get("session"), "since": s["since"], "at": tried}
                        out.append((stem, "stopped with %s picked, and takes no line: to be started again" % oid))
                continue
            s.pop("tried", None)
            nudged[stem] = {"key": key, "at": now, "order": oid, "times": 1 if afresh else n.get("times", 1) + 1}
            out.append((stem, "stopped with %s picked: told its endings" % oid))
            continue
        if missed:
            n["unseen"] = now                     # the gate was shut meanwhile, or the factory halted: it could not go on
        if quick and halt.elapsed(config, max(n["at"], s["since"], n.get("unseen", 0)), now) >= again:
            stuck[stem] = {"order": oid, "session": lane.get("session"), "since": s["since"], "at": now}
            out.append((stem, "stopped with %s picked, and told: to be started again" % oid))
        if halt.elapsed(config, max(n["at"], s["since"]), now) >= bound:
            floor.find(config, stem, "%s has %s picked and its turn has ended with nothing filed, after a line naming "
                       "its endings: its session is idle and the order is not worked; look at the session, or factory "
                       "board stuck %s --where ... --why ..., then factory board free %s" % (stem, oid, oid, oid), now,
                       cause={"kind": "stopped", "agent": stem, "order": oid})
            found[stem] = oid
            out.append((stem, "stopped with %s picked: on Health" % oid))
    for stem in list(nudged):                     # an order no longer picked by it: done with
        ids = str(nudged[stem].get("order") or "").split(", ")
        if any(((rec.orders.get(i) or {}).get("status"), (rec.orders.get(i) or {}).get("agent")) != ("picked", stem)
               for i in ids):
            nudged.pop(stem)
    state["stopped_found"] = found
    return out


def read_lanes(config, now):
    """The monitor's lanes (none under a stale heartbeat, the fourth review of #44, finding 5), with a pane lane for
    each agent the monitor leaves out (finding 1). The first-day faults brief (K2): with no monitor lanes at all (no
    database, an unreadable one, or a heartbeat gone stale), every list-working agent gets its pane lane, so the loop
    still clears and tells by the kit's own evidence; an agent whose pane cannot be read gets none."""
    try:
        import fleetwatch
        lanes = fleetwatch.fresh().read_lanes(config, now)
    except Exception:
        lanes = {}
    return pane_lanes(config, lanes, now, every=not lanes)


TURN_SLACK_SECONDS = 30        # the fifth review of #44 (S3): the pane may print this long after the Stop hook ran


def turn_ended(config, stem):
    """The fifth review of #44 (S3): when the Stop hook last let this agent's turn end (drain-inbox.sh stamps
    <drain.state_dir>/<stem>.turn-ended), or None."""
    try:
        where = os.path.join(KIT, "hooks", "drain_inbox")
        if where not in sys.path:
            sys.path.insert(0, where)
        import drain_settings
        return os.path.getmtime(os.path.join(drain_settings.state_dir(config.drain["state_dir"]), stem + ".turn-ended"))
    except Exception:
        return None


def turn_worked(config, stem):
    """The third review of #45 (4): when this agent's session last ran a tool or waited at a permission prompt
    (record.py stamps <drain.state_dir>/<stem>.turn-worked; a session's start or end takes it away), or None."""
    try:
        where = os.path.join(KIT, "hooks", "drain_inbox")
        if where not in sys.path:
            sys.path.insert(0, where)
        import drain_settings
        return os.path.getmtime(os.path.join(drain_settings.state_dir(config.drain["state_dir"]), stem + ".turn-worked"))
    except Exception:
        return None


def pane_lanes(config, lanes, now, activity=None, every=False):
    """The fourth review of #44 (1): the monitor leaves the millwright out of its roster, so it has no lane, and the
    loop never saw its turn end. Its tmux pane stands in: idle once it has printed nothing for PANE_QUIET_SECONDS and
    the Stop hook has let its turn end since it last printed (the fifth review, S3: a prompt or a long silent call is
    quiet too) or since it last worked (the third review of #45, 4: a redraw prints with no turn), working before; no
    session id and no context, so a clear is judged taken by a print since it (took())."""
    out = dict(lanes or {})
    for stem, a in config.agents.items():
        if (a["type"] != "millwright" and not (every and a["type"] in LIST_TYPES)) or out.get(stem):
            continue                              # K2 (first-day faults): every: no monitor lanes at all
        try:
            import fleetwatch
            t = (activity or (lambda s: fleetwatch.session_activity(config, s)))(stem)
        except Exception:
            t = None
        if t is None:
            continue
        ended = turn_ended(config, stem)          # the fifth review (S3): quiet is not over; the Stop hook says so
        worked = turn_worked(config, stem)        # the third review of #45 (4): a print with no work since is no turn
        over = (now - t >= PANE_QUIET_SECONDS and ended is not None
                and (ended >= t - TURN_SLACK_SECONDS or worked is None or worked <= ended))
        out[stem] = {"state": "idle" if over else "working", "last_call": t,
                     "context_tokens": None, "session": None, "session_t0": None, "subs_running": 0, "pane": True}
    return out


def _reported_to(o, stem):
    """Whether the order is a report this inspector rules on, not one it works itself: another's, or a check order,
    which carries its own name."""
    return o.get("agent") not in (stem, None) or o.get("kind") == "met"


def loop_pass(config, now=None, send=None, running=None, start=None, gate_shut=None, lanes=None, holding=None,
              seen=None):
    """One pass over every list-working agent. -> [(stem, what)]. send(stem, keys) types a line into the session;
    running(stem) says whether its session is up (a session that is down starts clear at its next start); start(stem,
    line) starts an idle agent's session with the line; gate_shut() is the usage gate (shut: nobody is started).

    K3: a held order whose last link resolved is freed (held -> open, the board's one change here). The review of
    #44: only an idle agent is told, once, by starting it or by its line in its emptied session; a working agent reads
    its list at its next clear. lanes ({stem: {state, context_tokens, last_call, session, session_t0}}, the monitor's):
    a clear is typed only once the session's turn has ended (state idle), and is checked by took(): a newer session
    seen (A7), or, with no session id, a call since it at under CLEAR_TOOK of the context before; one that does not
    take in CLEAR_CHECK_MINUTES is never typed again, and Health says so once; it blocks no tell (F7). After
    an idle registration the kit types `/clear` and nothing else.

    v20.3 (K1): every line goes through the one sender, and counts only when it went in (went_in): a clear or a tell
    that did not is owed again at the next pass. /clear and the start line are two steps: the start line is typed
    only once the new session is seen (seen(stem, since), the SessionStart hook's stamp, within
    launcher.clear_seen_seconds); until then it is owed (state starts_owed). A box holding the kit's own unsent text
    is put right before anything is typed (typist.settle). An agent whose clears did not take is not left silent: at
    an order's end it is told its list in the session it has (FAILED_LINE)."""
    import board
    now = time.time() if now is None else now
    refused = halt.door(config)                   # V20, the halt (H2): a halted factory's loop runs nothing
    if refused:
        return [("*", "not: " + refused)]
    stamped = seen is not None or send is None    # v20.3 (K1): a clear judged by the new session's stamp too
    if seen is None:                              # ... but a test's own send has no session to see
        if send is None:
            import typist
            seen = lambda stem, since, bound=None: typist.new_session(config, stem, since, bound)   # noqa: E731
        else:
            seen = lambda stem, since, bound=None: True                                           # noqa: E731
    settle = send is None                         # v20.3 (K1): the boxes are read only by the real sender
    send = send or (lambda stem, keys: tmux_send(config, stem, keys,   # the review of #53: a line left in the box
                                                 enter_left=not (gate_shut() or holding()),    # gets no Enter then
                                                 lane=lanes.get(stem)))   # v20.4 (K2): no box, judged by its lane
    if running is None:
        import agentup
        running = lambda stem: tmux_running(config, stem)                      # noqa: E731
        sighted = lambda stem: agentup.sighted(config.session(stem))           # noqa: E731
    else:
        sighted = running
    if start is None:
        import floor
        start = lambda stem, line: floor.session_start(config, stem, line)     # noqa: E731
    if gate_shut is None:
        import fleetwatch
        gate_shut = lambda: fleetwatch.gate_is_shut(config, now)               # noqa: E731
    if holding is None:                           # v19.6 (K1): the pace; a hold tells of no new order
        import fleetwatch
        holding = lambda: fleetwatch.pace_holds(config, now)                   # noqa: E731
    vault = config.vault_dir
    import floor
    floor.starts_seen(config, sighted)            # v21.8: a board or none: a context restart that failed is named too
    if not board.exists(vault):
        return []
    lanes = read_lanes(config, now) if lanes is None else lanes
    state0 = read_state(config)
    if not state0.get("v20_3_unpicked"):          # v20.3 (K2), the install's catch-up, once: a reported order `pick`
        board.unpick_reported(vault, now)         # took is reported again, where a ruling reaches it
        state0["v20_3_unpicked"] = now
        write_state(config, state0)

    def forget(stems):                            # v2.0.0 (part 6, K1): told of an order whose pick a restart of the whole factory refused
        for stem in stems:
            for part in ("told", "told_session", "told_at", "several_told"):
                (state0.get(part) or {}).pop(stem, None)
            tells_end(state0, ((state0.get("told_orders") or {}).pop(stem, None) or {}).get("orders") or [], now)
            offers_end(state0, now, stem=stem)
        write_state(config, state0)
    import restarts
    restarts.tell_again(config, forget)
    spec_said = None
    try:
        board.unmeet(vault, now)                  # v2.0.0 (K4): what the spec says otherwise now is met no more
    except (OSError, ValueError) as problem:      # a page of the spec that cannot be read stops no pass: met stays as it is
        spec_said = "not: the spec could not be read for what it says of a met requirement (%s: %s)" % (type(problem).__name__, problem)
    freed = [oid for oid, frm, to in board.settle(vault, now) if (frm, to) == ("held", "open")]
    resolve_runs(config, vault, now)              # an order it frees is freed on the pass after
    resolve_kit_links(config, vault, now)
    rec = board.load(vault)
    state = read_state(config)
    tells = state.setdefault("tells", [])
    for oid in freed:
        o = rec.orders[oid]
        tells.append({"agent": o.get("agent"), "order": oid, "task": o.get("task")})
    agents = state.setdefault("agents", {})
    settled, sent_at_start, boxes = [("*", spec_said)] if spec_said else [], {}, {}
    if settle:                                    # v20.3 (K1): a box holding the kit's own unsent text, put right
        import fleetwatch
        import typist
        typist.new_pass()                         # v20.4 (K2): one line typed with no box, per agent, per pass
        for stem, a in sorted(config.agents.items()):
            if a["type"] not in LIST_TYPES or not running(stem):
                continue
            enter_ok = fleetwatch.turn_over(lanes.get(stem)) and not gate_shut() and not holding()
            what, detail = typist.settle(config, stem, now, enter_ok)   # the review of #53: never an Enter into a
            # turn, a shut gate or a hold; a /clear left there is emptied and owed all the same (the fifth round)
            if what == "sent":                    # that line went in: the pass does not type it again
                sent_at_start[stem] = detail
            if what == "emptied":                 # /clear run together with its line: nothing of it went in
                prev = state.setdefault("clears_owed", {}).get(stem) or {}    # the review of #53: an idle clear
                state["clears_owed"][stem] = {"why": prev.get("why") or "its box held the kit's lines unsent",
                                              "line": prev.get("line", True), "since": prev.get("since", now)}
                if prev.get("force"):             # review 2 of #57 (4): a forced clear stays forced
                    state["clears_owed"][stem]["force"] = prev["force"]
                state["clear_failed"] = [x for x in state.get("clear_failed") or [] if x != stem]
            if what:
                settled.append((stem, "its box held the kit's own text unsent: %s" % what))
            boxes[stem] = detail != "no box"
        settled += unreadable(config, state, boxes, lanes, now)
    typed, late = send, {}                        # late: {agent: a kept line that went in this pass}

    def counted_late(stem, sent):
        """v21.5: a line that names orders says their scores, so built again it may read otherwise: one that goes in
        after the pass that typed it is known by its hash, and counts as told."""
        t = (state.get("lines_unsent") or {}).get(stem) or {}
        if not sent or sent != t.get("hash"):
            return
        late[stem] = state["lines_unsent"].pop(stem)
        names = [i for i in t["names"] if i in rec.orders]
        if t["start"]:
            o = state.setdefault("starts_owed", {}).pop(stem, None) or {}
            out.append((stem, "told its start line: " + (o.get("why") or "owed")))
        if names:
            session, old = (None, t.get("old")) if t["start"] else told_session(
                state, stem, (lanes.get(stem) or {}).get("session"))
            told_places(state, rec, stem, names, session, now, old)
        told_now.add(stem)

    half = set()                                  # v21.5: agents with a line of this pass left in the box
    waited_on = []                                # v21.8: agents whose start this pass waited for

    def send(stem, keys):
        if waited_on:                             # the lanes were read before that wait: it may be in a turn by now
            return "waits", "%s's start was waited for: this one waits for the next pass" % waited_on[0]
        if stem in half:                          # a second would give the first its Enter, and that one, not known
            return "waits", "an earlier line of this pass did not go in: this one waits for the next pass"    # to have
        got = typed(stem, keys)                   # gone in, would be typed again
        if isinstance(got, tuple) and got[0] == "waits":
            import typist
            counted_late(stem, typist.WENT_IN.pop(config.session(stem), None))
        elif isinstance(got, tuple) and left_there(got):
            half.add(stem)
        return got
    if sent_at_start:                             # v20.3 (K1): a line settle sent counts as this pass's own
        import typist
        typed_here = send

        def send(stem, keys):
            if sent_at_start.get(stem) == typist.digest(keys):
                sent_at_start[stem] = None
                return typist.SUBMITTED, "its Enter, at the pass's start"
            if stem in sent_at_start:             # v21.5: never into the turn that line began
                return typist.WAITS, "its earlier line went in at the pass's start: this one waits for the next pass"
            return typed_here(stem, keys)
    import places
    # v21.5 (K1): a hold, a shut gate, a halt or a watcher that stood still takes the offer back (a pick in it was
    # refused, or never made): told again after it; first of all, so what this pass tells stands
    resumed, last = halt.last_resumed(config), state.get("places_pass")
    stood = gate_shut() or state.get("places_resumed", resumed) != resumed or places.stopped(last, now)
    if stood or holding():
        offers_end(state, now, board.load(vault), held=not stood)
    elif not places.enabled(config) and (state.get("places_told") or state.get("told_orders")):      # v21.7
        offers_end(state, now, board.load(vault), off=True)
    state["places_resumed"], state["places_pass"] = resumed, now
    waited = set(state.get("cleared_waiting") or [])
    wait = config.board.get("verdict_wait_minutes", 30) * 60
    # the second review of #44 (F10): the loop's first run replays nothing of the board's log written before it
    log, log_seen = board.log_since(vault, state.get("log_seen"))
    idles = [e for e in log if e.get("what") == "idle"]
    out = list(settled)
    cleared_now = set()                               # F11: one clear an agent a pass
    not_cleared(state, lanes)
    cleared_at = {}                                   # the review of #53: when each was typed its /clear
    told_now = set()                                  # K3 (first-day faults): a start line or a tell typed this pass
    ends = state.setdefault("ended", {})              # ... an order's end, until its agent is cleared and told
    typed_now = set()                                 # the fourth review of #44 (2): a line typed this pass
    told_in = state.setdefault("told_session", {})    # ... (3): the session a stopped agent was told in
    ended_failed = state.setdefault("ended_failed", {})   # ... (8): an ending while its clears did not take
    owed = state.setdefault("clears_owed", {})
    unread_held = state.setdefault("unread_held", {})     # v21.4 (K6): idle clears a letter not read holds
    checks = state.setdefault("clear_checks", {})
    failed = set(state.get("clear_failed") or [])
    failed_at = state.setdefault("clear_failed_at", {})
    stopped = state.setdefault("stopped", {})
    bound = config.board.get("stopped_minutes", 10) * 60

    import fleetwatch                             # V20 (K3): the one notion of a turn being over, fleetwatch's

    starts = state.setdefault("starts_owed", {})     # v20.3 (K1): cleared, its start line waits for the new session
    for stem in list(state.get("places_told") or {}):     # v21.5: an offer to one that is offered none any more: no
        if not places.multi(config, stem) or config.agents[stem]["type"] != "room":     # ceiling, or no such room
            offers_end(state, now, rec, stem)
    for stem, sent in sorted(sent_at_start.items()):
        counted_late(stem, sent)
    winding = winding_down(config, state)
    state["several"] = {s: t for s, t in (state.get("several") or {}).items()     # v21.5: none of an agent that is no
                        if (config.agents.get(s) or {}).get("type") == "room"    # room any more
                        and (places.enabled(config) or s in winding)}
    multi = lambda stem: places.multi(config, stem) or stem in winding       # noqa: E731  v21 (K3)

    silent = state.setdefault("hooks_silent", {})   # v20.6: agents whose new session the lane showed, the hook did not
    for stem in [s for s, at in silent.items() if seen(s, at, 0)]:
        silent.pop(stem)                          # review 1 of #56 (1): restarted with working hooks, no clear needed
        out.append((stem, "its SessionStart hook stamps again"))

    def start_after(stem, since, why, bound=None, old=None, cleared=None):
        """The start line, once the new session is seen; owed until then. -> True when it went in. v20.6: seen is the
        SessionStart hook's stamp, or the monitor's lane naming a session other than `old` (the one the clear was typed
        into), begun at or after the pass that typed it (`cleared`), as took() judges a clear. A hook that cannot run
        (an agent's 3.10 environment) writes no stamp: the lane alone then tells the kit, and Health names the agent."""
        o = starts.get(stem) or {}
        old = o.get("old") if old is None else old
        cleared = o.get("cleared") if cleared is None else cleared
        lane = lanes.get(stem) or {}
        by_lane = (cleared is not None and lane.get("session") is not None and lane.get("session") != old
                   and lane.get("session_t0") is not None and lane["session_t0"] >= cleared)
        if stem in silent or by_lane:
            bound = 0                             # a stamp that has not come is not waited for
        stamped_now = seen(stem, since, bound)
        if stamped_now:
            if silent.pop(stem, None) is not None:
                out.append((stem, "its SessionStart hook stamps again"))
        elif by_lane:
            if stem not in silent:
                silent[stem] = now
                import floor
                floor.find(config, stem, "%s's new session is on the monitor's lane, but its SessionStart hook wrote no "
                           "stamp: its hooks are not running (its settings' interpreter must be ops.system_python, "
                           "3.11+: factory apply settings writes it, then factory restart %s), so its mail is not "
                           "checked at a turn's end either. The kit tells it its start line by the lane." % (stem, stem),
                           now,
                           cause={"kind": "hooks", "agent": stem, "since": now})
        else:
            starts[stem] = {"at": since, "why": why, "since": o.get("since", now), "old": old, "cleared": cleared}
            out.append((stem, "cleared; its new session not yet seen, its start line waits: " + why))
            return False
        try:
            names = start_offer(config, stem, now)
        except Exception:                         # its /clear is typed: the plain line, never none
            names = []
        line = start_line(config, stem, now, names)
        got = send(stem, line)
        line_unsent(state, stem, got, line, names, start=True, old=old)
        if (late.get(stem) or {}).get("start"):   # an earlier pass's start line went in instead: that is the one told
            starts.pop(stem, None)
            return True
        if not went_in(got):
            starts[stem] = {"at": since, "why": why, "since": o.get("since", now), "old": old, "cleared": cleared}
            out.append((stem, "its start line did not go in (%s), owed: %s" % (not_in(got), why)))
            return False
        starts.pop(stem, None)
        if names:                                 # v21.5 (K1): that set told, in the session just begun
            told_places(state, board.load(vault), stem, names, None, now, old)
        told_now.add(stem)                        # K3 (first-day faults): cleared and told
        return True

    def in_hand(stem):
        """A room's orders in work. v21.5: the ceiling taken away, a report its session was cleared for is none of them,
        as with no ceiling all along."""
        return [o for o in places.busy(rec, stem) if stem not in winding or o["id"] not in waited]

    def clear(stem, why, line=True, force=False):
        checking = any(o.get("kind") == "phase" for o in in_hand(stem))      # v22.3 (K6): hours long, whatever the places
        if (multi(stem) or checking) and not force and in_hand(stem):   # v21 (K3): never with an order in work, but past its
            owed.pop(stem, None)                  # context's cap (force)
            out.append((stem, "not cleared, %s in work: %s" % (", ".join(o["id"] for o in in_hand(stem)), why)))
            return
        if stem in failed:                        # the third review of #44 (1): its clears did not take; it works on
            owed.pop(stem, None)
            ended_failed[stem] = {"why": why, "at": now}  # the fourth review (8): kept for when the failure ends
            if force:
                ended_failed[stem]["force"] = force       # review 2 of #57 (4)
            if (line and running(stem) and stem not in told_now and fleetwatch.turn_over(lanes.get(stem))
                    and not gate_shut()):         # v20.3 (K1): never silent; told its list in the session it has
                got = send(stem, FAILED_LINE % (stem, stem))
                if went_in(got):
                    told_now.add(stem)
                    out.append((stem, "not cleared, its clears do not take (on Health); told its list: " + why))
                    return
            out.append((stem, "not cleared, its clears do not take (on Health): " + why))
            return
        if stem in cleared_now:                   # F11: already cleared this pass; this ending is in the same session
            owed.pop(stem, None)
            out.append((stem, "cleared once this pass: " + why))
            return
        if not running(stem):
            owed.pop(stem, None)
            out.append((stem, "starts clear at its next start: " + why))
            return
        letters = unread(config, stem) if why.startswith(IDLE_CLEAR) else []      # (its other words add to these)
        if letters:                               # v21.4 (K6): what woke it is not lost: the clear comes once they
            owed.pop(stem, None)                  # are read or filed, while it is still idle
            if stem not in unread_held:
                out.append((stem, "not cleared, %d unread letter%s in its mailbox (%s): %s" % (
                    len(letters), "" if len(letters) == 1 else "s", letters[0], why)))
            unread_held.setdefault(stem, now)
            return
        unread_held.pop(stem, None)
        if not fleetwatch.turn_over(lanes.get(stem)):     # the review of #44 (3a): never mid-turn
            owed[stem] = {"why": why, "line": line, "since": (owed.get(stem) or {}).get("since", now)}   # F8
            if force:                             # review 1 of #57 (1): a forced clear stays forced when owed
                owed[stem]["force"] = force
            out.append((stem, "clear owed, its turn runs: " + why))
            return
        if line and holding() and not any(goes_on(o) for o in work_on_list(config, board.load(vault), stem, now)):
            line = False                          # the first review of #49 (gate 1): in a hold with nothing on its list
            state.setdefault("idle", {})[stem] = now      # that goes on, the clear alone; it waits among the idle
        t0 = time.time()                          # agents and is told once when the hold lifts
        got = send(stem, CLEAR)
        if not went_in(got):                      # v20.3 (K1): not cleared; owed, and tried at the next pass
            owed[stem] = {"why": why, "line": line, "since": (owed.get(stem) or {}).get("since", now)}
            if force:
                owed[stem]["force"] = force
            out.append((stem, "clear did not go in (%s), owed: %s" % (not_in(got), why)))
            return
        owed.pop(stem, None)
        cleared_now.add(stem)
        state["cleared_from"][stem] = [(lanes.get(stem) or {}).get("session"), max(now, t0)]        # typed then: a call before it is no sign
        cleared_at[stem] = t0                     # the review of #53: what is typed after it waits for the new session
        stopped.pop(stem, None)                   # a new session starts: its stop is counted afresh
        told_in.pop(stem, None)                   # the fourth review (3): ... and is told afresh
        state.setdefault("told", {}).pop(stem, None)
        tells_end(state, (state.setdefault("told_orders", {}).pop(stem, None) or {}).get("orders") or [], now)
        offers_end(state, now, stem=stem)         # v21.5 (K1): what the old session was told
        starts.pop(stem, None)
        if line:                                  # the review of #44 (1): after an idle, the clear alone
            lane = lanes.get(stem) or {}
            checks[stem] = {"at": now, "ctx": lane.get("context_tokens"), "session": lane.get("session"), "why": why,
                            "t0": t0}
            if force:
                checks[stem]["force"] = force     # review 2 of #57 (4): owed again forced if it does not take
            start_after(stem, t0, why, old=lane.get("session"), cleared=now)
        record_clear(config, stem, "cleared", why, now, typed=t0)
        out.append((stem, "cleared: " + why))

    for stem in sorted(failed):                   # the third review of #44 (1): a newer session seen ends the failure
        lane = lanes.get(stem) or {}
        c = failed_at.setdefault(stem, {"at": now, "ctx": lane.get("context_tokens"), "session": lane.get("session")})
        down = not running(stem)                  # the fourth review (1): down, it starts clear at its next start
        back = bool(c.get("no_lane") and lane)    # the fifth review (S1): failed for want of a lane, read again
        if down or back or took(c, lane):
            failed.discard(stem)
            failed_at.pop(stem, None)
            owed.pop(stem, None)                  # owed to the old session: the new one is clean
            agents.pop(stem, None)
            ended = ended_failed.pop(stem, None)  # the fourth review (8): an ending in the session now seen
            if back and not down:                 # the session it could not clear is still the one: clear it now
                owed[stem] = {"why": "%s (owed while the kit read no lane)" % ((ended or {}).get("why") or c.get("why")),
                              "line": True, "since": now}
                if "wait" in ((ended or {}).get("force"), c.get("force")):     # review 2, 4, 5 of #57: a wait
                    owed[stem]["force"] = "wait"  # clear is checked again when replayed; a cap's is not kept, for the
                    # session now seen may be under its cap, and several() forces a clear again while it is over
            elif not down and ended and lane.get("session_t0") is not None and ended["at"] >= lane["session_t0"]:
                owed[stem] = {"why": "%s, in the session now seen" % ended["why"], "line": True, "since": now}
                if ended.get("force") == "wait":                            # review 2 and 4 of #57
                    owed[stem]["force"] = "wait"
            out.append((stem, "its session is down: its clears resume" if down else
                        "its lane is read again: the clear it was owed is owed" if back else
                        "a newer session: its clears resume"))
    for stem in list(ended_failed):
        if stem not in failed:
            ended_failed.pop(stem)
    for stem in list(failed_at):
        if stem not in failed:
            failed_at.pop(stem)
    for stem, c in list(checks.items()):         # the review of #44 (3b): did it take?
        lane = lanes.get(stem) or {}
        if took(c, lane) or (stamped and stem not in starts and c.get("t0") is not None and seen(stem, c["t0"], 0)):
            checks.pop(stem)
            failed.discard(stem)
        elif halt.elapsed(config, c["at"], now) >= CLEAR_CHECK_MINUTES * 60:
            if not c.get("retried") and running(stem) and fleetwatch.turn_over(lane):
                # K3 (first-day faults): tried once more, when it can be typed; a session still at work then is named
                t0 = time.time()
                got = send(stem, CLEAR)
                if isinstance(got, tuple) and got[0] == "waits":     # v21.5: not typed, an earlier line went in instead:
                    out.append((stem, "clear did not take; tried again at the next pass (%s)" % not_in(got)))
                    continue                      # its second try is not spent
                checks[stem] = {"at": now, "ctx": lane.get("context_tokens"), "session": lane.get("session"),
                                "why": c.get("why"), "retried": True, "t0": t0}
                if c.get("force"):
                    checks[stem]["force"] = c["force"]
                if not went_in(got):              # v20.3 (K1): typed nothing more; judged at the next check
                    out.append((stem, "clear did not take; tried again, did not go in (%s)" % not_in(got)))
                    continue
                cleared_now.add(stem)
                state["cleared_from"][stem] = [lane.get("session"), max(now, t0)]        # typed then: a call before it is no sign
                cleared_at[stem] = t0
                start_after(stem, t0, c.get("why"), old=lane.get("session"), cleared=now)
                record_clear(config, stem, "tried again", c.get("why"), now)
                out.append((stem, "clear did not take: tried again"))
                continue
            checks.pop(stem)
            failed.add(stem)
            failed_at[stem] = c
            owed.pop(stem, None)
            import floor
            since_why = ("no session begun since, the monitor's lane still reads session %s" % lane.get("session")
                         if lane.get("session") is not None else
                         "no call since at under half its context of %s tokens" % c.get("ctx"))
            floor.find(config, stem, "the clear of %s (%s) did not take: %s. Its sessions are not being cleared: it "
                       "works on in this one, and the kit types it no clear until a newer session is seen; "
                       "factory restart %s starts one" % (stem, c.get("why"), since_why, stem), now,
                       cause={"kind": "clear", "agent": stem})
            record_clear(config, stem, "did not take", c.get("why"), now)
            owner_letter(config, "clear-did-not-take", "%s's clear did not take" % stem,
                         "The kit cleared %s (%s) %s: %s. It types it no clear until a newer "
                         "session is seen, and it is on Health. factory restart %s starts a clean session."
                         % (stem, c.get("why"), "twice and neither clear took" if c.get("retried") else
                            "once and it did not take (not tried again: its session was down, its lane unread or its turn "
                            "not over when the check fell due)",
                            since_why, stem), now)
            out.append((stem, "clear did not take: on Health"))
    for stem, o in sorted(starts.items()):       # v20.3 (K1): a start line owed, once the new session is seen
        if stem in cleared_now or stem in failed or not running(stem):
            if not running(stem):
                starts.pop(stem, None)            # down: it starts clear, its list named at its next start
            continue
        if start_after(stem, o["at"], o.get("why") or "owed", 0):
            out.append((stem, "told its start line: " + (o.get("why") or "owed")))
    for stem, o in list(owed.items()):            # a clear owed at the last pass, its turn over now
        if stem not in failed:
            force = o.get("force") or False
            looked = (state.get("several") or {}).get(stem) or {}
            if force == "wait" and not all(        # review 3 of #57 (1): the same reports, none made again since
                    w["status"] == "reported" and w["id"] in waited
                    and len(w.get("rulings") or []) == (looked.get(w["id"]) or {}).get("rulings")
                    for w in places.busy(rec, stem)):
                force = False                     # review 2 of #57 (2): its reason, only reports left, is gone
            clear(stem, o.get("why") or "owed", line=o.get("line", True), force=force)

    followed = dict(agents)                       # v21.5: before this pass's log: `rec` may not know a pick in it yet
    for e in log:                                 # F4: a pick or a form by an agent names the order its session works,
        who, oid = e.get("who"), e.get("id")      # seen between two passes
        o = rec.orders.get(oid or "")
        if (e.get("what") in ("pick",) + ENDINGS and o is not None and o.get("agent") == who and o.get("kind") != "met"
                and (agents.get(who) or {}).get("order") != oid and (config.agents.get(who) or {}).get("type") in LIST_TYPES):
            agents[who] = {"order": oid, "phase": "working", "since": now}
    had = state.get("finishing") if isinstance(state.get("finishing"), dict) else {}
    finishing, over = set(), set()                # v21.5 (K2): rooms past their context's threshold, orders in work;
    # over: the same with board.finish_before_clear false, its subagents running, so its clear waits

    def several(stem):
        """v21 (K3): a room's orders in work, each followed on its own: a verdict told as it comes; the session
        cleared only once nothing is in work (an ending, or past the verdict wait with only reports left). v21.5 (K2):
        past its context's threshold it is named no new order, so that end comes; with board.finish_before_clear false,
        v21's: cleared there with orders in work, its new session then told each."""
        track = state.setdefault("several", {}).setdefault(stem, {})
        one = followed.get(stem) or {}            # v21.5 (K4): followed as one order until the places were switched on:
        o = rec.orders.get(one.get("order") or "")     # taken over as it stood, so a verdict or an end since is seen
        if o is not None and o["id"] not in track:
            n, was = len(o.get("rulings") or []), "reported" if one.get("phase") == "verdict" else "picked"
            track[o["id"]] = {"status": was, "since": one.get("since", now),
                              "rulings": n - 1 if n and was == "reported" and o["status"] == "picked" else n}
        ended = []
        for oid in sorted(track):
            t, o = track[oid], rec.orders.get(oid)
            if o is None or o.get("agent") != stem or o["status"] in ("new", "withdrawn"):
                if o is not None and o.get("ended") and o.get("agent") == stem:      # v22.3 (K4): denied past the setting,
                    ended.append("%s ended, %s" % (oid, o["ended"].split(":")[0]))   # on the punch list: no replacement
                track.pop(oid)
                waited.discard(oid)               # review 2 of #57 (3): forgotten with the order
                continue
            s, n = o["status"], len(o.get("rulings") or [])
            if s != "reported" or n > t.get("rulings", 0):
                waited.discard(oid)               # review 1 and 2 of #57 (3): a wait clear stands for one report
            if s == "reported" and n > t.get("rulings", 0):
                t = dict(t, status=None)          # reported again since the last pass: its wait starts afresh
            if s == "picked" and t.get("status") == "reported" and n > t.get("rulings", 0):
                last = ((o.get("rulings") or [{}])[-1]).get("verdict")
                if _came_back(o):                 # v2.0.0 (part 3): confirmed, and back from its merge since the last pass
                    line, what = _back_line(o), "back from its merge: told"
                elif last == "confirm":
                    line, what = TESTS_ACCEPTED_LINE % oid, "tests accepted, code next: told"
                else:
                    line, what = DENIED_LINE % (oid, board.failed_words(o)), "denied: told"
                if running(stem):
                    got = send(stem, line)
                    if not went_in(got):          # told at the next pass, the verdict kept
                        out.append((stem, "%s %s: did not go in (%s)" % (oid, what, not_in(got))))
                        continue
                    typed_now.add(stem)
                    state.setdefault("told", {}).setdefault(stem, []).append(told_key(o))
                out.append((stem, "%s %s" % (oid, what)))
            if s in ("held", "stuck", "done", "open", "confirmed"):      # confirmed: the kit merges it, and its session is free
                ended.append("%s %s" % (oid, s))
                track.pop(oid)
                continue
            track[oid] = {"status": s, "rulings": n, "since": t["since"] if s == t.get("status") else now}
        for o in places.busy(rec, stem):
            track.setdefault(o["id"], {"status": o["status"], "rulings": len(o.get("rulings") or []), "since": now})
        agents.pop(stem, None)
        work = in_hand(stem)
        mine = [e for e in log if e.get("who") == stem] if not work else []
        picks = [n for n, e in enumerate(mine) if e.get("what") == "pick"]
        for e in mine[picks[-1]:] if picks else mine:     # v21.5: picked and ended between two passes: it ends the
            o = rec.orders.get(e.get("id") or "") or {}
            if (e.get("what") in ENDINGS and o.get("agent") == stem and places.is_work(o)
                    and o["status"] in ("held", "stuck", "done", "open", "confirmed")     # session too, freed again by now or not
                    and not [x for x in ended if x.split()[0] == o["id"]]):
                ended.append("%s %s" % (o["id"], o["status"]))
        if not work:
            if (not ended and stem in had and stem not in owed and stem not in unread_held     # (nor one owed already)
                    and not seen(stem, had[stem], 0)):      # its last order withdrawn, or another's
                clear(stem, "past its context's threshold, nothing left in work")     # now: no ending, and as full
            if ended:
                ends.setdefault(stem, {"order": ended[-1].split()[0], "since": now})   # K3: told within told_minutes
                clear(stem, ", ".join(ended))
            return
        if ended:
            out.append((stem, "%s; not cleared, %s in work" % (", ".join(ended), ", ".join(o["id"] for o in work))))
        reported = [o for o in work if o["status"] == "reported"]
        if len(reported) == len(work) and not [o for o in reported if o["id"] not in waited]:
            pass                                  # cleared for these already: a denial returns each open
        elif len(reported) == len(work) and all(
                halt.elapsed(config, track[o["id"]]["since"], now) >= wait for o in reported):
            waited.update(o["id"] for o in reported)  # only reports left, past the wait: cleared, as one order was
            clear(stem, "%s: no verdict in %d min" % (", ".join(o["id"] for o in reported), wait // 60), force="wait")
            return
        lane = lanes.get(stem) or {}
        cap = config.fresh_for(stem).get("threshold")
        full = cap and (lane.get("context_tokens") or 0) > cap
        if cap and lane.get("context_tokens") is None and stem in had:    # not read this pass: as it was, until a new
            full = not seen(stem, had[stem], 0)   # session or a reading says otherwise
        if full and stem in failed and config.board.get("finish_before_clear", True):
            pass                                  # the kit clears this session no more: nothing to hold it back for
        elif full and all(o["id"] in waited for o in work):    # v21.5: only reports a session was cleared for already
            if stem not in checks:                # are left: nothing here to finish, so it is cleared at its turn's end,
                # unless a clear just typed waits for its new session to be seen, or ("wait") it takes an order up
                clear(stem, "its context %s tokens, past %s, only %s left, waiting for a verdict" % (
                    lane.get("context_tokens"), cap, ", ".join(o["id"] for o in work)), force="wait")
            if stem in owed or not fleetwatch.turn_over(lane):
                (finishing if config.board.get("finish_before_clear", True) else over).add(stem)
        elif full and config.board.get("finish_before_clear", True):
            finishing.add(stem)                   # v21.5 (K2): named no new order; cleared once those it holds end
            if stem not in (state.get("finishing") or ()):
                out.append((stem, "its context %s tokens, past %s: named no new order until %s end%s and it is cleared" % (
                    lane.get("context_tokens"), cap, ", ".join(o["id"] for o in work), "s" if len(work) == 1 else "")))
        elif full and not fleetwatch.turn_over(lane):
            over.add(stem)                        # named nothing meanwhile, as v21 told it nothing
        elif full:
            clear(stem, "its context %s tokens, past the cap of %s, with %s in work" % (
                lane.get("context_tokens"), cap, ", ".join(o["id"] for o in work)), force=True)

    for stem, a in sorted(config.agents.items()):
        if a["type"] not in LIST_TYPES:
            continue
        if multi(stem) and a["type"] == "room":
            several(stem)
            continue
        st = agents.get(stem) or {}
        order = rec.orders.get(st.get("order") or "")
        if st.get("order") and (order is None or order.get("agent") != stem or order["status"] in ("new", "withdrawn")):
            # K3 (first-day faults): a record naming an order gone (unknown, another agent's, withdrawn), corrected
            if order is not None and order.get("ended") and order.get("agent") == stem:      # v22.3 (K4): as a stuck one ends
                ends.setdefault(stem, {"order": st["order"], "since": now})
                clear(stem, "%s ended, %s" % (st["order"], order["ended"].split(":")[0]))
            else:
                out.append((stem, "the loop's record named %s (%s): corrected" % (
                    st["order"], "unknown" if order is None else order["status"] if order.get("agent") == stem
                    else "now %s's" % order.get("agent"))))
            st, order = {}, None
        if order is not None:
            status = order["status"]
            if status in ("held", "stuck", "done", "confirmed"):
                ends.setdefault(stem, {"order": st["order"], "since": now})   # K3: told within board.told_minutes
            if status in ("held", "stuck"):
                clear(stem, "%s %s" % (st["order"], status))
                st = {}
            elif status in ("done", "confirmed"):      # confirmed (v2.0.0, part 3): the kit merges it, and its session is free
                clear(stem, "%s %s" % (st["order"], status))
                st = {}
            elif status == "reported":
                if st.get("phase") != "verdict":
                    st = dict(st, phase="verdict", since=now)
                elif halt.elapsed(config, st["since"], now) >= wait:
                    waited.add(st["order"])
                    clear(stem, "%s: no verdict in %d min" % (st["order"], wait // 60))
                    st = {}
            elif status == "picked" and st.get("phase") == "verdict":
                last = ((order.get("rulings") or [{}])[-1]).get("verdict")
                if _came_back(order):
                    line, what = _back_line(order), "back from its merge: told"
                elif last == "confirm":               # the review of #44 (2): one order, its tests accepted
                    line, what = TESTS_ACCEPTED_LINE % st["order"], "tests accepted, code next: told"
                else:
                    line, what = DENIED_LINE % (st["order"], board.failed_words(order)), "denied: told"
                if running(stem):
                    got = send(stem, line)
                    if not went_in(got):              # v20.3 (K1): told at the next pass, the verdict kept
                        out.append((stem, "%s %s: did not go in (%s)" % (st["order"], what, not_in(got))))
                        agents[stem] = st
                        continue
                    typed_now.add(stem)               # the fourth review (2): its stop is counted afresh
                    state.setdefault("told", {}).setdefault(stem, []).append(told_key(order))
                out.append((stem, "%s %s" % (st["order"], what)))
                st = dict(st, phase="working")
            elif status == "open":
                if (order.get("merge") or {}).get("back"):      # confirmed and sent back by its merge between two passes
                    clear(stem, "%s back from its merge" % st["order"])
                st = {}
        if not st:
            picked = sorted((o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "picked"), key=naming.sort_key)
            if picked:
                st = {"order": picked[0], "phase": "working", "since": now}
        if st:
            agents[stem] = st
        else:
            agents.pop(stem, None)
    ruled = {}                                    # the second review of #44 (F9): a ruling ends the inspector's order
    for e in log:
        who = e.get("who")
        if (config.agents.get(who) or {}).get("type") != "inspector":
            continue
        if str(e.get("what") or "").startswith("rule "):
            ruled.setdefault(who, []).append(e.get("id"))
        elif e.get("what") == "stuck" and _reported_to(rec.orders.get(e.get("id")) or {}, who):
            ruled.setdefault(who, []).append("%s (stuck)" % e.get("id"))      # v22.2 (K1): a report it could not rule on
    for stem, ids in sorted(ruled.items()):
        left = [o["id"] for o in places.to_rule(rec) if _reported_to(o, stem)]
        if multi(stem) and left:                  # v21 (K4): cleared once nothing is left to rule, or past its cap
            out.append((stem, "ruled on %s; not cleared, %s still to rule" % (", ".join(ids), ", ".join(left))))
            continue
        clear(stem, "ruled on %s" % ", ".join(ids))
    for stem in [s for s in config.agents if multi(s) and config.agents[s]["type"] == "inspector" and s not in ruled]:
        lane = lanes.get(stem) or {}               # v21 (K4): the inspector past its context's cap, with reports left
        cap = config.fresh_for(stem).get("threshold")
        if (cap and (lane.get("context_tokens") or 0) > cap and fleetwatch.turn_over(lane) and places.to_rule(rec)
                and stem not in cleared_now):
            clear(stem, "its context %s tokens, past the cap of %s, with reports to rule" % (
                lane.get("context_tokens"), cap), force=True)
    idle = state.setdefault("idle", {})
    first = state.setdefault("first_run", now)
    out.extend(mail_orders(config, rec, now, first))
    out.extend(question_orders(config, rec, now))
    out.extend(gap_orders(config, rec, now))
    out.extend(merge_orders(config, rec, now))
    try:
        import floor
        floor.merge_waits(config, now)            # the second review of #46 (4): one waiting behind the verdicts
    except Exception:
        pass
    out.extend(housekeeping_overdue(config, now))
    out.extend(vault_orders(config, rec, now, first))
    for e in log:                                 # idle, in the log's order: a later pick or form ends it
        stem = e.get("id") if e.get("what") == "idle" else e.get("who")
        if (config.agents.get(stem) or {}).get("type") not in LIST_TYPES:
            continue
        if e.get("what") != "idle":
            if e.get("what") in WORKED:
                idle.pop(stem, None)
            continue
        busy = sorted(o["id"] for o in rec.orders.values() if o.get("agent") == stem
                      and o["status"] in ("picked", "reported") and not (
                          o["status"] == "reported" and o.get("kind") == "met"))   # #45 fourth review: its to rule
        if busy:                                  # F10: never while it has an order picked or waiting for its verdict
            out.append((stem, "idle, not cleared: %s %s" % (busy[0], rec.orders[busy[0]]["status"])))
        else:
            clear(stem, IDLE_CLEAR, line=False)
        idle[stem] = e.get("t")
    for stem in list(unread_held):                # v21.4 (K6): read or filed by now, and still idle: the clear held
        if stem not in idle or places.busy(rec, stem):
            unread_held.pop(stem)
        elif not unread(config, stem):
            unread_held.pop(stem)
            clear(stem, IDLE_CLEAR, line=False)
    rec = board.load(vault)                       # with the orders this pass made
    finishing |= {stem for stem in had if stem in owed and stem not in failed and running(stem)}    # its clear still owed
    state["finishing"] = {stem: had.get(stem, now) for stem in sorted(finishing)}
    import typist
    for stem in finishing & set(had):             # v21.5: a session begun since, read past the threshold by a call of
        last = (lanes.get(stem) or {}).get("last_call") or 0     # its own: it runs from now, or its picks would go by
        if typist.new_session(config, stem, had[stem], 0) and typist.stamped(config, stem) <= last:
            state["finishing"][stem] = now
    _note_near_cap(config, state, now)
    # v21.5: ... and the rooms whose session is down, but for one this pass will start (registered idle, work on its
    # list it was not told of): neither is named an order, and no place is kept for either, here or at a pick
    # (places.set_aside)
    import floor
    absent = set()
    for t in places.rooms(config):
        had_told = (state.get("told") or {}).get(t) or []
        if not running(t) and not (t in idle and not floor.start_failed(config, t, now) and any(told_key(o) not in had_told for o in work_on_list(config, rec, t, now))):
            absent.add(t)
    state.pop("absent", None)
    import roomwatch
    aside = finishing | over | (absent | roomwatch.lent(config, now) if places.enabled(config) else set())
    state["aside"] = sorted(aside)
    disk = read_state(config)                     # said at once: an agent told below picks while this pass still types,
    if (disk.get("aside") or [], disk.get("finishing") or {}) != (state["aside"], state["finishing"]):    # and its
        write_state(config, dict(disk, aside=state["aside"], finishing=state["finishing"]))    # pick reads both there
    # v21.5: a room whose last order ended since the pass began (`several` followed it by the first reading) is told
    # nothing now: the next pass clears its session for that end, and tells the new one
    ending = {t for t, track in state["several"].items() if track and multi(t) and not in_hand(t)}
    offer = {}                                    # v21.5 (K1): every order each room has a place for now
    if places.enabled(config) and not holding():
        aside |= ending
        offer = places.fill(config, rec, now, skip=aside)
        # what is offered to a room that cannot be told now (its own turn runs, housekeeping) keeps nothing from one
        # that can: the pick would allow it. One told of any of it keeps it while it picks, until it is named as picking
        # none; one whose last line did not go in keeps nothing either, and is still tried: each of these is offered
        # what is left once the others are served, so no place is told to two
        told_of, unsent = state.get("places_told") or {}, state.get("places_unsent") or ()
        picking = {t for t in offer if t in told_of and not told_of[t].get("named")
                   and set(offer[t]) & set(told_of[t].get("orders") or ())}
        later = {t for t in offer if t not in picking and (
            t in unsent or (told_of.get(t) or {}).get("named")
            or not (can_be_told(config, rec, state, lanes.get(t) or {}, t) if t not in idle or running(t)
                    else work_first(config, rec, t)))}
        if later:
            offer = places.fill(config, rec, now, skip=aside, later=later)
    listening = set(idle) - ending
    out.extend(resume_tells(config, rec, state, lanes, running, gate_shut, send, cleared_now | typed_now, typed_now, now))
    out.extend(stopped_agents(config, rec, state, lanes, running, gate_shut, send, cleared_now | typed_now, bound,
                              now, listening, holding, typed_now,
                              told_now | set(state.get("starts_owed") or ()) | set(state.get("clears_owed") or ())))
    listening -= ending                           # ... nor as one stopped at its prompt
    freed_now = {t["order"] for t in tells}
    start_failed = False

    def keep():
        """v21.8: a start waits for claude, minutes at worst: what this pass did is on record before and after it, so a
        watcher ended meanwhile clears and tells nobody twice."""
        write_state(config, dict(state, clear_failed=sorted(failed), log_seen=log_seen, cleared_waiting=sorted(waited)))

    def start_kept(stem, line):
        keep()
        began = time.monotonic()
        why = start(stem, line)
        if time.monotonic() - began >= 1:
            waited_on.append(stem)
        return why
    tells_of_gone(state, rec, lanes, running, now)
    told, tried = state.setdefault("told", {}), set()     # tried: typed to here, gone in or not (v21.5)
    for stem in sorted(listening, key=lambda s: (not running(s), s)):     # v21.8: those to start last. F3: an idle agent with work on its list; the third review (2b): or
        work = [o for o in work_on_list(config, rec, stem, now)    # one whose lane has read idle board.stopped_minutes
                # v21.5 (K2): past its threshold, no new work order; an answer or a letter asked of it is still told
                if stem not in finishing or o["status"] != "open" or not places.is_work(o)]
        untold = state.setdefault("held_untold", {})
        if work and holding():                    # v19.6 (K1): new work waits, untold, and is told once it lifts
            kept = [o for o in work if goes_on(o)]
            waits = [o["id"] for o in work if not goes_on(o)]
            if waits and untold.get(stem) != waits:       # the first review of #49 (gate 8): said once a hold, and
                out.append((stem, "not told, the factory holds to its pace: %s" % ", ".join(waits)))   # on a change
            told_at = state.get("told_at", {})            # the second review of #49 (gate 1): a tell the hold withheld
            if waits and not untold.get(stem) and not (   # starts no clock, and the lift's tell starts a new one; only
                    stem in told_at and any(told_key(o) in (told.get(stem) or []) for o in kept)):
                told_at.pop(stem, None)                   # on the pass where nothing was withheld before and something
                told_in.pop(stem, None)                   # is now (the fifth of #48, ruling 2), and never while an
            untold[stem] = waits                          # order that goes on, told, runs its clock (the sixth of #48,
                                                          # ruling 1): the owner's letter keeps it through the hold
            work = kept
        else:
            untold.pop(stem, None)
        session = (lanes.get(stem) or {}).get("session")
        if stem not in idle and stem in told_in and told_in[stem] != session:
            told[stem], _ = [], told_in.pop(stem)  # the fourth review (3): a new session is told afresh
        keys = {told_key(o) for o in work}
        had = [k for k in told.get(stem) or [] if k in keys]
        new = [o for o in work if told_key(o) not in had]
        if (config.agents.get(stem) or {}).get("type") == "room":      # an inspector's are the rooms' orders
            tells_end(state, [k.rsplit("@", 1)[0] for k in told.get(stem) or [] if k not in keys], now, rec)
        told[stem] = had
        if new and new[0]["status"] == "open" and places.is_work(new[0]) and (
                same_places(state, rec, stem, offer[stem], session) if offer.get(stem) else
                multi(stem) and places.busy(rec, stem) and pick_refused(config, stem, new[0]["id"], now)):
            # v21.5: this offer told already; or work it holds waits for a verdict and a pick would be refused, so it is
            # told once there is a place. An answer or a letter asked of it is told meanwhile
            new = [o for o in new if o["status"] != "open" or not places.is_work(o)]
        if not new:
            continue
        import housekeep
        run = housekeep.open_run(config, stem)   # the second review of #46 (3): never into a housekeeping run, whose
        if run:                                   # commit refusal and put-back would take the order's work
            out.append((stem, "not told, its housekeeping run in %s is open: %s" % (run[0], new[0]["id"])))
            continue
        line = tell_line(rec, new[0], stem, new[0]["id"] in freed_now,
                         (config.agents.get(stem) or {}).get("type") == "inspector")
        rule_key = None
        names = offer.get(stem) or []             # v21.5 (K1): a room is told every order it has a place for
        if new[0]["status"] != "open" or not places.is_work(new[0]):     # its tests accepted, or a letter: that first
            names = []
        elif len(names) > 1 or names and names[0] != new[0]["id"]:     # the pick's first, not the list's
            line = places_line(config, rec, stem, names)
        if new[0]["status"] == "reported" and multi(stem):     # v21.2 (K2): an idle inspector is told every report
            ruling, _, _ = places.to_rule_now(config, rec, stem, now)   # it is to rule at once, not the top one alone
            if len(ruling) > 1:
                waiting = [o for o in places.to_rule(rec) if o.get("agent") != stem or o.get("kind") == "met"]
                line = RULE_SEVERAL_LINE % (len(waiting), len(ruling), ", ".join(o["id"] for o in ruling), stem)
                rule_key = "rule:" + ",".join(o["id"] for o in ruling)     # kept once the line went in
        if running(stem):
            if not fleetwatch.turn_over(lanes.get(stem)):
                out.append((stem, "told at its turn's end: %s" % new[0]["id"]))
                continue
            if stem not in idle and gate_shut():  # a stopped agent: never typed into while the gate is shut
                out.append((stem, "not told, the usage gate is shut: %s" % new[0]["id"]))
                continue
            if stem in cleared_at and not seen(stem, cleared_at[stem]):   # the review of #53: cleared this pass, its
                out.append((stem, "told once its new session is seen: %s" % new[0]["id"]))   # line never typed
                continue                          # behind its /clear; tried again at the next pass
            tried.add(stem)
            got = send(stem, line)                # its emptied session, cleared at its idle
            unsent = state["places_unsent"] = [s for s in state.get("places_unsent") or () if s != stem]
            if names:
                line_unsent(state, stem, got, line, names)
            if not went_in(got):                  # v20.3 (K1): told only when it went in; again at the next pass
                unsent.append(stem)               # v21.5: and holds no place from another meanwhile
                out.append((stem, "not told, its line did not go in (%s): %s" % (not_in(got), new[0]["id"])))
                continue
            told_now.add(stem)
            what = "told"
            if stem not in idle:                  # the fourth review (3): a stopped agent, told once in this session
                told_in[stem] = session
                state.setdefault("told_at", {})[stem] = now   # the fifth review (S4): named if it then takes nothing
        elif stem not in idle:                    # a stopped agent's session that is not up: nothing to type into
            continue
        elif gate_shut():
            out.append((stem, "not started, the usage gate is shut: %s" % new[0]["id"]))
            continue
        else:
            # v21.8: its last start failed: again in a while, not each pass
            why = "its last start failed (on Health)" if floor.start_failed(config, stem, now) else (
                "another agent's start failed this pass" if start_failed else start_kept(stem, line))
            start_failed = start_failed or why == floor.START_FAILED     # each may take two minutes: one a pass
            if why:                               # v21.8: told only when its session started with the line
                out.append((stem, "not started, %s: %s" % (why, new[0]["id"])))
                continue
            told_now.add(stem)
            what = "started"
        told[stem] = had + [told_key(o) for o in new]
        told_to, old = told_session(state, stem, session)     # started, or behind a clear: the next session seen
        if what == "started":
            told_to, old = None, session
        if (config.agents.get(stem) or {}).get("type") == "room":      # an inspector's are the rooms' orders
            state["told_orders"][stem] = {"session": told_to, "old": old,
                                          "orders": [k.rsplit("@", 1)[0] for k in told[stem]]}
        if names:
            told_places(state, rec, stem, names, told_to, now, old)
        else:                                     # the line names every report to rule on now, or the first order alone
            tell_said(state, stem, rule_key[5:].split(",") if rule_key else [new[0]["id"]], now)
        if rule_key:                              # v21.2 (K2): not told the same again between its turns
            several = state.setdefault("several_told", {})
            several[stem] = ((several.get(stem) or []) + [rule_key])[-20:]
        if what == "started":
            keep()
        out.append((stem, "%s: %s" % (what, ", ".join(o["id"] for o in new))))
    for stem in [s for s in told if s not in listening]:
        if stem in told_in and told_in[stem] == (lanes.get(stem) or {}).get("session"):
            continue                              # the fourth review (3): told in this session, kept while it lasts
        told.pop(stem)
        told_in.pop(stem, None)
    left = []
    for t in tells:                               # the review of #44 (4): a working agent is not told; F3: kept
        o = rec.orders.get(t["order"]) or {}
        if o.get("status") != "open" or told_key(o) in (told.get(t["agent"]) or []):
            continue                              # picked since, or told at its idle: done with
        if t["agent"] in cleared_now:
            continue                              # its start line names its list
        out.append((t["agent"], "not told: %s free; it works, and its list has it at its next clear" % t["order"]))
        left.append(t)
    state["tells"] = left
    out.extend(several_tells(config, rec, state, lanes, running, gate_shut, holding, send,
                             cleared_now | told_now | typed_now | tried, listening, now, offer, boxes, told_now))
    out.extend(place_tells(config, state, lanes, running, gate_shut, send, cleared_now | told_now | typed_now | tried, now, boxes))
    out.extend(not_taken(config, rec, state, offer, holding, now))
    out.extend(ends_untold(config, rec, state, ends, told_now, holding, gate_shut, now))
    out.extend(overdue(config, state, lanes, failed, now, running))
    state["clear_failed"] = sorted(failed)
    state["log_seen"] = log_seen
    state.pop("idle_seen", None)
    state["cleared_waiting"] = sorted(waited)
    write_state(config, state)
    return out
