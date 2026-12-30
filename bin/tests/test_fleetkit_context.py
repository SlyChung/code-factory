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

TYPES = ("vault", "planner", "inspector", "trade", "millwright")     # v19.3 (K1): the planner's where the orchestrator's was


class Rendered(unittest.TestCase):
    def test_every_type_s_settings_carry_the_window_as_an_integer(self):
        for kind in TYPES:
            with self.subTest(type=kind):
                values = {k: "x" for k in ("stem", "type", "dir", "project", "root", "kit", "release", "config", "owner",
                                           "owner_mailbox", "vault", "roots", "correspondence", "rules_page",
                                           "may_do_page", "model", "hooks", "python", "orchestrator", "component",   # v20.6: python
                                           "test_command", "copies")}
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
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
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
        with open(os.path.join(T.HERE, "fixtures", "upgrades", "v2.15.4.toml")) as h:
            text = h.read()
        self.commit("v2.15.4", manifest=True, text=text)
        self.at_release("v2.1.0")
        self.do_the_changes()
        # v19.3 (K1): the kit implies a planner where it implied the orchestrator; v15.4's changes name v15's types,
        # the planner none of them, and a v15 factory had no planner: the walk is the other agents'
        agents = {s: a for s, a in self.agents().items() if a[0] != "planner"}
        for stem in agents:
            self.settings(stem, "400000")                       # what every factory has had since v10
        code, out = self.kit_cmd("v2.15.4", "--yes")
        self.assertEqual(code, 0, out)
        window = self.window()
        self.assertEqual(window["releases"], ["v2.15.4"])
        want = sorted(self.settings(s, "400000") for s in agents)
        self.assertEqual(sorted(p for p in window["paths"] if p.endswith("settings.json")), want)
        code, out = self.kit_cmd("verify")
        self.assertNotEqual(code, 0, out)                       # the millwright did nothing
        # v18.1 (K4): the failed verify leaves the window open; the fix goes in it, no second install
        for stem, (kind, _, context) in agents.items():
            self.settings(stem, context)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)


class TradeWindowManifest(Verify):
    """v16.7 (K1): upgrades/v16.7.toml gives each trade's settings the window factory.toml gives it today: 150,000 by
    default, or the trade's own context when it names one (then already in place, and out of the window). Agents are
    named by type only."""

    def manifest(self):
        with open(os.path.join(T.HERE, "fixtures", "upgrades", "v2.16.7.toml")) as h:
            return h.read()

    def test_the_manifest_names_trades_by_type_and_the_window_holds_only_those_not_in_place(self):
        text = self.manifest()
        self.assertIn('agents = "type:trade"', text)
        self.assertNotIn("type:vault", text)
        with open(self.toml) as h:
            toml = h.read()
        with open(self.toml, "w") as h:                    # readers names its own window: in place already
            h.write(toml.replace('[agents.readers]\ntype = "trade"\n', '[agents.readers]\ntype = "trade"\ncontext = 500000\n'))
        self.commit("v2.16.7", manifest=True, text=text)
        self.at_release("v2.1.0")
        self.do_the_changes()
        for stem in self.agents():
            self.settings(stem, 500000)                    # what every trade had before v16.7
        code, out = self.kit_cmd("v2.16.7", "--yes")
        self.assertEqual(code, 0, out)
        paths = [p for p in self.window()["paths"] if p.endswith("settings.json")]
        self.assertEqual(paths, [self.settings("builders", 500000)], "builders only: readers names 500000 itself")
        self.settings("builders", 150000)                  # the millwright's change
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)


class RecordFolded(Verify):
    """v16.7 (K1), the fault the owner hit on 11-09: v15.4's window rewrote each agent's autoCompactWindow from "400000"
    to 400000, but the settings record (<tools_dir>/fleet/settings/<stem>.json) still held the string, so a later
    change of factory.toml read as a hand edit and `factory apply settings` wrote nothing. Verify, closing a window, now
    folds every settings file the window wrote into its record."""

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def apply_settings(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "settings", "--yes"],
                           capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def test_a_window_edit_then_a_factory_toml_change_applies_as_one_diff(self):
        import fleetsettings
        with open(os.path.join(T.HERE, "fixtures", "upgrades", "v2.15.4.toml")) as h:
            text = h.read()
        self.commit("v2.15.4", manifest=True, text=text)
        self.at_release("v2.1.0")
        self.do_the_changes()
        config = self.config()
        for stem in config.agents:                        # what the kit wrote before v15.4: the window as a string
            data = fleetsettings.desired(config, stem)
            data["autoCompactWindow"] = str(data["autoCompactWindow"])
            data = json.loads(fleetsettings.text_of(data).replace(T.KIT, self.kit))   # the toy's kit, as its init wrote
            path = fleetsettings.settings_path(config, stem)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(fleetsettings.text_of(data))
            fleetsettings.write_record(config, stem, data)
        code, out = self.kit_cmd("v2.15.4", "--yes")
        self.assertEqual(code, 0, out)
        for stem in config.agents:                        # the millwright's fix, inside the window
            path = fleetsettings.settings_path(config, stem)
            with open(path) as h:
                data = json.load(h)
            data["autoCompactWindow"] = int(data["autoCompactWindow"])
            with open(path, "w") as h:
                h.write(fleetsettings.text_of(data))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('[agents.builders]\ntype = "trade"\n', '[agents.builders]\ntype = "trade"\ncontext = 300000\n'))
        code, out = self.apply_settings()
        self.assertEqual(code, 0, out)
        self.assertNotIn("edited since the kit wrote them", out)
        self.assertEqual(out.count("+  \"autoCompactWindow\": 300000"), 1, out)
        with open(fleetsettings.settings_path(self.config(), "builders")) as h:
            self.assertEqual(json.load(h)["autoCompactWindow"], 300000, "written")


if __name__ == "__main__":
    unittest.main()
