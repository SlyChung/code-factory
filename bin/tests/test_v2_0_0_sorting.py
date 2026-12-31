"""v2.0.0 (part 6, K4): what an older factory left unfinished, sorted (bin/sorting.py), and `factory check start` (bin/startcheck.py)."""
import io
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_takein as K  # noqa: E402
import board  # noqa: E402
import closing  # noqa: E402
import fleetcheck  # noqa: E402
import floor  # noqa: E402
import sorting  # noqa: E402
import startcheck  # noqa: E402
import takein  # noqa: E402
import together  # noqa: E402
from test_v2_0_0_takein import git, put, task  # noqa: E402


class Sorted(K.Base):
    def setUp(self):
        super().setUp()
        self.older(tasks=self.BUILT["tasks"] + [
            task("clock-t%d" % n, "clock-g1", state="ready", reqs=[("When a tick has observations, one commit.", ["clock-store-r1"])]) for n in (3, 4, 5)],
            more=self.BUILT["more"])
        self.cfg = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(self.cfg, self.old)
        self.vault = self.cfg.vault_dir

    def run_(self, *argv, who="planner"):
        out = []
        board.run(list(argv), self.cfg, who, 5000.0, out=out.append)
        return "\n".join(out)

    def ids(self):
        return [x["id"] for x in sorting.left(self.vault)]

    def a_task(self, title="One commit for a tick"):
        return self.run_("add", "task", "p2-ledger", title, "--component", "store").split()[0]


