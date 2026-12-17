#!/usr/bin/env python3
"""The third review of #44 (v19.2), items 1 and 2, through the watcher's own turn().

Item 1: a clear judged "did not take" stopped the agent for good. Nothing took it out of `clear_failed`; a clear owed
to it was never typed and never on Health; and `factory board pick` refused while that clear was owed. Now a newer
session seen at any later pass ends the failure and the clear owed to the old session; while the failure stands the
kit types it no clear, a pick is not refused for one, and Health keeps one finding naming the restart.

Item 2: the kit acted only on what an agent registered. Now it also goes by the monitor's lane and the board: an agent
whose lane has read idle for board.stopped_minutes, with no order picked or awaiting its verdict and work on its list,
is told as an idle agent is, registered or not (2b); one whose lane has read idle that long with an order picked is
typed one line naming the order and its three endings, once for that order in that session, and if it is still picked
and the lane still idle the same time again it is one finding on Health, kept while that holds (2a). Neither is typed
while the usage gate is shut, nor into a session that is not up; a session not up with an order picked is a finding
after the same time.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_third.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class Third(Wd.Watched):
    sessions = True

    def new_order(self, stem="readers"):
        r = self.run_board("add", "order", "clock-t2", stem, "--covers", "clock-t2-r1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def findings(self, stem="readers"):
        import floor
        return [f["what"] for f in floor.findings(self.config()) if f.get("letter") == stem]

    def open_of(self, stem="readers"):
        return sorted((o["id"] for o in self.board.load(self.vault).orders.values()
                       if o["agent"] == stem and o["status"] == "open"), key=lambda i: int(i.split("-")[1]))

    def state(self):
        return self.loop.read_state(self.config())

    def pick(self, oid, stem="readers"):
        return self.run_board("pick", oid, where=stem)

    def stuck(self, oid, stem="readers"):
        r = self.run_board("stuck", oid, "--where", "the store", "--why", "cannot tell", where=stem)
        self.assertEqual(r.returncode, 0, r.stderr)

    def failed_clear(self):
        """S3 of the review: the first order stuck and cleared; the lane's session never changes; ten minutes on the
        clear is judged not to have taken. -> the next open order."""
        self.new_order()
        self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        first = self.open_of()[0]
        self.assertEqual(self.pick(first).returncode, 0)
        self.lane("readers", state="working", last_call=NOW, session="a", session_t0=NOW - 60)
        self.turn(NOW + MIN)
        self.stuck(first)
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 3 * MIN)
        for k in (5, 10, 14):
            self.lane("readers", state="working", last_call=NOW + k * MIN, ctx=20000, session="a", session_t0=NOW - 60)
            self.turn(NOW + k * MIN)
        self.assertEqual(self.state().get("clear_failed"), ["readers"])
        return self.open_of()[0]


class Item1AFailedClear(Third):
    stamps = False            # v20.3 (K1): these clears do not take: the CLI begins no new session
    def test_a_newer_session_ends_the_failure_and_the_clear_owed_to_the_old_one(self):
        nxt = self.failed_clear()
        self.assertEqual(self.pick(nxt).returncode, 0)
        self.lane("readers", state="working", last_call=NOW + 15 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 15 * MIN)
        self.stuck(nxt)
        self.turn(NOW + 16 * MIN)
        for k in (17, 20, 40):                    # the owner restarts the agent: a new session, begun after it all
            self.lane("readers", state="idle", last_call=NOW + 17 * MIN, session="c", session_t0=NOW + 17 * MIN)
            self.turn(NOW + k * MIN)
        st = self.state()
        self.assertEqual(st.get("clear_failed") or [], [])
        self.assertNotIn("readers", st.get("clears_owed") or {})
        self.assertEqual([f for f in self.findings() if "did not take" in f], [], "its finding goes")
        third = self.new_order()
        self.board.settle(self.vault, NOW + 41 * MIN)
        r = self.pick(third)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_with_the_failure_standing_the_next_order_is_picked_and_health_names_the_restart(self):
        nxt = self.failed_clear()
        r = self.pick(nxt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("readers", state="working", last_call=NOW + 15 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 15 * MIN)
        self.stuck(nxt)                           # mid-turn: no clear owed to a session the kit no longer clears
        before = len(self.typed_to("readers"))
        for k in (16, 20, 80, 200):
            self.lane("readers", state="idle", last_call=NOW + 16 * MIN, session="a", session_t0=NOW - 60)
            self.turn(NOW + k * MIN)
        self.assertNotIn("/clear", self.typed_to("readers")[before:], "the kit types it no clear")
        self.assertNotIn("readers", self.state().get("clears_owed") or {})
        third = self.new_order()
        self.board.settle(self.vault, NOW + 201 * MIN)
        r = self.pick(third)
        self.assertEqual(r.returncode, 0, r.stderr)
        mine = [f for f in self.findings() if "did not take" in f or "not being cleared" in f]
        self.assertEqual(len(mine), 1, self.findings())
        self.assertIn("factory restart readers", mine[0])


class Item2Stopped(Third):
    def held_then_cleared(self):
        """S2 of the review: the agent asks (held), is cleared and given its start line, reads its list, finds nothing
        open and ends its turn without registering idle. -> (order, question)."""
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        self.lane("readers", state="working", last_call=NOW, session="a", session_t0=NOW - 60)
        self.turn(NOW + MIN)
        r = self.run_board("ask", wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store",
                           where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 3 * MIN)
        self.lane("readers", state="idle", last_call=NOW + 4 * MIN, session="b", session_t0=NOW + 3 * MIN + 5)
        self.turn(NOW + 5 * MIN)
        return wo, [l for l in self.board.load(self.vault).orders[wo]["links"] if l["kind"] == "question"][-1]["id"]

    def stay_idle(self, minutes, session="b", t0=NOW + 3 * MIN + 5, last=NOW + 4 * MIN):
        for k in minutes:
            self.lane("readers", state="idle", last_call=last, session=session, session_t0=t0)
            self.turn(NOW + k * MIN)

    def test_2b_a_freed_order_is_told_once_to_a_session_that_never_registered_idle(self):
        wo, q = self.held_then_cleared()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + 6 * MIN)
        self.stay_idle((7, 8, 30, 120, 600))
        told = [k for k in self.typed_to("readers") if wo in k]
        self.assertEqual(len(told), 1, self.typed_to("readers"))
        self.assertIn("is free", told[0])

    def test_2b_a_mail_order_is_told_the_same_way(self):
        self.held_then_cleared()
        path = os.path.join(self.root, "mail", "readers", "2026-11-30-builders-a-note.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("**From:** builders\n**To:** readers\n**Asking for:** a reply: does the parser move?\n\nThe parser.\n")
        os.utime(path, (NOW - 600 * MIN, NOW - 600 * MIN))
        self.stay_idle((7, 30, 120, 600))
        mail = [o["id"] for o in self.board.load(self.vault).orders.values() if o.get("kind") == "mail"
                and o["agent"] == "readers"]
        self.assertEqual(len(mail), 1)
        self.assertEqual(len([k for k in self.typed_to("readers") if mail[0] in k]), 1, self.typed_to("readers"))

    def test_2b_a_reopened_order_is_told_the_same_way(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        self.lane("readers", state="working", last_call=NOW, session="a", session_t0=NOW - 60)
        self.turn(NOW + MIN)
        r = self.run_board("done", wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        wait = self.config().board["verdict_wait_minutes"]
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + (wait + 4) * MIN)         # no verdict in the wait: cleared
        t0 = NOW + (wait + 4) * MIN + 5
        self.lane("readers", state="idle", last_call=t0 + 30, session="b", session_t0=t0)
        self.turn(NOW + (wait + 6) * MIN)
        r = self.run_board("rule", wo, "deny", "--failed", "clock-t2-r1", "the store is not read", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(wo), "open")
        self.stay_idle([wait + k for k in (7, 20, 60, 200)], t0=t0, last=t0 + 30)
        told = [k for k in self.typed_to("readers") if wo in k and "denied" in k]
        self.assertEqual(len(told), 1, self.typed_to("readers"))

    def test_2a_a_turn_ended_with_an_order_picked_gets_one_line_then_one_finding(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        self.lane("readers", state="working", last_call=NOW, session="a", session_t0=NOW - 60)
        self.turn(NOW + MIN)
        bound = self.config().board["stopped_minutes"]
        self.stay_idle(range(2, 2 * bound + 6, 2), session="a", t0=NOW - 60, last=NOW + 2 * MIN)
        lines = [k for k in self.typed_to("readers") if wo in k]
        self.assertEqual(len(lines), 1, self.typed_to("readers"))
        for ending in ("factory board done %s" % wo, "ask", "run", "wait", "factory board stuck %s" % wo):
            self.assertIn(ending, lines[0])
        self.assertEqual(len([f for f in self.findings() if wo in f]), 1, self.findings())
        self.stay_idle(range(2 * bound + 6, 2 * bound + 60, 7), session="a", t0=NOW - 60, last=NOW + 2 * MIN)
        self.assertEqual(len([k for k in self.typed_to("readers") if wo in k]), 1, "once that order, that session")
        self.assertEqual(len([f for f in self.findings() if wo in f]), 1, "kept, once")
        self.stuck(wo)
        self.stay_idle((2 * bound + 70, 2 * bound + 72), session="a", t0=NOW - 60, last=NOW + 2 * MIN)
        self.assertEqual([f for f in self.findings() if wo in f and "picked" in f], [], "gone with its cause")

    def test_a_working_lane_gets_neither(self):
        wo = self.new_order()
        other, q = None, None
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        for k in range(1, 120, 5):
            self.lane("readers", state="working", last_call=NOW + k * MIN, session="a", session_t0=NOW - 60)
            self.turn(NOW + k * MIN)
        self.assertEqual([k for k in self.typed_to("readers") if wo in k], [])
        self.assertEqual([f for f in self.findings() if wo in f], [])

    def test_nothing_is_typed_while_the_gate_is_shut(self):
        wo, q = self.held_then_cleared()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + 6 * MIN)
        self.gate = True
        self.stay_idle((7, 30, 120, 600))
        self.assertEqual([k for k in self.typed_to("readers") if wo in k], [])

    def test_a_session_not_up_with_an_order_picked_is_a_finding_after_the_same_time(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        self.up.discard("readers")
        bound = self.config().board["stopped_minutes"]
        for k in range(1, bound + 4, 2):
            self.turn(NOW + k * MIN)
        self.assertEqual(self.typed_to("readers")[-1:] and [k for k in self.typed_to("readers") if wo in k], [])
        self.assertEqual(len([f for f in self.findings() if wo in f]), 1, self.findings())

    def test_the_setting(self):
        import factory_config
        self.assertEqual(self.config().board["stopped_minutes"], 10)
        for bad in ("0", "1.5", "true", '"x"'):
            self.write_config(Wd.CONFIG + "\n[board]\nstopped_minutes = %s\n" % bad)
            with self.assertRaises(factory_config.ConfigError):
                self.config()


if __name__ == "__main__":
    unittest.main()
