#!/usr/bin/env python3
"""v18.4 (K6, K7): "I'm here" and the poke.

  here      `factory here [minutes]` tells every agent with work in flight (an order not finished: its trade, and
            whoever it waits on) one fixed line, once per window: the owner is at the console until a time, file now
            what you will need him for. A second call extends the time and tells nobody. `--end` closes it. With the
            usage gate shut nobody is told and no window opens. Counted: how many were told, how many requests filed
            inside the window.
  poke      `factory poke <agent>` gives one agent the kit's own line to read its mailbox: an agent factory.toml names,
            at most once a minute each; with the usage gate shut it asks first.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_presence.py'
"""
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402


class Presence(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        self.poked = []

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def orders(self, *rows):
        import floor
        config = self.config()
        os.makedirs(os.path.dirname(floor.record_path(config)), exist_ok=True)
        with open(floor.record_path(config), "w") as h:
            json.dump({"orders": {str(n): {"task": task, "trade": trade, "stage": stage}
                                  for n, task, trade, stage in rows}, "next": 9}, h)

    def poke(self, stem, line):
        self.poked.append((stem, line))
        return "poked %s" % stem


class Here(Presence):
    def here(self, minutes=None, now=None, shut=False):
        import presence
        return presence.here(self.config(), minutes, now or time.time(), gate_shut=lambda: shut, poke=self.poke)

    def test_only_agents_with_work_in_flight_are_told_once(self):
        self.orders((7, "p1-t2-builders", "builders", "code out"), (8, "p1-t3-builders", "readers", "code done"))
        got = self.here(60)
        self.assertEqual([s for s, _ in self.poked], ["builders"])
        line = self.poked[0][1]
        self.assertIn("The owner is at the console until", line)
        self.assertIn("File now what you will need him for, the most blocking first", line)
        self.assertEqual(got["told"], ["builders"])

    def test_a_second_call_extends_and_tells_nobody(self):
        self.orders((7, "p1-t2-builders", "builders", "code out"))
        now = time.time()
        first = self.here(30, now=now)
        again = self.here(60, now=now + 60)
        self.assertEqual(len(self.poked), 1)
        self.assertTrue(again["extended"])
        self.assertGreater(again["until"], first["until"])

    def test_end_closes_it(self):
        import presence
        self.orders((7, "p1-t2-builders", "builders", "code out"))
        now = time.time()
        self.here(60, now=now)
        presence.end(self.config(), now + 5)
        self.assertFalse(presence.state(self.config(), now + 6)["open"])
        self.here(60, now=now + 10)
        self.assertEqual(len(self.poked), 2, "a new window tells again")

    def test_the_gate_shut_tells_nobody(self):
        import presence
        self.orders((7, "p1-t2-builders", "builders", "code out"))
        got = self.here(60, shut=True)
        self.assertEqual(self.poked, [])
        self.assertIn("usage gate is shut", got["refused"])
        self.assertFalse(presence.state(self.config(), time.time())["open"])

    def test_the_two_counts(self):
        import presence
        self.orders((7, "p1-t2-builders", "builders", "code out"))
        now = time.time()
        self.here(60, now=now - 30)
        _, path = self.file(T.request(cwd=self.P("builders"), user=self.user), slug="filed-in-the-window")
        os.utime(path, (now, now))
        st = presence.state(self.config(), now + 1)
        self.assertEqual((st["open"], st["told"], st["filed"]), (True, 1, 1))

    def test_the_command(self):
        code, out = self.factory("here", "30")
        self.assertIn("usage gate is shut", out)      # the test's factory has no meter: shut, nobody told
        code, out = self.factory("here", "--end")
        self.assertEqual(code, 0, out)


class Poke(Presence):
    def poke_agent(self, stem, now=None, anyway=False, shut=False):
        import presence
        return presence.poke_agent(self.config(), stem, now or time.time(), anyway=anyway, gate_shut=lambda: shut,
                                   poke=self.poke)

    def test_the_line_is_the_kit_s_own(self):
        self.poke_agent("builders")
        self.assertEqual(self.poked, [("builders", "Read your mailbox: %s/" % self.P("correspondence/builders"))])

    def test_an_agent_not_in_factory_toml_is_refused(self):
        import presence
        with self.assertRaises(presence.Refused):
            self.poke_agent("nobody")
        self.assertEqual(self.poked, [])

    def test_once_a_minute(self):
        import presence
        now = time.time()
        self.poke_agent("builders", now)
        with self.assertRaises(presence.Refused):
            self.poke_agent("builders", now + 30)
        self.poke_agent("readers", now + 30)
        self.poke_agent("builders", now + 61)
        self.assertEqual([s for s, _ in self.poked], ["builders", "readers", "builders"])

    def test_the_gate_s_question(self):
        import presence
        with self.assertRaises(presence.Ask):
            self.poke_agent("builders", shut=True)
        self.assertEqual(self.poked, [])
        self.poke_agent("builders", shut=True, anyway=True)
        self.assertEqual(len(self.poked), 1)

    def test_the_command_asks_with_the_gate_shut(self):
        with open(self.sessions, "w") as h:
            h.write("toyworks-builders\n")
        code, out = self.factory("poke", "builders", answers="n\n")
        self.assertIn("usage gate is shut", out)
        self.assertNotIn("Read your mailbox", self.calls_text())
        code, out = self.factory("poke", "builders", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Read your mailbox: %s/" % self.P("correspondence/builders"), self.calls_text())


class Defaults(unittest.TestCase):
    def test_the_lengths(self):
        sys.path.insert(0, os.path.join(T.KIT, "hooks"))
        import factory_config
        d = factory_config.DEFAULTS["runs"]
        self.assertEqual((d["here_minutes"], d["here_lengths"]), (60, [30, 60, 120]))


if __name__ == "__main__":
    unittest.main()
