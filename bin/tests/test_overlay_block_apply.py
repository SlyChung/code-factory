#!/usr/bin/env python3
"""v17.4 (K1), the owner's commands: `factory init` writes the kit's block, `factory apply kit vN` re-renders every page's
block so the release on it is the one installed (and names each page it changed), `factory apply settings` re-renders it
when factory.toml changed, and a bare `factory check` reports a page whose block is not the kit's, or that has none.

    python3 -m unittest discover -s bin/tests -p 'test_overlay_block_apply.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit as K  # noqa: E402
import test_fleetsettings as S  # noqa: E402

sys.path.insert(0, os.path.join(K.KIT, "hooks"))
import overlay_block as ob  # noqa: E402


class ApplyKit(K.Kit):
    def test_apply_kit_re_renders_every_page_and_names_each_it_changed(self):
        old = ("# builders\n\n## This factory\n\n| | |\n| --- | --- |\n| **Kit** | `x`, release v0 |\n\n## What you own\n\n"
               "The clock.\n")
        with open(self.P("vault/_roots/builders.md"), "w") as h:
            h.write(old)
        with open(self.P("vault/_roots/readers.md"), "w") as h:
            h.write("# readers\n\nNo table here.\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        with open(self.P("vault/_roots/builders.md")) as h:
            text = h.read()
        self.assertIn("release v2.1.0.", ob.block_of(text), "the release on the page is the one installed")
        self.assertTrue(text.endswith("## What you own\n\nThe clock.\n"), "the project's text kept")
        self.assertIn("page builders:", out)
        self.assertIn("page readers: NOT placed", out)
        with open(self.P("_tools/fleet/applied.json")) as h:
            self.assertEqual(json.load(h)["pages"], ["builders"])


    def test_verify_warns_of_a_block_that_differs_and_a_page_with_none(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.do_the_changes()
        with open(self.P("vault/_roots/readers.md"), "w") as h:
            h.write("# readers\n\nNo block.\n")
        code, out = self.kit_cmd("verify")
        self.assertIn("WARN page readers", out)
        self.assertIn("no kit's block", out)


class ApplySettings(unittest.TestCase):
    # the settings tests' factory, without running their tests a second time
    setUp, env, factory, edit_toml = S.Settings.setUp, S.Settings.env, S.Settings.factory, S.Settings.edit_toml

    def page(self):
        with open(os.path.join(self.root, "vault", "_roots", "builders.md")) as h:
            return h.read()

    def test_init_writes_the_block_and_apply_settings_re_renders_it(self):
        self.assertIsNotNone(ob.block_of(self.page()), "factory init writes the block")
        self.edit_toml('name = "Owner"', 'name = "The Owner"')
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("| **Owner** | The Owner.", ob.block_of(self.page()))
        self.assertIn("page builders:", out)

    def test_a_bare_check_reports_a_block_that_differs_and_a_page_with_none(self):
        code, out = self.factory("check")
        self.assertEqual(code, 0, out)
        path = os.path.join(self.root, "vault", "_roots", "builders.md")
        edited = self.page().replace("| **Owner** | Owner.", "| **Owner** | Someone else.")
        with open(path, "w") as h:
            h.write(edited)
        code, out = self.factory("check")
        self.assertEqual(code, 1, out)
        self.assertIn("page.differs: %s (builders)" % path, out)
        with open(path, "w") as h:
            h.write("# builders\n\nNo block.\n")
        code, out = self.factory("check")
        self.assertIn("page.no-block: %s (builders)" % path, out)
        code, out = self.factory("check", "mail")
        self.assertEqual(code, 0, "`factory check mail` reads the mail folder only: %s" % out)


if __name__ == "__main__":
    unittest.main()
