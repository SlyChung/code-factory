"""Stage 4 (collector): the weekly usage trend. The live sessions' seven_day rate limit (protocol v1.3 `rate_limit`) is
preferred over the meter, every reading says its source, readings are kept in the history database, the hourly series
survives a restart, and /api/history carries usage points (with their source and the reset drop), burn per bin and each
row's usage_pts. Temp dirs and fake clocks only."""
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import REPO, RESETS, Clock, Tree, agent_ingest, usage_source

import history_store as H

S = "sess1"


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(microsecond=0).isoformat()


def line(event, session=S, **kw):
    d = {"v": 1, "event": event, "session": session}
    d.update(kw)
    return json.dumps(d).encode("utf-8")


class TheMetersResponse(unittest.TestCase):
    """v21.3: the meter that says when its response came is the reading, over a mod's figure sent again on a new
    connection (received now, however old). One that does not say leaves the live figure preferred, as before."""

    def poll(self, live=None, drawn=30, **week):
        d = tempfile.mkdtemp(prefix="told-")
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, "meter.json")
        meter = dict({"used_percentage": 0, "resets_at": RESETS, "observed_at": RESETS - 9000}, **week)
        with open(path, "w") as h:
            json.dump(meter, h)
        with open(os.path.join(d, "readings.json"), "w") as h:
            json.dump({"agents": {"vault": {"read_at": RESETS - 8000 - drawn}}}, h)
        src = usage_source.UsageSource(path, clock=lambda: RESETS - 8000, threshold=87)
        return src.poll(live=dict({"pct": 76, "resets_at": RESETS, "at": RESETS - 8001}, **(live or {})))[0]

    def test_a_told_meter_is_the_reading(self):
        got = self.poll(responded_at=RESETS - 8500)
        self.assertEqual((got["used_pct"], got["source"], got["observed_at"]),
                         (0, "meter", usage_source.UsageSource("x").iso(RESETS - 8500)))

    def test_a_told_meter_of_a_week_gone_or_a_time_ahead_is_not(self):
        """Review 1: a meter nothing writes any more never holds the page on last week's figure."""
        late = RESETS + 7 * 86400
        self.assertEqual(self.poll(live={"resets_at": late}, responded_at=RESETS - 8500)["used_pct"], 76)
        self.assertEqual(self.poll(responded_at=RESETS - 8500, resets_at=RESETS - 8100)["used_pct"], 76)
        self.assertEqual(self.poll(responded_at=RESETS - 7000)["used_pct"], 76)

    def drawing(self, *read_at):
        """A told meter at 0%, a mod that re-sends 76% whenever asked, and the status lines last drawn at read_at."""
        d = tempfile.mkdtemp(prefix="drawn-")
        self.addCleanup(shutil.rmtree, d, True)
        path, clock = os.path.join(d, "meter.json"), Clock(RESETS - 8000)
        with open(path, "w") as h:
            json.dump({"used_percentage": 0, "resets_at": RESETS, "observed_at": RESETS - 9000,
                       "responded_at": RESETS - 9000}, h)

        def draw(*times):
            with open(os.path.join(d, "readings.json"), "w") as h:
                json.dump({"agents": {"crew-%d" % n: {"read_at": t} for n, t in enumerate(times)}}, h)
        draw(*read_at)
        kept = []
        history = type("Kept", (), {"record_usage": lambda self, t, used, origin, resets: kept.append((t, used)),
                                    "hourly_series": lambda self, resets: []})()
        src = usage_source.UsageSource(path, clock=clock, threshold=87, history=history)
        return clock, draw, kept, lambda: src.poll(live={"pct": 76, "resets_at": RESETS, "at": clock()})[0]["used_pct"]

    def test_a_meter_nothing_writes_any_more_leaves_the_live_figure(self):
        """Review 3: the status lines stopped (a full disk) while the sessions go on."""
        clock, _, _, poll = self.drawing(RESETS - 8010)
        self.assertEqual(poll(), 0)
        for _ in range(26):
            clock.t += 30
            got = poll()
        self.assertEqual(got, 76)

    def test_polls_far_apart_leave_a_dead_meter_too(self):
        """Review 6: every gap longer than a sleep's."""
        clock, _, _, poll = self.drawing(RESETS - 8010)
        poll()
        for _ in range(20):
            clock.t += 100
            got = poll()
        self.assertEqual(got, 76)

    def test_a_collector_started_with_old_drawings_waits_for_the_next_one(self):
        """Reviews 5 and 6: started after a sleep, it holds the meter for the minutes a line takes to be drawn, and
        keeps no figure of a mod's; a dead meter gives way after them. With no drawing on record at all, at once."""
        clock, _, kept, poll = self.drawing(RESETS - 8900)
        self.assertEqual([poll(), {used for _, used in kept}], [0, {0}])
        for _ in range(8):
            clock.t += 30
            got = poll()
        self.assertEqual(got, 76)
        self.assertEqual(self.drawing()[3](), 76)

    def test_a_machine_that_slept_keeps_the_meter_until_a_line_is_drawn(self):
        """Review 4: the first polls after a wake come before any status line's next drawing."""
        clock, draw, kept, poll = self.drawing(RESETS - 8010)
        self.assertEqual(poll(), 0)
        clock.t += 28 * 60
        self.assertEqual(poll(), 0)
        clock.t += 30
        self.assertEqual(poll(), 0)
        clock.t += 30 * 60               # review 5: asleep again before a line was drawn
        self.assertEqual(poll(), 0)
        clock.t += 50
        self.assertEqual(poll(), 0)
        draw(clock())
        self.assertEqual(poll(), 0)
        self.assertEqual({used for _, used in kept}, {0})

    def test_one_agent_s_bad_time_hides_no_other_s(self):
        """Review 4: a clock put back leaves a stopped agent's time ahead; another's does not read."""
        clock, draw, _, poll = self.drawing(RESETS - 4400, "then", RESETS - 8010)
        poll()
        clock.t += 180
        draw(RESETS - 4400, "then", clock() - 10)
        self.assertEqual(poll(), 0)
        clock.t += 180
        self.assertEqual(poll(), 0)

    def test_an_idle_factory_s_burn_falls(self):
        """Review 3: no response for hours, the status lines still drawn: flat samples join the series."""
        d = tempfile.mkdtemp(prefix="idle-")
        self.addCleanup(shutil.rmtree, d, True)
        path, clock = os.path.join(d, "meter.json"), Clock(RESETS - 40 * 3600)
        src = usage_source.UsageSource(path, clock=clock, threshold=87)
        start = clock()
        for hour in range(7):
            now = start + hour * 3600
            clock.t = now
            came = min(now, start + 2 * 3600)
            with open(path, "w") as h:
                json.dump({"used_percentage": min(30, 10 + 10 * hour), "resets_at": RESETS, "observed_at": came,
                           "responded_at": came}, h)
            with open(os.path.join(d, "readings.json"), "w") as h:
                json.dump({"agents": {"vault": {"read_at": now}}}, h)
            got = src.poll()[0]
        self.assertEqual((got["burn_pct_per_h_3h"], got["observed_at"]), (0, src.iso(start + 2 * 3600)))

    def test_an_untold_one_leaves_the_live_figure(self):
        got = self.poll()
        self.assertEqual((got["used_pct"], got["source"]), (76, "rate_limits"))


