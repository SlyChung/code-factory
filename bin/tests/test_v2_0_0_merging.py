#!/usr/bin/env python3
"""v2.0.0 (part 3, K2): the kit merges what was confirmed, one order at a time for each space, and the space's branch is never red.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging.py'
"""
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import CLOCK, NOW, TEST, TESTED, Space, git  # noqa: E402


class Merged(Space):
    def test_confirmed_then_merged_then_done(self):
        oid = self.picked()
        sha = self.confirmed(oid, {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        self.assertEqual((self.o(oid)["status"], self.main() == sha), ("confirmed", False))
        at = self.at(oid)
        self.assertEqual(self.merge(), [(oid, "merged")])
        o = self.o(oid)
        self.assertEqual((o["status"], o["merge"]["commit"], self.main()), ("done", sha, sha), "nothing had moved: no merge commit")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertFalse(os.path.exists(at))
        self.assertNotIn(oid, git(self.repo, "branch"))

    def test_an_order_after_another_waits_for_its_merge_and_starts_from_it(self):
        a = self.picked("one-thing")
        b = self.order("another-thing", after=[a])
        self.confirmed(a, {"notes.txt": "two\n"})
        rec = self.board.load(self.vault)
        self.assertEqual(self.board.unresolved(rec, rec.orders[b]), [("order", a)])
        self.merge()
        rec = self.board.load(self.vault)
        self.assertEqual(self.board.unresolved(rec, rec.orders[b]), [])
        self.do("pick", b)
        with open(os.path.join(self.at(b), "notes.txt")) as h:
            self.assertEqual(h.read(), "two\n")

    def test_two_ready_at_once_both_go_in_the_second_with_the_first_in_it(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        first = self.confirmed(b, {"notes.txt": "two\n"}, now=NOW)
        second = self.confirmed(a, {"more.txt": "x\n"}, now=NOW + 5)
        self.assertEqual(self.merge(NOW + 9), [(b, "merged"), (a, "merged")])
        self.assertEqual(git(self.repo, "log", "-1", "--format=%P").split(), [second, first])
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s"), "Merge main into %s" % a)

    def test_a_conflict_sends_it_back_naming_where_and_is_no_denial(self):
        import places
        import score
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        sha = self.confirmed(b, {"notes.txt": "three\n"}, now=NOW + 1)
        got = self.merge(NOW + 2)
        self.assertEqual(got[0], (a, "merged"))
        self.assertIn("sent back: it conflicts with what main holds now, in notes.txt", got[1][1])
        o = self.o(b)
        self.assertEqual((o["status"], o["merge"]["back"], o["merge"]["kind"], [r["verdict"] for r in o["rulings"]]), ("open", 1, "conflict", ["confirm"]))
        self.assertTrue(score.came_back(o))
        self.assertEqual(places.order_class(self.board.load(self.vault), o), 0, "first on its list")
        self.assertEqual((git(self.at(b), "rev-parse", "HEAD"), git(self.at(b), "branch", "--show-current")), (sha, b))
        self.assertEqual(git(self.at(b), "status", "--porcelain"), "")
        self.do("pick", b, now=NOW + 3)
        import inspections
        self.assertIn("came back from its merge (1 of 3): it conflicts", "\n".join(inspections.brief(self.config(), b)))
        git(self.at(b), "merge", "-q", "-s", "ours", "main", "-m", "both")
        new = git(self.at(b), "rev-parse", "HEAD")
        self.do("done", b, "--commit", new, now=NOW + 4)
        self.assertFalse(score.came_back(self.o(b)))
        text = "\n".join(inspections.brief(self.config(), b))
        self.assertIn("confirmed before, at %s" % sha[:12], text)
        self.assertIn("inspect only what changed since", text)

    def test_a_red_suite_sends_it_back_and_the_branch_stays_green(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        self.confirmed(b, {"tests/test_more.py": TEST % 1}, now=NOW + 1)
        got = self.merge(NOW + 2)
        self.assertEqual(got[0], (a, "merged"))
        self.assertIn("sent back: the suite of store, with the newest main in it: it failed (exit 1)", got[1][1])
        self.assertEqual(self.main(), self.o(a)["merge"]["commit"])
        self.assertEqual(git(self.at(b), "log", "-1", "--format=%s"), "Merge main into %s" % b, "its room goes on from the merge")

    def test_three_times_back_is_stuck_and_the_owner_frees_it(self):
        self.space("store", "builders", test="grep -qx one notes.txt")
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        for n in (1, 2, 3):
            self.do("done", oid, "--commit", sha, now=NOW + 10 * n)
            self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW + 10 * n)
            self.merge(NOW + 10 * n + 1)
            if n < 3:
                self.do("pick", oid, now=NOW + 10 * n + 2)
        o = self.o(oid)
        self.assertEqual((o["status"], o["stuck_by"]), ("stuck", "merge"))
        self.assertIn("came back from its merge 3 times", o["stuck"])
        self.do("free", oid)
        self.assertEqual((self.o(oid)["status"], self.o(oid)["merge"]["from"]), ("open", 3))

    def test_a_suite_that_ran_on_other_code_does_not_let_it_in(self):
        oid = self.picked()
        self.confirmed(oid, {"tests/test_clock.py": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n        pass\n"})
        self.assertIn("it does not count: it loaded none of store's modules", self.merge()[0][1])

    def test_a_space_with_no_test_command_waits_and_says_so(self):
        self.space("store", "builders")
        oid, was = self.picked(), self.main()
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("waits: it has no test command (spaces.store.test)", self.merge()[0][1])
        self.assertEqual((self.o(oid)["status"], self.main()), ("confirmed", was))
        import floor
        self.assertEqual(self.merging.merging_pass(self.config(), NOW + 1, start=lambda *a: self.fail("too soon")), [])
        self.assertIn("waits to be merged into store", floor.findings(self.config())[0]["what"])
        begun = []
        self.merging.merging_pass(self.config(), NOW + 400, start=lambda c, s: begun.append(s))
        self.assertEqual(begun, ["store"])
        self.space("store", "builders", test=TESTED)
        self.assertEqual(self.merge(NOW + 401), [(oid, "merged")])
        floor.clear_findings(self.config(), NOW + 402)
        self.assertEqual(floor.findings(self.config()), [])

    def test_the_space_s_folder_with_somebody_s_changes_waits(self):
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.write(self.repo, {"notes.txt": "mine\n"})
        self.assertIn("has changes nobody committed", self.merge()[0][1])
        with open(os.path.join(self.repo, "notes.txt")) as h:
            self.assertEqual(h.read(), "mine\n")
        git(self.repo, "checkout", "-q", "--", "notes.txt")
        git(self.repo, "switch", "-q", "-c", "aside")
        self.assertIn("is not on its branch main", self.merge()[0][1])

    def test_the_branch_moves_while_the_suite_runs(self):
        oid = self.picked()
        self.confirmed(oid, {"more.txt": "x\n"})
        real, moved = self.merging._suites, []

        def suites(*args):
            relied = real(*args)
            if not moved:
                self.write(self.repo, {"notes.txt": "the owner's\n"})
                moved.append(self.commit(self.repo, "by hand"))
            return relied
        with mock.patch.object(self.merging, "_suites", suites):
            self.assertEqual(self.merge(), [(oid, "merged")])
        self.assertIn(moved[0], git(self.repo, "log", "-1", "--format=%P").split())
        self.assertEqual(git(self.repo, "show", "main:notes.txt") + git(self.repo, "show", "main:more.txt"), "the owner'sx")

    def test_stopped_between_any_two_steps_and_begun_again(self):
        """Nothing is merged twice, and nothing is lost."""
        class Stop(BaseException):
            pass
        for at in ("_copy_at", "_bring_in", "scan", "_suites", "write_state", "_say_merged", "_done", "after the board", "take_away"):
            with self.subTest(stopped_after=at):
                oid = self.picked("one-thing")
                other = self.confirmed(oid, {"%s.txt" % at.strip("_").replace(" ", "-"): at})
                where, name = (self.copies, at) if at == "take_away" else (self.board, "_order_change") if at == "after the board" else (self.merging, at)
                real = getattr(where, name)

                def then_stop(*args, **kw):
                    real(*args, **kw)
                    raise Stop()
                before = self.main()
                with mock.patch.object(where, name, then_stop), self.assertRaises(Stop):
                    self.merge()
                self.merge(NOW + 1)
                self.merging.merging_pass(self.config(), NOW + 2, start=lambda *a: self.fail("nothing waits"))
                self.assertEqual((self.o(oid)["status"], self.main()), ("done", other))
                self.assertEqual(self.merging.merged(self.config()).get((self.repo, before)), other)
                self.assertEqual(os.listdir(os.path.join(self.root, "_copies", "store")), [])
        with open(os.path.join(self.root, "_tools", "merging", "merged.jsonl")) as h:
            self.assertEqual(len(h.readlines()), 9)

    def test_a_halt(self):
        import halt
        oid, was = self.picked(), self.main()
        self.confirmed(oid, {"notes.txt": "two\n"})
        real = self.merging._suites

        def suites(*args):
            real(*args)
            shut.append("halted")
        shut = []
        with mock.patch.object(halt, "door", lambda config: shut and shut[0] or None):
            with mock.patch.object(self.merging, "_suites", suites):
                self.assertEqual(self.merge(), [], "halted while the suite ran: the branch is not moved")
            self.assertEqual((self.o(oid)["status"], self.main()), ("confirmed", was))
            self.assertEqual(self.merge(), [])
        self.assertEqual(self.merge(), [(oid, "merged")])

    def test_one_process_for_each_space(self):
        self.confirmed(self.picked(), {"notes.txt": "two\n"})
        with self.merging.only_one(self.config(), "store") as mine:
            self.assertTrue(mine)
            self.assertEqual(self.merge(), [])
            self.assertEqual(self.merging.merging_pass(self.config(), NOW, start=lambda *a: self.fail("one is at it")), [])

    def test_the_spaces_that_rely_on_a_contract(self):
        self.space("shop", "builders", test="python3 -c 'import clock; assert clock.hour() == 1'", relies_on=["store"], source=[])
        shop = os.path.join(self.root, "builders", "shop")
        os.rename(os.path.join(shop, ".git"), os.path.join(shop, "was"))
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.txt": "x\n"})
        self.commit(shop, "first")
        for risk, back in ((None, False), (["contract"], True)):
            with self.subTest(risk=risk):
                oid = self.picked("one-thing", **({"risk": risk} if risk else {}))
                hour = 2 if risk else 1
                self.confirmed(oid, {"src/clock/__init__.py": CLOCK % hour + "# %s\n" % risk, "tests/test_clock.py": TEST % hour})
                said = self.merge()[0][1]
                self.assertEqual("the suite of shop, which relies on store" in said, back, said)
                self.assertEqual(self.o(oid)["status"], "open" if back else "done")

    def test_the_kit_s_merges_make_no_merge_order(self):
        import theloop
        folder = theloop.merges_dir(self.config())
        os.makedirs(folder, exist_ok=True)

        def by_hand(text):
            self.write(self.repo, {"hand.txt": text})
            sha = self.commit(self.repo, "by hand")
            with open(os.path.join(folder, "store"), "w") as h:
                h.write("%s %s\n" % (sha, self.repo))
            theloop.merge_orders(self.config(), self.board.load(self.vault), NOW)
            return sha, [o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "merge" and o["status"] == "open"]
        first, made = by_hand("1\n")
        self.board.pick(self.vault, made[0]["id"], "inspector", NOW)
        self.board.checked(self.vault, made[0]["id"], first, "inspector", NOW)
        self.confirmed(self.picked(), {"notes.txt": "two\n"})
        self.assertEqual(self.merge()[0][1], "merged")
        theloop.merge_orders(self.config(), self.board.load(self.vault), NOW)
        self.assertEqual([o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "merge" and o["status"] == "open"], [])
        after = self.main()
        second, made = by_hand("2\n")
        self.assertEqual([(o["from"], o["commit"]) for o in made], [(after, second)], "from the kit's merge on: what it ruled on is not listed again")

    def test_a_tests_order_merges_and_its_code_order_starts_from_it(self):
        a = self.picked("test-the-clock", kind="tests")
        b = self.order("build-the-clock", after=[a])
        sha = self.confirmed(a, {"tests/test_more.py": "import clock\n"})
        self.assertEqual(self.o(b)["frozen"]["commit"], sha)
        self.assertEqual(self.merge(), [(a, "merged")])
        self.do("pick", b)
        self.assertTrue(os.path.exists(os.path.join(self.at(b), "tests", "test_more.py")))


class Housekeeping(Space):
    def begun(self):
        import housekeep
        self.hk = housekeep
        repo, why = housekeep.start(self.config(), "builders", NOW)
        self.assertEqual(repo, self.repo, why)
        at = housekeep.last_runs(self.config())[repo]["copy"]
        self.assertIn("in its own copy " + at, why)
        self.assertTrue(at.startswith(os.path.join(os.path.realpath(self.root), "_copies", "store", "housekeeping-")))
        import housekeeping_runs
        self.assertEqual(housekeeping_runs.open_run(self.config(), "builders")[0], at, "where the fence lets the housekeeper write")
        self.assertEqual([r for r, _ in self.copies.check(self.config(), self.board.load(self.vault))], [])
        return at

    def test_what_it_commits_the_kit_merges_and_the_inspector_looks_at(self):
        import theloop
        at = self.begun()
        self.write(at, {"notes.txt": "tidy\n"})
        sha = self.commit(at, "housekeeping: notes")
        self.hk.done(self.config(), "builders", NOW + 60, fixed=["notes.txt: tidy"])
        begun = []
        self.merging.merging_pass(self.config(), NOW + 61, start=lambda c, s: begun.append(s))
        self.assertEqual((begun, self.main() == sha), (["store"], False))
        self.assertEqual(self.merge(NOW + 62)[0][1], "merged")
        self.assertEqual((self.main(), os.path.exists(at)), (sha, False))
        self.assertEqual(self.hk.last_runs(self.config())[self.repo]["outcome"], "returned")
        theloop.merge_orders(self.config(), self.board.load(self.vault), NOW + 63)
        self.assertEqual([o["commit"] for o in self.board.load(self.vault).orders.values() if o.get("kind") == "merge"], [sha])
        self.assertEqual(self.merge(NOW + 64), [])

    def test_one_that_turns_the_suite_red_is_left_on_its_branch(self):
        import floor
        at, was = self.begun(), self.main()
        self.write(at, {"src/clock/__init__.py": CLOCK % 5})
        sha = self.commit(at, "housekeeping: tidy")
        branch = os.path.basename(at)
        self.hk.done(self.config(), "builders", NOW + 60)
        self.assertIn("not merged: the suite of store", self.merge(NOW + 61)[0][1])
        self.assertEqual((self.main(), git(self.repo, "rev-parse", branch)), (was, sha))
        self.assertEqual(floor.findings(self.config()), [], "the watcher's to write, which rewrites them")
        self.merging.merging_pass(self.config(), NOW + 62, start=lambda *w: self.fail("it is over"))
        [found] = floor.findings(self.config())
        self.assertIn("what housekeeping committed in %s is not merged" % self.repo, found["what"])
        log = re.search(r"as (\S+\.log) says", found["what"]).group(1)
        self.assertTrue(log.startswith(self.copies.top(self.config()) + os.sep), "where a room may read")
        self.assertTrue(os.path.isfile(log))
        self.assertEqual(self.copies.unowned(self.config(), self.board.load(self.vault)), [])
        os.utime(log, (NOW - 10**9,) * 2)
        self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertFalse(os.path.exists(log))
        self.assertEqual(self.merge(NOW + 62), [])

    def test_nothing_committed_or_past_its_time(self):
        for late in (False, True):
            with self.subTest(late=late):
                import housekeep
                with housekeep._locked(self.config()) as runs:
                    runs.clear()
                at, was = self.begun(), self.main()
                self.write(at, {"notes.txt": "half\n"})
                if not late:                       # nothing lost with no word: it commits it, or puts it back
                    with self.assertRaisesRegex(self.hk.Refused, "holds what is not committed"):
                        self.hk.done(self.config(), "builders", NOW + 60)
                    git(at, "checkout", "notes.txt")
                self.hk.done(self.config(), "builders", NOW + (86400 if late else 60))
                self.assertEqual(self.hk.last_runs(self.config())[self.repo]["outcome"], "stopped" if late else "returned")
                self.assertEqual("housekeeping past its time" in git(self.repo, "stash", "list"), late, "nothing is lost")
                self.assertEqual((os.path.exists(at), self.main(), self.merge()), (False, was, []))


class Scan(Space):
    def found(self, files, then=None):
        oid = self.picked("one-thing")
        self.write(self.at(oid), files)
        self.commit(self.at(oid))
        was = self.main()
        self.confirmed(oid, then or {"more-%d.txt" % self.board.order_number(oid): "x\n"})
        said = self.merge()[0][1]
        self.assertEqual(self.main() == was, said != "merged")
        return oid, said

    def test_what_must_not_enter_git(self):
        key = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
        self.write(self.root, {"builders/.env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        for files, place, kind in (({"a.py": "x = 1\nkey = '%s'\n" % key}, "a.py:2", "a key, by its shape"),
                                   ({"b.py": "\n\np = 'kettle-and-lamp'\n"}, "b.py:3", "a value of one of the factory's secret files"),
                                   ({"conf/.env": "A=1\n"}, "conf/.env", "a file that holds secrets, by its name"),
                                   ({"old.sqlite": "x"}, "old.sqlite", "a file of data, by its name"),
                                   ({"big.txt": "x" * 6 * 1024 * 1024}, "big.txt", "a file of 6 MB")):
            with self.subTest(place=place):
                oid, said = self.found(files)
                self.assertIn("stuck: ", said)
                self.assertIn(place + " (commit ", said)
                self.assertIn(kind, said)
                self.assertNotIn("kettle", said)
                self.assertNotIn(key, said)
                self.assertEqual((self.o(oid)["status"], self.o(oid)["stuck_by"]), ("stuck", "scan"))
        letters = [n for n in os.listdir(os.path.join(self.config().correspondence, "keeper")) if "scan-found" in n]
        self.assertEqual(len(letters), 5)

    def test_what_one_commit_adds_and_the_next_takes_out_is_in_the_history_too(self):
        oid, said = self.found({"a.py": "-----BEGIN PRIVATE KEY-----\n"}, {"a.py": "x = 1\n"})
        self.assertIn("a.py:1 (commit ", said)

    def test_a_path_the_owner_allows(self):
        self.space("store", "builders", test=TESTED, scan_allows=["tests/data/"])
        oid, said = self.found({"tests/data/old.sqlite": "x"})
        self.assertEqual(said, "merged")


if __name__ == "__main__":
    unittest.main()
