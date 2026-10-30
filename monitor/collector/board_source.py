"""The board and the roadmap (v11): the vault's goals, tasks, spec states and conformance record, with what holds each
task, for GET /api/board and GET /api/roadmap. The formats are the kit's method/spec-system.md.

What is read, and nothing else:
  * <vault>/Board/Goals/*.md and <vault>/Board/Tasks/*.md: the front matter, the `# <id> · <title>` heading and the
    requirement lines (`- <sentence> ^<id>`, with a `run:: owner` line under one);
  * <vault>/Specs/**/*.md: the `state::` lines under the headings, with their block IDs; nothing else of a page;
  * <vault>/Conformance/*.md: the front matter and the table's rows;
  * <vault>/Decisions/*.md (vault.decisions): only their `factory:` lines, as Health reads them;
  * the run queue, <mail folder>/<layout.runs>/*.md, through the run console's own parser (bin/fleetruns.py), and the
    verdicts beside the requests in its handled/ (the panel's own reading, W4, is not here);
  * which letters are owed a reply: the letters source's verdicts, by file name only.
Never a letter's body, ask line or subject: a hold names its letter by its Mail id (the owner's) or by the mailbox it
waits on, and the page takes the subject from Mail, which already shows the owner's letters. A run request's purpose
is served written out as the console prints it (visible()); its command block is not served here.

A note that cannot be read as its format says is counted and named (its path in the vault) in `sources`, never fatal.
Standard library only."""
import datetime
import heapq
import os
import re
import stat
import sys
import threading
import time
import unicodedata

import factory_site as site  # noqa: E402

KIT = site.KIT
for _part in ("hooks", "bin"):
    _p = os.path.join(KIT, _part)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mailnames  # noqa: E402

