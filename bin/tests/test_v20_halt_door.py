#!/usr/bin/env python3
"""V20, the halt addendum, H2: the door. Every call that types into a session, starts one for a job, or runs the CLI
headless asks one function, halt.door, and that function says no while the factory is halted (its record,
<tools_dir>/halt/halt.json, is there; one that cannot be read halts too).

  Typists     the list of typists, found by scanning the code: each call that types into a session (tmux send-keys),
              starts one (factory-up up or restart, tmux new-session or respawn) or runs the CLI (claude -p) is in a
              function that asks the door, or is named here with why it need not; a new one with neither fails. The
              scan reads every module and shell script under bin/, hooks/, factory_mcp/ and monitor/, and finds a
              list, a command in a string (shell=True), os.system and os.popen, which("claude"), and a name bound at
              module level to any of these (the first review of #48, H-6)
  each door   the poke and its callers, the loop's tell and clear, the fresh pass, a start for a job, the planner, the
              probe, the owner's poke and "I'm here", a dashboard reply, the MCP server's poke, housekeeping coming due,
              factory-up's start for a job, and the Stop hook (which lets every turn end while halted, and files nothing)
  timers      a timer that comes due in a halt runs once after the resume, not once for each time it was missed (the
              rulings of 2026-12-10 evening, 3): the morning pass
  watcher     a halted factory's turn runs no pass: nothing typed, nothing started; the letters are still filed

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_door.py'
"""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN

# Every typist, found by the scan below: (file, function) -> what it types or starts. Each asks halt.door.
TYPISTS = {
    ("bin/fleetagent.py", "poke"): "the poke: one line into an agent's session; the door of its callers",
    ("bin/theloop.py", "tmux_send"): "the loop's tell and its clear",
    ("bin/fleetfresh.py", "say"): "the fresh pass's line asking for a handoff note",
    ("bin/fleetfresh.py", "restart"): "the fresh pass's restart",
    ("bin/floor.py", "session_start"): "a session started for a job: the planner's, an idle agent's",
    ("bin/fleetprobe.py", "run_claude"): "the subagent probe, the CLI run headless",
    ("bin/theloop.py", "loop_pass"): "v20.3 (K1): the pass settles each box first (typist.settle)",
    ("bin/factory-up", "start_one"): "an agent's session started (for a job when CLAUDE_ARGS gives one)",
    ("bin/factory-up", "start_watch"): "the watcher's session",
    ("bin/fleetkit.py", "spawn_millwright"): "the millwright started for an install's window, its job its first line",
    ("bin/fleetkit.py", "hand_closes"): "the millwright started for the issues a release closes",
    ("bin/repair.py", "start"): "v20.5: the millwright started with a repair window's order, its first prompt",
    ("bin/usagecheck.py", "type_line"): "v21.6: the usage check's one line, and the clear after it",
}
# Found by the scan, and why each need not ask.
EXEMPT = {
    ("bin/factory-up", "stop_one"): "factory down is unchanged: Escape and /exit end a session, they start no work",
    ("bin/factory-up", "start_mcp"): "the factory's MCP server is no model session; its tools ask the door to poke",
    ("bin/floor.py", "session_stop"): "factory-up close: a session ended, no work started",
    ("bin/repair.py", "stop"): "v20.5: factory-up close before the millwright is started with its order: no work started",
    ("bin/usagecheck.py", "start"): ("v21.6: factory up's usage check session, started with no prompt: it asks nothing until "
                                     "type_line types its line, which asks the door"),
    ("bin/fleetmodels.py", "restart"): ("a trial's restart (factory-up restart: Escape and /exit typed into the old "
                                        "session, then a bare start), reached only by the owner's own `factory trial`, "
                                        "`factory restart` and a trial over at `factory up`; while halted, `factory up` "
                                        "never reaches it: expire writes the model back and says a restart finishes it "
                                        "(the first review of #48, H-4)"),
    ("hooks/write_fence/hook.py", "tmux_refusal"): "the write fence reading an agent's own tmux command: it types nothing",
    ("bin/fleetwatch.py", "auth_status"): ("`claude auth status`, no model call: the alarm's reading of the login, run "
                                         "only inside the watcher's mail pass, which a halted turn does not run"),
    ("bin/statusfile.py", "installed_cli"): "v21.4: `claude --version`, no model call: whether an agent's CLI is the older",
    ("monitor/tools/factory-monitor.sh", "<script>"): ("the monitor's collector started in a tmux session of its own: no "
                                                       "model, no agent's session"),
    ("bin/monitorwatch.py", "start"): ("the monitor's collector started in a tmux session of its own, as "
                                       "factory-monitor.sh starts it: no model, no agent's session; the watcher restarts "
                                       "a stopped one halted or not (the first-day faults brief, K1)"),
    ("bin/typist.py", "_keys"): ("v20.3 (K1): the kit's one `tmux send-keys`, called only inside typist.py; the door is "
                                 "in front of send and settle, and the raw forms (line, key, shell) are named here"),
    ("factory_mcp/server.py", "_poke"): ("the explicit project form only (a project with no factory.toml is no kit "
                                        "factory and has no halt record); a factory's project goes through _kit_poke, "
                                        "which asks the door, then fleetagent.poke"),
}
# fleetagent.poke's callers, by module: each goes through poke's door. The rulings' "eight callers".
POKE_CALLERS = {"bin/floor.py", "bin/fleetkit.py", "bin/fleetruns.py", "bin/presence.py", "bin/fleetwatch.py",
                "bin/fleetagent.py", "monitor/collector/collector.py", "factory_mcp/server.py",
                "bin/repair.py"}          # v20.5: a repair window's order, poked through the poke's door


