#!/usr/bin/env python3
"""V20 (K1): one release, one walk, one window. `factory apply kit v20` takes a factory on v18, or on v19.0, to v20: it
walks every release between, as v19.0's install does, converts the board once, starts no agent on a release between,
opens one update window with one list for the millwright, and reads `upgrades/v20.toml` back. The plan, before anything
changes, names for this factory: each agent's new files, every order in flight and what becomes of it, every task that
becomes a gap, the orchestrator's waiting letters, each repository whose hook changes, every setting a point release
renamed, retired or reads differently, and each agent's first job after `factory up`. A second apply changes nothing.

On the first factory's shape (catchup.Running): FromV18 as it stands, FromV19_0 once the kit's own install took it to
v19.0.

    python3 -m unittest discover -s bin/tests -p 'test_v20_install.py'
"""
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402

C.real_kit_path()
import board  # noqa: E402

V18 = ["v18.%d" % n for n in range(1, 8)]
SERIES = ["v19.1", "v19.2", "v19.3", "v19.4", "v19.5", "v19.6"]     # V20 addendum (A2): v19.6 too; v19.7 at its step 2
FLIGHT = {"clock-t19": 560, "clock-t20": 561, "clock-t21": 562, "clock-t22": 563, "clock-t23": 564, "clock-t24": 565,
          "clock-t25": 566}


def walked(out):
    return [l.split()[0] for l in out.splitlines() if re.match(r"^    v\d", l)]


class Install(C.Running):
    POINTS = V18 + ["v19", "v19.0"] + SERIES
    TARGET = "v20"

    def kit_path(self):
        C.real_kit_path()

    def setUp(self):
        super().setUp()
        self.repos = []                      # the crew's repositories, three a trade (21 on the first factory's shape)
        for trade in C.TRADES:
            for name in ("api", "core", "web"):
                repo = self.P("%s/%s" % (trade, name))
                os.makedirs(repo)
                g = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
                with open(os.path.join(repo, "README.md"), "w") as h:
                    h.write("# %s\n" % name)
                subprocess.run(g + ["add", "README.md"], check=True)
                subprocess.run(g + ["commit", "-q", "-m", "first"], check=True)
                self.repos.append(os.path.realpath(repo))

    def snapshot(self):
        """Every file under the factory's root but the kit's checkout: {rel: bytes}."""
        out = {}
        for d, dirs, files in os.walk(self.root):
            dirs[:] = [x for x in dirs if os.path.join(d, x) != self.kit and x != "__pycache__"]
            for n in files:
                p = os.path.join(d, n)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                with open(p, "rb") as h:
                    out[os.path.relpath(p, self.root)] = h.read()
        return out

    def window(self):
        import factory_config
        import fleetkit
        with open(fleetkit.window_path(factory_config.load(self.toml))) as h:
            return json.load(h)


