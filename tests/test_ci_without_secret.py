"""v18.6 (K5.3): CI from a fork. A pull request from a fork gets no secret, so every job passes without
FACTORY_DENYLIST: the history job prints its warning and checks the committed shapes, and the kit's deny-list test
checks the committed shapes alone.

The history job's own `run:` block is taken from .github/workflows/ci.yml and run in a fresh clone of this repository
(no .denylist.local there, as in CI), with the variable unset.

    python3 -m unittest discover -s tests -p 'test_ci_without_secret.py'
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CI = os.path.join(REPO, ".github", "workflows", "ci.yml")


def job_run(job, step):
    """-> the `run:` block of the named step of a job in ci.yml, dedented. Plain text: the kit reads no YAML."""
    with open(CI) as h:
        text = h.read()
    body = re.search(r"^  %s:\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)" % re.escape(job), text, re.S | re.M).group(1)
    part = body[body.index("- name: %s" % step):]
    block = re.search(r"run: \|\n((?:          .*\n|\s*\n)+)", part).group(1)
    return "\n".join(line[10:] for line in block.splitlines())


def without_secret():
    return {k: v for k, v in os.environ.items() if k != "FACTORY_DENYLIST"}


class HistoryJobWithoutTheSecret(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ci-fork-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.clone = os.path.join(self.tmp, "clone")
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", REPO, self.clone], check=True, capture_output=True)
        for name in ("check_history.py", "denylist.py", "denylist.txt"):      # this tree's, committed or not yet
            shutil.copy(os.path.join(HERE, name), os.path.join(self.clone, "tests", name))
        self.assertFalse(os.path.exists(os.path.join(self.clone, ".denylist.local")))

    def test_the_history_job_warns_and_passes(self):
        script = job_run("history", "no personal value in any commit")
        self.assertIn("FACTORY_DENYLIST", script)
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", script.replace("python ", sys.executable + " ")],
                           cwd=self.clone, env=without_secret(), capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        self.assertIn("::warning::FACTORY_DENYLIST is not set", r.stdout)
        self.assertRegex(r.stdout, r"history check: \d+ commits, 0 patterns, 0 hits")


class KitDenylistWithoutTheSecret(unittest.TestCase):
    def test_the_committed_shapes_alone_and_the_generic_folders_pass(self):
        code = ("import os, sys; sys.path.insert(0, 'tests'); os.environ.pop('FACTORY_DENYLIST', None)\n"
                "import denylist; denylist.REPO = denylist.REPO.__class__(sys.argv[1])\n"
                "print(len(denylist.literal_lines()), len(denylist.patterns()))\n")
        empty = tempfile.mkdtemp(prefix="ci-fork-empty-")
        self.addCleanup(shutil.rmtree, empty, ignore_errors=True)
        os.makedirs(os.path.join(empty, "tests"))
        shutil.copy(os.path.join(HERE, "denylist.txt"), os.path.join(empty, "tests", "denylist.txt"))
        r = subprocess.run([sys.executable, "-c", code, empty], cwd=REPO, env=without_secret(), capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        literals, patterns = map(int, r.stdout.split())
        self.assertEqual(literals, 0)
        self.assertGreater(patterns, 10)
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_agents.py", "-k",
                            "Denylist"], cwd=REPO, env=without_secret(), capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertRegex(r.stderr, r"Ran [1-9]\d* tests?")


if __name__ == "__main__":
    unittest.main()
