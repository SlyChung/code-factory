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
received to its next letter about that task; the orchestrator's from a task's claim to its being proposed done, from the
board's history.
"""
import bisect
import datetime
import os
import re
import subprocess
import sys

import factory_site
import letters_source

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
for _part in ("hooks", "bin"):
    _p = os.path.join(KIT, _part)
    if _p not in sys.path:
        sys.path.insert(0, _p)
from vaultnotes import (REQ_ID_RE, REQ_LINE_RE, Malformed, grouped_notes, looks_once, note_id, parse_conformance,  # noqa: E402
                        parse_goal, parse_result, parse_task, read_note, spec_line)
import mailnames  # noqa: E402
import names as naming  # noqa: E402

TASKS, GOALS, CONFORMANCE = os.path.join("Board", "Tasks"), os.path.join("Board", "Goals"), "Conformance"
BYTES_PER_WORD = 6.3      # as Health counts a letter's words: from its size, so no letter is opened for them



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
def _known(vault):
    import board
    return board.names_now(vault)


def board_history(vault):
    """{task id: [(t, state)]}, oldest first, one entry per change of state, from the vault's git history. v15.2: a
    note flat or in its goal's folder, and a `git mv` between them is a rename (-M), not a new note."""
    out = run = None
    text = _git(vault, "log", "--reverse", "-M", "--format=%x01%ct", "-p", "--unified=0", "--no-color", "--", TASKS)
    if text is None:
        return None
    known = _known(vault)
    out, t, tid = {}, None, None
    for line in text.split("\n"):
        if line.startswith("\x01"):
            try:
                t = float(line[1:])
            except ValueError:
                t = None
        elif line.startswith("diff --git "):
            m = re.search(r" b/Board/Tasks/(?:[^/]+/)?([^/]+)\.md$", line)
            tid = known.now(m.group(1)) if m else None
        elif tid and t is not None and line.startswith("+state:"):
            state = line[len("+state:"):].strip()
            run = out.setdefault(tid, [])
            if not run or run[-1][1] != state:
                run.append((t, state))
    return out


def _grouped(folder):
    """v15.2: a folder's notes flat or in their goal's folder, each ID once (vaultnotes.grouped_notes)."""
    found = grouped_notes(folder)
    return [(note_id(rel), path) for rel, path in found] if isinstance(found, list) else []


@looks_once
def read_tasks(vault):
    """{id: {type, component, state, t}} from the board's notes as they are now (t: the note's time)."""
    out = {}
    for nid, path in _grouped(os.path.join(vault, TASKS)):
        try:
            task = parse_task(read_note(path), nid)
            out[nid] = {"type": task["type"], "component": task["component"], "state": task["state"],
                        "t": os.stat(path).st_mtime}
        except (Malformed, OSError, ValueError):
            continue
    return out


def read_conformance(vault):
    """{task or goal, by the name it has now: its rows}: a note keeps the name its task had when it was written."""
    out, known = {}, _known(vault)
    for nid, path in sorted(_grouped(os.path.join(vault, CONFORMANCE)), key=lambda n: known.now(n[0]) == n[0]):
        try:
            out.setdefault(known.now(nid), {}).update(parse_conformance(read_note(path), nid)["rows"])
        except (Malformed, OSError, ValueError):
            continue
    return out


# ------------------------------------------------------------------ requirements and goals over time (K8)
def _row(line):
    """A conformance table line -> (requirement, result, commit), or None (the header, the rule, anything else)."""
    s = line.strip()
    if not s.startswith("|"):
        return None
    cells = [c.strip() for c in s.strip("|").split("|")]
    if len(cells) < 4:
        return None
    rid = cells[0].strip("`")
    if not REQ_ID_RE.fullmatch(rid):
        return None
    try:
        result, _ = parse_result(cells[2])
    except Malformed:
        return None
    return rid, result, cells[3].strip("`") or None


def _owner(rid):
    """A requirement's goal, or its task's identity (t212): what names.short gives of either."""
    return (naming.requirement_of(rid) or (rid,))[0]


