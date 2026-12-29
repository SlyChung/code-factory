#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the later reviews found of a requirement's record, of which tests the kit reads and of what an order may
change. A test each; each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reviews_later.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, MIN, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.MIN, S.R1, S.R2, S.TASK, S.page, S.test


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


class TheFifthReview(S.Spec):
    refused = TheThirdReview.refused

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def test_one_met_changed_and_dropped_with_no_test_settles_at_once(self):
        import unplanned
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.confirmed(one=page(test(R1)))
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.spec(words={R2: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        self.assertEqual(self.board.owed(self.rec(), TASK), [R2])
        self.spec(R1)
        self.lists(TASK, R2)
        self.assertEqual(self.board.owed(self.rec(), TASK), [])
        self.assertEqual([r["missing"] for r in unplanned.coverage_rows(self.rec()) if R2 in r["missing"]], [])
        self.assertIn("%s · removed" % R2, self.show(R2))

    def test_the_check_of_one_changed_since_builds_nothing(self):
        import closing
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "met"})
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], status="done"), "test", NOW, "set", {})
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R2], extra={"kind": "tests"})
        self.assertEqual(closing._built(self.rec(), TASK, R1), oid)
        self.spec(words={R1: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        self.assertIsNone(closing._built(self.rec(), TASK, R1))
        self.assertIn("not proven", self.show(R1))

    def test_a_mark_of_the_file_under_a_condition_changes_its_frozen_tests(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        for more in ("try:\n    import q\nexcept ImportError:\n    pytestmark = pytest.mark.skip\n", "pytestmark = []\npytestmark += [pytest.mark.skip]\n",
                     "test_one.__test__ = False\n"):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(test(R1), self.two, more))

    def test_a_mark_by_a_name_is_read_as_what_the_name_stands_for(self):
        slow = 'slow = pytest.mark.skipif(%s, reason="r")\n'
        self.confirmed(covers=(R1, R2), one=page(slow % "not NET", "@slow\n" + test(R1), self.two))
        self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(slow % "True", "@slow\n" + test(R1), self.two))

    def test_a_mark_made_for_another_test_changes_no_frozen_one(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.confirmed(covers=(R2,), one=page('CASES = [pytest.param(1, marks=pytest.mark.xfail(reason="x"))]\nlater = pytest.mark.skip(reason="x")\n',
                                              test(R1), self.two))

    def test_a_new_one_takes_no_dropped_one_s_name(self):
        import changeorder
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(R1)
        order = lambda rid: changeorder.parse("# Change order\n\n## The Clock#^clock-commits\n\n### Added\n- The clock shall ring.%s\n"
                                              "  example:: when it ticks, then it rings\n" % rid)
        self.assertEqual(changeorder.plan(self.vault, order(""))[1]["added"], ["clock-commits-r3"])
        with self.assertRaises(changeorder.Refused) as got:
            changeorder.plan(self.vault, order(" ^" + R2))
        self.assertIn("is one the spec dropped", str(got.exception))

    def test_one_retired_by_an_older_task_is_retired(self):
        import vaultnotes
        tasks = {"p1-t2-a": {"state": "done", "requirements": [{"id": R1, "spec": True, "removed": True}]},
                 "p1-t10-a": {"state": "done", "requirements": [{"id": R1, "spec": True}]}}
        self.assertEqual(vaultnotes.retired(tasks), {R1})

    def test_a_task_opened_again_by_a_drop_says_so(self):
        """The efficiency screen counts no refused report for a task that was given more to do."""
        self.confirmed(one=page(test(R1)))
        self.spec(R2)
        self.lists(TASK, R1)
        self.assertEqual(self.rec().tasks[TASK]["gained"], [R1])


class TheSixthReview(S.Spec):
    refused = TheThirdReview.refused

    def order_for(self, rid=""):
        import changeorder
        return changeorder.parse("# Change order\n\n## The Clock#^clock-commits\n\n### Added\n- The clock shall ring.%s\n"
                                 "  example:: when it ticks, then it rings\n" % rid)

    def old_tag(self, rid):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| p1-t2-r1 | %s |\n" % rid)

    def test_the_page_gets_the_name_the_order_says(self):
        import changeorder
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R1)
        texts, result = changeorder.plan(self.vault, self.order_for())[:2]
        self.assertEqual(result["added"], ["clock-commits-r3"])
        self.assertIn("- The clock shall ring. ^clock-commits-r3", "".join(texts.values()))

    def test_one_dropped_with_no_test_asks_for_no_order(self):
        import floor
        task = self.another(R1, R2)
        self.confirmed(task, one=page(test(R1)))
        half = lambda: floor.half_planned(self.rec().tasks[task], self.board.task_orders(self.rec(), task))
        self.assertTrue(half())
        self.spec(R1)
        self.lists(task, R2)
        self.assertFalse(half())
        self.assertIn("it had no test to retire", self.show(self.order(task, covers=(), kind="code", code="A = 1\n")))

    def test_a_task_met_but_for_one_dropped_gets_its_check(self):
        import floor
        task = self.another(R1, R2)
        self.board.met(self.vault, R1, "x:1", "planner", NOW, task=task)
        self.assertFalse(floor.all_met(self.rec().tasks[task]))
        self.spec(R1)
        self.lists(task, R2)
        self.assertTrue(floor.all_met(self.rec().tasks[task]))

    def test_a_mark_put_on_the_file_or_a_test_by_a_call_changes_it(self):
        head, two = "pytestmark = [pytest.mark.slow]\n", test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(head, test(R1), two))
        for more in ('pytestmark.append(pytest.mark.skip(reason="flaky"))\n', 'pytest.mark.skip(reason="later")(test_one)\n'):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(head, test(R1), two, more))

    def test_one_no_task_listed_is_retired_by_its_old_tag(self):
        self.old_tag("clock-commits-r3")
        self.commit({"tests/test_old.py": page(test("p1-t2-r1"))})
        other = self.another()
        self.assertIn("on no spec page", self.lists(other, "clock-commits-r4", ok=False).stderr)
        self.lists(other, "clock-commits-r3")
        self.assertEqual(self.board.owed(self.rec(), other), ["clock-commits-r3"])

    def test_no_new_one_takes_a_name_an_old_test_proves(self):
        import changeorder
        self.old_tag("clock-commits-r3")
        self.assertEqual(changeorder.plan(self.vault, self.order_for())[1]["added"], ["clock-commits-r4"])

    def test_nothing_the_spec_dropped_is_asked_of_the_owner(self):
        import floor
        run, gone = {"id": R1, "lines": ["  run:: owner"]}, {"id": R2, "lines": ["  removed:: x"]}
        self.assertEqual(floor._asks([run, gone]), "run")
        self.assertIsNone(floor._asks([dict(gone, lines=["  run:: owner", "  removed:: x"])]))


