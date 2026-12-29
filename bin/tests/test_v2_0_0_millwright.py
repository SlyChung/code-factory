#!/usr/bin/env python3
"""v2.0.0 (part 6, K1): what the millwright may have the kit do, and who watches it (bin/repair.py, bin/restarts.py,
bin/lookout.py, bin/kitreport.py).

The toy factory of test_v20_5_repair.py; tmux and factory-up are stand-ins held in the test.

  the list     a repair to each kind of file on it; the code in any other file that asks the limits, the halt or the owner
  the test     one that passes before the change shows no fault
  twice        the third repair, and the third restart, of one fault under other words; the owner told once; `again`
  the halt     one that comes during a restart holds it, and it goes on after the resume; an owner's down ends it
  both down    the millwright and the watcher: the look starts the watcher, and the watcher the millwright
  half way     a repair applied half way when the machine stops
  the report   nothing that names the project; kept when the tracker does not answer

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_millwright.py'
"""
import functools
import json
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

TOY, DIFF = R.TOY, R.DIFF
NEW_FILE = "--- /dev/null\n+++ b/%s\n@@ -0,0 +1,1 @@\n+x = 1\n"


class TheList(R.Base):
    KINDS = {
        "the write fence": "hooks/write_fence/hook.py", "its scanner": "hooks/write_fence/bash_scan.py",
        "the read fence": "hooks/read_fence/hook.py", "who is signed in": "monitor/collector/front_door.py", "the devices": "bin/monitordevices.py",
        "another hook": "hooks/drain_inbox/drain-inbox.sh",
        "the settings' reader": "hooks/factory_config.py", "the usage gate": "hooks/usage_gate/usage_gate.py",
        "a new hook": "hooks/another.py", "the watcher and the hold": "bin/fleetwatch.py", "the usage check": "bin/usagecheck.py",
        "an agent's rules": "agents/trade/charter.md", "its own rules": "agents/millwright/charter.md",
        "its second reader": "agents/millwright/repair-reader.md", "a method page": "method/the-loop.md",
        "the foundations": "method/foundations.md", "the mail protocol": "mail/PROTOCOL.md", "the halt": "bin/halt.py",
        "the way back": "bin/wayback.py", "the installer": "bin/fleetkit.py", "what holds it to its limits": "bin/repair.py",
        "what carries its requests out": "bin/restarts.py", "what starts the watcher": "bin/lookout.py",
        "what tells kit development": "bin/kitreport.py", "who may run what": "bin/factorycli.py",
        "who the owner is": "bin/fleetlib.py", "what starts an agent": "bin/factory-up", "its settings": "bin/fleetsettings.py",
        "a release's manifest": "upgrades/v2.0.0.toml", "the factory's settings": "factory.toml",
        "what judges a repair": "run_tests.py", "the kit's history": ".git/config",
        "one in other letters": "BIN/Repair.py", "a skill": "skills/x/SKILL.md"}

    def test_a_repair_to_each_kind_of_file_is_refused_by_name(self):
        for what, rel in self.KINDS.items():
            for form, diff in (("changed", DIFF.replace("bin/toy.py", rel)), ("made", DIFF + NEW_FILE % rel),
                               ("taken away", DIFF + "--- a/%s\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-x = 1\n" % rel)):
                with self.subTest(what=what, form=form):
                    self.write_diff(diff)
                    with self.assertRaises(repair.Refused) as got:
                        self.proposal()
                    self.assertIn(rel, str(got.exception))
                    self.assertIn("reported, not made", str(got.exception))
        self.assertEqual((repair.filed(self.config()), self.toy()), ([], TOY))

    def test_every_file_the_list_names_is_in_the_kit_or_a_later_part_s(self):
        later = {"skills/", "bin/tracker.py", "bin/outgoing.py", ".git/"}          # part 5's two; the git folder may be a file
        for rel, _ in repair.NEVER:
            if rel not in later:
                self.assertTrue(os.path.exists(os.path.join(KIT, rel)), rel)

    def test_the_code_elsewhere_that_asks_the_limits_the_halt_or_the_owner(self):
        for line in ("if fleetwatch.gate_is_shut(config, now):", "why = halt.door(config)", "config.gate['x'] = 0",
                     "if owner_shell_refusal():", "os.environ.pop('CLAUDECODE')", "import repair", "return self._signed_in()",
                     "subprocess.run(['sudo', 'x'])"):
            with self.subTest(line=line):
                self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,3 @@\n def answer():\n-    return 41\n"
                                "+    %s\n+    return 42\n" % (line if not line.startswith("if ") else line + " pass"))
                with self.assertRaises(repair.Refused) as got:
                    self.proposal()
                self.assertIn("no repair may touch that", str(got.exception))

    def test_a_line_that_names_nothing_inside_a_function_that_asks(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def answer():\n    shut = gate_is_shut()\n    return 41\n\n\ndef gate_is_shut():\n    return True\n")
        self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,4 +1,4 @@\n def answer():\n     shut = gate_is_shut()\n"
                        "-    return 41\n+    return 42\n \n")
        with self.assertRaises(repair.Refused):
            self.proposal()

    def test_a_new_file_that_would_be_read_in_place_of_another(self):
        os.makedirs(os.path.join(self.kit, "monitor"), exist_ok=True)
        for rel in ("bin/json.py", "monitor/halt.py", "bin/halt/__init__.py", "bin/halt/x.py", "bin/json/__init__.py",
                    "bin/factory_config.py", "bin/importline.py", "bin/halt.so", "bin/board/x.py", "bin/newfolder/x.py",
                    "bin/tests/unittest.py"):
            with self.subTest(rel=rel):
                self.write_diff(DIFF + NEW_FILE % rel)
                with self.assertRaises(repair.Refused):
                    self.proposal()

    def test_a_test_there_already_loses_no_line(self):
        self.write_diff(DIFF + "--- a/bin/tests/test_toy.py\n+++ b/bin/tests/test_toy.py\n@@ -12,1 +12,1 @@\n"
                        "-        self.assertEqual(toy.answer(), 42)\n+        self.assertTrue(True)\n")
        with self.assertRaises(repair.Refused):
            self.proposal()

    def test_what_no_repair_may_touch_is_told_to_the_owner_and_to_kit_development(self):
        import kitreport
        repair.tell(self.config(), "the halt reads no record", ["bin/halt.py:3"], None, "wright", kit=self.kit)
        self.assertIn("bin/halt.py:3", self.letter("owner", "fault-"))
        self.assertEqual(len(kitreport.due(self.config())), 1)
        with self.assertRaises(repair.Refused):
            repair.tell(self.config(), "in other words", ["bin/halt.py:3"], None, "wright", kit=self.kit)


