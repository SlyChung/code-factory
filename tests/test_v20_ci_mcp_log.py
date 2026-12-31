"""V20 review (package 19) M-1: CI runs the MCP server's real-server tests (tests/test_v20_mcp_log.py) on one Python.

The tests job installs the mcp version factory_mcp/README.md pins, on Python 3.12 only, runs test_v20_mcp_log
verbosely and fails when the run fails or its output says "skipped". The step is read from .github/workflows/ci.yml as
plain text (the kit reads no YAML), and its `run:` block is run against a stand-in `python` that answers as told.

    python3 -m unittest discover -s tests -p 'test_v20_ci_mcp_log.py'
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CI = os.path.join(REPO, ".github", "workflows", "ci.yml")
README = os.path.join(REPO, "factory_mcp", "README.md")
ONE_PYTHON = "3.12"

# A stand-in for `python`: pip succeeds and is noted; anything else prints $FAKE_OUT and exits $FAKE_RC.
FAKE_PYTHON = """#!/bin/sh
if [ "$2" = pip ]; then echo "$*" >> "$FAKE_LOG"; exit 0; fi
echo "$*" >> "$FAKE_LOG"
printf '%s\\n' "$FAKE_OUT"
exit "$FAKE_RC"
"""


def pinned():
    """-> the one `mcp==<version>` the README's Tests section names."""
    with open(README, encoding="utf-8") as h:
        text = h.read()
    section = text[text.index("\n## Tests\n"):]
    nxt = section.find("\n## ", 5)
    found = re.findall(r"`mcp==([0-9][\w.]*)`", section[:nxt if nxt != -1 else len(section)])
    return found


def tests_job():
    with open(CI, encoding="utf-8") as h:
        text = h.read()
    return re.search(r"^  tests:\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)", text, re.S | re.M).group(1)


def steps(job):
    """-> each step of a job as its own text, from its `- name:` line to the next."""
    return ["      - " + s for s in re.split(r"^      - ", job, flags=re.M)[1:]]


def the_step():
    """-> (the step's text, its run block dedented) for the step that runs test_v20_mcp_log."""
    found = [s for s in steps(tests_job()) if "tests.test_v20_mcp_log" in s]     # v20.1: by the name it runs
    if len(found) != 1:
        raise AssertionError("one step in the tests job runs test_v20_mcp_log; found %d" % len(found))
    block = re.search(r"run: \|\n((?:          .*\n|\s*\n)+)", found[0] + "\n").group(1)
    return found[0], "\n".join(line[10:] for line in block.splitlines())


class ThePin(unittest.TestCase):
    def test_the_readme_pins_one_mcp_version(self):
        self.assertEqual(len(pinned()), 1, "factory_mcp/README.md's Tests section names one `mcp==<version>`")


class TheStep(unittest.TestCase):
    def test_for_one_python_installing_the_pinned_version(self):
        job = tests_job()
        matrix = re.search(r"matrix:\n\s+python: \[(.*?)\]", job).group(1)
        self.assertIn('"%s"' % ONE_PYTHON, matrix)
        text, run = the_step()
        self.assertRegex(text, r"\n        if: \$?\{?\{? ?matrix\.python == '%s' ?\}?\}?\n" % re.escape(ONE_PYTHON),
                         "the step runs for Python %s only" % ONE_PYTHON)
        self.assertEqual(pinned()[:1], re.findall(r'python -m pip install "mcp==([0-9][\w.]*)"', run),
                         "it installs exactly the README's pinned version")
        self.assertRegex(run, r"python -m unittest -v tests\.test_v20_mcp_log\b", "verbosely, by name")


class EveryTestThatNeedsMcp(unittest.TestCase):
    """v2.0.0: a test that skips without the mcp package is allowed to in the run that has none, and runs in the step that has it."""

    def test_is_run_where_the_package_is(self):
        with open(CI, encoding="utf-8") as h:
            text = h.read()
        found = []
        for folder in ("tests", "bin/tests"):
            for name in sorted(os.listdir(os.path.join(REPO, folder))):
                if name.startswith("test_") and name.endswith(".py") and name != os.path.basename(__file__):
                    with open(os.path.join(REPO, folder, name), encoding="utf-8") as h:
                        if re.search(r"the `?mcp`? package (?:\(with uvicorn\) )?is not installed", h.read()):
                            found.append(name[:-3])
        self.assertEqual(len(found), 3, found)
        for job in ("quick", "tests"):
            part = re.search(r"^  %s:\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)" % job, text, re.S | re.M).group(1)
            step = [s for s in steps(part) if "pip install \"mcp==" in s]
            for name in found:
                with self.subTest(job=job, test=name):
                    self.assertRegex(part, r'--allow-skip "%s\.[^"]*=no mcp in this step' % name)
                    self.assertRegex(step[0], r"unittest [^\n]*\b%s\b" % name)


class TheStepFails(unittest.TestCase):
    """Its run block, run as GitHub runs one (bash -eo pipefail), with a stand-in `python` first on PATH."""

    def run_block(self, out, rc):
        tmp = tempfile.mkdtemp(prefix="ci-mcp-log-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        fake = os.path.join(tmp, "bin")
        os.makedirs(fake)
        with open(os.path.join(fake, "python"), "w") as h:
            h.write(FAKE_PYTHON)
        os.chmod(os.path.join(fake, "python"), 0o755)
        log = os.path.join(tmp, "calls.log")
        env = dict(os.environ, PATH=fake + os.pathsep + os.environ.get("PATH", ""), RUNNER_TEMP=tmp,
                   FAKE_LOG=log, FAKE_OUT=out, FAKE_RC=str(rc))
        got = subprocess.run(["bash", "-eo", "pipefail", "-c", the_step()[1]], cwd=tmp, env=env,
                             capture_output=True, text=True, timeout=60)
        with open(log) as h:
            calls = h.read()
        return got, calls

    def test_green_when_the_run_passes_and_nothing_is_skipped(self):
        got, calls = self.run_block("test_a ... ok\n\nRan 12 tests\n\nOK", 0)
        self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
        self.assertIn("-m pip install mcp==%s" % pinned()[0], calls)
        self.assertIn("Ran 12 tests", got.stdout, "the run's output is shown")

    def test_red_when_the_output_says_skipped(self):
        got, _ = self.run_block("test_a ... skipped 'the mcp package is not installed'\n\nOK (skipped=7)", 0)
        self.assertNotEqual(got.returncode, 0)

    def test_red_when_the_run_fails(self):
        got, _ = self.run_block("test_a ... FAIL\n\nFAILED (failures=1)", 1)
        self.assertNotEqual(got.returncode, 0)


if __name__ == "__main__":
    unittest.main()
