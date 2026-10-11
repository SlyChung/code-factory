import http.client
import json
import os
import sys
import threading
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
        self.assertEqual(self.get("/events")[0], 404)
        self.assertEqual(self.get("/static/nope.js")[0], 404)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("POST", "/api/mail/msg-0412/handled", body="{}")
        self.assertEqual(c.getresponse().status, 405)
        c.close()


if __name__ == "__main__":
    unittest.main()
