#!/usr/bin/env python3
"""v16.8 (K1): no letter waits on an idle agent (claude_code_dev's V16.8-BRIEF; bin/fleetwatch.py, `factory watch`, the
owner-side loop v16.7 began). Every 2 minutes, while the usage gate is open:

  mail     an agent idle 3 minutes (no tool call, from the monitor's lanes) with a letter waiting longer than
           watch.mail_minutes (5) and not poked about in that long gets one line through fleetagent.poke, "N letters
           waiting: <slug>", the oldest unread letter named first; each poke is a line in <tools_dir>/watch/pokes.jsonl
  stuck    after watch.mail_pokes (3) unanswered pokes a letter is marked stuck, once: a line in pokes.jsonl, a letter to
           the vault for its digest, and Health's red line (monitor/tests/test_stuck_health.py); no poke after that
  open     a task open on the board longer than watch.open_minutes (5) pokes an idle orchestrator: "open, unclaimed: ..."
  gate     shut: no one is poked

    python3 -m unittest discover -s bin/tests -p 'test_fleetwatch.py'
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path[:0] = [BIN, os.path.join(os.path.dirname(BIN), "hooks")]

NOW = 1_800_000_000.0
CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.orchestrator]
type = "orchestrator"
dir = "orchestrator"

[agents.builders]
type = "trade"
dir = "builders"

[agents.readers]
type = "trade"
dir = "readers"
{extra}"""

TASK = "---\ntype: task\nid: {id}\ngoal: \"[[clock-g1]]\"\nstate: {state}\nrank: 1\n---\n# {id} · a task\n"


class Watch(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="fleet-watch-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("vault/Board/Tasks/clock-g1", "orchestrator", "builders", "readers", "mail/builders/handled",
                  "mail/readers", "mail/keeper", "mail/orchestrator", "mail/owner", "mail/runs/running"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.write_config()
        self.poked, self.down, self.gate_shut = [], set(), False

    def write_config(self, extra=""):
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, extra=extra))

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def lane(self, idle_minutes=10):
        return {"context_tokens": 50000, "last_call": NOW - idle_minutes * 60, "state": "idle", "subs_running": 0}

    def letter(self, box, slug, minutes_old, sender="orchestrator"):
        name = "2026-11-13-%s-%s.md" % (sender, slug)
        path = os.path.join(self.root, "mail", box, name)
        with open(path, "w") as h:
            h.write("**From:** %s\n" % sender)
        os.utime(path, (NOW - minutes_old * 60, NOW - minutes_old * 60))
        return name

    def task(self, tid, state="open", minutes_old=10):
        path = os.path.join(self.root, "vault", "Board", "Tasks", "clock-g1", tid + ".md")
        with open(path, "w") as h:
            h.write(TASK.format(id=tid, state=state))
        os.utime(path, (NOW - minutes_old * 60, NOW - minutes_old * 60))

    def mail(self, lanes, now=NOW, reads=()):
        import fleetwatch
        return fleetwatch.mail_pass(self.config(), now, lanes=lanes, poke=lambda stem, line: self.poked.append((stem, line)),
                                    running=lambda stem: stem not in self.down, gate_shut=lambda: self.gate_shut,
                                    reads=set(reads))

    def open_pass(self, lanes, now=NOW):
        import fleetwatch
        return fleetwatch.open_pass(self.config(), now, lanes=lanes, poke=lambda stem, line: self.poked.append((stem, line)),
                                    running=lambda stem: stem not in self.down, gate_shut=lambda: self.gate_shut)

    def log(self):
        path = os.path.join(self.root, "_tools", "watch", "pokes.jsonl")
        if not os.path.exists(path):
            return []
        with open(path) as h:
            return [json.loads(line) for line in h if line.strip()]


