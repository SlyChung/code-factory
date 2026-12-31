#!/usr/bin/env python3
"""v2.0.0 (part 3, K1): each order works in its own copy of its space, and its tests run on that copy.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_copies.py'
"""
import io
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(KIT, "bin"))
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as Wd  # noqa: E402

NOW = W.NOW
TESTED = "python3 -m unittest discover -q -s tests -t ."
CLOCK = "def hour():\n    return %d\n"
TEST = "import unittest\nimport clock\n\n\nclass Hour(unittest.TestCase):\n    def test_hour(self):\n        self.assertEqual(clock.hour(), %d)\n"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True,
                          capture_output=True, text=True).stdout.strip()


class Space(Wd.Board):
    """A factory with the space `store`: a module `clock` under src, and its test."""
    OWN_COPIES = True
    more = {"test": TESTED}

    def setUp(self):
        super().setUp()
        import copies
        import merging
        self.copies, self.merging = copies, merging
        self.space("store", "builders", **self.more)
        self.repo = os.path.join(os.path.realpath(self.root), "builders", "store")
        shutil.rmtree(self.repo)
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        self.write(self.repo, {"src/clock/__init__.py": CLOCK % 1, "tests/test_clock.py": TEST % 1, "tests/__init__.py": "", "notes.txt": "one\n",
                               ".gitignore": "__pycache__/\n"})
        self.commit(self.repo, "first")
        self.task = self.new_task("the clock")

    def write(self, folder, files):
        for name, text in files.items():
            at = os.path.join(folder, name)
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, "w") as h:
                h.write(text)

    def commit(self, folder, message="work"):
        git(folder, "add", "-A")
        git(folder, "commit", "-q", "-m", message)
        return git(folder, "rev-parse", "HEAD")

    def do(self, *args, who="owner", now=NOW):
        said = []
        self.board.run(list(args), self.config(), who, now, out=said.append)
        return "\n".join(said)

    def refused(self, words, *args):
        with self.assertRaises(self.board.Refused) as e:
            self.do(*args)
        self.assertIn(words, str(e.exception))

    def order(self, what="change-the-clock", **extra):
        return self.board.add_order(self.vault, self.task, "builders", NOW, what=what, extra=dict({"kind": "code", "status": "open"}, **extra))

    def o(self, oid):
        return self.board.load(self.vault).orders[oid]

    def at(self, oid):
        return self.copies.path(self.config(), self.o(oid))

    def picked(self, what="change-the-clock", **extra):
        oid = self.order(what, **extra)
        self.do("pick", oid)
        return oid

    def confirmed(self, oid, files, now=NOW):
        """The order's work done in its copy, reported and confirmed. -> its commit."""
        self.write(self.at(oid), files)
        sha = self.commit(self.at(oid))
        self.do("done", oid, "--commit", sha, now=now)
        self.board.rule(self.vault, oid, "confirm", "", "inspector", now)
        return sha

    def merge(self, now=NOW):
        return self.merging.work(self.config(), "store", now)

    def main(self):
        return git(self.repo, "rev-parse", "main")


