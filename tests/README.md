# tests

Tests for the hooks and commands, the secret scan, and a deny-list check run in CI on every pull request.

The owner's commands refuse a caller with a Claude Code process of any user among its parents. From inside a Claude Code
session, run a suite out of that session's process tree, or every test that runs an owner's command is refused:

    python3 tests/run_detached.py python3 -m unittest discover -s tests
    python3 tests/run_detached.py python3 -m unittest discover -s bin/tests

`bin/tests` is a suite of its own (v20.1): `tests/` no longer gathers it, so a full run (`python3 run_tests.py`) runs each
of its tests once. One suite still runs twice in a full run: the fence's, by its own command and again from
`tests/test_hooks.py`, the one kit test file that runs another suite.
