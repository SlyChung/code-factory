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

G1 = "Board/Goals/p1-clock1.md"
G2 = "Board/Goals/p1-clock2.md"


class TheLine(unittest.TestCase):
    def parse(self, *lines):
        sys.path.insert(0, os.path.join(F.KIT, "bin"))
        import vaultnotes
        return vaultnotes.parse_carried(list(lines))

    def test_the_first_factory_s_form_with_a_requirement(self):
        got, problems = self.parse("carried forward:: [[p1-t2-builders]] - `t2-r1` the fourteen-day side-by-side run")
        self.assertEqual(problems, [])
        self.assertEqual(got, [{"task": "p1-t2-builders", "requirement": "t2-r1", "to": None, "line": 1,
                                "why": "the fourteen-day side-by-side run"}])

    def test_without_a_requirement_and_with_another_receiver(self):
        got, problems = self.parse("# g", "", "carried forward:: [[p1-t2-builders|the beat]] - still running · to [[p1-clock5]]")
        self.assertEqual(problems, [])
        self.assertEqual(got, [{"task": "p1-t2-builders", "requirement": None, "to": "p1-clock5", "line": 3,
                                "why": "still running"}])

    def test_the_first_factory_s_written_shape_no_spaces_the_suffix_and_a_comma(self):
        """The review of #39, item 2: the line as the first factory writes it (invented names)."""
        got, problems = self.parse("carried forward:: [[p1-t9-builders]]-`r3`, the side-by-side run")
        self.assertEqual(problems, [])
        self.assertEqual(got, [{"task": "p1-t9-builders", "requirement": "t9-r3", "to": None, "line": 1,
                                "why": "the side-by-side run"}])

    def test_the_suffix_with_spaces_and_the_whole_id_with_a_comma(self):
        got, problems = self.parse("carried forward:: [[p1-t9-builders]] - `r3` the side-by-side run",
                                   "carried forward:: [[p1-t9-builders]] -`t9-r4`, still running · to [[p1-clock5]]")
        self.assertEqual(problems, [])
        self.assertEqual([(g["requirement"], g["why"], g["to"]) for g in got],
                         [("t9-r3", "the side-by-side run", None), ("t9-r4", "still running", "p1-clock5")])

    def test_a_line_not_in_the_form_is_a_problem_with_its_line(self):
        got, problems = self.parse("carried forward:: p1-t2-builders is still running")
        self.assertEqual(got, [])
        self.assertEqual([p[0] for p in problems], [1])


