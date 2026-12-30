#!/usr/bin/env python3
"""v22.2: light or strict (K3), the second look (K4) and the record (K5), on test_v22_2_inspections.py's factory.

    python3 -m unittest discover -s bin/tests -p 'test_v22_2_looks.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v22_2_inspections as I  # noqa: E402
from test_v22_2_inspections import BOARD, CONFIG, EXCEPTIONS, MIN, NOW  # noqa: E402


class LightOrStrict(I.Inspected):
    """K3."""

    def strict_in(self, paths, name="alpha"):
        self.space(name, "smiths", strict=paths)

    def strict(self, oid):
        return [w for _, w in self.ins.strict_why(self.config(), self.rec(), self.o(oid))]

    def test_the_planner_marks_an_order(self):
        for words, want in ((["--risk", "access,data"], ["data", "access"]), (["--risk", "none"], []), ([], None)):
            r = self.add_order("--covers", "t1302-r1", *words, task="p1-t1302-smiths", stem="smiths")
            self.assertEqual(r.returncode, 0, r.stderr)
            for oid in r.stdout.split(" added")[0].split():
                self.assertEqual(self.o(oid).get("risk"), want)
        r = self.add_order("--risk", "money", task="p1-t1302-smiths", stem="smiths")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--risk is any of data (stored data)", r.stderr)

    def test_a_marked_order_is_strict_and_no_answer_lowers_it(self):
        oid = self.report(risk=["data"])
        self.not_ruled(oid, self.answer(oid, risk="light", touches=[]), "it says light, and the order is strict",
                       "the planner marked stored data", "never lowers it")
        self.not_ruled(oid, self.answer(oid, risk="strict", touches=["access"]), "`touches` leaves out data")
        self.filed(oid, self.answer(oid, risk="strict", touches=["data"]))

    def test_an_unmarked_order_that_touches_stored_data_is_strict(self):
        oid = self.report()
        self.not_ruled(oid, self.answer(oid, risk="light", touches=["data"]), "it says light and that the order touches data")
        self.filed(oid, self.answer(oid, risk="strict", touches=["data"], why="it writes the clock's store"))
        ruling = self.o(oid)["rulings"][-1]
        self.assertEqual((ruling["risk"], ruling["touches"], ruling["why"]),
                         ("strict", ["data"], "it writes the clock's store"))

    def test_a_light_mark_is_raised_and_stays_raised_onto_the_code_order(self):
        tests = self.report(risk=[])
        code = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", after=[tests],
                                    covers=self.reqs, extra={"kind": "code", "risk": []})
        self.deny(tests, self.fault(), risk="strict", touches=["contract"])
        self.assertEqual(self.o(tests)["raised"], ["contract"])
        self.report(oid=tests, at=NOW + MIN)
        self.not_ruled(tests, self.answer(tests, risk="light", touches=[]), "an earlier inspection found it touches")
        self.filed(tests, self.answer(tests, risk="strict", touches=["contract"]))
        self.assertEqual(self.o(code)["raised"], ["contract"])
        self.assertTrue(self.strict(code))

    def test_a_raise_reaches_the_code_order_past_a_replaced_tests_order(self):
        tests = self.report()
        code = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", after=[tests],
                                    covers=self.reqs, extra={"kind": "code"})
        for n in (1, 2):
            self.deny(tests, self.fault(**({"on": "named"} if n == 2 else {})), risk="strict", touches=["data"])
            if n == 1:
                self.report(oid=tests, at=NOW + MIN)
        new = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                   extra={"kind": "tests"})
        self.board.withdraw(self.vault, tests, new, "planner", NOW + 2 * MIN)
        self.board.settle(self.vault, NOW + 2 * MIN)
        self.board.pick(self.vault, new, "smiths", NOW + 2 * MIN)
        self.report(oid=new, at=NOW + 3 * MIN)
        self.filed(new, self.answer(new, risk="strict", touches=["data"]))
        o = self.o(code)
        self.assertEqual((o.get("raised"), (o.get("frozen") or {}).get("commit")),
                         (["data"], self.o(new)["report"]["commit"]))

    def test_the_planner_s_mark_reaches_what_goes_on_from_the_order(self):
        """Marked by the planner and judged strict: its replacement and its code order are strict, marked or not."""
        tests = self.report(risk=["data"])
        code = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", after=[tests],
                                    covers=self.reqs, extra={"kind": "code"})
        for n in (1, 2):
            self.deny(tests, self.fault(**({"on": "named"} if n == 2 else {})), risk="strict", touches=["data"])
            if n == 1:
                self.report(oid=tests, at=NOW + MIN)
        new = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                   extra={"kind": "tests", "risk": []})
        self.board.withdraw(self.vault, tests, new, "planner", NOW + 2 * MIN)
        self.assertEqual(self.o(new).get("raised"), ["data"])
        self.board.settle(self.vault, NOW + 2 * MIN)
        self.board.pick(self.vault, new, "smiths", NOW + 2 * MIN)
        self.report(oid=new, at=NOW + 3 * MIN)
        self.filed(new, self.answer(new, risk="strict", touches=["data"]))
        self.assertEqual(self.o(code).get("raised"), ["data"])

    def test_a_raise_reaches_the_replacement_of_a_code_order_nobody_picked(self):
        tests = self.report()
        code, new = [self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", after=[tests],
                                          covers=self.reqs, extra={"kind": "code", "risk": risk}) for risk in (["access"], [])]
        self.board.change(self.vault, new, {"after": []}, "kit", NOW)
        self.filed(tests, self.answer(tests, risk="strict", touches=["data"]))
        self.assertEqual(self.o(code)["raised"], ["data"])
        self.board.withdraw(self.vault, code, new, "planner", NOW + MIN)
        self.assertEqual(self.o(new).get("raised"), ["data"], "the raise; not a mark of the planner's nobody ruled by")

    def test_strict_with_none_of_the_three_is_refused(self):
        oid = self.report()
        self.not_ruled(oid, self.answer(oid, risk="strict"), "names none of the three")

    def test_a_path_the_setting_names_always_counts(self):
        self.strict_in(["store/", "*.sql"])
        light = self.report(files={"tests/test_clock.py": "x = 2\n", "storefront.py": "s = 1\n"})
        self.assertEqual(self.strict(light), [])
        self.filed(light, self.answer(light))
        strict = self.report(files={"store/clock.py": "a = 2\n"})
        self.assertIn("it changes store/clock.py, which spaces.alpha.strict always counts", self.strict(strict))
        self.not_ruled(strict, self.answer(strict), "never lowers it")
        self.filed(strict, self.answer(strict, risk="strict"))

    def test_a_space_that_is_gone_from_the_settings_counts(self):
        self.strict_in(["store/"])
        oid = self.report(files={"store/clock.py": "a = 2\n"})
        self.space("alpha-lib", "smiths", dir="smiths/alpha", strict=["store/"])
        del self.spaces["alpha"]
        self.write_config()
        self.assertIn("alpha is no space of this factory", self.strict(oid)[0])

    def test_a_path_of_the_vault_counts(self):
        import inspections
        config, rec, oid = self.config(), self.rec(), self.report()
        for name, value in (("repository", lambda *a: ("vault", config.vault_dir)), ("touched", lambda *a: ["Specs/Interfaces/Clock.md"])):
            self.addCleanup(setattr, inspections, name, getattr(inspections, name))
            setattr(inspections, name, value)
        self.assertEqual(inspections.strict_why(config, rec, self.o(oid)), [])
        config.board["vault_strict"] = ["Specs/Interfaces/"]
        self.assertIn("which board.vault_strict always counts", inspections.strict_why(config, rec, self.o(oid))[0][1])

    def test_a_path_that_cannot_be_told_counts(self):
        self.strict_in(["store/"], "beta")
        self.assertIn("cannot be told", self.strict(self.reported("beta"))[0])     # beta has no such commit

    def test_the_likely_failures_deny_a_strict_order_only(self):
        for question in ("failed write", "two at once", "wrong permission"):
            with self.subTest(question=question):
                oid = self.report()
                self.not_ruled(oid, self.answer(oid, "deny", faults=[self.fault(question=question)]),
                               "asked of a strict order only")
                self.deny(oid, self.fault(question=question), risk="strict", touches=["data"])


    def test_a_file_moved_out_of_a_strict_path_counts(self):
        self.strict_in(["store/"])
        os.makedirs(os.path.join(self.repo, "db"))
        self.git("mv", "store/clock.py", "db/clock.py")
        self.assertIn("it changes store/clock.py", self.strict(self.report(files={}))[0])

    def test_a_name_past_ascii_counts(self):
        self.strict_in(["store/", "*.sql"])
        self.assertIn("it changes store/caf\u00e9.sql", self.strict(self.report(files={"store/caf\u00e9.sql": "a\n"}))[0])

    def test_every_commit_since_the_pick_counts_and_what_a_merge_brought_in(self):
        self.strict_in(["store/"])
        oid = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                   extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        os.environ["GIT_COMMITTER_DATE"] = "@%d +0000" % (NOW + 5)
        self.addCleanup(os.environ.pop, "GIT_COMMITTER_DATE", None)
        self.commit({"store/clock.py": "a = 7\n"})
        self.report(oid=oid, files={"README": "x\n"}, at=NOW + 9)
        self.assertIn("it changes store/clock.py", self.strict(oid)[0])
        self.filed(oid, self.answer(oid, risk="strict"))
        os.environ.pop("GIT_COMMITTER_DATE")
        self.git("checkout", "-qb", "side")
        self.commit({"store/clock.py": "a = 8\n"})
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "side")
        sha = self.git("rev-parse", "HEAD")
        merge = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                     extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, merge, "smiths", NOW)
        self.board.report_done(self.vault, merge, sha, {r: "t" for r in self.reqs}, "smiths", NOW)
        self.assertIn("it changes store/clock.py", self.strict(merge)[0])

    def test_a_path_written_from_the_folder_it_is_in_counts(self):
        self.strict_in(["./store/"])
        self.assertIn("it changes store/clock.py", self.strict(self.report(files={"store/clock.py": "a = 3\n"}))[0])

    def test_a_folder_by_pattern_counts(self):
        for n, (pattern, path) in enumerate((("*/migrations/", "app/migrations/1.sql"), ("**/migrations/", "migrations/2.sql"),
                                             ("api/v*/", "api/v2/clock.py"), ("db/**/*.sql", "db/1.sql"),
                                             ("db/**/*.sql", "db/a/b/2.sql"), ("./", "ui/page.py"), (".", "ui/page2.py"))):
            with self.subTest(pattern=pattern):
                self.strict_in([pattern])
                self.assertIn("it changes " + path, self.strict(self.report(files={path: "a = 3\n"}, at=NOW + n * MIN))[0])

    def test_an_order_whose_space_is_not_known_counts_once_a_space_has_the_setting(self):
        import unittest.mock as mock
        import places
        oid = self.report(files={"README": "y\n"})
        with mock.patch.object(places, "repo_of", lambda rec, o: None), mock.patch.object(self.ins, "_holds", lambda *a: False):
            self.assertEqual(self.strict(oid), [])
            self.strict_in(["store/"])
            self.assertEqual(self.strict(oid), ["a `strict` or `board.vault_strict` is set, and the order's space is not known"])


class SecondLook(I.Inspected):
    """K4."""

    def test_a_named_fault_still_there_is_never_a_later_one(self):
        oid = self.looked(self.fault(where="tests/test_far.py:1"))
        self.not_ruled(oid, self.answer(oid, "confirm", later=[self.fault(where="tests/test_far.py:1")]),
                       "an earlier denial named it")

    def test_a_fault_of_the_same_question_in_another_file_was_not_named(self):
        oid = self.looked(self.fault(question="not built"))
        far = self.fault(question="not built", where="tests/test_far.py:1", what="another stub passes")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[dict(far, on="named")]),
                       "no earlier denial named t1302-r1 for 'not built' in tests/test_far.py")
        self.filed(oid, self.answer(oid, "confirm", later=[far]))

    def test_a_new_fault_further_down_the_same_file_may_be_a_later_one(self):
        two = {"tests/test_clock.py": "x = 1\ny = 2\nz = 3\n"}
        oid = self.report(files=two)
        self.deny(oid, self.fault())
        self.report(oid=oid, files={"tests/test_clock.py": "x = 9\ny = 2\nz = 3\n"}, at=NOW + MIN)
        self.filed(oid, self.answer(oid, "confirm", later=[self.fault(where="tests/test_clock.py:3")]))

    def test_a_place_of_several_lines_or_of_none_is_a_changed_one(self):
        oid = self.looked(files={"tests/test_clock.py": "x = 1\ny = 2\n"})
        for where in ("tests/test_clock.py:1-9", "tests/test_clock.py:1,2", "tests/test_clock.py", "`tests/test_clock.py`"):
            with self.subTest(where=where):
                self.not_ruled(oid, self.answer(oid, "confirm", later=[self.fault(2, "can pass", where=where)]),
                               "changed since the last look")

    def test_the_lines_beside_a_cut_changed(self):
        oid = self.report(files={"tests/test_clock.py": "a = 1\nb = 2\nassert b\nc = 3\nd = 4\n"})
        self.deny(oid, self.fault())
        self.report(oid=oid, files={"tests/test_clock.py": "a = 1\nb = 2\nc = 3\nd = 4\n"}, at=NOW + MIN)
        for n in (2, 3):
            self.not_ruled(oid, self.answer(oid, "confirm", later=[
                self.fault(2, "not built", where="tests/test_clock.py:%d" % n)]), "changed since the last look")
        self.filed(oid, self.answer(oid, "confirm", later=[self.fault(2, "not built", where="tests/test_clock.py:4")]))

    def test_a_fault_is_a_chore_and_the_vault_s_own_is_open(self):
        for front, want in (({"type": "chore", "component": "vault"}, "open"), ({"type": "chore", "component": "alpha"}, "planned"),
                            ({"type": "task", "component": "alpha"}, "planned")):
            rec = self.rec()
            rec.tasks["p1-t1302-smiths"]["front"].update(front)
            item = self.ins._task_for(rec, {"id": "x", "task": "p1-t1302-smiths"}, self.fault(), [])
            self.assertEqual((item["front"]["type"], item["front"]["tags"], item["front"]["state"]),
                             ("chore", ["chore"], want), "no section is behind it, and the loop orders an open one")

    def test_a_fault_in_a_file_taken_away_is_never_a_later_one(self):
        oid = self.report(files={"tests/test_clock.py": "x = 1\n", "tests/test_far.py": "far = 1\n"})
        self.deny(oid, self.fault())
        self.git("rm", "-q", "tests/test_far.py")
        self.report(oid=oid, files={"tests/test_clock.py": "x = 3\n"}, at=NOW + MIN)
        self.not_ruled(oid, self.answer(oid, "confirm", later=[self.fault(2, "not built", where="tests/test_far.py:12")]),
                       "changed since the last look")

    def test_a_whole_path_is_read_from_the_repository_s_top(self):
        oid = self.looked(files={"tests/test_clock.py": "x = 1\ny = 2\n"})
        new = self.fault(2, "can pass", where=self.repo + "/tests/test_clock.py:2")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[dict(new, where="/tmp/copy-1/tests/test_clock.py:2", on="changed")]),
                       "is no path in the repository: write it from the repository's top")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[new]), "changed since the last look")
        self.deny(oid, dict(new, on="changed"))
        self.assertEqual(self.o(oid)["rulings"][-1]["faults"][0]["where"], "tests/test_clock.py:2")

    def test_the_same_words_in_another_file_are_another_fault(self):
        oid = self.looked()
        two = [self.fault(2, "not built", where="%s:1" % f, what="a stub passes") for f in ("tests/test_far.py", "ui/page.py")]
        self.filed(oid, self.answer(oid, "confirm", later=two))
        self.assertEqual([f["where"] for f in self.o(oid)["rulings"][-1]["filed"]], ["tests/test_far.py:1", "ui/page.py:1"])

    def test_a_place_written_as_a_test_s_id_is_its_file_s(self):
        oid = self.looked(files={"tests/test_clock.py": "x = 1\ny = 2\n"})
        new = self.fault(2, "can pass", where="tests/test_clock.py::test_tick:2")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[new]), "changed since the last look")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[dict(new, where="tests/nowhere.py:2")]),
                       "the repository holds no tests/nowhere.py")
        self.deny(oid, dict(new, on="changed"))

    def test_one_found_beside_a_chore_of_the_owner_s_is_the_planner_s_to_give_out(self):
        import floor
        with self.board.locked(self.vault):
            item = json.loads(json.dumps(self.rec().tasks["p1-t1302-smiths"]))
            item["front"].update(component="owner", type="chore")
            self.board._save(self.vault, self.rec(), "tasks", item, "test", NOW, "set", {})
        oid = self.looked()
        self.filed(oid, self.answer(oid, "confirm", later=[
            self.fault(2, "not built", where="tests/test_far.py:1", what="a stub passes the far test")]))
        new = self.rec().tasks["p1-t1306-smiths"]
        self.assertEqual(new["front"]["component"], "alpha", "the repository its commit is in")
        self.assertFalse(floor.no_orders_for(new))

    def test_the_inspection_of_a_filed_fault_is_given_the_fault(self):
        """Its task has no requirement, and the loop's order for the vault's no text: the brief gives the note's."""
        oid = self.looked()
        self.filed(oid, self.answer(oid, "confirm", later=[
            self.fault(2, "not built", where="tests/test_far.py:1", what="a stub passes the far test")]))
        new = self.board.add_order(self.vault, "p1-t1306-smiths", "smiths", NOW, who="kit", covers=[], extra={"kind": "chore"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, new, "smiths", NOW)
        self.reqs = []
        self.report(oid=new, files={"tests/test_far.py": "far = 2\n"}, at=NOW + MIN)
        said = "\n".join(self.ins.brief(self.config(), new))
        self.assertIn("- none: a chore", said)
        self.assertIn("p1-t1306-smiths \u00b7 a stub passes the far test", said)
        self.assertIn("t1302-r2, not built, at tests/test_far.py:1: a stub passes the far test", said)

    def test_a_page_s_heading_and_a_line_s_anchor(self):
        for where, want in (("Specs/The Clock.md#Tick", ("Specs/The Clock.md", [])), ("a/b.py#L12", ("a/b.py", [(12, 12)])),
                            ("a/b.py#L3-L9 the write", ("a/b.py", [(3, 9)])), ("a/b.md#Tick:4", ("a/b.md", [(4, 4)]))):
            self.assertEqual(self.ins._place(where), want)

    def test_a_path_with_a_space_in_it(self):
        oid = self.looked(files={"tests/my clock.py": "x = 1\n"})
        new = self.fault(2, "can pass", where="tests/my clock.py:1")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[new]), "changed since the last look")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[dict(new, where="tests/my clock.py")]), "changed since")
        self.deny(oid, dict(new, on="changed"))

    def test_a_fault_on_a_line_that_changed_is_never_a_later_one(self):
        oid = self.looked(files={"tests/test_clock.py": "x = 1\ny = 2\n"})
        two = self.fault(2, "can pass", where="tests/test_clock.py:2")
        self.not_ruled(oid, self.answer(oid, "confirm", later=[two]), "tests/test_clock.py:2 changed since the last look")
        self.filed(oid, self.answer(oid, "confirm", later=[dict(two, where="tests/test_clock.py:1")]))

    def test_a_later_fault_that_is_none_is_closed_by_the_planner_with_its_reason(self):
        oid = self.looked()
        self.filed(oid, self.answer(oid, "confirm", later=[self.fault(2, "not built", where="tests/test_far.py:1")]))
        import floor
        floor.opens_pass(self.config(), NOW + 3 * MIN)
        self.assertEqual(self.rec().tasks["p1-t1306-smiths"]["front"]["state"], "open", "the floor opens it by itself")
        r = self.run_board("set", "p1-t1306-smiths", "state=done", where="planner")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("it says why it is no fault", r.stderr)
        r = self.run_board("set", "p1-t1306-smiths", "state=done", "why=the page names a stub", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        task = self.rec().tasks["p1-t1306-smiths"]
        self.assertEqual(task["front"]["state"], "done")
        self.assertIn("closed with no order: the page names a stub", task["log"][-1])
        r = self.run_board("set", "p1-t1302-smiths", "state=done", "why=x", where="planner")
        self.assertNotEqual(r.returncode, 0, "a task of the planner's own is ended by its orders")

    def looked(self, *faults, files=None):
        """An order denied once (r1, exercises), reported again with `files` changed since."""
        oid = self.report(files={"tests/test_clock.py": "x = 1\n", "tests/test_far.py": "far = 1\n"})
        self.deny(oid, *(faults or (self.fault(),)))
        self.report(oid=oid, files=files or {"tests/test_clock.py": "x = 3\n"}, at=NOW + MIN)
        return oid

    def test_a_denial_lists_every_fault(self):
        oid = self.report()
        self.deny(oid, self.fault(1, what="it pins the header"), self.fault(1, "not built", what="a stub passes"),
                  self.fault(2, "can pass", what="two fixtures disagree"))
        o = self.o(oid)
        self.assertEqual(o["rulings"][-1]["failed"], self.reqs)
        self.assertEqual([f["question"] for f in o["rulings"][-1]["faults"]], ["exercises", "not built", "can pass"])
        for words in ("1. t1302-r1, exercises, at tests/test_clock.py:1: it pins the header", "a stub passes",
                      "3. t1302-r2, can pass"):
            self.assertIn(words, o["notes"][-1])
        import theloop
        self.assertIn("two fixtures disagree", theloop.tell_line(self.rec(), o, "smiths"))

    def test_a_first_look_has_no_later_faults(self):
        oid = self.report()
        self.not_ruled(oid, self.answer(oid, later=[self.fault()]), "`later` is a second look's")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[self.fault(on="changed")]), "a second look's")

    def test_a_new_fault_in_unchanged_lines_does_not_deny_and_is_filed_once(self):
        oid = self.looked()
        far = self.fault(2, "not built", where="tests/test_far.py:1", what="a stub ^passes the far test")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[far]), "says what it stands on", "goes in `later`")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[dict(far, on="changed")]),
                       "tests/test_far.py did not change since the last look")
        self.not_ruled(oid, self.answer(oid, "deny", faults=[dict(far, on="named")]), "no earlier denial named")
        before = set(self.rec().tasks)
        r = self.filed(oid, self.answer(oid, "confirm", later=[far, far]))
        self.assertEqual(self.o(oid)["status"], "done")
        new = sorted(set(self.rec().tasks) - before)
        self.assertEqual(new, ["p1-t1306-smiths"])
        self.assertIn("filed for the planner: p1-t1306-smiths", r.stdout)
        task = self.rec().tasks["p1-t1306-smiths"]
        self.assertEqual((task["front"]["component"], task["front"]["goal"], task["from_order"]),
                         ("alpha", "[[p1-clock1]]", oid))
        with open(os.path.join(self.vault, task["note"])) as h:
            self.assertIn("a stub passes the far test", h.read())
        self.assertEqual([f["task"] for f in self.o(oid)["rulings"][-1]["filed"]], ["p1-t1306-smiths"])

    def test_the_task_is_filed_once_not_at_each_look(self):
        self.write_config(CONFIG + BOARD + "denials_before_stuck = 3\n")
        oid = self.looked()
        far = self.fault(2, "not built", where="tests/test_far.py:1", what="a stub passes the far test")
        self.deny(oid, self.fault(on="named"), later=[far])
        self.report(oid=oid, files={"tests/test_clock.py": "x = 4\n"}, at=NOW + 2 * MIN)
        self.assertIn("filed already as tasks, not to be named again: p1-t1306-smiths",
                      "\n".join(self.ins.brief(self.config(), oid)))
        self.filed(oid, self.answer(oid, "confirm", later=[dict(far, what="said in other words")]))
        self.assertEqual(sorted(t for t, x in self.rec().tasks.items() if x["front"].get("component") == "alpha"), ["p1-t1302-smiths", "p1-t1306-smiths"])

    def test_each_of_the_four_exceptions_still_denies_naming_the_look_it_overturns(self):
        self.write_config(CONFIG + BOARD + "denials_before_stuck = 9\n")
        for on in EXCEPTIONS:
            with self.subTest(on=on):
                oid = self.looked()
                far = self.fault(2, "not built", where="tests/test_far.py:1", on=on)
                self.not_ruled(oid, self.answer(oid, "deny", faults=[far]), "`overturns` names that look")
                self.not_ruled(oid, self.answer(oid, "deny", faults=[dict(far, overturns={"look": 2, "why": "x"})]),
                               "overturns look 2, and there was 1 before this one")
                self.deny(oid, dict(far, overturns={"look": 1, "why": "it read the wrong file"}))
                self.assertEqual(self.o(oid)["status"], "picked")
                self.assertIn("(overturns look 1: it read the wrong file)", self.o(oid)["notes"][-1])

    def test_an_exception_the_owner_took_away_is_a_later_fault(self):
        self.write_config(CONFIG + BOARD + 'second_look_denies = ["loses data"]\n')
        oid = self.looked()
        self.not_ruled(oid, self.answer(oid, "deny", faults=[self.fault(2, on="stops for good", overturns={
            "look": 1, "why": "x"})]), "not among board.second_look_denies")

    def test_what_was_named_and_what_changed_deny_again(self):
        oid = self.looked()
        self.deny(oid, self.fault(on="named"), self.fault(2, "can pass", on="changed"))
        self.assertEqual(self.o(oid)["status"], "stuck")

    def test_the_code_phase_begins_its_own_looks(self):
        oid = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                   extra={"kind": "one", "phase": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.report(oid=oid)
        self.deny(oid, self.fault())
        self.report(oid=oid, files={"tests/test_clock.py": "x = 9\n"})
        self.filed(oid, self.answer(oid))
        self.report(oid=oid, files={"store/clock.py": "a = 5\n"})
        self.assertEqual((self.ins.look(self.o(oid)), self.ins.kind_of(self.o(oid))), (1, "code"))
        self.deny(oid, self.fault(question="matches", where="store/clock.py:1"))


class Measured(I.Inspected):
    """K5."""

    def test_each_ruling_is_a_line(self):
        config, oid = self.config(), self.report(at=NOW, files={"tests/test_clock.py": "x = 1\n", "tests/test_far.py": "far = 1\n"})
        self.ins.brief(config, oid, now=NOW + 5 * MIN, start=True)
        self.ins.rule(config, oid, self.answer(oid, "deny", faults=[self.fault(), self.fault(2, "can pass")],
                                               risk="strict", touches=["data"]), "inspector", NOW + 12 * MIN)
        self.report(oid=oid, at=NOW + 20 * MIN)
        self.ins.brief(config, oid, now=NOW + 21 * MIN, start=True)
        self.ins.rule(config, oid, self.answer(oid, risk="strict", touches=["data"], later=[
            self.fault(2, "not built", where="tests/test_far.py:1")]), "inspector", NOW + 24 * MIN)
        first, second = self.record()
        self.assertEqual((first["order"], first["kind"], first["verdict"], first["risk"], first["look"], first["repo"]),
                         (oid, "tests", "deny", "strict", 1, "alpha"))
        self.assertEqual((first["waited"], first["took"]), (5 * MIN, 7 * MIN))
        self.assertEqual([(f["requirement"], f["question"]) for f in first["faults"]],
                         [("t1302-r1", "exercises"), ("t1302-r2", "can pass")])
        self.assertEqual((second["look"], second["waited"], second["took"], second["filed"]),
                         (2, MIN, 3 * MIN, ["p1-t1306-smiths"]))

    def test_the_time_it_was_the_owner_s_is_no_ruling_time(self):
        config, oid = self.config(), self.report(at=NOW)
        self.ins.brief(config, oid, now=NOW + MIN, start=True)
        self.board.stuck(self.vault, oid, "no answer, twice", "inspector", NOW + 9 * MIN, unruled=True)
        self.board.free(self.vault, oid, "owner", NOW + 600 * MIN)
        self.ins.brief(config, oid, now=NOW + 602 * MIN, start=True)
        self.ins.rule(config, oid, self.answer(oid), "inspector", NOW + 607 * MIN)
        self.assertEqual([(l["waited"], l["took"]) for l in self.record()], [(2 * MIN, 5 * MIN)])

    def test_a_ruling_with_no_brief_read_says_its_start_was_not_measured(self):
        oid = self.report()
        self.filed(oid, self.answer(oid))
        self.assertEqual((self.record()[0]["waited"], self.record()[0]["took"]), (None, None))

    def test_a_fault_found_later_in_confirmed_work_is_recorded_once(self):
        oid = self.report()
        form = ("fault", oid, "--requirement", "t1302-r1", "--where", "store/clock.py:1", "--what", "it drops a commit")
        r = self.run_board(*form, where="smiths")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("was never confirmed", r.stderr)
        self.filed(oid, self.answer(oid))
        r = self.run_board(*form, where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.o(oid)["status"], "done", "it moves nothing")
        self.assertEqual([(f["requirement"], f["by"]) for f in self.o(oid)["found_later"]], [("t1302-r1", "smiths")])
        self.assertEqual([(l["order"], l["risk"]) for l in self.record("found later")], [(oid, "light")])
        self.assertNotEqual(self.run_board(*form, where="inspector").returncode, 0, "recorded already")

    def test_a_record_that_cannot_be_written_stops_no_ruling(self):
        oid = self.report()
        os.makedirs(self.ins.record_path(self.config()))
        self.filed(oid, self.answer(oid))
        self.assertEqual(self.o(oid)["status"], "done")


if __name__ == "__main__":
    unittest.main()
