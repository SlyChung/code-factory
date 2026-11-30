#!/usr/bin/env python3
"""v17.8 (K2): the vault, the orchestrator and the inspector start fresh between jobs.

  covered    fresh.agents left out means every trade, the vault, the orchestrator and the inspector; never the
             millwright
  numbers    their own defaults: idle 15 minutes, large over 120,000, a note of 300 words for the vault and 150 for the
             others; a trade's stay 5 minutes, 80,000, 150 words; [fresh.<type>] or an agent's own `fresh` table changes
             either number
  clear      as for a trade (inbox empty, no subagent, no request running); the inspector also holds while an
             inspection is in hand (a letter asking `an inspection` at its inbox's top)
  the note   outside the vault's notes: never listed by the vault check, never served by the mailroom's vault or file
             tools (.factory is a never-served folder)
  record     the fresh pass's record carries the agent's type
  the page   method/handoff.md holds the rule; each charter carries one line pointing there

v19.2 (K6): the vault, the inspector and a trade work from their job lists and are no longer restarted (the kit clears
their sessions at each order's end); of the three, the orchestrator is the one the pass still restarts.

    python3 -m unittest discover -s bin/tests -p 'test_v17_8_fresh.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetfresh as F  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INSPECTOR = '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n\n[agents.wright]\ntype = "millwright"\ndir = "kit"\n'


class Core(F.Fresh):
    def write_config(self, extra=""):
        super().write_config(extra)
        self.standing()           # v18.2 (K7): the fresh pass restarts a standing orchestrator; on demand, never

    def setUp(self):
        super().setUp()
        for d in ("inspector", "kit", "mail/keeper", "mail/orchestrator", "mail/inspector", "mail/issues"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.write_config(INSPECTOR)

    def test_the_three_are_covered_by_default_and_never_the_millwright(self):
        import fleetfresh
        self.assertEqual(fleetfresh.agents(self.config()), ["keeper", "orchestrator", "builders", "readers", "inspector"])

    def test_each_restarted_when_idle_large_and_clear(self):
        # v19.2 (K6): the vault and the inspector work from their job lists and are not restarted; the orchestrator is,
        # and its record carries its type
        lanes = {s: self.lane(ctx=130000, idle_minutes=16) for s in ("keeper", "orchestrator", "inspector")}
        out = dict(self.run_pass(lanes))
        self.assertEqual([out[s] for s in ("keeper", "orchestrator", "inspector")], [F.LISTED, "restarted", F.LISTED])
        self.assertEqual(self.restarted, ["orchestrator"])
        self.assertEqual({e["agent"]: e["type"] for e in self.log()}, {"orchestrator": "orchestrator"})

    def test_not_when_any_fails(self):
        # v19.2 (K6): busy and small on the orchestrator's numbers (15 minutes, 120,000), not the vault's: the vault is
        # no longer restarted
        for lane, why in ((self.lane(ctx=130000, idle_minutes=10), "busy"), (self.lane(ctx=110000, idle_minutes=20), "small")):
            with self.subTest(why=why):
                self.restarted = []
                out = dict(self.run_pass({"orchestrator": lane}))
                self.assertTrue(out["orchestrator"].startswith("not: " + why), out["orchestrator"])
                self.assertEqual(self.restarted, [])
        self.letter("orchestrator")
        out = dict(self.run_pass({"orchestrator": self.lane(ctx=130000, idle_minutes=20)}))
        self.assertEqual(out["orchestrator"], "not: a letter waiting")

    def test_the_inspector_held_by_an_inspection_in_hand(self):
        # v19.2 (K6): the inspector works from its job list and is never restarted, so an inspection in hand is never
        # cut short: no line, no restart
        with open(os.path.join(self.root, "mail", "inspector", "2026-11-20-orchestrator-clock-t4-tests.md"), "w") as h:
            h.write("**From:** orchestrator\n**Asking for:** an inspection: the tests commit 1a2b3c4\n")
        out = dict(self.run_pass({"inspector": self.lane(ctx=130000, idle_minutes=20)}))
        self.assertEqual(out["inspector"], F.LISTED)
        self.assertEqual((self.said, self.restarted), ([], []))

    def test_the_line_carries_the_note_s_cap_so_one_edit_changes_it(self):
        # v19.2 (K6): the vault is told nothing (not restarted), so the one edit is [fresh.orchestrator]'s note_words
        lanes = {s: self.lane(ctx=130000, idle_minutes=16) for s in ("keeper", "orchestrator")}
        self.run_pass(lanes)
        said = dict(self.said)
        self.assertNotIn("keeper", said)
        self.assertEqual(said["orchestrator"], "Write your handoff note now (at most 150 words), then stop.")
        self.write_config(INSPECTOR + '\n[fresh.orchestrator]\nnote_words = 200\n')
        self.said = []
        self.run_pass({"orchestrator": self.lane(ctx=130000, idle_minutes=16)})
        self.assertEqual(self.said, [("orchestrator", "Write your handoff note now (at most 200 words), then stop.")])

    def test_a_trade_keeps_its_numbers(self):
        # v19.2 (K6): a trade is not restarted even on its own numbers (idle 6 minutes, 90,000); the orchestrator on the
        # same lane is held by its own (15 minutes)
        out = dict(self.run_pass({"builders": self.lane(ctx=90000, idle_minutes=6),
                                  "orchestrator": self.lane(ctx=90000, idle_minutes=6)}))
        self.assertEqual(out["builders"], F.LISTED)
        self.assertTrue(out["orchestrator"].startswith("not: busy"), out["orchestrator"])
        self.assertEqual(self.restarted, [])


class Numbers(F.Fresh):
    def test_the_two_sets_of_defaults(self):
        cfg = self.config()
        self.assertEqual(cfg.fresh_for("keeper"), {"idle_minutes": 15, "threshold": 120000, "note_words": 300})
        self.assertEqual(cfg.fresh_for("orchestrator"), {"idle_minutes": 15, "threshold": 120000, "note_words": 150})
        self.assertEqual(cfg.fresh_for("builders"), {"idle_minutes": 5, "threshold": 80000, "note_words": 150})

    def test_an_override_by_type_and_by_agent(self):
        self.write_config('\n[fresh.vault]\nidle_minutes = 30\n\n[fresh.trade]\nthreshold = 90000\n')
        cfg = self.config()
        self.assertEqual(cfg.fresh_for("keeper")["idle_minutes"], 30)
        self.assertEqual(cfg.fresh_for("builders")["threshold"], 90000)
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('[agents.readers]\ntype = "trade"\ndir = "readers"\n',
                                 '[agents.readers]\ntype = "trade"\ndir = "readers"\nfresh = { threshold = 60000 }\n'))
        cfg = self.config()
        self.assertEqual(cfg.fresh_for("readers")["threshold"], 60000)
        self.assertEqual(cfg.fresh_for("builders")["threshold"], 90000)

    def test_bad_values_are_refused(self):
        import factory_config
        for extra in ('\n[fresh.vault]\nidle_minutes = 0\n', '\n[fresh.vault]\nnote_words = "many"\n',
                      '\n[fresh.vault]\nfresh_words = 3\n', '\n[fresh.millwright]\nidle_minutes = 20\n'):
            with self.subTest(extra=extra):
                self.write_config(extra)
                with self.assertRaises(factory_config.ConfigError):
                    self.config()


import test_fleetcheck as C  # noqa: E402


class TheVaultCheckNeverListsIt(C.Vault):
    def test_the_vault_s_note_is_no_note_of_the_vault(self):
        os.makedirs(self.P(".factory"))
        with open(self.P(".factory/handoff.md"), "w") as h:
            h.write("the job in hand: the readiness review of clock-g3, half read\n")
        with open(self.P(".factory/.gitignore"), "w") as h:
            h.write("*\n")
        self.assertEqual(self.failures(), [])
        import fleetcheck
        checker = fleetcheck.Check(self.config()) if hasattr(fleetcheck, "Check") else None
        if checker is not None:
            checker.read()
            self.assertFalse([r for r in checker.notes if ".factory" in r])


class TheNoteStaysOutside(unittest.TestCase):
    def test_never_served_by_the_mailroom(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import never_served
        self.assertIn(".factory", never_served.NEVER_DIRS)


class ThePage(unittest.TestCase):
    def test_the_page_and_each_charter_s_line(self):
        page = " ".join(open(os.path.join(KIT, "method", "handoff.md")).read().replace("**", "").split())
        for needle in ("Write your handoff note now (at most N words), then stop.", ".factory/handoff.md", "never committed",
                       "after its rules and before its inbox", "300 words", "150 words", "nothing that belongs in the vault",
                       "Decisions/", "about to dispatch", "nothing but what it waits on"):
            with self.subTest(needle=needle):
                self.assertIn(needle, page)
        self.assertLess(len(page.split()), 2000)
        self.assertIn("handoff.md", open(os.path.join(KIT, "method", "README.md")).read())
        for kind in ("vault", "orchestrator", "inspector", "trade", "millwright"):
            text = open(os.path.join(KIT, "agents", kind, "charter.md")).read()
            with self.subTest(charter=kind):
                if kind == "orchestrator":       # v19.2 (K6): a type that works from a list keeps no note
                    self.assertIn("method/handoff.md", text)
                else:
                    self.assertNotIn("method/handoff.md", text)
                self.assertLess(len(text.split()), 1500)


if __name__ == "__main__":
    unittest.main()
