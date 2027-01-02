"""Tests for factory_mcp/server.py (the mailroom until v18.7): its settings (a factory.toml project, the explicit form) and what it
reads. That it only reads is tests/test_v2_0_0_mcp_reads.py's.

The `mcp` package is replaced by a stand-in before the module loads, so these need only the standard library. Each
test loads a fresh copy of the module against a throwaway mailroom.json and factory tree.
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
import unittest.mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAILROOM = os.path.join(REPO, "factory_mcp", "server.py")


def stub_mcp():
    """Stand-ins for the three mcp imports: a server whose tool() decorator returns the function unchanged."""
    if "mcp.server.mcpserver" in sys.modules and getattr(sys.modules["mcp"], "IS_STUB", False):
        return
    mcp = types.ModuleType("mcp")
    mcp.IS_STUB = True
    server = types.ModuleType("mcp.server")
    mcpserver = types.ModuleType("mcp.server.mcpserver")
    exceptions = types.ModuleType("mcp.server.mcpserver.exceptions")
    security = types.ModuleType("mcp.server.transport_security")

    class MCPServer:
        def __init__(self, *args, **kwargs):
            pass

        def tool(self):
            return lambda f: f

    class ToolError(Exception):
        pass

    class TransportSecuritySettings:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    mcpserver.MCPServer = MCPServer
    exceptions.ToolError = ToolError
    security.TransportSecuritySettings = TransportSecuritySettings
    sys.modules.update({"mcp": mcp, "mcp.server": server, "mcp.server.mcpserver": mcpserver,
                        "mcp.server.mcpserver.exceptions": exceptions, "mcp.server.transport_security": security})


FACTORY = """[project]
name = "Toyworks"
root = "{root}"
timezone = "Europe/Paris"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[mailroom]
vault_exclude = ["private/*"]

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "room"
dir = "builders"

