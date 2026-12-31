#!/usr/bin/env python3
"""v19.3 (K4): a task's work orders, as the kit holds them.

  already true   `factory board met <requirement> --where "<where>"`, the planner's: a requirement the code already
                 meets gets no order; it is recorded against the requirement and shows on the task's note
  stuck          an order denied past board.denials_before_stuck is a job on the planner's list; the planner writes its
                 replacement and `factory board withdraw <wo> --replaced-by <wo>` withdraws it with a link both ways, and
                 it leaves the owner's list; an order stuck by the stuck form is never on the planner's list
  budget         board.order_budget, tokens by kind of order, unset by default: an order that ended over it is one line
                 on Health; with none set nothing is flagged; nothing is refused or stopped
  the page       method/planning.md's table, each row, for the planner's skill

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_orders.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
KIT = os.path.dirname(os.path.dirname(HERE))


class Orders(Wd.Watched):
    def b(self, *args, where="planner"):
        r = self.run_board(*args, where=where)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def denied_past(self):
        """The fixture's picked order reported and denied twice: stuck by denials (board.denials_before_stuck 1)."""
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one", where="builders")
        self.b("rule", self.wo, "deny", "--failed", "t2-r1", "the test does not prove r1", where="inspector")
        self.b("done", self.wo, "--commit", "abc1235", "--test", "t2-r1=test_one", where="builders")
        self.b("rule", self.wo, "deny", "--failed", "t2-r1", "still not", where="inspector")
        self.assertEqual(self.status(self.wo), "stuck")

    def planner_jobs(self):
        import floor
        return [j["id"] for j in floor.planner_jobs(self.config(), NOW)]

    def owners(self):
        return [o["order"] for o in self.board.for_owner(self.board.load(self.vault), NOW)]


class AlreadyTrue(Orders):
    def test_a_requirement_already_true_is_recorded_and_shows_on_the_task(self):
        r = self.b("met", "t2-r2", "--where", "store/commit.py:40, test_no_empty_commit")
        self.assertIn("t2-r2", r.stdout)
        req = next(q for q in self.board.requirements(self.board.load(self.vault).tasks["p1-t2-builders"])
                   if q["id"] == "t2-r2")
        self.assertIn("met:: store/commit.py:40, test_no_empty_commit", [l.strip() for l in req.get("lines") or []])
        with open(os.path.join(self.vault, "Board", "Tasks", "p1-clock1", "p1-t2-builders.md")) as h:
            self.assertIn("met:: store/commit.py:40", h.read())

    def test_a_requirement_already_true_is_not_uncovered_on_the_unplanned_board(self):
        import unplanned
        def uncovered():
            rec = self.board.load(self.vault)
            return [r["missing"] for r in unplanned.coverage_rows(rec) if r["rule"] == "uncovered"
                    and r["holds"] == ["p1-t2-builders"]]
        self.b("add", "order", "p1-t2-builders", "store-the-piece", "--covers", "t2-r1")
        self.assertIn("t2-r2: no order covers it", uncovered())
        self.b("met", "t2-r2", "--where", "store/commit.py:40, test_no_empty_commit")
        self.assertNotIn("t2-r2: no order covers it", uncovered(), "met:: is covered: it gets no order")

    def test_met_is_the_planners(self):
        r = self.run_board("met", "t2-r2", "--where", "x", where="builders")
        self.assertNotEqual(r.returncode, 0)

    def test_met_names_a_requirement_of_the_board(self):
        r = self.run_board("met", "t2-r9", "--where", "x", where="planner")
        self.assertEqual(r.returncode, 2)
        self.assertIn("t2-r9", r.stderr)


class StuckByDenials(Orders):
    def test_on_the_planners_list(self):
        self.denied_past()
        self.assertIn("stuck@" + self.wo, self.planner_jobs())

    def test_stuck_by_the_form_is_not(self):
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name", where="builders")
        self.assertNotIn("stuck@" + self.wo, self.planner_jobs())
        self.assertIn(self.wo, self.owners(), "the owner's, as before")

    def test_replaced_it_leaves_both_lists_and_the_two_link(self):
        self.denied_past()
        new = self.b("add", "order", "p1-t2-builders", "store-the-piece", "--covers", "t2-r1").stdout.split()[0]
        r = self.b("withdraw", self.wo, "--replaced-by", new)
        self.assertIn(new, r.stdout)
        rec = self.board.load(self.vault)
        self.assertEqual(rec.orders[self.wo]["status"], "withdrawn")
        self.assertEqual(rec.orders[self.wo]["replaced_by"], new)
        self.assertEqual(rec.orders[new]["replaces"], self.wo)
        self.assertNotIn("stuck@" + self.wo, self.planner_jobs())
        self.assertNotIn(self.wo, self.owners())

    def test_only_an_order_stuck_by_denials_is_withdrawn_so(self):
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name", where="builders")
        new = self.b("add", "order", "p1-t2-builders", "store-the-piece").stdout.split()[0]
        r = self.run_board("withdraw", self.wo, "--replaced-by", new, where="planner")
        self.assertEqual(r.returncode, 2)
        self.assertIn("stuck by the stuck form", r.stderr)

    def test_the_replacement_is_an_order_of_the_same_task(self):
        self.denied_past()
        r = self.run_board("withdraw", self.wo, "--replaced-by", "wo99", where="planner")
        self.assertEqual(r.returncode, 2)


