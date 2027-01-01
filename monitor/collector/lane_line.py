"""v16.6 (K2): what each lane's agent is on, from what the collector already reads (claude_code_dev's V16.6-BRIEF).

One line per agent, most specific first:

  task, wo, stage   a room's, the orchestrator's or the vault's active task at now (efficiency_records.task_at over
                    the records' spans); the inspector's, the task of its newest conformance note on a task not done;
                    the task's newest order on the board (its last `orders:` entry); the stage, `tests` or `code`, from
                    the newest work package about the task in the agent's mailbox ("Asking for: a work package: the
                    tests stage"), since the board holds no stage
  activity          the ledger's activity for the agent's last active minute, in words, with the first and last minutes
                    of its run (rows of the same activity no more than RUN_GAP minutes apart)
  letter            with no task: the oldest letter waiting in its inbox, by its name's slug and sender
  run               with no task and no letter: its newest run request still waiting (v16.5's number, when it has one)
  idle_since        with none of these, and the agent idle or offline: since its last task ended, else since its
                    state began (a working agent is never called idle)

A subagent's line is its parent's task line (task, order, stage), with its own activity (the ledger keeps a subagent's minutes under its parent, by
its name). Nothing here reads a letter's text, a path, a file name other than a letter's own, a tool's arguments or a
command: the plugin sends none, and the line carries only IDs, words and times.
"""
import json
import os
import re
import sys

import factory_site as site  # noqa: E402

_hooks = os.path.join(site.KIT, "hooks")
if _hooks not in sys.path:
    sys.path.insert(0, _hooks)
import efficiency_records  # noqa: E402
import mailnames  # noqa: E402
import names as naming  # noqa: E402

KEYS = ("task", "wo", "stage", "activity", "activity_since", "activity_last", "letter", "run", "idle_since", "fresh")
FRESH_SECONDS = 3600.0          # v16.7 (K3): a lane restarted fresh within this long says so
TASK_KINDS = ("room", "orchestrator", "vault")
IDLE_STATES = ("idle", "offline")       # the states "idle since" is said of
LEDGER_SECONDS = 6 * 3600.0     # how far back the ledger is read for an agent's last active minute
RUN_GAP = 5                     # minutes: a pause longer than this ends an activity's run
WORDS = {"code": "writing code", "tests": "writing tests", "spec": "reading spec", "mail": "mail", "review": "review",
         "setup": "setup", "rework": "rework", "orientation": "orienting", "startup": "starting up", "other": "other"}


def _stage(ask):
    ask = (ask or "").lower()
    return "tests" if "tests stage" in ask else "code" if "code stage" in ask else None


def _activity(rows):
    """rows: one agent's (or subagent's) ledger minutes, any order -> (words, first minute, last minute) or Nones."""
    rows = sorted(rows, key=lambda r: r["minute"])
    if not rows:
        return None, None, None
    last = rows[-1]
    act, first = last["activity"], last["minute"]
    for r in reversed(rows[:-1]):
        if r["activity"] != act or first - r["minute"] > RUN_GAP:
            break
        first = r["minute"]
    return WORDS.get(act, "other"), first, last["minute"]


def _letter(name):
    """A letter's file name -> {slug, sender}: the slug as the name carries it after its date, sender and task (with its
    work order, when it names one), never the letter's text."""
    p = mailnames.parse(name)
    if not p:
        return None
    slug = (naming.beside("orders", p["wo"]) + "-" if p.get("wo") else "") + p["slug"]
    return {"slug": slug, "sender": p["sender"]}


def fresh_of(path):
    """v16.7 (K3): {agent: {t, context_before}}, each agent's last restart in `factory fresh`'s log
    (<tools_dir>/watch/fresh.jsonl); {} with no log. A line that is not JSON, or not a restart, is passed over."""
    out = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("outcome") == "restarted" and isinstance(e.get("agent"), str) \
                        and isinstance(e.get("t"), (int, float)):
                    if e["agent"] not in out or e["t"] >= out[e["agent"]]["t"]:
                        out[e["agent"]] = {"t": e["t"], "context_before": e.get("context_before")}
    except OSError:
        return {}
    return out


