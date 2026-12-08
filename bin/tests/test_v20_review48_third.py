#!/usr/bin/env python3
"""V20, the third review of #48 (package 11), the rehearsal half.

  1. (blocking) The clone's `factory` was first only on the PATH of the shell factory-up types an agent's start
     command into. Claude Code runs the agent's Bash commands in a shell rebuilt from the user's rc file, so a
     ~/.bashrc that prepends ~/.local/bin (install.sh's own advice) puts the link install.sh made, the real factory's
     checkout, first again: the rehearsal's agents ran v18 and nothing said so. Before it starts an agent, factory-up
     asks the user's shell, built that way (the rc file sourced, and the shell run interactive), which `factory` it
     finds with this kit's bin first; anything but this kit's own refuses the start and names the rc file. Make asks
     the same before it makes anything, when it is to start the rehearsal.
  4. A second make with the prefix of a rehearsal made with --no-start (not yet registered, not running) was let
     through. Make refuses a prefix another rehearsal's marker names, in the folder beside this one or the default.
  5. --dispatch-dir, the tests' own way to a dispatch folder, is no longer in make's usage.

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    python3 -m unittest discover -s bin/tests -p 'test_v20_review48_third.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import test_factory_up as U  # noqa: E402
from test_v20_rehearsal import KIT, Machine, free_port  # noqa: E402
import rehearsal  # noqa: E402

BIN = os.path.join(KIT, "bin")
PREPEND = 'export PATH="$HOME/.local/bin:$PATH"\n'                       # install.sh's own advice
GUARDED = 'case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH";; esac\n'
APPENDED = 'export PATH="$PATH:$HOME/.local/bin"\n'


def another_factory(home, tmp):
    """~/.local/bin/factory, a link to another checkout's factory, the way install.sh links it."""
    other = os.path.join(tmp, "another-kit", "bin")
    os.makedirs(other)
    with open(os.path.join(other, "factory"), "w") as h:
        h.write("#!/bin/sh\necho 'factory: unknown command' >&2; exit 2\n")
    os.chmod(os.path.join(other, "factory"), 0o755)
    local = os.path.join(home, ".local", "bin")
    os.makedirs(local)
    os.symlink(os.path.join(other, "factory"), os.path.join(local, "factory"))
    return local, os.path.join(other, "factory")


def rc(home, text):
    with open(os.path.join(home, ".bashrc"), "w") as h:
        h.write(text)


