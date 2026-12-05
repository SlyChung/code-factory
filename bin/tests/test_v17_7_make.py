#!/usr/bin/env python3
"""v17.7 (K2): `factory table make <page>#^<id> --into <package folder>`, the orchestrator's one way to make the file.

  reads      the page from the vault's repository at its head commit; refuses a page with uncommitted changes, a page
             outside Specs/, the agents' pages' folder and a never-served name
  writes     one JSON file, named by the mark, into a package folder whose cover letter does not exist yet; never over
             a file; never anywhere else
  holds      table, source_page, source_version (the commit, in full), source_digest, generated_at; the same table
             gives the same table and source_digest on every run
  exits      0 made, 1 the table is not usable (with its line), 2 refused
  who        the vault's Bash is refused it (its allow-list has one program); the orchestrator's charter carries the rule

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_make.py'
"""
import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as F  # noqa: E402
from test_v17_7_tables import SPEC, TABLE  # noqa: E402

KIT = F.KIT
REF = "The Tick Clock#^names-table"
PKG = "mail/builders/2026-11-20-orchestrator-clock-t3-names"


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd] + list(args), check=True, capture_output=True, text=True).stdout.strip()


class Fixture(F.Vault):
    def setUp(self):
        super().setUp()
        self.edit(SPEC, "\n## The ledger posts each tick", TABLE + "\n## The ledger posts each tick")
        git(self.vault, "init", "-q")
        git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
        git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "names")
        self.head = git(self.vault, "rev-parse", "HEAD")
        os.makedirs(os.path.join(self.root, "mail", "builders"), exist_ok=True)
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)

    def make(self, *argv):
        import factorytable
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = factorytable.main(["make"] + list(argv))
        return code, out.getvalue() + err.getvalue()

    def made(self, pkg=PKG):
        with open(os.path.join(self.root, pkg, "names.json"), encoding="utf-8") as h:
            return json.load(h)


class Make(Fixture):
    def test_the_file_s_shape(self):
        code, out = self.make(REF, "--into", os.path.join(self.root, PKG))
        self.assertEqual(code, 0, out)
        doc = self.made()
        self.assertEqual(list(doc), ["table", "source_page", "source_version", "source_digest", "generated_at"])
        self.assertEqual(doc["table"], [{"Name": "store", "Kind": "job", "Note": ""},
                                        {"Name": "ledger | books", "Kind": "job", "Note": "daily"}])
        self.assertEqual((doc["source_page"], doc["source_version"]), ("The Tick Clock", self.head))
        import spectables
        self.assertEqual(doc["source_digest"], spectables.digest(doc["table"]))
        self.assertRegex(doc["generated_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_the_same_table_gives_the_same_file_but_the_time(self):
        self.assertEqual(self.make(REF, "--into", os.path.join(self.root, PKG))[0], 0)
        other = PKG + "-again"
        self.assertEqual(self.make(REF, "--into", os.path.join(self.root, other))[0], 0)
        a, b = self.made(), self.made(other)
        a.pop("generated_at"), b.pop("generated_at")
        self.assertEqual(a, b)

    def test_uncommitted_changes_are_refused(self):
        self.edit(SPEC, "| store | job |  |", "| store | job | hourly |")
        code, out = self.make(REF, "--into", os.path.join(self.root, PKG))
        self.assertEqual(code, 2)
        self.assertIn("uncommitted", out)

    def test_only_spec_pages(self):
        for ref, why in (("Home#^x", "no spec page"), ("No Such Page#^names-table", "no spec page"),
                         ("The Tick Clock#^clock-names", "no generates:: mark"), ("The Tick Clock", "#^")):
            with self.subTest(ref=ref):
                code, out = self.make(ref, "--into", os.path.join(self.root, PKG))
                self.assertEqual(code, 2, out)
                self.assertIn(why, out)

    def test_the_roots_folder_and_never_served_names_are_refused(self):
        import factorytable
        for rel in ("_roots/vault.md", "Specs/_roots/x.md", "Specs/.env.md", "Specs/.git/x.md"):
            with self.subTest(rel=rel):
                self.assertTrue(factorytable.refused_page(rel, "_roots"), rel)
        self.assertFalse(factorytable.refused_page("Specs/The Tick Clock.md", "_roots"))

    def test_an_unusable_table_is_exit_1_with_its_line(self):
        self.edit(SPEC, "| store | job |  |", "| store | job |")
        git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "broken")
        code, out = self.make(REF, "--into", os.path.join(self.root, PKG))
        self.assertEqual(code, 1, out)
        self.assertIn("2 cells", out)
        self.assertRegex(out, r"line \d+")

    def test_only_into_an_unsent_package(self):
        cover = os.path.join(self.root, PKG + ".md")
        for dest, why in ((os.path.join(self.root, "mail", "builders"), "package folder"),
                          (os.path.join(self.root, "mail", "builders", "not-a-letter-name"), "package folder"),
                          (os.path.join(self.root, "elsewhere", "2026-11-20-orchestrator-names"), "package folder"),
                          (os.path.join(self.vault, "2026-11-20-orchestrator-names"), "package folder")):
            with self.subTest(dest=dest):
                code, out = self.make(REF, "--into", dest)
                self.assertEqual(code, 2, out)
                self.assertIn(why, out)
        with open(cover, "w") as h:
            h.write("the cover letter\n")
        code, out = self.make(REF, "--into", os.path.join(self.root, PKG))
        self.assertEqual(code, 2)
        self.assertIn("cover letter", out)

    def test_never_over_a_file(self):
        self.assertEqual(self.make(REF, "--into", os.path.join(self.root, PKG))[0], 0)
        code, out = self.make(REF, "--into", os.path.join(self.root, PKG))
        self.assertEqual(code, 2)
        self.assertIn("already", out)

    def test_through_the_factory_command(self):
        r = subprocess.run([sys.executable, os.path.join(KIT, "bin", "factory"), "table", "make", REF, "--into",
                            os.path.join(self.root, PKG)], capture_output=True, text=True,
                           env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("names.json", r.stdout)




class TheCharter(unittest.TestCase):
    def test_the_planner_s_line(self):
        # v19.3 (K1): the planner writes the orders, so it makes a marked table's files (the orchestrator did)
        text = open(os.path.join(KIT, "agents", "planner", "charter.md")).read()
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("factory table make", flat)
        self.assertIn("method/generated-files.md", flat)
        self.assertIn("never write or edit one by hand", flat)
        self.assertLess(len(text.split()), 1500)
        page = " ".join(open(os.path.join(KIT, "method", "generated-files.md")).read().replace("**", "").split())
        self.assertIn("The planner makes the file while it writes the order", page)
        self.assertNotIn("orchestrator", page)


if __name__ == "__main__":
    unittest.main()
