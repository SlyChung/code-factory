#!/usr/bin/env python3
"""The second review of #44 (v19.2), each finding red first, each through the watcher's own pass (bin/tests/watched.py).

  F1  the watcher runs the loop: after the floor pass, under the usage gate, and in `factory watch --once`
  F12 (A1) board.denials_before_stuck, a setting (default 1): that many denials go back to the agent, the next makes
      the order stuck; a whole number of 1 or more, refused otherwise; the count starts again after the owner's `free`
  F5  an order in flight at the install (no kind, a floor stage) is one order of two phases, its phase from its stage:
      the confirm of its tests is "tests accepted, code next", never done
  F6  in a converted vault the mail pass and its notice batches type nothing into an agent that works orders: its
      letters are mail orders on its list (K7), and a notice waits for its housekeeping (A3)
  F10 the loop's first run replays no idle registration made before it, and an idle registration never clears a session
      with an order picked or reported
  F11 at most one clear an agent a pass: an owed clear typed, the idle clear of the same turn is not
  F9  each ruling by the inspector is an ending: its session is cleared once its turn ends
  F3  each agent registered idle with work on its list is told (or started) once for each order; `factory board idle`
      is refused while the agent has an order open or picked, naming it; a tell for a working agent is kept until its
      next clear or idle, never dropped
  F4  one order a session: the forms that end an order say to stop, and the kit clears the session; `factory board
      pick` refuses a second pick in a session whose clear is owed, naming why
  F7, A7 a clear is judged by the new session (lanes_now.session and session_t0, the monitor's): it took when a newer
      session is seen, whatever the old one's reading says after; with no session columns, by the context; a clear
      judged not to take is never typed again, and blocks no tell to an idle agent
  F8  a clear owed past board.clear_owed_minutes (default 60) is one finding on Health, and so are that many minutes
      with no monitor lanes at all

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_second.py'
"""
import contextlib
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class F1TheWatcherRunsTheLoop(Wd.Watched):
    def ask(self):
        self.b("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        rec = self.board.load(self.vault)
        return rec.orders[self.wo]["links"][-1]["id"]

    def test_one_watch_once_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        config = self.config()
        with open(self.tmux_up, "w") as h:
            h.write("")
        fw = self.fleetwatch
        saved = fw.lib
        self.addCleanup(setattr, fw, "lib", saved)
        fw.lib = lambda: type("L", (), {"config": staticmethod(lambda: config), "letter_date": saved().letter_date})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(fw.main(["--once"]), 0)
        self.assertEqual(self.status(self.wo), "open", out.getvalue())

    def test_the_loop_runs_after_the_floor_pass(self):
        got = self.turn()
        self.assertEqual(list(got), ["runs", "floor", "loop", "mail", "open", "morning"])

    def test_one_turn_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.turn(NOW)
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.status(self.wo), "open")

    def test_nothing_runs_while_the_gate_is_shut(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        self.gate = True
        self.assertEqual(self.turn(NOW), {})
        self.assertEqual(self.status(self.wo), "held")


class F12DenialsBeforeStuck(Wd.Watched):
    def setting(self, value):
        self.write_config(Wd.CONFIG + "\n[board]\ndenials_before_stuck = %s\n" % value)

    def report(self):
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit")

    def deny(self, notes):
        r = self.run_board("rule", self.wo, "deny", "--failed", "clock-t2-r1", notes, where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_default_is_one_the_second_denial_makes_it_stuck(self):
        self.assertEqual(self.config().board["denials_before_stuck"], 1)
        self.report()
        self.deny("the test pins setup")
        self.assertEqual(self.status(self.wo), "picked")
        self.report()
        self.deny("still pins setup")
        self.assertEqual(self.status(self.wo), "stuck")
        self.assertIn("denied twice", self.order()["stuck"])

    def test_three_denials_go_back_to_the_agent_through_the_watcher_the_fourth_makes_it_stuck(self):
        self.setting(3)
        self.turn(NOW)
        for n in range(1, 4):
            self.report()
            self.turn(NOW + (3 * n - 2) * MIN)
            self.deny("not yet, round %d" % n)
            self.turn(NOW + (3 * n - 1) * MIN)
            self.assertEqual(self.status(self.wo), "picked", "denial %d goes back" % n)
            self.assertIn("%s was denied: failed clock-t2-r1: 1. clock-t2-r1, exercises, at store/x.py:1: not yet, round %d" % (self.wo, n), " ".join(self.typed_to("builders")))
        self.report()
        self.deny("not yet, round 4")
        self.assertEqual(self.status(self.wo), "stuck")
        self.assertIn("denied 4 times (failed clock-t2-r1): 1. clock-t2-r1, exercises, at store/x.py:1: not yet, round 4", self.order()["stuck"])

    def test_a_value_that_is_not_a_whole_number_of_1_or_more_is_refused(self):
        import factory_config
        for value in ('"x"', "0", "true", "1.5"):
            self.setting(value)
            with self.assertRaises(factory_config.ConfigError) as caught:
                self.config()
            self.assertIn("board.denials_before_stuck", str(caught.exception))

    def test_the_count_starts_again_after_the_owner_frees_it(self):
        self.report()
        self.deny("one")
        self.report()
        self.deny("two")
        self.assertEqual(self.status(self.wo), "stuck")
        r = self.run_board("free", self.wo, session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.b("pick", self.wo)
        self.report()
        self.deny("three, the first since it was freed")
        self.assertEqual(self.status(self.wo), "picked")


class F5InFlightOrdersAreOne(Wd.Watched):
    def rule(self, oid, verdict, *notes):
        r = self.run_board("rule", oid, verdict, *notes, where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_confirm_of_a_converted_tests_order_is_tests_accepted_code_next(self):
        wo = self.converted(40, "readers", "tests with the inspector", commits={"tests": "abc1234"})
        o = self.order(wo)
        self.assertEqual((o["status"], o.get("kind"), o.get("phase")), ("reported", None, None), "as converted")
        self.turn(NOW)
        # its new session after the install finds nothing open on its list: housekeeping, then idle (F3 tells it)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW + MIN // 2)
        self.rule(wo, "confirm")
        self.turn(NOW + MIN)
        o = self.order(wo)
        self.assertEqual((o["status"], o.get("phase")), ("picked", "code"))
        self.assertEqual(o["frozen"]["commit"], "abc1234", "its tests frozen at the commit they were inspected at")
        said = " ".join(self.typed_to("readers"))
        self.assertIn("%s: tests accepted, code next" % wo, said)
        self.assertNotIn("denied", said)
        r = self.run_board("done", wo, "--commit", "def5678", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.rule(wo, "confirm")
        self.assertEqual(self.status(wo), "done", "the code confirmed: done")

    def test_a_converted_code_order_confirmed_is_done(self):
        wo = self.converted(41, "readers", "code done", commits={"tests": "abc1234", "code": "def5678"})
        self.turn(NOW)
        self.rule(wo, "confirm")
        self.turn(NOW + MIN)
        self.assertEqual(self.status(wo), "done")

    def test_a_converted_order_at_code_out_reports_code_with_no_tests(self):
        wo = self.converted(42, "readers", "code out", commits={"tests": "abc1234"})
        self.assertEqual(self.status(wo), "picked")
        r = self.run_board("done", wo, "--commit", "def5678", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(wo), "reported")


class F6NoMailPokesForListTypes(Wd.Watched):
    def setUp(self):
        super().setUp()
        self.up.add("planner")                  # v19.3 (K1): the planner, where the orchestrator was
        self.letter("readers", "the-parser-moved", 120, sender="builders", ask="awareness, no action")
        self.letter("readers", "which-parser", 120, sender="builders", ask="a reply: which parser?")
        self.letter("planner", "a-plan", 120, sender="keeper", ask="a reply: which task first?")

    def pokes(self):
        import fleetwatch
        return [(e.get("agent"), e.get("kind")) for e in fleetwatch.read_log(self.config(), NOW + 3 * 3600)
                if e.get("kind") in ("poke", "notice_batch", "probe")]

    def test_the_mail_pass_types_nothing_into_a_list_working_agent(self):
        for k in range(3):
            got = self.turn(NOW + k * 3600)
            self.assertEqual([o for o in got["mail"] if o[0] == "readers" and not o[1].startswith("not:")], [], got["mail"])
        said = self.typed_to("readers")
        self.assertFalse([k for k in said if "unread letter" in k or "notice" in k], said)
        self.assertNotIn("readers", [a for a, _ in self.pokes()])

    def test_the_planner_that_works_no_orders_is_never_typed_to(self):
        # v19.3 (K1): the agent that works no orders was the orchestrator, poked for its mail; it retired, and the
        # planner, the one type left off the job lists, is started for one job and never typed to, mail or none
        self.turn(NOW)
        self.assertEqual(self.typed_to("planner"), [])
        self.assertNotIn("planner", [a for a, k in self.pokes() if k in ("poke", "notice_batch")])


class F10NoReplay(Wd.Watched):
    def test_an_idle_registered_before_the_loop_s_first_run_is_not_replayed(self):
        self.board.idle(self.vault, "builders", "builders", NOW - 3600)    # v19.1's command, before the loop ran
        self.assertEqual(self.status(self.wo), "picked")
        self.turn(NOW)
        self.turn(NOW + MIN)
        self.assertEqual(self.typed_to("builders"), [], "a session with a picked order is not cleared by the install")

    def test_an_idle_registration_never_clears_a_session_with_an_order_reported(self):
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        self.board.idle(self.vault, "builders", "builders", NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.clears(), [], "it waits for its verdict")


class F11OneClearAPass(Wd.Watched):
    def setUp(self):
        super().setUp()
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)

    def test_an_owed_clear_and_an_idle_in_the_same_turn_are_one_clear(self):
        self.turn(NOW)
        r = self.run_board("stuck", self.ro, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("readers", state="working", last_call=NOW + MIN)
        self.turn(NOW + MIN)
        self.assertEqual(self.clears("readers"), [], "its turn runs")
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.lane("readers", state="idle", last_call=NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.clears("readers"), ["/clear"], self.typed_to("readers"))
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.clears("readers"), ["/clear"], "and none the pass after")


class F9TheInspectorIsCleared(Wd.Watched):
    def test_the_inspector_is_cleared_once_after_each_ruling(self):
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", ro, where="readers").returncode, 0)
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        r = self.run_board("done", ro, "--commit", "abc1234", "--test", "clock-t2-r1=test_two", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + MIN)
        self.assertEqual(self.run_board("rule", self.wo, "confirm", where="inspector").returncode, 0)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.clears("inspector"), ["/clear"], self.typed_to("inspector"))
        self.assertIn("factory board jobs inspector", self.typed_to("inspector")[-1])
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.clears("inspector"), ["/clear"], "once")
        self.assertEqual(self.run_board("rule", ro, "deny", "--failed", "clock-t2-r1", "the test pins setup", where="inspector").returncode, 0)
        self.lane("inspector", state="working", last_call=NOW + 4 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.clears("inspector"), ["/clear"], "not while its turn runs")
        self.lane("inspector", state="idle", last_call=NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.clears("inspector"), ["/clear", "/clear"])


class F3IdleAgentsAreToldOfTheirWork(Wd.Watched):
    def setUp(self):
        super().setUp()
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)

    def idle(self, stem="readers"):
        r = self.run_board("idle", stem, where=stem)
        self.assertEqual(r.returncode, 0, r.stderr)

    def told_of(self, oid, stem="readers"):
        return [k for k in self.typed_to(stem) if k.startswith(oid + " ") or k.startswith(oid + ":")] + \
            [l for s, l in self.launched if s == stem and l.startswith(oid)]

    def test_a_new_order_for_an_idle_agent_is_told_once(self):
        """A: a new order is written for an idle agent."""
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        self.run_board("stuck", self.ro, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW)
        self.idle()
        self.turn(NOW + MIN)
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        new = r.stdout.split()[0]
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.told_of(new)), 1, self.typed_to("readers"))
        self.assertIn("factory board jobs readers", self.told_of(new)[0])

    def test_a_denial_after_the_verdict_wait_reaches_the_idle_reporter_once(self):
        """B: no verdict in 30 minutes, the reporter cleared, idle; the inspector then denies (reported -> open)."""
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        self.turn(NOW)
        r = self.run_board("done", self.ro, "--commit", "abc1234", "--test", "clock-t2-r1=test_one", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + MIN)
        self.turn(NOW + 32 * MIN)
        self.assertEqual(self.clears("readers"), ["/clear"], "cleared past the verdict wait")
        self.idle()
        self.turn(NOW + 33 * MIN)
        self.assertEqual(self.run_board("rule", self.ro, "deny", "--failed", "clock-t2-r1", "the test pins setup", where="inspector").returncode, 0)
        self.assertEqual(self.status(self.ro), "open")
        self.turn(NOW + 34 * MIN)
        self.turn(NOW + 35 * MIN)
        self.assertEqual(len(self.told_of(self.ro)), 1, self.typed_to("readers"))
        self.assertIn("the test pins setup", self.told_of(self.ro)[0])

    def test_an_order_freed_during_housekeeping_refuses_the_idle_and_its_tell_is_kept(self):
        """C: the order is freed while the agent does housekeeping, and the agent then registers idle."""
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        self.turn(NOW)
        r = self.run_board("ask", self.ro, "--to", "keeper", "--question", "Which clock?", "--where", "the store",
                           where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + MIN)                                     # held: cleared
        q = self.order(self.ro)["links"][-1]["id"]
        self.lane("readers", state="working", last_call=NOW + 2 * MIN)       # its housekeeping
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.status(self.ro), "open")
        self.assertEqual(self.told_of(self.ro), [], "not while it works")
        self.assertEqual([t["order"] for t in self.loop.read_state(self.config())["tells"]], [self.ro], "kept")
        r = self.run_board("idle", "readers", where="readers")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(self.ro, r.stderr)

    def test_idle_is_refused_while_an_order_is_picked(self):
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        r = self.run_board("idle", "readers", where="readers")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("%s is picked" % self.ro, r.stderr)

    def test_a_mail_order_whose_letter_is_filed_does_not_refuse_the_idle(self):
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        self.run_board("stuck", self.ro, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW)
        name = self.letter("readers", "which-parser", 30, sender="builders", ask="a reply: which parser?")
        self.turn(NOW + 10 * MIN)                                # past watch.mail_minutes: a mail order
        mail = [o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "mail"]
        self.assertEqual([o["status"] for o in mail], ["open"])
        os.makedirs(os.path.join(self.root, "mail", "readers", "handled"), exist_ok=True)
        os.rename(os.path.join(self.root, "mail", "readers", name),
                  os.path.join(self.root, "mail", "readers", "handled", name))       # its housekeeping filed it
        self.idle()


