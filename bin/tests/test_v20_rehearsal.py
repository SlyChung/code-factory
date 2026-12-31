"""V20 (K4): a rehearsal on a throwaway factory. `factory rehearsal make` refuses a prefix or a port in use (and a folder
or a name taken) and makes nothing; what it makes has its own sessions, ports and cheapest models and a board of small
orders, and writes nothing a registered factory owns. `remove` leaves nothing of it and touches nothing else. `read`
reports each row it can from a sample record, and "not seen" from an empty one.

Run as an ordinary user, outside a Claude Code session's process tree (tests/run_detached.py):
    python3 -m unittest bin.tests.test_v20_rehearsal
"""
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(KIT, "bin"))
sys.path.insert(0, os.path.join(KIT, "hooks"))
sys.path.insert(0, os.path.join(KIT, "tests"))
import factory_config  # noqa: E402
import rehearsal  # noqa: E402
import answers  # noqa: E402
from test_factory_mcp_settings import BASE  # noqa: E402

# a fake tmux: list-sessions prints $FAKE_SESSIONS (one a line); kill-session appends its target to $FAKE_KILLS
FAKE_TMUX = """#!/bin/sh
case "$1" in
  list-sessions) [ -s "$FAKE_SESSIONS" ] && cat "$FAKE_SESSIONS" && exit 0; exit 1 ;;
  has-session) exit 1 ;;
  kill-session) echo "$3" >> "$FAKE_KILLS"; exit 0 ;;
esac
exit 0
"""
FAKE_SUDO = '#!/bin/sh\nexec "$@"\n'          # the machine's parts are the test's own folders


def busy_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    s.listen(1)
    return s, s.getsockname()[1]


def free_port():
    """A port free with the next one: make takes both."""
    for _ in range(50):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        try:
            if port < 65000 and rehearsal.port_free(port + 1):
                return port
        finally:
            s.close()
    return 18776


