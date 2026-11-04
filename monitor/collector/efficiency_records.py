"""What the factory already records, read for the Efficiency screen (v15, K3 and K4). Read-only; standard library and
git. Nothing judges: a mistake is counted when its record exists.

  the board      the vault's git history of Board/Tasks/ (`git log -p`, read-only): each task's states over time, so its
                 done day, a done not accepted (proposed done -> open, the inspector's word), a park and resume
                 (held -> claimed) and a vault chore's claimed-to-done span. A vault that is not a repository gives each
                 task its current state at its note's time
  conformance    each task's note: a requirement proven counts once, on its task's done day, to the agent whose task it
                 was: a row `passing` or since `replaced by ...` (it was proven when its task was done); an `owner run`
                 row once it reads passing. A vault chore's rows (check:: vault) count to the vault
  letters        the header lines only (letters_source.read_headers): From, Asking for, Supersedes and Subject; the
                 subject is looked at for the inspector's verdict words and dropped. A letter's tasks are the board IDs
                 its name carries
  run verdicts   <runs>/handled/*.verdict.md and the request's `from:` and `task:`
  repositories   `git log` subjects of each crew repository (a `Revert ...` commit) and of the kit (a `review: ...` fix)

What is returned holds counts, names, board IDs and times: never a subject, a path, a title or a body.

Approximate, and the screen says so: tests rejected is the inspector's letter about a task whose name or subject says
rejected (the inspector writes its verdict in words, not a field); a trade's active task runs from the work package it
received to its next letter about that task.
"""
import datetime
import os
import re
import subprocess
import sys

import letters_source

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
for _part in ("hooks", "bin"):
    _p = os.path.join(KIT, _part)
    if _p not in sys.path:
        sys.path.insert(0, _p)
from vaultnotes import Malformed, parse_conformance, parse_task, read_note  # noqa: E402

TASKS, CONFORMANCE = os.path.join("Board", "Tasks"), "Conformance"
SKIP_BOXES = ("runs", "_frozen", "everybody")
FILE_RE = re.compile(r"^(\d{4}-\d\d-\d\d)-([^-]+)-(.+)\.md$")
VERDICT_RE = re.compile(r"^\*\*Verdict:\*\*\s*(.*)$", re.M)
WHEN_RE = re.compile(r"^\*\*When:\*\*\s*(\S+)", re.M)
RAN_RE = re.compile(r"^ran, exit (\d+)")
GIT_TIMEOUT = 60
MAX_LETTERS = 50000


