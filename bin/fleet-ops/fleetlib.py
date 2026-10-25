"""Shared helpers for fleet-apply, fleet-repo-new and fleet-env-promote (WO-160). Standard library only.

fleet-seal does NOT import this file: it runs as root, and a root process must not import code from a
directory an agent can write to. It carries its own copy of the run-log writer (test_fleet_seal checks
that the two write the same line shape).

Run log, one line per run, tab separated, UTC:
    <time>\t<script>\t<arguments as a JSON list>\t<repo commit or ->\t<ok | refused: reason | error: reason>
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

EXIT_OK, EXIT_ERROR, EXIT_REFUSED = 0, 1, 2
LOG_RELATIVE = os.path.join("data", "primary", "fleet-ops", "fleet-ops.log")
REGISTRY_RELATIVE = os.path.join("orchestrator", "work", "fleet-ops", "registry.json")
SYSTEM_PYTHON = "/usr/bin/python3"
# Fleet Naming: a repository directory is a stem, lowercase letters, digits and underscores.
STEM = re.compile(r"[a-z][a-z0-9_]{0,63}")


class Refused(Exception):
    """A check said no. Nothing was changed. Exit 2."""


class Failed(Exception):
    """Something broke while doing the work. Exit 1."""


def home():
    return os.path.expanduser("~")


def eliot_root():
    """The ELIOT root, resolved at run time. FLEET_ROOT is for tests and for a moved checkout."""
    return os.path.abspath(os.environ.get("FLEET_ROOT") or os.path.join(home(), "Documents", "Projects", "ELIOT"))


def log_path():
    return os.path.join(eliot_root(), LOG_RELATIVE)


def sanitize(text, limit=300):
    return re.sub(r"\s+", " ", str(text)).strip()[:limit]


def log_line(script, args, commit, status):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return "\t".join([stamp, script, json.dumps(list(args)), commit or "-", sanitize(status)]) + "\n"


def log_check():
    """Open the run log for append (creating it) before any work; raises OSError when that cannot be done."""
    path = log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n"):
        pass


def log_append(script, args, commit, status):
    with open(log_path(), "a", encoding="utf-8", newline="\n") as handle:
        handle.write(log_line(script, args, commit, status))


class Context:
    """What the body of a script tells the wrapper: the repo commit to log."""
    commit = None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused("usage: " + message)


def run_script(script, argv, body):
    """Run body(argv, ctx) with the guards every fleet script shares. Returns the exit code.

    CLAUDECODE set -> refused before anything else. The run log is checked writable before any work and
    appended once at the end: ok, refused or error.
    """
    ctx = Context()
    if "CLAUDECODE" in os.environ:
        reason = "CLAUDECODE is set: this runs only from the owner's own shell"
        print("%s: refused: %s" % (script, reason), file=sys.stderr)
        try:
            log_check()
            log_append(script, argv, None, "refused: " + reason)
        except OSError:
            pass
        return EXIT_REFUSED
    try:
        log_check()
    except OSError as error:
        print("%s: error: the run log %s cannot be appended to (%s); nothing was done" % (script, log_path(), error), file=sys.stderr)
        return EXIT_ERROR
    try:
        body(argv, ctx)
        status, code = "ok", EXIT_OK
    except Refused as refusal:
        print("%s: refused: %s" % (script, refusal), file=sys.stderr)
        status, code = "refused: %s" % (getattr(refusal, "log_reason", None) or refusal), EXIT_REFUSED
    except Failed as failure:
        print("%s: error: %s" % (script, failure), file=sys.stderr)
        status, code = "error: %s" % failure, EXIT_ERROR
    except Exception as unexpected:  # a bug is an error, never a silent pass
        print("%s: error: %s: %s" % (script, type(unexpected).__name__, unexpected), file=sys.stderr)
        status, code = "error: %s: %s" % (type(unexpected).__name__, unexpected), EXIT_ERROR
    try:
        log_append(script, argv, ctx.commit, status)
    except OSError as error:
        print("%s: error: could not append to the run log (%s)" % (script, error), file=sys.stderr)
        code = EXIT_ERROR if code == EXIT_OK else code
    return code


def refuse(message, log_reason=None):
    error = Refused(message)
    error.log_reason = log_reason
    raise error


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_registry():
    path = os.path.join(eliot_root(), REGISTRY_RELATIVE)
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as error:
        raise Failed("registry %s unreadable: %s" % (path, error))


def sh(cmd, cwd=None, input_text=None, env=None):
    """Run a command and capture its output. Never a shell."""
    return subprocess.run(cmd, cwd=cwd, input=input_text, capture_output=True, text=True, env=env)


def git(repo, *args):
    return sh(["git", "-C", repo] + list(args))
