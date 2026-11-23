#!/usr/bin/env python3
"""v17.3, the watch addendum (claude_code_dev's V17.3-ADDENDUM-WATCH, 2026-11-16): the watcher after its first night.

  A1  the watcher's own letters are never mail (by sender `factory`, and v16.8's `*-stuck-letter-*` from the owner's
      name); a report never goes to the mailbox it is about (the vault's stuck letters go to the owner); at most
      watch.reports_per_day reports a day, then a ceiling record for Health
  A3  an agent with no lane is idle when its session runs: poked on the normal clock; one `nolane` record per agent
  A4  read_log reads the last watch.log_days; older lines move to pokes-<year>-<month>.jsonl once a day, a stuck
      letter's line staying while the letter waits
  A2  an agent poked and showing no sign of life (a tool call in its lane, a first read) within watch.answer_minutes is
      silent: none of its letters goes stuck, it is probed every watch.silent_minutes; a session that is down gets one
      `down` line and no stuck record; when the silent are watch.alarm_share of the running sessions and at least two,
      one alarm: a record, a letter to the owner from `factory`, watch.alarm_cmd run once (a list, no shell, 20 s)

    python3 -m unittest discover -s bin/tests -p 'test_fleetwatch_addendum.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch as W  # noqa: E402
from test_fleetwatch import NOW  # noqa: E402

import fleetwatch  # noqa: E402

DAY = 86400.0


class Base(W.Watch):
    def box(self, mailbox):
        folder = os.path.join(self.root, "mail", mailbox)
        return sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []

    def run_pass(self, now, lanes, reads=(), running=None):
        return fleetwatch.mail_pass(self.config(), now, lanes=lanes, poke=lambda s, line: self.poked.append((s, line)),
                                    running=running or (lambda s: True), gate_shut=lambda: False, reads=set(reads))


class OwnLetters(Base):
    """A1: the watcher's letters are never mail, and a report never goes to the mailbox it is about."""

    def test_two_hundred_passes_over_one_unread_vault_letter_give_one_report_in_the_owner_s_mailbox(self):
        # the night's loop: one letter to the vault that the vault never reads, though it answers each poke with a tool
        # call elsewhere (so it is not silent); every pass two minutes apart, for over six hours
        self.letter("keeper", "a-spec-point", 10, sender="builders")
        last = None
        for i in range(200):
            now = NOW + i * 120
            call = last + 60 if last is not None else now - 3600     # a tool call a minute after each poke
            n = len(self.poked)
            self.run_pass(now, {"keeper": {"last_call": min(call, now), "state": "idle"}})
            if len(self.poked) > n:
                last = now
        self.assertEqual(self.box("keeper"), ["2026-11-13-builders-a-spec-point.md"], "nothing written into the vault's box")
        owner = self.box("owner")
        self.assertEqual(len(owner), 1, owner)
        with open(os.path.join(self.root, "mail", "owner", owner[0])) as h:
            text = h.read()
        self.assertIn("**From:** factory", text)
        self.assertIn("2026-11-13-builders-a-spec-point.md", text)
        self.assertEqual([e["to"] for e in self.log() if e["kind"] == "report"], ["owner"])

    def test_waiting_never_returns_a_letter_the_watcher_wrote(self):
        mine = self.letter("keeper", "stuck-letters", 60, sender="factory", ask="a reply")
        old = self.letter("keeper", "stuck-letter-builders-2026-11-13-x", 60, sender="owner", ask="a reply")
        real = self.letter("keeper", "a-spec-point", 60, sender="builders")
        got = [n for n, _ in fleetwatch.waiting(self.config(), "keeper")]
        self.assertEqual(got, [real])
        self.assertNotIn(mine, got)
        self.assertNotIn(old, got)

    def test_a_stuck_letter_elsewhere_goes_to_the_vault_and_a_vault_one_to_the_owner(self):
        newly = [("builders", "2026-11-13-orchestrator-a.md", NOW - 3600, 3),
                 ("keeper", "2026-11-13-builders-b.md", NOW - 3600, 3)]
        fleetwatch.report_stuck(self.config(), newly, NOW)
        vault, owner = self.box("keeper"), self.box("owner")
        self.assertEqual((len(vault), len(owner)), (1, 1))
        with open(os.path.join(self.root, "mail", "keeper", vault[0])) as h:
            text = h.read()
        self.assertIn("orchestrator-a.md", text)
        self.assertNotIn("builders-b.md", text, "the vault's own stuck letter is never reported to the vault")
        with open(os.path.join(self.root, "mail", "owner", owner[0])) as h:
            self.assertIn("builders-b.md", h.read())

    def test_the_ceiling_the_seventh_report_of_a_day_is_not_written(self):
        for i in range(7):
            fleetwatch.report_stuck(self.config(), [("builders", "2026-11-13-orchestrator-%d.md" % i, NOW - 3600, 3)],
                                    NOW + i * 60)
        self.assertEqual(len(self.box("keeper")), 6)
        self.assertEqual([e["kind"] for e in self.log()], ["report"] * 6 + ["ceiling"])
        self.assertEqual(self.log()[-1]["limit"], 6)
        fleetwatch.report_stuck(self.config(), [("builders", "2026-11-13-orchestrator-9.md", NOW - 3600, 3)],
                                NOW + DAY)
        self.assertEqual(len(self.box("keeper")), 7, "a new day, a new allowance")

    def test_the_settings_and_their_defaults(self):
        w = self.config().watch
        self.assertEqual((w["reports_per_day"], w["answer_minutes"], w["silent_minutes"], w["alarm_share"],
                          w["alarm_cmd"], w["log_days"]), (6, 10, 30, 0.5, None, 14))
        import factory_config
        for extra in ("[watch]\nreports_per_day = -1\n", "[watch]\nalarm_share = 0\n", "[watch]\nalarm_cmd = \"x y\"\n",
                      "[watch]\nalarm_cmd = []\n", "[watch]\nlog_days = 0\n", "[watch]\nanswer_minutes = 0\n"):
            with self.subTest(extra=extra):
                self.write_config("\n" + extra)
                with self.assertRaises(factory_config.ConfigError):
                    self.config()
        self.write_config('\n[watch]\nalarm_cmd = ["/usr/local/bin/notify", "--to", "phone"]\n')
        self.assertEqual(self.config().watch["alarm_cmd"], ["/usr/local/bin/notify", "--to", "phone"])


