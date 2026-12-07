#!/usr/bin/env python3
"""v17.4 (K1): the kit writes the factory's facts on every agent's page, and the whole of the millwright's.

An overlay's "This factory" table sits between two marker lines (hooks/overlay_block.py), rendered from factory.toml and
the installed release by the owner's commands only. The millwright's block names `issues` as its mailbox and its lane as
the write fence gives it; its page carries nothing of the project's. A page from before this release gets its markers
once, around its table, the rest byte for byte; a page whose table can't be found is reported. verify and check report a
page whose block differs from what the kit would render, and a page with none.

    python3 -m unittest discover -s bin/tests -p 'test_overlay_block.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]

import factory_config  # noqa: E402
import fleetagent  # noqa: E402
import overlay_block as ob  # noqa: E402

CONFIG = """[project]
name = "Toyworks"
root = "{root}"
kit_release = "{release}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.boss]
type = "planner"
dir = "boss"

[agents.builders]
type = "trade"
dir = "builders"

[agents.wright]
type = "millwright"
dir = "kit"
"""

# a page written by `factory new` before v17.4: no markers, the project's text below its table
OLD_PAGE = """@{kit}/agents/trade/charter.md

# builders: in Toyworks

**The kit's charter above is your rules for being a trade. This page adds what is true in this factory.**
Where this page and the charter disagree, follow this page, and send one letter to the factory's `issues`
mailbox naming both lines.

## This factory

| | |
| --- | --- |
| **You** | `builders`, a trade. Your directory: `{root}/builders`. The write fence decides your lane |
| **Owner** | Owner. Mailbox: `{root}/correspondence/owner/` |
| **Mail** | `{root}/correspondence/`. Yours: `{root}/correspondence/builders/` |
| **Kit** | `{kit}`, release v12. Shared rules: `{kit}/method/how-the-factory-works.md` |
| **Project rules** | `{root}/vault/` |
| **What you may do unasked** | `{root}/vault/` |

## What you own

The clock and its store: every repository under `builders/`. Nothing else.

## The contracts that bind your work

