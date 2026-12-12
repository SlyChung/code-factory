"""v19.3 (K9): a goal opens when it is planned, and the readiness review retires with its page sections. Every bold rule
the earlier releases' "every rule stays" tests pin, and that K9 took off a page, is listed here with its reason; the
rule that replaced it is on the page; each page stays under its cap.

    python3 -m unittest tests.test_v19_3_k9_pages
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHY = "a goal opens when it is planned"
REMOVED = {
    "agents/vault/charter.md": (
        "The next phase's tasks stay planned until its readiness review passes;",
        "Anything only the owner decides, a decision that leaves a gap, or a spec that contradicts itself: into the "
        "next readiness review or your digest, with the options and your default, then take your next job.",
    ),
    "method/working-with-the-owner.md": (
        "Before a goal opens, the vault writes `Design/<goal> readiness review.md`",
        "`- [x]` is settled: ready, decided, or moved out of the goal. `- [ ]` is open:",
        "The open items are the agenda for one design session with the owner.",
        "When he signs the review off, the vault writes `reviewed:: <date>` in the goal's note,",
        "A goal cannot open while its review has an open item.",
        "While it reports anything, the write fence refuses the vault's edit that opens the goal",
        "or any of its tasks",
        "`## Gap hunt`",
        "`## Misses`",
        "Ready goals are implemented in phase order without asking:",
        "A pending readiness review is named in it with its path, never carried in it.",
    ),
    "method/spec-system.md": (
        "`reviewed::`",
        "a goal opens only when its review passes",
    ),
}
# what each page says in their place
NOW = {
    "agents/vault/charter.md": (
        "A goal opens when it is planned, and the kit opens it;",
        "Anything only the owner decides, a decision that leaves a gap, or a spec that contradicts itself: into the "
        "next design session or your digest, with the options and your default, then take your next job.",
    ),
    "method/working-with-the-owner.md": (
        "Each condition a section fails is a gap on the unplanned board",
        "A phase opens and closes by the owner's `sign`. Inside an open phase the kit opens a goal",
        "when every goal it comes after is accomplished and no open gap at goal or task level holds it.",
        "It is a design session's agenda with the owner.",
        "A gap closes when the change that fills it lands,",
        "A goal already open stays open",
        "`## Operations`",
        "`## Survey`",
    ),
    "method/spec-system.md": (
        "The kit opens a goal",
    ),
}
# v19.7: a label in NOW the signed table took the bold off ("label, bold off (v19.7)"), by its row
LABEL_OFF = {
    "method/working-with-the-owner.md": {"It is a design session's agenda with the owner.": "R1370",
                                         "`## Operations`": "R1373", "`## Survey`": "R1374"},
}
CAPS = {"agents/vault/charter.md": 1500, "method/working-with-the-owner.md": 2000, "method/spec-system.md": 2000,
        "method/gap-hunt.md": 2000, "method/board.md": 2000, "method/vault-layout.md": 2000}


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def removed_by_k9(page, sentence):
    """The reason K9 took a bold rule off a page, found by the rule's text or a part of it; None if it did not."""
    flat_s = " ".join(sentence.replace("**", "").split())
    gone = REMOVED.get(page, ())
    return WHY if flat_s and any(flat_s == s or flat_s in s for s in gone) else None


class TheRulesThatLeft(unittest.TestCase):
    def test_each_was_bold_before_and_is_gone_now(self):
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
        import test_v19_2_pages as V19_2
        for page, rules in NOW.items():
            now = set(bold((ROOT / page).read_text()))
            for s in rules:
                with self.subTest(page=page, sentence=s[:60]):
                    if s in LABEL_OFF.get(page, {}):          # label, bold off (v19.7): on the page, not bold
                        self.assertTrue(V19_2.not_bold_on_the_page(page, s))
                    else:
                        self.assertIn(s, now)

    def test_no_page_names_the_review_as_a_gate(self):
        for page in CAPS:
            text = " ".join((ROOT / page).read_text().split())
            with self.subTest(page=page):
                self.assertNotIn("factory check vault --ready <goal>", text)
                self.assertNotIn("readiness review.md", text)
                self.assertNotIn("reviewed:: <date>", text)

    def test_each_page_stays_under_its_cap(self):
        for page, cap in CAPS.items():
            with self.subTest(page=page):
                self.assertLess(len((ROOT / page).read_text().split()), cap)


if __name__ == "__main__":
    unittest.main()
