#!/usr/bin/env python3
"""v17.7 (K1): a table that code reads is marked on its spec page, and the vault check knows the mark.

  mark       one line directly under the table, `generates:: names.json ^names-table`: the file the table becomes and
             a block ID; found by the mark, never by a heading or a position (bin/spectables.py)
  canonical  cell text as written, trimmed; rows in page order; each row an object keyed by the header, in the
             header's order; JSON with no spaces and no ASCII escaping, UTF-8; sha256 over that alone
  never      a duplicate or empty header, or a row with the wrong number of cells, is refused with its line; an empty
  defaults   cell stays ""; a header and no rows is []
  check      `factory check vault` fails a mark with no table directly above it, a name used by two marks, a name that
             is not a plain file name ending .json, an unusable table; a task's `tables:` link that reaches no mark
  the page   method/generated-files.md holds the rule, under 700 words, listed in method/README.md

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_tables.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as F  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = "Specs/The Tick Clock.md"
TABLE = ("\n## The registered names\nstate:: planned · tasks:: [[p1-t3-builders]] ^clock-names\n\n"
         "| Name | Kind | Note |\n| --- | :---: | --- |\n| store | job |  |\n| ledger \\| books | job | daily |\n"
         "generates:: names.json ^names-table\n")


def lines(text):
    return text.split("\n")


class Canonical(unittest.TestCase):
    def test_the_table_found_by_its_mark(self):
        import spectables
        page = lines("# P\n\n| A | B |\n| --- | --- |\n| 1 | two words |\n|  | 3 |\ngenerates:: x.json ^x-table\n")
        marks = spectables.marks(page)
        self.assertEqual([(m["name"], m["block"], m["line"]) for m in marks], [("x.json", "x-table", 7)])
        header, rows = spectables.table_above(page, marks[0])
        self.assertEqual(header, ["A", "B"])
        self.assertEqual(rows, [["1", "two words"], ["", "3"]])
        self.assertEqual(spectables.canonical(header, rows), [{"A": "1", "B": "two words"}, {"A": "", "B": "3"}])

    def test_an_escaped_bar_is_a_bar_and_cells_are_trimmed(self):
        import spectables
        page = lines("| Name | Kind |\n|---|---|\n|   ledger \\| books   | job |\ngenerates:: n.json ^n")
        header, rows = spectables.table_above(page, spectables.marks(page)[0])
        self.assertEqual(rows, [["ledger | books", "job"]])

    def test_the_serialisation_and_digest_are_fixed(self):
        import spectables
        table = [{"Name": "café", "Kind": "job"}]
        self.assertEqual(spectables.serialise(table), '[{"Name":"café","Kind":"job"}]'.encode("utf-8"))
        import hashlib
        self.assertEqual(spectables.digest(table), hashlib.sha256('[{"Name":"café","Kind":"job"}]'.encode("utf-8")).hexdigest())
        self.assertEqual(spectables.digest([]), hashlib.sha256(b"[]").hexdigest())

    def test_the_header_s_order_is_kept(self):
        import spectables
        self.assertEqual(spectables.serialise(spectables.canonical(["Z", "A"], [["1", "2"]])), b'[{"Z":"1","A":"2"}]')

    def test_a_header_and_no_rows_is_an_empty_list(self):
        import spectables
        page = lines("| A |\n| --- |\ngenerates:: e.json ^e")
        self.assertEqual(spectables.table_above(page, spectables.marks(page)[0]), (["A"], []))

    def test_never_defaults(self):
        import spectables
        for text, line, why in (("| A | A |\n| --- | --- |\ngenerates:: d.json ^d", 1, "duplicate"),
                                ("| A |  |\n| --- | --- |\ngenerates:: d.json ^d", 1, "empty"),
                                ("| A | B |\n| --- | --- |\n| 1 |\ngenerates:: d.json ^d", 3, "1 cell"),
                                ("| A | B |\n| --- | --- |\n| 1 | 2 | 3 |\ngenerates:: d.json ^d", 3, "3 cells")):
            page = lines(text)
            with self.subTest(text=text), self.assertRaises(spectables.Unusable) as raised:
                spectables.table_above(page, spectables.marks(page)[0])
            self.assertEqual(raised.exception.line, line)
            self.assertIn(why, str(raised.exception))

    def test_no_table_directly_above(self):
        import spectables
        for text in ("Some prose.\ngenerates:: d.json ^d", "| A |\n| --- |\n\ngenerates:: d.json ^d",
                     "| A |\ngenerates:: d.json ^d", "generates:: d.json ^d"):
            page = lines(text)
            with self.subTest(text=text), self.assertRaises(spectables.NoTable):
                spectables.table_above(page, spectables.marks(page)[0])


class TheCheck(F.Vault):
    def mark(self, table=TABLE):
        self.edit(SPEC, "\n## The ledger posts each tick", table + "\n## The ledger posts each tick")

    def test_a_marked_table_passes(self):
        self.mark()
        self.assertEqual(self.failures(), [])

    def test_a_mark_with_no_table_directly_above(self):
        self.mark(TABLE.replace("| ledger \\| books | job | daily |\n", "| ledger \\| books | job | daily |\n\n"))
        self.assertFails("spec.generates", SPEC, found="no table directly above")

    def test_a_name_that_is_not_a_plain_json_file(self):
        for bad in ("names.csv", "sub/names.json", "../names.json", ".json"):
            with self.subTest(name=bad):
                self.setUp()
                self.mark(TABLE.replace("generates:: names.json", "generates:: %s" % bad))
                self.assertFails("spec.generates", SPEC, found="plain file name ending .json")

    def test_a_name_used_by_two_marks(self):
        self.mark(TABLE + TABLE.replace("clock-names", "clock-names-2").replace("^names-table", "^names-table-2")
                  .replace("## The registered names", "## The registered names again"))
        self.assertFails("spec.generates", SPEC, found="names.json is also")

    def test_an_unusable_table(self):
        self.mark(TABLE.replace("| store | job |  |", "| store | job |"))
        self.assertFails("spec.generates", SPEC, found="2 cells")

    def test_a_malformed_mark(self):
        self.mark(TABLE.replace("generates:: names.json ^names-table", "generates:: names.json"))
        self.assertFails("spec.generates", SPEC, found="generates::")

    def test_a_task_names_the_mark(self):
        self.mark()
        t3 = "Board/Tasks/p1-t3-builders.md"
        self.edit(t3, "rank:", 'tables: ["[[The Tick Clock#^names-table]]"]\nrank:')
        self.assertEqual(self.failures(), [])
        self.edit(t3, "#^names-table]]", "#^clock-names]]")
        self.assertFails("board.tables", t3, found="no generates:: mark")
        self.edit(t3, "[[The Tick Clock#^clock-names]]", "[[The Tock Clock#^names-table]]")
        self.assertFails("board.tables", t3, found="no generates:: mark")

    def test_the_task_s_field_is_parsed(self):
        import vaultnotes
        text = open(self.P("Board/Tasks/p1-t3-builders.md")).read().replace("rank:", 'tables: ["[[The Tick Clock#^names-table]]"]\nrank:')
        self.assertEqual(vaultnotes.parse_task(text, "p1-t3-builders")["tables"], [{"page": "The Tick Clock", "block": "names-table"}])


class ThePage(unittest.TestCase):
    def test_the_page_and_its_place(self):
        page = open(os.path.join(KIT, "method", "generated-files.md")).read()
        self.assertLess(len(page.split()), 700)
        flat = " ".join(page.replace("**", "").split())
        for needle in ("generates::", "factory table make", "factory table install", "factory table check", "tables:",
                       "source_digest", "the canonical form", "a letter to the vault"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)
        self.assertIn("generated-files.md", open(os.path.join(KIT, "method", "README.md")).read())
        self.assertIn("method/generated-files.md", open(os.path.join(KIT, "method", "spec-system.md")).read())


if __name__ == "__main__":
    unittest.main()
