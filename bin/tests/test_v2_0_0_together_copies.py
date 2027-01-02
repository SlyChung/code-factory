"""v2.0.0 (part 6, K2): a factory put together from a plan, where its orders work in copies of their own and what is merged is pushed."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for p in (os.path.join(KIT, "bin"), os.path.join(KIT, "hooks"), os.path.join(KIT, "bin", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import copies  # noqa: E402
import merging  # noqa: E402
import pushing  # noqa: E402
import reachcheck  # noqa: E402
import restarts  # noqa: E402
import together  # noqa: E402

AS = ("-c", "user.name=T", "-c", "user.email=t@example.invalid", "-c", "protocol.file.allow=always")


def git(folder, *args):
    r = subprocess.run(["git", "-C", folder, *AS, *args], capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stderr)
    return r.stdout.strip()


def repository(folder, files, *more):
    os.makedirs(folder)
    git(folder, "init", "-q", "-b", "main")
    for name, text in files.items():
        with open(os.path.join(folder, name), "w") as h:
            h.write(text)
    for args in more:
        git(folder, *args)
    git(folder, "add", ".")
    git(folder, "commit", "-q", "-m", "x")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="together-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root, self.closed, self.lib = (os.path.join(self.tmp, n) for n in ("toyworks", "old", "lib"))
        for d in (self.root, self.closed, self.lib):
            os.makedirs(d)
        self.store = os.path.join(self.root, "shop", "store")

    def plan(self, store="", more="", dir_="shop/store"):
        path = os.path.join(self.root, "plan.toml")
        with open(path, "w") as h:
            h.write('release = "v2.0.0"\n[project]\nname = "Toyworks"\n[owner]\nname = "Owner"\n[rooms.shop]\n[rooms.dock]\n'
                    '[spaces.store]\nroom = "shop"\ndir = "%s"\ntest = "true"\n%s\n[closed]\npaths = %s\n%s[settings.ops]\ndispatch_dir = "%s"\n'
                    'push_bin = "%s/fleet-push-toyworks"\n' % (dir_, store, json.dumps([self.closed]), more, self.lib, self.lib))
        plan = together.Plan(path)
        self.assertEqual(plan.wrong, [])
        return plan

    def refusals(self, **kw):
        return " ".join(together.refusals(self.plan(**kw), sessions=set(), free=lambda port: True, envs=set()))


class Pages(Base):
    def test_a_page_this_list_writes_is_committed(self):
        """The room's own folder is the space, and came with a page; the other space has none."""
        config = self.plan(dir_="shop", more='[spaces.pier]\nroom = "dock"\ndir = "dock/pier"\n').config
        shop, pier = os.path.join(self.root, "shop"), os.path.join(self.root, "dock", "pier")
        repository(shop, {"CLAUDE.md": "# the shop\n", "goods.txt": "3\n"})
        repository(pier, {"goods.txt": "3\n"})
        with open(os.path.join(pier, "mine.txt"), "w") as h:
            h.write("not committed\n")
        together.step_folders(config)
        together.step_agents(config)
        for name, folder in (("store", shop), ("pier", pier)):
            self.assertIsNone(merging.not_as_committed(config.spaces[name]))
            with open(os.path.join(folder, "CLAUDE.md")) as h:
                self.assertEqual(git(folder, "show", "main:CLAUDE.md"), h.read().strip())
            self.assertEqual(git(folder, "show", "--name-only", "--format=", "main"), "CLAUDE.md")
        self.assertIn("?? mine.txt", git(pier, "status", "--porcelain"))
        at = git(shop, "rev-parse", "main")
        together.step_agents(config)
        self.assertEqual(git(shop, "rev-parse", "main"), at, "once")

    def test_one_the_owner_has_git_ignore_stays(self):
        config = self.plan().config
        repository(self.store, {".gitignore": "CLAUDE.md\n"})
        together.step_folders(config)
        together.step_agents(config)
        self.assertEqual(git(self.store, "rev-list", "--count", "main"), "1")


    def test_a_page_of_the_owner_s_nobody_committed(self):
        repository(self.store, {"goods.txt": "3\n"})
        page = os.path.join(self.store, "CLAUDE.md")
        with open(page, "w") as h:
            h.write("my private notes\n")
        self.assertIn("%s is there and nobody committed it" % page, self.refusals())
        os.rename(page, os.path.join(self.store, "AGENTS.md"))
        git(self.store, "add", "AGENTS.md")
        git(self.store, "commit", "-qm", "the page")
        os.symlink("AGENTS.md", page)
        self.assertIn("%s is there and nobody committed it" % page, self.refusals(), "the link itself")
        with open(os.path.join(self.store, ".git", "info", "exclude"), "a") as h:
            h.write("CLAUDE.md\n")
        self.assertNotIn("the space store", self.refusals(), "kept aside on purpose")
        os.remove(os.path.join(self.store, ".git", "info", "exclude"))
        off = "own_copies = false\n"
        self.assertNotIn("the space store", self.refusals(store=off))
        config = self.plan(store=off).config
        together.step_folders(config)
        together.step_agents(config)
        self.assertEqual(git(self.store, "rev-list", "--count", "main"), "2", "it stays theirs")


