"""v18.7 (K3): the collector writes the dashboard's figures to one owner file, <tools_dir>/monitor/figures.json, each
poll: the documents the screens show (the snapshot, Health, Efficiency, the Board, the Roadmap, the Design screen, the
routes), taken at one moment from the collector's own sources, and stripped of every letter's body, every request's
command, and everything of devices, sign-in and pairing. The factory's MCP server's figures tools read it.
"""
import json
import os
import shutil
import stat
import tempfile
import threading
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import figures


class FakeApp:
    """The App's document methods, as the collector has them: (status, body) pairs, the snapshot a dict."""

    def __init__(self):
        self.calls = 0

    def snapshot(self):
        self.calls += 1
        return {"now": "2026-11-26T10:00:00+00:00", "agents": [{"id": "builders", "state": "working"}],
                "mail": [{"id": "m1", "subject": "x", "body_md": "the letter's body"}],
                "reply": {"secret": 1}, "here": {"token": "t"}, "data_stack": {"x": 1},
                "usage": {"used_pct": 42.0}}

    def health_doc(self, query):
        return 200, {"stuck": [], "devices": [{"name": "phone"}], "pairing": {"code": "123456"}}

    def efficiency_doc(self, query):
        return 200, {"agents": [{"agent": "builders", "weighted": 10.0}]}

    def board_doc(self, which):
        return 200, {"which": which, "queue": [{"id": "r1", "block": "rm -rf ~", "purpose": "a run"}]}

    def routes_doc(self, query):
        return 503, {"error": "mail health is off"}

    def design_doc(self):
        return 200, {"goals": []}


class Gather(unittest.TestCase):
    def test_the_documents_at_one_moment(self):
        got = figures.gather(FakeApp(), now=1800000000.0)
        self.assertEqual(got["taken"], 1800000000.0)
        for key in ("snapshot", "health", "efficiency", "board", "roadmap", "design"):
            self.assertIn(key, got)
        self.assertEqual(got["board"]["which"], "board")
        self.assertEqual(got["roadmap"]["which"], "roadmap")
        self.assertIsNone(got["routes"], "a source that is off is None, never its error")

    def test_nothing_of_bodies_commands_devices_sign_in_or_pairing(self):
        text = json.dumps(figures.gather(FakeApp(), now=1.0))
        for word in ("the letter's body", "rm -rf", "phone", "123456", "body_md", "block", "devices", "pairing",
                     "data_stack", "reply", "here", "token", "secret"):
            with self.subTest(word=word):
                self.assertNotIn(word, text)

    def test_extra_sources(self):
        got = figures.gather(FakeApp(), now=1.0, extra={"times": lambda: {"orders": []}, "broken": lambda: 1 / 0})
        self.assertEqual(got["times"], {"orders": []})
        self.assertIsNone(got["broken"], "a source that fails is None")


class Took(unittest.TestCase):
    """The review of #40, item 9: each poll says how long each source took, in seconds, so its cost is measured on the
    factory itself and `status` can say it."""

    def test_each_source_s_time(self):
        import time as _time
        got = figures.gather(FakeApp(), now=1.0, extra={"slow": lambda: _time.sleep(0.05) or {}})
        self.assertEqual(set(got["took"]), {"snapshot", "health", "efficiency", "board", "roadmap", "design", "routes",
                                            "work", "slow", "all"})      # v19.5 (K1): the work document
        self.assertGreaterEqual(got["took"]["slow"], 0.05)
        self.assertGreaterEqual(got["took"]["all"], got["took"]["slow"])


