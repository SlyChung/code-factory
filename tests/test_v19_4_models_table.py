"""v19.4 (K6): one table in docs/build/factory.toml.md lists every subagent, its type and its default model, and it
says what the definitions the kit installs say: each type's subagents (hooks/factory_config.py, SUBAGENTS_BY_TYPE),
each one's `model:` line in the file it is copied from (subagent_source).

    python3 -m unittest discover -s tests -p 'test_v19_4_models_table.py'
"""
import os
import re
import sys
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "hooks"))
import factory_config  # noqa: E402

ROW = re.compile(r"^\| (\w+) \| `([a-z-]+)` \| (\w+) \|$")


def table():
    with open(os.path.join(KIT, "docs", "build", "factory.toml.md"), encoding="utf-8") as h:
        text = h.read()
    part = text.split("### Every subagent and its default model (v19.4)", 1)[1].split("\n## ", 1)[0]
    return [ROW.match(l).groups() for l in part.splitlines() if ROW.match(l)]


def model_line(path):
    with open(path, encoding="utf-8") as h:
        head = h.read().split("---", 2)[1]       # the front matter
    found = re.findall(r"^model: *(\S+)$", head, re.M)
    return found[0] if len(found) == 1 else None


class TheTable(unittest.TestCase):
    def test_every_subagent_is_listed_once_with_its_definition_s_model(self):
        want = []
        for kind, names in factory_config.SUBAGENTS_BY_TYPE.items():
            for name in names:
                path = os.path.join(KIT, "agents", factory_config.subagent_source(kind, name))
                want.append((kind, name, model_line(path)))
        got = table()
        self.assertEqual(len(got), len(set(got)), "a row listed twice")
        self.assertEqual(sorted(got), sorted(want))

    def test_the_design_s_models(self):
        got = {(k, n): m for k, n, m in table()}
        for kind in ("trade", "inspector"):
            self.assertEqual(got[(kind, "scout")], "haiku")
        self.assertEqual(got[("trade", "triage")], "haiku")
        for name in ("test-maker", "implementation", "review"):
            self.assertEqual(got[("trade", name)], "inherit", "the trade's own model")
        self.assertEqual((got[("vault", "reader")], got[("vault", "mail-clerk")], got[("vault", "scribe")]),
                         ("haiku", "haiku", "sonnet"))
        self.assertEqual(got[("inspector", "order-inspector")], "inherit", "v22.2: the inspector's own model")
        self.assertEqual(got[("inspector", "phase-checker")], "inherit", "v22.3: and the phase-checker's")
        self.assertEqual((got[("inspector", "test-inspector")], got[("inspector", "test-runner")],
                          got[("inspector", "code-checker")], got[("trade", "housekeeper")], got[("trade", "log-reader")]),
                         ("opus", "haiku", "sonnet", "sonnet", "haiku"))


if __name__ == "__main__":
    unittest.main()
