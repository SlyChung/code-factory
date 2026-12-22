#!/usr/bin/env python3
"""v21.4 (K3): the factory's state in one file and one line, each pass: each agent's state, the pace, the places, the
counts and every red item on Health.

    python3 -m unittest discover -s bin/tests -p 'test_v21_4_status.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_places as V  # noqa: E402

NOW, MIN, HOUR = V.NOW, V.MIN, V.HOUR


class Status(V.Places):
    ceiling = 3

    def setUp(self):
        super().setUp()
        import statusfile
        self.S = statusfile
        self.addCleanup(setattr, statusfile, "installed_cli", statusfile.installed_cli)
        statusfile.installed_cli = lambda: "2.1.360"
        # the fixture's orders are stamped by the machine's clock, long before NOW: no limit of theirs is reached
        self.write_config(V.Wd.CONFIG + "\n[floor]\nstall_hours = 99999\n\n[board]\nextra_places_max = 3\n"
                          "held_limit_hours = 99999\n")
        V.write_meter(self.config(), 40, NOW)
        self.database(NOW)                        # the monitor's collector, running

    def lanes_now(self, **state):
        return {s: dict({"state": "idle", "context_tokens": 90000, "last_call": NOW - 10 * MIN, "subs_running": 0},
                        **({"state": state[s]} if s in state else {})) for s in self.up}

    def build(self, now=NOW, lanes=None):
        return self.S.build(self.config(), now, lanes=self.lanes_now() if lanes is None else lanes,
                            running=lambda stem: stem in self.up)

    def state_of(self, stem, **kw):
        return self.build(**kw)["agents"][stem]

    def readings(self, **agents):
        path = os.path.join(os.path.dirname(self.config().at_root(self.config().gate["meter_file"])), "readings.json")
        with open(path, "w") as h:
            json.dump({"agents": agents}, h)

    def red_finding(self, what="readers has stopped with job-7 picked"):
        import floor
        floor.find(self.config(), "readers", what, NOW - HOUR, cause={"kind": "stopped", "agent": "readers"})


    def database(self, beat, failing=()):
        import fleetfresh
        path = fleetfresh.history_db(self.config())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.chmod(os.path.dirname(path), 0o700)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
        import history_store
        store = history_store.HistoryStore(path, str, clock=lambda: beat)
        store.keep_failing(list(failing))
        store.tick()
        store.close()


class EachState(Status):
    def test_working_by_its_order_and_by_its_turn(self):
        got = self.state_of("builders")
        self.assertEqual((got["state"], got["orders"]), ("working", [{"id": self.wo, "status": "picked"}]))
        self.assertEqual(self.state_of("keeper")["state"], "idle")
        self.assertEqual(self.state_of("keeper", lanes=self.lanes_now(keeper="working"))["state"], "working")

    def test_waiting_on_a_verdict(self):
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        got = self.build(NOW + HOUR)
        self.assertEqual(got["agents"]["builders"]["state"], "verdict")
        self.assertEqual(got["counts"]["waiting"], 1)

    def test_cleared_with_its_reason_until_its_next_turn(self):
        import theloop
        theloop.record_clear(self.config(), "keeper", "cleared", "idle after housekeeping", NOW - MIN)
        theloop.record_clear(self.config(), "keeper", "did not take", "another", NOW)
        got = self.state_of("keeper")
        self.assertEqual((got["state"], got["clear_why"]), ("cleared", "idle after housekeeping"))
        self.assertLess(got["last_turn"], got["last_clear"])
        lanes = self.lanes_now()
        lanes["keeper"]["last_call"] = NOW
        self.assertEqual(self.state_of("keeper", lanes=lanes)["state"], "idle")

    def test_a_pane_that_prints_is_no_turn(self):
        import theloop
        theloop.record_clear(self.config(), "keeper", "cleared", "idle after housekeeping", NOW - MIN)
        lanes = self.lanes_now()
        lanes["keeper"] = {"state": "idle", "last_call": NOW, "pane": True}
        got = self.state_of("keeper", lanes=lanes)
        self.assertEqual((got["state"], got["last_turn"]), ("cleared", None))

    def test_down(self):
        self.up.discard("keeper")
        self.assertEqual(self.state_of("keeper")["state"], "down")

    def test_its_own_figure_and_whether_its_cli_is_the_older(self):
        week = {"seven_day": {"used_percentage": 76, "resets_at": V.RESETS}}
        self.readings(keeper={"limits": week, "read_at": NOW, "responded_at": NOW - HOUR, "version": "2.1.356"},
                      readers={"limits": week, "read_at": NOW, "responded_at": NOW, "version": "2.1.360"},
                      builders={"limits": {}, "read_at": NOW, "version": None})
        got = self.build()["agents"]
        self.assertEqual([got[s]["cli_old"] for s in ("keeper", "readers", "builders")], [True, False, None])
        self.assertEqual((got["keeper"]["usage"]["used"], got["builders"]["usage"]), (76, None))
        self.assertLess(got["keeper"]["usage"]["responded"], got["keeper"]["usage"]["at"])
        self.assertEqual(got["keeper"]["context"], 90000)


class TheLine(Status):
    def test_all_is_well(self):
        doc = self.build()
        self.assertEqual((doc["word"], doc["red"], doc["unread"]), ("OK", [], []))
        self.assertRegex(doc["line"], r"^OK \d\d:\d\d \| pace go 40/56 \| working 1 \| ready \d+ \| waiting 0 \| "
                                      r"meter 40% \(0 stale\) \| flags 0$")
        self.assertEqual(doc["line"].split()[1], doc["at"][11:16])

    def test_not_ok_while_a_red_item_stands_and_it_is_listed_with_its_time(self):
        self.red_finding()
        doc = self.build()
        self.assertEqual(doc["line"].split()[0], "RED")
        self.assertIn("flags 1", doc["line"])
        x, = doc["red"]
        self.assertEqual((x["kind"], x["text"]), ("loop", "readers has stopped with job-7 picked"))
        self.assertEqual(x["since"], self.S._iso(self.config(), NOW - HOUR))

    def test_one_with_no_time_of_its_own_keeps_when_it_was_first_listed(self):
        issues = os.path.join(self.root, "mail", "issues")
        os.makedirs(issues, exist_ok=True)
        import fleetwatch
        with open(self.tmux_up, "w") as h:
            h.write("\n")
        fleetwatch.record(self.config(), {"kind": "down", "agent": "keeper", "t": NOW - HOUR})
        red = self.S.write(self.config(), NOW, lanes={}, running=lambda s: True)["red"]
        self.assertEqual([(x["text"], x["since"]) for x in red],
                         [("keeper: session down", self.S._iso(self.config(), NOW - HOUR))])

    def test_a_hold_says_until_when(self):
        V.write_meter(self.config(), 80, NOW)
        doc = self.build()
        self.assertTrue(doc["pace"]["holding"])
        self.assertIn("| pace hold 80/56 until %s |" % doc["pace"]["resumes"][11:16], doc["line"])

    def test_a_part_that_cannot_be_read_is_named_and_never_ok(self):
        with open(self.config().at_root(self.config().gate["meter_file"]), "w") as h:
            h.write("{")
        doc = self.build()
        self.assertEqual((doc["word"], doc["meter"]), ("UNREAD", None))
        self.assertTrue(any(x.startswith("meter: ") for x in doc["unread"]), doc["unread"])
        self.assertEqual(doc["agents"]["builders"]["state"], "working", "the others stand")

    def test_never_ok_while_the_watchers_own_passes_fail(self):
        doc = self.S.build(self.config(), NOW, lanes=self.lanes_now(), running=lambda s: True, failed="KeyError")
        self.assertEqual((doc["word"], doc["unread"]), ("UNREAD", ["a pass of the watcher: KeyError"]))

    def test_a_pass_that_says_its_own_failure_counts_too(self):
        """Review 3: the repairs' pass, the monitor's, the pace, the places and the pokes catch their own."""
        import places
        import repair
        F = self.fleetwatch
        self.addCleanup(F.FAILING.clear)
        for module, name, run, said in (
                (repair, "sweep", lambda: F.repair_pass(self.config(), NOW), "repair KeyError"),
                (places, "step", lambda: list(F.turn(self.config(), NOW)), "places KeyError")):
            with self.subTest(part=said):
                real = getattr(module, name)
                setattr(module, name, lambda *a, **k: {}["x"])
                try:
                    run()
                finally:
                    setattr(module, name, real)
                F.status_written(self.config(), NOW)
                with open(self.S.paths(self.config())[0]) as h:
                    self.assertIn("a pass of the watcher: " + said, json.load(h)["unread"])
                run()
                F.status_written(self.config(), NOW)
                with open(self.S.paths(self.config())[0]) as h:
                    self.assertFalse([x for x in json.load(h)["unread"] if x.startswith("a pass")])

    def test_a_record_behind_healths_red_items_that_cannot_be_read(self):
        """Review 3: its readers take a damaged file as an empty one, and a red item was gone from the line."""
        import floor
        import permstops
        self.red_finding()
        self.assertEqual(self.build()["word"], "RED")
        prompts = permstops.paths(self.config())[1]
        for path in (floor.findings_path(self.config()), os.path.join(floor.folder(self.config()), "orders.json"), prompts):
            with self.subTest(file=os.path.basename(path)):
                was = open(path).read() if os.path.exists(path) else None
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as h:
                    h.write("{")
                doc = self.build()
                self.assertIn("%s: JSONDecodeError" % os.path.basename(path), doc["unread"])
                self.assertEqual(doc["word"], "UNREAD" if "findings" in path else "RED", "what can be read is listed")
                os.remove(path) if was is None else open(path, "w").write(was)

    def test_when_an_item_began_outlives_a_pass_that_could_not_read(self):
        real = self.S.red
        self.addCleanup(setattr, self.S, "red", real)
        undated = [{"kind": "mcp", "text": "the server is down", "since": "2027-01-15T07:00:00+00:00"}]
        self.S.red = lambda *a, **k: undated
        self.S.write(self.config(), NOW, lanes={}, running=lambda s: True)
        self.S.red = lambda *a, **k: {}["x"]
        for i in (1, 2):
            self.assertIsNone(self.S.write(self.config(), NOW + i * MIN, lanes={}, running=lambda s: True)["red"])
        got = []
        self.S.red = lambda config, rec, now, was=(), collected=None: got.extend(was) or []
        self.S.write(self.config(), NOW + 3 * MIN, lanes={}, running=lambda s: True)
        self.assertEqual(got, undated)

    def test_a_record_left_damaged_grows_nothing(self):
        import floor
        self.red_finding()
        with open(floor.record_path(self.config()), "w") as h:
            h.write("{")
        for i in range(3):
            doc = self.S.write(self.config(), NOW + i * MIN, lanes={}, running=lambda s: True)
        self.assertEqual((len(doc["red"]), doc.get("last_red")), (1, None))

    def test_a_pass_that_no_longer_runs_is_not_failing(self):
        """Review 4: halted or shut, nothing says whether the pace's pass, the places' or the pokes' would run."""
        F = self.fleetwatch
        self.addCleanup(F.FAILING.clear)
        for part in ("pace", "places", "pokes", "repair"):
            F.own_failure(part, KeyError("x"))
        self.addCleanup(setattr, F, "gate_is_shut", F.gate_is_shut)
        F.gate_is_shut = lambda c, now=None: True
        F.status_written(self.config(), NOW)
        self.assertEqual(F.FAILING, {"repair": "KeyError"}, "it runs, shut or not")

    def test_tmux_that_cannot_be_asked_is_no_agent_down(self):
        import health_source
        self.addCleanup(setattr, health_source, "tmux_sessions", health_source.tmux_sessions)
        health_source.tmux_sessions = lambda: None
        doc = self.S.build(self.config(), NOW, lanes=self.lanes_now())
        self.assertEqual({a["state"] for a in doc["agents"].values()}, {"unknown"})
        self.assertEqual((doc["word"], doc["unread"]), ("UNREAD", ["sessions: not known"]))

    def test_halted_and_shut(self):
        self.gate = True
        self.assertEqual(self.build()["word"], "SHUT")
        import halt
        os.makedirs(halt.folder(self.config()), exist_ok=True)
        with open(halt.path(self.config()), "w") as h:
            json.dump({"since": halt.iso(NOW - MIN), "why": None, "now": False}, h)
        self.assertEqual(self.build()["word"], "HALTED")

    def test_the_meters_stale_writers_are_counted_and_named(self):
        path = self.config().at_root(self.config().gate["meter_file"])
        with open(path) as h:
            got = json.load(h)
        with open(path, "w") as h:
            json.dump(dict(got, stale=["keeper", "readers"]), h)
        doc = self.build()
        self.assertEqual(doc["meter"]["stale"], ["keeper", "readers"])
        self.assertIn("(2 stale)", doc["line"])


