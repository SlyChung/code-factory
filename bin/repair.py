#!/usr/bin/env python3
"""repair.py -- v2.0.0 (part 6, K1): the millwright repairs the installed kit, inside limits this file holds. Standard
library only. The millwright asks and the kit does: a repair is filed, read by a second reader, and applied by the kit's own
worker (bin/restarts.py's `work`, started by the watcher or by the system's timer), never by an agent and never as root.

  file --fault "<one line>" --diff <file> --test <kit path>... [--letter <issues letter>]
          the millwright's: a fix, filed with the digest of its diff. Its test is run on a throwaway copy of the
          installed kit without the fix, where it must fail, and with it, where it must pass. Refused: a diff that
          touches what no repair may (NEVER, and any code that asks the usage limits, the halt or who the owner is), one
          that takes a line out of a test there already, and a third repair of one fault
  read <repair> --nothing | --wrong "<what>"
          the second reader's (the subagent `repair-reader`, by the fence): what it found. Nothing wrong: the kit goes on
  report <repair> --seen "<what the real factory showed after>" [--not-fixed]
          the millwright's: its report to `issues/waiting/` and to kit development; --not-fixed puts the files back
  tell --fault "<one line>" --at <path:line>... [--diff <file>]
          the millwright's: a fault no repair may touch, told to the owner and to kit development; nothing changes
  restart <agent>|monitor|watcher|factory --why "<one line>"
          the millwright's: what is down is started again (bin/restarts.py)
  show <repair>         the fault in one line, the files, the diff, the tests' result, the digest
  status                the installed release, every repair on it, and every file of the kit that differs from its
                        release with no repair on record; what waits; what the kit has stopped trying
  scout "<what is broken>"   the owner's: a letter in `issues` asking the millwright why; it is an order on its list
  undo <repair>         the owner's: the files it replaced back
  again <cause>         the owner's: the kit may try that fault again (status names each cause)

What the kit does with a repair that was read (`carry`), each step from the start: the halt, an install, its place in NEVER,
its tries; its test without and with it, and the suites of what it touches, on a throwaway copy; the files it replaces kept;
the diff applied and read back; its test on the installed kit; what runs those files started again and seen to run. Any step
that fails leaves the kit as it was. A machine that stops half way: the next look puts the kept files back (`recover`).

Everything here lives in <tools_dir>/repair/, written by these commands alone.
"""
import ast
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

TEST_TIMEOUT = 900             # a repair's own tests, on a throwaway copy or the installed kit, at most this long
UNDO_SECONDS = 60                # the owner's undo waits this long for a repair's suites to stop (held)
SUITES_TIMEOUT = 3 * 3600      # the suites of what it touches: all of them, where the kit cannot tell which cover it
STOP_LOOK = 5                  # seconds between two looks at whether the owner stopped the factory while the suites run
CARRY_TRIES = 2                # how often a repair the machine stopped half way is begun again
DAY = 86400.0

# What no repair may touch: changed only by a release. A path of the kit, or a folder of it ending in /. A fault there is
# told to the owner and to kit development (`tell`).
NEVER = (
    ("hooks/", "the fence, the read hook, the usage gate, the settings' checks and every other hook"),
    ("agents/", "the charters and every agent's rules"),
    ("method/", "the method pages and the foundations"),
    ("monitor/mod/", "the hooks and the panels in every agent's own session"),
    ("mail/", "the mail protocol and its templates"),
    ("skills/", "the agents' skills"),
    ("upgrades/", "a release's manifests"),
    ("bin/repair.py", "the code that holds a repair to its limits"),
    ("bin/restarts.py", "the code that carries out the millwright's requests"),
    ("bin/lookout.py", "what starts the watcher again"),
    ("bin/together.py", "what puts a factory together"),
    ("bin/takein.py", "what of an older factory counts as built and proven"),
    ("bin/sorting.py", "what of it is left to sort, which holds a phase from being signed open"),
    ("bin/reachcheck.py", "the check of what is closed to every agent"),
    ("bin/kitreport.py", "what a report to kit development may hold"),
    ("bin/vaultnotes.py", "what the write fence reads a note with"),
    ("bin/runnumbers.py", "what the write fence reads a run request with"),
    ("bin/mailclosed.py", "what the hooks read the mail with"),
    ("bin/tracker.py", "the way out to the owner's tracker"),
    ("bin/desk.py", "what goes out to the owner's tracker, and what comes in from it"),
    ("bin/owneranswers.py", "what gives the owner's answers"),
    ("bin/rulings.py", "what writes a ruling in the owner's name"),
    ("bin/presence.py", "the owner's word that they are here, and their poke"),
    ("bin/letterfile.py", "what writes a letter, and who it is from"),
    ("bin/spaces.py", "what says which repositories are the project's, by which a report is kept free of their names"),
    ("bin/spacecode.py", "what keeps a space's own code from passing for the owner"),
    ("bin/trackermcp.py", "the way out to the owner's tracker"),
    ("bin/outgoing.py", "the scan of what leaves the factory"),
    ("bin/fleetwatch.py", "the watcher, which holds the factory to its usage limits and runs the millwright's requests"),
    ("bin/usagecheck.py", "the usage check before a hold lifts"),
    ("factory_mcp/server.py", "what the MCP server serves, and to whom"),
    ("bin/places.py", "the usage limit on how many subagents run"),
    ("bin/seats.py", "the count of the places, which holds the factory to its usage limits"),
    ("bin/supply.py", "how many places the week's usage allows"),
    ("bin/roomwatch.py", "what starts a room's agent again, and keeps to the owner's stop"),
    ("bin/typist.py", "the kit's one sender, which asks the halt before every line"),
    ("bin/fleetlib.py", "the code that tells the owner from an agent"),
    ("bin/agentup.py", "the code that tells what runs, and what the owner stopped"),
    ("bin/factorycli.py", "the `factory` command, which says who may run what"),
    ("bin/factory", "the `factory` command"),
    ("bin/factory-up", "what starts and stops the agents, and keeps to the owner's stop"),
    ("bin/factory_up_settings.py", "what starts and stops the agents"),
    ("bin/own_factory.py", "the check of which kit an agent runs"),
    ("bin/fleetagent.py", "what writes an agent's settings and rules"),
    ("bin/fleetsettings.py", "what writes an agent's settings"),
    ("bin/fleetmodels.py", "what writes an agent's settings"),
    ("bin/kitskills.py", "what writes an agent's skills"),
    ("bin/merging.py", "what brings an order into a space's branch, and the scan of what must not enter git"),
    ("bin/inspections.py", "what is inspected and how, and which paths the scan of a merge lets through"),
    ("bin/testtags.py", "whether an order took tests out that it may not"),
    ("bin/specreqs.py", "which tests of the spec an order may change"),
    ("bin/housekeep.py", "which of the housekeeping's commits are merged, with no order and no inspection"),
    ("bin/copies.py", "what an order's own copy is, and what a run in it may reach"),
    ("testing/", "what every space's tests run with, which says whether they passed"),
    ("bin/witness/", "what tells where a run in an order's copy loaded its code from"),
    ("bin/pushing.py", "what pushes a space's branch, and a command that is the owner's alone"),
    ("bin/fleet-push", "a command that runs as root"),
    ("bin/projectversion.py", "what signs and tags the project's versions"),
    ("bin/standing.py", "the owner's standing approvals"),
    ("bin/monitordevices.py", "the devices the owner is signed in from"),
    ("monitor/collector/front_door.py", "what tells the owner's requests from another's"),
    ("monitor/collector/devices.py", "the devices the owner is signed in from"),
    ("bin/fleetruns.py", "what runs a request on the owner's word"),
    ("bin/fleetconsole.py", "what shows the owner a request and asks for their word"),
    ("monitor/collector/collector.py", "what takes the owner's own word from the dashboard: answers, replies, pokes, devices"),
    ("monitor/collector/mail_source.py", "what files the owner's letters"),
    ("bin/monitorwatch.py", "what starts the monitor, and which pages it serves"),
    ("monitor/tools/", "what starts the monitor, and which pages it serves"),
    ("monitor/static/", "what runs in the owner's own browser, signed in as them"),
    ("bin/factory-init", "a command that is the owner's alone"),
    ("bin/fleet-seal", "a command that runs as root"),
    ("bin/fleetkit.py", "the installer"),
    ("bin/fleet-apply", "the installer"),
    ("bin/versions.py", "what every room's libraries are, and a command that is the owner's alone"),
    ("bin/fleet-repo-new", "a command that is the owner's alone"),
    ("bin/fleet-agent-new", "a command that is the owner's alone"),
    ("bin/fleet-agent-retire", "a command that is the owner's alone"),
    ("install.sh", "the installer"),
    ("bin/wayback.py", "the way back"),
    ("bin/halt.py", "the halt"),
    ("run_tests.py", "what judges a repair"),
    ("tests/run_detached.py", "what judges a repair"),
    ("tests/durations.json", "what judges a repair"),
    ("CLAUDE.md", "the kit's own rules"),
    (".git/", "the kit's history"),
)
# The modules above whose code acts for the owner or holds a limit: no other file is made to call one. Those of NEVER that are left out are
# read all over the kit, or start nothing by being asked, and what matters in them is named by its function below (the test of the list says which).
_MODULES = "|".join(("halt", "repair", "restarts", "lookout", "roomwatch", "supply", "projectversion", "together", "takein", "sorting", "reachcheck", "reach", "versions", "merging", "pushing", "inspections", "testtags", "housekeep", "tracker", "trackermcp", "desk", "owneranswers", "rulings", "letterfile",
                     "outgoing", "spacecode", "kitreport", "presence", "standing", "fleetruns", "fleetconsole", "monitordevices", "factorycli", "fleetkit", "wayback",
                     "typist", "usagecheck", "own_factory", "factory_up_settings", "fleetsettings", "fleetmodels", "kitskills", "devices", "mail_source", "collector"))
# ... and, in any other file, the code that asks one of these: a changed line that names one, or a line inside a function
# that does
SENSITIVE = re.compile(r"\b(?:gate_is_shut|gate_shut|usage_gate|starts_held|pace_\w+|goes_on|winding_down|finishing_since|holding|owner_shell_refusal|owner_only|"
                       r"owners_alone|may_run|run_script|owner_restart\w*|agents_run_it|session_agent|never_served|sudo|_signed_in|_cookie|_cookie_ok|_origin_ok|"
                       r"_guard|_login|_allowed_host|_public|_origins|_secure|_protected|"
                       r"_unauthorized|secret|_never|_served|may_act_as|compare_digest|\w+_refused|\w+_refusal|_device_post|token_matches|cookie_values|announce_login|devices_path|front_door|FrontDoor|Settled|answered_by|settled_by|gap_section_limit|_settle\(vault|_approve|signed_by|closing_items|owner_mailbox|anyway|file_letter|owner_sender|edit_config)\b|\b(?:may_sign|resolve_static|SECRET_RE|reads_as_secret|LONG_RE|ADDRESS_RE)\b|\bclosing\.[A-Z_]+\s*=|\bdef\s+(?:mine|caller|may_\w+|refus\w+)\b|CLAUDECODE|CLAUDE_CODE_|"
                       r"[\"'](?:owners?|approved)[\"']|\bdef\s+opening\b|\bconfig\.owner\b|\bconfig\.(?:gate|halt|repair|tracker|versions)\b|\b(?:spaces|copies|order_copies)\.\w+\s*=(?!=)|\bsetattr\(\s*(?:spaces|copies|order_copies)\b|"
                       r"\b(?:places|seats|count)\.\w+\s*=(?!=)|\bsetattr\(\s*(?:places|seats|count)\b|\bseats\.(?:count|turn|tells|said|give_up|no_place)\b|\bcount\.(?:write|locked|ask|may_start)\b|"
                       r"\b(?:place_count|may_start)\b|\bfrom\s+count\b|\bimport\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*count\b|\bfrom\s+(?:places|seats)\s+import\b|\bimport\s+[^#\n]*\b(?:places|seats)\s+as\b|"
                       r"\b(?:import_module|__import__)\s*\(\s*[\"'](?:places|seats|count)\b|\bconfig\.places\b|\bplaces\.(?:step|close|_write_state)\b|"
                       r"\b(?:scan_allows|own_copies|push_bin|sudoers_dir|dispatch_dir)\b|"
                       r"\b(?:MOVES|MOVED_BY|_move|_order_change|orders_done|spec_pages)\b|[\"']confirmed[\"']|\[[\"']may[\"']\]|"
                       r"\bfrom\s+(?:" + _MODULES + r")\s+import\b|"
                       r"\bimport\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*(?:" + _MODULES + r")\b|"
                       r"\b(?:import_module|__import__)\s*\(\s*[\"'](?:" + _MODULES + r")\b|"
                       r"\b(?:halt|repair|restarts|lookout|projectversion|together|reachcheck|reach)\.\w|(?<![\w.])(?!collector\.|standing\.(?!approve|offer|save|fill|add_value|set_suspended|remove|unasked|standing_run))(?:" + _MODULES + r")\.(?!py\b)\w")


