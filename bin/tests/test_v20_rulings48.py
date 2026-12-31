#!/usr/bin/env python3
"""The owner's rulings of 2026-12-05 on #48 (v20), each red first.

  Clone      (1) the rehearsal runs from a second clone of the kit: make refuses the checkout a registered factory runs on
  ReadsOnly  (4) make reads each registered factory's factory.toml, read only, and nothing else of it
  Asks       (5) make says the rehearsal spends the account's usage, shows its gate and pace, and asks before a session
  OwnerOnly  (3) the rehearsal and the way back refuse a caller with Claude Code among its parents, however each is run
             (the fence's cases are in hooks/write_fence/tests/run_suite.py, rulings_48_owner_only)
  OneLetter  (6) the install files one letter to the vault, listing each release walked, its decision line and where
             its notes are (claude_code_dev's pick; the owner can reverse it)
  Loss       (2) the way back after v20 work: the dry run and the real run list what is lost since the install (each
             letter filed or moved, each uncommitted vault page, each board record); nothing goes until the owner
             accepts that list by --accept-loss <its token>; letters filed since go to a dated folder outside the mail

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    python3 -m unittest discover -s bin/tests -p 'test_v20_rulings48.py'
"""
import builtins
import glob
import json
import os
import re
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
        self.assertEqual(self.calls, ["apply kit v2.0.0", "up"])

    def test_yes_on_the_command_line_asks_nothing(self):
        def never(q):
            raise AssertionError("asked: " + q)
        self.assertEqual(self.run_make("--apply", "--yes", ask=never), 0, self.err)
        self.assertEqual(self.calls, ["apply kit v2.0.0", "up"])
        self.assertIn("the usage gate:", "\n".join(self.out))


