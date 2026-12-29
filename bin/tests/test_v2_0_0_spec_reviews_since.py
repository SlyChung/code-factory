#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the reviews from the seventeenth found. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reviews_since.py'
"""
import glob
import json
import os
import sys
import time
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_reviews_end as E  # noqa: E402
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, MIN, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.MIN, S.R1, S.R2, S.TASK, S.page, S.test


def dated(t):
    return unittest.mock.patch.dict(os.environ, {"GIT_COMMITTER_DATE": "@%d +0000" % t})


def component(case, task, name):
    """The task's component, as the record has it."""
    path, = [p for p in glob.glob(os.path.join(case.vault, "Board/record/**/*.json"), recursive=True) if task in p]
    with open(path) as h:
        text = h.read()
    case.assertEqual(text.count('"component": "alpha"'), 1)
    with open(path, "w") as h:
        h.write(text.replace('"component": "alpha"', '"component": %s' % json.dumps(name)))


class TheSeventeenthReview(S.Spec):
    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))

    def checked(self, oid):
        """The inspector's merge order at the commit an order was reported at."""
        sha = self.o(oid)["report"]["commit"]
        merge = self.board.add_order(self.vault, TASK, "inspector", NOW, who="kit", extra={"kind": "merge", "commit": sha, "repo": "alpha"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, merge, "inspector", NOW)
        self.board.checked(self.vault, merge, sha, "inspector", NOW)

    def again(self, oid, rid, **files):
        self.board.report_done(self.vault, oid, self.commit({"tests/test_%s.py" % k: v for k, v in files.items()}), {rid: "test_x"}, "smiths", NOW)

    def test_a_checked_merge_takes_no_wrong_change_of_an_order(self):
        for denied in (False, True):
            with self.subTest(denied=denied):
                oid = self.order(covers=(R2,), one=page(test(R1, "pass" if denied else "return"), self.two))
                if denied:
                    E.TheTwelfthReview.no(self, oid, R2)
                self.checked(oid)
                if denied:
                    self.again(oid, R2, more=page(test(R2, name="more")))
                self.not_ruled(oid, self.answer(oid), "test_one (%s) is changed" % R1)

    def test_nor_does_it_freeze_a_denied_one(self):
        oid = self.order(self.another(R1), new=page(test(R1, name="new")))
        E.TheTwelfthReview.no(self, oid)
        self.checked(oid)
        self.again(oid, R1, new=page(test(R1, "assert clock() == 9", "new")))
        self.filed(oid, self.answer(oid))

    def test_what_the_spec_changed_since_is_proven_on_no_screen(self):
        sys.path.insert(0, os.path.join(S.I.HERE, "..", "..", "monitor", "collector"))
        import work_source

        def proven():
            doc = work_source.work(self.rec(), [], NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            return next(t["proven"] for t in doc["tasks"] if t["id"] == task)
        task = self.another(R1, R2)
        self.confirmed(task, new=page(test(R1, name="new")))
        self.confirmed(task, kind="code", a=page(test(R1, name="a")))
        self.order(task, covers=(R2,), more=page(test(R2, name="more")))
        self.assertEqual(proven(), 1)
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        self.assertEqual((self.board.owed(self.rec(), task), proven()), ([R1], 0))


class TheEighteenthReview(S.Spec):
    MEND = E.TheTwelfthReview.MEND

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def test_the_phase_s_check_is_no_work_in_a_repository(self):
        day = int(time.time()) - 9 * 86400              # the fixture's first order was picked now
        check = self.board.add_order(self.vault, TASK, "inspector", day, who="kit", extra={"kind": "phase"})
        self.board.settle(self.vault, day)
        self.board.pick(self.vault, check, "inspector", day)
        os.environ["GIT_COMMITTER_DATE"] = "@%d +0000" % (day + 86400)
        self.commit({"tests/test_old.py": page(test(R1))})
        del os.environ["GIT_COMMITTER_DATE"]
        self.confirmed(covers=(R2,), two=page(self.two))
        oid = self.order(covers=(R2,), old=page(test(R1, "assert clock() == 1 or True")))
        self.not_ruled(oid, self.answer(oid), "test_one (%s) is changed" % R1)

    def test_the_owner_s_confirm_of_another_takes_no_denied_test(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        E.TheTwelfthReview.no(self, first)
        top = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.board.rule(self.vault, top, "confirm", None, "owner", NOW)
        E.TheTwelfthReview.again(self, first, one=page(test(R1, self.MEND)))

    def test_no_code_meets_a_requirement_the_spec_drops(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(R2)
        task = self.another(R1)
        r = self.run_board("met", R1, "--task", task, "--where", "x.py:1", where="planner")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("a tests order retires its tests", r.stderr)
        self.assertEqual(self.board.owed(self.rec(), task), [R1])


class TheNineteenthReview(S.Spec):
    def test_a_denied_test_of_a_task_that_names_no_repository_is_mended(self):
        now = int(time.time())
        task = self.another(R1)
        component(self, task, None)
        with dated(now + 60):
            first = self.order(task, at=now, one=page(test(R1)))
            E.TheTwelfthReview.no(self, first)
        with dated(now + 86460):
            other = self.order(task, at=now + 86400, one=page(test(R1, E.TheTwelfthReview.MEND)))
        self.filed(other, self.answer(other))

    def test_no_code_meets_one_the_spec_dropped_and_the_task_does_not_say_so_yet(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        task = self.another(R1)
        self.spec(R2)
        r = self.run_board("met", R1, "--task", task, "--where", "x.py:1", where="planner")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("`factory board add requirement %s --spec %s`" % (task, R1), r.stderr)


class TheTwentiethReview(S.Spec):
    def test_an_owner_s_chore_counts_its_own_pick(self):
        task = self.another(R1)
        component(self, task, "owner")
        day = int(time.time()) - 9 * 86400              # before the fixture's first order
        with dated(day + 60):
            first = self.order(task, at=day, one=page(test(R1)))
            E.TheTwelfthReview.no(self, first)
        with dated(day + 120):
            E.TheTwelfthReview.again(self, first, one=page(test(R1, E.TheTwelfthReview.MEND)))

    def rebased(self, **files):
        """The branch as it was before the tests, with these on it. -> the commit"""
        self.git("checkout", "-q", "-B", "again", self.start)
        return self.commit({"tests/test_%s.py" % k: v for k, v in files.items()})

    def test_a_rebased_branch_keeps_the_accepted_tests(self):
        self.confirmed(covers=(R2,), two=page(test(R2, "assert clock() == 2", "two")))
        self.start = self.git("rev-parse", "HEAD")
        task = self.another(R1)
        oid = self.order(task, kind="one", one=page(test(R1)))
        self.filed(oid, self.answer(oid))
        self.board.report_done(self.vault, oid, self.rebased(one=page(test(R1, "pass"))), {R1: "test_one"}, "smiths", NOW)
        self.not_ruled(oid, self.answer(oid), "test_one (%s) is changed" % R1)
        self.board.rule(self.vault, oid, "deny", "a test is changed", "owner", NOW, failed=[R1])
        self.board.free(self.vault, oid, "owner", NOW) if self.o(oid)["status"] == "stuck" else None
        self.board.report_done(self.vault, oid, self.rebased(one=page(test(R1)), x="x = 1\n"), {R1: "test_one"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))
        other = self.order(covers=(R2,), one=page(test(R1, "pass")))
        self.not_ruled(other, self.answer(other), "test_one (%s) is changed" % R1)

    def test_and_another_s_order_keeps_them_there_too(self):
        self.confirmed(covers=(R2,), two=page(test(R2, "assert clock() == 2", "two")))
        self.start = self.git("rev-parse", "HEAD")
        self.confirmed(one=page(test(R1)))
        self.rebased(one=page(test(R1)))
        oid = self.order(covers=(R2,), one=page(test(R1, "pass")))
        self.not_ruled(oid, self.answer(oid), "test_one (%s) is changed" % R1)


if __name__ == "__main__":
    unittest.main()
