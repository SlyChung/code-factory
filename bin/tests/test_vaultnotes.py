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
        kit = sorted(n for n in names if n not in sys.stdlib_module_names)
        # v19.1 (K7): a board note is read from the board's record, through bin/board.py, which sits beside it and is
        # itself standard library only (but for this module): the collector imports both from bin/.
        # v2.0.0 (K2): and hooks/names.py, which builds and reads every name, standard library only too
        self.assertEqual(kit, ["board", "names"])
        tree = ast.parse(open(os.path.join(BIN, "board.py")).read())
        theirs = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                theirs |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                theirs.add(node.module.split(".")[0])
        self.assertEqual(sorted(n for n in theirs if n not in sys.stdlib_module_names and n not in (
            "vaultnotes", "fleetlib", "fleetcheck", "floor",
            "theloop", "fleetruns", "mailnames", "unplanned", "halt", "projectversion",
            "places", "score", "localtime", "inspections", "closing", "names", "fleetkit", "runnumbers", "specreqs", "spaces", "versions", "copies", "order_copies", "rulings", "shortorders", "sorting", "takein")), [])     # v19.2: inside the commands' functions
        # v21.2 (K1): the job list's score is read through bin/score.py and bin/places.py, inside board's functions;
        # the collector reaches both, so their tops are standard library
        for name in ("score", "places"):
            tree = ast.parse(open(os.path.join(BIN, name + ".py")).read())
            top = {a.name.split(".")[0] for node in tree.body if isinstance(node, ast.Import) for a in node.names}
            top |= {n.module.split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom) and n.level == 0}
            self.assertLessEqual({n for n in top if n not in sys.stdlib_module_names}, {"names"}, name)     # v2.0.0: hooks/names.py
        # V20, the halt (H4): board's held limit leaves the halt out through bin/halt.py, whose top is standard library
        tree = ast.parse(open(os.path.join(BIN, "halt.py")).read())
        top = {a.name.split(".")[0] for node in tree.body if isinstance(node, ast.Import) for a in node.names}
        top |= {n.module.split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom) and n.level == 0}
        self.assertEqual(sorted(n for n in top if n not in sys.stdlib_module_names), [])
        # v19.3 (K3, K9): the unplanned board, which board reads to work out a goal's state, is standard library only
        # but for board and the note parser
        tree = ast.parse(open(os.path.join(BIN, "unplanned.py")).read())
        its = {a.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names}
        its |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level == 0}
        self.assertEqual(sorted(n for n in its if n not in sys.stdlib_module_names), ["board", "closing", "names", "vaultnotes"])
        # v22.3: and the two lists, whose top is board and the note parser too
        tree = ast.parse(open(os.path.join(BIN, "closing.py")).read())
        top = {a.name.split(".")[0] for node in tree.body if isinstance(node, ast.Import) for a in node.names}
        self.assertEqual(sorted(n for n in top if n not in sys.stdlib_module_names), ["board", "names", "specreqs", "vaultnotes"])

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
        goal = ('---\ntype: goal\nid: p1-clock1\nspec: ["[[The Tick Clock]]"]\ntarget: 2026-11\nafter: []\nstate: working\n'
                'started: 2026-10-20\ntags: [goal]\n---\n\n# p1-clock1 · The system runs off one clock\n\n## Requirements\n\n'
                '- No scheduled job remains outside the clock. ^p1-clock1-r1\n')
        g = vaultnotes.parse_goal(goal, "p1-clock1")
        self.assertEqual((g["title"], g["state"], [r["id"] for r in g["requirements"]]),
                         ("The system runs off one clock", "working", ["p1-clock1-r1"]))
        task = ('---\ntype: task\nid: p1-t2-builders\ngoal: "[[p1-clock1]]"\nbuilds: ["[[The Tick Clock#^clock-store-commits]]"]\n'
                'component: store\nwaits_for: ["[[p1-t1-builders]]"]\nrank: 2\nstate: open\ntags: [task]\n---\n\n'
                '# p1-t2-builders · The store commits each tick\n\n## Requirements\n\n'
                '- A crash between ticks loses at most one tick. ^t2-r3\n  run:: owner · needs root\n')
        t = vaultnotes.parse_task(task, "p1-t2-builders")
        self.assertEqual(t["builds"], [{"page": "The Tick Clock", "block": "clock-store-commits"}])
        self.assertEqual(t["requirements"][0]["owner_run"], True)
        with self.assertRaises(vaultnotes.Malformed):
            vaultnotes.parse_task(task.replace("rank: 2", "rank: two"), "p1-t2-builders")
        self.assertIsNone(t["requirements"][0]["check"])

    def test_a_requirement_that_names_the_vault_check(self):
        # v12, K4: `check:: vault · <path> · <path>` under a requirement, in place of a test
        import vaultnotes
        chore = ('---\ntype: chore\nid: p1-t6-builders\ngoal: "[[p1-clock2]]"\nrank: 4\nstate: open\ntags: [chore]\n---\n\n'
                 '# p1-t6-builders · The clock pages in the spec format\n\n## Requirements\n\n'
                 '- Specs/The Tick Clock.md passes the vault check. ^t6-r1\n  check:: vault · Specs/The Tick Clock.md\n'
                 '- Both clock pages pass the vault check. ^t6-r2\n'
                 '  check:: vault · Specs/The Tick Clock.md · Specs/Interfaces/Store to Ledger.md\n'
                 '- The glossary names every term. ^t6-r3\n')
        reqs = vaultnotes.parse_task(chore, "p1-t6-builders")["requirements"]
        self.assertEqual([r["check"] for r in reqs], [["Specs/The Tick Clock.md"],
                                                      ["Specs/The Tick Clock.md", "Specs/Interfaces/Store to Ledger.md"], None])
        # v13, the review of #4, item 5: a bare `check:: vault` is the whole vault, as the command with no path is
        bare = vaultnotes.parse_task(chore.replace("check:: vault · Specs/The Tick Clock.md\n", "check:: vault\n"), "p1-t6-builders")
        self.assertEqual(bare["requirements"][0]["check"], [])
        with self.assertRaises(vaultnotes.Malformed):
            vaultnotes.parse_task(chore.replace("check:: vault · Specs/The Tick Clock.md\n", "check:: lint\n"), "p1-t6-builders")

    def test_a_goal_carrying_a_bare_vault_check(self):
        import vaultnotes
        goal = ('---\ntype: goal\nid: p1-clock2\nspec: []\ntarget: 2026-11\nafter: []\nstate: working\ntags: [goal]\n---\n\n'
                '# p1-clock2 · The vault is in shape\n\n## Requirements\n\n'
                '- The whole vault passes the vault check. ^p1-clock2-r1\n  check:: vault\n')
        self.assertEqual([r["check"] for r in vaultnotes.parse_goal(goal, "p1-clock2")["requirements"]], [[]])


if __name__ == "__main__":
    unittest.main()
