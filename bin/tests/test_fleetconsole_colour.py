#!/usr/bin/env python3
"""v16.3 (K2): `factory runs` in colour, without a terminal. render_spans gives each line as spans with roles
[(text, role)], and render the joined text, as before; role_map gives each role its colours at 256 colours, at 8, and
with none (NO_COLOR: exactly today's look); paint turns the lines into what draw writes, the selected row a warm
dark-grey background across the width and a purple bar in its first column, never reverse video.

    python3 -m unittest discover -s bin/tests -p 'test_fleetconsole_colour.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetconsole as T  # noqa: E402  (the module: its own tests are not found here again)

ROOT_ID = "2026-10-29-builders-clock-t2-r-root"
BAD = "2026-10-29-builders-clock-t2-x-broken"


class Spans(T.Machine):
    def lines(self, width=120):
        return self.fc.render_spans(self.st, width, 30)

    def roles(self, line):
        return [(t, r) for t, r in line["spans"] if t.strip()]

    def test_the_title_is_its_own_role(self):
        self.load(T.entry(T.A))
        self.assertEqual(self.roles(self.lines()[0]), [("RUN REQUESTS WAITING - 1", "title")])

    def test_a_batch_row(self):
        self.load(T.entry(T.A, batch="clock-g3-open"), T.entry(T.B, batch="clock-g3-open", user="root"))
        row = next(l for l in self.lines() if "BATCH" in "".join(t for t, _ in l["spans"]))
        got = self.roles(row)
        self.assertIn(("BATCH clock-g3-open", "batch"), got)
        self.assertIn(("2 requests", "count"), [(t.strip(), r) for t, r in got])
        self.assertIn(("ROOT", "root"), [(t.strip(), r) for t, r in got])

    def test_an_invalid_request(self):
        self.load(T.entry(BAD, problem="wo: 7, but the name carries none"))
        row = self.lines()[1]
        got = [(t.strip(), r) for t, r in row["spans"] if t.strip()]
        self.assertTrue(any(BAD in s and r == "text" for s, r in got), "its name in the ordinary colour")
        self.assertIn(("invalid: wo: 7, but the name carries none", "invalid"), got)

    def test_a_root_request_and_sudo(self):
        self.load(T.entry(T.A), T.entry(ROOT_ID, user="root"), T.entry(T.C, sudo=True))
        lines = self.lines()
        self.assertIn(("ROOT", "root"), [(t.strip(), r) for t, r in lines[2]["spans"]])
        self.assertIn(("sudo", "root"), [(t.strip(), r) for t, r in lines[3]["spans"]])

    def test_a_new_request(self):
        self.load(T.entry(T.A))
        self.load(T.entry(T.A), T.entry(T.B))
        self.assertEqual(self.lines()[2]["spans"][0], ("new ", "new"))

    def test_an_auto_denial_among_the_verdicts(self):
        self.load(T.entry(T.A), handled=[{"id": BAD, "verdict": "denied: invalid: x. Fix it.", "auto": True},
                                         {"id": T.C, "verdict": "ran, exit 0", "auto": False}])
        self.st.show_handled = True
        lines = self.lines()
        auto = next(l for l in lines if BAD in "".join(t for t, _ in l["spans"]))
        self.assertEqual({r for t, r in auto["spans"] if t.strip()}, {"auto"})
        self.assertEqual("".join(t for t, _ in auto["spans"]), "    %s  auto  denied: invalid: x. Fix it." % BAD,
                         "marked auto ahead of its verdict, so a narrow screen still shows it")
        ran = next(l for l in lines if T.C in "".join(t for t, _ in l["spans"]))
        self.assertNotIn("auto", "".join(t for t, _ in ran["spans"]))

    def test_the_selected_row_and_the_buttons(self):
        self.load(T.entry(T.A), T.entry(T.B))
        self.keys("down")
        lines = self.lines()
        self.assertEqual([l["line"] for l in lines[1:3]], [None, "selected"])
        self.keys("enter", "right")
        buttons = next(l for l in self.lines() if l["line"] == "buttons")
        self.assertEqual([(t.strip(), r) for t, r in buttons["spans"] if t.strip()],
                         [("Back", "button"), ("[ Run ]", "button_focus"), ("Deny", "button")])

    def test_the_joined_spans_are_today_s_lines(self):
        self.load(T.entry(T.A), T.entry(ROOT_ID, user="root"), T.entry(BAD, problem="x"),
                  T.entry(T.B, batch="clock-g3-open"), handled=[{"id": T.C, "verdict": "ran", "auto": False}])
        self.st.show_handled = True
        for width in (40, 80, 120):
            with self.subTest(width=width):
                self.assertEqual([("".join(t for t, _ in l["spans"]), l["line"]) for l in self.fc.render_spans(self.st, width, 30)],
                                 self.fc.render(self.st, width, 30))
                self.assertTrue(all(len("".join(t for t, _ in l["spans"])) <= width for l in self.fc.render_spans(self.st, width, 30)))


class Palette(unittest.TestCase):
    def setUp(self):
        import fleetconsole
        self.fc = fleetconsole

    def test_256_colours(self):
        m = self.fc.role_map(256)
        self.assertEqual(m["title"], (141, -1, ("bold",)))
        self.assertEqual(m["batch"], (141, -1, ()))
        self.assertEqual(m["count"], (246, -1, ()))
        self.assertEqual(m["text"], (-1, -1, ()))
        self.assertEqual(m["new"], (141, -1, ()))
        self.assertEqual(m["invalid"], (167, -1, ()))
        self.assertEqual(m["auto"], (246, -1, ()))
        self.assertEqual(m["root"], (167, -1, ("bold",)))
        self.assertEqual(m["button_focus"], (255, 97, ()))
        self.assertEqual(m["button"], (246, -1, ()))
        self.assertEqual(m["warn"], (167, -1, ()))
        self.assertEqual(m["footer"], (244, -1, ()))
        self.assertEqual(m["selected"], (-1, 237, ()), "a warm dark-grey background, never reverse")
        self.assertEqual(m["bar"], (141, 237, ()))
        self.assertNotIn("reverse", [a for spec in m.values() for a in spec[2]])

    def test_8_colours(self):
        import curses
        m = self.fc.role_map(8)
        self.assertEqual(m["title"], (curses.COLOR_MAGENTA, -1, ("bold",)))
        self.assertEqual(m["invalid"], (curses.COLOR_RED, -1, ()))
        self.assertEqual(m["root"], (curses.COLOR_RED, -1, ("bold",)))
        self.assertEqual(m["selected"], (-1, -1, ("bold",)), "the bar with bold, no grey to paint")
        self.assertEqual(m["bar"], (curses.COLOR_MAGENTA, -1, ("bold",)))

    def test_no_colour_and_no_color_are_today_s(self):
        today = {"title": (-1, -1, ("bold",)), "selected": (-1, -1, ("reverse",)), "buttons": (-1, -1, ("bold",)),
                 "warn": (-1, -1, ("bold",)), "footer": (-1, -1, ("dim",))}
        for m in (self.fc.role_map(0), self.fc.role_map(256, no_color=True), self.fc.role_map(8, no_color=True)):
            self.assertEqual(m, today)

    def test_no_color_is_read_from_the_environment(self):
        self.assertTrue(self.fc.no_color({"NO_COLOR": "1"}))
        self.assertTrue(self.fc.no_color({"NO_COLOR": ""}) is False, "an empty NO_COLOR is not set (no-color.org)")
        self.assertFalse(self.fc.no_color({}))


class Paint(T.Machine):
    def test_the_selected_row_has_the_bar_and_the_grey_across_the_width(self):
        self.load(T.entry(T.A), T.entry(T.B))
        self.keys("down")
        lines = self.fc.render_spans(self.st, 80, 30)
        ops = [o for o in self.fc.paint(lines, 80, 30, self.fc.role_map(256)) if o[0] == 2]
        self.assertEqual(ops[0], (2, 0, " " * 80, (-1, 237, ())), "the grey across the width first")
        self.assertEqual(ops[1], (2, 0, "▌", (141, 237, ())), "the purple bar in the first column")
        self.assertTrue(all(o[3][1] == 237 for o in ops[2:]), "every span on the grey")

    def test_with_no_colour_the_row_is_today_s_reverse_line(self):
        self.load(T.entry(T.A), T.entry(T.B))
        self.keys("down")
        lines = self.fc.render_spans(self.st, 80, 30)
        ops = [o for o in self.fc.paint(lines, 80, 30, self.fc.role_map(0)) if o[0] == 2]
        self.assertEqual(ops, [(2, 0, self.fc.render(self.st, 80, 30)[2][0], (-1, -1, ("reverse",)))])


if __name__ == "__main__":
    unittest.main()
