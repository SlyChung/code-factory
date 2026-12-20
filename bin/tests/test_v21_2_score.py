#!/usr/bin/env python3
"""v21.2 (K1): which order goes next. Every work order that can be picked now has one total, worked out when read; the
highest is listed first, a lower pick is refused naming the higher, and a free extra place is kept for the highest
across the factory. board.score = false gives v21's order and refusals.

    python3 -m unittest discover -s bin/tests -p 'test_v21_2_score.py'
"""
import os
import sys
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks"))
import board  # noqa: E402
import score  # noqa: E402
import test_v21_several as V  # noqa: E402

NOW = V.NOW


def W(n):
    """An order's number, built: a concrete number is never written in the kit's folders (tests/test_agents.py)."""
    return "wo" + "-" + str(n)


def config(agents, **board_settings):
    b = {"score": True}
    b.update(board_settings)
    return types.SimpleNamespace(board=b, agents={s: {"type": t} for s, t in agents.items()})


class Board:
    """A record built in memory: each order its own task (its repository and rank on the task)."""

    def __init__(self):
        self.rec = board.Record()

    def o(self, oid, agent, status="open", after=(), links=(), repo=None, rank=5, **extra):
        task = "t-" + oid
        self.rec.tasks[task] = {"id": task, "front": {"component": repo or ("r-" + oid), "rank": rank}}
        self.rec.orders[oid] = dict({"id": oid, "task": task, "agent": agent, "status": status, "kind": "tests",
                                     "after": list(after), "links": list(links), "since": NOW}, **extra)
        return oid


def ten_cases():
    """The brief's ten ready orders, all builders', in the order of its table. The idle trades idle1..idle3 hold only
    held orders; busy has an order picked. Finishes (order 60) and starts-frees-five (order 50) tie at 15: the planner's rank
    puts order 60 first, though its number is higher."""
    b = Board()
    b.o(W(1), "builders", "done")
    b.o(W(5), "busy", "picked")
    b.o(W(11), "builders", after=[W(1)])                                  # continues, wakes idle1: 33
    b.o(W(111), "idle1", "held", after=[W(11)])
    b.o(W(12), "builders")                                                  # starts, wakes idle2, one more: 26
    b.o(W(121), "idle2", "held", after=[W(12)])
    b.o(W(122), "busy", "held", after=[W(12)])
    b.o(W(13), "builders")                                                  # starts, wakes idle3: 23
    b.o(W(131), "idle3", "held", after=[W(13)])
    b.o(W(14), "builders", after=[W(1)])                                  # continues, frees two: 16
    for n in (1, 2):
        b.o(W("14%d" % n), "busy", "held", after=[W(14)])
    b.o(W(60), "builders", after=[W(1)], rank=1)                          # finishes: 15
    b.o(W(50), "builders", rank=2)                                          # starts, frees five: 15
    for n in range(1, 6):
        b.o(W("50%d" % n), "busy", "held", after=[W(50)])
    b.o(W(17), "builders", after=[W(1)])                                  # continues, one now, one later: 14
    b.o(W(171), "busy", "held", after=[W(17)])
    b.o(W(172), "busy", "held", after=[W(171)])
    b.o(W(18), "builders")                                                  # starts, frees two: 6
    for n in (1, 2):
        b.o(W("18%d" % n), "busy", "held", after=[W(18)])
    b.o(W(19), "builders")                                                  # a single order: 5
    b.o(W(20), "builders")                                                  # starts, one now, one later: 4
    b.o(W(201), "busy", "held", after=[W(20)])
    b.o(W(202), "busy", "held", after=[W(201)])
    cfg = config({"builders": "trade", "busy": "trade", "idle1": "trade", "idle2": "trade", "idle3": "trade",
                  "inspector": "inspector"})
    return b.rec, cfg


TABLE = [(W(11), "continues", 20, 3, 0, 33), (W(12), "starts", 20, 6, 0, 26), (W(13), "starts", 20, 3, 0, 23),
         (W(14), "continues", 0, 6, 0, 16), (W(60), "finishes", 0, 0, 0, 15), (W(50), "starts", 0, 15, 0, 15),
         (W(17), "continues", 0, 3, 1, 14), (W(18), "starts", 0, 6, 0, 6), (W(19), "single", 0, 0, 0, 5),
         (W(20), "starts", 0, 3, 1, 4)]


