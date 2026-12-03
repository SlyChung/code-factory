"""Checks on upgrades/: each release's manifest, what the millwright installs inside the update window (V8).

A manifest is generic: it names agents by type and paths by placeholder, never a project. The test that matters is the
round trip: a factory made fresh at this release, by `factory init` and `factory new trade`, already holds everything
the manifest asks for, so `factory verify` would pass on it, and an older factory that gets those files is the same.
"""
import os
import shutil
import subprocess
import re
import sys
import tempfile
import tomllib
import unittest

from test_agents import REPO

UPGRADES = REPO / "upgrades"
BIN = REPO / "bin"


class TestManifests(unittest.TestCase):
    def test_v10_exists_and_names_itself(self):
        with open(UPGRADES / "v10.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v10")
        self.assertTrue(manifest["change"])

    def test_kit_files_are_checked_by_content_not_a_string_in_them(self):
        with open(UPGRADES / "v10.toml", "rb") as h:
            manifest = tomllib.load(h)
        for change in manifest["change"]:
            if "/.claude/agents/" in change["path"]:
                with self.subTest(path=change["path"]):
                    self.assertEqual(change["check"], "same_as")
                    self.assertTrue((REPO / change["expect"]).is_file())

    def test_every_manifest_names_agents_by_type_only(self):
        for path in sorted(UPGRADES.glob("*.toml")):
            with open(path, "rb") as h:
                manifest = tomllib.load(h)
            self.assertEqual(manifest["release"], path.stem)
            for n, change in enumerate(manifest["change"], 1):
                with self.subTest(manifest=path.name, change=n):
                    picks = change.get("agents", "*")
                    for pick in picks if isinstance(picks, list) else [picks]:
                        self.assertTrue(pick == "*" or pick.startswith("type:"), "a manifest never names a stem: %r" % pick)


class TestReleaseNames(unittest.TestCase):
    """v14.2, K1: a release is vN or vN.M; the CHANGELOG's table and the manifests use those names, in release order."""

    def fleetkit(self):
        sys.path.insert(0, str(BIN))
        import fleetkit
        return fleetkit

    def test_the_changelog_table_is_newest_first_by_release(self):
        fleetkit = self.fleetkit()
        rows = [l.strip().strip("|").split("|")[0].strip() for l in (REPO / "CHANGELOG.md").read_text().splitlines()
                if l.startswith("| v")]
        self.assertTrue(rows)
        for name in rows:
            with self.subTest(row=name):
                self.assertTrue(fleetkit.RELEASE.match(name))
        self.assertEqual(rows, sorted(rows, key=fleetkit.number, reverse=True))
        self.assertEqual(len(rows), len(set(rows)))

    def test_every_manifest_is_named_for_a_release(self):
        fleetkit = self.fleetkit()
        for path in sorted(UPGRADES.glob("*.toml")):
            with self.subTest(manifest=path.name):
                self.assertTrue(fleetkit.RELEASE.match(path.name[:-len(".toml")]))


