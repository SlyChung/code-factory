"""v17.3 (K5): the inspector's verdict line, `**Verdict:** tests accepted | tests rejected | done accepted | done not
accepted` (closes OPEN Q17).

  letters_source.verdict_of   the one reading: case and markup ignored, one of the four, else "bad" (never a guess)
  read_letters                the header where there is one (verdict_from "line"); no header, the words as before
                              (verdict_from "words"); a header none of the four, no verdict (verdict_from "bad")
  base measures               inspector.tests accepted and its siblings from the line, from the first letter carrying
                              one; before it, from the old sources (the board, the conformance notes, the words)
  Efficiency's Approximate    the words apply to letters before the first line, said with its date
  Health                      a line that is none of the four is a finding (verdictLetters), never a guess
"""
import os
import shutil
import tempfile
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import base_measures as B  # noqa: E402
import efficiency as E  # noqa: E402
import efficiency_records as R  # noqa: E402
import letters_source  # noqa: E402
import names  # noqa: E402  (hooks/, on the path from the collector)
from test_base_measures import L, T0, UTC, day  # noqa: E402
from test_efficiency_figures import MW, TW, W0, records  # noqa: E402
from test_health_source import Base  # noqa: E402

FOUR = ("tests accepted", "tests rejected", "done accepted", "done not accepted")


class TheReading(unittest.TestCase):
    def test_each_of_the_four_with_and_without_markup(self):
        for v in FOUR:
            for written in (v, v.upper(), "**%s**" % v, "`%s`" % v, " %s. " % v):
                with self.subTest(written=written):
                    self.assertEqual(letters_source.verdict_of([written]), v)

    def test_anything_else_is_bad_and_none_is_none(self):
        for written in ("accepted", "tests accepted, mostly", "rejected", "done", "tests accepted | done accepted", ""):
            with self.subTest(written=written):
                self.assertEqual(letters_source.verdict_of([written]), "bad")
        self.assertIsNone(letters_source.verdict_of(None))
        self.assertIsNone(letters_source.verdict_of([]))


class ReadLetters(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="verdict-line-")
        self.addCleanup(shutil.rmtree, self.root, True)
        os.makedirs(os.path.join(self.root, "orchestrator"))

    def put(self, name, verdict=None, subject="a ruling"):
        with open(os.path.join(self.root, "orchestrator", name), "w") as h:
            h.write("**From:** inspector\n**Subject:** %s\n**Asking for:** awareness, no action\n" % subject
                    + ("**Verdict:** %s\n" % verdict if verdict is not None else "") + "\nThe reasons.\n")

    def test_each_of_the_four_read_from_the_line(self):
        for i, v in enumerate(FOUR):
            self.put("2026-11-1%d-inspector-t1-clock-ruling.md" % i, verdict=v)
        self.assertEqual([(L["verdict"], L["verdict_from"]) for L in R.read_letters(self.root, names.Known(tasks=["p1-t1-builders"]))],
                         [(v, "line") for v in FOUR])

    def test_the_line_wins_over_the_words(self):
        self.put("2026-11-10-inspector-t1-tests-rejected.md", verdict="tests accepted")
        self.assertEqual([(L["verdict"], L["verdict_from"]) for L in R.read_letters(self.root, names.Known(tasks=["p1-t1-builders"]))],
                         [("tests accepted", "line")])

    def test_no_line_the_words_as_before(self):
        self.put("2026-11-10-inspector-t1-tests-rejected.md")
        self.put("2026-11-11-inspector-t1-ruling.md", subject="p1-t1-builders: done not accepted")
        self.put("2026-11-12-inspector-t1-fine.md")
        self.assertEqual([(L["verdict"], L["verdict_from"]) for L in R.read_letters(self.root, names.Known(tasks=["p1-t1-builders"]))],
                         [("tests rejected", "words"), ("done not accepted", "words"), (None, None)])

    def test_a_line_none_of_the_four_is_no_verdict(self):
        self.put("2026-11-10-inspector-t1-tests-rejected.md", verdict="mostly fine")
        self.assertEqual([(L["verdict"], L["verdict_from"]) for L in R.read_letters(self.root, names.Known(tasks=["p1-t1-builders"]))],
                         [(None, "bad")], "never a guess, not even from the words")


