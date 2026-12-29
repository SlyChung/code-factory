#!/usr/bin/env python3
"""v2.0.0 part 1, K4: a task lists the spec's own requirements, tests are tagged with them, and a frozen test changes only when
the spec changed what it proves.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_tests.py'
"""
import os
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import specpages  # noqa: E402
import test_v22_2_inspections as I  # noqa: E402

NOW, MIN = I.NOW, I.MIN
TASK, R1, R2 = "p1-t1302-smiths", "clock-commits-r1", "clock-commits-r2"
CHANGED = ("\n> [!pending] change order 2026-12-29-design-once\n> Changed, clock-commits-r1, to read:\n"
           "> - The clock shall commit twice.\n>   example:: when it ticks, then two commits\n")


def test(rid, body="assert clock() == 1", name="one", mark=""):
    tag = '@pytest.mark.req("%s"%s)\n' % (rid, mark) if rid else ""
    return "%sdef test_%s():\n    %s\n" % (tag, name, body)


def page(*tests):
    return "import pytest\n\n\n" + "\n\n".join(tests)


class Spec(I.Inspected):
    """The task lists two requirements of the spec."""

    def setUp(self):
        super().setUp()
        self.spec()
        for r in (R1, R2):
            self.lists(TASK, r)
        self.reqs = [R1, R2]

    def spec(self, *rids, **more):
        return specpages.put(self.vault, *(rids or (R1, R2)), title="The Clock", **more)

    def lists(self, task, rid, ok=True):
        r = self.run_board("add", "requirement", task, "--spec", rid, where="planner")
        (self.assertEqual if ok else self.assertNotEqual)(r.returncode, 0, r.stdout + r.stderr)
        return r

    minute = None                                   # of the first order's work

    def commit(self, files):
        """Work begun with the first order is committed after it was picked; what the repository had before is a year older."""
        self.minute = None if self.minute is None else self.minute + 60
        at = "@%d +0000" % (NOW + (self.minute or -365 * 86400))
        with unittest.mock.patch.dict(os.environ, {"GIT_COMMITTER_DATE": os.environ.get("GIT_COMMITTER_DATE", at)}):
            return super().commit(files)

    def order(self, task=TASK, covers=(R1,), kind="tests", at=NOW, **files):
        """An order of the task, reported at a commit that wrote these test files. -> its name"""
        oid = self.board.add_order(self.vault, task, "smiths", at, who="planner", covers=list(covers), extra={"kind": kind})
        self.board.settle(self.vault, at)
        self.board.pick(self.vault, oid, "smiths", at)
        self.minute = self.minute or 0
        sha = self.commit({"tests/test_%s.py" % k: v for k, v in files.items()})
        self.board.report_done(self.vault, oid, sha, {r: "test_one" for r in covers}, "smiths", at)
        return oid

    def confirmed(self, *args, **more):
        oid = self.order(*args, **more)
        self.filed(oid, self.answer(oid))
        return oid

    def another(self, *rids):
        """Another task of the same goal that lists these."""
        r = self.run_board("add", "task", "p1-clock1", "The clock again", "--component", "alpha", "--owner", "smiths", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        tid = r.stdout.split()[0]
        for rid in rids:
            self.lists(tid, rid)
        return tid

    def show(self, what):
        r = self.run_board("show", what, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout


class ATaskListsIt(Spec):
    def test_by_the_spec_s_id_and_copies_no_word_of_it(self):
        with open(os.path.join(self.vault, self.rec().tasks[TASK]["note"])) as h:
            note = h.read()
        self.assertTrue(note.endswith("\n- %s\n- %s" % (R1, R2)), note)
        self.assertNotIn("shall hold", note)
        import vaultnotes
        self.assertEqual([(r["id"], r["text"]) for r in vaultnotes.parse_task(note, TASK)["requirements"][-2:]], [(R1, ""), (R2, "")])

    def test_its_order_gives_it_word_for_word_as_the_spec_says_it_now(self):
        oid = self.order(one=page(test(R1)))
        self.assertIn("^%s The part shall hold %s.\n  example:: when %s is asked for" % (R1, R1, R1), self.show(oid))
        self.assertIn("^%s The part shall hold %s." % (R1, R1), "\n".join(self.ins.brief(self.config(), oid)))
        self.spec(words={R1: "The clock shall commit twice."})
        self.assertIn("^%s The clock shall commit twice." % R1, self.show(oid))

    def test_one_a_change_adds_or_changes_reads_as_it_is_to_be_built(self):
        self.spec(state="pending", callout=CHANGED + "> Added, as clock-commits-r3:\n> - The clock shall ring.\n>   example:: when it "
                  "ticks, then it rings\n")
        self.lists(TASK, "clock-commits-r3")
        oid = self.order(covers=(R1, "clock-commits-r3"), one=page(test(R1)))
        said = self.show(oid)
        self.assertIn("^%s The clock shall commit twice." % R1, said)
        self.assertIn("The clock shall ring.", said)

    def test_no_sentence_beside_it_and_none_the_spec_does_not_have(self):
        r = self.run_board("add", "requirement", TASK, "The clock keeps it.", "--spec", "clock-commits-r1", where="planner")
        self.assertIn("takes no sentence", r.stderr)
        self.assertIn("on no spec page", self.lists(TASK, "clock-commits-r9", ok=False).stderr)
        self.assertIn("already", self.lists(TASK, R1, ok=False).stderr)
        self.assertIn("a task's or a goal's own", self.lists(TASK, "t1302-r1", ok=False).stderr)
        self.assertIn("is a goal", self.lists("p1-clock1", R1, ok=False).stderr)

    def test_work_with_nothing_in_the_spec_keeps_its_own(self):
        r = self.run_board("add", "requirement", TASK, "The log is rotated.", where="planner")
        self.assertIn("t1302-r3 added", r.stdout)

    def test_replaces_names_no_requirement_of_the_spec(self):
        r = self.run_board("set", TASK, "replaces=[%s]" % R1, where="planner")
        self.assertIn("is the spec's", r.stderr)
        self.assertEqual(self.run_board("set", TASK, "replaces=[t1302-r1]", where="planner").returncode, 0)

    def test_it_is_taken_off_only_while_no_order_covers_it(self):
        self.order(one=page(test(R1)))
        r = self.run_board("edit", TASK, "- " + R1, "", where="planner")
        self.assertIn("covers %s" % R1, r.stderr)
        r = self.run_board("edit", TASK, "- " + R2, "The clock keeps it.", where="planner")
        self.assertIn("its words change in the spec", r.stderr)
        self.assertEqual(self.run_board("edit", TASK, "- " + R2, "", where="planner").returncode, 0)
        self.assertNotIn(R2, [x["id"] for x in self.board.requirements(self.rec().tasks[TASK])])

    def test_one_said_met_is_owed_again_once_the_spec_says_otherwise(self):
        r = self.run_board("met", R2, "--where", "store/clock.py:1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.board.unmeet(self.vault, NOW), [])
        self.spec(words={R2: "The clock shall commit twice."})
        self.assertEqual(self.board.unmeet(self.vault, NOW), [(TASK, R2)])
        self.assertEqual(self.board.owed(self.rec(), TASK), [R2])


class ProvenOnTwoTasks(Spec):
    def test_one_requirement_on_two_tasks_one_confirmed(self):
        other = self.another(R1)
        self.confirmed(kind="code", one=page(test(R1)))
        said = self.show(R1)
        self.assertIn("%s · not proven: open on %s" % (R1, other), said)
        self.assertIn("tasks: %s, %s" % (TASK, other), said)
        self.confirmed(other, kind="code", two=page(test(R1, name="two")))
        said = self.show(R1)
        self.assertIn("%s · proven\n" % R1, said)
        self.assertIn("tests: test_one", said)
        self.assertIn("The part shall hold %s." % R1, said)
        self.spec(words={R1: "The clock shall commit twice."})
        self.assertIn("%s · not proven since the spec changed it" % R1, self.show(R1))

    def test_met_says_which_task_where_two_list_it(self):
        other = self.another(R1)
        r = self.run_board("met", R1, "--where", "store/clock.py:1", where="planner")
        self.assertIn("say which, --task", r.stderr)
        r = self.run_board("met", R1, "--task", other, "--where", "store/clock.py:1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("open on %s" % TASK, self.show(R1))

    def test_one_dropped_from_a_task_is_still_built_by_the_other(self):
        other = self.another(R1)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[other]["left"] = {"how": "dropped"}
            self.board._save(self.vault, rec, "tasks", rec.tasks[other], "test", NOW, "set", {})
        self.assertEqual(self.board.unbuilt_requirements(self.vault), {(other, R1)})


class FrozenTests(Spec):
    def setUp(self):
        super().setUp()
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))

    def refused(self, *words, **more):
        oid = self.order(**more)
        self.not_ruled(oid, self.answer(oid), *words)
        self.assertIn("refused as it stands", "\n".join(self.ins.brief(self.config(), oid)))
        return oid

    def test_the_test_of_a_requirement_the_spec_changed_changes(self):
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.confirmed(other, one=page(test(R1, "assert clock() == 3"), test(R2, "assert clock() == 2", "two")))

    def test_a_frozen_test_of_another_requirement_changed_in_the_same_commit(self):
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.refused("the frozen test tests/test_one.py::test_two (%s) is changed" % R2, task=other,
                     one=page(test(R1, "assert clock() == 3"), test(R2, "assert clock()", "two")))
        oid = self.refused("test_two (%s) is deleted" % R2, task=other, one=page(test(R1, "assert clock() == 3")))
        self.deny(oid, {"requirement": R1, "question": "replaces", "where": "tests/test_one.py:1", "what": "another's test is gone"})

    def test_no_test_changes_while_the_spec_says_what_it_said(self):
        other = self.another(R1)
        self.refused("test_one (%s) is changed" % R1, task=other,
                     one=page(test(R1, "assert clock() == 3"), test(R2, "assert clock() == 2", "two")))

    def test_once_its_new_words_are_built_it_is_frozen_again(self):
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        two = test(R2, "assert clock() == 2", "two")
        self.confirmed(other, one=page(test(R1, "assert clock() == 3"), two))
        self.refused("test_one (%s) is changed" % R1, task=self.another(R1), one=page(test(R1, "assert clock() == 4"), two))
        self.refused("is changed", task=other, kind="code", one=page(test(R1, "assert clock() == 5"), two))

    def test_a_test_moved_or_given_one_more_tag_or_a_comment_is_not_changed(self):
        self.lists(TASK, "clock-commits-r3") if self.spec(R1, R2, "clock-commits-r3") else None
        self.git("mv", "tests/test_one.py", "tests/test_moved.py")
        self.confirmed(covers=("clock-commits-r3",), moved=page(
            '@pytest.mark.req("clock-commits-r3", existing=True)\n' + test(R1), "# again\n" + test(R2, "assert clock() == 2", "two")))

    def test_a_skip_put_on_a_frozen_test_or_on_its_file_changes_it(self):
        two = test(R2, "assert clock() == 2", "two")
        self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page("@pytest.mark.skip\n" + test(R1), two))
        self.refused("test_two (%s) is changed" % R2, covers=(R1,), one=page("pytestmark = pytest.mark.skip\n", test(R1), two))

    def test_an_untagged_test_and_a_tag_nobody_knows_are_refused(self):
        old = page(test(R1), test(R2, "assert clock() == 2", "two"))
        self.refused("test_new is tagged with no requirement", new=page(test("", name="new")), one=old)
        self.refused("is tagged clock-commits-r7, which is in neither the spec, nor a task, nor the old tags", new=page(test("clock-commits-r7", name="new")), one=old)
        self.confirmed(new=page(test("t1302-r1", name="new")), one=old)

    def test_a_test_another_accepted_order_changed_is_not_this_order_s(self):
        """Two orders at once: the other's tests commit is accepted, and lands under this one's by a merge."""
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        two = test(R2, "assert clock() == 2", "two")
        self.git("checkout", "-qb", "side")
        self.confirmed(other, one=page(test(R1, "assert clock() == 3"), two))
        self.git("checkout", "-q", "main")
        self.commit({"store/clock.py": "a = 2\n"})
        self.git("merge", "-q", "--squash", "side")
        self.confirmed(covers=(R2,), new=page(test(R2, name="new")))


class RemovedFromTheSpec(Spec):
    def setUp(self):
        super().setUp()
        self.old = page(test(R1), test(R2, "assert clock() == 2", "two"))
        self.confirmed(covers=(R1, R2), one=self.old)

    def tags(self):
        import fleetcheck
        return [line for rule, line in fleetcheck.check_tags(self.config()) if rule == "tests.tag"]

    def test_tests_that_still_name_it_are_named_by_the_check(self):
        self.assertEqual(self.tags(), [])
        self.spec(R2)
        self.assertEqual(self.tags(), ["alpha: tests/test_one.py::test_one is tagged %s, which the spec dropped: a task lists it to retire its tests" % R1])

    def test_the_task_that_drops_it_retires_its_tests(self):
        self.spec(state="pending", callout="\n> [!pending] change order 2026-12-29-design-once\n> Removed: %s\n" % R1)
        other = self.another(R1)
        oid = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.assertIn("^%s removed from the spec (it read: The part shall hold %s.): retire its tests" % (R1, R1), self.show(oid))
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, self.commit({"tests/new.txt": "x\n"}), {}, "smiths", NOW)
        self.not_ruled(oid, self.answer(oid), "still names %s, which the spec drops" % R1)
        self.deny(oid, {"requirement": R1, "question": "replaces", "where": "tests/test_one.py:1", "what": "its test is still there"})
        self.board.report_done(self.vault, oid, self.commit({"tests/test_one.py": page(test(R2, "assert clock() == 2", "two"))}), {},
                               "smiths", NOW + MIN)
        self.filed(oid, self.answer(oid))

    def test_a_task_that_lists_it_still_says_so_once_told(self):
        self.spec(R2)
        got = self.failures()
        self.assertTrue(any("%s is on no spec page" % R1 in f for f in got), got)
        self.lists(TASK, R1)
        self.assertFalse([f for f in self.failures() if R1 in f])

    def failures(self):
        import fleetcheck
        return ["%s: %s" % (f["rule"], f["found"]) for f in fleetcheck.check_vault(self.config())]


