#!/usr/bin/env python3
"""v2.0.0 (part 1, K2): the names on the board. A number is given once, for the whole project, and is what finds an item;
its words are a label. A goal is renamed in one commit, or not at all. A task is named for its one agent.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_names_board.py'
"""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
for part in ("bin", "hooks"):
    sys.path.insert(0, os.path.join(KIT, part))
import board  # noqa: E402
import names as naming  # noqa: E402

NOW = 1_800_000_000
OWNER = "work_room"                       # a stem with an underscore


def git(vault, *args):
    return subprocess.run(["git", "-C", vault, *args], capture_output=True, text=True, check=True).stdout


class Vault(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = os.path.join(tmp.name, "vault")
        os.makedirs(self.vault)
        git_ = lambda *a: git(self.vault, *a)  # noqa: E731
        git_("init", "-q", "-b", "main")
        git_("config", "user.email", "vault@example.invalid")
        git_("config", "user.name", "vault")
        git_("config", "commit.gpgsign", "false")
        os.makedirs(os.path.join(self.vault, "Board", "Goals"))
        board.convert(self.vault, now=NOW)                          # an empty board
        board.add_goal(self.vault, "p3-clock", "One clock", "planner", NOW)

    def task(self, goal="p3-clock", owner=OWNER, **more):
        return board.add_task(self.vault, None, goal, "A part of it", "planner", NOW, owner=owner, **more)["id"]

    def order(self, task, what="keep-old-store", agent=None):
        return board.add_order(self.vault, task, agent or OWNER, NOW, "planner", what=what)

    def load(self):
        return board.load(self.vault)


class ANumberIsGivenOnce(Vault):
    def test_two_tasks_filed_at_the_same_moment(self):
        together, made, wrong = threading.Barrier(6), [], []

        def file_one():
            together.wait()
            try:
                made.append(self.task())
            except Exception as e:                # noqa: BLE001: whatever it is, it is the finding
                wrong.append(repr(e))
        threads = [threading.Thread(target=file_one) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(wrong, [])
        self.assertEqual(sorted(made), ["p3-t%d-%s" % (n, OWNER) for n in range(1, 7)])
        self.assertEqual(sorted(self.load().tasks), sorted(made))

    def test_two_orders_filed_at_the_same_moment_by_two_processes(self):
        task = self.task()
        code = ("import sys; sys.path[:0] = %r; import board; print(board.add_order(%r, %r, %r, %d, 'planner', what='keep-it'))"
                % ([os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")], self.vault, task, OWNER, NOW))
        started = [subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                   for _ in range(4)]
        said = [p.communicate(timeout=60) for p in started]
        self.assertEqual([p.returncode for p in started], [0] * 4, said)
        self.assertEqual(sorted(out.strip() for out, _ in said), ["p3-t1-wo%d-keep-it" % n for n in range(1, 5)])

    def test_a_withdrawn_order_s_number_is_not_given_again(self):
        task = self.task()
        first = self.order(task)
        second = self.order(task, "keep-new-store")
        board.withdraw(self.vault, first, second, "planner", NOW)
        self.assertEqual(self.order(task, "drain-the-queue"), "p3-t1-wo3-drain-the-queue")

    def test_a_deleted_item_s_number_is_not_given_again(self):
        task = self.task()
        self.order(task)
        last = self.order(task, "keep-new-store")
        gap = board.next_number(self.load(), "gaps")
        self.assertEqual(gap, 1)
        rel = self.load().rel[last]
        os.remove(os.path.join(self.vault, rel))
        git(self.vault, "commit", "-qam", "gone")
        self.assertNotIn(last, self.load().orders)
        self.assertEqual(self.order(task, "drain-the-queue"), "p3-t1-wo3-drain-the-queue")

    def test_one_counter_for_every_phase(self):
        board.add_goal(self.vault, "p8b-pumps", "The pumps", "planner", NOW)
        self.assertEqual([self.task(), self.task("p8b-pumps"), self.task()],
                         ["p3-t1-" + OWNER, "p8b-t2-" + OWNER, "p3-t3-" + OWNER])


class AStaleLabelFindsItsItem(Vault):
    def test_by_number_whatever_the_words_say(self):
        task = self.task()
        order = self.order(task)
        rec = self.load()
        for given in ("wo1", "p3-t1-wo1", "p3-t1-wo1-another-thing", "wo1-another-thing", order):
            with self.subTest(given=given):
                self.assertEqual(rec.find(given)[1]["id"], order)
        for given in ("t1", "p3-t1-pipes", "p9-t1-pipes", task):
            with self.subTest(given=given):
                self.assertEqual(rec.find(given)[1]["id"], task)
        self.assertIsNone(rec.find("wo2")[1])

    def test_a_stem_with_an_underscore(self):
        task = self.task()
        self.assertEqual(task, "p3-t1-work_room")
        self.assertEqual(self.order(task), "p3-t1-wo1-keep-old-store")


class OneTaskOneAgent(Vault):
    def test_two_agents_are_two_tasks(self):
        with self.assertRaises((board.Refused, ValueError)):
            self.task(owner="pipes,work_room")
        self.assertEqual(self.load().tasks, {})
        task = self.task()
        with self.assertRaisesRegex(board.Refused, "two tasks"):
            board.change(self.vault, task, {"owner": "pipes,work_room"}, "planner", NOW)

    def test_given_to_another_agent_its_label_changes_and_its_number_stays(self):
        task = self.task()
        order = self.order(task)
        rid = board.add_requirement(self.vault, task, "The clock shall keep the hour", "planner", NOW)
        self.assertEqual(rid, "t1-r1")
        self.assertEqual(board.change(self.vault, "t1", {"owner": "pipes"}, "planner", NOW)["id"], "p3-t1-pipes")
        rec = self.load()
        self.assertEqual(sorted(rec.tasks), ["p3-t1-pipes"])
        self.assertEqual((rec.orders[order]["task"], rec.orders[order]["agent"]), ("p3-t1-pipes", "pipes"))
        self.assertEqual(rec.find(task)[1]["id"], "p3-t1-pipes", "its old label finds it")
        self.assertEqual([r["id"] for r in board.requirements(rec.tasks["p3-t1-pipes"])], ["t1-r1"])

    def test_its_hours_stay_its_own(self):
        import tasktime
        lines = [{"kind": "task", "task": "p3-t1-work_room", "state": "open", "t": NOW},
                 {"kind": "task", "task": "p3-t1-pipes", "state": "done", "t": NOW + 7200},
                 {"kind": "task", "task": "p3-t2-pipes", "state": "open", "t": NOW}, {"kind": "start", "t": NOW}]
        self.assertEqual(tasktime.of_task(lines, "p3-t1-pipes", NOW + 9000)["span"], 2.0)

    def test_a_task_that_is_over_stays_its_agent_s(self):
        task = self.task()
        t = self.load().tasks[task]
        t["front"]["state"] = "done"
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("tasks", t)], "kit", NOW, "test")
        with self.assertRaisesRegex(board.Refused, "is over"):
            board.change(self.vault, task, {"owner": "pipes"}, "planner", NOW)

    def test_refused_while_one_is_before_the_inspector(self):
        task = self.task()
        order = self.order(task)
        o = dict(self.load().orders[order], status="reported")
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("orders", o)], "kit", NOW, "test")
        with self.assertRaisesRegex(board.Refused, "is reported"):
            board.change(self.vault, task, {"owner": "pipes"}, "planner", NOW)

    def test_a_name_in_a_list_is_read_beside_a_word_that_is_none(self):
        task = self.task()
        self.assertEqual(board.named_now(self.load(), ["gap", "add", "3", "task", "It waits", "--holds", "t1,clock-store-r1"])[-1],
                         task + ",clock-store-r1")
        board.rename(self.vault, "p3-clock", "p3-time", "planner", NOW)
        self.assertEqual(board.named_now(self.load(), ["set", "t1", 'replaces=["p3-clock-r1"]'])[-1], 'replaces=["p3-time-r1"]')
        for said in ("now, t1 waits", "pipes,readers"):
            self.assertEqual(board.named_now(self.load(), ["show", said])[1], said)

    def test_a_name_in_a_long_log_is_worked_out_once(self):
        import tasktime
        lines = [{"kind": "task", "task": "p3-t%d-pipes" % (n % 40 + 1), "state": "open", "t": NOW + n} for n in range(4000)]
        asked, real = [], naming.kind_of
        with mock.patch.object(naming, "kind_of", lambda name: asked.append(name) or real(name)):
            for n in range(1, 41):
                self.assertTrue(tasktime.of_task(lines, "p3-t%d-pipes" % n, NOW + 9000))
        self.assertLess(len(asked), 400)

    def test_refused_while_one_of_its_orders_is_picked(self):
        task = self.task()
        order = self.order(task)
        o = dict(self.load().orders[order], status="picked")
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("orders", o)], "kit", NOW, "test")
        with self.assertRaisesRegex(board.Refused, "is picked"):
            board.change(self.vault, task, {"owner": "pipes"}, "planner", NOW)
        self.assertEqual(sorted(self.load().tasks), [task])


