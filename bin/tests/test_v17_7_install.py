#!/usr/bin/env python3
"""v17.7 (K4): `factory table install <file in the package> <destination>`, the room's one way to install the file.

  copies     byte for byte, into a repository (the fence judges the destination in the caller's lanes)
  verifies   refuses a file whose `table` does not hash to its own source_digest, or that lacks a field (exit 1)
  from       a file in a delivered package (its cover letter at the mailbox root); refused otherwise (exit 2)
  records    each install in <tools_dir>/fleet/generated-files.jsonl: repository, path, file, source_page,
             source_version, source_digest, time; a new install to the same path adds a row, the history kept
  replaces   only an installed generated file; an ordinary file at the destination is refused, as is a folder
  the room  its charter's line: install with the command, unchanged; never edit one; a file that looks wrong is a
             question to the vault (v19.3: the orchestrator retired)

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_install.py'
"""
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v17_7_make as M  # noqa: E402

PKG = M.PKG


class InstallFixture(M.Fixture):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.make(M.REF, "--into", os.path.join(self.root, PKG))[0], 0)
        with open(os.path.join(self.root, PKG + ".md"), "w") as h:
            h.write("**From:** orchestrator\n**Asking for:** a work package: the tests stage\n")
        self.src = os.path.join(self.root, PKG, "names.json")
        self.repo = os.path.join(self.root, "builders")
        os.makedirs(os.path.join(self.repo, "src"))
        M.git(self.repo, "init", "-q")
        self.dest = os.path.join(self.repo, "src", "registered.json")

    def install(self, src=None, dest=None):
        import factorytable
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = factorytable.main(["install", src or self.src, dest or self.dest])
        return code, out.getvalue() + err.getvalue()

    def record(self):
        import generated_record
        return generated_record.rows(self.config())


