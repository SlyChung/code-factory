#!/usr/bin/env python3
"""v16.2 (K2): `factory check vault --ready <goal>` takes its sections from the goal's tasks' `builds:` and from every
section its readiness review lists, so a goal still being planned, with few tasks or none, is held to the readiness
test on every section it leans on. Before, it read only what tasks build, and a goal with no tasks reported "the goal
has no tasks" and nothing else.

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck_ready_review.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetcheck_ready as R  # noqa: E402  (the module, so its own tests are not found here again)
from test_fleetcheck import Vault  # noqa: E402

GOAL, REVIEW_REL = R.GOAL, R.REVIEW_REL

CHIME = """---
type: spec
tags: [spec]
---

# The Chime

## The chime is quiet
state:: planned ^chime-volume

The chime is quiet, as [[D-0003 The Chime Is Quiet]] decided.

## The chime keeps hours
state:: planned ^chime-hours

The chime sounds from eight to eight, as [[D-0004 The Chime Keeps Hours]] decided.

## The chime waits for the ledger
state:: planned ^chime-lag

The chime sounds once the ledger has posted the tick ([[How Far May the Ledger Lag]]).
"""

def decision(title, by):
    return "---\ntype: decision\n%stags: [decision]\n---\n\n# %s\n\nWhy.\n" % (by, title)


G4 = GOAL.replace("clock-g3", "clock-g4").replace("- [[clock-t7]]\n", "").replace(
    'spec: ["[[The Tick Clock]]", "[[Clock to Bell]]"]', 'spec: ["[[The Chime]]"]')

REVIEW4 = """---
type: review
goal: "[[clock-g4]]"
tags: [review]
---

# clock-g4 readiness review

## Sections the goal leans on

- [[The Chime#^chime-volume]]
- [[The Chime#^chime-hours]]

## Settled

- [x] [[The Chime#^chime-lag]] ready

## Misses

- [[The Tick Clock#^clock-bell]] was found late; parked on clock-t7.
"""
R4 = "Design/clock-g4 readiness review.md"
CHIME_REL = "Specs/The Chime.md"


class ReviewSections(Vault):
    def setUp(self):
        super().setUp()                         # the toy vault, and test_fleetcheck_ready's ready goal clock-g3
        with open(self.P("Specs/The Tick Clock.md"), "a") as h:
            h.write(R.SECTION)
        self.write("Specs/Interfaces/Clock to Bell.md", R.INTERFACE)
        self.write("Decisions/D-0002 The Bell Rings Hourly.md", R.DECISION)
        self.write("Board/Goals/clock-g3.md", R.GOAL)
        self.write("Board/Tasks/clock-t7.md", R.TASK)
        self.write(REVIEW_REL, R.REVIEW)
        self.write(CHIME_REL, CHIME)
        self.write("Decisions/D-0003 The Chime Is Quiet.md", decision("D-0003 The Chime Is Quiet", ""))
        self.write("Decisions/D-0004 The Chime Keeps Hours.md", decision("D-0004 The Chime Keeps Hours", "by: owner\n"))
        self.write("Board/Goals/clock-g4.md", G4)
        self.write(R4, REVIEW4)

    def got(self, goal):
        import fleetcheck
        return [(f["rule"], f["path"]) for f in fleetcheck.ready(self.config(), goal)]

    def test_a_goal_with_no_tasks_fails_on_each_section_its_review_lists(self):
        got = self.got("clock-g4")
        self.assertIn(("ready.requirements", "Board/Goals/clock-g4.md"), got, "it still has no tasks")
        self.assertIn(("ready.approved", "Decisions/D-0003 The Chime Is Quiet.md"), got, "no by:")
        self.assertIn(("ready.approved", CHIME_REL), got, "the owner's call, not recorded")
        self.assertIn(("ready.question", CHIME_REL), got, "an open question")

    def test_each_found_once_and_a_miss_is_not_a_section_of_the_goal(self):
        import fleetcheck
        got = fleetcheck.ready(self.config(), "clock-g4")
        self.assertEqual(sum(1 for f in got if f["rule"] == "ready.question" and f["path"] == CHIME_REL), 1)
        self.assertFalse([f for f in got if "clock-bell" in f["found"]], "## Misses is not the goal's list")

    def test_a_section_listed_under_the_heading_is_listed(self):
        got = self.got("clock-g4")
        self.assertEqual([r for r in got if r[0] == "ready.listed"], [], "an item under 'Sections the goal leans on'")

    def test_fixed_they_pass(self):
        self.edit("Decisions/D-0003 The Chime Is Quiet.md", "type: decision\n", "type: decision\nby: vault\nby_default: true\n")
        self.edit(CHIME_REL, "as [[D-0004 The Chime Keeps Hours]] decided.\n",
                  "as [[D-0004 The Chime Keeps Hours]] decided.\napproved:: [[D-0004 The Chime Keeps Hours]]\n")
        self.edit(CHIME_REL, " ([[How Far May the Ledger Lag]])", "")
        got = self.got("clock-g4")
        self.assertEqual([r for r in got if r[0] in ("ready.approved", "ready.question", "ready.contract")], [], got)

    def test_a_section_a_built_goal_reads_but_does_not_build(self):
        self.edit(REVIEW_REL, "## Misses", "- [x] [[The Chime#^chime-hours]] leaned on\n\n## Misses")
        got = self.got("clock-g3")
        self.assertIn(("ready.approved", CHIME_REL), got)
        self.edit(REVIEW_REL, "- [x] [[The Chime#^chime-hours]] leaned on\n", "")
        self.assertEqual(self.got("clock-g3"), [], "clock-g3 alone is ready")


if __name__ == "__main__":
    unittest.main()
