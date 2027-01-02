#!/usr/bin/env python3
"""v2.0.0 (part 5, K2): the desk. What waits on the owner, and what has finished, goes out in the desk's words with the board's
own figures: one notice a thing, updated and never repeated, down when the thing is settled however it was. The kit starts the
desk for that and stops it after; with no desk, no tracker or no words in time, its own words go. Nothing leaves that
outgoing.refusal names, and no figure that is not the board's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_desk.py'
"""
import json
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import session as S  # noqa: E402
import test_v2_0_0_answers as A  # noqa: E402
import trackers  # noqa: E402

NOW, MIN, HOUR = A.NOW, 60, 3600
SECRET = "hunter2-" + "x9" * 6


class Desk(A.Answers):
    desk_table = '\n[agents.desk]\ntype = "desk"\n'
    tables = True

    def setUp(self):
        super().setUp()
        import desk
        import tracker
        self.D, self.T = desk, tracker
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.settings()
        self.running, self.started, self.stopped, self.holds = set(), [], [], "idle"

    def settings(self, more="", rest=""):
        text = '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n' + self.desk_table + rest
        if self.tables:
            text += trackers.SETTINGS.format(port=self.far.port, find="", more=more)
        self.write_config(text)
        os.makedirs(os.path.join(self.root, "mail", "owner"), exist_ok=True)
        if self.tables:
            self.T.put_key(self.config(), trackers.KEY)

    def turn(self, now=NOW, shut=False, post=True, starts=True):
        def start(stem, first):
            self.started.append((stem, first))
            self.running.add(stem)
        got = self.D.desk_pass(self.config(), now, running=lambda s: s in self.running, start=start,
                               stop=lambda s: (self.stopped.append(s), self.running.discard(s)), gate_shut=lambda: shut,
                               holds=lambda s: self.holds, starts=starts)
        if post:
            self.T.flush(self.config(), now)
        return got

    def says(self, *args, kind="desk", now=NOW):
        out = []
        self.D.run(list(args), self.config(), kind, now, out=out.append)
        return "\n".join(out)

    def no(self, *args, kind="desk", now=NOW):
        with self.assertRaises(self.D.Refused) as got:
            self.says(*args, kind=kind, now=now)
        return str(got.exception)

    def word(self, name, title="Which clock should the store read?", text="The store reads one of two clocks.", now=NOW):
        self.says("jobs", now=now)
        return self.says("notice", name, "--title", title, "--text", text, now=now)

    def cards(self):
        return [(t["title"], t["notes"]) for t in self.far.open_tasks()]


