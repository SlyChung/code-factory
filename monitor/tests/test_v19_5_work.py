"""v19.5 (K1): the data, once. collector/work_source.py reads the board's record and gives every screen and every data
tool the same figures: orders with their status, agent, links and what each waits on; phases, goals and tasks with
their worked-out state; the unplanned board; the resolution doc; change orders; each order's cost with its subagents'.

  Holds      each "what holds it" case from the sample record (tools/work_sample.py), the question and who has it
  Figures    phases (kinds, steps, counts, gaps found in build per requirement, verdicts denied), goals (the bar adds up
             to its orders, requirements proven), tasks (orders in order, a task with no orders and when), the week
  Unplanned  the three tables, their counts and what else the planner found
  Costs      an order with three subagents has four parts; with no cost rows (before v19.4) none, and says so
  Size       a year of orders stays under the limit: a finished phase's orders are counts
  Tools      a screen's figure and the data tool's agree: the tools read the figures file the collector writes from
             the same document

    python3 -m unittest discover -s tests -p 'test_v19_5_work.py'     (from monitor/)
"""
import json
import os
import sys
import types
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)

HERE = os.path.dirname(os.path.abspath(__file__))
MON = os.path.dirname(HERE)
KIT = os.path.dirname(MON)
sys.path.insert(0, os.path.join(MON, "tools"))
sys.path.insert(0, os.path.join(KIT, "factory_mcp"))
import work_sample as WS  # noqa: E402

NOW, H, DAY = WS.NOW, WS.H, WS.DAY
AGENTS = [{"name": "builders", "type": "room", "model": "Sonnet", "doing": "working"},
          {"name": "gauges", "type": "room", "model": "Sonnet", "doing": "idle"},
          {"name": "ops", "type": "room", "model": "Haiku", "doing": "waiting"},
          {"name": "inspector", "type": "inspector", "model": "Opus", "doing": "working"}]


def build(rec=None, costs=None, log=None, **kw):
    import work_source
    return work_source.work(rec if rec is not None else WS.record(), WS.log() if log is None else log, NOW,
                            owners=("owner",), vault="keeper", agents=kw.pop("agents", AGENTS),
                            costs=WS.costs() if costs is None else costs, **kw)


def by_id(rows, key="id"):
    return {r[key]: r for r in rows}


class Holds(unittest.TestCase):
    def setUp(self):
        self.doc = build()
        self.orders = by_id(self.doc["orders"])

    def hold(self, oid):
        return self.orders[oid]["hold"]

    def test_an_order_held_on_a_question_names_it_and_who_has_it(self):
        h = self.hold("p1-t1502-wo5-store-the-piece")
        self.assertEqual((h["kind"], h["question"], h["to"], h["age"]), ("you", "q1", "owner", 5 * H))
        self.assertEqual(h["text"], "Which clock does the store read: the tick clock or the wall clock?")
        self.assertEqual((self.hold("p1-t1504-wo8-store-the-piece")["kind"], self.hold("p1-t1504-wo8-store-the-piece")["to"]), ("vault", "keeper"))
        self.assertEqual((self.hold("p1-t1305-wo11-store-the-piece")["kind"], self.hold("p1-t1305-wo11-store-the-piece")["to"], self.hold("p1-t1305-wo11-store-the-piece")["age"]),
                         ("other", "builders", 50 * H))

    def test_each_other_case(self):
        self.assertIsNone(self.hold("p1-t1501-wo4-store-the-piece"))                                   # picked: nothing holds it
        self.assertIsNone(self.hold("p1-t1503-wo7-store-the-piece"))                                   # open, free
        self.assertEqual((self.hold("p1-t1503-wo6-store-the-piece")["kind"], self.hold("p1-t1503-wo6-store-the-piece")["run"]), ("run", "run4"))
        self.assertEqual((self.hold("p1-t1301-wo9-store-the-piece")["kind"], self.hold("p1-t1301-wo9-store-the-piece")["order"], self.hold("p1-t1301-wo9-store-the-piece")["status"],
                          self.hold("p1-t1301-wo9-store-the-piece")["agent"]), ("order", "p1-t1501-wo4-store-the-piece", "picked", "builders"))
        self.assertEqual((self.hold("p1-t1302-wo12-store-the-piece")["kind"], self.hold("p1-t1302-wo12-store-the-piece")["why"]),
                         ("stuck", "the stale clock cannot be faked in a test"))
        self.assertEqual((self.hold("p1-t1305-wo13-store-the-piece")["kind"], self.hold("p1-t1305-wo13-store-the-piece")["age"]), ("unnamed", 1 * H))

    def test_a_task_shows_its_most_pressing_hold(self):
        tasks = by_id(self.doc["tasks"])
        got = {t: (tasks[t]["hold"] or {}).get("kind") for t in tasks}
        self.assertEqual(got, {"p1-t1-builders": None, "p1-t1501-builders": None, "p1-t1502-builders": "you", "p1-t1503-builders": "run",
                               "p1-t1504-builders": "vault", "p1-t1301-builders": "order", "p1-t1302-builders": "stuck", "p1-t1303-builders": None,
                               "p1-t1304-builders": None, "p1-t1305-builders": "other", "p1-t1601-builders": None, "p1-t1901-builders": None})
        self.assertEqual(tasks["p1-t1503-builders"]["hold"]["order"], "p1-t1503-wo6-store-the-piece")

    def test_the_owner_s_held_list_is_the_held_on_you_ones_past_the_limit(self):
        doc = build(held_limit_hours=24)
        self.assertEqual(doc["summary"]["past_limit"], {"you": ["p1-t1503-wo6-store-the-piece"], "others": ["p1-t1305-wo11-store-the-piece"]})
        self.assertEqual(doc["summary"]["stuck"], ["p1-t1302-wo12-store-the-piece"])


