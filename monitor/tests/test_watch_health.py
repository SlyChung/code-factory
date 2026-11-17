"""v17.3, the watch addendum: Health reads the watcher's own lines in <tools_dir>/watch/pokes.jsonl into one `watch`
block, read at each request, names and times only:

  A1  ceiling  {limit, at} when a report was held back today (the factory's day) by watch.reports_per_day; else None
  A3  nolane   the agents whose last record is `nolane` (no activity record, their session running), each once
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
        self.assertEqual(self.doc(), {"ceiling": None, "nolane": []})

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


if __name__ == "__main__":
    unittest.main()
