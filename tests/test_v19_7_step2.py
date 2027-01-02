#!/usr/bin/env python3
"""v19.7, step 2: the charters, method pages and protocol rewritten from the owner's signed table only.

The owner signed on pull request 50, 2026-12-10, in a comment signed.sha256 quotes word for word with its link: "signed
as defaulted, table.md at fc8fca9, sha256 c2d61bf0..." (OWNER_LINE has it whole). The commit and the hash are recorded
in docs/build/v19.7/signed.sha256 (rulings of 2026-12-10, ruling 3), and this test
reads table.md at that commit, so a row reworded afterwards fails here, at the same length or not. The one edit step 2
makes to table.md is ruling 2's sentence in its header, made after the hash was recorded: the working table less that
sentence must hash to the signed value. Where the history is not here (a shallow checkout, or one git refuses), the
tests that read the signed commit or the base skip and say why; CI's history job runs them.

Then the table's outcomes, file by file: every signed row is where the table says; a "to code" rule is said nowhere
in agents/, method/ or mail/, and a test names the code refusing it; a refused row's words are unchanged; each file's
words are the table's "As marked", with what a stopped row keeps and without what a stopped reason would add, and
every capped file is strictly under its cap; and no path or command those folders name is missing. A row step 2 could
not apply as written, or that alone takes a file past a limit a test of the kit holds it to, was in STOPPED, with what
applying it would leave; the owner ruled on each on 2026-12-11 (RULED), and only label rows a correction took stay
stopped.

Step 1's guard (tests/test_v19_7_step1.py) is turned into step 2's here: the three folders were held to the hash
each file had when step 1 began (docs/build/v19.7/frozen.sha256); now a file differs from that record only where a
signed row was applied to it, or it is agents/README.md (C7) or a skill rendered from a changed page, and the record is
still the base's tree.

    python3 -m unittest discover -s tests -p test_v19_7_step2.py
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v19_7_table as T  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V197 = os.path.join(KIT, "docs", "build", "v19.7")
TABLE = os.path.join(V197, "table.md")
SIGNED = os.path.join(V197, "signed.sha256")
AMENDMENT = os.path.join(V197, "amendment-1.md")
AMENDMENT_RECORD = os.path.join(V197, "amendment-1.sha256")

# The owner's signing comment, word for word in its two values; a reviewer checks these against the comment.
OWNER_SIGNED = ("fc8fca9", "c2d61bf054e5231df02c705ae36e688c418a364a6aeaf8fa544792ec150cbad8")

# Ruling 2: the one sentence step 2 adds to table.md's header, after the hash is recorded.
RULING_2 = ("\n\nA cap row signed A overrides the A of each reason row it refuses: the 18 reasons K1-K4 refuse (R0286, "
            "R0533 and R0592 among them) are read as not added (rulings of 2026-12-10, ruling 2; written after the "
            "signed hash was recorded in `signed.sha256`).")


def git(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True)


def signed():
    """(commit, sha256) from docs/build/v19.7/signed.sha256."""
    commit = digest = None
    with open(SIGNED, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("commit "):
                commit = line.split()[1]
            m = re.fullmatch(r"([0-9a-f]{64})  docs/build/v19\.7/table\.md\n?", line)
            if m:
                digest = m.group(1)
    return commit, digest


def signed_table():
    """table.md's bytes at the signed commit, or None where the history is not here."""
    commit, _ = signed()
    if git("cat-file", "-e", commit + "^{commit}").returncode != 0:
        return None
    return git("show", "%s:docs/build/v19.7/table.md" % commit).stdout


# The owner's signing comment on pull request 50, word for word, as signed.sha256 records it (the enforcement review,
# finding 7).
OWNER_LINE = ("https://github.com/SlyChung/code-factory/pull/50#issuecomment-7598278618", "2026-12-10T19:44:17Z",
              "signed as defaulted, table.md at fc8fca9, sha256 "
              "c2d61bf054e5231df02c705ae36e688c418a364a6aeaf8fa544792ec150cbad8")

# The owner's signing comment for amendment 1 on pull request 50, word for word, as signed.sha256 records it beside
# his first (rulings of 2026-12-10, night: "record his line beside the first signature").
AMENDMENT_LINE = ("https://github.com/SlyChung/code-factory/pull/50#issuecomment-7633141760", "2026-12-11T20:08:53Z",
                  "signed amendment 1 as written, sha256 "
                  "4b1e9328b67d14c2cf8c31ab2167b159c65e0e85734befa7c812ed5fd175d16b")
# The commit amendment 1 was written in and the sha256 the owner signed, pinned here as OWNER_SIGNED pins the table's
# (package 18, E2): an edit of amendment-1.md and its record together fails.
AMENDMENT_SIGNED = ("6165cb7c1d0c516bc824d5bd3b265792f13f74ba",
                    "4b1e9328b67d14c2cf8c31ab2167b159c65e0e85734befa7c812ed5fd175d16b")


