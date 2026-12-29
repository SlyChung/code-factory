#!/usr/bin/env python3
"""The review of #42 (v19.0, item 1): `factory order` and `factory window` let an agent's session through (v19.0), and
until now rested on the fence alone to say which agent: a session in no agent's folder, or a trade's with the fence
absent, could take a work order's number. Each command now checks who runs it, as `factory board` does: inside a
session, refused in no agent's folder, and refused to a type other than its own (`order` the orchestrator's, `window`
the millwright's). The owner's own shell is unchanged.

    python3 -m unittest discover -s bin/tests -p 'test_review42_callers.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

FACTORY = os.path.join(os.path.dirname(HERE), "factory")


class Callers(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config('\n[agents.wright]\ntype = "millwright"\ndir = "millwright"\n')
        for d in ("millwright", "elsewhere"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)

    def run_factory(self, *args, where, session=True):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        env.pop("CLAUDE_PROJECT_DIR", None)    # the working directory decides, as in an agent's shell
        if session:
            env["CLAUDECODE"] = "1"
        return subprocess.run([sys.executable, FACTORY] + list(args), capture_output=True, text=True, env=env,
                              cwd=os.path.join(self.root, where))

    def test_an_order_from_no_agent_s_folder_is_refused(self):
        r = self.run_factory("order", "new", "p1-t2-builders", "builders", where="elsewhere")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("none of this factory's agents", r.stderr)

    def test_an_order_from_a_trade_s_folder_is_refused_without_the_fence(self):
        r = self.run_factory("order", "new", "p1-t2-builders", "builders", where="builders")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("`factory order` is the planner's", r.stderr)          # v19.3 (K1): the orchestrator's was

    def test_the_orchestrator_still_takes_its_number(self):
        r = self.run_factory("order", "new", "p1-t2-builders", "builders", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_window_from_a_trade_s_folder_is_refused(self):
        r = self.run_factory("window", "check", where="builders")
        self.assertEqual(r.returncode, 2)
        self.assertIn("`factory window` is the millwright's", r.stderr)

    def test_the_millwright_still_reads_its_window_back(self):
        r = self.run_factory("window", "check", where="millwright")
        self.assertNotIn("is the millwright's", r.stderr)
        self.assertIn("no update window is open", r.stderr)

    def test_the_owner_s_shell_is_unchanged(self):
        r = self.run_factory("order", "new", "p1-t2-builders", "builders", where="elsewhere", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