[agents.quiet]
type = "room"
dir = "quiet"
poke = false
"""


class Mailroom(unittest.TestCase):
    def setUp(self):
        stub_mcp()
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="mailroom-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        for box in ("owner", "keeper", "builders", "quiet", "claude_design"):
            os.makedirs(os.path.join(self.root, "correspondence", box, "handled"))
        os.makedirs(os.path.join(self.root, "vault", "private"))
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(FACTORY.format(root=self.root))
    def load(self, settings):
        path = os.path.join(self.tmp, "mailroom.json")
        with open(path, "w") as h:
            json.dump(settings, h)
        old = os.environ.get("MAILROOM_CONFIG")
        os.environ["MAILROOM_CONFIG"] = path
        try:
            spec = importlib.util.spec_from_file_location("mailroom_under_test", MAILROOM)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module  # dataclasses look their module up while it loads
            spec.loader.exec_module(module)
        finally:
            if old is None:
                os.environ.pop("MAILROOM_CONFIG", None)
            else:
                os.environ["MAILROOM_CONFIG"] = old
        return module

    def factory_project(self):
        return self.load({"projects": {"toyworks": {"factory": self.toml}}})


class GeneratedFilePackage(Mailroom):
    """v17.7 (K3): a package carrying a generated file is served as any package: its cover letter listed and read, the
    file inside readable by its path."""

    def test_v17_7_the_cover_letter_and_the_file(self):
        m = self.factory_project()
        box = os.path.join(self.root, "correspondence", "builders")
        pkg = os.path.join(box, "2026-11-01-orchestrator-t2-names")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "names.json"), "w") as h:
            h.write('{"table": []}\n')
        listed = m.list_mail("toyworks", "builders")["outstanding"]
        self.assertEqual([i.get("package_without_cover_letter") for i in listed], [True], "not arrived without its letter")
        with open(pkg + ".md", "w") as h:
            h.write("**From:** orchestrator\n**Asking for:** a work package: the tests stage\n")
        listed = m.list_mail("toyworks", "builders")["outstanding"]
        self.assertEqual([(i["name"], i.get("package")) for i in listed],
                         [("2026-11-01-orchestrator-t2-names.md", "2026-11-01-orchestrator-t2-names/")])
        self.assertIn("a work package", m.read_letter("toyworks", "builders", "2026-11-01-orchestrator-t2-names.md")["text"])
        self.assertEqual(m.read_letter("toyworks", "builders", "2026-11-01-orchestrator-t2-names/names.json")["text"],
                         '{"table": []}\n')


class SettingsTests(Mailroom):
    def test_a_factory_project_reads_factory_toml(self):
        m = self.factory_project()
        p = m.CONFIG.projects["toyworks"]
        self.assertEqual(str(p.root), os.path.join(self.root, "correspondence"))
        self.assertEqual(str(p.vault), os.path.join(self.root, "vault"))
        self.assertEqual(p.vault_exclude, ["private/*"])
        self.assertEqual(p.boxes, {"keeper", "planner", "inspector", "builders", "quiet", "owner", "issues", "everybody"})
        self.assertEqual(m.CONFIG.timezone, "Europe/Paris")

    def test_the_server_file_keeps_its_own_timezone_host_and_port(self):
        m = self.load({"host": "0.0.0.0", "port": 9999, "timezone": "Asia/Tokyo",
                       "projects": {"toyworks": {"factory": self.toml}}})
        self.assertEqual((m.CONFIG.host, m.CONFIG.port, m.CONFIG.timezone), ("0.0.0.0", 9999, "Asia/Tokyo"))

    def test_the_explicit_form_still_works(self):
        m = self.load({"tmux_bin": "tmux", "projects": {"legacy": {"root": os.path.join(self.root, "correspondence"),
                                                                   "senders": ["owner", "claude_*"], "poke": {"skip": []}}}})
        p = m.CONFIG.projects["legacy"]
        self.assertIsNone(p.vault)
        self.assertEqual(m.CONFIG.timezone, "UTC")
        self.assertEqual([b["mailbox"] for b in m.list_mailboxes("legacy")], ["builders", "keeper", "owner", "quiet"],
                         "its old senders' mailboxes are outside ones, but the owner's")
        self.assertIn("served no more: claude_design;", " ".join(m.RENAMED))
        legacy = {"root": os.path.join(self.root, "correspondence"), "senders": ["keeper", "claude_*"]}      # his mailbox's own name
        m = self.load({"projects": {"legacy": legacy}})
        self.assertEqual(len([l for l in m.RENAMED if "served no more: claude_design, keeper;" in l and '"owner": "<mailbox>"' in l]), 1, m.RENAMED)
        m = self.load({"projects": {"legacy": dict(legacy, senders=["*"])}})
        self.assertIn("keeper", [b["mailbox"] for b in m.list_mailboxes("legacy")], "anyone may sign: that names no session's mailbox")
        self.assertIn("owner", [b["mailbox"] for b in self.load({"projects": {"legacy": dict(legacy, senders=["o*"])}}).list_mailboxes("legacy")])
        m = self.load({"projects": {"legacy": dict(legacy, owner="keeper")}})
        self.assertIn("keeper", [b["mailbox"] for b in m.list_mailboxes("legacy")])
        m = self.load({"projects": {"legacy": {"root": os.path.join(self.root, "correspondence")}}})     # the line taken out
        self.assertNotIn("claude_design", [b["mailbox"] for b in m.list_mailboxes("legacy")])

    def test_refusals(self):
        corr = os.path.join(self.root, "correspondence")
        for settings, why in (
                ({"projects": {"legacy": {"root": corr + "-none"}}}, "not a directory"),
                ({"projects": {"toyworks": {"factory": self.toml, "senders": ["x"]}}}, "from factory.toml only"),
                ({"projects": {"toyworks": {"factory": os.path.join(self.tmp, "missing.toml")}}}, "project toyworks"),
                ({"projects": {"Bad-Name": {"factory": self.toml}}}, "bad project name")):
            with self.assertRaises(SystemExit) as caught:
                self.load(settings)
            self.assertIn(why, str(caught.exception), settings)


class MailboxTests(Mailroom):
    def test_the_run_queue_is_not_a_mailbox(self):
        os.makedirs(os.path.join(self.root, "correspondence", "runs", "handled"))
        m = self.factory_project()
        self.assertNotIn("runs", [b["mailbox"] for b in m.list_mailboxes("toyworks")])
        with self.assertRaises(Exception) as caught:
            m.list_mail("toyworks", "runs")
        self.assertIn("run-request queue", str(caught.exception))

    def test_vault_exclude_hides_pages(self):
        m = self.factory_project()
        with open(os.path.join(self.root, "vault", "private", "secret.md"), "w") as h:
            h.write("hidden\n")
        with open(os.path.join(self.root, "vault", "open.md"), "w") as h:
            h.write("shown\n")
        listing = json.dumps(m.vault_list("toyworks"))
        self.assertIn("open.md", listing)
        self.assertNotIn("secret.md", listing)


NEVER = (".git/config", ".claude/settings.json", "node_modules/pkg/index.js", "__pycache__/x.pyc", "a.env", ".env",
         ".env.local", "mailroom.env", "mailroom.json", ".denylist.local", "old.bundle", "cert.pem", "server.key",
         "id_rsa", "id_rsa.pub", "id_ed25519", "id_ed25519.pub", "sub/.git/HEAD", "sub/deep/mailroom.json")


class FileRootTests(Mailroom):
    """files_list / files_read / files_search over a project's listed file roots: read-only, never the secrets."""

    def setUp(self):
        super().setUp()
        self.served = os.path.join(self.tmp, "served")
        self.outside = os.path.join(self.tmp, "outside")
        for rel, text in [("README.md", "hello kit\nsecond line\n"), ("sub/notes.txt", "a note\nfind me here\n")] + \
                         [(rel, "SECRETWORD\n") for rel in NEVER]:
            path = os.path.join(self.served, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(text)
        with open(os.path.join(self.served, "image.bin"), "wb") as h:
            h.write(b"PNG\x00\x01SECRETWORD\n")
        os.makedirs(self.outside)
        with open(os.path.join(self.outside, "away.md"), "w") as h:
            h.write("SECRETWORD outside\n")
        os.symlink(os.path.join(self.outside, "away.md"), os.path.join(self.served, "link.md"))
        os.symlink(self.outside, os.path.join(self.served, "linkdir"))
        os.symlink(os.path.join(self.served, ".git", "config"), os.path.join(self.served, "alias.txt"))
        os.symlink(os.path.join(self.served, "sub", "notes.txt"), os.path.join(self.served, "inside.txt"))
        self.m = self.load({"projects": {"toyworks": {"factory": self.toml, "file_roots": {"kit": self.served}}}})

    def refused(self, call, *args, **kwargs):
        with self.assertRaises(self.m.MailError) as caught:
            call("toyworks", "kit", *args, **kwargs)
        return str(caught.exception)

    def test_a_normal_list_read_and_search(self):
        listing = self.m.files_list("toyworks", "kit")["entries"]
        self.assertTrue(any(e.startswith("README.md  (") for e in listing), listing)
        self.assertIn("sub/", listing)
        self.assertTrue(any(e.startswith("sub/notes.txt  (") for e in listing), listing)
        read = self.m.files_read("toyworks", "kit", "sub/notes.txt", start_line=2, max_lines=1)
        self.assertEqual((read["text"], read["lines"], read["truncated"]), ("find me here", "2-2 of 2", False))
        found = self.m.files_search("toyworks", "kit", "FIND ME")
        self.assertEqual(found["matches"], ["inside.txt:2: find me here", "sub/notes.txt:2: find me here"])
        self.assertEqual(self.m.files_search("toyworks", "kit", r"hel+o", regex=True)["matches"], ["README.md:1: hello kit"])
        self.assertEqual(self.m.files_read("toyworks", "kit", "inside.txt")["text"], "a note\nfind me here")
        self.assertEqual(self.m.list_projects()["toyworks"]["file_roots"], ["kit"])

    def test_every_never_served_name_is_refused_by_all_three_like_a_missing_one(self):
        missing = self.refused(self.m.files_read, "no-such.md")
        self.assertEqual(missing, "no such file or folder: 'no-such.md'")
        for rel in NEVER + ("alias.txt", ".git", "node_modules", "sub/.git", ".claude"):
            want = "no such file or folder: %r" % rel
            self.assertEqual(self.refused(self.m.files_read, rel), want, rel)
            self.assertEqual(self.refused(self.m.files_list, rel), want, rel)
            self.assertEqual(self.refused(self.m.files_search, "x", path=rel), want, rel)
        everything = json.dumps(self.m.files_list("toyworks", "kit", depth=4))
        for name in ("config", "settings.json", "node_modules", "pycache", ".env", "mailroom", "denylist", "bundle",
                     "pem", ".key", "id_rsa", "id_ed25519", "HEAD", "alias.txt", "away.md"):
            self.assertNotIn(name, everything, name)
        self.assertEqual(self.m.files_search("toyworks", "kit", "SECRETWORD")["matches"], [])

    def test_the_orders_own_copies_are_served_by_no_root(self):
        """v2.0.0 (part 3): unmerged work is not the product's, and a merge's log holds whatever its tests printed."""
        for rel in ("_copies/store/p1-t2-wo7-keep-old-store.log", "_copies/store/p1-t2-wo7-keep-old-store/clock.py", "store/clock.py",
                    "_tools/versions/logs/1.log", "_tools/merging/store.log"):
            os.makedirs(os.path.dirname(os.path.join(self.root, rel)), exist_ok=True)
            with open(os.path.join(self.root, rel), "w") as h:
                h.write("tick\n")
        for form in ({"factory": self.toml}, {"root": os.path.join(self.root, "correspondence")}):
            m = self.load({"projects": {"toyworks": dict(form, file_roots={"kit": self.root})}})
            for rel in ("_copies", "_copies/store/p1-t2-wo7-keep-old-store.log", "_copies/store/p1-t2-wo7-keep-old-store/clock.py",
                        "_tools/versions/logs/1.log", "_tools/merging/store.log"):
                with self.subTest(rel=rel, form=form), self.assertRaisesRegex(m.MailError, "no such file"):
                    m.files_read("toyworks", "kit", rel)
            self.assertEqual(m.files_read("toyworks", "kit", "store/clock.py")["text"], "tick")
            self.assertEqual(m.files_search("toyworks", "kit", "tick")["matches"], ["store/clock.py:1: tick"])

    def test_a_factorys_tracker_folder_is_served_by_no_root(self):
        """v2.0.0 (part 5, K4): a document held for the owner's word is there, and who posted it."""
        for rel in ("_tools/tracker/documents/d1", "_tools/tracker/desk.json", "_tools/notes.md"):
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("HELDWORD\n")
        os.symlink(os.path.join(self.root, "_tools", "tracker"), os.path.join(self.root, "_tools", "other"))
        for form in ({"factory": self.toml}, {"root": os.path.join(self.root, "correspondence")}):
            self.m = self.load({"projects": {"toyworks": dict(form, file_roots={
                "kit": self.root, "own": os.path.join(self.root, "_tools", "tracker")})}})
            for rel in ("_tools/tracker", "_tools/tracker/documents/d1", "_tools/tracker/desk.json", "_tools/other/desk.json"):
                for call in (self.m.files_read, self.m.files_list):
                    self.assertEqual(self.refused(call, rel), "no such file or folder: %r" % rel)
            self.assertEqual(self.m.files_search("toyworks", "kit", "HELDWORD")["matches"], ["_tools/notes.md:1: HELDWORD"])
            self.assertNotIn("desk.json", json.dumps(self.m.files_list("toyworks", "kit", depth=4)))
            with self.assertRaises(self.m.MailError):
                self.m.files_list("toyworks", "own")

    def test_what_the_factory_has_closed_is_served_by_no_root_nor_by_the_vault(self):
        """v2.0.0 (part 6, K2): [reach] closed, below a root and below the vault."""
        for rel in ("stock/old/a.md", "stock/older.md", "vault/old/b.md", "vault/new.md"):
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("CLOSEDWORD\n")
        os.symlink(os.path.join(self.root, "stock", "old"), os.path.join(self.root, "stock", "way"))
        os.symlink("round", os.path.join(self.root, "vault", "round"))         # Path.resolve raises on it before Python 3.13
        with open(self.toml, "a") as h:
            h.write('\n[reach]\nclosed = ["stock/old", "vault/old"]\n')
        m = self.m = self.load({"projects": {"toyworks": {"factory": self.toml, "file_roots": {
            "kit": os.path.join(self.root, "stock"), "own": os.path.join(self.root, "stock", "old")}}}})
        for rel in ("old", "old/a.md", "way", "way/a.md"):
            for call in (m.files_read, m.files_list):
                self.assertEqual(self.refused(call, rel), "no such file or folder: %r" % rel)
        self.assertEqual(m.files_search("toyworks", "kit", "CLOSEDWORD")["matches"], ["older.md:1: CLOSEDWORD"])
        with self.assertRaisesRegex(m.MailError, "closed to the factory"):
            m.files_list("toyworks", "own")
        self.assertEqual(m.vault_search("toyworks", "CLOSEDWORD")["matches"], ["new.md:1: CLOSEDWORD"])
        self.assertEqual([e.split("  ")[0] for e in m.vault_list("toyworks", depth=4)["entries"]], ["new.md", "private/"])
        for note in ("old/b.md", "b"):
            with self.assertRaises(m.MailError):
                m.vault_read("toyworks", note)

    def test_another_factory_of_the_machine_is_served_by_no_root(self):
        """v2.0.0 (part 6, K2): what the fence closes to the agents; and what one project has closed is not closed to the next."""
        there, dispatch = os.path.join(self.tmp, "work", "furriers"), os.path.join(self.tmp, "dispatch")
        for d in (os.path.join(there, "vault"), os.path.join(there, "correspondence", "owner"), dispatch):
            os.makedirs(d)
        for path, text in ((os.path.join(there, "vault", "x.md"), "CLOSEDWORD\n"), (os.path.join(self.tmp, "work", "mine.md"), "CLOSEDWORD\n"),
                           (os.path.join(there, "factory.toml"), FACTORY.format(root=there).replace("Toyworks", "Furriers"))):
            with open(path, "w") as h:
                h.write(text)
        with open(self.toml, "a") as h:
            h.write('\n[ops]\ndispatch_dir = "%s"\n' % dispatch)
        m = self.m = self.load({"projects": {"toyworks": {"factory": self.toml, "file_roots": {"kit": os.path.join(self.tmp, "work")}},
                                             "furriers": {"factory": os.path.join(there, "factory.toml"), "file_roots": {"own": there}}}})
        self.assertEqual(len(m.files_search("toyworks", "kit", "CLOSEDWORD")["matches"]), 2)
        registry = os.path.join(dispatch, "factories.json")
        with open(registry, "w") as h:            # installed while the server runs
            json.dump({"factories": {"furriers": {"root": there, "config": os.path.join(there, "factory.toml")}}}, h)
        self.assertEqual(m.files_search("toyworks", "kit", "CLOSEDWORD")["matches"], ["mine.md:1: CLOSEDWORD"])
        self.assertEqual(self.refused(m.files_read, "furriers/vault/x.md"), "no such file or folder: 'furriers/vault/x.md'")
        self.assertEqual(m.files_read("furriers", "own", "vault/x.md")["text"], "CLOSEDWORD")
        self.assertEqual(m.vault_read("furriers", "x")["text"], "CLOSEDWORD")
        with open(registry, "w") as h:
            h.write("{")
        with self.assertRaisesRegex(m.MailError, "cannot be told"):
            m.files_list("toyworks", "kit")
        self.assertIn("owner", m.list_mailboxes("toyworks")["mailboxes"] if isinstance(m.list_mailboxes("toyworks"), dict) else str(m.list_mailboxes("toyworks")))

    def test_a_projects_own_folder_of_that_name_is_served(self):
        path = os.path.join(self.served, "src", "tracker", "posts.json")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as h:
            h.write("[]\n")
        self.assertEqual(self.m.files_read("toyworks", "kit", "src/tracker/posts.json")["text"], "[]")

    def test_a_link_out_of_the_root_is_refused(self):
        for rel in ("link.md", "linkdir", "linkdir/away.md"):
            self.assertEqual(self.refused(self.m.files_read, rel), "no such file or folder: %r" % rel)
            self.assertEqual(self.refused(self.m.files_list, rel), "no such file or folder: %r" % rel)
        self.assertNotIn("link", json.dumps(self.m.files_list("toyworks", "kit")))

    def test_dot_dot_and_absolute_paths_are_refused(self):
        for rel in ("../outside/away.md", "sub/../README.md", ".."):
            for call in (self.m.files_read, self.m.files_list):
                self.assertIn("`..` is refused", self.refused(call, rel))
            self.assertIn("`..` is refused", self.refused(self.m.files_search, "x", path=rel))
        for rel in (os.path.join(self.served, "README.md"), "~/x"):
            self.assertIn("relative to the root", self.refused(self.m.files_read, rel))

    def test_an_unlisted_root_or_project_is_refused(self):
        for call, args in ((self.m.files_list, ()), (self.m.files_read, ("README.md",)), (self.m.files_search, ("hello",))):
            with self.assertRaises(self.m.MailError) as caught:
                call("toyworks", "home", *args)
            self.assertIn("serves no file root 'home'", str(caught.exception))
            with self.assertRaises(self.m.MailError):
                call("nowhere", "kit", *args)
        bare = self.factory_project()
        with self.assertRaises(bare.MailError):
            bare.files_list("toyworks", "kit")

    def test_binary_files_are_refused_and_skipped(self):
        self.assertIn("binary", self.refused(self.m.files_read, "image.bin"))
        self.assertEqual(self.m.files_search("toyworks", "kit", "PNG")["matches"], [])

    def test_nothing_on_disk_changes(self):
        def tree():
            out = []
            for base, dirs, files in os.walk(self.served):
                for name in sorted(dirs + files):
                    path = os.path.join(base, name)
                    st = os.lstat(path)
                    out.append((path, st.st_size, st.st_mtime_ns))
            return sorted(out)
        before = tree()
        self.m.files_list("toyworks", "kit", depth=4)
        self.m.files_read("toyworks", "kit", "README.md")
        self.m.files_search("toyworks", "kit", "e")
        self.assertEqual(tree(), before)

    def test_a_root_that_is_not_a_folder_is_a_settings_error(self):
        with self.assertRaises(SystemExit):
            self.load({"projects": {"toyworks": {"factory": self.toml, "file_roots": {"kit": os.path.join(self.tmp, "nope")}}}})
        with self.assertRaises(SystemExit):
            self.load({"projects": {"toyworks": {"factory": self.toml, "file_roots": {"Bad Name": self.served}}}})


class FactoryMode(Mailroom):
    """v18.7 (K1.1, K1.2): the factory runs its own server, from its factory.toml (FACTORY_TOML), serving that one
    factory under its slug. The old names are still read this release, each with one line naming the new one."""

    def load_factory(self, env=None):
        saved = {k: os.environ.get(k) for k in ("FACTORY_TOML", "MAILROOM_CONFIG", "FACTORY_MCP_SECRET",
                                                 "MAILROOM_SECRET")}
        for k in saved:
            os.environ.pop(k, None)
        os.environ["FACTORY_TOML"] = self.toml
        os.environ.update(env or {})
        try:
            spec = importlib.util.spec_from_file_location("factory_mcp_under_test", MAILROOM)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return module

    def test_one_factory_under_its_slug_from_factory_toml(self):
        m = self.load_factory()
        self.assertEqual(list(m.CONFIG.projects), ["toyworks"])
        self.assertEqual((m.CONFIG.host, m.CONFIG.port), ("127.0.0.1", 8765))
        self.assertEqual(m.CONFIG.timezone, "Europe/Paris")
        self.assertEqual(str(m.CONFIG.projects["toyworks"].root), os.path.join(self.root, "correspondence"))

    def test_the_first_call_shows_an_agent_made_since_the_start(self):
        m = self.load_factory()
        name = next(iter(m.CONFIG.projects))
        m._project(name)
        os.makedirs(os.path.join(self.root, "correspondence", "pipes"))
        with open(self.toml, "a") as h:
            h.write('\n[agents.pipes]\ntype = "room"\ndir = "pipes"\n')
        os.utime(self.toml, (2000000000, 2000000000))
        self.assertIn("pipes", m.list_projects()[name]["mailboxes"])
        with open(self.toml, "a") as h:
            h.write("[broken")
        os.utime(self.toml, (2000000001, 2000000001))
        self.assertIn("cannot be read now", m.list_projects()[name]["refused"])

    def test_the_old_table_is_named_once(self):
        m = self.load_factory()
        self.assertEqual(len([l for l in m.RENAMED if "[mailroom]" in l and "[mcp]" in l]), 1, m.RENAMED)
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("[mailroom]", "[mcp]"))
        self.assertEqual(self.load_factory().RENAMED, [])

    def test_the_old_settings_file_is_read_with_a_line(self):
        m = self.factory_project()
        self.assertTrue(any("mailroom.json" in l and "factory up" in l for l in m.RENAMED), m.RENAMED)

    def test_the_secret_by_its_new_name_its_old_one_or_the_secret_file(self):
        good = "a" * 24
        m = self.load_factory()
        self.assertEqual(m.secret({"FACTORY_MCP_SECRET": good}), (good, []))
        got, lines = m.secret({"MAILROOM_SECRET": good})
        self.assertEqual(got, good)
        self.assertTrue(any("MAILROOM_SECRET" in l and "FACTORY_MCP_SECRET" in l for l in lines), lines)
        folder = os.path.join(self.root, "_tools", "mcp")
        os.makedirs(folder)
        with open(os.path.join(folder, "secret.env"), "w") as h:
            h.write("# the owner's\nFACTORY_MCP_SECRET=%s\n" % ("b" * 30))
        self.assertEqual(m.secret({})[0], "b" * 30)
        for bad in ("short", "has spaces in it, twenty-four+"):
            with self.subTest(bad=bad):
                self.assertIsNone(m.secret({"FACTORY_MCP_SECRET": bad})[0])

