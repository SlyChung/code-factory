"""v18.4 (K6, K7, K8): what the dashboard may write. "I'm here" and the poke are its only actions on the factory, each as
narrow as its command (bin/presence.py, through the injected `presence`):

  POST /api/here {"minutes": <one of runs.here_lengths>} | {"end": true}
  POST /api/poke {"agent": <a stem of factory.toml>} (+ "anyway": true once the gate's question is answered)
  GET  /api/here  the window's state, for the time left on every page

A signed-in device, the same origin, a POST, a capped body, as the writes that exist; fixed choices only; no text from
the browser reaches an agent. Each action is logged with the time, the device and the action, nothing else. The
dashboard never runs, denies, approves or edits a request or a template: no route does.
"""
import json
import os
import re
import unittest

from _collector_support import Clock, Http, Tree, epoch

import collector

NOW = epoch(2026, 10, 9, 18, 30)


class FakePresence:
    lengths = [30, 60, 120]
    agents = ["builders", "readers"]

    def __init__(self):
        self.calls, self.shut = [], False

    def here(self, minutes):
        self.calls.append(("here", minutes))
        return {"until": NOW + minutes * 60, "told": ["builders"], "extended": False, "refused": None}

    def end(self):
        self.calls.append(("end",))
        return True

    def poke(self, agent, anyway):
        if self.shut and not anyway:
            raise collector.PresenceAsk("the usage gate is shut: poke %s anyway?" % agent)
        self.calls.append(("poke", agent))
        return "poked " + agent

    def state(self):
        return {"open": True, "since": NOW - 60, "until": NOW + 3540, "told": 1, "filed": 0}


class Actions(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.p = FakePresence()
        self.log = os.path.join(self.t.root, "dashboard.jsonl")
        self.app = self.t.app(clock=Clock(NOW), presence=self.p, actions_log=self.log)
        self.h = Http(self.app)
        self.addCleanup(self.h.close)

    def post(self, path, body, **kw):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        st, _, out = self.h.request("POST", path, body=raw, **kw)
        try:
            return st, json.loads(out) if out else None
        except ValueError:
            return st, out

    def logged(self):
        try:
            with open(self.log) as h:
                return [json.loads(l) for l in h]
        except FileNotFoundError:
            return []

    # ------------------------------------------------------------------ what it may do
    def test_here_with_one_of_the_lengths(self):
        st, doc = self.post("/api/here", {"minutes": 60})
        self.assertEqual(st, 200, doc)
        self.assertEqual(self.p.calls, [("here", 60)])
        self.assertEqual(doc["told"], 1)

    def test_here_end(self):
        self.assertEqual(self.post("/api/here", {"end": True})[0], 200)
        self.assertEqual(self.p.calls, [("end",)])

    def test_the_state_for_every_page(self):
        st, doc = self.h.get_json("/api/here")
        self.assertEqual((st, doc["open"], doc["lengths"]), (200, True, [30, 60, 120]))

    def test_poke_an_agent(self):
        st, doc = self.post("/api/poke", {"agent": "builders"})
        self.assertEqual(st, 200, doc)
        self.assertEqual(self.p.calls, [("poke", "builders")])

    def test_the_gate_s_question(self):
        self.p.shut = True
        st, doc = self.post("/api/poke", {"agent": "builders"})
        self.assertEqual(st, 409)
        self.assertIn("usage gate is shut", doc["ask"])
        self.assertEqual(self.p.calls, [])
        self.assertEqual(self.post("/api/poke", {"agent": "builders", "anyway": True})[0], 200)

    # ------------------------------------------------------------------ what it refuses
    def test_values_outside_their_choices(self):
        for path, body in (("/api/here", {"minutes": 45}), ("/api/here", {"minutes": "60"}), ("/api/here", {}),
                           ("/api/here", {"minutes": 60, "note": "hi"}), ("/api/poke", {"agent": "nobody"}),
                           ("/api/poke", {"agent": "builders", "line": "rm -rf ~"}), ("/api/poke", {"agent": 1}),
                           ("/api/poke", {"agent": "builders", "anyway": "yes"})):
            with self.subTest(path=path, body=body):
                self.assertEqual(self.post(path, body)[0], 400)
        self.assertEqual(self.p.calls, [])

    def test_without_a_device(self):
        for path, body in (("/api/here", {"minutes": 60}), ("/api/poke", {"agent": "builders"})):
            self.assertEqual(self.post(path, body, auth=False)[0], 401)
        self.assertEqual(self.p.calls, [])

    def test_from_another_origin(self):
        for path, body in (("/api/here", {"minutes": 60}), ("/api/poke", {"agent": "builders"})):
            self.assertEqual(self.post(path, body, headers={"Origin": "https://elsewhere.example"})[0], 403)
        self.assertEqual(self.p.calls, [])

    def test_a_get_does_nothing(self):
        self.assertEqual(self.h.request("GET", "/api/poke")[0], 405)
        self.assertEqual(self.p.calls, [])

    def test_an_oversized_body(self):
        big = json.dumps({"agent": "builders", "pad": "x" * 5000}).encode("utf-8")
        self.assertEqual(self.post("/api/poke", big)[0], 413)
        self.assertEqual(self.p.calls, [])

    # ------------------------------------------------------------------ logged
    def test_the_log_s_three_fields(self):
        self.post("/api/here", {"minutes": 30})
        self.post("/api/poke", {"agent": "readers"})
        self.post("/api/poke", {"agent": "nobody"})            # refused: not logged as done
        got = self.logged()
        self.assertEqual([sorted(e) for e in got], [["action", "device", "t"]] * 2)
        self.assertEqual([e["action"] for e in got], ["here 30", "poke readers"])
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{12}", e["device"]) for e in got), got)

    # ------------------------------------------------------------------ never a run, a denial, an approval or an edit
    def test_no_route_runs_denies_or_approves(self):
        for path in ("/api/runs", "/api/run", "/api/runs/run1/run", "/api/runs/run1/deny", "/api/deny", "/api/approve",
                     "/api/templates", "/api/standing", "/api/rerun"):
            with self.subTest(path=path):
                self.assertIn(self.post(path, {"id": "run1"})[0], (404, 405))
        with open(collector.__file__) as h:
            text = h.read()
        for call in ("fleetruns.execute", "fleetruns.deny", "standing.offer", ".approve(", "run_body", "deny_body"):
            self.assertNotIn(call, text)

    def test_the_collector_listens_on_the_loopback_only(self):
        self.assertEqual(collector.HOST, "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
