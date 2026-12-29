#!/usr/bin/env python3
"""v2.0.0 (part 5, K1): the owner's tracker is a setting. What the factory wants on it goes up once and comes down, through
a day with the tracker down, an answer that takes too long and a post whose reply is lost; the key stays the owner's; nothing
secret leaves; with no tracker the notices go to the owner's mailbox.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_tracker.py'
"""
import contextlib
import glob
import importlib.util
import http.client
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]

import factory_config  # noqa: E402
import fleetlib  # noqa: E402
import fleetwatch  # noqa: E402
import outgoing  # noqa: E402
import tracker  # noqa: E402
import trackermcp  # noqa: E402
import trackers  # noqa: E402

CONFIG = """[project]
name = "Toyworks"
root = "{root}"
timezone = "UTC"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.builders]
type = "trade"
"""
NOW = 1800000000.0
MIN, HOUR = 60, 3600


PASS = ("import sys; sys.path[:0] = [%r]; import fleetlib; fleetlib.claude_ancestor = lambda *a, **k: None; "
        "import tracker; sys.exit(tracker.main(['pass']))")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="tracker-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.toml = os.path.join(self.tmp, "factory.toml")
        os.makedirs(os.path.join(self.tmp, "mail", "owner"))
        patch = mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("CLAUDECODE", None)        # these run below a session too: the pass's own refusal has its tests
        for patch in (mock.patch.object(fleetlib, "claude_ancestor", lambda *a, **k: None),
                      mock.patch.object(tracker, "PASS", [sys.executable, "-c", PASS % BIN], create=True)):
            patch.start()
            self.addCleanup(patch.stop)
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.config = self.settings()
        self.put_key(self.config)

    def put_key(self, config, key=trackers.KEY):
        tracker.put_key(config, key)

    def settings(self, find="", more="", rest="", tables=None):
        if tables is None:
            tables = trackers.SETTINGS.format(port=self.far.port, find=find, more=more)
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.tmp) + tables + rest)
        self.config = factory_config.load(self.toml)
        return self.config

    def ask(self, key="q1", title="Which paint?", text="It holds up the shelf. Answer on the board.", now=NOW):
        tracker.want_notice(self.config, key, title, text, now)

    def letters(self):
        out = []
        for p in sorted(glob.glob(os.path.join(self.tmp, "mail", "owner", "*.md"))):
            with open(p) as h:
                out.append(h.read())
        return out

    def pass_(self, now=NOW):
        return tracker.flush(self.config, now)

    def cards(self, key, up=False):
        return [c for c in (tracker._entry(self.config, key) or {}).get("cards") or () if c.get("up") or not up]

    def health(self):
        return tracker.health_at(tracker.posts_path(self.config))


