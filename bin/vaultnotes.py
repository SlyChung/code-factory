"""vaultnotes -- the one parser of a factory vault's formats (method/spec-system.md). Standard library only.

The monitor's board source (monitor/collector/board_source.py) and `factory check vault` (bin/fleetcheck.py) both read
the vault's notes through this module, so a note is never read two ways (v12). What it reads: a note's front matter,
the `# <id> · <title>` heading and requirement lines of a board note (with a `run:: owner` or a `check:: vault
· <path> ...` line under one), a spec page's `state::` lines, and a conformance
note's table. A note that is not what its format says raises Malformed, whose message is a fixed short text, never
the note's content.
"""
import contextlib
import functools
import datetime
import os
import re
import stat
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
import names  # noqa: E402

GOALS, TASKS, SPECS, CONFORMANCE = os.path.join("Board", "Goals"), os.path.join("Board", "Tasks"), "Specs", "Conformance"
MAX_BYTES = 256 * 1024                           # a note larger than this is not read (and is named)
MAX_AFTER = 50                                   # a goal naming more phases before it than this is not read
GOAL_STATES = ("planned", "working", "ready for review", "accomplished")
TASK_STATES = ("planned", "open", "claimed", "held", "proposed done", "done")
SECTION_STATES = ("planned", "built", "pending")
RESULTS = ("passing", "failing", "pending", "owner run")       # and "replaced by <ids>"

ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9_]+)*")
REQ_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+")   # the spec's, a goal's or a task's
LINK_RE = re.compile(r"^\[\[([^\]|#]+)(?:#\^?([^\]|]+))?(?:\|[^\]]*)?\]\]$")
TITLE_RE = re.compile(r"^#\s+(\S+)\s+·\s+(.+?)\s*$")
SPEC_LINE_RE = re.compile(r"^- ([a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+)$")     # v2.0.0 (K4): a spec requirement a task lists, by its ID
REQ_LINE_RE = re.compile(r"^\s*-\s+(.+?)\s+\^([a-z0-9-]+)\s*$")
STATE_LINE_RE = re.compile(r"^state::\s*([a-z ]+?)\s*(?:·.*?)?\s\^([A-Za-z0-9-]+)\s*$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
CHECK_RE = re.compile(r"^\s+check::\s*(.*?)\s*$")
CHECKS = ("vault",)                              # the checks a requirement may name in place of a test (v12)
TARGET_RE = re.compile(r"^(?:[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?|later)$")
PHASE_RE = names.PHASE_NUMBER_RE                # a goal's phase:, a number, with a letter for one added between two (8b)
# v14: a goal's setup (K4) and the owner's sign-off of its readiness review (K3), lines of the goal note's body
SETUP_RE = re.compile(r"^setup::\s*(.*?)\s*$")
SETUP_ITEM_RE = re.compile(r"^\s+-\s+(.*?)\s*$")
SETUP_PARTS = ("environment", "unit", "crontab", "promotion", "owner")      # owner: v17.6 (K4)
OWNER_DONE_RE = re.compile(r"^done(?:\s+(\S+))?$")
REVIEWED_RE = re.compile(r"^reviewed::\s*(.*?)\s*$")


# v17.1 (K1): a design gap is a question note with `found:` and `kind:`; a working goal's build gaps are its review's
# `## Misses`, one line each, built from the notes
GAP_FOUND = ("build", "review")
GAP_KINDS = ("silent", "contradiction", "interface", "untestable", "prerequisite", "ruling", "other")
MISSES_HEADING_RE = re.compile(r"^##\s+misses\s*$", re.I)
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)")
TASK_LINK_RE = names.TASK_RE                   # a task's name, as a question links the task it parks


class Malformed(ValueError):
    """A note that is not what its format says. The message is a fixed short text, never the note's content."""


# ------------------------------------------------------------------ reading notes
def _board_place(path):
    """(vault, "Board/<Goals|Tasks>/...") for a board note's path in a vault with a board record, else None."""
    parts = os.path.normpath(os.path.abspath(path)).split(os.sep)
    for i in range(len(parts) - 2, 0, -1):
        if parts[i] == "Board" and parts[i + 1] in ("Goals", "Tasks"):
            vault = os.sep.join(parts[:i]) or os.sep
            if os.path.isfile(os.path.join(vault, "Board", "record", "board.json")):
                return vault, "/".join(parts[i:])
            return None
    return None