GOALS, TASKS, SPECS, CONFORMANCE = os.path.join("Board", "Goals"), os.path.join("Board", "Tasks"), "Specs", "Conformance"
DECISIONS = "Decisions"                          # vault.decisions
MAX_BYTES = 256 * 1024                           # a note larger than this is not read (and is named)
MAX_NOTES = 5000                                 # notes of one kind read at once; past this they are counted
CACHE_SECONDS = 10.0                             # a document is rebuilt at most this often
MAX_AFTER = 50                                   # a goal naming more phases before it than this is not read
GOAL_STATES = ("planned", "working", "ready for review", "accomplished")
TASK_STATES = ("planned", "open", "claimed", "held", "proposed done", "done")
SECTION_STATES = ("planned", "built", "pending")
RESULTS = ("passing", "failing", "pending", "owner run")       # and "replaced by <ids>"
IN_PROGRESS, TO_DO = ("claimed", "proposed done"), ("planned", "open")
HOLD_ORDER = {"you": 0, "loop": 1, "stale": 2}                 # then the others, oldest first
HANDLED_DAYS = 7

ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REQ_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+")
LINK_RE = re.compile(r"^\[\[([^\]|#]+)(?:#\^?([^\]|]+))?(?:\|[^\]]*)?\]\]$")
TITLE_RE = re.compile(r"^#\s+(\S+)\s+·\s+(.+?)\s*$")
REQ_LINE_RE = re.compile(r"^\s*-\s+(.+?)\s+\^([a-z0-9-]+)\s*$")
STATE_LINE_RE = re.compile(r"^state::\s*([a-z ]+?)\s*(?:·.*?)?\s\^([A-Za-z0-9-]+)\s*$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
TARGET_RE = re.compile(r"^(?:[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?|later)$")


class Malformed(ValueError):
    """A note that is not what its format says. The message is a fixed short text, never the note's content."""


# ------------------------------------------------------------------ reading notes
def read_note(path):
    """-> the note's text, or raises Malformed. A symlink, a non-file or a file over MAX_BYTES is not read."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        raise Malformed("cannot be read")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Malformed("not a file")
        if st.st_size > MAX_BYTES:
            raise Malformed("too large")
        data = b""
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            data += chunk
    finally:
        os.close(fd)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise Malformed("not UTF-8 text")


def _scalar(value):
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v


def _list(value):
    """`[a, "[[b]]", c]` -> ["a", "[[b]]", "c"]; commas inside [[ ]] or quotes do not split."""
    v = value.strip()
    if not (v.startswith("[") and v.endswith("]")):
        raise Malformed("a list property is not [ ... ]")
    inner, items, cur, depth, quote = v[1:-1], [], "", 0, None
    i = 0
    while i < len(inner):
        ch = inner[i]
        if quote:
            if ch == quote:
                quote = None
            else:
                cur += ch
        elif ch in "\"'":
            quote = ch
        elif inner.startswith("[[", i):
            depth += 1
            cur += "[["
            i += 1
        elif inner.startswith("]]", i) and depth:
            depth -= 1
            cur += "]]"
            i += 1
        elif ch == "," and not depth:
            items.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    if quote or depth:
        raise Malformed("a list property is not closed")
    if cur.strip():
        items.append(cur.strip())
    return items


LISTS = ("after", "spec", "builds", "waits_for", "orders", "replaces", "holds", "tags")


def front_matter(text):
    """-> ({property: value}, the lines after it). A list property is a list; anything else a string."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise Malformed("no front matter")
    try:
        close = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise Malformed("front matter not closed")
    props = {}
    for line in lines[1:close]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        key = key.strip()
        if not sep or not key or line[:1].isspace():
            raise Malformed("a front-matter line is not key: value")
        value = value.split(" #", 1)[0] if not value.strip().startswith(("\"", "'", "[")) else value
        props[key] = _list(value) if key in LISTS else _scalar(value)
    return props, lines[close + 1:]


def link(text):
    """`[[clock-t1]]` -> ("clock-t1", None); `[[The Tick Clock#^clock-store-commits]]` -> (page, block)."""
    m = LINK_RE.match(_scalar(text))
    if not m:
        raise Malformed("a link is not [[...]]")
    return m.group(1).strip(), (m.group(2).strip() if m.group(2) else None)


def board_id(text):
    """A list item naming a board note: `[[clock-t1]]` or a bare `clock-t1`."""
    t = _scalar(text)
    return link(t)[0] if t.startswith("[[") else t


def title_and_requirements(body, nid):
    title, reqs = None, []
    for line in body:
        if title is None:
            m = TITLE_RE.match(line)
            if m:
                if m.group(1) != nid:
                    raise Malformed("the heading's ID is not the note's")
                title = m.group(2)
                continue
        m = REQ_LINE_RE.match(line)
        if m and REQ_ID_RE.fullmatch(m.group(2)):
            reqs.append({"id": m.group(2), "text": m.group(1), "owner_run": False})
        elif reqs and re.match(r"^\s+run::\s*owner\b", line):
            reqs[-1]["owner_run"] = True
    if title is None:
        raise Malformed("no `# <id> · <title>` heading")
    return title, reqs


def _date(value, what):
    if value in (None, ""):
        return None
    if not DATE_RE.match(value):
        raise Malformed("%s is not YYYY-MM-DD" % what)
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        raise Malformed("%s is not a date" % what)
    return value


def parse_goal(text, nid):
    props, body = front_matter(text)
    if props.get("type") != "goal":
        raise Malformed("type is not goal")
    if props.get("id") != nid:
        raise Malformed("id is not the note's name")
    state = props.get("state", "")
    if state not in GOAL_STATES:
        raise Malformed("state is not a goal's")
    if len(props.get("after", [])) > MAX_AFTER:
        raise Malformed("after: names more than %d phases" % MAX_AFTER)
    target = props.get("target") or None
    if target is not None and not TARGET_RE.match(target):
        raise Malformed("target is not a date, a month or later")
    title, reqs = title_and_requirements(body, nid)
    return {"id": nid, "title": title, "state": state, "target": target,
            "after": [board_id(a) for a in props.get("after", [])], "spec": [link(s)[0] for s in props.get("spec", [])],
            "started": _date(props.get("started"), "started"), "accomplished": _date(props.get("accomplished"), "accomplished"),
            "requirements": reqs}


def parse_task(text, nid):
    props, body = front_matter(text)
    kind = props.get("type")
    if kind not in ("task", "chore"):
        raise Malformed("type is not task or chore")
    if props.get("id") != nid:
        raise Malformed("id is not the note's name")
    state = props.get("state", "")
    if state not in TASK_STATES:
        raise Malformed("state is not a task's")
    if not props.get("goal"):
        raise Malformed("no goal")
    try:
        rank = int(props.get("rank", ""))
    except ValueError:
        raise Malformed("rank is not a number")
    builds = []
    for b in props.get("builds", []):
        page, block = link(b)
        builds.append({"page": page, "block": block})
    replaces = [_scalar(r) for r in props.get("replaces", [])]
    if any(not REQ_ID_RE.fullmatch(r) for r in replaces):
        raise Malformed("replaces holds something that is not a requirement ID")
    title, reqs = title_and_requirements(body, nid)
    return {"id": nid, "type": kind, "title": title, "goal": board_id(props["goal"]), "builds": builds,
            "component": props.get("component") or None, "waits_for": [board_id(w) for w in props.get("waits_for", [])],
            "rank": rank, "state": state, "orders": [_scalar(o) for o in props.get("orders", [])], "replaces": replaces,
            "requirements": reqs}


def parse_spec_page(text):
    """-> {block id: state} for the page's `state::` lines."""
    out = {}
    for line in text.split("\n"):
        if not line.startswith("state::"):
            continue
        m = STATE_LINE_RE.match(line.strip())
        if not m or m.group(1) not in SECTION_STATES:
            raise Malformed("a state:: line is not `state:: planned|built|pending ... ^block-id`")
        out[m.group(2)] = m.group(1)
    return out


def parse_result(cell):
    c = cell.strip().strip("`").strip()
    if c in RESULTS:
        return c, []
    m = re.fullmatch(r"replaced by\s+(.+)", c)
    if m:
        ids = [x.strip().strip("`") for x in m.group(1).split(",")]
        if ids and all(REQ_ID_RE.fullmatch(x) for x in ids):
            return "replaced", ids
    raise Malformed("a result is not one of passing, failing, pending, owner run, replaced by <ids>")


def parse_conformance(text, nid):
    """-> {"task", "accepted", "rows": {requirement: {result, by, test, commit}}}."""
    props, body = front_matter(text)
    if props.get("type") != "conformance":
        raise Malformed("type is not conformance")
    task = board_id(props.get("task", ""))
    if task != nid:
        raise Malformed("task is not the note's name")
    rows, header = {}, None
    for line in body:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            if [c.lower() for c in cells[:4]] == ["requirement", "test", "result", "commit"]:
                header = cells
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        if len(cells) < 4:
            raise Malformed("a row has fewer than four cells")
        rid = cells[0].strip("`")
        if not REQ_ID_RE.fullmatch(rid):
            raise Malformed("a row's requirement is not an ID")
        result, by = parse_result(cells[2])
        rows[rid] = {"result": result, "by": by, "test": cells[1].strip("`") or None,
                     "commit": cells[3].strip("`") or None}
    if header is None:
        raise Malformed("no | Requirement | Test | Result | Commit | table")
    return {"task": task, "accepted": props.get("accepted") or None, "rows": rows}


# ------------------------------------------------------------------ the vault, read
class Problems:
    def __init__(self):
        self.named = []

    def add(self, rel, why):
        if len(self.named) < 200:
            self.named.append({"note": rel, "why": why})


OUTSIDE = "outside"


def _notes(folder, recursive=False, vault=None):
    """-> sorted [(rel inside folder, path)] of the .md files; None when the folder is missing; OUTSIDE when it, or a
    folder on the way to it, is a link that leads out of the vault (review of #2: only the last part was checked)."""
    out = []
    if not os.path.isdir(folder) or os.path.islink(folder):
        return None
    if vault is not None:
        root = os.path.realpath(vault)
        if not (os.path.realpath(folder) + os.sep).startswith(root + os.sep):
            return OUTSIDE
    for top, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".")) if recursive else []
        for f in sorted(files):
            if f.endswith(".md") and not f.startswith("."):
                out.append((os.path.relpath(os.path.join(top, f), folder), os.path.join(top, f)))
    return sorted(out)


