"""v19.7: the release's CHANGELOG entry says what the code does, and its manifest.

The entry's "Rules no hook enforces yet" says how far the console holds a run's exit status (R1413, R1659), and the
entry's counts are the signed table's.

    python3 tests/run_detached.py python3 -m unittest discover -s tests -p 'test_v19_7_release.py'
"""
import os
import re
import sys
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"


def entry():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    return text.split("\n## v19.7\n", 1)[1].split("\n## v19.6\n", 1)[0] if "\n## v19.7\n" in text else ""


def manifest():
    with open(REPO / "upgrades" / "v19.7.toml", "rb") as h:
        return tomllib.load(h)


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


# The enforcement review, finding 4: what each type's upgrade note and the CHANGELOG's "What each agent will notice" must
# say. C2 and C18: an import that does not resolve is a letter to `issues` (the millwright's stays the owner's: `issues`
# is its own mailbox, C2). C76 with C12: no letter is edited or deleted, the agent's own included. C75: the millwright's
# two letters to the owner. C77, C39 and A3 (through method/vault-workers.md too): the vault.
IMPORT = r"does not resolve, is a letter to `issues`"
LETTERS = r"no letter is edited or deleted, (?:your|its) own included"
NOTICE = {
    "inspector": (IMPORT, LETTERS),
    "planner": (IMPORT, LETTERS),
    "trade": (IMPORT, LETTERS),
    "millwright": (LETTERS, r"two letters to the owner, the install report and the morning summary of `issues`"),
    "vault": (IMPORT, LETTERS, r"retiring a broadcast or a mailbox is the owner's",
              r"a design session sends (?:you|it) its gaps(?:,)? and (?:you|it) files? them",
              r"no subagent re-checks what (?:it|you) wrote or ruled \((?:its|your) charter and `method/vault-workers\.md`"),
}


class TheNotes(unittest.TestCase):
    def test_each_type_s_upgrade_note_says_what_it_will_meet(self):
        what = {c["agents"][len("type:"):]: c["what"] for c in manifest()["change"] if c["path"] == "{dir}/CLAUDE.md"}
        self.assertEqual(sorted(what), sorted(NOTICE))
        for kind, clauses in NOTICE.items():
            for clause in clauses:
                with self.subTest(type=kind, clause=clause):
                    self.assertRegex(what[kind], clause)

    def test_what_each_agent_will_notice_says_the_same(self):
        notice = part("What each agent will notice")
        for kind, clauses in NOTICE.items():
            line = re.search(r"- \*\*%s:\*\* (.*?)(?= - \*\*|$)" % kind.capitalize(), notice)
            self.assertIsNotNone(line, kind)
            for clause in clauses:
                with self.subTest(type=kind, clause=clause):
                    self.assertRegex(line.group(1), clause)
        self.assertNotRegex(re.search(r"- \*\*Millwright:\*\* (.*?)(?= - \*\*|$)", notice).group(1), IMPORT)


if __name__ == "__main__":
    unittest.main()
