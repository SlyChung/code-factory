"""Two factories on one machine (M7c): each with its own sessions, its own registry entry and its own pinned fence.

One throwaway kit (the tracked files of this repository) is tagged twice: v9 as it is, v10 with one rule text marked, so
a refusal says which release's fence wrote it. Two projects, alpha and beta, each run `factory init --yes`, add a trade
from a folder named `shop` (the same stem in both), take a release (alpha v9, beta v10) and start. Everything runs with
its own HOME and fakes first on PATH: `sudo` installs as a plain copy into the test's folders, `tmux` keeps its sessions
in a file, `conda` knows no environments. The managed settings, the dispatcher and the registry live in the test's
folders (ops.managed_settings, ops.dispatch_dir). Nothing live is touched.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tests"))
from test_factory_mcp import stub_mcp  # noqa: E402

MARK = " (release ten)"

FAKE_SUDO = """#!/usr/bin/python3
import os, shutil, sys
args = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("sudo " + " ".join(args) + "\\n")
assert args[0] == "install", args
if "-d" in args:
    os.makedirs(args[-1], exist_ok=True)
else:
    os.makedirs(os.path.dirname(args[-1]), exist_ok=True)
    shutil.copyfile(args[-2], args[-1])
    os.chmod(args[-1], int(args[args.index("-m") + 1], 8))
"""

FAKE_TMUX = """#!/usr/bin/python3
import json, os, sys
args = sys.argv[1:]
state = os.environ["FAKE_TMUX_STATE"]
open(os.environ["FAKE_LOG"], "a").write("tmux " + json.dumps(args) + "\\n")
try:
    sessions = json.load(open(state))
except (OSError, ValueError):
    sessions = []
def target():
    return args[args.index("-t") + 1].lstrip("=").split(":")[0]
def save():
    json.dump(sessions, open(state, "w"))
cmd = args[0] if args else ""
if cmd == "list-sessions":
    print("\\n".join(sessions))
    sys.exit(0 if sessions else 1)
if cmd == "has-session":
    sys.exit(0 if target() in sessions else 1)
if cmd == "new-session":
    sessions.append(args[args.index("-s") + 1])
    save()
elif cmd == "kill-session":
    sessions = [s for s in sessions if s != target()]
    save()
elif cmd == "display-message":
    print("claude")
elif cmd == "send-keys":
    sys.exit(0 if target() in sessions else 1)
elif cmd == "capture-pane":         # v2.20.3 (K1): an agent's input box, empty, as the CLI draws it
    print("\\u2500" * 10 + "\\n\\u276f \\n" + "\\u2500" * 10)
