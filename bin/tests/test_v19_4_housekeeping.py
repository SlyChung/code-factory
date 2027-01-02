#!/usr/bin/env python3
"""v19.4 (K5): a room's housekeeper, bounded by the kit.

At housekeeping, with nothing open on its list, a room runs `factory housekeep start`: the kit names one of its
repositories not tidied within housekeeping.every_days (one a housekeeping, the longest untidied first), records the
run with its deadline (housekeeping.minutes) and the commit it starts from, and the room briefs its housekeeper on it.
`factory housekeep done` records what it returned: each behaviour finding becomes a gap for the planner, each security
finding outside its limits a gap escalated to the owner; neither changes a file. A run past its time is put back: what
it changed is stashed, nothing lost and nothing committed. The kit refuses, through each crew repository's commit-msg
hook, a housekeeping commit that touches a test or a file that sets behaviour by its path, one past the run's time,
and a commit during a run that does not say it is housekeeping.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_housekeeping.py'
"""
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

NOW, DAY, MIN = W.NOW, 86400, 60


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", repo, "-c", "user.name=Room", "-c", "user.email=room@example.invalid"] + list(args),
                       capture_output=True, text=True)
    if check and r.returncode:
        raise AssertionError("git %s: %s" % (" ".join(args), r.stderr))
    return r


def spaces_of(repos_of):
    """The first repository of a room is the space the toy board's tasks name."""
    first = {"builders": "store", "readers": "shelf"}
    return {(first.get(stem) if n == 0 and rel == stem else os.path.basename(rel)): {"room": stem, "dir": rel}
            for stem, rels in repos_of.items() for n, rel in enumerate(rels)}


class Housekeeping(C.Board):
    repos_of = {"builders": ("builders",)}
    SPACES = spaces_of(repos_of)

    def __init_subclass__(cls, **more):          # a plain value of each class's own: what a kept shape is told apart by
        super().__init_subclass__(**more)
        cls.SPACES = spaces_of(cls.repos_of)

    def setUp(self):
        super().setUp()
        self.repos = {}
        for stem, rels in self.repos_of.items():
            for rel in rels:
                path = os.path.join(self.root, rel)
                os.makedirs(os.path.join(path, "tests"), exist_ok=True)
                subprocess.run(["git", "init", "-q", "-b", "main", path], check=True)
                for name, text in (("README.md", "# A store\n"), ("app.py", "def f():\n    return 1\n"),
                                   ("tests/test_app.py", "def test_f():\n    assert True\n")):
                    with open(os.path.join(path, name), "w") as h:
                        h.write(text)
                git(path, "add", "README.md", "app.py", "tests/test_app.py")
                git(path, "commit", "-q", "-m", "the start")
                self.repos[rel] = path
        import housekeep
        self.hk = housekeep

    def hook(self):
        """The commit-msg hook, as `factory apply` fills it, made core.hooksPath of each repository."""
        import fleetkit
        config = self.config()
        with open(os.path.join(KIT, "hooks", "merge_trigger", "commit-msg.sh.in")) as h:
            text = fleetkit.commit_msg_text(config, h.read(), fleetkit.crew_repositories(config))
        folder = os.path.join(self.root, "githooks")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "commit-msg"), "w") as h:
            h.write(text)
        os.chmod(os.path.join(folder, "commit-msg"), 0o755)
        for path in self.repos.values():
            git(path, "config", "core.hooksPath", folder)

    def start(self, now=NOW, stem="builders"):
        return self.hk.start(self.config(), stem, now)

    def done(self, now=NOW + MIN, stem="builders", **found):
        return self.hk.done(self.config(), stem, now, **found)

    def status(self, rel="builders"):
        return git(self.repos[rel], "status", "--porcelain").stdout

    def head(self, rel="builders"):
        return git(self.repos[rel], "rev-parse", "HEAD").stdout.strip()