@looks_once
def notes_history(vault):
    """The board's requirements and goals and the conformance notes, as they stood after each vault commit (`git log -p`,
    read-only), then as they stand now (a note not committed yet counts at its own time). ->
      requirements  {id: [(t, status)]}: written (on the board), tests accepted (its task's note has `accepted:`), then
                    its row's result: pending, passing, failing, owner run, replaced; one entry per change
      goals         {id: [(t, state)]}; reviewed [(t, goal)]: a `reviewed::` line written or changed
      accepted      [(t, task)]: an `accepted:` written or changed (the inspector accepted a tests commit)
      reruns        [(t, commit)]: a commit rows were first read at that is no accepted commit (a merge's rerun)
    IDs, states and short commit names only."""
    import board
    known = _known(vault)
    written, accepted, rows, goal_state, reviewed_val = {}, {}, {}, {}, {}
    out = {"requirements": {}, "goals": {}, "reviewed": [], "accepted": [], "reruns": []}
    seen_commits = set()
    of = {}                                     # {a goal's name or a task's number: its requirements read so far}
    gone = {(naming.short(t), r) for t, r in board.unbuilt_requirements(vault)}
    on = {}                                     # v2.0.0 (K4): {a spec requirement: the tasks' numbers that list it}

    def row_of(rid):
        """Its row, that of the newest task with one: one of the spec's may be on several. A task merged or dropped before it built it
        counts only while no other has a row."""
        got = rows.get(rid)
        got = {n: row for n, row in (got or {}).items() if (naming.short(n), rid) not in gone} or got
        return got[max(got, key=naming.sort_key)] if got else None

    def whose_is(rid):
        return on.get(rid) or {_owner(rid)}

    def id_now(rid):
        """A requirement as it is called now: a goal's by the name the goal has."""
        whose, number = naming.requirement_of(rid) or (None, None)         # a spec requirement's ID is none of the board's
        return "%s-r%d" % (known.now(whose), number) if naming.kind_of(whose) == "goals" else rid

    def status(rid):
        if rows.get(rid):
            return row_of(rid)[0]
        if any(accepted.get(x) for x in whose_is(rid)):
            return "tests accepted"
        return "written" if written.get(rid) else None

    def settle(t, touched):
        for rid in sorted(touched):
            st = status(rid)
            run = out["requirements"].setdefault(rid, [])
            if st is not None and (not run or run[-1][1] != st):
                run.append((t, st))

    def note_of(path):
        # v15.2: a note flat or in its goal's folder (method/vault-layout.md)
        m = re.match(r"^(Board/Tasks|Board/Goals|Conformance)/(?:[^/]+/)?([^/]+)\.md$", path)
        return (m.group(1), known.now(m.group(2))) if m else (None, None)      # a note renamed since, as it is called now

    def apply(t, kind, nid, sign, text, touched):
        if kind in ("Board/Tasks", "Board/Goals"):
            m = REQ_LINE_RE.match(text)
            listed = spec_line(text) if kind == "Board/Tasks" else None
            if listed or m and REQ_ID_RE.fullmatch(m.group(2)):
                rid = listed or id_now(m.group(2))
                written[rid] = written.get(rid, 0) + (1 if sign == "+" else -1)
                if listed:
                    (on.setdefault(rid, set()).add if sign == "+" else on.setdefault(rid, set()).discard)(naming.short(nid))
                for x in {naming.short(nid)} if listed else {_owner(rid)}:
                    of.setdefault(x, set()).add(rid)
                touched.add(rid)
            if kind == "Board/Goals" and sign == "+" and text.startswith("state:"):
                st = text[len("state:"):].strip()
                run = out["goals"].setdefault(nid, [])
                if st and (not run or run[-1][1] != st):
                    run.append((t, st))
                goal_state[nid] = st
            if kind == "Board/Goals" and sign == "+" and text.startswith("reviewed::"):
                v = text[len("reviewed::"):].strip()
                if v and reviewed_val.get(nid) != v:
                    out["reviewed"].append((t, nid))
                reviewed_val[nid] = v
        elif kind == "Conformance":
            if text.startswith("accepted:"):
                task = naming.short(nid)
                v = text[len("accepted:"):].strip().strip("'\"") or None
                if sign == "+":
                    if v and accepted.get(task) != v:
                        out["accepted"].append((t, nid))
                    accepted[task] = v
                elif accepted.get(task) == v:
                    accepted[task] = None
                touched.update(of.get(task) or ())
                return
            r = _row(text)
            if r is None:
                return
            rid, result, commit = id_now(r[0]), r[1], r[2]
            touched.add(rid)
            if sign == "-":
                rows.get(rid, {}).pop(nid, None)
                return
            rows.setdefault(rid, {})[nid] = (result, commit)
            of.setdefault(_owner(rid), set()).add(rid)
            if commit and commit not in seen_commits and commit not in accepted.values():
                out["reruns"].append((t, commit))
            if commit:
                seen_commits.add(commit)

    def commits(repo, prefix, *paths):
        """-> [(t, [(kind, nid, sign, text)])] of one repository's history, oldest first; prefix: where it sits in the
        vault ("" for the vault's own, "Conformance/" for the record's own repository, which the vault's ignores)."""
        text = _git(repo, "log", "--reverse", "-M", "--format=%x01%ct", "-p", "--unified=0", "--no-color", "--", *paths)
        out, t, kind, nid = [], None, None, None
        for line in (text or "").split("\n"):
            if line.startswith("\x01"):
                try:
                    t = float(line[1:])
                except ValueError:
                    t = None
                out.append((t, []))
            elif line.startswith("diff --git "):
                m = re.search(r" b/(.+)$", line)
                kind, nid = note_of(prefix + m.group(1)) if m else (None, None)
            elif out and kind and t is not None and line[:1] in ("+", "-") and not line.startswith(("+++", "---")):
                out[-1][1].append((kind, nid, line[0], line[1:]))
        return [c for c in out if c[0] is not None]

    history = commits(vault, "", "Board", CONFORMANCE)
    if os.path.isdir(os.path.join(vault, CONFORMANCE, ".git")):
        history += commits(os.path.join(vault, CONFORMANCE), CONFORMANCE + "/", ".")
    for t, changes in sorted(history, key=lambda c: c[0]):        # stable: the vault's before the record's at one time
        touched = set()
        for kind, nid, sign, text in changes:
            apply(t, kind, nid, sign, text, touched)
        settle(t, touched)

    # the notes as they stand now, at each one's time, where they differ from the history (or there is none)
    def notes(folder):
        got = []
        for nid, path in _grouped(os.path.join(vault, folder)):
            try:
                got.append((nid, read_note(path), os.stat(path).st_mtime))
            except (Malformed, OSError, ValueError):
                continue
        return sorted(got, key=lambda x: x[2])
    now_reqs = {}
    for nid, text_, mt in notes(TASKS):
        try:
            for r in parse_task(text_, nid)["requirements"]:
                now_reqs[r["id"]] = mt
                if r.get("spec"):
                    on.setdefault(r["id"], set()).add(naming.short(nid))
                    of.setdefault(naming.short(nid), set()).add(r["id"])
        except (Malformed, ValueError):
            continue
    for nid, text_, mt in notes(GOALS):
        try:
            g = parse_goal(text_, nid)
        except (Malformed, ValueError):
            continue
        for r in g["requirements"]:
            now_reqs[r["id"]] = mt
        run = out["goals"].setdefault(nid, [])
        if not run or run[-1][1] != g["state"]:
            run.append((max(mt, run[-1][0]) if run else mt, g["state"]))
        if g["reviewed"] and reviewed_val.get(nid) is None and not any(x[1] == nid for x in out["reviewed"]):
            out["reviewed"].append((mt, nid))
    for rid, mt in now_reqs.items():
        if not written.get(rid):
            written[rid] = 1
            of.setdefault(_owner(rid), set()).add(rid)
            settle_at = max(mt, (out["requirements"].get(rid) or [(mt,)])[-1][0])
            settle(settle_at, {rid})
    for nid, text_, mt in notes(CONFORMANCE):
        try:
            c = parse_conformance(text_, nid)
        except (Malformed, ValueError):
            continue
        touched = set()
        nid = known.now(nid)
        task = naming.short(nid)
        if c["accepted"] and accepted.get(task) != c["accepted"]:
            out["accepted"].append((mt, nid))
            accepted[task] = c["accepted"]
            touched.update(of.get(task) or ())
        for rid, row in c["rows"].items():
            if rows.get(rid, {}).get(nid) != (row["result"], row["commit"]):
                if row["commit"] and row["commit"] not in seen_commits and row["commit"] not in accepted.values():
                    out["reruns"].append((mt, row["commit"]))
                    seen_commits.add(row["commit"])
                rows.setdefault(rid, {})[nid] = (row["result"], row["commit"])
                touched.add(rid)
        for rid in sorted(touched):
            last = (out["requirements"].get(rid) or [(mt,)])[-1][0]
            settle(max(mt, last), {rid})
    for k in ("reviewed", "accepted", "reruns"):
        out[k].sort()
    out["requirements"] = {k: v for k, v in out["requirements"].items() if v}
    return out


