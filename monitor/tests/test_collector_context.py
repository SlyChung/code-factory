"""Context as "tokens / limit" (protocol v1.3, stage 2): context_tokens, context_limit, context_limit_kind on the wire and
on the agent object. The Fleet is driven directly with raw wire lines and a fake clock."""
import json
import unittest

from _collector_support import agent_ingest

S = "sess1"
TOK = {"input": 10, "output": 2}


def line(event, session=S, **kw):
    d = {"v": 1, "event": event, "session": session}
    d.update(kw)
    return json.dumps(d).encode("utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self.t = 1.7e9
        self.events = []
        self.fleet = agent_ingest.Fleet(lambda e, d: self.events.append((e, json.loads(json.dumps(d)))),
                                        lambda ts: "T%.0f" % ts, clock=lambda: self.t)

    def send(self, *lines):
        return self.fleet.ingest(list(lines))

    def agent(self, aid):
        return {a["id"]: a for a in self.fleet.agents()}[aid]

    @staticmethod
    def ctx(a):
        return a["context_pct"], a["context_tokens"], a["context_limit"], a["context_limit_kind"]


class Fields(Base):
    def test_tokens_and_the_compaction_limit_reach_the_agent(self):
        self.send(line("hello", agent="vault"), line("context", context_pct=64, tokens=TOK, context_tokens=256000,
                                                     context_limit=400000, context_limit_kind="compaction"))
        self.assertEqual(self.ctx(self.agent("vault")), (64, 256000, 400000, "compaction"))

    def test_a_limit_without_tokens_reads_as_unknown_not_as_the_last_value(self):
        self.send(line("hello", agent="trove"), line("context", context_pct=40, tokens=TOK, context_tokens=200000,
                                                     context_limit=500000, context_limit_kind="compaction"))
        self.send(line("context", tokens=TOK, context_limit=500000, context_limit_kind="compaction"))   # compacted
        self.assertEqual(self.ctx(self.agent("trove")), (None, None, 500000, "compaction"))

    def test_window_kind_and_a_v1_2_line_without_limit(self):
        self.send(line("hello", agent="graph"), line("context", context_pct=25, tokens=TOK, context_tokens=50000,
                                                     context_limit=200000, context_limit_kind="window"))
        self.assertEqual(self.ctx(self.agent("graph")), (25, 50000, 200000, "window"))
        self.send(line("hello", agent="sandpit", session="s2"), line("context", session="s2", context_pct=19, tokens=TOK))
        self.assertEqual(self.ctx(self.agent("sandpit")), (19, None, None, None))

    def test_an_offline_agent_keeps_its_last_limit_and_no_tokens(self):
        self.send(line("hello", agent="trove"), line("context", context_pct=10, tokens=TOK, context_tokens=50000,
                                                     context_limit=500000, context_limit_kind="compaction"))
        self.send(line("bye"))
        a = self.agent("trove")
        self.assertEqual(a["state"], "offline")
        self.assertEqual(self.ctx(a), (None, None, 500000, "compaction"), "the design's  — / 500k")

    def test_seeded_agents_have_the_fields_as_null(self):
        a = self.agent("vault")
        self.assertEqual(self.ctx(a), (None, None, None, None))

    def test_a_subagent_row_has_its_own_tokens_and_limit(self):
        self.send(line("hello", agent="pipeworks"), line("subagent_start", subagent="a", name="Explore"),
                  line("context", context_pct=2, tokens=TOK, subagent="a", context_tokens=20000, context_limit=1000000,
                       context_limit_kind="window"))
        self.assertEqual(self.ctx(self.agent("pipeworks/Explore")), (2, 20000, 1000000, "window"))
        self.assertEqual(self.ctx(self.agent("pipeworks")), (None, None, None, None), "never the parent's")

    def test_invalid_lines_are_dropped(self):
        self.send(line("hello", agent="vault"))
        bad = [line("context", tokens=TOK),                                                    # nothing to say
               line("context", context_pct=5, tokens=TOK, context_limit=400000),               # limit without kind
               line("context", context_pct=5, tokens=TOK, context_limit_kind="compaction"),    # kind without limit
               line("context", context_pct=5, tokens=TOK, context_limit=0, context_limit_kind="window"),
               line("context", context_pct=5, tokens=TOK, context_limit=400000, context_limit_kind="other"),
               line("context", context_pct=5, tokens=TOK, context_tokens=-1),
               line("context", context_pct=5, tokens=TOK, context_tokens="256k"),
               line("context", context_pct=5, tokens=TOK, context_tokens=True),
               line("context", context_pct=5, tokens=TOK, context_limit=agent_ingest.MAX_CTX_TOKENS + 1, context_limit_kind="window")]
        for b in bad:
            self.send(b)
        self.assertEqual(self.fleet.status()["dropped"], len(bad))
        self.assertEqual(self.ctx(self.agent("vault")), (None, None, None, None))

    def test_the_sse_agent_event_carries_the_fields(self):
        self.send(line("hello", agent="vault"))
        self.events.clear()
        self.send(line("context", context_pct=64, tokens=TOK, context_tokens=256000, context_limit=400000,
                       context_limit_kind="compaction"))
        ev = [d for e, d in self.events if e == "agent" and d["id"] == "vault"][-1]
        self.assertEqual(self.ctx(ev), (64, 256000, 400000, "compaction"))


if __name__ == "__main__":
    unittest.main()
