#!/usr/bin/env python3
"""V20 (K5): a way back. An install that stops part way, at any step, leaves the factory as it was or says what was
done and the one command that undoes it; that command puts it back, and the factory restored installs again from its
old release. The point is kept until `factory verify` has passed and the owner takes it away; a new release is refused
while a point from another is kept; the restore refuses while an agent's session runs.

On the mid-flight shape (catchup.Running, on v18), the install of v20 is killed after each step of its walk.

    python3 -m unittest discover -s bin/tests -p 'test_v20_wayback.py'
"""
import json
import os
import re
import subprocess
import sys
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v20_install import Install  # noqa: E402

STEPS = ["point", "checkout", "pin", "root", "settings", "letter v2.20.0", "place", "convert", "finish",
         "planner folder", "planner", "merges", "pace", "release", "pages", "applied", "window"]

# the restore's root-owned parts: install from a file or stdin, and rm
FAKE_SUDO = """#!/usr/bin/python3
import os, shutil, sys
open(os.environ["FAKE_CALLS"], "a").write("sudo " + " ".join(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if os.path.exists(os.environ["FAKE_SUDO_FAIL"]):
    sys.exit(1)
if args[0] == "rm":
    for p in args[args.index("--") + 1:]:
        if os.path.isdir(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    sys.exit(0)
assert args[0] == "install" and args[args.index("-m") + 1] in ("0644", "0755"), args
if "-d" in args:
    os.makedirs(args[-1], exist_ok=True)
    sys.exit(0)
os.makedirs(os.path.dirname(args[-1]), exist_ok=True)
if args[-2] == "/dev/stdin":                   # a pipe: read it, as install does
    open(args[-1], "w").write(sys.stdin.read())
else:
    shutil.copyfile(args[-2], args[-1])
os.chmod(args[-1], int(args[args.index("-m") + 1], 8))
"""


class Base(Install):

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.fakes, "sudo"), "w") as h:
            h.write(FAKE_SUDO)
        self.run_log = self.P("data/primary/fleet-ops")

    def state(self):
        """The factory as the owner would compare it: every file under its root but the kit's checkout, git's own
        folders, the run log (each run is logged) and the letters a way back kept outside the mailboxes (the
        second review of #48: never deleted); each crew repository's hook path; the kit's commit."""
        files = {}
        for d, dirs, names in os.walk(self.root):
            dirs[:] = [x for x in dirs if os.path.join(d, x) not in (self.kit, self.run_log)
                       and x not in (".git", "__pycache__")
                       and not (d == self.root and x.startswith("way-back-letters-"))]   # the letters kept, not mail
            for n in names:
                p = os.path.join(d, n)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                with open(p, "rb") as h:
                    files[os.path.relpath(p, self.root)] = h.read()
        hooks = {r: subprocess.run(["git", "-C", r, "config", "core.hooksPath"], capture_output=True,
                                   text=True).stdout.strip() for r in self.repos}
        head = subprocess.run(["git", "-C", self.kit, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        return files, hooks, head.strip()

    def differ(self, a, b):
        fa, fb = a[0], b[0]
        out = ["%s: %s" % (k, "added" if k not in fa else "gone" if k not in fb else "changed")
               for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k)]
        if a[1] != b[1]:
            out.append("hook paths: %r -> %r" % (a[1], b[1]))
        if a[2] != b[2]:
            out.append("kit: %s -> %s" % (a[2][:12], b[2][:12]))
        return out

    def back(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([sys.executable, os.path.join(self.root, "way-back", "back.py")] + list(args), env=env,
                           capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def release_now(self):
        with open(self.toml, "rb") as h:
            return tomllib.load(h)["project"].get("kit_release")

    def killed_after(self, step):
        start = self.state()
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": step})
        self.assertNotEqual(code, 0, "the run went past %s: %s" % (step, out[-2000:]))
        now = self.state()
        if not self.differ(start, now):
            return                             # back at the start
        command = "python3 %s --apply" % os.path.join(self.root, "way-back", "back.py")
        self.assertIn(command, out, "%s: the factory changed and no way back was named" % step)
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.differ(start, self.state()), [], "%s: not back as it was\n%s" % (step, said[-2000:]))
        self.assertFalse(os.path.exists(os.path.join(self.root, "way-back")))
        self.assertEqual(self.release_now(), "v2.18.0")
        # the factory restored is on its old release, and installs again from it
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, "%s: the install again: %s" % (step, out[-3000:]))
        self.assertIn("from v2.18.0, ", out)


class WayBack(Base):
    """Killed after each step (the tests are made below, one a step)."""


V196_SETTINGS = ("autoContinueAtUsageLimit", "effortLevel", "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS",
                 "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH")


class NoV196Left(Base):
    """V20 addendum (A5): the way back from an install that crossed v19.6 leaves none of v19.6 behind: no pace record
    (its anchor) and no effort in a subagent definition's front matter, and each agent's settings as they were. The
    fixture's agent files are made from today's kit: its definitions lose their effort line first (a factory from
    before v19.6); its settings keep v19.6's keys, since the install refuses a settings file edited by hand, so they
    are held to their bytes."""

    def setUp(self):
        super().setUp()
        for rel in self.v196():
            if rel.endswith(".md"):
                p = os.path.join(self.root, rel)
                with open(p, encoding="utf-8") as h:
                    text = re.sub(r"^effort:.*\n", "", h.read(), flags=re.M)
                with open(p, "w", encoding="utf-8") as h:
                    h.write(text)
        self.assertEqual([p for p in self.v196() if not p.endswith(".json")], [])

    def v196(self):
        found = []
        for d, dirs, names in os.walk(self.root):
            dirs[:] = [x for x in dirs if os.path.join(d, x) not in (self.kit, self.run_log)
                       and x not in (".git", "__pycache__", "way-back")]
            for n in names:
                p = os.path.join(d, n)
                rel = os.path.relpath(p, self.root)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                if n == "pace.json":
                    found.append(rel)
                    continue
                parts = rel.split(os.sep)
                if ".claude" not in parts and n != "managed-settings.json":
                    continue
                with open(p, encoding="utf-8", errors="replace") as h:
                    text = h.read()
                if n.endswith(".json") and any(k in text for k in V196_SETTINGS):
                    found.append(rel)
                elif "agents" in parts and n.endswith(".md") and re.search(r"^effort:", text, re.M):
                    found.append(rel)
        return sorted(found)

    def test_the_way_back_leaves_no_v19_6_setting(self):
        before, start = self.v196(), self.state()
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "window"})
        self.assertNotEqual(code, 0, out[-2000:])
        put = sorted(set(self.v196()) - set(before))
        self.assertTrue(any(p.endswith("pace.json") for p in put), (put, out[-3000:]))
        self.assertTrue(any(p.endswith(".md") for p in put), put)
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.v196(), before, said[-2000:])
        self.assertEqual(self.differ(start, self.state()), [], said[-2000:])