# ------------------------------------------------------------------ letters
def read_letters(mail, known):
    """[{box, sender, t, ask, supersedes, tasks, slug_words}] for every letter in every mailbox and its handled/. The
    subject is read for the inspector's verdict words (`verdict`: "tests rejected", "done not accepted" or None) and
    dropped. known: the board's names as they are now (names.Known), which say the task a letter's order is of. v17.3 (K5): a `Verdict:` line gives the verdict instead (any of the four; verdict_from "line"); one that is
    none of the four gives none (verdict_from "bad"); no line, the words (verdict_from "words")."""
    out = []
    try:
        boxes = sorted(b for b in os.listdir(mail) if b not in SKIP_BOXES and os.path.isdir(os.path.join(mail, b)))
    except OSError:
        return out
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
                headers = letters_source.read_headers(path, labels=("from", "asking for", "supersedes", "subject",
                                                                    "verdict"))
                if headers is None:
                    continue
                try:
                    t = os.lstat(path).st_mtime
                except OSError:
                    continue
                slug = m.group(3).lower()
                named = mailnames.about(name, known) or {}
                tasks = [i for i in (named.get("task"), named.get("goal")) if i]
                sender = letters_source.sender_of(headers, name)[0] or m.group(2)
                if sender == factory_site.KIT_SENDER:
                    continue                  # v17.3 (K1): the kit's own letters (the watcher's) are no agent's
                words = (slug + " " + " ".join(headers.get("subject", []))).lower()
                verdict, verdict_from = None, None
                line = letters_source.verdict_of(headers.get("verdict"))      # v17.3 (K5): the line, where there is one
                if line == "bad":
                    verdict_from = "bad"                                     # none of the four: no verdict, no guess
                elif line:
                    verdict, verdict_from = line, "line"
                elif "reject" in words or "not accepted" in words or "not-accepted" in words or "not proven" in words:
                    verdict = "done not accepted" if ("done" in words and "test" not in words) else "tests rejected"
                    verdict_from = "words"
                ask = " ".join(headers.get("asking for", [])).strip().lower()
                try:
                    size = os.lstat(path).st_size
                except OSError:
                    size = 0
                out.append({"box": box, "sender": sender, "t": t, "ask": ask, "tasks": tasks,
                            "words": size / BYTES_PER_WORD, "wo": str(named["wo"]) if named.get("wo") else None,
                            "supersedes": bool(headers.get("supersedes")),
                            "correction": bool(re.search(r"(?:^|-)(?:correction|corrected|withdraw|withdrawal|withdrawn)(?:-|$)", slug)),
                            "verdict": verdict, "verdict_from": verdict_from, "digest": slug == "daily-digest"})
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
        kind = ("run failed" if int(ran.group(1)) != 0 else "run") if ran else "run failed" if verdict.startswith(
            "expectation not met") else "run denied" if verdict.startswith("denied") \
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


