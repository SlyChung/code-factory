import http.client
import json
import os
import socket
import sys
import threading
import time
import unittest

sys.dont_write_bytecode = True  # the test must not leave __pycache__ behind

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import serve_sample  # noqa: E402

SNAP = os.path.join(ROOT, "design", "fleet-monitor-handoff", "sample-snapshot.json")


class ServeSampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = serve_sample.make_server(0)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)

    def get(self, path, method="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request(method, path)
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def test_bound_to_loopback_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_snapshot_equals_file(self):
        status, body = self.get("/api/snapshot")
        self.assertEqual(status, 200)
        with open(SNAP, "rb") as f:
            raw = f.read()
        self.assertEqual(body, raw)
        self.assertEqual(json.loads(body), json.loads(raw))

    def test_root_is_index_html(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        with open(os.path.join(ROOT, "static", "index.html"), "rb") as f:
            self.assertEqual(body, f.read())

    def test_static_assets(self):
        for p in ("/static/app.js", "/static/logic.js", "/static/app.css", "/static/tokens.css", "/static/fonts/plex.css"):
            self.assertEqual(self.get(p)[0], 200, p)

    def test_traversal_refused(self):
        for p in ("/static/../../etc/passwd", "/static/../README.md", "/static/%2e%2e/README.md",
                  "/static/..%2f..%2fetc/passwd", "/static/%2e%2e%2f%2e%2e%2fetc%2fpasswd",
                  "/static//etc/passwd", "/static/..\\README.md", "/../etc/passwd",
                  "/static/fonts/../../design/README.md"):
            status, body = self.get(p)
            self.assertIn(status, (400, 404), p)
            self.assertNotIn(b"root:", body, p)
            self.assertNotIn(b"Fleet Monitor", body, p)

    def test_unknown_paths_and_methods(self):
        self.assertEqual(self.get("/events/extra")[0], 404)  # /events itself is the SSE stream (class below)
        self.assertEqual(self.get("/static/nope.js")[0], 404)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("POST", "/api/mail/msg-0412/handled", body="{}")
        self.assertEqual(c.getresponse().status, 405)
        c.close()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("POST", "/events", body="{}")
        self.assertEqual(c.getresponse().status, 405)
        c.close()


def open_stream(port, timeout=5):
    """GET /events on a raw socket. Returns (socket, file, status line, headers dict)."""
    s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    s.sendall(b"GET /events HTTP/1.1\r\nHost: localhost\r\nAccept: text/event-stream\r\n\r\n")
    f = s.makefile("rb")
    status = f.readline().decode("ascii").strip()
    headers = {}
    while True:
        line = f.readline().decode("ascii").strip()
        if not line:
            break
        k, v = line.split(":", 1)
        headers[k.strip().lower()] = v.strip()
    return s, f, status, headers


def read_message(f):
    """Lines up to the blank line that ends one SSE message, comments included, decoded."""
    lines = []
    while True:
        line = f.readline()
        if not line:
            return lines
        line = line.decode("utf-8").rstrip("\n")
        if line == "":
            if lines:
                return lines
            continue
        lines.append(line)


def parse_event(lines):
    """-> (event name, parsed JSON data); asserts the framing is exactly one event: line and one data: line."""
    assert len(lines) == 2, lines
    assert lines[0].startswith("event: "), lines
    assert lines[1].startswith("data: "), lines
    return lines[0][len("event: "):], json.loads(lines[1][len("data: "):])


class EventsTest(unittest.TestCase):
    def serve(self, **kw):
        srv = serve_sample.make_server(0, **kw)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(self._stop, srv, t)
        return srv

    @staticmethod
    def _stop(srv, t):
        srv.shutdown()
        srv.server_close()
        t.join(5)

    def test_stream_headers_and_first_scripted_event(self):
        srv = self.serve(replay_interval=0.05)
        s, f, status, headers = open_stream(srv.server_address[1])
        self.addCleanup(s.close)
        self.assertTrue(status.startswith("HTTP/1.") and status.endswith("200 OK"), status)
        self.assertEqual(headers["content-type"].split(";")[0], "text/event-stream")
        self.assertEqual(headers["cache-control"], "no-store")
        event, data = parse_event(read_message(f))
        self.assertEqual(event, "tool_call")           # the first step of the script
        self.assertEqual(set(data), {"id", "t", "tool"})
        self.assertEqual(data["id"], "pipelines/gmail_ingest")
        sample = serve_sample.load_sample()
        self.assertTrue(data["t"] > sample["now"] or data["t"][:10] == sample["now"][:10])  # sample.now-relative, same offset
        self.assertTrue(data["t"].endswith("-04:00"))
        event2, data2 = parse_event(read_message(f))   # and the agent update that goes with it
        self.assertEqual(event2, "agent")
        self.assertEqual(data2["id"], data["id"])
        self.assertEqual(data2["tool"], data["tool"])
        self.assertIn(data["t"], data2["history"]["tool_calls"])

    def test_script_covers_every_event_type_and_the_scripted_changes(self):
        sample = serve_sample.load_sample()
        steps = serve_sample.build_script(sample)
        stamp = "2026-10-09T09:05:00-04:00"
        events = [e for step in steps for e in step(stamp)]
        self.assertEqual({n for n, _ in events}, {"agent", "agent_removed", "tool_call", "usage", "mail"})
        by_id = {}
        for n, d in events:
            if n == "agent":
                by_id.setdefault(d["id"], []).append(d)
        old = {a["id"]: a for a in sample["agents"]}
        # a tool change, task.done incrementing, context_pct crossing 70
        self.assertNotEqual(by_id["pipelines/gmail_ingest"][0]["tool"], old["pipelines/gmail_ingest"]["tool"])
        self.assertEqual(by_id["pipelines/attachment_store"][0]["task"]["done"], old["pipelines/attachment_store"]["task"]["done"] + 1)
        self.assertLess(old["pipelines"]["context_pct"], 70)
        self.assertGreaterEqual(by_id["pipelines"][0]["context_pct"], 70)
        # working -> waiting and back
        self.assertEqual([a["state"] for a in by_id["inspector"][:2]], ["waiting", "working"])
        # a subagent appears under pipelines (new id) and is then removed
        new_id = serve_sample.NEW_SUBAGENT_ID
        self.assertNotIn(new_id, old)
        first = by_id[new_id][0]
        self.assertEqual((first["kind"], first["parent"]), ("subagent", "pipelines"))
        names = [n for n, _ in events]
        self.assertLess(names.index("agent"), names.index("agent_removed"))
        self.assertIn(("agent_removed", {"id": new_id}), events)
        # usage and a new mail (an id the sample does not have)
        self.assertNotEqual([d for n, d in events if n == "usage"][0]["used_pct"], sample["usage"]["used_pct"])
        mail = [d for n, d in events if n == "mail"][0]
        self.assertNotIn(mail["id"], [m["id"] for m in sample["mail"]])
        self.assertFalse(mail["handled"])
        # the last step restores what the loop changed, so the next loop starts from the sample
        last = {d["id"]: d for n, d in steps[-1](stamp) if n == "agent"}
        for aid in ("pipelines/gmail_ingest", "pipelines/attachment_store", "pipelines", "inspector"):
            for key in ("tool", "context_pct", "state", "task", "state_since"):
                self.assertEqual(last[aid][key], old[aid][key], (aid, key))

    def test_script_is_deterministic_and_the_sample_is_not_touched(self):
        sample = serve_sample.load_sample()
        before = json.dumps(sample, sort_keys=True)
        a = [e for step in serve_sample.build_script(sample) for e in step("2026-10-09T09:05:00-04:00")]
        b = [e for step in serve_sample.build_script(sample) for e in step("2026-10-09T09:05:00-04:00")]
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(json.dumps(sample, sort_keys=True), before)

    def test_replay_clock_is_sample_now_plus_elapsed(self):
        ticks = iter([100.0, 107.4])
        r = serve_sample.Replay({"now": "2026-10-09T09:01:42-04:00"}, clock=lambda: next(ticks))
        self.assertEqual(r.now_iso(), "2026-10-09T09:01:49-04:00")

    def test_quiet_before_the_first_event_then_ping_comments(self):
        srv = self.serve(replay_interval=60, ping_interval=0.05)
        s, f, status, headers = open_stream(srv.server_address[1])
        self.addCleanup(s.close)
        self.assertEqual(read_message(f), [": ping"])  # nothing scripted yet (60 s quiet), only the keep-alive comment

    def test_events_are_framed_and_every_data_line_is_json(self):
        srv = self.serve(replay_interval=0.02)
        s, f, _, _ = open_stream(srv.server_address[1])
        self.addCleanup(s.close)
        seen = set()
        for _ in range(40):
            lines = read_message(f)
            if lines[0].startswith(":"):
                continue
            name, data = parse_event(lines)
            self.assertIsInstance(data, dict)
            seen.add(name)
        self.assertEqual(seen, {"agent", "agent_removed", "tool_call", "usage", "mail"})

    def test_client_disconnect_does_not_crash_the_server(self):
        srv = self.serve(replay_interval=0.02)
        port = srv.server_address[1]
        for _ in range(3):
            s, f, _, _ = open_stream(port)
            parse_event(read_message(f))
            s.close()                                   # drop the stream mid-replay
        time.sleep(0.3)                                 # the server writes into the dead sockets meanwhile
        self.assertEqual(srv.errors, [])
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)   # and it still serves
        c.request("GET", "/api/snapshot")
        self.assertEqual(c.getresponse().status, 200)
        c.close()
        s, f, status, _ = open_stream(port)
        self.addCleanup(s.close)
        self.assertTrue(status.endswith("200 OK"))
        parse_event(read_message(f))

    def test_two_clients_get_independent_replays(self):
        srv = self.serve(replay_interval=0.05)
        a = open_stream(srv.server_address[1])
        b = open_stream(srv.server_address[1])
        self.addCleanup(a[0].close)
        self.addCleanup(b[0].close)
        self.assertEqual(parse_event(read_message(a[1]))[0], "tool_call")
        self.assertEqual(parse_event(read_message(b[1]))[0], "tool_call")

    def test_server_close_ends_open_streams(self):
        srv = serve_sample.make_server(0, replay_interval=60)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        s, f, _, _ = open_stream(srv.server_address[1])
        self.addCleanup(s.close)
        srv.shutdown()
        srv.server_close()
        t.join(5)
        s.settimeout(5)
        self.assertEqual(f.read(), b"")                  # the stream was ended by the server, not left hanging


if __name__ == "__main__":
    unittest.main()