class SettingsReadAgain(FactoryMode):
    """The review of #40, item 8: the running server reads factory.toml again when it changes. A factory.toml that no
    longer reads is refused until it does (fails closed), never served from the old settings."""

    def rewrite(self, old, new):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace(old, new))
        st = os.stat(self.toml)
        os.utime(self.toml, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))

    def test_a_page_excluded_is_hidden_without_a_restart(self):
        m = self.load_factory()
        self.assertEqual(m._project("toyworks").vault_exclude, ["private/*"])
        self.rewrite('vault_exclude = ["private/*"]', 'vault_exclude = ["private/*", "drafts/*"]')
        self.assertEqual(m._project("toyworks").vault_exclude, ["private/*", "drafts/*"])
        config = m._FACTORY_CONFIG(m._project("toyworks"))
        self.assertIn("drafts/*", config.mcp["vault_exclude"], "the design tools read the same settings")

    def test_a_factory_toml_that_no_longer_reads_is_refused(self):
        m = self.load_factory()
        self.rewrite("[mailroom]\n", "[mailroom\n")
        with self.assertRaises(m.MailError) as got:
            m._project("toyworks")
        self.assertIn("factory.toml", str(got.exception))


class CallRecord(FactoryMode):
    """v18.7 (K1.5, K5): each call is one line in <tools_dir>/mcp/calls.jsonl: the tool and the time, and for a file
    tool its root and path. Nothing a call asked for or got back."""

    def record(self):
        path = os.path.join(self.root, "_tools", "mcp", "calls.jsonl")
        with open(path) as h:
            return [json.loads(l) for l in h]

    def test_each_call_and_a_file_tool_s_root_and_path(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("[mailroom]\n", '[mailroom]\nfile_roots = {notes = "vault"}\n'))
        m = self.load_factory()
        m.list_projects()
        m.list_mailboxes("toyworks")
        m.files_list("toyworks", "notes", "private")
        got = [{k: v for k, v in l.items() if k != "t"} for l in self.record()]
        self.assertEqual(got, [{"tool": "list_projects"}, {"tool": "list_mailboxes"},
                               {"tool": "files_list", "root": "notes", "path": "private"}])
        self.assertTrue(all(isinstance(l["t"], float) for l in self.record()))

    def test_the_old_settings_file_keeps_no_record(self):
        m = self.factory_project()
        m.list_projects()
        self.assertFalse(os.path.exists(os.path.join(self.root, "_tools", "mcp", "calls.jsonl")))


