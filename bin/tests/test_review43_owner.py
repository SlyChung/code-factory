#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 3 (the command's half): "no CLAUDECODE means the owner" rested on one
variable an agent can drop. An agent that ran a `factory` command with it gone (a spelling the fence does not read, a
script, a program that clears its own environment) was the owner: `factory board` skipped [board.may] and the
readiness gate, and the owner's own commands (`factory apply`, `floor`, `run`, `deny`, ...) ran.

Now every owner-only path also refuses when a Claude Code process is among the caller's ancestors (its parents, read
from /proc, else from `ps`), and fails closed, saying so, when they cannot be read at all. A Claude Code process of
any OS user counts (the third review of #43, item 3; until then another user's counted only when the command ran as
root). The owner's own terminal (no Claude Code above it, no CLAUDECODE) is the owner, as before.

Run from inside a Claude Code session, every test that runs an owner's command for real sees that session among its
parents and is refused: run the suite out of the session's process tree, by `tests/run_detached.py`.

    python3 -m unittest discover -s bin/tests -p 'test_review43_owner.py'
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

FACTORY = os.path.join(BIN, "factory")


class UnderClaude(C.Board):
    """A command run with no CLAUDECODE, no terminal, and a stand-in `claude` among its parents."""

    def setUp(self):
        super().setUp()
        self.fake = os.path.join(self.root, "fakebin", "claude")
        os.makedirs(os.path.dirname(self.fake))
        with open(self.fake, "w") as h:
            h.write('#!/bin/sh\n"$@"\nexit $?\n')           # runs the command as its child, never exec
        os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IXUSR)

    def under_claude(self, *args, where="vault"):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        env.pop("CLAUDE_PROJECT_DIR", None)
        return subprocess.run([self.fake, sys.executable, FACTORY] + list(args), capture_output=True, text=True, env=env,
                              cwd=os.path.join(self.root, where), stdin=subprocess.DEVNULL)

    def test_board_set_is_refused(self):
        r = self.under_claude("board", "set", "clock-t2", "state=done")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Claude Code", r.stderr)
        self.assertEqual(self.front()["state"], "held")

    def test_the_owner_s_board_commands_are_refused(self):
        for args in (("board", "sign", "1", "open"), ("board", "free", "wo-%d" % 1), ("board", "add", "phase", "2")):
            r = self.under_claude(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("Claude Code", r.stderr, args)

    def test_the_older_owner_commands_are_refused(self):
        for args in (("floor", "move", "wo-%d" % 1, "code out"), ("deny", "R-%d" % 1, "no"), ("run", "R-%d" % 1),
                     ("apply", "kit", "v0"), ("mail", "sweep"), ("order", "new", "clock-t2", "builders"),
                     ("init", "--dry-run")):
            r = self.under_claude(*args, where=".")
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("Claude Code", r.stderr, args)

    def test_the_owner_s_terminal_is_the_owner(self):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        r = subprocess.run([sys.executable, FACTORY, "board", "set", "clock-t2", "state=done"], capture_output=True,
                           text=True, env=env, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("by owner", r.stdout)
        self.assertEqual(self.front()["state"], "done")


def fake_proc(root, chain):
    """A /proc of [(pid, ppid, comm, argv)], the first entry the caller itself."""
    for pid, ppid, comm, argv in chain:
        d = os.path.join(root, str(pid))
        os.makedirs(d)
        with open(os.path.join(d, "stat"), "w") as h:
            h.write("%d (%s) S %d %d 0 0\n" % (pid, comm, ppid, pid))
        with open(os.path.join(d, "cmdline"), "wb") as h:
            h.write(b"\0".join(a.encode() for a in argv) + b"\0")
    return root


class Ancestry(unittest.TestCase):
    def setUp(self):
        import fleetlib
        self.lib = fleetlib
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    def proc(self, *chain):
        return fake_proc(os.path.join(self.root, "proc%d" % len(os.listdir(self.root))), chain)

    def test_a_claude_parent_is_found_by_its_name_or_its_script(self):
        p = self.proc((50, 40, "python3", ["python3", "factory"]), (40, 30, "bash", ["bash"]),
                      (30, 1, "claude", ["/opt/x/bin/claude"]))
        self.assertIn("claude", self.lib.claude_ancestor(50, proc=p))
        p = self.proc((50, 40, "python3", ["python3"]), (40, 1, "node", ["node", "/usr/lib/node_modules/@anthropic-ai/"
                                                                           "claude-code/cli.js"]))
        self.assertTrue(self.lib.claude_ancestor(50, proc=p))

    def test_no_claude_parent_is_none(self):
        p = self.proc((50, 40, "python3", ["python3"]), (40, 30, "bash", ["-bash"]), (30, 1, "tmux: server", ["tmux"]))
        self.assertIsNone(self.lib.claude_ancestor(50, proc=p))

    def test_another_user_s_claude_counts(self):
        # the third review of #43, item 3: a Claude Code process of another OS user among the parents refuses too,
        # whoever the command runs as (it was ignored unless the command ran as root)
        p = self.proc((50, 40, "python3", ["python3"]), (40, 1, "claude", ["claude"]))
        self.assertTrue(self.lib.claude_ancestor(50, proc=p, uid=os.getuid() + 1))
        self.assertTrue(self.lib.claude_ancestor(50, proc=p, uid=0), "as root, any Claude Code above counts")
        reason = self.lib.owner_shell_refusal(lambda: self.lib.claude_ancestor(50, proc=p, uid=os.getuid() + 1))
        self.assertIn("Claude Code", reason)

    def test_ps_is_read_where_proc_is_not(self):
        missing = os.path.join(self.root, "no-proc")
        if shutil.which("ps"):
            found = self.lib.claude_ancestor(proc=missing)       # this process's own parents, read by `ps`
            self.assertTrue(found is None or "process" in found)
            self.assertEqual(found, self.lib.claude_ancestor(), "ps and /proc agree")
        else:
            with self.assertRaises(self.lib.AncestryUnknown):
                self.lib.claude_ancestor(proc=missing)

    def test_parents_that_cannot_be_read_at_all_fail_closed(self):
        with self.assertRaises(self.lib.AncestryUnknown):
            self.lib.claude_ancestor(50, proc=os.path.join(self.root, "none"), ps=None)
        reason = self.lib.owner_shell_refusal(lambda: (_ for _ in ()).throw(self.lib.AncestryUnknown("no /proc")))
        self.assertIn("cannot be read", reason)


if __name__ == "__main__":
    unittest.main()
