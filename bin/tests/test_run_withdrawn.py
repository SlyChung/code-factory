#!/usr/bin/env python3
"""v16.8 (K6): a run request can be withdrawn (claude_code_dev's V16.8-BRIEF). Its requester moves its own waiting
request into <runs>/withdrawn/ and appends `withdrawn: <reason>` (the write fence's RUNS lane allows exactly that;
hooks/write_fence/tests/run_suite.py, v16_8). The console:

  init       makes withdrawn/ beside handled/
  state      a request in withdrawn/ is `withdrawn`, its verdict the appended line (or "withdrawn" with none yet)
  never      waiting: not in `factory runs`, not in the console's queue, never run or denied (`factory run R-n` says so)
  verdicts   listed among them as withdrawn: `runs list --state withdrawn`, `runs show`, the console's verdict pane
  numbers    a request numbered while it waited keeps its number; one first seen withdrawn is numbered too

    python3 -m unittest discover -s bin/tests -p 'test_run_withdrawn.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_fleetruns as T  # noqa: E402

sys.path[:0] = [p for p in (T.BIN, os.path.join(os.path.dirname(T.BIN), "hooks")) if p not in sys.path]


class Withdrawn(T.Console):
    def withdraw(self, rid, reason="superseded by a new release"):
        src = self.P("correspondence/runs/%s.md" % rid)
        dest = self.P("correspondence/runs/withdrawn/%s.md" % rid)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        os.rename(src, dest)
        if reason is not None:
            with open(dest, "a") as h:
                h.write("withdrawn: %s\n" % reason)
        return dest

    def numbered(self):
        rid, path = self.file(T.request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        self.assertIn("run1", out)
        return rid

    def test_init_makes_the_folder(self):
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")))

    def test_its_state_is_withdrawn_and_its_number_carries_over(self):
        rid = self.numbered()
        self.withdraw(rid)
        code, out = self.factory("runs", "list", "--state", "withdrawn")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.split(), ["run1", "withdrawn", "fix", rid], out)
        code, out = self.factory("runs", "show", "run1")
        self.assertEqual(code, 0, out)
        self.assertIn("state: withdrawn", out)
        self.assertIn("verdict: withdrawn: superseded by a new release", out)
        self.assertIn("purpose:", out, "the request as written")

    def test_it_never_waits(self):
        rid = self.numbered()
        self.withdraw(rid)
        code, out = self.factory("runs", "--list")
        self.assertNotIn(rid, out)
        import fleetruns
        self.assertNotIn(rid, [e["id"] for e in fleetruns.entries(self.config())])

    def test_it_is_never_run_nor_denied(self):
        rid = self.numbered()
        self.withdraw(rid)
        for args in (("run", "run1"), ("run", rid), ("deny", "1", "no")):
            with self.subTest(args=args):
                code, out = self.factory(*args, answers="y\n")
                self.assertEqual(code, 2, out)
                self.assertIn("withdrawn", out)
        self.assertNotIn("sudo", self.calls_text())
        self.assertFalse(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % rid)))

    def test_the_console_lists_it_among_the_verdicts(self):
        rid = self.numbered()
        self.withdraw(rid)
        import fleetconsole
        import fleetruns
        rows = fleetconsole.handled_verdicts(self.config(), fleetruns)
        self.assertEqual([(r["id"], r["verdict"], r["number"]) for r in rows],
                         [(rid, "withdrawn: superseded by a new release", 1)])

    def test_one_without_its_line_yet_is_still_withdrawn(self):
        rid = self.numbered()
        self.withdraw(rid, reason=None)
        import fleetruns
        self.assertEqual(fleetruns.state_of(self.config(), rid)[:2], ("withdrawn", "withdrawn"))

    def test_one_first_seen_withdrawn_is_numbered(self):
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user))
        self.withdraw(rid)
        code, out = self.factory("runs", "list")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.split(), ["run1", "withdrawn", "fix", rid], out)

    def config(self):
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        return factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
