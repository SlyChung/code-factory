#!/usr/bin/env python3
"""v18.5 (K4): a refused or waiting session is on Health at once.

  the hook   every type's settings run hooks/permission_record/record.py on PermissionDenied (auto mode's classifier
             refused a tool call), on Notification for a permission prompt (the CLI sends it once the prompt has waited
             about six seconds), and on PostToolUse and Stop (the session moved on: the prompt was answered). A refusal
             is one line in <tools_dir>/watch/permission-refusals.jsonl holding the time, the agent and the tool's name,
             never its input: no path, no command, no content, not the classifier's reason. A prompt is the agent's
             entry in <tools_dir>/watch/at-prompt.json, with its time, until the session moves on. Nothing on stdout:
             the hook never asks for a retry. Exit 0 whatever happens to it: it only records
  the record both files are the owner's: no agent reads them (the read hook's OWNER_FILE)
  Health     one line per agent: the refusals today, the last one's time, and a prompt waiting with since when
  console    and the notice count them

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_permission_stops.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402
import test_v17_9_compactions as C  # noqa: E402

KIT = C.KIT
RECORD = os.path.join(KIT, "hooks", "permission_record", "record.py")
SECRET = "/somewhere/secret-plan.txt"


class TheHook(C.Fixture):
    COMMON = {"session_id": "s-1", "transcript_path": "/somewhere/transcript.jsonl", "cwd": "/somewhere",
              "permission_mode": "auto"}

    def hook(self, stem, payload, config=None):
        r = subprocess.run([sys.executable, RECORD, "--config", config or self.toml, stem],
                           input=payload if isinstance(payload, str) else json.dumps(payload),
                           capture_output=True, text=True, timeout=30, env=dict(os.environ, HOME=self.tmp))
        return r.returncode, r.stdout, r.stderr

    def refused(self, tool="Bash", tool_input=None):
        return dict(self.COMMON, hook_event_name="PermissionDenied", tool_name=tool, tool_use_id="toolu_secret",
                    tool_input=tool_input or {"command": "rm -rf %s" % SECRET}, reason="deletes %s" % SECRET)

    def prompt(self, kind="permission_prompt"):
        return dict(self.COMMON, hook_event_name="Notification", notification_type=kind, title="Permission needed",
                    message="Claude needs your permission to use Bash on %s" % SECRET)

    def refusals(self):
        path = self.P("_tools", "watch", "permission-refusals.jsonl")
        try:
            with open(path) as h:
                text = h.read()
        except FileNotFoundError:
            return [], ""
        return [json.loads(l) for l in text.splitlines() if l.strip()], text

    def waiting(self):
        try:
            with open(self.P("_tools", "watch", "at-prompt.json")) as h:
                return json.load(h)
        except FileNotFoundError:
            return {}

    def test_a_refusal_is_three_fields_and_nothing_else(self):
        stem = self.stem_of("trade")
        before = time.time()
        code, out, err = self.hook(stem, self.refused())
        self.assertEqual((code, out), (0, ""), err)
        lines, text = self.refusals()
        self.assertEqual(len(lines), 1)
        self.assertEqual(set(lines[0]), {"t", "agent", "tool"})
        self.assertEqual((lines[0]["agent"], lines[0]["tool"]), (stem, "Bash"))
        self.assertGreaterEqual(lines[0]["t"], before - 1)
        for secret in ("secret", "/somewhere", "s-1", "toolu", "rm -rf", "deletes"):
            self.assertNotIn(secret, text, "never the tool's input, the reason or an id")

    def test_it_never_asks_for_a_retry(self):
        code, out, err = self.hook(self.stem_of("trade"), self.refused("Write", {"file_path": SECRET, "content": "x"}))
        self.assertEqual((code, out), (0, ""))

    def test_a_prompt_waits_until_the_session_moves_on(self):
        stem = self.stem_of("planner")              # v19.3 (K1): the planner carries the hook where the orchestrator did
        self.assertEqual(self.hook(stem, self.prompt())[:2], (0, ""))
        got = self.waiting()
        self.assertEqual(list(got), [stem])
        self.assertIsInstance(got[stem], (int, float))
        with open(self.P("_tools", "watch", "at-prompt.json")) as h:
            self.assertNotIn("secret", h.read())
        self.assertEqual(self.hook(stem, self.prompt())[:2], (0, ""))
        self.assertEqual(self.waiting()[stem], got[stem], "a second notice keeps the first time")
        other = self.stem_of("trade")
        self.hook(other, self.prompt())
        self.hook(stem, dict(self.COMMON, hook_event_name="PostToolUse", tool_name="Bash", tool_input={},
                             tool_response={}))
        self.assertEqual(list(self.waiting()), [other], "answered: the session ran the tool")
        self.hook(other, dict(self.COMMON, hook_event_name="Stop", stop_hook_active=False))
        self.assertEqual(self.waiting(), {}, "the turn ended")

    def test_a_session_that_starts_or_ends_at_a_prompt_is_cleared(self):
        """The review of #39, item 4: a session killed, restarted or ended while it waits would stay red on Health
        until its next tool call. Its start, of any kind, and its end clear the agent's entry; nobody else's."""
        stem, other = self.stem_of("planner"), self.stem_of("trade")     # v19.3 (K1): the planner, as above
        for source in ("startup", "resume", "clear", "compact"):
            self.hook(stem, self.prompt())
            self.hook(other, self.prompt())
            self.assertEqual(self.hook(stem, dict(self.COMMON, hook_event_name="SessionStart", source=source))[:2],
                             (0, ""))
            self.assertEqual(list(self.waiting()), [other], source)
        self.hook(other, dict(self.COMMON, hook_event_name="SessionEnd", reason="other"))
        self.assertEqual(self.waiting(), {}, "the session ended")

    def test_other_notifications_record_nothing(self):
        stem = self.stem_of("trade")
        for kind in ("idle_prompt", "auth_success", "elicitation_dialog"):
            self.hook(stem, self.prompt(kind))
        self.assertEqual(self.waiting(), {})
        self.assertEqual(self.refusals()[0], [])

    def test_exit_0_and_nothing_written_when_it_cannot(self):
        """v20.6: what stops it (no config, a record it cannot write) is said on stderr with exit 1, never exit 2 and
        never stdout; a payload that is not JSON and an unknown agent are no failure: exit 0."""
        stem = self.stem_of("trade")
        code, out, err = self.hook(stem, self.refused(), config="/no/such/factory.toml")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("record.py:", err)
        self.assertEqual(self.hook(stem, "not json")[:2], (0, ""))
        self.assertEqual(self.hook("nobody", self.refused())[:2], (0, ""), "an unknown agent")
        self.assertEqual(self.refusals()[0], [])
        os.makedirs(self.P("_tools"), exist_ok=True)
        with open(self.P("_tools", "watch"), "w") as h:      # the record's folder is a file: it cannot be written
            h.write("x")
        self.assertEqual(self.hook(stem, self.refused())[:2], (1, ""))
        self.assertEqual(self.hook(stem, self.prompt())[:2], (1, ""))

    def test_every_type_s_settings_carry_it(self):
        self.write_toml(C.WRIGHT)
        import fleetsettings
        for kind in C.TYPES:
            stem = self.stem_of(kind)
            want = fleetsettings.desired(self.config(), stem)["hooks"]
            command = "%s %s/permission_record/record.py --config %s %s" % (       # v20.6: under its own python
                self.config().ops["system_python"], os.path.join(KIT, "hooks"), self.toml, stem)
            with self.subTest(kind=kind):
                for event, matcher in (("PermissionDenied", None), ("Notification", "permission_prompt"),
                                       ("PostToolUse", None), ("Stop", None), ("SessionStart", None),
                                       ("SessionEnd", None)):
                    entries = [e for e in want.get(event, []) if any(h["command"] == command for h in e["hooks"])]
                    self.assertEqual(len(entries), 1, (event, want.get(event)))
                    self.assertEqual(entries[0].get("matcher"), matcher, event)

    def test_an_upgrade_may_name_the_two_events(self):
        import fleetkit
        for event in ("PermissionDenied", "Notification", "SessionStart", "SessionEnd"):
            got = fleetkit.expand(self.config(), {"change": [{
                "check": "settings_hook", "event": event, "path": "{dir}/.claude/settings.json",
                "expect": "permission_record/record.py", "what": "x", "agents": "type:trade"}]})
            self.assertEqual(got[0]["event"], event)


class Health(unittest.TestCase):
    """bin/permstops.health_at: what the collector shows, read from the two records."""

    def setUp(self):
        import tempfile
        import shutil
        sys.path[:0] = [p for p in (T.BIN,) if p not in sys.path]
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.refusals = os.path.join(self.d, "permission-refusals.jsonl")
        self.prompts = os.path.join(self.d, "at-prompt.json")
        self.now = time.mktime((2026, 11, 25, 15, 0, 0, 0, 0, -1))

    def at(self, hh, mm, day=25):
        return time.mktime((2026, 11, day, hh, mm, 0, 0, 0, -1))

    def write(self, refusals=(), prompts=None):
        with open(self.refusals, "w") as h:
            for agent, t, tool in refusals:
                h.write(json.dumps({"t": t, "agent": agent, "tool": tool}) + "\n")
        if prompts is not None:
            with open(self.prompts, "w") as h:
                json.dump(prompts, h)

    def lines(self):
        import permstops
        return permstops.health_at(self.refusals, self.prompts, self.now)

    def test_one_line_per_agent(self):
        self.write([("builders", self.at(9, 5), "Bash"), ("builders", self.at(14, 2), "Bash"),
                    ("builders", self.at(23, 0, day=24), "Bash"), ("keeper", self.at(10, 0), "Write")],
                   {"builders": self.at(14, 5)})
        got = self.lines()
        self.assertEqual([l["agent"] for l in got], ["builders", "keeper"])
        self.assertEqual(got[0]["text"], "builders: 2 permission refusals today, the last at 14:02 · waiting at a "
                                         "permission prompt since 14:05")
        self.assertEqual(got[0]["tone"], "red", "a session that waits is stopped")
        self.assertEqual(got[1]["text"], "keeper: 1 permission refusal today, the last at 10:00")
        self.assertEqual(got[1]["tone"], "amber")

    def test_a_prompt_alone(self):
        self.write([], {"keeper": self.at(14, 59)})
        self.assertEqual([l["text"] for l in self.lines()], ["keeper: waiting at a permission prompt since 14:59"])

    def test_no_refusals_shows_nothing(self):
        self.write([("builders", self.at(23, 0, day=24), "Bash")], {})
        self.assertEqual(self.lines(), [])
        os.remove(self.refusals)
        os.remove(self.prompts)
        self.assertEqual(self.lines(), [], "no record yet")

    def test_the_counts(self):
        import permstops
        self.write([("builders", self.at(9, 5), "Bash"), ("keeper", self.at(10, 0), "Write")],
                   {"builders": self.at(14, 5)})
        self.assertEqual(permstops.counts_at(self.refusals, self.prompts, self.now),
                         {"waiting": 1, "refused": 2, "prompts": {"builders": self.at(14, 5)}})


class ConsoleAndNotice(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        self.ran = []

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def record(self, refused=(), prompts=None):
        watch = self.P("_tools/watch")
        os.makedirs(watch, exist_ok=True)
        with open(os.path.join(watch, "permission-refusals.jsonl"), "a") as h:
            for agent in refused:
                h.write(json.dumps({"t": time.time(), "agent": agent, "tool": "Bash"}) + "\n")
        if prompts is not None:
            with open(os.path.join(watch, "at-prompt.json"), "w") as h:
                json.dump(prompts, h)

    def test_the_console_counts_them(self):
        import fleetconsole
        self.record(["builders", "builders"], {"builders": time.time() - 60})
        st = fleetconsole.State(self.user)
        fleetconsole.poll(self.config(), st)
        text = "\n".join("".join(s for s, _ in l["spans"]) for l in fleetconsole.render_spans(st, 120, 40))
        self.assertIn("1 session waiting at a permission prompt", text)
        self.assertIn("2 permission refusals today", text)

    def test_the_console_says_nothing_without_them(self):
        import fleetconsole
        st = fleetconsole.State(self.user)
        fleetconsole.poll(self.config(), st)
        text = "\n".join("".join(s for s, _ in l["spans"]) for l in fleetconsole.render_spans(st, 120, 40))
        self.assertNotIn("permission", text)

    def notice(self):
        import runnotice
        return runnotice.notice_pass(self.config(), time.time(), run=lambda cmd, line: self.ran.append(line))

    def test_the_notice_counts_them_once_a_prompt(self):
        with open(self.toml, "a") as h:
            h.write('\n[runs]\nnotice_cmd = ["/usr/local/bin/tell-me"]\n')
        self.record(["keeper"], {"builders": time.time() - 60})
        self.notice()
        self.notice()
        self.assertEqual(self.ran, ["permission: 1 session waiting at a prompt, 1 refusal today"])
        self.assertNotIn("builders", self.ran[0], "counts only")
        self.record([], {"builders": time.time() - 30})          # a new prompt: told again
        self.notice()
        self.assertEqual(len(self.ran), 2)


if __name__ == "__main__":
    unittest.main()
