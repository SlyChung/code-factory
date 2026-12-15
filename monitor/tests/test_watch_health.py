"""v17.3, the watch addendum: Health reads the watcher's own lines in <tools_dir>/watch/pokes.jsonl into one `watch`
block, read at each request, names and times only:

  A1  ceiling  {limit, at} when a report was held back today (the factory's day) by watch.reports_per_day; else None
  A3  nolane   the agents whose last record is `nolane` (no activity record, their session running), each once
  A2  silent   [{agent, since}] silent now (session up); down: the agents whose session is down with mail waiting;
      alarm    the open alarm {line, since, cause}; cleared: the last one closed in the past day {since, lasted};
      alarm_cmd the latest incident's failed command {error, at}; watcher: {last, every, late} from last-pass.json,
               late when no pass for three times its interval; the snapshot carries the open alarm for the banner
"""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON


class Watch(Base):
    def setUp(self):
        super().setUp()
        self.pokes = os.path.join(self.tmp, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(self.pokes))
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.pokes = self.pokes
        factory_site.use(site)

    def line(self, **e):
        with open(self.pokes, "a") as h:
            h.write(json.dumps(e) + "\n")

    def doc(self):
        src = self.source()
        src.compute()
        return src.document()[1]["watch"]

    def test_nothing_to_say(self):
        self.assertEqual(self.doc(), {"ceiling": None, "nolane": [], "silent": [], "down": [], "alarm": None,
                                      "cleared": None, "alarm_cmd": None, "watcher": None,
                                      "fresh_cancelled": [],    # v17.8 (K2) added fresh_cancelled
                                      "clock_faults": []})      # the first-day faults brief (K7)

    def test_the_ceiling_reached_today(self):
        self.line(kind="report", to="vault", t=NOON - 3600, n=1)
        self.line(kind="ceiling", t=NOON - 1800, limit=6, n=2, to="vault")
        self.line(kind="ceiling", t=NOON - 600, limit=6, n=1, to="owner")
        self.assertEqual(self.doc()["ceiling"], {"limit": 6, "at": "2026-10-12T11:50:00-04:00"})

    def test_yesterday_s_ceiling_is_not_today_s(self):
        self.line(kind="ceiling", t=NOON - 86400, limit=6, n=2, to="vault")
        self.assertIsNone(self.doc()["ceiling"])

    def test_no_activity_record_once_per_agent_until_it_has_one(self):
        self.line(kind="nolane", agent="inspector", t=NOON - 7200)
        self.line(kind="nolane", agent="builders", t=NOON - 7000)
        self.line(kind="nolane", agent="inspector", t=NOON - 3600)
        self.line(kind="lane", agent="builders", t=NOON - 600)
        self.assertEqual(self.doc()["nolane"], ["inspector"])


    def test_silent_and_down(self):
        self.line(kind="silent", agent="builders", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="silent", agent="readers", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="answered", agent="readers", since=NOON - 3600, t=NOON - 600)
        self.line(kind="down", agent="store", t=NOON - 600)
        self.line(kind="down", agent="keeper", t=NOON - 900)
        self.line(kind="up", agent="keeper", t=NOON - 300)
        doc = self.doc()
        self.assertEqual(doc["silent"], [{"agent": "builders", "since": "2026-10-12T11:00:00-04:00"}])
        self.assertEqual(doc["down"], ["store"])

    def test_a_silence_stamped_later_than_now_is_a_clock_fault_not_a_time(self):
        """The first-day faults brief (K7): a "since" later than now is never shown as one; Health names the fault."""
        self.line(kind="silent", agent="builders", since=NOON + 5400, t=NOON - 60)
        self.line(kind="silent", agent="readers", since=NOON - 3600, t=NOON - 60)
        self.line(kind="clock_fault", agent="store", since=NOON + 7200, t=NOON - 30)
        doc = self.doc()
        self.assertEqual(doc["silent"], [{"agent": "readers", "since": "2026-10-12T11:00:00-04:00"}])
        self.assertEqual(doc["clock_faults"], [{"agent": "builders", "stamp": "2026-10-12T13:30:00-04:00"},
                                               {"agent": "store", "stamp": "2026-10-12T14:00:00-04:00"}])

    def test_a_clock_fault_goes_once_the_agent_answers_or_a_true_silence_follows(self):
        self.line(kind="clock_fault", agent="store", since=NOON + 7200, t=NOON - 600)
        self.line(kind="answered", agent="store", since=NOON + 7200, t=NOON - 500)
        self.line(kind="clock_fault", agent="builders", since=NOON + 7200, t=NOON - 600)
        self.line(kind="silent", agent="builders", since=NOON - 300, t=NOON - 60)
        doc = self.doc()
        self.assertEqual(doc["clock_faults"], [])
        self.assertEqual(doc["silent"], [{"agent": "builders", "since": "2026-10-12T11:55:00-04:00"}])

    def test_the_open_alarm_and_its_failed_command(self):
        line = "5 of 9 sessions have not answered since 11:00. Check the login, the network and the machine."
        self.line(kind="alarm", t=NOON - 2400, since=NOON - 3600, silent=5, running=9, agents=["builders"], line=line,
                  cause=None)
        self.line(kind="alarm_cmd", t=NOON - 2400, ok=False, error="exit 3")
        doc = self.doc()
        self.assertEqual(doc["alarm"], {"line": line, "since": "2026-10-12T11:00:00-04:00", "cause": None})
        self.assertEqual(doc["alarm_cmd"], {"error": "exit 3", "at": "2026-10-12T11:20:00-04:00"})
        self.assertIsNone(doc["cleared"])

    def test_a_cleared_alarm_says_how_long_it_lasted(self):
        self.line(kind="alarm", t=NOON - 7000, since=NOON - 7200, silent=2, running=3, agents=[], line="x", cause=None)
        self.line(kind="alarm_cmd", t=NOON - 7000, ok=True, error=None)
        self.line(kind="alarm_clear", t=NOON - 600, since=NOON - 7200, lasted=6600)
        doc = self.doc()
        self.assertIsNone(doc["alarm"])
        self.assertIsNone(doc["alarm_cmd"], "it ran")
        self.assertEqual(doc["cleared"], {"since": "2026-10-12T10:00:00-04:00", "lasted": 6600})

    def test_the_watcher_s_last_pass(self):
        beat = os.path.join(os.path.dirname(self.pokes), "last-pass.json")
        with open(beat, "w") as h:
            json.dump({"t": NOON - 120, "every": 60}, h)
        self.assertEqual(self.doc()["watcher"], {"last": "2026-10-12T11:58:00-04:00", "every": 60, "late": False})
        with open(beat, "w") as h:
            json.dump({"t": NOON - 200, "every": 60}, h)
        self.assertTrue(self.doc()["watcher"]["late"], "no pass for over three intervals")

    def test_the_snapshot_s_banner_is_the_open_alarm(self):
        src = self.source()
        self.assertIsNone(src.alarm_now())
        self.line(kind="alarm", t=NOON - 2400, since=NOON - 3600, silent=5, running=9, agents=[], line="5 of 9 ...",
                  cause="logged out")
        self.assertEqual(src.alarm_now(), {"line": "5 of 9 ...", "since": "2026-10-12T11:00:00-04:00", "cause": "logged out"})


if __name__ == "__main__":
    unittest.main()