class TheSignedTable(unittest.TestCase):
    def test_the_record_quotes_the_owner_s_line_word_for_word_with_its_link(self):
        with open(SIGNED, encoding="utf-8") as fh:
            comments = [line[2:].rstrip("\n") for line in fh if line.startswith("# ")]
        link, when, said = OWNER_LINE
        self.assertIn(said, comments, "the owner's line, whole, on a line of its own")
        self.assertTrue(any(link in c and when in c for c in comments), "the comment's link and time")
        self.assertIn(OWNER_SIGNED[0], said)
        self.assertIn(OWNER_SIGNED[1], said)

    def test_a_skip_says_why_the_history_is_not_here(self):
        """The enforcement review, finding 7: where git refused the repository, the skip said "shallow"."""
        import tempfile
        from unittest import mock
        commit = signed()[0]
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(T, "KIT", tmp):
                refused = T.no_history(commit)
            subprocess.run(["git", "init", "-q", tmp], check=True, capture_output=True)
            with mock.patch.object(T, "KIT", tmp):
                missing = T.no_history(commit)
        self.assertNotIn("shallow", refused)
        self.assertIn("git cannot read this checkout", refused)
        self.assertNotIn("shallow", missing)
        self.assertIn("%s is not in this checkout's history" % commit[:7], missing)

    def test_amendment_1_is_the_one_its_record_holds(self):
        """Amendment 1 (docs/build/v19.7/amendment-1.md) is held as the table is: its record holds its sha256, so an
        edit after the record fails here. The owner signed it on 2026-12-11; his line is recorded word for word with
        its link in signed.sha256, beside his first, and the hash he signed is the one the record holds."""
        with open(AMENDMENT_RECORD, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        data = [line for line in lines if line and not line.startswith("#")]
        self.assertEqual(len(data), 1, data)
        m = re.fullmatch(r"([0-9a-f]{64})  docs/build/v19\.7/amendment-1\.md", data[0])
        self.assertIsNotNone(m, data[0])
        with open(AMENDMENT, "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), m.group(1), "amendment-1.md changed after its record")
        self.assertNotIn("# amendment 1, unsigned", lines)
        with open(SIGNED, encoding="utf-8") as fh:
            comments = [line[2:].rstrip("\n") for line in fh if line.startswith("# ")]
        link, when, said = AMENDMENT_LINE
        self.assertIn(said, comments, "the owner's line for amendment 1, whole, on a line of its own")
        self.assertTrue(any(link in c and when in c for c in comments), "the comment's link and time")
        self.assertIn(m.group(1), said, "the hash he signed is the one the record holds")

    def test_amendment_1_is_the_one_the_owner_signed(self):
        """Package 18, E2: the hash is pinned here, so an edit of amendment-1.md with its record rehashed fails."""
        commit, digest = AMENDMENT_SIGNED
        self.assertTrue(AMENDMENT_LINE[2].endswith("sha256 " + digest), "the hash in the owner's line")
        with open(AMENDMENT, "rb") as fh:
            self.assertEqual(hashlib.sha256(fh.read()).hexdigest(), digest, "amendment-1.md is not the one he signed")
        with open(AMENDMENT_RECORD, encoding="utf-8") as fh:
            self.assertIn("%s  docs/build/v19.7/amendment-1.md\n" % digest, fh.read())

    def test_the_amendment_s_commit_holds_what_the_owner_signed(self):
        """Package 18, E2: amendment-1.md as committed in 6165cb7 hashes to the value he signed, and 6165cb7 is in the
        branch's history."""
        commit, digest = AMENDMENT_SIGNED
        if git("cat-file", "-e", commit + "^{commit}").returncode != 0:
            self.skipTest(T.no_history(commit))
        blob = git("show", "%s:docs/build/v19.7/amendment-1.md" % commit)
        self.assertEqual(blob.returncode, 0, blob.stderr)
        self.assertEqual(hashlib.sha256(blob.stdout).hexdigest(), digest)
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", commit, head).returncode, 0, "%s is in %s" % (commit, head))

    def test_the_record_names_the_owner_s_commit_and_hash(self):
        commit, digest = signed()
        self.assertRegex(commit or "", r"^[0-9a-f]{40}$")
        self.assertTrue(commit.startswith(OWNER_SIGNED[0]), commit)
        self.assertEqual(digest, OWNER_SIGNED[1])

    def test_the_working_table_is_the_signed_one_and_ruling_2_s_sentence(self):
        with open(TABLE, "rb") as fh:
            text = fh.read().decode("utf-8")
        self.assertEqual(text.count(RULING_2), 1, "ruling 2's sentence, once, in the header")
        self.assertLess(text.index(RULING_2), text.index("\n## Counts"))
        self.assertEqual(hashlib.sha256(text.replace(RULING_2, "").encode("utf-8")).hexdigest(), signed()[1])

    def test_the_signed_commit_holds_that_table(self):
        blob = signed_table()
        if blob is None:
            self.skipTest(T.no_history(signed()[0]))
        self.assertEqual(hashlib.sha256(blob).hexdigest(), signed()[1])
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", signed()[0], head).returncode, 0,
                         "the signed commit is in " + head)


FOLDERS = ("agents", "method", "mail")
FROZEN = os.path.join(V197, "frozen.sha256")
BASE = os.path.join(V197, "base")
OWN_WORK = "No subagent re-checks what you wrote or ruled this order."

# Rows step 2 did not apply: what the signed words, applied exactly, would leave. The owner rules on each.
STOPPED = {
    # A label row whose bold span a correction or a to-code row took off the page, or reworded: its words are not there
    # to take the bold off (table.md, line 9: a label row signed A has its bold taken off as its own row says).
    "R0907": "method/handoff.md:27: C19 took the inspector's bullet, and '**The inspector:**' with it",
    "R0941": "method/how-the-factory-works.md:14: C6 put 'its subagents (its charter names them)' for the four names",
    "R0942": "method/how-the-factory-works.md:14: the same correction, C6",
    "R0943": "method/how-the-factory-works.md:14: the same correction, C6",
    "R0944": "method/how-the-factory-works.md:14: the same correction, C6",
    "R1041": "method/may-do-without-asking.md:17: C46 took the whole table row",
    "R1042": "method/may-do-without-asking.md:17: the same row, C46",
    "R1332": "method/vault-workers.md:51: C60 took the second reader's section",
}
# The owner's rulings of 2026-12-11 on the rows step 2 stopped. A fragment row's whole sentence is cut: its lead-in,
# and with it the rest of its sentence (TAILS); R1139 and R1140 are one sentence. A sentence whose only referent was
# the cut one goes too (WHOLE_SENTENCE), and a bullet that empties goes whole with its "-" (EMPTIED).
CUT = "ruled 2026-12-11: cut the whole sentence"
LIMIT = "ruled 2026-12-11: the v19.4 limit of 500 holds; reason not added"
RULED = {
    "R0504": CUT + " (agents/vault/charter.md:72), 'except planned to open.' with it; the file's other rows applied",
    "R0583": CUT + " (agents/vault/scribe.md:29), and the one after it, whose 'them' was the cut sentence's",
    "R0697": CUT + " (method/board.md:57)",
    "R0759": CUT + " (method/change-orders.md:154)",
    "R0953": CUT + " (method/how-the-factory-works.md:40)",
    "R0967": CUT + " (method/how-the-factory-works.md:64), to its full stop",
    "R1139": CUT + " (method/spec-system.md:83), with R1140; the file's other rows applied",
    "R1140": CUT + " (method/spec-system.md:84): R1139's sentence",
    "R1403": CUT + " (method/working-with-the-owner.md:115)",
    "R1404": CUT + " (method/working-with-the-owner.md:118)",
    "R0069": LIMIT + " (agents/inspector/test-inspector.md:22)",
    "R0083": LIMIT + " (agents/inspector/test-inspector.md:50)",
    "R0085": LIMIT + " (agents/inspector/test-inspector.md:51)",
}
# The rest of each cut sentence after the row's own words, as signed (code marks kept).
TAILS = {
    "R0504": "except `planned` to `open`.",
    "R0583": "the kit sets those.",
    "R0697": "by name.",
    "R0759": "and is put in the form when it is next changed.",
    "R0953": "which freezes them.",
    "R0967": "and refuses one that cannot run, with the fix; one written by hand with the Write tool is checked by the "
             "fence as it is written, one by Bash is not checked, and one the console finds invalid is denied with its "
             "fix.",
    "R1139": "refusing one out of the form (`spec.requirement_form`, or `\"warn\"`);",
    "R1140": "",
    "R1403": "unless it asks `an emergency`, and a vault letter to the owner dated any day but today.",
    "R1404": "toward the vault, once per letter.",
}
# Rows of one sentence: R1139's sentence ends with R1140's words.
SAME_SENTENCE = {"R1139": ("R1140",)}
# A sentence taken out because its only referent was a cut one.
WHOLE_SENTENCE = {"R0583": "The fence refuses them, and the mail folder."}
# None is left: every file's signed rows are applied.
STOPPED_FILES = {}
# A later release that changes a file of the three folders changes docs/build/v19.7/files.sha256 in the same commit,
# and its words here: {file: [(release, words added)]}.
# v2.0.0 (K2): the examples in the pages carry the new names; a row's words are read with them
NEW_NAMES = (("clock-t2-r3", "t2-r3"), ("inspector-clock-t4", "inspector-t4"), ("`answer <q-n> ", "`answer <question> "), ("<gap-n>", "<gap>"))


def as_named_now(text):
    for old, new in NEW_NAMES:
        text = text.replace(old, new)
    return text


LATER_WORDS = {"method/the-loop.md": [("v20.2", 34)],    # K5: `--task` on a mail, answer or issue order
               # v20.3 (K5): an order nobody has picked is withdrawn, its followers follow the replacement
               "agents/planner/charter.md": [("v20.3", 6)], "method/board.md": [("v20.3", 58)],
               "method/planning.md": [("v20.3", 58)],
               # v20.5 (K6): the fifth job, the repair window, and the description cut to hold the cap
               "agents/millwright/charter.md": [("v20.5", 12)],
               # v21 (K6): several orders at once, one to a repository, dispatch, tests that do not share; the room's
               # description cut to hold its cap. K7: the board's held -> done move (the gap orders' repair)
               "agents/inspector/charter.md": [("v21", 63)]}
LATER_WORDS["method/the-loop.md"].append(("v21", 232))
LATER_WORDS["method/board.md"].append(("v21", 29))
# v21.2 (K4): which order goes next, explained once in the loop's page; the board's job line points there; the lent
# place and the inspector's limit in the inspection page; the room picks the order the kit names
LATER_WORDS["method/the-loop.md"].append(("v21.2", 245))
LATER_WORDS["method/board.md"].append(("v21.2", 9))
LATER_WORDS.setdefault("method/how-the-factory-works.md", []).append(("v22.2", 35))
LATER_WORDS.setdefault("method/inspection.md", []).append(("v21.2", 110))
# v21.5 (K5): pick every order the kit names, a result is a new turn, and past its threshold a room takes no new one
LATER_WORDS["method/the-loop.md"].append(("v21.5", 65))
# v22.2 (K1 to K4): one order-inspector rules on a report and the kit files its answer; light or strict; every fault and
# the second look; the planner's mark
LATER_WORDS.setdefault("agents/inspector/charter.md", []).append(("v22.2", 47))
LATER_WORDS.setdefault("agents/inspector/code-checker.md", []).append(("v22.2", 47))
LATER_WORDS.setdefault("agents/inspector/test-inspector.md", []).append(("v22.2", 5))
LATER_WORDS.setdefault("agents/planner/charter.md", []).append(("v22.2", 17))
LATER_WORDS.setdefault("agents/planner/order-writer.md", []).append(("v22.2", 14))
LATER_WORDS.setdefault("method/board.md", []).append(("v22.2", 56))
LATER_WORDS.setdefault("method/inspection.md", []).append(("v22.2", 696))
LATER_WORDS.setdefault("method/planning.md", []).append(("v22.2", 94))
# v22.3 (K1 to K7): a phase's two lists, its check and its close (method/closing-a-phase.md)
LATER_WORDS.setdefault("agents/inspector/charter.md", []).append(("v22.3", 34))
LATER_WORDS.setdefault("agents/planner/charter.md", []).append(("v22.3", 21))
LATER_WORDS.setdefault("method/README.md", []).append(("v22.3", 31))
LATER_WORDS.setdefault("method/board.md", []).append(("v22.3", 35))
LATER_WORDS.setdefault("method/planning.md", []).append(("v22.3", 47))
LATER_WORDS.setdefault("method/the-loop.md", []).append(("v22.3", 16))
LATER_WORDS.setdefault("method/vault-layout.md", []).append(("v22.3", 27))
# Files a later release adds to the three folders
ADDED_FILES = {"agents/desk/CLAUDE.md": "v2.0.0", "agents/desk/charter.md": "v2.0.0", "agents/desk/settings.template.json": "v2.0.0",
               "agents/inspector/order-inspector.md": "v22.2", "agents/inspector/phase-checker.md": "v22.3",
               "method/closing-a-phase.md": "v22.3", "agents/millwright/repair-reader.md": "v2.0.0"}
# v21.11 (K2, K3): a question put to the planner is a job, and what comes first in its list; the pending list's names
LATER_WORDS["method/planning.md"].append(("v21.11", 81))
# v2.0.0 (part 1, K2 and K3): every name on one page, and the pages that point there
LATER_WORDS["method/board.md"].append(("v2.0.0", 4))
LATER_WORDS["method/how-the-factory-works.md"].append(("v2.0.0", 5))
LATER_WORDS.setdefault("method/naming.md", []).append(("v2.0.0", 461))
LATER_WORDS.setdefault("method/spec-system.md", []).append(("v2.0.0", 1))
LATER_WORDS["agents/planner/charter.md"].append(("v21.11", 21))
LATER_WORDS.setdefault("method/testing.md", []).append(("v21.11", 44))
LATER_WORDS["method/inspection.md"].append(("v21.11", 13))
LATER_WORDS.setdefault("agents/inspector/test-runner.md", []).append(("v21.11", 17))
# v2.0.0 (part 1, K1): the orders of a chore of the owner's whose run an agent asks for
# v2.0.0 (part 6, K1): the millwright's repairs and restarts, asked for and done by the kit
LATER_WORDS["agents/millwright/charter.md"].append(("v2.0.0", 5))
LATER_WORDS.setdefault("method/foundations.md", []).append(("v2.0.0", 21))
LATER_WORDS["method/how-the-factory-works.md"].append(("v2.0.0", 16))
LATER_WORDS["method/planning.md"].append(("v2.0.0", 152))
LATER_WORDS["method/how-the-factory-works.md"].append(("v2.0.0", 0))      # K2: closed paths and other factories; other lines cut for them
# v2.0.0 (part 1, K4 and K5): a task lists the spec's requirements by their IDs, and the tests carry them
for _f, _n in {
    "agents/planner/charter.md": 30,
    "agents/planner/task-drafter.md": -4,
    "agents/room/test-maker.md": 34,
    "method/board.md": 3,
    "method/change-orders.md": 3,
    "method/how-the-factory-works.md": 1,
    "method/inspection.md": 4,
    "method/naming.md": 272,
    "method/spec-system.md": 14,
    "method/testing.md": 88,
}.items():
    LATER_WORDS.setdefault(_f, []).append(("v2.0.0, K4", _n))
# v2.0.0 (part 2, K1): a task names its space, and the space's room says who gets it
for page, more in (("inspection", 2), ("naming", 53), ("planning", 15), ("spec-system", -1)):
    LATER_WORDS["method/%s.md" % page].append(("v2.0.0 part 2", more))
# v2.0.0 (part 2, K2): a change of version is an order the kit works, and no agent installs into an environment
for page, more in (("agents/planner/charter", 2), ("method/board", 1), ("method/may-do-without-asking", 32),
                   ("method/naming", 62), ("method/planning", 63)):
    LATER_WORDS.setdefault(page + ".md", []).append(("v2.0.0 part 2, K2", more))
# v2.0.0 (part 2, K3): a space's page, read by every subagent sent there and kept true by the order that changes what it says
for page, more in (("agents/component/CLAUDE", -49), ("agents/room/implementation", 59), ("agents/room/review", 7), ("agents/room/scout", 37),
                   ("agents/room/test-maker", 37), ("method/how-the-factory-works", 35), ("method/inspection", 33), ("method/the-loop", 18)):
    LATER_WORDS.setdefault(page + ".md", []).append(("v2.0.0 part 2, K3", more))
# v2.0.0 (part 2, K2): an environment is no setup of a goal's
for page, more in (("spec-system", -1), ("working-with-the-owner", 22)):
    LATER_WORDS.setdefault("method/%s.md" % page, []).append(("v2.0.0 part 2, K2", more))
for page, more in (("how-the-factory-works", 28), ("the-loop", 27)):          # a library is no run request
    LATER_WORDS.setdefault("method/%s.md" % page, []).append(("v2.0.0 part 2, K2", more))
LATER_WORDS["agents/inspector/charter.md"].append(("v2.0.0 part 2, K2", 8))
LATER_WORDS["method/inspection.md"].append(("v2.0.0 part 2, K3", 18))
# v2.0.0 (part 3, K1 and K2): each order in its own copy, merged by the kit (method/merging.md)
for page, more in (("agents/planner/order-writer", 12),
                   ("agents/inspector/test-runner", 23),
                   ("method/board", -3),
                   ("agents/room/implementation", 22),
                   ("agents/room/test-maker", 22),
                   ("method/how-the-factory-works", 11),
                   ("method/README", 25),
                   ("method/housekeeping", 29),
                   ("method/inspection", 67),
                   ("method/planning", 27),
                   ("method/testing", 18),
                   ("method/the-loop", 34)):
    LATER_WORDS.setdefault(page + ".md", []).append(("v2.0.0 part 3", more))
ADDED_FILES["method/merging.md"] = "v2.0.0"
# v2.0.0 (part 3, K4): two reports of one space are ruled on at once
LATER_WORDS["method/inspection.md"].append(("v2.0.0 part 3, K4", 3))
LATER_WORDS["agents/inspector/charter.md"].append(("v2.0.0 part 3, K4", -4))
# v2.0.0 (part 4, K3 and K4): a place is one running subagent; a start past them is refused and told when one is free; the inspection's own
LATER_WORDS["method/the-loop.md"].append(("v2.0.0 part 4, K3", 112))
LATER_WORDS["method/the-loop.md"].append(("v2.0.0 part 4, K5", 4))
LATER_WORDS["method/the-loop.md"].append(("v2.0.0 part 4, K6", 53))
LATER_WORDS["method/inspection.md"].append(("v2.0.0 part 4, K4", -24))
LATER_WORDS["agents/inspector/charter.md"].append(("v2.0.0 part 4, K4", 5))
# v2.0.0 (part 4, K1): a library a room asks for, for itself, not "for its own room"; what a run request's form page says, not the charter
for page, more in (("board", -1), ("how-the-factory-works", -2), ("may-do-without-asking", -2), ("the-loop", 31)):
    LATER_WORDS.setdefault("method/%s.md" % page, []).append(("v2.0.0 part 4, K1", more))
LATER_WORDS["method/may-do-without-asking.md"].append(("v2.0.0 part 4, K1", -2))
# v2.0.0 (part 4, K2): short orders: what must be true, never how, and the traps
for page, more in (("agents/planner/charter", 37), ("agents/planner/order-writer", 26), ("method/planning", 69)):
    LATER_WORDS[page + ".md"].append(("v2.0.0 part 4, K2", more))
# v2.0.0 (part 5, K1): the owner's keys and records are never opened, where the read hook cannot see it either
LATER_WORDS["method/how-the-factory-works.md"].append(("v2.0.0", 39))
# v2.0.0 (part 5, K5 and K3): the MCP server only reads; the owner's answers, with the asker's choices
for _page, _n in (("agents/vault/charter.md", 4), ("mail/PROTOCOL.md", 5), ("mail/README.md", 6), ("method/board.md", 0),
                  ("method/change-orders.md", 50), ("method/how-the-factory-works.md", 9), ("method/the-loop.md", 4),
                  ("method/working-with-the-owner.md", 37)):
    LATER_WORDS.setdefault(_page, []).append(("v2.0.0", _n))
# v2.0.0 (part 5, K2 and K4): the desk among the types; a document the owner delivers
LATER_WORDS["method/change-orders.md"].append(("v2.0.0", 246))
LATER_WORDS["method/how-the-factory-works.md"].append(("v2.0.0", 41))
LATER_WORDS["method/planning.md"].append(("v2.0.0", 150))              # part 6, K3 and K4: what was taken in, and the sorting
LATER_WORDS["method/board.md"].append(("v2.0.0", 1))
LATER_WORDS["agents/planner/charter.md"].append(("v2.0.0", 27))
# Files a later release changes outside the signed table's rows, with the release: v20.6 renders every hook command under
# the factory's own interpreter ({{python}}), so every type's settings template changes.
LATER_FILES = {"agents/%s/settings.template.json" % t: "v20.6"
               for t in ("inspector", "millwright", "planner", "room", "vault")}
LATER_FILES["mail/templates/ruling.md"] = "v2.0.0"        # part 5, K5: the owner's form; no design session signs
LATER_FILES.update({"agents/vault/skeleton/%s.md" % n: "v2.0.0" for n in ("Components", "Home")})    # part 2, K1: the spaces, whose rooms factory.toml says
# Amendment 1 to the signed table (docs/build/v19.7/amendment-1.md, signed 2026-12-11): a "to code" row it marks R keeps
# its words, bold included.
AMENDED_R = {
    "R0912": "amendment 1: R (method/housekeeping.md:11); no test shows `factory housekeep start` refusing a second "
             "start, and a rule leaves the prose only where one does",
}
# Amendment 1: a bold-off label row whose span a correction signed A reworded has the bold taken off the corrected words.
AMENDED_SPAN = {
    "R1380": ("**Still waits:**", "C70"),
    "R1397": ("**It is written for a design session to read with the owner:**", "C69"),
    "R1400": ("**Run requests are not mail:**", "C70"),
}


def label_span(r):
    """A label row's span on the page: its own words, or the corrected words amendment 1 names."""
    return AMENDED_SPAN.get(r["id"], (r["words"], None))[0]
# A bullet a "to code" row empties goes whole: the "-" the table's As marked still counts is not left.
EMPTIED = {"method/board.md": (("R0701", "R0706", "R0697"), 3),
           "agents/vault/scribe.md": (("R0583",), 1), "method/working-with-the-owner.md": (("R1404",), 1)}
# Named in these folders before v19.7, and no signed row changes the words (ruling 6): reported to the owner.
NAMED_BEFORE = {("method/planning.md", "factory install")}
# The words of a correction whose Old is a span of lines, found by a phrase of it.
SPAN_OLD = {"C19": "an inspection in hand is finished first", "C30": "## The conversion",
            "C43": "A spec amendment has no route into a frozen artefact",
            "C46": "Re-point your import at a page that was renamed", "C60": "## The second reader",
            "C53": "handed over or dispatched"}

# For each "to code" row applied, the tests that show the code its Held by names refusing it (path, test or case).
SHOWN = {
    "R0042": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order"),
              ("bin/tests/test_v19_7_to_code.py", "test_a_code_order_is_not_picked_before_its_tests_order_is_done")],
    "R0194": [("bin/tests/test_v19_7_to_code.py", "test_the_kit_numbers_an_order_and_takes_no_number_given")],
    "R0221": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order"),
              ("tests/test_v19_7_step2.py", "test_each_type_s_settings_allow_its_own_subagents_only")],
    "R0222": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order")],
    "R0250": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 the planner's %s writes nothing")],
    "R0261": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0266": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0273": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 nor runs a board command (%s)")],
    "R0392": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0403": [("tests/test_agents.py", "test_review_and_triage_cannot_write")],
    "R0456": [("tests/test_agents.py", "test_review_and_triage_cannot_write")],
    "R0558": [("hooks/write_fence/tests/run_suite.py", "v18.3 never an edit of a letter [vault mail-clerk Edit]"),
              ("hooks/write_fence/tests/run_suite.py", "v18.3 nor a shell write")],
    "R0566": [("hooks/read_fence/tests/test_read_fence.py", "test_v17_6_its_subagents_are_held_as_the_vault")],
    "R0567": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0701": [("bin/tests/test_v19_7_to_code.py", "test_no_agent_type_signs_a_phase")],
    "R0705": [("bin/tests/test_v19_1_commands.py", "test_a_bad_value_is_refused_with_its_fix")],
    "R1530": [("bin/tests/test_review43_set.py", "test_an_order_is_refused_naming_its_commands"),
              ("bin/tests/test_review43_set.py", "test_a_task_s_kit_fields_are_refused_for_the_vault")],
    "R0706": [("bin/tests/test_v19_1_commands.py", "test_the_vault_opens_a_goal_only_where_the_kit_would"),
              ("bin/tests/test_review43_set.py", "test_planned_to_open_still_goes_through_the_opening_gate")],
    "R0708": [("bin/tests/test_v19_1_commands.py", "test_the_wrong_type_is_refused_by_name"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 board: the planner sets no priority (the vault's)")],
    "R0741": [("bin/tests/test_v19_3_change_orders.py",
               "test_an_old_that_does_not_match_refuses_the_whole_change_order")],
    "R0758": [("bin/tests/test_v19_3_requirement_form.py", "test_an_unfitting_one_is_refused")],
    "R1047": [("tests/test_v19_7_step2.py", "test_each_type_s_settings_allow_its_own_subagents_only")],
    "R1109": [("bin/tests/test_v19_1_commands.py", "test_the_vault_opens_a_goal_only_where_the_kit_would")],
    "R1251": [("bin/tests/test_v19_2_loop.py", "test_held_on_a_link_it_filed_clears_the_session_and_names_the_list")],
    "R1253": [("bin/tests/test_v19_7_to_code.py", "test_a_second_pick_in_one_session_is_refused")],
    "R1260": [("bin/tests/test_v19_2_review44_second.py", "test_idle_is_refused_while_an_order_is_picked")],
    "R1620": [("bin/tests/test_v19_2_run_form.py", "test_a_request_the_console_would_refuse_writes_nothing")],
    "R0966": [("bin/tests/test_v19_2_run_form.py",
               "test_the_form_whole_writes_the_request_the_console_reads_and_holds_the_order")],
    "R1413": [("bin/tests/test_fleetruns_batches.py", "test_a_block_that_reports_its_exit_code_is_refused")],
    "R1659": [("bin/tests/test_fleetruns_batches.py", "test_a_block_that_reports_its_exit_code_is_refused")],
    # the vault's charter (2026-12-11: its rows applied)
    "R0472": [("hooks/read_fence/tests/test_read_fence.py", "test_the_file_tools_on_a_crew_s_repository"),
              ("hooks/read_fence/tests/test_read_fence.py", "test_bash_that_reads_a_crew")],
    "R0514": [("hooks/write_fence/tests/run_suite.py", "lanes v5: the vault writes its spec"),
              ("hooks/write_fence/tests/run_suite.py", "lanes v5: the vault never writes conformance"),
              ("hooks/write_fence/tests/run_suite.py", "root file refused")],
    "R0515": [("hooks/write_fence/tests/run_suite.py", "sibling repo refused"),
              ("hooks/write_fence/tests/run_suite.py", "the kit's hooks folder refused")],
    "R0521": [("hooks/capcheck/tests/test_capcheck.py", "test_commit_over_cap_is_refused")],
    "R0522": [("hooks/capcheck/tests/test_capcheck.py", "test_spec_tier_has_its_own_cap")],
    "R0523": [("hooks/capcheck/tests/test_capcheck.py", "test_session_start_file_over_cap")],
    "R0524": [("hooks/capcheck/tests/test_capcheck.py", "test_combined_counts_the_extra_pages")],
    # the fragment rows, their whole sentences cut (2026-12-11)
    "R0504": [("bin/tests/test_review43_set.py", "test_a_task_s_kit_fields_are_refused_for_the_vault"),
              ("hooks/write_fence/tests/run_suite.py", "v18.2 task note: the vault never moves the state"),
              ("bin/tests/test_review43_set.py", "test_planned_to_open_still_goes_through_the_opening_gate")],
    "R0583": [("hooks/write_fence/tests/run_suite.py", "v18.3 nor a task note's kit-owned part [vault scribe Edit]"),
              ("hooks/write_fence/tests/run_suite.py", "v18.3 the scribe never writes in the mail folder")],
    "R0697": [("bin/tests/test_v19_1_status.py", "test_a_loop_is_refused_as_it_is_filed_by_name")],
    "R0759": [("bin/tests/test_v19_3_requirement_form.py", "test_an_existing_unfitting_requirement_stops_nothing"),
              ("bin/tests/test_v19_3_requirement_form.py", "test_a_change_to_an_existing_unfitting_one_is_checked")],
    "R0953": [("bin/tests/test_v19_7_to_code.py", "test_a_code_order_is_not_picked_before_its_tests_order_is_done")],
    "R0967": [("bin/tests/test_v19_2_run_form.py", "test_a_request_the_console_would_refuse_writes_nothing")],
    "R1139": [("bin/tests/test_v19_3_requirement_form.py", "test_an_unfitting_one_is_refused"),
              ("bin/tests/test_v19_3_requirement_form.py", "test_warn_commits_it_with_the_warning")],
    "R1140": [("bin/tests/test_v19_3_requirement_form.py", "test_an_existing_unfitting_requirement_stops_nothing")],
    "R1403": [("hooks/write_fence/tests/run_suite.py", "v14 owner mail: no second letter the same day"),
              ("hooks/write_fence/tests/run_suite.py", "v14 owner mail: but an emergency"),
              ("hooks/write_fence/tests/run_suite.py", "v14 owner mail: a letter dated another day")],
    "R1404": [("hooks/drain_inbox/tests/test_drain_inbox.py", "test_a_room_that_writes_to_the_owner_is_nudged_once")],
}
READ_ONLY = ("planner/order-writer", "planner/second-reader", "planner/spec-reader", "planner/task-drafter",
             "room/log-reader", "room/review", "room/triage", "vault/reader")


def read(rel):
    with open(os.path.join(KIT, rel), encoding="utf-8") as fh:
        return fh.read()


def flat(rel):
    """The file as one line, bold and code marks off; a paragraph, list item or table row starts with a pilcrow."""
    return T.flat(read(rel))


def whole(rel):
    """The whole file as one line, front matter included, bold and code marks off."""
    return T.norm(read(rel))


def still_said(r, t):
    """Whether a row's words are in its file, or a correction signed A rewrote them and its words are there (C75 on
    R0629: the table's own note)."""
    if words(r["words"]) in flat(r["file"]):
        return True
    rule = words(r["words"]).rstrip(".")
    return any(applied_edit(e, t) and e["file"] == r["file"] and words(e["old"]).rstrip(".") == rule
               and words(e["new"]) in flat(r["file"]) for e in t["edits"])


def words(s):
    return T.norm(T.unescape(s).replace(" > ", " "))


def as_signed():
    """The signed table, read once: rows by file, the marks, the corrections' words, additions, cap rows, Words."""
    with open(TABLE, encoding="utf-8") as fh:
        text = fh.read()
    marks = {rid: c[-1][:1] for rid, (k, c) in T.marked_rows(text).items()}
    notes = {rid: c[4] for rid, (k, c) in T.marked_rows(text).items() if k == "R"}
    rows = [dict(file=f, id=rid, line=line, words=w, held=held, proposal=p, mark=marks[rid], why=notes[rid])
            for f, rid, line, w, held, p in T.rows_with_cells()]
    refused = {r: k for k, (kind, c) in T.marked_rows(text).items() if kind == "K" and marks[k] == "A"
               for r in re.findall(r"R\d{4}", c[5])}
    edits = []
    for line in T.section(text, "Correction words").split("\n"):
        c = T.cells(line)
        if c and re.fullmatch(r"C\d+", c[0]):
            m = re.fullmatch(r"`([^`]+)`:(\d+)", c[1])
            if m:
                edits.append(dict(id=c[0], file=m.group(1), line=int(m.group(2)), old=T.unescape(c[2]),
                                  new=T.unescape(c[3]), mark=marks[c[0]], note=c[5] if len(c) > 5 else ""))
    head, figures = None, {}
    for line in T.section(text, "Words").split("\n"):
        c = T.cells(line)
        if c and c[0] == "File":
            head = c
        elif c and c[0].startswith("`") and head:
            d = dict(zip(head, c))
            figures[c[0].strip("`")] = dict(now=int(d["Now"]), cap=int(d["Cap"]) if d["Cap"].isdigit() else None,
                                            marked=int(d["As marked"]))
    cuts = []
    for line in T.section(text, "Cap rows").split("\n### ", 1)[1].split("\n"):
        c = T.cells(line)
        if c and re.fullmatch(r"K\d+", c[0]):
            cuts.append((c[0], c[1].split("`")[1], T.unescape(c[2])))
    placed = [T.cells(line) for line in text.split("### Where each addition goes", 1)[1].split("\n## ", 1)[0]
              .split("\n") if re.match(r"\| A\d ", line)]
    additions = {k: c[1] for k, (kind, c) in T.marked_rows(text).items() if kind == "A"}
    return dict(rows=rows, marks=marks, refused=refused, edits=edits, figures=figures, cuts=cuts, placed=placed,
                additions=additions)


# v2.0.0 (part 4, K1): the trade is a room. The table's words are read with the new one, and its rows of the trade's charter go with that
# page: agents/room/charter.md is written anew, and docs/build/v2.0.0/ROOM-RULES.md has each of the old one's rules and where it is now.
ANEW = "agents/room/charter.md"


def as_a_room(x):
    if isinstance(x, str):
        for was, now in (("trade", "room"), ("Trade", "Room")):
            x = x.replace(was, now)
        return x
    if isinstance(x, dict):
        return {as_a_room(k): as_a_room(v) for k, v in x.items()}
    return type(x)(as_a_room(v) for v in x) if isinstance(x, (list, tuple, set)) else x


def without_the_old_page(t):
    gone = {r["id"] for r in t["rows"] if r["file"] == ANEW}
    return dict(t, rows=[r for r in t["rows"] if r["file"] != ANEW], edits=[e for e in t["edits"] if e["file"] != ANEW],
                figures={f: n for f, n in t["figures"].items() if f != ANEW}, cuts=[c for c in t["cuts"] if c[1] != ANEW],
                placed=[p for p in t["placed"] if not any(ANEW in str(c) for c in p)], refused={r: k for r, k in t["refused"].items() if r not in gone})


def table():
    return without_the_old_page(as_a_room(as_signed()))


TABLE_READ = None


def signed_table_read():
    global TABLE_READ
    if TABLE_READ is None:
        TABLE_READ = table()
    return TABLE_READ


def applied_row(r, t):
    """Whether step 2 applied a row: marked A, a change, not refused by a cap row, not stopped, its file not stopped,
    not a reason the owner ruled out (a row ruled cut whole is applied, with the rest of its sentence), and not a row
    amendment 1 marks R."""
    return (r["mark"] == "A" and r["proposal"].split(":")[0] in ("reason", "to code", "drop")
            and r["id"] not in t["refused"] and r["id"] not in STOPPED and r["file"] not in STOPPED_FILES
            and (r["id"] not in RULED or r["id"] in TAILS) and r["id"] not in AMENDED_R)


def applied_edit(e, t):
    return e["mark"] == "A" and e["file"] not in STOPPED_FILES


# v2.0.0 (part 5, K5): two label rows, and a correction, of a server that filed letters and poked: their words are gone.
# K3: the board's page made room for `gap answer`: C92's list of who is asked is "the agent asked"
LATER_LABELS = ("R0656", "R0657", "R0253")                  # v2.0.0 (part 4, K2): board.order_words
LATER_EDITS = ("C49", "C84", "C92")                          # C49: v2.0.0 (part 4, K1): a room starts any kind


def bold_off(r):
    """A label row whose own note says its bold comes off (table.md, line 9; signed A by the block mark)."""
    return (r["proposal"] == "label" and "bold off" in r["why"] and "(has none)" not in r["why"]
            and "no bold to change" not in r["why"])


def bold_span(w):
    """A row's bold span, '**...**', as a pattern: the words may wrap, and a wrapped quote line starts with '>'."""
    inner = T.unescape(w)[2:-2].split()
    return re.compile(r"\*\*" + r"(?:[ \t]*\n[ \t]*(?:>[ \t]*)?|[ \t]+)".join(map(re.escape, inner)) + r"\*\*")


def bold_taken_off(text, f, t):
    """The text with the bold off every applied bold-off label row of file f."""
    for r in t["rows"]:
        if r["file"] == f and bold_off(r) and r["id"] not in STOPPED:
            text = bold_span(r["words"]).sub(lambda m: m.group(0)[2:-2], text)
    return text


class EverySignedRowIsWhereTheTableSays(unittest.TestCase):
    def setUp(self):
        self.t = signed_table_read()

    def test_a_reason_follows_its_rule_in_the_same_sentence_or_item(self):
        wrong = []
        for r in self.t["rows"]:
            if applied_row(r, self.t) and r["proposal"].startswith("reason:"):
                text, clause = flat(r["file"]), words(r["proposal"].split(":", 1)[1])
                rule = words(r["words"]).rstrip(".:,;")     # a rule's last mark gives way to the clause's
                i = text.find(rule)
                j = text.find(clause, i + 1) if i >= 0 else -1
                if r["id"] in RELEASED_REASONS:
                    self.assertNotIn(clause, text, "the reason is back: take it out of RELEASED_REASONS")
                    self.assertIn(words(RELEASED_REASONS[r["id"]][1]), text)
                elif i < 0 or j < 0 or "¶" in text[i:j]:
                    wrong.append("%s %s" % (r["id"], r["file"]))
        self.assertEqual(wrong, [])

    def test_a_rule_moved_to_code_or_dropped_is_said_nowhere_in_the_three_folders(self):
        every = {os.path.relpath(p, KIT): T.flat(open(p, encoding="utf-8").read())
                 for d in FOLDERS for p in glob.glob(os.path.join(KIT, d, "**", "*.md"), recursive=True)}
        own = {(r["file"], words(r["words"])) for r in self.t["rows"] if r["proposal"] in ("keep", "label")}
        wrong = []
        for r in self.t["rows"]:
            if applied_row(r, self.t) and r["proposal"].split(":")[0] in ("to code", "drop"):
                wrong += ["%s %s" % (r["id"], f) for f, text in sorted(every.items())
                          if words(r["words"]) in text and (f, words(r["words"])) not in own]
        self.assertEqual(wrong, [])

    def test_each_rule_moved_to_code_names_a_test_of_the_code_refusing_it(self):
        moved = {r["id"] for r in self.t["rows"] if applied_row(r, self.t) and r["proposal"] == "to code"}
        self.assertEqual(sorted(moved), sorted(SHOWN))
        for rid, shown in sorted(SHOWN.items()):
            for path, name in shown:
                with self.subTest(row=rid, test=name):
                    src = read(path)
                    self.assertTrue(("def %s(" % name) in src or ('"%s"' % name) in src, "%s in %s" % (name, path))

    def test_a_read_only_subagent_has_no_tool_that_writes(self):
        for name in READ_ONLY:
            fm = re.match(r"---\n(.*?)\n---\n", read("agents/%s.md" % name), re.S).group(1)
            tools = re.search(r"^tools:(.*)$", fm, re.M)
            with self.subTest(subagent=name):
                self.assertIsNotNone(tools, "an explicit tools list")
                self.assertEqual({x.strip() for x in tools.group(1).split(",")} - {"Read", "Grep", "Glob"}, set())

    def test_each_type_s_settings_allow_its_own_subagents_only(self):
        # v2.0.0 (part 4, K1): a room decides which kinds it starts, so its settings allow every one and refuse none
        room = json.loads(read("agents/room/settings.template.json"))["permissions"]
        self.assertIn("Agent", room["allow"])
        self.assertEqual([a for a in room["allow"] + room["deny"] if a.startswith("Agent(")], [])
        for kind in ("planner",):
            allow = json.loads(read("agents/%s/settings.template.json" % kind))["permissions"]["allow"]
            named = {m.group(1) for a in allow for m in [re.fullmatch(r"Agent\(([\w-]+)\)", a)] if m}
            own = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(KIT, "agents", kind, "*.md"))
                   if re.search(r"^name:", read(os.path.relpath(p, KIT)), re.M)}
            with self.subTest(type=kind):
                self.assertTrue(named)
                self.assertLessEqual(named, own)
                self.assertLessEqual(own, named)

    def test_each_correction_signed_a_is_written_and_its_old_words_gone(self):
        wrong = []
        for e in self.t["edits"]:
            if not applied_edit(e, self.t) or e["id"] in ("C72", "C82") + LATER_EDITS:
                continue
            text = flat(e["file"]) + " " + whole(e["file"])         # a description is in the front matter
            if e["new"] != "—" and words(as_named_now(e["new"])) not in text:
                wrong.append("%s %s: new words missing" % (e["id"], e["file"]))
            old = SPAN_OLD.get(e["id"]) if e["old"].startswith("lines ") else e["old"]
            if old != "—" and words(old) not in words(e["new"]) and words(old) in text:
                wrong.append("%s %s: old words still there" % (e["id"], e["file"]))
        self.assertEqual(wrong, [])

    def test_each_addition_is_placed_once_after_its_sentence(self):
        for c in self.t["placed"]:
            aid, f, placed_words = c[0], c[1].strip("`"), words(c[2]).lower()    # a half sentence takes a capital
            text = flat(f).lower()
            with self.subTest(addition=aid, file=f):
                if f in STOPPED_FILES or "moves it out of this file" in c[4]:
                    self.assertNotIn(placed_words, text)
                    continue
                self.assertEqual(text.count(placed_words), 1)
                after = re.findall(r"'([^']+\.)'", c[4])
                if after:
                    prior = words(after[-1])
                    for r in self.t["rows"]:    # a reason added to that sentence comes between (A3 after R0535)
                        if (applied_row(r, self.t) and r["file"] == f and r["proposal"].startswith("reason:")
                                and words(r["words"]).rstrip(".").endswith(prior.rstrip("."))):
                            prior = words(r["proposal"].split(":", 1)[1]) + "."
                    self.assertIn(prior.lower() + " " + placed_words, text)
                else:
                    self.assertIn(placed_words, T.flat(read(f).split("## Reporting", 1)[1]).lower())

    def test_a4_is_not_proposed_and_nothing_is_added_for_it(self):
        self.assertNotIn(words(self.t["additions"]["A4"]), flat("agents/millwright/charter.md"))
        self.assertNotIn(OWN_WORK, flat("agents/millwright/charter.md"))

    def test_the_cap_rows_cut_their_description_lines(self):
        self.assertEqual(len(self.t["cuts"]), 2)                # and the one of the trade's page
        for k, f, cut in self.t["cuts"]:
            with self.subTest(row=k, file=f):
                self.assertNotIn(words(cut), flat(f))


