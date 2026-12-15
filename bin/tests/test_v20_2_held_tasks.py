#!/usr/bin/env python3
"""The first-day faults brief (K4): no task is left that nothing can move.

  released   a held task with no order, whose run request ran with exit 0, leaves held at the next pass: proposed done
             through a check order on the inspector's list, and a task waiting on it is freed (on the planner's list)
  open       one held on a letter now answered is open, and on the unplanned board for the planner
  check      `factory check` on a record holding one such task names it
  running    one whose run request the console has claimed (in runs/running/) stays held while it runs
  claimed    one filed and claimed between two passes (never seen waiting) holds it too
  order      when the check order cannot be written, the task stays held, and the next pass writes it; a task whose
             order is refused does not stop the others being released, and Health names it
  leftover   `factory check` names a task held only on a request a run that stopped short left in runs/running/
  twice      the pass run twice (the install's catch-up runs it) changes nothing the second time

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_held_tasks.py'
"""
import io
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_review44_fourth as F4  # noqa: E402

NOW, MIN = F4.NOW, F4.MIN
RUN = "2026-12-01-owner-clock-t60-the-signing-key"


class Held(F4.Fourth):
    def setUp(self):
        super().setUp()
        import board
        import floor
        floor.session_start = lambda config, stem, prompt, **kw: self.launched.append((stem, prompt))   # a model too
        self.board = board
        rec = board.load(self.vault)
        self.goal = board._goal_of(rec.tasks["clock-t2"])
        g = self.goal
        board.add_task(self.vault, "clock-t60", g, "the signing key", "kit", NOW - 7200, component="owner", kind="chore")
        board.add_task(self.vault, "clock-t61", g, "the signed build", "kit", NOW - 7200, waits_for=["clock-t60"])
        board.change(self.vault, "clock-t60", {"state": "held", "holds": ["[[%s]]" % RUN]}, "kit", NOW - 7200)
        board.change(self.vault, "clock-t61", {"state": "open"}, "kit", NOW - 7200)

    def ran(self, verdict="ran, exit 0"):
        import fleetruns
        handled = os.path.join(fleetruns.queue(self.config()), self.config().layout["handled"])
        os.makedirs(handled, exist_ok=True)
        with open(os.path.join(handled, RUN + ".verdict.md"), "w") as h:
            h.write("# %s\n\n**Verdict:** %s\n" % (RUN, verdict))

    def state(self, tid):
        rec = self.board.load(self.vault)
        return self.board.task_state(rec, tid) or rec.tasks[tid]["front"].get("state")

    def test_held_with_no_order_its_run_clean_leaves_held_and_frees_its_waiter(self):
        import floor
        self.ran()
        self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "proposed done")
        rec = self.board.load(self.vault)
        checks = [o for o in self.board.task_orders(rec, "clock-t60") if o.get("kind") == "met"]
        self.assertEqual(len(checks), 1, rec.orders)
        self.assertEqual((checks[0]["agent"], checks[0]["status"]), ("inspector", "reported"))
        self.assertIn(RUN, str(checks[0].get("report")))
        self.assertIn("orders@clock-t61", [j["id"] for j in floor.order_jobs(rec)], "its waiter is freed")

    def test_the_inspector_confirming_its_check_order_makes_it_done(self):
        self.ran()
        self.turn(NOW)
        rec = self.board.load(self.vault)
        oid = [o["id"] for o in self.board.task_orders(rec, "clock-t60") if o.get("kind") == "met"][0]
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.state("clock-t60"), "done")

    def test_held_on_nothing_now_without_a_clean_run_is_open_and_on_the_unplanned_board(self):
        import unplanned
        self.ran("ran, exit 1")
        self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "open")
        rec = self.board.load(self.vault)
        self.assertEqual(self.board.task_orders(rec, "clock-t60"), [])
        rows = [r for r in unplanned.view(rec) if r.get("holds") == ["clock-t60"]]
        self.assertTrue(rows and rows[0]["who"] == "planner", unplanned.view(rec))

    def test_a_run_request_the_console_is_running_still_holds_it(self):
        import fleetruns
        folder = fleetruns.running_dir(self.config())
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, RUN + ".md"), "w") as h:
            h.write("---\ntask: clock-t60\n---\n")
        self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "held")
        rec = self.board.load(self.vault)
        self.assertEqual(rec.tasks["clock-t60"]["front"].get("holds"), ["[[%s]]" % RUN])
        self.assertFalse(rec.tasks["clock-t60"]["front"].get("released"))

    def running(self, name, age=0):
        """A request filed age seconds ago (by the machine's clock, which `factory check` reads), claimed now: moved
        into runs/running/ by a rename, as fleetruns.claim moves it."""
        import fleetruns
        folder = fleetruns.running_dir(self.config())
        os.makedirs(folder, exist_ok=True)
        filed = os.path.join(fleetruns.queue(self.config()), name + ".md")
        with open(filed, "w") as h:
            h.write("---\ntask: clock-t60\n---\n")
        if age:
            os.utime(filed, (time.time() - age, time.time() - age))
        path = os.path.join(folder, name + ".md")
        os.rename(filed, path)
        return path

    def test_a_run_request_claimed_before_any_pass_saw_it_waiting_holds_it(self):
        import board
        board.change(self.vault, "clock-t60", {"holds": []}, "kit", NOW - 7000)
        claimed = "2026-12-01-trade-clock-t60-the-key-again"
        self.running(claimed)
        self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "held")
        rec = self.board.load(self.vault)
        self.assertEqual(rec.tasks["clock-t60"]["front"].get("holds"), ["[[%s]]" % claimed])

    def test_one_task_whose_check_order_is_refused_does_not_stop_the_others(self):
        import floor
        self.board.add_task(self.vault, "clock-t62", self.goal, "the other key", "kit", NOW - 7200, component="owner",
                            kind="chore")
        self.board.change(self.vault, "clock-t62", {"state": "held"}, "kit", NOW - 7200)
        self.ran()
        real = self.board.add_order

        def refuse(vault, task, *a, **kw):
            if task == "clock-t60":
                raise self.board.Refused("covers: refused for the test")
            return real(vault, task, *a, **kw)
        self.board.add_order = refuse
        try:
            self.turn(NOW)
        finally:
            self.board.add_order = real
        self.assertEqual(self.state("clock-t60"), "held")
        self.assertEqual(self.state("clock-t62"), "open", "released though the task before it was refused")
        self.assertTrue(any("clock-t60" in f["what"] and "check order" in f["what"] for f in floor.findings(self.config())),
                        floor.findings(self.config()))

    def test_the_refused_order_s_finding_goes_once_the_task_is_held_on_something_again(self):
        import floor
        self.ran()
        real = self.board.add_order

        def refuse(*a, **kw):
            raise self.board.Refused("covers: refused for the test")
        self.board.add_order = refuse
        try:
            self.turn(NOW)
            self.assertTrue(any("check order" in f["what"] for f in floor.findings(self.config())))
            config = self.config()
            box = os.path.join(config.correspondence, config.owner_mailbox)
            os.makedirs(box, exist_ok=True)
            with open(os.path.join(box, "2026-12-01-planner-clock-t60-about-the-key.md"), "w") as h:
                h.write("a letter\n")
            self.turn(NOW + MIN)
        finally:
            self.board.add_order = real
        self.assertEqual(self.state("clock-t60"), "held")
        self.assertFalse(any("check order" in f["what"] for f in floor.findings(self.config())),
                         floor.findings(self.config()))

    def two_held(self):
        self.board.add_task(self.vault, "clock-t62", self.goal, "the other key", "kit", NOW - 7200, component="owner",
                            kind="chore")
        self.board.change(self.vault, "clock-t62", {"state": "held"}, "kit", NOW - 7200)

    def test_a_record_that_cannot_be_read_for_one_task_s_order_stops_no_other_task(self):
        import floor
        self.two_held()
        self.ran()
        real = self.board.add_order

        def unreadable(vault, task, *a, **kw):
            if task == "clock-t60":
                raise self.board.Unreadable("a journal that cannot be undone, for the test")
            return real(vault, task, *a, **kw)
        with mock.patch.object(self.board, "add_order", unreadable):
            self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "held")
        self.assertEqual(self.state("clock-t62"), "open")
        self.assertTrue(any("clock-t60" in f["what"] for f in floor.findings(self.config())), floor.findings(self.config()))

    def test_a_vault_write_refused_for_one_task_stops_no_other_task(self):
        import floor
        self.two_held()
        real = self.board.change

        def refuse(vault, nid, *a, **kw):
            if nid == "clock-t60":
                raise OSError(5, "the commit was refused, for the test")
            return real(vault, nid, *a, **kw)
        self.ran("ran, exit 1")
        with mock.patch.object(self.board, "change", refuse):
            self.turn(NOW)
        self.assertEqual(self.state("clock-t60"), "held")
        self.assertEqual(self.state("clock-t62"), "open")
        self.assertTrue(any("clock-t60" in f["what"] for f in floor.findings(self.config())), floor.findings(self.config()))

    def test_a_findings_file_that_cannot_be_written_stops_no_other_task(self):
        import floor
        self.board.add_task(self.vault, "clock-t62", self.goal, "the other key", "kit", NOW - 7200, component="owner",
                            kind="chore")
        self.board.change(self.vault, "clock-t62", {"state": "held"}, "kit", NOW - 7200)
        floor.find(self.config(), "holds", "clock-t60: nothing holds it and %s ran with exit 0, but its check order "
                   "for inspector could not be written (x)" % RUN, NOW - 600,
                   cause={"kind": "task", "task": "clock-t60", "state": "held"})
        config = self.config()
        box = os.path.join(config.correspondence, config.owner_mailbox)
        os.makedirs(box, exist_ok=True)
        with open(os.path.join(box, "2026-12-01-planner-clock-t60-about-the-key.md"), "w") as h:
            h.write("a letter\n")

        def cannot(*a, **kw):
            raise OSError(28, "No space left on device")
        with mock.patch.object(floor, "write_findings", cannot):
            try:
                self.turn(NOW)
            except OSError:                        # the floor's own findings after this pass cannot be written either
                pass
        self.assertEqual(self.state("clock-t60"), "held")
        self.assertEqual(self.state("clock-t62"), "open", "released though the findings file could not be written")

    def test_factory_check_names_a_task_held_only_on_a_run_left_in_running(self):
        import board
        import fleetcheck
        board.change(self.vault, "clock-t60", {"holds": []}, "kit", NOW - 7000)
        left = "2026-12-01-owner-clock-t60-left-behind"
        self.running(left)
        later = time.time() + 3 * 86400                  # three days after it was moved into runs/running/
        out, err = io.StringIO(), io.StringIO()
        with _Env(self.toml), mock.patch("time.time", lambda: later):
            fleetcheck.main([], out=out, err=err)
        self.assertIn("clock-t60", out.getvalue())
        self.assertIn("stopped short", out.getvalue())

    def test_factory_check_does_not_name_a_run_claimed_just_now_that_was_filed_long_ago(self):
        import board
        import fleetcheck
        board.change(self.vault, "clock-t60", {"holds": []}, "kit", NOW - 7000)
        self.running("2026-12-01-owner-clock-t60-waited-long", age=3 * 86400)   # a rename keeps the filing mtime
        out, err = io.StringIO(), io.StringIO()
        with _Env(self.toml):
            fleetcheck.main([], out=out, err=err)
        self.assertNotIn("clock-t60", out.getvalue())

    def test_a_check_order_that_cannot_be_written_leaves_it_held_for_the_next_pass(self):
        self.ran()
        real = self.board.add_order

        def refuse(*a, **kw):
            raise self.board.Refused("covers: refused for the test")
        self.board.add_order = refuse
        try:
            self.turn(NOW)
        finally:
            self.board.add_order = real
        self.assertEqual(self.state("clock-t60"), "held")
        self.turn(NOW + MIN)
        self.assertEqual(self.state("clock-t60"), "proposed done")
        rec = self.board.load(self.vault)
        self.assertEqual(len([o for o in self.board.task_orders(rec, "clock-t60") if o.get("kind") == "met"]), 1)

    def test_factory_check_names_a_task_nothing_can_move(self):
        import fleetcheck
        self.ran()
        out, err = io.StringIO(), io.StringIO()
        with _Env(self.toml):
            rc = fleetcheck.main([], out=out, err=err)
        self.assertEqual(rc, 1, out.getvalue() + err.getvalue())
        self.assertIn("clock-t60", out.getvalue())

    def test_the_pass_twice_changes_nothing_the_second_time(self):
        self.ran()
        self.turn(NOW)
        rec = self.board.load(self.vault)
        log = len(self.board.log_entries(self.vault))
        typed = len(self.typed_to("inspector"))
        self.turn(NOW + MIN)
        self.turn(NOW + 2 * MIN)
        again = self.board.load(self.vault)
        self.assertEqual(sorted(again.orders), sorted(rec.orders))
        self.assertEqual(again.tasks["clock-t60"], rec.tasks["clock-t60"])
        self.assertEqual([e for e in self.board.log_entries(self.vault)[log:] if e.get("id") in ("clock-t60", "clock-t61")],
                         [])
        self.assertLessEqual(len(self.typed_to("inspector")), typed + 1, "told once, if at all, after the first pass")


class _Env:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.old = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.path
        import fleetlib
        fleetlib._CONFIG = None

    def __exit__(self, *a):
        if self.old is None:
            os.environ.pop("FACTORY_TOML", None)
        else:
            os.environ["FACTORY_TOML"] = self.old
        import fleetlib
        fleetlib._CONFIG = None


if __name__ == "__main__":
    unittest.main()
