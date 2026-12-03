#!/usr/bin/env python3
"""v16 (K2): the catch-up a factory on v15 runs, as a test. A toy factory on v15, made before v14 (no settings record), every
agent's settings carrying "autoCompactWindow": "400000" as the kit rendered it since v10; a kit with v15, v15.1 to
v15.4 (v15.4's own manifest) and v16; the checkout moved to v16 by hand (the v16 entry's step 2); then
`factory apply kit v16`, the millwright's edits, `factory verify`, `factory status` and `factory apply settings`.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_catchup_v16.py'
"""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

sys.path.insert(0, os.path.join(T.KIT, "hooks"))

WALK = ["v15.1", "v15.2", "v15.3", "v15.4", "v16"]


class CatchUpV16(T.Kit):
    def setUp(self):
        super().setUp()
        with open(self.toml) as h:
            text = h.read()
        text = text.replace('[agents.wright]\ntype = "millwright"\ndir = "kit"', '[agents.wright]\ntype = "millwright"\ndir = "wright"')
        text = text.replace('[agents.keeper]\ntype = "vault"\ndir = "vault"\n', '[agents.keeper]\ntype = "vault"\ndir = "vault"\ncontext = 500000\n')
        with open(self.toml, "w") as h:
            h.write(text)
        os.makedirs(self.P("wright"), exist_ok=True)
        with open(os.path.join(T.KIT, "upgrades", "v15.4.toml")) as h:
            v15_4 = h.read()
        for release in ["v15"] + WALK:
            if release == "v15.4":
                self.commit(release, manifest=True, text=v15_4)
            else:
                self.commit(release)
        self.at_release("v15")
        self.git("checkout", "-q", "--detach", "v16")              # step 2 of the v16 entry
        for stem, a in self.agents().items():
            if a[0] != "planner":           # v19.3 (K1): the kit implies a planner a v15 factory never had
                self.settings(stem, "400000")                     # as every factory's are since v10

    def agents(self):
        import factory_config
        config = factory_config.load(self.toml)
        return {stem: (a["type"], config.at_root(a["dir"]), a["context"]) for stem, a in config.agents.items()}

    def settings(self, stem, window):
        path = os.path.join(self.agents()[stem][1], ".claude", "settings.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            json.dump({"model": "sonnet", "autoCompactWindow": window}, h, indent=2)
        return path

    def factory(self, *args, stdin=""):
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory")] + list(args), capture_output=True, text=True,
                           env=env, input=stdin, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def records(self):
        try:
            with open(self.P("_tools/fleet/installs.jsonl")) as h:
                return [json.loads(l) for l in h if l.strip()]
        except FileNotFoundError:
            return []

    def test_the_catch_up_from_v15_to_v16(self):
        # v19.3 (K1): the core agent the kit implies is the planner where it was the orchestrator; v15.4's five changes
        # name the types of v15, and the planner is none of them, so the catch-up is the other four types' (a v15
        # factory had no planner: it gets no settings here)
        everyone = self.agents()
        self.assertEqual({t for t, _, _ in everyone.values()}, {"vault", "planner", "inspector", "trade", "millwright"})
        agents = {stem: a for stem, a in everyone.items() if a[0] != "planner"}
        self.assertFalse(os.path.exists(self.P("_tools/fleet/settings")), "made before v14: no settings record")
        self.do_the_changes()                                       # v1's changes, long since in place
        for stem in agents:
            self.settings(stem, "400000")

        # apply: the walk, one letter per release, the window holding v15.4's changes only
        code, out = self.kit_cmd("v16", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("own installer", out, "the checkout already sits at v16: its own code runs")
        window = self.window()
        self.assertEqual(window["releases"], WALK)
        self.assertEqual(window["paths"], sorted(os.path.join(d, ".claude", "settings.json") for _, d, _ in agents.values()))
        listed = [l for l in out.splitlines() if "compaction window, as a number Claude Code takes" in l]
        self.assertEqual(len(listed), len(agents), "one change per agent, from v15.4's five, one per type")
        letters = sorted(os.listdir(self.P("correspondence/keeper")))
        self.assertEqual([n.split("-factory-upgrade-", 1)[1] for n in letters], [r.replace(".", "-") + ".md" for r in WALK],
                         "a vault update per release, in order")
        with open(self.P("_tools/fleet/applied.json")) as h:
            applied = json.load(h)
        self.assertEqual((applied["releases"], applied["pending"], applied["from"]), (WALK, True, "v15"))

        # verify while the windows are strings: it fails, naming each, and reads what each should be, an integer
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        for stem, (_, _, context) in agents.items():
            self.assertIn('autoCompactWindow is "400000", not %d' % context, out)
        self.assertEqual([l["release"] for l in self.records()], ["v15"], "only the backfilled release it started from")

        # the millwright's edits, all but one: verify fails, and (v18.1, K4) the window stays open for the last one
        stems = sorted(agents)
        for stem in stems[1:]:
            self.settings(stem, agents[stem][2])
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn(stems[0], out)
        self.settings(stems[0], agents[stems[0]][2])
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        got = self.records()
        self.assertEqual([(l["release"], bool(l.get("backfilled"))) for l in got], [("v15", True), ("v16", False)])
        self.assertEqual((got[-1]["from"], got[-1]["releases"]), ("v15", WALK))

        # made before v14: the passing verify ran inside the window (v18.1, K4: the failed one left it open), so it
        # folded the window's settings writes into the records (v16.7); apply settings then writes the rest
        self.assertNotIn("no record", out)
        code, out = self.factory("status")
        self.assertIn("installed v16 on", out)
        before = {stem: open(os.path.join(d, ".claude", "settings.json")).read() for stem, (_, d, _) in agents.items()}
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("--yes is not an answer here", out)
        after = {stem: open(os.path.join(d, ".claude", "settings.json")).read() for stem, (_, d, _) in agents.items()}
        self.assertNotEqual(after, before, "recorded as the kit's: --yes writes the rest of what factory.toml gives")
        self.assertIn("written", out)


if __name__ == "__main__":
    unittest.main()
