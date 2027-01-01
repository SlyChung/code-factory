#!/usr/bin/env python3
"""v21 (K2, K3, K4): several orders in work at once.

K2  A room's order past its baseline takes a place nobody needs; the rooms' orders have them in this order: an order denied and come back, a code order whose tests are confirmed, a new tests
    order. A pick that needs a place there is none of is refused with one line saying what holds the places.
K3  A room has one order to a repository from its pick to its verdict; a report no longer makes it wait; its session
    is cleared only when nothing is in work or past its context's cap, and a new session takes up each order in work;
    an order nobody works is named.
K4  The inspector rules several reports at once, one to a repository; its session is cleared once nothing is left.

    python3 -m unittest discover -s bin/tests -p 'test_v21_several.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
REPOS = ("alpha", "beta", "gamma", "delta")
REPORTERS = {"alpha": "readers", "beta": "masons", "gamma": "smiths"}   # each report from a room of its own
SCORE_OFF = "\n[places]\nmost = 24\n\n[board]\nscore = false\n"
EXTRA = '\n[agents.masons]\ntype = "room"\ndir = "masons"\n\n[agents.smiths]\ntype = "room"\ndir = "smiths"\n'


class Several(Wd.Watched):
    def setUp(self):
        super().setUp()
        self.write_config(Wd.CONFIG + EXTRA + "\n[places]\nmost = 24\n\n[board]\n")
        for d in ("masons", "smiths", "mail/masons", "mail/smiths"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        import floor
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt))
        import places
        self.places = places
        old = places.step
        self.addCleanup(lambda: setattr(places, "step", old))
        places.step = lambda config, now=None, rec=None: []       # the places are the test's: give()
        for stem in self.up:
            self.lane(stem, ctx=20000)
        self.tasks = {}
        for repo in REPOS:
            self.tasks[repo] = self.new_task("a piece in %s" % repo, component=repo)

    def give(self, n, t=None):
        # the loop's clock (NOW) and the board command's (the wall clock) both read it as fresh
        """v2.0.0 (part 4): places for all that the rooms and the inspector hold or could take now, and n more that are anybody's."""
        config, rec = self.config(), self.board.load(self.vault)
        now = max(NOW, time.time()) if t is None else t
        st = {"t": now, "own": {}, "places": n + sum(self.places.share(config, rec, 0)["wants"].values())}
        self.places._ranked(config, st, rec, st["places"], now)
        self.places._write_state(config, st)

    def order(self, repo, agent="builders", kind=None):
        """An open order of `agent` in `repo` (the toy's store: p1-t2-builders). -> its number."""
        task = "p1-t2-builders" if repo == "store" else self.tasks[repo]
        oid = self.board.add_order(self.vault, task, agent, NOW, who="planner",
                                   extra={"kind": kind} if kind else None)
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.status(oid), "open")
        return oid

    def reported(self, repo, agent=None):
        """A report waiting for the verdict, in `repo`, put there by the board's own moves."""
        agent = agent or REPORTERS[repo]
        oid = self.order(repo, agent)
        self.board.pick(self.vault, oid, agent, NOW)
        self.board.report_done(self.vault, oid, "abc1234", {}, agent, NOW)
        return oid

    def pick(self, oid, stem="builders"):
        return self.run_board("pick", oid, where=stem)

    def picked(self, oid, stem="builders"):
        r = self.pick(oid, stem)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def refused(self, oid, words, stem="builders"):
        r = self.pick(oid, stem)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(words, r.stderr)
        self.assertEqual(self.status(oid), "open")
        return r.stderr


