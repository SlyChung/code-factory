#!/usr/bin/env python3
"""Tests for `factory check vault --ready <goal>` (v14, K3): the readiness review is the phase gate.

Each case copies the toy vault (test_fleetcheck.Vault) and adds a third goal, clock-g3, that is ready: its section names
its contract, which has shapes, examples and failure behaviour; the owner's call on it is recorded as `approved::`; its
goal states its setup and carries `reviewed::`; its readiness review lists everything, settled. Then one thing is
broken, and the check must name it. method/working-with-the-owner.md says what ready means.

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck_ready.py'
"""
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_fleetcheck import Vault  # noqa: E402

SECTION = """
## The clock rings a bell
state:: planned · tasks:: [[clock-t7]] · contracts:: [[Clock to Bell]] ^clock-bell

The clock rings the bell on the tick of every hour, as [[D-0002 The Bell Rings Hourly]] decided.
approved:: [[D-0002 The Bell Rings Hourly]]
"""

INTERFACE = """---
type: interface
tags: [spec, interface]
---

# Clock to Bell

## Shapes
state:: planned · tasks:: [[clock-t7]] ^bell-shapes

A ring is one line, `ring <hour>`.

## Examples
state:: planned · tasks:: [[clock-t7]] ^bell-examples

`ring 14` at the tick of 14:00.

## Failure behaviour
state:: planned · tasks:: [[clock-t7]] ^bell-failure

A bell that does not answer is rung once more on the next tick, then left.
"""

DECISION = """---
type: decision
by: owner
tags: [decision]
---

# D-0002 The Bell Rings Hourly

The bell rings once an hour, never on every tick: a bell on every tick is noise. Shapes
[[The Tick Clock#^clock-bell]].
"""

GOAL = """---
type: goal
id: clock-g3
spec: ["[[The Tick Clock]]", "[[Clock to Bell]]"]
target: 2026-12
after: ["[[clock-g1]]"]
state: planned
tags: [goal]
---

# clock-g3 · The clock rings the hour

reviewed:: 2026-11-02

setup::
  - environment: store
  - unit: clock-bell.service · store
  - crontab: bell-check · store
  - promotion: BELL_HOST · store

## Requirements

- The bell rings on the tick of every hour and on no other. ^clock-g3-r1

## Tasks

- [[clock-t7]]
"""

TASK = """---
type: task
id: clock-t7
goal: "[[clock-g3]]"
builds: ["[[The Tick Clock#^clock-bell]]"]
component: store
waits_for: []
rank: 1
state: planned
replaces: []
tags: [task]
---

# clock-t7 · The clock rings the bell

## Requirements

- The clock rings the bell once on the tick of each hour. ^clock-t7-r1

## Log

- 11-02 planned
"""

REVIEW = """---
type: review
goal: "[[clock-g3]]"
tags: [review]
---

# clock-g3 readiness review

- [x] [[The Tick Clock#^clock-bell]] ready
- [x] [[Clock to Bell]] ready: shapes, examples and what happens when the bell does not answer

## Gap hunt

Steps 1 to 8 run. Found: silent 1.

## Operations

None.

## Survey

- Is the bell's port open on the machine? For clock-t7, filed in the opening batch.

## Misses
"""

REVIEW_REL = "Design/clock-g3 readiness review.md"