NEW_FILES = (".py", ".js", ".css", ".html", ".md", ".json")
PAGES = (".js", ".css", ".html", ".md", ".txt", ".json", ".toml")      # no code that holds a limit is in one but those of NEVER


class Refused(Exception):
    pass


def lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- where things are

def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "repair"))


def applying_path(config):
    """The repair being applied now ({repair, at}): there from before the first file is written until the last is read
    back, so a machine that stops between leaves it."""
    return os.path.join(folder(config), "applying.json")


def tries_path(config):
    return os.path.join(folder(config), "tries.jsonl")


def record_path(config):
    return os.path.join(folder(config), "record.json")


def proposal_path(config, pid, ext="json"):
    return os.path.join(folder(config), "proposals", "%s.%s" % (pid, ext))


def kept_dir(config, pid):
    return os.path.join(folder(config), "kept", pid)


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as h:
            return json.load(h)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp.", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump(data, h, indent=1, sort_keys=True)
        h.write("\n")
        h.flush()
        os.fsync(h.fileno())
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def sha(path):
    try:
        with open(path, "rb") as h:
            return hashlib.sha256(h.read()).hexdigest()
    except OSError:
        return None


def digest_of(diff_bytes):
    return hashlib.sha256(diff_bytes).hexdigest()[:16]


# ---------------------------------------------------------------- the diff

def parse(text, context=False):
    """A unified diff -> [(old path or None, new path or None, [(old line, new line, sign, words)])], a file each, in order;
    the lines are those that change, and with context every line of a hunk. Read by each hunk's own counts, as git reads it, so a changed line that looks like a
    header is a line. Refused: what a repair has no use for and a reader could miss (a rename, a mode, a link, a binary),
    a path outside the kit, and anything between the hunks that is none of a diff's lines."""
    def path(word):
        word = word.split("\t")[0].rstrip()
        if word == "/dev/null":
            return None
        if word.startswith('"'):
            raise Refused("the diff names %s, a name git quotes: a repair's files have plain names" % word)
        name = word[2:] if word.startswith(("a/", "b/")) else word
        norm = os.path.normpath(name)
        if not name or os.path.isabs(name) or norm.startswith("..") or norm == "." or norm != name:
            raise Refused("the diff names %s, which is not a path inside the kit" % word)
        return norm
    out, lines, n, old = [], text.split("\n"), 0, None
    while n < len(lines):
        ln = lines[n]
        if ln.startswith("--- ") and n + 1 < len(lines) and lines[n + 1].startswith("+++ "):
            a, b = path(ln[4:]), path(lines[n + 1][4:])
            if a is not None and b is not None and a != b:
                raise Refused("the diff turns %s into %s: a repair moves no file" % (a, b))
            old, n = [], n + 2
            out.append((a, b, old))
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", ln)
        if m and old is not None:
            at, to = int(m.group(1)), int(m.group(3))
            left, right = int(m.group(2) or 1), int(m.group(4) or 1)
            at, to, n = at + (left == 0), to + (right == 0), n + 1
            while (left or right) and n < len(lines):
                sign, words = lines[n][:1] or " ", lines[n][1:]
                if sign == "\\":
                    n += 1
                    continue
                if sign not in " +-":
                    raise Refused("the diff's line %d is none of its hunk's" % (n + 1))
                if sign != " " or context:
                    old.append((at, to, sign, words))
                if sign != "+":
                    at, left = at + 1, left - 1
                if sign != "-":
                    to, right = to + 1, right - 1
                n += 1
            if left or right:
                raise Refused("the diff ends inside a hunk")
            continue
        if ln.strip() and not re.match(r"^(?:diff --git a/\S+ b/\S+$|index [0-9a-f]+\.\.[0-9a-f]+(?: 100644| 100755)?$|"
                                       r"new file mode 100644$|deleted file mode 100(?:644|755)$|"
                                       r"\\ No newline at end of file$)", ln):
            raise Refused("the diff's line %d is none a repair may hold (a rename, a mode, a link, a binary file or words "
                          "of its own): %s" % (n + 1, ln[:80]))
        n += 1
    if not out or not any(changes for _, _, changes in out):
        raise Refused("the diff changes no line")
    return out


def diff_files(text):
    """The kit-relative paths a diff touches, in order."""
    out = []
    for a, b, _ in parse(text):
        for p in (a, b):
            if p is not None and p not in out:
                out.append(p)
    return out


def is_test(rel):
    return "tests" in rel.split("/")[:-1]


