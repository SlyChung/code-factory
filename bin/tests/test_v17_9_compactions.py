#!/usr/bin/env python3
"""v17.9, part A (K1, K2): every compaction is counted; idle compaction is a setting the kit knows.

  the hook   every type's settings run hooks/compact_record/record.py as a PostCompact hook (the CLI's: it runs after
             a compaction, for `manual` (/compact) and `auto` (the window, and idle compaction), and it cannot block
             one). It only measures: one line in <tools_dir>/watch/compactions.jsonl, beside the fresh pass's record:
             the time, the agent, its type, the trigger, and two counts taken then, the agent's inbox and its running
             requests. Never a path or any text, never the summary; nothing on stdout; exit 0 whatever happens to it.
             Not enforcement, so it does not fail closed
  K2         [idle_compaction.<type>] or an agent's own [agents.<stem>.idle_compaction]: `enabled` (Claude Code's
             idleCompaction) and `min_tokens` (CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS, in the settings' env), rendered
             only when set; a min_tokens under the CLI's documented 100000 is refused with its line

    python3 -m unittest discover -s bin/tests -p 'test_v17_9_compactions.py'
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetmodels as M  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RECORD = os.path.join(KIT, "hooks", "compact_record", "record.py")
TYPES = ("vault", "planner", "inspector", "trade", "millwright")      # v19.3 (K1): the planner in the orchestrator's place
WRIGHT = '\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n'


class Fixture(unittest.TestCase):
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def stem_of(self, kind):
        return next(s for s, a in self.config().agents.items() if a["type"] == kind)

    def hook(self, stem, payload, config=None):
        r = subprocess.run([sys.executable, RECORD, "--config", config or self.toml, stem],
                           input=payload if isinstance(payload, str) else json.dumps(payload),
                           capture_output=True, text=True, timeout=30, env=dict(os.environ, HOME=self.tmp))
        return r.returncode, r.stdout, r.stderr

    def record(self):
        path = self.P("_tools", "watch", "compactions.jsonl")
        try:
            with open(path) as h:
                return [json.loads(l) for l in h if l.strip()], open(path).read()
        except FileNotFoundError:
            return [], ""


class TheHook(Fixture):
    PAYLOAD = {"session_id": "s-1", "transcript_path": "/somewhere/secret.jsonl", "cwd": "/somewhere",
               "hook_event_name": "PostCompact", "compact_summary": "the summary: a secret plan"}

    def test_each_trigger_is_one_line_with_counts_only(self):
        stem = self.stem_of("trade")
        box = os.path.join(self.config().correspondence, self.config().mailbox(stem))
        os.makedirs(box, exist_ok=True)
        for n in (1, 2):
            open(os.path.join(box, "2026-11-21-keeper-clock-t2-note-%d.md" % n), "w").close()
        for trigger in ("auto", "manual"):
            code, out, err = self.hook(stem, dict(self.PAYLOAD, trigger=trigger))
            self.assertEqual((code, out), (0, ""), err)
        lines, text = self.record()
        self.assertEqual([(l["agent"], l["type"], l["trigger"], l["inbox"], l["running"]) for l in lines],
                         [(stem, "trade", "auto", 2, 0), (stem, "trade", "manual", 2, 0)])
        self.assertTrue(all(isinstance(l["t"], (int, float)) for l in lines))
        for secret in ("secret", "/somewhere", "s-1", "summary"):
            self.assertNotIn(secret, text, "never a path, an id or any text")
        self.assertEqual(set(lines[0]), {"t", "agent", "type", "trigger", "inbox", "notices", "running"})

    def test_exit_0_on_a_missing_config_an_unwritable_record_and_a_malformed_payload(self):
        """v20.6: a missing config and an unwritable record are said (stderr, exit 1), never in silence and never exit
        2; a malformed payload and an unknown agent record nothing, exit 0."""
        stem = self.stem_of("vault")
        code, out, err = self.hook(stem, dict(self.PAYLOAD, trigger="auto"), config="/no/such/factory.toml")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("compact_record:", err)
        os.makedirs(self.P("_tools"), exist_ok=True)
        with open(self.P("_tools", "watch"), "w") as h:      # the record's folder is a file: it cannot be written
            h.write("x")
        self.assertEqual(self.hook(stem, dict(self.PAYLOAD, trigger="auto"))[:2], (1, ""))
        os.remove(self.P("_tools", "watch"))
        for bad in ("not json", "[1, 2]", json.dumps({"trigger": 5}), ""):
            with self.subTest(payload=bad):
                self.assertEqual(self.hook(stem, bad)[:2], (0, ""))
        self.assertEqual(self.record()[0], [], "a malformed payload records nothing")
        self.assertEqual(self.hook("nobody", dict(self.PAYLOAD, trigger="auto"))[:2], (0, ""), "an unknown agent")

    def test_every_type_s_settings_carry_it(self):
        self.write_toml(WRIGHT)
        import fleetsettings
        for kind in TYPES:
            stem = self.stem_of(kind)
            want = fleetsettings.desired(self.config(), stem)
            with self.subTest(kind=kind):
                commands = [h["command"] for e in want["hooks"].get("PostCompact", []) for h in e["hooks"]]
                self.assertEqual(commands, ["%s %s/compact_record/record.py --config %s %s"     # v20.6: its python
                                            % (self.config().ops["system_python"], os.path.join(KIT, "hooks"),
                                               self.toml, stem)])


class IdleCompaction(Fixture):
    def desired(self, kind):
        import fleetsettings
        return fleetsettings.desired(self.config(), self.stem_of(kind))

    def test_absent_when_unset(self):
        for kind in ("vault", "trade"):
            d = self.desired(kind)
            with self.subTest(kind=kind):
                self.assertNotIn("idleCompaction", d)
                self.assertNotIn("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS", d.get("env", {}))

    def test_by_type_and_by_agent(self):
        # v19.2 (K6): the vault, a trade and the inspector work from their job lists: their tables are read and ignored,
        # nothing rendered. The orchestrator rendered its own table, and its type's; v19.3 (K1): the planner, which works
        # no list, does
        self.write_toml('\n[idle_compaction.vault]\nenabled = false\n\n[idle_compaction.trade]\nmin_tokens = 150000\n'
                        '\n[agents.planner]\ntype = "planner"\nidle_compaction = { enabled = true, min_tokens = 300000 }\n')
        vault, trade, orch, insp = (self.desired(k) for k in ("vault", "trade", "planner", "inspector"))
        self.assertNotIn("idleCompaction", vault)
        self.assertNotIn("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS", vault["env"])
        self.assertNotIn("idleCompaction", trade)
        self.assertNotIn("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS", trade.get("env", {}))
        self.assertIs(orch["idleCompaction"], True)
        self.assertEqual(orch["env"]["CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS"], "300000")
        self.assertNotIn("idleCompaction", insp)
        self.write_toml('\n[idle_compaction.planner]\nmin_tokens = 150000\n')
        orch = self.desired("planner")
        self.assertEqual(orch["env"]["CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS"], "150000", "by type")
        self.assertNotIn("idleCompaction", orch, "enabled unset: not rendered")

    def test_an_agent_s_own_wins_over_its_type(self):
        # v19.2 (K6): on the orchestrator, v19.3 (K1) the planner; the vault works from its job list and renders neither its own nor its type's
        self.write_toml('\n[idle_compaction.planner]\nenabled = false\n'
                        '\n[agents.planner]\ntype = "planner"\nidle_compaction = { enabled = true }\n')
        self.assertIs(self.desired("planner")["idleCompaction"], True)
        self.write_toml('\n[idle_compaction.vault]\nenabled = false\n'
                        '\n[agents.vault]\ntype = "vault"\nidle_compaction = { enabled = true }\n')
        self.assertNotIn("idleCompaction", self.desired("vault"))

    def test_a_value_under_the_cli_s_minimum_is_refused_with_its_line(self):
        import factory_config
        for extra, needle in (('\n[idle_compaction.vault]\nmin_tokens = 90000\n', "idle_compaction.vault.min_tokens = 90000"),
                              ('\n[idle_compaction.vault]\nenabled = "no"\n', "idle_compaction.vault.enabled"),
                              ('\n[idle_compaction.vault]\nwhen = 5\n', "idle_compaction.vault.when"),
                              ('\n[idle_compaction.robot]\nenabled = false\n', "idle_compaction.robot")):
            with self.subTest(extra=extra):
                self.write_toml(extra)
                with self.assertRaises(factory_config.ConfigError) as caught:
                    self.config()
                self.assertIn(needle, str(caught.exception))
        self.write_toml('\n[idle_compaction.vault]\nmin_tokens = 90000\n')
        with self.assertRaises(factory_config.ConfigError) as caught:
            self.config()
        self.assertIn("100000", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
