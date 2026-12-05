#!/usr/bin/env python3
"""v17.7 (K5): `factory table check <installed file>`, the inspector's step.

  untouched     the file's table hashes to its source_digest
  from the spec a marked table on source_page, read at source_version, hashes to the same digest
  current       that mark's table today (the vault's head) still has it: reported, never failing
  exits         0 when the first two hold; 1 when either fails, naming which, or the vault does not hold the commit;
                2 refused (the agents' pages' folder, as make)
  reads         one page at one commit, and the page at the head for "current"; nothing else of the vault's history
  the inspector its charter's line: run it at a tests commit holding a file and at a task proposed done; a mismatch
                fails the task; "The spec, not its history" names the exception

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_check.py'
"""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v17_7_install as I  # noqa: E402
import test_v17_7_make as M  # noqa: E402


class CheckFixture(I.InstallFixture):

    def check(self, path=None):
        import factorytable
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = factorytable.main(["check", path or self.dest])
        return code, out.getvalue() + err.getvalue()

    def commit(self, old, new, msg):
        self.edit(M.SPEC, old, new)
        M.git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", msg)

    def rewrite(self, path, **fields):
        doc = json.load(open(path))
        doc.update(fields)
        with open(path, "w") as h:
            json.dump(doc, h, ensure_ascii=False, indent=2)


class Check(CheckFixture):
    def test_all_three_yes(self):
        self.assertEqual(self.install()[0], 0)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        for line in ("untouched: yes", "from the spec: yes", "current: yes"):
            self.assertIn(line, out)

    def test_an_edited_file_fails_untouched(self):
        self.assertEqual(self.install()[0], 0)
        doc = json.load(open(self.dest))
        doc["table"][0]["Kind"] = "edited"
        with open(self.dest, "w") as h:
            json.dump(doc, h)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("untouched: no", out)

    def test_a_file_stamped_with_another_commit_fails_from_the_spec(self):
        self.assertEqual(self.install()[0], 0)
        first = M.git(self.vault, "rev-parse", "HEAD")
        self.commit("| store | job |  |", "| store | job | hourly |", "hourly")
        second = M.PKG + "-again"
        self.assertEqual(self.make(M.REF, "--into", os.path.join(self.root, second))[0], 0)
        stamped = os.path.join(self.root, second, "names.json")
        self.rewrite(stamped, source_version=first)          # the new table, claimed to be from the first commit
        code, out = self.check(stamped)
        self.assertEqual(code, 1, out)
        self.assertIn("untouched: yes", out)
        self.assertIn("from the spec: no", out)

    def test_a_changed_page_is_not_current_and_exits_0(self):
        self.assertEqual(self.install()[0], 0)
        kept = os.path.join(self.root, "kept.json")
        with open(self.dest, "rb") as a, open(kept, "wb") as b:
            b.write(a.read())
        self.commit("| store | job |  |", "| store | job | hourly |", "hourly")
        code, out = self.check(kept)
        self.assertEqual(code, 0, out)
        self.assertIn("from the spec: yes", out)
        self.assertIn("current: no", out)

    def test_a_commit_the_vault_does_not_hold(self):
        self.assertEqual(self.install()[0], 0)
        self.rewrite(self.dest, source_version="0" * 40)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("does not hold", out)

    def test_the_roots_folder_is_refused(self):
        self.assertEqual(self.install()[0], 0)
        roots = os.path.join(self.vault, "_roots")
        os.makedirs(roots, exist_ok=True)
        with open(os.path.join(roots, "Overlay.md"), "w") as h:
            h.write("x\n")
        M.git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
        M.git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "roots")
        self.rewrite(self.dest, source_page="Overlay", source_version=M.git(self.vault, "rev-parse", "HEAD"))
        code, out = self.check()
        self.assertEqual(code, 2, out)

    def test_not_a_generated_file(self):
        code, out = self.check(os.path.join(self.root, "factory.toml"))
        self.assertEqual(code, 1, out)


class TheInspector(unittest.TestCase):
    def test_the_inspector_s_line_and_the_exception(self):
        text = open(os.path.join(M.KIT, "agents", "inspector", "charter.md")).read()
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("factory table check", flat)
        # v19.4 (K2): the procedure moved to the inspector's method page
        page = " ".join(open(os.path.join(M.KIT, "method", "inspection.md")).read().replace("**", "").split())
        self.assertIn('a mismatch, a file not installed by the command, or "installed: not asked", fails the task', page)
        history = flat.split("## The spec, not its history", 1)[1].split("##", 1)[0]
        self.assertIn("factory table check", history)
        self.assertLess(len(text.split()), 1500)


if __name__ == "__main__":
    unittest.main()