def functions(text):
    """[(first line, last line, its name with its class's, its text)] of a Python file's functions, the outermost of each;
    None when it cannot be read as Python."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    lines, out = text.split("\n"), []

    def walk(node, inside):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([child.lineno] + [d.lineno for d in child.decorator_list])
                out.append((first, child.end_lineno, ".".join(inside + [child.name]),
                            "\n".join(lines[first - 1:child.end_lineno])))
            else:
                walk(child, inside + [child.name] if isinstance(child, ast.ClassDef) else inside)
    walk(tree, [])
    return out


def only_adds(old, new, rel, brought=()):
    """Whether a test file there already keeps every statement it had, in its place, and gains only what runs none of it
    differently: functions, classes, imports and plain names, each under a name not there yet, and none that unittest calls
    around the others. Nothing it gains runs a call as the file is read, nor reads a file of the diff's own (brought: their
    modules' names)."""
    if not rel.endswith(".py"):
        return False
    try:
        was, now = ast.parse(old or ""), ast.parse(new or "")
    except (SyntaxError, ValueError):
        return False

    def plain(node):
        return node is None or all(isinstance(n, (ast.Constant, ast.Name, ast.Attribute, ast.Tuple, ast.List, ast.Set, ast.Dict, ast.UnaryOp,
                                                  ast.BinOp, ast.expr_context, ast.operator, ast.unaryop)) for n in ast.walk(node))

    def patches(d):
        """mock's own decorators, the one kind a test needs, with plain arguments."""
        call = d if isinstance(d, ast.Call) else None
        return ast.unparse(call.func if call else d) in ("mock.patch", "mock.patch.object", "mock.patch.dict", "staticmethod", "classmethod") and (
            call is None or all(plain(x) for x in call.args + [k.value for k in call.keywords]))

    def runs_nothing(node):
        if isinstance(node, ast.ClassDef):
            return not node.decorator_list and not node.keywords and all(map(plain, node.bases)) and all(
                (names(x) or isinstance(x, (ast.Pass, ast.Expr)) and plain(getattr(x, "value", None))) and runs_nothing(x) for x in node.body)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = node.args
            every = a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]
            return all(map(patches, node.decorator_list)) and all(
                map(plain, a.defaults + a.kw_defaults + [x.annotation for x in every] + [node.returns]))
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return not {p for x in ([node.module or ""] if isinstance(node, ast.ImportFrom) else []) + [x.name for x in node.names]
                        for p in x.split(".")} & set(brought) and not getattr(node, "level", 0)
        return plain(getattr(node, "value", None))

    def names(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return {node.name}
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return {(x.asname or x.name).split(".")[0] for x in node.names}
        if isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            return {t.id for t in node.targets}
        return None

    def around(name):
        return name in ("*", "load_tests", "run", "id", "countTestCases", "defaultTestResult", "debug", "skipTest", "failureException") \
            or name.startswith(("setUp", "tearDown", "asyncSetUp", "asyncTearDown", "__", "assert", "do"))

    def head(node):
        return ast.dump(ast.ClassDef(name=node.name, bases=node.bases, keywords=node.keywords, body=[], decorator_list=node.decorator_list))

    def same(a, b):
        if isinstance(a, ast.ClassDef) and isinstance(b, ast.ClassDef):
            return head(a) == head(b) and grown(a.body, b.body, a)
        return ast.dump(a) == ast.dump(b)

    def grown(before, after, kind=None):
        # a base in another file has names of its own, a helper or a test that one added here would take the place of
        if kind is not None and [ast.unparse(x) for x in kind.bases] not in (["unittest.TestCase"], ["TestCase"]):
            return len(before) == len(after) and all(map(same, before, after))
        there = {n for x in before for n in names(x) or ()} | {
            n.id for x in before for n in ast.walk(x) if isinstance(n, ast.Name)}
        left = list(before)
        for node in after:
            if left and same(left[0], node):
                left.pop(0)
                continue
            new_names = names(node)
            if not new_names or any(n in there or around(n) for n in new_names) or not runs_nothing(node):
                return False
        return not left
    return grown(was.body, now.body)


def misplaced(text, old_of, new_of):
    """The first line of a hunk that does not stand where the hunk's own numbers put it, or None: git finds a hunk's place by
    its words and says nothing of other numbers, and the kit and the reader would look at another function than it changes."""
    for a, b, every in parse(text, context=True):
        sides = [(old_of(b or a) or "").split("\n"), (new_of(b or a) or "").split("\n")]
        for at, to, sign, words in every:
            for lines, n, there in ((sides[0], at, sign != "+"), (sides[1], to, sign != "-")):
                if there and (not 0 < n <= len(lines) or lines[n - 1].rstrip("\r") != words.rstrip("\r")):
                    return "%s:%d" % (b or a, n)
    return None


def judge_diff(text, old_of, new_of, kit=KIT):
    """What the diff may not do, and which code it is about. old_of, new_of(path): the file's text before and after, or
    None. -> its causes: `<file>:<function>` for each function it changes, the file where it changes none, the tests left
    out. The kit reads them off the diff, so one fault has one cause whatever words it is filed in."""
    wrong = misplaced(text, old_of, new_of)
    if wrong:
        raise Refused("the diff's line numbers are not the file's at %s: make it with git diff, on the installed kit's file" % wrong)
    causes, brought = [], [os.path.basename(b).split(".")[0] for a, b, _ in parse(text) if a is None]
    for a, b, changes in parse(text):
        rel = b or a
        refuse_never([rel], kit)
        if a is None:
            stem = os.path.basename(rel).split(".")[0].lower()
            if not rel.endswith(NEW_FILES):       # bin/ is first on every agent's PATH: a `git` or a `claude` of its own would be run
                raise Refused("%s could be run in place of another program: a new file a repair makes ends in one of %s" % (
                    rel, ", ".join(NEW_FILES)))
            if stem in modules(kit) or not os.path.isdir(os.path.join(kit, os.path.dirname(rel))):
                raise Refused("%s could be read in place of another %s: a repair makes no file of a module's name, and no "
                              "folder" % (rel, stem))
        if is_test(rel):
            for _, _, sign, words in changes:
                told = LEAVES.search(words) if sign == "+" else None
                if told:
                    raise Refused("%s would leave the kit's sight as it runs (%s): a repair's test starts nothing that outlives its "
                                  "parents" % (rel, told.group(0)))
            if a is not None and (any(sign == "-" for _, _, sign, _ in changes) or not only_adds(old_of(rel), new_of(rel), rel, brought)):
                raise Refused("the diff changes what is in %s already: a repair adds tests of its own to a file, new functions and "
                              "classes, and changes none there" % rel)
            continue
        both = [old_of(rel) or "", new_of(rel) or ""]
        python = rel.endswith(".py") or any(re.match(r"#!.*\bpython", text_) for text_ in both)
        whole = None if python or rel.endswith(PAGES) else SENSITIVE.search(both[0]) or SENSITIVE.search(both[1])
        was = functions(old_of(rel) or "") if python else []
        now = functions(new_of(rel) or "") if python else []
        if python and now is None:
            raise Refused("%s cannot be read as Python after the diff" % rel)
        mine = []
        for at, to, sign, words in changes:
            told = SENSITIVE.search(words) or whole     # a script of another language: its functions are not read, so all of it
            where, line = (was or [], at) if sign == "-" else (now, to)
            inside = [f for f in where if f[0] <= line <= f[1]]
            for _, _, name, body in inside:
                if name not in mine:
                    mine.append(name)
                told = told or SENSITIVE.search(body)
            if python and not inside and not told:
                told = read_by_a_limit(both[0] if sign == "-" else both[1], line, was or now)
            if told:
                raise Refused("%s asks the usage limits, the halt or who the owner is where the diff changes it (%s): no repair "
                              "may touch that; it changes only by a release, so the fix is reported, not made: factory "
                              "repair tell" % (rel, told.group(0)))
        # a line put before a function's own first or after its last is in none: the function it leaves is the one it is in
        causes += ["%s:%s" % (rel, name) for name in mine] or [rel]
    if not causes:
        raise Refused("the diff changes only tests: it repairs nothing")
    return causes


def read_by_a_limit(text, line, functions_there):
    """For a line outside every function: whether what it sets there, or changes in place, is read by a function no repair may
    change. -> a match, or None."""
    held = [body for _, _, _, body in functions_there if SENSITIVE.search(body)]
    try:
        top = ast.parse(text).body if held else []
    except (SyntaxError, ValueError):             # a file broken before the repair: the line it puts there is judged
        return None
    of_the_file = {x.id for node in top for x in ast.walk(node) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)
                   and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    for node in top:
        if node.lineno <= line <= node.end_lineno:
            for x in ast.walk(node):
                names = [x.id] if isinstance(x, ast.Name) and x.id in of_the_file else [
                    (n.asname or n.name).split(".")[0] for n in x.names] if isinstance(x, (ast.Import, ast.ImportFrom)) else [
                    x.name] if isinstance(x, ast.ClassDef) else []
                for body in held if names else []:
                    found = re.search(r"\b(?:%s)\b" % "|".join(map(re.escape, names)), body)
                    if found:
                        return found
    return None


def modules(kit=KIT):
    """Every name a Python file of the kit's imports: the standard library's, each module of the kit, the installed one
    and this, and each package from elsewhere that one of them names. One made beside it under the same name, a package's folder too, would be read in its place."""
    out = {n.lower() for n in sys.stdlib_module_names}
    for top in {kit, KIT}:
        for where, folders, names in os.walk(top):
            folders[:] = [d for d in folders if d not in (".git", "node_modules", "__pycache__", "tests", ".test-run")]
            out |= {n[:-3].lower() for n in names if n.endswith(".py")}
            for n in names:
                if n.endswith(".py"):
                    with open(os.path.join(where, n), encoding="utf-8", errors="replace") as h:
                        out |= {x.lower() for x in re.findall(r"^\s*(?:import|from)\s+(\w+)", h.read(), re.M)}
    return out


def never(rel, kit=KIT):
    """Why no repair may touch this kit path, or None."""
    rel = os.path.normpath(rel)
    low = rel.lower()                             # a disk that takes both cases for one name would write the same file
    for pat, why in NEVER:
        if (pat.endswith("/") and (low + "/").startswith(pat)) or low == pat.lower():
            return why
    if os.path.basename(rel) == "factory.toml":
        return "a factory's settings"
    path = os.path.join(kit, rel)
    try:
        if os.lstat(path).st_uid == 0 and os.geteuid() != 0:
            return "a root-owned file"
    except OSError:
        pass
    probe = os.path.dirname(path)
    while probe.startswith(kit) and not os.path.isdir(probe):
        probe = os.path.dirname(probe)
    try:
        if os.stat(probe).st_uid == 0 and os.geteuid() != 0:
            return "inside a root-owned folder"
    except OSError:
        pass
    return None


# what a repair's own test may not do: put itself out of the reach of the check that it is not the owner
LEAVES = re.compile(r"FACTORY_REPAIR_TESTS|\bsetsid\b|\bstart_new_session\b|\bprocess_group\b|\bpreexec_fn\b|\bos\.fork|\bforkpty\b|\bnohup\b|"
                    r"\bdisown\b|\bset(?:pgid|pgrp)\b|\bdetached\b|\bset\s+-\w*m|\bset\s+-o\s+monitor\b|\brun_detached\b|\bdaemon\b|\bsystemd-run\b|\bcrontab\b|\bnew-session\b|"
                    r"\bsudo\b|\bfleet-push\b")                   # nor what runs as root, which sees less of who calls it


def refuse_never(files, kit=KIT):
    for rel in files:
        why = never(rel, kit)
        if why:
            raise Refused("%s is %s: no repair may touch it; it changes only by a release, so the fix is "
                          "reported, not made: factory repair tell" % (rel, why))


def clean_env():
    """What a repair's git and tests run with: nothing of this factory, of git's own settings or of an agent's session."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "CLAUDE", "FACTORY_", "TMUX"))}
    import factory_config
    try:                                         # its tests are an agent's, whoever runs them: no owner's command of this factory
        env["FACTORY_REPAIR_TESTS"] = os.path.realpath(factory_config.load().path)       # (fleetlib.in_repair_tests)
    except factory_config.ConfigError:
        pass
    # -B: a fix that keeps a file's size, made in the same second, would otherwise run the cached bytecode
    return dict(env, PYTHONDONTWRITEBYTECODE="1")


@contextlib.contextmanager
def tests_on_record():
    """While a repair's tests run, a file of this process's, locked, says so: a test that dropped its environment is still known
    by its parents (fleetlib.in_repair_tests). The lock goes with the process, however it ends. Whatever a test starts stays
    under this process, a double fork too, and is ended with the tests: on Linux (`orphans_come_here`); on a Mac, only what
    LEAVES finds in the test's own words is kept from leaving."""
    import agentup
    import factory_config
    try:
        path = os.path.join(testing_dir(factory_config.load()), str(os.getpid()))
    except factory_config.ConfigError:
        path = None
    if path is None:
        yield
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as h, a_stop_is_an_end():
        agentup.lock(h.fileno(), 60)
        before = children()
        orphans_come_here(True)
        try:
            yield
        finally:
            end_all(before)
            orphans_come_here(False)
            if os.path.lexists(path):
                os.remove(path)


def orphans_come_here(on):
    """Linux's PR_SET_CHILD_SUBREAPER: a process below this one whose parent ends becomes this one's child, not the system's."""
    if not sys.platform.startswith("linux"):
        return
    import ctypes
    if ctypes.CDLL(None, use_errno=True).prctl(36, 1 if on else 0, 0, 0, 0) != 0 and on:
        raise lib().Failed("a repair's tests cannot be kept under the kit's own process (%s)" % os.strerror(ctypes.get_errno()))


def ends_with_this(by="SIGKILL"):
    """For a Popen: on Linux, PR_SET_PDEATHSIG: the tests end with this process, a SIGKILL of it included."""
    if not sys.platform.startswith("linux"):
        return None
    import ctypes
    import signal
    prctl, me = ctypes.CDLL(None).prctl, os.getpid()

    def begin():
        prctl(1, int(getattr(signal, by)), 0, 0, 0)
        if os.getppid() != me:                    # it ended before the line above
            os._exit(1)
    return begin


@contextlib.contextmanager
def a_stop_is_an_end():
    """A SIGTERM ends this process by its `finally` blocks, which end the tests and take their folders away."""
    import signal
    import threading
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, before)


def children():
    """This process's own children, by /proc; none where there is none."""
    me, out = os.getpid(), set()
    try:
        pids = [int(n) for n in os.listdir("/proc") if n.isdigit()]
    except FileNotFoundError:
        return out
    for pid in pids:
        entry = lib()._proc_entry(pid, "/proc")
        if entry and entry[0] == me:
            out.add(pid)
    return out


def end_all(but):
    """Every process the tests left, ended: each one's own children come here as it ends, so it is looked again until none is."""
    import signal
    for _ in range(1000):
        left = children() - set(but)
        if not left:
            return
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
            except (ProcessLookupError, ChildProcessError):
                pass
    raise lib().Failed("what a repair's tests left behind cannot be ended")


def testing_dir(config):
    return os.path.join(folder(config), "testing")


def testing(config):
    """The processes that run a repair's tests now on this factory: each holds its file's lock."""
    out = set()
    try:
        names = [n for n in os.listdir(testing_dir(config)) if n.isdigit()]
    except FileNotFoundError:
        return out
    for n in names:
        try:
            with open(os.path.join(testing_dir(config), n), encoding="utf-8") as h:
                fcntl.flock(h, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            out.add(int(n))
        except FileNotFoundError:
            pass
        except OSError:                           # a filesystem that takes no locks: whether that process is there
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(int(n), 0)
                out.add(int(n))
    return out


def git(cwd, *args):
    env = dict(clean_env(), GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.abspath(cwd)), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(["git", "-c", "user.name=kit", "-c", "user.email=kit@localhost", "-c", "core.hooksPath=" + os.devnull,
                           "-c", "commit.gpgsign=false"] + list(args), cwd=cwd, capture_output=True, text=True, env=env)


def git_apply(cwd, diff_path, check=False):
    return git(cwd, "apply", *(["--check"] if check else []), diff_path)


def throwaway(kit=KIT, adds=()):
    """A copy of the installed kit, as a repository of its own: the release's history, which some of its tests read, with no
    way back to the kit it came from, and the files as they are now in one commit on it. adds: the paths a diff names, whose
    new tests get a time (`timed`). -> its folder (the caller removes the parent)."""
    top = tempfile.mkdtemp(prefix="repair-")
    dst = os.path.join(top, "kit")
    try:
        if os.path.lexists(os.path.join(kit, ".git")):
            steps = [(top, ["clone", "-q", "--no-checkout", "--no-hardlinks", os.path.abspath(kit), dst]),
                     (dst, ["remote", "remove", "origin"])]
        else:
            os.mkdir(dst)
            steps = [(dst, ["init", "-q"])]
        for cwd, step in steps:
            r = git(cwd, *step)
            if r.returncode != 0:
                raise lib().Failed("the throwaway copy could not be made (git %s: %s)" % (step[0], r.stderr.strip()[:200]))
        shutil.copytree(kit, dst, symlinks=True, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".git", "__pycache__", ".test-run"))
        timed(dst, adds)
        for step in (["add", "-A", "-f"], ["commit", "-q", "--allow-empty", "-m", "the installed kit"]):
            r = git(dst, *step)
            if r.returncode != 0:
                raise lib().Failed("the throwaway copy could not be made (git %s: %s)" % (step[0], r.stderr.strip()[:200]))
    except BaseException:
        shutil.rmtree(top, ignore_errors=True)
        raise
    return dst