class ARefusedRowIsUnchanged(unittest.TestCase):
    def setUp(self):
        self.t = signed_table_read()

    def test_rows_marked_r_keep_their_words(self):
        marked_r = [r for r in self.t["rows"] if r["mark"] == "R"]
        self.assertEqual(sorted(r["id"] for r in marked_r), ["R0543", "R1323"])
        for r in marked_r:
            self.assertIn(words(r["words"]), flat(r["file"]), r["id"])

    def test_rows_marked_r_keep_their_bytes_bold_included(self):
        """The enforcement review, finding 5: the check above normalises, so a refused row could lose its bold. Each
        row's words as the table quotes them, bold marks and all, are in the raw file."""
        for r in self.t["rows"]:
            if r["mark"] == "R":
                with self.subTest(row=r["id"]):
                    self.assertTrue(T.unescape(r["words"]).startswith("**"), "the signed words are bold")
                    self.assertIn(T.unescape(r["words"]), read(r["file"]))

    def test_rows_amendment_1_marks_r_from_a_reason_keep_their_bytes_bold_included(self):
        """Package 18, E3: R0069, R0083 and R0085 (amendment 1: R; ruled, the 500 holds) were checked only after
        normalising, so R0083 could lose its bold. Each row's words as the table quotes them, bold marks and all, are in
        the raw file, as R0543's are."""
        ids = {r["id"]: r for r in self.t["rows"]}
        limit = sorted(rid for rid, why in RULED.items() if why.startswith(LIMIT))
        self.assertEqual(limit, ["R0069", "R0083", "R0085"])
        for rid in limit:
            quoted = T.unescape(ids[rid]["words"])
            with self.subTest(row=rid):
                self.assertTrue(quoted.startswith("**"), "the signed words are bold")
                self.assertIn(quoted, read(ids[rid]["file"]))

    def test_the_reasons_the_cap_rows_refuse_are_not_added(self):
        self.assertEqual(len(self.t["refused"]), 13)            # and 5 of the trade's page
        for r in self.t["rows"]:
            if r["id"] in self.t["refused"]:
                with self.subTest(row=r["id"]):
                    self.assertTrue(still_said(r, self.t))
                    self.assertNotIn(words(r["proposal"].split(":", 1)[1]), flat(r["file"]))

    def test_a_row_amendment_1_marks_r_keeps_its_words_bold_included(self):
        """Amendment 1: R0912's four words go back, bold, where they were signed: the sentence ends "due;" again."""
        ids = {r["id"]: r for r in self.t["rows"]}
        self.assertEqual(sorted(AMENDED_R), ["R0912"])
        for rid, why in AMENDED_R.items():
            r = ids[rid]
            with self.subTest(row=rid):
                self.assertEqual((r["mark"], r["proposal"]), ("A", "to code"), "signed A, to code")
                self.assertTrue(why.startswith("amendment 1: R (%s:" % r["file"]), why)
                self.assertIsNotNone(bold_span(r["words"]).search(read(r["file"])), "bold, as signed")
                self.assertIn(words(r["words"]), flat(r["file"]))
        self.assertIn("or says none is due; one repository a housekeeping. It starts none",
                      flat("method/housekeeping.md"))

    def test_c72_and_c82_change_nothing(self):
        for e in self.t["edits"]:
            if e["id"] in ("C72", "C82"):
                self.assertIn(words(e["old"]), flat(e["file"]), e["id"])
                self.assertNotIn(words(e["new"]), flat(e["file"]), e["id"])

    def test_c72_and_c82_change_no_byte(self):
        """The enforcement review, finding 5: their old words as the table quotes them are in the raw file, and their
        new words are not."""
        seen = []
        for e in self.t["edits"]:
            if e["id"] in ("C72", "C82"):
                seen.append(e["id"])
                with self.subTest(row=e["id"]):
                    self.assertIn(e["old"], read(e["file"]))
                    self.assertNotIn(e["new"], read(e["file"]))
        self.assertEqual(sorted(seen), ["C72", "C82"])

    def test_new_hook_rows_keep_their_words(self):
        rows = [r for r in self.t["rows"] if r["proposal"] == "new hook"]
        self.assertEqual(len(rows), 17)                       # and 1 of the trade's page
        for r in rows:
            self.assertTrue(still_said(r, self.t), r["id"])

    def test_a_stopped_row_keeps_its_words_and_says_what_applying_it_would_leave(self):
        ids = {r["id"]: r for r in self.t["rows"]}
        for rid, why in STOPPED.items():
            with self.subTest(row=rid):
                r = ids[rid]
                self.assertTrue(why.startswith(r["file"] + ":"), why)
                if bold_off(r):     # its span is not on the page: a correction signed A on that file took it
                    self.assertIsNone(bold_span(r["words"]).search(read(r["file"])))
                    named = re.search(r"\bC\d+\b", why).group(0)
                    self.assertIn((named, r["file"]), {(e["id"], e["file"]) for e in self.t["edits"]
                                                       if applied_edit(e, self.t)})
                    continue
                self.fail("only a label row is stopped now (the rulings of 2026-12-11): " + rid)

    def test_a_stopped_file_is_as_it_was_signed_but_for_its_label_rows_bold(self):
        frozen, t = TheGuard.frozen(), signed_table_read()
        self.assertEqual(STOPPED_FILES, {}, "the rulings of 2026-12-11 leave no file stopped")
        for f, rows in STOPPED_FILES.items():
            then = T.signed_text(f)
            self.assertEqual(hashlib.sha256(then.encode("utf-8")).hexdigest(), frozen[f], f)
            self.assertEqual(read(f), bold_taken_off(then, f, t), f)
            self.assertLessEqual(set(rows), set(STOPPED))