class FiguresServed(FactoryMode):
    """v18.7 (K3): the figures tools read <tools_dir>/monitor/figures.json, the collector's; the monitor down is said."""

    def test_down_then_answered(self):
        import time
        m = self.load_factory()
        self.assertIn("down", m.status("toyworks")["monitor"])
        folder = os.path.join(self.root, "_tools", "monitor")
        os.makedirs(folder)
        with open(os.path.join(folder, "figures.json"), "w") as h:
            json.dump({"taken": time.time(), "snapshot": {"agents": [{"id": "builders", "kind": "room",
                                                                       "state": "idle"}]}}, h)
        got = m.agents("toyworks")
        self.assertEqual([r["agent"] for r in got["rows"]], ["builders"])
        self.assertNotIn("monitor", got)
        with self.assertRaises(Exception):
            m.usage("toyworks", group_by="colour")

    def test_the_old_settings_file_has_no_figures(self):
        m = self.factory_project()
        self.assertTrue(m.CONFIG.projects["toyworks"].figures)


class Paging(Mailroom):
    """v18.7 (K3.7): the list and search tools answer 20 at a time by default, page with `offset`, and give the total
    alone with `count_only`; each answer says the total and where the next page starts. A session never pulls a whole
    folder into its context from one call."""

    def setUp(self):
        super().setUp()
        box = os.path.join(self.root, "correspondence", "builders")
        for i in range(30):
            with open(os.path.join(box, "2026-11-%02d-keeper-note-%d.md" % (i % 28 + 1, i)), "w") as h:
                h.write("**From:** keeper\n\nbell %d\n" % i)
        for i in range(30):
            with open(os.path.join(self.root, "vault", "page-%02d.md" % i), "w") as h:
                h.write("the bell rings\n")

    def test_list_mail_pages(self):
        m = self.factory_project()
        got = m.list_mail("toyworks", "builders")
        self.assertEqual((len(got["outstanding"]), got["total"], got["next_offset"]), (20, 30, 20))
        rest = m.list_mail("toyworks", "builders", offset=20)
        self.assertEqual((len(rest["outstanding"]), rest["next_offset"]), (10, None))
        self.assertEqual({i["name"] for i in got["outstanding"]} & {i["name"] for i in rest["outstanding"]}, set())
        alone = m.list_mail("toyworks", "builders", count_only=True)
        self.assertEqual(alone["total"], 30)
        self.assertNotIn("outstanding", alone)

    def test_vault_search_and_list_page(self):
        m = self.factory_project()
        got = m.vault_search("toyworks", "bell rings")
        self.assertEqual((len(got["matches"]), got["total"], got["next_offset"]), (20, 30, 20))
        self.assertEqual(m.vault_search("toyworks", "bell rings", count_only=True)["total"], 30)
        listed = m.vault_list("toyworks")
        self.assertEqual(len(listed["entries"]), 20)
        self.assertGreaterEqual(listed["total"], 30)
        self.assertEqual(len(m.vault_list("toyworks", offset=20, limit=5)["entries"]), 5)

    def test_files_tools_page(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("[mailroom]\n", '[mailroom]\nfile_roots = {notes = "vault"}\n'))
        saved = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(lambda: os.environ.pop("FACTORY_TOML", None) if saved is None else
                        os.environ.__setitem__("FACTORY_TOML", saved))
        spec = importlib.util.spec_from_file_location("factory_mcp_paging", MAILROOM)
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        got = m.files_search("toyworks", "notes", "bell rings")
        self.assertEqual((len(got["matches"]), got["total"]), (20, 30))
        self.assertEqual(len(m.files_list("toyworks", "notes")["entries"]), 20)
        self.assertEqual(m.files_list("toyworks", "notes", count_only=True)["total"],
                         m.files_list("toyworks", "notes", limit=100)["total"])