class Figures(unittest.TestCase):
    def setUp(self):
        self.doc = build()
        self.phases = by_id(self.doc["phases"], "number")

    def test_each_kind_of_phase(self):
        self.assertEqual({p: self.phases[p]["state"] for p in self.phases},
                         {"1": "finished", "2": "open", "3": "planning", "4": "planned", "5": "planning"})
        self.assertEqual(self.doc["open_phase"], "2")
        self.assertEqual(self.phases["1"]["closed"], "2026-11-02")

    def test_a_finished_phase_says_the_day_its_last_goal_was_accomplished(self):
        # v21.11 (K9): a phase the record has no closing of has no other day to be put in order by
        self.assertEqual({p: self.phases[p]["accomplished"] for p in self.phases},
                         {"1": "2026-11-02", "2": None, "3": None, "4": None, "5": None})

    def test_the_four_planning_steps(self):
        self.assertEqual(self.phases["2"]["steps"], {"scope": {"defined": True, "who": None}, "goals": 2,
                                                     "tasks": {"done": 2, "of": 2}, "ordered": {"done": 7, "of": 9}})
        self.assertEqual(self.phases["4"]["steps"]["tasks"], {"done": 1, "of": 1})

    def test_a_phase_with_no_scope_says_so_and_who_has_it(self):
        self.assertEqual(self.phases["5"]["steps"]["scope"], {"defined": False, "who": "vault"})
        self.assertEqual(self.phases["5"]["steps"]["goals"], 0)

    def test_a_finished_phase_s_gaps_and_verdicts(self):
        p = self.phases["1"]
        self.assertEqual((p["requirements"], p["proven"]), (3, 3))
        self.assertEqual((p["gaps"]["found_build"], p["gaps"]["found_planning"]), (1, 1))
        self.assertAlmostEqual(p["gaps"]["build_per_requirement"], 1 / 3)
        self.assertEqual((p["verdicts"]["confirmed"], p["verdicts"]["denied"]), (2, 1))
        self.assertAlmostEqual(p["verdicts"]["denied_share"], 1 / 3)

    def test_the_open_phase_s_counts(self):
        self.assertEqual(self.phases["2"]["counts"], {"goals": 2, "tasks": 9, "orders": 10, "held_on_you": 2,
                                                      "held_on_others": 4, "stuck": 1})
        self.assertEqual(self.phases["2"]["gaps"]["open"], {"owner": 1, "vault": 1, "planner": 1})

    def test_a_goal_s_bar_adds_up_to_its_orders(self):
        goals = by_id(self.doc["goals"])
        self.assertEqual(goals["p1-store2"]["bar"], {"done": 1, "picked": 1, "held": 3, "open": 1})
        self.assertEqual(goals["p1-gauge3"]["bar"], {"held": 3, "stuck": 1})
        for g in ("p1-store2", "p1-gauge3"):
            self.assertEqual(sum(goals[g]["bar"].values()), goals[g]["counts"]["orders"])
        self.assertEqual((goals["p1-store2"]["requirements"], goals["p1-store2"]["proven"]), (7, 0))
        self.assertEqual((goals["p1-gauge3"]["requirements"], goals["p1-gauge3"]["proven"]), (6, 1))

    def test_one_the_spec_dropped_is_proven_once_nothing_is_left_to_do_for_it(self):
        """v2.0.0 (K4): it had no test, or its tests order retired them; the task's other requirement is still being built."""
        import board
        rec = WS.record()
        t = rec.tasks["p1-t1601-builders"]
        r, = board.requirements(t)
        board.specreqs.drop(rec, t, r, tests=False)
        tasks = by_id(build(rec=rec)["tasks"])
        self.assertEqual((tasks[t["id"]]["proven"], tasks[t["id"]]["no_orders"]),
                         (1, {"when": "never", "why": "every requirement is already true in the code, or dropped by the spec"}))
        r["lines"] = [board.specreqs.REMOVED]
        rec.orders["p1-t1601-wo90-tests"] = o = WS._order("p1-t1601-wo90-tests", t["id"], "builders", "picked", NOW, kind="tests", covers=(r["id"],))
        got = []
        for o["status"] in ("picked", "done"):
            got.append(by_id(build(rec=rec)["tasks"])[t["id"]]["proven"])
        self.assertEqual(got, [0, 1])

    def test_a_task_s_orders_in_order_and_a_free_one_marked(self):
        tasks, orders = by_id(self.doc["tasks"]), by_id(self.doc["orders"])
        self.assertEqual(tasks["p1-t1501-builders"]["orders"], ["p1-t1501-wo3-store-the-piece-tests", "p1-t1501-wo4-store-the-piece"])
        self.assertEqual((orders["p1-t1501-wo4-store-the-piece"]["after"], orders["p1-t1501-wo4-store-the-piece"]["linked"]), (["p1-t1501-wo3-store-the-piece-tests"], True))
        self.assertEqual(orders["p1-t1503-wo7-store-the-piece"]["linked"], False)

    def test_a_task_with_no_orders_says_when_the_planner_writes_them(self):
        tasks = by_id(self.doc["tasks"])
        self.assertEqual(tasks["p1-t1304-builders"]["no_orders"], {"when": "now", "why": "on the planner's list"})
        self.assertEqual(tasks["p1-t1303-builders"]["no_orders"], {"when": "gap", "why": "gap3 holds it"})
        self.assertEqual(tasks["p1-t1601-builders"]["no_orders"], {"when": "phase", "why": "when phase 3 opens"})
        self.assertIsNone(tasks["p1-t1501-builders"]["no_orders"])

    def test_an_all_met_task_s_check_order_is_one_of_its_orders(self):
        """v19.3's check order (`kind: met`, #45's third review, merged in): the inspector's order for a task whose
        requirements are all met is the task's order, and a denied one is stuck on its goal's bar."""
        rec = WS.record()
        rec.orders["p1-t1505-wo15-store-the-piece"] = WS._order("p1-t1505-wo15-store-the-piece", "p1-t1304-builders", "inspector", "stuck", NOW - H, kind="met",
                                         covers=("t1304-r1",), stuck="denied: not met where it says",
                                         stuck_by="denials")
        doc = build(rec)
        tasks, orders, goals = by_id(doc["tasks"]), by_id(doc["orders"]), by_id(doc["goals"])
        self.assertEqual(tasks["p1-t1304-builders"]["orders"], ["p1-t1505-wo15-store-the-piece"])
        self.assertIsNone(tasks["p1-t1304-builders"]["no_orders"])
        self.assertEqual(orders["p1-t1505-wo15-store-the-piece"]["agent"], "inspector")
        self.assertEqual(goals["p1-gauge3"]["bar"], {"held": 3, "stuck": 2})

    def test_the_week(self):
        self.assertEqual(self.doc["week"], {"runs": 1, "answered": 1, "confirmed": 1, "denied": 2})

    def test_each_agent_s_jobs_in_the_kit_s_rank(self):
        import board
        agents = by_id(self.doc["agents"], "name")
        self.assertEqual([j["order"] for j in agents["builders"]["jobs"]],
                         [j["order"] for j in board.jobs(WS.record(), "builders")])
        self.assertEqual((agents["builders"]["model"], agents["builders"]["doing"]), ("Sonnet", "working"))
        held = [j for j in agents["builders"]["jobs"] if j["order"] == "p1-t1502-wo5-store-the-piece"][0]
        self.assertEqual(held["hold"]["kind"], "you")


class Unplanned(unittest.TestCase):
    def setUp(self):
        self.u = build()["unplanned"]

    def test_three_tables_in_order(self):
        self.assertEqual([r["gap"] for r in self.u["with_you"]], ["gap1", "gap7"])
        self.assertEqual([r["gap"] for r in self.u["with_vault"]], ["gap2", "gap6", "gap8"])
        self.assertEqual([r["gap"] for r in self.u["planner"]["gaps"]], ["gap3"])
        self.assertEqual([t["task"] for t in self.u["planner"]["tasks"]], ["p1-t1303-builders", "p1-t1304-builders", "p1-t1601-builders",
                                                                            "p1-t1901-builders"])

    def test_a_gap_row(self):
        r = self.u["with_you"][0]
        self.assertEqual((r["level"], r["kind"], r["holds"], r["age"], r["phase"]),
                         ("task", "contradiction", ["p1-t1504-builders"], 2 * DAY, "2"))
        self.assertEqual(r["where"], ["The Store#^p1-t1504-builders-section"])
        self.assertEqual(r["why"], "two tasks cannot both own the key, and the format has no way back")
        self.assertEqual(self.u["with_you"][1]["why"], None)   # escalated before `--why` (the second review of #47)

    def test_counts_and_what_else_the_planner_found(self):
        self.assertEqual(self.u["counts"], {"with_you": 2, "with_vault": 3, "planner_gaps": 1, "tasks_without_orders": 4})
        self.assertEqual(self.u["found"], {"phase": "2", "already_true": 1, "untestable": 1, "split": 1, "replaced": 1})

    def test_an_empty_board(self):
        import board
        rec = board.Record()
        doc = build(rec=rec, costs=[], log=[])
        self.assertEqual(doc["unplanned"]["counts"], {"with_you": 0, "with_vault": 0, "planner_gaps": 0,
                                                      "tasks_without_orders": 0})
        self.assertEqual((doc["phases"], doc["open_phase"]), ([], None))


class Costs(unittest.TestCase):
    def test_an_order_with_three_subagents_shows_four_parts(self):
        doc = build(token_weights={"input": 1, "output": 5, "cache_read": 0.1, "cache_write": 1.25},
                    model_weights={"haiku": 1, "sonnet": 3, "opus": 5})
        c = by_id(doc["orders"])["p1-t1501-wo4-store-the-piece"]["cost"]
        self.assertEqual([p["name"] for p in c["parts"]], ["builders", "scout", "scout", "review"])
        own = (1000 + 5 * 6000 + 0.1 * 250000 + 1.25 * 15000) * 3
        self.assertAlmostEqual(c["parts"][0]["weighted"], own)
        self.assertAlmostEqual(c["weighted"], sum(p["weighted"] for p in c["parts"]))
        self.assertEqual(c["parts"][1]["start_size"], 21000)

    def test_with_no_cost_rows_an_order_has_none_and_the_doc_says_since_when(self):
        doc = build(costs=[], costs_since=None)
        self.assertIsNone(by_id(doc["orders"])["p1-t1501-wo4-store-the-piece"]["cost"])
        self.assertEqual(doc["costs"], {"counted": False, "since": None, "costliest": []})


