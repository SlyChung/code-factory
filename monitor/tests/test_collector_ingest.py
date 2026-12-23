"""Agent-state ingest: wire protocol v1.1 (HTTP/1.1 over a Unix socket) and the Agent objects built from it.
Temp dirs only; the clock is injected."""
import json
import os
import socket
import stat
import unittest

from _collector_support import (Clock, Tree, agent_ingest, collector, ev, factory_site, hello, post, request)

NDJSON = {"Content-Type": "application/x-ndjson"}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock(1.7e9)
        self.app = self.t.app(clock=self.clock)
        self.fleet = self.app.fleet
        self.sub = self.app.subscribe()
        self.ing = agent_ingest.IngestServer(self.fleet, self.t.sock, sweep_interval=3600)
        self.ing.start()
        self.addCleanup(self.ing.close)

    def post(self, *objs):
        return post(self.t.sock, *objs)

    def agents(self):
        return {a["id"]: a for a in self.fleet.agents()}

    def drained(self):
        out = []
        while not self.sub.q.empty():
            out.append(self.sub.q.get_nowait())
        return out


class Http(Base):
    def test_status_codes(self):
        s, u = self.t.sock, "/v1/events"
        ok = json.dumps(hello()).encode() + b"\n"
        self.assertEqual(request(s, body=ok, headers=NDJSON)[0], 204)
        self.assertEqual(request(s, body=ok, length=None)[0], 411)                       # no Content-Length
        self.assertEqual(request(s, body=b"", length="abc")[0], 400)                    # invalid length
        self.assertEqual(request(s, body=b"", length="-5")[0], 400)
        self.assertEqual(request(s, body=b"", headers=NDJSON)[0], 400)                  # empty body
        self.assertEqual(request(s, body=b"x" * (agent_ingest.MAX_BODY + 1))[0], 413)   # too big
        many = b"".join(json.dumps(ev("ping")).encode() + b"\n" for _ in range(agent_ingest.MAX_LINES + 1))
        self.assertEqual(request(s, body=many)[0], 413)                                 # too many lines
        few = many[:len(many) - len(json.dumps(ev("ping")).encode()) - 1]
        self.assertEqual(request(s, body=few)[0], 204)                                  # exactly 200 lines
        self.assertEqual(request(s, body=b"not json\n[1]\n")[0], 400)                   # nothing parseable
        self.assertEqual(request(s, body=b'{"v":2,"event":"ping","session":"s1"}\n')[0], 400)   # wrong v
        self.assertEqual(request(s, body=json.dumps(ev("state", "zz", state="idle")).encode() + b"\n")[0], 409)
        st, _, body = request(s, body=json.dumps(ev("state", "zz", state="idle")).encode() + b"\n")
        self.assertEqual(body, b"need hello")
        self.assertEqual(request(s, body=json.dumps(hello("intruder", session="q")).encode() + b"\n")[0], 400)
        self.assertEqual(request(s, url="/other", body=ok)[0], 404)
        self.assertEqual(request(s, method="GET", url="/other", body=b"")[0], 404)
        for m in ("GET", "PUT", "DELETE", "HEAD", "PATCH"):
            st, h, _ = request(s, method=m, url=u, body=b"")
            self.assertEqual(st, 405, m)
            self.assertEqual(h["allow"], "POST")
        self.assertEqual(request(s, headers={"Transfer-Encoding": "chunked"}, body=b"0\r\n\r\n", length=None)[0], 411)

    def test_responses_never_echo_the_request(self):
        marker = "ECHO-ME-PERSONAL"
        for body in (('{"v":1,"event":"state","session":"%s","state":"working"}\n' % "s-" + marker[:10]).encode(),
                     ('junk %s\n' % marker).encode(), ('{"v":1,"event":"hello","agent":"%s","session":"a"}\n' % marker).encode()):
            st, _, resp = request(self.t.sock, body=body)
            self.assertNotIn(marker.encode(), resp)
        self.assertTrue(all(a["state"] == "offline" for a in self.fleet.agents()))   # only the seeded roster, no session
        self.assertEqual(self.fleet.status()["ok"], False)