if __name__ == "__main__":\n    raise SystemExit(pytest.main())\n'))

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


class TheFifthReview(S.Spec):
    refused = TheThirdReview.refused

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def test_one_met_changed_and_dropped_with_no_test_settles_at_once(self):
        import unplanned
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.confirmed(one=page(test(R1)))
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.spec(words={R2: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        self.assertEqual(self.board.owed(self.rec(), TASK), [R2])
        self.spec(R1)
        self.lists(TASK, R2)
        self.assertEqual(self.board.owed(self.rec(), TASK), [])
        self.assertEqual([r["missing"] for r in unplanned.coverage_rows(self.rec()) if R2 in r["missing"]], [])
        self.assertIn("%s · removed" % R2, self.show(R2))

    def test_the_check_of_one_changed_since_builds_nothing(self):
        import closing
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "met"})
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], status="done"), "test", NOW, "set", {})
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R2], extra={"kind": "tests"})
        self.assertEqual(closing._built(self.rec(), TASK, R1), oid)
        self.spec(words={R1: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        self.assertIsNone(closing._built(self.rec(), TASK, R1))
        self.assertIn("not proven", self.show(R1))

    def test_a_mark_of_the_file_under_a_condition_changes_its_frozen_tests(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        for more in ("try:\n    import q\nexcept ImportError:\n    pytestmark = pytest.mark.skip\n", "pytestmark = []\npytestmark += [pytest.mark.skip]\n",
                     "test_one.__test__ = False\n"):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(test(R1), self.two, more))

    def test_a_mark_by_a_name_is_read_as_what_the_name_stands_for(self):
        slow = 'slow = pytest.mark.skipif(%s, reason="r")\n'
        self.confirmed(covers=(R1, R2), one=page(slow % "not NET", "@slow\n" + test(R1), self.two))
        self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(slow % "True", "@slow\n" + test(R1), self.two))

    def test_a_mark_made_for_another_test_changes_no_frozen_one(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.confirmed(covers=(R2,), one=page('CASES = [pytest.param(1, marks=pytest.mark.xfail(reason="x"))]\nlater = pytest.mark.skip(reason="x")\n',
                                              test(R1), self.two))

    def test_a_new_one_takes_no_dropped_one_s_name(self):
        import changeorder
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(R1)
        order = lambda rid: changeorder.parse("# Change order\n\n## The Clock#^clock-commits\n\n### Added\n- The clock shall ring.%s\n"
                                              "  example:: when it ticks, then it rings\n" % rid)
        self.assertEqual(changeorder.plan(self.vault, order(""))[1]["added"], ["clock-commits-r3"])
        with self.assertRaises(changeorder.Refused) as got:
            changeorder.plan(self.vault, order(" ^" + R2))
        self.assertIn("is one the spec dropped", str(got.exception))

    def test_one_retired_by_an_older_task_is_retired(self):
        import vaultnotes
        tasks = {"p1-t2-a": {"state": "done", "requirements": [{"id": R1, "spec": True, "removed": True}]},
                 "p1-t10-a": {"state": "done", "requirements": [{"id": R1, "spec": True}]}}
        self.assertEqual(vaultnotes.retired(tasks), {R1})

    def test_a_task_opened_again_by_a_drop_says_so(self):
        """The efficiency screen counts no refused report for a task that was given more to do."""
        self.confirmed(one=page(test(R1)))
        self.spec(R2)
        self.lists(TASK, R1)
        self.assertEqual(self.rec().tasks[TASK]["gained"], [R1])


class TheSixthReview(S.Spec):
    refused = TheThirdReview.refused

    def order_for(self, rid=""):
        import changeorder
        return changeorder.parse("# Change order\n\n## The Clock#^clock-commits\n\n### Added\n- The clock shall ring.%s\n"
                                 "  example:: when it ticks, then it rings\n" % rid)

    def old_tag(self, rid):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| p1-t2-r1 | %s |\n" % rid)

    def test_the_page_gets_the_name_the_order_says(self):
        import changeorder
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R1)
        texts, result = changeorder.plan(self.vault, self.order_for())[:2]
        self.assertEqual(result["added"], ["clock-commits-r3"])
        self.assertIn("- The clock shall ring. ^clock-commits-r3", "".join(texts.values()))

    def test_one_dropped_with_no_test_asks_for_no_order(self):
        import floor
        task = self.another(R1, R2)
        self.confirmed(task, one=page(test(R1)))
        half = lambda: floor.half_planned(self.rec().tasks[task], self.board.task_orders(self.rec(), task))
        self.assertTrue(half())
        self.spec(R1)
        self.lists(task, R2)
        self.assertFalse(half())
        self.assertIn("it had no test to retire", self.show(self.order(task, covers=(), kind="code", code="A = 1\n")))

    def test_a_task_met_but_for_one_dropped_gets_its_check(self):
        import floor
        task = self.another(R1, R2)
        self.board.met(self.vault, R1, "x:1", "planner", NOW, task=task)
        self.assertFalse(floor.all_met(self.rec().tasks[task]))
        self.spec(R1)
        self.lists(task, R2)
        self.assertTrue(floor.all_met(self.rec().tasks[task]))

    def test_a_mark_put_on_the_file_or_a_test_by_a_call_changes_it(self):
        head, two = "pytestmark = [pytest.mark.slow]\n", test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(head, test(R1), two))
        for more in ('pytestmark.append(pytest.mark.skip(reason="flaky"))\n', 'pytest.mark.skip(reason="later")(test_one)\n'):
            self.refused("test_one (%s) is changed" % R1, covers=(R2,), one=page(head, test(R1), two, more))

    def test_one_no_task_listed_is_retired_by_its_old_tag(self):
        self.old_tag("clock-commits-r3")
        self.commit({"tests/test_old.py": page(test("p1-t2-r1"))})
        other = self.another()
        self.assertIn("on no spec page", self.lists(other, "clock-commits-r4", ok=False).stderr)
        self.lists(other, "clock-commits-r3")
        self.assertEqual(self.board.owed(self.rec(), other), ["clock-commits-r3"])

    def test_no_new_one_takes_a_name_an_old_test_proves(self):
        import changeorder
        self.old_tag("clock-commits-r3")
        self.assertEqual(changeorder.plan(self.vault, self.order_for())[1]["added"], ["clock-commits-r4"])

    def test_nothing_the_spec_dropped_is_asked_of_the_owner(self):
        import floor
        run, gone = {"id": R1, "lines": ["  run:: owner"]}, {"id": R2, "lines": ["  removed:: x"]}
        self.assertEqual(floor._asks([run, gone]), "run")
        self.assertIsNone(floor._asks([dict(gone, lines=["  run:: owner", "  removed:: x"])]))