class Mail(Watch):
    def test_an_idle_agent_with_a_six_minute_old_letter_is_poked_once(self):
        name = self.letter("builders", "clock-t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "1 letter waiting: clock-t4-tests-ready")])
        self.assertEqual([(e["kind"], e["agent"], e["letter"], e["t"]) for e in self.log()],
                         [("poke", "builders", name, NOW)])
        self.mail({"builders": self.lane()}, now=NOW + 120)
        self.assertEqual(len(self.poked), 1, "not again within watch.mail_minutes")

    def test_a_busy_agent_is_not_poked(self):
        self.letter("builders", "clock-t4-tests-ready", 6)
        self.mail({"builders": self.lane(idle_minutes=2)})
        self.assertEqual(self.poked, [])

    def test_a_young_letter_waits(self):
        self.letter("builders", "clock-t4-tests-ready", 4)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_nor_an_agent_whose_session_is_down_or_with_no_lane(self):
        self.letter("builders", "clock-t4-tests-ready", 6)
        self.letter("readers", "clock-t5-question", 6)
        self.down.add("builders")
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_its_own_letters_and_handled_ones_are_not_waiting(self):
        self.letter("builders", "clock-t4-a-report", 30, sender="builders")
        self.letter("builders/handled", "clock-t2-old", 300)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_the_oldest_unread_letter_is_named_first(self):
        old = self.letter("builders", "clock-t4-read-already", 40)
        self.letter("builders", "clock-t5-not-read", 20)
        self.mail({"builders": self.lane()}, reads={("builders", old)})
        self.assertEqual(self.poked, [("builders", "2 letters waiting: clock-t5-not-read")])

    def test_after_three_pokes_the_letter_is_stuck_and_the_pokes_stop(self):
        name = self.letter("builders", "clock-t4-tests-ready", 6)
        for i in range(5):
            self.mail({"builders": self.lane()}, now=NOW + i * 6 * 60)
        self.assertEqual(len(self.poked), 3)
        stuck = [e for e in self.log() if e["kind"] == "stuck"]
        self.assertEqual([(e["agent"], e["letter"], e["pokes"]) for e in stuck], [("builders", name, 3)], "marked once")
        vault = sorted(os.listdir(os.path.join(self.root, "mail", "keeper")))
        self.assertEqual(len(vault), 1, "one letter to the vault, for its digest")
        with open(os.path.join(self.root, "mail", "keeper", vault[0])) as h:
            text = h.read()
        self.assertIn("**Asking for:** awareness, no action", text)
        self.assertIn(name, text)

    def test_an_answered_letter_is_never_stuck(self):
        name = self.letter("builders", "clock-t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        os.rename(os.path.join(self.root, "mail", "builders", name), os.path.join(self.root, "mail", "builders", "handled", name))
        for i in range(1, 5):
            self.mail({"builders": self.lane()}, now=NOW + i * 6 * 60)
        self.assertEqual(len(self.poked), 1)
        self.assertEqual([e for e in self.log() if e["kind"] == "stuck"], [])

    def test_the_gate_shut_means_no_pokes(self):
        self.letter("builders", "clock-t4-tests-ready", 6)
        self.task("clock-t45")
        self.gate_shut = True
        self.mail({"builders": self.lane(), "orchestrator": self.lane()})
        self.open_pass({"orchestrator": self.lane()})
        self.assertEqual(self.poked, [])
        self.assertEqual(self.log(), [])

    def test_the_settings(self):
        self.write_config('\n[watch]\nmail_minutes = 10\nmail_pokes = 1\n')
        self.letter("builders", "clock-t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])
        self.mail({"builders": self.lane()}, now=NOW + 5 * 60)
        self.assertEqual(len(self.poked), 1)
        self.mail({"builders": self.lane()}, now=NOW + 16 * 60)
        self.assertEqual(len(self.poked), 1)
        self.assertEqual([e["kind"] for e in self.log()], ["poke", "stuck"])

    def test_the_pass_can_be_turned_off(self):
        self.write_config('\n[watch]\nmail_enabled = false\n')
        self.letter("builders", "clock-t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])


class OpenTasks(Watch):
    def test_an_open_unclaimed_task_pokes_an_idle_orchestrator(self):
        self.task("clock-t45")
        self.task("clock-t46")
        self.task("clock-t47", state="claimed")
        self.task("clock-t48", minutes_old=2)
        self.open_pass({"orchestrator": self.lane()})
        self.assertEqual(self.poked, [("orchestrator", "open, unclaimed: clock-t45, clock-t46")])
        self.assertEqual([(e["kind"], e["tasks"]) for e in self.log()], [("open", ["clock-t45", "clock-t46"])])
        self.open_pass({"orchestrator": self.lane()}, now=NOW + 120)
        self.assertEqual(len(self.poked), 1, "not again within watch.open_minutes")

    def test_a_busy_orchestrator_is_not_poked(self):
        self.task("clock-t45")
        self.open_pass({"orchestrator": self.lane(idle_minutes=1)})
        self.assertEqual(self.poked, [])

    def test_the_pass_can_be_turned_off(self):
        self.write_config('\n[watch]\nopen_enabled = false\n')
        self.task("clock-t45")
        self.open_pass({"orchestrator": self.lane()})
        self.assertEqual(self.poked, [])


class Settings(Watch):
    def test_defaults_and_checks(self):
        import factory_config
        w = self.config().watch
        self.assertEqual((w["mail_enabled"], w["open_enabled"], w["mail_minutes"], w["mail_pokes"], w["open_minutes"]),
                         (True, True, 5, 3, 5))
        for bad in ("mail_minutes = 0", "mail_pokes = 0", "open_minutes = 99999", "mail_enabled = 1"):
            with self.subTest(bad=bad):
                self.write_config("\n[watch]\n%s\n" % bad)
                with self.assertRaises(factory_config.ConfigError):
                    self.config()


if __name__ == "__main__":
    unittest.main()


class OncePass(Watch):
    """v17 (K2): `factory watch --once` is one turn of the loop: the fresh pass (v16.7), then the mail and open passes
    (v16.8); with --dry-run the fresh pass says what it would do and the mail and open passes, which have no dry run, are
    left out and said so. Before, --once ran only mail and open, and --once --dry-run only fresh."""

    def once(self, *args):
        import contextlib
        import io
        import fleetfresh
        import fleetwatch
        ran = []
        saved = (fleetfresh.pass_once, fleetwatch.mail_pass, fleetwatch.open_pass, fleetwatch.lib, fleetwatch.gate_is_shut)
        self.addCleanup(lambda: (setattr(fleetfresh, "pass_once", saved[0]), setattr(fleetwatch, "mail_pass", saved[1]),
                                 setattr(fleetwatch, "open_pass", saved[2]), setattr(fleetwatch, "lib", saved[3]),
                                 setattr(fleetwatch, "gate_is_shut", saved[4])))
        fleetwatch.gate_is_shut = lambda config, now=None: self.gate_shut
        fleetfresh.pass_once = lambda config, now, dry_run=False, **kw: ran.append(("fresh", dry_run)) or []
        fleetwatch.mail_pass = lambda config, now, **kw: ran.append(("mail", False)) or []
        fleetwatch.open_pass = lambda config, now, **kw: ran.append(("open", False)) or []
        config = self.config()
        fleetwatch.lib = lambda: type("L", (), {"config": staticmethod(lambda: config)})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fleetwatch.main(list(args))
        return code, ran, out.getvalue()

    def test_once_runs_the_three_passes_in_the_loop_s_order(self):
        code, ran, _ = self.once("--once")
        self.assertEqual((code, ran), (0, [("fresh", False), ("mail", False), ("open", False)]))

    def test_a_dry_run_is_the_fresh_pass_s_and_says_the_others_are_left_out(self):
        code, ran, out = self.once("--once", "--dry-run")
        self.assertEqual((code, ran), (0, [("fresh", True)]))
        self.assertIn("mail and open passes: no dry run, not run", out)


    def test_the_gate_shut_runs_no_pass(self):
        self.gate_shut = True
        code, ran, out = self.once("--once")
        self.assertEqual((code, ran), (0, []))
        self.assertIn("the usage gate is shut", out)