def build(agents, active=None, tasks=None, roster=None, work_packages=(), inbox=(), waiting=(), ledger=(), conformance=None,
          now=0.0, iso=str, fresh=None):
    """agents: the fleet's agent objects; active: {agent: [(start, end, task)]} (efficiency_records); tasks: {task:
    {state, orders}} (the vault's board); roster: {stem: type}; work_packages: [{box, tasks, ask, t}] (the records'
    letters); inbox: [{box, name}] for each letter still in a mailbox (not handled); waiting: the run queue's waiting
    requests [{from, number, date}]; ledger: [{minute, agent, sub, activity}]; conformance: {task: mtime}; iso: epoch
    -> the project's ISO time. -> {agent id: line}, each line with exactly KEYS."""
    active, tasks, roster, conformance = active or {}, tasks or {}, roster or {}, conformance or {}
    by_agent = {}
    for r in ledger:
        by_agent.setdefault((r.get("agent"), r.get("sub") or ""), []).append(r)
    open_tasks = {tid for tid, t in tasks.items() if t.get("state") != "done"}

    def task_of(name):
        kind = roster.get(name)
        if kind in TASK_KINDS:
            return efficiency_records.task_at(active, name, now)
        if kind == "inspector":
            notes = [(t, tid) for tid, t in conformance.items() if tid in open_tasks]
            return max(notes)[1] if notes else None
        return None

    def stage_of(name, tid):
        wps = [w for w in work_packages if w.get("box") == name and tid in (w.get("tasks") or ())
               and (w.get("ask") or "").lower().startswith("a work package")]
        return _stage(max(wps, key=lambda w: w.get("t") or 0).get("ask")) if wps else None

    def named(a):
        """v2.0.0 (part 4, K7): (task, order) of the order a subagent's description names: its room may have several in work."""
        by = {naming.number_in("orders", o): (tid, o) for tid, t in tasks.items() for o in t.get("orders") or []}
        words = re.findall(r"[\w-]+", str((a.get("task") or {}).get("title") or ""))
        return next((by[n] for n in (naming.number_in("orders", w) for w in words) if n is not None and n in by), None)     # the first, as the count

    def own(a):
        name = a.get("name")
        line = dict.fromkeys(KEYS)
        tid = task_of(name)
        if tid:
            line["task"] = tid
            orders = (tasks.get(tid) or {}).get("orders") or []
            line["wo"] = orders[-1] if orders else None
            line["stage"] = stage_of(name, tid)
            return line
        mine = sorted(i["name"] for i in inbox if i.get("box") == name and i.get("name"))
        letters = [x for x in (_letter(n) for n in mine) if x]
        if letters:
            line["letter"] = letters[0]
            return line
        runs = [w for w in waiting if w.get("from") == name]
        if runs:
            newest = max(runs, key=lambda w: (w.get("date") or "", w.get("number") or 0))
            line["run"] = {"number": newest.get("number"), "name": newest.get("name")}
            return line
        if a.get("state") in IDLE_STATES:      # a working agent is never called idle: its activity says what it does
            ended = [e for _, e, _ in active.get(name, ()) if e is not None and e <= now]
            since = max(ended) if ended else None
            line["idle_since"] = iso(since) if since is not None else a.get("state_since")
        return line

    out = {}
    tops = {a.get("name"): a for a in agents if a.get("kind") != "subagent"}
    for a in agents:
        if a.get("kind") == "subagent":
            parent = tops.get(a.get("parent"))
            line = dict.fromkeys(KEYS)      # its parent's task line only: never its parent's letter, run or idle time
            order = named(a)
            if order:
                line.update(task=order[0], wo=order[1], stage=stage_of(a.get("parent"), order[0]))
            elif parent:
                mine = own(parent)
                for k in ("task", "wo", "stage"):
                    line[k] = mine[k]
            words, first, last = _activity(by_agent.get((a.get("parent"), a.get("name")), []))
        else:
            line = own(a)
            words, first, last = _activity(by_agent.get((a.get("name"), ""), []))
        line["activity"] = words
        line["activity_since"] = iso(first * 60.0) if first is not None else None
        line["activity_last"] = iso(last * 60.0) if last is not None else None
        f = (fresh or {}).get(a.get("name")) if a.get("kind") != "subagent" else None
        line["fresh"] = ({"at": iso(f["t"]), "from": f.get("context_before")}
                         if f and 0 <= now - f["t"] < FRESH_SECONDS else None)
        out[a["id"]] = line
    return out


def inbox_of(verdicts):
    """The letters scan's verdicts {"<mailbox>/<name>": verdict} -> [{box, name}] for each letter still in a mailbox
    (a handled one's key has handled/ between)."""
    out = []
    for rel in verdicts or {}:
        parts = rel.split("/")
        if len(parts) == 2 and parts[1].endswith(".md"):
            out.append({"box": parts[0], "name": parts[1]})
    return out


def conformance_times(vault):
    """{task, by the name it has now: mtime} for each conformance note (Conformance/<task>.md, grouped folders too), the newest of a
    task given away since; {} with no vault."""
    out = {}
    root = os.path.join(vault, efficiency_records.CONFORMANCE) if vault else None
    if not root or not os.path.isdir(root):
        return out
    import board
    now = board.names_now(vault).now
    for top, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and not os.path.islink(os.path.join(top, d))]
        for f in files:
            if f.endswith(".md") and not f.startswith("."):
                try:
                    task = now(f[:-3])
                    out[task] = max(os.lstat(os.path.join(top, f)).st_mtime, out.get(task) or 0)
                except OSError:
                    continue
    return out