class OldTags(Spec):
    """K5: tests from before this factory."""

    def setUp(self):
        super().setUp()
        self.old = page(test("p1-t2-r1"), test("p1-t2-r2", "assert clock() == 2", "two"))
        self.commit({"tests/test_old.py": self.old})

    def listed(self, *pairs):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("---\ntype: old-tags\ntags: [board]\n---\n\n# Old tags\n\n| Old tag | Requirement |\n| --- | --- |\n" + "".join(
                "| %s | %s |\n" % p for p in pairs))

    def check(self):
        import fleetcheck
        return ["%s: %s" % got for got in fleetcheck.check_tags(self.config())], [
            f["found"] for f in fleetcheck.check_vault(self.config()) if f["rule"] == "board.old-tags"]

    def test_a_test_with_an_old_tag_on_the_list_counts_and_one_not_on_it_is_named(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r1", R2))
        self.assertEqual(self.check(), ([
            "tests.tag: alpha: tests/test_old.py::test_two is tagged p1-t2-r2, which is in neither the spec, nor a task, nor the old tags"], []))
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R1))
        self.assertEqual(self.check(), ([], []))
        self.assertIn("tests tagged p1-t2-r1, p1-t2-r2 count for ^%s" % R1,
                      "\n".join(self.ins.brief(self.config(), self.order(one=page(test(R1))))))

    def test_it_changes_only_when_the_spec_changes_what_it_proves(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.spec(state="pending", callout=CHANGED)
        other, two = self.another(R1), test("p1-t2-r2", "assert clock() == 2", "two")
        oid = self.order(other, old=page(test(R1, "assert clock() == 3"), test(R2, "assert clock() == 4", "two")))
        self.not_ruled(oid, self.answer(oid), "test_two (%s) is changed" % R2)
        self.git("checkout", "-q", "HEAD~1")
        self.confirmed(other, old=page(test(R1, "assert clock() == 3"), two))

    def changed_in_place(self, may):
        """The spec changes R1 where it stands; an order that covers it rewrites its older test."""
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        oid = self.order(old=page(test(R1, "assert clock() == 3"), test("p1-t2-r2", "assert clock() == 2", "two")), covers=(R1,))
        self.assertIn("frozen tests it may change: %s" % ("those of ^%s" % R1 if may else "none"), "\n".join(self.ins.brief(self.config(), oid)))
        if may:
            self.filed(oid, self.answer(oid))

    def test_one_the_spec_changed_in_place_since_the_list_named_it(self):
        """The fifty-first review: the words when the list took it up are in the vault's history."""
        def kept(what):
            for args in (["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", what]):
                subprocess.run(["git", "-C", self.vault] + args, check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", self.vault], check=True)
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        kept("the list")
        self.changed_in_place(True)

    def test_one_the_spec_changed_in_place_since_it_was_said_met(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.changed_in_place(True)

    def test_one_said_met_on_an_earlier_task_may_change_on_the_next(self):
        """The fifty-second review."""
        import specreqs
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(words={R1: "The clock shall commit twice."})
        other = self.another(R1)
        oid = self.order(other, covers=(R1,), old=page(test(R1, "assert clock() == 3"), test("p1-t2-r2", "assert clock() == 2", "two")))
        self.assertEqual(specreqs.may_change(self.rec(), specreqs.read(self.vault), self.o(oid)), {R1: "changed"})
        self.filed(oid, self.answer(oid))

    def test_an_edit_of_the_task_keeps_what_one_was_said_met_on(self):
        import specreqs
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        r = self.run_board("edit", TASK, "- " + R2, "- %s\n  run:: owner · it needs root" % R2, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        entry, = [x for x in self.board.requirements(self.rec().tasks[TASK]) if x["id"] == R1]
        self.assertTrue({"was", "was_at", "past"} <= set(entry))
        self.assertFalse({"says", "said_at"} & set(entry))
        self.assertNotIn(specreqs.proved_on(self.rec(), entry, {}), (None, specreqs.digest(specreqs.read(self.vault)[R1])))

    def test_one_the_kit_cannot_tell_of_stays_as_it_is(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.changed_in_place(False)

    def test_the_same_words_for_an_old_tag_and_a_new_one_refuse_the_list(self):
        self.listed(("p1-t2-r1", R1), ("t1302-r1", R2))
        tags, vault = self.check()
        self.assertEqual(len(vault), 1)
        self.assertIn("t1302-r1 is a requirement's own name now, and here an old tag for %s" % R2, vault[0])
        self.assertIn("tests.old: Board/Old tags.md:11: t1302-r1 is a requirement's own name now", tags[0])
        self.assertEqual(len(tags), 3, "and no old tag counts until it is put right")

    def test_a_row_that_names_nothing_known_is_named_and_the_others_count(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", "clock-commits-r8"))
        self.assertEqual(self.check()[1], ["p1-t2-r2 is said to prove clock-commits-r8, which is in neither the spec nor a task"])

    def test_a_tag_no_test_could_carry_refuses_the_list(self):
        self.listed(("REQ-12", R1), ("p1-t2-r1", R1))
        got = self.check()
        self.assertEqual(len(got[1]), 1, got)
        self.assertIn("REQ-12 is no tag testing/factory_req.py takes", got[1][0])

    def test_the_tests_of_one_the_spec_dropped_are_retired_by_their_old_tag(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.confirmed(covers=(R1, R2), new=page(test(R2, name="new")))
        self.spec(R2)
        other = self.another()
        self.lists(other, R1)
        self.confirmed(other, old=page(test("p1-t2-r2", "assert clock() == 2", "two")))

    def test_no_new_requirement_takes_an_old_tag_s_name(self):
        self.listed(("t1302-r3", R1), ("t1302-r4", R1))
        r = self.run_board("add", "requirement", TASK, "The log is rotated.", where="planner")
        self.assertIn("t1302-r5 added", r.stdout)


if __name__ == "__main__":
    unittest.main()