class AGoalIsRenamed(Vault):
    def many(self, n):
        """n tasks under the goal, each naming the one before it, written at once."""
        rec, items, one = self.load(), [], self.load().goals["p3-clock"]
        self.assertTrue(one)
        for i in range(1, n + 1):
            tid = "p3-t%d-%s" % (i, OWNER)
            front = {"type": "task", "id": tid, "goal": "[[p3-clock]]", "builds": [], "component": "",
                     "waits_for": ["[[p3-t%d-%s]]" % (i - 1, OWNER)] if i > 1 else [], "rank": str(i), "state": "planned",
                     "orders": [], "replaces": [], "holds": [], "tags": ["task"]}
            items.append(("tasks", board._note_item("tasks", tid, front, "Part %d" % i)))
        with board.locked(self.vault):
            board._save_many(self.vault, rec, items, "planner", NOW, "test")
        os.makedirs(os.path.join(self.vault, "Specs"))
        with open(os.path.join(self.vault, "Specs", "clock.md"), "w") as h:
            h.write("Built by [[p3-clock]], and not by p3-clock-store.\n")
        git(self.vault, "add", "Specs/clock.md")
        git(self.vault, "commit", "-qm", "a page")

    def everything(self):
        out = {}
        for rel in git(self.vault, "ls-files").splitlines():
            with open(os.path.join(self.vault, rel)) as h:
                out[rel] = h.read()
        return out

    def test_with_200_tasks_every_reference_changes_in_one_commit(self):
        self.many(200)
        before = git(self.vault, "rev-list", "--count", "HEAD")
        board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        self.assertEqual(int(git(self.vault, "rev-list", "--count", "HEAD")), int(before) + 1)
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        rec = self.load()
        self.assertEqual(list(rec.goals), ["p4-one-clock"])
        self.assertEqual({t["front"]["goal"] for t in rec.tasks.values()}, {"[[p4-one-clock]]"})
        self.assertEqual(len(rec.tasks), 200)
        self.assertIn("p3-t200-" + OWNER, rec.tasks, "a task keeps the phase it was filed in")
        self.assertEqual(rec.goals["p4-one-clock"]["former"], ["p3-clock"])
        self.assertEqual(rec.find("p3-clock")[1]["id"], "p4-one-clock")
        self.assertEqual(self.everything()["Specs/clock.md"], "Built by [[p4-one-clock]], and not by p3-clock-store.\n")
        left = [rel for rel, text in self.everything().items() if "[[p3-clock]]" in text or "/p3-clock/" in rel]
        self.assertEqual(left, [])

    def test_a_page_not_committed_yet_that_names_it_is_said_first(self):
        path = os.path.join(self.vault, "Questions", "p3-clock", "Q1.md")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as h:
            h.write("Is [[p3-clock]] one clock?\n")
        with self.assertRaisesRegex(board.Refused, "Q1.md has changes not committed yet"):
            board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        git(self.vault, "add", "Questions")
        git(self.vault, "commit", "-qm", "a question")
        board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        self.assertEqual(self.everything()["Questions/p4-one-clock/Q1.md"], "Is [[p4-one-clock]] one clock?\n")

    def test_the_kit_stopped_half_way_leaves_the_old_name_everywhere(self):
        self.many(200)
        before, real, calls = self.everything(), os.replace, []

        def killed(src, dst):
            calls.append(dst)
            if len(calls) == 120:
                raise SystemExit("killed")
            return real(src, dst)
        board.os.replace, board._ROLLBACK_ON_ERROR = killed, False       # as a kill between two files: nothing is undone
        try:
            with self.assertRaises(SystemExit):
                board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        finally:
            board.os.replace, board._ROLLBACK_ON_ERROR = real, True
        self.assertNotEqual(git(self.vault, "status", "--porcelain"), "", "it was stopped before it wrote anything")
        self.assertIn(self.load().find("p3-clock")[1]["id"], ("p3-clock", "p4-one-clock"), "its name finds it meanwhile")
        board.change(self.vault, "t1", {"rank": "9"}, "planner", NOW)      # the next writer puts every file back
        now = self.everything()
        self.assertEqual(sorted(now), sorted(before))
        changed = [rel for rel in now if now[rel] != before[rel]]
        self.assertEqual([r for r in changed if "p3-t1-" not in r and "/log/" not in r], [])
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        self.assertEqual(list(self.load().goals), ["p4-one-clock"])

    def test_its_name_is_fixed_once_its_phase_is_signed_open(self):
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("phases", {"id": "p3", "number": "3", "opened": "2027-01-15"})],
                             "owner", NOW, "test")
        with self.assertRaisesRegex(board.Refused, "signed open"):
            board.rename(self.vault, "p3-clock", "p4-one-clock", "planner", NOW)
        self.assertEqual(list(self.load().goals), ["p3-clock"])

    def test_a_task_of_a_phase_not_added_yet_is_carried(self):
        import closing
        task = self.task()
        board.add_goal(self.vault, "p4-store", "The store", "planner", NOW)
        board.add_phase(self.vault, "4", "planner", NOW)
        closing.receive(self.vault, task, "p4-store", "planner", NOW)
        self.assertEqual(self.load().tasks[task]["receiver"], "p4-store")

    def test_no_empty_folder_is_left(self):
        def folders():
            return {n for _, dirs, _ in os.walk(self.vault) for n in dirs if n.startswith("p3-")}
        self.task()
        self.assertEqual(folders(), {"p3-clock"})
        real = board.git
        with mock.patch.object(board, "git", lambda vault, *a: mock.Mock(returncode=1, stderr="no", stdout="") if a[0] == "commit" or a[
                0] == "diff" else real(vault, *a)), self.assertRaises(OSError):
            board.rename(self.vault, "p3-clock", "p3-time", "planner", NOW)
        self.assertEqual(folders(), {"p3-clock"}, "put back")
        board.rename(self.vault, "p3-clock", "p3-time", "planner", NOW)
        self.assertEqual(folders(), {"p3-time"})

    def test_a_page_already_there_is_not_written_over(self):
        task = self.task(owner="builders")
        folder = os.path.join(self.vault, "Conformance")
        os.makedirs(folder, exist_ok=True)
        for name in (task, task.replace("builders", "pipes")):
            with open(os.path.join(folder, name + ".md"), "w") as h:
                h.write("# %s\n" % name)
        board.git(self.vault, "add", "-A")
        board.git(self.vault, "commit", "-qm", "two notes")
        with self.assertRaisesRegex(board.Refused, "there already"):
            board.change(self.vault, task, {"owner": "pipes"}, "planner", NOW)
        with open(os.path.join(folder, task.replace("builders", "pipes") + ".md")) as h:
            self.assertIn("pipes", h.read())

    def test_a_page_there_that_names_the_old_one_is_not_written_over(self):
        folder = os.path.join(self.vault, "Decisions")
        os.makedirs(folder, exist_ok=True)
        for name, text in (("p3-clock", "old page\n"), ("p3-watch", "follows [[p3-clock]]\n")):
            with open(os.path.join(folder, name + ".md"), "w") as h:
                h.write(text)
        board.git(self.vault, "add", "-A")
        board.git(self.vault, "commit", "-qm", "two pages")
        with self.assertRaisesRegex(board.Refused, "there already"):
            board.rename(self.vault, "p3-clock", "p3-watch", "planner", NOW)

    def test_a_task_changed_with_the_goal_is_written_though_it_does_not_name_it(self):
        board.add_goal(self.vault, "p4-store", "The store", "planner", NOW)
        task = self.task(goal="p4-store")
        changed = dict(self.load().tasks[task], stays="p4-store")
        with mock.patch.object(board, "_kept", lambda *a: {task: changed}):
            board.change(self.vault, "p3-clock", {"phase": "5"}, "planner", NOW)
        self.assertEqual(self.load().tasks[task].get("stays"), "p4-store")

    def test_two_goals_that_begin_alike_filed_at_one_moment(self):
        together, wrong = threading.Barrier(2, timeout=2), []
        real = board._tells_apart

        def both_look(*a, **kw):
            real(*a, **kw)
            try:
                together.wait()                        # a check outside the write's lock lets both through here
            except threading.BrokenBarrierError:
                pass

        def file_one(name):
            try:
                board.add_goal(self.vault, name, "The store", "planner", NOW)
            except board.Refused as e:
                wrong.append(str(e))
        with mock.patch.object(board, "_tells_apart", both_look):
            threads = [threading.Thread(target=file_one, args=(n,)) for n in ("p3-store", "p3-store-copy")]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(len(wrong), 1, wrong)
        self.assertEqual(len(self.load().goals), 2)

    def test_no_goal_s_name_begins_another_s(self):
        for made in ("p3-clock-store", "p4-clock"):
            with self.subTest(made=made):
                if made.startswith("p3"):
                    with self.assertRaisesRegex(board.Refused, "begin alike"):
                        board.add_goal(self.vault, made, "The store", "planner", NOW)
                else:
                    board.add_goal(self.vault, made, "Another", "planner", NOW)
        with self.assertRaisesRegex(board.Refused, "begin alike"):
            board.rename(self.vault, "p4-clock", "p3-clock-store", "planner", NOW)
        board.add_goal(self.vault, "p5-clock-store", "The store", "planner", NOW)
        with self.assertRaisesRegex(board.Refused, "begin alike"):
            board.change(self.vault, "p3-clock", {"phase": "5"}, "planner", NOW)
        self.assertEqual(board.rename(self.vault, "p3-clock", "p3-clock-store", "planner", NOW)["id"], "p3-clock-store")
        with self.assertRaisesRegex(board.Refused, "begin alike"):
            board.add_goal(self.vault, "p3-clock-store-two", "Another", "planner", NOW)

    def test_a_closed_phase_takes_no_goal(self):
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("phases", {"id": "p2", "number": "2", "opened": "2026-12-01",
                                                                   "closed": "2026-12-02"})], "kit", NOW, "test")
        with self.assertRaisesRegex(board.Refused, "is closed"):
            board.rename(self.vault, "p3-clock", "p2-clock", "planner", NOW)
        self.assertIn("p3-clock", self.load().goals)

    def test_its_phase_is_set_in_either_form(self):
        self.assertEqual(board.change(self.vault, "p3-clock", {"phase": "p8b"}, "planner", NOW)["front"]["phase"], "8b")
        self.assertEqual(board.change(self.vault, "p8b-clock", {"phase": "9"}, "planner", NOW)["id"], "p9-clock")

    def test_a_former_name_is_not_given_to_another_goal(self):
        board.rename(self.vault, "p3-clock", "p3-one-clock", "planner", NOW)
        with self.assertRaisesRegex(board.Refused, "former name of p3-one-clock"):
            board.add_goal(self.vault, "p3-clock", "Another", "planner", NOW)


