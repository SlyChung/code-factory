#!/usr/bin/env python3
"""Review of #29, item 1: a waiting notice does not block the fresh start.

  clear      `fleetfresh.clear` passes over a letter `is_notice` calls a notice: an inbox holding only notices is clear.
             A letter that asks anything still stops the restart, and so does a letter with no `Asking for:` line (it
             cannot be told apart, so it counts as asking). The inspector's inspection in hand still holds it.
  one pass   the watcher runs the fresh pass before the notice batch; an agent restarted fresh is not batch-poked about
             its notices for watch.notice_minutes after the restart: its new session reads its inbox after its note
  the page   method/handoff.md: "no letter that asks anything is waiting"

v19.2 (K6): the vault, the inspector and a trade work from their job lists and are no longer restarted (the kit clears
their sessions at each order's end), so these rows run on the standing orchestrator, the one type the pass restarts.

    python3 -m unittest discover -s bin/tests -p 'test_v17_8_review_notices.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetfresh as F  # noqa: E402
import test_fleetwatch as W  # noqa: E402
import test_v17_8_fresh as V  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTICE = "awareness, no action: v17.7 is installed"
ASKING = "a reply: which zone the clock uses"


class Clear(F.Fresh):
    def setUp(self):
        super().setUp()
        for d in ("inspector", "kit", "mail/keeper", "mail/orchestrator", "mail/inspector", "mail/issues"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.write_config(V.INSPECTOR)
        self.standing()           # v19.2 (K6): the orchestrator, standing, is the one the fresh pass restarts

    def put(self, box, slug, ask):
        with open(os.path.join(self.root, "mail", box, "2026-11-20-orchestrator-%s.md" % slug), "w") as h:
            h.write("**From:** orchestrator\n" + ("**Asking for:** %s\n" % ask if ask else ""))

    def orchestrator(self):
        """v19.2 (K6): the orchestrator's outcome, idle and large on its own numbers (15 minutes, 120,000)."""
        return dict(self.run_pass({"orchestrator": self.lane(ctx=130000, idle_minutes=20)}))["orchestrator"]

    def test_an_idle_large_vault_with_one_notice_waiting_is_restarted(self):
        # v19.2 (K6): the vault works from its job list and is not restarted, notice or not; the orchestrator with one
        # notice waiting is
        self.put("keeper", "release-out", NOTICE)
        out = dict(self.run_pass({"keeper": self.lane(ctx=130000, idle_minutes=20)}))
        self.assertEqual(out["keeper"], F.LISTED)
        self.assertEqual(self.restarted, [])
        self.put("orchestrator", "release-out", NOTICE)
        self.assertEqual(self.orchestrator(), "restarted")
        self.assertEqual(self.restarted, ["orchestrator"])

    def test_with_one_asking_letter_it_is_not(self):
        # v19.2 (K6): on the orchestrator, which the pass still restarts
        self.put("orchestrator", "release-out", NOTICE)
        self.put("orchestrator", "clock-zone", ASKING)
        self.assertEqual(self.orchestrator(), "not: a letter waiting")
        self.assertEqual(self.restarted, [])

    def test_a_letter_with_no_asking_line_still_stops_it(self):
        # v19.2 (K6): on the orchestrator, which the pass still restarts
        self.put("orchestrator", "clock-zone", None)
        self.assertEqual(self.orchestrator(), "not: a letter waiting")

    def test_the_inspector_with_a_notice_and_an_inspection_is_held_by_the_inspection(self):
        # v19.2 (K6): the inspector works from its job list and is never restarted, so its inspection is never cut short:
        # no line, no restart
        self.put("inspector", "release-out", NOTICE)
        self.put("inspector", "clock-t4-tests", "an inspection: the tests commit 1a2b3c4")
        out = dict(self.run_pass({"inspector": self.lane(ctx=130000, idle_minutes=20)}))
        self.assertEqual(out["inspector"], F.LISTED)
        self.assertEqual((self.said, self.restarted), ([], []))


class OnePass(W.Watch):
    """One turn of the watcher, as `factory watch` runs it: the fresh pass, then the mail pass with its notice batch."""

    def turn(self, lanes, now=W.NOW):
        import fleetfresh
        import fleetwatch
        config = self.config()
        restarted = []

        def note(path, before, timeout):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("nothing in hand\n")
            return True
        fresh = fleetfresh.pass_once(config, now, lanes=lanes, say=lambda s, l: None, restart=restarted.append,
                                     wait_for_note=note, running=lambda s: True)
        mail = fleetwatch.mail_pass(config, now, lanes=lanes, poke=lambda s, l: self.poked.append((s, l)),
                                    running=lambda s: True, gate_shut=lambda: False, reads=set())
        return dict(fresh), restarted, mail

    def big(self):
        return {"context_tokens": 130000, "last_call": W.NOW - 20 * 60, "state": "idle", "subs_running": 0}

    def test_an_agent_due_both_gets_the_fresh_start_and_no_batch_poke(self):
        # v19.2 (K6): on the standing orchestrator; a trade works from its job list and is not restarted
        self.standing()
        self.letter("orchestrator", "release-out", 90, sender="keeper", ask=NOTICE)
        fresh, restarted, _ = self.turn({"orchestrator": self.big(), "builders": self.big()})
        self.assertEqual((fresh["orchestrator"], restarted), ("restarted", ["orchestrator"]))
        self.assertEqual(fresh["builders"], F.LISTED)
        self.assertEqual(self.poked, [], "the new session reads its notices after its note")
        self.assertNotIn("notice_batch", [e["kind"] for e in self.log()])

    def test_the_batch_comes_again_once_notice_minutes_have_passed_since_the_restart(self):
        # v19.2 (K6): on the standing orchestrator, the one the fresh pass still restarts
        self.standing()
        self.letter("orchestrator", "release-out", 90, sender="keeper", ask=NOTICE)
        _, restarted, _ = self.turn({"orchestrator": self.big()})
        self.assertEqual(restarted, ["orchestrator"])
        small = {"orchestrator": {"context_tokens": 20000, "last_call": W.NOW + 50 * 60, "state": "idle", "subs_running": 0}}
        self.turn(small, now=W.NOW + 59 * 60)
        self.assertEqual(self.poked, [])
        self.turn(small, now=W.NOW + 61 * 60)
        self.assertEqual(self.poked, [("orchestrator", "1 notice waiting: read it, then file it")])

    def test_the_loop_runs_the_fresh_pass_before_the_mail_pass(self):
        with open(os.path.join(KIT, "bin", "fleetwatch.py")) as h:
            whole = h.read()
        src = whole.split("def main(", 1)[1]
        for part in src.split("while True:"):                 # the second review of #44 (F1): the passes after the
            self.assertLess(part.index("pass_once("), part.index("turn("))      # fresh pass are turn()'s, mail among them
        self.assertIn('PASSES = ("runs", "floor", "loop", "mail", "open", "morning")', whole)


class ThePage(unittest.TestCase):
    def test_the_page_says_no_letter_that_asks_anything(self):
        page = " ".join(open(os.path.join(KIT, "method", "handoff.md")).read().replace("**", "").split())
        self.assertIn("no letter that asks anything is waiting", page)
        self.assertNotIn("your inbox is empty", page)
        self.assertLess(len(page.split()), 2000)


if __name__ == "__main__":
    unittest.main()