class Size(unittest.TestCase):
    def test_a_year_of_orders_stays_under_the_limit(self):
        import board
        import work_source
        rec = WS.record()
        for p in range(10, 62):                         # a phase a week: 52 finished, 60 orders each
            rec.phases["p%d" % p] = {"id": "p%d" % p, "number": str(p),
                                          "opened": "2026-01-01", "closed": "2026-01-07"}
            gid = "p%d-a-week" % p
            rec.goals[gid] = WS._goal(gid, "A week's goal", str(p), "accomplished", accomplished="2026-01-07")
            for t in range(6):
                tid = "p%d-t%d-builders" % (p, 7000 + p * 10 + t)
                rec.tasks[tid] = WS._task(tid, gid, "A week's task", "done", t, reqs=("It works.",))
                for k in range(10):
                    oid = "%s-wo%d-work" % (tid.rsplit("-", 1)[0], 1000 + p * 100 + t * 10 + k)
                    rec.orders[oid] = WS._order(oid, tid, "builders", "done", NOW - 200 * DAY, covers=("t%d-r1" % (7000 + p * 10 + t),),
                                                rulings=[{"verdict": "confirm", "by": "inspector", "at": NOW - 200 * DAY}])
        doc = build(rec=rec)
        size = len(json.dumps(doc).encode())
        self.assertLess(size, work_source.MAX_BYTES, size)
        self.assertEqual(len(doc["phases"]), 57)
        self.assertNotIn("wo2000", {o["id"] for o in doc["orders"]})      # a finished phase's orders are counts
        self.assertEqual(by_id(doc["phases"], "number")["10"]["counts"]["orders"], 60)
        self.assertTrue(board)


class Source(unittest.TestCase):
    """WorkSource reads the record on disk (board.load), and the collector serves it at GET /api/work."""

    def setUp(self):
        import shutil
        import tempfile
        import board
        self.vault = tempfile.mkdtemp(prefix="work-source-")
        self.addCleanup(shutil.rmtree, self.vault, True)
        rec = WS.record()
        files = {os.path.join(board.RECORD, "board.json"): json.dumps({"schema": board.SCHEMA})}
        for kind in board.KINDS:
            for item in getattr(rec, kind).values():
                files[board.item_rel(kind, item)] = board._dump(item)
        for rel, text in files.items():
            path = os.path.join(self.vault, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(text)

        class Config:
            vault_dir = self.vault
            owner_mailbox = "owner"
            vault_stem = "keeper"
            board = {"held_limit_hours": 24}
            monitor = {}
        self.config = Config()

    def test_the_source_reads_the_record_as_the_document_does(self):
        import work_source

        class Store:
            def order_rows(self):
                return WS.costs()
        src = work_source.WorkSource(self.config, store=Store(), agents=lambda: AGENTS, clock=lambda: NOW)
        code, doc = src.doc()
        self.assertEqual(code, 200, doc)
        want = build(resolution=None)
        self.assertEqual([(o["id"], o["status"], o["hold"]) for o in doc["orders"]],
                         [(o["id"], o["status"], o["hold"]) for o in want["orders"]])
        self.assertEqual(doc["phases"], want["phases"])
        self.assertEqual(doc["costs"]["counted"], True)
        self.assertEqual(doc["now"], "2026-11-20T12:00:00+00:00")

    def test_the_source_counts_days_in_the_factory_s_time_zone(self):
        # the review of #47 (data 8): the collector hands the usage source's time zone to the work source
        import datetime
        import work_source
        west = datetime.timezone(datetime.timedelta(hours=-14))
        doc = work_source.WorkSource(self.config, agents=lambda: AGENTS, clock=lambda: NOW, tz=west).doc()[1]
        self.assertEqual(doc["health"]["confirmed_days"][-1]["day"], "2026-11-19")

    def test_order_costs_are_counted_since_the_store_began_counting(self):
        # the review of #47 (data 4): "since" was the earliest pick of any row, which can predate counting
        import work_source

        class Store:
            def order_rows(self):
                return WS.costs()

            def orders_since(self):
                return NOW - 5 * DAY
        doc = work_source.WorkSource(self.config, store=Store(), agents=lambda: AGENTS, clock=lambda: NOW).doc()[1]
        self.assertEqual((doc["costs"]["since"], doc["spend"]["since"]), (NOW - 5 * DAY, NOW - 5 * DAY))

    def test_the_source_reads_the_housekeeping_record_and_writes_nothing(self):
        import tempfile
        import shutil
        import work_source
        root = tempfile.mkdtemp(prefix="work-root-")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "tools", "housekeeping"))
        with open(os.path.join(root, "tools", "housekeeping", "runs.json"), "w") as h:
            json.dump(Waits.RUNS, h)
        self.config.layout = {"tools_dir": "tools"}
        self.config.at_root = lambda rel: os.path.join(root, rel)
        self.config.housekeeping = {"every_days": 7}
        src = work_source.WorkSource(self.config, store=None, agents=lambda: AGENTS, clock=lambda: NOW)
        hk = src.doc()[1]["health"]["housekeeping"]
        self.assertEqual((hk["read"], hk["every_days"], [r["repository"] for r in hk["rows"]]),
                         (True, 7, ["crew/gauge", "crew/store"]))
        self.assertEqual(sorted(os.listdir(os.path.join(root, "tools", "housekeeping"))), ["runs.json"], "no lock, no folder")
        os.remove(os.path.join(root, "tools", "housekeeping", "runs.json"))
        src = work_source.WorkSource(self.config, store=None, agents=lambda: AGENTS, clock=lambda: NOW + 60)
        self.assertEqual(src.doc()[1]["health"]["housekeeping"], {"read": False, "every_days": 7, "rows": []})

    def test_no_record_answers_503_and_says_why(self):
        import work_source
        self.config.vault_dir = os.path.join(self.vault, "none")
        code, doc = work_source.WorkSource(self.config, clock=lambda: NOW).doc()
        self.assertEqual(code, 503)
        self.assertIn("no board record", doc["error"])

    def test_the_collector_answers_503_with_the_board_off(self):
        import collector
        app = collector.App.__new__(collector.App)
        app.work = None
        self.assertEqual(app.work_doc()[0], 503)


class Tools(unittest.TestCase):
    """The data tools read <tools_dir>/monitor/figures.json, which figures.gather writes from the collector's sources;
    the work document is one of them, so a tool's figure is the screen's."""

    def figures(self):
        import figures
        doc = build()

        class App:
            pass
        return doc, figures.gather(App(), now=NOW, extra={"work": lambda: doc}, base=False)

    def test_orders_by_status_agent_and_what_holds_them(self):
        import figures_tools as T
        doc, fig = self.figures()
        got = T.orders(fig, now=NOW)
        rows = by_id(got["rows"], "order")
        for o in doc["orders"]:
            r = rows[o["id"]]
            self.assertEqual((r["status"], r["agent"], r["held"]), (o["status"], o["agent"], (o["hold"] or {}).get("kind")))
        self.assertEqual([r["order"] for r in T.orders(fig, status="held", agent="builders", now=NOW)["rows"]],
                         ["p1-t1502-wo5-store-the-piece", "p1-t1504-wo8-store-the-piece", "p1-t1305-wo13-store-the-piece"])
        self.assertEqual([r["order"] for r in T.orders(fig, held="you", now=NOW)["rows"]], ["p1-t1502-wo5-store-the-piece"])

    def test_gaps_by_level_and_holder(self):
        import figures_tools as T
        doc, fig = self.figures()
        got = T.gaps(fig, holder="owner", now=NOW)
        self.assertEqual([r["gap"] for r in got["rows"]], [r["gap"] for r in doc["unplanned"]["with_you"]])
        self.assertEqual([r["gap"] for r in T.gaps(fig, level="goal", now=NOW)["rows"]], ["gap2", "gap6"])

    def test_phases_and_an_order_s_cost_and_the_resolution_doc(self):
        import figures_tools as T
        doc, fig = self.figures()
        self.assertEqual([(r["phase"], r["state"], r["steps"]) for r in T.phases(fig, now=NOW)["rows"]],
                         [(p["number"], p["state"], p["steps"]) for p in doc["phases"]])
        cost = T.order_cost(fig, order="p1-t1501-wo4-store-the-piece", now=NOW)["rows"]
        self.assertEqual([(p["name"], p.get("runs")) for p in cost[0]["parts"]],        # the review of #47 (10f)
                         [("builders", None), ("review", 1), ("scout", 2)])
        self.assertEqual(T.resolution(fig, now=NOW)["rows"], [])
        every = T.order_cost(fig, now=NOW)["rows"]          # the review of #47 (10e): a done order's cost too
        self.assertEqual(every, sorted(every, key=lambda r: -r["weighted"]))
        self.assertIn({"order": "p1-t1501-wo4-store-the-piece", "agent": "builders", "status": "picked", "weighted": cost[0]["weighted"],
                       "parts": 4}, every)


