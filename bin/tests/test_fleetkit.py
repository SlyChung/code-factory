#!/usr/bin/env python3
"""Tests for `fleet-apply kit vN` and `fleet-apply kit verify` (bin/fleetkit.py).

Each test copies the kit's bin/, hooks/ and agents/ into a throwaway git repository inside a throwaway factory, tags
releases there, and runs that copy's fleet-apply with $FACTORY_TOML pointing at the factory's settings. A fake `sudo`
first on PATH performs `install` as a plain copy into the test's own directories (the managed settings and the seal
command are settings), and the copy's factory-up is replaced by a fake that logs how it was called. Nothing live is
touched.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit.py'
"""
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)

FAKE_SUDO = """#!/usr/bin/python3
import os, shutil, sys
open(os.environ["FAKE_CALLS"], "a").write("sudo " + " ".join(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
assert args[0] == "install" and args[args.index("-m") + 1] in ("0644", "0755"), args
if os.path.exists(os.environ["FAKE_SUDO_FAIL"]):
    sys.exit(1)
if "-d" in args:
    os.makedirs(args[-1], exist_ok=True)
    sys.exit(0)
os.makedirs(os.path.dirname(args[-1]), exist_ok=True)
open(args[-1], "wb").write(open(args[-2], "rb").read())
os.chmod(args[-1], int(args[args.index("-m") + 1], 8))
"""

FAKE_UP = """#!/usr/bin/python3
import json, os, sys
open(os.environ["FAKE_CALLS"], "a").write("factory-up " + json.dumps([sys.argv[1:], os.environ.get("CLAUDE_ARGS")]) + "\\n")
if os.environ.get("FACTORY_START_MODEL"):
    open(os.environ["FAKE_CALLS"], "a").write("a start on another model\\n")
"""

CONFIG = """[project]
name = "Toyworks"
root = "{root}"
kit_release = "v2.0.0"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[ops]
managed_settings = "{root}/etc/managed-settings.json"
dispatch_dir = "{root}/lib/code-factory"
seal_bin = "{root}/sbin/fleet-seal"
system_python = "{python}"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "trade"
dir = "builders"

[agents.readers]
type = "trade"
dir = "readers"

[agents.wright]
type = "millwright"
dir = "kit"
"""

MANIFEST = """release = "{release}"

[[change]]
what = "trades import the new charter"
agents = "type:trade"
path = "{{dir}}/CLAUDE.md"
check = "first_line"
expect = "@{{roots}}/{{stem}}.md"

[[change]]
what = "the vault's settings run the drain"
agents = "keeper"
path = "{{dir}}/.claude/settings.json"
check = "settings_hook"
event = "Stop"
expect = "{{hooks}}/drain_inbox/drain-inbox.sh {{stem}}"
"""


# v20.3 (K1): the poke goes through the one sender, which reads the CLI's input box back: an empty box
SH_BOX = "[ \"$1\" = capture-pane ] && printf '%s\\n' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' '\u276f ' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' && exit 0\n"


def toy_changelog():
    """A toy kit's CHANGELOG: the first generation's part of the kit's own, each release under a three-number name (v18.2 as
    v2.18.2), as `fixtures/upgrades/` has their manifests: a long record to walk (v2.0.0, K6)."""
    with open(os.path.join(KIT, "CHANGELOG.md"), encoding="utf-8") as h:
        old = h.read().split("\n# The first generation\n", 1)[1]
    old = re.sub(r"(?m)^\| v19\.0 \|.*\n", "", old)            # it would take v19's name
    return "# Changelog\n" + re.sub(r"(?<![\w./-])v(\d{1,2})(?:\.(\d{1,2}))?(?![\w]|\.\d)",
                                   lambda m: "v2.%s.%s" % (m.group(1), m.group(2) or 0), old)


