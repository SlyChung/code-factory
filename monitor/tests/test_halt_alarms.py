"""V20 (H5): no alarm fires because of a halt. What the watcher, the floor and the board raised inside a halted span
(silence, a stuck letter, an order past its limit, an agent not working, the fleet alarm) is served `held: true`, and
Health shows it muted, never red; what was raised before the halt began stays as it was. Without a start in the
record, what was raised since the record file's own time is held, as the kit's clocks take it; a stuck order never
is (H-9 of the halt review). An order's age on the work document leaves halted time out, so no
order goes past its limit because of a halt.

    python3 -m unittest discover -s tests -p 'test_halt_alarms.py'     (from monitor/)
"""
import copy
import json
import os
import sys
import types
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON
from test_halt_shown import WithSite, halt_dir
import test_v19_5_work as W

Z = "%Y-%m-%dT%H:%M:%SZ"


def zulu(t):
    import datetime
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(Z)


class Halts(WithSite, Base):
    """The halt record and the watcher's log, in a temporary factory."""

    def setUp(self):
        super().setUp()
        self.halt = halt_dir(self.tmp)
        os.makedirs(self.halt)
        self.use_halt(self.halt)
        self.pokes = os.path.join(self.tmp, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(self.pokes))
        site = copy.copy(factory_site.SITE)
        site.pokes = self.pokes
        factory_site.use(site)

    def halted(self, since, why="the update is built"):
        with open(os.path.join(self.halt, "halt.json"), "w") as h:
            json.dump({"since": zulu(since), "why": why, "now": False}, h)

    def span(self, a, b):
        with open(os.path.join(self.halt, "spans.jsonl"), "a") as h:
            h.write(json.dumps({"halted": zulu(a), "resumed": zulu(b), "why": None, "now": False}) + "\n")

    def line(self, **e):
        with open(self.pokes, "a") as h:
            h.write(json.dumps(e) + "\n")


class Held(Halts):
    def watch(self):
        src = self.source()
        src.compute()
        return src.document()[1]["watch"]

    def test_silence_and_the_alarm_raised_inside_the_halt_are_held(self):
        self.halted(NOON - 7200)
        self.line(kind="silent", agent="builders", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="alarm", t=NOON - 2400, since=NOON - 3000, line="5 of 9 agents silent", cause="silence")
        w = self.watch()
        self.assertEqual(w["silent"], [{"agent": "builders", "since": "2026-10-12T11:00:00-04:00", "held": True}])
        self.assertTrue(w["alarm"]["held"])
        self.assertTrue(self.source().alarm_now()["held"], "the banner hears it held too")

    def test_what_was_raised_before_the_halt_stays_as_it_was(self):
        self.halted(NOON - 7200)
        self.line(kind="silent", agent="builders", since=NOON - 10800, t=NOON - 9000)
        self.line(kind="alarm", t=NOON - 9000, since=NOON - 9600, line="5 of 9 agents silent", cause="silence")
        w = self.watch()
        self.assertEqual(w["silent"], [{"agent": "builders", "since": "2026-10-12T09:00:00-04:00"}])
        self.assertNotIn("held", w["alarm"])

    def test_after_the_resume_what_the_halt_raised_is_still_held_and_what_followed_is_not(self):
        self.span(NOON - 7200, NOON - 1800)
        self.line(kind="silent", agent="builders", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="silent", agent="gauges", since=NOON - 900, t=NOON - 600)
        held = {s["agent"]: s.get("held", False) for s in self.watch()["silent"]}
        self.assertEqual(held, {"builders": True, "gauges": False})

    def test_a_record_that_cannot_be_read_holds_from_its_file_s_own_time(self):
        # H-9 of the halt review: the start is the record file's own time, as the kit's clocks take it (halt.read),
        # not the last resume, nor the start of the log
        self.span(NOON - 20000, NOON - 5000)
        record = os.path.join(self.halt, "halt.json")
        with open(record, "w") as h:
            h.write("{")
        os.utime(record, (NOON - 4000, NOON - 4000))
        self.line(kind="silent", agent="builders", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="silent", agent="gauges", since=NOON - 6000, t=NOON - 3000)   # inside the finished halt
        self.line(kind="silent", agent="keeper", since=NOON - 4500, t=NOON - 3000)   # after the resume, before the record
        self.line(kind="silent", agent="ops", since=NOON - 30000, t=NOON - 3000)            # before every halt
        held = {s["agent"]: s.get("held", False) for s in self.watch()["silent"]}
        self.assertEqual(held, {"builders": True, "gauges": True, "keeper": False, "ops": False})

    def test_a_record_that_cannot_be_read_and_no_resume_holds_nothing_from_before_it(self):
        record = os.path.join(self.halt, "halt.json")
        with open(record, "w") as h:
            h.write("{")
        os.utime(record, (NOON - 4000, NOON - 4000))
        self.line(kind="silent", agent="ops", since=NOON - 3 * 86400, t=NOON - 3000)
        self.line(kind="alarm", t=NOON - 86400, since=NOON - 2 * 86400, line="5 of 9 agents silent", cause="silence")
        w = self.watch()
        self.assertNotIn("held", w["silent"][0], "a silence from days before the halt is still red")
        self.assertNotIn("held", w["alarm"])

    def test_a_letter_marked_stuck_inside_the_halt_is_held(self):
        self.halted(NOON - 7200)
        self.put("builders/2026-10-12-orchestrator-t2-go.md")
        self.put("builders/2026-10-11-orchestrator-t2-old.md")
        self.line(kind="stuck", agent="builders", letter="2026-10-12-orchestrator-t2-go.md", pokes=3,
                  since=NOON - 3600, t=NOON - 3000)
        self.line(kind="stuck", agent="builders", letter="2026-10-11-orchestrator-t2-old.md", pokes=3,
                  since=NOON - 86400, t=NOON - 80000)
        got = {s["letter"][:10]: s.get("held", False) for s in self.source().stuck_now()}
        self.assertEqual(got, {"2026-10-12": True, "2026-10-11": False})

    def test_never_halted_holds_nothing(self):
        self.line(kind="silent", agent="builders", since=NOON - 3600, t=NOON - 3000)
        self.line(kind="alarm", t=NOON - 2400, since=NOON - 3000, line="5 of 9 agents silent", cause="silence")
        w = self.watch()
        self.assertNotIn("held", w["silent"][0])
        self.assertNotIn("held", w["alarm"])