class DesignToolsServed(FactoryMode):
    """v18.7 (K4): the server serves goal, plan, unplanned and questions (factory_mcp/design_tools.py)."""

    def test_served(self):
        q = os.path.join(self.root, "vault", "Questions", "p1-toy1")
        os.makedirs(q)
        with open(os.path.join(q, "Which bound.md"), "w") as h:
            h.write("---\ntype: question\nkind: silent\ntags: [question]\n---\n\n# Which bound\n\nOptions: a or b.\n")
        m = self.load_factory()
        self.assertEqual([p["question"] for p in m.questions("toyworks")["questions"]], ["Which bound"])


class DesignToolsReadANameOfBefore(FactoryMode):
    def test_a_goal_is_found_by_the_name_it_had(self):
        m = self.load_factory()
        with unittest.mock.patch.object(sys, "path", [os.path.join(REPO, "bin"), *sys.path]):
            import board
            known = board.naming.Known(goals={"p1-clock": "p1-clock", "p1-time": "p1-clock"}, orders=["p1-t2-wo%d-keep-it" % 27])
            with unittest.mock.patch.object(board, "names_now", lambda vault: known):
                self.read_by_former_name(m)

    def read_by_former_name(self, m):
        with unittest.mock.patch.object(m, "_design", lambda project, fn, *a, **kw: (a, kw)):
            self.assertEqual(m.goal("toyworks", "p1-time")[0], ("p1-clock",))
            self.assertEqual(m.plan("toyworks", "p1-time")[0], ("p1-clock",))
            self.assertEqual(m.questions("toyworks", goal="p1-time")[1]["goal"], "p1-clock")
            self.assertIsNone(m.questions("toyworks")[1]["goal"])
        with unittest.mock.patch.object(m.figures_tools, "answer_from", lambda figures, name, **filters: filters):
            self.assertEqual(m.order_cost("toyworks", order="wo%d" % 27), {"order": "p1-t2-wo%d-keep-it" % 27})


