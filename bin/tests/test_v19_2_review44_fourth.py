#!/usr/bin/env python3
"""The fourth review of #44 (v19.2), findings 1 to 5 and 8, through the watcher's own turn().

1  the millwright has no monitor lane (the monitor leaves it out), so the loop never saw its turn end: every clear owed
   to it stayed owed and refused its next pick. The loop now reads its tmux pane as its lane: idle once the pane has
   printed nothing for PANE_QUIET_SECONDS. And a clear owed to any agent with no lane at all refuses no pick past
   board.clear_owed_minutes: it is treated as a clear that did not take, one finding naming `factory restart`.
2  a denial or "tests accepted" typed into a session that had read idle board.stopped_minutes was followed, the same
   pass, by the "still picked" line. A line the loop types into a session restarts its stopped count.
3  a stopped agent (not registered idle) told of an order it did not take was told again on every stop. It is told
   once a session: what it was told is kept while its lane's session is the same, and dropped at a clear.
4  the findings for an order picked and not worked named `free`, which the board refuses for a picked order; they name
   `factory board stuck <wo> --where ... --why ...`, then `factory board free <wo>`.
5  the lanes were read with no age bound, so a monitor that stopped froze the loop's view. The collector stamps its
   heartbeat (meta `beat`) every tick; lanes under a beat older than LANES_STALE_SECONDS are no lanes.
8  a failed clear that ended late (the monitor late) forgot that the new session had already ended an order, so a
   second pick in that session was accepted. The ending is kept, and a clear is owed when the failure ends.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_fourth.py'
"""
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class Fourth(Wd.Watched):
    sessions = True
    no_lane = ()              # the stems whose lanes_now row the monitor does not write
    beat = None               # the collector's heartbeat (meta `beat`), when the test writes one

    def setUp(self):
        super().setUp()
        import fleetwatch
        self.pane = {}
        old = fleetwatch.session_activity
        self.addCleanup(lambda: setattr(fleetwatch, "session_activity", old))
        fleetwatch.session_activity = lambda config, stem: self.pane.get(stem)

    def write_lanes(self, now):
        super().write_lanes(now)
        con = sqlite3.connect(self.config().monitor["history_db"])
        for stem in self.no_lane:
            con.execute("DELETE FROM lanes_now WHERE id = ?", (stem,))
        if self.beat is not None:
            con.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
            con.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('beat', ?)", (repr(float(self.beat)),))
        con.commit()
        con.close()

    def new_order(self, stem="readers"):
        r = self.run_board("add", "order", "clock-t2", stem, "--covers", "clock-t2-r1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def findings(self, stem="readers"):
        import floor
        return [f["what"] for f in floor.findings(self.config()) if f.get("letter") == stem]

    def L(self, state="idle", session="a", t0=NOW - 60, last=None, stem="readers"):
        self.lane(stem, state=state, last_call=last or NOW, session=session, session_t0=t0)


class Millwright(Fourth):
    no_lane = ("wright",)

    def setUp(self):
        super().setUp()
        self.write_config(Wd.CONFIG + '\n[agents.wright]\ntype = "millwright"\ndir = "millwright"\n')
        os.makedirs(os.path.join(self.root, "millwright"), exist_ok=True)
        os.makedirs(os.path.join(self.root, "mail", "issues", "handled"), exist_ok=True)
        self.up.add("wright")
        import theloop                    # the fifth review (S3): its Stop hook let its turn end when the pane printed
        old = theloop.turn_ended
        self.addCleanup(lambda: setattr(theloop, "turn_ended", old))
        theloop.turn_ended = lambda config, stem: self.pane.get(stem)

    def issue(self, name):
        path = os.path.join(self.root, "mail", "issues", name)
        with open(path, "w") as h:
            h.write("**From:** builders\n**To:** issues\n**Asking for:** a fix in your repo\n\nThe hook refuses a pick.\n")
        return path

    def mine(self):
        return sorted((o["id"] for o in self.board.load(self.vault).orders.values() if o["agent"] == "wright"),
                      key=lambda i: int(i.split("-")[1]))

    def test_an_issue_order_filed_is_cleared_and_the_next_is_picked(self):
        first_letter = self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.issue("2026-11-30-builders-second-issue.md")
        self.pane["wright"] = NOW - 600
        self.turn(NOW)
        first, nxt = self.mine()
        self.assertEqual(self.run_board("pick", first, where="millwright").returncode, 0)
        self.pane["wright"] = NOW + 2 * MIN                       # it works: its pane prints
        self.turn(NOW + 2 * MIN)
        os.rename(first_letter, os.path.join(self.root, "mail", "issues", "handled", os.path.basename(first_letter)))
        self.pane["wright"] = NOW + 3 * MIN                       # its turn ends: the pane goes quiet
        for k in range(4, 16, 2):
            self.turn(NOW + k * MIN)
        self.assertIn("/clear", self.typed_to("wright"), "its session is cleared once its pane is quiet")
        self.pane["wright"] = NOW + 16 * MIN                      # the cleared session reads its list
        self.turn(NOW + 16 * MIN)
        r = self.run_board("pick", nxt, where="millwright")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.findings("wright"), [])

    def test_an_idle_millwright_is_typed_one_line_for_a_new_issue(self):
        self.pane["wright"] = NOW - 600
        self.turn(NOW)
        r = self.run_board("idle", "wright", where="millwright")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.issue("2026-11-30-builders-later-issue.md")
        for k in range(4, 40, 4):
            self.turn(NOW + k * MIN)
        oid = self.mine()[0]
        self.assertEqual(len([x for x in self.typed_to("wright") if oid in x]), 1, self.typed_to("wright"))

    def test_a_working_pane_is_not_cleared_mid_turn(self):
        letter = self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.pane["wright"] = NOW - 600
        self.turn(NOW)
        first = self.mine()[0]
        self.assertEqual(self.run_board("pick", first, where="millwright").returncode, 0)
        os.rename(letter, os.path.join(self.root, "mail", "issues", "handled", os.path.basename(letter)))
        for k in range(2, 12, 2):
            self.pane["wright"] = NOW + k * MIN                   # still printing: its turn runs
            self.turn(NOW + k * MIN)
        self.assertNotIn("/clear", self.typed_to("wright"))