SCANNED = ("bin", "factory_mcp", "hooks", "monitor")
SKIPPED = ("tests", "test", "__pycache__", "node_modules")
NOT_SCRIPTS = (".py", ".js", ".mjs", ".md", ".json", ".css", ".html", ".png", ".svg", ".toml", ".txt", ".lock")


def walk(root):
    for top in SCANNED:
        for d, dirs, files in os.walk(os.path.join(root, top)):
            dirs[:] = [x for x in dirs if x not in SKIPPED]
            for f in sorted(files):
                yield os.path.relpath(os.path.join(d, f), root)


def python_files(root=KIT):
    """Every Python module the kit runs: bin/, factory_mcp/, hooks/ and the whole of monitor/ (its tools included), tests
    left out (the first review of #48, H-6)."""
    return [rel for rel in walk(root) if rel.endswith(".py")]


def shell_files(root=KIT):
    """Every shell script the kit runs: a file whose first line names sh or bash, or one named *.sh or *.sh.in (H-6)."""
    out = []
    for rel in walk(root):
        if rel.endswith(NOT_SCRIPTS):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as h:
                first = h.readline()
        except (OSError, UnicodeDecodeError):
            continue
        if rel.endswith((".sh", ".sh.in")) or (first.startswith("#!") and re.search(r"\b(ba)?sh\b", first)):
            out.append(rel)
    return out


def constants(node):
    return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def own_nodes(fn):
    """The nodes of a function's own body, not of a function defined inside it (that one is judged on its own)."""
    todo = list(ast.iter_child_nodes(fn))
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        yield n
        todo.extend(ast.iter_child_nodes(n))


TMUX_TYPES = ("send-keys", "new-session", "respawn-pane", "respawn-window")
# a command in one string, as a shell runs it: tmux typing or starting, or the CLI run headless
COMMAND_TEXT = re.compile(r"\btmux(?:\s+-[A-Za-z]+(?:\s+[^\s-]\S*)?)*\s+(send-keys|new-session|respawn-pane|"
                          r"respawn-window)\b|(?:^|[\s/'\"])claude\s+(?:-p|--print)\b")
SHELL_RUNS = {("os", "system"), ("os", "popen")}
TYPIST_CALLS = ("send", "settle", "line", "shell", "key", "enter", "empty")   # v20.3 (K1): the one sender's typing


