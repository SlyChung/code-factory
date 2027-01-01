#!/usr/bin/env python3
"""v2.0.0 (part 4, K3 and K4): a place is one running subagent, on the kit's side of the count (bin/seats.py, bin/places.py). The hook's own
tests are hooks/place_count/tests.

K3  An agent refused for want of a place is told, at its own prompt, when one is free, once; while the count cannot be read no
    place is lent and Health says so; the watcher's turn frees what a dead session held.
K4  A room picks an order on a place of its own whoever has it now; past its own only on one nobody needs. The inspection has what
    nobody needs, and never less than its own while reports wait.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_places.py'
"""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v21_several as V  # noqa: E402

NOW, MIN = V.NOW, V.MIN


class Seats(V.Several):
    """builders, masons, smiths and readers have one place of their own each, the inspection two."""

    def setUp(self):
        import places
        self.shipped = places.step
        super().setUp()
        import seats
        self.seats, self.count = seats, seats.count
        for stem in ("masons", "smiths"):
            self.up.add(stem) if isinstance(self.up, set) else self.up.append(stem)
            self.lane(stem, ctx=20000)

    def change(self, f):
        with self.count.locked(self.config()):
            state = self.count.read(self.config())
            f(state)
            self.count.write(self.config(), state, [], NOW)
        rec = getattr(self, "_rec", None)
        if rec is not None:
            rec._seats = None

    def short(self, order):
        """As the hook knows an order: by its number, which is all a subagent's description says."""
        return order and self.places.naming.short(order)

    def run_(self, stem, order, agent, parent=None, **more):
        self.change(lambda s: s["running"].append(dict({"id": "i" + agent, "stem": stem, "agent": agent, "parent": parent, "order": self.short(order),
                                                          "type": "builder", "since": NOW}, **more)))

    def end(self, agent):
        self.change(lambda s: s.update(running=[r for r in s["running"] if r["agent"] != agent]))

    def line(self, stem, order, since, **more):
        self.change(lambda s: s["waiting"].append(dict({"stem": stem, "order": self.short(order), "since": since, "tier": 0, "score": 0}, **more)))

    def waits(self):
        return self.count.read(self.config())["waiting"]

    def places_now(self, n, holding=False):
        st = self.places.read_state(self.config())
        st.update(places=n, t=NOW, holding=holding, own=st.get("own") or {})
        self.places._write_state(self.config(), st)


