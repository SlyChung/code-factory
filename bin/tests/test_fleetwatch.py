#!/usr/bin/env python3
"""v16.8 (K1): no letter waits on an idle agent (claude_code_dev's V16.8-BRIEF; bin/fleetwatch.py, `factory watch`, the
owner-side loop v16.7 began). Every 2 minutes, while the usage gate is open:

  mail     an agent idle 3 minutes (no tool call, from the monitor's lanes) with a letter waiting longer than
           watch.mail_minutes (5) and not poked about in that long gets one line through fleetagent.poke, "N letters
           waiting: <slug>", the oldest unread letter named first; each poke is a line in <tools_dir>/watch/pokes.jsonl
  stuck    after watch.mail_pokes (3) unanswered pokes a letter is marked stuck, once: a line in pokes.jsonl, a letter to
           the vault for its digest, and Health's red line (monitor/tests/test_stuck_health.py); no poke after that
  open     a task open on the board longer than watch.open_minutes (5) poked an idle orchestrator; v19.3 (K1): no one
  gate     shut: no one is poked

    python3 -m unittest discover -s bin/tests -p 'test_fleetwatch.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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

[monitor]
history_db = "{root}/state/history.sqlite3"   # v19: the test's own, never ~/.local/state

[agents.keeper]
type = "vault"
dir = "vault"

[agents.planner]
type = "planner"
dir = "planner"

[agents.builders]
type = "room"
dir = "builders"

[agents.readers]
type = "room"
dir = "readers"
{extra}"""

TASK = "---\ntype: task\nid: {id}\ngoal: \"[[p1-clock1]]\"\nstate: {state}\nrank: 1\n---\n# {id} · a task\n"


def make_repository(path):
    """A repository with no commit yet, as `git init` leaves one, unless there is one."""
    git = os.path.join(path, ".git")
    if not os.path.exists(git):
        for d in ("objects", "refs/heads"):
            os.makedirs(os.path.join(git, d))
        with open(os.path.join(git, "HEAD"), "w") as h:
            h.write("ref: refs/heads/main\n")


class Watch(unittest.TestCase):
    OWN_COPIES = False           # v2.0.0 (part 3): whether its spaces' orders each work in a copy; the toy's repositories have no commit

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="fleet-watch-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("vault/Board/Tasks/p1-clock1", "orchestrator", "planner", "builders", "readers", "mail/builders/handled",
                  "mail/readers", "mail/keeper", "mail/orchestrator", "mail/planner", "mail/owner", "mail/runs/running"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.spaces = {k: dict(v) for k, v in self.SPACES.items()}
        self.write_config()
        self.poked, self.down, self.gate_shut = [], set(), False
        self.started(NOW - 86400)           # v17.3 (K1): a factory whose watcher first ran a day ago

    def started(self, t):
        path = os.path.join(self.root, "_tools", "watch", "started.json")
        if t is None:
            if os.path.exists(path):
                os.remove(path)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            json.dump({"t": t}, h)

    # v2.0.0 (part 2, K1): the toy factory's spaces, {name: its settings}; each one's folder is an empty repository
    SPACES = {"store": {"room": "builders"}, "gauge": {"room": "builders"}, "shelf": {"room": "readers"}}

    def write_config(self, extra=""):
        self.toml = os.path.join(self.root, "factory.toml")
        self._extra = extra
        text = CONFIG.format(root=self.root, extra=extra)
        for name, s in self.spaces.items():
            if "[agents.%s]" % s["room"] in text:
                make_repository(os.path.join(self.root, s.get("dir") or os.path.join(s["room"], name)))
                text += "\n[spaces.%s]\n" % name + "".join("%s = %s\n" % (k, json.dumps(v)) for k, v in dict({} if self.OWN_COPIES else {"own_copies": False}, **s).items())
        if "[places]" not in text:                # v2.0.0 (part 4): one order in work an agent, unless a test counts subagents
            text += "\n[places]\nmost = 0\n"
        with open(self.toml, "w") as h:
            h.write(text)

    def no_repository(self, name="store"):
        """A space whose folder is no repository, for a test of orders reported at none."""
        s = self.spaces[name]
        shutil.rmtree(os.path.join(self.root, s.get("dir") or os.path.join(s["room"], name), ".git"), ignore_errors=True)

    def holding(self, *commits):
        """Each space's repository holds commits by these names, which an order was, or will be, reported at."""
        for name, s in self.spaces.items():
            repo = os.path.join(self.root, s.get("dir") or os.path.join(s["room"], name))
            git = lambda *args: subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],      # noqa: E731
                                               check=True, capture_output=True)
            git("init", "-q", "-b", "main")
            for commit in commits:
                git("commit", "-q", "--allow-empty", "-m", commit)
                git("tag", "-f", commit)

    def space(self, name, room, **more):
        """The space, in that room from now on."""
        if self.spaces.get(name) != dict(more, room=room):
            self.spaces[name] = dict(more, room=room)
            self.write_config(self._extra)

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    # v19.3 (K1): standing() is retired: it made the orchestrator a standing session, and the planner is never one
    # (agents.<planner>.standing = true is refused: test_factory_up)

    def lane(self, idle_minutes=10):
        return {"context_tokens": 50000, "last_call": NOW - idle_minutes * 60, "state": "idle", "subs_running": 0}

    def working(self, now):
        """v17.3 (A2): an agent busy elsewhere, a tool call 200 s before each pass (idle enough to poke, and alive since
        the last poke): its letters can go stuck. One with no sign of life goes silent instead (the addendum's tests)."""
        return {"context_tokens": 50000, "last_call": now - 200, "state": "idle", "subs_running": 0}

    def letter(self, box, slug, minutes_old, sender="orchestrator", ask=None, task=None):
        name = "2026-11-13-%s-%s.md" % (sender, slug)
        path = os.path.join(self.root, "mail", box, name)
        with open(path, "w") as h:
            h.write("**From:** %s\n" % sender + ("**Asking for:** %s\n" % ask if ask else "")
                    + ("**Task:** %s\n" % task if task else ""))
        os.utime(path, (NOW - minutes_old * 60, NOW - minutes_old * 60))
        return name

    def task(self, tid, state="open", minutes_old=10):
        path = os.path.join(self.root, "vault", "Board", "Tasks", "p1-clock1", tid + ".md")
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

    def log(self, every=False):
        """The watcher's log; v17.3 (A3) leaves out its `nolane` and `lane` lines unless every."""
        path = os.path.join(self.root, "_tools", "watch", "pokes.jsonl")
        if not os.path.exists(path):
            return []
        with open(path) as h:
            found = [json.loads(line) for line in h if line.strip()]
        return found if every else [e for e in found if e.get("kind") not in ("nolane", "lane")]