class FromV18(Install):
    """The first factory's own install: on v18, to v20."""

    def test_the_walk_is_every_release_between_in_order_and_one_window(self):
        code, out = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertIn("from v18, %d releases, in order:" % len(self.walk), out)
        self.assertEqual(walked(out), self.walk)
        self.assertEqual(out.count("update window for "), 1, "one window")
        self.assertEqual(self.window()["releases"], self.walk)
        with open(self.toml) as h:
            self.assertRegex(h.read(), r'(?m)^kit_release = "v20"')

    def test_the_board_is_converted_once_and_no_agent_starts_between(self):
        code, out = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertTrue(board.exists(self.P("vault")))
        self.assertEqual(out.count("board record (v19.1): "), 1, "one conversion")
        log = subprocess.run(["git", "-C", self.P("vault"), "log", "--format=%s"], capture_output=True, text=True).stdout
        self.assertEqual(len([l for l in log.splitlines() if "converted from the notes" in l]), 1, log)
        rec = board.load(self.P("vault"))
        for tid, n in FLIGHT.items():
            self.assertEqual(rec.orders["wo-%d" % n]["task"], tid)
        # one start, the millwright's, for the one window; nothing else on any release
        self.assertEqual(len(re.findall(r"(?m)^window open until ", out)), 1)
        started = [l for l in out.splitlines() if "started" in l and "session" in l]
        self.assertEqual([l for l in started if "wright" not in l], [], started)

    def test_v20_toml_is_the_one_list_the_window_reads_back(self):
        code, out = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertIn("upgrades/v20.toml carries v19.1, v19.2, v19.3, v19.4", out)
        listed = [l for l in out.splitlines() if re.match(r"^    \S+ +/", l)]
        self.assertTrue(listed, "the window's lines")
        self.assertFalse([l for l in out.splitlines() if "is left out:" in l and "v19." in l],
                         "no point release's change read twice")
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in said.splitlines() if "FAIL" in l)[-2000:])
        self.assertIn("ok   retired    orchestrator (conductor): no agent of the type runs", said)
        for repo in self.repos:
            self.assertIn("ok   repository %s: post-commit, post-merge, commit-msg" % repo, said)

    def test_the_plan_names_each_item_for_this_factory(self):
        code, out = self.kit_cmd("v20")           # no --yes: the plan, then no
        self.assertNotEqual(code, 0)
        plan = out
        # each agent's new files
        self.assertRegex(plan, r"(?m)^  new files for planner \(planner\): .*CLAUDE\.md")
        self.assertRegex(plan, r"(?m)^  new files for inspector \(assessor\): .*test-inspector\.md")
        # every order in flight and what becomes of it
        for n in FLIGHT.values():
            self.assertRegex(plan, r"(?m)^    wo-%d .+-> " % n)
        # every task that becomes a gap
        self.assertRegex(plan, r"planner: \d+ tasks of an open phase with no work orders become an `order` gap")
        # the orchestrator's waiting letters
        self.assertIn("2026-11-26-assessor-clock-t21-tests-accepted.md", plan)
        # each repository whose hook changes
        self.assertRegex(plan, r"(?m)^  merge trigger ")
        for repo in self.repos:
            self.assertRegex(plan, r"(?m)^    %s: core\.hooksPath unset -> " % re.escape(repo))
        # every setting a point release renamed, retired or reads differently
        self.assertRegex(plan, r"(?m)^  settings a point release retired, renamed or reads differently:")
        self.assertRegex(plan, r"(?m)^    ignored: agents\.conductor: the orchestrator was retired in v19\.3")
        # what each agent's first job will be after factory up
        for stem in ("keeper", "assessor", "wright", "planner", "builders"):
            self.assertRegex(plan, r"(?m)^    %s +first job: " % stem, stem)
        # nothing was written
        with open(self.toml) as h:
            self.assertRegex(h.read(), r'(?m)^kit_release = "v18"')

    def test_the_plan_names_no_retired_agent_to_act_and_each_first_job_as_the_kit_takes_it(self):
        """V20 (K2, the day): what the day found. The orchestrator retires in this install, so no line leaves it work;
        each agent's first job is the one the kit gives it first: an order the board takes as new opens on its trade's
        list, the vault's chore order comes before its mail, the planner's first job is its first by rank."""
        code, out = self.kit_cmd("v20")
        self.assertNotEqual(code, 0)
        self.assertNotIn("the orchestrator places", out)
        self.assertNotIn("orchestrator's job list", out)
        self.assertRegex(out, r"(?m)^  wo-" r"564 \(clock-t23, smiths\): no stage the kit can read .*opens it on smiths' job list")
        self.assertRegex(out, r"(?m)^  tasks claimed with no work order: clock-t26 \(each an `order` gap the planner")
        self.assertRegex(out, r"(?m)^    smiths +first job: wo-" r"564 opens on the kit's first pass \(clock-t23\)")
        self.assertRegex(out, r"(?m)^    keeper +first job: chore order for clock-t6")
        self.assertRegex(out, r"(?m)^    planner +first job: the orders for clock-t3 ")

    def test_a_second_apply_changes_nothing(self):
        code, out = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, said[-2000:])
        before = self.snapshot()
        code, again = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, again[-3000:])
        after = self.snapshot()
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)
                         and not k.endswith(".log"))
        self.assertEqual(changed, [], "a second apply wrote these")


