#!/usr/bin/env python3
"""v19.3 (K9): `factory check vault --ready <goal>` and the readiness review retired: a goal opens when it is planned,
worked out by the kit (bin/unplanned.py, test_v19_3_goal_opens.py). Its 27 cases retired with it.

What stays is the sample vault they were built on, which the design tools' tests (test_v18_7_design_tools.py) use: the
toy vault (test_fleetcheck.Vault) with a third goal, clock-g3, whose section names its contract (shapes, examples,
failure behaviour), with the owner's call recorded as `approved::` and its setup stated.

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


class Retired(Ready):
    def test_the_sample_vault_passes_the_everyday_check(self):
        self.assertEqual(self.failures(), [])

    def test_the_readiness_check_is_gone(self):
        import fleetcheck
        self.assertFalse(hasattr(fleetcheck, "ready") or hasattr(fleetcheck, "Readiness"))
        for argv in (("vault", "--ready", "clock-g3"), ("vault", "--ready", "clock-g3", "--json")):
            with self.subTest(argv=argv):
                code, out, err = self.run_main(*argv)
                self.assertEqual((code, out), (2, ""))
                self.assertNotIn("--ready", err)


if __name__ == "__main__":
    unittest.main()