class TheSorting(Sorted):
    def test_the_pile_is_listed_to_anyone_and_nothing_is_written(self):
        was = git(self.vault, "rev-parse", "HEAD")
        got = self.run_("sort")
        self.assertEqual(self.ids(), ["clock-t3", "clock-t4", "clock-t5"])
        self.assertIn("0 of 3 sorted (0 closed), 3 left:", got)
        self.assertIn("task clock-t3 · The task clock-t3", got)
        self.assertEqual(git(self.vault, "rev-parse", "HEAD"), was)
        self.assertEqual(board.command_name(["sort"]), "sort list")
        board.may_run(self.cfg, "crew", "sort list")
        with self.assertRaises(board.Refused):
            board.may_run(self.cfg, "crew", "sort")
        board.may_run(self.cfg, "planner", "sort")

    def test_two_with_one_cause_go_into_one_task_and_one_is_closed(self):
        t = self.a_task()
        got = self.run_("sort", "clock-t3,clock-t4", "--into", t)
        self.assertIn("clock-t3, clock-t4: into %s; 1 left" % t, got)
        self.assertIn("no requirement of that task: clock-store-r1", got)
        item = board.load(self.vault).tasks[t]
        self.assertEqual(item["takes_up"], ["task clock-t3", "task clock-t4"])
        self.assertIn("takes up, of the older factory: clock-t3, clock-t4", "\n".join(item["log"]))
        self.assertIn("0 left", self.run_("sort", "clock-t5", "--close", "the spec | overtook it"))
        page = open(os.path.join(self.vault, sorting.PAGE), encoding="utf-8").read()
        self.assertIn("| `clock-t5` | The task clock-t5 | the spec \\| overtook it |", page)
        self.assertIn("| `clock-t3` | The task clock-t3 | [[%s]] |" % t, page)
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.assertIsNone(sorting.job(self.vault))

    def test_what_is_refused_writes_nothing(self):
        was = git(self.vault, "rev-parse", "HEAD")
        for argv, why in ((("clock-t9", "--close", "x"), "clock-t9 is nothing"), (("clock-t3",), "sort"), (("clock-t3", "--close", " "), "say why"),
                          (("clock-t3", "--into", "p2-t9"), "no task of the board"), (("clock-t3", "--into", "p2-t9", "--close", "x"), "sort"),
                          ((",", "--close", "x"), "sort"), (("back", "clock-t3", "--why", "x"), "the owner's")):
            with self.subTest(argv), self.assertRaisesRegex(board.Refused, why):
                self.run_("sort", *argv)
        self.assertEqual(git(self.vault, "rev-parse", "HEAD"), was)
        self.run_("sort", "clock-t3", "--close", "built")
        with self.assertRaisesRegex(board.Refused, "sorted already: closed: built"):
            self.run_("sort", "clock-t3", "--close", "again")

    def test_the_owner_puts_one_back(self):
        t = self.a_task()
        self.run_("sort", "clock-t3,clock-t4", "--into", t)
        self.run_("sort", "clock-t5", "--close", "overtaken")
        got = self.run_("sort", "back", "clock-t5", "--why", "it is still wanted", who="owner")
        self.assertIn("clock-t5 is to be sorted again; 1 left. It was: closed: overtaken", got)
        self.assertIn("the owner put it back: it is still wanted; it was closed: overtaken", self.run_("sort"))
        self.run_("sort", "back", "clock-t3", "--why", "another cause", who="owner")
        self.assertEqual(board.load(self.vault).tasks[t]["takes_up"], ["task clock-t4"])
        self.assertEqual(self.ids(), ["clock-t3", "clock-t5"])

    def test_no_phase_is_signed_open_until_nothing_is_left(self):
        with self.assertRaisesRegex(board.Refused, "p2 does not open yet: 3 things of the older factory's are not sorted"):
            self.run_("sign", "p2", "open", who="owner")
        self.run_("sort", "clock-t3,clock-t4,clock-t5", "--close", "built")
        try:
            self.run_("sign", "p2", "open", who="owner")
        except board.Refused as other:                       # what else a phase needs is its own
            self.assertNotIn("sorted", str(other))

    def test_a_suite_that_says_otherwise_later_waits_again(self):
        done = takein.read(self.vault)
        done["pile"].append(takein.suite_item("store", "3 tests fail"))
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.run_("sort", "suite of store", "--close", "known")
        self.assertNotIn("suite of store", self.ids())
        done["pile"][-1]["why"] = "its suite did not run"
        put(self.vault, takein.BEFORE, done)
        self.assertIn("suite of store", self.ids())

    def test_a_record_that_cannot_be_read_is_not_taken_for_an_empty_one(self):
        put(self.vault, sorting.SORTED, "{")
        with self.assertRaises(board.Unreadable):
            sorting.left(self.vault)
        with self.assertRaises(board.Unreadable):
            self.run_("sign", "p2", "open", who="owner")

    def test_a_factory_that_took_nothing_in(self):
        os.remove(os.path.join(self.vault, takein.BEFORE))
        self.assertEqual(self.run_("sort"), "no project was taken in")
        self.assertIsNone(sorting.job(self.vault))
        sorting.refuse_opening(self.vault, "p2")


class ThePlannersJob(Sorted):
    def jobs(self):
        return [(j["kind"], j["id"]) for j in floor.record_jobs(board.load(self.vault), "planner", config=self.cfg)]

    def test_it_comes_before_any_phase_and_each_session_has_its_own_name(self):
        self.assertEqual(self.jobs()[0], ("sorting", "sorting@3"))
        self.assertNotIn("phase", [k for k, _ in self.jobs()])
        self.assertEqual([j["kind"] for j in floor.planner_jobs(self.cfg, state={"first": ["2"]})], ["sorting"])
        self.assertIn("sorting", self.run_("jobs", "planner"))
        self.run_("sort", "clock-t3", "--close", "built")
        self.assertEqual(self.jobs()[0], ("sorting", "sorting@2"))
        self.run_("sort", "clock-t4,clock-t5", "--close", "built")
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        self.assertIn("sorting", floor.PLANNER_PROMPTS)

    def test_a_goal_with_only_what_was_sorted_into_it_is_still_planned(self):
        t = self.a_task()
        self.run_("sort", "clock-t3,clock-t4,clock-t5", "--into", t)
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        self.assertIs(board.load(self.vault).tasks[t]["sorted"], True)
        sorting.planned(self.vault, "2", 6000.0)
        self.assertNotIn(("phase", "phase@2"), self.jobs())
        self.assertIn(closing.board._goal_of(board.load(self.vault).tasks[t]), closing.planned_goals(board.load(self.vault)))


    def test_a_task_of_a_phase_that_is_open_keeps_its_goal_planned(self):
        t = self.a_task()
        path = os.path.join(self.vault, "Board", "record", "phases", "p2.json")
        with open(path, encoding="utf-8") as h:
            put(self.vault, os.path.relpath(path, self.vault), dict(json.load(h), opened="2026-02-04"))
        git(self.vault, "commit", "-qam", "x")
        self.run_("sort", "clock-t3", "--into", t)
        self.assertNotIn("sorted", board.load(self.vault).tasks[t])


