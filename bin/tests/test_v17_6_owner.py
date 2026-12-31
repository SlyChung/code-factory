#!/usr/bin/env python3
"""v17.6 (K4): an owner step can gate a task, and an owner-run test can close one.

  owner      `setup::` gains a fifth kind, `- owner: <what the owner does> · <a short id>`, for a step that is no command
             the kit can queue; the vault ticks it `· done <date>` when the owner says so
  gate       a task's `waits_for` may name one as `setup:<id>`; the task stays planned until the item is ticked; the
             check reports a waits_for naming no item, an item ticked with no date, and a task past planned while its
             owner step is open
  waiting    a requirement whose test the owner runs is `owner run` (waiting on the owner) once its run request is in
             the goal's close batch; a task is done when every requirement passes or waits on the owner; a goal is
             accomplished only when none waits

    python3 -m unittest discover -s bin/tests -p 'test_v17_6_owner.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as F  # noqa: E402

GOAL2 = "Board/Goals/p1-clock2.md"
OWNER = "\nsetup::\n  - unit: ledger-sync · ledger\n  - owner: a copy of last year's ledger in the store · ledger-copy\n"


class OwnerSteps(F.Vault):
    def with_owner_step(self, item="  - owner: a copy of last year's ledger in the store · ledger-copy\n"):
        self.edit(GOAL2, "# p1-clock2 · The ledger keeps up\n",
                  "# p1-clock2 · The ledger keeps up\n\nsetup::\n  - unit: ledger-sync · ledger\n" + item)

    def test_the_owner_item_is_parsed(self):
        import vaultnotes
        setup, problems = vaultnotes.parse_setup(["setup::", "  - owner: a copy of the ledger · ledger-copy",
                                                  "  - owner: an account at the bank · bank-account · done 2026-11-20"])
        self.assertEqual(problems, [])
        self.assertEqual([(s["part"], s["what"], s["id"], s["done"]) for s in setup],
                         [("owner", "a copy of the ledger", "ledger-copy", None),
                          ("owner", "an account at the bank", "bank-account", "2026-11-20")])

    def test_a_good_owner_step_passes(self):
        self.with_owner_step()
        self.assertEqual(self.failures(), [])

    def test_a_malformed_one_is_refused_with_its_line(self):
        self.with_owner_step("  - owner: a copy of the ledger\n")
        self.assertFails("board.setup", GOAL2, line=16, found="owner")

    def test_an_item_ticked_with_no_date(self):
        self.with_owner_step("  - owner: a copy of the ledger · ledger-copy · done\n")
        self.assertFails("board.setup", GOAL2, found="ticked with no date")

    def test_waits_for_resolved_and_not(self):
        self.with_owner_step()
        self.edit("Board/Tasks/p1-t4-builders.md", "state: open", "state: planned")
        self.edit("Board/Tasks/p1-t4-builders.md", "waits_for: []", 'waits_for: ["setup:ledger-copy"]')
        self.assertEqual(self.failures(), [])
        self.edit("Board/Tasks/p1-t4-builders.md", 'waits_for: ["setup:ledger-copy"]', 'waits_for: ["setup:no-such-step"]')
        self.assertFails("board.resolve", "Board/Tasks/p1-t4-builders.md", found="setup:no-such-step")

    def test_a_task_stays_planned_until_the_step_is_ticked(self):
        self.with_owner_step()
        self.edit("Board/Tasks/p1-t4-builders.md", "waits_for: []", 'waits_for: ["setup:ledger-copy"]')
        self.assertFails("board.waiting", "Board/Tasks/p1-t4-builders.md", found="ledger-copy")
        self.edit(GOAL2, "· ledger-copy\n", "· ledger-copy · done 2026-11-20\n")
        self.assertEqual(self.failures(), [], "released when ticked")


class WaitingOnTheOwner(F.Vault):
    def owner_run(self, task="p1-t1-builders"):
        self.edit("Conformance/%s.md" % task, "| passing | 2b3c4d5 |" if task == "p1-t1-builders" else "| passing |",
                  "| owner run | |")

    def test_a_task_done_with_one_requirement_waiting(self):
        self.edit("Board/Goals/p1-clock1.md", "state: accomplished\n", "state: working\n")
        self.edit("Board/Goals/p1-clock1.md", "accomplished: 2026-10-20\n", "")
        self.edit("Board/Goals/p1-clock2.md", "state: working\n", "state: planned\n")
        self.owner_run()
        self.assertNotIn("board.owner_run", [f["rule"] for f in self.failures()],
                         "a task is done when every requirement passes or waits on the owner")

    def test_a_goal_is_accomplished_only_when_none_waits(self):
        self.owner_run()
        self.assertFails("board.owner_run", "Board/Goals/p1-clock1.md", found="t1-r1")

    def test_and_after_the_run(self):
        self.assertEqual(self.failures(), [])


KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAME_WORDS = ("A requirement waits on the owner (`owner run`) once its run request is in the goal's close batch; a task "
              "is done when every requirement passes or waits on the owner; a goal is accomplished only when none waits.")


def flat(rel):
    with open(os.path.join(KIT, rel)) as h:
        return " ".join(h.read().replace("**", "").split())


class InTheSameWords(unittest.TestCase):
    def test_the_inspector_and_working_with_the_owner_say_it_alike(self):
        for rel, cap in (("agents/inspector/charter.md", 1500), ("method/working-with-the-owner.md", 2000)):
            with self.subTest(page=rel):
                self.assertIn(SAME_WORDS, flat(rel))
                self.assertLess(len(flat(rel).split()), cap)

    def test_the_digest_lists_a_goal_s_open_owner_steps(self):
        page = flat("method/working-with-the-owner.md")
        digest = page.split("## One letter a day: the digest", 1)[1].split("## ", 1)[0]
        self.assertIn("open owner steps", digest)
        self.assertIn("`- owner:`", digest)

    def test_the_spec_system_documents_the_kind_and_the_gate(self):
        page = flat("method/spec-system.md")
        self.assertIn("- owner: <what the owner does> · <a short id>", page)
        self.assertIn("`setup:<id>`", page)
        self.assertLess(len(page.split()), 2000)


if __name__ == "__main__":
    unittest.main()