class TheCheck(F.Vault):
    def undone(self, task="p1-t1-builders", state="claimed"):
        self.edit("Board/Tasks/%s.md" % task, "state: done", "state: %s" % state)
        if task == "p1-t1-builders":                     # its section is not built yet either
            self.edit("Specs/The Tick Clock.md", "state:: built · tasks:: [[p1-t1-builders]]",
                      "state:: planned · tasks:: [[p1-t1-builders]]")

    def carry(self, line):
        self.edit(G1, "## Tasks\n", "carried forward:: %s\n\n## Tasks\n" % line)

    def test_a_goal_accomplished_with_an_undone_task_fails(self):
        self.undone()
        self.assertFails("board.accomplished", G1, found="p1-t1-builders")

    def test_carried_it_passes(self):
        self.undone()
        self.carry("[[p1-t1-builders]] - the side-by-side run")
        self.assertEqual(self.failures(), [])

    def test_a_carried_owner_run_is_exempt(self):
        self.edit("Conformance/p1-t1-builders.md", "| passing | 2b3c4d5 |", "| owner run | |")
        self.assertFails("board.owner_run", G1, found="t1-r1")
        self.carry("[[p1-t1-builders]] - `t1-r1` the owner runs it after the side-by-side run")
        self.assertEqual(self.failures(), [])

    def test_the_receiving_goal_accomplished_with_it_undone_fails(self):
        self.undone()
        self.carry("[[p1-t1-builders]] - the side-by-side run")
        for t in ("p1-t3-builders", "p1-t4-builders", "p1-t5-builders", "p1-t6-builders"):
            with open(self.P("Board/Tasks/%s.md" % t)) as h:
                text = h.read()
            import re
            self.write("Board/Tasks/%s.md" % t, re.sub(r"(?m)^state: .*$", "state: done", text, count=1))
        self.edit(G2, "state: working\n", "state: accomplished\naccomplished: 2026-11-20\n")
        got = self.assertFails("board.accomplished", G2, found="p1-t1-builders")
        self.assertTrue(any("p1-clock1" in f["found"] for f in got if f["path"] == G2), "it says where from")

    def test_a_line_that_names_a_task_of_another_goal_carries_into_that_goal(self):
        """The review of #39, item 2: the work went into a later goal's task, which already lives where it will be done:
        the receiver is that task's own goal. Only a task that does not exist fails, and a receiver named that does not."""
        self.carry("[[p1-t3-builders]]-`r1`, the work went into the later task")
        self.assertEqual([f for f in self.failures() if f["rule"] == "board.carried"], [])
        self.edit(G1, "carried forward:: [[p1-t3-builders]]-`r1`, the work went into the later task\n",
                  "carried forward:: [[p1-t99-builders]] - no such task\n")
        self.assertFails("board.carried", G1, found="p1-t99-builders")
        self.edit(G1, "carried forward:: [[p1-t99-builders]] - no such task\n", "carried forward:: [[p1-t2-builders]] - x · to [[p1-clock9]]\n")
        self.assertFails("board.carried", G1, found="p1-clock9")

    def test_one_accomplished_goal_with_a_carried_task_another_goal_s_task_and_one_with_no_line(self):
        """Only the undone task with no line is reported."""
        self.undone()
        self.undone("p1-t2-builders")
        self.carry("[[p1-t1-builders]]-`r1`, the side-by-side run")
        self.edit(G1, "## Tasks\n", "carried forward:: [[p1-t3-builders]]-`r1`, the work went into the later task\n\n## Tasks\n")
        got = [f for f in self.failures() if f["path"] == G1]
        self.assertEqual([f["rule"] for f in got], ["board.accomplished"], got)
        self.assertIn("p1-t2-builders", got[0]["found"])
        self.assertNotIn("p1-t1-builders", got[0]["found"])
        self.assertNotIn("p1-t3-builders", got[0]["found"])

    def test_a_requirement_of_another_task(self):
        self.carry("[[p1-t2-builders]] - `t1-r1` the wrong one")
        self.assertFails("board.carried", G1, found="t1-r1")

    def test_a_line_not_in_the_form(self):
        self.carry("p1-t2-builders is still running")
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
        self.carry("[[p1-t1-builders]] - `t1-r1` the side-by-side run")
        import fleetcheck
        self.assertEqual(fleetcheck.receives(self.config(), "p1-clock2"),
                         [{"task": "p1-t1-builders", "from": "p1-clock1", "requirement": "t1-r1",
                           "why": "the side-by-side run"}])
        # v19.3 (K9): `--ready`, which printed it, retired with the readiness review; the list stays the check's
        code, out = self.run_main("vault", "--ready", "p1-clock2")
        self.assertEqual(code, 2)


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
        with open(os.path.join(goals, "p1-clock0.md"), "w") as h:
            h.write("---\ntype: goal\nid: p1-clock0\nstate: %s\ntags: [goal]\n---\n\n# p1-clock0\n\n"
                    "carried forward:: [[p1-t9-builders]] - `t9-r1` the side-by-side run · to [[%s]]\n" % (state, to))
        self.task_note("p1-t9-builders", goal="p1-clock0", rank=9)

    # v19.3 (K1, K10): "started when the receiving goal is working, before its own open tasks" and "not before" read
    # the orchestrator's job list, which retired with it; the planner's list is by phase (test_v19_3_planner.py,
    # Orders). What the floor does with a carried task, its state and where it is left, stays here.
    def test_a_carried_task_to_a_working_goal_is_not_left_elsewhere(self):
        self.giver("p1-clock1")
        import floor
        self.assertEqual(self.task_state("p1-t2-builders"), "open")
        self.assertNotIn("p1-t9-builders", floor.left_elsewhere(self.config()))

    def test_a_planned_carried_task_opens_when_the_receiving_goal_is_working(self):
        self.giver("p1-clock1")
        self.task_note("p1-t9-builders", goal="p1-clock0", state="planned", rank=9)
        import floor
        floor.opens_pass(self.config(), OD.NOW)
        floor.apply_writes(self.config(), OD.NOW)
        self.assertEqual(self.task_state("p1-t9-builders"), "open")

    def test_a_line_naming_another_goal_s_task_moves_nothing(self):
        """The review of #39, item 2: the task already lives in the goal that will do it; the floor does not send it to
        the goal whose after: names the giver."""
        goals = os.path.join(self.vault, "Board", "Goals")
        with open(os.path.join(goals, "p1-clock0.md"), "w") as h:
            h.write("---\ntype: goal\nid: p1-clock0\nstate: accomplished\ntags: [goal]\n---\n\n# p1-clock0\n\n"
                    "carried forward:: [[p1-t2-builders]]-`r1`, the work went into the later task\n")
        with open(os.path.join(goals, "p1-clock5.md"), "w") as h:
            h.write('---\ntype: goal\nid: p1-clock5\nstate: planned\nafter: ["[[p1-clock0]]"]\ntags: [goal]\n---\n\n# p1-clock5\n')
        import floor
        self.assertIn(floor.carried_home(self.config()).get("p1-t2-builders"), (None, "p1-clock1"))

    def test_to_a_goal_not_yet_working_it_is_left_elsewhere(self):
        self.goal("p1-clock5", "planned")
        self.giver("p1-clock5")
        import floor
        self.assertEqual(self.task_state("p1-t9-builders"), "open")
        self.assertIn("p1-t9-builders", floor.left_elsewhere(self.config()))


for _name in [n for n in dir(OD.OnDemand) if n.startswith("test")]:    # its own tests, not OnDemand's again
    setattr(TheFloor, _name, None)


if __name__ == "__main__":
    unittest.main()
