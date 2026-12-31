#!/usr/bin/env python3
"""v20.6: the kit's hooks run under the factory's own Python, and never fail in silence.

The first factory's rooms run in conda environments whose Python is 3.10. Their sessions inherit it, and every hook
command was a bare `python3`, so the hooks ran under 3.10, could not import factory_config (tomllib, 3.11+), and exited
0 having done nothing: no `.session-started` stamp, so the kit never saw the new session after /clear and typed no start
line until the 10-minute fallback (31 of 31 clears for one room, 14 to 15 minutes each); and the Stop hook's settings
helper failed, so mail was never checked at a turn's end.

  settings    every hook command in every type's settings, and the status line, names ops.system_python (the fence
              registry's interpreter); the drain gets it as --python. None is a bare python3
  record      record.py, run where tomllib cannot be imported, says so on stderr (the problem, the interpreter) and exits
              1, not 0 in silence; never exit 2, never stdout. compact_record.py the same
  drain       drain-inbox.sh checks mail when the session's python3 cannot read factory.toml: with --python, or (settings
              from before v20.6) the first 3.11+ it finds; with none it says why and lets the stop go (exit 1)
  factory     bin/factory run by a Python without tomllib hands itself to one with it
  loop        a start line owed for want of the stamp is typed once the monitor's lane names a new session begun since
              the clear (as took() judges a clear), and Health names the agent's hooks as not running until a stamp
              comes again
  real 3.10   where a python3.10 is on PATH (or FACTORY_TEST_PY310 names one): the hook fails loudly under it

    python3 -m unittest discover -s bin/tests -p 'test_v20_6_hooks_python.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path.insert(0, HERE)
import test_v17_9_compactions as C  # noqa: E402
import test_v19_2_loop as L  # noqa: E402

RECORD = os.path.join(KIT, "hooks", "permission_record", "record.py")
COMPACT = os.path.join(KIT, "hooks", "compact_record", "record.py")
DRAIN_TESTS = os.path.join(KIT, "hooks", "drain_inbox", "tests")
NOW, MIN = L.NOW, L.MIN
PY310 = os.environ.get("FACTORY_TEST_PY310") or shutil.which("python3.10")


def old_python(where):
    """A `python3` that cannot import tomllib, as a 3.10 environment's: this interpreter with a tomllib that fails to
    import ahead of the standard library's. -> (its folder, its path)."""
    shadow = os.path.join(where, "shadow")
    folder = os.path.join(where, "envbin")
    os.makedirs(shadow, exist_ok=True)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(shadow, "tomllib.py"), "w") as h:
        h.write("raise ModuleNotFoundError(\"No module named 'tomllib'\", name='tomllib')\n")
    path = os.path.join(folder, "python3")
    with open(path, "w") as h:
        h.write('#!/bin/sh\nPYTHONPATH="%s" exec "%s" "$@"\n' % (shadow, sys.executable))
    os.chmod(path, 0o755)
    return folder, path


class Settings(C.Fixture):
    def test_every_hook_and_the_status_line_name_the_factory_s_python(self):
        self.write_toml(C.WRIGHT + '\n[ops]\nsystem_python = "%s"\n' % sys.executable)
        import fleetsettings
        config = self.config()
        for kind in C.TYPES:
            stem = self.stem_of(kind)
            want = fleetsettings.desired(config, stem)
            commands = [h["command"] for entries in want["hooks"].values() for e in entries for h in e["hooks"]]
            commands.append(want["statusLine"]["command"])
            with self.subTest(kind=kind):
                self.assertTrue(commands)
                for command in commands:
                    self.assertFalse(command.startswith("python3 "), command)
                    if "drain-inbox.sh" in command:
                        self.assertIn(" --python %s " % sys.executable, command)
                    elif command.startswith("sh -c '"):       # v2.0.0 (part 4): wrapped, so a hook that cannot run refuses
                        self.assertTrue(command.startswith("sh -c 'timeout 8 %s " % sys.executable), command)
                    else:
                        self.assertTrue(command.startswith(sys.executable + " "), command)

    def test_a_manifest_may_name_the_python(self):
        self.write_toml('\n[ops]\nsystem_python = "/opt/py311/bin/python3"\n')
        import fleetkit
        got = fleetkit.expand(self.config(), {"change": [{
            "check": "settings_hook", "event": "SessionStart", "path": "{dir}/.claude/settings.json",
            "expect": "{python} {hooks}/permission_record/record.py --config {config} {stem}", "what": "x",
            "agents": "type:room"}]})
        self.assertTrue(got[0]["expect"].startswith("/opt/py311/bin/python3 "), got[0]["expect"])