class Ready(Vault):
    def setUp(self):
        super().setUp()
        with open(self.P("Specs/The Tick Clock.md"), "a") as h:
            h.write(SECTION)
        self.write("Specs/Interfaces/Clock to Bell.md", INTERFACE)
        self.write("Decisions/D-0002 The Bell Rings Hourly.md", DECISION)
        self.write("Board/Goals/clock-g3.md", GOAL)
        self.write("Board/Tasks/clock-t7.md", TASK)
        self.write(REVIEW_REL, REVIEW)

    def ready(self, goal="clock-g3"):
        import fleetcheck
        return fleetcheck.ready(self.config(), goal)

    def assertNotReady(self, rule, path, found=None):
        got = self.ready()
        hits = [f for f in got if f["rule"] == rule and f["path"] == path and (found is None or found in f["found"])]
        self.assertTrue(hits, "expected %s at %s%s, got %r" % (rule, path, " (%s)" % found if found else "", got))
        return hits

    # ------------------------------------------------------------------ a ready goal
    def test_a_ready_goal_is_ready_and_the_vault_still_passes(self):
        self.assertEqual(self.ready(), [])
        self.assertEqual(self.failures(), [])

    # ------------------------------------------------------------------ the brief's two broken goals
    def test_a_goal_with_a_missing_contract(self):
        os.remove(self.P("Specs/Interfaces/Clock to Bell.md"))
        self.assertNotReady("ready.contract", "Specs/The Tick Clock.md", "Clock to Bell")

    def test_a_contract_outside_the_interfaces_folder(self):
        os.rename(self.P("Specs/Interfaces/Clock to Bell.md"), self.P("Specs/Clock to Bell.md"))
        self.assertNotReady("ready.contract", "Specs/The Tick Clock.md", "Specs/Interfaces/")

    def test_a_contract_with_no_failure_behaviour(self):
        self.edit("Specs/Interfaces/Clock to Bell.md", "## Failure behaviour", "## When it fails")
        self.assertNotReady("ready.contract", "Specs/Interfaces/Clock to Bell.md", "Failure behaviour")

    def test_a_contract_with_an_empty_part(self):
        self.edit("Specs/Interfaces/Clock to Bell.md", "`ring 14` at the tick of 14:00.\n", "")
        self.assertNotReady("ready.contract", "Specs/Interfaces/Clock to Bell.md", "Examples")

    def test_a_goal_with_an_unrecorded_owner_call(self):
        self.edit("Specs/The Tick Clock.md", "approved:: [[D-0002 The Bell Rings Hourly]]\n", "")
        self.assertNotReady("ready.approved", "Specs/The Tick Clock.md", "D-0002")

    def test_an_owner_call_that_links_the_section_but_is_not_linked_from_it(self):
        self.edit("Specs/The Tick Clock.md", ", as [[D-0002 The Bell Rings Hourly]] decided.", ".")
        self.edit("Specs/The Tick Clock.md", "approved:: [[D-0002 The Bell Rings Hourly]]\n", "")
        self.assertNotReady("ready.approved", "Specs/The Tick Clock.md", "D-0002")

    def test_a_decision_that_says_not_who_decided(self):
        self.edit("Decisions/D-0002 The Bell Rings Hourly.md", "by: owner\n", "")
        self.assertNotReady("ready.approved", "Decisions/D-0002 The Bell Rings Hourly.md", "by:")

    def test_approved_naming_a_note_that_is_no_owner_decision(self):
        self.edit("Decisions/D-0002 The Bell Rings Hourly.md", "by: owner", "by: vault")
        self.assertNotReady("ready.approved", "Specs/The Tick Clock.md", "not the owner's")

    def test_a_review_without_a_gap_hunt(self):
        # v17.1 (K2): the review says which steps of method/gap-hunt.md ran and what each kind found
        self.edit(REVIEW_REL, "## Gap hunt\n\nSteps 1 to 8 run. Found: silent 1.\n\n", "")
        self.assertNotReady("ready.gaphunt", REVIEW_REL, "## Gap hunt")

    def test_a_working_goal_s_review_needs_no_gap_hunt(self):
        # the review of #22, item 1: the hunt is a step before a goal opens; a goal already working (opened before v17.1)
        # keeps opening its tasks, its signed review untouched
        self.edit(REVIEW_REL, "## Gap hunt\n\nSteps 1 to 8 run. Found: silent 1.\n\n", "")
        self.edit("Board/Goals/clock-g3.md", "state: planned", "state: working")
        self.assertEqual([f for f in self.ready() if f["rule"] == "ready.gaphunt"], [])
        self.assertEqual(self.ready(), [])

    def test_a_reversible_call_needs_no_approval(self):
        self.edit("Decisions/D-0002 The Bell Rings Hourly.md", "by: owner", "by: vault")
        self.edit("Specs/The Tick Clock.md", "approved:: [[D-0002 The Bell Rings Hourly]]\n", "")
        self.assertEqual(self.ready(), [])

    # ------------------------------------------------------------------ the other conditions
    def test_an_open_question_linked_from_the_section(self):
        self.edit("Specs/The Tick Clock.md", "as [[D-0002 The Bell Rings Hourly]] decided.",
                  "as [[D-0002 The Bell Rings Hourly]] decided. How loud: [[How Far May the Ledger Lag]].")
        self.assertNotReady("ready.question", "Specs/The Tick Clock.md", "How Far May the Ledger Lag")

    def test_a_task_with_no_requirement(self):
        self.edit("Board/Tasks/clock-t7.md", "- The clock rings the bell once on the tick of each hour. ^clock-t7-r1\n", "")
        self.assertNotReady("ready.requirements", "Board/Tasks/clock-t7.md")

    def test_a_goal_with_no_tasks(self):
        os.remove(self.P("Board/Tasks/clock-t7.md"))
        self.assertNotReady("ready.requirements", "Board/Goals/clock-g3.md")

    def test_a_goal_that_states_no_setup(self):
        self.edit("Board/Goals/clock-g3.md", "setup::\n  - environment: store\n  - unit: clock-bell.service · store\n"
                  "  - crontab: bell-check · store\n  - promotion: BELL_HOST · store\n", "")
        self.assertNotReady("ready.setup", "Board/Goals/clock-g3.md")

    def test_setup_none_is_a_statement(self):
        self.edit("Board/Goals/clock-g3.md", "setup::\n  - environment: store\n  - unit: clock-bell.service · store\n"
                  "  - crontab: bell-check · store\n  - promotion: BELL_HOST · store\n", "setup:: none\n")
        self.assertEqual(self.ready(), [])

    def test_a_setup_item_of_the_wrong_shape(self):
        self.edit("Board/Goals/clock-g3.md", "  - unit: clock-bell.service · store\n", "  - a unit for the bell\n")
        self.assertNotReady("ready.setup", "Board/Goals/clock-g3.md")
        self.assertFails("board.setup", "Board/Goals/clock-g3.md")

    def test_a_goal_not_reviewed(self):
        self.edit("Board/Goals/clock-g3.md", "reviewed:: 2026-11-02\n", "")
        self.assertNotReady("ready.reviewed", "Board/Goals/clock-g3.md")

    def test_the_phase_before_not_accomplished(self):
        self.edit("Board/Goals/clock-g3.md", 'after: ["[[clock-g1]]"]', 'after: ["[[clock-g2]]"]')
        self.assertNotReady("ready.after", "Board/Goals/clock-g3.md", "clock-g2")

    # ------------------------------------------------------------------ the review
    def test_no_review(self):
        os.remove(self.P(REVIEW_REL))
        self.assertNotReady("ready.review", REVIEW_REL)

    def test_an_open_item(self):
        self.edit(REVIEW_REL, "- [x] [[Clock to Bell]]", "- [ ] [[Clock to Bell]]")
        hit = self.assertNotReady("ready.item", REVIEW_REL)
        self.assertEqual(hit[0]["line"], 10)

    def test_a_section_or_contract_the_review_leaves_out(self):
        self.edit(REVIEW_REL, "- [x] [[Clock to Bell]] ready: shapes, examples and what happens when the bell does not "
                  "answer\n", "")
        self.assertNotReady("ready.listed", REVIEW_REL, "Clock to Bell")
        self.edit(REVIEW_REL, "- [x] [[The Tick Clock#^clock-bell]] ready\n", "")
        self.assertNotReady("ready.listed", REVIEW_REL, "The Tick Clock#^clock-bell")

    def test_a_review_of_another_goal(self):
        self.edit(REVIEW_REL, 'goal: "[[clock-g3]]"', 'goal: "[[clock-g2]]"')
        self.assertNotReady("ready.review", REVIEW_REL)

    def test_a_miss_is_not_an_open_item(self):
        with open(self.P(REVIEW_REL), "a") as h:
            h.write("- the bell's volume was not in the contract; parked clock-t7 for a day\n")
        self.assertEqual(self.ready(), [])

    def test_no_such_goal(self):
        self.assertTrue([f for f in self.ready("clock-g9") if f["rule"] == "ready.goal"])

    # ------------------------------------------------------------------ the command
    def run_main(self, *argv):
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
        return code, out.getvalue(), err.getvalue()

    def test_the_command(self):
        code, out, _ = self.run_main("vault", "--ready", "clock-g3")
        self.assertEqual((code, out.strip()), (0, "clock-g3 is ready"))
        self.edit(REVIEW_REL, "- [x] [[Clock to Bell]]", "- [ ] [[Clock to Bell]]")
        code, out, _ = self.run_main("vault", "--ready", "clock-g3")
        self.assertEqual(code, 1)
        self.assertIn("%s:10: ready.item:" % REVIEW_REL, out)
        code, out, _ = self.run_main("vault", "--ready", "clock-g3", "--json")
        data = json.loads(out)
        self.assertEqual((code, data["ready"], data["ok"]), (1, "clock-g3", False))
        for argv in (("vault", "--ready"), ("vault", "--ready", "clock-g3", "Home.md"), ("vault", "--ready", "../x")):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(*argv)[0], 2)


if __name__ == "__main__":
    unittest.main()