class Design(unittest.TestCase):
    """v19.5 (K4): the Design screen's figures, worked out once in the collector: open gaps over fourteen days with a
    mark at each change order, the open gaps by level and holder, and each open question with the orders it holds."""

    def setUp(self):
        import work_source
        self.d = build(change_orders=work_source.change_order_rows(WS.CHANGE_ORDERS, WS.record().gaps))["design"]

    def test_two_documents_delivered_are_two_change_orders(self):
        import work_source
        rel = "keeper/2027-01-15-desk-document-d%d/document.md"      # v2.0.0 (part 5, K4)
        gaps = {"gap%d" % n: {"closed_by": "change order " + rel % (1 if n == 1 else 2), "opened": 0} for n in (1, 2, 3)}
        rows = work_source.change_order_rows([{"name": rel % n, "commit": "c%d" % n, "t": n * 10, "from": "owner"} for n in (1, 2)], gaps)
        self.assertEqual([(r["name"], r["closed"]) for r in rows], [("2027-01-15-desk-document-d1.md", 1), ("2027-01-15-desk-document-d2.md", 2)])

    def test_open_gaps_over_fourteen_days_each_day_s_end_today_at_now(self):
        s = self.d["open_series"]
        self.assertEqual([r["day"] for r in s][0], "2026-11-07")
        self.assertEqual([r["day"] for r in s][-1], "2026-11-20")
        self.assertEqual([r["open"] for r in s], [0] * 9 + [1, 2, 3, 5, 6])

    def test_a_mark_at_each_change_to_the_spec_within_the_fourteen_days(self):
        self.assertEqual(self.d["marks"], [{"day": "2026-11-16", "name": "co-2.md", "closed": 0, "opened": 6}])

    def test_open_gaps_by_level_and_by_who_has_them(self):
        self.assertEqual(self.d["by_level"], {"scope": {"owner": 0, "vault": 1, "planner": 0},
                                              "goal": {"owner": 0, "vault": 2, "planner": 0},
                                              "task": {"owner": 2, "vault": 0, "planner": 0},
                                              "order": {"owner": 0, "vault": 0, "planner": 1}})

    def test_each_open_question_with_the_orders_it_holds_and_who_has_it(self):
        q = {r["id"]: r for r in self.d["questions"]}
        self.assertEqual(sorted(q), ["q1", "q2", "q3"], "an answered question is not open")
        self.assertEqual((q["q1"]["holder"], q["q1"]["to"], q["q1"]["holds"], q["q1"]["age"]),
                         ("you", "owner", ["p1-t1502-wo5-store-the-piece"], 5 * H))
        self.assertEqual((q["q2"]["holder"], q["q3"]["holder"], q["q3"]["holds"]), ("vault", "other", ["p1-t1305-wo11-store-the-piece"]))
        self.assertEqual(q["q1"]["text"], "Which clock does the store read: the tick clock or the wall clock?")
        self.assertEqual([r["id"] for r in self.d["questions"]], ["q3", "q1", "q2"], "the oldest first")

    def test_a_question_whose_order_is_done_holds_nothing(self):
        rec = WS.record()
        rec.orders["p1-t1502-wo5-store-the-piece"] = dict(rec.orders["p1-t1502-wo5-store-the-piece"], status="done")
        q = {r["id"]: r for r in build(rec=rec)["design"]["questions"]}
        self.assertEqual(q["q1"]["holds"], [])