# Keep rows whose words a correction signed A on their file rewrote, with the correction (the enforcement review,
# finding 2): the row's words, that correction applied, are on the page.
REWRITTEN = {
    "R0034": ("C20",), "R0048": ("C17",), "R0072": ("C22",), "R0073": ("C22",), "R0181": ("C25",), "R0203": ("C23",),
    "R0212": ("C26",), "R0232": ("C16",), "R1464": ("C90",), "R0470": ("C10",),
    "R0508": ("C88",), "R1483": ("C87",), "R1485": ("C91",), "R0550": ("C1",), "R0605": ("C83",), "R1497": ("C78",),
    "R0649": ("C76",), "R0668": ("C73",), "R0679": ("C79",), "R0682": ("C77",), "R1510": ("C85",),
    "R0688": ("C34",), "R0786": ("C36",), "R0818": ("C43",), "R0844": ("C31",), "R1550": ("C31",), "R1553": ("C41",),
    "R0863": ("C39",), "R1560": ("C19",), "R1561": ("C19",), "R0949": ("C32",), "R0950": ("C33",), "R1575": ("C31",),
    "R1594": ("C50",), "R1603": ("C54",), "R1163": ("C55",), "R1167": ("C52",), "R1168": ("C56",), "R1193": ("C53",),
    "R1202": ("C64",), "R1230": ("C65",), "R1617": ("C93",), "R1266": ("C93",), "R1622": ("C58",), "R1644": ("C69",),
    "R1645": ("C69",), "R1368": ("C67",), "R1376": ("C69",), "R1653": ("C69",), "R1391": ("C68",),
    "R1401": ("C69", "C70"),
}
# Keep rows whose words run across list items or into a code block: flat() starts a pilcrow at each item, so they are
# found in the file's whole text, unchanged.
ACROSS_ITEMS = {
    "R0140": "agents/millwright/charter.md:73: 'A request is for:' and its three items",
    "R0724": "method/change-orders.md:29: the change order's example, a heading and its list",
    "R0725": "method/change-orders.md:33: the same example, its requirement and example:: line",
    "R0726": "method/change-orders.md:63: the same example, a new section",
}