def docstrings(tree):
    """The ids of every docstring's node: words about typing are not typing."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                out.add(id(first.value))
    return out


def finds_claude(n):
    """A call to which("claude") (shutil.which, or which imported by name)."""
    return (isinstance(n, ast.Call) and ast.unparse(n.func).split(".")[-1] == "which" and
            any(isinstance(a, ast.Constant) and a.value == "claude" for a in n.args))


def typing_nodes(nodes, typed_names=(), skip=()):
    """What among these nodes types into a session, starts one, or runs the CLI: [why]. typed_names: the module's names
    bound to a typist's words (a list or a command built at module level); skip: the docstrings."""
    out = []
    for n in nodes:
        if isinstance(n, (ast.List, ast.Tuple)):
            words = [e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            for w in TMUX_TYPES:
                if w in words:
                    out.append("tmux " + w)
            if "claude" in words or any(finds_claude(e) for e in n.elts):
                out.append("the CLI run")
            if any(isinstance(e, ast.Call) and "factory-up" in constants(e) for e in n.elts) and (
                    "up" in words or "restart" in words or "down" in words or "close" in words):
                out.append("factory-up")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and COMMAND_TEXT.search(n.value):
            out.append("a command in a string (%s)" % COMMAND_TEXT.search(n.value).group(0).strip(" /'\"\n")[:40])
        elif finds_claude(n):
            out.append("the CLI found by which()")
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
              and n.func.value.id == "typist" and n.func.attr in TYPIST_CALLS):
            out.append("typist.%s, the one sender" % n.func.attr)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and (
                (n.func.value.id, n.func.attr) in SHELL_RUNS):
            out.append("%s.%s: a shell runs text the scan cannot read" % (n.func.value.id, n.func.attr))
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in typed_names:
            out.append("%s, built at module level" % n.id)
    return sorted(set(out))


def typing_calls(fn, typed_names=(), skip=()):
    """What in this function types into a session, starts one, or runs the CLI: [why]."""
    return typing_nodes(own_nodes(fn), typed_names, skip)


def asks_door(fn):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "door"
               and isinstance(n.func.value, ast.Name) and n.func.value.id == "halt" for n in own_nodes(fn))


def module_nodes(tree):
    """The module's own nodes, outside every function and class body's functions."""
    return list(own_nodes(tree))


def scan_python(rel, text):
    """{(rel, function): ([why], asks the door)} for one module's text. A name bound at module level to a typist's words
    makes each function that reads it a typist; what types at module level itself is (rel, "<module>")."""
    out = {}
    tree = ast.parse(text)
    skip = docstrings(tree)
    typed_names = set()
    for n in tree.body:
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) and n.value else []
        if targets and typing_nodes(ast.walk(n.value), skip=skip):
            typed_names |= {t.id for t in targets if isinstance(t, ast.Name)}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            calls = typing_calls(fn, typed_names, skip)
            if calls:
                out[(rel, fn.name)] = (calls, asks_door(fn))
    used = {n.id for fn in ast.walk(tree) if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
            for n in own_nodes(fn) if isinstance(n, ast.Name)}
    top = [n for n in module_nodes(tree) if not (isinstance(n, ast.Name) and n.id in typed_names)]
    at_top = typing_nodes(top, skip=skip)
    unread = sorted(typed_names - used)
    if at_top and (unread or not typed_names):
        out[(rel, "<module>")] = (at_top, False)
    return out


SHELL_TYPING = re.compile(r"\b(send-keys|new-session|respawn-pane|respawn-window|typist\.py)\b|(?:^|[\s/'\"])claude\s+(?:-p|--print)\b")


def scan_shell(rel, text):
    """{(rel, function): ([why], asks the door)} for one shell script's text: each function, and what is outside every
    function as (rel, "<script>"). A comment is no typing; the door is halt_door, or `halt.py door`."""
    out = {}
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    text = "\n".join(lines) + "\n"
    rest = text
    for m in re.finditer(r"^(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{\n(.*?)^\}", text, re.S | re.M):
        body = m.group(2)
        calls = sorted({x.group(0).strip(" /'\"\n") for x in SHELL_TYPING.finditer(body)})
        if calls:
            out[(rel, m.group(1))] = (calls, "halt_door" in body or "halt.py door" in body)
        rest = rest.replace(m.group(0), "", 1)
    calls = sorted({x.group(0).strip(" /'\"\n") for x in SHELL_TYPING.finditer(rest)})
    if calls:
        out[(rel, "<script>")] = (calls, "halt_door" in rest or "halt.py door" in rest)
    return out


def found_python(root=KIT):
    out = {}
    for rel in python_files(root):
        with open(os.path.join(root, rel), encoding="utf-8") as h:
            out.update(scan_python(rel, h.read()))
    return out


def found_shell(root=KIT):
    out = {}
    for rel in shell_files(root):
        with open(os.path.join(root, rel), encoding="utf-8") as h:
            out.update(scan_shell(rel, h.read()))
    return out


