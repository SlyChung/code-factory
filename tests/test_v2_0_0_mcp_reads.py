#!/usr/bin/env python3
"""v2.0.0 (part 5, K5): the factory's MCP server only reads. Every tool it registers is named here and run against a toy
factory with everything in it that a tool could write to; the whole tree, but the server's own record of its calls, is
the same after each. A tool added without a call here fails. The name a client shows is `<project> factory`.

    python3 -m unittest discover -s tests -p 'test_v2_0_0_mcp_reads.py'
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(REPO, "factory_mcp", "server.py")
NOW = 1796040000
TOML = """[project]
name = "Toyworks"
root = "%s"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[mcp]
file_roots = { notes = "%s/notes" }

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "trade"
dir = "builders"
"""
LETTER = "**From:** keeper\n**To:** owner\n**Date:** 2026-12-01 10:00 +00:00\n**Subject:** A bell\n**Asking for:** a decision\n\nTwo clocks.\n"
P = {"project": "toyworks"}
# Every tool, and the calls made to it. A tool the server gains gets its row, and is run.
CALLS = {
    "list_projects": [{}],
    "list_mailboxes": [P],
    "list_mail": [dict(P, mailbox="owner", include_handled=True)],
    "read_letter": [dict(P, mailbox="owner", name="2026-12-01-keeper-a-bell.md")],
    "vault_list": [P], "vault_read": [dict(P, note="Specs/Clock.md")], "vault_search": [dict(P, query="clock")],
    "files_list": [dict(P, root="notes")], "files_read": [dict(P, root="notes", path="a.md")],
    "files_search": [dict(P, root="notes", query="tick")],
    "goal": [dict(P, goal="p1-clock1")], "plan": [dict(P, goal="p1-clock1")],
    "unplanned": [P, dict(P, phase="1", closed=True)], "questions": [P, dict(P, goal="p1-clock1")],
}
FIGURES = ("status", "usage", "efficiency", "agents", "mail_flow", "tasks", "orders", "gaps", "phases", "order_cost", "resolution",
           "runs", "times", "series")
WRITERS = ("send_letter", "handled", "rule", "propose")

# run in a process of its own, with the stand-in for the `mcp` package: each registered tool called, the tree read between
DRIVE = """
import hashlib, importlib.util, json, os, sys
sys.path.insert(0, sys.argv[1])
import test_factory_mcp as T
T.stub_mcp()
made = {}
import mcp.server.mcpserver as real
class Server:
    def __init__(self, *a, **kw): made["name"], made["kw"] = a, {k: v for k, v in kw.items() if isinstance(v, str)}
    def tool(self):
        def keep(f):
            made.setdefault("tools", {})[f.__name__] = f
            return f
        return keep
real.MCPServer = Server
spec = importlib.util.spec_from_file_location("factory_mcp_server", sys.argv[2])
m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m)
root, calls = sys.argv[3], json.loads(sys.argv[4])
def tree():
    out = {}
    for d, dirs, names in os.walk(root):
        dirs.sort()
        out[os.path.relpath(d, root)] = "dir"
        for n in names:
            p = os.path.join(d, n)
            if os.path.relpath(p, root) != os.path.join("_tools", "mcp", "calls.jsonl"):
                with open(p, "rb") as h: out[os.path.relpath(p, root)] = "%s %s" % (hashlib.sha256(h.read()).hexdigest(), os.stat(p).st_mtime_ns)
    out.pop(os.path.join("_tools", "mcp"), None)          # the folder of the server's own record
    return out
said = {}
for name, f in sorted(made["tools"].items()):
    for args in calls.get(name, [{"project": "toyworks"}]):
        before = tree()
        try: f(**args); how = "answered"
        except Exception as e: how = "%s: %s" % (type(e).__name__, e)
        now = tree()
        said.setdefault(name, []).append([how, sorted(k for k in set(before) | set(now) if before.get(k) != now.get(k))])