class NoLane(Base):
    """A3: no lane in the monitor's history is not busy."""

    def test_an_agent_with_no_lane_and_a_waiting_letter_is_poked(self):
        self.letter("builders", "clock-t4-tests-ready", 10)
        out = self.run_pass(NOW, {})
        self.assertEqual(self.poked, [("builders", "1 unread letter: clock-t4-tests-ready")], out)

    def test_not_when_its_session_is_down(self):
        self.letter("builders", "clock-t4-tests-ready", 10)
        self.run_pass(NOW, {}, running=lambda s: False)
        self.assertEqual(self.poked, [])

    def test_one_nolane_record_per_agent_not_one_per_pass(self):
        lanes = {"keeper": self.lane(), "orchestrator": self.lane(), "readers": self.lane(), "inspector": self.lane()}
        for i in range(5):
            self.run_pass(NOW + i * 120, lanes)
        self.assertEqual([(e["kind"], e["agent"]) for e in self.log(every=True) if e["kind"] in ("nolane", "lane")],
                         [("nolane", "builders")])
        lanes["builders"] = self.lane()
        self.run_pass(NOW + 900, lanes)
        self.assertEqual([(e["kind"], e["agent"]) for e in self.log(every=True) if e["kind"] in ("nolane", "lane")],
                         [("nolane", "builders"), ("lane", "builders")], "its lane appearing clears it, once")