class OneNoticeAThing(Desk):
    def test_a_question_goes_up_in_the_desks_words_with_the_boards_lines_under_them(self):
        q = self.ask("--default", "the tick clock", "--choices", "the tick clock | the wall clock")
        self.turn()
        self.assertEqual(self.cards(), [], "it waits for its words")
        self.word(q, now=NOW + MIN)
        self.turn(NOW + 2 * MIN)
        (title, notes), = self.cards()
        self.assertEqual(title, "%s \u00b7 Which clock should the store read?" % q)
        for line in ("The store reads one of two clocks.", "Holds up: %s." % ", ".join(sorted(["p1-t2-builders", self.wo], key=self.D.naming.sort_key)),
                     "Choices: the tick clock (the asker's default); the wall clock.", "Answer: on the factory's dashboard: Board, under To answer."):
            self.assertIn(line, notes)

    def test_with_the_dashboard_off_it_names_the_command(self):
        q, text = self.ask(), open(self.toml).read()
        for off in ("enabled", "handled"):
            with self.subTest(off=off):
                with open(self.toml, "w") as h:
                    h.write(text.replace("[monitor]\n", "[monitor]\n%s = false\n" % off))
                item = self.D.items(self.config(), self.D.read(self.config()))["question " + q]
                self.assertEqual(item["where"], 'in your own terminal: factory board answer %s "<your answer>"' % q)

    def test_ten_questions_in_a_minute_are_one_session_and_ten_notices(self):
        for n in range(10):
            self.b("ask", self.wo, "--to", "owner", "--question", "Question number %d?" % n, "--where", "the first read") if n == 0 else \
                self.raise_gap()
            self.turn(NOW + 6 * n)
        self.assertEqual(self.started, [], "they are let settle")
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.started), 1)
        names = [r["id"] for r in self.A.on_board(self.config())]
        self.assertEqual(len(names), 10)
        shown = self.says("jobs")
        for name in names:
            self.assertIn("factory desk notice %s " % name, shown)
            self.word(name, now=NOW + 4 * MIN)
        self.assertEqual(self.says("jobs"), "nothing waits for words")
        for n in range(4):
            self.turn(NOW + (5 + n) * MIN)
        self.assertEqual(len(self.cards()), 10)
        self.assertEqual(len([c for c in self.far.calls if c[0] == "add_task"]), 10, "none twice")
        self.assertEqual(len(self.started), 1)

    def test_a_question_settled_before_its_notice_is_up_never_goes_up(self):
        q = self.ask("--default", "the tick clock")
        self.turn()
        self.give("question", q, "the tick clock")
        self.assertIn("no more", self.no("notice", q, "--title", "t", "--text", "w"))
        self.turn(NOW + 3 * MIN)
        self.assertEqual((self.far.tasks, self.started), ([], []))

    def test_words_written_before_it_has_settled_wait_for_that(self):
        gap = self.raise_gap("--default", "a tick")
        self.turn()
        self.word(gap, now=NOW + 10)
        self.turn(NOW + 20)
        self.assertEqual(self.far.calls, [])
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.cards()), 1)

    def test_worded_and_settled_before_the_pass_that_would_post_it(self):
        q = self.ask("--default", "the tick clock")
        self.turn(post=False)
        self.word(q)
        self.give("question", q, "the tick clock")
        self.turn(NOW + MIN)
        self.assertEqual(self.far.tasks, [])

    def test_it_comes_down_however_it_was_settled(self):
        q, gap = self.ask("--default", "the tick clock"), self.raise_gap()
        self.turn()
        self.word(q)
        self.word(gap)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.cards()), 2)
        self.give("question", q, "the wall clock")
        self.board.gap(self.vault, ["close", gap, "--by", "co-3"], "keeper", NOW + 90)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cards(), [])

    def test_a_gap_raised_again_asking_something_else_gets_new_words_and_one_notice(self):
        gap = self.raise_gap("--default", "a tick")
        self.turn()
        self.word(gap)
        self.turn(NOW + 2 * MIN)
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save_many(self.vault, rec, [("gaps", dict(rec.gaps[gap], default="a second"))], "keeper", NOW + 120, "gap", {})
        self.turn(NOW + 121)
        self.assertEqual(len(self.cards()), 1, "the one up stays until the new words are there")
        self.assertIn("default: a second", self.says("jobs"))
        self.word(gap, title="A second, or a tick?", now=NOW + 3 * MIN)
        self.turn(NOW + 5 * MIN)
        (title, notes), = self.cards()
        self.assertIn("A second, or a tick?", title)
        self.assertIn("a second (the asker's default)", notes)

    def test_words_for_what_it_asked_before_are_not_taken(self):
        gap = self.raise_gap("--default", "a tick")
        self.turn()
        self.says("jobs")
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save_many(self.vault, rec, [("gaps", dict(rec.gaps[gap], default="a second"))], "keeper", NOW + 9, "gap", {})
        self.assertIn("not what you were shown", self.no("notice", gap, "--title", "A tick?", "--text", "They ask for a tick."))

    def test_what_it_holds_changes_with_no_new_words(self):
        q = self.ask("--default", "the tick clock")
        self.turn()
        self.word(q)
        self.turn(NOW + MIN)
        with mock.patch.object(self.A, "on_board", side_effect=lambda c, letters=False, real=self.A.on_board: [
                dict(r, holds=["wo99"]) for r in real(c, letters)]):
            self.turn(NOW + 2 * MIN)
            self.assertEqual(self.says("jobs"), "nothing waits for words")
        (_, notes), = self.cards()
        self.assertIn("Holds up: wo99.", notes)

    def test_a_line_that_changes_while_a_post_is_unanswered_loses_no_notice_and_files_no_second_letter(self):
        T, c = self.T, self.config()
        with T.record(c) as r:
            post = T._want(r, "question q9", "q9", "Holds up: a.", NOW)
            r["posts"]["question q9"].update(mailed=T.digest(post), cards=[{"token": "x", "digest": T.digest(post), "t": NOW}])
        for text in ("Holds up: a, b.", "Holds up: a, b, c."):
            T.want_notice(c, "question q9", "q9", text, NOW + HOUR, same=True)
            self.assertFalse(T._to_mail(c, T._entry(c, "question q9"), NOW + 9 * HOUR), text)
        for n in range(4):
            T.flush(c, NOW + 2 * HOUR + n * 40 * MIN)
        self.assertEqual([n.split("\n")[0] for _, n in self.cards()], ["Holds up: a, b, c."])

    def test_one_source_that_cannot_be_read_silences_no_other_and_keeps_no_session_up(self):
        import fleetruns
        q = self.ask()
        self.turn()
        self.word(q)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 4 * MIN)
        self.running.add("desk")
        with self.D.record(self.config()) as got:
            got["session"] = {"since": NOW, "name": self.config().session("desk")}
        row = {"id": "2027-01-01-builders-t2-soak", "path": "/nowhere.md", "running": None, "problem": None, "number": 5, "purpose": "soak the store", "from": "builders",
               "task": "p1-t2-builders", "held": None}
        with mock.patch.object(fleetruns, "entries", lambda config, owner=None: [row]), \
                mock.patch.object(self.A, "on_board", side_effect=OSError("cannot be read")):
            for m in (90, 160, 161):
                with self.assertRaises(OSError):
                    self.turn(NOW + m * MIN)
                self.T.flush(self.config(), NOW + m * MIN)
        self.assertEqual(sorted(t.split(" ")[0] for t, _ in self.cards()), [q, "run5"])
        self.assertIn("desk", self.stopped)

    def test_the_desk_words_the_rest_when_one_source_cannot_be_read(self):
        import fleetruns
        q = self.ask()
        self.turn()
        for source, broken in ((self.A, "in_vault"), (fleetruns, "entries")):
            with self.subTest(broken=broken), mock.patch.object(source, broken, side_effect=OSError("cannot be read")):
                with self.D.record(self.config()) as got:
                    got["items"]["question " + q].pop("said", None)
                said = self.says("jobs")
                self.assertIn("not read just now (OSError)", said)
                self.assertIn(q + ", a question", said)
                self.assertIn("not read just now", self.says("jobs", kind=None))
                self.says("notice", q, "--title", "Which clock?", "--text", "The store reads one of two clocks.")

    def test_half_a_secret_at_the_cut_of_a_long_text_stays_in(self):
        with open(os.path.join(self.root, ".env"), "w") as h:
            h.write("SHOP_PASSWORD=velvetmarmaladeharbour\n")
        self.desk_table = ""
        self.settings()
        self.b("ask", self.wo, "--to", "owner", "--question", "aaaaaaaaaaaaaaaaaaaaa " * 67 + "aaaaa velvetmarmaladeharbour and more", "--where", "the login")
        for m in (0, 3, 6):
            self.turn(NOW + m * MIN)
        self.assertEqual(self.cards(), [])
        self.assertIn("'held'", repr(self.T.read(self.T.posts_path(self.config()))["posts"]))

    def test_a_question_goes_up_once_the_secret_past_its_cut_is_out(self):
        with open(os.path.join(self.root, ".env"), "w") as h:
            h.write("SHOP_PASSWORD=velvetmarmaladeharbour\n")
        self.desk_table = ""
        self.settings()
        note = os.path.join(self.vault, "Questions", "p1-clock", "Which zone.md")
        os.makedirs(os.path.dirname(note), exist_ok=True)
        head, _, tail = A.NOTE.split("default::")[0].partition("\n---\n")
        for m, end, up in ((0, "velvetmarmaladeharbour", 0), (3, "velvetmarmaladeharbour", 0), (6, "the usual one", 1), (9, "the usual one", 1)):
            with open(note, "w") as h:
                h.write(head + "\n---\n" + "aaaaaaaaaaaaaaaaaaaaa " * 80 + end + "\n" + tail)
            self.turn(NOW + m * MIN)
            self.assertEqual(len(self.cards()), up, (m, self.D.read(self.config())["items"]))

    def test_one_line_of_data_in_a_long_text_is_no_rows_of_it(self):
        self.desk_table = ""
        self.settings()
        self.b("ask", self.wo, "--to", "owner", "--question", "Which of these?\n{\"clock\": \"tick\"}\n" + "aaaaaaaaaaaaaaaaaaaaa " * 80, "--where", "the login")
        for m in (0, 3, 6):
            self.turn(NOW + m * MIN)
        self.assertEqual(len(self.cards()), 1)

    def test_a_goal_named_anew_takes_no_notice_down(self):
        note = os.path.join(self.vault, "Questions", "p1-clock", "Which zone.md")
        os.makedirs(os.path.dirname(note), exist_ok=True)
        with open(note, "w") as h:
            h.write(A.NOTE.split("default::")[0])
        self.turn()
        self.turn(NOW + 90 * MIN)
        before = self.cards()
        self.assertEqual(len(before), 1, before)
        for n, (was, now_) in enumerate((("p1-clock", "p1-clock1"), ("p1-clock1", "Later"), ("Later", "p1-door"))):
            os.rename(os.path.join(self.vault, "Questions", was), os.path.join(self.vault, "Questions", now_))
            self.turn(NOW + (92 + n) * MIN)
            self.assertEqual(len(self.cards()), 1, now_)

    def test_a_goal_that_takes_a_settled_ones_name_leaves_no_card_behind(self):
        at = lambda goal: os.path.join(self.vault, "Questions", goal, "Which zone.md")  # noqa: E731
        for goal, more in (("p1-clock1", ""), ("p1-clock2", " in winter")):
            os.makedirs(os.path.dirname(at(goal)), exist_ok=True)
            with open(at(goal), "w") as h:
                h.write(A.NOTE.split("default::")[0] + more)
        self.turn()
        self.turn(NOW + 90 * MIN)
        self.assertEqual(len(self.cards()), 2)
        self.far.fails["finish_task"] = (500, -32603)
        os.unlink(at("p1-clock1"))
        self.turn(NOW + 91 * MIN)
        os.rename(at("p1-clock2"), at("p1-clock1"))
        self.turn(NOW + 92 * MIN)
        self.far.fails.clear()
        for m in range(100, 800, 50):
            self.turn(NOW + m * MIN)
        self.assertEqual(len(self.cards()), 1)
        os.unlink(at("p1-clock1"))
        for m in range(800, 1200, 50):
            self.turn(NOW + m * MIN)
        self.assertEqual(self.cards(), [])

    def test_the_trackers_record_begun_anew_has_every_notice_again(self):
        q = self.ask()
        self.turn()
        self.word(q)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.cards()), 1)
        os.unlink(self.T.posts_path(self.config()))
        self.far.tasks[:] = []
        self.turn(NOW + 6 * MIN)
        self.assertEqual(len(self.cards()), 1)

    def test_a_pass_that_fails_is_on_health_until_one_runs_through(self):
        import fleetwatch
        self.ask()
        self.turn()
        with open(self.D.path(self.config()), "w") as h:
            h.write("{")
        self.addCleanup(fleetwatch.FAILING.clear)
        fleetwatch.desk_pass(self.config(), NOW + MIN)
        said = self.T.health_at(self.T.posts_path(self.config()))
        self.assertEqual(said["tone"], "red")
        self.assertIn("what waits on the owner cannot be read whole", said["text"])
        os.unlink(self.D.path(self.config()))
        fleetwatch.desk_pass(self.config(), NOW + 2 * MIN)
        self.assertNotIn("cannot be read", (self.T.health_at(self.T.posts_path(self.config())) or {"text": ""})["text"])

    def test_a_long_text_says_that_it_is_cut(self):
        self.assertTrue(self.D._item("k", "gap", "gap1", "x" * 1501)["what"].endswith("(cut here: the rest is where you answer it)"))
        self.assertEqual(self.D._item("k", "gap", "gap1", "x" * 1500)["what"], "x" * 1500)
        for text, kept in (("x " * 745 + "a secretword", "x " * 745 + "a"), ("x " * 745 + "secretword more", "x " * 745 + "secretword"),
                           ("x" * 1490 + " secretwor more", "x" * 1490 + " secretwor"[:10])):
            self.assertEqual(self.D._item("k", "gap", "gap1", text + " y" * 20)["what"], kept.rstrip() + self.D.CUT, text[-20:])

    def test_the_desks_clean_words_of_a_long_text_go_up_whatever_the_text_holds(self):
        q = self.b("ask", self.wo, "--to", "owner", "--question", "Which? " + "aaaaaaaaaaaaaaaaaaaaa " * 70 + "| a | b |\n|---|---|\n| 1 | 2 |",
                   "--where", "the login").stdout.split()[0]
        self.turn()
        self.word(q, "Which figures?", "The builders have two sets.")
        self.turn(NOW + 3 * MIN)
        self.assertEqual([t for t, _ in self.cards()], [q + " \u00b7 Which figures?"])

    def test_two_of_the_vaults_questions_of_one_title_are_two_notices(self):
        for goal in ("p1-clock1", "p1-door"):
            os.makedirs(os.path.join(self.vault, "Questions", goal), exist_ok=True)
            with open(os.path.join(self.vault, "Questions", goal, "Which zone.md"), "w") as h:
                h.write(A.NOTE.split("default::")[0])
        mine = {k: i["name"] for k, i in self.D.items(self.config(), self.D.read(self.config())).items() if "Which zone" in k}
        self.assertEqual(mine, {"vault p1-clock1/Which zone": "Which zone (p1-clock1)", "vault p1-door/Which zone": "Which zone (p1-door)"})

    def test_a_question_the_vault_settles_itself_is_not_his(self):
        self.note()
        self.turn()
        self.assertEqual(self.says("jobs"), "nothing waits for words")
        self.write_config(self._extra + "\n[questions]\nprovisional = false\n")
        self.turn()
        self.assertIn("Which clock rings", self.says("jobs"))

    def test_a_run_request_that_runs_with_no_word_of_his_is_no_notice(self):
        row = {"id": "2027-01-01-builders-t2-soak", "path": "/q.md", "running": None, "problem": None, "number": 5, "purpose": "soak",
               "from": "builders", "task": "p1-t2-builders", "held": "after run4"}
        import fleetruns
        import standing
        by_template = {"fields": {"template": "look", "from": "builders", "cwd": "/", "user": "kit"}, "block": "true"}
        window = {"from": "builders", "cwd": "/", "user": "kit", "block": standing.block_print("true"), "closed": None, "until": 4e9, "used": 0, "max": 2}
        plain = {"fields": {"from": "builders", "cwd": "/", "user": "kit"}, "block": "true"}
        look = {"name": "look", "cap": 2}
        with mock.patch.object(fleetruns, "entries", lambda config, owner=None: [row]), mock.patch.object(standing, "never", lambda *a: False):
            for req, t, ran, windows, his in ((by_template, look, 0, [], False), (by_template, dict(look, suspended="exit 1"), 0, [], True),
                                              (by_template, look, 2, [], True), (plain, None, 0, [window], False),
                                              (plain, None, 0, [dict(window, used=2)], True), (plain, None, 0, [], True)):
                with self.subTest(req=req, t=t, ran=ran, windows=windows), mock.patch.object(fleetruns, "parse", lambda c, p: req), \
                        mock.patch.object(standing, "template", lambda c, n: t), mock.patch.object(standing, "runs_today", lambda c, n, now: ran), \
                        mock.patch.object(standing, "open_windows", lambda c, now=None: [w for w in windows if standing.is_open(w, now)]):
                    self.assertEqual([i["name"] for i in self.D._runs(self.config())], ["run5"] if his else [])
                    for state, verdict, stuck in (("waiting", None, False), ("running", None, False), ("denied", "denied", True), ("run", "ran, exit 1", True),
                                                  ("withdrawn", None, True), ("run", "ran, exit 0", False)):
                        with mock.patch.dict(req["fields"], after="run4"), mock.patch.object(fleetruns, "ref_id", lambda *a: "r4"), \
                                mock.patch.object(fleetruns, "followed", lambda *a: "r4"), mock.patch.object(fleetruns, "state_of", lambda *a: (state, verdict, [])):
                            self.assertEqual(len(self.D._runs(self.config())), int(his or stuck), (state, verdict))

    def test_an_order_its_merge_stopped_is_said_at_once_and_comes_down_when_freed(self):
        import board
        q, why = self.wo, "not merged: the scan found what must not enter git: conf.py:2 (commit 0a1b2c3d4e5f): a key, by its shape"

        def stop(rec, o):
            o.update(status="stuck", stuck=why, stuck_by="scan", copy={"space": "store", "name": q})
        board._order_change(self.config().vault_dir, q, "kit", NOW, "test", stop)
        self.turn()
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.started, [], "the kit's own words, and no session for them")
        (title, notes), = self.cards()
        self.assertEqual(title, "%s \u00b7 An order was not merged" % q)
        for said in ("conf.py:2 (commit 0a1b2c3d4e5f): a key, by its shape", "Holds up: p1-t2-builders.", "factory board free %s" % q):
            self.assertIn(said, notes)
        board.free(self.config().vault_dir, q, "owner", NOW)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.cards(), [])
        at = "%s/_copies/store/%s" % (self.config().root, q)

        def red(rec, o):
            o.update(status="stuck", copy={"space": "store", "name": q}, stuck_by="merge",
                     stuck="came back from its merge 3 times; the last: the suite of store: it does not count: it loaded store's module "
                           "clock from /opt/envs/toy/clock.py, not from the copy at %s" % at)
        board._order_change(self.config().vault_dir, q, "kit", NOW, "test", red)
        self.turn(NOW + 5 * MIN)
        self.turn(NOW + 8 * MIN)
        self.assertIn("came back from its merge 3 times. `factory board show %s` says what stopped it" % q, self.cards()[0][1])

    def test_a_run_request_that_waits(self):
        row = {"id": "2027-01-01-builders-t2-soak", "path": "/nowhere.md", "running": None, "problem": None, "number": 5, "purpose": "soak the store for a night",
               "from": "builders", "task": "p1-t2-builders", "held": "after run4"}
        import fleetruns
        with mock.patch.object(fleetruns, "entries", lambda config, owner=None: [row]):
            self.turn()
            self.assertIn("run5, a run request", self.says("jobs"))
            self.word("run5", "A night's soak of the store", "The builders want to run the store for a night.")
            self.turn(NOW + 2 * MIN)
            (title, notes), = self.cards()
            self.assertIn("in your own terminal: factory runs", notes)
            self.assertIn("Holds up: p1-t2-builders.\nIt runs after run4.", notes)
            row["held"] = None
            self.turn(NOW + 150)
            (_, now_), = self.cards()
            self.assertEqual(now_.split("ref ")[0], notes.replace("\nIt runs after run4.", "").split("ref ")[0], "the desk's words stand")
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cards(), [], "run or denied, it is his no more")


