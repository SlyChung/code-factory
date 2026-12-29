#!/usr/bin/env python3
"""Review of #31 (v17.10), items 1 to 5.

  1  a replacement frees its dependents, whatever its predecessor's state: a request's replacement is the same sender's
     request whose own `refiles:` names it (the newest, where several do), followed on; the link is read from that
     field, never from a withdrawn request's reason text. Failed, denied, refused by its check: the replacement's exit
     0 frees the dependents; a failed replacement keeps them held until its own replacement runs with exit 0. A new
     request `after:` a failed one with a waiting replacement is accepted as it is written
  2  `after:` is read from the request's header only, never from its command block
  3  the failed request's result letter names its sender's own held requests; every waiting request held through the
     chain gets its sender's one letter, unless that sender was written to already
  4  `factory run --chain` and `--batch` exit non-zero when they stop before the end
  5  a predecessor withdrawn with no replacement: its dependents' senders get the held letter once, from the pass that
     sees it (a record keeps it from being sent again)

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_review31.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_v17_10_after as A  # noqa: E402
import test_v17_10_dependents as D  # noqa: E402

T = A.T


class Fixture(A.Fixture):
    letters = D.Told.letters
    text = D.Told.text

    def handle(self, rid, verdict):
        """Close a waiting request with this verdict, as the console's close() does, without running anything."""
        import fleetruns
        fleetruns.close(self.config(), rid, verdict, None)

    def held(self, rid):
        import fleetruns
        config = self.config()
        return fleetruns.held_by(config, fleetruns.parse(config, self.P("correspondence/runs/%s.md" % rid)))

    def label(self, rid):
        import fleetruns
        return fleetruns.label_of(self.config(), rid)

    def asking(self, stem, name):
        return next(l for l in self.text(stem, name).splitlines()
                    if l.startswith("**Asking for:**"))[len("**Asking for:**"):].strip()


class Replaced(Fixture):
    def test_failed_then_its_replacement_exits_0_the_dependent_runs(self):
        failing, _ = self.req("failing", block="exit 1\n")
        dep, _ = self.req("dep", sender="readers", after=failing)
        self.assertIn("exit 1", self.run_it(failing)[1])
        fixed, _ = self.req("fixed", refiles=failing)
        self.assertTrue(self.held(dep), "held while the replacement waits")
        self.assertEqual(self.run_it(fixed)[0], 0)
        self.assertEqual(self.held(dep), [])
        code, out = self.run_it(dep)
        self.assertEqual(code, 0, out)
        self.assertNotIn("is held", out)

    def test_denied_and_refused_by_its_check_the_same(self):
        for verdict in ("denied: not now", "refused: its check failed"):
            with self.subTest(verdict=verdict):
                first, _ = self.req("first-" + verdict[:6])
                dep, _ = self.req("dep-" + verdict[:6], sender="readers", after=first)
                self.handle(first, verdict)
                self.assertTrue(self.held(dep))
                fixed, _ = self.req("fixed-" + verdict[:6], refiles=first)
                self.assertEqual(self.run_it(fixed)[0], 0)
                self.assertEqual(self.held(dep), [])

    def test_a_failed_replacement_keeps_it_held_until_its_own_replacement_passes(self):
        first, _ = self.req("first")
        dep, _ = self.req("dep", sender="readers", after=first)
        self.handle(first, "ran, exit 1")
        again, _ = self.req("again", refiles=first)
        self.handle(again, "ran, exit 2")
        self.assertTrue(self.held(dep))
        third, _ = self.req("third", refiles=again)
        self.assertEqual(self.run_it(third)[0], 0)
        self.assertEqual(self.held(dep), [])

    def test_the_newest_replacement_stands_for_it(self):
        first, _ = self.req("first")
        dep, _ = self.req("dep", sender="readers", after=first)
        self.handle(first, "ran, exit 1")
        older, _ = self.req("older", refiles=first)
        self.handle(older, "denied: wrong path")
        newer, _ = self.req("newer", refiles=first)
        self.numbered()
        import fleetruns
        self.assertEqual(fleetruns.followed(self.config(), first), newer)

    def test_after_a_failed_one_with_a_waiting_replacement_is_accepted_as_written(self):
        first, _ = self.req("first")
        self.handle(first, "ran, exit 1")
        self.req("fixed", refiles=first)
        _, path = self.req("late", sender="readers", after=first)
        self.assertEqual(self.parse(path, writing=True)["fields"]["after"], first)

    def test_a_withdrawn_request_s_reason_text_is_no_link(self):
        passing, _ = self.req("passing")
        self.assertEqual(self.run_it(passing)[0], 0)
        first, path = self.req("first")
        dep, _ = self.req("dep", sender="readers", after=first)
        gone = self.P("correspondence/runs/withdrawn/%s.md" % first)
        os.rename(path, gone)
        with open(gone, "a") as h:                      # an agent's own line, naming a request that passed
            h.write("\nwithdrawn: superseded by %s\n" % passing)
        self.assertTrue(self.held(dep), "no refiles: points from it: still held")

    def test_the_letter_says_what_frees_it(self):
        first, _ = self.req("first")
        self.req("dep", sender="readers", after=first)
        self.assertEqual(self.factory("deny", first, "not now")[0], 0)
        text = self.text("readers", self.letters("readers")[0])
        self.assertIn("until a request that replaces", " ".join(text.split()))
        self.assertIn("with `refiles:` runs with exit 0", " ".join(text.split()))
        self.assertIn("cannot run again", text)


