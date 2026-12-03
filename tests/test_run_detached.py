"""tests/run_detached.py runs a suite out of the caller's process tree (the third review of #43, item 3): the command's
parents do not include the caller, its output is the caller's and its exit code passes through.

    python3 -m unittest discover -s tests -p test_run_detached.py
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "run_detached.py")

PARENTS = """
import os, sys
p, seen = os.getppid(), []
while p > 0 and len(seen) < 64:
    seen.append(p)
    with open("/proc/%d/stat" % p) as h:
        t = h.read()
    p = int(t[t.rindex(")") + 2:].split()[1])
print(" ".join(map(str, seen)))
sys.exit(int(sys.argv[1]))
"""


@unittest.skipUnless(os.path.isdir("/proc/self"), "reads the parents from /proc")
class Detached(unittest.TestCase):
    def test_the_caller_is_not_among_the_command_s_parents(self):
        r = subprocess.run([sys.executable, RUN, sys.executable, "-c", PARENTS, "0"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        parents = [int(p) for p in r.stdout.split()]
        self.assertTrue(parents)
        self.assertNotIn(os.getpid(), parents)

    def test_the_exit_code_passes_through(self):
        r = subprocess.run([sys.executable, RUN, sys.executable, "-c", PARENTS, "3"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)

    def test_no_command_is_its_usage(self):
        r = subprocess.run([sys.executable, RUN], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr)


if __name__ == "__main__":
    unittest.main()