class WhatMayGoOut(Desk):
    def test_a_planted_secret_goes_nowhere_whoever_words_it(self):
        with open(os.path.join(self.root, "builders", ".env"), "w") as h:
            h.write("SHOP_PASSWORD=%s\n" % SECRET)
        q = self.b("ask", self.wo, "--to", "owner", "--question", "Is %s still the word for the shop?" % SECRET, "--where", "the login").stdout.split()[0]
        self.turn()
        why = self.no("notice", q, "--title", "The shop's word", "--text", "Is it %s still?" % SECRET)
        self.assertNotIn(SECRET, why)
        self.turn(NOW + 61 * MIN)                                       # the kit's own words hold it too
        self.assertEqual(self.far.tasks, [])
        self.assertNotIn(SECRET, repr(self.far.asked) + repr(self.far.calls))

    def test_the_desk_can_say_it_without_the_secret(self):
        with open(os.path.join(self.root, "builders", ".env"), "w") as h:
            h.write("SHOP_PASSWORD=%s\n" % SECRET)
        q = self.b("ask", self.wo, "--to", "owner", "--question", "Is %s still the word for the shop?" % SECRET, "--where", "the login").stdout.split()[0]
        self.turn()
        self.word(q, "Is the shop's password still the old one?", "The builders could not sign in.")
        self.turn(NOW + 2 * MIN)
        (_, notes), = self.cards()
        self.assertNotIn(SECRET, notes)

    def test_a_figure_that_is_not_the_boards_is_refused(self):
        q = self.ask()
        self.turn()
        self.assertIn("40", self.no("notice", q, "--title", "Which clock?", "--text", "The work is 40% done."))

    def test_words_too_long_empty_or_in_two_lines_of_title(self):
        q = self.ask()
        self.turn()
        for title, text in (("t", "word " * 200), ("t", " "), ("", "w"), ("a\nb", "w"), ("x" * 101, "w")):
            self.assertIn("not taken", self.no("notice", q, "--title", title, "--text", text))
        self.assertIn("a question", self.says("jobs"), "it still waits")


