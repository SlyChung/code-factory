#!/usr/bin/env python3
"""v2.0.0 (part 1, K2): what is read by a name finds its item whichever form names it, a former name included, and a text that
only mentions one is left as it was given (the first review of K2 and K3).

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_names_read.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import mailclosed  # noqa: E402
import test_fleetcheck as F  # noqa: E402
import test_v19_3_vault_spec as S  # noqa: E402
import test_v2_0_0_names_board as B  # noqa: E402

NOW = S.NOW
naming = B.board.naming


class ADecisionNamesItsGapShort(S.VaultSpec):
    def decide(self, gid, **more):
        os.makedirs(os.path.join(self.vault, "Decisions"), exist_ok=True)
        with open(os.path.join(self.vault, "Decisions", "D-0008 Ruled.md"), "w") as h:
            h.write("---\nby: claude_design\ngap: %s\n---\n\n# D-0008 Ruled\n" % naming.short(gid))

    def test_its_ruling_closes_it_and_an_overturned_one_opens_it_again(self):
        import factory_config
        import floor
        import resolutions
        gid = self.gap()
        self.assertNotEqual(naming.short(gid), gid)
        self.apply(S.gap_letter(S.two_sections()))
        self.decide(gid)
        config = factory_config.load(self.toml)
        opened, closed = resolutions.entries(config)
        self.assertIn("%s · settled by" % gid, "\n".join(closed))
        self.assertNotIn(gid, "\n".join(opened))
        self.assertTrue(floor.reopen_gap(config, naming.short(gid), "D-0009 Not So", NOW))
        self.assertFalse(self.gaps()[gid]["closed"])


class ACommandsWords(B.Vault):
    def now(self, *argv):
        return B.board.named_now(self.load(), list(argv))

    def test_free_text_stands_and_names_are_as_they_are_now(self):
        self.task()
        order = self.order("p3-t1-" + B.OWNER)
        task = "p3-t1-" + B.OWNER
        B.board.add_requirement(self.vault, task, "The clock shall keep the hour", "planner", B.NOW)
        for text in ("pytest -k a,t1,b", "It waits on t1, wo1, and more", "t1", "t1,wo1"):
            for given in (("run", "wo1", "--command", text), ("ask", "wo1", "--question", text), ("answer", "q1", text),
                          ("add", "task", "p3-clock", text), ("add", "requirement", "t1", text), ("rule", "wo1", "confirm", text),
                          ("set", "t1", "why=" + text), ("result", "run4", text), ("edit", "t1", text, text)):
                with self.subTest(given=given):
                    self.assertEqual(self.now(*given)[-1], given[-1])
        self.assertEqual(self.now("add", "order", "t1", "keep-it", "--after", "wo1", "--covers", "t1-r1"),
                         ["add", "order", task, "keep-it", "--after", order, "--covers", "t1-r1"])
        self.assertEqual(self.now("add", "order", "t1", "keep-it", "--after", "wo1, p3-t9-wo1-an-old-label")[-1], order + "," + order)
        self.assertEqual(self.now("rule", "wo1", "deny", "--failed", "t1-r1", "t1")[1:], [order, "deny", "--failed", "t1-r1", "t1"])
        self.assertEqual(self.now("set", "t1", 'waits_for=["[[t1]]"]')[-1], 'waits_for=["[[%s]]"]' % task)
        self.assertEqual(self.now("add", "task", "p3-clock", "A part", "--for", "p3-clock-r1")[-1], "p3-clock-r1")

    def test_a_list_s_names_bare_or_linked_and_a_run_s_number(self):
        self.task()
        task = "p3-t1-" + B.OWNER
        for value in ("[t1]", '["t1"]', "[p3-t1-pipes]", '["[[t1]]"]'):
            with self.subTest(value=value):
                self.assertEqual(self.now("set", "t1", "waits_for=" + value)[-1],
                                 "waits_for=" + value.replace("p3-t1-pipes", "t1").replace("t1", task))
        for text in ('waits_for=["setup:ledger-copy"]', 'builds=["[[The Tick Clock#^clock-t1-r1]]"]'):
            self.assertEqual(self.now("set", "t1", text)[-1], text)
        for run in ("run12", "p3-t1-run12"):
            self.assertEqual(B.board.named_now(self.load(), ["result", run, "exit 0"], {12: "2027-01-15-pipes-t1-copy-it"})[1],
                             "2027-01-15-pipes-t1-copy-it")

    def test_a_run_the_kit_holds_an_order_on_is_known_by_its_number(self):
        rec = self.load()
        with B.board.locked(self.vault):
            B.board._save_many(self.vault, rec, [("runs", {"id": "run57", "by": "pipes", "result": None, "orders": [], "at": B.NOW})], "kit",
                               B.NOW, "test")
        for said in ("run57", "p3-t1-run57"):
            self.assertEqual(B.board.named_now(self.load(), ["result", said, "ran"], {57: "2027-01-15-pipes-t1-x"})[1], "run57")

    def test_a_goal_s_phase_has_no_zero_before_it(self):
        for name in ("p03-clock", "p08b-clock"):
            with self.subTest(name=name):
                with self.assertRaises(B.board.Refused):
                    B.board.add_goal(self.vault, name, "Another", "planner", B.NOW)
                with self.assertRaises(B.board.Refused):
                    B.board.rename(self.vault, "p3-clock", name, "planner", B.NOW)
        self.assertEqual([naming.phase_number(n) for n in ("03", "08b", "p8b", "0", "00")], ["3", "8b", "8b", "0", "0"])

    def test_an_agent_whose_stem_reads_as_a_number_is_refused_not_a_traceback(self):
        with self.assertRaises(B.board.Refused):
            self.task(owner="r2")
        self.assertEqual(self.load().tasks, {})


class ALetterAboutWhatIsOpen(B.Vault):
    def setUp(self):
        super().setUp()
        done, still = self.task(), self.task()
        rec = self.load()
        rec.tasks[done]["front"]["state"] = "done"
        rec.tasks[still]["front"]["state"] = "open"
        with B.board.locked(self.vault):
            B.board._save_many(self.vault, rec, [("tasks", rec.tasks[done]), ("tasks", rec.tasks[still])], "kit", B.NOW, "test")

    def why(self, subject, name="2027-01-15-pipes-t1-look.md", **head):
        return mailclosed.closed(name, dict(head, subject=subject), mailclosed.board(self.vault))

    def test_a_requirement_named_is_its_task_named(self):
        self.assertIsNotNone(self.why("it holds"))
        self.assertIsNotNone(self.why("t1-r1 holds"))
        self.assertIsNone(self.why("t2-r1 fails again"))
        self.assertIsNone(self.why("p3-clock-r1 fails again"))

    def test_a_goal_s_name_after_a_number_is_only_words(self):
        self.assertIsNotNone(self.why("the ticks", name="2027-01-15-pipes-t1-p3-clock-tick-count.md"))

    def test_a_word_in_capitals_is_no_task(self):
        self.assertIsNone(self.why("T1 GPU driver fails on the host", name="2027-01-15-pipes-the-driver.md"))
        self.assertIsNotNone(self.why("t1 is over", name="2027-01-15-pipes-the-driver.md"))

    def test_a_goal_by_its_former_name_or_one_nobody_knows_is_not_closed(self):
        B.board.rename(self.vault, "p3-clock", "p3-tick", "planner", B.NOW)
        self.assertIsNone(self.why("p3-clock is blocked"))
        self.assertIsNone(self.why("p3-nothing is blocked"))
        self.assertIsNone(self.why("look", name="2027-01-15-pipes-p3-clock-ready.md"))
        rec = self.load()
        rec.goals["p3-tick"]["front"].update(state="accomplished")
        with B.board.locked(self.vault):
            B.board._save_many(self.vault, rec, [("goals", rec.goals["p3-tick"])], "kit", B.NOW, "test")
        self.assertIn("p3-tick accomplished", self.why("p3-clock is signed off"))
        self.assertIn("p3-tick accomplished", self.why("look", name="2027-01-15-pipes-p3-clock-ready.md"))
        self.assertIsNone(self.why("look", name="2027-01-15-pipes-p3-nothing-ready.md"), "it names nothing the board knows")

    def test_a_run_filed_from_an_order_of_no_task_is_of_the_task_it_was_filed_for(self):
        rid = "2027-01-15-pipes-wo28-copy-it"
        rec = self.load()
        with B.board.locked(self.vault):
            B.board._save_many(self.vault, rec, [("runs", {"id": rid, "by": "pipes", "request": rid + ".md", "result": None, "orders": [],
                                                           "at": B.NOW, "task": "p3-t2-" + B.OWNER})], "kit", B.NOW, "test")
        self.assertEqual(B.board.run_for(self.load(), rid), "p3-t2-" + B.OWNER)
        self.assertEqual(B.board.run_for(self.load(), "2027-01-15-pipes-t2-copy-it"), "p3-t2-" + B.OWNER)
        self.assertIsNone(B.board.run_for(self.load(), "2027-01-15-pipes-copy-it"))


class ATaskGivenAwayKeepsItsConformanceNote(F.Vault):
    def test_a_row_waiting_on_the_owner_still_stops_the_goal(self):
        self.edit("Conformance/p1-t1-builders.md", "| passing | 2b3c4d5 |", "| owner run | |")
        for rel in ("Board/Tasks/p1-t1-builders.md",):
            path = os.path.join(self.vault, rel)
            with open(path) as h:
                text = h.read()
            with open(path.replace("p1-t1-builders", "p1-t1-pipes"), "w") as h:
                h.write(text.replace("p1-t1-builders", "p1-t1-pipes"))
            os.remove(path)
        self.assertIn(("board.owner_run", "Board/Goals/p1-clock1.md"), [(f["rule"], f["path"]) for f in self.failures()])


    def test_a_goal_s_own_conformance_note_is_read(self):
        with open(os.path.join(self.vault, "Conformance", "p1-t1-builders.md")) as h:
            text = h.read()
        with open(os.path.join(self.vault, "Conformance", "p1-clock1.md"), "w") as h:
            h.write(text.replace("p1-t1-builders", "p1-clock1").replace("t1-r", "p1-clock1-r"))
        self.failures()                                  # no traceback


class TheFloorsCommands(S.VaultSpec):
    def test_a_name_changed_in_a_spec_s_page_is_no_change_of_the_spec(self):
        import factory_config
        import floor
        config = factory_config.load(self.toml)
        page = os.path.join(self.vault, "Specs", "Clock.md")
        os.makedirs(os.path.dirname(page), exist_ok=True)
        with open(page, "w") as h:
            h.write("# The clock\n\nstate:: built \u00b7 tasks:: [[p1-t2-builders]]\n")
        self.board.git(self.vault, "add", "Specs/Clock.md")
        self.board.git(self.vault, "commit", "-qm", "the clock's page")
        seen = floor.vault_head(config)
        self.board.change(self.vault, "t2", {"owner": "readers"}, "planner", NOW)
        with open(page) as h:
            self.assertIn("[[p1-t2-readers]]", h.read())
        self.assertEqual(floor.spec_jobs(config, seen), [])
        with open(page, "a") as h:
            h.write("It ticks.\n")
        self.board.git(self.vault, "commit", "-qam", "a word")
        self.assertEqual([j["hand"] for j in floor.spec_jobs(config, seen)], [1])
        seen = floor.vault_head(config)
        with open(page, "a") as h:
            h.write("It ticks twice.\n")
        self.board.git(self.vault, "commit", "-qam", "the tick\n\nRenamed: the tick section, and its limit")
        self.assertEqual([j["hand"] for j in floor.spec_jobs(config, seen)], [1])

    def test_a_new_order_goes_to_its_task_s_agent(self):
        import contextlib
        import io
        import unittest.mock as mock
        import factory_config
        import floor
        config, out = factory_config.load(self.toml), io.StringIO()

        def refuse(why):
            raise SystemExit(why)
        with mock.patch.object(floor, "lib", lambda: mock.Mock(config=lambda: config, refuse=refuse)), contextlib.redirect_stdout(out):
            with self.assertRaisesRegex(SystemExit, "p1-t2-builders is builders's"):
                floor.order_body(["new", "t2", "readers"], None)
            floor.order_body(["new", "t2", "builders"], None)
        self.assertRegex(out.getvalue(), "^p1-t2-wo[0-9]+-work\n$")

    def test_an_order_is_named_in_either_form(self):
        import factory_config
        import floor
        config = factory_config.load(self.toml)
        oid = floor.issue(config, "p1-t2-builders", "builders", NOW, what="keep-it")
        self.assertEqual(floor.move(config, naming.short(oid), "code out", "owner")["number"], oid)
        with self.assertRaisesRegex(floor.Refused, "waiting to be placed"):
            floor.place_order(config, naming.short(oid), "code out")
        with self.assertRaisesRegex(floor.Refused, "not an order the kit issued"):
            floor.move(config, "wo%d" % 999, "code out", "owner")


class ATaskGivenAwayWithItsOrders(S.VaultSpec):
    def order(self):
        import factory_config
        import floor
        self.floor = floor
        self.conf = factory_config.load(self.toml)
        return floor.issue(self.conf, "p1-t2-builders", "builders", NOW, what="keep-it")

    def test_a_floor_s_copy_from_before_does_not_hand_it_back(self):
        oid = self.order()
        before = dict(self.floor.orders(self.conf)[oid], letter="2027-01-15-x.md")
        self.board.change(self.vault, "t2", {"owner": "readers"}, "planner", NOW)
        self.board.put_floor_orders(self.vault, {oid: before}, NOW)
        o = self.board.load(self.vault).orders[oid]
        self.assertEqual((o["task"], o["agent"]), ("p1-t2-readers", "readers"))

    def test_the_vault_s_own_work_is_named_for_the_vault(self):
        self.order()
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-builders"])
        for argv in (("add", "task", goal, "Fold the pages", "--chore", "--component", "vault", "--owner", "builders"),
                     ("set", "t2", "component=owner")):
            with self.subTest(argv=argv):
                r = self.run_board(*argv, where="planner")
                self.assertIn("own work", r.stdout + r.stderr)

    def test_changes_queued_under_the_name_of_before_keep_their_order(self):
        import unittest.mock as mock
        self.order()
        self.board.change(self.vault, "t2", {"owner": "readers"}, "planner", NOW)
        with self.floor.Locked(self.conf, orders=False) as data:
            data["task_writes"] = [{"task": "p1-t2-builders", "state": "one", "since": NOW}, {"task": "p1-t2-readers", "state": "two",
                                                                                            "since": NOW}]
        said = []

        def write(config, w, now):
            said.append(w["state"])
            if w["state"] == "one":
                raise OSError("locked")
        with mock.patch.object(self.floor, "record_write", write):
            self.floor.apply_writes(self.conf, NOW)
        self.assertEqual(said, ["one"])

    def test_a_request_of_an_order_is_for_what_its_record_says(self):
        import unittest.mock as mock
        import fleetruns
        self.order()
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-builders"])
        with mock.patch.object(self.board, "run_for", lambda rec, rid: "p1-t2-builders"):
            self.assertEqual(fleetruns.task_of(self.conf, "2027-01-15-builders-wo%d-%s-count-the-ticks" % (9999, goal)), "p1-t2-builders")
            self.assertEqual(fleetruns.task_of(self.conf, "2027-01-15-builders-%s-count-the-ticks" % goal), goal)

    def test_the_lists_go_by_number(self):
        import factory_config
        import floor
        config = factory_config.load(self.toml)
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-builders"])
        for n in (99, 100, 101):
            self.board.add_task(self.vault, "p1-t%d-builders" % n, goal, "A part", "planner", NOW, component="store")
        rec = self.board.load(self.vault)
        got = [naming.number_in("tasks", r[1]) for r in floor.board_tasks(config) if r[1] in rec.tasks]
        self.assertEqual([n for n in got if n in (99, 100, 101)], [99, 100, 101])

    def test_an_order_s_name_takes_five_words(self):
        import types
        for two in ("two", "one"):
            config = types.SimpleNamespace(board={"tests_and_code": two})
            self.assertEqual(self.board.order_label(config, "keep the old store open"), "keep-the-old-store-open")
            naming.order(7, "keep-the-old-store-open-tests", "p1-t2-builders")
            with self.assertRaises(self.board.Refused):
                self.board.order_label(config, "keep the old store open now")
        self.order()
        self.assertTrue(self.floor.issue(self.conf, "p1-t2-builders", "builders", NOW, what="keep-the-old-store-open-tests").endswith(
            "-keep-the-old-store-open-tests"))

    def test_only_a_task_has_an_owner(self):
        self.order()
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-builders"])
        r = self.run_board("set", goal, "owner=readers", where="planner")
        self.assertIn("is no task", r.stdout + r.stderr)

    def test_a_trade_s_task_is_in_a_repository_it_keeps(self):
        import subprocess
        self.order()
        subprocess.run(["git", "init", "-q", os.path.join(os.path.dirname(self.toml), "builders", "store")], check=True)
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-builders"])
        new = ("add", "task", goal, "Ship it", "--component", "store", "--owner")
        for argv, refused in ((("set", "t2", "component=store"), False), (("set", "t2", "component=store", "owner=readers"), True),
                              (new + ("inspector",), True), (new + ("builders",), False)):
            r = self.run_board(*argv, where="planner")
            self.assertEqual("cannot write there" in r.stdout + r.stderr, refused, r.stdout + r.stderr)

    def test_a_finding_in_a_repository_two_keep_goes_to_one(self):
        import unittest.mock as mock
        import closing
        self.order()
        rec = self.board.load(self.vault)
        with mock.patch("fleetkit.crew", lambda config: [("/x/two", "main", "readers"), ("/y/two", "main", "builders")]):
            self.assertEqual(closing._keeper(self.conf, rec, "1", "two"), "builders")
            with self.assertRaises(self.board.Refused):
                closing._keeper(self.conf, rec, "1", "none")
            for last, who in (("p1-t1999-gone", "builders"), ("p1-t1999-keeper", "builders"), ("p1-t1999-readers", "readers")):
                rec.tasks = {last: dict(rec.tasks["p1-t2-builders"] if "p1-t2-builders" in rec.tasks else t, id=last)}
                t = rec.tasks[last]
                t["front"] = dict(t["front"], component="two")
                self.assertEqual(closing._keeper(self.conf, rec, "1", "two"), who)

    def test_a_list_is_no_owner(self):
        self.order()
        r = self.run_board("set", "t2", "owner=[readers, builders]", where="planner")
        self.assertIn("one task has one agent", r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_only_a_trade_takes_a_task_with_orders_not_finished(self):
        self.order()
        for who in ("planner", "inspector", self.conf_owner()):
            with self.subTest(who=who):
                r = self.run_board("set", "t2", "owner=" + who, where="planner")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("only a trade takes a work order", r.stdout + r.stderr)
        self.assertIn("p1-t2-builders", self.board.load(self.vault).tasks)

    def conf_owner(self):
        return self.conf.owner_mailbox

    def test_its_time_is_under_the_name_it_has_now(self):
        import factorytimes
        oid = self.order()
        self.floor.log(self.conf, {"kind": "move", "order": oid, "from": "issued", "to": "tests out", "by": "kit", "t": NOW + 60})
        self.floor.log(self.conf, {"kind": "task", "task": "p1-t2-builders", "state": "open", "t": NOW})
        self.board.change(self.vault, "t2", {"owner": "readers"}, "planner", NOW)
        got = factorytimes.collect(self.conf, NOW + 600)
        self.assertEqual(list(got["tasks"]), ["p1-t2-readers"])
        goal = self.board._goal_of(self.board.load(self.vault).tasks["p1-t2-readers"])
        self.assertEqual({g["goal"] for g in got["groups"]["goal"] if g["kind"].startswith("order in")}, {goal})

    def test_the_kit_s_check_order_takes_its_number_where_the_floor_does(self):
        """floor.issue holds a number the record does not know yet: the next one is another."""
        import unittest.mock as mock
        oid = self.order()
        rec = self.board.load(self.vault)
        self.assertEqual(self.board.naming.number_in("orders", self.floor.reserve_number(self.conf, "met", "p1-t2-builders")),
                         self.board.naming.number_in("orders", oid) + 1)
        with self.assertRaisesRegex(self.board.Refused, "its number is"):
            self.board.add_order(self.vault, "p1-t2-builders", "inspector", NOW, number="wo%d-mail" % self.board.naming.number_in("orders", oid))
        asked = []
        real = self.floor.reserve_number
        with mock.patch.object(self.floor, "reserve_number", lambda *a: asked.append(a[1]) or real(*a)):
            tid = self.board.add_task(self.vault, None, self.board._goal_of(rec.tasks["p1-t2-builders"]), "Met", "planner", NOW,
                                      owner="builders", component="store")["id"]
            rid = self.board.add_requirement(self.vault, tid, "It is met", "planner", NOW)
            t = self.board.load(self.vault).tasks[tid]
            self.board.requirements(t)[0]["lines"].append("  met:: src/x.py:1")
            t["front"]["state"] = "open"
            with self.board.locked(self.vault):
                self.board._save_many(self.vault, self.board.load(self.vault), [("tasks", t)], "kit", NOW, "test")
            self.floor.met_pass(self.conf, NOW)
        self.assertEqual((asked, rid), (["met"], self.board.naming.requirement(tid, 1)))


class OneLook(S.VaultSpec):
    def test_the_queue_s_names_come_from_one_look_at_the_board(self):
        import unittest.mock as mock
        import factory_config
        import fleetruns
        import runnumbers
        config = factory_config.load(self.toml)
        for n in range(4):
            os.makedirs(fleetruns.queue(config), exist_ok=True)
            with open(os.path.join(fleetruns.queue(config), "2027-01-15-builders-t2-copy-%s.md" % "abcd"[n]), "w") as h:
                h.write("---\nid: x\n---\n")
        runnumbers.ensure(config)
        looks, real = [], self.board._record_files
        with mock.patch.object(self.board, "_record_files", lambda *a: looks.append(a) or real(*a)):
            runnumbers.known(config)
            one = len(looks)
            self.assertGreater(one, 0)
            self.assertEqual(len(fleetruns.entries(config)), 4)
        self.assertLessEqual(len(looks), 2 * one)


class ARequestIsFoundByWhatItIsFor(S.VaultSpec):
    def test_by_its_task_or_its_order_in_either_form(self):
        import factory_config
        import fleetruns
        config = factory_config.load(self.toml)
        os.makedirs(fleetruns.queue(config), exist_ok=True)
        rids = ["2027-01-15-builders-t2-load-test", "2027-01-15-builders-wo%d-soak" % 7]
        for rid in rids:
            with open(os.path.join(fleetruns.queue(config), rid + ".md"), "w") as h:
                h.write("x\n")
        rids += ["2027-01-15-builders-t3-soak-one", "2027-01-15-builders-t3-other", "2027-01-15-builders-p1-clock1-ready"]
        for rid in rids[2:]:
            with open(os.path.join(fleetruns.queue(config), rid + ".md"), "w") as h:
                h.write("x\n")
        for said, rid in (("t3-soak", rids[2]), ("p1-clock1-ready", rids[4]), ("p1-t2-builders", rids[0]), ("t2", rids[0]), ("wo%d" % 7, rids[1]),
                          ("p1-t2-wo%d-soak-it" % 7, rids[1]), ("load-test", rids[0])):
            with self.subTest(said=said):
                self.assertEqual(fleetruns.resolve(config, said)[0], rid)


class AStem(S.VaultSpec):
    def test_one_that_reads_as_a_number_is_refused_where_it_is_set(self):
        import factory_config
        self.assertIn("builders", factory_config.load(self.toml).agents)
        self.write_config('\n[agents.r2]\ntype = "trade"\n')
        with self.assertRaisesRegex(factory_config.ConfigError, "reads as a number"):
            factory_config.load(self.toml)

    def test_the_names_an_install_offers_and_takes(self):
        import unittest.mock as mock
        import factory_config
        import fleetagent
        self.assertEqual([fleetagent.owner_stem(n) for n in ("3D Lab", "R2", "Jane Doe")], ["owner", "owner", "jane_doe"])
        self.assertEqual([fleetagent.as_mailbox(n) for n in ("3dlab", "r2", "robin")], [None, None, "robin"])
        said = []
        with mock.patch.object(fleetagent.lib(), "refuse", lambda why: said.append(why)):
            fleetagent.check_free(factory_config.load(self.toml), "r1", "r1")
        self.assertIn("reads as a number", (said or [""])[0])

    def test_the_owner_s_mailbox_is_one(self):
        import factory_config
        config = factory_config.load(self.toml)
        config.owner_mailbox = "3dlab"
        with self.assertRaisesRegex(factory_config.ConfigError, "is no stem"):
            config.check_owner_mailbox(True)


if __name__ == "__main__":
    unittest.main()
