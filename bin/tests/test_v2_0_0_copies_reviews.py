#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): what the reviews of the copies and the merge found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_copies_reviews.py'
"""
import contextlib
import io
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402
import test_v19_2_loop as L  # noqa: E402


class Session(L.Loop):
    def to(self, status, **more):
        self.board._order_change(self.vault, self.wo, "kit", NOW, "test", lambda rec, o: o.update(dict(more, status=status)))

    def test_confirmed_frees_the_session_before_the_merge(self):
        for status, more in (("confirmed", {}), ("open", {"merge": {"back": 1, "kind": "suite", "why": "red", "at": NOW}})):
            with self.subTest(status=status):
                self.to("picked")
                self.typed.clear()
                self.run_pass()
                self.to(status, **more)
                self.run_pass(NOW + 60)
                self.assertEqual(self.clears(), ["/clear"])
                self.assertIsNone(self.loop.pick_refused(self.config(), "builders", self.other))


def folder(test, name):
    top = tempfile.mkdtemp(prefix="copies-test-")
    test.addCleanup(shutil.rmtree, top, True)
    os.makedirs(os.path.join(top, name))
    return os.path.join(os.path.realpath(top), name)


class Copies(Space):
    def end(self, oid, status="withdrawn"):
        self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status=status))

    def test_what_nobody_committed_is_stashed_before_a_copy_goes(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "half\n", "new.txt": "x\n"})
        at = self.at(oid)
        self.end(oid)
        with mock.patch.object(self.copies, "keep", side_effect=self.copies.Refused("no stash")):
            self.assertEqual(self.copies.tidy(self.config(), self.board.load(self.vault)), [(oid, "no stash")])
        self.assertTrue(os.path.exists(at + "/new.txt"), "not stashed: it stays")
        said = self.copies.tidy(self.config(), self.board.load(self.vault))[0][1]
        self.assertIn("in the space's stash", said)
        self.assertFalse(os.path.exists(at))
        self.assertIn("left in the copy of " + oid, git(self.repo, "stash", "list"))
        self.assertEqual(git(self.repo, "show", "stash@{0}^3:new.txt"), "x")

    def test_two_picks_that_read_the_board_at_once_have_two_blocks_of_ports(self):
        a, b = self.order("one-thing"), self.order("another-thing")
        rec, config = self.board.load(self.vault), self.config()
        both = [(oid, self.copies.for_pick(config, rec, oid, NOW)[0]) for oid in (a, b)]
        for oid, copy in both:
            self.board.pick(self.vault, oid, "builders", NOW, copy=copy)
        self.assertEqual([self.o(oid)["copy"]["slot"] for oid in (a, b)], [0, 1])

    def test_the_copies_folder_may_be_a_link(self):
        far = folder(self, "far")
        os.symlink(far, os.path.join(self.root, "_copies"))
        oid = self.picked()
        self.assertEqual(self.at(oid), os.path.join(far, "store", oid))
        self.assertTrue(os.path.isfile(self.at(oid) + "/notes.txt"))

    def test_a_space_whose_modules_are_not_found_proves_nothing(self):
        git(self.repo, "mv", "src", "backend")
        self.commit(self.repo, "moved")
        test = "PYTHONPATH=$PYTHONPATH:backend " + TESTED
        for source, counts in ((None, "no module of store was found"), ([], None), (["backend"], None)):
            with self.subTest(source=source):
                self.space("store", "builders", test=test, **({} if source is None else {"source": source}))
                oid = self.picked()
                with open(os.devnull, "w") as out:
                    got = self.copies.tests(self.config(), self.o(oid)["copy"], self.at(oid), test, dict(os.environ), out)
                self.assertEqual((got.code, (got.why or "")[:len(counts or "")]), (0, counts or ""), got.why)
                self.end(oid)

    def test_a_suite_with_nothing_of_the_space_to_import_counts_by_its_end(self):
        """The space's first tests, or a space in another language: no module can be loaded, so none must be."""
        git(self.repo, "rm", "-rqf", "src")
        self.write(self.repo, {"tests/test_first.py": "import unittest\n", "setup.py": "x = 1\n", "app.js": "1\n"})
        self.commit(self.repo, "no code yet")
        self.space("store", "builders", test="true")
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(oid, "merged")])

    def test_a_space_whose_modules_are_not_found_waits_for_the_owner(self):
        git(self.repo, "mv", "src", "backend")
        self.commit(self.repo, "moved")
        self.space("store", "builders", test="true")
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\n"})
        said = self.merge()[0][1]
        self.assertIn("waits: ", said)
        self.assertIn("spaces.store.source", said)
        self.assertEqual((self.o(oid)["status"], (self.o(oid).get("merge") or {}).get("back", 0)), ("confirmed", 0))

    def test_no_two_runs_on_the_machine_have_one_block_of_ports(self):
        one, a = self.copies.ports(3)
        two, b = self.copies.ports(3)
        self.addCleanup(two.close)
        self.assertNotEqual(a, b)
        with socket.socket() as s:                      # what another user's run has open
            one.close()
            s.bind(("127.0.0.1", self.copies.FIRST_PORT + a * self.copies.PORTS + 7))
            s.listen()
            three, c = self.copies.ports(a)
            self.addCleanup(three.close)
            self.assertNotIn(c, (a, b))

    def test_a_ports_folder_of_another_s_is_said_to_be(self):
        far = folder(self, "ports")
        with mock.patch.object(self.copies, "PORTS_FOLDER", far + "-%d"):
            os.symlink(far, far + "-%d" % os.getuid())
            with self.assertRaisesRegex(self.copies.Refused, "is not that user's"):
                self.copies.ports(0)

    def test_a_confirmed_order_fills_its_space_where_a_trade_has_one_order_at_a_time(self):
        import theloop
        self.space("store", "builders", test=TESTED, orders_at_once=1)
        a = self.picked("one-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        b = self.order("another-thing")
        self.assertIn("until %s is merged" % a, theloop.pick_refused(self.config(), "builders", b) or "")
        self.merge()
        self.assertIsNone(theloop.pick_refused(self.config(), "builders", b))

    def test_a_task_with_work_in_a_copy_stays_in_its_space(self):
        self.space("parts", "builders")
        oid = self.picked()
        self.refused("%s has its work in a copy of store" % oid, "set", self.task, "component=parts")
        self.end(oid)
        self.do("set", self.task, "component=parts")


class Submodules(Space):
    """A space with a library of its own as a submodule."""

    def setUp(self):
        super().setUp()
        self.lib = folder(self, "lib-remote")
        git(self.lib, "init", "-q", "-b", "main")
        self.write(self.lib, {"one.txt": "1\n"})
        self.commit(self.lib)
        git(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", self.lib, "lib")
        self.commit(self.repo, "the library")

    def bump(self, oid):
        """The order moves the library on, in its copy. -> the library's new commit"""
        lib = os.path.join(self.at(oid), "lib")
        self.write(lib, {"two.txt": "2\n"})
        return self.commit(lib)

    def test_the_space_s_own_address_of_it_stays(self):
        self.assertTrue(os.path.isfile(self.at(self.picked()) + "/lib/one.txt"))
        self.assertEqual(git(self.repo, "config", "submodule.lib.url"), self.lib)

    def test_a_merge_that_moves_it_and_the_next(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        two = self.bump(a)
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        self.assertEqual(self.merge(NOW + 2), [(a, "merged"), (b, "merged")])
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "HEAD"), two)
        c = self.picked("a-third-thing")
        self.assertTrue(os.path.isfile(self.at(c) + "/lib/two.txt"))

    def test_work_in_it_that_was_never_merged_is_kept(self):
        oid = self.picked()
        two = self.bump(oid)
        self.write(self.at(oid) + "/lib", {"three.txt": "3\n"})
        self.commit(self.at(oid))
        at = self.at(oid)
        self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
        self.assertIn("holds what is not committed, so the folder stays", self.copies.tidy(self.config(), self.board.load(self.vault))[0][1])
        os.remove(at + "/lib/three.txt")
        self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertFalse(os.path.exists(at))
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "refs/copies/" + oid), two)

    def test_a_room_that_merges_the_branch_is_told_how_to_have_it(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.bump(a)
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge()
        git(self.at(b), "merge", "-q", "main")
        sha = git(self.at(b), "rev-parse", "HEAD")
        self.refused("`factory copy submodules %s`" % b, "done", b, "--commit", sha)
        with mock.patch.dict(os.environ, {"FACTORY_TOML": self.config().path}), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(self.board, "caller", return_value=("builders", None)):
            self.copies.body(["submodules", b], None)
        self.do("done", b, "--commit", sha)
        self.assertTrue(os.path.isfile(self.at(b) + "/lib/two.txt"))


class Merging(Space):
    def test_freed_it_still_says_what_its_merge_was_for(self):
        import inspections
        import score
        self.space("store", "builders", test="false")
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        for n in range(1, 5):
            self.do("done", oid, "--commit", sha, now=NOW + 10 * n)
            self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW + 10 * n)
            self.merge(NOW + 10 * n + 1)
            if n == 3:
                self.assertEqual(self.o(oid)["status"], "stuck")
                self.do("free", oid)
                self.assertTrue(score.came_back(self.o(oid)), "first on its list still")
            self.assertEqual(self.o(oid)["status"], "open")
            self.do("pick", oid, now=NOW + 10 * n + 2)
            said = "\n".join(inspections.brief(self.config(), oid))
            self.assertIn({3: "came back from its merge, and was stuck there: the suite", 4: "its merge (1 of 3)"}.get(n, "(%d of 3)" % n), said)

    def test_what_a_suite_writes_is_nobody_s_work(self):
        for ends in ("false", "true"):
            with self.subTest(ends=ends):
                self.space("store", "builders", test="%s && echo x > report.xml && echo y > notes.txt; %s" % (TESTED, ends))
                oid = self.picked()
                self.confirmed(oid, {"more-%s.txt" % ends: "x\n"})
                self.merge()
                if ends == "false":
                    self.assertEqual((self.o(oid)["status"], git(self.at(oid), "status", "--porcelain")), ("open", ""))
                    self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
                    self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertEqual(git(self.repo, "stash", "list"), "")

    def test_an_order_waiting_on_its_own_account_holds_up_no_other(self):
        self.space("store", "builders", test="echo ran >> %s/ran; %s" % (self.root, TESTED))
        self.space("shop", "builders", relies_on=["store"])
        a, b = self.picked("one-thing", risk=["contract"]), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        got = self.merge(NOW + 2)
        self.assertEqual(got[0], (b, "merged"))
        self.assertEqual((got[1][0], "shop relies on it and has no test command" in got[1][1]), (a, True))
        with open(self.root + "/ran") as h:
            self.assertEqual(h.read(), "ran\n", "its own suite is not run for nothing")

    def test_the_room_is_told_why_it_came_back(self):
        import theloop
        oid = self.picked()
        for status in ("open", "picked"):
            self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o, status=status: o.update(
                status=status, rulings=[{"verdict": "confirm", "at": NOW}], merge={"back": 1, "kind": "conflict", "why": "it conflicts in a.py", "at": NOW}))
            rec = self.board.load(self.vault)
            said = theloop.tell_line(rec, rec.orders[oid], "builders")
            self.assertIn("it conflicts in a.py", said)
            self.assertNotIn("tests accepted", said)

    def test_the_last_order_s_confirm_says_what_the_task_replaces(self):
        import inspections
        oid = self.picked()
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: (
            o.update(status="confirmed"), rec.tasks[self.task]["front"].update(replaces=["t1-r1"])))
        rec = self.board.load(self.vault)
        rec.tasks[self.task]["front"]["replaces"] = ["t1-r1"]
        answer = {"rows": [], "vault": [], "commit": "abc"}
        with mock.patch.object(self.board, "task_state", lambda r, t: "done" if all(o["status"] == "done" for o in r.orders.values()) else "open"):
            self.assertIn("close, each in its own task's note: ^t1-r1", "\n".join(inspections.after(answer, rec, oid)))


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


