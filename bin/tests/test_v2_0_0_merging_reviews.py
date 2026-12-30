#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): what the reviews of the merge found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_reviews.py'
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402


class Relied(Space):
    """A contract order, and a space that relies on its own."""

    def test_trouble_in_the_other_space_holds_up_that_order_alone(self):
        self.space("shop", "builders", test="true", relies_on=["store"])
        a = self.picked("one-thing", risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        b = self.picked("another-thing")
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        repo = os.path.join(self.root, "builders", "shop")
        for why, files in (("no copy of shop", None), ("spaces.shop.source", {"back/shop.py": "x = 1\n"})):
            with self.subTest(why=why):
                shutil.rmtree(repo, True)
                os.makedirs(repo)
                git(repo, "init", "-q", "-b", "main")
                if files:
                    self.write(repo, files)
                    self.commit(repo)
                said = dict(self.merge(NOW + 2))
                self.assertIn(why, said[a])
                self.assertEqual(self.o(b)["status"], "done", said)


    def test_a_suite_red_without_the_order_too_is_the_other_space_s(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop, exist_ok=True)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        reads = "python3 -c 'import clock, shop, sys; sys.exit(%s)'"
        for n, (test, said_is) in enumerate(((reads % "1", "does not pass without this order either"), (reads % "clock.hour() != 1", "sent back: the suite of shop"),
                                             ("true", "waits: it loaded none of shop's modules"))):
            with self.subTest(test=test):
                self.space("shop", "builders", test=test, relies_on=["store"])
                a = self.picked("a-thing-%s" % "abc"[n], risk=["contract"])
                self.confirmed(a, {"src/clock/__init__.py": "def hour():\n    return %d\n" % (n + 2),
                                   "tests/test_clock.py": "import unittest\nimport clock\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n        pass\n"})
                self.assertIn(said_is, dict(self.merge(NOW + 2 + n))[a])
                self.board._order_change(self.vault, a, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))


    def test_what_its_own_suite_builds_is_there_for_the_other_s(self):
        shop = os.path.join(self.root, "builders", "shop")
        os.makedirs(shop, exist_ok=True)
        git(shop, "init", "-q", "-b", "main")
        self.write(shop, {"shop.py": "x = 1\n"})
        self.commit(shop)
        self.write(self.repo, {".gitignore": "__pycache__/\nbuilt\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="python3 -c 'import clock' && touch built")
        self.space("shop", "builders", relies_on=["store"], test="python3 -c '%s'" % "; ".join((
            "import clock, shop, os, sys", "at = os.path.dirname(os.path.dirname(os.path.dirname(clock.__file__)))",
            'sys.exit(clock.hour() != 1 or not os.path.exists(at + "/built"))')))
        oid = self.picked(risk=["contract"])
        self.confirmed(oid, {"src/clock/__init__.py": "def hour():\n    return 2\n"})
        self.assertIn("sent back: the suite of shop", self.merge()[0][1])


class Gone(Space):
    """A space whose entry in factory.toml is gone while its orders are in work."""

    def test_what_waits_there_is_said(self):
        import inspections
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.write(self.at(b), {"more.txt": "x\n"})
        self.do("done", b, "--commit", self.commit(self.at(b)))
        config, found = self.config(), []
        config.spaces = {}
        self.assertTrue(inspections.brief(config, b))
        with mock.patch("floor.find", side_effect=lambda c, letter, what, now, cause: found.append(what)):
            self.merging.merging_pass(config, NOW + 1, start=lambda *x: None)
        self.assertEqual(found, ["%s waits to be merged into store, which is no space of factory.toml now: put its entry back" % a])
        self.assertIn("its copy stays", self.copies.take_away(config, self.o(a)))
        import floor
        f = {"cause": {"kind": "merging", "space": "store", "order": a}}
        self.assertTrue(floor.cause_stands(config, f))
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(status="open"))
        self.assertFalse(floor.cause_stands(config, f))


class InUse(Space):
    """The copy of a confirmed order is the kit's alone."""

    def test_the_merge_waits_for_its_room_s_tests_and_none_begin(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        with self.copies.used(self.config(), a) as mine:
            self.assertTrue(mine)
            said = dict(self.merge(NOW + 2))
        self.assertEqual((said[a], said[b]), ("waits: its tests are still being run in its copy, by its room", "merged"))
        for verb in ("test", "submodules"):
            with mock.patch.dict(os.environ, FACTORY_TOML=self.config().path), mock.patch.object(self.board, "caller", return_value=("builders", None)), \
                    self.assertRaisesRegex(Exception, "its copy is the kit's until it is merged"):
                self.copies.body([verb, a], None)
        self.assertEqual(self.merge(NOW + 3), [(a, "merged")])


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
        self.space("store", "builders", test="test -e .env && grep -qx one notes.txt")
        a = self.picked()
        self.write(self.at(a), {".env": "PORT=1\n"})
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

    def test_a_folder_with_an_installed_library_s_name_and_one_of_many_parts(self):
        import copies
        site, folder, told = self.root + "/site", self.repo, self.root + "/told"
        self.write(site, {"alembic/__init__.py": "", "acme/common.py": "", "old/x.py": ""})
        self.write(folder, {"alembic/env.py": "", "acme/store.py": "", "old/x.py": "", "src/deep/er/__init__.py": "", "src/none/data.txt": ""})
        self.assertEqual({"deep"}, copies.modules(folder + "/src") - {"clock"})
        roots, clock = [folder + "/src", folder], folder + "/src/clock/__init__.py"
        for lines, why in (({"clock": clock, "alembic": site + "/alembic/__init__.py"}, None),
                           ({"acme": folder + "/acme\t" + site + "/acme"}, None),
                           ({"old": site + "/old\t" + folder + "/old"}, "it loaded store's module old from %s/old" % site),
                           ({"alembic": site + "/alembic/__init__.py"}, copies.NONE_LOADED),
                           ({"clock": site + "/clock/__init__.py"}, "it loaded store's module clock from")):
            with self.subTest(lines=lines):
                self.write(self.root, {"told": "".join("%s\t%s\n" % x for x in lines.items())})
                got = copies.judged(told, [("store", folder, {"clock", "alembic", "acme", "old"}, roots)])
                self.assertEqual(got, None) if why is None else self.assertIn(why, got)

    def test_what_its_own_run_built_is_not_there_for_the_branch(self):
        self.write(self.repo, {".gitignore": "built.db\n.env\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="test ! -e built.db && test -e .env && { grep -qx one notes.txt || { echo x > built.db; false; }; } && %s" % TESTED)
        a = self.picked()
        self.write(self.at(a), {".env": "PORT=1\n"})
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("sent back: ", self.merge()[0][1])

    def test_a_run_of_housekeeping_whose_space_s_entry_is_gone_is_said(self):
        import floor
        import housekeep
        with housekeep._locked(self.config()) as runs:
            runs["/gone"] = {"branch": "housekeeping-1", "trade": "builders", "space": "gone", "head": self.main(), "slot": 1, "started": NOW,
                             "outcome": "merging", "commit": self.main()}
        self.merging.merging_pass(self.config(), NOW + 1, start=lambda *w: None)
        [f] = floor.findings(self.config())
        self.assertIn("(housekeeping-1) waits to be merged into gone, which is no space", f["what"])
        self.assertTrue(floor.cause_stands(self.config(), f))
        with housekeep._locked(self.config()) as runs:
            runs["/gone"]["outcome"] = "returned"
        self.assertFalse(floor.cause_stands(self.config(), f))

    def test_two_of_a_space_are_named_at_once(self):
        import places
        self.space("store", "builders", test=TESTED, orders_at_once=2)
        ids = [self.order(w + "-thing") for w in ("one", "another", "a-third")]
        rec, got = self.board.load(self.vault), []
        for oid in ids:
            if places.clash(rec, rec.orders[oid], places.in_work(rec, "builders")) is None:
                got.append(oid)
                rec = places.with_picked(self.config(), rec, [oid])
        self.assertEqual(got, ids[:2])
        self.space("store", "builders", test=TESTED, own_copies=False)
        rec = places.with_picked(self.config(), self.board.load(self.vault), ids[:1])
        self.assertIsNotNone(places.clash(rec, rec.orders[ids[1]], places.in_work(rec, "builders")))

    def test_a_red_branch_is_not_tried_again_while_nothing_changed_and_the_newest_goes_first(self):
        self.write(self.repo, {"broken.txt": "x\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="echo ran >> %s/ran; test ! -e broken.txt && %s" % (self.root, TESTED))

        def ran():
            with open(self.root + "/ran") as h:
                return len(h.readlines())
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        first = self.merge(NOW + 1)
        self.assertEqual(ran(), 2)
        self.assertEqual(self.merge(NOW + 400), first)
        self.assertEqual(ran(), 2, "neither suite again")
        self.merge(NOW + 4000)
        self.assertEqual(ran(), 4, "once an hour: what it stands on may have changed")
        os.remove(self.at(b) + "/broken.txt")
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 4001)
        self.assertEqual(self.merge(NOW + 4002), [(b, "merged"), (a, "merged")])
        self.assertEqual(ran(), 6)

    def test_a_suite_that_needs_the_env_file_has_it_wherever_it_runs(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "the owner's own")
        shop = os.path.join(self.root, "builders", "shop")
        self.space("shop", "builders", relies_on=["store"], test="test -e .env && %s" % TESTED)
        self.space("store", "builders", test="test -e .env && %s" % TESTED)
        self.write(shop, {".gitignore": ".env\n", "tests/__init__.py": "", "src/shop/__init__.py": "N = 1\n",
                          "tests/test_shop.py": "import unittest\nimport shop\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n        self.assertEqual(shop.N, 1)\n"})
        if not os.path.exists(shop + "/.git"):
            git(shop, "init", "-q", "-b", "main")
        self.commit(shop, "it")
        self.write(shop, {".env": "A=1\n"})
        a = self.picked(risk=["contract"])
        self.write(self.at(a), {".env": "A=1\n"})
        self.confirmed(a, {"notes.txt": "two\n"})
        with self.copies.throwaway(self.config(), self.o(a)) as at:
            self.assertTrue(os.path.isfile(at + "/.env"))
        self.assertEqual(self.merge(), [(a, "merged")])

    def test_what_a_killed_run_left_goes(self):
        import subprocess
        import tempfile
        over = subprocess.Popen(["true"])
        over.wait()
        a = self.picked()
        with mock.patch.object(tempfile, "gettempdir", return_value=self.root):
            left = [self.root + "/%s-1-p%d-abc" % (n, over.pid) for n in ("ruled", "copy")]
            mine = self.root + "/copy-1-p%d-abc" % os.getpid()
            for at in left + [mine]:
                os.makedirs(at)
            self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertEqual([os.path.exists(at) for at in left + [mine]], [False, False, True])
        with self.assertRaises(SystemExit), self.copies.cleaned_up(), self.copies.throwaway(self.config(), dict(self.o(a), report={"commit": self.main()})) as at:
            os.kill(os.getpid(), 15)
        self.assertFalse(os.path.exists(at))

    def test_what_is_over_waits_no_more(self):
        import floor
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        with mock.patch.object(self.copies, "take_away", side_effect=OSError("no room")):
            self.assertEqual(self.merge(), [(a, "waits: OSError: no room")])
        self.merging.merging_pass(self.config(), NOW + 1, start=lambda *w: self.fail("nothing to merge"))
        self.assertNotIn("waits", self.merging.read_state(self.config(), "store"))
        self.assertFalse(floor.cause_stands(self.config(), {"cause": {"kind": "merging", "space": "store", "order": a}}))

    def test_a_room_with_an_environment_of_its_own_has_its_suites_run_there(self):
        import versions
        config = self.config()
        with mock.patch.dict(config.agents["builders"], env="store-tools"), mock.patch.object(versions, "prefix", lambda c, env: os.path.join(self.root, env)):
            os.makedirs(self.root + "/store-tools", exist_ok=True)
            self.assertEqual(self.merging._surroundings(config, "store")["CONDA_PREFIX"], self.root + "/store-tools")

    def test_the_log_is_of_the_last_merge(self):
        self.write(os.path.dirname(self.merging._file(self.config(), "store", ".log")), {"store.log": "old\n" * 99})
        self.confirmed(self.picked(), {"more.txt": "x\n"})
        self.merge()
        with open(self.merging._file(self.config(), "store", ".log")) as h:
            self.assertNotIn("old", h.read())

    def test_a_copy_is_on_its_branch_before_the_board_says_what_was_found(self):
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        git(self.at(a), "checkout", "-q", "--detach")
        with mock.patch.object(self.board, "_order_change", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.merging._found(self.config(), self.o(a), [("a.py:1", "a key")], NOW)
        self.assertEqual(git(self.at(a), "rev-parse", "--abbrev-ref", "HEAD"), self.o(a)["copy"]["name"])

    def test_a_reason_holds_nothing_a_terminal_acts_on(self):
        self.space("store", "builders", test="printf '\\033[31mred\\033[0m \\033]0;t\\007end\\b\\n'; grep -qx one notes.txt")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge()
        why = self.o(a)["merge"]["why"]
        self.assertIn("red end", why)
        self.assertTrue(why.isprintable(), repr(why))

    def test_a_denial_since_is_what_the_brief_says(self):
        import inspections
        self.space("store", "builders", test="grep -qx one notes.txt")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge(NOW + 1)
        self.do("pick", a, now=NOW + 2)
        self.assertIn("came back from its merge", "\n".join(inspections.brief(self.config(), a)))
        self.do("done", a, "--commit", self.o(a)["report"]["commit"], now=NOW + 3)
        self.board.rule(self.vault, a, "deny", "another fault", "inspector", NOW + 4)
        self.assertNotIn("came back from its merge", "\n".join(inspections.brief(self.config(), a)))

    def test_a_halt_keeps_what_was_begun(self):
        import halt
        import housekeep
        state = {"order": "housekeeping-1", "before": "a" * 40, "result": "b" * 40}
        for door, runs, kept in ((True, [], state), (False, [("x", {})], state), (False, [], {})):
            with self.subTest(door=door, runs=runs), mock.patch.object(halt, "door", return_value=door), \
                    mock.patch.object(housekeep, "to_merge", return_value=runs), mock.patch.object(self.merging, "_housekeeping", return_value=None):
                self.merging.write_state(self.config(), "store", state)
                self.merge()
                self.assertEqual(self.merging.read_state(self.config(), "store"), kept)


class Killed(Space):
    def test_a_lock_left_in_a_copy_goes_and_a_new_one_holds_up_that_order_alone(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        lock = os.path.join(self.at(a), git(self.at(a), "rev-parse", "--git-path", "index.lock"))
        open(lock, "w").close()
        said = dict(self.merge(NOW + 2))
        self.assertIn("index.lock", said[a])
        self.assertEqual(said[b], "merged")
        os.utime(lock, (NOW - 9e7, NOW - 9e7))
        self.assertEqual(self.merge(NOW + 3), [(a, "merged")])

    def test_a_move_stopped_half_way_is_taken_back(self):
        """git writes the files before it moves the branch: what it had written stands in the space's folder."""
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\nthree\n", "new/more.txt": "x\n"})
        before, result = self.main(), self.o(oid)["report"]["commit"]
        self.merging.write_state(self.config(), "store", {"order": oid, "before": before, "result": result, "at": NOW})
        self.write(self.repo, {"notes.txt": "two\n", "new/more.txt": "x\n", "mine.txt": "untracked\n"})
        lock = os.path.join(self.repo, ".git", "index.lock")
        open(lock, "w").close()
        os.utime(lock, (NOW - 9e7, NOW - 9e7))
        self.assertEqual(self.merge(), [(oid, "merged")])
        self.assertEqual(open(self.repo + "/notes.txt").read(), "two\nthree\n")
        self.assertTrue(os.path.exists(self.repo + "/mine.txt"))

    def test_what_somebody_wrote_there_stays(self):
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.merging.write_state(self.config(), "store", {"order": oid, "before": self.main(), "result": self.o(oid)["report"]["commit"], "at": NOW})
        self.write(self.repo, {"notes.txt": "the owner's\n"})
        self.assertIn("has changes nobody committed", self.merge()[0][1])
        self.assertEqual(open(self.repo + "/notes.txt").read(), "the owner's\n")


class Settings(Space):
    """What only the owner's settings, or his files, can put right."""

    def test_a_green_suite_that_loads_no_module_waits_for_the_owner(self):
        self.write(self.repo, {"tests/test_clock.py": "import unittest\n"})
        self.commit(self.repo, "a suite of another kind")
        self.space("store", "builders", test="true")
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"src/clock/more.py": "x = 1\n"})
        self.confirmed(b, {"tests/test_more.py": "x = 1\n"}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("spaces.store.source says where they are", said[a])
        self.assertEqual([self.o(x)["status"] for x in (a, b)], ["confirmed", "open"], "its own change of a test may be what is wrong")

    def test_a_copy_is_as_a_fresh_one_before_its_suite_and_keeps_its_secrets(self):
        self.write(self.repo, {".gitignore": "__pycache__/\nbuilt/\n.env\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="test ! -e built && grep -qx one notes.txt")
        oid = self.picked("one-thing")
        self.write(self.at(oid), {"built/x": "1\n", ".env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("exit 1", self.merge()[0][1])
        self.assertEqual([os.path.exists(os.path.join(self.at(oid), x)) for x in ("built", ".env")], [False, True])
        self.do("pick", oid)
        self.confirmed(oid, {"b.py": "p = 'kettle-and-lamp'\n"}, now=NOW + 9)
        self.assertIn("b.py:1 (commit ", self.merge(NOW + 10)[0][1])

    def test_no_session_and_no_suite_makes_a_merge(self):
        import versions
        with mock.patch.object(versions, "in_a_session", return_value="CLAUDECODE is set"), mock.patch.object(self.merging, "work") as work, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.merging.main(["work", "store"]), 2)
        work.assert_not_called()

    def test_a_change_of_version_waits_for_a_merge_and_goes_before_the_next(self):
        import threading
        import versions
        config, order = self.config(), []

        def change():
            with versions.only_one(config, wait=True, merges="wait") as mine:
                order.append(("change", mine))

        def another():
            with self.merging.same_versions(config):
                order.append(("merge", True))
        with self.merging.same_versions(config):
            self.assertTrue(versions.merges_run(config))
            with versions.only_one(config) as mine:
                self.assertTrue(mine, "no change is under way")
            with versions.only_one(config, merges=True) as mine:
                self.assertFalse(mine)
            threads = [threading.Thread(target=change)]
            threads[0].start()
            for _ in range(200):
                with versions.only_one(config) as mine:
                    pass
                if not mine:
                    break
                threading.Event().wait(0.01)
            self.assertFalse(mine, "it stands first")
            threads.append(threading.Thread(target=another))
            threads[1].start()
            threads[1].join(0.2)
            self.assertEqual(order, [])
        for t in threads:
            t.join(10)
        self.assertEqual(order, [("change", True), ("merge", True)])


class TestsOrders(Space):
    """What the merge sends back or stops of an order that wrote tests."""

    def test_its_own_accepted_tests_do_not_stop_it_put_them_right(self):
        import inspections
        self.space("store", "builders", test="grep -qx one notes.txt")
        a = self.picked("one-thing")
        self.confirmed(a, {"tests/test_more.py": "x = 1\n"})
        first = self.o(a)["report"]["commit"]
        b = self.order("another-thing")
        self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(kind="tests"))
        self.board._order_change(self.vault, b, "kit", NOW, "test", lambda rec, o: o.update(kind="code", after=[a], frozen={"commit": first}))
        self.assertIn("sent back", self.merge(NOW + 1)[0][1])
        rec = self.board.load(self.vault)
        self.assertNotIn(first, inspections.accepted_at(rec, rec.orders[a], "store"))
        self.assertIn(first, inspections.accepted_at(rec, rec.orders[b], "store"))

    def test_what_its_merge_made_stuck_is_not_the_planner_s_to_withdraw(self):
        oid = self.picked("one-thing")
        self.confirmed(oid, {"conf/.env": "A=1\n"})
        self.merge()
        self.refused("stays the owner's", "withdraw", oid, "--replaced-by", self.order("another-thing"))
        self.assertEqual(self.o(oid)["status"], "stuck")

    def test_what_the_scan_stopped_has_its_tests_accepted_anew(self):
        oid = self.picked("one-thing")
        self.confirmed(oid, {"conf/.env": "A=1\n"})
        sha = self.o(oid)["report"]["commit"]
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(kind="one", phase="code", frozen={"commit": sha}))
        self.assertIn("stuck", self.merge()[0][1])
        self.do("free", oid)
        self.assertEqual((self.board.phase_of(self.o(oid)), self.o(oid).get("frozen")), ("tests", None))


class Tables(Space):
    """What `factory table install` put in a copy stands in the space once it is merged, and not before."""

    def test_the_record_follows_the_merge(self):
        import generated_record
        import spectables
        config = self.config()
        ends = []

        def doc(n):
            table = [{"n": n}]
            return {"table": table, "source_page": "The Clock", "source_version": "a" * 40, "source_digest": spectables.digest(table), "generated_at": "x"}
        for what, merged, held in (("one-thing", False, 1), ("another-thing", True, 2), ("a-third-thing", True, 3)):
            oid = self.picked(what)
            at = self.at(oid)
            generated_record.append(config, {"at": "2026-11-20T10:00:00Z", "repository": at, "path": at + "/names.json", "file": "names.json",
                                             "source_page": "The Clock", "source_version": "a" * 40,
                                             "source_digest": doc(9 if held == 3 else held)["source_digest"]})        # the last install was taken back in the copy
            self.confirmed(oid, {"names.json": json.dumps(doc(held)) + "\n"})
            if not merged:
                self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
            self.merge()
            self.copies.tidy(config, self.board.load(self.vault))
            ends.append({r["path"]: r["source_digest"] for r in generated_record.current(config).values()})
        two = {self.repo + "/names.json": doc(2)["source_digest"]}
        self.assertEqual(ends, [{}, two, two])


class Looks(Space):
    """What an inspection says an order's work changed."""

    def test_what_its_branch_brought_in_is_not_its_work(self):
        import inspections
        oid = self.picked()
        self.write(self.at(oid), {"mine.txt": "1\n"})
        first = self.commit(self.at(oid))
        self.write(self.repo, {"theirs.txt": "1\n"})
        self.commit(self.repo, "another order's")
        git(self.at(oid), "merge", "-q", "--no-edit", "main")
        self.write(self.at(oid), {"mine-too.txt": "1\n"})
        self.commit(self.at(oid))
        now = git(self.at(oid), "rev-parse", "HEAD").strip()
        self.do("done", oid, "--commit", now)
        config, rec, o = self.config(), self.board.load(self.vault), self.o(oid)
        self.assertEqual(inspections.touched(config, rec, o), ["mine-too.txt", "mine.txt"])
        with mock.patch.object(inspections, "earlier", return_value=[{"commit": first}]):
            self.assertEqual(inspections.changed_since(config, rec, o), ["mine-too.txt"])
            for old in ("git version 2.34.1", "git version 2.35.0", "git version 2.36.0"):
                inspections._by_hand.cache_clear()
                self.addCleanup(inspections._by_hand.cache_clear)
                with mock.patch.object(self.board, "git", return_value=mock.Mock(stdout=old)):
                    self.assertEqual(inspections._by_hand(), {"4": "-c", "5": "-c", "6": "--remerge-diff"}[old[-3]])
                self.assertEqual(inspections.touched(config, rec, o), ["mine-too.txt", "mine.txt"], old)
            self.assertEqual([inspections._on_changed_line(config, rec, o, x) for x in ("mine-too.txt:1", "theirs.txt:1")], [True, False])


class Scan(Space):
    def said(self, *commits):
        oid = self.picked("one-thing")
        for files in commits:
            self.write(self.at(oid), files)
            sha = self.commit(self.at(oid))
        self.do("done", oid, "--commit", sha)
        self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW)
        return self.merge()[0][1]

    def test_a_key_in_a_commit_s_message(self):
        oid = self.picked("one-thing")
        self.write(self.at(oid), {"b.py": "x = 1\n"})
        sha = self.commit(self.at(oid), "it failed with AK" + "IA" + "ABCDEFGHIJKLMNOP")
        self.do("done", oid, "--commit", sha)
        self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW)
        self.assertIn("the message of commit " + sha[:12], self.merge()[0][1])

    def test_one_file_s_contents_under_two_names(self):
        for allows in ("*/fixtures/", "**/fixtures/", "./tests/"):
            self.assertTrue(self.merging._allowed("tests/fixtures/keys.txt", [allows]), allows)
        self.assertFalse(self.merging._allowed("src/keys.txt", ["*/fixtures/", "tests/"]))
        self.space("store", "builders", test=TESTED, scan_allows=["fixtures/"])
        self.assertIn("prod.env (commit ", self.said({"fixtures/fake.env": "A=1\n", "prod.env": "A=1\n"}))

    def test_a_file_the_branch_has_given_a_name_it_must_not_have(self):
        self.assertIn("prod.env (commit ", self.said({"prod.env": "one\n"}))       # as notes.txt, which main holds

    def test_what_another_order_brought_is_not_this_one_s(self):
        self.write(self.repo, {"old.sqlite": "x"})
        a = self.picked("another-thing")
        self.commit(self.repo, "the owner's own")
        self.confirmed(a, {"more.txt": "x\n"})
        self.assertEqual(self.merge(), [(a, "merged")], "the branch had it: the merge brings nothing")

    def test_what_the_branch_holds_already_is_not_this_order_s(self):
        key = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
        self.write(self.repo, {"sample.env": "A=1\n", "doc.md": "a sample: %s\n" % key})
        self.commit(self.repo, "the owner's own")
        self.assertEqual(self.said({"sample.env": "A=2\n", "doc.md": "a better sample: %s\n" % key}), "merged")

    def test_a_file_where_the_branch_has_a_folder(self):
        self.write(self.repo, {"conf/a.txt": "1\n"})
        self.commit(self.repo, "the owner's own")
        oid = self.picked("one-thing")
        shutil.rmtree(self.at(oid) + "/conf")
        self.confirmed(oid, {"conf": "one file now\n"})
        self.assertEqual(self.merge(), [(oid, "merged")])

    def test_a_file_the_branch_holds_becomes_data_or_too_big(self):
        self.write(self.repo, {"one.txt": "1\n", "two.csv": "1\n"})
        self.commit(self.repo, "the owner's own")
        said = self.said({"one.txt": "SQLite format 3\0" + "x" * 50, "two.csv": "1,2,3\n" * 1000000})
        self.assertIn("one.txt (commit ", said)
        self.assertIn("two.csv (commit ", said)

    def test_a_new_key_in_a_file_the_branch_holds(self):
        self.write(self.repo, {"sample.env": "A=1\n"})
        self.commit(self.repo, "the owner's own")
        self.assertIn("sample.env:2 (commit ", self.said({"sample.env": "A=1\nB=AK" + "IA" + "ABCDEFGHIJKLMNOP\n"}))

    def test_a_secret_value_is_a_whole_word_and_no_plain_one(self):
        self.write(self.root, {"builders/.env": "DB_PASSWORD=postgres\nSHOP_SECRET=shop-clock\nREDIS_URL=localhost:6379\nAUTH_URL=https://shop.example.invalid/sign-in\n"})
        self.assertEqual(self.said({"b.py": "url = 'postgres://x'\nname = 'shop-clocks'\nr = 'localhost:6379 https://shop.example.invalid/sign-in'\n"}), "merged")

    def test_a_key_file_of_one_line_that_reads_as_a_setting(self):
        import outgoing
        for name, line, found in (("tracker.key", "c2VjcmV0LWtleS1mb3ItdGVzdHM5MDE=", True), ("tracker.key", "123456:ABCdefghi", True),
                                  ("tracker.key", "abc:defghijk1", True), (".env", "REDIS_URL=somewhere-far-1", False), (".env", "c2VjcmV0LWtleS10ZXN0czkwMQ==", True)):
            with self.subTest(line=line):
                self.write(self.root, {name: line + "\n"})
                self.assertEqual(line in outgoing.secrets(os.path.join(self.root, name)), found)

    def test_a_test_s_own_settings_are_no_secret_of_the_factory(self):
        self.write(self.repo, {"tests/.env": "API_TOKEN=test-token-123\n"})
        self.commit(self.repo, "the owner's own")
        self.assertEqual(self.said({"b.py": "t = 'test-token-123'\n"}), "merged")

    def test_a_file_only_moved_is_nothing_new(self):
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        self.write(self.repo, {"data/sample.sqlite": "SQLite format 3\0", "data/keys.py": "k = '%s'\n# more\n# and more\n" % key, "data/plain.txt": "x = 1\n"})
        self.commit(self.repo, "the owner's own")
        oid = self.picked("moving")
        git(self.at(oid), "mv", "data", "fixtures")
        self.write(self.at(oid), {"fixtures/keys.py": "k = '%s'\n# more\n# and more\nn = 1\n" % key})
        self.confirmed(oid, {})
        self.assertEqual(self.merge(), [(oid, "merged")])
        oid = self.picked("renaming")
        git(self.at(oid), "mv", "fixtures/plain.txt", "fixtures/prod.env")
        self.confirmed(oid, {})
        self.assertIn("a file that holds secrets, by its name", self.merge()[0][1])

    def test_a_place_holds_nothing_a_terminal_acts_on(self):
        self.assertIn("stuck: a?[31m?b.db", self.said({"a\x1b[31m\nb.db": "x\n"}))

    def test_a_secret_no_encoding_takes_stops_nothing(self):
        self.write(self.root, {".env": 'API_TOKEN="ab\\ud83dcdefgh123"\n'})
        self.assertEqual(self.said({"b.py": "t = 1\n"}), "merged")

    def test_a_file_of_settings_the_branch_holds_is_no_secret(self):
        self.write(self.repo, {".env.test": "API_TOKEN=test-token-123\n"})
        self.commit(self.repo, "the owner's own")
        self.assertEqual(self.said({"b.py": "t = 'test-token-123'\n"}), "merged")

    def test_a_long_plain_value_is_one(self):
        self.write(self.root, {"builders/.env": "SHOP_SECRET=abcdefghijklmnopqrst\n"})
        self.assertIn("b.py:1 (commit ", self.said({"b.py": "p = 'abcdefghijklmnopqrst'\n"}))

    def test_what_cannot_be_read_is_no_pass(self):
        import outgoing
        self.write(self.root, {"builders/.env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        with mock.patch.object(outgoing, "_values", side_effect=PermissionError("no")):
            said = self.said({"b.py": "p = 'kettle-and-lamp'\n"})
        self.assertIn("waits: one of the factory's own files of secrets", said)
        oid = next(iter(self.board.load(self.vault).orders))
        real = subprocess.run

        def broken(argv, *a, **k):
            return subprocess.CompletedProcess(argv, 128, b"", b"fatal: bad object") if "cat-file" in argv else real(argv, *a, **k)
        with mock.patch.object(self.merging.subprocess, "run", broken):
            self.assertIn("waits: git cannot read what would be merged", self.merge(NOW + 1)[0][1])
        self.assertEqual(self.o(oid)["status"], "confirmed")

    def test_a_freed_order_is_told_what_the_scan_found(self):
        import inspections
        self.said({"conf/.env": "A=1\n"})
        oid = next(iter(self.board.load(self.vault).orders))
        self.do("free", oid)
        self.do("pick", oid)
        self.assertIn("take it out of every commit of its branch", "\n".join(inspections.brief(self.config(), oid)))


if __name__ == "__main__":
    unittest.main()
