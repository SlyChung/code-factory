"""Usage and data-stack sources of the collector . Temp dirs only; the only program run is a fake script."""
import datetime
import json
import os
import unittest

from _collector_support import (RESETS, Clock, Tree, epoch, usage_source, datastack_source, collector)


def parse(s):
    return datetime.datetime.fromisoformat(s)


class UsageMapping(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()

    def poll(self, **kw):
        self.src = usage_source.UsageSource(self.t.meter, self.t.threshold, clock=self.clock, **kw)
        return self.src.poll()

    def test_fixture_mapping(self):
        self.t.write_meter(used=15.8)
        u, src = self.poll()
        self.assertEqual(src, {"ok": True, "source": "meter"})
        self.assertEqual(u["used_pct"], 15.8)
        self.assertEqual(u["source"], "meter")
        self.assertEqual(u["reset_at"], "2026-10-15T05:00:00-04:00")
        self.assertEqual(u["week_start"], "2026-10-08T05:00:00-04:00")
        self.assertEqual(parse(u["reset_at"]) - parse(u["week_start"]), datetime.timedelta(days=7))
        self.assertEqual(u["observed_at"], usage_source.iso(RESETS - 3 * 86400 - 192, self.src.tz))
        self.assertTrue(u["observed_at"].endswith("-04:00"))
        self.assertEqual(set(u), {"used_pct", "target_pct", "week_start", "reset_at", "burn_pct_per_h_3h",
                                  "series_hourly", "observed_at", "source", "read_by"})
        self.assertEqual(u["series_hourly"][0]["source"], "meter")
        self.assertEqual(len(u["series_hourly"]), 1)           # one on the first successful read
        self.assertEqual(u["series_hourly"][0]["used_pct"], 15.8)
        self.assertIsNone(u["burn_pct_per_h_3h"])

    def test_week_start_is_an_instant_not_a_wall_clock_week(self):
        # reset 2026-11-05 05:00 in winter time (after the fall-back); 7 days earlier is 06:00 summer time, not 05:00
        self.t.write_meter(resets=epoch(2026, 11, 5, 10, 0))
        u, _ = self.poll()
        self.assertEqual(u["reset_at"], "2026-11-05T05:00:00-05:00")
        self.assertEqual(u["week_start"], "2026-10-29T06:00:00-04:00")

    def test_threshold_from_file_and_default(self):
        self.t.write_meter()
        self.assertEqual(self.poll()[0]["target_pct"], 87)      # no file: the gate's default
        for text, want in (("90\n", 90), ("62.5", 62.5), ("", 87), ("abc", 87), ("nan", 87), ("0", 87), ("101", 87)):
            with open(self.t.threshold, "w") as h:
                h.write(text)
            self.assertEqual(self.src.poll()[0]["target_pct"], want, repr(text))

    def test_bad_meters_give_null_and_a_bounded_reason(self):
        now = RESETS - 1000
        bad = {
            "malformed json": "{not json", "empty": "", "not an object": "[1,2]", "nan": '{"used_percentage": NaN, "resets_at": %d, "observed_at": %d}' % (RESETS, now),
            "infinity": '{"used_percentage": Infinity, "resets_at": %d, "observed_at": %d}' % (RESETS, now),
            "bool": '{"used_percentage": true, "resets_at": %d, "observed_at": %d}' % (RESETS, now),
            "string": '{"used_percentage": "5", "resets_at": %d, "observed_at": %d}' % (RESETS, now),
            "missing key": '{"used_percentage": 5, "resets_at": %d}' % RESETS,
            "out of range": '{"used_percentage": 140, "resets_at": %d, "observed_at": %d}' % (RESETS, now),
            "negative time": '{"used_percentage": 5, "resets_at": -1, "observed_at": %d}' % now,
            "binary": None,
        }
        for name, raw in bad.items():
            if raw is None:
                with open(self.t.meter, "wb") as h:
                    h.write(b"\xff\xfe\x00\x01")
            else:
                self.t.write_meter(raw=raw)
            u, src = self.poll()
            self.assertIsNone(u, name)
            self.assertFalse(src["ok"], name)
            self.assertLess(len(src["error"]), 160, name)
            self.assertNotIn("Traceback", src["error"], name)
        os.unlink(self.t.meter)
        u, src = self.poll()
        self.assertIsNone(u)
        self.assertEqual(src, {"ok": False, "error": "no meter file"})

    def test_meter_is_reread_on_every_poll(self):
        self.t.write_meter(used=10.0)
        self.assertEqual(self.poll()[0]["used_pct"], 10)
        self.t.write_meter(used=11.5)
        self.assertEqual(self.src.poll()[0]["used_pct"], 11.5)
        self.t.write_meter(raw="garbage")
        self.assertIsNone(self.src.poll()[0])
        self.t.write_meter(used=12.0)
        self.assertEqual(self.src.poll()[0]["used_pct"], 12)


class UsageSeries(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()
        self.src = usage_source.UsageSource(self.t.meter, self.t.threshold, clock=self.clock)

    def read(self, used, at):
        self.clock.t = at
        self.t.write_meter(used=used, observed=at)
        return self.src.poll()[0]

    def test_one_sample_per_hour_and_burn_slope(self):
        t0 = RESETS - 5 * 86400
        self.assertIsNone(self.read(10.0, t0)["burn_pct_per_h_3h"])          # one sample: null
        u = self.read(10.3, t0 + 1800)                                       # same hour: no new sample
        self.assertEqual(len(u["series_hourly"]), 1)
        self.assertIsNone(u["burn_pct_per_h_3h"])
        self.read(11.0, t0 + 3600)
        u = self.read(12.0, t0 + 7200)
        self.assertEqual([s["used_pct"] for s in u["series_hourly"]], [10, 11, 12])
        self.assertAlmostEqual(u["burn_pct_per_h_3h"], 1.0, places=6)
        u = self.read(14.0, t0 + 3 * 3600)
        # samples (0,10) (1,11) (2,12) (3,14): least squares slope 1.3
        self.assertAlmostEqual(u["burn_pct_per_h_3h"], 1.3, places=4)

    def test_samples_older_than_3h_do_not_count(self):
        t0 = RESETS - 5 * 86400
        self.read(10.0, t0)
        self.read(20.0, t0 + 3600)
        u = self.read(21.0, t0 + 6 * 3600)        # only the last sample is within 3 h of now
        self.assertIsNone(u["burn_pct_per_h_3h"])

    def test_slope_function(self):
        self.assertIsNone(usage_source.slope_per_hour([]))
        self.assertIsNone(usage_source.slope_per_hour([(0, 1)]))
        self.assertIsNone(usage_source.slope_per_hour([(5, 1), (5, 2)]))
        self.assertAlmostEqual(usage_source.slope_per_hour([(0, 0), (3600, 2), (7200, 4)]), 2.0)
        self.assertAlmostEqual(usage_source.slope_per_hour([(0, 4), (3600, 2)]), -2.0)

    def test_reset_change_clears_series_and_other_weekday_is_honoured(self):
        t0 = RESETS - 5 * 86400
        self.read(10.0, t0)
        self.read(11.0, t0 + 3600)
        self.assertEqual(len(self.src.poll()[0]["series_hourly"]), 2)
        # the new window ends on a Tuesday 03:30 local time: nothing about Thursday 05:00 may survive
        new_reset = epoch(2026, 10, 20, 7, 30)
        self.clock.t = t0 + 4000
        self.t.write_meter(used=1.0, resets=new_reset, observed=t0 + 4000)
        u = self.src.poll()[0]
        self.assertEqual(len(u["series_hourly"]), 1)
        self.assertEqual(u["series_hourly"][0]["used_pct"], 1)
        self.assertEqual(u["reset_at"], "2026-10-20T03:30:00-04:00")
        self.assertEqual(u["week_start"], "2026-10-13T03:30:00-04:00")
        self.assertEqual(parse(u["reset_at"]).weekday(), 1)

    def test_series_file_is_only_written_when_given_and_restores_for_the_same_reset(self):
        t0 = RESETS - 5 * 86400
        self.read(10.0, t0)
        self.read(11.0, t0 + 3600)
        self.assertEqual(os.listdir(self.t.meter_dir), ["meter.json"])      # no --series-file: nothing written
        f = os.path.join(self.t.root, "series.json")
        a = usage_source.UsageSource(self.t.meter, self.t.threshold, series_file=f, clock=self.clock)
        self.clock.t = t0 + 3600
        self.t.write_meter(used=11.0, observed=t0 + 3600)
        a.poll()
        self.assertTrue(os.path.isfile(f))
        self.assertEqual([x for x in os.listdir(self.t.root) if x.startswith(".series")], [])   # atomic: no temp left
        b = usage_source.UsageSource(self.t.meter, self.t.threshold, series_file=f, clock=self.clock)
        self.assertEqual(len(b.poll()[0]["series_hourly"]), 1)              # restored sample; none added (same hour)
        self.t.write_meter(used=1.0, resets=RESETS + 7 * 86400, observed=t0 + 3600)
        c = usage_source.UsageSource(self.t.meter, self.t.threshold, series_file=f, clock=self.clock)
        self.assertEqual(c.poll()[0]["series_hourly"][0]["used_pct"], 1)    # different reset: the old file is ignored

    def test_corrupt_series_file_is_ignored(self):
        f = os.path.join(self.t.root, "series.json")
        with open(f, "w") as h:
            h.write('{"resets_at": 1, "series": [{"t": "x"}]}')
        self.t.write_meter()
        s = usage_source.UsageSource(self.t.meter, self.t.threshold, series_file=f, clock=self.clock)
        self.assertEqual(len(s.poll()[0]["series_hourly"]), 1)


class DataStack(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.mono = Clock(1000.0)

    def src(self, **kw):
        return datastack_source.DataStackSource([self.t.status], clock=self.mono, **kw)

    def test_passthrough_keeps_every_key_and_the_order(self):
        text = '{"zeta": 1, "schema": 1, "stats": {"b": {"title": "B", "value": null, "error": {"code": "x"}}, "a": {"value": [3, 1, 2]}}, "généré": "ü", "empty": {}}'
        self.t.write_status(stdout=text)
        doc, src = self.src().get()
        self.assertEqual(src, {"ok": True})
        self.assertEqual(doc, json.loads(text))
        self.assertEqual(list(doc), ["zeta", "schema", "stats", "généré", "empty"])
        self.assertEqual(list(doc["stats"]), ["b", "a"])
        self.assertEqual(list(doc["stats"]["b"]), ["title", "value", "error"])

    def test_snapshot_and_endpoint_carry_it_untouched(self):
        text = '{"z": [1, {"y": 2, "x": 1}], "a": "é"}'
        self.t.write_status(stdout=text)
        app = self.t.app()
        snap = app.snapshot()
        self.assertEqual(snap["data_stack"], json.loads(text))
        self.assertEqual(list(snap["data_stack"]), ["z", "a"])
        self.assertEqual(list(snap["data_stack"]["z"][1]), ["y", "x"])
        self.assertEqual(snap["sources"]["data_stack"], {"ok": True})

    def test_failures_give_null_and_a_bounded_error(self):
        secret = "SECRET-PERSONAL-VALUE"
        cases = {
            "exit": dict(stdout="{}", exit_code=3, stderr=secret),
            "invalid json": dict(stdout="not json " + secret),
            "empty": dict(stdout=""),
        }
        for name, kw in cases.items():
            self.t.write_status(**kw)
            doc, src = self.src().get()
            self.assertIsNone(doc, name)
            self.assertEqual(set(src), {"ok", "error"}, name)
            self.assertFalse(src["ok"])
            self.assertLess(len(src["error"]), 120)
            self.assertNotIn(secret, src["error"], name)
        doc, src = datastack_source.DataStackSource([os.path.join(self.t.root, "missing")], clock=self.mono).get()
        self.assertIsNone(doc)
        self.assertFalse(src["ok"])
        self.assertNotIn(self.t.root, src["error"])

    def test_timeout(self):
        self.t.write_status(stdout="{}", sleep=5)
        s = self.src(timeout=0.5)
        doc, src = s.get()
        self.assertIsNone(doc)
        self.assertEqual(src, {"ok": False, "error": "timeout after 0.5s"})
        self.assertEqual(datastack_source.TIMEOUT, 20)

    def test_cache_window(self):
        s = self.src()
        for _ in range(3):
            s.get()
        self.assertEqual(self.t.runs(), 1)
        self.mono.t += 29
        s.get()
        self.assertEqual(self.t.runs(), 1)
        self.mono.t += 2
        s.get()
        self.assertEqual(self.t.runs(), 2)
        self.t.write_status(exit_code=1)       # a failure is cached for the same window
        self.mono.t += 31
        s.get()
        s.get()
        self.assertEqual(self.t.runs(), 3)
        self.assertEqual(datastack_source.CACHE_SECONDS, 30)

    def test_only_the_fake_script_runs_and_no_shell(self):
        s = self.src()
        self.assertEqual(s.argv, [self.t.status])
        self.assertTrue(self.t.status.startswith(self.t.root))
        # a "command" with shell metacharacters is one argv item, not interpreted
        evil = datastack_source.DataStackSource([self.t.status + "; touch " + os.path.join(self.t.root, "pwned")], clock=self.mono)
        self.assertIsNone(evil.get()[0])
        self.assertFalse(os.path.exists(os.path.join(self.t.root, "pwned")))

    def test_no_command_configured(self):
        doc, src = datastack_source.DataStackSource([]).get()
        self.assertIsNone(doc)
        self.assertEqual(src["error"], "no command configured")

    def test_defaults_are_left_to_the_settings(self):
        ap = collector.build_parser().parse_args([])
        self.assertIsNone(ap.port)          # monitor.port
        self.assertIsNone(ap.status_cmd)    # monitor.status_cmd
        self.assertIsNone(ap.config)        # $FACTORY_TOML, else factory.toml beside the kit
        self.assertFalse(ap.enable_handled)

    def test_settings_reach_the_collector_before_it_starts(self):
        import contextlib
        import io
        import factory_site
        import health_source
        import history_store
        saved = (factory_site.SITE, collector.COOKIE_NAME, health_source.RECOMPUTE_AT, health_source.WORKING_DAY_FILES,
                 history_store.MODEL_WEIGHT, history_store.DEFAULT_MODEL_WEIGHT)

        def restore():
            factory_site.use(saved[0])
            collector.COOKIE_NAME, health_source.RECOMPUTE_AT, health_source.WORKING_DAY_FILES = saved[1:4]
            history_store.MODEL_WEIGHT, history_store.DEFAULT_MODEL_WEIGHT = saved[4:]
        self.addCleanup(restore)
        t = Tree()
        self.addCleanup(t.close)
        toml = t.factory_toml(extra='\n[monitor]\ntitle = "TOYS"\ncookie_name = "toy_cookie"\ntmux_session = "toy-mon"\n'
                                    'recompute_at = "04:30"\nworking_day_files = 7\npace_tolerance = 2.5\n'
                                    'model_weights = {opus = 4, haiku = 2, default = 1}\n')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            collector.main(["--config", toml, "--print-tmux-session"])
        self.assertEqual(out.getvalue(), "toy-mon\n")
        with self.assertRaises(SystemExit):      # stops at the argument checks, after the settings are applied
            collector.main(["--config", toml, "--poll-interval", "0"])
        self.assertEqual(collector.COOKIE_NAME, "toy_cookie")
        self.assertEqual((health_source.RECOMPUTE_AT, health_source.WORKING_DAY_FILES), ((4, 30), 7))
        self.assertEqual((history_store.MODEL_WEIGHT, history_store.DEFAULT_MODEL_WEIGHT), ({"Opus": 4.0, "Haiku": 2.0}, 1.0))
        block = factory_site.SITE.block()
        self.assertEqual((block["title"], block["pace_tolerance"], block["owner"]["mailbox"]), ("TOYS", 2.5, "amelia"))

    def test_unreadable_settings_stop_the_collector_with_the_reason(self):
        with self.assertRaises(SystemExit) as e:
            collector.main(["--config", "/nonexistent/factory.toml"])
        self.assertIn("cannot read the factory's settings", str(e.exception.code))


class PollBroadcast(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.clock = Clock()

    def drain(self, sub):
        out = []
        while not sub.q.empty():
            out.append(sub.q.get_nowait())
        return out

    def test_events_only_on_change(self):
        self.t.write_meter(used=10.0)
        app = self.t.app(clock=self.clock, data_stack_cache=0)
        sub = app.subscribe()
        app.poll_once()
        self.assertEqual(sorted(e for e, _ in self.drain(sub)), ["data_stack", "sources", "usage"])
        app.poll_once()
        self.assertEqual(self.drain(sub), [])
        self.t.write_meter(used=12.0)
        ev = self.drain(sub) or None
        app.poll_once()
        ev = self.drain(sub)
        self.assertEqual([e for e, _ in ev], ["usage"])
        self.assertEqual(ev[0][1]["used_pct"], 12)
        self.t.write_status(stdout='{"schema": 2}')
        app.poll_once()
        ev = self.drain(sub)
        self.assertEqual([e for e, _ in ev], ["data_stack"])
        os.unlink(self.t.meter)
        app.poll_once()
        ev = dict(self.drain(sub))
        self.assertIsNone(ev["usage"])
        self.assertEqual(ev["sources"]["usage"], {"ok": False, "error": "no meter file"})


if __name__ == "__main__":
    unittest.main()