class F4OneOrderASession(Wd.Watched):
    def pick(self, oid):
        return self.run_board("pick", oid, where="builders")

    def test_a_clear_owed_for_one_order_never_lands_on_the_next(self):
        self.turn(NOW)
        self.b("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        self.lane("builders", state="working", last_call=NOW + MIN)
        r = self.pick(self.other)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("one order a session", r.stderr)
        self.assertIn(self.wo, r.stderr)
        self.turn(NOW + MIN)
        r = self.pick(self.other)
        self.assertEqual(r.returncode, 2, "the clear owed: %s" % r.stdout)
        self.assertIn("one order a session", r.stderr)
        self.lane("builders", state="idle", last_call=NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.clears(), ["/clear"])
        r = self.pick(self.other)
        self.assertEqual(r.returncode, 0, "its next session picks: %s" % r.stderr)
        self.b("done", self.other, "--commit", "abc1234")
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.clears(), ["/clear"], "no clear while it waits for its verdict")
        r = self.run_board("rule", self.other, "deny", "--failed", "clock-t2-r1", "the test pins setup", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 5 * MIN)
        self.assertIn("%s was denied: failed clock-t2-r1: 1. clock-t2-r1, exercises, at store/x.py:1: the test pins setup" % self.other, self.typed_to("builders")[-1])
        self.assertEqual(self.clears(), ["/clear"])
        self.assertEqual(self.status(self.other), "picked")

    def test_a_pick_while_an_order_waits_for_its_verdict_is_refused(self):
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        r = self.pick(self.other)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("verdict", r.stderr)

    def test_a_second_picked_order_is_refused(self):
        r = self.pick(self.other)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("%s is picked" % self.wo, r.stderr)

    def test_the_forms_that_end_an_order_say_stop(self):
        import kitskills
        with open(os.path.join(Wd.L.W.BIN, "..", "method", "the-loop.md")) as h:
            page = h.read()
        self.assertNotIn("move on to your next order", page.lower())
        for heading in ("Report stuck", "Ask a question", "File a run request", "Wait on an order", "Report done"):
            body = kitskills.section(page, heading)
            self.assertIn("stop", body.lower(), heading)
        for (kind, name), _ in kitskills.SKILLS.items():
            with open(kitskills.path_of(kind, name)) as h:
                self.assertNotIn("move on to your next order", h.read().lower(), (kind, name))