class Machine:
    """A machine of its own: HOME, state folders, a dispatch folder with a registry holding one real factory."""

    def __init__(self, cleanup):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="v20-rehearsal-"))
        cleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for d in ("home", "fakes", "dispatch", "state", "run", "tmp"):
            os.makedirs(os.path.join(self.tmp, d))
        for name, text in (("tmux", FAKE_TMUX), ("sudo", FAKE_SUDO)):
            path = os.path.join(self.tmp, "fakes", name)
            with open(path, "w") as h:
                h.write(text)
            os.chmod(path, 0o755)
        self.sessions = os.path.join(self.tmp, "sessions")
        self.kills = os.path.join(self.tmp, "kills")
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML", "FACTORY_BIN_DIR")}
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="init.defaultBranch", GIT_CONFIG_VALUE_0="elsewhere")
        self.env.update(HOME=os.path.join(self.tmp, "home"), XDG_STATE_HOME=os.path.join(self.tmp, "state"),
                        XDG_RUNTIME_DIR=os.path.join(self.tmp, "run"), TMPDIR=os.path.join(self.tmp, "tmp"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.path.join(self.tmp, "home", "gitconfig"),
                        USER="owner", TZ="UTC", FAKE_SESSIONS=self.sessions, FAKE_KILLS=self.kills,
                        PATH=os.path.join(self.tmp, "fakes") + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"))
        # a real factory, registered: its own folder, prefix `realfac-`, monitor 8766, MCP 8765
        self.real = os.path.join(self.tmp, "realfac")
        os.makedirs(os.path.join(self.real, "factory"))
        self.real_toml = os.path.join(self.real, "factory", "factory.toml")
        with open(self.real_toml, "w") as h:
            h.write(BASE.format(root=self.real).replace('session_prefix = "toy-"', 'session_prefix = "realfac-"'))
        self.dispatch = os.path.join(self.tmp, "dispatch")
        self.registry = os.path.join(self.dispatch, "factories.json")
        slug = factory_config.load(self.real_toml).slug
        self.real_slug = slug
        with open(self.registry, "w") as h:
            json.dump({"dispatcher": "v19.5", "factories": {slug: {"root": self.real, "config": self.real_toml}}}, h)
        self.rh = os.path.join(self.tmp, "rh")

    def factory(self, *args):
        return subprocess.run([sys.executable, os.path.join(KIT, "bin", "factory")] + list(args), cwd=self.tmp,
                              env=self.env, capture_output=True, text=True, timeout=600)

    def make(self, port):
        for _ in range(5):      # a port picked free can be taken before make looks; a refused make makes nothing
            r = self.factory("rehearsal", "make", "--dir", self.rh, "--port", str(port), "--dispatch-dir",
                             self.dispatch, "--no-start", "--apply")
            if r.returncode != 2 or "is in use: choose another --port" not in r.stderr:
                break
            port = free_port()
        if r.returncode != 0:
            raise AssertionError("make exited %d: %s" % (r.returncode, r.stdout[-3000:] + r.stderr[-3000:]))
        with open(os.path.join(self.rh, rehearsal.MARKER)) as h:
            return json.load(h)

    def snapshot(self, *roots):
        """{path: (size, mtime)} of every file under the roots."""
        out = {}
        for root in roots:
            for d, _, files in os.walk(root):
                for f in files:
                    p = os.path.join(d, f)
                    st = os.lstat(p)
                    out[p] = (st.st_size, st.st_mtime_ns)
        return out


class Refuses(unittest.TestCase):

    def setUp(self):
        self.m = Machine(self.addCleanup)

    def why(self, prefix="rehearsal-", ports=(18776, 18777), sessions=(), root=None, free=lambda p: True):
        return rehearsal.refusals(root or self.m.rh, prefix, ports, self.m.dispatch, sessions=list(sessions), free=free)

    def test_nothing_collides(self):
        self.assertEqual(self.why(), [])

    def test_a_port_in_use(self):
        sock, port = busy_port()
        self.addCleanup(sock.close)
        why = rehearsal.refusals(self.m.rh, "rehearsal-", (port, port + 1), self.m.dispatch, sessions=[])
        self.assertTrue(any("port %d is in use" % port in w for w in why), why)

    def test_a_port_a_registered_factory_has(self):
        why = self.why(ports=(8766, 8767))
        self.assertTrue(any("port 8766 is factory %s's" % self.m.real_slug in w for w in why), why)

    def test_a_prefix_a_tmux_session_has(self):
        why = self.why(sessions=["rehearsal-vault", "other"])
        self.assertTrue(any("rehearsal-vault" in w and "--prefix" in w for w in why), why)

    def test_a_prefix_a_registered_factory_has(self):
        for prefix in ("realfac-", "real"):
            why = self.why(prefix=prefix)
            self.assertTrue(any("would reach them" in w for w in why), (prefix, why))

    def test_a_folder_not_empty_or_inside_a_factory(self):
        os.makedirs(self.m.rh)
        with open(os.path.join(self.m.rh, "x"), "w") as h:
            h.write("x")
        self.assertTrue(any("not empty" in w for w in self.why()))
        inside = os.path.join(self.m.real, "rehearsal")
        self.assertTrue(any("nests with factory" in w for w in self.why(root=inside)))

    def test_a_registry_that_cannot_be_read(self):
        with open(self.m.registry, "w") as h:
            h.write("{not json")
        with self.assertRaises(rehearsal.Refused):
            self.why()

    def test_make_refused_makes_nothing(self):
        sock, port = busy_port()
        self.addCleanup(sock.close)
        with open(self.m.sessions, "w") as h:
            h.write("rehearsal-vault\n")
        before = self.m.snapshot(self.m.tmp)
        r = self.m.factory("rehearsal", "make", "--dir", self.m.rh, "--port", str(port), "--dispatch-dir",
                           self.m.dispatch, "--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("port %d is in use" % port, r.stderr)
        self.assertIn("rehearsal-vault", r.stderr)
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual(self.m.snapshot(self.m.tmp), before)


class ThePortsTheTestsPick(unittest.TestCase):
    """v20.1 review (CI on pull request 51): make takes the port given and the next one; a port picked free
    can be taken by another suite's connection before make looks, most often the next one (Linux hands bind(0) odd
    ports and outgoing connections even ones). The tests' make takes another pair when make says one is in use."""

    def test_make_takes_another_pair_when_the_next_port_is_taken(self):
        m = Machine(self.addCleanup)
        sock, port = busy_port()
        self.addCleanup(sock.close)
        marker = m.make(port - 1)
        self.assertNotIn(port, (marker["port"], marker["port"] + 1))


class Made(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.m = Machine(cls.addClassCleanup)
        cls.before = cls.m.snapshot(cls.m.real, cls.m.dispatch)
        cls.marker = cls.m.make(free_port())
        cls.config = factory_config.load(cls.marker["config"])

    def test_its_own_sessions_ports_and_cheapest_models(self):
        c = self.config
        self.assertEqual(c.launcher["session_prefix"], "rehearsal-")
        self.assertEqual(c.monitor["port"], self.marker["port"])
        self.assertEqual(c.mcp["port"], self.marker["port"] + 1)
        self.assertEqual(sorted(a["type"] for a in c.agents.values()), ["inspector", "planner", "trade", "vault"])
        for stem, a in c.agents.items():
            self.assertEqual(a["model"], rehearsal.CHEAPEST, stem)
            subs = factory_config.subagents_of(a["type"])
            self.assertEqual(a["subagent_models"], {s: rehearsal.CHEAPEST for s in subs}, stem)
        self.assertNotEqual(c.slug, self.m.real_slug)

    def test_its_repositories_start_on_the_branch_a_version_is_taken_from(self):
        import fleetkit
        for path, branch in fleetkit.crew_repositories(self.config):
            with open(os.path.join(path, ".git", "HEAD")) as h:
                self.assertEqual(h.read().strip(), "ref: refs/heads/" + branch, path)

    def test_a_board_of_small_orders(self):
        import board
        rec = board.load(self.config.vault_dir)
        orders = sorted((oid, o["task"], o["agent"]) for oid, o in rec.orders.items())
        self.assertEqual([o[2] for o in orders], [rehearsal.TRADE] * 4)
        self.assertEqual(sorted({o[1] for o in orders}), ["p1-t1-workshop", "p1-t2-workshop"])
        self.assertEqual(rec.goals["p1-toy1"]["front"]["state"], "working")

    def test_nothing_a_registered_factory_owns_is_written(self):
        self.assertEqual(self.m.snapshot(self.m.real, self.m.dispatch), self.before)


class Removed(unittest.TestCase):

    def setUp(self):
        self.m = Machine(self.addCleanup)
        self.marker = self.m.make(free_port())
        config = factory_config.load(self.marker["config"])
        slug = self.marker["slug"]
        m = self.m
        # what a run of the rehearsal leaves outside its folder, and the same for the real factory beside it
        self.its = [os.path.join(m.tmp, "state", slug + "-drain"), os.path.join(m.tmp, "state", slug + "-monitor"),
                    os.path.join(m.tmp, "run", slug + "-monitor"),
                    os.path.join(m.tmp, "home", ".claude", "projects", factory_config.slug_of(config.vault_dir)),
                    os.path.join(m.tmp, "home", ".claude", "projects", factory_config.slug_of(     # v21.6
                        os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "check"))),
                    os.path.join(m.tmp, "home", ".claude", "projects",
                                 factory_config.slug_of(config.at_root(config.agents[rehearsal.TRADE]["dir"]))),
                    os.path.join(m.tmp, "home", "miniconda3", "envs", config.naming["env_prefix"] + rehearsal.TRADE + "__1"),    # v2.0.0
                    os.path.join(m.dispatch, "githooks", slug)]
        self.others = [os.path.join(m.tmp, "home", "miniconda3", "envs", "realfac_%s__1" % rehearsal.TRADE),
                       os.path.join(m.tmp, "state", m.real_slug + "-drain"),
                       os.path.join(m.tmp, "state", m.real_slug + "-monitor"),
                       os.path.join(m.tmp, "home", ".claude", "projects", factory_config.slug_of(m.real)),
                       os.path.join(m.dispatch, "githooks", m.real_slug), os.path.join(m.tmp, "beside")]
        for d in self.its + self.others:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "f"), "w") as h:
                h.write("x")
        with open(m.registry) as h:
            data = json.load(h)
        data["factories"][slug] = {"root": self.marker["root"], "config": self.marker["config"]}
        with open(m.registry, "w") as h:
            json.dump(data, h)
        with open(m.sessions, "w") as h:
            h.write("rehearsal-vault\nrehearsal-workshop\nrehearsal-monitor\nrealfac-vault\nrealfac-monitor\n")

    def test_a_dry_run_changes_nothing(self):
        before = self.m.snapshot(self.m.tmp)
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rehearsal-workshop", r.stdout)
        self.assertNotIn("realfac", r.stdout)
        self.assertEqual(self.m.snapshot(self.m.tmp), before)
        self.assertFalse(os.path.exists(self.m.kills))

    def test_it_leaves_nothing_and_touches_nothing_else(self):
        others = self.m.snapshot(*self.others)
        real = self.m.snapshot(self.m.real)
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh, "--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.m.rh))
        self.assertEqual([p for p in self.its if os.path.exists(p)], [])
        with open(self.m.registry) as h:
            self.assertEqual(sorted(json.load(h)["factories"]), [self.m.real_slug])
        with open(self.m.kills) as h:
            self.assertEqual(sorted(h.read().split()), ["=rehearsal-monitor", "=rehearsal-vault",
                                                        "=rehearsal-workshop"])
        self.assertEqual(self.m.snapshot(*self.others), others)
        self.assertEqual(self.m.snapshot(self.m.real), real)

    def test_a_folder_it_did_not_make_is_refused(self):
        os.remove(os.path.join(self.m.rh, rehearsal.MARKER))
        before = self.m.snapshot(self.m.tmp)
        r = self.m.factory("rehearsal", "remove", "--dir", self.m.rh, "--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("only a rehearsal that make made", r.stderr)
        self.assertEqual(self.m.snapshot(self.m.tmp), before)


class Read(unittest.TestCase):
    """The rows read off the rehearsal's own records: the board's moves and log, the loop's clears and the monitor's
    sessions; V20 addendum (A4): the pace's record of its holds and the monitor's subagent starts. The four the records
    cannot answer say so."""

    READABLE = ("kit", "clear", "loop", "denial", "planner", "pace", "probe", "charter", "halt")

    def setUp(self):
        self.m = Machine(self.addCleanup)
        self.marker = self.m.make(free_port())
        self.config = factory_config.load(self.marker["config"])

    def rows(self):
        return {k: found for k, _, _, found in rehearsal.read_rows(self.config)}

    def unnoted(self):
        """The make's own `factory` commands, run from an agent's folder in a Claude Code session, note this kit."""
        import kitseen
        try:
            os.remove(kitseen.path(self.config))
        except FileNotFoundError:
            pass

    def test_an_empty_record_reads_not_seen(self):
        self.unnoted()
        rows = self.rows()
        self.assertEqual([k for k, _, _ in rehearsal.ROWS], list(rows))
        for key, found in rows.items():
            if key == "kit":        # V20, the fourth review of #48: it names the agents with no note
                self.assertTrue(found.startswith("not seen: "), found)
            elif key in self.READABLE:
                self.assertEqual(found, "not seen", key)
            else:
                self.assertTrue(found.startswith("yours to see: "), (key, found))
        r = self.m.factory("rehearsal", "read", "--dir", self.m.rh)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("| not seen |"), 8, r.stdout)      # V20, the halt: its row; v19.7's charter

    def sample(self):
        """A rehearsal's day, written as its agents and the kit write it."""
        import board
        import copies
        import merging
        import theloop
        c, t = self.config, time.mktime(time.localtime()[:3] + (12, 0, 0, 0, 0, -1))   # noon: one day's events
        if t < time.time() + 60:        # after the make, which logs each order's making at the real clock: past noon,
            t = time.mktime(time.localtime(t + 86400)[:3] + (12, 0, 0, 0, 0, -1))  # tomorrow's, or the making follows
        trade, inspector = rehearsal.TRADE, c.inspector
        rec = board.load(c.vault_dir)
        first = sorted(oid for oid, o in rec.orders.items() if o["task"] == "p1-t1-workshop")
        other = sorted(oid for oid, o in rec.orders.items() if o["task"] == "p1-t2-workshop")

        def as_(who, *argv, at):
            if argv[0] == "rule":                   # v22.2 (K1): the inspector files an answer
                argv = answers.args(board, c.vault_dir, c.root, argv)
            board.run(list(argv), c, who, at, out=lambda *_: None)

        def its(oid):                               # v2.0.0 (part 3): the order's own copy
            return copies.path(c, board.load(c.vault_dir).orders[oid])

        def commit(oid):                            # v2.0.0 (K4): an order's commit stands on the repository as it was given
            subprocess.run(["git", "-C", its(oid), "-c", "user.name=x", "-c", "user.email=x@example.invalid",
                            "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "the order's work"], check=True,
                           capture_output=True)
            return copies.commit(its(oid))

        def write(oid, name, more, how="a"):
            with open(os.path.join(its(oid), name), how, encoding="utf-8") as h:
                h.write(more)
            subprocess.run(["git", "-C", its(oid), "add", name], check=True)

        # p1-t1-workshop: its tests, accepted; its code in the same session, confirmed; the session cleared; the next order
        for n, oid in enumerate(first):
            at = t + n * 300
            board.settle(c.vault_dir, at)
            as_(trade, "pick", oid, at=at + 10)
            if n == 0:                              # a test that waits for its code is merged: the suite is green meanwhile
                write(oid, "test_lighter.py", "import unittest\nimport pytest\nimport widgets\n\n\nclass Lighter(unittest.TestCase):\n"
                                              "    @pytest.mark.req('t1-r1')\n    def test_lighter(self):\n"
                                              "        self.assertEqual(widgets.lighter_than(1), [])\n")
                write(oid, "pending-requirements.txt", "t1-r1\n")
            elif n == 1:
                write(oid, "widgets.py", "\n\ndef lighter_than(grams):\n    return []\n")
                write(oid, "pending-requirements.txt", "", "w")
            as_(trade, "done", oid, "--commit", commit(oid), "--test", "t1-r1=test_widgets.py", at=at + 60)
            as_(inspector, "rule", oid, "confirm", at=at + 120)
            self.assertEqual(merging.work(c, "widgets", at + 130), [(oid, "merged")])      # the kit's, before the order after it opens
        theloop.record_clear(c, trade, "cleared", "%s confirmed" % first[1], t + 480)
        # p1-t2-workshop's tests: denied, and denied again past board.denials_before_stuck
        board.settle(c.vault_dir, t + 500)
        as_(trade, "pick", other[0], at=t + 540)
        for n in range(c.board["denials_before_stuck"] + 1):
            as_(trade, "done", other[0], "--commit", commit(other[0]), "--test", "t2-r1=test_gadgets.py",
                at=t + 600 + n * 60)
            as_(inspector, "rule", other[0], "deny", "--failed", "t2-r1", "the total of an empty list is not 0",
                at=t + 630 + n * 60)
        board.job_log(c.vault_dir, "start", "spec@0a1b2c3d", c.planner, t + 900)
        db = c.at_root(c.monitor["history_db"])
        os.makedirs(os.path.dirname(db), exist_ok=True)
        with sqlite3.connect(db) as h:
            h.execute("CREATE TABLE sessions(session TEXT PRIMARY KEY, agent TEXT NOT NULL, t0 REAL, start_size INTEGER)")
            h.execute("INSERT INTO sessions VALUES ('s-2', ?, ?, 20000)", (trade, t + 500))
            for n, stem in enumerate(sorted(set(c.agents) - {trade})):     # package 19: every agent's first session
                h.execute("INSERT INTO sessions VALUES (?, ?, ?, 20000)", ("s-first-%d" % n, stem, t + 20 + n))
        # V20 addendum (A4): the pace held while p1-t1-workshop's code order ran to its verdict, and lifted before p1-t2-workshop's pick;
        # `factory probe` measured every subagent definition
        self.hold(t + 330, t + 450)
        self.probes(t + 1000)
        self.halted(t + 1200, t + 1200 + 3600, calls=[t + 1100, t + 1200 + 300, t + 1200 + 3700])   # V20, the halt
        # the fourth review of #48: every agent's `factory` command ran this clone's kit
        import kitseen
        self.unnoted()
        for stem in c.agents:          # and the fifth: each agent's own shell finds this clone's `factory`
            kitseen.note(c, stem, t + 1100, finds=os.path.join(rehearsal.KIT, "bin", "factory"))
        return t

    def hold(self, start, lift=None):
        import fleetwatch
        holds = [{"t": start, "holding": True, "used": 40.0, "line": 39.5}]
        if lift is not None:
            holds.append({"t": lift, "holding": False, "used": 40.2, "line": 42.5})
        path = fleetwatch.pace_path(self.config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            json.dump({"holding": lift is None, "holds": holds}, h)

    def probes(self, t, unmeasured=()):
        import fleetprobe
        db = self.config.at_root(self.config.monitor["history_db"])
        os.makedirs(os.path.dirname(db), exist_ok=True)
        with sqlite3.connect(db) as h:
            h.execute("CREATE TABLE IF NOT EXISTS subagent_runs(key TEXT PRIMARY KEY, ord TEXT, agent TEXT, name TEXT, "
                      "model TEXT, t0 REAL, start_size INTEGER, probe INTEGER NOT NULL DEFAULT 0)")
            for n, (kind, name) in enumerate(fleetprobe.definitions()):
                size = None if "%s/%s" % (kind, name) in unmeasured else 9000 + n
                h.execute("INSERT INTO subagent_runs VALUES (?, '', ?, ?, 'haiku', ?, ?, 1)",
                          ("probe:%r:%s/%s" % (t + n, kind, name), kind, name, t + n, size))

    def halted(self, start, end, calls=()):
        """V20, the halt addendum: a halt from start to end, resumed (spans.jsonl), and a ledger minute with a model call
        at each time in calls."""
        import halt
        os.makedirs(halt.folder(self.config), exist_ok=True)
        with open(halt.path(self.config, halt.SPANS), "a") as h:
            h.write(json.dumps({"halted": halt.iso(start), "resumed": halt.iso(end), "why": None, "now": False}) + "\n")
        db = self.config.at_root(self.config.monitor["history_db"])
        os.makedirs(os.path.dirname(db), exist_ok=True)
        with sqlite3.connect(db) as h:
            h.execute("CREATE TABLE IF NOT EXISTS ledger(minute INTEGER NOT NULL, agent TEXT NOT NULL, calls INTEGER "
                      "NOT NULL DEFAULT 0)")
            for t in calls:
                h.execute("INSERT INTO ledger VALUES (?, ?, 1)", (int(t // 60), rehearsal.TRADE))

    def sessions(self, t, stems):
        db = self.config.at_root(self.config.monitor["history_db"])
        os.makedirs(os.path.dirname(db), exist_ok=True)
        with sqlite3.connect(db) as h:
            h.execute("CREATE TABLE IF NOT EXISTS sessions(session TEXT PRIMARY KEY, agent TEXT NOT NULL, t0 REAL, "
                      "start_size INTEGER)")
            for n, stem in enumerate(stems):
                h.execute("INSERT INTO sessions VALUES (?, ?, ?, 20000)", ("s-%d" % n, stem, t + n))

    def test_v19_7_s_charter_reads_seen_when_every_agent_started_on_it(self):
        """Package 19 (the first v20 addendum's A4, its v19.7 row): every agent's page imports this clone's charter for
        its type, that charter is the one v19.7 signed (docs/build/v19.7/files.sha256), and the agent has a session in
        the monitor's history. No upgrade note reaches an agent, and the row says so (OPEN.md)."""
        t = time.time()
        self.sessions(t, sorted(self.config.agents))
        row = self.rows()["charter"]
        self.assertTrue(row.startswith("seen %s" % time.strftime("%Y-%m-%d", time.localtime(t))), row)
        self.assertIn("no upgrade note reaches an agent", row)

    def test_an_agent_with_no_session_is_named(self):
        stems = sorted(self.config.agents)
        self.sessions(time.time(), stems[1:])
        row = self.rows()["charter"]
        self.assertTrue(row.startswith("not seen: "), row)
        self.assertIn(stems[0], row)

    def test_a_page_that_imports_another_charter_reads_seen_to_fail(self):
        import fleetagent
        stem = rehearsal.TRADE
        other = os.path.join(self.m.tmp, "an-old-charter.md")
        with open(other, "w") as h:
            h.write("# an older charter\n")
        page = fleetagent.page_path(self.config, stem)
        with open(page) as h:
            lines = h.read().splitlines(True)
        lines[0] = "@%s\n" % other
        with open(page, "w") as h:
            h.write("".join(lines))
        self.sessions(time.time(), sorted(self.config.agents))
        row = self.rows()["charter"]
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn(stem, row)
        self.assertIn(other, row)

    def test_a_charter_v19_7_did_not_sign_reads_seen_to_fail(self):
        signed = os.path.join(self.m.tmp, "files.sha256")
        with open(signed, "w") as h:
            h.write("%s  agents/trade/charter.md\n" % ("0" * 64))
        self.sessions(time.time(), sorted(self.config.agents))
        with mock.patch.object(rehearsal, "V19_7_SIGNED", signed):
            row = self.rows()["charter"]
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn("agents/trade/charter.md", row)

    def test_a_model_call_after_the_grace_reads_seen_to_fail(self):
        t = time.time()
        self.halted(t, t + 3600, calls=[t + 11 * 60])
        row = self.rows()["halt"]
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn(rehearsal.TRADE, row)

    def test_a_halt_shorter_than_an_hour_is_not_seen(self):
        t = time.time()
        self.halted(t, t + 1800)
        self.assertEqual(self.rows()["halt"], "not seen")

    def test_a_sample_record_reads_each_row_it_can(self):
        t = self.sample()
        day = time.strftime("%Y-%m-%d", time.localtime(t))
        rows = self.rows()
        import board
        orders = rehearsal.order_log(board.log_entries(self.config.vault_dir))
        for key in self.READABLE:
            self.assertTrue(rows[key].startswith("seen "), (key, rows[key], orders, rehearsal.clears(self.config)))
            self.assertIn(day, rows[key], key)
        for key in set(rows) - set(self.READABLE):
            self.assertTrue(rows[key].startswith("yours to see: "), key)

    def test_what_went_wrong_reads_seen_to_fail(self):
        import board
        import theloop
        c, t = self.config, time.time()
        theloop.record_clear(c, rehearsal.TRADE, "did not take", "wo confirmed", t)
        board.job_log(c.vault_dir, "start", "spec@0a1b2c3d", c.planner, t)
        board.job_log(c.vault_dir, "start", "spec@0a1b2c3d", c.planner, t + 60)
        rows = self.rows()
        self.assertTrue(rows["clear"].startswith("seen to fail"), rows["clear"])
        self.assertTrue(rows["planner"].startswith("seen to fail"), rows["planner"])
        self.assertIn("2 times", rows["planner"])

    def test_a_pick_during_a_hold_reads_seen_to_fail(self):
        """V20 addendum (A4): a new order picked while the pace held is the pace row failing."""
        import board
        c, t = self.config, time.time()
        new = sorted(oid for oid, o in board.load(c.vault_dir).orders.items() if o["task"] == "p1-t1-workshop")[0]
        self.hold(t)
        self.assertTrue(self.rows()["pace"].startswith("not seen"), self.rows()["pace"])
        board.settle(c.vault_dir, t + 5)
        board.run(["pick", new], c, rehearsal.TRADE, t + 10, out=lambda *_: None)
        row = self.rows()["pace"]
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn(new, row)

    def test_a_hold_lifted_by_a_hand_is_not_seen(self):
        """The owner's hand on the board between the hold and the next pick: picking did not resume by itself."""
        t = self.sample()
        import board
        board.idle(self.config.vault_dir, rehearsal.TRADE, "owner", t + 470)    # the owner's move on the board
        self.assertEqual(self.rows()["pace"], "not seen")

    def test_a_probe_that_measured_nothing_reads_seen_to_fail(self):
        import fleetprobe
        kind, name = fleetprobe.definitions()[0]
        self.probes(time.time(), unmeasured=("%s/%s" % (kind, name),))
        row = self.rows()["probe"]
        self.assertTrue(row.startswith("seen to fail"), row)
        self.assertIn("%s/%s" % (kind, name), row)


if __name__ == "__main__":
    unittest.main()