class Floor(Halts):
    """The floor is the kit's own reader (bin/floor.health_at); a stand-in gives its shape."""

    def setUp(self):
        super().setUp()
        site = copy.copy(factory_site.SITE)
        site.floor = os.path.join(self.tmp, "_tools", "floor")
        factory_site.use(site)
        iso = lambda t: zulu(t).replace("Z", "+00:00")   # noqa: E731
        self.shape = {
            "stuck": [{"order": "wo7", "task": "p1-t2-builders", "stage": "tests", "waits_on": "builders",
                       "since": iso(NOON - 3600)},
                      {"order": "wo3", "task": "p1-t1-builders", "stage": "build", "waits_on": "gauges",
                       "since": iso(NOON - 90000)}],
            "held": [], "waiting": [], "days": [], "trades_today": {},
            "idle_free": [{"trade": "builders", "hours": 30, "free": "wo9"}],
            "findings": [{"tone": "red", "what": "builders not working: 3 told, no reply", "since": iso(NOON - 3000)},
                         {"tone": "amber", "what": "left a letter", "letter": "x.md", "since": iso(NOON - 3000)}],
            "board": {"for_owner": [{"order": "wo11", "agent": "gauges", "why": "held 30 h"},
                                    {"order": "wo12", "agent": "builders", "why": "stuck"}]}}
        fake = types.ModuleType("floor")
        fake.health_at = lambda *a, **k: copy.deepcopy(self.shape)
        before = sys.modules.get("floor")
        sys.modules["floor"] = fake
        self.addCleanup(lambda: sys.modules.__setitem__("floor", before) if before else sys.modules.pop("floor", None))

    def floor(self):
        return self.source().floor_now()

    def test_while_halted_the_floor_s_red_items_raised_inside_it_are_held(self):
        self.halted(NOON - 7200)
        f = self.floor()
        self.assertEqual([s.get("held", False) for s in f["stuck"]], [True, False])
        self.assertTrue(f["idle_free"][0]["held"], "an idle trade while halted is the halt")
        self.assertTrue(f["board"]["for_owner"][0]["held"])
        self.assertEqual([x.get("held", False) for x in f["findings"]], [True, False], "only the red ones")

    def test_a_factory_toml_not_taken_up_is_never_held(self):
        # review 12 of v21.5: edited while halted, it is still wrong after it, and a halt never made it so
        self.halted(NOON - 7200)
        self.shape["findings"][0]["kind"] = "config"
        self.assertEqual([x.get("held", False) for x in self.floor()["findings"]], [False, False])

    def test_a_stuck_order_is_never_held(self):
        # H-9 of the halt review: the board's "stuck" has no start, and a halt never made an order stuck
        self.halted(NOON - 7200)
        f = self.floor()
        self.assertNotIn("held", f["board"]["for_owner"][1])

    def test_not_halted_the_floor_is_as_the_kit_gave_it(self):
        self.assertEqual(self.floor(), self.shape)

    def test_resumed_items_with_no_start_are_no_longer_held(self):
        self.span(NOON - 7200, NOON - 1800)
        f = self.floor()
        self.assertEqual([s.get("held", False) for s in f["stuck"]], [True, False])
        self.assertNotIn("held", f["idle_free"][0])
        self.assertNotIn("held", f["board"]["for_owner"][0])


