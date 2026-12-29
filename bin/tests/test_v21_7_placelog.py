#!/usr/bin/env python3
"""v21.7: where every place is, now (the Places screen's document) and in any past hour (the record behind it).

    python3 -m unittest discover -s bin/tests -p 'test_v21_7_placelog.py'
"""
import datetime
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_5_fill as F  # noqa: E402
import test_v21_several as V  # noqa: E402

NOW, MIN, Wd = V.NOW, V.MIN, V.Wd
HOUR = 3600.0
UTC = datetime.timezone.utc


class Log(V.Several):
    """builders, masons, smiths and readers are the toy's trades. The watcher's turn here is a real places.step whose
    landing is the test's."""
    board_set = "extra_places_max = 8\ninspector_rulings = 4\n"      # v22.2 (K2): the owner's cap, no default now

    def setUp(self):
        self.real_step = None
        super().setUp()
        import importlib.util
        import placelog
        self.log = placelog
        spec = importlib.util.spec_from_file_location("places_as_shipped", self.places.__file__)
        shipped = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shipped)
        self.shipped = shipped
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set)
        self.confirm_all()
        for stem in ("masons", "smiths"):
            self.up.add(stem) if isinstance(self.up, set) else self.up.append(stem)
            self.lane(stem, ctx=20000)

    def confirm_all(self):
        """The toy board's own orders, done with: each test starts with every place free and nothing on a list."""
        for _ in range(12):
            left = {i: o for i, o in self.board.load(self.vault).orders.items() if o["status"] not in ("done", "withdrawn")}
            for oid, o in left.items():
                if o["status"] == "open":
                    self.board.pick(self.vault, oid, o["agent"], NOW - HOUR)
                elif o["status"] == "picked":
                    self.board.report_done(self.vault, oid, "abc1234", {r: "test_one" for r in o.get("covers") or []},
                                           o["agent"], NOW - HOUR)
                elif o["status"] == "reported":
                    self.board.rule(self.vault, oid, "confirm", None, "inspector", NOW - HOUR)
            self.board.settle(self.vault, NOW - HOUR)
            if not left:
                return
        self.fail("the toy board's orders are not done with: %s" % left)

    def pass_(self, now, extra=8, landing=0.0, holding=False):
        """places.step's own later half, the pool set to `extra`: the count, the record of places, the capacity line."""
        self.write_lanes(now)
        p, config = self.places, self.config()
        st = p.read_state(config)
        st.update(places=extra, target=extra, t=now, max=p.settings(config)[0],
                  landing={"landing": landing, "ceiling": 87.0, "used": 10.0, "line": 50.0, "holding": holding})
        rec = p._fillable(config, st, extra, now)
        p._write_state(config, st)
        got = self.log.follow(config, st, now)
        p.measure(config, now, rec, extra, log=got)
        return got

    def view(self, now):
        import board
        return self.log.view(self.config(), board.load(self.vault), now)

    def rows(self, now, stem="builders"):
        return next((t["rows"] for t in self.view(now)["trades"] if t["agent"] == stem), [])

    def take(self, oid, at, stem="builders"):
        self.board.pick(self.vault, oid, stem, at)

    def done(self, oid, at, stem="builders"):
        self.board.report_done(self.vault, oid, "abc1234", {}, stem, at)

    def events(self, oid=None):
        return [e for e in self.log.read_events(self.config()) if oid is None or e.get("order") == oid]

    def lines(self):
        return self.places.read_lines(self.places.capacity_path(self.config()))


