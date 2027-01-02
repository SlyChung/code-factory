#!/usr/bin/env python3
"""v2.0.0 (part 4, K2): a work order says what must be true, never how (bin/shortorders.py).

    python3 -m unittest discover -s bin/tests -p test_v2_0_0_short_orders.py
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (HERE, os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")) if p not in sys.path]

import test_v19_1_commands as Wd  # noqa: E402


class WhatItMaySay(unittest.TestCase):
    def no(self, needle, text, traps=None, **kw):
        import shortorders
        with self.assertRaises(shortorders.NotShort) as e:
            shortorders.check(text, traps, **kw)
        self.assertIn(needle, str(e.exception), text)

    def yes(self, text, traps=None, **kw):
        import shortorders
        shortorders.check(text, traps, **kw)

    def test_a_line(self):
        for text in ("The fault is at line 40.", "Look at lines 12 to 30", "See clock.py:88", "It is at L120", "as in the page#L9 says"):
            self.no("names a line", text)
            self.no("a trap names a line", "", text)
        self.no("names a line (line 40)", "See line 30 and line 40", quoted=["the text on line 30 is kept"])
        self.yes("The tax on Line 13 is rounded", quoted=["The bill's line 13 shows the tax"])
        self.no("names a line (line 40)", "See line 40", quoted=["the text on line 400 is kept"])

    def test_a_function(self):
        for text in ("Change parse_row() to skip blanks", "tick() drops the zero", "Store.load(path) reads twice", "the function parse_row is wrong",
                     "The `tick` method loses a second", "class ClockStore keeps it"):
            self.no("names a function", text)
            self.no("a trap names a function", "", text)

    def test_a_file(self):
        for text in ("The work lands in src/clock.py", "Beside `store.json`", "tests/test_clock.py proves it", "It lands in src/clock.test.js", "types.d.ts says it",
                     "as settings.template.json has it"):
            self.no("names a file", text)
            self.yes("The clock keeps its hour.", text)

    def test_plain_words_pass(self):
        for text in ("The clock keeps its hour over a restart, and says so.", "The order(s) of a day are counted once; class sizes too.",
                     "A tick is 1.5 s; 40 lines a page at most.", "It is served by Node.js as before.", "e.g. a clock with no hands", "", None,
                     "Method: none. The function of the bell is to ring.", "`board.order_words` is 60 there.",
                     "A sign-in by the OpenID method works", "Every class e.g. small is counted", "The page is served over HTTP(S) only",
                     "The JavaScript function is gone", "Address line 2 is optional", "The bill's line 3 shows the tax", "The amount is stored as NUMERIC(12,2)",
                     "It answers in p(95) under 2 s", "It lands on www.shop.rs", "The docs are at docs.example.md", "customer(s) and child(ren) are counted", "The chart is drawn by Chart.js as before",
                     "The payment method PayPal is offered beside cards", "The HTTP method `DELETE` is refused with a 405", "The `DELETE` method too",
                     "The page answers at shop.example.com:8443 only", "The total is printed on line 3 of the receipt", "Line 2 of the address is optional",
                     "The Weight(kg) column is kept", "The bill's line 12 shows the tax", "Bus line 42 shows its next stop", "The help line 24/7 number is shown",
                     "The receipt's lines 1 to 12 fit one page", "It works on iOS(17) and Node.js(20)", "The order_total(12,2) column is kept", "The Discount(%) of an order is shown, Time(UTC) too"):
            self.yes(text)

    def test_what_a_requirement_quotes_passes(self):
        said = "`parse_row()` in src/clock.py returns every column, line 33 too."
        self.no("names a", "parse_row() in src/clock.py is asked for by name")
        self.yes("It is asked for by name: parse_row() in src/clock.py, line 33 too.", quoted=[said])
        self.no("names a function (load_row)", "parse_row() and load_row() alike", quoted=[said])
        self.yes("clock.py is asked for by name", quoted=[said])
        self.no("names a file (lock.py)", "lock.py is not", quoted=[said])
        self.yes("feed.json is read once a day", quoted=["It reads https://example.com/shop/feed.json daily"])
        self.yes("today_total() is right", quoted=["`today_total()` is the day's sum", "day"])

    def test_the_words_are_counted_together(self):
        self.yes("a " * 60, "b " * 60)
        self.no("121 words", "a " * 60, "b " * 61)
        self.no("over board.order_words (5)", "one two three four five six", most=5)

    def test_a_chore_of_the_owner_s_says_what_he_runs(self):
        self.yes("He runs deploy.sh in the shop's folder.", his=True)
        self.yes("He runs: psql shop -c \"select count(*) from sales\"", his=True)
        self.no("names a line", "He runs line 40 of it", his=True)
        self.no("a trap names a function", "He runs deploy.sh.", "rebuild_all() empties it", his=True)

    def test_a_name_the_space_s_code_defines(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*a):
                subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(a), check=True, capture_output=True)
            git("init", "-q")
            with open(os.path.join(d, "clock.py"), "w") as h:
                h.write("def keep_hour(x):\n    return x\n\n\ndef tick():\n    pass\n\n\nday_rate = 3\n")
            git("add", "clock.py")
            git("commit", "-qm", "one")
            self.no("names a function (keep_hour)", "The value of keep_hour is off by one", folder=d)
            self.no("names a function (tick)", "The `tick` method is off", folder=d)
            self.yes("The day_rate column is off by one, and a tick is lost", folder=d)
            for path, code, name in (("a.js", "const parse_row = (x) => x\n", "parse_row"), ("c.go", "func (s *T) keepHour() int {\n", "keepHour"), ("d.kt", "fun keepDay(x: Int) = x\n", "keepDay"),
                                     ("f.js", "exports.one = async word_of => 1\nlet keepWeek = function () {}\n", "keepWeek"),
                                     ("g.py", "SQL = \"insert into daily_sales(day) values (1)\"\nshop_rate = 3\n", None),
                                     ("h.md", "call old_name(x) for it\n", None)):
                with open(os.path.join(d, path), "w") as h:
                    h.write(code)
                git("add", path)
                git("commit", "-qm", path)
                if name:
                    self.no("names a function (%s)" % name, "Change `%s` to skip blanks" % name, folder=d)
            with open(os.path.join(d, "i.js"), "w") as h:
                h.write("function strike(n) {\n    res.status(200).json({\n    })\n    if open(n) {\n    }\n}\npay = PostgreSQL(1)\nfunction json(x) {\n}\nclass PayPal {\n}\ndef status(self):\n"
                        "q = 'insert into shop.month_sales(day) values (1)'\n")
            git("add", "i.js")
            git("commit", "-qm", "i")
            for text in ("The `status` column is kept", "An order's `open` state survives a restart", "It is at www.example.com, status.open too",
                         "It is kept in PostgreSQL as before", "The month_sales table is kept", "A refund goes back by PayPal within a day"):
                self.yes(text, folder=d)
            self.yes("The hour is kept.", "store.json is read by the shelf too", folder=d)
            self.no("names a function (Clock.strike)", "Clock.strike drops a second", folder=d)
            self.yes("The `daily_sales` table, its shop_rate and the old_name are kept", folder=d)
            self.yes("The keep_hour column is off by one", folder=os.path.join(d, "nowhere"))


class Filed(Wd.Board):
    def test_it_is_refused_with_the_reason_and_filed_with_its_traps(self):
        add = ("add", "order", "p1-t2-builders", "keep-the-hour", "--covers", "t2-r1")
        r = self.run_board(*add, "--text", "Change parse_row() so it keeps the hour", where="planner")
        self.assertEqual((r.returncode, "names a function (parse_row)" in r.stdout + r.stderr), (2, True), r.stdout + r.stderr)
        before = set(self.board.load(self.vault).orders)
        r = self.run_board(*add, "--text", "The hour is kept over a restart.", "--traps", "store.json is read by the shelf too", where="planner")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rec = self.board.load(self.vault)
        for oid in set(rec.orders) - before:
            self.assertEqual((rec.orders[oid]["text"], rec.orders[oid]["traps"]), ("The hour is kept over a restart.", "store.json is read by the shelf too"))
            self.assertIn("traps: store.json", self.run_board("show", oid, where="builders").stdout)
            import inspections
            self.assertIn("known traps: store.json is read by the shelf too", inspections.work_brief(self.config(), rec, rec.orders[oid]))

    def test_the_lines_under_a_requirement_are_its_words_too(self):
        import specreqs
        from unittest import mock
        from types import SimpleNamespace as N
        spec = {"clock-r1": N(text="Every column is kept.", lines=["  - `parse_row()` in src/clock.py returns every column"])}
        rec = N(tasks={"t": {"front": {}, "requirements": [{"id": "clock-r1"}]}})
        with mock.patch.object(specreqs, "read", return_value=spec), mock.patch.object(self.board, "requirements", return_value=[{"id": "clock-r1", "spec": True}]):
            self.board.short(self.config(), rec, "t", ["clock-r1"], {"text": "`parse_row()` in src/clock.py returns every column"})
            with self.assertRaises(self.board.Refused):
                self.board.short(self.config(), rec, "t", ["clock-r1"], {"text": "`load_row()` returns every column"})

    def test_the_setting(self):
        self.assertEqual(self.config().board["order_words"], 120)


if __name__ == "__main__":
    unittest.main()