class Repositories(Base):
    def test_one_no_order_can_be_merged_in(self):
        repository(self.store, {"goods.txt": "3\n"})
        self.assertNotIn("the space store", self.refusals())
        git(self.store, "switch", "-q", "-c", "other")
        self.assertIn("is not on its branch main", self.refusals())
        self.assertNotIn("the space store", self.refusals(store="own_copies = false\n"))
        git(self.store, "switch", "-q", "main")
        with open(os.path.join(self.store, "goods.txt"), "w") as h:
            h.write("4\n")
        self.assertIn("has changes nobody committed", self.refusals())
        import fleetkit
        config = self.plan().config
        with mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)), \
                self.assertRaisesRegex(together.Wrong, "has changes nobody committed"):
            together.step_spaces(config)

    def as_printed(self, said):
        """The command a refusal names, run as the owner would: with none of these tests' own settings."""
        subprocess.run(shlex.split(re.search("`(git .*?)`", said).group(1)), check=True, capture_output=True)

    def submodules(self, closed):
        """A source with a library in it, whose address is written from the source's own, and one in that."""
        there = self.closed if closed else os.path.join(self.tmp, "there")
        deep, lib, app = (os.path.join(there, n) for n in ("deep", "lib 1", "app"))
        repository(deep, {"d.py": "D = 1\n"})
        repository(lib, {"l.py": "L = 1\n"}, ["submodule", "-q", "add", "../deep", "deep"])
        repository(app, {"a.py": "A = 1\n"}, ["submodule", "-q", "add", "../lib 1", "lib"])
        return app

    def of_the_source(self, app, closed):
        config = self.plan(store='from = "%s"\n' % app).config
        together.make_spaces(config, {"store": app})
        for name in ("a.py", "lib/l.py", "lib/deep/d.py"):
            self.assertTrue(os.path.exists(os.path.join(self.store, name)), name)
        self.assertEqual(git(self.store, "status", "--porcelain"), "")
        linked = [p for d, _, files in os.walk(os.path.join(self.store, ".git")) for p in (os.path.join(d, f) for f in files) if os.stat(p).st_nlink > 1]
        self.assertEqual(linked, [], "no file is shared with the source")
        order = {"copy": {"space": "store", "name": "p1-t2-wo7", "base": copies.commit(self.store)}}
        copies._add(config.spaces["store"], copies.path(config, order), order["copy"])
        self.assertTrue(os.path.exists(os.path.join(copies.path(config, order), "lib", "deep", "d.py")))
        led = [x for x in reachcheck.look(config, cron=lambda: [])[0]]
        self.assertEqual(led, [])
        got = subprocess.run(["grep", "-rlF", "--exclude-dir=logs", self.closed if closed else "file://", os.path.join(self.store, ".git")], capture_output=True, text=True).stdout
        self.assertEqual(got, "", "no way back, and no address of the kit's own")

    def test_a_closed_source_s_submodules_come_too(self):
        self.of_the_source(self.submodules(True), True)

    def test_an_open_one_s(self):
        app = self.submodules(False)
        self.of_the_source(app, False)
        self.assertEqual(git(os.path.join(self.store, "lib"), "remote", "get-url", "origin"), os.path.join(os.path.dirname(app), "lib 1"))

    def test_of_a_source_with_a_checkout_of_its_own(self):
        """What it is at may be nowhere else."""
        app = self.submodules(True)
        git(app, "submodule", "update", "-q", "--init", "--recursive")
        lib = os.path.join(app, "lib")
        with open(os.path.join(lib, "l.py"), "w") as h:
            h.write("L = 2\n")
        git(lib, "commit", "-qam", "here alone")
        git(app, "commit", "-qam", "newer lib")
        self.of_the_source(app, True)
        with open(os.path.join(self.store, "lib", "l.py")) as h:
            self.assertEqual(h.read(), "L = 2\n")


    def test_of_a_clone_of_a_hosted_one(self):
        """The submodule's address is written from where the host has it, and the owner's own clone never had it checked out."""
        host = self.submodules(False)
        mine = os.path.join(self.tmp, "mine", "app")
        os.makedirs(os.path.dirname(mine))
        git(self.tmp, "clone", "-q", host, mine)
        self.of_the_source(mine, False)
        self.assertEqual(git(self.store, "remote", "get-url", "origin"), mine)
        shutil.rmtree(self.store)
        shutil.rmtree(os.path.join(self.root, "_copies"))
        os.rename(os.path.join(os.path.dirname(host), "lib 1"), os.path.join(self.tmp, "gone"))
        config = self.plan(store='from = "%s"\n' % mine).config
        with self.assertRaisesRegex(together.Wrong, "its submodule lib cannot be had .* `git .*-C %s submodule update" % mine):
            together.make_spaces(config, {"store": mine})

    def test_no_token_of_the_owner_s_is_kept(self):
        """It is in the address of the clone they work in, which a submodule's is written from."""
        app = self.submodules(False)
        git(app, "submodule", "update", "-q", "--init", "--recursive")
        git(app, "remote", "add", "origin", "https://me:" + "word@b.invalid/o/app.git")
        shutil.rmtree(os.path.join(os.path.dirname(app), "lib 1"))
        together.make_spaces(self.plan(store='from = "%s"\n' % app).config, {"store": app})
        self.assertEqual(git(os.path.join(self.store, "lib"), "remote", "get-url", "origin"), "https://me@b.invalid/o/lib 1")
        self.assertEqual(subprocess.run(["grep", "-rlF", "me:word", self.store], capture_output=True, text=True).stdout, "")
        for given, kept in (("https://me:" + "x@h/a", "https://me@h/a"), ("https://" + "t" * 40 + "@h/a@b", "https://h/a@b"), ("https://me@h/a", "https://me@h/a"), ("ssh://git@h/a", "ssh://git@h/a"),
                            ("ssh://me:" + "x@h:22/a", "ssh://me@h:22/a"), ("git@h:a/b", "git@h:a/b"), ("/srv/a@b", "/srv/a@b")):
            self.assertEqual(together.bare(given), kept)
        path = os.path.join(self.root, "plan.toml")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace('from = "%s"' % app, 'from = "https://me:' + 'word@b.invalid/o/app.git"'))
        said = " ".join(together.Plan(path).wrong)
        self.assertIn("spaces.store.from has a password in its address", said)
        self.assertNotIn("word@", said)

    def test_a_repository_that_lacks_a_submodule(self):
        import fleetkit
        app = self.submodules(False)
        os.makedirs(os.path.dirname(self.store))
        git(self.tmp, "clone", "-q", app, self.store)
        config = self.plan().config
        for ready in (False, True):
            if ready:
                git(self.store, "config", "submodule.lib.update", "none")
                git(os.path.join(self.store, "lib"), "config", "submodule.deep.update", "none")
                self.as_printed(self.refusals())
                self.assertNotIn("the space store", self.refusals())
            else:
                self.assertIn("its submodule %s/lib is not checked out" % self.store, self.refusals())
                git(self.store, "submodule", "update", "-q", "--init")
                self.assertIn("its submodule %s/lib/deep is not checked out" % self.store, self.refusals(), "one in that")
                with mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)), \
                        self.assertRaisesRegex(together.Wrong, "its submodule .*deep is not checked out"):
                    together.step_spaces(config)
        self.assertNotIn("the space store", self.refusals(store="own_copies = false\n"))

    def test_the_command_for_one_by_each_origin(self):
        app = self.submodules(False)
        os.makedirs(os.path.dirname(self.store))
        for origin in (app, "file://" + app):
            with self.subTest(origin=origin):
                shutil.rmtree(self.store, ignore_errors=True)
                git(self.tmp, "clone", "-q", origin, self.store)
                self.as_printed(self.refusals())
                self.assertNotIn("the space store", self.refusals())
        for origin in ("https://b.invalid/o/app.git", "git@b.invalid:o/app.git"):
            shutil.rmtree(self.store)
            git(self.tmp, "clone", "-q", app, self.store)
            git(self.store, "remote", "set-url", "origin", origin)
            self.assertIn("`git -C %s submodule update" % self.store, self.refusals(), "git's own rule stays for a hosted one")

    def test_a_folder_only_the_repository_names(self):
        """A hosted repository's author writes its .gitmodules: a folder of this machine in there is no address of the owner's."""
        import reach
        secret, app, part = (os.path.join(self.tmp, n) for n in ("secret", "app", "part"))
        repository(secret, {"s.txt": "s\n"})
        repository(app, {"a.py": "A = 1\n"}, ["submodule", "-q", "add", secret, "lib"])
        for address in (secret, "file://" + secret):
            git(app, "config", "--file", ".gitmodules", "submodule.lib.url", address)
            git(app, "commit", "-qam", "z", "--allow-empty")
            shutil.rmtree(part, ignore_errors=True)
            git(self.tmp, "clone", "-q", app, part)
            with self.assertRaisesRegex(together.Wrong, "a folder of this machine, which only you may name"):
                together.submodules(part, None, reach.of(self.plan().config))
            self.assertFalse(os.path.exists(os.path.join(part, "lib", "s.txt")))
            self.assertNotIn("submodule.lib.url", git(part, "config", "--list", "--local"))
        git(app, "submodule", "deinit", "-q", "-f", "lib")
        shutil.rmtree(os.path.join(app, ".git", "modules"))
        config = self.plan(store='from = "%s"\n' % app).config
        with self.assertRaisesRegex(together.Wrong, "which only you may name") as stopped:
            together.make_spaces(config, {"store": app})
        self.as_printed(str(stopped.exception))
        together.make_spaces(config, {"store": app})
        self.assertTrue(os.path.exists(os.path.join(self.store, "lib", "s.txt")))
        shutil.rmtree(self.store)
        nowhere = os.path.join(self.tmp, "app.git")
        git(self.tmp, "clone", "-q", "--bare", app, nowhere)
        with self.assertRaisesRegex(together.Wrong, "clone it yourself with its submodules .`git -c protocol"):
            together.make_spaces(config, {"store": nowhere})

    def test_a_space_without_copies_goes_on(self):
        app = self.submodules(False)
        os.rename(os.path.join(os.path.dirname(app), "lib 1"), os.path.join(self.tmp, "gone"))
        other = os.path.join(os.path.dirname(app), "other")
        repository(other, {"o.py": "O = 1\n"})
        git(app, "submodule", "-q", "add", "../other", "other")
        git(app, "commit", "-qam", "two")
        shutil.rmtree(os.path.join(app, "lib"))
        config = self.plan(store='own_copies = false\nfrom = "%s"\n' % app).config
        said = [x for x in together.make_spaces(config, {"store": app}) if "it goes on without" in x]
        self.assertEqual([re.search("its submodule (\\S+)", x).group(1) for x in said], ["lib"])
        self.assertTrue(os.path.exists(os.path.join(self.store, "other", "o.py")), "the rest is taken")
        self.assertTrue(os.path.exists(os.path.join(self.store, "a.py")))

    def test_a_branch_with_no_commit(self):
        import fleetkit
        repository(self.store, {"goods.txt": "3\n"})
        git(self.store, "branch", "-m", "main", "work")
        git(self.store, "symbolic-ref", "HEAD", "refs/heads/main")
        self.assertIn("has commits, and none of them on its branch main", self.refusals())
        config = self.plan().config
        together.step_folders(config)
        together.step_agents(config)
        self.assertEqual(git(self.store, "for-each-ref", "--format=%(refname)"), "refs/heads/work")
        with mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)), \
                self.assertRaisesRegex(together.Wrong, "none of them on its branch"):
            together.step_spaces(config)
        shutil.rmtree(self.store)
        git(self.root, "init", "-q", "-b", "main", self.store)
        self.assertNotIn("the space store", self.refusals(), "a new one")

    def test_settings_that_lead_back_or_hold_a_password(self):
        old = os.path.join(self.closed, "app")
        repository(old, {"goods.txt": "3\n"})
        os.makedirs(os.path.dirname(self.store))
        git(self.tmp, "clone", "-q", old, self.store)
        self.assertRegex(self.refusals(), r"the space store: .*/\.git/config:\d+ names .*old, closed")
        git(self.store, "remote", "set-url", "origin", "https://me:" + "word@b.invalid/x.git")
        said = self.refusals()
        self.assertIn(".git/config (remote.origin.url) has a password in it", said)
        self.assertNotIn("word", said.replace("password", ""))
        git(self.store, "remote", "set-url", "origin", "https://me@b.invalid/x.git")
        self.assertNotIn("the space store", self.refusals())
        git(self.store, "config", "url.https://me:" + "word@b.invalid/.insteadOf", "b:")
        self.assertIn("insteadOf) has a password in it", self.refusals())

    def test_a_clone_that_names_the_closed_path(self):
        """Said at once: the step `reach`, much later, does not pass with it."""
        old = os.path.join(self.closed, "app")
        repository(old, {"run.sh": "cat %s/goods.txt\n" % self.closed})
        said = " ".join(together.make_spaces(self.plan(store='from = "%s"\n' % old).config, {"store": old}))
        self.assertRegex(said, r"the space store: .*run\.sh:1 names .*old.* The list does not end before")

    def test_an_owner_whose_remotes_have_another_name(self):
        home = os.path.join(self.tmp, "gitconfig")
        with open(home, "w") as h:
            h.write("[clone]\n\tdefaultRemoteName = upstream\n")
        app = self.submodules(True)
        with mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=home):
            self.of_the_source(app, True)


