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

    def test_a_code_order_stands_on_its_accepted_tests(self):
        self.confirmed(covers=(R2,), two=page(test(R2, "assert clock() == 2", "two")))
        start = self.git("rev-parse", "HEAD")
        oid = self.order(self.another(R1), kind="one", one=page(test(R1)))
        self.filed(oid, self.answer(oid))
        accepted = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-B", "again", start)
        self.board.report_done(self.vault, oid, self.commit({"tests/test_one.py": page(test(R1, "pass"))}), {R1: "test_one"}, "smiths", NOW)
        self.not_ruled(oid, self.answer(oid), "does not stand on the one its tests were accepted at, " + accepted[:12])
        self.board.rule(self.vault, oid, "deny", "put it back", "owner", NOW, failed=[R1])
        self.git("checkout", "-q", accepted)
        self.board.report_done(self.vault, oid, self.commit({"x.py": "x = 1\n"}), {R1: "test_one"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))


class TheTwentySecondReview(S.Spec):
    def squashed(self, body, then="x = 2\n"):
        """A one order whose tests were accepted, denied on its code, then reported again off that commit. -> its name"""
        self.confirmed(covers=(R2,), two=page(test(R2, "assert clock() == 2", "two")))
        start = self.git("rev-parse", "HEAD")
        oid = self.order(self.another(R1), kind="one", one=page(test(R1)))
        self.filed(oid, self.answer(oid))
        self.board.report_done(self.vault, oid, self.commit({"x.py": "x = 1\n"}), {R1: "test_one"}, "smiths", NOW)
        self.deny(oid, {"requirement": R1, "question": "matches", "where": "x.py:1", "what": "it is wrong"})
        self.git("checkout", "-q", "-B", "again", start)
        self.board.report_done(self.vault, oid, self.commit({"tests/test_one.py": page(test(R1, *body)), "x.py": then}), {R1: "test_one"}, "smiths", NOW)
        return oid

    def test_accepted_tests_the_repository_lost_refuse_the_code(self):
        oid = self.squashed(("pass",))
        for branch in self.git("branch", "--format=%(refname:short)").split():
            if branch != "again":
                self.git("branch", "-D", branch)
        self.git("reflog", "expire", "--expire=now", "--all")
        self.git("gc", "-q", "--prune=now")
        self.not_ruled(oid, self.answer(oid), "does not stand on the one its tests were accepted at")

    def test_a_second_look_can_deny_what_the_kit_refuses(self):
        oid = self.squashed(())
        self.assertIn("says `on`: changed", "\n".join(self.ins.brief(self.config(), oid)))
        self.deny(oid, {"requirement": R1, "question": "frozen", "where": "tests/test_one.py:1", "what": "it is off its tests", "on": "changed"})

    def test_the_row_of_a_task_given_away_is_the_one_under_its_name_now(self):
        import specreqs
        row = "---\ntype: conformance\ntask: \"[[%s]]\"\naccepted: abc1234\n---\n\n| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n| %s | a::b | %s | abc1234 |\n"
        old = TASK.rsplit("-", 1)[0] + "-zeds"
        folder = os.path.join(self.vault, "Conformance")
        os.makedirs(folder, exist_ok=True)
        for name, result in ((TASK, "passing"), (old, "failing")):
            with open(os.path.join(folder, name + ".md"), "w") as h:
                h.write(row % (name, R1, result))
        rows = specreqs.conformance(self.vault, self.rec())
        self.assertEqual(rows[TASK][R1]["result"], "passing")