class TheSession(Desk):
    def test_while_none_may_start_the_one_up_is_ended_all_the_same(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN, starts=False)
        self.assertEqual(self.started, [])
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.running, {"desk"})
        self.says("idle", now=NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN, starts=False)
        self.assertEqual((self.running, self.stopped), (set(), ["desk"]))

    def test_started_for_the_job_and_stopped_at_its_idle(self):
        q = self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        self.assertEqual([s for s, _ in self.started], ["desk"])
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.stopped, [])
        self.word(q)
        self.says("idle", now=NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.stopped, ["desk"])
        self.turn(NOW + 6 * MIN)
        self.assertEqual(len(self.started), 1, "nothing waits: no session")

    def test_one_that_never_ends_is_stopped_and_tried_again_later_and_the_kit_says_it_at_last(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 18 * MIN)
        self.assertEqual(self.stopped, ["desk"])
        self.turn(NOW + 20 * MIN)
        self.assertEqual(len(self.started), 1)
        self.turn(NOW + 34 * MIN)
        self.assertEqual(len(self.started), 2)
        self.assertEqual(self.cards(), [])
        self.turn(NOW + 60 * MIN)
        self.turn(NOW + 61 * MIN)
        (title, notes), = self.cards()
        self.assertIn("A question: Which clock does the store read?", title)
        self.assertIn("A question from builders asks: Which clock does the store read?", notes)

    def test_none_is_started_while_the_gate_is_shut_and_the_notice_still_goes(self):
        self.ask()
        self.turn(shut=True)
        self.assertEqual(self.cards(), [], "not settled yet")
        self.turn(NOW + 3 * MIN, shut=True)
        self.assertEqual((self.started, len(self.cards())), ([], 1), "in the kit's words, with no hour's wait for a desk that cannot start")

    def test_while_a_desk_is_up_a_shut_gate_takes_no_words_from_it(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN, shut=True)
        self.assertEqual((len(self.started), self.cards()), (1, []))

    def test_a_goal_or_a_task_named_anew_in_a_question_makes_no_new_one(self):
        q = self.b("ask", self.wo, "--to", "owner", "--question", "Should p1-clock1 wait for p1-t2-builders?", "--where", "the clock").stdout.split()[0]
        self.turn()
        self.word(q, "May p1-clock1 wait?", "The builders ask of p1-t2-builders.")
        self.turn(NOW + 3 * MIN)
        self.board.rename(self.vault, "p1-clock1", "p1-bells", "owner", NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.says("jobs"), "nothing waits for words")
        self.turn(NOW + 6 * MIN)
        ((title, text),) = self.cards()
        self.assertIn("May p1-bells wait?", title)

    def test_nor_a_second_letter_with_no_tracker(self):
        self.tables, self.desk_table = False, ""
        self.settings()
        self.b("ask", self.wo, "--to", "owner", "--question", "Should p1-clock1 wait?", "--where", "the clock")
        for m in (0, 3, 6):
            self.turn(NOW + m * MIN)
        box = os.path.join(self.root, "mail", "owner")
        had = sorted(os.listdir(box))
        self.board.rename(self.vault, "p1-clock1", "p1-bells", "owner", NOW + 7 * MIN)
        for m in (8, 11, 80):
            self.turn(NOW + m * MIN)
        self.assertTrue(had)
        self.assertEqual(sorted(os.listdir(box)), had)

    def test_one_look_that_does_not_find_it_loses_no_session(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        self.running.clear()
        self.turn(NOW + 7 * MIN)
        self.running.add("desk")
        self.turn(NOW + 8 * MIN)
        self.assertEqual(self.stopped, [])
        self.turn(NOW + 18 * MIN)
        self.assertEqual(self.stopped, ["desk"], "its time was over")
        self.turn(NOW + 34 * MIN)
        self.assertEqual(len(self.started), 2)
        self.running.clear()
        self.turn(NOW + 40 * MIN)
        self.turn(NOW + 41 * MIN)
        self.assertNotIn("session", self.D.read(self.config()))
        self.assertEqual(self.stopped, ["desk", "desk"], "and nothing of it is left behind")

    def test_its_session_changes_no_alarm_of_silent_agents(self):
        import fleetwatch
        self.assertIn("desk", self.config().agents)
        config = self.config()
        up = [s for s in config.agents if s != "desk"][:4]
        quiet = up[:2]
        config.watch["alarm_share"] = len(quiet) / float(len(up))
        for alarm in (None, {"since": NOW}):
            with self.subTest(alarm=alarm):
                kinds = []
                st = {"silent": {s: NOW for s in quiet}, "bare": {}, "alarm": alarm, "rollcall": {"t": NOW, "agents": []}, "asked": {}}
                with mock.patch.object(fleetwatch, "record", lambda c, e: kinds.append(e["kind"])), \
                        mock.patch.object(fleetwatch, "monitor_stale", lambda *a: False), mock.patch.object(fleetwatch, "write_report", lambda *a, **k: None):
                    fleetwatch.fleet_alarm(config, st, NOW + HOUR, lambda s: s in up + ["desk"], None, None, lambda: "")
                self.assertEqual(kinds, [] if alarm else ["alarm"])

    def test_a_program_of_the_owners_in_its_session_is_left_alone(self):
        for holds, ended in (("other", []), (None, []), ("idle", ["desk"])):
            with self.subTest(holds=holds):
                self.running, self.started, self.stopped, self.holds = set(), [], [], holds
                with self.D.record(self.config()) as r:
                    r.clear()
                    r.update(session={"since": NOW, "name": self.config().session("desk")}, deliveries={}, items={})
                for m in (5, 6):
                    self.turn(NOW + m * MIN)
                self.assertNotIn("session", self.D.read(self.config()))
                self.assertEqual(self.stopped, ended)
        import agentup
        with mock.patch.object(agentup, "states", lambda: {"shop-desk": agentup.OTHER}), mock.patch("subprocess.run") as run:
            self.D._end("shop-desk")
            run.assert_not_called()
            self.D._end("shop-old")
            run.assert_called_once()

    def test_a_watcher_that_ends_while_it_starts_one_leaves_none_behind(self):
        class Killed(BaseException):
            pass

        def start(stem, first):
            self.running.add(stem)
            raise Killed()
        q = self.ask()
        self.turn()
        with self.assertRaises(Killed):
            self.D.desk_pass(self.config(), NOW + 2 * MIN, running=lambda s: s in self.running, start=start, stop=None, gate_shut=lambda: False)
        self.word(q, now=NOW + 3 * MIN)
        self.says("idle", now=NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.stopped, ["desk"])

    def test_what_is_raised_while_it_is_up_is_worded_at_once(self):
        q = self.ask()
        self.word(q)                              # the watcher has not looked yet
        self.turn(NOW + MIN)
        self.assertEqual(self.cards(), [])
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.cards()[0][0], q + " · Which clock should the store read?")

    def test_the_table_taken_out_ends_the_session_that_is_up(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        name, ended = self.config().session("desk"), []
        self.desk_table = ""
        self.settings()
        for m in (3, 4):
            self.D.desk_pass(self.config(), NOW + m * MIN, end=ended.append)
        self.assertEqual(ended, [name])

    def test_the_table_named_anew_ends_the_session_under_the_old_name(self):
        self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        name, ended, started = self.config().session("desk"), [], []
        self.desk_table = '\n[agents.front]\ntype = "desk"\n'
        self.settings()
        for m in range(3, 9):
            self.D.desk_pass(self.config(), NOW + m * MIN, end=ended.append, running=lambda s: s in started,
                             start=lambda s, first: started.append(s), stop=started.remove, gate_shut=lambda: False)
        self.assertEqual((ended, started), ([name], ["front"]))

    def test_its_charter_names_the_words_the_managed_refusal_takes_for_a_command(self):
        import factorycli
        import fleetkit
        import importlib.util
        kit = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        spec = importlib.util.spec_from_file_location("the_fence", os.path.join(kit, "hooks", "write_fence", "hook.py"))
        fence = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fence)
        words = list(fleetkit.FACTORY_SUBCOMMANDS) + [w for w in factorycli.COMMANDS if fence.VERSIONS_RE.search("the factory %s two" % w)]
        self.assertIn("versions", words)
        with open(os.path.join(kit, "agents", "desk", "charter.md")) as h:
            said = h.read().split("Never write the word factory straight")[1].split(":**")[0]
        self.assertEqual([w for w in words if "-" not in w and not re.search(r"\b%s\b" % w, said)], [])

    def test_the_command_it_is_given_names_the_thing_whatever_its_title(self):
        import shlex
        for name in ('Does "now" mean UTC', "Sam's $clock `x`", "zones?", "a b", "p1-t2-q1"):
            self.assertEqual(shlex.split(self.D._word(name)), [name])
        os.makedirs(os.path.join(self.vault, "Questions", "p1-clock1"), exist_ok=True)
        with open(os.path.join(self.vault, "Questions", "p1-clock1", "Does \"now\" mean UTC.md"), "w") as h:
            h.write(A.NOTE.split("default::")[0])
        self.assertIn("factory desk notice 'Does \"now\" mean UTC' --title", self.says("jobs"))

    def test_what_came_as_a_session_ended_does_not_wait_for_the_next_ones_turn(self):
        q = self.ask()
        self.turn()
        self.turn(NOW + 2 * MIN)
        self.word(q, now=NOW + 3 * MIN)
        self.says("idle", now=NOW + 4 * MIN)
        self.raise_gap()
        self.turn(NOW + 4 * MIN + 30)
        self.turn(NOW + 7 * MIN)
        self.assertEqual((self.stopped, len(self.started)), (["desk"], 2))

    def test_a_fault_with_the_line_of_progress_silences_no_notice(self):
        q = self.ask()
        with mock.patch.object(self.D, "standing", side_effect=KeyError("a part of the record")):
            for m in range(0, 70, 5):
                with self.assertRaises(KeyError):
                    self.turn(NOW + m * MIN)
                self.T.flush(self.config(), NOW + m * MIN)
            self.assertIn("nothing waits", self.says("jobs", now=NOW + 71 * MIN).replace("not read just now (KeyError): the line of progress", "nothing waits"))
        self.assertEqual([t.split(" ")[0] for t, _ in self.cards()], [q])

    def test_no_session_is_started_for_what_cannot_be_read(self):
        q = self.ask()
        self.turn()
        with mock.patch.object(self.A, "on_board", side_effect=OSError("cannot be read")):
            for m in range(2, 60, 2):
                with self.assertRaises(OSError):
                    self.turn(NOW + m * MIN)
        self.assertEqual(self.started, [])
        self.turn(NOW + 61 * MIN)
        self.assertEqual([t.split(" ")[0] for t, _ in self.cards()], [q])

    def test_the_run_log_keeps_no_free_text(self):
        for argv in (["progress", "--text=the shop key is under the mat"], ["progress", "--text", "the shop key", "is under", "the mat"],
                     ["notice", "p1-t2-q1", "--title", "--text", "--text", "key"], ["the shop key"], ["key"], ["refuse", "d1", "--because", "key"],
                     ["notice", "the shop key", "--title=key"]):
            with self.subTest(argv=argv):
                self.assertNotIn("key", " ".join(self.D.log_args(argv)))
        for argv in (["jobs"], ["took", "d1", "--order", "CO-12"], ["accept", "d1", "ab12cd34"]):
            self.assertEqual(self.D.log_args(argv), argv)

    def test_a_session_of_the_owners_own_is_left_alone(self):
        self.running.add("desk")
        self.ask()
        self.turn()
        self.turn(NOW + 30 * MIN)
        self.assertEqual((self.started, self.stopped), ([], []))

    def test_one_that_did_not_start_is_tried_again_after_a_while(self):
        self.ask()
        tries = []
        go = lambda now: self.D.desk_pass(self.config(), now, running=lambda s: False, start=lambda s, first: tries.append(now) or "no",  # noqa: E731
                                          stop=lambda s: None, gate_shut=lambda: False)
        for m in (0, 2, 3, 10, 18):
            go(NOW + m * MIN)
        self.assertEqual(tries, [NOW + 2 * MIN, NOW + 18 * MIN])


