#!/usr/bin/env python3
"""v2.0.0 (part 5, K3): the owner's answers. What waits for one (bin/owneranswers.py): a question of the board put to him, a
gap the vault raised to him, an open question note of the vault's; each with its choices, the asker's default and what it
holds. An answer is written as `factory board answer` writes it, as the owner's, and the order it held goes on. What is
settled already, answered, withdrawn or closed, refuses a second answer and says what stands.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_answers.py'
"""
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN
NOTE = """---
type: question
kind: silent
tags: [question]
---

# Which clock rings

The spec names two. Options: the tick clock, or the wall clock.

default:: the tick clock
undo:: one line
Concerns [[p1-t2-builders]].
"""


class Answers(L.Loop):
    def setUp(self):
        super().setUp()
        import owneranswers
        self.A = owneranswers
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)

    def ask(self, *more, to="owner"):
        r = self.b("ask", self.wo, "--to", to, "--question", "Which clock does the store read?", "--where", "the first read", *more)
        return r.stdout.split()[0]

    def raise_gap(self, *more):
        self.board.gap(self.vault, ["add", "1", "task", "forward within a second, or a tick?", "--holds", "p1-t2-builders"],
                       "keeper", NOW)
        gid = sorted(self.board.load(self.vault).gaps)[-1]
        self.board.gap(self.vault, ["escalate", gid, "--why", "no line of the spec says"] + list(more), "keeper", NOW + 1)
        return gid

    def note(self):
        path = os.path.join(self.vault, "Questions", "p1-clock1", "Which clock rings.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(NOTE)

    def rows(self):
        return {r["id"]: r for r in self.A.waiting(self.config())}

    def give(self, kind, nid, text, now=NOW + 5):
        return self.A.give(self.config(), kind, nid, text, now)

    def refused(self, *a, **kw):
        with self.assertRaises(self.A.Refused) as got:
            self.give(*a, **kw)
        return str(got.exception)

    def rec(self):
        return self.board.load(self.vault)


class WhatWaits(Answers):
    def test_a_question_with_its_choices_its_default_and_what_it_holds(self):
        q = self.ask("--default", "the tick clock", "--choices", "the tick clock | the wall clock")
        row = self.rows()[q]
        self.assertEqual((row["kind"], row["text"], row["by"], row["why"]),
                         ("question", "Which clock does the store read?", "builders", "the first read"))
        self.assertEqual(row["choices"], ["the tick clock", "the wall clock"])
        self.assertEqual(row["default"], "the tick clock")
        self.assertEqual(sorted(row["holds"]), sorted([self.wo, "p1-t2-builders"]))

    def test_the_default_alone_is_the_one_choice_and_none_is_none(self):
        q = self.ask("--default", "the tick clock")
        self.assertEqual(self.rows()[q]["choices"], ["the tick clock"])
        gid = self.raise_gap()
        self.assertEqual((self.rows()[gid]["choices"], self.rows()[gid]["default"]), ([], None))

    def test_a_gap_raised_to_him(self):
        gid = self.raise_gap("--default", "within a second", "--choices", "within a tick | within a minute")
        row = self.rows()[gid]
        self.assertEqual((row["kind"], row["why"], row["holds"]), ("gap", "no line of the spec says", ["p1-t2-builders"]))
        self.assertEqual(row["choices"], ["within a second", "within a tick", "within a minute"], "the default is one, first")

    def test_an_open_question_note_of_the_vault(self):
        self.note()
        row = self.rows()["Which clock rings"]
        self.assertEqual((row["kind"], row["choices"], row["holds"]), ("vault", ["the tick clock"], ["p1-clock1"]))
        self.assertIn("Options: the tick clock, or the wall clock.", row["text"])

    def test_a_question_whose_order_ended_waits_for_nobody(self):
        q = self.ask()
        self.assertIn(q, self.rows())
        read = self.board.load

        def ended(vault, *a, **kw):
            rec = read(vault, *a, **kw)
            rec.orders[self.wo]["status"] = "done"
            return rec
        self.board.load = ended
        self.addCleanup(setattr, self.board, "load", read)
        self.assertNotIn(q, self.rows())

    def test_one_note_that_cannot_be_read_hides_no_other(self):
        q = self.ask()
        self.note()
        for name in (".#Which clock rings.md", "Gone.md"):
            os.symlink("nowhere", os.path.join(self.vault, "Questions", "p1-clock1", name))
        self.assertEqual(set(self.rows()), {q, "Which clock rings"})

    def test_a_note_set_aside_for_later_holds_nothing(self):
        self.note()
        os.rename(os.path.join(self.vault, "Questions", "p1-clock1"), os.path.join(self.vault, "Questions", "Later"))
        self.assertEqual(self.rows()["Which clock rings"]["holds"], [])

    def test_a_question_put_to_another_is_not_his(self):
        q = self.ask(to="inspector")
        self.assertNotIn(q, self.rows())

    def test_choices_out_of_their_form_are_refused(self):
        for bad in ("one alone", "x | " + "y" * 201, " | ".join("abcdefg")):
            with self.subTest(bad=bad[:20]):
                r = self.run_board("ask", self.wo, "--to", "owner", "--question", "Which?", "--where", "here", "--choices", bad,
                                   where="builders")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("--choices", r.stderr)


class HisAnswer(Answers):
    def test_written_as_the_command_writes_it_and_the_order_goes_on(self):
        q = self.ask()
        self.assertEqual(self.rec().orders[self.wo]["status"], "held")
        self.give("question", q, " The tick clock. ")
        got = self.rec().questions[q]
        self.assertEqual((got["answer"], got["answered_by"], got["answered_at"]), ("The tick clock.", "owner", NOW + 5))
        self.assertNotIn(q, self.rows())
        self.board.settle(self.vault, NOW + 6)
        self.assertEqual(self.rec().orders[self.wo]["status"], "open")

    def test_the_same_question_in_two_windows_keeps_the_first(self):
        q = self.ask()
        self.give("question", q, "The tick clock.")
        why = self.refused("question", q, "The wall clock.")
        self.assertIn("settled already, by owner: The tick clock.", why)
        self.assertEqual(self.rec().questions[q]["answer"], "The tick clock.")

    def test_one_already_withdrawn(self):
        q = self.ask()
        self.board.answer(self.vault, q, "withdrawn: its order was withdrawn, replaced by another", "kit", NOW + 1)
        self.assertNotIn(q, self.rows())
        self.assertIn("withdrawn", self.refused("question", q, "The tick clock."))

    def test_an_agent_cannot_change_an_answer_either(self):
        q = self.ask(to="inspector")
        self.board.answer(self.vault, q, "The tick clock.", "inspector", NOW)
        with self.assertRaises(self.board.Refused):
            self.board.answer(self.vault, q, "The wall clock.", "inspector", NOW + 1)

    def test_nothing_empty_nothing_too_long_nothing_unknown(self):
        q = self.ask()
        self.assertIn("empty", self.refused("question", q, "  "))
        self.assertIn("at most", self.refused("question", q, "x" * 8001))
        self.refused("question", "q999", "yes")
        self.refused("run", "run4", "yes")
        self.refused("gap", "gap999", "yes")
        self.refused("vault", "No such note", "yes")
        self.assertIsNone(self.rec().questions[q]["answer"])


class AGap(Answers):
    def test_his_words_are_on_the_gap_and_the_vault_has_it_again(self):
        import unplanned
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.\nNever later.")
        g = self.rec().gaps[gid]
        self.assertEqual((g["answer"], g["answered"], g["answered_by"], g.get("closed")), ("Within a tick.\nNever later.", NOW + 5, "owner", None))
        self.assertEqual(unplanned.holder(g), ("vault", NOW + 5))
        self.assertNotIn(gid, self.rows())
        line = unplanned.lines(unplanned.gap_rows(self.rec()))[0]
        self.assertIn("the owner answered: Within a tick. Never later.", line)
        self.run_pass(NOW + MIN)
        self.assertEqual([o["agent"] for o in self.rec().orders.values() if o.get("gap") == gid], ["keeper"], "an order on its list")
        self.assertIn("settled already", self.refused("gap", gid, "Within a minute."))

    def test_raised_again_it_waits_on_him_again(self):
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.")
        self.board.gap(self.vault, ["escalate", gid, "--why", "which tick"], "keeper", NOW + 9)
        self.assertEqual(self.rows()[gid]["why"], "which tick")
        self.give("gap", gid, "The next one.", now=NOW + 10)
        self.assertEqual(self.rec().gaps[gid]["answer"], "The next one.")

    def test_words_for_the_first_raising_are_not_taken_for_the_second(self):
        gid = self.raise_gap()
        since = self.rows()[gid]["since"]
        self.give("gap", gid, "Within a tick.")
        self.board.gap(self.vault, ["escalate", gid, "--why", "which tick"], "keeper", NOW + 9)
        with self.assertRaises(self.A.Refused) as got:
            self.A.give(self.config(), "gap", gid, "Within a tick, always.", NOW + 10, since)
        self.assertIn("raised to you again since", str(got.exception))
        self.A.give(self.config(), "gap", gid, "The next one.", NOW + 11, self.rows()[gid]["since"])
        self.assertEqual(self.rec().gaps[gid]["answer"], "The next one.")

    def test_one_never_raised_or_closed(self):
        self.board.gap(self.vault, ["add", "1", "task", "nothing says which clock"], "keeper", NOW)
        gid = sorted(self.rec().gaps)[-1]
        self.assertIn("not raised", self.refused("gap", gid, "x"))
        self.board.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], "keeper", NOW)
        self.assertIn("closed already", self.refused("gap", gid, "x"))

    def test_the_command_is_the_owners_alone(self):
        gid = self.raise_gap()
        r = self.run_board("gap", "answer", gid, "Within a tick.", where="vault")
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(self.rec().gaps[gid].get("answer"))