class PastTheLimit(unittest.TestCase):
    def test_an_order_s_age_leaves_halted_time_out(self):
        H = W.H
        plain = W.by_id(W.build(held_limit_hours=24)["orders"])
        self.assertEqual(plain["p1-t1305-wo11-store-the-piece"]["hold"]["age"], 50 * H)
        doc = W.build(held_limit_hours=24, halts=[{"from": W.NOW - 40 * H, "to": W.NOW - 10 * H}])
        self.assertEqual(W.by_id(doc["orders"])["p1-t1305-wo11-store-the-piece"]["hold"]["age"], 20 * H)
        self.assertNotIn("p1-t1305-wo11-store-the-piece", doc["summary"]["past_limit"]["others"], "not past its limit because of a halt")
        self.assertEqual(doc["health"]["summary"]["others"], len(doc["summary"]["past_limit"]["others"]))

    def test_what_waits_on_the_owner_keeps_its_wall_clock_age(self):
        # H-12 of the halt review: the owner was not halted; a run request 30 h on him shows 30 h and is past the limit
        H = W.H
        doc = W.build(held_limit_hours=24, halts=[{"from": W.NOW - 30 * H, "to": W.NOW, "open": True}])
        orders = W.by_id(doc["orders"])
        self.assertEqual((orders["p1-t1503-wo6-store-the-piece"]["hold"]["kind"], orders["p1-t1503-wo6-store-the-piece"]["hold"]["age"]), ("run", 30 * H))
        self.assertEqual(orders["p1-t1502-wo5-store-the-piece"]["hold"]["age"], 5 * H, "a question to the owner too")
        self.assertEqual(orders["p1-t1305-wo11-store-the-piece"]["hold"]["age"], 20 * H, "what waits on anyone else leaves the halt out")
        # M-5 (package 19): a stuck order, which the Board lists under "Needs you", keeps its wall-clock age too
        self.assertEqual((orders["p1-t1302-wo12-store-the-piece"]["hold"]["kind"], orders["p1-t1302-wo12-store-the-piece"]["hold"]["age"]), ("stuck", 4 * H))
        stuck_row = [w for w in doc["health"]["waiting"] if w["order"] == "p1-t1302-wo12-store-the-piece"]
        self.assertEqual([(w["row"], w["age"]) for w in stuck_row], [("stuck", 4 * H)], "Health's waiting chart too")
        self.assertEqual(doc["summary"]["stuck"], ["p1-t1302-wo12-store-the-piece"])
        self.assertEqual(doc["summary"]["past_limit"], {"you": ["p1-t1503-wo6-store-the-piece"], "others": []})
        self.assertEqual(doc["health"]["summary"]["you"], 1)

    def test_the_work_source_reads_the_halted_spans_from_the_record(self):
        import tempfile
        import shutil
        import work_source
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.halt = tmp
        factory_site.use(site)
        with open(os.path.join(tmp, "spans.jsonl"), "w") as h:
            h.write(json.dumps({"halted": zulu(NOON - 7200), "resumed": zulu(NOON - 3600), "why": None,
                                "now": False}) + "\n")
        self.assertEqual([(s["from"], s["to"]) for s in work_source.halts(NOON)], [(NOON - 7200, NOON - 3600)])


if __name__ == "__main__":
    unittest.main()
