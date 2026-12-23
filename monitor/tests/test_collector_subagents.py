"""Subagents as live rows (protocol v1.2) and the seeded roster. The Fleet is driven directly with raw wire lines and
a fake clock; nothing opens a socket, a file or the real collector."""
import json
import unittest

from _collector_support import agent_ingest, factory_site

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

    def send(self, *lines):
        return self.fleet.ingest(list(lines))

    def agents(self):
        return {a["id"]: a for a in self.fleet.agents()}

    def drained(self):
        out, self.events = self.events, []
        return out

    def start(self, agent="pipeworks", subs=(("a", "Explore", "Scan the inbox"),)):
        self.send(line("hello", agent=agent, model="Sonnet"))
        for wire, name, task in subs:
            kw = {"task": task} if task is not None else {}
            self.send(line("subagent_start", subagent=wire, name=name, **kw))


class Seeding(Base):
    def test_the_whole_roster_starts_offline_with_no_session(self):
        a = self.fleet.agents()
        self.assertEqual([x["id"] for x in a], list(factory_site.SITE.roster))
        for x in a:
            self.assertEqual((x["state"], x["task"], x["tool"], x["context_pct"], x["parent"]), ("offline", None, None, None, None))
            self.assertEqual(x["kind"], factory_site.SITE.roster[x["id"]])
            self.assertEqual(x["history"]["segments"], [{"state": "offline", "from": "T1700000000", "to": None}])
            self.assertEqual(x["history"]["tool_calls"], [])
        self.assertEqual(self.fleet.status(), {"ok": False, "error": "no mod connected"})
        self.assertEqual(self.events, [])      # seeding is state, not an event

    def test_vault_gets_its_row_taken_over_by_a_hello_and_goes_back_on_bye(self):
        self.t += 60
        self.send(line("hello", agent="vault", model="Opus"))
        v = self.agents()["vault"]
        self.assertEqual((v["state"], v["model"]), ("idle", "Opus"))
        self.assertEqual([s["state"] for s in v["history"]["segments"]], ["offline", "idle"])
        self.assertEqual(self.agents()["trove"]["state"], "offline")      # an agent with no session stays offline
        self.send(line("bye"))
        self.assertEqual(self.agents()["vault"]["state"], "offline")
        self.assertEqual(len(self.fleet.agents()), len(factory_site.SITE.roster))


