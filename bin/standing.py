"""standing.py -- what runs without the owner reading it again (v18.4).

A rerun window (K2). When the owner runs a request he may also allow it again for a while: `factory run <id> --again`,
or yes to the console's question after a clean run. Until the window closes, a new request from the same sender whose
block, folder and user are byte for byte the same runs at the watcher's next pass, unasked; the name, the task and the
purpose may differ. Only as the owner's own user and with no sudo: a block that runs as anyone else, or calls sudo, is
never offered one. A window ends at runs.rerun_minutes, after runs.rerun_max runs, or at the first non-zero exit,
whichever comes first. It is the owner's record, <tools_dir>/watch/rerun-windows.json, where no agent writes (the
write fence lets an agent write only in its own lanes) and which no agent reads (the read hook's owner files).

A run by a window goes through fleetruns.execute, the one way a request runs: the same log, the same verdict beside the
request in handled/, its By: naming the window, and the usual result letter, which says it ran unasked. after: is
honoured: a request held by what it is after is not run.
"""
import contextlib
import fcntl
import getpass
import hashlib
import json
import os
import re
import shlex
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOWS = os.path.join("watch", "rerun-windows.json")


def windows_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], WINDOWS))


@contextlib.contextmanager
def locked(path):
    """The record, read under an exclusive lock and written back when the block ends. -> the record (a dict)."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
            if not isinstance(record, dict) or not isinstance(record.get("windows"), list):
                raise ValueError("not a windows record")
        except FileNotFoundError:
            record = {"next": 1, "windows": []}
        before = json.dumps(record, sort_keys=True)
        yield record
        if json.dumps(record, sort_keys=True) != before:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(record, handle, indent=1, sort_keys=True)
                handle.write("\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)


def block_print(block):
    return hashlib.sha256(block.encode("utf-8")).hexdigest()


def never(req, owner=None):
    """-> why this request may never run unasked, or None: it runs as a user not the owner's, or its block calls sudo."""
    import fleetruns
    owner = owner or getpass.getuser()
    if req["fields"]["user"] != owner:
        return "it runs as %s, not as the owner's own user %s" % (req["fields"]["user"], owner)
    if fleetruns.SUDO_RE.search(req["block"]):
        return "its block calls sudo"
    if req["fields"].get("check") or req["fields"].get("kind") == "reinstall":    # the review of #37, item 1
        return "it carries a check: command (kind: reinstall), which only the owner runs"
    return None


def offer(config, req, code, now=None):
    """`factory run <id> --again`, and the console's yes: open a window for the request just run. -> the line to print."""
    import fleetruns
    why = never(req)
    if why:
        return "no rerun window: %s" % why
    if code != 0:
        return "no rerun window: it exited %d" % code
    now = time.time() if now is None else now
    minutes, most = config.runs["rerun_minutes"], config.runs["rerun_max"]
    import runnumbers
    number = runnumbers.numbers_by_id(config).get(req["id"])
    with locked(windows_path(config)) as record:
        n = record.get("next", 1)
        record["next"] = n + 1
        record["windows"].append({"id": "W-%d" % n, "from": req["fields"]["from"], "cwd": req["fields"]["cwd"],
                                  "user": req["fields"]["user"], "block": block_print(req["block"]),
                                  "after_run": runnumbers.label(number) or req["id"], "opened": now,
                                  "until": now + minutes * 60, "max": most, "used": 0, "closed": None})
    until = time.strftime("%H:%M", time.localtime(now + minutes * 60))
    return fleetruns.shown("rerun window W-%d open until %s, up to %d runs: the same block from %s, in %s, as %s, runs "
                           "unasked at the next pass" % (n, until, most, req["fields"]["from"], req["fields"]["cwd"],
                                                         req["fields"]["user"]))


def is_open(w, now):
    return w.get("closed") is None and now < w["until"] and w["used"] < w["max"]


def open_windows(config, now=None):
    """-> the windows still open, for the console and the Board."""
    now = time.time() if now is None else now
    try:
        with open(windows_path(config), encoding="utf-8") as handle:
            record = json.load(handle)
        return [w for w in record.get("windows", []) if is_open(w, now)]
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return []


def window_for(windows, req, now):
    p = block_print(req["block"])
    f = req["fields"]
    for w in windows:
        if is_open(w, now) and (w["from"], w["cwd"], w["user"], w["block"]) == (f["from"], f["cwd"], f["user"], p):
            return w
    return None