class Install(InstallFixture):
    def test_copies_the_bytes_and_records_it(self):
        code, out = self.install()
        self.assertEqual(code, 0, out)
        with open(self.src, "rb") as a, open(self.dest, "rb") as b:
            self.assertEqual(a.read(), b.read())
        doc = json.load(open(self.src))
        rows = self.record()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row["repository"], row["path"], row["file"]), (self.repo, self.dest, "names.json"))
        self.assertEqual((row["source_page"], row["source_version"], row["source_digest"]),
                         (doc["source_page"], doc["source_version"], doc["source_digest"]))
        self.assertRegex(row["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(os.path.dirname(os.path.dirname(self.config().at_root(self.config().layout["tools_dir"]) + "/x")),
                         self.root)

    def test_in_an_order_s_copy_it_is_recorded_there(self):
        import factorytable
        M.git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "begun")
        copies = [os.path.join(self.root, "_copies", "store", name) for name in ("one", "two")]
        for at in copies:
            M.git(self.repo, "worktree", "add", "-q", at, "-b", os.path.basename(at))
            os.makedirs(os.path.join(at, "src"))
            code, out = self.install(dest=os.path.join(at, "src", "registered.json"))
            self.assertEqual(code, 0, out)
        self.assertEqual([r["repository"] for r in self.record()], copies)
        digest = json.load(open(self.src))["source_digest"]
        look = os.path.join(self.root, "look")                                  # as an inspector reads one
        M.git(self.root, "clone", "-q", copies[0], look)
        os.makedirs(os.path.join(look, "src"))
        shutil.copy(self.src, os.path.join(look, "src", "registered.json"))
        for at in copies + [look]:
            self.assertEqual(factorytable.installed_answer(self.config(), os.path.join(at, "src", "registered.json"), digest), (True, "yes"))
        whole = os.path.join(self.root, "whole")                                # and as its page says: a clone of the space, at the commit reported
        M.git(self.root, "clone", "-q", self.repo, whole)
        os.makedirs(os.path.join(whole, "src"))
        self.assertEqual(factorytable.installed_answer(self.config(), os.path.join(whole, "src", "registered.json"), digest), (True, "yes"))
        self.assertIs(factorytable.installed_answer(self.config(), os.path.join(whole, "src", "registered.json"), "x" * 64)[0], False)
        import generated_record
        self.assertEqual(generated_record.current(self.config(), copies=False), {})
        shutil.rmtree(copies[0])
        self.assertEqual([r["repository"] for r in generated_record.current(self.config()).values()], copies[1:])

    def test_refuses_a_file_that_does_not_verify(self):
        doc = json.load(open(self.src))
        doc["table"][0]["Kind"] = "edited"
        tampered = os.path.join(self.root, PKG, "tampered.json")
        with open(tampered, "w") as h:
            json.dump(doc, h)
        code, out = self.install(src=tampered)
        self.assertEqual(code, 1, out)
        self.assertIn("source_digest", out)
        self.assertFalse(os.path.exists(self.dest))
        self.assertEqual(self.record(), [])

    def test_refuses_a_file_that_lacks_a_field(self):
        for field in ("table", "source_page", "source_version", "source_digest", "generated_at"):
            doc = json.load(open(self.src))
            del doc[field]
            short = os.path.join(self.root, PKG, "short-%s.json" % field.replace("_", "-"))
            with open(short, "w") as h:
                json.dump(doc, h)
            with self.subTest(field=field):
                code, out = self.install(src=short)
                self.assertEqual(code, 1, out)
                self.assertIn(field, out)
        code, out = self.install(src=os.path.join(self.root, PKG + ".md"))
        self.assertEqual(code, 2, out)

    def test_only_from_a_delivered_package(self):
        os.remove(os.path.join(self.root, PKG + ".md"))
        code, out = self.install()
        self.assertEqual(code, 2, out)
        self.assertIn("cover letter", out)
        loose = os.path.join(self.root, "names.json")
        with open(self.src) as a, open(loose, "w") as b:
            b.write(a.read())
        code, out = self.install(src=loose)
        self.assertEqual(code, 2, out)
        self.assertIn("package", out)

    def test_never_over_an_ordinary_file_or_into_a_folder(self):
        with open(self.dest, "w") as h:
            h.write("{}\n")
        code, out = self.install()
        self.assertEqual(code, 2, out)
        self.assertIn("not an installed generated file", out)
        code, out = self.install(dest=os.path.join(self.repo, "src"))
        self.assertEqual(code, 2, out)
        code, out = self.install(dest=os.path.join(self.root, "nowhere", "names.json"))
        self.assertEqual(code, 2, out)
        self.assertIn("repository", out)

    def test_a_folder_that_is_not_there_yet_is_made(self):
        """v2.0.0 (part 4, K1): the room that installs it makes no folder itself."""
        dest = os.path.join(self.repo, "src", "data", "new", "names.json")
        code, out = self.install(dest=dest)
        self.assertEqual((code, os.path.isfile(dest)), (0, True), out)

    def test_a_replacing_install_keeps_the_history(self):
        self.assertEqual(self.install()[0], 0)
        self.edit(M.SPEC, "| store | job |  |", "| store | job | hourly |")
        M.git(self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "hourly")
        second = PKG + "-again"
        self.assertEqual(self.make(M.REF, "--into", os.path.join(self.root, second))[0], 0)
        with open(os.path.join(self.root, second + ".md"), "w") as h:
            h.write("**From:** orchestrator\n")
        code, out = self.install(src=os.path.join(self.root, second, "names.json"))
        self.assertEqual(code, 0, out)
        rows = self.record()
        self.assertEqual([r["path"] for r in rows], [self.dest, self.dest])
        self.assertNotEqual(rows[0]["source_digest"], rows[1]["source_digest"])
        import generated_record
        self.assertEqual(generated_record.current(self.config())[self.dest]["source_digest"], rows[1]["source_digest"])
        self.assertEqual(json.load(open(self.dest))["table"][0]["Note"], "hourly")

    def test_through_the_factory_command(self):
        r = subprocess.run([sys.executable, os.path.join(M.KIT, "bin", "factory"), "table", "install", self.src, self.dest],
                           capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)


class TheRoomCharter(unittest.TestCase):
    def test_the_room_s_line(self):
        text = open(os.path.join(M.KIT, "agents", "room", "charter.md")).read()
        flat = " ".join(text.replace("**", "").split())
        # v2.0.0 (part 4, K1): "unchanged" in the room's page; that a wrong one is a question to the vault is the page named
        for needle in ("factory table install", "in the order's package is installed",
                       "method/generated-files.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)
        self.assertLess(len(text.split()), 1500)


class TheOpenQuestion(unittest.TestCase):
    def test_removing_one_is_parked(self):
        text = open(os.path.join(M.KIT, "docs", "build", "OPEN.md")).read()
        self.assertIn("Removing a generated file", text)
        self.assertIn("Formats other than JSON", text)


if __name__ == "__main__":
    unittest.main()