# Keep rows a later release's brief changed on purpose: the old words are gone and the new ones are on the page.
# v20.5 (K6): the millwright repairs the kit inside the owner's window (bin/tests/test_v20_5_repair.py, Charter).
RELEASED = {
    # v2.0.0 (part 3, K1): a run in an order's copy is proved by what is on the path before it
    "R1415": ("v2.0.0", "PYTHONPATH={{kit}}/testing:$PYTHONPATH python -m pytest -p factory_req."),
    "R0110": ("v20.5", "**You have five jobs, and only these:**"),
    # v2.0.0 (part 6, K1): the millwright files a repair and the kit applies it, with no window
    "R0111": ("v2.0.0", "**You never author a change to the kit by hand,**"),
    "R0148": ("v2.0.0", "**What it refuses is reported, not made:**"),
    "R0150": ("v20.5", "**Edit the kit by hand, or push to its repository.**"),
    # v22.2: the order-inspector proposes and the kit files its answer (bin/tests/test_v22_2_inspections.py)
    "R0014": ("v22.2", "**You rule on the board, `factory board rule <wo> --answer <file>`,"),
    "R0704": ("v22.2", "[--covers <requirement>,...] [--risk <which>] [--text \"<text>\"]` | a work order,"),
    "R1005": ("v22.2", "which return findings, never a ruling. No subagent runs `factory board rule`.**"),
    "R1582": ("v22.2", "the tests commit and the one before it, light or strict | each test: accepted,"),
    "R1007": ("v22.2", "**Propose the verdict from what it returns.**"),
    "R1585": ("v22.2", "Every test accepted: `confirm`."),
    "R1587": ("v22.2", "both are inspected the same way."),
    "R1013": ("v22.2", "**Brief one `code-checker` for the order where it is light, one for each requirement of the order "
                       "where it is strict,**"),
    "R1017": ("v22.2", "**Then propose: `confirm`, or `deny` with every fault.**"),
    "R1021": ("v22.2", "**Propose: confirm only if each meets its requirement there.**"),
    "R1590": ("v22.2", "Otherwise `deny` with each requirement that does not and where;"),
    # v2.0.0 (part 1, K2 and K3): the names (method/naming.md is the one page; tests/test_v2_0_0_names.py)
    "R0614": ("v2.0.0", "**File it in the recipient's mailbox as `YYYY-MM-DD-<sender>[-<t212 or wo27>]-<slug>.md`:**"),
    "R0615": ("v2.0.0", "**No other word looks like a number, `t3` or `wo7`**"),
    "R0620": ("v2.0.0", "**Name a run request by its number, `run57`, once it has one,**"),
    "R0748": ("v2.0.0", "gap115` among its headers names each gap it fills,"),
    "R0968": ("v2.0.0", "**Every request gets a number, `run57`, the first time the owner's console sees it:**"),
    "R0989": ("v2.0.0", "**A letter about an order or a task carries its number in the filename,**"),
    "R0990": ("v2.0.0", "**Every name, and what a commit's message names, is `method/naming.md`.**"),
    "R1598": ("v2.0.0", "| Does it touch more than one room? | a task for each room, this one its own part | one task |"),
    "R1169": ("v2.0.0", "id: p1-clock1 phase: 1"),
    "R1181": ("v2.0.0", "id: p1-t2-builders goal: \"[[p1-clock1]]\""),
    # v2.0.0 (part 3): each order in its own copy, merged by the kit
    "R0256": ("v2.0.0", "**A piece that needs another order's result is linked after it,** and so is one that changes the same part of the code; any other is free."),
    "R1565": ("v2.0.0", "the inspector's merge order checks it."),
    "R1599": ("v2.0.0", "| Does a piece need another order's result, or change the same part of the code as one? | linked after that order | a free order |"),
    "R1618": ("v2.0.0", "- The order goes to the inspector's list; the kit merges what it confirms, and sends back what does not fit (`method/merging.md`)."),
    # v2.0.0 (part 4, K2): short orders (bin/tests/test_v2_0_0_short_orders.py)
    "R0206": ("v2.0.0", "**An order says what must be true when it is done, never how:**"),
    "R0210": ("v2.0.0", "What its room needs to know goes there,"),
    "R0211": ("v2.0.0", "**never in a letter.**"),
    "R1097": ("v2.0.0", "What the room needs to know goes in the order,"),
    "R1098": ("v2.0.0", "**never in a letter.**"),
    # v2.0.0 (part 5, K5): the MCP server only reads: no design session signs a letter, and the ruling's form is the owner's
    "R0478": ("v2.0.0", "If two decisions collide, say so in your digest."),
    "R1493": ("v2.0.0", "vault/ planner/ inspector/ issues/ <room>/ runs/"),
    "R0637": ("v2.0.0", "The owner sends decisions and goals to the vault under any stem but a work package, an inspection or an emergency."),
    "R1503": ("v2.0.0", "ruling.md shows the body of a ruling."),
    "R1504": ("v2.0.0", "| ruling.md | the owner's answer to an open question, which the dashboard files (v2.0.0), or a ruling of his by letter |"),
    "R0718": ("v2.0.0", "A design session writes one with the owner,"),
    "R1381": ("v2.0.0", "The digest lists what waits to be confirmed"),
    "R1385": ("v2.0.0", "A ruling of the owner's reaches you as one letter,"),
    # v2.0.0 (part 1, K4): a task lists the spec's own requirements, and their tests change with them
    "R1424": ("v2.0.0", 'The brief names the requirements the spec changed or dropped, or the task `replaces:`.'),
    "R0078": ("v2.0.0", '**A changed or deleted frozen test is accepted only if every requirement tagged on it is one of those;**'),
    "R0079": ("v2.0.0", 'A rewritten test fails on the current code.'),
    "R0201": ("v2.0.0", '**A change to built behaviour is a new task that lists the requirements the spec changed or dropped,**'),
    "R0278": ("v2.0.0", '**Each task lists requirements from the passages, by their spec IDs.**'),
    "R1145": ("v2.0.0", "**A requirement is one sentence with one ID, testable as written.** **A task lists the spec's by the spec's own ID,**"),
    "R1155": ("v2.0.0", '**When the spec changes a requirement, its tests change with it.**'),
    "R1157": ("v2.0.0", "**In the tests stage the test-maker rewrites that requirement's tests**"),
    "R1159": ("v2.0.0", '**A frozen test changes only if the order covers every requirement tagged on it, and the spec changed each'),
    "R1182": ("v2.0.0", '- clock-store-commits-r1 - clock-store-commits-r3 run:: owner'),
    "R1591": ("v2.0.0", "A test rewritten or retired in the accepted tests commit of a task whose spec requirement the spec changed or dropped"),
    "R1613": ("v2.0.0", 'Each is rewritten to the new words, failing on the current code, or retired where the behaviour goes away.'),
}
# v2.0.0 (part 1, K4): a rule whose signed reason no longer holds, with the words that say it now
RELEASED_REASONS = {
    "R1476": ("v2.0.0", "Name each one rewritten or retired, with its IDs: any other changed frozen test is refused."),
    "R1090": ("v2.0.0", "The words stay the spec's, and its orders give them."),
}


