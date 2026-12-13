#!/usr/bin/env python3
"""v20.1 (K4, Q33): the watcher reads the order record once per look.

`floor.task_state` and `floor.task_orders` need only the floor's own queued task writes, yet each call read every order
file in the record as well (through `floor.read` and `board.floor_orders`), and so did every lock the floor took for
its own bookkeeping and every number it reserved: 33,002 order-file opens in the first two turns of the watcher on the
simulated day's fixture (package 23's count), 1,184 whole reads of the orders. What holds now:

  - one turn of the watcher on the day's fixture opens the order folder's files a bounded number of times;
  - `task_state` and `task_orders` read no order file at all;
  - nothing is kept between calls: a task write queued between two calls is seen by the second;
  - a lock taken for the floor's own bookkeeping reads no order, refuses to change one, and still tries again a
    write the record did not take;
  - the numbers taken are read from the record's file names, a pending write's number among them.

    python3 -m unittest discover -s bin/tests -p 'test_v20_1_floor_reads.py'
"""
import collections
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import day as D  # noqa: E402

ORDER_READS_A_TURN = 2500     # v20.0: 6,669 and 26,333 in the first two turns; v20.1: 1,129 and 1,699


def WO(n):
    """An invented order id (`wo-` and a number), spelled as catchup.py and day.py spell theirs."""
    return "wo-%d" % n

COUNTING = [None]
OPENS = collections.Counter()


def _audit(event, args):
    if COUNTING[0] and event == "open" and isinstance(args[0], str):
        p = args[0]
        if os.sep + "orders" + os.sep in p and p.endswith(".json"):
            OPENS[COUNTING[0]] += 1


sys.addaudithook(_audit)     # inert unless a test is counting


def counted(name, fn, *a, **k):
    """-> fn(*a, **k), its order-file opens counted under name."""
    OPENS[name] = 0
    COUNTING[0] = name
    try:
        out = fn(*a, **k)
        return list(out) if hasattr(out, "__next__") else out
    finally:
        COUNTING[0] = None