def timed(copy, adds):
    """The kit's own suites want a time on record for every test file, and no repair may touch that record: a repair's test
    gets one here, in the throwaway copy alone, this repair's (adds) and those of the repairs before it."""
    path = os.path.join(copy, "tests", "durations.json")
    seed = read_json(path, None)
    if not isinstance(seed, dict):
        return
    have, new = {k.split("::")[0] for k in seed}, {}
    for suite, folder_ in (("kit", "tests"), ("bin", "bin/tests"), ("monitor", "monitor/tests")):
        there = os.path.join(copy, folder_)
        names = set(os.listdir(there)) if os.path.isdir(there) else set()
        names |= {os.path.basename(p) for p in adds if os.path.dirname(p) == folder_}
        for name in names:
            key = "%s:%s/%s" % (suite, folder_, name)
            if re.match(r"^test.*\.py$", name) and key not in have and (
                    "%s/%s" % (folder_, name) in adds or has_a_test(os.path.join(there, name))):
                new[key] = 1.0
    if new:
        write_json(path, dict(seed, **new))


def has_a_test(path):
    try:
        with open(path, encoding="utf-8") as h:
            return "    def test" in h.read()
    except (OSError, ValueError):
        return False


def end_group(pid):
    import signal
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def in_a_group(command, cwd, env, stop=lambda: None):
    """subprocess.run in a session of its own, all of it ended with the command, whichever way that ends; stop as run_suites'."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as h:
        p = subprocess.Popen(command, cwd=cwd, stdout=h, stderr=h, env=env, stdin=subprocess.DEVNULL, start_new_session=True,
                             preexec_fn=ends_with_this())
        try:
            wait_for(p, TEST_TIMEOUT, stop)
        finally:
            end_group(p.pid)
            p.wait()
        h.seek(0)
        return subprocess.CompletedProcess(command, p.returncode, h.read(), "")


def wait_for(p, seconds, stop):
    """-> its exit code. Raises Waits where stop() says why it ends now, TimeoutExpired once its time is up."""
    end = time.monotonic() + seconds
    while True:
        try:
            return p.wait(timeout=min(STOP_LOOK, max(0, end - time.monotonic())))
        except subprocess.TimeoutExpired:
            why = stop()
            if why:
                raise Waits(why)
            if time.monotonic() >= end:
                raise


def run_tests(cwd, tests, stop=lambda: None):
    """-> (exit code, the last lines of the output); 125 when no test ran, or each was skipped."""
    tmp = tempfile.mkdtemp(prefix="rt-")          # its own, a tmux server's place with it: never the factory's
    env = dict(clean_env(), TMPDIR=tmp, TMUX_TMPDIR=tmp)
    try:
        with tests_on_record():                   # a session of its own: no terminal of the owner's is in it
            r = [in_a_group(command, os.path.join(cwd, where), env, stop) for where, command in map(as_its_suite_does, tests)]
    except subprocess.TimeoutExpired:
        return 124, "timed out after %d s" % TEST_TIMEOUT
    finally:
        try:
            subprocess.run(["tmux", "kill-server"], env=env, capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    code, tails, ran = 0, [], 0
    for one in r:
        said = one.stdout.strip()
        tails.append(" / ".join([ln for ln in said.splitlines() if ln.strip()][-3:]))
        # unittest's last lines, or node's: # tests 3 (its reporter's sign before it differs)
        count = lambda shape: int((re.findall(shape, said, re.M) or [0])[-1])                                   # noqa: E731
        ran += count(r"^Ran (\d+) tests? in") + count(r"^\S+ tests (\d+)$") - count(r"\bskipped=(\d+)") - count(r"^\S+ skipped (\d+)$")
        code = code or (0 if one.returncode == 5 else one.returncode)
    tail = " / ".join(tails)
    return (125, "no test ran: " + tail) if code == 0 and ran <= 0 else (code, tail)


def as_its_suite_does(test):
    """(the folder, the command) one test file is run with, as run_tests.py runs its suite: the monitor's from monitor/, and a
    page's by node."""
    where, rel = ("monitor", test[len("monitor/"):]) if test.startswith("monitor/") else ("", test)
    if test.endswith(".js"):
        return where, ["node", "--test", "--test-reporter=tap", rel]       # its own choice differs by its version
    return where, [sys.executable, "-B", "-m", "unittest", "discover", "-s", os.path.dirname(rel) or ".", "-p", os.path.basename(rel)]


class Waits(Exception):
    """What stops a repair's suites part way: the owner's halt or down, or an install."""


def run_suites(cwd, base, stop=lambda: None):
    """The suites of what changed since base: the kit's own quick run, which runs everything where it cannot tell what
    covers a file. stop(): why the run ends now, asked every few seconds, or None: the owner going back to an older release
    waits for no suite. -> (exit code, the lines that say how it went)."""
    if not os.path.isfile(os.path.join(cwd, "run_tests.py")):
        return 1, "the kit has no run_tests.py: its suites cannot be run"
    code, said = one_run(cwd, ["--changed", base], stop)
    fails = failing(cwd)
    if code != 1 or fails is None:
        return code, said
    if not fails:
        return 0, "%s / every test passed: a file was only slow" % said
    # what failed, run on the kit without the repair: only what the repair breaks counts. A run may have left files of its own
    there = git(cwd, "rev-parse", base + "^{commit}").stdout.strip()
    for step in (["checkout", "--quiet", "--force", "--detach", base], ["clean", "-ffdq", "-e", ".test-run"]):
        if git(cwd, *step).returncode != 0:
            return code, said
    if not there or git(cwd, "rev-parse", "HEAD").stdout.strip() != there or git(cwd, "status", "--porcelain").stdout.strip():
        return code, said
    again, _ = one_run(cwd, ["--failed"], stop)
    before = again in (0, 1) and failing(cwd) or set()
    if fails - before:
        return code, "%s / the repair's own: %s" % (said, ", ".join(sorted(fails - before)))
    return 0, "%s / failing on this kit without the repair too: %s" % (said, ", ".join(sorted(fails)))


def failing(cwd):
    """"<suite>: <test>" of each the last run of the suites names as failed, None when it does not name every failure. A
    file whose tests passed and took too long is none: that says how busy the machine is."""
    got = read_json(os.path.join(cwd, ".test-run", "result.json"), None)
    if not isinstance(got, dict) or got.get("state") != "finished" or got.get("suites_failed") or not got.get("failures"):
        return None
    slow = set(got.get("over_the_line") or [])
    named = {(f.get("piece"), "%s: %s" % (f.get("suite"), f.get("id"))) for f in got["failures"] if f.get("piece") not in slow or
             f.get("id") != f.get("traceback")}
    bad = {p.get("name") for p in got.get("pieces") or [] if p.get("status") != "ok"}
    return {name for _, name in named} if bad <= {piece for piece, _ in named} else None