def one_look(vault):
    """v22.1 (K3): a context in which every note read here comes from one look at the board's record (board.look); one
    that does nothing in a vault that has no record."""
    if not os.path.isfile(os.path.join(vault, "Board", "record", "board.json")):
        return contextlib.nullcontext()
    import board                                  # bin/board.py, which imports this module
    return board.look(vault)


def goal_names(vault):
    """v2.0.0 (K2): {any name of a goal, one it had too: the name it has}, from the board's record; {} in a vault without one, whose
    goals never had another."""
    if not os.path.isfile(os.path.join(vault, "Board", "record", "board.json")):
        return {}
    import board
    return board.names_now(vault).goals


def looks_once(fn):
    """v22.1 (K3): for a reader of many notes whose first argument is the vault: all of them from one_look."""
    @functools.wraps(fn)
    def reader(vault, *args, **kw):
        with one_look(vault) if vault else contextlib.nullcontext():
            return fn(vault, *args, **kw)
    return reader


def board_notes(vault):
    """v19.1 (K7): {"Board/Goals/...md" | "Board/Tasks/...md": the item} from the board's record. Raises Malformed when
    the record cannot be read (nothing is read past it)."""
    import board                                  # bin/board.py, which imports this module
    try:
        rec = board.load_cached(vault)
    except (board.Unreadable, OSError) as e:
        raise Malformed("the board's record cannot be read: %s" % e)
    return {i["note"]: i for i in list(rec.goals.values()) + list(rec.tasks.values()) if i.get("note")}


def read_note(path):
    """-> the note's text, or raises Malformed. A symlink, a non-file or a file over MAX_BYTES is not read. v19.1 (K7):
    a goal or task note of a vault with a board record is read from the record (the kit's rendering of it), never from
    the file: a rendered note is never read back as the source, and a note the record does not hold is none."""
    place = _board_place(path)
    if place:
        import board
        try:
            item = board.note_item(*place)
        except (board.Unreadable, OSError) as e:
            raise Malformed("the board's record cannot be read: %s" % e)
        if item is None:
            raise Malformed("not in the board's record (Board/record/): `factory board` adds a goal or task")
        return board.render(item)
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


LISTS = ("after", "spec", "builds", "waits_for", "orders", "replaces", "holds", "tags", "tables")   # tables: v17.7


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
    """`[[p1-t1-builders]]` -> ("p1-t1-builders", None); `[[The Tick Clock#^clock-store-commits]]` -> (page, block)."""
    m = LINK_RE.match(_scalar(text))
    if not m:
        raise Malformed("a link is not [[...]]")
    return m.group(1).strip(), (m.group(2).strip() if m.group(2) else None)


def board_id(text):
    """A list item naming a board note: `[[p1-t1-builders]]` or a bare `p1-t1-builders`."""
    t = _scalar(text)
    return link(t)[0] if t.startswith("[[") else t


def spec_line(line):
    """The spec requirement a task's line lists (`- clock-store-commits-r2`), or None; an ID of a task's or goal's own is none."""
    m = SPEC_LINE_RE.match(line)
    return m.group(1) if m and not names.requirement_of(m.group(1)) else None


def title_and_requirements(body, nid):
    title, reqs, inside = None, [], False
    for line in body:
        if line.startswith("#"):
            inside = line.strip().lower() == "## requirements"
        if title is None:
            m = TITLE_RE.match(line)
            if m:
                if m.group(1) != nid:
                    raise Malformed("the heading's ID is not the note's")
                title = m.group(2)
                continue
        m = REQ_LINE_RE.match(line)
        if m and REQ_ID_RE.fullmatch(m.group(2)):
            reqs.append({"id": m.group(2), "text": m.group(1), "owner_run": False, "check": None})
        elif inside and spec_line(line):
            reqs.append({"id": spec_line(line), "text": "", "spec": True, "owner_run": False, "check": None})
        elif reqs and reqs[-1].get("spec") and re.match(r"^\s+removed::", line):
            reqs[-1].update({"removed": True}, **({"settled": True} if line.rstrip().endswith("no test to retire") else {}))
        elif reqs and re.match(r"^\s+run::\s*owner\b", line):
            reqs[-1]["owner_run"] = True
        elif reqs and CHECK_RE.match(line):
            reqs[-1]["check"] = check_paths(CHECK_RE.match(line).group(1))
    if title is None:
        raise Malformed("no `# <id> · <title>` heading")
    return title, reqs