class UncommittedVault(Base):
    """V20 addendum (A5): the way back restores the factory whole. A vault page changed and not committed before the
    install comes back changed and not committed, and one removed stays removed: not the commit's copy."""

    def test_an_uncommitted_change_in_the_vault_comes_back(self):
        tracked = subprocess.run(["git", "-C", self.P("vault"), "ls-files"], capture_output=True, text=True,
                                 check=True).stdout.split()
        pages = [t for t in tracked if t.endswith(".md")]
        with open(self.P("vault/" + pages[0]), "a", encoding="utf-8") as h:
            h.write("\nan edit the owner has not committed\n")
        os.remove(self.P("vault/" + pages[1]))
        start = self.state()
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "window"})
        self.assertNotEqual(code, 0, out[-2000:])
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.differ(start, self.state()), [], said[-2000:])
        status = subprocess.run(["git", "-C", self.P("vault"), "status", "--porcelain"], capture_output=True,
                                text=True).stdout
        self.assertIn(pages[0], status)
        self.assertIn(pages[1], status)


def killed(step):
    def test(self):
        self.killed_after(step)
    test.__doc__ = "killed after the step %r: back at the start, or the way back named and taking it there" % step
    return test


for _s in STEPS:
    setattr(WayBack, "test_killed_after_%s" % _s.replace(" ", "_").replace(".", "_"), killed(_s))


