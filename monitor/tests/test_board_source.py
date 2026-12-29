"""The board and the roadmap (v11): collector/board_source.py, GET /api/board and GET /api/roadmap.

  States    every goal and task state of the sample, rows in rank order, the bar's counts, requirements' results,
            sections' states, replaces:, broken after done
  Holds     every hold source: an owed letter to the owner, a run request, the goal awaiting sign-off, a loop, a stale
            agent, an owed letter to an agent or a design session, waits_for; their order; the summary's counts
  Roadmap   accomplished by sign-off day, then the current phase, then the planned ones along after:; spec coverage;
            the upgrades from Decisions/
  Sources   a missing folder, each kind of malformed note (named, never fatal), a second current phase, an after: loop
  Queue     the waiting requests as the console parses them, written out; a refused request named; handled verdicts
  Week      the daily count per goal in the history store, and the week's change
  Served    the two endpoints through the collector (login, 503 when off)
  Privacy   no letter subject or body, and no command block, in either document

The sample is monitor/samples/fleet-monitor-board/, invented for the toy factory, copied into a temp dir per test."""
import datetime
import json
import os
import re
import shutil
import tempfile
import unittest

from _collector_support import Clock, Http, Tree, factory_site

import _samples
import board_source as bs  # noqa: E402  (collector/ is on sys.path via _collector_support)
import history_store  # noqa: E402
import letters_source  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=-4))
NOON = datetime.datetime(2026, 10, 30, 12, 0, tzinfo=TZ).timestamp()      # the sample's today
SAMPLE = os.path.join(_samples.SAMPLES, "fleet-monitor-board")
CREW = {"store": "pipeworks", "clock": "pipeworks", "ledger": "parcels"}