class FromV19_0(Install):
    """A factory the kit's own install took to v19.0 first, then to v20."""

    def setUp(self):
        super().setUp()
        code, out = self.kit_cmd("v19.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.do_the_window_to("v19.0")
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, said[-2000:])
        # the tag's installer is this one, which keeps a way back until the owner takes it away (K5)
        code, said = self.kit_cmd("forget")
        self.assertEqual(code, 0, said[-2000:])

    def do_the_window_to(self, target):
        saved = self.TARGET, self.POINTS
        self.POINTS, self.TARGET = V18 + ["v19"], target
        try:
            self.do_the_window("")
        finally:
            self.TARGET, self.POINTS = saved

    def test_the_walk_is_the_series_and_one_window(self):
        code, out = self.kit_cmd("v20", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertIn("from v19.0, %d releases, in order:" % (len(SERIES) + 1), out)
        self.assertEqual(walked(out), SERIES + ["v20"])
        self.assertEqual(out.count("update window for "), 1)
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in said.splitlines() if "FAIL" in l)[-2000:])
        self.assertTrue(board.exists(self.P("vault")))


def manifest(release):
    import tomllib
    path = os.path.join(C.T.KIT, "upgrades", "%s.toml" % release)
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as h:
        return tomllib.load(h)


def key(c):
    """What a change holds (fleetkit.change_key), by its agents and its path as written."""
    if c["check"] in ("first_line", "same_as", "exists"):
        return (c["agents"], c["path"])
    return (c["agents"], c["path"], c["check"], c.get("key"), c.get("event"), c.get("expect"))


class TheOneFile(unittest.TestCase):
    """upgrades/v20.toml is the state each type ends in after v19.1 to v19.4 (v19.5 and v19.6 have no manifest): their
    merge, nothing left out."""

    def test_it_carries_the_series_and_holds_each_of_their_changes_as_the_latest_has_it(self):
        v20 = manifest("v20")
        self.assertEqual(v20["release"], "v20")
        self.assertEqual(v20["carries"], ["v19.1", "v19.2", "v19.3", "v19.4"])
        self.assertIsNone(manifest("v19.5"), "v19.5 changed no agent's file")
        self.assertIsNone(manifest("v19.6"), "v19.6 changed settings and front matter, rendered at the install, no file")
        latest = {}
        for r in v20["carries"]:
            for c in manifest(r)["change"]:
                if c["agents"] != "type:orchestrator":
                    latest[key(c)] = c
        mine = {key(c): c for c in v20["change"]}
        self.assertEqual(sorted(mine), sorted(latest), "v20.toml holds exactly the series' changes")
        for k, c in latest.items():
            for f in ("check", "expect", "key", "event"):
                self.assertEqual(mine[k].get(f), c.get(f), (k, f))
        self.assertFalse([c for c in v20["change"] if c["agents"] == "type:orchestrator"])
        self.assertEqual(v20["retired"], [dict(v20["retired"][0], type="orchestrator")])
        self.assertEqual(v20["repositories"]["hooks"], ["post-commit", "post-merge", "commit-msg"])

    def test_every_file_a_type_is_installed_with_is_in_a_manifest_a_factory_on_v18_walks(self):
        sys.path.insert(0, os.path.join(C.T.KIT, "hooks"))
        import factory_config as F
        sys.path.insert(0, os.path.join(C.T.KIT, "bin"))
        import fleetkit
        ran = [n[:-5] for n in os.listdir(os.path.join(C.T.KIT, "upgrades")) if n.endswith(".toml")]
        ran = [r for r in ran if fleetkit.number(r) <= fleetkit.number("v18")]       # what a factory on v18 has
        walked = {}
        for r in ran + V18 + ["v20"]:
            for c in (manifest(r) or {}).get("change", []):
                if c["check"] == "same_as":
                    walked.setdefault(c["agents"].split(":", 1)[1], set()).add(c["path"])
        at_v18 = {kind: {dest.replace(".claude", "{dir}/.claude", 1) for _, dest in files}
                  for kind, files in C.INSTALLED.items()}
        for kind in ("vault", "planner", "inspector", "trade", "millwright"):
            have = walked.get(kind, set()) | at_v18.get(kind, set())
            for name in F.subagents_of(kind):
                with self.subTest(kind=kind, subagent=name):
                    self.assertIn("{dir}/.claude/agents/%s.md" % name, have)
            for name in F.skills_of(kind):
                with self.subTest(kind=kind, skill=name):
                    self.assertIn("{dir}/.claude/skills/%s/SKILL.md" % name, have)


if __name__ == "__main__":
    unittest.main()
