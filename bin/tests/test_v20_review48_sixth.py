#!/usr/bin/env python3
"""The sixth review of #48 (package 15, the rulings of 2026-12-10).

1. The told clock in a pace hold. readers is stopped (lane idle, a session up, `board idle` not run). The owner's
   letter becomes a mail order that goes on in the hold and is told; readers never picks it. It must be named on
   Health ("nothing picked"), whatever the hold withholds from it around that order. The fifth review's rule (clear the
   clock on the pass where nothing was withheld before and something is now) cleared the owner's order's clock when the
   first ordinary order was withheld after it was told; the order is never told again, so no clock restarts. Now, on
   that transition, the clock is kept when an order that goes on has been told to that agent and its clock is running.
2. `rehearsal read` says the rehearsal has not exercised v20 whenever the kit row is not seen, "seen to fail"
   included (it tested the row's first word).
5. `factory check vault --provisional` runs alone: with `--json` it ran an ordinary check with `--provisional` as a
   path. fleetcheck refuses the pair, saying so (the read hook's half is in hooks/read_fence/tests).
6. `rehearsal read` says how to start over when the kit row is not seen.

    python3 tests/run_detached.py python3 -m unittest discover -s bin/tests -p 'test_v20_review48_sixth.py'
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import watched as Wd  # noqa: E402
import test_v19_6_pace as T  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class Hold(Wd.Watched):
    """readers stopped, with the owner's letter on its list; `ordinary` ordinary orders on its list at the start."""
    sessions = True
    ordinary = 1

    def setUp(self):
        super().setUp()
        self.ords = []
        for _ in range(self.ordinary):
            self.add_ordinary(NOW)
        self.lane("readers", "idle", session="s1", session_t0=NOW - 3600, last_call=NOW - 3600)

    def add_ordinary(self, t):
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ords.append(r.stdout.split()[0])
        self.board.settle(self.vault, t)

    def move_away(self, oid, t):
        """The order leaves readers' list (moved to builders): the record only, no pass."""
        def apply(rec, o):
            o["agent"] = "builders"
        self.board._order_change(self.vault, oid, "planner", t, "test-move", apply)

    def owner_letter(self):
        cfg = self.config()
        path = os.path.join(cfg.correspondence, cfg.mailbox("readers"), "2026-11-30-%s-parser.md" % cfg.owner_mailbox)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("**From:** %s\n**To:** readers\n**Asking for:** a fix in your repo\n\nThe parser.\n"
                    % cfg.owner_mailbox)
        os.utime(path, (NOW - 7200, NOW - 7200))

    def named(self, events=None, hold=True, turns=40):
        """-> the turns on which readers is named on Health, driving the watcher's own turn."""
        cfg = self.config()
        (T.holding_reading if hold else T.free_reading)(cfg, NOW)
        self.owner_letter()
        out = []
        for k in range(turns):
            for f in (events or {}).get(k, []):
                f(k)
            out += [k for s, w in self.turn(NOW + k * MIN).get("loop", []) if s == "readers" and "on Health" in w]
        return out


class OnlyOwnerThenOrdinary(Hold):
    ordinary = 0

    def test_the_first_order_withheld_after_the_owner_s_tell_keeps_its_clock(self):
        named = self.named({14: [lambda k: self.add_ordinary(NOW + k * MIN)]})
        self.assertTrue(named, "the first ordinary order withheld in the hold cleared the owner's order's clock")


class AfterNamed(Hold):
    ordinary = 0

    def test_an_order_withheld_after_the_naming_does_not_take_it_away(self):
        named = self.named({25: [lambda k: self.add_ordinary(NOW + k * MIN)]})
        self.assertTrue([k for k in named if k >= 30], "named, then the first withheld order took the naming away")


