"""v18.7 (K4): tools for a design session (factory_mcp/design_tools.py), on the retired readiness check's sample vault
(test_fleetcheck_ready.Ready: p1-clock3, with its task p1-t7-builders and its review).

  goal       one goal's state and what holds it (v19.3: the unplanned board), its open questions, its gaps by kind
  plan       the phase as rows: each task, what it waits for, its rank and its trade; the review's operations
  questions  what waits on the calling name, each as one packet; provisional decisions it is to confirm
  rule       answer one, confirm a list, or overturn one: one letter to the vault, in the form it applies as written
  propose    changes to the vault as one package with its cover letter, whole or not at all

Everything sent is a letter by the protocol, signed by the calling name. A name that may not sign is refused, and a
question the calling name has ruled is never offered back while its letter waits.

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
        got = D.questions(self.config(), NAME)
        q = next(p for p in got["questions"] if p["question"] == "Does the bell ring at midnight")
        self.assertEqual(q["default"], "ring at midnight like any hour")
        self.assertEqual(q["undo"], "one line in the bell's schedule")
        self.assertIn("Options: ring at 0, or skip it.", q["options"])
        self.assertIn("p1-t7-builders", q["touches"])
        self.assertEqual(q["goal"], "p1-clock3")

    def test_provisional_decisions_awaiting_this_name(self):
        for n in (3, 4, 5):
            self.write("Decisions/D-00%d Provisional call %d.md" % (n, n), PROVISIONAL.format(n=n))
        got = D.questions(self.config(), NAME)
        self.assertEqual(sorted(p["decision"] for p in got["provisional"]),
                         ["D-003 Provisional call 3", "D-004 Provisional call 4", "D-005 Provisional call 5"])
        self.assertEqual(D.questions(self.config(), "claude_other")["provisional"], [])

    # ------------------------------------------------------------------ rule
    def test_a_ruling_the_vault_s_own_check_accepts(self):
        sent = D.rule(self.config(), NAME, question="Does the bell ring at midnight", answer="The bell rings at 0, as at any hour.")
        letter = self.read_letter(sent["file"].split("/", 1)[1])
        self.assertIn("**From:** %s" % NAME, letter)
        self.assertIn("**Asking for:** a vault update", letter)
        self.assertIn("**Rules:** [[Does the bell ring at midnight]]", letter)
        rel, note = D.note_in(letter)
        self.assertTrue(rel.startswith("Decisions/"))
        self.write(rel, note)
        self.edit("Questions/p1-clock3/Does the bell ring at midnight.md", "Concerns [[p1-t7-builders]]",
                  "settled:: [[%s]]\nConcerns [[p1-t7-builders]]" % rel.rsplit("/", 1)[1][:-3])
        self.assertEqual([f for f in self.failures() if f["path"] == rel], [])
        self.assertIn("by: %s" % NAME, note)

    def test_a_ruled_question_is_not_offered_back(self):
        D.rule(self.config(), NAME, question="Does the bell ring at midnight", answer="Ring at 0.")
        got = D.questions(self.config(), NAME)
        self.assertNotIn("Does the bell ring at midnight", [p["question"] for p in got["questions"]])

    def test_a_confirmation_of_three_is_one_letter(self):
        titles = []
        for n in (3, 4, 5):
            self.write("Decisions/D-00%d Provisional call %d.md" % (n, n), PROVISIONAL.format(n=n))
            titles.append("D-00%d Provisional call %d" % (n, n))
        before = self.vault_letters()
        D.rule(self.config(), NAME, confirm=titles)
        new = [n for n in self.vault_letters() if n not in before]
        self.assertEqual(len(new), 1)
        text = self.read_letter(new[0])
        self.assertEqual(len(re.findall(r"^\*\*Confirms:\*\* \[\[", text, re.M)), 3)
        self.assertIn("provisional: confirmed", text)
        self.assertIn("answered_by: %s" % NAME, text)
        self.assertEqual(D.questions(self.config(), NAME)["provisional"], [], "confirmed ones are not offered back")

    def test_an_overturn_carries_its_ruling(self):
        self.write("Decisions/D-003 Provisional call 3.md", PROVISIONAL.format(n=3))
        sent = D.rule(self.config(), NAME, overturn="D-003 Provisional call 3", answer="Skip midnight: the bell is quiet at 0.")
        text = self.read_letter(sent["file"].split("/", 1)[1])
        self.assertIn("**Overturns:** [[D-003 Provisional call 3]]", text)
        self.assertIn("provisional: overturned", text)
        rel, note = D.note_in(text)
        self.assertIn("overturned_by: \"[[%s]]\"" % rel.rsplit("/", 1)[1][:-3], text)

    def test_one_thing_at_a_time(self):
        with self.assertRaises(D.Refused):
            D.rule(self.config(), NAME)
        with self.assertRaises(D.Refused):
            D.rule(self.config(), NAME, question="Does the bell ring at midnight", confirm=["x"], answer="y")
        with self.assertRaises(D.Refused):
            D.rule(self.config(), NAME, question="No such question", answer="y")

    # ------------------------------------------------------------------ propose
    def test_a_package_arrives_whole(self):
        # v19.3 (K6): a spec page that exists changes by a change order (test_v19_3_change_orders); whole pages are
        # for the rest of the vault
        sent = D.propose(self.config(), NAME, "Bell wording", "Two pages say the bell plainly.",
                         [{"page": "Glossary.md", "text": "The bell rings hourly."},
                          {"page": "Design/Clock to Bell.md", "text": "A ring is one line."}])
        box = os.path.join(self.root, "mail", "vault")
        stem = sent["file"].split("/", 1)[1][:-3]
        self.assertTrue(os.path.isfile(os.path.join(box, stem + ".md")))
        self.assertEqual(len(os.listdir(os.path.join(box, stem))), 2)
        self.assertIn("**Asking for:** a vault update", self.read_letter(stem + ".md"))

    def test_or_not_at_all(self):
        real = D.letterfile.write

        def broken(*a, **kw):
            raise D.letterfile.WriteError("the disk is full")
        D.letterfile.write = broken
        self.addCleanup(setattr, D.letterfile, "write", real)
        before = sorted(os.listdir(os.path.join(self.root, "mail", "vault")))
        with self.assertRaises(D.Refused):
            D.propose(self.config(), NAME, "Bell wording", "x", [{"page": "Glossary.md", "text": "y"}])
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "mail", "vault"))), before)

    # ------------------------------------------------------------------ the review of #40, items 3, 4 and 7
    def more_questions(self, n):
        for i in range(n):
            self.write("Questions/p1-clock3/Open question %02d.md" % i, QUESTION.replace(
                "# Does the bell ring at midnight", "# Open question %02d" % i))

    def test_rulings_in_a_row_take_three_numbers(self):
        self.more_questions(3)
        placed = []
        for i in range(3):
            sent = D.rule(self.config(), NAME, question="Open question %02d" % i, answer="Answer %d." % i)
            placed.append(D.note_in(self.read_letter(sent["file"].split("/", 1)[1]))[0])
        numbers = [re.search(r"D-(\d+)", p).group(1) for p in placed]
        self.assertEqual(len(set(numbers)), 3, placed)

    def test_an_answer_with_a_fenced_block_arrives_whole(self):
        answer = "Use this form:\n\n```toml\nbell = 0\n```\n\nAnd the last paragraph stays."
        sent = D.rule(self.config(), NAME, question="Does the bell ring at midnight", answer=answer)
        rel, note = D.note_in(self.read_letter(sent["file"].split("/", 1)[1]))
        self.assertIn("And the last paragraph stays.", note)
        self.assertIn("```toml\nbell = 0\n```", note)

    def test_the_caps(self):
        box = os.path.join(self.root, "mail", "vault")
        before = sorted(os.listdir(box))
        with self.assertRaises(D.Refused) as got:
            D.rule(self.config(), NAME, question="Does the bell ring at midnight", answer="x" * (D.MAX_ANSWER + 1))
        self.assertIn(str(D.MAX_ANSWER), str(got.exception))
        for changes in ([{"page": "a.md", "text": "x" * (D.MAX_PAGE + 1)}],
                        [{"page": "p%d.md" % i, "text": "x"} for i in range(D.MAX_PAGES + 1)],
                        [{"page": "p%d.md" % i, "text": "x" * D.MAX_PAGE} for i in range(D.MAX_PACKAGE // D.MAX_PAGE + 1)]):
            with self.subTest(n=len(changes)):
                with self.assertRaises(D.Refused):
                    D.propose(self.config(), NAME, "Too much", "x", changes)
        self.assertEqual(sorted(os.listdir(box)), before, "nothing filed")

    def test_questions_are_paged_and_small(self):
        base = D.questions(self.config(), NAME)["total"]
        self.more_questions(30)
        got = D.questions(self.config(), NAME)
        self.assertLessEqual(len(got["questions"]), D.PAGE)
        self.assertEqual(got["total"], base + 30)
        self.assertLessEqual(len(json.dumps(got, ensure_ascii=False).encode("utf-8")), D.MAX_BYTES)
        self.assertEqual(got["cut"]["next_offset"], len(got["questions"]))
        read, rest = len(got["questions"]), got
        while "cut" in rest:                                      # by the page, or by the bytes an answer may take
            rest = D.questions(self.config(), NAME, offset=rest["cut"]["next_offset"])
            read += len(rest["questions"])
        self.assertEqual(read, base + 30)
        one = D.questions(self.config(), NAME, goal="p1-clock3")
        self.assertTrue(all(q["goal"] == "p1-clock3" for q in one["questions"]))

    def test_a_page_name_with_a_nul_is_refused_before_anything_is_made(self):
        box = os.path.join(self.root, "mail", "vault")
        before = sorted(os.listdir(box))
        with self.assertRaises(D.Refused):
            D.propose(self.config(), NAME, "Bad name", "x", [{"page": "a\x00b.md", "text": "y"}])
        self.assertEqual(sorted(os.listdir(box)), before)

    # ------------------------------------------------------------------ who may sign
    def test_a_name_that_may_not_sign(self):
        for call in (lambda: D.rule(self.config(), "builders", question="Does the bell ring at midnight", answer="x"),
                     lambda: D.propose(self.config(), "builders", "x", "y", [{"page": "a.md", "text": "b"}])):
            with self.assertRaises(D.Refused):
                call()


for _name in [n for n in dir(R.Ready) if n.startswith("test_")]:
    setattr(DesignTools, _name, None)


if __name__ == "__main__":
    unittest.main()