class TheScore(unittest.TestCase):
    def test_the_owner_s_example(self):
        b = Board()
        b.o(W(1), "builders")                       # frees two at once
        b.o(W(11), "others", "held", after=[W(1)])
        b.o(W(12), "others", "held", after=[W(1)])
        b.o(W(2), "builders")                       # frees four a step later, each also needing order 3
        b.o(W(3), "others", "picked")
        for n in range(1, 5):
            b.o(W("2%d" % n), "others", "held", after=[W(2), W(3)])
        cfg = config({"builders": "trade", "others": "trade"})
        got = score.table(cfg, b.rec)
        self.assertEqual((got[W(1)]["total"], got[W(2)]["total"]), (6, 4))
        self.assertEqual([j["order"] for j in board.jobs(b.rec, "builders", config=cfg)][:2], [W(1), W(2)])

    def test_the_ten_cases(self):
        rec, cfg = ten_cases()
        got = score.table(cfg, rec)
        self.assertEqual(sorted(got), sorted(t[0] for t in TABLE), "the ten ready orders, and only they, are scored")
        for oid, kind, idle, now, later, total in TABLE:
            s = got[oid]
            self.assertEqual((s["kind"], s["idle"] * 20, s["now"] * 3, s["later"], s["total"]),
                             (kind, idle, now, later, total), oid)
        listed = [j["order"] for j in board.jobs(rec, "builders", config=cfg) if j["status"] == "open"]
        self.assertEqual(listed, [t[0] for t in TABLE], "in the table's order; the tie at 15 goes to the rank")

    def test_the_words(self):
        rec, cfg = ten_cases()
        got = score.table(cfg, rec)
        self.assertEqual(score.words(got[W(12)]), "score 26: idle agent 20, frees 6")
        self.assertEqual(score.words(got[W(17)]), "score 14: continues a chain 10, frees 3, frees later 1")
        self.assertEqual(score.words(got[W(19)]), "score 5: a single order 5")
        b = Board()
        b.o(W(1), "builders")
        b.o(W(2), "builders", "held", after=[W(1)], links=[{"kind": "question", "id": "q-1"}])
        self.assertEqual(score.words(score.table(config({"builders": "trade"}), b.rec)[W(1)]),
                         "score 0: starts a chain 0")
        line = [x for x in board.job_lines(rec, "builders", config=cfg) if W(12) + " " in x][0]
        self.assertIn("score 26: idle agent 20, frees 6", line)
        self.assertIn("score 26: idle agent 20, frees 6", board.show(rec, W(12), cfg))

    def test_two_idle_agents_woken_add_40_and_a_busy_or_able_agent_adds_nothing(self):
        b = Board()
        b.o(W(1), "builders")
        b.o(W(11), "idle1", "held", after=[W(1)])
        b.o(W(12), "idle2", "held", after=[W(1)])
        b.o(W(13), "working", "held", after=[W(1)])
        b.o(W(2), "working", "picked")
        b.o(W(14), "able", "held", after=[W(1)])
        b.o(W(3), "able")                          # it could pick order 3 now: not idle
        cfg = config({t: "trade" for t in ("builders", "idle1", "idle2", "working", "able")})
        s = score.table(cfg, b.rec)[W(1)]
        self.assertEqual((s["idle"], s["now"], s["total"]), (2, 4, 0 + 40 + 12))
        self.assertEqual(score.idle_agents(cfg, b.rec), ["idle1", "idle2"])

    def test_a_trade_with_a_denied_order_back_on_its_list_is_not_idle(self):
        """Review 1 of the v21.2 pull request (1): a denial back is work it can pick, though it is not scored."""
        b = Board()
        b.o(W(1), "builders")
        b.o(W(2), "masons", rulings=[{"verdict": "deny"}])
        b.o(W(3), "masons", "held", after=[W(1)])
        cfg = config({"builders": "trade", "masons": "trade"})
        self.assertEqual(score.idle_agents(cfg, b.rec), [])
        self.assertEqual(score.table(cfg, b.rec)[W(1)]["idle"], 0)

    def test_an_order_that_also_waits_on_a_question_counts_for_nothing_at_once_or_later(self):
        b = Board()
        b.o(W(1), "builders")
        b.o(W(11), "idle1", "held", after=[W(1)], links=[{"kind": "question", "id": "q-1"}])
        b.o(W(12), "idle1", "held", after=[W(11)])           # needs order 1 and order 11: a step later, but held on q-1
        b.o(W(13), "idle1", "held", after=[W(1)], links=[{"kind": "run", "id": "R-1"}])
        b.rec.questions["q-1"] = {"id": "q-1"}
        b.rec.runs["R-1"] = {"id": "R-1"}
        cfg = config({"builders": "trade", "idle1": "trade"})
        s = score.table(cfg, b.rec)[W(1)]
        self.assertEqual((s["idle"], s["now"], s["later"], s["kind"]), (0, 0, 0, "starts"))
        b.rec.questions["q-1"]["answer"] = "yes"
        b.rec.runs["R-1"]["result"] = "ran"
        b.rec._score_table = None
        s = score.table(cfg, b.rec)[W(1)]
        self.assertEqual((s["idle"], s["now"], s["later"]), (1, 2, 1), "answered: counted")

    def test_a_withdrawn_order_s_replacement_is_followed_and_the_withdrawn_one_waits_on_and_frees_nothing(self):
        b = Board()
        b.o(W(1), "builders")
        b.o(W(2), "builders", "withdrawn", after=[W(9)], replaced_by=W(1))
        b.o(W(9), "others", "picked")
        b.o(W(11), "others", "held", after=[W(2)])           # follows order 2's replacement, order 1
        cfg = config({"builders": "trade", "others": "trade"})
        got = score.table(cfg, b.rec)
        self.assertEqual((got[W(1)]["now"], got[W(1)]["kind"]), (1, "starts"))
        self.assertNotIn(W(2), got)
        self.assertEqual(got[W(1)]["total"], 3, "order 2's own wait on order 9 is nobody's to free")

    def test_every_ready_order_has_exactly_one_kind(self):
        rec, cfg = ten_cases()
        for oid, s in score.table(cfg, rec).items():
            self.assertIn(s["kind"], score.KINDS, oid)
            self.assertEqual(sum(1 for w, _ in s["parts"] if w in score.KIND_WORDS.values()), 1, oid)

    def test_the_same_board_read_twice_gives_the_same_order(self):
        rec, cfg = ten_cases()
        first = board.jobs(rec, "builders", config=cfg)
        rec2, _ = ten_cases()
        self.assertEqual(board.jobs(rec2, "builders", config=cfg), first)
        self.assertEqual(board.jobs(rec, "builders", config=cfg), first)

    def test_a_denied_order_back_is_not_scored_and_comes_first(self):
        rec, cfg = ten_cases()
        rec.orders[W(19)]["rulings"] = [{"verdict": "deny"}]
        self.assertNotIn(W(19), score.table(cfg, rec))
        self.assertEqual(board.jobs(rec, "builders", config=cfg)[0]["order"], W(19))

    def test_the_switch_off_gives_v21_s_job_list(self):
        rec, cfg = ten_cases()
        off = config({s: a["type"] for s, a in cfg.agents.items()}, score=False)
        self.assertEqual(board.jobs(rec, "builders", config=off), board.jobs(rec, "builders"))
        self.assertTrue(all(j["score"] is None for j in board.jobs(rec, "builders", config=off)))
        self.assertNotIn("score", "\n".join(board.job_lines(rec, "builders", config=off)))

    def test_a_long_chain_and_a_loop_are_worked_out(self):
        b = Board()
        b.o(W(1), "builders")
        prev = W(1)
        for n in range(2, 3000):
            prev = b.o("wo-%d" % n, "others", "held", after=[prev])
        b.o(W(5001), "others", "held", after=[W(5002)])
        b.o(W(5002), "others", "held", after=[W(5001), W(1)])
        cfg = config({"builders": "trade", "others": "trade"})
        s = score.table(cfg, b.rec)[W(1)]
        self.assertEqual((s["now"], s["later"]), (1, 1), "a loop is freed by no order")

    def test_two_thousand_orders_are_scored_inside_the_bound(self):
        """v21's bound for a job list and a pick's check on its 2,000-order test board is the dashboard's 3 seconds
        (monitor/tests/test_v21_dashboard.py); the score of a chained board that size takes a small part of it."""
        b = Board()
        for n in range(1, 2001):
            agent = "t%d" % (n % 8)
            after = ["wo-%d" % (n - 8)] if n > 8 and n % 3 else []
            b.o("wo-%d" % n, agent, "done" if n < 1500 and n % 5 else "open" if not after else "held", after=after)
        cfg = config({"t%d" % n: "trade" for n in range(8)})
        t0 = time.monotonic()
        for n in range(8):
            board.jobs(b.rec, "t%d" % n, config=cfg)
        jobs_took = time.monotonic() - t0
        b.rec._score_table = None
        t0 = time.monotonic()
        some = next(o["id"] for o in b.rec.orders.values() if o["status"] == "open")
        score.refusal(cfg, b.rec, b.rec.orders[some]["agent"], some)
        pick_took = time.monotonic() - t0
        self.assertLess(jobs_took, 1.0)
        self.assertLess(pick_took, 1.0)