class Lines(Base):
    def test_valid_sequence_builds_the_agent_object(self):
        t_seed = self.clock.t
        self.clock.t += 10
        self.assertEqual(self.post(hello()), 204)
        a = self.agents()["pipeworks"]
        self.assertEqual((a["kind"], a["parent"], a["model"], a["state"]), ("trade", None, "Opus", "idle"))
        t_idle = a["state_since"]
        self.clock.t += 30
        t_work = self.clock.t
        self.post(ev("state", state="working"))
        self.clock.t += 5
        self.post(ev("tool", tool="Bash"), ev("task", title="Ingest the archive", done=6, total=9),
                  ev("context", context_pct=22, tokens={"input": 1200, "output": 340, "junk": 1}))
        a = self.agents()["pipeworks"]
        iso = self.app.iso
        self.assertEqual((a["tool"], a["context_pct"]), ("Bash", 22))
        self.assertEqual(a["task"], {"title": "Ingest the archive", "done": 6, "total": 9})
        self.assertEqual(a["tokens"], {"input": 1200, "output": 340})
        # v15 (protocol v1.4): the cache reads and writes, apart from input, are kept; anything else in tokens is not
        self.post(ev("context", context_pct=23, tokens={"input": 1300, "output": 350, "cache_read": 9000, "cache_write": 70,
                                                        "junk": 1}))
        self.assertEqual(self.agents()["pipeworks"]["tokens"],
                         {"input": 1300, "output": 350, "cache_read": 9000, "cache_write": 70})
        dropped = self.fleet.status()["dropped"]
        self.post(ev("context", context_pct=23, tokens={"input": 1, "output": 1, "cache_read": -1}))   # dropped, as any bad line
        self.assertEqual(self.fleet.status()["dropped"], dropped + 1)
        self.assertEqual(self.agents()["pipeworks"]["tokens"]["cache_read"], 9000)
        self.post(ev("context", context_pct=22, tokens={"input": 1200, "output": 340}))
        self.assertIsNone(a["waiting_message_id"])
        self.assertEqual(set(a), {"id", "name", "kind", "parent", "model", "state", "task", "tool", "tool_running", "context_pct", "context_tokens", "context_limit", "context_limit_kind",
                                  "last_update", "state_since", "waiting_message_id", "history", "tokens",
                                  "session", "session_t0", "tokens_session",     # v19.2 (A6)
                                  "own_state"})     # v21.5
        self.assertEqual(a["state_since"], iso(t_work))
        self.assertEqual(a["last_update"], iso(self.clock.t))
        self.assertEqual(a["history"]["segments"], [{"state": "offline", "from": iso(t_seed), "to": t_idle},
                                                    {"state": "idle", "from": t_idle, "to": iso(t_work)},
                                                    {"state": "working", "from": iso(t_work), "to": None}])
        self.assertEqual(a["history"]["tool_calls"], [iso(self.clock.t)])

    def test_v17_8_running_totals_past_10_to_the_8_are_ingested(self):
        # v17.8 (K1, item 1): the plugin now sends a session's running totals up to 10^12, as the collector takes them
        self.post(hello(), ev("context", context_pct=40, tokens={
            "input": 2, "output": 3, "cache_read": 100000001, "cache_write": 250000000}))
        self.assertEqual(self.agents()["pipeworks"]["tokens"],
                         {"input": 2, "output": 3, "cache_read": 100000001, "cache_write": 250000000})

    def test_session_identity_on_every_line(self):
        self.post(hello())
        for bad in ({"v": 1, "event": "state", "state": "working"},                       # missing
                    ev("state", "has space", state="working"), ev("state", "x" * 65, state="working"),
                    ev("state", "a/b", state="working"), ev("state", 5, state="working")):
            self.assertEqual(request(self.t.sock, body=json.dumps(bad).encode() + b"\n")[0], 204, bad)
        self.assertEqual(self.agents()["pipeworks"]["state"], "idle")
        self.assertEqual(self.fleet.status()["dropped"], 5)

    def test_history_keeps_the_last_15_minutes_only(self):
        self.post(hello(), ev("state", state="working"), ev("tool", tool="Read"))
        self.clock.t += 20 * 60
        self.post(ev("state", state="waiting"))
        h = self.agents()["pipeworks"]["history"]
        self.assertEqual(h["tool_calls"], [])
        self.assertEqual([s["state"] for s in h["segments"]], ["working", "waiting"])

    def test_ping_touches_last_seen_never_last_update(self):
        self.post(hello(), ev("state", state="working"))
        lu = self.agents()["pipeworks"]["last_update"]
        for _ in range(3):
            self.clock.t += 100
            self.assertEqual(self.post(ev("ping")), 204)
        self.assertEqual(self.agents()["pipeworks"]["last_update"], lu)
        self.assertEqual(self.fleet.sessions["s1"].last_seen, self.clock.t)
        self.drained()
        self.post(ev("ping"))
        self.assertEqual(self.drained(), [])             # a ping is not an agent event either
        self.assertEqual(self.fleet.sweep(), 0)          # 300 s of pings keep the session alive

    def test_invalid_lines_are_dropped_and_counted(self):
        self.post(hello())
        bad = [b"not json", b"[1,2]", b'"str"', b"null", b'{"v":2,"event":"state","session":"s1","state":"working"}',
               b'{"v":true,"event":"state","session":"s1","state":"working"}', b'{"v":1,"event":"explode","session":"s1"}',
               b'{"v":1,"event":5,"session":"s1"}', b'{"v":1,"event":"state","session":"s1","state":"bogus"}',
               b'{"v":1,"event":"task","session":"s1","title":"t","done":5,"total":2}',
               b'{"v":1,"event":"context","session":"s1","context_pct":101}', b'{"v":1,"event":"context","session":"s1","context_pct":5.5}',
               b'{"v":1,"event":"tool","session":"s1","tool":""}',
               b'{"v":1,"event":"context","session":"s1","context_pct":5,"tokens":{"input":-1,"output":1}}',
               b"\xff\xfe\x00\x01garbage", b"[" * 3000, b'{"v":1,"event":"subagent_stop","session":"s1","subagent":"never"}']
        good = json.dumps(ev("state", state="working")).encode()
        st, _, body = request(self.t.sock, body=b"\n".join(bad + [good]) + b"\n")
        self.assertEqual((st, body), (204, b""))
        self.assertEqual(self.fleet.status()["dropped"], len(bad))
        self.assertEqual(self.agents()["pipeworks"]["state"], "working")

    def test_a_name_off_the_roster_is_dropped_with_its_session(self):
        # the mod sends any roster-shaped stem it resolves; only the factory's roster gets a row. The hello is refused
        # (400: the mod never resends the batch) and the session stays unknown (409 for what follows)
        before = set(self.agents())
        self.assertEqual(self.post(hello(agent="nope", session="s9"), ev("state", session="s9", state="working")), 400)
        self.assertEqual(self.post(ev("state", session="s9", state="working")), 409)
        self.assertEqual(set(self.agents()), before)
        self.assertNotIn("nope", self.agents())
        self.assertEqual(self.fleet.status()["dropped"], 1)

    def test_oversize_line_is_dropped_the_rest_applies(self):
        self.post(hello())
        big = b'{"v":1,"event":"tool","session":"s1","tool":"' + b"A" * 5000 + b'"}'
        self.assertEqual(self.post(big, ev("tool", tool="ok")), 204)
        self.assertEqual(self.agents()["pipeworks"]["tool"], "ok")
        self.assertEqual(self.fleet.status()["dropped"], 1)
        edge = b'{"v":1,"event":"tool","session":"s1","tool":"x"}'
        edge += b" " * (4096 - len(edge))
        self.assertEqual(self.post(edge), 204)
        self.assertEqual(self.agents()["pipeworks"]["tool"], "x")
        self.assertEqual(self.fleet.status()["dropped"], 1)

    def test_unknown_keys_discarded_text_cleaned_and_capped(self):
        self.post(hello())
        self.post({"v": 1, "event": "tool", "session": "s1", "tool": "Bash", "cmd": "rm -rf /", "parent": "q"})
        self.post(ev("task", title="a\x1b[31mb\nc‮d", done=1, total=2, secret="x", waiting_message_id="msg-1"))
        a = self.agents()["pipeworks"]
        self.assertEqual((a["tool"], a["task"]["title"]), ("Bash", "a[31mbcd"))
        self.assertIsNone(a["waiting_message_id"])
        for word in ("rm -rf", "secret"):
            self.assertNotIn(word, repr(a))
        self.assertEqual(len(agent_ingest.parse_line(json.dumps(ev("task", title="x" * 200, done=0, total=0)).encode())[1]["title"]), 80)
        self.assertEqual(len(agent_ingest.parse_line(json.dumps(ev("tool", tool="y" * 100)).encode())[1]["tool"]), 64)

    def test_roster_kinds(self):
        self.assertEqual(factory_site.SITE.roster, {"vault": "core", "orchestrator": "core", "inspector": "core",
                                                    "pipeworks": "trade", "parcels": "trade", "dragline": "daemon",
                                                    "sandpit": "daemon", "trove": "memory", "graph": "memory"})
        for name, kind in factory_site.SITE.roster.items():
            self.post(hello(name, session="s-" + name))
            self.assertEqual(self.agents()[name]["kind"], kind)

    def test_events_emitted_as_spec_3_5(self):
        self.post(hello(), ev("tool", tool="Grep"), ev("subagent_start", subagent="x1", name="gmail_ingest"))
        names = [e for e, _ in self.drained()]
        self.assertIn("tool_call", names)
        self.assertIn("agent", names)
        self.post(ev("subagent_stop", subagent="x1"))
        self.assertIn(("agent_removed", {"id": "pipeworks/gmail_ingest"}), self.drained())

    def test_a_new_session_is_announced_once(self):
        # v15, K8: the ledger counts session starts, and a session's first tokens are its startup
        self.post(hello(), ev("state", state="working"))
        self.post(ev("state", state="idle"), hello())                  # the same session's hello again: not a new one
        self.post(hello(session="s2"))                                  # a restart: a new session of the same agent
        starts = [d for e, d in self.drained() if e == "session_start"]
        self.assertEqual([s["id"] for s in starts], ["pipeworks", "pipeworks"])

    def test_only_a_hello_marked_start_is_a_session_s_real_start(self):
        # v15 review: hello.start (protocol v1.4) is true on the hello the plugin owes for a real session start; a session
        # the collector only re-learns (the 409 "need hello" resend, a collector restart) sends none and is no start
        self.post(dict(hello(), start=True))
        self.post(hello(session="s2", agent="parcels"))
        self.post(dict(hello(session="s3", agent="vault"), start="yes"))   # not `true`: the field is dropped, the line kept
        starts = {d["id"]: d["start"] for e, d in self.drained() if e == "session_start"}
        self.assertEqual(starts, {"pipeworks": True, "parcels": False, "vault": False})

    def test_a_call_s_activity_rides_on_its_tool_call(self):
        # v15, K2 (protocol v1.4): tool.activity, one of the nine categories, is passed on with the call; `rework` is the
        # collector's own and an unknown one drops the line, as any bad line
        self.post(hello(), ev("tool", tool="Edit", activity="code"), ev("subagent_start", subagent="x1", name="review"),
                  ev("tool", tool="Grep", subagent="x1", activity="review"), ev("tool", tool="Bash"))
        calls = [d for e, d in self.drained() if e == "tool_call"]
        self.assertEqual([(c["id"], c.get("activity")) for c in calls],
                         [("pipeworks", "code"), ("pipeworks/review", "review"), ("pipeworks", None)])
        dropped = self.fleet.status()["dropped"]
        self.post(ev("tool", tool="Edit", activity="rework"), ev("tool", tool="Edit", activity="CANARY"))
        self.assertEqual(self.fleet.status()["dropped"], dropped + 2)
        self.assertEqual([e for e, _ in self.drained() if e == "tool_call"], [])


