"""v15.1: the Efficiency source on a board shaped like a real one. On v15 the collector crashed on every poll
(`spans.sort()` compared an open span's end, None, with a float) because a real board has spans that start together:

  Board     the vault claims three tasks in one commit: the orchestrator's three spans share their start; one task is
            still claimed (its span open), two were proposed done at different times
  Letters   two work packages to one trade stamped the same minute: the trade's two spans share their start, both open
  Result    read() returns, the spans in a fixed order (an open one last), the orchestrator's tokens land on its tasks,
            and GET /api/efficiency answers 200
  Sort      a span whose start is unknown is dropped and counted, never guessed
"""
import os
import shutil
import tempfile
import unittest

from _collector_support import Http, Tree
from test_collector_history import iso
from test_efficiency_records import DAY, T0, TASK, UTC, day, git

import efficiency_records as R
import efficiency_source as ES
import history_store as H
import names  # noqa: E402  (hooks/, on the path from the collector)

ROSTER = {"vault": "vault", "orchestrator": "orchestrator", "inspector": "inspector", "builders": "trade"}
TASKS = ("p1-t1-builders", "p1-t2-builders", "p1-t3-builders")


class RealBoard(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="eff-real-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.vault, self.mail = self.P("vault"), self.P("mail")
        os.makedirs(self.vault)
        git(self.vault, "init", "-q")
        states = dict.fromkeys(TASKS, "open")
        for n, change in ((0, {}), (1, dict.fromkeys(TASKS, "claimed")),          # one commit claims all three
                          (2, {"p1-t1-builders": "proposed done"}), (3, {"p1-t2-builders": "proposed done"})):
            states.update(change)
            for tid, st in states.items():
                self.write("vault/Board/Tasks/%s.md" % tid, TASK.format(kind="task", id=tid, component="store", state=st))
            git(self.vault, "add", "-A")
            git(self.vault, "commit", "-q", "-m", "board", when=T0 + n * DAY)
        same = T0 + DAY + 10 * 3600                                                 # two letters, one minute
        for tid in ("p1-t1-builders", "p1-t2-builders"):
            self.write("mail/builders/%s-orchestrator-%s-work-order.md" % (day(1), names.short(tid)),
                       "**From:** orchestrator\n**To:** builders\n**Asking for:** a work package: the tests stage\n",
                       when=same)
        self.rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=ROSTER,
                          owner="amelia", crew={self.P("builders", "store"): "builders"}, kit=None, tz=UTC)

    def P(self, *parts):
        return os.path.join(self.root, *parts)

    def write(self, rel, text, when=None):
        path = self.P(*rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)
        if when is not None:
            os.utime(path, (when, when))

    def test_read_returns_the_spans_in_a_fixed_order_an_open_one_last(self):
        orch = self.rec["active"]["orchestrator"]
        self.assertEqual(orch, [(T0 + DAY, T0 + 2 * DAY, "p1-t1-builders"), (T0 + DAY, T0 + 3 * DAY, "p1-t2-builders"),
                                (T0 + DAY, None, "p1-t3-builders")])
        same = T0 + DAY + 10 * 3600
        self.assertEqual(self.rec["active"]["builders"], [(same, None, "p1-t1-builders"), (same, None, "p1-t2-builders")])
        self.assertEqual(R.task_at(self.rec["active"], "orchestrator", T0 + 3.5 * DAY), "p1-t3-builders")

    def test_the_orchestrator_s_tokens_land_on_its_tasks_and_the_endpoint_answers(self):
        t = [T0 + 1.5 * DAY]
        store = H.HistoryStore(":memory:", iso, clock=lambda: t[0])
        self.addCleanup(store.close)
        src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=ROSTER,
                                  owner="amelia", crew={}, kit=None, tz=UTC, store=store, clock=lambda: t[0],
                                  week_start=lambda: T0)
        src.poll()
        for k, i in enumerate((0, 400)):
            t[0] = T0 + 1.5 * DAY + 60 * k
            store.observe("tool_call", {"id": "orchestrator", "t": iso(t[0]), "tool": "Read", "activity": "mail"})
            store.observe("agent", {"id": "orchestrator", "kind": "core", "model": "Opus", "state": "working",
                                    "last_update": iso(t[0]), "tokens": {"input": i, "output": 0}})
        tree = Tree()
        self.addCleanup(tree.close)
        tree.write_meter()
        app = tree.app(efficiency=src)
        app.poll_board()                                   # the board pass that crashed on v15
        self.assertEqual(app.failing_sources(), [])
        h = Http(app)
        self.addCleanup(h.close)
        st, doc = h.get_json("/api/efficiency")
        self.assertEqual(st, 200)
        o = next(a for a in doc["agents"] if a["agent"] == "orchestrator")
        self.assertEqual(o["overhead_share"], 0, "on its tasks, from the spans that start together")


class SortSpans(unittest.TestCase):
    def test_an_open_span_sorts_last_and_an_unknown_start_is_dropped_and_counted(self):
        active = {"builders": [(2.0, None, "b"), (None, 5.0, "x"), (2.0, 3.0, "a"), (1.0, None, "c")]}
        self.assertEqual(R.sort_spans(active), 1)
        self.assertEqual(active["builders"], [(1.0, None, "c"), (2.0, 3.0, "a"), (2.0, None, "b")])

    def test_read_counts_what_it_dropped(self):
        self.assertIn("spans_dropped", R.read(vault=tempfile.gettempdir() + "/none-here", mail="/none", runs="/none",
                                              roster={}, owner="amelia", crew={}))


if __name__ == "__main__":
    unittest.main()