class Budget(Orders):
    def health(self, **costs):
        import floor
        return [f["what"] for f in floor.budget_findings(self.config(), costs, NOW)]

    def test_unset_nothing_is_flagged(self):
        self.assertIsNone(self.config().board["order_budget"])
        self.assertEqual(self.health(**{self.wo: ("tests", 900000)}), [])

    def test_an_order_that_ended_over_it_is_one_line_on_health(self):
        self.write_config(Wd.CONFIG + "\n[board.order_budget]\ntests = 200000\ncode = 400000\n")
        lines = self.health(**{self.wo: ("tests", 250000), self.other: ("code", 300000)})
        self.assertEqual(len(lines), 1)
        self.assertIn(self.wo, lines[0])
        self.assertIn("200000", lines[0])

    def test_a_budget_is_whole_tokens_by_kind(self):
        import factory_config
        self.write_config(Wd.CONFIG + "\n[board.order_budget]\nlunch = 5\n")
        with self.assertRaises(factory_config.ConfigError):
            self.config()

    def ended_over(self):
        import sqlite3
        self.write_config(Wd.CONFIG + "\n[board.order_budget]\ntests = 200000\n")
        db = self.config().monitor["history_db"]
        os.makedirs(os.path.dirname(db), exist_ok=True)
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE orders(ord TEXT PRIMARY KEY, agent TEXT, type TEXT, model TEXT, sessions TEXT NOT NULL,"
                    " start_sizes TEXT NOT NULL, picked REAL, ended REAL, how TEXT, on_record INTEGER NOT NULL,"
                    " calls INTEGER NOT NULL, input INTEGER NOT NULL, output INTEGER NOT NULL,"
                    " cache_read INTEGER NOT NULL, cache_write INTEGER NOT NULL)")
        row = "INSERT INTO orders VALUES(?, 'builders', 'trade', 'm', '[]', '[]', ?, ?, 'done', 1, 3, ?, ?, ?, ?)"
        con.execute(row, (self.wo, NOW - 600, NOW - 60, 1000, 2000, 150000, 50000))        # 203,000: over
        con.execute(row, (self.other, NOW - 600, None, 1000, 2000, 900000, 0))             # not ended: not counted
        con.commit()
        con.close()

    def test_the_watcher_reads_the_orders_that_ended_from_the_monitor(self):
        import floor
        self.ended_over()
        found = floor.budget_pass(self.config(), NOW)
        self.assertEqual([letter for letter, _ in found], [self.wo])
        self.assertEqual([("203000" in f["what"], f["cause"]) for f in floor.findings(self.config())],
                         [(True, {"kind": "budget", "order": self.wo, "until": NOW + floor.BUDGET_SHOWN_SECONDS})])

    def test_a_line_stands_a_day_then_goes_and_its_order_is_not_found_again(self):
        # the review of #45 (planner 14): a budget finding had no cause to clear on, and months of them pushed older
        # findings past the last 200
        import floor
        self.ended_over()
        self.assertEqual(len(floor.budget_pass(self.config(), NOW)), 1)
        floor.clear_findings(self.config(), NOW + 3600)
        self.assertEqual(len(floor.findings(self.config())), 1, "it stands the day")
        floor.clear_findings(self.config(), NOW + 86400 + 1)
        self.assertEqual(floor.findings(self.config()), [], "then goes")
        self.assertEqual(floor.budget_pass(self.config(), NOW + 86400 + 2), [], "and is not found again")
        self.assertEqual(floor.findings(self.config()), [])


class ThePage(unittest.TestCase):
    def test_each_row_of_the_table(self):
        with open(os.path.join(KIT, "method", "planning.md")) as h:
            text = h.read()
        for row in ("| Already true in the code? | no order", "| Can it be tested as written? | next | a `task` gap for the vault",
                    "| Does it touch more than one trade? | a task for each trade, this one its own part | one task |",
                    "| Does a piece need another order's result, or change the same part of the code as one? | linked after that order | a free order"):
            self.assertIn(row, text)
        self.assertIn("split an order you expect to exceed it", text)


if __name__ == "__main__":
    unittest.main()
