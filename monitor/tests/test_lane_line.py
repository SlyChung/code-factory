"""v16.6 (K2): each lane says what its agent is on (claude_code_dev's V16.6-BRIEF). collector/lane_line.py builds, from
what the collector already reads, a line per agent, most specific first:

  Task      a room's or the orchestrator's active task (efficiency_records.task_at), the inspector's last conformance
            note on an open task; its newest order; the stage from the work package that released it
  Activity  the ledger's activity for the agent's last active minute, and how long it has run
  Else      the oldest letter waiting in its inbox, by its name's slug and sender; else its newest run request still
            waiting; else idle since
  Sub       a subagent's lane inherits its parent's line, with its own activity
  Privacy   no path, file or argument: only IDs, words and times
  Served    the snapshot's agents and their `agent` events carry it as `on`; the session's own task (`task`) is unchanged

Invented values only: the toy factory's agents, p1-t4-builders, wo12.
"""
import datetime
import json
import os
import unittest

from _collector_support import Clock, Tree, hello

import lane_line  # noqa: E402

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 9, 21, 46, tzinfo=UTC).timestamp()
MIN = 60.0
WO = "wo7"          # built, never written out: the kit's deny list refuses a work order
ROSTER = {"orchestrator": "orchestrator", "inspector": "inspector", "vault": "vault", "parcels": "room",
          "pipeworks": "room"}


def iso(t):
    return datetime.datetime.fromtimestamp(t, UTC).replace(microsecond=0).isoformat()


def agent(name, kind="room", state="working", parent=None, since=NOW - 3600):
    a = {"id": name if parent is None else parent + "/" + name, "name": name, "kind": kind, "parent": parent,
         "state": state, "state_since": iso(since), "last_update": iso(NOW), "task": None}
    return a


