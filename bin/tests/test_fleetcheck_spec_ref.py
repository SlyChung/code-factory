"""A requirement's `spec:: ^<id>` line is a reference, not a second block ID."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_fleetcheck as base  # noqa: E402


class SpecReference(base.Vault):
    def test_a_spec_reference_line_is_not_a_block_id(self):
        with open(self.P("Glossary.md")) as h:
            text = h.read()
        self.write("Glossary.md", text + "\n- A requirement.\n  spec:: ^clock-purpose\n")
        got = self.failures()
        self.assertFalse([f for f in got if f["rule"] == "block.duplicate"], got)