def rules_edits(repo):
    """v17.4 (K4): the millwright's rules edits in a crew repository: [(t, short sha, subject)], oldest first, of the
    commits whose one path is CLAUDE.md (the one commit form the fence allows it: `git -C <repo> commit -m "<message>" --
    CLAUDE.md`). Read from the log's names, never a diff; [] when it is not a repository."""
    text = _git(repo, "log", "--reverse", "--format=%x01%ct%x02%h%x02%s", "--name-only", "--no-color")
    out = []
    for block in (text or "").split("\x01")[1:]:
        head, _, rest = block.partition("\n")
        parts = head.split("\x02")
        names = [n for n in rest.split("\n") if n.strip()]
        if len(parts) == 3 and names == ["CLAUDE.md"]:
            try:
                out.append((float(parts[0]), parts[1], parts[2]))
            except ValueError:
                continue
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
def _gained(vault):
    """{task: when its orders were denied}, of the tasks another was merged into (v22.3): one of them opens again with no report
    refused, for what it gained."""
    import board
    try:
        rec = board.load(vault) if board.exists(vault) else None
    except Exception:
        rec = None                                # a record that cannot be read: the notes alone, as before it
    return {} if rec is None else {t: [r.get("at") or 0 for o in rec.orders.values() if o.get("task") == t
                                       for r in o.get("rulings") or [] if r.get("verdict") == "deny"] for t, item in rec.tasks.items() if item.get("gained")}