def row(minutes_ago, who, activity, sub=""):
    return {"minute": int((NOW - minutes_ago * MIN) // 60), "agent": who, "sub": sub, "activity": activity}


class Line(unittest.TestCase):
    def build(self, agents, **kw):
        base = {"active": {}, "tasks": {}, "roster": ROSTER, "work_packages": [], "inbox": [], "waiting": [], "ledger": [],
                "conformance": {}, "now": NOW, "iso": iso}
        base.update(kw)
        return lane_line.build(agents, **base)

    TASKS = {"p1-t4-builders": {"state": "claimed", "orders": ["wo11", "wo12"]},
             "p1-t7-builders": {"state": "open", "orders": []},
             "p1-t2-builders": {"state": "done", "orders": []}}

    def test_a_room_with_an_active_span_shows_its_task_order_and_stage(self):
        lines = self.build([agent("parcels")], active={"parcels": [(NOW - 7200, None, "p1-t4-builders")]}, tasks=self.TASKS,
                           work_packages=[{"box": "parcels", "tasks": ["p1-t4-builders"], "ask": "a work package: the tests stage",
                                           "t": NOW - 7200}])
        on = lines["parcels"]
        self.assertEqual((on["task"], on["wo"], on["stage"]), ("p1-t4-builders", "wo12", "tests"))

    def test_the_code_stage_once_its_letter_is_the_newest(self):
        wp = [{"box": "parcels", "tasks": ["p1-t4-builders"], "ask": "a work package: the tests stage", "t": NOW - 7200},
              {"box": "parcels", "tasks": ["p1-t4-builders"], "ask": "a work package: the code stage", "t": NOW - 600}]
        on = self.build([agent("parcels")], active={"parcels": [(NOW - 7200, None, "p1-t4-builders")]}, tasks=self.TASKS,
                        work_packages=wp)["parcels"]
        self.assertEqual(on["stage"], "code")

    def test_a_span_that_ended_is_no_task(self):
        on = self.build([agent("parcels")], active={"parcels": [(NOW - 7200, NOW - 60, "p1-t4-builders")]},
                        tasks=self.TASKS)["parcels"]
        self.assertIsNone(on["task"])

    def test_the_orchestrator_shows_its_task_from_its_spans(self):
        on = self.build([agent("orchestrator", kind="core")], active={"orchestrator": [(NOW - 50, None, "p1-t4-builders")]},
                        tasks=self.TASKS)["orchestrator"]
        self.assertEqual((on["task"], on["wo"]), ("p1-t4-builders", "wo12"))

    def test_the_inspector_shows_the_task_of_its_last_conformance_note(self):
        conf = {"p1-t4-builders": NOW - 900, "p1-t7-builders": NOW - 300, "p1-t2-builders": NOW - 10}
        on = self.build([agent("inspector", kind="core")], tasks=self.TASKS, conformance=conf)["inspector"]
        self.assertEqual(on["task"], "p1-t7-builders", "the newest note on a task still open; p1-t2-builders is done")

    def test_no_task_and_a_waiting_letter_shows_the_oldest_letter(self):
        inbox = [{"box": "parcels", "name": "2026-11-09-orchestrator-%s-tests-ready.md" % WO},
                 {"box": "parcels", "name": "2026-11-08-vault-t4-store-question.md"},
                 {"box": "pipeworks", "name": "2026-11-01-vault-older-elsewhere.md"}]
        on = self.build([agent("parcels")], inbox=inbox)["parcels"]
        self.assertIsNone(on["task"])
        self.assertEqual(on["letter"], {"slug": "store-question", "sender": "vault"})
        inbox = inbox[:1]
        self.assertEqual(self.build([agent("parcels")], inbox=inbox)["parcels"]["letter"],
                         {"slug": WO + "-tests-ready", "sender": "orchestrator"})

    def test_no_task_no_letter_its_newest_run_request_still_waiting(self):
        waiting = [{"from": "parcels", "number": 56, "date": "2026-11-08"}, {"from": "parcels", "number": 57, "date": "2026-11-09"},
                   {"from": "pipeworks", "number": 58, "date": "2026-11-09"}]
        on = self.build([agent("parcels")], waiting=waiting)["parcels"]
        self.assertEqual(on["run"], {"number": 57, "name": None})
        self.assertIsNone(on["letter"])
        unnumbered = [{"from": "parcels", "number": None, "id": "2026-11-09-parcels-t4-load", "date": "2026-11-09"}]
        self.assertEqual(self.build([agent("parcels")], waiting=unnumbered)["parcels"]["run"], {"number": None, "name": None})

    def test_a_task_comes_before_a_letter_and_a_letter_before_a_run(self):
        inbox = [{"box": "parcels", "name": "2026-11-08-vault-t4-store-question.md"}]
        waiting = [{"from": "parcels", "number": 57, "date": "2026-11-09"}]
        on = self.build([agent("parcels")], active={"parcels": [(NOW - 60, None, "p1-t4-builders")]}, tasks=self.TASKS,
                        inbox=inbox, waiting=waiting)["parcels"]
        self.assertEqual((on["task"], on["letter"], on["run"]), ("p1-t4-builders", None, None))
        on = self.build([agent("parcels")], inbox=inbox, waiting=waiting)["parcels"]
        self.assertEqual((on["letter"]["slug"], on["run"]), ("store-question", None))

    def test_neither_shows_idle_since_its_last_task_or_else_its_state(self):
        on = self.build([agent("parcels", state="idle", since=NOW - 1800)])["parcels"]
        self.assertEqual(on["idle_since"], iso(NOW - 1800))
        on = self.build([agent("parcels", state="idle")], active={"parcels": [(NOW - 7200, NOW - 600, "p1-t4-builders")]},
                        tasks=self.TASKS)["parcels"]
        self.assertEqual(on["idle_since"], iso(NOW - 600), "since its last task ended")
        on = self.build([agent("parcels", state="working")], ledger=[row(1, "parcels", "spec")])["parcels"]
        self.assertEqual((on["idle_since"], on["activity"]), (None, "reading spec"),
                         "seen in a screenshot: a working agent is never called idle; its activity says what it does")
        on = self.build([agent("parcels")], inbox=[{"box": "parcels", "name": "2026-11-08-vault-x-y.md"}])["parcels"]
        self.assertIsNone(on["idle_since"], "a letter is something to do")

    def test_the_activity_and_its_age_come_from_the_ledger_s_last_minute(self):
        ledger = [row(30, "parcels", "code"), row(9, "parcels", "tests"), row(7, "parcels", "tests"), row(4, "parcels", "tests"),
                  row(2, "pipeworks", "mail"), row(1, "parcels", "mail", sub="test-maker")]
        on = self.build([agent("parcels")], ledger=ledger)["parcels"]
        self.assertEqual(on["activity"], "writing tests")
        self.assertEqual((on["activity_since"], on["activity_last"]), (iso(row(9, "", "")["minute"] * 60),
                                                                       iso(row(4, "", "")["minute"] * 60)))
        for code, words in (("spec", "reading spec"), ("mail", "mail"), ("review", "review"), ("setup", "setup"),
                            ("code", "writing code")):
            self.assertEqual(self.build([agent("parcels")], ledger=[row(1, "parcels", code)])["parcels"]["activity"], words)
        self.assertIsNone(self.build([agent("parcels")])["parcels"]["activity"], "no minute in the ledger: none")

    def test_a_subagent_inherits_its_parent_s_line_with_its_own_activity(self):
        ledger = [row(3, "parcels", "code"), row(1, "parcels", "tests", sub="test-maker")]
        lines = self.build([agent("parcels"), agent("test-maker", kind="subagent", parent="parcels")],
                           active={"parcels": [(NOW - 7200, None, "p1-t4-builders")]}, tasks=self.TASKS, ledger=ledger)
        sub = lines["parcels/test-maker"]
        self.assertEqual((sub["task"], sub["wo"]), ("p1-t4-builders", "wo12"))
        self.assertEqual(sub["activity"], "writing tests")
        self.assertEqual(lines["parcels"]["activity"], "writing code")
        # seen in a screenshot: with no task, a subagent shows its own activity, not its parent's letter or run
        lines = self.build([agent("parcels"), agent("test-maker", kind="subagent", parent="parcels")], ledger=ledger,
                           inbox=[{"box": "parcels", "name": "2026-11-08-vault-t4-store-question.md"}])
        sub = lines["parcels/test-maker"]
        self.assertEqual((sub["letter"], sub["run"], sub["idle_since"], sub["activity"]), (None, None, None, "writing tests"))

    def test_a_subagent_of_a_room_with_several_orders_shows_the_one_it_names(self):
        """v2.0.0 (part 4, K7)"""
        sub = dict(agent("test-maker", kind="subagent", parent="parcels"), task={"title": "wo21 the code of the clock"})
        tasks = dict(self.TASKS, **{"p1-t7-builders": {"state": "claimed", "orders": ["wo21"]}})
        lines = self.build([agent("parcels"), sub], active={"parcels": [(NOW - 7200, None, "p1-t4-builders")]}, tasks=tasks,
                           work_packages=[{"box": "parcels", "tasks": ["p1-t7-builders"], "ask": "a work package: the code stage", "t": NOW}])
        self.assertEqual([lines["parcels/test-maker"][k] for k in ("task", "wo", "stage")], ["p1-t7-builders", "wo21", "code"])
        self.assertEqual(lines["parcels"]["wo"], "wo12")
        sub["task"]["title"] = "wo21 the clock, the way wo12 has it"
        lines = self.build([agent("parcels"), sub], active={}, tasks=tasks)
        self.assertEqual(lines["parcels/test-maker"]["wo"], "wo21", "the first named, as the count has it")

    def test_no_path_or_argument_reaches_the_line(self):
        ledger = [dict(row(1, "parcels", "code"), tool="Edit /srv/toy/secret.py", task="p1-t4-builders")]
        inbox = [{"box": "parcels", "name": "2026-11-08-vault-t4-store-question.md", "path": "/srv/mail/parcels/x.md"}]
        lines = self.build([agent("parcels")], ledger=ledger, inbox=inbox)
        text = json.dumps(lines)
        for bad in ("/srv", ".py", ".md", "Edit", "secret"):
            self.assertNotIn(bad, text)
        self.assertEqual(set(lines["parcels"]), set(lane_line.KEYS))


class Served(unittest.TestCase):
    """The collector attaches the line to the snapshot's agents and to their `agent` events as `on`."""

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.clock = Clock(NOW)

    def test_the_snapshot_s_agents_and_their_events_carry_it_and_the_session_s_task_is_unchanged(self):
        app = self.t.app(clock=self.clock)
        app.fleet.ingest([json.dumps(hello("parcels")).encode()])
        before = [dict(a) for a in app.snapshot()["agents"]]
        line = dict.fromkeys(lane_line.KEYS)
        line.update(task="p1-t4-builders", wo="wo12", stage="tests")
        app.lane_lines = lambda: {"parcels": line}
        sent = []
        app.broadcast = lambda event, data: sent.append((event, data))
        app.poll_lanes()
        agents = app.snapshot()["agents"]
        got = next(a for a in agents if a["id"] == "parcels")
        self.assertEqual(got["on"], line)
        was = next(a for a in before if a["id"] == "parcels")
        self.assertEqual(got["task"], was["task"], "the session's own task list shows as before")
        self.assertEqual([e for e, d in sent if e == "agent" and d["id"] == "parcels"], ["agent"], "a changed line is sent")
        self.assertEqual(next(d for e, d in sent if e == "agent")["on"], line)
        sent.clear()
        app.poll_lanes()
        self.assertEqual(sent, [], "an unchanged line is not sent again")



from test_board_source import Board  # noqa: E402


class EndToEnd(Board):
    """The real lane_lines() over the toy board's build: no stub between the sources and the line."""

    def test_a_board_build_gives_each_agent_its_line(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        app = t.app(clock=self.clock, board=self.source())
        app.fleet.ingest([json.dumps(hello("parcels")).encode()])
        app.poll_board()
        on = next(a for a in app.snapshot()["agents"] if a["id"] == "parcels")["on"]
        self.assertEqual(set(on), set(lane_line.KEYS))
        self.assertEqual(on["run"], {"number": None, "name": None}, "the toy queue's p1-t5-builders from parcels, not numbered yet")

if __name__ == "__main__":
    unittest.main()


class FreshMark(unittest.TestCase):
    """v16.7 (K3): a lane restarted fresh in the last hour says so ("fresh 21:52, from 184k"), from the watcher's own
    log, <tools_dir>/watch/fresh.jsonl, which the collector reads and never writes."""

    def build(self, fresh):
        return lane_line.build([agent("parcels")], roster=ROSTER, now=NOW, iso=iso, fresh=fresh)["parcels"]

    def test_a_restart_in_the_last_hour_marks_the_lane(self):
        on = self.build({"parcels": {"t": NOW - 600, "context_before": 184000}})
        self.assertEqual(on["fresh"], {"at": iso(NOW - 600), "from": 184000})

    def test_an_older_one_does_not(self):
        self.assertIsNone(self.build({"parcels": {"t": NOW - 4000, "context_before": 184000}})["fresh"])
        self.assertIsNone(self.build({})["fresh"])

    def test_the_log_s_last_restart_per_agent(self):
        import tempfile
        d = tempfile.mkdtemp(prefix="fresh-log-")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        path = os.path.join(d, "fresh.jsonl")
        with open(path, "w") as h:
            for e in ({"agent": "parcels", "t": NOW - 3000, "context_before": 90000, "outcome": "restarted"},
                      {"agent": "parcels", "t": NOW - 600, "context_before": 184000, "outcome": "restarted"},
                      {"agent": "pipeworks", "t": NOW - 300, "context_before": 120000, "outcome": "timed out: no handoff note"}):
                h.write(json.dumps(e) + "\n")
            h.write("not json\n")
        got = lane_line.fresh_of(path)
        self.assertEqual(got, {"parcels": {"t": NOW - 600, "context_before": 184000}}, "restarts only, the last one each")
        self.assertEqual(lane_line.fresh_of(os.path.join(d, "none.jsonl")), {})