def _git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, timeout=GIT_TIMEOUT,
                           env=dict(os.environ, GIT_PAGER="cat", LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _day(t, tz):
    return datetime.datetime.fromtimestamp(t, tz).date().isoformat()


# ------------------------------------------------------------------ the board
def board_history(vault):
    """{task id: [(t, state)]}, oldest first, one entry per change of state, from the vault's git history."""
    out = run = None
    text = _git(vault, "log", "--reverse", "--format=%x01%ct", "-p", "--unified=0", "--no-color", "--", TASKS)
    if text is None:
        return None
    out, t, tid = {}, None, None
    for line in text.split("\n"):
        if line.startswith("\x01"):
            try:
                t = float(line[1:])
            except ValueError:
                t = None
        elif line.startswith("diff --git "):
            m = re.search(r" b/Board/Tasks/([^/]+)\.md$", line)
            tid = m.group(1) if m else None
        elif tid and t is not None and line.startswith("+state:"):
            state = line[len("+state:"):].strip()
            run = out.setdefault(tid, [])
            if not run or run[-1][1] != state:
                run.append((t, state))
    return out


def read_tasks(vault):
    """{id: {type, component, state, t}} from the board's notes as they are now (t: the note's time)."""
    folder = os.path.join(vault, TASKS)
    out = {}
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    except OSError:
        return out
    for name in names:
        nid, path = name[:-3], os.path.join(folder, name)
        try:
            task = parse_task(read_note(path), nid)
            out[nid] = {"type": task["type"], "component": task["component"], "state": task["state"],
                        "t": os.stat(path).st_mtime}
        except (Malformed, OSError, ValueError):
            continue
    return out


def read_conformance(vault):
    folder = os.path.join(vault, CONFORMANCE)
    out = {}
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    except OSError:
        return out
    for name in names:
        try:
            out[name[:-3]] = parse_conformance(read_note(os.path.join(folder, name)), name[:-3])["rows"]
        except (Malformed, OSError, ValueError):
            continue
    return out


# ------------------------------------------------------------------ letters
def read_letters(mail, task_ids):
    """[{box, sender, t, ask, supersedes, tasks, slug_words}] for every letter in every mailbox and its handled/. The
    subject is read for the inspector's verdict words (`verdict`: "tests rejected", "done not accepted" or None) and
    dropped."""
    out = []
    try:
        boxes = sorted(b for b in os.listdir(mail) if b not in SKIP_BOXES and os.path.isdir(os.path.join(mail, b)))
    except OSError:
        return out
    ids = sorted(task_ids, key=len, reverse=True)
    for box in boxes:
        for folder in (os.path.join(mail, box), os.path.join(mail, box, letters_source.HANDLED)):
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                continue
            for name in names:
                m = FILE_RE.match(name)
                if not m or len(out) >= MAX_LETTERS:
                    continue
                path = os.path.join(folder, name)
                headers = letters_source.read_headers(path, labels=("from", "asking for", "supersedes", "subject"))
                if headers is None:
                    continue
                try:
                    t = os.lstat(path).st_mtime
                except OSError:
                    continue
                slug = m.group(3).lower()
                tasks = [i for i in ids if re.search(r"(?:^|-)%s(?:-|$)" % re.escape(i), slug)]
                sender = letters_source.sender_of(headers, name)[0] or m.group(2)
                words = (slug + " " + " ".join(headers.get("subject", []))).lower()
                verdict = None
                if "reject" in words or "not accepted" in words or "not-accepted" in words or "not proven" in words:
                    verdict = "done not accepted" if ("done" in words and "test" not in words) else "tests rejected"
                ask = " ".join(headers.get("asking for", [])).strip().lower()
                out.append({"box": box, "sender": sender, "t": t, "ask": ask, "tasks": tasks,
                            "supersedes": bool(headers.get("supersedes")),
                            "correction": bool(re.search(r"(?:^|-)(?:correction|corrected|withdraw|withdrawal|withdrawn)(?:-|$)", slug)),
                            "verdict": verdict, "digest": slug == "daily-digest"})
    out.sort(key=lambda L: L["t"])
    return out


# ------------------------------------------------------------------ run verdicts, repositories
def read_runs(runs):
    """[{agent, task, t, kind, filed, batch, req_kind}] for each run request the owner answered: kind `run` (exit 0),
    `run failed` (a non-zero exit), `run denied` or `not run` (a reinstall whose check failed); `filed` is the request
    file's time, `batch` and `req_kind` its fields."""
    handled = os.path.join(runs, "handled")
    out = []
    try:
        names = sorted(n for n in os.listdir(handled) if n.endswith(".verdict.md"))
    except OSError:
        return out
    for name in names:
        try:
            with open(os.path.join(handled, name), encoding="utf-8", errors="replace") as h:
                vtext = h.read(4096)
            with open(os.path.join(handled, name[:-len(".verdict.md")] + ".md"), encoding="utf-8", errors="replace") as h:
                req = h.read(8192)
        except OSError:
            continue
        v = VERDICT_RE.search(vtext)
        verdict = v.group(1).strip() if v else ""
        ran = RAN_RE.match(verdict)
        kind = ("run failed" if int(ran.group(1)) != 0 else "run") if ran else "run denied" if verdict.startswith("denied") \
            else "not run" if verdict.startswith("not run") else None
        if kind is None:
            continue
        try:
            filed = os.lstat(os.path.join(handled, name[:-len(".verdict.md")] + ".md")).st_mtime
        except OSError:
            filed = None
        front = req.split("\n---", 2)[0] if req.startswith("---") else ""
        field = lambda k: (re.search(r"^%s:\s*(\S+)" % k, front, re.M) or [None, None])[1]  # noqa: E731
        w = WHEN_RE.search(vtext)
        try:
            t = datetime.datetime.strptime(w.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc).timestamp() if w else None
        except ValueError:
            t = None
        out.append({"agent": field("from"), "task": field("task"), "t": t, "kind": kind, "filed": filed,
                    "batch": field("batch"), "req_kind": field("kind")})
    return out


def commit_subjects(repo):
    """[(t, subject)] of a repository's history, read-only; [] when it is not one."""
    text = _git(repo, "log", "--format=%ct%x01%s", "--no-color")
    out = []
    for line in (text or "").split("\n"):
        t, _, s = line.partition("\x01")
        if s:
            try:
                out.append((float(t), s))
            except ValueError:
                continue
    return out


# ------------------------------------------------------------------ putting it together
def read(vault, mail, runs, roster, owner, crew, kit=None, tz=datetime.timezone.utc):
    """-> {history, done, proven, tasks_done, mistakes, rework_from, active}. roster: {stem: type}; crew: {repository
    path: trade}; tz: the project's time zone, for days."""
    tasks = read_tasks(vault)
    history = board_history(vault)
    if history is None:      # not a repository: the board as it stands
        history = {tid: [(t["t"], t["state"])] for tid, t in tasks.items()}
    by_component = {os.path.basename(repo): trade for repo, trade in crew.items()}
    letters = read_letters(mail, set(tasks) | set(history))

    def agent_of(tid):
        t = tasks.get(tid) or {}
        if t.get("component") == "vault":
            return "vault"
        if t.get("component") in by_component:
            return by_component[t["component"]]
        for L in letters:
            if tid in L["tasks"] and L["ask"].startswith("a work package") and roster.get(L["box"]) == "trade":
                return L["box"]
        return None

    def sub_for(agent, sub):
        return sub if roster.get(agent) == "trade" else ""

    done, proven, tasks_done, mistakes, rework = {}, [], [], [], {}
    conf = read_conformance(vault)
    for tid, runs_ in history.items():
        first_done = next((t for t, s in runs_ if s == "done"), None)
        agent = agent_of(tid)
        if first_done is not None and (tasks.get(tid, {}).get("state") == "done" or runs_[-1][1] == "done"):
            done[tid] = _day(first_done, tz)
            tasks_done.append({"day": done[tid], "task": tid, "agent": agent})
            rows = conf.get(tid, {})
            n = sum(1 for r in rows.values() if r["result"] in ("passing", "replaced"))
            if n:
                proven.append({"day": done[tid], "task": tid, "agent": agent, "n": n})
        for (t0, s0), (t1, s1) in zip(runs_, runs_[1:]):
            if s0 == "proposed done" and s1 == "open":
                mistakes.append({"kind": "done not accepted", "agent": agent, "sub": sub_for(agent, "implementation"),
                                 "task": tid, "t": t1})
                rework[tid] = min(rework.get(tid, t1), t1)
            elif s0 == "held" and s1 == "claimed":
                rework[tid] = min(rework.get(tid, t1), t1)     # parked, then resumed

    design = lambda s: s not in roster and s != owner  # noqa: E731
    for L in letters:
        if L["sender"] == "inspector" and L["verdict"] == "tests rejected":
            for tid in L["tasks"]:
                agent = agent_of(tid)
                mistakes.append({"kind": "tests rejected", "agent": agent, "sub": sub_for(agent, "test-maker"),
                                 "task": tid, "t": L["t"]})
                rework[tid] = min(rework.get(tid, L["t"]), L["t"])
        if L["supersedes"] or L["correction"]:
            if L["sender"] == owner:
                continue
            mistakes.append({"kind": "correction", "agent": "design" if design(L["sender"]) else L["sender"], "sub": "",
                             "task": L["tasks"][0] if L["tasks"] else None, "t": L["t"]})
    run_list = read_runs(runs)
    for r in run_list:
        if r["kind"] in ("run failed", "run denied"):
            mistakes.append({"kind": r["kind"], "agent": r["agent"], "sub": "", "task": r["task"], "t": r["t"]})
    commits = {}
    for repo, trade in crew.items():
        for t, s in commit_subjects(repo):
            commits.setdefault(os.path.basename(repo), []).append((t, s.startswith("Revert ")))
            if s.startswith("Revert "):
                mistakes.append({"kind": "revert", "agent": trade, "sub": "", "task": None, "t": t})
    if kit:
        for t, s in commit_subjects(kit):
            if s.startswith("review:"):
                mistakes.append({"kind": "review fix", "agent": "design", "sub": "", "task": None, "t": t})
    mistakes.sort(key=lambda m: (m["t"] or 0, m["kind"]))

    active = {}
    for L in letters:          # a trade's work package, the inspector's inspection: to its next letter about the task
        kind = roster.get(L["box"])
        wanted = "a work package" if kind == "trade" else "an inspection" if kind == "inspector" else None
        if not wanted or not L["ask"].startswith(wanted):
            continue
        for tid in L["tasks"]:
            end = next((M["t"] for M in letters if M["sender"] == L["box"] and tid in M["tasks"] and M["t"] > L["t"]), None)
            active.setdefault(L["box"], []).append((L["t"], end, tid))
    for tid, runs_ in history.items():
        if (tasks.get(tid) or {}).get("component") != "vault":
            continue
        start = next((t for t, s in runs_ if s == "claimed"), None)
        if start is None:
            continue
        end = next((t for t, s in runs_ if s == "done" and t >= start), None)
        active.setdefault("vault", []).append((start, end, tid))
    for spans in active.values():
        spans.sort()
    return {"history": history, "done": done, "proven": proven, "tasks_done": tasks_done, "mistakes": mistakes,
            "rework_from": rework, "active": active, "letters": letters, "runs": run_list, "commits": commits}


def task_at(active, agent, t):
    """The agent's active task at t (the latest that started by then and has not ended), or None: overhead."""
    found = None
    for t0, t1, tid in active.get(agent, ()):
        if t0 <= t and (t1 is None or t < t1):
            found = tid
    return found