class Routing(Base):
    def test_tagged_events_fill_the_subagent_row_and_not_the_parent(self):
        self.start()
        self.send(line("state", state="working"), line("tool", tool="Bash"),
                  line("task", title="Parent task", done=1, total=2),
                  line("context", context_pct=40, tokens={"input": 9000, "output": 100}))
        self.t += 5
        self.drained()
        self.send(line("tool", tool="Grep", subagent="a"),
                  line("task", title="Read the inbox", done=1, total=3, subagent="a"),
                  line("context", context_pct=9, tokens={"input": 1800, "output": 20}, subagent="a"))
        a = self.agents()
        p, s = a["pipeworks"], a["pipeworks/Explore"]
        self.assertEqual((p["tool"], p["task"], p["context_pct"], p["tokens"]),
                         ("Bash", {"title": "Parent task", "done": 1, "total": 2}, 40, {"input": 9000, "output": 100}))
        self.assertEqual((s["tool"], s["context_pct"], s["tokens"]), ("Grep", 9, {"input": 1800, "output": 20}))
        self.assertEqual(s["task"], {"title": "Read the inbox", "done": 1, "total": 3})
        self.assertEqual((s["kind"], s["parent"], s["state"]), ("subagent", "pipeworks", "working"))
        self.assertEqual(s["history"]["tool_calls"], ["T%.0f" % self.t])
        self.assertEqual(len(p["history"]["tool_calls"]), 1, "the parent's Lanes history holds only its own call")
        sse = self.drained()
        self.assertIn(("tool_call", {"id": "pipeworks/Explore", "t": "T%.0f" % self.t, "tool": "Grep"}), sse)
        self.assertEqual([d["id"] for e, d in sse if e == "tool_call"], ["pipeworks/Explore"])

    def test_description_becomes_the_initial_task_and_a_bad_one_keeps_the_row(self):
        self.start(subs=(("a", "Explore", "x" * 200), ("b", "Plan", None)))
        a = self.agents()
        self.assertEqual(a["pipeworks/Explore"]["task"], {"title": "x" * 80, "done": 0, "total": 0})
        self.assertIsNone(a["pipeworks/Plan"]["task"])
        self.send(line("subagent_start", subagent="c", name="Review", task=""))             # unusable text: row kept
        self.send(line("subagent_start", subagent="d", name="Review2", task=17))
        self.assertIsNone(self.agents()["pipeworks/Review"]["task"])
        self.assertIn("pipeworks/Review2", self.agents())
        self.assertEqual(self.fleet.status()["dropped"], 0)

    def test_a_tag_the_session_never_started_is_dropped_and_the_parent_untouched(self):
        self.start()
        self.send(line("state", state="working"))
        before = self.agents()["pipeworks"]
        self.assertEqual(self.send(line("tool", tool="Read", subagent="ghost"),
                                   line("task", title="t", done=0, total=1, subagent="ghost"),
                                   line("context", context_pct=5, subagent="ghost")), "ok")
        self.assertEqual(self.fleet.status()["dropped"], 3)
        self.assertEqual(self.agents()["pipeworks"], before)
        self.assertEqual(len([x for x in self.fleet.agents() if x["kind"] == "subagent"]), 1)

    def test_an_unusable_tag_drops_the_line_instead_of_landing_on_the_parent(self):
        self.start()
        self.send(line("state", state="working"))
        for bad in ("", 5, None, ["a"], "x" * 65):
            self.send(line("tool", tool="Read", subagent=bad))
        self.assertEqual(self.fleet.status()["dropped"], 5)
        self.assertIsNone(self.agents()["pipeworks"]["tool"])

    def test_the_tag_is_not_accepted_on_other_events(self):
        self.start()
        self.send(line("state", state="working", subagent="a"), line("ping", subagent="a"))
        self.assertEqual(self.agents()["pipeworks"]["state"], "working")      # applied to the parent: the tag is discarded
        self.assertIsNone(self.agents()["pipeworks/Explore"]["tool"])

    def test_model_is_the_parents_when_the_subagents_is_not_known(self):
        self.start()
        self.assertEqual(self.agents()["pipeworks/Explore"]["model"], "Sonnet")

    def test_nested_subagents_are_flat_under_the_top_level_agent(self):
        self.start(subs=(("a", "Explore", "outer"), ("b", "Explore", "inner, spawned by a")))
        self.send(line("tool", tool="Read", subagent="b"))
        a = self.agents()
        self.assertEqual({a[k]["parent"] for k in a if a[k]["kind"] == "subagent"}, {"pipeworks"})
        self.assertEqual(sorted(k for k in a if a[k]["kind"] == "subagent"), ["pipeworks/Explore", "pipeworks/Explore~2"])
        self.assertEqual(a["pipeworks/Explore~2"]["tool"], "Read")

    def test_subagent_tool_history_is_pruned_to_15_minutes(self):
        self.start()
        self.send(line("tool", tool="Read", subagent="a"))
        self.t += 20 * 60
        self.send(line("tool", tool="Grep", subagent="a"))
        self.assertEqual(self.agents()["pipeworks/Explore"]["history"]["tool_calls"], ["T%.0f" % self.t])


