#!/usr/bin/env python3
"""v19 (K1): the catch-up the first factory will run, v18 to v19 through every v18 point release, as a test on real
files through the real readers (bin/tests/catchup.py builds the factory and the kit; a later whole version reuses it).

    python3 -m unittest discover -s bin/tests -p 'test_v19_catchup.py'
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402
from catchup import names  # noqa: E402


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
        # v19.3 (K1): every agent's but the retired orchestrator's, for which the kit writes nothing (C.LIVE)
        self.assertEqual(sorted(s for s, _ in charters), sorted(C.LIVE), "every agent's charter")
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
        for stem in C.LIVE:                       # v19.3 (K1): the retired orchestrator's are not the kit's to write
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
        for stem, kind in C.LIVE.items():        # v19.3 (K1): as above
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
        # ... and none counted as a hold on an order or a letter owed: the owed letters the holds and the Board read
        import taskholds
        owed, waiting = taskholds.inputs(self.config(), __import__("time").time())
        self.assertEqual([o["name"] for o in owed if "-factory-upgrade-" in o["name"]], [], "none owed")
        self.assertFalse([o for o in owed if o.get("wo") and "-factory-" in o["name"]], "none holds an order")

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
        self.out = self.install()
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
        wo = lambda n: "wo%d" % n          # noqa: E731
        stages = {names.short(n): stage for n, stage in self.stages().items()}
        want = {wo(560): "tests out", wo(561): "tests out", wo(562): "code out", wo(563): "tests with the inspector",
                wo(564): "unplaced", wo(565): "tests out", wo(566): "tests out"}
        self.assertEqual(stages, want, "an order's number in capitals and in small letters is one order")
        placed = [l for l in self.out.splitlines() if "work orders in flight:" in l]
        self.assertEqual(len(placed), 1, self.out)
        self.assertEqual([l for l in self.out.splitlines() if "the orchestrator places" in l],
                         ["  p1-t23-%s-work the orchestrator places (factory order place), once: 2026-11-27-smiths-%s-done.md "
                          "has no Order, Stage and Commit lines the kit can read" % (wo(564), wo(564))])
        resume = [l for l in self.out.splitlines() if "tasks claimed with no work order" in l]
        self.assertEqual(len(resume), 1, self.out)
        self.assertIn("claimed with no work order: p1-t26-builders (", resume[0],
                      "a task whose order the install placed is not one to ground")
        self.assertEqual(self.sent_by_the_kit(), [], "nothing sent about what was placed")
        before = self.stages()
        got = self.floor_pass(self.now + 60)
        self.assertEqual(self.stages(), before, "a report or verdict from before the install moves no stage: %s" % got)
        self.assertEqual([(s, l) for s, l in self.pokes if " is free: take it up" not in l], [],
                         "no trade poked about a report or a verdict (the free order's line is item 9's)")
        self.assertEqual(self.sent_by_the_kit(), [], "no inspection asked for")
        self.assertIn("2026-11-26-assessor-t21-tests-accepted.md", self.box("conductor"), "left where it was")

    # ------------------------------------------------------------ (6) the orchestrator's letters
    def test_6_the_retired_orchestrator_s_fifty_letters_stay_and_it_is_never_started(self):
        """v19.3 (K1): retargeted. At v19 the floor started the orchestrator once for its fifty letters; it retired, and
        the letters wait in its mailbox for no reader (test_v19_3_catchup lists them in the install's plan). The floor
        files none of them, and the planner's pass never starts the orchestrator."""
        import floor
        starts = []
        waiting = len(self.box("conductor"))
        self.assertEqual(waiting, 50)
        args = dict(start=lambda s, p, model=None: starts.append((s, p)), stop=lambda s: None, gate_shut=lambda: False,
                    alarm=lambda *a: self.fail("an alarm"))
        for k in range(4):
            floor.planner_pass(self.config, self.now + k * 60, running=lambda s: False, lanes={}, **args)
        self.assertNotIn("conductor", [s for s, _ in starts], "the retired orchestrator is never started")
        self.floor_pass(self.now + 300)
        self.assertEqual(len(self.box("conductor")), waiting, "the letters stay where they are: the floor files none of "
                                                              "those from before the install")

    # ------------------------------------------------------------ (7) the working goal goes on
    def test_7_the_working_goal_goes_on(self):
        import floor
        self.floor_pass(self.now + 60)
        self.assertEqual(floor.to_resume(self.config), ["p1-t26-builders"], "claimed, no order: grounded")
        self.assertNotIn("p1-t27-builders", floor.to_resume(self.config), "a held task blocks nothing")
        self.assertEqual(floor.task_state(self.config, "p1-t28-builders"), "proposed done", "left to its rulings")
        self.assertEqual(floor.task_state(self.config, "p1-t41-builders"), "planned", "a planned goal's task is not started")
        # v19.3 (K1): the planner's list, where the orchestrator's was: the claimed task with no order gets its orders
        # written; never the owner's chore
        jobs = [j["id"] for j in floor.planner_jobs(self.config, self.now)]
        self.assertIn("orders@p1-t26-builders", jobs)
        self.assertNotIn("orders@p1-t30-builders", jobs, "never the owner's chore")
        self.assertNotIn("orders@p1-t31-builders", jobs, "never the owner's chore")

    def test_7_a_wait_on_an_owner_s_step(self):
        """The review of #41, item 1: a wait is read as the check reads it: a task's, met when that task is done;
        `setup:<id>`, met when the owner's step is ticked. One not met keeps the task from being handed out, and Health
        names it with what it waits on."""
        import floor
        self.assertTrue(floor.kit_hands(self.config, "p1-t32-builders"), "its owner's step is ticked")
        path = self.P("vault/Board/Goals/%s.md" % C.WORKING_GOAL)
        import board
        if board.exists(self.P("vault")):       # v19.1: the install converted the board; the vault edits it by command
            line = next(l for l in open(path).read().splitlines() if "· done 2026-11-20" in l)
            board.edit_line(self.P("vault"), C.WORKING_GOAL, line, line.replace(" · done 2026-11-20", ""), who="keeper",
                            now=self.now)
        else:
            with open(path) as h:
                text = h.read()
            with open(path, "w") as h:
                h.write(text.replace(" · done 2026-11-20", ""))
        self.assertFalse(floor.kit_hands(self.config, "p1-t32-builders"))
        # v19.3 (K1): the orchestrator's list, which left p1-t32-builders off, retired; the planner writes a task's orders
        # whatever its owner's step, and the hand-out waits on it (kit_hands, above). The planner's list still holds
        # the next open task.
        self.assertIn("orders@p1-t3-builders", [j["id"] for j in floor.planner_jobs(self.config, self.now)])
        self.floor_pass(self.now + 60)
        waiting = floor.health(self.config, self.now + 120).get("waiting") or []
        self.assertIn({"task": "p1-t32-builders", "on": ["setup:fence-key"]}, waiting, "named on Health, with its wait")
        self.assertNotIn("p1-t30-builders", [w["task"] for w in waiting], "the owner's chore is listed as his, not here")

    def test_7_the_owner_s_chores_are_his(self):
        """The kit never claims or hands out a chore that is not a trade's (the owner's, as the vault's), nor a task that
        waits on a task not done; such a chore blocks no grounding, and Health lists the owner's open chores as his."""
        import floor
        starts = []
        for box in ("conductor",):                         # the orchestrator has read and filed its letters
            for n in self.box(box):
                os.rename(self.P("correspondence/%s/%s" % (box, n)), self.P("correspondence/%s/handled/%s" % (box, n)))
        args = dict(start=lambda s, p, model=None: starts.append((s, p)), stop=lambda s: None, gate_shut=lambda: False,
                    alarm=lambda *a: None)
        for k in range(4):                                 # v19.3 (K1): the planner's pass, where the orchestrator's was
            self.floor_pass(self.now + 60 * k)
            floor.planner_pass(self.config, self.now + 60 * k + 1, running=lambda s: False, lanes={}, **args)
        self.assertTrue(starts, "the planner was started for its next job")
        self.assertFalse([p for _, p in starts if "p1-t30-builders" in p or "p1-t31-builders" in p], starts)
        self.assertEqual((floor.task_state(self.config, "p1-t30-builders"), floor.task_state(self.config, "p1-t31-builders")),
                         ("open", "held"), "never claimed by the kit")
        self.assertNotIn("p1-t30-builders", floor.to_resume(self.config))
        self.assertEqual(floor.owner_chores_at(self.config.vault_dir), [{"task": "p1-t30-builders", "state": "open", "run": None},
                                                                        {"task": "p1-t31-builders", "state": "held", "run": None}],
                         "Health lists them as his")

    # ------------------------------------------------------------ (8) the accomplished goal
    def test_8_the_accomplished_goal(self):
        """Nothing left undone. Its two carried forward:: lines each name a requirement that exists: one on a task that
        is done and the working goal's (its ID keeps the old goal's prefix: a task's goal is its goal: line alone), one
        on an open task of a planned goal. The check reports nothing; the floor moves nothing for either line; the open
        task of the planned goal is counted on Health once and not started."""
        import floor
        import fleetcheck
        import vaultnotes
        with open(self.P("vault/Board/Goals/p1-clock1.md")) as h:
            _, body = vaultnotes.front_matter(h.read())
        carried, problems = vaultnotes.parse_carried(body)
        self.assertEqual(problems, [])
        self.assertEqual([(c["task"], c["requirement"]) for c in carried],
                         [("p1-t7-builders", "t7-r1"), ("p1-t40-builders", "t40-r1")], "read as written")
        for c in carried:
            with open(floor.task_path(self.config, c["task"])) as h:
                self.assertIn("^%s" % c["requirement"], h.read(), "the requirement exists")
        self.assertEqual(fleetcheck.check_vault(self.config), [], "the check reports nothing")
        self.assertEqual(floor.carried_home(self.config).get("p1-t7-builders"), C.WORKING_GOAL, "its goal: line, not its ID")
        before = {t: floor.task_state(self.config, t) for t in ("p1-t7-builders", "p1-t40-builders")}
        for k in range(3):
            self.floor_pass(self.now + 60 * k)
            floor.planner_jobs(self.config, self.now + 60 * k)          # v19.3 (K1): the planner's list, read
        self.assertEqual({t: floor.task_state(self.config, t) for t in before}, before, "the floor moves nothing")
        self.assertEqual(floor.left_elsewhere(self.config), ["p1-t40-builders"])
        said = [f for f in floor.health(self.config, self.now + 300)["findings"] if "p1-t40-builders" in f.get("what", "")]
        # v19.3: kept red on purpose. The finding was raised in floor.orchestrator_pass, which retired; nothing raises it
        # now (floor.left_elsewhere is still read by cause_stands). A kit regression to decide, not a stale test.
        self.assertEqual(len(said), 1, "counted on Health once")
        # V20 (K2, the day): and it says what to do, as every finding does
        self.assertIn("-> the owner: open the goal once it is planned, `factory board set p1-gauge3 state=working`",
                      said[0]["what"], "its own goal, the gauge's, named")
        self.assertNotIn("p1-t40-builders", floor.to_resume(self.config))
        self.assertNotIn("orders@p1-t40-builders", [j["id"] for j in floor.planner_jobs(self.config, self.now)],
                         "not on the planner's list (v19.3, K1: the orchestrator's was)")

    # ------------------------------------------------------------ (9, 13) held orders; the script's letters
    def test_9_held_orders_and_13_the_script_s_letters(self):
        """v19.2 (K4, K7): retargeted. The install converted the board with its holds as kit links (the trade's question,
        the waiting rerun), which the loop resolves (test_v19_2_no_stages.CarriedHolds); no letter adds a hold since (the
        script's letter holds nothing), nobody is told a free order by a poke, and a stall is Health's, read from the
        status, never a poke. The script's letters move no stage."""
        wo = lambda n: "wo%d" % n          # noqa: E731
        self.floor_pass(self.now + 60)
        import board
        rec = board.load(self.config.vault_dir)
        kit = lambda n: [(l["kind"], l.get("by")) for l in rec.find(wo(n))[1].get("links") or []]     # noqa: E731
        self.assertEqual((rec.find(wo(565))[1]["status"], kit(565)), ("held", [("question", "kit")]),
                         "converted held on the trade's question: a kit link, resolved when its letter is filed")
        self.assertEqual((rec.find(wo(566))[1]["status"], kit(566)), ("held", [("run", "kit")]),
                         "converted held on the waiting rerun: resolved when it leaves the queue")
        self.assertNotEqual(rec.find(wo(561))[1]["status"], "held", "the script's letter naming it holds nothing")
        self.assertNotEqual(rec.find(wo(560))[1]["status"], "held")
        self.assertEqual([l for s, l in self.pokes if s == "weavers"], [], "no free-order poke: the job lists")
        self.floor_pass(self.now + 120)
        self.assertEqual({names.short(n): s for n, s in self.stages().items()}[wo(561)], "tests out", "the script's letters move no stage")
        self.pokes = []
        self.floor_pass(self.now + 25 * 3600)
        self.assertEqual([s for s, l in self.pokes if "stall" in l.lower()], [], "no stall poke: Health reads it")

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
        rerun = self.P("correspondence/runs/2026-11-28-tanners-%s-the-rerun.md" % C.RERUN)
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


class Server(C.Running):
    """Items 6 (`factory up` leaves the orchestrator to the floor) and 14: the factory's MCP server, in the order the
    owner meets it. The old service runs from its own settings file beside its secret, under a project name the chats
    use, a public host name and a file root; v19's upgrading steps carry them."""

    OLD_SECRET = "Old-Secret_" + "x" * 20

    def setUp(self):
        super().setUp()
        self.install()
        self.up_fakes()
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        os.makedirs(self.P("service"))
        os.makedirs(self.P("notes"))
        with open(self.P("service/mailroom.json"), "w") as h:
            json.dump({"host": "127.0.0.1", "port": self.port, "public_hosts": ["mail.example.invalid"],
                       "timezone": "Europe/Paris", "projects": {"toys": {"factory": self.toml,
                                                                         "file_roots": {"notes": self.P("notes")}}}}, h)
        with open(self.P("service/mailroom.env"), "w") as h:
            h.write("MAILROOM_SECRET=%s\n" % self.OLD_SECRET)

    def carry(self):
        """v19's upgrading step 3: `factory mcp settings --from` the old file, its table pasted into factory.toml and the
        secret's line into the secret file it names; nothing else touched."""
        r = subprocess.run([os.path.join(C.T.KIT, "bin", "factory"), "mcp", "settings", "--from",
                            self.P("service/mailroom.json")], capture_output=True, text=True, timeout=60,
                           env=dict({k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")},
                                    FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        table = "[mcp]" + r.stdout.split("[mcp]", 1)[1].split("\n\n", 1)[0] + "\n"
        with open(self.toml, "a") as h:
            h.write("\n" + table)
        secret_file = re.search(r"(\S+secret\.env)", r.stdout).group(1).strip("`(),")
        os.makedirs(os.path.dirname(secret_file), exist_ok=True)
        with open(secret_file, "w") as h:
            h.write("FACTORY_MCP_SECRET=%s\n" % self.OLD_SECRET)
        os.chmod(secret_file, 0o600)
        return r.stdout

    def server(self):
        """The server module as `factory up` runs it (FACTORY_TOML), with the mcp package's stand-in."""
        import importlib.util
        sys.path.insert(0, os.path.join(C.T.KIT, "tests"))
        import test_factory_mcp as M
        M.stub_mcp()
        saved = {k: os.environ.get(k) for k in ("FACTORY_TOML", "MAILROOM_CONFIG", "FACTORY_MCP_SECRET", "MAILROOM_SECRET")}
        for k in saved:
            os.environ.pop(k, None)
        os.environ["FACTORY_TOML"] = self.toml
        try:
            spec = importlib.util.spec_from_file_location("factory_mcp_v19", M.MAILROOM)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return module

    def test_6_factory_up_leaves_the_planner_to_the_floor(self):
        code, out, err = self.factory_up("up")
        self.assertEqual(code, 0, err)
        # v19.3 (K1): the planner is the on-demand agent; the retired orchestrator is never started
        self.assertIn("planner: on demand, started by the floor pass", out)
        self.assertNotIn("toyworks-conductor", self.sessions())
        self.assertNotIn("toyworks-planner", self.sessions())

    def test_14_the_server_in_the_order_the_owner_meets_it(self):
        import socket
        said = self.carry()
        self.assertNotIn("factory's slug", said, "the chats keep the name they use: nothing to tell them")
        # the old service still on the address: one line, nothing started there, and verify says what comes next
        with socket.socket() as old:
            old.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            old.bind(("127.0.0.1", self.port))
            old.listen(1)
            code, out, err = self.factory_up("up")
            taken = [l for l in err.splitlines() if "taken" in l]
            self.assertEqual(len(taken), 1, err)
            self.assertIn("sudo systemctl disable --now mailroom", taken[0])
            self.assertNotIn("toyworks-mcp", self.sessions())
        code, out = self.kit_cmd("verify")
        fail = [l for l in out.splitlines() if "MCP server" in l]
        self.assertEqual(len(fail), 1, out)
        self.assertIn("-> the owner: factory up", fail[0])
        # the old service stopped: down, then up, and it says started only once the server answers
        self.factory_up("down")
        code, out, err = self.factory_up("up", FAKE_LISTEN=str(self.port), FACTORY_MCP_WAIT="5")
        self.assertEqual(code, 0, err)
        self.assertIn("factory mcp started (toyworks-mcp", out)
        # the server as it now runs: the address, the public host, the secret, the name, the file roots, the senders
        m = self.server()
        self.assertEqual((m.CONFIG.host, m.CONFIG.port), ("127.0.0.1", self.port))
        self.assertIn("mail.example.invalid", m.CONFIG.public_hosts, "a call under the public host name is answered")
        with open(os.path.join(self.P("_tools/mcp/secret.env"))) as h:
            self.assertIn(self.OLD_SECRET, h.read())
        self.assertEqual(m.secret({})[0], self.OLD_SECRET, "the secret the connector already has")
        self.assertEqual(list(m.list_projects()), ["toys"], "the project answers to the name the chats already use")
        self.assertEqual(m.list_projects()["toys"]["file_roots"], ["notes"], "the file roots are served")
        p = m._project("toys")
        for chat in C.CHATS:
            self.assertTrue(p.may_act_as(chat), "%s may still sign" % chat)


    def test_14_verify_while_the_old_service_holds_the_address(self):
        """The review of #41, item 3: a factory whose factory.toml already has a [mailroom] table turns the server on;
        while the old service holds the address, verify says to carry its settings and stop it, and does not fail the
        install on it."""
        import socket
        with open(self.toml, "a") as h:
            h.write("\n[mailroom]\nport = %d\n" % self.port)
        with socket.socket() as old:
            old.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            old.bind(("127.0.0.1", self.port))
            old.listen(1)
            code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        line = [l for l in out.splitlines() if "MCP server" in l or "factory mcp" in l]
        self.assertEqual(len(line), 1, out)
        for words in ("factory mcp settings", "systemctl disable --now mailroom", "factory up"):
            self.assertIn(words, line[0])


class FirstPasses(C.Running):
    """Items 15 and 16: the watcher's first two passes after the install, every session just started, in the loop's
    order (fresh, runs, floor with the orchestrator's, mail, open, morning), and a second an hour later."""

    def setUp(self):
        super().setUp()
        self.install()
        C.real_kit_path()
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        self.config = factory_config.load(self.toml)
        self.now = __import__("time").time() + 120          # `factory up` a moment after the install
        self.poked, self.said, self.restarted, self.started = [], [], [], []

    def lanes(self, now):
        """Every standing session just started: a new context, idle half an hour; the planner not up (v19.3, K1: the
        on-demand agent, where the orchestrator was)."""
        out = {stem: {"context_tokens": 20000, "last_call": now - 1800, "state": "idle", "subs_running": 0}
               for stem in self.config.agents if stem != "planner"}
        if self.started:                                    # started by the planner's pass, and at work on its job
            out["planner"] = {"context_tokens": 20000, "last_call": now - 30, "state": "working", "subs_running": 0}
        return out

    def turn(self, now, starting=()):
        import fleetwatch
        import fleetfresh
        import floor
        config = self.config
        lanes = self.lanes(now)
        poke = lambda stem, line: self.poked.append((stem, line))           # noqa: E731
        running = lambda stem: stem not in starting and (stem != "planner" or bool(self.started))  # noqa: E731
        return {
            "fresh": fleetfresh.pass_once(config, now, lanes=lanes, say=lambda s, l: self.said.append((s, l)),
                                          restart=lambda s: self.restarted.append(s), running=running,
                                          wait_for_note=lambda *a: True, silent=fleetwatch.silent_agents(config, now)),
            "runs": fleetwatch.runs_pass(config, now),
            "floor": floor.floor_pass(config, now, poke=poke) + floor.planner_pass(      # v19.3 (K1): the planner's
                config, now, running=running, start=lambda s, p, model=None: self.started.append((s, p)),
                stop=lambda s: None, lanes=lanes, gate_shut=lambda: False, alarm=lambda *a: self.fail("an alarm")),
            "mail": fleetwatch.mail_pass(config, now, lanes=lanes, poke=poke, running=running, gate_shut=lambda: False,
                                         reads=set(), file_letter=lambda *a, **k: self.fail("a report letter: %r" % (a,)),
                                         alarm_run=lambda *a, **k: self.fail("the alarm ran")),
            "open": fleetwatch.open_pass(config, now, lanes=lanes, poke=poke, running=running, gate_shut=lambda: False),
            "morning": fleetwatch.morning_pass(config, now, poke=poke, running=running, gate_shut=lambda: False,
                                               lanes=lanes),
        }

    def records(self):
        with open(self.P("_tools/watch/pokes.jsonl")) as h:
            return [json.loads(l) for l in h if l.strip()]

    def floor_log(self):
        import floor
        try:
            with open(floor.log_path(self.config)) as h:
                return [json.loads(l) for l in h if l.strip()]
        except OSError:
            return []

    def assert_quiet(self, got, before, floor_before):
        new = self.records()[before:]
        self.assertEqual([e for e in new if e.get("kind") in ("poke", "stuck", "probe", "silent", "alarm", "roll_call")],
                         [], "no poke, no stuck report, no roll call, no alarm")
        batches = [e["agent"] for e in new if e.get("kind") == "notice_batch"]
        self.assertEqual(len(batches), len(set(batches)), "at most one notice batch per idle agent")
        self.assertEqual(self.restarted, [], "no fresh start")
        self.assertEqual(self.said, [], "no handoff asked for")
        for name in ("mail", "open"):
            self.assertEqual([o for o in got[name] if not o[1].startswith("not:")], [], name)
        import floor
        self.assertEqual(floor.read(self.config).get("idle_free") or {}, {},
                         "no trade counted idle with free work while its session starts and reads its orders")

    def test_15_the_first_pass_and_16_the_second_an_hour_later_are_quiet(self):
        packages = sorted(n for n in os.listdir(self.P("correspondence/assessor")) if not n.endswith(".md"))
        before, floor_before = len(self.records()), len(self.floor_log())
        got = self.turn(self.now, starting=C.TRADES)       # the trades' sessions still starting
        self.assert_quiet(got, before, floor_before)
        notices = [(s, l) for s, l in self.poked if "notice" in l]
        self.assertEqual(len(notices), len({s for s, _ in notices}), notices)
        self.assertEqual([s for s, _ in self.poked if s not in ("weavers", "wright") and "notice" not in _],
                         [], "no agent poked but weavers' free order (item 9) and the millwright's morning: %s" % self.poked)
        self.assertEqual(sorted(n for n in os.listdir(self.P("correspondence/assessor")) if not n.endswith(".md")),
                         packages, "the old package folders left as they are")
        first = list(self.poked)
        before, floor_before = len(self.records()), len(self.floor_log())
        got = self.turn(self.now + 3600)
        self.assert_quiet(got, before, floor_before)
        self.assertEqual([p for p in self.poked[len(first):] if "notice" not in p[1]], [],
                         "nothing new arrived: nothing said")


class Monitor(C.Running):
    """Item 17: the monitor starts on this shape (the collector from the kit's own checkout, with its history and a
    meter, after the install and the owner's [mcp] table), with no error on any document a page reads: Health reads the
    kit's release, the figures file is written, and a figure with no history yet reads as none."""

    def setUp(self):
        super().setUp()
        self.install()
        shutil.copytree(os.path.join(C.T.KIT, "monitor", "collector"), os.path.join(self.kit, "monitor", "collector"),
                        ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)   # v19.1: the toy kit has it
        shutil.copytree(os.path.join(C.T.KIT, "monitor", "static"), os.path.join(self.kit, "monitor", "static"),
                        dirs_exist_ok=True)
        with open(self.toml, "a") as h:
            h.write("\n[mcp]\nport = 8799\n")

    def last_day(self):
        """The History page's first call: the last 24 hours, by the hour."""
        import datetime
        import urllib.parse
        now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
        q = {"from": (now - datetime.timedelta(hours=24)).isoformat(), "to": now.isoformat(), "bin": "60"}
        return "/api/history?" + urllib.parse.urlencode(q)

    def get(self, port, cookie, path):
        import http.client
        hc = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        hc.request("GET", path, headers={"Host": "localhost:%d" % port, "Cookie": cookie})
        r = hc.getresponse()
        body = r.read().decode()
        hc.close()
        return r.status, body

    def read(self, port, cookie, path):
        """What a screen gets: on a busy machine the first read may take longer than a request waits for it (v21, K8); the
        answer says so (`pending`), and the screen asks again. Any other answer is given back as it is."""
        import time as _time
        deadline = _time.time() + 120
        while True:
            code, body = self.get(port, cookie, path)
            if code != 503 or json.loads(body).get("pending") is not True or _time.time() > deadline:
                return code, body
            _time.sleep(0.2)

    def test_17_the_monitor_on_this_shape(self):
        import http.client
        import signal
        import time as _time
        status = os.path.join(self.tmp, "status")
        with open(status, "w") as h:
            h.write("#!/bin/sh\necho '{\"schema\": 1}'\n")
        os.chmod(status, 0o755)
        state = os.path.join(self.root, "state")
        os.makedirs(state, mode=0o700)
        cmd = [sys.executable, os.path.join(self.kit, "monitor", "collector", "collector.py"), "--port", "0", "--config",
               self.toml, "--meter", self.P("usage/meter.json"), "--status-cmd", status,
               "--socket", os.path.join(self.tmp, "s", "mod.sock"), "--history-db", os.path.join(state, "history.sqlite3"),
               "--poll-interval", "1"]
        os.makedirs(os.path.join(self.tmp, "s"), mode=0o700)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=self.root,
                             env=dict({k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")},
                                      FACTORY_TOML=self.toml))
        self.addCleanup(lambda: p.poll() is None and p.kill())
        first = p.stdout.readline()
        login = p.stdout.readline()
        self.assertRegex(login, r"open http://localhost:\d+/login#", first + login + (p.stderr.read() if p.poll() else ""))
        port, tok = re.fullmatch(r"open http://localhost:(\d+)/login#(\S+)\n", login).groups()
        port = int(port)
        hc = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        hc.request("POST", "/api/login", body=json.dumps({"token": tok}), headers={"Host": "localhost:%d" % port})
        r = hc.getresponse()
        r.read()
        cookie = r.getheader("Set-Cookie").split(";", 1)[0]
        hc.close()
        docs = {}
        for path in ("/api/snapshot", "/api/health", "/api/efficiency", "/api/board", "/api/roadmap", "/api/design",
                     "/api/routes", "/api/here", self.last_day()):
            code, body = self.read(port, cookie, path)
            self.assertEqual(code, 200, "%s: %s" % (path, body[:300]))
            docs[path] = json.loads(body)
        kit = docs["/api/health"].get("kit") or {}
        self.assertEqual((kit.get("release"), kit.get("latest"), kit.get("behind")), (self.TARGET, self.TARGET, 0), kit)
        figures = self.P("_tools/monitor/figures.json")
        deadline = _time.time() + 60
        while not os.path.exists(figures) and _time.time() < deadline:
            _time.sleep(0.5)
        self.assertTrue(os.path.exists(figures), "the figures file is written")
        p.send_signal(signal.SIGTERM)
        err = p.communicate(timeout=30)[1]
        self.assertNotIn("Traceback", err)
        self.assertNotIn("failed", err, err[-2000:])
        # a figure with no history yet reads as none: no error, no zero where nothing was measured
        C.real_kit_path()
        sys.path.insert(0, os.path.join(C.T.KIT, "factory_mcp"))
        import figures_tools as F
        with open(figures) as h:
            doc = json.load(h)
        times = F.times(doc)
        for row in times["rows"]:
            if not row.get("count"):
                self.assertIsNone(row.get("median"), "no median where nothing finished: %s" % row)
        health = doc.get("health") or {}
        self.assertIsNone(health.get("mcp"), "no record of calls yet: none, not zero calls")
        self.assertEqual((health.get("standing") or {}).get("runs_today") or 0, 0)


if __name__ == "__main__":
    unittest.main()