def overlap(a, b):
    """The length of the longest end of a that starts b, eight characters or more; 0 where there is none."""
    for k in range(min(len(a), len(b)), 7, -1):
        if a[-k:] == b[:k]:
            return k
    return 0


def rewritten(r, named, t):
    """(a pattern of the row's words with the named corrections applied, the corrections that changed them). An old
    span the row's words hold is replaced, a row inside an old span becomes its new words, an old span that runs on
    past either end of the row replaces the part they share, and an insertion goes where its note says. An old span of
    lines is read from the file at the signed commit."""
    cur, used = words(r["words"]), []
    for e in t["edits"]:
        if e["id"] not in named or e["file"] != r["file"] or not applied_edit(e, t):
            continue
        new = "" if e["new"] == "—" else words(e["new"])
        if e["old"] == "—":
            m = re.search(r"inserted (after|before) '([^']+)'", e["note"])
            at = words(m.group(2)) if m else None
            if at and at in cur:
                cur = cur.replace(at, at + "\0" + new if m.group(1) == "after" else new + " " + at, 1)
                used.append(e["id"])
            continue
        if e["old"].startswith("lines "):
            a, b = map(int, re.findall(r"\d+", e["old"]))
            old = words("\n".join(T.signed_text(e["file"]).split("\n")[a - 1:b]))
        else:
            old = words(e["old"])
        if old in cur:
            cur = cur.replace(old, new, 1)
        elif cur in old:
            cur = new
        elif overlap(cur, old):
            cur = cur[:-overlap(cur, old)] + new
        elif overlap(old, cur):
            cur = new + cur[overlap(old, cur):]
        else:
            continue
        used.append(e["id"])
    return re.compile("[,;]? ".join(map(re.escape, cur.split("\0")))), used    # an insertion may bring its comma


class AKeptRowKeepsItsWords(unittest.TestCase):
    """The enforcement review, finding 2: a kept rule reworded at the same length passed the suite. Each keep row's
    words are in its file, unless a correction signed A on that file rewrote them (REWRITTEN names it, and the words
    with it applied are on the page), or they run across list items or into a code block (ACROSS_ITEMS)."""

    def test_keep_rows_keep_their_words(self):
        t = signed_table_read()
        rows = [r for r in t["rows"] if r["proposal"] == "keep"]
        self.assertEqual(len(rows), 1014)                     # and 66 of the trade's page
        self.assertLessEqual(set(REWRITTEN) | set(ACROSS_ITEMS), {r["id"] for r in rows})
        self.assertEqual(set(REWRITTEN) & set(ACROSS_ITEMS), set())
        self.assertLessEqual(set(RELEASED), {r["id"] for r in rows} - set(REWRITTEN) - set(ACROSS_ITEMS))
        for r in rows:
            w, now = words(as_named_now(r["words"])), flat(r["file"])
            with self.subTest(row=r["id"], file=r["file"]):
                if r["id"] in RELEASED:
                    self.assertNotIn(w, now, "the words are back: take it out of RELEASED")
                    self.assertNotIn(w, whole(r["file"]))
                    self.assertIn(words(RELEASED[r["id"]][1]), whole(r["file"]))
                elif r["id"] in ACROSS_ITEMS:
                    self.assertTrue(ACROSS_ITEMS[r["id"]].startswith(r["file"] + ":"))
                    self.assertNotIn(w, now, "found whole now: take it out of ACROSS_ITEMS")
                    self.assertIn(w, whole(r["file"]))
                elif r["id"] in REWRITTEN:
                    self.assertNotIn(w, now, "not rewritten: take it out of REWRITTEN")
                    pattern, used = rewritten(r, REWRITTEN[r["id"]], t)
                    self.assertEqual(sorted(set(used)), sorted(REWRITTEN[r["id"]]),
                                     "each correction named is signed A on this file and rewrote these words")
                    self.assertTrue(pattern.search(now) or pattern.search(whole(r["file"])), pattern.pattern)
                else:
                    self.assertIn(w, now)