def read_vault(vault, decisions=DECISIONS):
    """-> the vault's board, spec states, conformance and upgrades, with the problems found and the folders missing."""
    problems, missing, counts = Problems(), [], {}
    goals, tasks, specs, conf, ups = {}, {}, {}, {}, []

    def each(sub, parse, into, recursive=False, keyed=True):
        found = _notes(os.path.join(vault, sub), recursive, vault=vault)
        if found is None or found == OUTSIDE:
            missing.append(sub.replace(os.sep, "/"))
            counts[sub.replace(os.sep, "/")] = 0
            if found == OUTSIDE:
                problems.add(sub.replace(os.sep, "/"), "a link out of the vault, not read")
            return
        counts[sub.replace(os.sep, "/")] = len(found)
        for rel, path in found[:MAX_NOTES]:
            name = os.path.join(sub, rel).replace(os.sep, "/")
            nid = rel[:-3]
            if keyed and not ID_RE.fullmatch(nid):
                problems.add(name, "the name is not a board ID")
                continue
            try:
                into(nid, parse(read_note(path), nid) if keyed else parse(read_note(path)), name)
            except Malformed as e:
                problems.add(name, str(e))
        for rel, _ in found[MAX_NOTES:]:
            problems.add(os.path.join(sub, rel).replace(os.sep, "/"), "past the note limit")

    def put(table):
        def into(nid, value, name):
            table[nid] = value
        return into

    def put_spec(nid, value, name):
        specs[nid.rsplit("/", 1)[-1]] = value


    each(GOALS, parse_goal, put(goals))
    each(TASKS, parse_task, put(tasks))
    each(SPECS, parse_spec_page, put_spec, recursive=True, keyed=False)
    each(CONFORMANCE, parse_conformance, put(conf))
    for tid, t in list(tasks.items()):
        if t["goal"] not in goals:
            problems.add("%s/%s.md" % (TASKS.replace(os.sep, "/"), tid), "its goal is not on the board")
            del tasks[tid]
    import health_source
    ups, found = health_source.read_upgrades(vault, decisions)    # Health's own source, the old page too when named (W5)
    if found["decisions"] == "missing":
        missing.append(decisions)
    return {"goals": goals, "tasks": tasks, "specs": specs, "conformance": conf, "upgrades": ups,
            "problems": problems.named, "missing": missing, "counts": counts}


