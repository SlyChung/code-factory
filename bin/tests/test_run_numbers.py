#!/usr/bin/env python3
"""v16.5 (K1): every run request has a number, R-<n>, given once at first sight by an owner-side reader and never
reused. The numbers live in <tools_dir>/fleet/run-numbers.jsonl (number, id, first seen, batch), written under
fcntl.flock, so two readers seeing one new request at once give it one number. A rewritten request keeps its number; a
refiled one (a new file, a new id) gets a new one, and `refiles: R-<n>` names its predecessor. On first run the history
is numbered too: the queue, running/ and handled/, oldest first by first verdict, else by file time.

    python3 -m unittest discover -s bin/tests -p 'test_run_numbers.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402  (the module: its own tests are not found here again)

sys.path[:0] = [T.BIN, os.path.join(T.KIT, "hooks")]


class Numbers(T.Console):
    def setUp(self):
        super().setUp()
        import factory_config
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        self.config = factory_config.load(self.toml)
        self.numbers_file = self.P("_tools/fleet/run-numbers.jsonl")

    def records(self):
        try:
            with open(self.numbers_file) as h:
                return [json.loads(l) for l in h if l.strip()]
        except FileNotFoundError:
            return []

    def ensure(self):
        import runnumbers
        return runnumbers.ensure(self.config)

    def valid(self, slug, **kw):
        kw.setdefault("cwd", self.P("builders"))
        kw.setdefault("user", self.user)
        return self.file(T.request(**kw), slug=slug)

    def aged(self, path, seconds_ago):
        t = time.time() - seconds_ago
        os.utime(path, (t, t))


class FirstSight(Numbers):
    def test_each_request_gets_the_next_number_once(self):
        a, pa = self.valid("first")
        b, pb = self.valid("second")
        self.aged(pa, 60)
        self.aged(pb, 30)
        got = self.ensure()
        self.assertEqual((got[a], got[b]), (1, 2), "oldest first")
        c, _ = self.valid("third")
        got = self.ensure()
        self.assertEqual((got[a], got[b], got[c]), (1, 2, 3))
        self.assertEqual([(r["n"], r["id"], r["batch"]) for r in self.records()], [(1, a, "fix"), (2, b, "fix"), (3, c, "fix")])
        self.assertTrue(all(r["seen"] for r in self.records()))

    def test_two_readers_at_once_give_one_number(self):
        rid, _ = self.valid("raced")
        go = os.path.join(self.tmp, "go")
        script = ("import os, sys, time\nsys.path[:0] = %r\nimport factory_config, runnumbers\n"
                  "while not os.path.exists(%r): time.sleep(0.001)\n"
                  "runnumbers.ensure(factory_config.load(%r))\n" % ([T.BIN, os.path.join(T.KIT, "hooks")], go, self.toml))
        procs = [subprocess.Popen([sys.executable, "-c", script]) for _ in range(8)]
        time.sleep(0.5)
        open(go, "w").close()
        for p in procs:
            self.assertEqual(p.wait(timeout=60), 0)
        self.assertEqual([(r["n"], r["id"]) for r in self.records()], [(1, rid)], "eight processes, one number")

    def test_a_rewritten_request_keeps_its_number(self):
        rid, path = self.valid("kept")
        self.assertEqual(self.ensure()[rid], 1)
        with open(path, "a") as h:
            h.write("\n")                           # its fingerprint changes, its id does not
        self.assertEqual(self.ensure()[rid], 1)
        self.assertEqual(len(self.records()), 1)

    def test_a_refiled_request_gets_a_new_number_and_names_its_predecessor(self):
        import fleetruns
        old, path = self.valid("first-try")
        self.ensure()
        fleetruns.deny(self.config, old, path, "invalid: refile it")
        new, npath = self.valid("second-try", extra="refiles: R-1\n")
        got = self.ensure()
        self.assertEqual(got[new], 2)
        self.assertEqual(fleetruns.parse(self.config, npath)["fields"]["refiles"], "R-1")
        entry = next(e for e in fleetruns.entries(self.config) if e["id"] == new)
        self.assertEqual((entry["number"], entry["refiles"]), (2, "R-1"))

    def test_refiles_must_be_a_number(self):
        import fleetruns
        _, path = self.valid("bad-refile", extra="refiles: the old one\n")
        with self.assertRaises(fleetruns.Invalid) as caught:
            fleetruns.parse(self.config, path)
        self.assertIn("refiles", str(caught.exception))
        self.assertIn("R-", caught.exception.fix)

    def test_a_number_is_never_reused_after_a_denial(self):
        import fleetruns
        a, pa = self.valid("denied-one")
        self.ensure()
        fleetruns.deny(self.config, a, pa, "not now")
        b, _ = self.valid("next-one")
        got = self.ensure()
        self.assertEqual(got[b], 2)
        self.assertEqual(got[a], 1, "the denied one keeps its number, in handled/")


class Backfill(Numbers):
    def test_the_history_is_numbered_oldest_first_and_only_once(self):
        import fleetruns
        old, po = self.valid("long-ago")
        fleetruns.deny(self.config, old, po, "not then")
        verdict = self.P("correspondence/runs/handled/%s.verdict.md" % old)
        with open(verdict) as h:
            text = h.read()
        with open(verdict, "w") as h:                # its first verdict, days ago
            h.write(text.replace(text.split("**When:** ")[1].split("\n")[0], "2026-10-01T09:00:00Z"))
        waiting, pw = self.valid("still-waiting")
        self.aged(pw, 3600)
        held = os.path.join(fleetruns.running_dir(self.config), "2026-10-29-builders-clock-t2-%s-mid-run.md" % T.WO)
        os.makedirs(os.path.dirname(held), exist_ok=True)
        with open(held, "w") as h:
            h.write("x")
        self.aged(held, 7200)
        first = self.ensure()
        self.assertEqual([r["id"] for r in sorted(self.records(), key=lambda r: r["n"])],
                         [old, "2026-10-29-builders-clock-t2-%s-mid-run" % T.WO, waiting])
        self.assertEqual(self.ensure(), first, "idempotent")
        self.assertEqual(len(self.records()), 3)


class TheFile(Numbers):
    def test_the_file_is_the_owner_s_0600(self):
        self.valid("one")
        self.ensure()
        import stat
        self.assertEqual(stat.S_IMODE(os.stat(self.numbers_file).st_mode), 0o600)

    def test_a_broken_line_is_skipped_never_renumbered_over(self):
        a, _ = self.valid("one")
        self.ensure()
        with open(self.numbers_file, "a") as h:
            h.write("not json\n")
        b, _ = self.valid("two")
        self.assertEqual(self.ensure()[b], 2)


if __name__ == "__main__":
    unittest.main()