class Spend(unittest.TestCase):
    """v19.5 (K5): what the orders cost, worked out once in the collector from the history store's order rows."""

    def setUp(self):
        import work_source
        self.ws = work_source
        self.rows = {r["order"]: r for r in WS.costs()}
        self.w = {o: work_source.cost_of(r, None, None) for o, r in self.rows.items()}
        self.s = build(costs_since=NOW - 30 * DAY)["spend"]

    def test_each_order_confirmed_one_mark_by_its_tokens_with_the_middle_and_the_85th(self):
        marks = self.s["confirmed"]["marks"]
        self.assertEqual([m["order"] for m in marks], ["p1-t1-wo1-store-the-piece", "p1-t1-wo2-store-the-piece", "p1-t1501-wo3-store-the-piece-tests"], "the confirmed, by when each ended")
        ws = sorted(self.w[o]["weighted"] for o in ("p1-t1-wo1-store-the-piece", "p1-t1-wo2-store-the-piece", "p1-t1501-wo3-store-the-piece-tests"))
        self.assertEqual((self.s["confirmed"]["median"], self.s["confirmed"]["p85"]), (ws[1], ws[2]))
        self.assertEqual(self.s["confirmed"]["by_type"], {"room": {"orders": 3, "median": ws[1], "p85": ws[2]}})

    def test_the_marks_are_the_last_four_weeks_so_a_year_of_orders_stays_small(self):
        rec = WS.record()       # a mark is at its confirm (the review of #47, data 9): p1-t1-wo1-store-the-piece confirmed 40 days ago
        rec.orders["p1-t1-wo1-store-the-piece"]["rulings"] = [dict(r, at=NOW - 40 * DAY) for r in rec.orders["p1-t1-wo1-store-the-piece"]["rulings"]]
        c = build(rec=rec)["spend"]["confirmed"]
        self.assertEqual(([m["order"] for m in c["marks"]], c["days"]), (["p1-t1-wo2-store-the-piece", "p1-t1501-wo3-store-the-piece-tests"], 28))

    def test_the_document_says_whether_the_store_holds_any_subagent_run(self):
        self.assertTrue(self.s["subagents"])        # the review of #47 (data 4): counted from v19.4, and said so
        none = [dict(r, subagents=[]) for r in WS.costs()]
        self.assertFalse(build(costs=none)["spend"]["subagents"])

    def test_agents_this_week_own_session_beside_subagents_largest_first(self):
        a = {r["agent"]: r for r in self.s["agents"]}
        # the first review of #49 (10c): the sample's denied order, p1-t1302-wo10-store-the-piece, was withdrawn this week
        self.assertEqual([r["agent"] for r in self.s["agents"]], ["builders", "gauges", "inspector"])
        self.assertEqual((a["gauges"]["own"], a["gauges"]["subagents"]), (self.w["p1-t1302-wo10-store-the-piece"]["parts"][0]["weighted"], 0))
        own = self.w["p1-t1501-wo3-store-the-piece-tests"]["parts"][0]["weighted"] + self.w["p1-t1501-wo4-store-the-piece"]["parts"][0]["weighted"]
        subs = sum(p["weighted"] for p in self.w["p1-t1501-wo4-store-the-piece"]["parts"][1:])
        self.assertEqual((a["builders"]["own"], a["builders"]["subagents"], a["builders"]["orders"]), (own, subs, 2))
        self.assertEqual(a["builders"]["subagent_runs"], 3)

    def test_the_opus_share_adds_to_the_week(self):
        # v19.6 (K4, data decision 3): the shares are of all the week's tokens, the ledger's, not the orders' only
        # (test_v19_6_opus_figures.py); without a store the document has none
        f = self.s["figures"]
        self.assertEqual((f["by_model"], f["opus_share"]), ({}, None))
        import work_source
        f = build(ledger_week=WS.week(work_source))["spend"]["figures"]
        self.assertAlmostEqual(sum(f["by_model"].values()), 1.0)
        self.assertEqual(f["opus_share"], f["by_model"]["opus"])

    def test_the_share_of_verdicts_denied_and_the_start_sizes(self):
        f = self.s["figures"]
        self.assertEqual(f["denied"], {"denied": 2, "of": 3, "share": 2 / 3})
        self.assertEqual(f["start_sizes"]["room"], {"own": 40000, "subagents": {"review": 30000, "scout": 20000}})
        self.assertEqual(f["start_sizes"]["inspector"], {"own": 25000, "subagents": {}})

    def test_the_days_for_each_requirement_and_the_subagents_for_each_order(self):
        """v2.0.0 (part 4, K7): a requirement is done at the last confirm of the orders that cover it, from their first pick."""
        import work_source
        rec = types.SimpleNamespace(tasks={"t9": {"id": "t9", "body": [{"requirements": [{"id": "f", "text": "it does f"}, {"id": "g", "text": "it does g", "past": 9}]}]}}, orders={
            "wo11": {"id": "wo11", "kind": "tests", "status": "done", "covers": ["h"]},
            "wo12": {"id": "wo12", "status": "done", "task": "t8", "covers": ["i"]}, "wo13": {"id": "wo13", "status": "done", "task": "t10", "covers": ["i"]},
            "wo9": {"id": "wo9", "task": "t9", "status": "done", "covers": ["g"]}, "wo10": {"id": "wo10", "task": "t9", "status": "done", "covers": ["g"]},
            "wo7": {"id": "wo7", "kind": "tests", "task": "t9", "status": "done", "covers": ["f"]},
            "wo8": {"id": "wo8", "kind": "code", "task": "t9", "status": "picked", "covers": []},
            "wo1": {"id": "wo1", "status": "done", "covers": ["a", "b"]}, "wo2": {"id": "wo2", "status": "done", "covers": ["b"]},
            "wo3": {"id": "wo3", "status": "picked", "covers": ["c"]}, "wo4": {"id": "wo4", "status": "done", "covers": ["c", "d"]},
            "wo5": {"id": "wo5", "status": "withdrawn", "covers": ["a"]}, "wo6": {"id": "wo6", "status": "done", "covers": ["e"]}})
        rows = [{"order": "wo%d" % n, "picked": NOW - p * DAY} for n, p in ((1, 20), (2, 6), (3, 1), (4, 3), (6, 60), (7, 5), (8, 1), (9, 25), (10, 15), (11, 9), (12, 90), (13, 7))]
        confirms = {"wo7": NOW - 4 * DAY, "wo11": NOW - 8 * DAY, "wo12": NOW - 89 * DAY, "wo13": NOW - 4 * DAY,
                    "wo9": NOW - 24 * DAY, "wo10": NOW - 14 * DAY, "wo1": NOW - 18 * DAY, "wo2": NOW - 2 * DAY, "wo4": NOW - 1 * DAY, "wo6": NOW - 40 * DAY}
        got = work_source.requirement_days(rec, rows, confirms, NOW)
        self.assertEqual([(round(d, 6), round((NOW - at) / DAY, 6)) for d, at in got], [(2, 18), (1, 14), (3, 4), (18, 2), (2, 1)],
                         "a, g, i, b, d: g as the spec has it now, i as its newer task has it, h not for its tests alone")
        self.assertEqual(work_source._week_and_all(got, NOW), {"count": 3, "median": 3, "most": 18, "of": 5, "usual": 2})
        self.assertEqual(work_source._week_and_all([], NOW)["of"], 0)
        self.assertEqual(self.s["figures"]["subagents_each"]["of"], len(self.s["confirmed"]["marks"]))

    def _with(self, orders=(), rows=(), change=None):
        rec = WS.record()
        for o in orders:
            rec.orders[o["id"]] = o
        if change:
            change(rec)
        return build(rec=rec, costs=WS.costs() + list(rows), costs_since=NOW - 30 * DAY)["spend"]

    def _row(self, order, agent, typ, model, **kw):
        return dict(WS.costs()[0], order=order, agent=agent, type=typ, model=model, sessions=["s-" + order], **kw)

    def test_a_merge_and_a_mail_order_done_ten_days_ago_are_not_this_week(self):
        # the review of #47 (data 2): a row the cost record never saw end stayed "worked now" for good
        old = NOW - 10 * DAY
        orders = [{"id": "wo90", "kind": "merge", "status": "done", "since": old, "agent": "inspector"},
                  {"id": "wo91", "kind": "mail", "status": "done", "since": old, "agent": "builders"}]
        rows = [self._row("wo90", "inspector", "inspector", "Opus", picked=old - H, ended=None, how=None),
                self._row("wo91", "builders", "room", "Sonnet", picked=old - H, ended=None, how=None)]
        s = self._with(orders, rows)
        self.assertEqual(s["agents"], self.s["agents"])
        self.assertEqual(s["figures"]["by_model"], self.s["figures"]["by_model"])
        picked = [dict(orders[0], status="picked", since=NOW - H)]
        s = self._with(picked, [dict(rows[0], picked=NOW - H)])
        self.assertEqual({a["agent"]: a["orders"] for a in s["agents"]}["inspector"], 2, "one picked now is this week")

    def test_a_cost_from_before_counting_is_no_mark_and_since_is_the_store_s(self):
        # the review of #47 (data 4): a partial cost (picked before the store counted) drew as a whole order
        rows = WS.costs()
        rows[2] = dict(rows[2], sessions_on_record=False)
        c = build(costs=rows, costs_since=NOW - 30 * DAY)["spend"]["confirmed"]
        self.assertEqual([m["order"] for m in c["marks"]], ["p1-t1-wo1-store-the-piece", "p1-t1-wo2-store-the-piece"])

    def test_a_reported_order_is_no_mark_until_its_confirm(self):
        # the review of #47 (data 9): "each order confirmed" took the reporter's done form
        orders = [{"id": "wo95", "kind": "code", "status": "reported", "since": NOW - DAY, "agent": "builders",
                   "task": "p1-t1501-builders"}]
        rows = [self._row("wo95", "builders", "room", "Sonnet", picked=NOW - 2 * DAY, ended=NOW - DAY, how="done")]
        marks = self._with(orders, rows)["confirmed"]["marks"]
        self.assertNotIn("wo95", [m["order"] for m in marks])
        self.assertEqual([m["order"] for m in marks], ["p1-t1-wo1-store-the-piece", "p1-t1-wo2-store-the-piece", "p1-t1501-wo3-store-the-piece-tests"])

    def test_with_no_order_costs_yet_it_says_since_when(self):
        s = build(costs=[], costs_since=None)["spend"]
        self.assertEqual((s["counted"], s["since"], s["confirmed"]["marks"], s["agents"]), (False, None, [], []))
        s = build(costs=[], costs_since=NOW - DAY)["spend"]
        self.assertEqual((s["counted"], s["since"]), (False, NOW - DAY))



