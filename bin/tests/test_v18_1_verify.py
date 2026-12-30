#!/usr/bin/env python3
"""v18.1 (K4): a failed verify leaves the window open, says who fixes what, and the millwright reads back before it
reports.

  open      a failed `factory verify` does not close an open window; it closes when verify passes or when it expires
            (ops.update_window_hours); the last line says how long it stays open
  fixer     each FAIL line says the fix and whose it is: the millwright's (the window lists it), the owner's (`factory
            apply settings`, or the release again), the import line to put; a failure nobody inside the factory can
            fix says so
  readback  `factory window check` reads every change of the open window back, prints the same ok and FAIL lines, and
            changes nothing; the fence refuses it to every agent but the millwright
  told      after a failed verify, a letter in issues tells the millwright which lines failed, and it is poked

    python3 -m unittest discover -s bin/tests -p 'test_v18_1_verify.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit as T  # noqa: E402


class Verify(T.Kit):
    def setUp(self):
        super().setUp()
        self.commit("v2.2.0", manifest=True)
        self.git("checkout", "-q", "--detach", "v2.1.0")
        self.at_release("v2.1.0")

    def factory(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory")] + list(args), capture_output=True, text=True,
                           env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def tree(self):
        out = {}
        for d, _, files in os.walk(self.root):
            if "/.git" in d or d.endswith("/.git") or "__pycache__" in d:      # Python's own compiled files
                continue
            for n in files:
                p = os.path.join(d, n)
                if n != "fleet-ops.log":             # the run log records every command run, this one included
                    out[p] = os.stat(p).st_mtime_ns
        return out

    def test_a_failed_verify_leaves_the_window_open_and_says_until_when(self):
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")), "the window stays open")
        self.assertRegex(out.strip().splitlines()[-1], r"the window stays open until \d\d:\d\d \(\d+ h \d+ min\)")
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")), "a passing verify closes it")

    def test_an_expired_window_is_closed_by_the_next_verify(self):
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        path = self.P("_tools/fleet/update-window.json")
        with open(path) as h:
            window = json.load(h)
        window["expires_at"] = time.time() - 60
        with open(path, "w") as h:
            json.dump(window, h)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertFalse(os.path.exists(path), "expired: closed, as before")

    def test_each_fail_line_names_its_fixer(self):
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        code, out = self.kit_cmd("verify")
        fails = [l for l in out.splitlines() if l.lstrip().startswith("FAIL")]
        self.assertTrue(fails, out)
        for line in fails:
            self.assertRegex(line, r"-> (the millwright|the owner|nobody inside the factory)", line)
        claude = [l for l in fails if "builders/CLAUDE.md" in l][0]
        self.assertIn("the millwright: the window lists it", claude)
        self.assertIn("the line to put: @%s/builders.md" % self.P("vault/_roots"), claude)
        hook = [l for l in fails if "vault/.claude/settings.json" in l][0]
        self.assertIn("the millwright: the window lists it", hook, "a settings file with no record stays the window's")

    def test_after_a_failed_verify_issues_tells_the_millwright_which_lines_failed(self):
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        box = self.P("correspondence/issues")
        letters = [n for n in os.listdir(box) if "verify" in n]
        self.assertEqual(len(letters), 1, os.listdir(box))
        with open(os.path.join(box, letters[0])) as h:
            text = h.read()
        self.assertIn("builders/CLAUDE.md", text)
        self.assertIn("factory window check", text)
        self.assertIn("poke", out, "the millwright is poked (or the poke is owed)")

    def test_the_letter_names_the_owner_as_the_reader_of_its_reply(self):
        # the review of #34 (item 2), as #30's item 2 asked of every asking line: whose reply, to whom
        self.kit_cmd("v2.2.0", "--yes")
        self.kit_cmd("verify")
        box = self.P("correspondence/issues")
        with open(os.path.join(box, [n for n in os.listdir(box) if "verify" in n][0])) as h:
            asking = [l for l in h.read().splitlines() if l.startswith("**Asking for:**")][0]
        self.assertIn("the owner reads it", asking)

    def test_one_letter_per_set_of_failing_lines(self):
        self.kit_cmd("v2.2.0", "--yes")
        self.kit_cmd("verify")
        code, out = self.kit_cmd("verify")                     # the same lines fail again
        self.assertEqual(code, 1, out)
        box = self.P("correspondence/issues")
        self.assertEqual(len([n for n in os.listdir(box) if "verify" in n]), 1, os.listdir(box))
        self.assertNotIn("letter to", out, "no second letter, no second poke")
        self.assertIn("already told of these lines", out)

    def test_a_passing_verify_clears_what_the_millwright_was_told(self):
        # #34's follow-up 1: fail, pass, fail on the same lines in the same release: two letters
        import json
        self.kit_cmd("v2.2.0", "--yes")
        self.kit_cmd("verify")
        with open(self.P("_tools/fleet/update-window.json")) as h:
            window = h.read()
        code = ("import json, sys; sys.path[:0] = [%r, %r]\nimport factory_config, fleetkit\n"
                "print(fleetkit.placeholders(factory_config.load(%r), 'keeper')['hooks'])"
                % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml))
        hooks = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip()
        self.assertTrue(hooks)
        made = []
        for stem in ("builders", "readers"):
            with open(self.P("%s/CLAUDE.md" % stem), "w") as h:
                h.write("@%s/%s.md\n" % (self.P("vault/_roots"), stem))
            made.append(self.P("%s/CLAUDE.md" % stem))
        os.makedirs(self.P("vault/.claude"), exist_ok=True)
        with open(self.P("vault/.claude/settings.json"), "w") as h:
            json.dump({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "%s/drain_inbox/drain-inbox.sh keeper" % hooks}]}]}}, h)
        made.append(self.P("vault/.claude/settings.json"))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in out.splitlines() if "FAIL" in l) or out[-1500:])
        self.assertFalse(os.path.exists(self.P("_tools/fleet/verify-told.json")), "a pass clears it")
        for path in made:                                     # the same lines fail again, inside a new window
            os.remove(path)
        with open(self.P("_tools/fleet/update-window.json"), "w") as h:
            h.write(window)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        box = self.P("correspondence/issues")
        self.assertEqual(len([n for n in os.listdir(box) if "verify" in n]), 2, os.listdir(box))

    def test_the_read_back_prints_the_lines_and_writes_nothing(self):
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        before = self.tree()
        code, out = self.factory("window", "check")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^  FAIL builders\s+\S+/builders/CLAUDE\.md")
        self.assertEqual(self.tree(), before, "nothing written: no window closed, no record, no settings folded")
        self.do_the_changes()
        code, out = self.factory("window", "check")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^  ok   builders\s+\S+/builders/CLAUDE\.md")
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")), "the window is the owner's verify's to close")


if __name__ == "__main__":
    unittest.main()
