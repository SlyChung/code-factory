"""v18.5 (K6): the Board shows a carried task under the receiving goal, marked carried, with where from; it is first
among that goal's tasks, as the floor starts it first, and not listed as another goal's."""
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import test_board_source as tb


class Carried(tb.Board):
    def carry(self):
        self.edit("vault/Board/Tasks/clock-t1.md", "state: done", "state: claimed")
        self.edit("vault/Board/Goals/clock-g1.md", "## Tasks\n",
                  "carried forward:: [[clock-t1]] - `clock-t1-r1` the side-by-side run\n\n## Tasks\n")

    def test_under_the_receiving_goal_marked_with_where_from(self):
        self.carry()
        doc = self.board()
        self.assertEqual(doc["goal"]["id"], "clock-g2")
        self.assertEqual(doc["tasks"][0]["id"], "clock-t1", "first, as the floor starts it")
        self.assertEqual(doc["tasks"][0]["carried_from"], "clock-g1")
        self.assertEqual(doc["tasks"][0]["state"], "claimed")
        self.assertEqual(self.task(doc, "clock-t2")["carried_from"], None)

    def test_it_stays_with_its_goal_until_that_one_is_accomplished(self):
        """v21.11 (K2): as the floor works it: a line may carry one requirement of it."""
        self.carry()
        self.edit("vault/Board/Goals/clock-g1.md", "state: accomplished", "state: working")
        doc = self.board()
        self.assertEqual(doc["goal"]["id"], "clock-g1")
        self.assertIsNone(self.task(doc, "clock-t1")["carried_from"])

    def test_not_carried_it_stays_with_its_goal(self):
        doc = self.board()
        self.assertNotIn("clock-t1", [t["id"] for t in doc["tasks"]])


if __name__ == "__main__":
    unittest.main()