class Waits(unittest.TestCase):
    """v19.5 (K6): what Health draws from the record, worked out in the collector: every held or stuck order by how
    long it has waited, in rows by what it waits on, with the usual wait and the limit; orders confirmed each day for
    fourteen days; each housekeeping run against housekeeping.every_days."""

    RUNS = {"crew/store": {"room": "builders", "started": NOW - 9 * DAY, "head": "a" * 40, "deadline": NOW - 9 * DAY + 1200,
                           "outcome": "returned", "ended": NOW - 9 * DAY + 900,
                           "returned": {"fixed": ["a stale import"], "behaviour": [], "security": [], "gaps": []}},
            "crew/gauge": {"room": "gauges", "started": NOW - 2 * DAY, "head": "b" * 40, "deadline": NOW - 2 * DAY + 1200,
                           "outcome": "returned", "ended": NOW - 2 * DAY + 600,
                           "returned": {"fixed": [], "behaviour": ["gauge.py:12 reads the wall clock"], "security": [],
                                        "gaps": ["gap9"]}}}

    def setUp(self):
        self.h = build(housekeeping={"runs": self.RUNS, "every_days": 7})["health"]

    def test_every_held_or_stuck_order_by_its_wait_in_rows_by_what_it_waits_on(self):
        self.assertEqual([(w["order"], w["row"], w["age"]) for w in self.h["waiting"]], [
            ("p1-t1502-wo5-store-the-piece", "you", 5 * H), ("p1-t1503-wo6-store-the-piece", "run", 30 * H), ("p1-t1504-wo8-store-the-piece", "vault", 2 * H), ("p1-t1305-wo11-store-the-piece", "other", 50 * H),
            ("p1-t1301-wo9-store-the-piece", "order", 6 * H), ("p1-t1305-wo13-store-the-piece", "unnamed", 1 * H), ("p1-t1302-wo12-store-the-piece", "stuck", 4 * H)])
        self.assertEqual((self.h["usual"], self.h["limit"]), (5 * H, 24 * H))

    def test_the_top_line_counts_stuck_and_held_past_the_limit_on_you_and_on_others(self):
        self.assertEqual(self.h["summary"], {"stuck": 1, "you": 1, "others": 1})
        h = build(held_limit_hours=4)["health"]
        self.assertEqual(h["summary"], {"stuck": 1, "you": 2, "others": 2}, "the stuck order is not counted again as held")

    def test_a_run_request_past_the_limit_is_held_on_you_as_the_owner_s_list_says(self):
        # the review of #47 (data 1, screens 1): Health's top line read "others" for a run request; one figure, once
        for limit in (4, 24):
            doc = build(held_limit_hours=limit)
            self.assertEqual(doc["health"]["summary"]["you"], len(doc["summary"]["past_limit"]["you"]), limit)
            self.assertEqual(doc["health"]["summary"]["others"], len(doc["summary"]["past_limit"]["others"]), limit)

    def test_orders_confirmed_each_day_fourteen_days_with_the_middle_day(self):
        days = self.h["confirmed_days"]
        self.assertEqual((len(days), days[0]["day"], days[-1]["day"]), (14, "2026-11-07", "2026-11-20"))
        self.assertEqual({d["day"]: d["n"] for d in days if d["n"]}, {"2026-11-18": 1})
        self.assertEqual(self.h["confirmed_median"], 0)

    def test_each_housekeeping_against_every_days(self):
        rows = {r["repository"]: r for r in self.h["housekeeping"]["rows"]}
        self.assertEqual((rows["crew/store"]["age"], rows["crew/store"]["late"]), (9 * DAY, True))
        self.assertEqual((rows["crew/gauge"]["late"], rows["crew/gauge"]["returned"]),
                         (False, {"fixed": 0, "behaviour": 1, "security": 0, "gaps": ["gap9"]}))
        self.assertEqual(self.h["housekeeping"]["every_days"], 7)

    def test_without_a_housekeeping_record_it_says_what_it_waits_for(self):
        self.assertEqual(build()["health"]["housekeeping"], {"read": False, "every_days": None, "rows": []})
        self.assertEqual(build(housekeeping={"runs": {}, "every_days": 7})["health"]["housekeeping"],
                         {"read": True, "every_days": 7, "rows": []})


class Sample(unittest.TestCase):
    """The committed sample (the dev server's /api/work and the node tests' payload) is what tools/work_sample.py writes."""

    def test_the_committed_sample_is_the_generator_s(self):
        self.assertTrue(os.path.isfile(WS.PATH), "samples/fleet-monitor-work/sample-work.json is committed")
        with open(WS.PATH, encoding="utf-8") as h:
            self.assertEqual(h.read(), WS.text(), "run tools/work_sample.py --write")

    def test_the_sample_holds_every_case_the_screens_draw(self):
        """v19.5 (K8): each "what holds it", each kind of phase, each holder of a gap, an order with subagents, each
        housekeeping outcome, a change order, the resolution doc, and an order confirmed (the outlier day is the
        Efficiency sample's, v17.11)."""
        import work_source
        d = json.loads(WS.text())
        self.assertEqual({o["hold"]["kind"] for o in d["orders"] if o["hold"]}, set(work_source.WAIT_ROWS))
        self.assertEqual({p["state"] for p in d["phases"]}, {"finished", "open", "planned", "planning"})
        held = {who for lv in d["design"]["by_level"].values() for who, n in lv.items() if n}
        self.assertEqual(held, {"owner", "vault", "planner"})
        self.assertTrue(any(len([p for p in (o["cost"] or {}).get("parts") or []][1:]) >= 2 for o in d["orders"]))
        hk = d["health"]["housekeeping"]["rows"]
        self.assertEqual(({r["late"] for r in hk}, {r["outcome"] for r in hk}), ({True, False}, {"returned", "stopped"}))
        self.assertTrue(d["change_orders"] and d["resolution"]["open"] and d["confirmed"])


class MailKind(unittest.TestCase):
    """v19.5 (K7): each letter in Mail carries its kind, by the classifier Health counts kinds with."""

    def kind(self, asking):
        import datetime
        import mail_source
        text = "**From:** builders\n**Subject:** p1-t1501-wo4-store-the-piece\n" + ("**Asking for:** %s\n" % asking if asking else "") + "\nbody\n"
        return mail_source.build_message("2026-11-20_builders_p1-t1501-wo4-store-the-piece", text, NOW, False, datetime.timezone.utc)["kind"]

    def test_each_letter_has_its_kind(self):
        self.assertEqual([self.kind(a) for a in ("a fix in your repo: run the migration", "a decision: which clock",
                                                 "awareness, no action", None)],
                         ["hands", "decision", "awareness", "none"])


class Confirmed(unittest.TestCase):
    """v19.5 (K7): every order confirmed (done, by its last confirm ruling), a finished phase's too, with when, so History
    counts the orders confirmed in its range as Health counts them each day."""

    def test_every_confirmed_order_with_its_last_confirm(self):
        c = build()["confirmed"]
        self.assertEqual([x["order"] for x in c], ["p1-t1-wo1-store-the-piece", "p1-t1-wo2-store-the-piece", "p1-t1501-wo3-store-the-piece-tests"], "the finished phase's orders too")
        self.assertEqual(c[-1]["at"], NOW - 2 * DAY)


