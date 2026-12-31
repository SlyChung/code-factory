#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): a space whose branch is red, and what holds up one order alone.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_red.py'
"""
import glob
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402


class RedAlready(Space):
    def test_a_branch_that_is_red_blames_no_order_and_takes_the_one_that_puts_it_right(self):
        self.write(self.repo, {"broken.txt": "x\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="test ! -e broken.txt && %s" % TESTED)
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        os.remove(self.at(b) + "/broken.txt")
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        said = self.merge(NOW + 2)
        self.assertIn((b, "merged"), said)
        self.assertIn("does not pass on its branch main without this order either", dict(said)[a])
        self.assertEqual(self.merge(NOW + 3), [(a, "merged")])

    def test_the_one_that_puts_it_right_can_be_picked(self):
        import theloop
        for most in (1, 2):
            with self.subTest(most=most):
                self.space("store", "builders", test="test ! -e broken.txt && %s" % TESTED, orders_at_once=most)
                self.write(self.repo, {"broken.txt": "x\n"})
                self.commit(self.repo, "the owner's own")
                held = [self.picked("%s-%d-thing" % (w, most)) for w in ("one", "another")[:most]]
                for n, a in enumerate(held):
                    self.confirmed(a, {"%s.txt" % a: "two\n"}, now=NOW + n)
                b = self.order("mending-%d" % most)
                ahead = lambda oid: theloop.merging_ahead(self.board.load(self.vault), self.o(oid))
                self.assertEqual(ahead(b), held[0])
                self.merge(NOW + 2)
                self.assertIsNone(ahead(b))
                self.do("pick", b, now=NOW + 3)
                os.remove(self.at(b) + "/broken.txt")
                self.confirmed(b, {"more-%d.txt" % most: "x\n"}, now=NOW + 4)
                late = self.order("late-%d" % most)
                self.assertIn(ahead(late), held + [b], "one more place, no two")
                self.merge(NOW + 5)
                self.merge(NOW + 6)
                self.assertEqual({self.o(x)["status"] for x in held + [b]}, {"done"})
                self.board._order_change(self.vault, late, "kit", NOW + 7, "withdraw", lambda rec, o: o.update(status="withdrawn"))
                self.assertNotIn("red", self.o(held[0])["merge"])

    def test_a_branch_whose_suite_never_ends_blames_no_order(self):
        import copies
        real = copies.tests
        self.space("store", "builders", test="sleep 9")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        with mock.patch.object(copies, "tests", lambda *w, **k: real(*w, **dict(k, minutes=0.01))):
            self.assertIn("without this order either: it was stopped", self.merge()[0][1])
        self.assertLess(os.path.getsize(self.merging._file(self.config(), "store", ".log")), 2000)

    def test_a_suite_that_needs_what_git_ignores_is_told_the_same_way(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "the owner's own")
        self.write(self.repo, {".env": "PORT=1\n"})
        self.space("store", "builders", test="test -e .env && grep -qx one notes.txt")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("sent back: ", self.merge()[0][1])
        self.assertEqual(git(self.at(a), "rev-parse", "--abbrev-ref", "HEAD"), self.o(a)["copy"]["name"])

    def test_the_tests_of_the_repair_go_in_first(self):
        self.write(self.repo, {"broken.txt": "x\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="test ! -e broken.txt && %s" % TESTED)
        a = self.picked("test-the-mending", kind="tests")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(a, "merged")])
        self.assertEqual(self.main(), self.o(a)["report"]["commit"])

    def test_a_lock_a_stopped_suite_left_takes_no_branch_for_red(self):
        self.space("store", "builders", test="if [ -e bad.txt ]; then touch $(git rev-parse --git-path index.lock); exit 1; fi; %s" % TESTED)
        a = self.picked(kind="tests")
        self.confirmed(a, {"bad.txt": "x\n"})
        self.assertIn("sent back: ", dict(self.merge())[a])

    def test_a_suite_that_takes_its_own_scratch_folder_away(self):
        self.space("store", "builders", test="rm -rf $TMPDIR; test ! -e bad.txt && " + TESTED.replace("python3 -m", "TMPDIR=/tmp python3 -m"))
        a = self.picked()
        self.confirmed(a, {"bad.txt": "x\n"})
        self.assertIn("sent back: ", dict(self.merge())[a])

    def test_what_git_cannot_clean_is_set_aside_and_made_again(self):
        self.write(self.repo, {".gitignore": "built\n"})
        self.commit(self.repo, "what is ignored")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.write(self.at(a), {"built/x": "1\n"})
        os.chmod(self.at(a) + "/built", 0o500)
        with mock.patch.object(self.copies, "opened"):          # as where it is another user's
            self.assertEqual(self.merge(), [(a, "merged")])
        aside = glob.glob(self.at(a) + ".broken-*")
        self.assertEqual(len(aside), 1)
        os.chmod(aside[0] + "/built", 0o700)

    def test_the_first_python_of_a_space_in_another_language_holds_up_no_other(self):
        git(self.repo, "rm", "-rq", "src", "tests")
        self.write(self.repo, {"index.js": "1\n"})
        self.commit(self.repo, "no Python")
        self.space("store", "builders", test="true")
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"scripts/release.py": "x = 1\n"})
        self.confirmed(b, {"other.js": "2\n"}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("spaces.store.source", said[a])
        self.assertEqual(said[b], "merged")

    def test_a_disk_the_suite_s_own_folder_filled(self):
        self.space("store", "builders", test="touch $TMPDIR/big; echo No space left on device; exit 1")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        usage = shutil.disk_usage

        def left(p):
            return usage(p)._replace(free=0 if glob.glob(os.path.join(tempfile.gettempdir(), "copy-*-kit-*", "**", "big"), recursive=True) else 1 << 40)
        with mock.patch.object(shutil, "disk_usage", left):
            self.assertIn("waits: the disk filled up", dict(self.merge())[a])

    def test_one_git_cannot_merge_holds_up_no_other(self):
        a, b, c = self.picked("one-thing"), self.picked("another-thing"), self.picked("a-third-thing")
        name = self.o(a)["copy"]["name"]
        git(self.at(a), "checkout", "-q", "--orphan", "new")
        git(self.at(a), "commit", "-q", "-m", "from nothing")
        git(self.at(a), "branch", "-q", "-M", "new", name)
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(c, {"notes.txt": "three\n"}, now=NOW + 1)
        self.board._order_change(self.vault, c, "kit", NOW + 1, "test", lambda rec, o: o["report"].update(commit="b" * 40))
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 2)
        d = self.picked("a-fourth-thing", risk=["contract"])
        self.confirmed(d, {"notes.txt": "four\n"}, now=NOW + 2)
        self.space("shop", "builders", relies_on=["store"])
        said = dict(self.merge(NOW + 3))
        self.assertIn("sent back: its branch shares no commit with main", said[a])
        self.merging.merging_pass(self.config(), NOW + 4, start=lambda *w: None)
        import floor
        found = [f for f in floor.findings(self.config()) if f["letter"] == "merging"]
        self.assertEqual(({f["cause"]["order"] for f in found}, all(floor.cause_stands(self.config(), f) for f in found)), ({c, d}, True), "each is on Health")
        self.assertEqual(said[b], "merged")
        self.assertIn("waits: ", said[c])

    def test_a_board_that_cannot_be_written_is_a_merge_that_waits(self):
        import housekeep
        for what, said in (("suite", "sent back"), ("scan", "stuck"), ("done", "merged"), ("red", "waits")):
            with self.subTest(what=what):
                self.space("store", "builders", test="test ! -e %s.txt && %s" % ("broken" if what == "red" else "bad", TESTED))
                if what == "red":
                    self.write(self.repo, {"broken.txt": "x\n"})
                    self.commit(self.repo, "the owner's own")
                a = self.picked("%s-thing" % what)
                self.confirmed(a, {{"suite": "bad.txt", "scan": "conf/.env"}.get(what, what + ".txt"): "A=1\n"})
                with mock.patch.object(self.board, "_order_change", side_effect=OSError("the vault is locked")):
                    self.assertEqual(self.merge(), [(a, "waits: OSError: the vault is locked")])
                self.assertEqual(self.merging.read_state(self.config(), "store")["waits"]["order"], a)
                self.assertTrue(self.merge()[0][1].startswith(said))
        with mock.patch.object(housekeep, "to_merge", return_value=[(self.repo, {})]), mock.patch.object(housekeep, "as_order", return_value={"id": "h"}), \
                mock.patch.object(self.merging, "merge", side_effect=self.merging.Back("suite", "red")), \
                mock.patch.object(housekeep, "merged", side_effect=OSError("no room")):
            self.assertEqual(self.merging._housekeeping(self.config(), "store", {}, lambda: NOW, lambda: None), ("h", "waits: OSError: no room"))

    def test_a_suite_that_does_not_count_without_the_order_either_blames_none(self):
        import copies
        real = copies.tests

        def elsewhere(*w, **k):
            got = real(*w, **k)
            got.why = "it loaded store's module clock from /elsewhere, not from the copy at x"
            return got
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        with mock.patch.object(copies, "tests", elsewhere):
            self.assertIn("waits: the suite of store does not pass on its branch main without this order either: it does not count", self.merge()[0][1])

    def test_a_space_the_inspector_never_checked_is_not_checked_from_nothing(self):
        done = {("r", "a"): "b", ("s", "x"): "y", ("r", "b"): "c"}
        self.assertEqual([self.merging.past(done, r, c) for r, c in (("r", None), ("r", "b"), ("t", None), ("t", "z"))], ["c", "c", None, "z"])

    def test_the_owner_s_run_of_a_requirement_waits_for_the_merge(self):
        import fleetruns
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o["rulings"][-1].update(runs=["t1302-r1"]))

        def ask(cwd):
            f = {"order": a, "--command": "true", "--why": "the root test", "--where": "its row", "--cwd": cwd, "--user": "root", "--changes": "nothing",
                 "--undo": "nothing", "--batch": "p1-clock1-close"}
            return self.board.request_run(self.config(), f, "inspector", NOW)
        with self.assertRaisesRegex(self.board.Refused, "own copy goes once it is merged"):
            ask(self.at(a))
        rid = ask(self.repo)
        held = lambda: fleetruns.held_by(self.config(), {"fields": {}, "id": rid})
        self.assertEqual(held(), [(a, "which is not merged yet")])
        b = self.order("another-thing")
        was = self.o(a)
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(status="withdrawn"))
        self.assertEqual(held(), [(a, "which is withdrawn")])
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(replaced_by=b))
        self.assertEqual(held(), [(b, "which is open")])
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: (o.pop("replaced_by"), o.update(status=was["status"])))
        self.merge()
        self.assertEqual((self.o(a)["status"], held()), ("done", []))

    def test_an_untracked_file_in_the_way_holds_up_its_order_alone_and_runs_no_suite(self):
        self.space("store", "builders", test="echo ran >> %s/ran; %s" % (self.root, TESTED))
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.write(self.repo, {"more.txt": "the owner's\n"})
        self.confirmed(a, {"more.txt": "x\n"})
        self.confirmed(b, {"notes.txt": "two\n"}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("holds more.txt, which nobody committed", said[a])
        self.assertEqual(said[b], "merged")
        with open(self.root + "/ran") as h:
            self.assertEqual(h.read(), "ran\n")
        os.remove(self.repo + "/more.txt")
        self.assertEqual(self.merge(NOW + 3), [(a, "merged")])

    def test_nor_is_one_git_ignores_or_one_where_a_folder_goes_written_over(self):
        self.space("store", "builders", test="echo ran >> %s/ran; %s" % (self.root, TESTED))
        self.write(self.repo, {".gitignore": "local.json\n"})
        self.commit(self.repo, "the owner's own")
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.write(self.repo, {"local.json": "mine\n", "reports": "mine\n"})
        self.confirmed(a, {".gitignore": "x\n", "local.json": "theirs\n"})
        self.confirmed(b, {"reports/daily.txt": "x\n"}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("holds local.json, which nobody committed", said[a])
        self.assertIn("holds reports, which nobody committed", said[b])
        self.assertFalse(os.path.exists(self.root + "/ran"))
        with open(self.repo + "/local.json") as h:
            self.assertEqual(h.read(), "mine\n")

    def test_what_housekeeping_left_is_said_though_the_copy_cannot_go(self):
        import floor
        import housekeep
        with housekeep._locked(self.config()) as runs:
            runs[self.repo] = {"branch": "housekeeping-1", "trade": "builders", "space": "store", "head": self.main(), "slot": 1, "started": NOW,
                               "outcome": "merging", "commit": self.main()}
        with mock.patch.object(self.copies, "take_away", side_effect=OSError("no room")), self.assertRaises(OSError):
            housekeep.merged(self.config(), self.repo, NOW, "it is red")
        self.merging.merging_pass(self.config(), NOW + 1, start=lambda *w: None)
        self.assertIn("is not merged: it is red", floor.findings(self.config())[0]["what"])

    def test_a_package_with_no_init_counts(self):
        for folder, name in (("", "shelf"), ("src/", "rack")):
            with self.subTest(folder=folder):
                a = self.picked("%s-thing" % name)
                self.confirmed(a, {"%s%s/tick.py" % (folder, name): "N = 1\n", "docs/conf.py": "x = 1\n",
                                   "tests/test_clock.py": "import unittest\nfrom %s import tick\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n"
                                                          "        self.assertEqual(tick.N, 1)\n" % name})
                self.assertEqual(self.merge(), [(a, "merged")])
        self.assertNotIn("docs", self.copies.modules(self.repo))


if __name__ == "__main__":
    unittest.main()