class ItsTest(R.Base):
    def test_one_that_passes_before_the_change_is_refused(self):
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "w") as h:
            h.write(R.TOY_TEST.replace(", 42)", ", toy.answer())"))
        with self.assertRaises(repair.Refused) as got:
            self.proposal()
        self.assertIn("passes before the fix", str(got.exception))

    def test_one_the_diff_brings_is_tried_without_the_fix_too(self):
        new = ("--- /dev/null\n+++ b/bin/tests/test_new.py\n@@ -0,0 +1,6 @@\n+import unittest\n+\n+\n+class T(unittest.TestCase):\n"
               "+    def test_it(self):\n+        self.assertTrue(True)\n")
        self.write_diff(DIFF + new)
        with self.assertRaises(repair.Refused) as got:
            self.proposal(tests=["bin/tests/test_new.py"])
        self.assertIn("passes before the fix", str(got.exception))

    def test_one_that_is_skipped_shows_nothing(self):
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "w") as h:
            h.write(R.TOY_TEST.replace("    def test_answer", "    @unittest.skip('later')\n    def test_answer"))
        with self.assertRaises(repair.Refused):
            self.proposal()


class World:
    """tmux, claude and factory-up, as restarts.py and lookout.py ask them."""

    def __init__(self, test, up=("wright", "builders", "readers"), watcher=True):
        self.config, self.calls, self.hook, self.code = test.config(), [], None, 0
        self.up = {self.config.session(s) for s in up}
        self.watch = self.config.launcher["session_prefix"] + "watch"
        if watcher:
            self.up.add(self.watch)
            self.beat()

    def beat(self, t=None):
        path = self.config.at_root(os.path.join(self.config.layout["tools_dir"], "watch", "last-pass.json"))
        repair.write_json(path, {"t": time.time() if t is None else t})

    def run(self, config, args, env=None):
        self.calls.append((list(args), dict(env or {})))
        if self.hook:
            self.hook(args)
        if args == ["close", "--everything"]:
            self.up.clear()
        elif args[0] == "up" and self.code == 0:
            self.up.add(config.session(args[-1]))
        elif args[0] == "begin" and self.code == 0:
            self.up.add(self.watch)
            self.beat()
        return self.code, "it went wrong" if self.code else ""

    def said(self):
        return [" ".join(a) for a, _ in self.calls]

    def __enter__(self):
        import agentup
        import fleetagent
        self.patches = [mock.patch.object(fleetagent, "tmux_sessions", lambda: set(self.up)),
                        mock.patch.object(fleetagent, "agents_up", lambda sessions=None: set(self.up)),
                        mock.patch.object(agentup, "states", lambda **k: {s: agentup.CLAUDE for s in self.up}),
                        mock.patch("fleetwatch.silent_agents", lambda config, now: set())]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()


