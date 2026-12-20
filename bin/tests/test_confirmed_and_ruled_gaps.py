#!/usr/bin/env python3
"""A confirmed decision may be linked from an interface page; a gap a design session's own ruling names is closed.
The first factory's repair p5 (2026-12-20), carried by v22 (K5).

    python3 -m unittest discover -s bin/tests -p 'test_confirmed_and_ruled_gaps.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import provisional  # noqa: E402
import test_v19_3_vault_spec as S  # noqa: E402


def linked_findings(state):
    d = {"title": "D-0001 A", "rel": "Decisions/D-0001 A.md", "provisional": state, "by": "vault", "by_default": True,
         "confirm_by": "claude_design", "made": 1.0, "answered": 2.0, "answered_by": "claude_design",
         "overturned_by": None, "questions": ["Q"]}
    got = {"decisions": {d["title"]: d}, "questions": {"Q": {"title": "Q", "default": "x", "undo": "y"}}}
    return [t for _, _, t in provisional.problems(got, {d["title"]: "Store"}, True) if "interface page" in t]


class Linked(unittest.TestCase):
    def test_only_an_unanswered_one_is_refused(self):
        self.assertEqual(len(linked_findings("true")), 1)
        self.assertEqual(linked_findings("confirmed"), [])


class Ruled(S.VaultSpec):
    def test_a_design_session_s_ruling_closes_its_gap(self):
        import factory_config
        import resolutions
        gid = self.gap()
        self.apply(S.gap_letter(S.two_sections()))
        os.makedirs(os.path.join(self.vault, "Decisions"), exist_ok=True)
        with open(os.path.join(self.vault, "Decisions", "D-0008 Ruled.md"), "w") as h:
            h.write("---\nby: claude_design\ngap: %s\n---\n\n# D-0008 Ruled\n" % gid)
        opened, closed = resolutions.entries(factory_config.load(self.toml))
        self.assertFalse([x for x in opened if x.startswith("- %s " % gid)], opened)
        self.assertIn("[[D-0008 Ruled]] · ruled by claude_design", "\n".join(closed))


if __name__ == "__main__":
    unittest.main()