class TheSeventhReview(S.Spec):
    refused = TheThirdReview.refused

    def test_what_stops_a_class_s_tests_changes_them(self):
        head = "class Base:\n    @pytest.mark.req(\"%s\")\n    def test_one(self):\n        assert 1\n" % R1
        mine, two = "class TestB(Base):\n    step = 1\n", test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(head, mine, two))
        for more in ("    test_one = None\n", "\n    def __init__(self):\n        self.step = 1\n"):
            self.refused("TestB::test_one (%s) is changed" % R1, covers=(R2,), one=page(head, mine + more, two))

    def test_tests_one_task_retired_are_not_owed_by_another(self):
        self.confirmed(one=page(test(R1)))
        other, last = self.another(R1), self.another(R1)
        self.spec(R2)
        self.lists(other, R1)
        self.assertEqual(self.board.owed(self.rec(), other), [R1])
        self.confirmed(other, one="A = 1\n")
        self.lists(last, R1)
        self.assertEqual(self.board.owed(self.rec(), last), [])
        self.assertIn("%s · removed" % R1, self.show(R1))

    def test_a_commit_the_repository_does_not_hold_is_not_accepted(self):
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.board.report_done(self.vault, oid, "a" * 40, {R1: "test_one"}, "smiths", NOW)
        self.not_ruled(oid, self.answer(oid), "the repository holds no such commit")


