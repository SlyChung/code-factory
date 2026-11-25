#!/usr/bin/env python3
"""v18.5 (K6): `carried forward::` is read by the kit. A goal can close with a task still running, and the task keeps
moving in the goal that receives it.

  the line      on the giving goal's note: a task link, a hyphen, optionally the requirement in backticks, then free
                text (the first factory's form). The receiving goal is the one whose after: names the giving goal,
                unless the line ends `· to [[<goal>]]`
  the giver     may be accomplished with a task not done, or a requirement waiting on the owner's run, only if each is
                carried (board.accomplished; board.owner_run exempts a carried row)
  the receiver  is not accomplished until each task it received is done or carried again
  the floor     treats a carried task as the receiving goal's: started when that goal is working, before its own open
                tasks; not before; it is not left in a goal that is not working

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_carried.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetcheck as F  # noqa: E402
import test_v18_2_on_demand as OD  # noqa: E402

G1 = "Board/Goals/clock-g1.md"
G2 = "Board/Goals/clock-g2.md"


class TheLine(unittest.TestCase):
    def parse(self, *lines):
        sys.path.insert(0, os.path.join(F.KIT, "bin"))
        import vaultnotes
        return vaultnotes.parse_carried(list(lines))

    def test_the_first_factory_s_form_with_a_requirement(self):
        got, problems = self.parse("carried forward:: [[clock-t2]] - `clock-t2-r1` the fourteen-day side-by-side run")
        self.assertEqual(problems, [])
        self.assertEqual(got, [{"task": "clock-t2", "requirement": "clock-t2-r1", "to": None, "line": 1,
                                "why": "the fourteen-day side-by-side run"}])

    def test_without_a_requirement_and_with_another_receiver(self):
        got, problems = self.parse("# g", "", "carried forward:: [[clock-t2|the beat]] - still running · to [[clock-g5]]")
        self.assertEqual(problems, [])
        self.assertEqual(got, [{"task": "clock-t2", "requirement": None, "to": "clock-g5", "line": 3,
                                "why": "still running"}])

    def test_a_line_not_in_the_form_is_a_problem_with_its_line(self):
        got, problems = self.parse("carried forward:: clock-t2 is still running")
        self.assertEqual(got, [])
        self.assertEqual([p[0] for p in problems], [1])


class TheCheck(F.Vault):
    def undone(self, task="clock-t1", state="claimed"):
        self.edit("Board/Tasks/%s.md" % task, "state: done", "state: %s" % state)
        if task == "clock-t1":                     # its section is not built yet either
            self.edit("Specs/The Tick Clock.md", "state:: built · tasks:: [[clock-t1]]",
                      "state:: planned · tasks:: [[clock-t1]]")

    def carry(self, line):
        self.edit(G1, "## Tasks\n", "carried forward:: %s\n\n## Tasks\n" % line)

    def test_a_goal_accomplished_with_an_undone_task_fails(self):
        self.undone()
        self.assertFails("board.accomplished", G1, found="clock-t1")

    def test_carried_it_passes(self):
        self.undone()
        self.carry("[[clock-t1]] - the side-by-side run")
        self.assertEqual(self.failures(), [])

    def test_a_carried_owner_run_is_exempt(self):
        self.edit("Conformance/clock-t1.md", "| passing | 2b3c4d5 |", "| owner run | |")
        self.assertFails("board.owner_run", G1, found="clock-t1-r1")
        self.carry("[[clock-t1]] - `clock-t1-r1` the owner runs it after the side-by-side run")
        self.assertEqual(self.failures(), [])

    def test_the_receiving_goal_accomplished_with_it_undone_fails(self):
        self.undone()
        self.carry("[[clock-t1]] - the side-by-side run")
        for t in ("clock-t3", "clock-t4", "clock-t5", "clock-t6"):
            with open(self.P("Board/Tasks/%s.md" % t)) as h:
                text = h.read()
            import re
            self.write("Board/Tasks/%s.md" % t, re.sub(r"(?m)^state: .*$", "state: done", text, count=1))
        self.edit(G2, "state: working\n", "state: accomplished\naccomplished: 2026-11-20\n")
        got = self.assertFails("board.accomplished", G2, found="clock-t1")
        self.assertTrue(any("clock-g1" in f["found"] for f in got if f["path"] == G2), "it says where from")

    def test_a_line_that_names_a_task_of_another_goal_or_no_receiver(self):
        self.carry("[[clock-t3]] - not this goal's")
        self.assertFails("board.carried", G1, found="clock-t3")
        self.edit(G1, "carried forward:: [[clock-t3]] - not this goal's\n", "carried forward:: [[clock-t2]] - x · to [[clock-g9]]\n")
        self.assertFails("board.carried", G1, found="clock-g9")

    def test_a_requirement_of_another_task(self):
        self.carry("[[clock-t2]] - `clock-t1-r1` the wrong one")
        self.assertFails("board.carried", G1, found="clock-t1-r1")

    def test_a_line_not_in_the_form(self):
        self.carry("clock-t2 is still running")
        self.assertFails("board.carried", G1, found="carried forward::")


class TheReadiness(TheCheck):
    """The readiness check's output lists what a goal receives."""

    def run_main(self, *argv):
        import io
        import fleetcheck
        out, err = io.StringIO(), io.StringIO()
        old = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.toml
        try:
            code = fleetcheck.main(list(argv), out=out, err=err)
        finally:
            if old is None:
                os.environ.pop("FACTORY_TOML", None)
            else:
                os.environ["FACTORY_TOML"] = old
        return code, out.getvalue()

    def test_it_lists_what_the_goal_receives(self):
        self.undone()
        self.carry("[[clock-t1]] - `clock-t1-r1` the side-by-side run")
        import fleetcheck
        self.assertEqual(fleetcheck.receives(self.config(), "clock-g2"),
                         [{"task": "clock-t1", "from": "clock-g1", "requirement": "clock-t1-r1",
                           "why": "the side-by-side run"}])
        code, out = self.run_main("vault", "--ready", "clock-g2")
        self.assertIn("clock-g2 receives clock-t1 (`clock-t1-r1`) from clock-g1: the side-by-side run", out)
        code, out = self.run_main("vault", "--ready", "clock-g2", "--json")
        import json
        self.assertEqual(json.loads(out)["receives"][0]["task"], "clock-t1")