class NoLaneAtAll(Fourth):
    no_lane = ("readers",)

    def test_a_clear_owed_with_no_lane_refuses_no_pick_past_the_bound_and_names_the_restart(self):
        a, b = self.new_order(), self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.turn(NOW + MIN)
        r = self.run_board("stuck", a, "--where", "the store", "--why", "cannot tell", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.assertNotEqual(self.run_board("pick", b, where="readers").returncode, 0, "owed: refused at first")
        for k in range(10, 80, 10):
            self.turn(NOW + k * MIN)
        r = self.run_board("pick", b, where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any("factory restart readers" in f for f in self.findings()), self.findings())


class OneLineAPass(Fourth):
    def reported(self, mode=None):
        if mode:
            self.write_config(Wd.CONFIG + '\n[board]\ntests_and_code = "%s"\n' % mode)
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", wo, where="readers").returncode, 0)
        self.L("working")
        self.turn(NOW + MIN)
        r = self.run_board("done", wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        for k in (3, 5, 9, 13, 17):                   # it waits for its verdict, idle, inside the 30 min wait
            self.L("idle")
            self.turn(NOW + k * MIN)
        return wo

    def test_a_denial_is_the_one_line_at_its_pass(self):
        wo = self.reported()
        before = len(self.typed_to("readers"))
        r = self.run_board("rule", wo, "deny", "--failed", "clock-t2-r1", "the test does not prove r1", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.L("idle")
        self.turn(NOW + 19 * MIN)
        new = self.typed_to("readers")[before:]
        self.assertEqual(len(new), 1, new)
        self.assertIn("was denied", new[0])

    def test_tests_accepted_is_the_one_line_at_its_pass(self):
        wo = self.reported(mode="one")
        before = len(self.typed_to("readers"))
        r = self.run_board("rule", wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.L("idle")
        self.turn(NOW + 19 * MIN)
        new = self.typed_to("readers")[before:]
        self.assertEqual(len(new), 1, new)
        self.assertIn("tests accepted", new[0])


class ToldOnceASession(Fourth):
    def test_a_stopped_trade_is_told_of_an_order_once_a_session(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        for k in range(0, 13, 2):
            self.L("idle", last=NOW - 3600)
            self.turn(NOW + k * MIN)
        t = 14
        for cycle in range(3):                        # it reads its list (a short turn) and stops; picks nothing
            self.L("working", last=NOW + t * MIN)
            self.turn(NOW + t * MIN)
            t += 2
            for k in range(6):
                self.L("idle", last=NOW + t * MIN)
                self.turn(NOW + t * MIN)
                t += 2
        self.assertEqual(len([x for x in self.typed_to("readers") if wo in x]), 1)

    def test_a_new_session_is_told_again(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        for k in range(0, 13, 2):
            self.L("idle", last=NOW - 3600)
            self.turn(NOW + k * MIN)
        t = 14
        self.L("working", session="b", t0=NOW + t * MIN, last=NOW + t * MIN)   # the owner restarted it
        self.turn(NOW + t * MIN)
        for k in range(1, 8):
            self.L("idle", session="b", t0=NOW + 14 * MIN, last=NOW + 15 * MIN)
            self.turn(NOW + (t + 2 * k) * MIN)
        self.assertEqual(len([x for x in self.typed_to("readers") if wo in x]), 2)

    def test_the_inspector_is_told_its_ruling_once_a_session(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", wo, where="readers").returncode, 0)
        self.L("working")
        self.turn(NOW + MIN)
        r = self.run_board("done", wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        t = 2
        for k in range(7):
            self.L("idle")
            self.L("idle", stem="inspector", session="i1", last=NOW - 3600)
            self.turn(NOW + t * MIN)
            t += 2
        for cycle in range(3):
            self.L("working", stem="inspector", session="i1", last=NOW + t * MIN)
            self.turn(NOW + t * MIN)
            t += 2
            for k in range(6):
                self.L("idle", stem="inspector", session="i1", last=NOW + t * MIN)
                self.turn(NOW + t * MIN)
                t += 2
        self.assertEqual(len([x for x in self.typed_to("inspector") if wo in x]), 1)


class TheFindingsNameACommandTheBoardTakes(Fourth):
    def test_a_picked_order_whose_session_is_not_up(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", wo, where="readers").returncode, 0)
        self.up.discard("readers")
        for k in range(2, 30, 4):
            self.turn(NOW + k * MIN)
        found = " ".join(self.findings())
        self.assertIn("factory board stuck %s" % wo, found)
        self.assertNotIn("or free it", found)
        r = self.run_board("stuck", wo, "--where", "the store", "--why", "its session is down", where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_picked_order_whose_session_stopped(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", wo, where="readers").returncode, 0)
        for k in range(2, 40, 2):
            self.L("idle", last=NOW + MIN)
            self.turn(NOW + k * MIN)
        found = " ".join(self.findings())
        self.assertIn("factory board stuck %s" % wo, found)
        self.assertNotIn("or free the order", found)


class StaleLanes(Fourth):
    def picked_then_stuck(self):
        a = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.L("working")
        self.turn(NOW + MIN)
        r = self.run_board("stuck", a, "--where", "the store", "--why", "cannot tell", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.L("idle", last=NOW - 60)

    def test_a_fresh_heartbeat_reads_the_lanes(self):
        self.beat = NOW
        self.picked_then_stuck()
        self.beat = NOW + 3 * MIN
        self.turn(NOW + 3 * MIN)
        self.assertIn("/clear", self.typed_to("readers"))

    def test_under_a_stale_heartbeat_a_form_filed_gives_no_clear(self):
        self.beat = NOW - 10 * MIN                   # the collector stopped before the test began
        self.picked_then_stuck()
        for k in range(3, 30, 3):                     # the collector has stopped: its last rows stay, idle
            self.turn(NOW + k * MIN)
        self.assertNotIn("/clear", self.typed_to("readers"))
        import theloop
        self.assertEqual(theloop.read_lanes(self.config(), NOW + 30 * MIN), {})

    def test_a_stale_heartbeat_is_no_lanes_on_health(self):
        self.beat = NOW - 10 * MIN                   # the collector stopped before the test began
        self.picked_then_stuck()
        for k in range(10, 90, 10):
            self.turn(NOW + k * MIN)
        import floor
        self.assertTrue(any("no monitor lanes" in f["what"] for f in floor.findings(self.config())
                            if f.get("letter") == "loop"))


class AFailureEndsLate(Fourth):
    stamps = False            # v20.3 (K1): no SessionStart stamp: only the monitor's lane can show the new session

    def test_the_new_session_s_ending_is_kept_and_cleared_when_the_failure_ends(self):
        a, b, c = self.new_order(), self.new_order(), self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.L("working")
        self.turn(NOW + MIN)
        self.run_board("stuck", a, "--where", "x", "--why", "y", where="readers")
        self.L("idle")
        self.turn(NOW + 3 * MIN)                      # cleared; the lane still reads session a (the monitor late)
        for k in (5, 9, 13):
            self.L("working", last=NOW + k * MIN)
            self.turn(NOW + k * MIN)
        self.assertEqual(self.loop.read_state(self.config()).get("clear_failed"), ["readers"])
        self.assertEqual(self.run_board("pick", b, where="readers").returncode, 0)
        self.L("working")
        self.turn(NOW + 15 * MIN)
        self.run_board("stuck", b, "--where", "x", "--why", "y", where="readers")
        self.L("idle")
        self.turn(NOW + 17 * MIN)                     # not cleared: its clears do not take
        before = len(self.typed_to("readers"))
        self.L("idle", session="b", t0=NOW + 3 * MIN + 5)    # the monitor catches up: session b began at the clear
        self.turn(NOW + 19 * MIN)
        self.assertIn("/clear", self.typed_to("readers")[before:], "session b ended %s: cleared now" % b)


if __name__ == "__main__":
    unittest.main()
