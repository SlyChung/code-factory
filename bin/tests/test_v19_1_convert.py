#!/usr/bin/env python3
"""v19.1 (K6): a running factory converts in one step. The install reads every goal note, task note and floor order
into the record, renders the notes, and proves the round trip: each rendered note's front matter and requirement lines
equal the note it replaced. Goals keep their phase, `waits_for` stays the task's link, each order becomes a free order of
its task at the status its stage maps to, a letter owed becomes a question link and a waiting run request a run-request
link; the plan lists every difference. A note it cannot read stops the install before anything is written, by name. It
runs with the factory down.

On the first factory's shape (catchup.Running: four goals, a working goal of 130 tasks with long logs, carried lines,
the owner's chores, a held task, a task proposed done, orders at every stage), and on a vault of several hundred tasks.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_convert.py'
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402

C.real_kit_path()
import board  # noqa: E402
import vaultnotes  # noqa: E402

WALK = ["v2.18.%d" % n for n in range(1, 8)] + ["v2.19.0"]


class FirstFactory(C.Running):
    POINTS = WALK
    TARGET = "v2.19.1"

    def kit_path(self):
        C.real_kit_path()

    def notes_now(self):
        out = {}
        for top in ("Goals", "Tasks"):
            for d, _, files in os.walk(self.P("vault/Board/%s" % top)):
                for f in files:
                    if f.endswith(".md"):
                        path = os.path.join(d, f)
                        out[os.path.relpath(path, self.P("vault"))] = open(path, encoding="utf-8").read()
        return out

    def floor_orders(self):
        with open(self.P("_tools/floor/orders.json")) as h:
            return json.load(h)

    def test_the_install_converts_and_the_round_trip_holds(self):
        before = self.notes_now()
        out = self.install()
        plan = [l for l in out.splitlines() if "board record" in l or l.startswith("    each order") or
                l.startswith("    every note") or "differ only" in l]
        self.assertTrue(plan and "board record (v19.1): 4 goals, %d tasks" % sum(1 for r in before if "/Tasks/" in r)
                        in plan[0], plan)
        vault = self.P("vault")
        self.assertTrue(board.exists(vault))
        rec = board.load(vault)
        self.assertEqual(len(rec.goals), 4)
        after = self.notes_now()
        self.assertEqual(sorted(after), sorted(before), "today's paths")
        for rel, text in before.items():
            new = after[rel]
            self.assertIn(board.GENERATED, new, rel)
            self.assertEqual(vaultnotes.front_matter(new)[0], vaultnotes.front_matter(text)[0], rel)
            reqs = lambda t: [l for l in t.splitlines() if vaultnotes.REQ_LINE_RE.match(l)]
            self.assertEqual(reqs(new), reqs(text), rel)
        for g in rec.goals.values():
            self.assertTrue(g["front"].get("phase") is None or vaultnotes.PHASE_RE.fullmatch(g["front"]["phase"]))

    def test_three_more_shapes_none_a_link_and_none_stops_the_install(self):
        """The review of #43 (item 3): a letter from a sender that is neither an agent nor the owner, an old package
        folder with no cover letter, and a mailbox with dozens of letters waiting. None becomes a link; none stops the
        install."""
        wo = lambda n: "wo%d" % n          # noqa: E731
        for box in ("builders", "conductor"):
            self.letter(box, "2026-11-28-stranger-%s-which-branch.md" % wo(561),
                        [("From", "stranger"), ("To", box), ("Asking for", "a reply: which branch?"), ("Task", "p1-t20-builders")],
                        hours_ago=5)
        self.put("correspondence/builders/2026-11-01-conductor-%s-pack/table.json" % wo(561), "[]\n",
                 hours_ago=600)
        for k in range(40):
            self.letter("tanners", "2026-11-28-builders-t25-note-%d.md" % k,
                        [("From", "builders"), ("To", "tanners"), ("Asking for", "awareness, no action"),
                         ("Task", "p1-t25-builders")], hours_ago=3 + k / 10.0)
        self.install()
        rec = board.load(self.P("vault"))
        letters = [q.get("letter") or "" for q in rec.questions.values()]
        self.assertFalse([l for l in letters if "stranger" in l or "-pack" in l or "-note-" in l], letters)
        self.assertNotEqual(rec.find(wo(561))[1]["status"], "held", "a stranger's letter holds nothing")
        self.assertEqual([(l["kind"]) for l in rec.find(wo(566))[1].get("links") or []], ["run"],
                         "the tanners' order held on its rerun alone; forty notes hold nothing")

    def test_each_order_a_free_order_of_its_task_at_its_stage_s_status_in_its_agent_s_hands(self):
        self.install()
        rec = board.load(self.P("vault"))
        self.assertEqual(self.floor_orders()["orders"], {}, "orders.json keeps no order: nothing kept twice")
        self.assertTrue(rec.orders)
        for oid, o in rec.orders.items():
            self.assertEqual(o["after"], [], oid)
            want = board.STAGE_STATUS[o["stage"]]
            self.assertEqual(o["status"], "held" if o.get("held") and want in ("picked", "open") else want, oid)
            self.assertIn(o["agent"], C.TYPES, oid)
            self.assertEqual(rec.orders[oid]["task"], o["task"])
        for agent in C.TRADES:                  # nothing re-ranked into another agent's hands
            mine = sorted(j["order"] for j in board.jobs(rec, agent))
            self.assertEqual(mine, sorted(i for i, o in rec.orders.items() if o["agent"] == agent and
                                          o["status"] not in ("done", "withdrawn")), agent)

    def test_a_letter_owed_is_a_question_link_and_the_held_limit_counts_from_the_install(self):
        self.install()
        rec = board.load(self.P("vault"))
        held = [o for o in rec.orders.values() if o["status"] == "held"]
        self.assertTrue(held, "the fixture holds an order on a trade's question and one on the owner's rerun")
        for o in held:
            self.assertTrue([l for l in o["links"] if l["kind"] in ("question", "run")], o["id"])
        self.assertEqual(board.for_owner(rec, time.time() + 3600, 24), [], "the held limit counts from the install")

    def test_a_note_it_cannot_read_stops_the_install_before_anything_is_written(self):
        bad = self.P("vault/Board/Tasks/p1-t26-builders.md")
        with open(bad) as h:
            text = h.read()
        with open(bad, "w") as h:
            h.write(text.replace("---\n", "", 1))          # no front matter left
        code, out = self.kit_cmd(self.TARGET, "--yes")
        self.assertNotEqual(code, 0)
        self.assertIn("Board/Tasks/p1-t26-builders.md", out)
        self.assertFalse(os.path.exists(self.P("vault/Board/record")), "nothing written")
        with open(self.toml) as h:
            self.assertRegex(h.read(), r'(?m)^kit_release = "%s"' % re.escape(self.FROM))

    def test_it_runs_with_the_factory_down(self):
        import factory_config
        import fleetkit
        config = factory_config.load(self.toml)
        some = sorted(config.agents)[:2]
        self.assertEqual(fleetkit.conversion_blocked(config, sessions={config.session(s) for s in some}), some)
        self.assertEqual(fleetkit.conversion_blocked(config, sessions=set()), [])


class SeveralHundred(unittest.TestCase):
    """A vault the size of a factory a year on: 400 tasks, each with a long log."""

    def test_four_hundred_tasks_round_trip(self):
        root = tempfile.mkdtemp()
        vault = os.path.join(root, "vault")
        os.makedirs(os.path.join(vault, "Board", "Goals"))
        with open(os.path.join(vault, "Board", "Goals", "p1-tick1.md"), "w") as h:
            h.write("---\ntype: goal\nid: p1-tick1\nphase: 1\nstate: working\ntags: [goal]\n---\n\n# p1-tick1 · Ticks\n\n"
                    "## Requirements\n\n- Ticks run. ^p1-tick1-r1\n")
        for n in range(1, 401):
            d = os.path.join(vault, "Board", "Tasks", "p1-tick1")
            os.makedirs(d, exist_ok=True)
            log = "".join("- 11-%02d moved, line %d of a long log\n" % (1 + i % 28, i) for i in range(60))
            with open(os.path.join(d, "p1-t23%02d-builders.md" % n), "w") as h:
                h.write("---\ntype: task\nid: p1-t23%02d-builders\ngoal: \"[[p1-tick1]]\"\nbuilds: []\ncomponent: clock\n"
                        "waits_for: [%s]\nrank: %d\nstate: done\norders: []\nholds: []\ntags: [task]\n---\n\n"
                        "# p1-t23%02d-builders · Tick %d\n\n## Requirements\n\n- Tick %d is counted. ^t23%02d-r1\n\n## Log\n\n%s"
                        % (n, '"[[p1-t23%02d-builders]]"' % (n - 1) if n > 1 else "", n, n, n, n, n, log))
        subprocess.run(["git", "-C", vault, "init", "-q"], check=True)
        subprocess.run(["git", "-C", vault, "add", "-A"], check=True)
        subprocess.run(["git", "-C", vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q",
                        "-m", "x"], check=True)
        texts = {rel: open(os.path.join(vault, rel)).read() for rel, _ in board.notes_in_paths(vault, "Tasks")}
        started = time.time()
        board.convert(vault, now=started)
        took = time.time() - started
        for rel, text in texts.items():
            self.assertEqual(open(os.path.join(vault, rel)).read().replace(board.GENERATED + "\n", ""), text, rel)
        self.assertLess(took, 60, "converted in %.1f s" % took)
        started = time.time()
        board.change(vault, "p1-t23200-builders", {"rank": "7"}, who="vault", now=started)
        self.assertLess(time.time() - started, 10)
        subprocess.run(["rm", "-rf", root])


if __name__ == "__main__":
    unittest.main()