class OlderReleases(C.Fixture):
    """An install that walks releases before v20.6 reads their settings_hook changes back against the settings v20.6
    writes: a bare `python3 ...` and a drain with no --python are the same hook under the factory's interpreter."""

    def test_an_older_manifest_s_hooks_read_back_against_v20_6_s_settings(self):
        self.write_toml(C.WRIGHT + '\n[ops]\nsystem_python = "%s"\n' % sys.executable)
        import fleetkit
        import fleetsettings
        config = self.config()
        changes = fleetkit.expand(config, {"change": [
            {"check": "settings_hook", "event": "SessionStart", "path": "{dir}/.claude/settings.json", "what": "x",
             "expect": "python3 {hooks}/permission_record/record.py --config {config} {stem}", "agents": "*"},
            {"check": "settings_hook", "event": "Stop", "path": "{dir}/.claude/settings.json", "what": "x",
             "expect": "{hooks}/drain_inbox/drain-inbox.sh --config {config} {stem}", "agents": "*"},
            {"check": "settings_hook", "event": "SessionStart", "path": "{dir}/.claude/settings.json", "what": "x",
             "expect": "{python} {hooks}/permission_record/record.py --config {config} {stem}", "agents": "*"}]})
        self.assertTrue(changes)
        for c in changes:
            text = json.dumps(fleetsettings.desired(config, c["agent"]))
            with self.subTest(agent=c["agent"], expect=c["expect"]):
                self.assertIsNone(fleetkit.read_back(c, text))

    def test_another_script_under_the_python_is_still_not_the_hook(self):
        self.write_toml('\n[ops]\nsystem_python = "%s"\n' % sys.executable)
        import fleetkit
        import fleetsettings
        config = self.config()
        c = fleetkit.expand(config, {"change": [
            {"check": "settings_hook", "event": "SessionStart", "path": "{dir}/.claude/settings.json", "what": "x",
             "expect": "python3 {hooks}/compact_keep/keep.py room", "agents": "type:room"}]})[0]
        self.assertIsNotNone(fleetkit.read_back(c, json.dumps(fleetsettings.desired(config, c["agent"]))))


class LoudHooks(C.Fixture):
    def run_under(self, python, script, stem, payload):
        r = subprocess.run([python, script, "--config", self.toml, stem], input=json.dumps(payload),
                           capture_output=True, text=True, timeout=30, env=dict(os.environ, HOME=self.tmp))
        return r.returncode, r.stdout, r.stderr

    def test_record_without_tomllib_says_so_and_exits_1(self):
        _, python = old_python(self.tmp)
        stem = self.stem_of("room")
        code, out, err = self.run_under(python, RECORD, stem, {"hook_event_name": "SessionStart", "source": "clear",
                                                               "session_id": "s-1"})
        self.assertEqual((code, out), (1, ""), err)
        self.assertIn("tomllib", err)
        self.assertIn("3.11", err)
        self.assertIn(sys.executable, err, "the interpreter it ran under")

    def test_record_with_tomllib_stamps_and_says_nothing(self):
        stem = self.stem_of("room")
        code, out, err = self.run_under(sys.executable, RECORD, stem, {"hook_event_name": "SessionStart",
                                                                       "source": "clear", "session_id": "s-1"})
        self.assertEqual((code, out, err), (0, "", ""))

    def test_compact_record_without_tomllib_says_so_and_exits_1(self):
        _, python = old_python(self.tmp)
        code, out, err = self.run_under(python, COMPACT, self.stem_of("room"), {"hook_event_name": "PostCompact",
                                                                                 "trigger": "auto"})
        self.assertEqual((code, out), (1, ""), err)
        self.assertIn("tomllib", err)

    @unittest.skipUnless(PY310, "no python3.10 on PATH and FACTORY_TEST_PY310 unset")
    def test_record_under_a_real_python_3_10(self):
        code, out, err = self.run_under(PY310, RECORD, self.stem_of("room"), {"hook_event_name": "SessionStart",
                                                                               "source": "clear", "session_id": "s"})
        self.assertEqual((code, out), (1, ""), err)
        self.assertIn("3.10", err)


