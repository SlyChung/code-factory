#!/usr/bin/env python3
"""v16.7 (K3): a trade starts fresh when it is idle and its context is large (claude_code_dev's V16.7-BRIEF;
bin/fleetfresh.py, `factory fresh`). An owner-side watcher, never the agent and never the monitor's collector:

  When     a trade's main session idle (no tool call) for fresh.idle_minutes, its context over fresh.threshold, its
           inbox empty, no subagent of it running, no request it filed running. Each condition alone blocks it
  How      one line to the session ("Write your handoff note now (at most N words), then stop.", N the type's cap), the note's change awaited (3 minutes),
           the conditions checked again (a letter that arrived cancels, the note stays), `factory restart <agent>`,
           one log line (agent, context before, the note's size, the time)
  Who      every trade by default; a core agent only when fresh.agents names it
  Dry run  --once --dry-run prints what it would do and changes nothing

v19.2 (K6): a type that works from its job list (a trade, the inspector, the vault, the millwright) is no longer
restarted: the kit clears its session at each order's end. The pass's mechanics are tested on the standing orchestrator,
the one type it still restarts, on its own numbers (idle 15 minutes, over 120,000).

    python3 -m unittest discover -s bin/tests -p 'test_fleetfresh.py'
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
LISTED = "not: it works from its job list, and the kit clears its session at each order's end"   # v19.2 (K6)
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


class Fresh(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="fleet-fresh-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("vault", "orchestrator", "builders", "readers", "mail/builders", "mail/readers", "mail/orchestrator",
                  "mail/runs/running"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.write_config()
        self.said, self.restarted, self.notes, self.down = [], [], {}, set()

    def write_config(self, extra=""):
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, extra=extra))

    def standing(self):
        """v18.2 (K7): the orchestrator as a standing session (on demand, the floor pass starts and stops it)."""
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('type = "orchestrator"\n', 'type = "orchestrator"\nstanding = true\n', 1))

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def lane(self, ctx=120000, idle_minutes=10, subs=0, state="idle"):
        return {"context_tokens": ctx, "last_call": NOW - idle_minutes * 60, "state": state, "subs_running": subs}

    def letter(self, box, name="2026-11-09-orchestrator-clock-t4-some-news.md"):
        with open(os.path.join(self.root, "mail", box, name), "w") as h:
            h.write("**From:** orchestrator\n")

    def running(self, sender):
        with open(os.path.join(self.root, "mail", "runs", "running", "2026-11-09-%s-clock-t4-load.md" % sender), "w") as h:
            h.write("---\nfrom: %s\n---\n" % sender)

    def run_pass(self, lanes, dry_run=False, write_note=True, on_note=None):
        import fleetfresh
        config = self.config()

        def say(stem, line):
            self.said.append((stem, line))

        def wait_for_note(path, before, timeout):
            if not write_note:
                return False
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write("waiting on the inspector's verdict on the tests; next, the code stage for clock-t4\n")
            if on_note:
                on_note()
            return True

        def restart(stem):
            self.restarted.append(stem)
        return fleetfresh.pass_once(config, NOW, lanes=lanes, dry_run=dry_run, say=say, restart=restart,
                                    wait_for_note=wait_for_note, running=lambda stem: stem not in self.down)

    def log(self):
        path = os.path.join(self.root, "_tools", "watch", "fresh.jsonl")      # v17 (K2): one folder for the loop
        if not os.path.exists(path):
            return []
        with open(path) as h:
            return [json.loads(line) for line in h if line.strip()]


class Conditions(Fresh):
    # v19.2 (K6): a trade works from its job list and is no longer restarted, so the pass's mechanics are tested on the
    # orchestrator, standing (on demand the floor pass stops it), on its own numbers: idle over 15 minutes, over 120,000
    def setUp(self):
        super().setUp()
        self.standing()

    def due(self, ctx=184000, idle_minutes=20, **kw):
        """An orchestrator's lane, idle and large enough on its own numbers."""
        return self.lane(ctx=ctx, idle_minutes=idle_minutes, **kw)

    def test_idle_large_and_clear_restarts_after_the_note(self):
        # v19.2 (K6): the orchestrator, not a trade; the trade on the same lane is not restarted
        import fleetfresh
        out = self.run_pass({"orchestrator": self.due(), "builders": self.due()})
        self.assertEqual(self.said, [("orchestrator", fleetfresh.LINE % 150)])
        self.assertEqual(self.restarted, ["orchestrator"])
        self.assertEqual(dict(out)["orchestrator"], "restarted")
        self.assertEqual(dict(out)["builders"], LISTED)
        self.assertEqual(len(self.log()), 1)
        entry = self.log()[0]
        self.assertEqual((entry["agent"], entry["context_before"], entry["outcome"]), ("orchestrator", 184000, "restarted"))
        self.assertGreater(entry["note_words"], 0)
        self.assertEqual(entry["t"], NOW)

    def test_each_condition_alone_blocks_a_restart(self):
        # v19.2 (K6): on the orchestrator; on a trade every case was "not:" whatever the condition
        cases = {
            "busy": ({"orchestrator": self.due(idle_minutes=2)}, None),
            "small": ({"orchestrator": self.due(ctx=60000)}, None),
            "letter": ({"orchestrator": self.due()}, lambda: self.letter("orchestrator")),
            "subagent": ({"orchestrator": self.due(subs=1)}, None),
            "request": ({"orchestrator": self.due()}, lambda: self.running("orchestrator")),
        }
        for name, (lanes, setup) in cases.items():
            with self.subTest(blocked_by=name):
                self.setUp()
                if setup:
                    setup()
                out = dict(self.run_pass(lanes))
                self.assertEqual((self.said, self.restarted), ([], []), name)
                self.assertTrue(out["orchestrator"].startswith("not:"), out)
                self.assertNotEqual(out["orchestrator"], LISTED, name)

    def test_a_letter_arriving_between_the_note_and_the_restart_cancels_it(self):
        # v19.2 (K6): on the orchestrator, which the pass still restarts
        out = dict(self.run_pass({"orchestrator": self.due()}, on_note=lambda: self.letter("orchestrator")))
        self.assertEqual(self.restarted, [])
        self.assertEqual(out["orchestrator"], "cancelled: a letter arrived")
        import fleetfresh
        self.assertTrue(os.path.exists(fleetfresh.note_path(self.config(), "orchestrator")), "the note stays for next time")

    def test_a_note_that_never_changes_times_out_with_no_restart_and_is_logged(self):
        # v19.2 (K6): on the orchestrator, which the pass still restarts
        out = dict(self.run_pass({"orchestrator": self.due()}, write_note=False))
        self.assertEqual(self.restarted, [])
        self.assertEqual(out["orchestrator"], "timed out: no handoff note")
        self.assertEqual(self.log()[0]["outcome"], "timed out: no handoff note")

    def test_dry_run_changes_nothing(self):
        # v19.2 (K6): on the orchestrator; 130,000 is over its 120,000 (a trade's 120,000 lane was over 80,000)
        out = dict(self.run_pass({"orchestrator": self.due(ctx=130000)}, dry_run=True))
        self.assertEqual((self.said, self.restarted, self.log()), ([], [], []))
        self.assertEqual(out["orchestrator"], "would restart (context 130k)")

    def test_the_core_agents_on_their_own_numbers_and_fresh_agents_still_names_them(self):
        # v17.8 (K2) changed this test: left out, fresh.agents covers the vault and the orchestrator too, on their own
        # numbers (15 minutes, 120,000): this lane (120,000, idle 10 minutes) is neither large nor idle enough for them
        # v19.2 (K6): the vault works from its job list and is never restarted, even when fresh.agents names it; the
        # orchestrator is the one core agent the pass restarts, still on its own numbers
        lanes = {"orchestrator": self.lane(), "keeper": self.lane(), "builders": self.lane(ctx=10)}
        out = dict(self.run_pass(lanes))
        self.assertEqual(self.restarted, [])
        self.assertTrue(out["orchestrator"].startswith("not: busy"), out["orchestrator"])   # 10 minutes: under its 15
        lanes = {"orchestrator": self.lane(ctx=130000, idle_minutes=20), "keeper": self.lane(ctx=130000, idle_minutes=20)}
        self.write_config()                   # on demand, as by default
        out = dict(self.run_pass(lanes))
        self.assertEqual(self.restarted, [], "v18.2 (K7): an on-demand orchestrator is the floor pass's")
        self.assertEqual(out["keeper"], LISTED)
        self.standing()                       # v18.2 (K7): standing, it is restarted as before
        self.run_pass(lanes)
        self.assertEqual(self.restarted, ["orchestrator"])
        self.restarted = []
        self.write_config('\n[fresh]\nagents = ["orchestrator"]\n')
        self.standing()
        self.run_pass(lanes)
        self.assertEqual(self.restarted, ["orchestrator"])
        self.restarted = []
        self.write_config('\n[fresh]\nagents = ["keeper"]\n')
        self.standing()
        out = dict(self.run_pass(lanes))
        self.assertEqual((self.restarted, out), ([], {"keeper": LISTED}), "named, the vault is still not restarted")

    def test_a_session_that_is_not_running_is_left_alone(self):
        # after `factory down` the history still holds each agent's last lane, idle and large
        # v19.2 (K6): on the orchestrator, which the pass still restarts
        self.down = {"orchestrator"}
        out = dict(self.run_pass({"orchestrator": self.due()}))
        self.assertEqual((self.said, self.restarted), ([], []))
        self.assertEqual(out["orchestrator"], "not: its session is not running")

    def test_off_does_nothing(self):
        self.write_config('\n[fresh]\nenabled = false\n')
        self.assertEqual(self.run_pass({"builders": self.lane()}), [])
        self.assertEqual(self.restarted, [])