class Mail(Watch):
    def test_an_idle_agent_with_a_six_minute_old_letter_is_poked_once(self):
        name = self.letter("builders", "t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "1 unread letter: t4-tests-ready")])
        self.assertEqual([(e["kind"], e["agent"], e["letter"], e["t"]) for e in self.log()],
                         [("poke", "builders", name, NOW)])
        self.mail({"builders": self.lane()}, now=NOW + 120)
        self.assertEqual(len(self.poked), 1, "not again within watch.mail_minutes")

    def test_a_busy_agent_is_not_poked(self):
        self.letter("builders", "t4-tests-ready", 6)
        # V20 (K3): busy is a turn running (the monitor's state, from the mod), however long since its last call
        self.mail({"builders": dict(self.lane(idle_minutes=10), state="working")})
        self.assertEqual(self.poked, [])

    def test_a_young_letter_waits(self):
        self.letter("builders", "t4-tests-ready", 4)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_nor_an_agent_whose_session_is_down(self):
        # v17.3 (A3) changed this test: an agent with no lane is idle when its session runs, and is poked
        # (test_fleetwatch_addendum.NoLane); a session that is down still is not
        self.letter("builders", "t4-tests-ready", 6)
        self.letter("readers", "t5-question", 6)
        self.down.update({"builders", "readers"})
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_its_own_letters_and_handled_ones_are_not_waiting(self):
        self.letter("builders", "t4-a-report", 30, sender="builders")
        self.letter("builders/handled", "t2-old", 300)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_the_oldest_unread_letter_is_named_first(self):
        self.letter("builders", "t5-newer", 20)
        self.letter("builders", "t4-older", 40)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "2 unread letters: t4-older")])

    def test_after_three_pokes_the_letter_is_stuck_and_the_pokes_stop(self):
        name = self.letter("builders", "t4-tests-ready", 6)
        for i in range(5):                             # v17.3 (A2) changed this test: an agent alive since each poke
            self.mail({"builders": self.working(NOW + i * 6 * 60)}, now=NOW + i * 6 * 60)
        self.assertEqual(len(self.poked), 3)
        stuck = [e for e in self.log() if e["kind"] == "stuck"]
        self.assertEqual([(e["agent"], e["letter"], e["pokes"]) for e in stuck], [("builders", name, 3)], "marked once")
        vault = sorted(os.listdir(os.path.join(self.root, "mail", "keeper")))
        self.assertEqual(len(vault), 1, "one letter to the vault, for its digest")
        with open(os.path.join(self.root, "mail", "keeper", vault[0])) as h:
            text = h.read()
        self.assertIn("**Asking for:** awareness, no action", text)
        self.assertIn("**From:** factory", text, "v17.3: never signed as the owner")
        self.assertIn(name, text)

    def test_an_answered_letter_is_never_stuck(self):
        name = self.letter("builders", "t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        os.rename(os.path.join(self.root, "mail", "builders", name), os.path.join(self.root, "mail", "builders", "handled", name))
        for i in range(1, 5):
            self.mail({"builders": self.lane()}, now=NOW + i * 6 * 60)
        self.assertEqual(len(self.poked), 1)
        self.assertEqual([e for e in self.log() if e["kind"] == "stuck"], [])

    def test_the_gate_shut_means_no_pokes(self):
        self.letter("builders", "t4-tests-ready", 6)
        self.task("p1-t45-builders")
        self.gate_shut = True
        self.mail({"builders": self.lane(), "planner": self.lane()})
        self.open_pass({"planner": self.lane()})
        self.assertEqual(self.poked, [])
        self.assertEqual(self.log(), [])

    def test_the_settings(self):
        self.write_config('\n[watch]\nmail_minutes = 10\nmail_pokes = 1\n')
        self.letter("builders", "t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])
        self.mail({"builders": self.lane()}, now=NOW + 5 * 60)
        self.assertEqual(len(self.poked), 1)
        self.mail({"builders": self.working(NOW + 16 * 60)}, now=NOW + 16 * 60)     # v17.3 (A2): alive since the poke
        self.assertEqual(len(self.poked), 1)
        self.assertEqual([e["kind"] for e in self.log()], ["poke", "stuck", "report"])     # v17.3 (A1): its report

    def test_the_pass_can_be_turned_off(self):
        self.write_config('\n[watch]\nmail_enabled = false\n')
        self.letter("builders", "t4-tests-ready", 6)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])


