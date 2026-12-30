"""The toy factory starts from its README alone: every ```sh block of examples/toy-factory/README.md runs, in order,
in a temporary folder with its own HOME (install.sh links `factory` there), fake tmux and conda first on PATH and no
git identity, and the factory that results passes the kit's checks.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(REPO, "examples", "toy-factory", "README.md")

FAKE_TMUX = "#!/bin/sh\ncase \"$1\" in list-sessions|has-session) exit 1 ;; esac\nexit 0\n"
FAKE_CONDA = "#!/bin/sh\necho '{\"envs\": []}'\n"


def sh_blocks(text):
    return re.findall(r"^```sh\n(.*?)^```", text, re.S | re.M)


class ToyFactory(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="toy-factory-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        fakes = os.path.join(self.tmp, "fakes")
        os.makedirs(fakes)
        for name, text in (("tmux", FAKE_TMUX), ("conda", FAKE_CONDA)):
            with open(os.path.join(fakes, name), "w") as h:
                h.write(text)
            os.chmod(os.path.join(fakes, name), 0o755)
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML", "FACTORY_BIN_DIR")}
        env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="init.defaultBranch", GIT_CONFIG_VALUE_0="elsewhere")
        env.update(KIT=REPO, HOME=home, USER="owner", TZ="UTC", GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.path.join(home, "gitconfig"), XDG_CONFIG_HOME=os.path.join(home, ".config"),
                   PATH=fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        self.env = env
        with open(README) as h:
            blocks = sh_blocks(h.read())
        self.assertGreaterEqual(len(blocks), 4)
        script = "set -eu\n" + "\n".join(blocks)
        self.run_ = subprocess.run(["bash", "-c", script], cwd=self.tmp, env=env, capture_output=True, text=True, timeout=300)
        self.root = os.path.join(self.tmp, "toyworks")

    def test_the_readme_runs_and_builds_a_whole_factory(self):
        r = self.run_
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertIn("workshop", r.stdout)
        for stem, directory in (("vault", "vault"), ("planner", "factory/planner"),        # v19.3 (K1)
                                ("inspector", "factory/inspector"), ("workshop", "workshop")):
            claude_md = os.path.join(self.root, directory, "CLAUDE.md")
            with open(claude_md) as h:
                first = h.readline().strip()
            overlay = first[1:]
            self.assertEqual(overlay, os.path.join(self.root, "vault", "_roots", stem + ".md"), stem)
            with open(overlay) as h:
                charter = h.readline().strip()[1:]
            self.assertTrue(os.path.isfile(charter), "%s: %s" % (stem, charter))
            with open(os.path.join(self.root, directory, ".claude", "settings.json")) as h:
                settings = h.read()
            self.assertNotIn("{{", settings)
            toml = os.path.join(self.root, "factory", "factory.toml")
            self.assertEqual(json.loads(settings)["env"]["FACTORY_TOML"], toml)
            self.assertIn("statusline_meter.py --config %s" % toml, settings)
            if stem != "millwright":
                self.assertIn("drain-inbox.sh --python /usr/bin/python3 --config %s %s" % (toml, stem), settings)   # v20.6
            self.assertTrue(os.path.isdir(os.path.join(self.root, "mail", stem, "handled")), stem)
        for name in ("test-maker", "implementation", "review", "triage"):
            self.assertTrue(os.path.isfile(os.path.join(self.root, "workshop", ".claude", "agents", name + ".md")), name)
        self.assertFalse(os.path.exists(os.path.join(self.root, "workshop", ".claude", "agents", "crew.md")))
        for repo in ("widgets", "gadgets"):
            with open(os.path.join(self.root, "workshop", repo, ".git", "HEAD")) as h:
                self.assertEqual(h.read().strip(), "ref: refs/heads/main", "v2.0.0 (K7): the branch a close's version is taken from")
            with open(os.path.join(self.root, "workshop", repo, "CLAUDE.md")) as h:
                self.assertEqual(h.readline().strip(), "# " + repo)
        self.assertEqual(len(os.listdir(os.path.join(self.root, "mail", "vault"))), 2)  # handled/ and the letter
        with open(os.path.join(self.root, "factory", "factory.toml"), "rb") as h:
            data = tomllib.load(h)
        self.assertEqual(data["project"]["name"], "toyworks")
        self.assertEqual(data["agents"], {"workshop": {"type": "trade", "dir": "workshop"}})
        self.assertNotIn("vault", data, "the vault's layout is the kit's; factory.toml names none of it")
        vault = os.path.join(self.root, "vault")
        for page in ("Home.md", "Rules.md", "Components.md", "Glossary.md"):
            self.assertTrue(os.path.isfile(os.path.join(vault, page)), page)
        for folder in ("Specs/Interfaces", "Board/Goals", "Board/Tasks", "Decisions", "Questions", "Design", "_roots"):
            self.assertTrue(os.path.isdir(os.path.join(vault, folder)), folder)
        self.assertTrue(os.path.isdir(os.path.join(vault, "Conformance", ".git")), "conformance is its own repository")

    def test_init_twice_changes_nothing(self):
        self.assertEqual(self.run_.returncode, 0, self.run_.stderr[-2000:])
        r = subprocess.run([os.path.join(REPO, "bin", "factory"), "init", "--yes"], cwd=self.root, env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nothing to do", r.stdout)

    def test_init_refuses_inside_an_agent_session(self):
        r = subprocess.run([os.path.join(REPO, "bin", "factory"), "init", "--yes"], cwd=self.root, env=dict(self.env, CLAUDECODE="1"),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