class InspectionsFirst(Several):
    """v21.2 (K2) changes what these read: a report waiting holds the place its order was picked on, lent to the
    inspector, and reserves none of its own, so reports of other rooms no longer take a room's second place."""

    def test_three_reports_waiting_and_two_places_leave_a_room_its_second_order(self):
        for repo in ("alpha", "beta", "gamma"):
            self.reported(repo)
        self.give(2)
        self.picked(self.order("delta"))

    def test_with_its_places_taken_a_pick_says_so_in_one_line(self):
        self.give(1)
        self.picked(self.order("alpha"))
        why = self.refused(self.order("delta"), "no place free: 2 now")
        self.assertIn("held or wanted by builders 2", why)
        self.assertEqual(why.count("\n"), 1, "one line")

    def test_a_report_ruled_frees_nothing_a_room_s_second_order_waits_for(self):
        self.reported("alpha")
        self.reported("beta")
        self.give(1)
        self.picked(self.order("delta"))

    def test_two_reports_in_one_repository_take_one_place_between_them(self):
        self.reported("alpha")
        self.reported("alpha", agent="masons")
        self.give(1)
        self.picked(self.order("delta"))

    def test_the_three_kinds_of_room_order_are_taken_in_order(self):
        self.write_config(Wd.CONFIG + EXTRA + SCORE_OFF)          # v21.2 (K1): v21's classes, with the score off
        self.give(1)
        denied = self.order("alpha")
        self.board.pick(self.vault, denied, "builders", NOW)
        self.board.report_done(self.vault, denied, "abc1234", {}, "builders", NOW)
        self.board.rule(self.vault, denied, "deny", "the test proves nothing", "inspector", NOW, reopen=True)
        self.assertEqual(self.status(denied), "open")
        code = self.order("beta", kind="code")
        tests = self.order("gamma", kind="tests")
        self.refused(tests, "%s comes first: a denied order back on its list" % denied)
        self.refused(code, "%s comes first: a denied order back on its list" % denied)
        self.picked(denied)
        self.refused(tests, "%s was denied and is back in work on its place" % denied)    # v21.2 (K2)
        self.b("done", denied, "--commit", "abc1235")
        self.refused(tests, "%s comes first: a code order whose tests are confirmed" % code)
        self.refused(code, "no place free")           # v2.0.0 (part 4): the report's place went on to the inspection
        self.give(1)
        self.refused(tests, "%s comes first: a code order whose tests are confirmed" % code)
        self.picked(code)

    def test_a_lower_order_leaves_the_last_place_to_another_room_s_higher_one(self):
        self.write_config(Wd.CONFIG + EXTRA + SCORE_OFF)          # v21.2 (K1): v21's classes, with the score off
        readers_first = self.order("alpha", agent="readers")
        self.board.pick(self.vault, readers_first, "readers", NOW)
        back = self.order("beta", agent="readers")
        self.board.pick(self.vault, back, "readers", NOW)
        self.board.report_done(self.vault, back, "abc1234", {}, "readers", NOW)
        self.board.rule(self.vault, back, "deny", "no", "inspector", NOW, reopen=True)
        mine = self.order("gamma", kind="tests")
        self.give(1)
        why = self.refused(mine, "kept for %s" % back)
        self.assertIn("on readers's list", why)


class OneToARepository(Several):
    def test_two_picks_in_one_repository_are_refused_in_two_accepted(self):
        self.give(3)
        same = self.order("store")
        self.refused(same, "one order to a repository: %s is in work in store" % self.wo)
        self.picked(self.order("alpha"))

    def test_an_order_whose_task_names_no_repository_counts_as_every_one(self):
        self.give(3)
        self.board.change(self.vault, "p1-t1302-builders", {"component": ""}, "planner", NOW)
        self.refused(self.order("alpha"), "every repository")

    def test_a_pick_straight_after_a_report(self):
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.picked(self.order("alpha"))
        self.assertEqual(self.typed_to("builders"), [], "nothing cleared, nothing typed")

    def test_a_report_holds_no_place_so_its_room_picks_on_its_own(self):
        """v2.0.0 (part 4): before, the report held it until the verdict, and with no other free the pick was refused."""
        self.give(0)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.picked(self.order("alpha"))

    def test_an_ending_never_clears_while_another_order_is_in_work(self):
        self.give(1)
        self.turn(NOW)
        alpha = self.order("alpha")
        self.picked(alpha)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.turn(NOW + MIN)
        self.assertNotIn("/clear", self.typed_to("builders"))
        self.b("done", alpha, "--commit", "abc1234")
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "a report is in work too")
        self.board.rule(self.vault, alpha, "confirm", None, "inspector", NOW)
        self.turn(NOW + 3 * MIN)
        self.assertIn("/clear", self.typed_to("builders"), "nothing in work: cleared")

    def test_a_denial_reaches_the_session_beside_the_other_order(self):
        self.give(1)
        self.turn(NOW)
        alpha = self.order("alpha")
        self.picked(alpha)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.board.rule(self.vault, self.wo, "deny", "the test proves nothing", "inspector", NOW,
                        failed=["t2-r1"])
        self.turn(NOW + 2 * MIN)
        self.assertIn("the test proves nothing", self.typed_to("builders")[-1])
        self.assertNotIn("/clear", self.typed_to("builders"))


