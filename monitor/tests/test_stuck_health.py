"""v16.8 (K1): a letter the watcher marked stuck (after watch.mail_pokes unanswered pokes; a {kind: stuck} line in
<tools_dir>/watch/pokes.jsonl) shows on Health while it is still waiting in its agent's mailbox: {agent, letter, pokes,
since}, read at each request. The page shows it in red (health.test.js). Answered (moved to handled/) it leaves the list.
"""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON


class Stuck(Base):
    def setUp(self):
        super().setUp()
        self.pokes = os.path.join(self.tmp, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(self.pokes))
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.pokes = self.pokes
        site.outside = [("millwright", "millwright", "issues")]
        factory_site.use(site)

    def stuck(self, agent, letter, since):
        with open(self.pokes, "a") as h:
            h.write(json.dumps({"kind": "poke", "agent": agent, "letter": letter, "t": since + 300}) + "\n")
            h.write(json.dumps({"kind": "stuck", "agent": agent, "letter": letter, "t": since + 1800, "pokes": 3,
                                "since": since}) + "\n")

    def doc(self):
        src = self.source()
        src.compute()
        return src.document()[1]["stuck"]

    def test_a_stuck_letter_still_waiting_shows(self):
        self.put("vault/2026-10-12-orchestrator-a-question.md")
        self.put("issues/2026-10-11-builders-the-hook.md")
        self.stuck("vault", "2026-10-12-orchestrator-a-question.md", NOON - 7200)
        self.stuck("millwright", "2026-10-11-builders-the-hook.md", NOON - 86400)
        got = self.doc()
        self.assertEqual([(s["agent"], s["letter"], s["pokes"]) for s in got],
                         [("millwright", "2026-10-11-builders-the-hook.md", 3),
                          ("vault", "2026-10-12-orchestrator-a-question.md", 3)], "oldest first; issues is the millwright's")
        self.assertEqual(got[1]["since"], "2026-10-12T10:00:00-04:00")

    def test_an_answered_letter_leaves_the_list(self):
        self.put("vault/handled/2026-10-12-orchestrator-a-question.md")
        self.stuck("vault", "2026-10-12-orchestrator-a-question.md", NOON - 7200)
        self.assertEqual(self.doc(), [])

    def test_no_record_no_list(self):
        self.assertEqual(self.doc(), [])


if __name__ == "__main__":
    unittest.main()