class Kept(Base):

    def test_a_failure_part_way_names_the_way_back(self):
        start = self.state()
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_FAIL_LETTER": "v2.19.2"})
        self.assertEqual(code, 1, out[-2000:])
        self.assertIn("or go back to v2.18.0 as it was: python3 %s --apply" % os.path.join(self.root, "way-back", "back.py"),
                      out)
        code, said = self.back()                   # a dry run says what it would do and changes nothing
        self.assertEqual(code, 0, said)
        self.assertIn("go back from the install of v2.20.0 to v2.18.0:", said)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "way-back")))
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said)
        self.assertEqual(self.differ(start, self.state()), [])

    def test_a_run_again_keeps_the_first_point(self):
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "convert"})
        self.assertNotEqual(code, 0)
        with open(os.path.join(self.root, "way-back", "point.json")) as h:
            first = json.load(h)
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertIn("(kept from the run that stopped)", out)
        with open(os.path.join(self.root, "way-back", "point.json")) as h:
            self.assertEqual(json.load(h), first)
        self.assertEqual(first["from"], "v2.18.0")

    def test_kept_until_verify_has_passed_and_the_owner_takes_it_away(self):
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        code, said = self.kit_cmd("forget")
        self.assertEqual(code, 2, said)
        self.assertIn("`factory verify` first", said)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "way-back")))
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in said.splitlines() if "FAIL" in l)[-2000:])
        self.assertIn("the way back to v2.18.0 is kept at %s" % os.path.join(self.root, "way-back"), said)
        code, said = self.kit_cmd("forget")
        self.assertEqual(code, 0, said)
        self.assertFalse(os.path.exists(os.path.join(self.root, "way-back")))

    def test_another_release_is_refused_while_a_point_is_kept(self):
        os.makedirs(os.path.join(self.root, "way-back"))
        with open(os.path.join(self.root, "way-back", "point.json"), "w") as h:
            json.dump({"from": "v2.17.0", "to": "v2.18.0"}, h)
        start = self.state()
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 2, out[-2000:])
        self.assertIn("a way back from the install of v2.18.0 is kept", out)
        self.assertEqual(self.differ(start, self.state()), [])

    def test_the_way_back_refuses_while_a_session_runs(self):
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "convert"})
        self.assertNotEqual(code, 0)
        import factory_config
        session = factory_config.load(self.toml).session(factory_config.load(self.toml).vault_stem)
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write('#!/bin/sh\n[ "$1" = has-session ] && [ "$3" = "=%s" ] && exit 0\nexit 1\n' % session)
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        before = self.state()
        code, said = self.back("--apply")
        self.assertEqual(code, 2, said)
        self.assertIn("factory down first", said)
        self.assertEqual(self.differ(before, self.state()), [])


class AcrossV19_7(Base):
    """Package 21 (I-5, the addendum's A5): the way back from an install that walked v19.7, window worked and verify
    passed, leaves each agent's charter and copied files byte for byte as they were: its CLAUDE.md, every page its
    imports lead to (the kit's charter among them, read at the checkout the way back restores), and every file under
    its `.claude/agents/` and `.claude/skills/`."""

    def charters_and_copies(self):
        import catchup as C
        out = {}
        for stem, kind in C.TYPES.items():
            base = self.P(C.DIRS.get(stem, stem))
            path, seen = os.path.join(base, "CLAUDE.md"), 0
            while path and os.path.isfile(path) and seen < 4:       # the import chain: CLAUDE.md, its page, the charter
                with open(path, "rb") as h:
                    data = h.read()
                out[(stem, os.path.realpath(path))] = data
                first = data.decode("utf-8", "replace").split("\n", 1)[0]
                path = first[1:].strip() if first.startswith("@") else None
                seen += 1
            for sub in ("agents", "skills"):
                for d, dirs, names in os.walk(os.path.join(base, ".claude", sub)):
                    for n in names:
                        with open(os.path.join(d, n), "rb") as h:
                            out[(stem, os.path.relpath(os.path.join(d, n), base))] = h.read()
        return out

    OLD = b"# the text before v2.19.7\n"

    def seed(self):
        """v20.1 (K6): each of v19.7's nine copied files, for every agent of its type, holds its text from before
        v19.7, as a real v18 factory's copies may: the install changes them, so the way back must put that text back,
        not only take away what the install added. -> the paths."""
        import catchup as C
        from test_v20_install import V19_7_ONLY
        out = []
        for kind, rel in sorted(V19_7_ONLY):
            for stem, k in C.TYPES.items():
                if k == kind:
                    path = rel.replace("{dir}", self.P(C.DIRS.get(stem, stem)))
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "wb") as h:
                        h.write(self.OLD)
                    out.append(path)
        return out

    def test_the_way_back_leaves_every_charter_and_copy_as_it_was(self):
        seeded = self.seed()
        self.assertTrue(seeded)
        before = self.charters_and_copies()
        self.assertTrue([k for k in before if k[1].endswith("charter.md")], "the chain reaches the kit's charters")
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertIn("v2.19.7", self.window()["releases"])
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in said.splitlines() if "FAIL" in l)[-2000:])
        self.assertNotEqual(self.charters_and_copies(), before, "the install changed them")
        for path in seeded:
            with open(path, "rb") as h:
                self.assertNotEqual(h.read(), self.OLD, "the install changed %s" % path)
        code, dry = self.back()
        self.assertEqual(code, 0, dry[-2000:])
        m = re.search(r"--accept-loss ([0-9a-f]{10})", dry)
        code, said = self.back("--apply", *(["--accept-loss", m.group(1)] if m else []))
        self.assertEqual(code, 0, said[-3000:])
        after = self.charters_and_copies()
        changed = sorted("%s %s: %s" % (k[0], k[1], "gone" if k not in after else "added" if k not in before
                                        else "changed") for k in set(before) | set(after) if before.get(k) != after.get(k))
        self.assertEqual(changed, [])
        for path in seeded:
            with open(path, "rb") as h:
                self.assertEqual(h.read(), self.OLD, path)


if __name__ == "__main__":
    unittest.main()
