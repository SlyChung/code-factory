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

GOAL_OF = {"clock-t1": "clock-g1", "clock-t2": "clock-g1", "clock-t3": "clock-g2", "clock-t4": "clock-g2",
           "clock-t5": "clock-g2", "clock-t6": "clock-g2"}


class Layout(Vault):
    def move(self, old, new):
        os.makedirs(os.path.dirname(self.P(new)), exist_ok=True)
        os.rename(self.P(old), self.P(new))

    def regroup(self):
        """The toy vault moved into the grouped layout."""
        for tid, gid in GOAL_OF.items():
            self.move("Board/Tasks/%s.md" % tid, "Board/Tasks/%s/%s.md" % (gid, tid))
        for tid in ("clock-t1", "clock-t2"):
            self.move("Conformance/%s.md" % tid, "Conformance/%s/%s.md" % (GOAL_OF[tid], tid))
        self.move("Questions/How Far May the Ledger Lag.md", "Questions/clock-g2/How Far May the Ledger Lag.md")
        self.move("Decisions/D-0001 Ticks Are UTC.md", "Decisions/Before phases/D-0001 Ticks Are UTC.md")
        self.move("Specs/The Tick Clock.md", "Specs/Clock/The Tick Clock.md")
        # a `check:: vault` line names paths, the one place the vault does: the move rewrites them in the same commit
        rel = "Board/Tasks/clock-g2/clock-t6.md"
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
                         sorted(["Board/Tasks/%s.md" % t for t in GOAL_OF] + ["Conformance/clock-t1.md", "Conformance/clock-t2.md",
                                 "Questions/How Far May the Ledger Lag.md", "Decisions/D-0001 Ticks Are UTC.md",
                                 "Specs/The Tick Clock.md"]))
        self.assertTrue(all(f["rule"] == "layout.ungrouped" for f in findings), findings)

    def test_the_command_exits_0_and_names_the_findings(self):
        import fleetcheck
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(fleetcheck.main(["vault"], out, err), 0, err.getvalue())
        self.assertIn("Board/Tasks/clock-t1.md:0: layout.ungrouped (a finding):", out.getvalue())
        self.assertIn("the vault passes, with 11 findings", out.getvalue())
        out = io.StringIO()
        self.assertEqual(fleetcheck.main(["vault", "--json"], out, err), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual((doc["ok"], len(doc["findings"])), (True, 11))

    def test_a_board_note_is_found_by_id_in_either_place(self):
        self.move("Board/Tasks/clock-t3.md", "Board/Tasks/clock-g2/clock-t3.md")     # half moved
        failures, _ = self.checked()
        self.assertEqual(failures, [])
        self.edit("Board/Tasks/clock-g2/clock-t3.md", "state: open", "state: nonsense")
        failures, _ = self.checked()
        self.assertTrue(any(f["rule"] == "board.malformed" and f["path"] == "Board/Tasks/clock-g2/clock-t3.md"
                            for f in failures), failures)


class Misfiled(Layout):
    def setUp(self):
        super().setUp()
        self.regroup()

    def assertOne(self, rule, path):
        failures, _ = self.checked()
        self.assertTrue(any(f["rule"] == rule and f["path"] == path for f in failures), failures)

    def test_a_task_under_another_goal_s_folder(self):
        self.move("Board/Tasks/clock-g2/clock-t3.md", "Board/Tasks/clock-g1/clock-t3.md")
        self.assertOne("layout.goal", "Board/Tasks/clock-g1/clock-t3.md")

    def test_a_conformance_note_under_another_goal_s_folder(self):
        self.move("Conformance/clock-g1/clock-t1.md", "Conformance/clock-g2/clock-t1.md")
        self.assertOne("layout.goal", "Conformance/clock-g2/clock-t1.md")

    def test_a_task_twice(self):
        shutil.copy(self.P("Board/Tasks/clock-g2/clock-t3.md"), self.P("Board/Tasks/clock-t3.md"))
        self.assertOne("board.duplicate", "Board/Tasks/clock-t3.md")

    def test_folders_that_are_not_the_layout_s(self):
        for rel in ("Board/Goals/clock-g1/x.md", "Board/Tasks/clock-g2/deeper/x.md", "Specs/Clock/Deeper/x.md",
                    "Specs/01 Clock/x.md", "Questions/shared/x.md", "Decisions/Misc/x.md", "Board/Tasks/no-such-goal/x.md"):
            self.write(rel, "---\ntype: note\ntags: [note]\n---\n\n# x\n")
        failures, _ = self.checked()
        got = {f["path"] for f in failures if f["rule"] == "layout.folder"}
        self.assertEqual(got, {"Board/Goals/clock-g1/", "Board/Tasks/clock-g2/deeper/", "Specs/Clock/Deeper/",
                               "Specs/01 Clock/", "Questions/shared/", "Decisions/Misc/", "Board/Tasks/no-such-goal/"})

    def test_questions_later_and_decisions_before_phases_are_the_layout_s(self):
        self.move("Questions/clock-g2/How Far May the Ledger Lag.md", "Questions/Later/How Far May the Ledger Lag.md")
        self.assertEqual(self.checked(), ([], []))

    def test_a_decision_under_a_goal_that_had_not_started_when_it_was_made(self):
        git = lambda *a, when=None: subprocess.run(  # noqa: E731
            ["git", "-C", self.vault] + list(a), check=True, capture_output=True,
            env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                     GIT_COMMITTER_EMAIL="t@example.invalid",
                     **({"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when} if when else {})))
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "the vault", when="2026-10-10T12:00:00+00:00")   # before clock-g2 started (10-21)
        self.move("Decisions/Before phases/D-0001 Ticks Are UTC.md", "Decisions/clock-g2/D-0001 Ticks Are UTC.md")
        git("add", "-A")
        git("commit", "-q", "-m", "filed", when="2026-10-25T12:00:00+00:00")       # the move is not its making
        self.assertOne("layout.decision-goal", "Decisions/clock-g2/D-0001 Ticks Are UTC.md")
        self.move("Decisions/clock-g2/D-0001 Ticks Are UTC.md", "Decisions/clock-g1/D-0001 Ticks Are UTC.md")
        failures, _ = self.checked()
        self.assertEqual([f for f in failures if f["rule"] == "layout.decision-goal"], [], "clock-g1 started 10-01")


class PathLinks(Layout):
    def test_a_link_by_path_is_a_finding_and_still_resolves(self):
        self.regroup()
        self.edit("Decisions/Before phases/D-0001 Ticks Are UTC.md", "[[The Tick Clock#^clock-store-commits]]",
                  "[[Specs/Clock/The Tick Clock#^clock-store-commits]]")
        failures, findings = self.checked()
        self.assertEqual(failures, [])
        self.assertEqual([(f["rule"], f["path"]) for f in findings],
                         [("layout.path-link", "Decisions/Before phases/D-0001 Ticks Are UTC.md")])


class ReadyQuestions(Layout):
    def ready(self, goal):
        import fleetcheck
        return [f for f in fleetcheck.ready(self.config(), goal) if f["rule"] == "ready.question"]

    def test_an_open_question_in_the_goal_s_folder_holds_it_a_settled_one_does_not(self):
        self.regroup()
        got = self.ready("clock-g2")
        self.assertEqual([f["path"] for f in got], ["Questions/clock-g2/How Far May the Ledger Lag.md"])
        self.edit("Questions/clock-g2/How Far May the Ledger Lag.md", "Open: is one tick",
                  "settled:: [[D-0001 Ticks Are UTC]]\n\nOpen: is one tick")
        self.assertEqual(self.ready("clock-g2"), [])

    def test_a_question_in_later_holds_no_goal(self):
        self.regroup()
        self.move("Questions/clock-g2/How Far May the Ledger Lag.md", "Questions/Later/How Far May the Ledger Lag.md")
        self.assertEqual(self.ready("clock-g2"), [])


if __name__ == "__main__":
    unittest.main()