def poke_callers():
    out = set()
    for rel in python_files():
        with open(os.path.join(KIT, rel), encoding="utf-8") as h:
            text = h.read()
        if re.search(r"fleetagent\"?\)?\.poke\(", text) or (rel == "bin/fleetagent.py" and
                                                                 re.search(r"[^\w.]poke\(config", text)):
            out.add(rel)
    return out


# New typists without the door, one form each, as the first review of #48 put them into a scratch copy (H-6).
PYTHON_TYPISTS = {
    "a list, no door": ("def tell_new(config, stem):\n    import subprocess\n"
                        "    subprocess.run(['tmux', 'send-keys', '-t', stem, '-l', 'go'])\n"),
    "a string run with shell=True": ("def tell_new(config, stem):\n    import subprocess\n"
                                     "    subprocess.run('tmux send-keys -t %s go Enter' % stem, shell=True)\n"),
    "os.system": ("def tell_new(config, stem):\n    import os\n"
                  "    os.system('tmux send-keys -t ' + stem + ' go Enter')\n"),
    "a list built at module level": ("KEYS = ['tmux', 'send-keys']\n\n\ndef tell_new(config, stem):\n"
                                     "    import subprocess\n    subprocess.run(KEYS + ['-t', stem, 'go'])\n"),
    "the CLI, no door": "def tell_new(config, stem):\n    import subprocess\n    subprocess.run(['claude', '-p', 'hi'])\n",
    "the CLI found by which()": ("def tell_new(config, stem):\n    import subprocess, shutil\n"
                                 "    subprocess.run([shutil.which('claude'), '-p', 'hi'])\n"),
    "the CLI's path kept in a name": ("def tell_new(config, stem):\n    import subprocess, shutil\n"
                                      "    exe = shutil.which('claude')\n    subprocess.run([exe, '-p', 'hi'])\n"),
    "tmux respawn-pane with the CLI in a string": (
        "def tell_new(config, stem):\n    import subprocess\n"
        "    subprocess.run(['tmux', 'respawn-pane', '-k', '-t', stem, 'claude -p hi'])\n"),
    "a module-level string run by os.popen": ("TELL = 'tmux send-keys -t %s go Enter'\n\n\ndef tell_new(config, stem):\n"
                                              "    import os\n    os.popen(TELL % stem)\n"),
    "a shell run of text the scan cannot read": ("def tell_new(config, stem):\n    import os\n"
                                                 "    os.system(config.get('tell'))\n"),
}
SHELL_TYPISTS = {
    "a new function in factory-up": ("bin/factory-up", 'tell_new() {\n  tmux send-keys -t "$1:" go C-m\n}\n',
                                     ("bin/factory-up", "tell_new")),
    "a script with no function": ("bin/factory-tell", '#!/bin/sh\ntmux send-keys -t "$1:" go C-m\n',
                                  ("bin/factory-tell", "<script>")),
    "respawn-pane in a script": ("hooks/x/run.sh", '#!/bin/sh\ntmux respawn-pane -k -t "$1" "claude -p hi"\n',
                                 ("hooks/x/run.sh", "<script>")),
    "the CLI headless in a function": ("bin/factory-up", 'ask() {\n  claude -p "$1"\n}\n', ("bin/factory-up", "ask")),
}


