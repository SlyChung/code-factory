#!/usr/bin/env python3
"""Package 21 (I-1 c, I-2, I-3, I-4): v20's release text is caught up with v19.7 and with the install's walk.

- The upgrading list says how the releases are tagged and what walk the plan prints: 17 releases from v18, 8 from
  v19.0, ending v19.5, v19.6, v19.7, v20; no "16" or "7" left in K1.
- The carried list has v19.7; "v19.1 to v19.6" is gone; what each agent will notice names v19.7's rules.
- The dashboard port's paragraph is under v20's upgrading list, not in v19.7's entry.
- The first, recommended step is a rehearsal from a second clone at the v20 tag, read by its rows; the text says the
  rehearsal does not walk from v18 and its v19.7 row checks charters only.

    python3 -m unittest tests.test_v20_install_text
"""
import os
import re
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def changelog():
    with open(os.path.join(KIT, "CHANGELOG.md"), encoding="utf-8") as h:
        return h.read()


def entry(release, after):
    return changelog().split("\n## %s\n" % release, 1)[1].split("\n## %s\n" % after, 1)[0]


def section(text, heading):
    return text.split("\n### %s\n" % heading, 1)[1].split("\n### ", 1)[0]


def flat(text):
    return " ".join(text.split())


class TheWalk(unittest.TestCase):
    def setUp(self):
        self.v20 = entry("v20", "v19.7")

    def test_k1_counts_v19_7(self):
        k1 = flat(section(self.v20, "One release, one walk, one window (K1)"))
        self.assertIn("a factory on v18 (17 releases) or on v19.0 (8)", k1)
        self.assertNotIn("16 releases", flat(self.v20))
        self.assertIn("carries v19.1 to v19.4 and v19.7", k1)

    def test_the_upgrading_list_tags_and_the_printed_walk(self):
        up = flat(section(self.v20, "Upgrading, for a factory on v18 or on v19.0"))
        self.assertRegex(up, r"`v19\.5`, `v19\.6`, `v19\.7` and `v20`")
        self.assertIn("git -C <kit> fetch --tags", up)
        self.assertIn("17 releases from v18 (8 from v19.0), ending v19.5, v19.6, v19.7, v20", up)
        self.assertIn("names the release and its tag", up)

    def test_the_carried_list_and_no_stale_range(self):
        carried = section(self.v20, "The releases it carries")
        self.assertRegex(carried, r"(?m)^- \*\*v19\.7:\*\*")
        self.assertNotIn("v19.1 to v19.6", self.v20)

    def test_what_each_agent_will_notice_names_v19_7(self):
        notice = flat(section(self.v20, "What each agent will notice"))
        self.assertIn("v19.7", notice)
        self.assertIn("signed table", notice)


class ThePortParagraph(unittest.TestCase):
    def test_it_is_in_v20s_upgrading_list_and_v19_7_reads_as_on_main(self):
        v20 = entry("v20", "v19.7")
        up = flat(section(v20, "Upgrading, for a factory on v18 or on v19.0"))
        self.assertRegex(up, r"dashboard's port[^.]*: nothing required")
        v197 = entry("v19.7", "v19.6")
        self.assertNotIn("package 20", v197)
        self.assertNotIn("public_port", v197)


class TheRehearsalStep(unittest.TestCase):
    def test_the_first_recommended_step_is_a_rehearsal(self):
        up = section(entry("v20", "v19.7"), "Upgrading, for a factory on v18 or on v19.0")
        steps = re.findall(r"(?m)^(\d+)\. \*\*([^*]+)\*\*", up)
        self.assertEqual(steps[0][0], "1")
        self.assertIn("Rehearse", steps[0][1])
        first = flat(up.split("\n2. ", 1)[0])
        for needle in ("(Recommended)", "a second clone", "at the `v20` tag", "/bin/factory rehearsal make`",
                       "/bin/factory rehearsal read`", "does not walk from v18", "charters only"):
            self.assertIn(needle, first, needle)


if __name__ == "__main__":
    unittest.main()
