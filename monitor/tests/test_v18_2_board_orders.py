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
        self.record({"job-11": {"task": "clock-t4", "stage": "tests with the inspector", "waits_on": "inspector"},
                     "job-13": {"task": "clock-t4", "stage": "code out", "waits_on": "parcels"},
                     "job-14": {"task": "clock-t5", "stage": "tests out", "waits_on": "parcels"}})
        row = self.task(self.board(), "clock-t4")
        self.assertEqual(row["stages"], [
            {"order": "job-11", "stage": "tests with the inspector", "waits_on": "inspector"},
            {"order": "job-12", "stage": None, "waits_on": None},
            {"order": "job-13", "stage": "code out", "waits_on": "parcels"}])

    def test_an_order_in_another_case_is_one_order_in_the_note_s_spelling(self):
        # the review of #35 (item 7)
        self.edit("vault/Board/Tasks/clock-t4.md", "orders: [job-11, job-12]", "orders: [JOB-11, job-12]")
        self.record({"job-11": {"task": "clock-t4", "stage": "code out", "waits_on": "parcels"}})
        row = self.task(self.board(), "clock-t4")
        self.assertEqual(row["stages"], [{"order": "JOB-11", "stage": "code out", "waits_on": "parcels"},
                                         {"order": "job-12", "stage": None, "waits_on": None}])

    def test_no_record_shows_the_note_s_orders_with_no_stage(self):
        row = self.task(self.board(), "clock-t4")
        self.assertEqual(row["stages"], [{"order": "job-11", "stage": None, "waits_on": None},
                                         {"order": "job-12", "stage": None, "waits_on": None}])


if __name__ == "__main__":
    unittest.main()
