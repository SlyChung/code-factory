#!/usr/bin/env python3
"""v2.0.0 (part 5, K1): the owner's tracker is a setting. What the factory wants on it goes up once and comes down, through
a day with the tracker down, an answer that takes too long and a post whose reply is lost; the key stays the owner's; nothing
secret leaves; with no tracker the notices go to the owner's mailbox.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_tracker.py'
"""
import contextlib
import importlib.util
import io
import json
import os
import socket
import subprocess
import sys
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
from trackerbase import HOUR, MIN, NOW, Base  # noqa: E402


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

    def test_a_post_whose_record_cannot_be_written_is_sent_at_the_next_pass(self):
        tracker.want_progress(self.config, "day-0", "None yet.", NOW - 1)
        self.pass_()
        for what in ("progress", "notice"):
            with self.subTest(what=what):
                if what == "progress":
                    tracker.want_progress(self.config, "day-1", "Two orders finished.", NOW)
                else:
                    self.ask()
                with mock.patch.object(tracker, "_ours", side_effect=OSError("no space")):
                    self.pass_(NOW + 1)
                self.assertEqual((len(self.far.lines), self.far.tasks), (1 + (what == "notice"), []))
                self.pass_(NOW + 11 * 60)
                self.assertEqual((len(self.far.lines), len(self.far.tasks)), (2, what == "notice"))
                self.assertFalse(self.letters())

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
        until = time.monotonic() + 90             # a busy machine takes long to load the library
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

    def test_a_report_with_its_diff_is_read_as_a_report(self):
        """Part 6: what the kit's own files say in public, and its code's own forms, leave; the project's own name for its work does not."""
        self.settings(rest='\n[tracker.kit]\ntool = "add_task"\nargs = { title = "{title}", notes = "{text}" }\n')
        with open(os.path.join(os.path.dirname(BIN), "docs", "fleet-ops.md")) as h:
            line = " " + next(ln for ln in h.read().split("\n") if "`~/" in ln)
        diff = "- **At:** bin/fleetkit.py:1\n\n```diff\n--- a/docs/fleet-ops.md\n+++ b/docs/fleet-ops.md\n@@ -1,2 +1,2 @@\n%s\n+    rows = x[1::2]\n```" % line
        self.assertTrue(tracker.notice(self.config, "r1", "A repair", diff, to="kit", now=NOW))
        self.assertFalse(tracker.notice(self.config, "r2", "A repair", "+    # p3-" + "quillwort-inks waits", to="kit", now=NOW))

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
        until = time.monotonic() + 90             # a busy machine takes long to load the library
        while time.monotonic() < until:
            with contextlib.suppress(OSError):
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            self.assertIsNone(server.poll(), server.poll() is not None and server.stderr.read())
            time.sleep(0.1)
        else:
            self.fail("the library's server did not start in 90 s")
        self.ask()
        self.assertEqual(self.pass_(), [("tracker", "q1: up")])
        tracker.settled(self.config, "q1", NOW)
        self.assertEqual(self.pass_(), [("tracker", "q1: taken down")])
        with tracker.client(self.config) as session:
            self.assertEqual(session.version, trackermcp.MODERN)
            self.assertEqual([t["done"] for t in session.call("find_tasks", {})["tasks"]], [True])


if __name__ == "__main__":
    unittest.main()