class Copies(Space):
    def test_a_pick_makes_the_order_s_copy_on_a_branch_of_its_name(self):
        oid = self.order()
        said = self.do("pick", oid)
        at = os.path.join(os.path.realpath(self.root), "_copies", "store", oid)
        self.assertIn(at, said)
        self.assertEqual((self.at(oid), git(at, "branch", "--show-current"), git(at, "rev-parse", "HEAD")), (at, oid, self.main()))
        self.assertEqual(self.o(oid)["copy"], {"space": "store", "name": oid, "base": self.main(), "slot": 0, "at_once": 2, "made": NOW})
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_two_orders_in_one_space_and_no_third(self):
        import places
        a, b, c = self.order("one-thing"), self.order("another-thing"), self.order("a-third-thing")
        self.do("pick", a)
        rec = self.board.load(self.vault)
        self.assertIsNone(places.clash(rec, rec.orders[b], places.in_work(rec, "builders")))
        self.do("pick", b)
        rec = self.board.load(self.vault)
        self.assertEqual(rec.orders[b]["copy"]["slot"], 1)
        self.assertEqual(places.clash(rec, rec.orders[c], places.in_work(rec, "builders"))["id"], a)
        self.assertIn("store takes 2 orders at once", places.refusal(self.config(), rec, "builders", c))
        self.confirmed(a, {"notes.txt": "two\n"})
        rec = self.board.load(self.vault)
        self.assertEqual(rec.orders[a]["status"], "confirmed")
        self.assertIsNotNone(places.clash(rec, rec.orders[c], places.in_work(rec, "builders")), "from the pick to the merge")
        self.assertEqual(self.merge(), [(a, "merged")])
        rec = self.board.load(self.vault)
        self.assertIsNone(places.clash(rec, rec.orders[c], places.in_work(rec, "builders")))

    def test_off_the_order_works_in_the_space_s_folder_one_at_a_time(self):
        import places
        for off in ({"board": "\n[board]\nown_copies = false\n"}, {"space": False}):
            with self.subTest(off=off):
                self.spaces["store"].pop("own_copies", None)
                if "space" in off:
                    self.spaces["store"]["own_copies"] = False
                self.write_config(off.get("board", ""))
                a, b = self.order("one-thing"), self.order("another-thing")
                self.do("pick", a)
                self.assertNotIn("copy", self.o(a))
                self.assertFalse(os.path.exists(os.path.join(self.root, "_copies", "store", a)))
                rec = self.board.load(self.vault)
                self.assertEqual(places.clash(rec, rec.orders[b], places.in_work(rec, "builders"))["id"], a)
                self.do("done", a, "--commit", self.main())
                self.board.rule(self.vault, a, "confirm", "", "inspector", NOW)
                self.assertEqual(self.o(a)["status"], "done")

    def test_a_space_with_no_commit_makes_no_copy(self):
        self.space("empty", "builders", test=TESTED)
        shutil.rmtree(os.path.join(self.root, "builders", "empty", ".git"))
        git(os.path.join(self.root, "builders", "empty"), "init", "-q", "-b", "main")
        self.task = self.new_task("another", component="empty")
        oid = self.order()
        self.refused("empty has no commit on its branch main", "pick", oid)
        self.assertEqual(self.o(oid)["status"], "open")

    def test_what_a_dead_session_left_is_there_for_the_next(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "half way\n"})
        self.do("ask", oid, "--to", "keeper", "--question", "which hour?", "--where", "half way")
        self.board._order_change(self.vault, oid, "kit", NOW, "freed", lambda rec, o: self.board._move(o, "open", "the kit", NOW))
        said = self.do("pick", oid)
        self.assertIn("work in it that is not committed", said)
        with open(os.path.join(self.at(oid), "notes.txt")) as h:
            self.assertEqual(h.read(), "half way\n")

    def test_one_picked_again_is_told_that_the_branch_has_moved(self):
        oid = self.picked()
        self.assertNotIn("moved on", self.again(oid))
        self.write(self.repo, {"other.txt": "x\n"})
        self.commit(self.repo)
        self.assertIn("main has moved on since: where the order needs what is new there, `git merge main` in its copy", self.again(oid))
        git(self.at(oid), "merge", "-q", "main")
        self.assertNotIn("moved on", self.again(oid))

    def test_an_owner_s_chore_says_where_its_tests_and_code_go(self):
        self.board.add_task(self.vault, "p1-t60-builders", "p1-clock1", "the clock's first start", "planner", NOW, component="owner", kind="chore")
        rid = self.board.add_requirement(self.vault, "p1-t60-builders", "The clock starts", "planner", NOW, run_owner=True)
        add = ("add", "order", "p1-t60-builders", "start-the-clock", "--agent", "builders", "--covers", rid)
        self.refused("say where its tests and code go, --space gauge|store", *add)
        self.do(*add, "--space", "store")
        made = [o for o in self.board.load(self.vault).orders.values() if o.get("task") == "p1-t60-builders"]
        self.assertEqual([o["repo"] for o in made], ["store", "store"])
        tests = next(o["id"] for o in made if o["kind"] == "tests")
        self.board._order_change(self.vault, tests, "kit", NOW, "test", lambda rec, o: o.update(status="open"))
        self.do("pick", tests)
        self.assertEqual(self.o(tests)["copy"]["space"], "store")
        self.refused("shelf is no space of builders's", *add, "--space", "shelf")
        self.refused("names its own space", "add", "order", self.task, "one-thing", "--space", "store")
        old = self.order("an-old-one")
        self.board._order_change(self.vault, old, "kit", NOW, "test", lambda rec, o: o.update(task="p1-t60-builders"))
        self.refused("say where its tests and code go", "pick", old)
        del self.spaces["gauge"]
        self.write_config(self._extra)
        self.do("pick", old)
        self.assertEqual(self.o(old)["copy"]["space"], "store", "its trade's only one")

    def again(self, oid):
        self.do("stuck", oid, "--why", "it fell over", "--where", "half way")
        self.do("free", oid)
        return self.do("pick", oid)

    def test_a_missing_copy_is_made_again_from_its_branch(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        shutil.rmtree(self.at(oid))
        self.assertIn("was missing, and is made again", self.again(oid))
        self.assertEqual(git(self.at(oid), "rev-parse", "HEAD"), sha)

    def test_a_broken_copy_is_set_aside_and_never_deleted(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        os.unlink(os.path.join(self.at(oid), ".git"))
        self.assertIn("is set aside, at ", self.again(oid))
        aside = [n for n in os.listdir(os.path.dirname(self.at(oid))) if ".broken-" in n]
        with open(os.path.join(os.path.dirname(self.at(oid)), aside[0], "notes.txt")) as h:
            self.assertEqual(h.read(), "two\n")
        self.assertEqual(git(self.at(oid), "status", "--porcelain"), "")
        self.assertEqual([r for r, line in self.copies.check(self.config(), self.board.load(self.vault)) if aside[0] in line], ["copy.unowned"])

    def test_the_done_form_takes_the_branch_s_newest_commit_with_nothing_left_out(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        first = self.commit(self.at(oid))
        self.write(self.at(oid), {"notes.txt": "three\n"})
        self.refused("holds what is not committed", "done", oid, "--commit", first)
        second = self.commit(self.at(oid))
        self.refused("is not the newest commit of its branch", "done", oid, "--commit", first)
        self.refused("is no commit of its copy's", "done", oid, "--commit", "abcdef1234")
        self.do("done", oid, "--commit", second[:9])
        self.assertEqual(self.o(oid)["report"]["commit"], second)

    def test_factory_check_names_a_copy_nothing_owns(self):
        import fleetcheck
        oid = self.picked()
        other = os.path.join(self.root, "_copies", "store", "p1-t9-wo99-gone")
        os.makedirs(other)
        found = [line for rule, line in fleetcheck.check_spaces(self.config()) if rule == "copy.unowned"]
        self.assertEqual(len(found), 1, found)
        self.assertIn("p1-t9-wo99-gone", found[0])
        self.assertNotIn(oid, found[0])

    def test_a_withdrawn_order_s_copy_goes_and_what_was_not_merged_stays_on_its_branch(self):
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        at = self.at(oid)

        def end(rec, o):
            o["status"] = "withdrawn"
        self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", end)
        said = self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertIn("holds work that was never merged", said[0][1])
        self.assertFalse(os.path.exists(at))
        self.assertEqual(git(self.repo, "rev-parse", oid), sha)

    def test_which_copy_a_subagent_wrote_to_is_forgotten_after_a_week(self):
        import order_copies
        config = self.config()
        for sub in ("long-ago", "today"):
            order_copies.pinned(config, sub, "store/some-copy")
        old = os.path.join(order_copies.pins(config), "long-ago")
        os.utime(old, (1, 1))
        self.copies.tidy(config, self.board.load(config.vault_dir))
        self.assertEqual(os.listdir(order_copies.pins(config)), ["today"])

    def test_the_brief_says_where_the_work_is(self):
        import inspections
        oid = self.picked()
        text = "\n".join(inspections.brief(self.config(), oid))
        self.assertIn("work only in: %s, on the branch %s" % (self.at(oid), oid), text)
        self.assertIn("factory copy test %s" % oid, text)
        self.assertNotIn("branch: main. Its tests", text)
        self.write(self.repo, {"CLAUDE.md": "What the space says.\n"})
        self.write(self.at(oid), {"CLAUDE.md": "What the order made of it.\n"})
        text = "\n".join(inspections.brief(self.config(), oid))
        self.assertIn("What the order made of it.", text)
        self.assertNotIn("What the space says.", text)


class Proof(Space):
    """What a run of the tests proves."""

    def run_tests(self, oid, *args, base=None):
        out = open(os.path.join(self.root, "said"), "w+")
        self.addCleanup(out.close)
        o, c = self.o(oid), self.config()
        got = self.copies.tests(c, o["copy"], self.at(oid), c.spaces["store"]["test"], base or self.copies.environment(c, o), out, args=args)
        out.seek(0)
        self.said = out.read()
        return got

    def an_environment(self):
        """A real environment, with an older version of the space installed in it. -> its name."""
        import versions
        c = self.config()
        at = versions.prefix(c, "ceramics")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", at], check=True)
        site = subprocess.run([os.path.join(at, "bin", "python"), "-c", "import site; print(site.getsitepackages()[0])"], check=True,
                              capture_output=True, text=True).stdout.strip()
        self.write(site, {"clock/__init__.py": CLOCK % 1})
        return "ceramics", site

    def test_the_import_trap(self):
        env, site = self.an_environment()
        oid = self.picked()
        self.board._order_change(self.vault, oid, "kit", NOW, "x", lambda rec, o: o.update(env=env))
        self.write(self.at(oid), {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        import versions
        plain = subprocess.run(["bash", "-c", TESTED], cwd=self.at(oid), env=versions.surroundings(self.config(), env), capture_output=True, text=True)
        self.assertNotEqual(plain.returncode, 0, "the installed older clock is what the tests find by themselves")
        got = self.run_tests(oid)
        self.assertEqual((got.code, got.why), (0, None), self.said)

    def test_the_kit_s_plugin_as_its_pages_give_it(self):
        oid = self.picked()
        self.write(self.at(oid), {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        kit = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(kit, "agents", "component", "CLAUDE.md"), encoding="utf-8") as h:
            page = next(re.findall(r"`(.*-p factory_req.*?)`", l)[0] for l in h if "-p factory_req" in l)
        for command in ("python3 -m pytest -p factory_req", page.replace("{{kit}}", kit).replace("python ", "python3 ")):
            with self.subTest(command=command):
                self.space("store", "builders", test=command)
                got = self.run_tests(oid)
                self.assertEqual((got.code, got.why), (0, None), self.said)
                self.assertIn("requirements: 0 tagged tests", self.said)
        self.space("store", "builders", test="PYTHONPATH=src " + TESTED)
        got = self.run_tests(oid)
        self.assertIn("a command that sets PYTHONPATH keeps what is there", got.why)
        self.assertTrue(got.unset, "the owner's to put right")

    def test_a_run_on_the_installed_copy_does_not_count(self):
        env, site = self.an_environment()
        oid = self.picked()
        self.board._order_change(self.vault, oid, "kit", NOW, "x", lambda rec, o: o.update(env=env))
        self.write(self.at(oid), {"tests/__init__.py": "import sys\nsys.path.insert(0, %r)\n" % site})
        got = self.run_tests(oid)
        self.assertEqual(got.code, 0, self.said)
        self.assertIn("it loaded store's module clock from %s" % site, got.why)
        self.assertFalse(got.green)

    def test_a_run_on_the_space_s_own_folder_does_not_count_even_from_a_process_that_was_killed(self):
        oid = self.picked()
        self.write(self.at(oid), {"tests/__init__.py": "", "tests/test_clock.py":
                                  "import os, sys\nif not os.fork():\n    sys.path.insert(0, %r)\n    import clock\n    os._exit(0)\nos.wait()\n"
                                  % os.path.join(self.repo, "src") + TEST % 1})
        got = self.run_tests(oid)
        self.assertEqual(got.code, 0, self.said)
        self.assertIn("from %s" % self.repo, got.why)

    def test_a_run_that_loads_none_of_its_modules_does_not_count(self):
        oid = self.picked()
        self.write(self.at(oid), {"tests/test_clock.py": "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_t(self):\n        pass\n"})
        got = self.run_tests(oid)
        self.assertEqual(got.code, 0, self.said)
        self.assertIn("it loaded none of store's modules (clock)", got.why)
        self.space("store", "builders", test=TESTED, source=[])
        self.assertIsNone(self.run_tests(oid).why, "source = []: it has none to load")

    def test_the_environment_s_own_start_is_still_run(self):
        self.write(self.root, {"its/sitecustomize.py": "import os\nos.environ['STARTED'] = 'yes'\n"})
        oid = self.picked()
        self.write(self.at(oid), {"tests/test_start.py": "import os\nassert os.environ['STARTED'] == 'yes'\n"})
        got = self.run_tests(oid, base=dict(os.environ, PYTHONPATH=os.path.join(self.root, "its")))
        self.assertEqual((got.code, got.why), (0, None), self.said)

    def test_two_runs_meet_nowhere(self):
        self.enterContext(mock.patch.object(self.copies, "PORTS_FOLDER", os.path.join(self.root, "ports-%d")))      # no other test's runs are in it
        a, b = self.picked("one-thing"), self.picked("another-thing")
        said = {}
        for oid in (a, b):
            self.write(self.at(oid), {"tests/test_env.py": "import os, clock\nprint('ENV', '|'.join(os.environ[k] for k in "
                                      "('TMPDIR', 'XDG_RUNTIME_DIR', 'COMPOSE_PROJECT_NAME', 'COPY_PORT', 'COPY_NAME')), flush=True)\n"})
            self.assertTrue(self.run_tests(oid).green, self.said)
            said[oid] = [l for l in self.said.splitlines() if l.startswith("ENV ")][0][4:].split("|")
        self.assertFalse(set(said[a]) & set(said[b]))
        self.assertEqual((said[a][3], said[b][3]), ("21000", "21020"))
        self.assertRegex(os.path.basename(said[a][0]), r"^copy-%d-" % self.board.order_number(a))
        self.assertFalse(os.path.exists(said[a][0]), "its scratch folder goes with it")

    def test_the_command(self):
        import session as S
        oid = self.picked()
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        run = lambda where, *args: S.factory(["copy", *args], os.path.join(self.root, where), env)  # noqa: E731
        r = run("builders", "wo%d" % self.board.order_number(oid))
        self.assertEqual((r.returncode, r.stdout.splitlines()[0]), (0, self.at(oid)), r.stderr)
        r = run("builders", "test", oid, "-k", "nothing_named_so")
        self.assertIn("-k nothing_named_so", r.stdout)
        r = run("builders", "test", oid)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("it counts: its modules came from the copy", r.stdout)
        r = run("readers", "test", oid)
        self.assertEqual((r.returncode, "is builders's order" in r.stderr), (2, True), r.stderr)


if __name__ == "__main__":
    unittest.main()