class TheTell(Seats):
    LINE = "A place is free for"

    def said(self, stem):
        return [l for l in self.typed_to(stem) if self.LINE in l]

    def test_it_is_told_at_its_prompt_once_and_the_first_in_line_alone(self):
        self.places_now(1)
        one = self.order("alpha", "smiths")
        self.run_("builders", self.wo, "a1")
        self.line("smiths", one, NOW - 5 * MIN)
        self.line("masons", None, NOW - 3 * MIN)
        self.turn(NOW)
        self.assertEqual((self.said("smiths"), self.said("masons")), ([], []), "none is free")
        self.end("a1")
        self.lane("smiths", state="working", ctx=20000)
        self.turn(NOW + MIN)
        self.assertEqual(self.said("smiths"), [], "its own turn runs")
        self.lane("smiths", state="working", own="idle", subs=2, ctx=20000)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.said("smiths"), ["A place is free for %s: start its subagent now. It is kept for you for 5 minutes." % self.short(one)])
        self.turn(NOW + 3 * MIN)
        self.assertEqual((len(self.said("smiths")), self.said("masons")), (1, []))
        self.assertEqual(self.waits()[0]["told"], NOW + 2 * MIN)

    def test_a_line_that_does_not_go_in_is_said_again_and_nothing_is_kept_as_told(self):
        self.places_now(1)
        self.line("smiths", None, NOW - 5 * MIN)
        sent = []
        got = self.seats.tells(self.config(), NOW, lambda s, t: sent.append(s) or ("waits", "text in its box"), lambda s: None)
        self.assertIn("did not go in", got[0][1])
        self.assertNotIn("told", self.waits()[0])
        got = self.seats.tells(self.config(), NOW, lambda s, t: sent.append(s) or ("submitted", ""), lambda s: None)
        self.assertEqual((sent, self.waits()[0]["told"]), (["smiths", "smiths"], NOW))

    def test_a_count_that_cannot_be_written_tells_nobody_and_stops_nothing(self):
        """The first review of K3 and K4: the line was typed, then the write raised out of the watcher's pass, each turn again."""
        self.places_now(1)
        self.line("smiths", None, NOW - 5 * MIN)
        sent = []
        with mock.patch.object(self.count, "write", side_effect=OSError("read-only")):
            got = self.seats.tells(self.config(), NOW, lambda s, t: sent.append(s) or ("submitted", ""), lambda s: None)
        self.assertEqual(sent, [])
        self.assertIn("the count cannot be written: read-only", got[0][1])

    def test_an_agent_that_cannot_be_told_keeps_no_place_empty(self):
        """... : a room in line behind a turn of 40 minutes kept the free place from everybody."""
        self.places_now(1)
        self.line("smiths", None, NOW - 9 * MIN)
        self.line("masons", None, NOW - 3 * MIN)
        told, may = [], lambda s: "its turn is not over" if s == "smiths" else None
        tells = lambda t: self.seats.tells(self.config(), t, lambda s, l: told.append(s) or ("submitted", ""), may)      # noqa: E731
        self.assertIn("its turn is not over", tells(NOW)[0][1])
        self.places_now(1)
        tells(NOW + 5 * MIN)
        self.assertEqual(told, [], "it may still end its turn")
        tells(NOW + 5 * MIN + 1)
        self.assertEqual(told, ["masons"])
        self.change(lambda s: s.update(waiting=[c for c in s["waiting"] if c["stem"] == "smiths"]))
        may = lambda s: None                                                                                              # noqa: E731
        tells(NOW + 6 * MIN)
        self.assertEqual((told, "busy" in self.waits()[0]), (["masons", "smiths"], False), "its turn in line stands")

    def test_a_claim_whose_order_needs_no_subagent_is_dropped(self):
        self.places_now(1)
        self.run_("builders", self.wo, "a1")
        self.line("builders", self.wo, NOW - MIN)
        self.line("inspector", self.wo, NOW - MIN)
        rec = self.board.load(self.vault)
        self.seats.turn(self.config(), NOW, rec)
        self.assertEqual(len(self.waits()), 2, "one that asks for a finished order from the start is told as any: the fourteenth review")
        rec.orders[self.wo]["status"] = "reported"
        self.seats.turn(self.config(), NOW, rec)
        self.assertEqual([c["stem"] for c in self.waits()], ["inspector"], "a report waits for its ruling")
        rec.orders[self.wo]["status"] = "done"
        self.seats.turn(self.config(), NOW, rec)
        self.assertEqual(self.waits(), [])
        self.line("smiths", self.wo, NOW)
        self.seats.turn(self.config(), NOW, rec)
        self.assertEqual([c["stem"] for c in self.waits()], ["smiths"], "its scout reads how another's order was done")
        self.change(lambda s: s.update(waiting=[]))
        rec.orders[self.wo].update(status="reported", kind="met", agent="inspector")
        self.line("inspector", self.wo, NOW - MIN)
        self.seats.turn(self.config(), NOW, rec)
        self.assertEqual(len(self.waits()), 1, "a check of what is met already is its own to rule")
        self.assertEqual(self.seats.ranks(self.config(), rec)[self.short(self.wo)][0], 0, "every order has its rank, not a room's only")

    def test_one_told_before_a_halt_is_told_again(self):
        """The fourth review: its five minutes ran on through the halt, and its claim was dropped as not taken up."""
        import placelog
        self.places_now(1)
        self.line("smiths", None, NOW - MIN, told=NOW)
        self.seats.turn(self.config(), NOW + MIN)
        self.assertIn("told", self.waits()[0])
        placelog._write_state(self.config(), {"t": NOW, "since": NOW, "stopped": "halt", "stopped_at": NOW})
        self.seats.turn(self.config(), NOW + 60 * MIN)
        self.assertNotIn("told", self.waits()[0])

    def test_after_a_stop_it_is_told_again_once(self):
        """The nineteenth review: while the step failed the stop stood, and the same line was typed each turn."""
        import placelog
        self.places_now(1)
        self.line("smiths", None, NOW - MIN, told=NOW - MIN)
        placelog._write_state(self.config(), {"t": NOW, "since": NOW - 9 * MIN, "stopped": "halt", "stopped_at": NOW})
        sent = []
        for n in range(1, 4):
            self.seats.turn(self.config(), NOW + n * MIN)
            self.seats.tells(self.config(), NOW + n * MIN, lambda s, t: sent.append(s) or ("submitted", ""), lambda s: None)
        self.assertEqual(sent, ["smiths"])

    def test_a_housekeeping_s_claim_is_told_again_when_another_took_its_place_and_goes_with_an_order(self):
        """The twentieth review."""
        self.places_now(1)
        self.run_("builders", self.wo, "b1")
        waits = lambda: [(c["stem"], c.get("told"), c.get("tidy")) for c in self.seats.waiting(self.config())]       # noqa: E731
        self.assertTrue(self.seats.no_place(self.config(), "smiths", NOW))
        self.assertEqual(waits(), [("smiths", None, True)])
        with self.seats.count.locked(self.config()):
            state = self.seats.count.read(self.config())
            state["waiting"][0]["told"] = NOW
            self.seats.count.write(self.config(), state, [], NOW)
        self.assertTrue(self.seats.no_place(self.config(), "smiths", NOW + MIN))
        self.assertEqual(waits(), [("smiths", None, True)])
        rec = self.board.load(self.vault)
        self.seats.turn(self.config(), NOW + MIN, rec)
        busy = any(o.get("agent") == "smiths" for o in rec.orders.values())
        self.assertEqual(len(waits()), 0 if busy else 1)
        next(iter(rec.orders.values())).update(agent="smiths", status="open")
        self.seats.turn(self.config(), NOW + MIN, rec)
        self.assertEqual(waits(), [])

    def test_whom_it_may_tell_is_looked_up_without_the_count_s_lock(self):
        """The twenty-ninth review: a hook waits for the lock 4 seconds, and a look at tmux may take as long."""
        self.places_now(5)
        self.line("smiths", self.wo, NOW)

        def may(stem):
            with self.count.locked(self.config()):
                return "busy"
        self.assertEqual(self.seats.reachable(self.config(), NOW, may), {"smiths": "busy"})
        self.assertEqual(self.waits()[0]["busy"], NOW)

    def test_a_place_found_for_housekeeping_is_kept_for_it(self):
        """The thirty-third review: two rooms were told that one place was theirs, and both runs' clocks began."""
        self.places_now(1)
        self.assertIsNone(self.seats.no_place(self.config(), "masons", NOW))
        self.assertIn("kept for masons", self.seats.no_place(self.config(), "smiths", NOW))
        self.assertEqual([(c["stem"], bool(c.get("told"))) for c in self.waits()], [("masons", True), ("smiths", False)])

    def test_a_housekeeping_that_does_not_open_gives_its_place_up(self):
        """The thirty-fourth review."""
        import housekeep
        self.places_now(1)
        with mock.patch.object(housekeep, "repositories", return_value=["/r"]), mock.patch.object(housekeep.subprocess, "run"), \
                mock.patch("copies.on", return_value=True), mock.patch("copies.dirty", return_value=False), mock.patch("spaces.name_of", return_value=None), \
                mock.patch.object(housekeep, "_own_copy", side_effect=housekeep.Refused("no copy")):
            with self.assertRaises(housekeep.Refused):
                housekeep.start(self.config(), "smiths", NOW)
        self.assertEqual(self.waits(), [])

    def test_a_place_is_kept_as_the_hook_keeps_it(self):
        """The thirty-fourth review: one for whom none is kept, and every one in a hold, were kept on the screen and in the record."""
        import placelog
        rec = self.board.load(self.vault)
        counts = lambda: [placelog.view(self.config(), rec, NOW)["counts"][k] for k in ("kept", "free", "in_line")]          # noqa: E731
        self.places_now(6)
        self.line("smiths", self.wo, NOW - 60 * MIN, n=3)
        self.assertEqual(counts(), [3, 3, 3])
        self.change(lambda s: s["waiting"][0].update(busy=NOW - 60 * MIN))
        self.assertEqual(counts(), [0, 6, 3])
        self.change(lambda s: s["waiting"][0].pop("busy"))
        self.places_now(6, holding=True)
        self.assertEqual(counts(), [0, 6, 3])

    def test_an_order_in_line_is_on_the_screen_once(self):
        """The thirty-fourth review."""
        import placelog
        rec = self.board.load(self.vault)
        row = lambda: next(a for a in placelog.view(self.config(), rec, NOW)["agents"] if a["agent"] == "builders")          # noqa: E731
        self.places_now(6)
        self.assertEqual([p["order"] for p in row()["picked"]], [self.wo])
        self.line("builders", self.wo, NOW)
        self.assertEqual((row()["picked"], [w["order"] for w in row()["waiting"]]), ([], [self.wo]))

    def test_a_retired_agent_s_claim_goes(self):
        """The twenty-third review: a free place was kept for it for good."""
        self.places_now(5)
        self.line("gone", None, NOW, tidy=True)
        self.line("smiths", self.wo, NOW)
        self.seats.turn(self.config(), NOW + MIN)
        self.assertEqual([c["stem"] for c in self.waits()], ["smiths"])

    def test_a_housekeeper_refused_a_place_is_told(self):
        import housekeep
        import theloop
        self.places_now(1)
        self.line("smiths", None, NOW - MIN)
        got = lambda: theloop.place_tells(self.config(), {}, {}, lambda s: True, lambda: False,              # noqa: E731
                                          lambda s, t: ("submitted", ""), (), NOW)
        with mock.patch.object(housekeep, "open_run", return_value={"repo": "gamma"}), \
                mock.patch("fleetwatch.own_turn_over", return_value=True):
            self.assertIn("told a place is free", got()[0][1])

    def test_nobody_is_told_in_a_hold_or_while_the_watcher_s_figure_is_old(self):
        self.line("smiths", None, NOW - 5 * MIN)
        self.places_now(3, holding=True)
        self.assertEqual(self.seats.in_front(self.config(), NOW), [])
        self.places_now(3)
        self.assertEqual(len(self.seats.in_front(self.config(), NOW)), 1)
        self.run_("smiths", None, "s1")
        self.assertEqual(self.seats.in_front(self.config(), NOW + 11 * MIN), [], "past its own place none is lent")

    def test_an_agent_is_told_of_its_own_place_while_the_watcher_s_step_fails(self):
        """The sixth review: the hook would have let it start, and it was told to wait for a line that never came."""
        self.line("smiths", self.wo, NOW - 5 * MIN, n=2)
        self.line("builders", self.wo, NOW - 9 * MIN)
        self.run_("builders", self.wo, "b1")
        self.places_now(12)
        st = self.places.read_state(self.config())
        self.places._write_state(self.config(), dict(st, faulted=NOW))
        self.assertTrue(self.count.watched(self.config(), NOW).get("faulted"))
        for at in (NOW, NOW + 11 * MIN):          # failing, and silent
            self.assertEqual([c["stem"] for c in self.seats.in_front(self.config(), at)], ["smiths"])
            cfg = self.config()
            cfg.places["most"] = 1                # and never past the most there are
            self.assertEqual(self.seats.in_front(cfg, at), [])

    def test_the_subagents_of_orders_in_work_rank_by_their_score(self):
        """The sixth review: an order picked or reported scored nothing, so the longest wait alone decided."""
        first = self.order("alpha", "smiths")
        for status in ("open", "picked", "reported"):
            rec = self.board.load(self.vault)
            rec.orders[first]["status"] = status
            self.assertEqual(self.seats.ranks(self.config(), rec)[self.short(first)], [0, 1, -5], status)
            rec.orders[first]["rulings"] = [{"verdict": "deny"}]
            self.assertEqual(self.seats.ranks(self.config(), rec)[self.short(first)][:2], [0, 0 if status != "reported" else 1], status)
        import score
        rec.orders[first]["status"] = "picked"
        self.assertNotIn(first, score.table(self.config(), rec), "the list scores what can be picked, as before")

    def test_a_room_in_line_for_a_place_has_not_stopped(self):
        """Its turn over with an order picked and no subagent: it was refused one, so nothing tells it to go on."""
        self.lane("builders", ctx=20000)
        self.places_now(1)
        self.run_("smiths", None, "a1")
        self.line("builders", self.wo, NOW - MIN)
        stopped = lambda: [l for l in self.typed_to("builders") if "ended" in l and self.wo in l]      # noqa: E731
        for n in range(0, 26, 5):
            self.turn(NOW + n * MIN)
        self.assertEqual(stopped(), [])
        self.change(lambda s: s.update(waiting=[]))
        for n in range(30, 46, 5):
            self.turn(NOW + n * MIN)
        self.assertEqual(len(stopped()), 1)

    def test_after_a_halt_a_room_in_line_is_not_told_to_go_on(self):
        """The sixteenth review: told to, it asked again and stood in line for two."""
        import theloop
        lanes = {"builders": {"state": "idle", "context_tokens": None, "last_call": NOW, "subs_running": 0}}
        for waits, told in ((True, 0), (False, 1)):
            sent = []
            self.change(lambda s: s.update(waiting=[]))
            self.line("builders", self.wo, NOW) if waits else None
            with mock.patch.object(theloop.halt, "last_resumed", lambda c: "2026-12-17T01:00:00+00:00"):
                theloop.resume_tells(self.config(), self.board.load(self.vault), {}, lanes, lambda s: True, lambda: False,
                                     lambda s, k: sent.append(s) or ("submitted", ""), set(), set(), NOW)
            self.assertEqual(sent.count("builders"), told)

    def test_a_room_in_line_for_one_order_is_told_of_the_other_it_left_unfiled(self):
        two = self.order("delta")
        self.places_now(12)
        self.picked(two)
        self.lane("builders", ctx=20000)
        self.places_now(1)
        self.run_("smiths", None, "a1")
        self.line("builders", two, NOW - MIN)
        for n in range(0, 26, 5):
            self.turn(NOW + n * MIN)
        said = [l for l in self.typed_to("builders") if "ended" in l]
        self.assertEqual(len(said), 1)
        self.assertIn(self.wo, said[0])
        self.assertNotIn(two, said[0])


