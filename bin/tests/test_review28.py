#!/usr/bin/env python3
"""The review of #28 (v17.7): four items.

  1  `factory table check` gives a fourth answer, installed: the record's current row for the file, matched by its
     repository and the path inside it (the inspector reads a throwaway copy), holds its source_digest; a hand copy,
     or a row with another digest, is exit 1
  2  `install` records before it writes, and adopts a destination whose bytes equal the source's, so a failed record
     never leaves a file it then refuses to replace
  3  no charter's bold is broken: no `****`, and each paragraph's `**` pair
  4  a package exists only through `make` (the fence refuses the folder and a file inside it by hand): the CHANGELOG
     says so, and OPEN.md parks packages that carry anything else

    python3 -m unittest discover -s bin/tests -p 'test_review28.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TYPES = ("vault", "planner", "inspector", "trade", "millwright")     # v19.3 (K1): the planner's charter, the orchestrator's gone


def read(*rel):
    with open(os.path.join(KIT, *rel)) as h:
        return h.read()


class Bold(unittest.TestCase):
    def test_no_charter_s_bold_is_broken(self):
        for kind in TYPES:
            text = read("agents", kind, "charter.md")
            with self.subTest(charter=kind):
                self.assertNotIn("****", text)
                for n, para in enumerate(text.split("\n\n")):
                    if para.lstrip().startswith("```"):
                        continue
                    self.assertEqual(para.count("**") % 2, 0, "paragraph %d: %r" % (n, para[:80]))


class Installed(__import__("test_v17_7_check").CheckFixture):
    """Item 1: `check`'s fourth answer, installed, from the record, matched by the repository and the path inside it."""

    def hand_copy(self, src=None):
        import shutil
        shutil.copyfile(src or self.src, self.dest)

    def test_a_hand_copy_exits_1_on_installed(self):
        self.hand_copy()
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("untouched: yes", out)
        self.assertIn("from the spec: yes", out)
        self.assertIn("installed: no", out)
        self.assertIn("factory table install", out)

    def test_an_installed_file_passes(self):
        self.assertEqual(self.install()[0], 0)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("installed: yes", out)

    def test_read_from_a_clone_of_its_repository_it_still_passes(self):
        import test_v17_7_make as M
        self.assertEqual(self.install()[0], 0)
        M.git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
        M.git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "install")
        clone = os.path.join(self.tmp, "throwaway")
        import subprocess
        subprocess.run(["git", "clone", "-q", self.repo, clone], check=True, capture_output=True)
        code, out = self.check(os.path.join(clone, "src", "registered.json"))
        self.assertEqual(code, 0, out)
        self.assertIn("installed: yes", out)

    def test_a_row_older_than_the_file_fails(self):
        import test_v17_7_make as M
        self.assertEqual(self.install()[0], 0)
        self.commit("| store | job |  |", "| store | job | hourly |", "hourly")
        newer = M.PKG + "-newer"
        self.assertEqual(self.make(M.REF, "--into", os.path.join(self.root, newer))[0], 0)
        self.hand_copy(os.path.join(self.root, newer, "names.json"))       # the newer file, by hand, over the install
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("installed: no", out)

    def test_outside_any_repository_it_is_not_asked(self):
        kept = os.path.join(self.tmp, "kept.json")
        import shutil
        shutil.copyfile(self.src, kept)
        code, out = self.check(kept)
        self.assertEqual(code, 0, out)
        self.assertIn("installed: not asked", out)


class ThePageAndTheInspector(unittest.TestCase):
    def test_the_fourth_answer_is_written_down(self):
        page = " ".join(read("method", "generated-files.md").replace("**", "").split())
        self.assertIn("installed", page.split("## Checking it", 1)[1])
        self.assertIn("git clone", page)
        self.assertLess(len(page.split()), 700)
        # v19.4 (K2): the inspector's procedure is its method page; the charter points to it
        inspector = " ".join((read("agents", "inspector", "charter.md") + read("method", "inspection.md"))
                             .replace("**", "").split())
        self.assertIn("a file not installed by the command", inspector)
        self.assertLess(len(read("agents", "inspector", "charter.md").split()), 1500)


class InstallNeverStrands(__import__("test_v17_7_install").InstallFixture):
    """Item 2: the record is written before the file, so a failed record leaves no file; and a destination whose bytes
    are the source's is adopted, so a file left by any earlier failure never blocks the next install."""

    def test_a_failed_record_then_a_second_install(self):
        import generated_record
        real = generated_record.append

        def full_disk(*a, **k):
            raise OSError(28, "No space left on device")
        generated_record.append = full_disk
        try:
            with self.assertRaises(OSError):
                self.install()
        finally:
            generated_record.append = real
        self.assertFalse(os.path.exists(self.dest), "no file without its row")
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.record()), 1)

    def test_a_destination_with_the_source_s_bytes_is_adopted(self):
        with open(self.src, "rb") as a, open(self.dest, "wb") as b:
            b.write(a.read())
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertEqual([r["path"] for r in self.record()], [self.dest])
        with open(self.dest, "w") as h:
            h.write("{}\n")
        code, out = self.install()
        self.assertEqual(code, 0, "an installed file is replaced as before: " + out)


class PackagesOnlyThroughMake(unittest.TestCase):
    """Item 4: the fence refuses the orchestrator a package folder in another mailbox, and a file inside one, so a
    package comes to exist only through `factory table make`; the CHANGELOG says so and OPEN.md parks the rest."""

    def test_the_changelog_says_so(self):
        entry = read("CHANGELOG.md").split("\n## v17.7\n", 1)[1].split("\n## v17.6\n", 1)[0]
        flat = " ".join(entry.split())
        self.assertIn("a package comes to exist only through `factory table make`", flat)
        self.assertIn("MAILBOX_LETTER_ONLY", flat)

    def test_open_parks_packages_that_carry_anything_else(self):
        text = read("docs", "build", "OPEN.md")
        entry = text.split("### Q24", 1)[1].split("\n### ", 1)[0] if "### Q24" in text else ""
        self.assertIn("anything but a generated file", entry)
        self.assertIn("Until decided", entry)
        self.assertIn("refuses", entry)


if __name__ == "__main__":
    unittest.main()