def unasked_pass(config, now):
    """The watcher's runs pass: each waiting request an open window covers runs, in the queue's order, after: honoured.
    -> [(id, outcome)]."""
    import fleetlib
    import fleetruns
    if not open_windows(config, now) and not (config.runs.get("standing", True) and templates(config)):
        return []
    out = []
    owner = getpass.getuser()
    for e in fleetruns.entries(config):
        if e["running"] or e["problem"] is not None or e["held"]:
            continue
        try:
            req = fleetruns.parse(config, e["path"])
        except fleetruns.Invalid:
            continue
        if "template" in req["fields"]:        # K1: a request by template runs by its standing approval
            got = standing_run(config, e, req, now)
            if got:
                out.append((e["id"], got))
            continue
        if never(req, owner):
            continue
        with locked(windows_path(config)) as record:
            w = window_for(record["windows"], req, now)
            if w is None:
                continue
            w["used"] += 1                    # counted before it runs: a run that dies still used its turn
            wid = w["id"]
        try:
            code = fleetruns.execute(config, req, e["path"], fleetruns.fingerprint(req["raw"]),
                                     ran_by="rerun window %s" % wid)
        except (fleetlib.Refused, fleetlib.Failed) as problem:
            out.append((e["id"], "not run by rerun window %s: %s" % (wid, problem)))
            continue
        with locked(windows_path(config)) as record:
            for w in record["windows"]:
                if w["id"] == wid and w.get("closed") is None:
                    if code != 0:
                        w["closed"] = "exit %d" % code
                    elif w["used"] >= w["max"]:
                        w["closed"] = "count"
        out.append((e["id"], "ran by rerun window %s, exit %d" % (wid, code)))
    return out


# ================================================================ v18.4 (K1, A1-A3): standing approvals
"""Standing approvals. A template is a request with blanks: its fixed text, its folder, its user, and for each blank a
kind (choice, name or path) and the values it may take. The owner makes one from a candidate the factory's own history
supports (A1): `factory standing candidates` lists the shapes he approved himself that ran clean, and `factory standing
approve C-n` writes the template into <queue>/standing/<name>.json, where no agent writes (the write fence's run-request
lane takes only a new request at the queue's top) and every agent may read what it may file.

A request by template names it (`template:`) and gives each blank (`value.<blank>:`), and carries no block, folder, user,
changes or undo: the kit builds the block, each value checked against its kind and quoted. It runs at the watcher's pass,
in the queue's order, after: honoured, through fleetruns.execute; the result letter says it ran by standing approval.
The first non-zero exit suspends the template; runs.standing = false turns every one off; each has a daily cap (its own,
runs.standing_per_day when approved without one, or none), and Health says when one runs past runs.standing_watch.

What no hook can see: that a block the owner calls read-only writes nothing. He reads the block when he approves it.
"""

TEMPLATE_DIR = "standing"
STANDING_RUNS = os.path.join("watch", "standing-runs.jsonl")
VALUE_RE = re.compile(r"[A-Za-z0-9._/+:@=,-]+")
NAME_VALUE_RE = re.compile(r"[A-Za-z0-9_+][A-Za-z0-9._+:@=-]*")
TEMPLATE_NAME_RE = re.compile(r"[a-z][a-z0-9-]{0,39}")
BLANK_RE = re.compile(r"\{\{(b[0-9]+)\}\}")
KINDS_OF_BLANK = ("choice", "name", "path")
OPERATORS = frozenset(("|", "||", "&&", ";", "&", ">", ">>", "<", "2>", "2>&1", "&>", "|&"))
INLINE_CODE = {"sh": ("-c",), "bash": ("-c",), "dash": ("-c",), "zsh": ("-c",), "ksh": ("-c",), "python": ("-c",),
               "python3": ("-c",), "perl": ("-e", "-E"), "ruby": ("-e",), "node": ("-e", "--eval"),
               "psql": ("-c", "--command"), "mysql": ("-e", "--execute"), "sqlite3": (), "duckdb": ("-c",)}
QUERY_PROGRAMS = ("sqlite3",)                 # every argument after the database is a query


class Refused(Exception):
    """A template or a value the owner's standing approval cannot cover, and why."""


def standing_dir(config):
    import fleetruns
    return os.path.join(fleetruns.queue(config), TEMPLATE_DIR)


def template(config, name):
    if not isinstance(name, str) or not TEMPLATE_NAME_RE.fullmatch(name):
        return None
    try:
        with open(os.path.join(standing_dir(config), name + ".json"), encoding="utf-8") as h:
            t = json.load(h)
        return t if isinstance(t, dict) and t.get("name") == name else None
    except (OSError, ValueError):
        return None


def templates(config):
    try:
        names = sorted(n[:-5] for n in os.listdir(standing_dir(config)) if n.endswith(".json"))
    except OSError:
        return []
    return [t for t in (template(config, n) for n in names) if t]


def save(config, t):
    d = standing_dir(config)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, ".%s.json.tmp" % t["name"])
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(t, h, indent=1, sort_keys=True)
        h.write("\n")
    os.replace(tmp, os.path.join(d, t["name"] + ".json"))


# ---------------------------------------------------------------- shapes (A1)
def tokens_of(block):
    """-> [[token, ...] per command line], or None when a line cannot be split as the shell would."""
    out = []
    for line in block.split("\n"):
        if not line.strip() or line.strip().startswith("#"):
            continue
        try:
            out.append(shlex.split(line, comments=False, posix=True))
        except ValueError:
            return None
    return out