class SecretNeverWritten(Mailroom):
    """V20 addendum (K2, K3): the secret is 24 or more URL-safe characters by both its names and from both its sources;
    a shorter one is refused without its value being said; and no command the server starts carries it."""

    load_factory = FactoryMode.load_factory
    SHORT, LONG = "s" * 23, "L" * 24                 # invented values: 23 characters refused, 24 accepted

    def secret_file(self, name, value):
        folder = os.path.join(self.root, "_tools", "mcp")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "secret.env"), "w") as h:
            h.write("# invented\n%s=%s\n" % (name, value))

    def test_23_characters_refused_and_24_accepted_by_both_sources_and_both_names(self):
        m = self.load_factory()
        for name in ("FACTORY_MCP_SECRET", "MAILROOM_SECRET"):
            with self.subTest(source="the environment", name=name):
                self.assertIsNone(m.secret({name: self.SHORT})[0])
                self.assertEqual(m.secret({name: self.LONG})[0], self.LONG)
            with self.subTest(source="the secret file", name=name):
                self.secret_file(name, self.SHORT)
                self.assertIsNone(m.secret({})[0])
                self.secret_file(name, self.LONG)
                self.assertEqual(m.secret({})[0], self.LONG)

    def test_the_refusal_does_not_say_the_value(self):
        m = self.load_factory()
        for name, how in (("FACTORY_MCP_SECRET", "env"), ("MAILROOM_SECRET", "env"),
                          ("FACTORY_MCP_SECRET", "file"), ("MAILROOM_SECRET", "file")):
            with self.subTest(name=name, source=how):
                env = {name: self.SHORT} if how == "env" else {}
                if how == "file":
                    self.secret_file(name, self.SHORT)
                else:
                    self.secret_file("UNUSED", "x")
                said = io.StringIO()
                saved = {k: os.environ.pop(k, None) for k in ("FACTORY_MCP_SECRET", "MAILROOM_SECRET")}
                os.environ.update(env)
                try:
                    with contextlib.redirect_stderr(said), contextlib.redirect_stdout(said):
                        with self.assertRaises(SystemExit) as got:
                            m.main()
                finally:
                    for k, v in saved.items():
                        os.environ.pop(k, None)
                        if v is not None:
                            os.environ[k] = v
                self.assertIn("24+ url-safe characters", str(got.exception.code))
                self.assertNotIn(self.SHORT, str(got.exception.code))
                self.assertNotIn(self.SHORT, said.getvalue())


