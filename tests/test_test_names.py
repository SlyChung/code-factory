#!/usr/bin/env python3
"""No two test modules share a name across the suites that run in one process with each other's folders on sys.path:
monitor/tests/test_v19_2_order_costs.py puts bin/tests first on the path, so a monitor module named as one in bin/tests
is imported from bin/tests and the monitor suite stops at discovery (found in v19.6). Names older than v19.6 that
already collide import the same way today and are listed, so a new one is caught.

    python3 -m unittest tests.test_test_names
"""
import os
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOWN = {"test_v17_9_compactions.py", "test_v18_4_unblock.py", "test_v18_5_provisional.py"}


def names(folder):
    return {n for n in os.listdir(os.path.join(KIT, folder)) if n.startswith("test_") and n.endswith(".py")}


class Names(unittest.TestCase):
    def test_no_monitor_test_shares_a_name_with_a_bin_test(self):
        self.assertEqual(sorted((names("bin/tests") & names("monitor/tests")) - KNOWN), [])


if __name__ == "__main__":
    unittest.main()
