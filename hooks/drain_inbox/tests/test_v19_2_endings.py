#!/usr/bin/env python3
"""v19.2 (K1, K7): the Stop hook and an order. An agent that stops with a picked order and nothing filed for it is told,
once, which of the three endings to file (done; a link that holds it: ask, run or wait; stuck); the next stop is let
through, so the line never answers itself. During an order the hook holds no session open for mail.

    python3 -m unittest discover -s hooks/drain_inbox/tests -p 'test_v19_2_endings.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import factory_config  # noqa: E402
import test_drain_inbox as D  # noqa: E402

ORDER = "wo7"


class Endings(D.DrainCase):
    def board(self, f, status, agent=D.AGENT, **more):
        rec = os.path.join(f.root, "docs", "vault", "Board", "record")
        os.makedirs(os.path.join(rec, "orders"), exist_ok=True)
        with open(os.path.join(rec, "board.json"), "w") as h:
            json.dump({"schema": 1}, h)
        with open(os.path.join(rec, "orders", ORDER + ".json"), "w") as h:
            json.dump(dict({"id": ORDER, "task": "p1-t2-builders", "agent": agent, "status": status}, **more), h)

    def test_a_picked_order_with_nothing_filed_is_told_the_three_endings_once(self):
        f = self.factory(mail=False)
        self.board(f, "picked")
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)
        for word in ("factory board done %s" % ORDER, "ask", "run", "wait", "factory board stuck %s" % ORDER):
            self.assertIn(word, err)
        code, err = f.run("s1")
        self.assertEqual(code, 0, "the line never answers itself: " + err)

    def test_a_phase_check_is_told_its_own_ending(self):
        """v22.3: `done` is not the inspector's, and filed stuck the check takes no answer that comes back."""
        f = self.factory(mail=False)
        self.board(f, "picked", kind="phase", task=None)
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)
        self.assertIn("factory board check end %s" % ORDER, err)
        self.assertNotIn("factory board stuck", err)
        self.assertEqual(f.run("s1")[0], 0)

    def test_a_room_whose_places_are_counted_is_told_that_running_subagents_need_no_ending(self):
        """v21.5: the kit tells it to hand each order to background subagents and end its turn."""
        f = self.factory(mail=False, extra_toml="\n[places]\nmost = 24\n")
        self.board(f, "picked", kind="code")
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)
        self.assertIn("subagents are running it in the background, file nothing: end your turn", err)
        self.assertLess(err.index("file nothing"), err.index("factory board done"))
        self.assertEqual(f.run("s1")[0], 0)
        f = self.factory(mail=False, extra_toml="\n[places]\nmost = 0\n")
        self.board(f, "picked", kind="code")
        self.assertNotIn("in the background", f.run("s1")[1], "none counted: as v19.2")

    def test_a_room_in_line_for_a_place_may_end_its_turn(self):
        """v2.0.0 (part 4): it was told to; asked for an ending it filed a healthy order stuck."""
        f = self.factory(mail=False, extra_toml="\n[places]\nmost = 24\n")
        self.board(f, "picked", kind="code")
        floor = os.path.join(f.root, factory_config.load(f.toml).layout["tools_dir"], "floor")
        os.makedirs(floor, exist_ok=True)
        for stem, code in ((D.AGENT, 0), ("somebody", 2)):
            with open(os.path.join(floor, "subagents.json"), "w") as h:
                json.dump({"running": [], "waiting": [{"stem": stem, "order": "wo1"}], "ended": []}, h)
            self.assertEqual(f.run("s1")[0], code)

    def test_a_room_in_line_for_one_order_is_asked_for_the_other_s_ending(self):
        """The sixth review of K3 and K4: a finished order stayed picked and unreported for as long as another waited."""
        f = self.factory(mail=False, extra_toml="\n[places]\nmost = 24\n")
        self.board(f, "picked", kind="code")
        import names
        number = names.short(ORDER)
        orders = os.path.join(factory_config.load(f.toml).vault_dir, "Board", "record", "orders")
        with open(os.path.join(orders, "wo9000.json"), "w") as h:
            json.dump({"id": "wo9000", "agent": D.AGENT, "status": "picked", "kind": "code"}, h)
        floor = os.path.join(f.root, factory_config.load(f.toml).layout["tools_dir"], "floor")
        os.makedirs(floor, exist_ok=True)
        for n, (line, asked) in enumerate(((["wo9000"], ORDER), ([number], "wo9000"), ([number, "wo9000"], None), ([None], None))):
            with open(os.path.join(floor, "subagents.json"), "w") as h:
                json.dump({"running": [], "waiting": [{"stem": D.AGENT, "order": o} for o in line], "ended": []}, h)
            code, err = f.run("s%d" % n)
            self.assertEqual(code, 2 if asked else 0, err)
            if asked:
                self.assertIn("You have %s picked" % asked, err)

    def test_orders_given_under_a_ceiling_since_taken_away_are_several_still(self):
        """Review 12 of v21.5: the loop follows them as several until they end, so the hook asks for no ending either."""
        for waited, several in (([], True), ([ORDER], False)):
            f = self.factory(mail=False, extra_toml="\n[places]\nmost = 0\n")
            self.board(f, "picked", kind="code")
            tools = factory_config.load(f.toml).layout["tools_dir"]
            os.makedirs(os.path.join(f.root, tools, "floor"), exist_ok=True)
            with open(os.path.join(f.root, tools, "floor", "loop.json"), "w") as h:
                json.dump({"several": {D.AGENT: {ORDER: {"status": "picked"}}}, "cleared_waiting": waited}, h)
            self.assertEqual("file nothing: end your turn" in f.run("s1")[1], several, waited)

    def test_an_order_with_its_ending_filed_lets_the_session_stop(self):
        for status in ("reported", "held", "stuck", "done", "open"):
            f = self.factory(mail=False)
            self.board(f, status)
            code, err = f.run("s-" + status)
            self.assertEqual(code, 0, status + ": " + err)

    def test_another_agent_s_picked_order_is_not_this_one_s(self):
        f = self.factory(mail=False)
        self.board(f, "picked", agent="readers")
        self.assertEqual(f.run("s1")[0], 0)

    def test_mail_holds_no_session_open_during_an_order(self):
        f = self.factory(mail=True)
        self.board(f, "picked")
        f.run("s1")                                     # the endings, once
        code, err = f.run("s1")
        self.assertEqual(code, 0, "unread mail waits for housekeeping: " + err)
        self.assertNotIn("hello", err)


