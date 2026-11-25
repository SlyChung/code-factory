"""The review of SlyChung/code-factory#37, item 5: the served sample carries an "I'm here" block, so the header's bar can
be looked at: a window that is not open, the three lengths, the sample's agents."""
import http.client
import json
import threading
import unittest

import os
import sys

import _collector_support  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))


class SampleHere(unittest.TestCase):
    def test_the_sample_snapshot_has_a_here_block(self):
        import serve_sample  # tools/
        srv = serve_sample.make_server(0, 1000, 1000)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
            c.request("GET", "/api/snapshot")
            snap = json.loads(c.getresponse().read())
            c.close()
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertIn("here", snap)
        self.assertEqual(snap["here"]["open"], False)
        self.assertEqual(snap["here"]["lengths"], [30, 60, 120])
        self.assertTrue(snap["here"]["agents"])


if __name__ == "__main__":
    unittest.main()
