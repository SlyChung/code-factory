#!/usr/bin/env python3
"""v22.2: inspections that keep up.

K1  One order-inspector inspects each report and answers in a file; the inspector files it (`rule <wo> --answer <file>`)
    and reads nothing else. An answer missing, in the wrong form, of another order or another commit rules nothing.
K3  Strict by the planner's mark, by board.strict_paths or by an earlier inspection's raise; never lowered by an answer.
K4  A denial lists every fault. On a second look a fault stands on an earlier denial, on what changed since, or on one of
    four exceptions; any other new one is filed once as a task for the planner. A contradiction names what it overturns.
K5  Each ruling, and each fault found later in confirmed work, is a line of <tools_dir>/floor/rulings.jsonl.

    python3 -m unittest discover -s bin/tests -p 'test_v22_2_inspections.py'
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import answers  # noqa: E402
import test_v21_several as V  # noqa: E402

NOW, MIN = V.NOW, V.MIN
BOARD = "\n[board]\nextra_places_max = 3\n"
CONFIG = V.Wd.CONFIG.replace('"idle"]', '"idle", "fault"]').replace('["rule"]', '["rule", "stuck", "fault"]') + V.EXTRA
EXCEPTIONS = ("loses data", "records something false", "stops for good", "security hole")


class Inspected(V.Several):
    """One repository, `alpha`, a real one in the smiths' folder; a task there with two requirements."""

    def setUp(self):
        super().setUp()
        self.write_config(CONFIG + BOARD)
        import inspections
        self.ins = inspections
        self.repo = os.path.join(self.root, "smiths", "alpha")
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit({"store/clock.py": "a = 1\n", "ui/page.py": "p = 1\n"})
        for n in (1, 2):
            r = self.run_board("add", "requirement", "alpha-t1", "The clock keeps commit %d" % n, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        self.reqs = ["alpha-t1-r1", "alpha-t1-r2"]

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, files):
        for path, text in files.items():
            p = os.path.join(self.repo, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as h:
                h.write(text)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def rec(self):
        return self.board.load(self.vault)

    def o(self, oid):
        return self.rec().orders[oid]

    def report(self, kind="tests", files=None, oid=None, at=NOW, **extra):
        """An order of alpha-t1 reported at a commit that changed `files`. -> its number."""
        if oid is None:
            oid = self.board.add_order(self.vault, "alpha-t1", "smiths", at, who="planner", covers=self.reqs,
                                       extra=dict({"kind": kind}, **extra))
            self.board.settle(self.vault, at)
            self.board.pick(self.vault, oid, "smiths", at)
        sha = self.commit(files or {"tests/test_clock.py": "x = %r\n" % ((oid, at),)})
        self.board.report_done(self.vault, oid, sha, {r: "test_" + r[-2:] for r in self.reqs}, "smiths", at)
        return oid

    def answer(self, oid, verdict="confirm", name=None, **more):
        return answers.write(self.root, answers.make(self.board, self.rec(), oid, verdict, **more),
                             name or oid + ".json")

    def fault(self, n=1, question="exercises", where="tests/test_clock.py:1", what="it checks the name only", **more):
        return dict({"requirement": "alpha-t1-r%d" % n, "question": question, "where": where, "what": what}, **more)

    def file(self, oid, path):
        return self.run_board("rule", oid, "--answer", path, where="inspector")

    def filed(self, oid, path):
        r = self.file(oid, path)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def not_ruled(self, oid, path, *words):
        before = json.dumps(self.o(oid), sort_keys=True)
        r = self.file(oid, path)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for w in words:
            self.assertIn(w, r.stderr)
        self.assertEqual(json.dumps(self.o(oid), sort_keys=True), before, "nothing was ruled")
        return r.stderr

    def deny(self, oid, *faults, **more):
        return self.filed(oid, self.answer(oid, "deny", faults=list(faults), **more))

    def record(self, what="ruling"):
        return [l for l in self.ins.lines(self.config()) if l["what"] == what]


class TheAnswer(Inspected):
    """K1."""

    def test_the_inspector_files_the_answer_and_is_told_what_is_left_to_do(self):
        oid = self.report()
        r = self.filed(oid, self.answer(oid, vault=["drift: ui/page.py:1 prints twice"]))
        self.assertEqual(self.o(oid)["status"], "done")
        self.assertIn("%s confirmed by inspector, light" % oid, r.stdout)
        self.assertIn("row: ^alpha-t1-r1 · test_one · passing · %s" % self.o(oid)["report"]["commit"], r.stdout)
        self.assertIn("tell the vault: drift: ui/page.py:1 prints twice", r.stdout)

    def test_the_session_s_own_reading_for_a_ruling_is_two_lines_and_a_row_each(self):
        """The inspector's session passed its cap 8 times in a day on what every helper returned. What it reads for one
        ruling now: the subagent's two lines and what the command prints; never the evidence, which is in the file."""
        oid = self.report()
        path = self.answer(oid, "deny", faults=[self.fault(n, what="word " * 100) for n in (1, 2)])
        r = self.filed(oid, path)
        self.assertLess(len(r.stdout.split()), 60)
        self.assertNotIn("word word", r.stdout)

    def test_a_missing_answer_is_never_ruled_on(self):
        oid = self.report()
        said = self.not_ruled(oid, os.path.join(self.root, "none.json"), "no answer can be read")
        self.assertIn("brief the order-inspector again once, then report the order stuck", said)

    def test_an_answer_in_the_wrong_form_is_never_ruled_on(self):
        oid = self.report()
        good = answers.make(self.board, self.rec(), oid, "confirm")
        deny = answers.make(self.board, self.rec(), oid, "deny", failed=["alpha-t1-r1"])
        cases = [("looks good to me, confirm", "no JSON object"), ("[]", "no JSON object"),
                 (dict(good, verdict="accepted"), "`verdict` is confirm or deny"),
                 (dict(good, risk="medium"), "`risk` is light or strict"),
                 (dict(good, why=""), "`why` is missing"),
                 ({k: v for k, v in good.items() if k != "verdict"}, "`verdict` is missing"),
                 (dict(good, note="x"), "note: no field of the answer"),
                 (dict(good, touches=["money"], risk="strict"), "`touches`: money"),
                 (dict(good, rows=[]), "no row for alpha-t1-r1, alpha-t1-r2"),
                 (dict(good, rows=good["rows"] + [{"requirement": "clock-t2-r1", "result": "passing"}]), "a row names"),
                 (dict(good, faults=deny["faults"]), "it confirms and names 1 fault"),
                 (dict(deny, faults=[]), "it denies and names no fault"),
                 (dict(deny, faults=["r1 fails"]), "fault 1 is not an object"),
                 (dict(deny, faults=[dict(deny["faults"][0], where="")]), "fault 1's `where` is missing"),
                 (dict(deny, faults=[self.fault(question="could be better")]), "is no question"),
                 (dict(deny, faults=[self.fault(question="matches")]), "is no question of a tests order"),
                 (dict(deny, faults=[self.fault(9)]), "alpha-t1-r9 is no requirement"),
                 (dict(deny, faults=[self.fault(what="word " * 600)]), "over board.answer_words (500)")]
        for doc, words in cases:
            with self.subTest(words=words):
                self.not_ruled(oid, answers.write(self.root, doc), words)

    def test_two_reports_whose_answers_come_back_out_of_order(self):
        self.give(3)
        first = self.report()
        second = self.reported("beta")
        a, b = self.answer(first, "deny", failed=["alpha-t1-r1"]), self.answer(second)
        self.not_ruled(first, b, "it is the answer for %s, not %s" % (second, first))
        self.filed(second, b)
        self.filed(first, a)
        self.assertEqual((self.o(second)["status"], self.o(first)["status"]), ("done", "picked"))

    def test_an_answer_of_an_earlier_commit_is_never_ruled_on(self):
        oid = self.report()
        path = self.answer(oid)
        self.board._order_change(self.vault, oid, "kit", NOW, "test", lambda rec, o: o["report"].update(commit="f" * 40))
        self.not_ruled(oid, path, "it judged commit")

    def test_the_inspector_rules_from_an_answer_only_and_the_owner_as_before(self):
        oid = self.report()
        for words in (("confirm",), ("deny", "--failed", "alpha-t1-r1", "no")):
            with self.assertRaises(self.board.Refused) as e:
                self.board.run(["rule", oid] + list(words), self.config(), "inspector", NOW)
            self.assertIn("--answer", str(e.exception))
        self.board.run(["rule", oid, "deny", "--failed", "alpha-t1-r1", "no"], self.config(), "owner", NOW, out=lambda *_: 0)
        self.assertEqual(self.o(oid)["status"], "picked")

    def test_its_own_check_says_what_the_ruling_would_refuse(self):
        oid = self.report()
        bad = self.run_board("brief", oid, "--check", self.answer(oid, rows=[]), where="inspector")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("no row for alpha-t1-r1", bad.stderr)
        good = self.run_board("brief", oid, "--check", self.answer(oid), where="inspector")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(self.o(oid)["status"], "reported")

    def test_twice_unanswered_it_is_the_owner_s_and_freed_it_is_reported_again(self):
        oid = self.report()
        r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer, twice", where="smiths")
        self.assertNotEqual(r.returncode, 0, "its trade does not take a report from its verdict")
        r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer, twice", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.o(oid)["status"], "stuck")
        self.board.free(self.vault, oid, "owner", NOW + MIN)
        self.assertEqual(self.o(oid)["status"], "reported")
        self.deny(oid, self.fault())
        self.assertEqual(self.o(oid)["status"], "open", "its trade's session was cleared, and may hold another order")

    def test_a_code_order_confirmed_is_proved_or_the_owner_s_to_run(self):
        oid = self.report("code")
        rows = lambda got: [{"requirement": r, "test": "t", "result": g} for r, g in zip(self.reqs, got)]
        for bad in ("failing", "pending"):
            self.not_ruled(oid, self.answer(oid, rows=rows(("passing", bad))), "its row for alpha-t1-r2 reads " + bad)
        twice = rows(("failing", "passing")) + rows(("passing",))
        self.not_ruled(oid, self.answer(oid, rows=twice), "its row for alpha-t1-r1 reads failing")
        r = self.filed(oid, self.answer(oid, rows=rows(("passing", "owner run"))))
        self.assertIn("row: ^alpha-t1-r2 \u00b7 t \u00b7 owner run", r.stdout)
        tests = self.report()
        self.filed(tests, self.answer(tests, rows=rows(("failing", "pending"))))

    def test_what_a_task_replaces_is_closed_with_its_last_order(self):
        self.board.change(self.vault, "alpha-t1", {"replaces": ["clock-t2-r1"]}, "owner", NOW)
        first, last = (self.board.add_order(self.vault, "alpha-t1", "smiths", NOW, who="planner", covers=[r],
                                            extra={"kind": "code"}) for r in self.reqs)
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, first, "smiths", NOW)
        self.report(oid=first)
        self.assertNotIn("close, each", self.filed(first, self.answer(first)).stdout)
        self.board.pick(self.vault, last, "smiths", NOW)
        self.report(oid=last)
        self.assertIn("close, each in its own task's note: ^clock-t2-r1, replaced by ^alpha-t1-r1, ^alpha-t1-r2",
                      self.filed(last, self.answer(last)).stdout)