class MergeOrder(Endings):
    """The review of #46 (finding 7): a picked merge order ends by recording the commit checked, `factory board checked`;
    `done` is refused for it. The Stop hook names that ending, with the order's commit, and stuck."""

    def test_a_picked_merge_order_is_told_its_own_ending(self):
        f = self.factory(mail=False)
        self.board(f, "picked", kind="merge", repo="/x/builders", commit="c" * 40)
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)
        self.assertIn("factory board checked %s %s" % (ORDER, "c" * 40), err)
        self.assertIn("factory board stuck %s" % ORDER, err)
        self.assertNotIn("factory board done", err)
        self.assertEqual(f.run("s1")[0], 0, "told once")

    def test_an_inspector_with_a_report_in_line_is_asked_for_its_merge_order_s_ending(self):
        """The eleventh review of v2.0.0 part 4, K3: its claims name reports, and hold up nothing it has picked."""
        f = self.factory(mail=False, extra_toml='\n[places]\nmost = 24\n\n[agents.inspector]\ntype = "inspector"\n')
        self.board(f, "picked", agent="inspector", kind="merge", repo="/x/builders", commit="c" * 40)
        floor = os.path.join(f.root, factory_config.load(f.toml).layout["tools_dir"], "floor")
        os.makedirs(floor, exist_ok=True)
        with open(os.path.join(floor, "subagents.json"), "w") as h:
            json.dump({"running": [], "waiting": [{"stem": "inspector", "order": "wo2700"}], "ended": []}, h)
        code, err = f.run("s1", agent="inspector")
        self.assertEqual(code, 2, err)
        self.assertIn("factory board checked %s" % ORDER, err)


class FiledLetter(Endings):
    """The fifth review of #44 (H1, H2): a mail or issue order ends when its letter is filed, and the kit closes it on
    its next pass. Until then the hook does not ask for an ending the agent may not file (done is refused it, and stuck
    would mark finished work stuck)."""
    def test_a_mail_order_whose_letter_is_filed_lets_the_session_stop(self):
        for kind, box in (("mail", D.AGENT), ("issue", "issues")):
            f = self.factory(mail=False)
            self.board(f, "picked", kind=kind, letter="%s/2026-11-30-a-note.md" % box)
            code, err = f.run("s-" + kind)
            self.assertEqual(code, 0, kind + ": " + err)

    def test_a_mail_order_whose_letter_still_waits_is_told_the_endings(self):
        f = self.factory(mail=False)
        box = os.path.join(f.root, "mail", D.AGENT)
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, "2026-11-30-a-note.md"), "w") as h:
            h.write("**From:** builders\n\nWhich port?\n")
        self.board(f, "picked", kind="mail", letter="%s/2026-11-30-a-note.md" % D.AGENT)
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)


class TurnEnded(Endings):
    """The fifth review of #44 (S3): the millwright has no monitor lane, and a quiet pane is not a turn over (a prompt
    or a long silent call is quiet too). The hook stamps <state_dir>/<stem>.turn-ended each time it lets a turn end,
    and never when it holds one open; the loop reads it beside the pane."""
    def stamp(self, f, agent=D.AGENT):
        import glob
        got = glob.glob(os.path.join(f.sb, "state", "*", agent + ".turn-ended"))
        return os.path.getmtime(got[0]) if got else None

    def test_a_stop_let_through_is_stamped(self):
        f = self.factory(mail=False)
        self.assertEqual(f.run("s1")[0], 0)
        self.assertIsNotNone(self.stamp(f))

    def test_a_stop_held_open_is_not(self):
        f = self.factory(mail=False)
        self.board(f, "picked")
        self.assertEqual(f.run("s1")[0], 2)
        self.assertIsNone(self.stamp(f))
        self.assertEqual(f.run("s1")[0], 0)
        self.assertIsNotNone(self.stamp(f))

    def test_unread_mail_holding_the_turn_open_is_not(self):
        f = self.factory(mail=True)
        self.assertEqual(f.run("s1")[0], 2)
        self.assertIsNone(self.stamp(f))


if __name__ == "__main__":
    unittest.main()
