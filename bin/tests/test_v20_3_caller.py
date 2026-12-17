#!/usr/bin/env python3
"""v20.3 (K3): the board knows the caller by its session, not by where the shell stands.

Until v20.3 `factory board`'s caller was the shell's folder, so a `cd` into another agent's folder changed who the
command acted as, and the fence (which names a session by its project directory) and the command could name
different agents. The caller is now the nearest Claude Code process among the command's parents, by that process's
own folder; a variable an agent can reset is not the evidence; when it cannot be told, the command refuses.

  cd        a verb run after a cd into another agent's folder acts as the session's own agent
  no lane   from a folder in no agent's lane it still works
  none      with no session among its parents (CLAUDECODE set) it refuses
  agree     the fence and the command name the same agent for one session, whatever the shell's folder
  walk      the walk finds the nearest CLI process and its own folder

    python3 -m unittest discover -s bin/tests -p 'test_v20_3_caller.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_forms as Fm  # noqa: E402
import session as S  # noqa: E402


class Caller(Fm.Forms):
    """self.wo is picked by builders (Forms); self.other is open, builders'."""

    def test_a_verb_after_a_cd_into_another_agent_s_folder_acts_as_the_session_s_own_agent(self):
        r = self.run_board("stuck", self.wo, "--where", "the build", "--why", "nothing", where="builders", cd="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(builders)", r.stdout)
        r = self.run_board("pick", self.other, where="readers", cd="builders")
        self.assertNotEqual(r.returncode, 0, "readers' session, its shell in builders' folder, is readers")
        self.assertIn("not readers's", r.stderr)
        self.assertEqual(self.order(self.other)["status"], "open")

    def test_from_a_folder_in_no_lane_it_still_works(self):
        os.makedirs(os.path.join(self.root, "elsewhere"), exist_ok=True)
        r = self.run_board("stuck", self.wo, "--where", "the build", "--why", "nothing", where="builders",
                           cd="elsewhere")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()["status"], "stuck")

    def test_with_no_session_among_its_parents_it_refuses(self):
        import board
        with self.assertRaises(board.Refused) as e:
            board.caller(self.config(), env={"CLAUDECODE": "1"}, session=None)
        self.assertIn("no Claude Code session", str(e.exception))

    def test_a_session_in_no_agent_s_folder_refuses(self):
        import board
        with self.assertRaises(board.Refused):
            board.caller(self.config(), env={}, session=(4242, os.path.join(self.root, "mail")))

    def test_a_session_whose_folder_cannot_be_read_refuses(self):
        import board
        with self.assertRaises(board.Refused):
            board.caller(self.config(), env={}, session=(4242, None))

    def test_the_variable_decides_nothing(self):
        import board
        env = {"CLAUDECODE": "1", "CLAUDE_PROJECT_DIR": os.path.join(self.root, "readers")}
        self.assertEqual(board.caller(self.config(), env=env, session=(4242, os.path.join(self.root, "builders"))),
                         ("builders", "trade"))

    def test_the_fence_and_the_command_name_the_same_agent(self):
        import board
        import factory_config
        config = self.config()
        for stem, a in sorted(config.agents.items()):
            folder = os.path.realpath(config.at_root(a["dir"]))
            with self.subTest(agent=stem):
                fence = factory_config.session_agent(config, {"CLAUDE_PROJECT_DIR": folder}, cwd=None)
                self.assertEqual(board.caller(config, env={"CLAUDECODE": "1"}, session=(4242, folder))[0], fence)


class Walk(unittest.TestCase):
    def test_the_walk_finds_the_nearest_cli_and_its_own_folder_not_the_shell_s(self):
        import tempfile
        top = os.path.realpath(tempfile.mkdtemp(prefix="walk-"))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", top]))
        session, shell = os.path.join(top, "session"), os.path.join(top, "shell")
        os.makedirs(session)
        os.makedirs(shell)
        code = ("import sys; sys.path[:0] = %r; import fleetlib; f = fleetlib.claude_session(); print(f[1])"
                % [os.path.dirname(HERE), os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks")])
        r = subprocess.run(S.command([sys.executable, "-c", code], cd=shell), cwd=session, capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), session)


if __name__ == "__main__":
    unittest.main()
