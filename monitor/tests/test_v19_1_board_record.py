#!/usr/bin/env python3
"""v19.1 (K7): the monitor's Board and Roadmap read the board's record once the vault is converted, and give today's
answers: the sample (tools/board_sample.py), converted, renders the same Board and Roadmap documents. No screen changes
in this release (v19.5).

    python3 -m unittest discover -s tests -p 'test_v19_1_board_record.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MONITOR = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(MONITOR, "tools"), os.path.join(MONITOR, "collector"),
                os.path.join(os.path.dirname(MONITOR), "bin")]
import board_sample  # noqa: E402
import board  # noqa: E402
import factory_site  # noqa: E402


def converted(root):
    """The sample's vault and its floor's orders into a board record; orders.json then holds no order."""
    vault, path = os.path.join(root, "vault"), os.path.join(root, "floor", "orders.json")
    with open(path) as h:
        data = json.load(h)
    orders, extra = board.record_orders(data.get("orders") or {}, board_sample.NOON)
    board.convert(vault, now=board_sample.NOON, orders=orders, extra=extra)
    with open(path, "w") as h:
        json.dump(dict(data, orders={}), h)
    factory_site.SITE.vault_dir = vault
    for d, _, files in os.walk(os.path.join(vault, "Board", "Tasks")):    # every rendered note edited by hand: a reader
        for f in files:                                                    # of the files would show other states
            with open(os.path.join(d, f)) as h:
                text = h.read()
            with open(os.path.join(d, f), "w") as h:
                h.write(text.replace("\nstate: ", "\nstate: done\nold_state: ", 1))


class ConvertedSample(unittest.TestCase):
    def test_the_board_and_the_roadmap_render_the_same_from_the_record(self):
        board_doc, roadmap, _ = board_sample.build_one()
        board_rec, roadmap_rec, _ = board_sample.build_one(converted)
        self.assertEqual(board_rec, board_doc)
        self.assertEqual(roadmap_rec, roadmap)


if __name__ == "__main__":
    unittest.main()
