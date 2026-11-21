"""v17.8 (K2, item 7): a missing note cancels the fresh pass's restart; three cancelled for one agent in a day is one
line on Health. The fresh pass's record, <tools_dir>/watch/fresh.jsonl, beside the watcher's pokes.jsonl."""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON


class CancelledRestarts(Base):
    def setUp(self):
        super().setUp()
        self.pokes = os.path.join(self.tmp, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(self.pokes))
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.pokes = self.pokes
        factory_site.use(site)

    def doc(self):
        src = self.source()
        src.compute()
        return src.document()[1]["watch"]

    def fresh(self, agent, outcome, t):
        path = os.path.join(os.path.dirname(self.pokes), "fresh.jsonl")
        with open(path, "a") as h:
            h.write(json.dumps({"agent": agent, "type": "vault", "t": t, "context_before": 130000, "note_words": 0,
                                "outcome": outcome}) + "\n")

    def test_three_cancelled_today_is_a_line(self):
        for k in range(3):
            self.fresh("keeper", "timed out: no handoff note" if k else "cancelled: a letter arrived", NOON - 3600 * (k + 1))
        self.fresh("keeper", "restarted", NOON - 600)
        self.fresh("orchestrator", "cancelled: a letter arrived", NOON - 600)
        self.assertEqual(self.doc()["fresh_cancelled"], [{"agent": "keeper", "count": 3}])

    def test_two_or_yesterday_s_are_not(self):
        self.fresh("keeper", "timed out: no handoff note", NOON - 600)
        self.fresh("keeper", "timed out: no handoff note", NOON - 1200)
        for k in range(3):
            self.fresh("orchestrator", "timed out: no handoff note", NOON - 86400 - k * 60)
        self.assertEqual(self.doc()["fresh_cancelled"], [])


if __name__ == "__main__":
    unittest.main()
