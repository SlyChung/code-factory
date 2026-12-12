#!/usr/bin/env python3
"""V20, the halt addendum, H3: the interrupt, not built.

The CLI's documentation says its interrupt (Escape) ends a turn but leaves the session's background subagents running,
and their results start a later turn (code.claude.com/docs/en/interactive-mode, /sub-agents, /hooks). The rulings of
2026-12-10 evening (5): then the interrupt is not built; a turn under way finishes however long it takes, and the halt
says which sessions are still working. The owner's question.

  --now       recorded (halt.json's `now`), says it interrupts no session and why, and names the sessions working;
              nothing is typed into any session, Escape included
  the grace   halt.grace_minutes (10): past it the watcher's halted turn names each session still working, once for
              each change of who is, in its log ("halt working")
  the record  interrupted.json is never written; one left by hand is read, and removed at the resume

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_now.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, BIN)
import test_v20_halt_door as D  # noqa: E402

NOW, MIN = D.NOW, D.MIN
WORKING = {"idle": ["readers"], "working": ["builders"], "down": []}


class Now(D.Halted):
    def test_now_is_recorded_interrupts_nothing_and_names_who_works(self):
        import halt
        said = halt.halt_factory(self.config(), NOW, at_once=True, found=WORKING)
        self.assertTrue(halt.read(self.config())["now"])
        text = "\n".join(said)
        self.assertIn("--now interrupts no session", text)
        self.assertIn("background subagents running", text)
        self.assertIn("1 idle, 1 let finish (builders), 0 interrupted", text)
        self.assertEqual(self.keys_sent(), [], "no Escape, no line: nothing is typed")

    def test_now_after_a_plain_halt_says_the_same(self):
        import halt
        halt.halt_factory(self.config(), NOW, found=WORKING)
        said = halt.halt_factory(self.config(), NOW + MIN, at_once=True, found=WORKING)
        self.assertIn("--now interrupts no session", "\n".join(said))
        self.assertEqual(self.keys_sent(), [])


class Grace(D.Halted):
    def test_the_default_is_ten_minutes(self):
        self.assertEqual(self.config().halt["grace_minutes"], 10)

    def test_the_setting_is_a_whole_number_zero_or_more(self):
        import factory_config
        with open(self.config().path) as h:
            text = h.read()
        for value, ok in (("3", True), ("0", True), ("-1", False), ('"ten"', False), ("2.5", False)):
            path = os.path.join(self.root, "grace-%s.toml" % len(value))
            with open(path, "w") as h:
                h.write(text + "\n[halt]\ngrace_minutes = %s\n" % value)
            with self.subTest(value=value):
                if ok:
                    self.assertEqual(factory_config.load(path).halt["grace_minutes"], int(value))
                else:
                    with self.assertRaises(factory_config.ConfigError):
                        factory_config.load(path)

    def test_past_the_grace_each_session_still_working_is_named_once(self):
        import fleetwatch
        config = self.config()
        self.halt(NOW)
        got = fleetwatch.halt_pass(config, NOW + 5 * MIN, found=WORKING)
        self.assertEqual([s for s, _ in got], ["*"], "inside the grace: nothing named")
        got = fleetwatch.halt_pass(config, NOW + 11 * MIN, found=WORKING)
        self.assertEqual([s for s, _ in got], ["*", "builders"])
        self.assertIn("still working", got[1][1])
        got = fleetwatch.halt_pass(config, NOW + 13 * MIN, found=WORKING)
        self.assertEqual([s for s, _ in got], ["*"], "named once")
        said = [e for e in fleetwatch.read_log(config, NOW + 20 * MIN) if e.get("kind") == "halt working"]
        self.assertEqual([e["agents"] for e in said], [["builders"]])
        fleetwatch.halt_pass(config, NOW + 15 * MIN, found={"idle": ["builders"], "working": [], "down": []})
        said = [e for e in fleetwatch.read_log(config, NOW + 20 * MIN) if e.get("kind") == "halt working"]
        self.assertEqual([e["agents"] for e in said], [["builders"], []], "its turn ended: said")
        self.assertEqual(self.keys_sent(), [])

    def test_through_the_watcher_s_turn(self):
        self.lane("builders", state="working", last_call=NOW + 10 * MIN)
        self.halt(NOW)
        got = self.turn(NOW + 11 * MIN)
        self.assertEqual(list(got), ["halt"])
        self.assertIn("builders", [s for s, _ in got["halt"]])
        self.assertNotIn("readers", [s for s, _ in got["halt"]])
        self.assertEqual(self.keys_sent(), [])


class Interrupted(D.Halted):
    def test_it_is_never_written_and_one_left_is_read_and_removed_at_the_resume(self):
        import halt
        config = self.config()
        halt.halt_factory(config, NOW, at_once=True, found=WORKING)
        self.assertFalse(os.path.exists(halt.path(config, halt.INTERRUPTED)))
        self.assertEqual(halt.interrupted(config), [])
        with open(halt.path(config, halt.INTERRUPTED), "w") as h:
            json.dump({"sessions": [{"agent": "builders", "order": "wo-%d" % 7, "uncommitted": 2, "at": halt.iso(NOW)}]}, h)
        self.assertEqual([s["agent"] for s in halt.interrupted(config)], ["builders"])
        halt.resume_factory(config, NOW + MIN)
        self.assertFalse(os.path.exists(halt.path(config, halt.INTERRUPTED)))


if __name__ == "__main__":
    unittest.main()
