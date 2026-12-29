"""v2.0.0 (part 6, K2): the plan read, the timer's line, the list's order, and what `factory check reach` finds. The whole of it,
run as the owner and the millwright run it: tests/test_v2_0_0_put_together.py."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]
import factory_config  # noqa: E402
import reach  # noqa: E402
import reachcheck  # noqa: E402
import together  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="together-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root, self.closed, self.lib = (os.path.join(self.tmp, n) for n in ("toyworks", "old store", "lib"))
        for d in (self.root, self.closed, self.lib):
            os.makedirs(d)

    def plan(self, more="", spaces='[spaces.store]\nroom = "shop"\ntest = "true"\n', rooms="[rooms.shop]\n[rooms.dock]\n", release="v2.0.0"):
        path = os.path.join(self.root, "plan.toml")
        with open(path, "w") as h:
            h.write('release = "%s"\n[project]\nname = "Toyworks"\n[owner]\nname = "Owner"\n%s%s[closed]\npaths = ["%s"]\n'
                    '[settings.ops]\ndispatch_dir = "%s"\nconda_envs_dir = "%s"\n%s' % (
                        release, rooms, spaces, self.closed, self.lib, os.path.join(self.tmp, "envs"), more))
        return together.Plan(path)

    def config(self, **kw):
        plan = self.plan(**kw)
        self.assertEqual(plan.wrong, [])
        return plan.config


class ThePlan(Base):
    def test_the_example_is_a_plan(self):
        path = os.path.join(self.root, "plan.toml")
        with open(path, "w") as h:
            h.write(together.EXAMPLE.replace("~/toyworks", self.root))
        plan = together.Plan(path)
        self.assertEqual(plan.wrong, [])
        self.assertEqual((list(plan.config.spaces), plan.config.monitor["port"], plan.config.mcp["port"]), (["store"], 8790, 8791))

    def test_what_it_gives_is_read_back_as_it_was_written(self):
        said = {"a": 'quotes " and \\ and é \x7f', "n": 3, "f": 0.5, "yes": True, "list": ["x", {"k": 1}], "a key.with dots": {"in": {"side": []}}}
        import tomllib
        self.assertEqual(tomllib.loads("\n".join(together.dump(said))), said)

    def test_what_is_wrong_is_said_all_at_once(self):
        plan = self.plan(rooms="[rooms.shop]\ncolour = 1\n[rooms.dock]\n[rooms.vault]\n", release="next", spaces=(
            '[spaces.store]\nroom = ["shop", "dock"]\n[spaces.pier]\nfrom = "-x"\n'))
        for words in ("release names the kit's release", "rooms.shop.colour", "the space store is in two rooms", "the space pier is in no room",
                      "spaces.pier.from"):
            self.assertTrue([w for w in plan.wrong if words in w], (words, plan.wrong))
        self.assertIsNone(plan.config)
        self.assertIn("the name of an agent every factory has", " ".join(self.plan(rooms="[rooms.shop]\n[rooms.vault]\n").wrong))
        self.assertIn("[settings] says ops.dispatch_dir", " ".join(self.plan(more="[settings.agents.shop]\ndir = 'x'\n").wrong).replace(
            "agents.shop.dir", "ops.dispatch_dir"))
        self.assertIn("nothing a plan says", " ".join(self.plan(more="[watch]\nx = 1\n").wrong))

    def test_a_tracker_brings_the_desk_where_the_kit_has_one(self):
        with mock.patch.object(factory_config, "TYPES", factory_config.TYPES + ("desk",)):
            self.assertEqual(self.plan().table()["agents"].get("desk"), None)
            path = self.plan().path
            with open(path, "a") as h:
                h.write('[tracker]\nadapter = "x"\n')
            plan = together.Plan(path)
            self.assertEqual(plan.table()["agents"]["desk"], {"type": "desk"})


class TheTimer(Base):
    def test_its_one_line_and_every_other_as_it_was(self):
        config, tab = self.config(), [None]

        def crontab(argv, input=None, **k):
            if argv == ["crontab", "-l"]:
                return mock.Mock(returncode=0 if tab[0] is not None else 1, stdout=tab[0] or "", stderr="" if tab[0] else "no crontab for me")
            tab[0] = input
            return mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(together.subprocess, "run", crontab):
            together.set_timer(config)
            first = tab[0]
            self.assertEqual(first.count("\n"), 1)
            tab[0] = "# mine\n1 2 * * * x\n" + first.replace("* * * * *", "5 * * * *") + "3 4 * * * y # code-factory lookout: toyworks2\n"
            together.set_timer(config)
            self.assertEqual(tab[0], "# mine\n1 2 * * * x\n3 4 * * * y # code-factory lookout: toyworks2\n" + first)
            before = tab[0]
            together.set_timer(config)
            self.assertEqual(tab[0], before)
            with mock.patch.object(together, "BIN", "/a kit/bin"), self.assertRaises(together.Wrong):
                together.set_timer(config)

    def test_a_crontab_that_cannot_be_read_is_not_written(self):
        wrote = []

        def crontab(argv, input=None, **k):
            wrote.extend([1] if input else [])
            return mock.Mock(returncode=1, stdout="", stderr="you are not allowed to use this program")
        with mock.patch.object(together.subprocess, "run", crontab), self.assertRaises(together.Wrong):
            together.set_timer(self.config())
        self.assertEqual(wrote, [])


class TheList(Base):
    def run_all(self, config, steps, asked=None):
        with mock.patch.object(together, "STEPS", steps), mock.patch.object(together, "tell") as told:
            for _ in range(20):
                st = together.read_state(config)
                name = asked or together.next_step(st)
                if name is None or st.get("ended"):
                    break
                together.write_state(config, dict(st, asked=name))
                try:
                    together.work(config)
                except KeyboardInterrupt:
                    yield name
            yield [c.args[1] for c in told.call_args_list]

    def test_stopped_in_each_step_it_goes_on_and_none_is_skipped(self):
        config = self.config()
        names = ["one", "two", "three"]
        for stops in names:
            did, left = [], [stops]

            def do(name):
                def step(config):
                    did.append(name)
                    if name in left:
                        left.remove(name)
                        raise KeyboardInterrupt      # the machine stopped, or the worker was ended
                    return ["done"]
                return step
            together.write_state(config, {"begun": 1})
            said = list(self.run_all(config, tuple((n, n, do(n)) for n in names)))
            at = names.index(stops)
            self.assertEqual(did, names[:at + 1] + names[at:])
            self.assertEqual(said, [stops, ["put-together-done"]])
            self.assertTrue(together.read_state(config)["ended"])

    def test_one_asked_for_out_of_turn_is_not_done(self):
        config, did = self.config(), []
        together.write_state(config, {"begun": 1, "asked": "two"})
        with mock.patch.object(together, "STEPS", (("one", "", lambda c: did.append(1) or []), ("two", "", lambda c: did.append(2) or []))):
            self.assertIn("not done", together.work(config)[0])
        self.assertEqual(did, [])

    def test_a_fault_of_the_kit_s_is_said_and_the_owner_told_at_the_second(self):
        config = self.config()
        together.write_state(config, {"begun": 1})

        def bad(config):
            raise ValueError("no such\nthing")
        with mock.patch.object(together, "STEPS", (("one", "first", bad),)), mock.patch.object(together, "tell") as told:
            for n, letters in ((1, 0), (2, 1), (3, 1)):
                together.write_state(config, dict(together.read_state(config), asked="one"))
                self.assertEqual(together.work(config), ["one: ValueError: no such thing"])
                self.assertEqual(told.call_count, letters, n)

    def test_a_halt_holds_it_and_the_timer_begins_it_with_no_watcher_yet(self):
        import halt
        import lookout
        import restarts
        config = self.config()
        together.write_state(config, {"begun": 1, "asked": "folders", "env": {"PATH": "/a/place:/bin"}})
        with mock.patch.object(halt, "door", lambda c: "halted"):
            self.assertEqual((together.work(config), restarts.pending(config)), ([], []))
        begun = []
        lookout.look(config, spawn=lambda c, kind: begun.append(kind), start=lambda: self.fail("no watcher before the owner's first start"),
                     sessions={"toyworks-millwright"})
        self.assertEqual(begun, ["together"])
        with mock.patch.dict(os.environ):
            lookout.take_env(config)
            self.assertEqual(os.environ["PATH"], "/a/place:/bin", "as the owner's command found it, which has conda and claude")


class TheReach(Base):
    def found(self, cron=lambda: []):
        return reachcheck.look(self.made, kit=KIT, home=self.tmp, cron=cron)

    def setUp(self):
        super().setUp()
        self.made = self.config()
        self.shop = os.path.join(self.root, "shop")
        self.env = os.path.join(self.tmp, "envs", self.made.env_name("shop"))
        for d in (os.path.join(self.shop, "store", ".git", "objects", "info"), os.path.join(self.env, "bin"),
                  os.path.join(self.env, "lib", "site-packages"), os.path.join(self.root, "dock")):
            os.makedirs(d)

    def put(self, path, text, mode=0o644):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)
        os.chmod(path, mode)

    def test_nothing_leads_there_and_what_cannot_be_proved_is_said(self):
        self.put(os.path.join(self.shop, "store", "till.py"), "goods = 3\n")
        self.put(os.path.join(self.shop, "store", "fast.so"), "\0")
        led, blind = self.found()
        self.assertEqual(led, [])
        for words in ("1 compiled files", "is not there: nothing in it is looked at", "works out as it runs"):
            self.assertTrue([b for b in blind if words in b], (words, blind))

    def test_each_thing_that_leads_there(self):
        store, site = os.path.join(self.shop, "store"), os.path.join(self.env, "lib", "site-packages")
        line = "0 3 * * * cd %s && python3 %s/count.py" % (store, self.closed)
        for path, text in ((os.path.join(store, "till.py"), "open('%s/goods.db')\n" % self.closed),
                           (os.path.join(store, "run"), "#!/bin/sh\ncat ~/'old store'/x ~/old store/goods\n"),
                           (os.path.join(store, ".git", "config"), "[remote \"origin\"]\n\turl = %s/shop\n" % self.closed),
                           (os.path.join(site, "old.pth"), self.closed + "/lib\n"),
                           (os.path.join(site, "old.egg-link"), self.closed + "/lib\n.\n"),
                           (os.path.join(self.env, "bin", "till"), "#!%s/python\n" % self.closed),
                           (os.path.join(self.env, "etc", "conda", "activate.d", "x.sh"), "export GOODS='%s'\n" % self.closed)):
            with self.subTest(path=path):
                self.put(path, text, 0o755 if path.endswith("/run") else 0o644)
                led = self.found()[0]
                self.assertTrue(led and all(path in ln for ln in led), led)
                os.remove(path)
        self.assertEqual(self.found()[0], [])
        with self.subTest("whose objects a clone reads"):
            self.put(os.path.join(store, ".git", "config"), "")
            self.put(os.path.join(store, ".git", "objects", "info", "alternates"), self.closed + "/shop/.git/objects\n")
            self.assertEqual(len(self.found()[0]), 1)
            os.remove(os.path.join(store, ".git", "objects", "info", "alternates"))
        with self.subTest("a worktree"):
            self.put(os.path.join(self.shop, "tree", ".git"), "gitdir: %s/shop/.git/worktrees/tree\n" % self.closed)
            self.assertEqual(len(self.found()[0]), 1)
            shutil.rmtree(os.path.join(self.shop, "tree"))
        with self.subTest("a link to a link"):
            os.symlink(self.closed, os.path.join(self.tmp, "between"))
            os.symlink(os.path.join(self.tmp, "between"), os.path.join(store, "lib"))
            self.assertEqual(len(self.found()[0]), 1)
            os.remove(os.path.join(store, "lib"))
        with self.subTest("cron"):
            self.assertEqual(len(self.found(cron=lambda: [line, "0 1 * * * %s/x" % self.closed])[0]), 1, "the room's, not the owner's own")
            self.assertTrue([b for b in self.found(cron=lambda: None)[1] if "cron lines cannot be read" in b])

    def test_a_test_command_that_leads_there(self):
        self.made = self.config(spaces='[spaces.store]\nroom = "shop"\ntest = "pytest --rootdir=\'%s\'"\n' % self.closed)
        self.assertIn("its test command", self.found()[0][0])

    def test_another_factory_of_the_machine_is_closed_whole(self):
        other = os.path.join(self.tmp, "other")
        self.put(os.path.join(other, "factory.toml"), '[project]\nname = "Other"\nroot = "."\n[layout]\ncorrespondence = "../other-mail"\n')
        self.put(os.path.join(self.lib, "factories.json"), json.dumps({"factories": {"other": {
            "root": other, "config": os.path.join(other, "factory.toml"), "fence": self.lib, "python": sys.executable}}}))
        for rel in ("other/shop/x", "other-mail/vault/x"):
            self.put(os.path.join(self.shop, "store", "till.py"), "open('%s')\n" % os.path.join(self.tmp, rel))
            self.assertEqual(len(self.found()[0]), 1, rel)
        self.assertIsNotNone(reach.of(self.made, KIT).holding(os.path.join(self.tmp, "other-mail")))


if __name__ == "__main__":
    unittest.main()
