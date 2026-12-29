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
CONFIG = V.Wd.CONFIG.replace('"idle"]', '"idle", "fault"]').replace('["rule"]', '["rule", "stuck", "run", "fault"]') + V.EXTRA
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
        self.tasks["alpha"] = self.owned_by("smiths", self.tasks["alpha"])
        for n in (1, 2):
            r = self.run_board("add", "requirement", "p1-t1302-smiths", "The clock keeps commit %d" % n, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        self.reqs = ["t1302-r1", "t1302-r2"]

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
        """An order of p1-t1302-smiths reported at a commit that changed `files`. -> its number."""
        if oid is None:
            oid = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", at, who="planner", covers=self.reqs,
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
        return dict({"requirement": "t1302-r%d" % n, "question": question, "where": where, "what": what}, **more)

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
        self.assertIn("row: ^t1302-r1 · test_one · pending · %s" % self.o(oid)["report"]["commit"], r.stdout)
        self.assertIn("tell the vault: drift: ui/page.py:1 prints twice", r.stdout)

    def test_the_session_s_own_reading_for_a_ruling_is_two_lines_and_a_row_each(self):
        """The inspector's session passed its cap 8 times in a day on what every helper returned. What it reads for one
        ruling now: the subagent's two lines and what the command prints; never the evidence, which is in the file."""
        oid = self.report()
        path = self.answer(oid, "deny", faults=[self.fault(n, what="word " * 100) for n in (1, 2)])
        r = self.filed(oid, path)
        self.assertLess(len(r.stdout.split()), 60)
        self.assertNotIn("word word", r.stdout)

    def test_a_denial_s_rows_prove_nothing_it_denies_and_ask_nothing_of_the_owner(self):
        tests = self.report()
        row = lambda n, result, **more: dict({"requirement": "t1302-r%d" % n, "test": "t", "result": result}, **more)
        self.not_ruled(tests, self.answer(tests, "deny", faults=[self.fault()], rows=[row(2, "passing")]),
                       "its code is not written")
        code = self.report("code")
        fault = self.fault(question="matches", where="store/clock.py:1")
        self.not_ruled(code, self.answer(code, "deny", faults=[fault], rows=[row(1, "passing")]),
                       "it denies t1302-r1, and its row reads passing")
        r = self.filed(code, self.answer(code, "deny", faults=[fault], rows=[
            row(1, "failing"), row(2, "owner run", run={"command": "make root-test", "cwd": "x", "user": "root"})]))
        self.assertNotIn("run request", r.stdout)
        self.assertNotIn("runs", self.o(code)["rulings"][-1])

    def test_tests_accepted_once_it_was_freed_are_told_as_accepted(self):
        import theloop
        oid = self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=self.reqs,
                                   extra={"kind": "one", "phase": "tests"})
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.report(oid=oid)
        sha = self.o(oid)["report"]["commit"]
        self.board.stuck(self.vault, oid, "no answer, twice", "inspector", NOW, unruled=True)
        self.board.free(self.vault, oid, "owner", NOW + MIN)
        self.filed(oid, self.answer(oid))
        self.assertEqual(self.o(oid)["status"], "open")
        self.assertIn("its tests accepted and frozen: write its code", theloop.tell_line(self.rec(), self.o(oid), "smiths"))
        self.assertIn("tests accepted at %s, code next" % sha, self.board.show(self.rec(), oid, self.config()))

    def test_the_ruling_keeps_the_commit_as_it_was_reported(self):
        oid = self.report()
        sha = self.o(oid)["report"]["commit"]
        self.not_ruled(oid, self.answer(oid, commit=sha + " (HEAD of main)"), "it judged commit")
        self.deny(oid, self.fault(), commit=sha[:8])
        self.assertEqual(self.o(oid)["rulings"][-1]["commit"], sha)

    def test_an_order_reported_with_no_commit_is_read_at_one_the_answer_names(self):
        """A check order: the kit makes it reported, with the places alone."""
        oid = self.report()
        order = dict(self.o(oid), kind="met", report={"met": {r: "store/clock.py:1" for r in self.reqs}, "at": NOW})
        self.board.write_files(self.vault, {self.board.item_rel("orders", order): json.dumps(order)}, "x")
        head = self.git("rev-parse", "HEAD")
        self.assertIn("read it at the repository's newest, %s, and name that commit" % head,
                      "\n".join(self.ins.brief(self.config(), oid)))
        for bad in ("", "HEAD", "abc1234"):
            self.not_ruled(oid, self.answer(oid, commit=bad), "was reported with no commit")
        self.git("checkout", "-qb", "aside")
        aside = self.commit({"store/clock.py": "a = 9\n"})
        self.assertIn(head, "\n".join(self.ins.brief(self.config(), oid)), "the branch's, whatever is checked out")
        self.not_ruled(oid, self.answer(oid, commit=aside), "was reported with no commit")
        self.assertIn("passing \u00b7 " + head, self.filed(oid, self.answer(oid, commit=head)).stdout)

    def test_a_missing_answer_is_never_ruled_on(self):
        oid = self.report()
        said = self.not_ruled(oid, os.path.join(self.root, "none.json"), "no answer can be read")
        self.assertIn("brief the order-inspector again once, then report the order stuck", said)

    def test_an_answer_in_the_wrong_form_is_never_ruled_on(self):
        oid = self.report()
        good = answers.make(self.board, self.rec(), oid, "confirm")
        deny = answers.make(self.board, self.rec(), oid, "deny", failed=["t1302-r1"])
        cases = [("looks good to me, confirm", "no JSON object"), ("[]", "no JSON object"),
                 (dict(good, verdict="accepted"), "`verdict` is confirm or deny"),
                 (dict(good, risk="medium"), "`risk` is light or strict"),
                 (dict(good, why=""), "`why` is missing"),
                 ({k: v for k, v in good.items() if k != "verdict"}, "`verdict` is missing"),
                 (dict(good, note="x"), "note: no field of the answer"),
                 (dict(good, touches=["money"], risk="strict"), "`touches`: money"),
                 (dict(good, rows=[]), "no row for t1302-r1, t1302-r2"),
                 (dict(good, rows=good["rows"] + [{"requirement": "t2-r1", "result": "passing"}]), "a row names"),
                 (dict(good, faults=deny["faults"]), "it confirms and names 1 fault"),
                 (dict(deny, faults=[]), "it denies and names no fault"),
                 (dict(deny, faults=["r1 fails"]), "fault 1 is not an object"),
                 (dict(deny, faults=[dict(deny["faults"][0], where="")]), "fault 1's `where` is missing"),
                 (dict(deny, faults=[self.fault(question="could be better")]), "is no question"),
                 (dict(deny, faults=[self.fault(question="matches")]), "is no question of a tests order"),
                 (dict(deny, faults=[self.fault(9)]), "t1302-r9 is no requirement"),
                 (dict(deny, faults=[self.fault(what="word " * 600)]), "over board.answer_words (500)")]
        for doc, words in cases:
            with self.subTest(words=words):
                self.not_ruled(oid, answers.write(self.root, doc), words)

    def test_two_reports_whose_answers_come_back_out_of_order(self):
        self.give(3)
        first = self.report()
        second = self.reported("beta")
        a, b = self.answer(first, "deny", failed=["t1302-r1"]), self.answer(second)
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
        for words in (("confirm",), ("deny", "--failed", "t1302-r1", "no")):
            with self.assertRaises(self.board.Refused) as e:
                self.board.run(["rule", oid] + list(words), self.config(), "inspector", NOW)
            self.assertIn("--answer", str(e.exception))
        self.board.run(["rule", oid, "deny", "--failed", "t1302-r1", "no"], self.config(), "owner", NOW, out=lambda *_: 0)
        self.assertEqual(self.o(oid)["status"], "picked")

    def test_its_own_check_says_what_the_ruling_would_refuse(self):
        oid = self.report()
        bad = self.run_board("brief", oid, "--check", self.answer(oid, rows=[]), where="inspector")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("no row for t1302-r1", bad.stderr)
        good = self.run_board("brief", oid, "--check", self.answer(oid), where="inspector")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(self.o(oid)["status"], "reported")

    def test_twice_unanswered_it_is_the_owner_s_and_freed_it_is_reported_again(self):
        oid = self.report()
        r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer, twice", where="smiths")
        self.assertNotEqual(r.returncode, 0, "its trade does not take a report from its verdict")
        self.assertNotIn("/clear", self.typed_to("inspector"), "not before")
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
            self.not_ruled(oid, self.answer(oid, rows=rows(("passing", bad))), "its row for t1302-r2 reads " + bad)
        twice = rows(("failing", "passing")) + rows(("passing",))
        self.not_ruled(oid, self.answer(oid, rows=twice), "its row for t1302-r1 reads failing")
        mine = rows(("passing", "owner run"))
        self.not_ruled(oid, self.answer(oid, rows=mine), "row 2 is the owner's to run: `run` holds its command, cwd and user")
        mine[1]["run"] = {"command": "make root-test", "cwd": "~/alpha", "user": "root"}
        r = self.filed(oid, self.answer(oid, rows=mine))
        self.assertIn("run request to file, where the goal's close batch has none for it, factory board run %s: ^t1302-r2, in "
                      "~/alpha as root: make root-test" % oid, r.stdout)
        form = ("run", oid, "--command", "make root-test", "--why", "the root test", "--where", "its row", "--cwd", self.repo,
                "--user", "root", "--changes", "nothing", "--undo", "nothing", "--batch", "p1-clock1-close")
        self.assertNotEqual(self.run_board(*form, where="smiths").returncode, 0, "the inspector's, which ruled it")
        run = self.run_board(*form, where="inspector")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn("held on it", run.stdout)
        logged = [e["what"] for e in self.board.log_entries(self.vault) if e.get("id") == oid]
        self.assertIn("run request", logged)
        self.assertNotIn("run", logged, "an order held on one, and the monitor would show it so")
        self.assertEqual((self.o(oid)["status"], [x["orders"] for x in self.rec().runs.values()]), ("done", [[oid]]))
        self.assertIn("row: ^t1302-r2 \u00b7 t \u00b7 owner run", r.stdout)
        tests = self.report()
        for bad in ("failing", "passing", "owner run"):
            row = dict(rows(("pending", bad))[1], run={"command": "x", "cwd": "x", "user": "root"})
            self.not_ruled(tests, self.answer(tests, rows=rows(("pending",)) + [row]), "its row for t1302-r2 reads " + bad,
                           "its code is not written")
        done = rows(("pending", "passing"))
        done[1]["existing"] = True
        self.assertIn("rows: each reads `pending`", "\n".join(self.ins.brief(self.config(), tests)))
        self.filed(tests, self.answer(tests, rows=done))

    def test_what_a_task_replaces_is_closed_with_its_last_order(self):
        self.board.change(self.vault, "p1-t1302-smiths", {"replaces": ["t2-r1"]}, "owner", NOW)
        first, last = (self.board.add_order(self.vault, "p1-t1302-smiths", "smiths", NOW, who="planner", covers=[r],
                                            extra={"kind": "code"}) for r in self.reqs)
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, first, "smiths", NOW)
        self.report(oid=first)
        self.assertNotIn("close, each", self.filed(first, self.answer(first)).stdout)
        self.board.pick(self.vault, last, "smiths", NOW)
        self.report(oid=last)
        self.assertIn("close, each in its own task's note: ^t2-r1, replaced by ^t1302-r1, ^t1302-r2",
                      self.filed(last, self.answer(last)).stdout)