class TheWatcher(Seats):
    def step(self, now=NOW):
        import test_v21_places as P
        P.write_meter(self.config(), 20, now)
        return self.shipped(self.config(), now)

    def test_a_count_that_cannot_be_read_is_on_health_and_goes_when_it_can(self):
        import floor
        self.run_("builders", self.wo, "a1")
        for path in (self.count.state_path(self.config()), self.count.log_path(self.config())):
            if os.path.exists(path):
                os.remove(path)
            os.makedirs(path)
        self.assertIn("cannot be counted", str(self.step()))
        said = [f["what"] for f in floor.findings(self.config()) if floor.finding_kind(f) == "uncounted"]
        self.assertEqual(len(said), 1)
        self.assertIn("each room has its own places and no more", said[0])
        for path in (self.count.state_path(self.config()), self.count.log_path(self.config())):
            os.rmdir(path)
        self.assertNotIn("cannot be counted", str(self.step(NOW + 2 * MIN)))

    def test_a_turn_frees_what_nobody_holds_any_more(self):
        self.run_("builders", self.wo, "a1", process=[999999, "1"])
        self.step()
        self.assertEqual(self.count.read(self.config())["running"], [])

    def test_the_hook_reads_how_the_orders_rank_and_whether_the_factory_holds(self):
        low = self.order("alpha", "smiths")
        self.step()
        st = self.count.watched(self.config(), NOW)
        self.assertIs(st["holding"], False)
        self.assertEqual(sorted(st["ranks"]), sorted(self.short(i) for i, o in self.board.load(self.vault).orders.items()
                                                    if o["status"] in ("open", "picked", "reported")))
        self.assertEqual(st["ranks"][self.short(low)], [0, 1, -5], "goal work, a single order")


