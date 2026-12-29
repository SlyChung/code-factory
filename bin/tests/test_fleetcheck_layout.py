#!/usr/bin/env python3
"""v15.2 (K2): `factory check vault` reads the vault laid out as method/vault-layout.md says, and the flat layout
during the move.

  Grouped   a folder per goal in Board/Tasks/, Conformance/, Questions/ (or Later/) and Decisions/ (or Before
            phases/); Specs/<Area>/: the grouped toy vault passes with no finding
  Flat      the toy vault as it was passes too: each flat note is a `layout.ungrouped` finding, never a failure, and
            the command exits 0
  Misfiled  a task under another goal's folder; a decision under a goal that had not started when it was first
            committed; a folder in an area, a numbered area, a question or decision folder that is no goal: failures
  Links     a link by path is a `layout.path-link` finding; it still resolves
  Ready     --ready finds the goal's open questions in Questions/<goal>/ as well as by link; a settled one (a
            `settled::` line naming its decision) holds nothing

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck_layout.py'
"""
import io
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
from test_fleetcheck import Vault  # noqa: E402

GOAL_OF = {"p1-t1-builders": "p1-clock1", "p1-t2-builders": "p1-clock1", "p1-t3-builders": "p1-clock2", "p1-t4-builders": "p1-clock2",
           "p1-t5-builders": "p1-clock2", "p1-t6-builders": "p1-clock2"}


class Layout(Vault):
    def move(self, old, new):
        os.makedirs(os.path.dirname(self.P(new)), exist_ok=True)
        os.rename(self.P(old), self.P(new))

    def regroup(self):
        """The toy vault moved into the grouped layout."""
        for tid, gid in GOAL_OF.items():
            self.move("Board/Tasks/%s.md" % tid, "Board/Tasks/%s/%s.md" % (gid, tid))
        for tid in ("p1-t1-builders", "p1-t2-builders"):
            self.move("Conformance/%s.md" % tid, "Conformance/%s/%s.md" % (GOAL_OF[tid], tid))
        self.move("Questions/How Far May the Ledger Lag.md", "Questions/p1-clock2/How Far May the Ledger Lag.md")
        self.move("Decisions/D-0001 Ticks Are UTC.md", "Decisions/Before phases/D-0001 Ticks Are UTC.md")
        self.move("Specs/The Tick Clock.md", "Specs/Clock/The Tick Clock.md")
        # a `check:: vault` line names paths, the one place the vault does: the move rewrites them in the same commit
        rel = "Board/Tasks/p1-clock2/p1-t6-builders.md"
        with open(self.P(rel)) as h:
            text = h.read()
        self.write(rel, text.replace("Specs/The Tick Clock.md", "Specs/Clock/The Tick Clock.md"))

    def checked(self, *paths):
        import fleetcheck
        findings = []
        failures = fleetcheck.check_vault(self.config(), list(paths) or None, findings=findings)
        return failures, findings


