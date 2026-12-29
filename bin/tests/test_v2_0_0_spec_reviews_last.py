#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the last reviews found: whether a dropped requirement's tests are there still, and what stops a class's
tests. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reviews_last.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_reviews_later as L  # noqa: E402
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, MIN, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.MIN, S.R1, S.R2, S.TASK, S.page, S.test


class TheSeventhReview(S.Spec):
    refused = L.TheThirdReview.refused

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
    refused = L.TheThirdReview.refused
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


class TheNinthReview(S.Spec):
    def test_an_order_no_repository_can_be_found_for_is_not_accepted(self):
        r = self.run_board("add", "task", "p1-clock1", "The clock again", "--component", "alhpa", "--owner", "smiths", where="planner")
        self.assertIn("alhpa is no crew's repository: a task's component is the one it works in (alpha), vault or owner", r.stderr)
        oid = self.order(one=page(test(R1)))
        with self.board.locked(self.vault):
            rec = self.rec()
            o = rec.orders[oid]
            self.board._save(self.vault, rec, "orders", dict(o, report=dict(o["report"], commit="a" * 40)), "test", NOW, "set", {})
            task = rec.tasks[TASK]
            self.board._save(self.vault, rec, "tasks", dict(task, front=dict(task["front"], component="")), "test", NOW, "set", {})
        self.not_ruled(oid, self.answer(oid), "no one repository of the crews' that holds that commit")
        self.assertIn("refused as it stands: the kit finds no one repository", "\n".join(self.ins.brief(self.config(), oid)))

    def test_one_dropped_is_removed_only_once_every_repository_retired_its_tests(self):
        import specreqs
        self.confirmed(one=page(test(R1)))
        os.makedirs(os.path.join(self.root, "smiths", "beta", ".git"))
        r = self.run_board("add", "task", "p1-clock1", "The page", "--component", "beta", "--owner", "smiths", where="planner")
        beta = r.stdout.split()[0]
        self.spec(R2)
        self.lists(beta, R1)
        self.assertEqual(self.board.owed(self.rec(), beta), [], "its repository has no test of it")
        self.assertIn("its tests not retired yet in alpha", self.show(R1))
        self.assertEqual(self.board.retired_requirements(self.vault), set())
        self.assertEqual(specreqs.tests_left(self.rec(), R1, set()), {"alpha"})

    def test_an_old_test_retired_once_is_owed_by_nobody(self):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("| Old tag | Requirement |\n| --- | --- |\n| p1-t2-r1 | %s |\n" % R1)
        self.commit({"tests/test_old.py": page(test("p1-t2-r1"))})
        self.spec(R2)
        other = self.another()
        self.lists(other, R1)
        self.confirmed(other, old="A = 1\n")
        r = self.run_board("add", "task", "p1-clock1", "A run", "--component", "owner", "--chore", where="planner")
        self.lists(r.stdout.split()[0], R1)
        self.assertEqual(self.board.owed(self.rec(), r.stdout.split()[0]), [])

    def test_no_row_and_no_run_is_asked_for_one_dropped(self):
        task = self.another()
        self.assertEqual(self.run_board("add", "requirement", task, "--spec", R1, "--run-owner", where="planner").returncode, 0)
        self.confirmed(task, one=page(test(R1)))
        self.spec(R2)
        self.lists(task, R1)
        said = "\n".join(self.ins.brief(self.config(), self.order(task, kind="code", code="A = 1\n")))
        self.assertIn("nothing of it is judged here: it has no row", said)
        self.assertNotIn("the owner's to run", said)

    def test_a_drop_taken_back_is_owed_again(self):
        for tests in (False, True):
            with self.subTest(tests=tests):
                task = self.another(R1)
                if tests:
                    self.confirmed(task, one=page(test(R1)))
                self.spec(R2)
                self.lists(task, R1)
                self.spec()
                oid = self.order(task, one="A = 1\n")
                if tests:
                    self.not_ruled(oid, self.answer(oid), "test_one (%s) is deleted" % R1)
                self.assertNotIn("%s · proven" % R1, self.show(R1))
                self.board.unmeet(self.vault, NOW)
                self.assertEqual(self.board.owed(self.rec(), task), [R1])
                self.assertIn("not proven", self.show(R1))
                self.assertNotIn("already", self.show(task))


