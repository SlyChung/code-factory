#!/usr/bin/env python3
"""v16.3 (K1): an invalid run request is denied with its fix, never left waiting for the owner. Every one of
fleetruns' Invalid cases carries a fix sentence; a name that disagrees with `task:` or `wo:` gets the corrected name,
built with mailnames.build. In the queue, an invalid request (settled: untouched for AUTO_SETTLE_SECONDS) is denied
through fleetruns.deny with "invalid: <problem>. <fix>", its result letter filed as any denial's, logged as
`factory deny (auto)`; `runs.auto_deny_invalid` off, the console keeps it and pre-fills the same reason. A valid request
is never denied on its own.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns_auto.py'
"""
import ast
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402  (the module: its own tests are not found here again)

sys.path[:0] = [T.BIN, os.path.join(T.KIT, "hooks")]
DATE = "2026-11-07"
SLUG = "install-ledger-1-7-0-into-pipes"


class EveryCase(unittest.TestCase):
    def test_every_invalid_case_carries_a_fix_sentence(self):
        with open(os.path.join(T.BIN, "fleetruns.py")) as h:
            tree = ast.parse(h.read())
        raised = [n.exc for n in ast.walk(tree) if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)
                  and getattr(n.exc.func, "id", None) == "Invalid"]
        self.assertEqual(len(raised), 51, "fleetruns' 36 cases, v17.9's five refiles: cases (its shape, no such "
                                          "number, itself, another sender's, no request), which replace v16.5's one, "
                                          "v17.10's seven after: cases (its shape, none named, no such number, itself, "
                                          "no request, not waiting or run with exit 0 as written, a loop), and v18.4's "
                                          "preflight (a path that cannot run, a name not on the PATH: the review of #37) and value lines with no "
                                          "template: (K1; a template's own cases are bin/standing.py's)")
        self.assertEqual(len(raised), 55, "fleetruns' 36 cases, v17.9's five refiles: cases (its shape, no such "
                                          "number, itself, another sender's, no request), which replace v16.5's one, "
                                          "v17.10's seven after: cases (its shape, none named, no such number, itself, "
                                          "no request, not waiting or run with exit 0 as written, a loop), and v18.4's "
                                          "preflight (a command that does not resolve) and value lines with no "
                                          "template: (K1; a template's own cases are bin/standing.py's), and v18.5's five for a proof (K3: the requirement's ID, a proof with no expect:, an empty one, one anchored at one end, a pattern that does not compile)")
        for call in raised:
            with self.subTest(line=call.lineno):
                self.assertEqual(len(call.args), 2, "Invalid(problem, fix)")


class Queue(T.Console):
    def setUp(self):
        super().setUp()
        import factory_config
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        self.config = factory_config.load(self.toml)

    def settled(self, path, ago=120):
        then = time.time() - ago
        os.utime(path, (then, then))

    def misnamed(self, wo_in_name=False, task_in_name="clock-t2"):
        """A request whose file says wo: ORDER; its name, as filed, carries none (or the wrong task)."""
        name = "%s-builders-%s%s-%s.md" % (DATE, task_in_name, ("-" + T.WO) if wo_in_name else "", SLUG)
        return self.file(T.request(cwd=self.P("builders"), user=self.user), name=name)

    def parse_problem(self, path):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as caught:
            fleetruns.parse(self.config, path)
        return str(caught.exception), caught.exception.fix


class Fixes(Queue):
    def test_a_name_with_no_work_order_gets_the_corrected_name(self):
        _, path = self.misnamed()
        problem, fix = self.parse_problem(path)
        self.assertEqual(problem, "wo: %d, but the name carries none" % T.ORDER)
        right = "%s-builders-clock-t2-%s-%s.md" % (DATE, T.WO, SLUG)
        self.assertEqual(fix, "Refile the same body as `%s`." % right)
        import fleetruns
        _, fixed = self.file(T.request(cwd=self.P("builders"), user=self.user), name=right)
        self.assertEqual(fleetruns.parse(self.config, fixed)["id"], right[:-3], "the corrected name is valid")

    def test_a_name_with_the_wrong_task_gets_the_corrected_name_with_the_work_order_too(self):
        _, path = self.misnamed(task_in_name="clock-t3")
        problem, fix = self.parse_problem(path)
        self.assertEqual(problem, "task: clock-t2, but the name carries clock-t3")
        self.assertEqual(fix, "Refile the same body as `%s-builders-clock-t2-%s-%s.md`." % (DATE, T.WO, SLUG))

    def test_a_case_with_no_mechanical_fix_says_what_to_change(self):
        _, path = self.file(T.request(cwd=self.P("builders"), user=self.user, extra="colour: red\n"))
        problem, fix = self.parse_problem(path)
        self.assertEqual(problem, "unknown field colour")
        self.assertIn("colour", fix)
        self.assertTrue(fix.endswith("."), fix)


