"""Checks on hooks/mailnames.py: a letter's and a run request's filename, with the task's ID in it (V4, CO-10).

    <date>-<sender>[-<t212 or wo27>]-<slug>.md      (v2.0.0, part 1, K3)

v18.7 (K1.4): the factory's MCP server imports these (one copy); its letter writer's slug must agree.
"""
import sys
import unittest

from test_agents import REPO

sys.path.insert(0, str(REPO / "hooks"))
import mailnames  # noqa: E402
import names  # noqa: E402


def mailroom_module():
    """The slug the server's one writer makes (factory_mcp/letterfile.py, standard library only, shared with the
    monitor's Reply). v18.7 (K1.4): the patterns themselves are mailnames' alone; the server imports them."""
    import importlib.util
    import types
    spec = importlib.util.spec_from_file_location("letterfile", REPO / "factory_mcp" / "letterfile.py")
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)
    module = types.ModuleType("server_names")
    module._slugify = writer.slugify
    return module


NAMES = {
    # name: (sender, task, wo, slug), or None when it is not a letter's name
    "2026-10-29-pipes-t2-attachment-size-limit.md": ("pipes", "t2", None, "attachment-size-limit"),
    "2026-10-29-pipes-wo7-done.md": ("pipes", None, 7, "done"),
    "2026-10-29-orchestrator-p1-mail-relay-ready-for-review.md": ("orchestrator", None, None, "p1-mail-relay-ready-for-review"),
    "2026-10-29-claude_design-a-question.md": ("claude_design", None, None, "a-question"),
    "2026-10-29-pipes-t2-done-2.md": ("pipes", "t2", None, "done-2"),       # the mailroom's second of a name
    "2026-10-29-work_room-t12-x.md": ("work_room", "t12", None, "x"),
    "2026-10-29-pipes-t2-wo7-done.md": None,                                # one of the two: the order says its task
    "2026-10-29-pipes-t2.md": None,                                         # no slug
    "2026-10-29-t2-done.md": None,                                          # no sender
    "2026-10-29-pipes-fix-t3.md": None,                                     # a slug's word that reads as a task
    "2026-10-29-pipes-run57-denied.md": None,                               # only a task or an order is named so
    "2026-10-29-pipes-clock-t2-done.md": None,                              # the first generation's
    "2026-10-29-pipes-clock-t2-wo-7-done.md": None,
    "2026-10-29-pipes-.md": None,
    "2026-10-29-Pipes-done.md": None,
    "2026-10-29-pipes-done.txt": None,
    "26-10-29-pipes-done.md": None,
}


class OneCopy(unittest.TestCase):
    def test_the_server_keeps_no_copy_of_its_own(self):
        """v18.7 (K1.4): the factory's MCP server names letters by hooks/mailnames.py, the one copy."""
        import ast
        tree = ast.parse((REPO / "factory_mcp" / "server.py").read_text())
        own = [t.id for node in tree.body if isinstance(node, ast.Assign) for t in node.targets
               if getattr(t, "id", None) in ("TASK_WORD", "TASK_RE", "LETTER_RE")]
        self.assertEqual(own, [])
        self.assertIn("import mailnames", (REPO / "factory_mcp" / "server.py").read_text())


class TestParse(unittest.TestCase):
    def test_the_table(self):
        for name, want in NAMES.items():
            with self.subTest(name=name):
                got = mailnames.parse(name)
                self.assertEqual(None if got is None else (got["sender"], got["task"], got["wo"], got["slug"]), want)

    def test_the_date_comes_back(self):
        self.assertEqual(mailnames.parse("2026-10-29-pipes-t2-done.md")["date"], "2026-10-29")


class TestAbout(unittest.TestCase):
    """What a letter is about, by the names the board has now: a number says it, whatever the name was when it was sent."""
    KNOWN = names.Known(goals={"p1-clock": "p1-tick", "p1-tick": "p1-tick"}, tasks=["p1-t2-work_room"],
                        orders=["p1-t2-wo7-keep-old-store", "wo8-mail"])

    def about(self, slug):
        found = mailnames.about("2026-10-29-pipes-%s.md" % slug, self.KNOWN)
        return found["task"], found["order"], found["goal"]

    def test_a_task_an_order_and_a_goal(self):
        for slug, want in (("t2-done", ("p1-t2-work_room", None, None)),
                           ("wo7-done", ("p1-t2-work_room", "p1-t2-wo7-keep-old-store", None)),
                           ("wo8-done", (None, "wo8-mail", None)),
                           ("p1-tick-is-ready", (None, None, "p1-tick")),
                           ("p1-clock-is-ready", (None, None, "p1-tick")),          # the name it had
                           ("t9-done", ("t9", None, None)), ("wo9-done", (None, "wo9", None)), ("done", (None, None, None))):
            with self.subTest(slug=slug):
                self.assertEqual(self.about(slug), want)