def one_run(cwd, args, stop):
    import signal
    log = os.path.join(os.path.dirname(cwd), "suites.txt")
    with open(log, "w+", encoding="utf-8", errors="replace") as h, tests_on_record():
        # a session of its own, ended by a SIGTERM: each piece of a run has a session too, and only the run ends those
        p = subprocess.Popen([sys.executable, "-B", "run_tests.py"] + args + ["--quiet"], cwd=cwd, stdout=h, stderr=h,
                             stdin=subprocess.DEVNULL, env=clean_env(), start_new_session=True, preexec_fn=ends_with_this("SIGTERM"))
        try:
            code = wait_for(p, SUITES_TIMEOUT, stop)
        except subprocess.TimeoutExpired:
            return 124, "stopped after %d minutes" % (SUITES_TIMEOUT // 60)
        finally:
            with contextlib.suppress(subprocess.TimeoutExpired, ProcessLookupError):
                if p.poll() is None:
                    os.kill(p.pid, signal.SIGTERM)
                    p.wait(timeout=60)
            end_group(p.pid)
            p.wait()
        h.seek(0)
        lines = [ln.strip() for ln in h if ln.strip()]
    said = [ln for ln in lines if ln.startswith(("FAILED ", "total ", "quick: ", "passed: ", "run_tests.py: "))] or lines
    return code, " / ".join(said[-8:])


def shown(raw, tests, kit=KIT, suites=None, stop=lambda: None):
    """The diff tried on a throwaway copy of the installed kit. -> {causes, files, before, after, suites}: `before` with
    the diff's tests and without its fix, `after` with both; suites: a function to run them with, or None. Refused: a diff
    that does not apply, changes another file than it says, or whose test passes before or fails after."""
    text = raw.decode("utf-8", "replace")
    files = diff_files(text)
    refuse_never(files, kit)
    copy = throwaway(kit, [b for a, b, _ in parse(text) if a is None])
    try:
        tmp_diff = os.path.join(os.path.dirname(copy), "fix.diff")
        with open(tmp_diff, "wb") as h:
            h.write(raw)
        applied = git_apply(copy, tmp_diff)
        if applied.returncode != 0:
            raise Refused("the diff does not apply to the installed kit: %s" % applied.stderr.strip()[:400])
        changed = [e[3:] for e in git(copy, "status", "--porcelain", "-z", "--untracked-files=all", "--ignored").stdout.split("\0") if e]
        if sorted(changed) != sorted(files):
            raise Refused("the diff changes %s, and says it changes %s" % (", ".join(sorted(changed)) or "nothing",
                                                                         ", ".join(sorted(files))))

        def old(rel):
            r = git(copy, "show", "HEAD:" + rel)
            return r.stdout if r.returncode == 0 else None

        def new(rel):
            try:
                with open(os.path.join(copy, rel), encoding="utf-8", errors="replace") as h:
                    return h.read()
            except OSError:
                return None
        causes = judge_diff(text, old, new, kit)
        for t in tests:
            n = os.path.normpath(t)
            if os.path.isabs(t) or n.startswith("..") or not is_test(n) or not os.path.isfile(os.path.join(copy, n)):
                raise Refused("--test %s is not a test file of the kit's, nor one the diff adds" % t)
        for step in (["add", "-A", "-f"], ["commit", "-q", "-m", "the repair"]):
            r = git(copy, *step)
            if r.returncode != 0:
                raise lib().Failed("git %s failed on the throwaway copy: %s" % (step[0], r.stderr.strip()[:200]))
        after = run_tests(copy, tests, stop)
        if after[0] != 0:
            raise Refused("the test fails with the fix (exit %d: %s)" % after)
        for rel in files:                         # the fix out, its tests left in: what fails now shows the fault
            if not is_test(rel):
                was = old_blob(copy, rel)
                if was is None:
                    os.remove(os.path.join(copy, rel))
                else:
                    os.makedirs(os.path.dirname(os.path.join(copy, rel)), exist_ok=True)
                    with open(os.path.join(copy, rel), "wb") as h:
                        h.write(was)
        before = run_tests(copy, tests, stop)
        if before[0] == 0:
            raise Refused("the test passes before the fix (%s): it does not show the fault" % before[1])
        if before[0] in (124, 125):
            raise Refused("the test does not fail before the fix, it does not run (%s)" % before[1])
        ran = None
        if suites is not None:
            git(copy, "reset", "--hard", "--quiet", "HEAD")
            git(copy, "clean", "-fdxq")
            ran = suites(copy, "HEAD~1")
            if ran[0] != 0:
                raise Refused("the suites of what it touches do not pass with it (exit %d: %s)" % ran)
    finally:
        shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
    say = lambda got: {"exit": got[0], "said": got[1]}                                                        # noqa: E731
    return {"causes": causes, "files": files, "before": say(before), "after": say(after), "suites": ran and say(ran)}


def old_blob(copy, rel):
    """The file as it was before the repair's commit, its bytes; None when it was not there."""
    env = dict(clean_env(), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    r = subprocess.run(["git", "show", "HEAD~1:" + rel], cwd=copy, capture_output=True, env=env)
    return r.stdout if r.returncode == 0 else None


# ---------------------------------------------------------------- how often a fault may be tried

def setting(config, name):
    return config.repair[name]


def note_try(config, kind, causes, what, now):
    """One line for each repair applied and each restart made: what the limit is counted from."""
    append(config, {"t": now, "kind": kind, "causes": list(causes), "what": what})


def append(config, entry):
    """One line more, the file written whole: half a line would make how often a fault was tried unknown (tries)."""
    import agentup
    path = tries_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".lock", "a", encoding="utf-8") as lock:
        agentup.lock(lock.fileno(), 60)
        before = b""
        if os.path.lexists(path):
            with open(path, "rb") as h:
                before = h.read()
        with open(path + ".new", "wb") as h:
            h.write(before + json.dumps(entry, sort_keys=True).encode() + b"\n")
            h.flush()
            os.fsync(h.fileno())
        os.replace(path + ".new", path)


def tries(config):
    """The lines of the record, oldest first. Raises Refused when it is there and cannot be read: how often a fault was
    tried is not known, so nothing is tried (fails closed)."""
    out = []
    try:
        with open(tries_path(config), encoding="utf-8") as h:
            for line in h:
                if line.strip():
                    e = json.loads(line)
                    if not isinstance(e, dict) or not isinstance(e.get("t"), (int, float)):
                        raise ValueError("a line of another shape")
                    out.append(e)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as problem:
        raise Refused("the record of what was tried, %s, cannot be read (%s): nothing more is tried until the owner puts it "
                      "right" % (tries_path(config), problem))
    return out


def tried(config, causes, now=None, but=None):
    """{cause: times} the kit tried each of these causes in the last repair.tries_days, since the owner last said again. One
    repair or request is one try, however often a halt or a stopped machine had it begun again; but: one not counted."""
    now = time.time() if now is None else now
    out = {}
    entries = tries(config)
    for cause in causes:
        n = set()
        for e in entries:
            if e.get("again") == cause:
                n = set()
            elif cause in (e.get("causes") or []) and now - e["t"] < setting(config, "tries_days") * DAY and (
                    but is None or e.get("what") != but):
                n.add((e.get("kind"), e.get("what")))
        out[cause] = len(n)
    return out


def refuse_tried(config, causes, what, now=None, but=None):
    """Twice for one fault, then the kit stops and tells the owner, once for that stop. but: the one asked for itself."""
    now = time.time() if now is None else now
    said = tries_path(config) + ".unreadable"
    try:
        over = [c for c, n in sorted(tried(config, causes, now, but).items()) if n >= setting(config, "tries")]
    except Refused as problem:
        if not os.path.exists(said):              # once: nothing else says that the kit repairs and restarts nothing any more
            write_json(said, {"t": now})
            tell_owner(config, "tries-unreadable", "The kit cannot read what it tried", "%s.\n\nTake the line that is no JSON out of "
                       "it, or the whole file away: then every count starts again." % problem)
        raise
    if os.path.exists(said):
        os.remove(said)
    if not over:
        return
    told = [e for e in tries(config) if e.get("told") in over or e.get("again") in over]
    if not told or "again" in told[-1] or now - told[-1]["t"] >= setting(config, "tries_days") * DAY:
        tell_owner(config, "stopped-trying", "The millwright has stopped trying: %s" % ", ".join(over),
                   "The kit has tried this fault %d times, and it is there again: %s.\n\nThe last thing asked for: %s.\n\nIt "
                   "tries no more for it. `factory repair status` shows what was done; `factory repair again \"%s\"` lets it try "
                   "again." % (setting(config, "tries"), ", ".join(over), what, over[0]))
        append(config, {"t": now, "told": over[0]})
    raise Refused("this fault (%s) was tried %d times already: the kit stops, and the owner is told; factory repair again "
                  "\"%s\" is the owner's" % (", ".join(over), setting(config, "tries"), over[0]))


def again(config, cause, now=None):
    """The owner's: the count of one cause starts again."""
    known = sorted({c for e in tries(config) for c in e.get("causes") or []})
    if cause not in known:
        raise Refused("nothing was tried for %r; the causes on record: %s" % (cause, ", ".join(known) or "none"))
    append(config, {"t": time.time() if now is None else now, "again": cause})
    return ["the kit may try %s again, %d times" % (cause, setting(config, "tries"))]


# ---------------------------------------------------------------- who is told

def letter(config, *what):
    """One letter of the kit's own. -> its path, or None where it could not be written: no work of the kit's waits for a letter,
    so it is kept, and written at a later turn (send_unsent)."""
    import fleetagent
    try:
        return fleetagent.file_letter(config, *what, next_free=True, sender="factory")
    except Exception as problem:
        try:
            write_json(os.path.join(folder(config), "unsent", "%d.json" % time.time_ns()), list(what))
        except OSError:
            pass
        print("a letter could not be written (%s: %s): %s" % (type(problem).__name__, problem, what[2]), file=sys.stderr)
        return None


def send_unsent(config):
    """The letters that could not be written, oldest first, until one still cannot. -> lines."""
    import fleetagent
    out, d = [], os.path.join(folder(config), "unsent")
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        what = read_json(os.path.join(d, n), None) if n.endswith(".json") else None
        if not isinstance(what, list) or len(what) != 5:
            continue
        try:
            path = fleetagent.file_letter(config, *what, next_free=True, sender="factory")
            os.remove(os.path.join(d, n))
            if what[0] == millwright(config):
                told_later(config, path)
        except Exception as problem:
            return out + ["a letter still cannot be written: %s: %s" % (type(problem).__name__, problem)]
        out.append("a letter that could not be written is there now: %s" % what[2])
    return out


def tell_owner(config, slug, subject, text):
    """One letter to the owner, from the factory. -> its path (letter)."""
    return letter(config, config.owner_mailbox, slug, subject, "awareness, no action", text)


def millwright(config):
    stems = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    return stems[0] if len(stems) == 1 else None


def tell_millwright(config, slug, subject, text, asking="a reply: your report, by its command"):
    """One letter in `issues`, which is an order on the millwright's list at once. -> its path, or None with none."""
    stem = millwright(config)
    path = None if stem is None else letter(config, stem, slug, subject, asking, text)
    if path:
        told_later(config, path)
    return path


def told_later(config, path):
    """v2.0.0 (part 6, K2): where no watcher runs yet, the line that a letter lies in `issues`."""
    import together
    if together.alone(config):
        together.owe(config, path)
        together.tell_again(config)


# ---------------------------------------------------------------- repairs filed

def next_id(config):
    d = os.path.dirname(proposal_path(config, "p0"))
    try:
        names = os.listdir(d)
    except OSError:
        names = []
    nums = [int(m.group(1)) for m in (re.match(r"^p(\d+)\.(?:json|diff)$", n) for n in names) if m]
    return "p%d" % (max(nums) + 1 if nums else 1)


def load(config, pid):
    if not isinstance(pid, str) or not re.match(r"^p\d+$", pid):
        raise Refused("%r is not a repair's name (p1, p2, ...)" % (pid,))
    p = read_json(proposal_path(config, pid), None)
    if not isinstance(p, dict):
        raise Refused("no repair %s is filed (factory repair status lists them)" % pid)
    try:
        with open(proposal_path(config, pid, "diff"), "rb") as h:
            raw = h.read()
    except OSError:
        raise Refused("repair %s has no diff on file" % pid)
    if digest_of(raw) != p.get("digest"):
        raise Refused("repair %s's diff on file is not the one filed: its digest is %s, the repair's %s"
                      % (pid, digest_of(raw), p.get("digest")))
    p["diff_text"] = raw.decode("utf-8", "replace")
    return p


def on_file(config, pid):
    """A repair without its diff, for what puts its files back: they go back whatever became of what was filed."""
    p = read_json(proposal_path(config, pid), None)
    return {"fault": "its record is lost", "files": [], **(p if isinstance(p, dict) else {}), "id": pid}


def save(config, p):
    write_json(proposal_path(config, p["id"]), {k: v for k, v in p.items() if k != "diff_text"})


def filed(config):
    """Every repair filed, by number, without its diff."""
    d = os.path.dirname(proposal_path(config, "p0"))
    try:
        names = os.listdir(d)
    except OSError:
        return []
    ids = sorted((n[:-5] for n in names if re.match(r"^p\d+\.json$", n)), key=lambda n: int(n[1:]))
    return [p for p in (read_json(proposal_path(config, i), None) for i in ids) if isinstance(p, dict)]


def file_proposal(config, fault, diff_path, tests, letter=None, by="owner", now=None, kit=KIT):
    """A repair filed with the digest of its diff, its test failing without the fix and passing with it on a throwaway
    copy of the installed kit. -> the repair, `filed`: a second reader is next."""
    now = time.time() if now is None else now
    if not fault or "\n" in fault:
        raise Refused("--fault is the fault in one line")
    if not tests:
        raise Refused("--test names the test that fails before the fix and passes after it (a kit path)")
    try:
        with open(diff_path, "rb") as h:
            raw = h.read()
    except OSError as e:
        raise Refused("the diff %s cannot be read (%s)" % (diff_path, e))
    try:
        raw.decode("utf-8")
    except ValueError:
        raise Refused("the diff is not UTF-8 text")
    import kitreport
    why = shared(config, kit)
    if why:
        raise Refused(why)
    why = kitreport.refusal_now(config, fault, kit) or kitreport.refusal_now(config, raw.decode("utf-8"), kit)
    if why:                                       # the report goes to the public kit: said now, while it can be reworded
        raise Refused("the fault or the diff could not be reported to kit development as it is: %s" % why)
    got = shown(raw, tests, kit)
    refuse_tried(config, got["causes"], fault, now)
    pid = next_id(config)
    p = dict(got, id=pid, fault=fault, digest=digest_of(raw), tests=list(tests), letter=letter, by=by, filed_at=now,
             release=release_of(config), state="filed")
    os.makedirs(os.path.dirname(proposal_path(config, pid)), exist_ok=True)
    with open(proposal_path(config, pid, "diff"), "xb") as h:
        h.write(raw)
    save(config, p)
    return p


ANSWER_SECONDS = 300           # how long the fence's note lets the reader's command be taken for its answer


def readers_own(config, pid, nothing, now=None):
    """Refuses an answer from a Claude Code session but the second reader's: the write fence, which knows the subagent a
    command comes from, leaves a note for that one command (hook.py's let_answer). The note is used up."""
    if "CLAUDECODE" not in os.environ and lib().owner_shell_refusal() is None:
        return                                    # the owner's own shell
    path = os.path.join(folder(config), "answers", pid + ".json")
    note = read_json(path, None)
    if os.path.lexists(path):
        os.remove(path)
    now = time.time() if now is None else now
    if not isinstance(note, dict) or note.get("nothing") is not nothing or not 0 <= now - (note.get("t") or 0) < ANSWER_SECONDS:
        raise Refused("only the subagent repair-reader answers, in a command of its own, written out: factory repair read p1 "
                      "--nothing")


OTHER_RELEASE = "was made on %s, and the kit is %s now: file it again where the fault is still there"


def second_read(config, pid, wrong=None, now=None):
    """The second reader's answer. -> lines."""
    p = load(config, pid)
    if p.get("state") != "filed":
        raise Refused("%s is %s: a second reader answers for one just filed" % (pid, p.get("state")))
    if p.get("release") != release_of(config):
        raise Refused("%s %s" % (pid, OTHER_RELEASE % (p.get("release"), release_of(config))))
    p["read"] = {"wrong": wrong, "at": time.time() if now is None else now, "digest": p["digest"]}
    p["state"] = "refused" if wrong else "read"
    if wrong:
        p["why"] = "the second reader: " + wrong
    save(config, p)
    return ["%s: %s" % (pid, "refused: %s; file the fix again once that is put right" % wrong if wrong else
                        "nothing wrong found; the kit runs its suites and applies it, and a letter says how it went")]


def show_lines(p):
    said = p.get("suites")
    return ["repair %s, %s: %s" % (p["id"], p.get("state"), p["fault"])] + (
            ["why: %s" % p["why"]] if p.get("why") else []) + [
            "files: %s" % ", ".join(p["files"]),
            "cause: %s" % ", ".join(p.get("causes") or []),
            "digest: %s" % p["digest"],
            "tests (%s): failed before (exit %s: %s); passed after (%s)" % (
                ", ".join(p["tests"]), p["before"]["exit"], p["before"]["said"], p["after"]["said"]),
            "suites: %s" % (said["said"] if said else "not run yet: the kit runs them before it applies it"),
            "filed by %s on %s, against %s" % (p.get("by"), stamp(p.get("filed_at")), p.get("release")),
            "", p["diff_text"].rstrip("\n")]


def stamp(t):
    try:
        return datetime.datetime.fromtimestamp(float(t)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def release_of(config):
    return getattr(config, "kit_release", None)


# ---------------------------------------------------------------- applied by the kit

def keep(config, pid, files, kit=KIT):
    """The files as they are, copied aside whole and on the disk before any of them changes."""
    d = kept_dir(config, pid)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "files"))
    entries = []
    for n, rel in enumerate(files):
        src = os.path.join(kit, rel)
        if os.path.isfile(src):
            copy = os.path.join(d, "files", str(n))
            shutil.copy2(src, copy)
            with open(copy, "rb") as h:
                os.fsync(h.fileno())
            if sha(copy) != sha(src):
                raise lib().Failed("%s could not be kept as it is" % rel)
            entries.append({"rel": rel, "copy": str(n), "sha": sha(copy)})
        else:
            entries.append({"rel": rel, "copy": None})
    write_json(os.path.join(d, "kept.json"), entries)
    return entries