class Board(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="board-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for part in ("vault", "correspondence"):
            shutil.copytree(os.path.join(SAMPLE, part), os.path.join(self.root, part))
        for top, _, files in os.walk(os.path.join(self.root, "correspondence", "runs")):
            for f in files:
                path = os.path.join(top, f)
                with open(path) as h:
                    text = h.read()
                with open(path, "w") as h:
                    h.write(text.replace("@ROOT@", self.root))
                # v17.11 (K7): a fixed time from the file's dated name (the request at 09:00, its verdict at 10:00), so
                # the documents built from it do not depend on when the files were copied
                day = datetime.datetime.strptime(f[:10], "%Y-%m-%d").replace(hour=10 if f.endswith(".verdict.md") else 9, tzinfo=TZ)
                os.utime(path, (day.timestamp(), day.timestamp()))
        toml = os.path.join(self.root, "factory.toml")
        with open(toml, "w") as h:
            h.write(_samples.toy_factory_toml(self.root))
        self.config = factory_site.load_config(toml)
        self.vault = os.path.join(self.root, "vault")
        self.corr = os.path.join(self.root, "correspondence")
        self.clock = Clock(NOON)
        self.agents, self.loops = [], []

    def P(self, *rel):
        return os.path.join(self.root, *rel)

    def write(self, rel, text):
        path = self.P(*rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)

    def edit(self, rel, old, new):
        path = self.P(*rel.split("/"))
        with open(path) as h:
            text = h.read()
        self.assertIn(old, text)
        with open(path, "w") as h:
            h.write(text.replace(old, new))

    def source(self, store=None, queue=True):
        src = bs.BoardSource(self.vault, TZ, queue=self.P("correspondence", "runs") if queue else None,
                             config=self.config if queue else None, store=store, crew=CREW, clock=self.clock,
                             cache_seconds=0)
        letters = letters_source.LettersSource(self.corr, TZ, clock=self.clock)
        src.inputs = lambda: (letters.scan()["verdicts"], self.loops, self.agents)
        return src

    def board(self, **kw):
        code, doc = self.source(**kw).board_doc()
        self.assertEqual(code, 200, doc)
        return doc

    def roadmap(self, **kw):
        code, doc = self.source(**kw).roadmap_doc()
        self.assertEqual(code, 200, doc)
        return doc

    def task(self, doc, tid):
        return next(t for t in doc["tasks"] if t["id"] == tid)


class States(Board):
    def test_the_current_phase_s_tasks_in_rank_order_with_their_states(self):
        doc = self.board()
        self.assertEqual(doc["goal"]["id"], "p1-clock2")
        self.assertEqual(doc["goal"]["title"], "The store commits each tick")
        self.assertEqual([(t["id"], t["state"]) for t in doc["tasks"]], [
            ("p1-t2-builders", "done"), ("p1-t3-builders", "done"), ("p1-t4-builders", "claimed"), ("p1-t5-builders", "held"),
            ("p1-t6-builders", "proposed done"), ("p1-t7-builders", "open"), ("p1-t8-builders", "planned"), ("p1-t9-builders", "held"),
            ("p1-t10-builders", "claimed")])
        self.assertEqual(self.task(doc, "p1-t9-builders")["type"], "chore")
        self.assertEqual(self.task(doc, "p1-t4-builders")["component"], "ledger")
        self.assertEqual(self.task(doc, "p1-t4-builders")["orders"], ["wo11", "wo12"])
        self.assertEqual(self.task(doc, "p1-t2-builders")["orders"], [], "a done task's orders are not shown")
        self.assertEqual(self.task(doc, "p1-t4-builders")["owners"], ["parcels", "orchestrator"])

    def test_a_result_is_the_one_under_the_name_its_task_has_now(self):
        def note(result):
            return {"accepted": None, "rows": {"t2-r1": {"result": result, "commit": None}}}
        vault = {"goals": {}, "tasks": {}, "conformance": {"p1-t2-zeta": note("pending"), "p1-t2-alpha": note("passing")}}
        for now, got in (("p1-t2-alpha", "passing"), ("p1-t2-zeta", "pending")):
            with self.subTest(now=now):
                class Tasks(dict):
                    def values(self):
                        return []
                read = bs.Derive(dict(vault, tasks=Tasks({now: {}})), now=NOON)
                self.assertEqual(read.results["t2-r1"]["result"], got)

    def test_the_bar_counts_tasks_done_of_all_with_chores(self):
        p = self.board()["goal"]["progress"]
        self.assertEqual({k: p[k] for k in ("done", "in_progress", "held", "to_do", "total")},
                         {"done": 2, "in_progress": 3, "held": 2, "to_do": 2, "total": 9})
        self.assertAlmostEqual(p["pct"], 2 / 9)

    def test_requirements_carry_their_conformance_result_and_commit(self):
        doc = self.board()
        t4 = {r["id"]: r for r in self.task(doc, "p1-t4-builders")["requirements"]}
        self.assertEqual((t4["t4-r1"]["result"], t4["t4-r1"]["commit"]), ("pending", "e5f6a7b"))
        self.assertEqual((t4["t4-r2"]["result"], t4["t4-r2"]["owner_run"]), ("owner run", True))
        self.assertEqual(t4["t4-r1"]["text"], "The ledger posts one entry per tick.")
        t2 = {r["id"]: r for r in self.task(doc, "p1-t2-builders")["requirements"]}
        self.assertEqual((t2["t2-r2"]["result"], t2["t2-r2"]["replaced_by"]), ("replaced", ["t3-r1"]))
        self.assertEqual(self.task(doc, "p1-t6-builders")["requirements"][0]["result"], "passing")
        self.assertIsNone(self.task(doc, "p1-t7-builders")["requirements"][0]["result"], "no record yet")

    def test_a_vault_chore_is_the_vault_s_with_no_orchestrator(self):
        # v12, the owner's call of 2026-11-01: a component: vault task is the vault's own, which the orchestrator
        # never claims
        self.edit("vault/Board/Tasks/p1-t9-builders.md", "component: store", "component: vault")
        self.edit("vault/Board/Tasks/p1-t9-builders.md", "state: held", "state: claimed")
        t9 = self.task(self.board(), "p1-t9-builders")
        self.assertEqual((t9["component"], t9["owners"]), ("vault", ["vault"]))

    def test_a_vault_check_requirement_shows_its_row_like_any_other(self):
        # v12, K4: a vault chore's requirement names the vault check in place of a test; the inspector's row is a row
        self.edit("vault/Board/Tasks/p1-t9-builders.md", "carries a requirement tag. ^t9-r1\n",
                  "carries a requirement tag. ^t9-r1\n- The Ledger passes the vault check. ^t9-r2\n"
                  "  check:: vault · Specs/The Ledger.md\n")
        self.write("vault/Conformance/p1-t9-builders.md", '---\ntype: conformance\ntask: "[[p1-t9-builders]]"\ntags: [conformance]\n---\n\n'
                   "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n"
                   "| t9-r2 | factory check vault Specs/The Ledger.md | passing | 7a8b9c0 |\n")
        reqs = {r["id"]: r for r in self.task(self.board(), "p1-t9-builders")["requirements"]}
        self.assertEqual((reqs["t9-r2"]["result"], reqs["t9-r2"]["commit"]), ("passing", "7a8b9c0"))
        self.assertEqual(reqs["t9-r2"]["check"], ["Specs/The Ledger.md"])
        self.assertIsNone(reqs["t9-r1"]["check"])

    def test_sections_built_carry_their_states_and_replaces_is_shown(self):
        doc = self.board()
        self.assertEqual(self.task(doc, "p1-t2-builders")["builds"],
                         [{"page": "The Tick Clock", "block": "clock-store-commits", "state": "built"}])
        self.assertEqual(self.task(doc, "p1-t6-builders")["builds"][0]["state"], "pending")
        self.assertEqual(self.task(doc, "p1-t8-builders")["builds"][0]["state"], "planned")
        self.assertEqual(self.task(doc, "p1-t3-builders")["replaces"], ["t2-r2"])

    def test_a_requirement_failing_after_done_is_broken_on_its_task_and_in_the_summary(self):
        doc = self.board()
        self.assertEqual(self.task(doc, "p1-t2-builders")["broken"], ["t2-r1"])
        self.assertEqual(self.task(doc, "p1-t3-builders")["broken"], [])
        self.assertEqual(doc["goal"]["broken"], ["t2-r1"])
        self.assertEqual(doc["summary"]["broken"], 1)
        # until the inspector records it passing again
        self.edit("vault/Conformance/p1-t2-builders.md", "| failing |", "| passing |")
        self.assertEqual(self.board()["summary"]["broken"], 0)

    def test_the_goal_s_own_requirements(self):
        self.write("vault/Conformance/p1-clock2.md", "---\ntype: conformance\ntask: \"[[p1-clock2]]\"\naccepted: abc1234\n---\n\n"
                   "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n"
                   "| p1-clock2-r1 | tests/test_system.py::test_no_job_outside | passing | abc1234 |\n")
        reqs = self.board()["goal"]["requirements"]
        self.assertEqual([(r["id"], r["result"]) for r in reqs], [("p1-clock2-r1", "passing")])


class Holds(Board):
    def test_every_hold_source(self):
        doc = self.board()
        # the owner, 18:42 (the review of #2): every letter hold says which letter it is
        self.assertEqual(self.task(doc, "p1-t10-builders")["holds"], [
            {"kind": "you", "source": "letter", "mail_id": "2026-10-27-pipeworks-t10-which-size-unit",
             "letter": "2026-10-27-pipeworks-t10-which-size-unit", "since": "2026-10-27", "sender": "pipeworks",
             "wo": None, "order": None, "subject": "Which unit for the store's size"}])
        self.assertEqual(self.task(doc, "p1-t5-builders")["holds"], [
            {"kind": "you", "source": "run", "run_id": "2026-10-28-parcels-t5-load-test",
             "text": "run the ledger's load test, which needs root", "since": "2026-10-28"}])
        self.assertEqual(self.task(doc, "p1-t9-builders")["holds"],
                         [{"kind": "agent", "to": "parcels", "design": False, "since": "2026-10-28", "sender": "pipeworks",
                           "letter": "2026-10-28-pipeworks-t9-old-test-list", "wo": None, "order": None, "mail_id": None,
                           "subject": "The old tests that read the ledger"}])
        self.assertEqual(self.task(doc, "p1-t7-builders")["holds"],
                         [{"kind": "agent", "to": "design_bench", "design": True, "since": "2026-10-26", "sender": "vault",
                           "letter": "2026-10-26-vault-t7-restart-semantics", "wo": None, "order": None, "mail_id": None,
                           "subject": "What a restart may lose"}])
        self.assertEqual(self.task(doc, "p1-t8-builders")["holds"], [{"kind": "blocked", "task": "p1-t7-builders"}])
        self.assertEqual(self.task(doc, "p1-t2-builders")["holds"], [], "a done task holds nothing")
        self.assertEqual(self.task(doc, "p1-t6-builders")["holds"], [])

    def test_a_loop_and_a_stale_agent_and_the_order_of_holds(self):
        self.loops = [["parcels", "pipeworks"]]
        long_ago = datetime.datetime.fromtimestamp(NOON - 600, TZ).isoformat()
        self.agents = [{"name": "parcels", "kind": "trade", "state": "working", "last_update": long_ago},
                       {"name": "pipeworks", "kind": "trade", "state": "working",
                        "last_update": datetime.datetime.fromtimestamp(NOON, TZ).isoformat()}]
        doc = self.board()
        kinds = [h["kind"] for h in self.task(doc, "p1-t5-builders")["holds"]]
        self.assertEqual(kinds, ["you", "loop", "stale"], "you, loop, stale, then the others")
        self.assertEqual(self.task(doc, "p1-t5-builders")["holds"][1]["agents"], ["parcels", "pipeworks"])
        self.assertEqual(self.task(doc, "p1-t5-builders")["holds"][2]["agent"], "parcels")
        self.assertEqual([h["kind"] for h in self.task(doc, "p1-t8-builders")["holds"]], ["loop", "stale", "blocked"])
        self.assertNotIn("stale", [h["kind"] for h in self.task(doc, "p1-t7-builders")["holds"]], "pipeworks is not stale")

    def test_the_summary_counts_tasks_by_their_first_hold(self):
        doc = self.board()
        self.assertEqual(doc["phase"], {"index": 2, "of": 4})
        self.assertEqual(doc["summary"], {"tasks": 9, "you": 2, "stuck": 0, "stale": 0, "loop": 0, "stale_agents": [],
                                          "loop_agents": [], "others": 3, "moving": 2, "broken": 1})   # v16.6: stuck split

    def test_the_goal_awaiting_sign_off_is_waiting_on_the_owner(self):
        self.edit("vault/Board/Goals/p1-clock2.md", "state: working", "state: ready for review")
        self.write("correspondence/amelia/2026-10-29-vault-p1-clock2-ready-for-sign-off.md",
                   "**From:** vault\n**To:** amelia\n**Subject:** S\n**Asking for:** a decision: sign it off\n\nBody.\n")
        doc = self.board()
        self.assertEqual(doc["goal"]["state"], "ready for review")
        self.assertEqual(doc["goal"]["signoff"], {"mail_id": "2026-10-29-vault-p1-clock2-ready-for-sign-off"})
        self.assertEqual(doc["goal"]["first_hold"]["source"], "signoff")
        self.assertEqual(doc["summary"]["you"], 3)
        self.edit("vault/Board/Goals/p1-clock2.md", "state: ready for review", "state: working")
        self.assertIsNone(self.board()["goal"]["signoff"])


class Roadmap(Board):
    def test_accomplished_then_now_then_planned_along_after(self):
        goals = self.roadmap()["goals"]
        self.assertEqual([(g["id"], g["place"]) for g in goals], [
            ("p1-clock1", "accomplished"), ("p1-clock2", "current"), ("p1-clock3", "planned"), ("p1-ledger1", "planned")])
        self.assertEqual((goals[0]["accomplished"], goals[1]["started"]), ("2026-09-28", "2026-10-05"))
        self.assertEqual((goals[2]["target"], goals[3]["target"], goals[3]["after"]), ("2026-12", "later", ["p1-clock3"]))

    def test_after_decides_before_target(self):
        # a planned goal waiting on another comes after it, whatever its target says
        self.edit("vault/Board/Goals/p1-ledger1.md", "target: later", "target: 2026-11")
        self.assertEqual([g["id"] for g in self.roadmap()["goals"]][2:], ["p1-clock3", "p1-ledger1"])

    def test_the_current_card_matches_the_board(self):
        board, road = self.board(), self.roadmap()
        card = next(g for g in road["goals"] if g["place"] == "current")
        for key in ("progress", "first_hold", "signoff", "broken"):
            self.assertEqual(card[key], board["goal"][key], key)

    def test_spec_coverage_for_the_pages_a_goal_s_tasks_build(self):
        g2 = next(g for g in self.roadmap()["goals"] if g["id"] == "p1-clock2")
        self.assertEqual(g2["coverage"], [
            {"page": "The Tick Clock", "planned": 0, "built": 3, "pending": 1, "found": True},
            {"page": "The Ledger", "planned": 3, "built": 0, "pending": 0, "found": True}])

    def test_coverage_counts_the_goal_s_own_spec_pages_too(self):
        # a planned goal has no tasks yet; its spec: property names the pages it is aiming at
        goals = {g["id"]: g for g in self.roadmap()["goals"]}
        self.assertEqual([c["page"] for c in goals["p1-clock3"]["coverage"]], ["The Ledger"])
        self.assertEqual(goals["p1-ledger1"]["coverage"], [], "no spec: and no tasks: nothing to count")
        self.edit("vault/Board/Goals/p1-ledger1.md", "target: later", 'target: later\nspec: ["[[Gone Page]]"]')
        gone = {g["id"]: g for g in self.roadmap()["goals"]}["p1-ledger1"]["coverage"]
        self.assertEqual(gone, [{"page": "Gone Page", "planned": 0, "built": 0, "pending": 0, "found": False}])

    def test_a_goal_s_phase_rides_on_its_card_and_numbers_the_board(self):
        # v14.2, K2: phase: is optional; a goal without it has none, and the board counts as before
        goals = {g["id"]: g for g in self.roadmap()["goals"]}
        self.assertEqual([goals[g]["phase"] for g in ("p1-clock1", "p1-clock2", "p1-clock3", "p1-ledger1")], [None] * 4)
        self.assertEqual(self.board()["phase"], {"index": 2, "of": 4})
        for gid, phase in (("p1-clock1", "0"), ("p1-clock2", "1"), ("p1-clock3", "2"), ("p1-ledger1", "3")):
            self.edit("vault/Board/Goals/%s.md" % gid, "tags: [goal]", "phase: %s\ntags: [goal]" % phase)
        goals = {g["id"]: g for g in self.roadmap()["goals"]}
        self.assertEqual([goals[g]["phase"] for g in ("p1-clock1", "p1-clock2", "p1-clock3", "p1-ledger1")], ["0", "1", "2", "3"])
        self.assertEqual(self.board()["phase"], {"index": "1", "of": "3"}, "the goal's phase, of the highest phase")
        self.assertEqual(self.board()["goal"]["phase"], "1")

    def test_each_goal_counts_its_requirements_in_total_and_still_left(self):
        # v15, K7: the Roadmap's estimate prices a goal's requirements: its tasks' and its own; a working goal's left
        goals = {g["id"]: g for g in self.roadmap()["goals"]}
        for gid, g in goals.items():
            with self.subTest(goal=gid):
                self.assertIn("req_total", g)
                self.assertIn("req_left", g)
                if g["req_total"] is not None:
                    self.assertLessEqual(g["req_left"], g["req_total"])
        self.assertIsNone(goals["p1-ledger1"]["req_total"], "no tasks yet: not broken down yet (the brief: a goal with no tasks)")
        self.assertEqual(goals["p1-clock1"]["req_left"], 0, "accomplished")
        self.assertGreater(goals["p1-clock2"]["req_left"], 0)

    def test_the_upgrades_from_the_decision_notes(self):
        ups = self.roadmap()["upgrades"]
        self.assertEqual([(u["d"], u["short"], u["kind"]) for u in ups], [("2026-10-29", "v10", "other")])

    def test_the_badges_read_health_s_source_the_old_page_too_when_named(self):
        # W5: "version badges ... from Health's source": the Decisions/ notes and, while a factory moves its vault, the page
        # vault.decision_log names
        import copy
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.decision_log = "Old Log.md"
        factory_site.use(site)
        self.write("vault/Old Log.md", "## 2026-09-28\n- factory: v1 | Rebuild | kind: mail\n")
        self.assertEqual([u["short"] for u in self.roadmap()["upgrades"]], ["v10", "v1"])

    def test_accomplished_with_no_date_goes_last_among_them(self):
        self.edit("vault/Board/Goals/p1-clock3.md", "state: planned", "state: accomplished")
        goals = self.roadmap()["goals"]
        self.assertEqual([(g["id"], g["accomplished"]) for g in goals[:2]], [("p1-clock1", "2026-09-28"), ("p1-clock3", None)])


class Sources(Board):
    def test_a_missing_folder_is_named_and_the_rest_still_serves(self):
        shutil.rmtree(self.P("vault", "Conformance"))
        doc = self.board()
        self.assertEqual(doc["sources"]["board"]["missing"], ["Conformance"])
        self.assertEqual(len(doc["tasks"]), 9)
        self.assertIsNone(self.task(doc, "p1-t4-builders")["requirements"][0]["result"])

    def test_no_vault_answers_503(self):
        shutil.rmtree(self.vault)
        self.assertEqual(self.source().board_doc(), (503, {"error": "no vault folder"}))

    def test_each_malformed_note_is_named_never_fatal(self):
        bad = {
            "vault/Board/Tasks/p1-t11-builders.md": "---\ntype: task\nid: p1-t11-builders\ngoal: \"[[p1-clock2]]\"\nrank: 1\nstate: underway\n---\n\n# p1-t11-builders · X\n",
            "vault/Board/Tasks/p1-t12-builders.md": "no front matter\n",
            "vault/Board/Tasks/p1-t13-builders.md": "---\ntype: task\nid: p1-t13-builders\ngoal: \"[[p1-nowhere1]]\"\nrank: 1\nstate: open\n---\n\n# p1-t13-builders · X\n",
            "vault/Board/Tasks/Not An Id.md": "---\ntype: task\n---\n",
            "vault/Board/Tasks/p1-t14-builders.md": "---\ntype: task\nid: p1-t14-builders\ngoal: \"[[p1-clock2]]\"\nrank: high\nstate: open\n---\n\n# p1-t14-builders · X\n",
            "vault/Board/Goals/p1-clock9.md": "---\ntype: goal\nid: p1-clock9\nstate: planned\n---\n\nno heading\n",
            "vault/Board/Goals/p1-clock8.md": "---\ntype: goal\nid: p1-clock8\nstate: planned\naccomplished: 28 Sept\n---\n\n# p1-clock8 · X\n",
            "vault/Conformance/p1-t7-builders.md": "---\ntype: conformance\ntask: \"[[p1-t7-builders]]\"\n---\n\n| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n| t7-r1 | t | green | x |\n",
            "vault/Specs/Broken.md": "# Broken\n\n## A\nstate:: finished ^broken-a\n",
        }
        for rel, text in bad.items():
            self.write(rel, text)
        doc = self.board()
        named = {p["note"]: p["why"] for p in doc["sources"]["board"]["named"]}
        for rel in bad:
            self.assertIn(rel[len("vault/"):], named, rel)
        self.assertEqual(named["Board/Tasks/p1-t13-builders.md"], "its goal is not on the board")
        self.assertEqual(doc["sources"]["board"]["malformed"], len(bad))
        self.assertEqual(len(doc["tasks"]), 9, "the good notes still serve")
        for why in named.values():
            self.assertNotIn("\n", why)

    def test_a_second_current_phase_and_an_after_loop_are_named(self):
        self.edit("vault/Board/Goals/p1-clock3.md", "state: planned", "state: working")
        self.edit("vault/Board/Goals/p1-ledger1.md", 'after: ["[[p1-clock3]]"]', 'after: ["[[p1-ledger2]]"]')
        self.write("vault/Board/Goals/p1-ledger2.md", "---\ntype: goal\nid: p1-ledger2\nafter: [\"[[p1-ledger1]]\"]\n"
                   "state: planned\n---\n\n# p1-ledger2 · X\n")
        doc = self.board()
        named = {p["note"]: p["why"] for p in doc["sources"]["board"]["named"]}
        self.assertIn("phases run one at a time", named["Board/Goals/p1-clock3.md"])
        self.assertEqual(named["Board/Goals/p1-ledger1.md"], "after: runs in a loop")
        self.assertEqual(doc["goal"]["id"], "p1-clock2", "the one that started first stays current")


class Review(Board):
    """The review of #2 (claude_code_dev for the owner, 2026-10-30), items 1, 3, 4 and 8."""

    def test_1_ordering_is_linear_in_the_goals_and_their_after_lists(self):
        import time as _time
        chain = {}
        for i in range(4000):       # a plain chain, targets reversed so a scan from the front finds one ready goal a pass
            gid = "p1-chain%d" % i
            chain[gid] = {"id": gid, "state": "planned", "target": "2027-%02d" % (12 - i % 12), "accomplished": None,
                          "started": None, "after": ["p1-chain%d" % (i - 1)] if i else []}
        t0 = _time.perf_counter()
        _, _, planned = bs.order_goals(chain, bs.Problems())
        self.assertLess(_time.perf_counter() - t0, 0.5, "4,000 goals in a chain")
        self.assertEqual([g["id"] for g in planned[:3]], ["p1-chain0", "p1-chain1", "p1-chain2"])
        wide = {}
        for i in range(600):
            gid = "wide-g%d" % i
            wide[gid] = {"id": gid, "state": "planned", "target": None, "accomplished": None, "started": None,
                         "after": ["p1-nowhere%d" % j for j in range(bs.MAX_AFTER)]}
        t0 = _time.perf_counter()
        bs.order_goals(wide, bs.Problems())
        self.assertLess(_time.perf_counter() - t0, 0.5, "600 goals, each after the most unknown goals a note may name")

    def test_1_a_goal_naming_too_many_phases_before_it_is_named_not_read(self):
        many = ", ".join('"[[p1-nowhere%d]]"' % j for j in range(bs.MAX_AFTER + 1))
        self.edit("vault/Board/Goals/p1-ledger1.md", 'after: ["[[p1-clock3]]"]', "after: [%s]" % many)
        doc = self.roadmap()
        self.assertNotIn("p1-ledger1", [g["id"] for g in doc["goals"]])
        named = {p["note"]: p["why"] for p in doc["sources"]["board"]["named"]}
        self.assertEqual(named["Board/Goals/p1-ledger1.md"], "after: names more than %d phases" % bs.MAX_AFTER)

    def test_1_the_poll_never_builds_the_board(self):
        import time as _time
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        src = self.source()
        built = []
        real = src.build

        def slow():
            built.append(1)
            _time.sleep(1.5)
            return real()
        src.build = slow
        app = t.app(clock=self.clock, board=src)
        t0 = _time.perf_counter()
        app.poll_once()
        self.assertLess(_time.perf_counter() - t0, 1.0, "the poll thread does not wait on the vault")
        self.assertEqual(built, [])
        self.assertTrue(callable(app.board_loop), "the board is rebuilt on its own thread")

    def test_3_a_linked_folder_is_not_followed_out_of_the_vault(self):
        outside = os.path.join(self.root, "elsewhere")
        shutil.move(self.P("vault", "Board"), outside)
        os.symlink(outside, self.P("vault", "Board"))
        doc = self.board()
        self.assertEqual(doc["sources"]["board"]["goals"], 0)
        named = {p["note"]: p["why"] for p in doc["sources"]["board"]["named"]}
        self.assertEqual(named["Board/Goals"], "a link out of the vault, not read")
        self.assertIn("Board/Goals", doc["sources"]["board"]["missing"])

    def test_4_a_fifo_in_the_queue_never_blocks(self):
        import threading
        fifo = self.P("correspondence", "runs", "2026-10-29-parcels-t5-blocker.md")
        os.mkfifo(fifo)
        out = {}
        th = threading.Thread(target=lambda: out.update(doc=self.source().run_doc("2026-10-29-parcels-t5-blocker")),
                              daemon=True)
        th.start()
        th.join(5)
        self.assertFalse(th.is_alive(), "GET /api/runs/<id> on a FIFO hung")
        self.assertEqual(out["doc"], (404, {"error": "no such run request waiting"}))
        import fleetruns
        th = threading.Thread(target=lambda: out.update(parse=self._parse(fleetruns, fifo)), daemon=True)
        th.start()
        th.join(5)
        self.assertFalse(th.is_alive(), "fleetruns.parse on a FIFO hung")
        self.assertEqual(out["parse"], "Invalid")

    def _parse(self, fleetruns, path):
        try:
            fleetruns.parse(self.config, path)
            return "parsed"
        except fleetruns.Invalid:
            return "Invalid"

    def test_8_the_summary_counts_the_current_phase_and_older_breaks_are_listed(self):
        self.edit("vault/Conformance/p1-t1-builders.md", "| passing |", "| failing |")
        doc = self.board()
        self.assertEqual(doc["summary"]["broken"], 1, "t2-r1 only: the phase on screen")
        self.assertEqual(doc["broken_elsewhere"], [{"task": "p1-t1-builders", "goal": "p1-clock1", "requirements": ["t1-r1"]}])


class GapNotes(Board):
    """The question notes the design tests write (no tests of its own)."""

    def gap(self, goal, title, found, kind, backfilled=False, day=None, settled=False):
        self.write("vault/Questions/%s/%s.md" % (goal, title),
                   "---\ntype: question\nfound: %s\nkind: %s\n%stags: [question]\n---\n\n# %s\n\nWhat it needs.\n%s"
                   % (found, kind, "backfilled: true\n" if backfilled else "", title,
                      "\nsettled:: [[D-0002 Ticks Are UTC]]\n" if settled else ""))
        if day:
            t = datetime.datetime.fromisoformat(day + "T12:00:00").replace(tzinfo=TZ).timestamp()
            os.utime(self.P("vault", "Questions", goal, title + ".md"), (t, t))

    def card(self, gid):
        return {g["id"]: g for g in self.roadmap()["goals"]}[gid]


class DesignGaps(GapNotes):
    """v17.1 (K1): a goal's design gaps, from its Questions/<goal>/ notes (found:, kind:, backfilled:) and the hand-written
    items of its review's ## Misses: the Roadmap card's counts, per requirement, kinds largest first, frozen at
    accomplished. The sample vault is no repository: a note's time is its file's (os.utime sets it)."""

    def test_no_question_notes_count_nothing(self):
        d = self.card("p1-clock2")["design"]
        self.assertEqual((d["build"], d["review"], d["kinds"], d["by_hand"], d["backfilled"]), (0, 0, [], 0, 0))

    def test_counts_by_found_and_kind_largest_first_per_requirement(self):
        for i, kind in enumerate(["silent", "silent", "interface", "silent", "interface", "ruling"]):
            self.gap("p1-clock2", "Build gap %d" % i, "build", kind)
        self.gap("p1-clock2", "Review gap", "review", "contradiction")
        self.gap("p1-clock2", "Unfiled", "", "")                 # no found: counts nowhere (the check names it)
        g = self.card("p1-clock2")
        d = g["design"]
        self.assertEqual((d["build"], d["review"]), (6, 1))
        self.assertEqual(d["kinds"], [["silent", 3], ["interface", 2], ["ruling", 1]])
        self.assertEqual(d["review_kinds"], [["contradiction", 1]])
        self.assertEqual(d["per_req"], round(6 / g["req_total"], 2), "per requirement: the goal's requirement count")
        self.assertFalse(d["frozen"])

    def test_hand_written_misses_stay_and_are_counted(self):
        self.gap("p1-clock2", "Filed gap", "build", "silent")
        self.write("vault/Design/p1-clock2 readiness review.md",
                   "# Review\n\n## Misses\n\n- [[Filed gap]] · silent\n- the ledger's zone, found on 10-12\n"
                   "- a test pinning more than its requirement\n\n## Rulings\n\n- not a miss\n")
        d = self.card("p1-clock2")["design"]
        self.assertEqual((d["build"], d["by_hand"]), (3, 2), "two hand-written items, the filed note once")
        self.assertIn(["by hand", 2], d["kinds"])

    def test_no_requirements_yet_no_per_requirement(self):
        self.gap("p1-ledger1", "Early gap", "review", "silent")
        d = self.card("p1-ledger1")["design"]
        self.assertEqual((d["review"], d["per_req"]), (1, None), "p1-ledger1 has no tasks yet: not broken down")

    def test_frozen_at_accomplished_backfilled_marked(self):
        self.gap("p1-clock1", "In time", "build", "silent", day="2026-09-20")
        self.gap("p1-clock1", "On the day", "build", "interface", day="2026-09-28")
        self.gap("p1-clock1", "After it ended", "build", "silent", day="2026-10-20")
        self.gap("p1-clock1", "Backfilled", "build", "ruling", backfilled=True, day="2026-11-15")
        g = self.card("p1-clock1")
        d = g["design"]
        self.assertTrue(d["frozen"])
        self.assertEqual((d["build"], d["backfilled"], d["late"]), (3, 1, 1),
                         "filed after accomplished: left out, unless backfilled (filed after the fact, marked)")
        self.assertEqual(d["per_req"], round(3 / g["req_total"], 2))

    def test_a_settled_gap_still_counts(self):
        self.gap("p1-clock2", "Settled one", "build", "silent", settled=True)
        self.assertEqual(self.card("p1-clock2")["design"]["build"], 1)

    def test_the_card_carries_counts_never_titles_or_bodies(self):
        self.gap("p1-clock2", "A private sounding title", "build", "silent")
        raw = json.dumps(self.roadmap())
        self.assertNotIn("A private sounding title", raw)
        self.assertNotIn("What it needs", raw)


class DesignScreen(GapNotes):
    """v17.2 (K3): the Design screen's document, GET /api/design, from the same pass as the Roadmap's goals: the
    headline, a row per goal in phase order with its catch rate, the kinds per phase and the ones that keep getting
    through, the current goal's open questions, and the next goal by after:. Counts, titles and paths: never a body."""

    def design(self):
        code, doc = self.source().design_doc()
        self.assertEqual(code, 200, doc)
        return doc

    def setUp(self):
        super().setUp()
        for i, kind in enumerate(["silent", "silent", "interface"]):
            self.gap("p1-clock1", "Old build gap %d" % i, "build", kind, day="2026-09-10")
        self.gap("p1-clock1", "Old review gap", "review", "silent", day="2026-08-30")
        self.gap("p1-clock2", "New build gap", "build", "silent")
        self.gap("p1-clock2", "New review gap A", "review", "silent")
        self.gap("p1-clock2", "New review gap B", "review", "interface")

    def test_the_headline_current_against_the_last_finished(self):
        h = self.design()["headline"]
        g1 = self.card("p1-clock1")["design"]["per_req"]
        g2 = self.card("p1-clock2")["design"]["per_req"]
        self.assertEqual((h["current"]["goal"], h["current"]["per_req"]), ("p1-clock2", g2))
        self.assertEqual((h["last"]["goal"], h["last"]["per_req"]), ("p1-clock1", g1))
        self.assertEqual(h["text"], "p1-clock2: %.2f gaps found in build per requirement so far \u00b7 p1-clock1 ended at %.2f"
                         % (g2, g1))

    def test_a_row_per_goal_in_phase_order_with_the_catch_rate(self):
        rows = {r["goal"]: r for r in self.design()["phases"]}
        self.assertEqual([r["goal"] for r in self.design()["phases"]], ["p1-clock1", "p1-clock2", "p1-clock3", "p1-ledger1"])
        self.assertEqual((rows["p1-clock1"]["build"], rows["p1-clock1"]["review"]), (3, 1))
        self.assertEqual(rows["p1-clock1"]["catch_rate"], 0.25, "review / (review + build)")
        self.assertEqual(rows["p1-clock2"]["catch_rate"], round(2 / 3, 2))
        self.assertIsNone(rows["p1-ledger1"]["catch_rate"], "no gap either way: no rate")
        self.assertTrue(rows["p1-clock1"]["frozen"])
        self.assertIsNone(rows["p1-clock2"]["gap_hunt"], "no review written")
        self.write("vault/Design/p1-clock2 readiness review.md", "# Review\n\n## Gap hunt\n\nSteps 1 to 8.\n")
        self.assertTrue({r["goal"]: r for r in self.design()["phases"]}["p1-clock2"]["gap_hunt"])

    def test_kinds_per_phase_and_the_ones_that_keep_getting_through(self):
        k = self.design()["kinds"]
        self.assertEqual(k["order"], ["silent", "contradiction", "interface", "untestable", "prerequisite", "ruling", "other"])
        g1 = next(p for p in k["phases"] if p["goal"] == "p1-clock1")
        self.assertEqual((g1["build"]["silent"], g1["review"]["silent"], g1["build"]["interface"]), (2, 1, 1))
        self.assertEqual(k["through"], [], "silent got through in p1-clock1 only: p1-clock2 caught more than it missed")
        self.gap("p1-clock2", "New build gap 2", "build", "silent")
        self.gap("p1-clock2", "New build gap 3", "build", "silent")
        self.assertEqual(self.design()["kinds"]["through"], ["silent"], "build above review in two phases")

    def test_the_open_questions_of_the_current_goal_settled_ones_left_out(self):
        self.gap("p1-clock2", "Settled one", "build", "silent", settled=True)
        self.write("vault/Questions/p1-clock2/Parks a task.md",
                   "---\ntype: question\nfound: build\nkind: prerequisite\ntags: [question]\n---\n\n# Parks a task\n\n"
                   "Waits on the owner's key; [[p1-t5-builders]] is held on it. BODY-CANARY\n")
        open_ = {q["title"]: q for q in self.design()["open"]}
        self.assertNotIn("Settled one", open_)
        self.assertEqual(sorted(open_), ["New build gap", "New review gap A", "New review gap B", "Parks a task"])
        q = open_["Parks a task"]
        self.assertEqual((q["kind"], q["found"], q["tasks"], q["rel"]),
                         ("prerequisite", "build", ["p1-t5-builders"], "Questions/p1-clock2/Parks a task.md"))
        self.assertIsInstance(q["age_days"], int)

    def test_the_next_goal_by_after(self):
        self.gap("p1-clock3", "Found early", "review", "untestable")
        self.write("vault/Design/p1-clock3 readiness review.md",
                   "# Review\n\n- [x] [[The Ledger#^x]] ready\n- [ ] [[The Ledger#^y]] open\n\n## Gap hunt\n\nAll nine.\n")
        self.edit("vault/Board/Goals/p1-clock3.md", "## Requirements", "setup::\n  - crontab: the nightly balance \u00b7 store\n\n## Requirements")
        n = self.design()["next"]
        self.assertEqual(n["goal"], "p1-clock3")
        self.assertEqual(n["review"], {"exists": True, "open_items": 1, "reviewed": None})
        self.assertTrue(n["gap_hunt"])
        self.assertEqual(n["kinds"], [["untestable", 1]])
        self.assertEqual(n["owner_items"], [{"part": "crontab", "what": "the nightly balance"}], "its setup:: items, the owner's")

    def test_backfilled_rows_marked_and_no_body(self):
        self.gap("p1-clock1", "Backfilled gap", "build", "ruling", backfilled=True, day="2026-11-15")
        doc = self.design()
        self.assertEqual(next(r for r in doc["phases"] if r["goal"] == "p1-clock1")["backfilled"], 1)
        self.write("vault/Questions/p1-clock2/Canary.md", "---\ntype: question\nfound: build\nkind: other\n---\n\nBODY-CANARY\n")
        self.assertNotIn("BODY-CANARY", json.dumps(self.design()))
        self.assertNotIn("What it needs", json.dumps(self.design()))


class Queue(Board):
    def test_the_waiting_requests_as_the_console_reads_them(self):
        q = self.board()["queue"]
        self.assertEqual(q, [{"id": "2026-10-28-parcels-t5-load-test", "task": "p1-t5-builders", "wo": None,
                              "from": "parcels", "purpose": "run the ledger's load test, which needs root",
                              "user": "root", "root": True, "date": "2026-10-28", "output": "p1-t5-builders-load.txt",
                              "notify": "inspector", "owner_test": True,
                              "batch": "p1-clock2-close", "t": 1793192400.0}])     # v17.11 (K7): its batch and filed time

    def test_odd_characters_are_written_out_as_the_console_does(self):
        self.edit("correspondence/runs/2026-10-28-parcels-t5-load-test.md",
                  "purpose: run the ledger's load test", "purpose: run the ledger’s load‮test")
        purpose = self.board()["queue"][0]["purpose"]
        self.assertIn("<U+2019 RIGHT SINGLE QUOTATION MARK>", purpose)
        self.assertIn("<U+202E RIGHT-TO-LEFT OVERRIDE>", purpose)
        self.assertNotIn("‮", json.dumps(self.board(), ensure_ascii=False))

    def test_a_request_the_console_refuses_is_named_not_served(self):
        self.write("correspondence/runs/2026-10-29-parcels-t5-again.md", "---\ntask: p1-t5-builders\n---\n")
        doc = self.board()
        self.assertEqual([r["id"] for r in doc["queue"]], ["2026-10-28-parcels-t5-load-test"])
        named = {p["note"]: p["why"] for p in doc["sources"]["board"]["named"]}
        self.assertEqual(named["runs/2026-10-29-parcels-t5-again.md"], "not a run request the console will run")

    def test_handled_requests_of_the_last_week_with_their_verdicts(self):
        doc = self.board()
        self.assertEqual(doc["handled"], [{"id": "2026-10-27-pipeworks-t2-reindex", "task": "p1-t2-builders",
                                           "from": "pipeworks", "date": "2026-10-27", "verdict": "ran, exit 0",
                                           "t": 1793109600.0}])                # v17.11 (K7): the verdict's time
        self.clock.t = NOON + 8 * 86400
        self.assertEqual(self.board()["handled"], [])

    def test_no_settings_no_queue(self):
        doc = self.board(queue=False)
        self.assertEqual((doc["queue"], doc["sources"]["board"]["queue"]), ([], "off"))


class RunText(Board):
    """W4: GET /api/runs/<id>, a waiting request as `factory run <id>` shows it, for the run-queue panel."""
    RID = "2026-10-28-parcels-t5-load-test"

    def run_doc(self, rid):
        return self.source().run_doc(rid)

    def test_a_waiting_request_s_text_fingerprint_and_names(self):
        import fleetruns
        self.edit("correspondence/runs/%s.md" % self.RID, "echo load test", "sudo echo load\u202etest")
        code, doc = self.run_doc(self.RID)
        self.assertEqual(code, 200, doc)
        with open(self.P("correspondence", "runs", self.RID + ".md"), "rb") as h:
            raw = h.read()
        self.assertEqual(doc["text"], raw.decode("utf-8"), "the file verbatim; the page writes it out")
        self.assertEqual(doc["fingerprint"], fleetruns.fingerprint(raw), "the fingerprint factory run prints")
        self.assertEqual(doc["names"], {"202E": "RIGHT-TO-LEFT OVERRIDE"})
        self.assertEqual(doc["odd"], 1)
        self.assertEqual((doc["id"], doc["user"], doc["root"], doc["sudo"]), (self.RID, "root", True, True))
        self.assertEqual(doc["commands"], {"run": "factory run %s" % self.RID, "deny": 'factory deny %s "<reason>"' % self.RID})

    def test_only_a_waiting_request_the_console_would_run(self):
        self.write("correspondence/runs/2026-10-29-parcels-t5-again.md", "---\ntask: p1-t5-builders\n---\n")
        for rid in ("2026-10-29-parcels-t5-again", "2026-10-27-pipeworks-t2-reindex", "no-such-request",
                    "../vault/Board/Tasks/p1-t5-builders", "a/b", ".hidden", "", "x\x00y"):
            with self.subTest(rid=rid):
                self.assertEqual(self.run_doc(rid), (404, {"error": "no such run request waiting"}))

    def test_no_settings_no_requests(self):
        src = bs.BoardSource(self.vault, TZ, crew=CREW, clock=self.clock, cache_seconds=0)
        self.assertEqual(src.run_doc(self.RID), (404, {"error": "no such run request waiting"}))

    def test_served_through_the_collector(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        h = Http(t.app(clock=self.clock, board=self.source()))
        self.addCleanup(h.close)
        self.assertEqual(h.request("GET", "/api/runs/" + self.RID, auth=False)[0], 401)
        st, doc = h.get_json("/api/runs/" + self.RID)
        self.assertEqual((st, doc["id"]), (200, self.RID))
        self.assertEqual(h.get_json("/api/runs/nope")[0], 404)
        self.assertEqual(h.request("GET", "/api/runs/..%2fvault")[0], 400)
        off = Http(t.app(clock=self.clock))
        self.addCleanup(off.close)
        self.assertEqual(off.get_json("/api/runs/" + self.RID), (503, {"error": "the board is off"}))


class Visible(unittest.TestCase):
    """W4: one set of cases for the run console's visible() and the page's port (tests/board.test.js reads it too)."""

    def test_the_console_and_the_collector_agree_on_every_case(self):
        import fleetruns
        with open(os.path.join(_samples.REPO, "tests", "visible-cases.json")) as h:
            cases = json.load(h)["cases"]
        self.assertGreaterEqual(len(cases), 10)
        for c in cases:
            with self.subTest(why=c["why"]):
                self.assertEqual(list(fleetruns.visible(c["text"])), [c["shown"], c["odd"]])
                self.assertEqual(bs.char_names(c["text"]), c["names"])


class Week(Board):
    def test_a_daily_count_per_goal_and_the_week_s_change(self):
        store = history_store.HistoryStore(":memory:", lambda t: str(t), clock=self.clock)
        self.addCleanup(store.close)
        store.record_goal_counts("2026-10-22", {"p1-clock2": (1, 9)})
        store.record_goal_counts("2026-10-25", {"p1-clock2": (1, 8)})
        doc = self.board(store=store)
        self.assertAlmostEqual(doc["goal"]["week"], 2 / 9 - 1 / 9)
        self.assertEqual(store.goal_counts_on("2026-10-30"), {"p1-clock1": (1, 1), "p1-clock2": (2, 9)})
        self.assertEqual(store.goal_counts_on("2026-10-23"), {"p1-clock2": (1, 9)})

    def test_no_count_a_week_ago_is_no_figure(self):
        store = history_store.HistoryStore(":memory:", lambda t: str(t), clock=self.clock)
        self.addCleanup(store.close)
        self.assertIsNone(self.board(store=store)["goal"]["week"])
        self.assertIsNone(self.board()["goal"]["week"])


class Served(Board):
    def test_both_endpoints_need_the_login_and_answer(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        src = self.source()
        app = t.app(clock=self.clock, board=src)
        h = Http(app)
        self.addCleanup(h.close)
        self.assertEqual(h.request("GET", "/api/board", auth=False)[0], 401)
        st, doc = h.get_json("/api/board")
        self.assertEqual((st, doc["goal"]["id"]), (200, "p1-clock2"))
        st, doc = h.get_json("/api/roadmap")
        self.assertEqual((st, len(doc["goals"])), (200, 4))
        self.assertNotIn("board", app.snapshot()["sources"], "the snapshot is unchanged")
        # v17.2 (K3): the Design screen's document, behind the same login
        self.assertEqual(h.request("GET", "/api/design", auth=False)[0], 401)
        st, doc = h.get_json("/api/design")
        self.assertEqual((st, sorted(doc)), (200, ["defaults", "headline", "kinds", "next", "now", "open", "phases", "sources"]))
        self.assertEqual([r["goal"] for r in doc["phases"]], ["p1-clock1", "p1-clock2", "p1-clock3", "p1-ledger1"])

    def test_off_answers_503(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        h = Http(t.app(clock=self.clock))
        self.addCleanup(h.close)
        self.assertEqual(h.get_json("/api/board"), (503, {"error": "the board is off"}))
        self.assertEqual(h.get_json("/api/roadmap"), (503, {"error": "the board is off"}))
        self.assertEqual(h.get_json("/api/design"), (503, {"error": "the board is off"}))


class Sample(unittest.TestCase):
    def test_the_saved_documents_are_what_the_source_builds(self):
        # the page's tests and tools/serve_sample.py read these; tools/board_sample.py --write remakes them
        import sys
        sys.path.insert(0, os.path.join(_samples.REPO, "tools"))
        import board_sample
        for name, doc in zip(board_sample.FILES, board_sample.build()):
            with open(os.path.join(SAMPLE, name)) as h:
                self.assertEqual(h.read(), board_sample.dump(doc), name + ": run tools/board_sample.py --write")


class DesignSample(unittest.TestCase):
    def test_the_design_sample_has_gaps_in_both_finished_and_current_phases(self):
        # v17.2 (K3): sample-design.json, built from the sample with invented question notes (board_sample.with_gaps)
        with open(os.path.join(SAMPLE, "sample-design.json")) as h:
            doc = json.load(h)
        rows = {r["goal"]: r for r in doc["phases"]}
        self.assertGreater(rows["p1-clock1"]["build"], 0)
        self.assertGreater(rows["p1-clock2"]["review"], 0)
        self.assertTrue(doc["open"])
        self.assertEqual(doc["next"]["goal"], "p1-clock3")


class SignoffSample(unittest.TestCase):
    def test_the_sample_has_a_phase_ready_for_review(self):
        # review of #2, item 7: the banner is in the samples and the tests
        with open(os.path.join(SAMPLE, "sample-board-signoff.json")) as h:
            doc = json.load(h)
        self.assertEqual(doc["goal"]["state"], "ready for review")
        self.assertEqual(doc["goal"]["signoff"], {"mail_id": "2026-10-29-vault-p1-clock2-ready-for-sign-off"})
        self.assertEqual([(r["id"], r["result"], r["commit"]) for r in doc["goal"]["requirements"]],
                         [("p1-clock2-r1", "passing", "0b1c2d3")])
        self.assertEqual({t["state"] for t in doc["tasks"]}, {"done"})


class LetterHolds(Board):
    """The owner, 18:42 (the review of #2): every hold on a letter says which letter it is: the subject written out as
    the console writes it, the wo-<n> when the name carries one, the sender and the date; a letter to the owner links to
    Mail. Letters to agents and design sessions have no page in Mail, so they carry the mailbox and name instead."""

    def letter(self, box, name, subject, ask="a reply: which one"):
        self.write("correspondence/%s/%s" % (box, name),
                   "**From:** pipeworks\n**To:** %s\n**Subject:** %s\n**Asking for:** %s\n\nBODY-CANARY\n" % (box, subject, ask))

    def test_two_letters_on_one_task_to_one_agent_are_two_boxes(self):
        wo = "wo7"
        self.letter("parcels", "2026-10-29-pipeworks-%s-second-question.md" % wo, "Which index the old tests read",
                    ask="a reply: which one\n**Task:** t9")
        holds = [h for h in self.task(self.board(), "p1-t9-builders")["holds"] if h["kind"] == "agent"]
        self.assertEqual(len(holds), 2)
        self.assertEqual({h["subject"] for h in holds}, {"The old tests that read the ledger", "Which index the old tests read"})
        self.assertEqual(sorted(h["wo"] for h in holds if h["wo"]), [7])
        self.assertEqual(len({(h["letter"], h["since"]) for h in holds}), 2)

    def test_a_subject_is_written_out_as_the_console_writes_it(self):
        self.letter("parcels", "2026-10-29-pipeworks-t9-odd-subject.md", "load\x1b]52\u202etest")
        subject = [h for h in self.task(self.board(), "p1-t9-builders")["holds"] if h["letter"].endswith("odd-subject")][0]["subject"]
        self.assertEqual(subject, "load<U+001B>]52<U+202E RIGHT-TO-LEFT OVERRIDE>test")

    def test_a_letter_with_no_subject_and_no_body_ever(self):
        self.letter("parcels", "2026-10-29-pipeworks-t9-no-subject.md", "")
        h = [h for h in self.task(self.board(), "p1-t9-builders")["holds"] if h["letter"].endswith("no-subject")][0]
        self.assertIsNone(h["subject"])
        self.assertNotIn("BODY-CANARY", json.dumps(self.board()))


class Privacy(Board):
    def test_no_body_or_command_block_is_served(self):
        # the owner, 18:42: a held letter's subject is served now (written out); never a body or an ask line
        blob = json.dumps([self.board(), self.roadmap()], ensure_ascii=False)
        for canary in ("An invented letter", "echo load test", "echo reindex",
                       "The clock emits one tick a second.\n", "bytes or rows", "rebuilds one index"):
            self.assertNotIn(canary, blob)

    def test_the_kit_s_own_folder_names(self):
        # the vault's folders are the kit's (factory_config.VAULT_FOLDERS), never a project's layout
        import factory_config
        for folder in (bs.GOALS, bs.TASKS, bs.SPECS, bs.CONFORMANCE, bs.DECISIONS):
            self.assertIn(folder.replace(os.sep, "/"), factory_config.VAULT_FOLDERS)


if __name__ == "__main__":
    unittest.main()


class RunNumbers(Board):
    """v16.5: the run-queue panel names each request by its number, read from <tools_dir>/fleet/run-numbers.jsonl. The
    monitor only reads the record: a request no owner-side reader has numbered yet has none here."""

    def numbered(self):
        import runnumbers
        path = runnumbers.path(self.config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(json.dumps({"n": 12, "id": "2026-10-27-pipeworks-t2-reindex", "seen": "x", "batch": "fix"}) + "\n")
            h.write(json.dumps({"n": 57, "id": "2026-10-28-parcels-t5-load-test", "seen": "x", "batch": "fix"}) + "\n")
        return path

    def test_waiting_and_handled_carry_their_numbers(self):
        self.numbered()
        doc = self.board()
        self.assertEqual(doc["queue"][0]["number"], 57)
        self.assertEqual(doc["handled"][0]["number"], 12)

    def test_the_request_s_commands_use_its_number(self):
        self.numbered()
        code, doc = self.source().run_doc("2026-10-28-parcels-t5-load-test")
        self.assertEqual((doc["number"], doc["commands"]["run"], doc["commands"]["deny"]),
                         (57, "factory run p1-t5-run57", 'factory deny p1-t5-run57 "<reason>"'))

    def test_the_monitor_never_writes_the_record(self):
        import runnumbers
        doc = self.board()
        self.assertNotIn("number", doc["queue"][0])
        self.assertFalse(os.path.exists(runnumbers.path(self.config)))