def V(t, verdict, source):
    x = L("orchestrator", t, "inspector", "awareness, no action", ["p1-t1-builders"], 10)
    x.update(verdict=verdict, verdict_from=source)
    return x


class Measures(unittest.TestCase):
    def test_from_the_line_once_there_is_one(self):
        t1 = T0 + 3600                                   # day 0: before the line
        t2 = T0 + 86400 + 3600                           # day 1: the first letter with the line, and after
        rec = {"letters": [V(t1, "tests rejected", "words"),
                           V(t2, "tests accepted", "line"), V(t2 + 60, "done accepted", "line"),
                           V(t2 + 120, "done not accepted", "line"), V(t2 + 180, "tests rejected", "line"),
                           V(t2 + 240, "tests rejected", "words")],
               "accepted": [(t1, "c0"), (t2 + 300, "c1")],
               "history": {"p1-t1-builders": [(t1, "proposed done"), (t1 + 60, "done"),
                                        (t2 + 400, "proposed done"), (t2 + 460, "done")]}}
        got = B.days(rec, tz=UTC)
        d0, d1 = got[day(0)], got[day(1)]
        self.assertEqual((d0.get("inspector.tests rejected"), d0.get("inspector.tests accepted"),
                          d0.get("inspector.done accepted")), (1, 1, 1), "before the line: the old sources")
        self.assertEqual((d1.get("inspector.tests accepted"), d1.get("inspector.done accepted"),
                          d1.get("inspector.done not accepted"), d1.get("inspector.tests rejected")), (1, 1, 1, 2),
                         "from the line on: the four from the lines (a letter with no line still by its words); the "
                         "conformance note and the board's done no longer counted twice")


class Approximate(unittest.TestCase):
    def doc(self, letters):
        rec = records()
        rec["letters"] = letters
        return E.figures([], rec, [], TW, MW, now=W0 + 3 * 86400, tz=UTC, week_start=W0)

    def test_no_line_yet(self):
        text = " ".join(self.doc([V(W0, "tests rejected", "words")])["approximate"])
        self.assertIn("Tests rejected is read from the words of the inspector's letter about the task (its name or "
                      "subject): no letter carries the Verdict line (v17.3) yet.", text)

    def test_dated_from_the_first_line(self):
        text = " ".join(self.doc([V(W0, "tests rejected", "words"), V(W0 + 86400, "tests accepted", "line"),
                                  V(W0 + 2 * 86400, "tests rejected", "line")])["approximate"])
        self.assertIn("Before %s, tests rejected is read from the words of the inspector's letter about the task (its "
                      "name or subject); since, from its Verdict line." % day_of(W0 + 86400), text)


def day_of(t):
    import datetime
    return datetime.datetime.fromtimestamp(t, UTC).date().isoformat()


class HealthFinding(Base):
    def test_a_line_none_of_the_four_is_a_finding(self):
        self.put("orchestrator/2026-10-10-inspector-t1-ruling.md",
                 "**From:** inspector\n**Asking for:** awareness, no action\n**Verdict:** looks fine\n\nx\n")
        self.put("orchestrator/2026-10-11-inspector-t2-ruling.md",
                 "**From:** inspector\n**Asking for:** awareness, no action\n**Verdict:** tests accepted\n\nx\n")
        self.put("orchestrator/2026-10-11-inspector-t3-ruling.md",
                 "**From:** inspector\n**Asking for:** awareness, no action\n\nx\n")
        src = self.source()
        src.compute()
        got = src.document()[1]["verdictLetters"]
        self.assertEqual(got, [{"d": "2026-10-10", "sender": "inspector", "to": "orchestrator", "mail_id": None}])


if __name__ == "__main__":
    unittest.main()
