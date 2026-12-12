#!/usr/bin/env python3
"""The review of #27 (v17.6), items 2 and 3, the first commits of v17.7's pull request.

  2  the vault's readers read the vault's pages only: the read hook holds them as the vault, which reads no repository
     in a trade's crew (CODE_BLIND); neither definition names a repository as a place to look
  3  Sonnet is the vault's default for subagents, not a ceiling: the vault never names a model when it sends a reader
     (its charter), and the template denies the Agent tool's model where the CLI documents such a rule

    python3 -m unittest discover -s bin/tests -p 'test_review27.py'
"""
import os
import re
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(*rel):
    with open(os.path.join(KIT, *rel)) as h:
        return h.read()


class TheReadersReadTheVaultOnly(unittest.TestCase):
    def test_neither_definition_names_a_repository_as_a_place_to_look(self):
        # v19.3 (K5): the second-reader is the planner's now (agents/planner/); it names no repository either, and the
        # two lines about the vault's own pages are the vault's reader's alone
        for kind, name in (("vault", "reader"), ("planner", "second-reader")):
            text = read("agents", kind, name + ".md")
            head, body = text.split("---\n", 2)[1], text.split("---\n", 2)[2]
            flat = " ".join(body.replace("**", "").split())
            with self.subTest(definition=name):
                self.assertNotIn("repositor", head, "the description names no repository")
                self.assertIsNone(re.search(r"repositor(?:y|ies) (?:the brief names|the work will touch|by (?:its )?path)",
                                            flat))
                if kind == "vault":
                    self.assertIn("the vault's pages", flat)
                    # v19.7 (R0566, to code): the read hook holds the reader as the vault, which reads no code
                    self.assertNotIn("You read no repository in a trade's crew", flat)
                    self.assertIn("The read hook holds you as the vault, which reads no code.", flat)


class SonnetIsTheDefault(unittest.TestCase):
    def test_the_charter_never_names_a_model_when_sending_a_reader(self):
        text = read("agents", "vault", "charter.md")
        flat = " ".join(text.replace("**", "").split())
        section = flat.split("## Subagents", 1)[1].split("## ", 1)[0]
        self.assertIn("never name a model when you send one", section)
        self.assertLess(len(text.split()), 1500)

    def test_the_template_denies_a_model_named_at_the_spawn(self):
        # the CLI's permissions page: deny rules match a top-level input parameter, `Tool(param:value)`, with
        # `Agent(model:opus)` as its example and `*` a wildcard; `Agent(model:*)` never matches a call that names none
        import json
        settings = json.loads(read("agents", "vault", "settings.template.json"))
        self.assertIn("Agent(model:*)", settings["permissions"]["deny"])
        self.assertNotIn("Agent(model:*)", settings["permissions"]["allow"])

    def test_the_changelog_calls_it_a_default(self):
        entry = read("CHANGELOG.md").split("\n## v17.6\n", 1)[1].split("\n## v17.5\n", 1)[0]
        flat = " ".join(entry.split())
        self.assertNotIn("a ceiling", flat)
        self.assertIn("the vault's default for subagents", flat)


if __name__ == "__main__":
    unittest.main()
