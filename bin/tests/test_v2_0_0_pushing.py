#!/usr/bin/env python3
"""v2.0.0 (part 3, K3): what was merged goes to each space's remote, tried again when it fails, and Health says what does not go.

The helper and what else is root's is installed under the test's own folder by a stand-in for sudo, which runs what it is given as this
user; the helper there is the kit's own with its check of who runs it given.
"""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, Space, git  # noqa: E402

HOUR = 3600
KEY = "-".join(["invented"] * 4)
SUDO = """#!%s
import os, re, runpy, subprocess, sys
args = [a for a in sys.argv[1:] if a != "-n"]
open(os.path.join(os.path.dirname(os.path.dirname(sys.argv[0])), "sudo.log"), "a").write(__import__("json").dumps(args) + chr(10))
if os.path.basename(args[0]).startswith("fleet-push"):
    text = open(args[0]).read().replace("geteuid=os.geteuid, agent=an_agent, owner=0", "geteuid=lambda: 0, agent=lambda: False, owner=os.getuid()")
    sys.argv = args
    os.environ["SUDO_USER"] = __import__("pwd").getpwuid(os.getuid()).pw_name
    exec(compile(text, args[0], "exec"), {"__name__": "__main__"})
elif args[0] == "install":
    at = [i for i, a in enumerate(args) if a in ("-o", "-g")]
    sys.exit(subprocess.run([a for i, a in enumerate(args) if i not in at and i - 1 not in at]).returncode)
elif args[0] == "visudo":
    sys.exit(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(sys.argv[0])), "sudoers.d", "refuse")))
else:
    sys.exit(subprocess.run(args).returncode)
""" % sys.executable