class A7TheClearIsJudgedByTheNewSession(Wd.Watched):
    stamps = False            # v20.3 (K1): these clears do not take: the CLI begins no new session
    """F7 and A7: the monitor writes each lane's session id and the time it began (lanes_now.session, session_t0); a
    clear took when a newer session is seen. The first factory's shape: the old session's reading keeps arriving after
    the new session's start."""
    sessions = True

    def setUp(self):
        super().setUp()
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)

    def did_not_take(self):
        import floor
        return [f for f in floor.findings(self.config()) if "did not take" in f["what"]]

    def held(self):
        self.lane("readers", ctx=30000, last_call=NOW, session="sess-a", session_t0=NOW - 3600)
        self.turn(NOW)
        r = self.run_board("ask", self.ro, "--to", "keeper", "--question", "Which clock?", "--where", "the store",
                           where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + MIN)                                     # held: cleared at 30k
        self.assertEqual(self.clears("readers"), ["/clear"])

    def test_a_new_session_at_19k_after_30k_is_a_clear_that_took_and_the_tell_is_delivered(self):
        self.held()
        self.lane("readers", ctx=19000, last_call=NOW + MIN + 40, session="sess-b", session_t0=NOW + MIN + 5)
        self.turn(NOW + 2 * MIN)
        for n in (3, 8, 15, 30):                                 # the old session's reading keeps arriving
            self.lane("readers", ctx=30500, last_call=NOW + n * MIN, session="sess-a", session_t0=NOW - 3600)
            self.turn(NOW + n * MIN)
        self.assertEqual(self.did_not_take(), [], "Health is not told otherwise")
        self.assertEqual(self.clears("readers"), ["/clear"], "nothing typed twice")
        self.lane("readers", ctx=19000, last_call=NOW + 31 * MIN, session="sess-b", session_t0=NOW + MIN + 5)
        r = self.run_board("idle", "readers", where="readers")   # its housekeeping done
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 31 * MIN)
        q = self.order(self.ro)["links"][-1]["id"]
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + 32 * MIN)
        self.turn(NOW + 32 * MIN)
        self.turn(NOW + 33 * MIN)
        self.assertEqual(self.status(self.ro), "open")
        told = [k for k in self.typed_to("readers") if k.startswith(self.ro)]
        self.assertEqual(len(told), 1, self.typed_to("readers"))
        self.assertEqual(self.loop.read_state(self.config())["tells"], [])
        self.assertEqual(self.did_not_take(), [])

    def test_only_the_old_session_seen_is_a_clear_that_did_not_take_once_and_never_typed_again(self):
        self.held()
        for n in (3, 8, 15, 30):
            self.lane("readers", ctx=9000, last_call=NOW + n * MIN, session="sess-a", session_t0=NOW - 3600)
            self.turn(NOW + n * MIN)
        # the first-day faults brief (K3): tried once more when the check falls due with its turn over, then never again
        self.assertEqual(self.clears("readers"), ["/clear", "/clear"], "fail closed: never typed a third time")
        self.assertEqual(len(self.did_not_take()), 1, self.did_not_take())
        self.assertIn("readers", self.did_not_take()[0]["what"])

    def test_a_session_that_began_before_the_clear_is_not_the_new_one(self):
        self.held()
        self.lane("readers", ctx=9000, last_call=NOW + 3 * MIN, session="sess-c", session_t0=NOW - 60)
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + 15 * MIN)                                # K3: not taken, typed once more
        self.assertEqual(self.clears("readers"), ["/clear", "/clear"])
        self.turn(NOW + 30 * MIN)
        self.assertEqual(len(self.did_not_take()), 1)

    def test_with_no_session_columns_the_context_check_still_judges(self):
        self.sessions = False
        self.held()
        self.lane("readers", ctx=12000, last_call=NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        self.turn(NOW + 15 * MIN)
        self.assertEqual(self.did_not_take(), [])

    def test_read_lanes_gives_the_session_or_none(self):
        import fleetfresh
        self.lane("readers", session="sess-a", session_t0=NOW - 3600)
        self.write_lanes(NOW)
        got = fleetfresh.read_lanes(self.config(), NOW)["readers"]
        self.assertEqual((got.get("session"), got.get("session_t0")), ("sess-a", NOW - 3600))
        self.sessions = False
        self.write_lanes(NOW)
        got = fleetfresh.read_lanes(self.config(), NOW)["readers"]
        self.assertEqual((got["session"], got["session_t0"]), (None, None))
        self.assertEqual(got["context_tokens"], 90000)


class F8AnOwedClearIsOnHealth(Wd.Watched):
    """F8: an owed clear past board.clear_owed_minutes (default 60) is one finding on Health, and so are that many
    minutes with no monitor lanes at all."""

    def said(self, word):
        import floor
        return [f for f in floor.findings(self.config()) if word in f["what"]]

    def test_a_clear_owed_past_the_bound_is_one_finding_gone_once_it_is_typed(self):
        self.turn(NOW)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.lane("builders", state="waiting", last_call=NOW)        # e.g. a permission prompt: nothing is typed
        self.turn(NOW + MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(self.said("owed"), [], "under the bound")
        self.turn(NOW + 61 * MIN)
        self.turn(NOW + 62 * MIN)
        self.turn(NOW + 90 * MIN)
        self.assertEqual(len(self.said("owed")), 1, self.said(""))
        self.assertIn("builders", self.said("owed")[0]["what"])
        self.assertEqual(self.clears(), [], "still never mid-turn")
        self.lane("builders", state="idle", last_call=NOW + 91 * MIN)
        self.turn(NOW + 91 * MIN)
        self.assertEqual(self.clears(), ["/clear"])
        self.turn(NOW + 92 * MIN)
        self.assertEqual(self.said("owed"), [], "gone once typed")
        self.assertEqual(self.config().board["clear_owed_minutes"], 60, "the default")

    def test_the_bound_is_a_setting(self):
        import factory_config
        self.write_config(Wd.CONFIG + "\n[board]\nclear_owed_minutes = 5\n")
        self.turn(NOW)
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.lane("builders", state="working", last_call=NOW)
        self.turn(NOW + MIN)
        self.turn(NOW + 7 * MIN)
        self.assertEqual(len(self.said("owed")), 1)
        for value in ('"x"', "0", "1.5"):
            self.write_config(Wd.CONFIG + "\n[board]\nclear_owed_minutes = %s\n" % value)
            with self.assertRaises(factory_config.ConfigError) as caught:
                self.config()
            self.assertIn("board.clear_owed_minutes", str(caught.exception))

    def test_no_lanes_for_the_bound_is_one_finding(self):
        path = self.config().monitor["history_db"]
        self.write_lanes = lambda now: os.path.exists(path) and os.remove(path)     # no monitor database
        # the loop's own finding; the first-day faults brief (K2) also names each agent whose pane cannot be read
        loop = lambda: [f for f in self.said("no monitor lanes") if f["letter"] == "loop"]   # noqa: E731
        self.turn(NOW)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(loop(), [], "under the bound")
        self.turn(NOW + 61 * MIN)
        self.turn(NOW + 75 * MIN)
        self.assertEqual(len(loop()), 1, self.said(""))
        del self.write_lanes                                             # the monitor back
        self.turn(NOW + 76 * MIN)
        self.turn(NOW + 77 * MIN)
        self.assertEqual(loop(), [])


for _cls in (F1TheWatcherRunsTheLoop, F12DenialsBeforeStuck, F5InFlightOrdersAreOne, F6NoMailPokesForListTypes,
             F10NoReplay, F11OneClearAPass, F9TheInspectorIsCleared, F3IdleAgentsAreToldOfTheirWork, F4OneOrderASession,
             A7TheClearIsJudgedByTheNewSession, F8AnOwedClearIsOnHealth):
    for _name in dir(Wd.L.Loop):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
