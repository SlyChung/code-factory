#!/usr/bin/env python3
"""v17.10 (K1, K2): a request names what it runs after, and nothing runs before it (claude_code_dev's V17.10 brief).

  after:   one or more requests, by number or by name, the sender's own or another agent's, in any batch. Each must
           exist; a request never names itself and no chain closes into a loop: otherwise the request is invalid, with
           the fix. As it is written (the fence), each must also be waiting, running or already run with exit 0. A
           named request that was replaced (refiles:, v17.9) is followed to its replacement
  the hold a request is held while anything it is after has not run with exit 0: `factory run` and the console refuse
           it, naming what it waits for and that one's state; the console draws it held, with Deny and Back, never Run.
           A predecessor that failed, was denied or was withdrawn with no replacement keeps it held, never auto-denied

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_after.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_fleetruns as T  # noqa: E402
import test_v17_9_replace as R  # noqa: E402

OLD = R.OLD


class Fixture(R.Fixture):
    def req(self, slug, after=None, refiles=None, sender="builders", user=None, task="clock-t2", block=None, settled=True):
        extra = ("after: %s\n" % after if after else "") + ("refiles: %s\n" % refiles if refiles else "")
        kw = {"block": block} if block else {}
        rid, path = self.file(T.request(cwd=self.P("builders"), user=user or self.user, extra=extra, sender=sender,
                                        task=task, **kw), sender=sender, slug=slug, task=task)
        if settled:
            os.utime(path, (OLD, OLD))
        return rid, path

    def parse(self, path, writing=False):
        import fleetruns
        with open(path, "rb") as h:
            raw = h.read()
        return fleetruns.parse_bytes(self.config(), os.path.basename(path), raw, writing=writing)

    def invalid(self, path, needle, writing=False):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as caught:
            self.parse(path, writing=writing)
        self.assertIn(needle, str(caught.exception))
        self.assertIn("after:", caught.exception.fix)

    def run_it(self, rid):
        return self.factory("run", rid, answers="y\n")


class After(Fixture):
    def test_by_number_by_name_another_agent_s_and_two(self):
        first, _ = self.req("first")
        theirs, _ = self.req("theirs", sender="readers")
        self.numbered()
        for after in ("R-1", first, theirs, "R-1, R-2", "%s %s" % (first, theirs)):
            with self.subTest(after=after):
                _, path = self.req("second", after=after)
                self.assertEqual(self.parse(path, writing=True)["fields"]["after"], after)

    def test_a_missing_one_itself_and_a_loop_are_invalid(self):
        _, path = self.req("second", after="R-99")
        self.invalid(path, "no request R-99")
        _, path = self.req("third", after="2026-10-29-builders-clock-t2-%s-nowhere" % T.WO)
        self.invalid(path, "no request")
        name = "2026-10-29-builders-clock-t2-%s-itself" % T.WO
        _, path = self.req("itself", after=name)
        self.invalid(path, "itself")

    def test_a_loop_of_three(self):
        c, c_path = self.req("c")
        a, _ = self.req("a", after=c)
        b, _ = self.req("b", after=a)
        with open(c_path, "w") as h:           # c rewritten to run after b: a, b, c close into a loop
            h.write(T.request(cwd=self.P("builders"), user=self.user, extra="after: %s\n" % b))
        self.invalid(c_path, "loop")
        self.invalid(c_path, "loop", writing=True)

    def test_the_console_auto_denies_one_that_names_no_request(self):
        rid, _ = self.req("second", after="R-99")
        code, out = self.factory("runs", "--list")
        self.assertIn("denied automatically: %s" % rid, out)

    def test_as_it_is_written_the_predecessor_must_be_waiting_running_or_run_with_exit_0(self):
        first, _ = self.req("first")
        self.assertEqual(self.factory("deny", first, "no")[0], 0)
        _, path = self.req("second", after=first)
        self.invalid(path, "was denied", writing=True)
        self.parse(path)                       # the console's check: valid, and held (K2)

    def test_the_fence_refuses_it_as_it_is_written(self):
        rid = "2026-10-30-builders-clock-t2-%s-again.md" % T.WO
        code, out, err = R.FenceNote.fence(self, rid, T.request(cwd=self.P("builders"), user=self.user,
                                                                  extra="after: R-99\n"))
        self.assertEqual(code, 2, out + err)
        self.assertIn("no request R-99", err)

    def test_a_request_without_after_is_unchanged(self):
        _, path = self.req("plain")
        self.assertNotIn("after", self.parse(path)["fields"])
        import fleetruns
        self.assertEqual(fleetruns.held_by(self.config(), self.parse(path)), [])


class Hold(Fixture):
    def refused(self, rid, needle):
        code, out = self.run_it(rid)
        self.assertEqual(code, 2, out)
        self.assertIn(needle, out)
        self.assertIn("nothing ran", out)

    def test_the_wording_for_a_waiting_a_running_a_failed_and_a_denied_predecessor(self):
        first, path = self.req("first")
        self.numbered()
        second, _ = self.req("second", after="R-1")
        self.numbered()
        self.refused(second, "R-2 is held: it runs after R-1, which is waiting")
        os.makedirs(self.P("correspondence/runs/running"), exist_ok=True)
        os.rename(path, self.P("correspondence/runs/running/%s.md" % first))
        self.refused(second, "R-2 is held: it runs after R-1, which is running")
        os.rename(self.P("correspondence/runs/running/%s.md" % first), path)
        self.assertEqual(self.factory("deny", first, "no")[0], 0)
        self.refused(second, "R-2 is held: it runs after R-1, which was denied")
        failing, _ = self.req("failing", block="exit 1\n")
        self.numbered()
        self.assertIn("exit 1", self.run_it(failing)[1])
        third, _ = self.req("third", after=failing)
        self.numbered()
        self.refused(third, "it runs after R-3, which ran with exit 1")

    def test_free_after_exit_0_and_after_the_replacement_s_exit_0(self):
        first, _ = self.req("first")
        second, _ = self.req("second", after=first)
        self.assertEqual(self.run_it(first)[0], 0)
        self.assertEqual(self.run_it(second)[0], 0, "free once its predecessor ran with exit 0")
        old, _ = self.req("old")
        dependent, _ = self.req("dependent", after=old)
        new, _ = self.req("new", refiles=old)
        self.factory("runs", "--list")         # the replacement withdraws the old one
        self.numbered()
        code, out = self.run_it(dependent)
        self.assertIn("which is waiting", out, "it now waits for the replacement")
        self.assertEqual(self.run_it(new)[0], 0)
        self.assertEqual(self.run_it(dependent)[0], 0, "free once the replacement ran with exit 0")

    def test_held_after_exit_1_and_never_auto_denied(self):
        failing, _ = self.req("failing", block="exit 1\n")
        dependent, path = self.req("dependent", after=failing)
        self.assertIn("exit 1", self.run_it(failing)[1])
        os.utime(path, (OLD, OLD))
        code, out = self.factory("runs", "--list")
        self.assertNotIn("denied automatically", out)
        self.assertTrue(os.path.isfile(path), "held, never auto-denied")

    def test_the_console_s_row_and_buttons(self):
        first, _ = self.req("first")
        self.numbered()
        second, _ = self.req("second", after="R-1")
        self.numbered()
        import fleetruns
        import fleetconsole
        entries = fleetruns.entries(self.config())
        e = next(x for x in entries if x["id"] == second)
        self.assertEqual(e["held"], "after R-1")
        st = fleetconsole.State(owner=self.user)
        fleetconsole.update(st, entries, [])
        st.selected = second
        fleetconsole.open_preview(st)
        self.assertEqual(fleetconsole.buttons(st), ["Back", "Deny"])
        text = "".join(s for s, _ in fleetconsole.row_spans(2, e, False))
        self.assertIn("held · after R-1", text)


if __name__ == "__main__":
    unittest.main()
