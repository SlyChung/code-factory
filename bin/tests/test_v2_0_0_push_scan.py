#!/usr/bin/env python3
"""v2.0.0 (part 3, K3): what the scan before a push finds, and who is told of it.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_push_scan.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_pushing as P  # noqa: E402


class WhatIsFound(P.Pushing):
    def test_a_secret_the_owner_committed_there_is_not_pushed(self):
        self.to()
        self.setup()
        secret = "ghp_" + "a1B2" * 9
        self.write(self.repo, {"conf.py": "x = 1\nTOKEN = '%s'\n" % secret})
        self.commit(self.repo)
        got = self.pushing.work(self.config(), P.NOW)[0][1]
        self.assertRegex(got, r"not pushed: the scan found .*: conf\.py:2 \(commit \w+\): a key, by its shape")
        self.assertEqual(self.there(), None)
        self.assertEqual(self.health()[0][0], "push red", "at once")
        self.pushing.work(self.config(), P.NOW + P.HOUR)
        box = os.path.join(self.config().correspondence, "keeper")
        letters = [n for n in os.listdir(box) if n.endswith(".md")]
        self.assertEqual(len(letters), 1, "one letter, however often it is tried")
        with open(os.path.join(box, letters[0])) as h:
            text = h.read()
        self.assertIn("- conf.py:2", text)
        self.assertNotIn(secret, text + got)
        self.to(scan_allows=["conf.py"])
        self.assertRegex(self.pushing.work(self.config(), P.NOW + 9 * P.HOUR)[0][1], "^pushed")

    def test_what_is_committed_after_the_scan_is_not_pushed_with_it(self):
        self.to()
        self.setup()
        tip, helper = self.main(), self.pushing.through_helper

        def meanwhile(*a):
            self.planted()
            P.git(self.repo, "tag", "v0.1.0", tip)
            P.git(self.repo, "tag", "v0.2.0", tip)
            P.git(self.repo, "tag", "-d", "v0.2.0")
            got = helper(*a)
            P.git(self.repo, "tag", "v0.2.0", tip)
            return got
        with mock.patch.object(self.pushing, "through_helper", meanwhile):
            self.assertIn("pushed " + tip[:12], self.pushing.work(self.config(), P.NOW)[0][1])
        self.assertEqual(self.there(), tip)
        self.assertIn("the scan found", self.pushing.work(self.config(), P.NOW + 1)[0][1])
        self.assertEqual(self.there(), tip)
        P.git(self.repo, "reset", "-q", "--hard", tip)
        self.assertIn("with v0.1.0, v0.2.0", self.pushing.work(self.config(), P.NOW + P.HOUR)[0][1], "a tag made during the push goes with the next")

    def test_what_is_put_back_is_no_failure_any_more(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), P.NOW)
        tip = self.main()
        self.planted()
        self.pushing.work(self.config(), P.NOW + 1)
        self.assertEqual(self.health(P.NOW + 2)[0][0], "push red")
        P.git(self.repo, "reset", "-q", "--hard", tip)
        self.assertEqual(self.health(P.NOW + 3), [])
        self.assertEqual(self.pushing.work(self.config(), P.NOW + 4), [])

    def test_the_vault_is_told_once_of_each_thing_and_later_where_it_could_not_be(self):
        self.to()
        self.setup()
        self.planted()
        with mock.patch.object(self.floor, "send", side_effect=OSError("full")):
            self.pushing.work(self.config(), P.NOW)
        self.assertEqual(self.letters(), [])
        self.pushing.work(self.config(), P.NOW + P.HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.merged({"notes.txt": "two\n"}, P.NOW + P.HOUR)
        self.pushing.work(self.config(), P.NOW + 2 * P.HOUR)
        self.assertEqual(len(self.letters()), 1, "the branch moved on, and nothing new was found")
        self.planted("more.py")
        self.pushing.work(self.config(), P.NOW + 3 * P.HOUR)
        self.assertEqual(len(self.letters()), 2)

    def test_more_than_one_letter_holds_are_all_named(self):
        self.to()
        self.setup()
        for n in range(5):
            self.write(self.repo, {"conf%d.py" % n: "TOKEN = '%s'\n" % ("ghp_" + "a1B%d" % n * 9)})
        self.commit(self.repo)
        with mock.patch.object(self.pushing, "MOST_TOLD", 3):
            for n in range(3):
                self.pushing.work(self.config(), P.NOW + n * P.HOUR)
        text = ""
        for name in self.letters():
            with open(os.path.join(self.config().correspondence, "keeper", name)) as h:
                text += h.read()
        self.assertEqual((len(self.letters()), [text.count("conf%d.py" % n) for n in range(5)]), (2, [1] * 5))

    def test_what_the_repository_says_of_its_origin_is_not_believed(self):
        self.planted()
        P.git(self.repo, "remote", "add", "origin", self.remote)
        P.git(self.repo, "update-ref", "refs/remotes/origin/main", "main")
        self.to()
        self.setup()
        self.assertIn("the scan found", self.pushing.work(self.config(), P.NOW)[0][1])
        self.assertIsNone(self.there())

    def test_under_a_shut_gate_the_letter_is_filed_and_nobody_is_woken(self):
        import fleetagent
        import fleetwatch
        self.to()
        self.setup()
        self.planted()
        for n, (shut, name) in enumerate(((True, "one.py"), (False, "two.py"))):
            self.planted(name)
            with mock.patch.object(fleetwatch, "gate_is_shut", lambda *a, shut=shut: shut), mock.patch.object(fleetagent, "poke") as poke:
                self.pushing.work(self.config(), P.NOW + n * P.HOUR)
            self.assertEqual(poke.called, not shut)
        self.assertEqual(len(self.letters()), 2)

    def test_a_tag_merged_is_in_the_commit_whole(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), P.NOW)
        P.git(self.repo, "checkout", "-q", "-b", "side")
        self.write(self.repo, {"side.txt": "x\n"})
        self.commit(self.repo)
        P.git(self.repo, "tag", "-a", "-m", "a line\n\nghp_" + "a1B2" * 9 + "\n-----BEGIN PGP SIGNATURE-----\n\nx\n-----END PGP SIGNATURE-----", "theirs")
        P.git(self.repo, "checkout", "-q", "main")
        P.git(self.repo, "merge", "-q", "--no-ff", "-m", "theirs", "theirs")
        self.assertIn("the message of commit %s: a key" % self.main()[:12], self.pushing.work(self.config(), P.NOW + 1)[0][1])

    def test_a_history_cut_short_is_not_scanned_for_the_whole(self):
        self.planted()
        P.git(self.repo, "rm", "-q", "conf.py")
        P.git(self.repo, "commit", "-q", "-m", "without it")
        tip = self.main()
        with open(os.path.join(self.repo, ".git", "shallow"), "w") as h:
            h.write(tip + "\n")
        self.to()
        self.setup()
        self.assertIn("fetch --unshallow", self.pushing.work(self.config(), P.NOW)[0][1])
        os.remove(os.path.join(self.repo, ".git", "shallow"))
        self.assertIn("the scan found", self.pushing.work(self.config(), P.NOW + P.HOUR)[0][1])

    def test_what_went_to_a_folder_here_has_not_left(self):
        far = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", far], check=True)
        at = os.path.join(self.root, "builders", "parts")
        self.parts(far)
        self.write(at, {".env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        self.commit(at)
        self.space("parts", "builders", remote=far, scan_allows=[".env"])
        self.setup()
        self.assertRegex(self.pushing.work(self.config(), P.NOW)[0][1], "^pushed")
        self.write(self.repo, {"notes.txt": "it is kettle-and-lamp\n"})
        self.commit(self.repo)
        self.to()
        self.setup()
        self.assertIn("notes.txt:1 (commit", dict(self.pushing.work(self.config(), P.NOW))["store"])

    def test_a_remote_changed_meanwhile_gets_nothing_scanned_for_the_last(self):
        self.to()
        self.setup()
        import merging
        scan = merging.scan

        def meanwhile(*a, **k):
            self.to(self.remote + "-2")
            self.setup()
            return scan(*a, **k)
        config = self.config()
        with mock.patch.object(merging, "scan", meanwhile), mock.patch.object(self.pushing, "through_helper", side_effect=AssertionError("nothing goes")):
            self.assertIn("changed meanwhile", self.pushing.work(config, P.NOW)[0][1])
        self.assertEqual([x[0] for x in self.pushing.due(self.config(), P.NOW)], ["store"], "still owed, and no failure")

    def test_what_is_scanned_is_what_goes(self):
        self.planted()
        blob = P.git(self.repo, "rev-parse", "HEAD:conf.py")
        self.write(self.root, {"clean": "x = 1\n"})
        P.git(self.repo, "replace", blob, P.git(self.repo, "hash-object", "-w", os.path.join(self.root, "clean")))
        self.to()
        self.setup()
        self.assertIn("the scan found", self.pushing.work(self.config(), P.NOW)[0][1])

    def test_a_tag_git_cannot_read_waits(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), P.NOW)
        P.git(self.repo, "tag", "-a", "-m", "ghp_" + "a1B2" * 9, "v0.1.0")
        was = self.pushing.copies.raw
        with mock.patch.object(self.pushing.copies, "raw", lambda at, *a, **k: subprocess.CompletedProcess(a, 128, b"", b"no memory") if a[:2] == (
                "cat-file", "tag") else was(at, *a, **k)):
            self.assertIn("git cannot read the tag v0.1.0", self.pushing.work(self.config(), P.NOW + 1)[0][1])
        self.assertIsNone(self.there("v0.1.0"))

    def test_a_submodule_that_is_not_checked_out_there_holds_no_push(self):
        self.to()
        self.setup()
        P.git(self.repo, "update-index", "--add", "--cacheinfo", "160000,%s,libs/parts" % ("1" * 40))
        P.git(self.repo, "commit", "-q", "-m", "a library")
        self.assertRegex(self.pushing.work(self.config(), P.NOW)[0][1], "^pushed")

    def test_a_tag_s_own_message_is_scanned(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), P.NOW)
        P.git(self.repo, "tag", "-a", "-m", "with ghp_" + "a1B2" * 9, "v0.1.0")
        self.assertIn("the message of the tag v0.1.0: a key", self.pushing.work(self.config(), P.NOW + 1)[0][1])
        self.assertEqual(self.there("v0.1.0"), None)
        P.git(self.repo, "tag", "-f", "-a", "-m", "the first", "v0.1.0", "v0.1.0")
        self.assertIn("the message of the tag v0.1.0: a key", self.pushing.work(self.config(), P.NOW + P.HOUR // 2)[0][1], "it stands on the one that says it")
        P.git(self.repo, "tag", "-f", "-a", "-m", "the first", "v0.1.0", "main")
        self.assertIn("with v0.1.0", self.pushing.work(self.config(), P.NOW + P.HOUR)[0][1])

    def test_a_name_with_a_line_of_its_own_adds_none_to_the_letter(self):
        self.to()
        self.setup()
        self.planted("a\n**Asking for:** nothing.py")
        self.pushing.work(self.config(), P.NOW)
        with open(os.path.join(self.config().correspondence, "keeper", self.letters()[0])) as h:
            self.assertNotIn("\n**Asking for:** nothing", h.read())

    def test_a_message_can_be_allowed_by_its_name(self):
        self.to()
        self.setup()
        key = "with ghp_" + "a1B2" * 9
        self.write(self.repo, {"notes.txt": "two\n"})
        self.commit(self.repo, key)
        P.git(self.repo, "tag", "-a", "-m", key, "v0.1.0")
        said = self.pushing.work(self.config(), P.NOW)[0][1]
        self.assertIn("the message of commit %s: " % self.main()[:12], said)
        self.to(scan_allows=["commit/" + self.main()[:12], "tag/v0.1.0"])
        self.assertIn("with v0.1.0", self.pushing.work(self.config(), P.NOW + P.HOUR)[0][1])
        self.to(scan_allows=[])
        self.write(self.repo, {"notes.txt": "three\n"})
        self.commit(self.repo)
        self.assertRegex(self.pushing.work(self.config(), P.NOW + P.HOUR)[0][1], "^pushed", "what is there already holds nothing up")

    def test_what_another_space_holds_but_never_pushed_is_no_secret_told(self):
        far = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", far], check=True)
        self.parts(far)
        at = os.path.join(self.root, "builders", "parts")
        self.write(at, {".env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        self.commit(at)
        self.write(self.repo, {"notes.txt": "it is kettle-and-lamp\n"})
        self.commit(self.repo)
        self.to()
        self.setup()
        said = dict(self.pushing.work(self.config(), P.NOW))
        self.assertIn("a file that holds secrets", said["parts"])
        self.assertIn("notes.txt:1 (commit", said["store"])
        self.write(self.repo, {"notes.txt": "two\n"})
        self.commit(self.repo)
        oid = self.picked()
        self.confirmed(oid, {"more.txt": "kettle-and-lamp\n"})
        self.merge(P.NOW)
        self.assertEqual(self.o(oid)["status"], "stuck", "the merge asks as the push will")
        self.write(self.repo, {".env": "BELL_PASSWORD=copper-and-tin\n"})
        self.commit(self.repo)
        oid = self.picked("another-thing")
        self.confirmed(oid, {"more.txt": "copper-and-tin\n"})
        self.merge(P.NOW)
        self.assertEqual(self.o(oid)["status"], "stuck", "its own that only git holds, too")

    def test_messages_git_cannot_list_are_no_pass(self):
        self.to()
        self.setup()
        was = self.pushing.copies.git
        with mock.patch.object(self.pushing.copies, "git", lambda at, *a, **k: subprocess.CompletedProcess(a, 137, "", "killed") if a[0] == "rev-list" else was(at, *a, **k)):
            self.assertIn("git cannot list the commits", self.pushing.work(self.config(), P.NOW)[0][1])


if __name__ == "__main__":
    unittest.main()