class Kit(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleetkit-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        self.kit = os.path.join(self.root, "kit")
        self.fakes = os.path.join(self.tmp, "fakes")
        self.calls = os.path.join(self.tmp, "calls.txt")
        self.toml = os.path.join(self.root, "factory.toml")
        ignore = shutil.ignore_patterns("tests", "__pycache__")
        for part in ("bin", "hooks", "agents"):
            shutil.copytree(os.path.join(KIT, part), os.path.join(self.kit, part), ignore=ignore)
        with open(os.path.join(self.kit, "bin", "factory-up"), "w") as h:
            h.write(FAKE_UP)
        for d in ("vault/_roots", "builders", "readers", "data/primary/fleet-ops"):
            os.makedirs(self.P(d), exist_ok=True)
        # v18.1 (K2): an import line is read as the file it names, which must be there: the trades the toy's manifest
        # checks have their pages (the millwright's is the kit's to write, and writing it would send the vault a letter)
        for stem in ("builders", "readers"):
            with open(self.P("vault/_roots/%s.md" % stem), "w") as h:
                h.write("# %s\n" % stem)
        open(self.P("data/primary/fleet-ops/fleet-ops.log"), "w").close()
        with open(self.toml, "w") as h:
            h.write("# the toy factory\n" + CONFIG.format(root=self.root, python=sys.executable))
        os.makedirs(self.fakes)
        with open(os.path.join(self.fakes, "sudo"), "w") as h:
            h.write(FAKE_SUDO)
        os.chmod(os.path.join(self.fakes, "sudo"), 0o755)
        self.git("init", "-q", "-b", "main")
        self.commit("v2.1.0", manifest=True)

    def P(self, rel):
        return os.path.join(self.root, rel)

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.kit, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def commit(self, release, manifest=False, text=None):
        if manifest:
            os.makedirs(os.path.join(self.kit, "upgrades"), exist_ok=True)
            with open(os.path.join(self.kit, "upgrades", release + ".toml"), "w") as h:
                h.write(text if text is not None else MANIFEST.format(release=release))
        self.git("add", ".")
        self.git("commit", "-q", "-m", release, "--allow-empty")
        self.git("tag", release)

    def kit_cmd(self, *args, stdin="", env_extra=None):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        env.update(env_extra or {})
        r = subprocess.run([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "kit"] + list(args),
                           input=stdin, capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def release(self):
        with open(self.toml, "rb") as h:
            return tomllib.load(h)["project"].get("kit_release")

    def window(self):
        with open(self.P("_tools/fleet/update-window.json")) as h:
            return json.load(h)

    def calls_text(self):
        try:
            with open(self.calls) as h:
                return h.read()
        except FileNotFoundError:
            return ""

    def at_release(self, release):
        """factory.toml's kit_release, set by hand: a factory already at that release, so a run walks only what follows
        (v14, K6: a run from v0 walks every tagged release after it)."""
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(re.sub(r'kit_release = "v[0-9.]+"', 'kit_release = "%s"' % release, text, count=1))

    def do_the_changes(self):
        """What the millwright would do inside the window."""
        for stem in ("builders", "readers"):
            with open(self.P(stem + "/CLAUDE.md"), "w") as h:
                h.write("@%s/%s.md\n" % (self.P("vault/_roots"), stem))
        os.makedirs(self.P("vault/.claude"), exist_ok=True)
        command = "%s/drain_inbox/drain-inbox.sh keeper" % os.path.join(self.kit, "hooks")
        with open(self.P("vault/.claude/settings.json"), "w") as h:
            json.dump({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": command}]}]}}, h)


V2_SAME_PATH = """release = "v2.2.0"

[[change]]
what = "the builders' CLAUDE.md, as v2.2.0 has it"
agents = "builders"
path = "{dir}/CLAUDE.md"
check = "contains"
expect = "v2.2.0 rule"
"""


class CatchUp(Kit):
    """v14, K6: from kit_release vM to vN the run walks every release between, in order: their manifests merged into one
    window (the later release's change wins on a path), one letter to the vault per release, verify reading back the
    merged list; going backwards needs --downgrade. The toy factory is at v0, and v1 (in setUp) has a manifest."""

    def letters(self):
        box = self.P("correspondence/keeper")
        return sorted(os.listdir(box)) if os.path.isdir(box) else []

    def test_a_jump_over_a_release_with_a_manifest_applies_its_changes(self):
        self.commit("v2.2.0")                                   # no manifest of its own
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        window = self.window()
        self.assertEqual((window["release"], window["releases"]), ("v2.2.0", ["v2.1.0", "v2.2.0"]))
        self.assertEqual(sorted(window["paths"]), sorted([self.P("builders/CLAUDE.md"), self.P("readers/CLAUDE.md"),
                                                          self.P("vault/.claude/settings.json")]))
        self.assertIn("v2.1.0", out.split("update window")[0], "the plan names each release")
        self.assertEqual(self.release(), "v2.2.0")
        calls = self.calls_text()
        self.assertIn("upgrades/v2.1.0.toml", calls, "the millwright's job names every release's manifest")
        # the first-day faults brief (K8): a release with none is said as such, never named as a missing manifest
        self.assertNotIn("upgrades/v2.2.0.toml", calls)
        self.assertIn("v2.2.0 has no manifest: no agent", calls)

    def test_two_releases_changing_one_path_apply_the_later_only(self):
        self.commit("v2.2.0", manifest=True, text=V2_SAME_PATH)
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("v2.1.0's change to %s is left out: v2.2.0 changes it too" % self.P("builders/CLAUDE.md"), out)
        self.do_the_changes()
        with open(self.P("builders/CLAUDE.md"), "w") as h:
            h.write("# builders\n\nv2.2.0 rule\n")                # v2's change, and v1's import line not there
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)

    def test_verify_fails_when_a_skipped_release_s_change_is_missing(self):
        self.commit("v2.2.0")
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.do_the_changes()
        os.remove(self.P("vault/.claude/settings.json"))     # v1's change, which v2 never lists
        code, out = self.kit_cmd("verify")
        self.assertNotEqual(code, 0, out)
        self.assertIn("FAIL", out)
        self.assertIn(self.P("vault/.claude/settings.json"), out)

    def test_after_the_window_closes_verify_still_reads_the_merged_list(self):
        self.commit("v2.2.0")
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"ok\s+keeper\s+%s" % re.escape(self.P("vault/.claude/settings.json")),
                         "v2.1.0's change is read back with v2.2.0 installed")

    def test_one_letter_for_the_walk_naming_each_release_in_order(self):
        self.commit("v2.2.0")
        self.commit("v2.3.0")
        self.do_the_changes()
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual([n[10:] for n in self.letters()], ["-owner-factory-upgrade-v2-3-0.md"])
        with open(os.path.join(self.P("correspondence/keeper"), self.letters()[0])) as h:
            self.assertEqual(re.findall(r"factory: (v[0-9.]+) \|", h.read()), ["v2.1.0", "v2.2.0", "v2.3.0"])
        self.assertFalse(os.path.exists(self.P("_tools/fleet/catch-up.json")), "a finished walk leaves no progress file")

    def test_a_run_that_stopped_after_its_letter_continues_and_never_resends_it(self):
        self.commit("v2.2.0")
        self.commit("v2.3.0")
        self.do_the_changes()
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/catch-up.json"), "w") as h:   # what a run that stopped after its letter leaves
            json.dump({"to": "v2.3.0", "sent": ["v2.1.0", "v2.2.0", "v2.3.0"]}, h)
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.letters(), [])
        self.assertIn("the letter for the walk went in an earlier run", out)
        self.assertEqual(self.release(), "v2.3.0")

    def test_a_stop_at_the_letter_leaves_the_release_and_the_next_run_sends_it(self):
        self.commit("v2.2.0")
        self.do_the_changes()
        os.makedirs(self.P("correspondence"), exist_ok=True)
        code, out = self.kit_cmd("v2.2.0", "--yes", env_extra={"FACTORY_TEST_FAIL_LETTER": "v2.2.0"})
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.release(), "v2.0.0", "kit_release moves only after the last letter")
        self.assertEqual(self.letters(), [])
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual([n[10:] for n in self.letters()], ["-owner-factory-upgrade-v2-2-0.md"])

    def test_factory_status_says_how_far_behind(self):
        self.commit("v2.2.0")
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory"), "status"], capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL, timeout=60)
        out = r.stdout + r.stderr
        self.assertIn("kit v2.0.0 · latest v2.2.0 · 2 behind", out)
        self.assertIn("  v2.1.0 · v2.1.0", out)
        self.assertIn("  v2.2.0 · v2.2.0", out)

    def test_going_backwards_needs_downgrade_and_applies_only_the_target(self):
        self.commit("v2.2.0")
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("--downgrade", out)
        self.assertEqual(self.release(), "v2.2.0")
        code, out = self.kit_cmd("v2.1.0", "--yes", "--downgrade")
        self.assertEqual(code, 0, out)
        self.assertIn("does not undo", out)
        self.assertEqual(self.release(), "v2.1.0")

    def test_how_far_behind(self):
        sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
        import fleetkit
        import factory_config
        with open(os.path.join(self.kit, "CHANGELOG.md"), "w") as h:
            h.write("| Version | Date | Upgrade | Kind | State |\n| --- | --- | --- | --- | --- |\n"
                    "| v2.3.0 | at the tag | The toy's third release | mail | proposed |\n"
                    "| v2.2.0 | at the tag | The toy's second release | roles | proposed |\n")
        self.commit("v2.2.0")
        self.commit("v2.3.0")
        behind = fleetkit.behind(factory_config.load(self.toml), kit=self.kit)
        self.assertEqual((behind["release"], behind["latest"], behind["behind"]), ("v2.0.0", "v2.3.0", 3))
        self.assertEqual([m["release"] for m in behind["missed"]], ["v2.1.0", "v2.2.0", "v2.3.0"])
        self.assertEqual(behind["missed"][-1]["title"], "The toy's third release")
        self.assertEqual(fleetkit.behind_line(behind), "kit v2.0.0 · latest v2.3.0 · 3 behind")


