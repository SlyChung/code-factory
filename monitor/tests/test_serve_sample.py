import datetime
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
import factory_site  # noqa: E402  (collector/ is on sys.path via serve_sample)

SNAP = os.path.join(ROOT, "samples", "fleet-monitor-handoff", "sample-snapshot.json")
S = serve_sample   # the samples' agents by place: S.TRADE_A, S.TRADE_B, S.MEMORY_A, ...
_before = None


def setUpModule():
    """The dev server runs the collector's code with the samples' own factory (as its main() does)."""
    global _before
    _before = factory_site.SITE
    factory_site.use(serve_sample.sample_site())


def tearDownModule():
    factory_site.use(_before)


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
        self.assertEqual(body, serve_sample.with_factory(raw))   # the file byte for byte, then the factory block
        doc = json.loads(body)
        self.assertEqual({k: v for k, v in doc.items() if k not in ("mail_edges", "here")},
                         dict(json.loads(raw), factory=serve_sample.sample_site().block()))

    def test_the_mail_graph_has_sample_links(self):
        """The review of #26 (item 4): the sample server sends a few mail_edges in the toy factory's names, so the
        Mail screen's graph can be seen without a factory: one unread, one older than mail_old_hours, one two-way."""
        doc = json.loads(self.get("/api/snapshot")[1])
        edges = doc["mail_edges"]
        names = {r["name"] for r in doc["factory"]["roster"]} | {doc["factory"]["owner"]["mailbox"]}
        self.assertGreaterEqual(len(edges), 3)
        self.assertTrue(all(e["from"] in names and e["to"] in names for e in edges))
        self.assertTrue(any(e["unread"] for e in edges), "one unread")
        now = datetime.datetime.fromisoformat(doc["now"])
        self.assertTrue(any(now - datetime.datetime.fromisoformat(e["oldest"]) > datetime.timedelta(hours=24) for e in edges),
                        "one older than mail_old_hours")
        pairs = {(e["from"], e["to"]) for e in edges}
        self.assertTrue(any((b, a) in pairs for a, b in pairs), "one two-way")
        for e in edges:
            self.assertEqual(e["count"], len(e["letters"]))
            self.assertEqual(set(e["letters"][0]), {"t", "unread", "owed"})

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
                  "/static/fonts/../../samples/fleet-monitor-handoff/sample-snapshot.json"):
            status, body = self.get(p)
            self.assertIn(status, (400, 404), p)
            self.assertNotIn(b"root:", body, p)
            self.assertNotIn(b"Fleet Monitor", body, p)

    def test_unknown_paths_and_methods(self):
        self.assertEqual(self.get("/events/extra")[0], 404)  # /events itself is the SSE stream (class below)
        self.assertEqual(self.get("/static/nope.js")[0], 404)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("POST", "/api/mail/msg-0412/handled", body="{}")  # step 5: the route exists but is disabled by default
        self.assertEqual(c.getresponse().status, 403)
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
        self.assertEqual(data["id"], S.TRADE_A + "/gmail_ingest")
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
        self.assertNotEqual(by_id[S.TRADE_A + "/gmail_ingest"][0]["tool"], old[S.TRADE_A + "/gmail_ingest"]["tool"])
        self.assertEqual(by_id[S.TRADE_A + "/attachment_store"][0]["task"]["done"], old[S.TRADE_A + "/attachment_store"]["task"]["done"] + 1)
        self.assertLess(old[S.TRADE_A]["context_pct"], 70)
        self.assertGreaterEqual(by_id[S.TRADE_A][0]["context_pct"], 70)
        # working -> waiting and back
        self.assertEqual([a["state"] for a in by_id["inspector"][:2]], ["waiting", "working"])
        # a subagent appears under the first trade (new id) and is then removed
        new_id = serve_sample.NEW_SUBAGENT_ID
        self.assertNotIn(new_id, old)
        first = by_id[new_id][0]
        self.assertEqual((first["kind"], first["parent"]), ("subagent", S.TRADE_A))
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
        for aid in (S.TRADE_A + "/gmail_ingest", S.TRADE_A + "/attachment_store", S.TRADE_A, "inspector"):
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