class UpAndDown(Base):
    def test_a_notice_goes_up_once_and_comes_down(self):
        self.ask()
        self.pass_()
        self.pass_(NOW + HOUR)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Which paint?"])
        self.assertRegex(self.far.tasks[0]["notes"], r"ref \w{12}$")
        self.assertEqual(self.far.tasks[0]["labels"], ["factory"])
        tracker.settled(self.config, "q1", NOW + HOUR)
        self.pass_(NOW + HOUR)
        self.assertEqual(self.far.open_tasks(), [])
        self.assertEqual(self.far.tasks[0]["said"], "settled")
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual([c[0] for c in self.far.calls], ["add_task", "finish_task"])
        self.assertEqual(self.letters(), [])
        self.assertEqual(self.health()["tone"], "green")

    def test_a_changed_one_takes_the_old_one_s_place(self):
        self.ask()
        self.pass_()
        self.ask(text="Now it holds up two shelves.", now=NOW + 5 * HOUR)
        self.pass_(NOW + 5 * HOUR)
        self.assertEqual(len(self.far.open_tasks()), 1)
        self.assertIn("two shelves", self.far.open_tasks()[0]["notes"])
        self.assertEqual(self.letters(), [])

    def test_one_settled_before_it_is_up_never_goes_up(self):
        self.ask()
        tracker.settled(self.config, "q1", NOW)
        self.pass_()
        self.assertEqual(self.far.calls, [])

    def test_one_settled_while_it_is_on_its_way_comes_down(self):
        run, me = self.far.run, self

        def slow(name, a):
            if name == "add_task":
                tracker.settled(me.config, "q1", NOW)
            return run(name, a)
        self.far.run = slow
        self.ask()
        self.pass_()
        self.pass_(NOW + 1)
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(self.far.open_tasks(), [])

    def test_one_asked_again_after_it_came_down_goes_up_again(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.ask(now=NOW + 1)                       # wanted again before the pass
        self.pass_(NOW + 1)
        self.assertEqual(len(self.far.tasks), 1)

    def test_a_line_of_progress_goes_up_once_a_key(self):
        for _ in range(2):
            tracker.want_progress(self.config, "day-2027-01-15", "Two orders finished.", NOW)
            self.pass_()
        self.assertEqual(self.far.lines, ["Two orders finished."])

    def test_a_newer_line_takes_the_place_of_one_waiting(self):
        tracker.want_progress(self.config, "day-1", "One.", NOW)
        tracker.want_progress(self.config, "day-2", "Two.", NOW + 1)
        self.pass_(NOW + 2)
        self.assertEqual(self.far.lines, ["Two."])

    def test_an_older_server_and_an_event_stream(self):
        for legacy, stream in ((True, False), (True, True), (False, True)):
            with self.subTest(legacy=legacy, stream=stream):
                self.far.legacy, self.far.stream = legacy, stream
                self.ask(key="k-%s-%s" % (legacy, stream), title="T %s %s é" % (legacy, stream))
                self.pass_()
                self.assertEqual(self.far.tasks[-1]["title"], "T %s %s é" % (legacy, stream))
        self.assertEqual(len(self.far.tasks), 3)

    def test_an_argument_wanted_in_a_header_too(self):
        self.far.mirror = True
        self.ask(title="Té")
        self.pass_()
        self.assertEqual([t["title"] for t in self.far.tasks], ["Té"])

    def test_the_factory_names_itself_to_nobody(self):
        self.ask()
        self.pass_()
        self.assertNotIn("Toyworks", json.dumps(self.far.asked))


class ItsBadDays(Base):
    def test_down_for_a_day(self):
        self.ask()
        self.pass_()
        self.far.stop()
        self.ask(key="q2", title="Which glue?", now=NOW + MIN)
        out = self.pass_(NOW + MIN)
        self.assertTrue(out[0][1].startswith("not: the tracker cannot be reached"), out)
        self.assertEqual(self.letters(), [], "a notice waits a while before it is mailed")
        for h in range(1, 24):
            tracker.want_progress(self.config, "p%d" % h, "Line %d." % h, NOW + h * HOUR)
            self.pass_(NOW + h * HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("Which glue?", self.letters()[0])
        self.assertNotIn("Which paint?", self.letters()[0])
        got = self.health()
        self.assertEqual(got["tone"], "red")
        self.assertIn("no answer since 2027-01-15 08:01", tracker.health_at(
            tracker.posts_path(self.config), __import__("zoneinfo").ZoneInfo("UTC"))["text"])
        tracker.settled(self.config, "q1", NOW + 24 * HOUR)
        self.far.start()
        self.pass_(NOW + 25 * HOUR)
        self.pass_(NOW + 26 * HOUR)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Which paint?"], "what was mailed is not posted as well")
        self.assertEqual(self.far.open_tasks(), [])
        self.assertEqual(self.far.lines, ["Line 23."])
        self.assertEqual(self.health()["tone"], "green")
        self.assertEqual(len(self.letters()), 1)

    def test_a_tracker_that_is_down_is_tried_every_five_minutes_and_no_more(self):
        self.ask()
        self.far.status = 503
        for t in range(0, 600, 60):
            self.pass_(NOW + t)
        self.assertEqual(len(self.far.asked), 2)

    def test_an_answer_that_takes_long_and_comes(self):
        self.settings(more="timeout_seconds = 20")
        self.far.delay = 1.5
        self.ask()
        self.pass_()
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(self.health()["tone"], "green")

    def test_the_watcher_waits_for_none_of_it(self):
        self.far.delay = 3
        self.ask()
        with mock.patch.object(tracker.time, "time", lambda: NOW):
            began = time.monotonic()
            self.assertEqual(fleetwatch.tracker_pass(self.config, NOW), [])
            self.assertLess(time.monotonic() - began, 2.5)
        until = time.monotonic() + 25
        while time.monotonic() < until and not self.cards("q1", up=True):
            time.sleep(0.1)
        self.assertEqual(len(self.far.tasks), 1)
        tracker.RUNNING.pop().wait()
        with mock.patch.object(tracker.subprocess, "Popen") as started:
            fleetwatch.tracker_pass(self.config, time.time())
        started.assert_not_called()                  # nothing to do, nothing started

    def test_an_answer_that_never_comes_is_not_posted_again(self):
        self.settings(more="timeout_seconds = 1")
        self.far.delay = 1.6
        self.ask()
        self.pass_()
        self.far.delay = 0
        time.sleep(1)                                # it lands after the kit stopped waiting
        for h in range(1, 30):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("it may be up there too", self.letters()[0])

    def test_a_post_whose_reply_is_lost_is_found_where_the_settings_say_how(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()
        self.assertEqual(len(self.far.tasks), 1)
        self.pass_(NOW + MIN)
        self.assertEqual(self.far.calls[-1][0], "add_task", "it may still be landing")
        self.pass_(NOW + 11 * MIN)
        self.assertEqual(self.cards("q1")[0]["id"], "T-1")
        tracker.settled(self.config, "q1", NOW + HOUR)
        self.pass_(NOW + HOUR)
        self.assertEqual((len(self.far.tasks), self.far.open_tasks(), self.letters()), (1, [], []))

    def test_one_that_never_landed_is_sent_again_once_looked_for(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        run = self.far.run
        self.far.run = lambda name, a: {} if name == "add_task" else run(name, a)
        self.ask()
        self.pass_()
        self.far.run = run
        self.pass_(NOW + 11 * MIN)
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(self.letters(), [])

    def test_one_lost_and_the_tracker_gone_reaches_the_owner(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()
        self.far.stop()
        self.pass_(NOW + HOUR)
        self.assertEqual(len(self.letters()), 1)

    def test_one_the_tracker_took_and_did_not_name(self):
        self.far.no_id = True
        self.ask()
        self.pass_()
        self.pass_(NOW + HOUR)
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(len(self.letters()), 1)

    def test_a_line_whose_answer_is_lost_is_not_posted_again(self):
        self.far.lose = 1
        tracker.want_progress(self.config, "day-1", "One.", NOW)
        self.pass_()
        self.pass_(NOW + HOUR)
        tracker.want_progress(self.config, "day-1", "One.", NOW + HOUR)
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual(self.far.lines, ["One."])

    def test_one_notice_refused_holds_up_no_other(self):
        self.far.unrun = True
        run = self.far.run

        def picky(name, a):
            if a.get("title") == "Bad":
                raise ValueError
            return run(name, a)
        self.far.run = picky
        self.ask(key="a", title="Bad")
        self.far.refuse = "titles are three words at least"
        self.pass_()
        self.assertIn("three words", self.health()["text"])
        self.assertEqual(self.health()["tone"], "red")
        self.far.refuse = None
        self.far.run = run
        self.ask(key="b", title="Good", now=NOW + 1)
        self.pass_(NOW + 1)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Good"])
        self.pass_(NOW + 6 * MIN)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Good", "Bad"])
        self.assertEqual(self.health()["tone"], "green")

    def test_one_the_owner_took_down_himself_is_let_go(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.refuse = "no such task"
        for h in range(1, 8):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(tracker.read(tracker.posts_path(self.config))["posts"], {})
        self.assertIn("yours to take down", self.letters()[0])

    def test_the_wrong_key(self):
        self.put_key(self.config, "another-key")
        self.ask()
        self.pass_()
        self.assertIn("refused the key", self.health()["text"])
        self.pass_(NOW + HOUR)
        self.assertNotIn("another-key", self.letters()[0] + self.health()["text"])
        self.assertEqual(self.far.tasks, [])

    def test_no_redirect_is_followed(self):
        self.far.status = 302
        self.ask()
        self.pass_()
        self.assertIn("a redirect is not followed", self.health()["text"])

    def test_a_record_that_cannot_be_read_posts_nothing(self):
        self.ask()
        self.pass_()
        with open(tracker.posts_path(self.config), "w") as h:
            h.write("{")
        self.assertIn("failed", fleetwatch.tracker_pass(self.config, NOW)[0][1])
        self.assertEqual(self.health()["tone"], "red")
        self.assertEqual(len(self.far.tasks), 1)

    def test_two_passes_at_once_post_once(self):
        self.far.delay = 0.3
        self.ask()
        both = [threading.Thread(target=self.pass_) for _ in range(2)]
        [t.start() for t in both]
        [t.join() for t in both]
        self.assertEqual(len(self.far.tasks), 1)


class TheFirstReview(Base):
    """What the first review of it found."""

    def test_an_empty_setting_stops_nothing(self):
        with open(os.path.join(self.tmp, ".env"), "w") as h:
            h.write("EMPTY=\nALSO=\"\"\n")
        self.ask()
        self.pass_()
        self.assertEqual(len(self.far.tasks), 1)

    def test_a_fault_of_the_kit_s_own_is_said_and_holds_up_no_other(self):
        real = outgoing.refusal
        with mock.patch.object(outgoing, "refusal", lambda c, t: 1 / 0 if "glue" in t else real(c, t)):
            self.ask(key="a", title="Which glue?")
            self.ask(key="b")
            self.pass_()
            self.assertEqual([t["title"] for t in self.far.tasks], ["Which paint?"])
            self.assertEqual(self.health()["tone"], "red")
            self.pass_(NOW + HOUR)
        self.assertIn("Which glue?", self.letters()[0])

    def test_a_pass_that_dies_shows_on_health_until_one_does_not(self):
        with mock.patch.object(tracker, "flush", side_effect=IndexError), self.assertRaises(IndexError):
            tracker.main(["pass"])
        self.assertIn("fails since", self.health()["text"])
        self.pass_()
        self.assertEqual(self.health()["tone"], "green")

    def test_the_key_is_in_a_file_the_mcp_server_never_serves(self):
        import never_served
        self.assertTrue(never_served.secret_name(os.path.basename(self.config.tracker["key_file"])))
        with self.assertRaises(factory_config.ConfigError):
            self.settings(more='key_file = "_tools/tracker/door"')

    def test_one_that_fails_every_time_holds_up_no_other(self):
        self.ask(key="a")
        self.pass_()
        tracker.settled(self.config, "a", NOW)
        self.far.fails = {"finish_task": (500, -32603)}
        self.ask(key="b", title="Which glue?", now=NOW + 1)
        self.pass_(NOW + 1)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Which paint?", "Which glue?"])
        self.assertEqual(self.letters(), [])

    def test_one_never_answered_goes_after_the_rest(self):
        self.ask(key="a")
        self.pass_()
        tracker.settled(self.config, "a", NOW)
        self.far.lose = 1
        self.pass_(NOW + 1)
        self.ask(key="b", title="Which glue?", now=NOW + 2)
        self.far.lose = 0
        run = self.far.run
        self.far.run = lambda name, a: 1 / 0 if name == "finish_task" else run(name, a)      # and no answer
        self.pass_(NOW + 6 * MIN)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Which paint?", "Which glue?"])

    def test_going_back_a_release_leaves_the_record_as_it_is(self):
        import wayback
        got = wayback.owner_records(self.config)
        self.assertLessEqual({tracker.posts_path(self.config), self.config.at_root(self.config.tracker["key_file"])}, got)

    def test_a_caller_that_waits_does_not_look_too_soon(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        run, late = self.far.run, []
        self.far.run = lambda name, a: late.append((name, a)) or {} if name == "add_task" else run(name, a)
        put = lambda t: tracker.notice(self.config, "d1", "t", "x", now=t)          # noqa: E731
        self.assertFalse(put(NOW))
        self.far.run = run
        self.assertFalse(put(NOW + 1))
        self.assertEqual(self.far.tasks, [])
        self.far.run("add_task", late[0][1])          # it lands
        self.assertTrue(put(NOW + 11 * MIN))
        self.assertEqual(len(self.far.tasks), 1)

    def test_a_change_asked_for_at_every_turn_is_mailed(self):
        self.ask()
        self.pass_()
        self.far.stop()
        for t in range(6, 60, 6):
            self.ask(text="Changed.", now=NOW + t * MIN)
            self.pass_(NOW + t * MIN)
        self.assertEqual(len(self.letters()), 1)

    def test_one_settled_just_before_it_is_sent_is_not_sent(self):
        real = outgoing.refusal

        def meanwhile(config, text):
            tracker.settled(config, "q1", NOW)
            return real(config, text)
        self.ask()
        with mock.patch.object(outgoing, "refusal", meanwhile):
            self.pass_()
        self.assertEqual(self.far.tasks, [])

    def test_looking_for_one_never_finds_another(self):
        self.settings(find=trackers.FIND)
        self.ask(key="q10", title="Ten")
        self.pass_()
        self.far.lose, run = 1, self.far.run
        self.far.run = lambda name, a: {} if name == "add_task" else run(name, a)
        self.ask(key="q1", title="One")
        self.pass_()
        self.far.run = run
        self.pass_(NOW + 11 * MIN)
        self.assertEqual([t["title"] for t in self.far.tasks], ["Ten", "One"])

    def test_another_tracker_knows_nothing_of_the_old_one_s(self):
        self.ask(key="a")
        self.ask(key="b", title="Which glue?")
        self.pass_()
        tracker.settled(self.config, "a", NOW)
        self.far.stop()
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()
        self.far.run("add_task", {"title": "the owner's own"})
        self.pass_(NOW + 1)
        self.assertEqual([t["title"] for t in self.far.open_tasks()], ["the owner's own", "Which glue?"])

    def test_an_answer_in_one_text_wrapped_by_its_library(self):
        self.far.wrap = True
        self.ask()
        self.pass_()
        self.assertEqual(self.cards("q1")[0]["id"], "T-1")

    def test_a_busy_tracker_has_refused_nothing(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.fails = {"finish_task": (429, -32000)}
        for h in range(1, 9):
            self.pass_(NOW + h * HOUR)
        self.far.fails = {}
        self.pass_(NOW + 10 * HOUR)
        self.assertEqual(self.far.open_tasks(), [])

    def test_an_older_server_that_fails_on_what_it_does_not_know(self):
        self.far.legacy = True
        for status in (200, 500, 400):
            with self.subTest(status=status):
                self.far.fails = {"server/discover": (status, -32603)}
                self.ask(key="k%d" % status)
                self.assertEqual(self.pass_(NOW), [("tracker", "k%d: up" % status)])

    def test_a_secret_in_another_folder_of_an_agent_s(self):
        os.makedirs(os.path.join(self.tmp, "kiln", "shop"))
        with open(os.path.join(self.tmp, "kiln", "shop", ".env"), "w") as h:
            h.write("DB_PASSWORD=plainwords\n")
        self.settings(rest='\n[agents.potters]\ntype = "trade"\nalso_dirs = ["kiln"]\n')
        self.assertIn("secret files", outgoing.refusal(self.config, "sign in with plainwords") or "")

    def test_the_line_that_closes_a_delivery_is_read_too(self):
        self.settings(rest=trackers.INBOX)
        self.far.run("add_task", {"title": "A plan"})
        with tracker.client(self.config) as session, self.assertRaises(trackermcp.Refused):
            tracker.close(self.config, session, "T-1", "as ann@example.invalid asked")
        self.assertEqual(len(self.far.open_tasks()), 1)


class TheSecondReview(Base):
    """What the second review of it found."""

    def test_health_says_it_is_back_with_nothing_waiting(self):
        self.far.stop()
        self.ask()
        self.pass_()
        self.pass_(NOW + 31 * MIN)
        self.assertEqual(self.health()["tone"], "red")
        self.far.start()
        self.assertTrue(tracker.due(self.config, NOW + 40 * MIN))
        self.pass_(NOW + 40 * MIN)
        self.assertEqual(self.health()["tone"], "green")
        self.assertFalse(tracker.due(self.config, NOW + 50 * MIN))

    def test_a_tool_the_key_may_not_use_stops_no_other(self):
        self.far.fails = {"log": (403, -1)}
        tracker.want_progress(self.config, "day-1", "One.", NOW)
        self.ask(now=NOW + 1)
        self.pass_(NOW + 2)
        self.assertEqual(len(self.far.tasks), 1)
        self.assertEqual(self.health()["tone"], "red")
        self.assertIn("refuses 1 post", self.health()["text"])

    def test_a_closed_one_is_not_taken_for_the_one_lost(self):
        self.settings(find=trackers.FIND)
        self.far.closed_too = True
        self.ask()
        self.pass_()
        self.far.lose, run = 0, self.far.run
        self.far.run = lambda name, a: 1 / 0 if name == "add_task" else run(name, a)
        self.ask(text="Two shelves.", now=NOW + 1)
        self.pass_(NOW + 1)
        self.far.run = run
        self.pass_(NOW + 12 * MIN)
        self.assertEqual([t["notes"].split("\n")[0] for t in self.far.open_tasks()], ["Two shelves."])

    def test_each_call_has_the_whole_time(self):
        self.settings(more="timeout_seconds = 2")
        self.ask()
        self.pass_()
        self.far.delay = 1.2
        self.ask(text="Two shelves.", now=NOW + 1)
        self.pass_(NOW + 1)
        self.assertEqual(self.cards("q1")[0]["id"], "T-2")

    def test_a_post_given_up_late_is_looked_for_later_still(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        run, at = self.far.run, [NOW]
        self.far.run = lambda name, a: at.__setitem__(0, NOW + 600) or run(name, a)          # ten minutes go by in the call
        with mock.patch.object(tracker, "ticking", lambda now: lambda: at[0]):
            self.pass_()
        self.assertEqual(self.cards("q1")[0]["t"], NOW + 600)
        self.assertFalse(tracker.due(self.config, NOW + 601))

    def test_since_when_is_when_it_began(self):
        self.ask()
        self.far.fails = {"add_task": (503, -1)}
        for t in (0, 6, 12):
            self.pass_(NOW + t * MIN)
        self.assertIn("since 2027-01-15 08:00", tracker.health_at(
            tracker.posts_path(self.config), __import__("zoneinfo").ZoneInfo("UTC"))["text"])

    def test_one_wanted_again_as_it_comes_down_goes_up(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        run = self.far.run

        def meanwhile(name, a):
            if name == "finish_task":
                self.ask(text="Asked again.", now=NOW + 1)
            return run(name, a)
        self.far.run = meanwhile
        self.pass_(NOW + 1)
        self.assertEqual([t["notes"].split("\n")[0] for t in self.far.open_tasks()], ["Asked again."])

    def test_a_mailed_one_that_changes_waits_before_it_is_mailed_again(self):
        self.far.stop()
        for t in range(0, 85, 5):
            self.ask(text="Waiting %d minutes." % t, now=NOW + t * MIN)
            self.pass_(NOW + t * MIN)
        self.assertEqual(len(self.letters()), 2)

    def test_a_refusal_its_caller_was_told_of_leaves_health_alone(self):
        self.far.unrun = True
        self.pass_()
        self.far.refuse = "no"
        self.assertFalse(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        self.assertEqual(self.health()["tone"], "green")
        self.assertIsNone(tracker._entry(self.config, "d1"))

    def test_a_tracker_that_fails_to_take_one_down_is_asked_until_it_does(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.fails = {"finish_task": (500, -1)}
        for h in range(1, 9):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(self.health()["tone"], "red")
        self.far.fails = {}
        self.pass_(NOW + 10 * HOUR)
        self.assertEqual(self.far.open_tasks(), [])
        self.assertEqual(self.letters(), [])

    def test_a_secret_file_that_cannot_be_read_holds_a_text_back(self):
        path = os.path.join(self.tmp, ".env")
        with open(path, "w") as h:
            h.write("DB_PASSWORD=plainwords\n")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("this user reads every file")
        self.ask()
        self.pass_()
        self.assertEqual(self.far.tasks, [])
        self.assertIn("cannot be read", self.letters()[0])

    def test_the_status_file_names_it_too(self):
        import statusfile
        self.put_key(self.config, "another-key")
        self.ask()
        self.pass_()
        self.assertIn("tracker", [x["kind"] for x in statusfile.red(self.config, None, NOW)])

    def test_a_key_with_an_address_s_own_marks(self):
        self.settings(tables=trackers.SETTINGS.format(port=self.far.port, find="", more='key_header = ""').replace(
            "/mcp", "/mcp?key={key}"))
        self.put_key(self.config, "ab#c&d+e/%")
        session = tracker.client(self.config)
        self.assertEqual(session.target, "/mcp?key=ab%23c%26d%2Be%2F%25")
        self.assertNotIn("ab%23", session.clean("no " + session.target))


class TheThirdReview(Base):
    """What the third review of it found."""

    def put(self, text, now=NOW, **k):
        return tracker.notice(self.config, "d1", "t", text, now=now, **k)

    def first_lines(self):
        return [t["notes"].split("\n")[0] for t in self.far.open_tasks()]

    def test_a_caller_that_waits_changes_its_notice(self):
        self.assertTrue(self.put("one"))
        self.assertTrue(self.put("two"))
        self.assertEqual(self.first_lines(), ["two"])

    def test_a_caller_s_post_that_never_landed_goes_up_once_looked_for(self):
        self.settings(find=trackers.FIND)
        run = self.far.run
        self.far.run = lambda name, a: 1 / 0 if name == "add_task" else run(name, a)
        self.assertFalse(self.put("one"))
        self.far.run = run
        self.assertTrue(self.put("one", now=NOW + 11 * MIN))
        self.assertEqual(self.first_lines(), ["one"])

    def test_a_text_held_replaced_and_wanted_again(self):
        self.ask(text="write to ann@example.invalid")
        self.pass_()
        self.ask(text="clean", now=NOW + 1)
        self.pass_(NOW + 1)
        tracker.settled(self.config, "q1", NOW + 2)
        self.ask(text="write to ann@example.invalid", now=NOW + 3)
        self.pass_(NOW + 3)
        self.assertEqual((self.first_lines(), len(self.letters())), ([], 2))

    def test_health_is_clear_once_a_refused_line_is_posted(self):
        self.far.unrun = True
        self.far.refuse = "no"
        tracker.want_progress(self.config, "day-1", "One.", NOW)
        self.pass_()
        self.assertEqual(self.health()["tone"], "red")
        self.far.refuse = None
        self.pass_(NOW + 6 * MIN)
        self.assertEqual((self.far.lines, self.health()["tone"]), (["One."], "green"))

    def test_health_is_clear_once_a_refused_notice_is_mailed(self):
        self.far.unrun = True
        self.far.refuse = "no"
        self.ask()
        self.pass_()
        self.pass_(NOW + 31 * MIN)
        self.assertEqual((len(self.letters()), self.health()["tone"]), (1, "green"))

    def test_a_wording_mailed_once_and_wanted_again(self):
        self.far.stop()
        self.ask(text="one")
        self.pass_(NOW + 31 * MIN)
        self.far.start()
        for n, text in enumerate(("two", "one")):
            self.ask(text=text, now=NOW + (n + 1) * HOUR)
            self.pass_(NOW + (n + 1) * HOUR)
            self.assertEqual(self.first_lines(), [text])

    def test_one_settled_as_its_post_is_refused_is_forgotten(self):
        self.far.unrun = True
        self.far.before = lambda name: tracker.settled(self.config, "q1", NOW)
        self.far.refuse = "no"
        self.ask()
        self.pass_()
        self.assertIsNone(tracker._entry(self.config, "q1"))

    def test_an_older_line_never_follows_a_newer_one(self):
        self.far.before = lambda name: tracker.want_progress(self.config, "day-2", "New.", NOW + 1)
        self.far.refuse = "no"
        tracker.want_progress(self.config, "day-1", "Old.", NOW)
        self.pass_()
        self.far.refuse = self.far.before = None
        for h in range(1, 4):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(self.far.lines, ["New."])

    def test_only_the_tracker_s_own_no_lets_one_go(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.fails = {"finish_task": (500, -1)}
        for h in range(1, 6):
            self.pass_(NOW + h * HOUR)
        self.far.fails, self.far.refuse = {}, "not now"
        self.pass_(NOW + 7 * HOUR)
        self.far.refuse = None
        self.pass_(NOW + 8 * HOUR)
        self.assertEqual((self.first_lines(), self.letters()), ([], []))

    def test_one_lost_on_its_way_to_the_kit_is_never_sent_again(self):
        self.settings(rest='\n[tracker.kit]\ntool = "add_task"\nargs = { title = "{title}", notes = "{text}" }\n')
        self.far.lose = 1
        for text in ("one", "two", "two"):
            self.assertFalse(self.put(text, to="kit"))
            self.assertTrue(tracker.lost(self.config, "d1"))
        self.assertEqual(len(self.far.tasks), 1)

    def test_headers_that_come_drop_by_drop_are_not_waited_for(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()

            def drip():
                with contextlib.suppress(OSError):
                    c, _ = s.accept()
                    with c:
                        c.sendall(b"HTTP/1.1 200 OK\r\n")
                        for n in range(12):
                            time.sleep(0.4)
                            c.sendall(b"X-%d: y\r\n" % n)
            threading.Thread(target=drip, daemon=True).start()
            began = time.monotonic()
            with self.assertRaises(trackermcp.Down):
                trackermcp.Client("http://127.0.0.1:%d/" % s.getsockname()[1], timeout=1).open()
            self.assertLess(time.monotonic() - began, 3)

    def test_every_name_an_env_file_goes_by(self):
        for name in (".env", ".envrc", ".env-prod", ".env.local", "prod.env", ".prod.env"):
            with self.subTest(name=name):
                path = os.path.join(self.tmp, name)
                with open(path, "w") as h:
                    h.write("export DB_PASSWORD=plainwords\n")
                self.assertIn("secret files", outgoing.refusal(self.config, "sign in with plainwords") or "")
                os.unlink(path)

    def test_health_needs_no_restart_to_know_a_tracker_is_set(self):
        self.settings(tables="")
        self.pass_()
        self.settings()
        self.far.stop()
        self.ask()
        self.pass_(NOW + 1)
        self.assertEqual(self.health()["tone"], "red")


class TheFourthReview(Base):
    """What the fourth review of it found."""

    def test_a_connection_that_uses_up_the_time_ends_no_pass(self):
        self.settings(more="timeout_seconds = 1")
        real = trackermcp.http.client.HTTPConnection.connect

        def slow(conn):
            time.sleep(1.1)
            real(conn)
        self.ask()
        with mock.patch.object(trackermcp.http.client.HTTPConnection, "connect", slow):
            self.pass_()
            self.pass_(NOW + HOUR)
        self.assertEqual(len(self.letters()), 1)

    def test_another_address_starts_a_pass(self):
        self.ask()
        self.pass_()
        self.assertFalse(tracker.due(self.config, NOW + HOUR))
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()
        self.assertTrue(tracker.due(self.config, NOW + HOUR))

    def test_a_tracker_first_set_is_tried_at_once(self):
        self.far.stop()
        self.pass_()
        self.assertEqual(self.health()["tone"], "red")

    def test_a_post_that_failed_once_and_was_mailed_leaves_health_alone(self):
        self.far.fails = {"add_task": (500, -1)}
        self.ask()
        self.pass_()
        self.far.fails = {}
        self.pass_(NOW + HOUR)
        self.assertEqual((len(self.letters()), self.health()["tone"]), (1, "green"))

    def test_status_before_the_first_pass(self):
        out = io.StringIO()
        tracker.status(self.config, out)
        self.assertIn("nothing has been sent to it yet", out.getvalue())

    def test_a_halt_stops_a_pass_under_way(self):
        import halt
        self.ask(key="a")
        self.ask(key="b", now=NOW + 1)
        halted = []
        self.far.before = lambda name: halted.append(1)
        with mock.patch.object(halt, "read", lambda config: {"t": NOW} if halted else None):
            self.pass_(NOW + 2)
            self.assertFalse(tracker.notice(self.config, "c", "t", "x", now=NOW))
            self.pass_(NOW + HOUR)
        self.assertEqual((len(self.far.tasks), self.letters()), (1, []))

    def test_the_mcp_server_s_own_secret_whatever_its_file_is_called(self):
        path = os.path.join(self.tmp, "_tools", "private", "mcp.secret")
        os.makedirs(os.path.dirname(path))
        for more in ("", "OTHER=1\n"):
            with open(path, "w") as h:
                h.write("FACTORY_MCP_SECRET=plainwordsplainwords\n" + more)
            self.settings(rest='\n[mcp]\nsecret_file = "%s"\n' % path)
            self.assertIn("secret files", outgoing.refusal(self.config, "it is plainwordsplainwords") or "")

    def test_the_password_in_an_address(self):
        with open(os.path.join(self.tmp, ".env"), "w") as h:
            h.write("SHOP=db://shop:" + "plainwords" + "@db/shop\n")
        self.assertIn("secret files", outgoing.refusal(self.config, "sign in with plainwords") or "")

    def test_one_key_for_both_places(self):
        self.settings(rest='\n[tracker.kit]\ntool = "add_task"\nargs = { title = "{title}", notes = "{text}", labels = ["kit"] }\n')
        for to in ("owner", "kit"):
            self.assertTrue(tracker.notice(self.config, "d1", "t", "x", to=to, now=NOW))
        self.assertEqual([t["labels"] for t in self.far.tasks], [["factory"], ["kit"]])
        tracker.settled(self.config, "d1", NOW)
        self.pass_(NOW + 1)
        self.assertEqual([t["labels"] for t in self.far.open_tasks()], [["kit"]])
        self.assertTrue(tracker.notice(self.config, "d1", "t", "x", to="kit", now=NOW + 2))
        self.assertEqual(len(self.far.tasks), 2, "what the kit's own place holds is never put there twice")

    def test_settings_the_pass_cannot_read_stop_no_letter(self):
        self.ask()
        with open(self.toml, "a") as h:
            h.write("\nnot toml")
        fleetwatch.tracker_pass(self.config, NOW)
        tracker.RUNNING[0].wait()
        fleetwatch.tracker_pass(self.config, NOW + HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("fails since", self.health()["text"])


class AfterAHalt(Base):
    def test_a_halt_is_no_part_of_a_notice_s_wait(self):
        import halt
        self.far.stop()
        self.ask()
        with mock.patch.object(halt, "spans", lambda config: [(NOW + MIN, NOW + 3 * HOUR)]):
            self.pass_(NOW + 3 * HOUR)
            self.assertEqual(self.letters(), [])
            self.pass_(NOW + 4 * HOUR)
        self.assertEqual(len(self.letters()), 1)


class TheFifthReview(Base):
    """What the fifth review of it found."""

    def test_a_halt_during_a_pass_holds_the_letters_back(self):
        import halt
        self.ask(key="a")
        self.ask(key="b")
        halted = []
        self.far.before = lambda name: halted.append(1)
        with mock.patch.object(halt, "read", lambda config: {"t": NOW} if halted else None):
            self.pass_(NOW + HOUR)
        self.assertEqual((len(self.far.tasks), self.letters()), (1, []))

    def test_a_halt_while_a_caller_waits_for_its_turn(self):
        import halt
        halted = []

        @contextlib.contextmanager
        def waits(config, wait=0):
            halted.append(1)
            yield True
        with mock.patch.object(halt, "read", lambda config: {"t": NOW} if halted else None), \
                mock.patch.object(tracker, "sender", waits):
            self.assertFalse(tracker.notice(self.config, "a", "t", "x", now=NOW))
        self.assertEqual(self.far.tasks, [])

    def test_the_key_itself_whatever_its_file_is_called(self):
        self.settings(more='key_file = "_tools/tracker/tracker.env"')
        self.put_key(self.config, "plain" + "words1234==")
        self.assertIn("secret files", outgoing.refusal(self.config, "it is plain" + "words1234==") or "")

    def test_a_line_s_own_key_stays_home(self):
        self.settings(tables=trackers.SETTINGS.format(port=self.far.port, find="", more="").replace('"{text}" }', '"{text} ref {key}" }'))
        tracker.want_progress(self.config, "/home-of-ann", "One.", NOW)
        self.pass_()
        self.assertRegex(self.far.lines[0], r"^One\. ref \w{12}$")

    def test_the_mcp_server_s_address(self):
        self.settings(rest='\n[mcp]\npublic_hosts = ["mcp.shop.example.invalid"]\n')
        self.assertIn("address", outgoing.refusal(self.config, "see https://mcp.shop.example.invalid/x") or "")

    def test_an_address_with_no_port(self):
        for url, port in (("http://[::1]/mcp", 80), ("https://[::1]/mcp", 443), ("https://[::1]:7/mcp", 7)):
            c = trackermcp.Client(url)
            self.assertEqual((c.host, c.port), ("::1", port))

    def test_a_new_address_is_not_called_well_until_it_answers(self):
        self.far.stop()
        self.assertFalse(tracker.notice(self.config, "a", "t", "x", now=NOW))
        self.assertNotEqual(self.health()["tone"], "green")
        self.assertTrue(tracker.due(self.config, NOW + 1))
        self.pass_(NOW + 1)
        self.assertEqual(self.health()["tone"], "red")

    def test_an_older_server_that_is_slow_to_let_go(self):
        self.far.legacy, self.far.slow_bye = True, 12
        session = tracker.client(self.config)
        session.open()
        began = time.monotonic()
        session.close()
        self.assertLess(time.monotonic() - began, 4)

    def test_a_text_that_changes_back_clears_what_was_refused(self):
        self.ask(text="A")
        self.pass_()
        self.far.refuse = "no"
        self.ask(text="C", now=NOW + 1)
        self.pass_(NOW + 1)
        self.far.refuse = None
        self.ask(text="A", now=NOW + 2)
        self.pass_(NOW + 2)
        self.assertEqual(self.health()["tone"], "green")

    def test_one_taken_down_whose_answer_was_lost(self):
        self.ask(text="A")
        self.pass_()
        self.far.lose = 1
        self.ask(text="B", now=NOW + 1)
        self.pass_(NOW + 1)
        self.far.before = lambda name: setattr(self.far, "refuse", "already done" if name == "finish_task" else None)
        for h in range(1, 6):                     # a no may mean that it is done, or not now: five of them
            self.pass_(NOW + h * 6 * MIN)
        self.assertEqual([t["notes"].split("\n")[0] for t in self.far.open_tasks()], ["B"])
        self.assertIn("If it is still there", self.letters()[0])

    def test_a_line_that_stays_in_the_factory_is_told(self):
        tracker.want_progress(self.config, "day-1", "write to ann@example.invalid", NOW)
        self.pass_()
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("an email address", self.letters()[0])


class TheSixthReview(Base):
    """What the sixth review of it found."""

    def test_one_asked_again_as_its_takedown_s_answer_is_lost(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW + 1)
        self.far.lose = 1
        self.pass_(NOW + 1)
        self.ask(now=NOW + 2)
        self.far.before = lambda name: setattr(self.far, "refuse", "already done" if name == "finish_task" else None)
        self.config.tracker["mail_after_minutes"] = 60
        for n in range(1, 7):                     # five times refused, and up before it would be mailed
            self.pass_(NOW + n * 310)
        self.assertEqual(len(self.far.open_tasks()), 1)

    def test_a_halt_between_two_steps(self):
        import halt
        self.ask(text="A")
        self.pass_()
        self.ask(text="B", now=NOW + 1)
        halted = []
        self.far.before = lambda name: halted.append(1)
        with mock.patch.object(halt, "read", lambda config: {"t": NOW} if halted else None):
            self.pass_(NOW + 1)
        self.assertEqual([c[0] for c in self.far.calls], ["add_task", "finish_task"])

    def loose(self, rows):
        """A search that finds whatever it likes; the first post never landed."""
        run = self.far.run
        self.settings(find=trackers.FIND)
        self.far.run = lambda name, a: 1 / 0 if name == "add_task" else run(name, a)
        self.ask()
        self.pass_()
        self.far.run = lambda name, a: {"tasks": rows(a)} if name == "find_tasks" else run(name, a)

    def test_another_task_a_loose_search_finds_is_never_taken_for_it(self):
        own = self.far.run("add_task", {"title": "the owner's own", "notes": "ref 7"})["task"]
        self.loose(lambda a: [own])
        for n in range(8):
            self.pass_(NOW + (11 + 6 * n) * MIN)
        tracker.settled(self.config, "q1", NOW + 2 * HOUR)
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual([t["title"] for t in self.far.open_tasks()], ["the owner's own"])
        self.assertEqual(len(self.letters()), 2)
        self.assertIn("may be up there too", "".join(self.letters()))
        self.assertIn("yours to take down", "".join(self.letters()))

    def test_the_right_one_among_several(self):
        own = self.far.run("add_task", {"title": "the owner's own", "notes": "ref 7"})["task"]
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()
        run = self.far.run
        self.far.run = lambda name, a: {"tasks": [own] + run(name, a)["tasks"]} if name == "find_tasks" else run(name, a)
        self.pass_(NOW + 11 * MIN)
        self.assertEqual(self.cards("q1")[0]["id"], "T-2")

    def test_a_search_always_refused_is_given_up_and_told(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW + 1)
        self.far.refuse = "no search for you"
        for h in range(1, 9):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("yours to take down", self.letters()[0])
        self.assertEqual(tracker.read(tracker.posts_path(self.config))["posts"], {})

    def test_a_text_that_keeps_changing_over_one_that_will_not_come_down(self):
        self.ask(text="0")
        self.pass_()
        self.far.before = lambda name: setattr(self.far, "refuse", "done already" if name == "finish_task" else None)
        for n in range(1, 40):
            self.ask(text=str(n // 4), now=NOW + n * 5 * MIN)
            self.pass_(NOW + n * 5 * MIN)
        self.assertGreater(len(self.far.tasks), 1)


class TheSeventhReview(Base):
    """What the seventh review of it found."""

    def moved(self):
        self.far.stop()
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()

    def test_another_tracker_whose_key_comes_later(self):
        self.ask()
        self.pass_()
        self.put_key(self.config, "another-key")
        self.moved()
        self.pass_(NOW + 5 * HOUR)
        self.assertEqual(self.letters(), [])
        self.put_key(self.config)
        self.pass_(NOW + 5 * HOUR + 6 * MIN)
        self.assertEqual(len(self.far.tasks), 1)

    def test_a_caller_s_notice_goes_along_to_another_tracker(self):
        self.assertTrue(tracker.notice(self.config, "d1", "The kit was mended", "x", now=NOW))
        self.moved()
        self.pass_(NOW + 1)
        self.assertEqual([t["title"] for t in self.far.tasks], ["The kit was mended"])

    def test_a_takedown_not_done_is_not_called_done(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.settings(more="timeout_seconds = 1")
        run = self.far.run
        self.far.run = lambda name, a: 1 / 0 if name == "finish_task" else run(name, a)
        self.pass_(NOW + 1)
        self.far.run, self.far.refuse = run, "try again in a minute"
        self.pass_(NOW + 10 * MIN)
        self.far.refuse = None
        self.pass_(NOW + 20 * MIN)
        self.assertEqual((self.far.open_tasks(), self.letters()), ([], []))

    def test_one_found_with_no_number_yet_is_not_sent_again(self):
        self.settings(find=trackers.FIND)
        self.far.lose, run = 1, self.far.run
        self.ask()
        self.pass_()
        self.far.run = lambda name, a: {"tasks": [dict(t, id=None) for t in run(name, a)["tasks"]]} if name == "find_tasks" else run(name, a)
        self.pass_(NOW + 11 * MIN)
        self.assertEqual(len(self.far.tasks), 1)

    def test_settled_said_at_every_turn_changes_no_wait(self):
        self.ask()
        self.pass_()
        self.far.refuse = "busy"
        for n in range(8):
            tracker.settled(self.config, "q1", NOW + n * MIN)
            self.pass_(NOW + n * MIN)
        self.far.refuse = None
        self.pass_(NOW + HOUR)
        self.assertEqual((self.far.open_tasks(), self.letters()), ([], []))

    def test_a_server_s_address_listed_with_a_port(self):
        for port in (":8443", ":*"):
            self.settings(rest='\n[mcp]\npublic_hosts = ["mcp.shop.example.invalid%s"]\n' % port)
            self.assertIn("address", outgoing.refusal(self.config, "see https://mcp.shop.example.invalid/x") or "")


class TheEighthReview(Base):
    """What the eighth review of it found."""

    def test_what_cannot_be_sent_is_refused_by_the_settings(self):
        for value in ("2026-12-31", "[07:30:00]", "{ a = nan }", "inf"):
            with self.subTest(value=value), self.assertRaises(factory_config.ConfigError):
                self.settings(tables=trackers.SETTINGS.format(port=1, find="", more="").replace('["factory"]', value))

    def test_the_kit_s_notices_stay_with_the_old_tracker(self):
        self.settings(rest='\n[tracker.kit]\ntool = "add_task"\nargs = { title = "{title}", notes = "{text}" }\n')
        self.assertTrue(tracker.notice(self.config, "f1", "A fault", "x", to="kit", now=NOW))
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()
        self.pass_(NOW + 1)
        self.pass_(NOW + HOUR)
        self.assertEqual((self.far.tasks, self.letters(), self.health()["tone"]), ([], [], "green"))

    def test_a_notice_and_a_line_of_one_key(self):
        tracker.want_progress(self.config, "wo7", "One.", NOW)
        self.pass_()
        self.ask(key="wo7")
        self.pass_(NOW + 1)
        self.ask(key="wo8")
        tracker.want_progress(self.config, "wo8", "Two.", NOW + 2)
        self.pass_(NOW + 2)
        self.assertEqual((len(self.far.tasks), self.far.lines), (2, ["One.", "Two."]))

    def test_a_line_that_gave_way_never_comes_back(self):
        for key, text in (("a", "A."), ("b", "B."), ("a", "A.")):
            tracker.want_progress(self.config, key, text, NOW)
        self.pass_()
        tracker.want_progress(self.config, "a", "A.", NOW + 1)
        self.pass_(NOW + 1)
        self.assertEqual(self.far.lines, ["B."])

    def test_a_caller_told_that_it_is_not_up_does_its_own_telling(self):
        self.far.lose = 1
        self.assertFalse(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()
        self.pass_(NOW + 1)
        self.assertEqual(self.far.tasks, [])

    def test_a_letter_filed_is_filed_once_whatever_fails_after(self):
        self.settings(tables="")
        self.ask()
        with mock.patch.object(fleetwatch, "record", side_effect=IsADirectoryError):
            for n in range(3):
                self.pass_(NOW + n)
        self.assertEqual(len(self.letters()), 1)

    def test_what_is_up_as_the_tracker_is_taken_out_is_mailed(self):
        self.ask()
        self.pass_()
        self.settings(tables="")
        self.pass_(NOW + 1)
        self.assertIn("it may still be up on the one that was", self.letters()[0])
        self.settings()
        self.pass_(NOW + 2)
        self.assertEqual((len(self.far.tasks), len(self.letters())), (1, 1))

    def test_a_takedown_the_key_may_not_do(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.fails = {"finish_task": (403, -1)}
        for h in range(1, 8):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertEqual(self.health()["tone"], "green")

    def test_the_key_s_place_is_named(self):
        for old, new in (('adapter = "mcp"', 'adapter = "mcp"\nkey_value = "Bearer {KEY}"'), ('adapter = "mcp"', 'adapter = "mcp"\nkey_header = ""')):
            with self.subTest(new=new), self.assertRaises(factory_config.ConfigError):
                self.settings(tables=trackers.SETTINGS.format(port=1, find="", more="").replace(old, new))

    def test_an_env_file_with_a_mark_before_its_first_name(self):
        with open(os.path.join(self.tmp, ".env"), "w", encoding="utf-8-sig") as h:
            h.write("DB_PASSWORD=plainwords\nMODE=x\n")
        self.assertIn("secret files", outgoing.refusal(self.config, "it is plainwords") or "")


class TheNinthReview(Base):
    """What the ninth review of it found."""

    def test_the_one_that_shows_the_reference_wherever_it_is(self):
        own, ours = {"id": "OWN", "notes": "x"}, {"id": "OURS", "notes": "ref abcdef"}
        found = lambda answer, path: tracker._found(answer, path, "abcdef")          # noqa: E731
        self.assertEqual(found({"projects": [{"tasks": [own]}, {"tasks": [own, ours]}]}, "projects.0.tasks.0.id"), "OURS")
        self.assertEqual(found([own, ours], "0.id"), "OURS")
        self.assertEqual(found({"query": "ref abcdef", "task": ours}, "task.id"), "OURS")
        with self.assertRaises(trackermcp.Refused):
            found({"query": "ref abcdef", "task": own}, "task.id")
        for answer, path in (({"tasks": []}, "tasks.0.id"), ({"tasks": None}, "tasks.0.id"), ({"task": None}, "task.id"),
                             ({"task": {"id": None}}, "task.id"), ({"projects": [{"tasks": []}]}, "projects.0.tasks.0.id")):
            self.assertIs(found(answer, path), tracker.NOTHING, answer)

    def lost_one(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()

    def test_a_search_s_refusals_are_not_the_takedown_s(self):
        self.lost_one()
        self.far.refuse = "no"
        for h in range(1, 5):
            self.pass_(NOW + h * HOUR)
        self.far.refuse = None
        self.pass_(NOW + 5 * HOUR)
        tracker.settled(self.config, "q1", NOW)
        self.far.refuse = "not now"
        self.pass_(NOW + 6 * HOUR)
        self.far.refuse = None
        self.pass_(NOW + 7 * HOUR)
        self.assertEqual(self.far.open_tasks(), [])

    def test_a_search_that_answers_with_too_much_is_given_up(self):
        self.lost_one()
        tracker.settled(self.config, "q1", NOW)
        with mock.patch.object(trackermcp, "CAP", 150):
            for h in range(1, 7):
                self.pass_(NOW + h * HOUR)
        self.assertIn("yours to take down", "".join(self.letters()))
        self.assertEqual(self.health()["tone"], "green")

    def test_a_caller_s_notice_is_mailed_as_the_tracker_is_taken_out(self):
        self.assertTrue(tracker.notice(self.config, "d1", "The kit was mended", "x", now=NOW))
        self.settings(tables="")
        self.pass_(NOW + 1)
        self.assertIn("The kit was mended", "".join(self.letters()))

    def test_a_caller_s_notice_that_does_not_come_down_shows(self):
        self.assertTrue(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        tracker.settled(self.config, "d1", NOW)
        self.far.fails = {"finish_task": (500, -1)}
        self.pass_(NOW + 1)
        self.assertEqual(self.health()["tone"], "red")


class TheTenthReview(Base):
    """What the tenth review of it found."""

    def test_one_asked_again_whatever_way_its_takedown_s_answer_was_lost(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        run = self.far.run

        def fails(name, a):
            got = run(name, a)
            self.far.status = 500                 # it ran, and the server failed after
            return got
        self.far.run = fails
        send = self.far.send
        self.far.send = lambda http, status, doc, headers=None: send(http, self.far.status or status, doc, headers)
        self.pass_(NOW + 1)
        self.far.run, self.far.status, self.far.send = run, None, send
        self.assertEqual(self.far.open_tasks(), [])
        self.ask(now=NOW + 2)
        self.pass_(NOW + HOUR)
        self.assertEqual(len(self.far.open_tasks()), 1)

    def test_one_still_to_come_down_as_the_tracker_is_taken_out_is_told(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.settings(tables="")
        self.pass_(NOW + 1)
        self.assertIn("yours to take down", self.letters()[0])
        self.assertEqual(tracker.read(tracker.posts_path(self.config))["posts"], {})

    def test_a_list_left_out_where_it_is_empty(self):
        ours = {"id": "OURS", "notes": "ref abcdef"}
        self.assertEqual(tracker._found({"p": [{"name": "empty"}, {"t": [ours]}]}, "p.0.t.0.id", "abcdef"), "OURS")
        with self.assertRaises(trackermcp.Refused):
            tracker._found({"p": [{"name": "empty"}]}, "p.0.t.0.id", "abcdef")

    def test_a_line_asked_for_at_every_turn_is_sent_once(self):
        for d in range(0, 60, 5):
            tracker.want_progress(self.config, "a", "A.", NOW + d * 24 * HOUR)
            tracker.want_progress(self.config, "day-%d" % d, "Day %d." % d, NOW + d * 24 * HOUR + 1)
            self.pass_(NOW + d * 24 * HOUR + 2)
        self.assertNotIn("A.", self.far.lines)
        self.assertEqual(len(self.far.lines), 12)

    def test_no_session_runs_the_pass(self):
        self.ask()
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            self.assertEqual(tracker.main(["pass"], err=err), 2)
            fleetwatch.tracker_pass(self.config, time.time())       # the watcher's own runs, however it was started
            self.assertEqual(tracker.RUNNING.pop().wait(), 0)
        self.assertEqual(len(self.far.tasks), 1)

    def test_an_address_with_a_secret_or_the_key_in_its_host(self):
        for url in ("https://{key}.example.invalid/mcp", "https://:" + "pw@tracker.example.invalid/mcp"):
            with self.subTest(url=url), self.assertRaises(factory_config.ConfigError):
                self.settings(tables=trackers.SETTINGS.format(port=1, find="", more="").replace("http://127.0.0.1:1/mcp", url))


class TheEleventhReview(Base):
    """What the eleventh review of it found."""

    def test_one_asked_again_as_the_tracker_goes_down_is_mailed(self):
        self.ask()
        self.pass_()
        tracker.settled(self.config, "q1", NOW)
        self.far.lose = 1
        self.pass_(NOW + 1)
        self.far.stop()
        self.ask(now=NOW + 2)
        self.pass_(NOW + 3)
        self.assertEqual(self.letters(), [], "it still has its wait")
        for h in range(1, 4):
            self.pass_(NOW + h * HOUR)
        self.assertEqual("".join(self.letters()).count("Which paint?"), 1)

    def test_a_caller_is_not_told_one_is_up_that_may_be_down(self):
        self.assertTrue(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        tracker.settled(self.config, "d1", NOW)
        self.far.lose = 1
        self.pass_(NOW + 1)
        self.far.stop()
        self.assertFalse(tracker.notice(self.config, "d1", "t", "x", now=NOW + 2))

    def test_a_value_however_its_file_writes_it(self):
        for line, said in ((r'DB_PASSWORD="blue\$door-paint"', "blue$door-paint"), (r'DB_PASSWORD="ab\"door-paint"', 'ab"door-paint'),
                           (r'DB_PASSWORD="blue\\door"', "blue\\door"), ('DB_PASSWORD="plain\ndoor-paint"\nA=b', "door-paint"),
                           ('DB_PASSWORD="plain\ndoor-paint"\nA=b', "plain\ndoor-paint"), (r"DB_PASSWORD='blue$door' # x", "blue$door"),
                           (r'DB_PASSWORD="plain\ndoor-paint"', "door-paint"), (r"DB_PASSWORD=blue\$door", "blue$door")):
            with self.subTest(line=line):
                with open(os.path.join(self.tmp, ".env"), "w") as h:
                    h.write("MODE=quiet\n%s\n" % line)
                self.assertIn("secret files", outgoing.refusal(self.config, "it is %s here" % said) or "")
                self.assertIsNone(outgoing.refusal(self.config, "it is quiet here"))

    def test_one_settled_after_the_tracker_was_taken_out_is_told(self):
        self.ask()
        self.pass_()
        self.settings(tables="")
        self.pass_(NOW + 1)
        self.assertFalse(tracker.due(self.config, NOW + 2))
        tracker.settled(self.config, "q1", NOW + 2)
        self.assertTrue(tracker.due(self.config, NOW + 3))
        self.pass_(NOW + 3)
        self.assertIn("yours to take down", "".join(self.letters()))
        self.assertFalse(tracker.due(self.config, NOW + 4))

    def test_the_same_tracker_put_back_is_tried(self):
        self.ask()
        self.pass_()
        self.settings(tables="")
        self.pass_(NOW + 1)
        self.settings()
        self.far.stop()
        self.pass_(NOW + 2)
        self.assertEqual(self.health()["tone"], "red")

    def test_a_no_to_a_call_asked_again_with_its_headers(self):
        self.far.mirror = True
        answer = self.far.answer

        def forbids(http, m):
            if "Mcp-Param-Title" in http.headers:
                return self.far.send(http, 403, {"error": "no"})
            return answer(http, m)
        self.far.answer = forbids
        with tracker.client(self.config) as session, self.assertRaises(trackermcp.Refused):
            session.call("add_task", {"title": "t"})

    def test_an_answer_that_is_a_bare_list(self):
        got = {"result": [{"id": "OWN"}, {"id": "OURS", "notes": "ref abcdef"}]}
        self.assertEqual(tracker.pick(got, "0.id"), "OWN")
        self.assertEqual(tracker.pick(got, "result.1.id"), "OURS")
        self.assertEqual(tracker._found(got, "0.id", "abcdef"), "OURS")
        self.assertIs(tracker._found({"result": []}, "0.id", "abcdef"), tracker.NOTHING)


class TheTwelfthReview(Base):
    """What the twelfth review of it found."""

    def test_an_older_python_s_answers(self):
        def read1(got, n=-1):                     # 3.11.2's: the length left is not counted down
            if got.fp is None or got._method == "HEAD":
                return b""
            if got.chunked:
                return got._read1_chunked(n)
            if got.length is not None and (n < 0 or n > got.length):
                n = got.length
            found = got.fp.read1(n)
            if not found and n:
                got._close_conn()
            return found
        with mock.patch.object(http.client.HTTPResponse, "read1", read1):
            self.ask()
            self.pass_()
        self.assertEqual(len(self.far.open_tasks()), 1)
        self.assertEqual(self.health()["tone"], "green")

    def test_a_setting_however_it_is_named(self):
        for line in ("my-key=plain" + "words", "DB_PASSWORD: plain" + "words", "DJANGO.SECRET=plain" + "words"):
            with self.subTest(line=line):
                with open(os.path.join(self.tmp, ".env"), "w") as h:
                    h.write("A=1\n%s\n" % line)
                self.assertIn("secret files", outgoing.refusal(self.config, "it is plainwords here") or "")
        with open(os.path.join(self.tmp, ".env"), "w") as h:
            h.write("A=1\nplain" + "words1234\n")
        self.assertIn("secret files", outgoing.refusal(self.config, "it is plain" + "words1234 here") or "")

    def test_no_pass_below_a_session_whatever_its_environment(self):
        import fleetlib
        self.ask()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
                fleetlib, "claude_ancestor", lambda *a, **k: "claude, process 7"):
            self.assertEqual(tracker.main(["pass"], err=io.StringIO()), 2)
        self.assertEqual(self.far.asked, [])


class TheThirteenthReview(Base):
    """What the thirteenth review of it found."""

    def test_an_address_that_never_answers_and_one_that_does(self):
        self.settings(more="timeout_seconds = 2")
        connect = socket.socket.connect

        def reach(sock, where):
            if where[0] == "127.0.0.2":
                time.sleep(sock.gettimeout())
                raise TimeoutError
            return connect(sock, where)
        both = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, self.far.port)) for ip in ("127.0.0.2", "127.0.0.1")]
        with mock.patch.object(socket, "getaddrinfo", lambda *a, **k: both), mock.patch.object(
                socket.socket, "connect", reach, create=True):
            with tracker.client(self.config) as session:
                session.open()

    def test_a_stream_that_only_pings_is_no_answer(self):
        self.settings(more="timeout_seconds = 1")
        answer = self.far.answer

        def pings(http, m):
            if m["method"] != "tools/call":
                return answer(http, m)
            self.far.calls.append(m)
            http.send_response(200)
            http.send_header("Content-Type", "text/event-stream")
            http.end_headers()
            http.close_connection = True
            for _ in range(30):
                http.wfile.write(b": ping\n\n")
                time.sleep(0.1)
        self.far.answer = pings
        self.ask()
        self.ask(key="q2", title="Which glue?")
        self.pass_()
        self.assertEqual(len(self.far.calls), 1)
        self.assertIn("no answer since", self.health()["text"])

    def test_a_value_as_a_shell_reads_it(self):
        word = "plain" + "words"
        for line in ("DB_PASSWORD=%s;", "DB_PASSWORD=%s; export DB_PASSWORD", "PGPASSWORD=%s OTHER=1", "OTHER=1 PGPASSWORD=%s",
                     "DB_PASSWORD='pla'\\''%s'", "DB_PASSWORD=pre\"%s\""):
            with self.subTest(line=line):
                with open(os.path.join(self.tmp, ".env"), "w") as h:
                    h.write("A=1\n%s\n" % line % word)
                said = {"DB_PASSWORD='": "pla'" + word, "DB_PASSWORD=p": "pre" + word}.get(line[:13], word)
                self.assertIn("secret files", outgoing.refusal(self.config, "it is %s here" % said) or "")

    def test_no_refusal_of_the_settings_repeats_what_may_be_the_key(self):
        word = "plain" + "words"
        table = trackers.SETTINGS.format(port=1, find="", more="%s")
        address = "http://127.0.0.1:1/mcp"
        for tables in (table % ('key_value = "Bearer %s"' % word), table % ('key_header = "X %s"' % word),
                       (table % "").replace(address, "https://a:%s@tracker.example.invalid/mcp" % word),
                       (table % "").replace(address, "http://tracker.example.invalid/mcp?key=%s" % word)):
            with self.subTest(tables=tables), self.assertRaises(factory_config.ConfigError) as refused:
                self.settings(tables=tables)
            self.assertNotIn(word, str(refused.exception))


class TheFourteenthReview(Base):
    """What the fourteenth review of it found."""

    def test_no_setting_s_value_is_repeated(self):
        word = "plain" + "words"
        table = trackers.SETTINGS.format(port=1, find="", more="")
        for name in ("adapter", "url", "key_file", "key_header", "key_value", "timeout_seconds", "mail_after_minutes"):
            for value in (word, word + ".key", word + " " + word):
                lines = [line for line in table.split("\n") if not line.startswith(name + " ")]
                lines.insert(lines.index("[tracker]") + 1, '%s = "%s"' % (name, value))
                with self.subTest(name=name, value=value):
                    try:
                        self.settings(tables="\n".join(lines))
                    except factory_config.ConfigError as refused:
                        self.assertNotIn(word, str(refused))

    def test_a_record_that_cannot_be_written_files_no_letter(self):
        self.settings(tables="")
        self.ask()
        with mock.patch.object(tracker.os, "replace", side_effect=OSError(28, "no space")):
            for n in range(3):
                with self.assertRaises(OSError):
                    tracker._mail(self.config, NOW + HOUR + n)
        self.assertEqual(self.letters(), [])
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual(len(self.letters()), 1)

    def test_the_rest_of_the_time_is_for_what_comes_after_the_connection(self):
        both = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", self.far.port))] * 2
        self.settings(more="timeout_seconds = 60")
        with mock.patch.object(socket, "getaddrinfo", lambda *a, **k: both):
            session = tracker.client(self.config)
            session.until = session.clock() + 60
            with contextlib.closing(session._reach((session.host, session.port))) as sock:
                self.assertGreater(sock.gettimeout(), 50)


class TheFifteenthReview(Base):
    """What the fifteenth review of it found."""

    def test_a_tool_that_fails_after_its_work(self):
        self.settings(find=trackers.FIND)
        self.far.after = {"add_task": "the second step failed", "log": "x"}
        self.ask()
        tracker.want_progress(self.config, "a", "A.", NOW)
        for n in range(12):
            self.pass_(NOW + n * 660)
        self.assertEqual(len(self.far.open_tasks()), 1)
        self.assertEqual(self.far.lines, ["A."])
        tracker.settled(self.config, "q1", NOW + 3 * HOUR)
        self.pass_(NOW + 3 * HOUR)
        self.assertEqual(self.far.open_tasks(), [])

    def test_a_tool_s_error_with_no_way_to_look_is_told_at_once(self):
        self.far.refuse = "the shelf is full"
        self.ask()
        for h in range(3):
            self.pass_(NOW + h * HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("the shelf is full", self.letters()[0])
        self.assertIn("may be up there too", self.letters()[0])
        self.assertEqual(sum(m == "tools/call" for m, _ in self.far.asked), 1)

    def test_a_tool_s_error_is_marked_as_its_own(self):
        self.far.refuse = "no"
        with tracker.client(self.config) as session, self.assertRaises(trackermcp.Refused) as problem:
            session.call("add_task", {"title": "t"})
        self.assertTrue(problem.exception.ran)

    def test_a_plain_text_is_the_result(self):
        got = {"structuredContent": {"result": "T-1"}, "content": [{"type": "text", "text": "T-1"}]}
        with tracker.client(self.config) as session, mock.patch.object(session, "ask", lambda *a: got):
            answer = session.call("add_task", {})
        self.assertEqual([tracker.pick(answer, "result"), tracker.pick(answer, "text")], ["T-1", "T-1"])

    def test_a_secret_file_in_whatever_it_is_written(self):
        word = "pl\u00e4in" + "words"
        line = "DB_PASSWORD=%s\n" % word
        for raw in (line.encode("utf-16"), line.encode("latin-1"), line.encode("utf-8-sig"), line.encode("utf-16-le"),
                    ("# a comment\n" * 30000 + line).encode("utf-8"), b"#" * (5 * 1024 * 1024)):
            with self.subTest(raw=raw[:20], size=len(raw)):
                with open(os.path.join(self.tmp, ".env"), "wb") as h:
                    h.write(raw)
                self.assertIn("secret files", outgoing.refusal(self.config, "it is %s here" % word) or "")


class TheSixteenthReview(Base):
    """What the sixteenth review of it found."""

    def says(self, *texts):
        got = {"content": [{"type": "text", "text": t} for t in texts]}
        with tracker.client(self.config) as session, mock.patch.object(session, "ask", lambda *a: got):
            return session.call("find_tasks", {})

    def test_a_list_sent_as_a_text_for_each_row(self):
        one, two = '{"id": "A", "notes": "ref abcdef"}', '{"id": "B"}'
        for texts, ids in (((), []), ((one,), ["A"]), ((one, two), ["A", "B"]), (("[%s, %s]" % (one, two),), ["A", "B"])):
            with self.subTest(texts=texts):
                answer = self.says(*texts)
                self.assertEqual([r["id"] for r in tracker.pick(answer, "result")], ids)
                for path in ("0.id", "result.0.id"):
                    self.assertEqual(tracker.pick(answer, path), ids[0] if ids else tracker.NOTHING)
                    self.assertEqual(tracker._found(answer, path, "abcdef"), "A" if ids else tracker.NOTHING)
        self.assertEqual(tracker.pick(self.says(one), "id"), "A")
        self.assertEqual(tracker.pick(self.says("T-1"), "result"), "T-1")
        self.assertEqual(tracker.pick(self.says("one", "two"), "text"), "one\ntwo")

    def test_an_id_that_is_blank_is_none(self):
        self.settings(find=trackers.FIND)
        self.far.run, run = (lambda name, a: {"task": {"id": " "}} if name == "add_task" and run(name, a) else run(name, a)), self.far.run
        self.ask()
        self.pass_()
        self.assertEqual(self.cards("q1", up=True), [])
        self.pass_(NOW + 11 * MIN)
        self.assertEqual([c["id"] for c in self.cards("q1", up=True)], ["T-1"])

    def test_a_key_file_in_no_other_s_place(self):
        for where in ("_tools/his.key", "_tools/monitor/front-door.key", "_tools/mcp/secret.env", "_tools/kit/t.key",
                      "_tools/tracker/in/t.key"):
            with self.subTest(where=where), self.assertRaises(factory_config.ConfigError):
                self.settings(more='key_file = "%s"' % where)


class TheSeventeenthReview(Base):
    """What the seventeenth review of it found."""

    def test_an_answer_that_is_no_text(self):
        rows = [{"id": "A", "notes": "ref abcdef"}]

        def says(**got):
            with tracker.client(self.config) as session, mock.patch.object(session, "ask", lambda *a: got):
                return session.call("find_tasks", {})
        for path in ("0.id", "result.0.id"):
            self.assertEqual(tracker._found(says(content=[], structuredContent=rows), path, "abcdef"), "A")
            with self.assertRaises(trackermcp.Refused):
                tracker._found(says(content=[{"type": "resource", "resource": {}}]), path, "abcdef")
            self.assertIs(tracker._found(says(content=[], structuredContent=[]), path, "abcdef"), tracker.NOTHING)

    def test_a_search_that_does_not_say_which(self):
        self.settings(find=trackers.FIND)
        self.far.lose = 1
        self.ask()
        self.pass_()
        for t in self.far.tasks:
            t["id"] = ""
        self.pass_(NOW + 11 * MIN)
        self.assertEqual(self.cards("q1", up=True), [])


class TheEighteenthReview(Base):
    """What the eighteenth review of it found."""

    def test_a_server_s_own_error_may_come_after_the_work(self):
        for code, times in ((-32001, 1), (-32000, 1), (7, 1), (None, 1), (-32602, 3)):
            with self.subTest(code=code):
                self.far.asked.clear()
                self.far.fails = {"add_task": (200, code), "log": (200, code)}
                self.ask(key="q%s" % code)
                tracker.want_progress(self.config, "day%s" % code, "A.", NOW)
                for n in range(3):
                    self.pass_(NOW + n * 6 * MIN)
                self.assertEqual(sum(m == "tools/call" for m, _ in self.far.asked), 2 * times)
                tracker.settled(self.config, "q%s" % code, NOW)


class TheNineteenthReview(Base):
    """What the nineteenth review of it found."""

    def test_the_letter_names_the_one_that_is_to_come_down(self):
        self.ask(title="Old title")
        self.pass_()
        self.ask(title="New title", now=NOW + 1)
        self.far.refuse, self.far.unrun = "no", True
        for h in range(1, 6):
            self.pass_(NOW + h * 6 * MIN)
        told = self.letters()[0]
        self.assertIn("Old title (T-1 on your tracker)", told)
        self.assertNotIn("## New title\n\nIt is settled", told)

    def test_as_the_tracker_is_taken_out_too(self):
        self.ask(title="Old title")
        self.pass_()
        self.ask(title="New title", now=NOW + 1)
        tracker.settled(self.config, "q1", NOW + 2)
        self.settings(tables="")
        self.pass_(NOW + 3)
        self.assertIn("Old title (T-1 on your tracker)", self.letters()[0])

    def test_a_password_in_an_address_as_it_is_and_as_it_is_spelled(self):
        with open(os.path.join(self.tmp, ".env"), "w") as h:
            h.write("SHOP=db://u:plain%40" + "words@db/x\n")
        for said in ("plain%40words", "plain@words"):
            self.assertIn("secret files", outgoing.refusal(self.config, "it is %s here" % said) or "")

    def test_what_a_stopped_command_left_is_cleared(self):
        import never_served
        names, real = [], os.replace
        with mock.patch.object(tracker.os, "replace", lambda a, b: (names.append(a), real(a, b))):
            path = tracker.put_key(self.config, trackers.KEY)
        self.assertTrue(never_served.secret_name(os.path.basename(names[0])))
        with open(names[0].replace(str(os.getpid()), "1"), "w") as h:
            h.write("x")
        tracker.put_key(self.config, trackers.KEY)
        self.assertEqual([n for n in os.listdir(os.path.dirname(path)) if "tmp" in n], [])


class TheTwentiethReview(Base):
    """What the twentieth review of it found."""

    def test_a_path_into_the_data_as_the_project_writes_it(self):
        for text in ("see data/orders/2026.csv", "in ./data/x", "`data/a`"):
            self.assertIn("folders", outgoing.refusal(self.config, text) or "", text)
        for text in ("the input/output data / figures", "docs/data/x", "metadata/x", "data/ is full"):
            self.assertIsNone(outgoing.refusal(self.config, text), text)


class TheTwentyFirstReview(Base):
    """What the twenty-first review of it found."""

    def test_another_account_at_the_same_address(self):
        self.ask()
        self.pass_()
        self.far.tasks.clear()
        self.assertEqual(tracker.main(["afresh"], out=io.StringIO()), 0)
        self.pass_(NOW + 1)
        self.pass_(NOW + 2)
        self.assertEqual([t["title"] for t in self.far.open_tasks()], ["Which paint?"])

    def test_a_restore_point_copies_nothing_of_the_tracker_s(self):
        import wayback
        folder = os.path.join(self.tmp, "_tools", "tracker")
        os.makedirs(folder, exist_ok=True)
        left = [os.path.join(folder, n) for n in ("old.key", "tracker.key.99.tmp.key", "posts.json.tmp")]
        for path in left:
            with open(path, "w") as h:
                h.write("x")
        self.assertLessEqual(set(left), wayback.owner_records(self.config))
        new = os.path.join(folder, "new.key")
        with open(new, "w") as h:
            h.write("x")
        point = {"owner_records": left, "owner_folders": wayback.owner_folders(self.config)}
        self.assertIn(new, wayback._kept_under(point, os.path.join(self.tmp, "_tools")))

    def test_a_route_or_a_folder_of_the_project_is_no_home(self):
        for text in ("GET /users/42 answers 404", "src/users/a.py", "src/home/a.py", "docs/Users/x"):
            self.assertIsNone(outgoing.refusal(self.config, text), text)
        for text in ("/home/ann/x", "file:///home/ann", "in /Users/ann/x", "c:\\users\\ann"):
            self.assertIn("folders", outgoing.refusal(self.config, text) or "", text)


class WithNoTracker(Base):
    def test_the_notices_go_to_the_owner_s_mailbox_and_health_says_since_when(self):
        self.settings(tables="")
        self.ask()
        self.pass_()
        self.pass_(NOW + HOUR)
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("Which paint?", self.letters()[0])
        self.assertIn("No tracker is set", self.letters()[0])
        self.assertIn("no tracker is set since", self.health()["text"])
        self.assertEqual(self.health()["tone"], "")
        self.ask(text="Changed.", now=NOW + 2 * HOUR)
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual(len(self.letters()), 2)
        tracker.settled(self.config, "q1", NOW)
        self.assertEqual(tracker.read(tracker.posts_path(self.config))["posts"], {})
        self.settings()
        self.pass_(NOW + 3 * HOUR)
        self.assertEqual(self.far.tasks, [])

    def test_a_watcher_s_turn_says_it_first(self):
        self.settings(tables="")
        self.assertTrue(tracker.due(self.config, NOW))
        self.pass_()
        self.assertFalse(tracker.due(self.config, NOW))


class WhatLeaves(Base):
    def test_a_planted_secret_stays_in_the_factory(self):
        with open(os.path.join(self.tmp, ".env"), "w") as h:
            h.write("SHOP_PASSWORD=plainwords\nMODE=production\n")
        self.ask(text="Use plainwords to sign in?")
        self.pass_()
        self.pass_(NOW + HOUR)
        self.assertEqual(self.far.asked[-1][0], "server/discover")
        self.assertEqual(self.far.tasks, [])
        self.assertEqual(len(self.letters()), 1)
        self.assertIn("one of the factory's secret files", self.letters()[0])
        self.ask(text="Which sign-in?", now=NOW + HOUR)
        self.pass_(NOW + HOUR)
        self.assertEqual(len(self.far.tasks), 1)

    def test_the_kinds(self):
        no = lambda text: outgoing.refusal(self.config, text)          # noqa: E731
        for text, kind in (("write to ann@example.invalid", "email"), ("call +1 212 555 0100", "phone"),
                           ("call (212) 555-0100", "phone"), ("on 10.1.2.3 it fails", "host"), ("at fd00::1:2", "host"),
                           ("see /%s/ann/notes" % "home", "path"), ("see %s/vault" % self.tmp, "path"), ("in ~/shop", "path"),
                           ("a | 1 | b | c\nd | 2 | e | f\ng | 3 | h | i", "rows"), ("password = hunter-two", "key"),
                           ("the key is " + trackers.KEY, "secret files")):
            with self.subTest(text=text):
                self.assertIn(kind, no(text) or "")
                self.assertNotIn(text, no(text))
        for text in ("p1-t1501-wo3-store-the-piece-tests waits since 2027-01-15 09:10", "bin/floor.py::test_a", "a::b of face::on",
                     "10,187 passed at 12:30:45", "v2.0.0 and v21.11 of 2026-12-29", "carried forward:: p1-t2", "MODE, one, two, 3",
                     "1. paint it\n2. leave it\n3. ask again"):
            with self.subTest(text=text):
                self.assertIsNone(no(text))


class ForACallerThatWaits(Base):
    def test_notice_says_whether_it_is_up(self):
        put = lambda **k: tracker.notice(self.config, "d1", "The kit was mended", "One line changed.", **k)     # noqa: E731
        self.assertTrue(put(now=NOW))
        self.assertTrue(put(now=NOW))
        self.assertEqual(len(self.far.tasks), 1)
        self.assertFalse(put(to="kit", now=NOW))           # no [tracker.kit]
        self.far.stop()
        self.assertFalse(tracker.notice(self.config, "d2", "t", "x", now=NOW))
        self.assertFalse(tracker.lost(self.config, "d2"))
        self.far.start()
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual((len(self.far.tasks), self.letters()), (1, []), "its caller does its own telling")
        tracker.settled(self.config, "d1", NOW)
        self.pass_(NOW + 2 * HOUR)
        self.assertEqual(self.far.open_tasks(), [])

    def test_one_lost_is_said_to_be_and_not_sent_again(self):
        self.far.lose = 1
        self.assertFalse(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        self.assertTrue(tracker.lost(self.config, "d1"))
        self.assertFalse(tracker.notice(self.config, "d1", "t", "x", now=NOW))
        self.assertEqual(len(self.far.tasks), 1)

    def test_the_kit_s_own_place(self):
        kit = '\n[tracker.kit]\ntool = "add_task"\nargs = { title = "{title}", notes = "{text}", labels = ["kit"] }\n'
        self.settings(rest=kit)
        for text in ("one", "another"):
            self.assertTrue(tracker.notice(self.config, "f1", "A fault", text, to="kit", now=NOW))
        self.assertEqual([t["labels"] for t in self.far.tasks], [["kit"]])

    def test_a_secret_is_refused_it_too(self):
        self.assertFalse(tracker.notice(self.config, "d1", "t", "write to ann@example.invalid", now=NOW))
        self.assertEqual(self.far.tasks, [])


class TheOwnersCommands(Base):
    def run_(self, *argv, caller=None, key=trackers.KEY, more=None):
        out, err = io.StringIO(), io.StringIO()
        import factorycli
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        with mock.patch.dict(os.environ, dict(env, **(more or {})), clear=True), mock.patch.object(
                fleetlib, "claude_ancestor", lambda *a, **k: caller), mock.patch.object(
                sys, "stdin", io.StringIO(key + "\n")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = factorycli.main(["tracker"] + list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_the_key_is_kept_and_never_shown(self):
        path = self.config.at_root(self.config.tracker["key_file"])
        os.unlink(path)
        code, out, err = self.run_("key", key="a-new-key")
        self.assertEqual(code, 0, err)
        kept = lambda: subprocess.run(["cat", path], capture_output=True, text=True).stdout          # noqa: E731
        self.assertEqual((kept(), oct(os.stat(path).st_mode & 0o777), oct(os.stat(os.path.dirname(path)).st_mode & 0o777)),
                         ("a-new-key\n", "0o600", "0o700"))
        self.assertNotIn("a-new-key", out + err)
        for bad in ("", "two words"):
            self.assertEqual(self.run_("key", key=bad)[0], 2)
        self.assertEqual(kept(), "a-new-key\n")

    def test_no_agent_runs_them(self):
        for command in ("key", "check", "status"):
            code, out, err = self.run_(command, caller="claude (pid 7)", key="stolen")
            self.assertEqual(code, 2)
            self.assertIn("refused", err)
            self.assertEqual(self.run_(command, key="stolen", more={"CLAUDECODE": "1"})[0], 2, "detached from its session")
        self.assertEqual(tracker.key_of(self.config), trackers.KEY)

    def test_check_tries_every_tool_named_and_posts_nothing(self):
        self.settings(find=trackers.FIND, rest=trackers.INBOX)
        code, out, err = self.run_("check")
        self.assertEqual(code, 0, out + err)
        self.assertIn("deliveries waiting: 0", out)
        self.assertEqual([c[0] for c in self.far.calls], ["find_tasks"])
        self.settings(tables=trackers.SETTINGS.format(port=self.far.port, find="", more="").replace('"log"', '"nope"').replace(
            'labels =', 'tags ='))
        code, out, err = self.run_("check")
        self.assertEqual(code, 1)
        self.assertIn("progress: nope: the tracker has no such tool", out)
        self.assertIn("it takes no tags", out)

    def test_status(self):
        self.ask()
        self.pass_()
        self.assertIn("q1: up", self.run_("status")[1])


class TheInbox(Base):
    def test_a_delivery_is_listed_fetched_and_closed(self):
        self.settings(rest=trackers.INBOX)
        self.far.tasks = [{"id": "T-9", "title": "A plan", "notes": "# Plan\n\ncafé\n", "done": False, "labels": ["for-the-vault"],
                           "by": "Owner", "said": None}]
        with tracker.client(self.config) as session:
            self.assertEqual(tracker.deliveries(self.config, session), [{"id": "T-9", "title": "A plan", "by": "Owner"}])
            self.assertEqual(tracker.fetch(self.config, session, "T-9"), "# Plan\n\ncafé\n".encode())
            tracker.close(self.config, session, "T-9", "delivered")
            self.assertEqual(tracker.deliveries(self.config, session), [])
        self.assertEqual(self.far.tasks[0]["said"], "delivered")


class TheSettings(Base):
    def refused(self, why, old, new, **k):
        with self.assertRaises(factory_config.ConfigError) as got:
            self.settings(tables=trackers.SETTINGS.format(port=self.far.port, find=k.get("find", ""), more="").replace(old, new)
                          + k.get("rest", ""))
        self.assertIn(why, str(got.exception))

    def test_a_wrong_table_is_refused_whole(self):
        self.refused("the one adapter", '"mcp"', '"rest"')
        self.refused("adapter is not set", 'adapter = "mcp"', "")
        self.refused("is https", "http://127.0.0.1", "http://tracker.example.invalid")
        self.refused("is the tracker's address", "http://127.0.0.1", "127.0.0.1")
        self.refused("progress is required", "[tracker.progress]", "[tracker.kit]")
        self.refused("uses {who}", "{title}", "{who}")
        self.refused("must use {text}", "{text}", "words")
        self.refused("notice needs id", 'id = "task.id"', "")
        with self.assertRaises(factory_config.ConfigError):
            self.settings(tables=trackers.SETTINGS.format(port=1, find="", more="").replace("ref {key}", "").replace("{id}", "{key}"))
        self.refused("is no setting", 'id = "task.id"', 'ident = "task.id"')
        self.refused("is no setting of the tracker's", "[tracker.takedown]", "[tracker.takedwon]")
        self.refused("must use {key} for find", 'ref {key}", labels', '", labels', find=trackers.FIND)
        self.refused("come together", "x", "x", rest=trackers.INBOX.split("[tracker.close]")[0])
        self.refused("<layout.tools_dir>/tracker", 'adapter = "mcp"', 'adapter = "mcp"\nkey_file = "%s/mail/key"' % self.tmp)
        self.refused("timeout_seconds", 'adapter = "mcp"', 'adapter = "mcp"\ntimeout_seconds = 0')

    def test_a_key_in_the_address(self):
        self.settings(tables=trackers.SETTINGS.format(port=self.far.port, find="", more='key_header = ""').replace("/mcp", "/{key}/mcp"))
        session = tracker.client(self.config)
        self.assertEqual((session.target, session.header), ("/%s/mcp" % trackers.KEY, None))
        self.assertNotIn(trackers.KEY, session.clean("no /%s/mcp here" % trackers.KEY))


@unittest.skipUnless(importlib.util.find_spec("mcp") and importlib.util.find_spec("uvicorn"), "the mcp package is not installed")
class AgainstTheRealLibrary(Base):
    SERVER = """
import sys
from mcp.server.mcpserver import MCPServer
server = MCPServer("tasks")
tasks = []
@server.tool()
def add_task(title: str, notes: str, labels: list[str]) -> dict:
    tasks.append({"id": len(tasks) + 1, "title": title, "done": False}); return {"task": tasks[-1]}
@server.tool()
def finish_task(id: int, note: str) -> dict:
    tasks[id - 1]["done"] = True; return {"task": tasks[id - 1]}
@server.tool()
def log(text: str) -> str:
    return "ok"
@server.tool()
def find_tasks() -> dict:
    return {"tasks": tasks}
server.run("streamable-http", host="127.0.0.1", port=int(sys.argv[1]))
"""

    def test_a_notice_up_and_down(self):
        self.far.stop()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        script = os.path.join(self.tmp, "server.py")
        with open(script, "w") as h:
            h.write(self.SERVER)
        server = subprocess.Popen([sys.executable, script, str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(server.stderr.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        self.far.port = port
        self.settings()
        until = time.monotonic() + 25
        while time.monotonic() < until:
            with contextlib.suppress(OSError):
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            self.assertIsNone(server.poll(), server.poll() is not None and server.stderr.read())
            time.sleep(0.1)
        self.ask()
        self.assertEqual(self.pass_(), [("tracker", "q1: up")])
        tracker.settled(self.config, "q1", NOW)
        self.assertEqual(self.pass_(), [("tracker", "q1: taken down")])
        with tracker.client(self.config) as session:
            self.assertEqual(session.version, trackermcp.MODERN)
            self.assertEqual([t["done"] for t in session.call("find_tasks", {})["tasks"]], [True])


if __name__ == "__main__":
    unittest.main()