class Pushes(Base):
    def test_remotes_a_plan_cannot_have(self):
        two = '[spaces.pier]\nroom = "dock"\nremote = "https://%s.invalid/y.git"\n'
        one = 'remote = "https://b.invalid/x.git"\n'
        self.assertNotIn("remote", self.refusals(store=one, more=two % "b"))
        self.assertIn("remotes are on b.invalid and c.invalid", self.refusals(store=one, more=two % "c"))
        self.assertNotIn("remote", self.refusals(store='remote = "%s/out/x.git"\n' % self.tmp))
        self.assertIn("the remote of the space store, %s/x.git, is in " % self.closed, self.refusals(store='remote = "%s/x.git"\n' % self.closed))

    def test_a_remote_of_another_factory_s(self):
        other, out = os.path.join(self.tmp, "other"), os.path.join(self.tmp, "out", "x.git")
        os.makedirs(other)
        with open(os.path.join(other, "factory.toml"), "w") as h:
            h.write('[project]\nname = "Other"\nroot = "."\n[spaces.x]\nroom = "x"\nremote = "%s"\n' % out)
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"other": {"root": other, "config": os.path.join(other, "factory.toml")}}}, h)
        self.assertIn("the remote of the space store, %s, is in " % out, self.refusals(store='remote = "%s"\n' % out))

    def test_a_repository_no_push_takes(self):
        import fleetkit
        there, short = os.path.join(self.tmp, "there"), os.path.join(self.tmp, "short")
        repository(there, {"goods.txt": "3\n"})
        git(there, "commit", "-q", "--allow-empty", "-m", "y")
        git(self.tmp, "clone", "-q", "--depth", "1", "file://" + there, short)
        remote = 'remote = "/srv/x.git"\n'
        self.assertIn("nothing of it could be pushed to its remote: %s holds its history cut short" % short, self.refusals(store=remote + 'from = "%s"\n' % short))
        self.assertNotIn("the space store", self.refusals(store='from = "%s"\n' % short), "no remote")
        self.assertNotIn("the space store", self.refusals(store=remote + 'from = "%s"\n' % there))
        os.makedirs(os.path.dirname(self.store))
        os.rename(short, self.store)
        self.assertIn("%s holds its history cut short" % self.store, self.refusals(store=remote))
        config = self.plan(store=remote).config
        with mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)), self.assertRaisesRegex(together.Wrong, "cut short"):
            together.step_spaces(config)

    def test_the_owner_s_command_sets_it_up(self):
        ran = []
        for remote, there, asked in (("", {}, None), ("/srv/x.git", {}, "setup"), ("https://b.invalid/x.git", {}, "key"),
                                     ("https://b.invalid/x.git", {"key": {"host": "b.invalid"}}, "setup")):
            plan = self.plan(store='remote = "%s"\n' % remote if remote else "")
            del ran[:]
            with self.subTest(remote=remote, there=there), mock.patch.object(together, "run", lambda argv, **k: ran.append(argv[1:])), \
                    mock.patch.object(pushing, "installed", lambda c: there):
                do = {what: f for what, f in together.parts(plan, plan.config, True, print)}
                [f for what, f in do.items() if what.startswith("what pushes")][0]()
                self.assertEqual(ran, [[os.path.join(together.BIN, "factory"), "push", asked]] if asked else [])
                there_now = {"spaces": pushing.wanted(plan.config), "key": {"host": "b.invalid"}}
                del ran[:]
                with mock.patch.object(pushing, "installed", lambda c: there_now):
                    together.push_setup(plan.config)
                self.assertEqual(ran, [], "once")

    def test_the_list_reads_it_back(self):
        import fleetkit
        repository(self.store, {"goods.txt": "3\n"})
        config = self.plan(store='remote = "https://b.invalid/x.git"\n').config
        with mock.patch.object(fleetkit, "hooks_path_of", lambda d: fleetkit.trigger_dir(config)):
            with self.assertRaisesRegex(together.Wrong, "nothing of store can be pushed .* `factory push key` with"):
                together.step_spaces(config)
            with mock.patch.object(pushing, "installed", lambda c: {"spaces": pushing.wanted(config), "key": {"host": "b.invalid"}}):
                together.step_spaces(config)


