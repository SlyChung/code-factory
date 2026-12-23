"""The collector's HTTP surface: snapshot shape, SSE, Host/POST/traversal guards, and that serving writes
nothing. Servers are bound to 127.0.0.1:0 inside the test and torn down after."""
import http.client
import json
import os
import unittest

from _collector_support import (REPO, Clock, Http, Tree, agent_ingest, collector, ev, factory_site, hello, post, wait_for)

AGENT_KEYS = {"id", "name", "kind", "parent", "model", "state", "task", "tool", "tool_running", "context_pct", "context_tokens", "context_limit", "context_limit_kind", "last_update",
              "state_since", "waiting_message_id", "history",
              "session", "session_t0",     # v19.2 (A6): the agent's newest session (a subagent's row has none)
              "own_state"}                 # v21.5: that session's own loop
USAGE_KEYS = {"used_pct", "target_pct", "week_start", "reset_at", "burn_pct_per_h_3h", "series_hourly", "observed_at", "source",
              "read_by"}                       # v21.6 (K2)


def listing(*roots):
    out = {}
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", "node_modules")]
            for f in files + dirs:
                p = os.path.join(d, f)
                st = os.lstat(p)
                out[p] = (st.st_size, st.st_mtime_ns)
    return out


class Served(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()
        self.t.write_meter()
        self.t.write_status(stdout='{"schema": 1, "stats": {}}')
        self.app = self.t.app(clock=self.clock)
        self.ing = agent_ingest.IngestServer(self.app.fleet, self.t.sock)
        self.ing.start()
        self.addCleanup(self.ing.close)
        self.http = Http(self.app, ping_interval=0.3)
        self.addCleanup(self.http.close)


class Shape(Served):
    def test_snapshot_shape_matches_spec_3(self):
        st, snap = self.http.get_json("/api/snapshot")
        self.assertEqual(st, 200)
        self.assertEqual(set(snap), {"now", "factory", "agents", "usage", "mail", "data_stack", "sources", "reply",
                                     "alarm", "mail_edges", "halt"})  # v17.1: reply; v17.3: the watcher's alarm; v17.5: the mail graph; V20 (H5): the halt
        self.assertEqual(snap["mail_edges"], [])
        self.assertEqual([a["id"] for a in snap["agents"]], list(factory_site.SITE.roster))   # seeded, all offline
        self.assertEqual({a["state"] for a in snap["agents"]}, {"offline"})
        self.assertEqual(snap["mail"], [])
        self.assertEqual(set(snap["usage"]), USAGE_KEYS)
        self.assertEqual(snap["usage"]["target_pct"], 87)
        self.assertEqual(snap["data_stack"], {"schema": 1, "stats": {}})
        self.assertEqual(snap["sources"], {"usage": {"ok": True, "source": "meter"}, "data_stack": {"ok": True},
                                           "agents": {"ok": False, "error": "no mod connected"}})
        self.assertRegex(snap["now"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertRegex(snap["usage"]["reset_at"], r"[+-]\d\d:\d\d$")
        for p in snap["usage"]["series_hourly"]:
            self.assertEqual(set(p), {"t", "used_pct", "source"})

    def test_agent_objects_match_spec_3_2(self):
        self.assertEqual(post(self.t.sock, hello("orchestrator", "Opus"), ev("state", state="waiting"),
                              ev("subagent_start", subagent="s", name="label_threads")), 204)
        self.assertTrue(wait_for(lambda: len(self.app.fleet.agents()) == len(factory_site.SITE.roster) + 1))
        _, snap = self.http.get_json("/api/snapshot")
        a = next(x for x in snap["agents"] if x["id"] == "orchestrator")
        sub = next(x for x in snap["agents"] if x["kind"] == "subagent")
        self.assertEqual(set(a), AGENT_KEYS)
        self.assertEqual(set(sub), AGENT_KEYS - {"session", "session_t0", "own_state"})
        self.assertEqual((a["kind"], a["state"], a["id"]), ("core", "waiting", "orchestrator"))
        self.assertEqual(snap["agents"][snap["agents"].index(a) + 1], sub)       # a subagent follows its parent
        self.assertEqual((sub["id"], sub["kind"], sub["parent"]), ("orchestrator/label_threads", "subagent", "orchestrator"))
        for key in ("last_update", "state_since"):
            self.assertRegex(a[key], r"[+-]\d\d:\d\d$")
        self.assertEqual(set(a["history"]), {"segments", "tool_calls"})
        self.assertEqual(snap["sources"]["agents"], {"ok": True, "sessions": 1, "dropped": 0})

    def test_unavailable_usage_and_data_stack(self):
        os.unlink(self.t.meter)
        self.t.write_status(exit_code=2)
        self.app.data_src.fetched = None
        _, snap = self.http.get_json("/api/snapshot")
        self.assertIsNone(snap["usage"])
        self.assertIsNone(snap["data_stack"])
        self.assertEqual(snap["sources"]["usage"], {"ok": False, "error": "no meter file"})
        self.assertEqual(snap["sources"]["data_stack"], {"ok": False, "error": "exit status 2"})
        st, body = self.http.get_json("/api/data-stack")
        self.assertEqual((st, body), (503, {"ok": False, "error": "exit status 2"}))

    def test_data_stack_endpoint_is_the_document(self):
        text = '{"z": 1, "a": {"y": [1, 2], "b": null}}'
        self.t.write_status(stdout=text)
        self.app.data_src.fetched = None
        st, _, raw = self.http.request("GET", "/api/data-stack")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw), json.loads(text))
        self.assertEqual(list(json.loads(raw)), ["z", "a"])

    def test_no_cors_headers_and_content_types(self):
        for path in ("/api/snapshot", "/", "/api/data-stack"):
            st, h, _ = self.http.request("GET", path, headers={"Origin": "http://evil.example"})
            self.assertEqual(st, 200)
            self.assertFalse([k for k in h if k.startswith("access-control")], path)
        self.assertEqual(self.http.request("GET", "/api/snapshot")[1]["content-type"], "application/json; charset=utf-8")
        self.assertEqual(self.http.request("GET", "/")[1]["content-type"], "text/html; charset=utf-8")

    def test_binds_loopback_only(self):
        self.assertEqual(self.http.srv.server_address[0], "127.0.0.1")
        self.assertEqual(collector.HOST, "127.0.0.1")

    def test_real_static_dir_is_served_by_default(self):
        app = collector.App(self.t.meter, status_argv=[], clock=self.clock)
        self.assertEqual(app.static, os.path.join(REPO, "static"))
        h = Http(app)
        self.addCleanup(h.close)
        st, hdr, body = h.request("GET", "/static/app.js")
        self.assertEqual(st, 200)
        self.assertIn("javascript", hdr["content-type"])
        self.assertEqual(h.request("GET", "/")[0], 200)
        self.assertEqual(h.request("GET", "/static/tokens.css")[2], open(os.path.join(REPO, "static", "tokens.css"), "rb").read())


class Guards(Served):
    def test_host_header(self):
        p = self.http.port
        for host in ("localhost:%d" % p, "127.0.0.1:%d" % p, "LOCALHOST:%d" % p):
            self.assertEqual(self.http.request("GET", "/api/snapshot", host=host)[0], 200, host)
        for host in ("evil.example:%d" % p, "evil.example", "localhost", "127.0.0.1", "localhost:%d" % (p + 1),
                     "127.0.0.1.evil.example:%d" % p, "[::1]:%d" % p, "", None):
            self.assertEqual(self.http.request("GET", "/api/snapshot", host=host)[0], 421, repr(host))
        self.assertEqual(self.http.request("GET", "/events", host="evil.example")[0], 421)
        self.assertEqual(self.http.request("POST", "/api/mail/x/handled", host="evil.example")[0], 421)

    def test_post_disabled_by_default(self):
        st, _, body = self.http.request("POST", "/api/mail/msg-1/handled", body=b'{"handled": true}')
        self.assertEqual((st, json.loads(body)), (403, {"error": "handled POST is disabled"}))
        self.assertEqual(self.http.request("POST", "/api/snapshot", body=b"{}")[0], 405)
        self.assertEqual(self.http.request("POST", "/", body=b"{}")[0], 405)

    def test_post_enabled_answers_404_for_every_id(self):
        app = self.t.app(clock=self.clock, handled_enabled=True)
        h = Http(app)
        self.addCleanup(h.close)
        for mid in ("msg-0412", "x", "0"):
            st, _, body = h.request("POST", "/api/mail/%s/handled" % mid, body=b'{"handled": true}')
            self.assertEqual((st, json.loads(body)), (404, {"error": "unknown message id"}), mid)
        st, _, _ = h.request("POST", "/api/mail/x/handled", headers={"Origin": "http://evil.example"}, body=b"{}")
        self.assertEqual(st, 403)
        self.assertEqual(h.get_json("/api/snapshot")[1]["mail"], [])

    def test_other_methods_and_paths(self):
        for m in ("PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
            self.assertEqual(self.http.request(m, "/api/snapshot")[0], 405, m)
        for p in ("/nope", "/api", "/api/mail", "/api/snapshot/x", "/static/", "/static/missing.js", "/events/x"):
            self.assertEqual(self.http.request("GET", p)[0], 404, p)

    def test_traversal_refused(self):
        secret = os.path.join(self.t.root, "secret.txt")
        with open(secret, "w") as h:
            h.write("S")
        os.symlink(secret, os.path.join(self.t.static, "link.txt"))
        for p in ("/static/../secret.txt", "/static/%2e%2e/secret.txt", "/static/..%2fsecret.txt", "/static/a/../../secret.txt",
                  "/static/link.txt", "/static//etc/passwd", "/static/%00", "/static/..%5csecret.txt", "/static/\\..\\secret.txt"):
            st, _, body = self.http.request("GET", p)
            self.assertIn(st, (400, 404), p)
            self.assertNotIn(b"S", body[:1] if body == b"S" else b"")
        self.assertEqual(self.http.request("GET", "/static/index.html")[0], 200)


class Sse(Served):
    def open_stream(self):
        c = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        c.putrequest("GET", "/events", skip_host=True)
        c.putheader("Host", "localhost:%d" % self.http.port)
        c.putheader("Cookie", self.http.cookie)
        c.endheaders()
        r = c.getresponse()
        self.addCleanup(c.close)
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream; charset=utf-8")
        return r

    def read_event(self, r, want=None, limit=40):
        """-> (event, data) of the next event (or the next `want`); comment lines are returned as ('ping', None)."""
        name = None
        for _ in range(limit * 3):
            line = r.fp.readline().decode("utf-8").rstrip("\n")
            if line.startswith(":"):
                if want in (None, "ping"):
                    return "ping", None
            elif line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: ") and name is not None:
                if want in (None, name):
                    return name, json.loads(line[6:])
                name = None
        self.fail("event %r not seen" % want)

    def test_ingest_line_arrives_as_agent_and_tool_call_events(self):
        r = self.open_stream()
        self.assertEqual(post(self.t.sock, hello("inspector", "Opus")), 204)
        name, a = self.read_event(r, "agent")
        self.assertEqual((a["id"], a["kind"], a["state"]), ("inspector", "core", "idle"))
        post(self.t.sock, ev("state", state="working"), ev("tool", tool="Bash"))
        _, a = self.read_event(r, "agent")
        self.assertEqual(a["state"], "working")
        _, tc = self.read_event(r, "tool_call")
        self.assertEqual((tc["id"], tc["tool"]), ("inspector", "Bash"))
        self.assertRegex(tc["t"], r"[+-]\d\d:\d\d$")
        post(self.t.sock, ev("subagent_start", subagent="q", name="sweep"))
        while True:
            _, s = self.read_event(r, "agent")
            if s["id"] == "inspector/sweep":
                break
        post(self.t.sock, ev("bye"))
        _, gone = self.read_event(r, "agent_removed")
        self.assertEqual(gone, {"id": "inspector/sweep"})

    def test_poll_pushes_usage_data_stack_and_sources(self):
        r = self.open_stream()
        self.app.poll_once()
        got = {}
        for _ in range(3):
            n, d = self.read_event(r)
            got[n] = d
        self.assertEqual(set(got), {"usage", "data_stack", "sources"})
        self.assertEqual(got["usage"]["used_pct"], 15.8)
        self.assertEqual(got["data_stack"], {"schema": 1, "stats": {}})
        self.t.write_meter(used=16.5)
        self.app.poll_once()
        self.assertEqual(self.read_event(r, "usage")[1]["used_pct"], 16.5)

    def test_ping_comment_line(self):
        r = self.open_stream()
        self.assertEqual(self.read_event(r, "ping")[0], "ping")

    def test_a_slow_client_is_cut_off_not_buffered_forever(self):
        sub = self.app.subscribe()
        for i in range(collector.SUBSCRIBER_QUEUE + 5):
            self.app.broadcast("agent", {"id": "x", "i": i})
        self.assertTrue(sub.lost)
        self.assertEqual(sub.q.qsize(), collector.SUBSCRIBER_QUEUE)


class NoWrites(Served):
    def test_serving_writes_nothing(self):
        before = listing(REPO, self.t.meter_dir, self.t.static)
        self.http.get_json("/api/snapshot")
        self.http.request("GET", "/")
        self.http.request("GET", "/static/app.js")
        self.http.request("GET", "/api/data-stack")
        self.http.request("POST", "/api/mail/x/handled", body=b"{}")
        self.http.request("GET", "/static/../x")
        self.app.poll_once()
        post(self.t.sock, hello(), ev("tool", tool="Bash"), b"junk")
        post(self.t.sock, ev("bye"))
        self.assertEqual(self.app.fleet.agents()[0]["state"], "offline")
        self.assertEqual(listing(REPO, self.t.meter_dir, self.t.static), before)


if __name__ == "__main__":
    unittest.main()