def post(port, path, body=None, raw=None, headers=None):
    """POST with a JSON body (or raw bytes). Returns (status, parsed JSON or None)."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        data = raw if raw is not None else json.dumps(body).encode("utf-8")
        h = {"Content-Type": "application/json"}
        h.update(headers or {})
        c.request("POST", path, body=data, headers=h)
        r = c.getresponse()
        payload = r.read()
        try:
            return r.status, json.loads(payload)
        except ValueError:
            return r.status, None
    finally:
        c.close()


def snapshot(port):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request("GET", "/api/snapshot")
        return c.getresponse().read()
    finally:
        c.close()


class HandledPostTest(unittest.TestCase):
    def serve(self, **kw):
        srv = serve_sample.make_server(0, **kw)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(EventsTest._stop, srv, t)
        return srv

    def mail(self, port, msg_id):
        return [m for m in json.loads(snapshot(port))["mail"] if m["id"] == msg_id][0]

    def test_disabled_by_default_answers_403_and_changes_nothing(self):
        with open(SNAP, "rb") as f:
            raw = serve_sample.with_factory(f.read())
        srv = self.serve()
        self.assertFalse(srv.handled_enabled)
        port = srv.server_address[1]
        self.assertEqual(post(port, "/api/mail/msg-0412/handled", {"handled": True}),
                         (403, {"error": "handled POST is disabled"}))
        # also for ids and bodies that would otherwise be 404 / 400: nothing is validated or read while disabled
        self.assertEqual(post(port, "/api/mail/nope/handled", {"handled": True})[0], 403)
        self.assertEqual(post(port, "/api/mail/msg-0412/handled", raw=b"not json")[0], 403)
        self.assertEqual(snapshot(port), raw)
        self.assertEqual(srv.errors, [])

    def test_enabled_returns_updated_message_and_snapshot_reflects_it(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        before = self.mail(port, "msg-0412")
        self.assertFalse(before["handled"])
        status, msg = post(port, "/api/mail/msg-0412/handled", {"handled": True})
        self.assertEqual(status, 200)
        self.assertEqual(msg["id"], "msg-0412")
        self.assertTrue(msg["handled"])
        self.assertRegex(msg["handled_at"], r"^2026-10-09T\d\d:\d\d:\d\d-04:00$")
        self.assertEqual({k: v for k, v in msg.items() if k not in ("handled", "handled_at")},
                         {k: v for k, v in before.items() if k not in ("handled", "handled_at")})
        after = self.mail(port, "msg-0412")
        self.assertEqual(after, msg)
        # every other message is untouched
        base = {m["id"]: m for m in serve_sample.load_sample()["mail"]}
        for m in json.loads(snapshot(port))["mail"]:
            if m["id"] != "msg-0412":
                self.assertEqual(m, base[m["id"]])
        # and back
        status, msg = post(port, "/api/mail/msg-0412/handled", {"handled": False})
        self.assertEqual((status, msg["handled"], msg["handled_at"]), (200, False, None))
        self.assertEqual(self.mail(port, "msg-0412"), before)
        self.assertEqual(srv.errors, [])

    def test_the_sample_file_is_never_written(self):
        with open(SNAP, "rb") as f:
            raw = f.read()
        mtime = os.stat(SNAP).st_mtime_ns
        srv = self.serve(handled_enabled=True)
        post(srv.server_address[1], "/api/mail/msg-0412/handled", {"handled": True})
        with open(SNAP, "rb") as f:
            self.assertEqual(f.read(), raw)
        self.assertEqual(os.stat(SNAP).st_mtime_ns, mtime)

    def test_a_connected_events_client_receives_the_mail_event(self):
        srv = self.serve(handled_enabled=True, replay_interval=60)
        port = srv.server_address[1]
        a = open_stream(port)
        b = open_stream(port)
        self.addCleanup(a[0].close)
        self.addCleanup(b[0].close)
        time.sleep(0.3)  # let both handlers subscribe
        status, msg = post(port, "/api/mail/msg-0415/handled", {"handled": True})
        self.assertEqual(status, 200)
        for s, f, _, _ in (a, b):
            s.settimeout(5)
            name, data = parse_event(read_message(f))
            self.assertEqual(name, "mail")
            self.assertEqual(data, msg)
            self.assertTrue(data["handled"])

    def test_no_event_when_disabled_or_rejected(self):
        srv = self.serve(replay_interval=60)
        port = srv.server_address[1]
        s, f, _, _ = open_stream(port)
        self.addCleanup(s.close)
        time.sleep(0.2)
        post(port, "/api/mail/msg-0415/handled", {"handled": True})
        s.settimeout(0.8)
        with self.assertRaises(OSError):
            read_message(f)  # nothing arrives within the timeout

    def test_unknown_id_is_404(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        for bad in ("msg-9999", "x", "..", "msg-0412%2Fx"):
            self.assertIn(post(port, "/api/mail/%s/handled" % bad, {"handled": True})[0], (400, 404), bad)
        self.assertEqual(post(port, "/api/mail/msg-9999/handled", {"handled": True})[0], 404)
        self.assertEqual(post(port, "/api/mail//handled", {"handled": True})[0], 405)
        self.assertEqual(post(port, "/api/mail/msg-0412", {"handled": True})[0], 405)

    def test_bad_bodies_are_400(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        p = "/api/mail/msg-0412/handled"
        for raw in (b"", b"not json", b"\xff\xfe", b"[]", b"null", b"true", b"{}", b'{"handled": "yes"}', b'{"handled": 1}',
                    b'{"handled": null}', b'{"handled": 0}'):
            self.assertEqual(post(srv.server_address[1], p, raw=raw)[0], 400, raw)
        self.assertFalse(self.mail(port, "msg-0412")["handled"])  # none of them changed anything

    def test_body_over_1kb_is_413(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        p = "/api/mail/msg-0412/handled"
        big = json.dumps({"handled": True, "pad": "x" * 1100}).encode()
        self.assertEqual(post(port, p, raw=big)[0], 413)
        edge = json.dumps({"handled": True, "pad": "x" * (1024 - 30)}).encode()
        self.assertLessEqual(len(edge), 1024)
        self.assertEqual(post(port, p, raw=edge)[0], 200)
        self.assertEqual(srv.errors, [])

    def test_other_post_paths_stay_405_and_get_is_unaffected(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        self.assertEqual(post(port, "/events", {"handled": True})[0], 405)
        self.assertEqual(post(port, "/api/snapshot", {"handled": True})[0], 405)
        self.assertEqual(post(port, "/static/../x", {})[0], 405)

    def test_restart_restores_the_sample_state(self):
        srv = self.serve(handled_enabled=True)
        post(srv.server_address[1], "/api/mail/msg-0412/handled", {"handled": True})
        self.assertTrue(self.mail(srv.server_address[1], "msg-0412")["handled"])
        srv2 = self.serve(handled_enabled=True)
        with open(SNAP, "rb") as f:
            # v17.1 (K5): a server with Handled on carries the Reply box's block too
            self.assertEqual(snapshot(srv2.server_address[1]), serve_sample.with_factory(f.read(), reply=True))

    def test_replayed_mail_can_be_marked_and_stays_marked_across_loops(self):
        srv = self.serve(handled_enabled=True)
        port = srv.server_address[1]
        self.assertEqual(post(port, "/api/mail/%s/handled" % serve_sample.NEW_MAIL_ID, {"handled": True})[0], 404)  # not seen yet
        steps = serve_sample.build_script(srv.sample)
        ev = [e for step in steps for e in step("2026-10-09T09:05:00-04:00") if e[0] == "mail"][0][1]
        srv.register_mail(ev)
        status, msg = post(port, "/api/mail/%s/handled" % serve_sample.NEW_MAIL_ID, {"handled": True})
        self.assertEqual((status, msg["handled"]), (200, True))
        again = srv.register_mail(ev)  # the next loop re-sends it as unhandled
        self.assertTrue(again["handled"])

    def test_still_loopback_only_and_traversal_refused(self):
        srv = self.serve(handled_enabled=True)
        self.assertEqual(srv.server_address[0], "127.0.0.1")
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
        c.request("GET", "/static/../tools/serve_sample.py")
        self.assertEqual(c.getresponse().status, 404)
        c.close()

    def test_enable_flag_is_off_by_default_on_the_command_line(self):
        import argparse
        import io
        import contextlib
        seen = {}
        orig = serve_sample.make_server

        class Stop(Exception):
            pass

        def fake(port, replay_interval, handled_enabled=False):
            seen["enabled"] = handled_enabled
            raise Stop()
        serve_sample.make_server = fake
        try:
            for argv, want in (([], False), (["--enable-handled"], True)):
                with self.assertRaises(Stop):
                    with contextlib.redirect_stdout(io.StringIO()):
                        serve_sample.main(argv)
                self.assertEqual(seen["enabled"], want)
        finally:
            serve_sample.make_server = orig


class SubagentScenarioTest(unittest.TestCase):
    """--scenario subagents: the subagent acceptance run, played through the real collector Fleet."""

    SUBS = (S.TRADE_A + "/Explore", S.TRADE_A + "/general-purpose")

    def serve(self, **kw):
        srv = serve_sample.make_server(0, **kw)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self.addCleanup(EventsTest._stop, srv, t)
        return srv

    def timeline(self):
        return serve_sample.build_subagent_scenario(serve_sample.load_sample())

    def test_acceptance_run(self):
        tl = self.timeline()
        spawn = next(t for t, e, d in tl if e == "tool_call" and d["tool"] == "Agent")
        rows = {}
        for t, e, d in tl:
            if e == "agent" and d["id"] in self.SUBS:
                rows.setdefault(d["id"], (t, d))
        # both rows appear, nested under the first trade, within 1 s of the spawn
        self.assertEqual(sorted(rows), sorted(self.SUBS))
        for t, d in rows.values():
            self.assertLess(t - spawn, 1.0)
            self.assertEqual((d["kind"], d["parent"], d["state"]), ("subagent", S.TRADE_A, "working"))
        # each row's task, tool and usage update on their own, and Lanes gets its tool ticks
        for sub in self.SUBS:
            mine = [d for t, e, d in tl if e == "agent" and d["id"] == sub]
            self.assertGreaterEqual(len({json.dumps(d["task"]) for d in mine}), 2, sub)
            self.assertGreaterEqual(len({d["tool"] for d in mine}), 2, sub)
            self.assertGreaterEqual(len({d.get("context_pct") for d in mine}), 2, sub)
            ticks = [d["tool"] for t, e, d in tl if e == "tool_call" and d["id"] == sub]
            self.assertGreaterEqual(len(ticks), 2, "Lanes ticks for " + sub)
            self.assertEqual(len(mine[-1]["history"]["tool_calls"]), len(ticks))
        # while its own loop is idle the parent reads working / Agent x2, and its tokens are its own
        parents = [d for t, e, d in tl if e == "agent" and d["id"] == S.TRADE_A]
        during = [d for d in parents if d["tool"] == "Agent ×2"]
        self.assertTrue(during and all(d["state"] == "working" for d in during))
        self.assertEqual({json.dumps(d["tokens"]) for d in parents if d.get("tokens")},
                         {json.dumps({"input": 52000, "output": 3100})})
        # one is interrupted first (the parent drops to Agent), then the other ends and the parent is idle
        removed = [(t, d["id"]) for t, e, d in tl if e == "agent_removed"]
        self.assertEqual(sorted(i for _, i in removed), sorted(self.SUBS))
        self.assertEqual(removed[0][1], S.TRADE_A + "/general-purpose")
        between = [d for t, e, d in tl if e == "agent" and d["id"] == S.TRADE_A and removed[0][0] <= t < removed[1][0]]
        self.assertTrue(between and all(d["tool"] == "Agent" and d["state"] == "working" for d in between))
        self.assertEqual(parents[-1]["state"], "idle")
        # the page's 8 s linger is unchanged by this work
        with open(os.path.join(ROOT, "static", "logic.js"), encoding="utf-8") as h:
            self.assertIn("var LINGER_MS = 8000;", h.read())

    def test_timeline_is_deterministic_scales_and_does_not_touch_the_sample(self):
        sample = serve_sample.load_sample()
        before = json.dumps(sample, sort_keys=True)
        a = serve_sample.build_subagent_scenario(sample)
        b = serve_sample.build_subagent_scenario(sample)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(json.dumps(sample, sort_keys=True), before)
        self.assertEqual([t for t, _, _ in a], sorted(t for t, _, _ in a))
        half = serve_sample.build_subagent_scenario(sample, 0.5)
        self.assertEqual([round(t * 2, 6) for t, _, _ in half], [round(t, 6) for t, _, _ in a])

    def test_streamed_over_http_in_order_and_ends_with_both_rows_removed(self):
        srv = self.serve(replay_interval=0.03, scenario="subagents")      # 1/100 of the nominal speed
        s, f, status, _ = open_stream(srv.server_address[1])
        self.addCleanup(s.close)
        self.assertTrue(status.endswith("200 OK"))
        seen, removed = [], []
        for _ in range(300):
            lines = read_message(f)
            if not lines or lines[0].startswith(":"):
                continue
            name, data = parse_event(lines)
            seen.append(name)
            if name == "agent_removed":
                removed.append(data["id"])
            if len(removed) == 2:
                break
        self.assertEqual(sorted(removed), sorted(self.SUBS))
        self.assertEqual(seen, [e for _, e, _ in self.timeline()][:len(seen)])

    def test_unknown_scenario_is_refused_and_the_flag_is_passed_through(self):
        with self.assertRaises(ValueError):
            serve_sample.make_server(0, scenario="nope")
        import contextlib
        import io
        seen = {}
        orig = serve_sample.make_server

        class Stop(Exception):
            pass

        def fake(port, replay_interval, handled_enabled=False, **kw):
            seen.update(kw)
            raise Stop()
        serve_sample.make_server = fake
        try:
            with self.assertRaises(Stop):
                with contextlib.redirect_stdout(io.StringIO()):
                    serve_sample.main(["--scenario", "subagents"])
        finally:
            serve_sample.make_server = orig
        self.assertEqual(seen, {"scenario": "subagents"})


class LongToolScenarioTest(unittest.TestCase):
    """--scenario long-tool (stage 1): one long tool call, played through the real collector Fleet."""

    def test_the_agent_runs_one_call_then_finishes(self):
        sample = serve_sample.load_sample()
        before = json.dumps(sample, sort_keys=True)
        tl = serve_sample.build_long_tool_scenario(sample)
        self.assertEqual(json.dumps(sample, sort_keys=True), before)
        second_trade = [(t, d) for t, e, d in tl if e == "agent" and d["id"] == S.TRADE_B]
        at_open = [d for t, d in second_trade if t <= 0][-1]
        self.assertEqual(at_open["state"], "working")
        self.assertEqual(at_open["tool_running"]["tool"], "Bash")
        now = datetime.datetime.fromisoformat(sample["now"])
        since = datetime.datetime.fromisoformat(at_open["tool_running"]["since"])
        last = datetime.datetime.fromisoformat(at_open["last_update"])
        self.assertEqual((now - since).total_seconds(), 130)
        self.assertGreater((now - last).total_seconds(), 60, "silent for over 60 s when the page opens")
        after = [d for t, d in second_trade if t > 0]
        self.assertIsNone(after[0]["tool_running"], "the call ends")
        self.assertEqual(after[-1]["state"], "idle")
        self.assertEqual([e for t, e, d in tl if e == "tool_call"], ["tool_call"], "one call, counted once")

    def test_the_flag_is_accepted(self):
        srv = serve_sample.make_server(0, scenario="long-tool")
        srv.server_close()



class ContextScenarioTest(unittest.TestCase):
    """--scenario context (stage 2): the sample's agents with tokens / limit built by the real collector Fleet."""

    def test_every_agent_gets_its_figures_and_nothing_else_changes(self):
        sample = serve_sample.load_sample()
        before = json.dumps(sample, sort_keys=True)
        tl = serve_sample.build_context_scenario(sample)
        self.assertEqual(json.dumps(sample, sort_keys=True), before)
        got = {d["id"]: d for t, e, d in tl if e == "agent"}
        self.assertEqual(sorted(got), sorted(a["id"] for a in sample["agents"]))
        self.assertEqual([got["vault"][k] for k in serve_sample.CONTEXT_KEYS], [64, 256000, 400000, "compaction"])
        self.assertEqual([got[S.TRADE_B + "/pdf_extract"][k] for k in serve_sample.CONTEXT_KEYS], [71, 284000, 400000, "compaction"])
        self.assertEqual([got[S.MEMORY_A][k] for k in serve_sample.CONTEXT_KEYS], [None, None, 500000, "compaction"])
        for a in sample["agents"]:
            rest = {k: v for k, v in got[a["id"]].items() if k not in serve_sample.CONTEXT_KEYS}
            self.assertEqual(rest, {k: v for k, v in a.items() if k not in serve_sample.CONTEXT_KEYS}, a["id"])

    def test_the_flag_is_accepted(self):
        serve_sample.make_server(0, scenario="context").server_close()