class OwnerOnly(unittest.TestCase):
    """Run with no CLAUDECODE, no terminal and a stand-in `claude` among the parents: refused, nothing done."""

    def setUp(self):
        import shutil
        import stat
        import tempfile
        self.tmp = tempfile.mkdtemp(prefix="owner-only-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fake = os.path.join(self.tmp, "fakebin", "claude")
        os.makedirs(os.path.dirname(self.fake))
        with open(self.fake, "w") as h:
            h.write('#!/bin/sh\n"$@"\nexit $?\n')           # runs the command as its child, never exec
        os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IXUSR)
        self.back = os.path.join(self.tmp, "way-back", "back.py")
        os.makedirs(os.path.dirname(self.back))
        shutil.copyfile(os.path.join(KIT, "bin", "wayback.py"), self.back)

    def run_it(self, argv, under=True):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_PROJECT_DIR")}
        return subprocess.run(([self.fake] if under else []) + argv, capture_output=True, text=True, env=env,
                              cwd=self.tmp, stdin=subprocess.DEVNULL, timeout=60)

    def test_factory_rehearsal_is_refused(self):
        r = self.run_it([sys.executable, os.path.join(KIT, "bin", "factory"), "rehearsal", "read"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Claude Code", r.stderr)

    def test_the_rehearsal_s_own_file_is_refused(self):
        r = self.run_it([sys.executable, os.path.join(KIT, "bin", "rehearsal.py"), "read"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Claude Code", r.stderr)

    def test_the_way_back_is_refused(self):
        r = self.run_it([sys.executable, self.back, "--apply"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Claude Code", r.stderr)
        self.assertTrue(os.path.isfile(self.back))

    def test_the_fence_s_rule_and_the_run_console_name_both(self):
        """The pages under agents/, method/ and mail/ are held by v19.7's step 1 (docs/build/v19.7/frozen.sha256): their
        lists gain both commands in step 2, as a row of its table. Until then the fence's rule names both, and so
        does the run console's list in bin/fleetruns.py."""
        sys.path.insert(0, os.path.join(KIT, "hooks", "write_fence"))
        with open(os.path.join(KIT, "hooks", "write_fence", "hook.py")) as h:
            hook = h.read()
        rule = re.search(r'"OWNER_ONLY": "([^"]+)"', hook)
        self.assertTrue(rule, "the fence's OWNER_ONLY rule")
        self.assertIn("factory rehearsal", rule.group(1))
        self.assertIn("way-back/back.py", rule.group(1))
        with open(os.path.join(KIT, "bin", "fleetruns.py")) as h:
            self.assertIn("a rehearsal, the way back", " ".join(h.read().split()))

    def test_the_machine_s_managed_settings_refuse_factory_rehearsal(self):
        import types
        sys.path.insert(0, os.path.join(KIT, "bin"))
        import fleetkit
        managed = fleetkit.managed_settings(types.SimpleNamespace(ops={"dispatch_dir": self.tmp}))
        self.assertIn("Bash(factory rehearsal:*)", managed["permissions"]["deny"])
        refusal = managed["hooks"]["PreToolUse"][1]["hooks"][0]["command"]
        for command, want in (("factory rehearsal make --apply --yes", 2), ("cd x && factory rehearsal remove", 2),
                              ("factory status", 0), ("grep -rn rehearsal docs", 0)):
            payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
            r = subprocess.run(["sh", "-c", refusal], input=payload, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, want, "%s: %s" % (command, r.stderr))

    def test_the_machine_s_managed_settings_are_word_for_word_v21_11_s(self):
        """One file for the whole machine: an older factory on it reads the file back against its own release's text."""
        import hashlib
        import types
        sys.path.insert(0, os.path.join(KIT, "bin"))
        import fleetkit
        text = json.dumps(fleetkit.managed_settings(types.SimpleNamespace(ops={"dispatch_dir": "/usr/local/lib/factory"})), indent=2)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(),
                         "f7fd705e12381f9268fffd61b012281cc61186e4a90caa5e60004b2161f64c45")

    def test_the_owner_s_shell_reaches_the_way_back(self):
        r = self.run_it([sys.executable, self.back], under=False)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("holds no point.json", r.stderr)


from test_v20_install import Install as V20Install  # noqa: E402


class OneLetter(V20Install):

    def upgrades(self):
        box = self.P("correspondence/keeper")
        return sorted(n for n in os.listdir(box) if "-factory-upgrade-" in n)

    def test_one_letter_lists_each_release_walked_and_where_its_notes_are(self):
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        letters = self.upgrades()
        self.assertEqual(len(letters), 1, letters)
        self.assertTrue(letters[0].endswith("-factory-upgrade-v2-20-0.md"), letters)
        with open(self.P("correspondence/keeper/" + letters[0])) as h:
            body = h.read()
        for r in self.walk:
            self.assertRegex(body, r"factory: %s \|" % re.escape(r), r)
            self.assertIn("`## %s`" % r, body, r)
        self.assertIn("CHANGELOG.md", body)
        self.assertIn("a decision note", body)

    def test_the_plan_says_one_letter(self):
        code, out = self.kit_cmd("v2.20.0")
        self.assertIn("one letter for the walk", out)
        self.assertNotIn("one per release", out)

    def test_a_run_stopped_before_it_files_it_once(self):
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_FAIL_LETTER": "v2.19.2"})
        self.assertEqual(code, 1, out[-2000:])
        self.assertEqual(self.upgrades(), [])
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertEqual(len(self.upgrades()), 1)


from test_v20_wayback import Base as WayBackBase  # noqa: E402


class Loss(WayBackBase):
    """A finished install of v20, then a day of v20 work, then the way back."""

    def setUp(self):
        super().setUp()
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])

    def vgit(self, *args):
        return subprocess.run(["git", "-C", self.P("vault"), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                              + list(args), capture_output=True, text=True, check=True).stdout

    def work(self):
        """v20 work: a letter filed, a letter moved to handled/, a page edited and not committed, a page made and not
        committed, a board record changed and committed."""
        box = self.P("correspondence/keeper")
        letters = sorted(n for n in os.listdir(box) if n.endswith(".md"))
        self.filed = "correspondence/keeper/2026-12-05-planner-a-question.md"
        with open(self.P(self.filed), "w") as h:
            h.write("**From:** planner\n\nA question.\n")
        os.makedirs(os.path.join(box, "handled"), exist_ok=True)
        self.moved = "correspondence/keeper/handled/" + letters[0]
        os.rename(os.path.join(box, letters[0]), self.P(self.moved))
        pages = [t for t in self.vgit("ls-files").split() if t.endswith(".md")      # a page, not an agent's .claude/
                 and not t.startswith(("Board/", ".claude/"))]                       # (the point puts that back)
        self.edited = pages[0]
        with open(self.P("vault/" + self.edited), "a") as h:
            h.write("\nv20 work, not committed\n")
        self.made = "Notes/a-new-page.md"
        os.makedirs(self.P("vault/Notes"), exist_ok=True)
        with open(self.P("vault/" + self.made), "w") as h:
            h.write("# a new page\n")
        records = sorted(glob.glob(self.P("vault/Board/record/orders/*.json")))
        self.record = os.path.relpath(records[0], self.P("vault"))
        with open(records[0]) as h:
            data = json.load(h)
        data["notes"] = (data.get("notes") or []) + ["v2.20.0 work"]
        with open(records[0], "w") as h:
            json.dump(data, h)
        self.vgit("add", self.record)
        self.vgit("commit", "-q", "-m", "v2.20.0 work on the board")

    def token(self, said):
        m = re.search(r"--accept-loss ([0-9a-f]{10})", said)
        self.assertTrue(m, said[-3000:])
        return m.group(1)

    def test_the_dry_run_names_each_loss_and_its_token(self):
        self.work()
        before = self.state()
        code, said = self.back()
        self.assertEqual(code, 0, said[-3000:])
        for rel in (self.filed[len("correspondence/"):], self.moved[len("correspondence/"):], self.edited, self.made,
                    self.record):
            self.assertIn(rel, said)
        self.token(said)
        self.assertEqual(self.differ(before, self.state()), [])

    def test_nothing_goes_until_the_list_is_accepted_by_its_token(self):
        self.work()
        before = self.state()
        for args in (("--apply",), ("--apply", "--accept-loss", "0123456789")):
            code, said = self.back(*args)
            self.assertEqual(code, 2, said[-3000:])
            self.assertIn("--accept-loss", said)
            self.assertEqual(self.differ(before, self.state()), [], args)
        code, said = self.back("--apply", "--accept-loss", self.token(self.back()[1]))
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.release_now(), "v2.18.0")

    def test_a_changed_list_changes_its_token(self):
        self.work()
        first = self.token(self.back()[1])
        with open(self.P("vault/Notes/another.md"), "w") as h:
            h.write("# another\n")
        second = self.token(self.back()[1])
        self.assertNotEqual(first, second)
        code, said = self.back("--apply", "--accept-loss", first)
        self.assertEqual(code, 2, said[-3000:])

    def test_letters_filed_since_are_kept_outside_the_mailboxes(self):
        self.work()
        with open(self.P(self.filed), "rb") as h:
            filed = h.read()
        with open(self.P(self.moved), "rb") as h:
            moved = h.read()
        code, said = self.back("--apply", "--accept-loss", self.token(self.back()[1]))
        self.assertEqual(code, 0, said[-3000:])
        kept = glob.glob(os.path.join(self.root, "way-back-letters-*"))
        self.assertEqual(len(kept), 1, kept)
        self.assertFalse(kept[0].startswith(self.P("correspondence") + os.sep))
        rel = lambda p: os.path.join(kept[0], p[len("correspondence/"):])     # noqa: E731
        with open(rel(self.filed), "rb") as h:
            self.assertEqual(h.read(), filed)
        with open(rel(self.moved), "rb") as h:
            self.assertEqual(h.read(), moved)
        self.assertFalse(os.path.exists(self.P(self.filed)))
        self.assertFalse(os.path.exists(self.P(self.moved)))

    def test_no_work_since_needs_no_acceptance(self):
        code, said = self.back()
        self.assertEqual(code, 0, said[-3000:])
        self.assertNotIn("--accept-loss", said)
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.release_now(), "v2.18.0")


if __name__ == "__main__":
    unittest.main()
