#!/usr/bin/env python3
"""Tests for capcheck and its pre-commit hook. Standard library only; every case builds a throwaway vault and
factory.toml, and runs the real script as a process."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

CAPCHECK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "capcheck.py")
PRE_COMMIT = os.path.join(os.path.dirname(CAPCHECK), "pre-commit")


def text(n):
    return " ".join(["word"] * n) + "\n"


class CapCase(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="capcheck_")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.root = os.path.join(self.sb, "root")
        self.vault = os.path.join(self.root, "vault")
        self.toml = os.path.join(self.sb, "factory.toml")
        self.write_toml()
        self.page("CLAUDE.md", 10)
        self.page("_roots/builders.md", 10)
        self.page("01 Method/rules.md", 10)

    def write_toml(self, caps=""):
        with open(self.toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n'
                    '[layout]\nvault = "vault"\ncorrespondence = "mail"\n\n'
                    '[vault]\nrules_page = "01 Method/rules.md"\nindex_page = "00 Meta/Index.md"\n\n'
                    '[caps]\nsession_start = 100\ncombined = 150\nlive_page = 200\nspec_page = 500\nletter = 40\n'
                    'spec_tier = "02 Specs"\nexempt_top = ["99 Archive"]\ncombined_extra = ["_roots/STYLE.md"]\n%s\n'
                    '[agents.builders]\ntype = "trade"\n' % (self.root, caps))

    def page(self, rel, n, base=None):
        path = os.path.join(base or self.vault, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text(n) if isinstance(n, int) else n)
        return path

    def run_check(self, *args, toml=None):
        r = subprocess.run([sys.executable, CAPCHECK, "--config", toml or self.toml] + list(args),
                           capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout


class TestCaps(CapCase):
    def test_all_under_cap_passes(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("0 file(s) over cap", out)

    def test_session_start_file_over_cap(self):
        self.page("_roots/builders.md", 101)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("session-start   101 > 100  _roots/builders.md", out)

    def test_combined_counts_the_extra_pages(self):
        self.page("_roots/STYLE.md", 60)
        self.page("_roots/builders.md", 95)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("combined       155 > 150  _roots/builders.md + _roots/STYLE.md", out)
        self.assertNotIn("_roots/STYLE.md + ", out)

    def test_spec_tier_has_its_own_cap(self):
        self.page("02 Specs/a.md", 400)
        self.page("01 Method/b.md", 201)
        code, out = self.run_check()
        self.assertNotIn("02 Specs/a.md", out)
        self.assertIn("live page      201 > 200  01 Method/b.md", out)
        self.page("02 Specs/a.md", 501)
        self.assertIn("spec           501 > 500  02 Specs/a.md", self.run_check()[1])

    def test_exempt_folders(self):
        self.page("99 Archive/old.md", 5000)
        self.page("01 Method/handled/old.md", 5000)
        self.page("01 Method/.git/x.md", 5000)
        self.assertEqual(self.run_check()[0], 0)

    def test_the_rows_of_the_list_of_old_tags_are_not_counted(self):
        rows = "| Old tag | Requirement |\n| --- | --- |\n" + "".join("| p1-t%d-r1 | clock-commits-r%d |\n" % (n, n) for n in range(400))
        self.page("Board/Old tags.md", rows)
        self.assertEqual(self.run_check()[0], 0)
        self.page("Board/Old tags.md", text(201) + "\n" + rows)
        self.assertIn("live page      201 > 200  Board/Old tags.md", self.run_check()[1])

    def test_nor_are_those_of_what_was_sorted(self):
        self.page("Board/Sorted.md", "| Item | What it was | Why it was closed |\n| --- | --- | --- |\n" + "| `clock-t1` | A task of it | overtaken |\n" * 400)
        self.assertEqual(self.run_check()[0], 0)

    def test_index_holds_links_only(self):
        self.page("00 Meta/Index.md", "---\ntitle: x\n---\n# Index\n- [[a]]\n\none\ntwo\nthree\nfour\nfive\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(out.count("index prose  line"), 3)
        self.assertIn("2 more non-link lines", out)

    def test_scope_lists_pages_outside_the_vault_layout(self):
        # v10: the scope is the kit's vault layout (factory_config.VAULT_FOLDERS and VAULT_PAGES), not vault.tiers.
        self.page("07 Other/big.md", 300)
        self.page("Specs/big.md", 300)
        code, out = self.run_check("--scope")
        listed = out.split("capped pages outside the vault's layout (1):\n", 1)[1].splitlines()
        self.assertEqual(listed, ["  07 Other/big.md"])


class TestUnreadable(CapCase):
    """The review of #3: words() used a plain open(), so a FIFO in the vault hung capcheck (and the vault's pre-commit
    hook) for good, and a note linked out of the vault was followed. A page is read as the vault's notes are."""

    def test_a_fifo_is_named_not_waited_on(self):
        os.mkfifo(os.path.join(self.vault, "Hang.md"))
        start = time.time()
        code, out = self.run_check()
        self.assertLess(time.time() - start, 20, "capcheck returned")
        self.assertEqual(code, 1, out)
        self.assertIn("unreadable", out)
        self.assertIn("Hang.md", out)

    def test_a_note_linked_out_of_the_vault_is_not_followed(self):
        outside = os.path.join(self.sb, "outside.md")
        with open(outside, "w") as h:
            h.write(text(5000))
        os.symlink(outside, os.path.join(self.vault, "Linked.md"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("unreadable", out)
        self.assertIn("Linked.md", out)
        self.assertNotIn("5000", out, "the linked file's words were not counted")


class TestLetters(CapCase):
    def setUp(self):
        super().setUp()
        self.mail = os.path.join(self.root, "mail")
        self.old = self.page("builders/2026-01-01-x-old.md", 60, base=self.mail)
        past = time.mktime((2026, 1, 1, 0, 0, 0, 0, 0, -1))
        os.utime(self.old, (past, past))
        self.page("builders/2026-10-01-x-new.md", 41, base=self.mail)

    def test_letters_only_with_the_flag(self):
        self.assertEqual(self.run_check()[0], 0)
        code, out = self.run_check("--letters")
        self.assertEqual(code, 1)
        self.assertIn("2026-10-01-x-new.md", out)

    def test_no_cutoff_checks_every_letter(self):
        out = self.run_check("--letters")[1]
        self.assertIn("2026-01-01-x-old.md", out)

    def test_cutoff_skips_older_letters(self):
        self.write_toml('letter_cutoff = "2026-06-01T00:00"')
        out = self.run_check("--letters")[1]
        self.assertNotIn("2026-01-01-x-old.md", out)
        self.assertIn("2026-10-01-x-new.md", out)


class TestSettings(CapCase):
    def test_missing_settings_exit_2(self):
        code, out = self.run_check(toml=os.path.join(self.sb, "absent.toml"))
        self.assertEqual(code, 2)
        self.assertIn("cannot read the factory's settings", out)

    def test_broken_settings_exit_2(self):
        with open(self.toml, "w") as h:
            h.write("[caps\n")
        self.assertEqual(self.run_check()[0], 2)


class TestPreCommit(CapCase):
    def git(self, *args, env=None):
        return subprocess.run(["git", "-C", self.vault] + list(args), capture_output=True, text=True, env=env, timeout=60)

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.git("config", "core.hooksPath", os.path.dirname(PRE_COMMIT))
        self.env = dict(os.environ, FACTORY_TOML=self.toml)

    def commit(self):
        self.git("add", "-A")
        return self.git("commit", "-q", "-m", "x", env=self.env)

    def test_commit_under_cap_goes_through(self):
        r = self.commit()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_commit_over_cap_is_refused(self):
        self.page("01 Method/big.md", 201)
        r = self.commit()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("commit REFUSED - the caps above are broken", r.stderr)

    def test_commit_with_unreadable_settings_is_refused(self):
        self.env["FACTORY_TOML"] = os.path.join(self.sb, "absent.toml")
        r = self.commit()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("settings could not be read", r.stderr)

    def old_python3(self):
        """v20.6 review 1 (2): `python3` on PATH is an agent's 3.10 (here: one whose tomllib will not import)."""
        shadow = os.path.join(self.sb, "shadow")
        bindir = os.path.join(self.sb, "oldbin")
        os.makedirs(shadow)
        os.makedirs(bindir)
        with open(os.path.join(shadow, "tomllib.py"), "w") as h:
            h.write("raise ImportError('No module named tomllib')\n")
        shim = os.path.join(bindir, "python3")
        with open(shim, "w") as h:
            h.write('#!/bin/sh\nPYTHONPATH="%s" exec "%s" "$@"\n' % (shadow, sys.executable))
        os.chmod(shim, 0o755)
        self.env["PATH"] = bindir + os.pathsep + self.env.get("PATH", "")
        self.env.pop("FACTORY_PYTHON", None)

    def test_an_old_python3_on_path_does_not_refuse_a_good_commit(self):
        self.old_python3()
        r = self.commit()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_old_python3_on_path_still_refuses_a_broken_cap(self):
        self.old_python3()
        self.page("01 Method/big.md", 201)
        r = self.commit()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("commit REFUSED - the caps above are broken", r.stderr)


if __name__ == "__main__":
    unittest.main()
