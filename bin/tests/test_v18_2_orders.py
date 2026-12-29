#!/usr/bin/env python3
"""v18.2 (K1): a record of every work order and its stage, kept by the kit outside the vault, where no agent writes.

  numbers   one command, the orchestrator's (`factory order new <task> <trade>`), returns the next number, recorded
            against the task; numbers never repeat, even for two calls at once, and start after the highest the mail
            folder already holds
  stages    tests out, tests with the inspector, tests returned, code out, code done; an order is "issued" until its
            letter is filed
  owner     `factory floor move <number> <stage>`, the owner's alone, moves an order by hand and logs it

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_orders.py'
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402


class Orders(W.Watch):
    def floor(self):
        import floor
        return floor

    def test_a_number_is_issued_against_its_task_and_recorded(self):
        f = self.floor()
        n = f.issue(self.config(), "p1-t2-builders", "builders")
        self.assertEqual(n, "p1-t2-wo1-work")
        o = f.orders(self.config())[n]
        self.assertEqual((o["task"], o["trade"], o["stage"], o["waits_on"]), ("p1-t2-builders", "builders", "issued", "builders"))
        self.assertEqual(f.issue(self.config(), "p1-t2-builders", "readers"), "p1-t2-wo2-work")

    def test_numbers_start_after_the_highest_the_mail_already_holds(self):
        self.letter("builders", "wo%d-the-store" % 41, 60)
        self.assertEqual(self.floor().issue(self.config(), "p1-t3-builders", "builders"), "p1-t3-wo42-work")

    def test_two_calls_at_once_never_share_a_number(self):
        code = ("import sys; sys.path[:0] = [%r, %r]\nimport factory_config, floor\n"
                "c = factory_config.load(%r)\nprint('\\n'.join(floor.issue(c, 'p1-t2-builders', 'builders') for _ in range(15)))"
                % (W.BIN, os.path.join(os.path.dirname(W.BIN), "hooks"), self.toml))
        procs = [subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True) for _ in range(4)]
        got = []
        for p in procs:
            out, _ = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0)
            got += out.split()
        self.assertEqual(len(got), 60)
        self.assertEqual(len(set(got)), 60, "no number twice")
        self.assertEqual(len(self.floor().orders(self.config())), 60)

    def test_the_owner_moves_an_order_by_hand_and_it_is_logged(self):
        f = self.floor()
        n = f.issue(self.config(), "p1-t2-builders", "builders")
        f.owner_move(self.config(), n, "code out", commit="abc1234")
        o = f.orders(self.config())[n]
        self.assertEqual((o["stage"], o["waits_on"]), ("code out", "builders"))
        with open(os.path.join(self.root, "_tools", "floor", "floor.jsonl")) as h:
            log = [json.loads(l) for l in h]
        self.assertEqual([(e["kind"], e["order"], e["to"], e["by"]) for e in log if e["kind"] == "move"],
                         [("move", n, "code out", "owner")])

    def test_a_stage_that_is_none_of_the_five_is_refused(self):
        f = self.floor()
        n = f.issue(self.config(), "p1-t2-builders", "builders")
        with self.assertRaises(f.Refused):
            f.owner_move(self.config(), n, "almost done")
        with self.assertRaises(f.Refused):
            f.owner_move(self.config(), "wo99", "code out")



class OwnersAlone(unittest.TestCase):
    def test_the_managed_settings_deny_factory_floor_to_every_agent(self):
        sys.path.insert(0, W.BIN)
        import fleetkit
        self.assertIn("floor", fleetkit.FACTORY_SUBCOMMANDS)

    def test_the_commands_are_in_factory_s_usage(self):
        import factorycli
        self.assertIn("order new <task> <trade>", factorycli.USAGE)
        self.assertIn("floor move <number> <stage>", factorycli.USAGE)


if __name__ == "__main__":
    unittest.main()