class TheEighthReview(S.Spec):
    """Whether a dropped requirement's tests are there still: what each order accepted and retired, by repository."""
    refused = TheThirdReview.refused
    gone = "\n> [!pending] change order 2026-12-29-design-once\n> Removed: clock-commits-r1\n"

    def owes(self, task=TASK):
        self.lists(task, R1)
        self.assertEqual(self.board.owed(self.rec(), task), [R1])
        self.assertIn("its tests not retired yet", self.show(R1))
        with open(os.path.join(self.vault, self.rec().tasks[task]["note"])) as h:
            self.assertIn("removed:: the spec drops it: its tests are retired", h.read())

    def test_tests_accepted_while_a_change_that_removes_it_waits(self):
        self.spec(state="pending", callout=self.gone)
        self.confirmed(one=page(test(R1)))
        self.owes()

    def test_an_order_judged_before_the_task_says_so_retires_nothing(self):
        self.confirmed(one=page(test(R1)))
        self.spec(R2)
        self.confirmed(covers=(), two=page(test(R2, "assert clock() == 2", "two")))
        self.owes()

    def test_a_code_order_retires_no_test_an_old_tag_names(self):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| p1-t2-r1 | %s |\n" % R1)
        self.spec(R2)
        self.confirmed(covers=(), kind="code", code="A = 1\n")
        self.owes()

    def test_tests_retired_in_the_repository_are_not_owed_for_an_owner_s_chore(self):
        self.confirmed(one=page(test(R1)))
        r = self.run_board("add", "task", "p1-clock1", "A run", "--component", "owner", "--chore", where="planner")
        chore, other, last = r.stdout.split()[0], self.another(R1), self.another(R1)
        r = self.run_board("add", "requirement", chore, "--spec", R1, "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = self.board.add_order(self.vault, chore, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], status="done", says={R1: "abc"}, said_at=NOW + 9), "test", NOW, "set", {})
        self.spec(R2)
        self.lists(other, R1)
        self.confirmed(other, one="A = 1\n")
        self.lists(last, R1)
        self.assertEqual(self.board.owed(self.rec(), last), [])

    def test_a_check_says_what_the_spec_said_then(self):
        oid = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={
            "kind": "met", "status": "reported", "report": {"met": {R1: "x:1"}}})
        with self.board.locked(self.vault):
            rec = self.rec()
            o = dict(rec.orders[oid], status="done")
            self.board._says(self.vault, rec, o, NOW)
            self.board._save(self.vault, rec, "orders", o, "test", NOW, "set", {})
        self.assertIn("%s · proven" % R1, self.show(R1))
        self.spec(words={R1: "The clock shall commit twice."})
        self.assertIn("not proven since the spec changed it", self.show(R1))
        self.assertIsNone(__import__("specreqs").accepted(self.rec(), R1), "it accepted no test")

    def test_a_constructor_in_a_class_with_a_base_from_elsewhere(self):
        head = "from base import ClockBase\n\n\nclass TestB(ClockBase):\n    @pytest.mark.req(\"%s\")\n    def test_one(self):\n        assert 1\n" % R1
        two, more = test(R2, "assert clock() == 2", "two"), "\n    def __init__(self):\n        self.step = 1\n"
        self.confirmed(covers=(R1, R2), one=page(head, two))
        self.refused("TestB::test_one (%s) is changed" % R1, covers=(R2,), one=page(head + more, two))


if __name__ == "__main__":
    unittest.main()