class HeaderOnly(Fixture):
    def test_an_after_line_in_the_block_is_not_after(self):
        first, _ = self.req("first")
        block = "cat > conf.ini <<'EOF'\nafter: %s\nEOF\n" % first
        dep, _ = self.req("dep", sender="readers", block=block)
        import fleetruns
        self.assertEqual(fleetruns.after_ids(self.config(), dep), [])
        self.assertEqual(self.factory("deny", first, "no")[0], 0)
        self.assertEqual(self.letters("readers"), [], "no held letter for a request that names nothing")


class Chain(Fixture):
    def test_the_failed_request_s_letter_names_its_sender_s_own_held_ones(self):
        r1, _ = self.req("step-1", block="exit 1\n")
        r2, _ = self.req("step-2", after=r1)
        r3, _ = self.req("step-3", after=r2)
        self.assertIn("exit 1", self.run_it(r1)[1])
        mine = self.letters("builders")
        self.assertEqual(len(mine), 1, "the result letter only")
        text = self.text("builders", mine[0])
        line = next(l for l in text.splitlines() if l.startswith("Held by this"))
        self.assertIn(self.label(r2) + ",", line)
        self.assertIn(self.label(r3) + " (yours)", line)

    def test_a_dependent_further_down_the_chain_from_another_agent_is_told(self):
        r1, _ = self.req("step-1")
        r2, _ = self.req("step-2", after=r1)
        r3, _ = self.req("step-3", sender="readers", after=r2)
        self.assertEqual(self.factory("deny", r1, "not now")[0], 0)
        told = self.letters("readers")
        self.assertEqual(len(told), 1, told)
        self.assertIn(self.label(r3) + " runs after", self.text("readers", told[0]))

    def test_one_letter_per_sender_naming_each_of_its_held_requests(self):
        r1, _ = self.req("step-1")
        a, _ = self.req("a", sender="readers", after=r1)
        b, _ = self.req("b", sender="readers", after=a)
        self.assertEqual(self.factory("deny", r1, "not now")[0], 0)
        told = self.letters("readers")
        self.assertEqual(len(told), 1, told)
        text = self.text("readers", told[0])
        self.assertIn("%s, %s run after" % (self.label(a), self.label(b)), text)


class ExitCodes(Fixture):
    def test_chain_exits_non_zero_when_it_stops_at_a_failed_run(self):
        r1, _ = self.req("step-1", block="exit 1\n")
        r2, _ = self.req("step-2", after=r1)
        code, out = self.factory("run", r2, "--chain", answers="y\ny\n")
        self.assertIn("stopped at", out)
        self.assertNotEqual(code, 0, out)

    def test_batch_exits_non_zero_when_it_stops_at_one_not_confirmed(self):
        self.req("step-1")
        self.req("step-2")
        code, out = self.factory("run", "--batch", "fix", answers="y\nn\n")
        self.assertIn("stopped at", out)
        self.assertNotEqual(code, 0, out)

    def test_zero_when_every_one_ran(self):
        r1, _ = self.req("step-1")
        r2, _ = self.req("step-2", after=r1)
        code, out = self.factory("run", r2, "--chain", answers="y\ny\n")
        self.assertEqual(code, 0, out)


class WithdrawnNoReplacement(Fixture):
    def runs_pass(self):
        import fleetwatch
        return fleetwatch.runs_pass(self.config(), A.OLD + 10 ** 6)

    def test_the_dependent_s_sender_is_told_once_by_the_pass(self):
        first, path = self.req("first")
        self.req("dep", sender="readers", after=first)
        os.rename(path, self.P("correspondence/runs/withdrawn/%s.md" % first))
        self.runs_pass()
        told = self.letters("readers")
        self.assertEqual(len(told), 1, told)
        self.assertIn("was withdrawn", self.text("readers", told[0]))
        self.runs_pass()
        self.assertEqual(self.letters("readers"), told, "never again")

    def test_not_for_one_superseded_by_a_replacement(self):
        first, _ = self.req("first")
        self.req("dep", sender="readers", after=first)
        self.req("fixed", refiles=first)
        self.runs_pass()
        self.assertEqual(self.letters("readers"), [])


if __name__ == "__main__":
    unittest.main()
