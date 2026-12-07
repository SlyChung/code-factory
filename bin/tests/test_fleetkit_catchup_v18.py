#!/usr/bin/env python3
"""v18 (K1): the catch-up the first factory runs, as a test, shaped as it stands before it installs v18.

A toy factory on v17: a vault, an orchestrator, an inspector, a millwright and six trades at `context = 150000` (three
with a `kind`); no `context` for the vault, the orchestrator or the inspector; no [watch], [fresh] or [fence] table; no
monitor.public_host. Every agent's settings and record as `factory apply settings` left them at v17 (dated 11-09), an
installs record holding v16 and v17, the agents' pages with no kit block yet, and the kit checkout left at v17. The kit
has v17, v17.1 to v17.11 (each with its own manifest where it has one: all but v17.2 and v17.11) and v18. Then
`factory apply kit v18`, the window's work, `factory verify`, `factory status`. Every name and value is invented.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_catchup_v18.py'
"""
import json
import re
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

POINTS = ["v17.%d" % n for n in range(1, 12)]
WALK = POINTS + ["v18"]
NO_MANIFEST = ("v17.2", "v17.11")
TRADES = ["builders", "readers", "carvers", "weavers", "smiths", "tanners"]
KINDS = {"carvers": "memory", "weavers": "memory", "tanners": "daemon"}
CORE = {"keeper": "vault", "conductor": "orchestrator", "assessor": "inspector", "wright": "millwright"}
TYPES = dict(CORE, **{t: "trade" for t in TRADES})
# v19.3 (K1): the kit reads an orchestrator's table as retired (factory_config.RETIRED_TYPES): it writes nothing for it,
# so the window, the settings and the pages are the other agents'
LIVE = {s: k for s, k in TYPES.items() if k != "orchestrator"}

# what `factory apply settings` wrote at v17, before v17.6's subagents, v17.8's windows and hooks, v17.9's PostCompact
V17_SETTINGS = {"permissions": {"deny": ["WebFetch"]}, "hooks": {"Stop": [{"hooks": [{"type": "command",
                                                                                       "command": "true"}]}]}}


