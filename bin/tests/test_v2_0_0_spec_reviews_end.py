#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the reviews from the eleventh found: orders that stand on another's work that
nobody took yet. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reviews_end.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_reviews_later as L  # noqa: E402
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, MIN, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.MIN, S.R1, S.R2, S.TASK, S.page, S.test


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

    def test_nor_may_it_once_that_order_is_confirmed(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        self.confirmed(self.another(R1), one=page(test(R1, "assert clock() == 3"), self.two))
        oid = self.order(covers=(R2,), one=page(test(R1, "pass"), self.two))
        self.not_ruled(oid, self.answer(oid), "is changed, here or in a commit this stands on")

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


class TheTwelfthReview(S.Spec):
    """An order whose commit stands on the denied work of another."""
    MEND = "assert clock() == 9"

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def no(self, oid, rid=R1, **more):
        self.deny(oid, dict({"requirement": rid, "question": "exercises", "where": "tests/test_one.py:1", "what": "it checks nothing"}, **more))

    def again(self, oid, at=NOW, kind=None, **files):
        self.board.report_done(self.vault, oid, self.commit({"tests/test_%s.py" % k: v for k, v in files.items()}), {R1: "test_one"},
                               "smiths", at)
        self.filed(oid, self.answer(oid))

    def replaced(self, oid, at=NOW, task=TASK, covers=(R1,), **files):
        """Denied again, it is stuck, and another of its task replaces it, reported at these files. -> the other"""
        self.board.report_done(self.vault, oid, self.commit({"again.txt": "1\n"}), {covers[0]: "test_one"}, "smiths", at)
        self.no(oid, covers[0], on="named")
        self.assertEqual(self.o(oid)["status"], "stuck")
        other = self.order(task, covers=covers, at=at, **(files or {"new": page(test(R1, name="new"))}))
        self.board.withdraw(self.vault, oid, other, "planner", at)
        return other

    def changed(self, kind="tests"):
        """An order that rightly rewrote a frozen test, one on top of it, and the first one denied. -> their names"""
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        first = self.order(self.another(R1), kind=kind, one=page(test(R1, "assert clock() == 3"), self.two))
        top = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.no(first)
        return first, top

    def test_an_order_mends_its_own_new_test_after_one_on_top_was_confirmed(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.no(first)
        self.again(first, one=page(test(R1, self.MEND)))

    def test_so_does_the_one_that_replaces_it(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.no(first)
        other = self.replaced(first, one=page(test(R1, self.MEND)))
        self.filed(other, self.answer(other))
        oid = self.order(self.another(R1), one=page(test(R1, "pass")))        # taken now: frozen for the next
        self.not_ruled(oid, self.answer(oid), "test_one", "is changed")

    def test_an_order_stands_on_a_denied_change_its_order_mended(self):
        first, top = self.changed()
        self.again(first, one=page(test(R1, self.MEND), self.two))
        self.filed(top, self.answer(top))

    def test_or_whose_replacement_is_at_it(self):
        first, top = self.changed()
        self.replaced(first, task=self.o(first)["task"])
        self.filed(top, self.answer(top))

    def test_a_wrong_change_is_refused_still_once_its_order_is_withdrawn(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        bad = self.order(covers=(R2,), one=page(test(R1, "pass"), self.two))
        top = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.no(bad, R2)
        self.replaced(bad, covers=(R2,), new=page(test(R2, name="new")))
        self.not_ruled(top, self.answer(top), "is changed, here or in a commit this stands on")

    def test_an_order_of_two_phases_is_judged_there_by_the_one_it_was_in(self):
        first, top = self.changed("one")
        self.again(first, one=page(test(R1, self.MEND), self.two))
        self.assertEqual(self.o(first)["phase"], "code")
        self.filed(top, self.answer(top))

    def test_the_first_tests_of_a_repository_are_written_again_by_the_next_order(self):
        import time
        now = int(time.time())
        os.environ["GIT_COMMITTER_DATE"] = "@%d +0000" % (now + 50)
        self.addCleanup(os.environ.pop, "GIT_COMMITTER_DATE", None)
        first = self.order(at=now, one=page(test(R1)))
        self.no(first)
        self.commit({"x.txt": "1\n"})
        os.environ["GIT_COMMITTER_DATE"] = "@%d +0000" % (now + 200)
        other = self.replaced(first, at=now + 100, one=page(test(R1, self.MEND)))
        self.filed(other, self.answer(other))


class TheThirteenthReview(S.Spec):
    """A test is frozen once an inspector confirmed an order for its requirement with it there."""
    MEND, no = TheTwelfthReview.MEND, TheTwelfthReview.no
    refused = L.TheThirdReview.refused

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def again(self, oid, **files):
        self.board.report_done(self.vault, oid, self.commit(files), {R1: "test_one", R2: "test_more"}, "smiths", NOW)

    def test_the_tests_a_two_phase_order_had_accepted_stay_so_when_it_is_withdrawn(self):
        good, code = test(R1), {R1: "test_one"}
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(kind="one", one=page(good, test(R1, "pass", "bad")))
        self.no(first)
        self.again(first, **{"tests/test_one.py": page(good, test(R1, self.MEND, "bad"))})
        self.filed(first, self.answer(first))
        self.board.report_done(self.vault, first, self.commit({"a.py": "A = 1\n"}), code, "smiths", NOW)
        self.deny(first, {"requirement": R1, "question": "matches", "where": "a.py:1", "what": "it is wrong"})
        self.assertEqual(self.o(first)["status"], "stuck")
        other = self.order(one=page(test(R1, "pass"), test(R1, self.MEND, "bad")))
        self.board.withdraw(self.vault, first, other, "planner", NOW)
        self.not_ruled(other, self.answer(other), "test_one (%s) is changed" % R1)

    def test_a_frozen_test_moved_is_frozen_where_it_is(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1)), two=page(self.two))
        os.remove(os.path.join(self.repo, "tests/test_one.py"))
        first = self.order(covers=(R2,), moved=page(test(R1)))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.no(first, R2)
        self.again(first, **{"tests/test_moved.py": page(test(R1, "pass"))})
        self.not_ruled(first, self.answer(first), "test_one (%s) is changed" % R1)

    def test_so_is_one_that_another_s_order_for_the_requirement_was_confirmed_with(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        self.confirmed(self.another(R1), more=page(test(R1, name="more")))
        self.no(first)
        self.again(first, **{"tests/test_one.py": page(test(R1, "pass"))})
        self.not_ruled(first, self.answer(first), "test_one (%s) is changed" % R1)

    def test_one_never_taken_is_mended_however_often_it_was_denied(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.no(first)
        self.again(first, **{"tests/test_one.py": page(test(R1, self.MEND))})
        self.confirmed(covers=(R2,), three=page(test(R2, name="three")))
        self.no(first, on="named")
        other = self.order(one=page(test(R1, "assert clock() == 10")))
        self.board.withdraw(self.vault, first, other, "planner", NOW)
        self.filed(other, self.answer(other))


class TheFourteenthReview(S.Spec):
    MEND, no, again = TheTwelfthReview.MEND, TheTwelfthReview.no, TheThirteenthReview.again

    def setUp(self):
        super().setUp()
        self.confirmed(covers=(R2,), two=page(test(R2, "assert clock() == 2", "two")))

    def test_the_replacement_mends_it_too_however_often(self):
        first = self.order(one=page(test(R1)))
        self.no(first)
        self.again(first, **{"x.txt": "1\n"})
        self.no(first, on="named")
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        other = self.order(one=page(test(R1, self.MEND)))
        self.board.withdraw(self.vault, first, other, "planner", NOW)
        self.no(other)
        self.confirmed(covers=(R2,), three=page(test(R2, name="three")))
        self.again(other, **{"tests/test_one.py": page(test(R1, "assert clock() == 10"))})
        self.filed(other, self.answer(other))

    def test_an_order_the_owner_denied_mends_its_own_too(self):
        first = self.order(one=page(test(R1)))
        self.board.rule(self.vault, first, "deny", "it checks nothing", "owner", NOW, failed=[R1])
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.again(first, **{"tests/test_one.py": page(test(R1, self.MEND))})
        self.filed(first, self.answer(first))


class TheFifteenthReview(S.Spec):
    """An order that has not reported yet what it committed."""
    MEND = TheTwelfthReview.MEND

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def begun(self, task=TASK, **files):
        oid = self.board.add_order(self.vault, task, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.minute = self.minute or 0
        if files:
            self.commit({"tests/test_%s.py" % k: v for k, v in files.items()})
        return oid

    def test_it_mends_what_an_order_on_top_brought_in(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.begun(one=page(test(R1)))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))
        self.board.report_done(self.vault, first, self.commit({"tests/test_one.py": page(test(R1, self.MEND))}), {R1: "test_one"}, "smiths", NOW)
        self.filed(first, self.answer(first))

    def test_one_on_top_of_its_rightful_change_is_confirmed(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        self.begun(self.another(R1), one=page(test(R1, "assert clock() == 3"), self.two))
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))

    def test_an_order_confirmed_at_the_same_commit_does_not_freeze_it(self):
        self.confirmed(covers=(R2,), two=page(self.two))
        first = self.order(one=page(test(R1)))
        sha = self.o(first)["report"]["commit"]
        other = self.board.add_order(self.vault, TASK, "smiths", NOW, who="planner", covers=[R2], extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, other, "smiths", NOW)
        self.board.report_done(self.vault, other, sha, {R2: "test_two"}, "smiths", NOW)
        self.filed(other, self.answer(other))
        TheTwelfthReview.no(self, first)
        TheTwelfthReview.again(self, first, one=page(test(R1, self.MEND)))


class TheSixteenthReview(S.Spec):
    begun = TheFifteenthReview.begun

    def setUp(self):
        super().setUp()
        self.two = test(R2, "assert clock() == 2", "two")

    def wrong(self, where, **files):
        oid = self.order(covers=(R2,), **files)
        self.not_ruled(oid, self.answer(oid), "%s (%s) is " % (where, R1))

    def test_an_order_beneath_may_change_its_tests_whatever_else_of_its_task_was_confirmed(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        task = self.another(R1, R2)
        first = self.begun(task)
        self.confirmed(task, covers=(R2,), other=page(test(R2, name="other")))
        sha = self.commit({"tests/test_one.py": page(test(R1, "assert clock() == 3"), self.two)})
        self.board.report_done(self.vault, first, sha, {R1: "test_one"}, "smiths", NOW)
        self.confirmed(covers=(R2,), more=page(test(R2, name="more")))

    def test_mail_picked_early_is_no_order_s_work(self):
        import time
        day = int(time.time()) - 9 * 86400              # the fixture's first order was picked now
        self.board.add_order(self.vault, TASK, "smiths", day, who="kit", extra={"kind": "mail", "text": "a letter"})
        mail, = [o["id"] for o in self.rec().orders.values() if o.get("kind") == "mail"]
        self.board.settle(self.vault, day)
        self.board.pick(self.vault, mail, "smiths", day)
        os.environ["GIT_COMMITTER_DATE"] = "@%d +0000" % (day + 86400)
        old = "def test_old():\n    assert 1\n"
        self.commit({"tests/test_old.py": page(old, test(R1))})
        del os.environ["GIT_COMMITTER_DATE"]
        self.confirmed(covers=(R2,), two=page(self.two))
        self.wrong("test_one", old=page(old, test(R1, "pass")))

    def test_an_order_withdrawn_lets_no_other_change_its_tests(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.spec(state="pending", callout=CHANGED)
        gone = self.begun(self.another(R1))
        path, = [p for p in __import__("glob").glob(os.path.join(self.vault, "Board/record/**/*.json"), recursive=True) if gone in p]
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace('"status": "picked"', '"status": "withdrawn"'))
        self.assertEqual(self.o(gone)["status"], "withdrawn")
        self.wrong("test_one", one=page(test(R1, "pass"), self.two))

    def test_one_the_owner_renamed_is_frozen_once_he_confirmed_an_order_with_it(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), self.two))
        self.commit({"tests/test_one.py": page(test(R1, name="renamed"), self.two)})
        first = self.order(covers=(R2,), more=page(test(R2, name="more")))
        self.not_ruled(first, self.answer(first), "test_one (%s) is deleted" % R1)
        self.board.rule(self.vault, first, "confirm", None, "owner", NOW)
        self.wrong("test_renamed", one=page(test(R1, "pass", "renamed"), self.two))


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
                    TheTwelfthReview.no(self, oid, R2)
                self.checked(oid)
                if denied:
                    self.again(oid, R2, more=page(test(R2, name="more")))
                self.not_ruled(oid, self.answer(oid), "test_one (%s) is changed" % R1)

    def test_nor_does_it_freeze_a_denied_one(self):
        oid = self.order(self.another(R1), new=page(test(R1, name="new")))
        TheTwelfthReview.no(self, oid)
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


if __name__ == "__main__":
    unittest.main()
