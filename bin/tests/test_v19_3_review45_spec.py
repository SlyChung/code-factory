#!/usr/bin/env python3
"""The owner's review of #45 (v19.3), K6 and K7: a change order is applied whole or changes nothing, byte for byte; it
reads a page's fenced code as code; it is applied once; and the requirement form sees every requirement a page holds.
The spec review (5): a kill between two pages leaves each old or whole, and the re-run names the uncommitted edit.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_spec.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_change_orders as T  # noqa: E402

CO = T.CO
letter, section = T.letter, T.section
EX = "  example:: when a tick has three observations, then one commit"


def RF():
    import reqform
    return reqform


class Spec(T.ChangeOrders):
    def write(self, rel, data):
        p = os.path.join(self.vault, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as h:
            h.write(data)

    def raw(self, rel=T.PAGE_REL):
        with open(os.path.join(self.vault, rel), "rb") as h:
            return h.read()

    def commit_all(self, msg="setup"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def status(self):
        return self.git("status", "--porcelain").stdout

    def refuse_commits(self):
        hooks = os.path.join(self.root, "nohooks")
        os.makedirs(hooks, exist_ok=True)
        with open(os.path.join(hooks, "pre-commit"), "w") as h:
            h.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(hooks, "pre-commit"), 0o755)
        self.git("config", "core.hooksPath", hooks)


class LineEndings(Spec):
    def test_a_crlf_page_keeps_its_line_endings_and_changes_only_what_the_order_says(self):
        self.write(T.PAGE_REL, T.PLANNED.replace("\n", "\r\n"))       # in place: a planned section (2026-12-04)
        self.commit_all("crlf")
        self.apply(letter(section(added=[T.ADDED])))
        self.assertNotIn(b"\n", self.raw().replace(b"\r\n", b""))
        stat = self.git("diff", "--numstat", "HEAD~1", "HEAD").stdout.split()
        self.assertEqual(stat[:2], ["2", "0"], "two lines added, none rewritten")

    def test_a_refused_commit_puts_a_crlf_page_back_byte_for_byte(self):
        self.write(T.PAGE_REL, T.PAGE.replace("\n", "\r\n"))
        self.commit_all("crlf")
        self.refuse_commits()
        before = self.raw()
        with self.assertRaises(CO().Refused):
            self.apply(letter(section(added=[T.ADDED])))
        self.assertEqual(self.raw(), before)
        self.assertEqual(self.status(), "")


class FencedCode(Spec):
    def test_a_comment_in_a_fence_is_no_heading_and_an_added_item_lands_after_the_fence(self):
        page = T.PAGE + ("\n## Operating it\nstate:: planned ^clock-ops\n\nStart it:\n\n```sh\n"
                         "# start the store\nsystemctl start store\n```\n\nIt logs to the journal.\n")
        self.write(T.PAGE_REL, page)
        self.commit_all()
        add = ("- When the store starts, the store shall log one line. ^clock-ops-r1\n"
               "  example:: when the store starts, then the journal has one line")
        self.apply(letter(section(block="clock-ops", added=[add])))
        text = self.page()
        fence_end = text.index("```", text.index("```sh") + 3)
        self.assertGreater(text.index("^clock-ops-r1"), text.index("It logs to the journal."))
        self.assertGreater(text.index("^clock-ops-r1"), fence_end)

    def test_an_item_after_a_fence_is_seen_and_a_new_id_is_not_taken_twice(self):
        page = T.PAGE.replace("The bell rings on the hour.\n",
                              "The bell rings on the hour.\n\n```python\n# the bell's driver\nring()\n```\n")
        self.write(T.PAGE_REL, page)
        self.commit_all()
        add = ("- When the hour turns twice, the bell shall ring twice.\n"
               "  example:: when it is 14:00 then 15:00, then it rings twice")
        got = self.apply(letter(section(block="clock-bell", added=[add])))
        self.assertEqual(got["added"], ["clock-bell-r2"])
        self.assertEqual(self.page().count("^clock-bell-r1"), 1)

    def test_an_id_written_in_a_fence_is_never_given_to_a_new_item(self):
        page = T.PAGE.replace("The bell rings on the hour.\n",
                              "The bell rings on the hour. A requirement is written:\n\n```markdown\n"
                              "- When x happens, the bell shall ring. ^clock-bell-r2\n```\n")
        self.write(T.PAGE_REL, page)
        self.commit_all()
        add = ("- When the hour turns twice, the bell shall ring twice.\n"
               "  example:: when it is 14:00 then 15:00, then it rings twice")
        got = self.apply(letter(section(block="clock-bell", added=[add])))
        self.assertEqual(got["added"], ["clock-bell-r3"])


class Once(Spec):
    def test_the_same_change_order_applied_again_is_refused(self):
        name = self.file(letter(section(added=[T.ADDED.replace(" ^clock-store-commits-r4", "")],
                                        prose=[(None, "A tick is one minute.")])))
        CO().apply(self.config(), name, now=T.W.NOW)
        head = self.head()
        with self.assertRaises(CO().Refused) as got:
            CO().apply(self.config(), name, now=T.W.NOW)
        self.assertIn("applied already", str(got.exception))
        self.assertEqual(self.head(), head)
        self.assertEqual(self.page().count("A tick is one minute."), 1)

    def test_nor_from_handled(self):
        name = self.file(letter(section(added=[T.ADDED.replace(" ^clock-store-commits-r4", "")])))
        CO().apply(self.config(), name, now=T.W.NOW)
        src = os.path.join(self.root, "mail", name)
        dst = os.path.join(self.root, "mail", "keeper", "handled", os.path.basename(name))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.rename(src, dst)
        with self.assertRaises(CO().Refused):
            CO().apply(self.config(), os.path.basename(name), now=T.W.NOW)
        self.assertEqual(self.page().count("read its last commit first"), 1)


class Refusals(Spec):
    def test_a_page_left_half_written_is_named_before_anything_is_read(self):
        other = ("---\ntype: spec\n---\n\n# The Bell\n\n## Ringing\nstate:: planned ^bell-ring\n\n"
                 "- When the hour turns, the bell shall ring. ^bell-ring-r1\n"
                 "  example:: when it is 14:00, then the bell rings\n")
        self.write("Specs/The Bell.md", other)
        self.commit_all()
        self.write("Specs/The Bell.md", other.replace("## Ringing\nstate:: planned ^bell-ring\n", "## Ringing\n"))
        add2 = ("- When it is noon, the bell shall ring twelve times.\n"
                "  example:: when it is 12:00, then the bell rings twelve times")
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(added=[T.ADDED]) + "\n" + section(page="The Bell", block="bell-ring",
                                                                       added=[add2])))
        self.assertIn("Specs/The Bell.md has an edit not committed", str(got.exception))

    def test_a_block_id_twice_in_a_page_is_named(self):
        page = T.PAGE + "\n## Again\nstate:: planned ^clock-bell\n\n- When noon, the bell shall ring. ^clock-bell-r5\n" \
                        "  example:: when 12:00, then it rings\n"
        self.write(T.PAGE_REL, page)
        self.commit_all()
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(block="clock-bell", added=[T.ADDED.replace("clock-store-commits", "clock-bell")])))
        self.assertIn("^clock-bell is on more than one section", str(got.exception))

    def test_a_change_order_that_changes_nothing_says_so(self):
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(changed=[(T.R1, T.R1 + "  ")])))
        self.assertIn("changes nothing in the spec", str(got.exception))
        self.assertNotIn("nothing to commit", str(got.exception))

    def test_a_spec_page_that_is_a_link_is_refused(self):
        outside = os.path.join(self.root, "outside.md")
        with open(outside, "w") as h:
            h.write(T.PAGE.replace("The Tick Clock", "Elsewhere"))
        os.symlink(outside, os.path.join(self.vault, "Specs", "Elsewhere.md"))
        self.commit_all()
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(page="Elsewhere", added=[T.ADDED])))
        self.assertIn("is a link", str(got.exception))


class ProseNew(Spec):
    """The spec review (9): a Prose `New:` was inserted as written, so a requirement or a heading in it escaped Moved."""
    def test_a_requirement_item_in_prose_is_refused(self):
        before = (self.head(), self.raw())
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(prose=[(None, "- When a tick ends, the store shall log it. ^clock-store-commits-r9")])))
        self.assertIn("Added", str(got.exception))
        with self.assertRaises(CO().Refused):
            self.apply(letter(section(prose=[(None, "- When a tick ends, the store shall log it.")])))
        self.assertEqual((self.head(), self.raw()), before)

    def test_a_heading_in_prose_is_refused_but_one_in_fenced_code_is_prose(self):
        before = (self.head(), self.raw())
        for marks in ("#", "##", "###", "####", "#####"):
            with self.subTest(heading=marks), self.assertRaises(CO().Refused):
                self.apply(letter(section(prose=[(None, marks + " Elsewhere\n\nA new part.")])))
        self.assertEqual((self.head(), self.raw()), before)
        self.apply(letter(section(prose=[(None, "Start it:\n\n```sh\n# start the store\nstore start\n```")])))
        self.assertIn("# start the store", self.page())


class RemovedCarried(Spec):
    def test_removing_a_requirement_a_task_carries_is_flagged(self):
        # the review of #45 (spec 9): neither refused nor flagged; only the planner's start named it
        r = self.run_board("add", "requirement", "p1-t2-builders", "When a tick has observations, the store shall commit.",
                           "--spec", "clock-store-commits-r2", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        got = self.apply(letter(section(removed=[T.R2])))
        self.assertEqual(got["removed"], ["clock-store-commits-r2"])
        self.assertTrue([w for w in got["warnings"] if "clock-store-commits-r2" in w and "p1-t2-builders" in w],
                        got["warnings"])


KILL = r"""
import builtins, os, sys
sys.path.insert(0, sys.argv[1])
import changeorder, factory_config
real, opened = builtins.open, []

