#!/usr/bin/env python3
"""v20.1 (K4, Q33): the watcher reads the order record once per look.

`floor.task_state` and `floor.task_orders` need only the floor's own queued task writes, yet each call read every order
file in the record as well (through `floor.read` and `board.floor_orders`), and so did every lock the floor took for
its own bookkeeping and every number it reserved: 33,002 order-file opens in the first two turns of the watcher on the
simulated day's fixture (package 23's count), 1,184 whole reads of the orders. What holds now:

  - one turn of the watcher on the day's fixture opens the order folder's files a bounded number of times;
  - `task_state` and `task_orders` read no order file at all;
  - nothing is kept between calls: a task write queued between two calls is seen by the second;
  - a lock taken for the floor's own bookkeeping reads no order into its data and opens no order file it has seen
    unchanged, yet stops before its body on one that cannot be read (review 1, finding 4), refuses to change one, and
    still tries again a write the record did not take;
  - two turns of the day give the same returns, letters, floor file and record files as with every lock reading the
    orders (review 1, finding 5);
  - the numbers taken are read from the record's file names, a pending write's number among them.

    python3 -m unittest discover -s bin/tests -p 'test_v20_1_floor_reads.py'
"""
import collections
import copy
import json
import os
import shutil
import sys
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import day as D  # noqa: E402

# v20.0: 6,669 and 26,333 in the first two turns; v20.1: 1,169 and 1,711; v22.1: a file just written is read again
ORDER_READS_A_TURN = 2500


def WO(n):
    """An invented order id (`wo-` and a number), spelled as catchup.py and day.py spell theirs."""
    return "wo%d" % n

COUNTING = [None]
OPENS = collections.Counter()
RECORD_OPENS = [None]