class SettingsOf(unittest.TestCase):
    def test_defaults_and_a_value_of_the_wrong_kind_is_refused(self):
        import factory_config
        d = factory_config.DEFAULTS["board"]
        self.assertEqual({k: d[v] for k, v in score.SETTINGS.items()}, score.DEFAULTS)
        self.assertIs(d["score"], True)


class ThePick(V.Several):
    """Through `factory board pick`, in a factory with extra places and without. smiths picks; masons holds only an
    order held behind smiths's, so it is idle (builders has the toy board's order picked)."""

    def chain(self, repo, agent, after):
        oid = self.board.add_order(self.vault, self.tasks[repo], agent, NOW, who="planner", after=after)
        self.board.settle(self.vault, NOW)
        return oid

    def repo(self, name):
        tid = "%s-t1" % name
        r = self.run_board("add", "task", tid, "clock-g1", "a piece in %s" % name, "--component", name, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.tasks[name] = tid

    def test_a_pick_of_the_lower_order_is_refused_naming_the_higher_and_the_owner_s_is_not(self):
        low = self.order("alpha", "smiths")                        # a single order: 5
        high = self.order("beta", "smiths")                        # starts a chain, wakes idle masons: 23
        self.chain("gamma", "masons", [high])
        why = self.refused(low, "%s comes first, score 23: idle agent 20, frees 3; %s has score 5: a single order 5"
                           % (high, low), stem="smiths")
        self.assertEqual(why.count("\n"), 1, "one line")
        self.board.run(["pick", low], self.config(), "owner", NOW, out=lambda *a: None)
        self.assertEqual(self.status(low), "picked")

    def test_with_no_ceiling_the_pick_is_refused_too(self):
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        low = self.order("alpha", "smiths")
        high = self.order("beta", "smiths")
        self.chain("gamma", "masons", [high])
        self.refused(low, "%s comes first" % high, stem="smiths")
        self.picked(high, "smiths")

    def test_the_switch_off_gives_v21_s_refusals(self):
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[board]\nextra_places_max = 3\nscore = false\n")
        self.repo("epsilon")
        low = self.order("alpha", "smiths")
        high = self.order("beta", "smiths")
        self.chain("gamma", "masons", [high])
        self.picked(low, "smiths")
        code = self.order("delta", "smiths", kind="code")
        tests = self.order("epsilon", "smiths", kind="tests")
        self.give(2)
        self.refused(tests, "%s comes first: a code order whose tests are confirmed" % code, stem="smiths")
        self.refused(high, "%s comes first: a code order whose tests are confirmed" % code, stem="smiths")

    def test_a_free_extra_place_is_kept_for_the_highest_order_across_the_factory(self):
        self.repo("epsilon")
        self.give(1)
        mine = self.order("alpha", "smiths")
        self.picked(mine, "smiths")
        readers_first = self.order("beta", agent="readers")
        self.board.pick(self.vault, readers_first, "readers", NOW)
        readers_high = self.order("gamma", agent="readers")       # wakes masons: 23
        self.chain("delta", "masons", [readers_high])
        low = self.order("epsilon", "smiths")                      # 5
        why = self.refused(low, "the 1 free extra place is kept for %s (score 23: idle agent 20, frees 3, on readers's "
                                "list)" % readers_high, stem="smiths")
        self.assertEqual(why.count("\n"), 1)

    def test_a_bad_setting_is_refused_when_the_settings_load(self):
        import factory_config
        for bad in ("score = 1", "score_idle_agent = -1", "score_frees_now = 2.5", 'score_starts = "0"',
                    "inspector_rulings = 0"):
            self.write_config(V.Wd.CONFIG + "\n[board]\n" + bad + "\n")
            with self.assertRaises(factory_config.ConfigError, msg=bad):
                factory_config.load(self.toml)


if __name__ == "__main__":
    unittest.main()