class Typists(unittest.TestCase):
    def test_every_typist_asks_the_door_or_is_named_with_why_not(self):
        found = {**found_python(), **found_shell()}
        unnamed = sorted("%s %s (%s)" % (f, fn, ", ".join(c)) for (f, fn), (c, _) in found.items()
                         if (f, fn) not in TYPISTS and (f, fn) not in EXEMPT)
        self.assertEqual(unnamed, [], "a new typist: make it ask halt.door, and name it in TYPISTS")
        no_door = sorted("%s %s" % k for k in TYPISTS if k in found and not found[k][1])
        self.assertEqual(no_door, [], "a typist that does not ask halt.door")

    def test_each_named_typist_is_still_there(self):
        found = {**found_python(), **found_shell()}
        self.assertEqual(sorted("%s %s" % k for k in list(TYPISTS) + list(EXEMPT) if k not in found), [])

    def test_the_scan_finds_a_new_typist_without_the_door(self):
        tree = ast.parse("def tell(config, stem):\n    subprocess.run(['tmux', 'send-keys', '-t', stem, 'go'])\n")
        fn = tree.body[0]
        self.assertEqual((typing_calls(fn), asks_door(fn)), (["tmux send-keys"], False))
        tree = ast.parse("def tell(config, stem):\n    if halt.door(config):\n        return\n"
                         "    subprocess.run(['tmux', 'send-keys', '-t', stem, 'go'])\n")
        self.assertTrue(asks_door(tree.body[0]))

    def test_each_form_of_a_new_typist_is_found(self):
        """The first review of #48 (H-6): the forms the scan missed, each a new typist without the door; and the ones it
        found before, kept."""
        for label, text in sorted(PYTHON_TYPISTS.items()):
            with self.subTest(form=label):
                got = scan_python("bin/fleetmodels.py", text)
                self.assertIn(("bin/fleetmodels.py", "tell_new"), got, "%s: not found by the scan" % label)
                self.assertFalse(got[("bin/fleetmodels.py", "tell_new")][1], "%s: it asks no door" % label)
        got = scan_python("bin/fleetmodels.py", "def tell_new(config, stem):\n    if halt.door(config):\n        return\n"
                          "    os.system('tmux send-keys -t ' + stem + ' go Enter')\n")
        self.assertTrue(got[("bin/fleetmodels.py", "tell_new")][1], "the door asked first")

    def test_a_shell_function_or_a_script_with_no_function_is_found(self):
        for label, (rel, text, key) in sorted(SHELL_TYPISTS.items()):
            with self.subTest(form=label):
                got = scan_shell(rel, text)
                self.assertIn(key, got, "%s: not found by the scan" % label)
                self.assertFalse(got[key][1])

    def test_every_script_and_module_in_the_kit_is_scanned(self):
        """A new shell script in bin/ or hooks/, and a module in monitor/tools, are in what the scan reads."""
        import shutil
        import tempfile
        root = tempfile.mkdtemp(prefix="typist_scan_")
        self.addCleanup(shutil.rmtree, root, True)
        for rel, text in (("bin/factory-tell", "#!/bin/sh\ntmux send-keys -t \"$1:\" go C-m\n"),
                          ("hooks/tell/tell.sh", "#!/usr/bin/env bash\ntmux send-keys -t \"$1:\" go C-m\n"),
                          ("monitor/tools/serve_more.py", PYTHON_TYPISTS["a list, no door"]),
                          ("bin/factory-up", "#!/usr/bin/env bash\nhalt_door() {\n  :\n}\n")):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w") as h:
                h.write(text)
        found = {**found_python(root), **found_shell(root)}
        for key in (("bin/factory-tell", "<script>"), ("hooks/tell/tell.sh", "<script>"),
                    ("monitor/tools/serve_more.py", "tell_new")):
            self.assertIn(key, found)

    def test_the_pokes_eight_callers_go_through_its_door(self):
        self.assertEqual(sorted(poke_callers()), sorted(POKE_CALLERS),
                         "a new caller of fleetagent.poke: name it here (it goes through poke's door)")
        self.assertTrue(found_python()[("bin/fleetagent.py", "poke")][1])


class Halted(Wd.Watched):
    """The loop's fixture through the watcher, with the halt's record written as `factory halt` writes it. The test plays
    the owner's own shell: CLAUDECODE is not in its environment, as halt.halt_factory and halt.resume_factory refuse an
    agent's session themselves (the first review of #48, H-1); a subprocess that plays an agent sets it again."""

    def setUp(self):
        super().setUp()
        saved = os.environ.pop("CLAUDECODE", None)
        if saved is not None:
            self.addCleanup(os.environ.__setitem__, "CLAUDECODE", saved)

    def halt(self, at=NOW, why=None, text=None):
        import halt
        config = self.config()
        os.makedirs(halt.folder(config), exist_ok=True)
        with open(halt.path(config), "w") as h:
            h.write(text if text is not None else json.dumps({"since": halt.iso(at), "why": why, "now": False}))

    def resume(self):
        import halt
        os.remove(halt.path(self.config()))

    def tmux_calls(self):
        try:
            with open(self.tmux_log) as h:
                return [json.loads(raw) for raw in h]
        except OSError:
            return []

    def keys_sent(self):
        return [a for a in self.tmux_calls() if a[:1] == ["send-keys"]]