class Problem(unittest.TestCase):
    """1. own_factory.problem: None when the tool's shell finds this kit's factory, else why."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-own-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.local, self.other = another_factory(self.home, self.tmp)
        self.env = {"HOME": self.home, "SHELL": "/bin/bash", "PATH": self.local + os.pathsep + "/usr/bin:/bin",
                    "TERM": "dumb"}

    def problem(self):
        import own_factory
        return own_factory.problem(BIN, self.env)

    def test_no_rc_file_finds_this_kit(self):
        self.assertIsNone(self.problem())

    def test_an_rc_that_prepends_another_factory_s_folder_is_named(self):
        rc(self.home, PREPEND)
        why = self.problem()
        self.assertIsNotNone(why)
        self.assertIn(os.path.join(self.home, ".bashrc"), why)
        self.assertIn(self.other, why)
        self.assertIn(os.path.join(BIN, "factory"), why)

    def test_a_guarded_line_keeps_this_kit_first(self):
        rc(self.home, GUARDED)
        self.assertIsNone(self.problem())

    def test_an_appended_line_keeps_this_kit_first(self):
        rc(self.home, APPENDED)
        self.assertIsNone(self.problem())

    def test_a_line_only_an_interactive_shell_reaches_is_not_the_tool_s(self):
        """The fourth review (3) reversed this: the tool's shell is a login shell, not an interactive one, so the line
        is never reached (test_v20_review48_fourth_rehearsal.LoginShell)."""
        rc(self.home, 'case $- in *i*) ;; *) return;; esac\n' + PREPEND)    # the shape of Ubuntu's own ~/.bashrc
        self.assertIsNone(self.problem())

    def test_an_alias_is_not_this_kit_s_factory(self):
        rc(self.home, "alias factory=/bin/true\n")
        self.assertIn("alias", self.problem() or "")

    def test_an_rc_that_ends_the_shell_cannot_be_told_and_refuses(self):
        rc(self.home, "exit 0\n")
        self.assertIn("could not tell", self.problem() or "")


class UpRefuses(U.Sandbox):
    """1. factory-up starts no agent whose Bash tool would find another `factory`, and says why."""

    def setUp(self):
        super().setUp()
        self.make_env("toy_builders")
        self.home = os.path.join(self.sb, "home")
        os.makedirs(self.home)
        self.local, self.other = another_factory(self.home, self.sb)
        self.path = self.path + os.pathsep + self.local

    def test_an_rc_that_puts_another_factory_first_starts_nothing(self):
        rc(self.home, PREPEND)
        code, out, err = self.run_up("up", "builders", HOME=self.home, SHELL="/bin/bash")
        self.assertNotEqual(code, 0, out)
        self.assertIn(os.path.join(self.home, ".bashrc"), err)
        self.assertIn("not started", err)
        self.assertEqual(self.launched(), {})

    def test_a_guarded_rc_starts_the_agent_with_this_kit_first(self):
        rc(self.home, GUARDED)
        code, out, err = self.run_up("up", "builders", HOME=self.home, SHELL="/bin/bash")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.launched()["builders"]["path"].split(os.pathsep)[0], U.BIN)


class MakeAsksFirst(unittest.TestCase):
    """1. Make, when it is to start the rehearsal, refuses before it makes anything; 4. one prefix, one rehearsal;
    5. --dispatch-dir is not in the usage."""

    def setUp(self):
        self.m = Machine(self.addCleanup)
        self.home = self.m.env["HOME"]
        self.out, self.err, self.calls = [], [], []

    def run_make(self, *extra, root=None):
        def run(argv, **kw):                     # apply kit and up start sessions: recorded, never run
            words = [os.path.basename(a) for a in argv]
            if words[2:4] == ["apply", "kit"] or words[2:3] == ["up"]:
                self.calls.append(" ".join(words[2:]))
                return subprocess.CompletedProcess(argv, 0)
            return subprocess.run(argv, **kw)
        env = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.m.env)
        try:
            return rehearsal.main(["make", "--dir", root or self.m.rh, "--port", str(free_port()), "--dispatch-dir",
                                   self.m.dispatch] + list(extra), out=self.out.append, err=self.err.append, ask=None,
                                  run=run)
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_an_rc_that_puts_another_factory_first_makes_nothing(self):
        local, _ = another_factory(self.home, self.m.tmp)
        self.m.env["PATH"] += os.pathsep + local
        rc(self.home, PREPEND)
        self.assertEqual(self.run_make("--apply", "--yes"), 2, self.out)
        said = "\n".join(self.err)
        self.assertIn(os.path.join(self.home, ".bashrc"), said)
        self.assertIn("Nothing was made", said)
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual(self.calls, [])

    def test_with_this_kit_first_it_makes_and_starts(self):
        self.assertEqual(self.run_make("--apply", "--yes"), 0, self.err)
        self.assertEqual(len(self.calls), 2, self.calls)

    def test_a_second_rehearsal_with_a_made_one_s_prefix_is_refused(self):
        self.assertEqual(self.run_make("--apply", "--no-start"), 0, self.err)
        second = os.path.join(self.m.tmp, "rh2")
        self.assertEqual(self.run_make("--apply", "--no-start", root=second), 2, self.out)
        said = "\n".join(self.err)
        self.assertIn(os.path.join(self.m.rh, rehearsal.MARKER), said)
        self.assertFalse(os.path.exists(second))

    def test_another_prefix_beside_it_is_let_through(self):
        self.assertEqual(self.run_make("--apply", "--no-start"), 0, self.err)
        second = os.path.join(self.m.tmp, "rh2")
        self.assertEqual(self.run_make("--apply", "--no-start", "--prefix", "rehearsal2-", root=second), 0, self.err)

    def test_the_usage_does_not_offer_the_dispatch_folder(self):
        self.assertNotIn("--dispatch-dir", rehearsal.__doc__.split("\n\n")[1])
        self.assertNotIn("--dispatch-dir", "\n".join(rehearsal.plan(self.m.rh, "rehearsal-", 18776, "v20", True,
                                                                    self.m.dispatch)))


if __name__ == "__main__":
    unittest.main()
