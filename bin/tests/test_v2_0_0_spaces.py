#!/usr/bin/env python3
"""v2.0.0 (part 2, K1): a space is one repository with its settings, in one agent's room: [spaces.<name>] in factory.toml.

A space's folder may be at any depth in its room's; the space decides which agent gets an order; a repository no entry
names takes no order, and `factory check` names it.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spaces.py'
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as Wd  # noqa: E402

NOW, MIN = W.NOW, 60
NESTED = "builders/stores/deep/parts"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def table(name, room, **more):
    return "\n[spaces.%s]\n" % name + "".join("%s = %s\n" % (k, json.dumps(v)) for k, v in dict(more, room=room).items())


class Table(Wd.Board):
    """factory.toml's reader."""
    OWN_COPIES = True

    def refused(self, text, words):
        import factory_config
        self.write_config(text)
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn(words, str(e.exception))

    def test_an_entry_s_defaults_and_what_it_says(self):
        self.write_config(table("parts", "builders", dir=NESTED, branch="release/2", test="make check", orders_at_once=1, strict=["db/"]))
        at = lambda rel: os.path.join(os.path.realpath(self.root), rel)  # noqa: E731
        self.assertEqual(self.config().spaces["store"], {"room": "builders", "dir": at("builders/store"), "branch": "main", "test": None,
                                                         "orders_at_once": 2, "strict": [], "own_copies": None, "source": None,
                                                         "relies_on": [], "scan_allows": [], "remote": None})
        self.assertEqual(self.config().spaces["parts"], {"room": "builders", "dir": at(NESTED), "branch": "release/2", "test": "make check",
                                                         "orders_at_once": 1, "strict": ["db/"], "own_copies": None, "source": None,
                                                         "relies_on": [], "scan_allows": [], "remote": None})

    def test_two_spaces_of_one_name(self):
        self.refused(table("parts-list", "builders") + table("parts_list", "readers"), "are one name to a reader")

    def test_two_spaces_with_one_remote(self):
        far = "https://example.invalid/toys/parts"
        for one, other in ((far + ".git", "https://example.invalid/Toys/parts/"), ("/srv/git/parts", "/srv//git/parts.git")):
            self.refused(table("parts", "builders", remote=one) + table("nuts", "builders", remote=other), "each has a repository of its own")
        self.write_config(table("parts", "builders", remote="/srv/git/parts") + table("nuts", "builders", remote="/srv/git/Parts"))
        self.assertEqual(self.config().spaces["nuts"]["remote"], "/srv/git/Parts")

    def test_a_remote_with_a_key_in_it_is_not_said_back(self):
        import factory_config
        self.write_config(table("parts", "builders", remote="https://x-access-token:invented-key-0123@example.invalid/toys/parts.git"))
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn("spaces.parts.remote is an https address", str(e.exception))
        self.assertNotIn("invented-key", str(e.exception))

    def test_a_space_in_no_room(self):
        self.refused('\n[spaces.parts]\ntest = "make"\n', "is in no room")
        self.refused(table("parts", "nobody"), "is in no room")
        self.refused(table("parts", "keeper"), "is in no room")         # the vault's folder is no room

    def test_a_space_outside_its_room(self):
        self.refused(table("parts", "builders", dir="readers/parts"), "it is readers's")
        self.refused(table("parts", "builders", dir="elsewhere/parts"), "is not in the folder of its room, builders")
        self.refused(table("parts", "builders", dir="builders/../vault"), "is not in the folder of its room")

    def test_a_space_in_a_space(self):
        self.refused(table("parts", "builders", dir="builders/store/parts"), "are one inside the other")
        self.refused(table("parts", "builders", dir="builders/store"), "are one inside the other")

    def test_what_is_no_setting_or_no_value(self):
        for more, words in (({"tests": "make"}, "spaces.parts.tests is not a setting"), ({"test": ""}, "spaces.parts.test"),
                            ({"orders_at_once": 0}, "orders_at_once"), ({"orders_at_once": True}, "orders_at_once"),
                            ({"branch": "a b"}, "branch"), ({"strict": ["../x"]}, "strict"), ({"scan_allows": "x"}, "scan_allows"), ({"own_copies": 1}, "own_copies"),
                            ({"source": ["../x"]}, "source"), ({"relies_on": ["nobody"]}, "relies_on"), ({"relies_on": ["parts"]}, "relies_on"),
                            ({"dir": ""}, "dir")):
            with self.subTest(more=more):
                self.refused(table("parts", "builders", **more), words)
        for name in ("Parts", "t2", "vault", "owner", "wo7", "t2-store", "wo7-parts", "p1-store", "t2-r1"):
            with self.subTest(name=name):
                self.refused(table(name, "builders"), "a space's name is")

    def test_the_settings_it_took_over_are_refused_where_they_were(self):
        self.refused("\n[board.strict_paths]\nstore = ['db/']\n", "write `strict` in [spaces.<name>]")