"""

FAKE_CONDA = "#!/bin/sh\nexit 1\n"


def sh(*args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=120, **kwargs)


class TwoFactories(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.realpath(tempfile.mkdtemp(prefix="two-factories-"))
        tmp = cls.tmp
        cls.fakes = os.path.join(tmp, "fakes")
        os.makedirs(cls.fakes)
        for name, text in (("sudo", FAKE_SUDO), ("tmux", FAKE_TMUX), ("conda", FAKE_CONDA)):
            path = os.path.join(cls.fakes, name)
            with open(path, "w") as h:
                h.write(text)
            os.chmod(path, 0o755)
        home = os.path.join(tmp, "home")
        os.makedirs(os.path.join(home, "elsewhere"))
        cls.log = os.path.join(tmp, "fake.log")
        env = {k: v for k, v in os.environ.items()
               if k not in ("CLAUDECODE", "FACTORY_TOML", "FACTORY_BIN_DIR", "CLAUDE_PROJECT_DIR", "TMUX")}
        env.update(HOME=home, USER="owner", TZ="UTC", GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.path.join(home, "gitconfig"), XDG_CONFIG_HOME=os.path.join(home, ".config"),
                   XDG_STATE_HOME=os.path.join(home, "state"), XDG_RUNTIME_DIR=os.path.join(home, "run"),
                   FAKE_LOG=cls.log, FAKE_TMUX_STATE=os.path.join(tmp, "tmux.json"),
                   PATH=cls.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        cls.env = env
        cls.etc = os.path.join(tmp, "etc", "managed-settings.json")
        cls.lib = os.path.join(tmp, "lib", "code-factory")

        # one kit, two releases; v10's fence marks its out-of-lane refusals
        cls.kit = os.path.join(tmp, "kit")
        tracked = sh("git", "-C", REPO, "ls-files", "--cached", "--others", "--exclude-standard").stdout.split("\n")
        for rel in tracked:
            if rel and not rel.startswith(("monitor/", "docs/", "examples/", ".github/")):
                dest = os.path.join(cls.kit, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(os.path.join(REPO, rel), dest)
        git = ("git", "-C", cls.kit, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid")
        cls.check(sh("git", "init", "-q", "-b", "main", cls.kit, env=env))
        cls.check(sh(*git, "add", "-A", env=env))
        cls.check(sh(*git, "commit", "-q", "-m", "v2.9.0", env=env))
        cls.check(sh(*git, "tag", "v2.9.0", env=env))
        hook = os.path.join(cls.kit, "hooks", "write_fence", "hook.py")
        with open(hook) as h:
            text = h.read()
        rule = '"OUT_OF_LANE": "an agent writes only its own repo, its own mailbox, letters into inboxes, broadcasts and working files'
        assert text.count(rule) == 1
        with open(hook, "w") as h:
            h.write(text.replace(rule, rule + MARK))
        cls.check(sh(*git, "commit", "-q", "-am", "v2.10.0", env=env))
        cls.check(sh(*git, "tag", "v2.10.0", env=env))
        # V20, the second review of #48 (2): two factories at two releases run separate clones of the kit, as the
        # CHANGELOG tells the owner; `apply kit` refuses to move a checkout another factory runs at another release
        cls.factories = {}
        for name in ("alpha", "beta", "other"):
            clone = os.path.join(tmp, "kit-" + name)
            cls.check(sh("git", "clone", "-q", cls.kit, clone, env=env))
            cls.factories[name] = os.path.join(clone, "bin", "factory")

        cls.roots = {}
        for slug, release in (("alpha", "v2.9.0"), ("beta", "v2.10.0")):
            root = os.path.join(tmp, "projects", slug)
            cls.roots[slug] = root
            os.makedirs(os.path.join(root, "shop"))
            cls.check(cls.run_factory(root, "init", "--yes"))
            cls.check(cls.run_factory(os.path.join(root, "shop"), "new", "trade", "--yes", "--apply"))
            # the trade's crew is one repository, and the vault is a repository too: only the first gets the trigger
            for repo in (os.path.join(root, "shop"), os.path.join(root, "vault")):
                cls.check(sh("git", "init", "-q", "-b", "main", repo, env=env))
                cls.check(sh("git", "-C", repo, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid",
                             "commit", "-q", "--allow-empty", "-m", "start", env=env))
            toml = os.path.join(root, "factory", "factory.toml")
            with open(toml) as h:
                text = h.read()
            text = text.replace('[agents.shop]\n', '[agents.shop]\nenv = "-"\n')
            # the test tree is under /tmp, every agent's temporary lane: the fence is given another one
            text += '\n[spaces.shop]\nroom = "shop"\ndir = "shop"\n'
            text += ('\n[ops]\nmanaged_settings = "%s"\ndispatch_dir = "%s"\nseal_bin = "%s"\nsystem_python = "%s"\n'
                     '\n[fence]\nsystem_temp = "%s"\n'
                     % (cls.etc, cls.lib, os.path.join(tmp, "sbin", "fleet-seal-" + slug), sys.executable,
                        os.path.join(home, "systemp")))
            with open(toml, "w") as h:
                h.write(text)
            cls.check(cls.run_factory(root, "apply", "kit", release, "--yes"))
            cls.check(cls.run_factory(root, "apply", "kit", "forget"))   # V20 (K5): the owner takes the way back away
            meter = os.path.join(root, "_tools", "usage", "meter.json")
            os.makedirs(os.path.dirname(meter), exist_ok=True)
            with open(meter, "w") as h:
                json.dump({"used_percentage": 10, "resets_at": time.time() + 86400, "observed_at": time.time()}, h)
            cls.check(cls.run_factory(root, "up"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def check(result):
        if result.returncode != 0:
            raise AssertionError("exit %d\n%s\n%s" % (result.returncode, result.stdout[-3000:], result.stderr[-3000:]))
        return result

    @classmethod
    def run_factory(cls, cwd, *args):
        mine = [slug for slug, root in getattr(cls, "roots", {}).items()     # a factory's root or its trade's folder
                if os.path.realpath(cwd) in (os.path.realpath(root), os.path.realpath(os.path.join(root, "shop")))]
        return sh(cls.factories[mine[0] if mine else "other"], *args, cwd=cwd, env=cls.env)

    def registry(self):
        with open(os.path.join(self.lib, "factories.json")) as h:
            return json.load(h)

    def fence(self, project, tool, tool_input, cwd=None):
        """Run the installed managed fence command as Claude Code would, for a session whose project is `project`."""
        with open(self.etc) as h:
            settings = json.load(h)
        command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        env = dict(self.env, CLAUDE_PROJECT_DIR=project)
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or project}
        return subprocess.run(command, shell=True, input=json.dumps(payload), capture_output=True, text=True,
                              env=env, timeout=60)

    def snapshot(self, folder):
        out = {}
        for base, _, files in os.walk(folder):
            for name in files:
                path = os.path.join(base, name)
                with open(path, "rb") as h:
                    out[path] = (h.read(), os.stat(path).st_mtime_ns)
        return out

    # ------------------------------------------------------------ sessions

    def test_both_start_with_sessions_of_their_own(self):
        with open(self.env["FAKE_TMUX_STATE"]) as h:
            sessions = json.load(h)
        for slug in ("alpha", "beta"):
            for stem in ("vault", "inspector", "shop"):
                self.assertIn("%s-%s" % (slug, stem), sessions)
            # v18.2 (K7): the orchestrator ran on demand; v19.3 (K1): the planner does, started for a job, never by up
            self.assertNotIn("%s-planner" % slug, sessions)
        self.assertEqual(len(sessions), len(set(sessions)), sessions)
        with open(self.log) as h:
            typed = [json.loads(line[5:]) for line in h if line.startswith("tmux ")]
        # v20.3 (K1): the one sender types the line's text (`-l`), then its Enter alone
        # v21.8 (K1): the line typed names the launch file, which holds the start
        files = [a[a.index("-l") + 1][2:].split("; : >")[0] for a in typed if a[:1] == ["send-keys"] and "-l" in a[:-1]
                 and a[a.index("-l") + 1].startswith(". ")]
        lines = []
        for path in files:
            with open(path) as h:
                lines.append(h.read())
        self.assertTrue(any("claude -n alpha-vault " in line for line in lines), lines)
        self.assertTrue(any("claude -n beta-shop " in line for line in lines), lines)

    def test_a_letter_to_alphas_vault_pokes_alpha_vault_only(self):
        stub_mcp()
        settings = os.path.join(self.tmp, "mailroom.json")
        with open(settings, "w") as h:
            json.dump({"tmux_bin": os.path.join(self.fakes, "tmux"),
                       "projects": {s: {"factory": os.path.join(r, "factory", "factory.toml")} for s, r in self.roots.items()}}, h)
        saved = {k: os.environ.get(k) for k in ("MAILROOM_CONFIG", "FAKE_LOG", "FAKE_TMUX_STATE", "PATH")}
        # v18.7 (K1.4): the kit's poke finds tmux on PATH and holds while the usage gate is shut: alpha's meter is open
        import time
        meter = os.path.join(self.roots["alpha"], "_tools", "usage", "meter.json")
        os.makedirs(os.path.dirname(meter), exist_ok=True)
        with open(meter, "w") as h:
            json.dump({"used_percentage": 10, "resets_at": time.time() + 86400, "observed_at": time.time() - 30}, h)
        os.environ.update(MAILROOM_CONFIG=settings, FAKE_LOG=self.log, FAKE_TMUX_STATE=self.env["FAKE_TMUX_STATE"],
                          PATH=self.fakes + os.pathsep + os.environ.get("PATH", ""))
        try:
            spec = importlib.util.spec_from_file_location("mailroom_two", os.path.join(REPO, "factory_mcp", "server.py"))
            mailroom = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mailroom
            spec.loader.exec_module(mailroom)
            with open(self.log, "a") as h:
                h.write("--- the letter\n")
            sent = mailroom.send_letter("alpha", "owner", "vault", "A first goal", "awareness, no action", "Hello.")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual(sent["filed"][0]["poke"], "poked alpha-vault")      # v18.7 (K1.4): the kit's poke
        with open(self.log) as h:
            after = h.read().split("--- the letter\n", 1)[1]
        self.assertIn('"alpha-vault', after)
        self.assertNotIn("beta-", after)

    # ------------------------------------------------------------ the registry

    def test_the_registry_holds_both(self):
        reg = self.registry()["factories"]
        self.assertEqual(sorted(reg), ["alpha", "beta"])
        for slug, release in (("alpha", "v2.9.0"), ("beta", "v2.10.0")):
            entry = reg[slug]
            root = self.roots[slug]
            self.assertEqual(entry["root"], root)
            self.assertEqual(entry["config"], os.path.join(root, "factory", "factory.toml"))
            self.assertEqual(entry["fence"], os.path.join(root, "_tools", "hooks"))
            self.assertEqual(entry["release"], release)
            self.assertTrue(os.path.isfile(os.path.join(entry["fence"], "write_fence", "hook.py")))
        with open(self.etc) as h:
            managed = h.read()
        self.assertIn(os.path.join(self.lib, "dispatch.py"), managed)
        self.assertNotIn(self.roots["alpha"], managed)
        self.assertNotIn(self.roots["beta"], managed)

    def test_reapplying_alpha_leaves_beta_untouched(self):
        before_entry = self.registry()["factories"]["beta"]
        before_fence = self.snapshot(os.path.join(self.roots["beta"], "_tools", "hooks"))
        with open(self.etc) as h:
            before_managed = h.read()
        try:
            self.check(self.run_factory(self.roots["alpha"], "apply", "kit", "v2.10.0", "--yes"))
            self.check(self.run_factory(self.roots["alpha"], "apply", "kit", "forget"))     # V20 (K5)
            self.assertEqual(self.registry()["factories"]["alpha"]["release"], "v2.10.0")
            self.assertEqual(self.registry()["factories"]["beta"], before_entry)
            self.assertEqual(self.snapshot(os.path.join(self.roots["beta"], "_tools", "hooks")), before_fence)
            with open(self.etc) as h:
                self.assertEqual(h.read(), before_managed)
        finally:
            # back to v9 as the rest of the class expects (v14, K6: going back needs --downgrade)
            self.check(self.run_factory(self.roots["alpha"], "apply", "kit", "v2.9.0", "--yes", "--downgrade"))
            self.check(self.run_factory(self.roots["alpha"], "apply", "kit", "forget"))     # V20 (K5)

    def test_the_registry_refuses_a_second_slug_or_an_overlapping_root(self):
        before = self.registry()
        for where in (os.path.join(self.tmp, "other", "alpha"), os.path.join(self.roots["beta"], "inner")):
            os.makedirs(where)
            self.check(self.run_factory(where, "init", "--yes"))
            toml = os.path.join(where, "factory", "factory.toml")
            with open(toml, "a") as h:
                h.write('\n[ops]\nmanaged_settings = "%s"\ndispatch_dir = "%s"\nseal_bin = "%s"\nsystem_python = "%s"\n'
                        % (self.etc, self.lib, os.path.join(self.tmp, "sbin", "fleet-seal-x" + os.path.basename(where)), sys.executable))
            r = self.run_factory(where, "apply", "kit", "v2.9.0", "--yes")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("alpha" if "other" in where else "beta", r.stderr)
            self.assertEqual(self.registry(), before)

    # ------------------------------------------------------------ the fence

    def test_alphas_trade_cannot_write_into_beta_even_after_cd(self):
        shop, theirs = os.path.join(self.roots["alpha"], "shop"), os.path.join(self.roots["beta"], "shop")
        ok = self.fence(shop, "Write", {"file_path": os.path.join(shop, "notes.md")})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        for tool, tool_input in (("Write", {"file_path": os.path.join(theirs, "notes.md")}),
                                 ("Bash", {"command": "cd %s && touch notes.md" % theirs})):
            r = self.fence(shop, tool, tool_input, cwd=theirs)
            self.assertEqual(r.returncode, 2, tool)
            self.assertIn("[REACH]", r.stderr)              # v2.0.0 (part 6, K2): another factory, whatever the lane
            self.assertIn("Agent: shop", r.stderr)

    def test_each_factory_runs_its_own_releases_fence(self):
        for slug, marked in (("alpha", False), ("beta", True)):
            shop = os.path.join(self.roots[slug], "shop")
            r = self.fence(shop, "Write", {"file_path": os.path.join(self.tmp, "home", "elsewhere", "x.md")})
            self.assertEqual(r.returncode, 2, slug)
            self.assertEqual(MARK in r.stderr, marked, r.stderr)

    def test_the_vault_reads_no_code_through_the_dispatcher(self):
        root = self.roots["alpha"]
        vault, shop = os.path.join(root, "vault"), os.path.join(root, "shop")
        ok = self.fence(vault, "Read", {"file_path": os.path.join(vault, "Home.md")})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        for tool, tool_input in (("Read", {"file_path": os.path.join(shop, "CLAUDE.md")}),
                                 ("Grep", {"pattern": "x", "path": shop}),
                                 ("Bash", {"command": "cat ../shop/CLAUDE.md"})):
            r = self.fence(vault, tool, tool_input)
            self.assertEqual(r.returncode, 2, tool)
            self.assertIn("[CODE_BLIND]", r.stderr)
            self.assertIn("Agent: vault", r.stderr)
        r = self.fence(vault, "Grep", {"pattern": "x", "path": root})      # v21.4: a crew, and the watcher's status file
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertRegex(r.stderr, r"\[(CODE_BLIND|OWNER_FILE)\]")
        r = self.fence(vault, "Bash", {"command": "python3 check.py"})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("[VAULT_BASH]", r.stderr)

    def test_a_trade_reads_its_own_overlay_only_through_the_dispatcher(self):
        root = self.roots["beta"]
        shop, roots = os.path.join(root, "shop"), os.path.join(root, "vault", "_roots")
        ok = self.fence(shop, "Read", {"file_path": os.path.join(roots, "shop.md")})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        r = self.fence(shop, "Read", {"file_path": os.path.join(roots, "vault.md")})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("[OVERLAY]", r.stderr)

    def test_the_registry_says_each_factory_has_its_read_hook(self):
        for slug in ("alpha", "beta"):
            entry = self.registry()["factories"][slug]
            self.assertIs(entry["read"], True)
            self.assertTrue(os.path.isfile(os.path.join(entry["fence"], "read_fence", "hook.py")))

    def test_a_missing_read_hook_the_registry_expects_is_refused(self):
        entry = self.registry()["factories"]["alpha"]
        hook = os.path.join(entry["fence"], "read_fence", "hook.py")
        moved = hook + ".moved"
        os.rename(hook, moved)
        try:
            vault = os.path.join(self.roots["alpha"], "vault")
            r = self.fence(vault, "Read", {"file_path": os.path.join(vault, "Home.md")})
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("read hook", r.stderr)
            w = self.fence(vault, "Write", {"file_path": os.path.join(vault, "x.md")})   # writes judge as before
            self.assertEqual(w.returncode, 0, w.stderr)
        finally:
            os.rename(moved, hook)

    # ------------------------------------------------------------ the merge trigger (V7)

    def git(self, repo, *args):
        return self.check(sh("git", "-C", repo, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid",
                             *args, env=self.env))

    def records(self, slug):
        """v19.4 (K4): the merge trigger's records in a factory's merges folder: {file name: text}."""
        folder = os.path.join(self.roots[slug], "_tools", "merges")
        out = {}
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name)) as h:
                out[name] = h.read()
        return out

    def typed(self):
        """The literal lines the fake tmux was asked to type."""
        out = []
        with open(self.log) as h:
            for line in h:
                if line.startswith("tmux "):
                    args = json.loads(line[5:])
                    if args[:1] == ["send-keys"] and "-l" in args:
                        out.append(args[args.index("-l") + 1])
        return out

    def test_each_crew_repository_points_at_its_own_factory_s_hooks(self):
        for slug in ("alpha", "beta"):
            shop = os.path.join(self.roots[slug], "shop")
            r = sh("git", "-C", shop, "config", "--get", "core.hooksPath", env=self.env)
            self.assertEqual(r.stdout.strip(), os.path.join(self.lib, "githooks", slug))
            vault = sh("git", "-C", os.path.join(self.roots[slug], "vault"), "config", "--get", "core.hooksPath", env=self.env)
            self.assertEqual(vault.stdout.strip(), "", "the vault's commits are not merges the inspector checks")
            planted = [n for n in os.listdir(os.path.join(shop, ".git", "hooks")) if not n.endswith(".sample")]
            self.assertEqual(planted, [], "no hook file lives in any repository")

    def test_a_commit_on_the_tracked_branch_is_recorded_for_its_own_factory_only(self):
        shop = os.path.join(self.roots["alpha"], "shop")
        before, typed = self.records("beta"), len(self.typed())
        self.git(shop, "commit", "-q", "--allow-empty", "-m", "a change")
        sha = self.git(shop, "rev-parse", "HEAD").stdout.strip()
        self.assertEqual(self.records("alpha")[shop.replace("/", "~")], "%s %s\n" % (sha, shop))
        self.assertEqual(self.records("beta"), before)
        self.assertEqual(self.typed()[typed:], [], "v2.19.4 (K4): nothing is typed into any session")

    def test_another_branch_is_recorded_only_once_it_merges(self):
        shop = os.path.join(self.roots["beta"], "shop")
        self.git(shop, "switch", "-q", "-c", "feature")
        before = self.records("beta")
        self.git(shop, "commit", "-q", "--allow-empty", "-m", "on a branch")
        self.assertEqual(self.records("beta"), before)
        self.git(shop, "switch", "-q", "main")
        self.git(shop, "merge", "-q", "--ff-only", "feature")
        sha = self.git(shop, "rev-parse", "HEAD").stdout.strip()
        self.assertEqual(self.records("beta"), dict(before, **{shop.replace("/", "~"): "%s %s\n" % (sha, shop)}))

    def test_a_commit_from_a_linked_worktree_is_recorded_with_the_repository_s_own_path(self):
        # the v10 review: show-toplevel names the worktree, which the hook did not know
        shop = os.path.join(self.roots["alpha"], "shop")
        worktree = os.path.join(self.tmp, "shop-worktree")
        self.git(shop, "switch", "-q", "-c", "side")
        self.git(shop, "worktree", "add", "-q", worktree, "main")
        try:
            self.git(worktree, "commit", "-q", "--allow-empty", "-m", "from the worktree")
            sha = self.git(worktree, "rev-parse", "HEAD").stdout.strip()
            self.assertEqual(self.records("alpha")[shop.replace("/", "~")], "%s %s\n" % (sha, shop))
        finally:
            self.git(shop, "worktree", "remove", "--force", worktree)
            self.git(shop, "switch", "-q", "main")

    def test_a_vault_commit_is_recorded_nowhere(self):
        before = self.records("alpha")
        self.git(os.path.join(self.roots["alpha"], "vault"), "commit", "-q", "--allow-empty", "-m", "a spec")
        self.assertEqual(self.records("alpha"), before)

    def test_a_session_outside_both_is_let_through(self):
        elsewhere = os.path.join(self.tmp, "home", "elsewhere")
        r = self.fence(elsewhere, "Write", {"file_path": os.path.join(self.roots["alpha"], "shop", "x.md")})
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_a_session_in_a_root_but_no_agent_is_refused(self):
        root = self.roots["alpha"]
        r = self.fence(root, "Write", {"file_path": os.path.join(root, "notes.md")})
        self.assertEqual(r.returncode, 2, r.stderr)
        read = self.fence(root, "Read", {"file_path": os.path.join(root, "notes.md")})
        self.assertEqual(read.returncode, 0, read.stderr)

    def test_an_unreadable_registry_is_refused(self):
        broken = os.path.join(self.tmp, "broken")
        os.makedirs(broken)
        shutil.copy2(os.path.join(self.lib, "dispatch.py"), broken)
        for text in (None, "{not json"):
            registry = os.path.join(broken, "factories.json")
            if text is not None:
                with open(registry, "w") as h:
                    h.write(text)
            payload = {"tool_name": "Write", "tool_input": {"file_path": "/tmp/x"}, "cwd": "/tmp"}
            r = subprocess.run([sys.executable, os.path.join(broken, "dispatch.py")], input=json.dumps(payload),
                               capture_output=True, text=True, env=dict(self.env, CLAUDE_PROJECT_DIR=os.path.join(self.tmp, "home")))
            self.assertEqual(r.returncode, 2, text)
            self.assertIn("registry", r.stderr)


if __name__ == "__main__":
    unittest.main()