class TheWeek(Housekeeping):
    def test_a_second_housekeeping_inside_the_week_starts_no_housekeeper(self):
        repo, _ = self.start()
        self.assertEqual(repo, self.repos["builders"])
        self.done(fixed=["README.md: a heading's case"])
        for when in (NOW + DAY, NOW + 6 * DAY):
            again, why = self.start(when)
            self.assertIsNone(again)
            self.assertIn("housekeeping.every_days", why)
        self.assertIsNone(self.hk.open_run(self.config(), "builders"))
        later, _ = self.start(NOW + 7 * DAY + MIN)
        self.assertEqual(later, self.repos["builders"])

    def test_the_kit_keeps_when_it_last_ran_and_what_it_returned(self):
        self.start()
        self.done(fixed=["README.md: a heading's case"], behaviour=["app.py:2 returns 1 where the spec says 2"])
        last = self.hk.last_runs(self.config())[self.repos["builders"]]
        self.assertEqual(last["started"], NOW)
        self.assertEqual(last["returned"]["fixed"], ["README.md: a heading's case"])
        self.assertEqual(last["outcome"], "returned")

    def test_a_room_with_an_order_open_starts_none(self):
        r = self.add_order("--covers", "t2-r1", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        repo, why = self.start()
        self.assertIsNone(repo)
        self.assertIn("open", why)

    def test_none_starts_while_the_kit_starts_the_whole_factory_again(self):
        """v2.0.0 (part 6, K1): its housekeeper would be refused, its run stay open and the week count as tidied."""
        import restarts
        restarts.begin(self.config(), "settle", ["builders"])
        repo, why = self.start()
        self.assertIsNone(repo)
        self.assertIn("starting the whole factory again", why)
        self.assertEqual(self.hk.last_runs(self.config()), {})
        os.remove(restarts.restart_path(self.config()))
        self.assertEqual(self.start()[0], self.repos["builders"])

    def test_no_place_free_opens_no_run_and_uses_up_no_week(self):
        """v2.0.0 (part 4, K3), the seventeenth review: its housekeeper was refused, its 20 minutes went by, and the week counted as tidied."""
        import places
        import seats
        config = self.config()
        config.places["most"] = 24
        self.config = lambda: config
        self.assertTrue(places.enabled(config))
        busy = {"stem": "builders", "agent": "a1", "id": "i1", "parent": None, "order": None, "since": NOW}
        with mock.patch.object(seats.count, "read", return_value={"running": [busy] * self.config().baseline("builders"), "waiting": [], "ended": []}):
            repo, why = self.start()
        self.assertIsNone(repo)
        self.assertIn("no place is free", why)
        self.assertEqual(self.hk.last_runs(self.config()), {})
        with seats.count.locked(config):
            state = seats.count.read(config)
            self.assertEqual([(c["stem"], c["tidy"]) for c in state["waiting"]], [("builders", True)], "it stands in line for its own place")
            sent = []
            seats.count.write(config, dict(state, running=[]), [], NOW)
        with mock.patch.object(seats, "in_front", lambda *a: state["waiting"]):
            seats.tells(config, NOW, lambda s, t: sent.append((s, t)) or ("submitted", ""), lambda s: None)
        self.assertEqual([(s, "factory housekeep start" in t) for s, t in sent], [("builders", True)])
        self.assertEqual(self.start()[0], self.repos["builders"])

    def test_a_tree_not_clean_starts_none(self):
        with open(os.path.join(self.repos["builders"], "scratch.txt"), "w") as h:
            h.write("x\n")
        repo, why = self.start()
        self.assertIsNone(repo)
        self.assertIn("clean", why)

    def test_a_gap_the_housekeeper_files_starts_no_housekeeper(self):
        self.start()
        self.done(behaviour=["app.py:2 returns 1 where the spec says 2"])
        self.assertIsNone(self.start(NOW + 2 * MIN)[0])


class OneAHousekeeping(Housekeeping):
    repos_of = {"builders": ("builders/alpha", "builders/beta")}

    def test_the_first_does_not_run_in_every_repository_in_one_pass(self):
        first, _ = self.start()
        self.assertEqual(first, self.repos["builders/alpha"])
        self.done()
        second, _ = self.start(NOW + 2 * MIN)
        self.assertEqual(second, self.repos["builders/beta"], "the one not tidied yet, the next housekeeping")
        self.done(now=NOW + 3 * MIN)
        self.assertIsNone(self.start(NOW + 4 * MIN)[0])


class Findings(Housekeeping):
    def test_a_behaviour_finding_becomes_a_gap_and_changes_no_file(self):
        head = self.head()
        self.start()
        self.done(behaviour=["app.py:2 returns 1 where the spec says 2"])
        import unplanned
        rows = [r for r in unplanned.gap_rows(self.board.load(self.vault)) if "app.py:2" in r["missing"]]
        self.assertEqual([(r["who"], r["level"]) for r in rows], [("planner", "order")])
        self.assertIn("housekeeping", rows[0]["missing"])
        self.assertEqual((self.head(), self.status()), (head, ""))

    def test_a_security_finding_outside_its_limits_is_with_the_owner_and_changes_no_file(self):
        with open(os.path.join(self.repos["builders"], ".env.local"), "w") as h:
            h.write("KEY=invented\n")
        git(self.repos["builders"], "add", ".env.local")
        git(self.repos["builders"], "commit", "-q", "-m", "a secret in the tree")
        head = self.head()
        self.start()
        self.done(security=[".env.local: a secret in the tree"])
        import floor
        import unplanned
        rows = [r for r in unplanned.gap_rows(self.board.load(self.vault)) if ".env.local" in r["missing"]]
        self.assertEqual([r["who"] for r in rows], ["owner"])
        self.assertIn("security", rows[0]["missing"])
        self.assertTrue(any(g == rows[0]["gap"] for g, _ in floor.escalated_gaps(self.config(), NOW + 2 * MIN)))
        self.assertEqual((self.head(), self.status()), (head, ""))
        self.assertTrue(os.path.exists(os.path.join(self.repos["builders"], ".env.local")), "nothing deleted")
        g = self.board.load(self.vault).gaps[rows[0]["gap"]]          # the second review of #47: its own reason
        self.assertIn("security finding", g.get("escalated_why") or "")

    def test_done_with_no_run_open_is_refused(self):
        with self.assertRaises(self.hk.Refused):
            self.done()


class PastItsTime(Housekeeping):
    def test_a_housekeeper_past_its_time_leaves_the_tree_as_it_found_it(self):
        head = self.head()
        self.start()
        with open(os.path.join(self.repos["builders"], "README.md"), "a") as h:
            h.write("A line half written")
        with open(os.path.join(self.repos["builders"], "NOTES.md"), "w") as h:
            h.write("new\n")
        self.assertIsNone(self.hk.overdue(self.config(), NOW + 19 * MIN) or None)
        self.assertNotEqual(self.status(), "", "within its time, nothing is put back")
        stopped = self.hk.overdue(self.config(), NOW + 21 * MIN)
        self.assertEqual([repo for repo, _ in stopped], [self.repos["builders"]])
        self.assertEqual((self.head(), self.status()), (head, ""))
        with open(os.path.join(self.repos["builders"], "README.md")) as h:
            self.assertEqual(h.read(), "# A store\n")
        stash = git(self.repos["builders"], "stash", "list").stdout
        self.assertIn("housekeeping", stash, "put back, nothing lost")
        self.assertEqual(self.hk.last_runs(self.config())[self.repos["builders"]]["outcome"], "stopped")
        self.assertIsNone(self.hk.open_run(self.config(), "builders"))

    def test_done_past_its_time_puts_it_back_too(self):
        self.start()
        with open(os.path.join(self.repos["builders"], "README.md"), "a") as h:
            h.write("late\n")
        self.done(now=NOW + 25 * MIN, fixed=["README.md"])
        self.assertEqual(self.status(), "")
        self.assertEqual(self.hk.last_runs(self.config())[self.repos["builders"]]["outcome"], "stopped")


class TheCommit(Housekeeping):
    def setUp(self):
        super().setUp()
        self.hook()

    def change(self, rel, text="tidied\n"):
        path = os.path.join(self.repos["builders"], rel)
        with open(path, "a") as h:
            h.write(text)
        git(self.repos["builders"], "add", rel)

    def commit(self, message):
        return git(self.repos["builders"], "commit", "-q", "-m", message, check=False)

    def start(self, now=None, stem="builders"):
        return super().start(time.time() if now is None else now, stem)     # the hook reads the real clock

    def test_a_housekeeping_commit_touching_a_test_is_refused(self):
        self.start()
        self.change("README.md")
        self.change("tests/test_app.py", "# a comment\n")
        head = self.head()
        r = self.commit("housekeeping: tidy")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("tests/test_app.py", r.stderr)
        self.assertEqual(self.head(), head)

    def test_one_inside_its_limits_commits(self):
        self.start()
        self.change("README.md")
        r = self.commit("housekeeping: a heading's case")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_file_that_sets_behaviour_by_its_path_is_refused(self):
        self.start()
        with open(os.path.join(self.repos["builders"], "requirements.txt"), "w") as h:
            h.write("a-package==1\n")
        git(self.repos["builders"], "add", "requirements.txt")
        r = self.commit("housekeeping: pin")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("requirements.txt", r.stderr)

    def test_a_commit_during_a_run_says_it_is_housekeeping(self):
        self.start()
        self.change("README.md")
        r = self.commit("a heading's case")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("housekeeping", r.stderr)

    def test_a_commit_past_the_run_s_time_is_refused(self):
        self.start(time.time() - 21 * MIN)                  # started 21 minutes ago: past housekeeping.minutes
        self.change("README.md")
        r = self.commit("housekeeping: late")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("housekeeping.minutes", r.stderr)

    def test_no_run_open_a_work_commit_goes_as_before(self):
        self.change("tests/test_app.py", "# the room's own test\n")
        r = self.commit("p1-t2-builders: the test")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_message_that_names_an_order_by_its_number_alone_is_refused(self):
        # v2.0.0 (K3): a repository's own history reads without the board
        for said in ("wo27: the test", "the test\n\nfor WO27, first half", "wo-%d: the test" % 27, "p1-t2-wo27: the test", "(wo27)"):
            with self.subTest(said=said):
                self.change("README.md")
                r = self.commit(said)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("name the order in full, like p3-t212-wo27-keep-old-store", r.stderr)

    def test_one_that_names_it_in_full_or_names_none_commits(self):
        for said in ("p1-t2-wo27-keep-old-store: the test", "the test\n\np1-t2-wo27-keep-old-store, after wo3-mail.",
                     "a heading's case", "two words, a two27 and swo27"):
            with self.subTest(said=said):
                self.change("README.md")
                r = self.commit(said)
                self.assertEqual(r.returncode, 0, r.stderr)


import test_v19_4_merges as M  # noqa: E402


class TheLoop(M.Merges):
    """Through the watcher's own turn(): a run past its time is put back on the loop's pass; a housekeeping commit is a
    merge like any other."""

    def write(self, stem, name, text):
        with open(os.path.join(self.repos[stem], name), "w") as h:
            h.write(text)

    def test_the_loop_puts_back_a_run_past_its_time(self):
        import housekeep
        self.write("readers", "README.md", "# a\n")
        git(self.repos["readers"], "add", "README.md")
        git(self.repos["readers"], "commit", "-q", "-m", "the start")
        repo, _ = housekeep.start(self.config(), "readers", NOW - 30 * MIN)
        self.assertEqual(repo, self.repos["readers"])
        self.write("readers", "README.md", "# a, tidied\n")
        self.turn(NOW)
        self.assertEqual(git(self.repos["readers"], "status", "--porcelain").stdout, "")
        self.assertEqual(housekeep.last_runs(self.config())[repo]["outcome"], "stopped")
        self.assertIn("housekeeping", git(self.repos["readers"], "stash", "list").stdout)

    def test_a_housekeeping_commit_makes_a_merge_order(self):
        sha, _ = self.commit("builders", "housekeeping: a heading's case")
        self.turn(NOW)
        self.assertEqual([(o["repo"], o["commit"]) for o in self.merge_orders()], [(self.repos["builders"], sha)])



class Housekept(M.Merges):
    """The commit hook installed, and a first commit in each room's repository."""

    def setUp(self):
        super().setUp()
        import fleetkit
        import housekeep
        self.hk = housekeep
        with open(os.path.join(KIT, "hooks", "merge_trigger", "commit-msg.sh.in")) as h:
            text = fleetkit.commit_msg_text(self.config(), h.read(), fleetkit.crew_repositories(self.config()))
        with open(os.path.join(self.hooks, "commit-msg"), "w") as h:
            h.write(text)
        os.chmod(os.path.join(self.hooks, "commit-msg"), 0o755)
        for stem in ("builders", "readers"):
            with open(os.path.join(self.repos[stem], "README.md"), "w") as h:
                h.write("# a\n")
            git(self.repos[stem], "add", "README.md")
            git(self.repos[stem], "commit", "-q", "-m", "the start")

    def tidy(self, stem, text, message="housekeeping: README heading"):
        with open(os.path.join(self.repos[stem], "README.md"), "w") as h:
            h.write(text)
        git(self.repos[stem], "add", "README.md")
        return git(self.repos[stem], "commit", "-q", "-m", message, check=False)


class Review46(Housekept):
    """The review of #46, through the watcher's own turn(): housekeeping waits while an order waits for its verdict
    (finding 1); a housekeeping commit after the loop stopped the run is refused, and the room's own is not (finding
    5); a put-back that did not stash is not reported as stashed (finding 9)."""

    def test_an_order_waiting_for_its_verdict_starts_no_housekeeper(self):
        rec = self.board.load(self.vault)
        for oid, o in rec.orders.items():                   # builders' other orders leave its list
            if o.get("agent") == "builders" and oid != self.wo:
                self.board._order_change(self.vault, oid, "kit", NOW - 60, "withdrawn (test)",
                                         lambda rec, o: o.__setitem__("status", "withdrawn"))
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.assertEqual(self.status(self.wo), "reported")
        repo, why = self.hk.start(self.config(), "builders", NOW + 2 * MIN)
        self.assertIsNone(repo, why)
        self.assertIn(self.wo, why)

    def test_a_housekeeping_commit_after_the_loop_stopped_the_run_is_refused(self):
        now = time.time()
        repo, why = self.hk.start(self.config(), "readers", now - 30 * MIN)      # its deadline ten minutes gone
        self.assertEqual(repo, self.repos["readers"], why)
        self.turn(now)                                                          # the loop stops the run
        self.assertEqual(self.hk.last_runs(self.config())[repo]["outcome"], "stopped")
        late = self.tidy("readers", "# A, after the stash\n")
        self.assertNotEqual(late.returncode, 0, "a housekeeping commit past the run's time")
        self.assertIn("housekeeping.minutes", late.stderr)
        own = self.tidy("readers", "# the room's own change\n", message="readers: the room's own commit")
        self.assertEqual(own.returncode, 0, own.stderr)
        again, why = self.hk.start(self.config(), "readers", now + 8 * DAY)     # the next run starts afresh
        self.assertEqual(again, repo, why)
        self.assertEqual(self.tidy("readers", "# B\n").returncode, 0)

    def test_a_put_back_that_did_not_stash_says_so(self):
        repo, why = self.hk.start(self.config(), "readers", NOW - 30 * MIN)
        self.assertEqual(repo, self.repos["readers"], why)
        with open(os.path.join(repo, "README.md"), "w") as h:
            h.write("# a, tidied\n")
        open(os.path.join(repo, ".git", "index.lock"), "w").close()            # git cannot stash
        self.turn(NOW)
        import floor
        said = [f["what"] for f in floor.findings(self.config()) if f.get("letter") == "housekeeping " + repo]
        self.assertEqual(len(said), 1, said)
        self.assertNotIn("stashed (", said[0])
        self.assertIn("not put back", said[0])
        self.assertIn("README.md", git(repo, "status", "--porcelain").stdout)

class Review46b(Housekept):
    """The second review of #46 (3): an order that comes onto a room's list while its housekeeping run is open is not
    told until the run ends; and a run stopped while the room has an order picked leaves the tree as it is."""

    def setUp(self):
        super().setUp()
        rec = self.board.load(self.vault)
        for oid, o in rec.orders.items():
            if o.get("agent") == "builders" and oid != self.wo:
                self.board._order_change(self.vault, oid, "kit", NOW - 60, "withdrawn (test)",
                                         lambda rec, o: o.__setitem__("status", "withdrawn"))

        def stick(rec, o):
            o["status"] = "stuck"
            o["stuck"] = "test"
        self.board._order_change(self.vault, self.wo, "kit", NOW - 60, "stuck (test)", stick)

    def told(self):
        return [t for t in self.typed_to("builders") if t.startswith(self.wo)]

    def test_an_order_freed_during_a_run_is_told_once_the_run_ends(self):
        self.turn(NOW)
        repo, why = self.hk.start(self.config(), "builders", NOW + MIN)
        self.assertEqual(repo, self.repos["builders"], why)
        self.board.free(self.vault, self.wo, "owner", NOW + 2 * MIN)
        self.lane("builders", "idle", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + 14 * MIN)
        self.assertEqual(self.told(), [], "told while its housekeeping run is open")
        self.hk.done(self.config(), "builders", NOW + 15 * MIN)
        self.turn(NOW + 16 * MIN)
        self.assertEqual(len(self.told()), 1, self.typed_to("builders"))

    def test_a_run_stopped_with_an_order_picked_leaves_the_tree(self):
        self.turn(NOW)
        repo, why = self.hk.start(self.config(), "builders", NOW + MIN)
        self.assertEqual(repo, self.repos["builders"], why)
        self.board.free(self.vault, self.wo, "owner", NOW + 2 * MIN)
        self.assertEqual(self.b("pick", self.wo).returncode, 0)
        with open(os.path.join(repo, "README.md"), "w") as h:
            h.write("# the order's work\n")
        self.turn(NOW + 30 * MIN)
        self.assertEqual(self.hk.last_runs(self.config())[repo]["outcome"], "stopped")
        self.assertEqual(git(repo, "stash", "list").stdout.strip(), "")
        self.assertIn("README.md", git(repo, "status", "--porcelain").stdout)
        import floor
        said = [f["what"] for f in floor.findings(self.config()) if f.get("letter") == "housekeeping " + repo]
        self.assertIn(self.wo, said[-1])


class Paths(unittest.TestCase):
    def test_the_commit_hook_and_the_fence_refuse_the_same_paths(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import housekeeping_runs
        with open(os.path.join(KIT, "hooks", "merge_trigger", "commit-msg.sh.in")) as h:
            body = h.read().split('case "$path" in', 1)[1].split("esac", 1)[0]
        shell = set()
        for line in body.splitlines():
            line = line.strip()
            if not line or line.startswith('\\"'):
                continue
            shell.update(line.split(")", 1)[0].split("|"))
        self.assertEqual(shell, set(housekeeping_runs.NEVER_PATHS))
        for rel in ("tests/test_app.py", "src/tests/x.py", "test_app.py", "a/b_test.go", "web/app.spec.js",
                    "requirements.txt", "web/package.json", "Cargo.lock", ".github/workflows/ci.yml", "conftest.py"):
            self.assertTrue(housekeeping_runs.never_changed(rel), rel)
        for rel in ("README.md", "src/app.py", "docs/testing.md", "attest.py", "src/contest/x.py"):
            self.assertFalse(housekeeping_runs.never_changed(rel), rel)

    def test_the_review_of_46_s_paths_are_never_changed(self):
        # the review of #46 (finding 9): tests, test data and what configures a build, a test run or the CI, by path
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import housekeeping_runs
        for rel in ("tests.py", "pkg/tests.py", "test.py", "pkg/test.py", "testdata/a.json", "pkg/testdata/a.json",
                    "pytest.ini", "pkg/pytest.ini", "tox.ini", "tsconfig.json", "web/tsconfig.json", "jest.config.js",
                    "web/jest.config.ts", "Jenkinsfile", ".circleci/config.yml", ".pre-commit-config.yaml"):
            with self.subTest(rel=rel):
                self.assertTrue(housekeeping_runs.never_changed(rel), rel)
        for rel in ("contests.py", "latest.py", "docs/testdata.md"):
            with self.subTest(rel=rel):
                self.assertFalse(housekeeping_runs.never_changed(rel), rel)


class Models(unittest.TestCase):
    def test_subagent_models_accepts_the_two_names_for_a_room(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        self.assertIn("housekeeper", factory_config.subagents_of("room"))
        self.assertIn("log-reader", factory_config.subagents_of("room"))
        w = W.Watch("setUp")
        w.setUp()
        self.addCleanup(w.doCleanups)
        with open(w.toml, encoding="utf-8") as h:
            text = h.read()
        with open(w.toml, "w", encoding="utf-8") as h:
            h.write(text.replace('[agents.builders]\ntype = "room"\ndir = "builders"\n',
                                 '[agents.builders]\ntype = "room"\ndir = "builders"\n'
                                 'subagent_models = { housekeeper = "haiku", log-reader = "sonnet" }\n'))
        self.assertEqual(w.config().agents["builders"]["subagent_models"],
                         {"housekeeper": "haiku", "log-reader": "sonnet"})

    def test_the_defaults(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        self.assertEqual(factory_config.DEFAULTS["housekeeping"], {"every_days": 7, "minutes": 20})
        self.assertEqual(factory_config.DEFAULTS["room"], {"log_lines": 200})


if __name__ == "__main__":
    unittest.main()
