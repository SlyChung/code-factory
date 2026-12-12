#!/usr/bin/env python3
"""V20, the halt: the first review of pull request 48 (package 18's rulings), the kit's half.

  H-1   the owner's alone, inside the functions: halt_factory, resume_factory, and the record's own writers refuse an
        agent's session (CLAUDECODE, or a Claude Code process among the callers, or callers that cannot be read), so
        `python3 -c "import halt; halt.resume_factory(...)"` changes nothing; the command's refusal is not the only one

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


if __name__ == "__main__":
    unittest.main()
