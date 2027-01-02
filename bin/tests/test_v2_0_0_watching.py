#!/usr/bin/env python3
"""v2.0.0 (part 6, K1): the whole factory started again, and who watches whom (bin/restarts.py, bin/lookout.py), on the stand-ins
of test_v2_0_0_millwright.py.

  the halt     one that comes during a restart holds it, and it goes on after the resume; an owner's down ends it
  both down    the millwright and the watcher: the look starts the watcher, and the watcher the millwright

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_watching.py'
"""
import contextlib
import io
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
import test_v2_0_0_millwright as M  # noqa: E402
import test_v20_5_repair as R  # noqa: E402
import fleetwatch  # noqa: E402
import repair  # noqa: E402

World = M.World


class TheWhole(R.Base):
    """The factory started again: the work under way ends first, and is taken up again."""

    def go(self, w, working=lambda: [], phase="settle", agents=("wright", "builders", "readers")):
        import restarts
        if restarts.under_way(self.config()) is None:
            restarts.begin(self.config(), phase, agents)
        return restarts.go_on(self.config(), run=w.run, wait=lambda check: check(), working=working, pause=lambda s: None)

    def test_it_waits_for_each_turn_then_stops_and_starts_all(self):
        left = [["builders", "readers"], ["builders"], [], ["readers"], [], []]        # told an order as the last turn ended
        with World(self) as w:
            state, said = self.go(w, working=lambda: left.pop(0))
        self.assertEqual((state, left), ("done", []), said)
        self.assertEqual(w.said(), ["close --everything", "up builders", "up readers", "up wright", "begin rest"])
        self.assertTrue(all(e.get("FACTORY_START_WAIT") for a, e in w.calls if a[0] == "up"), "it undoes no owner's down")

    def test_what_an_ended_session_was_told_its_new_one_is_told(self):
        """An inspector rules on a report and picks nothing."""
        import restarts
        said = []
        with World(self) as w:
            self.assertEqual(self.go(w)[0], "done")
        restarts.tell_again(self.config(), said.extend)
        self.assertEqual(said, ["builders", "readers", "wright"])
        restarts.tell_again(self.config(), said.extend)
        self.assertEqual(len(said), 3)
        for code, more in ((1, 0), (0, 1)):        # one agent alone, or after a reboot
            with World(self):
                restarts.start_agent(self.config(), "readers", "", lambda c, a, e: (code, ""))
            restarts.tell_again(self.config(), said.extend)
            self.assertEqual(len(said), 3 + more)
        restarts.put_off(self.config(), "readers")
        with mock.patch.object(restarts, "stopped", lambda c, stem=None: stem == "readers"):
            restarts.tell_again(self.config(), said.extend)
        self.assertEqual(len(said), 4, "the owner has taken it down")
        restarts.tell_again(self.config(), said.extend)
        self.assertEqual(len(said), 5)

    def test_no_session_of_a_room_its_owner_reads_is_ended_and_another_s_is_started_again(self):
        """The seventh review of the merge with part 4: no pass starts a millwright or an inspector once the terminal is closed."""
        import agentup
        import restarts
        c, now = self.config(), time.time()
        c.agents["builders"] = dict(c.agents["builders"], type="room")
        with World(self), mock.patch("roomwatch.looked_at", lambda session: True), \
                mock.patch.object(agentup, "states", lambda **k: {c.session(s): agentup.IDLE for s in self.idle}):
            for self.idle, theirs in ((["builders"], True), (["wright"], False)):
                self.assertEqual(restarts.agent_down(c, self.idle[0], now), ("no claude runs in its session", theirs))
                self.assertEqual("a terminal is open" in (restarts.in_use(c) or ""), theirs)

    def test_one_that_keeps_failing_is_given_up_and_told(self):
        import restarts
        restarts.begin(self.config(), "start", ["builders"])
        with mock.patch.object(restarts, "go_on", side_effect=OSError("no room")):
            for n in range(restarts.WHOLE_TRIES):
                self.assertTrue(restarts.quiet(self.config()), n)
                try:
                    restarts.work(self.config(), "restarts")
                except OSError:
                    pass
        self.assertFalse(restarts.quiet(self.config()))
        self.assertIn("no room", self.letter("owner", "start-failed"))

    def test_one_asked_for_that_leaves_agents_down_is_told_to_the_owner_too(self):
        import restarts
        for theirs in ("the owner is typing", None):
            with self.subTest(theirs=theirs), World(self) as w, mock.patch.object(restarts, "factory_up", w.run), \
                    mock.patch.object(restarts, "wait_for", lambda check, **k: check()), \
                    mock.patch.object(restarts, "working_now", lambda c: ([], None)):
                restarts.ask(self.config(), "factory", "all of it hangs", by="wright")
                w.hook = lambda args: setattr(w, "code", int(args[0] == "up"))
                with mock.patch.object(restarts, "in_use", lambda c: theirs), mock.patch.object(repair, "tell_owner") as told:
                    restarts.work(self.config(), "restarts")
                self.assertEqual(told.call_count, int(theirs is None), "nothing was ended before it")
                if not theirs:
                    self.assertIn("all of it hangs", told.call_args[0][3])

    def test_one_that_waited_for_an_environment_goes_on_waiting_while_somebody_types(self):
        import restarts
        config = self.config()
        for looks, state in ((2, "asked"), (0, "failed")):
            r = {"id": "r1", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked", "looks": looks}
            with World(self) as w, mock.patch.object(restarts, "factory_up", w.run), mock.patch.object(restarts, "working_now", lambda c: ([], True)), \
                    mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(restarts, "in_use", lambda c: "somebody is typing"), \
                    mock.patch.object(repair, "tell_millwright"):
                restarts.save(config, r)
                restarts.do(config, r)
                self.assertEqual((restarts.requests(config)[0]["state"], w.said(), restarts.under_way(config)), (state, [], None))

    def test_an_agent_the_owner_stops_meanwhile_is_no_failure(self):
        import restarts
        with World(self) as w, mock.patch.object(restarts, "start_agent", lambda c, s, *a: restarts.CLOSED if s == "builders" else w.run(c, ["up", s])[0] or None):
            state, said = self.go(w, phase="start")
            self.assertEqual((state, said.split(";")[0]), ("done", "2 agents up"))
            r = {"id": "r1", "target": "builders", "why": "it hangs", "by": "wright", "at": 1, "state": "asked"}
            w.up.clear()
            with mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(repair, "tell_millwright"):
                self.assertIn("ended: the owner's factory down", restarts.do(self.config(), r)[0])

    def test_the_way_out_is_kept_for_the_suites_and_no_password(self):
        import restarts
        env = {"HTTPS_PROXY": "http://proxy.example.invalid:3128", "no_proxy": "localhost", "SSL_CERT_FILE": "/etc/ca.pem", "PIP_INDEX_URL": "https://pip.example.invalid/x",
               "HTTP_PROXY": "http://me:wo/rd@proxy.example.invalid", "ALL_PROXY": "me:word@proxy.example.invalid:3128", "STORE_WORD": "x"}
        with mock.patch.dict(os.environ, env):
            restarts.note_running(self.config(), time.time(), set())
            got = restarts.was_running(self.config())["env"]
        self.assertEqual({k: got.get(k) for k in env}, dict(env, PIP_INDEX_URL=None, HTTP_PROXY=None, ALL_PROXY=None, STORE_WORD=None))

    def test_the_variables_the_settings_paths_begin_with_are_kept(self):
        import factory_config
        import lookout
        import restarts
        config = self.config()
        config.raw = dict(config.raw, ops={"conda_envs_dir": "$QUILL_CONDA/envs", "x": ["${QUILL_WORK}/a"]}, layout={"vault": "$QUILL_VAULT"}, mcp={"file_roots": {"books": "$QUILL_BOOKS"}, "python": "$QUILL_PY"}, monitor={"socket": "$QUILL_SOCK"},
                          watch={"alarm_cmd": "curl -H $QUILL_KEY /x", "token": "$QUILL_KEY"})
        self.assertEqual(set(restarts.env_kept(config)) - set(restarts.ENV_KEPT), {"QUILL_CONDA", "QUILL_WORK", "QUILL_VAULT", "QUILL_BOOKS", "QUILL_PY", "QUILL_SOCK"})
        with open(self.toml) as h:
            text = h.read()
        key = '\n[monitor]\nfront_door_secret_file = "$QUILL_WORK/_tools/monitor/front-door.key"\n'

        def look():
            with mock.patch("fleetlib.config", lambda: factory_config.load(self.toml)), mock.patch("fleetlib.owner_shell_refusal", lambda: None), \
                    mock.patch.object(lookout, "look", lambda c: [c.vault_dir]), contextlib.redirect_stderr(io.StringIO()) as said, \
                    contextlib.redirect_stdout(said):
                os.environ.pop("CLAUDECODE", None)
                return lookout.main(["--config", self.toml]), said.getvalue()
        with open(self.toml, "w") as h:
            h.write(text.replace('vault = "vault"', 'vault = "$QUILL_VAULT"') + key)
        with mock.patch.dict(os.environ, QUILL_WORK=config.root, QUILL_VAULT=self.P("vault"), QUILL_KEY="k"):
            restarts.note_running(self.config(), time.time(), sessions=set())
            self.assertNotIn("QUILL_KEY", restarts.was_running(self.config())["env"])
        with mock.patch.dict(os.environ), mock.patch("fleetlib.owner_shell_refusal", lambda: os.environ.get("QUILL_VAULT") and "a repair's test"), \
                contextlib.redirect_stderr(io.StringIO()):         # asked once the settings can be read
            os.environ.pop("CLAUDECODE", None)
            self.assertEqual(lookout.main(["--config", self.toml]), 2)
        with mock.patch.dict(os.environ):                         # the timer's: none of them is set
            code, said = look()
            self.assertEqual((code, self.P("vault") in said), (0, True), said)
        with open(self.toml, "w") as h:
            h.write(text.replace('[layout]\n', '[layout]\ntools_dir = "$QUILL_NONE/tools"\n'))
        with mock.patch.dict(os.environ):
            code, said = look()
            self.assertEqual(code, 1)
            self.assertIn("write the path out", said)

    def test_a_down_at_any_step_of_a_restart_is_no_failure(self):
        import restarts
        config = self.config()

        def close(c, args, env=None):
            os.makedirs(self.P("_tools/launch"), exist_ok=True)
            with open(self.P("_tools/launch/builders.owner"), "w") as h:
                h.write("1-2-3")
            return 0, ""
        r = {"id": "r1", "target": "builders", "why": "it hangs", "by": "kit", "at": 1, "state": "asked"}
        with World(self) as w, mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(restarts, "factory_up", lambda *a, **k: (
                w.up.clear(), close(*a))[1]), mock.patch.object(repair, "tell_owner") as told:
            self.assertIn("ended: ", restarts.do(config, r)[0])
        self.assertEqual(told.call_count, 0, "their own stop")
        with open(self.P("_tools/launch/+all.owner"), "w") as h:    # which closes no monitor
            h.write("1-2-3")
        with mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(restarts, "restart_monitor", lambda c: "the collector exited 1"), \
                mock.patch.object(repair, "tell_millwright"):
            self.assertIn("failed: the collector exited 1", restarts.do(config, dict(r, target="monitor", by="wright"))[0])

    def test_a_request_that_waited_is_done_with_the_machine_s_start(self):
        import restarts
        config = self.config()
        restarts.save(config, {"id": "r1", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked", "looks": 1, "next": 2})
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run), mock.patch.object(restarts, "wait_for", lambda check, **k: check()):
            w.up.clear()
            restarts.begin(config, "start", ["builders"])
            restarts.work(config, "restarts")
            self.assertEqual((restarts.requests(config)[0]["state"], "restarts" in restarts.pending(config)), ("done", False))
            self.assertNotIn("close --everything", w.said())
            restarts.save(config, {"id": "r1", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked", "looks": 1, "next": 2})
            w.up.clear()
            w.code = 1
            restarts.begin(config, "start", ["builders"])
            restarts.work(config, "restarts")
            self.assertEqual(restarts.requests(config)[0]["state"], "failed")

    def test_one_the_owner_stops_in_a_whole_restart_is_no_failure_whatever_its_start_says(self):
        import restarts
        with World(self) as w:
            def start(c, stem, *a):
                if stem != "builders":
                    return w.run(c, ["up", stem])[0] or None
                os.makedirs(self.P("_tools/launch"), exist_ok=True)
                with open(self.P("_tools/launch/builders.owner"), "w") as h:
                    h.write("1-2-3")
                return "claude did not start"
            with mock.patch.object(restarts, "start_agent", start):
                self.assertEqual(self.go(w, phase="start")[0], "done")

    def test_a_stop_before_it_is_on_record_leaves_no_old_reason(self):
        import restarts
        config = self.config()
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run), mock.patch.object(restarts, "working_now", lambda c: ([], True)), \
                mock.patch.object(restarts, "cannot_start_again", lambda c: ("builders", "it waits")):
            restarts.begin(config, "settle", ["builders"], "r1")
            with mock.patch.object(restarts, "over", side_effect=OSError("the disk is full")), self.assertRaises(OSError):
                restarts.go_on(config, run=w.run)
            self.assertNotIn("stays", restarts.under_way(config))
            restarts.go_on(config, run=w.run)
            self.assertEqual(restarts.under_way(config)["stays"], ["builders", "it waits"])

    def test_a_down_typed_while_the_environments_are_looked_at_ends_it(self):
        import restarts
        config = self.config()
        marks = os.path.join(config.at_root(config.layout["tools_dir"]), "launch")

        def look(c):
            os.makedirs(marks, exist_ok=True)
            for ext in (".owner", ".undone"):                    # their down, and their up after it
                with open(os.path.join(marks, restarts.EVERYONE + ext), "w") as h:
                    h.write("1-2-3")
        r = {"id": "r9", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked"}
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run), mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(
                restarts, "cannot_start_again", look), mock.patch.object(restarts, "working_now", lambda c: ([], True)), mock.patch.object(
                repair, "tell_millwright"):
            restarts.save(config, r)
            self.assertIn("ended", restarts.do(config, r)[0])
            self.assertEqual(w.said(), [], "what runs now is the owner's own start")

    def test_one_whose_environment_is_built_meanwhile_comes_up_after_it(self):
        import restarts
        config = self.config()
        waits = "the change waits: no such version"
        for before, built, state, letters in ((restarts.BUILDS, None, "done", 0), (waits, waits, "asked", 1), (waits, None, "failed", 1)):
            with self.subTest(before=before, built=built), World(self) as w, mock.patch.object(restarts, "factory_up", w.run), mock.patch.object(
                    repair, "tell_owner") as told:
                there = {"builders": before}
                with mock.patch.object(restarts, "no_environment", lambda c, s, *a: there.get(s)):
                    restarts.begin(config, "settle", ["wright", "builders", "readers"])
                    got = self.go(w)
                    self.assertEqual((got[0], w.said()), ("failed", []), "it works on: nothing is ended")
                    self.assertIn("nothing was ended, as builders could not be started again", got[1])
                    restarts.begin(config, "settle", ["wright"])             # builders started since by the owner
                    self.assertEqual((self.go(w)[0], w.said()), ("failed", []))
                    r = {"id": "r9", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked"}
                    with mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(repair, "tell_millwright"):
                        told.reset_mock()
                        self.assertIn("r9 waits: ", restarts.do(config, r)[0], "and before anybody waits")
                        self.assertEqual((r["state"], told.call_count, w.said()), ("asked", int(before == waits), []))
                        begun = []
                        with mock.patch.object(restarts, "cannot_start_again", lambda c: begun.pop() if begun else begun.append(("builders", before))), \
                                mock.patch.object(restarts, "working_now", lambda c: ([], True)):       # there at the first look, not once the turns ended
                            r = {"id": "r8", "target": "factory", "why": "it hangs", "by": "wright", "at": 1, "state": "asked"}
                            self.assertIn("r8 waits: ", restarts.do(config, r)[0])
                        r = next(x for x in restarts.requests(config) if x["id"] == "r8")
                        self.assertEqual((r["state"], r["looks"], w.said(), restarts.under_way(config)), ("asked", 1, [], None))
                    told.reset_mock()
                    w.up.clear()                                 # but after the machine's start
                    restarts.begin(config, "start", ["wright", "builders", "readers"])
                    got = self.go(w)
                    self.assertEqual(got[0], "done")
                    self.assertIn("2 agents up; builders once the environment for it is built", got[1])
                    r = restarts.requests(config)[-1]
                    self.assertEqual((r["target"], r["by"], r["state"]), ("builders", "kit", "asked"))
                    os.remove(restarts.restart_path(config)) if os.path.exists(restarts.restart_path(config)) else None
                    there["builders"], w.code = built, int(state == "failed")
                    restarts.do(config, r)
                self.assertEqual((restarts.requests(config)[-1]["state"], told.call_count), (state, letters))

    def test_what_did_not_end_is_not_started_again(self):
        with World(self) as w:
            stays = {self.config().session("builders"), w.watch}

            def run(config, args, env=None):
                got = w.run(config, args, env)
                if args[0] == "close":
                    w.up |= stays
                    return 124, "it did not end"
                return got
            import restarts
            restarts.begin(self.config(), "settle", ["wright", "builders", "readers"])
            state, said = restarts.go_on(self.config(), run=run, wait=lambda check: check(), working=lambda: [], pause=lambda s: None)
        self.assertEqual((state, w.said()), ("failed", ["close --everything", "up readers", "up wright", "begin rest"]))
        self.assertIn("builders: not ended, so what runs is the one from before (it did not end)", said)
        self.assertIn(w.watch + ": not ended", said)

    def test_the_starts_of_one_end_within_a_bound(self):
        import restarts
        self.assertEqual(restarts.ended_in(["sh", "-c", "sleep 60 & sleep 60"], dict(os.environ), 0.2)[0], None)
        self.assertEqual(restarts.ended_in(["sh", "-c", "echo a; echo b >&2; exit 3"], dict(os.environ), 9), (3, "b\n\na\n"))
        clock = iter([0.0] + [restarts.WHOLE_SECONDS + 1.0] * 99)
        restarts.begin(self.config(), "start", ["builders", "readers"])
        with World(self) as w, mock.patch.object(restarts.time, "time", lambda: next(clock)), \
                mock.patch.object(restarts, "watcher_on", lambda c: False):
            w.beat = lambda t=None: None
            state, said = self.go(w)
        self.assertEqual((state, [s for s in w.said() if s.startswith("up")]), ("failed", []), said)

    def test_one_that_ends_no_session_costs_no_try(self):
        import restarts
        for theirs, tries in (("the owner is typing", {"restart:factory": 0}), (None, {"restart:factory": 1})):
            with self.subTest(theirs=theirs), World(self) as w, mock.patch.object(restarts, "factory_up", w.run), \
                    mock.patch.object(restarts, "wait_for", lambda check, **k: check()), \
                    mock.patch.object(restarts, "working_now", lambda c: ([], None)):
                restarts.ask(self.config(), "factory", "all of it hangs", by="wright")
                with mock.patch.object(restarts, "in_use", lambda c: theirs):
                    restarts.work(self.config(), "restarts")
                self.assertEqual(repair.tried(self.config(), ["restart:factory"]), tries)

    def test_the_watcher_is_not_in_a_turn_as_its_sessions_are_ended(self):
        import restarts
        free = []

        def look(args):
            with restarts.worker(self.config(), "turn") as got:
                free.append((args[0], got))
        for phase in ("settle", "stop"):
            with self.subTest(phase=phase), World(self) as w:
                w.hook = look
                self.assertEqual(self.go(w, phase=phase, agents=("wright",))[0], "done")
                self.assertEqual(free[:2], [("close", False), ("up", True)])
                del free[:]

    def test_a_start_another_one_holds_up_is_no_agent_up(self):
        import agentup
        import restarts
        with World(self, up=("wright",)):
            why = restarts.start_agent(self.config(), "builders", "", lambda c, a, e: (3, "being started by another"))
            self.assertIn("being started by another", why)
            self.assertIsNone(restarts.start_agent(self.config(), "wright", "", lambda c, a, e: (3, "up already")))
        self.assertEqual(agentup.CLAUDE, "claude")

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

    def test_one_held_before_anything_is_ended_waits_for_the_turns_again(self):
        import restarts
        import halt
        looks = []
        with World(self) as w, mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing" if len(looks) == 2 else None):
            self.assertIsNone(self.go(w, working=lambda: looks.append(1) or []))
            self.assertEqual((w.said(), restarts.under_way(self.config())["phase"]), ([], "settle"))

    def test_one_that_ended_as_the_kit_stopped_is_not_run_again(self):
        import restarts
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run), \
                mock.patch.object(restarts, "wait_for", lambda check, **k: check()), \
                mock.patch.object(restarts, "working_now", lambda c: ([], None)):
            restarts.ask(self.config(), "factory", "all of it hangs", by="wright")
            with mock.patch.object(restarts, "finish", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                restarts.work(self.config(), "restarts")
            del w.calls[:]
            restarts.work(self.config(), "restarts")
        self.assertEqual((w.said(), [r["state"] for r in restarts.requests(self.config())]), ([], ["done"]))
        self.assertFalse(restarts.quiet(self.config()))

    def test_an_agent_whose_session_does_not_end_is_not_told_as_up_again(self):
        import restarts
        with World(self) as w, mock.patch.object(restarts, "judge", lambda *a: None), mock.patch.object(
                restarts, "factory_up", lambda c, args, env=None: (1, "tmux does not answer")):
            restarts.ask(self.config(), "builders", "it hangs", by="wright")
            restarts.work(self.config(), "restarts")
        r = restarts.requests(self.config())[0]
        self.assertEqual((r["state"], r["said"]), ("failed", restarts.NOT_ENDED + " (tmux does not answer)"), w.said())

    def test_what_the_owner_opened_meanwhile_is_not_closed(self):
        import agentup
        with World(self) as w, mock.patch.object(agentup, "states", lambda **k: {self.config().session("builders"): agentup.STOPPED}):
            self.assertEqual(self.go(w)[0], "failed")
            self.assertEqual(w.said(), [])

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
                           capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml, XDG_STATE_HOME=self.P("state")))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("starting the factory again", r.stderr)
        for ext, held in ((".owner", False), (".undone", True)):       # the owner's down ended it; their up, and it is the worker's again
            os.makedirs(self.P("_tools/launch"), exist_ok=True)
            with open(self.P("_tools/launch/+all" + ext), "w") as h:
                h.write("5-5-5\n")
            r = subprocess.run(["bash", os.path.join(KIT, "hooks", "drain_inbox", "drain-inbox.sh"), "builders"], input="{}",
                               capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml, XDG_STATE_HOME=self.P("state")))
            self.assertEqual("starting the factory again" in r.stderr, held, ext)

    def test_an_install_ends_the_one_a_halt_holds(self):
        import halt
        import restarts
        restarts.begin(self.config(), "settle", [])
        self.assertIsNone(restarts.let_go(self.config()), "one that goes on is not ended")
        with mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
            self.assertIn("factory up", restarts.let_go(self.config()))
        self.assertFalse(restarts.quiet(self.config()))

    def test_an_install_ends_the_one_the_owner_s_down_left_behind(self):
        import restarts
        restarts.begin(self.config(), "start", ["builders"])
        path = self.P("_tools/launch/+all.owner")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("9-9-9\n")
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(restarts.quiet(self.config()))

    def test_an_mcp_server_whose_address_was_still_taken_is_asked_for_again(self):
        with open(self.toml, "a") as h:
            h.write("\n[mcp]\nenabled = true\n")
        for comes_up in (True, False):
            with self.subTest(comes_up=comes_up), World(self) as w:
                session = self.config().mcp["tmux_session"]
                w.up.add(session)

                def begun(args):
                    if args == ["begin", "mcp"] and comes_up:
                        w.up.add(session)
                w.hook = begun
                state, said = self.go(w)
                self.assertEqual((state, "MCP server" in said), ("done", False) if comes_up else ("failed", True), said)
                self.assertIn("begin mcp", w.said())

    def test_no_letter_wakes_an_agent_while_it_lasts(self):
        import fleetagent
        import restarts
        restarts.begin(self.config(), "settle", ["builders"])
        with World(self), mock.patch("typist.send", side_effect=AssertionError("typed")):
            self.assertIn("poke owed to builders", fleetagent.poke(self.config(), "builders", None, "x"))
            self.assertIn("not sent", fleetagent.poke(self.config(), "builders", None, "x", plain=True))

    def test_with_no_monitor_every_agent_that_is_up_is_in_a_turn(self):
        import fleetfresh
        import restarts
        for lanes in ({}, OSError("gone")):
            with mock.patch.object(fleetfresh, "read_lanes", side_effect=[lanes]), \
                    mock.patch.object(restarts, "up_now", lambda: {self.config().session(s) for s in self.config().agents if s != "readers"}):
                got, read = restarts.working_now(self.config())
            self.assertIn("builders", got)
            self.assertNotIn("readers", got)
            self.assertFalse(read)

    def test_one_the_monitor_has_no_word_of_is_in_a_turn(self):
        import fleetfresh
        import restarts
        at_rest = {"state": "idle", "last_call": 1.0}
        with mock.patch.object(fleetfresh, "read_lanes", side_effect=lambda *a: {"readers": at_rest}), \
                mock.patch.object(fleetfresh, "is_running", lambda c, s: True), \
                mock.patch("fleetwatch.with_millwright_lanes", lambda c, lanes, a, now=None: dict(lanes, wright=dict(at_rest, pane=True))), \
                mock.patch("fleetwatch.turn_over", lambda lane: True):
            got, read = restarts.working_now(self.config())
        self.assertTrue(read)
        self.assertIn("builders", got)
        self.assertFalse({"readers", "wright"} & set(got))

    def test_the_watcher_tells_nobody_while_it_lasts(self):
        import fleetwatch
        import restarts
        restarts.begin(self.config(), "settle", [])
        with mock.patch.object(fleetwatch, "gate_is_shut", lambda c, n: False), \
                mock.patch.object(fleetwatch, "offers_back", lambda *a: None), \
                mock.patch.object(fleetwatch, "pace_now", side_effect=AssertionError("a pass ran")):
            self.assertEqual(list(fleetwatch.turn(self.config(), time.time())), [])


class WhoWatchesIt(R.Base):
    def test_a_start_of_the_monitor_that_meets_the_tmux_server_ending_is_tried_again(self):
        import monitorwatch
        for fails, tries, said in ((1, 2, None), (9, 3, "tmux new-session failed (exit 1)")):
            asked = []

            def tm(*args):
                if args[0] == "new-session":
                    asked.append(args)
                return mock.Mock(returncode=1 if args[0] != "new-session" or len(asked) <= fails else 0, stdout="")
            with mock.patch.object(monitorwatch, "tm", tm), mock.patch.object(monitorwatch.time, "sleep", lambda s: None):
                self.assertEqual((monitorwatch.start(self.config()), len(asked)), (said, tries))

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

    def test_a_start_that_waits_its_turn_is_no_try(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self) as w:
            self.ran(w)
            w.up.discard(c.session("wright"))
            for n in range(6):                    # the worker is busy: the one request waits
                restarts.watch_over(c, now + n * 301, spawn=lambda *a: True)
        self.assertEqual(self.letters("owner"), [])
        self.assertEqual(len(restarts.requests(c)), 1)

    def test_a_millwright_that_starts_and_ends_again_is_told_too(self):
        import restarts
        c, now = self.config(), time.time()
        with World(self) as w, mock.patch.object(restarts, "factory_up", w.run):
            self.ran(w)
            for n in range(30):
                w.up.discard(c.session("wright"))
                restarts.watch_over(c, now + n * 120, spawn=lambda *a: True)
                restarts.work(c, "restarts")
                restarts.watch_over(c, now + n * 120 + 60, spawn=lambda *a: True)
            self.assertLessEqual(w.said().count("up wright"), 3)
            w.up.add(c.session("wright"))
            restarts.watch_over(c, now + 99 * 120, spawn=lambda *a: True)
            self.assertFalse(os.path.exists(restarts.at(c, "millwright.json")), "up for an hour: forgotten")
        self.letter("owner", "millwright-down")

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

    def test_a_repair_half_way_is_put_back_before_anything_starts(self):
        import restarts
        now = time.time()
        with World(self) as w:
            self.ran(w)
            for on_record in (False, True):
                with self.subTest(on_record=on_record):
                    del self.spawned[:]
                    w.up.clear()
                    repair.write_json(repair.applying_path(self.config()), {"repair": "p1"})
                    if on_record:
                        restarts.begin(self.config(), "settle", [])
                    self.look(w, now)
                    self.assertEqual((w.calls, self.spawned, restarts.quiet(self.config())), ([], ["repairs"], on_record))
                    self.assertEqual(restarts.pending(self.config(), now), ["repairs"])

    def test_with_no_watcher_the_look_begins_the_work(self):
        import restarts
        now = time.time()
        with World(self, watcher=False) as w, mock.patch.object(restarts, "watcher_on", lambda c: False):
            w.up.discard(self.config().session("builders"))
            restarts.ask(self.config(), "builders", "it is down", by="wright")
            self.look(w, now)
            self.assertEqual(self.spawned, ["restarts"])
            with mock.patch.object(restarts, "stopped", lambda c, name=None: True):
                self.look(w, now)
            self.assertEqual(self.spawned, ["restarts"])

    def test_a_down_typed_as_the_watcher_is_started_is_seen(self):
        import restarts
        path = self.P("_tools/launch/+all.owner")
        os.makedirs(os.path.dirname(path), exist_ok=True)

        def down(*a, **k):
            with open(path, "w") as h:
                h.write("8-8-8\n")
        with World(self, watcher=False) as w, mock.patch.object(restarts, "factory_up", w.run):
            restarts.ask(self.config(), "watcher", "it is down", by="wright")
            with mock.patch.object(repair, "note_try", down):
                restarts.work(self.config(), "restarts")
            marks = [e["FACTORY_ASKED"] for a, e in w.calls if a == ["begin", "watch"]]
            self.assertTrue(restarts.down_since(self.config(), marks[0], restarts.EVERYONE), "factory-up starts nothing on them")

    def test_one_the_owner_s_down_ended_holds_no_agent(self):
        import restarts
        restarts.begin(self.config(), "settle", [])
        self.assertTrue(restarts.quiet(self.config()))
        with mock.patch.object(restarts, "stopped", lambda c, name=None: True):
            self.assertFalse(restarts.quiet(self.config()))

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

    def test_what_a_bare_factory_up_starts_is_what_is_kept_up(self):
        import factory_up_settings
        import restarts
        config = self.config()
        for stem, kind in (("desk", "desk"), ("menders", "room")):
            config.agents[stem] = dict(config.agents["builders"], type=kind, standing=False)
        mine = ["builders", "desk", "menders", "planner"]
        for on, kept in ((True, ["builders"]), (False, ["builders", "menders", "planner"])):
            config.floor["enabled"] = on
            with self.subTest(floor=on):
                self.assertEqual(restarts.note_running(config, time.time(), {config.session(s) for s in mine}), kept)
                self.assertEqual(sorted(dict(factory_up_settings.settings(config))["ON_DEMAND"].split()), [s for s in mine if s not in kept])
                for stem in mine:
                    if stem not in kept:
                        with self.assertRaisesRegex(repair.Refused, "starts it for each job"):
                            restarts.judge(config, {"target": stem}, time.time())

    def test_while_the_whole_factory_is_started_again_the_desk_is_ended_and_none_is_started(self):
        import desk
        import restarts
        got = []
        with mock.patch.object(desk, "desk_pass", side_effect=lambda c, now, starts=True: got.append(starts) or []):
            for quiet in (True, False):
                with mock.patch.object(restarts, "quiet", return_value=quiet):
                    fleetwatch.desk_pass(self.config(), time.time())
        self.assertEqual(got, [False, True])

    def test_what_runs_a_repair_s_files_is_what_is_started_again(self):
        with World(self) as w:
            w.up.add(self.config().monitor["tmux_session"])
            self.assertEqual(self.after(w, ["monitor/collector/letters_source.py"]), ["monitor", "watcher"])
            self.assertEqual(self.after(w, ["monitor/collector/x.py"], down=True), ["monitor"], "a down leaves it running")
            self.assertEqual(self.after(w, ["bin/presence.py"]), ["monitor", "watcher"], "both read it")
            self.assertEqual(self.after(w, ["factory_mcp/design_tools.py"]), [], "the MCP server's alone, and it is not up")
            w.up.discard(w.watch)
            self.after(w, ["bin/theloop.py"], by_hand=True)
        self.assertIn("within a minute the kit starts one", self.letter("owner", "watch-again"))

    def test_what_a_repair_ended_for_good_is_started_on_the_files_put_back(self):
        c = self.config()
        repair.write_json(repair.applying_path(c), {"repair": "p1", "at": 1.0})
        with World(self) as w, mock.patch.dict(c.mcp, enabled=True), mock.patch.object(self, "config", lambda: c):
            w.up.add(c.mcp["tmux_session"])
            self.assertEqual(self.after(w, ["bin/fleetlib.py"]), ["mcp", "watcher"])
            w.up -= {c.mcp["tmux_session"], w.watch}           # neither came up on the repair
            self.assertEqual(self.after(w, ["bin/fleetlib.py"]), ["mcp", "watcher"])

    def test_a_machine_that_stopped_is_the_timer_s_to_bring_back(self):
        c = self.config()
        with World(self) as w:
            # one the owner started before the kit's look runs the repair's files; of what ran before, nothing is started here
            for boot, up, again in (("another", {w.watch}, ["watcher"]), ("another", set(), []), (None, set(), [])):
                w.up = up
                repair.write_json(repair.applying_path(c), {"repair": "p1", "at": 1.0, "boot": boot, "ran": [
                    w.watch, c.monitor["tmux_session"], c.session("builders")]})
                self.assertEqual(self.after(w, ["bin/fleetlib.py"]), again)

    def test_a_whole_restart_starts_what_the_owner_started_while_it_waited_too(self):
        import restarts
        c = self.config()
        with World(self) as w:
            restarts.begin(c, "settle", ["readers"])
            restarts.go_on(c, run=w.run, wait=lambda check: None, working=lambda: [], pause=lambda s: None)
            self.assertIn("up builders", [s.replace("-c ", "") for s in w.said()])

    def test_a_look_that_a_repair_broke_holds_up_no_undo_of_it(self):
        import restarts
        begun = []
        with World(self), mock.patch("monitorwatch.read_state", side_effect=ValueError("broken")), \
                mock.patch.object(restarts, "tell_down", side_effect=ValueError("broken")), \
                mock.patch.object(restarts, "pending", lambda *a: ["repairs"]):
            out = restarts.watch_over(self.config(), time.time(), spawn=lambda config, kind: begun.append(kind) or True)
        self.assertEqual(begun, ["repairs"])
        self.assertIn("ValueError: broken", out[0])

    def test_a_folder_that_takes_no_locks_stops_nothing(self):
        import fcntl
        import restarts
        import wayback
        c = self.config()

        def flock(*a):
            raise OSError(37, "No locks available")
        os.makedirs(repair.folder(c), exist_ok=True)
        with mock.patch.object(fcntl, "flock", flock), World(self, ()), mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml}):
            with restarts.worker(c) as got:
                self.assertTrue(got)
            with wayback.kits_work_held({"tools": self.P("_tools")}) as got:
                self.assertTrue(got)
            restarts.ask(c, "builders", "gone")
            repair.note_try(c, "repair", ["x"], "p1", 1.0)
            self.assertEqual(repair.testing(c), set())
            with repair.tests_on_record():
                self.assertEqual(repair.testing(c), {os.getpid()})

    def test_a_report_made_from_an_install_s_exported_code_reads_the_checkout(self):
        import subprocess
        env = dict(os.environ, FACTORY_KIT_HANDOVER="1", FACTORY_KIT_CHECKOUT=self.kit, PYTHONPATH=BIN)
        got = subprocess.run([sys.executable, "-c", "import kitreport; print(kitreport.KIT)"], env=env, capture_output=True, text=True)
        self.assertEqual(got.stdout.strip(), self.kit, got.stderr)

    def test_a_server_that_hangs_is_not_up(self):
        import restarts
        c, up = self.config(), set()

        def factory_up(config, args, env):
            if c.mcp["tmux_session"] in up:
                return 0, "already up"
            up.add(c.mcp["tmux_session"])
            return 1, "nothing answers"

        def run(command, **k):
            up.discard(command[-1].lstrip("="))
        with mock.patch.object(restarts.subprocess, "run", run), mock.patch("fleetagent.tmux_sessions", lambda: up):
            self.assertEqual(restarts.restart_mcp(c, "", factory_up, lambda s: None), "nothing answers")

    def test_a_letter_that_cannot_be_written_waits_and_nothing_waits_for_it(self):
        import restarts
        c, begun, box = self.config(), [], self.P("correspondence/issues")
        shutil.rmtree(box, ignore_errors=True)
        os.makedirs(os.path.dirname(box), exist_ok=True)
        with open(box, "w"):
            pass
        with World(self, ("wright",)), mock.patch.object(restarts, "pending", lambda *a: ["repairs"]), \
                mock.patch.object(restarts, "note_running", lambda *a: ["wright", "builders"]), \
                mock.patch.object(restarts, "DOWN_SECONDS", 0):
            turn = lambda: restarts.watch_over(c, time.time(), spawn=lambda config, kind: begun.append(kind) or True)     # noqa: E731
            turn()
            self.assertEqual(begun, ["repairs"])
            os.remove(box)
            turn()
        self.assertEqual(len(self.letters("issues")), 1, "once, though a turn later")

    def test_no_watcher_is_ended_in_the_middle_of_its_turn(self):
        import restarts
        import threading
        c, order = self.config(), []
        with World(self) as w, mock.patch.object(restarts.subprocess, "run", lambda *a, **k: order.append("ended")):
            with restarts.worker(c, "turn"):
                t = threading.Thread(target=restarts.restart_watcher, args=(c, "", w.run, lambda check: None))
                t.start()
                time.sleep(0.6)
                order.append("the turn is over")
            t.join()
            self.assertEqual(order, ["the turn is over", "ended"])
            w.beat(time.time() - restarts.WATCHER_LATE - 60)         # stuck: nothing to wait for
            with restarts.worker(c, "turn"):
                restarts.restart_watcher(c, "", w.run, lambda check: None)
        self.assertEqual(order[-1], "ended")

    def test_one_whose_turn_does_not_end_is_not_ended_and_said(self):
        import restarts
        c = self.config()
        with World(self) as w, mock.patch.object(restarts, "TURN_SECONDS", 0.3), restarts.worker(c, "turn"), \
                mock.patch.object(restarts.subprocess, "run", side_effect=AssertionError("ended")):
            self.assertIn("turn did not end", restarts.restart_watcher(c, "", w.run, lambda check: None))
            restarts.begin(c, "settle", ["builders"])
            state, said = restarts.go_on(c, run=w.run, working=lambda: [], pause=lambda s: None)
            self.assertEqual((state, w.said()), ("failed", []), said)

    def test_silence_is_no_reason_while_nobody_can_say_what_it_does_or_it_works(self):
        import restarts
        import seats
        c, now = self.config(), time.time()
        os.makedirs(seats.count.folder(c), exist_ok=True)
        for lanes, state, down in (({}, None, None), ({"builders": {}}, "working", None), ({"builders": {}}, "over", "it does not answer"),
                                   ({"builders": {}}, None, "it does not answer")):
            with self.subTest(lanes=lanes, state=state), World(self, ("builders",)), mock.patch("agentup.commands", lambda s: False), \
                    mock.patch("fleetwatch.silent_agents", lambda config, now: {"builders": 1.0}), \
                    mock.patch("fleetfresh.read_lanes", lambda config, now=None: lanes), \
                    mock.patch("typist.turn_state", lambda *a, **k: state):
                self.assertEqual(restarts.agent_down(c, "builders", now), (down, False))

    def test_a_room_the_watcher_could_not_bring_back_is_down_whatever_its_lane_says(self):
        import restarts
        import seats
        import roomwatch
        c, now = self.config(), time.time()
        os.makedirs(seats.count.folder(c), exist_ok=True)
        with World(self, ("builders",)), mock.patch("fleetfresh.read_lanes", lambda config, now=None: {"builders": {}}), \
                mock.patch("typist.turn_state", lambda *a, **k: "working"), mock.patch("agentup.commands", lambda s: False):
            self.assertEqual(restarts.agent_down(c, "builders", now), (None, False))
            roomwatch._write(c, {"builders": {"up": now - 900, "failing": now - 60, "tries": [now - 900]}})
            self.assertEqual(restarts.agent_down(c, "builders", now), ("the watcher started it again, and that did not take", False))

    def test_a_request_the_kit_cannot_carry_out_holds_up_no_other(self):
        import restarts
        c = self.config()
        with World(self, ()):
            restarts.ask(c, "builders", "gone")
            restarts.ask(c, "keeper", "gone")

            def start(config, stem, marks, *a, **k):
                if stem == "builders":
                    raise OSError("no factory-up")
                return None
            with mock.patch.object(restarts, "start_agent", start):
                for _ in range(3):
                    restarts.work(c, "restarts")
            self.assertEqual([r["state"] for r in restarts.requests(c)], ["failed", "done"])
            self.assertIn("no factory-up", restarts.requests(c)[0]["said"])

    def test_a_letter_that_cannot_be_written_holds_up_no_start_and_no_repair(self):
        import fleetwatch
        import restarts
        seen = []
        with mock.patch.object(restarts, "watch_over", lambda *a, **k: seen.append("over") or []), \
                mock.patch.object(repair, "health", side_effect=OSError("no mailbox")):
            self.assertIn("failed: OSError", fleetwatch.repair_pass(self.config(), time.time())[-1][1])
        self.assertEqual(seen, ["over"])

    def test_never_two_watchers(self):
        import restarts
        one = restarts.one_watcher(self.config(), wait=0)
        self.assertIsNone(restarts.one_watcher(self.config(), wait=0))
        one.close()
        restarts.one_watcher(self.config(), wait=0).close()

    def test_no_pass_runs_before_the_lock_is_got(self):
        import fleetlib
        import fleetwatch
        import restarts
        tries, passes = [], []

        def once(config):
            tries.append(1)
            if len(tries) == 1:
                raise OSError("read-only for a moment")
            return None
        with mock.patch.object(restarts, "one_watcher", once), mock.patch.object(fleetlib, "config", self.config), \
                mock.patch.object(fleetwatch, "monitor_pass", lambda *a, **k: passes.append(1) or []), \
                mock.patch.object(fleetwatch.time, "sleep", lambda s: self.assertLess(len(tries) + len(passes), 5)):
            self.assertEqual(fleetwatch.main([]), 2)
        self.assertEqual((len(tries), passes), (2, []))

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
        import roomwatch
        c, now = self.config(), time.time()
        with World(self) as w:
            w.up.add(c.session("keeper"))
            roomwatch._write(c, {roomwatch.PASS: {"t": now + 660}, "builders": {"up": now}, "readers": {"up": now, "waits": "its environment is being built"}})
            self.ran(w)
            for stem in ("keeper", "builders", "readers"):
                w.up.discard(c.session(stem))
            for n in range(12):
                restarts.watch_over(c, now + 60 * n, spawn=lambda *a: True)
        self.assertIn("factory repair restart keeper", self.letter("issues", "keeper-down"))
        self.assertIn("factory repair restart readers", self.letter("issues", "readers-down"), "one the watcher cannot start")
        self.assertEqual(len(self.letters("issues")), 2, "a room the watcher starts again itself has none: that tells of it where it fails (bin/roomwatch.py)")
        roomwatch._write(c, {})
        with World(self, ("keeper", "readers")):
            for n in range(20, 32):
                restarts.watch_over(c, now + 60 * n, spawn=lambda *a: True)
        self.assertIn("factory repair restart builders", self.letter("issues", "builders-down"), "one the watcher never saw up")

    def test_the_note_of_what_runs_holds_no_secret(self):
        with World(self) as w, mock.patch.dict(os.environ, {"SOME_TOKEN": "abc", "PATH": "/x:/usr/bin"}):
            self.ran(w)
        with open(self.P("_tools/repair/running.json")) as h:
            said = h.read()
        self.assertIn("/x:/usr/bin", said)
        self.assertNotIn("abc", said)


if __name__ == "__main__":
    unittest.main()
