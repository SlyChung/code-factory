"""Checks on agents/: the bases, the templates, the caps and the deny-list.

Run from the repository root: python3 -m unittest discover -s tests
"""
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
AGENTS = REPO / "agents"

TYPES = ("vault", "orchestrator", "inspector", "trade", "specialist", "millwright")
IMPORT_LINE = "@{{roots}}/{{stem}}.md"

# The BRIEF's defaults, which agents/README.md must state.
DEFAULTS = {
    "vault": ("opus", 400000),
    "orchestrator": ("sonnet", 400000),
    "inspector": ("sonnet", 400000),
    "trade": ("sonnet", 500000),
    "specialist": ("sonnet", 400000),
    "millwright": ("sonnet", 400000),
}

CHARTER_WORDS = 1500  # a charter loads at session start
ALARM = "A broken import gives you no rules at all and nothing says so."

# Folders that must carry nothing project-specific. Each milestone adds its own.
GENERIC_DIRS = ("agents", "method", "mail", "hooks", "bin", "mailroom", "monitor")
# The monitor's design package is a read-only record of the approved design, with the first project's
# sample data in it; M7's history sweep decides its fate (docs/build/OPEN.md, Q7).
GENERIC_EXCLUDE = (":(exclude)monitor/design",)


def words(path):
    return len(path.read_text().split())


def deny_patterns():
    """Committed shapes, plus literal values from the local file and the CI secret."""
    pats = []
    for line in (REPO / "tests" / "denylist.txt").read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            pats.append(re.compile(line.strip(), re.IGNORECASE))
    literals = []
    local = REPO / ".denylist.local"
    if local.exists():
        literals += local.read_text().splitlines()
    literals += os.environ.get("FACTORY_DENYLIST", "").splitlines()
    for lit in literals:
        if lit.strip() and not lit.lstrip().startswith("#"):
            pats.append(re.compile(re.escape(lit.strip()), re.IGNORECASE))
    return pats


def template_files():
    return [p for p in AGENTS.rglob("*") if p.is_file() and p.name != "charter.md"]


class TestLayout(unittest.TestCase):
    def test_every_type_has_its_files(self):
        for t in TYPES:
            for name in ("charter.md", "CLAUDE.md", "settings.template.json"):
                with self.subTest(type=t, file=name):
                    self.assertTrue((AGENTS / t / name).is_file())
        self.assertTrue((AGENTS / "trade" / "crew.md").is_file())
        self.assertTrue((AGENTS / "component" / "CLAUDE.md").is_file())
        self.assertTrue((AGENTS / "overlay.md").is_file())

    def test_agent_claude_md_is_one_import_line(self):
        for t in TYPES:
            lines = (AGENTS / t / "CLAUDE.md").read_text().splitlines()
            with self.subTest(type=t):
                self.assertEqual(lines[0], IMPORT_LINE)
                if t != "specialist":
                    self.assertEqual(len(lines), 1, "only the specialist adds its description")

    def test_overlay_imports_the_charter_first(self):
        first = (AGENTS / "overlay.md").read_text().splitlines()[0]
        self.assertEqual(first, "@{{kit}}/agents/{{type}}/charter.md")

    def test_no_import_path_has_a_space(self):
        for p in AGENTS.rglob("*.md"):
            for n, line in enumerate(p.read_text().splitlines(), 1):
                if line.startswith("@"):
                    with self.subTest(file=str(p.relative_to(REPO)), line=n):
                        self.assertNotIn(" ", line)


class TestCharters(unittest.TestCase):
    def test_under_the_session_start_cap(self):
        for t in TYPES:
            n = words(AGENTS / t / "charter.md")
            with self.subTest(type=t, words=n):
                self.assertLess(n, CHARTER_WORDS)

    def test_ends_with_the_broken_import_alarm(self):
        for t in TYPES:
            text = (AGENTS / t / "charter.md").read_text()
            with self.subTest(type=t):
                self.assertIn(ALARM, text.strip().splitlines()[-2] + text.strip().splitlines()[-1])

    def test_says_crew_not_specialist_for_a_subagent(self):
        # "specialist" names an agent type; a subagent is a crew.
        for t in ("trade", "orchestrator"):
            text = (AGENTS / t / "charter.md").read_text()
            with self.subTest(type=t):
                self.assertNotRegex(text, r"(?i)brief a specialist|choose[s]? (the|your own) specialist")


