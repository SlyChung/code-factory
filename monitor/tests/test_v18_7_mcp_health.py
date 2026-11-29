"""v18.7 (K1.5): Health has a line for the factory's MCP server, from its record of calls (<tools_dir>/mcp/calls.jsonl)
through the kit's own reader (bin/mcpcalls.health_at): up or down and since when, the last call, calls today by tool.
Counts and times only. A factory that runs none shows nothing.
"""
import copy
import json
import os
import time
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base


class McpHealth(Base):
    def setUp(self):
        super().setUp()
        folder = os.path.join(self.tmp, "_tools", "mcp")
        os.makedirs(folder)
        self.record = os.path.join(folder, "calls.jsonl")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.mcp = {"record": self.record, "address": ("127.0.0.1", self.free_port())}
        factory_site.use(site)

    @staticmethod
    def free_port():
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def line(self):
        src = self.source()
        src._now = lambda: __import__("datetime").datetime.fromtimestamp(time.time(), src.tz)
        src.compute()
        return src.document()[1]["mcp"]

    def answering(self):
        """A listener at the server's address, for the length of a test."""
        import socket
        srv = socket.socket()
        srv.bind(factory_site.SITE.mcp["address"])
        srv.listen(1)
        self.addCleanup(srv.close)

    def test_stopped_by_factory_down_reads_down(self):
        """The review of #40, item 6: killed with its session, the server writes no stop; nothing answers."""
        with open(self.record, "w") as h:
            h.write(json.dumps({"t": time.time() - 600, "event": "start"}) + "\n")
        got = self.line()
        self.assertEqual(got["tone"], "amber")
        self.assertIn("down", got["text"])

    def test_up_with_calls(self):
        self.answering()
        now = time.time()
        with open(self.record, "w") as h:
            for entry in ({"t": now - 600, "event": "start"}, {"t": now - 60, "tool": "status"},
                          {"t": now - 30, "tool": "status"}):
                h.write(json.dumps(entry) + "\n")
        got = self.line()
        self.assertEqual(got["tone"], "")
        self.assertIn("the MCP server: up since", got["text"])
        self.assertIn("today 2 calls: status 2", got["text"])

    def test_no_record_no_line(self):
        self.assertIsNone(self.line())

    def test_a_factory_that_runs_none(self):
        site = copy.copy(factory_site.SITE)
        site.mcp = None
        factory_site.use(site)
        self.assertIsNone(self.line())

    def test_the_site_names_the_record_only_where_the_factory_runs_one(self):
        class C:
            layout = {"tools_dir": "_tools"}
            mcp = {"enabled": True}

            def at_root(self, p):
                return os.path.join("/r", p)
        C.mcp = {"enabled": True, "host": "127.0.0.1", "port": 8765}
        self.assertEqual(factory_site.mcp_paths(C()), {"record": "/r/_tools/mcp/calls.jsonl",
                                                        "address": ("127.0.0.1", 8765)})
        C.mcp = {"enabled": False}
        self.assertIsNone(factory_site.mcp_paths(C()))


if __name__ == "__main__":
    unittest.main()