class TheSessionAfterIt(Inspected):
    """A report handed to the owner ends the inspector's order as a ruling does: its session is cleared."""

    def handed(self, extra):
        self.write_config(CONFIG + ("\n[board]\nextra_places_max = 3\n" if extra else "\n[board]\nscore = true\n"))
        self.give(0)
        oid = self.report()
        self.turn(NOW + MIN)
        self.assertNotIn("/clear", self.typed_to("inspector"), "not before")
        r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer, twice", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.assertIn("/clear", self.typed_to("inspector"))

    def test_with_extra_places(self):
        self.handed(True)

    def test_a_check_order_counts_as_a_report_too(self):
        """A check order carries the inspector's name. Handed over, it ends as any report does: the session is cleared once
        nothing is left to rule on, and not under the reports it is still on."""
        self.write_config(CONFIG + BOARD)
        self.give(0)
        self.turn(NOW)
        for left in (True, False):
            with self.subTest(left=left):
                oid = self.report()
                order = dict(self.o(oid), kind="met", agent="inspector")
                self.board.write_files(self.vault, {self.board.item_rel("orders", order): json.dumps(order)}, "x")
                if left:
                    other = self.report()
                r = self.run_board("stuck", oid, "--where", "the order-inspector", "--why", "no answer", where="inspector")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.turn(NOW + (2 if left else 4) * MIN)
                (self.assertNotIn if left else self.assertIn)("/clear", self.typed_to("inspector"))
                if left:
                    self.board.stuck(self.vault, other, "the owner's", "owner", NOW + 3 * MIN, unruled=True)

    def test_without(self):
        self.handed(False)