class Pushing(Space):
    def setUp(self):
        super().setUp()
        import floor
        import pushing
        self.pushing, self.floor = pushing, floor
        self.root = os.path.realpath(self.root)
        sbin, self.lib = os.path.join(self.root, "sbin"), os.path.join(self.root, "lib")
        self.sudoers = os.path.join(self.root, "sudoers.d")
        for d in (sbin, self.sudoers):
            os.makedirs(d)
        with open(os.path.join(sbin, "sudo"), "w") as h:
            h.write(SUDO)
        os.chmod(os.path.join(sbin, "sudo"), 0o755)
        patch = mock.patch.dict(os.environ, PATH=sbin + os.pathsep + os.environ["PATH"])
        patch.start()
        self.addCleanup(patch.stop)
        self.write_config('\n[ops]\ndispatch_dir = "%s"\npush_bin = "%s"\nsudoers_dir = "%s"\n' % (
            self.lib, os.path.join(sbin, "fleet-push-toyworks"), self.sudoers))
        self.remote = os.path.join(self.root, "remotes", "store.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)

    def to(self, remote=None, **more):
        self.space("store", "builders", **dict(self.more, remote=remote or self.remote, **more))

    def parts(self, remote):
        """A second space, with something in it."""
        at = os.path.join(self.root, "builders", "parts")
        if not os.path.isdir(at):
            os.makedirs(at)
            git(at, "init", "-q", "-b", "main")
            self.write(at, {"parts.txt": "x\n"})
            self.commit(at)
        self.space("parts", "builders", remote=remote)

    def setup(self, *a):
        return self.pushing.setup(self.config(), *a)

    def merged(self, files, now=NOW):
        oid = self.picked("thing-%d" % len(self.board.load(self.vault).orders))
        self.confirmed(oid, files, now)
        self.assertEqual(self.merge(now), [(oid, "merged")])

    def there(self, ref="main"):
        got = subprocess.run(["git", "-C", self.remote, "rev-parse", "-q", "--verify", ref], capture_output=True, text=True)
        return got.stdout.strip() or None

    def asked(self):
        """What sudo was asked to run."""
        with open(os.path.join(self.root, "sudo.log")) as h:
            return [json.loads(line) for line in h]

    def health(self, now=NOW):
        self.pushing.pushing_pass(self.config(), now, start=lambda c: None)
        self.floor.clear_findings(self.config(), now)
        return [(self.floor.finding_kind(f), f["what"]) for f in self.floor.findings(self.config()) if str(f["letter"]).startswith("push")]


class ThePush(Pushing):
    def test_what_is_merged_is_pushed_and_not_twice(self):
        self.to()
        self.assertIn("the owner runs `factory push setup`", self.health()[0][1])
        self.setup()
        self.assertEqual(self.health(), [])
        self.merged({"notes.txt": "two\n"})
        begun = []
        self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=begun.append), [("push", "begun")])
        self.assertEqual(self.pushing.work(self.config(), NOW), [("store", "pushed %s" % self.main()[:12])])
        self.assertEqual(self.there(), self.main())
        self.assertEqual((self.pushing.work(self.config(), NOW), self.pushing.pushing_pass(self.config(), NOW, start=begun.append)), ([], []))
        self.assertEqual(len(begun), 1)

    def test_a_version_s_tag_made_later_goes_too(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        git(self.repo, "tag", "-a", "-m", "v", "v0.1.0")
        git(self.repo, "tag", "parts-2.0")
        self.assertEqual(self.pushing.work(self.config(), NOW + 1)[0][1], "pushed %s with v0.1.0" % self.main()[:12])
        self.assertEqual((bool(self.there("v0.1.0")), self.there("parts-2.0")), (True, None))

    def test_a_push_that_fails_is_tried_again_later_and_red_after_a_day(self):
        self.to(os.path.join(self.root, "remotes", "gone.git"))
        self.setup()
        self.assertIn("not pushed: failed: ", self.pushing.work(self.config(), NOW)[0][1])
        self.merged({"notes.txt": "two\n"}, NOW + 1)
        self.assertEqual(len(self.pushing.work(self.config(), NOW + 2)), 1, "a new commit is tried at once")
        for now, tried in ((NOW + 200, 0), (NOW + 303, 1), (NOW + 800, 0), (NOW + 910, 1), (NOW + 2000, 0), (NOW + 2120, 1)):
            self.assertEqual(len(self.pushing.work(self.config(), now)), tried, now - NOW)
        self.assertEqual([k for k, _ in self.health(NOW + 23 * HOUR)], ["push"])
        kind, what = self.health(NOW + 24 * HOUR)[0]
        self.assertEqual((kind, "since 24 hours" in what), ("push red", True), what)
        self.assertEqual(len(self.health(NOW + 25 * HOUR)), 1)
        self.assertIn("push red", self.floor.RED_FINDINGS)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", os.path.join(self.root, "remotes", "gone.git")], check=True)
        self.assertRegex(self.pushing.work(self.config(), NOW + 26 * HOUR)[0][1], "^pushed")
        self.assertEqual(self.health(NOW + 26 * HOUR), [])

    def test_a_remote_that_has_moved_on(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        other = os.path.join(self.root, "other")
        subprocess.run(["git", "clone", "-q", self.remote, other], check=True)
        git(other, "commit", "-q", "--allow-empty", "-m", "theirs")
        git(other, "push", "-q", "origin", "main")
        theirs = self.there()
        self.merged({"notes.txt": "two\n"})
        self.assertIn("rejected", self.pushing.work(self.config(), NOW + 1)[0][1])
        self.assertEqual(self.there(), theirs)

    def test_a_secret_the_owner_committed_there_is_not_pushed(self):
        self.to()
        self.setup()
        secret = "ghp_" + "a1B2" * 9
        self.write(self.repo, {"conf.py": "x = 1\nTOKEN = '%s'\n" % secret})
        self.commit(self.repo)
        got = self.pushing.work(self.config(), NOW)[0][1]
        self.assertRegex(got, r"not pushed: the scan found .*: conf\.py:2 \(commit \w+\): a key, by its shape")
        self.assertEqual(self.there(), None)
        self.assertEqual(self.health()[0][0], "push red", "at once")
        self.pushing.work(self.config(), NOW + HOUR)
        box = os.path.join(self.config().correspondence, "keeper")
        letters = [n for n in os.listdir(box) if n.endswith(".md")]
        self.assertEqual(len(letters), 1, "one letter, however often it is tried")
        with open(os.path.join(box, letters[0])) as h:
            text = h.read()
        self.assertIn("- conf.py:2", text)
        self.assertNotIn(secret, text + got)
        self.to(scan_allows=["conf.py"])
        self.assertRegex(self.pushing.work(self.config(), NOW + 9 * HOUR)[0][1], "^pushed")

    def planted(self, name="conf.py"):
        self.write(self.repo, {name: "x = 1\nTOKEN = '%s'\n" % ("ghp_" + "a1B2" * 9)})
        self.commit(self.repo)

    def letters(self):
        box = os.path.join(self.config().correspondence, "keeper")
        return [n for n in os.listdir(box) if n.endswith(".md")] if os.path.isdir(box) else []

    def test_what_is_committed_after_the_scan_is_not_pushed_with_it(self):
        self.to()
        self.setup()
        tip, helper = self.main(), self.pushing.through_helper

        def meanwhile(*a):
            self.planted()
            git(self.repo, "tag", "v0.1.0", tip)
            git(self.repo, "tag", "v0.2.0", tip)
            git(self.repo, "tag", "-d", "v0.2.0")
            got = helper(*a)
            git(self.repo, "tag", "v0.2.0", tip)
            return got
        with mock.patch.object(self.pushing, "through_helper", meanwhile):
            self.assertIn("pushed " + tip[:12], self.pushing.work(self.config(), NOW)[0][1])
        self.assertEqual(self.there(), tip)
        self.assertIn("the scan found", self.pushing.work(self.config(), NOW + 1)[0][1])
        self.assertEqual(self.there(), tip)
        git(self.repo, "reset", "-q", "--hard", tip)
        self.assertIn("with v0.1.0, v0.2.0", self.pushing.work(self.config(), NOW + 2)[0][1], "a tag made during the push goes with the next")

    def test_what_is_put_back_is_no_failure_any_more(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        tip = self.main()
        self.planted()
        self.pushing.work(self.config(), NOW + 1)
        self.assertEqual(self.health(NOW + 2)[0][0], "push red")
        git(self.repo, "reset", "-q", "--hard", tip)
        self.assertEqual(self.health(NOW + 3), [])
        self.assertEqual(self.pushing.work(self.config(), NOW + 4), [])

    def test_the_vault_is_told_once_of_each_thing_and_later_where_it_could_not_be(self):
        self.to()
        self.setup()
        self.planted()
        with mock.patch.object(self.floor, "send", side_effect=OSError("full")):
            self.pushing.work(self.config(), NOW)
        self.assertEqual(self.letters(), [])
        self.pushing.work(self.config(), NOW + HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.merged({"notes.txt": "two\n"}, NOW + HOUR)
        self.pushing.work(self.config(), NOW + 2 * HOUR)
        self.assertEqual(len(self.letters()), 1, "the branch moved on, and nothing new was found")
        self.planted("more.py")
        self.pushing.work(self.config(), NOW + 3 * HOUR)
        self.assertEqual(len(self.letters()), 2)

    def test_an_origin_that_is_not_the_remote_says_nothing_of_it(self):
        self.planted()
        mirror = os.path.join(self.root, "mirror.git")
        subprocess.run(["git", "clone", "-q", "--bare", self.repo, mirror], check=True)
        git(self.repo, "remote", "add", "origin", mirror)
        git(self.repo, "fetch", "-q", "origin")
        self.to()
        self.setup()
        self.assertIn("the scan found", self.pushing.work(self.config(), NOW)[0][1])
        git(self.repo, "remote", "set-url", "origin", self.remote)
        self.assertRegex(self.pushing.work(self.config(), NOW + HOUR)[0][1], "^pushed", "this one has it already, git says")

    def test_a_submodule_that_is_not_checked_out_there_holds_no_push(self):
        self.to()
        self.setup()
        git(self.repo, "update-index", "--add", "--cacheinfo", "160000,%s,libs/parts" % ("1" * 40))
        git(self.repo, "commit", "-q", "-m", "a library")
        self.assertRegex(self.pushing.work(self.config(), NOW)[0][1], "^pushed")

    def test_one_space_s_trouble_keeps_no_other_from_its_push(self):
        parts = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", parts], check=True)
        self.to()
        self.parts(parts)
        self.setup()
        import merging
        scan = merging.scan

        def broken(config, space, *a, **kw):
            if space == "parts":
                raise OSError("no room")
            return scan(config, space, *a, **kw)
        with mock.patch.object(merging, "scan", broken):
            got = dict(self.pushing.work(self.config(), NOW))
        self.assertEqual((got["parts"], got["store"][:6]), ("not pushed: OSError: no room", "pushed"))
        self.assertIn("no room", self.health()[0][1])
        self.pushing.work(self.config(), NOW + HOUR)
        self.parts(parts + "-2")
        self.merged({"notes.txt": "two\n"}, NOW + HOUR)
        self.assertEqual([n for n, _ in self.pushing.work(self.config(), NOW + 2 * HOUR)], ["store"], "it is set up as it was")
        self.assertIn("nothing of parts is pushed", self.health(NOW + 2 * HOUR)[0][1])

    def test_a_tag_s_own_message_is_scanned(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        git(self.repo, "tag", "-a", "-m", "with ghp_" + "a1B2" * 9, "v0.1.0")
        self.assertIn("the message of the tag v0.1.0: a key", self.pushing.work(self.config(), NOW + 1)[0][1])
        self.assertEqual(self.there("v0.1.0"), None)
        git(self.repo, "tag", "-f", "-a", "-m", "the first", "v0.1.0")
        self.assertIn("with v0.1.0", self.pushing.work(self.config(), NOW + HOUR)[0][1])

    def test_a_message_can_be_allowed_by_its_name(self):
        self.to()
        self.setup()
        key = "with ghp_" + "a1B2" * 9
        self.write(self.repo, {"notes.txt": "two\n"})
        self.commit(self.repo, key)
        git(self.repo, "tag", "-a", "-m", key, "v0.1.0")
        said = self.pushing.work(self.config(), NOW)[0][1]
        self.assertIn("the message of commit %s: " % self.main()[:12], said)
        self.to(scan_allows=["commit/" + self.main()[:12], "tag/v0.1.0"])
        self.assertIn("with v0.1.0", self.pushing.work(self.config(), NOW + HOUR)[0][1])

    def test_a_halt_stops_it(self):
        self.to()
        self.setup()
        import halt
        with mock.patch.object(halt, "door", return_value="halted"):
            self.assertEqual(self.pushing.work(self.config(), NOW), [])
            self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=lambda c: self.fail("halted")), [])


if __name__ == "__main__":
    unittest.main()