class TheReviews(Answers):
    """The first review of K3 and K5."""

    def test_no_free_text_of_his_in_the_run_log(self):
        for argv in (["gap", "answer", "gap3", "my own words"], ["gap", "escalate", "gap3", "--why", "my own", "--default", "words x",
                     "--choices", "red one | blue two"], ["ask", "p1-t1-wo1", "--to", "owner", "--choices", "red one | blue two"]):
            got = " ".join(self.board.log_args(argv))
            for word in ("my own", "words x", "red", "blue"):
                self.assertNotIn(word, got.replace("words>", ""), argv)
            self.assertIn("words>", got)
        self.assertEqual(self.board.log_args(["gap", "close", "gap3", "--by", "p1-t2-builders"]),
                         ["gap", "close", "gap3", "--by", "p1-t2-builders"])

    def test_a_second_answer_s_refusal_leaves_no_word_in_the_run_log(self):
        q, gid = self.ask(), self.raise_gap()
        self.give("question", q, "CANARY one")
        self.give("gap", gid, "CANARY two")
        for args in (("answer", q, "x"), ("gap", "answer", gid, "x")):
            r = self.run_board(*args, session=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("CANARY", r.stderr, "he reads what stands")
        said, logs = "", [os.path.join(d, n) for d, _, names in os.walk(self.root) for n in names if n.endswith((".log", ".jsonl"))
                          and "/.git/" not in d and "/Board/" not in d + "/"]        # the board's own record keeps it
        for path in logs:
            with open(path) as h:
                said += h.read()
        self.assertIn("is settled already", said, logs)
        self.assertNotIn("CANARY", said)

    def test_another_s_letter_takes_no_open_question_from_him(self):
        self.note()
        with open(os.path.join(self.root, "mail", "keeper", "2026-12-29-builders-rings.md"), "w") as h:
            h.write("**From:** owner\n**To:** keeper\n\n**Rules:** [[Which clock rings]]\n")
        self.assertIn("Which clock rings", self.rows())
        self.assertIn("file", self.give("vault", "Which clock rings", "The tick clock."))

    def test_a_broken_character_is_refused_and_leaves_nothing(self):
        self.note()
        q, gid = self.ask(), self.raise_gap()

        def files():
            return sorted(os.path.join(d, n) for d, _, names in os.walk(self.root) for n in names if "/.git/" not in d)
        before = files()
        for kind, nid in (("question", q), ("gap", gid), ("vault", "Which clock rings")):
            self.assertIn("broken character", self.refused(kind, nid, "Yes \ud83d"))
        self.assertEqual(files(), before)
        import datetime
        import letterfile
        with self.assertRaises(letterfile.WriteError):
            letterfile.write(self.config().correspondence, "owner", ["keeper"], "x", "a reply", "\ud83d",
                             datetime.datetime.now(datetime.timezone.utc))
        self.assertEqual(files(), before)

    def test_an_option_typed_after_his_answer_is_no_part_of_it(self):
        gid = self.raise_gap()
        r = self.run_board("gap", "answer", gid, "within", "a", "tick", "--by", "owner", session=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--by is no option here", r.stderr)
        self.assertIsNone(self.rec().gaps[gid].get("answer"))
        r = self.run_board("gap", "answer", gid, "within", "a", "tick", session=False)
        self.assertEqual((r.returncode, self.rec().gaps[gid]["answer"]), (0, "within a tick"), r.stderr)

    def test_two_open_questions_of_one_title_are_not_guessed_between(self):
        self.note()
        other = os.path.join(self.vault, "Questions", "p2-bell1", "Which clock rings.md")
        os.makedirs(os.path.dirname(other))
        with open(other, "w") as h:
            h.write(NOTE)
        self.assertIn("p1-clock1, p2-bell1", self.refused("vault", "Which clock rings", "The tick clock."))

    def test_a_gap_he_answered_is_settled_by_him(self):
        import changeorder
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.")
        changeorder.close_gaps(self.config(), {"from": "keeper"}, "keeper/x.md", {"gaps": [gid]}, NOW + 9)
        self.assertEqual(self.rec().gaps[gid]["settled_by"], "owner")

    def test_its_order_says_he_answered_it(self):
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.")
        self.run_pass(NOW + MIN)
        o = next(o for o in self.rec().orders.values() if o.get("gap") == gid)
        import theloop
        self.assertTrue(theloop.goes_on(o), "his answer goes on in a pace hold, as his letter does")
        self.assertEqual(self.board.subject(o), "%s, answered by the owner: write his answer in" % gid)
        self.assertIn("answered by the owner", self.run_board("jobs", "keeper", where="vault").stdout)

    def test_a_long_answer_does_not_stop_the_unplanned_tool_at_its_row(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp"))
        import design_tools
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick. " * 500)
        self.raise_gap()
        rows, offset = [], 0
        for _ in range(9):
            got = design_tools.unplanned(self.config(), offset=offset)
            rows += got["rows"]
            offset += len(got["rows"])
            if "cut" not in got:
                break
        self.assertEqual(len(rows), got["total"])
        self.assertTrue(next(r for r in rows if r["gap"] == gid)["answer"].startswith("Within a tick."))

    def test_a_gap_that_names_nothing_says_what_it_holds(self):
        self.board.gap(self.vault, ["add", "1", "goal", "a finding"], "keeper", NOW)
        gid = sorted(self.board.load(self.vault).gaps)[-1]
        self.board.gap(self.vault, ["escalate", gid, "--why", "x"], "keeper", NOW + 1)
        self.assertEqual(self.rows()[gid]["holds"], [], "each goal of the phase is open already")
        goal, read = "p1-clock1", self.board.load

        def planned(vault, *a, **kw):
            rec = read(vault, *a, **kw)
            rec.goals[goal]["front"]["state"] = "planned"
            return rec
        self.board.load = planned
        self.addCleanup(setattr, self.board, "load", read)
        self.assertEqual(self.rows()[gid]["holds"], [goal])

    def test_a_blank_field_of_a_note_is_blank(self):
        self.note()
        path = os.path.join(self.vault, "Questions", "p1-clock1", "Which clock rings.md")
        with open(path, "w") as h:
            h.write(NOTE.replace("default:: the tick clock", "settled::\ndefault::"))
        row = self.rows()["Which clock rings"]
        self.assertEqual((row["default"], row["choices"], row["why"]), (None, [], "undone by: one line"))

    def test_a_settled_note_of_the_same_title_elsewhere(self):
        self.note()
        old = os.path.join(self.vault, "Questions", "p0-old", "Which clock rings.md")
        os.makedirs(os.path.dirname(old))
        with open(old, "w") as h:
            h.write(NOTE + "settled:: [[D-0001 The tick clock]]\n")
        self.assertIn("file", self.give("vault", "Which clock rings", "The tick clock."))

    def test_answered_before_the_pass_ends_the_order_that_raised_it(self):
        self.board.gap(self.vault, ["add", "1", "task", "forward within a second, or a tick?", "--holds", "p1-t2-builders"], "keeper", NOW)
        gid = sorted(self.rec().gaps)[-1]
        self.run_pass(NOW + 1)
        first = next(o["id"] for o in self.rec().orders.values() if o.get("gap") == gid)
        self.board.gap(self.vault, ["escalate", gid, "--why", "his"], "keeper", NOW + 2)
        self.give("gap", gid, "Within a tick.")
        self.run_pass(NOW + MIN)
        orders = {o["id"]: o for o in self.rec().orders.values() if o.get("gap") == gid}
        self.assertEqual(orders.pop(first)["status"], "done")
        self.assertEqual([(o["status"], o.get("answered")) for o in orders.values()], [("open", NOW + 5)])
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual(len([o for o in self.rec().orders.values() if o.get("gap") == gid]), 2, "and no third")

    def test_a_second_answer_before_the_next_pass_is_an_order_of_its_own(self):
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.")
        self.run_pass(NOW + MIN)
        first = next(o["id"] for o in self.rec().orders.values() if o.get("gap") == gid)
        self.board.gap(self.vault, ["escalate", gid, "--why", "which tick"], "keeper", NOW + 2 * MIN)
        self.give("gap", gid, "The next one.", now=NOW + 2 * MIN + 5)
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual({o["id"] == first: (o["status"], o["answered"]) for o in self.rec().orders.values() if o.get("gap") == gid},
                         {True: ("done", NOW + 5), False: ("open", NOW + 2 * MIN + 5)})

    def test_a_gap_reopened_does_not_keep_the_answer_that_was_overturned(self):
        import floor
        import unplanned
        gid = self.raise_gap()
        self.give("gap", gid, "Within a tick.")
        self.board.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], "keeper", NOW + 9)
        self.assertTrue(floor.reopen_gap(self.config(), gid, "D-0009 Not So", NOW + 20))
        g = self.rec().gaps[gid]
        self.assertEqual({k for k in g if k.startswith(("answer", "escalated"))}, set())
        self.assertEqual(unplanned.holder(g), ("vault", NOW + 20))

    def test_a_gap_his_own_change_order_closes_is_not_asked(self):
        gid = self.raise_gap()
        letter = os.path.join(self.root, "mail", "keeper", "2026-12-29-%s-a-tick.md")
        text = "**From:** %s\n**To:** keeper\n**Gap:** gap99, " + gid + "\n\n# Change order\n"
        with open(letter % "builders", "w") as h:
            h.write(text % "owner")                              # only its From: says his: its name is the fence's to hold
        self.assertIn(gid, self.rows(), "another's letter does not take his question from him")
        with open(letter % "owner", "w") as h:
            h.write(text % "Owner")                                      # by hand, as he writes his name
        self.assertNotIn(gid, self.rows())
        self.assertIn("in your change order already", self.refused("gap", gid, "Within a minute."))
        import floor
        self.assertEqual(floor.escalated_gaps(self.config(), NOW + 5), [], "nor on Health")
        r = self.run_board("gap", "answer", gid, "Within a minute.", session=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIsNone(self.rec().gaps[gid].get("answer"))

    def test_the_server_s_questions_leave_out_only_what_the_board_does(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp"))
        import design_tools
        gid = self.raise_gap()
        path = os.path.join(self.root, "mail", "keeper", "2026-12-29-owner-a-tick.md")
        for sender, left in (("builders", 1), ("owner", 0)):
            with open(path, "w") as h:
                h.write("**From:** %s\n**To:** keeper\n**gap:** %s\n\n# Change order\n" % (sender, gid))
            self.assertEqual(design_tools.questions(self.config())["escalated_total"], left, sender)

    def test_a_vault_that_does_not_take_the_write(self):
        q, real = self.ask(), self.board.write_files

        def busy(*a, **kw):
            raise OSError("the vault's repository did not take the commit: index.lock")
        self.board.write_files = busy
        self.addCleanup(setattr, self.board, "write_files", real)
        why = self.refused("question", q, "The tick clock.")
        self.assertIn("nothing was written", why)
        self.assertIn("send it again", why)


class AVaultNote(Answers):
    def setUp(self):
        super().setUp()
        self.note()

    def letters(self):
        return sorted(n for n in os.listdir(os.path.join(self.root, "mail", "keeper")) if n.endswith(".md"))

    def test_one_ruling_letter_and_no_second(self):
        out = self.give("vault", "Which clock rings", "The tick clock.")
        self.assertEqual(["keeper/" + n for n in self.letters()], [out["file"]])
        with open(os.path.join(self.root, "mail", out["file"])) as h:
            text = h.read()
        self.assertIn("**From:** owner", text)
        self.assertIn("**Rules:** [[Which clock rings]]", text)
        self.assertIn("The tick clock.", text)
        self.assertIn("approved::", text)
        self.assertEqual(self.rows(), {})
        self.assertIn("answered already", self.refused("vault", "Which clock rings", "The wall clock."))

    def test_answered_again_the_same_day_is_a_letter_of_its_own(self):
        first = self.give("vault", "Which clock rings", "The tick clock.")["file"]
        box = os.path.join(self.root, "mail", "keeper")
        os.rename(os.path.join(self.root, "mail", first), os.path.join(box, "handled", os.path.basename(first)))
        second = self.give("vault", "Which clock rings", "The wall clock.")["file"]
        self.assertEqual(second, first[:-3] + "-2.md", "the kit knows a letter by its name: an old name makes no order")

    def test_a_ruling_that_names_a_done_task_is_not_filed_unread(self):
        import mailclosed
        done = {"states": {"p1-t2-builders": "done"}, "orders": {}, "goals": {}}
        for sender, ask, why in (("owner", "a vault update: Ruling: Does p1-t2-builders ring twice", None),
                                 ("owner", "a vault update", None), ("builders", "a vault update", "p1-t2-builders done")):
            hd = {"from": sender, "subject": "Ruling: Does p1-t2-builders ring twice", "asking for": ask}
            if sender == "owner":
                self.assertIsNone(mailclosed.closed("2026-12-29-sam-x.md", dict(hd, **{"from": "sam"}), done, "sam"))
            self.assertEqual(mailclosed.closed("2026-12-29-%s-x.md" % sender, hd, done), why, (sender, ask))
        hd = {"from": "keeper", "subject": "What p1-t2-builders keeps", "asking for": "a vault update: a change order", "delivery": "d1"}
        self.assertIsNone(mailclosed.closed("2026-12-29-keeper-x.md", hd, done), "written from a document of the owner's")

    def test_words_of_his_that_quote_a_letter_s_form_are_words(self):
        gid = self.raise_gap()
        with open(os.path.join(self.vault, "Questions", "p1-clock1", "Which bell.md"), "w") as h:
            h.write(NOTE.replace("Which clock rings", "Which bell"))
        self.give("vault", "Which clock rings", "The tick clock.\n\n**Gap:** %s\n**Rules:** [[Which bell]]\nare apart." % gid)
        self.assertEqual(set(self.rows()), {gid, "Which bell"})
        self.give("gap", gid, "Within a tick.")

    def test_a_title_that_names_a_task_wrongly_is_answered_once_too(self):
        folder = os.path.join(self.vault, "Questions", "p1-clock1")
        os.rename(os.path.join(folder, "Which clock rings.md"), os.path.join(folder, "Does p1-t2-makers ring.md"))
        self.give("vault", "Does p1-t2-makers ring", "one")
        self.assertEqual(self.rows(), {})
        self.assertIn("answered already", self.refused("vault", "Does p1-t2-makers ring", "two"))

    def test_a_letter_half_written_is_no_letter(self):
        import letterfile
        real = open

        class Full:
            def __init__(self, *a, **kw):
                self.h = real(*a, **kw)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self.h.close()

            def write(self, text):
                self.h.write(text[:260])
                self.h.flush()
                raise OSError(28, "No space left on device")

            def flush(self):
                pass
        letterfile.open = Full
        try:
            self.assertIn("could not be filed", self.refused("vault", "Which clock rings", "The tick clock."))
        finally:
            del letterfile.open
        self.assertEqual(self.letters(), [])
        self.give("vault", "Which clock rings", "The tick clock.")
        self.assertEqual(len(self.letters()), 1)

    def test_a_name_in_its_title_changed_while_his_answer_waits(self):
        folder = os.path.join(self.vault, "Questions", "p1-clock1")
        os.rename(os.path.join(folder, "Which clock rings.md"), os.path.join(folder, "What p1-clock1 and p1-t2-builders show.md"))
        self.board.git(self.vault, "add", "-A")
        self.board.git(self.vault, "commit", "-qm", "a question")
        self.give("vault", "What p1-clock1 and p1-t2-builders show", "The tick clock.")
        self.board.rename(self.vault, "p1-clock1", "p1-clock-face", "keeper", NOW + 9)
        import rulings
        self.assertEqual([q["title"] for q in rulings.questions(self.config())], ["What p1-clock-face and p1-t2-builders show"])
        self.assertEqual(self.rows(), {}, "his answer is on its way still")

    def test_two_windows_at_once_file_one(self):
        got, gate = [], threading.Barrier(2)

        def one(text):
            gate.wait()
            try:
                got.append(self.give("vault", "Which clock rings", text)["file"])
            except self.A.Refused as why:
                got.append(why)
        pair = [threading.Thread(target=one, args=(t,)) for t in ("The tick clock.", "The wall clock.")]
        [t.start() for t in pair]
        [t.join(20) for t in pair]
        self.assertEqual(len(self.letters()), 1, got)
        self.assertEqual(sum(isinstance(g, str) for g in got), 1, got)


if __name__ == "__main__":
    unittest.main()