class LanesScenarioTest(unittest.TestCase):
    """v16.6 (K2): --scenario lanes sends the sample's agents once as `agent` events, each with the line its lane says it
    is on, built by the collector's own lane_line.build from invented inputs (the board sample's tasks and queue)."""

    def test_every_agent_gets_its_line_and_nothing_else_changes(self):
        import lane_line
        sample = serve_sample.load_sample()
        before = json.dumps(sample, sort_keys=True)
        tl = serve_sample.build_lanes_scenario(sample)
        self.assertEqual(json.dumps(sample, sort_keys=True), before)
        got = {d["id"]: d for t, e, d in tl if e == "agent"}
        self.assertEqual(sorted(got), sorted(a["id"] for a in sample["agents"]))
        for a in sample["agents"]:
            self.assertEqual(set(got[a["id"]]["on"]), set(lane_line.KEYS), a["id"])
            rest = {k: v for k, v in got[a["id"]].items() if k != "on"}
            self.assertEqual(rest, a, a["id"])
        on = {i: d["on"] for i, d in got.items()}
        self.assertEqual((on[S.TRADE_A]["task"], on[S.TRADE_A]["wo"], on[S.TRADE_A]["stage"]), ("p1-t10-builders", "wo16", "code"))
        self.assertEqual(on[S.TRADE_A]["activity"], "writing code")
        sub = next(a["id"] for a in sample["agents"] if a.get("parent") == S.TRADE_A)
        self.assertEqual(on[sub]["task"], "p1-t10-builders", "a subagent inherits its parent's task")
        self.assertEqual(on[S.TRADE_B]["letter"], {"slug": "old-test-list", "sender": S.TRADE_A})
        self.assertEqual(on["inspector"]["task"], "p1-t4-builders")
        self.assertIsNotNone(on[S.MEMORY_A]["idle_since"])

    def test_the_flag_is_accepted(self):
        serve_sample.make_server(0, scenario="lanes").server_close()


