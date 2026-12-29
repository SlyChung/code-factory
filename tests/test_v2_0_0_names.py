#!/usr/bin/env python3
"""v2.0.0 (part 1, K2): hooks/names.py builds and reads every name; no other file holds a name's pattern."""
import os
import re
import sys
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "hooks"))
import names  # noqa: E402


class Names(unittest.TestCase):
    def test_each_kind_is_built_and_read_back(self):
        task = names.task("3", 212, "work_room")
        self.assertEqual(task, "p3-t212-work_room")
        got = {
            "p3-clock": ("goals", "p3-clock"), task: ("tasks", "t212"),
            names.order(27, "keep old store", task): ("orders", "wo27"), names.order(28, "mail"): ("orders", "wo28"),
            names.beside("questions", 44, task): ("questions", "q44"), names.beside("runs", 12, task): ("runs", "run12"),
            names.beside("gaps", 115, task): ("gaps", "gap115"), names.beside("gaps", 9, phase_="8b"): ("gaps", "gap9"),
            names.beside("gaps", 9, "p3-clock"): ("gaps", "gap9")}
        self.assertEqual(list(got), ["p3-clock", "p3-t212-work_room", "p3-t212-wo27-keep-old-store", "wo28-mail", "p3-t212-q44",
                                     "p3-t212-run12", "p3-t212-gap115", "p8b-gap9", "p3-gap9"])
        for name, (kind, short) in got.items():
            self.assertEqual((names.kind_of(name), names.short(name)), (kind, short), name)
            self.assertEqual(names.kind_of(short), kind)

    def test_a_stale_label_finds_its_item_by_number(self):
        ids = ["p3-t2-builders", "p3-t21-work_room", "p4-t212-builders"]
        for said in ("t21", "p3-t21-readers", "p9-t21-work_room", "p3-t21-work_room"):
            self.assertEqual(names.find(ids, "tasks", said), "p3-t21-work_room", said)
        self.assertIsNone(names.find(ids, "tasks", "t3"))
        self.assertEqual(names.find(["p3-t2-wo7-old-words"], "orders", "wo7-new-words"), "p3-t2-wo7-old-words")

    def test_the_kit_never_says_add_order_without_what_the_order_does(self):
        said = re.compile(r"add order <task> (?!<what-it-does)\S+")
        for folder in ("agents", "bin", "hooks", "mail", "method", "monitor/collector"):
            for top, dirs, files in os.walk(os.path.join(KIT, folder)):
                dirs[:] = [d for d in dirs if d not in ("tests", "__pycache__")]
                for f in files:
                    if f.endswith((".md", ".py", ".toml")):
                        with open(os.path.join(top, f), encoding="utf-8") as h:
                            self.assertIsNone(said.search(h.read()), os.path.join(top, f))

    def test_a_task_said_by_its_number_alone_gives_no_half_a_name(self):
        for made in (names.beside("runs", 57, "t212"), names.beside("gaps", 5, "t212"), names.order(27, "keep it", "t212")):
            self.assertIsNotNone(names.kind_of(made), made)
        self.assertEqual(names.beside("runs", 57, "t212"), "run57")

    def test_no_name_reads_as_another_kind(self):
        for text in ("p3-t212-wo27-keep-old-store", "p3-t212-q44", "p3-t212-run12"):
            self.assertIsNone(names.number_in("tasks", text), text)
        self.assertIsNone(names.kind_of("clock-t2"), "the first generation's")
        self.assertIsNone(names.kind_of("wo-27"))
        self.assertFalse(names.GOAL_RE.fullmatch("p3-t2-clock-r1"))
        for words in ("t2", "clock-wo7", "r1"):
            with self.assertRaises(ValueError):
                names.goal("3", words)

    def test_phases_sort_as_they_are_done(self):
        self.assertEqual(sorted(["10", "9", "8b", "8", "p8c"], key=names.phase_key), ["8", "8b", "p8c", "9", "10"])
        for text, number in (("p8b", "8b"), ("phase 3", "3"), ("03", "3"), ("0", "0"), ("0.5", None), ("p3-clock", None), (None, None)):
            self.assertEqual(names.phase_number(text), number, text)
        self.assertEqual(names.filed_in("p8b-t2-builders"), "8b")

    def test_a_label_is_words(self):
        self.assertEqual(names.label("Keep the old store", least=2), "keep-the-old-store")
        for bad in ("one", "a b c d e f", "do wo7 again", "", "x" * 30 + " " + "y" * 30):
            with self.assertRaises(ValueError, msg=bad):
                names.label(bad, least=2)

    def test_requirements(self):
        self.assertEqual(names.requirement("p3-t212-work_room", 1), "t212-r1", "giving the task away changes none")
        self.assertEqual(names.requirement("p3-clock", 2), "p3-clock-r2")
        self.assertEqual(names.requirement_of("t212-r1"), ("t212", 1))
        self.assertEqual(names.requirement_of("p3-clock-r2"), ("p3-clock", 2))
        self.assertIsNone(names.requirement_of("clock-store-commits-r2"), "the spec's own")

    def test_names_in_a_text(self):
        self.assertEqual(names.in_text("p3-t2-work_room waits on wo7, p3-t2-q4 and [[p3-clock]]; not x-t3, wo-9 or t2-r1."),
                         ["p3-t2-work_room", "wo7", "p3-t2-q4", "p3-clock"])
        self.assertEqual((names.opening("wo27: write the tests"), names.opening("p3-t2-wo27-keep-it: go"), names.opening("look at wo27")),
                         (27, 27, None))


OLD = re.compile(r"\[tg\]|wo-(?:<n>|%[ds]|\[|\(|N\b)|-[tg](?:%d|\[0-9\]|<n>)|[\"'`(]gap-(?:%|<n>|\[|\(|\")|[\"'`( ]q-(?:%|<n>|\[|\()|R-(?:%[ds]|<n>|\[|\"|')|phase-%")
NEW = re.compile(r"\(\?:t\|(?:wo|g)|[\"'(^\\b-]\(?(?:t|wo|gap|run|q)\(?(?:\[0-9\]|\[1-9\]|\\d|%d)|p\[0-9\]|[\"'](?:wo|gap|run)[\"'] *\+")


class OnePlace(unittest.TestCase):
    def test_no_other_file_holds_a_names_pattern(self):
        found = []
        for top in ("bin", "hooks", "factory_mcp", "testing", os.path.join("monitor", "collector"), os.path.join("monitor", "static"),
                    os.path.join("monitor", "mod")):
            for at, folders, files in os.walk(os.path.join(KIT, top)):
                folders[:] = [f for f in folders if f not in ("tests", "test", "__pycache__", "node_modules")]
                for name in files:
                    path = os.path.join(at, name)
                    rel = os.path.relpath(path, KIT)
                    if not name.endswith((".py", ".js")) or rel == "hooks/names.py":
                        continue
                    with open(path, encoding="utf-8") as h:
                        found += ["%s:%d: %s" % (rel, n, line.strip()[:120]) for n, line in enumerate(h, 1)
                                  if OLD.search(line) or NEW.search(line)]
        self.assertEqual(found, [], "asked of hooks/names.py instead; a screen reads no name")


if __name__ == "__main__":
    unittest.main()
