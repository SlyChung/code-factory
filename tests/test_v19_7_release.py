"""v19.7: the release's CHANGELOG entry says what the code does, and its manifest.

The entry's "Rules no hook enforces yet" says how far the console holds a run's exit status (R1413, R1659), and the
entry's counts are the signed table's.

    python3 tests/run_detached.py python3 -m unittest discover -s tests -p 'test_v19_7_release.py'
"""
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"


def entry():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    return text.split("\n## v19.7\n", 1)[1].split("\n## v19.6\n", 1)[0] if "\n## v19.7\n" in text else ""


def part(heading):
    """The entry's section under `### heading`, as one line."""
    body = entry().split("\n### %s\n" % heading, 1)
    return " ".join(body[1].split("\n### ", 1)[0].split()) if len(body) == 2 else ""


class TheEntry(unittest.TestCase):
    def test_a_run_s_exit_status_is_said_to_be_held_only_for_a_literal_one_on_the_last_line(self):
        """The enforcement review, finding 1: R1413 and R1659 left the words as signed, and the console refuses only
        a literal `$?` (or `${?}`) on a block's last line; the entry says so and names a stronger check for later."""
        rest = part("Rules no hook enforces yet")
        for needle in ("R1413", "R1659", "`$?`", "`${?}`", "last line", "`rc=$?`", "`echo \"exit=$rc\"`",
                       "`bin/fleetruns.py`", "For a later brief:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, rest)
        sys.path.insert(0, str(BIN))
        import fleetruns
        self.assertIsNotNone(fleetruns.EXIT_REPORT_RE.search('echo "exit=$?"'))
        self.assertIsNotNone(fleetruns.EXIT_REPORT_RE.search('echo "${?}"'))
        self.assertIsNone(fleetruns.EXIT_REPORT_RE.search('echo "exit=$rc"'), "the entry says this passes")


if __name__ == "__main__":
    unittest.main()
