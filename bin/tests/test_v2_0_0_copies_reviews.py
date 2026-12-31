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
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TEST, TESTED, Space, git  # noqa: E402
import test_v19_2_loop as L  # noqa: E402


class Session(L.Loop):
    def test_back_from_its_merge_between_two_passes_it_is_told_so(self):
        for several in (False, True):
            with self.subTest(several=several), mock.patch.object(self.loop.places if hasattr(self.loop, "places") else __import__("places"), "multi", return_value=several):
                self.to("picked", rulings=[], merge=None)
                self.run_pass()
                self.to("reported")
                self.run_pass(NOW + 60)
                self.to("picked", rulings=[{"verdict": "confirm", "by": "inspector", "at": NOW + 70}],
                        merge={"back": 1, "from": 0, "kind": "suite", "why": "the suite is red", "at": NOW + 80})
                self.typed.clear()
                self.run_pass(NOW + 120)
                said = "\n".join(str(t) for t in self.typed)
                self.assertIn("could not be merged: the suite is red", said)
                self.assertNotIn("tests accepted", said)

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

    def test_a_reported_order_fills_its_space_too(self):
        import theloop
        self.space("store", "builders", test=TESTED, orders_at_once=1)
        a = self.picked("one-thing")
        self.write(self.at(a), {"notes.txt": "two\n"})
        self.do("done", a, "--commit", self.commit(self.at(a)))
        self.assertIn("until %s is merged" % a, theloop.pick_refused(self.config(), "builders", self.order("another-thing")) or "")

    def test_a_pick_stopped_half_way_begins_anew(self):
        oid = self.order("one-thing")
        half = os.path.join(self.root, "_copies", "store", oid)
        git(self.repo, "worktree", "add", "-q", half, "-b", oid)
        os.remove(half + "/notes.txt")
        self.write(self.repo, {"later.txt": "x\n"})
        tip = self.commit(self.repo)
        self.do("pick", oid)
        self.assertEqual((self.o(oid)["copy"]["base"], git(half, "rev-parse", "HEAD"), git(half, "status", "--porcelain")), (tip, tip, ""))

    def test_the_inspector_s_run_is_in_a_throwaway_copy_at_the_commit_reported(self):
        import inspections
        oid = self.picked()
        self.write(self.at(oid), {"src/clock/__init__.py": "def hour():\n    return 2\n", "tests/test_clock.py": TEST % 2})
        self.do("done", oid, "--commit", self.commit(self.at(oid)))
        self.write(self.at(oid), {"src/clock/__init__.py": "def hour():\n    return 7\n"})             # since, by its room
        self.assertIn("`factory copy test %s" % oid, "\n".join(inspections.brief(self.config(), oid)))
        out, tests, seen = io.StringIO(), self.copies.tests, []

        def ran(config, c, folder, *a, **kw):
            seen.append((folder, git(folder, "rev-parse", "HEAD")))
            return tests(config, c, folder, *a[:2], open(os.devnull, "w"), **kw)
        with mock.patch.dict(os.environ, FACTORY_TOML=self.config().path), mock.patch.object(self.copies, "tests", ran), \
                mock.patch.object(self.board, "caller", return_value=(self.config().inspector, None)), \
                contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
            self.copies.body(["test", oid], None)
        self.assertIn("exit 0; it counts", out.getvalue())
        self.assertEqual((seen[0][1], os.path.exists(seen[0][0])), (self.o(oid)["report"]["commit"], False))
        self.assertNotEqual(seen[0][0], self.at(oid))
        self.assertEqual(len(git(self.repo, "worktree", "list").splitlines()), 2)

    def test_where_the_copies_would_go_is_nothing_with_them_off(self):
        import factory_config
        path = os.path.join(self.root, "factory.toml")
        for off in ("", "\n[board]\nown_copies = false\n"):
            self.write_config(off)
            with open(path) as h:
                text = h.read()
            self.write(self.root, {"factory.toml": text.replace("[layout]\n", '[layout]\ncopies_dir = "%s/_copies"\n' % self.repo, 1)})
            if off:
                self.assertFalse(self.config().board["own_copies"])
                continue
            with self.assertRaisesRegex(factory_config.ConfigError, "own_copies = false"):
                self.config()

    def test_commits_on_no_branch_are_kept(self):
        a = self.picked()
        git(self.at(a), "checkout", "-q", "--detach")
        self.write(self.at(a), {"half.txt": "x\n"})
        sha = self.commit(self.at(a))
        self.board._order_change(self.vault, a, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
        self.assertIn("are at refs/copies/" + a, self.copies.tidy(self.config(), self.board.load(self.vault))[0][1])
        self.assertEqual(git(self.repo, "rev-parse", "refs/copies/" + a), sha)

    def test_copies_switched_off_while_an_order_is_in_one(self):
        a, b = self.picked("one-thing"), self.order("another-thing")
        self.space("store", "builders", test=TESTED, own_copies=False)
        self.refused("%s is in a copy of it until it is merged" % a, "pick", b)
        import theloop
        self.merging.merging_pass(self.config(), NOW, start=lambda *w: None)
        self.do("done", a, "--commit", git(self.at(a), "rev-parse", "HEAD"))
        self.assertEqual(theloop.merging_ahead(self.board.load(self.vault), self.o(b)), a, "its trade is not told of it yet")
        self.assertEqual(self.o(a)["copy"]["at_once"], 1)
        self.end(a)
        self.do("pick", b)

    def test_a_task_with_work_in_a_copy_stays_in_its_space(self):
        self.space("parts", "builders")
        oid = self.picked()
        self.refused("%s has its work in a copy of store" % oid, "set", self.task, "component=parts")
        self.end(oid)
        self.do("set", self.task, "component=parts")


class HalfDone(Space):
    def test_a_code_order_with_nothing_left_to_build_is_reported(self):
        oid = self.picked()
        base = self.main()
        rid = self.board.add_requirement(self.vault, self.task, "The hour is told", "planner", NOW)
        for more, taken in (({"kind": "tests"}, False), ({"kind": "code"}, False), ({"kind": "code", "frozen": {"commit": base}}, True)):
            with self.subTest(more=more):
                o = dict(self.o(oid), covers=[rid], **more)
                if taken:
                    self.assertEqual(self.copies.to_report(self.config(), o, base), base)
                else:
                    self.assertRaisesRegex(self.copies.Refused, "nothing is committed there yet", self.copies.to_report, self.config(), o, base)

    def test_an_order_whose_tests_are_there_already_is_reported(self):
        rid = self.board.add_requirement(self.vault, self.task, "The hour is told", "planner", NOW)
        oid = self.picked()
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(covers=[rid]))
        form = ("done", oid, "--commit", self.main(), "--test")
        self.refused("nothing is committed there yet", *form, rid + "=tests/test_clock.py::Hour::test_minute")
        self.refused("nothing is committed there yet", *form, rid + "=test_ho")
        for name in ("tests/test_clock.py", "tests.test_clock.Hour.test_hour"):
            self.assertTrue(self.copies._all_there(self.at(oid), [name]))
        self.do(*form, rid + "=tests/test_clock.py::Hour::test_hour[one.two]")
        self.assertEqual(self.o(oid)["status"], "reported")

    def test_the_suite_of_a_library_s_change_has_what_a_copy_s_has(self):
        import versions
        self.space("store", "builders", test="test $COPY_PORT -gt 0 && test -n \"$COPY_NAME\" && ! python3 -c 'import clock'")          # which no environment here holds
        log = self.root + "/log"
        self.assertIsNone(versions.suite(self.config(), "store", "none", log, 1))
        self.space("store", "builders", test="python3 -c 'import factory_req'")
        self.assertIsNone(versions.suite(self.config(), "store", "none", log, 1), "the kit's plugin, as its pages name it")
        self.space("store", "builders", test="false")
        self.assertIn("its suite failed (exit 1)", versions.suite(self.config(), "store", "none", log, 1))

    def test_a_secret_deep_in_a_copy_is_known(self):
        import outgoing
        oid = self.picked()
        self.write(self.at(oid), {"backend/.env": "PASSWORD=x\n", ".env": "PASSWORD=x\n", "node_modules/a/.env": "A=1\n"})
        known = {os.path.relpath(p, self.at(oid)): near for p, near in outgoing.secret_files(self.config()).items() if p.startswith(self.at(oid))}
        self.assertEqual({k: v for k, v in known.items() if "node_modules" not in k}, {".env": True, "backend/.env": False})

    def test_an_order_of_an_owner_s_chore_begun_before_copies_ends_where_it_is(self):
        import order_copies
        self.board.add_task(self.vault, "p1-t60-builders", "p1-clock1", "the clock's first start", "planner", NOW, component="owner", kind="chore")
        oid = self.order()
        for repo, where in ((None, [True, True, False]), ("store", [True, False, False])):
            self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(task="p1-t60-builders", status="picked", repo=repo))
            self.assertEqual([order_copies.works_in_place(self.config(), s, "builders") for s in ("store", "gauge", "shelf")], where)

    def test_an_order_of_an_owner_s_chore_begun_before_copies_is_picked_again(self):
        self.board.add_task(self.vault, "p1-t60-builders", "p1-clock1", "the clock's first start", "planner", NOW, component="owner", kind="chore")
        oid = self.order()
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(task="p1-t60-builders", repo=None))
        self.refused("say where its tests and code go", "pick", oid)
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(picked_at=NOW - 60))
        self.do("pick", oid)
        self.assertIsNone(self.o(oid).get("copy"))

    def test_the_inspector_s_run_needs_no_copy_of_the_room_s(self):
        import shutil
        import fleetlib
        oid = self.picked()
        self.write(self.at(oid), {"src/clock/__init__.py": "def hour():\n    return 2\n", "tests/test_clock.py": TEST % 2})
        self.do("done", oid, "--commit", self.commit(self.at(oid)))
        shutil.rmtree(self.at(oid))
        for who, said in ((self.config().inspector, "exit 0; it counts"), ("builders", "")):
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.dict(os.environ, FACTORY_TOML=self.config().path), mock.patch.object(self.board, "caller", return_value=(who, None)), \
                    mock.patch.object(self.copies, "tests", return_value=mock.Mock(code=0, why=None)), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    self.copies.body(["test", oid], None)
                except (SystemExit, fleetlib.Refused) as end:
                    print(end, file=err)
            self.assertIn(said, out.getvalue())
            self.assertEqual("is not there" in err.getvalue(), who == "builders")

    def test_a_conflict_put_right_and_not_committed_is_not_reported(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        self.write(self.repo, {"notes.txt": "three\n"})
        self.commit(self.repo)
        for verb, end in ((["merge", "main"], ["merge", "--quit"]), (["cherry-pick", "main"], ["cherry-pick", "--quit"])):
            with self.subTest(verb=verb):
                self.assertRaises(subprocess.CalledProcessError, git, self.at(oid), *verb)
                self.write(self.at(oid), {"notes.txt": "two\n"})
                git(self.at(oid), "add", "notes.txt")
                self.assertEqual(git(self.at(oid), "status", "--porcelain"), "")
                self.refused("has a %s begun and not ended" % verb[0], "done", oid, "--commit", sha)
                git(self.at(oid), *end)
        self.do("done", oid, "--commit", sha)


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

    def test_what_a_submodule_brings_is_scanned_too(self):
        oid = self.picked()
        self.write(self.at(oid) + "/lib", {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.bump(oid)
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("lib/conf.py:1 (commit ", dict(self.merge())[oid])
        self.assertFalse(os.path.exists(self.repo + "/lib/conf.py"))
        self.space("store", "builders", test=TESTED, scan_allows=["lib/conf.py"])
        self.do("free", oid)
        self.do("pick", oid)
        self.confirmed(oid, {"more.txt": "x\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")

    def test_a_submodule_git_is_told_to_ignore_is_seen_all_the_same(self):
        git(self.repo, "config", "--file", ".gitmodules", "submodule.lib.ignore", "all")
        self.commit(self.repo, "quiet")
        oid = self.picked()
        self.write(self.at(oid) + "/lib", {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.bump(oid)
        self.assertIn("lib", self.copies.dirty(self.at(oid)))
        git(self.at(oid), "update-index", "--cacheinfo", "160000,%s,lib" % git(self.at(oid) + "/lib", "rev-parse", "HEAD"))
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("lib/conf.py:1 (commit ", dict(self.merge())[oid])

    def test_a_repository_committed_as_no_submodule(self):
        oid = self.picked()
        git(self.at(oid), "clone", "-q", self.lib, "helper")
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        self.refused("helper is committed as a repository of its own", "done", oid, "--commit", sha)
        with mock.patch.object(self.copies, "no_submodule", return_value=None):
            self.do("done", oid, "--commit", sha)
        self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW)
        self.assertIn("sent back: helper is committed", dict(self.merge())[oid])

    def test_what_a_submodule_s_own_remote_has_is_not_the_order_s(self):
        oid = self.picked()
        self.write(self.lib, {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.commit(self.lib)
        lib = self.at(oid) + "/lib"
        git(lib, "-c", "protocol.file.allow=always", "fetch", "-q", self.lib, "main:refs/remotes/origin/main")
        git(lib, "checkout", "-q", "origin/main")
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")

    def test_the_inspector_s_copy_has_it_where_the_order_has(self):
        oid = self.picked()
        two = self.bump(oid)
        self.write(self.at(oid), {"notes.txt": "two\n"})
        self.do("done", oid, "--commit", self.commit(self.at(oid)))
        with self.copies.throwaway(self.config(), self.o(oid)) as at:
            self.assertEqual(git(at + "/lib", "rev-parse", "HEAD"), two)

    def test_an_order_sent_back_has_it_where_the_order_has(self):
        self.space("store", "builders", test="test ! -f lib/two.txt && " + TESTED)
        for what, files in (("one-thing", {"notes.txt": "two\n"}), ("another-thing", {"conf/.env": "A=1\n"})):
            with self.subTest(what=what):
                oid = self.picked(what)
                two = self.bump(oid)
                self.confirmed(oid, files)
                self.assertNotIn(dict(self.merge()).get(oid), (None, "merged"))
                self.assertEqual(git(self.at(oid) + "/lib", "rev-parse", "HEAD"), two)
                self.assertEqual(git(self.at(oid), "status", "--porcelain"), "")

    def test_a_merge_killed_before_it_brought_the_submodule_in(self):
        a = self.picked()
        two = self.bump(a)
        git(self.lib, "fetch", "-q", self.at(a) + "/lib", "HEAD:refs/heads/two")
        git(self.at(a) + "/lib", "fetch", "-q", "origin")            # on its own remote already: nothing keeps it for the copy
        self.confirmed(a, {})
        with mock.patch.object(self.merging, "_submodules_too", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.merge()
        self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "HEAD"), two)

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

    def test_it_is_clean_too_before_the_suite_and_after(self):
        self.space("store", "builders", test="test ! -e lib/built && echo x > lib/left && grep -qx one notes.txt")
        self.write(self.lib, {".gitignore": "built\n"})
        self.commit(self.lib)
        git(self.repo + "/lib", "-c", "protocol.file.allow=always", "pull", "-q", self.lib, "main")
        self.commit(self.repo, "a newer one")
        oid = self.picked()
        self.write(self.at(oid), {"lib/built": "x\n"})
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("exit 1", self.merge()[0][1])
        self.assertEqual([os.path.exists(self.at(oid) + "/lib/" + n) for n in ("built", "left")], [False, False])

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
        self.space("store", "builders", test="grep -qx one notes.txt")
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
        for ends in ("test ! -e more.txt", "true"):
            with self.subTest(ends=ends):
                self.space("store", "builders", test="%s && echo x > report.xml && echo y > notes.txt; %s" % (TESTED, ends))
                oid = self.picked()
                self.confirmed(oid, {"more.txt" if ends != "true" else "other.txt": "x\n"})
                self.merge()
                if ends != "true":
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

    def test_it_starts_whatever_stands_in_the_space_s_folder(self):
        self.write(self.repo, {".factory/handoff.md": "where I was\n"})
        self.assertEqual(self.start()[0], self.repo)
        self.assertFalse(os.path.exists(os.path.join(self.run_of()["copy"], ".factory")))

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

    def test_nor_when_what_came_after_cannot_be_stashed(self):
        self.start()
        at = self.run_of()["copy"]
        self.write(at, {"notes.txt": "tidy\n"})
        self.commit(at, "housekeeping: notes")
        self.write(at, {"notes.txt": "half\n"})
        open(os.path.join(at, git(at, "rev-parse", "--git-path", "index.lock")), "w").close()
        self.hk.done(self.config(), "builders", NOW + 86400)
        self.assertIn("merged", dict(self.merge(NOW + 86401)).values())
        self.assertEqual(git(self.repo, "show", "main:notes.txt"), "tidy")
        with open("%s.broken-%d/notes.txt" % (at, NOW + 86400)) as h:
            self.assertEqual(h.read(), "half\n")

    def test_a_run_begins_at_the_branch_whatever_the_folder_is_on(self):
        self.write(self.repo, {"more.txt": "x\n"})
        tip = self.commit(self.repo)
        git(self.repo, "checkout", "-q", "--detach", "HEAD~1")
        self.start()
        self.assertEqual(self.run_of()["head"], tip)
        self.hk.done(self.config(), "builders", NOW + 60)
        self.assertEqual(self.run_of()["outcome"], "returned")

    def test_edits_that_cannot_be_stashed_are_kept(self):
        self.start()
        at = self.run_of()["copy"]
        self.write(at, {"notes.txt": "half\n"})
        lock = git(at, "rev-parse", "--git-path", "index.lock")
        open(os.path.join(at, lock), "w").close()
        with self.assertRaises(self.hk.Refused) as e:
            self.hk.done(self.config(), "builders", NOW + 60)
        self.assertIn("holds what is not committed (M notes.txt)", str(e.exception))
        with open(at + "/notes.txt") as h:
            self.assertEqual(h.read(), "half\n")
        os.remove(os.path.join(at, lock))
        git(at, "checkout", "notes.txt")
        self.hk.done(self.config(), "builders", NOW + 61)
        self.assertFalse(os.path.exists(at))

if __name__ == "__main__":
    unittest.main()
