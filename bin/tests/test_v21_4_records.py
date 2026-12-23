#!/usr/bin/env python3
"""v21.4: the watcher's lines in a file (K5); a poke's outcome, and no idle clear over an unread letter (K6); the
retired mailbox's warning once a day (K7).

    python3 -m unittest discover -s bin/tests -p 'test_v21_4_records.py'
"""
import contextlib
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v20_2_retired as R  # noqa: E402
import watched as Wd  # noqa: E402

NOW, MIN, DAY = Wd.NOW, Wd.MIN, 86400.0


class UnreadLetter(Wd.Watched):
    """The first factory's day: a poke woke an agent, which registered idle with the letter unread and was cleared."""
    NAME = "2026-12-22-readers-which-parser.md"

    def setUp(self):
        super().setUp()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.turn(NOW - 10 * MIN)
        self.turn(NOW - 8 * MIN)
        self.before = len(self.clears())

    def letter(self, name=NAME, sender="readers", ask="awareness, no action", box="builders", at=NOW):
        path = os.path.join(self.root, "mail", box, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("**From:** %s\n**To:** builders\n**Asking for:** %s\n\nThe parser.\n" % (sender, ask))
        os.utime(path, (at, at))

    def read(self, name=NAME, at="2027-01-15T08:01:00Z", agent="builders"):
        path = self.fleetwatch.log_path(self.config(), self.fleetwatch.READS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as h:
            h.write(json.dumps({"agent": agent, "letter": name, "first_read": at}) + "\n")

    def poke(self, now=NOW, stem="builders"):
        import fleetagent
        with open(self.tmux_up, "w") as h:
            h.write("\n".join(self.config().session(s) for s in sorted(self.up)) + "\n")
        return fleetagent.poke(self.config(), stem, None, "mail/builders/" + self.NAME, now=now)

    def a_turn(self, ended, stem="builders"):
        import drain_settings
        path = os.path.join(drain_settings.state_dir(self.config().drain["state_dir"]), stem + ".turn-ended")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "a").close()
        os.utime(path, (ended, ended))

    def idles(self, now):
        self.board.idle(self.vault, "builders", "builders", now)

    def cleared(self):
        return len(self.clears()) - self.before

    def followed(self):
        return [e for e in self.fleetwatch.read_log(self.config()) if e.get("kind") == "followed"]

    def test_the_day_s_case(self):
        self.letter()
        self.assertIn("poked", self.poke())
        self.a_turn(NOW + 2 * MIN)
        self.idles(NOW + 2 * MIN)
        got = self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cleared(), 0, "the letter has not been read")
        said = [o for s, o in got["loop"] if s == "builders" and "unread" in o]
        self.assertEqual(len(said), 1, got["loop"])
        self.assertIn(self.NAME, said[0])
        self.turn(NOW + 31 * MIN)
        e, = self.followed()
        self.assertEqual((e["agent"], e["poked"], e["turn"], e["letters_before"], e["letters_after"], e["cleared"]),
                         ("builders", NOW, True, 1, 1, None))

    def test_read_it_is_cleared_and_the_poke_says_so(self):
        self.letter()
        self.poke()
        self.read()
        self.a_turn(NOW + 2 * MIN)
        self.idles(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cleared(), 1)
        e, = self.followed()
        self.assertEqual((e["turn"], e["cleared"], e["cleared_at"]), (True, "idle after housekeeping", NOW + 3 * MIN))
        self.turn(NOW + 40 * MIN)
        self.assertEqual(len(self.followed()), 1, "said once")

    def test_what_is_no_letter_to_it_holds_no_clear(self):
        self.letter("README.md")
        self.letter("2026-12-22-builders-a-draft.md", sender="builders")
        self.read("2026-12-22-readers-which-parser.md", agent="readers")
        self.idles(NOW)
        self.turn(NOW + MIN)
        self.assertEqual(self.cleared(), 1)

    def test_another_agents_read_is_not_its_own(self):
        self.letter()
        self.read(agent="readers")
        self.idles(NOW)
        self.turn(NOW + MIN)
        self.assertEqual(self.cleared(), 0)

    def test_a_letter_that_comes_while_the_clear_is_owed_holds_it(self):
        self.idles(NOW)
        self.lane("builders", state="working", last_call=NOW)
        self.turn(NOW + MIN)
        self.letter(at=NOW + MIN)
        self.lane("builders", state="idle", last_call=NOW)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cleared(), 0)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.cleared(), 0)

    def test_once_it_has_read_it_the_clear_comes(self):
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cleared(), 0)
        self.read()
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.cleared(), 1)
        self.turn(NOW + 7 * MIN)
        self.assertEqual(self.cleared(), 1, "once")

    def test_filed_unread_it_holds_nothing(self):
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        os.remove(os.path.join(self.root, "mail", "builders", self.NAME))
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cleared(), 1)

    def test_a_clear_owed_once_the_letter_is_read_lands_on_no_order(self):
        """The agent is told an order while its clear is owed: the pick is refused until the clear, then told again."""
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        order = self.run_board("add", "order", "clock-t2", "builders", where="planner").stdout.split()[0]
        self.board.settle(self.vault, NOW + 2 * MIN)
        self.read()
        self.lane("builders", state="working", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)                    # read, its turn still runs
        self.assertEqual(self.run_board("pick", order, where="builders").returncode, 2)
        self.lane("builders", state="idle", last_call=NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.cleared(), 1)
        self.turn(NOW + 7 * MIN)
        self.assertIn("factory board jobs builders", self.typed_to("builders")[-1], "told its list again, clean")

    def test_a_clear_held_for_an_hour_is_named_on_health_until_the_letter_is_read(self):
        import floor

        def held():
            floor.clear_findings(self.config())
            return [f for f in floor.findings(self.config()) if floor.finding_kind(f) == "clear held"]
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(held(), [])
        self.turn(NOW + 62 * MIN)
        f, = held()
        self.assertIn(self.NAME, f["what"])
        self.assertNotIn("clear held", floor.RED_FINDINGS)
        self.read()
        self.turn(NOW + 64 * MIN)
        self.assertEqual((held(), self.cleared()), ([], 1))

    def test_a_letter_about_closed_work_holds_nothing(self):
        import mailclosed
        self.addCleanup(setattr, mailclosed, "closed", mailclosed.closed)
        mailclosed.closed = lambda *a: "clock-t2 done"
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        self.assertEqual(self.cleared(), 1)

    def test_at_work_again_before_it_is_read_there_is_no_clear(self):
        self.letter()
        self.idles(NOW)
        self.turn(NOW + MIN)
        r = self.run_board("add", "order", "clock-t2", "builders", where="planner")
        self.board.settle(self.vault, NOW + 2 * MIN)
        self.assertEqual(self.run_board("pick", r.stdout.split()[0], where="builders").returncode, 0)
        before = self.cleared()
        self.read()
        self.turn(NOW + 5 * MIN)
        self.turn(NOW + 7 * MIN)
        self.assertEqual(self.cleared(), before)

    def test_an_idle_clear_owed_in_other_words_is_held_too(self):
        import theloop
        self.letter()
        st = theloop.read_state(self.config())
        st.setdefault("clears_owed", {})["builders"] = {"why": theloop.IDLE_CLEAR + ", in the session now seen",
                                                        "line": True, "since": NOW}
        theloop.write_state(self.config(), st)
        self.turn(NOW + MIN)
        self.assertEqual(self.cleared(), 0)

    def test_a_clear_typed_after_a_poke_in_the_same_pass_is_seen_to_follow_it(self):
        import theloop
        import time
        now = time.time()
        theloop.record_clear(self.config(), "builders", "cleared", "wo ended", now - 6, typed=now)
        self.assertEqual(self.fleetwatch._cleared_since(self.config(), "builders", now - 3)["why"], "wo ended")

    def test_a_turn_after_the_clear_is_not_the_pokes(self):
        """Review 3: the clear's own start line begins a turn."""
        import theloop
        self.letter()
        self.poke()
        theloop.record_clear(self.config(), "builders", "cleared", "its commits landed", NOW + 2 * MIN)
        self.fleetwatch.pokes_followed(self.config(), NOW + 4 * MIN, {"builders": {"last_call": NOW + 3 * MIN}})
        e, = self.followed()
        self.assertEqual((e["turn"], e["cleared"]), (None, "its commits landed"), "it cannot be told")

    def test_a_turn_that_ends_while_the_poke_is_being_sent_is_the_pokes(self):
        """Review 3: the sender may wait for the turn it started to end; the poke is as old as its sending."""
        import time
        import typist
        self.letter()
        self.addCleanup(setattr, typist, "send", typist.send)

        def send(*a, **k):
            self.a_turn(time.time())
            time.sleep(0.05)
            return typist.SUBMITTED, ""
        typist.send = send
        at = time.time()
        self.poke(now=None)
        self.fleetwatch.pokes_followed(self.config(), at + 40 * MIN, {})
        e, = self.followed()
        self.assertIs(e["turn"], True)

    def test_a_poke_nothing_followed_says_no_turn(self):
        self.letter()
        self.poke()
        self.lane("builders", state="idle", last_call=NOW - 20 * MIN)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(self.followed(), [], "not yet")
        self.turn(NOW + 31 * MIN)
        e, = self.followed()
        self.assertEqual((e["turn"], e["letters_after"], e["cleared"]), (False, 1, None))

    def test_a_poke_that_did_not_go_in_is_no_record(self):
        self.up.discard("builders")
        self.assertIn("poke owed", self.poke())
        self.assertEqual([e for e in self.fleetwatch.read_log(self.config()) if e.get("kind") == "poked"], [])