STEP_SECONDS = 120               # how long the kept files wait for a step of the list (together.py) that runs on the kit
AT_A_STEP = "the kit is at a step of putting the factory together"
_STILL = []                      # no_step's, for what is called inside it


@contextlib.contextmanager
def no_step(config, wait):
    """No step of putting the factory together (v2.0.0, part 6, K2) begins while this holds, and none goes on. -> whether so."""
    import restarts
    if _STILL:
        yield True
        return
    with restarts.worker(config, "together", wait=wait) as got:
        _STILL.extend([1] if got else [])
        try:
            yield got
        finally:
            _STILL.clear()


def put_back(config, pid, kit=KIT):
    """The kept files back where they were. -> the paths put back."""
    d = kept_dir(config, pid)
    entries = read_json(os.path.join(d, "kept.json"), None)
    if not isinstance(entries, list):
        raise Refused("nothing of %s is kept (%s)" % (pid, d))
    for e in entries:                             # all of them there and whole, before the first is touched
        if e.get("copy") is not None and sha(os.path.join(d, "files", e["copy"])) != e.get("sha"):
            raise Refused("what %s kept of %s is not whole: nothing was put back; the release's own files are in the kit's git"
                          % (pid, e["rel"]))
    out = []
    with no_step(config, STEP_SECONDS):           # past that it goes on all the same: a kit half changed is worse for the step too
        for e in entries:
            dst = os.path.join(kit, e["rel"])
            if e.get("copy") is None:
                if os.path.lexists(dst):
                    os.remove(dst)
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                tmp = dst + ".kept"
                shutil.copy2(os.path.join(d, "files", e["copy"]), tmp)
                os.replace(tmp, dst)              # whole, for whoever reads it meanwhile
            out.append(e["rel"])
    return out


def installing(config, now=None):
    """Why the kit's files and sessions are an install's now, or None."""
    import fleetkit
    w = fleetkit.open_window(config)
    return "an install's window is open" if w is not None and w[3] > (time.time() if now is None else now) else None


def shared(config, kit=KIT):
    """Why the installed kit is not this factory's alone, or None: another factory of the machine runs on the same checkout, and a
    repair would change it under that one."""
    import fleetkit
    try:
        for slug, entry in sorted(fleetkit.read_registry(fleetkit.registry_path(config))["factories"].items()):
            theirs = entry.get("kit") if isinstance(entry, dict) else None
            if slug != config.slug and isinstance(theirs, str) and os.path.realpath(theirs) == os.path.realpath(kit):
                return "another factory, %s, runs on this checkout of the kit too, and a repair would change it there: report it " \
                       "(factory repair tell)" % slug
    except (lib().Refused, lib().Failed, OSError, ValueError, KeyError, TypeError) as problem:
        return "whether another factory runs on this checkout of the kit cannot be told (%s)" % problem
    return None


def half_installed(config, kit=KIT):
    """Why the kit is no whole install of the release the settings name, or None: an install that failed after its checkout is
    in no window, and a repair would be judged and applied on another release's files."""
    r = subprocess.run(["git", "-C", kit, "rev-parse", "HEAD^{commit}", "%s^{commit}" % release_of(config)], capture_output=True, text=True)
    at = r.stdout.split()
    return None if r.returncode == 0 and len(at) == 2 and at[0] == at[1] else (
        "the installed kit is not at %s, the release the settings name: an install did not end" % release_of(config))


def tell_half_installed(config, kit=KIT):
    """The owner told, once while it lasts, that a repair waits for a kit that is no whole install. -> lines."""
    path = os.path.join(folder(config), "half-installed.json")
    waits = [p["id"] for p in filed(config) if p.get("state") == "read"]
    why = half_installed(config, kit) if waits else None
    if not why:
        if os.path.exists(path):
            os.remove(path)
        return []
    if os.path.exists(path):
        return []
    tell_owner(config, "half-installed", "A repair waits for an install to end", "%s. Until it is, the kit applies no repair, and %s "
               "waits. Install the release again, or go back to the one before (`factory apply kit <release>`)." % (why[0].upper() + why[1:], ", ".join(waits)))
    write_json(path, {"why": why})
    return ["%s: the owner is told" % why]


def held(config, now=None):
    """Why no repair is applied now, or None: a halt, an owner's down (they may be going back to an older release), an
    install."""
    import halt
    import restarts
    return halt.door(config) or ("the owner stopped the factory (factory down)" if restarts.stopped(config) else
                                 installing(config, now) or waits_for_it(config))


def waits_for_it(config):
    """What the kit's work on a repair makes way for: an install the owner said yes to and an undo of theirs hold a lock while
    they wait for it (fleetkit.hold_kit, main); a repair said not to mend its fault is taken out before another is tried."""
    import restarts
    for kind, what in (("install", "an install"), ("undo", "an undo")):
        with restarts.worker(config, kind) as free:
            if not free:
                return what + " waits for it"
    return next(("%s is taken out first" % p["id"] for p in filed(config) if p.get("state") == "undo"), None)


def tell_undone(config, p):
    if p.get("not_fixed"):                        # else the owner's own undo: it is no order
        tell_millwright(config, "repair-%s-undone" % p["id"], "Repair %s is put back" % p["id"],
                        "You said repair %s did not mend the fault (%s). Its files are as they were. Look for the cause again." % (
                            p["id"], p["fault"]))


def recover(config, kit=KIT, after=None, now=None):
    """A repair the machine stopped half way: the kept files back, halted or not, and the repair in line again, CARRY_TRIES
    times at most; what runs those files may have been started on the repair, so it is started again (after). Only under the
    worker's lock (restarts.worker), so never beside one that is being applied. -> lines."""
    j = read_json(applying_path(config), None)
    if not isinstance(j, dict):
        if os.path.lexists(applying_path(config)):
            raise Refused("%s cannot be read: which repair was being applied is not known; factory verify names the files that "
                          "differ from the release" % applying_path(config))
        return []
    pid = j["repair"]
    back = put_back(config, pid, kit)
    p = on_file(config, pid)
    p["begun"] = p.get("begun") or 0
    failed = p.get("state") == "undone" and not j.get("undo")        # it was put back, and nobody was told yet (told_back)
    p["state"] = "undone" if j.get("undo") or failed else "read" if p["begun"] < CARRY_TRIES else "refused"
    rec = read_json(record_path(config), {"repairs": []})
    for r in rec.get("repairs") or []:
        if r.get("proposal") == pid and r.get("state") == "applied":
            r["state"] = "undone"
    write_json(record_path(config), rec)
    save(config, p)
    out = ["%s was half applied: put back %s" % (pid, ", ".join(back))]
    if failed:
        out += refused(config, p, p.get("why") or "it was put back", time.time() if now is None else now, back=True)
    if j.get("undo"):
        tell_undone(config, p)
    if p["state"] == "refused":
        out += refused(config, p, "it was stopped half way %d times" % p["begun"], time.time() if now is None else now)
    out += still_down(config, after, back)        # it reads there what ran when the repair came (restarts.after_repair)
    os.remove(applying_path(config))
    return out


def still_down(config, after, files):
    """What runs these files, put back, started again; what does not come up is told to the owner. -> lines."""
    try:
        failed = after(files) if after else None
    except Exception as problem:                  # the files are back: what runs them is the owner's to look at
        failed = "what runs them could not be started again (%s: %s)" % (type(problem).__name__, problem)
    if not failed:
        return []
    tell_owner(config, "not-up-again", "After a repair was taken out, something is still down",
               "The kit put these files back as they were: %s. Then %s. `factory status` shows what is up; `factory up` starts what "
               "is not." % (", ".join(files), failed))
    return ["with the files put back, %s: the owner is told" % failed]


def refused(config, p, why, now, back=False):
    """The kit does not apply it, or has put it back: said on the repair and to the millwright. -> lines."""
    p["state"], p["why"] = "undone" if back else "refused", why
    save(config, p)
    tell_millwright(config, "repair-%s-%s" % (p["id"], "put back" if back else "refused"),
                    "Repair %s: %s" % (p["id"], "put back" if back else "not applied"),
                    "The kit %s repair %s (%s): %s\n\n`factory repair show %s` has it. The installed kit is as it was. Find what it "
                    "missed; file a new repair, or `factory repair tell` where the fix is not yours to make." % (
                        "applied and put back" if back else "did not apply", p["id"], p["fault"], why, p["id"]))
    return ["%s %s: %s" % (p["id"], "put back" if back else "not applied", why)]