class DerivedParent(Base):
    def test_idle_parent_with_live_subagents_reads_working_agent_xN(self):
        self.start(subs=(("a", "Explore", "one"),))
        p = self.agents()["pipeworks"]
        self.assertEqual((p["state"], p["tool"]), ("working", "Agent"))
        self.send(line("subagent_start", subagent="b", name="Plan"))
        p = self.agents()["pipeworks"]
        self.assertEqual((p["state"], p["tool"]), ("working", "Agent ×2"))
        self.assertEqual(p["history"]["segments"][-1]["state"], "working")     # Lanes shows it too
        self.send(line("subagent_stop", subagent="a"))
        self.assertEqual(self.agents()["pipeworks"]["tool"], "Agent")
        self.send(line("subagent_stop", subagent="b"))
        p = self.agents()["pipeworks"]
        self.assertEqual(p["state"], "idle")

    def test_it_does_not_override_a_working_or_waiting_parent(self):
        self.start()
        self.send(line("state", state="working"), line("tool", tool="Bash"))
        self.assertEqual((self.agents()["pipeworks"]["state"], self.agents()["pipeworks"]["tool"]), ("working", "Bash"))
        self.send(line("state", state="waiting"))
        self.assertEqual(self.agents()["pipeworks"]["state"], "waiting")
        self.send(line("state", state="idle"))
        self.assertEqual((self.agents()["pipeworks"]["state"], self.agents()["pipeworks"]["tool"]), ("working", "Agent"))

    def test_it_is_not_a_new_state_and_other_agents_are_unaffected(self):
        self.start()
        self.send(line("hello", session="s2", agent="parcels"))
        self.assertEqual(self.agents()["parcels"]["state"], "idle")
        self.assertEqual(self.agents()["trove"]["state"], "offline")
        self.assertIn(self.agents()["pipeworks"]["state"], agent_ingest.STATES)

    def test_parent_tokens_exclude_its_subagents(self):
        self.start()
        self.send(line("context", context_pct=30, tokens={"input": 5000, "output": 50}),
                  line("context", context_pct=70, tokens={"input": 90000, "output": 900}, subagent="a"))
        a = self.agents()
        self.assertEqual((a["pipeworks"]["tokens"], a["pipeworks"]["context_pct"]), ({"input": 5000, "output": 50}, 30))
        self.assertEqual((a["pipeworks/Explore"]["tokens"], a["pipeworks/Explore"]["context_pct"]), ({"input": 90000, "output": 900}, 70))

    def test_parent_last_update_follows_subagent_activity(self):
        self.start()
        self.t += 100
        self.send(line("tool", tool="Read", subagent="a"))
        self.assertEqual(self.agents()["pipeworks"]["last_update"], "T%.0f" % self.t)


class Removal(Base):
    def test_stop_removes_the_row_and_the_parent_goes_back_to_idle(self):
        self.start()
        self.drained()
        self.send(line("subagent_stop", subagent="a"))
        self.assertIn(("agent_removed", {"id": "pipeworks/Explore"}), self.drained())
        self.assertNotIn("pipeworks/Explore", self.agents())
        self.assertEqual(self.agents()["pipeworks"]["state"], "idle")

    def test_a_subagent_with_no_event_of_its_own_for_the_session_timeout_is_removed(self):
        self.start(subs=(("a", "Explore", "quiet"), ("b", "Plan", "busy")))
        for _ in range(8):                         # the parent and a keep-alive stay busy; b's own events stop
            self.t += 40
            self.send(line("ping"), line("state", state="working"), line("tool", tool="Read", subagent="a"))
        self.t += 60
        self.send(line("tool", tool="Read", subagent="a"))
        self.drained()
        self.t = self.fleet.sessions[S].subs["b"].seen + agent_ingest.SESSION_TIMEOUT
        self.assertEqual(self.fleet.sweep(), 0)
        self.assertIn("pipeworks/Plan", self.agents(), "exactly the timeout is still alive")
        self.t += 1
        self.send(line("ping"))                    # the session itself is alive; only b has been silent
        self.assertEqual(self.fleet.sweep(), 0, "no session closed")
        ev = self.drained()
        self.assertIn(("agent_removed", {"id": "pipeworks/Plan"}), ev)
        self.assertNotIn("pipeworks/Plan", self.agents())
        self.assertIn("pipeworks/Explore", self.agents())          # a spoke recently
        self.assertEqual(self.fleet.sweep(), 0)

    def test_pings_and_the_parents_activity_do_not_keep_a_silent_subagent_alive(self):
        self.start()
        self.t += 200
        self.send(line("ping"), line("tool", tool="Bash"))
        self.t += 150
        self.send(line("ping"))
        self.fleet.sweep()
        self.assertNotIn("pipeworks/Explore", self.agents())
        self.assertEqual(self.fleet.status()["sessions"], 1)

    def test_a_timed_out_parent_session_still_removes_its_rows(self):
        self.start()
        self.drained()
        self.t += agent_ingest.SESSION_TIMEOUT + 1
        self.assertEqual(self.fleet.sweep(), 1)
        self.assertIn(("agent_removed", {"id": "pipeworks/Explore"}), self.drained())
        self.assertEqual(self.agents()["pipeworks"]["state"], "offline")

    def test_tagged_events_after_removal_are_dropped(self):
        self.start()
        self.send(line("subagent_stop", subagent="a"))
        self.send(line("tool", tool="Read", subagent="a"))
        self.assertEqual(self.fleet.status()["dropped"], 1)
        self.assertIsNone(self.agents()["pipeworks"]["tool"])