class HistoryEndpointTest(unittest.TestCase):
    """GET /api/history (stage 3): the v2 sample history in an in-memory collector HistoryStore."""

    @classmethod
    def setUpClass(cls):
        cls.srv = serve_sample.make_server(0, replay_interval=3600)
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        EventsTest._stop(cls.srv, cls.t)

    def get(self, query):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=5)
        c.request("GET", "/api/history?" + query)
        r = c.getresponse()
        body = json.loads(r.read().decode("utf-8"))
        c.close()
        return r.status, body

    def test_the_store_gives_back_sample_history_exactly(self):
        """Check the history storage against sample-history.json."""
        from urllib.parse import quote
        moved = self.srv.history_sample
        st, d = self.get("from=%s&to=%s&bin=15" % (quote(moved["from"]), quote(moved["to"])))
        self.assertEqual(st, 200)
        self.assertEqual((d["from"], d["to"], len(d["bins"])), (moved["from"], moved["to"], 96))
        with open(serve_sample.SAMPLE_HISTORY, encoding="utf-8") as h:
            sample = json.load(h)
        got = {a["id"]: a for a in d["agents"]}
        for a in sample["agents"]:
            b = got[serve_sample.RENAME.get(a["id"], a["id"])]
            self.assertEqual(b["calls"], a["calls"], a["id"])
            self.assertEqual(b["flags"], a["flags"], a["id"])
            self.assertEqual([s["state"] for s in b["segments"]], [s["state"] for s in a["segments"]], a["id"])
            self.assertEqual((b["kind"], b["model"]), (a["kind"], a["model"]))
        spec = {(g["parent"], g["name"]): g for g in d["specialists"]}
        for g in sample["specialists"]:
            b = spec[(serve_sample.RENAME.get(g["parent"], g["parent"]), g["name"])]
            self.assertEqual((b["calls"], b["flags"], b["runs"]), (g["calls"], g["flags"], g["runs"]), g["name"])
            self.assertEqual([r["outcome"] for r in b["run_list"]], [r["outcome"] for r in g["run_list"]])
        self.assertEqual(sorted(x["id"] for x in d["live"]),
                         [S.TRADE_B + "/pdf_extract", S.TRADE_A + "/attachment_store", S.TRADE_A + "/gmail_ingest"],
                         "the snapshot's live subagents")

    def test_the_lanes_spans_and_the_week(self):
        from urllib.parse import quote
        now = datetime.datetime.fromisoformat(self.srv.sample["now"])
        for hours, b, n in ((1, 1, 60), (6, 5, 72), (24, 15, 96)):
            st, d = self.get("from=%s&to=%s&bin=%d" % (quote((now - datetime.timedelta(hours=hours)).isoformat()),
                                                         quote(now.isoformat()), b))
            self.assertEqual((st, len(d["bins"])), (200, n))
            self.assertEqual(d["week"]["target_pct"], 87)
            self.assertIn("now", d)

    def test_bad_requests(self):
        for q in ("", "from=x&to=y&bin=1", "from=2026-10-09T08:00:00-04:00&to=2026-10-09T09:00:00-04:00&bin=3"):
            st, d = self.get(q)
            self.assertEqual(st, 400, q)