class HiddenBeforeRun(Mailroom):
    """V20 (K1, K2), package 19 M-1: when main() reaches mcp.run(), the web server's access logger already drops every
    record and sys.stdout and sys.stderr are the hiding stream. The stand-in's run() notes the state at that moment;
    the real server's own tests (tests/test_v20_mcp_log.py) need the mcp package, this one only the standard library."""

    load_factory = FactoryMode.load_factory
    SECRET = "invented-stand-in-secret-0123456789"      # invented for this test, 35 URL-safe characters; gitleaks:allow

    def test_the_access_log_drops_and_the_streams_hide_when_run_is_reached(self):
        import atexit
        import logging
        m = self.load_factory({"FACTORY_MCP_SECRET": self.SECRET})
        access = logging.getLogger("uvicorn.access")
        filters = list(access.filters)
        self.addCleanup(setattr, access, "filters", filters)
        seen = {}

        def run(**kwargs):
            record = access.makeRecord("uvicorn.access", logging.INFO, __file__, 1, '"POST %s HTTP/1.1" 200',
                                       (kwargs["streamable_http_path"],), None)
            seen["access_log_writes"] = bool(access.filter(record))
            seen["streams"] = {name: getattr(sys, name) for name in ("stdout", "stderr")}
            for name in ("stdout", "stderr"):
                print("path " + kwargs["streamable_http_path"], file=getattr(sys, name))

        m.mcp.run = run
        out, err = io.StringIO(), io.StringIO()
        saved = os.environ.get("FACTORY_MCP_SECRET")
        os.environ["FACTORY_MCP_SECRET"] = self.SECRET
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                m.main()
        finally:
            if saved is None:
                os.environ.pop("FACTORY_MCP_SECRET", None)
            else:
                os.environ["FACTORY_MCP_SECRET"] = saved
            if "mcpcalls" in sys.modules:           # the start was noted in this test's tree; no stop after it is gone
                atexit.unregister(sys.modules["mcpcalls"].event)
        self.assertIn("streams", seen, "main() reached mcp.run()")
        self.assertFalse(seen["access_log_writes"], "the access logger drops a request's line before mcp.run()")
        for name, stream in seen["streams"].items():
            with self.subTest(stream=name):
                self.assertIsInstance(stream, m._Hidden, "sys.%s is the hiding stream before mcp.run()" % name)
        for name, written in (("stdout", out.getvalue()), ("stderr", err.getvalue())):
            with self.subTest(written_to=name):
                self.assertIn("path /<secret>/mcp", written)
                self.assertNotIn(self.SECRET, written)


class Instructions(FactoryMode):
    def test_the_instructions_say_what_the_server_is_and_the_rule(self):
        m = self.load_factory()
        text = " ".join(m.INSTRUCTIONS.split())
        self.assertTrue(text.startswith("Toyworks factory: this server reads one code factory, and only reads it."), text[:90])
        for needle in ("Call status first", "Read only what your work needs", "A change is sent as a document instead: a "
                       "delivery on the owner's tracker", "with no tracker, give the document to the owner"):
            self.assertIn(needle, text)
        self.assertNotIn("mailroom", text.lower())
        import denylist                  # the kit's own deny-list: committed shapes, the local file, CI's secret
        for pat in denylist.patterns():
            self.assertIsNone(pat.search(text), pat.pattern)


if __name__ == "__main__":
    unittest.main()