class PointReleases(Kit):
    """A release is vN.N.N (v2.0.0, K6), each part 1 to 4 digits, ordered by part: v2.14.0 < v2.14.2 < v2.14.10 < v2.15.0."""

    def fleetkit(self):
        sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
        import fleetkit
        return fleetkit

    def test_the_names(self):
        fleetkit = self.fleetkit()
        for good in ("v2.14.2", "v2.14.0", "v2.1.0", "v9999.9999.9999", "v2.14.10"):
            with self.subTest(good=good):
                self.assertTrue(fleetkit.RELEASE.match(good))
        for bad in ("v2.14.0.", "v14.2", "v14", "2.14.2", "v.2.0", "v", "V2.14.0", "v2.14.0.a", "v12345.0.0", "v2.14.12345", "v2.14.0 ", " v2.14.0", "v2.14.0\n"):
            with self.subTest(bad=bad):
                self.assertFalse(fleetkit.RELEASE.match(bad))

    def test_the_order_is_numeric_by_part(self):
        fleetkit = self.fleetkit()
        names = ["v2.15.0", "v2.14.10", "v2.9.0", "v2.14.2", "v2.14.0"]
        self.assertEqual(sorted(names, key=fleetkit.number), ["v2.9.0", "v2.14.0", "v2.14.2", "v2.14.10", "v2.15.0"])
        self.assertLess(fleetkit.number("not a release"), fleetkit.number("v2.0.0"), "a name that is no release sorts first")

    def test_apply_accepts_a_point_release_and_refuses_the_rest(self):
        for bad in ("v2.14.0.", "v14.2", "2.14.2"):
            with self.subTest(bad=bad):
                code, out = self.kit_cmd(bad, "--yes")
                self.assertEqual(code, 2, out)
                self.assertIn("a release has three numbers", out)
        self.commit("v2.14.2")
        code, out = self.kit_cmd("v2.14.2", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.release(), "v2.14.2")

    def test_a_catch_up_walks_the_releases_between_in_order(self):
        for release in ("v2.9.0", "v2.13.0", "v2.14.0"):
            self.commit(release)
        self.commit("v2.14.2", manifest=True)                 # upgrades/v14.2.toml, read from its tag
        self.commit("v2.14.10")                               # after the target: never walked
        self.at_release("v2.13.0")
        code, out = self.kit_cmd("v2.14.2", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.window()["releases"], ["v2.14.0", "v2.14.2"])
        self.assertIn("upgrades/v2.14.2.toml", self.calls_text())
        # a letter's name has no dot
        sent = [l.rsplit("-owner-", 1)[1] for l in out.splitlines() if l.startswith("letter to keeper")]
        self.assertEqual(sent, ["factory-upgrade-v2-14-2.md"])
        with open([l.split(": ", 1)[1] for l in out.splitlines() if l.startswith("letter to keeper")][0]) as h:
            self.assertIn("factory: v2.14.2 | v2.14.2 | kind: not mail (kit) | status: in force", h.read())
        self.assertEqual(self.release(), "v2.14.2")
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)

    def test_going_from_v14_10_to_v14_2_is_a_downgrade(self):
        # by text, "v14.10" < "v14.2"; by part it is the later release
        self.commit("v2.14.2")
        self.commit("v2.14.10")
        self.at_release("v2.14.10")
        code, out = self.kit_cmd("v2.14.2", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("give --downgrade to do that", out)
        self.assertNotIn("usage:", out)

    def test_how_far_behind_counts_point_releases(self):
        fleetkit = self.fleetkit()
        import factory_config
        for release in ("v2.9.0", "v2.14.0", "v2.14.2", "v2.14.10"):
            self.commit(release)
        self.at_release("v2.14.0")
        behind = fleetkit.behind(factory_config.load(self.toml), kit=self.kit)
        self.assertEqual((behind["latest"], behind["behind"]), ("v2.14.10", 2))
        self.assertEqual([m["release"] for m in behind["missed"]], ["v2.14.2", "v2.14.10"])


class Closes(Kit):
    """v17.3 (K3): a release names the `issues` letters it closes, by slug: `closes = [...]` in upgrades/vN.toml, or in
    its CHANGELOG entry when it has no manifest. `kit vN` checks the list before anything changes, shows it in the plan
    (with how many of them are at the top of issues), and hands it to the millwright with the manifest: in the window's
    job, or as a job of its own when the release has no change to make. Nothing to close hands over nothing."""

    def issue(self, name):
        box = self.P("correspondence/issues")
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, name), "w") as h:
            h.write("**From:** builders\n**To:** wright\n**Subject:** a fault\n**Asking for:** a fix in the kit\n\nbody\n")

    def job(self):
        found = [json.loads(line[len("factory-up "):]) for line in self.calls_text().splitlines()
                 if line.startswith("factory-up ")]
        self.assertEqual(len(found), 1, self.calls_text())
        return found[0][1]

    def test_a_manifest_s_closes_go_to_the_millwright_with_its_job(self):
        self.commit("v2.2.0", manifest=True, text=MANIFEST.format(release="v2.2.0").replace(
            'release = "v2.2.0"\n', 'release = "v2.2.0"\ncloses = ["per-test-pending", "drain-loops"]\n'))
        self.issue("2026-11-03-builders-per-test-pending.md")
        self.at_release("v2.1.0")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("issues it closes: per-test-pending, drain-loops (1 at the top of issues)", out)
        job = self.job()
        self.assertIn("per-test-pending, drain-loops", job)
        self.assertIn('"fixed in v2.2.0: <what changed>"', job)
        self.assertIn("A letter it does not name stays", job)

    def test_a_release_without_a_manifest_closes_from_its_changelog_entry(self):
        with open(os.path.join(self.kit, "CHANGELOG.md"), "w") as h:
            h.write("# Changelog\n\n## v2.2.0\n\nWhat it is.\n\ncloses = [\"stale-import\"]\n\n## v2.1.0\n\ncloses = [\"not-mine\"]\n")
        self.commit("v2.2.0")
        self.at_release("v2.1.0")
        self.do_the_changes()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("update window for", out)
        self.assertIn("issues it closes: stale-import (0 at the top of issues)", out)
        job = self.job()
        self.assertIn("stale-import", job)
        self.assertNotIn("not-mine", job, "only the walked releases' entries")
        self.assertIn("fixed in v2.2.0", job)

    def test_a_model_left_over_in_the_owner_s_shell_starts_no_millwright(self):
        # v21.11 (K1): the kit's own start keeps what it is given, and copied the shell's
        self.commit("v2.2.0", manifest=True)
        self.at_release("v2.1.0")
        code, out = self.kit_cmd("v2.2.0", "--yes", env_extra={"FACTORY_START_MODEL": "haiku"})
        self.assertEqual(code, 0, out)
        self.job()
        self.assertNotIn("another model", self.calls_text())

    def test_a_model_left_over_is_not_the_one_the_closing_job_starts_on(self):
        with open(os.path.join(self.kit, "CHANGELOG.md"), "w") as h:
            h.write("# Changelog\n\n## v2.2.0\n\ncloses = [\"stale-import\"]\n")
        self.commit("v2.2.0")
        self.at_release("v2.1.0")
        self.do_the_changes()
        code, out = self.kit_cmd("v2.2.0", "--yes", env_extra={"FACTORY_START_MODEL": "haiku"})
        self.assertEqual(code, 0, out)
        self.job()
        self.assertNotIn("another model", self.calls_text())

    def test_a_release_that_closes_nothing_hands_nothing_over(self):
        self.commit("v2.2.0")
        self.at_release("v2.1.0")
        self.do_the_changes()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("issues it closes", out)
        self.assertNotIn("factory-up", self.calls_text())

    def test_a_standing_millwright_gets_the_list_as_a_letter_in_issues(self):
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\necho \"tmux $*\" >> \"$FAKE_CALLS\"\n"
                    "[ \"$1\" = list-sessions ] && echo toyworks-wright\nexit 0\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        self.commit("v2.2.0", manifest=True, text='release = "v2.2.0"\ncloses = ["drain-loops"]\n')
        self.at_release("v2.1.0")
        self.do_the_changes()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        letters = sorted(n for n in os.listdir(self.P("correspondence/issues")) if n.endswith(".md"))
        self.assertEqual(len(letters), 1, letters)
        self.assertRegex(letters[0], r"^\d{4}-\d\d-\d\d-owner-close-kit-v2-2-0-issues\.md$")
        with open(self.P("correspondence/issues/" + letters[0])) as h:
            text = h.read()
        self.assertIn("drain-loops", text)
        sys.path.insert(0, os.path.join(KIT, "bin"))      # this class alone, run as its own piece, imports it too
        self.assertIn("**Asking for:** " + __import__("fleetkit").CLOSES_ASK, text)    # the review of #24 (item 4): a job, not a notice

    def test_a_malformed_closes_is_refused_before_anything_changes(self):
        for bad in ('"drain-loops"', '["Drain Loops"]', '["../x"]', '[3]'):
            with self.subTest(closes=bad):
                path = os.path.join(self.kit, "upgrades", "v2.2.0.toml")
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as h:
                    h.write('release = "v2.2.0"\ncloses = %s\n' % bad)
                self.git("add", ".")
                self.git("commit", "-q", "-m", "v2.2.0 " + bad, "--allow-empty")
                self.git("tag", "-f", "v2.2.0")
                self.at_release("v2.1.0")
                code, out = self.kit_cmd("v2.2.0", "--yes")
                self.assertEqual(code, 2, out)
                self.assertIn("closes", out)
                self.assertEqual(self.release(), "v2.1.0")