class Nested(Wd.Board):
    """A space three folders down in its room."""
    OWN_COPIES = True

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(os.path.realpath(self.root), NESTED)
        self.space("parts", "builders", dir=NESTED)
        shutil.rmtree(os.path.join(self.repo, ".git"))
        git(os.path.dirname(self.repo), "init", "-q", "-b", "main", "parts")
        with open(os.path.join(self.repo, "a.py"), "w") as h:
            h.write("a = 1\n")
        git(self.repo, "add", "a.py")
        git(self.repo, "commit", "-q", "-m", "first")
        self.sha = git(self.repo, "rev-parse", "HEAD")

    def test_the_crew(self):
        import fleetkit
        self.assertIn((self.repo, "main", "builders"), fleetkit.crew(self.config()))

    def test_the_merge_record(self):
        import theloop
        folder = theloop.merges_dir(self.config())
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "parts"), "w") as h:
            h.write("%s %s\n" % (self.sha, self.repo))
        self.assertEqual(theloop.merge_records(self.config()), {self.repo: self.sha})
        theloop.merge_orders(self.config(), self.board.load(self.vault), NOW)
        self.assertEqual([(o["repo"], o["commit"]) for o in self.board.load(self.vault).orders.values() if o.get("kind") == "merge"],
                         [(self.repo, self.sha)])

    def test_the_fence(self):
        import time
        config = self.config()
        meter = config.at_root(config.gate["meter_file"])
        os.makedirs(os.path.dirname(meter), exist_ok=True)
        with open(meter, "w") as h:                                                 # the usage gate open
            json.dump({"used_percentage": 1, "resets_at": time.time() + 86400, "observed_at": time.time() - 5}, h)

        def hook(agent, tool, **inp):
            r = subprocess.run([sys.executable, os.path.join(KIT, "hooks", "write_fence", "hook.py"), "--agent", agent, "--config", self.toml,
                                "--tmp-dir", os.path.join(self.root, "tmp")],
                               input=json.dumps({"tool_name": tool, "tool_input": inp, "cwd": os.path.join(self.root, "builders"),
                                                 "hook_event_name": "PreToolUse"}), capture_output=True, text=True)
            return r.returncode, r.stderr
        code, said = hook("builders", "Bash", command="rm -rf %s" % self.repo)
        self.assertEqual((code, "HOOKS_PATH" in said), (2, True), said)              # its .git holds the merge trigger's path
        code, said = hook("builders", "Write", file_path=os.path.join(self.repo, "b.py"), content="b = 1\n")
        self.assertEqual((code, "[COPIES]" in said), (2, True), said)                 # part 3: only the kit writes there
        self.space("parts", "builders", dir=NESTED, own_copies=False)
        self.assertEqual(hook("builders", "Write", file_path=os.path.join(self.repo, "b.py"), content="b = 1\n")[0], 0)
        self.assertEqual(hook("readers", "Write", file_path=os.path.join(self.repo, "b.py"), content="b = 1\n")[0], 2)

    def test_the_screens(self):
        sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
        self.addCleanup(sys.path.remove, os.path.join(KIT, "monitor", "collector"))
        import board_source
        self.assertEqual(board_source.crew_of(self.config()),
                         {"store": "builders", "gauge": "builders", "shelf": "readers", "parts": "builders"})

    def test_an_inspection_reads_it_by_its_name(self):
        import inspections
        self.space("parts-list", "builders", dir=NESTED)                            # a name its folder has not
        del self.spaces["parts"]
        self.write_config()
        tid = self.new_task("Count the parts", component="parts-list")
        rec = self.board.load(self.vault)
        self.assertEqual(inspections.repository(self.config(), rec, {"task": tid}), ("parts-list", self.repo))