for _name in [n for n in dir(TheCheck) if n.startswith("test")]:
    setattr(TheReadiness, _name, None)


class ThePage(unittest.TestCase):
    def test_vault_layout_says_where_a_carried_task_stays_and_the_line(self):
        with open(os.path.join(F.KIT, "method", "vault-layout.md")) as h:
            text = h.read()
        self.assertLess(len(text.split()), 2000)
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("A task carried to the next goal stays filed under the goal that gave it", flat)
        self.assertIn("carried forward:: [[<task>]] - `<requirement>` <why>", flat)
        self.assertIn("· to [[<goal>]]", flat)


class TheFloor(OD.OnDemand):
    def giver(self, to, state="accomplished"):
        goals = os.path.join(self.vault, "Board", "Goals")
        with open(os.path.join(goals, "clock-g0.md"), "w") as h:
            h.write("---\ntype: goal\nid: clock-g0\nstate: %s\ntags: [goal]\n---\n\n# clock-g0\n\n"
                    "carried forward:: [[clock-t9]] - `clock-t9-r1` the side-by-side run · to [[%s]]\n" % (state, to))
        self.task_note("clock-t9", goal="clock-g0", rank=9)

    def test_started_when_the_receiving_goal_is_working_before_its_own_open_tasks(self):
        self.giver("clock-g1")
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertIn("clock-t9", self.started[0][1])
        self.assertEqual(self.task_state("clock-t2"), "open")
        import floor
        self.assertNotIn("clock-t9", floor.left_elsewhere(self.config()))

    def test_a_planned_carried_task_opens_when_the_receiving_goal_is_working(self):
        self.giver("clock-g1")
        self.task_note("clock-t9", goal="clock-g0", state="planned", rank=9)
        import floor
        floor.opens_pass(self.config(), OD.NOW)
        floor.apply_writes(self.config(), OD.NOW)
        self.assertEqual(self.task_state("clock-t9"), "open")

    def test_not_before(self):
        self.goal("clock-g5", "planned")
        self.giver("clock-g5")
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertIn("clock-t2", self.started[0][1])
        self.assertEqual(self.task_state("clock-t9"), "open")
        import floor
        self.assertIn("clock-t9", floor.left_elsewhere(self.config()))


for _name in [n for n in dir(OD.OnDemand) if n.startswith("test")]:    # its own tests, not OnDemand's again
    setattr(TheFloor, _name, None)


if __name__ == "__main__":
    unittest.main()
