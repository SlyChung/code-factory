#!/usr/bin/env python3
"""v18.7 (K1.5, K5): the record of the factory's MCP server's calls, an owner file: <tools_dir>/mcp/calls.jsonl, one
line a call, the tool and the time, and for a file tool its root and path; nothing a call asked for or got back. The
server's start and stop are lines too. Health reads it: up or down and since when, the last call, calls today by tool.

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_mcp_calls.py'
"""
import datetime
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mcpcalls  # noqa: E402

UTC = datetime.timezone.utc
T0 = datetime.datetime(2026, 11, 26, 9, 0, tzinfo=UTC).timestamp()


class TheRecord(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mcp-calls-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.path = os.path.join(self.tmp, "_tools", "mcp", "calls.jsonl")

    def lines(self):
        with open(self.path) as h:
            return [json.loads(l) for l in h]

    def test_a_call_is_the_tool_and_the_time(self):
        mcpcalls.record(self.path, "list_mail", now=T0)
        self.assertEqual(self.lines(), [{"t": T0, "tool": "list_mail"}])
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600, "the owner's")

    def test_a_file_tool_adds_its_root_and_path(self):
        mcpcalls.record(self.path, "files_read", root="factory", rel="notes/a.md", now=T0)
        self.assertEqual(self.lines(), [{"t": T0, "tool": "files_read", "root": "factory", "path": "notes/a.md"}])

    def test_start_and_stop(self):
        mcpcalls.event(self.path, "start", now=T0)
        mcpcalls.event(self.path, "stop", now=T0 + 60)
        self.assertEqual([l["event"] for l in self.lines()], ["start", "stop"])

    def test_health_up_since_last_call_and_today_by_tool(self):
        mcpcalls.event(self.path, "start", now=T0 - 86400)          # yesterday
        mcpcalls.record(self.path, "status", now=T0 - 86400 + 60)   # yesterday's call is not today's
        for i, tool in enumerate(("status", "list_mail", "status", "files_read")):
            mcpcalls.record(self.path, tool, now=T0 + i * 600)
        got = mcpcalls.health_at(self.path, T0 + 3600, UTC)
        self.assertEqual(got["tone"], "")
        self.assertIn("up since 2026-11-25 09:00", got["text"])
        self.assertIn("last call 09:30", got["text"])
        self.assertIn("today 4 calls: status 2, files_read 1, list_mail 1", got["text"])

    def test_health_down_since(self):
        mcpcalls.event(self.path, "start", now=T0)
        mcpcalls.event(self.path, "stop", now=T0 + 600)
        got = mcpcalls.health_at(self.path, T0 + 3600, UTC)
        self.assertEqual(got["tone"], "amber")
        self.assertIn("down since 09:10", got["text"])

    def test_up_or_down_is_whether_it_answers(self):
        """The review of #40, item 6: `factory down` kills the session, which writes no stop; the record alone said
        "up" after the server was gone. Up or down is whether it answers (given), the record gives since when."""
        mcpcalls.event(self.path, "start", now=T0)
        mcpcalls.record(self.path, "status", now=T0 + 60)
        got = mcpcalls.health_at(self.path, T0 + 3600, UTC, up=False)
        self.assertEqual(got["tone"], "amber")
        self.assertIn("down", got["text"])
        self.assertNotIn("up since", got["text"])
        self.assertIn("up since 09:00", mcpcalls.health_at(self.path, T0 + 3600, UTC, up=True)["text"])

    def test_no_record_no_line(self):
        self.assertIsNone(mcpcalls.health_at(self.path, T0, UTC))


if __name__ == "__main__":
    unittest.main()
