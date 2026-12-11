#!/usr/bin/env python3
"""V20, the halt addendum, H1: `factory halt [--now] [--why "..."]` and `factory resume`, the owner's alone.

  record      halt writes <tools_dir>/halt/halt.json, {"since", "why", "now"}, whole or not at all; resume appends the
              halt's span to spans.jsonl and removes the record
  repeat      both are safe to repeat (the rulings of 2026-12-10 evening, 7): a halt while halted says since when and
              changes nothing, but --now on a plain halt (its time kept); a resume while not halted says so
  sessions    the halt says how many sessions are idle, let finish (named) and interrupted
  owner's     refused from an agent's session, as every owner-only command (CLAUDECODE; the managed settings' deny list)
  up, status  `factory up` works while halted and types nothing; it and `factory status` say halted

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_commands.py'
"""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import test_v20_halt_door as D  # noqa: E402

NOW, MIN = D.NOW, D.MIN
ALL_IDLE = {"idle": ["builders", "readers"], "working": [], "down": []}


class Record(D.Halted):
    def record_text(self):
        import halt
        with open(halt.path(self.config())) as h:
            return h.read()

    def spans(self):
        import halt
        try:
            with open(halt.path(self.config(), halt.SPANS)) as h:
                return [json.loads(line) for line in h if line.strip()]
        except FileNotFoundError:
            return []

    def test_halt_writes_the_record_of_its_shape(self):
        import halt
        said = halt.halt_factory(self.config(), NOW, why="a long weekend", found=ALL_IDLE)
        doc = json.loads(self.record_text())
        self.assertEqual(doc, {"since": halt.iso(NOW), "why": "a long weekend", "now": False})
        self.assertEqual(doc["since"], "2027-01-15T08:00:00Z")
        self.assertIn("halted since %s" % halt.clock(self.config(), NOW), said[0])
        self.assertEqual(os.listdir(halt.folder(self.config())), ["halt.json"], "nothing half written is left")
        self.assertIsNotNone(halt.door(self.config()))

    def test_no_why_is_null(self):
        import halt
        halt.halt_factory(self.config(), NOW, found=ALL_IDLE)
        self.assertIsNone(json.loads(self.record_text())["why"])

    def test_a_halt_while_halted_says_since_when_and_changes_nothing(self):
        import halt
        halt.halt_factory(self.config(), NOW, why="first", found=ALL_IDLE)
        before = self.record_text()
        said = halt.halt_factory(self.config(), NOW + 3600, why="second", found=ALL_IDLE)
        self.assertEqual(self.record_text(), before)
        self.assertIn("already halted since %s" % halt.clock(self.config(), NOW), said[0])
        self.assertIn("nothing changed", said[0])

    def test_now_after_a_plain_halt_sets_now_and_keeps_its_time(self):
        import halt
        halt.halt_factory(self.config(), NOW, why="first", found=ALL_IDLE)
        halt.halt_factory(self.config(), NOW + 600, at_once=True, found=ALL_IDLE)
        self.assertEqual(json.loads(self.record_text()), {"since": halt.iso(NOW), "why": "first", "now": True})

    def test_a_halt_over_a_record_that_cannot_be_read_changes_nothing(self):
        import halt
        self.halt(text="not json")
        said = halt.halt_factory(self.config(), NOW, found=ALL_IDLE)
        self.assertEqual(self.record_text(), "not json")
        self.assertIn("is not JSON", said[0])
        self.assertIn("nothing changed", " ".join(said))

    def test_resume_appends_the_span_and_removes_the_record(self):
        import halt
        halt.halt_factory(self.config(), NOW, why="a long weekend", at_once=True, found=ALL_IDLE)
        said = halt.resume_factory(self.config(), NOW + 3 * 3600)
        self.assertFalse(os.path.exists(halt.path(self.config())))
        self.assertIsNone(halt.door(self.config()))
        self.assertEqual(self.spans(), [{"halted": halt.iso(NOW), "resumed": halt.iso(NOW + 3 * 3600),
                                         "why": "a long weekend", "now": True}])
        self.assertIn("resumed", said[0])

    def test_a_resume_while_not_halted_says_so_and_changes_nothing(self):
        import halt
        said = halt.resume_factory(self.config(), NOW)
        self.assertIn("not halted", said[0])
        self.assertEqual(self.spans(), [])
        halt.halt_factory(self.config(), NOW, found=ALL_IDLE)
        halt.resume_factory(self.config(), NOW + 60)
        halt.resume_factory(self.config(), NOW + 120)
        self.assertEqual(len(self.spans()), 1, "a second resume appends nothing")

    def test_a_resume_removes_a_record_that_cannot_be_read(self):
        import halt
        self.halt(text="[]")
        halt.resume_factory(self.config(), NOW + 3600)
        self.assertIsNone(halt.read(self.config()))
        span, = self.spans()
        self.assertIsNotNone(halt.epoch(span["halted"]))


