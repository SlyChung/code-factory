#!/usr/bin/env python3
"""v18.3 (K1): two workers, shipped with the vault's type. Each starts empty (no CLAUDE.md, so not the vault's rules
page), has a fixed model, a turn limit, only the tools its job needs, and ends when it reports.

  scribe      Sonnet: writes or edits the vault pages and board notes its brief names, from what the brief gives; runs
              `factory check vault` on them; commits those paths when the check passes
  mail-clerk  Haiku: digests the vault's inbox; files the letters the brief names; places a letter whose full text the
              brief gives

Checked against Claude Code's documentation (code.claude.com/docs/en/sub-agents, 2026-11-25), never memory: the
frontmatter fields and their camelCase names (`name`, `description`, `tools`, `model`, `maxTurns`, `omitClaudeMd`,
`hooks`; a field the CLI does not know is ignored without an error, so a misspelt one would silently do nothing), the
model aliases, and `Agent(<name>)` permission rules.

    python3 -m unittest discover -s bin/tests -p 'test_v18_3_workers.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v17_6_subagents as S  # noqa: E402

KIT = S.KIT
# the documentation's frontmatter fields (sub-agents, "Supported frontmatter fields")
DOCUMENTED = {"name", "description", "tools", "disallowedTools", "model", "permissionMode", "maxTurns",
              "autoCompactWindow", "skills", "mcpServers", "hooks", "memory", "background", "omitClaudeMd", "effort",
              "isolation", "color", "initialPrompt", "experimental"}
MODELS = {"sonnet", "opus", "haiku", "fable", "inherit"}
WORKERS = {"scribe": ("sonnet", ["Read", "Grep", "Glob", "Write", "Edit", "Bash"]),
           "mail-clerk": ("haiku", ["Read", "Grep", "Glob", "Write", "Bash", "SendMessage"])}


def kit_definitions():
    """Every subagent definition the kit ships: agents/<type>/<name>.md for each type's names."""
    sys.path.insert(0, os.path.join(KIT, "hooks"))
    import factory_config
    out = set()
    for kind in ("vault", "trade", "inspector"):
        for name in factory_config.subagents_of(kind):
            out.add(os.path.join(KIT, "agents", factory_config.subagent_source(kind, name)))
    return sorted(out)


class Definitions(unittest.TestCase):
    def test_each_worker_s_fields(self):
        for name, (model, tools) in WORKERS.items():
            with self.subTest(name=name):
                path = os.path.join(KIT, "agents", "vault", name + ".md")
                self.assertTrue(os.path.isfile(path), path)
                fm, text = S.front(path)
                self.assertEqual((fm["name"], fm["model"]), (name, model))
                self.assertEqual([t.strip() for t in fm["tools"].split(",")], tools, "only the tools its job needs")
                self.assertTrue(fm["maxTurns"].isdigit() and int(fm["maxTurns"]) > 0, "a turn limit")
                self.assertEqual(fm["omitClaudeMd"], "true", "it starts without the vault's rules page")
                self.assertNotIn("Agent", fm["tools"], "it sends no subagent of its own")
                self.assertIn("you end when you report", " ".join(text.lower().split()))

    def test_every_definition_uses_only_the_documented_fields(self):
        paths = kit_definitions()
        self.assertTrue(any(p.endswith("scribe.md") for p in paths) and any(p.endswith("mail-clerk.md") for p in paths))
        for path in paths:
            with self.subTest(path=os.path.relpath(path, KIT)):
                fm, _ = S.front(path)
                self.assertEqual(set(fm) - DOCUMENTED, set(), "a field the CLI does not know is silently ignored")
                self.assertIn(fm.get("model"), MODELS)
                self.assertTrue(fm.get("name") and ":" not in fm["name"] and fm.get("description"))

    def test_what_each_worker_never_does_and_how_it_reports(self):
        fm, text = S.front(os.path.join(KIT, "agents", "vault", "scribe.md"))
        flat = " ".join(text.replace("**", "").split()).lower()
        for needle in ("in your own words", "a path the brief did not name", "factory check vault",
                       "the paths you changed", "the check's own line", "the commit",
                       "leave the tree as you found it"):
            self.assertIn(needle, flat)
        fm, text = S.front(os.path.join(KIT, "agents", "vault", "mail-clerk.md"))
        flat = " ".join(text.replace("**", "").split()).lower()
        for needle in ("one line per waiting letter", "two lines at most", "never quote a personal-data value",
                       "you never write or change a letter's words", "a mailbox that is not the vault's",
                       "the paths you changed", "whether the poke went",
                       # the review of #36 (item 2): its lane cannot put things back; it reports, the vault puts back
                       "report what you filed and what you placed"):
            self.assertIn(needle, flat)

    def test_the_names_by_type(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        # v19.3 (K5): the second-reader moved to the planner
        self.assertEqual(factory_config.subagents_of("vault"), ("reader", "scribe", "mail-clerk"))


class Installed(S.Installed):
    def test_the_settings_allow_the_two_and_still_deny_the_rest(self):
        s = self.settings("vault")
        allow, deny = s["permissions"]["allow"], s["permissions"]["deny"]
        for name in ("reader", "scribe", "mail-clerk"):          # v19.3 (K5): the second-reader is the planner's
            self.assertIn("Agent(%s)" % name, allow)
        self.assertNotIn("Agent(second-reader)", allow)
        for name in S.BUILT_IN:
            self.assertIn("Agent(%s)" % name, deny)
        self.assertIn("Agent(model:*)", deny)

    def test_the_two_definitions_are_installed(self):
        for name in ("scribe", "mail-clerk"):
            self.assertTrue(os.path.isfile(self.P("vault", ".claude", "agents", name + ".md")), name)

    def test_a_factory_s_model_setting_reaches_each_definition(self):
        self.write_toml('\n[agents.vault]\ntype = "vault"\ndir = "vault"\n'
                        'subagent_models = { scribe = "haiku", mail-clerk = "sonnet" }\n')
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        for name, model in (("scribe", "haiku"), ("mail-clerk", "sonnet")):
            with open(self.P("vault", ".claude", "agents", name + ".md")) as h:
                self.assertIn("model: %s\n" % model, h.read(), name)


for _name in dir(S.Installed):
    if _name.startswith("test_"):
        setattr(Installed, _name, None)


if __name__ == "__main__":
    unittest.main()