class NoDesk(Desk):
    desk_table = ""

    def test_the_kits_own_words_go_up_once_it_has_settled(self):
        self.ask("--default", "the tick clock")
        self.turn()
        self.turn(NOW + MIN)
        self.assertEqual(self.cards(), [])
        self.turn(NOW + 2 * MIN)
        (title, notes), = self.cards()
        self.assertIn("Which clock does the store read?", title)
        self.assertIn("Why: the first read", notes)

    def test_one_settled_within_the_time_never_goes_up(self):
        q = self.ask("--default", "the tick clock")
        self.turn()
        self.give("question", q, "the tick clock")
        for m in (1, 2, 3):
            self.turn(NOW + m * MIN)
        self.assertEqual(self.far.calls, [])


class NoTracker(Desk):
    tables = False

    def test_the_notice_is_in_his_mailbox_and_no_session_is_started(self):
        self.ask("--default", "the tick clock")
        self.turn()
        self.turn(NOW + 5 * MIN)
        box = os.path.join(self.root, "mail", "owner")
        letters = [open(os.path.join(box, n)).read() for n in sorted(os.listdir(box)) if n.endswith(".md")]
        self.assertEqual(len([x for x in letters if "Which clock does the store read?" in x]), 1)
        self.assertEqual(self.started, [])

    def test_what_it_holds_changes_with_no_second_letter(self):
        self.ask("--default", "the tick clock")
        self.turn()
        self.turn(NOW + 5 * MIN)
        box = os.path.join(self.root, "mail", "owner")
        letters = lambda: len([n for n in os.listdir(box) if n.endswith(".md")])  # noqa: E731
        self.assertEqual(letters(), 1)
        for n, holds in enumerate((["wo99"], ["wo99", "wo98"])):
            with mock.patch.object(self.A, "on_board", side_effect=lambda c, letters=False, real=self.A.on_board: [
                    dict(r, holds=holds) for r in real(c, letters)]):
                self.turn(NOW + (10 + n) * MIN)
                self.turn(NOW + (20 + n) * MIN)
        self.assertEqual(letters(), 1)
        with mock.patch.object(self.A, "on_board", side_effect=lambda c, letters=False, real=self.A.on_board: [
                dict(r, text="Which door?") for r in real(c, letters)]):
            for n in (30, 40):
                self.turn(NOW + n * MIN)
        self.assertEqual(letters(), 2, "another question is told")

    def test_nobody_asks_the_desk(self):
        with self.assertRaises(Exception) as got:
            self.ask(to="desk")
        self.assertIn("answers no question", str(got.exception))


