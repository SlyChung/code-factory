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

    def test_a_class_has_the_tests_it_runs_and_no_other(self):
        """The thirty-sixth review: a class inside a base, and one test given in both branches."""
        import testtags

        def got(text):
            return {w[6:]: (sorted(x[0] for x in t.tags), sorted(x[0] for x in t.written)) for w, t in testtags.tests(text, "t.py").items()}
        inner = "class TestBase:\n    class TestPut:\n        @pytest.mark.req('a-r1')\n        def test_x(self):\n            assert x()\n"
        a, b = (["a-r1"], []), (["b-r1"], [])
        self.assertEqual(got(inner + "class TestSub(TestBase):\n    class TestPut:\n        @pytest.mark.req('b-r1')\n        def test_x(self):\n            pass\n"),
                         {"TestBase::TestPut::test_x": a, "TestSub::TestPut::test_x": b})
        self.assertEqual(got(inner + "@pytest.mark.req('b-r1')\nclass TestSub(TestBase):\n    pass\n"),
                         {"TestBase::TestPut::test_x": a, "TestSub::TestPut::test_x": (["a-r1", "b-r1"], ["a-r1"])})
        own = "        @pytest.mark.req('b-r1')\n        def test_put(self):\n            pass\n"
        self.assertEqual(got(self.TEST % ("TestStore", 1, "put", "put") + "class TestSub(TestStore):\n    if A:\n" + own + "    else:\n" + own),
                         {"TestStore::test_put": a, "TestSub::test_put": b})