def fixed(i, tok):
    return i == 0 or tok.startswith("-") or tok in OPERATORS


def shape_key(lines):
    return tuple(tuple(tok if fixed(i, tok) else None for i, tok in enumerate(line)) for line in lines)


def inline_slot(line, i):
    """True when the token at i is code another program reads: a `sh -c` string, a query."""
    prog = os.path.basename(line[0]) if line else ""
    flags = INLINE_CODE.get(prog)
    if flags is None:
        return False
    if prog in QUERY_PROGRAMS and i >= 2:
        return True
    return i > 0 and line[i - 1] in flags


def build_block(lines, blanks_at):
    """Join tokens back into a block, a blank's slot written {{bN}}, a fixed word quoted when the shell needs it."""
    out = []
    for li, line in enumerate(lines):
        words = []
        for i, tok in enumerate(line):
            if (li, i) in blanks_at:
                words.append("{{%s}}" % blanks_at[(li, i)])
            else:
                words.append(tok if tok in OPERATORS else shlex.quote(tok))
        out.append(" ".join(words))
    return "\n".join(out)


def verdict_of(path):
    got = {}
    try:
        with open(path, encoding="utf-8") as h:
            for line in h:
                m = re.match(r"\*\*(Verdict|By):\*\*\s*(.*)$", line.strip())
                if m:
                    got[m.group(1).lower()] = m.group(2).strip()
    except OSError:
        pass
    return got


def history(config):
    """The handled requests the owner decided himself: [{req, verdict, by, kind: clean|failed|denied}]. A run by a
    standing approval or a rerun window is never evidence (A1.1); one as another user or with sudo is not either."""
    import fleetruns
    owner = getpass.getuser()
    hdir = os.path.join(fleetruns.queue(config), config.layout["handled"])
    try:
        names = sorted(n for n in os.listdir(hdir) if n.endswith(".md") and not n.endswith(".verdict.md"))
    except OSError:
        return []
    out = []
    for name in names:
        v = verdict_of(os.path.join(hdir, name[:-3] + ".verdict.md"))
        verdict, by = v.get("verdict", ""), v.get("by", "")
        if by != config.owner_mailbox:
            continue
        try:
            with open(os.path.join(hdir, name), "rb") as h:
                raw = h.read(fleetruns.MAX_REQUEST + 1)
            req = fleetruns.parse_bytes(config, name, raw)
        except (OSError, fleetruns.Invalid):
            continue
        if "template" in req["fields"]:
            continue
        own = req["fields"]["user"] == owner and not fleetruns.SUDO_RE.search(req["block"])
        kind = kind_of(verdict)
        if kind is None or (kind != "denied" and not own):
            continue
        out.append({"req": req, "verdict": verdict, "kind": kind})
    return out


def kind_of(verdict):
    """The owner's verdict, as A1 counts it: clean, failed or denied (the numbers' own reading, bin/runstats.py)."""
    import runstats
    return runstats.kind_of(verdict)


def candidates(config):
    """A1: the shapes the owner's own approvals support. -> [{id, block, cwd, user, blanks: {b: [values]}, clean, failed,
    denied, first, last, agents, marked, cannot}] in the order offered (a shape that failed more than it ran clean last)."""
    groups = {}
    order = []
    for h in history(config):
        f = h["req"]["fields"]
        lines = tokens_of(h["req"]["block"])
        if lines is None:
            continue
        key = (f["cwd"], f["user"], shape_key(lines))
        if key not in groups:
            groups[key] = {"runs": [], "clean": 0, "failed": 0, "denied": 0}
            order.append(key)
        g = groups[key]
        g[h["kind"]] += 1
        g["runs"].append((h, lines))
    out = []
    for key in order:
        g = groups[key]
        clean = [(h, lines) for h, lines in g["runs"] if h["kind"] == "clean"]
        if g["denied"] or len(clean) < config.runs["suggest_min"]:
            continue
        lines0 = clean[0][1]
        blanks_at, blanks, cannot = {}, {}, None
        for li, line in enumerate(lines0):
            for i, tok in enumerate(line):
                if fixed(i, tok):
                    continue
                seen = sorted({c[1][li][i] for c in clean})
                if len(seen) == 1:
                    continue
                b = "b%d" % (len(blanks) + 1)
                blanks_at[(li, i)], blanks[b] = b, seen
                if inline_slot(line, i):
                    cannot = "a blank inside code another program reads (%s %s)" % (line[0], line[i - 1] if i else "")
                elif any(not VALUE_RE.fullmatch(s) or shlex.quote(s) != s for s in seen):
                    cannot = "a blank whose values need quoting (inside quoted text)"
        dates = sorted(h["req"]["named"]["date"] for h, _ in g["runs"])
        last_req = clean[-1][0]["req"]["fields"]
        out.append({"block": build_block(lines0, blanks_at), "cwd": key[0], "user": key[1], "blanks": blanks,
                    "clean": g["clean"], "failed": g["failed"], "denied": g["denied"], "first": dates[0],
                    "last": dates[-1], "agents": sorted({h["req"]["fields"]["from"] for h, _ in clean}),
                    "marked": g["failed"] > g["clean"], "cannot": cannot,
                    "changes": last_req.get("changes", ""), "undo": last_req.get("undo", "")})
    out.sort(key=lambda c: c["marked"])          # stable: the history's order otherwise
    for n, c in enumerate(out, 1):
        c["id"] = "C-%d" % n
    return out