class Reach(Base):
    def test_a_copy_that_leads_to_a_closed_path(self):
        config = self.plan().config
        os.makedirs(self.store)
        copy = os.path.join(copies.top(config), "store", "p1-t2-wo7")
        os.makedirs(copy)
        self.assertEqual(reachcheck.look(config, cron=lambda: [])[0], [])
        os.symlink(self.closed, os.path.join(copy, "data"))
        with open(os.path.join(copy, "run.sh"), "w") as h:
            h.write("cat %s/goods.txt\n" % self.closed)
        led = reachcheck.look(config, cron=lambda: [])[0]
        self.assertTrue(any("the link %s/data" % copy in x for x in led) and any("%s/run.sh:1 names" % copy in x for x in led), led)

    def test_a_test_command_from_a_copy_s_folder(self):
        config = self.plan().config
        os.makedirs(self.store)
        up = os.path.relpath(self.closed, os.path.join(copies.top(config), "store", "order"))
        config.spaces["store"]["test"] = "sh %s/run.sh" % up
        self.assertTrue([x for x in reachcheck.look(config, cron=lambda: [])[0] if "its test command" in x])

    def test_a_remote_in_a_closed_path(self):
        config = self.plan(store='remote = "%s/x.git"\n' % self.closed).config
        self.assertIn("is pushed to its remote %s/x.git" % self.closed, " ".join(reachcheck.look(config, cron=lambda: [])[0]))


class Kept(Base):
    def test_no_proxy_with_a_password_in_it(self):
        plan = self.plan()
        with mock.patch.dict(os.environ, {"HTTPS_PROXY": "http://me:" + "word@proxy.invalid:3128", "HTTP_PROXY": "http://proxy.invalid:3128"}):
            said = []
            dict(together.parts(plan, plan.config, True, said.append))["the record of what is left to do"]()
        self.assertIn("HTTPS_PROXY has a password in it", " ".join(said))
        import versions
        config = plan.config
        with mock.patch.object(restarts, "factory_up", lambda *a, **k: (1, "no network")), mock.patch.object(versions, "has_its_own", lambda *a: False):
            with mock.patch.dict(os.environ):
                os.environ.pop("HTTPS_PROXY", None)
                with self.assertRaisesRegex(together.Wrong, "no network.*HTTPS_PROXY.*`factory step environments`"):
                    together.step_environments(config)
        env = together.read_state(plan.config)["env"]
        self.assertEqual((env.get("HTTP_PROXY"), env.get("HTTPS_PROXY")), ("http://proxy.invalid:3128", None))
        self.assertTrue(set(env) <= set(restarts.env_kept(plan.config)))


if __name__ == "__main__":
    unittest.main()