class PhasesInOrder(Vault):
    def test_a_task_filed_in_one_phase_and_carried_shows_the_phase_it_is_in(self):
        board.add_goal(self.vault, "p8b-pumps", "The pumps", "planner", NOW)
        task = self.task()
        board.change(self.vault, task, {"goal": "p8b-pumps"}, "planner", NOW)
        rec = self.load()
        self.assertEqual(list(rec.tasks), [task])
        self.assertEqual(board._phase_of_goal(rec, rec.tasks[task]["front"]["goal"].strip("[]")), "8b")


    def phases(self, *numbers):
        with board.locked(self.vault):
            board._save_many(self.vault, self.load(), [("phases", {"id": "p" + n, "number": n}) for n in numbers], "kit", NOW,
                             "test")

    def test_the_planner_s_first_phases_the_lists_and_housekeeping_take_them_in_order(self):
        import closing
        import housekeep
        import plannerinstall
        import unplanned
        self.phases("10", "8b", "9", "8")
        self.assertEqual(plannerinstall.first_phases(self.load()), ["8", "8b", "9", "10"])
        for n in ("10", "8b", "9", "8"):
            gid = board.add_goal(self.vault, "p%s-pumps" % n, "The pumps", "planner", NOW)["id"]
            board.add_requirement(self.vault, gid, "The pumps shall stop", "planner", NOW)
            board.add_task(self.vault, None, gid, "Stop them", "planner", NOW, owner="pipes", because="loses data")
        rec = self.load()
        self.assertEqual(housekeep._phase(self.without(rec, "p3-clock")), "8", "a phase with a letter is one")
        self.assertEqual([g["phase"] for g in unplanned.coverage_rows(rec) if g["rule"] == "no must-finish"], ["8", "8b", "9", "10"])
        self.assertEqual([r["phase"] for r in unplanned.view(rec) if r["rule"] == "no must-finish"], ["8", "8b", "9", "10"])
        self.assertEqual(sorted(closing.of(rec).phases, key=board.naming.phase_key), ["8", "8b", "9", "10"])

    def without(self, rec, gid):
        rec.goals = {k: v for k, v in rec.goals.items() if k != gid}
        return rec

    def test_a_gap_s_phase_is_said_in_either_form(self):
        import unplanned
        self.assertEqual([unplanned._phase(n) for n in ("p8b", "8b", "3")], ["8b", "8b", "3"])
        with self.assertRaisesRegex(board.Refused, "a letter for one added between two"):
            unplanned._phase("0.5")

    def test_the_tenth_of_a_kind_comes_after_the_ninth(self):
        names = board.naming
        self.assertEqual(sorted(["p3-t1-wo10-keep-it", "p8b-t2-wo9-keep-it", "wo2-mail"], key=names.sort_key),
                         ["wo2-mail", "p8b-t2-wo9-keep-it", "p3-t1-wo10-keep-it"])
        self.assertEqual(sorted(["p10-a", "p8b-a", "p8-b", "p8-a"], key=names.sort_key), ["p8-a", "p8-b", "p8b-a", "p10-a"])


if __name__ == "__main__":
    unittest.main()