class CatchUpV18(T.Kit):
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
            if stem in KINDS:
                text += 'kind = "%s"\n' % KINDS[stem]
        text += '\n[agents.conductor]\ntype = "orchestrator"\ndir = "conductor"\n'
        text += '\n[agents.assessor]\ntype = "inspector"\ndir = "assessor"\n'
        with open(self.toml, "w") as h:
            h.write(text)
        for d in ("wright", "conductor", "assessor") + tuple(TRADES):
            os.makedirs(self.P(d), exist_ok=True)
        for part in ("method", "mail"):                  # the pages a skill or a page block renders from
            shutil.copytree(os.path.join(T.KIT, part), os.path.join(self.kit, part),
                            ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copyfile(os.path.join(T.KIT, "CHANGELOG.md"), os.path.join(self.kit, "CHANGELOG.md"))   # each line
        # v19.3 (K5): the toy kit's v18 is v18's agents' files, kept beside the tests (fixtures/v18/, as catchup.py
        # uses them): the vault's second-reader, which left the kit for the planner, and the settings templates that
        # allowed it, which v17.6's and v17.7's manifests expect
        shutil.copytree(os.path.join(HERE, "fixtures", "v18", "agents"), os.path.join(self.kit, "agents"),
                        dirs_exist_ok=True)
        for release in ["v16", "v17"] + POINTS + ["v18"]:
            path = os.path.join(T.KIT, "upgrades", release + ".toml")
            if release in POINTS and release not in NO_MANIFEST:
                with open(path) as h:
                    self.commit(release, manifest=True, text=h.read())
            else:
                self.commit(release)
        self.at_release("v17")
        self.git("checkout", "-q", "--detach", "v17")              # where the first factory's checkout stands
        self.v17_files()
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/installs.jsonl"), "w") as h:
            for line in ({"at": "2026-11-07T09:00:00-05:00", "day": "2026-11-07", "from": "v15", "release": "v16",
                          "releases": ["v15.1", "v15.2", "v15.3", "v15.4", "v16"], "commit": "0" * 12,
                          "downgrade": False},
                         {"at": "2026-11-15T09:00:00-05:00", "day": "2026-11-15", "from": "v16", "release": "v17",
                          "releases": ["v16.%d" % n for n in range(1, 9)] + ["v17"], "commit": "1" * 12,
                          "downgrade": False}):
                h.write(json.dumps(line) + "\n")

    def v17_files(self):
        """Each agent as v17 left it: its one import, settings without what v17.6 to v17.9 add (a trade at 150000), and
        a page with the project's own table but no kit block."""
        for stem, kind in TYPES.items():
            d = self.P("vault" if stem == "keeper" else stem)
            os.makedirs(os.path.join(d, ".claude"), exist_ok=True)
            with open(os.path.join(d, "CLAUDE.md"), "w") as h:
                h.write("@%s/%s.md\n" % (self.P("vault/_roots"), stem))
            data = json.loads(json.dumps(V17_SETTINGS))
            if kind == "trade":
                data["autoCompactWindow"] = 150000
            with open(os.path.join(d, ".claude", "settings.json"), "w") as h:
                json.dump(data, h, indent=2)
            with open(self.P("vault/_roots/%s.md" % stem), "w") as h:
                h.write("# %s\n\n## This factory\n\n| | |\n| --- | --- |\n| **Kit** | `kit`, release v17 |\n\n"
                        "## What you own\n\nThe %s's own work.\n" % (stem, kind))
        # each agent's settings record, as v17's `factory apply settings` wrote it with the file: no hand edit since
        code = ("import json, sys; sys.path[:0] = [%r, %r]\n"
                "import factory_config, fleetsettings\n"
                "config = factory_config.load(%r)\n"
                "for stem in [s for s in config.agents if s in %r]:\n"
                "    fleetsettings.write_record(config, stem, json.load(open(fleetsettings.settings_path(config, stem))))\n"
                % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml, sorted(TYPES)))
        # v19.3 (K1): the kit's factory_config adds the planner as a core agent a v17 factory never had; it has no
        # settings at v17, so no record is written for it
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                           env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)

    def factory(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory")] + list(args), capture_output=True, text=True,
                           env=env, timeout=180)
        return r.returncode, r.stdout + r.stderr

    def records(self):
        with open(self.P("_tools/fleet/installs.jsonl")) as h:
            return [json.loads(l) for l in h if l.strip()]

    def plan_lines(self, out):
        """The window's and the already-in-place lines: [(stem, path relative to the root, what)]."""
        found = []
        for line in out.splitlines():
            parts = line.split()
            if line.startswith("    ") and len(parts) >= 3 and parts[1].startswith(self.root) and parts[0] in TYPES:
                found.append((parts[0], os.path.relpath(parts[1], self.root), line.split("  (", 1)[-1] if "  (" in line
                              else line.split("already as asked", 1)[-1]))
        return found

    def test_the_walk_the_window_the_vault_s_letters_and_the_pages(self):
        code, out = self.kit_cmd("v18", "--yes")
        self.assertEqual(code, 0, out)

        # (1) the walk: v17.1 ... v17.11, v18, each with its CHANGELOG line
        self.assertIn("from v17, 12 releases, in order:", out)
        walked = [l.split()[0] for l in out.splitlines() if l.startswith("    v1")]
        self.assertEqual(walked, WALK)
        self.assertRegex(out, r"(?m)^    v17\.9\s+The dashboard counts compactions")

        # (2) the merged window: each charter once, the later release's; a settings file keeps every release's change
        lines = self.plan_lines(out)
        charters = [(s, p) for s, p, _ in lines if p.endswith("CLAUDE.md")]
        self.assertEqual(sorted(charters), sorted(set(charters)), "each agent's charter once")
        self.assertEqual(sorted(s for s, _ in charters), sorted(LIVE), "every agent's charter, once")
        said = {(s, p): w for s, p, w in lines}
        self.assertIn("steps that must run in order", said[("assessor", "assessor/CLAUDE.md")], "the later release's")
        # v19.3 (K1): the retired orchestrator's v17.8 charter line is gone with it: nothing in the window is its
        self.assertEqual([p for s, p, _ in lines if s == "conductor"], [], "the retired orchestrator: nothing")
        settings = lambda stem: [w for s, p, w in lines if s == stem and p.endswith(".claude/settings.json")]
        vault = " | ".join(settings("keeper"))
        for item in ("deny a fork", "default subagent model is sonnet", "allow its second reader", "PreCompact",
                     "PostCompact"):
            self.assertIn(item, vault, "the vault's settings: " + item + " not in the window")
        for stem in ("assessor",):     # v19.3 (K1): the orchestrator's window and hooks retired with it
            got = " | ".join(settings(stem))
            self.assertIn("compaction window, 200000", got, stem)
            self.assertIn("PreCompact", got, stem)
            self.assertIn("PostCompact", got, stem)
        for stem in TRADES:
            got = " | ".join(settings(stem))
            for item in ("PreCompact", "PostCompact", "scout"):
                self.assertIn(item, got, stem + ": " + item)
            self.assertNotIn("window", got, "no release in the walk changes a trade's window: it stays at 150,000")
        self.assertIn("PostCompact", " | ".join(settings("wright")))
        self.assertNotIn("PreCompact", " | ".join(settings("wright")), "the millwright has none, by v17.8's design")
        for stem, path in (("keeper", "vault/.claude/agents/reader.md"), ("keeper", "vault/.claude/agents/second-reader.md"),
                           ("keeper", "vault/.claude/skills/gap-hunt/SKILL.md"), ("assessor", "assessor/.claude/agents/scout.md"),
                           ("builders", "builders/.claude/agents/scout.md"), ("builders", "builders/.claude/agents/test-maker.md"),
                           ("builders", "builders/.claude/skills/tests-stage/SKILL.md")):
            self.assertIn((stem, path), said, "the subagents and the two skills: %s" % path)

        # (3) the vault: one `a vault update` letter per release in the walk, in order, each with its factory: line,
        # none a notice
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks")) if p not in sys.path]
        import mailclosed
        box = self.P("correspondence/keeper")
        upgrades = sorted(n for n in os.listdir(box) if "-factory-upgrade-" in n)
        # read in name order: each name carries its place, since v17.10's plain name sorts before v17.2's
        self.assertEqual([n.split("-factory-upgrade-", 1)[1] for n in upgrades],
                         ["%02d-%s.md" % (i + 1, r.replace(".", "-")) for i, r in enumerate(WALK)])
        for name, release in zip(upgrades, WALK):
            with open(os.path.join(box, name)) as h:
                text = h.read()
            self.assertRegex(text, r"(?m)^\*\*Asking for:\*\* a vault update")
            self.assertRegex(text, r"factory: %s \|" % release.replace(".", r"\."))
            self.assertFalse(mailclosed.is_notice(os.path.join(box, name)), name)

        # (4) the pages: every agent's gains the kit's block, the millwright's is the kit's whole; the vault asked once
        import overlay_block as ob
        for stem in LIVE:             # v19.3 (K1): the kit writes no page for the retired orchestrator
            with open(self.P("vault/_roots/%s.md" % stem)) as h:
                text = h.read()
            self.assertIsNotNone(ob.block_of(text), stem)
            self.assertIn("release v18.", ob.block_of(text), stem)
        with open(self.P("vault/_roots/wright.md")) as h:
            page = h.read()
        self.assertNotIn("The millwright's own work.", page, "the millwright's page is the kit's whole")
        # (9) its page names `issues` as its mail, and no mailbox of its own
        mail = [l for l in page.splitlines() if l.startswith("| **Mail** |")]
        self.assertEqual(len(mail), 1, page)
        self.assertIn("correspondence/issues/", mail[0])
        self.assertNotIn("correspondence/wright/", page)
        asks = [n for n in os.listdir(box) if "pages-re-rendered" in n]
        self.assertEqual(len(asks), 1, "the vault is asked once to commit them")

        # (1, last, K3) v18's own line, from its CHANGELOG entry (K3)
        self.assertTrue(re.search(r"(?m)^    v18\s+The release the first factory installs, carrying v17\.1 to v17\.11$", out), "v18's line")


    # -------------------------------------------------------------- the queue, the window's work, verify
    def queue_two(self):
        """builders' two waiting requests, settled: the second names the first in refiles: (v17.9), neither after:."""
        import test_fleetruns as R
        os.makedirs(self.P("correspondence/runs"), exist_ok=True)
        names = []
        for slug, extra in (("first", ""), ("second", "refiles: %s\n")):
            name = "2026-11-20-builders-clock-t2-%s-%s" % (R.WO, slug)
            text = R.request(cwd=self.P("builders"), user=R.getpass.getuser(),
                             extra=extra % names[0] if extra else "", sender="builders")
            path = self.P("correspondence/runs/%s.md" % name)
            with open(path, "w") as h:
                h.write(text)
            os.utime(path, (1000000000, 1000000000))
            names.append(name)
        return names

    def do_the_window(self):
        """What the millwright does in the window: `factory apply settings` (every settings change), and the kit's
        subagents and skills copied in, as the window's lines name them."""
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "settings", "--yes"],
                           capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = {"vault": [("agents/vault/reader.md", ".claude/agents/reader.md"),
                           ("agents/vault/second-reader.md", ".claude/agents/second-reader.md"),
                           ("agents/vault/skills/gap-hunt/SKILL.md", ".claude/skills/gap-hunt/SKILL.md")],
                 "trade": [("agents/trade/scout.md", ".claude/agents/scout.md"),
                           ("agents/trade/test-maker.md", ".claude/agents/test-maker.md"),
                           ("agents/trade/skills/tests-stage/SKILL.md", ".claude/skills/tests-stage/SKILL.md")],
                 "inspector": [("agents/trade/scout.md", ".claude/agents/scout.md")]}
        for stem, kind in TYPES.items():
            for src, dest in files.get(kind, []):
                d = os.path.join(self.P("vault" if stem == "keeper" else stem), dest)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copyfile(os.path.join(self.kit, src), d)

    def test_the_window_s_work_verify_and_the_run_queue(self):
        first, second = self.queue_two()
        code, out = self.kit_cmd("v18", "--yes")
        self.assertEqual(code, 0, out)

        # (11) the plan says the waiting request with refiles: will replace its sender's waiting one
        self.assertIn("run queue: %s replaces %s on the watcher's first runs pass (its refiles:)" % (second, first),
                      out[:out.index("letter to keeper")])
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")), "(11) withdrawn/ after the install")

        # (5) the window's work, then verify passes and writes one line: v18, from v17, the walk
        self.do_the_window()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in out.splitlines() if "FAIL" in l or "WARN" in l)[-3000:])
        got = self.records()
        self.assertEqual([l["release"] for l in got], ["v16", "v17", "v18"])
        self.assertEqual((got[-1]["from"], got[-1]["releases"]), ("v17", WALK))
        code, out = self.kit_cmd("verify")
        self.assertEqual(len(self.records()), 3, "a second verify writes no second line")

        # (11) every agent type's settings carry the compaction-counting hook; (2) the windows as v17.8 set them
        for stem, kind in LIVE.items():   # v19.3 (K1): the retired orchestrator's settings are not the kit's to write
            with open(os.path.join(self.P("vault" if stem == "keeper" else stem), ".claude", "settings.json")) as h:
                data = json.load(h)
            commands = [x["command"] for e in data["hooks"].get("PostCompact", []) for x in e["hooks"]]
            self.assertTrue(any("compact_record/record.py" in c for c in commands), stem)
            want = {"trade": 150000, "inspector": 200000}.get(kind)
            if want:
                self.assertEqual(data["autoCompactWindow"], want, stem)

        # (11) the first runs pass replaces the first request; (12) no waiting request carries after:, none is held
        config = self.config()
        import fleetwatch
        import fleetruns
        fleetwatch.runs_pass(config, 2000000000)
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/withdrawn/%s.md" % first)))
        waiting = [e for e in fleetruns.entries(config)]
        self.assertEqual([e["id"] for e in waiting], [second])
        self.assertEqual([(e.get("after"), e.get("held")) for e in waiting], [([], None)], "no after:, nothing held")

        # factory status reads the install
        code, out = self.factory("status")
        self.assertIn("installed v18 on", out)

    def config(self):
        sys.path[:0] = [p for p in (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks")) if p not in sys.path]
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        return factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
