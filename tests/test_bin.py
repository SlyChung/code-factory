"""Runs the owner's commands' tests (bin/tests/) from the repository's one test command.

They are loaded by path, as test_hooks.py loads the hooks' tests, so `python3 -m unittest discover -s tests` is the
whole suite.
"""
import glob
import importlib.util
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_TESTS = os.path.join(REPO, "bin", "tests")


def load_tests(loader, standard_tests, pattern):
    for path in sorted(glob.glob(os.path.join(BIN_TESTS, "test_*.py"))):
        name = "bin_tests_" + os.path.basename(path)[:-3]
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        standard_tests.addTests(loader.loadTestsFromModule(module))
    return standard_tests
