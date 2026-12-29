"""v2.0.0 (part 6, K2): a whole factory from one plan file, on a machine that runs an older one already.

A throwaway clone of the kit, tagged v9; a HOME of its own; `sudo`, `tmux`, `conda`, `crontab` and `claude` are fakes
first on PATH, as in test_two_factories.py. Nothing live is touched. The owner's command is run as they type it; the
millwright's steps are asked for by `factory step next` and done by the kit's worker, which a timer's look begins."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_two_factories as T  # noqa: E402

REPO = T.REPO
FAKE_CRONTAB = """#!/usr/bin/python3
import os, sys
path = os.environ["FAKE_CRONTAB"]
if sys.argv[1:] == ["-l"]:
    if not os.path.exists(path):
        sys.stderr.write("no crontab for owner\\n")
        sys.exit(1)
    sys.stdout.write(open(path).read())
else:
    text = sys.stdin.read()
    open(path, "w").write(text)
"""
PLAN = '''release = "v9"
[project]
name = "Toyworks"
root = "."
[owner]
name = "Owner"
[rooms.shop]
env = "-"
[rooms.dock]
env = "-"
[spaces.store]
room = "shop"
test = "true"
from = "%(source)s"
[spaces.counter]
room = "shop"
dir = "shop/store-front/counter"
[spaces.pier]
room = "dock"
[closed]
paths = ["%(closed)s"]
[settings.monitor]
enabled = false
[settings.mcp]
enabled = false
[settings.agents.vault]
env = "-"
[settings.agents.planner]
env = "-"
[settings.agents.inspector]
env = "-"
[settings.ops]
system_python = "%(python)s"
dispatch_dir = "%(lib)s"
managed_settings = "%(etc)s"
seal_bin = "%(seal)s"
'''


def tree(top):
    """{path: digest} of every file below it."""
    out = {}
    for at, _, names in os.walk(top):
        for n in names if os.path.basename(at) != "__pycache__" else ():
            p = os.path.join(at, n)
            if not os.path.islink(p):
                with open(p, "rb") as h:
                    out[os.path.relpath(p, top)] = hashlib.sha256(h.read()).hexdigest()
    return out


class PutTogether(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.realpath(tempfile.mkdtemp(prefix="put-together-"))
        cls.fakes = os.path.join(cls.tmp, "fakes")
        os.makedirs(cls.fakes)
        for name, text in (("sudo", T.FAKE_SUDO), ("tmux", T.FAKE_TMUX), ("conda", T.FAKE_CONDA), ("crontab", FAKE_CRONTAB),
                           ("claude", "#!/bin/sh\nexit 0\n")):
            with open(os.path.join(cls.fakes, name), "w") as h:
                h.write(text)
            os.chmod(os.path.join(cls.fakes, name), 0o755)
        cls.kit0 = os.path.join(cls.tmp, "kit0")
        for rel in T.sh("git", "-C", REPO, "ls-files", "--cached", "--others", "--exclude-standard").stdout.split("\n"):
            if rel and not rel.startswith(("docs/", "examples/", ".github/", "monitor/tests/", "bin/tests/")):
                dest = os.path.join(cls.kit0, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(os.path.join(REPO, rel), dest)
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "v9"], ["tag", "v9"]):
            r = T.sh("git", "-C", cls.kit0, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid", *args)
            assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.at = tempfile.mkdtemp(prefix="one-", dir=self.tmp)
        at = lambda *p: os.path.join(self.at, *p)                  # noqa: E731
        self.home, self.root, self.kit = at("home"), at("projects", "toyworks"), at("kit")
        for d in (self.home, self.root):
            os.makedirs(d)
        r = T.sh("git", "clone", "-q", self.kit0, self.kit)
        assert r.returncode == 0, r.stderr
        self.log, self.tabs, self.tmux = at("fake.log"), at("crontab"), at("tmux.json")
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML", "FACTORY_BIN_DIR", "CLAUDE_PROJECT_DIR", "TMUX")}
        self.env = dict(env, HOME=self.home, USER="owner", TZ="UTC", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=at("home", "gitconfig"),
                        XDG_CONFIG_HOME=at("home", ".config"), XDG_STATE_HOME=at("home", "state"), FAKE_LOG=self.log,
                        FAKE_TMUX_STATE=self.tmux, FAKE_CRONTAB=self.tabs, FACTORY_STEP_WAIT="60",
                        PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        self.lib = at("lib")
        self.source, self.closed = at("source"), at("old-project")
        for repo in (self.source, os.path.join(self.closed, "shop")):
            os.makedirs(repo)
            with open(os.path.join(repo, "README.md"), "w") as h:
                h.write("goods\n")
            for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "goods"]):
                T.sh("git", "-C", repo, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid", *args)
        self.plan = at("projects", "toyworks", "plan.toml")
        self.toml = os.path.join(self.root, "factory", "factory.toml")
        self.write()

    def write(self, *subs, more=""):
        text = PLAN % {"source": self.source, "closed": self.closed, "python": os.path.realpath(sys.executable), "lib": self.lib,
                       "etc": os.path.join(self.at, "etc", "managed.json"), "seal": os.path.join(self.at, "sbin", "fleet-seal")}
        for a, b in subs:
            self.assertIn(a, text)
            text = text.replace(a, b)
        with open(self.plan, "w") as h:
            h.write(text + more)

    def factory(self, *args, cwd=None, env=None):
        return subprocess.run([sys.executable, os.path.join(self.kit, "bin", "factory")] + list(args), cwd=cwd or self.root,
                              env=dict(self.env, **(env or {})), capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def put(self, *args):
        return self.factory("put-together", self.plan, "--yes", *args)

    def state(self):
        with open(os.path.join(self.root, "_tools", "together", "state.json")) as h:
            return json.load(h)

    def step(self):
        """The next step, asked for as the millwright does it and begun by one look of the timer's."""
        p = subprocess.Popen([sys.executable, os.path.join(self.kit, "bin", "factory"), "step", "next"], cwd=self.root,
                             env=dict(self.env, FACTORY_STEP_WAIT="0"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        said = p.communicate(timeout=120)[0]
        end = time.monotonic() + 100
        while time.monotonic() < end and (self.state().get("asked") or self.state().get("doing")):
            time.sleep(0.2)
        return said

    def older(self, prefix="old-", port=None):
        """An older factory of this machine, in folders of its own, with an agent at work. -> its folder."""
        root = os.path.join(self.at, "projects", "older")
        os.makedirs(os.path.join(root, "shop"))
        os.makedirs(os.path.join(root, "mail", "vault"))
        for rel, text in (("shop/till.py", "goods = 3\n"), ("mail/vault/a-letter.md", "words\n"), ("factory.toml", (
                '[project]\nname = "Older"\nroot = "."\nkit_release = "v8"\n[layout]\nvault = "vault"\ncorrespondence = "mail"\n[launcher]\n'
                'session_prefix = "%s"\n[agents.shop]\ntype = "trade"\ndir = "shop"\n[monitor]\nport = %d\n' % (prefix, port or 8790)))):
            with open(os.path.join(root, rel), "w") as h:
                h.write(text)
        os.makedirs(self.lib, exist_ok=True)
        with open(os.path.join(self.lib, "factories.json"), "w") as h:
            json.dump({"factories": {"older": {"root": root, "config": os.path.join(root, "factory.toml"), "release": "v8",
                                               "fence": os.path.join(self.lib, "older"), "python": sys.executable}}}, h)
        with open(self.tmux, "w") as h:
            json.dump([prefix + "shop"], h)
        with open(self.tabs, "w") as h:
            h.write("* * * * * true # code-factory lookout: older\n")
        return root

    def refused(self, *words):
        before = tree(self.at)
        r = self.put()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        for w in words:
            self.assertIn(w, r.stderr)
        after = tree(self.at)
        self.assertEqual({k: v for k, v in after.items() if not k.startswith("fake.log")},
                         {k: v for k, v in before.items() if not k.startswith("fake.log")}, "nothing was written")

    def test_what_a_plan_may_not_be(self):
        for subs, words in (
                ([('[spaces.pier]\nroom = "dock"', '[spaces.pier]\nroom = ["dock", "shop"]')], ["the space pier is in two rooms"]),
                ([('[spaces.counter]\nroom = "shop"\ndir = "shop/store-front/counter"', '[spaces.counter]\nroom = "dock"\ndir = "shop/store"')], []),
                ([('[spaces.pier]\nroom = "dock"', '[spaces.pier]\nroom = "attic"')], ["attic"]),
                ([('release = "v9"', 'release = "v77"')], ["no release v77"]),
                ([('paths = ["%s"]' % self.closed, 'paths = ["%s"]' % self.root)], [self.root]),
                ([('env = "-"\n[spaces.store]', 'colour = "red"\n[spaces.store]')], ["rooms.dock.colour"])):
            with self.subTest(subs=subs):
                self.write(*subs)
                self.refused(*words)

    def test_what_is_in_use_is_refused(self):
        self.older(prefix="toyworks-")
        self.refused("the sessions of another factory, older")
        shutil.rmtree(os.path.join(self.at, "projects", "older"))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            port = s.getsockname()[1]
            self.older(port=port + 1 if port < 65000 else port - 1)
            for n, words in ((port, "port %d is in use" % port), (port + 1 if port < 65000 else port - 1, "another factory's, older")):
                self.write(("[settings.monitor]\nenabled = false", "[ports]\nmonitor = %d" % n))
                self.refused(words)
        self.write()
        with open(self.tmux, "w") as h:
            json.dump(["toyworks-shop"], h)
        self.refused("running already: toyworks-shop")

    def test_an_older_factory_beside_it_is_untouched_and_out_of_reach(self):
        root = self.older()
        before = tree(root)
        self.ok(self.put())
        while not self.state().get("ended"):
            self.step()
            self.assertFalse([s for s in self.state()["steps"].values() if s.get("wrong")], self.state()["steps"])
        self.assertEqual(tree(root), before)
        with open(self.tmux) as h:
            self.assertEqual(json.load(h), ["old-shop", "toyworks-millwright"])
        with open(self.log) as h:
            self.assertNotIn("old-", h.read().replace("old-project", ""), "no tmux command named its session")
        with open(self.tabs) as h:
            self.assertIn("* * * * * true # code-factory lookout: older", h.read().splitlines())
        with open(os.path.join(self.lib, "factories.json")) as h:
            registry = json.load(h)["factories"]
        self.assertEqual(registry["older"]["release"], "v8")
        shop = os.path.join(self.root, "shop")
        for tool, inp in (("Read", {"file_path": os.path.join(root, "shop", "till.py")}), ("Bash", {"command": "ls %s/mail" % root})):
            r = subprocess.run([sys.executable, os.path.join(self.lib, "dispatch.py")], input=json.dumps(
                {"tool_name": tool, "tool_input": inp, "cwd": shop}), capture_output=True, text=True, env=dict(self.env, CLAUDE_PROJECT_DIR=shop))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("REACH", r.stderr)
        # a link out of a room is found by the check, and the step does not pass
        os.symlink(os.path.join(root, "shop"), os.path.join(shop, "store", "lib"))
        r = self.factory("check", "reach")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("lib", r.stdout)

    def test_a_step_that_does_not_pass_stops_the_list_and_nothing_is_skipped(self):
        self.ok(self.put())
        self.step()
        self.step()
        shutil.rmtree(os.path.join(self.root, "dock", "pier"))
        for _ in range(4):
            self.step()
        st = self.state()
        self.assertEqual(sorted(n for n, s in st["steps"].items() if s.get("wrong")), ["spaces"])
        self.assertNotIn("monitor", st["steps"])
        r = self.factory("step", "reach")
        self.assertEqual(r.returncode, 2)
        self.assertIn("reach comes after spaces, which has not passed", r.stderr)
        letters = os.listdir(os.path.join(self.root, "mail", "owner"))
        self.assertEqual(len([n for n in letters if "put-together-spaces" in n]), 1, "the owner is told once, at the second failure")
        # the owner's command puts the repository there again, and the list goes on
        self.ok(self.put())
        self.step()
        self.assertTrue(self.state()["steps"]["spaces"].get("t"), self.state())

    def test_the_millwright_asks_and_the_timer_begins_it(self):
        self.ok(self.put())
        mill = os.path.join(self.root, "factory", "millwright")
        r = self.factory("step", "next", cwd=mill, env={"CLAUDECODE": "1", "CLAUDE_PROJECT_DIR": mill, "FACTORY_STEP_WAIT": "0"})
        self.assertIn("asked for and not begun yet", r.stdout + r.stderr)
        self.assertEqual(self.state()["asked"], "folders")
        shop = os.path.join(self.root, "shop")
        for args in (["step", "next"], ["put-together", self.plan]):
            r = self.factory(*args, cwd=shop, env={"CLAUDECODE": "1", "CLAUDE_PROJECT_DIR": shop})
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        with open(self.tabs) as h:
            line = h.read().splitlines()[-1].split(None, 5)[5]
        bare = {k: v for k, v in self.env.items() if k.startswith("FAKE") or k == "HOME"}
        r = subprocess.run(["sh", "-c", line], env=dict(bare, PATH="/usr/bin:/bin"), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        end = time.monotonic() + 60
        while time.monotonic() < end and self.state().get("asked"):
            time.sleep(0.2)
        self.assertTrue(self.state()["steps"]["folders"].get("t"), self.state())

    def test_the_whole_of_it(self):
        with open(self.tabs, "w") as h:
            h.write("5 4 * * * true  # the owner's own\n")
        said = self.ok(self.put())
        self.assertIn("the millwright is at work", said)
        self.assertEqual(json.load(open(self.tmux)), ["toyworks-millwright"], "nobody else")
        with open(self.tabs) as h:
            tab = h.read().splitlines()
        self.assertEqual((tab[0], len(tab)), ("5 4 * * * true  # the owner's own", 2))
        self.assertIn("lookout.py --config %s" % self.toml, tab[1])
        self.assertTrue(os.path.isfile(os.path.join(self.root, "shop", "store", "README.md")), "cloned")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "dock", "pier", ".git")), "a new one")
        # run again: gone on from there, nothing done twice
        self.ok(self.put())
        with open(self.tabs) as h:
            self.assertEqual(h.read().splitlines(), tab)
        import tomllib
        with open(self.toml, "rb") as h:
            self.assertEqual(tomllib.load(h)["project"]["kit_release"], "v9")
        # the list, stopped after each step and gone on with
        names = []
        for _ in range(12):
            if self.state().get("ended"):
                break
            self.step()
            st = self.state()
            names.append([n for n, s in st["steps"].items()][-1])
            self.assertFalse([s for s in st["steps"].values() if s.get("wrong")], st["steps"])
        self.assertTrue(self.state().get("ended"), self.state())
        self.assertEqual(json.load(open(self.tmux)), ["toyworks-millwright"], "and nobody else at the end")
        r = self.put()
        self.assertEqual(r.returncode, 2)
        self.assertIn("factory up starts it", r.stderr)


if __name__ == "__main__":
    unittest.main()
