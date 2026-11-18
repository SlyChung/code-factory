#!/usr/bin/env python3
"""v17.1 (K1): every design gap a build finds is a question note, and the kit counts them (claude_code_dev's V17.1-BRIEF).

A gap found while a goal is `working` is a question note in Questions/<goal>/, with `found: build` (a gap the review or a
design session found before the goal opened: `found: review`) and `kind:`, one of silent, contradiction, interface,
untestable, prerequisite, ruling, other. The readiness review's `## Misses` lists the goal's `found: build` notes, one
line each with its kind: `factory check vault --misses <goal>` prints the section, built from the notes, hand-written
items kept; the vault writes it. Findings, reported and never failing:

  question.found   a question note in a working goal's folder with no `found:`, or one that is not build or review
  question.kind    a missing or unknown `kind:` there
  review.misses    a `found: build` note its goal's review's `## Misses` does not list

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck_gaps.py'
"""
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_fleetcheck import Vault  # noqa: E402

REVIEW = "Design/clock-g2 readiness review.md"


def question(title, found="build", kind="silent", extra=""):
    lines = ["---", "type: question"]
    if found is not None:
        lines.append("found: %s" % found)
    if kind is not None:
        lines.append("kind: %s" % kind)
    return "\n".join(lines) + "\n" + extra + "tags: [question]\n---\n\n# %s\n\nWhat the build needed.\n" % title


def review(misses=""):
    return ("---\ntype: review\ngoal: \"[[clock-g2]]\"\ntags: [review]\n---\n\n# clock-g2 readiness review\n\n"
            "- [x] [[The Tick Clock#^clock-purpose]] ready\n\n## Misses\n\n" + misses)


class Gaps(Vault):
    def found(self, rule):
        import fleetcheck
        findings = []
        failures = fleetcheck.check_vault(self.config(), findings=findings)
        self.assertEqual(failures, [], "a finding never fails the check")
        return [(f["path"], f["found"]) for f in findings if f["rule"] == rule]

    def gap(self, title, **kw):
        rel = "Questions/clock-g2/%s.md" % title
        self.write(rel, question(title, **kw))
        return rel


class Checks(Gaps):
    def test_the_toy_vault_has_none(self):
        for rule in ("question.found", "question.kind", "review.misses"):
            self.assertEqual(self.found(rule), [], rule)

    def test_a_working_goal_s_question_with_no_found_is_a_finding(self):
        rel = self.gap("Where the Lag Is Read", found=None)
        self.assertEqual([p for p, _ in self.found("question.found")], [rel])

    def test_found_is_build_or_review(self):
        rel = self.gap("Where the Lag Is Read", found="later")
        self.assertEqual([p for p, _ in self.found("question.found")], [rel])

    def test_a_missing_or_unknown_kind_is_a_finding(self):
        a = self.gap("No Kind", kind=None)
        b = self.gap("Odd Kind", kind="surprise")
        self.assertEqual(sorted(p for p, _ in self.found("question.kind")), sorted([a, b]))

    def test_every_kind_of_the_table_is_known(self):
        for kind in ("silent", "contradiction", "interface", "untestable", "prerequisite", "ruling", "other"):
            self.gap("Gap %s" % kind, kind=kind, found="review")
        self.assertEqual(self.found("question.kind"), [])

    def test_only_a_working_goal_s_folder_is_held_to_it(self):
        self.write("Questions/clock-g1/An Old One.md", question("An Old One", found=None, kind=None))
        self.write("Questions/Later/Some Day.md", question("Some Day", found=None, kind=None))
        self.assertEqual(self.found("question.found") + self.found("question.kind"), [])

    def test_a_build_gap_the_review_s_misses_does_not_list_is_a_finding(self):
        listed = self.gap("Listed One")
        unlisted = self.gap("Unlisted One", kind="contradiction")
        self.gap("Found Before", found="review")
        self.write(REVIEW, review("- [[Listed One]] · silent\n- a gap noted by hand\n"))
        self.assertEqual([p for p, _ in self.found("review.misses")], [unlisted])

    def test_with_no_review_every_build_gap_is_one(self):
        rel = self.gap("Listed One")
        got = self.found("review.misses")
        self.assertEqual([p for p, _ in got], [rel])
        self.assertIn(REVIEW, got[0][1])


class MissesList(Gaps):
    def misses(self, goal="clock-g2"):
        import fleetcheck
        return fleetcheck.misses(self.config(), goal)

    def test_built_from_the_notes_one_line_each_with_its_kind_hand_items_kept(self):
        self.gap("Where the Lag Is Read")
        self.gap("Two Clocks Disagree", kind="contradiction")
        self.gap("Found Before", found="review")
        self.write(REVIEW, review("- [[Where the Lag Is Read]] · silent\n- a gap noted by hand, before v17.1\n"))
        self.assertEqual(self.misses(), ["## Misses", "",
                                         "- [[Two Clocks Disagree]] · contradiction",
                                         "- [[Where the Lag Is Read]] · silent",
                                         "- a gap noted by hand, before v17.1"])

    def test_a_backfilled_note_says_so(self):
        self.gap("Found Late", extra="backfilled: true\n")
        self.assertEqual(self.misses(), ["## Misses", "", "- [[Found Late]] · silent · backfilled"])

    def test_the_command_prints_it(self):
        import fleetcheck
        self.gap("Where the Lag Is Read")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(fleetcheck.main(["vault", "--misses", "clock-g2"], out, err), 0, err.getvalue())
        self.assertEqual(out.getvalue(), "## Misses\n\n- [[Where the Lag Is Read]] · silent\n")
        self.assertEqual(fleetcheck.main(["vault", "--misses"], out, err), 2)


class Template(unittest.TestCase):
    def test_the_question_template_carries_found_and_kind(self):
        text = open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "agents", "vault", "templates",
                                 "question.md")).read()
        for needle in ("type: question", "found: build", "kind:", "silent", "contradiction", "interface", "untestable",
                       "prerequisite", "ruling", "other", "settled::", "backfilled: true"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