class RateLimitIngest(unittest.TestCase):
    def setUp(self):
        self.t = 1.7e9
        self.fleet = agent_ingest.Fleet(lambda e, d: None, iso, clock=lambda: self.t)

    def test_the_freshest_live_report_wins(self):
        self.assertIsNone(self.fleet.seven_day())
        self.fleet.ingest([line("hello", agent="vault"), line("rate_limit", window="seven_day", pct=47.9,
                                                             resets_at="2026-10-15T09:00:00Z")])
        self.t += 30
        self.fleet.ingest([line("hello", agent="pipeworks", session="s2"),
                           line("rate_limit", session="s2", window="seven_day", pct=48.1)])
        r = self.fleet.seven_day()
        self.assertEqual((r["pct"], r["resets_at"], r["at"]), (48.1, None, self.t))
        self.fleet.ingest([line("bye", session="s2")])
        r = self.fleet.seven_day()
        self.assertEqual((r["pct"], r["resets_at"]), (47.9, datetime.datetime(2026, 10, 15, 9, tzinfo=datetime.timezone.utc).timestamp()))
        self.fleet.ingest([line("bye")])
        self.assertIsNone(self.fleet.seven_day(), "only live sessions count")

    def test_invalid_lines_are_dropped(self):
        self.fleet.ingest([line("hello", agent="vault")])
        bad = [line("rate_limit", window="five_hour", pct=10), line("rate_limit", window="seven_day", pct=101),
               line("rate_limit", window="seven_day", pct="47"), line("rate_limit", window="seven_day", pct=True),
               line("rate_limit", window="seven_day", pct=10, resets_at="tomorrow"),
               line("rate_limit", window="seven_day", pct=10, resets_at="2026-10-15T09:00:00"),   # no offset
               line("rate_limit", pct=10)]
        self.fleet.ingest(bad)
        self.assertEqual(self.fleet.status()["dropped"], len(bad))
        self.assertIsNone(self.fleet.seven_day())