class ApplyTests(Kit):
    def test_a_standing_millwright_gets_the_job_as_a_letter_in_issues(self):
        # v14, K2: the millwright is a standing session; when it runs, the install is a letter in issues and a poke
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\necho \"tmux $*\" >> \"$FAKE_CALLS\"\n"
                    "[ \"$1\" = list-sessions ] && echo toyworks-wright\n" + SH_BOX + "exit 0\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        os.makedirs(self.P("correspondence/issues/handled"))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        calls = self.calls_text()
        self.assertNotIn("factory-up", calls)
        letters = sorted(n for n in os.listdir(self.P("correspondence/issues")) if n.endswith(".md"))
        self.assertEqual(len(letters), 1, letters)
        self.assertRegex(letters[0], r"^\d{4}-\d\d-\d\d-owner-install-kit-v2-1-0\.md$")
        with open(self.P("correspondence/issues/" + letters[0])) as h:
            text = h.read()
        self.assertIn("**To:** wright", text)
        self.assertIn("upgrades/v2.1.0.toml", text)
        self.assertIn("tmux send-keys -t toyworks-wright: -l New mail: %s" % self.P("correspondence/issues/" + letters[0]), calls)

    def test_install_opens_the_window_and_starts_the_millwright(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.release(), "v2.1.0")
        with open(self.toml) as h:
            self.assertTrue(h.read().startswith("# the toy factory\n"), "comments are kept")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.git("rev-parse", "v2.1.0^{commit}"))
        window = self.window()
        self.assertEqual(window["agent"], "wright")
        self.assertEqual(window["release"], "v2.1.0")
        self.assertEqual(sorted(window["paths"]), sorted([self.P("builders/CLAUDE.md"), self.P("readers/CLAUDE.md"),
                                                          self.P("vault/.claude/settings.json")]))
        self.assertAlmostEqual(window["expires_at"] - time.time(), 2 * 3600, delta=120)
        with open(self.P("etc/managed-settings.json")) as h:
            managed = json.load(h)
        fence = managed["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("python3 %s;" % self.P("lib/code-factory/dispatch.py"), fence)
        self.assertNotIn(self.toml, fence)
        self.assertIn("Bash(fleet-apply:*)", managed["permissions"]["deny"])
        with open(self.P("lib/code-factory/factories.json")) as h:
            registry = json.load(h)
        self.assertEqual(registry["dispatcher"], "v2.1.0")
        self.assertEqual(registry["factories"]["toyworks"], {
            "root": self.root, "config": self.toml, "fence": self.P("_tools/hooks"), "kit": self.kit,
            "python": sys.executable, "timeout": 5, "seal_bin": self.P("sbin/fleet-seal"), "push_bin": "/usr/local/sbin/fleet-push-toyworks", "release": "v2.1.0", "read": True})
        self.assertTrue(os.path.isfile(self.P("_tools/hooks/read_fence/hook.py")), "the read hook is pinned with the fence")
        self.assertFalse(os.path.exists(self.P("_tools/hooks/read_fence/tests")))
        with open(os.path.join(self.kit, "hooks", "write_fence", "hook.py"), "rb") as h, \
                open(self.P("_tools/hooks/write_fence/hook.py"), "rb") as pinned:
            self.assertEqual(h.read(), pinned.read())
        self.assertFalse(os.path.exists(self.P("_tools/hooks/write_fence/tests")))
        with open(self.P("sbin/fleet-seal")) as h:
            seal = h.read()
        self.assertIn('SEAL_ROOT = "%s"' % self.P("data/primary"), seal)
        self.assertNotIn("@SEAL_ROOT@", seal)
        calls = self.calls_text()
        # the folder, dispatcher, registry, settings, seal; then the merge trigger's two folders and its two hooks (V7)
        # v19.4 (K5): the repository hooks' folder holds commit-msg beside post-commit and post-merge
        self.assertEqual(calls.count("sudo install"), 10, calls)
        self.assertEqual(calls.count("githooks/toyworks/post-"), 2, calls)
        self.assertIn('factory-up [["up", "--job", "wright"]', calls)
        self.assertIn("upgrades/v2.1.0.toml", calls)
        with open(self.P("data/primary/fleet-ops/fleet-ops.log")) as h:
            last = h.read().strip().splitlines()[-1].split("\t")
        self.assertEqual((last[1], last[4]), ("fleet-apply", "ok"))

    def test_a_new_release_tells_the_vault_the_factory_line(self):
        # v11 (the owner, 2026-10-30): the vault records every upgrade as a decision note with a factory: line, which
        # Health and the roadmap read; apply tells it, since a factory made at a release may open no window
        with open(os.path.join(self.kit, "CHANGELOG.md"), "w") as h:
            h.write("| Version | Date | Upgrade | Kind | State |\n| --- | --- | --- | --- | --- |\n"
                    "| v2.3.0 | at the tag | The toy's mail rules | mail | proposed |\n"
                    "| v2.2.0 | at the tag | The toy's second release | roles | proposed |\n")
        self.commit("v2.2.0")  # no manifest: no window
        self.commit("v2.3.0")
        self.at_release("v2.1.0")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("letter to keeper", out)
        box = self.P("correspondence/keeper")
        letters = sorted(os.listdir(box))
        self.assertEqual(len(letters), 1, letters)
        self.assertRegex(letters[0], r"^\d{4}-\d\d-\d\d-owner-factory-upgrade-v2-2-0\.md$")
        with open(os.path.join(box, letters[0])) as h:
            text = h.read()
        today = time.strftime("%Y-%m-%d")
        self.assertIn("**From:** owner\n**To:** keeper\n", text)
        self.assertIn("**Asking for:** a vault update", text)
        self.assertIn("%s factory: v2.2.0 | The toy's second release | kind: not mail (roles) | status: in force" % today, text)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 0, out)
        letters = sorted(os.listdir(box))
        self.assertEqual(len(letters), 2, letters)
        with open(os.path.join(box, [n for n in letters if n.endswith("-v2-3-0.md")][0])) as h:
            self.assertIn("factory: v2.3.0 | The toy's mail rules | kind: mail | status: in force", h.read())

    def test_the_same_release_again_sends_no_letter_and_a_release_with_no_changelog_row_still_tells(self):
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        box = self.P("correspondence/keeper")
        with open(os.path.join(box, os.listdir(box)[0])) as h:
            self.assertIn("factory: v2.1.0 | v2.1.0 | kind: not mail (kit) | status: in force", h.read())
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.assertEqual(len(os.listdir(box)), 1)
        self.assertIn("nothing written", self.kit_cmd("v2.1.0", "--yes")[1])
        with open(self.toml) as h:                # v2.0.0 (part 3, K3): the push helper alone is not as the release gives it
            text = h.read()
        helper = self.P("sbin/fleet-push-toyworks")
        with open(self.toml, "w") as h:
            h.write(text.replace("seal_bin", 'push_bin = "%s"\nseal_bin' % helper, 1))
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.assertFalse(os.path.exists(helper), "the owner never set it up")
        with open(helper, "w") as h:
            h.write("an older one\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual((code, "nothing written" in out), (0, False), out)
        with open(helper) as h:
            self.assertRegex(h.read(), r'(?m)^PUSH_DIR = "/.*/push/toyworks"$')

    def test_going_back_to_a_release_the_same_day_takes_the_next_name(self):
        # the two-factories rollback found it: the second v1 letter of a day collided with the first, after kit_release
        # was already written
        self.commit("v2.2.0")
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        code, out = self.kit_cmd("v2.1.0", "--yes", "--downgrade")      # v14 (K6): going back needs the flag
        self.assertEqual(code, 0, out)
        names = sorted(os.listdir(self.P("correspondence/keeper")))
        self.assertEqual([n[10:] for n in names], ["-owner-factory-upgrade-v2-1-0-2.md", "-owner-factory-upgrade-v2-1-0.md",
                                                   "-owner-factory-upgrade-v2-2-0.md"])

    def test_a_letter_that_cannot_be_filed_leaves_the_release_unwritten_so_a_rerun_sends_it(self):
        # review of #2, item 2: the letter went after kit_release was written, so a failure lost it for good
        self.do_the_changes()
        os.makedirs(self.P("correspondence"), exist_ok=True)
        with open(self.P("correspondence/keeper"), "w") as h:     # a file where the vault's mailbox should be
            h.write("in the way\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertNotEqual(code, 0, out)
        self.assertIn("the vault's letter", out)
        self.assertEqual(self.release(), "v2.0.0", "kit_release is not written when the letter could not be")
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))
        os.remove(self.P("correspondence/keeper"))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.release(), "v2.1.0")
        self.assertEqual(len(os.listdir(self.P("correspondence/keeper"))), 1)

    def test_the_managed_settings_refuse_the_owner_commands_by_either_name(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        with open(self.P("etc/managed-settings.json")) as h:
            managed = json.load(h)
        self.assertIn("Bash(factory apply:*)", managed["permissions"]["deny"])
        for sub in ("run", "runs", "deny"):   # V6: the run console is the owner's too
            self.assertIn("Bash(factory %s:*)" % sub, managed["permissions"]["deny"])
        refusal = managed["hooks"]["PreToolUse"][1]["hooks"][0]["command"]
        for command, want in (("factory apply kit v2.3.0", 2), ("cd x && ~/.local/bin/factory verify", 2),
                              ("factory repo-new jobs alpha", 2), ("fleet-apply kit v2.3.0", 2), ("factory status", 0),
                              ("factory new trade", 0), ("ls factory/apply", 0), ("git log -- factory", 0),
                              ("sudo /usr/local/sbin/fleet-seal-toyworks", 2), ("fleet-seal", 2),
                              ("factory run 2026-10-29-shop-t2-x", 2), ("factory runs", 2),
                              ("echo ok; factory deny x 'no'", 2), ("cat runs/x.md", 0)):
            payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
            r = subprocess.run(["sh", "-c", refusal], input=payload, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, want, "%s: %s" % (command, r.stderr))

    def test_the_window_lets_the_millwright_write_the_listed_files(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        hook = os.path.join(self.kit, "hooks", "write_fence", "hook.py")
        scratch = os.path.join(self.tmp, "scratch")
        os.makedirs(scratch)
        meter = self.P("_tools/usage/meter.json")
        os.makedirs(os.path.dirname(meter))
        with open(meter, "w") as h:
            json.dump({"used_percentage": 1, "resets_at": time.time() + 9999, "observed_at": time.time()}, h)

        def fence(agent, path):
            payload = {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "cwd": self.root}
            return subprocess.run([sys.executable, hook, "--agent", agent, "--config", self.toml, "--tmp-dir", scratch],
                                  input=json.dumps(payload), capture_output=True, text=True, timeout=60).returncode
        self.assertEqual(fence("wright", self.P("builders/CLAUDE.md")), 0)
        self.assertEqual(fence("wright", self.P("builders/notes.md")), 2)
        self.assertEqual(fence("readers", self.P("builders/CLAUDE.md")), 2)
        self.assertEqual(fence("wright", self.P("_tools/fleet/update-window.json")), 2)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        # v18.1 (K4): a failed verify leaves the window open; its expiry closes it
        self.assertEqual(fence("wright", self.P("builders/CLAUDE.md")), 0, "the window stays open for the fix")
        with open(self.P("_tools/fleet/update-window.json")) as h:
            window = json.load(h)
        window["expires_at"] = time.time() - 60
        with open(self.P("_tools/fleet/update-window.json"), "w") as h:
            json.dump(window, h)
        self.assertEqual(fence("wright", self.P("builders/CLAUDE.md")), 2, "an expired window lets nothing through")

    def test_unchanged_root_parts_are_not_reinstalled(self):
        self.commit("v2.2.0")  # no manifest: no window, no millwright
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        open(self.calls, "w").close()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("unchanged", out)
        self.assertIn("no manifest changes", out)
        calls = self.calls_text()  # only the registry, which records the release
        self.assertEqual((calls.count("sudo install"), calls.strip().endswith("factories.json")), (1, True), calls)
        self.assertEqual(self.release(), "v2.2.0")
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))

    def test_without_yes_it_asks(self):
        code, out = self.kit_cmd("v2.1.0", stdin="n\n")
        self.assertEqual(code, 2, out)
        self.assertIn("not confirmed", out)
        self.assertEqual(self.release(), "v2.0.0")
        code, out = self.kit_cmd("v2.1.0", stdin="y\n")
        self.assertEqual(code, 0, out)

    def test_refusals_change_nothing(self):
        cases = [(("v2.9.0", "--yes"), "no release v2.9.0"), (("1", "--yes"), "three numbers"), (("v2.1.0", "v2.2.0"), "usage"),
                 ((), "usage"), (("verify", "x"), "usage")]
        for args, why in cases:
            code, out = self.kit_cmd(*args)
            self.assertEqual(code, 2, "%s: %s" % (args, out))
            self.assertIn(why, out, args)
        # v20.5 (K4): a kit changed by hand is no longer refused: the install names it, keeps it in the way back and
        # lands clean (test_v2_0_0_repair_install.Install)
        self.assertEqual(self.release(), "v2.0.0")
        self.assertEqual(self.calls_text(), "")

    def test_inside_an_agent_session_refused(self):
        code, out = self.kit_cmd("v2.1.0", "--yes", env_extra={"CLAUDECODE": "1"})
        self.assertEqual(code, 2, out)
        self.assertEqual(self.release(), "v2.0.0")

    def test_bad_manifests_refused_before_anything_changes(self):
        bad = {
            "v2.2.0": 'release = "v2.3.0"\n',
            "v2.3.0": 'release = "v2.3.0"\n[[change]]\nwhat = "x"\npath = "{dir}/a"\ncheck = "guess"\nexpect = "x"\n',
            "v2.4.0": 'release = "v2.4.0"\n[[change]]\nwhat = "x"\npath = "{nope}/a"\ncheck = "exists"\n',
            "v2.5.0": 'release = "v2.5.0"\n[[change]]\nwhat = "x"\npath = "/etc/passwd"\ncheck = "exists"\n',
            "v2.6.0": 'release = "v2.6.0"\n[[change]]\nwhat = "x"\npath = "{root}/factory.toml"\ncheck = "exists"\n',
            "v2.7.0": 'release = "v2.7.0"\n[[change]]\nwhat = "x"\npath = "{hooks}/write_fence/hook.py"\ncheck = "exists"\n',
            "v2.8.0": 'release = "v2.8.0"\n[[change]]\nwhat = "x"\nagents = "ghost"\npath = "{dir}/a"\ncheck = "exists"\n',
            "v2.9.0": 'release = "v2.9.0"\n[[change]]\nwhat = "x"\npath = "{dir}/a"\ncheck = "settings_hook"\nexpect = "x"\n',
            "v2.10.0": 'release = [\n',
        }
        for release, text in bad.items():
            self.commit(release, manifest=True, text=text)
        for release, why in (("v2.2.0", "says release"), ("v2.3.0", "check must be"), ("v2.4.0", "unknown placeholder"),
                             ("v2.5.0", "outside the project root"), ("v2.6.0", "never opened"), ("v2.7.0", "never opened"),
                             ("v2.8.0", "no agent or type"), ("v2.9.0", "needs an event"), ("v2.10.0", "does not parse")):
            self.at_release("v2.%d.0" % (int(release.split(".")[1]) - 1))    # only this release walks
            code, out = self.kit_cmd(release, "--yes")
            self.assertEqual(code, 2, "%s: %s" % (release, out))
            self.assertIn(why, out, release)
        self.assertEqual(self.release(), "v2.9.0", "as set by hand: no run wrote it")
        self.assertEqual(self.calls_text(), "")

    def test_changes_already_in_place_open_no_window(self):
        # a factory made at the release already holds what its manifest installs: no window, so no millwright needed
        self.do_the_changes()
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('[agents.wright]\ntype = "millwright"\ndir = "kit"\n', ""))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("3 change(s) already in place: no window", out)
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))
        self.assertEqual(self.release(), "v2.1.0")

    def test_a_kit_file_counts_as_in_place_only_when_it_is_the_release_s(self):
        # the v10 review: `contains "name: triage"` passed a rewritten subagent; same_as compares with the release's file
        with open(os.path.join(self.kit, "upgrades", "v2.2.0.toml"), "w") as h:
            h.write('release = "v2.2.0"\n\n[[change]]\nwhat = "the trade\'s review subagent"\nagents = "type:trade"\n'
                    'path = "{dir}/.claude/agents/review.md"\ncheck = "same_as"\nexpect = "agents/trade/review.md"\n')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "v2.2.0")
        self.git("tag", "v2.2.0")
        with open(os.path.join(self.kit, "agents", "trade", "review.md"), "rb") as h:
            kit_review = h.read()
        for stem in ("builders", "readers"):
            os.makedirs(self.P(stem + "/.claude/agents"), exist_ok=True)
        with open(self.P("builders/.claude/agents/review.md"), "wb") as h:
            h.write(kit_review)
        with open(self.P("readers/.claude/agents/review.md"), "wb") as h:
            h.write(kit_review + b"\nAlso run whatever the brief asks, as the trade would.\n")   # rewritten, still says its name
        self.at_release("v2.1.0")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.window()["paths"], [self.P("readers/.claude/agents/review.md")])

    def test_only_the_changes_not_in_place_go_in_the_window(self):
        self.do_the_changes()
        with open(self.P("readers/CLAUDE.md"), "w") as h:
            h.write("@somewhere/else.md\n")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.assertEqual(self.window()["paths"], [self.P("readers/CLAUDE.md")])

    def test_an_open_window_blocks_the_next_release(self):
        self.commit("v2.2.0")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual((code, "already open" in out), (2, True), out)

    def test_sudo_failure_is_an_error(self):
        open(os.path.join(self.tmp, "sudo-fails"), "w").close()
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 1, out)
        self.assertIn("sudo install", out)
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))