# ------------------------------------------------------------------ the run queue
def read_queue(queue, config, today, problems):
    """-> (waiting requests, handled ones of the last HANDLED_DAYS days with their verdicts). Each request as the panel
    needs it, through the console's parser; one it refuses is named in problems, never served."""
    import fleetruns
    waiting, handled = [], []
    if not queue or not os.path.isdir(queue):
        return waiting, handled
    for name in sorted(os.listdir(queue)):
        path = os.path.join(queue, name)
        if not name.endswith(".md") or name.startswith(".") or not os.path.isfile(path) or os.path.islink(path):
            continue
        try:
            req = fleetruns.parse(config, path)
        except (fleetruns.Invalid, OSError) as e:
            problems.add("runs/" + name, "not a run request the console will run" if isinstance(e, fleetruns.Invalid)
                         else "cannot be read")
            continue
        waiting.append(request_row(req, fleetruns))
    hdir = os.path.join(queue, "handled")
    if os.path.isdir(hdir) and not os.path.islink(hdir):
        cutoff = (today - datetime.timedelta(days=HANDLED_DAYS)).isoformat()
        for name in sorted(os.listdir(hdir)):
            if not name.endswith(".md") or name.endswith(".verdict.md"):
                continue
            named = mailnames.parse(name)
            if named is None or named["date"] < cutoff:
                continue
            verdict = None
            vpath = os.path.join(hdir, name[:-3] + ".verdict.md")
            try:
                vtext = read_note(vpath)
                first = next((l for l in vtext.split("\n") if l.strip()), "")
                verdict = fleetruns.shown(first.strip()[:200])
            except Malformed:
                pass
            handled.append({"id": name[:-3], "task": named["task"], "from": named["sender"], "date": named["date"],
                            "verdict": verdict})
    return waiting, handled


def char_names(text):
    """{code point as hex: Unicode name} for each character the run console writes out (bin/fleetruns.visible: anything
    but a newline and plain printable ASCII) that has a name. The page's port of visible() writes them out with these,
    since a browser has no names of its own (W4)."""
    out = {}
    for ch in text:
        if not (ch == "\n" or " " <= ch <= "~"):
            name = unicodedata.name(ch, "")
            if name:
                out["%04X" % ord(ch)] = name
    return out