def dying_open(path, mode="r", *a, **k):
    h = real(path, mode, *a, **k)
    if "w" in mode and "Specs" in str(path):
        opened.append(path)
        if len(opened) == 2:                     # the second page's write begins: the process is killed
            os._exit(9)
    return h

builtins.open = dying_open
changeorder.apply(factory_config.load(sys.argv[2]), sys.argv[3], now=float(sys.argv[4]))
"""


class Killed(Spec):
    BELL = ("---\ntype: spec\n---\n\n# The Bell\n\n## Ringing\nstate:: planned ^bell-ring\n\n"
            "- When the hour turns, the bell shall ring. ^bell-ring-r1\n"
            "  example:: when it is 14:00, then the bell rings\n")

    def test_a_kill_between_pages_leaves_each_page_old_or_new_and_the_rerun_names_the_edit(self):
        # the review of #45 (spec 5): pages were written in place, one after another
        import subprocess
        self.write("Specs/The Bell.md", self.BELL)
        self.commit_all()
        add2 = ("- When it is noon, the bell shall ring twelve times.\n"
                "  example:: when it is 12:00, then the bell rings twelve times")
        name = self.file(letter(section(added=[T.ADDED]) + "\n" + section(page="The Bell", block="bell-ring",
                                                                         added=[add2])))
        before = {rel: self.raw(rel) for rel in (T.PAGE_REL, "Specs/The Bell.md")}
        r = subprocess.run([sys.executable, "-c", KILL, os.path.join(T.KIT, "bin"), self.toml, name, str(T.W.NOW)],
                           capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=os.path.join(T.KIT, "hooks")))
        self.assertEqual(r.returncode, 9, r.stderr)
        for rel, old in before.items():
            now = self.raw(rel)
            with self.subTest(page=rel):
                self.assertTrue(now == old or (len(now) > len(old) and now.startswith(old[:40])),
                                "old or whole, never cut: %r" % now[:80])
        with self.assertRaises(CO().Refused) as got:
            CO().apply(self.config(), name, now=T.W.NOW)
        self.assertIn("has an edit not committed", str(got.exception))


class EveryItem(unittest.TestCase):
    def test_items_of_every_list_marker_are_seen_and_fenced_ones_are_not(self):
        text = "\n".join(["* When x, the y shall z. ^s-r1", "1. When x, the y shall z. ^s-r2",
                          "  - When x, the y shall z. ^s-r3", "+ When x, the y shall z. ^s-r4",
                          "- The store is fast. ^s-r5", "```", "- The store is slow. ^s-r6", "```"])
        self.assertEqual(sorted(RF().items(text)), ["s-r1", "s-r2", "s-r3", "s-r4", "s-r5"])

    def test_a_requirement_is_a_dash_item(self):
        self.assertTrue(RF().problems(["* When a tick ends, the store shall commit. ^s-r1", EX]))
        self.assertEqual(RF().problems(["- When a tick ends, the store shall commit. ^s-r1", EX]), [])

    def test_shall_is_no_thing_and_no_result(self):
        self.assertTrue(RF().problems(["- When it is ready, the shall shall shall. ^s-r1", EX]))
        self.assertTrue(RF().problems(["- When it is ready, the store shall shall. ^s-r1", EX]))


if __name__ == "__main__":
    unittest.main()