class Review47(unittest.TestCase):
    """The review of #47's data half: findings 5 to 8, each from a record the kit's own shapes."""

    def test_the_planner_s_list_is_the_kit_s(self):
        # data 5: "By agent" showed the planner's work orders, never its job list
        import floor
        rec = WS.record()
        rec.orders["p1-t1301-wo9-store-the-piece"] = dict(rec.orders["p1-t1301-wo9-store-the-piece"], status="stuck", stuck_by="denials", stuck="denied twice: x")
        agents = AGENTS + [{"name": "planner", "type": "planner", "model": "Opus", "doing": "idle"}]
        doc = build(rec=rec, agents=agents)
        planner = {a["name"]: a for a in doc["agents"]}["planner"]
        jobs = floor.stuck_jobs(rec) + floor.order_jobs(rec)    # named as its own list names them: the order or task
        self.assertEqual([j["order"] for j in planner["jobs"]], [j.get("order") or j.get("task") for j in jobs])
        self.assertEqual([j["job_id"] for j in planner["jobs"]], [j["id"] for j in jobs])
        self.assertEqual(planner["jobs"][0]["order"], "p1-t1301-wo9-store-the-piece")

    def test_a_carried_task_waits_for_its_receiving_goal_s_phase(self):
        # v21.11 (K2): its own goal's phase is finished: it said "when phase 1 opens"
        rec = WS.record()
        t = json.loads(json.dumps(rec.tasks["p1-t1601-builders"]))
        t["id"] = "p1-t1309-builders"
        t["front"]["goal"] = "[[p1-clock1]]"
        rec.tasks["p1-t1309-builders"] = t
        g = rec.goals["p1-clock1"] = json.loads(json.dumps(rec.goals["p1-clock1"]))
        self.assertEqual(g["front"]["state"], "accomplished")
        to = rec.tasks["p1-t1601-builders"]["front"]["goal"]
        g["body"] = list(g.get("body") or []) + [{"text": ["", "carried forward:: [[p1-t1309-builders]] - not begun · to %s" % to, ""]}]
        doc = build(rec=rec)
        task = {x["id"]: x for x in doc["tasks"]}["p1-t1309-builders"]
        self.assertEqual(task["no_orders"], {"when": "phase", "why": "when phase 3 opens"})
        # and it is shown in the goal it keeps from being ready for review
        self.assertEqual([x["id"] for x in doc["goals"] if "p1-t1309-builders" in x["tasks"]], [task["goal"]])
        self.assertEqual((task["goal"], task["phase"]), (to.strip("[]"), "3"))

    def test_a_goal_with_only_a_carried_task_is_still_being_planned(self):
        # v21.11 (K2): as floor.taskless_goals has it: the planner's list still holds the phase
        rec = WS.record()
        gid = rec.tasks["p1-t1601-builders"]["front"]["goal"].strip("[]")
        rec.goals = {g: x for g, x in rec.goals.items() if g == gid or str(x["front"].get("phase")) != "3"}
        for tid in [t for t, x in rec.tasks.items() if x["front"]["goal"].strip("[]") == gid]:
            rec.tasks[tid] = json.loads(json.dumps(rec.tasks[tid]))
            rec.tasks[tid]["front"]["goal"] = "[[p1-clock1]]"
        g = rec.goals["p1-clock1"] = json.loads(json.dumps(rec.goals["p1-clock1"]))
        g["body"] = list(g.get("body") or []) + [{"text": ["", "carried forward:: [[p1-t1601-builders]] - not begun · to [[%s]]" % gid, ""]}]
        doc = build(rec=rec)
        self.assertEqual({x["id"]: x for x in doc["goals"]}[gid]["tasks"], ["p1-t1601-builders"])
        phase = {p["id"]: p for p in doc["phases"]}["p3"]
        self.assertEqual((phase["steps"]["tasks"], phase["state"]), ({"done": 0, "of": 1}, "planning"))

    def test_a_goal_signed_off_in_an_older_factory_is_planned_and_its_phase_finished(self):
        # v2.0.0 (part 6): it came in with no tasks, in a phase nobody closed
        rec = WS.record()
        for n, goals in (("8", ("accomplished",)), ("9", ("accomplished", "planned"))):
            rec.phases["p" + n] = {"id": "p" + n, "number": n, "opened": None, "closed": None}
            for k, state in enumerate(goals):
                gid = "p%s-%s" % (n, "older" if state == "accomplished" else "newer")
                rec.goals[gid] = {"id": gid, "kind": "goal", "note": "Board/Goals/%s.md" % gid, "front": {"type": "goal", "id": gid, "state": state, "phase": n},
                                  "body": [{"text": ["", "# %s · x" % gid, ""]}]}
        got = {p["number"]: p for p in build(rec=rec)["phases"]}
        self.assertEqual((got["8"]["state"], got["8"]["steps"]["tasks"]), ("finished", {"done": 1, "of": 1}))
        self.assertEqual((got["9"]["state"], got["9"]["steps"]["tasks"]), ("planning", {"done": 1, "of": 2}))

    def test_an_owner_s_chore_with_no_orders_is_not_the_planner_s_now(self):
        # data 6: a task off the planner's list said "the planner writes them now"
        rec = WS.record()
        t = json.loads(json.dumps(rec.tasks["p1-t1304-builders"]))
        t["id"] = "p1-t1309-builders"
        t.setdefault("front", {}).update({"type": "chore", "component": "owner"})
        rec.tasks["p1-t1309-builders"] = t
        doc = build(rec=rec)
        task = {x["id"]: x for x in doc["tasks"]}["p1-t1309-builders"]
        self.assertNotEqual(task["no_orders"]["when"], "now", task["no_orders"])
        self.assertIn("owner", task["no_orders"]["why"])
        self.assertNotIn("p1-t1309-builders", [x["task"] for x in doc["unplanned"]["planner"]["tasks"]])
        self.assertEqual({x["id"]: x for x in doc["tasks"]}["p1-t1304-builders"]["no_orders"]["when"], "now")

    def test_a_change_order_s_commit_names_its_sender(self):
        # data 7: the vault's commit says "From keeper;", with no colon, so every change order read "from design"
        import shutil
        import subprocess
        import tempfile
        import changeorder
        import work_source
        d = tempfile.mkdtemp(prefix="co-from-")
        self.addCleanup(shutil.rmtree, d, True)
        git = lambda *a: subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, check=True)  # noqa
        git("init", "-q")
        git("config", "user.email", "kit@example.invalid")
        git("config", "user.name", "kit")
        msg = changeorder.message({"subject": "the tick", "from": "keeper"}, "keeper/co.md",
                                  {"sections": ["The Store"], "added": [], "changed": ["t1504-r1"], "removed": [],
                                   "moved": []})
        git("commit", "-q", "--allow-empty", "-m", msg)
        got = work_source.applied_change_orders(d)
        self.assertEqual([(c["name"], c["from"]) for c in got], [("keeper/co.md", "keeper")])

    def test_days_are_the_factory_s_days(self):
        # data 8: a confirm at 04:06 UTC is the evening before in a factory five hours west
        import datetime
        rec = WS.record()
        at = datetime.datetime(2026, 11, 19, 4, 6, tzinfo=datetime.timezone.utc).timestamp()
        rec.orders["p1-t1501-wo3-store-the-piece-tests"]["rulings"] = [dict(r, at=at) for r in rec.orders["p1-t1501-wo3-store-the-piece-tests"]["rulings"]]
        west = datetime.timezone(datetime.timedelta(hours=-5))
        days = {d["day"]: d["n"] for d in build(rec=rec, tz=west)["health"]["confirmed_days"] if d["n"]}
        self.assertEqual(days, {"2026-11-18": 1})
        days = {d["day"]: d["n"] for d in build(rec=rec)["health"]["confirmed_days"] if d["n"]}
        self.assertEqual(days, {"2026-11-19": 1})


class Review47Small(unittest.TestCase):
    """The review of #47 (data 10): the small items, each red first."""

    def source(self, **kw):
        src = Source("test_the_source_reads_the_record_as_the_document_does")
        src.setUp()
        self.addCleanup(src.doCleanups)
        import work_source
        return work_source.WorkSource(src.config, agents=lambda: AGENTS, clock=lambda: NOW, **kw)

    def test_a_the_log_is_read_under_the_record_s_shared_lock(self):
        import contextlib
        import board
        held = []
        shared, entries = board._shared, board.log_entries

        @contextlib.contextmanager
        def watch(vault):
            held.append(True)
            with shared(vault):
                yield
            held.pop()

        def log(vault):
            self.assertTrue(held, "the log read outside the shared lock")
            return entries(vault)
        board._shared, board.log_entries = watch, log
        self.addCleanup(setattr, board, "_shared", shared)
        self.addCleanup(setattr, board, "log_entries", entries)
        self.assertEqual(self.source().doc()[0], 200)

    def test_b_a_document_that_cannot_be_built_is_503_once_a_cache_period(self):
        import work_source
        calls = []

        def broken(*a, **k):
            calls.append(1)
            raise KeyError("since")
        real = work_source.work
        work_source.work = broken
        self.addCleanup(setattr, work_source, "work", real)
        src = self.source()
        code, doc = src.doc()
        self.assertEqual(code, 503)
        self.assertIn("could not be built", doc["error"])
        src.doc()
        self.assertEqual(len(calls), 1, "the failure is cached like a document")

    def test_c_the_fold_also_leaves_out_finished_phases_tasks_and_old_confirms(self):
        import work_source
        real = work_source.MAX_BYTES
        work_source.MAX_BYTES = 1
        self.addCleanup(setattr, work_source, "MAX_BYTES", real)
        doc = self.source().doc()[1]
        finished = {p["number"] for p in doc["phases"] if p["state"] == "finished"}
        self.assertTrue(finished)
        self.assertFalse([t for t in doc["tasks"] if t["phase"] in finished])
        self.assertIn("tasks of finished phases", doc["folded"])

    def figures(self, work):
        import figures

        class App:
            pass
        return figures.gather(App(), now=NOW, extra={"work": work}, base=False)

    def test_d_a_tool_says_why_when_the_record_was_not_read(self):
        import figures
        import figures_tools as T

        class App:
            def snapshot(self):
                return {}

            def work_doc(self):
                return 503, {"error": "the board's record cannot be read: orders/%s.json" % ("wo1")}
        for name in ("health_doc", "efficiency_doc", "board_doc", "design_doc", "routes_doc"):
            setattr(App, name, lambda self, *a: (503, {}))
        fig = figures.gather(App(), now=NOW)
        for tool in (T.gaps, T.phases, T.order_cost, T.resolution):
            got = tool(fig, now=NOW)
            self.assertEqual(got["rows"], [], tool.__name__)
            self.assertIn("cannot be read", got.get("work") or "", tool.__name__)

    def test_e_every_costed_order_a_finished_phase_s_too(self):
        import figures_tools as T
        doc = build()
        fig = self.figures(lambda: doc)
        got = {r["order"] for r in T.order_cost(fig, now=NOW)["rows"]}
        self.assertEqual(got, {r["order"] for r in WS.costs()})

    def test_f_an_order_with_seventy_subagent_runs_still_answers(self):
        import figures_tools as T
        rows = WS.costs()
        many = [dict(rows[3]["subagents"][0], name="scout") for _ in range(70)]
        rows[3] = dict(rows[3], subagents=many)
        doc = build(costs=rows)
        got = T.order_cost(self.figures(lambda: doc), order="p1-t1501-wo4-store-the-piece", now=NOW)
        self.assertEqual(len(got["rows"]), 1, got.get("cut"))
        self.assertEqual(got["rows"][0]["parts"][1]["runs"], 70)

    def test_f_eighty_runs_each_named_apart_still_answer(self):
        import figures_tools as T      # the review's repro_tool_cap: eighty subagents, each its own name
        parts = [{"name": "own", "model": "Opus", "tokens": 9, "start_size": 1, "weighted": 9.0}] + [
            {"name": "review-%d" % i, "model": "Sonnet", "tokens": 50000, "start_size": 21000, "weighted": 12345.6 - i}
            for i in range(80)]
        doc = {"taken": NOW, "work": {"orders": [{"id": "p1-t1-wo1-store-the-piece", "agent": "inspector", "status": "done", "cost": {
            "weighted": 1, "tokens": 1, "parts": parts, "picked": NOW, "ended": NOW, "how": "done"}}],
            "costs": {"counted": True}}}
        got = T.order_cost(doc, order="p1-t1-wo1-store-the-piece", now=NOW)
        self.assertEqual(len(got["rows"]), 1, got.get("cut"))
        p = got["rows"][0]["parts"]
        self.assertEqual(sum(x.get("runs", 1) for x in p[1:]), 80, "every run is counted in some part")
        self.assertEqual(p[-1]["name"], "the other %d runs" % p[-1]["runs"])

    def test_g_the_kit_s_own_answers_are_not_counted_answered(self):
        rec = WS.record()
        before = build(rec=rec)["week"]["answered"]
        q = json.loads(json.dumps(next(iter(rec.questions.values()))))
        q.update(id="q90", answer="answered: the letter left its mailbox", answered_by="kit", answered_at=NOW - H)
        rec.questions["q90"] = q
        self.assertEqual(build(rec=rec)["week"]["answered"], before)


