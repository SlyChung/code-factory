#!/usr/bin/env python3
"""v17.3, the watch addendum (claude_code_dev's V17.3-ADDENDUM-WATCH, 2026-11-16): the watcher after its first night.

  A1  the watcher's own letters are never mail (by sender `factory`, and v16.8's `*-stuck-letter-*` from the owner's
      name); a report never goes to the mailbox it is about (the vault's stuck letters go to the owner); at most
      watch.reports_per_day reports a day, then a ceiling record for Health
  A3  an agent with no lane is idle when its session runs: poked on the normal clock; one `nolane` record per agent
  A4  read_log reads the last watch.log_days; older lines move to pokes-<year>-<month>.jsonl once a day, a stuck
      letter's line staying while the letter waits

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


if __name__ == "__main__":
    unittest.main()
