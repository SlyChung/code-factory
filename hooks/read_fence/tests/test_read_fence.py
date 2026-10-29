"""Tests for hooks/read_fence/hook.py: the vault reads no code, a trade reads no overlay but its own (V5).

Each case runs the hook as a process against a throwaway factory, as the dispatcher does. Exit 0 is allowed, 2 refused.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(os.path.dirname(HERE), "hook.py")

CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.shop]
type = "trade"
dir = "shop"
also_dirs = ["site"]

[agents.store]
type = "trade"
dir = "lib/store"

[agents.millwright]
type = "millwright"
dir = "factory"
"""


class ReadFence(unittest.TestCase):
    def setUp(self):
        self.sb = os.path.realpath(tempfile.mkdtemp(prefix="read-fence-test-"))
        self.addCleanup(shutil.rmtree, self.sb, ignore_errors=True)
        self.root = os.path.join(self.sb, "toyworks")
        for rel, text in (("vault/Home.md", "home"), ("vault/Specs/Clock.md", "spec"), ("vault/_roots/shop.md", "own"),
                          ("vault/_roots/store.md", "other"), ("vault/_roots/vault.md", "the vault's"),
                          ("vault/_roots/STYLE.md", "shared, imported by overlays"), ("shop/app.py", "code"),
                          ("shop/tests/test_app.py", "tests"), ("site/index.html", "code"), ("lib/store/db.py", "code"),
                          ("mail/vault/2026-10-29-shop-clock-t2-q.md", "a letter"), ("factory/orchestrator/notes.md", "x")):
            path = self.P(rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(text)
        os.symlink(self.P("shop/app.py"), self.P("vault/Specs/app-link.py"))
        self.toml = self.P("factory/factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root))

    def P(self, rel):
        return os.path.join(self.root, rel)

    def run_hook(self, agent, tool, tool_input, cwd=None, args=None, stdin=None, env=None):
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or self.dir_of(agent)}
        argv = [sys.executable, HOOK] + (args if args is not None else ["--agent", agent]) + ["--config", self.toml]
        r = subprocess.run(argv, input=stdin if stdin is not None else json.dumps(payload), capture_output=True, text=True,
                           env=dict(os.environ, HOME=self.sb, **(env or {})), timeout=60)
        return r.returncode, r.stderr

    def dir_of(self, agent):
        return {"vault": self.P("vault"), "shop": self.P("shop"), "store": self.P("lib/store"),
                "orchestrator": self.P("factory/orchestrator"), "inspector": self.P("factory/inspector"),
                "millwright": self.P("factory")}.get(agent, self.root)

    def allowed(self, agent, tool, tool_input, **kw):
        code, err = self.run_hook(agent, tool, tool_input, **kw)
        self.assertEqual(code, 0, "%s %s %r refused: %s" % (agent, tool, tool_input, err))

    def refused(self, agent, tool, tool_input, rule, **kw):
        code, err = self.run_hook(agent, tool, tool_input, **kw)
        self.assertEqual(code, 2, "%s %s %r allowed" % (agent, tool, tool_input))
        self.assertIn("[%s]" % rule, err)
        return err


class TheVaultReadsNoCode(ReadFence):
    def test_the_file_tools_on_its_own_pages_and_the_mail(self):
        self.allowed("vault", "Read", {"file_path": self.P("vault/Specs/Clock.md")})
        self.allowed("vault", "Read", {"file_path": self.P("mail/vault/2026-10-29-shop-clock-t2-q.md")})
        self.allowed("vault", "Grep", {"pattern": "x"})
        self.allowed("vault", "Grep", {"pattern": "x", "path": self.P("vault")})
        self.allowed("vault", "Glob", {"pattern": "**/*.md"})
        self.allowed("vault", "Glob", {"pattern": "*.md", "path": self.P("mail")})

    def test_the_file_tools_on_a_crew_s_repository(self):
        for path in ("shop/app.py", "shop/tests/test_app.py", "site/index.html", "lib/store/db.py"):
            with self.subTest(path=path):
                err = self.refused("vault", "Read", {"file_path": self.P(path)}, "CODE_BLIND")
                self.assertIn("Agent: vault", err)
        self.refused("vault", "Read", {"file_path": self.P("vault/../shop/app.py")}, "CODE_BLIND")
        self.refused("vault", "Read", {"file_path": self.P("vault/Specs/app-link.py")}, "CODE_BLIND")
        self.refused("vault", "Grep", {"pattern": "x", "path": self.P("shop")}, "CODE_BLIND")
        self.refused("vault", "Grep", {"pattern": "x", "path": self.root}, "CODE_BLIND")   # a search over every crew
        self.refused("vault", "Grep", {"pattern": "x", "path": self.P("lib")}, "CODE_BLIND")
        self.refused("vault", "Glob", {"pattern": "**/*.py", "path": self.root}, "CODE_BLIND")
        self.refused("vault", "Glob", {"pattern": self.P("shop") + "/**"}, "CODE_BLIND")
        self.refused("vault", "Glob", {"pattern": "../shop/*.py"}, "CODE_BLIND")

    def test_bash_on_the_allowed_list(self):
        for command in ("ls", "ls -la Specs", "cat Home.md", "head -5 Home.md | wc -l", "grep -rn clock Specs",
                        "find Specs -name '*.md'", "git status", "git log -p -- Specs", "git add Specs/Clock.md",
                        "git commit -m 'spec: the clock'", "git diff HEAD~1", "git show HEAD:Home.md", "mkdir -p Decisions",
                        "mv Specs/Clock.md Specs/Tick.md", "pwd", "echo done", "cat ../mail/vault/*.md",
                        "cd Specs && ls", "wc -w Specs/*.md | sort -n"):
            with self.subTest(command=command):
                self.allowed("vault", "Bash", {"command": command})

    def test_bash_that_reads_a_crew(self):
        for command in ("cat ../shop/app.py", "head %s" % self.P("lib/store/db.py"), "grep -rn x ..", "grep -rn x ../lib",
                        "cd ../shop && git log", "cd ../shop && ls", "git -C ../shop log", "ls -R ..", "find .. -name '*.py'",
                        "cat Specs/app-link.py", "diff Home.md ../shop/app.py", "cp ../shop/app.py Specs/", "wc -l ../site/*"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "CODE_BLIND")

    def test_bash_off_the_allowed_list(self):
        for command in ("python3 check.py", "bash -c ls", "sh check.sh", "node x.js", "perl -e 1", "awk '{print}' Home.md",
                        "sed -n 1p Home.md", "xargs cat < list.txt", "env GIT_PAGER=cat git log", "make", "./check.sh",
                        "f(){ ls; }; f", "timeout 5 ls", "less Home.md"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "VAULT_BASH")

    def test_bash_the_hook_cannot_read_through(self):
        for command in ("cat $F", "cat $(cat list.txt)", "ls `pwd`/..", "X=1 git log", "GIT_PAGER=cat git log",
                        "git -c alias.x='!cat ../shop/app.py' x", "git config core.pager cat", "git difftool",
                        "git submodule foreach ls", "git --exec-path=/tmp log", "git --git-dir=../shop/.git log",
                        "git --work-tree=../shop status", "find . -exec cat {} +", "find . -execdir ls \\;",
                        "grep -R x .", "rg -L x", "find -L . -name x", "tree -l"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "VAULT_BASH")


class ATradeReadsOnlyItsOwnOverlay(ReadFence):
    def test_its_own_overlay_the_shared_pages_and_the_spec(self):
        for path in ("vault/_roots/shop.md", "vault/_roots/STYLE.md", "vault/Specs/Clock.md", "vault/Home.md",
                     "shop/app.py", "lib/store/db.py"):
            with self.subTest(path=path):
                self.allowed("shop", "Read", {"file_path": self.P(path)})
        self.allowed("shop", "Grep", {"pattern": "x", "path": self.P("vault/Specs")})
        self.allowed("shop", "Grep", {"pattern": "x", "path": self.P("vault/_roots/shop.md")})
        self.allowed("shop", "Glob", {"pattern": "*.md", "path": self.P("vault/_roots")})   # names are not overlays

    def test_another_agent_s_overlay(self):
        for path in ("vault/_roots/store.md", "vault/_roots/vault.md", "vault/Specs/../_roots/store.md"):
            with self.subTest(path=path):
                err = self.refused("shop", "Read", {"file_path": self.P(path)}, "OVERLAY")
                self.assertIn("Agent: shop", err)
        self.refused("store", "Read", {"file_path": self.P("vault/_roots/shop.md")}, "OVERLAY")
        for path in ("vault", "vault/_roots", self.root):
            with self.subTest(grep=path):
                self.refused("shop", "Grep", {"pattern": "x", "path": self.P(path)}, "OVERLAY")

    def test_bash_names_another_overlay(self):
        for command in ("cat ../vault/_roots/store.md", "grep -rn x ../vault", "grep x ../vault/_roots/*.md",
                        "python3 tool.py ../vault/_roots/vault.md"):
            with self.subTest(command=command):
                self.refused("shop", "Bash", {"command": command}, "OVERLAY")
        for command in ("python3 -m pytest", "cat ../vault/_roots/shop.md", "grep -rn x ../vault/Specs", "make test"):
            with self.subTest(command=command):
                self.allowed("shop", "Bash", {"command": command})


class TheRestReadEverything(ReadFence):
    def test_orchestrator_inspector_millwright(self):
        for agent in ("orchestrator", "inspector", "millwright"):
            for path in ("vault/_roots/store.md", "shop/app.py", "vault/Specs/Clock.md"):
                with self.subTest(agent=agent, path=path):
                    self.allowed(agent, "Read", {"file_path": self.P(path)})
            self.allowed(agent, "Grep", {"pattern": "x", "path": self.root})
            self.allowed(agent, "Bash", {"command": "python3 x.py && cat %s" % self.P("shop/app.py")})


class Managed(ReadFence):
    def test_the_session_s_project_decides_who_reads(self):
        managed = ["--managed", "--strict"]
        err = self.refused("vault", "Read", {"file_path": self.P("shop/app.py")}, "CODE_BLIND", args=managed,
                           env={"CLAUDE_PROJECT_DIR": self.P("vault")})
        self.assertIn("Agent: vault", err)
        self.allowed("vault", "Read", {"file_path": self.P("shop/app.py")}, args=managed,
                     env={"CLAUDE_PROJECT_DIR": self.P("shop")})
        # a session in the root but no agent's lane reads, as it always has; one outside the factory too
        self.allowed("vault", "Read", {"file_path": self.P("shop/app.py")}, args=managed, env={"CLAUDE_PROJECT_DIR": self.root})
        self.allowed("vault", "Read", {"file_path": self.P("shop/app.py")}, args=["--managed"],
                     env={"CLAUDE_PROJECT_DIR": self.sb})

    def test_tools_that_read_nothing_pass(self):
        self.allowed("vault", "Write", {"file_path": self.P("shop/app.py"), "content": "x"})   # writes are the write fence's
        self.allowed("vault", "TodoWrite", {"todos": []})


class FailsClosed(ReadFence):
    def test_bad_input_and_settings(self):
        code, err = self.run_hook("vault", "Read", {}, stdin="not json")
        self.assertEqual(code, 2)
        self.assertIn("[FAIL_CLOSED]", err)
        code, err = self.run_hook("vault", "Read", {"file_path": 7})
        self.assertEqual(code, 2)
        self.assertIn("[FAIL_CLOSED]", err)
        code, err = self.run_hook("vault", "Bash", {})
        self.assertEqual(code, 2)
        self.assertIn("[FAIL_CLOSED]", err)
        with open(self.toml, "a") as h:
            h.write("\n[agents.bad]\ntype = \"wizard\"\n")
        code, err = self.run_hook("vault", "Read", {"file_path": self.P("vault/Home.md")})
        self.assertEqual(code, 2)
        self.assertIn("[FAIL_CLOSED]", err)

    def test_an_unknown_agent_and_a_wrong_scanner(self):
        code, err = self.run_hook("ghost", "Read", {"file_path": self.P("vault/Home.md")})
        self.assertEqual(code, 2)
        self.assertIn("[FAIL_CLOSED]", err)


if __name__ == "__main__":
    unittest.main()