class HistoryMomentTest(unittest.TestCase):
    """--moment history and --history-week (stage 4)."""

    def test_the_snapshot_at_the_history_moment(self):
        srv = serve_sample.make_server(0, moment="history")
        try:
            snap = json.loads(srv.snapshot_bytes().decode("utf-8"))
        finally:
            srv.server_close()
        orig = serve_sample.load_sample()
        self.assertEqual(snap["now"], "2026-10-11T19:18:04-04:00")
        self.assertEqual((snap["usage"]["used_pct"], snap["usage"]["burn_pct_per_h_3h"], snap["usage"]["source"]), (47.9, 0.62, "meter"))
        self.assertEqual(snap["usage"]["week_start"], "2026-10-08T05:00:00-04:00")
        ts = lambda x: datetime.datetime.fromisoformat(x).timestamp()
        for a, b in zip(orig["agents"], snap["agents"]):
            self.assertEqual(a["state"], b["state"])
            self.assertEqual(ts(orig["now"]) - ts(a["last_update"]), ts(snap["now"]) - ts(b["last_update"]), a["id"])
        self.assertEqual(len(snap["mail"]), len(orig["mail"]))

    def test_the_default_moment_is_the_file_byte_for_byte(self):
        srv = serve_sample.make_server(0)
        try:
            with open(serve_sample.SNAPSHOT, "rb") as f:
                self.assertEqual(srv.snapshot_bytes(), serve_sample.with_factory(f.read()))
        finally:
            srv.server_close()
        with self.assertRaises(ValueError):
            serve_sample.make_server(0, moment="tomorrow")

    def test_the_synthetic_week_covers_7_days_with_the_reset(self):
        from urllib.parse import quote
        srv = serve_sample.make_server(0, moment="history", history_week=True)
        try:
            now = datetime.datetime.fromisoformat(srv.sample["now"])
            st, d = srv.history_doc("from=%s&to=%s&bin=60" % (quote((now - datetime.timedelta(days=7)).isoformat()), quote(now.isoformat())))
        finally:
            srv.server_close()
        self.assertEqual((st, len(d["bins"]), d["share_basis"]), (200, 168, "tokens"))
        resets = [p for p in d["usage"]["points"] if p["source"] == "reset"]
        self.assertEqual([p["t"] for p in resets], ["2026-10-08T05:00:00-04:00"])
        self.assertTrue(all(sum(a["calls"][:24]) > 0 for a in d["agents"] if a["id"] in ("vault", "inspector")))
        self.assertAlmostEqual(sum(a["usage_pts"] for a in d["agents"]) + sum(g["usage_pts"] for g in d["specialists"]),
                               d["usage"]["used_pts"], places=2)



class AwaitingSampleTest(unittest.TestCase):
    """--awaiting (item 7): the merged sample, and its owed spans in /api/history at the history moment."""

    def test_serves_the_merged_sample(self):
        srv = serve_sample.make_server(0, awaiting=True)
        try:
            snap = json.loads(srv.snapshot_bytes().decode("utf-8"))
        finally:
            srv.server_close()
        with open(serve_sample.AWAITING_SNAPSHOT, encoding="utf-8") as f:
            merged = json.load(f)
        merged.pop("_note")
        self.assertEqual(snap, dict(merged, factory=serve_sample.sample_site().block(),          # v17.5: the graph's
                                    mail_edges=serve_sample.sample_mail_edges(merged["now"])))      # sample links
        ag = {a["id"]: a for a in snap["agents"]}
        self.assertEqual([e["to"] for e in ag["orchestrator"]["awaiting"]], [serve_sample.sample_owner(), "vault"])
        self.assertEqual((ag[S.MEMORY_B]["kind"], [a["id"] for a in snap["agents"]][-2:]), ("memory", [S.MEMORY_A, S.MEMORY_B]))
        self.assertEqual(snap["sources"]["letters"]["ok"], True)

    def test_owed_spans_at_the_history_moment(self):
        from urllib.parse import quote
        srv = serve_sample.make_server(0, moment="history", history_week=True, awaiting=True)
        try:
            now = datetime.datetime.fromisoformat(srv.sample["now"])
            orch = [a for a in srv.sample["agents"] if a["id"] == "orchestrator"][0]
            st, d = srv.history_doc("from=%s&to=%s&bin=60" % (quote((now - datetime.timedelta(days=7)).isoformat()), quote(now.isoformat())))
        finally:
            srv.server_close()
        with open(serve_sample.OWED_HISTORY, encoding="utf-8") as f:
            owed = json.load(f)["owed"]
        self.assertEqual(st, 200)
        self.assertEqual(sorted((o["agent"], o["to"], o["since"], o["until"]) for o in d["owed"]),
                         sorted((o["agent"], o["to"], o["since"], o["until"]) for o in owed))   # same clock: a whole-minute shift of 0
        self.assertEqual([a["id"] for a in d["agents"]][-2:], [S.MEMORY_A, S.MEMORY_B])
        self.assertEqual(orch["awaiting"][0]["since"], "2026-10-11T18:06:04-04:00")   # moved with the snapshot: still 1h 12m old

    def test_without_awaiting_nothing_changes(self):
        srv = serve_sample.make_server(0, moment="history")
        try:
            self.assertNotIn(S.MEMORY_B, [r[0] for r in srv.history.db.execute("SELECT id FROM agents")])
            self.assertEqual(srv.history.db.execute("SELECT COUNT(*) FROM owed").fetchone()[0], 0)
        finally:
            srv.server_close()


