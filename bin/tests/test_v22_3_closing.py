#!/usr/bin/env python3
"""v22.3 (K7): closing a phase and rolling over what is left; and the whole of it once, an invented phase from its plan to
its close, with a punch list that goes over its limit on the way.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_closing.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, HOUR, R1, R2 = P.NOW, P.MIN, P.HOUR, P.R1, P.R2


class Closing(C.Checking):
    def checked(self):
        """The phase's check, run and ended with no finding."""
        oid = self.under_way()
        self.ended(oid)
        self.follow(NOW + HOUR)

    def closes(self, n="5"):
        self.sign("close", n)
        return self.sign("close", n, "--confirm")


class EachRefusal(Closing):
    def left(self, words):
        return self.no(words, "owner", "sign", "5", "close")

    def test_it_names_what_is_left_until_nothing_is(self):
        self.left("2 must-finish tasks not confirmed: shop-t1, shop-t2")
        self.left("the phase check has not run")
        self.left("no goal of a later phase is named to receive shop-t20, shop-t21")
        self.cmd("owner", "list", "shop-t2", "punch")
        self.left("a goal's requirement has no must-finish task: " + R2)
        self.cmd("planner", "list", "shop-t2", "must", "--for", R2)
        self.write_config(P.CONFIG + "punch_limit = 1\n")
        self.follow()
        self.left("the punch list holds 2, over its limit of 1")
        self.write_config(P.CONFIG)
        self.checked()
        why = self.left("no goal of a later phase is named to receive")
        self.assertNotIn("check", why)
        self.assertIn("carry@5", self.jobs("list"))
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.assertEqual(self.jobs("list"), [])
        self.closes()
        self.assertIsNotNone(self.p()["closed"])

    def test_a_blocking_finding_and_an_order_under_way(self):
        oid = self.under_way()
        self.item(oid, "goal:shop-g1", findings=[self.fault("blocks", breaks=R1)])
        self.ended(oid)
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.left("1 must-finish task not confirmed: shop-t22 (the phase check found shop-t22)")
        self.confirmed("shop-t22")
        w = self.work(self.a, "smiths")
        self.board.pick(self.vault, w, "smiths", NOW)
        self.assertIn("carried: %s to shop-g2; %s goes on (smiths)" % (self.a, w), self.sign("close", "5"))
        self.closes()
        self.assertEqual(self.o(w)["status"], "picked")
        self.rule(self.reported(w))
        self.board.derive(self.vault, NOW)
        self.assertTrue(self.closing.of(self.rec()).done(self.a))

    def test_the_receiver_is_an_unfinished_goal_of_a_later_phase(self):
        for goal in ("shop-g1", "clock-g1", "shop-g9"):
            self.no("carry: --to names an unfinished goal", "planner", "carry", "5", "--to", goal)
        self.no("is not the", "keeper", "carry", "5", "--to", "shop-g2")

    def test_only_the_owner_signs_and_he_reads_it_before_he_confirms(self):
        self.cmd("planner", "drop", self.b, "--why", "nobody will use it")
        self.cmd("planner", "add", "task", "shop-t24", "shop-g1", "a till", "--component", "gamma")
        self.cmd("planner", "move", "shop-t24", "--to", "shop-t9", "--why", "it covers it")
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.no("is not the planner's", "planner", "sign", "5", "close")
        before = self.snapshot()
        said = self.sign("close")
        self.assertEqual(self.snapshot(), before, "shown, and nothing signed")
        for words in ("carried: %s to shop-g2" % self.a, "%s: dropped: nobody will use it" % self.b,
                      "shop-t24: moved (shop-t9): it covers it", "only by its tests: goal:shop-g1",
                      "factory board sign 5 close --confirm"):
            self.assertIn(words, said)
        self.assertIn("5: close, signed by owner", self.sign("close", "5", "--confirm"))


