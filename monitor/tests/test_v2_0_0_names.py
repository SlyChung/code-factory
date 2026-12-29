"""v2.0.0 (part 1, K2): every screen lists the phases as they are done, 8, 8b, 9, 10, and a task under the phase it is in.

    python3 -m unittest discover -s tests -p 'test_v2_0_0_names.py'     (from monitor/)
"""
import os
import subprocess
import sys
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import work_sample as WS  # noqa: E402

PHASES = ["8", "8b", "9", "10"]


class PhasesInOrder(unittest.TestCase):
    def setUp(self):
        import work_source
        rec = WS.record()
        rec.goals, rec.tasks, rec.orders, rec.gaps, rec.phases = {}, {}, {}, {}, {}
        for k, n in enumerate(("10", "8b", "9", "8")):
            gid = "p%s-pumps" % n
            rec.goals[gid] = WS._goal(gid, "The pumps", n, "planned", reqs=("The pumps shall stop.",))
            tid = "p%s-t%d-pipes" % (n, 12 - k)
            rec.tasks[tid] = WS._task(tid, gid, "Stop them", "open", 1, reqs=("They stop.",))
            rec.phases["p" + n] = {"id": "p" + n, "number": n, "opened": None, "closed": None}
        carried = "p8-t2-pipes"                                    # filed in phase 8, worked in 8b now
        rec.tasks[carried] = WS._task(carried, "p8b-pumps", "Stop them all", "open", 1, reqs=("They all stop.",))
        self.doc = work_source.work(rec, [], WS.NOW, owners=("owner",), vault="keeper", agents=WS.AGENTS, costs={})

    def test_the_roadmap_the_board_and_the_planner_s_tasks(self):
        self.assertEqual([p["number"] for p in self.doc["phases"]], PHASES)
        self.assertEqual([g["phase"] for g in self.doc["goals"]], PHASES)
        self.assertEqual([(t["id"], t["phase"]) for t in self.doc["tasks"]], [
            ("p8-t9-pipes", "8"), ("p8-t2-pipes", "8b"), ("p8b-t11-pipes", "8b"), ("p9-t10-pipes", "9"),
            ("p10-t12-pipes", "10")])

    def test_the_board_s_goals_as_they_open(self):
        import board_source
        goals = {g: {"id": g, "state": "planned", "after": [], "target": None, "accomplished": None, "started": None}
                 for g in self.doc_goals()}

        class Problems:
            def add(self, *a):
                raise AssertionError(a)
        _, _, planned = board_source.order_goals(goals, Problems())
        self.assertEqual([g["id"] for g in planned], ["p%s-pumps" % n for n in PHASES])

    def test_a_note_of_a_task_given_away_is_that_task_s(self):
        import tempfile
        import lane_line
        import board
        with tempfile.TemporaryDirectory() as vault:
            for d in ("Conformance", "Board/Goals", "Board/Tasks"):
                os.makedirs(os.path.join(vault, d))
            for name, at in (("p3-t5-pipes", 50), ("p3-t5-builders", 40)):
                path = os.path.join(vault, "Conformance", name + ".md")
                with open(path, "w") as h:
                    h.write("---\ntype: conformance\n---\n")
                os.utime(path, (at, at))
            with open(os.path.join(vault, "Board", "Tasks", "p3-t5-builders.md"), "w") as h:
                h.write("")
            self.assertEqual(board.names_now(vault).now("t5"), "p3-t5-builders")
            self.assertEqual(lane_line.conformance_times(vault), {"p3-t5-builders": 50})

    def test_a_row_that_is_no_requirement_of_the_board_s_stops_no_figure(self):
        import tempfile
        import efficiency_records
        with tempfile.TemporaryDirectory() as vault:
            os.makedirs(os.path.join(vault, "Conformance"))
            with open(os.path.join(vault, "Conformance", "p1-t2-builders.md"), "w") as h:
                h.write("---\ntype: conformance\ntask: \"[[p1-t2-builders]]\"\n---\n\n| Requirement | Test | Result | Commit |\n"
                        "| --- | --- | --- | --- |\n| clock-store-commits-r2 | a::b | passing | abc1234 |\n")
            for args in (("init", "-q"), ("add", "-A"), ("-c", "user.name=x", "-c", "user.email=x@example.invalid", "-c",
                                                         "commit.gpgsign=false", "commit", "-qm", "x")):
                subprocess.run(["git", "-C", vault, *args], check=True, capture_output=True)
            self.assertIn("clock-store-commits-r2", efficiency_records.notes_history(vault)["requirements"])

    def test_a_long_history_reads_each_requirement_s_owner_a_few_times_only(self):
        import tempfile
        import unittest.mock as mock
        import efficiency_records
        with tempfile.TemporaryDirectory() as vault:
            os.makedirs(os.path.join(vault, "Conformance"))
            os.makedirs(os.path.join(vault, "Board", "Tasks"))
            for n in range(1, 41):
                with open(os.path.join(vault, "Board", "Tasks", "p1-t%d-builders.md" % n), "w") as h:
                    h.write("---\ntype: task\nid: p1-t%d-builders\ngoal: \"[[p1-clock]]\"\n---\n\n# A part\n\n## Requirements\n\n"
                            "- **t%d-r1** It keeps time. status:: written\n" % (n, n))
                with open(os.path.join(vault, "Conformance", "p1-t%d-builders.md" % n), "w") as h:
                    h.write("---\ntype: conformance\ntask: \"[[p1-t%d-builders]]\"\naccepted: abc%04d\n---\n\n"
                            "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n"
                            "| t%d-r1 | a::b | passing | abc%04d |\n" % (n, n, n, n))
            for args in (("init", "-q"), ("add", "-A"), ("-c", "user.name=x", "-c", "user.email=x@example.invalid", "-c",
                                                         "commit.gpgsign=false", "commit", "-qm", "x")):
                subprocess.run(["git", "-C", vault, *args], check=True, capture_output=True)
            real, asked = efficiency_records._owner, []
            with mock.patch.object(efficiency_records, "_owner", lambda rid: asked.append(rid) or real(rid)):
                got = efficiency_records.notes_history(vault)
            self.assertEqual(len(got["accepted"]), 40)
            self.assertEqual(got["requirements"]["t7-r1"][-1][1], "passing")
            self.assertLess(len(asked), 40 * 10)

    def test_a_task_s_agent_is_the_one_its_name_says(self):
        import board_source
        import factory_site as site

        class Board:
            crew = {"shop": "builders"}
        task = {"component": "shop", "state": "open"}
        kept, site.SITE.types = site.SITE.types, {"builders": "trade", "pipes": "trade", "keeper": "vault"}
        try:
            self.assertEqual(board_source.Derive.owners(Board(), dict(task, id="p3-t212-pipes")), ["pipes"])
            self.assertEqual(board_source.Derive.owners(Board(), dict(task, id="p3-t212-gone")), ["builders"])
        finally:
            site.SITE.types = kept

    def doc_goals(self):
        return sorted(g["id"] for g in self.doc["goals"])


if __name__ == "__main__":
    unittest.main()
