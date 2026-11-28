"""Checks on hooks/mailnames.py: a letter's and a run request's filename, with the task's ID in it (V4, CO-10).

    <date>-<sender>[-<task>][-wo-<n>]-<slug>.md

The mailroom keeps its own copy of the patterns (it imports nothing from the kit); they must agree.
"""
import sys
import unittest

from test_agents import REPO

sys.path.insert(0, str(REPO / "hooks"))
import mailnames  # noqa: E402


def mailroom_module():
    """The mailroom's TASK_RE and LETTER_RE, read from its source (loading the server needs its settings), and the slug
    its writer makes."""
    import ast
    import re
    import types
    source = (REPO / "factory_mcp" / "server.py").read_text()
    tree = ast.parse(source)
    picked = [node for node in tree.body
              if (isinstance(node, ast.Assign) and any(getattr(t, "id", None) in ("TASK_WORD", "TASK_RE", "LETTER_RE")
                                                       for t in node.targets))
              or (isinstance(node, ast.FunctionDef) and node.name == "_slugify")]
    module = types.ModuleType("mailroom_patterns")
    module.re = re
    exec(compile(ast.Module(body=picked, type_ignores=[]), "server.py", "exec"), module.__dict__)
    # v17.1 (K5): the slug is made by the mailroom's one writer, factory_mcp/letterfile.py (standard library only)
    import importlib.util
    spec = importlib.util.spec_from_file_location("letterfile", REPO / "factory_mcp" / "letterfile.py")
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)
    module._slugify = writer.slugify
    return module


NAMES = {
    # name: (sender, task, wo, slug), or None when it is not a letter's name
    "2026-10-29-pipes-clock-t2-wo-7-attachment-size-limit.md": ("pipes", "clock-t2", 7, "attachment-size-limit"),
    "2026-10-29-pipes-clock-t2-attachment-size-limit.md": ("pipes", "clock-t2", None, "attachment-size-limit"),
    "2026-10-29-orchestrator-mail-relay-g3-ready-for-review.md": ("orchestrator", "mail-relay-g3", None, "ready-for-review"),
    "2026-10-29-pipes-wo-7-done.md": ("pipes", None, 7, "done"),               # a v9 name: no task
    "2026-10-29-claude_design-a-question.md": ("claude_design", None, None, "a-question"),
    "2026-10-29-pipes-clock-t2-done-2.md": ("pipes", "clock-t2", None, "done-2"),   # the mailroom's second of a name
    "2026-10-29-t2-clock-t5-x.md": ("t2", "clock-t5", None, "x"),            # a stem may look like a task word
    "2026-10-29-pipes-clock-t2.md": ("pipes", None, None, "clock-t2"),       # no slug after it: not a task
    "2026-10-29-pipes-.md": None,
    "2026-10-29-Pipes-done.md": None,
    "2026-10-29-pipes-done.txt": None,
    "26-10-29-pipes-done.md": None,
}


class TestParse(unittest.TestCase):
    def test_the_table(self):
        for name, want in NAMES.items():
            with self.subTest(name=name):
                got = mailnames.parse(name)
                self.assertEqual(None if got is None else (got["sender"], got["task"], got["wo"], got["slug"]), want)

    def test_the_date_comes_back(self):
        self.assertEqual(mailnames.parse("2026-10-29-pipes-clock-t2-done.md")["date"], "2026-10-29")


class TestBuild(unittest.TestCase):
    def test_task_then_order_then_slug(self):
        self.assertEqual(mailnames.build("2026-10-29", "pipes", "Attachment size limit", task="clock-t2", wo=7),
                         "2026-10-29-pipes-clock-t2-wo-7-attachment-size-limit.md")
        self.assertEqual(mailnames.build("2026-10-29", "pipes", "done"), "2026-10-29-pipes-done.md")

    def test_a_task_shaped_word_in_a_slug_is_split_so_the_name_stays_unambiguous(self):
        name = mailnames.build("2026-10-29", "pipes", "fix t3 before g12 ships")
        self.assertEqual(name, "2026-10-29-pipes-fix-t-3-before-g-12-ships.md")
        self.assertIsNone(mailnames.parse(name)["task"])

    def test_every_built_name_parses_back(self):
        for task in (None, "clock-t2", "a-b-c-g10"):
            for wo in (None, 1, 123):
                for slug in ("x", "Done: wo-7 t3", "a  b"):
                    name = mailnames.build("2026-10-29", "pipes", slug, task=task, wo=wo)
                    with self.subTest(name=name):
                        got = mailnames.parse(name)
                        self.assertEqual((got["sender"], got["task"], got["wo"]), ("pipes", task, wo))

    def test_refusals(self):
        for kwargs in ({"task": "Clock-T2"}, {"task": "clock"}, {"task": "t2"}, {"task": "clock-t2-wo"},
                       {"task": "a-t1-t2"}, {"wo": 0}, {"wo": -1}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    mailnames.build("2026-10-29", "pipes", "x", **kwargs)
        for sender in ("Pipes", "pi-pes", ""):
            with self.subTest(sender=sender):
                with self.assertRaises(ValueError):
                    mailnames.build("2026-10-29", sender, "x")


class TestTheMailroomAgrees(unittest.TestCase):
    def test_the_same_patterns(self):
        m = mailroom_module()
        self.assertEqual(m.TASK_RE.pattern, mailnames.TASK_RE.pattern)
        self.assertEqual(m.LETTER_RE.pattern, mailnames.LETTER_RE.pattern)

    def test_the_same_slugs(self):
        m = mailroom_module()
        for text in ("Fix t3 before g12 ships", "Done: wo-7, all green", "’quoted’ and `ticked`", "", "x" * 200):
            with self.subTest(text=text):
                self.assertEqual(m._slugify(text), mailnames.slugify(text))


if __name__ == "__main__":
    unittest.main()