class RolledOver(Closing):
    def setUp(self):
        super().setUp()
        self.cmd("planner", "list", "shop-t9", "must", "--for", "shop-g2-r1")
        self.board.add_phase(self.vault, "7", "owner", NOW)
        self.board.add_goal(self.vault, "shop-g3", "The shop, part 7", "planner", NOW, phase="7")
        self.board.add_requirement(self.vault, "shop-g3", "A clock comes back", "planner", NOW)
        self.task("shop-t8", "beta", goal="shop-g3", needed="shop-g3-r1")

    def test_a_carried_task_is_its_receiving_goal_s_everywhere(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("planner", "carry", self.b, "--to", "shop-g3")
        self.closes()
        line = "carried forward:: [[%s]] - left on the punch list when phase 5 closed · to [[shop-g2]]" % self.a
        with open(os.path.join(self.vault, self.rec().goals["shop-g1"]["note"])) as h:
            self.assertIn(line, h.read())
        self.assertEqual(self.floor.carried_home(self.config()), {self.a: "shop-g2", self.b: "shop-g3"})
        self.assertNotIn("orders@" + self.a, self.jobs(), "its new phase is not open")
        self.sign("open", "6")
        self.assertEqual(self.st().punch("6"), [self.a], "it counts toward the next phase's limit")
        self.assertIn("orders@" + self.a, self.jobs(), "with no orders, it reaches the planner after the close")
        self.board.derive(self.vault, NOW)
        self.assertIn(self.a, self.floor.may_open(self.config()))
        self.assertIn("carried to shop-g2 at the close of phase 5", self.t(self.a)["log"][-1])

    def test_carried_twice_it_is_done_or_dropped_before_the_next_close(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.closes()
        with self.board.locked(self.vault):       # and once more, by a close before this one
            rec = self.rec()
            t = rec.tasks[self.a]
            t["carried"].append(dict(t["carried"][0]))
            self.board._save(self.vault, rec, "tasks", t, "test", NOW, "set", {})
        self.sign("open", "6")
        self.no("carried twice already, so done or dropped first: " + self.a, "owner", "sign", "6", "close")
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        with self.assertRaises(self.board.Refused) as e:
            self.sign("close", "6")
        self.assertNotIn("carried twice", str(e.exception))

    def test_a_merge_starts_no_count_again(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.closes()
        self.sign("open", "6")
        new = self.task("shop-t50", "gamma", goal="shop-g2")
        self.cmd("planner", "merge", self.a, "--into", new, "--why", "one cause")
        self.assertEqual(len(self.t(new)["carried"]), 1)

    def test_a_phase_with_no_lists_closes_as_before(self):
        self.board.add_phase(self.vault, "8", "owner", NOW)
        self.sign("open", "8")
        self.assertIn("8: close, signed by owner", self.sign("close", "8"))


class Rehearsal(Closing):
    """An invented phase from its plan to its close."""
    opened = False

    def test_from_open_to_closed_with_a_list_that_goes_over_its_limit(self):
        self.write_config(P.CONFIG + "punch_limit = 3\n")
        for t in (self.a, self.b):
            self.cmd("planner", "list", t, "punch")
        self.cmd("planner", "list", "shop-t9", "must", "--for", "shop-g2-r1")
        self.sign("open")
        self.board.derive(self.vault, NOW)
        self.follow()
        # goal work first; punch-list work where nothing else is ready
        must, small = self.work("shop-t1", "smiths"), self.work(self.a, "smiths")
        idle = self.work(self.b, "masons")
        self.assertEqual({s: ids[0] for s, ids in self.offered().items()}, {"smiths": must, "masons": idle})
        self.rule(self.reported(must))
        self.assertEqual(self.offered()["smiths"], [small])
        # what turns up goes on the list, one of it a must-finish by an exception
        found = [self.task("shop-t%d" % n, "delta") for n in (30, 31, 32)]
        self.task("shop-t33", "beta", because="loses data")
        self.follow(NOW + HOUR)
        self.assertEqual(self.st().held, set(), "the goals still hold the phase")
        # the goals are met; five open on a list of three hold the phase alone
        self.confirmed("shop-t33")
        self.confirmed("shop-t2")
        self.assertIn("phase 5 is held by its punch list: 5 open, limit 3", self.follow(NOW + 2 * HOUR))
        self.assertIn("punch@5", self.jobs())
        self.no("over its limit of 3", "owner", "sign", "5", "close")
        # one done, one merged, one moved: within the limit, and the check is written
        self.rule(self.reported(small))
        self.cmd("planner", "merge", found[1], "--into", found[0], "--why", "one cause")
        self.cmd("planner", "move", found[2], "--to", "shop-t9", "--why", "the next phase covers it")
        self.assertIn("phase 5: phase check", " ".join(self.follow(NOW + 3 * HOUR)))
        self.assertEqual(self.offered(), {}, "the code holds still")
        # the check: one finding blocks, one goes on the list
        oid = self.p()["check"]["order"]
        self.cmd("inspector", "pick", oid)
        self.cmd("inspector", "check", "plan", oid, "--join", "the till -> the books: a bill")
        self.item(oid, "goal:shop-g1", findings=[self.fault("blocks", breaks=R2), self.fault()])
        self.ended(oid)
        fix = self.p()["check"]["blocks"][0]
        self.no("(the phase check found %s)" % fix, "owner", "sign", "5", "close")
        self.confirmed(fix)
        # the close: what is left goes to the next phase
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.follow(NOW + 5 * HOUR)
        self.closes()
        self.sign("open", "6")
        left = self.st().punch("6")
        self.assertEqual(len(left), 3)
        self.assertEqual({self.t(t)["carried"][0]["phase"] for t in left}, {"5"})
        d = list(self.p()["days"].values())[-1]
        self.assertEqual([len(d[k]) for k in ("added", "done", "merged", "moved")], [4, 1, 1, 1])
        self.assertEqual(len(self.p()["held"]), 1)
        self.assertEqual(self.board.git(self.vault, "status", "--porcelain").stdout.strip(), "", "every step is committed")


class GapsForEachRequirement(C.Checking):
    def test_the_close_that_carries_tasks_changes_nothing_of_it(self):
        import work_source

        def per():
            doc = work_source.work(self.rec(), [], P.NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            return next(p for p in doc["phases"] if p["number"] == "5")["gaps"]["build_per_requirement"]
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)
        with self.board.locked(self.vault):
            rec = self.rec()
            gap, = rec.gaps.values()
            self.board._save(self.vault, rec, "gaps", dict(gap, closed=P.NOW, closed_by="keeper"), "test", P.NOW, "set", {})
        before = per()
        self.assertTrue(before)
        with self.board.locked(self.vault):
            rec = self.rec()
            p = rec.phases["phase-5"]
            items = self.closing.closing_items(rec, dict(p, receiver="shop-g2"), "owner", P.NOW, "2027-01-15")
            self.board._save_many(self.vault, rec, items + [("phases", dict(p, closed="2027-01-15")), (
                "phases", dict(rec.phases["phase-6"], opened="2027-01-15", lists={"approved": P.NOW, "by": "owner"}))], "test", P.NOW, "sign", {})
        self.assertEqual(self.closing.of(self.rec()).phase(self.b), "6")
        self.assertEqual(per(), before)
        self.board.add_requirement(self.vault, self.a, "One more", "planner", P.NOW)
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual(per(), before, "nor what the next phase makes of them")

    def test_a_chore_that_a_task_with_a_section_is_merged_into_is_a_task(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["front"]["builds"] = ["[[Shop#^a]]"]
            rec.tasks[self.b]["front"].update(type="chore", builds=[])
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        front = self.t(self.b)["front"]
        self.assertEqual((front["type"], front["builds"]), ("task", ["[[Shop#^a]]"]))

    def test_a_fault_with_no_requirement_yet_is_not_lost_in_a_merge(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            for b in rec.tasks[self.a]["body"]:
                if "requirements" in b:
                    b["requirements"] = [r for r in b["requirements"] if "id" not in r]
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", P.NOW, "set", {})
        self.reported(self.work(self.b, "smiths"))
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        last = self.board.requirements(self.t(self.b))[-1]
        self.assertIn("a piece in", last["text"])
        self.assertIn(self.a, last["text"])
        self.assertEqual(self.t(self.b)["gained"], [last["id"]], "its orders do not cover it: one more is owed")

    def test_two_faults_with_no_requirement_yet_are_each_kept(self):
        oid = self.work(self.b, "smiths")
        with self.board.locked(self.vault):
            rec = self.rec()
            for t in (self.a, self.b):
                for b in rec.tasks[t]["body"]:
                    if "requirements" in b:
                        b["requirements"] = [r for r in b["requirements"] if "id" not in r]
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)] + [
                ("orders", dict(rec.orders[oid], covers=[]))], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        own, other = self.board.requirements(self.t(self.b))
        self.assertIn(self.b, own["text"])
        self.assertTrue(own["text"].endswith("."))
        self.assertIn(self.a, other["text"])
        self.assertEqual(self.o(oid)["covers"], [own["id"]], "its order is judged by what it was written for")
        self.assertEqual(self.t(self.b)["gained"], [other["id"]])

    def test_an_order_that_names_no_requirement_is_judged_by_the_task_s_own(self):
        oid = self.work(self.b, "smiths")
        own = [r["id"] for r in self.board.requirements(self.t(self.b))]
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], covers=[]), "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        rec = self.rec()
        self.assertEqual(self.board.coverable(rec, rec.orders[oid]), own)

    def found(self, repository, where, what):
        """A fault as the phase check files it."""
        with self.board.locked(self.vault):
            rec = self.rec()
            f = {"repository": repository, "where": where, "what": what, "weight": "punch"}
            item = self.closing._found_task(rec, "5", f, "x", "goal:shop-g1", [], "inspector", P.NOW)
            self.board._save(self.vault, rec, "tasks", item, "test", P.NOW, "add", {})
        return item["id"]

    def wrong_of(self, tid):
        import fleetcheck
        return sorted(f["rule"] for f in fleetcheck.check_vault(self.config(), None) if tid in str(f))

    def test_two_faults_the_check_filed_are_merged_whole_and_pass_the_vault_s_check(self):
        what = "The bill rounds each line before it adds them up. A cart of three or more lines is a cent short"
        a, b = self.found("gamma", "store/bill.py:40", what), self.found("gamma", "store/bill.py:52", "The total is not rounded")
        self.assertEqual((self.wrong_of(a), self.wrong_of(b)), ([], []), "a task with no section behind it is a chore")
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        own, other = self.board.requirements(self.t(b))
        self.assertEqual(own["text"], "Fixed: The total is not rounded (store/bill.py:52, %s)." % b)
        self.assertEqual(other["text"], "Fixed: The bill rounds each line before it adds them up; A cart of three or more lines is a cent "
                         "short (store/bill.py:40, %s)." % a)
        self.assertEqual(self.wrong_of(b), [])

    def test_the_vault_s_own_are_merged_once_each_has_a_requirement(self):
        a, b = self.found("vault", "Home.md:3", "It names no store"), self.found("vault", "Home.md:9", "The hours are last year's")
        oid = self.work(a, "keeper")
        self.board.pick(self.vault, oid, "keeper", P.NOW)
        self.no("%s is picked by keeper" % oid, "planner", "merge", a, "--into", b, "--why", "one page")
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "orders", dict(rec.orders[oid], status="withdrawn"), "test", P.NOW, "set", {})
        for t in (a, b):
            self.no("%s has no requirement yet" % t, "planner", "merge", a, "--into", b, "--why", "one page")
            self.board.add_requirement(self.vault, t, "Home says it as it is", "planner", P.NOW)
        self.cmd("planner", "merge", a, "--into", b, "--why", "one page")
        self.assertEqual(len(self.board.requirements(self.t(b))), 2)

    def test_a_fault_s_words_are_no_part_of_the_note_s_form(self):
        a = self.found("gamma", "store/run.sh:4", "Two faults:\n1. the script's [[ -z $STORE ]] test ^a\n2. it names [[Old Prices]]")
        self.assertEqual(self.wrong_of(a), [])
        self.cmd("planner", "merge", a, "--into", self.found("gamma", "store/run.sh:9", "It ends with 0"), "--why", "one cause")
        said = self.board.requirements(self.t("shop-t%d" % (int(a.rsplit("t", 1)[1]) + 1)))[-1]["text"]
        self.assertIn("Old Prices", said)
        self.assertNotIn("[[", said)

    def test_a_task_open_again_for_what_it_gained_is_nobody_s_mistake(self):
        import efficiency_records
        from unittest import mock
        self.reported(self.work(self.b, "smiths"))
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")

        def mistakes():
            with mock.patch.object(efficiency_records, "board_history", return_value={
                    self.b: [(P.NOW, "proposed done"), (P.NOW + 300, "open")]}):
                got = efficiency_records.read(self.vault, os.path.join(self.root, "mail"), os.path.join(self.root, "runs"), {}, "owner", {})
            return [m["task"] for m in got["mistakes"] if m["kind"] == "done not accepted"]
        self.assertEqual(mistakes(), [])
        with self.board.locked(self.vault):
            rec = self.rec()
            o, = self.board.task_orders(rec, self.b)
            self.board._save(self.vault, rec, "orders", dict(o, rulings=[{"verdict": "deny", "at": P.NOW + 290}]), "test", P.NOW, "set", {})
        self.assertEqual(mistakes(), [self.b], "a report refused is one as before")

    def test_what_left_the_list_unbuilt_breaks_nothing(self):
        import board_source
        import datetime
        self.confirmed("shop-t2")
        self.board.derive(self.vault, P.NOW)
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        kept = board_source.read_vault
        from unittest import mock

        def failing(*a, **k):
            v = kept(*a, **k)
            v["conformance"] = {"x": {"rows": {r["id"]: {"result": "failing", "by": [], "commit": None}
                                               for t in v["tasks"].values() for r in t["requirements"]}}}
            return v
        with mock.patch.object(board_source, "read_vault", failing):
            _, board, roadmap = board_source.BoardSource(self.vault, datetime.timezone.utc).build()
        broken = str([g.get("broken") for g in roadmap["goals"]]) + str(board.get("broken_elsewhere"))
        self.assertIn("shop-t2-r1", broken, "one that was built does")
        self.assertNotIn(self.a + "-r1", broken)

    def test_a_merge_keeps_what_the_closed_phase_counted(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["carried"] = [{"phase": "3", "at": 1, "requirements": 2}, {"phase": "4", "at": 2, "requirements": 2}]
            rec.tasks[self.b]["carried"] = [{"phase": "4", "at": 2, "requirements": 5}]
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        self.assertEqual([(c["phase"], c["requirements"]) for c in self.t(self.b)["carried"]], [("3", 0), ("4", 5)])

    def test_a_merge_brings_along_what_of_the_spec_the_task_builds(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["front"].update(builds=["[[Shop#^a]]", "[[Shop#^c]]"], tables=["carts"], replaces=["shop-t1-r1"])
            rec.tasks[self.b]["front"].update(builds=["[[Shop#^b]]", "[[Shop#^c]]"])
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[t]) for t in (self.a, self.b)], "test", P.NOW, "set", {})
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")
        front = self.t(self.b)["front"]
        self.assertEqual((front["builds"], front["tables"], front["replaces"]),
                         (["[[Shop#^b]]", "[[Shop#^c]]", "[[Shop#^a]]"], ["carts"], ["shop-t1-r1"]))


if __name__ == "__main__":
    unittest.main()