class Subagents(Base):
    def test_object_ids_cap_and_heartbeat(self):
        self.post(hello("parcels", "Sonnet"), ev("subagent_start", subagent="a", name="pdf_extract"))
        s = self.agents()["parcels/pdf_extract"]
        self.assertEqual((s["kind"], s["parent"], s["state"], s["model"], s["task"]), ("subagent", "parcels", "working", "Sonnet", None))
        self.assertEqual([a["id"] for a in self.fleet.agents() if a["id"].startswith("parcels")], ["parcels", "parcels/pdf_extract"])
        self.post(ev("subagent_start", subagent="b", name="pdf_extract"))
        self.assertIn("parcels/pdf_extract~2", self.agents())
        for i in range(agent_ingest.MAX_SUBAGENTS + 3):
            self.post(ev("subagent_start", subagent="k%d" % i, name="n%d" % i))
        self.assertEqual(len([a for a in self.fleet.agents() if a["kind"] == "subagent"]), agent_ingest.MAX_SUBAGENTS)
        self.clock.t += 40
        self.drained()
        self.post(ev("tool", tool="Bash"))
        self.assertEqual(self.agents()["parcels/pdf_extract"]["last_update"], self.app.iso(self.clock.t))
        self.assertTrue(any(e == "agent" and d["id"] == "parcels/pdf_extract" for e, d in self.drained()))