def retired(tasks):
    """v2.0.0 (K4): the spec's requirements whose tests are gone: a task that lists each to retire them is done, and no open one lists it.
    Nothing waits on a run of one, whatever an older task's conformance note says. tasks: {id: a parsed task}."""
    gone, left = set(), set()                     # {(requirement, the repository its task works in)}
    for t in tasks.values():
        for r in t.get("requirements") or []:
            if r.get("spec"):
                (gone if t["state"] == "done" and r.get("removed") else left if t["state"] != "done" else set()).add((r["id"], t.get("component")))
    built = {(r["id"], t.get("component")) for t in tasks.values() for r in t.get("requirements") or [] if t.get("component") != "owner"}
    return {rid for rid, _ in gone} - {rid for rid, _ in left} - {rid for rid, _ in built - gone}          # each repository's own


def check_paths(value):
    """`vault · Specs/The Tick Clock.md · Home.md` -> the paths: the notes a vault chore's requirement is proven on. A
    bare `vault` -> [], the whole vault, as `factory check vault` with no path (v13; v12 refused it)."""
    kind, *paths = [p.strip() for p in value.split("·")]
    if kind not in CHECKS:
        raise Malformed("a check:: line is not `check:: vault`, bare or with `· <path> · ...`")
    return [p for p in paths if p]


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


def parse_setup(lines):
    """A goal's `setup::` block (method/spec-system.md, v14): what its repositories need on the machine.
    -> (setup, problems): setup is None when the note has no block, [] for `setup:: none`, else one dict per item,
    {part, what, repository, line}; problems are (line, text), for `factory check vault` (board.setup)."""
    setup, problems, i = None, [], 0
    while i < len(lines):
        m = SETUP_RE.match(lines[i])
        if not m:
            i += 1
            continue
        if setup is not None:
            problems.append((i + 1, "a second setup:: block: a goal states its setup once"))
            i += 1
            continue
        rest, start = m.group(1), i
        i += 1
        if rest == "none":
            setup = []
            continue
        if rest:
            problems.append((start + 1, "setup:: is followed by its items on the lines below, or by `none`"))
        setup = []
        while i < len(lines) and SETUP_ITEM_RE.match(lines[i]):
            item = SETUP_ITEM_RE.match(lines[i]).group(1)
            part, sep, value = item.partition(":")
            part, value = part.strip(), value.strip()
            if part == "owner":                     # v17.6 (K4): `- owner: <what> · <id>[ · done <date>]`
                fields = [x.strip() for x in value.split("·")]
                what, oid = (fields + ["", ""])[:2]
                done, bad = None, None
                if len(fields) == 3:
                    m = OWNER_DONE_RE.match(fields[2])
                    if not m:
                        bad = "an owner step is ticked `· done <YYYY-MM-DD>`"
                    elif not m.group(1):
                        bad = "an owner step ticked with no date: `· done <YYYY-MM-DD>`"
                    else:
                        try:
                            done = _date(m.group(1), "done")
                        except Malformed:
                            bad = "an owner step's done date is not a date"
                if len(fields) not in (2, 3) or not what or not ID_RE.fullmatch(oid or ""):
                    bad = "an owner step is `- owner: <what the owner does> · <a short id>`"
                if bad:
                    problems.append((i + 1, bad))
                else:
                    setup.append({"part": part, "what": what, "id": oid, "done": done, "repository": None, "line": i + 1})
                i += 1
                continue
            what, _, repository = (x.strip() for x in value.partition("·"))
            if part == "environment" and not repository:
                what, repository = value, value
            if not sep or part not in SETUP_PARTS or not what or not repository or "·" in repository:
                problems.append((i + 1, "a setup:: item is not `- <%s>: <what> · <repository>` "
                                        "(an environment: `- environment: <repository>`)" % "|".join(SETUP_PARTS)))
            else:
                setup.append({"part": part, "what": what, "repository": repository, "line": i + 1})
            i += 1
        if not setup and not problems:
            problems.append((start + 1, "an empty setup:: block: write `setup:: none`"))
    return setup, problems