class OneRunByTwoClasses(S.Spec):
    """The reviews from the thirty-fourth to the thirty-seventh."""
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
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put (")

    def test_nor_by_an_order_for_another_requirement(self):
        self.taken()
        oid = self.judged({"tests/test_store.py": self.two("pass")})
        self.not_ruled(oid, self.answer(oid), "TestStore::test_put")

    def changed(self):
        self.spec(state="pending", callout=CHANGED, words={R1: "The clock shall commit twice."})

    def after(self, text, covers=(R1,)):
        """An order that leaves the store's tests as this."""
        return self.judged({"tests/test_store.py": text}, covers)

    def test_one_renamed_or_taken_away_as_its_own_requirement_allows(self):
        self.taken()
        self.changed()
        oid = self.after(self.two("assert put() == 2").replace("test_put", "test_put_twice"))
        self.filed(oid, self.answer(oid))

    def test_a_tag_given_to_it_changes_nothing_for_the_other_class(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        tag = "    @pytest.mark.req(\"%s\"" % R1
        two = self.two().replace("TestStore", "StoreContract")
        for text in (two.replace(tag + ")\n", ""), two.replace(tag, tag + ", existing=True")):
            oid = self.after(text, (R1, R2))
            self.filed(oid, self.answer(oid))

    def test_one_no_longer_met_by_the_code_and_given_in_both_branches(self):
        """The tag loses its `existing=True` with the change, and one test becomes two."""
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        two, tag = self.two(), "    @pytest.mark.req(\"%s\"" % R1
        oid = self.after(two.replace(tag, tag + ", existing=True"), (R1, R2))
        self.filed(oid, self.answer(oid))
        self.changed()
        own = two[two.index(tag):two.index("\n\n\n@pytest")].replace("== 1", "== 2")
        under = "\n".join("    " + l for l in own.splitlines())
        oid = self.after(two.replace(own.replace("== 2", "== 1"), "    if FAST:\n%s\n    else:\n%s" % (under, under)))
        self.filed(oid, self.answer(oid))

    def test_a_test_moved_to_a_base_its_class_takes_is_the_same_test(self):
        one = page("class TestStore:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        assert put()\n" % R1, test(R2, "assert clock()", "two"))
        self.confirmed(covers=(R1, R2), store=one)
        based = one.replace("class TestStore:", "class StoreContract:") + "\n\n%sclass TestStore(StoreContract):\n    pass\n"
        oid = self.after(based % "", (R2,))
        self.filed(oid, self.answer(oid))
        self.confirmed(covers=(R1, R2), other=page("class TestStore:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        assert put()\n" % R1))
        oid = self.judged({"tests/test_other.py": page("class StoreContract:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        assert put()\n"
                                                      "\n\n@pytest.mark.skip\nclass TestStore(StoreContract):\n    pass\n" % R1)})
        self.not_ruled(oid, self.answer(oid), "tests/test_other.py::TestStore::test_put")

    def test_one_no_class_tags_is_named(self):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        text = "class StoreContract:\n    def test_put(self):\n        assert put()\n\n\nclass TestPg(StoreContract):\n    pass\n"
        oid = self.after(text)
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put is tagged with no requirement")

    STORE = page("class StoreContract:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        assert put()\n\n"
                 "    @pytest.mark.req(\"%s\")\n    def test_get(self):\n        assert get()\n" % (R1, R2))

    def stored(self, more):
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        oid = self.after(self.STORE + more, (R1, R2))
        self.filed(oid, self.answer(oid))

    def test_one_given_again_is_judged_by_its_own_requirement(self):
        pg = "\n\nclass TestPg(StoreContract):\n    url = 'x'\n"
        own = "\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        assert pg()\n" % R1
        self.stored(pg)
        oid = self.after(self.STORE + pg + own, (R2,))
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put (%s) is changed" % R1)
        self.git("revert", "--no-edit", "-n", "HEAD")
        self.git("commit", "-qm", "back")
        self.changed()
        oid = self.after(self.STORE + pg + own)
        self.filed(oid, self.answer(oid))

    def test_a_class_given_another_base_runs_other_tests(self):
        quick = "\n\nclass Quick:\n    @pytest.mark.req(\"%s\")\n    def test_put(self):\n        pass\n" % R1
        self.stored("\n\nclass TestPg(StoreContract):\n    url = 'x'\n")
        oid = self.after(self.STORE + quick + "\n\nclass TestPg(Quick, StoreContract):\n    url = 'x'\n", (R2,))
        self.not_ruled(oid, self.answer(oid), "TestPg::test_put (%s) is changed" % R1)

    def test_one_moved_to_a_base_with_its_tag_on_the_class(self):
        tests, tag = "    def test_put(self):\n        assert put()\n", "@pytest.mark.usefixtures('db')\n@pytest.mark.req(\"%s\")\n" % R1
        self.confirmed(covers=(R1, R2), store=page(tag + "class TestStore:\n" + tests, test(R2)))
        oid = self.after(page("class StoreContract:\n" + tests, tag + "class TestStore(StoreContract):\n    pass\n", test(R2)), (R2,))
        self.filed(oid, self.answer(oid))


class TheThirtyEighthReview(S.Spec):
    judged = TheTwentySixthReview.judged

    def accepted_then_changed(self):
        first = self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", covers=[R1, R2], after=[first], extra={"kind": "code"})
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)

    def test_the_planner_is_told_which_requirement_needs_an_order_and_why(self):
        import floor
        import unplanned
        self.accepted_then_changed()
        why = "it changed since its last order was written: it needs one written now"
        rec = self.rec()
        self.assertIn("owes ^%s: %s" % (R1, why), self.show(S.TASK))
        self.assertIn("%s: %s" % (R1, why), [r["missing"] for r in unplanned.coverage_rows(rec)])
        self.assertEqual(floor.asks_words({"owes": self.board.owed_why(rec, S.TASK)}), "owes ^%s: %s" % (R1, why))
        self.assertEqual([j.get("owes") for j in floor.order_jobs(rec) if j["task"] == S.TASK], [{R1: why}])
        self.assertIn("%(asks)s", floor.PLANNER_PROMPTS["orders"])
        self.assertIn("nears opening with no work orders", floor.asks_words({}))
        self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        self.assertEqual(self.board.owed_why(self.rec(), S.TASK), {})

    def test_a_task_is_not_done_with_one_met_on_the_old_words(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        oid = self.order(covers=(R1,), kind="code", one=page(test(R1)))
        self.spec(words={R2: "The clock shall stop."})
        self.filed(oid, self.answer(oid))
        self.assertEqual(self.board.owed(self.rec(), S.TASK), [R2])
        self.assertNotEqual(self.board.task_state(self.rec(), S.TASK), "done")

    def test_the_owner_s_run_is_marked_under_one_of_the_spec_s(self):
        self.order(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        r = self.run_board("edit", S.TASK, "- " + R1, "- %s\n  run:: owner · it needs root" % R1, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([x["lines"] for x in self.board.requirements(self.rec().tasks[S.TASK]) if x["id"] == R1], [["  run:: owner · it needs root"]])
        for more in ("- %s\n  met:: x:1" % R1, "- %s\n  removed:: x" % R1, "- " + R2):
            self.assertIn("is the spec's", self.run_board("edit", S.TASK, "- " + R1, more, where="planner").stderr)

    def test_a_mark_given_again_under_a_condition_changes_the_tests_that_bear_it(self):
        import testtags
        mark = "needs_db = pytest.mark.db\n%s\n@needs_db\n@pytest.mark.req('a-r1')\ndef test_a():\n    assert 1\n\n%s\n@pytest.mark.req('a-r1')\nclass TestB:\n    def test_b(self):\n        pass\n"
        for on, where in (("", "t.py::test_a"), ("@needs_db", "t.py::TestB::test_b")):
            was = testtags.tests(mark % ("", on), "t.py")[where]
            for more, stands in (("if not DB:\n    needs_db = pytest.mark.skip\n", False), ("try:\n    import pg\nexcept ImportError:\n    needs_db = pytest.mark.skip\n", False),
                                 ("if not DB:\n    needs_net = pytest.mark.skip\n", True)):
                self.assertEqual(testtags.stands(was, testtags.tests(mark % (more, on), "t.py")[where]), stands, more)

    # the thirty-ninth review
    GONE = "\n> [!pending] change order 2026-12-29-design-once\n> Removed: %s\n"

    def owes(self):
        self.board.unmeet(self.vault, NOW)
        return self.board.owed_why(self.rec(), S.TASK)

    def test_one_met_that_the_spec_drops_asks_for_no_order_of_its_words(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.order(kind="code", one=page(test(R1)))
        self.spec(state="pending", callout=self.GONE % R2)
        self.assertEqual((self.owes(), self.board.owed(self.rec(), S.TASK)), ({}, []))

    def test_one_no_order_covers_is_named_too(self):
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        self.order(kind="code", one=page(test(R1)))
        self.spec(words={R2: "The clock shall stop."})
        self.assertEqual(self.owes(), {R2: "no order covers it"})

    def test_one_whose_check_was_denied_reads_its_new_words_by_itself(self):
        import closing
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        rec = self.rec()
        (_, item), = closing.not_met(rec, {"kind": "met", "task": S.TASK, "covers": [R2]}, [R2], [])
        r, = [x for x in self.board.requirements(item) if x["id"] == R2]
        self.assertFalse({"says", "said_at"} & set(r))
        self.assertFalse(any("met::" in l for l in r["lines"]))

    def test_a_built_section_may_name_a_task_that_retires_tests(self):
        import fleetcheck
        from specpages import put
        oid = self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        put(self.vault, R1, R2, title="The Clock", state="pending", callout=self.GONE % R1)
        self.lists(S.TASK, R1)
        self.assertNotEqual(self.board.task_state(self.rec(), S.TASK), "done", oid)
        path = os.path.join(self.vault, "Specs", "The Clock.md")
        with open(path) as h:
            text = h.read()
        self.assertIn("state:: pending", text)
        with open(path, "w") as h:
            h.write(text.replace("state:: pending", "state:: pending · tasks:: [[%s]]" % S.TASK))
        found = [f["found"] for f in fleetcheck.check_vault(self.config()) if f["rule"] == "spec.built"]
        self.assertEqual([f for f in found if S.TASK in f], [])

    def test_a_confirmed_order_stays_where_it_was_read(self):
        """The fortieth review: the task is given another component after."""
        oid = self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.assertEqual(self.o(oid)["repo"], "alpha")

    # the forty-first review
    def test_one_only_said_met_is_not_proven(self):
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.assertIn("%s · not proven: open on %s" % (R1, S.TASK), self.show(R1))

    def test_one_built_in_two_repositories_is_proven_on_the_new_words_in_both(self):
        import places
        import specreqs
        other, new = self.another(R1), {R1: "The clock shall commit twice."}
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.confirmed(other, kind="code", two=page(test(R1, name="two")))
        self.spec(words=new)
        rec, spec = self.rec(), specreqs.read(self.vault)
        for o in board_orders(rec, other):
            o.update(repo="beta", says={R1: specreqs.digest(spec[R1])})
        self.assertEqual({places.repo_of(rec, o) for t in (S.TASK, other) for o in board_orders(rec, t) if o.get("says")}, {"alpha", "beta"})
        self.assertEqual(specreqs.record(rec, R1, spec)["state"], "not proven since the spec changed it in alpha")

    # the forty-second review
    def test_an_acceptance_in_no_known_repository_gives_way_to_a_newer_one(self):
        import specreqs
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        other = self.another(R1)
        self.spec(words={R1: "The clock shall commit twice."})
        rec, spec = self.rec(), specreqs.read(self.vault)
        old, = [o for o in board_orders(rec, S.TASK) if o.get("says")]
        for repo, new, state in ((None, "alpha", "proven"), ("alpha", None, "proven"), (None, None, "proven"),
                                 ("alpha", "beta", "not proven since the spec changed it in alpha")):
            rec.tasks[S.TASK]["front"]["component"] = rec.tasks[other]["front"]["component"] = None
            old["repo"] = repo
            rec.orders["wo%d" % 900] = dict(old, id="wo%d" % 900, task=other, repo=new, said_at=(old.get("said_at") or 0) + 60,
                                            covers=[R1], says={R1: specreqs.digest(spec[R1])})
            self.assertEqual(specreqs.record(rec, R1, spec)["state"], state, (repo, new))

    def test_the_spec_job_says_what_a_dropped_one_asks(self):
        import floor
        self.spec(state="pending", callout=self.GONE % R1)
        rec, ids = self.rec(), [R1, R2, "clock-gone-r9"]
        gone = floor.dropped(self.config(), rec, ids, floor.carriers(rec, ids))
        self.assertEqual(gone, {R1: True, "clock-gone-r9": False})     # the forty-third: no task lists it, no test ever proved it
        self.assertIn("is on no spec page", self.lists(S.TASK, "clock-gone-r9", ok=False).stderr)
        job = {"moved": ids, "commits": ["a"], "dropped": gone}
        words = "listed again on its open task, or on a new one where that is done (`add requirement <task> --spec <it>`), so that its tests are retired: " + R1
        for hand in (0, 1):
            said = floor.moved_words(dict(job, hand=hand), {})
            self.assertIn(words + (";" if hand else ""), said + ("" if hand else ";"))
            self.assertIn("clock-gone-r9 (on no task): dropped, nothing to do", said)
        self.assertNotIn("dropped", floor.moved_words(dict(job, dropped={}), {}))

    def test_one_replaced_says_by_what(self):
        import specreqs
        own = "t%d-r1" % 212
        rec = self.rec()
        task, rid = next((t, r["id"]) for t in rec.tasks for r in self.board.requirements(rec.tasks[t]) if not specreqs.is_spec(r))
        row = {"result": "replaced", "by": [own], "test": None, "commit": None}
        got = specreqs.record(rec, rid, specreqs.read(self.vault), {task: {rid: row}})
        self.assertEqual((got["state"], got["tests"]), ("replaced by " + own, []))

    def test_a_done_task_is_named_as_done_in_the_spec_job(self):
        import floor
        self.assertEqual(floor.carriers(self.rec(), [R1]), {R1: [S.TASK]})
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.assertEqual(floor.carriers(self.rec(), [R1]), {R1: [S.TASK + ", done"]})


def board_orders(rec, task):
    return [o for o in rec.orders.values() if o.get("task") == task]


if __name__ == "__main__":
    unittest.main()
