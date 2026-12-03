"""v19.2 addendum (A6): `monitor.ledger_minute_bound`, the most one session adds to the ledger in a minute (the four kinds
of token together). A whole number of tokens, 1 or more; 50,000,000 when unset. Anything else is refused by name.

    python3 -m unittest discover -s tests -p 'test_v19_2_ledger_settings.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "hooks"))
sys.path.insert(0, os.path.join(REPO, "tests"))
import factory_config  # noqa: E402
from test_factory_mcp_settings import BASE  # noqa: E402


class MinuteBound(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="ledger-bound-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def load(self, extra=""):
        path = os.path.join(self.tmp, "factory.toml")
        with open(path, "w") as h:
            h.write(BASE.format(root=self.tmp) + extra)
        return factory_config.load(path)

    def test_the_default(self):
        self.assertEqual(self.load().monitor["ledger_minute_bound"], 50000000)

    def test_a_whole_number_is_taken(self):
        self.assertEqual(self.load("\n[monitor]\nledger_minute_bound = 20000000\n").monitor["ledger_minute_bound"], 20000000)

    def test_anything_else_is_refused_by_name(self):
        for bad in ('"x"', "0", "1.5", "-3", "true"):
            with self.subTest(bad=bad):
                with self.assertRaises(factory_config.ConfigError) as e:
                    self.load("\n[monitor]\nledger_minute_bound = %s\n" % bad)
                self.assertIn("monitor.ledger_minute_bound", str(e.exception))

    def test_it_is_documented(self):
        with open(os.path.join(REPO, "docs", "build", "factory.toml.md")) as h:
            self.assertIn("`ledger_minute_bound`", h.read())


if __name__ == "__main__":
    unittest.main()