class TestTheShape(unittest.TestCase):
    """K3: a name of the first generation is refused, and the refusal says the right shape."""

    def test_an_old_shape_letter_is_refused_with_the_right_shape(self):
        for name in ("2026-10-29-pipes-clock-t2-done.md", "2026-10-29-pipes-clock-t2-wo-%d-done.md" % 7,
                     "2026-10-29-pipes-wo-%d-done.md" % 7, "notes.md"):
            with self.subTest(name=name):
                self.assertIn("<date>-<your stem>[-<t212 or wo27>]-<what it is about>.md", mailnames.misshapen(name))

    def test_the_new_shape_is_not(self):
        for name in ("2026-10-29-pipes-t2-done.md", "2026-10-29-pipes-wo7-done.md", "2026-10-29-pipes-t-3-is-late.md",
                     "2026-10-29-pipes-done.md"):
            with self.subTest(name=name):
                self.assertIsNone(mailnames.misshapen(name))


class TestBuild(unittest.TestCase):
    def test_an_order_stands_for_its_task(self):
        for task in ("p1-t2-pipes", "t2"):
            self.assertEqual(mailnames.build("2026-10-29", "pipes", "Attachment size limit", task=task, wo=7),
                             "2026-10-29-pipes-wo7-attachment-size-limit.md")
            self.assertEqual(mailnames.build("2026-10-29", "pipes", "Attachment size limit", task=task),
                             "2026-10-29-pipes-t2-attachment-size-limit.md")
        self.assertEqual(mailnames.build("2026-10-29", "pipes", "done", wo="p1-t2-wo7-keep-old-store"), "2026-10-29-pipes-wo7-done.md")
        self.assertEqual(mailnames.build("2026-10-29", "pipes", "ready", task="p1-clock"), "2026-10-29-pipes-p1-clock-ready.md")
        self.assertEqual(mailnames.build("2026-10-29", "pipes", "done"), "2026-10-29-pipes-done.md")

    def test_a_word_of_a_slug_that_reads_as_a_number_is_split_so_the_name_stays_unambiguous(self):
        name = mailnames.build("2026-10-29", "pipes", "fix t3 before wo12 ships")
        self.assertEqual(name, "2026-10-29-pipes-fix-t-3-before-wo-12-ships.md")
        self.assertIsNone(mailnames.parse(name)["task"])

    def test_every_built_name_parses_back(self):
        for task in (None, "p1-t2-work_room", "p8b-t10-pipes"):
            for wo in (None, 1, 123):
                for slug in ("x", "Done: wo7 t3", "a  b", "wo7", "t2 t2 run5", "’", "word " * 60, "x" * 200, "t2-" * 40):
                    name = mailnames.build("2026-10-29", "pipes", slug, task=task, wo=wo)
                    with self.subTest(name=name):
                        got = mailnames.parse(name)
                        self.assertEqual((got["sender"], got["task"], got["wo"]),
                                         ("pipes", names.short(task) if task and not wo else None, wo))
                        self.assertIsNone(mailnames.misshapen(name))

    def test_a_letter_s_name_at_the_length_limit(self):
        """The longest of each part, with the -50 the mailroom may add: a file's name may be 255 bytes."""
        goal = names.goal("8b", "-".join(["a" * 9] * 4))
        for given in ({"task": goal}, {"wo": 99999}, {"task": "p8b-t99999-" + "s" * 40}):
            with self.subTest(given=given):
                name = mailnames.build("2026-10-29", "s" * 40, "a long subject " * 30, **given)
                self.assertLess(len(name) + len("-50"), 255)
                again = mailnames.parse(name[:-3] + "-50.md")
                self.assertEqual({k: v for k, v in again.items() if k != "slug"},
                                 {k: v for k, v in mailnames.parse(name).items() if k != "slug"})

    def test_refusals(self):
        for kwargs in ({"task": "clock"}, {"task": "clock-t2"}, {"task": "p1-t2-pipes-tests"},
                       {"task": "wo7"}, {"wo": 0}, {"wo": -1}, {"wo": "t2"}, {"wo": "wo-7"}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    mailnames.build("2026-10-29", "pipes", "x", **kwargs)
        for sender in ("Pipes", "pi-pes", "", "t2"):
            with self.subTest(sender=sender):
                with self.assertRaises(ValueError):
                    mailnames.build("2026-10-29", sender, "x")


class TestTheMailroomAgrees(unittest.TestCase):
    def test_the_same_slugs(self):
        m = mailroom_module()
        for text in ("Fix t3 before g12 ships", "Done: wo-7, all green", "’quoted’ and `ticked`", "", "x" * 200):
            with self.subTest(text=text):
                self.assertEqual(m._slugify(text), mailnames.slugify(text))


if __name__ == "__main__":
    unittest.main()