class TheRulingsOf20261211(unittest.TestCase):
    """The owner's rulings of 2026-12-11 on the rows step 2 had stopped: each fragment row's whole sentence is cut, the
    vault's charter and spec-system.md take their other rows, and the test-inspector keeps the v19.4 limit of 500."""

    def setUp(self):
        self.t = signed_table_read()
        self.ids = {r["id"]: r for r in self.t["rows"]}

    def test_every_row_once_stopped_is_ruled_and_only_label_rows_stay_stopped(self):
        self.assertEqual(sorted(RULED), sorted(list(TAILS) + ["R0069", "R0083", "R0085"]))
        for rid, why in RULED.items():
            with self.subTest(row=rid):
                self.assertTrue(why.startswith("ruled 2026-12-11: "), why)
                self.assertIn("(%s:" % self.ids[rid]["file"], why)
                self.assertNotIn(rid, STOPPED)
        self.assertEqual([rid for rid in STOPPED if not bold_off(self.ids[rid])], [])
        self.assertEqual(STOPPED_FILES, {})

    def test_a_fragment_row_s_whole_sentence_is_gone_with_what_named_only_it(self):
        """The signed text around the cut sentence closes up: the five words before it run on into the five after
        (less the "-" of a bullet that empties), and the tail and any sentence named only by it occur once less."""
        for rid, tail in sorted(TAILS.items()):
            r = self.ids[rid]
            then, now = T.flat(T.signed_text(r["file"])), flat(r["file"])
            for o in self.t["rows"]:    # the words other rows moved to code took out (R0966 just before R0967)
                if (o["file"] == r["file"] and o["id"] not in TAILS and applied_row(o, self.t)
                        and o["proposal"] in ("to code", "drop")):
                    then = then.replace(" " + words(o["words"]), "", 1)
            with self.subTest(row=rid):
                self.assertEqual(r["proposal"], "to code")
                self.assertTrue(applied_row(r, self.t))
                cut = " ".join(words(x) for x in [r["words"], tail] + [self.ids[o]["words"] for o in SAME_SENTENCE.get(
                    rid, ())] + [WHOLE_SENTENCE.get(rid, "")] if x)
                self.assertEqual(then.count(cut), 1, cut)
                if rid in sum(SAME_SENTENCE.values(), ()):
                    continue
                i = then.index(cut)
                before, after = then[:i].split()[-5:], then[i + len(cut):].split()[:5]
                if rid in EMPTIED.get(r["file"], ((), 0))[0]:
                    self.assertEqual(before[-2:], ["¶", "-"])
                    before = then[:i].split()[:-2][-5:]
                self.assertIn(" ".join(before + after), now)
                if rid in WHOLE_SENTENCE:
                    part = words(WHOLE_SENTENCE[rid])
                    self.assertEqual(now.count(part), then.count(part) - 1, part)

    def test_a_ruled_reason_is_not_added_and_its_rule_kept(self):
        for rid, why in sorted(RULED.items()):
            if rid in TAILS:
                continue
            r = self.ids[rid]
            with self.subTest(row=rid):
                self.assertTrue(why.startswith(LIMIT), why)
                self.assertTrue(r["proposal"].startswith("reason:"))
                self.assertIn(words(r["words"]), flat(r["file"]))
                self.assertNotIn(words(r["proposal"].split(":", 1)[1]), flat(r["file"]))
                self.assertLessEqual(len(read(r["file"]).split()), 500)

    def test_the_vault_s_charter_and_spec_system_take_their_signed_rows(self):
        for f, cap in (("agents/vault/charter.md", 1500), ("method/spec-system.md", 2000)):
            rows = [r for r in self.t["rows"] if r["file"] == f and applied_row(r, self.t)]
            edits = [e for e in self.t["edits"] if e["file"] == f and applied_edit(e, self.t)]
            with self.subTest(file=f):
                self.assertTrue(rows and edits)
                self.assertNotEqual(read(f), bold_taken_off(T.signed_text(f), f, self.t))
                self.assertLess(len(read(f).split()), cap)


def amendment_marks():
    """{row: (file, line, old mark, new mark)} from amendment-1.md's mark tables, "| Row | File | Old mark | New mark |"."""
    out = {}
    with open(AMENDMENT, encoding="utf-8") as fh:
        for line in fh:
            m = re.fullmatch(r"\| (R\d{4}) \| `([^`]+)`:(\d+) \| ([^|]+?) \| ([^|]+?) \|", line.rstrip("\n"))
            if m:
                out[m.group(1)] = (m.group(2), int(m.group(3)), m.group(4), m.group(5))
    return out