class TheSessionAfterIt(Inspected):
    """A report handed to the owner ends the inspector's order as a ruling does: its session is cleared."""

    def handed(self, extra):
        self.write_config(CONFIG + ("\n[board]\nextra_places_max = 3\n" if extra else "\n[board]\nscore = true\n"))
        self.give(0)
        oid = self.report()
        self.turn(NOW + MIN)
        r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer, twice", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.assertIn("/clear", self.typed_to("inspector"))

    def test_with_extra_places(self):
        self.handed(True)

    def test_without(self):
        self.handed(False)


class TheBrief(Inspected):
    def brief(self, oid, where="inspector"):
        r = self.run_board("brief", oid, where=where)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_it_gives_the_order_whole(self):
        oid = self.report()
        said = self.brief(oid)
        for words in ("a tests order of alpha-t1", "look 1", self.repo, self.o(oid)["report"]["commit"],
                      "- ^alpha-t1-r1 The clock keeps commit 1 [test: test_r1]", "skill inspect-a-tests-order",
                      "at most 500 words", "%s-look-1.json" % oid, "not marked", "not built ("):
            with self.subTest(words=words):
                self.assertIn(words, said)
        self.assertNotIn("matches (", said, "a code order's question")

    def test_it_says_where_the_section_of_each_requirement_is(self):
        for text, spec in (("The clock keeps commit 3", "clock-r7"), ("The clock keeps commit 4", "clock-r8")):
            r = self.run_board("add", "requirement", "alpha-t1", text, "--spec", spec, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        page = os.path.join(self.vault, "Specs", "The clock.md")
        os.makedirs(os.path.dirname(page), exist_ok=True)
        with open(page, "w") as h:
            h.write("# The clock\n\n## Keeping\n\n- The clock keeps commit 3 ^clock-r7\n")
        self.reqs += ["alpha-t1-r3", "alpha-t1-r4"]
        said = self.brief(self.report())
        self.assertIn("its section: the one holding ^clock-r7 in %s" % page, said)
        self.assertIn("its section: ^clock-r8, on no spec page", said)

    def test_a_second_look_is_given_the_earlier_denials_and_what_changed(self):
        oid = self.report()
        self.deny(oid, self.fault(1, what="it pins the header"), self.fault(2, "can pass"))
        self.report(oid=oid, files={"tests/test_other.py": "y = 2\n"}, at=NOW + MIN)
        said = self.brief(oid)
        for words in ("look 2", "alpha-t1-r1, exercises, at tests/test_clock.py:1: it pins the header",
                      "alpha-t1-r2, can pass", "changed since the last look: tests/test_other.py", "`later`",
                      "it loses data (loses data)"):
            with self.subTest(words=words):
                self.assertIn(words, said)

    def test_a_denial_from_before_this_release_is_given_by_its_notes(self):
        oid = self.report()
        self.board.rule(self.vault, oid, "deny", "the old notes", "inspector", NOW, failed=["alpha-t1-r1"])
        self.report(oid=oid, at=NOW + MIN)
        said = self.brief(oid)
        self.assertIn("failed alpha-t1-r1: the old notes", said)
        self.assertIn("changed since the last look: it cannot be told", said)

    def test_only_the_inspector_s_own_reading_starts_the_ruling(self):
        oid = self.report(at=NOW)
        self.brief(oid, where="smiths")
        self.assertEqual(self.record("brief"), [])
        self.brief(oid)
        self.brief(oid)
        self.assertEqual([l["order"] for l in self.record("brief")], [oid])


class LightOrStrict(Inspected):
    """K3."""

    def strict(self, oid):
        return [w for _, w in self.ins.strict_why(self.config(), self.rec(), self.o(oid))]

    def test_the_planner_marks_an_order(self):
        for words, want in ((["--risk", "access,data"], ["data", "access"]), (["--risk", "none"], []), ([], None)):
            r = self.run_board("add", "order", "alpha-t1", "smiths", "--covers", "alpha-t1-r1", *words, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
            for oid in r.stdout.split(" added")[0].split():
                self.assertEqual(self.o(oid).get("risk"), want)
        r = self.run_board("add", "order", "alpha-t1", "smiths", "--risk", "money", where="planner")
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
        code = self.board.add_order(self.vault, "alpha-t1", "smiths", NOW, who="planner", after=[tests],
                                    covers=self.reqs, extra={"kind": "code", "risk": []})
        self.deny(tests, self.fault(), risk="strict", touches=["contract"])
        self.assertEqual(self.o(tests)["raised"], ["contract"])
        self.report(oid=tests, at=NOW + MIN)
        self.not_ruled(tests, self.answer(tests, risk="light", touches=[]), "an earlier inspection found it touches")
        self.filed(tests, self.answer(tests, risk="strict", touches=["contract"]))
        self.assertEqual(self.o(code)["raised"], ["contract"])
        self.assertTrue(self.strict(code))

    def test_strict_with_none_of_the_three_is_refused(self):
        oid = self.report()
        self.not_ruled(oid, self.answer(oid, risk="strict"), "names none of the three")

    def test_a_path_the_setting_names_always_counts(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha = ["store/", "*.sql"]\n')
        light = self.report(files={"tests/test_clock.py": "x = 2\n", "storefront.py": "s = 1\n"})
        self.assertEqual(self.strict(light), [])
        self.filed(light, self.answer(light))
        strict = self.report(files={"store/clock.py": "a = 2\n"})
        self.assertIn("it changes store/clock.py, which board.strict_paths always counts", self.strict(strict))
        self.not_ruled(strict, self.answer(strict), "never lowers it")
        self.filed(strict, self.answer(strict, risk="strict"))

    def test_a_path_that_cannot_be_told_counts(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nbeta = ["store/"]\n')
        self.assertIn("cannot be told", self.strict(self.reported("beta"))[0])     # beta has no repository here

    def test_the_likely_failures_deny_a_strict_order_only(self):
        for question in ("failed write", "two at once", "wrong permission"):
            with self.subTest(question=question):
                oid = self.report()
                self.not_ruled(oid, self.answer(oid, "deny", faults=[self.fault(question=question)]),
                               "asked of a strict order only")
                self.deny(oid, self.fault(question=question), risk="strict", touches=["data"])


    def test_a_file_moved_out_of_a_strict_path_counts(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha = ["store/"]\n')
        os.makedirs(os.path.join(self.repo, "db"))
        self.git("mv", "store/clock.py", "db/clock.py")
        self.assertIn("it changes store/clock.py", self.strict(self.report(files={}))[0])

    def test_a_name_past_ascii_counts(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha = ["store/", "*.sql"]\n')
        self.assertIn("it changes store/caf\u00e9.sql", self.strict(self.report(files={"store/caf\u00e9.sql": "a\n"}))[0])

    def test_every_commit_since_the_pick_counts_and_what_a_merge_brought_in(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha = ["store/"]\n')
        oid = self.board.add_order(self.vault, "alpha-t1", "smiths", NOW, who="planner", covers=self.reqs,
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
        merge = self.board.add_order(self.vault, "alpha-t1", "smiths", NOW, who="planner", covers=self.reqs,
                                     extra={"kind": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, merge, "smiths", NOW)
        self.board.report_done(self.vault, merge, sha, {r: "t" for r in self.reqs}, "smiths", NOW)
        self.assertIn("it changes store/clock.py", self.strict(merge)[0])

    def test_a_path_written_from_the_folder_it_is_in_counts(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha = ["./store/"]\n')
        self.assertIn("it changes store/clock.py", self.strict(self.report(files={"store/clock.py": "a = 3\n"}))[0])

    def test_a_repository_nobody_has_makes_every_order_strict(self):
        self.write_config(CONFIG + BOARD + '[board.strict_paths]\nalpha_lib = ["store/"]\n')
        self.assertIn("board.strict_paths names alpha_lib, which is no repository", self.strict(self.report())[0])


class SecondLook(Inspected):
    """K4."""

    def test_a_named_fault_still_there_is_never_a_later_one(self):
        oid = self.looked(self.fault(where="tests/test_far.py:1"))
        self.not_ruled(oid, self.answer(oid, "confirm", later=[self.fault(where="tests/test_far.py:1")]),
                       "an earlier denial named it")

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
        self.assertEqual(self.rec().tasks["alpha-t2"]["front"]["state"], "open", "the floor opens it by itself")
        r = self.run_board("set", "alpha-t2", "state=done", where="planner")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("it says why it is no fault", r.stderr)
        r = self.run_board("set", "alpha-t2", "state=done", "why=the page names a stub", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        task = self.rec().tasks["alpha-t2"]
        self.assertEqual(task["front"]["state"], "done")
        self.assertIn("closed with no order: the page names a stub", task["log"][-1])
        r = self.run_board("set", "alpha-t1", "state=done", "why=x", where="planner")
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
        for words in ("1. alpha-t1-r1, exercises, at tests/test_clock.py:1: it pins the header", "a stub passes",
                      "3. alpha-t1-r2, can pass"):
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
        self.assertEqual(new, ["alpha-t2"])
        self.assertIn("filed for the planner: alpha-t2", r.stdout)
        task = self.rec().tasks["alpha-t2"]
        self.assertEqual((task["front"]["component"], task["front"]["goal"], task["from_order"]),
                         ("alpha", "[[clock-g1]]", oid))
        with open(os.path.join(self.vault, task["note"])) as h:
            self.assertIn("a stub passes the far test", h.read())
        self.assertEqual([f["task"] for f in self.o(oid)["rulings"][-1]["filed"]], ["alpha-t2"])

    def test_the_task_is_filed_once_not_at_each_look(self):
        self.write_config(CONFIG + BOARD + "denials_before_stuck = 3\n")
        oid = self.looked()
        far = self.fault(2, "not built", where="tests/test_far.py:1", what="a stub passes the far test")
        self.deny(oid, self.fault(on="named"), later=[far])
        self.report(oid=oid, files={"tests/test_clock.py": "x = 4\n"}, at=NOW + 2 * MIN)
        self.assertIn("filed already as tasks, not to be named again: alpha-t2",
                      "\n".join(self.ins.brief(self.config(), oid)))
        self.filed(oid, self.answer(oid, "confirm", later=[dict(far, what="said in other words")]))
        self.assertEqual(sorted(t for t in self.rec().tasks if t.startswith("alpha-")), ["alpha-t1", "alpha-t2"])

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
        oid = self.board.add_order(self.vault, "alpha-t1", "smiths", NOW, who="planner", covers=self.reqs,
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


class Measured(Inspected):
    """K5."""

    def test_each_ruling_is_a_line(self):
        config, oid = self.config(), self.report(at=NOW)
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
                         [("alpha-t1-r1", "exercises"), ("alpha-t1-r2", "can pass")])
        self.assertEqual((second["look"], second["waited"], second["took"], second["filed"]),
                         (2, MIN, 3 * MIN, ["alpha-t2"]))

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
        form = ("fault", oid, "--requirement", "alpha-t1-r1", "--where", "store/clock.py:1", "--what", "it drops a commit")
        r = self.run_board(*form, where="smiths")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("was never confirmed", r.stderr)
        self.filed(oid, self.answer(oid))
        r = self.run_board(*form, where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.o(oid)["status"], "done", "it moves nothing")
        self.assertEqual([(f["requirement"], f["by"]) for f in self.o(oid)["found_later"]], [("alpha-t1-r1", "smiths")])
        self.assertEqual([(l["order"], l["risk"]) for l in self.record("found later")], [(oid, "light")])
        self.assertNotEqual(self.run_board(*form, where="inspector").returncode, 0, "recorded already")

    def test_a_record_that_cannot_be_written_stops_no_ruling(self):
        oid = self.report()
        os.makedirs(self.ins.record_path(self.config()))
        self.filed(oid, self.answer(oid))
        self.assertEqual(self.o(oid)["status"], "done")


class Settings(Inspected):
    def test_the_defaults_and_what_is_refused(self):
        import factory_config
        b = self.config().board
        self.assertEqual((b["answer_words"], b["strict_paths"], tuple(b["second_look_denies"])), (500, {}, EXCEPTIONS))
        for extra, words in (("answer_words = 10\n", "answer_words"), ('second_look_denies = ["ugly"]\n', "'ugly' is none of"),
                             ('strict_paths = { alpha = ["/etc"] }\n', "strict_paths.alpha"),
                             ('strict_paths = { alpha = "store" }\n', "strict_paths.alpha")):
            self.write_config(CONFIG + BOARD + extra)
            with self.assertRaises(factory_config.ConfigError) as e:
                self.config()
            self.assertIn(words, str(e.exception))


if __name__ == "__main__":
    unittest.main()
