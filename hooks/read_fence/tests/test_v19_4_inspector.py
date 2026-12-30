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
                self.assertIn("order-inspector", err)      # v22.2 (K1): one for each report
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
        self.allowed("inspector", "Read", {"file_path": self.P("mail/vault/2026-10-29-shop-t2-q.md")})
        self.allowed("inspector", "Glob", {"pattern": "**/*.py", "path": self.P("shop")})      # names, not text
        self.allowed("inspector", "LS", {"path": self.P("shop")})
        for command in ("ls %s" % self.P("shop"),
                        "git -C %s log --oneline -5" % self.P("shop"),
                        "git -C %s rev-parse HEAD" % self.P("shop"),
                        "factory table check %s" % self.P("shop/app.py"),
                        "factory check citations",
                        "factory board show wo%d" % 7):
            with self.subTest(command=command):
                self.allowed("inspector", "Bash", {"command": command})

    def test_an_order_s_own_copy_is_a_crew_s(self):
        """v2.0.0 (part 3, K1): the work is in <copies_dir>/<space>/<order>, outside every trade's folder."""
        with open(self.toml, "a") as h:
            h.write('\n[spaces.shop]\nroom = "shop"\ndir = "shop"\n')
        at = "_copies/shop/p1-t2-wo7-keep-old-store/app.py"
        os.makedirs(os.path.dirname(self.P(at)))
        with open(self.P(at), "w") as h:
            h.write("x = 1\n")
        self.refused("inspector", "Read", {"file_path": self.P(at)}, "INSPECTOR_OWN")
        self.refused("inspector", "Bash", {"command": "cat " + self.P(at)}, "INSPECTOR_OWN")
        self.refused("vault", "Read", {"file_path": self.P(at)}, "CODE_BLIND")
        self.allowed("inspector", "Read", {"file_path": self.P(at)}, extra=SUB)
        self.allowed("shop", "Read", {"file_path": self.P(at)})

    def test_unreadable_text_naming_a_crew_is_refused(self):
        self.refused("inspector", "Bash", {"command": "cat %s/app.py | (" % self.P("shop")}, "INSPECTOR_OWN")



class Review46(Inspector):
    """The review of #46 (finding 2): `git log` is allowed for what changed, never for the code. Its flags that print a
    commit's content (a patch, a line range, a word diff, a merge's diff) are refused in the inspector's own session,
    in a crew's folder or naming one; its subagents still run them."""

    PRINTS_CODE = ("log -p -1", "log --patch HEAD~1..HEAD -- tests", "log -L 1,40:app.py", "log -L:f:app.py",
                   "log -u -1", "log -U5 -1", "log --unified=3 -1", "log --word-diff -1", "log --color-words -1",
                   "log --cc -1", "log -m -1", "log -c -1", "log --diff-merges=on -1", "log --remerge-diff -1",
                   "log -1p", "log --patch-with-stat -1", "shortlog -p")

    def test_the_flags_that_print_code_are_refused(self):
        for args in self.PRINTS_CODE:
            with self.subTest(args=args):
                self.refused("inspector", "Bash", {"command": "git -C %s %s" % (self.P("shop"), args)}, "INSPECTOR_OWN")
        self.refused("inspector", "Bash", {"command": "git log -p -1"}, "INSPECTOR_OWN", cwd=self.P("shop"))

    def test_what_changed_is_still_read(self):
        for args in ("log --oneline -5", "log --stat -1", "log --name-only -3", "log --name-status -1",
                     "log --format=%H%x09%s -n 5", "log -S needle --oneline", "log --since=2.days --author=x --oneline",
                     "log -1 --no-patch"):
            with self.subTest(args=args):
                self.allowed("inspector", "Bash", {"command": "git -C %s %s" % (self.P("shop"), args)})

    def test_its_subagents_still_run_them(self):
        self.allowed("inspector", "Bash", {"command": "git -C %s log -p -1" % self.P("shop")}, extra=SUB)


class Review46b(Inspector):
    """The second review of #46 (2): `git log` and `shortlog` in the inspector's own session take only options known to
    print no code (an allow-list, not a list of bad flags), judged after the subcommand, so git's own `-c` is no
    option of log's; and a variable assignment or an option's value that names a crew is refused, as a path is."""

    def test_options_off_the_list_are_refused(self):
        shop = self.P("shop")
        for args in ("log --dd -1", "log --binary -1", "log --check -1", "log --full-diff -p -1", "log --raw -1",
                     "log --ext-diff -1", "log --some-new-option -1", "shortlog -p"):
            with self.subTest(args=args):
                self.refused("inspector", "Bash", {"command": "git -C %s %s" % (shop, args)}, "INSPECTOR_OWN")

    def test_an_assignment_or_a_value_naming_a_crew_is_refused(self):
        shop = self.P("shop")
        for command in ("GIT_DIR=%s/.git git show HEAD:app.py" % shop,
                        "env GIT_DIR=%s/.git git show HEAD:app.py" % shop,
                        "export GIT_DIR=%s/.git; git show HEAD:app.py" % shop,
                        "GIT_WORK_TREE=%s git log --oneline" % shop,
                        "git --git-dir=%s/.git show HEAD:app.py" % shop,
                        "git --work-tree=%s --git-dir=%s/.git cat-file -p HEAD:app.py" % (shop, shop)):
            with self.subTest(command=command):
                self.refused("inspector", "Bash", {"command": command}, "INSPECTOR_OWN")

    def test_what_changed_is_still_read_and_git_s_own_options_are_its_own(self):
        shop = self.P("shop")
        for args in ("-c color.ui=never -C %s log --oneline -1" % shop, "-C %s shortlog -sn HEAD" % shop,
                     "-C %s shortlog -s -n -e" % shop, "-C %s log --author x --grep y --oneline" % shop,
                     "-C %s log -n 5 --pretty=format:%%h --date=short -- tests" % shop,
                     "-C %s log -G pattern --oneline --since 2.days" % shop, "-C %s log -3 --decorate" % shop,
                     "-C %s log --format=%%H --first-parent main..HEAD" % shop):
            with self.subTest(args=args):
                self.allowed("inspector", "Bash", {"command": "git " + args})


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
