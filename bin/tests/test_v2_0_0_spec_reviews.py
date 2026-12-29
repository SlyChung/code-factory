#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the reviews found of a requirement's record, of which tests the kit reads and of what an order may
change. A test each; each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reviews.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, MIN, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.MIN, S.R1, S.R2, S.TASK, S.page, S.test


class ItsRecord(S.Spec):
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


class WhatTheTestsHold(S.Spec):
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


class TheSecondReview(S.Spec):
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
        self.not_ruled(oid, self.answer(oid), "test_one (%s) is in a file that does not read as Python" % R1)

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


class TheThirdReview(S.Spec):
    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def both(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))

    def refused(self, *words, **more):
        oid = self.order(**more)
        return self.not_ruled(oid, self.answer(oid), *words)

    def test_a_tag_more_that_could_keep_a_frozen_test_from_running_changes_it(self):
        self.both()
        more = '@pytest.mark.req("%s"%s)\n' % (R2, "%s")
        for mark in (', run="owner"', ""):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(more % mark + test(R1), self.two))
        self.confirmed(covers=(R2,), one=page(more % ", existing=True" + test(R1), self.two))

    def test_a_frozen_test_put_under_a_condition_is_changed(self):
        self.both()
        under = "if False:\n    " + test(R1).replace("\n", "\n    ").rstrip(" ")
        self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(under, self.two))

    def test_a_test_in_a_handler_is_read(self):
        import testtags
        got = testtags.tests("try:\n    import fast\nexcept ImportError:\n    def test_a():\n        pass\nfinally:\n    def test_b():\n"
                             "        pass\nwith x():\n    def test_c():\n        pass\n\n\ndef helper():\n    def test_d():\n        pass\n", "t.py")
        self.assertEqual(sorted(got), ["t.py::test_a", "t.py::test_b", "t.py::test_c"])

    def test_new_words_only_tested_are_not_proven(self):
        self.confirmed(one=page(test(R1)))
        self.confirmed(kind="code", code="A = 1\n")
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.confirmed(other, one=page(test(R1, "assert clock() == 3")))
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "tasks", dict(rec.tasks[other], left={"how": "dropped", "at": NOW, "by": "planner", "why": "x"}),
                             "test", NOW, "set", {})
        self.assertIn("not proven since the spec changed it", self.show(R1))

    def test_a_check_of_one_said_met_accepts_no_tests(self):
        self.confirmed(one=page(test(R1)))
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.board.met(self.vault, R1, "x:1", "planner", NOW, task=other)
        oid = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "met"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, self.commit({"x.txt": "1\n"}), {R1: "test_one"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))
        self.confirmed(self.another(R1), one=page(test(R1, "assert clock() == 3")))

    def test_the_check_of_one_met_no_more_covers_no_code(self):
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.board.met(self.vault, R2, "x:2", "planner", NOW)
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1, R2], extra={"kind": "met"})
        self.spec(state="pending", callout=CHANGED)
        self.board.unmeet(self.vault, NOW)
        self.assertEqual(self.board.owed(self.rec(), TASK), [R1])

    def test_an_order_that_named_none_built_what_it_was_judged_by(self):
        for kind, files in (("tests", {"one": page(test(R1), self.two)}), ("code", {"code": "A = 1\n"})):
            self.confirmed(covers=(), kind=kind, **files)
        self.assertIn("%s · proven" % R1, self.show(R1))
        self.spec(R1, R2, "clock-commits-r3")
        self.lists(TASK, "clock-commits-r3")
        self.assertIn("clock-commits-r3 · not proven", self.show("clock-commits-r3"))

    def test_a_dropped_one_of_a_closed_goal_goes_on_a_new_task(self):
        self.confirmed(one=page(test(R1)))
        self.spec(R2)
        with self.board.locked(self.vault):
            rec = self.rec()
            goal = rec.goals["p1-clock1"]
            goal["front"]["state"] = "accomplished"
            self.board._save(self.vault, rec, "goals", goal, "test", NOW, "set", {})
        with self.assertRaises(self.board.Refused) as got:
            self.board.add_requirement(self.vault, TASK, "", "planner", NOW, spec=R1)
        self.assertIn("a new task lists %s to retire its tests" % R1, str(got.exception))

    def test_an_owner_s_chore_with_a_run_of_the_spec_s_is_asked_for(self):
        import floor
        r = self.run_board("add", "task", "p1-clock1", "A run", "--component", "owner", "--chore", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        tid = r.stdout.split()[0]
        r = self.run_board("add", "requirement", tid, "--spec", R1, "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c["run"] for c in floor.owner_chores_at(self.vault) if c["task"] == tid], ["run"])

    def test_a_change_order_gives_no_old_tag_s_name(self):
        import changeorder
        self.spec(R1)
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| clock-commits-r2 | %s |\n" % R1)
        order = lambda rid: changeorder.parse("# Change order\n\n## The Clock#^clock-commits\n\n### Added\n- The clock shall ring.%s\n"
                                              "  example:: when it ticks, then it rings\n" % rid)
        self.assertEqual(changeorder.plan(self.vault, order(""))[1]["added"], ["clock-commits-r3"])
        with self.assertRaises(changeorder.Refused):
            changeorder.plan(self.vault, order(" ^clock-commits-r2"))

    def test_a_fault_in_a_frozen_test_says_what_may_change_it(self):
        oid = self.order(one=page(test(R1)))
        o = self.o(oid)
        item = self.ins._task_for(self.rec(), o, {"requirement": R1, "question": "exercises", "where": "tests/test_one.py:1", "what": "x"}, set())
        self.assertIn("one changes only once the spec changes its words", self.board.render(item))


class TheFourthReview(TheThirdReview):
    """Its order on a task with two requirements; and what a test of a frozen file's stands on."""
    for _name in [n for n in dir(TheThirdReview) if n.startswith("test_")]:
        locals()[_name] = None                    # its own tests only
    del _name

    def drop(self, rid=R1):
        self.spec(*[r for r in (R1, R2) if r != rid])

    def test_one_met_and_changed_since_is_owed_though_an_order_named_none(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.confirmed(covers=(), one=page(test(R1)))
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.spec(words={R2: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        self.assertEqual(self.board.owed(self.rec(), TASK), [R2])
        self.confirmed(covers=(R2,), two=page(self.two))
        self.assertEqual(self.board.owed(self.rec(), TASK), [])

    def test_a_check_after_a_clean_run_settles_what_a_merge_brought(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "tasks", dict(rec.tasks[TASK], gained=[R1]), "test", NOW, "set", {})
        self.assertEqual(self.board.owed(self.rec(), TASK), [R1])
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "met"})
        self.assertEqual(self.board.owed(self.rec(), TASK), [])

    def test_one_dropped_before_any_test_of_it_was_accepted_is_said_so(self):
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "met"})
        self.drop()
        self.lists(TASK, R1)
        self.assertEqual(self.board.owed(self.rec(), TASK), [], "it has no test to retire")

    def test_of_two_tests_of_one_name_the_last_counts(self):
        import testtags
        tagged, bare = test("a-r1"), test(None, "pass")
        tags = lambda text: sorted(t[0] for t in testtags.tests(text, "t.py")["t.py::test_one"].tags)
        self.assertEqual(tags(tagged + bare), [])
        self.assertEqual(tags(bare + tagged), ["a-r1"])
        under = lambda t: "    " + t.replace("\n", "\n    ").rstrip(" ")
        self.assertEqual(tags("if x:\n%selse:\n%s" % (under(tagged), under(bare))), ["?", "a-r1"])
        self.assertEqual(tags("if x:\n%selse:\n%s" % (under(tagged), under(tagged))), ["a-r1"])

    def test_a_tag_worked_out_when_it_runs_is_no_plain_tag(self):
        self.both()
        for mark in (", existing=FLAG", ', existing=True, **{"run": "owner"}'):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page("FLAG = False\n", '@pytest.mark.req("%s"%s)\n' % (
                R2, mark) + test(R1), self.two))
            self.git("checkout", "-q", "HEAD~1")

    def test_a_statement_that_stops_a_frozen_file_s_tests_changes_them(self):
        self.both()
        for more in ('pytest.skip("later", allow_module_level=True)\n', "__test__ = False\n", "test_one = None\n", "del test_one\n",
                     'if True:\n    raise unittest.SkipTest("x")\n', "from other import test_one\n"):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(test(R1), self.two, more))
        self.confirmed(covers=(R2,), one=page("import testing\nLIMIT = max(1, 2)\n", test(R1), self.two,
                                              'if __name__ == "__main__":\n    raise SystemExit(pytest.main())\n'))

    def test_only_an_order_for_tests_retires_a_dropped_one_s(self):
        self.confirmed(one=page(test(R1)))
        other = self.another(R2)
        code = self.order(other, covers=(), kind="code", code="A = 1\n")
        self.drop()
        self.lists(other, R1)
        self.filed(code, self.answer(code))
        self.assertEqual(self.board.owed(self.rec(), other), [R1])
        self.assertIn("its tests not retired yet", self.show(R1))
        self.confirmed(other, one="A = 1\n")
        self.assertIn("%s · removed" % R1, self.show(R1))

    def test_no_run_is_waited_on_for_one_whose_tests_are_retired(self):
        import vaultnotes
        tasks = {"p1-t2-a": {"state": "done", "requirements": [{"id": R1, "spec": True}]},
                 "p1-t10-a": {"state": "open", "requirements": [{"id": R1, "spec": True, "removed": True}]}}
        self.assertEqual(vaultnotes.retired(tasks), set())
        tasks["p1-t10-a"]["state"] = "done"
        self.assertEqual(vaultnotes.retired(tasks), {R1})

    def test_an_old_tag_for_two_gives_way_to_the_one_the_spec_keeps(self):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| p1-t2-r1 | %s |\n| p1-t2-r1 | %s |\n" % (R1, R2))
        self.confirmed(covers=(R1, R2), one=page(test("p1-t2-r1")))
        self.drop()
        other = self.another()
        self.lists(other, R1)
        self.confirmed(other, one=page(test(R2)))

    def test_a_file_that_was_not_read_before_is_named(self):
        import testtags
        self.commit({"tests/test_new.py": "def test_(:\n"})
        self.confirmed(covers=(R2,), two=page(self.two))
        oid = self.order(covers=(R2,), new=page(test(R2, name="more")))
        self.assertIn("the kit could not read tests/test_new.py", "\n".join(self.ins.brief(self.config(), oid)))
        self.assertIsNone(testtags.tests("def test_(:\n", "t.py"))


if __name__ == "__main__":
    unittest.main()
