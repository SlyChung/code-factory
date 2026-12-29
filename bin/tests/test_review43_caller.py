#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 6: three notions of the caller. The fence decided the agent from the
session's project directory, `also_dirs` included; `factory board` (board.caller) and the commands an agent runs
(fleetlib.session_agent) each had their own copy that read the working directory alone and ignored `also_dirs`, so a
trade at work in one of its `also_dirs` folders was "none of this factory's agents", even for `jobs`.

Now one function decides, for the fence and both commands (factory_config.session_agent): the project directory
first, then the transcript's project (the fence's), then the working directory (the commands'), each against every
agent's dir and `also_dirs`, the deepest match winning.

    python3 -m unittest discover -s bin/tests -p 'test_review43_caller.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_review42_callers as RC  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

EXTRA = ('\n[agents.painters]\ntype = "trade"\ndir = "painters"\nalso_dirs = ["palette"]\n'
         '\n[agents.wright]\ntype = "millwright"\ndir = "millwright"\nalso_dirs = ["kitcopy"]\n')


class AlsoDirs(C.Board):
    def setUp(self):
        super().setUp()
        self.write_config(EXTRA)
        for d in ("painters", "palette/sub", "millwright", "kitcopy"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)

    def test_jobs_from_a_trade_s_also_dirs_folder_is_allowed(self):
        r = self.run_board("jobs", "painters", where="palette/sub")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("painters: no work orders", r.stdout)

    def test_a_write_from_there_is_the_trade_s_and_refused_by_type(self):
        r = self.run_board("set", "p1-t2-builders", "rank=3", where="palette")
        self.assertEqual(r.returncode, 2)
        self.assertIn("`set` is not the trade's", r.stderr)

    def test_a_command_an_agent_runs_reads_also_dirs_too(self):
        r = RC.Callers.run_factory(self, "window", "check", where="kitcopy")
        self.assertNotIn("none of this factory's agents", r.stderr)
        self.assertIn("no update window is open", r.stderr)

    def test_the_project_directory_comes_before_the_working_directory(self):
        import factory_config
        config = self.config()
        env = {"CLAUDE_PROJECT_DIR": os.path.join(self.root, "palette")}
        # v19.3 (K1): the planner's folder, where the orchestrator's was
        self.assertEqual(factory_config.session_agent(config, env, cwd=os.path.join(self.root, "planner")),
                         "painters")
        self.assertEqual(factory_config.session_agent(config, {}, cwd=os.path.join(self.root, "planner")),
                         "planner")
        self.assertIsNone(factory_config.session_agent(config, {}, cwd=os.path.join(self.root, "mail")))

    def test_the_fence_and_the_commands_agree(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "write_fence"))
        import hook
        import fleetlib
        config = self.config()
        for d in ("palette/sub", "painters", "vault", "kitcopy"):
            here = os.path.join(self.root, d)
            stem = hook.resolve_agent(config, {"CLAUDE_PROJECT_DIR": here}, {})
            self.assertEqual(fleetlib.session_agent(config, cwd=here, env={})[0], stem, d)


if __name__ == "__main__":
    unittest.main()
