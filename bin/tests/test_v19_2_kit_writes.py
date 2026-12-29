#!/usr/bin/env python3
"""v19.2 (K4, K8): in a converted vault the kit's own writes come from the status, not from letters. When an order is
picked by its form, the floor pass works the task out claimed and writes it at once: a hand edit of the rendered note
is replaced, and the record's log says so; the vault's repository holding its index keeps the write for the next pass
(the pass never raises), Health names it after floor.stall_hours, and the pass after the index is free makes it. These carry v19.1's two write tests (test_v19_1_floor), whose letters v19.2 retires, onto the forms.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_kit_writes.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_floor as V  # noqa: E402

NOW = V.NOW


class KitWrites(V.Orders):
    def picked(self):
        import board
        tests, _ = board.issue_order(self.config(), "p1-t2-builders", "builders", NOW, "orchestrator").split()[:2]
        board.settle(self.vault, NOW)
        board.pick(self.vault, tests, who="builders", now=NOW)
        return tests

    def test_a_hand_edit_is_replaced_at_once_and_logged(self):
        with open(self.note, "a") as h:
            h.write("\nA hand edit the fence would have refused.\n")
        self.picked()
        self.floor_pass()
        props, text = self.props()
        self.assertEqual(props["state"], "claimed", "at once")
        self.assertNotIn("A hand edit", text, "the note is the record's")
        replaced = [e for e in self.board.log_entries(self.vault) if e.get("id") == "p1-t2-builders" and e.get("replaced")]
        self.assertTrue(replaced, "the record's log says a hand edit was replaced")

    def test_a_held_index_keeps_the_write_and_the_next_pass_makes_it(self):
        self.picked()
        lock = os.path.join(self.vault, ".git", "index.lock")
        open(lock, "w").close()
        self.floor_pass()                               # never raises: the write waits for the next pass
        self.assertEqual(self.props()[0]["state"], "open", "the note as it was")
        import floor
        self.floor_pass(now=NOW + 25 * 3600)
        said = [f for f in floor.findings(self.config()) if "worked-out states have waited" in f["what"]]
        self.assertEqual(len(said), 1, "Health names it after floor.stall_hours")
        os.remove(lock)
        self.floor_pass(now=NOW + 26 * 3600)
        self.assertFalse([f for f in floor.findings(self.config()) if "worked-out states" in f["what"]], "cleared")
        self.assertEqual(self.props()[0]["state"], "claimed")
        self.assertEqual(self.git("status", "--porcelain"), "", "committed")


for _name in dir(V.Orders):
    if _name.startswith("test_") and _name not in KitWrites.__dict__:
        setattr(KitWrites, _name, None)


if __name__ == "__main__":
    unittest.main()
