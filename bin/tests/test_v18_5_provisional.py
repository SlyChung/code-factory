#!/usr/bin/env python3
"""v18.5 (K1): a reversible gap proceeds on its default. A question that states its default (`default::`) and what
undoes it (`undo::`) is settled at once by a provisional decision (`by: vault`, `by_default: true`, `provisional:
true`, `confirm_by: <design session>`, `made: <time>`); the task is not held. The design session confirms it
(`provisional: confirmed`) or overturns it (`provisional: overturned`, `overturned_by:`), with `answered:` and
`answered_by:`, never the vault. Nothing proceeds because time passed.

  the check     board.provisional: a goal accomplished while a decision of its questions is unconfirmed.
                decision.provisional: a provisional decision whose question has no default or no undo, one linked from
                an interface page, one the vault answered itself, one written while questions.provisional is off
  the letter    `factory check vault --provisional` prints each design session's list for its day's letter: the
                decisions it is to confirm. The letter is named for no task, so it holds none
  overturned    the floor opens again a done task whose question it settled, once

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_provisional.py'
"""
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetcheck as F  # noqa: E402
import test_v18_2_on_demand as OD  # noqa: E402

D7 = "Decisions/D-0007 Lag Is One Tick.md"
Q = "Questions/clock-g2/How Far May the Ledger Lag.md"
G2 = "Board/Goals/clock-g2.md"

QUESTION = """---
type: question
found: build
kind: silent
tags: [question]
---

# How far may the ledger lag?

[[clock-t3]] needs a bound the spec does not give. One tick or two.

default:: one tick
undo:: change the bound in the ledger's settings; nothing else reads it

settled:: [[D-0007 Lag Is One Tick]]
"""

DECISION = """---
type: decision
by: vault
by_default: true
provisional: true
confirm_by: claude_design
made: 2026-11-25T14:00
tags: [decision]
---

# D-0007 Lag Is One Tick

The ledger may lag one tick, the question's default.
"""


class Provisional(F.Vault):
    def setUp(self):
        super().setUp()
        os.remove(self.P("Questions/How Far May the Ledger Lag.md"))
        self.write(Q, QUESTION)
        self.write(D7, DECISION)

    def rules(self):
        return [(f["rule"], f["path"]) for f in self.failures()]

    def test_a_gap_with_a_default_and_an_undo_is_decided(self):
        self.assertEqual(self.failures(), [])

    def test_no_default_or_no_undo(self):
        self.edit(Q, "default:: one tick\n", "")
        self.assertFails("decision.provisional", D7, found="default")
        self.edit(Q, "undo:: change the bound in the ledger's settings; nothing else reads it\n", "default:: one tick\n")
        self.assertFails("decision.provisional", D7, found="undo")

    def test_one_linked_from_an_interface_page(self):
        self.write("Specs/Interfaces/Store to Ledger.md", "---\ntype: interface\ntags: [interface]\n---\n\n"
                   "# Store to Ledger\n\nThe lag is [[D-0007 Lag Is One Tick]].\n")
        self.assertFails("decision.provisional", D7, found="interface")

    def test_the_vault_never_confirms_its_own(self):
        self.edit(D7, "provisional: true\n", "provisional: confirmed\nanswered: 2026-11-26T09:00\nanswered_by: vault\n")
        self.assertFails("decision.provisional", D7, found="never confirms its own")
        self.edit(D7, "answered_by: vault\n", "answered_by: claude_design\n")
        self.assertEqual(self.failures(), [])

    def test_the_marks_it_must_carry(self):
        self.edit(D7, "confirm_by: claude_design\n", "")
        self.assertFails("decision.provisional", D7, found="confirm_by")
        self.edit(D7, "provisional: true\n", "provisional: maybe\nconfirm_by: claude_design\n")
        self.assertFails("decision.provisional", D7, found="maybe")

    def test_off_everything_waits_as_today(self):
        self.settings('\n[questions]\nprovisional = false\n')
        self.assertFails("decision.provisional", D7, found="questions.provisional")

    def test_a_goal_accomplished_with_one_unconfirmed_fails_confirmed_it_passes(self):
        for t in ("clock-t3", "clock-t4", "clock-t5", "clock-t6"):
            import re
            with open(self.P("Board/Tasks/%s.md" % t)) as h:
                text = h.read()
            self.write("Board/Tasks/%s.md" % t, re.sub(r"(?m)^state: .*$", "state: done", text, count=1))
        self.edit(G2, "state: working\n", "state: accomplished\naccomplished: 2026-11-26\n")
        self.assertFails("board.provisional", G2, found="D-0007")
        self.edit(D7, "provisional: true\n", "provisional: confirmed\nanswered: 2026-11-26T09:00\nanswered_by: claude_design\n")
        self.assertNotIn("board.provisional", [r for r, _ in self.rules()])

    def test_the_day_s_letter_lists_it(self):
        import fleetcheck
        got = fleetcheck.provisional_list(self.config())
        self.assertEqual(list(got), ["claude_design"])
        self.assertEqual(len(got["claude_design"]), 1)
        line = got["claude_design"][0]
        for part in ("[[D-0007 Lag Is One Tick]]", "[[How Far May the Ledger Lag]]", "one tick", "clock-t3"):
            self.assertIn(part, line)
        out, err = io.StringIO(), io.StringIO()
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        self.assertEqual(fleetcheck.main(["vault", "--provisional"], out=out, err=err), 0, err.getvalue())
        self.assertIn("claude_design", out.getvalue())
        self.assertIn("D-0007", out.getvalue())
        self.edit(D7, "provisional: true\n", "provisional: confirmed\nanswered: 2026-11-26T09:00\nanswered_by: claude_design\n")
        self.assertEqual(fleetcheck.provisional_list(self.config()), {}, "confirmed: nothing left to confirm")


