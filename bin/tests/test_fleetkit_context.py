#!/usr/bin/env python3
"""v15.4 (K3): the context window every agent is given applies. Claude Code takes autoCompactWindow only as an integer
from 100000 to 1000000 and ignores any other value without a word; the kit rendered it as the string "400000", so every
session ran on the model's own window. Now a settings template's string that is exactly {{context}} renders as an
integer, `factory verify` reads every agent's back and fails on one that is not, and v15.4's manifest has the
millwright fix the settings a factory already has.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_context.py'
"""
import json
import os
import shutil
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

sys.path.insert(0, T.BIN)
sys.path.insert(0, os.path.join(T.KIT, "hooks"))
import fleetagent  # noqa: E402

TYPES = ("vault", "orchestrator", "inspector", "trade", "millwright")


class Rendered(unittest.TestCase):
    def test_every_type_s_settings_carry_the_window_as_an_integer(self):
        for kind in TYPES:
            with self.subTest(type=kind):
                values = {k: "x" for k in ("stem", "type", "dir", "project", "root", "kit", "release", "config", "owner",
                                           "owner_mailbox", "vault", "roots", "correspondence", "rules_page",
                                           "may_do_page", "model", "hooks", "orchestrator", "component", "test_command")}
                values.update(context="400000", allow=[], deny=[])
                s = fleetagent.fill_json(fleetagent.template(kind, "settings.template.json"), values)
                self.assertIs(type(s["autoCompactWindow"]), int)
                self.assertEqual(s["autoCompactWindow"], 400000)

    def test_text_around_it_and_any_other_placeholder_render_as_today(self):
        got = fleetagent.fill_json('{"a": "{{context}} tokens", "b": "{{model}}", "c": ["{{context}}"]}',
                                   {"context": "500000", "model": "sonnet"})
        self.assertEqual(got, {"a": "500000 tokens", "b": "sonnet", "c": [500000]})


class Verify(T.Kit):
    def setUp(self):
        super().setUp()
        with open(self.toml) as h:                    # a millwright of its own directory, as a factory's is (the
            text = h.read()                           # toy's sits in the kit, which no window opens)
        with open(self.toml, "w") as h:
            h.write(text.replace('[agents.wright]\ntype = "millwright"\ndir = "kit"', '[agents.wright]\ntype = "millwright"\ndir = "wright"'))
        os.makedirs(self.P("wright"), exist_ok=True)

    def agents(self):
        import factory_config
        config = factory_config.load(self.toml)
        return {stem: (a["type"], config.at_root(a["dir"]), a["context"]) for stem, a in config.agents.items()}

    def settings(self, stem, window):
        path = os.path.join(self.agents()[stem][1], ".claude", "settings.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path) as h:
                data = json.load(h)
        except (OSError, ValueError):
            data = {}
        data["autoCompactWindow"] = window
        with open(path, "w") as h:
            json.dump(data, h, indent=2)
        return path

    def test_verify_fails_on_a_window_that_is_not_an_integer(self):
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("v1", "--yes")[0], 0)
        for stem, (_, _, context) in self.agents().items():
            self.settings(stem, context)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        path = self.settings("builders", "400000")
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL", out)
        self.assertIn("autoCompactWindow", out)
        self.assertIn(path, out)

    def test_the_walk_reads_v15_4_s_manifest_and_the_window_fixes_the_settings(self):
        with open(os.path.join(T.KIT, "upgrades", "v15.4.toml")) as h:
            text = h.read()
        self.commit("v15.4", manifest=True, text=text)
        self.at_release("v1")
        self.do_the_changes()
        for stem in self.agents():
            self.settings(stem, "400000")                       # what every factory has had since v10
        code, out = self.kit_cmd("v15.4", "--yes")
        self.assertEqual(code, 0, out)
        window = self.window()
        self.assertEqual(window["releases"], ["v15.4"])
        want = sorted(self.settings(s, "400000") for s in self.agents())
        self.assertEqual(sorted(p for p in window["paths"] if p.endswith("settings.json")), want)
        code, out = self.kit_cmd("verify")
        self.assertNotEqual(code, 0, out)                       # the millwright did nothing
        self.assertEqual(self.kit_cmd("v15.4", "--yes")[0], 0)
        for stem, (kind, _, context) in self.agents().items():
            self.settings(stem, context)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
