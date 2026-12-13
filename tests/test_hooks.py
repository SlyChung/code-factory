"""Runs every hook's own tests from the repository's one test command, and the write fence's suite.

Each hook keeps its tests beside it (hooks/<hook>/tests/); this module gathers them so
`python3 -m unittest discover -s tests` is the whole suite. The fence's suite is a script with its
own count; it runs as a process and must report zero failures.
"""
import glob
import importlib.util
import os
import re
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(REPO, "hooks")
TEST_DIRS = ("tests", "usage_gate/tests", "drain_inbox/tests", "capcheck/tests", "read_fence/tests")


def aggregated_files():
    """The files this module loads by path; run_tests.py runs each as a piece of its own."""
    return [path for rel in TEST_DIRS for path in sorted(glob.glob(os.path.join(HOOKS, rel, "test_*.py")))]


def load_tests(loader, standard_tests, pattern):
    # Each hook's test files are loaded by path: a second discover() rooted outside tests/ clashes with the
    # discovery already running here. Module names carry the folder so two hooks' files cannot collide.
    only = os.environ.get("KIT_RUN_TESTS_ONLY")       # run_tests.py's piece: this one file (os.devnull: none)
    for path in aggregated_files():
        if only and os.path.abspath(path) != only:
            continue
        rel = os.path.relpath(os.path.dirname(path), HOOKS)
        name = "hooks_" + rel.replace("/", "_") + "_" + os.path.basename(path)[:-3]
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        standard_tests.addTests(loader.loadTestsFromModule(module))
    return standard_tests


class TestFenceSuite(unittest.TestCase):
    def test_the_fence_suite_has_no_failures(self):
        r = subprocess.run([sys.executable, os.path.join(HOOKS, "write_fence", "tests", "run_suite.py")],
                           capture_output=True, text=True, timeout=900, cwd=REPO)
        tail = (r.stdout + r.stderr).strip().splitlines()[-20:]
        counts = [l for l in tail if re.search(r"\d+ checks, \d+ failed", l)]
        self.assertTrue(counts, "no result line from the fence suite:\n" + "\n".join(tail))
        sys.stderr.write("\nfence suite: %s\n" % counts[-1].strip())
        self.assertEqual(r.returncode, 0, "\n".join(tail))
        self.assertRegex(counts[-1], r" 0 failed")