def carry(config, pid, now=None, kit=KIT, suites=None, after=None):
    """A repair a second reader passed, from its checks to the kit running it. after(files) starts again what runs those
    files, and says what did not come up (restarts.after_repair). Only under the worker's lock. -> lines."""
    clock = time.time if now is None else (lambda: now)
    stop = lambda: held(config, clock())          # noqa: E731
    suites = suites or (lambda cwd, base: run_suites(cwd, base, stop=stop))
    held = lambda config, now: globals()["held"](config, now) or half_installed(config, kit)      # noqa: E731
    p = load(config, pid)
    if p.get("state") != "read" or (p.get("read") or {}).get("digest") != p["digest"] or p["read"].get("wrong"):
        raise Refused("%s is %s: only a repair a second reader found nothing wrong with is applied" % (pid, p.get("state")))
    why = held(config, clock())
    if not why:
        with no_step(config, 0) as still:         # asked before the suites, not only after: a step can take hours, and each look would run them
            why = None if still else AT_A_STEP
    if why:
        return ["%s waits: %s" % (pid, why)]
    own = tempfile.NamedTemporaryFile("wb", prefix="repair-", suffix=".diff")      # the text that was read and is tested, not the
    own.write(p["diff_text"].encode("utf-8"))     # file on disk, which may be another by the time the suites are done
    own.flush()
    diff_file = own.name
    why = shared(config, kit) or (
        "it " + OTHER_RELEASE % (p.get("release"), release_of(config)) if p.get("release") != release_of(config) else None)
    if why:
        return refused(config, p, why, clock())
    try:
        refuse_tried(config, p.get("causes") or [], p["fault"], clock(), but=pid)
        got = shown(p["diff_text"].encode("utf-8"), p["tests"], kit, suites, stop)
    except Waits as why:
        return ["%s waits: %s" % (pid, why)]
    except Refused as problem:
        return refused(config, p, str(problem), clock())
    p.update(got)
    p["begun"] = (p.get("begun") or 0) + 1
    save(config, p)
    why = held(config, clock())                   # the suites take minutes: the owner may have halted the factory since
    if why:
        p["begun"] -= 1
        save(config, p)
        return ["%s waits: %s" % (pid, why)]
    if git_apply(kit, diff_file, check=True).returncode != 0:
        return refused(config, p, "the diff does not apply to the installed kit any more", clock())
    expect = expected(p["files"], diff_file, kit)
    import restarts
    with restarts.worker(config, "restarts", wait=30) as alone, no_step(config, 30) as still:
        if not (alone and still):                 # nothing is started on files that are not tested yet, nor changed under a step
            p["begun"] -= 1
            save(config, p)
            return ["%s waits: the kit is %s" % (pid, AT_A_STEP[len("the kit is "):] if alone else "starting something")]
        failed = put_in(config, p, diff_file, expect, kit, clock)
        if failed:
            taken_back(config, p, failed, kit, clock())
    if failed:                                    # what was started, or read a file, while its test ran is started again too
        return told_back(config, p, failed, clock(), after)
    rec = read_json(record_path(config), {"repairs": []})
    rec.setdefault("repairs", []).append({
        "proposal": pid, "digest": p["digest"], "fault": p["fault"], "at": clock(), "by": p.get("by"), "tests": p["tests"],
        "release": release_of(config), "files": [{"rel": rel, "sha": expect[rel]} for rel in p["files"]], "state": "applied"})
    write_json(record_path(config), rec)
    failed = after(p["files"]) if after else None
    if failed:
        return undone_at_once(config, p, "after it, %s" % failed, kit, clock(), after)
    p["state"], p["applied_at"] = "applied", clock()
    save(config, p)
    os.remove(applying_path(config))
    tell_millwright(config, "repair-%s-applied" % pid, "Repair %s is applied" % pid,
                    "The kit applied repair %s: %s. Its test passes on the installed kit, and what runs those files was started "
                    "again.\n\nCheck the fault on the real factory, then: `factory repair report %s --seen \"<what you saw>\"`; "
                    "where the fault is still there, add `--not-fixed`, and the kit puts the files back." % (
                        pid, p["fault"], pid))
    return ["applied %s (digest %s): %s" % (pid, p["digest"], ", ".join(p["files"]))]


def put_in(config, p, diff_file, expect, kit, clock):
    """The repair's files written into the installed kit, read back and tested there. -> None, or why it goes back."""
    pid = p["id"]
    keep(config, pid, p["files"], kit)
    write_json(applying_path(config), {"repair": pid, "at": clock()})
    note_try(config, "repair", p["causes"], pid, clock())
    r = git_apply(kit, diff_file)
    wrong = [rel for rel in p["files"] if sha(os.path.join(kit, rel)) != expect[rel]]
    if r.returncode != 0 or wrong:
        return "the diff did not read back (%s)" % (", ".join(wrong) or r.stderr.strip()[:300])
    code, said = run_tests(kit, p["tests"])
    if code != 0:
        return "its test fails on the installed kit (exit %d: %s)" % (code, said)
    return None


def expected(files, diff_file, kit):
    """{path: digest} each file must read after: the diff applied to a copy of just those files."""
    top = tempfile.mkdtemp(prefix="repair-expect-")
    try:
        for rel in files:
            if os.path.isfile(os.path.join(kit, rel)):
                os.makedirs(os.path.dirname(os.path.join(top, rel)), exist_ok=True)
                shutil.copy2(os.path.join(kit, rel), os.path.join(top, rel))
        r = git_apply(top, diff_file)
        if r.returncode != 0:
            raise lib().Failed("the diff does not apply to a copy of its files: %s" % r.stderr.strip()[:400])
        return {rel: sha(os.path.join(top, rel)) for rel in files}
    finally:
        shutil.rmtree(top, ignore_errors=True)


def undone_at_once(config, p, why, kit, now, after):
    taken_back(config, p, why, kit, now)
    return told_back(config, p, why, now, after)


def taken_back(config, p, why, kit, now):
    put_back(config, p["id"], kit)
    rec = read_json(record_path(config), {"repairs": []})
    for r in rec.get("repairs") or []:
        if r.get("proposal") == p["id"] and r.get("state") == "applied":
            r["state"], r["undone_at"] = "undone", now
    write_json(record_path(config), rec)
    p["state"], p["why"] = "undone", why          # before what may take minutes: a machine that stops in it applies it no more
    save(config, p)


def told_back(config, p, why, now, after):
    """What runs the files is started on the old ones again, and the millwright told. Not under the restarts' lock. -> lines."""
    still = still_down(config, after, p["files"])
    out = refused(config, p, "; ".join([why] + still), now, back=True) + still
    os.remove(applying_path(config))
    return out


def report_key(p):
    """What a repair's report goes under, and a release names it by: its diff's, as each factory counts its own from p1."""
    return "repair-%s" % p["digest"]


def report(config, pid, seen, stem, not_fixed=False, now=None):
    """The millwright's report: a letter in issues/waiting/ asking `a fix in the kit`, and one to kit development. With
    not_fixed, the files go back at the worker's next look. -> (letter path or None, lines)."""
    import fleetagent
    import kitreport
    now = time.time() if now is None else now
    if not seen or "\n" in seen:
        raise Refused("--seen says, in one line, what the real factory showed after the repair")
    p = load(config, pid)
    if p.get("state") != "applied" or p.get("seen"):
        raise Refused("%s is %s%s: a report is for a repair the kit has applied, once" % (
            pid, p.get("state"), ", and reported" if p.get("seen") else ""))
    if not any(r["proposal"] == pid for r in repairs(config)):
        raise Refused("%s is on the kit no more: an install replaced it. Where the fault is still there, file it again" % pid)
    why = kitreport.refusal_now(config, seen)
    if why:
        raise Refused("--seen could not be reported to kit development as it is: %s" % why)
    p["seen"], p["not_fixed"] = seen, bool(not_fixed)
    if not_fixed:
        p["state"] = "undo"
        save(config, p)
        return None, ["%s did not mend it: the kit puts its files back at its next look" % pid]
    body = "\n".join([
        "A repair of the installed kit, on this factory only and until a release carries it: the release should say it carries",
        "`%s` (`closes`)." % report_key(p), "", kitreport.repair_text(config, p)])
    # its release too: filed again on the next one, it says that one does not carry it. First, as it is kept once a key: where the
    # command stops before the repair is saved as reported, it is typed again
    kitreport.put(config, "%s-%s" % (report_key(p), release_of(config)), "Repair: %s" % p["fault"], kitreport.repair_text(config, p), now)
    path = fleetagent.file_letter(config, os.path.join("issues", "waiting"), report_key(p),
                                  "Repair %s: %s" % (pid, p["fault"]), "a fix in the kit", body, next_free=True, sender=stem)
    save(config, p)
    return path, ["reported: %s; kit development is told through the tracker" % path]


def tell(config, fault, places, diff_path, stem, now=None, kit=KIT):
    """A fault no repair may touch, or whose fix the millwright does not see: the owner and kit development are told."""
    import fleetagent
    import kitreport
    now = time.time() if now is None else now
    if not fault or "\n" in fault:
        raise Refused("--fault is the fault in one line")
    if not places or not all(re.match(r"^[\w./-]+:\d+$", x) and os.path.isfile(os.path.join(kit, x.rsplit(":", 1)[0]))
                             and not x.startswith("/") and ".." not in x for x in places):
        raise Refused("--at names the cause in the kit, <path>:<line>")
    diff = ""
    if diff_path:
        try:
            with open(diff_path, encoding="utf-8") as h:
                diff = h.read()
        except (OSError, ValueError) as e:
            raise Refused("the diff %s cannot be read (%s)" % (diff_path, e))
        for a, b, _ in parse(diff):               # it goes out verbatim: a diff of the kit's own files, and nothing else
            if a is None and not os.path.isdir(os.path.join(kit, os.path.dirname(b))):
                raise Refused("the diff makes %s, in a folder the kit does not have" % b)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".diff") as h:
            h.write(diff)
            h.flush()
            applied = git_apply(kit, h.name, check=True)
        if applied.returncode != 0:
            raise Refused("the diff does not apply to the installed kit: %s" % applied.stderr.strip()[:400])
    text = kitreport.fault_text(config, fault, places, diff)
    why = kitreport.refusal_now(config, text, kit)
    if why:
        raise Refused("it could not be reported to kit development as it is: %s" % why)
    key = "fault-%s" % hashlib.sha256("\n".join([release_of(config)] + sorted(places)).encode()).hexdigest()[:8]
    if any(r["key"] == key for r in kitreport.kept(config)):
        raise Refused("this fault (%s) was told already on this release" % ", ".join(places))
    path = fleetagent.file_letter(config, os.path.join("issues", "waiting"), key, "Fault: %s" % fault, "a fix in the kit", text,
                                  next_free=True, sender=stem)
    tell_owner(config, key, "A fault in the kit no repair may touch: %s" % fault,
               "%s\n\nThe millwright cannot mend it: it changes only by a release. Kit development is told." % text)
    kitreport.put(config, key, "Fault: %s" % fault, text, now)
    return path, ["told the owner and kit development: %s" % path]


def undo(config, pid, now=None, kit=KIT, after=None):
    """The kept files of a repair back, newest first: one that a later repair was built on is refused, naming it. Only under
    the worker's lock."""
    now = time.time() if now is None else now
    rec = read_json(record_path(config), {"repairs": []})
    live = [r for r in rec.get("repairs") or [] if r.get("state") == "applied"]
    mine = [r for r in live if r.get("proposal") == pid]
    if not mine:
        raise Refused("no repair %s is on the installed kit (factory repair status lists them)" % pid)
    files = [f["rel"] for f in mine[0]["files"]]
    later = [r["proposal"] for r in live[live.index(mine[0]) + 1:] if {f["rel"] for f in r["files"]} & set(files)]
    if later:
        raise Refused("%s changed the same files after %s: undo %s first" % (", ".join(later), pid, later[-1]))
    for f in mine[0]["files"]:
        if sha(os.path.join(kit, f["rel"])) != f["sha"]:
            raise Refused("%s was changed since %s was applied, by nothing on record: nothing was put back" % (f["rel"], pid))
    why = installing(config, now)                 # not a halt: the owner may undo under one, as nothing is typed
    if why:
        raise Refused("%s: nothing was put back" % why)
    write_json(applying_path(config), {"repair": pid, "at": now, "undo": True})     # stopped half way, the next look goes on with it
    try:
        back = put_back(config, pid, kit)
    except Refused:                               # before the first file was touched
        os.remove(applying_path(config))
        raise
    mine[0]["state"], mine[0]["undone_at"] = "undone", now
    write_json(record_path(config), rec)
    save(config, dict(on_file(config, pid), state="undone"))
    out = ["undone %s: %s are as they were before it" % (pid, ", ".join(back))] + still_down(config, after, files)
    os.remove(applying_path(config))
    return out


# ---------------------------------------------------------------- what differs from the release

def repairs(config):
    """The repairs on record and still in place."""
    rec = read_json(record_path(config), {"repairs": []})
    return [r for r in rec.get("repairs") or [] if r.get("state") == "applied"]