class Settings(Fresh):
    def test_the_defaults(self):
        f = self.config().fresh
        self.assertEqual((f["enabled"], f["threshold"], f["idle_minutes"], f["agents"]), (True, 80000, 5, None))

    def test_bad_values_are_refused(self):
        import factory_config
        for extra in ('enabled = "yes"', "threshold = 0", "idle_minutes = -1", 'agents = ["nobody"]', "agents = \"x\""):
            with self.subTest(extra=extra):
                self.write_config("\n[fresh]\n%s\n" % extra)
                with self.assertRaises(factory_config.ConfigError):
                    factory_config.load(self.toml)


class Command(Fresh):
    def test_factory_fresh_once_dry_run_prints_and_changes_nothing(self):
        import subprocess
        env = dict(os.environ, FACTORY_TOML=self.toml, HOME=self.root)
        env.pop("CLAUDECODE", None)
        r = subprocess.run([os.path.join(BIN, "factory"), "fresh", "--once", "--dry-run"], capture_output=True, text=True,
                           env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("builders", r.stdout)
        self.assertIn("not:", r.stdout, "no lane in a history that does not exist yet")
        self.assertEqual(self.log(), [])

    def test_no_mode_is_the_usage(self):
        import subprocess
        env = dict(os.environ, FACTORY_TOML=self.toml, HOME=self.root)
        r = subprocess.run([os.path.join(BIN, "factory"), "fresh"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--once", r.stderr)


class Note(Fresh):
    def test_the_note_lives_in_the_agent_s_dir_and_its_folder_ignores_itself(self):
        import fleetfresh
        config = self.config()
        path = fleetfresh.note_path(config, "builders")
        self.assertEqual(path, os.path.join(self.root, "builders", ".factory", "handoff.md"))
        fleetfresh.prepare_note(config, "builders")
        with open(os.path.join(self.root, "builders", ".factory", ".gitignore")) as h:
            self.assertEqual(h.read(), "*\n", "never committed")


class Lanes(Fresh):
    def test_the_watcher_reads_each_lane_from_the_monitor_s_history_database(self):
        import fleetfresh
        sys.path.insert(0, os.path.join(os.path.dirname(BIN), "monitor", "collector"))
        import history_store
        config = self.config()
        db = fleetfresh.history_db(config)
        os.makedirs(os.path.dirname(db), mode=0o700, exist_ok=True)
        iso = lambda t: __import__("datetime").datetime.fromtimestamp(t, __import__("datetime").timezone.utc).isoformat()  # noqa: E731
        t = [NOW - 900]
        store = history_store.HistoryStore(db, iso, clock=lambda: t[0])
        store.observe("agent", {"id": "builders", "name": "builders", "kind": "trade", "parent": None, "model": "Sonnet",
                                "state": "idle", "last_update": iso(t[0]), "state_since": iso(t[0]),
                                "context_tokens": 184000})
        store.observe("tool_call", {"id": "builders", "t": iso(t[0]), "tool": "Edit", "activity": "code"})
        store.observe("agent", {"id": "builders/test-maker", "name": "test-maker", "kind": "subagent",
                                "parent": "builders", "model": "Haiku", "state": "working", "last_update": iso(t[0]),
                                "state_since": iso(t[0])})
        store.flush()
        store.close()
        lanes = fleetfresh.read_lanes(config)
        self.assertEqual(lanes["builders"]["context_tokens"], 184000)
        self.assertEqual(lanes["builders"]["last_call"], NOW - 900)
        self.assertEqual(lanes["builders"]["subs_running"], 1)


if __name__ == "__main__":
    unittest.main()
