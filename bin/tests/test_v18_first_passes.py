#!/usr/bin/env python3
"""v18 (K1, items 6 and 7): the watcher's first two passes on the first factory's mail, after `factory up`.

The mail as the first factory has it on the day it installs v18 (counts and shapes only; every name invented): one
trade with 41 unread letters two to three weeks old; v17's watch record on disk with 40 of them marked stuck six days
ago, and no started.json (v17's watcher never wrote one; it has been off since); an idle trade with old notices; five
letters waiting in `issues`; a `_frozen/` folder; the run queue without `withdrawn/`. Every session has just started:
each lane is fresh, its context new. Then one turn of the watcher's loop, in its order (fresh, runs, mail, open,
morning), and a second an hour later by the test's clock.

    python3 -m unittest discover -s bin/tests -p 'test_v18_first_passes.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

NOW = W.NOW
DAY = 86400.0
TRADES = ["builders", "readers", "carvers", "weavers", "smiths", "tanners"]
EXTRA = """
[agents.inspector]
type = "inspector"
dir = "inspector"

[agents.wright]
type = "millwright"
dir = "wright"
""" + "".join('\n[agents.%s]\ntype = "trade"\ndir = "%s"\ncontext = 150000\n' % (t, t) for t in TRADES[2:])


class FirstPasses(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config(EXTRA)
        for d in ["inspector", "wright", "mail/inspector", "mail/wright", "mail/issues", "mail/_frozen", "mail/runs"] + \
                 TRADES[2:] + ["mail/%s" % t for t in TRADES[2:]]:
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.started(None)                    # v17's watcher wrote no started.json
        self.old = []
        for i in range(41):                   # one trade's unread letters, two to three weeks old
            self.old.append(self.letter("builders", "step-%02d" % i, (14 + i % 8) * 24 * 60 + i,
                                        ask="a fix in your repo"))
        for i in range(3):                    # an idle trade's old notices
            self.letter("readers", "note-%d" % i, 10 * 24 * 60 + i, ask="awareness, no action")
        for i in range(5):                    # five letters waiting in issues
            self.letter("issues", "fault-%d" % i, 7 * 24 * 60 + i, sender="builders", ask="a fix in your repo")
        self.letter("_frozen", "frozen-1", 30 * 24 * 60, ask="a decision")
        os.makedirs(os.path.join(self.root, "_tools", "watch"), exist_ok=True)
        with open(os.path.join(self.root, "_tools", "watch", "pokes.jsonl"), "w") as h:   # v17's record, as it wrote it
            for n in self.old[:40]:
                for k in range(3):
                    h.write(json.dumps({"kind": "poke", "agent": "builders", "letter": n, "t": NOW - 7 * DAY + k * 300},
                                       sort_keys=True) + "\n")
                h.write(json.dumps({"kind": "stuck", "agent": "builders", "letter": n, "t": NOW - 6 * DAY, "pokes": 3,
                                    "since": NOW - 15 * DAY}, sort_keys=True) + "\n")
        self.said, self.restarted = [], []

    def lanes(self, now):
        """Every session just started: a fresh context (well under any fresh threshold), idle half an hour, so the
        fresh pass weighs its context, not its last call."""
        return {stem: {"context_tokens": 20000, "last_call": now - 1800, "state": "idle", "subs_running": 0}
                for stem in self.config().agents}

    def turn(self, now, starting=()):
        """One turn of the loop, in its order; the sessions in starting are not up yet. -> {pass: [(stem, outcome)]}."""
        import fleetwatch
        import fleetfresh
        config = self.config()
        lanes = self.lanes(now)
        poke = lambda stem, line: self.poked.append((stem, line))           # noqa: E731
        running = lambda stem: stem not in starting                         # noqa: E731
        return {
            "fresh": fleetfresh.pass_once(config, now, lanes=lanes, say=lambda s, l: self.said.append((s, l)),
                                          restart=lambda s: self.restarted.append(s), running=running,
                                          wait_for_note=lambda *a: True,
                                          silent=fleetwatch.silent_agents(config, now)),
            "runs": fleetwatch.runs_pass(config, now),
            "mail": fleetwatch.mail_pass(config, now, lanes=lanes, poke=poke, running=running, gate_shut=lambda: False,
                                         reads=set(), file_letter=lambda *a, **k: self.fail("a report letter: %r" % (a,)),
                                         alarm_run=lambda *a, **k: self.fail("the alarm ran")),
            "open": fleetwatch.open_pass(config, now, lanes=lanes, poke=poke, running=running, gate_shut=lambda: False),
            "morning": fleetwatch.morning_pass(config, now, poke=poke, running=running, gate_shut=lambda: False,
                                               lanes=lanes),
        }

    def records(self):
        with open(os.path.join(self.root, "_tools", "watch", "pokes.jsonl")) as h:
            return [json.loads(l) for l in h if l.strip()]

    def assert_quiet(self, got, before):
        new = self.records()[before:]
        self.assertEqual([e for e in new if e.get("kind") in ("poke", "stuck", "probe", "silent", "alarm", "roll_call",
                                                              "notice_batch")], [], "nothing poked, stuck or raised")
        self.assertEqual([(s, l) for s, l in self.poked if not (s == "wright" and l.startswith("issues: "))], [],
                         "no agent poked: only the millwright's morning summary of issues (item 9)")
        self.assertEqual(self.restarted, [], "no fresh start: every context is new")
        self.assertEqual(self.said, [], "no handoff asked for")
        for name in ("mail", "open"):
            self.assertEqual([o for o in got[name] if not o[1].startswith("not:")], [], name)
        self.assertFalse([o for o in got["fresh"] if not o[1].startswith("not:")], got["fresh"])
        # v18.2 (K7): the orchestrator is on demand, the floor pass's, never weighed for a fresh restart
        # v19.2 (K6): a type that works from a list is never weighed either: the kit clears it at each order's end
        self.assertTrue(all("small (context 20k)" in o[1] or "not running" in o[1] or "on demand" in o[1]
                            or "works from its job list" in o[1] for o in got["fresh"]),
                        "each agent weighed by its context and left: %s" % got["fresh"])

    def test_the_first_pass_and_the_second_an_hour_later_are_quiet(self):
        before = len(self.records())
        got = self.turn(NOW, starting=TRADES)  # the trades' sessions still starting: no roll call, no alarm
        self.assert_quiet(got, before)
        self.assertEqual(got["morning"], [("wright", "poked: issues: 5 at the top, 0 waiting on the kit, the oldest 7 d")],
                         "(9) the morning pass wakes the millwright for issues")
        with open(os.path.join(self.root, "_tools", "watch", "started.json")) as h:
            self.assertEqual(json.load(h)["t"], NOW, "the first pass sets the cutoff")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "mail", "runs", "withdrawn")), "the runs pass makes it")

        before = len(self.records())
        got = self.turn(NOW + 3600)
        self.assert_quiet(got, before)
        self.assertLessEqual(len([p for p in self.poked if p[0] == "wright"]), 1, "the morning pass, at most once a day")

    def test_a_notice_after_the_cutoff_is_one_batch_and_the_old_ones_none(self):
        self.turn(NOW)
        path = os.path.join(self.root, "mail", "readers", "2026-11-22-orchestrator-note-new.md")
        with open(path, "w") as h:
            h.write("**From:** orchestrator\n**Asking for:** awareness, no action\n")
        os.utime(path, (NOW + 600, NOW + 600))
        self.poked = []
        before = len(self.records())
        self.turn(NOW + 2 * 3600)
        self.turn(NOW + 2 * 3600 + 120)
        batches = [e for e in self.records()[before:] if e.get("kind") == "notice_batch"]
        self.assertEqual([e["agent"] for e in batches], ["readers"], "one batch, for the one idle agent with a new notice")
        self.assertEqual([l for s, l in self.poked if s == "readers"], ["1 notice waiting: read it, then file it"],
                         "it counts the new notice only, not the three older than the cutoff")


    # -------------------------------------------------------------- item 8: the two sweeps, as dry runs
    def tree(self):
        out = {}
        for d, _, files in os.walk(os.path.join(self.root, "mail")):
            for n in files:
                p = os.path.join(d, n)
                out[os.path.relpath(p, self.root)] = os.stat(p).st_mtime
        return out

    def test_the_sweeps_as_dry_runs_list_what_they_would_file_and_change_nothing(self):
        self.write_config(EXTRA.replace('[agents.carvers]\ntype = "trade"\n', '[agents.carvers]\ntype = "trade"\n'
                                                                             'aliases = ["masons"]\n'))
        os.makedirs(os.path.join(self.root, "mail", "masons"))      # a mailbox under its old name beside the new one
        self.letter("masons", "under-the-old-name", 20 * 24 * 60, ask="a fix in your repo")
        import fleetmail
        before = self.tree()
        lines = fleetmail.sweep(self.config(), apply=False, now=NOW)
        text = "\n".join(lines)
        self.assertIn("a dry run, nothing is moved", text)
        for i in range(3):
            self.assertIn("note-%d" % i, text, "the idle trade's old notices, listed")
        self.assertNotIn("step-0", text, "a letter that asks is never swept")
        lines = fleetmail.sweep(self.config(), apply=False, now=NOW, old_names=True)
        text = "\n".join(lines)
        self.assertIn("under-the-old-name", text)
        self.assertIn("a dry run, nothing is moved", text)
        self.assertEqual(self.tree(), before, "nothing moved, nothing touched")
        self.assertFalse(os.path.exists(os.path.join(self.root, "_tools", "fleet", "mail-sweeps.jsonl")), "nothing logged")


if __name__ == "__main__":
    unittest.main()