CARRIED_RE = re.compile(r"^\s*(?:-\s+)?carried forward::\s*(.*?)\s*$")
# The review of #39 (K6): spaces around the hyphen optional, the requirement written whole (`t9-r3`) or as the
# suffix that completes the task's ID (`r3`), and a comma before the why optional, as the first factory writes it
CARRIED_FORM_RE = re.compile(r"^\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]\s*-\s*(?:`((?:[a-z0-9]+(?:-[a-z0-9]+)*-)?r[0-9]+)`\s*)?"
                             r",?\s*(.*?)(?:\s+·\s+to\s+\[\[([^\]|#]+)(?:\|[^\]]*)?\]\])?\s*$")


def parse_carried(lines):
    """v18.5 (K6): a goal's `carried forward::` lines, the first factory's form: `carried forward:: [[<task>]] -
    `<requirement>` <why>` (or `[[<task>]]-`r<n>`, <why>`: see CARRIED_FORM_RE), the requirement optional, and `· to [[<goal>]]` at the end when the receiving goal is not
    the one whose after: names this one. -> (carried, problems): [{task, requirement, to, why, line}], and (line,
    text) for a line that is not in the form. line counts from 1 in `lines`."""
    out, problems = [], []
    for i, line in enumerate(lines):
        m = CARRIED_RE.match(line)
        if not m:
            continue
        f = CARRIED_FORM_RE.match(m.group(1))
        if not f:
            problems.append((i + 1, "a carried forward:: line is not `carried forward:: [[<task>]] - `<requirement>` "
                                    "<why>` (the requirement optional; `· to [[<goal>]]` at the end names the receiver)"))
            continue
        task, req = f.group(1).strip(), f.group(2)
        if req and "-" not in req:                       # the suffix: it completes the linked task's number
            req = names.requirement(task, int(req[1:]))
        out.append({"task": task, "requirement": req, "to": f.group(4).strip() if f.group(4) else None,
                    "why": f.group(3).strip(), "line": i + 1})
    return out, problems


def receiver(goals, giver, item, task_goal=None):
    """The goal that receives a carried item: the line's `to`; else, when the task is another goal's (task_goal: {task:
    its goal}), that goal, where it already lives (the review of #39); else the one goal whose after: names the giver;
    None when there is none or more than one. goals: {id: parsed goal}."""
    if item.get("to"):
        return item["to"]
    home = (task_goal or {}).get(item["task"])
    if home and home != giver:
        return home
    after = sorted(gid for gid, g in goals.items() if giver in (g.get("after") or []))
    return after[0] if len(after) == 1 else None


def carried_chain(goals, task_goal=None):
    """{task: [(giver, receiver, item)]} following each carried task from goal to goal, in order. A loop stops.
    task_goal: {task: its goal}, so a line naming another goal's task carries it into that goal. A chain begins at the goal
    no other line carries the task to (v22.3: a task may be carried twice), the task's own first."""
    by_giver = {}
    for gid, g in goals.items():
        for item in g.get("carried") or []:
            by_giver.setdefault((gid, item["task"]), item)
    out, got = {}, {(receiver(goals, gid, item, task_goal), task) for (gid, task), item in by_giver.items()}
    for (gid, task), item in sorted(by_giver.items(), key=lambda x: (x[0] in got, (task_goal or {}).get(x[0][1]) != x[0][0], x[0])):
        if task in out:
            continue
        chain, at, seen = [], gid, set()
        while (at, task) in by_giver and at not in seen:
            seen.add(at)
            it = by_giver[(at, task)]
            to = receiver(goals, at, it, task_goal)
            chain.append((at, to, it))
            if to is None:
                break
            at = to
        out[task] = chain
    return out


def carried_worked(goals, task_goal, state):
    """v21.11 (K2): {task: (the goal it is worked in, the goal that carried it there)} for each task carried out of its own
    goal, by the rule of carried_ways."""
    return {task: (way[-1], ([task_goal[task]] + way)[-2]) for task, way in carried_ways(goals, task_goal, state).items()
            if way[-1] != task_goal[task]}


