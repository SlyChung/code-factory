#!/usr/bin/env python3
"""v2.0.0 (part 1, K4 and K5): what the reviews from the thirty-eighth on found, in what the board, the planner and the owner are shown.
Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_shown.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_reading as R  # noqa: E402
import test_v2_0_0_spec_tests as S  # noqa: E402

NOW, R1, R2, page, test = S.NOW, S.R1, S.R2, S.page, S.test


class TheThirtyEighthReview(S.Spec):
    judged = R.TheTwentySixthReview.judged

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

    # the forty-fourth review
    def test_the_row_of_a_task_merged_before_it_built_counts_nowhere(self):
        import fleetcheck
        sys.path.insert(0, os.path.join(S.I.HERE, "..", "..", "monitor", "collector"))
        import board_source
        import efficiency_records
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        other = self.another(R1)
        row = "---\ntype: conformance\ntask: \"[[%s]]\"\naccepted: abc1234\n---\n\n| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n| %s | a::b | %s | abc1234 |\n"
        folder = os.path.join(self.vault, "Conformance")
        os.makedirs(folder, exist_ok=True)

        def rows(mine, its):
            for name, result in ((S.TASK, mine), (other, its)):
                with open(os.path.join(folder, name + ".md"), "w") as h:
                    h.write(row % (name, R1, result))
        rows("passing", "failing")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[other]["left"] = {"how": "merged", "to": S.TASK, "why": "x", "by": "planner", "at": NOW}
            self.board._save(self.vault, rec, "tasks", rec.tasks[other], "test", NOW, "set", {})
        self.assertIn("%s · proven" % R1, self.show(R1))
        self.assertEqual(efficiency_records.notes_history(self.vault)["requirements"][R1][-1][1], "passing")
        notes = {n: {"rows": {R1: {"result": r}}} for n, r in ((S.TASK, "passing"), (other, "failing"))}
        derive = board_source.Derive({"conformance": notes, "goals": {}, "unbuilt": self.board.unbuilt_requirements(self.vault),
                                      "tasks": {t: {"state": "done"} for t in notes}})
        self.assertEqual(derive.results[R1]["result"], "passing")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals["p1-clock1"]["front"]["state"] = "accomplished"
            self.board._save(self.vault, rec, "goals", rec.goals["p1-clock1"], "test", NOW, "set", {})
        for mine, its, waits in (("owner run", "passing", True), ("passing", "owner run", False)):
            rows(mine, its)
            found = [f["found"] for f in fleetcheck.check_vault(self.config()) if f["rule"] == "board.owner_run"]
            self.assertEqual(bool(found), waits, found)

    # the forty-fifth review
    def test_a_task_closed_with_no_order_leaves_it_proven(self):
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        other = self.another(R1)
        self.assertIn("%s · not proven: open on %s" % (R1, other), self.show(R1))
        with self.board.locked(self.vault):              # as `factory board set <task> state=done why=` closes one the inspector found
            rec = self.rec()
            rec.tasks[other]["front"]["state"] = "done"
            self.board._save(self.vault, rec, "tasks", rec.tasks[other], "test", NOW, "set", {})
        self.assertIn("%s · proven" % R1, self.show(R1))

    def test_one_the_spec_drops_is_no_changed_one_before_its_task_is_told(self):
        import specreqs
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        other = self.another(R1)
        self.spec(state="pending", callout=self.GONE % R1)
        oid = self.order(other, covers=(R1,), kind="tests", one=page(test(R2, "assert clock() == 2", "two")), more=page(test(R1, name="more")))
        self.assertEqual(specreqs.may_change(self.rec(), self.o(oid), specreqs.read(self.vault)), {})
        self.not_ruled(oid, self.answer(oid), "test_one.py::test_one (%s) is" % R1)

    # the forty-sixth review
    def test_an_order_that_retires_tests_is_asked_for_none(self):
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R2)
        self.lists(S.TASK, R1)
        oid = self.order(covers=(R1,), kind="tests", one=page(test(R2, "assert clock() == 2", "two")))
        self.assertIn("of one removed from the spec, a test that is still", "\n".join(self.ins.brief(self.config(), oid)))

    def test_one_only_done_tasks_had_and_no_test_proved_asks_for_nothing(self):
        import floor
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(R2)
        rec = self.rec()
        self.assertEqual(floor.dropped(self.config(), rec, [R1], {R1: [S.TASK]}), {R1: True})
        self.assertEqual(floor.dropped(self.config(), rec, [R1], {R1: [S.TASK + ", done"]}), {R1: False})

    def test_the_check_says_nothing_of_tests_being_retired(self):
        import fleetcheck
        self.confirmed(covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R2)
        self.lists(S.TASK, R1)
        self.assertEqual([f for f in fleetcheck.check_tags(self.config()) if f[0] == "tests.tag"], [])

    def test_a_repository_with_no_commit_is_no_fault(self):
        import shutil
        import subprocess
        import fleetcheck
        shutil.rmtree(self.repo)
        subprocess.run(["git", "init", "-q", "-b", "main", self.repo], check=True)
        self.assertEqual(fleetcheck.check_tags(self.config()), [])

    # the forty-seventh review
    def test_a_code_order_says_its_tests_stand_on_the_old_words(self):
        first = self.confirmed(covers=(R1, R2), kind="tests", one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        code = self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", covers=[R1, R2], after=[first], extra={"kind": "code"})
        said = "the spec changed it since its tests were accepted"
        self.assertNotIn(said, self.show(code))
        self.spec(words={R1: "The clock shall commit twice."})
        self.assertEqual(self.show(code).count(said + ": build to those tests"), 1)

    def test_a_new_order_with_tests_of_its_own_and_a_done_one_say_nothing_of_older_tests(self):
        done = self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(words={R1: "The clock shall commit twice."})
        other = self.another(R1)
        first = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], extra={"kind": "tests"})
        code = self.board.add_order(self.vault, other, "smiths", NOW, who="planner", covers=[R1], after=[first], extra={"kind": "code"})
        for oid in (done, code):
            self.assertNotIn("the spec changed it since its tests were accepted", self.show(oid))

    def test_an_order_at_work_goes_on_when_the_page_loses_its_requirement(self):
        oid = self.order(covers=(R1, R2), kind="tests", one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.spec(R2)
        self.filed(oid, self.answer(oid))

    # the forty-ninth review
    def test_an_order_that_names_no_requirement_covers_the_task_s(self):
        self.accepted_then_changed()
        self.assertEqual(self.board.owed(self.rec(), S.TASK), [R1])
        self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", extra={"kind": "tests"})
        self.assertEqual((self.board.owed(self.rec(), S.TASK), self.board.owed_why(self.rec(), S.TASK)), ([], {}))

    def test_nor_is_one_said_met_before_asked_for_again(self):
        """The fiftieth review: the planner's list and the board of gaps read it as `owed` does."""
        import floor
        import unplanned
        self.board.met(self.vault, R2, "x:1", "planner", NOW)
        rest = [r["id"] for r in self.board.requirements(self.rec().tasks[S.TASK]) if r["id"] != R2]
        self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", covers=rest, extra={"kind": "code"})
        self.spec(words={R2: "The clock shall stop."})
        self.board.unmeet(self.vault, NOW)
        asked = lambda rec: ([j["task"] for j in floor.order_jobs(rec) if j["task"] == S.TASK], [r["missing"] for r in unplanned.coverage_rows(rec) if R2 in r["missing"]])  # noqa: E731
        self.assertEqual(asked(self.rec()), ([S.TASK], ["%s: no order covers it" % R2]))
        self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="planner", extra={"kind": "tests"})
        self.assertEqual(asked(self.rec()), ([], []))

    # the fifty-fifth review
    def test_a_check_confirmed_late_keeps_the_words_its_claim_was_made_on(self):
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        rec = self.rec()
        claim = next(r["says"] for r in self.board.requirements(rec.tasks[S.TASK]) if r["id"] == R1)
        self.spec(words={R1: "The clock shall commit twice."})
        o = {"id": "wo%d" % 900, "kind": "met", "task": S.TASK, "covers": [R1]}
        self.board._says(self.vault, rec, o, NOW)
        self.assertEqual(o["checked_on"], {R1: claim})
        self.board.unmeet(self.vault, NOW)               # the claim is gone with the old words: the check says nothing of the new
        o = {"id": "wo%d" % 900, "kind": "met", "task": S.TASK, "covers": [R1]}
        self.board._says(self.vault, self.rec(), o, NOW)
        self.assertNotIn("checked_on", o)

    # the fifty-sixth review
    def test_a_check_filed_on_the_owner_s_run_keeps_the_words_of_then(self):
        reqs = self.board.requirements(self.rec().tasks[S.TASK])
        said = self.board.said_now(self.vault, reqs)
        self.assertEqual(set(said), {R1, R2})
        o = {"id": "wo%d" % 900, "kind": "met", "task": S.TASK, "covers": [r["id"] for r in reqs], "report": {"met": {}, "ran": ["x"], "said": said}}
        self.spec(words={R1: "The clock shall commit twice."})
        self.board._says(self.vault, self.rec(), o, NOW)
        self.assertEqual(o["checked_on"], said)

    def test_a_task_closed_on_the_owner_s_run_owes_what_changed_before_the_ruling(self):
        """The fifty-seventh review."""
        for confirm_first in (False, True):
            tid = self.another(R1)
            said = self.board.said_now(self.vault, self.board.requirements(self.rec().tasks[tid]))
            oid = self.board.add_order(self.vault, tid, "smiths", NOW, who="kit", covers=[R1], extra={
                "kind": "met", "status": "reported", "report": {"met": {R1: "his run"}, "ran": ["x"], "said": said}})
            self.spec(words={R1: "The clock shall commit %s." % ("again" if confirm_first else "twice")})
            if not confirm_first:
                self.board.unmeet(self.vault, NOW)
            self.board.rule(self.vault, oid, "confirm", "", "owner", NOW)
            self.assertEqual(self.board.owed(self.rec(), tid), [R1])
            self.assertNotEqual(self.board.task_state(self.rec(), tid), "done")

    def test_a_check_is_read_where_the_task_says_it_is_met_now(self):
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        oid = self.board.add_order(self.vault, S.TASK, "smiths", NOW, who="kit", covers=[R1], extra={
            "kind": "met", "status": "reported", "report": {"met": {R1: "x:1"}}})
        said = lambda: "\n".join(self.ins.brief(self.config(), oid))  # noqa: E731
        self.assertIn("[met at: x:1]", said())
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        self.assertIn("[met at: nowhere: the claim was taken back", said())
        self.board.met(self.vault, R1, "y:2", "planner", NOW)
        self.assertIn("[met at: y:2]", said())

    def test_one_whose_tests_were_accepted_on_other_words_is_not_said_met(self):
        import specreqs
        self.accepted_then_changed()
        with self.assertRaises(self.board.Refused) as no:
            self.board.met(self.vault, R1, "x:1", "planner", NOW, task=S.TASK)
        self.assertIn("a tests order rewrites them", str(no.exception))
        self.assertEqual(self.board.owed(self.rec(), S.TASK), [R1])
        self.board.met(self.vault, R2, "x:1", "planner", NOW, task=S.TASK)          # its words stand
        self.assertIn("not proven", specreqs.record(self.rec(), R1, specreqs.read(self.vault))["state"])

    def test_a_dropped_one_whose_callout_waits_takes_a_task_said_once(self):
        import floor
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(state="pending", callout=self.GONE % R1)
        rec = self.rec()
        for on, tail in ((S.TASK + ", done", True), (S.TASK, False)):
            gone = floor.dropped(self.config(), rec, [R1], {R1: [on]})
            self.assertEqual(gone, {R1: True})
            said = floor.moved_words({"moved": [R1], "replaces": [R1], "commits": ["a"], "dropped": gone}, {R1: [on]})
            self.assertNotIn("nothing to do", said)
            self.assertEqual("each changed by a new task" in said, tail)

    def test_a_done_task_is_named_as_done_in_the_spec_job(self):
        import floor
        self.assertEqual(floor.carriers(self.rec(), [R1]), {R1: [S.TASK]})
        self.confirmed(kind="code", covers=(R1, R2), one=page(test(R1), test(R2, "assert clock() == 2", "two")))
        self.assertEqual(floor.carriers(self.rec(), [R1]), {R1: [S.TASK + ", done"]})


def board_orders(rec, task):
    return [o for o in rec.orders.values() if o.get("task") == task]


if __name__ == "__main__":
    unittest.main()