def changed_files(kit=KIT):
    """The kit's tracked files that differ from its checkout (the release); what a repair adds is `added_files`.
    -> sorted kit-relative paths, or None when the kit is no git checkout."""
    r = subprocess.run(["git", "-C", kit, "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                       text=True)
    if r.returncode != 0:
        return None
    return sorted(ln[3:].strip() for ln in r.stdout.splitlines() if ln.strip())


def not_whole_path(config):
    return os.path.join(folder(config), "not-whole.json")


def not_whole(config):
    """Whether a repair stopped half way could not be put back (restarts.whole_again told the owner): only an install, which
    checks the release out over it, makes the kit whole."""
    return os.path.exists(not_whole_path(config)) and os.path.lexists(applying_path(config))


def half_applied(config):
    """What to say of a repair the machine stopped half way, nobody at work on it; or None. The watcher or the timer has the kit put
    it back, and with neither (the factory is down) the owner's undo does."""
    import restarts
    j = read_json(applying_path(config), None)
    if not isinstance(j, dict) or not_whole(config):
        return None
    with restarts.worker(config) as free:
        return "repair %s was stopped half way, and its files are still to go back: factory repair undo %s puts them back now" % (
            j.get("repair"), j.get("repair")) if free else None


def made_whole(config):
    """An install checked the release out over a repair that could not be put back: it is off the kit, and on no record."""
    j = read_json(applying_path(config), None)
    p = read_json(proposal_path(config, j["repair"]), None) if isinstance(j, dict) and j.get("repair") else None
    if isinstance(p, dict):
        p["state"], p["why"] = "undone", "it was stopped half way, and an install put the release's files over it"
        save(config, p)
    for path in (applying_path(config), not_whole_path(config)):
        if os.path.lexists(path):
            os.remove(path)


def added_files(config, kit=KIT):
    """The files the repairs in place added to the kit, its tests most often: an install takes them out, as its release may
    bring one of the same name. One the checkout tracks is a release's own by now: an install that stopped part way."""
    out, half = [], read_json(applying_path(config), None)
    for pid in [r["proposal"] for r in repairs(config)] + ([half["repair"]] if isinstance(half, dict) and half.get("repair") else []):
        kept = read_json(os.path.join(kept_dir(config, pid), "kept.json"), None) or []
        out += [e["rel"] for e in kept if e.get("copy") is None and os.path.isfile(os.path.join(kit, e["rel"]))
                and e["rel"] not in out]
    if not out:
        return []
    r = subprocess.run(["git", "-C", kit, "ls-files", "-z", "--"] + out, capture_output=True, text=True)
    return sorted(set(out) - set(r.stdout.split("\0")))


def differences(config, kit=KIT):
    """-> (repairs in place, [unrecorded rel]): a file that differs from the release with no repair on record that
    leaves it as it reads now."""
    live = repairs(config)
    covered = {}
    for r in live:
        for f in r.get("files") or []:
            covered[f["rel"]] = f.get("sha")
    changed = changed_files(kit) or []
    unrecorded = [rel for rel in changed if covered.get(rel) is None or covered[rel] != sha(os.path.join(kit, rel))]
    return live, unrecorded


def status_lines(config, kit=KIT):
    """K4: the installed release, every repair on it, and each file that differs from it with no repair on record."""
    live, unrecorded = differences(config, kit)
    half = half_applied(config)
    out = [half] if half else []
    for r in live:
        out.append("repair %s on %s: %s (%s), %s, digest %s" % (
            r["proposal"], r.get("release"), ", ".join(f["rel"] for f in r.get("files") or []), r.get("fault"),
            stamp(r.get("at")), r.get("digest")))
    for rel in unrecorded:
        out.append("changed with no repair on record: %s" % rel)
    half = half_installed(config, kit)
    for p in filed(config):
        if p.get("state") in ("filed", "read", "undo"):
            out.append("repair %s %s: %s" % (p["id"], {
                "filed": "waits for its second reader", "read": "waits: %s" % half if half else "is the kit's to apply",
                "undo": "did not mend it: its files go back"}[p["state"]], p.get("fault")))
    try:
        causes = {c for e in tries(config) for c in e.get("causes") or []}
        for cause, n in sorted(tried(config, causes).items()):
            if n >= setting(config, "tries"):
                out.append("the kit has stopped trying %s (%d times): factory repair again \"%s\" lets it" % (cause, n, cause))
    except Refused as problem:
        out.append(str(problem))
    return out


def health(config, now=None, kit=KIT):
    """Health names every repair and every unrecorded difference, kept while it stands (floor's cause `repair`). The owner
    gets one letter for a repair older than repair.old_days: it was to last until a release carried it."""
    now = time.time() if now is None else now
    import floor
    live, unrecorded = differences(config, kit)
    old = []
    for r in live:
        floor.find(config, "kit", "the installed kit %s carries repair %s: %s (%s), applied %s, its test %s; it stands until "
                   "a release brings the fix" % (r.get("release"), r["proposal"], ", ".join(
                       f["rel"] for f in r.get("files") or []), r.get("fault"), stamp(r.get("at")),
                       ", ".join(r.get("tests") or [])),
                   now, cause={"kind": "repair", "proposal": r["proposal"]})
        if now - (r.get("at") or now) >= setting(config, "old_days") * DAY and not r.get("old_told"):
            old.append(r["proposal"])
    for rel in unrecorded:
        floor.find(config, "kit", "the installed kit's %s differs from its release, with no repair on record: a hand "
                   "change nothing recorded; factory repair status names it, a release replaces it" % rel, now,
                   cause={"kind": "repair", "file": rel})
    return old


def tell_old(config, pids, now=None):
    """The owner's letter on the repairs no release has replaced (health). Only under the worker's lock: it writes the
    record. -> lines."""
    now = time.time() if now is None else now
    rec = read_json(record_path(config), {"repairs": []})
    mine = [r for r in rec.get("repairs") or [] if r.get("proposal") in pids and r.get("state") == "applied"
            and not r.get("old_told")]
    if not mine:
        return []
    tell_owner(config, "old-repairs", "%d repair%s older than %d days" % (len(mine), "" if len(mine) == 1 else "s",
                                                                         setting(config, "old_days")),
               "A repair is temporary: it lasts until a release carries the fix, and that install takes it out. No release has "
               "yet, for:\n\n" + "\n".join("- %s, applied %s on %s: %s" % (r["proposal"], stamp(r.get("at")), r.get("release"),
                                                                       r.get("fault")) for r in mine))
    for r in mine:
        r["old_told"] = now
    write_json(record_path(config), rec)
    return ["the owner is told of %s" % ", ".join(r["proposal"] for r in mine)]


def cause_stands(config, c, kit=KIT):
    live, unrecorded = differences(config, kit)
    if c.get("proposal"):
        return any(r["proposal"] == c["proposal"] for r in live)
    return c.get("file") in unrecorded


# ---------------------------------------------------------------- the owner's question, and the command

def scout(config, what, now=None):
    """K1: the owner asks the millwright why something is broken: a letter in issues, an order on its list."""
    import fleetagent
    if not what or not what.strip():
        raise Refused("say what is broken: factory repair scout \"<what>\"")
    stems = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if len(stems) != 1:
        raise Refused("the factory has %d millwrights (needs exactly one)" % len(stems))
    body = ("The owner asks why this is broken: %s\n\nScout it as your charter's Diagnose says: reproduce it on a "
            "throwaway copy, find the cause at path:line, and report. If you see a fix, file it "
            "(`factory repair file`): the kit applies it once a second reader has passed it." % what.strip())
    path = fleetagent.file_letter(config, stems[0], "scout", "Scout: %s" % what.strip()[:60],
                                  "a reply: why it is broken, and the repair if you see one", body, next_free=True)
    return path


# ---------------------------------------------------------------- the command

def owner_only(what):
    if "CLAUDECODE" in os.environ:
        raise Refused("`factory repair %s` is the owner's alone" % what)
    reason = lib().owner_shell_refusal()
    if reason:
        raise Refused("`factory repair %s` is the owner's alone: %s" % (what, reason))


def caller_stem(config):
    try:
        stem, _ = lib().session_agent(config)
        return stem
    except Exception:
        return None


def opt(argv, name, many=False):
    vals, rest, i = [], [], 0
    while i < len(argv):
        if argv[i] == name and i + 1 < len(argv):
            vals.append(argv[i + 1])
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    return (vals if many else (vals[-1] if vals else None)), rest


USAGE = ("usage: factory repair file|read|report|tell|restart|show <repair>|status|scout \"<what>\"|undo <repair>|again "
         "<cause>")


def body(argv, ctx):
    config = lib().config()
    refuse = lib().refuse
    if not argv:
        refuse(USAGE)
    cmd, rest = argv[0], argv[1:]
    agent = "CLAUDECODE" in os.environ
    lines = []
    try:
        if cmd == "file":
            fault, rest = opt(rest, "--fault")
            diff, rest = opt(rest, "--diff")
            tests, rest = opt(rest, "--test", many=True)
            letter, rest = opt(rest, "--letter")
            if rest or not diff:
                refuse("usage: factory repair file --fault \"<one line>\" --diff <file> --test <kit path>... "
                       "[--letter <issues letter>]")
            p = file_proposal(config, fault, diff, tests, letter, by=caller_stem(config) if agent else "owner")
            lines = ["filed repair %s, digest %s: %s" % (p["id"], p["digest"], ", ".join(p["files"])),
                     "its test fails without the fix and passes with it",
                     "now send the subagent repair-reader, with its number alone: %s" % p["id"]]
        elif cmd == "read" and rest:
            wrong, rest = opt(rest, "--wrong")
            if rest and re.match(r"^p\d+$", rest[0]):
                readers_own(config, rest[0], "--nothing" in rest)
            if len(rest) == 2 and rest[1] == "--nothing" and wrong is None:
                lines = second_read(config, rest[0])
            elif len(rest) == 1 and wrong and wrong.strip():
                lines = second_read(config, rest[0], " ".join(wrong.split()))
            else:
                refuse("usage: factory repair read <repair> --nothing | --wrong \"<what>\"")
        elif cmd == "show" and len(rest) == 1:
            lines = show_lines(load(config, rest[0]))
        elif cmd == "scout" and rest:
            owner_only("scout")
            lines = ["asked the millwright: %s" % scout(config, " ".join(rest))]
        elif cmd == "report" and rest:
            seen, rest = opt(rest, "--seen")
            not_fixed, rest = "--not-fixed" in rest, [x for x in rest if x != "--not-fixed"]
            if len(rest) != 1:
                refuse("usage: factory repair report <repair> --seen \"<what the real factory showed after>\" [--not-fixed]")
            lines = report(config, rest[0], seen, caller_stem(config) if agent else lib().owner_sender(config), not_fixed)[1]
        elif cmd == "tell":
            fault, rest = opt(rest, "--fault")
            places, rest = opt(rest, "--at", many=True)
            diff, rest = opt(rest, "--diff")
            if rest:
                refuse("usage: factory repair tell --fault \"<one line>\" --at <path:line>... [--diff <file>]")
            lines = tell(config, fault, places, diff, caller_stem(config) if agent else lib().owner_sender(config))
        elif cmd == "restart" and rest:
            import restarts
            why, rest = opt(rest, "--why")
            if len(rest) != 1:
                refuse("usage: factory repair restart <agent>|monitor|watcher|factory --why \"<one line>\"")
            lines = restarts.ask(config, rest[0], why, by=caller_stem(config) if agent else "owner")
        elif cmd == "undo" and len(rest) == 1:
            owner_only("undo")
            import restarts
            with restarts.worker(config, "undo", wait=30), restarts.worker(config, wait=UNDO_SECONDS) as got:
                if not got:
                    refuse("the kit is at work on a repair or a restart (factory repair status): try again when it is done")
                after = (lambda files: restarts.after_afresh(config, files))
                half = read_json(applying_path(config), None)
                if isinstance(half, dict) and half.get("repair") == rest[0]:       # stopped half way: off, and not in line again
                    write_json(applying_path(config), dict(half, undo=True))
                    lines = recover(config, after=after)
                else:
                    lines = recover(config, after=after) + undo(config, rest[0], after=after)
        elif cmd == "again" and rest:
            owner_only("again")
            lines = again(config, " ".join(rest))
        elif cmd == "status" and not rest:
            import restarts
            lines = ["installed: %s" % release_of(config)] + (
                status_lines(config) + restarts.status_lines(config) or ["no repair, and no file differs from the release"])
        else:
            refuse(USAGE)
    except Refused as r:
        refuse(str(r))
    for line in lines:
        print(line)
