"""v19.4 (K2): the inspector reads no repository's code or tests in its own session; its subagents do.

A tool call made inside a subagent carries agent_id in the hook's input (the CLI's hooks documentation); one from the
inspector's own session carries none. In its own session the read hook refuses a read of a file in any trade's crew,
a search over one, and a command run in one or naming one, and names the subagent to brief (INSPECTOR_OWN). A listing
of a crew's names, `git log` and its kind (what changed, never the code), and the kit's own `factory` commands are
allowed. The same reads from a subagent (agent_id set) are allowed. What a script opens without naming it is not seen:
the charter carries that part.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_read_fence as T  # noqa: E402

CONFIG = T.CONFIG + """
[agents.inspector]
type = "inspector"
dir = "factory/inspector"
"""
SUB = {"agent_id": "a1b2c3", "agent_type": "test-runner"}


class Inspector(T.ReadFence):
    def setUp(self):
        super().setUp()
        os.makedirs(self.P("factory/inspector"), exist_ok=True)
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root))


class ItsOwnSession(Inspector):
    def test_the_file_tools_on_a_crew_are_refused_and_name_the_subagent(self):
        for path in ("shop/app.py", "shop/tests/test_app.py", "site/index.html", "lib/store/db.py"):
            with self.subTest(path=path):
                err = self.refused("inspector", "Read", {"file_path": self.P(path)}, "INSPECTOR_OWN")
                self.assertIn("test-runner", err)
                self.assertIn("code-checker", err)
        self.refused("inspector", "Grep", {"pattern": "x", "path": self.P("shop")}, "INSPECTOR_OWN")
        self.refused("inspector", "Grep", {"pattern": "x", "path": self.root}, "INSPECTOR_OWN")

    def test_a_command_that_reads_or_runs_in_a_crew_is_refused(self):
        for command in ("cat %s" % self.P("shop/app.py"),
                        "grep -r x %s" % self.P("lib"),
                        "git -C %s show HEAD:app.py" % self.P("shop"),
                        "git -C %s diff HEAD~1" % self.P("shop"),
                        "pytest %s" % self.P("shop/tests"),
                        "cd %s && python3 -m pytest" % self.P("shop")):
            with self.subTest(command=command):
                self.refused("inspector", "Bash", {"command": command}, "INSPECTOR_OWN")
        self.refused("inspector", "Bash", {"command": "python3 -m pytest"}, "INSPECTOR_OWN", cwd=self.P("shop"))

    def test_what_it_still_does_in_its_own_session(self):
        self.allowed("inspector", "Read", {"file_path": self.P("vault/Specs/Clock.md")})
        self.allowed("inspector", "Read", {"file_path": self.P("mail/vault/2026-10-29-shop-clock-t2-q.md")})
        self.allowed("inspector", "Glob", {"pattern": "**/*.py", "path": self.P("shop")})      # names, not text
        self.allowed("inspector", "LS", {"path": self.P("shop")})
        for command in ("ls %s" % self.P("shop"),
                        "git -C %s log --oneline -5" % self.P("shop"),
                        "git -C %s rev-parse HEAD" % self.P("shop"),
                        "factory table check %s" % self.P("shop/app.py"),
                        "factory check citations",
                        "factory board show wo-%d" % 7):
            with self.subTest(command=command):
                self.allowed("inspector", "Bash", {"command": command})

    def test_unreadable_text_naming_a_crew_is_refused(self):
        self.refused("inspector", "Bash", {"command": "cat %s/app.py | (" % self.P("shop")}, "INSPECTOR_OWN")


class ItsSubagents(Inspector):
    def test_the_same_reads_from_a_subagent_are_allowed(self):
        self.allowed("inspector", "Read", {"file_path": self.P("shop/app.py")}, extra=SUB)
        self.allowed("inspector", "Grep", {"pattern": "x", "path": self.P("shop")}, extra=SUB)
        for command in ("git -C %s show HEAD:app.py" % self.P("shop"), "pytest %s" % self.P("shop/tests")):
            with self.subTest(command=command):
                self.allowed("inspector", "Bash", {"command": command}, extra=SUB)

    def test_an_agent_id_that_is_not_a_name_is_the_own_session(self):
        for bad in ("", None, 7, ["a"]):
            with self.subTest(bad=bad):
                self.refused("inspector", "Read", {"file_path": self.P("shop/app.py")}, "INSPECTOR_OWN",
                             extra={"agent_id": bad})

    def test_other_types_are_unchanged(self):
        self.allowed("millwright", "Read", {"file_path": self.P("shop/app.py")})
        self.allowed("shop", "Read", {"file_path": self.P("lib/store/db.py")})


if __name__ == "__main__":
    unittest.main()
