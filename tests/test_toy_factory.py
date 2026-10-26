"""The toy factory starts from its README alone: every ```sh block of examples/toy-factory/README.md runs, in order,
in a temporary folder, with fake tmux and conda first on PATH, and the factory that results passes the kit's checks.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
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
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(KIT=REPO, PATH=fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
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
        for stem, directory in (("vault", "vault"), ("orchestrator", "orchestrator"), ("inspector", "inspector"),
                                ("workshop", "workshop")):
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
            json.loads(settings)
            self.assertTrue(os.path.isdir(os.path.join(self.root, "correspondence", stem, "handled")), stem)
        for repo in ("widgets", "gadgets"):
            with open(os.path.join(self.root, "workshop", repo, "CLAUDE.md")) as h:
                self.assertEqual(h.readline().strip(), "# " + repo)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "vault", "rules.md")))
        self.assertEqual(len(os.listdir(os.path.join(self.root, "correspondence", "vault"))), 2)  # handled/ and the letter

    def test_init_twice_changes_nothing(self):
        self.assertEqual(self.run_.returncode, 0, self.run_.stderr[-2000:])
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env["FACTORY_TOML"] = os.path.join(self.root, "factory.toml")
        r = subprocess.run([os.path.join(REPO, "bin", "factory-init"), "--apply"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nothing to do", r.stdout)

    def test_init_refuses_inside_an_agent_session(self):
        env = dict(os.environ, CLAUDECODE="1", FACTORY_TOML=os.path.join(self.root, "factory.toml"))
        r = subprocess.run([os.path.join(REPO, "bin", "factory-init"), "--apply"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