class Orders(Wd.Board):
    """The space decides which agent gets an order."""

    def add(self, *args):
        r = self.run_board("add", "task", "p1-clock1", "Keep the store", *args, where="planner")
        return r.returncode, r.stdout + r.stderr

    def pick(self, oid, agent="builders"):
        r = self.run_board("pick", oid, where=agent)
        return r.returncode, r.stdout + r.stderr

    def test_the_planner_names_the_space_and_it_says_whose(self):
        for space, room in (("gauge", "builders"), ("shelf", "readers")):
            code, said = self.add("--component", space)
            self.assertEqual(code, 0, said)
            self.assertIn("-" + room, said)

    def test_a_task_of_no_space_or_of_one_that_is_not_there(self):
        for args, words in (((), "say the space it is in, --component <space>"),
                            (("--owner", "builders"), "names the space it is in"),
                            (("--component", "attic"), "attic is no space of this factory"),
                            (("--component", "attic", "--owner", "builders"), "attic is no space of this factory"),
                            (("--component", "shelf", "--owner", "builders"), "shelf is in readers's room")):
            with self.subTest(args=args):
                code, said = self.add(*args)
                self.assertNotEqual(code, 0)
                self.assertIn(words, said)

    def ordered(self):
        tid = self.new_task("Keep the store", component="store")
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-the-store")
        self.board.settle(self.vault, NOW)
        return tid, oid if isinstance(oid, str) else oid["id"]

    def test_a_space_whose_folder_is_missing_takes_no_order(self):
        tid, oid = self.ordered()
        shutil.rmtree(os.path.join(self.root, "builders", "store"))
        code, said = self.pick(oid)
        self.assertNotEqual(code, 0)
        self.assertIn("the folder of the space store is missing", said)
        r = self.run_board("add", "order", tid, "count-the-store", "--text", "x", where="planner")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the folder of the space store is missing", r.stdout + r.stderr)
        self.assertIn("space.missing", [rule for rule, _ in self.check()])

    def test_a_link_out_of_its_room_stops_that_space_alone(self):
        _, oid = self.ordered()
        store = os.path.join(self.root, "builders", "store")
        for to in (os.path.join(self.root, "elsewhere"), self.vault, os.path.join(self.root, "builders", "gauge")):
            with self.subTest(to=to):
                shutil.rmtree(store) if not os.path.islink(store) else os.unlink(store)
                if not os.path.isdir(to):
                    W.make_repository(to)
                os.symlink(to, store)
                code, said = self.pick(oid)
                self.assertNotEqual(code, 0)
                self.assertIn("the folder of the space store is a link", said)
                import spaces
                self.assertEqual(spaces.why_not(self.config(), "gauge"), None)
                self.assertNotIn("store", [n for n, _ in spaces.found(self.config())])
                self.assertIn("space.missing", [rule for rule, _ in self.check()])

    def test_a_worktree_or_a_submodule_takes_no_order_and_is_named(self):
        """Its merges are the other repository's: none is seen as this space's."""
        import spaces
        _, oid = self.ordered()
        store = os.path.join(self.root, "builders", "store")
        for to in ("../main/.git/worktrees/store", "../.git/modules/store"):
            with self.subTest(to=to):
                shutil.rmtree(store)
                os.makedirs(store)
                with open(os.path.join(store, ".git"), "w") as h:
                    h.write("gitdir: %s\n" % to)
                code, said = self.pick(oid)
                self.assertNotEqual(code, 0)
                self.assertIn("is part of another repository", said)
                self.assertNotIn("store", [n for n, _ in spaces.found(self.config())])
                self.assertIn("space.missing", [rule for rule, _ in self.check()])

    def test_a_repository_with_no_entry_takes_no_order_and_is_named(self):
        _, oid = self.ordered()
        del self.spaces["store"]
        self.write_config()
        code, said = self.pick(oid)
        self.assertNotEqual(code, 0)
        self.assertIn("store is no space of this factory", said)
        found = self.check()
        repo = os.path.join(os.path.realpath(self.root), "builders", "store")
        self.assertEqual([line for rule, line in found if rule == "space.unlisted"],
                         ["%s is a repository in builders's folder that no [spaces.<name>] names: it takes no order until one does" % repo])
        self.assertTrue([line for rule, line in found if rule == "space.unknown"], found)

    def test_a_space_moved_to_another_room(self):
        tid, oid = self.ordered()
        del self.spaces["store"]
        self.space("store", "readers")
        code, said = self.pick(oid)
        self.assertNotEqual(code, 0)
        self.assertIn("store is in readers's room now, not builders's", said)
        self.assertIn(("space.moved", "%s is in store, readers's room now: factory board set %s owner=readers" % (tid, tid)), self.check())

    def test_the_vault_s_order_for_a_built_task_waits_for_no_space(self):
        import closing
        tid, _ = self.ordered()
        oid = self.board.add_order(self.vault, tid, "keeper", NOW, "kit", what="mark-it-built", extra={"kind": "built"})
        self.board.settle(self.vault, NOW)
        shutil.rmtree(os.path.join(self.root, "builders", "store"))
        rec = self.board.load(self.vault)
        self.assertEqual(rec.orders[oid]["status"], "open")
        self.assertIsNone(closing.waits(self.config(), rec, rec.orders[oid], NOW))

    def test_the_work_screen_goes_by_the_spaces_the_watcher_does(self):
        sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
        self.addCleanup(sys.path.remove, os.path.join(KIT, "monitor", "collector"))
        import places
        import work_source
        source = work_source.WorkSource(self.config(), clock=lambda: NOW)
        self.space("attic", "builders")
        W.make_repository(os.path.join(self.root, "builders", "attic")) if not os.path.isdir(
            os.path.join(self.root, "builders", "attic", ".git")) else None
        places.step(self.config(), NOW)
        bare = self.new_task("Sweep the attic", component="attic")
        doc = source._work(self.board.load(self.vault), [], NOW, "keeper", None, None, None)
        self.assertEqual(next(t for t in doc["tasks"] if t["id"] == bare)["no_orders"]["when"], "now")
        import halt                                                  # halted, and the watcher's state grows old
        halt.halt_factory(self.config(), NOW, why="a pause", found={"idle": ["builders", "readers"], "working": [], "down": []})
        doc = source._work(self.board.load(self.vault), [], NOW + 60 * MIN, "keeper", None, None, None)
        self.assertEqual(next(t for t in doc["tasks"] if t["id"] == bare)["no_orders"]["when"], "now")

    def test_a_held_order_is_listed_after_one_that_can_be_picked_and_says_so(self):
        first = self.ordered()[1]
        second = self.board.add_order(self.vault, self.new_task("Keep the gauge", component="gauge"), "builders", NOW, "planner", what="keep-the-gauge")
        self.board.settle(self.vault, NOW)
        lines = lambda: self.board.job_lines(self.board.load(self.vault), "builders", config=self.config(), now=NOW)  # noqa: E731
        self.assertIn(first, lines()[0])
        shutil.rmtree(os.path.join(self.root, "builders", "store"))
        self.assertIn(second, lines()[0])
        self.assertIn(first, lines()[1])
        self.assertIn("waits for its space", lines()[1])
        self.assertNotIn("waits for its space", lines()[0])

    def test_the_planner_is_started_for_no_order_its_space_would_refuse(self):
        import floor
        tid, oid = self.ordered()
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            o = dict(rec.orders[oid], status="stuck", stuck_by="denials", stuck="denied twice")
            self.board._save(self.vault, rec, "orders", o, "test", NOW, "set", {})
        bare = self.new_task("Sweep the store", component="store")
        listed = lambda: [[j["id"] for j in jobs if j["kind"] in ("stuck", "orders")] for jobs in (  # noqa: E731
            floor.planner_jobs(self.config()), floor.record_jobs(self.board.load(self.vault), "planner", config=self.config()))]
        self.assertEqual(listed(), [["stuck@" + oid, "orders@" + bare]] * 2)
        entry = self.spaces.pop("store")
        self.space("store", "readers")                              # moved: what the planner can put right stays its job
        self.assertEqual(listed(), [["stuck@" + oid, "orders@" + bare]] * 2)
        for job in floor.record_jobs(self.board.load(self.vault), "planner", config=self.config()):
            if job["kind"] in ("stuck", "orders"):
                self.assertIn("factory board set %s owner=readers" % job["task"], floor.ran_words(job))
        self.assertIn("%(ran)s", floor.PLANNER_PROMPTS["stuck"])
        with self.board.locked(self.vault):                         # one in hand: the task is given away once it ends
            rec = self.board.load(self.vault)
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], id="p1-t1302-wo9-count", status="reported"), "test", NOW, "set", {})
        self.assertEqual(listed(), [["orders@" + bare]] * 2)
        os.unlink(os.path.join(self.board.record_dir(self.vault), "orders", "p1-t1302-wo9-count.json"))
        self.spaces["store"] = entry
        self.write_config()
        shutil.rmtree(os.path.join(self.root, "builders", "store"))
        self.assertEqual(listed(), [[], []])
        floor.planner_waits(self.config(), NOW)                     # nobody is started for them: Health names both
        self.assertEqual({t for t, _ in floor.planner_waits(self.config(), NOW + 100 * 60 * MIN)}, {tid, bare})
        found = json.dumps(floor.findings(self.config()))
        self.assertIn("the folder of the space store is missing", found)
        W.make_repository(os.path.join(self.root, "builders", "store"))      # back: from here on it is the planner's wait
        back = NOW + 101 * 60 * MIN
        self.assertEqual(floor.planner_waits(self.config(), back), [])
        self.assertEqual([f for f in floor.findings(self.config()) if floor.cause_stands(self.config(), f)], [])
        self.assertEqual([t for t, _ in floor.planner_waits(self.config(), back + 100 * 60 * MIN)], [bare])

    def test_an_open_order_its_space_holds_is_named_on_health(self):
        """Nobody may pick it, and a phase check waits for one denied before: Health is where both are said."""
        import floor
        tid, oid = self.ordered()
        floor.planner_waits(self.config(), NOW)
        self.assertEqual(floor.planner_waits(self.config(), NOW + 100 * 60 * MIN), [])
        entry = self.spaces.pop("store")
        self.space("store", "readers")
        later = NOW + 100 * 60 * MIN
        floor.planner_waits(self.config(), later)
        self.assertEqual([t for t, _ in floor.planner_waits(self.config(), later + 100 * 60 * MIN)], [tid])
        self.assertIn("store is in readers's room now", json.dumps(floor.findings(self.config())))
        self.spaces["store"] = entry
        self.write_config()
        self.assertEqual(floor.planner_waits(self.config(), later + 200 * 60 * MIN), [])

    def test_an_order_of_no_known_repository_is_strict_where_only_the_vault_s_paths_are_set(self):
        import inspections
        _, oid = self.ordered()
        rec, config = self.board.load(self.vault), self.config()
        config.spaces.clear()
        rec.tasks[rec.orders[oid]["task"]]["front"]["component"] = ""
        self.assertEqual(inspections.strict_why(config, rec, rec.orders[oid]), [])
        config.board["vault_strict"] = ["Specs/Interfaces/"]
        self.assertIn("the order's space is not known", inspections.strict_why(config, rec, rec.orders[oid])[0][1])

    def test_the_work_screen_says_what_a_task_waits_for(self):
        sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
        self.addCleanup(sys.path.remove, os.path.join(KIT, "monitor", "collector"))
        import work_source
        bare = self.new_task("Sweep the store", component="store")

        def said():
            doc = work_source.work(self.board.load(self.vault), [], NOW, vault=self.vault, config=self.config(),
                                   agents=[{"name": "planner", "type": "planner"}])
            return next(t for t in doc["tasks"] if t["id"] == bare)["no_orders"], [j["job_id"] for a in doc["agents"] if a["name"] == "planner" for j in a["jobs"]]
        self.assertEqual(said(), ({"when": "now", "why": "on the planner's list"}, ["orders@" + bare]))
        shutil.rmtree(os.path.join(self.root, "builders", "store"))
        no_orders, jobs = said()
        self.assertEqual((no_orders["when"], jobs), ("waits", []))
        self.assertIn("the folder of the space store is missing", no_orders["why"])

    def test_a_task_that_names_no_space_is_the_planner_s_to_give_one(self):
        import floor
        bare = self.new_task("Sweep the store", component="store")
        self.board.change(self.vault, bare, {"component": ""}, "owner", NOW)
        job = next(j for j in floor.order_jobs(self.board.load(self.vault), self.config()) if j["task"] == bare)
        self.assertIn("factory board set %s component=<space>" % bare, floor.ran_words(job))
        self.assertIn("owner=<its room>", floor.ran_words(job))
        r = self.run_board("set", bare, "component=shelf", where="planner")
        self.assertIn("component=shelf owner=readers", r.stdout + r.stderr)
        r = self.run_board("set", bare, "component=store", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_owner_too_is_refused_a_space_that_is_not_there(self):
        tid, _ = self.ordered()
        for space, words in (("stor", "stor is no space of this factory"), ("shelf", "component=shelf owner=readers")):
            r = self.run_board("set", tid, "component=" + space, where=".", session=False)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn(words, r.stderr)

    def test_a_task_of_a_retired_agent_takes_no_order(self):
        import spaces
        tid, oid = self.ordered()
        config = self.config()
        del config.agents["builders"]
        config.spaces["store"]["room"] = "readers"
        front = self.board.load(self.vault).tasks[tid]["front"]
        self.assertIn("builders is no agent of this factory", spaces.holds(config, front, "builders", oid))
        self.assertEqual({rule for rule, _ in spaces.tasks_astray(config, self.board.load(self.vault))}, {"space.moved"})
        del config.spaces["store"]
        self.assertEqual({rule for rule, _ in spaces.tasks_astray(config, self.board.load(self.vault))}, {"space.unknown"})

    def test_a_task_whose_space_was_taken_off_it_takes_no_order(self):
        tid, oid = self.ordered()
        self.board.change(self.vault, tid, {"component": ""}, "owner", NOW)
        self.assertIn("space.unknown", [rule for rule, _ in self.check()])
        code, said = self.pick(oid)
        self.assertNotEqual(code, 0)
        self.assertIn("names no space", said)

    def test_the_monitor_reads_a_space_added_since_it_started(self):
        import places
        started = self.config()
        self.space("attic", "builders")
        places.step(self.config(), NOW)
        st = places.read_state(self.config())
        self.assertIn("attic", places.as_watched(started, st, NOW).spaces)

    def test_the_vault_s_and_the_owner_s_work_is_in_no_space(self):
        import spaces
        for component, who in (("vault", "keeper"), ("owner", "builders"), (None, "keeper"), (None, self.config().owner_mailbox)):
            self.assertIsNone(spaces.holds(self.config(), {"component": component}, who, "wo7"))

    def check(self):
        import fleetcheck
        return fleetcheck.check_spaces(self.config())


class Check(Wd.Board):
    """What a bare `factory check` finds in the folders."""

    def unlisted(self):
        import spaces
        return [(os.path.relpath(repo, os.path.realpath(self.root)), room) for repo, room in spaces.unlisted(self.config())]

    def test_a_repository_at_any_depth_is_found_once_and_a_listed_one_never(self):
        self.assertEqual(self.unlisted(), [])
        for rel in ("builders/a/b/c", "readers/x", "builders/store/inner", "builders/.cache/z"):
            W.make_repository(os.path.join(self.root, rel))
        self.assertEqual(self.unlisted(), [("builders/a/b/c", "builders"), ("readers/x", "readers")])

    def test_a_room_kept_in_git_is_no_space_once_it_holds_one(self):
        W.make_repository(os.path.join(self.root, "builders"))
        W.make_repository(os.path.join(self.root, "builders", "extra"))
        self.assertEqual(self.unlisted(), [("builders/extra", "builders")])

    def test_a_repository_of_the_vault_or_of_another_agent_is_not_this_room_s(self):
        self.write_config('\n[agents.menders]\ntype = "trade"\ndir = "builders/menders"\n')
        W.make_repository(os.path.join(self.root, "builders", "menders", "saw"))
        self.assertEqual(self.unlisted(), [("builders/menders/saw", "menders")])

    def test_each_space_with_no_test_command_is_named(self):
        import spaces
        self.spaces = {"store": {"room": "builders", "test": "make check"}, "gauge": {"room": "builders"}}
        self.write_config()
        self.assertEqual([line.split()[0] for rule, line in spaces.check(self.config()) if rule == "space.no-test"], ["spaces.gauge"])

    def test_a_space_without_the_branch_it_names_is_named(self):
        import spaces
        self.space("store", "builders", branch="master")
        self.assertEqual([line.split()[4] for rule, line in spaces.check(self.config()) if rule == "space.no-branch"], ["master,"])

    def test_a_bare_check_says_them(self):
        W.make_repository(os.path.join(self.root, "builders", "attic"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_PROJECT_DIR")}
        r = subprocess.run([sys.executable, os.path.join(KIT, "bin", "factory"), "check"], capture_output=True, text=True,
                           env=dict(env, FACTORY_TOML=self.toml), cwd=self.root)
        self.assertIn("space.unlisted: ", r.stdout + r.stderr)


class Named(Wd.Board):
    """A space's name is what the kit says, not its folder's."""

    def test_a_retired_agent_s_spaces_go_with_it(self):
        import fleetagent
        with open(self.toml) as h:
            text = h.read()
        out = fleetagent.comment_out_table(text, "readers", "2027-01-15", ["shelf"])
        with open(self.toml, "w") as h:
            h.write(out)
        self.assertEqual(sorted(self.config().spaces), ["gauge", "store"])
        self.assertIn("# retired 2027-01-15: [spaces.shelf]", out)

    def test_a_citation_s_path_starts_with_the_space_s_name(self):
        import citations
        self.space("parts-list", "builders", dir=NESTED)
        repo = os.path.join(self.root, NESTED)
        with open(os.path.join(repo, "README.md"), "w") as h:
            h.write("See %s/Specs/gone.md\n" % os.path.realpath(self.vault))
        shutil.rmtree(os.path.join(repo, ".git"))
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "README.md")
        found = citations.Citations(self.config()).run()
        self.assertEqual({f["path"].split("/")[0] for f in found}, {"parts-list"})


if __name__ == "__main__":
    unittest.main()
