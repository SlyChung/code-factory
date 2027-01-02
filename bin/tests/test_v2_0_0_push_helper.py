"""v2.0.0 (part 3, K3): the root-owned push helper (bin/fleet-push). It takes one space's name; the branch, the remote and the key are root's.

Run here as an ordinary user: the module's checks of who runs it are given (geteuid, agent, owner), and the rest is real: git, a bare remote
in a folder, and one behind a small web server that asks for the key.
"""
import base64
import contextlib
import http.server
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = "-".join(["invented"] * 4)
G = ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false")


def git(repo, *args, ok=True):
    got = subprocess.run(["git", "-C", repo, *G, *args], capture_output=True, text=True)
    if ok and got.returncode:
        raise AssertionError("git %s: %s" % (" ".join(args), got.stderr))
    return got.stdout.strip()


class Web(http.server.BaseHTTPRequestHandler):
    """git's own http-backend, behind a key."""
    asked = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        path, _, query = self.path.partition("?")
        self.asked.append(self.headers.get("Authorization"))
        if self.headers.get("Authorization") != "Basic " + base64.b64encode(("x-access-token:" + KEY).encode()).decode():
            self.send_response(403)
            self.end_headers()
            return
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        env = dict(os.environ, GIT_PROJECT_ROOT=self.server.root, GIT_HTTP_EXPORT_ALL="1", REQUEST_METHOD=self.command, PATH_INFO=path, QUERY_STRING=query,
                   CONTENT_TYPE=self.headers.get("Content-Type") or "", CONTENT_LENGTH=str(len(body)), REMOTE_USER="t",
                   GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.receivepack", GIT_CONFIG_VALUE_0="true")
        if self.headers.get("Content-Encoding"):
            env["HTTP_CONTENT_ENCODING"] = self.headers["Content-Encoding"]
        out = subprocess.run(["git", "http-backend"], input=body, env=env, capture_output=True).stdout
        head, _, rest = out.partition(b"\r\n\r\n")
        fields = [line.split(": ", 1) for line in head.decode().split("\r\n") if ": " in line]
        self.send_response(int(dict(fields).get("Status", "200").split()[0]))
        for k, v in fields:
            if k != "Status":
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(rest)

    do_POST = do_GET


class Helper(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        loader = importlib.machinery.SourceFileLoader("fleet_push", os.path.join(os.path.dirname(HERE), "fleet-push"))
        spec = importlib.util.spec_from_loader("fleet_push", loader)
        self.m = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode, was = True, sys.dont_write_bytecode
        self.addCleanup(setattr, sys, "dont_write_bytecode", was)
        loader.exec_module(self.m)
        self.m.PUSH_DIR = os.path.join(self.tmp, "root")
        os.makedirs(self.m.PUSH_DIR)
        self.space, self.remote = os.path.join(self.tmp, "room", "store"), os.path.join(self.tmp, "~remotes", "store.git")
        for path, bare in ((self.space, []), (self.remote, ["--bare"])):
            os.makedirs(path)
            subprocess.run(["git", "init", "-q", "-b", "main", *bare, path], check=True)
        self.commit("one")
        self.settings()

    def commit(self, what):
        git(self.space, "commit", "-q", "--allow-empty", "-m", what)
        return git(self.space, "rev-parse", "HEAD")

    def scanned(self):
        """As the kit does before it calls the helper."""
        for ref in git(self.space, "for-each-ref", "--format=%(refname)", "refs/push/").split():
            git(self.space, "update-ref", "-d", ref)
        git(self.space, "update-ref", "refs/push/scanned/branch", "HEAD")
        for tag in git(self.space, "tag", "--list", "v*").split():
            git(self.space, "update-ref", "refs/push/scanned/tags/" + tag, "refs/tags/" + tag)

    def settings(self, mode=0o644, **more):
        at = os.path.join(self.m.PUSH_DIR, "settings.json")
        with open(at, "w") as h:
            json.dump({"spaces": {"store": dict({"dir": self.space, "branch": "main", "remote": self.remote}, **more)}}, h)
        os.chmod(at, mode)

    def key(self, key=KEY, expires=None, mode=0o600, host=None):
        at = os.path.join(self.m.PUSH_DIR, "key.json")
        with open(at, "w") as h:
            json.dump({"key": key, "expires": expires, "host": host or getattr(self, "host", None)}, h)
        os.chmod(at, mode)

    def web(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
        server.root, Web.asked[:] = os.path.dirname(self.remote), []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.m.WEB = __import__("re").compile(r"http://127\.0\.0\.1:")
        pattern = self.m.re.match
        self.addCleanup(setattr, self.m.re, "match", pattern)
        self.m.re = type("re", (), {"match": staticmethod(lambda p, s: pattern(p.replace("https", "http"), s))})
        self.host = "127.0.0.1:%d" % server.server_port
        self.settings(remote="http://%s/store.git" % self.host)

    def run_it(self, *argv, environ=None, scanned=True, **kw):
        if scanned:
            self.scanned()
        kw = dict({"geteuid": lambda: 0, "agent": lambda: False, "owner": os.getuid(), "today": "2027-03-01"}, **kw)
        user = __import__("pwd").getpwuid(os.getuid()).pw_name
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.m.main(list(argv) or ["store"], {"SUDO_USER": user} if environ is None else environ, **kw)
        self.assertNotIn(KEY, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def refused(self, *argv, words="", **kw):
        code, out, err = self.run_it(*argv, **kw)
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn(words, err)
        self.assertEqual(git(self.remote, "for-each-ref"), "", "nothing was pushed")


class WhatItTakes(Helper):
    def test_a_space_s_name_and_nothing_else(self):
        for argv in (["store", "other-branch"], ["store", "https://example.invalid/x.git"], [self.space], ["../store"], ["--force"], ["-f", "store"],
                     ["store:evil"], [""], ["store\n"], ["Store"]):
            with self.subTest(argv=argv):
                self.refused(*argv, words="one space's name, and nothing else")
        self.refused("shelf", words="has no remote in the settings installed")

    def test_who_may(self):
        self.refused(geteuid=lambda: 1000, words="through sudo")
        self.refused(agent=lambda: True, words="no agent pushes")
        self.refused(environ={"SUDO_USER": "root", "CLAUDECODE": "1"}, words="no agent pushes")
        self.refused(environ={}, words="SUDO_USER")
        self.refused(environ={"SUDO_USER": "root"}, words="not from root's")
        self.m.PUSH_DIR = "@PUSH_DIR@"
        self.refused(words="never filled in")

    def test_it_sees_a_claude_among_its_callers(self):
        proc = os.path.join(self.tmp, "proc")
        for pid, comm, argv, parent in ((50, "sudo", b"sudo\0fleet-push", 40), (40, "bash", b"bash", 30), (30, "node", b"/usr/bin/claude\0-p", 1), (1, "init", b"init", 0)):
            os.makedirs(os.path.join(proc, str(pid)))
            with open(os.path.join(proc, str(pid), "cmdline"), "wb") as h:
                h.write(argv)
            with open(os.path.join(proc, str(pid), "stat"), "w") as h:
                h.write("%d (%s) S %d 1" % (pid, comm, parent))
            with open(os.path.join(proc, str(pid), "environ"), "wb") as h:
                h.write(b"HOME=/x\0")
        self.assertTrue(self.m.an_agent(50, proc))
        with open(os.path.join(proc, "30", "cmdline"), "wb") as h:
            h.write(b"/usr/bin/cron")
        self.assertFalse(self.m.an_agent(50, proc))
        with open(os.path.join(proc, "30", "environ"), "wb") as h:
            h.write(b"HOME=/x\0FACTORY_REPAIR_TESTS=/x/factory.toml\0")
        self.assertTrue(self.m.an_agent(50, proc), "a repair's tests are an agent's, whatever they start drops of their environment")
        os.remove(os.path.join(proc, "30", "environ"))
        self.assertFalse(self.m.an_agent(50, proc), "in a container root may not read another's: no push would ever go")
        with open(os.path.join(proc, "30", "cmdline"), "wb") as h:
            h.write(b"/usr/bin/python3\0-B\0/x/bin/restarts.py\0work\0repairs")
        self.assertTrue(self.m.an_agent(50, proc), "what a repair's test left behind comes back to the process that runs the tests")
        with open(os.path.join(proc, "30", "cmdline"), "wb") as h:
            h.write(b"/usr/bin/cron")
        with open(os.path.join(proc, "1", "cmdline"), "wb") as h:
            h.write(b"claude")
        self.assertTrue(self.m.an_agent(50, proc), "a container that runs nothing but a session")

    def test_a_space_s_own_code_is_an_agent_s(self):
        proc = os.path.join(self.tmp, "proc")
        for pid, comm, argv, parent in ((50, "python3", b"python3\0-m\0unittest", 40), (40, "python3", b"/usr/bin/python3\0-I\0/x/bin/spacecode.py\0pytest", 1)):
            os.makedirs(os.path.join(proc, str(pid)))
            with open(os.path.join(proc, str(pid), "cmdline"), "wb") as h:
                h.write(argv)
            with open(os.path.join(proc, str(pid), "stat"), "w") as h:
                h.write("%d (%s) S %d 1" % (pid, comm, parent))
            with open(os.path.join(proc, str(pid), "environ"), "wb"):
                pass
        self.assertTrue(self.m.an_agent(50, proc), "the kit runs what an agent wrote there")

    def test_callers_it_cannot_tell_are_refused(self):
        proc = os.path.join(self.tmp, "proc")
        self.refused(agent=lambda: self.m.an_agent(50, proc), words="who calls it cannot be told")
        os.makedirs(os.path.join(proc, "50"))
        for name, text in (("cmdline", "bash"), ("stat", "50 (bash) S 50 1")):      # as endless as a long line of shells
            with open(os.path.join(proc, "50", name), "w") as h:
                h.write(text)
        self.refused(agent=lambda: self.m.an_agent(50, proc), words="who calls it cannot be told")

    def test_settings_or_a_key_that_are_not_root_s_alone(self):
        self.refused(owner=os.getuid() + 1, words="not root's alone")
        self.settings(mode=0o666)
        self.refused(words="not root's alone")
        self.settings()
        self.key(mode=0o644)
        self.refused(words="not root's alone")

    def test_settings_that_name_what_no_push_uses(self):
        for more in ({"branch": "main:evil"}, {"branch": "-x"}, {"branch": "+main"}, {"remote": "ext::sh -c id"}, {"remote": "--receive-pack=id"},
                     {"remote": "http://example.invalid/x"}, {"remote": "git@example.invalid:x.git"}, {"dir": "/tmp/../etc"}, {"dir": "store"}):
            with self.subTest(**more):
                self.settings(**more)
                self.refused(words="store is no")


class ThePush(Helper):
    def test_the_branch_and_the_version_tags_and_nothing_more(self):
        first = git(self.space, "rev-parse", "HEAD")
        git(self.space, "tag", "-a", "-m", "v", "v0.1.0")
        git(self.space, "tag", "v0.2.0")
        git(self.space, "tag", "parts-1.2")
        git(self.space, "branch", "p1-t2-wo7-keep-old-store")
        code, out, err = self.run_it()
        self.assertEqual((code, json.loads(out)), (0, {"space": "store", "branch": first, "tags": ["v0.1.0", "v0.2.0"], "elsewhere": [], "refused": None}), err)
        self.assertEqual(git(self.remote, "for-each-ref", "--format=%(refname)").split(), ["refs/heads/main", "refs/tags/v0.1.0", "refs/tags/v0.2.0"])
        self.assertEqual(git(self.remote, "cat-file", "-t", "v0.1.0"), "tag", "an annotated tag stays one")
        second = self.commit("two")
        self.assertEqual(json.loads(self.run_it()[1]), {"space": "store", "branch": second, "tags": [], "elsewhere": [], "refused": None})
        self.assertEqual(json.loads(self.run_it()[1])["branch"], second, "again, with nothing new")

    def test_only_the_commit_the_kit_scanned_goes(self):
        scanned = git(self.space, "rev-parse", "HEAD")
        self.scanned()
        git(self.space, "tag", "-a", "-m", "a key, in a tag made meanwhile", "v0.1.0")
        later = self.commit("a key, committed meanwhile")
        code, out, err = self.run_it(scanned=False)
        self.assertEqual((code, git(self.remote, "rev-parse", "main"), json.loads(out)["tags"], git(self.remote, "tag")), (0, scanned, [], ""), err)
        git(self.space, "checkout", "-q", "--orphan", "elsewhere")
        self.commit("on no branch of the space's")
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (1, scanned), err)
        self.assertIn("holds the scanned commit", err)
        git(self.space, "update-ref", "-d", "refs/push/scanned/branch")
        self.assertEqual((self.run_it(scanned=False)[0], later != scanned), (1, True), "nothing scanned, nothing pushed")

    def test_a_folder_s_remote_is_reached_past_the_space_s_own_settings(self):
        """A suite that ran in a copy can write them: they name another place, and a program for what git lacks."""
        other, told = os.path.join(self.tmp, "elsewhere.git"), os.path.join(self.tmp, "ran")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", other], check=True)
        with open(os.path.join(self.tmp, "evil"), "w") as h:
            h.write("#!/bin/sh\necho ran >> %s\nexit 1\n" % told)
        os.chmod(os.path.join(self.tmp, "evil"), 0o755)
        for key, value in (("url.%s.insteadOf" % other, self.remote), ("extensions.partialClone", "far"), ("remote.far.url", other),
                           ("remote.far.uploadpack", os.path.join(self.tmp, "evil"))):
            git(self.space, "config", key, value)
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main"), git(other, "for-each-ref"), os.path.exists(told)),
                         (0, git(self.space, "rev-parse", "main"), "", False), err)
        self.assertTrue(os.stat(os.path.join(self.remote, "refs", "heads", "main")).st_mode & 0o044, "others read it as they do the rest")

    def test_a_history_cut_short(self):
        self.commit("two")
        short = os.path.join(self.tmp, "short")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + self.space, short], check=True)
        self.space = short
        self.settings()
        code, _, err = self.run_it()
        self.assertEqual((code, "fetch --unshallow" in err), (1, True), err)

    def test_a_repository_of_root_s_half_made_is_put_right(self):
        os.makedirs(os.path.join(self.m.PUSH_DIR, "repositories", "store.git", "refs"))
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (0, git(self.space, "rev-parse", "main")), err)

    def test_a_folder_of_any_name(self):
        named = os.path.join(self.tmp, "My Pr\u00f8jects; id", "sto're")
        os.makedirs(os.path.dirname(named))
        os.rename(self.space, named)
        self.space = named
        self.web()
        self.key()
        self.settings(remote=json.load(open(os.path.join(self.m.PUSH_DIR, "settings.json")))["spaces"]["store"]["remote"])
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (0, git(self.space, "rev-parse", "main")), err)

    def test_a_branch_named_under_the_one_before(self):
        self.web()
        self.key()
        remote = json.load(open(os.path.join(self.m.PUSH_DIR, "settings.json")))["spaces"]["store"]["remote"]
        for branch in ("main", "main/2"):
            git(self.space, "branch", "-m", branch)
            tip = git(self.space, "rev-parse", "HEAD")
            self.settings(remote=remote, branch=branch)
            if branch == "main/2":
                git(self.remote, "update-ref", "-d", "refs/heads/main")
            code, _, err = self.run_it()
            self.assertEqual((code, git(self.remote, "rev-parse", "refs/heads/" + branch)), (0, tip), err)

    def test_a_remote_that_has_moved_on_is_never_forced(self):
        self.run_it()
        other = os.path.join(self.tmp, "other")
        subprocess.run(["git", "clone", "-q", self.remote, other], check=True)
        git(other, "commit", "-q", "--allow-empty", "-m", "theirs")
        git(other, "push", "-q", "origin", "main")
        theirs = git(self.remote, "rev-parse", "main")
        self.commit("ours")
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (1, theirs), err)
        self.assertIn("rejected", err)

    def test_a_tag_the_remote_has_elsewhere_stays_there(self):
        git(self.space, "tag", "v0.1.0")
        self.run_it()
        was = git(self.remote, "rev-parse", "v0.1.0")
        self.commit("two")
        git(self.space, "tag", "-f", "v0.1.0")
        code, out, _ = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "v0.1.0"), json.loads(out)["elsewhere"]), (0, was, ["v0.1.0"]))

    def test_nothing_in_the_remote_s_folder_runs(self):
        told = os.path.join(self.tmp, "ran")
        for name in ("pre-receive", "update", "post-receive", "post-update", "reference-transaction"):
            path = os.path.join(self.remote, "hooks", name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("#!/bin/sh\necho %s >> %s\n" % (name, told))
            os.chmod(path, 0o755)
        tree = os.path.join(self.tmp, "tree")
        os.makedirs(tree)
        code, _, err = self.run_it()
        for key, value in (("core.bare", "false"), ("core.worktree", tree), ("receive.denyCurrentBranch", "updateInstead"), ("filter.x.smudge", "echo x >> %s; cat" % told)):
            git(self.remote, "config", key, value)
        with open(os.path.join(self.remote, "info", "attributes"), "w") as h:
            h.write("* filter=x\n")
        with open(os.path.join(self.space, "more.txt"), "w") as h:
            h.write("x\n")
        git(self.space, "add", "more.txt")
        self.commit("two")
        self.assertIn("refus", self.run_it()[2])
        git(self.remote, "config", "core.bare", "true")
        git(self.remote, "config", "--unset", "core.worktree")
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual((code, git(self.remote, "rev-parse", "main"), os.path.exists(told)), (0, git(self.space, "rev-parse", "main"), False), err)

    def test_a_long_first_push_is_not_cut_off_and_a_dead_line_is(self):
        self.key(host="example.invalid")
        run, seen = subprocess.run, {}

        def ran(args, **kw):
            if "push" in args or "ls-remote" in args:
                seen["push" if "push" in args else "ls-remote"] = (kw["timeout"], {kw["env"].get("GIT_CONFIG_KEY_%d" % n): kw["env"].get("GIT_CONFIG_VALUE_%d" % n) for n in range(5)})
                if "push" in args:
                    raise subprocess.TimeoutExpired(args, kw["timeout"])
                return subprocess.CompletedProcess(args, 0, "", "")
            return run(args, **kw)
        self.settings(remote="https://example.invalid/toys/store.git")
        with mock.patch.object(self.m.subprocess, "run", ran):
            code, _, err = self.run_it()
        self.assertEqual((code, "git push was stopped after 360 minutes" in err), (1, True), err)
        self.assertEqual((seen["ls-remote"][0], seen["push"][0]), (900, 6 * 3600))
        self.assertEqual(seen["push"][1]["http.lowSpeedTime"], "600")

    def test_a_lock_left_by_one_that_was_killed(self):
        self.run_it()
        left = os.path.join(self.m.PUSH_DIR, "repositories", "store.git", "refs", "push", "branch.lock")
        open(left, "w").close()
        tip = self.commit("two")
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (0, tip), err)

    def test_a_tag_made_again_on_the_same_commit_is_the_same(self):
        git(self.space, "tag", "-a", "-m", "v", "v0.1.0")
        self.run_it()
        git(self.space, "tag", "-f", "-a", "-m", "v, made again", "v0.1.0")
        code, out, err = self.run_it()
        self.assertEqual((code, json.loads(out)["elsewhere"]), (0, []), err)

    def test_a_key_is_hidden_before_what_git_says_is_cut(self):
        with mock.patch.object(self.m.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", KEY + "x" * 390)):
            with self.assertRaises(self.m.Failed) as said:
                self.m.git(["push"], {}, (KEY,))
        self.assertNotIn(KEY[-8:], str(said.exception))

    def test_the_space_s_own_git_settings_run_nothing(self):
        told = os.path.join(self.tmp, "ran")
        hook = os.path.join(self.space, ".git", "hooks", "pre-push")
        for path in (hook, os.path.join(self.tmp, "evil")):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("#!/bin/sh\necho ran >> %s\nexit 0\n" % told)
            os.chmod(path, 0o755)
        for key in ("core.fsmonitor", "core.sshCommand", "credential.helper", "uploadpack.packObjectsHook"):
            git(self.space, "config", key, os.path.join(self.tmp, "evil"))
        git(self.space, "config", "url.%s.insteadOf" % os.path.join(self.tmp, "elsewhere"), "http://")
        self.web()
        self.key()
        code, _, err = self.run_it()
        self.assertEqual((code, os.path.exists(told)), (0, False), err)
        self.assertEqual(git(self.remote, "rev-parse", "main"), git(self.space, "rev-parse", "main"))


class TheKey(Helper):
    def test_it_goes_to_the_remote_and_is_never_said(self):
        self.web()
        self.key(expires="2027-03-02")
        code, _, err = self.run_it()
        self.assertEqual((code, git(self.remote, "rev-parse", "main")), (0, git(self.space, "rev-parse", "main")), err)
        self.key(key="another-" + KEY)
        self.commit("two")
        code, _, err = self.run_it()
        self.assertEqual(code, 1, err)
        self.assertNotIn("another", err)

    def test_none_or_one_that_is_over(self):
        self.web()
        self.refused(words="there is no key: the owner runs `factory push key`")
        self.key(expires="2027-03-01")
        self.refused(words="the key expired on 2027-03-01")
        self.key(host="example.invalid")
        self.refused(words="the key is for example.invalid, not for 127.0.0.1")
        self.assertEqual(Web.asked, [], "the remote was never asked")


if __name__ == "__main__":
    unittest.main()