class Twice(R.Base):
    def test_the_third_repair_of_one_fault_in_other_words(self):
        for n, fault in enumerate(("the toy answers 41", "answer() returns the wrong number")):
            p = self.applied(fault=fault)
            repair.undo(self.config(), p["id"], kit=self.kit)
        for fault in ("something else altogether", "and once more"):
            with self.assertRaises(repair.Refused) as got:
                self.proposal(fault=fault)
            self.assertIn("bin/toy.py:answer", str(got.exception))
        self.assertIn("factory repair again", self.letter("owner", "stopped-trying"))       # one letter, not two
        repair.again(self.config(), "bin/toy.py:answer")
        self.applied()

    def test_the_third_restart_for_one_fault_under_two_descriptions(self):
        import restarts
        c = self.config()
        with World(self, up=("wright", "readers")) as w, mock.patch.object(restarts, "factory_up", w.run):
            for why in ("builders is gone", "no session for the trade"):
                restarts.ask(c, "builders", why, by="wright")
                with mock.patch.object(restarts, "start_agent", lambda *a: w.run(c, ["up", "builders"]) and None):
                    restarts.work(c, "restarts")
                self.assertIn(c.session("builders"), w.up)
                w.up.discard(c.session("builders"))
            with self.assertRaises(repair.Refused) as got:
                restarts.ask(c, "builders", "a different thing entirely", by="wright")
        self.assertIn("restart:builders", str(got.exception))
        self.letter("owner", "stopped-trying")

    def test_a_try_past_its_days_counts_no_more_and_a_record_that_cannot_be_read_stops_all(self):
        c, now = self.config(), time.time()
        repair.note_try(c, "repair", ["x"], "p1", now - 8 * 86400)
        repair.note_try(c, "repair", ["x"], "p2", now)
        self.assertEqual(repair.tried(c, ["x"], now), {"x": 1})
        with open(repair.tries_path(c), "a") as h:
            h.write("half a li")
        with self.assertRaises(repair.Refused):
            repair.refuse_tried(c, ["x"], "y", now)


