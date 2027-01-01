#!/usr/bin/env python3
"""v2.0.0 (part 4, K5): how many places there are, from what a place costs (bin/supply.py).

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_supply.py'

The replay's week is fixtures/v2.0.0/a-week.json: for each hour, what a running subagent cost and how many the factory had work for. The shape is a
real week's (nights, a day of nothing, dear mornings), the values are invented. `python3 bin/tests/test_v2_0_0_supply.py --replay` prints it.
"""
import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_places as S  # noqa: E402
import test_v21_places as P  # noqa: E402

NOW, MIN, HOUR = S.NOW, S.MIN, 3600.0
BASE, MOST, CEILING = 6, 24, 87.0


def todays_rule(st, land, now):
    """v21's: one for each 10 points the landing is short of the ceiling; up by one a turn once that has held 30 min, down at once."""
    want = BASE
    if land is not None and not land["holding"] and land["used"] < land["line"]:
        want = min(MOST, BASE + max(0, int((CEILING - land["landing"]) // 10)))
    have = st.setdefault("places", BASE)
    if want < have:
        st.update(places=want, short=None)
    elif want > have:
        if st.get("short") is None:
            st["short"] = now
        if now - st["short"] >= 30 * MIN:
            st["places"] = have + 1
    else:
        st["short"] = None
    return st["places"]


def replay(rule, week, start=0.0, hours=168):
    """The week again, a turn every two minutes, with `rule` ("today" or "cost") giving the places. What a place costs and what there was to do are the
    record's; what runs is the least of the two, and the meter shows whole points. -> the figures said beside each other."""
    import supply
    used, st, shown, ran, moves, jumps, held, lost, at = start, {}, [], [], 0, 0, 0.0, 0.0, []
    have, holding = BASE, False
    turn = 2 * MIN
    for n in range(int(hours * HOUR / turn)):
        t = n * turn
        h = week[int(t // HOUR) % len(week)]
        meter, line, left = float(int(used)), CEILING * min(1.0, t / HOUR / 168 + 1 / 14), 168 - t / HOUR
        holding = meter >= line or holding and meter > line - 2
        shown = [s for s in shown if s[0] >= t - 6 * HOUR] + [(t, meter)]
        land = None
        if t - shown[0][0] >= HOUR:
            burn = (meter - shown[0][1]) / ((t - shown[0][0]) / HOUR)
            land = {"used": meter, "line": line, "holding": holding, "landing": meter + burn * left}
        if rule == "today":
            now = todays_rule(st, land, t)
        else:
            if t - st.get("read", -HOUR) >= 10 * MIN:
                hours_, spent, k = 0.0, 0.0, len(ran)
                while k and hours_ < supply.RECENT:
                    k -= 1
                    hours_, spent = hours_ + ran[k][0], spent + ran[k][1]
                st.update(read=t, cost=spent / hours_ if hours_ else 0.08)
            due = t - st.get("moved", -HOUR) >= 10 * MIN
            now = supply.move(have, int(supply.wanted(meter, CEILING, left, st["cost"])), BASE, MOST, due)
            if now != have:
                st["moved"] = t
        moves, jumps = moves + (now != have), max(jumps, abs(now - have))
        have = now
        work = min(have, h["work"])
        running = 0 if holding else work
        spent = (h["other"] + running * h["cost"]) * turn / HOUR
        used += spent
        ran.append((running * turn / HOUR, spent))
        held += turn / HOUR if holding else 0
        lost += (h["work"] - running) * turn / HOUR
        at.append(have)
    return {"used": round(used, 1), "moves": moves, "jump": jumps, "held": round(held, 1), "undone": round(lost), "mean": round(sum(at) / len(at), 1)}


def a_week():
    with open(os.path.join(HERE, "fixtures", "v2.0.0", "a-week.json")) as h:
        return json.load(h)["hours"]


class TheReplay(unittest.TestCase):
    def test_a_recorded_week_today_s_rule_beside_this_one(self):
        old, new = replay("today", a_week()), replay("cost", a_week())
        said = "today %s; by cost %s" % (old, new)
        self.assertGreater(new["used"], old["used"], said)
        self.assertLessEqual(new["used"], CEILING, said)
        self.assertLess(new["undone"], old["undone"], said)
        self.assertEqual(new["jump"], 1, said)
        self.assertGreater(old["jump"], 1, said)

    def test_a_week_nearly_spent(self):
        got = replay("cost", a_week(), start=80.0)
        self.assertLess(got["mean"], 8, got)


class TheMove(unittest.TestCase):
    def test_by_one_when_more_than_one_away(self):
        import supply
        move = lambda have, want, due=True: supply.move(have, want, 6, 24, due)              # noqa: E731
        self.assertEqual([move(10, w) for w in (8, 9, 10, 11, 12, 40, 0)], [9, 10, 10, 10, 11, 11, 9])
        self.assertEqual((move(10, 20, False), move(24, 40), move(6, 0), move(3, 3), move(30, 30)), (10, 24, 6, 6, 24))
        self.assertEqual((move(7, 5), move(7, 6), move(23, 25), move(23, 24)), (6, 7, 24, 23), "to a bound, by an answer past it")

    def test_the_formula(self):
        import supply
        self.assertAlmostEqual(supply.wanted(47, 87, 80, 0.05), 10)
        self.assertEqual(supply.wanted(90, 87, 80, 0.05), 0)


class Measured(S.Seats):
    """The real figures: the monitor's database, the capacity record and the count's log."""
    DAYS = 8

    def setUp(self):
        super().setUp()
        self.write_config(S.V.Wd.CONFIG + S.V.EXTRA + "\n[places]\nmost = 24\n")
        self.db = self.config().monitor["history_db"]
        sys.path[:0] = [os.path.join(KIT, "monitor", "collector")]
        import history_store
        history_store.HistoryStore(self.db, str).db.close()
        import supply
        self.supply = supply

    def record(self, running=4, until=NOW, days=DAYS, tokens=1000, points=0.5, silent=0):
        """`days` of it to `until`: so many subagents running, tokens a minute from each, points the week moves in an hour."""
        import placelog
        t0, lines = until - days * 86400, []
        placelog._write_state(self.config(), {"t": until, "since": t0})
        t = t0
        while t < until:
            lines.append({"t": t, "gap": 600, "places": {"own": running, "borrowed": 0, "kept": 0, "free": 2}, "held": {"builders": {"own": running, "borrowed": 0}}})
            t += 600
        with open(self.places.capacity_path(self.config()), "w") as h:
            h.writelines(json.dumps(x) + "\n" for x in lines)
        con = sqlite3.connect(self.db)
        con.executemany("INSERT OR REPLACE INTO usage(minute, agent, w) VALUES (?, 'builders', ?)",
                        [(m, tokens * running) for m in range(int(t0 // 60), int((until - silent) // 60))])
        for n in range(int(days * 24)):
            at = t0 + n * HOUR
            con.execute("INSERT OR REPLACE INTO usage_samples VALUES (?, ?, 'x', ?)", (at, float(int(n * points) % 80), at // (160 * HOUR) * 160 * HOUR))
        con.commit()
        con.close()

    def working(self, n, since=NOW):
        """So many of the builders' subagents at work, and nothing else."""
        self.change(lambda s: s.update(running=[]))
        for i in range(n):
            self.run_("builders", self.wo, "w%d" % i, since=since)

    def turn_at(self, used, now=NOW, **st):
        P.write_meter(self.config(), used, now)
        self.places._write_state(self.config(), dict(self.places.read_state(self.config()), **st))
        got = self.shipped(self.config(), now)
        return self.places.read_state(self.config()), str(got)

    def test_the_cost_is_the_ledger_s_by_the_week_s_meter(self):
        self.record(running=4, points=0.5)
        got = self.supply.figures(self.config(), NOW)
        self.assertAlmostEqual(got["cost"], 0.5 / 4, delta=0.01)
        self.record(running=4, points=0.5, tokens=1000)
        con = sqlite3.connect(self.db)
        con.execute("UPDATE usage SET w = w * 2 WHERE minute >= ?", (int((NOW - 13 * HOUR) // 60),))
        con.commit()
        self.assertGreater(self.supply.figures(self.config(), NOW)["cost"], 0.2, "dearer today, and it is seen the same day")

    def test_the_places_by_it_one_at_a_time_every_ten_minutes(self):
        self.record(running=4, points=0.5)                         # 84 hours left: (87 - 20) / 84 / 0.125 = 6.4
        st, said = self.turn_at(20, places=9, moved=NOW - 5 * MIN)
        self.assertEqual((st["places"], st["target"], st["estimating"]), (9, 6, False), said)
        st, said = self.turn_at(20, NOW + 5 * MIN)
        self.assertEqual((st["places"], st["moved"]), (8, NOW + 5 * MIN), said)
        st, _ = self.turn_at(20, NOW + 7 * MIN)
        self.assertEqual(st["places"], 8)
        self.assertIn("a place costs 0.12", self.places.read_state(self.config())["why"])

    def test_a_first_week_estimates_and_says_so(self):
        import placelog
        self.record(days=2)
        self.working(6)
        st, said = self.turn_at(20, places=6)
        self.assertEqual((st["places"], st["estimating"]), (7, True), said)
        self.assertIn("an estimate, as it has 2 days of its own figures yet", st["why"])
        self.assertIn("behind its pace line", st["why"])
        self.assertIs(placelog.view(self.config(), self.board.load(self.vault), NOW)["estimating"], True)
        st, _ = self.turn_at(20, NOW + 5 * MIN)
        self.assertEqual(st["places"], 7, "one each ten minutes")
        st, said = self.turn_at(70, NOW + 11 * MIN)
        self.assertEqual(st["places"], 6, "not behind its line: %s" % said)
        st, said = self.turn_at(70, NOW + 30 * MIN)
        self.assertEqual(st["places"], 6, "the baselines at least")

    def test_a_new_factory_with_no_record_at_all(self):
        self.working(6)
        st, said = self.turn_at(20)
        self.assertEqual((st["places"], st["estimating"]), (7, True), said)

    def test_an_empty_list_for_a_day_builds_no_claim(self):
        """The first review: the estimate went up by one each ten minutes with nothing to do, and stood at the most when work came."""
        self.working(2)
        for n in range(8):
            st, said = self.turn_at(20, NOW + n * 11 * MIN)
        self.assertEqual(st["places"], 6, said)
        self.assertIn("there is no work for more places", st["why"])
        self.working(6, NOW + 98 * MIN)
        st, said = self.turn_at(20, NOW + 99 * MIN)
        self.assertEqual(st["places"], 7, "%s %s" % (said, st["why"]))

    def test_an_order_between_two_subagents_uses_its_place(self):
        self.working(0)
        rec = self.board.load(self.vault)
        self.assertEqual(self.supply.in_use(self.config(), rec), sum(1 for o in rec.orders.values() if o["status"] == "picked"))
        self.assertGreater(self.supply.in_use(self.config(), rec), 0)

    # ---- the first review

    def test_hours_an_older_kit_wrote_cost_nothing(self):
        """Its capacity lines name orders and no places: the tokens of those hours were charged to the few hours that were measured."""
        self.record(days=10)
        path = self.places.capacity_path(self.config())
        lines = self.places.read_lines(path)
        new = dict(lines[0], t=NOW - 7.5 * 86400)
        for x in lines:
            if x["t"] < NOW - 30 * HOUR and x["t"] >= NOW - 7 * 86400:
                x["places"] = {"orders": 4}
        for x in lines:
            x["gap"] = 600
        with open(path, "w") as h:
            h.writelines(json.dumps(x) + "\n" for x in sorted(lines + [new], key=lambda x: x["t"]))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.02)
        with open(path, "w") as h:                                 # upgraded two days ago: no week of its own yet
            h.writelines(json.dumps(x if x["t"] >= NOW - 2 * 86400 else dict(x, places={"orders": 4})) + "\n" for x in lines)
        self.assertIn("it has 1 day of its own", self.supply.figures(self.config(), NOW)["why"].replace("2 days", "1 day"))

    def sql(self, *said):
        con = sqlite3.connect(self.db)
        con.execute(*said)
        con.commit()
        con.close()

    def test_a_ledger_younger_than_the_meter_s_week(self):
        """The meter's points of the days the ledger has no rows for made a token dear."""
        self.record()
        self.sql("DELETE FROM usage WHERE minute < ?", (int((NOW - 3 * 86400) // 60),))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.02)

    def test_minutes_marked_as_wrong(self):
        self.record()
        self.sql("UPDATE usage SET marked = 1 WHERE minute BETWEEN ? AND ?", (int((NOW - 6 * 86400) // 60), int((NOW - 3 * 86400) // 60)))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.02)

    def test_two_sessions_figures_in_turn_move_nothing(self):
        """An old session's figure between two new ones counted as a rise each time."""
        rises = [(n * 600.0, 30.0 + n // 12 - 2 * (n % 2), 9e5) for n in range(60)]
        tokens = [(n * 60.0, 1.0) for n in range(600)]
        self.assertEqual(self.supply.worth(rises, tokens)[0], 34 - 30)

    def test_a_reset_in_the_middle_of_a_week_starts_it_again(self):
        samples = [(n * 600.0, x, 9e5) for n, x in enumerate((40.0, 44.0, 48.0, 0.0, 3.0, 7.0))]
        self.assertEqual(self.supply.worth(samples, [(0.0, 1.0)])[0], 8 + 7)
        later = [(t, x, 9e5 if t < 1500 else 15e5) for t, x, _ in samples]
        self.assertEqual(self.supply.worth(later, [(0.0, 1.0)])[0], 8 + 7)

    def test_a_ledger_that_nothing_writes_is_estimated_over(self):
        """With the monitor off the places stood still for good."""
        self.record(silent=25 * HOUR)
        self.working(11)
        st, said = self.turn_at(20, places=11, moved=NOW - HOUR)
        self.assertEqual((st["places"], st["estimating"]), (12, True), said)
        self.assertIn("nothing new for a day", st["why"])
        self.sql("DELETE FROM usage")
        got = self.supply.figures(self.config(), NOW)
        self.assertEqual((got["stay"], "cost" in got), (False, False))

    def test_a_watcher_s_step_that_raised_says_the_baselines(self):
        self.record()
        self.turn_at(20, places=9)
        self.places.close(self.config(), NOW + MIN)
        st = self.places.read_state(self.config())
        self.assertEqual((st["places"], st["estimating"], st["cost"]), (6, False, None))
        self.assertIn("cannot be worked out", st["why"])

    def test_the_ledger_silent_for_an_hour(self):
        self.record(silent=61 * MIN)
        st, said = self.turn_at(20, places=11, moved=NOW - HOUR)
        self.assertEqual((st["places"], st["target"], st["estimating"]), (11, 11, False), said)
        self.assertIn("the token ledger has said nothing for 6", st["why"])

    def test_a_reset_is_seen_on_its_turn(self):
        self.record(running=4, points=0.5)
        self.assertEqual(self.turn_at(80, places=6)[0]["target"], 6)
        st, said = self.turn_at(0, NOW + 10 * MIN)
        self.assertEqual((st["target"], st["places"]), (8, 7), said)

    def test_no_weekly_reading_is_the_baselines(self):
        self.record()
        os.path.exists(self.config().at_root(self.config().gate["meter_file"])) and os.remove(self.config().at_root(self.config().gate["meter_file"]))
        self.places._write_state(self.config(), dict(self.places.read_state(self.config()), places=9))
        self.shipped(self.config(), NOW)
        st = self.places.read_state(self.config())
        self.assertEqual((st["places"], st["target"]), (8, 6), st["why"])
        for n in range(1, 4):
            self.shipped(self.config(), NOW + n * 11 * MIN)
        self.assertEqual(self.places.read_state(self.config())["places"], 6, "the second review: it stood at 7 for good")

    # ---- the second review

    def test_the_collector_down_while_subagents_ran(self):
        """Their hours cost nothing, and the meter's rise meanwhile was the other tokens'."""
        for first, last in ((50, 40), (20, 6), (90, 42)):
            self.record()
            self.sql("DELETE FROM usage WHERE minute BETWEEN ? AND ?", (int((NOW - first * HOUR) // 60), int((NOW - last * HOUR) // 60)))
            self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.01, msg=str((first, last)))
        self.record()
        self.sql("UPDATE usage SET marked = 1 WHERE minute BETWEEN ? AND ?", (int((NOW - 11 * HOUR) // 60), int((NOW - 2 * HOUR) // 60)))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.01)

    def test_a_reset_of_a_week_that_began_at_nothing(self):
        week = (0, *[20] * 6, *[40] * 6)
        for figures, points in ((week + (0, 10, 20), 60), (week + (1, 10, 20), 59), ((3, 4, 3, 4), 1), (week + (0, 40, 0, 1, 2, 10), 50)):
            self.assertEqual(self.points(figures, 2 * HOUR), points, figures)

    def points(self, figures, gap=600.0):
        return self.supply.worth([(n * gap, float(x), 9e5) for n, x in enumerate(figures)], [(0.0, 1.0)])[0]

    # ---- the third review

    def test_an_old_low_figure_is_no_reset(self):
        for figures, points in (((50, 53, 3, 56, 58), 8), ((2, 60, 2, 60, 61), 1), ((50, 53, 3, 3, 56, 57, 58, 58, 59), 9), ((40, 44, 0), 4)):
            self.assertEqual(self.points(figures, 60.0), points, figures)

    # ---- the fourth review

    def test_an_old_figure_after_a_quiet_night(self):
        """Each night's hole started the readings anew, with an old session's figure first."""
        day = [(n * 600.0, 40.0 + n, 9e5) for n in range(7)]
        night = 3600.0 + 8 * HOUR
        samples = day + [(night, 30.0, 9e5), (night + 60, 30.0, 9e5), (night + 900, 46.0, 9e5), (night + 3600, 48.0, 9e5)]
        tokens = [(n * 60.0, 1.0) for n in range(60)] + [(night + n * 60.0, 1.0) for n in range(60)]
        self.assertEqual(self.supply.worth(samples, tokens, self.supply.unread(tokens, [], night + 3600)), (8.0, 60.0 + 45.0))

    def test_a_watcher_s_pass_that_failed_once_keeps_the_number(self):
        self.record()
        self.turn_at(20, places=18, moved=NOW)
        self.places.close(self.config(), NOW + 2 * MIN)
        self.assertEqual(self.places.read_state(self.config())["places"], 6, "until a step works again")
        self.places.close(self.config(), NOW + 4 * MIN)
        st, said = self.turn_at(20, NOW + 6 * MIN)
        self.assertEqual(st["places"], 18, said)

    def test_hours_of_calls_whose_tokens_did_not_arrive(self):
        self.record()
        self.sql("UPDATE usage SET w = 0 WHERE minute BETWEEN ? AND ?", (int((NOW - 11 * HOUR) // 60), int((NOW - 2 * HOUR) // 60)))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 4, delta=0.01)
        self.sql("UPDATE usage SET w = 0 WHERE minute >= ?", (int((NOW - 2 * HOUR) // 60),))
        self.assertIn("said nothing", self.supply.figures(self.config(), NOW)["why"])

    def test_a_locked_database_keeps_the_number_for_a_day(self):
        self.record()
        self.working(12)
        with mock.patch.object(self.supply, "_open", side_effect=sqlite3.OperationalError("database is locked")):
            st, said = self.turn_at(20, places=12, moved=NOW - HOUR)
            self.assertEqual((st["places"], st["estimating"]), (12, False), said)
            self.working(12, NOW + 25 * HOUR)
            st, said = self.turn_at(20, NOW + 25 * HOUR)
            self.assertEqual((st["places"], st["estimating"]), (13, True), said)
        with mock.patch.object(self.supply, "_meter", return_value=None):
            self.assertIs(self.supply.figures(self.config(), NOW)["stay"], True)

    # ---- the fifth review

    def test_a_short_halt_makes_no_place_cheap(self):
        """An hour's tokens were cut by the share of it that was measured, and the halted part of it had none."""
        self.record(running=20)
        path, out = self.places.capacity_path(self.config()), (NOW - 85 * MIN, NOW - 35 * MIN)
        self.sql("DELETE FROM usage WHERE minute >= ? AND minute < ?", tuple(int(t // 60) for t in out))
        lines = [x for x in self.places.read_lines(path) if not out[0] <= x["t"] < out[1]]
        with open(path, "w") as h:
            h.writelines(json.dumps(x) + "\n" for x in sorted(lines + [dict(lines[0], t=out[1])], key=lambda x: x["t"]))
        import placelog
        with mock.patch.object(placelog, "read_events", return_value=[{"t": out[0], "event": "stopped", "why": "halt"}]):
            self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 20, delta=0.0008)

    def test_a_subagent_whose_order_is_known_at_its_start(self):
        log = []
        for n in range(3):
            e = {"id": "i%d" % n, "stem": "builders", "order": None, "agent": None, "parent": None}
            log += [{"t": NOW - 10 * HOUR, "event": "taken", "id": e["id"], "stem": "builders", "order": None, "entry": e},
                    {"t": NOW - 10 * HOUR, "event": "started", "id": e["id"], "stem": "builders", "order": "wo1", "parent": None, "agent": "a%d" % n},
                    {"t": NOW - 6 * HOUR, "event": "ended", "id": e["id"], "stem": "builders", "order": "wo1", "agent": "a%d" % n}]
        os.makedirs(os.path.dirname(self.count.log_path(self.config())), exist_ok=True)
        with open(self.count.log_path(self.config()), "w") as h:
            h.writelines(json.dumps(e) + "\n" for e in log)
        self.assertEqual(self.supply.an_order_takes(self.config(), NOW), 3.0)

    def test_a_place_kept_for_the_inspection_is_in_use(self):
        """A room refused at its pick, as two places were kept for the reports, was said to have no work for more."""
        self.working(0)
        rec = self.board.load(self.vault)
        before = self.supply.in_use(self.config(), rec)
        rec = self.board.load(self.vault)
        with mock.patch("closing.unbegun", return_value=2):
            self.assertEqual(self.supply.in_use(self.config(), rec), before + 2)

    # ---- the sixth review

    def test_a_reset_first_read_when_some_was_used_again(self):
        week = [*range(40, 50), *range(5, 20)]
        self.assertEqual(self.points(week, HOUR), 9 + 14)
        self.assertEqual(self.points([40, 46, *[30] * 8, 46, 47, 48, 48, 48], HOUR), 8, "one old session alone for a night: no reset")

    def test_a_collector_down_for_less_than_an_hour(self):
        """Twenty places ran for 55 minutes beside no token: a third off the cost."""
        self.record(running=20)
        self.sql("DELETE FROM usage WHERE minute >= ? AND minute < ?", (int((NOW - 75 * MIN) // 60), int((NOW - 20 * MIN) // 60)))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 20, delta=0.0008)
        self.assertEqual(self.supply.unread([(0.0, 1), (3000.0, 1)], [], 3060.0, [({"places": {"own": 1}}, 0.0, 3060.0)]), [], "one place may be that long in a call")

    # ---- the seventh review

    def test_a_quiet_stretch_makes_no_place_dear(self):
        """Forty hours of the sessions alone were put on the place-hours before them."""
        self.record()
        one = mock.patch.object(self.supply, "worth", return_value=(50.0, 1e6))      # what a token is worth is not the matter here
        one.start()
        self.addCleanup(one.stop)
        steady, quiet = self.supply.figures(self.config(), NOW)["cost"], NOW - 40 * HOUR
        path = self.places.capacity_path(self.config())
        lines = [x if x["t"] < quiet else dict(x, places=dict(x["places"], own=0)) for x in self.places.read_lines(path)]
        with open(path, "w") as h:
            h.writelines(json.dumps(x) + "\n" for x in lines)
        self.sql("UPDATE usage SET w = w / 4 WHERE minute >= ?", (int(quiet // 60),))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], steady, delta=0.01)

    def test_the_old_rule_s_settings_are_named(self):
        self.write_config(S.V.Wd.CONFIG + S.V.EXTRA + "\n[places]\nmost = 24\n\n[board]\nplace_step = 50\nshortfall_minutes = 60\n")
        said = "\n".join(self.config().retired_lines)
        self.assertIn("board.place_step: gone", said)
        self.assertIn("board.shortfall_minutes: gone", said)

    # ---- the eighth review

    def test_a_meter_nothing_writes_for_a_day(self):
        self.record()
        self.turn_at(20, places=20, moved=NOW)
        for n, want in ((2, 20), (25, 19), (26, 18)):
            self.shipped(self.config(), NOW + n * HOUR)
            st = self.places.read_state(self.config())
            self.assertEqual(st["places"], want, st["why"])
        self.assertIn("nothing for a day", st["why"])

    def test_a_figure_that_stood_while_subagents_worked(self):
        """A session writes the figure of its last response each minute while it waits: five points at once after 50 minutes are five."""
        self.assertEqual(self.points([20.0 + 5 * (n // 50) for n in range(360)], 60.0), 35)

    def test_tokens_of_a_turn_under_way(self):
        """The ledger by activity has them only when the turn ends."""
        import history_store
        store = history_store.HistoryStore(self.db, str)
        store.usage[(int(NOW // 60) - 5, "builders")] = 700
        store.held["builders"] = [(NOW - 300, [700, 0, 0, 0, 0, 0, 0], None)]
        store.flush()
        store.db.close()
        self.assertEqual(self.supply._ledger(self.config(), NOW - HOUR)[0], [(int(NOW // 60) * 60.0 - 300, 700)])

    # ---- the ninth review

    def test_what_was_used_in_a_silence_comes_all_at_once_after_it(self):
        self.record(running=10)
        back = int((NOW - 2 * HOUR) // 60)
        self.sql("DELETE FROM usage WHERE minute >= ? AND minute < ?", (back - 180, back))
        self.sql("UPDATE usage SET w = w * 181 WHERE minute = ?", (back,))
        self.assertAlmostEqual(self.supply.figures(self.config(), NOW)["cost"], 0.5 / 10, delta=0.002)

    # ---- the tenth review

    def test_the_meter_s_steps_after_a_reset_and_in_two(self):
        self.assertEqual(self.points([38, 39, 40, *range(0, 61), 65, 65]), 2 + 65)
        self.assertEqual(self.points([38, 39, 40, *range(0, 31), 37, 37]), 2 + 37)
        self.assertEqual(self.points([19] + [20] * 50 + [21] + [26] * 6, 60.0), 7, "two sessions, a minute apart")

    def test_down_from_the_number_in_force(self):
        """The cap of goal work held eight, twenty-four stood behind it, and the first to go went after sixteen moves."""
        self.record()
        with mock.patch.object(self.places, "_demand", side_effect=lambda config, rec, takes=1.0: (rec, 8)):
            st, said = self.turn_at(20, places=8, paced=24, moved=NOW - HOUR)
            self.assertEqual((st["places"], st["paced"]), (7, 7), said)
            st, said = self.turn_at(20, NOW + 2 * MIN)
            self.assertEqual(st["places"], 7, said)

    def test_one_down_behind_the_cap_leaves_the_number_in_force(self):
        """The eleventh review: twenty wanted, eight in force, and the move from 24 to 23 took one of the eight."""
        self.record()
        with mock.patch.object(self.places, "_demand", side_effect=lambda config, rec, takes=1.0: (rec, 8)), mock.patch.object(
                self.supply, "wanted", return_value=20.0):
            st, said = self.turn_at(20, places=8, paced=24, moved=NOW - HOUR)
            self.assertEqual((st["places"], st["paced"]), (8, 20), said)
        for answer, behind in ((9.0, 9), (7.0, 8)):               # the twelfth review: 23 would have opened when the cap lifts
            with mock.patch.object(self.places, "_demand", side_effect=lambda config, rec, takes=1.0: (rec, 8)), mock.patch.object(
                    self.supply, "wanted", return_value=answer):
                st, said = self.turn_at(20, places=8, paced=24, moved=NOW - HOUR)
                self.assertEqual((st["places"], st["paced"]), (8, behind), said)
        with mock.patch.object(self.places, "_demand", side_effect=lambda config, rec, takes=1.0: (rec, 8)), mock.patch.object(
                self.supply, "figures", return_value={"why": "new", "stay": False}):
            st, said = self.turn_at(70, NOW + HOUR, places=8, paced=24, cost=None)
            self.assertEqual((st["places"], st["paced"]), (7, 7), said)

    def test_an_order_refused_its_subagent_is_counted_once(self):
        self.working(0)
        in_use = lambda: self.supply.in_use(self.config(), self.board.load(self.vault), NOW)        # noqa: E731
        before = in_use()
        self.line("builders", self.wo, NOW)
        self.assertEqual(in_use(), before, "its place is counted with the order")
        self.line("builders", None, NOW)
        self.assertEqual(in_use(), before + 1)

    def test_the_places_an_order_takes(self):
        log = []
        for n, (oid, parent) in enumerate((("wo1", None), ("wo1", None), ("wo1", None), ("wo2", None))):
            e = {"id": "i%d" % n, "stem": "builders", "order": oid, "agent": None, "parent": parent}
            log += [{"t": NOW - 10 * HOUR, "event": "taken", "id": e["id"], "stem": "builders", "order": oid, "entry": e},
                    {"t": NOW - 10 * HOUR, "event": "started", "id": e["id"], "stem": "builders", "order": oid, "agent": "a%d" % n},
                    {"t": NOW - 8 * HOUR, "event": "ended", "id": e["id"], "stem": "builders", "order": oid, "agent": "a%d" % n}]
        self.assertEqual(self.supply.an_order_takes(self.config(), NOW), 1.0)
        os.makedirs(os.path.dirname(self.count.log_path(self.config())), exist_ok=True)
        with open(self.count.log_path(self.config()), "w") as h:
            h.writelines(json.dumps(e) + "\n" for e in log)
        self.assertEqual(self.supply.an_order_takes(self.config(), NOW), 2.0, "three on one, one on the other")
        with open(self.count.log_path(self.config()), "a") as h:    # the first review: the inspector's hours on an order made it look light
            for what, t in (("taken", 7), ("started", 7), ("ended", 1)):
                h.write(json.dumps({"t": NOW - t * HOUR, "event": what, "id": "r1", "stem": "inspector", "order": "wo1", "agent": "r",
                                    "entry": {"id": "r1", "stem": "inspector", "order": "wo1", "agent": None, "parent": None}}) + "\n")
        self.assertEqual(self.supply.an_order_takes(self.config(), NOW), 2.0, "the rooms' alone")


if __name__ == "__main__":
    if "--replay" in sys.argv:
        print("today's rule  %s\nby the cost    %s" % (replay("today", a_week()), replay("cost", a_week())))
        sys.exit()
    unittest.main()