class TheClear(Several):
    def test_a_session_cleared_with_two_orders_in_work_takes_both_up(self):
        self.write_config(Wd.CONFIG + EXTRA + "\n[places]\nmost = 24\n\n[board]\nfinish_before_clear = false\n")  # v21.5 (K2)
        self.give(1)
        self.turn(NOW)
        alpha = self.order("alpha")
        self.picked(alpha)
        self.lane("builders", ctx=95000)                          # past the room's cap of 80,000
        self.turn(NOW + MIN)
        typed = self.typed_to("builders")
        self.assertEqual(typed[0], "/clear", typed)
        self.assertIn("2 orders in work: %s (picked), %s (picked)" % tuple(sorted([self.wo, alpha], key=self.board.naming.sort_key)), typed[1])
        self.lane("builders", ctx=20000)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.b("done", alpha, "--commit", "abc1235")
        self.assertEqual((self.status(self.wo), self.status(alpha)), ("reported", "reported"))

    def test_only_reports_left_past_the_wait_it_is_cleared_and_a_denial_returns_open(self):
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.turn(NOW + 32 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "no", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(self.wo), "open")


    def test_a_wait_clear_owed_mid_turn_is_typed_once_the_turn_ends(self):
        """Review 1 of #57 (1): the clear past the verdict wait, owed because the turn was running, keeps its force: the
        next pass types it, not refuses it for the reports in work."""
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.lane("builders", state="working", ctx=20000)          # under its cap
        self.turn(NOW + 32 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "its turn runs: owed")
        self.lane("builders", ctx=20000)
        self.turn(NOW + 34 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))

    def test_an_order_reported_again_after_a_wait_clear_is_cleared_past_the_wait_again(self):
        """Review 1 of #57 (3): an order cleared past the wait, denied back open, picked and reported again is waited
        for afresh: the record of the first clear does not stand for the second."""
        self.lane("builders", ctx=20000)                          # under its cap: only the wait clears it
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.turn(NOW + 32 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 1)
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "no", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 33 * MIN)
        self.picked(self.wo)
        self.turn(NOW + 34 * MIN)
        self.b("done", self.wo, "--commit", "abc1236", "--test", "t2-r1=test_one")
        self.turn(NOW + 35 * MIN)
        before = self.typed_to("builders").count("/clear")
        self.turn(NOW + 70 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), before + 1, "past the wait again: cleared again")


    def test_an_owed_wait_clear_is_dropped_once_a_new_order_is_picked(self):
        """Review 2 of #57 (2): the wait clear owed mid-turn is forced only while its reason holds: denied back open and
        picked again in the same turn, the busy guard applies again."""
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.lane("builders", state="working", ctx=20000)
        self.turn(NOW + 32 * MIN)
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "no", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.picked(self.wo)                                       # picked again in the same session
        self.lane("builders", ctx=20000)
        self.turn(NOW + 34 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "an order picked again in work: not cleared")

    def test_a_report_denied_and_reported_again_between_two_passes_is_waited_for_afresh(self):
        """Review 2 of #57 (3): the loop never sees the order out of reported, but its rulings went up."""
        self.lane("builders", ctx=20000)
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.turn(NOW + 32 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), 1)
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "no", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.picked(self.wo)
        self.b("done", self.wo, "--commit", "abc1236", "--test", "t2-r1=test_one")
        self.turn(NOW + 33 * MIN)
        before = self.typed_to("builders").count("/clear")
        self.turn(NOW + 70 * MIN)
        self.assertEqual(self.typed_to("builders").count("/clear"), before + 1, "past the wait again: cleared again")

    def test_a_forced_clear_emptied_from_the_box_stays_forced(self):
        """Review 2 of #57 (4): the typist's settle rebuilds the owed clear; it keeps the force."""
        import typist
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.lane("builders", state="working", ctx=20000)
        self.turn(NOW + 32 * MIN)
        old = typist.settle
        self.addCleanup(lambda: setattr(typist, "settle", old))
        typist.settle = lambda config, stem, now, enter_ok: ("emptied", "box") if stem == "builders" else (None, "box")
        self.lane("builders", ctx=20000)
        self.turn(NOW + 34 * MIN)
        typist.settle = old
        self.turn(NOW + 36 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))


    def test_an_owed_wait_clear_is_dropped_for_a_report_made_again_between_two_passes(self):
        """Review 3 of #57 (1): denied, picked and reported again before the pass that would type the owed clear: the new
        report has not waited, so the clear is not forced."""
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        self.lane("builders", state="working", ctx=20000)
        self.turn(NOW + 32 * MIN)
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "no", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.picked(self.wo)
        self.b("done", self.wo, "--commit", "abc1236", "--test", "t2-r1=test_one")
        self.lane("builders", ctx=20000)
        self.turn(NOW + 34 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "a fresh report: not cleared on the old wait")

    def test_a_forced_clear_owed_with_no_lane_keeps_its_force_for_when_the_lane_comes_back(self):
        """Review 3 of #57 (2): overdue() moves a clear owed past clear_owed_minutes with no lane to the failed ones; the
        entry the lane's return rebuilds the owed clear from keeps its force."""
        import theloop
        state = {"clears_owed": {"builders": {"why": "%s: no verdict in 30 min" % self.wo, "line": True, "since": NOW,
                                              "force": "wait"}}}
        failed = set()
        theloop.overdue(self.config(), state, {}, failed, NOW + 61 * MIN, lambda stem: True)
        self.assertIn("builders", failed)
        self.assertEqual(state["clear_failed_at"]["builders"].get("force"), "wait")


    def test_a_cap_clear_owed_with_no_lane_is_not_forced_into_a_session_now_under_its_cap(self):
        """Review 4 of #57: the lane read again shows a session under its cap (restarted): the cap's force is gone, and
        the busy guard keeps the clear out while an order is in work."""
        import theloop
        self.give(1)
        self.turn(NOW)
        config = self.config()
        st = theloop.read_state(config)
        st["clear_failed"] = sorted(set(st.get("clear_failed") or []) | {"builders"})
        st.setdefault("clear_failed_at", {})["builders"] = {
            "at": NOW, "ctx": None, "session": None, "no_lane": True, "force": True,
            "why": "its context 95000 tokens, past the cap of 80000, with %s in work" % self.wo}
        theloop.write_state(config, st)
        self.lane("builders", ctx=15000)
        self.turn(NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("/clear", self.typed_to("builders"), "under its cap, an order in work: not cleared")


    def test_a_wait_clear_s_force_outlives_a_cap_clear_tried_while_its_clears_failed(self):
        """Review 5 of #57: the failed wait clear (force "wait") and a cap clear tried meanwhile (force True): the lane
        read again under its cap, the wait clear is still owed forced, and typed."""
        import theloop
        self.give(1)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        config = self.config()
        st = theloop.read_state(config)
        st["clear_failed"] = sorted(set(st.get("clear_failed") or []) | {"builders"})
        st["cleared_waiting"] = sorted(set(st.get("cleared_waiting") or []) | {self.wo})
        st.setdefault("clear_failed_at", {})["builders"] = {
            "at": NOW + MIN, "ctx": None, "session": None, "no_lane": True, "force": "wait",
            "why": "%s: no verdict in 30 min" % self.wo}
        st.setdefault("ended_failed", {})["builders"] = {"why": "its context past the cap", "at": NOW + MIN,
                                                         "force": True}
        theloop.write_state(config, st)
        self.lane("builders", ctx=15000)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertIn("/clear", self.typed_to("builders"))


class NobodyAnswers(Several):
    def test_orders_in_work_with_no_subagent_running_are_named(self):
        self.give(1)
        self.turn(NOW)
        alpha = self.order("alpha")
        self.picked(alpha)
        for k in range(1, 8):
            self.turn(NOW + 2 * k * MIN)
        lines = [l for l in self.typed_to("builders") if "none of your subagents is running" in l]
        self.assertEqual(len(lines), 1, self.typed_to("builders"))
        self.assertIn(", ".join(sorted([self.wo, alpha], key=self.board.naming.sort_key)), lines[0])


class TheInspector(Several):
    def test_two_reports_in_two_repositories_are_ruled_in_one_session(self):
        self.give(1)
        self.turn(NOW)
        a, b = self.reported("alpha"), self.reported("beta")
        self.turn(NOW + MIN)
        self.holding("abc1234", "abc1235", "def5678")
        told = [l for l in self.typed_to("inspector") if "rule these 2 at once" in l]      # v21.2 (K2): its words
        self.assertEqual(len(told), 1, self.typed_to("inspector"))
        r = self.run_board("rule", a, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("/clear", self.typed_to("inspector"), "one left to rule")
        r = self.run_board("rule", b, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 3 * MIN)
        self.assertIn("/clear", self.typed_to("inspector"))

    def test_two_in_one_repository_are_ruled_in_turn(self):
        self.give(1)
        self.turn(NOW)
        self.reported("alpha")
        self.reported("alpha", agent="masons")
        self.turn(NOW + MIN)
        self.assertEqual([l for l in self.typed_to("inspector") if "at once" in l], [])


class TheSubagentLimit(Several):
    def test_a_room_and_the_inspector_may_run_subagents_for_every_place_they_may_hold(self):
        import factory_config
        import fleetsettings
        most = str(min(48, factory_config.cli_subagents()))         # a waiting parent and its helper are one place, and two to it
        limit = lambda stem: fleetsettings.desired(self.config(), stem)["env"]["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"]
        self.assertEqual({s: limit(s) for s in ("builders", "inspector", "keeper")},
                         {"builders": most, "inspector": most, "keeper": "3"}, "v2.0.0 (part 4): the count of the places says how many run")
        self.write_config(Wd.CONFIG + EXTRA + "\n[places]\nmost = 900\n")
        self.assertEqual(limit("builders"), str(factory_config.cli_subagents()), "never past the CLI's own")
        self.write_config(Wd.CONFIG + EXTRA)
        self.assertEqual((limit("builders"), limit("inspector")), ("3", "4"), "none counted: as v20.6; v22.2's order-inspector and its three")

if __name__ == "__main__":
    unittest.main()
