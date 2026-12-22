#!/usr/bin/env python3
"""v21.3: the newest response wins, not the highest figure or the latest write. Each agent's status line runs as a
process, with what Claude Code sends it: its session, its API time (cost.total_api_duration_ms, which moves only when a
response comes back) and the rate limits that session last received. Standard library only.

    python3 -m unittest discover -s hooks/usage_gate/tests -p 'test_v21_3_*.py'
"""
import json
import os
import subprocess
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_usage_gate import GATE, GateCase, usage_gate  # noqa: E402


class Sessions(GateCase):
    """Several agents' sessions, each redrawn when the test says. The scripts take their clock from the machine, so a
    reset time is well ahead of it."""

    def setUp(self):
        super().setUp()
        self.resets = int(time.time()) + 40 * 3600
        self.sessions = {}

    def start(self, agent, used=None, api=0, session=None):
        self.sessions[agent] = {"session": session or agent + "-1", "api": api, "used": used, "resets": self.resets}

    def respond(self, agent, used, resets=None, seconds=0.02):
        s = self.sessions[agent]
        s.update(used=used, api=s["api"] + int(seconds * 1000), resets=resets or s["resets"])
        return self.redraw(agent)

    def document(self, agent):
        s = self.sessions[agent]
        doc = {"session_id": s["session"], "version": "2.1.356", "cost": {"total_api_duration_ms": s["api"]}}
        if s["api"] is None:
            doc["cost"] = {}
        if s["used"] is not None:
            doc["rate_limits"] = {"seven_day": {"used_percentage": s["used"], "resets_at": s["resets"]}}
        return doc

    def redraw(self, agent):
        env = {k: v for k, v in os.environ.items() if k not in ("FACTORY_TOML", "FACTORY_METER_FILE")}
        env["FACTORY_AGENT"] = agent
        r = subprocess.run([sys.executable, os.path.join(GATE, "statusline_meter.py"), "--config", self.toml],
                           input=json.dumps(self.document(agent)), capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout.strip()

    def used(self):
        with open(self.meter) as h:
            return json.load(h)["used_percentage"]

    def nine_sessions(self, figures=(76, 76, 76, 76, 62, 62, 62, 62)):
        """The day's sessions: each started, then a response with its figure."""
        names = ["crew-%d" % n for n in range(len(figures))]
        for name in names:
            self.start(name)
            self.redraw(name)
        for name, used in sorted(zip(names, figures), key=lambda x: x[1]):
            self.respond(name, used)
        return names


class TheDay(Sessions):
    def test_eight_sessions_redrawing_old_figures_change_nothing(self):
        names = self.nine_sessions()
        self.assertEqual(self.used(), 76)
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        self.assertEqual(self.used(), 0, "a lower figure from a later response is taken at once")
        for _ in range(2):
            for name in names:
                self.redraw(name)
                self.assertEqual(self.used(), 0, "%s redrew an old figure" % name)

    def test_the_reading_says_when_its_response_came(self):
        self.start("a")
        self.redraw("a")
        before = time.time()
        self.respond("a", 40)
        with open(self.meter) as h:
            week = json.load(h)["limits"]["seven_day"]
        self.assertTrue(before - 0.02 <= week["responded_at"] <= time.time(), "dated by its request, 20 ms before it")
        first = week["responded_at"]
        self.redraw("a")
        with open(self.meter) as h:
            self.assertEqual(json.load(h)["limits"]["seven_day"]["responded_at"], first, "a redraw is no response")


class OutOfOrder(Sessions):
    def test_the_later_response_is_kept_whichever_is_written_last(self):
        for first, last in ((30, 41), (41, 30)):
            with self.subTest(first=first, last=last):
                self.setUp()
                self.start("a")
                self.start("b")
                self.redraw("a")
                self.redraw("b")
                self.respond("a", first)
                self.respond("b", last)
                self.redraw("a")
                self.assertEqual(self.used(), last)
                self.redraw("b")
                self.assertEqual(self.used(), last)

    def test_merge_takes_the_later_response(self):
        now = 1_800_000_000.0
        def told(used, responded, seen=now):
            return {"used_percentage": used, "resets_at": now + 9e4, "observed_at": seen, "responded_at": responded}
        early, late = told(76, now - 300), told(0, now - 20)
        self.assertEqual(usage_gate.merge(early, late, now)["used_percentage"], 0)
        self.assertEqual(usage_gate.merge(late, early, now)["used_percentage"], 0)

    def test_a_response_time_ahead_of_the_clock_holds_nothing_off(self):
        now = 1_800_000_000.0
        ahead = {"used_percentage": 76, "resets_at": now + 9e4, "observed_at": now - 900, "responded_at": now + 86400}
        real = {"used_percentage": 3, "resets_at": now + 9e4, "observed_at": now, "responded_at": now}
        self.assertEqual(usage_gate.merge(ahead, real, now)["used_percentage"], 3)


class ANewWeek(Sessions):
    def test_a_later_reset_replaces_the_old_week(self):
        self.start("a")
        self.start("b")
        self.redraw("a")
        self.redraw("b")
        self.respond("a", 80)
        self.respond("b", 1, resets=self.resets + 7 * 86400)
        self.assertEqual(self.used(), 1)
        self.redraw("a")
        self.assertEqual(self.used(), 1, "the old week's figure does not come back")

    def test_a_reset_time_that_moves_by_seconds_is_the_same_week(self):
        """The later response's reset time a few seconds lower than the stored one's: still the later response."""
        self.start("a")
        self.start("b")
        self.redraw("a")
        self.redraw("b")
        self.respond("a", 76, resets=self.resets + 5)
        self.respond("b", 0, resets=self.resets)
        self.assertEqual(self.used(), 0)
        with open(self.meter) as h:                    # review 20: the shut letter is one for each reset time
            self.assertEqual(json.load(h)["resets_at"], self.resets + 5, "one window keeps one reset time")
        self.start("old-cli", api=None)                # review 21: ... whose lower one says no older window
        self.sessions["old-cli"].update(used=90, resets=self.resets)
        self.redraw("old-cli")
        self.assertEqual(self.used(), 90)


class ACleanSession(Sessions):
    def test_a_cleared_session_that_has_asked_nothing_yet_is_no_response(self):
        self.start("a")
        self.redraw("a")
        self.respond("a", 76)
        self.start("b")
        self.redraw("b")
        self.respond("b", 0)
        self.start("a", used=76, session="a-2")             # /clear: a new session, its API time at 0, the old figure
        self.redraw("a")
        self.assertEqual(self.used(), 0)
        self.respond("a", 1)
        self.assertEqual(self.used(), 1)


class CannotBeTold(Sessions):
    def test_a_status_line_without_an_api_time_is_treated_as_before(self):
        self.start("a", api=None)
        self.sessions["a"]["used"] = 50
        self.redraw("a")
        self.start("b", api=None)
        self.sessions["b"]["used"] = 40
        self.redraw("b")
        self.assertEqual(self.used(), 50, "a lower one is held off")
        self.sessions["b"]["used"] = 60
        self.redraw("b")
        self.assertEqual(self.used(), 60, "a higher one is taken at once")

    def test_sessions_already_up_at_the_install_lose_to_the_first_response_after_it(self):
        """Seen first with a figure already there, a session's last response is no later than that: a response seen
        after it wins, and the old figure never comes back."""
        for name in ("old-1", "old-2"):
            self.start(name, used=76, api=9000)
            self.redraw(name)
        self.assertEqual(self.used(), 76)
        self.start("new")
        self.redraw("new")
        self.respond("new", 0)
        self.assertEqual(self.used(), 0)
        self.redraw("old-1")
        self.redraw("old-2")
        self.assertEqual(self.used(), 0)

    def test_a_meter_of_v21_2_s_shape_is_read(self):
        week = {"used_percentage": 76.0, "resets_at": float(self.resets), "observed_at": time.time() - 30}
        self.set_meter(dict(week, limits={"seven_day": week}))
        self.assertEqual(usage_gate.state(self.meter, 87)["used"], 76)
        self.start("a")
        self.redraw("a")
        self.assertEqual(self.respond("a", 0), "week 0%")
        self.assertEqual(self.used(), 0, "a response after the stored write is newer than it")

    def test_an_unreadable_meter_decides_as_before_and_a_bad_response_time_is_no_time(self):
        self.set_meter("{")
        self.assertEqual(usage_gate.state(self.meter, 87)["state"], "malformed")
        now = time.time()
        for bad in ("x", -4, True, None):
            week = {"used_percentage": 90, "resets_at": self.resets, "observed_at": now, "responded_at": bad}
            self.set_meter({"limits": {"seven_day": week}})
            got = usage_gate.state(self.meter, 87)
            self.assertEqual((got["state"], got["limits"]["seven_day"].get("responded_at")), ("gated", None))

    def test_an_unreadable_record_of_readings_costs_nothing(self):
        self.start("a")
        self.redraw("a")
        self.respond("a", 10)
        with open(os.path.join(os.path.dirname(self.meter), "readings.json"), "w") as h:
            h.write("[")
        self.assertEqual(self.redraw("a"), "week 10%")
        self.assertEqual(self.used(), 10)


class Review1(Sessions):
    """The first review of the v21.3 pull request."""

    def told(self):
        with open(self.meter) as h:
            return json.load(h)["limits"]["seven_day"]

    def test_a_session_first_drawn_after_the_newest_response_does_not_replace_it(self):
        self.start("new")
        self.redraw("new")
        self.respond("new", 0)
        self.start("late", used=76, api=9000)
        for _ in range(2):
            self.redraw("late")
            self.assertEqual(self.used(), 0)
        self.respond("late", 2)
        self.assertEqual((self.used(), self.told()["agent"]), (2, "late"), "its next response is told")

    def test_a_long_response_that_began_first_is_not_the_later_one(self):
        """The limits come with its first bytes, the wait ends with its last: another session asked and was answered
        in between."""
        self.start("long")
        self.start("quick")
        self.redraw("long")
        self.redraw("quick")
        self.respond("long", 76)
        time.sleep(0.3)
        self.respond("quick", 0, seconds=0.1)
        self.respond("long", 76, seconds=60)                # sent a minute ago, ended now, its figure as it was
        self.assertEqual(self.used(), 0)

    def test_a_response_dated_ahead_of_the_clock_is_no_date(self):
        self.start("a")
        self.redraw("a")
        self.respond("a", 76)
        path = os.path.join(os.path.dirname(self.meter), "readings.json")
        with open(path) as h:
            kept = json.load(h)
        for one in [kept["agents"]["a"]] + list(kept["agents"]["a"]["sessions"].values()):
            one["responded_at"] += 3600                     # the machine's clock was an hour fast, and is put right
        with open(path, "w") as h:
            json.dump(kept, h)
        self.start("b")
        self.redraw("b")
        self.respond("b", 0)
        self.redraw("a")
        self.redraw("a")
        self.assertEqual(self.used(), 0)

    def test_two_sessions_of_one_name_are_not_each_other_s_response(self):
        self.start("a")
        self.redraw("a")
        self.respond("a", 76)
        old = dict(self.sessions["a"])
        self.start("a", session="a-2")
        self.redraw("a")
        self.respond("a", 0)
        new = dict(self.sessions["a"])
        for _ in range(2):
            self.sessions["a"] = dict(old)
            self.redraw("a")
            self.assertEqual(self.used(), 0)
            self.sessions["a"] = dict(new)
            self.redraw("a")
        self.assertEqual(self.respond("a", 3), "week 3%")
        self.assertEqual(self.used(), 3)

    def test_a_folder_that_takes_no_locks_is_written_all_the_same(self):
        import errno
        import readings
        old = readings.fcntl.flock

        def refuses(fd, how):
            raise OSError(errno.ENOLCK, "no locks")
        readings.fcntl.flock = refuses
        try:
            with readings.hold(self.meter, seconds=0.1) as held:
                self.assertTrue(held)
        finally:
            readings.fcntl.flock = old

    def test_a_lock_held_by_another_writes_nothing(self):
        import readings
        with readings.hold(self.meter) as first:
            with readings.hold(self.meter, seconds=0.1) as second:
                self.assertEqual((first, second), (True, False))


class Review2(Sessions):
    """The second review of the v21.3 pull request."""

    def test_a_long_response_after_the_install_wins_over_figures_drawn_all_the_while(self):
        """The sessions up at the install draw their old figure after the response was asked for and before it came."""
        self.start("new")
        self.redraw("new")
        for name in ("old-1", "old-2"):
            self.start(name, used=76, api=9000)
            self.redraw(name)
        self.respond("new", 0, seconds=20)
        self.assertEqual(self.used(), 0)
        self.redraw("old-1")
        self.assertEqual(self.used(), 0)

    def test_a_drawing_that_waited_for_the_lock_is_timed_when_it_writes(self):
        import readings
        self.start("a")
        self.start("b")
        self.redraw("a")
        self.redraw("b")
        self.respond("a", 76)
        with readings.hold(self.meter):
            late = threading.Thread(target=self.redraw, args=("a",))
            late.start()                                    # drawn first, and made to wait
            time.sleep(0.6)
            later = usage_gate.parse_meter(open(self.meter).read())
            for w in list(later["limits"].values()) + [later]:
                w.update(used_percentage=0, responded_at=time.time(), observed_at=time.time(), agent="b")
            usage_gate.write_meter(self.meter, later)
        late.join()
        self.assertEqual(self.used(), 0)


class Review3(unittest.TestCase):
    """The third review of the v21.3 pull request."""

    def draw(self, kept, name, ms, used, now, drawn=None, session=None):
        import readings
        doc = {"session_id": session or name, "cost": {"total_api_duration_ms": ms}}
        windows = {} if used is None else {"seven_day": {"used_percentage": used, "resets_at": 2e9}}
        got = readings.note(kept, name, doc, windows, now, now if drawn is None else drawn)
        return got and got["responded_at"]

    def test_calls_side_by_side_are_not_dated_back_past_the_last_drawing(self):
        """Eight subagents: 480 s of waiting in each minute."""
        kept, t0 = {}, 1.8e9
        self.draw(kept, "a", 0, None, t0)
        for n in range(1, 5):
            got = self.draw(kept, "a", n * 480000, 0, t0 + 60 * n)
        self.assertGreaterEqual(got, t0 + 60 * 3)

    def test_one_long_call_is_dated_by_its_start(self):
        kept, t0 = {}, 1.8e9
        self.draw(kept, "a", 0, None, t0)
        self.draw(kept, "a", 3000, 76, t0 + 10)
        for n in range(1, 4):
            self.draw(kept, "a", 3000, 76, t0 + 10 + 60 * n)
        got = self.draw(kept, "a", 3000 + 200000, 76, t0 + 211)      # sent at +11, a second after the last one ended
        self.assertAlmostEqual(got, t0 + 11, places=3)

    def test_a_drawing_that_waited_for_the_lock_dates_by_when_it_was_drawn(self):
        """Review 4: a call that ended at +10 and was written at +15; the next, sent at +11, is still one long call."""
        kept, t0 = {}, 1.8e9
        self.draw(kept, "a", 0, None, t0)
        self.assertAlmostEqual(self.draw(kept, "a", 3000, 76, t0 + 15, t0 + 10), t0 + 7, places=3)
        self.draw(kept, "a", 3000, 76, t0 + 195)
        self.assertAlmostEqual(self.draw(kept, "a", 203000, 76, t0 + 211), t0 + 11, places=3)

    def test_a_drawing_written_after_a_later_one_of_its_session_says_nothing(self):
        """Review 4: two drawings of one session waiting for the lock, written the wrong way round."""
        kept, t0 = {}, 1.8e9
        self.draw(kept, "a", 0, None, t0)
        self.draw(kept, "a", 3000, 0, t0 + 13, t0 + 12)
        self.assertIsNone(self.draw(kept, "a", 1000, 76, t0 + 14, t0 + 11))
        self.assertEqual(kept["a"]["limits"]["seven_day"]["used_percentage"], 0)

    def test_a_clock_put_back_drops_no_session_in_use(self):
        """Review 20: four sessions kept from before it, their times ahead of the clock now."""
        kept, t0 = {}, 1.8e9
        for n in range(4):
            self.draw(kept, "a", 10, 70, t0 + n, session="old-%d" % n)
        self.draw(kept, "a", 0, None, t0 - 3600, session="new")
        self.assertIsNotNone(self.draw(kept, "a", 3000, 88, t0 - 3500, session="new"))


class AtOnce(Sessions):
    def test_responses_at_the_same_moment_are_all_kept(self):
        names = ["crew-%d" % n for n in range(8)]
        for name in names:
            self.start(name)
            self.redraw(name)
        threads = [threading.Thread(target=self.respond, args=(n, 10 + i)) for i, n in enumerate(names)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        with open(os.path.join(os.path.dirname(self.meter), "readings.json")) as h:
            got = json.load(h)["agents"]
        self.assertEqual(sorted(got), names)
        self.assertTrue(all(got[n]["responded_at"] for n in names), got)


if __name__ == "__main__":
    unittest.main()
