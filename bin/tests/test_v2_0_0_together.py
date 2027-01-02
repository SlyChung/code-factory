"""v2.0.0 (part 6, K2): the plan read, the timer's line, the list's order, and what `factory check reach` finds. The whole of it,
run as the owner and the millwright run it: tests/test_v2_0_0_put_together.py."""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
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

    def plan(self, more="", spaces='[spaces.store]\nroom = "shop"\ntest = "true"\n', rooms="[rooms.shop]\n[rooms.dock]\n", release="v2.0.0",
             also_closed=()):
        path = os.path.join(self.root, "plan.toml")
        with open(path, "w") as h:
            h.write('release = "%s"\n[project]\nname = "Toyworks"\n[owner]\nname = "Owner"\n%s%s[closed]\npaths = %s\n'
                    '[settings.ops]\ndispatch_dir = "%s"\nconda_envs_dir = "%s"\n%s' % (
                        release, rooms, spaces, json.dumps([self.closed] + list(also_closed)), self.lib, os.path.join(self.tmp, "envs"), more))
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
        self.assertIn("project.kit_release", " ".join(self.plan(more='[settings.project]\nkit_release = "v2.0.0"\n').wrong))

    def refusals(self, plan):
        return together.refusals(plan, sessions=set(), free=lambda port: True, envs=set())

    def test_where_the_plan_puts_things(self):
        said = " ".join(self.refusals(self.plan()))
        for words in ("overlaps", "cannot carry", "not inside", "has no branch"):
            self.assertNotIn(words, said)
        for rooms, words in (('[rooms.shop]\n[rooms.dock]\ndir = "shop"\n', "overlaps"), ('[rooms.shop]\n[rooms.dock]\ndir = "vault"\n', "overlaps"),
                             ('[rooms.shop]\n[rooms.dock]\ndir = "mail/x"\n', "overlaps"), ('[rooms.shop]\n[rooms.dock]\ndir = "."\n', "not inside"),
                             ('[rooms.shop]\n[rooms.dock]\ndir = "/srv/x"\n', "not inside"),
                             ('[rooms.shop]\n[rooms.dock]\ndir = "the dock"\n', "cannot carry"),
                             ('[rooms.shop]\n[rooms.dock]\n[folders]\nvault = "my vault"\n', "the vault, "),
                             ('[rooms.shop]\n[rooms.dock]\n[folders]\nfactory = "my factory"\n', "factory.toml, "),
                             ('[rooms.shop]\n[rooms.dock]\n[folders]\ntools = "my tools"\n', "the tools folder, ")):
            with self.subTest(rooms=rooms):
                plan = self.plan(rooms=rooms)
                self.assertTrue(plan.wrong or any(words in w for w in self.refusals(plan)), (plan.wrong, self.refusals(plan) if plan.config else None))

    def test_what_is_in_another_factory_or_a_lane_of_another(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\n')
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
        self.assertNotIn("the folder of another factory, other: give", " ".join(self.refusals(self.plan())))
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": self.root, "config": os.path.join(self.root, "ops", "factory.toml")}}}, h)
        self.assertIn("the folder of another factory, other: give", " ".join(self.refusals(self.plan())))
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
        two = "[rooms.shop]\n[rooms.dock]\n"
        for rooms, words in ((two + '[folders]\nvault = "../other/vault"\n', "the vault, "), (two + '[folders]\nmail = "../other/mail"\n', "the mail, "),
                             (two + '[folders]\ntools = "../other/tools"\n', "the tools folder, "),
                             (two + '[settings.layout]\ncopies_dir = "../other/copies"\n', "the folder of the orders' own copies, "),
                             (two + 'also_dirs = ["vault"]\n', "overlaps"), (two + 'also_dirs = ["shop/x"]\n', "overlaps"),
                             (two + 'also_dirs = ["../elsewhere"]\n', "not inside"), (two + 'also_dirs = ["../other/x"]\n', "not inside")):
            with self.subTest(rooms=rooms):
                plan = self.plan(rooms=rooms)
                self.assertTrue(plan.wrong or any(words in w for w in self.refusals(plan)), (plan.wrong, plan.config and self.refusals(plan)))

    def test_what_a_space_may_say_is_what_the_settings_read(self):
        import factory_config
        self.assertEqual(set(together.SPACE) - {"room", "dir", "from"}, set(factory_config.SPACE_DEFAULTS))
        plan = self.plan(rooms='[rooms.shop]\n[rooms.dock]\n[spaces.stock]\nroom = "shop"\nown_copies = false\nrelies_on = ["store"]\nscan_allows = ["samples/"]\n')
        self.assertEqual(plan.wrong, [])
        self.assertIs(plan.config.spaces["stock"]["own_copies"], False)

    def test_what_no_release_does_and_no_zone(self):
        with open(self.plan().path) as h:
            text = h.read()
        path = os.path.join(self.root, "plan.toml")
        with open(path, "w") as h:
            h.write(text.replace('name = "Toyworks"', 'name = "Toyworks"\ntimezone = "Mars/Olympus"'))
        self.assertIn("is no time zone", " ".join(together.Plan(path).wrong))

    def test_an_environment_the_owner_has_already(self):
        plan = self.plan(rooms='[rooms.shop]\n[rooms.dock]\nenv = "mine"\n')
        prefix = os.path.join(self.tmp, "envs", "mine")
        os.makedirs(os.path.join(prefix, "bin"))
        import restarts
        self.gone = None

        def said():
            with mock.patch.object(restarts, "no_conda", lambda: None), mock.patch.object(restarts, "named_environment", lambda env: self.gone):
                return [w for w in together.refusals(plan, sessions=set(), free=lambda port: True, envs={"mine"}) if w.startswith("the environment")]
        self.assertIn("has no Python in it", said()[0])
        open(os.path.join(prefix, "bin", "python"), "w").close()
        self.assertEqual(said(), [])
        self.gone = "mine: conda has none of that name"       # another conda's, which its JSON list has all the same: no start finds it
        self.assertIn(self.gone, said()[0])

    def neighbour(self, text):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other, exist_ok=True)
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\n' + text)
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)

    def test_an_environment_another_factory_built(self):
        self.neighbour('[agents.shop]\ntype = "room"\n')
        for env, theirs in (("other_shop__3", True), ("other_shop", True), ("other_till__3", False)):
            said = " ".join(self.refusals(self.plan(rooms='[rooms.shop]\n[rooms.dock]\nenv = "%s"\n' % env)))
            self.assertEqual("another factory's (other)" in said, theirs, env)

    def test_a_neighbour_s_folder_behind_a_variable(self):
        self.neighbour('[layout]\nvault = "$WORK/vault"\n')
        config = self.config()
        with mock.patch.dict(os.environ, WORK="/srv/work"):
            self.assertIn("names $WORK/vault in its factory.toml", " ".join(self.refusals(self.plan())), "also where this shell knows it")
            self.assertTrue(reach.of(config, KIT).holding("/srv/work/vault/Home.md"))
        with mock.patch.dict(os.environ):
            os.environ.pop("WORK", None)
            with self.assertRaisesRegex(ValueError, "that variable is not set here"):
                reach.of(config, KIT)

    def test_a_closed_path_behind_a_variable(self):
        import factory_config
        with mock.patch.dict(os.environ, OLD="/srv/old"):
            path = self.plan(more='[settings.reach]\nclosed = ["$OLD/store"]\n').path
            with open(path) as h:
                text = h.read()
            with open(path, "w") as h:
                h.write(re.sub(r"(?m)^\[closed\]\npaths.*\n", "", text))
            plan = together.Plan(path)
            self.assertIn("a closed path begins with a variable", " ".join(self.refusals(plan)))
        with mock.patch.dict(os.environ):
            os.environ.pop("OLD", None)
            with self.assertRaisesRegex(factory_config.ConfigError, "that variable is not set here"):
                factory_config.Config(plan.config.raw, plan.toml)
        factory_config.Config(dict(plan.config.raw, reach={"closed": ["/mnt/nas/store [2019]"]}), plan.toml)       # not there now: unmounted
        with self.assertRaisesRegex(factory_config.ConfigError, "in the mail folder"):
            factory_config.Config(dict(plan.config.raw, reach={"closed": [os.path.join(plan.config.correspondence, "owner", "private")]}), plan.toml)
        for name in ("old-a", "old-b"):
            os.makedirs(os.path.join(self.tmp, name))
        for closed in ("/srv/old-*", "/srv/old-?", self.tmp + "/old-[ab]", self.tmp + "/{old-a,x}", self.tmp + "/old-{x,{y,a}}", self.tmp + "/old-{a..c}"):
            with self.assertRaisesRegex(factory_config.ConfigError, "no wildcard"):
                factory_config.Config(dict(plan.config.raw, reach={"closed": [closed]}), plan.toml)
        for served, fits in (("/srv/old/store", False), ("/srv/old", False), ("/srv", True), ("/srv/older", True)):
            with self.subTest(served=served), contextlib.nullcontext() if fits else self.assertRaisesRegex(factory_config.ConfigError, "which reach.closed closes"):
                factory_config.Config(dict(plan.config.raw, reach={"closed": ["/srv/old"]}, mcp={"file_roots": {"work": served}}), plan.toml)
        import restarts
        self.assertIn("OLD", restarts.env_kept(mock.Mock(raw={"reach": {"closed": ["$OLD"]}})))

    def test_a_room_with_a_name_of_the_factory_s_own(self):
        for name, words in (("watch", "the name of the watcher's"), ("monitor", "the name of the monitor's"), ("mcp", "the name of the MCP server's"),
                            ("everybody", "reserved mailbox"), ("runs", "the run-request queue")):
            plan = self.plan(rooms="[rooms.shop]\n[rooms.%s]\n" % name)
            self.assertIn(words, " ".join(plan.wrong or self.refusals(plan)))

    def test_a_folder_the_timer_and_the_neighbours_could_not_find(self):
        with mock.patch.dict(os.environ, WORK=self.tmp):
            for more, wrong in (('[folders]\ntools = "$WORK/tools"\n', True), ('[folders]\nvault = "$WORK/vault"\n', True), ('dir = "$WORK/toyworks/dock"\n', True),
                                ('[folders]\ntools = "%s/tools"\n' % self.tmp, False)):
                said = " ".join(self.refusals(self.plan(rooms="[rooms.shop]\n[rooms.dock]\n" + more)))
                self.assertEqual("write the path out" in said, wrong, said)

    def test_the_factory_s_own_folders_are_apart(self):
        for folders in ('tools = "vault"', 'tools = "vault/_tools"', 'mail = "vault"', 'factory = "vault"', 'vault = "mail/v"', 'tools = "factory/millwright/t"'):
            said = " ".join(self.refusals(self.plan(rooms="[rooms.shop]\n[rooms.dock]\n[folders]\n%s\n" % folders)))
            self.assertRegex(said, "are one inside the other|the kit's own records", folders)
        self.assertNotRegex(" ".join(self.refusals(self.plan())), "one inside the other|own records")

    def test_the_kit_is_at_the_release(self):
        import fleetkit
        for at, said in (("a\nb\n", True), ("a\na\n", False)):
            with mock.patch.object(fleetkit, "git_ok", lambda *a: mock.Mock(returncode=0, stdout=at)):
                self.assertEqual("is not at v2.3.0" in " ".join(together.release_refusals("v2.3.0")), said)

    def test_the_plan_again_with_a_newer_release_installed_since(self):
        first = self.plan()
        kept = os.path.join(together.folder(first.config), "plan.toml")
        for path, text in ((kept, first.raw.decode()), (first.toml, first.text.replace('[project]\n', '[project]\nkit_release = "v2.9.1"\n'))):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(text)
        for spaces in ('[spaces.store]\nroom = "shop"\ntest = "true"\n', '[spaces.store]\nroom = "shop"\ntest = "true"\nfrom = "https://git.example.invalid/x"\n'):
            plan, asked = self.plan(spaces=spaces), []
            with mock.patch.object(together, "release_refusals", lambda release: asked.append(release) or []), \
                    mock.patch.object(together, "source_refusals", lambda *a: []), mock.patch.dict(os.environ):
                together.put_together([os.path.join(self.root, "plan.toml"), "--dry-run"], out=lambda *a: None)
            self.assertEqual(asked, ["v2.9.1"] if "from" in spaces else [], plan.wrong)

    def test_a_project_to_take_in_named_too_late(self):
        first = self.plan(also_closed=[os.path.join(self.closed, "vault")])
        kept = os.path.join(together.folder(first.config), "plan.toml")
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        with open(kept, "wb") as h:
            h.write(first.raw)
        for steps, words in (({"intake": {"t": 1}}, "past the step that takes a project in"), ({}, "is no vault")):
            together.write_state(first.config, {"begun": 1, "steps": steps})
            plan = self.plan(also_closed=[os.path.join(self.closed, "vault")], more="[take_in]\nvault = \"../old store/vault\"\n")
            self.assertEqual(plan.text, first.text)
            with mock.patch.object(together.lib(), "refuse", side_effect=SystemExit) as refused, mock.patch.object(together, "release_refusals", lambda r: []), \
                    mock.patch.dict(os.environ), self.assertRaises(SystemExit):
                together.put_together([plan.path, "--dry-run"], out=lambda *a: None)
            self.assertIn(words, refused.call_args.args[0])
        with open(kept, "wb") as h:                      # one that did not name it closed either
            h.write(self.plan().raw)
        plan = self.plan(more="[take_in]\nvault = \"../old store/vault\"\n")
        os.makedirs(os.path.dirname(plan.toml), exist_ok=True)
        for text, words in ((self.plan().text, "add \"%s\" to [reach] closed" % plan.older()), (plan.text, "is no vault")):
            with open(plan.toml, "w") as h:
                h.write(text)
            plan = self.plan(more="[take_in]\nvault = \"../old store/vault\"\n")
            with mock.patch.object(together.lib(), "refuse", side_effect=SystemExit) as refused, mock.patch.object(together, "release_refusals", lambda r: []), \
                    mock.patch.dict(os.environ), self.assertRaises(SystemExit):
                together.put_together([plan.path, "--dry-run"], out=lambda *a: None)
            self.assertIn(words, refused.call_args.args[0])

    def test_a_vault_named_wrong_is_named_right_before_it_is_taken_in(self):
        import takein
        for n in ("a", "b"):
            os.makedirs(os.path.join(self.closed, n))
        names = {n: "[take_in]\nvault = \"../old store/%s\"\n" % n for n in "ab"}
        first = self.plan(more=names["a"])
        kept = os.path.join(together.folder(first.config), "plan.toml")
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        with open(kept, "wb") as h:
            h.write(first.raw)
        together.write_state(first.config, {"begun": 1, "steps": {}, "take_in": together.to_take(first)})
        begun = mock.Mock(side_effect=together.Wrong("stop"))
        for more, joined, has, words in ((names["b"], "f" * 40, False, "names another now"), (names["b"], "f" * 40, True, None), ("", None, False, None)):
            with self.subTest(more=more, has=has):
                plan = self.plan(more=more)
                with mock.patch.object(together.lib(), "refuse", side_effect=SystemExit) as refused, mock.patch.object(together, "release_refusals", lambda r: []), \
                        mock.patch.object(together, "older_refusals", lambda p: []), mock.patch.object(together, "write_toml", begun), mock.patch.object(
                        together, "source_refusals", lambda *a: []), mock.patch.object(takein, "_joined", lambda v: joined), \
                        mock.patch.object(takein, "has", lambda v, s: has), mock.patch.dict(os.environ), self.assertRaises((SystemExit, together.lib().Failed)):
                    together.put_together([plan.path, "--yes"], out=lambda *a: None)
                self.assertEqual(together.read_state(plan.config)["take_in"], together.to_take(first if words else plan))
                if words:
                    self.assertIn(words, refused.call_args.args[0])

    def test_what_the_installer_refuses_is_said_first(self):
        settings = os.path.join(self.tmp, "managed.json")
        with open(settings, "w") as h:
            h.write(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"command": "python3 /elsewhere/dispatch.py"}]}]}}))
        plan = self.plan(more="managed_settings = '%s'\nsystem_python = '/nowhere/python3'\n" % settings)
        said = " ".join(self.refusals(plan))
        self.assertIn("the fence needs Python 3.11 or newer, and /nowhere/python3 is not", said)
        self.assertIn("this machine's fence runs /elsewhere/dispatch.py", said)
        for more, words in (("seal_bin = '/usr/local/sbin/seal'", "must start with fleet-seal"),
                            ("[settings.fence]\ntimeout_seconds = 30", "fence.timeout_seconds must be under"), ("seal_bin = '/usr/local/sbin/fleet-seal-pelts'", "pelts's seal command is")):
            plan = self.plan(more=more + "\n")
            with mock.patch.object(reach, "others", lambda c: [("pelts", {"root": "/srv/pelts", "seal_bin": "/usr/local/sbin/fleet-seal-pelts"})]):
                self.assertIn(words, " ".join(self.refusals(plan)), plan.wrong)
        self.lib = os.path.join(self.tmp, "a b")
        self.assertIn("ops.dispatch_dir must be an absolute path", " ".join(self.refusals(self.plan())))

    def test_a_hook_changed_since_is_installed_again(self):
        import fleetkit
        config, ran = self.config(), []
        config.kit_release = "v2.9.0"
        with mock.patch.object(together, "run", lambda *a, **k: ran.append(a)), \
                mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)):
            for wrong, times in (("a hook is not v2.9.0's", 1), (None, 1)):
                with mock.patch.object(together, "not_installed", lambda *a: wrong):
                    together.install(config, "v2.9.0", True)
                self.assertEqual(len(ran), times)

    def test_a_newer_release_installed_since_stays(self):
        import fleetkit
        config, ran = self.config(), []
        config.kit_release = "v2.9.1"
        with mock.patch.object(together, "run", lambda *a, **k: ran.append(a[0])), \
                mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)):
            for wrong, times in ((None, 0), ("a hook is not", 1)):
                with mock.patch.object(together, "not_installed", lambda c, release: self.assertEqual(release, "v2.9.1") or wrong):
                    together.install(config, "v2.9.0", True)
                self.assertEqual([r[4] for r in ran], ["v2.9.1"] * times)

    def test_a_kind_that_is_not_words(self):
        for more, rooms, words in (("[folders]\nfactory = 5\n", None, "folders.factory"), ("[models]\nrooms = 5\n", None, "models.rooms"),
                                   ("", '[rooms.shop]\nenv = ["a"]\n[rooms.dock]\n', "rooms.shop.env"), ("[sessions]\nprefix = 1\n", None, "sessions.prefix")):
            plan = self.plan(more=more, **({"rooms": rooms} if rooms else {}))
            self.assertIn(words + " is words in quotes", " ".join(plan.wrong))

    def test_a_room_in_conda_s_own_environment(self):
        self.assertIn("rooms.shop.env is conda's own", " ".join(self.plan(rooms='[rooms.shop]\nenv = "base"\n[rooms.dock]\n').wrong))

    def test_the_machine_s_settings_are_an_older_factory_s_too(self):
        """Its `factory verify` reads the one file of the machine back word for word: a new factory beside it changes none of it."""
        import fleetkit
        self.assertNotIn("factory put-together", json.dumps(fleetkit.managed_settings(self.config())))

    def test_a_first_install_is_recorded_once_and_when_it_is_read_back(self):
        import fleetkit
        config = self.config()
        config.kit_release = "v2.9.0"
        os.makedirs(os.path.dirname(fleetkit.applied_path(config)), exist_ok=True)
        fleetkit.write_json(fleetkit.applied_path(config), {"release": "v2.9.0", "pending": True, "releases": ["v2.9.0"]})
        fleetkit.backfill(config)
        self.assertFalse(os.path.exists(fleetkit.installs_path(config)))
        with contextlib.redirect_stdout(io.StringIO()):
            fleetkit.record_install(config)
        fleetkit.backfill(config)
        with open(fleetkit.installs_path(config)) as h:
            self.assertEqual(len(h.read().splitlines()), 1)

    def test_a_file_where_a_folder_must_go(self):
        self.assertNotIn("cannot be made", " ".join(self.refusals(self.plan())))
        for name, what in (("shop", "the folder of shop"), ("vault", "the vault"), ("mail", "the mail"), ("_tools", "the tools folder"), ("factory", "the factory folder")):
            path = os.path.join(self.root, name)
            open(path, "w").close()
            self.assertIn("%s cannot be made: %s is there and is no folder" % (what, path), " ".join(self.refusals(self.plan())))
            os.remove(path)

    def test_a_folder_with_settings_of_its_own(self):
        for name in ("settings.json", "settings.local.json", "agents/review.md", "skills/send-mail/SKILL.md"):
            page = os.path.join(self.root, "shop", ".claude", name)
            os.makedirs(os.path.dirname(page), exist_ok=True)
            open(page, "w").close()
            self.assertIn("files of its own where the kit writes or reads its own, %s: move" % page, " ".join(self.refusals(self.plan())))
            os.remove(page)
        page = os.path.join(self.root, "shop", ".claude", "agents", "mine.md")
        open(page, "w").close()
        self.assertNotIn("of its own where", " ".join(self.refusals(self.plan())), "one of another name is theirs")

    def test_what_came_with_a_clone_in_the_room_s_folder(self):
        config = self.config()
        together.step_folders(config)
        for name in ("agents/review.md", "settings.local.json"):
            page = os.path.join(self.root, "shop", ".claude", name)
            os.makedirs(os.path.dirname(page), exist_ok=True)
            open(page, "w").close()
            with self.assertRaisesRegex(together.Wrong, "not the kit's.*" + os.path.basename(name)):
                together.step_agents(config)
            os.remove(page)
        together.step_agents(config)
        mine = os.path.join(config.at_root(config.agents["millwright"]["dir"]), ".claude", "settings.local.json")
        open(mine, "w").close()                  # what Claude Code keeps of the owner's "don't ask again" while the list goes on
        together.step_agents(config)

    def test_the_factory_folder_is_one_in_the_root(self):
        for given, wrong in (("ops/factory", True), ("../fac", True), (".", True), ("ops", False)):
            plan = self.plan(more="[folders]\nfactory = '%s'\n" % given)
            self.assertEqual("folders.factory is one folder" in " ".join(plan.wrong), wrong, given)

    def test_a_closed_path_above_a_part_of_the_factory(self):
        import factory_config
        text = '[project]\nname = "T"\nroot = "."\ndata_dir = "in/data"\n[owner]\nname = "O"\n[layout]\nvault = "vault"\ncorrespondence = "mail"\n[agents.shop]\ntype = "room"\ndir = "shop"\nalso_dirs = ["x/extra"]\n' \
            '[spaces.store]\nroom = "shop"\n[reach]\nclosed = ["%s"]\n'
        import tomllib
        for closed, wrong in (("x", True), ("in", True), ("shop/store", True), ("_copies", True), ("shop/old", False)):
            try:
                factory_config.Config(tomllib.loads(text % closed), os.path.join(self.root, "factory.toml"))
                self.assertFalse(wrong, closed)
            except factory_config.ConfigError as problem:
                self.assertTrue(wrong and "nothing could work" in str(problem), problem)

    def test_a_folder_in_another_factory_s_data(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\ndata_dir = "%s"\n' % os.path.dirname(self.root))
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
        self.assertIn("the folder, %s, is in the folder of another factory" % self.root, " ".join(self.refusals(self.plan())))

    def test_a_port_there_is_not(self):
        for port in (0, 70000):
            self.assertIn("from 1 to 65535", " ".join(self.plan(more="[ports]\nmonitor = %s\n" % port).wrong), port)

    def test_a_key_that_would_close_nothing(self):
        import tomllib
        text = '[project]\nname = "T"\nroot = "."\n[owner]\nname = "O"\n[layout]\nvault = "vault"\ncorrespondence = "mail"\n'
        for more, wrong in (('[reach]\npaths = ["/srv/old"]\n', True), ('[closed]\npaths = ["/srv/old"]\n', True), ('[reach]\nclosed = ["/srv/old"]\n', False)):
            with self.subTest(more=more):
                try:
                    self.assertEqual(factory_config.Config(tomllib.loads(text + more), os.path.join(self.root, "factory.toml")).closed, ["/srv/old"])
                    self.assertFalse(wrong)
                except factory_config.ConfigError as problem:
                    self.assertTrue(wrong and "nothing else is read" in str(problem), problem)

    def test_a_closed_path_is_read_from_the_plan_s_folder(self):
        path = self.plan().path
        with open(path) as h:
            text = h.read().replace('name = "Toyworks"', 'name = "Toyworks"\nroot = "work/toyworks"').replace('test = "true"', 'test = "true"\nfrom = "../old-store"')
        with open(path, "w") as h:
            h.write(re.sub(r"(?m)^paths = .*", 'paths = ["../old-store", "~/older"]', text))
        plan = together.Plan(path)
        self.assertEqual(plan.wrong, [])
        self.assertEqual(plan.config.closed, [plan.sources()["store"], os.path.expanduser("~/older")])

    def test_another_kit_s_factory_found_first(self):
        import own_factory
        with mock.patch.object(own_factory, "problem", lambda kit_bin: "it finds another"):
            self.assertIn("it finds another", self.refusals(self.plan()))

    def test_a_folder_that_has_another_factory_s_in_it(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\ndata_dir = "%s/data/b"\n' % self.tmp)
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
        plan = self.plan(more="[settings.project]\ndata_dir = '%s/data'\n" % self.tmp)
        self.assertIn("the data folder, %s/data, has the folder of another factory, other in it" % self.tmp, self.refusals(plan))

    def test_a_release_from_before_this(self):
        import fleetkit
        old = lambda *a: mock.Mock(returncode=1 if "cat-file" in a else 0, stdout="")       # noqa: E731
        with mock.patch.object(fleetkit, "git_ok", old):
            self.assertIn("from before", " ".join(together.release_refusals("v2.21.10")))

    def test_a_project_under_way(self):
        """K3: the older factory's vault, read once before anything is written, closed to every agent, and kept for the list's own step."""
        for said, wrong in (("vault = 3", "take_in.vault is"), ("plan = 'x'", "take_in.plan is nothing"), ("", "names no vault"), ("vault = 'v'\nphases = {a = 2}", "[take_in.phases] is a table")):
            self.assertIn(wrong, " ".join(self.plan(more="[take_in]\n%s\n" % said).wrong))
        plan = self.plan(more="[take_in]\nvault = \"../old store/vault\"\n")
        older = os.path.join(self.closed, "vault")
        self.assertEqual((plan.wrong, plan.older()), ([], older))
        self.assertIn(older, plan.config.closed)
        self.assertIn("[take_in]: %s is no vault" % older, " ".join(self.refusals(plan)))
        together.write_toml(plan)
        do = dict(together.parts(plan, plan.config, True, print))
        begin = next(f for what, f in do.items() if f.__name__ == "begin")
        begin()
        self.assertEqual(together.read_state(plan.config)["take_in"], {"vault": older, "phases": {}})
        with self.assertRaisesRegex(together.Wrong, "no board record yet"):
            together.step_intake(plan.config)
        names = [n for n, _, _ in together.STEPS]
        self.assertLess(names.index("intake"), names.index("suites"))
        self.assertLess(names.index("reach"), names.index("suites"), "no suite runs before its files are looked at")

    def test_the_tools_folder_in_a_room_and_a_space_behind_a_link(self):
        for rooms in ('[rooms.shop]\n[rooms.dock]\n[folders]\ntools = "shop/_tools"\n', '[rooms.shop]\n[rooms.dock]\ndir = "_tools"\n'):
            self.assertIn("overlaps", " ".join(self.refusals(self.plan(rooms=rooms))))
        there = os.path.join(self.tmp, "there")
        together.subprocess.run(["git", "init", "-q", "-b", "main", there], check=True)
        together.empty_commit(self.config(), there, "x")
        os.makedirs(os.path.join(self.root, "shop"))
        os.symlink(there, os.path.join(self.root, "shop", "store"))
        self.assertIn("is a link", " ".join(self.refusals(self.plan())))

    def test_a_tracker_where_the_kit_has_none(self):
        with mock.patch.object(together, "has_tracker", lambda: False):
            self.assertIn("[tracker]: this release of the kit has no tracker", self.plan(more='[tracker]\nadapter = "x"\n').wrong)

    def test_the_mcp_server_has_what_it_starts_with(self):
        config = self.config(more="[ports]\nmcp = 9472\n")
        together.mcp_secret(config)
        path = config.at_root(config.mcp["secret_file"])
        with open(path) as h:
            said = h.read()
        self.assertRegex(said, r"^FACTORY_MCP_SECRET=[\w-]{24,}\n$")
        self.assertEqual((os.stat(path).st_mode & 0o777, os.stat(os.path.dirname(path)).st_mode & 0o777), (0o600, 0o700))
        together.mcp_secret(config)
        with open(path) as h:
            self.assertEqual(h.read(), said, "made once")
        off = self.config()
        os.remove(path)
        together.mcp_secret(off)
        self.assertFalse(os.path.exists(path))
        python = os.path.join(self.tmp, "python")
        for code, said in ((1, True), (0, False)):
            with open(python, "w") as h:
                h.write("#!/bin/sh\nexit %d\n" % code)
            os.chmod(python, 0o755)
            got = self.refusals(self.plan(more='[ports]\nmcp = 9472\n[settings.mcp]\npython = "%s"\n' % python))
            self.assertEqual(any("needs the Python package mcp" in w for w in got), said, got)
        os.makedirs(os.path.join(self.tmp, "mcp"))              # a folder of that name where the owner types it is not the package
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp)
        with open(python, "w") as h:
            h.write("#!/bin/sh\n[ -d mcp ]\n")
        got = self.refusals(self.plan(more='[ports]\nmcp = 9472\n[settings.mcp]\npython = "%s"\n' % python))
        self.assertIn("needs the Python package mcp", " ".join(got))

    def test_a_release_this_kit_installs(self):
        self.assertIn("this kit installs no release named v2.0.0.1", self.refusals(self.plan(release="v2.0.0.1")))

    def test_a_port_another_factory_s_server_has(self):
        for table in ("[mcp]\nport = 9472\n", "[mailroom]\nport = 9472\n"):
            other = os.path.join(self.tmp, "other")
            os.makedirs(other, exist_ok=True)
            with open(os.path.join(other, "factory.toml"), "w") as h:
                h.write('[project]\nname = "Other"\nroot = "."\n' + table)
            with open(os.path.join(self.lib, "factories.json"), "w") as h:
                json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
            self.assertIn("port 9472 is another factory's, other", self.refusals(self.plan(more="[ports]\nmcp = 9472\n")))
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\n[mcp]\nport = 9472\nenabled = false\n')
        self.assertNotIn(9472, together.closed_ports(self.config()))

    def test_where_a_space_is_cloned_from(self):
        def source(text):
            return self.plan(spaces='[spaces.store]\nroom = "shop"\nfrom = "%s"\n' % text)
        for text, whole in (("~/a/b", os.path.expanduser("~/a/b")), ("../old/shop", os.path.join(self.tmp, "old", "shop")),
                            ("file:///srv/x", "/srv/x"), ("file:///srv/my%20store/r.git", "/srv/my store/r.git"), ("git@example.invalid:me/x.git", "git@example.invalid:me/x.git"),
                            ("https://example.invalid/x.git", "https://example.invalid/x.git"), ("host:x", "host:x")):
            self.assertEqual(source(text).sources(), {"store": whole})
        self.assertIn("nothing can be cloned from", " ".join(self.refusals(source("../nowhere"))))
        there = os.path.join(self.closed, "shop")
        T = together.subprocess.run
        T(["git", "init", "-q", "-b", "older", there], check=True)
        together.git_as(self.config(), there, "commit", "-q", "--allow-empty", "-m", "x")
        self.assertIn("has no branch main", " ".join(self.refusals(source("../old store/shop"))))
        T(["git", "-C", there, "branch", "-m", "main"], check=True)
        plan = source("../old store/shop")
        self.assertNotIn("the space store:", " ".join(self.refusals(plan)))
        together.make_spaces(plan.config, plan.sources())
        self.assertEqual(T(["git", "-C", os.path.join(self.root, "shop", "store"), "remote"], capture_output=True, text=True).stdout, "",
                         "no way back to a closed path")

    def test_where_a_space_is_cloned_from_mended_on_a_run_again(self):
        def again(text):
            """The plan as `text` has it, begun before with the first one."""
            path = self.plan(spaces='[spaces.store]\nroom = "shop"\n%s' % text).path
            with mock.patch.object(together.lib(), "refuse", side_effect=SystemExit) as refused, \
                    mock.patch.object(together, "release_refusals", lambda r: []), mock.patch.dict(os.environ):
                try:
                    together.put_together([path, "--dry-run"], out=lambda *a: None)
                except SystemExit:
                    return refused.call_args.args[0]
            return ""
        first = self.plan(spaces='[spaces.store]\nroom = "shop"\nfrom = "../nowhere"\n')
        os.makedirs(together.folder(first.config))
        with open(os.path.join(together.folder(first.config), "plan.toml"), "wb") as h:
            h.write(first.raw)
        together.write_toml(first)
        there = os.path.join(self.tmp, "elsewhere")
        together.subprocess.run(["git", "init", "-q", "-b", "older", there], check=True)
        together.git_as(first.config, there, "commit", "-q", "--allow-empty", "-m", "x")
        self.assertIn("has no branch main", again('from = "%s"\n' % there))
        with open(first.toml) as h:
            text = h.read()
        with open(first.toml, "w") as h:                    # what the refusal says to do: the settings are factory.toml's now
            h.write(text.replace("[spaces.store]", '[spaces.store]\nbranch = "older"'))
        self.assertEqual(again('from = "%s"\n' % there), "")
        config = factory_config.load(first.toml)
        together.make_spaces(config, {})                    # made without it: a `from` that comes now does nothing
        self.assertIn("its repository is made already", again('from = "%s"\n' % there))
        self.assertEqual(again('from = "../nowhere"\n'), "")
        self.assertEqual(again(""), "")

    def test_a_tracker_brings_the_desk_where_the_kit_has_one(self):
        with mock.patch.object(factory_config, "TYPES", factory_config.TYPES + ("desk",)), mock.patch.object(together, "has_tracker", lambda: True):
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

    def test_a_step_nobody_waits_for_any_more_is_told(self):
        import fleetagent
        config = self.config()
        os.makedirs(os.path.join(config.correspondence, "issues"))
        with mock.patch.object(together, "STEPS", (("one", "", lambda c: ["ok"]), ("two", "", lambda c: ["ok"]))), \
                mock.patch.object(fleetagent, "poke") as poked:
            for name, asked_at, told in (("one", 1000.0, 0), ("two", 1000.0, 0), ("one", 100.0, 1)):
                together.write_state(config, {"begun": 1, "asked": name, "asked_at": asked_at, "steps": {"one": {"t": 1}} if name == "two" else {}})
                together.work(config, now=1001.0)
                self.assertEqual(poked.call_count, told, name)
        self.assertEqual(poked.call_args.args[1], "millwright")
        self.assertIn("step-one", poked.call_args.args[3])

    def test_a_letter_that_could_not_be_written_is_written_later(self):
        import fleetagent
        import lookout
        config = self.config()
        together.first_folders(config)
        together.write_state(config, {"begun": 1})
        with mock.patch.object(fleetagent, "file_letter", mock.Mock(side_effect=OSError(28, "full"))), contextlib.redirect_stderr(io.StringIO()):
            together.tell(config, "put-together-done", "The factory is put together", "x")
            self.assertIn("could not be told yet", together.tell_millwright(config, "environments", None))
        look = lambda: lookout.look(config, spawn=lambda c, kind: None, start=lambda: None, sessions={"toyworks-millwright"})        # noqa: E731
        self.assertIn("a letter that could not be written is there now", " ".join(look()))
        self.assertIn("-step-environments", together.owed(config), "and the millwright is told of its own")
        self.assertEqual(len([n for n in os.listdir(os.path.join(config.correspondence, config.owner_mailbox)) if "put-together" in n]), 1)

    def test_a_list_that_lies_still_is_gone_on_with(self):
        """The millwright's session is up, and its turn ended between two steps: a limit, a fault, or it simply stopped."""
        import fleetagent
        import lookout
        import restarts
        config, lines = self.config(), []
        together.first_folders(config)
        together.write_state(config, {"begun": 1000.0, "steps": {"folders": {"t": 2000.0}}})
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(restarts, "keep_millwright", lambda *a: []).start()
        mock.patch.object(fleetagent, "poke", lambda *a, **k: lines.append(a[3]) or "poked toyworks-millwright").start()

        def look(t, up=("toyworks-millwright",)):
            lookout.look(config, now=t, spawn=lambda c, kind: None, start=lambda: None, sessions=set(up))
            return len(lines)
        owner = lambda: [n for n in os.listdir(os.path.join(config.correspondence, config.owner_mailbox)) if "still" in n]  # noqa: E731
        self.assertEqual([look(t) for t in (2060.0, 2800.0, 2960.0, 3020.0)], [0, 0, 1, 1])
        self.assertIn("go-on-agents", lines[0])
        self.assertEqual(owner(), [])
        self.assertEqual([look(t) for t in (6500.0, 6600.0, 6660.0)], [1, 2, 2])
        self.assertEqual(lines[0], lines[1], "one letter, its line typed again")
        self.assertEqual(len(owner()), 1)
        self.assertEqual([look(6600.0 + 3601 * n) for n in range(1, 12)][-1], together.REMINDERS)
        self.assertEqual(len(owner()), 1)
        together.write_state(config, {"begun": 1000.0, "steps": {"folders": {"t": 2000.0}, "agents": {"t": 90000.0}}})
        self.assertEqual([look(t) for t in (90060.0, 90960.0)], [together.REMINDERS, together.REMINDERS + 1], "it moved: a new spell")
        together.write_state(config, {"begun": 1000.0, "asked": "fences", "steps": {"folders": {"t": 2000.0}}})
        self.assertEqual(look(200000.0), together.REMINDERS + 1, "the kit's turn, not the millwright's")
        together.write_state(config, {"begun": 200000.0, "steps": {}})
        with mock.patch.object(restarts, "was_running", lambda c: {"agents": ["millwright"]}), mock.patch.object(restarts, "watcher_down", lambda *a: None):
            self.assertEqual(look(201000.0), together.REMINDERS + 2, "the owner typed factory up before the list was done")
        for wake in (lambda: look(300000.0, up=()), lambda: together.woken(config, 300000.0)):       # gone and back, or started by the owner's command
            together.write_state(config, {"begun": 200000.0, "steps": {}})
            wake()
            n, told = len(lines), len(owner())
            self.assertEqual([look(t) - n for t in (300060.0, 300960.0)], [0, 1], "counted from there")
            self.assertEqual(len(owner()), told, "and the owner is not told of a millwright who just came")

    def test_a_list_that_lies_still_while_nothing_can_be_typed(self):
        """A permission prompt, or half a line in the millwright's input box: the reminder stays owed, and the owner hears of it all the same."""
        import fleetagent
        import lookout
        import restarts
        for watched in (None, {"agents": ["millwright"]}):
            config = self.config()
            together.first_folders(config)
            together.write_state(config, {"begun": 1000.0})
            for n in os.listdir(os.path.join(config.correspondence, config.owner_mailbox)):
                os.remove(os.path.join(config.correspondence, config.owner_mailbox, n))
            with open(os.path.join(together.folder(config), "step-one.md"), "w") as h:
                h.write("x")
            together.owe(config, h.name)          # an earlier letter that did not go in
            with mock.patch.object(restarts, "keep_millwright", lambda *a: []), mock.patch.object(restarts, "was_running", lambda c: watched), \
                    mock.patch.object(restarts, "watcher_down", lambda *a: None), \
                    mock.patch.object(fleetagent, "poke", lambda *a, **k: "poke owed to millwright (busy)"):
                for t in range(1060, 8000, 300):
                    lookout.look(config, now=float(t), spawn=lambda c, kind: None, start=lambda: None, sessions={"toyworks-millwright"})
            told = [n for n in os.listdir(os.path.join(config.correspondence, config.owner_mailbox)) if "still" in n]
            self.assertEqual(len(told), 1, watched)
            self.assertEqual("-go-on-" in together.owed(config), watched is not None, "the watcher tells of the others")
            os.remove(together.still_path(config))

    def test_the_owner_s_command_counts_a_list_that_lay_still_anew(self):
        import repair
        import restarts
        config = self.config()
        together.write_state(config, {"begun": 1000.0})
        repair.write_json(together.still_path(config), {"since": 1000.0, "n": together.REMINDERS, "t": 1000.0})
        with mock.patch.object(restarts, "factory_up", lambda *a, **k: (0, "")), mock.patch.object(restarts, "undo_down_of_all", lambda *a: None):
            together.start_millwright(config, "")
        self.assertNotIn("n", repair.read_json(together.still_path(config), None))

    def test_a_letter_about_a_repair_is_told_too(self):
        """No watcher runs before the owner's first start, and the millwright ended its turn to wait for that letter."""
        import fleetagent
        import lookout
        import repair
        import restarts
        for state, watched in (({"begun": 1}, True), ({"begun": 1, "ended": 2}, True), ({"begun": 1, "ended": 2}, False)):
            config, lines = self.config(), []
            on = mock.patch.object(restarts, "watcher_on", lambda c: watched)
            on.start()
            self.addCleanup(on.stop)
            together.write_state(config, state)
            with mock.patch.object(fleetagent, "poke", lambda *a, **k: "poke owed to millwright (busy)"):
                path = repair.tell_millwright(config, "repair-p1-applied", "Repair p1 is applied", "x")
            look = lambda: lookout.look(config, spawn=lambda c, kind: None, start=lambda: None, sessions={"toyworks-millwright"})        # noqa: E731
            with mock.patch.object(fleetagent, "poke", lambda *a, **k: lines.append(a[3]) or "poked toyworks-millwright"):
                with mock.patch.object(together, "held_by_usage", lambda c, now: True):
                    look()
                    self.assertEqual(lines, [], "the usage gate is shut")
                for _ in range(2):
                    look()
                self.assertEqual(lines, [path])
                restarts.repair.write_json(restarts.running_path(config), {"agents": []})             # it has run: the watcher tells it
                repair.tell_millwright(config, "repair-p2-applied", "Repair p2 is applied", "x")
            self.assertEqual(lines, [path])
            os.remove(restarts.running_path(config))

    def test_a_step_that_passed_waits_for_one_before_it_that_fails_now(self):
        config, names = self.config(), [n for n, _, _ in together.STEPS]
        together.write_state(config, {"begun": 1, "steps": dict({n: {"t": 1, "said": ["x"]} for n in names[:4]}, **{names[0]: {"wrong": "y", "failed": 1}})})
        with self.assertRaisesRegex(together.lib().Refused, "%s comes after %s, which has not passed" % (names[2], names[0])):
            together.ask_step(config, names[2], wait=0)
        self.assertNotIn("asked", together.read_state(config))
        together.ask_step(config, names[0], wait=0)
        self.assertEqual(together.read_state(config)["asked"], names[0])

    def test_the_suites_are_run_again_once_the_list_is_done(self):
        config = self.config()
        together.write_state(config, {"begun": 1, "ended": 2, "steps": {n: {"t": 1, "said": ["x"]} for n, _, _ in together.STEPS}})
        for name in ("next", "monitor"):
            with self.assertRaisesRegex(together.lib().Refused, "the list is done.*factory step suites"):
                together.ask_step(config, name, wait=0)
        together.ask_step(config, "suites", wait=0)
        self.assertEqual(together.read_state(config)["asked"], "suites")

    def test_a_step_asked_for_after_the_owner_s_down(self):
        import restarts
        config = self.config()
        together.write_state(config, {"begun": 1})
        with mock.patch.object(restarts, "stopped", lambda c, name=restarts.EVERYONE: name == restarts.EVERYONE), \
                self.assertRaisesRegex(together.lib().Refused, "with the same plan, `factory put-together`"):
            together.ask_step(config, "next", wait=0)
        self.assertNotIn("asked", together.read_state(config))

    def test_the_timer_waits_while_the_millwright_is_started(self):
        import restarts
        config, got = self.config(), []

        def up(c, args, env=None):
            for kind in ("lookout", "restarts"):
                with restarts.worker(c, kind) as free:
                    got.append(free)
            return 0, ""
        with mock.patch.object(restarts, "factory_up", up):
            together.start_millwright(config, restarts.asked(config))
        self.assertEqual(got, [False, False])

    def test_what_is_asked_between_the_list_and_the_first_start_is_done(self):
        import lookout
        import restarts
        config, begun = self.config(), []
        together.write_state(config, {"begun": 1, "ended": 2})
        with mock.patch.object(restarts, "pending", lambda c, now=None: ["restarts"]):
            lookout.look(config, spawn=lambda c, kind: begun.append(kind), start=lambda: self.fail("no watcher yet"), sessions={"toyworks-millwright"})
        self.assertEqual(begun, ["restarts"])

    def test_a_line_that_did_not_go_in_is_typed_again(self):
        import fleetagent
        config = self.config()
        together.write_state(config, {"begun": 1})
        with mock.patch.object(fleetagent, "poke", lambda *a, **k: "poke owed to millwright (not running)"):
            self.assertIn("not told yet", together.tell_millwright(config, "folders", None))
        self.assertIn("-factory-", os.path.basename(together.owed(config)), "the kit's letter, not the owner's")
        lines = []
        with mock.patch.object(fleetagent, "poke", lambda *a, **k: lines.append(a[3]) or "poked toyworks-millwright"):
            for _ in range(2):                           # the timer, a minute later, and the next
                import lookout
                lookout.look(config, spawn=lambda c, kind: None, start=lambda: None, sessions={"toyworks-millwright"})
        self.assertEqual(len(lines), 1)
        self.assertIn("step-folders", lines[0])
        import restarts
        with mock.patch.object(restarts, "factory_up", lambda c, args, env=None: (3, "")), \
                mock.patch.object(fleetagent, "poke", lambda *a, **k: "poke owed to millwright (busy)"):
            together.start_millwright(config, restarts.asked(config))
        self.assertIn("put-together", together.owed(config), "the owner's command, with the millwright up and busy")

    def test_a_server_that_answers_nothing_is_not_up(self):
        import factory_up_settings
        import fleetagent
        import restarts
        config = self.config(more="[ports]\nmcp = 9472\n")
        with mock.patch.object(fleetagent, "tmux_sessions", lambda: {config.mcp["tmux_session"]}), \
                mock.patch.object(factory_up_settings, "listening", lambda c: False), \
                mock.patch.object(restarts, "restart_mcp", lambda c, marks: "nothing answers"):
            for _ in range(2):
                with self.assertRaisesRegex(together.Wrong, "nothing answers"):
                    together.step_mcp(config)

    def test_a_clone_of_one_that_borrows_objects(self):
        first, there = os.path.join(self.closed, "first"), os.path.join(self.closed, "there")
        config, run = self.config(), together.subprocess.run
        run(["git", "init", "-q", "-b", "main", first], check=True)
        together.empty_commit(config, first, "x")
        run(["git", "clone", "-q", "-s", first, there], check=True)
        together.make_spaces(config, {"store": there})
        store = config.spaces["store"]["dir"]
        self.assertFalse(os.path.exists(os.path.join(store, ".git", "objects", "info", "alternates")))
        self.assertEqual(run(["git", "-C", store, "fsck"], capture_output=True).returncode, 0)

    def test_an_owner_whose_git_is_set_otherwise(self):
        """A template with hooks in it (pre-commit init-templatedir), and another name for the remote a clone has."""
        there, home = os.path.join(self.closed, "there"), os.path.join(self.tmp, "gitconfig")
        os.makedirs(os.path.join(self.tmp, "template", "hooks"))
        open(os.path.join(self.tmp, "template", "hooks", "pre-commit"), "w").close()
        with open(home, "w") as h:
            h.write("[init]\n\ttemplateDir = %s\n[clone]\n\tdefaultRemoteName = upstream\n" % os.path.join(self.tmp, "template"))
        together.subprocess.run(["git", "init", "-q", "-b", "main", there], check=True)
        config = self.config(spaces='[spaces.store]\nroom = "shop"\n[spaces.pier]\nroom = "shop"\n')
        together.empty_commit(config, there, "x")
        with mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=home):
            together.make_spaces(config, {"store": there})
        for name in ("store", "pier"):
            folder = config.spaces[name]["dir"]
            self.assertFalse(os.path.exists(os.path.join(folder, ".git", "hooks", "pre-commit")), name)
            self.assertEqual(together.subprocess.run(["git", "-C", folder, "remote"], capture_output=True, text=True).stdout, "")

    def test_a_folder_of_the_owner_s_beside_a_clone_stays(self):
        theirs = os.path.join(self.root, "shop", "store.part")
        os.makedirs(theirs)
        there = os.path.join(self.tmp, "there")
        config = self.config()
        together.subprocess.run(["git", "init", "-q", "-b", "main", there], check=True)
        together.empty_commit(config, there, "x")
        together.make_spaces(config, {"store": there})
        self.assertTrue(os.path.isdir(theirs) and os.path.isdir(os.path.join(self.root, "shop", "store", ".git")))

    def test_a_clone_that_stops_on_its_way_into_the_room_is_made_again(self):
        there, store = os.path.join(self.tmp, "there"), os.path.join(self.root, "shop", "store")
        config = self.config()
        together.subprocess.run(["git", "init", "-q", "-b", "main", there], check=True)
        together.empty_commit(config, there, "x")

        def half(source, target):                      # the disk is full: what the move got to is there
            os.makedirs(os.path.join(target, ".git"))
            raise OSError(28, "No space left on device")
        with mock.patch.object(together.shutil, "move", half), self.assertRaises(OSError):
            together.make_spaces(config, {"store": there})
        self.assertEqual(os.listdir(os.path.dirname(store)), [])
        together.make_spaces(config, {"store": there})
        self.assertEqual(together.subprocess.run(["git", "-C", store, "log", "--oneline"], capture_output=True).returncode, 0)
        self.assertEqual(os.listdir(os.path.dirname(store)), ["store"])

    def environments(self, config, made, built):
        """step_environments with a stand-in for factory-up (made: {room: what its making ends with}) and for `versions.py built`."""
        import restarts
        self.ran = ran = []
        with mock.patch.object(restarts, "factory_up", lambda c, args, env=None, seconds=None: ran.append((args, seconds)) or made.get(args[-1], (0, ""))), \
                mock.patch.object(together.subprocess, "run", lambda args, **k: mock.Mock(returncode=0 if args[-1] in built else 1, stdout="")):
            try:
                return together.step_environments(config)
            except together.Wrong as problem:
                return str(problem)

    def test_each_room_s_environment_is_made_and_read_back(self):
        import fleetagent
        import restarts
        config = self.config(rooms='[rooms.shop]\n[rooms.dock]\nenv = "mine"\n')
        elsewhere = os.path.join(self.tmp, "miniforge", "mine")
        gone = []
        with mock.patch.object(fleetagent, "conda_folders", lambda: {"mine": elsewhere}), mock.patch.object(restarts, "no_conda", lambda: None), \
                mock.patch.object(restarts, "named_environment", lambda env: gone[0] if gone else None):
            self.assertIn("environment of dock is not whole", self.environments(config, {}, ("shop",)))
            os.makedirs(os.path.join(elsewhere, "bin"))
            open(os.path.join(elsewhere, "bin", "python"), "w").close()
            self.assertIn("(shop)", self.environments(config, {}, ("shop",))[0], "one the owner named is where conda has it")
            self.assertEqual([a for a, _ in self.ran], [["envs", "--create", "shop"], ["envs", "--create", "dock"]])
            self.assertIn("environment of shop is not whole", self.environments(config, {}, ()))
            gone.append("mine: conda has none of that name")
            self.assertIn("dock: mine: conda has none of that name", self.environments(config, {}, ("shop",)), "as a start asks it")

    def test_the_first_room_has_the_time_of_all_that_lack_one(self):
        import versions
        config, has = self.config(), set()
        with mock.patch.object(versions, "has_its_own", lambda c, s: s in has):
            self.environments(config, {}, ("shop", "dock"))
            self.assertEqual([s for _, s in self.ran], [4 * versions.BUILD_SECONDS] * 2, "as long as versions.py gives a Python, and its libraries")
            has.add("shop")
            self.environments(config, {}, ("shop", "dock"))
            self.assertEqual([s for _, s in self.ran], [2 * versions.BUILD_SECONDS] * 2)

    def test_what_a_room_s_environment_failed_on_is_said(self):
        for built in ((), ("shop", "dock")):
            self.assertRegex(self.environments(self.config(), {"shop": (124, "did not end")}, built), "not whole: shop: did not end")

    def test_an_environment_two_folders_have_the_name_of(self):
        import fleetagent
        says = {"env": {"envs": ["/me/conda", "/me/conda/envs/dev", "/me/more/dev", "/me/old/dev"]}, "config": {"envs_dirs": ["/me/conda/envs", "/me/more"]}}
        with mock.patch.object(fleetagent.shutil, "which", lambda name: name), mock.patch.object(
                fleetagent.subprocess, "run", lambda args, **k: mock.Mock(stdout=json.dumps(says[args[1]]))):
            self.assertEqual(fleetagent.conda_folders(), {"conda": "/me/conda", "dev": "/me/conda/envs/dev"})
            says["config"] = []
            self.assertEqual(set(fleetagent.conda_folders()), {"conda", "dev"})

    def test_a_room_built_by_a_later_one_s_ask_is_whole(self):
        import restarts
        config, asked = self.config(), []

        def factory_up(c, args, env=None, seconds=None):
            asked.append(args[-1])
            return (1, "no network") if len(asked) == 1 else (0, "")
        with mock.patch.object(restarts, "factory_up", factory_up), mock.patch.object(together.subprocess, "run", lambda *a, **k: mock.Mock(returncode=0)):
            self.assertIn("(shop)", together.step_environments(config)[0])
        self.assertEqual(asked, ["shop", "dock", "shop"])

    def test_a_page_that_came_with_a_folder_loads_the_rules(self):
        import fleetagent
        config = self.config(spaces='[spaces.store]\nroom = "shop"\ndir = "shop"\ntest = "true"\n')
        page = os.path.join(self.root, "shop", "CLAUDE.md")
        os.makedirs(os.path.dirname(page))
        with open(page, "w") as h:
            h.write("# the shop\n")
        together.step_folders(config)
        said = together.step_agents(config)
        with open(page) as h:
            self.assertEqual(h.read(), fleetagent.import_line(config, "shop") + "\n\n# the shop\n")
        self.assertIn(page, " ".join(said))
        self.assertNotIn("put on top", " ".join(together.step_agents(config)))

    def test_a_page_that_is_a_link(self):
        import fleetagent
        config = self.config(spaces='[spaces.store]\nroom = "shop"\ndir = "shop"\ntest = "true"\n')
        room, line = os.path.join(self.root, "shop"), fleetagent.import_line(self.config(), "shop")
        page, own = os.path.join(room, "CLAUDE.md"), os.path.join(room, "AGENTS.md")
        os.makedirs(room)
        with open(own, "w") as h:
            h.write("# the shop\n")
        os.symlink("AGENTS.md", page)
        together.step_folders(config)
        together.step_agents(config)
        self.assertTrue(os.path.islink(page))
        with open(own) as h:
            self.assertEqual(h.read(), line + "\n\n# the shop\n")
        os.remove(page)
        with open(os.path.join(self.tmp, "mine.md"), "w") as h:
            h.write("# mine\n")
        os.symlink(os.path.join(self.tmp, "mine.md"), page)
        with self.assertRaisesRegex(together.Wrong, "a link out of the room"):
            together.step_agents(config)

    def test_a_repository_on_a_branch_with_no_commit_yet(self):
        config, run = self.config(), together.subprocess.run
        store = os.path.join(self.root, "shop", "store")
        run(["git", "init", "-q", "-b", "main", store], check=True)
        together.empty_commit(config, store, "x")
        run(["git", "-C", store, "checkout", "-q", "--orphan", "pages"], check=True)
        self.assertEqual(together.make_spaces(config, {}), [])
        self.assertNotEqual(run(["git", "-C", store, "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True).returncode, 0)

    def test_what_the_owner_staged_is_theirs_to_commit(self):
        config, run = self.config(), together.subprocess.run
        store = os.path.join(self.root, "shop", "store")
        run(["git", "init", "-q", "-b", "main", store], check=True)
        with open(os.path.join(store, "goods.txt"), "w") as h:
            h.write("3\n")
        run(["git", "-C", store, "add", "goods.txt"], check=True)
        together.make_spaces(config, {})
        said = lambda *a: run(["git", "-C", store] + list(a), capture_output=True, text=True).stdout       # noqa: E731
        self.assertEqual((said("ls-tree", "-r", "HEAD"), said("diff", "--cached", "--name-only")), ("", "goods.txt\n"))
        self.assertEqual(said("rev-list", "--count", "HEAD"), "1\n")

    def test_a_millwright_that_is_down_is_started_with_the_list(self):
        import lookout
        import restarts
        config = self.config()
        together.write_state(config, {"begun": 1})
        begun = []
        with mock.patch.object(restarts, "agent_down", lambda c, s, now: ("its session is gone", False)):
            lookout.look(config, spawn=lambda c, kind: begun.append(kind), start=lambda: self.fail("no watcher"), sessions=set())
            self.assertEqual(begun, ["restarts"])
            os.remove(restarts.at(config, "millwright.json"))
            with mock.patch("agentup.without", lambda sessions: {config.session("millwright")}), mock.patch.object(restarts, "ask") as asked:
                lookout.look(config, spawn=lambda c, kind: None, sessions={config.session("millwright")})
            self.assertEqual(asked.call_count, 1, "a session with only its shell left is no millwright at work")
            self.assertEqual([r["target"] for r in restarts.requests(config)], ["millwright"])
            self.assertEqual(restarts.go_on_prompt(config, "millwright"), together.JOB)
            self.assertNotEqual(restarts.go_on_prompt(config, "shop"), together.JOB)
            meter = config.at_root(config.gate["meter_file"])
            os.makedirs(os.path.dirname(meter), exist_ok=True)
            open(meter, "w").close()
            self.assertTrue(together.held_by_usage(config, 1.0), "a meter that is there is asked")
            os.remove(meter)

    def test_with_the_watcher_off_the_millwright_is_started_too(self):
        import lookout
        import restarts
        config = self.config(more="[settings.fresh]\nenabled = false\n[settings.watch]\nmail_enabled = false\nopen_enabled = false\n")
        self.assertFalse(restarts.watcher_on(config))
        together.write_state(config, {"begun": 1})
        with mock.patch.object(restarts, "agent_down", lambda c, s, now: ("its session is gone", False)):
            lookout.look(config, spawn=lambda c, kind: None, start=lambda: self.fail("no watcher"), sessions=set())
        self.assertEqual([r["target"] for r in restarts.requests(config)], ["millwright"])

    def test_a_whole_down_is_undone_by_the_owner_s_command_alone(self):
        import restarts
        config = self.config()
        launch = os.path.join(config.at_root(config.layout["tools_dir"]), "launch")
        os.makedirs(launch)

        def down(mark):
            for name in ("+all", "shop"):
                with open(os.path.join(launch, name + ".owner"), "w") as h:
                    h.write(mark + "\n")
        down("m1")
        marks = restarts.asked(config)
        with mock.patch.object(restarts, "factory_up", lambda c, args, env: (0, "")):
            together.start_millwright(config, marks)
            self.assertIsNone(restarts.no_start(config))
            self.assertIn("stopped shop", restarts.no_start(config, "shop"))
            down("m2")
            together.start_millwright(config, marks)
        self.assertIn("the owner stopped the factory", restarts.no_start(config), "one typed since stands")

    def test_nobody_else_is_started_while_the_list_goes_on(self):
        import repair
        import restarts
        config = self.config()
        with mock.patch.object(restarts, "agent_down", lambda c, s, now: ("its session is gone", False)), \
                mock.patch.object(restarts, "watcher_down", lambda *a: "it is down"):
            for target in ("shop", "vault", "watcher", "factory", "millwright"):
                together.write_state(config, {"begun": 1})
                r = {"id": "r1", "target": target, "why": "x", "by": "kit"}
                if target == "millwright":
                    self.assertEqual(restarts.judge(config, r, 1.0), "its session is gone")
                else:
                    with self.assertRaisesRegex(repair.Refused, "never started since it was put together"):
                        restarts.judge(config, r, 1.0)
                    together.write_state(config, {"begun": 1, "ended": 2})             # the list's end is no start of the owner's
                    with self.assertRaisesRegex(repair.Refused, "never started since it was put together"):
                        restarts.judge(config, r, 1.0)
                    if target == "shop":                 # no watcher, no record of its first start: nothing to go by
                        with mock.patch.object(restarts, "watcher_on", lambda c: False):
                            self.assertEqual(restarts.judge(config, r, 1.0), "its session is gone")

    def test_the_way_back_of_the_first_install(self):
        import wayback
        config, kit = self.config(), os.path.join(self.tmp, "a kit")
        together.first_folders(config)
        os.makedirs(kit)
        with open(os.path.join(kit, "a"), "w") as h:
            h.write("1")
        for words in (["init", "-q"], ["add", "a"], ["-c", "user.name=o", "-c", "user.email=o@example.invalid", "commit", "-qm", "a"]):
            together.run(["git", "-C", kit] + words)
        notes = os.path.join(config.vault_dir, "Not\u00e9s.md")               # the owner's, there before
        with open(notes, "w") as h:
            h.write("x")
        room = os.path.join(config.root, "shop")               # made with the space in it, before the install
        os.makedirs(os.path.join(room, "store"))
        folder = wayback.make_point(config, "v2.9.0", kit, [], [], [], lambda d: None, **self.first)[0]
        os.makedirs(os.path.join(room, ".claude"))
        open(os.path.join(room, "CLAUDE.md"), "w").close()
        work, page = (os.path.join(config.root, *p) for p in (("dock", "pier", "a.py"), ("vault", "New.md")))
        for path in (work, page):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("x")
        together.git_as(config, config.vault_dir, "add", "New.md", notes)
        together.git_as(config, config.vault_dir, "commit", "-qm", "a page")
        with self.assertRaisesRegex(RuntimeError, "the vault's files at 0000"):          # a commit that is gone is not an empty one
            wayback.restore(dict(wayback.read_point(folder), vault_head="0" * 40), folder, out=lambda *a: None)
        self.assertTrue(os.path.isdir(folder), "and the point is kept")
        wayback.restore(wayback.read_point(folder), folder, out=lambda *a: None)
        self.assertTrue(os.path.isfile(work), "a room is not the install's to take away")
        self.assertEqual(sorted(os.listdir(room)), [".claude", "CLAUDE.md", "store"])
        self.assertFalse(os.path.exists(page))
        self.assertTrue(os.path.isfile(notes), "nor is what was in the vault before it")
    first = {"first": True}

    def test_the_way_back_of_a_first_install_that_stopped_before_its_first_commit(self):
        import wayback
        config, kit = self.config(), os.path.join(self.tmp, "kit")
        together.first_folders(config)
        os.makedirs(kit)
        for words in (["init", "-q"], ["-c", "user.name=o", "-c", "user.email=o@example.invalid", "commit", "-qm", "a", "--allow-empty"]):
            together.run(["git", "-C", kit] + words)
        with open(os.path.join(config.vault_dir, "Notes.md"), "w") as h:                  # nothing of the vault is under git yet
            h.write("x")
        folder = wayback.make_point(config, "v2.9.0", kit, [], [], [], lambda d: None, **self.first)[0]
        wayback.restore(wayback.read_point(folder), folder, out=lambda *a: None)
        self.assertTrue(os.path.isfile(os.path.join(config.vault_dir, "Notes.md")))

    def test_the_way_back_waits_for_a_step(self):
        import restarts
        import wayback
        config = self.config()
        tools = config.at_root(config.layout["tools_dir"])
        with restarts.worker(config, "together") as got, wayback.kits_work_held({"tools": tools}) as free:
            self.assertEqual((got, free), (True, False))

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
            os.makedirs(os.path.dirname(config.path), exist_ok=True)
            with open(config.path, "w") as h:
                h.write('[project]\nroot = "%s"\n[layout]\ntools_dir = "%s"\n' % (config.root, config.layout["tools_dir"]))
            lookout.take_env(config.path)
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

    def test_a_long_run_of_letters_is_read_in_time(self):
        with open(os.path.join(self.shop, "store", "build.json"), "w") as h:
            h.write('{"code": "%s", "at": "localhost:9471"}' % ("0f" * 100000))
        with mock.patch.object(reachcheck.reaching, "of", lambda c, k: reach.Reach([], {9471: "the monitor of another factory"}, [])):
            began = time.perf_counter()
            said = " ".join(self.found()[0])
        self.assertIn("calls port 9471", said)
        self.assertLess(time.perf_counter() - began, 20)          # it took minutes, by the square of the run's length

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
        with self.subTest("the middle of a longer path"):
            self.put(os.path.join(store, "till.py"), "open('app%s/x')\n" % self.closed)
            self.assertEqual(self.found()[0], [])
        with self.subTest("the address of another factory's monitor"), mock.patch.object(
                reachcheck.reaching, "of", lambda c, k: reach.Reach([], {9471: "the monitor of another factory"}, [])):
            self.put(os.path.join(store, "till.py"), "get('http://localhost:9471/api')\nget('http://e.invalid:9471/')\ns[0:9471]\nx = {0:9471}\n")
            self.assertEqual([ln.split(": ", 1)[1] for ln in self.found()[0]],
                             [os.path.join(store, "till.py") + ":1 calls port 9471, the monitor of another factory"])
        with self.subTest("a test command that goes down into it"):
            self.made.spaces["store"]["test"] = "python3 -m pytest -q %s" % os.path.dirname(self.closed)
            self.assertIn("its test command", " ".join(self.found()[0]))
            self.made.spaces["store"]["test"] = "true"
        with self.subTest("a test command only the shell can place"):
            self.made.spaces["store"]["test"] = 'bash "$(git rev-parse --show-toplevel)/../tools/test.sh"'
            led, blind = self.found()
            self.assertEqual((led, "its test command" in " ".join(blind)), ([], True))
            self.made.spaces["store"]["test"] = "cd %s && make test OUT=$(mktemp -d)" % os.path.dirname(self.closed)      # it names what is closed, and proves nothing
            led, blind = self.found()
            self.assertEqual((led, "its test command" in " ".join(blind)), ([], True))
            with mock.patch.object(reachcheck.reaching, "of", lambda c, k: reach.Reach([], {}, [])):
                self.assertNotIn("its test command", " ".join(sum(self.found(), [])), "nothing is closed")
            self.made.spaces["store"]["test"] = "true"
        with self.subTest("a home in quotes"), mock.patch.object(
                reachcheck.reaching, "of", lambda c, k: reach.Reach([(os.path.join(self.tmp, "theirs"), "closed")], {}, [])):
            for text in ('D="$HOME"/theirs\n', 'D="${HOME}"/theirs\n', "D=$HOME/theirs\n"):
                self.put(os.path.join(store, "till.sh"), text)
                self.assertEqual(len(self.found()[0]), 1, text)
            os.remove(os.path.join(store, "till.sh"))
        with self.subTest("a folder outside the room that nobody looks in"):
            lent = os.path.join(self.tmp, "lent")
            os.makedirs(lent)
            os.symlink(lent, os.path.join(store, "lent"))
            self.put(os.path.join(site, "lent.pth"), lent + "\n%s\n" % store)
            led, blind = self.found()
            os.remove(os.path.join(store, "lent"))
            os.remove(os.path.join(site, "lent.pth"))
            self.assertEqual((led, len([b for b in blind if "nothing in there is looked at" in b])), ([], 2), blind)
        with self.subTest("a link to a folder that holds one"):
            up, own = os.path.join(store, "up"), os.path.join(store, "own")
            os.symlink(os.path.dirname(self.closed), up)
            os.symlink("..", own)                                # its own folder: no new way out
            led = self.found()[0]
            os.remove(up)
            os.remove(own)
            self.assertTrue(len(led) == 1 and "the link %s " % up in led[0] and "which holds" in led[0], led)
        with self.subTest("whose objects a clone reads"):
            self.put(os.path.join(store, ".git", "config"), "")
            self.put(os.path.join(store, ".git", "objects", "info", "alternates"), self.closed + "/shop/.git/objects\n")
            self.assertEqual(len(self.found()[0]), 1)
            objects = os.path.join(store, ".git", "objects")
            self.put(os.path.join(objects, "info", "alternates"), os.path.relpath(self.closed + "/shop/.git/objects", objects) + "\n")
            self.assertIn("reads the objects of a repository in", " ".join(self.found()[0]))
            os.remove(os.path.join(store, ".git", "objects", "info", "alternates"))
        with self.subTest("a submodule's own settings, and whose objects it reads"):
            own = os.path.join(store, ".git", "modules", "lib", "x")
            self.put(os.path.join(own, "config"), "[remote]\n\turl = %s/shop\n" % self.closed)
            self.put(os.path.join(own, "objects", "info", "alternates"), self.closed + "/shop/.git/objects\n")
            self.assertEqual(len(self.found()[0]), 2)
            shutil.rmtree(os.path.join(store, ".git", "modules"))
        with self.subTest("a page loaded with no tool asked for"):
            for path in (os.path.join(self.shop, "CLAUDE.md"), os.path.join(store, "CLAUDE.md"), os.path.join(self.shop, ".claude", "rules", "x.md")):
                self.put(path, "# rules\n\nnot `%s/a.md`, see @more.md\n" % self.closed)
                self.assertEqual(self.found()[0], [])
                self.put(os.path.join(os.path.dirname(path), "more.md"), "@%s/a.md\n@CLAUDE.md\n" % self.closed.replace(" ", "\\ "))
                self.assertEqual(len(self.found()[0]), 1, path)
                self.assertIn("more.md loads %s/a.md, in " % self.closed, self.found()[0][0])
                os.remove(path)
                os.remove(os.path.join(os.path.dirname(path), "more.md"))
        with self.subTest("a rule that keeps an agent out"):
            page = os.path.join(self.shop, ".claude", "settings.json")
            self.put(page, json.dumps({"permissions": {"deny": ["Read(/%s/**)" % self.closed]}}, indent=2))
            self.assertEqual(self.found()[0], [])
            self.put(page, json.dumps({"permissions": {"deny": ["Read(/%s/**)" % self.closed], "additionalDirectories": [self.closed]}}, indent=2))
            self.assertEqual(len(self.found()[0]), 1)
            os.remove(page)
        with self.subTest("a worktree"):
            self.put(os.path.join(self.shop, "tree", ".git"), "gitdir: %s/shop/.git/worktrees/tree\n" % self.closed)
            self.assertEqual(len(self.found()[0]), 1)
            shutil.rmtree(os.path.join(self.shop, "tree"))
        with self.subTest("a link to a link"):
            os.symlink(self.closed, os.path.join(self.tmp, "between"))
            os.symlink(os.path.join(self.tmp, "between"), os.path.join(store, "lib"))
            self.assertEqual(len(self.found()[0]), 1)
            os.remove(os.path.join(store, "lib"))
        with self.subTest("cron, the home folder written short"):
            for home in ("$HOME", "~", "${HOME}"):
                short = "0 3 * * * cd %s/toyworks/shop && python3 '%s/old store/count.py'" % (home, home)
                self.assertEqual(len(self.found(cron=lambda: [short])[0]), 1, short)
        with self.subTest("cron"):
            led = self.found(cron=lambda: [line + " --key abc", "0 1 * * * %s/x" % self.closed])[0]
            self.assertEqual(len(led), 1, "the room's, not the owner's own")
            self.assertNotIn("abc", led[0], "nothing else of the line, which may hold a key")
            self.assertTrue([b for b in self.found(cron=lambda: None)[1] if "cron lines cannot be read" in b])

    def test_a_cron_line_beside_a_closed_folder_of_the_same_name(self):
        room = self.shop
        self.made = self.config(also_closed=[os.path.join(self.tmp, "store")])
        for line, n in (("cd %s && ./store/run.sh", 0), ("cd %s && git -C store pull", 0), ("cd %s && tar czf /srv/b/x-$(date +\\%%F).tgz .", 0), ("cd '%s'; cd till && ls ../store", 0),
                        ("cd ~ && cd %s && ls store", 0), ("cd %s && ls ../../store", 1), ("ls store %s", 1), ("cd store && cp a %s/", 1), ("cd ~ && cp store/a %s/", 1)):
            with self.subTest(line=line):
                led = self.found(cron=lambda: ["0 3 * * * " + line % room])[0]
                self.assertEqual(len(led), n, led)

    def test_a_git_with_an_address_and_no_name(self):
        there = os.path.join(self.tmp, "r")
        for said, who in (({"user.email": "me@example.invalid"}, "Owner <me@example.invalid>"), ({"user.name": "Me"}, "Me <owner@example.invalid>"), ({}, "Owner <owner@example.invalid>")):
            with self.subTest(said=said), mock.patch.dict(os.environ, HOME=self.tmp, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null"):
                shutil.rmtree(there, ignore_errors=True)
                together.run(["git", "init", "-q", there])
                for key, value in said.items():
                    together.run(["git", "-C", there, "config", key, value])
                together.git_as(self.made, there, "commit", "-q", "--allow-empty", "-m", "x")
                self.assertEqual(together.run(["git", "-C", there, "log", "-1", "--format=%an <%ae>"]).strip(), who)

    def test_a_cron_line_that_leads_there_another_way(self):
        room, look = self.shop, reachcheck.reaching.of
        short, link = os.path.relpath(room, self.tmp), os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        def of(*a, **k):
            found = look(*a, **k)
            found.ports[9471] = "the monitor of another factory, pelts"
            return found
        with mock.patch.object(reachcheck.reaching, "of", of):
            for line, n in (("0 3 * * * cd %s && cp ../../old\\ store/a ." % room, 1), ("@daily cd %s && curl http://localhost:9471/x" % room, 1), ("0 3 * * * curl http://localhost:9471/x", 0),
                            ("0 3 * * * cd %s && cp ../notes . # old" % room, 0), ("*/5 * * * * cd %s && make >> run.log 2>&1" % room, 0),
                            ("0 3 * * * cp old\\ store/a %s/till/" % room, 1), ("0 3 * * * cd %s && cp ../../old\\ store/a ." % short, 1), ("0 3 * * * cp ../../old\\ store/a %s/" % room, 0),
                            ("0 3 * * * cd %s/shop && cp '%s/a' ." % (link, self.closed), 1), ("0 3 * * * cp '%s/a' /srv/x" % self.closed, 0)):
                with self.subTest(line=line):
                    self.assertEqual(len(self.found(cron=lambda: [line])[0]), n, self.found(cron=lambda: [line])[0])

    def test_a_makefile_s_home_and_an_address(self):
        store = os.path.join(self.shop, "store")
        for name, text in (("Makefile", "x:\n\tcat '$(HOME)/old store/a'\n"), (".gitmodules", '[submodule "r"]\n\turl = file://%s/r.git\n' % self.closed.replace(" ", "%20"))):
            with self.subTest(name=name):
                self.put(os.path.join(store, name), text)
                self.assertEqual(len(self.found()[0]), 1, self.found())
                os.remove(os.path.join(store, name))

    def test_a_relative_path_and_a_neighbour_s_name(self):
        path = os.path.join(self.shop, "store", "bin", "run.sh")
        for text, n in (("cat ../../../../old store/x\n", 1), ("cat ../../../old store/x  # from store\n", 0), ("cat '%s.bak/x'\n" % self.closed, 0),
                        ("cat ../till ../../dock/x\n", 0), ("it reads %s.\n" % self.closed, 1)):
            with self.subTest(text=text):
                self.put(path, text)
                self.assertEqual(len(self.found()[0]), n, self.found()[0])
        self.put(path, "cat ../../../old store/x\n")
        self.assertTrue([b for b in self.found()[1] if "were it run from %s" % os.path.join(self.shop, "store") in b], self.found()[1])

    def test_a_test_command_that_leads_there(self):
        self.made = self.config(spaces='[spaces.store]\nroom = "shop"\ntest = "pytest --rootdir=\'%s\'"\n' % self.closed)
        self.assertIn("its test command", self.found()[0][0])

    def test_a_kind_of_file_that_runs_and_the_ones_not_read(self):
        store = os.path.join(self.shop, "store")
        for name in ("a.ipynb", "a.php", "requirements-dev.txt"):
            self.put(os.path.join(store, name), "%s/goods.db\n" % self.closed)
            self.assertEqual(len(self.found()[0]), 1, name)
            os.remove(os.path.join(store, name))
        self.put(os.path.join(store, "notes.txt"), "%s/goods.db\n" % self.closed)
        led, blind = self.found()
        self.assertEqual(led, [])
        self.assertTrue([b for b in blind if "1 other files" in b], blind)

    def test_a_folder_two_factories_share_is_closed_to_neither(self):
        other, shared = os.path.join(self.tmp, "other"), os.path.join(self.tmp, "shared")
        self.put(os.path.join(other, "factory.toml"), '[project]\nname = "Other"\nroot = "."\ndata_dir = "%s"\n[layout]\nvault = "$TOYS/v"\n' % shared)
        self.put(os.path.join(self.lib, "factories.json"), json.dumps({"factories": {"other": {
            "root": other, "config": os.path.join(other, "factory.toml")}}}))
        with mock.patch.dict(os.environ, TOYS=os.path.join(self.tmp, "toys")):
            alone = reach.of(self.made, KIT)
            self.assertIsNotNone(alone.holding(shared + "/x"))
            self.assertIsNotNone(alone.holding(os.path.join(self.tmp, "toys", "v", "x")), "as its own reader reads it")
            both = self.config(more="[settings.project]\ndata_dir = '%s'\n" % shared)
            self.assertIsNone(reach.of(both, KIT).holding(shared + "/x"))
            self.assertIsNotNone(reach.of(both, KIT, planned=True).holding(shared + "/x"))
            inside = self.config(more="[settings.project]\ndata_dir = '%s/ours'\n" % shared)
            found = reach.of(inside, KIT)
            self.assertEqual((found.holding(shared + "/ours/x"), found.holding(shared + "/x") is None), (None, False))
            self.assertIsNone(reach.text_refusal(found, "cat %s/ours/a %s/ours/*.csv" % (shared, shared), [self.shop], self.tmp))
            self.assertIsNotNone(reach.text_refusal(found, "cat %s/a" % shared, [self.shop], self.tmp))

    def test_a_step_up_inside_a_longer_path(self):
        path, up = os.path.join(self.shop, "a.py"), os.path.basename(self.root)
        for text, n in (("open('%s/../old store/g')\n" % self.root, 1), ("open('~/%s/../old store/g')\n" % up, 1),
                        ("open('b/../../../old store/g')\n", 1), ("open('b/../notes')\nopen('%s/../other')\n" % self.root, 0)):
            self.put(path, text)
            self.assertEqual(len(self.found()[0]), n, (text, self.found()[0]))
        os.remove(path)

    def test_a_file_that_names_a_closed_folder_with_an_odd_name(self):
        path = os.path.join(self.shop, "r.sh")
        for name in ("x (old)", "s[1]", "a{b,c}", "Bob's", "R&D"):
            self.made = self.config(also_closed=[os.path.join(self.tmp, name)])
            for text, n in (('cat "../../%s/a.md"\n', 1), ('cat "../../%s-new/a.md"\n', 0), ('cat "' + self.tmp + '/%s/a.md"\n', 1)):
                self.put(path, text % name)
                self.assertEqual(len(self.found()[0]), n, (text % name, self.found()[0]))
            os.remove(path)
            line = '0 3 * * * cd %s && cp "%s/%s/a" .' % (self.shop, self.tmp, name)
            self.assertIn("line 1 of the owner's cron lines", " ".join(self.found(cron=lambda: [line])[0]), line)

    def test_an_environment_is_where_conda_says(self):
        import fleetagent
        env = os.path.join(self.tmp, "elsewhere", "mine")
        self.put(os.path.join(env, "lib", "site-packages", "old.pth"), self.closed + "/lib\n")
        for own in ("mine", "auto"):               # one the kit made is started by its folder, whatever conda has under that name
            self.made.agents["shop"]["env"] = own
            with mock.patch.object(fleetagent, "conda_folders", lambda: {self.made.env_name("shop"): env}):
                self.assertEqual(env in " ".join(self.found()[0]), own == "mine", own)

    def test_what_is_closed_in_a_room_is_not_opened(self):
        old = os.path.join(self.shop, "old")
        self.put(os.path.join(old, "sub", "run.sh"), "cd %s\n. ../x.sh\n" % old)
        self.put(os.path.join(self.shop, "goods.py"), "open('%s')\n" % old)
        self.made = self.config(also_closed=[old, os.path.join(self.shop, "goods.py")])
        self.assertEqual(self.found()[0], [])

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