def _audit(event, args):
    if RECORD_OPENS[0] is not None and event == "open" and isinstance(args[0], str) and args[0].endswith(".json") \
            and "/Board/record/" in args[0]:
        RECORD_OPENS[0].append(args[0])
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
            cls.inner = staticmethod(inner)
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

    def test_a_turn_at_rest_opens_no_file_of_the_record(self):
        """v22.1 (K3): with nothing changed since the turn before, the watcher reads the board from what it kept: it
        opened 10,085 files of the record here at v21.7."""
        import board
        config, now = self.day.config(), self.day.now + 1
        opened = []
        RECORD_OPENS[0] = opened
        self.addCleanup(RECORD_OPENS.__setitem__, 0, None)
        with mock.patch.object(board, "SETTLED_NS", -10 ** 9):      # its files taken as old enough to be told apart
            for _ in range(3):                                      # the first two leave the day's own changes behind
                del opened[:]
                list(type(self).inner(config, now))
        self.assertEqual(opened, [])

    def test_task_state_and_task_orders_read_no_order_file(self):
        import floor
        config = self.day.config()
        task = next(iter(sorted(D.board.load(config.vault_dir).tasks)))
        with mock.patch.object(D.board, "SETTLED_NS", -10 ** 9):    # v22.1 (K3): its files taken as old enough to trust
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

    def test_a_lock_taken_for_the_bookkeeping_opens_no_order_file_already_confirmed(self):
        """Review 1 (finding 4): a light lock confirms the orders read, opening only a file changed since it last did."""
        import floor
        config = self.day.config()
        self._keep_record(floor, config)

        def take():
            with floor.Locked(config, orders=False) as data:
                data["counted"] = list(data.get("counted") or [])
        take()
        counted("light", take)
        self.assertEqual(OPENS["light"], 0)

    def test_a_corrupt_order_file_stops_every_light_lock_and_changes_nothing(self):
        """Review 1 (finding 4): as on v20.0, an order file that cannot be read stops each lock taken for the floor's
        bookkeeping before its body runs, and the floor's file is byte for byte the same."""
        import floor
        config = self.day.config()
        self._keep_record(floor, config)
        task = next(iter(sorted(D.board.load(config.vault_dir).tasks)))
        top = os.path.join(D.board.record_dir(config.vault_dir), "orders")
        victim = os.path.join(top, sorted(os.listdir(top))[0])
        take = lambda: floor.Locked(config, orders=False).__enter__()    # noqa: E731
        with floor.Locked(config, orders=False):
            pass                                  # confirmed once whole, so the corruption below is a change
        with open(victim, encoding="utf-8") as h:
            saved = h.read()
        self.addCleanup(self._restore, victim, saved)
        with open(victim, "w", encoding="utf-8") as h:
            h.write(saved[: len(saved) // 2])
        with open(floor.record_path(config), "rb") as h:
            before = h.read()
        now = self.day.end if getattr(self.day, "end", None) else time.time()
        for name, call in (("reserve_number", lambda: floor.reserve_number(config, "work")),
                           ("task_once", lambda: floor.task_once(config, task, "a-key-no-one-took")),
                           ("start_result", lambda: floor.start_result(config, "builders", 0, "", "", now)),
                           ("counted", lambda: floor.counted(config, "a-kind", "a-name", now)),
                           ("queue_write", lambda: floor.queue_write(config, task, now, state="a-state")),
                           ("Locked(orders=False)", take)):
            with self.subTest(name):
                with self.assertRaises(D.board.Unreadable):
                    call()
                with open(floor.record_path(config), "rb") as h:
                    self.assertEqual(h.read(), before, name)
        self._restore(victim, saved)
        with floor.Locked(config, orders=False):     # the lock was let go each time: taken again here at once
            pass

    def test_a_lock_taken_for_the_bookkeeping_refuses_to_change_an_order(self):
        import floor
        config = self.day.config()
        self._keep_record(floor, config)
        with open(floor.record_path(config), encoding="utf-8") as h:
            before = h.read()
        with self.assertRaises(RuntimeError):
            with floor.Locked(config, orders=False) as data:
                data["orders"][WO(9998)] = {"task": "p1-t2201-builders"}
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

    def test_the_order_ids_and_the_floor_s_orders_read_the_same_folder(self):
        """Review 1 (finding 5, the tidy): an order's file is always at the top of the orders folder; both readers list
        the top folder alone, so a file in a subfolder is neither's."""
        config = self.day.config()
        top = os.path.join(D.board.record_dir(config.vault_dir), "orders")
        os.makedirs(os.path.join(top, "aside"), exist_ok=True)
        stray = os.path.join(top, "aside", WO(7777) + ".json")
        with open(stray, "w", encoding="utf-8") as h:
            json.dump({"id": WO(7777), "stage": "code out"}, h)
        self.addCleanup(os.remove, stray)
        self.assertNotIn(WO(7777), D.board.order_ids(config.vault_dir))
        self.assertNotIn(WO(7777), D.board.floor_orders(config.vault_dir))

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
        self.assertGreater(floor.number_of(floor.reserve_number(config, "work")), 5000)
        self.assertIn(WO(5000), floor.own(config)["orders_pending"])

    @staticmethod
    def _restore(path, text):
        with open(path, "w", encoding="utf-8") as h:
            h.write(text)


class TheSameAnswers(unittest.TestCase):
    """Review 1 (finding 5): K4 reads fewer order files; this shows it gives the same answers. Two turns of the day
    from one installed fixture, run twice: once with every lock in this process forced to read the orders and every
    reader of the floor's file given them, as v20.0 did, and once as shipped. Between the two the fixture's folder
    and the day's own state are put back as they were after the install, and git's clock is held, so a difference
    can only come from the reads. The same returns from each turn, the same letters filed, the same floor file and
    the same record files."""

    @classmethod
    def setUpClass(cls):
        import floor

        class Run(D.Day):
            HOURS = 2 * D.Day.STEP / 3600.0

            def runTest(self):
                pass
        day = Run()
        cls.addClassCleanup(day.doCleanups)
        clock = "2026-12-01T00:00:00+0000"
        for name in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
            cls.addClassCleanup(cls._put_env, name, os.environ.get(name))
            os.environ[name] = clock
        day.setUp()
        snap = day.tmp + "-as-installed"
        shutil.copytree(day.tmp, snap, symlinks=True)
        cls.addClassCleanup(shutil.rmtree, snap, True)
        kept = {k: copy.deepcopy(v) for k, v in day.__dict__.items()
                if k != "_cleanups" and not isinstance(v, types.ModuleType)}
        cls.got = {}
        for how in ("as v20.0", "as shipped"):
            for top, _, _ in os.walk(day.tmp):       # v2.0.0: an environment in use is closed to writing, its folders too
                os.chmod(top, 0o755)
            shutil.rmtree(day.tmp)
            shutil.copytree(snap, day.tmp, symlinks=True)
            day.__dict__.update(copy.deepcopy(kept))
            D.board._CACHE.clear()
            getattr(D.board, "_READABLE", {}).clear()
            saved = (floor.Locked.__init__, floor.own)
            if how == "as v20.0":
                real_init, real_own = saved

                def init(self, config, who="kit", orders=True, real_init=real_init):
                    real_init(self, config, who=who, orders=True)

                def own(config, real_own=real_own):
                    data = real_own(config)
                    b = floor._board(config)
                    return floor._with_orders(b, config, data) if b else data
                floor.Locked.__init__, floor.own = init, own
            try:
                day.run_day()
            finally:
                floor.Locked.__init__, floor.own = saved
            cls.got[how] = cls.taken(day)

    @staticmethod
    def _put_env(name, value):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

    @staticmethod
    def files(top, root):
        out = {}
        for d, dirs, names in os.walk(top):
            dirs.sort()
            for name in sorted(names):
                p = os.path.join(d, name)
                with open(p, "rb") as h:
                    out[os.path.relpath(p, root)] = h.read()
        return out

    @classmethod
    def taken(cls, day):
        import floor
        config = day.config()
        return {"turns": json.dumps(day.turns, sort_keys=True, default=str),
                "letters": cls.files(day.P("correspondence"), day.root),
                "floor": cls.files(os.path.dirname(floor.record_path(config)), day.root),
                "record": cls.files(D.board.record_dir(config.vault_dir), day.root)}

    def test_two_turns_ran_each_time(self):
        for how, got in self.got.items():
            self.assertEqual(len(json.loads(got["turns"])), 2, how)

    def test_the_same_returns_from_each_turn(self):
        self.assertEqual(self.got["as v20.0"]["turns"], self.got["as shipped"]["turns"])

    def test_the_same_letters_filed(self):
        self.same("letters")

    def test_the_same_floor_file(self):
        self.same("floor")

    def test_the_same_record_files(self):
        self.same("record")

    def same(self, kind):
        a, b = self.got["as v20.0"][kind], self.got["as shipped"][kind]
        self.assertTrue(a)
        self.assertEqual(sorted(a), sorted(b))
        for name in a:
            self.assertEqual(a[name], b[name], name)

if __name__ == "__main__":
    unittest.main()
