#!/usr/bin/env python3
"""v21.6 (K1): one small session is asked for a fresh usage reading before a hold lifts on the clock (bin/usagecheck.py).

The stand-in tmux plays the check session: its line and an Enter bring a response (the meter in v21.3's shape and the
session's own last.json), /clear a new session with an empty context. What the check decides is read where the factory
reads it: fleetwatch.pace_now, a pick, and what the watcher's turn types into the agents.

    python3 -m unittest discover -s bin/tests -p 'test_v21_6_usage_check.py'
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_6_pace as Pa  # noqa: E402
import watched as Wd  # noqa: E402

NOW, MIN, WEEK = Wd.NOW, Wd.MIN, Pa.WEEK
CHECK = "usage-check"
PLAY = r'''if a[:1] == ["kill-session"]:
    s = a[a.index("-t") + 1].lstrip("=")
    open(os.environ["FAKE_TMUX_UP"], "w").write("\n".join(n for n in up if n != s) + "\n")
    sys.exit(0)
if a[:1] == ["new-session"]:
    open(os.environ["FAKE_TMUX_UP"], "a").write(a[a.index("-s") + 1] + "\n")
    sys.exit(0)
if a[:1] == ["capture-pane"] and a[-1].endswith("usage-check:") and os.path.exists(os.environ["FAKE_CHECK"] + ".dialog"):
    print(" Trust this folder?\n \u276f No, exit")
    sys.exit(0)
if a[:1] == ["send-keys"] and a[a.index("-t") + 1].endswith("usage-check:"):
    where = os.environ["FAKE_CHECK"]
    if "-l" in a:
        open(where + ".typed", "w").write(a[a.index("-l") + 1])
    elif a[-1] == "Enter" and os.path.exists(where + ".typed"):
        text = open(where + ".typed").read()
        os.remove(where + ".typed")
        play = json.load(open(where)) if os.path.exists(where) else {}
        last = os.path.join(os.path.dirname(play.get("meter", where)), "check", "last.json")
        old = json.load(open(last)) if os.path.exists(last) else {"session": "s0", "api_ms": 0, "tokens": None}
        if text == "/clear" and not play.get("no_clear"):
            new = {"session": "s%d" % (int(old["session"][1:]) + 1), "api_ms": 0, "tokens": None, "used": old.get("used")}
        elif text != "/clear" and play.get("used") is not None:
            week = {"used_percentage": play["used"], "resets_at": play["resets_at"], "observed_at": play["at"],
                    "responded_at": play["at"], "agent": "usage-check"}
            json.dump(dict(week, limits={"seven_day": week}), open(play["meter"], "w"))
            held = sum((old.get("tokens") or {"input": 0}).values())
            new = {"session": old["session"], "api_ms": old["api_ms"] + 900, "used": play["used"], "model": "haiku",
                   "resets_at": play["resets_at"],
                   "tokens": {"input": held + 700, "output": 4, "cache_read": 0, "cache_write": 0}}
        else:
            new = old
        if play.get("halt"):
            os.makedirs(os.path.dirname(play["halt"]), exist_ok=True)
            json.dump({"since": "2027-01-01T00:00:00Z", "why": None, "now": False}, open(play["halt"], "w"))
        json.dump(new, open(last, "w"))
    sys.exit(0)
#BOX
'''


class Checks(Pa.Holds):
    """The pace's fixture with a check session up, the watcher running, and the real usage gate."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.root, "fakebin", "tmux"), "w") as h:
            h.write(Wd.FAKE_TMUX.replace(Wd.BOX_STUB, PLAY.replace("#BOX\n", Wd.BOX_STUB)))
        self.play_file = os.path.join(self.root, "play.json")
        os.environ["FAKE_CHECK"] = self.play_file
        self.addCleanup(os.environ.pop, "FAKE_CHECK", None)
        import usagecheck
        self.uc = usagecheck
        self.up.add(CHECK)
        self.settings(check_wait_seconds=1)
        self.uc.write_json(self.uc.folder(self.config(), "started.json"), {"t": NOW - 3600})
        old = self.uc.CLEAR_SECONDS
        self.uc.CLEAR_SECONDS = 0.2
        self.addCleanup(setattr, self.uc, "CLEAR_SECONDS", old)

    def settings(self, **gate):
        path = self.config().path
        with open(path) as h:
            text = h.read()
        rows = "".join("%s = %s\n" % (k, json.dumps(v)) for k, v in gate.items())
        text = text.replace("[gate]\n", "[gate]\n" + rows) if "[gate]\n" in text else text + "\n[gate]\n" + rows
        with open(path, "w") as h:
            h.write(text)

    def write_lanes(self, now):
        self.up.discard(CHECK)
        super().write_lanes(now)
        self.up.add(CHECK)

    def answers(self, used, at, resets, **more):
        config = self.config()
        with open(self.play_file, "w") as h:
            json.dump(dict(more, used=used, at=at, resets_at=resets, meter=config.at_root(config.gate["meter_file"])), h)

    def tick(self, now):
        """One turn of the watcher's loop, in its order: the beat, the check, the passes."""
        config = self.config()
        self.fleetwatch.beat(config, now, 60)
        with open(self.tmux_up, "w") as h:
            h.write("\n".join(config.session(s) for s in sorted(self.up)) + "\n")
        lines, wait = self.fleetwatch.check_pass(config, now)
        self.said = [w for _, w in lines]
        return {} if wait else self.turn(now)

    def sent(self):
        config = self.config()
        with open(self.tmux_log) as h:
            calls = [json.loads(x) for x in h]
        return [a[a.index("-l") + 1] for a in calls if a[:1] == ["send-keys"] and "-l" in a
                and a[a.index("-t") + 1] == config.session(CHECK) + ":"]

    def checks(self):
        return self.sent().count(self.uc.LINE)

    def records(self):
        try:
            with open(self.uc.folder(self.config(), "checks.jsonl")) as h:
                return [json.loads(x) for x in h]
        except OSError:
            return []

    def a_hold(self, used=40, share=0.2):
        """A hold on `used`, begun at NOW + 2 min; the time the clock would lift it, and the week's reset."""
        self.new = self.an_idle_reader_with_a_new_order()
        t = NOW + 2 * MIN
        self.resets = t + (1 - share) * WEEK
        Pa.write_meter(self.config(), used, t, resets=self.resets)
        self.tick(t)
        got = self.fleetwatch.pace_now(self.config(), t)
        self.assertTrue(got["holding"])
        return got["resumes_at"] + MIN