class TheBrief(Inspected):
    def brief(self, oid, where="inspector"):
        r = self.run_board("brief", oid, where=where)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_a_run_recorded_met_is_not_asked_for_again(self):
        r = {"id": "t1302-r3", "text": "It is installed", "lines": ["  run:: owner", "  met:: he ran it on 12-20, exit 0"]}
        self.assertIn("its row is `passing` where the place it is met at shows that he ran it, with exit 0",
                      " ".join(self.ins._marks(r, self.ins.MET, met=True)))

    def test_it_names_a_run_of_the_owner_s_that_ended_well(self):
        r = self.run_board("add", "requirement", "p1-t1302-smiths", "The clock is installed", "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.reqs.append("t1302-r3")
        first = self.report()
        self.filed(first, self.answer(first))
        oid = self.report("code", files={"store/clock.py": "a = 3\n"})

        def said(result, at, on=None):
            with self.board.locked(self.vault):
                self.board._save_many(self.vault, self.rec(), [("runs", {
                    "id": "a-run", "by": "smiths", "request": "a-run.md", "result": result, "result_at": at, "orders": [first],
                    "at": NOW})], "test", NOW, "run")
            return self.brief(on or oid)
        self.assertIn("its row is `owner run`, with its `run`", self.brief(oid))
        words = "or `passing` where one that ended with exit 0 is that run, made on the code as it is now: a-run (%s, 2027-01-15 08:00 UTC)" % first
        self.assertNotIn("a-run", said("ran, exit 2", NOW))
        self.assertIn(words, said("ran, exit 0", NOW))
        self.board.rule(self.vault, oid, "deny", "no", "inspector", NOW + MIN, failed=["t1302-r1"], denials_before_stuck=9)
        self.report("code", files={"store/clock.py": "a = 4\n"}, oid=oid, at=NOW + 2 * MIN)
        self.assertNotIn("a-run", self.brief(oid), "run before the denial: the code has changed since")
        self.assertIn("a-run", said("ran, exit 0", NOW + 3 * MIN))
        with self.board.locked(self.vault):                  # the denied order withdrawn, another in its place
            o = json.loads(json.dumps(self.o(oid)))
            new = dict(o, id="wo99", rulings=[])
            self.board._save_many(self.vault, self.rec(), [("orders", dict(o, status="withdrawn")), ("orders", new)], "test", NOW, "set")
        self.assertNotIn("a-run", said("ran, exit 0", NOW, "wo99"), "it ran on the code of the order denied")

    def test_it_gives_the_order_whole(self):
        oid = self.report()
        said = self.brief(oid)
        for words in ("a tests order of p1-t1302-smiths", "look 1", self.repo, self.o(oid)["report"]["commit"],
                      "- ^t1302-r1 The clock keeps commit 1 [test: test_r1]", "skill inspect-a-tests-order",
                      "at most 500 words", "%s-look-1.json" % oid, "not marked", "not built ("):
            with self.subTest(words=words):
                self.assertIn(words, said)
        self.assertNotIn("matches (", said, "a code order's question")

    def test_an_order_whose_task_names_no_repository_is_found_by_its_commit(self):
        self.board.change(self.vault, "p1-t1302-smiths", {"component": ""}, "planner", NOW)
        oid = self.report()
        self.assertIn("repository: alpha at %s" % self.repo, self.brief(oid))
        os.rename(self.repo, self.repo + "-gone")
        said = self.brief(oid)
        self.assertNotIn("stop", said.split("commit:")[0])
        os.rename(self.repo + "-gone", self.repo)
        subprocess.run(["cp", "-r", self.repo, self.repo + "-copy"], check=True)
        self.space("alpha-copy", "smiths")
        self.assertIn("repository: not named: find the one that holds the commit, in %s" % os.path.join(self.root, "smiths"),
                      self.brief(oid))

    def test_it_says_how_many_helpers_at_once(self):
        oid = self.report()
        self.assertIn("helpers: at most 3 at once", self.brief(oid))
        self.write_config(CONFIG + BOARD + "\n[subagents.inspector]\nconcurrent = 5\n")
        self.assertIn("helpers: at most 5 at once", self.brief(oid))

    def test_it_says_which_requirement_nobody_here_runs_a_test_for(self):
        r = self.run_board("add", "requirement", "p1-t1302-smiths", "The clock keeps commit 3", "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.ins._marks({"lines": ["  check:: vault \u00b7 Specs/The clock.md", "  spec:: ^clock-r7"]}),
                         ["  no test: `factory check vault 'Specs/The clock.md'` decides it, at the vault's commit"])
        self.assertIn("its row is `passing`", self.ins._marks({"lines": ["  run:: owner"]}, "met", ["r-1"])[0])
        self.assertIn("`factory check vault` decides it", self.ins._marks({"lines": ["  check:: vault"]})[0])
        self.reqs.append("t1302-r3")
        said = self.brief(self.report())
        self.assertEqual(said.count("the owner's to run"), 1)
        self.assertNotIn("its row is `owner run`", said, "a tests order's is `pending`")
        self.assertIn("its row is `owner run`, with its `run`", self.brief(self.report("code")).split("^t1302-r3")[1])

    def test_it_says_where_the_section_of_each_requirement_is(self):
        for text, spec in (("The clock keeps commit 3", "clock-r7"), ("The clock keeps commit 4", "clock-r8")):
            r = self.run_board("add", "requirement", "p1-t1302-smiths", text, "--spec", spec, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        page = os.path.join(self.vault, "Specs", "The clock.md")
        os.makedirs(os.path.dirname(page), exist_ok=True)
        with open(page, "w") as h:
            h.write("# The clock\n\n## Keeping\n\n- The clock keeps commit 3 ^clock-r7\n")
        self.reqs += ["t1302-r3", "t1302-r4"]
        said = self.brief(self.report())
        self.assertIn("its section: the one holding ^clock-r7 in %s" % page, said)
        self.assertIn("its section: ^clock-r8, on no spec page", said)

    def test_a_second_look_is_given_the_earlier_denials_and_what_changed(self):
        oid = self.report()
        self.deny(oid, self.fault(1, what="it pins the header"), self.fault(2, "can pass"))
        self.report(oid=oid, files={"tests/test_other.py": "y = 2\n"}, at=NOW + MIN)
        said = self.brief(oid)
        for words in ("look 2", "t1302-r1, exercises, at tests/test_clock.py:1: it pins the header",
                      "t1302-r2, can pass", "changed since the last look: tests/test_other.py", "`later`",
                      "it loses data (loses data)"):
            with self.subTest(words=words):
                self.assertIn(words, said)

    def test_a_denial_from_before_this_release_is_given_by_its_notes(self):
        oid = self.report()
        self.board.rule(self.vault, oid, "deny", "the old notes", "inspector", NOW, failed=["t1302-r1"])
        self.report(oid=oid, at=NOW + MIN)
        said = self.brief(oid)
        self.assertIn("failed t1302-r1: the old notes", said)
        self.assertIn("changed since the last look: it cannot be told", said)

    def test_only_the_inspector_s_own_reading_starts_the_ruling(self):
        oid = self.report(at=NOW)
        self.brief(oid, where="smiths")
        self.assertEqual(self.record("brief"), [])
        self.brief(oid)
        self.brief(oid)
        self.assertEqual([l["order"] for l in self.record("brief")], [oid])


class Settings(Inspected):
    def test_the_defaults_and_what_is_refused(self):
        import factory_config
        b = self.config().board
        self.assertEqual((b["answer_words"], tuple(b["second_look_denies"])), (500, EXCEPTIONS))
        for extra, words in (("answer_words = 10\n", "answer_words"), ('second_look_denies = ["ugly"]\n', "'ugly' is none of"),
                             ('strict_paths = { vault = ["Specs/"] }\n', "the vault's in board.vault_strict"),
                             ('vault_strict = ["/etc"]\n', "board.vault_strict"),
                             ('strict_paths = { alpha = ["store/"] }\n', "write `strict` in [spaces.<name>]"),
                             ('[spaces.eta_two]\nroom = "smiths"\nstrict = ["/etc"]\n', "spaces.eta_two.strict"),
                             ('[spaces.eta_two]\nroom = "smiths"\nstrict = "store"\n', "spaces.eta_two.strict")):
            self.write_config(CONFIG + BOARD + extra)
            with self.assertRaises(factory_config.ConfigError) as e:
                self.config()
            self.assertIn(words, str(e.exception))


if __name__ == "__main__":
    unittest.main()