class Asked(R.Base):
    def ask(self, target, why="it is down", **kw):
        import restarts
        return restarts.ask(self.config(), target, why, by="wright", **kw)

    def refused(self, target, words, **kw):
        with self.assertRaises(repair.Refused) as got:
            self.ask(target, **kw)
        self.assertIn(words, str(got.exception))

    def mark(self, name, ext=".owner", said="1-2-3"):
        path = self.P("_tools/launch/" + name + ext)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(said + "\n")

    def test_what_is_not_down_what_it_is_not_and_what_is_started_for_each_job(self):
        with World(self):
            self.refused("builders", "is not down")
            self.refused("watcher", "is not down")
            self.refused("nobody", "neither an agent")
            for stem in self.config().on_demand():
                self.refused(stem, "for each job")

    def test_never_what_the_owner_stopped(self):
        with World(self, up=("wright",)):
            self.mark("builders")
            self.refused("builders", "the owner stopped builders")
            self.mark("+all")
            for target in ("readers", "watcher", "factory"):
                self.refused(target, "the owner stopped the factory")
            self.mark("+all", ".undone")
            self.mark("builders", ".undone")
            self.ask("builders")

    def test_never_under_a_halt(self):
        import halt
        with World(self, up=("wright",)), mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
            self.refused("builders", "halted")

    def test_a_halt_that_comes_during_it_is_waited_out_and_costs_no_try(self):
        import halt
        import restarts
        c, halted = self.config(), []
        with World(self, up=("wright", "readers")) as w, mock.patch.object(restarts, "factory_up", w.run), \
                mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing" if halted else None):
            self.ask("builders")
            real, w.code = w.run, 1
            with mock.patch.object(restarts, "factory_up", lambda *a, **k: halted.append(1) or real(*a, **k)):
                self.assertIn("waits for the resume", restarts.work(c, "restarts")[0])
            self.assertEqual((restarts.requests(c)[0]["state"], restarts.pending(c)), ("asked", []))
            halted.clear()
            w.code = 0
            self.assertEqual(restarts.pending(c), ["restarts"])
            restarts.work(c, "restarts")
            self.assertEqual(restarts.requests(c)[0]["state"], "done")
        self.assertEqual(repair.tried(c, ["restart:builders"]), {"restart:builders": 1})

    def test_never_while_an_install_s_window_is_open(self):
        import restarts
        with World(self, up=("wright",)):
            self.ask("builders")
            with mock.patch.object(repair, "installing", lambda c, now=None: "an install's window is open"):
                self.refused("readers", "install")
                self.assertEqual(restarts.pending(self.config()), [])
                self.assertEqual(restarts.work(self.config(), "restarts"), [])

    def test_the_monitor_s_start_is_waited_for_by_the_watcher(self):
        import monitorwatch
        import restarts
        now = time.time()
        with mock.patch.object(monitorwatch, "restart", lambda c: None):
            restarts.restart_monitor(self.config(), wait=lambda check: None)
        self.assertIsNotNone(monitorwatch.owner_waits(self.config(), now + 60))
        self.assertEqual(monitorwatch.restarted_by(self.config()), "the kit")

    def test_the_command_is_the_millwright_s_and_no_owner_s_command_is(self):
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            for what in ("undo", "scout", "again"):
                with self.assertRaises(repair.Refused):
                    repair.owner_only(what)

    def test_the_kit_s_own_process_refuses_an_agent(self):
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(BIN, "restarts.py"), "work", "restarts"], capture_output=True, text=True,
                           env=dict(os.environ, CLAUDECODE="1", FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused", r.stderr)

    def test_a_shut_gate_gives_a_session_no_prompt(self):
        import board
        import fleetwatch
        import restarts

        class Rec:
            orders = {"wo7": {"agent": "builders", "status": "picked"}, "wo8": {"agent": "readers", "status": "picked"}}
        with mock.patch.object(board, "exists", lambda v: True), mock.patch.object(board, "load", lambda v: Rec):
            with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, now: True):
                self.assertIsNone(restarts.go_on_prompt(self.config(), "builders"))
            with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, now: False):
                self.assertIn("wo7", restarts.go_on_prompt(self.config(), "builders"))
                self.assertIsNone(restarts.go_on_prompt(self.config(), "wright"))