class TheCollectorsOwn(Status):
    def test_a_part_of_it_that_keeps_failing_is_red_while_it_runs(self):
        self.database(NOW, [{"source": "work", "since": "2027-01-15T07:00:00+00:00", "error": "KeyError"}])
        self.assertEqual([(x["kind"], x["text"]) for x in self.build()["red"]],
                         [("failing", "work: failing since 2027-01-15 07:00, KeyError")])

    def test_one_that_has_stopped_is_said_and_never_ok(self):
        self.database(NOW - HOUR)
        doc = self.build(lanes={})
        self.assertEqual((doc["red"], doc["unread"], doc["word"]), ([], ["monitor: stopped"], "UNREAD"))

    def test_with_no_lane_to_read_a_state_is_not_guessed(self):
        got = {s: a["state"] for s, a in self.build(lanes={})["agents"].items()}
        self.assertEqual((got["builders"], got["keeper"]), ("working", "unknown"), "a picked order says so; nothing else")

    def test_a_factory_that_runs_no_monitor_is_not_told_so_each_pass(self):
        config = self.config()
        config.monitor["enabled"] = False
        self.assertEqual(self.S.build(config, NOW, lanes={}, running=lambda s: True)["unread"], [])


class TheFiles(Status):
    def read(self):
        with open(self.S.paths(self.config())[0]) as h:
            doc = json.load(h)
        with open(self.S.paths(self.config())[1]) as h:
            return doc, h.read()

    def test_whole_or_as_it_was(self):
        self.S.write(self.config(), NOW, lanes={}, running=lambda s: True)
        doc, line = self.read()
        self.assertEqual(line, doc["line"] + "\n")
        real = os.replace
        self.addCleanup(setattr, os, "replace", real)

        def stops(a, b):
            raise OSError("the disk is full")
        os.replace = stops
        with self.assertRaises(OSError):
            self.S.write(self.config(), NOW + MIN, lanes={}, running=lambda s: True)
        self.assertEqual(self.read(), (doc, line), "never half written")

    def test_the_watcher_writes_it_whatever_the_pass_did(self):
        self.assertIsNone(self.fleetwatch.status_written(self.config(), NOW))
        self.assertEqual(self.read()[0]["t"], NOW)
        os.replace, real = (lambda a, b: (_ for _ in ()).throw(OSError("x"))), os.replace
        self.addCleanup(setattr, os, "replace", real)
        self.assertIn("cannot be written: OSError", self.fleetwatch.status_written(self.config(), NOW))

    def test_it_sends_nothing_and_types_nothing(self):
        def tree():
            return sorted(os.path.join(d, f) for d, _, files in os.walk(os.path.join(self.root, "mail")) for f in files)
        before = tree()
        self.red_finding()
        self.fleetwatch.status_written(self.config(), NOW)
        self.assertEqual((tree(), self.typed_keys()), (before, []))


if __name__ == "__main__":
    unittest.main()