class TheTenthReview(S.Spec):
    def test_an_order_does_not_stand_on_one_that_changed_a_test_it_may_not(self):
        two = test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(test(R1), two))
        bad = self.order(covers=(R2,), one=page(test(R1, "pass"), two))
        on_it = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.not_ruled(on_it, self.answer(on_it), "test_one (%s) is changed by %s" % (R1, bad))
        self.commit({"tests/test_one.py": page(test(R1), two)})
        self.confirmed(covers=(R2,), again=page(test(R2, name="again")))

    def test_nor_waits_for_one_that_may(self):
        self.confirmed(one=page(test(R1)))
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.order(other, one=page(test(R1, "assert clock() == 3")))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))

    def test_words_changed_between_the_tests_and_the_code_are_owed(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(words={R1: "The clock shall commit twice."})
        code = self.order(covers=(R1, R2), kind="code", code="A = 1\n")
        self.assertIn("the spec changed it since its tests were accepted", "\n".join(self.ins.brief(self.config(), code)))
        self.filed(code, self.answer(code))
        self.assertEqual(self.board.owed(self.rec(), TASK), [R1])
        self.assertNotEqual(self.board.task_state(self.rec(), TASK), "done")
        self.confirmed(one=page(test(R1, "assert clock() == 3"), test(R2, "assert clock() == 2", "two")))
        self.confirmed(kind="code", code="A = 2\n")
        self.assertEqual((self.board.owed(self.rec(), TASK), self.board.task_state(self.rec(), TASK)), ([], "done"))

    def test_and_before_the_code_too(self):
        self.confirmed(one=page(test(R1)))
        self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "code"})
        self.assertEqual(self.board.unmeet(self.vault, NOW), [])
        self.spec(words={R1: "The clock shall commit twice."})
        self.assertEqual(self.board.unmeet(self.vault, NOW), [(TASK, R1)])
        self.assertEqual(self.board.unmeet(self.vault, NOW), [], "said once")


class TheEleventhReview(S.Spec):
    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def test_a_change_is_the_order_s_that_made_it_not_of_one_on_top(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.order(other, one=page(test(R1, "assert clock() == 3"), self.two))
        self.order(covers=(R2,), kind="code", code="A = 1\n")
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))

    def test_nor_does_a_newer_order_that_may_change_it_hide_an_older_one_s(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        bad = self.order(covers=(R2,), one=page(test(R1, "pass"), self.two))
        self.order(self.another(R1), other=page(test(R1, "assert clock() == 3", "three")))
        oid = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.not_ruled(oid, self.answer(oid), "is changed by %s" % bad)

    def test_an_order_stands_on_one_that_took_off_only_the_tag_it_may(self):
        both = '@pytest.mark.req("%s")\n' % R2 + test(R1)
        self.confirmed(covers=(R1, R2), one=page(both))
        self.spec(state="pending", callout=CHANGED)
        other = self.another(R1)
        self.order(other, one=page(test(R2), test(R1, "assert clock() == 3", "new")))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))

    def test_the_task_of_any_kind_of_order_owes_words_changed_meanwhile(self):
        for kind in ("one", None):
            with self.subTest(kind=kind):
                self.spec()
                task = self.another(R1)
                oid = self.order(task, kind=kind, **{"k%s" % kind: page(test(R1, "assert clock() == '%s'" % kind))})
                if kind == "one":
                    self.filed(oid, self.answer(oid))
                    self.board.report_done(self.vault, oid, self.commit({"k.py": "A = 1\n"}), {}, "smiths", NOW)
                self.spec(words={R1: "The clock shall commit twice."})
                self.filed(oid, self.answer(oid))
                self.assertEqual(self.board.owed(self.rec(), task), [R1])

    def test_the_vault_check_says_its_faults_with_an_order_that_cannot_be_read(self):
        import fleetcheck
        import glob
        oid = self.order(one=page(test(R1)))
        path, = [p for p in glob.glob(os.path.join(self.vault, "Board", "record", "**", "*.json"), recursive=True) if oid in p]
        with open(path, "w") as h:
            h.write("{")
        self.assertIsInstance(fleetcheck.check_vault(self.config()), list)

    def test_a_task_that_retires_tests_after_it_was_built_is_marked_again(self):
        import theloop
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.confirmed(covers=(R1, R2), kind="code", code="A = 1\n")
        with self.board.locked(self.vault):          # its own requirements, of the fixture's
            rec = self.rec()
        orders = lambda: [w for _, w in theloop.vault_orders(self.config(), self.rec(), NOW, 0) if TASK in w]
        self.assertEqual(self.board.task_state(rec, TASK), "done")
        self.assertEqual((len(orders()), orders()), (1, []))
        self.spec(R2)
        self.lists(TASK, R1)
        self.confirmed(one=page(self.two))
        self.assertEqual((len(orders()), orders()), (1, []))


if __name__ == "__main__":
    unittest.main()