class IssuesForTheMillwright(Watch):
    """v17.3 (K3): the millwright's mailbox is issues (v14): the mail pass pokes it for a letter there."""

    def setUp(self):
        super().setUp()
        self.write_config('\n[agents.wright]\ntype = "millwright"\ndir = "kit"\n')
        os.makedirs(os.path.join(self.root, "mail", "issues"), exist_ok=True)

    def test_a_letter_in_issues_pokes_the_millwright(self):
        name = self.letter("issues", "the-hook-path", 6, sender="builders")
        self.mail({"wright": self.lane()})
        self.assertEqual(self.poked, [("wright", "1 unread letter: the-hook-path")])
        self.assertEqual([(e["agent"], e["letter"]) for e in self.log()], [("wright", name)])


class WhatWaits(Watch):
    """v17.3 (K1): the mail pass pokes only about a letter at the mailbox's top that the agent has not read (no first
    read in watch/reads.jsonl), that is about no closed task, and that is no notice; a read letter is the agent's to
    finish and file. One report a pass, from `factory`. A first run replays nothing older than itself."""

    def task(self, tid, state):
        path = os.path.join(self.root, "vault", "Board", "Tasks", "p1-clock1", tid + ".md")
        with open(path, "w") as h:
            h.write("---\ntype: task\nid: %s\ngoal: \"[[p1-clock1]]\"\nstate: %s\nrank: 1\n---\n# %s · a task\n" % (tid, state, tid))

    def test_a_read_letter_is_never_poked_about(self):
        name = self.letter("builders", "t4-tests-ready", 6)
        self.mail({"builders": self.lane()}, reads={("builders", name)})
        self.assertEqual(self.poked, [])

    def test_a_work_order_in_progress_never_goes_stuck(self):
        name = self.letter("builders", "wo%d-tests-stage" % 7, 6, ask="a work package: the tests stage")
        for i in range(8):
            self.mail({"builders": self.lane()}, now=NOW + i * 6 * 60, reads={("builders", name)})
        self.assertEqual((self.poked, [e for e in self.log() if e["kind"] == "stuck"]), ([], []))

    def test_a_notice_and_a_closed_task_s_letter_are_skipped(self):
        self.task("p1-t4-builders", "done")
        self.letter("builders", "a-broadcast", 30, ask="awareness, no action")
        self.letter("builders", "t4-code-stage", 30, ask="a work package: the code stage")
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])
        self.letter("builders", "t5-question", 30, ask="a reply")
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "1 unread letter: t5-question")], "the line counts only these")

    def test_a_first_run_replays_no_history(self):
        self.started(None)
        for i in range(124):
            self.letter("builders", "old-letter-%d" % i, 600 + i)
        for i in range(5):
            self.mail({"builders": self.lane()}, now=NOW + i * 6 * 60)
        self.assertEqual(self.poked, [], "older than the watcher's first run: the sweep's and Health's, not the watcher's")
        self.assertEqual(os.listdir(os.path.join(self.root, "mail", "keeper")), [], "and never reported")
        with open(os.path.join(self.root, "_tools", "watch", "started.json")) as h:
            self.assertEqual(json.load(h)["t"], NOW, "recorded on the first run")
        self.letter("builders", "t6-new", -54)          # filed 54 minutes after the first run; 6 minutes old then
        self.mail({"builders": self.lane()}, now=NOW + 3600)
        self.assertEqual(self.poked, [("builders", "1 unread letter: t6-new")], "a letter after it is mail as ever")

    def test_three_stuck_letters_in_one_pass_give_one_letter(self):
        names = [self.letter("builders", "t%d-x" % i, 6) for i in (4, 5)] + [self.letter("readers", "t6-y", 6)]
        for i in range(5):                             # v17.3 (A2) changed this test: agents alive since each poke
            now = NOW + i * 6 * 60
            self.mail({"builders": self.working(now), "readers": self.working(now)}, now=now)
        lanes = {"builders": self.working(NOW + 6 * 6 * 60), "readers": self.working(NOW + 6 * 6 * 60)}
        stuck = [e for e in self.log() if e["kind"] == "stuck"]
        self.assertEqual(sorted(e["letter"] for e in stuck), sorted(names), "one stuck line per letter, as before")
        vault = os.listdir(os.path.join(self.root, "mail", "keeper"))
        self.assertEqual(len(vault), 1, "one letter for the pass")
        self.assertRegex(vault[0], r"^\d{4}-\d\d-\d\d-factory-")
        with open(os.path.join(self.root, "mail", "keeper", vault[0])) as h:
            text = h.read()
        self.assertIn("**From:** factory", text)
        for n in names:
            self.assertIn(n, text)
        self.assertIn("- builders: `%s` · waiting 24 min · 3 pokes" % names[0], text)
        self.mail(lanes, now=NOW + 6 * 6 * 60)
        self.assertEqual(len(os.listdir(os.path.join(self.root, "mail", "keeper"))), 1, "nothing newly stuck: no letter")