print(json.dumps({"tools": sorted(made["tools"]), "said": said, "name": made["name"], "kw": made["kw"]}))
"""


class OnlyReads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.realpath(tempfile.mkdtemp(prefix="mcp-reads-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        root = cls.root = os.path.join(cls.tmp, "toyworks")
        for d in ("mail/owner/handled", "mail/keeper/handled", "mail/builders/handled", "mail/claude_design/handled",
                  "vault/Specs", "vault/Questions/p1-clock1", "vault/Decisions", "notes", "builders", "_tools/monitor"):
            os.makedirs(os.path.join(root, d))
        for rel, text in (("factory.toml", TOML % (root, root)), ("mail/owner/2026-12-01-keeper-a-bell.md", LETTER),
                          ("vault/Specs/Clock.md", "# Clock\n\n## The clock ticks\nstate:: planned ^clock-ticks\n\nThe clock ticks.\n"),
                          ("vault/Questions/p1-clock1/Which clock.md", "---\ntype: question\n---\n\n# Which clock\n\ndefault:: the tick\n"),
                          ("notes/a.md", "tick\n")):
            with open(os.path.join(root, rel), "w") as h:
                h.write(text)
        fill = ("import sys; sys.path[:0] = [%r, %r]; import board; v = %r; n = %d\n"
                "board.convert(v, now=n)\n"
                "board.add_goal(v, 'p1-clock1', 'The clock', who='keeper', now=n, phase='1')\n"
                "board.add_task(v, 'p1-t1-builders', 'p1-clock1', 'The tick', who='keeper', now=n, component='store')\n"
                "g = board.gap(v, ['add', '1', 'task', 'a hole'], who='keeper', now=n)\n"
                "board.gap(v, ['escalate', g, '--why', 'his'], who='keeper', now=n)\n"
                % (os.path.join(REPO, "bin"), os.path.join(REPO, "hooks"), os.path.join(root, "vault"), NOW))
        subprocess.run([sys.executable, "-c", fill], check=True, capture_output=True, text=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MAILROOM", "FACTORY"))}
        env["FACTORY_TOML"] = os.path.join(root, "factory.toml")
        r = subprocess.run([sys.executable, "-c", DRIVE, os.path.join(REPO, "tests"), SERVER, root, json.dumps(CALLS)],
                           capture_output=True, text=True, env=env, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.got = json.loads(r.stdout.splitlines()[-1])

    def test_every_tool_is_named_here(self):
        self.assertEqual(self.got["tools"], sorted(set(CALLS) | set(FIGURES)), "a tool the server gained: give it its call above")
        self.assertEqual([w for w in WRITERS if w in self.got["tools"]], [])

    def test_no_tool_changes_a_file(self):
        for name, calls in sorted(self.got["said"].items()):
            for how, changed in calls:
                with self.subTest(tool=name):
                    self.assertEqual(changed, [])
                    if name in CALLS:
                        self.assertEqual(how, "answered", "the tool ran to its end, so what it would write was written")

    def test_the_name_a_client_shows(self):
        self.assertEqual(self.got["name"], ["Toyworks factory"])
        self.assertEqual(self.got["kw"]["title"], "Toyworks factory")
        self.assertTrue(self.got["kw"]["instructions"].startswith(
            "Toyworks factory: this server reads one code factory, and only reads it."), self.got["kw"]["instructions"][:90])
        self.assertIn("a delivery on the owner's tracker", self.got["kw"]["instructions"])

    def test_no_module_of_the_server_opens_a_file_to_write(self):
        import ast
        found = []
        for name in sorted(os.listdir(os.path.dirname(SERVER))):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(os.path.dirname(SERVER), name), encoding="utf-8") as h:
                tree = ast.parse(h.read())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                called = getattr(node.func, "attr", getattr(node.func, "id", ""))
                modes = [a.value for a in list(node.args) + [k.value for k in node.keywords if k.arg == "mode"]
                         if isinstance(a, ast.Constant) and isinstance(a.value, str) and set(a.value) <= set("rwaxbt+") and a.value]
                if called in ("write_text", "write_bytes", "unlink", "rename", "replace_file", "mkdir", "makedirs", "rmtree",
                              "Popen", "poke") or called == "open" and any(set(m) & set("wax+") for m in modes):
                    found.append("%s:%d %s" % (name, node.lineno, called))
        self.assertEqual(found, [])

    def test_the_real_package_shows_the_name(self):
        stub = getattr(sys.modules.get("mcp"), "IS_STUB", False)            # another test's stand-in, in this process
        if subprocess.run([sys.executable, "-c", "import mcp"], capture_output=True).returncode if stub \
                else importlib.util.find_spec("mcp") is None:
            self.skipTest("the `mcp` package is not installed for this interpreter")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MAILROOM", "FACTORY"))}
        env["FACTORY_TOML"] = os.path.join(self.root, "factory.toml")
        code = ("import importlib.util, sys, asyncio, json\n"
                "s = importlib.util.spec_from_file_location('srv', %r); m = importlib.util.module_from_spec(s); sys.modules['srv'] = m\n"
                "s.loader.exec_module(m)\n"
                "print(json.dumps([m.mcp.name, m.mcp.title, sorted(t.name for t in asyncio.run(m.mcp.list_tools()))]))" % SERVER)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        name, title, tools = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual((name, title, tools), ("Toyworks factory", "Toyworks factory", self.got["tools"]))


if __name__ == "__main__":
    unittest.main()
