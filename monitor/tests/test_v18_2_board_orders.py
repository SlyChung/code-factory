"""v18.2 (K4): the Board shows each task's orders with their stage and whom each waits on, from the kit's record
(<tools_dir>/floor/orders.json). An order the note lists that the record does not know shows with no stage."""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
import test_board_source as tb


class Orders(tb.Board):
    def setUp(self):
        super().setUp()
        self.floor = self.P("_tools", "floor")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.floor = self.floor
        factory_site.use(site)

    def record(self, orders):
        os.makedirs(self.floor, exist_ok=True)
        with open(os.path.join(self.floor, "orders.json"), "w") as h:
            json.dump({"orders": orders}, h)

    def test_each_order_with_its_stage_and_whom_it_waits_on(self):
        self.record({"wo11": {"task": "p1-t4-builders", "stage": "tests with the inspector", "waits_on": "inspector"},
                     "wo13": {"task": "p1-t4-builders", "stage": "code out", "waits_on": "parcels"},
                     "wo14": {"task": "p1-t5-builders", "stage": "tests out", "waits_on": "parcels"}})
        row = self.task(self.board(), "p1-t4-builders")
        self.assertEqual(row["stages"], [
            {"order": "wo11", "stage": "tests with the inspector", "waits_on": "inspector"},
            {"order": "wo12", "stage": None, "waits_on": None},
            {"order": "wo13", "stage": "code out", "waits_on": "parcels"}])

    def test_an_order_in_another_case_is_one_order_in_the_note_s_spelling(self):
        # the review of #35 (item 7)
        self.edit("vault/Board/Tasks/p1-t4-builders.md", "orders: [wo11, wo12]", "orders: [WO11, wo12]")
        self.record({"wo11": {"task": "p1-t4-builders", "stage": "code out", "waits_on": "parcels"}})
        row = self.task(self.board(), "p1-t4-builders")
        self.assertEqual(row["stages"], [{"order": "WO11", "stage": "code out", "waits_on": "parcels"},
                                         {"order": "wo12", "stage": None, "waits_on": None}])

    def test_no_record_shows_the_note_s_orders_with_no_stage(self):
        row = self.task(self.board(), "p1-t4-builders")
        self.assertEqual(row["stages"], [{"order": "wo11", "stage": None, "waits_on": None},
                                         {"order": "wo12", "stage": None, "waits_on": None}])


if __name__ == "__main__":
    unittest.main()