class OpenTasks(Watch):
    """v19.3 (K1): the open pass poked a standing orchestrator with the open, unclaimed tasks. The planner is never typed
    to: the floor starts it for a task nearing opening (test_v19_3_planner). The open pass pokes no one, idle or busy.
    test_an_open_unclaimed_task_pokes_an_idle_orchestrator and test_a_busy_orchestrator_is_not_poked are retargeted."""

    def test_an_open_unclaimed_task_pokes_no_one_not_the_idle_planner(self):
        self.task("p1-t45-builders")
        self.task("p1-t46-builders")
        self.task("p1-t47-builders", state="claimed")
        self.task("p1-t48-builders", minutes_old=2)
        self.open_pass({"planner": self.lane()})
        self.assertEqual(self.poked, [])
        self.assertEqual([e for e in self.log() if e["kind"] == "open"], [])

    def test_the_pass_can_be_turned_off(self):
        self.write_config('\n[watch]\nopen_enabled = false\n')
        self.task("p1-t45-builders")
        self.open_pass({"planner": self.lane()})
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
        fleetwatch.lib = lambda: type("L", (), {"in_repair_tests": staticmethod(lambda: False), "config": staticmethod(lambda: config)})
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


    def test_a_halt_that_comes_while_a_desk_starts_stops_the_passes_after_it(self):
        import fleetwatch
        import halt

        class Over(BaseException):
            pass
        clock = [1000.0]
        for args in ((), ("--once",)):
            for comes in (False, True):
                state, seen = [None], []

                def desk(config, now):
                    clock[0] += 90
                    state[0] = {"at": now} if comes else None
                    return []
                fakes = {"monitor_pass": lambda c, now: [], "repair_pass": lambda c, now, **k: [], "tracker_pass": lambda c, now: [], "desk_pass": desk,
                         "turn": lambda c, now: seen.append(("turn", now)) or [], "check_pass": lambda c, now: seen.append(("check", now)) or ([], False),
                         "take_config": lambda now: fleetwatch.lib().config(), "status_written": lambda *a: None, "beat": lambda *a: None,
                         "mark_loop_started": lambda *a: None, "the_one_watcher": lambda say: (fleetwatch.lib().config(), True)}
                with self.subTest(args=args, comes=comes), mock.patch.multiple(fleetwatch, **fakes), \
                        mock.patch.object(halt, "read", lambda c: state[0]), \
                        mock.patch.object(fleetwatch.time, "time", lambda: clock[0]), mock.patch.object(fleetwatch.time, "sleep", side_effect=Over()):
                    began = clock[0]
                    try:
                        self.once(*args)
                    except Over:
                        pass
                    self.assertEqual([n for n, _ in seen], ["turn"] if comes else ["check", "turn"])
                    self.assertEqual({t for _, t in seen}, {began + 90}, "the time after the start, not before it")

    def test_the_gate_shut_runs_no_pass(self):
        self.gate_shut = True
        code, ran, out = self.once("--once")
        self.assertEqual((code, ran), (0, []))
        self.assertIn("the usage gate is shut", out)