# the pace's own tests run in test_v19_6_pace.py
for _name in [n for n in dir(Pa.Holds) if n.startswith("test_")]:
    setattr(Checks, _name, None)


class BeforeALift(Checks):
    def test_nobody_is_told_and_no_pick_goes_through_before_the_check_returns(self):
        due = self.a_hold()
        config = self.config()
        self.fleetwatch.beat(config, due, 60)
        self.assertTrue(self.fleetwatch.pace_now(config, due)["holding"], "the lift waits for the check")
        self.turn(due)                                  # a turn that comes with no check done lifts nothing
        self.assertEqual(self.told_of(self.new), [])
        import theloop
        self.assertIn("pace", theloop.pick_refused(config, "readers", self.new, now=due) or "")

    def test_a_reading_over_the_line_keeps_the_hold_and_moves_its_end(self):
        due = self.a_hold()
        self.answers(60, due, self.resets)
        self.tick(due)
        got = self.fleetwatch.pace_now(self.config(), due)
        self.assertTrue(got["holding"])
        self.assertGreater(got["resumes_at"], due + 3600)
        self.assertEqual(self.told_of(self.new), [])
        self.assertEqual([(r["kind"], r["outcome"], r["held"], r["used"]) for r in self.records()],
                         [("lift", "answered", True, 60)])
        self.assertIn("the hold stays, picking resumes at", self.said[0])
        self.tick(due + 2 * MIN)
        self.assertEqual((self.checks(), len(self.records())), (1, 1), "nothing more until the new time")

    def test_a_reading_under_the_line_resumes_with_the_tells_of_before(self):
        due = self.a_hold()
        self.answers(40, due, self.resets)
        self.tick(due)
        self.tick(due + 2 * MIN)
        self.assertEqual(len(self.told_of(self.new)), 1)
        self.assertEqual([(r["outcome"], r["held"]) for r in self.records()], [("answered", False)])

    def test_no_answer_resumes_on_the_stored_reading_and_is_named_once(self):
        due = self.a_hold()
        for t in (due, due + 2 * MIN, due + 12 * MIN, due + 30 * MIN):
            self.tick(t)
        self.assertEqual(len(self.told_of(self.new)), 1)
        self.assertEqual((self.checks(), len(self.records())), (1, 1))
        st = self.uc.state(self.config())["unanswered"]
        self.assertEqual((st["since"], st["why"]), (due, "no response came"))

    def test_a_session_that_is_down_or_at_a_question_never_holds_the_factory(self):
        due = self.a_hold()
        open(self.play_file + ".dialog", "w").close()
        self.tick(due)
        self.assertEqual(self.checks(), 0, "nothing is typed at a question")
        self.assertIn("tmux attach -t", self.uc.state(self.config())["unanswered"]["why"])
        self.assertFalse(self.fleetwatch.pace_now(self.config(), due + MIN)["holding"])

    def test_two_lifts_inside_ten_minutes_send_one(self):
        due = self.a_hold()
        self.tick(due)
        Pa.write_meter(self.config(), 60, due + 3 * MIN, resets=self.resets)
        self.tick(due + 3 * MIN)
        self.assertTrue(self.fleetwatch.pace_now(self.config(), due + 3 * MIN)["holding"])
        Pa.write_meter(self.config(), 5, due - 3600, resets=self.resets)
        self.tick(due + 5 * MIN)
        self.assertFalse(self.fleetwatch.pace_now(self.config(), due + 5 * MIN)["holding"])
        self.assertEqual(self.checks(), 1)

    def test_a_reading_just_brought_by_an_agent_needs_no_check(self):
        due = self.a_hold()
        self.a_reading(5, due - MIN, responded_at=due - MIN)
        self.tick(due)
        self.assertEqual(self.checks(), 0)
        self.assertFalse(self.fleetwatch.pace_now(self.config(), due)["holding"])

    def test_the_week_s_reset_is_checked_before_anything_runs(self):
        for used, share in ((40, 0.2), (95, 0.9)):         # a hold the reset ends, and a gate the reset opens
            with self.subTest(used=used):
                t = NOW + 2 * MIN
                resets = t + (1 - share) * WEEK
                Pa.write_meter(self.config(), used, t, resets=resets)
                self.tick(t)
                before = self.checks()
                self.answers(1, resets + MIN, resets + WEEK)
                self.tick(resets + MIN)
                self.assertEqual((self.checks() - before, self.records()[-1]["kind"]), (1, "reset"))
                self.assertFalse(self.records()[-1]["held"])

    def test_an_unanswered_check_at_the_reset_is_not_sent_again(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        for k in (1, 15, 60, 600):
            self.tick(t + 3600 + k * MIN)
        self.assertEqual(self.checks(), 1)

    def test_a_halt_sends_no_check_and_one_during_a_check_stops_it(self):
        import halt
        due = self.a_hold()
        self.answers(None, due, self.resets, halt=halt.path(self.config()))
        self.assertEqual(self.tick(due), {}, "no pass runs")
        self.assertIsNone(self.uc.state(self.config())["sent"], "the next lift is checked")
        self.assertEqual(self.records()[-1]["outcome"], "halted")
        with mock.patch.object(self.fleetwatch, "check_pass") as asked, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(self.fleetwatch.lib(), "_CONFIG", self.config()):
            self.fleetwatch.main(["--once"])
        asked.assert_not_called()

    def test_with_the_watcher_down_or_the_check_off_or_never_started_the_clock_lifts(self):
        due = self.a_hold()
        config = self.config()
        self.assertFalse(self.fleetwatch.pace_now(config, due)["holding"], "the last beat is a day old")
        self.fleetwatch.beat(config, due, 60)
        self.assertTrue(self.fleetwatch.pace_now(config, due)["holding"])
        config.gate["usage_check"] = False
        self.assertFalse(self.fleetwatch.pace_now(config, due)["holding"])
        os.unlink(self.uc.folder(config, "started.json"))
        self.assertFalse(self.fleetwatch.pace_now(self.config(), due)["holding"])

    # ---- review 1 of #61

    def test_an_unanswered_check_lifts_with_the_wait_as_long_as_the_spacing(self):
        due = self.a_hold()
        with mock.patch.object(self.uc, "spacing", lambda c: 0.5):       # check_minutes at its least, the wait longer
            self.fleetwatch.beat(self.config(), due, 60)
            begun = time.monotonic()
            self.assertFalse(self.fleetwatch.check_pass(self.config(), due)[1])
            after = due + time.monotonic() - begun + 0.01
            self.assertGreater(after - due, 0.5)
            self.assertFalse(self.fleetwatch.pace_now(self.config(), after)["holding"], "as the turn goes on")

    def test_a_check_that_fails_leaves_the_lift_to_the_clock(self):
        due = self.a_hold()
        for t in (due, due + MIN):
            with mock.patch.object(self.uc, "write_json", side_effect=OSError("disk full")):
                self.fleetwatch.beat(self.config(), t, 60)
                with self.subTest(t=t - due):
                    lines, wait = self.fleetwatch.check_pass(self.config(), t)
                    self.assertFalse(wait)
                    self.assertEqual(len(lines), 1 if t == due else 0, "not tried again within the spacing")
                    self.assertFalse(self.fleetwatch.pace_now(self.config(), t + 1)["holding"])

    def test_a_check_that_fails_is_on_health_where_it_can_be_written(self):
        due = self.a_hold()
        with mock.patch.object(self.uc, "ask", side_effect=ValueError("x")):
            self.tick(due)
        self.assertEqual(self.uc.state(self.config())["unanswered"]["why"], "it failed: ValueError")

    def test_a_gate_the_threshold_shut_waits_for_the_check_at_the_reset_for_every_reader(self):
        import theloop
        self.settings(pace=False)
        new = self.an_idle_reader_with_a_new_order()
        config, t = self.config(), NOW + 2 * MIN
        resets = t + 3600
        Pa.write_meter(config, 95, t, resets=resets)
        self.fleetwatch.beat(config, resets + 30, 60)
        self.assertTrue(self.fleetwatch.pace_now(config, resets + 30)["holding"])
        self.assertIsNotNone(theloop.pick_refused(config, "readers", new, now=resets + 30))
        self.fleetwatch.beat(config, resets + 360 * MIN, 60)       # the reset passed in a halt: review 4
        self.assertTrue(self.fleetwatch.pace_now(config, resets + 360 * MIN)["holding"], "until the watcher has checked")
        self.answers(1, resets + MIN, resets + WEEK)
        self.tick(resets + MIN)
        self.assertEqual(self.records()[-1]["kind"], "reset")
        self.assertFalse(self.fleetwatch.pace_now(config, resets + MIN + 5)["holding"])

    # ---- review 2 of #61

    def test_what_is_logged_and_recorded_of_an_unanswered_check_is_what_happens(self):
        due = self.a_hold()
        clock = iter([100.0, 100.04] + [100.04] * 50)            # 40 ms: rounded, no time at all
        with mock.patch.object(self.uc.time, "monotonic", lambda: next(clock)), \
                mock.patch.object(self.uc, "ask", lambda *a, **k: ("unanswered", "its session is not up", None)):
            self.tick(due)
        self.assertEqual([(r["held"], r["took"]) for r in self.records()], [(False, 0.0)])
        self.assertIn("the hold lifts on the stored reading", self.said[0])

    def test_the_watcher_s_beat_goes_on_while_a_check_waits(self):
        due, seen = self.a_hold(), []
        self.addCleanup(setattr, self.uc, "BEAT_SECONDS", self.uc.BEAT_SECONDS)
        self.uc.BEAT_SECONDS = 0.2
        with mock.patch.object(self.fleetwatch, "beat", lambda c, now, every: seen.append(now)):
            self.fleetwatch.check_pass(self.config(), due)
            self.assertTrue(seen and due < seen[0] <= seen[-1] < due + 5, seen)
            seen.clear()
            self.uc.check(self.config(), due + 60 * MIN, "owner", 0.01)
            self.assertEqual(seen, [], "the owner's command is not the watcher")

    def test_a_check_that_fails_at_its_end_lets_go_with_the_wait_as_long_as_the_spacing(self):
        due = self.a_hold()
        with mock.patch.object(self.uc, "spacing", lambda c: 0.5), \
                mock.patch.object(self.uc, "record", side_effect=UnicodeDecodeError("utf-8", b"", 0, 1, "x")):
            self.fleetwatch.beat(self.config(), due, 60)
            begun = time.monotonic()
            self.fleetwatch.check_pass(self.config(), due)
            after = due + time.monotonic() - begun + 0.01
            self.assertGreater(after - due, 0.5)
            self.assertFalse(self.fleetwatch.pace_now(self.config(), after)["holding"])

    def test_a_failed_check_at_the_reset_is_not_sent_again(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        with mock.patch.object(self.uc, "ask", side_effect=ValueError("x")) as asked:
            for k in (1, 15, 60):
                self.tick(t + 3600 + k * MIN)
        self.assertEqual(asked.call_count, 1)

    def test_records_that_do_not_read_are_left_behind(self):
        config = self.config()
        with open(self.uc.folder(config, "checks.jsonl"), "wb") as h:
            h.write(b'\xff\xfe\n{"t": 1}\n')
        self.uc.record(config, {"t": 2, "took": 0.123})
        self.assertEqual([r["t"] for r in self.uc.records(config)], [1, 2])

    def test_a_check_line_left_in_the_box_is_emptied_for_the_clear_and_is_no_kit_line_elsewhere(self):
        import typist
        self.assertFalse(typist.own(self.uc.LINE), "an agent's box: the owner's own words")
        box, keys = [self.uc.LINE], []

        def key(tmux, target, args):
            keys.append(args[-1])
            box[0] = "" if args[-1] in ("C-u", "Enter") else args[-1]
        with mock.patch.object(typist, "capture", lambda *a: ""), mock.patch.object(typist, "box", lambda text: box[0]), \
                mock.patch.object(typist, "typing", lambda *a: False), mock.patch.object(typist, "_keys", key):
            self.assertTrue(self.uc.type_line(self.config(), "/clear")[0])
        self.assertEqual(keys, ["C-u", "/clear", "Enter"])

    # ---- review 3 of #61

    def a_reading(self, used, now, **more):
        """The meter as v21.3 writes it: written now, with what it knows of the response."""
        Pa.write_meter(self.config(), used, now, resets=self.resets)
        path = self.config().at_root(self.config().gate["meter_file"])
        with open(path) as h:
            m = json.load(h)
        for w in [m] + list((m.get("limits") or {}).values()):
            w.update(more)
        with open(path, "w") as h:
            json.dump(m, h)

    def test_an_old_reading_drawn_again_each_minute_is_checked_and_not_said_to_be_just_read(self):
        due = self.a_hold()
        self.a_reading(40, due - 20, unproven=True)          # seen before the install, drawn by the new meter
        line = self.uc.week_line(self.config(), due)
        self.assertIn("40% used, read before ", line)
        self.answers(60, due, self.resets)
        self.tick(due)
        self.assertEqual(self.checks(), 1)
        self.assertTrue(self.fleetwatch.pace_now(self.config(), due + 3)["holding"])

    # ---- review 4 of #61

    def test_a_reset_whose_check_fails_lets_every_reader_go(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        t += 3600
        self.fleetwatch.beat(self.config(), t, 60)
        with mock.patch.object(self.uc, "write_json", side_effect=OSError("denied")):
            self.fleetwatch.check_pass(self.config(), t)
            for later in (1, 3600):
                self.fleetwatch.beat(self.config(), t + later, 60)
                self.assertFalse(self.fleetwatch.pace_now(self.config(), t + later)["holding"], later)
        got = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = sys.argv[2:]\nimport factory_config, fleetwatch\n"
                              "print(fleetwatch.pace_now(factory_config.load(sys.argv[1]), %r)['holding'])" % (t + 3600.0),
                              self.config().path, self.uc.BIN, os.path.join(self.uc.KIT, "hooks")],
                             capture_output=True, text=True)
        self.assertEqual(got.stdout, "False\n", got.stderr)

    def test_a_check_turned_off_in_the_file_leaves_nothing_on_health(self):
        config = self.config()
        self.uc.write_json(self.uc.folder(config, "state.json"), {"sent": 1, "unanswered": {"since": 1, "why": "x"}})
        config.gate["usage_check"] = False
        self.assertEqual(self.fleetwatch.check_pass(config, NOW), ([], False))
        self.assertEqual(self.uc.state(config), {"sent": 1})

    def test_records_written_at_once_are_all_kept(self):
        import threading
        config = self.config()
        many = [threading.Thread(target=self.uc.record, args=(config, {"t": i, "took": 0.0})) for i in range(24)]
        with mock.patch.object(threading, "excepthook", lambda a: None):
            for m in many:
                m.start()
            for m in many:
                m.join()
        self.assertEqual(sorted(r["t"] for r in self.uc.records(config)), list(range(24)))

    def test_a_folder_that_takes_no_locks_is_checked_all_the_same(self):
        import errno
        due = self.a_hold()
        self.answers(40, due, self.resets)
        with mock.patch.object(self.uc.fcntl, "flock", side_effect=OSError(errno.ENOLCK, "no locks")):
            got = self.uc.check(self.config(), due, "lift", pause=0.05)
            self.uc.record(self.config(), got)
        self.assertEqual((got["outcome"], self.records()[-1]["outcome"]), ("answered", "answered"))

    def test_a_session_that_could_not_be_started_waits_for_no_check(self):
        import shutil
        config = self.config()
        with mock.patch.object(shutil, "which", lambda n: None):
            self.assertTrue(self.uc.started(config))
            self.uc.start(config, lambda line: None)
        self.assertFalse(self.uc.started(config))

    # ---- review 5 of #61

    def test_a_reset_soon_after_a_check_waits_out_the_spacing_and_is_checked(self):
        for used, share in ((40, 0.2), (95, 0.9)):         # the pace's hold, and the threshold's
            for minutes in (10, 1440):
                with self.subTest(used=used, minutes=minutes), \
                        mock.patch.object(self.uc, "spacing", lambda c, m=minutes: m * 60.0):
                    t = NOW + 2 * MIN
                    resets = t + (1 - share) * WEEK
                    Pa.write_meter(self.config(), used, t, resets=resets)
                    self.tick(t)
                    self.uc.check(self.config(), resets - 5 * MIN, "owner", 0.01)      # nobody answers it
                    before = self.checks()
                    self.tick(resets + 5)
                    self.assertEqual(self.checks(), before, "two checks in ten minutes send one")
                    self.assertTrue(self.fleetwatch.pace_now(self.config(), resets + 5)["holding"])
                    self.answers(1, resets + 6 * MIN, resets + WEEK)
                    self.tick(resets + 6 * MIN)
                    self.assertEqual(self.checks(), before + 1)
                    self.assertFalse(self.fleetwatch.pace_now(self.config(), resets + 6 * MIN + 5)["holding"])
                    os.unlink(self.play_file)
                    os.unlink(self.uc.folder(self.config(), "state.json"))

    def test_the_owner_s_check_after_a_reset_is_the_reset_s(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        self.tick(t)
        self.uc.check(self.config(), t + 3601, "owner", 0.01)
        self.tick(t + 3600 + MIN)
        self.assertEqual(self.checks(), 1)
        self.assertFalse(self.fleetwatch.pace_now(self.config(), t + 3600 + 30 * MIN)["holding"])

    def test_the_reset_waits_for_its_check_while_the_pace_has_no_anchor_yet(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        self.fleetwatch._write_pace(self.config(), {"anchor_wanted": {"resets_at": t + 3600}})
        self.fleetwatch.beat(self.config(), t + 3601, 60)
        self.assertTrue(self.fleetwatch.pace_now(self.config(), t + 3601)["holding"])
        self.tick(t + 3601)
        self.assertEqual(self.checks(), 1)
        self.assertFalse(self.fleetwatch.pace_now(self.config(), t + 3600 + MIN)["holding"])

    # ---- review 6 of #61

    def test_an_idle_line_drawn_at_the_reset_without_the_week_hides_no_reset(self):
        for used, share in ((40, 0.2), (95, 0.9)):
            with self.subTest(used=used):
                t = NOW + 2 * MIN
                resets = t + (1 - share) * WEEK
                Pa.write_meter(self.config(), used, t, resets=resets)
                self.tick(t)
                path, ug = self.config().at_root(self.config().gate["meter_file"]), self.uc.gate_module()
                with open(path) as h:
                    old = ug.parse_meter(h.read())
                five = {"used_percentage": 3.0, "resets_at": resets + 3600, "observed_at": resets + 5}
                ug.write_meter(path, ug.merge(old, {"limits": {"five_hour": five}}, resets + 5))
                self.fleetwatch.beat(self.config(), resets + 10, 60)
                self.assertTrue(self.fleetwatch.pace_now(self.config(), resets + 10)["holding"])
                self.tick(resets + 10)
                self.assertEqual(self.records()[-1]["kind"], "reset")
                self.assertFalse(self.fleetwatch.pace_now(self.config(), resets + 60)["holding"])

    # ---- review 7 of #61

    def test_no_pass_runs_at_a_shut_gate_s_reset_while_its_check_waits_out_the_spacing(self):
        t = NOW + 2 * MIN
        for used, waits in ((95, True), (40, False)):         # a hold of the pace runs its passes, as every hold does
            with self.subTest(used=used):
                resets = t + (3600 if used > 90 else 0.8 * WEEK)
                Pa.write_meter(self.config(), used, t, resets=resets)
                self.tick(t)
                self.uc.write_json(self.uc.folder(self.config(), "state.json"), {"sent": resets - 60, "done": resets - 60})
                self.fleetwatch.beat(self.config(), resets + 5, 60)
                self.assertEqual(self.uc.due(self.config(), resets + 5), "soon")
                self.assertEqual(self.fleetwatch.check_pass(self.config(), resets + 5), ([], waits))

    def test_a_check_cut_off_counts_as_none(self):
        due = self.a_hold()
        with mock.patch.object(self.uc, "ask", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.uc.check(self.config(), due - 4 * MIN, "owner", 0.01)
        self.tick(due)
        self.assertEqual((self.checks(), self.records()[-1]["kind"]), (1, "lift"))

    def test_the_letter_of_another_limit_s_shut_names_no_week_that_is_over(self):
        t, wrote = NOW + 2 * MIN, []
        path, ug = self.config().at_root(self.config().gate["meter_file"]), self.uc.gate_module()
        for resets, named in ((t - 60, False), (t + 9000, True)):
            ug.write_meter(path, {"limits": {
                "seven_day": {"used_percentage": 95.0, "resets_at": resets, "observed_at": t - 9000},
                "five_hour": {"used_percentage": 99.0, "resets_at": t + 7200 + resets - t, "observed_at": t}}})
            with mock.patch.object(self.fleetwatch, "write_report", lambda *a, **k: wrote.append(a[4]) or True):
                self.assertTrue(self.fleetwatch.shut_letter(self.config(), t))
            self.assertEqual("then the week, at" in wrote[-1], named)

    def test_a_week_that_is_over_is_not_shown_as_this_one_s(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 3600)
        self.assertIn("95% used", self.uc.week_line(self.config(), t + 60))
        self.assertEqual(self.uc.week_line(self.config(), t + 3601), "the week: reset, no reading since")
        self.assertIsNone(self.uc.read_words(self.config(), t + 3601))

    # ---- review 8 of #61

    def test_an_answer_that_still_names_the_old_week_is_asked_for_once_more(self):
        for then, asked in (((1, WEEK), 2), ((95, 0), 2)):         # the new week comes, and one that never does
            with self.subTest(then=then):
                t = NOW + 2 * MIN
                resets = t + 3600
                Pa.write_meter(self.config(), 95, t, resets=resets)
                self.tick(t)
                before = self.checks()
                self.answers(95, resets + 5, resets)               # the service's week rolls a little late
                self.tick(resets + 5)
                self.assertTrue(self.fleetwatch.pace_now(self.config(), resets + 10)["holding"])
                self.assertTrue(self.said[0].endswith("the hold stays"), self.said)
                self.assertTrue(self.fleetwatch.check_pass(self.config(), resets + 70)[1], "no pass runs meanwhile")
                self.answers(then[0], resets + 12 * MIN, resets + then[1])
                self.tick(resets + 12 * MIN)
                self.fleetwatch.beat(self.config(), resets + 40 * MIN, 60)
                self.assertFalse(self.fleetwatch.pace_now(self.config(), resets + 40 * MIN)["holding"])
                self.tick(resets + 40 * MIN)
                self.assertEqual(self.checks() - before, asked)
                os.unlink(self.uc.folder(self.config(), "state.json"))

    def test_the_check_s_own_status_line_does_not_say_the_agents_are_drawn(self):
        self.uc.gate_module()
        import readings
        self.assertEqual(readings.CHECK, self.uc.NAME)
        meter = self.config().at_root(self.config().gate["meter_file"])
        readings.write(meter, {"builders": {"read_at": NOW - 5000}, CHECK: {"read_at": NOW - 5}})
        self.assertEqual(readings.last_drawn(meter, NOW), NOW - 5000)

    def test_a_threshold_the_gate_falls_back_from_is_the_gate_s_here_too(self):
        t = NOW + 2 * MIN
        Pa.write_meter(self.config(), 95, t, resets=t + 60)
        for written in ("87", 150):                    # the gate reads both as 87
            with self.subTest(threshold=written):
                config = self.config()
                config.gate["threshold"] = written
                self.assertTrue(self.uc.quiet(config, t + 61, "soon"))

    def test_a_check_left_hanging_holds_the_factory_no_longer_than_a_check_takes(self):
        due = self.a_hold()
        self.fleetwatch.beat(self.config(), due, 60)
        with self.uc.only_one(self.config()):                                # the owner's own, stopped with Ctrl-Z
            self.assertTrue(self.fleetwatch.check_pass(self.config(), due)[1], "it may still answer")
            old = time.time() - 90
            os.utime(self.uc.folder(self.config(), "lock"), (old, old))
            lines, wait = self.fleetwatch.check_pass(self.config(), due)
            self.assertFalse(wait)
            self.assertIn("the clock decides", lines[0][1])
            self.assertFalse(self.fleetwatch.pace_now(self.config(), due + 1)["holding"])
        self.assertIn("unanswered", self.uc.state(self.config()))

    def test_an_answer_stands_when_the_owner_stops_the_command_while_the_context_is_cleared(self):
        due = self.a_hold()
        self.uc.write_json(self.uc.folder(self.config(), "state.json"), {"unanswered": {"since": NOW, "why": "x"}})
        self.answers(40, due, self.resets)
        with mock.patch.object(self.uc, "clear", mock.Mock(side_effect=KeyboardInterrupt)):
            got = self.uc.check(self.config(), due, "owner", pause=0.05)
            self.assertEqual((got["outcome"], got["used"]), ("answered", 40))
            st = self.uc.state(self.config())
            self.assertEqual((st.get("unanswered"), st["dirty"], st["done"] >= due), (None, True, True))
            self.uc.write_json(self.uc.folder(self.config(), "state.json"), {})
            self.answers(41, due + 900, self.resets)
            with self.assertRaises(KeyboardInterrupt):          # the watcher's own is stopped
                self.uc.check(self.config(), due + 900, "lift", pause=0.05)
            self.assertTrue(self.uc.state(self.config())["done"])

    def test_a_line_typed_is_known_to_be_there_if_the_process_dies(self):
        due, seen = self.a_hold(), []
        real = self.uc.type_line

        def typed(config, text):
            got = real(config, text)
            seen.append(got)
            return got
        with mock.patch.object(self.uc, "type_line", typed), \
                mock.patch.object(self.uc, "fresh_answer", lambda c, b: seen.append(self.uc.state(c).get("dirty"))):
            self.uc.check(self.config(), due, "lift", pause=0.05)
        self.assertEqual((seen[0][0], seen[1]), (True, True))

    def test_a_dry_run_leaves_no_sign_of_a_watcher(self):
        fw = self.fleetwatch
        path = fw.log_path(self.config(), fw.LAST_PASS)
        with contextlib.suppress(OSError):
            os.unlink(path)
        with mock.patch.object(fw, "turn", lambda c, n: []), mock.patch.object(fw.lib(), "_CONFIG", self.config()), \
                mock.patch.object(fw.fresh(), "pass_once", lambda *a, **k: []), contextlib.redirect_stdout(io.StringIO()):
            fw.main(["--once", "--dry-run"])
        self.assertFalse(os.path.exists(path))

    def an_agent_answers(self, used, at):
        """Every read of the meter, once the check is sent, finds an agent's own response there."""
        real = self.uc.later_response

        def brought(config, sent):
            meter = config.at_root(config.gate["meter_file"])
            with open(meter) as h:
                if json.load(h).get("agent") != CHECK:
                    week = {"used_percentage": used, "resets_at": self.resets, "observed_at": at, "responded_at": at,
                            "agent": "builders"}
                    with open(meter, "w") as out:
                        json.dump(dict(week, limits={"seven_day": week}), out)
            return real(config, sent)
        return mock.patch.object(self.uc, "later_response", brought)

    def test_an_agent_s_response_decides_a_lift_and_is_no_answer_of_the_check(self):
        due = self.a_hold()
        state = self.uc.folder(self.config(), "state.json")
        self.uc.write_json(state, {"unanswered": {"since": NOW, "why": "x"}})
        with self.an_agent_answers(41, due + 1):
            got = self.uc.check(self.config(), due, "lift", pause=0.05)
            self.assertEqual((got["outcome"], got["used"], got["tokens"]), ("answered", 41, None))
            self.assertIn("unanswered", self.uc.state(self.config()), "the check itself is not answered yet")
            self.assertEqual(self.uc.check(self.config(), due, "owner", pause=0.05)["outcome"], "unanswered")
            self.uc.write_json(state, {"unanswered": {"since": NOW, "why": "x"}})
            self.answers(42, due + 2, self.resets)              # and its own is waited for: its tokens were spent
            got = self.uc.check(self.config(), due, "lift", pause=0.05)
        self.assertEqual((got["used"], got["tokens"]["output"]), (42, 4))
        self.assertNotIn("unanswered", self.uc.state(self.config()))

    def test_a_box_gone_before_a_word_was_typed_is_no_line_typed(self):
        import typist
        shown = iter(["", None])
        with mock.patch.object(typist, "box", lambda pane: next(shown, None)), \
                mock.patch.object(typist, "typing", lambda *a: False):
            self.assertFalse(self.uc.type_line(self.config(), self.uc.LINE)[0])
        self.assertEqual(self.sent(), [])

    def test_a_line_sent_whose_box_is_not_drawn_since_went_in(self):
        import typist
        with mock.patch.object(typist, "enter", lambda *a, **k: typist.UNREAD):       # its turn begins
            self.assertTrue(self.uc.type_line(self.config(), self.uc.LINE)[0])

    def test_a_line_typed_whose_enter_was_never_sent_gets_it_and_is_typed_once(self):
        import typist
        real, first = typist.enter, []

        def enter(tmux, target, text, *a, **k):        # the box out of sight just after each line is typed
            if text not in first:
                first.append(text)
                return typist.UNREAD
            return real(tmux, target, text, *a, **k)
        due = self.a_hold()
        self.answers(40, due, self.resets)
        def box(pane, drawn=typist.box):               # the stand-in's box is empty: what is typed there is shown here
            try:
                with open(self.play_file + ".typed") as h:
                    return h.read()
            except OSError:
                return drawn(pane)
        with mock.patch.object(typist, "enter", enter), mock.patch.object(typist, "box", box), \
                mock.patch.object(self.uc, "CLEAR_SECONDS", 10):
            self.tick(due)
        self.assertEqual((self.records()[-1]["outcome"], self.sent()), ("answered", [self.uc.LINE, "/clear"]))
        self.assertNotIn("dirty", self.uc.state(self.config()))

    # ---- on v21.4's files: the status file, the watcher's lines, the times a person can read

    def test_the_status_file_says_an_unanswered_check_and_no_week_that_is_over(self):
        import statusfile
        t = self.a_hold()
        self.tick(t)
        self.assertIn("unanswered", self.uc.state(self.config()))
        with mock.patch.object(statusfile, "installed_cli", lambda: None):
            doc = statusfile.build(self.config(), t + 5, lanes={}, running=lambda stem: True)
            self.assertEqual([x["text"][:32] for x in doc["red"] if x["kind"] == "check"],
                             ["the usage check got no answer at"])
            self.assertEqual(doc["line"].split()[0], "RED")
            self.assertEqual(doc["meter"]["used"], 40)
            over = statusfile.build(self.config(), self.resets + 5, lanes={}, running=lambda stem: True)
        self.assertIsNone(over["meter"]["used"])
        self.assertIn("| meter ?% (", over["line"])

    def test_the_watcher_s_line_of_a_check_is_in_its_day_s_file_and_a_check_s_record_says_its_local_time(self):
        class Enough(BaseException):
            pass
        kept = []

        def stop(_):
            raise Enough
        fw = self.fleetwatch
        with mock.patch.object(fw, "check_pass", lambda c, n: ([("*", "the week 40%, read by a check")], True)), \
                mock.patch.object(fw, "monitor_pass", lambda *a: []), mock.patch.object(fw, "repair_pass", lambda *a, **k: []), \
                mock.patch.object(fw, "status_written", lambda *a: None), \
                mock.patch.object(fw, "keep_line", lambda c, n, line: kept.append(line)), \
                mock.patch.object(fw.lib(), "_CONFIG", self.config()), mock.patch.object(fw.time, "sleep", stop), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(Enough):
                fw.main([])
        self.assertTrue([x for x in kept if x.endswith("usage *              the week 40%, read by a check")], kept)
        self.uc.record(self.config(), {"t": NOW, "took": 1.0})
        self.assertEqual(self.records()[-1]["at"], __import__("localtime").stamp(NOW, self.config().timezone))

    def test_a_check_that_fails_is_one_of_the_passes_that_say_so(self):
        fw = self.fleetwatch
        self.addCleanup(fw.FAILING.clear)
        with mock.patch.object(self.uc, "before_lift", side_effect=OSError):
            fw.check_pass(self.config(), NOW)
        self.assertEqual(fw.FAILING, {"check": "OSError"})
        fw.check_pass(self.config(), NOW)
        self.assertEqual(fw.FAILING, {})

    def test_a_pass_once_writes_the_status_file_however_the_check_ends_it(self):
        wrote, back, fw = [], [], self.fleetwatch
        for ends in (([], True), ([("*", "over")], False)):
            shut = iter([False, True])
            with mock.patch.object(fw, "check_pass", lambda c, n: ends), \
                    mock.patch.object(fw, "gate_is_shut", lambda c, n: next(shut)), \
                    mock.patch.object(fw, "status_written", lambda c, n: wrote.append(ends)), \
                    mock.patch.object(fw, "offers_back", lambda c, now: back.append(NOW)), \
                    mock.patch.object(fw.lib(), "_CONFIG", self.config()), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(fw.main(["--once"]), 0)
        self.assertEqual((len(wrote), back), (2, [NOW]), "a gate the check shut takes the offers back, as any")

    def test_the_watcher_asks_before_its_first_pass(self):
        ran = []
        with mock.patch.object(self.fleetwatch, "check_pass", lambda c, n: (ran.append("check"), ([], False))[1]), \
                mock.patch.object(self.fleetwatch, "turn", lambda c, n: ran.append("turn") or []), \
                mock.patch.object(self.fleetwatch.fresh(), "pass_once", lambda *a, **k: ran.append("fresh") or []), \
                mock.patch.object(self.fleetwatch.lib(), "_CONFIG", self.config()), \
                contextlib.redirect_stdout(io.StringIO()):
            self.fleetwatch.main(["--once"])
        self.assertEqual(ran, ["check", "fresh", "turn"])


class TheSession(Checks):
    def test_after_twenty_checks_its_context_is_that_of_the_first(self):
        sizes = []
        for k in range(20):
            self.answers(10, NOW + k, NOW + WEEK)
            self.loop_up()
            sizes.append(sum(self.uc.check(self.config(), NOW + k, "owner", 0.01)["tokens"].values()))
        self.assertEqual(set(sizes), {704})

    def test_a_context_that_would_not_clear_is_cleared_before_the_next_check(self):
        self.loop_up()
        self.answers(10, NOW, NOW + WEEK, no_clear=True)
        self.assertEqual(self.uc.check(self.config(), NOW, "owner", 0.01)["outcome"], "answered")
        got = self.uc.check(self.config(), NOW + 1, "owner", 0.01)
        self.assertEqual((got["outcome"], got["why"]), ("unanswered", "its context could not be cleared"))
        self.answers(10, NOW, NOW + WEEK)
        self.assertEqual(sum(self.uc.check(self.config(), NOW + 1, "owner", 0.01)["tokens"].values()), 704)

    def test_a_check_turned_off_leaves_nothing_unanswered(self):
        config = self.config()
        self.uc.write_json(self.uc.folder(config, "state.json"), {"sent": 1, "unanswered": {"since": 1, "why": "x"}})
        with mock.patch.dict(config.gate, usage_check=False):
            self.uc.start(config, lambda line: None)
        self.assertEqual(self.uc.state(config), {"sent": 1})
        self.assertFalse(self.uc.started(config))

    def loop_up(self):
        with open(self.tmux_up, "w") as h:
            h.write(self.config().session(CHECK) + "\n")

    def test_it_is_no_agent_of_the_factory(self):
        config = self.config()
        import places
        import re
        self.assertNotIn(CHECK, config.agents)
        self.assertIsNone(re.fullmatch(config.naming["stem_pattern"], CHECK), "no agent can ever have its name")
        due = self.a_hold()
        self.answers(40, due, self.resets)
        self.tick(due)
        self.tick(due + 2 * MIN)
        tools = config.at_root(config.layout["tools_dir"])
        for folder, _, names in os.walk(self.root):
            if folder.startswith(self.uc.folder(config)):
                continue
            self.assertNotIn(CHECK, names + [os.path.basename(folder)])
            for name in names:                       # the board, the mail, the capacity record, the loop's state
                path = os.path.join(folder, name)
                if folder.startswith((tools, self.vault, config.correspondence)) and path != config.at_root(
                        config.gate["meter_file"]):
                    with open(path, errors="replace") as h:
                        self.assertNotIn(CHECK, h.read(), path)
        self.assertNotIn(CHECK, places.status_line(config))

    def test_up_starts_it_small_and_down_ends_it(self):
        import shutil
        config = self.config()
        os.unlink(self.uc.folder(config, "started.json"))
        said = []
        with mock.patch.object(shutil, "which", lambda n: "/opt/bin/claude"):
            self.uc.start(config, said.append)
            self.uc.start(config, said.append)
        self.assertEqual([s[:1] for s in said], ["+", "="])
        self.assertTrue(self.uc.started(config))
        with open(self.tmux_log) as h:
            line = [a for a in map(json.loads, h) if a[0] == "new-session"][-1][-1]
        for part in ("FACTORY_AGENT=usage-check", "--model haiku", "--tools ''", "--setting-sources ''",
                     "--strict-mcp-config"):
            self.assertIn(part, line)
        self.uc.stop(config, said.append)
        self.assertFalse(self.uc.started(config))

    def test_it_starts_in_the_owner_s_own_shell_as_an_agent_does(self):
        self.up.discard(CHECK)
        with open(self.tmux_up, "w") as h:
            h.write("")
        home, fake = os.path.join(self.root, "home"), os.path.join(self.root, "cli")
        for d in (home, fake):
            os.makedirs(d)
        with open(os.path.join(home, ".bash_profile"), "w") as h:       # what a session's shell reads
            h.write("export HTTPS_PROXY=http://proxy.example:1 PATH=/usr/bin:/bin\n")
        with open(os.path.join(fake, "claude"), "w") as h:
            h.write('#!/bin/sh\necho "$HTTPS_PROXY|$FACTORY_AGENT|$1 $2|$PATH"\n')
        os.chmod(os.path.join(fake, "claude"), 0o755)
        path = fake + os.pathsep + os.environ["PATH"]
        with mock.patch.dict(os.environ, PATH=path, SHELL="/bin/bash"):
            self.uc.start(self.config(), lambda _: None)
        with open(self.tmux_log) as h:
            made = [a for a in map(json.loads, h) if a[0] == "new-session"][-1]
        run = made[made.index("-c") + 2:]              # tmux runs several words as they are; one, by the owner's shell
        self.assertEqual(run[:4], ["/bin/bash", "-l", "-i", "-c"])
        out = subprocess.run(run, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
                             env={"HOME": home, "PATH": "/usr/bin:/bin"}).stdout
        self.assertEqual(out.strip(), "http://proxy.example:1|usage-check|-n %s|%s" % (self.config().session(CHECK), path))

    def test_up_starts_it_again_on_a_changed_model(self):
        import shutil
        config, said = self.config(), []
        with mock.patch.object(shutil, "which", lambda n: "/opt/bin/claude"):
            os.unlink(self.uc.folder(config, "started.json"))
            self.uc.start(config, said.append)
            config.gate["check_model"] = "sonnet"
            self.uc.start(config, said.append)
            self.uc.start(config, said.append)
        self.assertEqual([s[:1] for s in said], ["+", "x", "+", "="])
        with open(self.tmux_log) as h:
            line = [a for a in map(json.loads, h) if a[0] == "new-session"][-1][-1]
        self.assertIn("--model sonnet", line)

    def test_the_settings_are_refused_out_of_range(self):
        import factory_config
        for bad in ({"usage_check": "yes"}, {"check_wait_seconds": 0}, {"check_minutes": -1}, {"check_model": "a b; c"}):
            with self.subTest(bad=bad), self.assertRaises(factory_config.ConfigError):
                config = self.config()
                config.gate.update(bad)
                config.check_gate()


class TheOwnersCommand(Checks):
    def usage(self, *argv):
        with open(self.tmux_up, "w") as h:
            h.write(self.config().session(CHECK) + "\n")
        import fleetlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(fleetlib, "_CONFIG", None), mock.patch.dict(os.environ, FACTORY_TOML=self.config().path):
            self.uc.usage_body(list(argv or ["check"]), None)
        return out.getvalue()

    def test_it_prints_the_reading_its_age_and_its_cost(self):
        import time
        self.answers(34, time.time(), time.time() + WEEK)
        got = self.usage()
        self.assertRegex(got, r"the week: 34% used, read .* \(\d+ s ago\) by a check")
        self.assertIn("700 tokens read, 4 written", got)
        self.assertEqual(self.records()[-1]["kind"], "owner")

    def test_none_that_came_fails_and_a_halt_refuses(self):
        import fleetlib
        import halt
        with self.assertRaises(fleetlib.Failed):
            self.usage()
        with self.assertRaises(fleetlib.Refused):
            self.usage("now")
        halt.write(self.config(), {"since": "2027-01-01T00:00:00Z", "why": None, "now": False})
        before = self.checks()
        with self.assertRaises(fleetlib.Refused):
            self.usage()
        self.assertEqual(self.checks(), before)


class TheStatusLine(unittest.TestCase):
    def test_a_document_of_the_cli_is_kept_and_a_broken_one_says_nothing(self):
        import tempfile
        script = os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "usage_gate", "check_statusline.py")
        with tempfile.TemporaryDirectory() as root:
            toml = os.path.join(root, "factory.toml")
            with open(toml, "w") as h:
                h.write('[project]\nname = "Toy"\nroot = "."\n[owner]\nname = "Boss"\n[layout]\nvault = "vault"\n')
            os.makedirs(os.path.join(root, "_tools", "usage", "check"))
            doc = {"session_id": "abc", "model": {"id": "m"}, "cost": {"total_api_duration_ms": 13},
                   "context_window": {"current_usage": {"input_tokens": 700, "output_tokens": 4,
                                                        "cache_creation_input_tokens": 1, "cache_read_input_tokens": 2}},
                   "rate_limits": {"seven_day": {"used_percentage": 41, "resets_at": 4102444800}}}
            for text in (json.dumps(doc), "{broken"):
                r = subprocess.run([sys.executable, script, "--config", toml], input=text, capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stderr), (0, ""))
            with open(os.path.join(root, "_tools", "usage", "check", "last.json")) as h:
                got = json.load(h)
            self.assertEqual((got["session"], got["api_ms"], got["used"]), ("abc", 13, 41))
            self.assertEqual(got["tokens"], {"input": 700, "output": 4, "cache_read": 2, "cache_write": 1})
            with open(os.path.join(root, "_tools", "usage", "meter.json")) as h:
                self.assertEqual(json.load(h)["used_percentage"], 41)


if __name__ == "__main__":
    unittest.main()
