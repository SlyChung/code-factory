#!/usr/bin/env python3
"""The third review of #45 (v19.3), through the watcher's own turn().

- Blocking 1, the owner's ruling (2026-12-04): a task whose every requirement is already met (`met::`) needs no order
  of a trade, but it still reaches done through the inspector. On the floor's pass the kit writes it one check order
  (`kind: met`), reported, on the inspector's list: the task is proposed done. Confirmed, the task is done and its goal
  can reach review; denied, the order is stuck by denials at once, and the planner writes its replacement.
- Blocking 2: a planner turn that ends without `factory board idle` (its lane idle board.stopped_minutes, nothing
  registered) is treated as a session that went down: the job stays, the session is stopped, one finding names it,
  and it waits floor.grounding_hours whether or not anything was filed. After two such ends in a row the kit holds
  the job and starts it no more for floor.HELD_ROUNDS x grounding_hours (the fourth review), then once again; the
  finding says so. The same bounds a job whose sessions
  go down after filing (the second review's planner 4).

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_third.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as F  # noqa: E402
import test_v19_3_review45_planner as R  # noqa: E402

NOW, MIN, HOUR = R.NOW, R.MIN, R.HOUR


class AllMet(R.Review):
    def setUp(self):
        super().setUp()
        self.no_repository()

    def met_task(self, tid, met=("When x, the y shall z.",), unmet=(), working=True):
        """A task of its own goal, p1-clock7 (the fixture's p1-clock1 has tasks of its own), working or left planned."""
        if "p1-clock7" not in self.board.load(self.vault).goals:
            self.board.add_goal(self.vault, "p1-clock7", "A goal", "planner", NOW - 3600, phase="1")
            if working:
                self.board.change(self.vault, "p1-clock7", {"state": "working"}, "owner", NOW - 3600)
        self.board.add_task(self.vault, tid, "p1-clock7", "a task " + tid, "planner", NOW - 3600, component="store")
        for text in list(met) + list(unmet):
            r = self.run_board("add", "requirement", tid, text, "--spec", "clock-a-r1", where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        reqs = [q["id"] for q in self.board.requirements(self.board.load(self.vault).tasks[tid])]
        for rid in reqs[:len(met)]:
            r = self.run_board("met", rid, "--where", "store/x.py:1", where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        return reqs

    def checks(self, tid):
        rec = self.board.load(self.vault)
        return [o for o in rec.orders.values() if o.get("task") == tid and o.get("kind") == "met"]

    def worked(self, tid):
        rec = self.board.load(self.vault)
        return self.board.task_state(rec, tid) or rec.tasks[tid]["front"].get("state")

    def goal(self):
        rec = self.board.load(self.vault)
        return self.board.goal_state(rec, "p1-clock7") or rec.goals["p1-clock7"]["front"].get("state")

    def test_an_all_met_task_of_a_working_goal_is_proposed_done_with_one_check_order(self):
        self.phase_open()
        reqs = self.met_task("p1-t5-builders")
        for k in range(4):
            self.turn(NOW + k * 10 * MIN)
        got = self.checks("p1-t5-builders")
        self.assertEqual(len(got), 1, "one check order, once")
        o = got[0]
        self.assertEqual((o["agent"], o["status"]), (self.config().inspector, "reported"))
        self.assertEqual(sorted(o["covers"]), sorted(reqs))
        self.assertEqual(self.worked("p1-t5-builders"), "proposed done")
        listed = self.run_board("jobs", self.config().inspector, where="inspector")
        self.assertIn(o["id"], listed.stdout)

    def test_confirmed_the_task_is_done_and_its_goal_ready_for_review(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        self.turn(NOW)
        self.turn(NOW + 10 * MIN)
        oid = self.checks("p1-t5-builders")[0]["id"]
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 20 * MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(self.worked("p1-t5-builders"), "done")
        self.assertEqual(self.goal(), "ready for review")

    def test_denied_it_is_stuck_at_once_and_the_planner_writes_its_replacement(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        self.turn(NOW)
        self.turn(NOW + 10 * MIN)
        oid = self.checks("p1-t5-builders")[0]["id"]
        rid = self.board.requirements(self.board.load(self.vault).tasks["p1-t5-builders"])[0]["id"]
        r = self.run_board("rule", oid, "deny", "--failed", rid, "store/x.py:1 does not meet it: the lock is never taken",
                           where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(oid), "stuck")
        F.make_repository(os.path.join(self.root, "builders", "store"))     # v2.0.0: its replacement is written for a space that is there
        self.assertIn("stuck@" + oid, [j["id"] for j in self.jobs(NOW + 20 * MIN)])
        self.turn(NOW + 20 * MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(len(self.checks("p1-t5-builders")), 1, "no second check order while the first stands")

    def test_a_task_with_one_requirement_not_met_is_untouched(self):
        self.phase_open()
        self.met_task("p1-t5-builders", unmet=("When a, the b shall c.",))
        for k in range(4):
            self.turn(NOW + k * 10 * MIN)
        self.assertEqual(self.checks("p1-t5-builders"), [])
        self.assertNotEqual(self.worked("p1-t5-builders"), "proposed done")

    def test_a_task_of_a_goal_not_working_is_untouched(self):
        self.met_task("p1-t5-builders", working=False)                   # its phase is not open: the goal stays planned
        for k in range(4):
            self.turn(NOW + k * 10 * MIN)
        self.assertEqual(self.checks("p1-t5-builders"), [])


class EndedWithoutIdle(R.Review):
    def ended_early(self, t, *board_args):
        """The planner, up for its job, files (or not) and its lane reads idle past board.stopped_minutes with no
        `factory board idle`."""
        self.up.add("planner")
        if board_args:
            r = self.run_board(*board_args, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("planner", state="idle", last_call=t)
        stop = self.config().board["stopped_minutes"]
        self.turn(t + (stop + 1) * MIN)
        return t + (stop + 1) * MIN

    def test_a_spec_job_ended_without_idle_stays_and_is_named(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)
        t = self.ended_early(NOW + 12 * MIN, "gap", "add", "1", "goal", "the page names no goal's outcome")
        self.assertNotIn("planner", self.up, "its session is stopped")
        self.assertEqual(len(self.spec_jobs(t)), 1, "the spec job is not taken: nothing marked it seen")
        got = self.found("planner down")
        self.assertEqual(len(got), 1)
        self.assertIn("spec@", got[0]["what"])
        self.assertIn("factory board idle", got[0]["what"])
        self.turn(t + 30 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "something filed, still it waits floor.grounding_hours")
        self.turn(t + 2 * HOUR + MIN)
        self.assertEqual(len(self.planner_starts()), 2, "then started again for it")

    def test_after_a_second_such_end_it_is_not_started_a_third_time(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        t = self.ended_early(NOW + 12 * MIN, "gap", "add", "1", "goal", "one")
        self.turn(t + 2 * HOUR + MIN)
        self.assertEqual(len(self.planner_starts()), 2)
        t = self.ended_early(t + 2 * HOUR + 3 * MIN, "gap", "add", "1", "goal", "two")
        lapse = 12 * self.config().floor["grounding_hours"] * 60    # the fourth review of #45 (2): floor.HELD_ROUNDS
        for k in range(0, lapse - 30, 30):
            self.turn(t + k * MIN)
        self.assertEqual(len(self.planner_starts()), 2, "held: not started a third time while the hold stands")
        got = self.found("planner down")
        self.assertEqual(len(got), 1)
        self.assertIn("2 times in a row", got[0]["what"])
        self.assertIn("starts it no more for", got[0]["what"])
        for k in range(lapse - 30, 3 * 24 * 60, 30):
            self.turn(t + k * MIN)
        self.assertLessEqual(len(self.planner_starts()), 2 + 3, "then once a lapse, at most")

    def test_a_session_that_goes_down_after_filing_waits_too(self):
        # the second review's planner 4: started again at once after each such end, with no bound
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.assertEqual(len(self.planner_starts()), 1)
        self.up.add("planner")
        r = self.run_board("add", "goal", "p2-clock9", "Half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("planner", state="offline", last_call=NOW + 5 * MIN)
        self.turn(NOW + 20 * MIN)
        self.turn(NOW + 21 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "it waits floor.grounding_hours")
        for k in range(22, 6 * 60, 10):
            self.turn(NOW + k * MIN)
        self.assertLessEqual(len(self.planner_starts()), 3)

    def test_a_clean_end_resets_the_count(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        t = self.ended_early(NOW + 12 * MIN, "gap", "add", "1", "goal", "one")
        later = t + 2 * HOUR + MIN
        self.turn(later)
        self.up.add("planner")
        r = self.run_board("gap", "add", "1", "goal", "two", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.idle(later + MIN)
        self.lane("planner", state="idle", last_call=later + MIN)
        self.turn(later + 15 * MIN)
        self.turn(later + 16 * MIN)
        self.assertEqual(self.found("planner down"), [])
        self.assertEqual(self.state().get("early") or {}, {})


class HalfFiled(R.Review):
    """Not blocking 3 (the second review's planner 3): an orders job half filed, then down, was not resumed: one order
    written left the task off the list with a requirement no order covers, on the unplanned board only."""
    def two_reqs(self):
        self.phase_open()
        self.task("p1-t5-builders")
        for text in ("When x, the y shall z.", "When a, the b shall c."):
            r = self.run_board("add", "requirement", "p1-t5-builders", text, "--spec", "clock-a-r1", where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        return [q["id"] for q in self.board.requirements(self.board.load(self.vault).tasks["p1-t5-builders"])]

    def test_a_task_with_an_order_and_a_requirement_neither_covered_nor_met_keeps_its_job(self):
        r1, r2 = self.two_reqs()
        r = self.add_order("--covers", r1, task="p1-t5-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()])

    def test_every_requirement_covered_or_met_it_leaves_the_list(self):
        r1, r2 = self.two_reqs()
        r = self.add_order("--covers", r1, task="p1-t5-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("met", r2, "--where", "store/x.py:1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()])

    def test_an_order_from_before_v19_3_covering_nothing_leaves_it_off(self):
        self.two_reqs()
        r = self.add_order(task="p1-t5-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()], "an order with no covers: not the planner's")

    def test_half_filed_then_down_it_is_started_again(self):
        r1, r2 = self.two_reqs()
        self.turn(NOW)
        self.assertEqual(len(self.planner_starts()), 1)
        self.up.add("planner")
        r = self.add_order("--covers", r1, task="p1-t5-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.up.discard("planner")                                 # down before it registered idle
        self.turn(NOW + 5 * MIN)
        self.turn(NOW + 5 * MIN + 2 * HOUR)
        self.assertEqual(len(self.planner_starts()), 2, "started again for the rest of its job")


import test_v19_3_review45_spec as S  # noqa: E402


class SameName(S.Spec):
    """Not blocking 3 (the second review's spec 3): "applied once" went by the letter's file name, so a second change
    order with the same sender, day and subject was refused as applied already. It goes by what the letter says."""
    def test_a_different_change_order_under_a_name_already_applied_is_applied(self):
        first = S.letter(S.section(added=[S.T.ADDED.replace(" ^clock-store-commits-r4", "")]))
        name = self.file(first)
        S.CO().apply(self.config(), name, now=S.T.W.NOW)              # applied, and filed in handled/
        second = S.letter(S.section(prose=[(None, "A tick is one minute.")]))
        name = self.file(second)                                   # the same sender, day and subject
        got = S.CO().apply(self.config(), name, now=S.T.W.NOW)
        self.assertIn("clock-store-commits", got["sections"])
        self.assertEqual(self.page().count("A tick is one minute."), 1)

    def test_the_same_letter_filed_again_under_another_name_is_refused(self):
        text = S.letter(S.section(added=[S.T.ADDED.replace(" ^clock-store-commits-r4", "")]))
        S.CO().apply(self.config(), self.file(text), now=S.T.W.NOW)
        head = self.head()
        with self.assertRaises(S.CO().Refused) as got:
            S.CO().apply(self.config(), self.file(text, name="2026-12-04-claude_design-again.md"), now=S.T.W.NOW)
        self.assertIn("applied already", str(got.exception))
        self.assertEqual(self.head(), head)


class HoldOpenings(R.Review):
    """Not blocking 5: while a spec job waits, no planned goal opens anywhere (the review of #45, spec 7), and Health
    named the planner and the waiting task, never the goal or the hold. After floor.stall_hours a finding names each
    goal ready to open and the job it waits on, and `factory board unplanned` says the same at once."""
    def ready_goal(self):
        self.phase_open()
        for args in (("add", "goal", "p1-clock9", "A goal"),
                     ("add", "task", "p1-clock9", "Its first task", "--component", "store")):
            r = self.run_board(*args, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_ready_goal_held_by_a_waiting_spec_job_is_named_with_the_job(self):
        import floor
        self.ready_goal()
        self.spec_commit("page-a", NOW)                       # a spec change arrives; the planner never comes up
        for k in range(10, 30 * 60, 30):
            self.turn(NOW + k * MIN)
        self.assertEqual(self.board.load(self.vault).goals["p1-clock9"]["front"].get("state"), "planned")
        job = [j["id"] for j in self.spec_jobs(NOW + 30 * HOUR)]
        self.assertEqual(len(job), 1)
        got = [f["what"] for f in floor.findings(self.config()) if "p1-clock9" in f["what"]]
        self.assertEqual(len(got), 1, floor.findings(self.config()))
        self.assertIn(job[0], got[0])
        self.assertIn("no goal opens", got[0])
        r = self.run_board("unplanned", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("p1-clock9", r.stdout)
        self.assertIn(job[0], r.stdout)

    def test_no_finding_before_floor_stall_hours(self):
        import floor
        self.ready_goal()
        self.spec_commit("page-a", NOW)
        for k in range(10, 20 * 60, 30):
            self.turn(NOW + k * MIN)
        self.assertEqual([f for f in floor.findings(self.config()) if "p1-clock9" in f["what"]], [])


class BuiltSection(S.Spec):
    """The owner's ruling (2026-12-04): a change order that touches a built section leaves its built text as it is,
    writes the change in a `> [!pending]` callout naming the change order, and sets the state line to pending; the
    commit's `Replaces:` names each built requirement it changes or removes, for the planner's task (`replaces:`).
    A planned section changes in place, as before."""
    def callout(self, text):
        lines = text.splitlines()
        at = next(i for i, l in enumerate(lines) if l.startswith("> [!pending] change order"))
        out = []
        for l in lines[at:]:
            if not l.startswith(">"):
                break
            out.append(l)
        return "\n".join(out)

    def test_a_changed_built_requirement_goes_in_a_pending_callout(self):
        got = self.apply(S.letter(S.section(changed=[(S.T.R1, S.T.R1_NEW)])))
        text = self.page()
        self.assertIn(S.T.R1, text, "the built text stays")
        self.assertIn("state:: pending · tasks:: [[p1-t2-builders]] ^clock-store-commits", text)
        box = self.callout(text)
        self.assertIn("within a second", box)
        self.assertIn("Changed, clock-store-commits-r1, to read:", box)
        self.assertNotIn("^", box.replace("[!pending]", ""), "no block ID twice on a page (fleetcheck)")
        self.assertEqual(S.CO().moved(self.vault)["replaces"], ["clock-store-commits-r1"])
        self.assertEqual(got["changed"], ["clock-store-commits-r1"])
        self.assertEqual(text.count("> [!pending] [[p1-t5-builders]]"), 1, "the callout already there is kept")

    def test_added_and_removed_in_a_built_section_are_pending_too(self):
        self.apply(S.letter(S.section(added=[S.T.ADDED.replace(" ^clock-store-commits-r4", "")],
                                      removed=[S.T.R2])))
        text = self.page()
        self.assertIn(S.T.R2, text, "a removal waits for its task too")
        box = self.callout(text)
        self.assertIn("Added, as clock-store-commits-r4:", box)
        self.assertIn("Removed: clock-store-commits-r2", box)
        self.assertNotIn("^", box.replace("[!pending]", ""))
        self.assertEqual(S.CO().moved(self.vault)["replaces"], ["clock-store-commits-r2"])

    def test_prose_in_a_built_section_is_pending(self):
        self.apply(S.letter(S.section(prose=[(S.T.PROSE_OLD, S.T.PROSE_NEW)])))
        text = self.page()
        self.assertIn(S.T.PROSE_OLD + "\n", text)
        self.assertIn("and only then", self.callout(text))

    def test_a_planned_section_changes_in_place(self):
        add = ("- When the hour turns twice, the bell shall ring twice.\n"
               "  example:: when the clock reads 15:00, then the bell rings twice")
        self.apply(S.letter(S.section(block="clock-bell", added=[add])))
        text = self.page()
        self.assertIn("ring twice. ^clock-bell-r2", text)
        self.assertNotIn("change order", text)
        self.assertIn("state:: planned ^clock-bell", text)
        self.assertEqual(S.CO().moved(self.vault)["replaces"], [])

    def test_a_built_change_out_of_the_form_or_not_matching_is_refused(self):
        with self.assertRaises(S.CO().Refused) as got:
            self.apply(S.letter(S.section(added=["- The store reads its last commit first on a restart.\n"
                                                 "  example:: when it starts, then it reads it"])))
        self.assertIn("form", str(got.exception))
        with self.assertRaises(S.CO().Refused):
            self.apply(S.letter(S.section(changed=[(S.T.R1.replace("exactly", "just"), S.T.R1_NEW)])))
        self.assertNotIn("change order", self.page())


class FiveForms(unittest.TestCase):
    """The owner's ruling (2026-12-04) on the requirement form: five forms pass, each with its when-and-then example."""
    EXAMPLE = "\n  example:: when the store starts after a stop, then its first read is the last commit"
    PASS = ("When the store restarts, the store shall read its last commit first.",
            "While a tick is open, the store shall hold its observations.",
            "Where a second store is set, the store shall copy each commit to it.",
            "If the last commit cannot be read, then the store shall start empty.",
            "The store shall keep one commit a tick.")
    FAIL = ("If the last commit cannot be read, the store shall start empty.",    # "If" takes "then"
            "while a tick is open, the store shall hold its observations.",       # a capital, as the others
            "The store will keep one commit a tick.",
            "Whenever the store restarts, the store shall read its last commit first.",
            "The store reads its last commit first on a restart.")

    def problems(self, sentence):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "capcheck"))
        import reqform
        return reqform.problems(("- %s ^clock-store-commits-r4%s" % (sentence, self.EXAMPLE)).splitlines())

    def test_each_of_the_five_forms_passes(self):
        for sentence in self.PASS:
            self.assertEqual(self.problems(sentence), [], sentence)

    def test_a_near_miss_is_refused_naming_the_five(self):
        for sentence in self.FAIL:
            got = self.problems(sentence)
            self.assertTrue(got, sentence)
            for form in ("When <condition>,", "While <state>,", "Where <feature>,", "If <condition>, then",
                         "The <thing> shall <result>"):
                self.assertIn(form, " ".join(got), sentence)


import test_v19_2_review44_fifth as F5  # noqa: E402


class Redraw(F5.WrightQuiet):
    """Not blocking 4: one print of the millwright's pane after its turn ended (a redraw, when the owner attaches), and
    the pane read working until the next turn ended, so a new issue was never typed to it. A turn's work is stamped too
    (record.py, on every tool call and on a permission prompt, `<agent>.turn-worked` beside `.turn-ended`): a print
    after the turn ended with no work since is not a turn."""
    def told_of_a_new_issue(self, redraw, worked=None):
        self.pane["wright"] = F5.NOW - 600
        self.ended["wright"] = F5.NOW - 600                  # its last turn ended, and the pane printed as it did
        self.turn(F5.NOW)
        if redraw:
            self.pane["wright"] = F5.NOW + 5 * F5.MIN          # the pane prints once more
        if worked:
            self.worked["wright"] = F5.NOW + 5 * F5.MIN        # ... in a turn: a tool ran
        self.turn(F5.NOW + 6 * F5.MIN)
        self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        for k in range(8, 41, 2):
            self.turn(F5.NOW + k * F5.MIN)
        wo = self.mine()[0]
        return [t for t in self.typed_to("wright") if wo in t]

    def test_a_print_after_the_turn_ended_with_no_work_since_is_no_turn(self):
        self.assertEqual(len(self.told_of_a_new_issue(redraw=True)), 1)

    def test_a_print_in_a_turn_that_has_worked_is_a_turn(self):
        self.assertEqual(self.told_of_a_new_issue(redraw=True, worked=True), [])

    test_a_quiet_pane_whose_turn_has_not_ended_is_not_cleared = None


import test_v18_5_permission_stops as P5  # noqa: E402


class WorkStamp(P5.TheHook):
    """Not blocking 4, the hook's side: record.py stamps `<drain.state_dir>/<agent>.turn-worked` on every tool call and
    on a permission prompt, and a session that starts (or ends) takes it away: a new session has done no work yet."""
    def stamp(self, stem):
        config = self.config()
        return os.path.join(self.tmp, "state", "%s-drain" % config.slug, stem + ".turn-worked")

    def hook(self, stem, payload, config=None):
        import json
        import subprocess
        r = subprocess.run([sys.executable, P5.RECORD, "--config", config or self.toml, stem],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=30,
                           env=dict(os.environ, HOME=self.tmp, XDG_STATE_HOME=os.path.join(self.tmp, "state")))
        return r.returncode, r.stdout, r.stderr

    def test_a_tool_call_and_a_prompt_stamp_the_work_and_a_session_start_takes_it_away(self):
        stem = self.stem_of("trade")                         # every agent's hook stamps; the loop reads the millwright's
        ran = dict(self.COMMON, hook_event_name="PostToolUse", tool_name="Bash", tool_input={}, tool_response={})
        self.assertEqual(self.hook(stem, ran)[:2], (0, ""))
        self.assertTrue(os.path.exists(self.stamp(stem)))
        self.assertEqual(self.hook(stem, dict(self.COMMON, hook_event_name="SessionStart", source="clear"))[:2],
                         (0, ""))
        self.assertFalse(os.path.exists(self.stamp(stem)))
        self.assertEqual(self.hook(stem, self.prompt())[:2], (0, ""))
        self.assertTrue(os.path.exists(self.stamp(stem)))
        self.hook(stem, dict(self.COMMON, hook_event_name="SessionEnd", reason="other"))
        self.assertFalse(os.path.exists(self.stamp(stem)))
        self.hook(stem, self.prompt(kind="idle_prompt"))
        self.assertFalse(os.path.exists(self.stamp(stem)), "only a permission prompt is work")


for _name in dir(P5.TheHook):
    if _name.startswith("test_") and _name not in WorkStamp.__dict__:
        setattr(WorkStamp, _name, None)


if __name__ == "__main__":
    unittest.main()
