"""v19.4 (K5): a trade's housekeeping runs, as the write fence reads them, and the paths housekeeping never changes.

The record is bin/housekeep.py's: <tools_dir>/housekeeping/runs.json, {repository: its last run}, a run open with
outcome "open", its trade and its deadline. Standard library only: the pinned fence imports it.

NEVER_PATHS: a test, or a file that sets behaviour by its path (a manifest, a lockfile, the CI's). The commit-msg hook
(hooks/merge_trigger/commit-msg.sh.in) carries the same list as shell patterns; bin/tests/test_v19_4_housekeeping.py (Paths)
holds the two to one answer.
"""
import fnmatch
import json
import os

NEVER_PATHS = (
    # a test
    "test/*", "tests/*", "spec/*", "__tests__/*", "*/test/*", "*/tests/*", "*/spec/*", "*/__tests__/*",
    "test_*", "*/test_*", "*_test.*", "*.test.*", "*.spec.*", "conftest.py", "*/conftest.py",
    # what sets behaviour by its path: the CI's, the build's, a manifest, a lockfile
    ".github/*", ".gitlab-ci.yml", "Dockerfile*", "*/Dockerfile*", "Makefile", "*/Makefile",
    "requirements*.txt", "*/requirements*.txt", "setup.py", "setup.cfg", "pyproject.toml", "Pipfile*", "*.lock",
    "*/*.lock", "package.json", "*/package.json", "package-lock.json", "*/package-lock.json", "pnpm-lock.yaml",
    "*/pnpm-lock.yaml", "go.mod", "go.sum", "Cargo.toml", "*/Cargo.toml", "Gemfile*", "*/pyproject.toml",
    "*/setup.py", "*/setup.cfg",
    # the review of #46 (9): a test module, test data, and what configures a test run, a build or the CI
    "tests.py", "*/tests.py", "test.py", "*/test.py", "testdata/*", "*/testdata/*", "pytest.ini", "*/pytest.ini",
    "tox.ini", "*/tox.ini", "tsconfig.json", "*/tsconfig.json", "jest.config.*", "*/jest.config.*", "Jenkinsfile",
    "*/Jenkinsfile", ".circleci/*", ".pre-commit-config.yaml",
)


def never_changed(rel):
    """Whether housekeeping never changes this path (relative to its repository, / separated)."""
    rel = rel.replace(os.sep, "/")
    return any(fnmatch.fnmatchcase(rel, p) for p in NEVER_PATHS)


def runs_file(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "housekeeping", "runs.json"))


def open_run(config, stem):
    """-> (the folder it works in, deadline) of the trade's run open; None with none; raises ValueError when the record cannot be
    read (the fence fails closed)."""
    try:
        with open(runs_file(config), encoding="utf-8") as h:
            runs = json.load(h)
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError) as problem:
        raise ValueError("the housekeeping record cannot be read (%s)" % problem)
    if not isinstance(runs, dict):
        raise ValueError("the housekeeping record is not a table of repositories")
    for repo, run in runs.items():
        if isinstance(run, dict) and run.get("trade") == stem and run.get("outcome") == "open":
            if not isinstance(run.get("deadline"), (int, float)):
                raise ValueError("the open run in %s has no deadline" % repo)
            return os.path.realpath(run.get("copy") or repo), float(run["deadline"])      # its own copy of it: v2.0.0 (part 3)
    return None