class SourcePreference(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.clock = Clock()

    def src(self, **kw):
        return usage_source.UsageSource(self.tree.meter, clock=self.clock, **kw)

    def test_the_rate_limit_is_preferred_and_says_so(self):
        self.tree.write_meter(used=15.8)
        s = self.src()
        u, st = s.poll()
        self.assertEqual((u["used_pct"], u["source"], st["source"]), (15.8, "meter", "meter"))
        live = {"pct": 16.3, "resets_at": None, "at": self.clock() + 5}
        u, st = s.poll(live=live)
        self.assertEqual((u["used_pct"], u["source"], st["source"]), (16.3, "rate_limits", "rate_limits"))
        self.assertEqual(u["reset_at"], "2026-10-15T05:00:00-04:00", "the meter's reset time when the report has none")
        self.assertEqual(u["observed_at"], usage_source.iso(self.clock() + 5, s.tz), "the report's own time")

    def test_without_a_meter_the_rate_limit_alone_is_enough_when_it_has_a_reset_time(self):
        s = self.src()
        self.assertEqual(s.poll()[1], {"ok": False, "error": "no meter file"})
        self.assertEqual(s.poll(live={"pct": 3.0, "resets_at": None, "at": self.clock()})[1]["ok"], False)
        u, st = s.poll(live={"pct": 3.0, "resets_at": RESETS, "at": self.clock()})
        self.assertEqual((u["used_pct"], u["source"]), (3.0, "rate_limits"))
        self.assertEqual(st, {"ok": True, "source": "rate_limits", "note": "meter: no meter file"})

    def test_series_points_carry_their_source_and_a_slightly_different_reset_time_is_the_same_week(self):
        self.tree.write_meter(used=10, observed=self.clock() - 7200)
        s = self.src()
        s.poll()
        self.clock.t += 3700
        s.poll(live={"pct": 12.0, "resets_at": RESETS + 2, "at": self.clock()})
        u, _ = s.poll(live={"pct": 12.0, "resets_at": RESETS + 2, "at": self.clock()})
        self.assertEqual([(p["used_pct"], p["source"]) for p in u["series_hourly"]], [(10, "meter"), (12.0, "rate_limits")])


class Persistence(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.dir = tempfile.mkdtemp(prefix="fmu-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "s", "history.sqlite3")
        self.clock = Clock()

    def store(self):
        return H.HistoryStore(self.path, iso, clock=self.clock, repo=REPO)

    def test_every_reading_is_kept_and_the_hourly_series_survives_a_restart(self):
        h = self.store()
        s = usage_source.UsageSource(self.tree.meter, clock=self.clock, history=h)
        start = self.clock()
        for k in range(5):                      # five readings, 30 min apart: the hourly series keeps 3
            self.tree.write_meter(used=10 + k, observed=start + k * 1800)
            self.clock.t = start + k * 1800 + 10
            s.poll()
        before = s.poll()[0]["series_hourly"]
        self.assertEqual([p["used_pct"] for p in before], [10, 12, 14])
        h.close()
        h2 = self.store()                       # a restart: a new store and a new usage source on the same file
        s2 = usage_source.UsageSource(self.tree.meter, clock=self.clock, history=h2)
        after = s2.poll()[0]["series_hourly"]
        self.assertEqual(after, before)
        rows = H.HistoryStore.hourly_series(h2, RESETS)
        self.assertEqual(len(rows), 3)
        h2.close()

    def test_readings_of_one_source_are_kept_at_most_once_a_minute(self):
        h = self.store()
        for dt in (0, 20, 40, 61):
            h.record_usage(self.clock() + dt, 10.0, "rate_limits", RESETS)
        h.record_usage(self.clock() + 62, 10.1, "meter", RESETS)
        h.flush()
        import sqlite3
        con = sqlite3.connect(self.path)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM usage_samples").fetchone()[0], 3)
        con.close()
        h.close()


class UsageInHistory(unittest.TestCase):
    """/api/history usage: points (<= 5 min apart, with source), the reset written as a drop to 0, burn per bin."""

    def setUp(self):
        self.now = [RESETS + 2 * 3600]
        self.h = H.HistoryStore(":memory:", iso, clock=lambda: self.now[0])

    def feed(self):
        week = 7 * 86400
        t0 = RESETS - 3 * 3600                  # 3 h before the reset, at 80 %, rising 1 pt per 10 min
        for k in range(18):
            self.h.record_usage(t0 + k * 600, 80 + k, "meter", RESETS)
        for k in range(1, 13):                  # after the reset: from 0, 0.5 pt per 10 min, from the engine
            self.h.record_usage(RESETS + k * 600, 0.5 * k, "rate_limits", RESETS + week)

    def test_points_sources_and_the_reset_drop(self):
        self.feed()
        d = self.h.query(RESETS - 2 * 3600, RESETS + 2 * 3600, 60)
        u = d["usage"]
        pts = [(p["t"], p["used_pct"], p["source"]) for p in u["points"]]
        self.assertIn((iso(RESETS), 97, "meter"), pts, "the old week's last value at the reset")
        self.assertIn((iso(RESETS), 0.0, "reset"), pts, "then 0")
        self.assertEqual({p["source"] for p in u["points"]}, {"meter", "reset", "rate_limits"})
        times = [H._ts(p["t"]) for p in u["points"] if p["source"] != "reset"]
        self.assertTrue(all(b - a >= 299 or b == H._ts(iso(RESETS)) for a, b in zip(times, times[1:])))
        # burn per hour bin, each rise spread over the time between its readings: 86 -> 92 in the first hour, 92 -> 97 up
        # to the last reading 10 min before the reset (no rise to the reset itself), then from 0: 3 pts in the first hour
        # and 2.5 in the second (its 6.0 reading sits exactly at the window's half-open end)
        self.assertEqual(u["burn_pts"], [6, 5, 3, 2.5])
        self.assertEqual(u["used_pts"], 16.5)
        self.assertEqual(pts[0], (iso(RESETS - 2 * 3600), 86, "meter"), "the line starts at the window's edge")
        self.assertEqual(u["burn_pct_per_h_3h"], 3.0, "the last 3 h of the current week only")

    def test_usage_pts_split_the_span_by_weighted_tokens_else_by_calls(self):
        self.feed()
        T = RESETS + 60
        h = self.h
        h.observe("agent", {"id": "vault", "kind": "core", "model": "Opus", "state": "working", "last_update": iso(T),
                            "tokens": {"input": 0, "output": 0}})
        h.observe("agent", {"id": "pipeworks", "kind": "trade", "model": "Haiku", "state": "working", "last_update": iso(T),
                            "tokens": {"input": 0, "output": 0}})
        h.observe("tool_call", {"id": "pipeworks", "t": iso(T)})
        d = h.query(RESETS, RESETS + 2 * 3600, 60)
        self.assertEqual(d["share_basis"], "calls", "no token figure moved yet")
        self.assertEqual([a["usage_pts"] for a in d["agents"]], [0.0, 5.5], "5.5 pts used after the reset, all by calls")
        self.now[0] = T + 60
        h.observe("agent", {"id": "vault", "kind": "core", "model": "Opus", "state": "working", "last_update": iso(T + 60),
                            "tokens": {"input": 3000, "output": 0}})       # 3000 x Opus 5 = 15000
        h.observe("agent", {"id": "pipeworks", "kind": "trade", "model": "Haiku", "state": "working", "last_update": iso(T + 60),
                            "tokens": {"input": 5000, "output": 0}})      # 5000 x Haiku 1 = 5000
        d = h.query(RESETS, RESETS + 2 * 3600, 60)
        self.assertEqual(d["share_basis"], "tokens")
        self.assertEqual([a["usage_pts"] for a in d["agents"]], [4.125, 1.375], "15000 : 5000 of 5.5 pts")
        self.assertEqual(sum(a["usage_pts"] for a in d["agents"]), d["usage"]["used_pts"])

    def test_no_readings(self):
        d = self.h.query(RESETS - 3600, RESETS, 15)
        self.assertEqual(d["usage"], {"points": [], "burn_pts": [0, 0, 0, 0], "burn_pct_per_h_3h": None, "used_pts": 0})


class Endpoint(unittest.TestCase):
    def test_the_live_rate_limit_feeds_the_snapshot_and_the_history(self):
        tree = Tree()
        self.addCleanup(tree.close)
        tree.write_meter(used=15.8)
        clock = Clock()
        hist = H.HistoryStore(":memory:", iso, clock=clock)
        app = tree.app(clock=clock, history=hist)
        snap = app.snapshot()
        self.assertEqual((snap["usage"]["used_pct"], snap["usage"]["source"]), (15.8, "meter"))
        app.fleet.ingest([line("hello", agent="vault"), line("rate_limit", window="seven_day", pct=16.2)])
        clock.t += 60
        snap = app.snapshot()
        self.assertEqual((snap["usage"]["used_pct"], snap["usage"]["source"]), (16.2, "rate_limits"))
        self.assertEqual(snap["sources"]["usage"]["source"], "rate_limits")
        st, doc = app.history_doc("from=%s&to=%s&bin=5" % (iso(clock() - 3600).replace("+", "%2B"), iso(clock() + 1).replace("+", "%2B")))
        self.assertEqual(st, 200)
        self.assertEqual([p["source"] for p in doc["usage"]["points"]], ["meter", "rate_limits"])


if __name__ == "__main__":
    unittest.main()
