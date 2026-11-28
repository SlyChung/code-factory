#!/usr/bin/env python3
"""v18.5 (K3): a proof says what proves it. A request may carry `expect:`, a fixed string, or a pattern written
anchored (`^...$`) and matched against each line of the output. Not met: the verdict says the run exited 0 and the
expectation was not met, and it counts as failed everywhere a failure counts (after:, a batch, the numbers). A
request that names a `requirement:` reads that requirement's result: it is a proof, and must carry `expect:`, or it is
refused at filing with the form to use. An ordinary request without one runs as today.

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_expect.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402


class Expect(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]

    def run_one(self, block, expect=None, requirement=None, slug="a-proof"):
        extra = ("expect: %s\n" % expect if expect else "") + ("requirement: %s\n" % requirement if requirement else "")
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, block=block, extra=extra), slug=slug)
        code, out = self.factory("run", rid, answers="y\n")
        return rid, code, out

    def verdict(self, rid):
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            return h.read().split("\n")[0]

    def test_the_expected_text_in_the_output(self):
        rid, code, out = self.run_one("echo 3 passed\n", expect="3 passed")
        self.assertEqual(self.verdict(rid), "**Verdict:** ran, exit 0")

    def test_an_anchored_pattern(self):
        rid, code, out = self.run_one("echo collected 12 items\necho 12 passed in 0.5s\n", expect="^12 passed in .*$")
        self.assertEqual(self.verdict(rid), "**Verdict:** ran, exit 0")

    def test_without_it_the_run_is_not_clean(self):
        rid, code, out = self.run_one("echo collected 0 items\n", expect="3 passed")
        self.assertEqual(self.verdict(rid), "**Verdict:** expectation not met (ran, exit 0)")
        self.assertIn("expectation not met", out)
        letter = [n for n in self.mailbox("builders") if "a-proof" in n][-1]
        with open(self.P("correspondence/builders/" + letter)) as h:
            self.assertIn("expectation not met", h.read())

    def test_after_does_not_run_behind_a_miss(self):
        import factory_config
        import fleetruns
        first, _, _ = self.run_one("echo nothing\n", expect="3 passed", slug="first")
        rid, path = self.file(T.request(cwd=self.P("builders"), user=self.user, extra="after: %s\n" % first),
                              slug="behind")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        req = fleetruns.parse(factory_config.load(self.toml), path)
        self.assertTrue(fleetruns.held_by(factory_config.load(self.toml), req))

    def test_a_proof_without_expect_is_refused_with_the_form(self):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("builders"), user=self.user, extra="requirement: clock-t7-r1\n")
        with self.assertRaises(fleetruns.Invalid) as got:
            fleetruns.parse_bytes(factory_config.load(self.toml), "2026-10-29-builders-clock-t2-%s-a-proof.md" % T.WO,
                                  text.encode(), writing=True)
        self.assertIn("expect:", str(got.exception) + got.exception.fix)
        self.assertIn("clock-t7-r1", str(got.exception) + got.exception.fix)

    def test_an_ordinary_request_runs_as_today(self):
        rid, code, out = self.run_one("echo hello\n", slug="ordinary")
        self.assertEqual((code, self.verdict(rid)), (0, "**Verdict:** ran, exit 0"))


class TheBound(unittest.TestCase):
    """The review of #39, item 3: a pattern whose match does not finish within a fixed short time is a miss, said as
    such; it can never hold the runner (a rerun window runs it in the watcher's unasked pass)."""

    def setUp(self):
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]

    def test_a_catastrophic_pattern_on_a_long_line_is_a_miss_within_the_bound(self):
        import time
        import fleetruns
        start = time.monotonic()
        got = fleetruns.expectation(r"^(a+)+$", "a" * 40 + "b\n")
        took = time.monotonic() - start
        self.assertEqual(got[0], False)
        self.assertIn("did not finish", got[1])
        self.assertLess(took, fleetruns.EXPECT_SECONDS + 3, "bounded")

    def test_an_ordinary_anchored_pattern_still_passes_and_a_fixed_string_too(self):
        import fleetruns
        self.assertEqual(fleetruns.expectation(r"^12 passed in .*$", "collected 12\n12 passed in 0.5s\n")[0], True)
        self.assertEqual(fleetruns.expectation(r"^13 passed in .*$", "12 passed in 0.5s\n")[0], False)
        self.assertEqual(fleetruns.expectation("3 passed", "== 3 passed ==\n")[0], True)


class TheBoundAtTheRunner(Expect):
    def test_the_runner_says_the_pattern_did_not_finish(self):
        rid, code, out = self.run_one("printf 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab\\n'\n", expect="^(a+)+$")
        self.assertEqual(self.verdict(rid), "**Verdict:** expectation not met (ran, exit 0)")
        self.assertIn("did not finish", out)


for _name in [n for n in dir(Expect) if n.startswith("test_")]:     # its own test, not Expect's again
    setattr(TheBoundAtTheRunner, _name, None)


class TheNumbers(unittest.TestCase):
    """It counts as failed in the numbers (bin/runstats.py) and in a template candidate's history (bin/standing.py)."""

    def test_classified_as_failed(self):
        sys.path[:0] = [T.BIN, os.path.join(T.KIT, "hooks")]
        import runstats
        import standing
        self.assertEqual(runstats.kind_of("expectation not met (ran, exit 0)"), "failed")
        self.assertEqual(runstats.kind_of("ran, exit 0"), "clean")
        self.assertEqual(standing.kind_of("expectation not met (ran, exit 0)"), "failed")


class Page(unittest.TestCase):
    def test_testing_md_says_where_the_expectation_comes_from(self):
        with open(os.path.join(T.KIT, "method", "testing.md")) as h:
            text = h.read()
        self.assertLess(len(text.split()), 2000)
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("A proof's `expect:` is written from the requirement's own words before the request is filed",
                      flat)


if __name__ == "__main__":
    unittest.main()