if __name__ == "__main__":
    unittest.main()


class Review47b(unittest.TestCase):
    """The second review of #47's data half: findings 1 to 3, each red first."""

    def _opened(self, log=()):
        import datetime
        rec = WS.record()
        opened = datetime.datetime(2026, 11, 11, 2, 0, tzinfo=datetime.timezone.utc).timestamp()
        rec.phases["p2"] = dict(rec.phases["p2"], opened="2026-11-11")
        for gid, at in (("gap1", opened + 2 * H), ("gap2", opened - 3 * H), ("gap3", opened + 3 * DAY)):
            rec.gaps[gid] = dict(rec.gaps[gid], opened=at)
        return rec, opened

    def test_a_phase_s_opening_day_is_the_kit_s_utc_day_in_any_factory_zone(self):
        # data 1: the kit signs the day in UTC; read in the factory's zone, a gap filed 2 h after opening moved bucket
        import datetime
        rec, _ = self._opened()
        for hours in (-5, 0, 9):
            tz = datetime.timezone(datetime.timedelta(hours=hours))
            g = by_id(build(rec=rec, tz=tz)["phases"], "number")["2"]["gaps"]
            self.assertEqual((g["found_build"], g["found_planning"]), (2, 1), "UTC%+d" % hours)

    def test_the_sign_line_in_the_log_gives_the_hour_it_opened(self):
        # data 1, the better fix: a gap filed an hour before the phase was signed open, the same UTC day, is planning
        rec, opened = self._opened()
        rec.gaps["gap2"] = dict(rec.gaps["gap2"], opened=opened - H)
        log = WS.log() + [{"what": "sign open", "kind": "phase", "id": "p2", "who": "owner", "t": opened}]
        g = by_id(build(rec=rec, log=log)["phases"], "number")["2"]["gaps"]
        self.assertEqual((g["found_build"], g["found_planning"]), (2, 1))

    def test_an_order_denied_long_ago_and_worked_now_is_this_week(self):
        # data 2: deny moves reported back to picked with no pick line, so the cost row keeps the denial as its end
        orders = [{"id": "wo96", "kind": "code", "status": "picked", "since": NOW - 8 * DAY, "agent": "gauges",
                   "task": "p1-t1501-builders"}]
        row = dict(WS.costs()[0], order="wo96", agent="gauges", type="room", model="Sonnet", sessions=["s-wo96"],
                   picked=NOW - 9 * DAY, ended=NOW - 8 * DAY, how="denied")
        rec = WS.record()
        for o in orders:
            rec.orders[o["id"]] = o
        s = build(rec=rec, costs=WS.costs() + [row], costs_since=NOW - 30 * DAY)["spend"]
        self.assertIn("gauges", [a["agent"] for a in s["agents"]])

    def test_a_goal_with_no_task_in_a_phase_not_closed_is_on_the_planner_s_list(self):
        # data 3: "By agent" left out the planner's phase jobs and said "No jobs." while a phase was being planned
        rec = WS.record()
        gid = next(g for g in sorted(rec.goals) if str(rec.goals[g]["front"].get("phase")) == "4")
        rec.goals["p1-panel9"] = json.loads(json.dumps(dict(rec.goals[gid], id="p1-panel9")))
        rec.goals["p1-panel9"]["front"].update({"state": "planned", "phase": 4})
        agents = AGENTS + [{"name": "planner", "type": "planner", "model": "Opus", "doing": "idle"}]
        planner = {a["name"]: a for a in build(rec=rec, agents=agents)["agents"]}["planner"]
        jobs = {j["job_id"]: j for j in planner["jobs"]}
        self.assertIn("phase@4", jobs)
        self.assertEqual((jobs["phase@4"]["status"], jobs["phase@4"]["order"]), ("phase", "phase 4"))
        self.assertIn("p1-panel9", jobs["phase@4"]["task"])

    def test_the_days_the_screens_print_are_the_factory_s(self):
        # data 5a: Design's change-order list and Efficiency's "counted since" printed UTC days beside the zone's marks
        import datetime
        west = datetime.timezone(datetime.timedelta(hours=-5))
        at = datetime.datetime(2026, 11, 19, 4, 6, tzinfo=datetime.timezone.utc).timestamp()
        doc = build(change_orders=[{"name": "Board/Changes/co-9.md", "t": at, "from": "design"}], costs_since=at, tz=west)
        self.assertEqual(doc["change_orders"][0]["day"], "2026-11-18")
        self.assertEqual(doc["spend"]["since_day"], "2026-11-18")
        self.assertEqual(build(change_orders=[{"name": "co-9.md", "t": at}], costs_since=at)["spend"]["since_day"],
                         "2026-11-19")

    def test_cost_per_requirement_counts_the_covers_of_confirmed_orders_only(self):
        # data 5b: a reported order's covers (its row says done, the inspector has not ruled) counted as requirements
        base = {a["agent"]: a for a in build(costs_since=NOW - 30 * DAY)["spend"]["agents"]}["builders"]
        rec = WS.record()
        rec.orders["wo95"] = {"id": "wo95", "kind": "code", "status": "reported", "since": NOW - DAY,
                                "agent": "builders", "task": "p1-t1501-builders", "covers": ["t1501-r1", "t1501-r2"]}
        row = dict(WS.costs()[0], order="wo95", agent="builders", type="room", model="Sonnet", sessions=["s-95"],
                   picked=NOW - 2 * DAY, ended=NOW - DAY, how="done")
        got = {a["agent"]: a for a in build(rec=rec, costs=WS.costs() + [row],
                                            costs_since=NOW - 30 * DAY)["spend"]["agents"]}["builders"]
        self.assertEqual((got["orders"], got["requirements"]), (base["orders"] + 1, base["requirements"]))

    def test_the_day_subagent_runs_count_from_is_the_upgrade_s(self):
        # data 5c: for 28 days after v19.4 the marks mix costs with and without subagents, and nothing said so
        s = build(upgrades=[{"version": "v19.3", "day": "2026-10-01"}, {"version": "v2.0.0", "day": "2026-11-15"},
                            {"version": "v2.0.1", "day": "2026-11-18"}])["spend"]
        self.assertEqual(s["subagents_from"], "2026-11-15")
        self.assertIsNone(build(upgrades=[])["spend"]["subagents_from"])