class TheScreen(Log):
    def the_mock_up(self):
        """One working on its own place, one lent on an extra one, four ready in free repositories, one behind the first."""
        for name in ("epsilon", "zeta"):
            self.tasks[name] = self.new_task("a piece in " + name, component=name)
        self.pass_(NOW - 100 * MIN)
        first, lent = self.order("zeta"), self.order("beta")
        self.take(first, NOW - 90 * MIN)
        self.take(lent, NOW - 80 * MIN)
        self.done(first, NOW - 70 * MIN)
        self.board.rule(self.vault, first, "confirm", None, "inspector", NOW - 60 * MIN)
        work = self.order("alpha")
        self.take(work, NOW - 10 * MIN)
        self.done(lent, NOW - 12 * MIN)
        ready = [self.order(r) for r in ("gamma", "delta", "epsilon", "zeta")]
        behind = self.order("alpha")
        self.lane("inspector", state="working", ctx=20000)
        self.pass_(NOW - 6 * MIN)
        self.pass_(NOW)
        return work, lent, ready, behind

    def test_the_mock_up_s_five_counts_and_the_last_four_add_up_to_the_first(self):
        work, lent, ready, behind = self.the_mock_up()
        v = self.view(NOW)
        c, own = v["counts"], len(self.places.trades(self.config()))
        self.assertEqual((c["open"], c["own"], c["extra"]), (own + 8, own, 8))
        self.assertEqual((c["working"], c["lent"], c["could"]), (1, 1, 4))
        self.assertEqual(c["free"], own - 1 + 3)
        self.assertEqual((c["free_own"], c["free_extra"]), (own - 1, 3))
        self.assertEqual(c["open"], c["working"] + c["lent"] + c["could"] + c["free"])
        self.assertEqual(c["working_agents"], ["builders"])
        rows = self.rows(NOW)
        self.assertEqual([(r["order"], r["state"], r["place"]) for r in rows],
                         [(work, "working", "own"), (lent, "lent", "extra")] + [(i, "could", "extra") for i in ready]
                         + [(behind, "waits", None)])
        self.assertEqual((rows[-1]["word"], rows[-1]["detail"]), ("Repository in use", "behind %s" % work))
        self.assertEqual((len(v["pool"]), len(v["own"])), (8, own))
        self.assertEqual(v["why"], "The week is 87 points short of the ceiling, so the target is 8 extra places")

    def test_a_lent_place_carries_one_mark_on_its_row_and_in_its_slot(self):
        _, lent, _, _ = self.the_mock_up()
        v = self.view(NOW)
        slot = v["inspector"]["slots"][0]
        row = next(r for r in self.rows(NOW) if r["order"] == lent)
        self.assertEqual((slot["order"], slot["agent"], slot["repo"]), (lent, "builders", "beta"))
        self.assertIsNotNone(row["mark"])
        self.assertEqual(row["mark"], slot["mark"])
        self.assertEqual((row["at"], slot["reported"], slot["ruling"]), (NOW - 12 * MIN, NOW - 12 * MIN, NOW - 6 * MIN))

    def test_a_denial_back_in_work_says_when_the_verdict_came_and_counts_as_working(self):
        self.pass_(NOW - 20 * MIN)
        oid = self.order("alpha")
        self.take(oid, NOW - 15 * MIN)
        self.done(oid, NOW - 10 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW - 5 * MIN)
        for when in ("before the watcher's next turn", "after it"):
            row = self.rows(NOW)[0]
            self.assertEqual((row["state"], row["at"]), ("denied", NOW - 5 * MIN), when)
            self.assertEqual(self.view(NOW)["counts"]["working"], 1)
            self.pass_(NOW)

    def test_a_place_that_could_be_filled_is_plain_at_9_minutes_and_striped_at_10(self):
        self.pass_(NOW)
        self.order("alpha", "smiths")
        for n in range(0, 9, 2):
            self.pass_(NOW + n * MIN)
        self.assertEqual([r["stripe"] for r in self.rows(NOW + 9 * MIN, "smiths")], [False])
        self.assertFalse(self.view(NOW + 9 * MIN)["counts"]["could_stripe"])
        self.pass_(NOW + 10 * MIN)
        row = self.rows(NOW + 10 * MIN, "smiths")[0]
        self.assertTrue(row["stripe"])
        self.assertIn("score 5", row["score"])
        self.assertTrue(self.view(NOW + 10 * MIN)["counts"]["could_stripe"])

    def test_an_order_ready_for_long_is_plain_when_its_place_has_only_just_come_free(self):
        self.pass_(NOW, extra=0)
        a, b = self.order("alpha"), self.order("beta")
        self.take(a, NOW)
        self.pass_(NOW + 60 * MIN, extra=0)
        r = self.rows(NOW + 60 * MIN)[1]
        self.assertEqual((r["word"], r["detail"]),
                         ("No place free", "its trade's own place is held, and no extra place is open now"))
        self.pass_(NOW + 62 * MIN, extra=1)
        row = self.rows(NOW + 62 * MIN)[1]
        self.assertEqual((row["order"], row["state"], row["stripe"]), (b, "could", False))

    def test_five_reports_from_five_repositories_four_slots_and_one_queued(self):
        self.pass_(NOW - 30 * MIN)
        orders = [self.order(r) for r in ("alpha", "beta", "gamma", "delta", "store")]
        for n, oid in enumerate(orders):
            self.take(oid, NOW - 20 * MIN + n)
            self.board.report_done(self.vault, oid, "abc1234", {"t2-r1": "test_one"}, "builders", NOW - 10 * MIN + n)
        self.pass_(NOW)
        i = self.view(NOW)["inspector"]
        self.assertEqual((i["limit"], i["ruling"]), (4, 4))
        self.assertEqual([s["order"] for s in i["slots"]], orders[:4])
        self.assertEqual([s["order"] for s in i["queue"]], orders[4:])
        self.assertEqual(i["longest_since"], NOW - 10 * MIN)

    def test_trades_with_nothing_fold_and_a_trade_with_one_order_to_pick_does_not(self):
        self.order("alpha", "smiths")
        self.pass_(NOW)
        v = self.view(NOW)
        self.assertEqual([t["agent"] for t in v["trades"]], ["smiths"])
        rest = [t for t in self.places.trades(self.config()) if t != "smiths"]
        self.assertEqual(v["folded"], {"agents": rest, "free": len(rest)})

    def test_an_order_open_at_the_install_reads_not_measured_until_its_next_event(self):
        oid = self.order("alpha")
        self.take(oid, NOW - 60 * MIN)
        self.assertIsNone(self.rows(NOW - MIN)[0]["at"], "before the first turn")
        self.pass_(NOW)
        row = self.rows(NOW)[0]
        self.assertEqual((row["order"], row["place"], row["at"]), (oid, "own", None))
        self.done(oid, NOW + MIN)
        self.pass_(NOW + 2 * MIN)
        self.assertEqual(self.rows(NOW + 2 * MIN)[0]["at"], NOW + MIN)
        self.assertEqual([e["event"] for e in self.events()][:2], ["start", "reported"], "nothing replayed")

    def test_places_an_order_still_holds_stay_open_when_the_pool_comes_down(self):
        self.pass_(NOW)
        for repo in ("alpha", "beta", "gamma"):
            self.take(self.order(repo), NOW)
        self.pass_(NOW + MIN, extra=0)
        c = self.view(NOW + MIN)["counts"]
        self.assertEqual((c["extra"], c["working"], c["free_extra"]), (2, 3, 0))
        self.assertEqual(c["open"], c["working"] + c["lent"] + c["could"] + c["free"])

    def test_a_pace_hold_leaves_no_place_to_fill_and_says_so(self):
        import fleetwatch
        old = fleetwatch.pace_holds
        self.addCleanup(lambda: setattr(fleetwatch, "pace_holds", old))
        fleetwatch.pace_holds = lambda config, now=None: True
        oid = self.order("alpha", "smiths")
        self.pass_(NOW, extra=0, holding=True)
        self.assertEqual([(r["state"], r["word"]) for r in self.rows(NOW, "smiths")], [("waits", "Pace hold")])
        rec = self.board.load(self.vault)
        rec.orders[oid]["picked_at"] = NOW - 60 * MIN        # freed again: the hold lets it go on
        got = [r for t in self.log.view(self.config(), rec, NOW)["trades"] if t["agent"] == "smiths" for r in t["rows"]]
        self.assertEqual([(r["word"], r["detail"]) for r in got],
                         [("Waits", "its trade can pick it now: the pace hold lets it go on")])
        self.assertIn("holds to its pace", self.view(NOW)["why"])
        self.assertTrue(self.view(NOW)["holding"])


    def test_the_inspector_s_limit_is_the_one_the_watcher_goes_by(self):
        self.shipped.step(self.config(), NOW)
        self.assertEqual(self.places.read_state(self.config())["board"]["inspector_rulings"], 4)
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set.replace("rulings = 4", "rulings = 6"))
        self.shipped.step(self.config(), NOW + 2 * MIN)
        old = self.config()
        old.board = dict(old.board, inspector_rulings=4)      # the monitor's settings are its start's
        import board
        self.assertEqual(self.log.view(old, board.load(self.vault), NOW + 2 * MIN)["inspector"]["limit"], 6)

    def test_a_report_and_its_ruling_read_late_in_one_turn_are_both_shown(self):
        oid = self.order("alpha")
        self.take(oid, NOW - 10 * MIN)
        self.pass_(NOW - 5 * MIN)
        self.done(oid, NOW + 20)                  # the turn began at NOW, and read the board after this
        self.lane("inspector", state="working")
        self.pass_(NOW)
        slot = self.view(NOW + MIN)["inspector"]["slots"][0]
        self.assertEqual((slot["reported"], slot["ruling"]), (NOW + 20, NOW + 20))

    def test_a_second_denial_is_shown_at_its_own_time_before_the_watcher_turns(self):
        oid = self.order("alpha")
        self.take(oid, NOW - 50 * MIN)
        self.pass_(NOW - 45 * MIN)
        self.done(oid, NOW - 40 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW - 30 * MIN)
        self.pass_(NOW - 25 * MIN)
        self.done(oid, NOW - 20 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW - 5 * MIN,
                        denials_before_stuck=2)
        self.assertEqual([(r["state"], r["at"]) for r in self.rows(NOW)], [("denied", NOW - 5 * MIN)])

    def test_a_denied_order_picked_again_says_when_its_verdict_came(self):
        self.pass_(NOW - 60 * MIN)
        oid = self.order("alpha")
        self.take(oid, NOW - 50 * MIN)
        self.done(oid, NOW - 40 * MIN)
        self.pass_(NOW - 39 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW - 30 * MIN, reopen=True)
        self.pass_(NOW - 29 * MIN)
        self.take(oid, NOW - 10 * MIN)
        self.pass_(NOW)
        r = self.rows(NOW)[0]
        self.assertEqual((r["state"], r["at"]), ("denied", NOW - 30 * MIN))

    def test_a_halted_factory_and_a_shut_gate_are_named_and_the_watcher_is_not_blamed(self):
        import fleetwatch
        import halt
        self.pass_(NOW - 60 * MIN)
        self.assertIsNone(self.view(NOW - 60 * MIN)["stopped"])
        old = halt.read
        self.addCleanup(lambda: setattr(halt, "read", old))
        fleetwatch.places_stop(self.config(), NOW, "gate")
        fleetwatch.beat(self.config(), NOW - 60 * MIN, 5)
        self.assertEqual((self.view(NOW)["turning"], self.view(NOW)["stopped"]), (False, None), "died in the shut gate")
        fleetwatch.beat(self.config(), NOW, 5)
        self.assertEqual((self.view(NOW)["turning"], self.view(NOW)["stopped"]), (False, "gate"))
        halt.read = lambda c: {"since": None, "t": NOW}
        self.assertEqual(self.view(NOW)["stopped"], "halt")

    def test_nor_is_it_while_the_kit_starts_the_whole_factory_again(self):
        """v2.0.0 (part 6, K1)."""
        import fleetwatch
        self.pass_(NOW - 60 * MIN)
        fleetwatch.places_stop(self.config(), NOW, "restart")
        fleetwatch.beat(self.config(), NOW, 5)
        self.assertEqual((self.view(NOW)["turning"], self.view(NOW)["stopped"]), (False, "restart"))

    def test_no_place_could_be_filled_while_the_factory_is_halted(self):
        import halt
        self.order("alpha")
        for m in (0, 3):
            self.pass_(NOW + m * MIN)
        self.assertEqual(self.view(NOW + 4 * MIN)["counts"]["could"], 1)
        self.addCleanup(lambda old: setattr(halt, "read", old), halt.read)
        halt.read = lambda c: {"since": None, "t": NOW + 4 * MIN}
        c = self.view(NOW + 11 * MIN)["counts"]
        self.assertEqual((c["could"], c["could_stripe"]), (0, False))
        v = self.view(NOW + 5 * MIN)              # and the halt is the reason, not the watcher; no place is to come
        self.assertEqual([r["detail"] for t in v["trades"] for r in t["rows"]], ["the factory is halted"])
        self.assertIsNone(v["next"])

    def test_while_nothing_is_matched_a_row_says_why(self):
        import fleetwatch
        self.order("alpha")
        self.pass_(NOW)
        said = lambda m: [r["detail"] for t in self.view(NOW + m * MIN)["trades"] for r in t["rows"]]      # noqa: E731
        self.assertEqual(said(30), ["the watcher has not turned"])
        fleetwatch.places_stop(self.config(), NOW + MIN, "gate")
        fleetwatch.beat(self.config(), NOW + 2 * MIN, 60)
        self.assertEqual(said(2), ["the usage gate is shut"])
        self.places.close(self.config(), NOW + 4 * MIN)
        self.assertEqual(said(4), ["the watcher's record of the places has failed"])

    def test_a_halt_that_has_ended_is_no_fault_until_the_watcher_s_next_turn(self):
        import fleetwatch
        self.pass_(NOW)
        n = self.view(NOW)["counts"]["open"]
        fleetwatch.places_stop(self.config(), NOW + MIN, "halt")
        fleetwatch.beat(self.config(), NOW + 61 * MIN, 60)
        v = self.view(NOW + 61 * MIN)
        self.assertEqual((v["stopped"], v["counts"]["open"]), ("resumed", n))
        self.assertIsNone(self.view(NOW + 90 * MIN)["stopped"], "a watcher that beats no longer")
        self.pass_(NOW + 62 * MIN)
        self.assertIsNone(self.view(NOW + 62 * MIN)["stopped"])

    def test_a_report_that_holds_no_place_is_not_said_to_be_unbegun(self):
        made = self.order("alpha")
        self.pass_(NOW)
        rec = self.board.load(self.vault)
        rec.orders[made].update(status="reported", since=NOW - 40 * MIN, report={"at": NOW - 40 * MIN}, kind="merge")
        slot = self.log.view(self.config(), rec, NOW)["inspector"]["slots"][0]
        self.assertEqual((slot["order"], slot["untracked"], slot["reported"], slot["ruling"]),
                         (made, True, NOW - 40 * MIN, None))

    def test_a_long_halt_keeps_the_open_places_as_they_stood(self):
        import halt
        self.pass_(NOW)
        n = self.view(NOW)["counts"]["open"]
        self.addCleanup(lambda old: setattr(halt, "read", old), halt.read)
        halt.read = lambda c: {"since": None, "t": NOW + MIN}
        self.assertEqual([self.view(NOW + m * MIN)["counts"]["open"] for m in (2, 60)], [n, n])

    def test_a_halt_keeps_the_ceiling_the_watcher_went_by(self):
        import board
        import halt
        self.shipped.step(self.config(), NOW)
        self.addCleanup(lambda old: setattr(halt, "read", old), halt.read)
        halt.read = lambda c: {"since": None, "t": NOW}
        old = self.config()
        old.board = {k: v for k, v in old.board.items() if k != "extra_places_max"}   # the monitor's, at its start
        v = self.log.view(old, board.load(self.vault), NOW + 60 * MIN)
        self.assertEqual((v["ceiling"], v["inspector"]["limit"]), (8, 4))


class NoCeiling(Log):
    board_set = "score = true\n"

    def test_the_own_places_only(self):
        self.order("alpha", "smiths")
        self.order("beta", "smiths")
        self.pass_(NOW, extra=0)
        v = self.view(NOW)
        c, own = v["counts"], len(self.places.trades(self.config()))
        self.assertEqual((v["ceiling"], c["open"], c["extra"], c["could"], c["free"]), (0, own, 0, 1, own - 1))
        self.assertEqual((v["pool"], v["why"], v["next"], v["inspector"]["limit"]), ([], None, None, 1))


    def test_a_shut_gate_is_no_time_a_place_stood(self):
        import fleetwatch
        oid = self.order("alpha")
        self.pass_(NOW, extra=0)
        fleetwatch.places_stop(self.config(), NOW + MIN, "gate")
        self.pass_(NOW + 9 * MIN, extra=0)
        self.assertEqual(self.log.read_state(self.config())["could"], {oid: MIN})

    def test_a_second_order_with_the_own_place_held_waits_for_a_place(self):
        self.take(self.order("alpha"), NOW - 5 * MIN)
        second = self.order("beta")
        self.pass_(NOW, extra=0)
        r = next(r for r in self.rows(NOW) if r["order"] == second)
        self.assertEqual((r["state"], r["word"], r["detail"]),
                         ("waits", "No place free", "its trade's own place is held, and extra places are off"))