class EmptiesRefills(Hold):
    def test_a_withheld_list_that_empties_and_refills_keeps_the_clock(self):
        named = self.named({12: [lambda k: self.move_away(self.ords[0], NOW + k * MIN)],
                            14: [lambda k: self.add_ordinary(NOW + k * MIN)]})
        self.assertTrue(named, "a withheld list that emptied and refilled cleared the owner's order's clock")


class TwoHolds(Hold):
    def test_named_in_the_second_hold(self):
        cfg = self.config()
        named = self.named({12: [lambda k: T.free_reading(cfg, NOW + k * MIN)],
                            14: [lambda k: T.holding_reading(cfg, NOW + k * MIN)]}, turns=45)
        self.assertTrue([k for k in named if k >= 14], "never named in the second hold, the owner's order untaken")


class Shrinks(Hold):
    ordinary = 2

    def test_a_shrinking_withheld_list_keeps_the_clock(self):
        self.assertTrue(self.named({14: [lambda k: self.move_away(self.ords[1], NOW + k * MIN)]}))


class NoHold(Hold):
    ordinary = 0

    def test_named_with_no_hold(self):
        self.assertTrue(self.named(hold=False))


# ---------------------------------------------------------------- rehearsal read

import rehearsal  # noqa: E402
import kitseen  # noqa: E402


class ReadSaysNotExercised(unittest.TestCase):
    """2 and 6: `rehearsal read` on a rehearsal whose kit row is seen to fail, not seen, and seen."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.mine = os.path.join(os.path.realpath(rehearsal.KIT), "bin", "factory")

        root = self.root

        class Config:
            agents = {"readers": {}, "builders": {}}
            layout = {"tools_dir": "_tools"}

            def at_root(self, p):
                return os.path.join(root, p)
        self.config = Config()
        os.makedirs(os.path.join(self.root, "_tools", "floor"))
        self.rows = []
        self.orig = rehearsal.read_rows, rehearsal.read_marker
        rehearsal.read_marker = lambda root: {"root": self.root, "made": NOW, "config": "unused"}
        rehearsal.read_rows = lambda config: [("kit", "the kit row", "why", rehearsal.row_kit(self.config, None, None,
                                                                                               None))]
        import factory_config
        self.orig_load = factory_config.load
        factory_config.load = lambda path=None: self.config

    def tearDown(self):
        import factory_config
        rehearsal.read_rows, rehearsal.read_marker = self.orig
        factory_config.load = self.orig_load
        self.tmp.cleanup()

    def note(self, stem, finds):
        self.assertTrue(kitseen.note(self.config, stem, NOW, finds=finds))

    def said(self):
        lines = []
        rehearsal.read(self.root, out=lines.append)
        return "\n".join(lines)

    def test_seen_to_fail_says_not_exercised_and_how_to_start_over(self):
        self.note("readers", self.mine)
        self.note("builders", "/elsewhere/bin/factory")
        said = self.said()
        self.assertIn("seen to fail", said)
        self.assertIn("has not exercised v20", said)
        self.assertIn("rehearsal remove", said)
        self.assertIn("make", said.split("rehearsal remove", 1)[1])

    def test_not_seen_says_not_exercised(self):
        self.note("readers", self.mine)
        self.assertIn("has not exercised v20", self.said())

    def test_seen_says_nothing_of_it(self):
        self.note("readers", self.mine)
        self.note("builders", self.mine)
        said = self.said()
        self.assertIn("| seen ", said)
        self.assertNotIn("has not exercised v20", said)


# ---------------------------------------------------------------- --provisional alone

import fleetcheck  # noqa: E402


class ProvisionalAlone(unittest.TestCase):
    """5: `--provisional` with `--json` (or anything else) is refused and says so, never read as a path."""

    def test_provisional_with_json_is_refused_saying_so(self):
        for argv in (["vault", "--provisional", "--json"], ["vault", "--json", "--provisional"]):
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(fleetcheck.main(argv, out=out, err=err), 2)
                self.assertIn("--provisional", err.getvalue())
                self.assertIn("alone", err.getvalue())
                self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