- Every tick is written once.
"""


class Pages(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="overlay-block-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.release("v17.4")

    def release(self, r):
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, release=r))

    def config(self):
        return factory_config.load(self.toml)

    def page(self, stem):
        return os.path.join(self.config().roots, stem + ".md")

    def write(self, stem, text):
        os.makedirs(os.path.dirname(self.page(stem)), exist_ok=True)
        with open(self.page(stem), "w") as h:
            h.write(text)

    def read(self, stem):
        with open(self.page(stem)) as h:
            return h.read()

    def old(self):
        return OLD_PAGE.format(kit=fleetagent.KIT, root=self.root)

    # -- the block a millwright gets
    def test_the_millwright_s_mailbox_is_issues_and_its_lane_is_the_fence_s(self):
        cfg = self.config()
        block = fleetagent.render_block(cfg, "wright")
        self.assertIn("Yours: `%s/issues/`" % cfg.correspondence, block)
        self.assertNotIn("%s/wright/" % cfg.correspondence, block)
        lane = next(l for l in block.split("\n") if l.startswith("| **Your lane**"))
        for part in ("`%s/kit`" % self.root, "`%s/issues/`" % cfg.correspondence, cfg.at_root(cfg.ops["update_window"]),
                     "`CLAUDE.md` below its first import line", "`%s/builders`" % self.root):
            self.assertIn(part, lane)
        self.assertTrue(block.startswith(ob.BEGIN) and block.endswith(ob.END))

    def test_the_lane_line_is_the_fence_s_own_rendering(self):
        sys.path.insert(0, os.path.join(KIT, "hooks", "write_fence"))
        import importlib
        hook = importlib.import_module("hook")
        cfg = self.config()
        self.assertIn(hook.lane_text(cfg, "wright"), fleetagent.render_block(cfg, "wright"))

    def test_the_millwright_s_page_carries_nothing_of_the_project_s(self):
        text = fleetagent.render_page(self.config(), "wright")
        self.assertNotIn("_(The project's text", text)
        self.assertNotIn("The contracts that bind your work", text)
        self.assertEqual(ob.block_of(text), fleetagent.render_block(self.config(), "wright"))

    # -- a trade's block
    def test_a_trade_s_block_changes_only_with_the_release(self):
        before = fleetagent.render_block(self.config(), "builders")
        self.release("v17.5")
        after = fleetagent.render_block(self.config(), "builders")
        diff = [(a, b) for a, b in zip(before.split("\n"), after.split("\n")) if a != b]
        self.assertEqual(len(before.split("\n")), len(after.split("\n")))
        self.assertEqual(len(diff), 1, diff)
        self.assertIn("release v17.4", diff[0][0])
        self.assertIn("release v17.5", diff[0][1])
        self.assertIn("Yours: `%s/builders/`" % self.config().correspondence, before)

    # -- pages written before this release
    def test_markers_are_added_once_around_the_old_table_and_the_rest_is_byte_for_byte(self):
        self.write("builders", self.old())
        got = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=True))
        self.assertEqual(got["builders"], "marked")
        text = self.read("builders")
        old_lines, new_lines = self.old().split("\n"), text.split("\n")
        begin, end = ob.find(text)
        table = ob.table_span(self.old())
        self.assertEqual(new_lines[:begin], old_lines[:table[0]], "above the table, byte for byte")
        self.assertEqual(new_lines[end + 1:], old_lines[table[1] + 1:], "below it, byte for byte (the project's text)")
        self.assertEqual(ob.block_of(text), fleetagent.render_block(self.config(), "builders"))
        again = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=True))
        self.assertEqual(again["builders"], "unchanged")
        self.assertEqual(self.read("builders"), text, "once: a second run changes nothing")

    def test_a_page_whose_table_cannot_be_found_is_reported_and_left_alone(self):
        text = self.old().replace("## This factory", "## Somewhere else")
        self.write("builders", text)
        got = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=True))
        self.assertEqual(got["builders"], "no table")
        self.assertEqual(self.read("builders"), text)

    def test_a_dry_run_writes_nothing(self):
        self.write("builders", self.old())
        got = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=False))
        self.assertEqual(got["builders"], "marked")
        self.assertEqual(self.read("builders"), self.old())

    def test_a_new_release_re_renders_the_block_and_nothing_else(self):
        self.write("builders", self.old())
        fleetagent.render_pages(self.config(), apply=True)
        first = self.read("builders")
        self.release("v17.5")
        got = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=True))
        self.assertEqual(got["builders"], "written")
        second = self.read("builders")
        self.assertEqual(second.replace("release v17.5", "release v17.4"), first)

    def test_the_millwright_s_page_is_rendered_whole(self):
        self.write("wright", self.old().replace("builders", "wright") + "\nThe vault's note on the millwright.\n")
        got = dict((s, o) for s, _, o in fleetagent.render_pages(self.config(), apply=True))
        self.assertEqual(got["wright"], "written")
        self.assertEqual(self.read("wright"), fleetagent.render_page(self.config(), "wright"))

    def test_factory_new_writes_the_block(self):
        cfg = self.config()
        text = fleetagent.fill_text(fleetagent.overlay_template("trade"),
                                    fleetagent.values_for(cfg, "builders", "trade", cfg.at_root("builders"), "sonnet", 150000))
        self.assertEqual(ob.block_of(text), fleetagent.render_block(cfg, "builders"))

    # -- verify's and check's findings
    def test_findings_a_page_with_no_block_and_one_that_differs(self):
        self.write("builders", self.old())
        self.write("keeper", self.old().replace("builders", "keeper"))
        fleetagent.render_pages(self.config(), apply=True)
        self.write("keeper", self.read("keeper").replace("release v17.4", "release v99"))
        self.write("boss", self.old().replace("builders", "boss"))     # v19.3 (K1): boss is the planner
        found = {(s, what) for s, _, what in fleetagent.block_findings(self.config())}
        self.assertIn(("keeper", "differs"), found)
        self.assertIn(("boss", "no block"), found)
        self.assertNotIn("builders", {s for s, _ in found})


if __name__ == "__main__":
    unittest.main()
