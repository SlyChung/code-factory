#!/usr/bin/env python3
"""Tests for bin/vaultnotes.py, the one parser of the vault's formats (v12, K1).

The monitor's board source and `factory check vault` read the vault's notes as method/spec-system.md writes them. They
must not read them two ways, so the parsing lives in vaultnotes and the collector imports it. The collector's own
behaviour is pinned by its tests in monitor/tests/, unchanged.

    python3 -m unittest discover -s bin/tests -p 'test_vaultnotes.py'
"""
import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
COLLECTOR = os.path.join(KIT, "monitor", "collector")
sys.path.insert(0, BIN)

SHARED = ("Malformed", "read_note", "front_matter", "link", "board_id", "title_and_requirements", "parse_goal",
          "parse_task", "parse_spec_page", "parse_result", "parse_conformance")


class OneParser(unittest.TestCase):
    def test_the_module_is_standard_library_only(self):
        path = os.path.join(BIN, "vaultnotes.py")
        self.assertTrue(os.path.isfile(path), "bin/vaultnotes.py holds the vault's parser")
        tree = ast.parse(open(path).read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add(node.module.split(".")[0])
        self.assertEqual(sorted(n for n in names if n not in sys.stdlib_module_names), [])

    def test_the_board_source_parses_with_it_and_defines_no_parser_of_its_own(self):
        import vaultnotes
        source = open(os.path.join(COLLECTOR, "board_source.py")).read()
        defined = {n.name for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        self.assertEqual(sorted(defined & set(SHARED)), [], "board_source.py parses nothing itself")
        sys.path.insert(0, COLLECTOR)
        try:
            import board_source
        finally:
            sys.path.remove(COLLECTOR)
        for name in ("Malformed", "read_note", "link", "parse_goal", "parse_task", "parse_spec_page", "parse_conformance"):
            with self.subTest(name=name):
                self.assertIs(getattr(board_source, name), getattr(vaultnotes, name))

    def test_a_goal_and_a_task_parse(self):
        import vaultnotes
        goal = ('---\ntype: goal\nid: clock-g1\nspec: ["[[The Tick Clock]]"]\ntarget: 2026-11\nafter: []\nstate: working\n'
                'started: 2026-10-20\ntags: [goal]\n---\n\n# clock-g1 · The system runs off one clock\n\n## Requirements\n\n'
                '- No scheduled job remains outside the clock. ^clock-g1-r1\n')
        g = vaultnotes.parse_goal(goal, "clock-g1")
        self.assertEqual((g["title"], g["state"], [r["id"] for r in g["requirements"]]),
                         ("The system runs off one clock", "working", ["clock-g1-r1"]))
        task = ('---\ntype: task\nid: clock-t2\ngoal: "[[clock-g1]]"\nbuilds: ["[[The Tick Clock#^clock-store-commits]]"]\n'
                'component: store\nwaits_for: ["[[clock-t1]]"]\nrank: 2\nstate: open\ntags: [task]\n---\n\n'
                '# clock-t2 · The store commits each tick\n\n## Requirements\n\n'
                '- A crash between ticks loses at most one tick. ^clock-t2-r3\n  run:: owner · needs root\n')
        t = vaultnotes.parse_task(task, "clock-t2")
        self.assertEqual(t["builds"], [{"page": "The Tick Clock", "block": "clock-store-commits"}])
        self.assertEqual(t["requirements"][0]["owner_run"], True)
        with self.assertRaises(vaultnotes.Malformed):
            vaultnotes.parse_task(task.replace("rank: 2", "rank: two"), "clock-t2")


if __name__ == "__main__":
    unittest.main()