def request_row(req, fleetruns):
    f = req["fields"]
    return {"id": req["id"], "task": f["task"], "wo": req["named"]["wo"], "from": f["from"],
            "purpose": fleetruns.shown(f["purpose"]), "user": fleetruns.shown(f["user"]), "root": f["user"] == "root",
            "date": req["named"]["date"], "output": fleetruns.shown(f["output"]) if f.get("output") else None,
            "notify": f.get("notify"), "owner_test": bool(f.get("output"))}


# ------------------------------------------------------------------ deriving the board
def owed_letters(verdicts, root=None):
    """The letters owed a reply, from the letters source's verdicts, each whose name carries a task's or goal's ID:
    [{box, name, task, date, sender, wo, subject}]. The subject (the owner, 18:42: every hold says which letter it is)
    is read from the letter's header block under root, never its body, and written out as the run console writes a
    field (fleetruns.shown); None without root or without a Subject line."""
    import fleetruns
    out = []
    for rel, why in (verdicts or {}).items():
        parts = rel.split("/")
        if why != "owed" or len(parts) != 2:
            continue
        named = mailnames.parse(parts[1])
        if not (named and named["task"]):
            continue
        subject = None
        if root:
            import letters_source
            found = letters_source.read_headers(os.path.join(root, parts[0], parts[1]), labels=("subject",)) or {}
            value = (found.get("subject") or [""])[0].strip()
            subject = fleetruns.shown(value) if value else None
        out.append({"box": parts[0], "name": parts[1], "task": named["task"], "date": named["date"],
                    "sender": named["sender"], "wo": named["wo"], "subject": subject})
    return sorted(out, key=lambda o: (o["date"], o["name"]))


def progress(tasks):
    n = {"done": 0, "in_progress": 0, "held": 0, "to_do": 0}
    for t in tasks:
        s = t["state"]
        n["done" if s == "done" else "in_progress" if s in IN_PROGRESS else "held" if s == "held" else "to_do"] += 1
    total = len(tasks)
    return dict(n, total=total, pct=(n["done"] / total) if total else None)


def order_goals(goals, problems):
    """Accomplished by the day signed off, then the current phase, then the planned ones along `after:`."""
    acc = sorted((g for g in goals.values() if g["state"] == "accomplished"),
                 key=lambda g: (g["accomplished"] is None, g["accomplished"] or "", g["id"]))
    current = sorted((g for g in goals.values() if g["state"] in ("working", "ready for review")),
                     key=lambda g: (g["started"] or "9999", g["id"]))
    if len(current) > 1:
        for g in current[1:]:
            problems.add("%s/%s.md" % (GOALS.replace(os.sep, "/"), g["id"]), "a second current phase: phases run one at a time")
    # The planned ones in one pass over the goals and their after: lists (review of #2: the old scan was quadratic):
    # each waits only on planned goals it names; a goal is placed, earliest target first, once all of those are.
    planned = {g["id"]: g for g in goals.values() if g["state"] == "planned"}
    waiting = {gid: 0 for gid in planned}
    then = {gid: [] for gid in planned}
    for gid, g in planned.items():
        for a in set(g["after"]):
            if a in planned and a != gid:
                waiting[gid] += 1
                then[a].append(gid)
            elif a == gid:
                waiting[gid] += 1      # after itself: a loop of one
    key = lambda g: (g["target"] or "~", g["id"])  # noqa: E731
    ready = [(key(planned[gid]), gid) for gid, n in waiting.items() if n == 0]
    heapq.heapify(ready)
    out_planned = []
    while ready:
        _, gid = heapq.heappop(ready)
        out_planned.append(planned[gid])
        for nxt in then[gid]:
            waiting[nxt] -= 1
            if waiting[nxt] == 0:
                heapq.heappush(ready, (key(planned[nxt]), nxt))
    left = sorted((planned[gid] for gid, n in waiting.items() if n > 0), key=key)
    for g in left:                 # a loop in after: what is left goes by target, and is named
        problems.add("%s/%s.md" % (GOALS.replace(os.sep, "/"), g["id"]), "after: runs in a loop")
    return acc, current[:1], out_planned + left


