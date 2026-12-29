"""v18.7 (K4): tools for a design session (factory_mcp/design_tools.py), on the retired readiness check's sample vault
(test_fleetcheck_ready.Ready: p1-clock3, with its task p1-t7-builders and its review).

  goal       one goal's state and what holds it (v19.3: the unplanned board), its open questions, its gaps by kind
  plan       the phase as rows: each task, what it waits for, its rank and its trade; the review's operations
  questions  what is open, each as one packet; the provisional decisions to confirm

v2.0.0 (part 5): the tools only read (K5); a ruling is the owner's, from his dashboard (bin/rulings.py, K3).

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_design_tools.py'
"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(KIT, "factory_mcp")]
import test_fleetcheck_ready as R  # noqa: E402
import design_tools as D  # noqa: E402
import rulings as RU  # noqa: E402

QUESTION = """---
type: question
found: review
kind: silent
tags: [question]
---

# Does the bell ring at midnight

The spec says hourly and says nothing of midnight, where the hour is 0. Options: ring at 0, or skip it.

default:: ring at midnight like any hour
undo:: one line in the bell's schedule
Concerns [[p1-t7-builders]] and [[The Tick Clock#^clock-bell]].
"""

PROVISIONAL = """---
type: decision
by: vault
by_default: true
provisional: true
confirm_by: claude_design
made: 2026-11-20T10:00
tags: [decision]
---

# D-00{n} Provisional call {n}

The vault took the default.
"""

NAME = "claude_design"


class DesignTools(R.Ready):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "mail", NAME, "handled"), exist_ok=True)
        os.makedirs(os.path.join(self.root, "mail", "vault", "handled"), exist_ok=True)
        self.write("Questions/p1-clock3/Does the bell ring at midnight.md", QUESTION)

    def vault_letters(self):
        box = os.path.join(self.root, "mail", "vault")
        return sorted(n for n in os.listdir(box) if n.endswith(".md"))

    def read_letter(self, name):
        with open(os.path.join(self.root, "mail", "vault", name)) as h:
            return h.read()

    # ------------------------------------------------------------------ read tools
    def test_goal_is_its_state_its_questions_and_gaps(self):
        # v19.3 (K9): the readiness check retired; on a vault with no board record the goal's state is unknown here
        # (test_v19_3_goal_opens reads it from the unplanned board)
        got = D.goal(self.config(), "p1-clock3")
        self.assertEqual((got["state"], got["opens"], got["held_by"]), (None, None, []))
        self.assertNotIn("failures", got)
        self.assertEqual(got["open_questions"], ["Does the bell ring at midnight"])
        self.assertEqual(got["gaps_by_kind"], {"silent": 1})

    def test_plan_is_the_phase_as_rows(self):
        got = D.plan(self.config(), "p1-clock3")
        row = next(r for r in got["rows"] if r["id"] == "p1-t7-builders")
        for key in ("title", "state", "rank", "waits_for", "component", "trade", "stream"):
            self.assertIn(key, row)
        self.assertIsNone(row["stream"])
        self.assertIsInstance(got["operations"], list)

    def test_questions_are_packets(self):
        got = D.questions(self.config())
        q = next(p for p in got["questions"] if p["question"] == "Does the bell ring at midnight")
        self.assertEqual(q["default"], "ring at midnight like any hour")
        self.assertEqual(q["undo"], "one line in the bell's schedule")
        self.assertIn("Options: ring at 0, or skip it.", q["options"])
        self.assertIn("p1-t7-builders", q["touches"])
        self.assertEqual(q["goal"], "p1-clock3")

    def test_provisional_decisions_awaiting_an_answer(self):
        for n in (3, 4, 5):
            self.write("Decisions/D-00%d Provisional call %d.md" % (n, n), PROVISIONAL.format(n=n))
        got = D.questions(self.config())
        self.assertEqual(sorted(p["decision"] for p in got["provisional"]),
                         ["D-003 Provisional call 3", "D-004 Provisional call 4", "D-005 Provisional call 5"])
        self.assertEqual({p["confirm_by"] for p in got["provisional"]}, {NAME}, "each says who is to confirm it")

    def ruling(self, title, text):
        return RU.answer_question(self.config(), title, text)

    # ------------------------------------------------------------------ a ruling, the owner's (bin/rulings.py)
    def test_a_ruling_the_vault_s_own_check_accepts(self):
        sent = self.ruling("Does the bell ring at midnight", "The bell rings at 0, as at any hour.")
        letter = self.read_letter(sent["file"].split("/", 1)[1])
        owner = self.config().owner_mailbox
        self.assertIn("**From:** %s" % owner, letter)
        self.assertIn("**Asking for:** a vault update", letter)
        self.assertIn("**Rules:** [[Does the bell ring at midnight]]", letter)
        rel, note = RU.note_in(letter)
        self.assertTrue(rel.startswith("Decisions/"))
        self.write(rel, note)
        self.edit("Questions/p1-clock3/Does the bell ring at midnight.md", "Concerns [[p1-t7-builders]]",
                  "settled:: [[%s]]\nConcerns [[p1-t7-builders]]" % rel.rsplit("/", 1)[1][:-3])
        self.assertEqual([f for f in self.failures() if f["path"] == rel], [])
        self.assertIn("by: owner", note)

    def test_a_ruled_question_is_not_offered_back(self):
        self.ruling("Does the bell ring at midnight", "Ring at 0.")
        self.assertNotIn("Does the bell ring at midnight", [p["question"] for p in D.questions(self.config())["questions"]])

    def test_a_question_not_open_and_an_answer_of_nothing_are_refused(self):
        for title, text in (("No such question", "y"), ("Does the bell ring at midnight", "  "),
                            ("Does the bell ring at midnight", "x" * (RU.MAX_ANSWER + 1))):
            with self.subTest(title=title, n=len(text)), self.assertRaises(RU.Refused):
                self.ruling(title, text)
        self.ruling("Does the bell ring at midnight", "Ring at 0.")
        with self.assertRaises(RU.Refused):
            self.ruling("Does the bell ring at midnight", "Do not.")
        self.assertEqual(len(self.vault_letters()), 1)

    # ------------------------------------------------------------------ the review of #40, items 3, 4 and 7
    def more_questions(self, n):
        for i in range(n):
            self.write("Questions/p1-clock3/Open question %02d.md" % i, QUESTION.replace(
                "# Does the bell ring at midnight", "# Open question %02d" % i))

    def test_rulings_in_a_row_take_three_numbers(self):
        self.more_questions(3)
        placed = []
        for i in range(3):
            sent = self.ruling("Open question %02d" % i, "Answer %d." % i)
            placed.append(RU.note_in(self.read_letter(sent["file"].split("/", 1)[1]))[0])
        numbers = [re.search(r"D-(\d+)", p).group(1) for p in placed]
        self.assertEqual(len(set(numbers)), 3, placed)

    def test_an_answer_with_a_fenced_block_arrives_whole(self):
        answer = "Use this form:\n\n```toml\nbell = 0\n```\n\nAnd the last paragraph stays."
        sent = self.ruling("Does the bell ring at midnight", answer)
        rel, note = RU.note_in(self.read_letter(sent["file"].split("/", 1)[1]))
        self.assertIn("And the last paragraph stays.", note)
        self.assertIn("```toml\nbell = 0\n```", note)

    def test_a_page_of_questions_always_moves_on(self):
        # v2.0.0 (part 5), the first review: a long list of decisions to confirm left no room for one question
        self.more_questions(5)
        self.write("Questions/p1-clock3/A long one.md", QUESTION.replace("# Does the bell ring at midnight", "# A long one").replace(
            "default:: ring", "default:: " + "ring " * 900))
        for n in range(10, 50):
            self.write("Decisions/D-00%d Provisional call %d.md" % (n, n), PROVISIONAL.replace("{n}", str(n)))
        total, seen, offset = D.questions(self.config())["total"], [], 0
        for _ in range(total + 1):
            got = D.questions(self.config(), offset=offset)
            self.assertLessEqual(len(json.dumps(got, ensure_ascii=False).encode("utf-8")), D.MAX_BYTES)
            self.assertTrue(got["questions"] and got["provisional"], offset)
            seen += [q["question"] for q in got["questions"]]
            if "cut" not in got:
                break
            offset = got["cut"]["next_offset"]
        self.assertEqual((len(seen), len(set(seen))), (total, total))
        got = D.questions(self.config())                                # the third review: the decisions too are read whole
        self.assertIn("only=provisional, offset %d" % len(got["provisional"]), got["more"]["provisional"])
        seen, offset = [], 0
        for _ in range(41):
            got = D.questions(self.config(), only="provisional", offset=offset)
            self.assertNotIn("questions", got)
            seen += [d["decision"] for d in got["provisional"]]
            if "cut" not in got:
                break
            offset = got["cut"]["next_offset"]
        self.assertEqual((len(seen), len(set(seen))), (got["provisional_total"],) * 2)
        with self.assertRaises(D.Refused):
            D.questions(self.config(), only="tasks")

    def test_questions_are_paged_and_small(self):
        base = D.questions(self.config())["total"]
        self.more_questions(30)
        got = D.questions(self.config())
        self.assertLessEqual(len(got["questions"]), D.PAGE)
        self.assertEqual(got["total"], base + 30)
        self.assertLessEqual(len(json.dumps(got, ensure_ascii=False).encode("utf-8")), D.MAX_BYTES)
        self.assertEqual(got["cut"]["next_offset"], len(got["questions"]))
        read, rest = len(got["questions"]), got
        while "cut" in rest:                                      # by the page, or by the bytes an answer may take
            rest = D.questions(self.config(), offset=rest["cut"]["next_offset"])
            read += len(rest["questions"])
        self.assertEqual(read, base + 30)
        one = D.questions(self.config(), goal="p1-clock3")
        self.assertTrue(all(q["goal"] == "p1-clock3" for q in one["questions"]))


if __name__ == "__main__":
    unittest.main()