class DataRule(Base):
    """The collector keeps nothing it was not meant to: a line that smuggles a prompt, a description or an argument
    next to the allowed fields leaves no trace in any agent object, SSE event or snapshot."""

    def test_unlisted_keys_never_reach_an_object_or_an_event(self):
        P, D, X = "PROMPT-CANARY", "DESCRIPTION-CANARY", "ARGUMENT-CANARY"
        self.send(line("hello", agent="pipeworks", model="Sonnet", prompt=P, description=D))
        self.send(line("subagent_start", subagent="a", name="Explore", task="Allowed text", prompt=P, description=D, args=X))
        self.send(line("tool", tool="Bash", subagent="a", prompt=P, description=D, command=X, input={"command": X}, file_path=X))
        self.send(line("task", title="Allowed title", done=0, total=1, subagent="a", prompt=P, description=D, args=X))
        self.send(line("context", context_pct=3, tokens={"input": 1, "output": 1, "prompt": P}, subagent="a", prompt=P, description=D))
        # v1.3: a call number and resume flag ride on tool; tool_done carries only the call (and the tag)
        self.send(line("tool", tool="Read", call=7, prompt=P, description=D, file_path=X, result=X))
        self.send(line("tool", tool="Grep", call=8, resume=True, subagent="a", pattern=X, answer=X))
        self.send(line("tool_done", call=7, tool="Read", result=X, output=X, answer=X, prompt=P, description=D))
        # v1.3 context: numbers and a two-word kind only; a smuggled breakdown (categories, memory file paths) is dropped
        self.send(line("context", context_pct=64, tokens={"input": 1, "output": 1}, context_tokens=256000, context_limit=400000,
                       context_limit_kind="compaction", breakdown={"categories": [{"name": P}], "memoryFiles": [{"path": X}]},
                       model=D, autocompactSource=X))
        self.send(line("context", context_limit=400000, context_limit_kind=X, tokens={"input": 1, "output": 1}))   # bad kind: dropped
        blob = json.dumps([self.fleet.agents(), self.events])
        for secret in (P, D, X):
            self.assertNotIn(secret, blob)
        self.assertIn("Allowed text", blob)

    def test_description_is_accepted_only_as_subagent_start_task(self):
        self.assertEqual(set(agent_ingest.EVENT_FIELDS["subagent_start"]), {"session", "subagent", "name", "task"})
        for event, fields in agent_ingest.EVENT_FIELDS.items():
            self.assertNotIn("description", fields, event)
            self.assertNotIn("prompt", fields, event)
            if event != "subagent_start":
                self.assertNotIn("task", fields, event)
        # tool names are names; nothing in tool/task/context can carry an argument. v1.4's activity is one of a fixed set;
        # v17.9's did is a flag (true or absent)
        self.assertEqual(set(agent_ingest.EVENT_FIELDS["tool"]), {"session", "tool", "subagent", "call", "resume", "activity", "did"})
        self.assertEqual(agent_ingest.EVENT_FIELDS["tool"]["did"], "flag?")
        self.assertEqual(agent_ingest.ACTIVITIES, ("mail", "spec", "code", "tests", "review", "setup", "orientation", "startup", "other"))
        self.assertEqual(set(agent_ingest.EVENT_FIELDS["tool_done"]), {"session", "call", "subagent"})
        self.assertEqual(set(agent_ingest.EVENT_FIELDS["task"]), {"session", "title", "done", "total", "subagent"})
        self.assertEqual(set(agent_ingest.EVENT_FIELDS["context"]),
                         {"session", "context_pct", "tokens", "subagent", "context_tokens", "context_limit", "context_limit_kind",
                          "no_usage"})      # v16.7 (K2): a count of requests with no usage, never content
        # every event and field the collector accepts (wire protocol v1.4); a new one must be added here on purpose
        self.assertEqual({e: set(f) for e, f in agent_ingest.EVENT_FIELDS.items()}, {
            "hello": {"session", "agent", "model", "start"}, "state": {"session", "state", "loop"},   # loop: v21.5
            "tool": {"session", "tool", "subagent", "call", "resume", "activity", "did"}, "tool_done": {"session", "call", "subagent"},
            "task": {"session", "title", "done", "total", "subagent"},
            "context": {"session", "context_pct", "tokens", "subagent", "context_tokens", "context_limit", "context_limit_kind",
                        "no_usage"},
            "subagent_start": {"session", "subagent", "name", "task"}, "subagent_stop": {"session", "subagent"},
            "ping": {"session"}, "bye": {"session"},
            "rate_limit": {"session", "window", "pct", "resets_at"}})


