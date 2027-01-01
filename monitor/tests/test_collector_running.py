"""Tool calls in flight (protocol v1.3, stage 1): `tool` with `call`, `tool_done`, `resume`, the agent's `tool_running`
and the longer session timeout while a call runs. The Fleet is driven directly with raw wire lines and a fake clock."""
import json
import unittest

from _collector_support import agent_ingest

S = "sess1"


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
        self.send(line("hello", agent="parcels", model="Sonnet"), line("state", state="working"))

    def send(self, *lines):
        return self.fleet.ingest(list(lines))

    def agent(self, aid="parcels"):
        return {a["id"]: a for a in self.fleet.agents()}[aid]

    def drained(self):
        out, self.events = self.events, []
        return out


class Running(Base):
    def test_a_call_runs_from_tool_to_tool_done(self):
        self.assertIsNone(self.agent()["tool_running"])
        t0 = self.t
        self.send(line("tool", tool="Bash", call=1))
        self.t += 240
        a = self.agent()
        self.assertEqual(a["tool_running"], {"tool": "Bash", "since": "T%.0f" % t0, "calls": 1})
        self.assertEqual(a["last_update"], "T%.0f" % t0, "nothing arrived during the call: last_update stays")
        self.send(line("tool_done", call=1))
        a = self.agent()
        self.assertIsNone(a["tool_running"])
        self.assertEqual(a["last_update"], "T%.0f" % self.t, "the end of a call is activity")
        self.assertEqual(a["tool"], "Bash")

    def test_parallel_calls_show_the_oldest_and_the_count(self):
        t0 = self.t
        self.send(line("tool", tool="Bash", call=1))
        self.t += 5
        self.send(line("tool", tool="Read", call=2))
        self.assertEqual(self.agent()["tool_running"], {"tool": "Bash", "since": "T%.0f" % t0, "calls": 2})
        self.send(line("tool_done", call=1))
        self.assertEqual(self.agent()["tool_running"]["tool"], "Read")
        self.send(line("tool_done", call=2))
        self.assertIsNone(self.agent()["tool_running"])

    def test_resume_registers_the_call_without_counting_it(self):
        self.drained()
        self.send(line("tool", tool="Bash", call=4, resume=True))
        a = self.agent()
        self.assertEqual(a["tool_running"]["tool"], "Bash")
        self.assertEqual(a["history"]["tool_calls"], [], "no tick for a re-sent call")
        self.assertNotIn("tool_call", [e for e, _ in self.drained()])
        self.send(line("tool", tool="Bash", call=4))   # its queued start line arriving after: counted once, still one call
        a = self.agent()
        self.assertEqual(len(a["history"]["tool_calls"]), 1)
        self.assertEqual(a["tool_running"]["calls"], 1)

    def test_a_turn_ending_clears_the_calls(self):
        self.send(line("tool", tool="Bash", call=1))
        self.send(line("state", state="idle"))
        self.assertIsNone(self.agent()["tool_running"])

    def test_unknown_tool_done_is_harmless_and_not_counted_as_dropped(self):
        self.send(line("tool_done", call=99))
        self.assertIsNone(self.agent()["tool_running"])
        self.assertEqual(self.fleet.status()["dropped"], 0)

    def test_a_tool_without_call_still_works_as_in_v1_2(self):
        self.send(line("tool", tool="Grep"))
        a = self.agent()
        self.assertEqual((a["tool"], a["tool_running"]), ("Grep", None))
        self.assertEqual(len(a["history"]["tool_calls"]), 1)

    def test_invalid_call_fields_drop_the_line(self):
        for bad in (line("tool", tool="Bash", call=0), line("tool", tool="Bash", call="1"), line("tool", tool="Bash", call=True),
                    line("tool", tool="Bash", call=2 ** 31), line("tool", tool="Bash", resume=True),
                    line("tool", tool="Bash", call=3, resume=False), line("tool_done"), line("tool_done", call=-1)):
            self.send(bad)
        self.assertEqual(self.fleet.status()["dropped"], 8)
        self.assertIsNone(self.agent()["tool_running"])

    def test_the_running_set_is_bounded(self):
        for c in range(1, agent_ingest.MAX_RUNNING + 10):
            self.t += 1
            self.send(line("tool", tool="T%d" % c, call=c))
        self.assertEqual(self.agent()["tool_running"]["calls"], agent_ingest.MAX_RUNNING)
        self.assertEqual(self.agent()["tool_running"]["tool"], "T10", "the oldest are forgotten first")


class Subagent(Base):
    def test_a_tagged_call_runs_on_the_subagent_row_only(self):
        self.send(line("subagent_start", subagent="a", name="Explore"))
        self.send(line("tool", tool="WebFetch", call=5, subagent="a"))
        self.assertEqual(self.agent("parcels/Explore")["tool_running"]["tool"], "WebFetch")
        self.assertIsNone(self.agent()["tool_running"])
        self.send(line("tool_done", call=5, subagent="a"))
        self.assertIsNone(self.agent("parcels/Explore")["tool_running"])

    def test_tool_done_for_an_unknown_tag_is_dropped(self):
        self.send(line("tool_done", call=5, subagent="nope"))
        self.assertEqual(self.fleet.status()["dropped"], 1)


class Timeout(Base):
    def test_a_long_call_keeps_the_session_alive_past_the_normal_timeout(self):
        self.send(line("tool", tool="Bash", call=1))
        self.t += agent_ingest.SESSION_TIMEOUT + 60
        self.fleet.sweep()
        self.assertEqual(self.agent()["state"], "working")
        self.t += agent_ingest.RUNNING_TIMEOUT
        self.fleet.sweep()
        self.assertEqual(self.agent()["state"], "offline", "a call cannot hold a dead session forever")

    def test_one_killed_in_a_call_does_not_hold_the_agent_s_lane_once_it_was_started_again(self):
        self.send(line("tool", tool="Bash", call=1))
        self.t += 120
        new = "s-new-1"
        self.send(line("hello", session=new, agent="parcels", start=True), line("state", session=new, state="idle"))
        self.t += 60
        self.fleet.sweep()
        self.assertEqual(self.agent()["state"], "working", "one alive pings each minute")
        self.t += 20
        self.fleet.sweep()
        self.assertEqual((self.agent()["state"], self.agent()["tool_running"]), ("idle", None))

    def test_one_that_still_pings_is_kept_beside_another(self):
        self.send(line("tool", tool="Bash", call=1))
        self.t += 20
        self.send(line("hello", session="s-new-1", agent="parcels", start=True))
        self.t += 40
        self.send(line("ping"))
        self.t += 50
        self.send(line("ping", session="s-new-1"))
        self.fleet.sweep()
        self.assertEqual(self.agent()["state"], "working")

    def test_without_a_call_the_normal_timeout_applies(self):
        self.send(line("tool", tool="Bash", call=1), line("tool_done", call=1))
        self.t += agent_ingest.SESSION_TIMEOUT + 1
        self.fleet.sweep()
        self.assertEqual(self.agent()["state"], "offline")

    def test_a_subagent_running_a_long_call_is_kept(self):
        self.send(line("subagent_start", subagent="a", name="Explore"), line("tool", tool="Bash", call=2, subagent="a"))
        self.t += agent_ingest.SESSION_TIMEOUT + 60
        self.fleet.sweep()
        self.assertIn("parcels/Explore", {a["id"] for a in self.fleet.agents()})
        self.assertEqual(self.agent()["state"], "working")


if __name__ == "__main__":
    unittest.main()