class SmallLog(Base):
    """A4: the log read is the last watch.log_days; older lines are archived by month, once a day."""

    def write_log(self, entries):
        path = os.path.join(self.root, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            for e in entries:
                h.write(json.dumps(e) + "\n")

    def test_a_thirty_day_log_is_read_to_fourteen_days_and_the_rest_archived(self):
        entries = [{"kind": "poke", "agent": "builders", "letter": "x%d.md" % d, "t": NOW - d * DAY} for d in range(30)]
        self.write_log(entries)
        got = fleetwatch.read_log(self.config(), NOW)
        self.assertEqual(sorted(e["letter"] for e in got), sorted("x%d.md" % d for d in range(14)))
        fleetwatch.archive_log(self.config(), NOW)
        folder = os.path.join(self.root, "_tools", "watch")
        archived = []
        for name in sorted(os.listdir(folder)):
            if name.startswith("pokes-") and name.endswith(".jsonl"):
                self.assertRegex(name, r"^pokes-\d{4}-\d\d\.jsonl$")
                with open(os.path.join(folder, name)) as h:
                    archived += [json.loads(line)["letter"] for line in h]
        self.assertEqual(sorted(archived), sorted("x%d.md" % d for d in range(14, 30)), "nothing deleted")
        with open(os.path.join(folder, "pokes.jsonl")) as h:
            self.assertEqual(len(h.readlines()), 14)
        size = os.path.getsize(os.path.join(folder, "pokes.jsonl"))
        fleetwatch.archive_log(self.config(), NOW + 3600)
        self.assertEqual(os.path.getsize(os.path.join(folder, "pokes.jsonl")), size, "once a day")

    def test_a_letter_stuck_twenty_days_ago_is_not_reported_again(self):
        name = self.letter("builders", "clock-t4-tests-ready", 20 * 24 * 60)
        self.started(NOW - 30 * DAY)
        self.write_log([{"kind": "poke", "agent": "builders", "letter": name, "t": NOW - 20 * DAY - 600 * i}
                        for i in range(3)] +
                       [{"kind": "stuck", "agent": "builders", "letter": name, "t": NOW - 20 * DAY, "pokes": 3,
                         "since": NOW - 21 * DAY}])
        for i in range(3):
            self.run_pass(NOW + i * DAY, {"builders": self.lane()})
        self.assertEqual(self.poked, [])
        self.assertEqual(self.box("keeper"), [], "no report")
        self.assertEqual([e["kind"] for e in self.log()].count("stuck"), 1)


NINE = "".join('\n[agents.t%d]\ntype = "trade"\ndir = "t%d"\n' % (i, i) for i in range(1, 5))


class Silent(Base):
    """A2 (1-3): an agent that doesn't answer."""

    def setUp(self):
        super().setUp()
        self.standing()           # v18.2 (K7): these probe a standing orchestrator, as before

    def reads_at(self, agent, letter, t):
        import time as _t
        path = os.path.join(self.root, "_tools", "watch", "reads.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as h:
            h.write(json.dumps({"agent": agent, "letter": letter,
                                "first_read": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(t))}) + "\n")

    def kinds(self, *wanted):
        return [(e["kind"], e.get("agent")) for e in self.log(every=True) if e["kind"] in wanted]

    def test_a_poke_with_no_sign_of_life_makes_the_agent_silent_and_a_tool_call_clears_it(self):
        self.letter("builders", "clock-t4-tests-ready", 10)
        dead = {"builders": {"last_call": NOW - 3600, "state": "idle"}}
        self.run_pass(NOW, dead)
        self.run_pass(NOW + 540, dead)
        self.assertEqual(self.kinds("silent"), [], "nine minutes: not yet")
        self.run_pass(NOW + 600, dead)
        silent = [e for e in self.log(every=True) if e["kind"] == "silent"]
        self.assertEqual([(e["agent"], e["since"]) for e in silent], [("builders", NOW)], "since the poke unanswered")
        self.run_pass(NOW + 720, {"builders": {"last_call": NOW + 700, "state": "idle"}})
        self.assertEqual(self.kinds("silent", "answered"), [("silent", "builders"), ("answered", "builders")])

    def test_a_first_read_clears_it_too(self):
        name = self.letter("builders", "clock-t4-tests-ready", 10)
        self.letter("builders", "clock-t5-more", 10)
        self.run_pass(NOW, {})
        self.run_pass(NOW + 600, {})
        self.assertEqual(self.kinds("silent"), [("silent", "builders")])
        self.reads_at("builders", name, NOW + 650)
        self.run_pass(NOW + 720, {})
        self.assertEqual(self.kinds("silent", "answered"), [("silent", "builders"), ("answered", "builders")])

    def test_a_silent_agent_s_letters_never_go_stuck_and_it_is_probed_on_its_own_clock(self):
        self.letter("builders", "clock-t4-tests-ready", 10)
        dead = {"builders": {"last_call": NOW - 3600, "state": "idle"}}
        for i in range(60):                                       # two hours of passes
            self.run_pass(NOW + i * 120, dead)
        self.assertEqual([e for e in self.log() if e["kind"] == "stuck"], [])
        self.assertEqual(self.box("keeper"), [], "nothing reported")
        probes = [e["t"] - NOW for e in self.log(every=True) if e["kind"] == "probe"]
        self.assertEqual(probes, [1800 + 600, 3600 + 600, 5400 + 600], "every 30 minutes from going silent")
        pokes = [e["t"] - NOW for e in self.log() if e["kind"] == "poke"]
        self.assertEqual(pokes, [0, 360], "the normal clock only until it is silent")

    def test_a_session_that_is_down_gives_one_line_and_no_stuck_record(self):
        self.letter("builders", "clock-t4-tests-ready", 10)
        for i in range(20):
            self.run_pass(NOW + i * 360, {"builders": self.lane()}, running=lambda s: s != "builders")
        self.assertEqual(self.poked, [])
        self.assertEqual([e for e in self.log() if e["kind"] == "stuck"], [])
        self.assertEqual(self.kinds("down", "up"), [("down", "builders")])
        self.run_pass(NOW + 9000, {"builders": self.lane()})
        self.assertEqual(self.kinds("down", "up"), [("down", "builders"), ("up", "builders")])

    def test_the_fresh_and_open_passes_leave_a_silent_agent_alone(self):
        self.letter("orchestrator", "clock-t4-a-question", 10, sender="keeper")
        dead = {"orchestrator": {"last_call": NOW - 3600, "state": "idle", "context_tokens": 500000, "subs_running": 0}}
        self.run_pass(NOW, dead)
        self.run_pass(NOW + 600, dead)
        self.assertEqual(fleetwatch.silent_agents(self.config(), NOW + 660), {"orchestrator": NOW})
        self.task("clock-t45", minutes_old=60)
        self.poked.clear()
        got = fleetwatch.open_pass(self.config(), NOW + 660, lanes=dead, poke=lambda s, l: self.poked.append((s, l)),
                                   running=lambda s: True, gate_shut=lambda: False)
        self.assertEqual((self.poked, got), ([], [("orchestrator", "not: silent, waiting for it to answer a probe")]))


class Alarm(Base):
    """A2 (5): the fleet alarm, once per incident."""

    def setUp(self):
        super().setUp()
        self.write_config(NINE + '\n[watch]\nalarm_cmd = ["notify", "--to", "phone"]\n')
        self.calls = []
        self.silent_ones = self.with_mail = ["builders", "readers", "t1", "t2", "t3"]
        for stem in self.with_mail:
            os.makedirs(os.path.join(self.root, "mail", stem), exist_ok=True)
            self.letter(stem, "clock-t4-for-%s" % stem, 10)

    def lanes(self, answering=()):
        # The review of #24 (item 1) changed this: the four without mail work through every pass (a call 30 s before
        # it), so the roll call asks none of them and the alarm is judged at once, over the five silent of nine
        out = {s: {"last_call": self.now - 30, "state": "working"} for s in ("keeper", "orchestrator", "inspector", "t4")}
        for s in self.with_mail:
            out[s] = {"last_call": (self.now - 30) if s in answering else NOW - 3600, "state": "idle"}
        return out

    def run_at(self, now, answering=()):
        self.now = now
        return fleetwatch.mail_pass(self.config(), now, lanes=self.lanes(answering), poke=lambda s, l: self.poked.append((s, l)),
                                    running=lambda s: True, gate_shut=lambda: False, reads=set(),
                                    alarm_run=lambda argv, **kw: self.calls.append((argv, kw)) or ALARM_OK,
                                    auth_check=lambda: None)

    def alarms(self):
        return [e for e in self.log(every=True) if e["kind"] == "alarm"]

    def test_five_of_nine_silent_give_one_alarm_one_letter_one_command_over_two_hundred_passes(self):
        for i in range(206):
            self.run_at(NOW + i * 120)
        self.assertEqual(len(self.alarms()), 1)
        a = self.alarms()[0]
        self.assertEqual((a["silent"], a["running"]), (5, 9))
        line = "5 of 9 sessions have not answered since %s. Check the login, the network and the machine." % (
            fleetwatch.clock_text(self.config(), NOW))
        self.assertEqual(a["line"], line)
        self.assertEqual(len(self.calls), 1)
        argv, kw = self.calls[0]
        self.assertEqual(argv, ["notify", "--to", "phone", line])
        self.assertEqual((kw.get("shell", False), kw.get("timeout")), (False, 20))
        letters = [n for n in self.box("owner") if "-factory-" in n]
        self.assertEqual(len(letters), 1, letters)
        with open(os.path.join(self.root, "mail", "owner", letters[0])) as h:
            text = h.read()
        self.assertIn("**From:** factory", text)
        for stem in self.silent_ones:
            self.assertIn(stem, text)
        for text_ in (line, text):
            self.assertNotIn(".md", text_, "no letter's name in the alarm")
            self.assertNotIn("clock-t4", text_)

    def test_one_silent_of_nine_gives_no_alarm(self):
        self.silent_ones = ["builders"]
        for i in range(20):
            self.run_at(NOW + i * 120, answering=("readers", "t1", "t2", "t3"))
        self.assertEqual(self.alarms(), [])
        self.assertEqual(self.calls, [])

    def test_the_alarm_clears_and_a_second_incident_raises_a_second(self):
        for i in range(10):
            self.run_at(NOW + i * 120)
        self.assertEqual(len(self.alarms()), 1)
        self.run_at(NOW + 1300, answering=self.silent_ones)
        clears = [e for e in self.log(every=True) if e["kind"] == "alarm_clear"]
        self.assertEqual([(e["since"], e["lasted"]) for e in clears], [(NOW, 1300)])
        for i in range(1, 12):
            self.run_at(NOW + 1300 + i * 120)
        self.assertEqual(len(self.alarms()), 2)
        self.assertEqual(len(self.calls), 2)


ALARM_OK = None


class AlarmCommand(Base):
    """A2 (5): watch.alarm_cmd, run as a list, no shell, 20 s, its failure a line, nothing when unset."""

    def script(self, body):
        path = os.path.join(self.root, "notify.py")
        with open(path, "w") as h:
            h.write("#!%s\n%s" % (sys.executable, body))
        os.chmod(path, 0o755)
        return path

    def test_the_argument_list_and_no_shell(self):
        out = os.path.join(self.root, "argv.json")
        cmd = [self.script("import json, sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n" % out), "--to", "$HOME;x"]
        self.assertIsNone(fleetwatch.run_alarm_cmd(cmd, "5 of 9 sessions ..."))
        with open(out) as h:
            self.assertEqual(json.load(h), ["--to", "$HOME;x", "5 of 9 sessions ..."], "verbatim: no shell expanded it")

    def test_a_failure_and_a_timeout_are_lines(self):
        self.assertEqual(fleetwatch.run_alarm_cmd([self.script("import sys\nsys.exit(3)\n")], "x"), "exit 3")
        self.assertEqual(fleetwatch.run_alarm_cmd(["/nonexistent/notify"], "x"), "cannot run: FileNotFoundError")
        old = fleetwatch.ALARM_TIMEOUT
        fleetwatch.ALARM_TIMEOUT = 1
        try:
            self.assertEqual(fleetwatch.run_alarm_cmd([self.script("import time\ntime.sleep(5)\n")], "x"), "timed out after 1 s")
        finally:
            fleetwatch.ALARM_TIMEOUT = old

    def test_the_failure_is_recorded_once_and_not_retried(self):
        self.write_config(NINE + '\n[watch]\nalarm_cmd = ["notify"]\n')
        calls = []
        for stem in ("builders", "readers", "t1", "t2", "t3"):
            os.makedirs(os.path.join(self.root, "mail", stem), exist_ok=True)
            self.letter(stem, "clock-t4-x", 10)
        for i in range(30):
            fleetwatch.mail_pass(self.config(), NOW + i * 120, lanes={}, poke=lambda s, l: None, running=lambda s: True,
                                 gate_shut=lambda: False, reads=set(), alarm_run=lambda argv, **kw: calls.append(argv) or "exit 3",
                                 auth_check=lambda: None)
        self.assertEqual(len(calls), 1)
        self.assertEqual([(e["ok"], e["error"]) for e in self.log(every=True) if e["kind"] == "alarm_cmd"], [(False, "exit 3")])

    def test_nothing_runs_when_unset(self):
        calls = []
        for stem in ("builders", "readers", "keeper"):
            self.letter(stem, "clock-t4-x", 10, sender="orchestrator")
        for i in range(16):         # the review of #24 (item 1): judged answer_minutes after the roll call of the other two
            fleetwatch.mail_pass(self.config(), NOW + i * 120, lanes={}, poke=lambda s, l: None, running=lambda s: True,
                                 gate_shut=lambda: False, reads=set(), alarm_run=lambda argv, **kw: calls.append(argv),
                                 auth_check=lambda: None)
        self.assertEqual(len([e for e in self.log(every=True) if e["kind"] == "alarm"]), 1, "3 of 5 silent, the roll call unanswered: the alarm")
        self.assertEqual(calls, [])


class Cause(Base):
    """A2 (6): `claude auth status` (documented: exit 0 logged in, 1 not, JSON with authMethod) names "logged out"; any
    other answer, or none, names nothing."""

    def test_the_documented_answer_only(self):
        class R:
            def __init__(self, code, out):
                self.returncode, self.stdout = code, out
        cases = [(R(1, '{"authMethod": "none"}'), "logged out"), (R(0, '{"authMethod": "claude.ai"}'), None),
                 (R(1, "error: unknown command 'auth'"), None), (R(2, '{"authMethod": "none"}'), None)]
        for r, want in cases:
            with self.subTest(code=r.returncode, out=r.stdout):
                self.assertEqual(fleetwatch.auth_status(run=lambda *a, **k: r, which=lambda n: "/x/claude"), want)
        self.assertIsNone(fleetwatch.auth_status(which=lambda n: None), "no CLI on the path")

        def boom(*a, **k):
            raise OSError("x")
        self.assertIsNone(fleetwatch.auth_status(run=boom, which=lambda n: "/x/claude"))


class Heartbeat(Base):
    """A2 (7): each turn of the loop writes watch/last-pass.json {t, every}, for Health's watcher-down line."""

    def test_written_each_turn(self):
        fleetwatch.beat(self.config(), NOW, 60)
        with open(os.path.join(self.root, "_tools", "watch", "last-pass.json")) as h:
            self.assertEqual(json.load(h), {"t": NOW, "every": 60})


if __name__ == "__main__":
    unittest.main()
