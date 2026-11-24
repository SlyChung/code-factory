#!/usr/bin/env python3
"""v18.1 (K2): one reading of an import line, and it accepts the same file spelled another way.

Claude Code's documentation (https://code.claude.com/docs/en/memory, "Import additional files"): "Both relative and
absolute paths are allowed. Relative paths resolve relative to the file containing the import, not the working
directory." Its examples import `@~/...` from the home directory. A path ends at the first space unless the space is
escaped with a backslash; a quoted path is not imported.

A `first_line` check whose expect is an import passes when the file's first line is an import that resolves to the
same real file; anything else fails as before; a `first_line` whose expect is not an import stays exact.

    python3 -m unittest discover -s bin/tests -p 'test_v18_1_import_line.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks")]

import fleetkit  # noqa: E402


class ImportLine(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="import-line-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        os.makedirs(os.path.join(self.root, "vault", "_roots"))
        os.makedirs(os.path.join(self.root, "builders"))
        for stem in ("builders", "readers"):
            with open(os.path.join(self.root, "vault", "_roots", stem + ".md"), "w") as h:
                h.write("# %s\n" % stem)
        self.page = os.path.join(self.root, "vault", "_roots", "builders.md")
        self.claude = os.path.join(self.root, "builders", "CLAUDE.md")

    def check(self, first_line, expect=None):
        with open(self.claude, "w") as h:
            h.write(first_line + "\n\nThe builders' notes.\n")
        return fleetkit.read_back({"path": self.claude, "check": "first_line",
                                   "expect": expect if expect is not None else "@" + self.page})

    def test_a_relative_import_of_the_same_file_passes(self):
        self.assertIsNone(self.check("@../vault/_roots/builders.md"))

    def test_a_relative_import_of_a_neighbour_fails(self):
        self.assertIsNotNone(self.check("@../vault/_roots/readers.md"))

    def test_the_absolute_import_passes(self):
        self.assertIsNone(self.check("@" + self.page))

    def test_a_link_to_the_same_file_passes(self):
        link = os.path.join(self.root, "roots-link")
        os.symlink(os.path.join(self.root, "vault", "_roots"), link)
        self.assertIsNone(self.check("@%s/builders.md" % link))

    def test_an_import_that_does_not_resolve_fails(self):
        self.assertIsNotNone(self.check("@../vault/_roots/gone.md"))

    def test_a_first_line_of_prose_fails(self):
        self.assertIsNotNone(self.check("The builders' rules are in the vault."))

    def test_a_quoted_path_is_not_an_import(self):
        self.assertIsNotNone(self.check('@"../vault/_roots/builders.md"'))

    def test_a_non_import_expect_stays_exact(self):
        self.assertIsNone(self.check("# builders", expect="# builders"))
        self.assertIsNotNone(self.check("#  builders", expect="# builders"))

    def test_one_reading_the_kit_s_writers_and_the_fence_use_the_same_function(self):
        import importline
        import fleetagent
        self.assertIs(fleetkit.importline, importline)
        self.assertIs(fleetagent.importline, importline)
        with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "write_fence", "hook.py")) as h:
            self.assertIn("importline", h.read())


if __name__ == "__main__":
    unittest.main()
