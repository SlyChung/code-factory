#!/usr/bin/env python3
"""v18.1 (K5): the rehearsal has what the first factory had when it installed v18 from v17 on 2026-11-22.

v18's catch-up test (test_fleetkit_catchup_v18.py) passed while the real install failed six checks: its toy had no
crew repository, every import line in it was already right, and its window's work bypassed the fence. This sibling
keeps that toy and adds the first factory's shapes (every name invented):

  - a trade whose folder is a repository with a tracked CLAUDE.md and a relative import line of its own page, as the
    factory was made; and one whose import names a page that is no longer there (a listed edit for the millwright);
  - the inspector's settings (the orchestrator's until v19.3 retired it) already holding part of the release's changes (v17.8's and v17.9's hooks, added by
    hand toward what factory.toml gives) with its window left at the old default, its settings record v17's;
  - the window's work done through the fence as the millwright: each write passes hook.py first, and a refusal fails
    the test; one deliberate miss, a failed verify, the fix inside the same window, and a passing verify.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_catchup_v18_1.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit_catchup_v18 as V18  # noqa: E402

T = V18.T
# v19.3 (K1): the agent whose settings are half-written by hand was the orchestrator, whose table the kit now reads as
# retired; the inspector takes the same v17.8 and v17.9 changes (its 200000 window, both hooks), so it carries the shape
HALF = "assessor"
SOURCES = {                                 # a window's shipped file -> the kit file it is the same as
    ".claude/agents/reader.md": "agents/vault/reader.md",
    ".claude/agents/second-reader.md": "agents/vault/second-reader.md",
    ".claude/skills/gap-hunt/SKILL.md": "agents/vault/skills/gap-hunt/SKILL.md",
    ".claude/agents/scout.md": "agents/trade/scout.md",
    ".claude/agents/test-maker.md": "agents/trade/test-maker.md",
    ".claude/skills/tests-stage/SKILL.md": "agents/trade/skills/tests-stage/SKILL.md",
}


class FirstFactory(V18.CatchUpV18):
    def setUp(self):
        super().setUp()
        # builders: a repository, its CLAUDE.md tracked, the import relative, of its own page (as the factory was made)
        # readers: a repository whose import names a page that is gone: the window lists it, the millwright fixes it
        self.crew("builders", "@../vault/_roots/builders.md\n\nThe builders' own notes.\n")
        self.crew("readers", "@../vault/_roots/readers-before-the-move.md\n\nThe readers' own notes.\n")
        # the inspector's settings, half-written by hand toward factory.toml: both hooks in, the window left as v17's
        want = self.desired(HALF)
        path = self.P(HALF + "/.claude/settings.json")
        with open(path) as h:
            data = json.load(h)
        data.setdefault("hooks", {})
        for event in ("PreCompact", "PostCompact"):
            data["hooks"][event] = want["hooks"][event]
        with open(path, "w") as h:
            json.dump(data, h, indent=2)
        meter = self.P("_tools/usage/meter.json")
        os.makedirs(os.path.dirname(meter), exist_ok=True)
        with open(meter, "w") as h:
            json.dump({"used_percentage": 1, "resets_at": time.time() + 99999, "observed_at": time.time()}, h)
        self.scratch = os.path.join(self.tmp, "scratch")
        os.makedirs(self.scratch, exist_ok=True)

    # -------------------------------------------------------------- the toy's parts
    def crew(self, stem, text):
        d = self.P(stem)
        with open(os.path.join(d, "CLAUDE.md"), "w") as h:
            h.write(text)
        for args in (["init", "-q", "-b", "main"], ["add", "CLAUDE.md"], ["commit", "-q", "-m", "the trade's rules"]):
            r = subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + args,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def desired(self, stem):
        code = ("import json, sys; sys.path[:0] = [%r, %r]\nimport factory_config, fleetsettings\n"
                "print(json.dumps(fleetsettings.desired(factory_config.load(%r), %r)))"
                % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml, stem))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def settings(self, stem):
        with open(os.path.join(self.P("vault" if stem == "keeper" else stem), ".claude", "settings.json")) as h:
            return json.load(h)

    def fence(self, tool, tool_input, agent="wright"):
        """The write fence, as the millwright's session runs it. -> (exit code, what it said)."""
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": self.root}
        r = subprocess.run([sys.executable, os.path.join(self.kit, "hooks", "write_fence", "hook.py"), "--agent", agent,
                            "--config", self.toml, "--tmp-dir", self.scratch],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def window_paths(self):
        try:
            with open(self.P("_tools/fleet/update-window.json")) as h:
                return [self.P(p) if not os.path.isabs(p) else p for p in json.load(h)["paths"]]
        except FileNotFoundError:
            return []

    def millwright_writes(self, path):
        """One listed path, as the millwright does it: each write and commit passes the fence first, then is made."""
        rel = os.path.relpath(path, self.root)
        if rel.endswith("CLAUDE.md"):
            stem = {"vault": "keeper"}.get(rel.split(os.sep)[0], rel.split(os.sep)[0])
            with open(path) as h:
                text = h.read()
            old = text.split("\n", 1)[0]
            new = "@%s/%s.md" % (self.P("vault/_roots"), stem)
            code, said = self.fence("Edit", {"file_path": path, "old_string": old, "new_string": new})
            self.assertEqual(code, 0, "the millwright's edit of %s: %s" % (rel, said))
            with open(path, "w") as h:
                h.write(text.replace(old, new, 1))
            repo = os.path.dirname(path)
            if os.path.isdir(os.path.join(repo, ".git")):
                command = 'git -C %s commit -m "the import line, as the update window lists it" -- CLAUDE.md' % repo
                code, said = self.fence("Bash", {"command": command})
                self.assertEqual(code, 0, "the millwright's commit in %s: %s" % (rel, said))
                r = subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                    "commit", "-q", "-m", "the import line", "--", "CLAUDE.md"], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            return
        if rel.endswith(".claude/settings.json"):
            return                    # v18 listed them; `factory apply settings` writes them, never the millwright's hand
        tail = next((k for k in SOURCES if rel.endswith(k)), None)
        if tail is None:
            self.fail("the window lists %s, which the millwright cannot write: the kit's to write" % rel)
        with open(os.path.join(self.kit, SOURCES[tail])) as h:
            content = h.read()
        code, said = self.fence("Write", {"file_path": path, "content": content})
        self.assertEqual(code, 0, "the millwright's write of %s: %s" % (rel, said))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(content)

    def do_the_window(self):
        """v18's window work, as the first factory had to do it: each listed path through the fence as the millwright,
        then the owner's `factory apply settings` (nothing left to write once the install wrote them)."""
        for path in self.window_paths():
            self.millwright_writes(path)
        r = self.apply_settings()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def apply_settings(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        return subprocess.run([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "settings", "--yes"],
                              capture_output=True, text=True, env=env, timeout=120)

    # -------------------------------------------------------------- the three causes, each on its own
    def test_cause_1_the_fence_lets_the_millwright_do_the_window_s_import_lines(self):
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        listed = self.window_paths()
        # K1: the stale one is listed, and the millwright's Edit and its commit pass the fence
        self.assertIn(self.P("readers/CLAUDE.md"), listed)
        code, said = self.fence("Bash", {"command": "sed -i '1s/.*/@x/' %s" % self.P("readers/CLAUDE.md")})
        self.assertEqual(code, 2, "a shell write of the listed file stays refused: %s" % said)
        self.millwright_writes(self.P("readers/CLAUDE.md"))
        # K2: the relative import of the same page is the same file: already as asked, never listed
        self.assertNotIn(self.P("builders/CLAUDE.md"), listed)
        self.assertRegex(out, r"(?m)^    builders\s+\S+/builders/CLAUDE\.md  already as asked")

    def test_cause_2_a_half_written_settings_file_is_brought_in_line_by_the_install(self):
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.settings(HALF), self.desired(HALF), "the kit wrote it: no hand edit stuck")
        self.assertEqual(self.settings(HALF)["autoCompactWindow"], 200000)
        self.assertEqual([p for p in self.window_paths() if p.endswith("settings.json")], [],
                         "a settings change factory.toml gives is in place: the window never lists it")

    def test_cause_3_a_failed_verify_leaves_the_window_open_for_the_fix(self):
        self.v17_files()                                         # cause 2 out of play: every settings file as v17 left it
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        missed = self.P("vault/.claude/agents/reader.md")
        for path in self.window_paths():
            if path != missed:                                   # one deliberate miss
                self.millwright_writes(path)
        r = self.apply_settings()                                # harmless after the install: nothing left to write
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        fails = [l for l in out.splitlines() if "FAIL" in l]
        self.assertEqual(len([l for l in fails if missed in l]), 1, "\n".join(fails))
        self.assertEqual([l for l in fails if missed not in l and "settings" not in l.split("FAIL", 1)[0]], [],
                         "the miss is the one failure: %s" % "\n".join(fails))
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")), "the window stays open")
        self.assertIn(missed, self.window_paths())
        self.millwright_writes(missed)                           # the fix, inside the same window, through the fence
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out[-2000:])
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")), "a passing verify closes it")
        self.assertEqual(self.records()[-1]["release"], "v2.18.0")


if __name__ == "__main__":
    unittest.main()
