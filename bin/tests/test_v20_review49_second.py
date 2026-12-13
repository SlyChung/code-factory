#!/usr/bin/env python3
"""V20: the second review of #49 (package 11), the gate half, and the owner's two decisions on it, each red first.

  OwnerDecisions  1: in a pace hold, an answer order and an order made from the owner's own letter go on
                  2: a shut by a limit other than the week: the fence tells each agent to end its turn with no
                     letter, and the watcher writes the owner one letter for that shut
  LiftNotNamed    finding 1: an agent told before a hold is not named "told of X, nothing picked" in the pass the hold
                  lifts; it is told again, and named only if it then takes nothing
  BadWeekKeepsTheRest  finding 3: a reading whose week does not read still stores its valid five-hour window
  Words           finding 4: the owner_reserve refusal says the reserve must be under the threshold
  ProbeRowTime    finding 7: each probe row carries the time of its own session

    python3 -m unittest discover -s bin/tests -p 'test_v20_review49_second.py'
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(KIT, "hooks", "usage_gate"))
sys.path.insert(0, os.path.join(KIT, "hooks", "write_fence"))
import watched as Wd  # noqa: E402
import test_v19_6_pace as T  # noqa: E402
import test_v19_6_probe as PR  # noqa: E402

NOW, MIN, H = Wd.NOW, Wd.MIN, 3600.0


def meter(config, limits, now):
    """A reading of each window given ({name: used}), as the status line stores it."""
    path = config.at_root(config.gate["meter_file"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    resets = {"seven_day": now + 3 * 86400, "five_hour": now + 2 * H}
    windows = {k: {"used_percentage": float(v), "resets_at": resets.get(k, now + H), "observed_at": now}
               for k, v in limits.items()}
    with open(path, "w") as h:
        json.dump(dict(windows.get("seven_day", {}), limits=windows), h)


class OwnerDecisions(Wd.Watched):

    def letter(self, stem, sender, name):
        config = self.config()
        box = os.path.join(config.correspondence, config.mailbox(stem))
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, name), "w") as h:
            h.write("**From:** %s\n**To:** %s\n**Date:** 2026-12-08\n**Subject:** a question\n"
                    "**Asking for:** a reply\n\nWhat holds the parser?\n" % (sender, stem))
        return "%s/%s" % (config.mailbox(stem), name)

    def test_an_order_made_from_the_owner_s_letter_goes_on_and_another_s_waits(self):
        import theloop
        config = self.config()
        mine = self.letter("readers", config.owner_mailbox, "2026-12-08-owner-parser.md")
        theirs = self.letter("readers", "builders", "2026-12-08-builders-parser.md")
        theloop.mail_orders(config, self.board.load(self.vault), NOW + H, NOW - H)
        orders = {o.get("letter"): o for o in self.board.load(self.vault).orders.values()}
        self.assertTrue(theloop.goes_on(orders[mine]), orders[mine])
        self.assertFalse(theloop.goes_on(orders[theirs]), orders[theirs])

    def gate_text(self, agent, limits):
        import hook
        import usage_gate
        config = self.config()
        meter(config, limits, NOW)
        me = type("F", (), {"config": config, "agent": agent})()
        return hook.Fence.gate_refusal_text(me, usage_gate.state(config.at_root(config.gate["meter_file"]), 87, NOW))

    def test_a_five_hour_shut_asks_no_letter_of_an_agent(self):
        for agent in ("builders", "readers", "inspector"):
            text = self.gate_text(agent, {"five_hour": 90, "seven_day": 40})
            self.assertIn("90% of its five_hour limit", text)
            self.assertNotIn("File one letter", text)
            self.assertIn("no letter", text)

    def test_a_weekly_shut_still_asks_one_letter_of_each(self):
        self.assertIn("File one letter", self.gate_text("builders", {"seven_day": 90}))

    def owner_letters(self):
        config = self.config()
        box = os.path.join(config.correspondence, config.owner_mailbox)
        return sorted(n for n in os.listdir(box) if n.endswith(".md")) if os.path.isdir(box) else []

    def test_the_watcher_writes_the_owner_one_letter_a_five_hour_shut(self):
        config = self.config()
        self.gate = True
        meter(config, {"five_hour": 90, "seven_day": 40}, NOW)
        for k in range(0, 4):
            self.turn(NOW + k * MIN)
        self.assertEqual(len(self.owner_letters()), 1, self.owner_letters())
        with open(os.path.join(config.correspondence, config.owner_mailbox, self.owner_letters()[0])) as h:
            text = h.read()
        self.assertIn("five_hour", text)
        self.assertIn("**From:** factory", text)

    def test_a_new_five_hour_window_shut_again_is_another_letter(self):
        import fleetwatch
        config = self.config()
        meter(config, {"five_hour": 90, "seven_day": 40}, NOW)
        self.assertTrue(fleetwatch.shut_letter(config, NOW))
        self.assertFalse(fleetwatch.shut_letter(config, NOW + MIN))
        meter(config, {"five_hour": 91, "seven_day": 41}, NOW + 3 * H)     # the next window
        self.assertTrue(fleetwatch.shut_letter(config, NOW + 3 * H))
        self.assertEqual(len(self.owner_letters()), 2)

    def test_a_weekly_shut_is_no_letter_of_the_watcher_s(self):
        import fleetwatch
        config = self.config()
        meter(config, {"seven_day": 90}, NOW)
        self.assertFalse(fleetwatch.shut_letter(config, NOW))
        self.assertEqual(self.owner_letters(), [])


class AnswerInAHold(T.Holds):
    """Decision 1: an answer order is told in a hold; the new order beside it waits."""

    def test_an_answer_order_goes_on_in_a_hold_and_its_agent_is_told(self):
        import floor
        new = self.an_idle_reader_with_a_new_order()
        config = self.config()
        T.holding_reading(config, NOW + 2 * MIN)
        qo = self.board.add_question_order(self.vault, "readers", "q-1", floor.reserve_number(config), NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.told_of(new), [], self.typed_to("readers"))
        self.assertEqual(len(self.told_of(qo)), 1, self.typed_to("readers"))
        self.assertEqual(self.run_board("pick", qo, where="readers").returncode, 0)


for _n in dir(T.Holds):
    if _n.startswith("test_") and _n not in AnswerInAHold.__dict__:
        setattr(AnswerInAHold, _n, None)


class LiftNotNamed(Wd.Watched):
    sessions = True

    def setUp(self):
        super().setUp()
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.lane("readers", "idle", session="s1", session_t0=NOW - 3600, last_call=NOW - 3600)

    def run_turns(self, a, b):
        out = []
        for k in range(a, b):
            out += [(k, w) for s, w in self.turn(NOW + k * MIN).get("loop", []) if s == "readers"]
        return out

    def test_told_before_a_hold_is_told_again_at_the_lift_and_named_only_if_it_then_stops(self):
        config = self.config()
        T.free_reading(config, NOW)
        out = self.run_turns(0, 12)
        self.assertTrue([w for _, w in out if w.startswith("told")], out)
        T.holding_reading(config, NOW + 12 * MIN)
        self.assertNotEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        held = self.run_turns(12, 40)
        self.assertFalse([w for _, w in held if "on Health" in w], held)
        T.free_reading(config, NOW + 40 * MIN)
        after = self.run_turns(40, 75)
        retold = [k for k, w in after if w.startswith("told: ")]
        named = [k for k, w in after if "on Health" in w]
        self.assertEqual(len(retold), 1, after)
        self.assertTrue(named, after)
        self.assertGreaterEqual(min(named) - retold[0], 10, after)


class BadWeekKeepsTheRest(unittest.TestCase):
    def test_a_week_that_does_not_read_still_stores_a_five_hour_window_over_the_threshold(self):
        import time
        import usage_gate
        d = tempfile.mkdtemp(prefix="v20-meter-")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        path = os.path.join(d, "meter.json")
        now = time.time()
        script = os.path.join(KIT, "hooks", "usage_gate", "statusline_meter.py")

        def feed(limits):
            return subprocess.run([sys.executable, script], input=json.dumps({"rate_limits": limits}),
                                  capture_output=True, text=True, env=dict(os.environ, FACTORY_METER_FILE=path),
                                  timeout=60).stdout.strip()
        feed({"seven_day": {"used_percentage": 55, "resets_at": now + 3 * 86400},
              "five_hour": {"used_percentage": 20, "resets_at": now + H}})
        said = feed({"seven_day": {"used_percentage": None, "resets_at": now + 3 * 86400},
                     "five_hour": {"used_percentage": 95, "resets_at": now + H}})
        self.assertEqual(said, "week ??")
        with open(path) as h:
            stored = json.load(h)["limits"]
        self.assertEqual(stored["five_hour"]["used_percentage"], 95)
        self.assertEqual(stored["seven_day"]["used_percentage"], 55)      # the old week kept until its reset
        st = usage_gate.state(path, 87, now)
        self.assertEqual((st["state"], st["limit"]), ("gated", "five_hour"))


class Words(Wd.Watched):
    def test_the_reserve_refusal_says_it_must_be_under_the_threshold(self):
        import factory_config
        self.write_config(Wd.CONFIG + "\n[gate]\nthreshold = 80\nowner_reserve = 85\n")
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        self.assertIn("must be under gate.threshold (80)", str(got.exception))
        self.assertNotIn("(85) is under", str(got.exception))


class ProbeRowTime(PR.Probe):
    def test_each_row_carries_the_time_its_session_ran(self):
        import fleetprobe
        import itertools
        ticks = itertools.count(0, 60)
        clock = lambda: T.NOW + next(ticks)                # noqa: E731
        old = fleetprobe.time.time
        fleetprobe.time.time = clock
        self.addCleanup(setattr, fleetprobe.time, "time", old)
        code = fleetprobe.probe(self.config(), ["--yes"], run=lambda *a: 12000, say=lambda line: None)
        self.assertEqual(code, 0)
        times = [r["t"] for r in self.rows()]
        self.assertGreater(len(times), 2)
        self.assertEqual(len(set(times)), len(times), times)


if __name__ == "__main__":
    unittest.main()