class AutoDeny(Queue):
    def letters(self):
        return self.mailbox("builders")

    def log(self):
        try:
            with open(self.P("data/primary/fleet-ops/fleet-ops.log")) as h:
                return h.read()
        except FileNotFoundError:
            return ""

    def test_an_invalid_request_is_denied_with_its_fix_logged_as_auto_and_its_letter_filed(self):
        rid, path = self.misnamed()
        self.settled(path)
        before = self.letters()
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(path), "denied: it no longer waits")
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            verdict = h.read()
        right = "%s-builders-clock-t2-%s-%s.md" % (DATE, T.WO, SLUG)
        self.assertIn("**Verdict:** denied: invalid: wo: %d, but the name carries none. Refile the same body as `%s`."
                      % (T.ORDER, right), verdict)
        self.assertIn("(auto)", verdict)
        self.assertEqual(len(self.letters()), len(before) + 1, "the result letter reaches the requester")
        self.assertIn("factory deny (auto)", self.log())
        self.assertIn("denied automatically", out)

    def test_a_request_still_being_written_is_left_alone(self):
        _, path = self.misnamed()
        self.factory("runs", "--list")
        self.assertTrue(os.path.exists(path), "not settled yet: it may be mid-write")

    def test_a_valid_request_is_never_denied_on_its_own(self):
        _, path = self.misnamed(wo_in_name=True)
        self.settled(path, ago=86400 * 30)
        code, out = self.factory("runs", "--list")
        self.assertTrue(os.path.exists(path), out)
        self.assertNotIn("factory deny (auto)", self.log())

    def test_the_console_s_poll_denies_it(self):
        import fleetconsole
        rid, path = self.misnamed()
        self.settled(path)
        st = fleetconsole.State(owner=self.user)
        fleetconsole.poll(self.config, st)
        self.assertFalse(os.path.exists(path))
        self.assertEqual([e["id"] for e in st.entries], [])
        self.assertIn("denied automatically", st.message)
        st.show_handled = True
        fleetconsole.poll(self.config, st)
        self.assertEqual([(h["id"], h["auto"]) for h in st.handled], [(rid, True)], "marked auto among the verdicts")

    def test_off_the_console_keeps_it_and_pre_fills_the_reason(self):
        import factory_config
        import fleetconsole
        with open(self.toml, "a") as h:
            h.write("\n[runs]\nauto_deny_invalid = false\n")
        config = factory_config.load(self.toml)
        rid, path = self.misnamed()
        self.settled(path)
        st = fleetconsole.State(owner=self.user)
        fleetconsole.poll(config, st)
        self.assertTrue(os.path.exists(path), "kept")
        fleetconsole.press(st, "d")
        right = "%s-builders-clock-t2-%s-%s.md" % (DATE, T.WO, SLUG)
        reason = "invalid: wo: %d, but the name carries none. Refile the same body as `%s`." % (T.ORDER, right)
        self.assertEqual(st.reason, reason, "the owner never types it")
        self.assertEqual(fleetconsole.press(st, "enter"), ("deny", rid, reason), "Enter files it")

    def test_the_setting_is_a_yes_or_a_no(self):
        import factory_config
        with open(self.toml, "a") as h:
            h.write("\n[runs]\nauto_deny_invalid = \"sometimes\"\n")
        with self.assertRaises(factory_config.ConfigError):
            factory_config.load(self.toml)

    def test_on_by_default(self):
        self.assertIs(self.config.runs["auto_deny_invalid"], True)


if __name__ == "__main__":
    unittest.main()