class Sessions(D.Halted):
    def test_the_halt_says_idle_let_finish_and_interrupted(self):
        import halt
        found = halt.sessions(self.config(), NOW, lanes={"builders": {"state": "working", "last_call": NOW - 30},
                                                         "readers": {"state": "idle", "last_call": NOW - 600}},
                              running=lambda stem: stem in ("builders", "readers"))
        self.assertEqual(found["working"], ["builders"])
        self.assertIn("readers", found["idle"])
        self.assertNotIn("builders", found["idle"] + found["down"])
        said = halt.halt_factory(self.config(), NOW, found=found)
        self.assertIn("1 idle, 1 let finish (builders), 0 interrupted", said[-1])


class Owner(D.Halted):
    def run_cli(self, *argv, claudecode=False):
        import factorycli
        saved = {k: os.environ.get(k) for k in ("CLAUDECODE", "FACTORY_TOML")}

        def restore():
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ["FACTORY_TOML"] = self.config().path
        if claudecode:
            os.environ["CLAUDECODE"] = "1"
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = factorycli.run(argv[0], list(argv[1:]))
        return code, out.getvalue() + err.getvalue()

    def test_both_are_commands_and_listed(self):
        import factorycli
        for word in ("halt", "resume"):
            self.assertIn(word, factorycli.COMMANDS)
        self.assertIn('halt [--now] [--why "..."]', factorycli.USAGE)
        self.assertIn("  resume ", factorycli.USAGE)

    def test_an_agent_s_session_is_refused_both(self):
        import halt
        code, out = self.run_cli("halt", claudecode=True)
        self.assertEqual(code, 2, out)
        self.assertIn("refused", out)
        self.assertIn("owner's own shell", out)
        self.assertIsNone(halt.read(self.config()))
        self.halt(NOW)
        code, out = self.run_cli("resume", claudecode=True)
        self.assertEqual(code, 2, out)
        self.assertIsNotNone(halt.read(self.config()))

    def test_the_managed_settings_deny_both(self):
        import fleetkit
        for word in ("halt", "resume"):
            self.assertIn(word, fleetkit.FACTORY_SUBCOMMANDS)


class UpAndStatus(unittest.TestCase):
    """factory-up: status says halted; up with every session already up says halted, and types nothing."""

    def box(self):
        import test_factory_up as U

        class Box(U.Sandbox):
            def runTest(self):
                pass
        box = Box()
        box.setUp()
        self.addCleanup(box.doCleanups)
        box.make_env("toy_builders")
        import factory_config
        import halt
        record = halt.path(factory_config.load(box.toml))
        os.makedirs(os.path.dirname(record))
        with open(record, "w") as h:
            h.write(json.dumps({"since": "2026-12-10T12:00:00Z", "why": None, "now": False}))
        return box

    def test_status_says_halted(self):
        box = self.box()
        code, out, err = box.run_up("status")
        self.assertEqual(code, 0, err)
        self.assertIn("halted since", out + err)

    def test_up_says_halted_when_every_session_is_up(self):
        box = self.box()
        code, out, err = box.run_up("up", "store")
        self.assertEqual(code, 0, err)
        code, out, err = box.run_up("up", "store")
        self.assertEqual(code, 0, err)
        self.assertIn("already up", out)
        self.assertIn("halted since", out + err)


if __name__ == "__main__":
    unittest.main()