class TheOnePage(Sorted):
    def page(self):
        with mock.patch("reachcheck.look", return_value=([], ["a path a program works out"])):
            return startcheck.page(self.cfg)

    def test_it_says_each_part_and_what_is_the_owners(self):
        got = self.page()
        self.assertEqual(list(got), ["Came in", "Not proven", "Stayed there", "Disagrees", "Red", "Yours to do"])
        text = "\n".join(startcheck.lines(got))
        for part in ("tasks: 4 there", "1 tasks: `factory board before", "the letters", "3 things", "`factory up`", "factory board sign p2 open"):
            self.assertIn(part, text)
        self.assertLess(len(text.split("\n")), 60)

    def test_red_is_each_suite_that_fails_or_never_ran(self):
        done = takein.read(self.vault)
        one = {"commit": "a", "exit": 1, "said": "", "ended": True, "tagged": {}, "unread": []}
        done["suites"] = {"store": dict(one, tests={"t.py::a": {"how": "failed", "tags": []}, "t.py::b": {"how": "passed", "tags": []}}),
                          "ledger": dict(one, exit=None, tests={}, none=True), "desk": dict(one, exit=4, tests={}, said="no such file")}
        done["judged"] = 1.0
        put(self.vault, takein.BEFORE, done)
        got = self.page()
        self.assertEqual(got["Red"], ["desk: its suite did not come to its end (exit 4): no such file",
                                      "ledger has no test command: nothing of it is proven here", "store: 1 of its 2 tests failed: t.py::a"])
        self.assertIn("ledger: give it its test command", "\n".join(got["Yours to do"]))

    def test_the_command_reads_and_writes_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("factory_config.load", return_value=self.cfg), mock.patch("reachcheck.look", return_value=([], [])):
            self.assertEqual(fleetcheck.main(["start"], out, err), 0, err.getvalue())
        self.assertIn("CAME IN", out.getvalue())
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")

    def test_the_tracker_gets_the_short_form(self):
        put_up, got = [], self.page()
        fake = types.SimpleNamespace(want_notice=lambda config, key, title, text: put_up.append((key, text)))
        with mock.patch.dict(sys.modules, tracker=fake):
            self.assertFalse(startcheck.notice(types.SimpleNamespace(tracker={}), got))
            self.assertTrue(startcheck.notice(types.SimpleNamespace(tracker={"adapter": "x"}), got))
        self.assertEqual(put_up[0][0], "start")
        self.assertIn("- `factory up`", put_up[0][1])
        self.assertLess(len(put_up[0][1].split("\n")), 25)

    def test_the_list_s_last_letter_carries_it_and_a_page_that_fails_stops_nothing(self):
        with mock.patch("reachcheck.look", return_value=([], [])):
            self.assertIn("CAME IN", together.start_page(self.cfg))
        with mock.patch("startcheck.page", side_effect=RuntimeError("x")):
            self.assertIn("Read `factory check start` first", together.start_page(self.cfg))


if __name__ == "__main__":
    unittest.main()