# ---------------------------------------------------------------- the boundary (A3)
def bad_name(value):
    """-> why value is no `name` (a unit, a package, a tag), or None."""
    if "/" in value:
        return "a name has no /"
    if ".." in value:
        return "a name has no .."
    if value.startswith("-"):
        return "a name never starts with -"
    if not NAME_VALUE_RE.fullmatch(value):
        return "a name is letters, digits and . _ + : @ = -"
    return None


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


def reader_for(config, agent, cwd):
    """The read hook's own Reader for agent, loaded from beside the factory_config module the config came from (the
    kit that config belongs to), else this kit's."""
    import importlib.util
    import sys
    made_by = getattr(sys.modules.get(type(config).__module__), "__file__", None)
    hooks = os.path.dirname(os.path.abspath(made_by)) if made_by else os.path.join(KIT, "hooks")
    path = os.path.join(hooks, "read_fence", "hook.py")
    if not os.path.isfile(path):
        path = os.path.join(KIT, "hooks", "read_fence", "hook.py")
    spec = importlib.util.spec_from_file_location("read_fence_hook_for_standing", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    home = os.environ.get("HOME") or os.path.expanduser("~")
    return mod, mod.Reader(config, agent, cwd, home, os.path.realpath(config.fence["system_temp"]))


def boundary(config, agent, real, cwd, literal=None):
    """A3: why agent may not be shown real (and literal, as written), or None. For every requester: no session
    transcript, no never-served name, no owner file, no other agent's handoff note or mailbox; then the read hook's own
    decision for that agent (its overlays, the vault's code-blindness, the millwright's limits). Fails closed."""
    import never_served
    literal = literal or real
    home = os.environ.get("HOME") or os.path.expanduser("~")
    transcripts = os.path.realpath(os.path.join(home, ".claude", "projects"))
    for p in (literal, real):
        if under(p, transcripts):
            return "%s is a session transcript" % p
        parts = p.split(os.sep)
        if any(part in never_served.NEVER_DIRS for part in parts) or never_served.secret_name(os.path.basename(p)):
            return "%s is never served (a secret, a key, a .git, .claude or handoff folder)" % p
    corr = os.path.realpath(config.correspondence)
    own = os.path.join(corr, config.mailbox(agent)) if agent in config.agents else None
    for p in (literal, real):
        if under(p, corr) and not (own and under(p, own)):
            return "%s is in another agent's mailbox or the mail folder" % p
    try:
        mod, reader = reader_for(config, agent, cwd)
    except Exception as problem:            # the hook cannot judge: refused
        return "the read hook cannot judge it (%s: %s)" % (type(problem).__name__, problem)
    try:
        reader.judge_path(literal, real, True)
    except mod.Refusal as r:
        return "%s: %s" % (r.rule, r.why)
    except Exception as problem:
        return "the read hook cannot judge it (%s: %s)" % (type(problem).__name__, problem)
    return None


def requesters(config, t):
    """The stems a template serves: those it names, and every agent of a type it names."""
    named = set(t.get("agents") or [])
    return sorted(s for s, a in config.agents.items() if s in named or a["type"] in named)


def judge_value(config, t, blank, value, agent):
    """-> why value may not fill blank for agent, or None; and the value as it goes into the block."""
    b = t["blanks"][blank]
    if not VALUE_RE.fullmatch(value):
        return "%s: %r holds a character outside letters, digits and . _ / + : @ = , -" % (blank, value), None
    if b["kind"] == "name":
        why = bad_name(value)
        if why:
            return "%s: %s (%s)" % (blank, why, value), None
    if b["kind"] in ("choice", "name"):
        if value not in b["values"]:
            return "%s: %s is not one of its values (%s)" % (blank, value, ", ".join(b["values"])), None
        return None, shlex.quote(value)
    if value.startswith("-"):                 # the review of #37, item 2: never read as an option
        return "%s: %s begins with -, and would be read as an option, not a path" % (blank, value), None
    literal = os.path.normpath(os.path.join(t["cwd"], value))
    real = os.path.realpath(literal)
    roots = [os.path.realpath(r) for r in b.get("roots") or []]
    if not any(under(real, r) for r in roots) or not any(under(literal, os.path.normpath(r)) or under(literal, r)
                                                         for r in (b.get("roots") or []) + roots):
        return "%s: %s is outside the template's roots (%s)" % (blank, value, ", ".join(b.get("roots") or [])), None
    why = boundary(config, agent, real, t["cwd"], literal)
    if why:
        return "%s: %s" % (blank, why), None
    return None, shlex.quote(value)


# the review of #37, item 1: what a request by template may carry; what names the work, the template, and the four
# fields that only order, replace, address or name the result
TEMPLATE_FIELDS = ("task", "wo", "from", "purpose", "batch", "template", "after", "refiles", "notify", "output")


def fill(config, fields, body):
    """A request by template, as fleetruns.parse_bytes reads it: the template's folder, user, changes and undo into
    fields, and -> the block it builds. Raises fleetruns.Invalid with the fix."""
    import fleetruns
    name = fields["template"]
    t = template(config, name)
    if t is None:
        raise fleetruns.Invalid("template: %s is not a standing approval" % name,
                                "Name one in %s, or file the request the ordinary way, with its block." % standing_dir(config))
    for key in ("cwd", "user", "changes", "undo"):
        if key in fields:
            raise fleetruns.Invalid("%s: a request by template takes its folder, user, changes and undo from the "
                                    "template" % key, "Remove %s:; template %s sets it." % (key, name))
    other = sorted(k for k in fields if k not in TEMPLATE_FIELDS and not k.startswith("value."))
    if other:                                 # the review of #37, item 1: a fixed set of fields, any other refused
        raise fleetruns.Invalid("%s: a request by template takes %s and its value.<blank>: lines, nothing else"
                                % (", ".join(other), ", ".join(TEMPLATE_FIELDS)),
                                "Remove %s:; or file it the ordinary way, with its block, for the owner." % ":, ".join(other))
    if any(l.strip() for l in body):
        raise fleetruns.Invalid("a request by template carries no block: the kit builds it",
                                "Remove the block; give each blank as value.<blank>:.")
    sender = fields.get("from")
    if sender not in requesters(config, t):
        raise fleetruns.Invalid("template %s serves %s, not %s" % (name, ", ".join(t.get("agents") or []), sender),
                                "File it the ordinary way, with its block, for the owner to read.")
    values = {k[len("value."):]: v for k, v in fields.items() if k.startswith("value.")}
    if set(values) != set(t["blanks"]):
        raise fleetruns.Invalid("template %s has the blanks %s; the request gives %s" % (
            name, ", ".join(sorted(t["blanks"])) or "none", ", ".join(sorted(values)) or "none"),
            "Give exactly value.%s:." % ":, value.".join(sorted(t["blanks"])) if t["blanks"] else "Give no value.")
    put = {}
    for blank, value in sorted(values.items()):
        why, quoted = judge_value(config, t, blank, value, sender)
        if why:
            allowed = t["blanks"][blank]
            raise fleetruns.Invalid(why, ("Use one of: %s; or file it the ordinary way, with its block, for the owner."
                                          % ", ".join(allowed["values"])) if allowed["kind"] != "path" else
                                    "Give a path inside %s that your own hooks let you read; or file it the ordinary "
                                    "way, with its block, for the owner." % ", ".join(allowed.get("roots") or []))
        put[blank] = quoted
    fields.update(cwd=t["cwd"], user=t["user"], changes=t.get("changes") or "as the template", undo=t.get("undo") or "none")
    return BLANK_RE.sub(lambda m: put[m.group(1)], t["block"])


# ---------------------------------------------------------------- approval (K1, A2, A3)
def approve(config, cid, name=None, cap="default", kinds=None, roots=None, agents=None, now=None):
    found = [c for c in candidates(config) if c["id"] == cid]
    if not found:
        raise Refused("%s is not a candidate now: factory standing candidates lists them" % cid)
    return approve_shape(config, found[0], name=name, cap=cap, kinds=kinds, roots=roots, agents=agents, now=now)


def approve_shape(config, shape, name=None, cap="default", kinds=None, roots=None, agents=None, now=None):
    """Write the template the owner approves. Refused: another user, sudo, a blank the kit cannot place, a name blank
    with a value no name may hold, a path blank with no roots, fixed text that names a place a requester may not read."""
    import fleetruns
    owner = getpass.getuser()
    if shape["user"] != owner:
        raise Refused("it runs as %s: only the owner's own user (%s) runs by standing approval" % (shape["user"], owner))
    if fleetruns.SUDO_RE.search(shape["block"]):
        raise Refused("its block calls sudo: never by standing approval")
    if shape.get("cannot"):
        raise Refused("cannot place %s: not for standing use" % shape["cannot"])
    lines = tokens_of(BLANK_RE.sub("BLANK", shape["block"]))
    if lines is None:
        raise Refused("cannot place its blanks: the block does not split as the shell would")
    name = name or "%s-%d" % (re.sub(r"[^a-z0-9]+", "-", os.path.basename(lines[0][0]).lower()).strip("-") or "run",
                              len(templates(config)) + 1)
    if not TEMPLATE_NAME_RE.fullmatch(name):
        raise Refused("%s: a template's name is lower-case letters, digits and -, 40 at most" % name)
    if template(config, name):
        raise Refused("%s is a standing approval already" % name)
    kinds, roots = dict(kinds or {}), dict(roots or {})
    blanks = {}
    for b, values in shape["blanks"].items():
        kind = kinds.get(b, "choice")
        if kind not in KINDS_OF_BLANK:
            raise Refused("%s: a blank is a %s; there is no free-text blank" % (b, ", ".join(KINDS_OF_BLANK)))
        if kind == "name":
            bad = [v for v in values if bad_name(v)]
            if bad:
                raise Refused("%s: %s cannot be a name (%s)" % (b, bad[0], bad_name(bad[0])))
        entry = {"kind": kind, "values": list(values)}
        if kind == "path":
            rs = roots.get(b) or []
            if not rs or not all(os.path.isabs(r) for r in rs):
                raise Refused("%s: a path blank lists the absolute folders it stays inside (--roots)" % b)
            entry["roots"] = list(rs)
        blanks[b] = entry
    serves = list(agents or shape.get("agents") or [])
    unknown = [a for a in serves if a not in config.agents and a not in {x["type"] for x in config.agents.values()}]
    if not serves or unknown:
        raise Refused("it serves agents by stem or type: %s is neither" % (", ".join(unknown) or "nobody"))
    t = {"name": name, "block": shape["block"], "cwd": shape["cwd"], "user": shape["user"], "blanks": blanks,
         "agents": serves, "changes": shape.get("changes", ""), "undo": shape.get("undo", ""),
         "cap": config.runs["standing_per_day"] if cap == "default" else cap, "approved": now or time.time(),
         "suspended": None, "evidence": {k: shape.get(k) for k in ("clean", "failed", "denied", "first", "last")}}
    for line in lines:                       # A3.5: the fixed text, judged as a value would be, for every requester
        for i, tok in enumerate(line):
            if tok == "BLANK" or fixed(i, tok) and not ("/" in tok and i):
                continue
            if "/" in tok or tok.startswith("~") or tok.startswith("."):
                literal = os.path.normpath(os.path.join(shape["cwd"], os.path.expanduser(tok)))
                for agent in requesters(config, t):
                    why = boundary(config, agent, os.path.realpath(literal), shape["cwd"], literal)
                    if why:
                        raise Refused("its fixed text names %s, which %s may not be shown: %s" % (tok, agent, why))
    save(config, t)
    return t


def add_value(config, name, blank, value):
    """A1.6: a list grows by approval."""
    t = template(config, name)
    if t is None or blank not in t["blanks"]:
        raise Refused("%s.%s is not a template's blank" % (name, blank))
    b = t["blanks"][blank]
    if not VALUE_RE.fullmatch(value) or shlex.quote(value) != value:
        raise Refused("%r cannot be placed in a blank" % value)
    if b["kind"] == "name" and bad_name(value):
        raise Refused(bad_name(value))
    if value not in b["values"]:
        b["values"].append(value)
        save(config, t)
    return t


def near_fit(config, req):
    """A1.6: (template, blank, value) when an ordinary request fits a template but for one value outside its list."""
    f = req["fields"]
    if "template" in f:
        return None
    got = tokens_of(req["block"])
    if got is None:
        return None
    for t in templates(config):
        if (t["cwd"], t["user"]) != (f["cwd"], f["user"]):
            continue
        mine = tokens_of(t["block"])
        if mine is None or len(mine) != len(got) or any(len(a) != len(b) for a, b in zip(mine, got)):
            continue
        outside, fits = [], True
        for a_line, b_line in zip(mine, got):
            for a, b in zip(a_line, b_line):
                m = BLANK_RE.fullmatch(a)
                if m:
                    blank = t["blanks"][m.group(1)]
                    if blank["kind"] != "path" and b not in blank["values"]:
                        outside.append((m.group(1), b))
                elif a != b:
                    fits = False
        if fits and len(outside) == 1:
            return t["name"], outside[0][0], outside[0][1]
    return None


def offer_value(config, req, ask):
    got = near_fit(config, req)
    if not got:
        return None
    name, blank, value = got
    if ask("Add %s to the values of standing approval %s (%s)?" % (value, name, blank)):
        try:
            add_value(config, name, blank, value)
            return "added %s to %s.%s" % (value, name, blank)
        except Refused as problem:
            return "not added: %s" % problem
    return None


def set_suspended(config, name, why):
    t = template(config, name)
    if t is None:
        raise Refused("%s is not a standing approval" % name)
    t["suspended"] = {"t": time.time(), "why": why} if why else None
    save(config, t)
    return t


def remove(config, name):
    if template(config, name) is None:
        raise Refused("%s is not a standing approval" % name)
    os.remove(os.path.join(standing_dir(config), name + ".json"))


# ---------------------------------------------------------------- runs (K1.5, K1.6, A2)
def ran_log(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], STANDING_RUNS))


