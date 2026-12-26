"""Checks on testing/factory_req.py, the kit's pytest plugin for requirement-tagged tests and the pending list
(method/spec-system.md).

Each case is a real pytest session on a throwaway repository. The plugin runs in the agents' environments, so
FACTORY_PYTEST_PYTHON may name another interpreter (a Python 3.10 one, say); by default it is this one. Where that
interpreter has no pytest, every case is skipped and says so.
"""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

from test_agents import REPO

PYTHON = os.environ.get("FACTORY_PYTEST_PYTHON") or sys.executable
HAS_PYTEST = subprocess.run([PYTHON, "-c", "import pytest"], capture_output=True).returncode == 0

TESTS = '''
import pytest

@pytest.mark.req("clock-t2-r1")
def test_one():
    assert built()

@pytest.mark.req("clock-t2-r2", existing=True)
def test_two():
    assert True

def test_untagged():
    assert True

def built():
    return BUILT
'''


@unittest.skipUnless(HAS_PYTEST, "pytest is not importable by %s (CI installs it; FACTORY_PYTEST_PYTHON names another)" % PYTHON)
class FactoryReq(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="factory-req-test-")
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(os.path.join(self.repo, "tests"))
        self.write("tests/test_clock.py", TESTS + "\nBUILT = False\n")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def write(self, rel, text):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(textwrap.dedent(text))

    def pending(self, *lines):
        self.write("pending-requirements.txt", "".join(line + "\n" for line in lines))

    def run_pytest(self, *args):
        env = dict(os.environ, PYTHONPATH=os.path.join(REPO, "testing"), PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTEST_ADDOPTS", None)
        r = subprocess.run([PYTHON, "-m", "pytest", "-p", "factory_req", "-q", "-rxXs", "-p", "no:cacheprovider"] + list(args),
                           cwd=self.repo, capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def test_without_a_list_a_tagged_failing_test_fails(self):
        code, out = self.run_pytest()
        self.assertEqual(code, 1, out)
        self.assertIn("1 failed", out)

    def test_a_listed_test_that_fails_keeps_the_suite_green(self):
        self.pending("clock-t2-r1")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("1 xfailed", out)
        self.assertIn("pending: clock-t2-r1", out)

    def test_a_listed_test_that_passes_turns_the_suite_red(self):
        self.write("tests/test_clock.py", TESTS + "\nBUILT = True\n")
        self.pending("clock-t2-r1")
        code, out = self.run_pytest()
        self.assertEqual(code, 1, out)
        self.assertIn("XPASS(strict)", out)

    def test_the_code_lands_with_its_id_off_the_list(self):
        self.write("tests/test_clock.py", TESTS + "\nBUILT = True\n")
        self.pending("# nothing pending", "")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("3 passed", out)

    def test_a_listed_id_with_no_test_is_an_error(self):
        self.pending("clock-t2-r1", "clock-t9-r4")
        code, out = self.run_pytest()
        self.assertNotEqual(code, 0, out)
        self.assertIn("clock-t9-r4", out)
        self.assertIn("no test", out)

    def test_naming_paths_does_not_switch_off_the_missing_id_check(self):
        # the v10 review: `pytest .` or `pytest tests` turned the error into a note; only --req-partial does now
        self.write("tests/test_other.py", "def test_other():\n    pass\n")
        self.pending("clock-t2-r1", "clock-t9-r4")
        for args in ((".",), ("tests",), ("tests/test_other.py",), ("-p", "no:randomly", "tests")):
            with self.subTest(args=args):
                code, out = self.run_pytest(*args)
                self.assertNotEqual(code, 0, out)
                self.assertIn("clock-t9-r4", out)

    def test_a_partial_run_says_so_and_only_notes_a_missing_id(self):
        self.write("tests/test_other.py", "def test_other():\n    pass\n")
        self.pending("clock-t2-r1")
        code, out = self.run_pytest("--req-partial", "tests/test_other.py")
        self.assertEqual(code, 0, out)
        self.assertIn("not checked (a partial run, --req-partial)", out)

    def test_a_deselected_test_still_counts_as_there(self):
        self.pending("clock-t2-r1")
        code, out = self.run_pytest("-k", "not test_one")
        self.assertEqual(code, 0, out)
        self.assertNotIn("no test", out)

    WIDENED = """
        import pytest

        @pytest.mark.req("clock-t2-r1")
        def test_accepted():
            pass

        @pytest.mark.req("clock-t2-r1")
        @pytest.mark.parametrize("n", [1, 2])
        def test_new(n):
            assert BUILT

        class TestMore:
            @pytest.mark.req("clock-t2-r1")
            def test_newer(self):
                assert BUILT

        BUILT = %s
        """

    def test_a_widened_requirement_lists_only_its_new_tests(self):
        # v21.11: with the ID alone its accepted test read XPASS(strict); with it off, the new ones failed: never green
        self.write("tests/test_clock.py", self.WIDENED % False)
        self.pending("clock-t2-r1")
        self.assertEqual(self.run_pytest()[0], 1)
        line = "clock-t2-r1 tests/test_clock.py::test_new tests/test_clock.py::TestMore   # widened"
        self.pending(line)
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("1 passed, 3 xfailed", out)
        self.assertIn("1 pending", out)
        self.write("tests/test_clock.py", self.WIDENED % True)
        code, out = self.run_pytest()
        self.assertEqual(code, 1, out)
        self.assertIn("XPASS(strict)", out)

    def test_a_listed_name_with_no_test_tagged_with_the_id_is_an_error(self):
        self.write("tests/test_clock.py", self.WIDENED % False)
        for name in ("tests/test_clock.py::test_ne", "tests/test_clock.py::test_gone"):
            self.pending("clock-t2-r1 tests/test_clock.py::test_new tests/test_clock.py::TestMore " + name)
            code, out = self.run_pytest()
            self.assertNotEqual(code, 0, out)
            self.assertIn(name + " for clock-t2-r1", out)
        self.pending("clock-t2-r1 tests/test_clock.py::test_gone")
        code, out = self.run_pytest()
        self.assertNotEqual(code, 0, out)
        self.assertIn("test_gone for clock-t2-r1", out)

    def test_a_listed_case_may_hold_spaces_and_a_hash(self):
        self.write("tests/test_clock.py", """
            import pytest

            @pytest.mark.req("clock-t2-r1")
            @pytest.mark.parametrize("n", ["old", "two words", "a #1 [x]"])
            def test_tick(n):
                assert n == "old"
            """)
        self.pending("clock-t2-r1 tests/test_clock.py::test_tick[two words] tests/test_clock.py::test_tick[a #1 [x]]  # new")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("1 passed, 2 xfailed", out)
        self.pending("clock-t2-r1 tests/test_clock.py::test_tick[two words")
        code, out = self.run_pytest()
        self.assertNotEqual(code, 0, out)

    def test_a_word_after_the_id_that_names_no_test_is_an_error(self):
        self.pending("clock-t2-r1 later")
        code, out = self.run_pytest()
        self.assertNotEqual(code, 0, out)
        self.assertIn("a line names tests", out)

    def test_a_bad_or_doubled_line_is_an_error(self):
        for lines in (("Clock T2 R1",), ("clock-t2-r1", "clock-t2-r1"), ("clock-t2",)):
            with self.subTest(lines=lines):
                self.pending(*lines)
                code, out = self.run_pytest()
                self.assertNotEqual(code, 0, out)
                self.assertIn("pending-requirements.txt", out)

    def test_an_existing_requirement_cannot_be_listed(self):
        self.pending("clock-t2-r1", "clock-t2-r2")
        code, out = self.run_pytest()
        self.assertNotEqual(code, 0, out)
        self.assertIn("clock-t2-r2", out)
        self.assertIn("existing", out)

    # v16.8 (K3): pending is a property of the test, not of its requirement ID (an issues letter of 11-07, option 1)
    ADOPTION = """
import pytest

@pytest.mark.req("clock-t5-r1", existing=True)
def test_adopted_one():
    assert True

@pytest.mark.req("clock-t5-r1", existing=True)
def test_adopted_two():
    assert True

@pytest.mark.req("clock-t5-r1")
def test_new_one():
    assert BUILT

@pytest.mark.req("clock-t5-r1")
def test_new_two():
    assert BUILT
"""

    def test_an_adoption_order_collects_its_adopted_tests_pass_and_its_new_ones_xfail_strictly(self):
        self.write("tests/test_clock.py", "BUILT = False\n" + self.ADOPTION)
        self.pending("clock-t5-r1")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("2 passed", out)
        self.assertIn("2 xfailed", out)

    def test_a_new_test_that_passes_while_listed_still_fails_the_run(self):
        self.write("tests/test_clock.py", "BUILT = True\n" + self.ADOPTION)
        self.pending("clock-t5-r1")
        code, out = self.run_pytest()
        self.assertEqual(code, 1, out)
        self.assertIn("XPASS(strict)", out)

    def test_an_unlisted_id_behaves_as_before(self):
        self.write("tests/test_clock.py", "BUILT = False\n" + self.ADOPTION)
        self.pending("# nothing pending", "")
        code, out = self.run_pytest()
        self.assertEqual(code, 1, out)
        self.assertIn("2 failed", out)
        self.assertIn("2 passed", out)

    def test_a_bad_marker_is_an_error(self):
        for marker in ('@pytest.mark.req()', '@pytest.mark.req("Not An Id")', '@pytest.mark.req("clock-t3-r1", run="me")',
                       '@pytest.mark.req("clock-t3-r1", extra=1)'):
            with self.subTest(marker=marker):
                self.write("tests/test_bad.py", "import pytest\n\n%s\ndef test_bad():\n    pass\n" % marker)
                code, out = self.run_pytest()
                self.assertNotEqual(code, 0, out)
                self.assertIn("test_bad", out)

    def test_owner_run_tests_are_skipped_unless_asked(self):
        self.write("tests/test_root.py", 'import pytest\n\n@pytest.mark.req("clock-t2-r3", run="owner")\n'
                                         'def test_kills_the_store():\n    assert True\n')
        self.write("tests/test_clock.py", TESTS + "\nBUILT = True\n")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("run:: owner", out)
        self.assertIn("1 skipped", out)
        code, out = self.run_pytest("--run-owner")
        self.assertEqual(code, 0, out)
        self.assertIn("4 passed", out)

    def test_the_summary_names_every_untagged_test(self):
        self.pending("clock-t2-r1")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("requirements: 2 tagged tests, 2 IDs, 1 pending, 1 untagged", out)
        self.assertIn("untagged: tests/test_clock.py::test_untagged", out)

    def test_the_list_may_live_elsewhere(self):
        self.write("pytest.ini", "[pytest]\npending_requirements = tests/pending.txt\n")
        self.write("tests/pending.txt", "clock-t2-r1\n")
        code, out = self.run_pytest()
        self.assertEqual(code, 0, out)
        self.assertIn("1 xfailed", out)


class Generic(unittest.TestCase):
    def test_runs_on_the_agents_python(self):
        # The plugin runs in the agents' environments (Python 3.10): no tomllib, no match, no X | Y annotations.
        text = (REPO / "testing" / "factory_req.py").read_text()
        for needle in ("tomllib", "match ", " | None"):
            with self.subTest(needle=needle):
                self.assertNotIn(needle, text)
        compile(text, "factory_req.py", "exec")


if __name__ == "__main__":
    unittest.main()