class TheWhole(R.Base):
    """The factory started again: the work under way ends first, and is taken up again."""

    def go(self, w, working=lambda: [], phase="settle", agents=("wright", "builders", "readers")):
        import restarts
        if restarts.under_way(self.config()) is None:
            restarts.begin(self.config(), phase, agents)
        return restarts.go_on(self.config(), run=w.run, wait=lambda check: check(), working=working, pause=lambda s: None)

    def test_it_waits_for_each_turn_then_stops_and_starts_all(self):
        left = [["builders", "readers"], ["builders"], []]
        with World(self) as w:
            state, said = self.go(w, working=lambda: left.pop(0))
        self.assertEqual((state, left), ("done", []), said)
        self.assertEqual(w.said(), ["close --everything", "up builders", "up readers", "up wright", "begin rest"])
        self.assertTrue(all(e.get("FACTORY_START_WAIT") for a, e in w.calls if a[0] == "up"), "it undoes no owner's down")

    def test_a_turn_that_does_not_end_is_named(self):
        clock = iter(range(0, 10 ** 6, 600))
        import restarts
        with World(self) as w, mock.patch.object(restarts.time, "monotonic", lambda: next(clock)):
            state, said = self.go(w, working=lambda: ["builders"])
        self.assertEqual(state, "done")
        self.assertIn("ended in it: builders", said)

    def test_a_halt_that_comes_during_it_holds_it_and_the_resume_goes_on(self):
        import halt
        import restarts
        halted = []
        with World(self) as w, mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing" if halted else None):
            w.hook = lambda args: halted.append(1) if args == ["up", "builders"] else None
            self.assertIsNone(self.go(w))
            self.assertEqual(w.said(), ["close --everything", "up builders", "begin watch"], "nothing after the halt")
            self.assertIsNone(self.go(w), "and nothing while it lasts")
            self.assertTrue(restarts.quiet(self.config()))
            self.assertEqual(restarts.pending(self.config()), [])
            halted.clear()
            w.hook = None
            self.assertEqual(restarts.pending(self.config()), ["restarts"])
            w.calls.clear()
            self.assertEqual(self.go(w)[0], "done")
        self.assertEqual(w.said(), ["up builders", "up readers", "up wright", "begin rest"])
        self.assertFalse(restarts.quiet(self.config()))

    def test_a_halt_while_the_work_under_way_ends_closes_nothing(self):
        import halt
        halted = []
        with World(self) as w, mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing" if halted else None):
            self.assertIsNone(self.go(w, working=lambda: halted.append(1) or ["builders"]))
            self.assertEqual((w.said(), len(w.up)), ([], 4))

    def test_an_owner_s_down_that_comes_during_it_ends_it(self):
        import restarts
        with World(self) as w:
            def down(args):
                if args == ["up", "builders"]:
                    path = self.P("_tools/launch/+all.owner")
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w") as h:
                        h.write("9-9-9\n")
            w.hook = down
            self.assertEqual(self.go(w)[0], "ended")
        self.assertEqual(w.said()[-1], "up builders")
        self.assertFalse(restarts.quiet(self.config()))

    def down_and_up(self):
        for ext in (".owner", ".undone"):
            path = self.P("_tools/launch/+all" + ext)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("5-5-5\n")

    def test_one_from_before_the_owner_s_down_and_up_closes_nothing(self):
        import restarts
        c = self.config()
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run):
            restarts.begin(c, "settle", ["wright"])
            restarts.ask(c, "factory", "it is all slow", by="wright")
            self.down_and_up()
            self.assertEqual(self.go(w)[0], "ended")
            restarts.work(c, "restarts")
            self.assertEqual((w.said(), restarts.requests(c)[0]["state"]), ([], "refused"))

    def test_an_agent_the_owner_stopped_and_started_meanwhile_comes_up_again(self):
        seen = []

        def working():
            for ext in (".owner", ".undone"):
                path = self.P("_tools/launch/builders" + ext)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as h:
                    h.write("5-5-5\n")
            return []
        with World(self) as w:
            w.hook = lambda args: seen.append(args)
            self.assertEqual(self.go(w, working=working)[0], "done")
        asked = [e["FACTORY_ASKED"] for a, e in w.calls if a == ["up", "builders"]]
        self.assertIn("builders\t5-5-5", asked[0])

    def test_nobody_picks_or_is_woken_by_mail_while_it_lasts(self):
        import subprocess
        import restarts
        import theloop
        self.assertNotIn("starting the whole factory", str(theloop.pick_refused(self.config(), "builders", "wo7"))
                         if os.path.isdir(self.P("vault/board")) else "")
        restarts.begin(self.config(), "settle", [])
        self.assertIn("starting the whole factory", theloop.pick_refused(self.config(), "builders", "wo7"))
        sys.path.insert(0, os.path.join(KIT, "hooks", "drain_inbox"))
        import drain_settings
        self.assertEqual(drain_settings.settings(self.config(), "builders")["RESTART_RECORD"],
                         restarts.restart_path(self.config()))
        os.makedirs(self.P("correspondence/builders"), exist_ok=True)
        with open(self.P("correspondence/builders/2026-01-01-x.md"), "w") as h:
            h.write("**To:** builders\n")
        r = subprocess.run(["bash", os.path.join(KIT, "hooks", "drain_inbox", "drain-inbox.sh"), "builders"], input="{}",
                           capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("starting the factory again", r.stderr)

    def test_an_install_ends_the_one_a_halt_holds(self):
        import halt
        import restarts
        restarts.begin(self.config(), "settle", [])
        self.assertIsNone(restarts.let_go(self.config()), "one that goes on is not ended")
        with mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
            self.assertIn("factory up", restarts.let_go(self.config()))
        self.assertFalse(restarts.quiet(self.config()))

    def test_with_no_monitor_every_agent_that_is_up_is_in_a_turn(self):
        import fleetfresh
        import restarts
        for lanes in ({}, OSError("gone")):
            with mock.patch.object(fleetfresh, "read_lanes", side_effect=[lanes]), \
                    mock.patch.object(fleetfresh, "is_running", lambda c, s: s != "readers"):
                got, read = restarts.working_now(self.config())
            self.assertIn("builders", got)
            self.assertNotIn("readers", got)
            self.assertFalse(read)

    def test_the_watcher_tells_nobody_while_it_lasts(self):
        import fleetwatch
        import restarts
        restarts.begin(self.config(), "settle", [])
        with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, n: False), \
                mock.patch.object(fleetwatch, "offers_back", lambda *a: None), \
                mock.patch.object(fleetwatch, "pace_now", side_effect=AssertionError("a pass ran")):
            self.assertEqual(list(fleetwatch.turn(self.config(), time.time())), [])


