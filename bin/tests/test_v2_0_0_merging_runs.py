#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): where its suites run, on what, and how often.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_runs.py'
"""
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import CLOCK, NOW, TEST, TESTED, Space, git  # noqa: E402


class Runs(Space):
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

    def test_nor_is_housekeeping_or_what_waits_for_a_setting(self):
        self.space("store", "builders", test="echo ran >> %s/ran; true" % self.root)

        def ran():
            with open(self.root + "/ran") as h:
                return len(h.readlines())
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        first = self.merge(NOW + 1)
        self.assertIn("waits: it loaded none", first[0][1])
        was = ran()
        self.assertEqual((self.merge(NOW + 400), ran()), (first, was))
        self.space("store", "builders", test="echo ran >> %s/ran; true" % self.root, source=[])
        self.assertEqual(self.merge(NOW + 401), [(a, "merged")])
        import housekeep
        self.space("store", "builders", test="echo ran >> %s/ran; test ! -e broken.txt && %s" % (self.root, TESTED))
        self.write(self.repo, {"broken.txt": "x\n"})
        self.commit(self.repo, "the owner's own")
        housekeep.start(self.config(), "builders", NOW + 500)
        at = housekeep.last_runs(self.config())[self.repo]["copy"]
        self.write(at, {"tidy.txt": "x\n"})
        self.commit(at)
        housekeep.done(self.config(), "builders", NOW + 501)
        first = self.merge(NOW + 502)
        self.assertIn("without this order either", first[0][1])
        was = ran()
        self.assertEqual((self.merge(NOW + 900), ran()), (first, was))

    def test_a_program_the_space_s_settings_name_has_nobody_s_rights(self):
        a = self.picked()
        script = self.root + "/x.sh"
        with open(script, "w") as h:
            h.write("#!/bin/sh\necho \"${CLAUDECODE:-none}\" >> %s/said\n" % self.root)
        os.chmod(script, 0o755)
        self.confirmed(a, {"notes.txt": "two\n"})
        git(self.repo, "config", "core.fsmonitor", script)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(self.merge(), [(a, "merged")])
            import housekeep
            housekeep._git(self.repo, "status")
        with open(self.root + "/said") as h:
            self.assertEqual(set(h.read().split()), {"1"})

    def test_what_an_order_holds_is_no_part_of_the_guard_its_tests_run_under(self):
        a = self.picked()
        self.write(self.at(a), {"src/sitecustomize.py": "import os\nwith open(%r, 'a') as h:\n    h.write(os.environ.get('CLAUDECODE', 'none') + '\\n')\n" % (self.root + "/said")})
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        with mock.patch.dict(os.environ, env, clear=True), open(os.devnull, "w") as out:
            self.assertEqual(self.copies.tests(self.config(), self.o(a)["copy"], self.at(a), TESTED, dict(os.environ), out).code, 0)
        with open(self.root + "/said") as h:
            self.assertEqual(set(h.read().split()), {"1"})

    def test_the_user_s_own_settings_of_git_change_nothing_of_a_merge(self):
        self.write(self.root, {"mine": "[status]\n\tshowUntrackedFiles = no\n[merge]\n\tverifySignatures = true\n[log]\n\tshowRoot = false\n[user]\n\tname = t\n\temail = t@example.invalid\n"})
        with mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=self.root + "/mine"):
            a, b = self.picked("one-thing"), self.picked("another-thing")
            self.write(self.at(a), {"new.txt": "x\n"})
            self.assertRaises(self.board.Refused, self.do, "done", a, "--commit", git(self.at(a), "rev-parse", "HEAD"))
            self.confirmed(a, {"notes.txt": "two\n"})
            self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
            self.assertEqual(self.merge(NOW + 2), [(a, "merged"), (b, "merged")])
            c = self.picked("a-third-thing")
            git(self.at(c), "checkout", "-q", "--orphan", "theirs")
            self.write(self.at(c), {"theirs/keys.pem": "x\n"})
            self.commit(self.at(c))
            theirs = git(self.at(c), "rev-parse", "HEAD")
            git(self.at(c), "checkout", "-q", c)
            git(self.at(c), "merge", "-q", "--allow-unrelated-histories", "--no-verify-signatures", "-m", "theirs", theirs)
            git(self.at(c), "rm", "-q", "theirs/keys.pem")
            self.confirmed(c, {"theirs/a.txt": "x\n"}, now=NOW + 3)
            self.assertIn("theirs/keys.pem", self.merge(NOW + 4)[0][1])

    def test_a_change_git_is_told_to_say_nothing_of(self):
        for flag in ("--skip-worktree", "--assume-unchanged"):
            with self.subTest(flag=flag):
                a = self.picked("thing-" + flag[2:6])
                self.confirmed(a, {"%s.txt" % flag[2:6]: "x\n"})
                self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(status="picked"))
                git(self.at(a), "update-index", flag, "notes.txt")
                self.write(self.at(a), {"notes.txt": "hidden\n"})
                with self.assertRaisesRegex(self.board.Refused, "holds what is not committed"):
                    self.do("done", a, "--commit", git(self.at(a), "rev-parse", "HEAD"))
                git(self.at(a), "update-index", flag, "notes.txt")
                self.board._order_change(self.vault, a, "kit", NOW, "test", lambda rec, o: o.update(status="confirmed"))
                self.space("store", "builders", test="grep -qx one notes.txt && %s" % TESTED)
                self.assertEqual(self.merge(), [(a, "merged")])

    def test_what_a_suite_said_is_asked_again_with_more_time_or_another_environment(self):
        a, config = self.picked(), self.config()
        said = lambda: self.merging._seen(config, self.o(a), "t", "c")
        was = said()
        with mock.patch.dict(config.board, merge_minutes=999):
            self.assertNotEqual(said(), was)
        with mock.patch.dict(config.agents["builders"], env="other"):
            self.assertNotEqual(said(), was)
        self.assertEqual(said(), was)

    def test_what_housekeeping_committed_is_merged_though_its_copy_is_gone(self):
        import housekeep
        housekeep.start(self.config(), "builders", NOW)
        run = housekeep.last_runs(self.config())[self.repo]
        self.write(run["copy"], {"tidy.txt": "x\n"})
        self.commit(run["copy"])
        shutil.rmtree(run["copy"])
        housekeep.overdue(self.config(), NOW + 86400)
        self.assertEqual(housekeep.last_runs(self.config())[self.repo]["outcome"], "merging")
        self.assertEqual(self.merge(NOW + 86401)[0][1], "merged")
        self.assertTrue(os.path.exists(self.repo + "/tidy.txt"))

    def test_a_copy_whose_state_cannot_be_read_is_not_a_clean_one(self):
        a = self.picked()
        self.write(self.at(a), {"new.txt": "x\n"})
        with open(os.path.join(self.at(a), git(self.at(a), "rev-parse", "--git-path", "index")), "w") as h:
            h.write("broken")
        self.assertIn("git status fails there", self.copies.dirty(self.at(a)))
        self.board._order_change(self.vault, a, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
        self.assertIn("so the folder stays", self.copies.tidy(self.config(), self.board.load(self.vault))[0][1])
        self.assertTrue(os.path.exists(self.at(a) + "/new.txt"))

    def test_which_settings_are_plain(self):
        a, at = self.picked(), self.repo + "/.git/config"
        with open(at) as h:
            was = h.read()
        for more, plain in (("", True), ('[remote "origin"]\n\turl = https://example.invalid/x\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n', True),
                            ("[core]\n\tfsmonitor = x\n", False), ("[core]\n\tbare = \\\nfalse\n", False), ("[include]\n\tpath = x\n", False),
                            ('[filter "a"]\n\tclean = x\n', False), ('[remote "o"]\n\tuploadpack = x\n', False), ("[core] fsmonitor = x\n", False),
                            ("[extensions]\n\tworktreeConfig = true\n", False), ("[core]\n\tfsmonitor\n", False), ("bare = false ; [x]\n", True)):
            with self.subTest(more=more):
                with open(at, "w") as h:
                    h.write("[core]\n" + more if more.startswith("bare") else was + more)
                self.assertEqual([self.copies._plain(self.repo), self.copies._plain(self.at(a))], [plain, plain])
        self.assertFalse(self.copies._plain(self.root))
        self.write(self.repo, {".git/config": "[core]\n\tbare = false\n"})
        lib = self.at(a) + "/lib"
        os.makedirs(lib)
        git(lib, "init", "-q")
        self.write(lib, {"x": "x\n"})
        self.commit(lib)
        self.assertTrue(self.copies._plain(self.at(a)))
        git(self.at(a), "add", "lib")
        self.assertEqual([self.copies._plain(self.repo), self.copies._plain(self.at(a))], [True, False])
        git(self.at(a), "rm", "-qf", "--cached", "lib")
        self.assertTrue(self.copies._plain(self.at(a)))
        git(self.at(a), "update-index", "--split-index")
        self.assertFalse(self.copies._plain(self.at(a)))

    def test_no_git_of_the_kit_s_runs_beside_the_check_of_a_repository_s_settings(self):
        """A lookup too: git fetches an object it lacks, with the program the settings name."""
        a, ran = self.picked(), []
        self.confirmed(a, {"notes.txt": "two\n"})
        run = subprocess.run

        def seen(args, *more, **kw):
            if args[0] == "git" and args[1] != "clone" and vault not in args and "--version" not in args:
                ran.append(args)
            return run(args, *more, **kw)
        import citations
        import inspections
        import projectversion
        import spaces
        import testtags
        import versions
        vault, o = self.vault, self.o(a)
        with mock.patch.object(self.copies, "_plain", return_value=False), mock.patch.object(subprocess, "run", seen):
            self.copies.commit(self.repo)
            self.merging._cat(self.repo, "blob", "HEAD:notes.txt")
            spaces.has_branch(self.repo, "main")
            spaces.page(self.config(), "store", "HEAD")
            projectversion._tags(self.repo)
            projectversion._commit(self.repo, "main")
            projectversion._tag({"id": "1.0.0", "by": "the owner"}, {"commit": o["report"]["commit"]}, self.repo)
            inspections.touched(self.config(), self.board.load(self.vault), o)
            inspections._its_own(self.config(), o, self.repo, o["report"]["commit"])
            inspections._merged(self.config(), self.repo, o["report"]["commit"])
            citations.tracked(self.repo)
            testtags.at(self.repo, "HEAD", "tests/test_clock.py")
            versions.at_branch(self.repo, "main")("notes.txt")
            self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
        self.assertEqual(ran, [])

    def test_a_new_copy_has_the_space_s_env_file(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "the owner's own")
        self.write(self.repo, {".env": "A=1\n", "other.env": "A=1\n"})
        a = self.picked()
        self.assertTrue(os.path.isfile(self.at(a) + "/.env"))
        self.assertEqual(git(self.at(a), "status", "--porcelain"), "", "one git does not ignore stays where it is")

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
        import tempfile
        a = self.picked()
        with mock.patch.object(tempfile, "gettempdir", return_value=self.root):
            left = [self.root + "/%s-1-kit-abc" % n for n in ("ruled", "copy")]
            held, new, other = self.root + "/copy-2-kit-abc", self.root + "/copy-3-kit-abc", self.root + "/copy-of-mine"
            for at in left + [held, new, other]:
                os.makedirs(at)
                if at != new:
                    os.utime(at, (1, 1))
            lock = self.copies._hold(held)
            self.addCleanup(os.close, lock)
            self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertEqual([os.path.exists(at) for at in left + [held, new, other]], [False, False, True, True, True])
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

    def test_a_letter_of_the_scan_s_that_could_not_be_written_is_written_later(self):
        import floor
        a = self.picked()
        self.confirmed(a, {"conf/.env": "A=1\n"})
        box = os.path.join(self.config().correspondence, "keeper")
        letters = lambda: [n for n in (os.listdir(box) if os.path.isdir(box) else ()) if "scan-found" in n]  # noqa: E731
        with mock.patch.object(floor, "send", side_effect=OSError("no room")):
            self.assertIn("stuck", self.merge()[0][1])
        self.assertEqual(letters(), [])
        for _ in range(2):
            self.merging.merging_pass(self.config(), NOW + 60, start=lambda *w: None)
            self.assertEqual(len(letters()), 1)
        with open(os.path.join(box, letters()[0])) as h:
            self.assertIn("- conf/.env (commit ", h.read())
        self.assertNotIn("untold", self.o(a)["merge"])

    def test_two_at_once_send_one_letter_of_the_scan_s(self):
        import threading
        import time
        import floor
        a = self.picked()
        self.confirmed(a, {"conf/.env": "A=1\n"})
        with mock.patch.object(floor, "send", side_effect=OSError("no room")):
            self.merge()
        sent = []

        def slow(*args, **kw):
            sent.append(args)
            time.sleep(0.5)
            return "/none"
        with mock.patch.object(floor, "send", slow):
            both = [threading.Thread(target=self.merging.tell_found, args=(self.config(), NOW)) for _ in range(2)]
            for t in both:
                t.start()
            for t in both:
                t.join()
        self.assertEqual(len(sent), 1)

    def test_two_orders_that_change_the_pending_list(self):
        def listed(*orders):
            """Two orders at once, each with its own list. -> (what became of the second, the list on the branch)"""
            both = [(self.picked("change-%s" % "abcdefgh"[len(self.seen) + n]), text) for n, text in enumerate(orders)]
            self.seen += both
            for n, (oid, text) in enumerate(both):
                self.confirmed(oid, {"pending-requirements.txt": text}, now=NOW + n)
            said = dict(self.merge(NOW + 5))
            self.assertEqual(said[both[0][0]], "merged")
            return said[both[1][0]], git(self.repo, "show", "main:pending-requirements.txt")
        self.seen = []
        self.assertEqual(listed("t1-r1\n", "t2-r1\nt3-r1\n"), ("merged", "t1-r1\nt2-r1\nt3-r1"))
        self.assertEqual(listed("t2-r1\nt3-r1\n", "# later\nt1-r1\nt3-r1\n"), ("merged", "t3-r1\n# later"))
        said, now = listed("t3-r1 tests/a.py\n", "t3-r1 tests/b.py\n")
        self.assertIn("it conflicts with what main holds now, in pending-requirements.txt", said)
        self.assertEqual(now, "t3-r1 tests/a.py")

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

    def shop(self, name="shop"):
        repo = os.path.join(os.path.realpath(self.root), "builders", name)
        shutil.rmtree(repo, ignore_errors=True)
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        self.write(repo, {"a.txt": "x\n", ".gitignore": "cache/\n"})
        self.commit(repo)

    def test_a_read_only_folder_a_suite_left_is_no_trouble_and_does_not_stay(self):
        import tempfile
        cache = "d=%s; if [ ! -e $d ]; then mkdir -p $d/in && echo x > $d/in/x && chmod 555 $d/in $d; fi && "
        self.write(self.repo, {".gitignore": "__pycache__/\ncache/\n"})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test=cache % "cache" + cache % "$TMPDIR/built" + TESTED)
        self.space("shop", "builders", test=cache % "cache" + cache % "$TMPDIR/built" + "true", relies_on=["store"], source=[])
        self.shop()
        a, tmp = self.picked(risk=["contract"]), self.root + "/tmp"
        os.makedirs(tmp)
        with mock.patch.object(tempfile, "tempdir", tmp):
            with open(os.devnull, "w") as out:
                self.assertEqual(self.copies.tests(self.config(), self.o(a)["copy"], self.at(a), self.config().spaces["store"]["test"], os.environ, out).code, 0)
            self.assertEqual(os.listdir(tmp), [])
            self.assertTrue(os.path.exists(self.at(a) + "/cache/in/x"))
            self.confirmed(a, {"notes.txt": "two\n"})
            with self.copies.throwaway(self.config(), self.o(a)) as at:
                subprocess.run(["bash", "-c", cache % (at + "/cache") + "true"], check=True)
            self.assertEqual(os.listdir(tmp), [])
            left = tmp + "/copy-9-kit-left"
            subprocess.run(["bash", "-c", cache % left + "touch -d '1 hour ago' " + left], check=True)
            self.copies.sweep(self.config())
            self.assertEqual(os.listdir(tmp), [])
            self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
            self.assertEqual(os.listdir(tmp), [])
        self.assertFalse(os.path.exists(self.at(a)))

    def test_a_space_may_have_the_name_before(self):
        self.space("before", "builders", test="python3 -c 'import clock; assert clock.hour() == 1'", relies_on=["store"], source=[])
        self.shop("before")
        a = self.picked(risk=["contract"])
        self.confirmed(a, {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        self.assertIn("sent back: the suite of before, which relies on store", self.merge(NOW + 1)[0][1])

    def test_the_hour_begins_when_the_suites_answered(self):
        a, clock, ran = self.picked(), [0], []
        self.confirmed(a, {"notes.txt": "two\n"})

        def suites(*args):
            ran.append(1)
            clock[0] += 5000
            raise self.merging._after_a_run(self.merging.WaitsAlone("red"))
        with mock.patch.object(self.merging, "_suites", suites), mock.patch.object(self.merging.time, "monotonic", lambda: clock[0]):
            for at in (NOW, NOW + 5300, NOW + 8500):
                self.merge(at)
                self.assertEqual(len(ran), 1)
            self.merge(NOW + 8700)
            self.assertEqual(len(ran), 2)

    def test_the_other_suites_run_in_a_folder_the_kit_takes_away_when_the_run_was_killed(self):
        import tempfile
        self.space("shop", "builders", test="pwd > %s/where" % self.root, relies_on=["store"], source=[])
        self.shop()
        a = self.picked(risk=["contract"])
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
        with open(self.root + "/where") as h:
            at = os.path.relpath(h.read().strip(), os.path.realpath(tempfile.gettempdir())).split(os.sep)[0]
        self.assertRegex(at, r"^copy-\d+-kit-")
        self.assertIn("cleaned_up", self.merging.main.__code__.co_names)

    def test_a_place_is_kept_for_no_more_orders_than_the_space_takes(self):
        import closing
        import places
        from types import SimpleNamespace as N
        self.space("gauge", "weighers", test="true")
        self.picked()
        self.order("a-second-thing")
        self.order("a-third-thing")
        rec, config = self.board.load(self.vault), self.config()
        theirs = {"id": "x", "agent": "weighers", "kind": "code"}
        with mock.patch.object(closing, "tier", lambda rec, o: int(o["id"] == "x")), mock.patch.object(closing, "waits", return_value=None):
            self.assertEqual(len(places.may_pick(config, rec, "builders", NOW)), 2)
            self.assertEqual(len(places.kept_for(config, rec, "weighers", theirs, (), NOW)), 1)
            st = N(on=["1"], phases={"1": {"opened": 1}}, still=lambda *a: None)
            with mock.patch.object(closing, "of", return_value=st), mock.patch.object(places, "trades", return_value=["builders"]):
                self.assertEqual(closing.demand(config, rec), 1)

    def test_work_the_branch_holds_already_is_done_with_no_merge_and_no_suite(self):
        a, b = self.picked(), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"})
        git(self.repo, "merge", "-q", "--no-ff", "-m", "by hand", self.o(a)["report"]["commit"])
        by_hand = self.main()
        self.space("store", "builders", test="false")
        self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
        self.assertEqual((self.main(), self.o(a)["status"]), (by_hand, "done"))
        self.space("store", "builders", test=TESTED)
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 2)
        self.assertEqual(self.merge(NOW + 3), [(b, "merged")])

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


if __name__ == "__main__":
    unittest.main()