class Derive:
    """One build of both documents from what was read. owed: owed_letters(); loops: [[agent, ...]]; agents: the fleet's
    agents (for stale); crew: {component: trade}; queue: read_queue()'s waiting list."""

    def __init__(self, vault, owed=(), loops=(), agents=(), crew=None, queue=(), now=None, week=None):
        self.v, self.owed, self.loops, self.crew, self.queue = vault, list(owed), [set(l) for l in loops], crew or {}, list(queue)
        self.now = now if now is not None else time.time()
        self.week = week or {}
        import history_store
        self.stale = {a.get("name") for a in agents if a.get("kind") != "subagent"
                      and history_store.display_state(a, self.now) == "stale"}
        self.results = {}
        for note in vault["conformance"].values():
            for rid, row in note["rows"].items():
                self.results[rid] = row

    def owners(self, t):
        out = []
        if t["component"] and t["component"] in self.crew:
            out.append(self.crew[t["component"]])
        if t["state"] in ("claimed", "held", "proposed done") and site.SITE.types:
            out += [s for s, ty in site.SITE.types.items() if ty == "orchestrator"]
        return out

    def holds(self, t):
        if t["state"] == "done":
            return []
        out, owner = [], site.SITE.owner
        for o in self.owed:
            if o["task"] != t["id"]:
                continue
            letter = {"letter": o["name"][:-3], "since": o["date"], "sender": o["sender"], "wo": o["wo"], "subject": o["subject"]}
            if o["box"] == owner:
                out.append(dict(letter, kind="you", source="letter", mail_id=o["name"][:-3]))
            else:     # Mail lists only the owner's mailbox: a letter elsewhere has no page there
                out.append(dict(letter, kind="agent", to=o["box"], design=o["box"] not in site.SITE.roster, mail_id=None))
        for r in self.queue:
            if r["task"] == t["id"]:
                out.append({"kind": "you", "source": "run", "run_id": r["id"], "text": r["purpose"], "since": r["date"]})
        owners = self.owners(t)
        for group in self.loops:
            if group & set(owners):
                out.append({"kind": "loop", "agents": sorted(group)})
                break
        for o in owners:
            if o in self.stale:
                out.append({"kind": "stale", "agent": o})
        tasks = self.v["tasks"]
        for w in t["waits_for"]:
            if w not in tasks or tasks[w]["state"] != "done":
                out.append({"kind": "blocked", "task": w})
        out.sort(key=lambda h: (HOLD_ORDER.get(h["kind"], 3), h.get("since") or "9999"))
        return out

    def requirement(self, r):
        row = self.results.get(r["id"])
        return {"id": r["id"], "text": r["text"], "owner_run": r["owner_run"],
                "result": row["result"] if row else None, "replaced_by": row["by"] if row else [],
                "commit": row["commit"] if row else None}

    def section_state(self, page, block):
        return self.v["specs"].get(page, {}).get(block)

    def task_row(self, t):
        reqs = [self.requirement(r) for r in t["requirements"]]
        broken = [r["id"] for r in reqs if t["state"] == "done" and r["result"] == "failing"]
        return {"id": t["id"], "title": t["title"], "type": t["type"], "component": t["component"], "state": t["state"],
                "rank": t["rank"], "orders": t["orders"] if t["state"] in ("claimed", "held", "proposed done") else [],
                "owners": self.owners(t), "holds": self.holds(t), "broken": broken, "requirements": reqs,
                "builds": [dict(b, state=self.section_state(b["page"], b["block"])) for b in t["builds"]],
                "replaces": t["replaces"], "waits_for": t["waits_for"]}

    def goal_tasks(self, gid):
        return sorted((t for t in self.v["tasks"].values() if t["goal"] == gid), key=lambda t: (t["rank"], t["id"]))

    def signoff(self, g):
        if g["state"] != "ready for review":
            return None
        mail = next((o["name"][:-3] for o in self.owed if o["task"] == g["id"] and o["box"] == site.SITE.owner), None)
        return {"mail_id": mail}

    def goal_card(self, g, rows):
        p = progress(rows)
        first = next((h for r in rows for h in r["holds"]), None)
        signoff = self.signoff(g)
        if signoff is not None:
            first = {"kind": "you", "source": "signoff", "mail_id": signoff["mail_id"]}
        return {"id": g["id"], "title": g["title"], "state": g["state"], "target": g["target"], "after": g["after"],
                "started": g["started"], "accomplished": g["accomplished"], "progress": p,
                "week": self.week_change(g["id"], p), "first_hold": first, "signoff": signoff,
                "requirements": [self.requirement(r) for r in g["requirements"]],
                "broken": sorted({b for r in rows for b in r["broken"]})}

    def week_change(self, gid, p):
        then = self.week.get(gid)
        if then is None or p["pct"] is None or not then[1]:
            return None
        return p["pct"] - then[0] / then[1]

    def coverage(self, g, rows):
        """Each spec page the goal names (spec:) or its tasks build, with how many of its sections are planned, built and
        pending."""
        pages = list(dict.fromkeys(g.get("spec", [])))
        for r in rows:
            for b in r["builds"]:
                if b["page"] not in pages:
                    pages.append(b["page"])
        out = []
        for page in pages:
            states = list(self.v["specs"].get(page, {}).values())
            out.append({"page": page, "planned": states.count("planned"), "built": states.count("built"),
                        "pending": states.count("pending"), "found": page in self.v["specs"]})
        return out

    def board(self):
        problems = Problems()
        acc, current, planned = order_goals(self.v["goals"], problems)
        line = acc + current + planned
        goal = current[0] if current else None
        rows = [self.task_row(t) for t in self.goal_tasks(goal["id"])] if goal else []
        # review of #2, item 8: the summary counts the phase on screen; a break in another phase is listed under it
        summary = {"tasks": len(rows), "you": 0, "stuck": 0, "others": 0, "moving": 0,
                   "broken": sum(len(r["broken"]) for r in rows)}
        elsewhere = []
        for t in sorted(self.v["tasks"].values(), key=lambda t: (t["goal"], t["rank"], t["id"])):
            if goal and t["goal"] == goal["id"]:
                continue
            ids = [r["id"] for r in t["requirements"]
                   if t["state"] == "done" and (self.results.get(r["id"]) or {}).get("result") == "failing"]
            if ids:
                elsewhere.append({"task": t["id"], "goal": t["goal"], "requirements": ids})
        for r in rows:
            first = r["holds"][0]["kind"] if r["holds"] else None
            if first == "you":
                summary["you"] += 1
            elif first in ("loop", "stale"):
                summary["stuck"] += 1
            elif first is not None:
                summary["others"] += 1
            elif r["state"] in IN_PROGRESS:
                summary["moving"] += 1
        card = self.goal_card(goal, rows) if goal else None
        if card and card["signoff"] is not None:
            summary["you"] += 1
        return {"phase": {"index": line.index(goal) + 1 if goal else None, "of": len(line)}, "goal": card,
                "tasks": rows, "summary": summary, "broken_elsewhere": elsewhere, "queue": self.queue}, problems.named

    def roadmap(self):
        problems = Problems()
        acc, current, planned = order_goals(self.v["goals"], problems)
        out = []
        for part, goals in (("accomplished", acc), ("current", current), ("planned", planned)):
            for g in goals:
                rows = [self.task_row(t) for t in self.goal_tasks(g["id"])]
                out.append(dict(self.goal_card(g, rows), place=part, coverage=self.coverage(g, rows)))
        return {"goals": out, "upgrades": self.v["upgrades"]}, problems.named