class ThePick(Seats):
    def share(self, places):
        return self.places.share(self.config(), self.board.load(self.vault), places, NOW)

    def refusal(self, oid, places, stem="builders"):
        return self.places.refusal(self.config(), self.board.load(self.vault), stem, oid, places, NOW)

    def test_an_order_picked_takes_one_place_at_least_and_what_its_subagents_take(self):
        self.assertEqual(self.share(6)["loads"]["builders"], 1, "it starts one soon")
        self.run_("builders", self.wo, "a1")
        self.run_("builders", self.wo, "a2", parent="a1")
        self.assertEqual(self.share(6)["loads"]["builders"], 1, "a parent that waits lends its helper the place")
        self.run_("builders", self.wo, "a3")
        self.run_("builders", None, "a4")
        self.assertEqual(self.share(6)["loads"]["builders"], 3, "and one that names no order")

    def test_a_room_picks_on_its_own_place_whoever_has_it(self):
        for n in range(6):
            self.run_("builders", self.wo, "a%d" % n)
        theirs, mine = self.order("alpha", "smiths"), self.order("beta")
        self.assertIsNone(self.refusal(theirs, 6, "smiths"), "it has the very next one that frees")
        self.assertIn("no place free: 6 now", self.refusal(mine, 6))

    def test_what_a_room_or_the_inspection_needs_is_not_lent_past(self):
        mine = self.order("delta")
        self.assertIsNone(self.refusal(mine, 2))
        self.order("alpha", "smiths")
        self.assertIn("held or wanted by builders 1, smiths 1", self.refusal(mine, 2))
        self.assertIsNone(self.refusal(mine, 3))
        self.reported("beta")
        self.assertIn("inspector 1", self.refusal(mine, 3), "a report waits: the inspection's own place is kept")
        self.assertIsNone(self.refusal(mine, 4))

    def test_the_inspection_has_what_nobody_needs_and_its_own_always(self):
        for repo in ("alpha", "beta", "gamma"):
            self.reported(repo)
        has = lambda n: self.places.inspection_has(self.config(), self.board.load(self.vault), "inspector", n, NOW)     # noqa: E731
        self.assertEqual([has(n) for n in (0, 3, 4, 6)], [2, 2, 3, 5])

    def test_with_the_watcher_silent_a_room_has_its_own_and_none_is_lent(self):
        mine = self.order("delta")
        self.assertIn("no place is lent while the watcher does not turn", self.refusal(mine, None))
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.assertIsNone(self.refusal(mine, None))

    def test_a_place_kept_for_a_subagent_in_line_is_no_order_s_to_pick_on(self):
        """The second review: builders was given an order on the place kept for another's second subagent, and could start nobody."""
        two = self.order("alpha", "smiths")
        self.pick(two)
        self.run_("smiths", two, "b1")
        before = self.share(12)
        self.line("smiths", two, NOW)
        after = self.share(12)
        self.assertEqual((after["wants"]["smiths"], after["free"]), (before["wants"]["smiths"] + 1, before["free"] - 1))
        self.change(lambda s: s["waiting"][0].update(busy=NOW - 60 * MIN))
        self.assertEqual(self.share(12)["free"], before["free"], "it could not be told for an hour: the hook keeps it none either")
        self.change(lambda s: s["waiting"][0].pop("busy"))
        self.end("b1")
        self.assertEqual(self.share(12)["wants"]["smiths"], 1, "a picked order with nothing running has its one already")

    def test_a_room_keeps_a_place_only_for_what_it_could_pick(self):
        """The fifteenth review: two orders that clash, or a denied one in work, kept a place no pick could fill."""
        cfg = self.config()
        cfg.agents["smiths"]["places"] = 3
        a, b = self.order("alpha", "smiths"), self.order("alpha", "smiths")
        rec = self.board.load(self.vault)
        want = lambda: self.places._wants(cfg, rec, NOW, ())[2]["smiths"]              # noqa: E731
        at_once = cfg.spaces["alpha"].get("orders_at_once", 1) if self.places.begun(cfg, rec, rec.orders[a]).get("copy") else 1
        self.assertEqual(want(), min(2, at_once))
        c = self.order("beta", "smiths")
        rec = self.board.load(self.vault)
        self.assertEqual(want(), min(2, at_once) + 1)
        rec.orders[c].update(status="picked", rulings=[{"verdict": "deny"}])
        self.assertEqual(want(), 1, "it is worked before any new one")
        rec.orders[c]["status"] = "open"
        self.assertEqual(want(), 1, "and picked before any new one")

    def test_a_place_is_kept_for_a_room_that_finishes_its_orders_too(self):
        """The eleventh review: a room past its context's threshold is set aside, and the hook keeps its claim a place all the same."""
        two = self.order("alpha", "smiths")
        self.pick(two, "smiths")
        self.run_("smiths", two, "b1")
        self.line("smiths", two, NOW)
        rec = self.board.load(self.vault)
        wants = [self.places.share(self.config(), rec, 4, NOW, aside=a)["wants"]["smiths"] for a in ((), {"smiths"})]
        self.assertEqual(wants, [2, 2])

    def test_a_helper_costs_its_parent_nothing_whatever_order_it_names(self):
        """The seventh review: the hook counted one place, and the pick two."""
        self.run_("builders", self.wo, "a1")
        self.change(lambda s: s["running"].append(dict(s["running"][0], id="ih", agent="h1", parent="a1", order="wo12")))
        rec = self.board.load(self.vault)
        self.assertEqual(self.places.load(self.config(), rec, "builders"), 1)
        self.change(lambda s: (s["running"][0].update(order=None), s["running"][1].update(order=self.short(self.wo))))
        self.assertEqual(self.places.load(self.config(), self.board.load(self.vault), "builders"), 1, "a helper works on the order picked")

    def test_another_agent_s_subagent_that_names_an_order_keeps_no_place_for_it(self):
        self.line("builders", self.wo, NOW)
        before = self.share(12)["wants"]["builders"]
        self.run_("smiths", self.wo, "s1")
        self.assertEqual(self.share(12)["wants"]["builders"], before)

    def test_the_inspector_is_told_of_no_more_reports_than_it_has_places_for(self):
        """The seventh review: a step that failed left the last good turn's number, and a number written was given past the places."""
        base = sum(self.config().baseline(s) for s in self.places.inspectors(self.config()))
        self.places_now(12)
        st = self.places.read_state(self.config())
        self.places._write_state(self.config(), dict(st, rulings=3))
        cfg = self.config()
        self.assertEqual(self.places.rulings_limit(cfg, NOW), 3)
        for written, want in ((2, 2), (3, 3), (4, 3)):
            cfg.board["inspector_rulings"] = written
            self.assertEqual(self.places.rulings_limit(cfg, NOW), want, written)
        cfg.board["inspector_rulings"] = None
        self.places.close(cfg, NOW)
        self.assertEqual(self.places.rulings_limit(cfg, NOW), base)

    def test_a_ruling_and_its_helpers_are_one_report(self):
        """The eighth review: one order-inspector with three helpers was three reports, and two more were told that had no place."""
        self.places_now(4)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        rec = self.board.load(self.vault)
        def rules():
            reports, _, free = self.places.inspection_rules(self.config(), rec, NOW, 4)
            return reports + free
        before = rules()
        self.run_("inspector", self.wo, "i1")
        self.run_("smiths", None, "s1")
        for h in ("h1", "h2", "h3"):
            self.run_("inspector", self.wo, h, parent="i1")
        rec._seats = None
        self.assertEqual((self.places.load(self.config(), rec, "inspector"), rules()), (3, 1))
        self.assertGreater(before, 1)

    def test_reports_and_a_check_s_items_share_the_places_that_are_free(self):
        """The ninth review: each running order-inspector was offered again as a place for an item, and each item as one for a report."""
        import closing
        self.places_now(6)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        rec = self.board.load(self.vault)
        rec.orders["wo90-check"] = dict(rec.orders[self.wo], id="wo90-check", kind="phase", agent="inspector", status="picked")

        def both():
            rec._seats = None
            return self.places.inspection_rules(self.config(), rec, NOW), closing.at_once(self.config(), rec, NOW)
        with mock.patch.object(self.places, "to_rule_now", return_value=([], 0, [])):
            (_, _, free), items = both()
            self.assertGreater(free, 3)
            self.assertEqual(items, free)
            self.run_("inspector", self.wo, "i1")
            self.run_("inspector", "wo90", "p1")
            self.assertEqual(both(), ((1, 1, free - 2), free - 1))
        self.run_("inspector", "wo77", "m1")
        self.run_("inspector", None, "p2", type="phase-checker")
        with mock.patch.object(self.places, "to_rule_now", return_value=([], 0, [])):
            self.assertEqual(both(), ((1, 2, free - 4), free - 2), "a merge order's is no report, and a checker is one whatever it names")
        self.end("m1")
        self.end("p2")
        with mock.patch.object(self.places, "to_rule_now", return_value=([1, 2], 0, [])):
            self.assertEqual(both()[1], free - 2, "and a place for the report it is told of and has not begun")

    def test_the_inspection_s_places_are_kept_while_a_check_has_items_to_run(self):
        """The nineteenth review."""
        import closing
        rec = self.board.load(self.vault)
        for items, want in ((0, 0), (1, 1), (5, 2)):
            with mock.patch.object(closing, "open_items", lambda rec: items):
                self.assertEqual(self.places._wants(self.config(), rec, NOW, ())[2]["inspector"], want)
                st = {}
                self.places._ranked(self.config(), st, rec, 9, NOW + items)
                self.assertEqual(st["kept"], {"inspector": want})

    def test_the_places_are_worked_out_once_what_ended_is_freed(self):
        """The twenty-fifth review: a turn opened places for subagents that no longer ran."""
        import closing
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[places]\nmost = 24\n")
        seen, demand = [], closing.demand
        for n in range(3):
            self.run_("smiths", self.wo, "s%d" % n)
        with mock.patch.object(self.count, "sweep", lambda config, state, now: [self.count._end(state, r, "silent", now) for r in list(state["running"])]), \
                mock.patch.object(closing, "demand", lambda config, rec, *more: seen.append(len(self.seats.running(config))) or demand(config, rec, *more)):
            self.shipped(self.config(), NOW)
        self.assertEqual(seen, [0])

    def test_a_merge_in_the_inspector_s_hands_hides_no_report(self):
        """The twenty-fourth review: its own place was lent while the report waited."""
        rec = self.board.load(self.vault)
        rec.orders[self.wo].update(status="reported")
        self.run_("inspector", "wo77", "m1")
        wants = lambda: self.places._wants(self.config(), rec, NOW, ())[2]["inspector"]                                    # noqa: E731
        self.assertEqual(wants(), 2)
        self.run_("inspector", self.wo, "r1")
        rec._seats = None
        self.assertEqual(wants(), 2)
        self.end("m1")
        rec._seats = None
        self.assertEqual(wants(), 1, "the one report is being ruled")

    def test_no_place_is_kept_for_a_report_that_may_not_be_ruled_yet(self):
        """The twenty-eighth review."""
        same, other = self.order("store"), self.order("beta", "smiths")
        rec = self.board.load(self.vault)
        for i in rec.orders:
            rec.orders[i]["status"] = "done"
        rec.orders[self.wo].update(status="reported")
        self.run_("inspector", self.wo, "r1")

        def wants(oid, **board):
            rec._seats = None
            rec.orders[oid].update(status="reported")
            config = self.config()
            config.board.update(board)
            got = self.places._wants(config, rec, NOW, ())[2]["inspector"]
            rec.orders[oid].update(status="done")
            return got
        self.assertEqual((wants(same), wants(other), wants(other, inspector_rulings=1)), (1, 2, 1))

    def test_a_phase_check_holds_no_place_of_its_own(self):
        """The eighteenth review: its checkers named no order, and it counted for one more."""
        rec = self.board.load(self.vault)
        rec.orders["wo90-check"] = dict(rec.orders[self.wo], id="wo90-check", kind="phase", agent="inspector", status="picked")
        self.assertEqual(self.places.load(self.config(), rec, "inspector"), 0)
        for n in range(3):
            self.run_("inspector", None, "p%d" % n, type="phase-checker")
        rec._seats = None
        self.assertEqual(self.places.load(self.config(), rec, "inspector"), 3)

    def test_the_first_turn_the_count_cannot_be_read_the_inspection_has_its_own(self):
        self.places_now(9)
        rec = self.board.load(self.vault)
        for why, want in ((None, 5), ("broken", 2)):
            st = {"uncounted": why}
            self.places._ranked(self.config(), st, rec, 9, NOW)
            (self.assertGreaterEqual if why is None else self.assertEqual)(st["rulings"], want)

    def test_with_the_count_unreadable_no_order_is_given_past_a_room_s_own(self):
        """The third review: it was picked, and its subagent refused with nobody to tell it of a place."""
        two = self.order("alpha", "builders")
        self.places_now(12)
        self.pick(self.wo)
        self.assertIsNone(self.refusal(two, 12))
        st = self.places.read_state(self.config())
        self.places._write_state(self.config(), dict(st, uncounted="it is broken"))
        for places in (12, None):
            self.assertIn("cannot be counted", self.refusal(two, places))
        self.assertEqual(self.places.inspection_has(self.config(), self.board.load(self.vault), "inspector", 12, NOW), 2)

    def test_while_the_watcher_is_silent_or_fails_a_room_is_offered_its_own_only(self):
        self.order("alpha", "builders")
        self.order("beta", "builders")
        self.places_now(12)
        offered = lambda now: self.places.fill(self.config(), self.board.load(self.vault), now).get("builders") or []      # noqa: E731
        self.assertEqual(len(offered(NOW)), 2)
        self.assertEqual(offered(NOW + 11 * MIN), [], "it works one on the place it has")
        self.places.close(self.config(), NOW)
        self.assertEqual((offered(NOW), self.places.lends(self.config(), NOW)), ([], False))

    def test_must_finish_reports_ask_for_a_place_each(self):
        import closing
        rec = self.board.load(self.vault)
        each = mock.patch.object(self.places, "clash", lambda *_: None)
        each.start()
        self.addCleanup(each.stop)
        live = mock.patch.multiple(closing, is_live=lambda p: True, lent=lambda *_: 0, waits=lambda *_: False, tier=lambda rec, o: o.get("tier", 0), of=lambda rec: mock.Mock(
            on=["1"], phases={"1": {}}, left_over=lambda t: False))
        with live, mock.patch.object(self.places, "pickable", return_value=[]):
            before = closing.demand(self.config(), rec)
            due = lambda n, more=(): mock.patch.object(self.places, "to_rule", return_value=[                                  # noqa: E731
                {"id": "wo%d" % (90 + i), "tier": 0} for i in range(n)] + list(more))
            with due(4, [{"id": "wo80", "tier": 1}] * 3):
                self.assertEqual(closing.demand(self.config(), rec), before + 2, "four, on the inspection's two")
            for n in (90, 91):                    # the twenty-second review: two at work with three helpers each, and reports nothing is at yet
                self.run_("inspector", "wo%d" % n, "i%d" % n)
                for h in "xyz":
                    self.run_("inspector", "wo%d" % n, "%s%d" % (h, n), parent="i%d" % n)
            for n in (2, 5):
                with due(n):
                    self.assertEqual(closing.demand(self.config(), rec), before + 4 + n - 2)
            self.change(lambda s: s.update(running=[]))
        check = mock.Mock(on=["1"], phases={"1": {"check": {"state": "open"}}}, left_over=lambda t: False)
        with live, mock.patch.object(self.places, "pickable", return_value=[]), mock.patch.object(closing, "of", lambda rec: check), \
                mock.patch.object(closing, "next_items", return_value=["a"] * 6), mock.patch.object(self.places, "to_rule", return_value=[{"id": "wo%d" % (90 + i), "tier": 0} for i in range(4)]):
            self.assertEqual(closing.demand(self.config(), rec), before + 8, "a phase check's six items beside them")

    def test_a_step_that_fails_forgets_a_hold_that_lifted(self):
        self.places_now(9, holding=True)
        with mock.patch("fleetwatch.pace_holds", return_value=False):
            self.places.close(self.config(), NOW)
        self.assertIs(self.places.read_state(self.config())["holding"], False)

    def test_what_cannot_be_counted_is_not_measured(self):
        """The thirtieth review: the record said that every place was free."""
        import placelog
        self.places_now(8)
        seen, rec = [], self.board.load(self.vault)
        with mock.patch.object(self.places, "_append", lambda path, line: seen.append(line)):
            self.places.measure(self.config(), NOW, changed=True)
            with mock.patch.object(self.count, "read", side_effect=self.count.Unreadable("broken")):
                self.places.measure(self.config(), NOW + 1, changed=True)
                view = placelog.view(self.config(), rec, NOW + 1)
                said = self.places.status_line(self.config(), rec, NOW + 1)
        self.assertEqual([[k in l for k in ("places", "held", "in_line", "in_use", "max")] for l in seen], [[True] * 5, [False] * 4 + [True]])
        self.assertEqual([view["counts"][k] for k in ("open", "running", "own", "borrowed", "free", "lent", "in_line")], [8] + [None] * 6)
        self.assertIn("places: 8 of 24 at most, the running subagents cannot be counted (broken), ", said)
        self.assertEqual(view["uncounted"], "broken")

    def test_the_places_begin_at_the_baselines(self):
        """The first review of K3 and K4: turned on, or a room's own raised, the factory stood under them for half an hour."""
        self.places_now(0)
        self.shipped(self.config(), NOW)
        self.assertEqual(self.places.read_state(self.config())["places"], self.places.baselines(self.config()))

    def test_a_must_finish_subagent_refused_counts_as_work_a_place_could_do(self):
        import closing
        rec = self.board.load(self.vault)
        live = mock.patch.multiple(closing, is_live=lambda p: True, lent=lambda *_: 0, waits=lambda *_: False, of=lambda rec: mock.Mock(
            on=["1"], phases={"1": {}}, left_over=lambda t: False))
        need = lambda: closing.demand(self.config(), rec)                                                                  # noqa: E731
        with live, mock.patch.object(self.places, "pickable", return_value=[]):
            self.run_("builders", self.wo, "a1")
            before = need()
            self.line("builders", self.wo, NOW)
            self.assertEqual(need(), before + 1)
            self.line("masons", None, NOW)
            self.assertEqual(need(), before + 1, "one of no must-finish order opens none")
            for n in range(3):
                self.line("inspector", self.wo, NOW + n)
            self.assertEqual(need(), before + 2, "the inspection has two of its own")

    def test_the_screen_names_the_order_and_its_task_by_the_number_the_count_has(self):
        import placelog
        two = self.order("alpha", "builders")
        self.run_("builders", self.wo, "a1")
        self.line("builders", two, NOW)
        rec = self.board.load(self.vault)
        got = next(a for a in placelog.view(self.config(), rec, NOW)["agents"] if a["agent"] == "builders")
        self.assertEqual([(r["order"], r["task"]) for r in got["rows"] + got["waiting"]],
                         [(i, rec.orders[i]["task"]) for i in (self.wo, two)])
        self.assertEqual(got["picked"], [], "one that runs is no order with nothing running")

    def test_an_agent_s_own_number_of_places(self):
        self.write_config(V.Wd.CONFIG + V.EXTRA.replace('dir = "smiths"', 'dir = "smiths"\nplaces = 3') + "\n[places]\nmost = 24\n")
        self.assertEqual((self.config().baseline("smiths"), self.places.baselines(self.config())), (3, 8))


class TheSettings(Seats):
    def test_a_wrong_kind_is_refused(self):
        import factory_config
        for bad in ("most = -1", "room = 0", 'inspection = "two"', "claim_minutes = 0"):
            self.write_config(V.Wd.CONFIG + "\n[places]\n" + bad + "\n")
            with self.assertRaises(factory_config.ConfigError, msg=bad):
                factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