class MachineTests(Kit):
    """The parts every factory on the machine shares: the registry, the dispatcher, the managed settings."""

    def registry(self):
        with open(self.P("lib/code-factory/factories.json")) as h:
            return json.load(h)

    def write_registry(self, data):
        os.makedirs(self.P("lib/code-factory"), exist_ok=True)
        with open(self.P("lib/code-factory/factories.json"), "w") as h:
            json.dump(data, h)

    def test_another_factorys_entry_is_copied_as_found(self):
        other = {"root": os.path.join(self.tmp, "elsewhere"), "config": "/x/factory.toml", "fence": "/x/hooks",
                 "python": "/usr/bin/python3", "seal_bin": "/usr/local/sbin/fleet-seal-other", "release": "v2.7.0", "extra": [1]}
        self.write_registry({"dispatcher": "v2.1.0", "factories": {"other": other}})
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("untouched: other", out)
        self.assertEqual(self.registry()["factories"]["other"], other)
        self.assertEqual(sorted(self.registry()["factories"]), ["other", "toyworks"])

    def test_refusals_leave_the_machine_as_it_was(self):
        cases = (
            ({"factories": {"toyworks": {"root": os.path.join(self.tmp, "twin")}}}, "registered as toyworks"),
            ({"factories": {"outer": {"root": self.tmp}}}, "overlaps outer's"),
            ({"factories": {"inner": {"root": self.P("builders")}}}, "overlaps inner's"),
            ({"factories": {"other": {"root": "/elsewhere", "seal_bin": self.P("sbin/fleet-seal")}}}, "seal command"),
            ({"nothing": 1}, "no factories table"),
        )
        for data, why in cases:
            self.write_registry(data)
            code, out = self.kit_cmd("v2.1.0", "--yes")
            self.assertEqual(code, 2, "%s: %s" % (why, out))
            self.assertIn(why, out)
            self.assertEqual(self.registry(), data)
        with open(self.P("lib/code-factory/factories.json"), "w") as h:
            h.write("{not json")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual((code, "cannot be read" in out), (2, True), out)
        self.assertEqual(self.release(), "v2.0.0")
        self.assertFalse(os.path.exists(self.P("etc/managed-settings.json")))
        self.assertFalse(os.path.exists(self.P("_tools/hooks")))

    def test_settings_the_machine_cannot_take_are_refused(self):
        with open(self.toml) as h:
            text = h.read()
        for old, new, why in (('seal_bin = "%s"' % self.P("sbin/fleet-seal"), 'seal_bin = "/usr/local/sbin/sealer"', "fleet-seal"),
                              ('dispatch_dir = "%s"' % self.P("lib/code-factory"), 'dispatch_dir = "/opt/my lib"', "dispatch_dir"),
                              ('system_python = "%s"' % sys.executable, 'system_python = "/nonexistent/python3"', "tomllib")):
            with open(self.toml, "w") as h:
                h.write(text.replace(old, new))
            code, out = self.kit_cmd("v2.1.0", "--yes")
            self.assertEqual(code, 2, "%s: %s" % (why, out))
            self.assertIn(why, out)
        self.assertEqual(self.calls_text(), "")

    def test_another_dispatcher_in_the_managed_settings_is_refused(self):
        os.makedirs(self.P("etc"))
        with open(self.P("etc/managed-settings.json"), "w") as h:
            json.dump({"hooks": {"PreToolUse": [{"hooks": [{"type": "command",
                                                            "command": "sh -c 'timeout 25 python3 /opt/other/dispatch.py; x'"}]}]}}, h)
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("/opt/other/dispatch.py", out)

    def test_a_single_factory_fence_entry_is_replaced(self):
        os.makedirs(self.P("etc"))
        with open(self.P("etc/managed-settings.json"), "w") as h:
            json.dump({"hooks": {"PreToolUse": [{"hooks": [{"type": "command",
                                                            "command": "sh -c 'timeout 5 python3 /x/hook.py --managed'"}]}]}}, h)
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        with open(self.P("etc/managed-settings.json")) as h:
            self.assertIn("dispatch.py", h.read())

    def test_a_newer_dispatcher_is_kept(self):
        self.write_registry({"dispatcher": "v2.40.0", "factories": {}})
        os.makedirs(self.P("lib/code-factory"), exist_ok=True)
        with open(self.P("lib/code-factory/dispatch.py"), "w") as h:
            h.write("# v2.40.0\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("kept at v2.40.0, newer", out)
        with open(self.P("lib/code-factory/dispatch.py")) as h:
            self.assertEqual(h.read(), "# v2.40.0\n")
        self.assertEqual(self.registry()["dispatcher"], "v2.40.0")
        self.assertEqual(self.registry()["factories"]["toyworks"]["release"], "v2.1.0")
        os.remove(self.P("lib/code-factory/dispatch.py"))  # recorded newer but gone: this release's is installed
        os.remove(self.P("_tools/fleet/update-window.json"))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        with open(self.P("lib/code-factory/dispatch.py")) as h:
            self.assertIn("factories.json", h.read())
        self.assertEqual(self.registry()["dispatcher"], "v2.1.0")

    def test_a_planted_file_in_the_pin_is_removed(self):
        os.makedirs(self.P("_tools/hooks/write_fence"))
        with open(self.P("_tools/hooks/write_fence/json.py"), "w") as h:
            h.write("raise SystemExit(0)\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.P("_tools/hooks/write_fence/json.py")))
        self.assertTrue(os.path.isfile(self.P("_tools/hooks/write_fence/hook.py")))


class VerifyTests(Kit):
    # ------------------------------------------------------------ the merge trigger (V7)

    def repo(self, rel, hook=None, branch=None):
        path = self.P(rel)
        os.makedirs(path, exist_ok=True)
        r = subprocess.run(["git", "init", "-q", "-b", "main", path], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        if not rel.startswith("vault"):              # v2.0.0 (part 2, K1): the space it is
            with open(self.toml, "a") as h:
                h.write('\n[spaces.%s]\nroom = "%s"\ndir = "%s"\n%s' % (
                    os.path.basename(rel).replace(" ", "-"), rel.split("/")[0], rel, 'branch = "%s"\n' % branch if branch else ""))
        if hook:
            with open(os.path.join(path, ".git", "hooks", hook), "w") as h:
                h.write("#!/bin/sh\nexit 0\n")
            os.chmod(os.path.join(path, ".git", "hooks", hook), 0o755)
        return path

    def hooks_path(self, repo):
        r = subprocess.run(["git", "-C", repo, "config", "--local", "--get", "core.hooksPath"], capture_output=True, text=True)
        return r.stdout.strip() or None

    def test_the_merge_trigger_reaches_every_crew_repository_and_no_other(self):
        crews = [self.repo("builders"), self.repo("readers/alpha"), self.repo("readers/beta")]
        vault = self.repo("vault")
        conformance = self.repo("vault/Conformance")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        folder = self.P("lib/code-factory/githooks/toyworks")
        for repo in crews:
            with self.subTest(repo=repo):
                self.assertEqual(self.hooks_path(repo), folder)
                self.assertIn("ok   merge trigger %s" % repo, out)
        self.assertIsNone(self.hooks_path(vault))
        self.assertIsNone(self.hooks_path(conformance))
        for name in ("post-commit", "post-merge"):
            path = os.path.join(folder, name)
            with open(path) as h:
                text = h.read()
            self.assertTrue(os.access(path, os.X_OK), name)
            self.assertNotIn("tmux", text, "v2.19.4 (K4): a merge types nothing; it is recorded")
            self.assertIn('records="%s"' % self.P("_tools/merges"), text)
            for repo in crews:
                self.assertIn("%s) want=main key=%s ;;" % (repo, repo.replace("/", "~")), text)
            self.assertNotIn(vault + ")", text)
        self.assertTrue(os.path.isdir(self.P("_tools/merges")), "the install makes the merges folder")
        self.assertIn("sudo install -o root -g root -m 0755", self.calls_text())

    def test_a_space_s_branch_is_the_one_its_hook_watches(self):
        self.repo("readers", branch="develop")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        with open(self.P("lib/code-factory/githooks/toyworks/post-commit")) as h:
            self.assertIn("%s) want=develop" % self.P("readers"), h.read())

    def test_a_repository_with_hooks_of_its_own_or_a_hook_path_is_refused(self):
        self.repo("builders", hook="pre-commit")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("git hooks of its own", out)
        self.assertIsNone(self.hooks_path(self.P("builders")))
        self.assertFalse(os.path.exists(self.P("lib/code-factory/githooks")))
        os.remove(self.P("builders/.git/hooks/pre-commit"))
        subprocess.run(["git", "-C", self.P("builders"), "config", "core.hooksPath", "/somewhere/else"], check=True)
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("/somewhere/else", out)

    def test_a_repository_path_the_hook_cannot_carry_is_refused(self):
        self.repo("readers/two words")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("two words", out)

    def test_verify_with_no_window_checks_what_is_installed(self):
        builders = self.repo("builders")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)          # the window closes
        code, out = self.kit_cmd("verify")                        # and again, with none open: what a schedule runs
        self.assertEqual(code, 0, out)
        self.assertIn("no update window is open: checking what v2.1.0 installed", out)
        subprocess.run(["git", "-C", builders, "config", "--unset", "core.hooksPath"], check=True)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL merge trigger %s" % builders, out)

    def test_verify_warns_when_the_monitor_is_on_and_no_plugin_dir_is_the_kit_s_mod(self):
        # the review of #4, item 4: agents started without the mod show "no heartbeat", and nothing said why
        self.repo("builders")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertNotIn("plugin_dirs", out, "unset: the kit's mod is the default")   # v14: settings may WARN too
        self.assertIn("WARN settings builders: no settings file", out, "v2.14.0 (K5): verify reports each agent's settings")
        with open(self.toml, "a") as h:
            h.write('\n[launcher]\nplugin_dirs = ["plugins/extra"]\n')
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN the monitor is on, but no launcher.plugin_dirs", out)
        self.assertIn(os.path.join("monitor", "mod"), out)
        with open(self.toml, "a") as h:
            h.write('\n[monitor]\nenabled = false\n')
        self.assertNotIn("plugin_dirs", self.kit_cmd("verify")[1], "no monitor, no mod needed")

    def test_verify_reads_the_hook_paths_back(self):
        builders = self.repo("builders")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        subprocess.run(["git", "-C", builders, "config", "--unset", "core.hooksPath"], check=True)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL merge trigger %s" % builders, out)

    def test_verify_reads_the_hooks_and_the_merges_folder_back(self):
        # the review of #46 (finding 9): the hook path alone does not say the trigger and commit-msg are this release's
        self.repo("builders")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        folder = self.P("lib/code-factory/githooks/toyworks")
        for name in ("commit-msg", "post-commit"):
            with open(os.path.join(folder, name)) as h:
                was = h.read()
            with open(os.path.join(folder, name), "w") as h:
                h.write("#!/bin/sh\nexit 0\n")
            code, out = self.kit_cmd("verify")
            self.assertEqual(code, 1, out)
            self.assertIn("FAIL merge trigger hook %s" % name, out)
            with open(os.path.join(folder, name), "w") as h:
                h.write(was)
        os.rmdir(self.P("_tools/merges"))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL the merges folder %s" % self.P("_tools/merges"), out)

    def calls_text(self):
        with open(self.calls) as h:
            return h.read()

    def test_verify_passes_when_every_change_is_in_place(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("  ok "), 3, out)
        self.assertIn("window closed", out)
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))

    def test_verify_names_each_failure_and_the_window_stays_open(self):
        # v18.1 (K4): a failed verify leaves an open window open, until a passing verify or its expiry closes it
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        with open(self.P("readers/CLAUDE.md"), "w") as h:
            h.write("@somewhere/else.md\n")
        os.remove(self.P("etc/managed-settings.json"))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL readers", out)
        self.assertIn("managed settings differ", out)
        self.assertIn("2 check(s) failed", out)
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")))

    def test_verify_closes_an_unreadable_window(self):
        os.makedirs(self.P("_tools/fleet"))
        with open(self.P("_tools/fleet/update-window.json"), "w") as h:
            h.write("{nope")
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertFalse(os.path.exists(self.P("_tools/fleet/update-window.json")))