class TheWatchersTurn(unittest.TestCase):
    """Two turns of the day: the watcher's own turn(), nothing of it replaced."""

    @classmethod
    def setUpClass(cls):
        class Run(D.Day):
            HOURS = 2 * D.Day.STEP / 3600.0

            def runTest(self):
                pass
        cls.day = Run()
        try:
            cls.day.setUp()
            inner = cls.day.fleetwatch.turn
            cls.per_turn = []

            def turn(config, now):
                got = counted("turn", inner, config, now)
                cls.per_turn.append(OPENS["turn"])
                return got
            cls.day.fleetwatch.turn = turn
            cls.day.run_day()
        except BaseException:
            cls.day.doCleanups()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.day.doCleanups()

    def test_a_turn_reads_the_order_folder_a_bounded_number_of_times(self):
        self.assertEqual(len(self.per_turn), 2)
        self.assertTrue(all(n <= ORDER_READS_A_TURN for n in self.per_turn), self.per_turn)

    def test_task_state_and_task_orders_read_no_order_file(self):
        import floor
        config = self.day.config()
        task = next(iter(sorted(D.board.load(config.vault_dir).tasks)))
        D.board.load_cached(config.vault_dir)     # the board's own reader, read again only when the record moved
        counted("state", floor.task_state, config, task)
        counted("orders", floor.task_orders, config, task)
        self.assertEqual((OPENS["state"], OPENS["orders"]), (0, 0))

    def test_a_write_queued_between_two_calls_is_seen_by_the_second(self):
        import floor
        config = self.day.config()
        task = next(iter(sorted(D.board.load(config.vault_dir).tasks)))
        before_state, before_orders = floor.task_state(config, task), floor.task_orders(config, task)
        with open(floor.record_path(config), encoding="utf-8") as h:
            saved = h.read()
        self.addCleanup(self._restore, floor.record_path(config), saved)
        with floor.Locked(config) as data:
            data.setdefault("task_writes", []).append({"task": task, "state": "a-state-no-note-has",
                                                       "orders": [WO(9999)], "since": 0})
        self.assertNotEqual(before_state, "a-state-no-note-has")
        self.assertNotEqual(before_orders, [WO(9999)])
        self.assertEqual(floor.task_state(config, task), "a-state-no-note-has")
        self.assertEqual(floor.task_state(config, task, pending=False), before_state)
        self.assertEqual(floor.task_orders(config, task), [WO(9999)])

    def _keep_record(self, floor, config):
        with open(floor.record_path(config), encoding="utf-8") as h:
            saved = h.read()
        self.addCleanup(self._restore, floor.record_path(config), saved)
        return json.loads(saved)

    def _put_pending(self, floor, config, pending):
        data = self._keep_record(floor, config)
        data["orders_pending"] = pending
        with open(floor.record_path(config), "w", encoding="utf-8") as h:
            json.dump(data, h)

    def test_a_lock_taken_for_the_bookkeeping_opens_no_order_file(self):
        import floor
        config = self.day.config()
        self._keep_record(floor, config)

        def take():
            with floor.Locked(config, orders=False) as data:
                data["counted"] = list(data.get("counted") or [])
        counted("light", take)
        self.assertEqual(OPENS["light"], 0)

    def test_a_lock_taken_for_the_bookkeeping_refuses_to_change_an_order(self):
        import floor
        config = self.day.config()
        self._keep_record(floor, config)
        with open(floor.record_path(config), encoding="utf-8") as h:
            before = h.read()
        with self.assertRaises(RuntimeError):
            with floor.Locked(config, orders=False) as data:
                data["orders"][WO(9998)] = {"task": "x-t1"}
                data["counted"] = ["changed"]
        with open(floor.record_path(config), encoding="utf-8") as h:
            self.assertEqual(h.read(), before)        # fails closed: nothing written

    def test_a_write_the_record_did_not_take_is_tried_again_by_any_lock(self):
        import floor
        config = self.day.config()
        number, order = sorted(floor.orders(config).items())[0]
        self._put_pending(floor, config, {number: order})
        tried = []
        real = D.board.put_floor_orders

        def put(vault, changed, now, who="kit"):
            tried.append(sorted(changed))
            return real(vault, changed, now, who=who)
        D.board.put_floor_orders = put
        self.addCleanup(setattr, D.board, "put_floor_orders", real)
        with floor.Locked(config, orders=False) as data:
            data["counted"] = list(data.get("counted") or [])
        self.assertEqual(tried, [[number]])
        self.assertNotIn("orders_pending", floor.own(config))

    def test_the_numbers_taken_are_the_records_orders_read_from_their_names(self):
        config = self.day.config()
        ids = counted("ids", D.board.order_ids, config.vault_dir)
        self.assertEqual(OPENS["ids"], 0)
        self.assertTrue(ids)
        self.assertEqual(ids, sorted(D.board.load(config.vault_dir).orders))

    def test_a_number_waiting_in_a_pending_write_is_never_reserved_again(self):
        import floor
        config = self.day.config()
        number, order = sorted(floor.orders(config).items())[0]
        self._put_pending(floor, config, {WO(5000): dict(order)})
        real = D.board.put_floor_orders

        def refuse(*a, **k):
            raise D.board.Refused("the vault's index is held")
        D.board.put_floor_orders = refuse
        self.addCleanup(setattr, D.board, "put_floor_orders", real)
        self.assertGreater(floor.number_of(floor.reserve_number(config)), 5000)
        self.assertIn(WO(5000), floor.own(config)["orders_pending"])

    @staticmethod
    def _restore(path, text):
        with open(path, "w", encoding="utf-8") as h:
            h.write(text)


if __name__ == "__main__":
    unittest.main()
