#!/usr/bin/env python3
"""v2.0.0 (part 6, K1): a repair the machine stops half way, one that cannot be taken out, and one the kit cannot work on
(bin/repair.py's recover and undo, bin/restarts.py's work), on the toy factory of test_v20_5_repair.py.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_half_way.py'
"""
import functools
import os
import shutil
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]
import test_v20_5_repair as R  # noqa: E402
import repair  # noqa: E402

TOY = R.TOY


class HalfWay(R.Base):
    def half(self, p):
        """The machine stops between the first byte written and the last."""
        with mock.patch.object(repair, "git_apply", side_effect=self.write_half), self.assertRaises(KeyboardInterrupt):
            self.carry(p["id"])
        self.assertNotEqual(self.toy(), TOY)

    def write_half(self, cwd, diff, check=False):
        if check or not cwd.startswith(self.kit):
            return self.real(cwd, diff, check)
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def ans")
        raise KeyboardInterrupt

    def setUp(self):
        super().setUp()
        self.real = repair.git_apply

    def test_a_repair_applied_half_way_when_the_machine_stops(self):
        import restarts
        p = self.read()
        self.half(p)
        self.assertEqual(restarts.pending(self.config()), ["repairs"])
        lines = repair.recover(self.config(), kit=self.kit)
        self.assertIn("half applied: put back bin/toy.py", lines[0])
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "read"))
        self.carry(p["id"])
        self.assertIn("return 42", self.toy())

    def test_one_nobody_is_at_work_on_is_named_and_the_owner_s_undo_takes_it_off_for_good(self):
        p = self.read()
        self.half(p)
        self.assertIn("repair %s was stopped half way" % p["id"], "\n".join(repair.status_lines(self.config(), self.kit)))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("factory repair undo %s puts them back" % p["id"], out)
        with mock.patch("fleetlib.config", self.config), mock.patch("fleetlib.owner_shell_refusal", lambda *a, **k: None), \
                mock.patch.object(repair, "recover", functools.partial(repair.recover, kit=self.kit)), \
                mock.patch("restarts.after_repair", lambda *a: None):
            repair.body(["undo", p["id"]], None)
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "undone"))

    def test_twice_and_it_is_not_tried_again(self):
        p = self.read()
        for _ in range(2):
            self.half(p)
            repair.recover(self.config(), kit=self.kit)
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "refused"))

    def test_one_that_failed_and_was_put_back_is_not_applied_again_when_the_machine_stops_then(self):
        p, real = self.read(), repair.run_tests
        with mock.patch.object(repair, "run_tests", lambda cwd, tests, *a: (1, "no") if cwd == self.kit else real(cwd, tests, *a)), \
                mock.patch.object(repair, "still_down", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.carry(p["id"])
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "undone"))
        repair.recover(self.config(), kit=self.kit)
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "undone"))
        self.assertIn("its test fails on the installed kit", self.letter("issues", "put-back"))
        self.assertFalse(os.path.lexists(repair.applying_path(self.config())))

    def test_a_not_fixed_one_whose_undo_stopped_half_way_is_told_as_put_back(self):
        p = self.applied()
        repair.report(self.config(), p["id"], "it is still 41", "wright", not_fixed=True)
        with mock.patch.object(repair, "put_back", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            repair.undo(self.config(), p["id"], kit=self.kit)
        repair.recover(self.config(), kit=self.kit)
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "undone"))
        self.assertIn("Look for the cause again", self.letter("issues", "undone"))

    def test_a_repair_goes_back_whatever_became_of_what_was_filed(self):
        for lost in ("diff", "json"):
            for stopped in (False, True):
                with self.subTest(lost=lost, stopped=stopped):
                    p = self.read()
                    self.carry(p["id"])
                    self.assertEqual(self.state(p["id"]), "applied")
                    os.remove(repair.proposal_path(self.config(), p["id"], lost))
                    if stopped:
                        repair.write_json(repair.applying_path(self.config()), {"repair": p["id"], "at": 1.0, "undo": True})
                        repair.recover(self.config(), kit=self.kit)
                    else:
                        repair.undo(self.config(), p["id"], kit=self.kit)
                    state = repair.read_json(repair.proposal_path(self.config(), p["id"]), None)["state"]
                    self.assertEqual((self.toy(), state, repair.repairs(self.config())), (TOY, "undone", []))
                    self.assertFalse(os.path.lexists(repair.applying_path(self.config())))
                    shutil.rmtree(repair.folder(self.config()))

    def test_an_undo_stopped_half_way_stays_undone(self):
        p = self.applied()
        with mock.patch.object(repair, "put_back", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            repair.undo(self.config(), p["id"], kit=self.kit)
        repair.recover(self.config(), kit=self.kit)
        self.assertEqual((self.toy(), self.state(p["id"]), repair.repairs(self.config())), (TOY, "undone", []))

    def test_kept_files_that_are_not_whole_put_nothing_back(self):
        p = self.applied()
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", "0"), "w") as h:
            h.write("")
        with self.assertRaises(repair.Refused):
            repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertIn("return 42", self.toy())

    def test_given_up_it_is_a_letter_and_what_ran_it_is_started_again(self):
        p, ran = self.read(), []
        for _ in range(2):
            self.half(p)
            repair.recover(self.config(), kit=self.kit, after=lambda files: ran.append(files))
        self.assertIn("stopped half way 2 times", self.letter("issues", "refused"))
        self.assertEqual(ran, [["bin/toy.py"]] * 2)

    def work(self):
        """The worker's turn, on the toy's kit."""
        import restarts
        with mock.patch.multiple(repair, **{n: functools.partial(getattr(repair, n), kit=self.kit) for n in (
                "undo", "recover")}, carry=functools.partial(repair.carry, kit=self.kit, suites=lambda c, b: (0, "total 1 passed"))), \
                mock.patch.object(restarts, "after_repair", lambda c, f: None):
            return restarts.work(self.config(), "repairs")

    def test_one_that_did_not_mend_it_and_cannot_be_taken_out_is_told_once(self):
        import restarts
        p = self.applied()
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# by hand\n")
        repair.report(self.config(), p["id"], "it still answers 41", "wright", not_fixed=True)
        self.assertEqual(restarts.pending(self.config()), ["repairs"])
        self.work()
        self.assertEqual((self.state(p["id"]), restarts.pending(self.config())), ("applied", []))
        repair.report(self.config(), p["id"], "it still answers 41, and more", "wright")
        self.letter("issues", "stays")
        self.assertIn("factory repair undo p1", self.letter("owner", "stays"))

    def test_one_the_kit_cannot_work_on_holds_up_no_other_and_is_given_up(self):
        first, second = self.read(), self.read(fault="and another")
        real = repair.shown

        def shown(raw, tests, *a, **k):
            if repair.load(self.config(), first["id"])["state"] == "read":
                raise OSError("no space left")
            return real(raw, tests, *a, **k)
        with mock.patch.object(repair, "shown", shown), mock.patch.object(repair, "filed", lambda c, real=repair.filed: real(c)[:1]):
            self.work()
            self.assertEqual(self.state(first["id"]), "read", "once more")
            self.work()
        self.assertEqual(self.state(first["id"]), "refused")
        self.assertIn("no space left", self.letter("issues", "refused"))

        def undo(*a, **k):
            raise OSError("a disk's own fault")
        with mock.patch.object(repair, "undo", undo):
            for q in (first,):
                q = repair.load(self.config(), q["id"])
                q["state"] = "undo"
                repair.save(self.config(), q)
            self.work()
        self.assertEqual(self.state(second["id"]), "applied", "the next one was reached")

    def test_after_the_owner_s_down_it_waits(self):
        import restarts
        p = self.read()
        with mock.patch.object(restarts, "stopped", lambda c, name=None: True):
            self.assertIn("waits: the owner stopped", self.carry(p["id"])[0])
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "read"))

    def test_a_kit_that_cannot_be_made_whole_is_told_to_the_owner_once(self):
        p = self.read()
        self.half(p)
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", "0"), "w") as h:
            h.write("")
        self.work()
        self.work()
        self.assertIn("not whole", self.letter("owner", "kit-not-whole"))

    def test_what_fails_half_way_is_said_as_it_ends(self):
        p = self.read()
        q = repair.load(self.config(), p["id"])
        q["troubles"] = 1
        repair.save(self.config(), q)
        with mock.patch.object(repair, "note_try", side_effect=OSError("no space left")):
            self.work()
            self.assertEqual((self.state(p["id"]), self.letters("issues")), ("read", []), "tried again, and nothing else said")
            self.work()
        self.assertEqual(self.state(p["id"]), "refused")
        self.letter("issues", "refused")

    def test_what_does_not_come_up_after_it_is_put_back_is_told(self):
        p = self.read()
        self.carry(p["id"], after=lambda files: "the MCP server did not come up again: x")
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "undone"))
        self.assertIn("the MCP server did not come up", self.letter("owner", "not-up-again"))
        self.assertIn("with the files put back", self.letter("issues", "put-back"))

    def test_an_install_mends_what_cannot_be_put_back(self):
        p = self.read()
        self.half(p)
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", "0"), "w") as h:
            h.write("")
        self.work()
        self.assertTrue(repair.not_whole(self.config()))
        self.git("checkout", "-q", "HEAD", "--", ".")
        repair.made_whole(self.config())
        self.assertEqual((repair.not_whole(self.config()), self.state(p["id"])), (False, "undone"))
        self.work()
        self.assertEqual(self.toy(), TOY)

    def test_an_undo_refused_for_what_was_kept_leaves_the_kit_free(self):
        p = self.applied()
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", "0"), "w") as h:
            h.write("")
        with self.assertRaises(repair.Refused):
            repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertFalse(os.path.exists(repair.applying_path(self.config())))

    def test_one_worker_at_a_time(self):
        import restarts
        with restarts.worker(self.config()) as one:
            with restarts.worker(self.config()) as two:
                self.assertEqual((one, two), (True, False))
            self.assertFalse(restarts.spawn(self.config(), "repairs"))

    def test_the_worker_is_not_told_of_the_session_tmux_was_first_started_in(self):
        import restarts
        with mock.patch.dict(os.environ, CLAUDECODE="1"), mock.patch.object(restarts.subprocess, "Popen") as began:
            self.assertTrue(restarts.spawn(self.config(), "repairs"))
        self.assertNotIn("CLAUDECODE", began.call_args.kwargs["env"])

    def test_an_agent_with_no_environment_waits_for_it_with_its_session_open(self):
        import restarts
        config, ran = self.config(), []
        restarts.ask(config, "builders", "it hangs", by="wright")
        r = restarts.requests(config)[0]
        with mock.patch.object(restarts, "factory_up", lambda *a, **k: ran.append(a) or (0, "")), mock.patch.object(
                restarts, "no_environment", lambda *a: restarts.BUILDS):
            self.assertIn("waits: its environment is being built", restarts.do(config, r)[0])
            self.assertEqual((restarts.requests(config)[0]["state"], ran), ("asked", []))
            now = time.time()
            self.assertEqual((restarts.pending(config, now + 60), restarts.pending(config, now + restarts.LOOK_AGAIN + 9)), ([], ["restarts"]))
            self.assertEqual(restarts.start_agent(config, "builders", ""), restarts.BUILDS)
        with mock.patch.object(restarts, "factory_up", lambda *a, **k: ran.append(a) or (0, "")), mock.patch.object(
                restarts, "no_environment", lambda *a: "the change waits: no such version"), mock.patch.object(repair, "tell_owner") as told:
            for _ in range(2):
                self.assertIn("waits: the change waits", restarts.do(config, restarts.requests(config)[0])[0])
        self.assertEqual((restarts.requests(config)[0]["state"], ran, told.call_count), ("asked", [], 1), "it goes on once it is built")
        self.assertEqual(sum(repair.tried(config, [restarts.cause("builders")]).values()), 0, "nothing was started")

    def test_the_owner_hears_of_a_build_that_never_ends(self):
        import restarts
        config = self.config()
        restarts.ask(config, "builders", "it hangs", by="wright")
        with mock.patch.object(restarts, "no_environment", lambda *a: restarts.BUILDS), mock.patch.object(repair, "tell_owner") as told:
            for _ in range(restarts.BUILD_LOOKS):
                restarts.do(config, restarts.requests(config)[0])
            self.assertEqual(told.call_count, 0)
            for _ in range(2):
                restarts.do(config, restarts.requests(config)[0])
        self.assertEqual(told.call_count, 1)
        self.assertIn("work.log", told.call_args.args[3])
        waiting = restarts.requests(config)[0]
        with mock.patch.object(restarts, "agent_down", lambda *a: (None, False)), mock.patch("fleetfresh.read_lanes", lambda *a: {}):
            self.assertIn("waits: builders is not down as far as can be told", restarts.do(config, dict(waiting))[0])
            config.monitor["enabled"] = False                  # none will ever say it: over, not asked again for good
            with mock.patch.object(repair, "tell_millwright"):
                self.assertIn("refused: builders is not down", restarts.do(config, dict(waiting))[0])
            config.monitor["enabled"] = True
        for target in ("builders", "factory"):                 # somebody looks into a session meanwhile
            r = dict(waiting, target=target, next=0)
            with mock.patch("typist.typing", lambda *a: True), mock.patch.object(restarts, "in_use", lambda c: "somebody is typing"), \
                    mock.patch.object(repair, "tell_millwright"):
                self.assertIn("waits: somebody is typing", restarts.do(config, r)[0])
                self.assertEqual((r["state"], restarts.pending(config)), ("asked", []))
                self.assertIn("refused", restarts.do(config, {k: v for k, v in r.items() if k != "looks"})[0])

    def test_the_owner_hears_of_each_reason_once(self):
        import restarts
        config, gone = self.config(), "tools311: " + restarts.NAMED_GONE
        restarts.ask(config, "builders", "it hangs", by="wright")
        with mock.patch.object(repair, "tell_owner") as told:
            for lacks, letters in (("it waits: no network", 1), ("it waits: no such version", 1), (gone, 2), ("it waits: no network", 2), (gone, 2)):
                with mock.patch.object(restarts, "no_environment", lambda *a: lacks):
                    restarts.do(config, restarts.requests(config)[0])
                self.assertEqual(told.call_count, letters, lacks)
        self.assertEqual(len({c.args[1] for c in told.call_args_list}), 2)

    def test_the_desk_s_turn_is_over_once_its_pane_is_quiet(self):
        import halt
        import restarts
        import seats
        config, now = self.config(), time.time()
        os.makedirs(seats.count.folder(config), exist_ok=True)
        config.agents["desk"] = dict(config.agents["builders"], type="desk")
        up, printed = {config.session(s) for s in ("builders", "desk")}, {"desk": now - 1000}
        with mock.patch.object(restarts, "lanes_now", lambda *a: {"builders": {"state": "idle", "last_call": now - 900}}), \
                mock.patch("fleetwatch.session_activity", lambda c, stem: printed.get(stem)), \
                mock.patch.object(halt, "sessions", lambda c, n, lanes: {k: sorted(s for s in ("builders", "desk") if ((lanes.get(s) or {}).get("state") == "idle") == (
                    k == "idle")) for k in ("working", "idle")}), \
                mock.patch("fleetagent.tmux_sessions", lambda: up), mock.patch("fleetagent.agents_up", lambda *a: up):
            self.assertEqual(restarts.working_now(config), ([], True))
            printed["desk"] = now - 5
            self.assertEqual(restarts.working_now(config), (["desk"], True))
            printed.clear()
            self.assertEqual(restarts.working_now(config), (["desk"], True), "tmux cannot say")

    def test_what_reads_the_lanes_may_not_load(self):
        import restarts
        config = self.config()
        up = {config.session("builders")}
        with mock.patch.dict(sys.modules, {"fleetfresh": None}), mock.patch("fleetagent.tmux_sessions", lambda: up), mock.patch(
                "fleetagent.agents_up", lambda *a: up), mock.patch("agentup.states", lambda **k: {s: "claude" for s in up}):
            self.assertEqual(restarts.working_now(config), (["builders"], False))
            with self.assertRaisesRegex(repair.Refused, "as far as can be told"):
                restarts.ask(config, "builders", "it hangs", by="wright")
            with mock.patch("monitorwatch.running", lambda c: True):
                self.assertIn("cannot be read", restarts.monitor_down(config, time.time()))
        with mock.patch.dict(sys.modules, {"theloop": None}), mock.patch.object(restarts, "lanes_now", lambda *a: {"builders": {"state": "idle"}}), \
                mock.patch("fleetagent.tmux_sessions", lambda: up), mock.patch("fleetagent.agents_up", lambda *a: up), mock.patch(
                "agentup.states", lambda **k: {s: "claude" for s in up}):
            self.assertEqual(restarts.working_now(config), (["builders"], False))
            with self.assertRaisesRegex(repair.Refused, "as far as can be told"):
                restarts.ask(config, "builders", "it hangs", by="wright")

    def test_a_damaged_record_of_the_versions_keeps_nobody_down(self):
        import restarts
        import versions
        config = self.config()
        config.agents["builders"]["env"] = "auto"
        os.makedirs(versions.folder(config), exist_ok=True)
        with open(os.path.join(versions.folder(config), "state.json"), "w") as h:
            h.write("{")
        self.assertIn("cannot be read", restarts.start_agent(config, "builders", ""))
        ran = []
        restarts.ask(config, "builders", "it hangs", by="wright")
        with mock.patch.object(restarts, "factory_up", lambda *a, **k: ran.append(a) or (0, "")), mock.patch.object(repair, "tell_owner") as told:
            self.assertIn("waits: what its environment is cannot be read", restarts.do(config, restarts.requests(config)[0])[0])
        self.assertEqual(ran, [], "the session there is not ended")
        self.assertIn("yours to put right", told.call_args.args[3])

    def test_only_a_record_that_cannot_be_read_is_blamed(self):
        import restarts
        import versions
        config = self.config()
        config.agents["builders"]["env"] = "auto"
        with mock.patch.object(versions, "start_work", side_effect=BlockingIOError("no process")):
            self.assertIn("could not be begun", restarts.no_environment(config, "builders"))
        with mock.patch.dict(sys.modules, {"versions": None}):
            self.assertIn("versions.py does not load", restarts.no_environment(config, "builders"))

    def test_no_agent_is_ended_while_conda_is_not_there(self):
        import restarts
        import versions
        config, base = self.config(), os.path.join(self.tmp, "conda")
        config.agents["builders"]["env"] = "auto"
        said = mock.Mock(returncode=0, stderr="", stdout=base + "\n")
        with mock.patch.object(versions, "there_for", lambda *a: "/x"), mock.patch.object(restarts.subprocess, "run", lambda *a, **k: said):
            self.assertIn("conda does not say where it is", restarts.no_environment(config, "builders"))
            os.makedirs(os.path.join(base, "etc", "profile.d"))
            open(os.path.join(base, "etc", "profile.d", "conda.sh"), "w").close()
            self.assertIsNone(restarts.no_environment(config, "builders"))
            with mock.patch.object(restarts.subprocess, "run", side_effect=FileNotFoundError("conda")):
                self.assertIn("conda does not answer", restarts.no_environment(config, "builders"))

    def test_an_environment_the_settings_name_has_to_be_there(self):
        import restarts
        config = self.config()
        with mock.patch.object(restarts, "no_conda", lambda: None):
            self.named(config, restarts)

    def named(self, config, restarts):
        config.ops["conda_envs_dir"] = os.path.join(self.tmp, "envs")
        config.agents["builders"]["env"] = "tools311"
        lists = mock.Mock(returncode=0, stderr="", stdout="# conda environments:\n#\nbase   /c\ntools312   /c/envs/tools312\n")
        with mock.patch.object(restarts.subprocess, "run", lambda *a, **k: lists):
            self.assertIn("no conda environment of that name", restarts.no_environment(config, "builders"))
            lists.stdout += "tools311   /elsewhere/tools311\n"
            self.assertIsNone(restarts.no_environment(config, "builders"))
            lists.returncode, lists.stdout, lists.stderr = 1, "", "CondaError: .condarc is broken"
            self.assertIn("conda does not say whether it is there (CondaError", restarts.no_environment(config, "builders"))
        with mock.patch.object(restarts.subprocess, "run", side_effect=FileNotFoundError("conda")):
            self.assertIn("conda does not say", restarts.no_environment(config, "builders"))
            os.makedirs(os.path.join(self.tmp, "envs", "tools311", "conda-meta"))
            self.assertIn("conda does not say", restarts.no_environment(config, "builders"), "factory-up asks conda alone")
            config.agents["builders"]["env"] = "-"
            self.assertIsNone(restarts.no_environment(config, "builders"))

    def test_a_kit_file_that_does_not_load_keeps_nobody_down(self):
        import restarts
        there = mock.patch.object(restarts, "no_conda", lambda: None)
        there.start()
        self.addCleanup(there.stop)
        import versions
        config = self.config()
        config.agents["builders"]["env"] = "auto"
        config.ops["conda_envs_dir"] = os.path.join(self.tmp, "envs")
        os.makedirs(os.path.dirname(versions.python(config, "old__1")))
        open(versions.python(config, "old__1"), "w").close()
        with mock.patch.dict(sys.modules, {"board": None, "fleetfresh": None}), mock.patch.object(versions, "session_env", lambda *a: "old__1"):
            self.assertIsNone(restarts.no_environment(config, "builders"))
            with mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(restarts, "restart_monitor", lambda *a: None), mock.patch.object(
                    repair, "tell_millwright"):
                self.assertIn("done", restarts.do(config, {"id": "r9", "target": "monitor", "why": "x", "by": "wright", "at": 1, "state": "asked"})[0])

    def test_an_order_under_way_ends_on_the_environment_it_began_on(self):
        import restarts
        there = mock.patch.object(restarts, "no_conda", lambda: None)
        there.start()
        self.addCleanup(there.stop)
        import versions
        config = self.config()
        config.agents["builders"]["env"] = "auto"
        config.ops["conda_envs_dir"] = os.path.join(self.tmp, "envs")
        rec = mock.Mock(orders={"wo7": {"agent": "builders", "status": "picked", "env": "old__1"}})
        with mock.patch.object(versions, "has_its_own", lambda *a: False), mock.patch("board.exists", lambda v: True), mock.patch(
                "board.load", lambda v: rec), mock.patch.object(versions, "begin", lambda c: None):
            self.assertEqual(restarts.no_environment(config, "builders"), restarts.BUILDS, "that one is gone")
            os.makedirs(os.path.dirname(versions.python(config, "old__1")))
            open(versions.python(config, "old__1"), "w").close()
            self.assertIsNone(restarts.no_environment(config, "builders"))
            with mock.patch("board.load", side_effect=ValueError("a record is damaged")):
                self.assertEqual(restarts.no_environment(config, "builders"), restarts.BUILDS)
                with mock.patch.object(versions, "session_env", lambda *a: "old__1"):
                    self.assertEqual(versions.there_for(config, "builders"), versions.prefix(config, "old__1"), "what it ran on")


if __name__ == "__main__":
    unittest.main()