class Retired(R.Retired):
    def lines(self, now):
        import floor
        return [o for what, o in floor.retired_pass(self.config(), now) if what == "conductor"]

    def test_the_warning_is_printed_once_a_day(self):
        said = [self.lines(R.NOW + m * 60)[0].startswith("not:") for m in (0, 2, 4)]
        self.assertEqual(said, [False, True, True])
        self.assertEqual(len(self.found()), 1, "Health keeps it")
        self.assertFalse(self.lines(R.NOW + DAY)[0].startswith("not:"))
        self.assertTrue(self.lines(R.NOW + DAY + 60)[0].startswith("not:"))


class TheLines(W.Watch):
    def turns(self, times, passes, fail=None):
        """The loop's own turns at `times`; `passes`: what turn() yields each."""
        import fleetfresh
        import fleetwatch as F
        names = ("lib", "gate_is_shut", "monitor_pass", "repair_pass", "turn", "beat", "mark_loop_started")
        saved = {k: getattr(F, k) for k in names}
        keep = (fleetfresh.pass_once, F.time)
        self.addCleanup(lambda: ([setattr(F, k, v) for k, v in saved.items()],
                                 setattr(fleetfresh, "pass_once", keep[0]), setattr(F, "time", keep[1])))
        config = self.config()
        left = list(times)

        class Clock:
            def __getattr__(self, name):
                return getattr(keep[1], name)

            def time(self):
                return left[0]

            def sleep(self, _):
                left.pop(0)
                if not left:
                    raise KeyboardInterrupt
        F.time = Clock()
        F.lib = lambda: type("L", (), {"config": staticmethod(lambda: config),
                                       "fresh_config": staticmethod(lambda: (config, None)),     # v21.5
                                       "letter_date": staticmethod(__import__("fleetlib").letter_date)})
        F.gate_is_shut = lambda c, now=None: False
        F.monitor_pass = lambda c, now: [("monitor", "restarted"), ("monitor", "not: up")]
        F.repair_pass = lambda c, now: []
        fleetfresh.pass_once = lambda c, now, **kw: []

        def turn(c, now):
            if fail:
                raise fail
            return iter(passes)
        F.turn = turn
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with self.assertRaises(KeyboardInterrupt):
                F.main(["--every", "0"])
        return out.getvalue(), err.getvalue()

    def folder(self):
        import fleetwatch
        return os.path.dirname(fleetwatch.log_path(self.config()))

    def files(self):
        return sorted(n for n in os.listdir(self.folder()) if n.startswith("lines-"))

    def test_what_it_prints_is_in_the_day_s_file(self):
        out, _ = self.turns([NOW], [("mail", [("keeper", "poked: 1 unread letter: x"), ("readers", "not: busy")])])
        name, = self.files()
        with open(os.path.join(self.folder(), name)) as h:
            self.assertEqual(h.read(), out)
        self.assertIn("poked: 1 unread letter: x", out)
        self.assertNotIn("not:", out)

    def test_a_pass_that_fails_is_told_to_the_status_file_until_one_runs_through(self):
        import fleetwatch
        told = []
        self.addCleanup(setattr, fleetwatch, "status_written", fleetwatch.status_written)
        fleetwatch.status_written = lambda c, now, failed=None: told.append(failed)
        self.turns([NOW], [], fail=ValueError("x"))
        self.turns([NOW], [])
        self.assertEqual(told, ["ValueError", None])

    def test_a_pass_that_fails_is_in_it_too(self):
        _, err = self.turns([NOW], [], fail=ValueError("a letter's words"))
        with open(os.path.join(self.folder(), self.files()[0])) as h:
            text = h.read()
        self.assertIn("watch: a pass failed: ValueError", text)
        self.assertIn("watch: a pass failed: ValueError", err)
        self.assertNotIn("a letter's words", text)

    def test_one_a_day_kept_fourteen_days(self):
        os.makedirs(self.folder(), exist_ok=True)
        for name in ("lines-2026-01-01.log", "lines-notes.log"):
            with open(os.path.join(self.folder(), name), "w") as h:
                h.write("old\n")
        self.turns([NOW + d * DAY for d in range(17)], [])
        got = self.files()
        self.assertNotIn("lines-2026-01-01.log", got)
        self.assertIn("lines-notes.log", got, "only the files it wrote")
        self.assertEqual(len(got), 14 + 1)

    def test_a_file_it_cannot_write_stops_nothing(self):
        import fleetwatch
        os.makedirs(self.folder(), exist_ok=True)
        os.mkdir(os.path.join(self.folder(), fleetwatch.lines_name(self.config(), NOW)))
        out, _ = self.turns([NOW], [("mail", [("keeper", "poked: x")])])
        self.assertIn("poked: x", out)


if __name__ == "__main__":
    unittest.main()
