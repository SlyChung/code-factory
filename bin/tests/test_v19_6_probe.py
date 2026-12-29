#!/usr/bin/env python3
"""v19.6 (K2): `factory probe`, the owner's. It starts each subagent definition under agents/ once, in a headless session
of the type that owns it, with a brief that asks for nothing, and records the start size it read in the watcher's
folder (<tools_dir>/watch/probes.jsonl), marked as a probe; the monitor adds it to v19.4's start-size record. It says
first how many sessions it will start and starts none without --yes; it starts none while the gate is shut or the
factory holds to its pace. Never on install or upgrade.

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_probe.py'
"""
import glob
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402
import test_v19_2_fork as K  # noqa: E402
import test_v19_6_pace as T  # noqa: E402

KIT = os.path.dirname(os.path.dirname(HERE))
NOT_SUBAGENTS = ("CLAUDE.md", "charter.md", "overlay.md")


class Probe(F.Floor):
    def setUp(self):
        super().setUp()
        self.write_config(F.INSPECTOR + K.MILLWRIGHT)
        self.started = []
        T.free_reading(self.config(), T.NOW)             # under the gate and the pace (no reading: the gate is shut)

    def probe(self, *argv, sizes=None, now=None):
        import fleetprobe
        lines = []

        def run(config, stem, kind, name):
            self.started.append((stem, kind, name))
            got = (sizes or {}).get(name, 12000)
            if isinstance(got, Exception):
                raise got
            return got
        code = fleetprobe.probe(self.config(), list(argv), run=run, now=now or T.NOW, say=lines.append)
        return code, "\n".join(lines)

    def rows(self):
        import fleetprobe
        path = fleetprobe.probes_path(self.config())
        if not os.path.exists(path):
            return []
        with open(path) as h:
            return [json.loads(l) for l in h if l.strip()]

    def test_every_definition_under_agents_is_one(self):
        import fleetprobe
        files = sorted(p for p in glob.glob(os.path.join(KIT, "agents", "*", "*.md"))
                       if os.path.basename(p) not in NOT_SUBAGENTS)
        got = sorted(os.path.join(KIT, "agents", kind, name + ".md") for kind, name in fleetprobe.definitions())
        self.assertEqual(got, files)
        self.assertEqual(len(got), 22)      # v22.2 (K1): the order-inspector; v22.3 (K6): the phase-checker; v2.0.0: the repair-reader

    def test_it_says_how_many_sessions_first_and_starts_none_without_yes(self):
        code, out = self.probe()
        self.assertEqual(code, 0)
        self.assertIn("22 sessions", out)
        self.assertIn("--yes", out)
        self.assertEqual((self.started, self.rows()), ([], []))

    def test_with_yes_each_definition_starts_once_and_is_recorded_as_a_probe(self):
        code, out = self.probe("--yes", sizes={"scout": 9100})
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.started), 22)
        self.assertEqual(len({(k, n) for _, k, n in self.started}), 22)
        rows = self.rows()
        self.assertEqual(len(rows), 22)
        self.assertTrue(all(r["probe"] is True and r["t"] == T.NOW for r in rows))
        scout, = [r for r in rows if r["name"] == "scout"]
        self.assertEqual((scout["type"], scout["start_size"]), ("trade", 9100))
        types = {self.config().agents[s]["type"] for s, _, _ in self.started}
        self.assertEqual(types, {"trade", "vault", "planner", "inspector", "millwright"})
        self.assertIn("22 started", out)

    def test_a_run_that_fails_is_said_and_the_rest_go_on(self):
        code, out = self.probe("--yes", sizes={"review": RuntimeError("no answer"), "reader": None})
        self.assertEqual(len(self.started), 22)
        bad = {r["name"]: r for r in self.rows() if r["start_size"] is None}
        self.assertEqual(sorted(bad), ["reader", "review"])
        self.assertIn("RuntimeError", bad["review"]["outcome"])
        self.assertIn("2 not measured", out)

    def test_it_starts_none_while_the_gate_is_shut_or_the_factory_holds(self):
        os.remove(self.config().at_root(self.config().gate["meter_file"]))
        code, out = self.probe("--yes")
        self.assertNotEqual(code, 0, "no reading: the gate decides as it does today")
        T.write_meter(self.config(), 90, T.NOW, share=0.5)
        code, out = self.probe("--yes")
        self.assertNotEqual(code, 0)
        self.assertIn("gate", out)
        T.holding_reading(self.config(), T.NOW)
        code, out = self.probe("--yes")
        self.assertNotEqual(code, 0)
        self.assertIn("pace", out)
        self.assertEqual((self.started, self.rows()), ([], []))


class Command(unittest.TestCase):
    def test_it_is_the_owner_s_command_and_listed(self):
        import factorycli
        self.assertIn("probe", factorycli.COMMANDS)
        self.assertIn("probe [--yes]", factorycli.USAGE)


class StartSize(unittest.TestCase):
    """The start size from a headless session's stream-json lines: the first assistant message of the subagent (its
    parent_tool_use_id set), input + cache creation + cache read of its first call."""

    def lines(self, *msgs):
        return [json.dumps(m) for m in msgs]

    def test_the_subagent_s_first_message(self):
        import fleetprobe
        main = {"type": "assistant", "parent_tool_use_id": None,
                "message": {"usage": {"input_tokens": 5, "cache_creation_input_tokens": 30000, "cache_read_input_tokens": 0}}}
        sub = {"type": "assistant", "parent_tool_use_id": "toolu_1",
               "message": {"usage": {"input_tokens": 3, "cache_creation_input_tokens": 8000, "cache_read_input_tokens": 1000}}}
        later = dict(sub, message={"usage": {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 99999}})
        self.assertEqual(fleetprobe.start_size_of(self.lines(main, sub, later) + ["not json"]), 9003)

    def test_none_when_no_subagent_ran(self):
        import fleetprobe
        self.assertIsNone(fleetprobe.start_size_of(self.lines({"type": "result", "usage": {"input_tokens": 1}})))


if __name__ == "__main__":
    unittest.main()