class TheTwentyThirdReview(S.Spec):
    def test_a_repository_that_colours_what_git_says_is_read_all_the_same(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R2)
        for name in ("color.ui", "color.grep"):
            self.git("config", name, "always")
        oid = self.order(self.another(R1), **{"%s" % "more": page(test(R2, name="more"))})
        self.not_ruled(oid, self.answer(oid), "still names %s, which the spec drops" % R1)

    def test_an_owner_s_chore_that_owes_a_retiring_is_the_planner_s_job(self):
        import floor
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        r = self.run_board("add", "task", "p1-clock1", "He looks at it", "--component", "owner", "--chore", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        tid = r.stdout.split()[0]
        r = self.run_board("add", "requirement", tid, "--spec", R1, "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.confirmed(tid, run=page(test(R1, name="run")))
        self.spec(R2)
        self.lists(tid, R1)
        rec = self.rec()
        self.assertEqual(self.board.owed(rec, tid), [R1])
        self.assertIn(tid, [j["task"] for j in floor.order_jobs(rec)])


class TheTwentyFourthReview(S.Spec):
    def chore(self, *rids):
        r = self.run_board("add", "task", "p1-clock1", "He looks at it", "--component", "owner", "--chore", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        for rid in rids:
            self.lists(r.stdout.split()[0], rid)
        return r.stdout.split()[0]

    def test_an_owner_s_chore_with_a_step_of_his_own_first_waits_for_him(self):
        import floor
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        tid = self.chore()
        own = self.board.add_requirement(self.vault, tid, "He looks at the clock.", "planner", NOW)
        self.lists(tid, R1)
        self.spec(R2)
        self.lists(tid, R1)
        self.assertEqual(self.board.owed(self.rec(), tid), [R1])
        self.assertNotIn(tid, [j["task"] for j in floor.order_jobs(self.rec())])
        self.board.met(self.vault, own, "the clock", "planner", NOW)
        self.assertIn(tid, [j["task"] for j in floor.order_jobs(self.rec())])

    def test_an_order_retires_tests_in_the_repository_it_was_read_in_only(self):
        import shutil
        import specreqs
        alpha, beta = self.repo, os.path.join(os.path.dirname(self.repo), "beta")
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        shutil.copytree(alpha, beta)
        self.repo = beta
        tid = self.chore(R1)
        first = self.order(tid, more=page(test(R1, name="more")))
        self.filed(first, self.answer(first))
        self.assertEqual(self.o(first).get("repo"), "beta")
        self.spec(R2)
        self.lists(tid, R1)
        last = self.order(tid, more="x = 1\n", one=page(test(R2, "assert clock() == 2", "two")))
        self.filed(last, self.answer(last))
        self.assertEqual(specreqs.tests_left(self.rec(), R1, set()), {"alpha"})

    def test_a_merged_task_that_built_nothing_is_not_broken_by_the_other(self):
        sys.path.insert(0, os.path.join(S.I.HERE, "..", "..", "monitor", "collector"))
        import board_source
        gone, into = self.another(R1), self.another(R1)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[gone]["left"] = {"how": "merged", "to": into, "why": "x", "by": "planner", "at": NOW}
            self.board._save(self.vault, rec, "tasks", rec.tasks[gone], "test", NOW, "set", {})
        self.assertEqual(self.board.unbuilt_requirements(self.vault), {(gone, R1)})
        derive = board_source.Derive({"conformance": {}, "tasks": {}, "goals": {}, "unbuilt": {(gone, R1)}})
        self.assertEqual([derive.built({"id": t, "state": "done"}, {"id": R1}) for t in (gone, into)], [False, True])


class TheTwentyFifthReview(S.Spec):
    chore = TheTwentyFourthReview.chore

    def test_a_chore_s_code_order_says_nothing_of_another_repository(self):
        import shutil
        alpha, beta = self.repo, os.path.join(os.path.dirname(self.repo), "beta")
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        shutil.copytree(alpha, beta)
        self.spec(state="pending", callout=CHANGED, words={R1: "The clock shall commit twice."})
        tid = self.chore(R1)
        first = self.order(tid, kind="tests", more=page(test(R1, name="more")))
        code = self.board.add_order(self.vault, tid, "smiths", NOW, who="planner", covers=[R1], after=[first], extra={"kind": "code"})
        self.repo = beta
        sha = self.commit({"tests/test_more.py": page(test(R1, name="more"))})
        E.TheTwelfthReview.no(self, first)
        self.board.report_done(self.vault, first, sha, {R1: "test_more"}, "smiths", NOW)
        self.filed(first, self.answer(first))
        self.assertEqual((self.o(first)["repo"], self.o(code)["repo"]), ("beta", "beta"))

    def test_a_file_of_another_name_that_holds_a_tag_holds_tests(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        oid = self.order(covers=(R1,), more=page(test(R1, name="more")))
        E.TheTwelfthReview.no(self, oid)
        sha = self.commit({"shop/tests.py": page(test(R1, name="shop")), "shop/views.py": "def test_connection(req):\n    return req\n"})
        self.board.report_done(self.vault, oid, sha, {R1: "test_shop"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))
        for text in (page(test(R1, "pass", "shop")), "x = 1\n"):
            oid = self.order(covers=(R2,), again=page(test(R2, "assert %d" % len(text), "again")))
            E.TheTwelfthReview.no(self, oid, R2)
            self.board.report_done(self.vault, oid, self.commit({"shop/tests.py": text}), {R2: "test_again"}, "smiths", NOW)
            self.not_ruled(oid, self.answer(oid), "shop/tests.py::test_shop (%s) is" % R1)


class TheTwentySixthReview(S.Spec):
    def judged(self, files, covers=(R2,)):
        oid = self.order(covers=covers, **{"at%d" % len(self.rec().orders): page(test(R2, name="again"))})
        E.TheTwelfthReview.no(self, oid, R2)
        self.board.report_done(self.vault, oid, self.commit(files), {r: "test_again" for r in covers}, "smiths", NOW)
        return oid

    def test_a_frozen_test_moved_where_pytest_does_not_look_is_refused(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        with open(os.path.join(self.repo, "tests", "test_one.py")) as h:
            text = h.read()
        self.git("rm", "-q", "tests/test_one.py")
        oid = self.judged({"tests/clock_checks.py": text})
        self.not_ruled(oid, self.answer(oid), "tests/test_one.py::")

    def test_a_helper_called_req_makes_no_file_of_tests(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        oid = self.judged({"tests/conftest.py": "import pytest\n\n\ndef req(app, path):\n    return app(path)\n\n\n"
                                                "@pytest.fixture\ndef test_user():\n    return req(str, 'a')\n"})
        self.filed(oid, self.answer(oid))


class TheTwentySeventhReview(S.Spec):
    judged = TheTwentySixthReview.judged

    def moved(self, to):
        text = page(test(R1), test(R2, "assert clock() == 2", "two"))
        oid = self.order(covers=(R1, R2), again=page(test(R2, name="again")))
        E.TheTwelfthReview.no(self, oid, R2)
        self.board.report_done(self.vault, oid, self.commit({"shop/tests.py": text}), {R1: "test_a", R2: "test_two"}, "smiths", NOW)
        self.filed(oid, self.answer(oid))
        self.git("rm", "-q", "shop/tests.py")
        return self.judged({to: text})

    def test_one_moved_out_of_a_file_of_another_name_is_refused_too(self):
        oid = self.moved("shop/checks.py")
        self.not_ruled(oid, self.answer(oid), "shop/tests.py::")

    def test_one_moved_to_a_file_of_the_same_name_is_the_same_test(self):
        oid = self.moved("shop/clock/tests.py")
        self.filed(oid, self.answer(oid))

    def test_a_tagged_file_of_another_name_that_cannot_be_read_is_named(self):
        import testtags
        first = self.commit({"a.txt": "a"})
        sha = self.commit({"shop/tests.py": page(test(R1)) + "def broken(:\n"})
        self.assertEqual(testtags.changes(self.repo, sha, [first])["unread"], ["shop/tests.py"])
        self.assertEqual(testtags.tagged(self.repo, sha)[1], ["shop/tests.py"])


class TheTwentyEighthReview(S.Spec):
    judged = TheTwentySixthReview.judged
    CONTRACT = ("import pytest\n\n\nclass StoreContract:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        %s\n\n"
                "    def test_help(self):\n        return 1\n")

    def test_a_frozen_test_that_another_file_s_class_runs_is_read(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        runs = "from test_contract import StoreContract\n\n\nclass TestSqlite(StoreContract):\n    pass\n"
        oid = self.judged({"tests/test_contract.py": self.CONTRACT % (R1, "assert self.put() == 1"), "tests/test_sqlite.py": runs}, (R1, R2))
        self.filed(oid, self.answer(oid))
        oid = self.judged({"tests/test_contract.py": self.CONTRACT % (R1, "pass")})
        self.not_ruled(oid, self.answer(oid), "tests/test_contract.py::StoreContract::test_put")

    def test_a_requirement_replaced_is_kept_as_it_is_named(self):
        """`^` is how the kit prints one, so it is how one is copied."""
        tid = self.o(self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two"))))["task"]
        self.board.change(self.vault, tid, {"replaces": ["^t1306-r1"]}, "planner", NOW)
        self.assertEqual(self.rec().tasks[tid]["front"]["replaces"], ["t1306-r1"])


class TheTwentyNinthReview(unittest.TestCase):
    """A name given twice, the second time under a condition: the one that is read last takes the other's place."""
    WHEN = "if sys.platform != 'win32':\n"

    def stands(self, name, more):
        import testtags
        text = "class %s:\n    @pytest.mark.req('a-r1')\n    def test_put(self):\n        assert put() == 1\n\n" % name
        was, now = testtags.tests(text, "t.py"), testtags.tests(text + more, "t.py")
        where = "t.py::%s::test_put" % name
        return testtags.stands(was[where], now[where])

    def test_a_test_given_again_in_the_class_another_file_runs(self):
        for name in ("StoreContract", "TestStore"):
            self.assertFalse(self.stands(name, "    " + self.WHEN + "        def test_put(self):\n            pass\n"), name)
            self.assertTrue(self.stands(name, "    def test_help(self):\n        pass\n"), name)

    def test_a_class_given_again(self):
        again = "    class %s:\n        @pytest.mark.req('a-r2')\n        def test_lock(self):\n            assert lock()\n"
        for name in ("StoreContract", "TestStore"):
            self.assertFalse(self.stands(name, self.WHEN + again % name), name)
            self.assertTrue(self.stands(name, self.WHEN + again % "TestLock"), name)
            self.assertTrue(self.stands(name, self.WHEN + again % "TestLock" + "else:\n" + again % "TestLock"), name)


class TheThirtiethReview(unittest.TestCase):
    TEST = "class %s:\n    @pytest.mark.req('a-r%d')\n    def test_%s(self):\n        assert %s()\n\n"

    def stands(self, text, more, where):
        import testtags
        was, now = testtags.tests(text, "t.py"), testtags.tests(text + more, "t.py")
        return where in now and testtags.stands(was[where], now[where])

    def test_a_helper_class_given_twice_changes_no_test(self):
        for more in ("if W:\n    class Fake:\n        x = 1\nif not W:\n    class Fake:\n        x = 2\n", "class Fake:\n    x = 1\nif W:\n    class Fake:\n        x = 2\n"):
            self.assertTrue(self.stands(self.TEST % ("TestA", 1, "put", "put"), more, "t.py::TestA::test_put"))

    def test_a_class_given_again_inside_the_same_block(self):
        def under(text, by):
            return "".join(by + l if l.strip() else l for l in text.splitlines(True))
        text = "try:\n    import pg\nexcept ImportError:\n    pg = None\nelse:\n" + under(self.TEST % ("TestPg", 1, "put", "put"), "    ")
        for name, stands in (("TestPg", False), ("TestLock", True)):
            self.assertEqual(self.stands(text, "    if pg.V > 3:\n" + under(self.TEST % (name, 2, "lock", "lock"), "        "), "t.py::TestPg::test_put"), stands)

    def test_a_class_of_the_same_name_inside_a_test_is_another(self):
        text = self.TEST % ("Contract", 1, "put", "put") + "class TestA(Contract):\n    pass\n\n"
        more = "@pytest.mark.req('a-r2')\ndef test_new():\n    class Contract:\n        pass\n    assert Contract()\n"
        self.assertTrue(self.stands(text, more, "t.py::TestA::test_put"))

    # the thirty-first review
    def test_a_class_given_again_that_only_takes_its_tests(self):
        text = self.TEST % ("Contract", 1, "put", "put") + "class TestPg(Contract):\n    url = 'x'\n\n"
        for name, stands in (("TestPg", False), ("Contract", False), ("Fake", True)):
            self.assertEqual(self.stands(text, "if not PG:\n    class %s:\n        pass\n" % name, "t.py::TestPg::test_put"), stands, name)

    def test_another_class_given_twice_changes_this_one_s_tests_in_nothing(self):
        lock = self.TEST % ("TestLock", 2, "lock", "lock")
        more = lock + "if sys.platform == 'win32':\n" + "".join("    " + l if l.strip() else l for l in lock.splitlines(True))
        self.assertTrue(self.stands(self.TEST % ("TestA", 1, "put", "put"), more, "t.py::TestA::test_put"))

    def test_a_fixture_is_no_test_whatever_its_name(self):
        import testtags
        for by in ("pytest.fixture", "pytest.fixture(scope='module')", "fixture", "pytest_asyncio.fixture"):
            got = testtags.tests("@%s\ndef test_client():\n    return 1\n\n@pytest.mark.req('a-r1')\ndef test_put(test_client):\n    pass\n" % by, "t.py")
            self.assertEqual(list(got), ["t.py::test_put"], by)

    def test_a_fixture_that_takes_a_test_s_name_is_a_change_of_it(self):
        fixture = "%s@pytest.fixture\n%sdef test_put(%s):\n%s    return 1\n"
        text = self.TEST % ("Contract", 1, "put", "put") + "class TestPg(Contract):\n    url = 'x'\n\n"
        self.assertFalse(self.stands(text, fixture % ("    ", "    ", "self", "    "), "t.py::TestPg::test_put"))
        self.assertTrue(self.stands(text, (fixture % ("    ", "    ", "self", "    ")).replace("test_put", "test_client"), "t.py::TestPg::test_put"))
        alone = "@pytest.mark.req('a-r1')\ndef test_put():\n    assert put()\n\n"
        self.assertFalse(self.stands(alone, "if X:\n" + fixture % ("    ", "    ", "", "    "), "t.py::test_put"))

    def test_what_a_class_takes_from_one_that_may_run_by_itself_is_its_own_too(self):
        """The thirty-third review: an abstract base, and a case run again for another backend."""
        import testtags
        for name in ("StoreContract(ABC)", "TestStore(unittest.TestCase)", "TestStore"):
            text = self.TEST % (name, 1, "put", "put")
            sub = "class TestPg(%s):\n    url = 'x'\n" % name.split("(")[0]
            was, where = testtags.tests(text + sub, "t.py"), "t.py::TestPg::test_put"
            for more, stands in ((sub, True), ("", False), ("@pytest.mark.skip\n" + sub, False), (sub + "    __test__ = False\n", False)):
                now = testtags.tests(text + more, "t.py")
                self.assertEqual(where in now and testtags.stands(was[where], now[where]), stands, (name, more))

    def test_what_a_class_takes_is_read_where_it_is_written(self):
        """The thirty-fourth review: each class says what it adds, and its base what its tests do."""
        import testtags
        base, tag = self.TEST % ("TestStore", 1, "put", "put"), "@pytest.mark.req('b-r1')\n"
        sub = "class TestPg(TestStore):\n    url = 'x'\n"
        was = testtags.tests(base + tag + sub, "t.py")
        now = testtags.tests(base.replace("put()", "put() == 2") + tag + sub, "t.py")
        self.assertEqual([testtags.stands(was[w], now[w]) for w in ("t.py::TestStore::test_put", "t.py::TestPg::test_put")], [False, True])
        self.assertEqual({t[0] for t in was["t.py::TestPg::test_put"].tags}, {"a-r1", "b-r1"})
        for text in (base + sub + "\n    def test_put(self):\n        pass\n", base + sub + "\n    if X:\n        def test_put(self):\n            pass\n"):
            self.assertFalse(testtags.stands(was["t.py::TestPg::test_put"], testtags.tests(text, "t.py")["t.py::TestPg::test_put"]), text)
        # tagged only by the class that takes it: what it does is read there
        bare = base.replace("    @pytest.mark.req('a-r1')\n", "")
        was, now = testtags.tests(bare + tag + sub, "t.py"), testtags.tests(bare.replace("put()", "put() == 2") + tag + sub, "t.py")
        self.assertFalse(testtags.stands(was["t.py::TestPg::test_put"], now["t.py::TestPg::test_put"]))

    def test_a_class_given_in_both_branches_is_read_in_both(self):
        import testtags
        text = self.TEST % ("TestStore", 1, "put", "put") + "if PG:\n    class TestPg(TestStore):\n        u = 1\nelse:\n%s    class TestPg(TestStore):\n        u = 2\n"
        was, now = testtags.tests(text % "", "t.py"), testtags.tests(text % "    @pytest.mark.skip\n", "t.py")
        self.assertFalse(testtags.stands(was["t.py::TestPg::test_put"], now["t.py::TestPg::test_put"]))


if __name__ == "__main__":
    unittest.main()