class Drain(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, DRAIN_TESTS)
        import test_drain_inbox as D
        self.D = D
        self.sb = tempfile.mkdtemp(prefix="drain-py-")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.f = D.Factory(self.sb, D.reading(10))
        self.envbin, self.old = old_python(self.sb)

    def run_drain(self, python_flag=None, path=None, extra_env=None):
        env = dict(os.environ, XDG_STATE_HOME=os.path.join(self.sb, "state"), HOME=self.sb,
                   FACTORY_GATE_NOW=str(self.D.NOW), PATH=path or (self.envbin + os.pathsep + os.environ["PATH"]))
        env.pop("FACTORY_TOML", None)
        env.pop("FACTORY_PYTHON", None)
        env.update(extra_env or {})
        argv = ["bash", os.path.join(self.f.kit, "hooks", "drain_inbox", "drain-inbox.sh")]
        argv += (["--python", python_flag] if python_flag else []) + ["--config", self.f.toml, self.D.AGENT]
        r = subprocess.run(argv, input=json.dumps({"session_id": "s1"}), capture_output=True, text=True, env=env,
                           timeout=60)
        return r.returncode, r.stderr

    def test_the_session_s_python3_cannot_read_the_settings_and_with_python_the_mail_is_checked(self):
        code, err = self.run_drain(python_flag=sys.executable)
        self.assertEqual(code, 2, err)
        self.assertIn("UNREAD CORRESPONDENCE", err)

    def test_settings_from_before_v20_6_still_find_a_python_that_can(self):
        code, err = self.run_drain(extra_env={"FACTORY_PYTHON": sys.executable})
        self.assertEqual(code, 2, err)
        self.assertIn("UNREAD CORRESPONDENCE", err)

    def test_no_python_that_can_says_so_and_lets_the_stop_go(self):
        tools = os.path.join(self.sb, "tools")          # bash and the shell's tools, and only the old python3
        os.makedirs(tools)
        for name in ("bash", "dirname", "cat", "mkdir", "touch", "date"):
            found = shutil.which(name)
            if found:
                os.symlink(found, os.path.join(tools, name))
        code, err = self.run_drain(python_flag=self.old, path=self.envbin + os.pathsep + tools)
        if os.access("/usr/bin/python3", os.X_OK):
            self.skipTest("/usr/bin/python3 is a fallback the drain finds by its path")
        self.assertEqual(code, 1, err)
        self.assertIn("mail was not checked", err)


class Factory(unittest.TestCase):
    def test_bin_factory_hands_itself_to_a_python_with_tomllib(self):
        tmp = tempfile.mkdtemp(prefix="factory-py-")
        self.addCleanup(shutil.rmtree, tmp, True)
        _, old = old_python(tmp)
        marker = os.path.join(tmp, "handed")
        good = os.path.join(tmp, "good-python")
        with open(good, "w") as h:
            h.write('#!/bin/sh\ntouch "%s"\nexec "%s" "$@"\n' % (marker, sys.executable))
        os.chmod(good, 0o755)
        r = subprocess.run([old, os.path.join(BIN, "factory"), "help"], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, FACTORY_PYTHON=good), cwd=tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(marker), "run by the Python FACTORY_PYTHON names")
        self.assertIn("factory", r.stdout)


