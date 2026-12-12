#!/usr/bin/env python3
"""V20, the halt: the first review of pull request 48 (package 18's rulings), the kit's half.

  H-1   the owner's alone, inside the functions: halt_factory, resume_factory, and the record's own writers refuse an
        agent's session (CLAUDECODE, or a Claude Code process among the callers, or callers that cannot be read), so
        `python3 -c "import halt; halt.resume_factory(...)"` changes nothing; the command's refusal is not the only one
  H-3   `factory board pick` asks the door first: refused while halted, with the halt's line, a session with nothing
        picked and a factory whose loop never ran included; done, stuck and a verdict are not refused (a turn finishes)

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_review1.py'
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import test_v20_halt_door as D  # noqa: E402

NOW, MIN = D.NOW, D.MIN
ALL_IDLE = {"idle": ["builders", "readers"], "working": [], "down": []}


class OwnersAlone(D.Halted):
    """H-1: the functions that write the record refuse an agent's session themselves."""

    def record(self):
        import halt
        try:
            with open(halt.path(self.config())) as h:
                return h.read()
        except FileNotFoundError:
            return None

    def spans_text(self):
        import halt
        try:
            with open(halt.path(self.config(), halt.SPANS)) as h:
                return h.read()
        except FileNotFoundError:
            return ""

    def by_import(self, call):
        """`python3 -c "import halt, fleetlib; halt.<call>"` from an agent's session (CLAUDECODE set, as there)."""
        code = ("import sys, time; sys.path.insert(0, %r); import halt, fleetlib; config = fleetlib.config(); "
                "print(halt.%s)" % (BIN, call))
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)

    def test_resume_by_import_from_an_agents_session_is_refused_and_changes_nothing(self):
        self.halt(NOW)
        before = self.record()
        r = self.by_import("resume_factory(config, time.time())")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("owner's own shell", r.stderr)
        self.assertEqual(self.record(), before, "still halted")
        self.assertEqual(self.spans_text(), "", "no span appended")

    def test_halt_by_import_from_an_agents_session_is_refused_and_writes_nothing(self):
        r = self.by_import("halt_factory(config, time.time(), found=%r)" % ALL_IDLE)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("owner's own shell", r.stderr)
        self.assertIsNone(self.record())

    def test_the_records_own_writers_refuse_too(self):
        self.halt(NOW)
        before = self.record()
        r = self.by_import("write(config, {'since': '2027-01-15T09:00:00Z', 'why': None, 'now': False})")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.record(), before)
        r = self.by_import("append_span(config, {'halted': '2027-01-15T08:00:00Z', 'resumed': "
                           "'2027-01-15T09:00:00Z', 'why': None, 'now': False})")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.spans_text(), "")

    def test_a_claude_code_process_among_the_callers_is_refused_with_claudecode_gone(self):
        import fleetlib
        import halt
        old = fleetlib.claude_ancestor
        self.addCleanup(setattr, fleetlib, "claude_ancestor", old)
        fleetlib.claude_ancestor = lambda: "claude, process 4242"
        self.assertNotIn("CLAUDECODE", os.environ)
        with self.assertRaises(fleetlib.Refused) as caught:
            halt.halt_factory(self.config(), NOW, found=ALL_IDLE)
        self.assertIn("process 4242", str(caught.exception))
        self.assertIsNone(self.record())
        self.halt(NOW)
        before = self.record()
        with self.assertRaises(fleetlib.Refused):
            halt.resume_factory(self.config(), NOW + 3600)
        self.assertEqual(self.record(), before)
        self.assertEqual(self.spans_text(), "")

    def test_callers_that_cannot_be_read_are_refused(self):
        import fleetlib
        import halt
        old = fleetlib.claude_ancestor
        self.addCleanup(setattr, fleetlib, "claude_ancestor", old)

        def unknown():
            raise fleetlib.AncestryUnknown("no process table")
        fleetlib.claude_ancestor = unknown
        self.halt(NOW)
        with self.assertRaises(fleetlib.Refused) as caught:
            halt.resume_factory(self.config(), NOW + 3600)
        self.assertIn("cannot be read", str(caught.exception))
        self.assertIsNotNone(self.record())

    def test_the_owner_still_halts_and_resumes(self):
        import halt
        halt.halt_factory(self.config(), NOW, found=ALL_IDLE)
        self.assertEqual(json.loads(self.record())["since"], halt.iso(NOW))
        halt.resume_factory(self.config(), NOW + 3600)
        self.assertIsNone(self.record())
        self.assertEqual(len(self.spans_text().splitlines()), 1)


class Picks(D.Halted):
    """H-3: a pick asks the door first."""

    def open_order(self, stem="readers"):
        r = self.run_board("add", "order", "clock-t2", stem, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def assert_refused_halted(self, r, oid):
        said = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, said)
        self.assertIn("halted since", said)
        self.assertIn("nothing is picked until the owner runs factory resume", said)
        self.assertEqual(self.board.load(self.vault).orders[oid]["status"], "open", "it stays open on the list")

    def test_a_trade_with_nothing_picked_is_refused_a_pick_while_halted(self):
        oid = self.open_order()
        self.turn(NOW)
        self.halt(NOW + MIN, why="a long weekend")
        r = self.run_board("pick", oid, where="readers")
        self.assert_refused_halted(r, oid)
        self.assertIn("a long weekend", r.stdout + r.stderr)

    def test_a_factory_whose_loop_never_ran_is_refused_too(self):
        import theloop
        self.assertEqual(theloop.read_state(self.config()), {}, "no loop state: the one-order check has nothing")
        self.halt(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        r = self.run_board("pick", self.other, where="builders")
        self.assert_refused_halted(r, self.other)

    def test_the_control_unhalted_the_pick_goes_through(self):
        oid = self.open_order()
        self.turn(NOW)
        r = self.run_board("pick", oid, where="readers")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_done_stuck_and_a_verdict_are_not_refused_while_halted(self):
        oid = self.open_order()
        self.assertEqual(self.run_board("pick", oid, where="readers").returncode, 0)
        self.turn(NOW)
        self.halt(NOW + MIN)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        r = self.run_board("stuck", oid, "--where", "the parser", "--why", "it hangs and no log says why",
                           where="readers")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.run_board("rule", self.wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        orders = self.board.load(self.vault).orders
        self.assertEqual((orders[self.wo]["status"], orders[oid]["status"]), ("done", "stuck"))


if __name__ == "__main__":
    unittest.main()
