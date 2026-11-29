#!/usr/bin/env python3
"""v19 (K1): the catch-up the first factory will run, v18 to v19 through every v18 point release, as a test on real
files through the real readers (bin/tests/catchup.py builds the factory and the kit; a later whole version reuses it).

    python3 -m unittest discover -s bin/tests -p 'test_v19_catchup.py'
"""
import json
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
        C.real_kit_path()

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
        states = json.loads(self.run_kit(          # the toy kit's own code: its {{hooks}} is the toy kit's
            "import fleetsettings\nprint(json.dumps({s: fleetsettings.status(config, s)['state'] for s in config.agents}))"))
        for stem in C.TYPES:
            self.assertEqual(states[stem], "in line", stem)
            self.assertIn("settings %s: written" % stem, out)
        self.kit_path()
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


class AfterInstall(C.Running):
    """Items 5 to 13: the work in flight after `factory apply kit v19`, the window's work and `factory verify`, read and
    moved by the kit's own passes, on the files the factory had."""

    def setUp(self):
        super().setUp()
        code, self.out = self.kit_cmd(self.TARGET, "--yes")
        self.assertEqual(code, 0, self.out)
        self.do_the_window(self.out)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in out.splitlines() if "FAIL" in l)[-2000:])
        C.real_kit_path()
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        self.config = factory_config.load(self.toml)
        self.now = __import__("time").time()
        self.pokes = []

    def floor_pass(self, now):
        import floor
        return floor.floor_pass(self.config, now, poke=lambda stem, line: self.pokes.append((stem, line)))

    def stages(self):
        import floor
        return {n: o["stage"] for n, o in floor.orders(self.config).items()}

    def sent_by_the_kit(self):
        out = []
        for d, _, files in os.walk(self.P("correspondence")):
            for n in files:
                if "-factory-" in n and not d.endswith(os.path.join("correspondence", "keeper")):
                    out.append(os.path.relpath(os.path.join(d, n), self.P("correspondence")))
        return out

    # ------------------------------------------------------------ (5) placed, never replayed
    def test_5_the_install_places_the_work_in_flight_and_replays_nothing(self):
        wo = lambda n: "wo-%d" % n          # noqa: E731
        want = {wo(560): "tests out", wo(561): "tests out", wo(562): "code out", wo(563): "tests with the inspector",
                wo(564): "unplaced", wo(565): "tests out", wo(566): "tests out"}
        self.assertEqual(self.stages(), want, "an order's number in capitals and in small letters is one order")
        placed = [l for l in self.out.splitlines() if "work orders in flight:" in l]
        self.assertEqual(len(placed), 1, self.out)
        self.assertEqual([l for l in self.out.splitlines() if "the orchestrator places" in l],
                         ["  %s the orchestrator places (factory order place), once: 2026-11-27-smiths-clock-t23-%s-done.md "
                          "has no Order, Stage and Commit lines the kit can read" % (wo(564), wo(564))])
        resume = [l for l in self.out.splitlines() if "tasks claimed with no work order" in l]
        self.assertEqual(len(resume), 1, self.out)
        self.assertIn("claimed with no work order: clock-t7, clock-t26 (", resume[0],
                      "a task whose order the install placed is not one to ground")
        self.assertEqual(self.sent_by_the_kit(), [], "nothing sent about what was placed")
        before = self.stages()
        got = self.floor_pass(self.now + 60)
        self.assertEqual(self.stages(), before, "a report or verdict from before the install moves no stage: %s" % got)
        self.assertEqual([(s, l) for s, l in self.pokes if " is free: take it up" not in l], [],
                         "no trade poked about a report or a verdict (the free order's line is item 9's)")
        self.assertEqual(self.sent_by_the_kit(), [], "no inspection asked for")
        self.assertIn("2026-11-26-assessor-clock-t21-tests-accepted.md", self.box("conductor"), "left where it was")

    # ------------------------------------------------------------ (6) the orchestrator, once
    def test_6_the_orchestrator_is_started_once_for_its_fifty_letters(self):
        import floor
        starts = []
        waiting = len(self.box("conductor"))
        self.assertEqual(waiting, 50)
        args = dict(start=lambda s, p: starts.append((s, p)), stop=lambda s: self.fail("stopped"), gate_shut=lambda: False,
                    alarm=lambda *a: self.fail("an alarm"), poke=lambda s, l: self.pokes.append((s, l)))
        floor.orchestrator_pass(self.config, self.now, running=lambda s: False, lanes={}, **args)
        self.assertEqual(len(starts), 1)
        self.assertIn("(%d waiting in your mailbox)" % waiting, starts[0][1])
        for k in range(1, 4):              # up and working: never started again, never handed a task while busy
            floor.orchestrator_pass(self.config, self.now + k * 60, running=lambda s: True,
                                    lanes={"conductor": {"last_call": self.now + k * 60 - 5}}, **args)
        self.assertEqual(len(starts), 1, "once, not once per letter")
        self.floor_pass(self.now + 300)
        self.assertEqual(len(self.box("conductor")), waiting, "the letters stay its to read: the floor files none of "
                                                              "those from before the install")

    # ------------------------------------------------------------ (7) the working goal goes on
    def test_7_the_working_goal_goes_on(self):
        import floor
        self.floor_pass(self.now + 60)
        self.assertEqual(floor.to_resume(self.config), ["clock-t7", "clock-t26"], "claimed, no order: grounded in turn")
        self.assertNotIn("clock-t27", floor.to_resume(self.config), "a held task blocks nothing")
        self.assertEqual(floor.task_state(self.config, "clock-t28"), "proposed done", "left to its rulings")
        self.assertEqual(floor.task_state(self.config, "clock-t40"), "planned", "a planned goal's task is not started")
        self.assertEqual(floor.next_open_task(self.config, self.now), "clock-t3", "the working goal's open task, next")

    # ------------------------------------------------------------ (8) the accomplished goal
    def test_8_the_accomplished_goal(self):
        import floor
        import fleetcheck
        import vaultnotes
        with open(self.P("vault/Board/Goals/clock-g1.md")) as h:
            _, body = vaultnotes.front_matter(h.read())
        carried, problems = vaultnotes.parse_carried(body)
        self.assertEqual(problems, [])
        self.assertEqual([(c["task"], c["requirement"]) for c in carried],
                         [("clock-t7", "clock-t7-r1"), ("clock-t40", "clock-t40-r1")], "read as written")
        home = floor.carried_home(self.config)
        self.assertEqual((home.get("clock-t7"), home.get("clock-t40")), ("clock-g2", "clock-g3"))
        self.assertEqual(floor.task_state(self.config, "clock-t40"), "planned", "the later goal's task moves nothing")
        failures = fleetcheck.check_vault(self.config)
        self.assertEqual([(f["rule"], f["path"]) for f in failures], [("board.accomplished", "Board/Goals/clock-g1.md")],
                         "the two undone tasks with no line, once, and nothing else")
        self.assertIn("clock-t10, clock-t9", failures[0]["message"] if "message" in failures[0] else str(failures[0]))
        self.floor_pass(self.now + 60)                       # that failure stops no pass
        self.assertIn("clock-t10", floor.left_elsewhere(self.config), "the held task, counted on Health")
        self.assertNotIn("clock-t10", floor.to_resume(self.config), "and not started")
        # the vault adds the two lines: the floor treats those tasks as the receiving goal's
        with open(self.P("vault/Board/Goals/clock-g1.md")) as h:
            text = h.read()
        with open(self.P("vault/Board/Goals/clock-g1.md"), "w") as h:
            h.write(text.replace("\n\n## Tasks", "\ncarried forward:: [[clock-t9]] - after the gauge\n"
                                                 "carried forward:: [[clock-t10]] - its reading\n\n## Tasks"))
        self.assertEqual(fleetcheck.check_vault(self.config), [])
        self.assertEqual(floor.to_resume(self.config), ["clock-t7", "clock-t9", "clock-t26"])

    # ------------------------------------------------------------ (9, 13) held orders; the script's letters
    def test_9_held_orders_and_13_the_script_s_letters(self):
        wo = lambda n: "wo-%d" % n          # noqa: E731
        got = dict(self.floor_pass(self.now + 60))
        import floor
        held = {n: (o.get("held") or {}).get("who") for n, o in floor.orders(self.config).items()}
        self.assertEqual(held[wo(565)], "assessor", "the trade's question holds its order on its reader")
        self.assertEqual(held[wo(566)], "owner", "the waiting rerun holds its order on the owner")
        self.assertIsNone(held[wo(561)], "the script's letter naming it holds nothing")
        self.assertIsNone(held[wo(560)])
        told = [l for s, l in self.pokes if s == "weavers"]
        self.assertEqual(len(told), 1, self.pokes)
        self.assertIn("%s (clock-t24) is held on assessor; %s (clock-t19) is free" % (wo(565), wo(560)), told[0])
        self.floor_pass(self.now + 120)
        self.assertEqual(len([l for s, l in self.pokes if s == "weavers"]), 1, "told once")
        self.assertEqual(self.stages()[wo(561)], "tests out", "the script's letters move no stage")
        # a day later: the order with only its work order draws its stall poke; a held one does not
        self.pokes = []
        self.floor_pass(self.now + 25 * 3600)
        stalled = {s for s, l in self.pokes}
        self.assertIn("builders", stalled, self.pokes)
        self.assertNotIn("tanners", stalled, "held on the owner: no stall poke")

    # ------------------------------------------------------------ (10) provisional decisions
    def test_10_provisional_decisions(self):
        import floor
        import fleetcheck
        import provisional
        self.assertTrue(self.config.questions["provisional"], "on by default")
        question = self.P("vault/Questions/How Far May the Ledger Lag.md")
        with open(question) as h:
            before = h.read()
        letters = self.box("claude_design")
        self.floor_pass(self.now + 60)
        self.assertEqual(floor.overturned_pass(self.config, self.now + 120), [], "no task reopened")
        with open(question) as h:
            self.assertEqual(h.read(), before, "a question already waiting on a design session stays waiting")
        self.assertEqual(self.box("claude_design"), letters, "its letters wait for it, unread")
        got = provisional.read(self.config.vault_dir)
        self.assertEqual([d for d in got["decisions"].values() if d["provisional"] in provisional.STATES], [],
                         "no decision carries the new fields")
        self.assertFalse([f for f in fleetcheck.check_vault(self.config) if f["rule"].startswith(("decision.", "board.provisional"))],
                         "the check passes on the decisions")

    # ------------------------------------------------------------ (11) standing approvals
    def test_11_standing_approvals(self):
        import fleetruns
        import standing
        self.assertEqual(standing.templates(self.config), [], "nothing approved after the install")
        self.assertEqual(standing.open_windows(self.config, self.now), [], "no rerun window open")
        found = standing.candidates(self.config)
        self.assertTrue(found, "`factory standing candidates` lists templates from this history")
        self.assertGreaterEqual(found[0]["clean"], self.config.runs["suggest_min"])
        rerun = self.P("correspondence/runs/2026-11-28-tanners-clock-t25-%s-the-rerun.md" % C.RERUN)
        fleetruns.parse(self.config, rerun)                # the preflight refuses no waiting request that can run

    # ------------------------------------------------------------ (12) the permission record
    def test_12_the_permission_record(self):
        import permstops
        watch = self.P("_tools/watch")
        names = ("permission-refusals.jsonl", "at-prompt.json")
        self.assertEqual([n for n in names if os.path.exists(os.path.join(watch, n))], [], "no record until an event")
        self.floor_pass(self.now + 60)
        self.assertEqual([n for n in names if os.path.exists(os.path.join(watch, n))], [])
        self.assertEqual(permstops.health_at(os.path.join(watch, names[0]), os.path.join(watch, names[1]), self.now), [],
                         "Health is quiet without it")


if __name__ == "__main__":
    unittest.main()