class StartByLane(L.Loop):
    """The start line owed for want of the SessionStart stamp goes in once the lane names the new session."""

    def lanes(self, now, session="s-old", t0=None):
        out = {s: {"state": "idle", "context_tokens": None, "last_call": now, "subs_running": 0} for s in self.up}
        out["builders"].update(session=session, session_t0=NOW - 3600 if t0 is None else t0)
        return out

    def pass_(self, now, lanes, seen=False):
        return self.loop.loop_pass(self.config(), now, send=lambda stem, keys: self.typed.append((stem, keys)),
                                   running=lambda stem: stem in self.up, lanes=lanes,
                                   seen=lambda s, t, b=None: seen)

    def cleared(self):
        self.pass_(NOW, self.lanes(NOW))
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.pass_(NOW + MIN, self.lanes(NOW + MIN))
        self.assertEqual(self.lines(), [], "no stamp: nothing behind /clear")
        self.assertEqual(len(self.clears()), 1)
        self.assertIn("builders", self.loop.read_state(self.config()).get("starts_owed") or {})

    def findings(self):
        import floor
        return [f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "hooks"]

    def test_the_lane_s_new_session_is_the_new_session(self):
        self.cleared()
        self.pass_(NOW + 2 * MIN, self.lanes(NOW + 2 * MIN, session="s-new", t0=NOW + MIN + 5))
        start = self.loop.start_line(self.config(), "builders")
        self.assertEqual(self.lines(), [start])
        self.assertNotIn("builders", self.loop.read_state(self.config()).get("starts_owed") or {})

    def test_the_old_session_on_the_lane_is_not(self):
        self.cleared()
        self.pass_(NOW + 2 * MIN, self.lanes(NOW + 2 * MIN))
        self.assertEqual(self.lines(), [])
        self.pass_(NOW + 3 * MIN, self.lanes(NOW + 3 * MIN, session="s-other", t0=NOW - 60))
        self.assertEqual(self.lines(), [], "a session begun before the clear is not the new one")

    def test_health_names_the_silent_hooks_until_a_stamp_comes(self):
        self.cleared()
        self.pass_(NOW + 2 * MIN, self.lanes(NOW + 2 * MIN, session="s-new", t0=NOW + MIN + 5))
        found = self.findings()
        self.assertEqual(len(found), 1)
        self.assertIn("SessionStart hook", found[0]["what"])
        import floor
        self.assertIn("hooks", floor.RED_FINDINGS)
        self.assertTrue(floor.cause_stands(self.config(), found[0]))
        st = self.loop.read_state(self.config())
        st.setdefault("starts_owed", {})["builders"] = {"at": NOW, "why": "x", "since": NOW, "old": "s-new",
                                                        "cleared": NOW + 2 * MIN}
        self.loop.write_state(self.config(), st)
        self.pass_(NOW + 3 * MIN, self.lanes(NOW + 3 * MIN, session="s-new", t0=NOW + MIN + 5), seen=True)
        self.assertFalse(floor.cause_stands(self.config(), found[0]), "its stamp came: the finding goes")

    def test_a_stamp_after_a_restart_clears_the_finding_without_a_clear(self):
        """Review 1 of #56 (1): the agent restarted on v20.6's settings stamps; Health goes green on the next pass,
        not at its next clear, and the finding names the restart."""
        self.cleared()
        self.pass_(NOW + 2 * MIN, self.lanes(NOW + 2 * MIN, session="s-new", t0=NOW + MIN + 5))
        found = self.findings()
        self.assertEqual(len(found), 1)
        self.assertIn("factory restart builders", found[0]["what"])
        self.assertNotIn("builders", self.loop.read_state(self.config()).get("starts_owed") or {})
        self.pass_(NOW + 6 * MIN, self.lanes(NOW + 6 * MIN, session="s-restarted", t0=NOW + 5 * MIN), seen=True)
        import floor
        self.assertFalse(floor.cause_stands(self.config(), found[0]), "its stamp came: the finding goes")
        self.assertNotIn("builders", self.loop.read_state(self.config()).get("hooks_silent") or {})


if __name__ == "__main__":
    unittest.main()
