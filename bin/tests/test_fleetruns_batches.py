#!/usr/bin/env python3
"""Tests for v14's run requests (K4): every request names its batch, a reinstall proves it is one, and a block that
reports `$?` is refused. The throwaway factory is test_fleetruns.py's.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns_batches.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks")]
from test_fleetruns import Console, request  # noqa: E402  (Console has no tests of its own)


class Batches(Console):
    def setUp(self):
        super().setUp()
        old = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(lambda: os.environ.pop("FACTORY_TOML") if old is None else os.environ.update(FACTORY_TOML=old))

    def parse(self, text, **kw):
        import factory_config
        import fleetruns
        _, path = self.file(text, **kw)
        try:
            return fleetruns.parse(factory_config.load(self.toml), path)
        finally:
            os.remove(path)

    def invalid(self, text, fragment):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as caught:
            self.parse(text)
        self.assertIn(fragment, str(caught.exception))

    def with_fields(self, lines, block=None):
        text = request(cwd=self.P("builders"), user=self.user, **({"block": block} if block else {}))
        return text.replace("batch: fix\n", lines)

    # ------------------------------------------------------------------ batch:
    def test_every_request_names_its_batch(self):
        self.invalid(self.with_fields(""), "missing batch")
        for good in ("batch: p1-clock3-open\n", "batch: p1-clock3-close\n", "batch: fix\n", "batch: p1-the-store12-open\n"):
            with self.subTest(batch=good):
                self.assertEqual(self.parse(self.with_fields(good))["fields"]["batch"], good.split(": ")[1].strip())
        for bad in ("batch: p1-clock3\n", "batch: open\n", "batch: p1-t3-builders-open\n", "batch: Cp1-lock3-open\n", "batch: fixes\n"):
            with self.subTest(batch=bad):
                self.invalid(self.with_fields(bad), "batch:")

    # ------------------------------------------------------------------ kind: and check:
    def test_a_kind_is_one_of_the_kit_s(self):
        for kind in ("environment", "install", "reinstall", "test", "other"):
            with self.subTest(kind=kind):
                extra = "batch: fix\nkind: %s\n" % kind + ("check: test -f marker.txt\n" if kind == "reinstall" else "")
                self.assertEqual(self.parse(self.with_fields(extra))["fields"]["kind"], kind)
        self.invalid(self.with_fields("batch: fix\nkind: reinstal\n"), "kind:")

    def test_a_reinstall_carries_its_check(self):
        self.invalid(self.with_fields("batch: fix\nkind: reinstall\n"), "check:")
        self.invalid(self.with_fields("batch: fix\ncheck: true\n"), "check:")

    def test_a_reinstall_whose_check_fails_runs_nothing(self):
        text = self.with_fields("batch: p1-clock3-close\nkind: reinstall\ncheck: test ! -e marker.txt\n",
                                block="touch ran-the-block.txt\n")
        rid, _ = self.file(text)
        code, out = self.factory("run", rid, answers="y\n")
        self.assertNotEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.P("builders/ran-the-block.txt")), out)
        self.assertIn("its check exited 1", out)
        self.assertEqual(sorted(os.listdir(self.P("correspondence/runs/handled"))), [rid + ".md", rid + ".verdict.md"])
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % rid)) as h:
            self.assertIn("not run: its check exited 1", h.read())
        self.assertTrue(self.mailbox("builders"), "the sender hears why")

    def test_a_reinstall_whose_check_passes_runs(self):
        text = self.with_fields("batch: p1-clock3-close\nkind: reinstall\ncheck: test -e marker.txt\n",
                                block="touch ran-the-block.txt\n")
        rid, _ = self.file(text)
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(self.P("builders/ran-the-block.txt")), out)
        self.assertIn("check: test -e marker.txt", out, "the preview shows the check, as the whole file is shown")

    # ------------------------------------------------------------------ the block's last line
    def test_a_block_that_reports_its_exit_code_is_refused(self):
        for block in ('make install\necho "exit=$?"\n', "make install; echo $?\n", "make\nprintf '%s\\n' \"${?}\"\n",
                      "make\necho done $?   # the code\n"):
            with self.subTest(block=block):
                self.invalid(self.with_fields("batch: fix\n", block=block), "$?")
        self.parse(self.with_fields("batch: fix\n", block='[ "$?" -eq 0 ] || exit 1\nmake install\n'))

    def test_a_trailing_or_true_is_flagged_in_the_preview(self):
        import fleetruns
        req = self.parse(self.with_fields("batch: fix\n", block="make || true\nls\nrm -f x || :\n"))
        warned = [l for l in fleetruns.preview_lines(req) if "|| true" in l and l.startswith("WARNING")]
        self.assertEqual(len(warned), 1, fleetruns.preview_lines(req))
        self.assertIn("lines 1, 3", warned[0])

    def test_entries_carry_the_batch(self):
        import factory_config
        import fleetruns
        self.file(self.with_fields("batch: p1-clock3-open\n"))
        self.assertEqual([e["batch"] for e in fleetruns.entries(factory_config.load(self.toml))], ["p1-clock3-open"])

    def test_an_invalid_request_stays_in_its_batch(self):
        # so its batch shows Back only, never runs without it
        import factory_config
        import fleetruns
        self.file(self.with_fields("batch: p1-clock3-open\n").replace("purpose:", "purposes:"))
        got = fleetruns.entries(factory_config.load(self.toml))
        self.assertEqual([(e["batch"], e["problem"] is not None) for e in got], [("p1-clock3-open", True)])


if __name__ == "__main__":
    unittest.main()
