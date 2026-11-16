#!/usr/bin/env python3
"""v17 (K1): the catch-up a factory on v16 runs, as a test, shaped as the first factory stands before it installs v17.

A toy factory on v16: six trades at `context = 150000` in factory.toml, each trade's settings and its settings record as
`factory apply settings` left them after that change (the window an integer, 150000), an installs record holding v15
(backfilled) and v16, and the kit checkout left at v16 (v16's installer hands over by itself). The kit has v16, v16.1 to
v16.8 (v16.7 with its own manifest, the only one of the eight) and v17. Then `factory apply kit v17`, `factory status`.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_catchup_v17.py'
"""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

POINTS = ["v16.%d" % n for n in range(1, 9)]
WALK = POINTS + ["v17"]
TRADES = ["builders", "readers", "carvers", "weavers", "smiths", "tanners"]


class CatchUpV17(T.Kit):
    def setUp(self):
        super().setUp()
        with open(self.toml) as h:
            text = h.read()
        text = text.replace('[agents.wright]\ntype = "millwright"\ndir = "kit"', '[agents.wright]\ntype = "millwright"\ndir = "wright"')
        for stem in ("builders", "readers"):
            text = text.replace('[agents.%s]\ntype = "trade"\ndir = "%s"\n' % (stem, stem),
                                '[agents.%s]\ntype = "trade"\ndir = "%s"\ncontext = 150000\n' % (stem, stem))
        for stem in TRADES[2:]:
            text += '\n[agents.%s]\ntype = "trade"\ndir = "%s"\ncontext = 150000\n' % (stem, stem)
        with open(self.toml, "w") as h:
            h.write(text)
        for d in ["wright"] + TRADES:
            os.makedirs(self.P(d), exist_ok=True)
        with open(os.path.join(T.KIT, "upgrades", "v16.7.toml")) as h:
            v16_7 = h.read()
        for release in ["v15", "v16"] + POINTS + ["v17"]:
            if release == "v16.7":
                self.commit(release, manifest=True, text=v16_7)
            else:
                self.commit(release)
        self.at_release("v16")
        self.git("checkout", "-q", "--detach", "v16")              # where the first factory's checkout stands
        self.do_the_changes()                                       # v1's changes, long since in place
        self.settle_settings()
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/installs.jsonl"), "w") as h:
            for line in ({"at": "2026-11-01T09:00:00-05:00", "day": "2026-11-01", "from": None, "release": "v15",
                          "releases": ["v15"], "commit": None, "downgrade": False, "backfilled": True, "dated": "note"},
                         {"at": "2026-11-07T09:00:00-05:00", "day": "2026-11-07", "from": "v15", "release": "v16",
                          "releases": ["v15.1", "v15.2", "v15.3", "v15.4", "v16"], "commit": "0" * 12,
                          "downgrade": False}):
                h.write(json.dumps(line) + "\n")

    def config(self):
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks")) if p not in sys.path]
        import factory_config
        return factory_config.load(self.toml)

    def settle_settings(self):
        """Every agent's settings and record as `factory apply settings` leaves them: what factory.toml gives today."""
        env = dict(os.environ, FACTORY_TOML=self.toml)
        code = ("import sys; sys.path[:0] = [%r, %r]\n"
                "import factory_config, fleetsettings\n"
                "config = factory_config.load(%r)\n"
                "for stem in config.agents:\n"
                "    data = fleetsettings.desired(config, stem)\n"
                "    path = fleetsettings.settings_path(config, stem)\n"
                "    import os; os.makedirs(os.path.dirname(path), exist_ok=True)\n"
                "    open(path, 'w').write(fleetsettings.text_of(data))\n"
                "    fleetsettings.write_record(config, stem, data)\n"
                % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def factory(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory")] + list(args), capture_output=True, text=True,
                           env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def records(self):
        with open(self.P("_tools/fleet/installs.jsonl")) as h:
            return [json.loads(l) for l in h if l.strip()]

    def test_the_catch_up_from_v16_to_v17(self):
        for stem in TRADES:
            with open(self.P(stem + "/.claude/settings.json")) as h:
                self.assertEqual(json.load(h)["autoCompactWindow"], 150000, "an integer, as v15.4 made it")

        code, out = self.kit_cmd("v17", "--yes")
        self.assertEqual(code, 0, out)

        # v16's installer hands over to v17's, before any manifest is judged, and the plan says so
        self.assertIn("handing over to v17's own installer", out)
        self.assertIn("installer: v17's own, handed over", out)
        self.assertLess(out.index("handing over"), out.index("kit v17 ("), "the hand-over comes before the plan")

        # the walk: v16.1 ... v16.8, v17
        self.assertIn("from v16, 9 releases, in order:", out)
        walked = [l.split()[0] for l in out.splitlines() if l.startswith("    v1")]
        self.assertEqual(walked, WALK)

        # v16.7's trade windows are already in place: said per trade, and no window for the millwright
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")), "no window with nothing to do")
        for stem in TRADES:
            self.assertRegex(out, r"(?m)^    %s\s+\S+/\.claude/settings\.json  already as asked \(each trade's compaction "
                                  r"window" % stem)
        self.assertIn("no window, no millwright", out)

        # the vault: one letter per release in the walk, in order
        letters = sorted(os.listdir(self.P("correspondence/keeper")))
        self.assertEqual([n.split("-factory-upgrade-", 1)[1] for n in letters], [r.replace(".", "-") + ".md" for r in WALK])

        # verify (run by apply, with no window) passed and wrote one line: v17, from v16, the walk
        got = self.records()
        self.assertEqual([l["release"] for l in got], ["v15", "v16", "v17"])
        self.assertEqual((got[-1]["from"], got[-1]["releases"]), ("v16", WALK))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.records()), 3, "a second verify writes no second line")

        # factory status reads it
        code, out = self.factory("status")
        self.assertIn("installed v17 on", out)


if __name__ == "__main__":
    unittest.main()