class Lifecycle(Base):
    def test_bye_sets_offline_and_removes_subagents(self):
        self.post(hello(), ev("state", state="working"), ev("tool", tool="Bash"), ev("subagent_start", subagent="a", name="w"))
        self.drained()
        self.clock.t += 50
        self.post(ev("bye"))
        a = self.agents()["pipeworks"]
        self.assertEqual((a["state"], a["tool"], a["state_since"]), ("offline", None, self.app.iso(self.clock.t)))
        self.assertNotIn("pipeworks/w", self.agents())
        ev_ = self.drained()
        self.assertIn(("agent_removed", {"id": "pipeworks/w"}), ev_)
        self.assertEqual([d["state"] for e, d in ev_ if e == "agent"][-1], "offline")
        self.assertEqual(self.fleet.status(), {"ok": False, "error": "no mod connected"})
        self.assertEqual(self.post(ev("state", state="idle")), 409)     # the session is gone: it must say hello again

    def test_session_timeout_and_sweep(self):
        self.post(hello(), ev("subagent_start", subagent="a", name="w"))
        self.drained()
        self.clock.t += agent_ingest.SESSION_TIMEOUT
        self.assertEqual(self.fleet.sweep(), 0)               # exactly 300 s is still alive
        self.clock.t += 1
        self.assertEqual(self.fleet.sweep(), 1)
        self.assertEqual(self.agents()["pipeworks"]["state"], "offline")
        self.assertNotIn("pipeworks/w", self.agents())
        self.assertIn(("agent_removed", {"id": "pipeworks/w"}), self.drained())
        self.assertEqual(self.post(ev("ping")), 409)
        self.assertEqual(agent_ingest.SESSION_TIMEOUT, 300.0)
        self.assertEqual(agent_ingest.SWEEP_INTERVAL, 15.0)

    def test_sweep_thread_runs(self):
        from _collector_support import wait_for
        self.post(hello())
        self.clock.t += 400
        ing = agent_ingest.IngestServer(self.fleet, os.path.join(self.t.root, "s2", "m.sock"), sweep_interval=0.05)
        ing.start()
        self.addCleanup(ing.close)
        self.assertTrue(wait_for(lambda: self.agents()["pipeworks"]["state"] == "offline"))

    def test_two_sessions_merge_and_one_timing_out_leaves_the_other(self):
        self.post(hello(session="A"), hello(session="B"))
        self.assertEqual(self.fleet.status()["sessions"], 2)

        def state():
            return self.agents()["pipeworks"]["state"]
        self.post(ev("state", "A", state="idle"), ev("state", "B", state="waiting"))
        self.assertEqual(state(), "waiting")
        self.post(ev("state", "A", state="working"))
        self.assertEqual(state(), "working")
        self.post(ev("state", "A", state="idle"))
        self.assertEqual(state(), "waiting")
        self.post(ev("state", "B", state="idle"))
        self.assertEqual(state(), "idle")
        self.post(ev("state", "B", state="working"))
        self.clock.t += 200
        self.post(ev("ping", "A"))
        self.clock.t += 200                               # B silent for 400 s, A pinged 200 s ago
        self.assertEqual(self.fleet.sweep(), 1)
        self.assertEqual(state(), "idle")
        self.post(ev("bye", "A"))
        self.assertEqual(state(), "offline")

    def test_reconnect_after_offline_and_rehello(self):
        self.post(hello(), ev("bye"))
        self.post(hello(model="Haiku"))
        self.assertEqual((self.agents()["pipeworks"]["state"], self.agents()["pipeworks"]["model"]), ("idle", "Haiku"))
        self.assertEqual(self.post(hello(model="Sonnet")), 204)       # a repeated hello is harmless
        self.assertEqual(self.agents()["pipeworks"]["model"], "Sonnet")
        self.assertEqual(self.post(hello("vault")), 204)              # same session, other agent: dropped
        self.assertEqual(self.agents()["vault"]["state"], "offline")         # no session took vault over

    def test_no_mod_connected(self):
        snap = self.app.snapshot()
        # the whole roster is seeded as offline: a silent agent shows "no heartbeat" instead of vanishing
        self.assertEqual([a["id"] for a in snap["agents"]], list(factory_site.SITE.roster))
        self.assertTrue(all(a["state"] == "offline" and a["task"] is None and a["tool"] is None for a in snap["agents"]))
        self.assertEqual(snap["sources"]["agents"], {"ok": False, "error": "no mod connected"})


