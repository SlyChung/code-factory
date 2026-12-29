#!/usr/bin/env python3
"""v19.2's addendum, as the review of #44 (item 5) states it; A5 waits for the addendum itself.

  A1  Two denials and the order is stuck: the second `rule deny` moves it to stuck, on the owner's list at once, with
      its notes as why; the first returns it to its agent, as before. (The kit stopped an order rejected twice before
      v19.2; in a converted vault nothing limited denials.)
  A3  A letter that asks nothing (an awareness letter, mailclosed.is_notice) never becomes a mail order or an issue
      order, so it never starts a session; it waits for housekeeping.
  A4  An owner's chore (`component: owner`) keeps its recorded state: no order is made for it, by the orchestrator's
      list or the vault's, and no pass works its state out.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_addendum.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_lists as Ls  # noqa: E402

NOW, MIN = Ls.NOW, Ls.MIN
W = Ls.L.W


class A1TwoDenials(Ls.Lists):
    def report(self):
        r = self.form("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_first_denial_returns_it_the_second_makes_it_stuck(self):
        self.report()
        self.assertEqual(self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "the test pins setup", where="inspector").returncode, 0)
        self.assertEqual(self.order()["status"], "picked")
        self.report()
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "still pins setup", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.order()
        self.assertEqual(o["status"], "stuck")
        self.assertIn("denied twice", o["stuck"])
        self.assertIn("still pins setup", o["stuck"])
        stuck = [x["order"] for x in self.board.for_owner(self.board.load(self.vault), W.NOW) if x["why"] == "stuck"]
        self.assertEqual(stuck, [self.wo])


class A3NoticesWait(Ls.Lists):
    def note(self, box, name, ask):
        path = os.path.join(self.root, "mail", box, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("**From:** readers\n**To:** %s\n**Asking for:** %s\n\nThe parser moved.\n" % (box, ask))
        os.utime(path, (NOW - 6000, NOW - 6000))

    def test_an_awareness_letter_is_never_a_mail_order(self):
        self.run_pass(NOW - 3600)
        self.note("builders", "2026-11-30-readers-a-note.md", "awareness, no action")
        self.note("builders", "2026-11-30-readers-a-question.md", "a reply: which parser?")
        self.run_pass()
        letters = [o["letter"] for o in self.orders_of("builders", "mail")]
        self.assertEqual(letters, ["builders/2026-11-30-readers-a-question.md"])

    def test_nor_an_issue_order(self):
        self.note("issues", "2026-11-30-readers-fyi.md", "awareness, no action: the hook was slow once")
        self.run_pass()
        self.assertEqual(self.orders_of("wright", "issue"), [])


class A4OwnersChores(Ls.Lists):
    def test_an_owner_s_chore_keeps_its_state_and_gets_no_order(self):
        self.board.add_task(self.vault, "p1-t8-builders", "p1-clock1", "Order the hardware", "keeper", NOW, component="owner",
                            kind="chore")
        self.board.change(self.vault, "p1-t8-builders", {"state": "open"}, who="keeper", now=NOW)
        self.run_pass()
        self.run_pass(NOW + MIN)
        self.board.derive(self.vault, NOW + 2 * MIN)
        rec = self.board.load(self.vault)
        self.assertEqual(rec.tasks["p1-t8-builders"]["front"]["state"], "open")
        self.assertEqual([o for o in rec.orders.values() if o.get("task") == "p1-t8-builders"], [])
        import floor
        # v19.3 (K1): the planner's list, where the orchestrator's was: an owner's chore is never an orders job
        self.assertNotIn("orders@p1-t8-builders", [j["id"] for j in floor.planner_jobs(self.config(), NOW + 2 * MIN)])


for _cls in (A1TwoDenials, A3NoticesWait, A4OwnersChores):
    for _name in dir(Ls.Lists):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