class TheRecord(Log):
    def followed(self):
        """One order told, picked, reported, ruled on and confirmed, a turn between each."""
        import theloop
        self.pass_(NOW - MIN)
        oid = self.order("alpha")
        state = theloop.read_state(self.config())
        theloop.tell_said(state, "builders", [oid], NOW)
        theloop.write_state(self.config(), state)
        self.pass_(NOW + 2 * MIN)
        self.take(oid, NOW + 5 * MIN)
        self.pass_(NOW + 6 * MIN)
        return oid

    def test_an_order_from_its_tell_to_its_confirmed_verdict_leaves_six_events_and_four_times(self):
        oid = self.followed()
        self.done(oid, NOW + 25 * MIN)
        self.lane("inspector", state="idle", ctx=20000)
        self.pass_(NOW + 26 * MIN)
        self.lane("inspector", state="working", ctx=20000)
        self.pass_(NOW + 28 * MIN)
        self.pass_(NOW + 30 * MIN)
        self.board.rule(self.vault, oid, "confirm", None, "inspector", NOW + 40 * MIN)
        self.pass_(NOW + 42 * MIN)
        self.pass_(NOW + 44 * MIN)
        got = self.events(oid)
        self.assertEqual([e["event"] for e in got], list(self.log.TELL_KINDS))
        for e in got:
            self.assertEqual((e["agent"], e["repo"]), ("builders", "alpha"))
            self.assertEqual(datetime.datetime.fromisoformat(e["at"]).timestamp(), int(e["t"]))
        self.assertEqual((got[1]["place"], got[4]["verdict"], got[5]["how"]), ("own", "confirmed", "done"))
        self.assertEqual(self.log.order_times(got), {"told_to_pick": 5 * MIN, "working": 20 * MIN, "slot_wait": 3 * MIN,
                                                     "ruled": 12 * MIN})
        self.assertEqual(self.log.tell_to_pick(self.events(), NOW), [5 * MIN])

    def test_a_denied_order_leaves_its_denial_and_its_second_report(self):
        oid = self.followed()
        self.done(oid, NOW + 25 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW + 30 * MIN)
        self.done(oid, NOW + 40 * MIN)
        self.pass_(NOW + 42 * MIN)                # all of it between two turns
        got = [(e["event"], e.get("verdict")) for e in self.events(oid)]
        self.assertEqual(got, [("told", None), ("picked", None), ("reported", None), ("verdict", "denied"),
                               ("reported", None)])
        self.assertEqual(self.log.order_times(self.events(oid))["working"], 30 * MIN, "both stretches at work")
        self.assertIsNone(self.log.order_times(self.events(oid))["ruled"], "its start was not seen: not measured")

    def test_a_line_about_an_order_in_work_is_no_tell(self):
        import theloop
        oid = self.followed()
        self.done(oid, NOW + 10 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW + 20 * MIN)
        state = theloop.read_state(self.config())             # the denial's own line, typed to the trade
        theloop.tell_said(state, "builders", [oid], NOW + 21 * MIN)
        theloop.write_state(self.config(), state)
        self.pass_(NOW + 22 * MIN)
        self.assertEqual([e["event"] for e in self.events(oid)].count("told"), 1)

    def moved(self, oid, to, at, what, fields):
        """A move the board's log names by no order's status: the floor's, `unpick`'s, `done accepted`'s."""
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            o = json.loads(json.dumps(rec.orders[oid]))
            o.setdefault("moves", []).append({"from": o["status"], "to": to, "at": at, "by": "kit", "how": what})
            o["status"], o["since"] = to, at
            self.board._save_many(self.vault, rec, [("orders", o)], "kit", at, what, fields)

    def test_a_report_and_a_confirmation_the_log_gives_no_status_of_are_in_the_record(self):
        oid = self.followed()
        self.moved(oid, "reported", NOW + 20 * MIN, "floor", {"orders": [oid]})
        self.lane("inspector", state="working", ctx=20000)
        self.pass_(NOW + 21 * MIN)
        self.assertEqual(self.view(NOW + 21 * MIN)["inspector"]["slots"][0]["reported"], NOW + 20 * MIN)
        self.moved(oid, "done", NOW + 30 * MIN, "done accepted", {"task": "p1-t1302-builders"})
        self.pass_(NOW + 31 * MIN)
        got = self.events(oid)
        self.assertEqual([e["event"] for e in got], list(self.log.TELL_KINDS))
        self.assertEqual((got[2]["t"], got[4]["t"], got[4]["verdict"]), (NOW + 20 * MIN, NOW + 30 * MIN, "confirmed"))

    def test_an_old_report_s_later_note_is_no_new_report(self):
        oid = self.order("alpha")
        self.take(oid, NOW - 60 * MIN)
        self.done(oid, NOW - 50 * MIN)
        self.pass_(NOW)
        self.moved(oid, "reported", NOW + MIN, "note", {"status": "reported"})
        self.pass_(NOW + 2 * MIN)
        self.assertEqual(self.events(oid), [])

    def test_a_ruling_told_and_given_between_two_turns_has_its_start(self):
        import theloop
        oid = self.followed()
        self.done(oid, NOW + 25 * MIN)
        self.lane("inspector", state="idle", ctx=20000)
        self.pass_(NOW + 26 * MIN)
        state = theloop.read_state(self.config())
        theloop.tell_said(state, "inspector", [oid], NOW + 26 * MIN)
        theloop.write_state(self.config(), state)
        self.board.rule(self.vault, oid, "confirm", None, "inspector", NOW + 27.5 * MIN)
        self.pass_(NOW + 28 * MIN)
        self.assertEqual([e["event"] for e in self.events(oid)], list(self.log.TELL_KINDS))
        got = self.log.order_times(self.events(oid))
        self.assertEqual((got["slot_wait"], got["ruled"]), (MIN, 1.5 * MIN))

    def test_an_order_held_on_a_question_gives_up_its_place(self):
        oid = self.followed()
        self.board.ask(self.vault, oid, "owner", "which one", "builders", NOW + 9 * MIN)
        self.pass_(NOW + 10 * MIN)
        self.assertEqual([(e["event"], e.get("how")) for e in self.events(oid)][-1], ("released", "held"))
        self.assertEqual(self.view(NOW + 10 * MIN)["counts"]["working"], 0)

    def test_the_second_pick_is_on_an_extra_place(self):
        self.followed()
        b = self.order("beta")
        self.take(b, NOW + 7 * MIN)
        self.pass_(NOW + 8 * MIN)
        self.assertEqual(self.events(b)[-1]["place"], "extra")

    def test_a_capacity_line_says_the_places_by_state_and_the_reading_they_came_from(self):
        self.followed()
        l = self.lines()[-1]
        own = len(self.places.trades(self.config()))
        self.assertEqual(l["places"], {"working": 1, "lent": 0, "could": 0, "free": own + 7, "own": own, "extra": 8})
        self.assertEqual((l["held"], l["max"], l["target"], l["ruling"], l["holding"]),
                         ({"builders": {"working": 1, "lent": 0}}, 8, 8, 0, False))
        self.assertEqual((l["week_used"], l["week_landing"]), (10.0, 0.0))

    def test_the_week_s_figure_moving_alone_writes_no_line(self):
        self.pass_(NOW, landing=10.0)
        n = len(self.lines())
        self.pass_(NOW + 2 * MIN, landing=11.0)
        self.assertEqual(len(self.lines()), n)

    def test_a_halt_or_a_shut_gate_ends_the_measure_there_and_the_turn_after_it_starts_it_again(self):
        import fleetwatch
        self.pass_(NOW)
        for m in (4, 5):
            fleetwatch.places_stop(self.config(), NOW + m * MIN, "halt")
        self.pass_(NOW + 8 * MIN)
        events = self.events()
        self.assertEqual([(e["event"], e.get("why")) for e in events], [("start", None), ("stopped", "halt")])
        got = self.log.spans(self.lines() + self.log.stops(events), NOW + 10 * MIN)
        self.assertEqual([((a - NOW) / MIN, (b - NOW) / MIN) for _, a, b in got], [(0, 4), (8, 10)])
        hist = self.log.history(self.config(), NOW + 10 * MIN, UTC)["24h"]
        self.assertAlmostEqual(sum(c["measured"] or 0 for c in hist["columns"][:-1]) * 60
                               + hist["columns"][-1]["measured"] * ((NOW + 10 * MIN) % HOUR or HOUR) / MIN, 6, places=0)

    def halted(self, *spans):
        """The owner's halts, each (from, to) in minutes; to None: under way."""
        import halt
        for name in ("spans", "read"):
            self.addCleanup(setattr, halt, name, getattr(halt, name))
        at = [(NOW + a * MIN, None if b is None else NOW + b * MIN) for a, b in spans]
        halt.spans = lambda config, now=None: at
        halt.read = lambda config: {"t": at[-1][0]} if at and at[-1][1] is None else None

    def test_a_halt_is_on_the_record_where_it_started_whenever_the_watcher_sees_it(self):
        import fleetwatch
        self.pass_(NOW)
        self.halted((1, 59))                                 # begun and ended between two turns of a seldom watcher
        self.pass_(NOW + 60 * MIN)
        self.halted((1, 59), (70, None))
        fleetwatch.places_stop(self.config(), NOW + 120 * MIN, "halt")
        self.halted((1, 59), (70, 125))
        self.pass_(NOW + 130 * MIN)
        self.assertEqual([(e["event"], (e["t"] - NOW) / MIN) for e in self.events()][1:], [("stopped", 1), ("stopped", 70)])
        self.assertEqual([(l["t"] - NOW) / MIN for l in self.lines()], [0, 60, 130])

    def test_a_stop_is_said_when_the_rest_of_the_record_cannot_be_written(self):
        import fleetwatch
        self.pass_(NOW)
        self.addCleanup(setattr, self.log, "follow", self.log.follow)
        self.log.follow = lambda *a: 1 / 0
        for m in (1, 2):
            fleetwatch.places_stop(self.config(), NOW + m * MIN, "gate")
            fleetwatch.beat(self.config(), NOW + m * MIN, 60)
        self.assertEqual([(e["event"], e["t"]) for e in self.events()][1:], [("stopped", NOW + MIN)])
        self.assertEqual(self.view(NOW + 2 * MIN)["stopped"], "gate")
        self.shipped.step(self.config(), NOW + 9 * MIN)      # the gate opened, and the record fails on
        fleetwatch.beat(self.config(), NOW + 9 * MIN, 60)
        v = self.view(NOW + 9 * MIN)
        self.assertEqual((v["stopped"], v["behind"]), (None, NOW))

    def test_the_halt_s_own_pass_says_it(self):
        import fleetwatch
        import halt
        self.pass_(NOW)
        old = halt.read, fleetwatch.halt_pass
        self.addCleanup(lambda: (setattr(halt, "read", old[0]), setattr(fleetwatch, "halt_pass", old[1])))
        halt.read, fleetwatch.halt_pass = lambda config: {"t": NOW + 3 * MIN}, lambda config, now: []
        list(fleetwatch.turn(self.config(), NOW + 3.5 * MIN))
        self.assertEqual([(e["event"], e["t"]) for e in self.events()][1:], [("stopped", NOW + 3 * MIN)])

    def test_the_gate_is_as_the_watcher_goes_by_it_not_as_the_monitor_s_own_threshold_has_it(self):
        import fleetwatch
        old = fleetwatch.gate_is_shut
        self.addCleanup(lambda: setattr(fleetwatch, "gate_is_shut", old))
        fleetwatch.gate_is_shut = lambda *a, **k: True       # by a threshold the owner has raised since
        self.pass_(NOW)
        self.assertIsNone(self.view(NOW)["stopped"])
        fleetwatch.gate_is_shut = lambda *a, **k: False
        fleetwatch.places_stop(self.config(), NOW + MIN, "halt")
        fleetwatch.places_stop(self.config(), NOW + 2 * MIN, "gate")
        fleetwatch.beat(self.config(), NOW + 2 * MIN, 5)
        self.assertEqual(self.view(NOW + 2 * MIN)["stopped"], "gate", "a halt that ended on a shut gate")
        self.assertEqual([e["event"] for e in self.events()], ["start", "stopped"])

    def test_every_line_of_the_record_says_its_time_for_a_person_in_the_factory_s_zone(self):
        import localtime
        self.followed()
        self.log.note_stop(self.config(), NOW + 9 * MIN, "halt")
        zone = self.config().timezone
        lines = self.lines() + self.events()
        self.assertEqual({e["event"] for e in self.events()} & {"start", "picked", "stopped"}, {"start", "picked", "stopped"})
        self.assertEqual([l["at"] for l in lines], [localtime.stamp(l["t"], zone) for l in lines])

    def test_the_last_turn_of_the_day_before_is_kept(self):
        self.pass_(NOW)
        self.assertIsNone(self.log.read_state(self.config()).get("day_before"))
        self.log.note_stop(self.config(), NOW, "halt")
        for h in (72, 73):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(self.log.read_state(self.config())["day_before"], NOW)

    def test_the_halt_s_own_pass_runs_whatever_the_record_does(self):
        import fleetwatch
        import halt
        import theloop
        old = halt.read, fleetwatch.halt_pass, theloop.read_state
        self.addCleanup(lambda: (setattr(halt, "read", old[0]), setattr(fleetwatch, "halt_pass", old[1]),
                                 setattr(theloop, "read_state", old[2])))
        halt.read, fleetwatch.halt_pass = lambda config: {"t": NOW}, lambda config, now: ["ran"]
        theloop.read_state = lambda config: 1 / 0
        self.assertEqual(dict(fleetwatch.turn(self.config(), NOW)), {"halt": ["ran"]})

    def test_a_line_says_the_gap_of_a_watcher_told_to_turn_seldom(self):
        self.pass_(NOW)
        self.assertNotIn("gap", self.lines()[-1])
        old = self.places.GAP
        self.addCleanup(lambda: setattr(self.places, "GAP", old))
        self.places.GAP = 3600
        self.pass_(NOW + 30 * MIN)
        self.assertEqual(self.lines()[-1]["gap"], 3600)

    def test_an_inspector_that_is_down_or_asking_has_begun_nothing(self):
        oid = self.order("alpha")
        self.take(oid, NOW)
        self.pass_(NOW + MIN)
        self.board.report_done(self.vault, oid, "abc1234", {}, "builders", NOW + 2 * MIN)
        for n, state in enumerate(("offline", "stale", "waiting", "idle")):
            self.lane("inspector", state=state)
            self.pass_(NOW + (3 + n) * MIN)
            self.assertNotIn("ruling started", [e["event"] for e in self.events(oid)], state)
        self.lane("inspector", state="working")
        self.pass_(NOW + 8 * MIN)
        self.assertEqual([e["event"] for e in self.events(oid)][-1], "ruling started")

    def test_a_second_report_is_not_begun_while_the_inspector_rules_the_first(self):
        a, b = self.order("alpha"), self.order("beta")
        self.pass_(NOW - MIN)
        for oid in (a, b):
            self.take(oid, NOW)
        self.board.report_done(self.vault, a, "abc1234", {}, "builders", NOW + 2 * MIN)
        self.board.report_done(self.vault, b, "abc1234", {}, "builders", NOW + 3 * MIN)
        self.lane("inspector", state="working")
        began = lambda: [(e["order"], e["t"]) for e in self.events() if e["event"] == "ruling started"]      # noqa: E731
        for m in (4, 6):
            self.pass_(NOW + m * MIN)
            self.assertEqual(began(), [(a, NOW + 4 * MIN)], "one busy session, and no tell of either: the longest waiting")
        self.board.rule(self.vault, a, "confirm", "", "inspector", NOW + 7 * MIN)
        self.pass_(NOW + 8 * MIN)
        self.assertEqual(began()[1:], [(b, NOW + 8 * MIN)])

    def test_a_report_is_not_begun_while_the_inspector_is_at_one_that_holds_no_place(self):
        check, oid = self.order("alpha"), self.order("beta")
        self.pass_(NOW - MIN)
        self.take(oid, NOW)
        self.pass_(NOW + MIN)
        self.done(oid, NOW + 2 * MIN)
        old = self.places.to_rule_now
        self.addCleanup(lambda: setattr(self.places, "to_rule_now", old))
        self.places.to_rule_now = lambda config, rec, stem=None, now=None: (
            [rec.orders[check]] + old(config, rec, stem, now)[0],) + old(config, rec, stem, now)[1:]       # a check order, told of
        self.lane("inspector", state="working")
        self.pass_(NOW + 4 * MIN)
        self.assertNotIn("ruling started", [e["event"] for e in self.events(oid)])

    def test_a_report_behind_one_lent_before_the_record_is_not_begun(self):
        a, b = self.order("alpha"), self.order("beta")
        for oid in (a, b):
            self.take(oid, NOW - 20 * MIN)
        self.done(a, NOW - 10 * MIN)
        self.lane("inspector", state="working")
        self.pass_(NOW)                           # the record's first turn: `a` is lent, its times not known
        self.done(b, NOW + MIN)
        self.pass_(NOW + 2 * MIN)
        self.assertNotIn("ruling started", [e["event"] for e in self.events()])

    def test_each_of_two_rulings_read_in_one_turn_has_its_own_start(self):
        import theloop
        oid = self.order("alpha")
        self.take(oid, NOW)
        self.pass_(NOW + MIN)
        state = theloop.read_state(self.config())
        for m in (3, 7):
            theloop.tell_said(state, "inspector", [oid], NOW + m * MIN)
        theloop.write_state(self.config(), state)
        self.done(oid, NOW + 2 * MIN)
        self.board.rule(self.vault, oid, "deny", "it proves nothing", "inspector", NOW + 5 * MIN)
        self.done(oid, NOW + 6 * MIN)
        self.pass_(NOW + 60 * MIN)
        self.assertEqual([e["t"] for e in self.events(oid) if e["event"] == "ruling started"], [NOW + 3 * MIN, NOW + 7 * MIN])

    def test_a_step_of_the_pool_leaves_its_line(self):
        import test_v21_places as P
        config = self.config()
        t = NOW - 2 * HOUR
        while t <= NOW:
            P.write_meter(config, 20.0, t)
            self.shipped.step(config, t)
            t += 10 * MIN
        steps = self.places.read_lines(self.places.record_path(config))
        self.assertTrue(steps)
        for k in ("used", "landing", "target", "places", "was"):
            self.assertIsNotNone(steps[0][k], k)
        self.assertIn("places", self.lines()[-1], "the watcher's own turn writes the new parts")
        self.assertEqual(self.events()[0]["event"], "start")

    def test_a_record_that_fails_is_said_by_the_turn_and_the_screen(self):
        self.order("alpha")
        self.shipped.step(self.config(), NOW)
        old = self.log.follow
        self.addCleanup(lambda: setattr(self.log, "follow", old))
        self.log.follow = lambda *a: 1 / 0
        for m in (2, 4, 6):
            out = self.shipped.step(self.config(), NOW + m * MIN)
        self.assertIn(("*", "the places' record failed: ZeroDivisionError"), out)
        self.assertIsInstance(self.shipped.RECORD_FAILED[0], ZeroDivisionError)
        v = self.view(NOW + 6 * MIN)
        self.assertEqual((v["behind"], v["counts"]["could"]), (NOW, 0))
        self.log.follow = old
        self.shipped.step(self.config(), NOW + 8 * MIN)
        self.assertEqual((self.shipped.RECORD_FAILED, self.view(NOW + 8 * MIN)["behind"]), ([None], None))

    def test_a_step_that_raises_leaves_no_place_to_fill_and_says_so(self):
        self.order("alpha")
        self.shipped.step(self.config(), NOW)
        self.assertEqual(self.view(NOW)["counts"]["could"], 1)
        for m in (2, 4):
            self.places.close(self.config(), NOW + m * MIN)      # the watcher's answer to a step that raised
        v = self.view(NOW + 4 * MIN)
        self.assertEqual((v["behind"], v["counts"]["could"], v["why"]),
                         (NOW, 0, "No extra place: the places cannot be worked out"))
        self.shipped.step(self.config(), NOW + 6 * MIN)
        self.assertEqual((self.view(NOW + 6 * MIN)["behind"], self.view(NOW + 6 * MIN)["counts"]["could"]), (None, 1))

    def test_a_turn_half_written_after_a_long_stop_is_no_failure(self):
        self.order("alpha")
        self.pass_(NOW)
        self.log.note_stop(self.config(), NOW + MIN, "gate")
        seen, old = [], self.log.follow
        self.addCleanup(lambda: setattr(self.log, "follow", old))

        def follow(config, st, now):              # the screen read after places.json is written and before the record is
            seen.append(self.view(now))
            return old(config, st, now)
        self.log.follow = follow
        self.shipped.step(self.config(), NOW + 60 * MIN)
        self.assertEqual([(v["behind"], v["stopped"], v["counts"]["could_stripe"]) for v in seen], [(None, None, False)])

    def test_events_that_cannot_be_written_are_a_failure_and_are_written_later(self):
        oid = self.order("alpha")
        self.shipped.step(self.config(), NOW)
        path, kept = self.log.events_path(self.config()), self.events()
        os.rename(path, path + ".aside")
        os.mkdir(path)                            # nothing can be appended to it, for root too
        self.take(oid, NOW + MIN)
        self.shipped.step(self.config(), NOW + 2 * MIN)
        self.assertIsInstance(self.shipped.RECORD_FAILED[0], OSError)
        self.assertEqual(self.view(NOW + 2 * MIN)["behind"], NOW)
        with self.assertRaises(OSError):
            self.log.note_stop(self.config(), NOW + 3 * MIN, "gate")
        os.rmdir(path)
        os.rename(path + ".aside", path)
        self.shipped.step(self.config(), NOW + 4 * MIN)
        self.assertEqual([(e["event"], e["t"]) for e in self.events()[len(kept):]],
                         [("picked", NOW + MIN), ("stopped", NOW + 3 * MIN)])
        self.assertEqual((self.shipped.RECORD_FAILED, self.view(NOW + 4 * MIN)["behind"]), ([None], None))

    def test_a_state_that_cannot_be_written_leaves_no_event_twice(self):
        oid = self.order("alpha")
        self.take(oid, NOW)
        self.pass_(NOW + MIN)
        self.board.report_done(self.vault, oid, "abc1234", {}, "builders", NOW + 2 * MIN)
        self.lane("inspector", state="working")
        old = self.log._write_state
        self.addCleanup(lambda: setattr(self.log, "_write_state", old))

        def full(config, data):
            raise OSError(28, "No space left on device")
        self.log._write_state = full
        for m in (3, 5, 7):
            with self.assertRaises(OSError):
                self.pass_(NOW + m * MIN)
        with self.assertRaises(OSError):
            self.log.note_stop(self.config(), NOW + 8 * MIN, "gate")
        self.log._write_state = old
        self.pass_(NOW + 9 * MIN)
        self.assertEqual([e["event"] for e in self.events()].count("stopped"), 0)
        self.assertEqual([(e["event"], e["t"]) for e in self.events(oid)][-2:],
                         [("reported", NOW + 2 * MIN), ("ruling started", NOW + 9 * MIN)])

    def test_a_disk_that_fills_in_mid_line_leaves_no_part_of_one(self):
        self.pass_(NOW)
        with open(self.log.events_path(self.config()), encoding="utf-8") as h:
            before = h.read()

        class Full:
            def __init__(self, h):
                self.h = h

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self.h.close()

            def write(self, text):
                self.h.write(text[:20])
                self.h.flush()
                raise OSError(28, "No space left on device")
        self.log.open = lambda *a, **k: Full(open(*a, **k))
        self.addCleanup(lambda: self.log.__dict__.pop("open", None))
        with self.assertRaises(OSError):
            self.log._append_events(self.config(), [{"t": NOW, "event": "picked", "order": "x"}], {})
        with open(self.log.events_path(self.config()), encoding="utf-8") as h:
            self.assertEqual(h.read(), before)

    def test_a_watcher_that_turns_seldom_keeps_its_stripe_between_two_turns(self):
        self.order("alpha")
        self.pass_(NOW)
        st = self.places.read_state(self.config())
        self.places._write_state(self.config(), dict(st, gap=3600))
        for m, striped in ((9, False), (10, True), (29, True)):
            self.assertEqual(self.view(NOW + m * MIN)["counts"]["could_stripe"], striped, m)

    def test_a_date_among_the_board_s_settings_costs_no_place(self):
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set + "reviewed = 2026-12-01\n")
        self.shipped.step(self.config(), NOW)
        st = self.places.read_state(self.config())
        self.assertEqual((st["t"], "reviewed" in st["board"], st["board"]["inspector_rulings"]), (NOW, False, 4))
        config = self.config()
        self.assertEqual(self.places.as_watched(config, st, NOW).board["may"], config.board["may"])

    def test_a_second_shut_gate_after_turns_with_no_record_is_said_again(self):
        import fleetwatch
        self.pass_(NOW)
        fleetwatch.places_stop(self.config(), NOW + MIN, "gate")
        old = self.log.follow
        self.addCleanup(setattr, self.log, "follow", old)
        self.log.follow = lambda *a: 1 / 0
        self.shipped.step(self.config(), NOW + 60 * MIN)     # the gate opened; the record fails
        for m in (62, 63, 80):
            fleetwatch.places_stop(self.config(), NOW + m * MIN, "gate")
        fleetwatch.beat(self.config(), NOW + 80 * MIN, 60)
        self.assertEqual(self.view(NOW + 80 * MIN)["stopped"], "gate")
        self.assertEqual([e["t"] for e in self.events() if e["event"] == "stopped"], [NOW + MIN, NOW + 62 * MIN])

    def test_a_second_halt_after_turns_with_no_record_is_said_again(self):
        import fleetwatch
        self.pass_(NOW)
        fleetwatch.places_stop(self.config(), NOW + 2 * MIN, "gate")
        old = self.log.follow
        self.addCleanup(setattr, self.log, "follow", old)
        self.log.follow = lambda *a: 1 / 0
        self.shipped.step(self.config(), NOW + 60 * MIN)
        self.log.follow = old
        self.halted((61, None))
        for m in (62, 63):
            fleetwatch.places_stop(self.config(), NOW + m * MIN, "halt")
        self.halted((61, 70))
        self.pass_(NOW + 71 * MIN)
        self.assertEqual([(e["why"], e["t"]) for e in self.events() if e["event"] == "stopped"],
                         [("gate", NOW + 2 * MIN), ("halt", NOW + 61 * MIN)])

    def retire(self, now):
        """The trade `smiths` leaves factory.toml, and the watcher takes it up."""
        text = Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set
        self.write_config(text.replace('[agents.smiths]\ntype = "trade"\ndir = "smiths"\n', ""))
        self.shipped.step(self.config(), now)

    def test_a_retired_trade_s_order_gives_its_place_back_when_it_was_retired(self):
        oid = self.order("alpha", "smiths")
        self.pass_(NOW)
        self.take(oid, NOW + MIN, "smiths")
        self.pass_(NOW + 2 * MIN)
        self.retire(NOW + 120 * MIN)
        e = self.events(oid)[-1]
        self.assertEqual((e["event"], e["how"], e["t"]), ("released", "trade retired", NOW + 120 * MIN))

    def test_a_trade_put_back_has_its_orders_own_times_and_no_event_of_today(self):
        oid = self.order("alpha", "smiths")
        self.pass_(NOW)
        self.take(oid, NOW + MIN, "smiths")
        self.pass_(NOW + 2 * MIN)
        self.retire(NOW + 4 * MIN)
        self.done(oid, NOW + 30 * MIN, "smiths")
        self.shipped.step(self.config(), NOW + 60 * MIN)
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set)
        self.lane("inspector", state="working")
        self.pass_(NOW + 90 * MIN)
        slot = self.view(NOW + 90 * MIN)["inspector"]["slots"][0]
        self.assertEqual((slot["order"], slot["reported"], slot["ruling"]), (oid, NOW + 30 * MIN, NOW + 90 * MIN))
        self.assertEqual([(e["event"], e["t"]) for e in self.events(oid)],
                         [("picked", NOW + MIN), ("released", NOW + 4 * MIN), ("ruling started", NOW + 90 * MIN)])

    def test_a_step_that_raised_ends_the_measure_there(self):
        self.pass_(NOW)
        for m in (4, 6):
            self.places.close(self.config(), NOW + m * MIN)
        self.pass_(NOW + 8 * MIN)
        got = self.log.spans(self.lines() + self.log.stops(self.events()), NOW + 10 * MIN)
        self.assertEqual([((a - NOW) / MIN, (b - NOW) / MIN) for _, a, b in got], [(0, 4), (8, 10)])
        self.assertEqual([e["why"] for e in self.events() if e["event"] == "stopped"], ["fault"])

    def test_the_trades_are_those_the_watcher_goes_by(self):
        import board
        old = self.config()                       # the monitor's settings are its start's
        self.shipped.step(self.config(), NOW)
        own = self.view(NOW)["counts"]["own"]
        self.retire(NOW + 2 * MIN)
        self.assertEqual(self.log.view(old, board.load(self.vault), NOW + 2 * MIN)["counts"]["own"], own - 1)
        now = self.config()
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set)
        self.shipped.step(self.config(), NOW + 4 * MIN)
        self.assertEqual(self.log.view(now, board.load(self.vault), NOW + 4 * MIN)["counts"]["own"], own)

    def test_the_board_s_settings_are_those_the_watcher_goes_by(self):
        import board
        self.order("alpha")
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set)
        old = self.config()                       # the monitor's settings are its start's
        self.write_config(Wd.CONFIG + V.EXTRA + "\n[board]\n" + self.board_set + "score = false\n")
        self.shipped.step(self.config(), NOW)
        rec = board.load(self.vault)
        new, was = self.log.view(self.config(), rec, NOW), self.log.view(old, rec, NOW)
        self.assertEqual(was["trades"], new["trades"])
        self.assertNotIn("score", json.dumps([r.get("score") for t in was["trades"] for r in t["rows"]]))

    def test_a_gate_shut_before_the_record_s_first_turn_is_named(self):
        import fleetwatch
        fleetwatch.places_stop(self.config(), NOW, "gate")
        fleetwatch.beat(self.config(), NOW + 60 * MIN, 60)
        self.assertEqual(self.view(NOW + 60 * MIN)["stopped"], "gate")
        self.assertEqual(self.events(), [])
        self.pass_(NOW + 61 * MIN)
        self.assertEqual([e["event"] for e in self.events()], ["start"])
        self.assertIsNone(self.view(NOW + 61 * MIN)["stopped"])

    def test_the_hold_is_the_one_the_watcher_goes_by(self):
        import fleetwatch
        self.order("alpha")
        self.shipped.step(self.config(), NOW)
        old = fleetwatch.pace_holds
        self.addCleanup(lambda: setattr(fleetwatch, "pace_holds", old))
        fleetwatch.pace_holds = lambda config, now=None: True       # by the settings the monitor started with
        self.assertNotIn("holds to its pace", self.view(NOW)["why"])

    def test_an_error_in_the_record_leaves_the_turn_and_the_line_whole(self):
        old = self.log.follow
        self.addCleanup(lambda: setattr(self.log, "follow", old))
        self.log.follow = lambda *a: 1 / 0
        self.shipped.step(self.config(), NOW)
        self.assertNotIn("places", self.lines()[-1])


