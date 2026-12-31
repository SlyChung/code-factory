#!/usr/bin/env python3
"""v2.0.0 (part 3, K3): what was merged goes to each space's remote, tried again when it fails, and Health says what does not go.

The helper and what else is root's is installed under the test's own folder by a stand-in for sudo, which runs what it is given as this
user; the helper there is the kit's own with its check of who runs it given.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, Space, git  # noqa: E402

HOUR = 3600
KEY = "-".join(["invented"] * 4)
SUDO = """#!%s
import os, re, runpy, subprocess, sys
args = [a for a in sys.argv[1:] if a != "-n"]
open(os.path.join(os.path.dirname(os.path.dirname(sys.argv[0])), "sudo.log"), "a").write(__import__("json").dumps(args) + chr(10))
if os.path.basename(args[0]).startswith("fleet-push"):
    text = open(args[0]).read().replace("geteuid=os.geteuid, agent=an_agent, owner=0", "geteuid=lambda: 0, agent=lambda: False, owner=os.getuid()")
    sys.argv = args
    os.environ["SUDO_USER"] = __import__("pwd").getpwuid(os.getuid()).pw_name
    exec(compile(text, args[0], "exec"), {"__name__": "__main__"})
elif args[0] == "install":
    at = [i for i, a in enumerate(args) if a in ("-o", "-g")]
    sys.exit(subprocess.run([a for i, a in enumerate(args) if i not in at and i - 1 not in at]).returncode)
elif args[0] == "visudo":
    sys.exit(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(sys.argv[0])), "sudoers.d", "refuse")))
else:
    sys.exit(subprocess.run(args).returncode)
