"""v17.6 (K4): what waits on the owner, on the Board's and the Roadmap's goal card.

  steps     a goal's open owner steps (`setup::`'s `- owner: <what> · <id>`), each with what it is: the card's
            "waiting on you: N", each on hover; a ticked one (`· done <date>`) is not listed
  waiting   the requirements, the goal's own and its tasks', whose row reads `owner run`: counted, never as proven
            (a task's bar counts it done once the task is; the goal is not accomplished while one waits)

The sample is monitor/samples/fleet-monitor-board/ (clock-t4-r2 already reads `owner run`)."""
import unittest

from test_board_source import Board

G2 = "vault/Board/Goals/clock-g2.md"
TITLE = "# clock-g2 · The store commits each tick\n"


class OwnerOnTheCard(Board):
    def with_steps(self):
        self.edit(G2, TITLE, TITLE + "\nsetup::\n  - environment: ledger\n"
                  "  - owner: a copy of last year's ledger in the store · ledger-copy\n"
                  "  - owner: an account at the bank · bank-account · done 2026-10-20\n")

    def card(self, doc_goals, gid="clock-g2"):
        return next(g for g in doc_goals if g["id"] == gid)

    def test_open_owner_steps_on_the_roadmap_card(self):
        self.with_steps()
        g2 = self.card(self.roadmap()["goals"])
        self.assertEqual(g2["owner_steps"], [{"id": "ledger-copy", "what": "a copy of last year's ledger in the store"}])

    def test_and_on_the_board_s_card(self):
        self.with_steps()
        self.assertEqual([s["id"] for s in self.board()["goal"]["owner_steps"]], ["ledger-copy"])

    def test_none_when_the_goal_has_none(self):
        self.assertEqual(self.card(self.roadmap()["goals"])["owner_steps"], [])

    def test_requirements_waiting_on_the_owner_s_run(self):
        goals = self.roadmap()["goals"]
        self.assertEqual(self.card(goals)["waiting"], ["clock-t4-r2"])
        self.assertEqual(self.card(goals, "clock-g1")["waiting"], [])
        self.assertEqual(self.board()["goal"]["waiting"], ["clock-t4-r2"])

    def test_a_goal_s_own_requirement_counts_too(self):
        self.write("vault/Conformance/clock-g2.md", "---\ntype: conformance\ntask: \"[[clock-g2]]\"\n"
                   "tags: [conformance]\n---\n\n# clock-g2\n\n| Requirement | Test | Result | Commit |\n"
                   "| --- | --- | --- | --- |\n| clock-g2-r1 | tests/test_jobs.py::test_none_outside | owner run | |\n")
        self.assertEqual(self.card(self.roadmap()["goals"])["waiting"], ["clock-g2-r1", "clock-t4-r2"])


if __name__ == "__main__":
    unittest.main()