class HealthEndpointTest(unittest.TestCase):
    """GET /api/health (mail health): the sample with full dates, and --moment health."""

    @classmethod
    def setUpClass(cls):
        cls.srv = serve_sample.make_server(0, replay_interval=3600, moment="health")
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        EventsTest._stop(cls.srv, cls.t)

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=5)
        c.request("GET", path)
        r = c.getresponse()
        body = json.loads(r.read().decode("utf-8"))
        c.close()
        return r.status, body

    def test_the_sample_with_full_dates(self):
        st, d = self.get("/api/health")
        self.assertEqual(st, 200)
        with open(serve_sample.HEALTH_SAMPLE, encoding="utf-8") as f:
            raw = json.load(f)
        self.assertEqual(len(d["days"]), len(raw["days"]))
        self.assertEqual((d["days"][0]["d"], d["days"][-1]["d"], d["days"][-1]["today"]), ("2026-09-07", "2026-10-12", True))
        self.assertTrue(all(len(r["d"]) == 10 for r in d["days"]))
        self.assertEqual([u["d"] for u in d["upgrades"]][0], "2026-10-12")
        self.assertEqual((d["wos"][0]["a"], d["wos"][0]["b"]), ("2026-09-29", "2026-09-30"))
        self.assertEqual((d["sample"], d["recomputed_at"]), (True, "2026-10-12T03:00:00-04:00"))
        # every other field of every day is the sample's own; only no-record days (0 open, 0 oldest) read null
        tenfold = [r["d"] for r in raw["days"] if r.get("wd") and not r.get("today")][-serve_sample.V17_11_OUTLIER]
        for a, b in zip(raw["days"], d["days"]):
            if a["d"] == tenfold:      # v17.11 (K8): the one day of ten times the median day's letter files
                wd = sorted(r["files"] for r in raw["days"] if r.get("wd") and not r.get("today"))
                self.assertEqual(b["files"], 10 * wd[len(wd) // 2])
                continue
            none = a["open"] == 0 and a["oldest"] == 0
            self.assertEqual((b["open"], b["oldest"]), (None, None) if none else (a["open"], a["oldest"]), a["d"])
            self.assertEqual({k: v for k, v in b.items() if k not in ("d", "open", "oldest")},
                             {k: v for k, v in a.items() if k not in ("d", "open", "oldest")})
        self.assertEqual(d["days"][-1]["open"], 9)

    def test_a_date_range(self):
        st, d = self.get("/api/health?from=2026-10-01&to=2026-10-05")
        self.assertEqual(st, 200)
        self.assertEqual([r["d"] for r in d["days"]], ["2026-10-0%d" % i for i in range(1, 6)])
        self.assertTrue(all(w["a"] <= "2026-10-05" and w["b"] >= "2026-10-01" for w in d["wos"]))
        self.assertEqual(len(d["upgrades"]), 7)
        st, d = self.get("/api/health?from=2026-10-11")
        self.assertEqual([r["d"] for r in d["days"]], ["2026-10-11", "2026-10-12"])

    def test_bad_requests(self):
        for q in ("from=10-01", "from=2026-10-01&to=2026-09-01", "to=2026-13-01", "since=2026-10-01", "from=2026-10-01&from=2026-10-02"):
            st, d = self.get("/api/health?" + q)
            self.assertEqual(st, 400, q)
            self.assertIn("error", d)

    def test_the_snapshot_at_the_health_moment(self):
        snap = json.loads(self.srv.snapshot_bytes().decode("utf-8"))
        self.assertEqual(snap["now"], "2026-10-12T12:00:00-04:00")
        with open(serve_sample.SNAPSHOT, encoding="utf-8") as f:
            base = json.load(f)
        old = datetime.datetime.fromisoformat(base["now"])
        delta = datetime.datetime.fromisoformat(snap["now"]) - old
        moved = lambda iso: (datetime.datetime.fromisoformat(iso) + delta).isoformat()
        self.assertEqual(snap["usage"]["reset_at"], moved(base["usage"]["reset_at"]))
        self.assertEqual([a["state_since"] for a in snap["agents"]], [moved(a["state_since"]) for a in base["agents"]])
        self.assertEqual([m["received_at"] for m in snap["mail"]], [moved(m["received_at"]) for m in base["mail"]])


class EfficiencyEndpointTest(unittest.TestCase):
    """v15 review: GET /api/efficiency serves a sample Efficiency document built by the collector's own figures (with
    phases and releases, so the timeline draws), and GET /api/history?from=all is translated as the collector does."""

    @classmethod
    def setUpClass(cls):
        cls.srv = serve_sample.make_server(0, replay_interval=3600, moment="history", history_week=True)
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        EventsTest._stop(cls.srv, cls.t)

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request("GET", path)
        r = c.getresponse()
        body = json.loads(r.read().decode("utf-8"))
        c.close()
        return r.status, body

    def test_the_sample_routes_document(self):
        # v15.4 (K2): the Routes panel's document, from a synthetic mail folder under three installs
        st, d = self.get("/api/routes")
        self.assertEqual(st, 200, d)
        self.assertEqual([p["id"] for p in d["periods"]], ["v2.9.0", "v2.9.1", "current"])
        self.assertEqual(d["release"], "v2.9.2")
        self.assertGreater(d["total"], 0)
        st, old = self.get("/api/routes?period=v2.9.0")
        self.assertEqual((st, old["period"]), (200, "v2.9.0"))
        self.assertGreater(old["working_days"], 0)
        self.assertIn("design", old["senders"])

    def test_the_sample_efficiency_document(self):
        st, d = self.get("/api/efficiency")
        self.assertEqual(st, 200)
        for k in ("weights", "approximate", "fit", "headline", "days", "agents", "models", "startup", "starts_by_day",
                  "residual", "phases", "releases", "trials", "timeline", "from", "to"):
            self.assertIn(k, d, k)
        self.assertGreaterEqual(len(d["days"]), 28, "four weeks of bars")
        self.assertIsNotNone(d["headline"]["this"]["per_req"])
        self.assertIsNotNone(d["fit"]["slope"], "enough readings to fit")
        self.assertTrue(any(a["subs"] for a in d["agents"]), "a trade opens to its subagents")
        self.assertTrue(d["models"] and d["trials"] and d["startup"])
        self.assertTrue(any(day["by"].get("rework") for day in d["days"]))
        a = {x["agent"]: x for x in d["agents"]}
        self.assertEqual(d["fleet_measured"], sorted(serve_sample.ROSTER[:3]))
        self.assertIsNotNone(a[serve_sample.ROSTER[1]]["per_req"], "the orchestrator against the fleet's requirements")
        tl = d["timeline"]
        self.assertTrue([g for g in tl["goals"] if g["started"]], "phases to draw as bands")
        days = {r["d"] for r in tl["releases"]}
        self.assertGreaterEqual(len(tl["releases"]), 3)
        self.assertLess(len(days), len(tl["releases"]), "two releases on one day share a tick")
        self.assertTrue(tl["marks"] and tl["ledger_since"])
        first, last = d["days"][0]["day"], d["days"][-1]["day"]
        self.assertTrue(any(first <= r["d"] <= last for r in tl["releases"]), "a release inside the bars")

    def test_from_and_to_narrow_the_days_and_a_bad_day_is_refused(self):
        st, d = self.get("/api/efficiency")
        mid = d["days"][10]["day"]
        st, n = self.get("/api/efficiency?from=%s&to=%s" % (mid, mid))
        self.assertEqual(st, 200)
        self.assertEqual([x["day"] for x in n["days"]], [mid])
        self.assertEqual((n["from"], n["to"]), (mid, mid))
        st, e = self.get("/api/efficiency?from=10-01")
        self.assertEqual(st, 400)

    def test_history_from_all_starts_at_the_first_record(self):
        from urllib.parse import quote
        now = self.srv.sample["now"]
        st, d = self.get("/api/history?from=all&to=%s&bin=1440" % quote(now))
        self.assertEqual(st, 200, d)
        first = self.srv.history.earliest()
        self.assertEqual(datetime.datetime.fromisoformat(d["from"]).timestamp(), first)
        self.assertIn("timeline", d)
        self.assertTrue(d["timeline"]["goals"])
        hour = (datetime.datetime.fromisoformat(now) - datetime.timedelta(hours=1)).isoformat()
        st, d = self.get("/api/history?from=%s&to=%s&bin=60" % (quote(hour), quote(now)))
        self.assertEqual(st, 200, d)
        self.assertIn("timeline", d, "every history read carries the timeline, as the collector's")


class PortInUseTest(unittest.TestCase):
    def test_a_port_in_use_is_an_os_error_not_an_attribute_error(self):
        srv = serve_sample.make_server(0)
        try:
            with self.assertRaises(OSError):
                serve_sample.make_server(srv.server_address[1])
        finally:
            srv.server_close()


if __name__ == "__main__":
    unittest.main()


class V17_11Sample(ServeSampleTest):
    """v17.11 (K8): the sample shows every item: a tenfold day, 40 stuck letters for one agent, 30 wrong-format rows (the
    run queue no longer among them), a batch of five requests with one held and a sequence beside it, 40 handled with
    three failures in the last day; #30's follow-up 3: compactions of each mark and a day of wake-ups that did nothing."""

    def doc(self, path):
        st, body = self.get(path)
        self.assertEqual(st, 200, body[:200])
        return json.loads(body)

    def test_health(self):
        d = self.doc("/api/health")
        files = sorted(r["files"] for r in d["days"] if r.get("wd") and not r.get("today"))
        rest = files[:-1]
        self.assertGreaterEqual(files[-1], 9 * rest[len(rest) // 2], "a day of ten times the median day's files")
        self.assertEqual(len(d["stuck"]), 40)
        self.assertEqual(len({s["agent"] for s in d["stuck"]}), 1)
        self.assertEqual(len(d["formatLetters"]), 30)
        self.assertNotIn("runs", {r["to"] for r in d["formatLetters"]})
        self.assertTrue({"YAML front matter", "no header"} <= {r["found"] for r in d["formatLetters"]})
        marks = {k for r in d["compactions"] for k in ("idle", "between", "mid") if r[k]}
        self.assertEqual(marks, {"idle", "between", "mid"})

    def test_board(self):
        d = self.doc("/api/board")
        batches = {}
        for q in d["queue"]:
            batches.setdefault(q.get("batch"), []).append(q)
        self.assertIn(5, [len(v) for k, v in batches.items() if k and k != "fix"])
        # #32's follow-up 3: the rows as read_queue gives them: a request after one still waiting is held, batch or not
        waiting = {"run%d" % q["number"] for q in d["queue"] if q.get("number")}
        for q in d["queue"]:
            if set(q.get("after") or []) & waiting:
                self.assertTrue(q.get("held"), "run%s is after a waiting request: held" % q.get("number"))
        self.assertEqual(sum(1 for q in d["queue"] if q.get("held")), 2)
        self.assertEqual(d["queue_counts"]["held"], 2)
        self.assertTrue(any(q.get("after") and q.get("batch") != next(
            (p.get("batch") for p in d["queue"] if ("run%d" % p.get("number", 0)) in q["after"]), None) for q in d["queue"]),
            "a sequence across batches")
        self.assertGreaterEqual(len(d["handled"]), 40)
        recent = [h for h in d["handled"] if not h["verdict"].startswith("ran, exit 0")]
        self.assertEqual(len(recent), 3)

    def test_devices_shows_the_phone_route(self):
        d = self.doc("/api/devices")
        self.assertEqual(d["devices"], [])
        self.assertEqual(set(d["route"]), {"public_host", "public_port", "port"})    # V20 addendum (package 20, K1)
        self.assertIsNone(d["route"]["public_host"])

    def test_efficiency_wakeups(self):
        d = self.doc("/api/efficiency")
        w = d["wakeups"]["fleet"]
        self.assertGreater(w["wakeups"], 0)
        self.assertEqual(round(w["nothing"] * 3 / w["wakeups"]), 1, "a third did nothing")


for _name in [n for n in dir(ServeSampleTest) if n.startswith("test_")]:
    setattr(V17_11Sample, _name, None)


class V18_2Sample(ServeSampleTest):
    """The review of #35 (item 10): the served sample shows the floor, so both can be looked at: each order of a task
    under way with its stage and whom it waits on (the Board), and the floor's lines on Health (an order stuck, a
    finding about a letter, one about an order, today's counts)."""

    def doc(self, path):
        st, body = self.get(path)
        self.assertEqual(st, 200, body[:200])
        return json.loads(body)

    def test_the_board_shows_each_order_s_stage(self):
        d = self.doc("/api/board")
        under_way = [s for t in d["tasks"] if t["state"] in ("claimed", "held", "proposed done") for s in t["stages"]]
        self.assertTrue(under_way)
        self.assertEqual([s["order"] for s in under_way if not s["stage"]], [], "every order under way has its stage")
        self.assertTrue([s for s in under_way if s["waits_on"]], "and some wait on someone")

    def test_health_shows_the_floor(self):
        d = self.doc("/api/health")
        f = d["floor"]
        self.assertTrue(f["stuck"])
        self.assertEqual({x["letter"].endswith(".md") for x in f["findings"]}, {True, False})
        today = [x for x in f["days"] if x["d"] == d["now"][:10]]
        self.assertTrue(today and (today[0]["acted"] or today[0]["left"] or today[0]["stalled"]))


class V18_3Sample(ServeSampleTest):
    """v18.3 (K4): the served Efficiency shows the vault's work: workers sent most days, a scribe without a check line,
    and the oldest day with no worker, reading zero."""

    def test_efficiency_shows_the_vault_s_work(self):
        st, body = self.get("/api/efficiency")
        self.assertEqual(st, 200, body[:200])
        vw = json.loads(body)["vault_work"]
        days = vw["days"]
        self.assertGreaterEqual(len(days), 5)
        self.assertTrue(any(d["workers"]["scribe"]["sent"] for d in days))
        self.assertTrue(any(d["workers"]["scribe"]["no_check"] for d in days))
        self.assertTrue(any(d["weighted"]["scribe"] > 0 for d in days))
        idle = [d for d in days if not any(w["sent"] for w in d["workers"].values())]
        self.assertTrue(idle and all(v == 0 for k, v in idle[0]["weighted"].items() if k != "vault"))


class V19_5Sample(ServeSampleTest):
    """v19.5 (K2): the dev server serves the work document at GET /api/work, byte for byte the committed sample, so the
    Board's three views can be seen without a factory."""

    def test_work_is_the_sample(self):
        st, body = self.get("/api/work")
        self.assertEqual(st, 200, body[:200])
        with open(os.path.join(ROOT, "samples", "fleet-monitor-work", "sample-work.json"), "rb") as f:
            self.assertEqual(json.loads(body), json.loads(f.read().decode("utf-8")))


class V21_7Sample(ServeSampleTest):
    """v21.7: the dev server serves the Places document at GET /api/places, byte for byte the committed sample."""

    def test_places_is_the_sample(self):
        st, body = self.get("/api/places")
        self.assertEqual(st, 200, body[:200])
        with open(os.path.join(ROOT, "samples", "fleet-monitor-places", "sample-places.json"), "rb") as f:
            self.assertEqual(json.loads(body), json.loads(f.read().decode("utf-8")))


class HaltedTest(unittest.TestCase):
    """V20 (H5): --halted serves a halted factory, built in memory through the collector's own reader
    (halt_source.block) and Health's own hold (health_source.hold_doc): halted three hours before the served now, a
    finished halt the day before, one session the watcher named still working past the grace (H-8), and the watcher's
    alarm and a silence raised inside it, held. Without it nothing changes."""

    def test_the_snapshot_and_health_carry_the_halt(self):
        srv = serve_sample.make_server(0, halted=True)
        self.addCleanup(srv.server_close)
        snap = json.loads(srv.snapshot_bytes())
        h = snap["halt"]
        now = datetime.datetime.fromisoformat(snap["now"])
        self.assertEqual((h["halted"], h["why"], h["unknown"]), (True, "the update is built", False))
        self.assertEqual(datetime.datetime.fromisoformat(h["since"]), now - datetime.timedelta(hours=3))
        self.assertEqual(len(h["spans"]), 2)
        self.assertIsNone(h["interrupted"], "H-8: the kit interrupts nothing; the sample shows no interrupted session")
        self.assertEqual(h["working"]["agents"], [S.TRADE_A], "H-8: the watcher named one session past the grace")
        code, doc = srv.health_doc("")
        self.assertEqual((code, doc["halt"]["halted"]), (200, True))
        self.assertEqual(doc["halt"]["since"], "2026-10-12T09:00:00-04:00", "three hours before the sample's noon")
        w = doc["watch"]
        self.assertTrue(w["alarm"]["held"], "the alarm of 10:30 was raised inside the halt")
        self.assertEqual({s["agent"]: s.get("held", False) for s in w["silent"]}, {S.TRADE_A: True, S.DAEMON_A: False})
        self.assertFalse(any(s.get("held") for s in doc["stuck"]), "the stuck letters are older than the halt")
        self.assertFalse(any(f.get("held") for f in doc["floor"]["findings"]), "amber findings are never held")
        self.assertFalse({"halt", "watch"} & set(srv.health), "the sample itself is not written into")

    def test_without_it_the_snapshot_has_no_halt(self):
        srv = serve_sample.make_server(0)
        self.addCleanup(srv.server_close)
        self.assertNotIn("halt", json.loads(srv.snapshot_bytes()))
        self.assertNotIn("halt", srv.health_doc("")[1])

    def test_the_command_line_option(self):
        import contextlib
        import io
        seen = {}
        orig = serve_sample.make_server

        class Stop(Exception):
            pass

        def fake(port, replay_interval, handled_enabled=False, **kw):
            seen.update(kw)
            raise Stop()
        serve_sample.make_server = fake
        try:
            with self.assertRaises(Stop):
                with contextlib.redirect_stdout(io.StringIO()):
                    serve_sample.main(["--halted"])
        finally:
            serve_sample.make_server = orig
        self.assertEqual(seen.get("halted"), True)