def read(vault, mail, runs, roster, owner, crew, kit=None, tz=datetime.timezone.utc, names=None):
    """-> {history, done, proven, tasks_done, mistakes, rework_from, active}. roster: {stem: type}; crew: {repository
    path: trade}; names: {repository path: its space}, the folder's name where it is not given; tz: the project's time zone, for
    days."""
    import board
    tasks = read_tasks(vault)
    history = board_history(vault)
    if history is None:      # not a repository: the board as it stands
        history = {tid: [(t["t"], t["state"])] for tid, t in tasks.items()}
    names = {repo: (names or {}).get(repo) or os.path.basename(repo) for repo in crew}
    by_component = {names[repo]: trade for repo, trade in crew.items()}
    letters = read_letters(mail, _known(vault) if board.exists(vault) else naming.Known(tasks=set(tasks) | set(history)))
    # v21.9: each letter looked at once here, never all of them again for a task or a work package
    packaged, sent = {}, {}                       # {task: the first trade given a package for it}; {(sender, task): [t]}
    for L in letters:
        for tid in L["tasks"]:
            sent.setdefault((L["sender"], tid), []).append(L["t"])
            if L["ask"].startswith("a work package") and roster.get(L["box"]) == "trade":
                packaged.setdefault(tid, L["box"])

    def agent_of(tid):
        t = tasks.get(tid) or {}
        if t.get("component") == "vault":
            return "vault"
        if naming.owner(tid) in roster:                          # v2.0.0 (K2): its name says whose it is
            return naming.owner(tid)
        if t.get("component") in by_component:
            return by_component[t["component"]]
        return packaged.get(tid)

    def sub_for(agent, sub):
        return sub if roster.get(agent) == "trade" else ""

    done, proven, tasks_done, mistakes, rework = {}, [], [], [], {}
    unbuilt = board.unbuilt(vault)                # v22.3 (K3): merged, dropped or moved: no work done
    gained, reopened, part = _gained(vault), set(), board.unbuilt_requirements(vault)
    conf, once = read_conformance(vault), {}      # once (v2.0.0, K4): a requirement of the spec's counts for the first task that proved it
    for at, tid in sorted((next((t for t, s in runs_ if s == "done"), None) or float("inf"), tid) for tid, runs_ in history.items()):
        for rid, r in conf.get(tid, {}).items():
            if r["result"] == "passing" and (tid, rid) not in part and at != float("inf"):
                once.setdefault(rid, tid)
    for tid, runs_ in history.items():
        first_done = next((t for t, s in runs_ if s == "done"), None)
        agent = agent_of(tid)
        if first_done is not None and tid not in unbuilt and (tasks.get(tid, {}).get("state") == "done" or runs_[-1][1] == "done"):
            done[tid] = _day(first_done, tz)
            tasks_done.append({"day": done[tid], "task": tid, "agent": agent})
            rows = conf.get(tid, {})
            n = sum(1 for rid, r in rows.items() if r["result"] in ("passing", "replaced") and once.get(rid, tid) == tid)
            if n:
                proven.append({"day": done[tid], "task": tid, "agent": agent, "n": n})
        elif first_done is not None and tid in unbuilt:                      # what of it was built before the rest was dropped
            n = sum(1 for rid, r in conf.get(tid, {}).items() if r["result"] in ("passing", "replaced") and (tid, rid) not in part and once.get(rid, tid) == tid)
            if n:
                proven.append({"day": _day(first_done, tz), "task": tid, "agent": agent, "n": n})
        for (t0, s0), (t1, s1) in zip(runs_, runs_[1:]):
            if s0 == "proposed done" and s1 == "open" and tid in gained and not any(t0 - 60 <= at <= t1 + 60 for at in gained[tid]):
                reopened.add((tid, t1))           # for what a merge brought it: no report was refused
            elif s0 == "proposed done" and s1 == "open":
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
    known = _known(vault)
    run_list = [dict(r, task=known.now(r["task"])) for r in read_runs(runs)]
    for r in run_list:
        if r["kind"] in ("run failed", "run denied"):
            mistakes.append({"kind": r["kind"], "agent": r["agent"], "sub": "", "task": r["task"], "t": r["t"]})
    commits, edits = {}, []
    for repo, trade in crew.items():
        edits += [{"repo": names[repo], "t": t, "sha": sha, "subject": subject}
                  for t, sha, subject in rules_edits(repo)]        # v17.4 (K4)
        for t, s in commit_subjects(repo):
            commits.setdefault(names[repo], []).append((t, s.startswith("Revert ")))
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
            times = sent.get((L["box"], tid), [])                 # oldest first, as the letters are
            after = bisect.bisect_right(times, L["t"])
            end = times[after] if after < len(times) else None
            active.setdefault(L["box"], []).append((L["t"], end, tid))
    for tid, runs_ in history.items():
        if (tasks.get(tid) or {}).get("component") != "vault":
            continue
        start = next((t for t, s in runs_ if s == "claimed"), None)
        if start is None:
            continue
        end = next((t for t, s in runs_ if s == "done" and t >= start), None)
        active.setdefault("vault", []).append((start, end, tid))
    # the orchestrator's: from a task's claim to its report of the task proposed done (the board's history), each time
    for orch in sorted(s for s, kind in roster.items() if kind == "orchestrator"):
        for tid, runs_ in history.items():
            if (tasks.get(tid) or {}).get("component") == "vault":
                continue
            start = None
            for t, s in runs_:
                if s == "claimed" and start is None:
                    start = t
                elif s == "proposed done" and start is not None:
                    active.setdefault(orch, []).append((start, t, tid))
                    start = None
            if start is not None:
                active.setdefault(orch, []).append((start, None, tid))
    clip_to_done(active, history)
    dropped = sort_spans(active)
    notes = notes_history(vault)
    return {"history": history, "unbuilt": unbuilt, "reopened": reopened, "done": done, "proven": proven, "tasks_done": tasks_done, "mistakes": mistakes,
            "rework_from": rework, "active": active, "letters": letters, "runs": run_list, "commits": commits,
            "rules_edits": sorted(edits, key=lambda e: e["t"]),
            "requirements": notes["requirements"], "goals": notes["goals"], "reviewed": notes["reviewed"],
            "accepted": notes["accepted"], "reruns": notes["reruns"], "spans_dropped": dropped, "gaps": read_gaps(vault)}