class SlowSourcesLessOften(unittest.TestCase):
    """The review of #40, item 9: on a factory-sized ledger the Efficiency document and the hourly usage cost seconds a
    poll. A source that took more than SLOW seconds is taken again only after REPEAT times its cost (at most MOST
    seconds); between, its last figures are carried, and as_of says when each source's figures were taken."""

    class Timer:
        def __init__(self):
            self.t = 0.0
            self.costs = {}
            self.now = None

        def __call__(self):
            return self.t

    def test_a_slow_source_is_carried_until_its_time(self):
        timer = self.Timer()
        calls = {"slow": 0, "fast": 0}

        def slow():
            calls["slow"] += 1
            timer.t += 2.0                 # two seconds a take
            return {"n": calls["slow"]}

        def fast():
            calls["fast"] += 1
            return {"n": calls["fast"]}

        class App:
            pass
        state = {}
        sources = {"slow": slow, "fast": fast}
        t0 = 1800000000.0
        first = figures.gather(App(), now=t0, extra=sources, state=state, timer=timer, base=False)
        self.assertEqual(first["slow"], {"n": 1})
        later = figures.gather(App(), now=t0 + 10, extra=sources, state=state, timer=timer, base=False)
        self.assertEqual(later["slow"], {"n": 1}, "carried")
        self.assertEqual(later["as_of"]["slow"], t0)
        self.assertEqual(later["as_of"]["fast"], t0 + 10)
        self.assertEqual(later["fast"], {"n": 2}, "a fast source is taken every poll")
        due = figures.gather(App(), now=t0 + figures.REPEAT * 2.0 + 1, extra=sources, state=state, timer=timer,
                             base=False)
        self.assertEqual(due["slow"], {"n": 2}, "taken again once REPEAT times its cost has passed")
        self.assertEqual(calls["slow"], 2)

    def test_the_wait_is_bounded(self):
        self.assertLessEqual(figures.wait_for(1000.0), figures.MOST)
        self.assertEqual(figures.wait_for(figures.SLOW / 2), 0)


class Extra(unittest.TestCase):
    """The review of #40, item 2 (K3.2): the figures file carries the ledger's weighted tokens by the hour, over the
    window the kit's own hourly rows cover, beside `times`."""

    def test_usage_by_the_hour(self):
        import collector

        class Eff:
            def usage_events(self, since):
                self.since = since
                return [(since + 10.0, 2.5, {"agent": "builders", "worker": None, "model": "m", "activity": "code"}),
                        (since + 20.0, 1.5, {"agent": "builders", "worker": None, "model": "m", "activity": "code"})]

        class App:
            efficiency = Eff()
        extra = collector.figures_extra(App(), object(), clock=lambda: 1800000000.0)
        got = extra["usage_hourly"]()
        self.assertEqual(got["by"], ["agent", "worker", "model", "activity"])
        self.assertEqual([r[2] for r in got["rows"]], [4.0])
        import factorytimes
        self.assertEqual(App.efficiency.since, 1800000000.0 - factorytimes.SERIES_DAYS * 86400.0)
        self.assertIn("times", extra)

    def test_no_history_no_usage_rows(self):
        import collector

        class App:
            efficiency = None
        self.assertNotIn("usage_hourly", collector.figures_extra(App(), object()))


class Write(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="figures-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.path = os.path.join(self.tmp, "_tools", "monitor", "figures.json")

    def test_written_whole_and_the_owner_s(self):
        figures.write(self.path, {"taken": 1.0, "snapshot": {}})
        with open(self.path) as h:
            self.assertEqual(json.load(h), {"taken": 1.0, "snapshot": {}})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.path)) if n != "figures.json"], [], "no temp left")

    def test_the_loop_writes_each_poll_until_stopped(self):
        stop = threading.Event()
        app = FakeApp()
        t = threading.Thread(target=figures.loop, args=(app, self.path, 0.01, stop))
        t.start()
        for _ in range(200):
            if os.path.exists(self.path) and app.calls >= 2:
                break
            stop.wait(0.01)
        stop.set()
        t.join(5)
        self.assertGreaterEqual(app.calls, 2)
        with open(self.path) as h:
            self.assertIn("snapshot", json.load(h))


class TheCollectorRunsIt(unittest.TestCase):
    def test_main_starts_the_loop_where_the_factory_runs_a_server(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "collector", "collector.py")) as h:
            src = h.read()
        self.assertIn("figures.loop", src)
        self.assertIn('mcp.get("enabled")', src)


if __name__ == "__main__":
    unittest.main()