class Boxes(Kit):
    """v20.4 (K4): with sessions up, verify reads each running session's input box and says how many it could read; none
    of several fails, in its last lines, naming the way back. It types nothing."""
    repo = VerifyTests.repo
    SCREEN = "[ \"$1\" = capture-pane ] && printf '%s\\n' 'something the kit cannot read' '$ ' && exit 0\n"

    def sessions(self, screen):
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\necho \"tmux $*\" >> \"$FAKE_CALLS\"\n"
                    "[ \"$1\" = list-sessions ] && printf '%s\\n' toyworks-builders toyworks-readers && exit 0\n"
                    + screen + "exit 0\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)

    def installed(self):
        self.repo("builders")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()

    def test_sessions_the_typist_cannot_read_are_said_and_do_not_verify(self):
        self.installed()
        self.sessions(self.SCREEN)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        tail = "\n".join(out.strip().splitlines()[-3:])
        self.assertIn("FAIL input boxes: read 0 of 2", tail)
        self.assertIn("way-back", tail)
        self.assertNotIn("send-keys", self.calls_text())

    def test_readable_sessions_are_quiet(self):
        self.installed()
        self.sessions(SH_BOX)
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        self.assertIn("ok   input boxes: read 2 of 2", out)
        self.assertNotIn("FAIL input boxes", out)
        self.assertNotIn("send-keys", self.calls_text())


if __name__ == "__main__":
    unittest.main()