class TheAmendmentsMarks(unittest.TestCase):
    """Package 18, E2: the marks amendment 1 gives, read from its tables, are the ones this test applies (RULED, TAILS,
    WHOLE_SENTENCE, SAME_SENTENCE, AMENDED_R, AMENDED_SPAN, STOPPED), each row in its file at its line, so the test and
    the signed amendment cannot part."""

    def setUp(self):
        self.t = signed_table_read()
        self.ids = {r["id"]: r for r in self.t["rows"]}
        self.marks = amendment_marks()

    def rows(self, test):
        return {rid for rid, (f, n, old, new) in self.marks.items() if test(old, new)}

    def test_each_row_s_file_and_old_mark_are_the_signed_table_s(self):
        self.assertEqual(len(self.marks), 18)
        kinds = {"A (to code)": lambda r: r["proposal"] == "to code",
                 "A (reason)": lambda r: r["proposal"].startswith("reason:"),
                 "A (label, bold off)": bold_off}
        for rid, (f, n, old, new) in sorted(self.marks.items()):
            r = self.ids[rid]
            with self.subTest(row=rid):     # a label row is signed A by the block mark (table.md, line 9)
                self.assertEqual((r["file"], r["mark"]), (f, "" if r["proposal"] == "label" else "A"))
                self.assertTrue(kinds[old](r), old)

    def test_a_row_cut_whole_is_ruled_cut_with_its_tail(self):
        cut = self.rows(lambda old, new: new.startswith("C: the whole sentence leaves"))
        self.assertEqual(cut, set(TAILS))
        self.assertEqual(cut, {rid for rid, why in RULED.items() if why.startswith(CUT)})
        for rid in sorted(cut):
            with self.subTest(row=rid):
                self.assertIn("(%s:%d)" % self.marks[rid][:2], RULED[rid])

    def test_the_sentence_after_and_one_sentence_are_the_test_s(self):
        text = " ".join(read("docs/build/v19.7/amendment-1.md").split())
        after = self.rows(lambda old, new: "and the sentence after it" in new)
        self.assertEqual(after, set(WHOLE_SENTENCE))
        for rid in after:
            self.assertIn(WHOLE_SENTENCE[rid], text)
        same = {rid: tuple(re.findall(r"\bwith (R\d{4})", new)) for rid, (f, n, old, new) in self.marks.items()
                if re.search(r"\bwith R\d{4}", new)}
        self.assertEqual(same, SAME_SENTENCE)

    def test_a_row_marked_r_is_ruled_or_amended_r(self):
        limit = self.rows(lambda old, new: new == "R" and old == "A (reason)")
        self.assertEqual(limit, {rid for rid, why in RULED.items() if why.startswith(LIMIT)})
        for rid in sorted(limit):
            with self.subTest(row=rid):
                self.assertIn("(%s:%d)" % self.marks[rid][:2], RULED[rid])
        amended = self.rows(lambda old, new: new == "R" and old == "A (to code)")
        self.assertEqual(amended, set(AMENDED_R))
        for rid in sorted(amended):
            with self.subTest(row=rid):
                self.assertTrue(AMENDED_R[rid].startswith("amendment 1: R (%s:%d)" % self.marks[rid][:2]))

    def test_the_labels_and_the_row_unchanged_are_the_test_s(self):
        span = {rid: re.fullmatch(r"bold off on (C\d+)'s words", new).group(1)
                for rid, (f, n, old, new) in self.marks.items() if new.startswith("bold off on ")}
        self.assertEqual(span, {rid: c for rid, (words_, c) in AMENDED_SPAN.items()})
        unchanged = self.rows(lambda old, new: new == "A, unchanged")
        self.assertEqual(unchanged, {"R0489"})
        for rid in unchanged:
            self.assertTrue(applied_row(self.ids[rid], self.t))
            self.assertNotIn(rid, set(RULED) | set(AMENDED_R) | set(STOPPED))
        self.assertEqual(set(self.marks), set(RULED) | set(AMENDED_R) | set(AMENDED_SPAN) | unchanged)
        nothing = read("docs/build/v19.7/amendment-1.md").split("\n## 8. ", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(set(re.findall(r"R\d{4}", nothing)), set(STOPPED))


class TheLabelRows(unittest.TestCase):
    """table.md, line 9: a label row signed A (the block mark) has its bold taken off or kept as its own row says.
    A bold-off row's words are on its page and not bold; a keep-bold row's span is bold still."""

    def setUp(self):
        self.t = signed_table_read()

    def test_a_bold_off_label_row_s_words_are_on_the_page_and_not_bold(self):
        rows = [r for r in self.t["rows"] if bold_off(r) and r["id"] not in STOPPED]
        self.assertEqual(len(rows), 302)                      # and 6 of the trade's page
        for r in rows:
            with self.subTest(row=r["id"], file=r["file"]):
                if r["id"] in LATER_LABELS:
                    self.assertNotIn(words(label_span(r)), flat(r["file"]))
                    continue
                self.assertIn(words(label_span(r)), flat(r["file"]))
                self.assertIsNone(bold_span(label_span(r)).search(read(r["file"])))

    def test_amendment_1_takes_the_bold_off_the_corrected_span(self):
        """R1380, R1397, R1400: C69 and C70 reworded the span, so the row's own words are gone; the corrected words
        are the label now, and lose their bold."""
        ids = {r["id"]: r for r in self.t["rows"]}
        fixed = {(e["id"], e["file"]) for e in self.t["edits"] if applied_edit(e, self.t)}
        for rid, (span, correction) in sorted(AMENDED_SPAN.items()):
            r = ids[rid]
            with self.subTest(row=rid):
                self.assertTrue(bold_off(r))
                self.assertIn((correction, r["file"]), fixed)
                self.assertNotIn(words(r["words"]), flat(r["file"]))
                self.assertEqual(flat(r["file"]).count(words(span)), 1)
                self.assertIsNone(bold_span(span).search(read(r["file"])))

    def test_a_keep_bold_label_row_is_bold_still(self):
        for r in self.t["rows"]:
            if r["proposal"] == "label" and (r["why"].startswith("keep bold") or "; keep bold" in r["why"]):
                with self.subTest(row=r["id"], file=r["file"]):
                    self.assertIsNotNone(bold_span(r["words"]).search(read(r["file"])))


class WordsAgainstTheCaps(unittest.TestCase):
    """Each file's words (split on white space) against the table's As marked, less what a stopped row leaves in;
    every capped file strictly under its cap. The figures are logged in docs/build/PROGRESS.md and the CHANGELOG."""

    def expected(self, f, fig, t):
        if f in STOPPED_FILES:
            return fig["now"]
        n = fig["marked"]
        for r in t["rows"]:
            if r["file"] != f:
                continue
            # a stopped to-code row's words stay; a stopped reason's are not added; a stopped label row changes none
            if r["id"] in STOPPED and not bold_off(r):
                n += (-len(words(r["proposal"].split(":", 1)[1]).split()) if r["proposal"].startswith("reason:")
                      else len(words(r["words"]).split()))
            # a to-code row amendment 1 marks R keeps its words
            if r["id"] in AMENDED_R:
                n += len(words(r["words"]).split())
            # a reason ruled out is not added; a row cut whole takes the rest of its sentence, and what named only it
            if r["id"] in RULED and r["id"] not in TAILS:
                n -= len(words(r["proposal"].split(":", 1)[1]).split())
            n -= len(words(TAILS.get(r["id"], "")).split()) + len(words(WHOLE_SENTENCE.get(r["id"], "")).split())
        return n - EMPTIED.get(f, (None, 0))[1] + sum(w for _, w in LATER_WORDS.get(f, []))

    def test_each_file_s_words_and_cap(self):
        t = signed_table_read()
        self.assertEqual(len(t["figures"]), 50)              # and the trade's page
        for f, fig in sorted(t["figures"].items()):
            with self.subTest(file=f):
                n = len(read(f).split())
                self.assertEqual(n, self.expected(f, fig, t))
                if fig["cap"]:
                    self.assertLess(n, fig["cap"])

    def test_the_charters_and_the_protocol(self):
        caps = {"agents/%s/charter.md" % k: 1500 for k in ("inspector", "millwright", "planner", "room", "vault")}
        caps.update({"mail/PROTOCOL.md": 2000})
        caps.update({os.path.relpath(p, KIT): 2000 for p in glob.glob(os.path.join(KIT, "method", "*.md"))})
        for f, cap in sorted(caps.items()):
            with self.subTest(file=f):
                self.assertLess(len(read(f).split()), cap)


class NothingNamedIsMissing(unittest.TestCase):
    """Every path the three folders name in code marks (one under a kit folder, or a page by its bare name) exists, and
    every `factory` command they name is one the kit runs, with its `board` command."""
    TOP = ("agents", "method", "mail", "bin", "hooks", "testing", "docs", "upgrades", "monitor", "factory_mcp", "tests")
    NOT_KIT_PAGES = ("CLAUDE.md", "Home.md", "Rules.md", "Components.md", "Glossary.md")

    def test_every_path_and_command_named(self):
        sys.path.insert(0, os.path.join(KIT, "bin"))
        import factorycli
        board = read("bin/board.py")
        files = sorted(os.path.relpath(p, KIT) for d in FOLDERS
                       for p in glob.glob(os.path.join(KIT, d, "**", "*.md"), recursive=True))
        names = {os.path.basename(f) for f in files}
        missing = set()
        for f in files:
            for m in re.finditer(r"`([^`\n]+)`", read(f)):
                s = m.group(1).strip()
                if not s or re.search(r"[<>{}*\[\]$]|\.\.\.", s):
                    continue
                tok = s.split()[0]
                path = re.fullmatch(r"((?:%s)/[\w./-]+)" % "|".join(self.TOP), tok)
                if path:
                    if not os.path.exists(os.path.join(KIT, path.group(1).rstrip(".,:;"))):
                        missing.add((f, path.group(1)))
                elif re.fullmatch(r"[\w-]+\.md", s):
                    if s not in names and s not in self.NOT_KIT_PAGES and not re.match(r"\d|YYYY", s):
                        missing.add((f, s))
                else:
                    cmd = re.match(r"factory ([a-z][a-z-]*)(?: ([a-z][a-z-]*))?(?: ([a-z][a-z-]*))?", s)
                    if not cmd:
                        continue
                    if cmd.group(1) not in factorycli.COMMANDS:
                        missing.add((f, " ".join(s.split()[:2])))
                    elif cmd.group(1) == "board" and cmd.group(2):
                        sub = cmd.group(2) + (" " + cmd.group(3) if cmd.group(2) in ("add", "gap") and cmd.group(3)
                                              else "")
                        if '"%s"' % sub not in board:
                            missing.add((f, "factory board " + sub))
        self.assertEqual(sorted(missing - NAMED_BEFORE), [])
        self.assertLessEqual(NAMED_BEFORE, missing, "a name reported is still there until the owner rules")


# Package 18, E1: every file of the three folders as the second review read them (6715c36; unchanged at the owner's
# signature of amendment 1, 00e8734).
REVIEWED = os.path.join(V197, "files.sha256")
CHANGE_WITH_THE_RECORD = ("a file under agents/, method/ or mail/ differs from docs/build/v19.7/files.sha256: a later "
                          "release changes a file by changing the record in the same commit")
# The enforcement review's two same-length edits of a plain sentence no row lists (G7, G8).
PLAIN_EDITS = (("agents/planner/charter.md", "A phase opens and closes by the owner's sign.",
                "A phase opens and closes by the planner's sign."),
               ("agents/vault/scribe.md", "name any file you created for the vault to remove,",
                "name any file you created for the vault to keep,"))


def reviewed():
    """{path: sha256} from docs/build/v19.7/files.sha256; a line starting "#" is a comment."""
    out = {}
    with open(REVIEWED, encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.startswith("#"):
                digest, path = line.rstrip("\n").split("  ", 1)
                out[path] = digest
    return out


def unlike_the_record(now):
    """The paths whose hash in `now` is not the record's, a file added or removed included."""
    then = reviewed()
    return sorted(p for p in set(now) | set(then) if now.get(p) != then.get(p))


class TheGuard(unittest.TestCase):
    """Step 1's guard, turned into step 2's: a file under the three folders differs from its hash when step 1 began
    only where a signed row was applied to it, or it is agents/README.md (C7) or a skill rendered from a page. And
    each file is the one reviewed (docs/build/v19.7/files.sha256)."""

    @staticmethod
    def frozen(named=as_a_room):
        out = {}
        with open(FROZEN, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    digest, path = line.rstrip("\n").split("  ", 1)
                    out[named(path)] = digest
        return out

    @staticmethod
    def tree():
        out = {}
        for folder in FOLDERS:
            for root, dirs, files in os.walk(os.path.join(KIT, folder)):
                dirs[:] = sorted(d for d in dirs if d != "__pycache__")
                for name in files:
                    path = os.path.join(root, name)
                    with open(path, "rb") as fh:
                        out[os.path.relpath(path, KIT).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
        return out

    def test_only_the_files_the_signed_table_changes_differ(self):
        t = signed_table_read()
        now, then = self.tree(), self.frozen()
        changed = {p for p in set(now) | set(then) if now.get(p) != then.get(p)}
        touched = ({r["file"] for r in t["rows"] if applied_row(r, t)}
                   | {e["file"] for e in t["edits"] if applied_edit(e, t) and e["id"] not in ("C72", "C82")}
                   | {f for _, f, _ in t["cuts"]} | {"agents/room/implementation.md", "agents/README.md", ANEW}
                   | {r["file"] for r in t["rows"] if bold_off(r) and r["id"] not in STOPPED} | set(LATER_FILES))
        skills = {p for p in changed if re.fullmatch(r"agents/\w+/skills/[\w-]+/SKILL\.md", p)}
        self.assertEqual(sorted(changed - skills), sorted(touched | set(ADDED_FILES)))
        self.assertEqual(set(now), set(then) | set(ADDED_FILES), "no file added or removed")

    def test_a_changed_skill_is_the_rendering_of_its_page(self):
        """The enforcement review, finding 3: the guard let any skill file differ. Each one that changed is one
        bin/kitskills.py renders, and `kitskills.py check` finds every skill the rendering of its page."""
        sys.path.insert(0, os.path.join(KIT, "bin"))
        import contextlib
        import io
        import kitskills
        rendered = {os.path.relpath(kitskills.path_of(k, n), KIT).replace(os.sep, "/") for k, n in kitskills.SKILLS}
        now, then = self.tree(), self.frozen()
        skills = {p for p in set(now) | set(then) if now.get(p) != then.get(p) and "/skills/" in p}
        self.assertLessEqual(skills, rendered)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(kitskills.main(["check"]), 0, out.getvalue())

    def test_the_record_holds_every_file_of_the_three_folders(self):
        self.assertEqual({p.split("/", 1)[0] for p in self.frozen()}, set(FOLDERS))

    def test_the_three_folders_are_the_files_reviewed(self):
        """Package 18, E1: the files a row touched were held only by the rows' words, the joins around a cut and the
        word count, so a same-length edit of a plain sentence passed. docs/build/v19.7/files.sha256 holds every file
        of the three folders as reviewed; the tree is that record, byte for byte."""
        self.assertEqual({p.split("/", 1)[0] for p in reviewed()}, set(FOLDERS))
        self.assertEqual(unlike_the_record(self.tree()), [], CHANGE_WITH_THE_RECORD)

    def test_a_same_length_edit_of_a_plain_sentence_fails(self):
        """Package 18, E1: the two edits the enforcement review made, each the same number of words, in a sentence
        no row lists: the planner's phase sign and the scribe's files left for the vault."""
        for path, old, new in PLAIN_EDITS:
            text = read(path)
            with self.subTest(file=path):
                self.assertEqual(text.count(old), 1, old)
                self.assertEqual(len(old.split()), len(new.split()))
                now = self.tree()
                now[path] = hashlib.sha256(text.replace(old, new).encode("utf-8")).hexdigest()
                self.assertIn(path, unlike_the_record(now))


class TheBase(unittest.TestCase):
    """From step 1: docs/build/v19.7/base names the commit of v19.6's branch last merged in; the record is that
    commit's tree, and that commit came in by a merge, not made on this branch. V19_7_HEAD names the branch's own head
    in CI's history job, where the checkout is the pull request's merge."""

    def setUp(self):
        with open(BASE, encoding="utf-8") as fh:
            self.base = fh.read().strip()
        self.assertRegex(self.base, r"^[0-9a-f]{40}$")
        if git("cat-file", "-e", self.base + "^{commit}").returncode != 0:
            self.skipTest(T.no_history(self.base))

    def test_the_record_is_the_base_s_tree(self):
        listed = git("ls-tree", "-r", "--name-only", self.base, "--", *FOLDERS).stdout.decode().split()
        frozen = TheGuard.frozen(str)
        self.assertEqual(sorted(listed), sorted(frozen), "the record lists the base's files")
        for path, digest in frozen.items():
            blob = git("cat-file", "blob", "%s:%s" % (self.base, path)).stdout
            self.assertEqual(hashlib.sha256(blob).hexdigest(), digest, "%s differs from the base's" % path)

    def test_the_base_came_in_by_a_merge(self):
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", self.base, head).returncode, 0, "the base is in " + head)
        own = git("rev-list", "--first-parent", head).stdout.decode().split()
        self.assertNotIn(self.base, own, "the base is a commit merged in, never one made on this branch")


if __name__ == "__main__":
    unittest.main()