class Grouped(Layout):
    def test_the_grouped_toy_vault_passes_with_no_finding(self):
        self.regroup()
        self.assertEqual(self.checked(), ([], []))

    def test_the_flat_toy_vault_still_passes_its_flat_notes_are_findings(self):
        failures, findings = self.checked()
        self.assertEqual(failures, [])
        self.assertEqual(sorted(f["path"] for f in findings if f["rule"] == "layout.ungrouped"),
                         sorted(["Board/Tasks/%s.md" % t for t in GOAL_OF] + ["Conformance/p1-t1-builders.md", "Conformance/p1-t2-builders.md",
                                 "Questions/How Far May the Ledger Lag.md", "Decisions/D-0001 Ticks Are UTC.md",
                                 "Specs/The Tick Clock.md"]))
        self.assertTrue(all(f["rule"] == "layout.ungrouped" for f in findings), findings)

    def test_the_command_exits_0_and_names_the_findings(self):
        import fleetcheck
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(fleetcheck.main(["vault"], out, err), 0, err.getvalue())
        self.assertIn("Board/Tasks/p1-t1-builders.md:0: layout.ungrouped (a finding):", out.getvalue())
        self.assertIn("the vault passes, with 11 findings", out.getvalue())
        out = io.StringIO()
        self.assertEqual(fleetcheck.main(["vault", "--json"], out, err), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual((doc["ok"], len(doc["findings"])), (True, 11))

    def test_a_board_note_is_found_by_id_in_either_place(self):
        self.move("Board/Tasks/p1-t3-builders.md", "Board/Tasks/p1-clock2/p1-t3-builders.md")     # half moved
        failures, _ = self.checked()
        self.assertEqual(failures, [])
        self.edit("Board/Tasks/p1-clock2/p1-t3-builders.md", "state: open", "state: nonsense")
        failures, _ = self.checked()
        self.assertTrue(any(f["rule"] == "board.malformed" and f["path"] == "Board/Tasks/p1-clock2/p1-t3-builders.md"
                            for f in failures), failures)


class Misfiled(Layout):
    def setUp(self):
        super().setUp()
        self.regroup()

    def assertOne(self, rule, path):
        failures, _ = self.checked()
        self.assertTrue(any(f["rule"] == rule and f["path"] == path for f in failures), failures)

    def test_a_task_under_another_goal_s_folder(self):
        self.move("Board/Tasks/p1-clock2/p1-t3-builders.md", "Board/Tasks/p1-clock1/p1-t3-builders.md")
        self.assertOne("layout.goal", "Board/Tasks/p1-clock1/p1-t3-builders.md")

    def test_a_conformance_note_under_another_goal_s_folder(self):
        self.move("Conformance/p1-clock1/p1-t1-builders.md", "Conformance/p1-clock2/p1-t1-builders.md")
        self.assertOne("layout.goal", "Conformance/p1-clock2/p1-t1-builders.md")

    def test_a_task_twice(self):
        shutil.copy(self.P("Board/Tasks/p1-clock2/p1-t3-builders.md"), self.P("Board/Tasks/p1-t3-builders.md"))
        self.assertOne("board.duplicate", "Board/Tasks/p1-t3-builders.md")

    def test_folders_that_are_not_the_layout_s(self):
        for rel in ("Board/Goals/p1-clock1/x.md", "Board/Tasks/p1-clock2/deeper/x.md", "Specs/Clock/Deeper/x.md",
                    "Specs/01 Clock/x.md", "Questions/shared/x.md", "Decisions/Misc/x.md", "Board/Tasks/no-such-goal/x.md"):
            self.write(rel, "---\ntype: note\ntags: [note]\n---\n\n# x\n")
        failures, _ = self.checked()
        got = {f["path"] for f in failures if f["rule"] == "layout.folder"}
        self.assertEqual(got, {"Board/Goals/p1-clock1/", "Board/Tasks/p1-clock2/deeper/", "Specs/Clock/Deeper/",
                               "Specs/01 Clock/", "Questions/shared/", "Decisions/Misc/", "Board/Tasks/no-such-goal/"})

    def test_questions_later_and_decisions_before_phases_are_the_layout_s(self):
        self.move("Questions/p1-clock2/How Far May the Ledger Lag.md", "Questions/Later/How Far May the Ledger Lag.md")
        self.assertEqual(self.checked(), ([], []))

    def test_a_decision_under_a_goal_that_had_not_started_when_it_was_made(self):
        git = lambda *a, when=None: subprocess.run(  # noqa: E731
            ["git", "-C", self.vault] + list(a), check=True, capture_output=True,
            env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                     GIT_COMMITTER_EMAIL="t@example.invalid",
                     **({"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when} if when else {})))
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "the vault", when="2026-10-10T12:00:00+00:00")   # before p1-clock2 started (10-21)
        self.move("Decisions/Before phases/D-0001 Ticks Are UTC.md", "Decisions/p1-clock2/D-0001 Ticks Are UTC.md")
        git("add", "-A")
        git("commit", "-q", "-m", "filed", when="2026-10-25T12:00:00+00:00")       # the move is not its making
        self.assertOne("layout.decision-goal", "Decisions/p1-clock2/D-0001 Ticks Are UTC.md")
        self.move("Decisions/p1-clock2/D-0001 Ticks Are UTC.md", "Decisions/p1-clock1/D-0001 Ticks Are UTC.md")
        failures, _ = self.checked()
        self.assertEqual([f for f in failures if f["rule"] == "layout.decision-goal"], [], "p1-clock1 started 10-01")


class PathLinks(Layout):
    def test_a_link_by_path_is_a_finding_and_still_resolves(self):
        self.regroup()
        self.edit("Decisions/Before phases/D-0001 Ticks Are UTC.md", "[[The Tick Clock#^clock-store-commits]]",
                  "[[Specs/Clock/The Tick Clock#^clock-store-commits]]")
        failures, findings = self.checked()
        self.assertEqual(failures, [])
        self.assertEqual([(f["rule"], f["path"]) for f in findings],
                         [("layout.path-link", "Decisions/Before phases/D-0001 Ticks Are UTC.md")])


if __name__ == "__main__":
    unittest.main()
