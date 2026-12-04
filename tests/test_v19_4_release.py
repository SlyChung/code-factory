"""v19.4: the release's CHANGELOG entry and its manifest. The entry names the five subagents with their models, says the
read hook enforces what the inspector's own session reads, lists every default one edit can undo and what no hook
enforces; upgrades/v19.4.toml names agents by type only, each definition and skill the kit's own file, and a factory
made at the release already holds it all.

    python3 tests/run_detached.py python3 -m unittest discover -s tests -p 'test_v19_4_release.py'
"""
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"


def entry():
    text = (REPO / "CHANGELOG.md").read_text()
    return text.split("\n## v19.4\n", 1)[1].split("\n## v19.3\n", 1)[0] if "\n## v19.4\n" in text else ""


def manifest():
    with open(REPO / "upgrades" / "v19.4.toml", "rb") as h:
        return tomllib.load(h)


class TheEntry(unittest.TestCase):
    def setUp(self):
        self.flat = " ".join(entry().split())

    def test_the_row_and_the_sections(self):
        self.assertIn("| v19.4 | at the tag |", (REPO / "CHANGELOG.md").read_text())
        for head in ("### Every rule moved or retired", "### Defaults one edit can undo", "### What no hook enforces",
                     "### What each agent will notice", "### Upgrading from v19.3"):
            self.assertIn(head, entry())

    def test_the_five_subagents_with_their_models(self):
        for pair in ("`test-inspector` opus", "`test-runner` haiku", "`code-checker` sonnet", "`housekeeper` sonnet",
                     "`log-reader` haiku"):
            self.assertIn(pair, self.flat)

    def test_every_default(self):
        defaults = self.flat.split("### Defaults one edit can undo", 1)[1].split("###", 1)[0]
        for key in ("housekeeping.every_days = 7", "housekeeping.minutes = 20", "trade.log_lines = 200",
                    "agents.start_size_warn"):
            self.assertIn(key, defaults)

    def test_the_read_hook_and_what_no_hook_enforces(self):
        self.assertIn("the read hook enforces it", self.flat)
        rest = self.flat.split("### What no hook enforces", 1)[1].split("###", 1)[0]
        self.assertIn("A linter run by Bash writes files the fence cannot name.", rest)

    def test_the_upgrade_order_restarts_the_monitor_before_the_agents(self):
        steps = self.flat.split("### Upgrading from v19.3", 1)[1]
        order = [steps.index(w) for w in ("`factory down`", "`factory apply kit v19.4`", "Restart the monitor",
                                           "`factory verify`", "`factory up`")]
        self.assertEqual(order, sorted(order))


class TheManifest(unittest.TestCase):
    def test_by_type_each_file_the_kit_s(self):
        m = manifest()
        self.assertEqual((m["release"], m["closes"]), ("v19.4", []))
        kinds = {c["agents"] for c in m["change"]}
        self.assertEqual(kinds, {"type:inspector", "type:trade", "type:vault", "type:millwright"})
        for c in m["change"]:
            if c["check"] == "same_as":
                self.assertTrue((REPO / c["expect"]).is_file(), c["expect"])
        paths = {(c["agents"], c["path"]) for c in m["change"]}
        for name in ("test-inspector", "test-runner", "code-checker"):
            self.assertIn(("type:inspector", "{dir}/.claude/agents/%s.md" % name), paths)
        for name in ("housekeeper", "log-reader"):
            self.assertIn(("type:trade", "{dir}/.claude/agents/%s.md" % name), paths)
        for skill in ("inspect-a-tests-order", "inspect-a-code-order", "work-a-merge"):
            self.assertIn(("type:inspector", "{dir}/.claude/skills/%s/SKILL.md" % skill), paths)
        self.assertIn(("type:trade", "{dir}/.claude/skills/housekeeping/SKILL.md"), paths)

    def test_a_fresh_factory_already_holds_what_v19_4_installs(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v19-4-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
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
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path[:0] = [str(BIN), str(REPO / "hooks")]
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        changes = fleetkit.expand(config, manifest())
        self.assertEqual({config.agents[c["agent"]]["type"] for c in changes},
                         {"inspector", "trade", "vault", "millwright"})
        for change in changes:
            with self.subTest(agent=change["agent"], what=change["what"]):
                self.assertIsNone(fleetkit.read_back(change))


if __name__ == "__main__":
    unittest.main()