class Acceptance(Base):
    """pipeworks spawns two subagents in parallel, one in the background, and one is interrupted."""

    def test_two_parallel_subagents_one_interrupted(self):
        self.send(line("hello", agent="pipeworks", model="Opus"), line("state", state="working"),
                  line("context", context_pct=37, tokens={"input": 52000, "output": 3100}))
        self.send(line("tool", tool="Agent"))
        t_spawn = self.t
        self.t += 0.4
        self.send(line("subagent_start", subagent="fg", name="Explore", task="Scan the inbox"),
                  line("subagent_start", subagent="bg", name="general-purpose", task="Relabel threads"))
        self.send(line("state", state="idle"))
        a = self.agents()
        self.assertLess(self.t - t_spawn, 1.0, "both rows appear within 1 s of the spawn")
        self.assertEqual({a[k]["parent"] for k in a if a[k]["kind"] == "subagent"}, {"pipeworks"})
        self.assertEqual((a["pipeworks"]["state"], a["pipeworks"]["tool"]), ("working", "Agent ×2"))
        self.send(line("tool", tool="Grep", subagent="fg"), line("context", context_pct=8, tokens={"input": 16000, "output": 400}, subagent="fg"))
        self.send(line("tool", tool="Bash", subagent="bg"), line("task", title="Move threads", done=1, total=4, subagent="bg"),
                  line("context", context_pct=11, tokens={"input": 22000, "output": 650}, subagent="bg"))
        a = self.agents()
        self.assertEqual((a["pipeworks/Explore"]["tool"], a["pipeworks/Explore"]["context_pct"]), ("Grep", 8))
        self.assertEqual((a["pipeworks/general-purpose"]["tool"], a["pipeworks/general-purpose"]["task"]["title"]), ("Bash", "Move threads"))
        self.assertEqual(a["pipeworks"]["tokens"], {"input": 52000, "output": 3100}, "the parent's tokens exclude the subagents'")
        for k in ("pipeworks/Explore", "pipeworks/general-purpose"):
            self.assertEqual(len(a[k]["history"]["tool_calls"]), 1, "Lanes shows its tick")
        self.drained()
        self.send(line("subagent_stop", subagent="bg"))                       # interrupted
        a = self.agents()
        self.assertEqual((a["pipeworks"]["state"], a["pipeworks"]["tool"]), ("working", "Agent"))
        self.send(line("subagent_stop", subagent="fg"))
        self.assertEqual(self.agents()["pipeworks"]["state"], "idle")
        removed = sorted(d["id"] for e, d in self.drained() if e == "agent_removed")
        self.assertEqual(removed, ["pipeworks/Explore", "pipeworks/general-purpose"])


if __name__ == "__main__":
    unittest.main()
