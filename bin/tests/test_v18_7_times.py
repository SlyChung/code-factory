#!/usr/bin/env python3
"""v18.7 (K3.1, times): how long things take, from the kit's own records, as a count, a median, a ninth decile and the
oldest still open, in hours (bin/factorytimes.py):

  order in <stage>        the floor's log (<tools_dir>/floor/floor.jsonl): an order's issue, moves and placings
  letter to first read    the read hook's record (<tools_dir>/watch/reads.jsonl) against the letter's Date line
  request to its run      the run numbers (first sight) against the verdict's When line
  question to its ruling  the vault's provisional decisions: made, then answered
  a task's hours          v18.5's timeline (bin/tasktime.py), by what it waited on

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_times.py'
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
import factorytimes  # noqa: E402

H = 3600.0
T0 = datetime.datetime(2026, 11, 20, 9, 0, tzinfo=datetime.timezone.utc).timestamp()


class Stats(unittest.TestCase):
    def test_count_median_ninth_decile_oldest_open(self):
        got = factorytimes.stats("x", [1.0, 2.0, 3.0, 4.0, 10.0], [7.5, 2.0])
        self.assertEqual(got, {"kind": "x", "count": 5, "median": 3.0, "p90": 10.0, "open": 2, "oldest_open": 7.5})

    def test_none_yet(self):
        self.assertEqual(factorytimes.stats("x", [], [])["count"], 0)


class OrderStages(unittest.TestCase):
    def test_each_stage_and_the_one_still_open(self):
        n = "wo-%d" % 1
        log = [{"kind": "issue", "order": n, "task": "clock-t2", "trade": "builders", "t": T0},
               {"kind": "move", "order": n, "from": "issued", "to": "tests out", "t": T0 + 1 * H},
               {"kind": "move", "order": n, "from": "tests out", "to": "tests with the inspector", "t": T0 + 4 * H},
               {"kind": "move", "order": n, "from": "tests with the inspector", "to": "code out", "t": T0 + 6 * H}]
        got = {s["kind"]: s for s in factorytimes.order_stages(log, T0 + 10 * H)}
        self.assertEqual(got["order in issued"]["median"], 1.0)
        self.assertEqual(got["order in tests out"]["median"], 3.0)
        self.assertEqual(got["order in tests with the inspector"]["median"], 2.0)
        self.assertEqual((got["order in code out"]["count"], got["order in code out"]["oldest_open"]), (0, 4.0))


class TheRest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="times-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_a_letter_to_its_first_read(self):
        mail = os.path.join(self.tmp, "mail", "builders")
        os.makedirs(mail)
        name = "2026-11-20-keeper-clock-t2-a-note.md"
        with open(os.path.join(mail, name), "w") as h:
            h.write("**From:** keeper\n**Date:** 2026-11-20 09:00 +00:00\n\nBody.\n")
        reads = [{"agent": "builders", "letter": name, "first_read": "2026-11-20T11:30:00Z"}]
        got = factorytimes.letter_reads(reads, os.path.join(self.tmp, "mail"), {"builders": "builders"})
        self.assertEqual(got["median"], 2.5)

    def test_a_date_only_letter_starts_at_its_file_s_time(self):
        """The review of #40, item 5: an agent's letter carries its date with no clock; read as midnight it made a
        one-minute read fifteen hours. With no clock on the Date line, the span starts at the file's time."""
        mail = os.path.join(self.tmp, "mail", "builders")
        os.makedirs(mail)
        name = "2026-11-20-keeper-clock-t2-a-note.md"
        path = os.path.join(mail, name)
        with open(path, "w") as h:
            h.write("**From:** keeper\n**Date:** 2026-11-20\n\nBody.\n")
        written = datetime.datetime(2026, 11, 20, 15, 19, tzinfo=datetime.timezone.utc).timestamp()
        os.utime(path, (written, written))
        reads = [{"agent": "builders", "letter": name, "first_read": "2026-11-20T15:20:00Z"}]
        got = factorytimes.letter_reads(reads, os.path.join(self.tmp, "mail"), {"builders": "builders"})
        self.assertLess(got["median"], 0.1)

    def test_a_request_to_its_run(self):
        numbers = [{"n": 1, "id": "r1", "seen": T0}, {"n": 2, "id": "r2", "seen": T0}]
        got = factorytimes.request_runs(numbers, {"r1": T0 + 3 * H}, T0 + 5 * H)
        self.assertEqual((got["count"], got["median"], got["open"], got["oldest_open"]), (1, 3.0, 1, 5.0))

    def test_a_question_to_its_ruling(self):
        local = datetime.datetime(2026, 11, 20, 9, 0).timestamp()
        decisions = {"D-001": {"made": "2026-11-20T09:00", "answered": "2026-11-20T15:00", "provisional": "confirmed"},
                     "D-002": {"made": "2026-11-20T09:00", "answered": None, "provisional": "true"}}
        got = factorytimes.rulings_from(decisions, local + 12 * H)
        self.assertEqual((got["count"], got["median"], got["open"], got["oldest_open"]), (1, 6.0, 1, 12.0))

    # ------------------------------------------------------------------ the review of #40, item 2 (K3.1)
    def letter(self, box, name, sender, clock, reply_to=None, asking="awareness, no action"):
        folder = os.path.join(self.tmp, "mail", box)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "w") as h:
            h.write("**From:** %s\n**Date:** 2026-11-20 %s +00:00\n**Asking for:** %s\n%s\nBody.\n"
                    % (sender, clock, asking, "**In reply to:** %s\n" % reply_to if reply_to else ""))

    def test_a_letter_to_its_reply(self):
        self.letter("builders/handled", "2026-11-20-keeper-a-question.md", "keeper", "09:00", asking="a reply")
        self.letter("keeper", "2026-11-20-builders-re-a-question.md", "builders", "12:00",
                    reply_to="builders/2026-11-20-keeper-a-question.md")
        self.letter("builders", "2026-11-20-keeper-another.md", "keeper", "10:00", asking="a reply")
        items = factorytimes.reply_items(os.path.join(self.tmp, "mail"))
        got = factorytimes.stats_of("letter to its reply", items, T0 + 12 * H)
        self.assertEqual((got["count"], got["median"], got["open"], got["oldest_open"]), (1, 3.0, 1, 11.0))
        self.assertEqual([i["agent"] for i in items if i["end"] is not None], ["builders"], "the one who replied")

    def test_collect_groups_by_agent_and_goal_and_each_group_sums_to_its_kind(self):
        import factory_config
        toml = os.path.join(self.tmp, "factory.toml")
        tasks = os.path.join(self.tmp, "vault", "Board", "Tasks")
        os.makedirs(tasks)
        os.makedirs(os.path.join(self.tmp, "mail"))
        with open(os.path.join(tasks, "clock-t2.md"), "w") as h:
            h.write("---\ntype: task\ngoal: \"[[clock-g1]]\"\nstate: claimed\n---\n\n# clock-t2\n")
        with open(toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n[layout]\nvault = "vault"\n'
                    'correspondence = "mail"\n' % self.tmp)
        config = factory_config.load(toml)
        import floor
        os.makedirs(os.path.dirname(floor.log_path(config)), exist_ok=True)
        with open(floor.log_path(config), "w") as h:
            for e in ({"kind": "issue", "order": "wo-%d" % 1, "task": "clock-t2", "trade": "builders", "t": T0},
                      {"kind": "move", "order": "wo-%d" % 1, "from": "issued", "to": "tests out", "t": T0 + 2 * H},
                      {"kind": "issue", "order": "wo-%d" % 2, "task": "clock-t9", "trade": "readers", "t": T0},
                      {"kind": "move", "order": "wo-%d" % 2, "from": "issued", "to": "tests out", "t": T0 + 1 * H}):
                h.write(json.dumps(e) + "\n")
        got = factorytimes.collect(config, now=T0 + 3 * H)
        by_agent = {(g["kind"], g["agent"]): g for g in got["groups"]["agent"]}
        self.assertEqual(by_agent[("order in issued", "builders")]["median"], 2.0)
        self.assertEqual(by_agent[("order in issued", "readers")]["median"], 1.0)
        by_goal = {(g["kind"], g["goal"]): g for g in got["groups"]["goal"]}
        self.assertEqual(by_goal[("order in issued", "clock-g1")]["count"], 1)
        self.assertEqual(by_goal[("order in issued", None)]["count"], 1, "a task the board has no note for")
        spans = {s["kind"]: s for s in got["spans"]}
        for key in ("agent", "goal"):
            for kind in ("order in issued", "order in tests out"):
                with self.subTest(key=key, kind=kind):
                    rows = [g for g in got["groups"][key] if g["kind"] == kind]
                    self.assertEqual(sum(g["count"] for g in rows), spans[kind]["count"])
                    self.assertEqual(sum(g["open"] for g in rows), spans[kind]["open"])

    # ------------------------------------------------------------------ the review of #40, item 2 (K3.2)
    def test_hourly_rows(self):
        events = [(T0 + 60, 2.0, {"agent": "builders"}), (T0 + 120, 3.0, {"agent": "builders"}),
                  (T0 + H + 5, 1.0, {"agent": "keeper"}), (T0 - 400 * H, 9.0, {"agent": "old"})]
        got = factorytimes.hourly(events, ("agent",), since=T0 - H)
        self.assertEqual(got["by"], ["agent"])
        rows = {(h, tuple(got["keys"][k])): v for h, k, v in got["rows"]}
        self.assertEqual(rows, {(int(T0 // H), ("builders",)): 5.0, (int(T0 // H) + 1, ("keeper",)): 1.0},
                         "summed in the hour; before since left out")

    def test_the_series_sum_to_the_plain_figures(self):
        import factory_config
        toml = os.path.join(self.tmp, "factory.toml")
        os.makedirs(os.path.join(self.tmp, "vault", "Board", "Tasks"))
        with open(toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n[layout]\nvault = "vault"\n'
                    'correspondence = "mail"\n' % self.tmp)
        config = factory_config.load(toml)
        self.letter("builders/handled", "2026-11-20-keeper-a-question.md", "keeper", "09:00", asking="a reply")
        self.letter("keeper", "2026-11-20-builders-re-a-question.md", "builders", "12:00",
                    reply_to="builders/2026-11-20-keeper-a-question.md")
        self.letter("builders", "2026-11-20-keeper-another.md", "keeper", "10:00", asking="a reply")
        import floor
        os.makedirs(os.path.dirname(floor.log_path(config)), exist_ok=True)
        with open(floor.log_path(config), "w") as h:
            for e in ({"kind": "issue", "order": "wo-%d" % 1, "task": "clock-t2", "trade": "builders", "t": T0},
                      {"kind": "move", "order": "wo-%d" % 1, "from": "issued", "to": "tests out", "t": T0 + 2 * H},
                      {"kind": "task", "task": "clock-t2", "state": "done", "t": T0 + 5 * H}):
                h.write(json.dumps(e) + "\n")
        tools = os.path.join(self.tmp, "_tools", "watch")
        os.makedirs(tools)
        with open(os.path.join(tools, "reads.jsonl"), "w") as h:
            h.write(json.dumps({"agent": "builders", "letter": "2026-11-20-keeper-another.md",
                                "first_read": "2026-11-20T11:00:00Z"}) + "\n")
        got = factorytimes.collect(config, now=T0 + 6 * H)
        spans = {s["kind"]: s for s in got["spans"]}
        sums = {name: sum(v for _, _, v in f["rows"]) for name, f in got["hourly"].items()}
        self.assertEqual(sums["reads"], spans["letter to first read"]["count"])
        self.assertEqual(sums["replies"], spans["letter to its reply"]["count"])
        self.assertEqual(sums["orders"], sum(s["count"] + s["open"] for k, s in spans.items() if k.startswith("order in")))
        self.assertEqual(sums["letters"], 3)
        self.assertEqual(sums["tasks"], 1)
        for name in ("requests", "runs", "rulings"):
            self.assertEqual(sums[name], 0)
        self.assertEqual(got["series_days"], factorytimes.SERIES_DAYS)

    def test_collect_has_every_kind_and_no_body(self):
        toml = os.path.join(self.tmp, "factory.toml")
        os.makedirs(os.path.join(self.tmp, "vault"))
        os.makedirs(os.path.join(self.tmp, "mail"))
        with open(toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n[layout]\nvault = "vault"\n'
                    'correspondence = "mail"\n' % self.tmp)
        import factory_config
        got = factorytimes.collect(factory_config.load(toml), now=T0)
        kinds = [s["kind"] for s in got["spans"]]
        for kind in ("letter to first read", "letter to its reply", "request to its run", "question to its ruling"):
            self.assertIn(kind, kinds)
        self.assertEqual(got["tasks"], {})
        self.assertNotIn("Body", json.dumps(got))


if __name__ == "__main__":
    unittest.main()
