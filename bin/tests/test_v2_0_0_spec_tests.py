#!/usr/bin/env python3
"""v2.0.0 part 1, K4: a task lists the spec's own requirements, tests are tagged with them, and a frozen test changes only when
the spec changed what it proves.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_tests.py'
"""
import os
import sys
import unittest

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

    def order(self, task=TASK, covers=(R1,), kind="tests", at=NOW, **files):
        """An order of the task, reported at a commit that wrote these test files. -> its name"""
        oid = self.board.add_order(self.vault, task, "smiths", at, who="planner", covers=list(covers), extra={"kind": kind})
        self.board.settle(self.vault, at)
        self.board.pick(self.vault, oid, "smiths", at)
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
        self.assertNotIn(R1, self.board.unbuilt_requirements(self.vault))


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
        self.assertEqual(self.tags(), ["alpha: tests/test_one.py::test_one is tagged %s, which is in neither the spec, nor a task, nor the old tags" % R1])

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


class ItsRecord(Spec):
    """The first review: what the record of a requirement, and an order's, says."""

    def test_one_the_spec_dropped_reads_removed_once_its_tests_are_retired(self):
        import unplanned
        two = page(test(R2, "assert clock() == 2", "two"))
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.confirmed(covers=(R1, R2), kind="code", code="A = 1\n")
        self.assertIn("%s · proven" % R1, self.show(R1))
        self.spec(state="pending", callout="\n> [!pending] change order 2026-12-29-design-once\n> Removed: %s\n" % R1)
        other = self.another(R1)
        self.assertIn("%s · dropped by the spec, its tests not retired yet" % R1, self.show(R1))
        oid = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, self.commit({"tests/test_one.py": two}), {}, "smiths", NOW)
        self.assertEqual([r for r in unplanned.coverage_rows(self.rec()) if "with no test" in str(r)], [])
        self.not_ruled(oid, self.answer(oid, rows=[{"requirement": R1, "test": "test_one", "result": "pending"}]),
                       "which the spec dropped")
        self.filed(oid, self.answer(oid))
        got = self.show(R1)
        self.assertIn("%s · removed" % R1, got)
        self.assertNotIn("tests:", got)

    def test_words_that_changed_while_the_tests_were_judged_are_not_the_ones_accepted(self):
        oid = self.order(one=page(test(R1)))
        answer = self.answer(oid)
        self.spec(state="pending", callout=CHANGED)
        self.filed(oid, answer)
        self.confirmed(self.another(R1), one=page(test(R1, "assert clock() == 3")))

    def test_an_order_says_which_frozen_tests_it_may_change(self):
        self.confirmed(one=page(test(R1)))
        self.spec(words={R1: "The clock shall commit twice."})       # its section is still planned: no callout says it
        other = self.another(R1)
        oid = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.assertIn("frozen tests it may change: those of ^%s (the spec changed it)" % R1, self.show(oid))

    def test_an_order_that_names_no_requirement_gives_its_task_s(self):
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", extra={"kind": "tests"})
        got = self.show(oid)
        for r in (R1, R2):
            self.assertIn("^%s The part shall hold %s." % (r, r), got)
        self.assertIn(oid, self.show(R1))

    def test_what_is_said_under_one_taken_off_goes_with_it(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.assertEqual(self.run_board("edit", TASK, "- " + R2, "", where="planner").returncode, 0)
        self.assertEqual([(r["id"], r["lines"]) for r in self.board.requirements(self.rec().tasks[TASK]) if r.get("spec")], [(R1, [])])

    def test_a_page_with_a_byte_that_is_no_text_stops_nothing(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        with open(os.path.join(self.vault, "Specs", "Bad.md"), "wb") as h:
            h.write(b"# Bad\n\nna\xefve\n")
        self.assertEqual(self.board.unmeet(self.vault, NOW), [])

    def test_a_section_s_id_never_reads_as_a_goal_s(self):
        import changeorder
        import fleetcheck
        with self.assertRaises(changeorder.Refused) as got:
            changeorder.parse("# Change order\n\n## The Clock#^p2p-sync (new)\n\n### Heading\nSync\n\n### Added\n- The clock shall sync.\n")
        self.assertIn("does not read as a goal's or a task's", str(got.exception))
        self.spec("p2p-sync-r1")
        self.assertTrue([f for f in fleetcheck.check_vault(self.config()) if "^p2p-sync reads as a goal's" in f["found"]])


class WhatTheTestsHold(Spec):
    """The first review: which tests and which commits the kit reads."""

    def test_a_case_through_another_class_is_read(self):
        text = ("import unittest\nimport pytest\n\n\nclass Base(unittest.TestCase):\n    pass\n\n\nclass Clock(Base):\n"
                "    @pytest.mark.req(\"%s\")\n    def test_a(self):\n        assert %s\n")
        self.confirmed(one=text % (R1, "clock() == 1"))
        oid = self.order(covers=(R2,), one=text % (R1, "True"), two=page(test(R2)))
        self.not_ruled(oid, self.answer(oid), "the frozen test tests/test_one.py::Clock::test_a (%s) is changed" % R1)

    def test_tests_a_class_takes_from_one_that_is_not_run_are_its_own(self):
        import testtags
        text = ("import pytest\n\n\nclass Shared:\n    def test_a(self):\n        assert 1\n\n\n@pytest.mark.req(\"%s\")\n"
                "class TestClock(Shared):\n    def test_b(self):\n        pass\n" % R1)
        got = testtags.tests(text, "t.py")
        self.assertEqual({w: sorted(t[0] for t in x.tags) for w, x in got.items()}, {"t.py::TestClock::test_a": [R1], "t.py::TestClock::test_b": [R1]})

    def test_a_file_in_another_coding_is_read_by_its_coding_line(self):
        import fleetcheck
        path = os.path.join(self.repo, "tests", "test_lat.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as h:
            h.write(b'# -*- coding: latin-1 -*-\nimport pytest\n\n\n@pytest.mark.req("clock-commits-r9")\ndef test_a():\n    assert "\xe9"\n')
        self.commit({})
        self.assertTrue([l for _, l in fleetcheck.check_tags(self.config()) if "test_lat.py::test_a is tagged clock-commits-r9" in l])

    def test_what_another_order_not_ruled_on_did_is_not_this_order_s(self):
        two = test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(test(R1), two))
        self.spec(state="pending", callout=CHANGED)
        first = self.order(self.another(R1), one=page(test(R1, "assert clock() == 3"), two), new=page(test("", name="bare")))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.not_ruled(first, self.answer(first), "the test tests/test_new.py::test_bare is tagged with no requirement")

    def test_the_first_order_of_a_repository_is_read_from_where_it_started(self):
        import time
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.git("commit", "-q", "--allow-empty", "-m", "before", "--date", "2020-01-01T00:00:00Z")
        at = int(time.time()) + 10
        self.board.pick(self.vault, oid, "smiths", at)
        os.environ["GIT_COMMITTER_DATE"] = "%d +0000" % (at + 60)
        self.addCleanup(os.environ.pop, "GIT_COMMITTER_DATE", None)
        self.commit({"tests/test_new.py": page(test("", name="new"))})
        sha = self.commit({"tests/test_one.py": page(test(R1))})
        self.board.report_done(self.vault, oid, sha, {R1: "test_one"}, "smiths", at + 90)
        self.not_ruled(oid, self.answer(oid), "test_new is tagged with no requirement")


class TheSecondReview(Spec):
    def tags_of(self, text):
        import testtags
        return testtags.tests(text, "t.py")

    def test_two_classes_that_share_a_base_each_have_its_tags(self):
        got = self.tags_of("class Base:\n    @pytest.mark.req('a-r1')\n    def test_a(self):\n        pass\n\n\nclass TestA(Base):\n    pass\n\n\n"
                         "class TestB(Base):\n    pass\n")
        self.assertEqual([len(t.tags) for t in got.values()], [1, 1])

    def test_a_tag_by_a_name_is_no_change_of_what_the_test_does(self):
        named = "clock = pytest.mark.req('a-r2')\n\n\n"
        one, two = (self.tags_of(named + x + "@pytest.mark.req('a-r1')\ndef test_a():\n    pass\n")["t.py::test_a"] for x in ("", "@clock\n"))
        self.assertEqual((one.body, len(two.tags)), (two.body, 2))

    def test_a_file_too_deep_to_walk_is_not_read(self):
        self.assertIsNone(self.tags_of("@pytest.mark.req('a-r1')\ndef test_a():\n    x = " + " + ".join(["'a'"] * 900) + "\n"))

    def test_a_file_that_cannot_be_read_is_named_and_none_of_its_tests_is_deleted(self):
        import fleetcheck
        self.confirmed(one=page(test(R1)))
        oid = self.order(covers=(R2,), one=page(test(R1)) + "def test_(:\n", two=page(test(R2)))
        self.assertIn("the kit could not read tests/test_one.py: judge its tests yourself", "\n".join(self.ins.brief(self.config(), oid)))
        self.assertIn(("tests.unread", "alpha: the tags of tests/test_one.py could not be read"), fleetcheck.check_tags(self.config()))
        self.filed(oid, self.answer(oid))

    def test_an_order_reported_at_a_commit_accepted_already_changed_nothing(self):
        two = test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(test(R1), two))
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        done = self.confirmed(other, one=page(test(R1, "assert clock() == 3"), two))
        oid = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, self.o(done)["report"]["commit"], {R1: "test_one"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))

    def test_one_built_here_and_dropped_since_is_owed_an_order_that_retires_it(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.confirmed(covers=(R1, R2), kind="code", code="A = 1\n")
        self.spec(R2)
        self.board.add_requirement(self.vault, TASK, "", "planner", NOW, spec=R1)
        self.assertEqual(self.board.owed(self.rec(), TASK), [R1])
        self.assertIn("its tests not retired yet", self.show(R1))
        self.confirmed(one=page(test(R2, "assert clock() == 2", "two")))
        self.assertEqual(self.board.owed(self.rec(), TASK), [])
        self.assertIn("%s · removed" % R1, self.show(R1))

    def test_a_code_order_keeps_the_words_its_tests_were_accepted_on(self):
        self.confirmed(one=page(test(R1)))
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.spec(state="pending", callout=CHANGED)
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, self.commit({"store/a.py": "A = 1\n"}), {R1: "test_one"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))
        self.assertIn("not proven since the spec changed it", self.show(R1))

    def test_one_said_met_is_proven_by_the_words_it_was_met_on(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.confirmed(one=page(test(R1)))
        self.confirmed(kind="code", code="A = 1\n")
        self.assertIn("%s · proven" % R2, self.show(R2))
        self.spec(words={R2: "The clock shall stop."})
        self.assertIn("not proven since the spec changed it", self.show(R2))

    def test_one_an_order_is_judged_by_stays_though_it_names_none(self):
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", extra={"kind": "tests"})
        self.assertNotEqual(self.run_board("edit", TASK, "- " + R2, "", where="planner").returncode, 0)

    def test_one_on_no_page_for_a_moment_stays_met(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.spec(R1)
        self.assertEqual(self.board.unmeet(self.vault, NOW), [])
        self.spec(words={R2: "The clock shall stop."})
        self.assertEqual(self.board.unmeet(self.vault, NOW), [(TASK, R2)])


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