class TestChangelogV11(unittest.TestCase):
    """W6: the v11 release's CHANGELOG entry, and the line factory apply sends the vault from it (W0)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v11\n", 1)[1].split("\n## v10\n", 1)[0] if "\n## v11\n" in self.text else ""

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)     # the checkout's CHANGELOG, as the tag will have it
        try:
            line = fleetkit.factory_line("v11", "2026-10-30")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-10-30 factory: v11 \| The monitor for draft 3[^|]* \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v11 section above ## v10")
        for heading in ("### What v11 is", "### Defaults taken, each reversible", "### Upgrading from v10"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("vault.decisions", "GET /api/board", "GET /api/roadmap", "GET /api/runs/<id>", "--no-board", "goal_days",
                       "tests/visible-cases.json", "started:", "accomplished:", "| Requirement | Test | Result | Commit |",
                       "vault.decision_log", "vault.moved_paths", "Task ID in filename", "the inspector", "the vault",
                       # review of #2: v10's fleetkit has no letter step; old names without Moved Paths; whose choice
                       "git -C <kit> checkout v11", "aliases", "the build's choice"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.entry)

    def test_no_manifest_for_v11(self):
        # the brief: no upgrades/v11.toml unless agents' files change; the charters are kit pages the agents import
        self.assertFalse((REPO / "upgrades" / "v11.toml").exists())


class TestChangelogV12(unittest.TestCase):
    """K5: the v12 release's CHANGELOG entry: `factory check vault`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v12\n", 1)[1].split("\n## v11\n", 1)[0] if "\n## v12\n" in self.text else ""

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v12", "2026-10-31")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-10-31 factory: v12 \| The vault check[^|]* \| kind: not mail \(check\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v12 section above ## v11")
        for heading in ("### What v12 is", "### Defaults taken, each reversible", "### Upgrading from v11"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("factory check vault [path ...] [--json]", "check:: vault", "bin/vaultnotes.py", "--json",
                       "exit 0", "the read hook", "13d283324d9527f8", "bash_scan_sha256_prefix", "holds:", "handled/",
                       "CLAUDE.md", "Conformance/", "a pending section", "one sentence", "a heading", "the inspector",
                       "the vault", "by name",
                       # the review of #3: the owner's call of 2026-11-01, and the FIFO
                       "component: vault", "the owner's call of 2026-11-01", "never claims", "FIFO"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.entry)

    def test_no_manifest_for_v12(self):
        # the brief: upgrades/v12.toml only if agents' files change; the charters are kit pages the agents import
        self.assertFalse((REPO / "upgrades" / "v12.toml").exists())


class TestChangelogV13(unittest.TestCase):
    """The v13 release's CHANGELOG entry: the run console you drive with the arrow keys."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v13\n", 1)[1].split("\n## v12\n", 1)[0] if "\n## v13\n" in self.text else ""

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v13", "2026-11-01")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-01 factory: v13 \| The run console[^|]* \| kind: not mail \(console\) \| status: in force$")

    def test_the_entry_lists_every_default_and_that_no_agent_files_change(self):
        self.assertTrue(self.entry, "a ## v13 section above ## v12")
        for heading in ("### What v13 is", "### Defaults taken, each reversible", "### Upgrading from v12"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("every 2 s", "bell", "Back", "Run as root", "Run, with sudo", "a number is not an id",
                       "factory runs --list", "No agent's own files change", "fleetruns.execute", "fleetruns.deny",
                       # the re-review of #4: the inspector's charter changed, and the agents restart for the mod
                       "Restart the inspector", "factory restart",
                       "the run log", "plain ASCII", "Ctrl-C",
                       # the review of #4: one request runs once; a crash's leftover is listed; the verdicts pane
                       "running/", "running since", "move it back into the queue", "the newest ten", "error:",
                       # the review of #4, items 4 and 5
                       "launcher.plugin_dirs", "<kit>/monitor/mod", "plugin_dirs = []", "a bare `check:: vault`",
                       "supersedes"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.entry)

    def test_no_manifest_for_v13(self):
        self.assertFalse((REPO / "upgrades" / "v13.toml").exists())


class TestChangelogV14(unittest.TestCase):
    """The v14 release's CHANGELOG entry: the owner designs, the factory builds."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v14\n", 1)[1].split("\n## v13\n", 1)[0] if "\n## v14\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        import sys
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v14", "2026-11-03")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-03 factory: v14 \| The owner designs, the factory builds \| kind: mail \| status: in force$")

    def test_the_entry_says_what_changed_for_each_agent_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v14 section above ## v13")
        for heading in ("### What v14 is", "### What changes for each agent type", "### Defaults taken, each reversible",
                        "### Upgrading from v13"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("method/foundations.md", "method/working-with-the-owner.md", "`factory check vault --ready <goal>`",
                       "READY", "OWNER_MAIL", "RULES_UPKEEP", "`a rules edit`", "`a fix in the kit`", "`an emergency`",
                       "`issues`", "batch:", "kind: reinstall", "`$?`", "`|| true`", "`factory apply settings`",
                       "`--downgrade`", "behind", "upgrades/v14.toml", "factory init --yes", "poke = false",
                       "factory restart", "trust", "run or deny", "HARNESS-V14-K2.md", "contracts::", "`by: owner`",
                       "approved::", "reviewed::", "setup::", "the scanner is unchanged"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())
        for agent in ("**The vault**", "**The orchestrator**", "**A trade**", "**The inspector**", "**The millwright**"):
            with self.subTest(agent=agent):
                self.assertIn(agent, self.entry.split("### What changes for each agent type", 1)[1])


class TestChangelogV14_2(unittest.TestCase):
    """The v14.2 release's CHANGELOG entry: point releases, and two monitor fixes. No agent's files change."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v14.2\n", 1)[1].split("\n## v14\n", 1)[0] if "\n## v14.2\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v14.2", "2026-11-04")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-04 factory: v14\.2 \| Point releases, and two monitor fixes \| "
                               r"kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v14.2 section above ## v14")
        for heading in ("### What v14.2 is", "### Defaults taken, each reversible", "### Upgrading from v14"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`vN.M`", "v14 < v14.2 < v14.10 < v15", "`factory apply kit v14.2`", "`v14.`", "`v14.2.1`",
                       "`phase:`", "`0.5`", "PHASE <n> · <title>", "NOW · PHASE i OF n", "`factory check vault`",
                       "This week", "week_start", "reset_at", "pace line", "projection", "projects N% at reset",
                       "No agent's own files change", "no charter", "no `upgrades/v14.2.toml`", "factory-upgrade-v14-2.md",
                       "the highest", "restart the monitor", "`factory verify`",
                       # v14's own apply refuses the name: the checkout moves to v14.2 first
                       "git -C <kit> checkout v14.2"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v14_2(self):
        self.assertFalse((REPO / "upgrades" / "v14.2.toml").exists())


class TestChangelogV15(unittest.TestCase):
    """The v15 release's CHANGELOG entry: token efficiency. No agent's files change; agents restart for protocol v1.4."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v15\n", 1)[1].split("\n## v14.2\n", 1)[0] if "\n## v15\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v15", "2026-11-05")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-05 factory: v15 \| Token efficiency \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v15 section above ## v14.2")
        for heading in ("### What v15 is", "### Defaults taken, each reversible", "### What is approximate",
                        "### Upgrading from v14.2"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("protocol v1.4", "cache_read", "cache_write", "token_weights", "model_weights", "r²", "residual",
                       "tool.activity", "FACTORY_ACTIVITY_PATHS", "startup", "rework", "requirement proven",
                       "subagent_models", "factory trial", "trials.json", "history_retention_days", "ledger_retention_days",
                       "base_days", "/api/efficiency", "/api/ledger", "/api/base", "monitor/export", "4 weeks", "All",
                       "restart every agent", "no `upgrades/v15.toml`", "factory.toml is never edited", "Efficiency"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v15(self):
        self.assertFalse((UPGRADES / "v15.toml").exists())


class TestChangelogV15_1(unittest.TestCase):
    """The v15.1 point release's CHANGELOG entry: the Efficiency source crashed on a real board. A fix, no new
    behaviour; no agent's files change; restart the monitor's collector."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v15.1\n", 1)[1].split("\n## v15\n", 1)[0] if "\n## v15.1\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v15.1", "2026-11-06")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-06 factory: v15\.1 \| The Efficiency source survives a real board \| "
                               r"kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_what_broke_why_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v15.1 section above ## v15")
        for heading in ("### What broke, and why", "### What v15.1 changes", "### Upgrading from v15"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("TypeError", "spans.sort()", "one commit", "the same minute", "efficiency failed:", "board failed",
                       "failing since", "No agent's own files change", "restart the monitor's collector",
                       "no `upgrades/v15.1.toml`", "`factory apply kit v15.1`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v15_1(self):
        self.assertFalse((UPGRADES / "v15.1.toml").exists())


class TestChangelogV15_2(unittest.TestCase):
    """The v15.2 point release's CHANGELOG entry: a vault you can browse, and the faults of the first v15 night. The
    vault's, the inspector's and the millwright's charters change; no agent's settings do, so there is no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v15.2\n", 1)[1].split("\n## v15.1\n", 1)[0] if "\n## v15.2\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v15.2", "2026-11-06")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-06 factory: v15\.2 \| A vault you can browse, and the first v15 night's faults \| "
                               r"kind: not mail \(vault\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v15.2 section above ## v15.1")
        for heading in ("### What v15.2 is", "### Defaults taken, each reversible", "### Upgrading from v15.1"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("method/vault-layout.md", "layout.ungrouped", "layout.path-link", "layout.goal",
                       "layout.decision-goal", "`settled::`", "git mv", "Conformance/", "`git -C <repo> commit -m",
                       "monitor.handled", "install-report.md", "front matter", "`batch: fix`", "`letter:`",
                       "no `upgrades/v15.2.toml`", "`factory apply kit v15.2`", "restart the vault, the inspector and the millwright",
                       "reorganization prompt"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v15_2(self):
        self.assertFalse((UPGRADES / "v15.2.toml").exists())


class TestChangelogV15_3(unittest.TestCase):
    """The v15.3 point release's CHANGELOG entry: the dashboard shows the release installed, from the record of installs.
    No agent's files change, so there is no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v15.3\n", 1)[1].split("\n## v15.2\n", 1)[0] if "\n## v15.3\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v15.3", "2026-11-06")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-06 factory: v15\.3 \| The dashboard shows the release installed, from the install "
                               r"itself \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v15.3 section above ## v15.2")
        for heading in ("### What v15.3 is", "### Defaults taken, each reversible", "### Upgrading from v15.2"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("<tools_dir>/fleet/installs.jsonl", "`factory verify`", "backfilled", "`factory status`",
                       "carried", "a note for a release not installed", "descriptions only", "no `upgrades/v15.3.toml`",
                       "`factory apply kit v15.3`", "restart the monitor's collector"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v15_3(self):
        self.assertFalse((UPGRADES / "v15.3.toml").exists())


class TestChangelogV15_4(unittest.TestCase):
    """The v15.4 point release's CHANGELOG entry: the routes by version, and the context window that never applied. Every
    agent's settings change, so it carries upgrades/v15.4.toml, and the agents need a restart."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v15.4\n", 1)[1].split("\n## v15.3\n", 1)[0] if "\n## v15.4\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v15.4", "2026-11-07")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-07 factory: v15\.4 \| Who writes to whom, by version; and the agents' context "
                               r"window applies \| kind: not mail \(settings\) \| status: in force$")

    def test_the_entry_says_what_changed_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v15.4 section above ## v15.3")
        for heading in ("### What v15.4 is", "### Defaults taken, each reversible", "### Upgrading from v15.3"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`GET /api/routes", "Routes panel", "`monitor.working_day_files`", "`autoCompactWindow`",
                       "100000", "1000000", "`factory verify`", "upgrades/v15.4.toml", "`settings_value`",
                       "`factory apply kit v15.4`", "restart every agent", "restart the monitor's collector", "/ 400k"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestChangelogV16(unittest.TestCase):
    """v16: the whole version a factory on v15 installs, carrying v15.1 to v15.4, and an installer that hands the run to
    the release it installs (K1). No manifest of its own: v15.4's carries the settings."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16\n", 1)[1].split("\n## v15.4\n", 1)[0] if "\n## v16\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16", "2026-11-07")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-07 factory: v16 \| The whole version: v15\.1 to v15\.4, and an installer that "
                               r"hands over to the release it installs \| kind: not mail \(kit\) \| status: in force$")

    def test_the_entry_carries_each_point_release_the_defaults_and_one_upgrade_list(self):
        self.assertTrue(self.entry, "a ## v16 section above ## v15.4")
        self.assertIn("v16: the release ELIOT installs, carrying v15.1 to v15.4.", self.entry)
        for heading in ("### What v16 carries", "### What v16 adds", "### Defaults taken, each reversible",
                        "### Upgrading from v15"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("v15.1", "v15.2", "v15.3", "v15.4", "`monitor.handled`", "`monitor.working_day_files`",
                       "`settled::`", "goal ID", "backfilled", "own installer", "`git -C <kit> checkout --detach v16`",
                       "`factory apply kit v16`", "`factory verify`", "`factory restart`", "kit v16", "/ 400k",
                       "reorganization prompt", "layout.ungrouped", "no `upgrades/v16.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())
        steps = [l for l in self.entry.split("### Upgrading from v15", 1)[1].splitlines() if l[:3].rstrip(". ").isdigit()]
        self.assertEqual([int(l.split(".", 1)[0]) for l in steps], [1, 2, 3, 4, 5, 6, 7], "one list, in order")

    def test_no_manifest_for_v16(self):
        self.assertFalse((UPGRADES / "v16.toml").exists())


class TestChangelogV16_1(unittest.TestCase):
    """v16.1: the waiting graph you can read, and token bars that show how much. No agent's files change: no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.1\n", 1)[1].split("\n## v16\n", 1)[0] if "\n## v16.1\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.1", "2026-11-07")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-07 factory: v16\.1 \| The waiting graph you can read, and token bars that show how "
                               r"much \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_the_two_panels_the_setting_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.1 section above ## v16")
        for heading in ("### What v16.1 is", "### Defaults taken, each reversible", "### Upgrading from v16"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`monitor.waiting_stale_days`", "7", "show all", "issues", "millwright", "so far", "legend",
                       "trace one agent's lines", "escape", "older hidden", "show everyone",
                       "`factory apply kit v16.1`", "`factory verify`", "restart the monitor", "no `upgrades/v16.1.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_1(self):
        self.assertFalse((UPGRADES / "v16.1.toml").exists())


class TestChangelogV17_5(unittest.TestCase):
    """v17.5: the orchestrator writes no other agent's settings, page or rules, and the waiting panel becomes a mail
    graph; first, the review of #25's six items. The orchestrator's charter changes: upgrades/v17.5.toml, by type, with
    an empty `closes`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.5\n", 1)[1].split("\n## v17.4\n", 1)[0] if "\n## v17.5\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.5", "2026-11-18")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-18 factory: v17\.5 \| The orchestrator writes no other agent's settings, page or "
                               r"rules, and the waiting panel becomes a mail graph \| kind: not mail \(roles\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.5 section above ## v17.4")
        for heading in ("### What v17.5 is", "### Defaults taken, each reversible", "### Upgrading from v17.4"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # the review of #25
                "your question answered", "deletes or moves", "commit them as they are", "first read",
                "name the files you need", "dashed",
                # K1
                "settings.json", "another agent's page", "`claude.md` in another agent's repository", "own_root",
                "the hook directory", "10-25",
                # K2
                "a vault update", "a rules edit", "`factory apply settings`",
                # K3
                "mail between agents", "open", "filed or answered", "dot", "red", "`monitor.mail_old_hours`", "24",
                "loop", "the list", "720 px", "settles", "drift", "reduced motion", "counts and times only",
                # defaults
                "no default to undo",
                # upgrading
                "`factory apply kit v17.5`", "`factory verify`", "restart the orchestrator", "restart the monitor",
                "`upgrades/v17.5.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestChangelogV18_7(unittest.TestCase):
    """v18.7: the factory's MCP server (claude_code_dev's V18.7 brief, its release section)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.7\n", 1)[1].split("\n## v18.", 1)[0] if "\n## v18.7\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_new_name_and_what_still_answers_to_the_old_one(self):
        self.assertTrue(self.entry, "a ## v18.7 section")
        for needle in ("`factory_mcp/`", "`[mcp]`", "`[mailroom]`", "`MAILROOM_SECRET`", "`FACTORY_MCP_SECRET`",
                       "`mailroom.json`", "`factory mailbox new`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.flat)

    def test_what_a_session_can_newly_see_and_do(self):
        for tool in ("`status`", "`usage`", "`efficiency`", "`agents`", "`mail_flow`", "`tasks`", "`orders`", "`runs`",
                     "`times`", "`goal`", "`plan`", "`questions`", "`rule`", "`propose`"):
            with self.subTest(tool=tool):
                self.assertIn(tool, self.flat)

    def test_a_rule_not_a_check_and_the_file_tools(self):
        part = " ".join(self.entry.split("### What no hook enforces", 1)[-1].split("###", 1)[0].split()).lower()
        self.assertIn("a rule in the server's instructions, not a check", part)
        self.assertIn("a month of", self.flat)

    def test_the_defaults_one_edit_can_undo(self):
        table = self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0]
        for needle in ("`enabled`", "`MAX_ROWS`", "`MAX_BYTES`", "20", "`STALE`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, table)

    def test_the_upgrading_steps_in_order(self):
        part = " ".join(self.entry.split("### Upgrading", 1)[-1].split("###", 1)[0].split())
        steps = ["factory mcp settings", "[mailroom]", "FACTORY_MCP_SECRET", "stop", "factory up", "factory verify",
                 "connector"]
        at = [part.find(s) for s in steps]
        self.assertTrue(all(a >= 0 for a in at), at)
        self.assertEqual(at, sorted(at))


class TestManifestV18_7(unittest.TestCase):
    def test_by_type_for_every_page_whose_words_change(self):
        data = tomllib.loads((UPGRADES / "v18.7.toml").read_text())
        self.assertEqual(data["closes"], [])
        got = [(c["agents"], c["check"], c["path"], c["expect"]) for c in data["change"]]
        for kind in ("vault", "orchestrator", "inspector", "trade", "millwright"):
            with self.subTest(kind=kind):
                self.assertIn(("type:%s" % kind, "first_line", "{dir}/CLAUDE.md", "@{roots}/{stem}.md"), got)
        for c in data["change"]:
            self.assertTrue(c["agents"].startswith("type:"), "agents by type only")


class TestChangelogV18_6(unittest.TestCase):
    """v18.6: ready to be read by strangers (claude_code_dev's V18.6 brief, its release section). From main after v18.3,
    beside v18.4 and v18.5, which are not merged yet: whichever merges second places its entry by number."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.6\n", 1)[1].split("\n## v18.", 1)[0] if "\n## v18.6\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_licence_and_the_pages_added(self):
        self.assertTrue(self.entry, "a ## v18.6 section")
        for needle in ("`LICENSE`", "MIT", "`README.md`", "`SECURITY.md`", "`CONTRIBUTING.md`", "`docs/build/README.md`",
                       "`docs/images/board.png`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.flat)

    def test_nothing_an_agent_or_a_factory_does_changes(self):
        self.assertIn("Nothing an agent or a factory does changes", self.flat)
        self.assertIn("no `upgrades/v18.6.toml`", self.flat)
        self.assertFalse((UPGRADES / "v18.6.toml").exists())

    def test_the_defaults_section_says_there_are_none(self):
        part = " ".join(self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0].split())
        self.assertIn("None", part)

    def test_the_table_row(self):
        rows = [l for l in self.text.splitlines() if l.startswith("| v18.6 |")]
        self.assertEqual(len(rows), 1)
        self.assertIn("| docs | proposed |", rows[0])
class TestChangelogV18_5(unittest.TestCase):
    """v18.5: a question no longer stops a task, quiet failures get loud, carried work is the kit's (claude_code_dev's
    V18.5 brief and its addendum, their release sections)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.5\n", 1)[1].split("\n## v18.4\n", 1)[0] if "\n## v18.5\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_what_each_agent_type_notices(self):
        self.assertTrue(self.entry, "a ## v18.5 section above ## v18.4")
        part = self.entry.split("### What agents will notice", 1)[-1].split("###", 1)[0]
        for who in ("A trade", "The inspector", "The millwright", "The vault", "The orchestrator"):
            with self.subTest(who=who):
                self.assertIn("**%s:**" % who, part)
        for needle in ("`provisional: true`", "`carried forward::`", "`expect:`", "`PermissionDenied`",
                       "`factory check vault --provisional`", "is free: take it up"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.flat)

    def test_what_the_check_and_hooks_enforce_and_what_only_a_page_says(self):
        enforced = " ".join(self.entry.split("### What the check and the hooks enforce", 1)[-1].split("###", 1)[0].split())
        for needle in ("`decision.provisional`", "`board.provisional`", "`board.accomplished`", "`board.carried`",
                       "`OWNER_FILE`", "refused at filing"):
            with self.subTest(needle=needle):
                self.assertIn(needle, enforced)
        page = " ".join(self.entry.split("### What no hook enforces", 1)[-1].split("###", 1)[0].split()).lower()
        for needle in ("reversible", "requirement's own words", "producers", "ask first", "park clean",
                       "never wait on a hold"):
            with self.subTest(needle=needle):
                self.assertIn(needle, page)

    def test_the_defaults_one_edit_can_undo(self):
        table = self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0]
        self.assertIn("`questions.provisional = true`", table)

    def test_the_upgrading_list_in_order(self):
        steps = self.entry.split("### Upgrading", 1)[-1]
        order = ["`factory apply kit v18.5`", "restart the monitor", "`carried forward::`"]
        at = [steps.find(x) for x in order]
        self.assertTrue(all(a >= 0 for a in at) and at == sorted(at), dict(zip(order, at)))

    def test_the_permission_events_and_the_unattached_session(self):
        self.assertIn("does not say whether either fires for a session nobody is attached to", self.flat)


class TestManifestV18_5(unittest.TestCase):
    def test_by_type_pages_charters_and_every_type_s_settings(self):
        data = tomllib.loads((UPGRADES / "v18.5.toml").read_text())
        self.assertEqual(data["closes"], [])
        got = [(c["agents"], c["check"], c["path"], c.get("event"), c["expect"]) for c in data["change"]]
        for kind in ("vault", "trade", "inspector"):
            self.assertIn(("type:%s" % kind, "first_line", "{dir}/CLAUDE.md", None, "@{roots}/{stem}.md"), got)
        hook = "python3 {hooks}/permission_record/record.py --config {config} {stem}"
        for kind in ("vault", "orchestrator", "inspector", "trade", "millwright"):
            for event in ("PermissionDenied", "Notification", "SessionStart", "SessionEnd"):    # the review of #39
                with self.subTest(kind=kind, event=event):
                    self.assertIn(("type:%s" % kind, "settings_hook", "{dir}/.claude/settings.json", event, hook), got)
        for c in data["change"]:
            self.assertTrue(c["agents"].startswith("type:"), "agents by type only")


class TestChangelogV18_4(unittest.TestCase):
    """v18.4: fewer trips to the owner, and more done in each one (claude_code_dev's V18.4 brief and its addendum,
    their release sections), with the review of #36's follow-ups."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.4\n", 1)[1].split("\n## v18.3\n", 1)[0] if "\n## v18.4\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_what_each_agent_type_notices(self):
        self.assertTrue(self.entry, "a ## v18.4 section above ## v18.3")
        part = self.entry.split("### What agents will notice", 1)[-1].split("###", 1)[0]
        for who in ("A trade", "The inspector", "The millwright", "The vault", "The orchestrator"):
            with self.subTest(who=who):
                self.assertIn("**%s:**" % who, part)
        for needle in ("`LETTER_KEPT`", "`LETTER_MOVES`", "`factory standing candidates`", "`factory here`",
                       "`factory poke`", "`## Operations`", "`## Survey`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.flat)

    def test_what_only_a_page_says(self):
        part = " ".join(self.entry.split("### What no hook enforces", 1)[-1].split("###", 1)[0].split()).lower()
        for needle in ("read-only", "never used to read what", "first alone", "dry run", "what the preflight reads"):
            with self.subTest(needle=needle):
                self.assertIn(needle, part)

    def test_the_defaults_one_edit_can_undo(self):
        table = self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0]
        for key in ("`runs.standing = true`", "`runs.standing_per_day = 10`", "`runs.standing_watch = 30`",
                    "`runs.suggest_min = 3`", "`runs.rerun_minutes = 60`", "`runs.rerun_max = 10`",
                    "`runs.here_minutes = 60`", "`runs.here_lengths = [30, 60, 120]`", "`runs.notice_cmd`",
                    "`runs.notice_waiting = 5`", "`runs.notice_hours = 4`"):
            with self.subTest(key=key):
                self.assertIn(key, table)

    def test_the_upgrading_list_in_order(self):
        steps = self.entry.split("### Upgrading", 1)[-1]
        order = ["`factory apply kit v18.4`", "restart the monitor", "`factory standing candidates`"]
        at = [steps.find(x) for x in order]
        self.assertTrue(all(a >= 0 for a in at) and at == sorted(at), dict(zip(order, at)))

    def test_the_table_row(self):
        self.assertRegex(self.text, r"(?m)^\| v18\.4 \| at the tag \| Fewer trips to the owner, and more done in each "
                                    r"one \| console \| proposed \|$")


class TestManifestV18_4(unittest.TestCase):
    def test_the_trade_s_and_the_vault_s_pages_by_type(self):
        data = tomllib.loads((UPGRADES / "v18.4.toml").read_text())
        self.assertEqual(data["closes"], [])
        self.assertEqual([(c["agents"], c["check"], c["path"], c["expect"]) for c in data["change"]], [
            ("type:trade", "first_line", "{dir}/CLAUDE.md", "@{roots}/{stem}.md"),
            ("type:trade", "same_as", "{dir}/.claude/agents/implementation.md", "agents/trade/implementation.md"),
            ("type:vault", "first_line", "{dir}/CLAUDE.md", "@{roots}/{stem}.md"),
            ("type:vault", "same_as", "{dir}/.claude/skills/gap-hunt/SKILL.md", "agents/vault/skills/gap-hunt/SKILL.md"),
            ("type:vault", "same_as", "{dir}/.claude/agents/mail-clerk.md", "agents/vault/mail-clerk.md")])


class TestChangelogV18_3(unittest.TestCase):
    """v18.3: the vault decides, and disposable workers do the reading, writing and filing (claude_code_dev's V18.3
    brief, its release section)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.3\n", 1)[1].split("\n## v18.2\n", 1)[0] if "\n## v18.3\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_what_the_vault_notices_and_what_the_fence_enforces(self):
        self.assertTrue(self.entry, "a ## v18.3 section above ## v18.2")
        self.assertIn("### What the vault will notice", self.entry)
        for needle in ("scribe", "mail clerk", "`WORKER_LANE`", "`HANDLED_MOVES`", "`method/vault-workers.md`",
                       "The kit hands you"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.flat)

    def test_what_only_the_charter_holds(self):
        part = " ".join(self.entry.split("### What no hook enforces", 1)[-1].split("###", 1)[0].split()).lower()
        for needle in ("one scribe at a time", "unchanged"):
            with self.subTest(needle=needle):
                self.assertIn(needle, part)

    def test_the_defaults_one_edit_can_undo(self):
        table = self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0]
        for needle in ("`subagent_models`", "scribe", "mail-clerk", "`sonnet`", "`haiku`", "`maxTurns: 40`",
                       "`maxTurns: 30`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, table)

    def test_the_upgrading_list_in_order(self):
        steps = self.entry.split("### Upgrading", 1)[-1]
        order = ["`factory apply kit v18.3`", "restart the vault"]
        at = [steps.find(x) for x in order]
        self.assertTrue(all(a >= 0 for a in at) and at == sorted(at), dict(zip(order, at)))

    def test_the_table_row(self):
        self.assertRegex(self.text, r"(?m)^\| v18\.3 \| at the tag \| The vault decides, and disposable workers do the "
                                    r"reading, writing and filing \| roles \| proposed \|$")

    def test_factory_toml_md_names_the_two_model_settings(self):
        text = (REPO / "docs" / "build" / "factory.toml.md").read_text()
        row = [l for l in text.splitlines() if l.startswith("| `subagent_models`")][0]
        for name in ("`scribe`", "`mail-clerk`"):
            self.assertIn(name, row)


class TestManifestV18_3(unittest.TestCase):
    def test_the_charter_the_two_definitions_and_the_two_allow_lines_by_type(self):
        data = tomllib.loads((UPGRADES / "v18.3.toml").read_text())
        self.assertEqual(data["closes"], [])
        self.assertEqual([(c["agents"], c["check"], c["path"]) for c in data["change"]], [
            ("type:vault", "first_line", "{dir}/CLAUDE.md"),
            ("type:vault", "same_as", "{dir}/.claude/agents/scribe.md"),
            ("type:vault", "same_as", "{dir}/.claude/agents/mail-clerk.md"),
            ("type:vault", "contains", "{dir}/.claude/settings.json"),
            ("type:vault", "contains", "{dir}/.claude/settings.json")])
        self.assertEqual([c["expect"] for c in data["change"][3:]], ['"Agent(scribe)"', '"Agent(mail-clerk)"'])


class TestChangelogV18_2(unittest.TestCase):
    """v18.2: the kit holds the stages and the board's task states, and the orchestrator runs per task
    (claude_code_dev's V18.2 brief, its release section)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.2\n", 1)[1].split("\n## v18.1\n", 1)[0] if "\n## v18.2\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_what_agents_notice_by_type_and_the_letters_that_stop_and_start(self):
        self.assertTrue(self.entry, "a ## v18.2 section above ## v18.1")
        agents = self.entry.split("### What agents will notice", 1)[-1].split("###", 1)[0]
        for who in ("The orchestrator", "The vault", "The inspector", "A trade", "The millwright"):
            with self.subTest(who=who):
                self.assertIn("**%s:**" % who, agents)
        for needle in ("every report of a task's state to the vault", "`mail/templates/mark-built.md`"):
            self.assertIn(needle, self.flat)

    def test_the_defaults_one_edit_can_undo(self):
        table = self.entry.split("### Defaults one edit can undo", 1)[-1].split("###", 1)[0]
        for key in ("`floor.enabled = true`", "`floor.stall_hours = 24`", "`floor.orchestrator_idle_minutes = 10`",
                    "`floor.grounding_hours = 2`", "`standing = true`"):
            with self.subTest(key=key):
                self.assertIn(key, table)

    def test_where_the_fence_cannot_enforce_and_the_upgrading_list_in_order(self):
        self.assertIn("### What no hook enforces", self.entry)
        self.assertIn("typed lines", self.entry.split("### What no hook enforces", 1)[1].split("###", 1)[0])
        steps = self.entry.split("### Upgrading", 1)[1]
        order = ["`factory apply kit v18.2`", "the plan lists", "`factory down`", "`factory up`"]
        at = [steps.find(s) for s in order]
        self.assertTrue(all(a >= 0 for a in at) and at == sorted(at), dict(zip(order, at)))

    def test_the_table_row(self):
        self.assertRegex(self.text, r"(?m)^\| v18\.2 \| at the tag \| The kit holds the stages and the board's task "
                                    r"states, and the orchestrator runs per task \| kit \| proposed \|$")


class TestManifestV18_2(unittest.TestCase):
    def test_the_four_charters_by_type_and_closes_nothing(self):
        data = tomllib.loads((UPGRADES / "v18.2.toml").read_text())
        self.assertEqual(data["closes"], [])
        self.assertEqual([(c["agents"], c["check"]) for c in data["change"]],
                         [("type:%s" % t, "first_line") for t in ("orchestrator", "vault", "inspector", "trade")])


class TestChangelogV18_1(unittest.TestCase):
    """v18.1: an install the millwright can finish, and the owner never fixes by hand (claude_code_dev's V18.1 brief)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18.1\n", 1)[1].split("\n## v18\n", 1)[0] if "\n## v18.1\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_three_causes_what_agents_notice_and_no_defaults(self):
        self.assertTrue(self.entry, "a ## v18.1 section above ## v18")
        for needle in ("RULES_UPKEEP", "edited by hand", "closed the window", "factory window check",
                       "defaults one edit can undo: none", "What no hook enforces", "the next install"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_v18_s_upgrading_list_is_corrected(self):
        self.assertIn("v18's upgrading list", self.flat)
        self.assertIn("`factory apply settings` after `factory apply kit` is no longer the owner's", self.flat)

    def test_the_table_row(self):
        self.assertRegex(self.text, r"(?m)^\| v18\.1 \| at the tag \| An install the millwright can finish, and the "
                                    r"owner never fixes by hand \| kit \| proposed \|$")


class TestManifestV18_1(unittest.TestCase):
    def test_the_millwright_s_charter_by_type_and_closes_nothing(self):
        data = tomllib.loads((UPGRADES / "v18.1.toml").read_text())
        self.assertEqual(data["closes"], [])
        self.assertEqual([(c["agents"], c["check"]) for c in data["change"]], [("type:millwright", "first_line")])


class TestChangelogV18(unittest.TestCase):
    """v18: the release the first factory installs, carrying v17.1 to v17.11 (claude_code_dev's V18 brief, K3)."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v18\n", 1)[1].split("\n## v17.11\n", 1)[0] if "\n## v18\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_headline_and_one_line_per_point_release(self):
        self.assertIn("**v18: the release the first factory installs, carrying v17.1 to v17.11.**", self.entry)
        carries = self.entry.split("### What v18 carries", 1)[-1].split("###", 1)[0]
        self.assertEqual(re.findall(r"^- \*\*(v17\.\d+):\*\*", carries, re.M), ["v17.%d" % n for n in range(1, 12)])

    def test_the_gathered_sections_and_the_upgrading_list_in_order(self):
        for heading in ("### What v18 carries", "### What v18 adds", "### Defaults one edit can undo",
                        "### What no hook enforces", "### What each agent will notice", "### The first day",
                        "### Upgrading from v17"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        table = self.entry.split("### Defaults one edit can undo", 1)[1].split("###", 1)[0]
        self.assertEqual(re.findall(r"^\| \*\*(v1[78](?:\.\d+)?)\*\* \|", table, re.M), ["v17.%d" % n for n in range(1, 12)] + ["v18"])
        agents = self.entry.split("### What each agent will notice", 1)[1].split("###", 1)[0]
        for who in ("The vault", "The orchestrator", "The inspector", "A trade", "The millwright"):
            self.assertIn("**%s:**" % who, agents)
        steps = self.entry.split("### Upgrading from v17", 1)[1]
        order = ["fetch --tags", "`factory apply kit v18`", "`factory apply settings`", "`factory verify`",
                 "`factory down`", "`factory up`", "Restart the monitor", "`factory mail sweep`", "--old-names",
                 "`watch.alarm_cmd`", "public_host"]
        at = [steps.find(o) for o in order]
        self.assertNotIn(-1, at, dict(zip(order, at)))
        self.assertEqual(at, sorted(at), "in order")
        for needle in ("one loop, one order", "fresh pass before", "notice batch", "idle compaction", "two far days",
                       "undercounted", "no `upgrades/v18.toml`", "history check"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower().replace("fresh start is decided before", "fresh pass before"))

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v18", "2026-11-23")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-23 factory: v18 \| The release the first factory installs, carrying v17\.1 to "
                               r"v17\.11 \| kind: not mail \(kit\) \| status: in force$")

    def test_no_manifest(self):
        self.assertFalse((UPGRADES / "v18.toml").exists(), "the walk's manifests hold every change")


class TestChangelogV17_11(unittest.TestCase):
    """v17.11: the dashboard reads top to bottom again. The monitor only: no agent's file changes, so no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.11\n", 1)[1].split("\n## v17.10\n", 1)[0] if "\n## v17.11\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.11", "2026-11-23")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-23 factory: v17\.11 \| The dashboard reads top to bottom again \| "
                               r"kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_each_item_the_numbers_that_change_the_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.11 section above ## v17.10")
        for heading in ("### What v17.11 is", "### Numbers that will change on their own",
                        "### Defaults taken, each reversible", "### Upgrading from v17.10"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("Letters in the wrong format", "nightly recompute", "run requests", "frozen folder",
                       "show all", "8 rows", "95th percentile", "full scale", "60 characters", "24 hours",
                       "On a phone: Health, Devices.", "Highlighted hour", "Run requests waiting", "serve_sample.py",
                       "`factory apply kit v17.11`", "restart the monitor", "no `upgrades/v17.11.toml`",
                       "#31's follow-ups", "Q26"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest(self):
        self.assertFalse((UPGRADES / "v17.11.toml").exists(), "no agent's file changes")


class TestChangelogV17_10(unittest.TestCase):
    """v17.10: run requests that must run in order say so, and the owner runs the sequence in one go. The trade's, the
    inspector's and the millwright's charters change; the template arrives with the kit."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.10\n", 1)[1].split("\n## v17.9\n", 1)[0] if "\n## v17.10\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.10", "2026-11-23")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-23 factory: v17\.10 \| Run requests that must run in order say so, and the "
                               r"owner runs the sequence in one go \| kind: not mail \(console\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.10 section above ## v17.9")
        for heading in ("### What v17.10 is", "### What no hook enforces", "### Defaults taken, each reversible",
                        "### What changed for the owner", "### Upgrading from v17.9"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`after:`", "followed to its replacement", "a loop", "held", "never auto-denied",
                       "SEQUENCE R-57 → R-58 → R-59", "dependency order", "the closing line", "`--chain`", "`--batch`",
                       "wait for", "withdraw", "`is_notice`", "steps that must run in order", "the fence's note",
                       "HELD", "counted apart", "held-told.jsonl", "run all n", "follows `after:`",
                       "cannot be run by itself", "`factory apply kit v17.10`", "restart",
                       "`upgrades/v17.10.toml`", "no waiting request carries `after:`", "**Verdict:**"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_10(unittest.TestCase):
    def manifest(self):
        with open(UPGRADES / "v17.10.toml", "rb") as h:
            return tomllib.load(h)

    def test_three_charters_by_type_and_closes_empty(self):
        m = self.manifest()
        self.assertEqual(m["release"], "v17.10")
        self.assertEqual(m["closes"], [])
        changes = {(c["agents"], c["path"], c["check"], c["expect"]) for c in m["change"]}
        self.assertEqual(changes, {("type:" + kind, "{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md")
                                   for kind in ("trade", "inspector", "millwright")})


class TestChangelogV17_9(unittest.TestCase):
    """v17.9: the dashboard counts compactions and idle wake-ups, and a run request can replace a waiting one. Every
    type's settings gain the PostCompact hook; the trade's, the inspector's and the millwright's charters change."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.9\n", 1)[1].split("\n## v17.8\n", 1)[0] if "\n## v17.9\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.9", "2026-11-22")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-22 factory: v17\.9 \| The dashboard counts compactions and idle wake-ups, and a "
                               r"run request can replace a waiting one \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.9 section above ## v17.8")
        for heading in ("### What v17.9 is", "### What no hook enforces", "### Defaults taken, each reversible",
                        "### Upgrading from v17.8"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("PostCompact", "compactions.jsonl", "idle, between jobs or mid-job", "not enforcement",
                       "`[idle_compaction.<type>]`", "100,000", "wake-up", "did nothing", "`did`", "wakeups-<day>.csv",
                       "tokens per task done", "`refiles:`", "superseded by", "withdrawn/", "a reply", "the fence's note",
                       "50 minutes", "what changed for the owner", "withdrawn under him", "`factory apply kit v17.9`",
                       "`factory apply settings`", "restart", "`upgrades/v17.9.toml`", "nothing is backfilled"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_9(unittest.TestCase):
    TYPES = ("vault", "orchestrator", "inspector", "trade", "millwright")

    def manifest(self):
        with open(UPGRADES / "v17.9.toml", "rb") as h:
            return tomllib.load(h)

    def test_the_hook_for_every_type_three_charters_and_closes(self):
        m = self.manifest()
        self.assertEqual(m["release"], "v17.9")
        self.assertEqual(m["closes"], [], "the kit cannot name a factory's letter: OPEN.md, Q25")
        changes = {(c["agents"], c["path"], c["check"], c.get("event"), c["expect"]) for c in m["change"]}
        for kind in self.TYPES:
            self.assertIn(("type:" + kind, "{dir}/.claude/settings.json", "settings_hook", "PostCompact",
                           "python3 {hooks}/compact_record/record.py --config {config} {stem}"), changes)
        for kind in ("trade", "inspector", "millwright"):
            self.assertIn(("type:" + kind, "{dir}/CLAUDE.md", "first_line", None, "@{roots}/{stem}.md"), changes)
        self.assertEqual(len(changes), 8)

    def test_a_fresh_factory_already_holds_what_v17_9_installs(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v17-9-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args, cwd=root):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        with open(toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        run("init", "--yes")
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        changes = fleetkit.expand(config, self.manifest())
        self.assertEqual({config.agents[c["agent"]]["type"] for c in changes},
                         set(self.TYPES) - {"orchestrator"})  # v19.3 (K10): a fresh factory has no orchestrator
        for change in changes:
            with self.subTest(agent=change["agent"], what=change["what"]):
                self.assertIsNone(fleetkit.read_back(change))
        self.assertTrue(os.path.isdir(os.path.join(config.correspondence, config.layout["runs"], "withdrawn")))


class TestChangelogV17_8(unittest.TestCase):
    """v17.8: the long-lived agents carry less context, and the meter counts them. Every charter but the millwright's
    changes (one handoff line); the orchestrator's and the inspector's windows; a PreCompact hook for four types:
    upgrades/v17.8.toml, by type, with an empty `closes`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.8\n", 1)[1].split("\n## v17.7\n", 1)[0] if "\n## v17.8\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.8", "2026-11-21")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-21 factory: v17\.8 \| The long-lived agents carry less context, and the meter "
                               r"counts them \| kind: not mail \(settings\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.8 section above ## v17.7")
        for heading in ("### What v17.8 is", "### What no hook enforces", "### Defaults taken, each reversible",
                        "### Upgrading from v17.7"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # K1: the cap went in v17.7; the three ways the meter reports a gap
                "carried in v17.7", "`dropped`", "not counted", "undercounted", "nothing is backfilled",
                # K2
                "`fresh.agents`", "method/handoff.md", "an inspection in hand", "`.factory/`", "note_words",
                # K3
                "200,000", "PreCompact", "compact_keep",
                # K4
                "unless it is a notice", "`watch.notice_minutes`", "a sender's poke of a notice",
                # the defaults one edit can undo
                "15 minutes", "120,000", "300 words", "the hour",
                # upgrading
                "`factory apply kit v17.8`", "`factory apply settings`", "restart", "`upgrades/v17.8.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_8(unittest.TestCase):
    TYPES = ("vault", "orchestrator", "inspector", "trade")

    def manifest(self):
        with open(UPGRADES / "v17.8.toml", "rb") as h:
            return tomllib.load(h)

    def test_four_charters_two_windows_four_hooks_by_type_and_closes_nothing(self):
        m = self.manifest()
        self.assertEqual((m["release"], m["closes"]), ("v17.8", []))
        changes = {(c["agents"], c["path"], c["check"], c.get("event") or c.get("key"), c["expect"]) for c in m["change"]}
        for kind in self.TYPES:
            self.assertIn(("type:" + kind, "{dir}/CLAUDE.md", "first_line", None, "@{roots}/{stem}.md"), changes)
            self.assertIn(("type:" + kind, "{dir}/.claude/settings.json", "settings_hook", "PreCompact",
                           "python3 {hooks}/compact_keep/keep.py " + kind), changes)
        for kind in ("orchestrator", "inspector"):
            self.assertIn(("type:" + kind, "{dir}/.claude/settings.json", "settings_value", "autoCompactWindow", "{context}"),
                          changes)
        self.assertEqual(len(changes), 10)

    def test_a_fresh_factory_already_holds_what_v17_8_installs(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v17-8-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args, cwd=root):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        changes = fleetkit.expand(config, self.manifest())
        self.assertEqual({config.agents[c["agent"]]["type"] for c in changes},
                         set(self.TYPES) - {"orchestrator"})  # v19.3 (K10): a fresh factory has no orchestrator
        for change in changes:
            with self.subTest(agent=change["agent"], what=change["what"]):
                self.assertIsNone(fleetkit.read_back(change))
        windows = {config.agents[c["agent"]]["type"]: c["want"] for c in changes if c["check"] == "settings_value"}
        self.assertEqual(windows, {"inspector": 200000})


class TestChangelogV17_7(unittest.TestCase):
    """v17.7: a table on a spec page reaches a repository as a generated file. The orchestrator's, the trade's, the
    inspector's and the vault's charters change: upgrades/v17.7.toml, by type, with an empty `closes`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.7\n", 1)[1].split("\n## v17.6\n", 1)[0] if "\n## v17.7\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.7", "2026-11-20")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-20 factory: v17\.7 \| A table on a spec page reaches a repository as a generated "
                               r"file \| kind: not mail \(spec\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.7 section above ## v17.6")
        for heading in ("### What v17.7 is", "### What no hook enforces", "### Defaults taken, each reversible",
                        "### Upgrading from v17.6"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # the three commands, the mark, the field, the page
                "`factory table make", "`factory table install", "`factory table check", "`generates::",
                "`tables:", "method/generated-files.md",
                # the fence, the check, the record
                "GENERATED", "spec.generates", "board.tables", "spec.stale", "<tools_dir>/fleet/generated-files.jsonl",
                "481bb7aa0619039d",
                # what no hook enforces
                "who runs `make`", "git's own writes",
                # defaults
                "the canonical form", "json only", "no allow rule",
                # OPEN
                "Q22", "Q23",
                # the review of #27, first
                "the review of #27", "/dev/null", "`Agent(model:*)`", "the vault's pages", "`factory apply settings`",
                # upgrading
                "`factory apply kit v17.7`", "restart", "`upgrades/v17.7.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_7(unittest.TestCase):
    def test_four_charters_by_type_and_closes_nothing(self):
        with open(UPGRADES / "v17.7.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v17.7")
        self.assertEqual(manifest["closes"], [])
        self.assertEqual({c["agents"] for c in manifest["change"]},
                         {"type:orchestrator", "type:trade", "type:inspector", "type:vault"})
        changes = {(c["agents"], c["path"], c["check"], c["expect"]) for c in manifest["change"]}
        for kind in ("orchestrator", "trade", "inspector", "vault"):
            self.assertIn(("type:" + kind, "{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md"), changes)
        # the review of #27: the vault's readers read its pages only; the vault names no model at the spawn
        for name in ("reader", "second-reader"):
            self.assertIn(("type:vault", "{dir}/.claude/agents/%s.md" % name, "same_as", "agents/vault/%s.md" % name),
                          changes)
        self.assertIn(("type:vault", "{dir}/.claude/settings.json", "contains", '"Agent(model:*)"'), changes)
        self.assertEqual(len(changes), 7)


class TestChangelogV17_6(unittest.TestCase):
    """v17.6: named subagents on the right models, the first two skills, and four open faults; first, the review of
    #26's five items. The vault's, the trade's and the inspector's files change: upgrades/v17.6.toml, by type."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.6\n", 1)[1].split("\n## v17.5\n", 1)[0] if "\n## v17.6\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.6", "2026-11-19")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-19 factory: v17\.6 \| Named subagents on the right models, the first two skills, "
                               r"and four open faults \| kind: not mail \(roles\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.6 section above ## v17.5")
        for heading in ("### What v17.6 is", "### Defaults taken, each reversible", "### Upgrading from v17.5"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # the review of #26
                "720 px", "factory apply settings", "your question answered", "five sample", "countAt",
                # K1, K2
                "`reader`", "`second-reader`", "`Agent(fork)`", "general-purpose", "deny before allow",
                "~/.claude/agents", "`scout`", "the verdict stays", "`subagent_models`", "SUBAGENT_WRITES", "agent_type",
                # K3
                ".claude/skills/", "`gap-hunt`", "`tests-stage`", "bin/kitskills.py", "1,200 words", "200 characters",
                # K4
                "`- owner: <what the owner does> · <a short id>`", "`setup:<id>`", "waiting on the owner", "owner run",
                "waiting on you: n", "digest", "nothing counts it as proven",
                # K5, K6
                "`issues`", "the millwright's session", "trusted from v17.6",
                # the CLI
                "2.1.328",
                # defaults
                "haiku", "sonnet", "`CLAUDE_CODE_SUBAGENT_MODEL`",
                # upgrading
                "`factory apply kit v17.6`", "`factory verify`", "`factory apply settings`", "`factory down`",
                "`factory up`", "restart the mailroom", "restart the monitor", "`upgrades/v17.6.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_6(unittest.TestCase):
    """v17.6: the vault's two readers and the trade's and the inspector's scout, their definitions and skills, the
    settings that allow them, and the three charters, by type; closes nothing."""

    def setUp(self):
        with open(UPGRADES / "v17.6.toml", "rb") as h:
            self.manifest = tomllib.load(h)
        self.changes = {(c["agents"], c["path"], c["check"], c["expect"]) for c in self.manifest["change"]}

    def test_by_type_and_closes_nothing(self):
        self.assertEqual(self.manifest["release"], "v17.6")
        self.assertEqual(self.manifest["closes"], [])
        self.assertEqual({c["agents"] for c in self.manifest["change"]}, {"type:vault", "type:trade", "type:inspector"})

    def test_each_definition_and_skill_is_the_kit_s_file(self):
        for kind, name, source in (("vault", "reader", "agents/vault/reader.md"),
                                   ("vault", "second-reader", "agents/vault/second-reader.md"),
                                   ("trade", "scout", "agents/trade/scout.md"),
                                   ("trade", "test-maker", "agents/trade/test-maker.md"),
                                   ("inspector", "scout", "agents/trade/scout.md")):
            with self.subTest(kind=kind, name=name):
                self.assertIn(("type:" + kind, "{dir}/.claude/agents/%s.md" % name, "same_as", source), self.changes)
                if source != "agents/vault/second-reader.md":     # v19.3 (K5): the planner's now, its own file
                    self.assertTrue((REPO / source).is_file())
        for kind, skill in (("vault", "gap-hunt"), ("trade", "tests-stage")):
            source = "agents/%s/skills/%s/SKILL.md" % (kind, skill)
            with self.subTest(skill=skill):
                self.assertIn(("type:" + kind, "{dir}/.claude/skills/%s/SKILL.md" % skill, "same_as", source), self.changes)
                self.assertTrue((REPO / source).is_file())

    def test_the_settings_that_allow_them(self):
        for kind, text in (("vault", '"Agent(second-reader)"'), ("vault", '"Agent(fork)"'),
                           ("vault", '"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet"'),
                           ("trade", '"Agent(scout)"'), ("inspector", '"Agent(scout)"')):
            with self.subTest(kind=kind, text=text):
                self.assertIn(("type:" + kind, "{dir}/.claude/settings.json", "contains", text), self.changes)
                if text != '"Agent(second-reader)"':       # v19.3 (K5): the vault's no longer; the planner's allows it
                    self.assertIn(text, (REPO / "agents" / kind / "settings.template.json").read_text())

    def test_the_three_charters_through_their_import(self):
        for kind in ("vault", "trade", "inspector"):
            self.assertIn(("type:" + kind, "{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md"), self.changes)


class TestManifestV17_5(unittest.TestCase):
    def test_the_orchestrator_by_type_and_closes_nothing(self):
        with open(UPGRADES / "v17.5.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v17.5")
        self.assertEqual(manifest["closes"], [])
        self.assertEqual({c["agents"] for c in manifest["change"]}, {"type:orchestrator"})
        self.assertEqual({(c["path"], c["check"], c["expect"]) for c in manifest["change"]},
                         {("{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md")})


class TestChangelogV17_4(unittest.TestCase):
    """v17.4: the millwright's rules are the kit's to write, it wakes for its mail, and issues has a middle state. The
    millwright's and the vault's charters change: upgrades/v17.4.toml, by type, with an empty `closes`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.4\n", 1)[1].split("\n## v17.3\n", 1)[0] if "\n## v17.4\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.4", "2026-11-18")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-18 factory: v17\.4 \| The millwright's rules are the kit's to write, it wakes for "
                               r"its mail, and issues has a middle state \| kind: not mail \(roles\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.4 section above ## v17.3")
        for heading in ("### What v17.4 is", "### Defaults taken, each reversible", "### Upgrading from v17.3"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # #23's display items
                "the largest activity", "dashed", "axis", "catch rate",
                # K1
                "the kit's block", "markers", "`factory new`", "`factory apply kit`", "`factory apply settings`",
                "uncommitted", "the millwright's page", "root_block", "`factory verify`", "`factory check`", "lane",
                # K2
                "drain", "watch.morning", "the morning pass", "last output",
                # K3
                "`issues/waiting/`", "issues_waiting", "7", "14", "`closes`", "only when that list changed",
                # K4
                "only contact", "rules edits", "millwright.rules edits", "ten",
                # K5
                "millwright_reads", "data_dir", "session transcripts", "never-served", "millwright_read_limits = false",
                # defaults
                "08:00", "on",
                # upgrading
                "`factory apply kit v17.4`", "the report's list of pages", "`factory verify`", "`factory down`",
                "`factory up`", "restart the monitor", "`factory check`", "`upgrades/v17.4.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_4(unittest.TestCase):
    def test_the_millwright_and_the_vault_by_type_and_closes_nothing(self):
        with open(UPGRADES / "v17.4.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v17.4")
        self.assertEqual(manifest["closes"], [])
        self.assertEqual({c["agents"] for c in manifest["change"]}, {"type:millwright", "type:vault"})
        self.assertEqual({(c["path"], c["check"], c["expect"]) for c in manifest["change"]},
                         {("{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md")})


class TestChangelogV17_3(unittest.TestCase):
    """v17.3: a watcher that doesn't flood (and the watch addendum), owed counts that are true, issues that close, old
    names that deliver, the inspector's verdict line. The millwright's and the inspector's charters change:
    upgrades/v17.3.toml, by type, with an empty `closes`."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.3\n", 1)[1].split("\n## v17.2\n", 1)[0] if "\n## v17.3\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.3", "2026-11-17")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-17 factory: v17\.3 \| A watcher that doesn't flood, owed counts that are true, "
                               r"issues that close, old names that deliver, and the inspector's verdict line \| kind: mail "
                               r"\| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.3 section above ## v17.2")
        for heading in ("### What v17.3 is", "### Defaults taken, each reversible", "### Upgrading from v17.2"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in (
                # K1, K2
                "unread", "first read", "one letter a pass", "from `factory`", "started.json", "is_notice",
                "for the record", "for your information", "fyi", "letters.kind.notice", "letters.stem.other",
                "the vault's letter stays",
                # the addendum
                "1,822 letters", "never mail", "the owner's mailbox", "reports_per_day", "answer_minutes",
                "silent_minutes", "alarm_share", "alarm_cmd", "log_days", "no lane", "not answering", "session down",
                "`claude auth status`", "the cli's documentation", "banner", "watcher-down",
                # K3
                "`closes`", "fixed in vn", "the millwright is not running",
                # K4
                "mailbox_old_name", "`factory check mail`", "--old-names",
                # K5
                "**verdict:**", "mail/templates/verdict.md", "q17",
                # defaults
                "a read letter is not poked about", "first-run cutoff", "the notice openings", "stem cap of 20",
                "read by its words", "6", "10", "30", "one half", "unset", "14",
                # upgrading
                "`factory apply kit v17.3`", "`factory verify`", "`factory down`", "`factory up`", "restart the monitor",
                "`factory mail sweep --old-names`", "--apply", "`factory check`", "restart the watcher",
                "`upgrades/v17.3.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())


class TestManifestV17_3(unittest.TestCase):
    def test_the_millwright_and_the_inspector_by_type_and_closes_nothing(self):
        with open(UPGRADES / "v17.3.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v17.3")
        self.assertEqual(manifest["closes"], [], "the kit can't name a factory's letters")
        self.assertEqual({c["agents"] for c in manifest["change"]}, {"type:millwright", "type:inspector"})
        self.assertEqual({(c["path"], c["check"], c["expect"]) for c in manifest["change"]},
                         {("{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md")})
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.lib
        try:
            self.assertEqual(fleetkit.closes_list(manifest["closes"], "v17.3"), [])
        finally:
            fleetkit.lib = real


class TestChangelogV17_2(unittest.TestCase):
    """v17.2: the Efficiency screen by activity, a table per release, and a Design screen. Monitor only: no agent's
    files change, so there is no upgrades/v17.2.toml."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.2\n", 1)[1].split("\n## v17.1\n", 1)[0] if "\n## v17.2\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.2", "2026-11-16")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-16 factory: v17\.2 \| The Efficiency screen by activity, a table per release, and a "
                               r"Design screen \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.2 section above ## v17.1")
        for heading in ("### What v17.2 is", "### Defaults taken, each reversible", "### Upgrading from v17.1"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`stacked | lines`", "lines by default", "activity_by_agent", "by agent", "top five", "others",
                       "#/efficiency?activity=", "by release", "installs record", "two installs on one day", "<1 day",
                       "judge_min", "overhead and gaps per requirement hidden", "csv", "the vault's notes", "design screen",
                       "/api/design", "catch rate", "keeps getting through", "two phases", "open questions", "next goal",
                       "never a note's body", "#/design?goal=", "no `upgrades/v17.2.toml`", "`factory apply kit v17.2`",
                       "`factory verify`", "restart the monitor"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest(self):
        self.assertFalse((UPGRADES / "v17.2.toml").exists())


class TestChangelogV17_1(unittest.TestCase):
    """v17.1: design gaps counted and hunted, inboxes that empty themselves, a reply from the dashboard. Every agent
    type's charter changes, so upgrades/v17.1.toml names the five types: each reads its charter through its CLAUDE.md's
    one import, which a fresh factory already holds."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17.1\n", 1)[1].split("\n## v17\n", 1)[0] if "\n## v17.1\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17.1", "2026-11-16")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-16 factory: v17\.1 \| Count the design gaps a build finds, hunt them before the "
                               r"phase opens, keep inboxes filed, and reply from the dashboard \| kind: (mail|not mail "
                               r"\(\w+\)) \| status: in force$")

    def test_the_review_of_22_in_the_defaults(self):
        # the review of #22: items 1, 2, 4 and 5 are rules a factory runs by, so the defaults say them
        defaults = " ".join(self.entry.split("### Defaults taken, each reversible", 1)[1].split("###", 1)[0].split())
        for needle in ("`--ready` requires `## Gap hunt` only while the goal is planned",
                       "a goal already working needs none", "unread or not", "a notice: read it, then file it",
                       "a package is a folder named like a letter", "its cover letter stays beside it",
                       "the owner's mailbox stays owed"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), defaults.lower())

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v17.1 section above ## v17")
        for heading in ("### What v17.1 is", "### Defaults taken, each reversible", "### Upgrading from v17"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("question.found", "question.kind", "review.misses", "--misses", "`found: build`", "`kind:`",
                       "`backfilled: true`", "gaps.build.", "per requirement", "design score", "efficiency",
                       "method/gap-hunt.md", "`## gap hunt`", "ready.gaphunt", "the filing rule", "bin/mailclosed.py",
                       "finished, file these", "`drain.notice_days`", "`factory mail sweep`", "mail-sweeps.jsonl",
                       "`--days` 7", ".pytest_cache", "issues", "finished", "closed_task", "reply", "letterfile.py",
                       "`monitor.reply_max_chars`", "8,000", "mark handled", "upgrades/v17.1.toml",
                       "`factory apply kit v17.1`", "`factory verify`", "`factory down`", "`factory up`",
                       "restart the monitor", "`factory mail sweep --apply`", "backfill", "the gap hunt",
                       "the history check"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())
        steps = self.entry.split("### Upgrading from v17", 1)[1]
        # the review of #22, item 3: the sweep runs while the agents are down, so none starts with its backlog to file
        order = ["factory apply kit v17.1", "factory verify", "factory down", "factory mail sweep",
                 "factory mail sweep --apply", "factory up", "Restart the monitor", "claude_code_dev"]
        at = [steps.find(n) for n in order]
        self.assertTrue(all(i >= 0 for i in at), dict(zip(order, at)))
        self.assertEqual(at, sorted(at), "in order")


class TestManifestV17_1(unittest.TestCase):
    def test_it_names_every_type_and_reads_the_import_back(self):
        with open(UPGRADES / "v17.1.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v17.1")
        self.assertEqual({c["agents"] for c in manifest["change"]},
                         {"type:vault", "type:orchestrator", "type:inspector", "type:trade", "type:millwright"})
        self.assertEqual({(c["path"], c["check"], c["expect"]) for c in manifest["change"]},
                         {("{dir}/CLAUDE.md", "first_line", "@{roots}/{stem}.md")})

    def test_a_fresh_factory_already_holds_it(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v17-1-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args, cwd=root):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        with open(toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        run("init", "--yes")
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        with open(UPGRADES / "v17.1.toml", "rb") as h:
            changes = fleetkit.expand(config, tomllib.load(h))
        self.assertEqual({config.agents[c["agent"]]["type"] for c in changes},
                         {"vault", "inspector", "trade", "millwright"})  # v19.3 (K10): a fresh factory has no orchestrator
        for change in changes:
            with self.subTest(agent=change["agent"]):
                self.assertIsNone(fleetkit.read_back(change))


class TestChangelogV17(unittest.TestCase):
    """v17: the release the first factory installs, carrying v16.1 to v16.8. No agent's settings change beyond v16.7's
    manifest, which the catch-up finds in place, so there is no upgrades/v17.toml."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v17\n", 1)[1].split("\n## v16.8\n", 1)[0] if "\n## v17\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v17", "2026-11-16")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-16 factory: v17 \| The release the first factory installs, carrying v16\.1 to "
                               r"v16\.8 \| kind: not mail \(kit\) \| status: in force$")

    def test_one_line_per_point_release_the_defaults_and_one_upgrading_list(self):
        self.assertTrue(self.entry, "a ## v17 section above ## v16.8")
        self.assertIn("v17: the release ELIOT installs, carrying v16.1 to v16.8.", self.flat)
        for heading in ("### What v17 carries", "### What v17 adds", "### Defaults taken, each reversible",
                        "### Upgrading from v16"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for release in ["v16.%d" % n for n in range(1, 9)]:
            with self.subTest(release=release):
                self.assertRegex(self.entry, r"(?m)^- \*\*%s:\*\* " % re.escape(release))
        steps = self.entry.split("### Upgrading from v16", 1)[1]
        order = ["git -C <kit> fetch --tags", "factory apply kit v17", "factory verify", "factory down", "factory up",
                 "Restart the monitor", "monitor.public_host", "factory runs"]
        at = [steps.find(n) for n in order]
        self.assertTrue(all(i >= 0 for i in at), dict(zip(order, at)))
        self.assertEqual(at, sorted(at), "in order")
        for needle in ("no manual checkout", "already as asked", "`<prefix>watch`", "`<prefix>fresh`", "no `upgrades/v17.toml`",
                       "`watch.mail_minutes = 5`", "`drain.resurface_minutes = 30`", "`fresh.threshold`",
                       "`monitor.device_days`", "`runs.auto_deny_invalid`", "`monitor.waiting_stale_days`",
                       "<tools_dir>/watch/", "the history check"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest(self):
        self.assertFalse((UPGRADES / "v17.toml").exists())


class TestSettingsDocumented(unittest.TestCase):
    """v17 (K2): every setting the kit's defaults define is in docs/build/factory.toml.md, in its own section: the eight
    point releases since v16 each added some (monitor.public_host and device_days, runs.auto_deny_invalid, fresh.*,
    watch.*, drain.resurface_minutes), and a factory reads the page to set them."""

    def test_every_default_key_is_in_its_section(self):
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        doc = (REPO / "docs" / "build" / "factory.toml.md").read_text()
        sections = {m.group(1): m.group(2) for m in
                    re.finditer(r"^## `\[([a-z_.<>]+)\]`[^\n]*\n(.*?)(?=^## |\Z)", doc, re.M | re.S)}
        for name, values in factory_config.DEFAULTS.items():
            if not isinstance(values, dict):
                continue
            with self.subTest(section=name):
                self.assertIn(name, sections, "a `[%s]` section" % name)
                for key in values:
                    with self.subTest(key=key):
                        self.assertIn("`%s`" % key, sections[name], "%s.%s with its default" % (name, key))


class TestOneLoopOneFolder(unittest.TestCase):
    """v17 (K2): v16.7's fresh pass and v16.8's mail and open passes are one loop, `factory watch`, and keep their logs in
    one folder, <tools_dir>/watch/: fresh.jsonl (restarts), pokes.jsonl (pokes), reads.jsonl (first reads). The collector
    reads the restarts from the path the watcher writes."""

    def test_the_watcher_and_the_collector_name_one_path(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetfresh
        import fleetwatch
        self.assertEqual(fleetfresh.LOG, os.path.join("watch", "fresh.jsonl"))
        self.assertEqual(os.path.dirname(fleetwatch.POKES), os.path.dirname(fleetfresh.LOG))
        collector = (REPO / "monitor" / "collector" / "collector.py").read_text()
        self.assertIn('os.path.join(config.layout["tools_dir"], "watch", "fresh.jsonl")', collector)


class TestChangelogV16_8(unittest.TestCase):
    """v16.8: work never sits unread. No agent's settings change (the hooks arrive with the kit), so there is no
    upgrades/v16.8.toml; the inspector's, the trades', the orchestrator's and the millwright's charters change."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.8\n", 1)[1].split("\n## v16.7\n", 1)[0] if "\n## v16.8\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.8", "2026-11-14")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-14 factory: v16\.8 \| Work never sits unread \| kind: (mail|not mail \(\w+\)) "
                               r"\| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.8 section above ## v16.7")
        for heading in ("### What v16.8 is", "### Defaults taken, each reversible", "### Upgrading from v16.7"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`factory watch`", "`watch.mail_minutes`", "`watch.mail_pokes`", "`watch.open_minutes`",
                       "`watch.mail_enabled", "`watch.open_enabled", "`drain.resurface_minutes`", "30", "stuck",
                       "reads.jsonl", "pokes.jsonl", "unread", "a bash read", "per test", "adoption order",
                       "issues", "amber", "passes when", "withdrawn/", "`withdrawn: <reason>`", "**date:**",
                       "2026-11-12 22:25 -05:00", "no `upgrades/v16.8.toml`", "`factory apply kit v16.8`",
                       "`factory verify`", "restart every agent and the monitor", "`factory up`", "usage gate",
                       "the issues letter of 11-07"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest(self):
        self.assertFalse((UPGRADES / "v16.8.toml").exists())


class TestChangelogV16_7(unittest.TestCase):
    """v16.7: smaller windows for the trades, a ledger that counts every call, a fresh session per task. The trades'
    settings change, so it carries upgrades/v16.7.toml; the trades' charter gains a line."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.7\n", 1)[1].split("\n## v16.6\n", 1)[0] if "\n## v16.7\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.7", "2026-11-14")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-14 factory: v16\.7 \| Smaller windows for the trades, a ledger that counts every "
                               r"call, and a fresh session per task \| kind: not mail \(settings\) \| status: in force$")

    def test_the_entry_says_each_part_its_defaults_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.7 section above ## v16.6")
        for heading in ("### What v16.7 is", "### Defaults taken, each reversible", "### Upgrading from v16.6"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("150,000", "400,000", "upgrades/v16.7.toml", "settings record", "`w`", "estimated",
                       "fitted", "calls without tokens", "no_usage", "`factory fresh`", "`fresh.threshold`", "80,000",
                       "`fresh.idle_minutes`", "`.factory/handoff.md`", "150 words", "`factory up`", "`startup`",
                       "the trades' charter", "`factory apply kit v16.7`", "`factory verify`",
                       "restart the trades and the monitor", "`factory fresh --watch`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_the_manifest_names_the_trades_by_type(self):
        text = (UPGRADES / "v16.7.toml").read_text()
        self.assertIn('agents = "type:trade"', text)


class TestChangelogV16_6(unittest.TestCase):
    """v16.6: progress words that agree, and lanes that say what each agent is on. No agent's files change: no
    manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.6\n", 1)[1].split("\n## v16.5\n", 1)[0] if "\n## v16.6\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.6", "2026-11-10")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-10 factory: v16\.6 \| Progress words that agree, and lanes that say what each "
                               r"agent is on \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_the_snapshot_stuck_the_estimate_the_lane_line_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.6 section above ## v16.5")
        for heading in ("### What v16.6 is", "### Defaults taken, each reversible", "### Upgrading from v16.5"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("snapshot", "`board` event", "once a minute", "waiting on a stale agent", "in a loop",
                       "`#/lanes/<agent>`", "red segment", "whatever its state", "no figure yet", "165 × 0",
                       "since the ledger began", "the task and its work order", "the activity", "oldest letter",
                       "run request", "idle since", "subagent", "no path", "`factory apply kit v16.6`", "`factory verify`",
                       "restart the monitor", "no `upgrades/v16.6.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_6(self):
        self.assertFalse((UPGRADES / "v16.6.toml").exists())


class TestChangelogV16_5(unittest.TestCase):
    """v16.5: every run request has a number. A charter line arrives with the kit checkout; no agent's settings change:
    no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.5\n", 1)[1].split("\n## v16.4\n", 1)[0] if "\n## v16.5\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.5", "2026-11-08")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-08 factory: v16\.5 \| Every run request has a number \| kind: not mail "
                               r"\(console\) \| status: in force$")

    def test_the_entry_says_the_numbers_the_file_the_commands_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.5 section above ## v16.4")
        for heading in ("### What v16.5 is", "### Defaults taken, each reversible", "### Upgrading from v16.4"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`R-57`", "never reused", "run-numbers.jsonl", "flock", "`factory run 57`", "`factory deny R-57",
                       "`factory runs show 57`", "`factory runs list`", "--state", "--batch", "`refiles:`", "backfill",
                       "`runs --list`", "dispatcher", "`factory apply kit v16.5`", "`factory verify`",
                       "open `factory runs` once", "restart the trades", "no `upgrades/v16.5.toml`"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_5(self):
        self.assertFalse((UPGRADES / "v16.5.toml").exists())


class TestChangelogV16_4(unittest.TestCase):
    """v16.4: the monitor on the owner's phone, at a fixed private address, remembered per device. No agent's files
    change: no manifest. Q6 (serving the monitor over Tailscale) closes."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.4\n", 1)[1].split("\n## v16.3\n", 1)[0] if "\n## v16.4\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.4", "2026-11-08")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-08 factory: v16\.4 \| The monitor on your phone, at a fixed private address, "
                               r"remembered per device \| kind: not mail \(monitor\) \| status: in force$")

    def test_the_entry_says_the_settings_the_devices_the_codes_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.4 section above ## v16.3")
        for heading in ("### What v16.4 is", "### Defaults taken, each reversible", "### Upgrading from v16.3"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("`monitor.public_host`", "unset", "`monitor.device_days`", "90", '"never"', "devices.json", "0600",
                       "sha-256", "pairing code", "5 minutes", "429", "`factory monitor devices`", "--revoke",
                       "tailscale serve --bg --https=443", "never runs", "x-forwarded-proto", "secure",
                       "`factory apply kit v16.4`", "`factory verify`", "restart the monitor", "add a device",
                       "no `upgrades/v16.4.toml`", "q6"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_4_and_q6_is_closed(self):
        self.assertFalse((UPGRADES / "v16.4.toml").exists())
        open_md = (REPO / "docs" / "build" / "OPEN.md").read_text()
        self.assertNotIn("### Q6 ", open_md.split("## Closed", 1)[0])
        self.assertIn("Q6 · Serving the monitor over Tailscale", open_md.split("## Closed", 1)[1])


class TestChangelogV16_3(unittest.TestCase):
    """v16.3: the run console you can look at, and invalid requests that deny themselves. A charter line arrives with
    the kit checkout and no agent's settings change: no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.3\n", 1)[1].split("\n## v16.2\n", 1)[0] if "\n## v16.3\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.3", "2026-11-08")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-08 factory: v16\.3 \| The run console you can look at, and invalid requests "
                               r"that deny themselves \| kind: not mail \(console\) \| status: in force$")

    def test_the_entry_says_the_refusal_the_denial_the_setting_the_colours_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.3 section above ## v16.2")
        for heading in ("### What v16.3 is", "### Defaults taken, each reversible", "### Upgrading from v16.2"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("mailnames.build", "a Bash write", "factory deny (auto)", "`runs.auto_deny_invalid`", "on by default",
                       "pre-fill", "36", "never automatic for a valid request", "10 seconds", "NO_COLOR", "256",
                       "reverse video", "`factory apply kit v16.3`", "`factory verify`", "restart the trades",
                       "no `upgrades/v16.3.toml`", "dispatcher"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_3(self):
        self.assertFalse((UPGRADES / "v16.3.toml").exists())


class TestChangelogV16_2(unittest.TestCase):
    """v16.2: the vault check catches the readiness review's mechanical items before the review. The charters arrive
    with the kit checkout and no agent's settings change: no manifest."""

    def setUp(self):
        self.text = (REPO / "CHANGELOG.md").read_text()
        self.entry = self.text.split("\n## v16.2\n", 1)[1].split("\n## v16.1\n", 1)[0] if "\n## v16.2\n" in self.text else ""
        self.flat = " ".join(self.entry.split())

    def test_the_table_row_gives_the_vault_its_factory_line(self):
        sys.path.insert(0, str(REPO / "bin"))
        import fleetkit
        real = fleetkit.kit_file
        fleetkit.kit_file = lambda release, rel: real(None, rel)
        try:
            line = fleetkit.factory_line("v16.2", "2026-11-08")
        finally:
            fleetkit.kit_file = real
        self.assertRegex(line, r"^2026-11-08 factory: v16\.2 \| The vault check catches the readiness review's mechanical "
                               r"items before the review \| kind: not mail \(check\) \| status: in force$")

    def test_the_entry_says_the_rules_the_default_the_fence_and_how_to_upgrade(self):
        self.assertTrue(self.entry, "a ## v16.2 section above ## v16.1")
        for heading in ("### What v16.2 is", "### Defaults taken, each reversible", "### Upgrading from v16.1"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.entry)
        for needle in ("decision.by", "interface.contract", "section.question", "section.contracts", "`by: vault`",
                       "`by_default: true`", "agents/vault/templates/decision.md", "DECISION_BY", "a Bash write",
                       "--ready", "leans on", "factory check citations", "`[[Page#^block]]`", "git ls-files",
                       "Health", "`factory apply kit v16.2`", "`factory verify`", "restart the vault, the inspector and the monitor",
                       "backfill", "no `upgrades/v16.2.toml`", "cause 2"):
            with self.subTest(needle=needle):
                self.assertIn(needle.lower(), self.flat.lower())

    def test_no_manifest_for_v16_2(self):
        self.assertFalse((UPGRADES / "v16.2.toml").exists())


class TestManifestV14(unittest.TestCase):
    """v14 changes the millwright's settings: a standing session that drains its issues mailbox (K2)."""

    def test_v14_names_itself_and_the_millwright_by_type(self):
        with open(UPGRADES / "v14.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v14")
        self.assertEqual({c["agents"] for c in manifest["change"]}, {"type:millwright"})
        self.assertIn("settings_hook", {c["check"] for c in manifest["change"]})

    def test_a_fresh_factory_with_a_millwright_already_holds_what_v14_installs(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v14-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(root)
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=root, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        with open(toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        run("init", "--yes")
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        with open(UPGRADES / "v14.toml", "rb") as h:
            changes = fleetkit.expand(config, tomllib.load(h))
        self.assertEqual({c["agent"] for c in changes}, {"wright"})
        for change in changes:
            with self.subTest(what=change["what"]):
                self.assertIsNone(fleetkit.read_back(change))


class TestManifestV15_4(unittest.TestCase):
    """v15.4 (K3): every agent's autoCompactWindow, a number. A factory made fresh at this release already holds it, for
    every type; the manifest names agents by type."""

    def test_v15_4_names_every_type_and_checks_the_value(self):
        with open(UPGRADES / "v15.4.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v15.4")
        self.assertEqual({c["agents"] for c in manifest["change"]},
                         {"type:vault", "type:orchestrator", "type:inspector", "type:trade", "type:millwright"})
        self.assertEqual({(c["check"], c["key"], c["expect"]) for c in manifest["change"]},
                         {("settings_value", "autoCompactWindow", "{context}")})

    def test_a_fresh_factory_already_holds_what_v15_4_installs(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v15-4-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args, cwd=root):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        with open(toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        run("init", "--yes")
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        with open(UPGRADES / "v15.4.toml", "rb") as h:
            changes = fleetkit.expand(config, tomllib.load(h))
        self.assertEqual({config.agents[c["agent"]]["type"] for c in changes},
                         {"vault", "inspector", "trade", "millwright"})  # v19.3 (K10): a fresh factory has no orchestrator
        for change in changes:
            with self.subTest(agent=change["agent"]):
                self.assertIsNone(fleetkit.read_back(change))
                self.assertEqual(change["want"], config.agents[change["agent"]]["context"])


class TestRoundTrip(unittest.TestCase):
    """A factory made fresh at this release passes every check v10's manifest makes."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "Toyworks")
        os.makedirs(os.path.join(self.root, "shop"))
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        self.env.update(HOME=self.tmp, TZ="UTC")

    def run_factory(self, *args, cwd=None):
        r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd or self.root, env=self.env, capture_output=True,
                           text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_fresh_factory_already_holds_what_v10_installs(self):
        self.run_factory("init", "--yes")
        self.run_factory("new", "trade", "--yes", "--apply", cwd=os.path.join(self.root, "shop"))
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(os.path.join(self.root, "factory", "factory.toml"))
        with open(UPGRADES / "v10.toml", "rb") as h:
            changes = fleetkit.expand(config, tomllib.load(h))
        self.assertTrue(changes)
        self.assertEqual({c["agent"] for c in changes}, {"shop"})
        for change in changes:
            with self.subTest(what=change["what"], path=change["path"]):
                self.assertIsNone(fleetkit.read_back(change))


if __name__ == "__main__":
    unittest.main()
