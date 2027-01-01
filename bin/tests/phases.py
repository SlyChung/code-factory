#!/usr/bin/env python3
"""v22.3: an invented shop's phases, for the tests of the two lists (bin/closing.py). Phase 5 holds the goal p5-shop1 with
two requirements, phase 6 the goal p6-shop2; each room has a repository of its own to work in (test_v21_several). A command
runs as `factory board` runs it, may-table and all, on the test's clock, in this process."""
import json
import os
import sys
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import answers  # noqa: E402
import test_v21_several as V  # noqa: E402
import names as naming  # noqa: E402

NOW, MIN, HOUR = V.NOW, V.MIN, 60 * V.MIN
CONFIG = '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n' + V.EXTRA + "\n[places]\nmost = 24\n\n[board]\n"
NONE = CONFIG.replace("most = 24", "most = 0")       # subagents not counted: one order in work an agent
R1, R2 = "p5-shop1-r1", "p5-shop1-r2"


def rq(owner, n):
    """A requirement's ID: a task's by its number, a goal's by its name."""
    return naming.requirement(owner, n)


class Phases(V.Several):
    extra = ""                                    # more of factory.toml's [board]
    opened = True                                 # whether phase 5 starts open, its lists approved

    def setUp(self):
        super().setUp()
        self.write_config(CONFIG + self.extra)
        import closing
        import floor
        self.closing, self.floor = closing, floor
        b = self.board
        for n, goal in (("5", "p5-shop1"), ("6", "p6-shop2")):
            b.add_phase(self.vault, n, "owner", NOW)
            b.add_goal(self.vault, goal, "The shop, part %s" % n, "planner", NOW, phase=n)
        for goal, words in (("p5-shop1", "A customer buys a clock"), ("p5-shop1", "A bill adds up"), ("p6-shop2", "A clock is sent")):
            b.add_requirement(self.vault, goal, words, "planner", NOW)
        self.task("p5-t1001-smiths", "alpha", needed=R1)
        self.task("p5-t1002-smiths", "beta", needed=R2)
        self.task("p6-t1009-smiths", "alpha", goal="p6-shop2")
        self.withdraw_toy()
        if self.opened:
            self.sign("open")

    def withdraw_toy(self):
        """The toy factory's own orders, out of the rooms' way."""
        with self.board.locked(self.vault):
            rec = self.rec()
            for o in rec.orders.values():
                self.board._save(self.vault, rec, "orders", dict(o, status="done", since=NOW), "test", NOW, "set",
                                 {"status": "done"})

    # ------------------------------------------------------------ the board
    def rec(self):
        return self.board.load(self.vault)

    def st(self):
        return self.closing.of(self.rec())

    def o(self, oid):
        return self.rec().orders[oid]

    def t(self, tid):
        return self.rec().tasks[tid]

    def p(self, n="5"):
        return self.rec().phases["p" + n]

    def gap(self, n):
        return self.rec().find("gap%d" % n)[1]

    def of_spec(self, tid, rid, at=0):
        """v2.0.0 (K4): the task's requirement at that place is one the spec has, listed by its ID; its orders cover it so."""
        with self.board.locked(self.vault):
            rec = self.rec()
            r = self.board.requirements(rec.tasks[tid])[at]
            was = r["id"]
            r.update(id=rid, text="", spec=True)
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[tid])] + [
                ("orders", dict(o, covers=[rid if c == was else c for c in o["covers"]])) for o in rec.orders.values()
                if o.get("task") == tid and was in (o.get("covers") or [])], "test", NOW, "set", {})

    def cmd(self, who, *args, now=NOW):
        """`factory board <args>` by who ("owner", or an agent's stem). -> what it says; a refusal is raised."""
        config, out = self.config(), []
        if who != "owner":
            self.board.may_run(config, config.agents[who]["type"], self.board.command_name(list(args)) or "")
        self.board.run(list(args), config, who, now, out=out.append)
        return "\n".join(out)

    def no(self, words, who, *args, now=NOW):
        """The command is refused, saying words, and changes nothing."""
        before = self.snapshot()
        with self.assertRaises(self.board.Refused) as e:
            self.cmd(who, *args, now=now)
        self.assertIn(words, str(e.exception))
        self.assertEqual(self.snapshot(), before, "a refusal writes nothing")
        return str(e.exception)

    def snapshot(self):
        rec = self.rec()
        return json.dumps([getattr(rec, k) for k in self.board.KINDS], sort_keys=True)

    def sign(self, what, n="5", *more):
        return self.cmd("owner", "sign", n, what, *more)

    def add_task(self, who, tid, *args):
        """`factory board add task`, at the number the test names."""
        with mock.patch.object(self.board, "next_number", lambda rec, kind, *a: naming.number_in("tasks", tid)):
            self.assertIn(tid, self.cmd(who, *args))

    def task(self, tid, repo, goal="p5-shop1", needed=None, because=None, reqs=1):
        """A task with a requirement of its own, on the list the words put it on."""
        self.space(repo, "smiths")
        args = ["add", "task", goal, "a piece in " + repo, "--component", repo, "--owner", "smiths"]
        args += ["--for", needed] if needed else []
        args += ["--because", because] if because else []
        self.add_task("planner", tid, *args)
        for n in range(reqs):
            self.board.add_requirement(self.vault, tid, "Piece %d of %s holds" % (n + 1, tid), "planner", NOW)
        return tid

    # ------------------------------------------------------------ the orders
    def work(self, tid, agent, at=NOW, **extra):
        """An open order of a task, covering its requirements. -> its number."""
        after = extra.pop("after", ())
        oid = self.board.add_order(self.vault, tid, agent, at, who="planner", after=after,
                                   covers=[r["id"] for r in self.board.requirements(self.t(tid))],
                                   extra=dict({"kind": "code"}, **extra))
        self.board.settle(self.vault, at)
        return oid

    def reported(self, oid, at=NOW):
        o = self.o(oid)
        if o["status"] == "open":
            self.board.pick(self.vault, oid, o["agent"], at)
        self.board.report_done(self.vault, oid, "abc1234", {c: "test_one" for c in o["covers"]}, o["agent"], at)
        return oid

    def rule(self, oid, verdict="confirm", at=NOW, notes="it does not hold"):
        o = self.o(oid)
        self.board.rule(self.vault, oid, verdict, notes if verdict == "deny" else None, "inspector", at,
                        failed=o["covers"][:1] if verdict == "deny" else None)

    def confirmed(self, tid, agent="masons", at=NOW):
        """The task, built and confirmed: an order picked, reported and ruled."""
        oid = self.reported(self.work(tid, agent, at), at)
        self.rule(oid, at=at)
        return oid

    def denied_out(self, oid, at=NOW):
        """Denied past the setting: twice, as board.denials_before_stuck says."""
        for _ in range(2):
            self.reported(oid, at)
            self.rule(oid, "deny", at)
        return oid

    def goals_met(self, at=NOW):
        for t in ("p5-t1001-smiths", "p5-t1002-smiths"):
            self.confirmed(t, at=at)

    def punch(self, n, first=20, repo="gamma"):
        """n open tasks on phase 5's punch list. -> their IDs."""
        return [self.task("p5-t10%02d-smiths" % i, repo) for i in range(first, first + n)]

    # ------------------------------------------------------------ the watcher
    def follow(self, now=NOW):
        self.board.derive(self.vault, now)
        return [w for _, w in self.closing.follow(self.config(), now)]

    def jobs(self, kind=None):
        return [j["id"] for j in self.floor.planner_jobs(self.config()) if kind in (None, j["kind"])]

    def offered(self, places=3, now=NOW):
        return self.places.fill(self.config(), self.rec(), now, places)

    def meter(self, used, now=NOW, **kw):
        import test_v21_places as P
        P.write_meter(self.config(), used, now, **kw)
