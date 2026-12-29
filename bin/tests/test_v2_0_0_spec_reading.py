#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the reviews from the twenty-sixth found, most of it in how a repository's tests are read. Each
failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_reading.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_reviews_end as E  # noqa: E402
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, R1, R2, page, test = S.CHANGED, S.NOW, S.R1, S.R2, S.page, S.test


class TheTwentySixthReview(S.Spec):
    def judged(self, files, covers=(R2,)):
        oid = self.order(covers=covers, **{"at%d" % len(self.rec().orders): page(test(R2, name="again"))})
        E.TheTwelfthReview.no(self, oid, covers[-1])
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

    def test_what_a_class_takes_is_the_same_wherever_it_is_written(self):
        """The thirty-fifth review: the text of a test one class takes from another does not turn on its tags, nor on which class has it."""
        base, where = self.TEST % ("TestStore", 1, "put", "put"), "t.py::TestPg::test_put"
        tag = "    @pytest.mark.req('a-r1')\n"
        import testtags
        sub = "@pytest.mark.req('b-r1')\nclass TestPg(TestStore):\n    url = 'x'\n"

        def stands(was, now, where=where):
            was, now = testtags.tests(was, "t.py")[where], testtags.tests(now, "t.py")[where]
            return testtags.stands(was, now)
        self.assertTrue(stands(base.replace(tag, "") + sub, base.replace(tag, tag.replace("')", "', existing=True)")) + sub))
        self.assertTrue(stands(base, base.replace("TestStore", "StoreContract") + "class TestStore(StoreContract):\n    pass\n", "t.py::TestStore::test_put"))
        fast = sub + "    if FAST:\n        def test_put(self):\n            assert fast()\n"
        for text in (base, base.replace(tag, "")):
            self.assertFalse(stands(text + fast, text.replace("put()", "put() == 2") + fast))
            self.assertFalse(stands(text + sub, text + fast))
            self.assertFalse(stands(text + sub, text + sub + "\n    def test_put(self):\n        pass\n"))

    def test_a_class_given_in_both_branches_is_read_in_both(self):
        import testtags
        text = self.TEST % ("TestStore", 1, "put", "put") + "if PG:\n    class TestPg(TestStore):\n        u = 1\nelse:\n%s    class TestPg(TestStore):\n        u = 2\n"
        was, now = testtags.tests(text % "", "t.py"), testtags.tests(text % "    @pytest.mark.skip\n", "t.py")
        self.assertFalse(testtags.stands(was["t.py::TestPg::test_put"], now["t.py::TestPg::test_put"]))


class TheThirtyFifthReview(S.Spec):
    judged = TheTwentySixthReview.judged

    def two(self, r1="assert put() == 1", sub="    url = 'x'\n"):
        """A base with a test of R1's, and a class that runs it again for R2."""
        return (page("") + "@pytest.mark.req(\"%s\")\nclass TestPg(TestStore):\n%s" % (R2, sub)).replace(
            "@pytest", "class TestStore:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        %s\n\n\n@pytest" % (R1, r1), 1)

    def taken(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        oid = self.judged({"tests/test_store.py": self.two()}, (R1, R2))
        self.filed(oid, self.answer(oid))

    def test_a_test_the_spec_changed_changes_wherever_it_is_run_again(self):
        self.taken()
        self.spec(state="pending", callout=CHANGED, words={R1: "The clock shall commit twice."})
        oid = self.judged({"tests/test_store.py": self.two("assert put() == 2"), "tests/test_one.py": page(test(R1, "assert twice()"), test(
            R2, "assert clock() == 2", "two"))}, (R1,))
        self.filed(oid, self.answer(oid))

    def test_but_not_what_the_class_that_runs_it_adds(self):
        self.taken()
        self.spec(state="pending", callout=CHANGED, words={R1: "The clock shall commit twice."})
        oid = self.judged({"tests/test_store.py": self.two("assert put() == 2", "    __test__ = False\n")}, (R1,))
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put")

    def test_nor_by_an_order_for_another_requirement(self):
        self.taken()
        oid = self.judged({"tests/test_store.py": self.two("pass")})
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put")


if __name__ == "__main__":
    unittest.main()
