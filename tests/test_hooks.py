"""Runs every hook's own tests from the kit's suite.

Each hook keeps its tests beside it (hooks/<hook>/tests/); this module gathers them for
`python3 -m unittest discover -s tests`. The write fence's suite is not among them: it is a script with its own count
(hooks/write_fence/tests/run_suite.py), a suite of its own of run_tests.py. Until v22.1 this module ran it too, so a full
run ran it twice.
"""
import glob
import importlib.util
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(REPO, "hooks")
TEST_DIRS = ("tests", "usage_gate/tests", "drain_inbox/tests", "capcheck/tests", "read_fence/tests", "place_count/tests")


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
