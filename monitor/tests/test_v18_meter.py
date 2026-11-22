"""v18 (K1, item 10): the meter counts a long-lived session past 10^8 cache reads after the plugin reloads, and Health
shows no "not counted" for a session whose usage arrives (the first factory's long-lived sessions stopped being counted
on 11-19, before v17.8's cap moved to 10^12).

A session's cumulative totals as the plugin sends them: its cache reads already past 100,000,000, then the plugin
reloads (a new hello on the same session) and the session goes on for an hour of calls, each followed by its context
line with the totals grown.
"""
import json
import shutil
import tempfile
import unittest

from _collector_support import Clock, Http, Tree, ev, hello

import history_store as H
from test_collector_history import T0, iso


class LongLivedSession(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.tree.write_meter()

    def test_past_ten_to_the_eight_cache_reads_after_a_reload_the_session_is_counted(self):
        clock = Clock(T0)
        store = H.HistoryStore(":memory:", iso, clock=clock)
        corr = tempfile.mkdtemp(prefix="flw-corr-")
        self.addCleanup(shutil.rmtree, corr, True)
        app = self.tree.app(clock=clock, history=store, health_dir=corr)
        read = 100_000_000 - 50_000
        app.fleet.ingest([json.dumps(o).encode() for o in (
            hello("vault"), ev("context", context_pct=30, tokens={"input": 4000, "output": 900, "cache_read": read,
                                                                "cache_write": 2_000_000}))])
        clock.t = T0 + 120
        app.fleet.ingest([json.dumps(hello("vault")).encode()])            # the plugin reloads: a new hello
        for m in range(5, 70, 5):
            clock.t = T0 + m * 60
            read += 40_000                                                    # past 10^8 from the second call on
            app.fleet.ingest([json.dumps(o).encode() for o in (
                ev("tool", tool="Read"),
                ev("context", context_pct=31, tokens={"input": 4000 + m, "output": 900 + m, "cache_read": read,
                                                      "cache_write": 2_000_000 + m}))])
        self.assertGreater(read, 100_000_000)
        store.flush()
        h = Http(app)
        self.addCleanup(h.close)
        code, doc = h.get_json("/api/health")
        self.assertEqual(code, 200, doc)
        self.assertEqual(doc["not_counted"], [], "its usage arrives: no \"not counted\" line")
        self.assertEqual(doc.get("meter_dropped") or [], [])
        got = store.db.execute("SELECT COUNT(*) FROM ledger WHERE agent = 'vault' AND minute >= ? AND %s"
                               % store._HAS_TOKENS, (int((T0 + 300) // 60),)).fetchone()[0]
        self.assertGreaterEqual(got, 12, "every 5-minute call past 10^8 has its tokens in the ledger")


if __name__ == "__main__":
    unittest.main()
