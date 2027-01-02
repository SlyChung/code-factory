"""v2.0.0 (part 6, K4): what an older factory left unfinished, sorted (bin/sorting.py), and `factory check start` (bin/startcheck.py)."""
import copy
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

    def test_what_was_built_on_a_decision_goes_back_once_that_is_overturned(self):
        note = "Decisions/D-0003 Bells, Two.md"
        text = "---\ntype: decision\nby: vault\nby_default: true\nprovisional: %s\nconfirm_by: design\nmade: 2026-01-02T10:00\ntags: [decision]\n---\n\n# D-0003 Bells, Two\n"
        done = takein.read(self.vault)
        done["came"] = {"requirements": done["requirements"], "pile": done["pile"]}
        done["came"]["pile"] = done["pile"] = [{"id": "D-0003 Bells Two", "kind": "decision", "title": "D-0003 Bells, Two", "goal": None, "space": None,
                         "why": "it is provisional, and clock-t2 was built on it", "requirements": ["clock-store-r1"]}]
        put(self.vault, takein.BEFORE, done)
        put(self.vault, note, text % "true")
        git(self.vault, "add", ".")
        git(self.vault, "commit", "-qm", "x")
        t = self.a_task()
        self.run_("sort", "D-0003 Bells Two", "--into", t)
        self.assertEqual(sorting.taken_up(self.vault), {"D-0003 Bells Two": [t]})
        floor.overturned_pass(self.cfg, 6000.0)
        self.assertEqual(self.ids(), [])
        put(self.vault, note, text % "overturned")
        git(self.vault, "commit", "-qam", "x")
        floor.overturned_pass(self.cfg, 6100.0)
        self.assertEqual(self.ids(), ["D-0003 Bells Two"])
        self.assertIn("it was overturned, and clock-t2 was built on it", self.run_("sort"))
        self.assertIn("the kit put it back: it was overturned", self.run_("sort") + open(os.path.join(self.vault, sorting.PAGE), encoding="utf-8").read())
        self.run_("sort", "D-0003 Bells Two", "--into", self.a_task("Three bells"))
        floor.overturned_pass(self.cfg, 6200.0)
        self.assertEqual(self.ids(), [], "once")
        done = takein.read(self.vault)
        done["judged"] = None                     # a suite that was held is run later, and all is judged anew
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        takein.suites(self.cfg, run=lambda c, name, s: {"commit": "a", "exit": 0, "ended": True, "tests": {"t": {"tags": [], "how": "passed"}}})
        floor.overturned_pass(self.cfg, 6300.0)
        self.assertNotIn("D-0003 Bells Two", self.ids(), "once, whatever is judged anew")
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")

    def test_a_link_in_a_title_or_a_reason_is_words_there(self):
        self.run_("sort", "clock-t5", "--close", "overtaken by [[clock-t9|that one]]")
        with open(os.path.join(self.vault, sorting.PAGE), encoding="utf-8") as h:
            self.assertIn("| overtaken by clock-t9\\|that one |", h.read())

    def test_a_requirement_its_tests_prove_is_held_no_more_by_a_task_that_was_closed(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["requirements"][rid].update(state="not proven", why="clock-t3, clock-t4 says otherwise", open=["clock-t3", "clock-t4"], tests=[], free={"state": "proven", "tests": ["test_store.py::test_one"], "item": None})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        state = lambda: takein.read(self.vault)["requirements"][rid]          # noqa: E731
        self.run_("sort", "clock-t3", "--close", "built and proven")
        self.assertEqual(state()["state"], "not proven")
        self.run_("sort", "clock-t4", "--close", "built and proven")
        self.assertEqual((state()["state"], state()["tests"], state().get("why")), ("proven", ["test_store.py::test_one"], None))
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.run_("sort", "back", "clock-t4", "--why", "it is not", who="owner")
        self.assertEqual((state()["state"], state()["why"]), ("not proven", "clock-t3, clock-t4 says otherwise"))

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
        self.run_("sort", "suite of store", "--close", "known")
        done["pile"][-1].update(why="its suite did not run: 1 error in 0.13s", mark="its suite did not run")
        put(self.vault, takein.BEFORE, done)
        self.assertNotIn("suite of store", self.ids(), "its last lines alone differ")
        done["pile"][-1]["requirements"] = ["clock-store-r1"]
        put(self.vault, takein.BEFORE, done)
        self.assertIn("suite of store", self.ids(), "it leaves one unproven that it did not before")
        self.run_("sort", "suite of store", "--close", "known")
        self.assertNotIn("suite of store", self.ids())

    def test_a_suite_closed_in_one_go_with_the_task_that_adds_to_it_waits_again(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["pile"].append(takein.suite_item("store", "3 tests fail"))
        done["requirements"][rid].update(state="not proven", why="x", open=["clock-t3"], tests=[], free={"state": "not proven", "why": "y", "tests": [], "item": None, "suites": ["store"]})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.run_("sort", "suite of store,clock-t3", "--close", "known")
        self.assertEqual(sorting.read(self.vault)["items"]["suite suite of store"]["about"], [], "what it was closed as, and no more")
        self.assertIn("suite of store", self.ids(), "nobody was asked of that requirement")

    def test_a_failure_that_is_new_asks_again_of_what_was_sorted(self):
        done, t = takein.read(self.vault), self.a_task()
        done["pile"].append({"id": "clock-store", "kind": "change", "title": "x", "goal": None, "space": None, "why": "waits", "requirements": ["clock-store-r1"]})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.run_("sort", "clock-store,clock-t4", "--close", "not wanted")
        self.run_("sort", "clock-t3,clock-t5", "--into", t)
        for x in done["pile"]:
            if x["id"] != "clock-t5":
                x["fails"] = ["clock-store-r1"]
        put(self.vault, takein.BEFORE, done)
        self.assertEqual(sorted(self.ids()), ["clock-store", "clock-t3"], "one closed as an older task leaves the requirement on the list by itself")
        self.run_("sort", "clock-store", "--close", "known")
        self.run_("sort", "clock-t3", "--into", t)
        self.assertEqual(self.ids(), [])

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


class WhatBecomesOfTheTask(Sorted):
    def text(self):
        with open(os.path.join(self.vault, sorting.PAGE), encoding="utf-8") as h:
            return h.read()

    def left_by(self, how, to=None, why="one cause"):
        """The task's leaving, as closing writes it."""
        rec = board.load(self.vault)
        item = json.loads(json.dumps(rec.tasks[self.t]))
        item["left"] = {"how": how, "to": to, "why": why, "by": "planner", "at": 1}
        out = [("tasks", item)]
        if to:
            there = json.loads(json.dumps(rec.tasks[to]))
            closing._takes_up(rec, self.t, there)
            out.append(("tasks", there))
        board._save_many(self.vault, rec, out, "planner", 5500.0, how, {"into": to})

    def setUp(self):
        super().setUp()
        self.t, self.other = self.a_task(), self.a_task("Another")
        self.run_("sort", "clock-t3", "--into", self.t)

    def test_one_merged_or_moved_is_followed_to_the_task_that_has_its_work(self):
        self.left_by("merged", self.other)
        self.assertIn("| `clock-t3` | The task clock-t3 | [[%s]] |" % self.other, self.text())
        self.assertEqual(board.load(self.vault).tasks[self.other]["takes_up"], ["task clock-t3"])
        with self.assertRaisesRegex(board.Refused, "sorted already: into %s" % self.other):
            self.run_("sort", "clock-t3", "--close", "x")
        self.run_("sort", "back", "clock-t3", "--why", "another cause", who="owner")
        self.assertEqual(board.load(self.vault).tasks[self.other]["takes_up"], [])

    def test_one_dropped_shows_what_it_took_up_as_closed(self):
        self.left_by("dropped", why="nobody wants it")
        row = "| `clock-t3` | The task clock-t3 | %s was dropped: nobody wants it |" % self.t
        self.assertIn(row, self.text().split("## Taken up")[0])
        self.assertIn("1 of 3 sorted (1 closed), 2 left", self.run_("sort"))
        with mock.patch("reachcheck.look", return_value=([], [])):
            self.assertIn("read what was closed", "\n".join(startcheck.page(self.cfg)["Yours to do"]))

    def test_a_task_dropped_holds_no_requirement_of_what_it_took_up(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["requirements"][rid].update(state="not proven", why="clock-t3 says otherwise", open=["clock-t3"], tests=[], free={"state": "proven", "tests": ["test_store.py::test_one"], "item": None})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.left_by("dropped")
        self.assertEqual(takein.read(self.vault)["requirements"][rid]["state"], "proven")
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")

    def test_a_requirement_proven_there_stays_so_when_the_task_that_listed_it_is_dropped(self):
        import specreqs
        done, rid = takein.read(self.vault), "clock-store-r1"
        spec = specreqs.read(self.vault)
        done["requirements"][rid].update(state="proven", tests=["test_store.py::test_one"], says=specreqs.digest(spec[rid]))
        done["requirements"][rid].pop("why", None)
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.run_("add", "requirement", self.t, "--spec", rid)
        say = lambda: specreqs.show(board.load(self.vault), rid, spec, vault=self.vault)          # noqa: E731
        self.assertIn("not proven: open on %s" % self.t, say()[0])
        self.left_by("dropped")
        self.assertEqual(say()[0], "%s · proven" % rid)
        rec = board.load(self.vault)
        rec.tasks[self.t]["left"].update(how="moved", to=self.other)          # that one is still to build it
        self.assertEqual(specreqs.show(rec, rid, spec, vault=self.vault)[0], "%s · not proven" % rid)
        rec.tasks[self.t].pop("left")
        rec.tasks[self.t].update(front=dict(rec.tasks[self.t]["front"], state="done"), nobody="no fault")
        self.assertEqual(specreqs.show(rec, rid, spec, vault=self.vault)[0], "%s · proven" % rid)
        self.assertIn("tasks: %s" % self.t, say())
        self.cfg.version_one = [rid]
        import projectversion
        self.assertEqual([p for _, _, p in projectversion.needs(self.cfg, board.load(self.vault))], [True])

    def test_what_one_task_proved_waits_for_what_the_others_take_up(self):
        import specreqs
        one, two = self.t, self.other
        rid = next(i for i, r in takein.read(self.vault)["requirements"].items() if {"clock-t3", "clock-t4"} <= set(r.get("open") or []))
        self.run_("sort", "clock-t5", "--into", one)
        self.run_("sort", "clock-t4", "--into", two)
        rec, spec = board.load(self.vault), specreqs.read(self.vault)
        done = {one}
        with mock.patch.object(specreqs, "record", lambda *a: {"id": rid, "state": "proven", "tests": ["a"], "tasks": [one], "open": [], "orders": [], "commit": "abc"}), \
                mock.patch.object(closing.Standing, "done", lambda st, t: t in done):
            self.assertEqual(specreqs.stands_now(rec, self.vault, rid, spec)["state"], "not proven: clock-t4, of the older factory, is still to be done")
            done.add(two)
            self.assertEqual(specreqs.stands_now(rec, self.vault, rid, spec)["state"], "proven")
            kept = takein.read(self.vault)
            kept["pile"].append({"id": "clock-store", "kind": "change", "title": "A change", "goal": None, "space": None, "why": "x", "requirements": [rid]})
            put(self.vault, takein.BEFORE, kept)
            git(self.vault, "commit", "-qam", "x")
            self.assertEqual(specreqs.stands_now(rec, self.vault, rid, spec)["state"], "not proven: clock-store, of the older factory, is still to be done")
            self.run_("sort", "clock-store", "--into", self.a_task("Three"))
            self.assertIn("clock-store, of", specreqs.stands_now(board.load(self.vault), self.vault, rid, spec)["state"])
            done.add(sorting.read(self.vault)["items"]["change clock-store"]["to"][0])
            self.assertEqual(specreqs.stands_now(board.load(self.vault), self.vault, rid, spec)["state"], "proven")
            kept = takein.read(self.vault)
            kept["pile"].append({"id": rid, "kind": "requirement", "title": "It fails", "goal": None, "space": None, "why": "x", "requirements": [rid]})
            next(x for x in kept["pile"] if x["id"] == "clock-t4")["fails"] = ["tests/test_store.py::test_new"]
            put(self.vault, takein.BEFORE, kept)
            git(self.vault, "commit", "-qam", "x")
            self.assertIn("clock-t4", [x["id"] for x in sorting.left(self.vault)])
            self.assertEqual(specreqs.stands_now(board.load(self.vault), self.vault, rid, spec)["state"], "not proven: clock-t4, %s, of the older factory, are still to be done" % rid)

    def test_a_goal_signed_off_there_stays_so_once_what_spoke_of_it_is_worked(self):
        import specreqs
        done, rid = takein.read(self.vault), "p1-clock-r1"
        bare = {"state": "not proven", "why": takein.NO_TEST, "tests": []}
        done["requirements"][rid].update(bare, over=True, why="clock-t3 says otherwise", open=["clock-t3"], free=dict(bare, item=None))
        put(self.vault, takein.BEFORE, done)
        rec = board.load(self.vault)
        self.assertIn("says otherwise", specreqs.taken_in(self.vault, rid, rec=rec)["state"])
        with mock.patch.object(sorting, "worked", return_value=True):
            self.assertIsNone(specreqs.taken_in(self.vault, rid, rec=rec), "as where nothing spoke of it")

    def test_one_whose_task_was_closed_with_no_order_was_done_by_nobody(self):
        self.run_("set", self.t, "state=done", "why=no fault", who="owner")
        self.assertIn("| `clock-t3` | The task clock-t3 | %s was closed with no order: no fault |" % self.t, self.text().split("## Taken up")[0])
        self.assertIn("(1 closed)", self.run_("sort"))
        board.change(self.vault, self.t, {"state": "open"}, "owner", 5700.0)
        self.assertIn("| `clock-t3` | The task clock-t3 | [[%s]] |" % self.t, self.text(), "it is worked again")
        board.change(self.vault, self.t, {"state": "done"}, "owner", 5800.0)
        self.assertIn("| `clock-t3` | The task clock-t3 | [[%s]] |" % self.t, self.text(), "and done by somebody, whatever its log said once")

    def test_one_given_an_order_after_it_was_closed_is_worked_again(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["requirements"][rid].update(state="not proven", why="x", open=["clock-t3"], tests=[], free={"state": "proven", "tests": ["t.py::a"], "item": None})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        state = lambda: (takein.read(self.vault)["requirements"][rid]["state"], "| `clock-t3` | The task clock-t3 | [[%s]] |" % self.t in self.text())          # noqa: E731
        self.run_("set", self.t, "state=done", "why=no fault", who="owner")
        self.assertEqual(state(), ("proven", False))
        rec = board.load(self.vault)
        board.put_floor_orders(self.vault, {board.naming.order(board.next_number(rec, "orders"), "code", self.t): {"task": self.t, "room": "shop", "stage": "issued"}}, 5800.0)
        self.assertEqual(state(), ("not proven", True))

    def test_one_closed_as_it_is_given_to_another_agent_holds_nothing_either(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["requirements"][rid].update(state="not proven", why="x", open=["clock-t3"], tests=[], free={"state": "proven", "tests": ["t.py::a"], "item": None})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        self.run_("set", self.t, "owner=vault", "component=vault", "state=done", "why=no fault", who="owner")
        self.assertEqual(takein.read(self.vault)["requirements"][rid]["state"], "proven")
        self.assertIn("%s was closed with no order: no fault" % self.t.replace("-shop", "-vault"), self.text())

    def test_an_older_task_says_nothing_more_once_what_took_it_up_is_done(self):
        import specreqs
        done, rid, spec = takein.read(self.vault), "clock-store-r1", specreqs.read(self.vault)
        done["requirements"][rid] = {"state": "proven", "by": [], "tests": ["t.py::a"], "commits": [], "says": specreqs.digest(spec[rid])}
        takein.beside(done["requirements"][rid], ["clock-t3"], None, None)
        put(self.vault, takein.BEFORE, done)
        say = lambda: specreqs.show(board.load(self.vault), rid, spec, vault=self.vault)[0]          # noqa: E731
        self.assertIn("not proven: clock-t3 says otherwise", say())
        with mock.patch.object(closing.Standing, "done", lambda st, task: task == self.t):
            self.assertEqual(say(), "%s · proven" % rid)

    def test_a_change_the_vault_took_out_is_no_reason_any_more(self):
        import specreqs
        done, rid, spec = takein.read(self.vault), "clock-store-r1", specreqs.read(self.vault)
        done["requirements"][rid] = {"state": "not proven", "why": takein.UNBUILT, "by": [], "tests": [], "commits": [], "says": "another", "waits": True, "open": []}
        put(self.vault, takein.BEFORE, done)
        self.assertEqual(specreqs.taken_in(self.vault, rid, spec[rid])["state"], specreqs.SINCE)
        done["requirements"][rid]["says"] = specreqs.digest(spec[rid])
        put(self.vault, takein.BEFORE, done)
        self.assertIn(takein.UNBUILT, specreqs.taken_in(self.vault, rid, spec[rid])["state"])

    def test_a_renaming_reaches_the_record_and_the_page_of_it(self):
        board.change(self.vault, self.t, {"owner": "planner"}, "planner", 5600.0)
        new = [t for t in board.load(self.vault).tasks if t.endswith("planner")][0]
        self.assertNotEqual(new, self.t)
        self.assertEqual(sorting.read(self.vault)["items"]["task clock-t3"]["to"], [new])
        self.assertIn("[[%s]]" % new, self.text())


class ThePlannersJob(Sorted):
    def test_its_charter_has_the_job_and_the_command(self):
        with open(os.path.join(takein.KIT, "agents", "planner", "charter.md"), encoding="utf-8") as h:
            jobs, writes = h.read().split("## What you write")
        self.assertIn("- a sorting job:", jobs)
        self.assertIn("`sort`", writes.split("##")[0])

    def jobs(self):
        return [(j["kind"], j["id"]) for j in floor.record_jobs(board.load(self.vault), "planner", config=self.cfg)]

    def test_it_comes_before_any_phase_and_each_session_has_its_own_name(self):
        self.assertRegex(" ".join(self.jobs()[0]), "^sorting sorting@3-[0-9a-f]{6}$")
        self.assertNotIn("phase", [k for k, _ in self.jobs()])
        self.assertEqual([j["kind"] for j in floor.planner_jobs(self.cfg, state={"first": ["2"]})], ["sorting"])
        with mock.patch.object(floor, "spec_jobs", lambda config, seen: [{"id": "spec@1", "kind": "spec", "settled_at": 1}]):
            self.assertEqual([j["kind"] for j in floor.planner_jobs(self.cfg, state={"first": ["2"]})], ["sorting"], "no spec job plans a phase before it")
        self.assertIn("sorting", self.run_("jobs", "planner"))
        self.run_("sort", "clock-t3", "--close", "built")
        self.assertRegex(" ".join(self.jobs()[0]), "^sorting sorting@2-[0-9a-f]{6}$")
        self.run_("sort", "clock-t4,clock-t5", "--close", "built")
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        self.assertIn("sorting", floor.PLANNER_PROMPTS)

    def test_the_phases_of_a_project_taken_in_are_planned_one_at_a_time(self):
        rec = board.load(self.vault)
        phases = lambda: [j["phase"] for j in floor.sorting_jobs(self.cfg, rec, floor.phase_jobs(rec, ["11"]))[1] if j["kind"] == "phase"]        # noqa: E731
        two = next(g for g in rec.goals.values() if str(g["front"]["phase"]) == "2")
        for n in ("2b", "10", "11"):
            rec.phases[board.phase_id(n)] = {"id": board.phase_id(n), "number": n, "opened": None, "closed": None}
            if n != "11":
                rec.goals["p%s-x" % n] = dict(copy.deepcopy(two), id="p%s-x" % n, front=dict(two["front"], id="p%s-x" % n, phase=n, state="planned"))
        rec.phases[board.phase_id("1")] = {"id": board.phase_id("1"), "number": "1", "opened": None, "closed": None}
        rec.goals["p1-x"] = dict(copy.deepcopy(two), id="p1-x", front=dict(two["front"], id="p1-x", phase="1", state="accomplished"))
        with mock.patch.object(sorting, "job", return_value=None):
            self.assertEqual(phases(), ["11", "2"], "the install's own word, and the first")
            rec.phases[board.phase_id("2")]["opened"] = "2026-02-04"
            self.assertIn("2b", phases())
            self.assertNotIn("10", phases())
            with mock.patch.object(sorting, "before", return_value=None):
                self.assertIn("10", phases())

    def test_a_session_that_leaves_as_many_as_it_took_off_gives_the_job_another_name(self):
        done, rid = takein.read(self.vault), "clock-store-r1"
        done["requirements"][rid].update(state="not proven", why="x", open=["clock-t3"], tests=[], free={"state": "not proven", "why": "y", "tests": [], "item": "y"})
        put(self.vault, takein.BEFORE, done)
        git(self.vault, "commit", "-qam", "x")
        was = self.jobs()[0][1]
        self.run_("sort", "clock-t3", "--close", "built")
        self.assertEqual(sorted(self.ids()), ["clock-store-r1", "clock-t4", "clock-t5"])
        self.assertNotEqual(self.jobs()[0][1], was, "the kit takes a job that keeps its name for one nobody did")

    def test_a_goal_with_only_what_was_sorted_into_it_is_still_planned(self):
        t = self.a_task()
        self.run_("sort", "clock-t3,clock-t4,clock-t5", "--into", t)
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        self.assertIs(board.load(self.vault).tasks[t]["sorted"], True)
        sorting.planned(self.vault, "2", 6000.0)
        self.assertNotIn(("phase", "phase@2"), self.jobs())
        self.assertIn(closing.board._goal_of(board.load(self.vault).tasks[t]), closing.planned_goals(board.load(self.vault)))

    def test_a_goal_that_a_job_planned_stays_planned_when_something_more_is_sorted_into_it(self):
        t = self.a_task()
        self.run_("sort", "clock-t3,clock-t4", "--into", t)
        sorting.planned(self.vault, "2", 6000.0)
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        new = self.a_task("Another")
        self.run_("sort", "clock-t5", "--into", new)
        rec = board.load(self.vault)
        self.assertNotIn("sorted", rec.tasks[new])
        self.assertIn("p2-ledger", closing.planned_goals(rec))
        was = git(self.vault, "rev-parse", "HEAD")
        sorting.planned(self.vault, "2", 7000.0)
        self.assertEqual(git(self.vault, "rev-parse", "HEAD"), was, "nothing new, nothing written")

    def test_a_goal_another_job_planned_is_planned_still_when_something_is_sorted_into_its_task(self):
        self.run_("sort", "clock-t3,clock-t4,clock-t5", "--close", "built")
        t = self.a_task()
        sorting.planned(self.vault, None, 6000.0)             # a spec job's end, or one of a session cut short
        self.run_("sort", "back", "clock-t3", "--why", "not built", who="owner")
        self.run_("sort", "clock-t3", "--into", t)
        self.assertNotIn("sorted", board.load(self.vault).tasks[t])
        self.assertIn("p2-ledger", closing.planned_goals(board.load(self.vault)))

    def test_a_task_whose_sorting_was_cut_short_is_no_plan_of_its_goal(self):
        t = self.a_task()
        sorting.planned(self.vault, None, 6000.0)             # another job's end, before the sorting is taken up again
        self.run_("sort", "clock-t3,clock-t4,clock-t5", "--into", t)
        self.assertEqual(self.jobs(), [("phase", "phase@2")])

    def test_a_task_added_in_the_sorting_that_takes_nothing_up_is_no_plan(self):
        self.a_task("Another")
        self.run_("sort", "clock-t3,clock-t4", "--into", self.a_task())
        self.run_("sort", "clock-t5", "--close", "built")
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        sorting.planned(self.vault, None, 6000.0)
        self.assertEqual(self.jobs(), [("phase", "phase@2")])
        sorting.planned(self.vault, "2", 6000.0)
        self.assertEqual(self.jobs(), [])

    def test_a_task_carried_into_the_phase_is_part_of_its_plan(self):
        t = self.a_task()
        self.run_("sort", "clock-t3", "--into", t)
        real = closing.homes
        with mock.patch.object(closing, "homes", lambda rec, on=(): dict(real(rec), **{t: "p2-ledger"})), \
                mock.patch.object(board, "_goal_of", lambda item: "p1-clock"):
            sorting.planned(self.vault, "2", 6000.0)
        self.assertEqual(board.load(self.vault).tasks[t]["sorted"], "planned")
        self.assertEqual(sorting.read(self.vault)["planned"], ["p2-ledger"])

    def test_nothing_goes_into_a_task_done_with_no_order(self):
        t = self.a_task()
        board.change(self.vault, t, {"state": "done", "why": "no fault"}, "owner", 5500.0)
        with self.assertRaisesRegex(board.Refused, "sort: %s is done" % t):
            self.run_("sort", "clock-t3", "--into", t)

    def test_nothing_goes_into_a_task_that_may_be_dropped(self):
        t = self.a_task()
        with mock.patch.object(closing, "drop_asked", lambda rec, tid: "q7"), self.assertRaisesRegex(board.Refused, "sort: the vault is being asked whether %s" % t):
            self.run_("sort", "clock-t3", "--into", t)

    def in_the_record(self, rel, **change):
        path = os.path.join(self.vault, "Board", "record", rel)
        with open(path, encoding="utf-8") as h:
            item = json.load(h)
        put(self.vault, os.path.relpath(path, self.vault), dict(item, **change))
        git(self.vault, "commit", "-qam", "x")

    def test_nothing_goes_into_a_goal_signed_off_or_a_phase_closed(self):
        t = self.a_task()
        rel = os.path.relpath(os.path.join(self.vault, board.load(self.vault).rel["p2-ledger"]), os.path.join(self.vault, "Board", "record"))
        front = board.load(self.vault).goals["p2-ledger"]["front"]
        self.in_the_record(rel, front=dict(front, state="accomplished"))
        with self.assertRaisesRegex(board.Refused, "%s is in p2-ledger, which is signed off: add the task under a goal of a phase still to come" % t):
            self.run_("sort", "clock-t3", "--into", t)
        self.in_the_record(rel, front=front)
        self.in_the_record("phases/p2.json", opened="2026-02-04", closed="2026-02-05")
        with self.assertRaisesRegex(board.Refused, "%s is in p2, which is closed" % t):
            self.run_("sort", "clock-t3", "--into", t)
        self.assertEqual(len(self.ids()), 3)

    def test_a_task_of_a_phase_that_is_open_keeps_its_goal_planned(self):
        path = os.path.join(self.vault, "Board", "record", "phases", "p2.json")
        with open(path, encoding="utf-8") as h:
            put(self.vault, os.path.relpath(path, self.vault), dict(json.load(h), opened="2026-02-04"))
        git(self.vault, "commit", "-qam", "x")
        t = self.a_task()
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

    def test_a_phase_finished_there_is_not_the_one_to_open(self):
        at = os.path.join(self.vault, "Board", "record", "phases", "p1.json")
        with open(at) as h:
            first = json.load(h)
        put(self.vault, os.path.relpath(at, self.vault), dict(first, opened=None, closed=None))          # its goals signed off, and nobody closed it
        put(self.vault, "Board/record/phases/p1b.json", dict(first, id="p1b", number="1b", opened=None, closed=None))          # and one with no goal, which nobody plans
        git(self.vault, "add", ".")
        git(self.vault, "commit", "-qam", "x")
        self.assertIn("sign p2 open", self.page()["Yours to do"][-1])

    def test_red_is_each_suite_that_fails_or_never_ran(self):
        done = takein.read(self.vault)
        one = {"commit": "a", "exit": 1, "ended": True, "tagged": {}, "unread": []}
        done["suites"] = {"store": dict(one, tests={"t.py::a": {"how": "failed", "tags": []}, "t.py::b": {"how": "passed", "tags": []}}),
                          "ledger": dict(one, exit=None, tests={}, none=True), "chime": dict(one, exit=0, tests={}, blind=True, log="/x/chime.log"), "desk": dict(one, exit=4, tests={}, log="/x/desk.log"),
                          "bell": dict(one, tests={"t.py::a": {"how": "passed", "tags": []}}, log="/x/bell.log", unread=["t.py", "u.py"])}
        done["judged"] = 1.0
        put(self.vault, takein.BEFORE, done)
        got = self.page()
        self.assertEqual(got["Red"], ["bell: no test of it fails, and its command ends with exit 1. Its log: /x/bell.log",
                                      "bell: files whose tags are no plain text were not run: u.py",
                                      "chime: %s. Its log: /x/chime.log" % (takein.BLIND % (0, "chime")), "desk: its suite did not come to its end (exit 4). Its log: /x/desk.log",
                                      "ledger has no test command: nothing of it is proven here", "store: 1 of its 2 tests failed: t.py::a"])
        self.assertIn("ledger: give it its test command", "\n".join(got["Yours to do"]))

    def test_what_was_signed_off_there_and_never_tested_is_counted_apart(self):
        done = takein.read(self.vault)
        rid = sorted(done["requirements"])[0]
        for i, r in done["requirements"].items():
            r.pop("over", None)
            r.update({"state": "not proven", "why": takein.NO_TEST}, **({"over": True} if i == rid else {}))
        put(self.vault, takein.BEFORE, done)
        got, n = self.page(), len(done["requirements"])
        self.assertEqual(got["Not proven"][0], "%d of %s" % (n - 1, startcheck.count(n, "requirement")))
        self.assertIn("not counted: 1 requirement of goals signed off there, which no test showed: %s" % rid, got["Not proven"])
        self.assertIn("requirements now: %d, 0 proven, %d not, 1 of goals signed off there, which no test showed" % (n, n - 1), got["Came in"])

    def test_the_command_reads_and_writes_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("factory_config.load", return_value=self.cfg), mock.patch("reachcheck.look", return_value=([], [])):
            self.assertEqual(fleetcheck.main(["start"], out, err), 0, err.getvalue())
        self.assertIn("CAME IN", out.getvalue())
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")

    def test_the_tracker_gets_the_short_form(self):
        put_up, got = [], self.page()
        sent = []
        fake = types.SimpleNamespace(want_notice=lambda config, key, title, text: put_up.append((key, text)), start_pass=lambda config, now: sent.append(now))
        with mock.patch.dict(sys.modules, tracker=fake):
            self.assertFalse(startcheck.notice(types.SimpleNamespace(tracker={}), got))
            with mock.patch("outgoing.refusal", return_value=None):
                self.assertTrue(startcheck.notice(types.SimpleNamespace(tracker={"adapter": "x"}), got))
        self.assertEqual((put_up[0][0], len(sent)), ("start", 1), "sent from here: no watcher runs yet")
        self.assertIn("- `factory up`", put_up[0][1])
        self.assertLess(len(put_up[0][1].split("\n")), 25)

    def test_no_path_of_this_machine_goes_up_and_the_rest_does(self):
        import outgoing
        got = {"Came in": ["from /" + "home/someone/old/vault, at abc", "x"], "Red": ["store: 1 of its 3 tests failed"], "Yours to do": ["`factory up`"]}
        put_up = []
        with mock.patch("tracker.want_notice", lambda config, key, title, text: put_up.append(text)), mock.patch("tracker.start_pass"), mock.patch.object(
                self.cfg, "tracker", {"adapter": "x"}, create=True):
            startcheck.notice(self.cfg, got)
        self.assertIsNone(outgoing.refusal(self.cfg, put_up[0]))
        self.assertIn("Came in: on the whole page alone\nRed: store: 1 of its 3 tests failed", put_up[0])
        self.assertIn("- `factory up`", put_up[0])

    def test_half_a_secret_does_not_go_up(self):
        secret = "q" * 21
        refusal = lambda text: "a secret" if secret in text else None          # noqa: E731
        rows = {"Red": ["store: its suite did not come to its end (exit 1)" + startcheck.WORDS + "x" * 290 + secret[:8]], "Yours to do": ["x" * 290 + " " + secret]}
        out = startcheck.short(rows, refusal)
        self.assertNotIn("qq", out)
        self.assertIn("Red: store: its suite did not come to its end (exit 1)\n", out)

    def test_it_comes_down_once_the_watcher_runs(self):
        import fleetwatch
        import tracker
        tracker.want_notice(self.cfg, startcheck.NOTICE, "The factory is ready to start", "x")
        with mock.patch.object(tracker, "start_pass", lambda config, now: []):
            fleetwatch.tracker_pass(self.cfg, 6000.0)
        post = tracker.read(tracker.posts_path(self.cfg))["posts"].get(startcheck.NOTICE)
        self.assertTrue(post is None or post.get("down"))

    def test_the_list_s_last_letter_carries_it_and_a_page_that_fails_stops_nothing(self):
        with mock.patch("reachcheck.look", return_value=([], [])):
            self.assertIn("CAME IN", together.start_page(self.cfg))
        with mock.patch("startcheck.page", side_effect=RuntimeError("x")):
            self.assertIn("Read `factory check start` first", together.start_page(self.cfg))


if __name__ == "__main__":
    unittest.main()