class Progress(Desk):
    """NOW is 2027-01-15 08:00 UTC."""
    def settings(self, more="", rest='\n[desk]\nday_line = "09:00"\n'):
        super().settings(more, rest)
        if self.board.phase_id("1") not in self.board.load(self.vault).phases:
            self.board.add_phase(self.vault, "1", "owner", NOW)
        if not self.board.load(self.vault).phases[self.board.phase_id("1")].get("opened"):
            self.board.sign(self.vault, "1", "open", "owner", NOW, confirm=True)

    def test_once_a_day_from_its_hour_with_the_boards_figures(self):
        self.turn()
        self.assertEqual(self.says("jobs"), "nothing waits for words")
        self.turn(NOW + HOUR)
        shown = self.says("jobs")
        self.assertIn("the line of progress", shown)
        self.assertIn("the phase: phase 1: 0 of ", shown)
        self.says("progress", "--text", "Nothing new is finished; the builders are at work on the store.", now=NOW + HOUR + MIN)
        self.turn(NOW + HOUR + 2 * MIN)
        self.assertEqual(len(self.far.lines), 1)
        self.assertRegex(self.far.lines[0], r"^Nothing new is finished; the builders are at work on the store\. \(phase 1: 0 of \d+ tasks done, ")
        for h in (3, 9, 20):
            self.turn(NOW + h * HOUR)
        self.assertEqual(len(self.far.lines), 1, "once a day")
        self.turn(NOW + 25 * HOUR)
        self.turn(NOW + 26 * HOUR + MIN)
        self.assertEqual(len(self.far.lines), 2, "the next day's, in the kit's words")

    def test_a_library_new_to_the_project_is_in_the_days_line_once(self):
        import versions
        def new(name, at):
            os.makedirs(os.path.dirname(versions.news_path(self.config())), exist_ok=True)
            with open(versions.news_path(self.config()), "a") as h:
                h.write(json.dumps({"t": at, "library": name, "version": "1.0", "by": "builders", "why": "The clock\nneeds it.", "order": "wo7-gears", "rooms": ["builders"]}) + "\n")
        new("cogs", NOW - HOUR)
        self.turn()
        new("gears", NOW + 1)
        self.turn(NOW + HOUR)
        self.assertIn("the kit adds to the line: gears v1.0 (asked for by builders: The clock needs it)\n", self.says("jobs"))
        self.turn(NOW + 2 * HOUR + MIN)
        self.assertEqual(len(self.far.lines), 1)
        self.assertIn("New library: gears v1.0 (asked for by builders: The clock needs it).", self.far.lines[0])
        self.turn(NOW + 25 * HOUR)
        self.assertNotIn("the kit adds to the line", self.says("jobs"))

    def test_every_new_library_is_told_whatever_the_desk_says_and_a_secret_in_a_reason_never(self):
        import versions
        with open(os.path.join(self.root, ".env"), "w") as h:
            h.write("SHOP_PASSWORD=velvetmarmaladeharbour\n")
        for case, names, why in (("many", ["lib%d" % n for n in range(7)], "The clock needs it"), ("secret", ["gears"], "x" * 139 + " velvetmarmaladeharbour opens it")):
            with self.subTest(case=case):
                with self.D.record(self.config()) as got:
                    got.clear()
                    got.update(items={}, deliveries={})
                del self.far.lines[:]
                start = NOW + (0 if case == "many" else 48 * HOUR)
                self.turn(start)
                os.makedirs(os.path.dirname(versions.news_path(self.config())), exist_ok=True)
                with open(versions.news_path(self.config()), "a") as h:
                    for name in names:
                        h.write(json.dumps({"t": start, "library": name, "version": "4.10.0.84", "by": "builders", "why": why, "order": "wo7-x", "rooms": []}) + "\n")
                self.turn(start + HOUR)
                self.says("jobs", now=start + HOUR)
                self.says("progress", "--text", "Nothing has moved today.", now=start + HOUR + MIN)
                self.turn(start + HOUR + 2 * MIN)
                if case == "many":
                    self.assertEqual([n for n in names if n + " v4.10.0.84" not in self.far.lines[0]], [])
                else:
                    self.assertEqual([l for l in self.far.lines if "velvet" in l], [])

    def test_a_library_told_in_a_line_that_never_went_out_is_in_the_next(self):
        import versions
        self.turn()
        os.makedirs(os.path.dirname(versions.news_path(self.config())), exist_ok=True)
        with open(versions.news_path(self.config()), "a") as h:
            h.write(json.dumps({"t": NOW + 1, "library": "gears", "version": "1.0", "by": "builders", "why": "x", "order": "wo7-gears", "rooms": []}) + "\n{\"t\": 1}\n")
        self.turn(NOW + HOUR)
        self.turn(NOW + 2 * HOUR + MIN, post=False)
        self.turn(NOW + 25 * HOUR, post=False)
        self.turn(NOW + 26 * HOUR + MIN)
        self.assertEqual([("gears v1.0" in line) for line in self.far.lines], [True])

    def test_a_line_that_waits_past_midnight_goes_out_yet(self):
        self.settings(rest='\n[desk]\nday_line = "23:30"\n')
        self.turn()
        late = NOW + 15 * HOUR + 30 * MIN
        for m in (0, 20, 40, 61, 62):
            self.turn(late + m * MIN, shut=True)
        self.assertEqual(len(self.far.lines), 1)
        self.turn(late + 24 * HOUR, shut=True)
        self.turn(late + 25 * HOUR + MIN, shut=True)
        self.assertEqual(len(self.far.lines), 2)

    def test_the_desks_own_estimate_is_refused(self):
        self.turn()
        self.turn(NOW + HOUR)
        self.assertIn("not shown to you", self.no("progress", "--text", "The phase is about 80% there."))
        self.says("jobs")
        self.assertIn("80", self.no("progress", "--text", "The phase is about 80% there."))

    def goal(self, state, gid="p1-clock1"):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            g = rec.goals[gid]
            self.board._save_many(self.vault, rec, [("goals", dict(g, front=dict(g["front"], state=state)))], "kit", NOW, "set", {})

    def test_what_a_line_never_sent_told_is_in_the_next(self):
        self.turn()
        self.far.stop()
        self.goal("ready for review")
        self.turn(NOW + MIN)
        self.says("jobs")
        self.says("progress", "--text", "The clock is finished.", now=NOW + MIN)
        self.turn(NOW + 2 * MIN)
        for _ in range(2):
            self.turn(NOW + HOUR)
            self.assertRegex(self.says("jobs"), r"goals finished: .*p1-clock1")
        self.far.start()
        self.says("progress", "--text", "The clock is finished, as of yesterday.", now=NOW + HOUR)
        self.turn(NOW + HOUR + 10 * MIN)
        self.assertEqual(len(self.far.lines), 1)
        self.turn(NOW + 25 * HOUR)
        self.assertIn("goals finished: none", self.says("jobs"))

    def test_what_a_line_on_its_way_tells_is_not_lost_when_it_fails(self):
        self.desk_table = ""
        self.settings(rest='\n[desk]\nday_line = "08:03"\n')
        self.turn()
        self.goal("ready for review")
        self.far.refuse, self.far.unrun = "no", True
        between = []
        self.far.before = lambda name: between.append((name, self.turn(NOW + 3 * MIN, post=False)))        # the day's
        self.turn(NOW + MIN)
        self.assertTrue(between)
        self.far.refuse = self.far.before = None
        for h in (2, 3, 4):
            self.turn(NOW + h * HOUR)
        self.assertIn("The system runs off one clock", " ".join(self.far.lines))

    def test_words_for_what_the_line_before_told_meanwhile_are_not_taken(self):
        self.turn()
        self.far.stop()
        self.goal("ready for review")
        self.turn(NOW + MIN)
        self.says("jobs")
        self.says("progress", "--text", "The clock is finished.", now=NOW + MIN)
        self.turn(NOW + 25 * HOUR)
        self.assertRegex(self.says("jobs"), r"goals finished: .*p1-clock1")
        self.far.start()
        self.turn(NOW + 25 * HOUR + 10 * MIN)
        self.assertEqual(len(self.far.lines), 1)
        self.assertIn("is out now", self.no("progress", "--text", "The clock is finished.", now=NOW + 25 * HOUR + 11 * MIN))
        self.assertIn("goals finished: none", self.says("jobs"))

    def test_a_task_dropped_is_not_told_as_finished(self):
        self.turn()
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            t = rec.tasks["p1-t2-builders"]
            self.board._save_many(self.vault, rec, [("tasks", dict(t, left={"how": "dropped", "to": None, "why": "x", "by": "vault", "at": NOW},
                                                                   front=dict(t["front"], state="done")))], "kit", NOW, "drop", {})
        now_ = self.D.standing(self.rec(), {"goals": [], "tasks": [], "phases": []})
        self.assertNotIn("p1-t2-builders", repr(now_["done"]) + repr(now_["next"]) + repr(now_["under way"]))
        self.assertRegex(now_["phases"][0], "phase 1: 0 of ")

    def test_a_task_given_to_another_agent_is_not_told_again(self):
        rec = self.rec()
        rec.tasks["p1-t2-masons"] = dict(rec.tasks.pop("p1-t2-builders"), front=dict(self.rec().tasks["p1-t2-builders"]["front"], state="done", status="done"))
        told = lambda name: self.D.standing(rec, {"goals": [], "tasks": [name], "phases": []})["done"]  # noqa: E731
        self.assertIn("p1-t2-masons", repr(told("p1-t9-builders")))
        self.assertNotIn("p1-t2-masons", repr(told("p1-t2-builders")))

    def test_a_goal_sent_back_and_finished_again_is_told_though_no_line_went_between(self):
        self.turn()
        for m, state in ((1, "ready for review"), (3, "open"), (5, "ready for review")):
            self.goal(state)
            self.turn(NOW + m * MIN)
            if state != "open":
                self.assertRegex(self.says("jobs"), r"goals finished: .*p1-clock1")
                self.says("progress", "--text", "The clock is told of.", now=NOW + m * MIN)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(len(self.far.lines), 2)

    def test_what_is_begun_is_under_way_and_what_is_set_aside_is_not_next(self):
        def says(status, **more):
            rec = self.rec()
            for o in rec.orders.values():
                if o.get("task") == "p1-t2-builders":
                    o.update(dict({"status": status}, **more))
            now_ = self.D.standing(rec, {})
            return ["p1-t2-builders" in repr(now_[k]) for k in ("under way", "next")]
        self.assertEqual(says("open", picked_at=None), [False, True])
        self.assertEqual(says("held", picked_at=NOW), [True, False])
        self.assertEqual(says("stuck"), [True, False])
        with mock.patch.object(self.board, "aside", lambda rec, t: t == "p1-t2-builders"):
            self.assertEqual(says("withdrawn"), [False, False])

    def test_a_goal_finished_a_second_time_is_told_again(self):
        self.turn()
        for n, state in enumerate(("ready for review", "open", "ready for review")):
            self.goal(state)
            at = NOW + n * 25 * HOUR + MIN
            self.turn(at)
            self.assertIn("goals finished: ", self.says("jobs"))
            self.says("progress", "--text", "The clock is told of.", now=at)
            self.turn(at + MIN)
        self.assertEqual(len(self.far.lines), 3)

    def test_what_finishes_while_the_line_is_written_is_told_in_the_next(self):
        self.turn()
        self.goal("ready for review")
        self.turn(NOW + MIN)
        self.says("jobs")
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("goals", dict(rec.goals["p1-clock1"], id="p1-door"))], "kit", NOW, "set", {})
        self.says("progress", "--text", "The clock is finished.", now=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertIn("(p1-door), which waits", self.says("jobs"))

    def test_a_goal_finished_is_told_at_once_and_once(self):
        self.turn()
        self.goal("ready for review")
        self.turn(NOW + MIN)
        self.assertRegex(self.says("jobs"), r"goals finished: .*p1-clock1\), which waits for your sign-off")
        self.says("jobs")
        self.says("progress", "--text", "The clock is finished and waits for your sign-off.")
        for m in (2, 3, 4):
            self.turn(NOW + m * MIN)
        self.assertEqual(len(self.far.lines), 1)

    def test_no_line_when_none_is_set_or_no_tracker_is(self):
        self.settings(rest='\n[desk]\nday_line = ""\n')
        self.turn()
        self.turn(NOW + 9 * HOUR)
        self.assertEqual(self.far.lines, [])


class Made(Desk):
    def test_factory_init_makes_its_folder_from_the_table_and_no_mailbox(self):
        import fleetagent
        steps, _ = fleetagent.plan_init(self.config())
        for label, make, wrong in steps:
            make()
            self.assertIsNone(wrong(), label)
        at = os.path.join(self.root, "desk")
        with open(os.path.join(at, ".claude", "settings.json")) as h:
            made = json.load(h)
        self.assertEqual(made["crossSessionInbound"], "refuse", "no other session's words reach it")
        self.assertEqual((made["model"], "drain_inbox" in json.dumps(made), "PreCompact" in made["hooks"]), ("haiku", False, False))
        self.assertIn("Bash(factory desk:*)", made["permissions"]["allow"])
        with open(os.path.join(at, "CLAUDE.md")) as h:
            self.assertRegex(h.read(), r"^@\S+/desk\.md\n$")
        self.assertFalse(os.path.exists(os.path.join(self.root, "mail", "desk")))
        self.assertFalse(any(l.startswith("desk") for l, _, _ in fleetagent.plan_init(self.config())[0]), "and nothing twice")


class ByItsSession(Desk):
    def test_the_command_run_in_each_agents_session(self):
        q = self.ask()
        self.turn()
        os.makedirs(os.path.join(self.root, "desk"), exist_ok=True)
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        env.pop("CLAUDE_PROJECT_DIR", None)
        run = lambda where, *args: S.factory(["desk"] + list(args), os.path.join(self.root, where), env)  # noqa: E731
        r = run("desk", "jobs")
        self.assertIn("factory desk notice %s" % q, r.stdout, r.stderr)
        r = run("desk", "notice", q, "--title", "Which clock?", "--text", "It reads one of two.")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("desk", "notice", "under the mat", "--title", "t", "--text", "w")
        self.assertEqual((r.returncode, "under the mat" in r.stderr), (2, True), r.stderr)
        r = run("builders", "jobs")
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        r = run("vault", "idle")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is the desk's", r.stderr)
        log = "".join(open(os.path.join(d, f)).read() for d, _, fs in os.walk(os.path.join(self.root)) for f in fs if f.endswith((".log", ".jsonl")))
        self.assertNotIn("It reads one of two", log, "no free text in the run log")
        self.assertNotIn("under the mat", log, "nor from a refusal")
        self.assertIn("the desk's command was not taken", log)


class WhoMay(Desk):
    def test_each_command_is_its_own(self):
        q = self.ask()
        self.turn()
        self.assertIn("the desk's", self.no("notice", q, "--title", "t", "--text", "w", kind="vault"))
        self.assertIn("the vault's", self.no("took", "d1", kind="desk"))
        self.assertIn("the owner's", self.no("accept", "d1", kind="desk"))
        self.assertIn("the owner's", self.no("accept", "d1", kind="vault"))
        self.assertIn("usage", self.no("post", q))
        self.assertIn("usage", self.no("notice", q, "--title", "t"))


if __name__ == "__main__":
    unittest.main()
