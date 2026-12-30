#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what an order began on an environment ends on it, and when a session goes over to the new one.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_held.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class Session(Made):
    """What was begun on an environment ends on it."""

    def setUp(self):
        super().setUp()
        self.start()
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        self.on("builders")
        tid = self.new_task("Keep the store", component="store")
        self.first, self.next = [self.board.add_order(self.vault, tid, "builders", NOW, "planner", what=w) for w in ("keep-it", "count-it")]
        self.board.settle(self.vault, NOW)
        self.restarted, self.lanes = [], {"builders": {"state": "idle"}, "readers": {"state": "idle"}}
        import fleetfresh
        self.addCleanup(setattr, fleetfresh, "read_lanes", fleetfresh.read_lanes)
        fleetfresh.read_lanes = lambda config, now: dict(self.lanes)

    def on(self, stem):
        with open(os.path.join(self.root, "_tools", "launch", stem + ".runs-on"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().env_name(stem)) + "\n")

    def turn(self):
        return versions.versions_pass(self.config(), NOW, start=lambda c: versions.work(c, NOW), running=lambda s: s == "builders",
                                      restart=lambda stem: (self.restarted.append(stem), self.on(stem))[0])

    def pick(self, oid):
        r = self.run_board("pick", oid, where="builders")
        return r.returncode, r.stdout + r.stderr


class UnderWay(Session):
    """Orders under way as the versions change."""

    def test_an_order_ends_where_it_began_and_the_next_waits_for_the_new_one(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.config().env_name("builders")
        self.assertEqual(self.order(self.first)["env"], old)
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.assertNotEqual(self.config().env_name("builders"), old)
        self.turn()
        self.assertEqual(self.restarted, [], "an order is in work there")
        import closing
        self.assertIn("the versions changed", closing.waits(self.config(), self.board.load(self.vault), self.order(self.next), NOW))
        self.assertNotEqual(self.pick(self.next)[0], 0)
        self.board.change(self.vault, self.first, {}, "kit", NOW)
        self.board._order_change(self.vault, self.first, "kit", NOW, "t", lambda rec, o: o.update(status="done"))
        self.turn()
        self.assertEqual(self.restarted, ["builders"])
        code, said = self.pick(self.next)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.order(self.next)["env"], self.config().env_name("builders"))

    def test_an_order_that_waits_for_the_change_goes_on_where_it_is_made(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        oid = self.asked("gears==1.0", "--why", "a", where="builders")
        r = self.run_board("wait", self.first, "--on", oid, "--where", "the hour hand", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, ["builders"])

    def held_on(self, one, other, where):
        r = self.run_board("wait", one, "--on", other, "--where", "half", where=where)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_order_put_down_is_no_work_and_goes_on_the_new_versions(self):
        # the fourth review: what was held was held on the old ones, and orders that wait on each other locked their agents
        self.assertEqual(self.pick(self.first)[0], 0)
        self.held_on(self.first, self.next, "builders")
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.assertEqual(self.restarted, ["builders"])
        code, said = self.pick(self.next)
        self.assertEqual(code, 0, said)
        self.board._order_change(self.vault, self.next, "kit", NOW, "t", lambda rec, o: o.update(status="done"))
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.pick(self.first)[0], 0)
        self.assertEqual(self.order(self.first)["env"], self.config().env_name("builders"))

    def test_two_agents_whose_orders_wait_on_each_other_s(self):
        self.on("readers")
        tid = self.new_task("Keep the shelf", component="shelf")
        theirs, more = [self.board.add_order(self.vault, tid, "readers", NOW, "planner", what=w) for w in ("shelve-it", "count-them")]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.pick(self.first)[0], 0)
        self.held_on(self.first, more, "builders")
        self.assertEqual(self.run_board("pick", theirs, where="readers").returncode, 0)
        self.held_on(theirs, self.next, "readers")
        self.asked("clock==2.0", "--why", "a")
        versions.versions_pass(self.config(), NOW, start=lambda c: versions.work(c, NOW), running=lambda s: True,
                               restart=lambda stem: (self.restarted.append(stem), self.on(stem))[0])
        self.assertEqual(self.restarted, ["builders", "readers"])
        self.assertEqual(self.pick(self.next)[0], 0)

    def test_an_agent_with_no_session_is_on_no_versions(self):
        self.asked("clock==2.0", "--why", "a")
        import closing
        versions.work(self.config(), NOW)
        path = os.path.join(self.root, "_tools", "launch", "builders.runs-on")
        os.utime(path, (NOW - 600, NOW - 600))
        versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: False)
        self.assertIsNone(closing.waits(self.config(), self.board.load(self.vault), self.order(self.next), NOW))

    def test_a_session_in_a_turn_is_not_restarted(self):
        self.asked("clock==2.0", "--why", "a")
        self.lanes["builders"] = {"state": "working"}
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, [])
        self.lanes["builders"] = {"state": "idle"}
        self.turn()
        self.assertEqual(self.restarted, ["builders"])

    def test_with_the_monitor_silent_nobody_is_restarted(self):
        # the sixth review: no lane at all was read as idle, and a session was closed in its turn
        self.asked("clock==2.0", "--why", "a")
        self.lanes = {}
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, [])
        import floor
        self.assertTrue([f for f in floor.findings(self.config()) if "builders's session" in f["what"]])

    def test_each_session_is_looked_at_just_before_it_is_restarted(self):
        self.on("readers")
        tid = self.new_task("Keep the shelf", component="shelf")
        theirs = self.board.add_order(self.vault, tid, "readers", NOW, "planner", what="shelve-it")
        self.board.settle(self.vault, NOW)
        versions.work(self.config(), NOW) if self.asked("clock==2.0", "--why", "a") else None

        def restart(stem):                             # it takes a while, and readers picks an order meanwhile
            self.restarted.append(stem)
            self.board._order_change(self.vault, theirs, "kit", NOW, "t", lambda rec, o: o.update(status="picked"))
        versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: True, restart=restart)
        self.assertEqual(self.restarted, ["builders"])

    def test_a_session_started_again_goes_on_where_its_order_began(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.order(self.first)["env"]
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.assertEqual(os.path.basename(versions.env_for_start(self.config(), "builders")), old)
        self.assertNotEqual(os.path.basename(versions.env_for_start(self.config(), "readers")), old)
        self.board._order_change(self.vault, self.first, "kit", NOW, "t", lambda rec, o: o.update(status="done"))
        self.assertEqual(os.path.basename(versions.env_for_start(self.config(), "builders")), self.config().env_name("builders"))

    def test_an_environment_an_order_names_stays(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.order(self.first)["env"]
        for v in ("2.0", "1.0"):
            self.asked("clock==" + v, "--why", "a")
            self.turn()
            self.on("builders")
        self.turn()
        self.assertTrue(os.path.isdir(versions.prefix(self.config(), old)))


if __name__ == "__main__":
    unittest.main()
