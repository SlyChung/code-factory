"""A client that stalls mid-request is closed by the server; a healthy idle /events stream is not. 127.0.0.1:0, temp dirs."""
import os
import socket
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _collector_support import Tree, Clock, Http, collector, wait_for  # noqa: E402

TO = 0.5


class Stalls(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.t.write_status(stdout='{"schema": 1, "stats": {}}')
        self.app = self.t.app(clock=Clock())
        self.http = Http(self.app, ping_interval=0.3)   # logs in with the default timeout, then the server is replaced
        self.addCleanup(self.http.close)
        self.http.srv.request_timeout = TO

    def conn(self):
        s = socket.create_connection(("127.0.0.1", self.http.port), timeout=5)
        self.addCleanup(s.close)
        return s

    def closed_within(self, s, limit=2.0):
        s.settimeout(limit)
        t0 = time.monotonic()
        try:
            data = s.recv(4096)
        except ConnectionResetError:
            data = b""
        self.assertEqual(data, b"")
        self.assertLess(time.monotonic() - t0, limit)

    def check(self, partial):
        s = self.conn()
        s.sendall(partial)
        st, _ = self.http.get_json("/api/snapshot")     # served meanwhile on another connection
        self.assertEqual(st, 200)
        self.closed_within(s)
        self.assertEqual(self.http.srv.errors, [])

    def test_partial_request_line(self):
        self.check(b"GET /api/sn")

    def test_headers_promise_body(self):
        h = "Host: localhost:%d\r\nContent-Length: 100\r\n\r\n" % self.http.port
        self.check(("POST /api/login HTTP/1.1\r\n" + h).encode() + b"12345")

    def test_login_headers_then_stall(self):
        h = "Host: localhost:%d\r\nContent-Length: 20\r\n\r\n" % self.http.port
        self.check(("POST /api/login HTTP/1.1\r\n" + h).encode())

    def test_partial_headers(self):
        self.check(b"GET / HTTP/1.1\r\nHost: localhost")

    def test_idle_sse_survives_longer_than_timeout(self):
        s = self.conn()
        s.sendall(("GET /events HTTP/1.1\r\nHost: localhost:%d\r\nCookie: %s\r\n\r\n" % (self.http.port, self.http.cookie)).encode())
        s.settimeout(5)
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += s.recv(4096)
        wait_for(lambda: len(self.app.subscribers) == 1)
        time.sleep(TO * 3)
        self.app.broadcast("mail", {"id": "late-event"})
        buf = b""
        end = time.monotonic() + 3
        while b"late-event" not in buf and time.monotonic() < end:
            buf += s.recv(4096)
        self.assertIn(b"event: mail", buf)
        self.assertIn(b"late-event", buf)


class SampleStalls(unittest.TestCase):
    def test_serve_sample_closes_stalled_client_and_keeps_idle_sse(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
        import serve_sample
        srv = serve_sample.make_server(0, replay_interval=1.0, ping_interval=0.3, request_timeout=TO)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.addCleanup(s.close)
        s.sendall(b"GET /api/sn")
        s.settimeout(2)
        try:
            data = s.recv(4096)
        except ConnectionResetError:
            data = b""
        self.assertEqual(data, b"")
        ev = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.addCleanup(ev.close)
        ev.sendall(("GET /events HTTP/1.1\r\nHost: localhost:%d\r\n\r\n" % port).encode())
        time.sleep(TO * 3)
        ev.settimeout(5)
        buf = b""
        while b"event:" not in buf:
            chunk = ev.recv(4096)
            self.assertTrue(chunk)
            buf += chunk
        self.assertEqual(srv.errors, [])


if __name__ == "__main__":
    unittest.main()