class TheLetterHoldsNothing(unittest.TestCase):
    def test_a_letter_named_for_no_task_holds_none(self):
        sys.path.insert(0, F.BIN)
        import taskholds
        owed = [{"task": None, "name": "2026-11-25-vault-provisional-decisions.md", "box": "claude_design",
                 "date": "2026-11-25", "sender": "vault", "wo": None, "subject": "x"}]
        self.assertEqual(taskholds.holds("clock-t3", "claimed", owed, [], "owner", ["vault"]), [])


class Overturned(OD.OnDemand):
    def test_overturned_opens_the_task_again_once(self):
        self.task_note("clock-t3", state="done", rank=3)
        os.makedirs(os.path.join(self.vault, "Questions", "clock-g1"), exist_ok=True)
        with open(os.path.join(self.vault, "Questions", "clock-g1", "How Far May the Ledger Lag.md"), "w") as h:
            h.write(QUESTION)
        os.makedirs(os.path.join(self.vault, "Decisions", "clock-g1"), exist_ok=True)
        with open(os.path.join(self.vault, "Decisions", "clock-g1", "D-0007 Lag Is One Tick.md"), "w") as h:
            h.write(DECISION.replace("provisional: true\n", "provisional: overturned\nanswered: 2026-11-26T09:00\n"
                                     "answered_by: claude_design\noverturned_by: \"[[D-0008 Lag Is Two Ticks]]\"\n"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "overturned")
        import floor
        floor.overturned_pass(self.config(), OD.NOW)
        floor.apply_writes(self.config(), OD.NOW)
        self.assertEqual(self.task_state("clock-t3"), "open")
        self.set_done("clock-t3")
        floor.overturned_pass(self.config(), OD.NOW + 60)
        floor.apply_writes(self.config(), OD.NOW + 60)
        self.assertEqual(self.task_state("clock-t3"), "done", "once")

    def set_done(self, tid):
        import re
        path = os.path.join(self.vault, "Board", "Tasks", "clock-g1", tid + ".md")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(re.sub(r"(?m)^state: .*$", "state: done", text, count=1))
        self.git("commit", "-q", "-am", "done again")


for _name in [n for n in dir(OD.OnDemand) if n.startswith("test")]:
    setattr(Overturned, _name, None)


if __name__ == "__main__":
    unittest.main()


class Pages(unittest.TestCase):
    def flat(self, rel):
        with open(os.path.join(F.KIT, rel)) as h:
            text = h.read()
        return text, " ".join(text.replace("**", "").replace("> ", "").split())

    def test_the_charter_s_callout_in_place(self):
        text, flat = self.flat("agents/vault/charter.md")
        sys.path.insert(0, os.path.join(F.KIT, "hooks", "capcheck"))
        import capcheck
        self.assertLess(capcheck.words(os.path.join(F.KIT, "agents/vault/charter.md")), 1500)
        self.assertIn("What the system does is not yours: a gap whose default one edit undoes proceeds on it "
                      "provisionally; any other is parked with options and your default.", flat)

    def test_the_procedure_on_working_with_the_owner(self):
        text, flat = self.flat("method/working-with-the-owner.md")
        self.assertLess(len(text.split()), 2000)
        # v19.7 (R1383): "The vault never answers its own" ends in "," and its reason follows
        for words in ("## A reversible gap proceeds on its default", "provisional: true", "confirm_by:",
                      "factory check vault --provisional", "The vault never answers its own,",
                      "Nothing proceeds because time passed", "a question with no default, anything only the owner "
                      "decides, and a change to a requirement already built or to an interface page two components "
                      "share"):
            self.assertIn(words, flat)

    def test_the_templates(self):
        _, q = self.flat("agents/vault/templates/question.md")
        self.assertIn("default::", q)
        self.assertIn("undo::", q)
        _, d = self.flat("agents/vault/templates/decision.md")
        for words in ("provisional: true", "confirm_by:", "made:", "answered_by:", "overturned_by:"):
            self.assertIn(words, d)