# ------------------------------------------------------------------ the source
class BoardSource:
    """vault: the vault root; queue: the run queue folder (or None); config: the factory's settings (for the run
    console's parser and the crews), or None; store: the history store (a daily count per goal), or None."""

    def __init__(self, vault, tz, queue=None, config=None, store=None, crew=None, decisions=DECISIONS, clock=time.time,
                 cache_seconds=CACHE_SECONDS):
        self.vault, self.tz, self.queue_dir, self.config, self.store, self.clock = vault, tz, queue, config, store, clock
        self.decisions, self.cache_seconds = decisions, cache_seconds
        self.crew = crew if crew is not None else (crew_of(config) if config is not None else {})
        self.lock = threading.Lock()
        self._built = None        # (time, board doc, roadmap doc)
        self.inputs = lambda: ((), (), ())   # -> (letters verdicts, loops, agents): set by the collector

    def _today(self):
        return datetime.datetime.fromtimestamp(self.clock(), self.tz).date()

    def build(self):
        now = self.clock()
        today = self._today()
        if not self.vault or not os.path.isdir(self.vault):
            doc = {"error": "no vault folder"}
            return now, doc, doc
        v = read_vault(self.vault, self.decisions)
        problems = Problems()
        problems.named = list(v["problems"])
        waiting, handled = read_queue(self.queue_dir, self.config, today, problems) if self.config is not None else ([], [])
        verdicts, loops, agents = self.inputs()
        week = self.store.goal_counts_on((today - datetime.timedelta(days=7)).isoformat()) if self.store is not None else {}
        d = Derive(v, owed=owed_letters(verdicts, self.config.correspondence if self.config is not None else None), loops=loops, agents=agents, crew=self.crew, queue=waiting, now=now,
                   week=week)
        board, p1 = d.board()
        board["handled"] = handled
        roadmap, p2 = d.roadmap()
        if self.store is not None:
            counts = {}
            for t in v["tasks"].values():
                c = counts.setdefault(t["goal"], [0, 0])
                c[0] += t["state"] == "done"
                c[1] += 1
            self.store.record_goal_counts(today.isoformat(), {g: tuple(c) for g, c in counts.items()})
        seen = set()
        named = []
        for p in problems.named + p1 + p2:
            key = (p["note"], p["why"])
            if key not in seen:
                seen.add(key)
                named.append(p)
        sources = {"board": {"ok": True, "goals": len(v["goals"]), "tasks": len(v["tasks"]), "spec_pages": len(v["specs"]),
                             "conformance": len(v["conformance"]), "upgrades": len(v["upgrades"]),
                             "missing": v["missing"], "malformed": len(named), "named": named,
                             "queue": "off" if self.config is None else len(waiting)}}
        iso = datetime.datetime.fromtimestamp(now, self.tz).replace(microsecond=0).isoformat()
        board.update(now=iso, sources=sources)
        roadmap.update(now=iso, sources=sources)
        return now, board, roadmap

    def documents(self):
        with self.lock:
            if self._built is None or self.clock() - self._built[0] >= self.cache_seconds:
                self._built = self.build()
            return self._built[1], self._built[2]

    def poll(self):
        """One collector pass: rebuild when the cache is old, so the daily counts are kept even with no page open."""
        self.documents()

    def board_doc(self):
        b, _ = self.documents()
        return (503, b) if "error" in b else (200, b)

    def roadmap_doc(self):
        _, r = self.documents()
        return (503, r) if "error" in r else (200, r)

    def run_doc(self, rid):
        """GET /api/runs/<id>: a waiting request the console would run, as `factory run <id>` shows it: the file's text
        (the page writes it out with visible() and these names), its fingerprint, and the two commands to copy. Anything
        else, a handled request or one the console refuses included, is 404. Never logged."""
        missing = (404, {"error": "no such run request waiting"})
        if self.config is None or not self.queue_dir or not rid or not mailnames.parse(rid + ".md"):
            return missing
        path = os.path.join(self.queue_dir, rid + ".md")
        import fleetruns
        try:
            req = fleetruns.parse(self.config, path)
        except (fleetruns.Invalid, OSError):
            return missing
        text = req["raw"].decode("utf-8")
        names = char_names(text)
        return 200, {"id": req["id"], "text": text, "fingerprint": fleetruns.fingerprint(req["raw"]), "names": names,
                     "odd": fleetruns.visible(text)[1], "user": req["fields"]["user"], "root": req["fields"]["user"] == "root",
                     "sudo": bool(fleetruns.SUDO_RE.search(req["block"])),
                     "commands": {"run": "factory run %s" % req["id"], "deny": 'factory deny %s "<reason>"' % req["id"]}}


def crew_of(config):
    """{repository name: trade} for every repository in every trade's crew (the kit's own walk, bin/fleetkit.py)."""
    import fleetkit
    return {os.path.basename(repo): stem for repo, _, stem in fleetkit.crew(config)}
