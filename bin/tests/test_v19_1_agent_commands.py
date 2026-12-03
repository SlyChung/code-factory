#!/usr/bin/env python3
"""v19.1, found on the way: the commands an agent runs itself run inside its session. Claude Code sets CLAUDECODE in
every agent's shell, and the guard every fleet command shares refused anything run with it ("this runs only from the
owner's own shell"), so the orchestrator could not take a work order's number (`factory order new`, v18.2) and the
millwright could not read an update window back (`factory window check`, v18.1). The fence decides which agent type
may run each (ORDERS, WINDOW_CHECK); the owner's commands still refuse CLAUDECODE.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_agent_commands.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

FACTORY = os.path.join(os.path.dirname(HERE), "factory")
FIRST = "wo-%d" % 1                 # the first number the kit issues, built: no concrete number in a test


class InsideASession(W.Watch):
    def run_factory(self, *args, where="orchestrator"):
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        return subprocess.run([sys.executable, FACTORY] + list(args), capture_output=True, text=True, env=env,
                              cwd=os.path.join(self.root, where))

    def test_the_orchestrator_takes_a_number_inside_its_session(self):
        r = self.run_factory("order", "new", "clock-t2", "builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), FIRST)

    def test_the_millwright_reads_a_window_back_inside_its_session(self):
        # the review of #42: from the millwright's own folder (a trade's is refused, test_review42_callers)
        self.write_config('\n[agents.wright]\ntype = "millwright"\ndir = "millwright"\n')
        os.makedirs(os.path.join(self.root, "millwright"), exist_ok=True)
        r = self.run_factory("window", "check", where="millwright")
        self.assertNotIn("CLAUDECODE", r.stderr)
        self.assertIn("no update window is open", r.stderr)

    def test_the_owner_s_commands_still_refuse_a_session(self):
        r = self.run_factory("floor", "move", FIRST, "code out")
        self.assertEqual(r.returncode, 2)
        self.assertIn("CLAUDECODE is set", r.stderr)
        r = self.run_factory("mail", "sweep")
        self.assertIn("CLAUDECODE is set", r.stderr)


if __name__ == "__main__":
    unittest.main()
