"""v19.3 (K1, K8, K10): the planner plans the board, the vault keeps only the spec, and the orchestrator retires. Every bold rule the earlier releases'
"every rule stays" tests pin, and that K10 took off a page, is listed here with its reason; the rule that replaced it
is bold on the page; each page stays under its cap.

    python3 -m unittest discover -s tests -p 'test_v19_3_planner_pages.py'
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHY = "the planner plans the board; the vault keeps only the spec; the orchestrator retires"
REMOVED = {
    "agents/vault/charter.md": (
        "orchestrator",
        "You keep the spec, and the board that is built from it.",                  # K8
        "One note per goal and per task.",                                         # K8: the planner's
        "Every task names the spec sections it builds and carries requirements:",
        "A task that changes built behaviour carries `replaces:`:",
        "A design gap is a question note in `Questions/<goal>/`, filed before any letter about it:",   # K3, K8
    ),
    "method/how-the-factory-works.md": (
        "keeps the spec and the board.",
        "The board's only writer; it sets a state only on a report.",
        "Grounds the top-ranked open task in the current phase, and writes and dispatches the work orders, numbered by "
        "the kit,",
        "Only it asks the kit for a work-order number.",
        "Mail goes to the agent: a trade, the vault, the orchestrator.",
    ),
    "method/spec-system.md": (
        "the orchestrator takes the open task with the lowest rank in the current phase.",
    ),
}
# what each page says in their place
NOW = {
    "agents/vault/charter.md": (
        "planner",
        "You keep the spec; the planner builds the board from it.",
        "For a gap on your list, decide in this order:",
        "Is there no way back from the answer? Escalate it:",
        "Does it change more than `vault.gap_section_limit` spec sections? Escalate:",     # R0489 (v19.7): its reason
        "Is it in doubt? Escalate;",                                                       # R0490 (v19.7): its reason
        "Otherwise resolve it yourself:",
    ),
    "method/how-the-factory-works.md": (
        "keeps the spec",
        "It sets a state only on a report.",
        "plans the board from the spec,",
        "Writes the goals, the tasks with their requirements, and each task's work orders, numbered by the kit,",
        "Mail goes to the agent: a trade, the vault, the inspector.",
    ),
    "method/spec-system.md": (
        "the planner writes the orders of the task nearing opening with the lowest rank in its phase.",
    ),
}
# v19.7: a label in NOW the signed table took the bold off ("label, bold off (v19.7)"), by its row
LABEL_OFF = {
    "agents/vault/charter.md": {"planner": "R0481", "For a gap on your list, decide in this order:": "R0487"},
}
CAPS = {"agents/vault/charter.md": 1500, "agents/inspector/charter.md": 1500, "method/how-the-factory-works.md": 2000,
        "method/spec-system.md": 2000, "method/handoff.md": 2000, "method/vault-workers.md": 2000,
        "method/may-do-without-asking.md": 2000}


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def removed_by_k10(page, sentence):
    """The reason K10 took a bold rule off a page, found by the rule's text or a part of it; None if it did not."""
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

    def test_no_kit_page_hands_work_to_the_orchestrator(self):
        for page in CAPS:
            text = " ".join((ROOT / page).read_text().split())
            with self.subTest(page=page):
                self.assertNotRegex(text, r"(?i)the orchestrator (takes|writes|dispatches|has released|never directs)")
                self.assertNotIn("in `orchestrator/`", text)

    def test_each_page_stays_under_its_cap(self):
        for page, cap in CAPS.items():
            with self.subTest(page=page):
                self.assertLess(len((ROOT / page).read_text().split()), cap)


if __name__ == "__main__":
    unittest.main()