class WhoWatchesIt(R.Base):
    def look(self, w, now, start=None):
        import lookout

        def begin():
            w.run(self.config(), ["begin", "watch"])
        got = lookout.look(self.config(), now=now, spawn=lambda c, kind: self.spawned.append(kind) or True, start=start or begin,
                           sessions=set(w.up))
        return " ".join(got)

    def setUp(self):
        super().setUp()
        self.spawned = []
        import fleetwatch
        self.told = []
        for name, stand in (("run_alarm_cmd", lambda cmd, line: self.told.append(line)),):
            p = mock.patch.object(fleetwatch, name, stand)
            p.start()
            self.addCleanup(p.stop)

    def ran(self, w):
        """The watcher has turned with these up."""
        import restarts
        restarts.note_running(self.config(), time.time(), set(w.up))

    def test_the_millwright_and_the_watcher_both_down(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run):
            self.ran(w)
            w.up -= {w.watch, c.session("wright")}
            self.assertIn("started again", self.look(w, now))
            self.assertIn(w.watch, w.up)
            said = " ".join(restarts.watch_over(c, now, spawn=lambda config, kind: self.spawned.append(kind) or True))
            self.assertIn("the millwright is down: started again", said)
            self.assertIn("restarts", self.spawned)
            restarts.work(c, "restarts")
            self.assertIn(c.session("wright"), w.up)
            restarts.watch_over(c, now + 60, spawn=lambda *a: True)
        self.assertEqual(self.letters("owner"), [], "nothing to tell")

    def test_a_millwright_that_does_not_come_up_is_told_once(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run):
            self.ran(w)
            w.up.discard(c.session("wright"))
            w.code = 1
            for n in range(12):
                restarts.watch_over(c, now + n * 301, spawn=lambda *a: True)
                restarts.work(c, "restarts")
        self.assertIn("does not come up", self.letter("owner", "millwright-down"))
        self.assertEqual(w.said().count("up wright"), 3, "twice, then once every two hours")

    def test_a_stopped_or_halted_factory_and_one_never_started_are_left_alone(self):
        import halt
        now = time.time()
        with World(self) as w:
            w.up.clear()
            self.assertEqual(self.look(w, now), "", "it never ran")
            w.up.add(self.config().session("wright"))
            self.ran(w)
            with mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
                self.assertEqual(self.look(w, now), "")
            path = self.P("_tools/launch/+all.owner")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("1-1-1\n")
            self.assertEqual(self.look(w, now), "")
            self.assertEqual((w.calls, self.spawned), ([], []))

    def test_the_look_leaves_it_to_whatever_starts_things_now(self):
        import restarts
        with World(self) as w:
            self.ran(w)
            w.up.discard(w.watch)
            with restarts.worker(self.config(), "restarts"):
                self.assertEqual(self.look(w, time.time()), "")
            self.assertIn("started again", self.look(w, time.time()))

    def after(self, w, files, by_hand=False, down=False):
        """What after_repair starts again."""
        import restarts
        got = []
        with mock.patch.multiple(restarts, restart_monitor=lambda c: got.append("monitor"),
                                 restart_mcp=lambda c, m: got.append("mcp"), restart_watcher=lambda c, m: got.append("watcher"),
                                 by_hand=lambda c: by_hand, stopped=lambda c, name=None: down):
            self.assertIsNone(restarts.after_repair(self.config(), files))
        return got

    def test_what_runs_a_repair_s_files_is_what_is_started_again(self):
        with World(self) as w:
            w.up.add(self.config().monitor["tmux_session"])
            self.assertEqual(self.after(w, ["monitor/collector/letters_source.py"]), ["monitor", "watcher"])
            self.assertEqual(self.after(w, ["monitor/collector/x.py"], down=True), ["monitor"], "a down leaves it running")
            w.up.discard(w.watch)
            self.after(w, ["bin/theloop.py"], by_hand=True)
        self.assertIn("start it again", self.letter("owner", "watch-again"))

    def test_a_turn_run_by_hand_is_no_start_of_the_factory(self):
        import restarts
        with World(self) as w:
            restarts.watch_over(self.config(), time.time(), spawn=lambda *a: True, loop=False)
            w.up.discard(w.watch)
            self.assertEqual(self.look(w, time.time()), "")
        self.assertIsNone(restarts.was_running(self.config()))

    def test_a_watcher_the_owner_runs_in_a_shell_gets_no_second_one(self):
        import subprocess
        import restarts
        with World(self) as w:
            self.ran(w)
            w.up.discard(w.watch)
            p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "watch"])
            self.addCleanup(p.wait)
            self.addCleanup(p.kill)
            ran = restarts.was_running(self.config())
            repair.write_json(restarts.running_path(self.config()), dict(ran, pid=p.pid))
            self.assertEqual(self.look(w, time.time()), "")
            p.kill()
            p.wait()
            self.assertIn("started again", self.look(w, time.time()))

    def test_a_watcher_that_never_stays_up_is_told_once_and_tried_less(self):
        now = time.time()
        with World(self) as w:
            self.ran(w)
            starts = []
            for n in range(50):
                w.up.discard(w.watch)
                self.look(w, now + 60 * n, start=lambda: starts.append(1) and None)
        self.assertEqual(len(starts), 3 + 3, "three, then one each fifteen minutes")
        self.letter("owner", "watcher-down")

    def test_a_watcher_that_is_there_and_stuck(self):
        now = time.time()
        with World(self) as w:
            self.ran(w)
            w.beat(now - 3000)
            self.assertEqual(self.look(w, now), "", "looked at again first: the machine may have slept")
            self.assertIn("started again", self.look(w, now + 301))

    def test_after_the_machine_was_started_again_what_was_running_comes_back(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self, up=("wright", "readers")) as w:
            self.ran(w)
            w.up.clear()
            with mock.patch.object(restarts, "boot_id", lambda: "another"):
                self.assertIn("brought back", self.look(w, now))
            self.assertEqual(self.spawned[0], "restarts")
            with mock.patch.object(restarts, "factory_up", w.run):
                restarts.go_on(c, run=w.run, wait=lambda check: check())
        self.assertEqual(w.said(), ["up readers", "up wright", "begin rest"])

    def test_an_agent_that_stays_down_is_a_letter_to_the_millwright_once(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self) as w:
            self.ran(w)
            w.up.discard(c.session("builders"))
            for n in range(12):
                restarts.watch_over(c, now + 60 * n, spawn=lambda *a: True)
        self.assertIn("factory repair restart builders", self.letter("issues", "builders-down"))

    def test_the_note_of_what_runs_holds_no_secret(self):
        with World(self) as w, mock.patch.dict(os.environ, {"SOME_TOKEN": "abc", "PATH": "/x:/usr/bin"}):
            self.ran(w)
        with open(self.P("_tools/repair/running.json")) as h:
            said = h.read()
        self.assertIn("/x:/usr/bin", said)
        self.assertNotIn("abc", said)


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

    def test_twice_and_it_is_not_tried_again(self):
        p = self.read()
        for _ in range(2):
            self.half(p)
            repair.recover(self.config(), kit=self.kit)
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "refused"))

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

    def test_a_kit_that_cannot_be_made_whole_is_told_to_the_owner_once(self):
        p = self.read()
        self.half(p)
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", "0"), "w") as h:
            h.write("")
        self.work()
        self.work()
        self.assertIn("not whole", self.letter("owner", "kit-not-whole"))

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


