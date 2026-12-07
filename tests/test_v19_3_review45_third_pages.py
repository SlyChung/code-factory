#!/usr/bin/env python3
"""The third review of #45 and the owner's three rulings (2026-12-04), on the pages:

- a task whose every requirement is met reaches done through one check order (`kind: met`) the inspector rules on;
- a change order is the same one again by what it says (`Digest:`), not by its file name;
- five requirement forms pass: When, While, Where, If ... then, and plain "The <thing> shall <result>";
- a change order that touches a built section writes a pending callout naming the change order, and its commit's
  `Replaces:` names the built requirements it changes or removes, for the planner's task.

Every bold rule a page loses is listed below with what replaced it.

    python3 -m unittest tests.test_v19_3_review45_third_pages
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHY = "the owner's ruling of 2026-12-04 (the third review of #45)"

REMOVED = {
    "method/spec-system.md": (
        "the change goes in a `> [!pending]` callout naming its task,",     # no task exists when the change applies
    ),
}
# what each page says in their place, or newly, bold
NOW = {
    "method/spec-system.md": (
        "the change goes in a `> [!pending]` callout naming its change order,",
        "The vault writes the change as a pending callout",
    ),
    "method/change-orders.md": (
        "A built section keeps its built text:",
        "`Replaces` is each built requirement it changes or removes:",
    ),
    "agents/inspector/charter.md": (
        "A check order (`kind: met`)",
    ),
}
# and in plain words
WORDS = {
    "method/spec-system.md": ('"While", "Where", "If ..., then", or plain "The <thing> shall',),
    "method/change-orders.md": ("Digest: 5d41402abc4b2a76", "Replaces: clock-store-commits-r1, clock-store-commits-r2",
                                "the same text under another name is refused"),
    "agents/planner/charter.md": ("taken from the change order's `Replaces:`",),
}
CAPS = {"method/spec-system.md": 2000, "method/change-orders.md": 2000, "agents/inspector/charter.md": 1500,
        "agents/planner/charter.md": 1500}


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def flat(page):
    return " ".join((ROOT / page).read_text().split())


def removed_by_ruling(page, sentence):
    """The reason the rulings took a bold rule off a page, found by the rule's text or a part of it; None if not."""
    flat_s = " ".join(sentence.replace("**", "").split())
    return WHY if flat_s and any(flat_s == s or flat_s in s for s in REMOVED.get(page, ())) else None


class ThePages(unittest.TestCase):
    def test_each_rule_that_left_was_bold_before_and_is_gone_now(self):
        before = {}
        for name in ("v18_1_bold.json", "v19_1_bold.json"):
            for page, rules in json.loads((ROOT / "tests" / "fixtures" / name).read_text()).items():
                before.setdefault(page, []).extend(rules)
        for page, gone in REMOVED.items():
            now = set(bold((ROOT / page).read_text()))
            for s in gone:
                with self.subTest(page=page, sentence=s[:60]):
                    self.assertIn(s, before[page])
                    self.assertNotIn(s, now)

    def test_what_replaced_them_is_bold_on_the_page(self):
        for page, rules in NOW.items():
            now = set(bold((ROOT / page).read_text()))
            for s in rules:
                with self.subTest(page=page, sentence=s[:60]):
                    self.assertIn(s, now)

    def test_the_words(self):
        for page, words in WORDS.items():
            for w in words:
                with self.subTest(page=page, words=w[:60]):
                    self.assertIn(w, flat(page))

    def test_each_page_stays_under_its_cap(self):
        for page, cap in CAPS.items():
            with self.subTest(page=page):
                self.assertLess(len((ROOT / page).read_text().split()), cap)


if __name__ == "__main__":
    unittest.main()