""" % sys.executable


class Pushing(Space):
    def setUp(self):
        super().setUp()
        import floor
        import pushing
        self.pushing, self.floor = pushing, floor
        patch = mock.patch.object(pushing, "ROOT", (os.getuid(), os.getgid()), create=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.root = os.path.realpath(self.root)
        sbin, self.lib = os.path.join(self.root, "sbin"), os.path.join(self.root, "lib")
        self.sudoers = os.path.join(self.root, "sudoers.d")
        for d in (sbin, self.sudoers):
            os.makedirs(d)
        os.chmod(sbin, 0o755)
        with open(os.path.join(sbin, "sudo"), "w") as h:
            h.write(SUDO)
        os.chmod(os.path.join(sbin, "sudo"), 0o755)
        patch = mock.patch.dict(os.environ, PATH=sbin + os.pathsep + os.environ["PATH"])
        patch.start()
        self.addCleanup(patch.stop)
        self.write_config('\n[ops]\ndispatch_dir = "%s"\npush_bin = "%s"\nsudoers_dir = "%s"\n' % (
            self.lib, os.path.join(sbin, "fleet-push-toyworks"), self.sudoers))
        self.remote = os.path.join(self.root, "remotes", "store.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)

    def to(self, remote=None, **more):
        self.space("store", "builders", **dict(self.more, remote=remote or self.remote, **more))

    def parts(self, remote):
        """A second space, with something in it."""
        at = os.path.join(self.root, "builders", "parts")
        if not os.path.isdir(at):
            os.makedirs(at)
            git(at, "init", "-q", "-b", "main")
            self.write(at, {"parts.txt": "x\n"})
            self.commit(at)
        self.space("parts", "builders", remote=remote)

    def setup(self, *a):
        return self.pushing.setup(self.config(), *a)

    def merged(self, files, now=NOW):
        oid = self.picked("thing-%d" % len(self.board.load(self.vault).orders))
        self.confirmed(oid, files, now)
        self.assertEqual(self.merge(now), [(oid, "merged")])

    def there(self, ref="main"):
        got = subprocess.run(["git", "-C", self.remote, "rev-parse", "-q", "--verify", ref], capture_output=True, text=True)
        return got.stdout.strip() or None

    def planted(self, name="conf.py"):
        self.write(self.repo, {name: "x = 1\nTOKEN = '%s'\n" % ("ghp_" + "a1B2" * 9)})
        self.commit(self.repo)

    def letters(self):
        box = os.path.join(self.config().correspondence, "keeper")
        return [n for n in os.listdir(box) if n.endswith(".md")] if os.path.isdir(box) else []

    def asked(self):
        """What sudo was asked to run."""
        with open(os.path.join(self.root, "sudo.log")) as h:
            return [json.loads(line) for line in h]

    def health(self, now=NOW):
        self.pushing.pushing_pass(self.config(), now, start=lambda c: None)
        self.floor.clear_findings(self.config(), now)
        return [(self.floor.finding_kind(f), f["what"]) for f in self.floor.findings(self.config()) if str(f["letter"]).startswith("push")]


class ThePush(Pushing):
    def test_what_is_merged_is_pushed_and_not_twice(self):
        self.to()
        self.assertIn("the owner runs `factory push setup`", self.health()[0][1])
        self.setup()
        self.assertEqual(self.health(), [])
        self.merged({"notes.txt": "two\n"})
        begun = []
        self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=begun.append), [("push", "begun")])
        self.assertEqual(self.pushing.work(self.config(), NOW), [("store", "pushed %s" % self.main()[:12])])
        self.assertEqual(self.there(), self.main())
        self.assertEqual((self.pushing.work(self.config(), NOW), self.pushing.pushing_pass(self.config(), NOW, start=begun.append)), ([], []))
        self.assertEqual(len(begun), 1)

    def test_a_version_s_tag_made_later_goes_too(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        git(self.repo, "tag", "-a", "-m", "v", "v0.1.0")
        git(self.repo, "tag", "parts-2.0")
        self.assertEqual(self.pushing.work(self.config(), NOW + 1)[0][1], "pushed %s with v0.1.0" % self.main()[:12])
        self.assertEqual((bool(self.there("v0.1.0")), self.there("parts-2.0")), (True, None))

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

    def test_a_remote_that_has_moved_on(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        other = os.path.join(self.root, "other")
        subprocess.run(["git", "clone", "-q", self.remote, other], check=True)
        git(other, "commit", "-q", "--allow-empty", "-m", "theirs")
        git(other, "push", "-q", "origin", "main")
        theirs = self.there()
        self.merged({"notes.txt": "two\n"})
        self.assertIn("rejected", self.pushing.work(self.config(), NOW + 1)[0][1])
        self.assertEqual(self.there(), theirs)

    def test_one_space_s_trouble_keeps_no_other_from_its_push(self):
        parts = os.path.join(self.root, "remotes", "parts.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", parts], check=True)
        self.to()
        self.parts(parts)
        self.setup()
        import merging
        scan = merging.scan

        def broken(config, space, *a, **kw):
            if space == "parts":
                raise OSError("no room")
            return scan(config, space, *a, **kw)
        with mock.patch.object(merging, "scan", broken):
            got = dict(self.pushing.work(self.config(), NOW))
        self.assertEqual((got["parts"], got["store"][:6]), ("not pushed: OSError: no room", "pushed"))
        self.assertIn("no room", self.health()[0][1])
        self.pushing.work(self.config(), NOW + HOUR)
        self.parts(parts + "-2")
        self.merged({"notes.txt": "two\n"}, NOW + HOUR)
        self.assertEqual([n for n, _ in self.pushing.work(self.config(), NOW + 2 * HOUR)], ["store"], "it is set up as it was")
        self.assertIn("nothing of parts is pushed", self.health(NOW + 2 * HOUR)[0][1])

    def test_a_version_the_remote_has_on_something_else_is_said(self):
        git(self.remote, "fetch", "-q", self.repo, "main:main")
        git(self.remote, "tag", "-a", "-m", "theirs", "v0.1.0", "main")
        self.merged({"notes.txt": "two\n"})
        git(self.repo, "tag", "v0.1.0")
        self.to()
        self.setup()
        self.assertIn("its remote has v0.1.0 on something else", self.pushing.work(self.config(), NOW)[0][1])
        self.assertEqual(self.there(), self.main(), "the branch is pushed")
        self.assertIn("v0.1.0", self.health()[0][1])
        for hours in range(1, 26):
            self.assertEqual(len(self.pushing.work(self.config(), NOW + hours * HOUR)), 1)
        self.assertEqual(self.pushing.work(self.config(), NOW + 25 * HOUR + 1800), [], "an hour apart by then")
        self.assertRegex(self.health(NOW + 25 * HOUR)[0][1], "since 25 hours: .*v0.1.0")
        self.assertEqual(self.health(NOW + 25 * HOUR)[0][0], "push red")
        git(self.remote, "tag", "-d", "v0.1.0")
        self.assertIn("with v0.1.0", self.pushing.work(self.config(), NOW + 27 * HOUR)[0][1])
        self.assertEqual(self.health(), [])

    def test_a_branch_that_cannot_be_read_is_said(self):
        self.to()
        self.setup()
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")):
            self.pushing.work(self.config(), NOW)
        git(self.repo, "branch", "-m", "main", "master")
        self.assertIn("no way there", self.health(NOW + HOUR)[0][1], "what failed is not forgotten")
        self.assertIn("its branch main cannot be read", self.pushing.work(self.config(), NOW + 2 * HOUR)[0][1])
        self.assertEqual([k for k, w in self.health(NOW + 25 * HOUR) if "since 25 hours" in w], ["push red"])
        git(self.repo, "branch", "-m", "master", "main")
        self.assertIn("pushed", self.pushing.work(self.config(), NOW + 26 * HOUR)[0][1])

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
        self.assertEqual([x[0] for x in self.pushing.due(self.config(), NOW + 9 * HOUR)], ["store", "parts"])
        state = self.pushing.read_state(self.config())
        del state["spaces"]["parts"]["why"]
        self.assertEqual([x[0] for x in self.pushing.due(self.config(), NOW + 9 * HOUR, state)], ["parts", "store"], "what failed goes last")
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

    def test_an_order_begun_in_the_space_s_own_folder_is_waited_for(self):
        self.space("store", "builders", **dict(self.more, own_copies=False))
        oid = self.picked()
        self.assertIsNone(self.o(oid).get("copy"))
        self.write(self.repo, {"half.txt": "x\n"})
        self.commit(self.repo)
        self.to()
        self.setup()
        self.assertEqual(self.pushing.work(self.config(), NOW), [])
        self.assertIn("store is not pushed until %s is over" % oid, self.health()[0][1])
        rec = self.board.load(self.vault)
        with mock.patch.object(self.board, "load", return_value=rec):
            import places
            with mock.patch.object(places, "repo_of", return_value=None):
                self.assertEqual(self.pushing.work(self.config(), NOW), [], "it names no space: it may be this one")
            for status, after in (("held", None), ("stuck", None), ("withdrawn", "confirmed")):
                rec.orders[oid].update(status=status, **({"replaced_by": "x"} if after else {}))
                rec.orders["x"] = {"id": "x", "status": after, "copy": {"space": "store"}}
                self.assertEqual(self.pushing.work(self.config(), NOW), [], status)
            rec.orders["x"]["status"] = "done"
            self.assertRegex(self.pushing.work(self.config(), NOW)[0][1], "^pushed")

    def shown(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.pushing.show(self.config(), NOW)
        return out.getvalue()

    def test_what_is_shown_is_of_the_remote_named_now(self):
        self.to()
        self.setup()
        self.pushing.work(self.config(), NOW)
        self.assertIn("pushed at %s\n" % self.main()[:12], self.shown())
        self.merged({"notes.txt": "two\n"})
        self.assertIn("; more waits for the next push", self.shown())
        self.to(self.remote + "-2")
        self.assertIn("store.git-2, nothing pushed yet; more waits", self.shown())

    def test_a_halt_is_no_time_a_push_failed(self):
        self.to(os.path.join(self.root, "remotes", "gone.git"))
        self.setup()
        self.pushing.work(self.config(), NOW)
        import halt
        with mock.patch.object(halt, "elapsed", lambda config, a, b: 60):
            self.assertEqual([k for k, _ in self.health(NOW + 48 * HOUR)], ["push"])

    def test_a_shut_gate_does_not_stop_it(self):
        import fleetwatch as F
        lib = type("L", (), {"config": staticmethod(self.config)})
        stands = dict(lib=lambda: lib, gate_is_shut=lambda *a: True, take_config=lambda now: self.config())
        stands.update({n: lambda *a, **k: [] for n in ("monitor_pass", "repair_pass", "desk_pass", "tracker_pass")})
        stands.update({n: lambda *a, **k: None for n in ("shut_letter", "offers_back", "status_written", "beat", "mark_loop_started", "keep_line")})

        class Over(Exception):
            pass
        for args in (["--once"], []):
            out = io.StringIO()
            with contextlib.ExitStack() as also, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                for name, stand in stands.items():
                    also.enter_context(mock.patch.object(F, name, stand))
                also.enter_context(mock.patch.object(F.time, "sleep", side_effect=Over))
                also.enter_context(mock.patch.object(self.pushing, "pushing_pass", return_value=[("push", "begun")]))
                with contextlib.suppress(Over):
                    F.main(args)
            self.assertRegex(out.getvalue(), r"pushing +push +begun", args)

    def test_health_under_a_shut_gate_follows_the_pushes(self):
        import fleetwatch as F
        import halt
        self.to()
        self.setup()
        with mock.patch.object(self.pushing, "through_helper", return_value=(None, "no way there")):
            self.pushing.work(self.config(), NOW)
        self.floor.find(self.config(), "another", "not a push's", NOW, cause={"kind": "push once", "until": NOW - 1})
        with mock.patch.object(self.pushing, "start_work"), mock.patch.object(F, "gate_is_shut", lambda *a: True):
            list(F.pushes(self.config(), NOW + 1))
            self.assertIn("push space store", [f["letter"] for f in self.floor.findings(self.config())])
            self.pushing.work(self.config(), NOW + HOUR)
            list(F.pushes(self.config(), NOW + HOUR))
            self.assertEqual([f["letter"] for f in self.floor.findings(self.config())], ["another"])
            with mock.patch.object(self.pushing, "pushing_pass", side_effect=OSError("full")):
                list(F.pushes(self.config(), NOW + HOUR))
            for halted, there in ((None, True), ({"since": NOW}, False)):
                with mock.patch.object(halt, "read", return_value=halted):
                    F.status_written(self.config(), NOW + HOUR)
                self.assertEqual("pushing" in F.FAILING, there)

    def test_a_halt_stops_it(self):
        self.to()
        self.setup()
        import halt
        with mock.patch.object(halt, "door", return_value="halted"):
            self.assertEqual(self.pushing.work(self.config(), NOW), [])
            self.assertEqual(self.pushing.pushing_pass(self.config(), NOW, start=lambda c: self.fail("halted")), [])
        with mock.patch.object(halt, "door", side_effect=[None, "halted while it scanned"]):
            self.assertEqual(self.pushing.work(self.config(), NOW), [("store", "not pushed: the factory is halted")])
        self.assertEqual((self.there(), self.health()), (None, []))


if __name__ == "__main__":
    unittest.main()
