"""v18.2 (K5): the charters and the method page lose what the kit now holds (the stages, holds, done, tracking and
the reports to the vault) and keep every other rule. Every bold sentence of each page as v18.1 shipped it
(tests/fixtures/v18_1_bold.json) is still in the page, word for word, or is listed below with what moved it.

    python3 -m unittest tests.test_v18_2_pages
"""
import json
import pathlib
import re
import unittest

import test_v19_2_pages as V19_2

ROOT = pathlib.Path(__file__).resolve().parent.parent
BEFORE = json.loads((ROOT / "tests" / "fixtures" / "v18_1_bold.json").read_text())

# what the kit holds from v18.2 on; nothing else may leave a page
WHY = ("staging", "holds", "done", "tracking", "reports", "numbers",
       "workers (v18.3)", "held orders (v18.5)", "the spec's requirements (v2.0.0)",
       "own copies (v2.0.0)")      # v18.3 (K3): the vault's Subagents rules, rewritten for its workers (test_v18_3_pages)
REMOVED = {
    "agents/orchestrator/charter.md": {
        "Read the board, claim an open task in the order the board gives, and tell the vault the claim.": "reports",
        "You write the order text. You number it. You dispatch it.": "numbers",
        "Only you issue a work-order number.": "numbers",
        "Every work order runs in two stages, and you hold the second.": "staging",
        "Release the tests stage.": "staging",
        "Send that commit to the inspector as `an inspection`,": "staging",
        "Only then release the code stage.": "staging",
        "Never release it early, and never on the trade's word that the tests are fine.": "staging",
        "When a question or a run request blocks a task, tell the vault:": "holds",
        "When it is answered, tell the vault it has cleared.": "holds",
        "When every order on a task is done, propose the task done to the inspector, as `an inspection`, and tell the "
        "vault.": "done",
        "Stage": "staging",
        "Track": "tracking",
        "poke stalled work": "tracking",
        "Report": "reports",
    },
    "agents/vault/charter.md": {"You set every state, and only on a report:": "reports",
                                "You delegate reading only, to your two readers, and never name a model when you send "
                                "one.": "workers (v18.3)",
                                "A subagent never decides and never writes,": "workers (v18.3)"},
    "agents/inspector/charter.md": {
        "Then confirm the task done to the vault, or tell the vault and the orchestrator why it isn't.": "reports"},
    "agents/trade/charter.md": {
        "Commit on the branch the repository is on.": "own copies (v2.0.0)",
        "The orchestrator releases the tests stage first, and holds the code stage until the inspector accepts your "
        "tests.": "staging",
        "Start a code stage the orchestrator hasn't released.": "staging",
        # v18.5 addendum (K9.3): the kit reads a held order from the hold's file name; the trade no longer writes it
        "tell the orchestrator the order is held on it.": "held orders (v18.5)",
        "tell the orchestrator the order is held.": "held orders (v18.5)"},
    "method/spec-system.md": {
        "Only the vault writes it, and it changes a state only on a report.": "reports",
        "Every report is one letter to the vault.": "reports",
        "A requirement is one sentence with one ID, testable as written, and names the section it proves.": "the spec's requirements (v2.0.0)",
        "When a task changes built behaviour, its tests change with it.": "the spec's requirements (v2.0.0)",
        "In the tests stage the test-maker rewrites each replaced requirement's tests": "the spec's requirements (v2.0.0)",
        "The inspector accepts a change to a frozen test only if every requirement tagged on it is in `replaces:`;":
            "the spec's requirements (v2.0.0)"},
}


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


class TheRulesStay(unittest.TestCase):
    def test_every_bold_sentence_survives_or_is_the_kit_s_now(self):
        for page, sentences in BEFORE.items():
            if V19_2.retired(self, page):                                        # v19.3 (K10)
                continue
            now = set(bold((ROOT / page).read_text()))
            for s in sentences:
                with self.subTest(page=page, sentence=s[:60]):
                    if s not in now and not V19_2.removed_by_v19_2(page, s):    # v19.2: its own list, with reasons
                        self.assertIn(REMOVED.get(page, {}).get(s), WHY, "a rule left the page")

    def test_the_list_names_only_what_left(self):
        for page, gone in REMOVED.items():
            if V19_2.retired(self, page):                                        # v19.3 (K10)
                continue
            now = set(bold((ROOT / page).read_text()))
            for s in gone:
                with self.subTest(page=page, sentence=s[:60]):
                    self.assertIn(s, BEFORE[page])
                    self.assertNotIn(s, now)

    def test_the_orchestrator_keeps_one_sentence_saying_the_kit_holds_them(self):
        # v19.3 (K10): the orchestrator's charter left the kit; the planner keeps no status either
        self.assertTrue(V19_2.retired(self, "agents/orchestrator/charter.md"))
        page = (ROOT / "agents" / "planner" / "charter.md").read_text()
        for gone in ("## Holds", "## Done", "## Tests first, then code", "tell the vault the claim"):
            self.assertNotIn(gone, page)

    def test_the_trade_reports_the_typed_lines(self):
        page = (ROOT / "agents" / "trade" / "charter.md").read_text()
        # v19.2 (K2, K7): the typed lines went with the done letter: the done form carries the commit and the tests
        self.assertNotIn("`Order`, `Stage` and `Commit` lines exactly", page)
        self.assertIn("factory board done <wo> --commit <sha> --test", " ".join(page.split()))

    def test_the_inspector_has_one_address_for_verdicts(self):
        page = (ROOT / "agents" / "inspector" / "charter.md").read_text()
        # v19.2 (K5): one address still: the board; a done report puts the order on its list, and it rules there
        # v19.4 (K2): said where the inspector works a code order, method/inspection.md
        self.assertIn("puts it on the inspector's list", (ROOT / "method" / "inspection.md").read_text())
        self.assertNotIn("confirm the task done to the vault", page)

    def test_the_method_table_says_what_the_kit_reads(self):
        page = (ROOT / "method" / "spec-system.md").read_text()
        self.assertIn("| Event | From | To | What the kit reads |", page)
        self.assertNotIn("Reported by", page)

    def test_the_orchestrator_is_started_per_task_and_ends_when_it_has_dispatched(self):
        # v18.2 (K8): what agents are told; trades and the inspector keep writing to its mailbox, nothing says standing
        # v19.3 (K10): its charter left the kit; the planner's on-demand start is test_agents'
        # (test_the_planner_plans_from_the_spec_one_job_a_session)
        self.assertTrue(V19_2.retired(self, "agents/orchestrator/charter.md"))
        for other in ("trade", "inspector"):
            self.assertNotRegex((ROOT / "agents" / other / "charter.md").read_text(), r"(?i)orchestrator[^.]*standing")

    def test_the_report_letters_stop(self):
        # v18.2 (K3): the kit sets a task's state; the vault's one letter is the kit's mark-built on done
        self.assertFalse((ROOT / "mail" / "templates" / "report.md").exists())
        protocol = " ".join((ROOT / "mail" / "PROTOCOL.md").read_text().split())
        self.assertNotIn("Reports to the vault", protocol)
        self.assertIn("**The kit works a task's state out from its orders;**", protocol)   # v19.2 (K8)
        self.assertIn("a `built` order on the vault's list", protocol)                   # v19.2 (K9): no letter
        self.assertNotIn("`report.md`", (ROOT / "mail" / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
