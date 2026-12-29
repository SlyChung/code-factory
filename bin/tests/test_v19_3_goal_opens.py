#!/usr/bin/env python3
"""v19.3 (K9): a goal opens when it is planned. A phase opens and closes by the owner's sign, as before. Inside an open
phase a goal opens when the goals it comes after are accomplished and no open gap at goal or task level holds it (one
naming the goal or one of its tasks; one naming nothing holds every goal of its phase); the kit works it out where it
works out a goal's state (`board.derive`, each floor pass). A goal already open stays open when a gap is filed after
it. The readiness review and `factory check vault --ready` retire.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_goal_opens.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402
import test_v19_1_status as S  # noqa: E402

board = S.board
NOW = S.NOW


class Opens(S.Status):
    def setUp(self):
        super().setUp()
        board.add_phase(self.vault, "2", who="owner", now=NOW)
        board.add_goal(self.vault, "p2-bell3", "The bell rings on the hour", who="keeper", now=NOW, phase="2")
        board.add_task(self.vault, "p1-t1201-builders", "p2-bell3", "The bell rings", who="keeper", now=NOW, component="store")
        board.add_task(self.vault, "p1-t1202-builders", "p2-bell3", "The bell is quiet at night", who="keeper", now=NOW,
                       component="store")

    def sign_open(self):
        board.sign(self.vault, "2", "open", who="owner", now=NOW)

    def state(self, goal="p2-bell3"):
        board.derive(self.vault, NOW)
        return board.load(self.vault).goals[goal]["front"]["state"]

    def gap(self, level, holds, now=NOW):
        return board.gap(self.vault, ["add", "2", level, "a %s hole" % level, "--holds", holds], who="keeper", now=now)

    def test_a_planned_goal_opens_in_an_open_phase(self):
        self.sign_open()
        self.assertEqual(self.state(), "working")
        self.assertEqual(board.load(self.vault).goals["p2-bell3"]["front"].get("started"), "2025-11-29")

    def test_a_goal_in_a_phase_not_yet_signed_open_does_not(self):
        self.assertEqual(self.state(), "planned")
        self.sign_open()
        self.assertEqual(self.state(), "working", "on the pass after the owner's sign")

    def test_nor_in_a_closed_one(self):
        self.sign_open()
        board.sign(self.vault, "2", "close", who="owner", now=NOW)
        self.assertEqual(self.state(), "planned")

    def test_a_goal_with_one_task_gap_does_not_open_and_opens_on_the_pass_after_it_closes(self):
        self.sign_open()
        gid = self.gap("task", "p1-t1202-builders")
        self.assertEqual(self.state(), "planned")
        board.gap(self.vault, ["close", gid, "--by", "p1-t1202-builders"], who="keeper", now=NOW)
        self.assertEqual(board.load(self.vault).goals["p2-bell3"]["front"]["state"], "planned", "not until the pass")
        self.assertEqual(self.state(), "working")

    def test_a_goal_gap_holds_it_and_a_scope_or_order_gap_does_not(self):
        self.sign_open()
        gid = self.gap("goal", "p2-bell3")
        self.assertEqual(self.state(), "planned")
        board.gap(self.vault, ["close", gid, "--by", "p2-bell3"], who="keeper", now=NOW)
        self.gap("scope", "p2-bell3")
        self.gap("order", "p1-t1201-builders")
        self.assertEqual(self.state(), "working")

    def test_a_gap_naming_nothing_holds_every_goal_of_its_phase(self):
        self.sign_open()
        board.gap(self.vault, ["add", "2", "task", "a hole somewhere"], who="keeper", now=NOW)
        board.gap(self.vault, ["add", "1", "task", "a hole in another phase"], who="keeper", now=NOW)
        self.assertEqual(self.state(), "planned")
        board.gap(self.vault, ["close", "gap1", "--by", "p1-t1201-builders"], who="keeper", now=NOW)
        self.assertEqual(self.state(), "working", "the other phase's gap holds nothing here")

    def test_a_goal_opens_after_the_goals_it_comes_after_are_accomplished(self):
        self.sign_open()
        board.change(self.vault, "p2-bell3", {"after": ["[[p1-clock1]]"]}, who="keeper", now=NOW)
        self.assertEqual(self.state(), "planned", "p1-clock1 is working")
        board.change(self.vault, "p1-clock1", {"state": "accomplished"}, who="owner", now=NOW)
        self.assertEqual(self.state(), "working")

    def test_a_goal_already_open_stays_open_when_a_gap_is_filed_later(self):
        self.sign_open()
        self.assertEqual(self.state(), "working")
        self.gap("task", "p1-t1201-builders")
        self.gap("goal", "p2-bell3")
        self.assertEqual(self.state(), "working")
        board.gap(self.vault, ["add", "1", "task", "a hole", "--holds", "p1-t2-builders"], who="keeper", now=NOW)
        self.assertEqual(self.state("p1-clock1"), "working", "the running factory's goal, open before v19.3")

    def test_a_goal_with_no_tasks_does_not_open(self):
        board.add_goal(self.vault, "p2-bell4", "The bell's echo", who="keeper", now=NOW, phase="2")
        self.sign_open()
        self.assertEqual(self.state("p2-bell4"), "planned")
        board.add_task(self.vault, "p1-t1203-builders", "p2-bell4", "The echo fades", who="keeper", now=NOW, component="store")
        self.assertEqual(self.state("p2-bell4"), "working")

    def test_the_readiness_check_is_gone(self):
        import fleetcheck
        self.assertFalse(hasattr(fleetcheck, "ready"))
        self.assertFalse(hasattr(fleetcheck, "Readiness"))


class ThePass(C.Board):
    """Through the watcher's floor pass, where the kit works out a goal's state."""

    def setUp(self):
        super().setUp()
        b = self.board
        b.add_phase(self.vault, "2", who="owner", now=C.W.NOW)
        b.add_goal(self.vault, "p2-bell3", "The bell rings on the hour", who="keeper", now=C.W.NOW, phase="2")
        b.add_task(self.vault, "p1-t1201-builders", "p2-bell3", "The bell rings", who="keeper", now=C.W.NOW, component="store")
        b.sign(self.vault, "2", "open", who="owner", now=C.W.NOW)

    def goal(self):
        return self.board.load(self.vault).goals["p2-bell3"]["front"]["state"]

    def floor_pass(self):
        import floor
        return floor.floor_pass(self.config(), C.W.NOW)

    def test_it_opens_on_the_pass_after_its_gap_closes_and_its_task_then_opens(self):
        self.board.gap(self.vault, ["add", "2", "task", "nothing says which hour", "--holds", "p1-t1201-builders"], who="keeper",
                       now=C.W.NOW)
        self.floor_pass()
        self.assertEqual(self.goal(), "planned")
        self.board.gap(self.vault, ["close", "gap1", "--by", "co-%d" % 1], who="keeper", now=C.W.NOW)
        self.assertIn(("p2-bell3", "working"), self.floor_pass())
        self.assertEqual(self.goal(), "working")
        self.floor_pass()
        self.assertEqual(self.board.load(self.vault).tasks["p1-t1201-builders"]["front"]["state"], "open")

    def test_a_task_a_task_gap_holds_does_not_open_in_an_open_goal(self):
        self.board.add_task(self.vault, "p1-t1202-builders", "p2-bell3", "The bell is quiet", who="keeper", now=C.W.NOW,
                            component="store")
        self.floor_pass()
        self.assertEqual(self.goal(), "working")
        self.board.gap(self.vault, ["add", "2", "task", "which night", "--holds", "p1-t1202-builders"], who="keeper",
                       now=C.W.NOW)
        self.floor_pass()
        tasks = self.board.load(self.vault).tasks
        self.assertEqual((tasks["p1-t1201-builders"]["front"]["state"], tasks["p1-t1202-builders"]["front"]["state"]), ("open", "planned"))
        self.assertEqual(self.goal(), "working")

    def test_the_vault_s_set_is_held_to_the_same_rule(self):
        self.board.gap(self.vault, ["add", "2", "task", "nothing says which hour", "--holds", "p1-t1201-builders"], who="keeper",
                       now=C.W.NOW)
        r = self.run_board("set", "p2-bell3", "state=working")
        self.assertEqual(r.returncode, 2)
        self.assertIn("gap1", r.stderr)
        self.assertNotIn("--ready", r.stderr)
        self.assertEqual(self.goal(), "planned")

    def test_the_design_tools_read_the_unplanned_board(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp"))
        import design_tools
        self.board.gap(self.vault, ["add", "2", "task", "nothing says which hour", "--holds", "p1-t1201-builders"], who="keeper",
                       now=C.W.NOW)
        got = design_tools.goal(self.config(), "p2-bell3")
        self.assertEqual((got["state"], got["opens"]), ("planned", False))
        self.assertIn("gap1", got["held_by"][0])
        self.assertNotIn("failures", got)
        self.board.edit_line(self.vault, "p2-bell3", "## Requirements", "## Operations\n\n- move the bell\n\n## Requirements",
                             who="keeper", now=C.W.NOW)
        self.assertEqual(design_tools.plan(self.config(), "p2-bell3")["operations"], ["move the bell"],
                         "from the goal's note: the review retired")

    def test_factory_check_vault_ready_is_refused(self):
        import subprocess
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        r = subprocess.run([sys.executable, C.FACTORY, "check", "vault", "--ready", "p2-bell3"], capture_output=True,
                           text=True, env=env, cwd=self.root)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("--ready", r.stderr)


if __name__ == "__main__":
    unittest.main()
