"""v21.4 (K3): the red lines the status file lists are the Health page's own: red_lines.items on a document gives the
texts monitor/static/health-logic.js marks red on it, in its order, each with when it began.

    python3 -m unittest discover -s tests -p 'test_red_lines.py'     (in monitor/)
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MONITOR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(MONITOR, "collector"))
import red_lines  # noqa: E402

NOW, AT = "2027-01-15T11:49:00+00:00", "2027-01-15T09:10:00+00:00"
EVERY = {
    "now": NOW,
    "failing": [{"source": "efficiency", "since": AT, "error": "TypeError"}, {"source": "work", "since": None, "error": "KeyError"}],
    "watch": {"alarm": {"line": "3 of 5 sessions have not answered", "since": AT},
              "alarm_cmd": {"error": "exit 2", "at": AT}, "watcher": {"last": AT, "late": True},
              "silent": [{"agent": "readers", "since": AT}, {"agent": "keeper", "since": AT, "held": True}],
              "down": ["builders"], "ceiling": {"limit": 6, "at": AT}, "nolane": ["readers"],
              "clock_faults": [{"agent": "readers", "stamp": "2027-01-16T01:02:03+00:00"}, {"agent": "x", "stamp": None}],
              "fresh_cancelled": [{"agent": "readers", "count": 3}]},
    "floor": {"findings": [{"what": "readers has stopped with p1-t1503-wo7-store-the-piece picked", "since": AT, "tone": "red"},
                           {"what": "held then", "since": AT, "tone": "red", "held": True},
                           {"what": "a letter left", "since": AT, "tone": "amber"}],
              "board": {"unreadable": "line 3", "for_owner": [{"order": "p1-t1501-wo3-store-the-piece-tests", "agent": "readers", "why": "stuck"},
                                                              {"order": "p1-t1501-wo4-store-the-piece", "agent": "readers", "why": "held 30 h"}]},
              "stuck": [{"order": "p1-t1502-wo5-store-the-piece", "task": "p1-t2-builders", "stage": "picked", "since": AT, "waits_on": "readers"},
                        {"order": "p1-t1503-wo6-store-the-piece", "task": "p1-t3-builders", "stage": "held", "since": AT, "waits_on": None}],
              "idle_free": [{"trade": "builders", "free": "p1-t1504-wo8-store-the-piece", "hours": 30}],
              "held": [{"order": "p1-t1301-wo9-store-the-piece", "task": "p1-t4-builders", "stage": "held", "since": AT, "who": "owner"}]},
    "not_counted": [{"agent": "readers", "sub": None, "calls": 12, "last_usage": "2027-01-15T08:01"},
                    {"agent": "readers", "sub": "tester", "calls": 3, "last_usage": "2027-01-14T08:01"},
                    {"agent": "keeper", "sub": None, "calls": 3, "last_usage": None}],
    "usage_check": {"since": AT, "text": "the usage check got no answer at 2027-01-15 09:10 (no reading came)"},
    "tracker": {"tone": "red", "since": AT, "text": "the tracker: no answer since 2027-01-15 09:10 (the tracker cannot be reached)"},
    "meter_dropped": [{"agent": "readers", "n": 2}],
    "permissions": [{"agent": "readers", "tone": "red", "text": "readers: waiting at a permission prompt since 09:10"},
                    {"agent": "keeper", "tone": "amber", "text": "keeper: 1 permission refusal today"}],
    "stuck": [{"agent": "keeper", "letter": "2027-01-10-readers-a.md", "pokes": 3, "since": "2027-01-10T09:00:00+00:00"},
              {"agent": "keeper", "letter": "2027-01-15-readers-b.md", "pokes": 3, "since": AT},
              {"agent": "keeper", "letter": "2027-01-15-readers-c.md", "pokes": 3, "since": None}],
    "mcp": {"tone": "red", "text": "the MCP server: down"},
    "issues": {"count": 2, "oldest_days": 6, "waiting": 1, "waiting_oldest_days": 3, "millwright": "down"},
    "mailboxes": [{"mailbox": "readers", "count": 4, "finished": 2}], "standing": ["a template suspended"],
}


def page(docs):
    script = ("const L = require(process.argv[1]); let s = ''; process.stdin.on('data', d => s += d).on('end', () => "
              "console.log(JSON.stringify(JSON.parse(s).map(d => L.signals(d).filter(x => x.tone === 'red')"
              ".map(x => [x.kind, x.text])))));")
    r = subprocess.run(["node", "-e", script, os.path.join(MONITOR, "static", "health-logic.js")], input=json.dumps(docs),
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


class SameAsThePage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_every_red_line_in_the_page_s_words_and_order(self):
        docs = [EVERY, {"now": NOW}, dict(EVERY, issues={"count": 0, "waiting": 2, "waiting_oldest_days": 15}),
                dict(EVERY, issues={"count": 1, "oldest_days": 4}, watch={}, floor=None, stuck=[])]
        got = [[[x["kind"], x["text"]] for x in red_lines.items(d)] for d in docs]
        for mine, theirs in zip(got, page(docs)):
            self.assertEqual(mine, theirs)
        self.assertGreater(len(got[0]), 20)
        self.assertIn("tracker", [kind for kind, _ in got[0]])           # v2.0.0 (part 5, K1)
        self.assertEqual(got[1], [])

    def test_each_says_when_it_began_where_the_document_does(self):
        got = {x["text"].split(":")[0]: x["since"] for x in reversed(red_lines.items(EVERY))}      # the first of each
        self.assertEqual((got["alarm"], got["efficiency"], got["builders"], got["issues"]), (AT, AT, None, "2027-01-09"))


if __name__ == "__main__":
    unittest.main()
