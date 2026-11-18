"""v17.1 (K4): the monitor reads "about a closed task" with the kit's one test (bin/mailclosed.py), as the drain hook and
`factory mail sweep` do.

  Graph    a letter about a closed task (the board says done; the test site's owner is amelia and its work orders job-<n>) is not owed: the waiting graph, the awaiting chips and
           the owner's asks drop it; a letter about an open task, or naming nothing, is owed as before
  Health   each mailbox's outstanding count (the letters at its top) and how many of them are about a closed task,
           "124 · 118 finished", read at each request; the owner's mailbox, issues (its own line), the run queue and the
           broadcast folder are left out
"""
import os
import unittest

from _collector_support import Clock

import health_source as hs  # noqa: E402
import letters_source  # noqa: E402
from test_collector_letters import T0, TZ, letter
from test_collector_letters import Base as LettersBase
from test_health_source import NOON
from test_health_source import Base as HealthBase

TASK = """---
type: task
id: {id}
goal: "[[clock-g1]]"
component: store
rank: 1
state: {state}
replaces: []
orders: [{orders}]
tags: [task]
---

# {id} · A task

## Requirements

- It works. ^{id}-r1
"""


def board(vault):
    tasks = os.path.join(vault, "Board", "Tasks")
    os.makedirs(tasks, exist_ok=True)
    for tid, state, orders in (("clock-t2", "done", "job-7"), ("clock-t3", "open", "job-9")):
        with open(os.path.join(tasks, tid + ".md"), "w") as h:
            h.write(TASK.format(id=tid, state=state, orders=orders))


class Graph(LettersBase):
    def setUp(self):
        super().setUp()
        self.vault = os.path.join(self.tmp, "vault")
        board(self.vault)

    def scan(self, vault=True):
        return letters_source.LettersSource(self.root, TZ, vault=self.vault if vault else None).scan()

    def test_a_letter_about_a_closed_task_is_not_owed(self):
        self.put("vault/2026-10-09-parcels-clock-t2-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.put("vault/2026-10-09-parcels-held.md", letter("parcels", ask="a reply", subject="JOB-7 held"), T0)
        self.put("vault/2026-10-09-parcels-clock-t3-another.md", letter("parcels", ask="a reply: when"), T0)
        self.put("vault/2026-10-09-parcels-no-task.md", letter("parcels", ask="a reply: who"), T0)
        res = self.scan()
        self.assertEqual(res["awaiting"]["parcels"][0]["count"], 2, "the open task's and the one naming nothing")
        self.assertEqual(res["verdicts"]["vault/2026-10-09-parcels-clock-t2-a-question.md"], "closed_task")
        self.assertEqual(res["verdicts"]["vault/2026-10-09-parcels-held.md"], "closed_task")
        self.assertEqual(res["edges"][0]["count"], 2)

    def test_the_owner_s_mailbox_is_still_owed(self):
        # the review of #22, item 5: the sweep never touches the owner's mailbox, and neither does this verdict: a
        # letter there about a done task (a sign-off) still waits on him
        self.put("amelia/2026-10-09-vault-clock-t2-sign-off.md", letter("vault", ask="a decision"), T0)
        res = self.scan()
        self.assertEqual(res["asks"], {"amelia/2026-10-09-vault-clock-t2-sign-off.md": True})
        self.assertEqual(res["verdicts"]["amelia/2026-10-09-vault-clock-t2-sign-off.md"], "owed")

    def test_without_a_vault_nothing_is_closed(self):
        self.put("vault/2026-10-09-parcels-clock-t2-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.assertEqual(self.scan(vault=False)["awaiting"]["parcels"][0]["count"], 1)


class Mailboxes(HealthBase):
    def setUp(self):
        super().setUp()
        board(self.vault)

    def doc(self):
        src = hs.HealthSource(self.root, TZ, clock=Clock(NOON), vault=self.vault)
        src.compute()
        status, doc = src.document()
        self.assertEqual(status, 200)
        return doc["mailboxes"]

    def test_each_mailbox_s_outstanding_count_and_how_many_are_finished(self):
        self.put("builders/2026-10-09-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7, "**From:** orchestrator\n**Asking for:** a fix in your repo\n")
        self.put("builders/2026-10-09-orchestrator-released.md", "**From:** orchestrator\n**Subject:** job-7 released\n**Asking for:** a fix in your repo\n")
        self.put("builders/2026-10-10-orchestrator-clock-t3-code.md", "**From:** orchestrator\n**Asking for:** a fix in your repo\n")
        self.put("builders/handled/2026-10-01-orchestrator-clock-t2-old.md", "**From:** orchestrator\n")
        self.put("vault/2026-10-10-builders-a-question.md", "**From:** builders\n**Asking for:** a reply\n")
        for skipped in ("amelia/2026-10-10-vault-clock-t2-x.md", "issues/2026-10-10-builders-clock-t2-x.md",
                        "runs/2026-10-10-builders-clock-t2-x.md", "everybody/notice.md"):
            self.put(skipped, "**From:** x\n")
        self.assertEqual(self.doc(), [{"mailbox": "builders", "count": 3, "finished": 2},
                                      {"mailbox": "vault", "count": 1, "finished": 0}])

    def test_read_at_each_request(self):
        src = hs.HealthSource(self.root, TZ, clock=Clock(NOON), vault=self.vault)
        src.compute()
        self.put("builders/2026-10-11-orchestrator-clock-t2-late.md", "**From:** orchestrator\n")
        self.assertEqual(src.document()[1]["mailboxes"], [{"mailbox": "builders", "count": 1, "finished": 1}])

    def test_none_waiting(self):
        self.assertEqual(self.doc(), [])


if __name__ == "__main__":
    unittest.main()