def read_gaps(vault):
    """v17.1 (K1): [(t, goal, found, kind, backfilled)], one per question note in Questions/<goal>/ with found: build or
    review, t its first commit to the vault (following moves), else its file's time; a kind not on the list counts as
    other. No title."""
    import vaultnotes
    out = []
    for goal, notes in vaultnotes.gap_notes(vault, vaultnotes.first_added(vault, vaultnotes.QUESTIONS)).items():
        for n in notes:
            if n["found"] in vaultnotes.GAP_FOUND:
                out.append((n["t"], goal, n["found"], n["kind"] if n["kind"] in vaultnotes.GAP_KINDS else "other",
                            n["backfilled"]))
    return sorted(out)


def clip_to_done(active, history):
    """v17.6 (K6): a span ends, at the latest, when its task is done (the board's first `done` at or after its start),
    and a span that starts once its task is done is dropped: a row's task is never a finished one. A trade's span ran
    to its next letter about the task, so a trade that wrote none held the task for weeks (11-15's subagent rows)."""
    for agent, spans in active.items():
        kept = []
        for t0, t1, tid in spans:
            runs_ = history.get(tid) or ()
            then = [s for t, s in runs_ if t0 is not None and t <= t0]
            if then and then[-1] == "done":
                continue                                  # done when it started (and not reopened since)
            done = next((t for t, s in runs_ if s == "done" and t0 is not None and t >= t0), None)
            if done is not None and (t1 is None or t1 > done):
                t1 = done
            kept.append((t0, t1, tid))
        spans[:] = kept


def sort_spans(active):
    """Each agent's (start, end, task) spans in place, by start, then end (an open span, end None, after every closed
    one), then task. A real board starts spans together (one commit claims several tasks; two letters share a minute),
    so the key never compares None with a time. A span whose start is unknown is dropped, never guessed. -> how many
    were dropped."""
    dropped = 0
    for agent, spans in active.items():
        kept = [s for s in spans if s[0] is not None]
        dropped += len(spans) - len(kept)
        kept.sort(key=lambda s: (s[0], float("inf") if s[1] is None else s[1], s[2] or ""))
        spans[:] = kept
    return dropped


def task_at(active, agent, t):
    """The agent's active task at t (the latest that started by then and has not ended), or None: overhead."""
    found = None
    for t0, t1, tid in active.get(agent, ()):
        if t0 <= t and (t1 is None or t < t1):
            found = tid
    return found