class Killed(Space):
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
        self.space("store", "builders", test="test ! -e built && false")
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
        self.space("store", "builders", test="false")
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
        config = self.config()
        ends = []
        for what, merged in (("one-thing", False), ("another-thing", True)):
            oid = self.picked(what)
            at = self.at(oid)
            generated_record.append(config, {"at": "2026-11-20T10:00:00Z", "repository": at, "path": at + "/names.json", "file": "names.json",
                                             "source_page": "The Clock", "source_version": "a" * 40, "source_digest": what})
            self.confirmed(oid, {"names.json": "{}\n"})
            if not merged:
                self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
            self.merge()
            self.copies.tidy(config, self.board.load(self.vault))
            ends.append({r["path"]: r["source_digest"] for r in generated_record.current(config).values()})
        self.assertEqual(ends, [{}, {self.repo + "/names.json": "another-thing"}])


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
            for old in ("git version 2.34.1", "git version 2.35.0"):
                inspections._by_hand.cache_clear()
                self.addCleanup(inspections._by_hand.cache_clear)
                with mock.patch.object(self.board, "git", return_value=mock.Mock(stdout=old)):
                    self.assertEqual(inspections._by_hand(), {"4": "-c", "5": "--remerge-diff"}[old[-3]])
                self.assertEqual(inspections.touched(config, rec, o), ["mine-too.txt", "mine.txt"], old)
            self.assertEqual([inspections._on_changed_line(config, rec, o, x) for x in ("mine-too.txt:1", "theirs.txt:1")], [True, False])