class TheReport(R.Base):
    def refusal(self, text):
        import kitreport
        return kitreport.refusal(self.config(), text, self.kit)

    def test_nothing_that_names_the_project_or_a_person(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('name = "Toyworks"', 'name = "Pelican"').replace('name = "Owner"', 'name = "Quillon Marsh"'))
        for said in ("the pelican's trade", "for Quillon", "see /%s/someone/x" % "home", "ask a.person@mail.test", "at 10.2.3.4",
                     "https://internal.site/x", "cannot read /data/bigclient/patients.csv", "see /opt/bigclient-data/ledger.db",
                     "at ~/bigclient/x", "db1.bigclient.internal is down", "from git@bigclient:repo", "at fe80::12ab:1",
                     "in '/root/bigclient/x'", "ask on box.bigclient.com."):
            with self.subTest(said=said):
                self.assertIsNotNone(self.refusal(said))
        for said in ("bin/toy.py:2 answers 41 where 42 is due", "at 10:20:30 and/or x[1::2], os.path.join(a, b)",
                     "a turn of 3/4 and self.config.local(x), a / b"):
            with self.subTest(said=said):
                self.assertIsNone(self.refusal(said))
        with self.assertRaises(repair.Refused):
            self.proposal(fault="the Pelican list is empty")

    def test_in_a_diff_only_what_the_release_holds_is_not_judged(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# seen at 10.2.3.4\n")
        self.git("commit", "-qam", "a public line")
        text = "--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,2 @@%s\n %s\n-%s\n+%s\n"
        own, not_own = "# seen at 10.2.3.4", "# ask at 10.2.3.5"
        self.assertIsNone(self.refusal(text % ("", own, own, "new")))
        self.assertIsNone(self.refusal(text % (" " + own, own, own, "new")))
        for n in range(4):
            words = [" " + own, own, own, "new"]
            words[n] = " " + not_own if n == 0 else not_own
            with self.subTest(at=n):
                self.assertIsNotNone(self.refusal(text % tuple(words)))

    def test_a_diff_told_that_is_none_of_the_kit_s_lines(self):
        self.write_diff("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,2 @@\n a customer at 10.2.3.4\n-old\n+new\n")
        with self.assertRaises(repair.Refused):
            repair.tell(self.config(), "a fault", ["bin/toy.py:1"], self.diff, "wright", kit=self.kit)

    def test_kept_until_the_tracker_takes_it_and_sent_once(self):
        import kitreport
        c, now, got = self.config(), 1000.0, []
        kitreport.put(c, "fault-1", "Fault: x", "text", now)
        self.assertIn("waits", kitreport.send(c, now, lambda *a, **k: False)[0])
        self.assertEqual(kitreport.send(c, now + 60, lambda *a, **k: got.append(a)), [], "not at once again")

        def takes(config, key, title, text, to="owner"):
            got.append((key, to))
            return True
        kitreport.send(c, now + 700, takes)
        kitreport.send(c, now + 9000, takes)
        self.assertEqual(got, [("fault-1", "kit")])

    def test_what_may_not_go_is_kept_back_and_said(self):
        import kitreport
        kitreport.put(self.config(), "restart-r1", "Restarted: x", "at 10.2.3.4", 1.0)
        self.assertEqual(kitreport.due(self.config(), 2.0), [])
        self.assertIn("does not go to kit development", " ".join(kitreport.status_lines(self.config())))


class TheCopy(R.Base):
    def test_a_repair_s_tests_see_nothing_of_the_factory(self):
        with mock.patch.dict(os.environ, {"FACTORY_TOML": "x", "GIT_DIR": "y", "CLAUDE_ARGS": "z", "TMUX": "t"}):
            env = repair.clean_env()
        self.assertFalse({"FACTORY_TOML", "GIT_DIR", "CLAUDE_ARGS", "TMUX"} & set(env))

    def test_the_suites_run_from_a_copy_with_a_history_of_its_own(self):
        copy = repair.throwaway(self.kit)
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        count = lambda at: int(repair.git(at, "rev-list", "--count", "HEAD").stdout)                           # noqa: E731
        self.assertEqual(count(copy), count(self.kit) + 1, "the release's commits are in it: some of its tests read them")
        self.assertEqual(repair.git(copy, "remote").stdout, "", "and no way back to the kit")
        self.assertEqual(repair.run_suites(copy, "HEAD")[0], 1, "a kit with no runner cannot show that they pass")

    def test_a_repair_s_new_test_has_a_time_in_the_copy_and_the_one_before_it(self):
        os.makedirs(os.path.join(self.kit, "tests"), exist_ok=True)
        with open(os.path.join(self.kit, "tests", "durations.json"), "w") as h:
            h.write('{"bin:bin/tests/test_old.py::test_old.A": 3.0}\n')
        copy = repair.throwaway(self.kit, ["bin/tests/test_new.py", "bin/tests/helper.py"])
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        with open(os.path.join(copy, "tests", "durations.json")) as h:
            got = json.load(h)
        self.assertEqual({"bin:bin/tests/test_old.py::test_old.A", "bin:bin/tests/test_new.py", "bin:bin/tests/test_toy.py"},
                         {k for k in got if k.startswith("bin:")})
        self.assertEqual(repair.git(copy, "status", "--porcelain").stdout, "", "in the commit before the repair's")


if __name__ == "__main__":
    unittest.main()