class TestSettings(unittest.TestCase):
    def load(self, t):
        return json.loads((AGENTS / t / "settings.template.json").read_text())

    def test_parse_and_take_model_and_context_from_placeholders(self):
        for t in TYPES:
            s = self.load(t)
            with self.subTest(type=t):
                self.assertEqual(s["model"], "{{model}}")
                self.assertEqual(s["autoCompactWindow"], "{{context}}")

    def test_hooks_come_from_the_factory_hooks_folder(self):
        for t in TYPES:
            text = (AGENTS / t / "settings.template.json").read_text()
            with self.subTest(type=t):
                self.assertNotIn("_tools", text)
                self.assertIn("{{hooks}}/usage_gate/statusline_meter.py", text)

    def test_drain_on_every_agent_with_a_mailbox(self):
        for t in TYPES:
            s = self.load(t)
            with self.subTest(type=t):
                if t == "millwright":
                    self.assertNotIn("hooks", s)
                else:
                    cmd = s["hooks"]["Stop"][0]["hooks"][0]["command"]
                    self.assertEqual(cmd, "{{hooks}}/drain_inbox/drain-inbox.sh {{stem}}")

    def test_committers_cannot_commit_all(self):
        for t in ("trade", "specialist"):
            perms = self.load(t)["permissions"]
            with self.subTest(type=t):
                self.assertIn("Bash(git commit *)", perms["allow"])
                self.assertIn("Bash(git commit -a*)", perms["deny"])
                self.assertIn("Bash(git commit --all*)", perms["deny"])

    def test_only_the_trade_spawns_crews(self):
        for t in TYPES:
            allow = self.load(t)["permissions"]["allow"]
            with self.subTest(type=t):
                self.assertEqual("Agent(crew)" in allow, t == "trade")


class TestReadme(unittest.TestCase):
    def test_defaults_table_matches_the_brief(self):
        text = (AGENTS / "README.md").read_text()
        for t, (model, ctx) in DEFAULTS.items():
            with self.subTest(type=t):
                self.assertRegex(text, r"\| %s \| %s \| %d \|" % (t, model, ctx))

    def test_every_placeholder_is_documented(self):
        readme = (AGENTS / "README.md").read_text()
        used = set()
        for p in template_files():
            used |= set(re.findall(r"\{\{(\w+)\}\}", p.read_text()))
        # The component template's own two are filled by fleet-agent-new from the repository, not the toml.
        used -= {"component", "test_command"}
        for name in sorted(used):
            with self.subTest(placeholder=name):
                self.assertIn("{{%s}}" % name, readme)


class TestCrew(unittest.TestCase):
    def test_front_matter(self):
        text = (AGENTS / "trade" / "crew.md").read_text()
        head = text.split("---")[1]
        self.assertIn("name: crew", head)
        self.assertIn("model: inherit", head)
        self.assertIn("omitClaudeMd: true", head)
        self.assertIn("hooks: {}", head)


class TestDenylist(unittest.TestCase):
    def test_generic_folders_name_no_project_or_person(self):
        pats = deny_patterns()
        self.assertGreater(len(pats), 0)
        # What git would commit: tracked files and new ones not ignored. A build artefact such as a .pyc
        # carries the absolute path it was compiled at, and is never committed.
        listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "--cached", "--others", "--exclude-standard", "--"]
                                + list(GENERIC_DIRS) + list(GENERIC_EXCLUDE), capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertTrue(listed)
        for rel in listed:
            p = REPO / rel
            if not p.is_file():
                continue
            for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
                for pat in pats:
                    # Name the file, line and pattern number; never print a literal value.
                    with self.subTest(file=rel, line=n, pattern=pats.index(pat)):
                        self.assertIsNone(pat.search(line))


if __name__ == "__main__":
    unittest.main()
