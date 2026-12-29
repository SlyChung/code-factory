"""v2.0.0 (part 1, K4): a requirement of the spec's that several tasks list, as the screens read it.

    python3 -m unittest discover -s tests -p 'test_v2_0_0_spec_board.py'     (from monitor/)
"""
import os
import subprocess
import tempfile
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)

RID = "clock-store-commits-r1"
SPEC = """# The Clock

## The store commits
state:: planned ^clock-store-commits

- When a tick has observations, the store shall make one commit. ^clock-store-commits-r1
"""


def note(tid, result):
    return ("---\ntype: conformance\ntask: \"[[%s]]\"\naccepted: abc1234\n---\n\n| Requirement | Test | Result | Commit |\n"
            "| --- | --- | --- | --- |\n| %s | a::b | %s | %s |\n" % (tid, RID, result, "abc1234" if result == "passing" else ""))


class OneRequirementOnTwoTasks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = tmp.name
        self.write("Specs/The Clock.md", SPEC)
        self.write("Board/Goals/p1-clock.md", "---\ntype: goal\nid: p1-clock\nphase: 1\nstate: planned\n---\n\n# p1-clock · The clock\n\n"
                   "## Requirements\n\n- The clock keeps time. ^p1-clock-r1\n")
        for n in (2, 10):
            tid = "p1-t%d-builders" % n
            self.write("Board/Tasks/%s.md" % tid, "---\ntype: task\nid: %s\ngoal: \"[[p1-clock]]\"\ncomponent: shop\nrank: 1\nstate: open\n"
                       "---\n\n# %s · A part\n\n## Requirements\n\n- %s\n" % (tid, tid, RID))
            self.write("Conformance/%s.md" % tid, note(tid, "passing"))
        subprocess.run(["git", "init", "-q", self.vault], check=True, capture_output=True)
        self.commit()

    def commit(self):
        for args in (("add", "-A"), ("-c", "user.name=x", "-c", "user.email=x@example.invalid", "-c",
                                                     "commit.gpgsign=false", "commit", "-qm", "x")):
            subprocess.run(["git", "-C", self.vault, *args], check=True, capture_output=True)

    def write(self, rel, text):
        path = os.path.join(self.vault, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)

    def test_the_board_gives_the_spec_s_words(self):
        import board_source
        got = board_source.read_vault(self.vault)
        for n in (2, 10):
            r, = got["tasks"]["p1-t%d-builders" % n]["requirements"]
            self.assertEqual((r["id"], r["text"]), (RID, "When a tick has observations, the store shall make one commit."))

    def test_one_the_spec_dropped_is_said_so(self):
        import board_source
        path = os.path.join(self.vault, "Board", "Tasks", "p1-t10-builders.md")
        with open(path, "a") as h:
            h.write("  removed:: the spec drops it: its tests are retired\n")
        self.write("Specs/The Clock.md", "# The Clock\n")
        got = board_source.read_vault(self.vault)["tasks"]
        self.assertEqual(got["p1-t10-builders"]["requirements"][0]["text"], "removed from the spec: retire its tests")
        self.assertEqual(got["p1-t2-builders"]["requirements"][0]["text"], "in no spec page")

    def test_one_whose_tests_are_retired_neither_fails_nor_waits(self):
        import board_source
        self.write("Conformance/p1-t2-builders.md", note("p1-t2-builders", "failing"))
        os.unlink(os.path.join(self.vault, "Conformance", "p1-t10-builders.md"))
        for tid, more in (("p1-t2-builders", ""), ("p1-t10-builders", "  removed:: the spec drops it: its tests are retired\n")):
            path = os.path.join(self.vault, "Board", "Tasks", tid + ".md")
            with open(path) as h:
                text = h.read().replace("state: open", "state: done")
            with open(path, "w") as h:
                h.write(text + more)
        vault = board_source.read_vault(self.vault)
        self.assertEqual(board_source.Derive(vault).results[RID]["result"], "failing")
        vault["retired"] = {RID}
        self.assertNotIn(RID, board_source.Derive(vault).results)

    def test_a_done_task_is_not_broken_by_the_row_of_one_in_work(self):
        import board_source
        self.write("Conformance/p1-t10-builders.md", note("p1-t10-builders", "failing"))
        path = os.path.join(self.vault, "Board", "Tasks", "p1-t2-builders.md")
        with open(path) as h:
            text = h.read().replace("state: open", "state: done")
        with open(path, "w") as h:
            h.write(text)
        derive = board_source.Derive(board_source.read_vault(self.vault))
        rows = {t["id"]: derive.task_row(t) for t in derive.v["tasks"].values()}
        self.assertEqual([(rows[t]["broken"], rows[t]["requirements"][0]["result"]) for t in ("p1-t2-builders", "p1-t10-builders")],
                         [([], "passing"), ([], "failing")])
        with open(os.path.join(self.vault, "Conformance", "p1-t2-builders.md"), "w") as h:
            h.write(note("p1-t2-builders", "failing"))
        derive = board_source.Derive(board_source.read_vault(self.vault))
        self.assertEqual(derive.task_row(derive.v["tasks"]["p1-t2-builders"])["broken"], [RID])

    def test_the_goal_s_card_says_what_a_task_in_work_waits_for(self):
        import board_source
        self.write("Conformance/p1-t10-builders.md", note("p1-t10-builders", "owner run"))
        path = os.path.join(self.vault, "Board", "Tasks", "p1-t2-builders.md")
        with open(path) as h:
            text = h.read().replace("state: open", "state: done")
        with open(path, "w") as h:
            h.write(text)
        derive = board_source.Derive(board_source.read_vault(self.vault))
        goal = derive.v["goals"]["p1-clock"]
        self.assertEqual(derive.goal_card(goal, [derive.task_row(t) for t in derive.goal_tasks("p1-clock")])["waiting"], [RID])

    def test_a_task_nobody_started_shows_no_result_of_another_s(self):
        import board_source
        os.unlink(os.path.join(self.vault, "Conformance", "p1-t10-builders.md"))
        path = os.path.join(self.vault, "Board", "Tasks", "p1-t2-builders.md")
        with open(path) as h:
            text = h.read().replace("state: open", "state: done")
        with open(path, "w") as h:
            h.write(text)
        derive = board_source.Derive(board_source.read_vault(self.vault))
        self.assertEqual([derive.task_row(derive.v["tasks"]["p1-t%d-builders" % n])["requirements"][0]["result"] for n in (2, 10)], ["passing", None])

    def test_a_task_given_away_keeps_the_result_of_its_old_name(self):
        import board_source
        self.write("Conformance/p1-t10-builders.md", note("p1-t10-builders", "failing"))
        old = os.path.join(self.vault, "Board", "Tasks", "p1-t10-builders.md")
        with open(old) as h:
            self.write("Board/Tasks/p1-t10-smiths.md", h.read().replace("p1-t10-builders", "p1-t10-smiths"))
        os.unlink(old)
        derive = board_source.Derive(board_source.read_vault(self.vault))
        self.assertEqual(derive.task_row(derive.v["tasks"]["p1-t10-smiths"])["requirements"][0]["result"], "failing")

    def test_the_figures_read_the_newest_task_s_row(self):
        """t10 after t2, by number: its row counts, not the one written last."""
        import efficiency_records
        self.write("Conformance/p1-t2-builders.md", note("p1-t2-builders", "failing"))
        self.commit()
        got = efficiency_records.notes_history(self.vault)["requirements"]
        self.assertEqual(got[RID][-1][1], "passing")


if __name__ == "__main__":
    unittest.main()
