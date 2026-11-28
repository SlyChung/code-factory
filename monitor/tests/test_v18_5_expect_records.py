"""v18.5 (K3): a run that exited 0 without its expectation counts as failed on Efficiency too (read_runs)."""
import os
import shutil
import tempfile
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import efficiency_records


class Records(unittest.TestCase):
    def test_expectation_not_met_is_a_failed_run(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        h = os.path.join(d, "handled")
        os.makedirs(h)
        rid = "2026-11-09-pipeworks-clock-t5-a-proof"
        with open(os.path.join(h, rid + ".md"), "w") as f:
            f.write("---\ntask: clock-t5\nfrom: pipeworks\nbatch: fix\n---\n")
        with open(os.path.join(h, rid + ".verdict.md"), "w") as f:
            f.write("**Verdict:** expectation not met (ran, exit 0)\n**When:** 2026-11-09T10:00:00Z\n**By:** amelia\n")
        got = efficiency_records.read_runs(d)
        self.assertEqual([r["kind"] for r in got], ["run failed"])


if __name__ == "__main__":
    unittest.main()
