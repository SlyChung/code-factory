#!/usr/bin/env python3
"""v19 (K1): the catch-up the first factory will run, v18 to v19 through every v18 point release, as a test on real
files through the real readers (bin/tests/catchup.py builds the factory and the kit; a later whole version reuses it).

    python3 -m unittest discover -s bin/tests -p 'test_v19_catchup.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402


class Install(C.Factory):
    """Items 1 to 4 and 18: `factory apply kit v19` on the v18 factory, the window's work, `factory verify`."""

    def kit_path(self):
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks")) if p not in sys.path]

    def test_the_walk_the_window_the_settings_and_the_vault_s_letters(self):
        code, out = self.kit_cmd(self.TARGET, "--yes")
        self.assertEqual(code, 0, out)

        # (1) the walk: v18.1 ... v18.7, v19, each with its CHANGELOG line; v18.6 opens no window
        self.assertIn("from %s, %d releases, in order:" % (self.FROM, len(self.walk)), out)
        walked = [l.split()[0] for l in out.splitlines() if re.match(r"^    v\d", l)]
        self.assertEqual(walked, self.walk)
        titled = {l.split()[0]: l.split(None, 1)[1] for l in out.splitlines() if re.match(r"^    v\d", l)}
        for release in self.POINTS:
            self.assertNotEqual(titled[release].strip(), release, "%s has its CHANGELOG line" % release)
        lines = self.plan_lines(out)
        self.assertFalse([w for _, _, w, _ in lines if "v18.6" in w], "v18.6 has no manifest: nothing in its name")

        # (2) the merged window: each charter once; the files the kit gives whole, each type's, from every release
        charters = [(s, p) for s, p, _, _ in lines if p.endswith("CLAUDE.md")]
        self.assertEqual(sorted(charters), sorted(set(charters)), "each agent's charter once")
        self.assertEqual(sorted(s for s, _ in charters), sorted(C.TYPES), "every agent's charter")
        window = {(s, p) for s, p, _, done in lines if not done}
        for stem, rel in (("keeper", "vault/.claude/agents/scribe.md"), ("keeper", "vault/.claude/agents/mail-clerk.md"),
                          ("keeper", "vault/.claude/skills/gap-hunt/SKILL.md")):
            self.assertIn((stem, rel), window, "the vault's workers (v18.3) and its skill (v18.4): %s" % rel)
        for stem in C.TRADES:
            self.assertIn((stem, "%s/.claude/agents/implementation.md" % stem), window, "v18.4's subagent: " + stem)
        self.assertFalse([p for s, p in window if p.endswith("settings.json")], "no settings in the window: (3)")

        # (3) the install wrote every agent's settings itself, as `factory apply settings` would, record and all
        self.kit_path()
        import fleetsettings
        config = self.config()
        for stem in C.TYPES:
            st = fleetsettings.status(config, stem)
            self.assertEqual(st["state"], "in line", "%s: %s" % (stem, st["diff"][:6]))
            self.assertIn("settings %s: written" % stem, out)
        # ... and nothing a release wrote into a settings file is lost to a later release's change of it
        vault = self.settings_of("keeper")
        allow = vault.get("permissions", {}).get("allow", [])
        for worker in ("Agent(scribe)", "Agent(mail-clerk)"):
            self.assertIn(worker, allow, "v18.3's allow line")
        asked = self.settings_hooks()
        self.assertTrue(asked, "the walk asks for settings hooks")
        for stem, kind in C.TYPES.items():
            hooks = self.settings_of(stem).get("hooks", {})
            events = {e for e, entries in hooks.items()
                      if any("permission_record/record.py" in x.get("command", "") for en in entries for x in en["hooks"])}
            self.assertLessEqual(asked[kind], events, "%s: every permission hook the walk asks for, each event" % stem)
            self.assertTrue(any("compact_record" in x.get("command", "") for en in hooks.get("PostCompact", [])
                                for x in en["hooks"]), "%s: v17's PostCompact hook kept" % stem)

        # (4) the vault: one `a vault update` letter per release in the walk, in order, none a notice
        import mailclosed
        box = self.P("correspondence/keeper")
        upgrades = sorted(n for n in os.listdir(box) if "-factory-upgrade-" in n)
        self.assertEqual([re.sub(r"^\d\d-", "", n.split("-factory-upgrade-", 1)[1]) for n in upgrades],
                         ["%s.md" % r.replace(".", "-") for r in self.walk], "one per release, in walk order by name")
        for name, release in zip(upgrades, self.walk):
            with open(os.path.join(box, name)) as h:
                text = h.read()
            self.assertRegex(text, r"(?m)^\*\*Asking for:\*\* a vault update")
            self.assertRegex(text, r"factory: %s \|" % re.escape(release))
            self.assertFalse(mailclosed.is_notice(os.path.join(box, name)), name)

        # (18) the window's work, then verify passes and writes one line: v19, from v18, the walk
        self.do_the_window(out)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in out.splitlines() if "FAIL" in l or "WARN" in l)[-3000:])
        got = self.records()
        self.assertEqual([l["release"] for l in got], self.BEFORE + [self.FROM, self.TARGET])
        self.assertEqual((got[-1]["from"], got[-1]["releases"]), (self.FROM, self.walk))
        self.kit_cmd("verify")
        self.assertEqual(len(self.records()), len(got), "a second verify writes no second line")

        # (1, last, K3) v19's own line, from its CHANGELOG entry
        self.assertTrue(titled[self.TARGET].startswith("The release the first factory installs, carrying v18.1"),
                        titled[self.TARGET])

    def settings_hooks(self):
        """{type: the events whose permission-record hook a manifest in the walk asks for}."""
        import tomllib
        out = {kind: set() for kind in set(C.TYPES.values())}
        for release in self.walk:
            path = os.path.join(self.kit, "upgrades", release + ".toml")
            if os.path.isfile(path):
                with open(path, "rb") as h:
                    for c in tomllib.load(h).get("change", []):
                        if c["check"] == "settings_hook" and "permission_record" in c["expect"]:
                            out[c["agents"].split(":", 1)[1]].add(c["event"])
        return out

    def config(self):
        self.kit_path()
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        return factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