class SocketFile(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.fleet = self.t.app().fleet

    def test_modes_and_cleanup(self):
        ing = agent_ingest.IngestServer(self.fleet, self.t.sock)
        ing.start()
        self.assertEqual(stat.S_IMODE(os.stat(self.t.sock).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(self.t.sockdir).st_mode), 0o700)
        self.assertTrue(stat.S_ISSOCK(os.stat(self.t.sock).st_mode))
        ing.close()
        self.assertFalse(os.path.exists(self.t.sock))

    def test_stale_socket_is_replaced_and_live_one_refused(self):
        os.mkdir(self.t.sockdir, 0o700)
        dead = socket.socket(socket.AF_UNIX)
        dead.bind(self.t.sock)
        dead.close()
        ing = agent_ingest.IngestServer(self.fleet, self.t.sock)
        ing.start()
        self.addCleanup(ing.close)
        self.assertEqual(post(self.t.sock, hello()), 204)
        with self.assertRaises(agent_ingest.SocketRefused):
            agent_ingest.IngestServer(self.fleet, self.t.sock).start()
        self.assertEqual(post(self.t.sock, ev("ping")), 204)           # the live one was not touched

    def test_refuses_a_regular_file_and_an_open_directory(self):
        os.mkdir(self.t.sockdir, 0o700)
        with open(self.t.sock, "w") as h:
            h.write("precious")
        with self.assertRaises(agent_ingest.SocketRefused):
            agent_ingest.IngestServer(self.fleet, self.t.sock).start()
        with open(self.t.sock) as h:
            self.assertEqual(h.read(), "precious")
        os.unlink(self.t.sock)
        os.chmod(self.t.sockdir, 0o755)
        with self.assertRaises(agent_ingest.SocketRefused):
            agent_ingest.IngestServer(self.fleet, self.t.sock).start()

    def test_default_socket_path(self):
        old = os.environ.get("XDG_RUNTIME_DIR")
        try:
            os.environ["XDG_RUNTIME_DIR"] = "/run/user/1234"
            self.assertEqual(collector.default_socket_path(), "/run/user/1234/factory-monitor/mod.sock")
            del os.environ["XDG_RUNTIME_DIR"]
            self.assertTrue(collector.default_socket_path().endswith("/.local/state/factory-monitor/mod.sock"))
        finally:
            if old is None:
                os.environ.pop("XDG_RUNTIME_DIR", None)
            else:
                os.environ["XDG_RUNTIME_DIR"] = old


if __name__ == "__main__":
    unittest.main()