def carried_ways(goals, task_goal, state):
    """{task: [each goal that received it so far, in order]} for each task carried out of its own goal. From its own goal on (task_goal), a task moves only when the goal it is in is accomplished: until then it is
    worked there, as a line may carry one requirement of it. A line that sends it to no goal of goals carries nothing.
    state: {goal: its state}."""
    lines = {}
    for gid, g in goals.items():
        for item in g.get("carried") or []:
            lines.setdefault((gid, item["task"]), item)
    out = {}
    for task in sorted({task for _, task in lines if task_goal.get(task)}):
        at, seen, way = task_goal[task], set(), []
        while (at, task) in lines and at not in seen and state.get(at) == "accomplished":
            seen.add(at)
            to = receiver(goals, at, lines[(at, task)])          # no `to`: the goal that comes after it
            if to not in state:
                break
            at = to
            way.append(at)
        if way:
            out[task] = way
    return out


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
    phase = props.get("phase") or None
    if phase is not None and not PHASE_RE.fullmatch(phase):
        raise Malformed("phase is not a number, with a letter for one added between two (8, 8b)")
    title, reqs = title_and_requirements(body, nid)
    reviewed = [REVIEWED_RE.match(line).group(1) for line in body if REVIEWED_RE.match(line)]
    if len(reviewed) > 1:
        raise Malformed("more than one reviewed:: line")
    setup, _ = parse_setup(body)
    return {"id": nid, "title": title, "state": state, "target": target, "phase": phase,
            "reviewed": _date(reviewed[0], "reviewed") if reviewed else None, "setup": setup,
            "after": [board_id(a) for a in props.get("after", [])], "spec": [link(s)[0] for s in props.get("spec", [])],
            "started": _date(props.get("started"), "started"), "accomplished": _date(props.get("accomplished"), "accomplished"),
            "requirements": reqs, "carried": parse_carried(body)[0]}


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
    tables = []                                 # v17.7 (K1): the marked tables whose files the task's orders carry
    for t in props.get("tables", []):
        page, block = link(t)
        tables.append({"page": page, "block": block})
    title, reqs = title_and_requirements(body, nid)
    return {"id": nid, "type": kind, "tables": tables, "title": title, "goal": board_id(props["goal"]), "builds": builds,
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


# ------------------------------------------------------------------ the vault's folders
OUTSIDE = "outside"


def grouped_notes(folder, vault=None):
    """v15.2 (method/vault-layout.md): -> sorted [(rel inside folder, path)] of the notes flat in a folder or in one
    folder below it (a goal's, an area's), each note ID (its file's name) once: the first found, flat before grouped,
    so a vault part-way through its move reads as before. None or OUTSIDE as _notes."""
    found = _notes(folder, recursive=True, vault=vault)
    if found is None or found == OUTSIDE:
        return found
    out, seen = [], set()
    for rel, path in sorted(found, key=lambda rp: (rp[0].count(os.sep), rp[0])):
        if rel.count(os.sep) > 1:
            continue
        nid = os.path.basename(rel)[:-3]
        if nid in seen:
            continue
        seen.add(nid)
        out.append((rel, path))
    return sorted(out)


def note_id(rel):
    """A note's ID from its path inside its folder: the file's name, whichever folder it is filed in (v15.2)."""
    return os.path.basename(rel)[:-3]


def _notes(folder, recursive=False, vault=None):
    """-> sorted [(rel inside folder, path)] of the .md files; None when the folder is missing; OUTSIDE when it, or a
    folder on the way to it, is a link that leads out of the vault (review of #2: only the last part was checked)."""
    out = []
    place = _board_place(os.path.join(folder, "x.md"))
    if place and os.path.isdir(folder):          # v19.1 (K7): the board's notes as the record holds them
        top = os.path.dirname(place[1])
        try:
            notes = board_notes(place[0])
        except Malformed:
            notes = {}
        for rel in sorted(notes):
            if rel.startswith(top + "/") and (recursive or "/" not in rel[len(top) + 1:]):
                inner = rel[len(top) + 1:].replace("/", os.sep)
                out.append((inner, os.path.join(folder, inner)))
        return sorted(out)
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


# ------------------------------------------------------------------ v17.1 (K1): design gaps
def parse_question(text):
    """A question note -> {found, kind, backfilled, settled}: `found:` and `kind:` as written (None when missing; the
    checks judge them), `backfilled: true`, and a `settled::` line. Raises Malformed for a note with no front matter."""
    props, body = front_matter(text)
    return {"found": props.get("found") or None, "kind": props.get("kind") or None,
            "backfilled": str(props.get("backfilled", "")).lower() == "true",
            "settled": any(re.match(r"^settled::\s*\[\[", line) for line in body)}


def misses_items(lines):
    """A readiness review's `## Misses` -> [(index, item text, [linked note titles])], one per top-level list item, in
    order; [] with no such section."""
    out, inside = [], False
    for i, line in enumerate(lines):
        if line.startswith("#"):
            inside = bool(MISSES_HEADING_RE.match(line.strip()))
            continue
        if inside and re.match(r"^[-*]\s+", line):
            text = re.sub(r"^[-*]\s+", "", line).rstrip()
            out.append((i, text, [m.strip() for m in WIKILINK_RE.findall(text)]))
    return out


QUESTIONS = "Questions"


def review_rel(goal):
    """A goal's readiness review, inside the vault."""
    return "Design/%s readiness review.md" % goal


def first_added(vault, folder):
    """-> {rel inside the vault: the epoch time its note was first committed}, following moves (`git log -M`); {}
    without a repository or git. Read-only."""
    import subprocess
    try:
        r = subprocess.run(["git", "-C", vault, "-c", "core.quotePath=false", "log", "--reverse", "-M",
                            "--format=%x01%ct", "--name-status", "--", folder], capture_output=True, text=True,
                           timeout=60, env=dict(os.environ, GIT_PAGER="cat", LC_ALL="C"))
    except (OSError, subprocess.SubprocessError):
        return {}
    if r.returncode != 0:
        return {}
    out, t = {}, None
    for line in r.stdout.split("\n"):
        if line.startswith("\x01"):
            try:
                t = float(line[1:])
            except ValueError:
                t = None
            continue
        parts = line.split("\t")
        if t is None or len(parts) < 2:
            continue
        if parts[0] == "A":
            out.setdefault(parts[1], t)
        elif parts[0].startswith("R") and len(parts) == 3:
            out[parts[2]] = out.pop(parts[1], t)
        elif parts[0] == "D":
            out.pop(parts[1], None)
    return out


def gap_notes(vault, times=None):
    """v17.1 (K1): -> {goal folder: [{title, rel, found, kind, backfilled, settled, t, links}]}: each question note in
    Questions/<goal>/, as parse_question reads it, with t its first commit (times, from first_added), else its file's
    time. A note that can't be read is left out (factory check vault names it). Titles and properties only."""
    root = os.path.join(vault, QUESTIONS)
    out = {}
    try:
        folders = sorted(os.listdir(root))
    except OSError:
        return out
    times = times or {}
    for goal in folders:
        found = _notes(os.path.join(root, goal), vault=vault)
        if not found or found == OUTSIDE:
            continue
        for rel, path in found:
            try:
                text = read_note(path)
                q = parse_question(text)
                t = times.get("%s/%s/%s" % (QUESTIONS, goal, rel.replace(os.sep, "/"))) or os.stat(path).st_mtime
            except (Malformed, OSError):
                continue
            # v17.2 (K3): the board IDs it links, as the task it parks; the text itself goes no further
            links = sorted({n.strip() for n in WIKILINK_RE.findall(text) if TASK_LINK_RE.fullmatch(n.strip())})
            out.setdefault(goal, []).append(dict(q, title=rel[:-3], t=t, links=links,
                                                 rel="%s/%s/%s" % (QUESTIONS, goal, rel.replace(os.sep, "/"))))
    return out


def hand_misses(vault, goal, titles):
    """The items of a goal's review's `## Misses` that link none of `titles` (its found: build notes): written by
    hand, kept and counted. -> their number (0 without a review)."""
    try:
        lines = read_note(os.path.join(vault, *review_rel(goal).split("/"))).split("\n")
    except Malformed:
        return 0
    return sum(1 for _, _, names in misses_items(lines) if not any(n in titles for n in names))


def misses_line(title, kind, backfilled=False):
    """One build gap's line in `## Misses`: `- [[<title>]] · <kind>`, and `· backfilled` for one filed after the fact."""
    return "- [[%s]] · %s%s" % (title, kind or "other", " · backfilled" if backfilled else "")