class Door(Halted):
    def test_not_halted_the_door_is_open(self):
        import halt
        self.assertIsNone(halt.door(self.config()))

    def test_halted_the_door_says_since_when(self):
        import halt
        self.halt(NOW - 3600, why="the factory is idle")
        said = halt.door(self.config())
        self.assertIn("halted since %s" % halt.clock(self.config(), NOW - 3600), said)
        self.assertIn("the factory is idle", said)
        self.assertIn("factory resume", said)

    def test_a_record_that_cannot_be_read_halts(self):
        import halt
        for text in ("not json", "[]", '{"since": "noon", "why": null, "now": false}',
                     '{"since": "2026-12-10T12:00:00Z", "why": 3, "now": false}',
                     '{"since": "2026-12-10T12:00:00Z", "why": null}'):
            self.halt(text=text)
            said = halt.door(self.config())
            self.assertIsNotNone(said, text)
            self.assertIn("held as halted", said)

    def test_the_door_from_the_shell(self):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        r = subprocess.run([sys.executable, os.path.join(BIN, "halt.py"), "door"], capture_output=True, text=True,
                           env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.halt()
        r = subprocess.run([sys.executable, os.path.join(BIN, "halt.py"), "door"], capture_output=True, text=True,
                           env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("halted since", r.stdout)
        r = subprocess.run([sys.executable, os.path.join(BIN, "halt.py"), "door"], capture_output=True, text=True,
                           env=dict(env, FACTORY_TOML=os.path.join(self.root, "none.toml")))
        self.assertEqual(r.returncode, 1, "settings it cannot read: it cannot say the factory may type")


class Poke(Halted):
    def setUp(self):
        super().setUp()
        with open(self.tmux_up, "w") as h:
            h.write("\n".join(self.config().session(s) for s in sorted(self.up)) + "\n")

    def test_the_poke_types_nothing_and_says_halted(self):
        import fleetagent
        self.assertTrue(fleetagent.poke(self.config(), "readers", None, "x.md").startswith("poked"), "the control")
        n = len(self.keys_sent())
        self.halt()
        said = fleetagent.poke(self.config(), "readers", None, "x.md")
        self.assertIn("not poked", said)
        self.assertIn("halted since", said)
        self.assertEqual(len(self.keys_sent()), n)

    def test_a_letter_is_still_filed_and_waits(self):
        import fleetagent
        self.halt()
        config = self.config()
        path = fleetagent.file_letter(config, "readers", "a-result", "A run's result", "awareness, no action", "Done.",
                                      next_free=True, sender="factory")
        self.assertTrue(os.path.exists(path))
        self.assertIn("halted since", fleetagent.poke(config, "readers", None, path))
        self.assertEqual(self.keys_sent(), [])

    def test_the_loops_tell_types_nothing(self):
        import theloop
        self.halt()
        theloop.tmux_send(self.config(), "readers", "/clear")
        self.assertEqual(self.keys_sent(), [])

    def test_the_fresh_pass_types_and_restarts_nothing(self):
        import fleetfresh
        self.halt()
        config = self.config()
        fleetfresh.say(config, "readers", "Write your handoff note now")
        self.assertEqual(self.keys_sent(), [])
        ran = []
        old = subprocess.run
        subprocess.run = lambda *a, **k: ran.append(a) or old(["true"])
        try:
            fleetfresh.restart(config, "readers")
        finally:
            subprocess.run = old
        self.assertEqual(ran, [])
        self.assertEqual(fleetfresh.pass_once(config, NOW, lanes={}), [("*", "not: " + __import__("halt").door(config))])

    def test_a_start_for_a_job_starts_nothing(self):
        import floor
        import importlib
        importlib.reload(floor)            # the real session_start, not the fixture's stand-in
        self.halt()
        ran = []
        old = subprocess.run
        subprocess.run = lambda *a, **k: ran.append(a) or old(["true"])
        try:
            floor.session_start(self.config(), "planner", "The kit started you for spec@abc.")
        finally:
            subprocess.run = old
        self.assertEqual(ran, [])

    def test_the_owners_poke_and_im_here_type_nothing_his_poke_anyway_included(self):
        import presence
        self.halt()
        config = self.config()
        typed = []
        for anyway in (False, True):
            with self.assertRaises(presence.Refused) as caught:
                presence.poke_agent(config, "readers", NOW, anyway=anyway, gate_shut=lambda: True,
                                    poke=lambda s, line: typed.append(s))
            self.assertIn("halted since", str(caught.exception))
        with self.assertRaises(presence.Refused) as caught:
            presence.here(config, 30, NOW, gate_shut=lambda: False, poke=lambda s, line: typed.append(s))
        self.assertIn("halted since", str(caught.exception))
        self.assertEqual(typed, [])
        self.assertEqual(presence.read(config), {}, "no window opened")

    def test_a_dashboard_reply_types_nothing(self):
        sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
        spec = importlib.util.spec_from_file_location("collector_halt", os.path.join(KIT, "monitor", "collector",
                                                                                     "collector.py"))
        collector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(collector)
        self.halt()
        said = collector.reply_poke_of(self.config())("readers", "x.md")
        self.assertIn("halted since", said)
        self.assertEqual(self.keys_sent(), [])

    def test_the_mcp_servers_poke_types_nothing(self):
        if "mcp" not in sys.modules and importlib.util.find_spec("mcp") is None:   # its own stand-in (package 22)
            sys.path.insert(0, os.path.join(KIT, "tests"))
            import test_factory_mcp
            test_factory_mcp.stub_mcp()
        spec = importlib.util.spec_from_file_location("factory_mcp_halt", os.path.join(KIT, "factory_mcp", "server.py"))
        server = importlib.util.module_from_spec(spec)
        sys.modules["factory_mcp_halt"] = server
        self.addCleanup(sys.modules.pop, "factory_mcp_halt", None)
        saved = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.toml
        try:
            spec.loader.exec_module(server)
        finally:
            if saved is None:
                os.environ.pop("FACTORY_TOML", None)
            else:
                os.environ["FACTORY_TOML"] = saved
        from pathlib import Path
        p = server.Project(name="toy", root=Path(self.config().correspondence), senders=["*"], factory=self.toml)
        self.assertTrue(server._poke(p, "readers", "New mail: x.md").startswith("poked"), "the control")
        n = len(self.keys_sent())
        self.halt()
        server._FACTORIES.clear()
        said = server._poke(p, "readers", "New mail: x.md")
        self.assertIn("halted since", said)
        self.assertEqual(len(self.keys_sent()), n)

    def test_the_probe_refuses_and_runs_no_cli(self):
        import fleetprobe
        self.halt()
        ran, said = [], []
        code = fleetprobe.probe(self.config(), ["--yes"], run=lambda *a: ran.append(a), now=NOW, say=said.append)
        self.assertEqual(code, 2)
        self.assertEqual(ran, [])
        self.assertIn("halted since", said[-1])
        with self.assertRaises(Exception) as caught:
            fleetprobe.run_claude(self.config(), "builders", "trade", "housekeeper")
        self.assertIn("halted since", str(caught.exception))

    def test_housekeeping_coming_due_starts_no_housekeeper(self):
        import housekeep
        self.halt()
        repo, why = housekeep.start(self.config(), "readers", NOW)
        self.assertIsNone(repo)
        self.assertIn("halted since", why)


class Watcher(Halted):
    def test_a_halted_turn_runs_no_pass_and_types_nothing(self):
        self.turn(NOW)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.halt(NOW + MIN)
        got = self.turn(NOW + 2 * MIN)
        self.assertEqual(list(got), ["halt"])
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        for k in range(3, 40):
            self.turn(NOW + k * MIN)
        self.assertEqual(self.keys_sent(), [])
        self.assertEqual(self.launched, [])

    def test_the_control_the_same_turns_unhalted_type(self):
        self.turn(NOW)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW + 2 * MIN)
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        for k in range(3, 40):
            self.turn(NOW + k * MIN)
        self.assertTrue(self.typed_to("readers"))

    def test_the_loop_called_alone_types_nothing(self):
        import theloop
        self.halt()
        typed = []
        got = theloop.loop_pass(self.config(), NOW, send=lambda s, k: typed.append(k), running=lambda s: True,
                                lanes={})
        self.assertEqual(typed, [])
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0][1].startswith("not: the factory is halted"))

    def test_the_watch_once_runs_no_pass(self):
        self.halt()
        env = dict(os.environ, FACTORY_TOML=self.toml)
        r = subprocess.run([sys.executable, os.path.join(BIN, "factory"), "watch", "--once"], capture_output=True,
                           text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("halted since", r.stdout)
        self.assertEqual(self.keys_sent(), [])


class Timers(Halted):
    """The rulings of 2026-12-10 evening (3): a timer that comes due in a halt waits, and runs once after the resume."""

    CONFIG_EXTRA = '\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n'

    def setUp(self):
        super().setUp()
        self.write_config(Wd.CONFIG + self.CONFIG_EXTRA)
        os.makedirs(os.path.join(self.root, "wright"), exist_ok=True)
        issues = os.path.join(self.config().correspondence, "issues")
        os.makedirs(issues, exist_ok=True)
        with open(os.path.join(issues, "2026-11-20-builders-a-fault.md"), "w") as h:
            h.write("**From:** builders\n**To:** issues\n**Asking for:** a fix in your repo\n\nA fault.\n")
        self.up = self.up | {"wright"}

    def morning_lines(self):
        return [k for k in self.typed_to("wright") if k.startswith("issues:")]

    def test_the_morning_pass_due_in_a_three_day_halt_runs_once_after_it(self):
        day = 86400
        self.halt(NOW)
        for k in range(0, 3 * 24):                         # three days of turns, every hour
            self.turn(NOW + k * 3600)
        self.assertEqual(self.morning_lines(), [])
        self.resume()
        for k in range(3 * 24 * 6, 3 * 24 * 6 + 12):       # two hours after the resume
            self.turn(NOW + k * 600)
        after = len(self.morning_lines())
        self.assertEqual(after, 1, "once after the resume, not once a missed morning")
        start = NOW + 3 * day
        for k in range(0, 24):
            self.turn(start + 7200 + k * 3600)
        self.assertEqual(len(self.morning_lines()), after + 1, "and the next morning as ever")


class StopHook(unittest.TestCase):
    """The Stop hook never blocks a stop while halted, and files nothing, as it does for a shut gate."""

    def test_mail_waiting_and_halted_the_turn_ends(self):
        sys.path.insert(0, os.path.join(KIT, "hooks", "drain_inbox", "tests"))
        import test_drain_inbox as T
        import tempfile
        sb = tempfile.mkdtemp(prefix="halt_drain_")
        self.addCleanup(__import__("shutil").rmtree, sb, True)
        f = T.Factory(sb, T.reading(10))
        code, _ = f.run()
        self.assertEqual(code, 2, "the control: mail waiting blocks the stop")
        f2 = T.Factory(sb, T.reading(10))
        record = os.path.join(f2.root, "tools", "halt", "halt.json")
        os.makedirs(os.path.dirname(record))
        with open(record, "w") as h:
            h.write(json.dumps({"since": "2026-12-10T12:00:00Z", "why": None, "now": False}))
        before = f2.snapshot()
        code, err = f2.run()
        self.assertEqual(code, 0, err)
        self.assertIn("halted", err)
        self.assertEqual(f2.snapshot(), before, "nothing filed")
        with open(record, "w") as h:
            h.write("not a record")
        self.assertEqual(f2.run(session="s2")[0], 0, "a record that cannot be read halts too")

    def test_the_hooks_record_is_the_halts(self):
        sys.path.insert(0, os.path.join(KIT, "hooks", "drain_inbox"))
        import drain_settings
        import halt
        w = Halted("run")
        w.setUp()
        try:
            config = w.config()
            self.assertEqual(drain_settings.settings(config, "readers")["HALT_RECORD"], halt.path(config))
        finally:
            w.doCleanups()


class FactoryUp(unittest.TestCase):
    """factory-up: a start for a job is refused while halted; a bare start types nothing and says halted."""

    def test_a_start_for_a_job_is_refused_and_a_bare_start_says_halted(self):
        import test_factory_up as U

        class Box(U.Sandbox):
            def runTest(self):
                pass
        box = Box()
        box.setUp()
        self.addCleanup(box.doCleanups)
        box.make_env("toy_builders")
        import factory_config
        import halt
        record = halt.path(factory_config.load(box.toml))
        os.makedirs(os.path.dirname(record))
        with open(record, "w") as h:
            h.write(json.dumps({"since": "2026-12-10T12:00:00Z", "why": None, "now": False}))
        code, out, err = box.run_up("up", "planner", CLAUDE_ARGS="'The kit started you for orders@clock-t2.'")
        self.assertNotEqual(code, 0)
        self.assertIn("halted since", out + err)
        self.assertNotIn("toy-planner", box.sessions())
        code, out, err = box.run_up("up", "store")
        self.assertEqual(code, 0, err)
        self.assertIn("toy-store", box.sessions())
        self.assertIn("halted since", out + err)
        self.assertIn("store", box.launched(), "started, with no line typed into it")


if __name__ == "__main__":
    unittest.main()
