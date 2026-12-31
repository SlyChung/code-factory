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
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402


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

    def test_a_move_stopped_half_way_with_line_ends_of_git_s_own(self):
        self.write(self.repo, {".gitattributes": "*.bat text eol=crlf\n", "run.bat": "one\n", "old.bat": "one\n"})
        self.commit(self.repo, "for another system")
        oid = self.picked()
        self.confirmed(oid, {"run.bat": "two\n", "old.bat": "two\n"})
        self.merging.write_state(self.config(), "store", {"order": oid, "before": self.main(), "result": self.o(oid)["report"]["commit"], "at": NOW})
        for name, text in (("run.bat", b"two\r\n"), ("old.bat", b"one\r\n")):
            with open(os.path.join(self.repo, name), "wb") as h:
                h.write(text)
        self.assertEqual(self.merge(), [(oid, "merged")])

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

    def test_a_copy_is_as_a_fresh_one_before_its_suite_and_its_secrets_are_known(self):
        self.write(self.repo, {".gitignore": "__pycache__/\nbuilt/\n.env\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="test ! -e built && grep -qx one notes.txt")
        oid = self.picked("one-thing")
        self.write(self.at(oid), {"built/x": "1\n", ".env": "SHOP_PASSWORD=kettle-and-lamp\n"})
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("exit 1", self.merge()[0][1])
        self.assertEqual([os.path.exists(os.path.join(self.at(oid), x)) for x in ("built", ".env")], [False, False])
        self.do("pick", oid)
        self.confirmed(oid, {"b.py": "p = 'kettle-and-lamp'\n"}, now=NOW + 9)
        self.assertIn("b.py:1 (commit ", self.merge(NOW + 10)[0][1], "what its own .env held")

    def test_no_session_and_no_suite_makes_a_merge(self):
        import versions
        with mock.patch.object(versions, "in_a_session", return_value="CLAUDECODE is set"), mock.patch.object(self.merging, "work") as work, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.merging.main(["work", "store"]), 2)
        work.assert_not_called()

    def test_neither_a_merge_nor_a_push_begins_while_the_kit_s_files_change(self):
        import pushing
        import repair
        import restarts
        import versions
        config, at = self.config(), time.time() + 3600
        for module in (self.merging, pushing):
            def begun(*lock, now=None):
                with mock.patch.dict(os.environ, FACTORY_TOML=config.path), mock.patch.object(versions, "in_a_session", return_value=None), \
                        mock.patch.object(module, "work", return_value=[]) as work, \
                        mock.patch.object(pushing, "wanted", return_value={"store": {}}), contextlib.redirect_stdout(io.StringIO()) as out, \
                        mock.patch.object(module, "BEGAN", at), mock.patch.object(restarts.time, "time", return_value=now or at + 20), mock.patch.object(restarts.agentup, "lock", *lock or [restarts.agentup.lock]):
                    self.assertEqual(module.main(["work", "store"]), 0)
                self.assertEqual("not begun" in out.getvalue(), not work.called)
                return work.called
            with self.subTest(module.__name__):
                self.assertTrue(begun())
                self.assertFalse(begun(lambda fd, wait: False), "a repair, a restart or an install has the lock")
                repair.write_json(repair.applying_path(config), {"repair": "x"})
                self.assertFalse(begun(), "one stopped half way")
                os.remove(repair.applying_path(config))
                at = os.stat(module.__file__).st_ctime - 9
                self.assertFalse(begun(), "a file changed since the process began, which had read some of them by the time it came here")
                at = 0.0
                self.assertTrue(begun(now=20.0), "the machine's clock was put back")
                at = time.time() + 3600

    def test_a_kit_that_cannot_be_made_whole_is_on_health_for_the_merges_and_the_pushes(self):
        import floor
        import pushing
        import repair
        import restarts
        self.confirmed(self.picked(), {"notes.txt": "two\n"})
        config, begun, tip = self.config(), [], self.main()
        whole = [repair.applying_path(config), repair.not_whole_path(config)]

        def passes():
            begun.clear()
            with mock.patch.object(pushing, "wanted", return_value={"store": {}}), mock.patch.object(pushing, "due", return_value=[("store", tip, {})]), \
                    mock.patch.object(pushing, "lines", return_value=[]):
                self.merging.merging_pass(config, time.time(), start=lambda *w: begun.append("merge"))
                pushing.pushing_pass(config, time.time(), start=lambda *w: begun.append("push"))
            floor.clear_findings(config, time.time(), only="push")          # as under a shut gate, where no other pass clears any
            return list(begun), [f["what"] for f in floor.findings(config) if f["letter"] == "pushes and merges"]
        for path in whole:
            repair.write_json(path, {"repair": "x"})
        got, [said] = passes()
        self.assertEqual((got, said[:63]), ([], "nothing is merged or pushed: the installed kit is not whole: a "))
        self.assertEqual(pushing.read_state(config).get("spaces") or {}, {}, "it is no push that failed: once the kit is whole each goes at once")
        for path in whole:
            os.remove(path)
        self.assertEqual(passes(), (["merge", "push"], []), "the owner installed the release again")
        with mock.patch.object(restarts, "_read_whole", side_effect=MemoryError()):
            self.assertEqual(restarts.read_whole(config, "merging", time.time()), "MemoryError: ", "one with no words is no leave to begin")
        self.assertEqual(passes(), (["merge", "push"], ["nothing is merged or pushed: MemoryError: "]), "it is tried at each pass, and said")
        with mock.patch.object(restarts, "_read_whole", return_value=None):
            restarts.read_whole(config, "merging", time.time())
        self.assertEqual(passes()[1], [])

    def test_what_a_merge_and_a_push_run_on_is_all_read_as_they_begin(self):
        import glob
        import restarts
        files = [p for top in ("bin", "hooks", "hooks/*", "monitor/collector") for p in glob.glob(os.path.join(restarts.repair.KIT, top, "*.py"))]
        names = [os.path.basename(p) for p in files]
        self.assertEqual({n for n in names if names.count(n) > 1} - {"hook.py", "record.py"}, set(), "a module's name is one file's alone")
        for name in ("merging", "pushing"):
            got = subprocess.run([sys.executable, "-c", "import sys, time; sys.path[:0] = %r; import restarts; import fleetlib\n"
                                  "print(restarts.read_whole(fleetlib.config(), %r, time.time() + 3600)); had = set(sys.modules)\n"
                                  "import board, closing, floor, halt, housekeep, inspections, merging, pushing, theloop, versions; import fleetwatch, taskholds, places, theloop, statusfile\n"
                                  "sys.path += [%r + x for x in ('/hooks/usage_gate', '/hooks/drain_inbox', '/hooks/capcheck', '/monitor/collector')]\n"
                                  "import usage_gate, readings, drain_settings, reqform, letters_source, factory_site, health_source; print(sorted(set(sys.modules) - had))" % (
                                      [os.path.join(restarts.repair.KIT, "bin"), os.path.join(restarts.repair.KIT, "hooks")], name, restarts.repair.KIT)],
                                 capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.config().path))
            self.assertEqual((got.stdout, got.stderr), ("None\n[]\n", ""))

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
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o.update(kind="one", phase="code", frozen={"commit": sha}, says={"r1": "x"}, said_at=NOW, retired=["r2"]))
        self.assertIn("stuck", self.merge()[0][1])
        self.do("free", oid)
        self.assertEqual((self.board.phase_of(self.o(oid)), self.o(oid).get("frozen")), ("tests", None))
        self.assertEqual([k for k in ("says", "said_at", "retired") if k in self.o(oid)], [])       # accepted on what the spec says then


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

    def test_a_line_its_branch_brought_into_a_file_of_its_own_is_not_its_work(self):
        import inspections
        lines = [str(n) for n in range(1, 41)]
        text = lambda **new: {"both.txt": "\n".join(new.get("l" + n, n) for n in lines) + "\n"}  # noqa: E731
        self.write(self.repo, text())
        self.commit(self.repo, "as it was")
        oid = self.picked()
        self.write(self.at(oid), text(l5="first"))
        first = self.commit(self.at(oid))
        self.write(self.repo, text(l30="theirs"))
        self.commit(self.repo, "another order's")
        git(self.at(oid), "merge", "-q", "--no-edit", "main")
        self.write(self.at(oid), text(l5="first", l12="mine", l30="theirs"))
        self.do("done", oid, "--commit", self.commit(self.at(oid)))
        config, rec, o = self.config(), self.board.load(self.vault), self.o(oid)
        with mock.patch.object(inspections, "earlier", return_value=[{"commit": first}]):
            said = [inspections._on_changed_line(config, rec, o, "both.txt" + x) for x in (":12", ":30", ":5", ":25-35", ":10-35", "")]
        self.assertEqual(said, [True, False, False, False, True, True])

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

    def test_whose_a_commit_is_says_nothing_of_a_secret(self):
        self.write(self.repo, {".gitignore": "__pycache__/\n.env\n"})
        self.commit(self.repo, "the owner's own")
        self.write(self.repo, {".env": "AUTH_DOMAIN=example.invalid\n"})          # as the test's own commits are signed
        self.assertEqual(self.said({"b.py": "x = 1\n"}), "merged")
        oid = self.picked("another-thing")
        self.write(self.at(oid), {"c.py": "x = 1\n"})
        sha = self.commit(self.at(oid), "seen\n\nit asks example.invalid")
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