def runs_of(config):
    out = []
    try:
        with open(ran_log(config), encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                    out.append(e)
    except OSError:
        pass
    return out


def day_of(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def runs_today(config, name, now):
    return sum(1 for e in runs_of(config) if e.get("template") == name and day_of(e["t"]) == day_of(now))


def note_run(config, name, rid, code, now):
    path = ran_log(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    entry = {"t": now, "template": name, "id": rid, "code": code}
    if code != 0:
        entry["suspended"] = True            # A4: the first non-zero exit suspends it; counted
    with open(path, "a", encoding="utf-8") as h:
        h.write(json.dumps(entry, sort_keys=True) + "\n")


def approved(config, req, now):
    """The template that lets a request by template run now, or None."""
    if not config.runs.get("standing", True):
        return None
    t = template(config, req["fields"]["template"])
    if t is None or t.get("suspended") or never(req):
        return None
    if t.get("cap") is not None and runs_today(config, t["name"], now) >= t["cap"]:
        return None
    return t


def runs_itself(config, path, now=None):
    """v2.0.0 (part 5, K2): whether a request in the queue runs with no word of the owner's: by a standing approval or an open rerun
    window, once the gate is open and what it runs after is over."""
    import fleetruns
    now = time.time() if now is None else now
    try:
        req = fleetruns.parse(config, path)
    except (fleetruns.Invalid, OSError):
        return False
    if fleetruns.held_for_good(config, req):
        return False
    if "template" in req["fields"]:
        return approved(config, req, now) is not None
    return not never(req, getpass.getuser()) and window_for(open_windows(config, now), req, now) is not None


def standing_run(config, e, req, now):
    """One request by template, run if its template allows it now. -> the outcome, or None when it waits."""
    import fleetlib
    import fleetruns
    t = approved(config, req, now)
    if t is None:
        return None
    try:
        code = fleetruns.execute(config, req, e["path"], fleetruns.fingerprint(req["raw"]),
                                 ran_by="standing approval %s" % t["name"])
    except (fleetlib.Refused, fleetlib.Failed) as problem:
        return "not run by standing approval %s: %s" % (t["name"], problem)
    note_run(config, t["name"], e["id"], code, now)
    if code != 0:                            # it fails closed: suspended until the owner looks
        set_suspended(config, t["name"], "%s exited %d" % (e["id"], code))
    return "ran by standing approval %s, exit %d" % (t["name"], code)


def health(config, now):
    return health_at(standing_dir(config), ran_log(config), config.runs["standing_watch"], now)


def health_at(where, ran, watch, now):
    """Health's lines, read from the templates' folder and the runs' log (the collector has no factory config): each
    template suspended, and each past runs.standing_watch runs today. Names and counts only; it stops nothing."""
    out = []
    try:
        names = sorted(n[:-5] for n in os.listdir(where) if n.endswith(".json"))
    except OSError:
        return out
    counts = {}
    try:
        with open(ran, encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)) and day_of(e["t"]) == day_of(now):
                    counts[e.get("template")] = counts.get(e.get("template"), 0) + 1
    except OSError:
        pass
    for name in names:
        try:
            with open(os.path.join(where, name + ".json"), encoding="utf-8") as h:
                t = json.load(h)
        except (OSError, ValueError):
            continue
        if not isinstance(t, dict):
            continue
        if t.get("suspended"):
            out.append("standing approval %s suspended: %s" % (name, (t["suspended"] or {}).get("why")))
        n = counts.get(name, 0)
        if n > watch:
            out.append("standing approval %s: %d runs today, past runs.standing_watch (%d)" % (name, n, watch))
    return out


def listing(config, now):
    return listing_at(standing_dir(config), ran_log(config), now)


def listing_at(where, ran, now):
    """The owner's list, read from the templates' folder and the runs' log: each template, how often it ran (today, in
    all), its last result, suspended or not, its cap. The console and the Board read the same."""
    runs = []
    try:
        with open(ran, encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                    runs.append(e)
    except OSError:
        pass
    found = []
    try:
        for n in sorted(os.listdir(where)):
            if n.endswith(".json"):
                with open(os.path.join(where, n), encoding="utf-8") as h:
                    t = json.load(h)
                if isinstance(t, dict) and t.get("name") == n[:-5]:
                    found.append(t)
    except (OSError, ValueError):
        pass
    out = []
    for t in found:
        mine = [e for e in runs if e.get("template") == t["name"]]
        last = mine[-1] if mine else None
        out.append({"name": t["name"], "block": t["block"], "agents": t.get("agents"), "cap": t.get("cap"),
                    "today": sum(1 for e in mine if day_of(e["t"]) == day_of(now)), "total": len(mine),
                    "last": ("exit %d" % last["code"]) if last else None,
                    "suspended": (t.get("suspended") or {}).get("why")})
    return out


# ---------------------------------------------------------------- `factory standing`
STANDING_USAGE = ("usage: factory standing candidates | approve <C-n> [--name N] [--cap N | --no-cap] "
                  "[--kind b1=path|name|choice] [--roots b1=/a,/b] [--agents trade,inspector] | list | "
                  "suspend <name> | resume <name> | remove <name> | add <name> <blank> <value>")


def lib():
    import fleetlib
    return fleetlib


def standing_body(argv, ctx):
    import fleetruns
    config = lib().config()
    now = time.time()
    if not argv:
        lib().refuse(STANDING_USAGE)
    verb, rest = argv[0], argv[1:]
    try:
        if verb == "candidates" and not rest:
            found = candidates(config)
            if not found:
                print("no candidate: no shape you approved ran clean %d times or more, as your own user, without sudo"
                      % config.runs["suggest_min"])
            for c in found:
                print(fleetruns.shown("%s  %s%s" % (c["id"], c["block"].replace("\n", " ; "),
                                                    "   MARKED: failed more than it ran clean" if c["marked"] else "")))
                print(fleetruns.shown("      in %s as %s; clean %d, failed %d, denied %d; %s to %s; filed by %s"
                                      % (c["cwd"], c["user"], c["clean"], c["failed"], c["denied"], c["first"], c["last"],
                                         ", ".join(c["agents"]))))
                for b, values in sorted(c["blanks"].items()):
                    print(fleetruns.shown("      %s: %s" % (b, ", ".join(values))))
                if c["cannot"]:
                    print(fleetruns.shown("      cannot be approved: %s" % c["cannot"]))
            print("Nothing is approved here: factory standing approve <C-n> approves one.")
            return
        if verb == "approve" and rest:
            cid, opts = rest[0], rest[1:]
            kw = {"kinds": {}, "roots": {}}
            i = 0
            while i < len(opts):
                o = opts[i]
                if o == "--no-cap":
                    kw["cap"] = None
                    i += 1
                    continue
                if i + 1 >= len(opts):
                    lib().refuse(STANDING_USAGE)
                v = opts[i + 1]
                if o == "--name":
                    kw["name"] = v
                elif o == "--cap" and v.isdigit():
                    kw["cap"] = int(v)
                elif o == "--kind" and "=" in v:
                    kw["kinds"][v.split("=", 1)[0]] = v.split("=", 1)[1]
                elif o == "--roots" and "=" in v:
                    kw["roots"][v.split("=", 1)[0]] = [r for r in v.split("=", 1)[1].split(",") if r]
                elif o == "--agents":
                    kw["agents"] = [a for a in v.split(",") if a]
                else:
                    lib().refuse(STANDING_USAGE)
                i += 2
            t = approve(config, cid, now=now, **kw)
            print(fleetruns.shown("approved %s: %s, for %s, cap %s a day" % (
                t["name"], t["block"].replace("\n", " ; "), ", ".join(t["agents"]),
                t["cap"] if t["cap"] is not None else "none")))
            for b, spec in sorted(t["blanks"].items()):      # the review of #37, item 4: what no check can see
                if spec.get("kind") == "path":
                    print("%s is a path: a folder given is judged as itself; what the command reads beneath it, a link "
                          "included, is not." % b)
            return
        if verb == "list" and not rest:
            rows = listing(config, now)
            if not rows:
                print("no standing approval")
            for r in rows:
                print(fleetruns.shown("%-24s today %d, in all %d, last %s, cap %s%s   %s" % (
                    r["name"], r["today"], r["total"], r["last"] or "never", r["cap"] if r["cap"] is not None else "none",
                    ", SUSPENDED: %s" % r["suspended"] if r["suspended"] else "", r["block"].replace("\n", " ; "))))
            if not config.runs.get("standing", True):
                print("runs.standing is false: none of them runs")
            return
        if verb in ("suspend", "resume") and len(rest) == 1:
            set_suspended(config, rest[0], "by the owner" if verb == "suspend" else None)
            print("%s %s" % (rest[0], "suspended" if verb == "suspend" else "resumed"))
            return
        if verb == "remove" and len(rest) == 1:
            remove(config, rest[0])
            print("%s removed" % rest[0])
            return
        if verb == "add" and len(rest) == 3:
            add_value(config, *rest)
            print("added %s to %s.%s" % (rest[2], rest[0], rest[1]))
            return
    except Refused as problem:
        lib().refuse(str(problem))
    lib().refuse(STANDING_USAGE)


def line_of(r):
    """"standing look · today 2 of 10 · in all 14 · last exit 0", and " · SUSPENDED: <why>" (the Board says the same)."""
    return "standing %s · today %d%s · in all %d · last %s%s" % (
        r["name"], r["today"], " of %d" % r["cap"] if r.get("cap") is not None else "", r["total"], r["last"] or "never",
        " · SUSPENDED: %s" % r["suspended"] if r.get("suspended") else "")


def lines(config, now):
    return [line_of(r) for r in listing(config, now)] + ([] if config.runs.get("standing", True) or not templates(config)
                                                         else ["runs.standing is false: no standing approval runs"])