class WithTheLoop(F.Fill):
    """The loop's own tells, its own turns, and the record's reading of them after each."""
    def setUp(self):
        super().setUp()
        import placelog
        self.log = placelog
        self.follow(NOW - MIN)
        self.give(8)
        self.oid = self.order("alpha")
        self.at_its_prompt()

    def follow(self, now):
        self.log.follow(self.config(), self.places.read_state(self.config()), now)

    def turn_(self, minutes, extra=8):
        """As the watcher's: the places' step, which reads the last turn's tells, then the loop."""
        now = NOW + minutes * MIN
        self.follow(now)
        self.places._write_state(self.config(), dict(self.places.read_state(self.config()), places=extra, t=now))
        self.turn(now)

    def tells(self, oid=None):
        return [round((e["t"] - NOW) / MIN) for e in self.log.read_events(self.config())
                if e["event"] == "told" and e["order"] == (oid or self.oid)]

    def picked_after(self, minutes):
        self.board.pick(self.vault, self.oid, "builders", NOW + minutes * MIN)
        self.follow(NOW + (minutes + 1) * MIN)
        return [t / MIN for t in self.log.tell_to_pick(self.log.read_events(self.config()), 0)]

    def test_with_extra_places_off_a_trade_that_is_down_could_fill_no_place(self):
        import board
        self.set_board("score = true\n")
        self.up.remove("smiths")
        off, on = self.order("beta", "smiths"), self.order("gamma", "masons")
        for m in (0, 2, 4):
            self.turn_(m, extra=0)
        self.follow(NOW + 6 * MIN)
        self.assertNotIn(off, self.log.read_state(self.config())["could"])
        self.assertEqual(self.log.read_state(self.config())["ready"], {"masons": [on]})
        v = self.log.view(self.config(), board.load(self.vault), NOW + 6 * MIN)
        row = next(r for t in v["trades"] if t["agent"] == "smiths" for r in t["rows"])
        self.assertEqual((row["state"], row["word"]), ("waits", "Trade not taking orders"))

    def test_an_order_added_to_an_offer_is_told_when_it_was_added(self):
        for m in (0, 2, 4):
            self.turn_(m)
        second = self.order("beta")
        for m in (6, 8):
            self.turn_(m)
        self.assertEqual((self.tells(), self.tells(second)), ([0], [6]))

    def test_an_offer_taken_back_by_a_short_halt_is_timed_from_the_tell_after_it(self):
        import halt
        old = halt.last_resumed
        self.addCleanup(lambda: setattr(halt, "last_resumed", old))
        for m in (0, 2, 180):
            self.turn_(m)
        halt.last_resumed = lambda config: NOW + 185 * MIN
        for m in (186, 188):
            self.turn_(m)
        self.assertEqual(self.tells()[-1], 186)
        self.assertEqual(self.picked_after(189), [3])

    def test_an_offer_taken_back_by_a_gate_shut_for_one_turn_is_timed_from_the_tell_after_it(self):
        import fleetwatch
        for m in (0, 2):
            self.turn_(m)
        fleetwatch.offers_back(self.config(), NOW + 4 * MIN)
        for m in (6, 8):
            self.turn_(m)
        self.assertEqual(self.tells(), [0, 6])
        self.assertEqual(self.picked_after(9), [3])

    def test_an_offer_gone_with_its_place_and_made_again_is_timed_from_the_second(self):
        for m in (0, 2):
            self.turn_(m)
        for m in (4, 6):
            self.turn_(m, extra=0)
        for m in (8, 10):
            self.turn_(m)
        self.assertEqual(self.tells(), [0, 8])
        self.assertEqual(self.picked_after(11), [3])

    def test_an_order_that_stays_offered_while_another_joins_it_is_told_once(self):
        import theloop
        self.turn_(0)
        second = self.order("beta")
        self.turn_(2)
        state = theloop.read_state(self.config())
        theloop.tell_said(state, "builders", [self.oid, second], NOW + 3 * MIN)      # an idle trade's line names both
        theloop.write_state(self.config(), state)
        self.follow(NOW + 4 * MIN)
        self.assertEqual((self.tells(), self.tells(second)), ([0], [2]))

    def said(self, told=(), ended=()):
        """The loop's own record, as its passes write it: tells and ends, each (minute, order)."""
        import theloop
        state = theloop.read_state(self.config())
        state.update(tells_said=[], tells_ended={})
        for m, oid in told:
            theloop.tell_said(state, "builders", [oid], NOW + m * MIN)
        for m, oid in ended:
            theloop.tells_end(state, [oid], NOW + m * MIN)
        theloop.write_state(self.config(), state)

    def happened(self):
        return [(e["event"], round((e["t"] - NOW) / MIN)) for e in self.log.read_events(self.config())
                if e.get("order") == self.oid]

    def test_a_tell_stands_until_its_order_is_picked_or_its_offer_ends(self):
        self.said(told=[(0, self.oid)])
        self.follow(NOW + MIN)
        self.said(told=[(0, self.oid), (30, self.oid)])      # beside another order, or after a hold it went on through
        self.follow(NOW + 31 * MIN)
        self.assertEqual(self.happened(), [("told", 0)])
        self.said(told=[(30, self.oid), (60, self.oid)], ended=[(60, self.oid)])     # a clear, and the line again
        self.follow(NOW + 61 * MIN)
        self.follow(NOW + 63 * MIN)
        self.assertEqual(self.happened(), [("told", 0), ("taken back", 60), ("told", 60)])
        self.assertEqual(self.picked_after(65), [5])

    def test_what_the_line_after_a_clear_names_is_told(self):
        self.turn_(-2)
        first = self.order("gamma", "smiths")
        self.picked(first, "smiths")
        r = self.run_board("stuck", first, "--where", "the build", "--why", "it cannot be done", where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        two = [self.order(repo, "smiths") for repo in ("beta", "delta")]
        self.lane("smiths", ctx=95000)
        for m in (0, 2, 4):
            self.turn_(m)
        self.assertEqual(self.typed_to("smiths")[0], "/clear")
        self.assertIn("2 orders", self.typed_to("smiths")[1])
        self.assertEqual([self.tells(i) for i in two], [[0], [0]])

    def test_a_record_that_failed_is_a_failing_part_of_the_status_file(self):
        self.addCleanup(self.places.RECORD_FAILED.__setitem__, 0, None)
        self.places.RECORD_FAILED[0] = ValueError("no")
        self.turn(NOW)
        self.assertEqual(self.fleetwatch.FAILING.get("places-record"), "ValueError")
        self.places.RECORD_FAILED[0] = None
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("places-record", self.fleetwatch.FAILING)

    def test_an_order_picked_and_freed_again_is_told_anew(self):
        self.said(told=[(0, self.oid)])
        self.follow(NOW + MIN)
        self.board.pick(self.vault, self.oid, "builders", NOW + 2 * MIN)
        self.follow(NOW + 3 * MIN)
        TheRecord.moved(self, self.oid, "open", NOW + 4 * MIN, "note", {"status": "open"})
        self.said(told=[(0, self.oid), (6, self.oid)])
        self.follow(NOW + 7 * MIN)
        self.assertEqual([e for e in self.happened() if e[0] == "told"], [("told", 0), ("told", 6)])

    def test_a_pick_after_its_offer_was_taken_back_and_not_made_again_has_no_time(self):
        for m in (0, 2):
            self.turn_(m)
        for m in (4, 6):
            self.turn_(m, extra=0)
        self.assertEqual([round((e["t"] - NOW) / MIN) for e in self.log.read_events(self.config())
                          if e["event"] == "taken back"], [4])
        self.assertEqual(self.picked_after(7), [])
        got = [e for e in self.log.read_events(self.config()) if e.get("order") == self.oid]
        self.assertIsNone(self.log.order_times(got)["told_to_pick"])

    def test_what_a_session_that_is_gone_was_told_is_taken_back(self):
        import theloop
        rec = self.board.load(self.vault)

        def gone(t, session, up=True):
            got = []
            for part in ("told_orders", "places_told"):      # told at its idle, and at its prompt beside its work
                state = {part: {"builders": dict(t, orders=[self.oid])}}
                for n in (0, 1):                             # once, not at each pass after it
                    theloop.tells_of_gone(state, rec, {"builders": {"session": session}}, lambda stem: up, NOW + n)
                got.append(state.get("tells_ended") or {})
            self.assertEqual(got[0], got[1])
            return got[0]
        at = {"session": "s1", "old": "s1"}
        self.assertEqual(gone(at, "s1"), {})
        self.assertEqual(gone(at, None), {}, "its lane cannot be read")
        self.assertEqual(gone(at, "s2"), {self.oid: NOW})
        self.assertEqual(gone(at, "s1", up=False), {self.oid: NOW})
        begun = {"session": None, "old": "s1"}
        self.assertEqual((gone(begun, "s1"), gone(begun, "s2")), ({}, {}), "started: the next session is the one told")

    def test_a_clear_takes_back_what_its_session_was_told(self):
        import theloop
        self.turn(NOW - 2 * MIN)
        first = self.order("alpha", "smiths")
        self.picked(first, "smiths")
        r = self.run_board("stuck", first, "--where", "the build", "--why", "it cannot be done", where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        second = self.order("beta", "smiths")
        state = theloop.read_state(self.config())
        state.update(places_told={}, told_orders={"smiths": {"session": None, "old": None, "orders": [second]}})
        theloop.write_state(self.config(), state)
        self.lane("smiths", ctx=95000)
        self.turn(NOW)
        self.assertEqual(self.typed_to("smiths")[0], "/clear")
        self.assertEqual((theloop.read_state(self.config()).get("tells_ended") or {}).get(second), NOW)

    def test_a_tell_typed_behind_a_clear_of_its_own_pass_is_the_next_session_s(self):
        import theloop
        self.sessions = True
        self.lane("smiths", ctx=20000, session="s0")
        self.turn(NOW - 2 * MIN)
        self.idle("smiths")
        oid = self.order("beta", "smiths")
        self.turn(NOW)
        self.assertEqual([l.split()[0] for l in self.typed_to("smiths")], ["/clear", oid])
        self.lane("smiths", ctx=20000, session="s1")
        self.turn(NOW + 2 * MIN)
        self.assertNotIn(oid, theloop.read_state(self.config()).get("tells_ended") or {}, "s1 is the one told")
        self.lane("smiths", ctx=20000, session="s2")
        self.turn(NOW + 4 * MIN)
        self.assertIn(oid, theloop.read_state(self.config()).get("tells_ended") or {})

    def test_the_clock_of_a_trade_that_picks_none_runs_on_behind_a_clear(self):
        import theloop
        a, b = self.order("beta"), self.order("gamma")
        rec, state = self.board.load(self.vault), {}
        theloop.told_places(state, rec, "smiths", [a], "s1", NOW - 60 * MIN)
        theloop.told_places(state, rec, "smiths", [a], None, NOW, "s1")          # cleared since: the next one's
        self.assertEqual(state["places_told"]["smiths"]["at"], NOW)
        state["places_told"]["smiths"]["waited"] = 5 * MIN
        theloop.told_places(state, rec, "smiths", [a, b], None, NOW + 5 * MIN, "s1")
        t = state["places_told"]["smiths"]
        self.assertEqual((t["at"], t["waited"], t["orders"]), (NOW, 5 * MIN, [a, b]))

    def test_an_order_withdrawn_before_its_pick_is_taken_back_then(self):
        for m in (0, 2):
            self.turn_(m)
        self.board.withdraw(self.vault, self.oid, self.order("alpha"), "planner", NOW + 3 * MIN)
        for m in (4, 6, 8):
            self.turn_(m)
        self.assertEqual([(e["event"], e["t"]) for e in self.log.read_events(self.config()) if e.get("order") == self.oid],
                         [("told", NOW), ("taken back", NOW + 3 * MIN)])

    def test_the_ends_kept_are_the_newest_whatever_the_file_s_order(self):
        import theloop
        n = theloop.TELLS_KEPT
        state = {"tells_ended": {"job-%d" % i: NOW + i for i in range(900, 900 + n - 1)}}
        theloop.tells_end(state, ["job-1"], NOW + 5000)
        state = json.loads(json.dumps(state, sort_keys=True))
        theloop.tells_end(state, ["job-2"], NOW + 5001)
        self.assertEqual((len(state["tells_ended"]), "job-1" in state["tells_ended"], "job-900" in state["tells_ended"]),
                         (n, True, False))

    def test_a_tell_after_a_clear_that_did_not_take_is_the_old_session_s(self):
        import theloop
        self.sessions = True
        self.lane("smiths", ctx=20000, session="s0", last_call=NOW - 10 * MIN)
        self.turn_(-2)
        self.idle("smiths")
        self.turn_(0)
        self.assertEqual(self.typed_to("smiths"), ["/clear"])
        oid = self.order("beta", "smiths")
        self.turn_(2)
        self.lane("smiths", ctx=20000, session="s0", last_call=NOW + 3 * MIN)      # it took nothing: s0 works on
        self.turn_(4)
        self.assertEqual(theloop.read_state(self.config())["places_told"]["smiths"]["session"], "s0")
        self.lane("smiths", ctx=20000, session="s1", last_call=NOW + 5 * MIN)
        self.turn_(6)
        self.assertIn(oid, theloop.read_state(self.config()).get("tells_ended") or {})
        self.assertEqual(len([l for l in self.typed_to("smiths") if oid in l]), 2, self.typed_to("smiths"))

    def test_a_pick_by_a_session_begun_since_has_no_time_from_the_tell_before_it(self):
        self.sessions = True
        self.lane("builders", ctx=20000, session="s0", session_t0=NOW - 60 * MIN)
        for m in (0, 2):
            self.turn_(m)
        self.assertEqual(self.tells(), [0])
        self.lane("builders", ctx=20000, session="s1", session_t0=NOW + 60 * MIN)      # restarted, and it picks at once
        self.write_lanes(NOW + 62 * MIN)
        self.assertEqual(self.picked_after(61), [])
        self.assertEqual([(e["event"], e["t"]) for e in self.log.read_events(self.config()) if e.get("order") == self.oid],
                         [("told", NOW), ("taken back", NOW + 60 * MIN), ("picked", NOW + 61 * MIN)])

    def test_a_call_made_before_the_clear_was_typed_is_no_sign_that_it_did_not_take(self):
        import theloop
        import time
        old = time.time
        self.addCleanup(lambda: setattr(time, "time", old))
        self.sessions = True
        self.lane("smiths", ctx=20000, session="s0", last_call=NOW - 10 * MIN)
        self.turn_(-2)
        self.idle("smiths")
        time.time = lambda: NOW + 12              # the pass began at NOW, and typed the clear after its other passes
        self.turn_(0)
        time.time = old
        self.assertEqual(self.typed_to("smiths"), ["/clear"])
        self.lane("smiths", ctx=20000, session="s0", last_call=NOW + 4)
        self.turn_(2)
        self.assertIn("smiths", theloop.read_state(self.config())["cleared_from"])

    def told_long_after_a_clear(self, extra, blank=()):
        """Cleared with nothing on its list, and told an hour later: its lane shows the old session until it works.
        blank: the minutes at which the monitor names no session."""
        import theloop
        self.sessions = True
        self.lane("smiths", ctx=20000, session="s0", session_t0=NOW - 60 * MIN, last_call=NOW - 10 * MIN)
        old = dict(self.lanes["smiths"])          # and makes no call after
        self.turn_(-2, extra)
        self.idle("smiths")
        if 0 in blank:
            self.lanes["smiths"] = dict(old, session=None, session_t0=None)
        self.turn_(0, extra)
        self.assertEqual(self.typed_to("smiths"), ["/clear"])
        if 30 in blank:
            self.lane("smiths", ctx=20000, session=None)
            self.turn_(30, extra)
        oid = self.order("beta", "smiths")
        ended = lambda: oid in (theloop.read_state(self.config()).get("tells_ended") or {})      # noqa: E731
        self.lanes["smiths"] = dict(old, session=None) if 60 in blank else old
        self.turn_(60, extra)
        self.lanes["smiths"] = old
        self.turn_(61, extra)
        self.assertEqual(len(self.typed_to("smiths")), 2, self.typed_to("smiths"))
        self.lane("smiths", ctx=20000, session="s1")
        self.turn_(62, extra)
        self.assertFalse(ended(), "s1 is the one told")
        self.lane("smiths", ctx=20000, session="s2")
        self.turn_(64, extra)
        self.assertTrue(ended())

    def test_a_tell_long_after_a_clear_is_the_next_session_s(self):
        self.told_long_after_a_clear(8)

    def test_a_lane_that_names_no_session_for_a_turn_ends_no_clear(self):
        self.told_long_after_a_clear(8, blank=(30,))

    def test_a_clear_typed_while_the_lane_names_no_session_is_of_the_one_begun_before_it(self):
        self.told_long_after_a_clear(8, blank=(0,))

    def test_a_clear_and_a_tell_while_the_lane_names_no_session_are_no_tell_to_the_old_one(self):
        self.told_long_after_a_clear(8, blank=(0, 30, 60))

    def test_a_tell_while_the_lane_names_no_session_is_the_next_session_s(self):
        self.told_long_after_a_clear(8, blank=(30, 60))

    def test_with_no_ceiling_a_tell_while_the_lane_names_no_session_is_the_next_session_s(self):
        self.set_board("score = true\n")
        self.told_long_after_a_clear(0, blank=(30, 60))

    def test_with_no_ceiling_a_tell_long_after_a_clear_is_the_next_session_s(self):
        self.set_board("score = true\n")
        self.told_long_after_a_clear(0)

    def late(self, stem, *said):
        """Its next lines, by the typist: "left" in the box with no Enter, or "waits": the first one goes in instead."""
        import typist
        said, lines, old = list(said), [], typist.send
        self.addCleanup(setattr, typist, "send", old)

        def send(config, s, text, *a, **k):
            if s != stem or not said:
                return old(config, s, text, *a, **k)
            lines.append(text)
            if said.pop(0) == "left":
                return typist.UNREAD, typist.OUT_OF_SIGHT
            typist.WENT_IN[config.session(s)] = typist.digest(lines[0])
            return typist.WAITS, "it went in now"
        typist.send = send
        return lines

    def test_a_tell_gone_in_late_behind_a_clear_is_the_next_session_s(self):
        import theloop
        self.sessions = True
        self.lane("smiths", ctx=20000, session="s0", last_call=NOW - 10 * MIN)     # and makes no call after
        self.turn_(-2)
        self.idle("smiths")
        self.turn_(0)
        self.assertEqual(self.typed_to("smiths"), ["/clear"])
        oid = self.order("beta", "smiths")
        lines = self.late("smiths", "left", "waits")
        self.turn_(60)
        self.assertEqual((len(lines), self.tells(oid)), (1, []))
        self.turn_(62)
        self.assertEqual(theloop.read_state(self.config())["places_told"]["smiths"]["orders"], [oid])
        self.lane("smiths", ctx=20000, session="s1")
        self.turn_(64)
        self.assertNotIn(oid, theloop.read_state(self.config()).get("tells_ended") or {}, "s1 is the one told")
        self.assertEqual(self.tells(oid), [62])

    def test_an_order_picked_before_the_line_that_names_it_goes_in_is_not_told_then(self):
        import theloop
        other = self.order("beta")
        self.picked(self.oid, "builders")
        rec, state = self.board.load(self.vault), {}
        theloop.told_places(state, rec, "builders", [self.oid, other], "s0", NOW)
        self.assertEqual(state["tells_said"], [[NOW, "builders", other]])

    def test_what_a_trade_was_told_ends_when_it_is_a_trade_no_longer(self):
        import theloop
        self.turn_(0)
        self.assertIn("builders", theloop.read_state(self.config())["places_told"])
        state = theloop.read_state(self.config())
        state["places_told"]["masonry"] = dict(state["places_told"].pop("builders"))
        state["told_orders"] = {}
        theloop.write_state(self.config(), state)
        self.turn(NOW + 2 * MIN)
        state = theloop.read_state(self.config())
        self.assertNotIn("masonry", state["places_told"])
        self.assertEqual((state.get("tells_ended") or {}).get(self.oid), NOW + 2 * MIN)

    def test_with_no_ceiling_a_halt_and_a_shut_gate_take_back_what_was_told_at_an_idle(self):
        import fleetwatch
        import halt
        import theloop
        old = halt.last_resumed
        self.addCleanup(lambda: setattr(halt, "last_resumed", old))

        def told():
            state = theloop.read_state(self.config())
            state.update(places_told={}, tells_ended={},
                         told_orders={"builders": {"session": None, "old": None, "orders": [self.oid]}})
            theloop.write_state(self.config(), state)
        self.turn(NOW)
        told()
        fleetwatch.offers_back(self.config(), NOW + MIN)
        self.assertEqual(theloop.read_state(self.config())["tells_ended"], {self.oid: NOW + MIN})
        told()
        halt.last_resumed = lambda config: NOW + 1.5 * MIN
        self.turn(NOW + 2 * MIN)
        self.assertEqual(theloop.read_state(self.config())["tells_ended"], {self.oid: NOW + 2 * MIN})

    def test_what_was_told_in_the_last_pass_before_a_stop_is_on_the_record(self):
        import fleetwatch
        self.turn_(0)                                        # told in this turn's loop, after its record was written
        self.board.pick(self.vault, self.oid, "builders", NOW + MIN)
        fleetwatch.offers_back(self.config(), NOW + 2 * MIN)
        self.assertEqual([(e["event"], round((e["t"] - NOW) / MIN)) for e in self.log.read_events(self.config())
                          if e["event"] != "start"], [("told", 0), ("picked", 1), ("stopped", 2)])

    def test_an_inspector_s_reports_are_no_offers_of_its_own(self):
        import theloop
        self.sessions = False
        self.board.pick(self.vault, self.oid, "builders", NOW)
        self.board.report_done(self.vault, self.oid, "abc1234", {}, "builders", NOW)
        self.lane("inspector", last_call=NOW - 60 * MIN)     # stopped, with a report on its list: told of it
        told = set()
        for m in (2, 30, 60):
            self.turn(NOW + m * MIN)
            told |= set(theloop.read_state(self.config()).get("told_orders") or {})
        self.assertTrue([l for l in self.typed_to("inspector") if self.oid in l], self.typed_to("inspector"))
        self.assertNotIn("inspector", told)

    def own_place_free(self, rec):
        for o in self.places.in_work(rec, "builders"):
            o["status"] = "done"

    def test_a_hold_keeps_what_it_lets_go_on_of_a_prompt_s_offer_with_its_session(self):
        import theloop
        rec = self.board.load(self.vault)
        rec.orders[self.oid]["picked_at"] = NOW - 60 * MIN
        self.own_place_free(rec)
        state = {"places_told": {"builders": {"session": "s1", "old": None, "orders": [self.oid]}}}
        theloop.offers_end(state, NOW, rec, held=True)
        self.assertEqual((state["places_told"], state.get("tells_ended")), ({}, {}))
        theloop.tells_of_gone(state, rec, {"builders": {"session": "s2"}}, lambda stem: True, NOW + MIN)
        self.assertEqual(state["tells_ended"], {self.oid: NOW + MIN})

    def test_an_order_a_hold_lets_go_on_is_told_once_across_it(self):
        import theloop
        rec = self.board.load(self.vault)
        rec.orders[self.oid]["picked_at"] = NOW - 60 * MIN
        self.own_place_free(rec)
        state = {}
        theloop.told_places(state, rec, "builders", [self.oid], "s1", NOW)
        for m in (5, 7):                                     # each pass of the hold
            theloop.offers_end(state, NOW + m * MIN, rec, held=True)
        theloop.told_places(state, rec, "builders", [self.oid], "s1", NOW + 180 * MIN)
        self.assertEqual(state.get("tells_ended") or {}, {})

    def test_what_leaves_an_inspector_s_list_takes_no_trade_s_offer_back(self):
        import theloop
        self.lane("inspector", last_call=NOW - 60 * MIN)
        for m in (0, 28, 30):                                # stopped long enough to be told of what is on its list
            self.turn(NOW + m * MIN)
        state = theloop.read_state(self.config())
        key = theloop.told_key(self.board.load(self.vault).orders[self.oid])
        state.update(tells_ended={}, told={"inspector": [key]})      # it denied the report; the order is offered again
        theloop.write_state(self.config(), state)
        self.turn(NOW + 32 * MIN)
        self.assertNotIn(self.oid, theloop.read_state(self.config()).get("tells_ended") or {})

    def test_a_hold_ends_an_offer_on_an_extra_place(self):
        import theloop
        other = self.order("beta")
        self.board.pick(self.vault, other, "builders", NOW)
        rec = self.board.load(self.vault)
        rec.orders[self.oid]["picked_at"] = NOW - 60 * MIN   # a hold lets it go on, but its trade's own place is held
        state = {}
        theloop.told_places(state, rec, "builders", [self.oid], "s1", NOW)
        theloop.offers_end(state, NOW + MIN, rec, held=True)
        self.assertEqual((state["tells_ended"], state.get("told_orders") or {}), ({self.oid: NOW + MIN}, {}))

    def test_extra_places_turned_off_end_an_offer_on_one(self):
        self.board.pick(self.vault, self.order("beta"), "builders", NOW - 2 * MIN)
        for m in (0, 2):
            self.turn_(m)
        self.assertEqual(self.tells(), [0])
        self.set_board("score = true\n")
        for m in (4, 6):
            self.turn_(m, extra=0)
        self.follow(NOW + 7 * MIN)
        self.assertEqual([(e["event"], e["t"]) for e in self.log.read_events(self.config())
                          if e.get("order") == self.oid][1:],
                         [("taken back", NOW + 4 * MIN)])

    def test_a_hold_leaves_what_it_lets_go_on_told(self):
        import theloop
        rec = self.board.load(self.vault)
        on, off = self.oid, self.order("beta")
        rec = self.board.load(self.vault)
        rec.orders[on]["picked_at"] = NOW - 60 * MIN         # denied or freed since: a hold lets it go on
        self.own_place_free(rec)
        made = lambda: {"told_orders": {"builders": {"session": None, "old": None, "orders": [on, off]}}}    # noqa: E731
        state = made()
        theloop.offers_end(state, NOW, rec, held=True)
        self.assertEqual((state["tells_ended"], state["told_orders"]["builders"]["orders"]), ({off: NOW}, [on]))
        state = made()
        theloop.offers_end(state, NOW, rec)
        self.assertEqual((sorted(state["tells_ended"]), state["told_orders"]), (sorted([on, off]), {}))

    def test_a_halt_ends_an_offer_where_it_starts(self):
        import fleetwatch
        import halt
        for m in (0, 2):
            self.turn_(m)
        old = halt.read, fleetwatch.halt_pass
        self.addCleanup(lambda: (setattr(halt, "read", old[0]), setattr(fleetwatch, "halt_pass", old[1])))
        halt.read, fleetwatch.halt_pass = lambda config: {"t": NOW + 5 * MIN}, lambda config, now: []
        list(fleetwatch.turn(self.config(), NOW + 6 * MIN))
        halt.read = old[0]
        self.assertEqual(self.picked_after(240), [], "picked before the watcher's first turn after the halt")
        self.assertEqual([round((e["t"] - NOW) / MIN) for e in self.log.read_events(self.config())
                          if e["event"] == "taken back"], [5])

    def test_the_same_reports_told_a_second_time_are_begun_a_second_time(self):
        import theloop
        loop = {}
        theloop.tell_said(loop, "inspector", ["job-1", "job-2"], NOW)
        log = {}
        self.assertEqual({o for _, o, _ in self.log._tells(loop, log)}, {"job-1", "job-2"})
        self.assertEqual(self.log._tells(loop, log), [])
        theloop.tell_said(loop, "inspector", ["job-1", "job-2"], NOW + MIN)
        self.assertEqual({o for _, o, _ in self.log._tells(loop, log)}, {"job-1", "job-2"})

    def test_a_report_made_after_the_turn_began_is_not_begun_before_it(self):
        self.board.pick(self.vault, self.oid, "builders", NOW)
        self.follow(NOW + MIN)
        self.board.report_done(self.vault, self.oid, "abc1234", {}, "builders", NOW + 2.5 * MIN)
        self.lane("inspector", state="working", last_call=NOW + 2 * MIN)
        self.write_lanes(NOW + 2 * MIN)
        self.follow(NOW + 2 * MIN)
        got = [(e["event"], (e["t"] - NOW) / MIN) for e in self.log.read_events(self.config()) if e.get("order") == self.oid]
        self.assertEqual(got[-2:], [("reported", 2.5), ("ruling started", 2.5)])

    def test_a_stopped_agent_s_session_is_kept_as_the_session_it_is(self):
        """`told_session` is the loop's own (the fourth review of #44): a session's id, which this record leaves alone."""
        import theloop
        state = theloop.read_state(self.config())
        state["told_session"] = {"builders": "s1"}
        theloop.write_state(self.config(), state)
        self.turn_(2)
        self.assertTrue(all(v is None or isinstance(v, str)
                            for v in theloop.read_state(self.config())["told_session"].values()))

    def test_with_no_ceiling_a_pick_in_a_session_begun_since_has_no_time_from_the_old_one_s_tell(self):
        import theloop
        state = theloop.read_state(self.config())
        theloop.tell_said(state, "builders", [self.oid], NOW)
        state.update(told_orders={"builders": {"session": "s0", "old": "s0", "orders": [self.oid]}})
        theloop.write_state(self.config(), state)
        self.follow(NOW + MIN)
        self.sessions = True
        self.lane("builders", state="working", ctx=20000, own="idle", subs=2, session="s1")
        self.turn_(120, extra=0)
        self.assertEqual(self.picked_after(122), [])

    def test_a_pick_s_own_turn_takes_nothing_back(self):
        self.turn_(0)
        self.board.pick(self.vault, self.oid, "builders", NOW + 1 * MIN)
        self.turn_(2)
        self.turn_(4)
        self.assertEqual([e["event"] for e in self.log.read_events(self.config()) if e.get("order") == self.oid],
                         ["told", "picked"])

    def test_a_report_made_while_the_turn_runs_has_its_ruling_s_start(self):
        import theloop
        self.turn_(0)
        self.board.pick(self.vault, self.oid, "builders", NOW + MIN)
        self.follow(NOW + 2 * MIN)
        self.board.report_done(self.vault, self.oid, "abc1234", {}, "builders", NOW + 2.1 * MIN)
        state = theloop.read_state(self.config())             # the same turn's loop tells of it, dated the turn's start
        theloop.tell_said(state, "inspector", [self.oid], NOW + 2 * MIN)
        theloop.write_state(self.config(), state)
        self.follow(NOW + 4 * MIN)
        got = [(e["event"], round((e["t"] - NOW) / MIN, 1)) for e in self.log.read_events(self.config())
               if e.get("order") == self.oid]
        self.assertEqual(got[-2:], [("reported", 2.1), ("ruling started", 2.1)])

    def test_an_offer_that_changes_makes_no_new_tell_of_what_stays_in_it(self):
        self.turn_(0)
        self.turn_(2)
        self.order("beta")
        self.turn_(4)
        self.turn_(6)
        self.assertEqual(self.tells(), [0])


def line(t, working=0, lent=0, could=0, free=0, **more):
    return dict({"t": t, "places": {"working": working, "lent": lent, "could": could, "free": free},
                 "held": {"weavers": {"working": working, "lent": lent}} if working or lent else {}, "ruling": lent}, **more)


class TheClock(unittest.TestCase):
    def test_the_offsets_name_each_change_of_the_clocks_to_the_minute(self):
        from zoneinfo import ZoneInfo
        import placelog
        at = lambda *a: datetime.datetime(*a, tzinfo=UTC).timestamp()                            # noqa: E731
        got = placelog.offsets(at(2026, 1, 1), at(2026, 12, 22, 5, 17), ZoneInfo("EST5EDT"))
        self.assertEqual(got, [[at(2026, 1, 1), -18000], [at(2026, 3, 8, 7), -14400], [at(2026, 11, 1, 6), -18000]])
        self.assertEqual(placelog.offsets(at(2026, 1, 1), at(2026, 2, 1), UTC), [[at(2026, 1, 1), 0]])


class AnyPastHour(unittest.TestCase):
    DAY = datetime.datetime(2026, 12, 22, tzinfo=UTC).timestamp()

    def setUp(self):
        import placelog
        self.log = placelog

    def made_up(self):
        """A day of lines every ten minutes: one working all day, one lent on odd hours, two that could from noon."""
        return [line(self.DAY + n * 600, 1, (n // 6) % 2, 2 if n >= 72 else 0, 5) for n in range(144)]

    def test_the_hourly_totals_equal_the_sums_of_the_lines(self):
        hours = self.log.hour_rows(self.made_up(), self.DAY, self.DAY + 86400, UTC, until=self.DAY + 86400)
        whole = [r for r in hours if r[1] == ""]
        self.assertEqual(len(whole), 24)
        by = {k: round(sum(r[self.log.HOUR_COLS.index(k)] for r in whole), 3) for k in self.log.STATES}
        self.assertEqual(by, {"working": 24.0, "lent": 12.0, "could": 24.0, "free": 120.0})
        for k in self.log.STATES:
            self.assertAlmostEqual(by[k], sum(l["places"][k] for l in self.made_up()) / 6.0, places=2)
        trade = [r for r in hours if r[1] == "weavers"]
        self.assertEqual(round(sum(r[3] for r in trade), 3), 24.0)
        self.assertEqual(round(sum(r[7] for r in hours if r[1] == "inspector"), 3), 12.0)
        day = self.log.hour_rows(self.made_up(), self.DAY, self.DAY + 86400, UTC, unit=86400, until=self.DAY + 86400)
        self.assertEqual(day[0][2], 24 + 12 + 24 + 120)

    def test_a_line_before_the_record_is_not_measured_and_never_zero(self):
        old = {"t": self.DAY + 60, "allowed": 3, "in_use": 1, "working": ["weavers"]}
        got = self.log.totals([old], self.log.buckets("hour", 24, self.DAY + 3000, UTC), self.DAY + 3000)
        self.assertEqual([c["measured"] for c in got], [0.0] * 24)
        self.assertEqual(self.log.hour_rows([old], self.DAY, self.DAY + 86400, UTC), [])

    def test_a_watcher_that_stopped_measures_nothing_past_two_waits(self):
        got = self.log.totals([line(self.DAY, 1, free=1)], [(self.DAY, self.DAY + 3600)], self.DAY + 3600)
        self.assertEqual(got[0]["measured"], self.log.LINE_HOLDS)

    def test_a_watcher_told_to_turn_seldom_measures_every_minute_of_the_hour(self):
        lines = [line(self.DAY + n * 1800, 1, free=1, gap=3600) for n in range(3)]
        got = self.log.totals(lines, [(self.DAY, self.DAY + 3600)], self.DAY + 3600)
        self.assertEqual(got[0]["measured"], 3600)

    def test_the_period_s_events_in_order(self):
        lines = [line(self.DAY, free=6, holding=False, max=3), line(self.DAY + 600, free=6, holding=True, max=3),
                 line(self.DAY + 1200, free=6, holding=False, max=3), line(self.DAY + 1800, free=6, holding=False, max=8)]
        steps = [{"t": self.DAY + 2000 + n * 120, "was": n, "places": n + 1} for n in range(8)]
        got = self.log.happened(lines, steps, [{"release": "v21.7", "at": "2026-12-22T01:00:00Z"}], self.DAY,
                                self.DAY + 86400)
        self.assertEqual([e["text"] for e in got], ["pace hold", "hold lifted", "ceiling raised to 8",
                                                    "extra places 0 to 8", "v21.7 installed"])

    def test_days_are_the_factory_s_own_across_a_clock_change(self):
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("EST5EDT")
        now = datetime.datetime(2026, 11, 3, 12, tzinfo=tz).timestamp()
        got = self.log.buckets("day", 14, now, tz)
        self.assertEqual({b - a for a, b in got}, {86400.0, 90000.0})
        self.assertTrue(all(a[1] == b[0] for a, b in zip(got, got[1:])))

    def test_a_long_record_is_read_from_its_end(self):
        import tempfile
        import places
        path = os.path.join(tempfile.mkdtemp(prefix="cf-v217-"), "r.jsonl")
        with open(path, "w") as h:
            for n in range(20000):
                h.write(json.dumps({"t": 1000.0 * n, "x": "y" * 40}) + "\n")
        got = places.read_lines(path, since=1000.0 * 19000)
        self.assertEqual([l["t"] for l in got], [1000.0 * n for n in range(19000, 20000)])
        with open(path, "rb") as h:
            places._from(h, 1000.0 * 19000)
            self.assertGreater(h.tell(), os.path.getsize(path) / 2)


if __name__ == "__main__":
    unittest.main()