class Housekeeping(Space):
    def start(self, now=NOW):
        import housekeep
        self.hk = housekeep
        return housekeep.start(self.config(), "builders", now)

    def run_of(self):
        return self.hk.last_runs(self.config())[self.repo]

    def test_its_ports_are_no_order_s(self):
        self.start()
        self.assertEqual(self.hk.as_order(self.run_of())["copy"]["slot"], self.copies.tidying_slot(self.config(), "store"))
        self.assertGreaterEqual(self.run_of()["slot"], 500)

    def test_a_commit_not_merged_yet_is_not_written_over_by_the_next_run(self):
        self.start()
        self.write(self.run_of()["copy"], {"notes.txt": "tidy\n"})
        self.commit(self.run_of()["copy"], "housekeeping: notes")
        self.hk.done(self.config(), "builders", NOW + 60)
        self.assertIsNone(self.start(NOW + 30 * 86400)[0])
        self.assertEqual(self.run_of()["outcome"], "merging")

    def test_what_was_committed_in_time_is_merged_though_the_run_ends_late(self):
        self.start()
        at = self.run_of()["copy"]
        self.write(at, {"notes.txt": "tidy\n"})
        self.commit(at, "housekeeping: notes")
        self.write(at, {"notes.txt": "half\n"})
        self.hk.done(self.config(), "builders", NOW + 86400)
        self.assertEqual(self.run_of()["outcome"], "merging")
        self.assertIn("merged", dict(self.merge(NOW + 86401)).values())
        self.assertEqual(git(self.repo, "show", "main:notes.txt"), "tidy")
        self.assertIn("stash@{0}", git(self.repo, "stash", "list"))

    def test_edits_that_cannot_be_stashed_are_kept(self):
        self.start()
        at = self.run_of()["copy"]
        self.write(at, {"notes.txt": "half\n"})
        lock = git(at, "rev-parse", "--git-path", "index.lock")
        open(os.path.join(at, lock), "w").close()
        with self.assertRaises(self.hk.Refused) as e:
            self.hk.done(self.config(), "builders", NOW + 60)
        self.assertIn("not put back", str(e.exception))
        with open(at + "/notes.txt") as h:
            self.assertEqual(h.read(), "half\n")
        os.remove(os.path.join(at, lock))
        self.hk.done(self.config(), "builders", NOW + 61)
        self.assertFalse(os.path.exists(at))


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
