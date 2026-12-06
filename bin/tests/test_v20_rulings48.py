#!/usr/bin/env python3
"""The owner's rulings of 2026-12-05 on #48 (v20), each red first.

  Clone      (1) the rehearsal runs from a second clone of the kit: make refuses the checkout a registered factory runs on
  ReadsOnly  (4) make reads each registered factory's factory.toml, read only, and nothing else of it
  Asks       (5) make says the rehearsal spends the account's usage, shows its gate and pace, and asks before a session

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    python3 -m unittest discover -s bin/tests -p 'test_v20_rulings48.py'
"""
import builtins
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v20_rehearsal import KIT, Machine, free_port  # noqa: E402
import rehearsal  # noqa: E402


def registry(m, **extra):
    with open(m.registry) as h:
        data = json.load(h)
    data["factories"][m.real_slug].update(extra)
    with open(m.registry, "w") as h:
        json.dump(data, h)


class Clone(unittest.TestCase):

    def setUp(self):
        self.m = Machine(self.addCleanup)

    def why(self, kit=KIT):
        return rehearsal.refusals(self.m.rh, "rehearsal-", (18776, 18777), self.m.dispatch, sessions=[],
                                  free=lambda p: True, kit=kit)

    def test_the_checkout_a_registered_factory_runs_on_is_refused(self):
        registry(self.m, kit=KIT)
        why = self.why()
        self.assertTrue(any("factory %s runs on this kit's checkout" % self.m.real_slug in w and "clone the kit" in w
                            for w in why), why)

    def test_a_checkout_inside_a_registered_factory_s_folder_is_refused(self):
        inside = os.path.join(self.m.real, "kit")
        os.makedirs(inside)
        why = self.why(kit=inside)
        self.assertTrue(any("factory %s runs on this kit's checkout" % self.m.real_slug in w for w in why), why)

    def test_a_second_clone_is_not(self):
        registry(self.m, kit=os.path.join(self.m.tmp, "another-kit"))
        self.assertEqual(self.why(), [])

    def test_make_refused_from_the_factory_s_checkout_makes_nothing(self):
        registry(self.m, kit=KIT)
        before = self.m.snapshot(self.m.tmp)
        r = self.m.factory("rehearsal", "make", "--dir", self.m.rh, "--port", str(free_port()), "--dispatch-dir",
                           self.m.dispatch, "--no-start", "--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("clone the kit", r.stderr)
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual(self.m.snapshot(self.m.tmp), before)


class ReadsOnly(unittest.TestCase):

    def test_only_the_registry_and_each_factory_toml_are_opened(self):
        m = Machine(self.addCleanup)
        for rel in ("vault/page.md", "correspondence/vault/a-letter.md", "tools/usage/meter.json"):
            p = os.path.join(m.real, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as h:
                h.write("{}")
        seen, real_open = [], builtins.open

        def spy(path, *a, **kw):
            if isinstance(path, (str, bytes, os.PathLike)):
                seen.append((os.path.realpath(path), (a[0] if a else kw.get("mode", "r"))))
            return real_open(path, *a, **kw)
        builtins.open = spy
        try:
            rehearsal.refusals(m.rh, "rehearsal-", (18776, 18777), m.dispatch, sessions=[], free=lambda p: True)
        finally:
            builtins.open = real_open
        real = [(p, mode) for p, mode in seen if p.startswith(os.path.realpath(m.real) + os.sep)]
        self.assertEqual(sorted({p for p, _ in real}), [os.path.realpath(m.real_toml)], real)
        self.assertTrue(all("w" not in mode and "a" not in mode and "+" not in mode for _, mode in seen), seen)


class Asks(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.m = Machine(cls.addClassCleanup)

    def setUp(self):
        import shutil
        shutil.rmtree(self.m.rh, ignore_errors=True)
        self.out, self.err, self.calls = [], [], []

    def run_make(self, *extra, ask=None):
        def run(argv, **kw):                     # apply kit and up start sessions: recorded, never run
            words = [os.path.basename(a) for a in argv]
            if words[2:4] == ["apply", "kit"] or words[2:3] == ["up"]:
                self.calls.append(" ".join(words[2:]))
                return subprocess.CompletedProcess(argv, 0)
            return subprocess.run(argv, **kw)
        env = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.m.env)
        try:
            return rehearsal.main(["make", "--dir", self.m.rh, "--port", str(free_port()), "--dispatch-dir",
                                   self.m.dispatch] + list(extra), out=self.out.append, err=self.err.append, ask=ask,
                                  run=run)
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_a_dry_run_says_it_spends_the_account_s_usage_and_will_ask(self):
        self.assertEqual(self.run_make(), 0, self.err)
        said = "\n".join(self.out)
        self.assertIn("spend this account's usage", said)
        self.assertIn("asks before it starts a session", said)
        self.assertFalse(os.path.exists(self.m.rh))

    def test_without_a_terminal_or_yes_it_starts_nothing_and_makes_nothing(self):
        self.assertEqual(self.run_make("--apply", ask=None), 2)
        self.assertIn("--yes", "\n".join(self.err))
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual(self.calls, [])

    def test_it_shows_the_gate_and_the_pace_then_asks_and_a_no_starts_nothing(self):
        asked = []
        code = self.run_make("--apply", ask=lambda q: asked.append(q) or "n")
        self.assertEqual(code, 0, self.err)
        said = "\n".join(self.out)
        self.assertIn("spend this account's usage", said)
        self.assertIn("the usage gate:", said)
        self.assertIn("the pace line:", said)
        self.assertEqual(len(asked), 1, asked)
        self.assertIn("Start", asked[0])
        self.assertEqual(self.calls, [])
        self.assertTrue(os.path.isfile(os.path.join(self.m.rh, rehearsal.MARKER)))
        self.assertIn("not started", said)

    def test_a_yes_to_the_question_starts_it(self):
        self.assertEqual(self.run_make("--apply", ask=lambda q: "y"), 0, self.err)
        self.assertEqual(self.calls, ["apply kit v20", "up"])

    def test_yes_on_the_command_line_asks_nothing(self):
        def never(q):
            raise AssertionError("asked: " + q)
        self.assertEqual(self.run_make("--apply", "--yes", ask=never), 0, self.err)
        self.assertEqual(self.calls, ["apply kit v20", "up"])
        self.assertIn("the usage gate:", "\n".join(self.out))


if __name__ == "__main__":
    unittest.main()
