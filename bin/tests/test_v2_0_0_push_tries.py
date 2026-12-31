#!/usr/bin/env python3
"""v2.0.0 (part 3, K3): a push that fails, dies or takes long: when it is tried again, what is not done twice, and what waits on it.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_push_tries.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_pushing as P  # noqa: E402

HOUR, NOW, git = P.HOUR, P.NOW, P.git


class Tries(P.Pushing):
    def test_a_vault_with_no_record_yet_holds_no_push(self):
        self.to()
        self.setup()
        with mock.patch.object(self.board, "exists", return_value=False), mock.patch.object(self.board, "load", side_effect=OSError("no record")):
            self.assertRegex(self.pushing.work(self.config(), NOW)[0][1], "^pushed")

    def test_a_whole_history_is_scanned_once(self):
        import merging
        self.to()
        far = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", far], check=True)
        self.parts(far)
        self.setup()
        with mock.patch.object(merging, "scan", wraps=merging.scan) as scan, mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")):
            self.pushing.work(self.config(), NOW)
            self.assertEqual([c.args[1] for c in scan.call_args_list], ["store", "parts"])
            self.pushing.work(self.config(), NOW + HOUR)
            self.assertEqual(scan.call_count, 2, "found clean, and the push failed")
            self.planted()
            self.pushing.work(self.config(), NOW + 2 * HOUR)
            self.merged({"notes.txt": "two\n"}, NOW + 2 * HOUR)
            self.pushing.work(self.config(), NOW + 2 * HOUR + 60)
            self.assertEqual([c.args[1] for c in scan.call_args_list[2:]].count("store"), 2, "the merge's own and one before the push: what was found is not looked for at each commit")
        at = os.path.join(self.root, "builders", "parts")
        self.write(at, {"parts.txt": "y\n"})
        self.commit(at)
        self.pushing.work(self.config(), NOW + 9 * HOUR)
        self.to(scan_allows=["conf.py"])
        self.assertRegex(dict(self.pushing.work(self.config(), NOW + 9 * HOUR + 90))["store"], "^pushed", "allowed: tried at once")

    def test_a_try_that_was_killed_is_a_failed_one(self):
        self.to()
        self.setup()

        class Killed(BaseException):
            pass
        for n in (0, 1):
            with mock.patch.object(self.pushing, "through_helper", side_effect=Killed), self.assertRaises(Killed):
                self.pushing.work(self.config(), NOW + n * HOUR)
            self.assertIn("ended before it could say how", self.health(NOW + n * HOUR + 60)[0][1])
            self.assertEqual(self.pushing.due(self.config(), NOW + n * HOUR + 60), [], "it waits as another would")
        self.assertEqual(self.health(NOW + 25 * HOUR)[0][0], "push red")
        self.assertRegex(self.pushing.work(self.config(), NOW + 25 * HOUR)[0][1], "^pushed")
        self.assertEqual(self.health(NOW + 25 * HOUR), [])

    def test_one_killed_after_long_waits_from_when_it_is_found(self):
        self.to()
        self.setup()

        class Killed(BaseException):
            pass
        with mock.patch.object(self.pushing, "through_helper", side_effect=Killed), self.assertRaises(Killed):
            self.pushing.work(self.config(), NOW)
        self.health(NOW + 2 * HOUR)
        self.assertEqual(self.pushing.due(self.config(), NOW + 2 * HOUR + 290), [])
        self.assertEqual(len(self.pushing.due(self.config(), NOW + 2 * HOUR + 301)), 1)

    def test_what_was_clean_under_other_rules_is_scanned_again(self):
        import merging
        self.to(scan_allows=["conf.py"])
        self.setup()
        self.planted()
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")):
            self.assertIn("no way there", self.pushing.work(self.config(), NOW)[0][1])
        self.to(scan_allows=[])
        self.assertIn("the scan found", self.pushing.work(self.config(), NOW + HOUR)[0][1])
        self.to(scan_allows=["conf.py"])
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")), mock.patch.object(merging, "scan", wraps=merging.scan) as scan:
            self.pushing.work(self.config(), NOW + 3 * HOUR)
            self.write(self.root, {"builders/.env": "SHOP_PASSWORD=kettle-and-lamp\n"})
            self.pushing.work(self.config(), NOW + 5 * HOUR)
            self.assertEqual(scan.call_count, 1, "the rules it was found clean under first; a file of secrets written since asks again")
            with mock.patch.object(merging, "MOST_BYTES", 10 ** 6):
                self.pushing.work(self.config(), NOW + 7 * HOUR)
            self.assertEqual(scan.call_count, 2, "a release that looks for more")

    def test_a_slow_push_holds_no_other_space_back(self):
        self.to()
        far = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", far], check=True)
        self.parts(far)
        self.setup()
        begun, helper = [], self.pushing.through_helper

        def slow(config, name):
            if name == "store":
                self.pushing.pushing_pass(config, NOW, start=lambda c, n: begun.append(n))
                self.assertEqual(self.pushing.work(config, NOW, only="parts")[0][1][:6], "pushed")
            return helper(config, name)
        with mock.patch.object(self.pushing, "through_helper", slow):
            self.assertRegex(self.pushing.work(self.config(), NOW, only="store")[0][1], "^pushed")
        self.assertEqual(begun, ["parts"], "the store's own is under way")
        self.assertEqual({n: x["pushed"] is not None for n, x in self.pushing.read_state(self.config())["spaces"].items()}, {"store": True, "parts": True})

    def test_the_wait_after_a_long_try_is_from_its_end(self):
        self.to()
        self.setup()
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")), mock.patch.object(self.pushing.time, "monotonic", side_effect=[0, 7200]):
            self.pushing.work(self.config(), NOW)
        self.assertEqual(self.pushing.due(self.config(), NOW + 7200 + 290), [])
        self.assertEqual(len(self.pushing.due(self.config(), NOW + 7200 + 301)), 1)

    def test_what_git_lfs_holds_is_not_said_to_be_pushed(self):
        self.write(self.repo, {"art/.gitattributes": "*.bin filter=lfs diff=lfs merge=lfs -text\n"})
        self.commit(self.repo)
        self.to()
        self.setup()
        self.assertIn("it keeps files in Git LFS", self.pushing.work(self.config(), NOW)[0][1])
        self.assertIsNone(self.there())

    def test_another_remote_has_no_failure_of_the_last_one_s(self):
        self.to()
        self.setup()
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")):
            self.pushing.work(self.config(), NOW)
            self.space("store", "builders", **self.more)
            self.health(NOW + 30 * HOUR)
            self.to()
            self.assertEqual(self.health(NOW + 60 * HOUR), [], "taken out and put back: nothing was tried since")
            self.pushing.work(self.config(), NOW + 60 * HOUR)
            self.to(self.remote + "-2")
            self.assertFalse([w for _, w in self.health(NOW + 90 * HOUR) if "no way there" in w])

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


if __name__ == "__main__":
    unittest.main()
