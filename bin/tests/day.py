#!/usr/bin/env python3
"""V20 (K2): a simulated day through the watcher's own `turn()`, after the install, on the first factory's shape.

The factory (test_v20_install.Install: catchup.Running with its 21 crew repositories) installs v20 (`factory apply kit
v20 --yes`, the window's work, `factory verify`), goes down and comes up (`factory down`, `factory up`, with the fakes
catchup.up_fakes gives), and then lives a day: every STEP seconds of simulated time, one turn of the watcher's passes
(fleetwatch.turn, nothing of it replaced), then each agent's turn, played by a script that does what its charter says.

What stands in for the world outside the kit:

  tmux        a stand-in on PATH (watched.FAKE_TMUX, with display-message and kill-session): the sessions up are the
              ones the day says are up; every `send-keys -l` is a line typed into a session, read by its agent; every
              other call that is no read (send-keys without -l, new-session, respawn, kill) is recorded too
  claude      a stand-in on PATH that records each run of the CLI and answers nothing
  lanes       the monitor's history database: lanes_now with session ids (A7) and the collector's heartbeat, written
              before each turn from what each agent is doing; the millwright, outside the roster, has its pane
  starts      floor.session_start and floor.session_stop, recorded: a start is a fresh session with its line
  agents      Agent below: each reads the lines it is given, runs `factory board` as an agent does (its own folder,
              CLAUDECODE=1), files its letters, commits in its repositories, and ends its turn, idle registered or not

Every board command is the kit's own CLI, so the who-may table, the one-order-a-session rule and each form's checks
apply as they do in a session. Times: the board stamps the clock (behind the day's), the watcher reads the day's.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402
import watched as W  # noqa: E402
import session as S  # noqa: E402
import answers  # noqa: E402
import test_v20_install as V  # noqa: E402

C.real_kit_path()
import board  # noqa: E402
import names  # noqa: E402

MIN = 60.0
IN_FLIGHT = ["wo%d" % n for n in range(560, 567)]

# tmux's reads: every other call types, starts or ends something, and the halt's check counts it (the first review of #48,
# H-7, as the list of typists' scan knows the forms)
HALT_COUNTS = ("typed", "started", "tmux", "cli")    # the events the halt's check counts (in_the_halt)
TMUX_READS = ("has-session", "list-sessions", "list-windows", "list-panes", "list-clients", "list-buffers",
              "display-message", "display", "capture-pane", "show-options", "show-window-options", "show-environment",
              "show-buffer")


def form(call):
    """A tmux call's form: its verb and options, with what it names and types left out (a /clear is a form of its own:
    the stand-in stamps a new session at one)."""
    out, after = [], None
    for a in call:
        out.append("..." if after in ("-t", "-l", "-s") and a != "/clear" else a if not a.startswith("#{") else "#{}")
        after = a
    return " ".join(out)


# v22.1 (K2): every form of tmux call a day makes; test_v22_1_standins.py plays each on the stand-in in this process and as
# a program, and test_v20_day.py fails when a day makes one that is not here
DAYS_CALLS = {"list-sessions -F #{}", "capture-pane -e -J -p -t ...", "has-session -t ...", "list-clients -t ... -F #{}",
              "send-keys -t ... Enter", "display-message -p -t ... #{}", "send-keys -t ... -l ...",
              "send-keys -t ... -l /clear", "list-panes -a -F #{}"}
FAKE_CLAUDE = r'''#!/usr/bin/env python3
# a stand-in (standins.py): it may run inside the test that wrote it
import json, os, sys
with open(os.environ["FAKE_CLAUDE_LOG"], "a") as h:
    h.write(json.dumps(sys.argv[1:]) + "\n")
'''
FAKE_TMUX = r'''#!/usr/bin/env python3
# a stand-in (standins.py): it may run inside the test that wrote it
import json, os, sys, time
a = sys.argv[1:]
with open(os.environ["FAKE_TMUX_LOG"], "a") as h:
    h.write(json.dumps(a) + "\n")
try:
    with open(os.environ["FAKE_TMUX_UP"]) as h:
        up = h.read().split()
except OSError:
    up = []
def target():
    return a[a.index("-t") + 1].lstrip("=").rstrip(":")
if a[:1] == ["list-sessions"]:
    print("\n".join(up))
    sys.exit(0)
if a[:1] == ["has-session"]:
    sys.exit(0 if target() in up else 1)
#BOX
if a[:1] == ["send-keys"]:
    sys.exit(0 if target() in up else 1)
if a[:1] == ["display-message"]:
    try:
        with open(os.environ["FAKE_TMUX_ACTIVITY"]) as h:
            seen = json.load(h)
    except (OSError, ValueError):
        seen = {}
    if target() in up and target() in seen:
        print(int(seen[target()]))
        sys.exit(0)
    sys.exit(1)
if a[:1] == ["kill-session"]:
    sys.exit(0 if target() in up else 1)
sys.exit(1)
'''.replace("#BOX\n", W.BOX_STUB)


class Agent:
    """One agent's session as the day sees it: up or not, its session id, working or idle, what it was told."""

    def __init__(self, stem, kind):
        self.stem, self.kind = stem, kind
        self.up = False
        self.session = None
        self.t0 = None
        self.state = "idle"
        self.ctx = 60000
        self.last_call = None
        self.lines = []                 # what it was given this turn, unread
        self.next = None                # the rest of the work it began, done on its next turn
        self.registers_idle = True
        self.n = 0

    def begin(self, now):
        self.n += 1
        self.session = "%s-s%d" % (self.stem, self.n)
        self.t0 = now
        self.ctx = 20000
        self.last_call = now
        self.state = "idle"
        self.next = None
        self.lines = []


class Day(V.Install):
    """The install, then the day. Subclasses: AT_REST (the shape with no order in flight)."""

    AT_REST = False
    WEEK_USED = None                # V20 addendum (A3): the week's reading at the install, three days before its reset
    WEEK_LEFT = 3 * 86400.0
    STEP = 10 * MIN
    HOURS = 24
    DENY = "wo561"                # the one order the inspector denies, once
    RESTART_AT = 6 * 60             # minutes into the day the owner restarts a room (`factory restart`)
    RESTARTED = "builders"
    NEVER_IDLE = ("dyers",)         # a room that never registers idle: its lane alone says its turn is over
    ENDING = {"readers": "ask", "carvers": "wait", "weavers": "run", "smiths": "stuck"}   # a room's first ending
    HALT_AT = 12 * 60               # V20, the halt addendum: minutes into the day the owner runs `factory halt`
    HALT_FOR = 60                   # ... and `factory resume` this many minutes later

    def setUp(self):
        super().setUp()
        if self.AT_REST:
            self.to_rest()
        for i in range(10):                 # the first factory's ten letters for the millwright
            self.letter("issues", "2026-11-2%d-%s-a-fault-%d.md" % (i % 8, C.ROOMS[i % 7], i),
                        [("From", C.ROOMS[i % 7]), ("To", "issues"), ("Asking for", "a fix in your repo")],
                        hours_ago=10 + i)
        if self.WEEK_USED is not None:
            self.mid_week()
        self.install_out = self.install()
        if self.WEEK_USED is not None:      # v2.0.0 (K6): as a factory's first install, which this walk is not, takes it
            import fleetwatch
            fleetwatch.pace_anchor(self.config(), time.time())
            self.config_cache = None
        self.letter("planner", "2026-12-01-builders-a-question-for-the-planner.md",     # a letter in every mailbox
                    [("From", "builders"), ("To", "planner"), ("Asking for", "a reply")], hours_ago=1)
        self.accepted_in_git()
        self.flight = {oid: dict(o) for oid, o in board.load(self.P("vault")).orders.items()}
        self.up_fakes()
        self.factory_down_out = self.factory_up("down")
        self.factory_up_out = self.factory_up("up")
        self.watch_fakes()
        self.config_cache = None

    def accepted_in_git(self):
        """v2.0.0 (K4): the record names the tests commits its shape invented; each is its room's own newest one instead."""
        with board.locked(self.P("vault")):
            rec, changed = board.load(self.P("vault")), []
            for o in rec.orders.values():
                named = [(o[k], c) for k, c in (("frozen", "commit"), ("report", "commit"), ("commits", "tests")) if (o.get(k) or {}).get(c)]
                if named:
                    got = subprocess.run(["git", "-C", self.repo_in(o["agent"], o.get("task")), "rev-parse", "--verify", "--quiet", "HEAD"],
                                         capture_output=True, text=True)
                    sha = got.stdout.strip() if got.returncode == 0 else self.commit_in(o["agent"], "its first commit", o.get("task"))
                    for part, key in named:
                        part[key] = sha
                    changed.append(("orders", o))
            if changed:
                board._save_many(self.P("vault"), rec, changed, "test", time.time(), "set", {})

    # ------------------------------------------------------------ installed mid-week (V20 addendum, A3)
    def mid_week(self):
        """The meter as the status line's writer keeps it: the weekly limit at WEEK_USED, its reset WEEK_LEFT away, read
        a minute before the install; the gate open."""
        week = {"used_percentage": float(self.WEEK_USED), "resets_at": time.time() + self.WEEK_LEFT,
                "observed_at": time.time() - 60}
        self.week = week
        with open(self.P("usage/meter.json"), "w") as h:
            json.dump(dict(week, limits={"seven_day": week}), h)

    # ------------------------------------------------------------ the shape at rest
    def to_rest(self):
        """No order in flight: the work orders' letters and their done reports gone to handled/ as finished, their
        tasks done; no verdict awaited; the rerun withdrawn."""
        for d, _, files in os.walk(self.P("correspondence")):
            for n in files:
                if re.search(r"wo56\d", n) and "/handled" not in d and not d.endswith("/runs"):
                    os.makedirs(os.path.join(d, "handled"), exist_ok=True)
                    os.rename(os.path.join(d, n), os.path.join(d, "handled", n))
        for n in os.listdir(self.P("correspondence/runs")):
            if n.endswith(".md"):
                os.makedirs(self.P("correspondence/runs/withdrawn"), exist_ok=True)
                os.rename(self.P("correspondence/runs/" + n), self.P("correspondence/runs/withdrawn/" + n))
        for n in range(560, 567):
            for d, _, files in os.walk(self.P("correspondence")):
                for name in files:
                    if "wo%d" % n in name:
                        os.remove(os.path.join(d, name))

    # ------------------------------------------------------------ the world outside the kit
    def watch_fakes(self):
        with open(self.toml, encoding="utf-8") as h:
            text = h.read()
        if "[places]" not in text:                # v2.0.0 (part 4): the day is one of one order in work an agent; its agents start no subagent
            with open(self.toml, "a", encoding="utf-8") as h:
                h.write("\n[places]\nmost = 0\n")
        fake = os.path.join(self.root, "watchbin")
        os.makedirs(fake, exist_ok=True)
        for name, text in (("tmux", FAKE_TMUX), ("claude", FAKE_CLAUDE)):
            with open(os.path.join(fake, name), "w") as h:
                h.write(text)
            os.chmod(os.path.join(fake, name), 0o755)
        self.claude_log = os.path.join(self.root, "claude.log")
        self.claude_read = 0
        self.tmux_log = os.path.join(self.root, "tmux.log")
        self.tmux_up = os.path.join(self.root, "tmux.up")
        self.tmux_seen = os.path.join(self.root, "tmux.activity")
        saved = {k: os.environ.get(k) for k in ("PATH", "FAKE_TMUX_LOG", "FAKE_TMUX_UP", "FAKE_TMUX_ACTIVITY", "FAKE_CLAUDE_LOG",
                                                "FACTORY_TOML", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "FAKE_TMUX_STAMPS",
                                                "FAKE_TMUX_PREFIX", "FACTORY_TEST_TYPIST_PAUSE", "FAKE_TMUX_CLOCK")}

        def restore():
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ["PATH"] = fake + os.pathsep + os.environ.get("PATH", "")
        os.environ.update(FAKE_TMUX_LOG=self.tmux_log, FAKE_TMUX_UP=self.tmux_up, FAKE_TMUX_ACTIVITY=self.tmux_seen,
                          FAKE_CLAUDE_LOG=self.claude_log,
                          FACTORY_TOML=self.toml,     # the day's own state, never the user's
                          XDG_STATE_HOME=os.path.join(self.root, "state"), XDG_RUNTIME_DIR=os.path.join(self.root, "run"))
        os.environ.update(W.box_env(self.config()))       # v20.3 (K1): the box read back, the new session stamped
        self.clock = os.path.join(self.root, "tmux.clock")  # ... at the day's time, not the machine's
        os.environ["FAKE_TMUX_CLOCK"] = self.clock
        import fleetwatch
        import floor
        self.fleetwatch, self.floor = fleetwatch, floor
        old = (floor.session_start, floor.session_stop)
        self.addCleanup(lambda: (setattr(floor, "session_start", old[0]), setattr(floor, "session_stop", old[1])))
        self.events = []                # (now, what, stem, text): started, stopped, typed
        floor.session_start = lambda config, stem, prompt, model=None, asked=None: self.events.append(
            [self.now, "started", stem, prompt])
        floor.session_stop = lambda config, stem: self.events.append([self.now, "stopped", stem, None])
        config = self.config()
        self.agents = {s: Agent(s, a["type"]) for s, a in config.agents.items()}
        self.started_by_up = sorted(s for s in config.agents if config.session(s) in self.sessions())
        for stem in self.started_by_up:
            self.agents[stem].up = True
            self.agents[stem].begin(self.T_UP)
        for stem in self.NEVER_IDLE:
            self.agents[stem].registers_idle = False
        self.tmux_read = 0

    @property
    def T_UP(self):
        return getattr(self, "_t_up", None) or self.__dict__.setdefault("_t_up", time.time() + 60)

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    # ------------------------------------------------------------ one turn
    def write_lanes(self, config, now):
        path = self.fleetwatch.fresh().history_db(config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            os.remove(path)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT)")
        con.execute("INSERT INTO meta VALUES ('beat', ?)", (str(now),))
        con.execute("CREATE TABLE lanes_now(id TEXT PRIMARY KEY, kind TEXT, parent TEXT, state TEXT, "
                    "context_tokens INTEGER, last_call REAL, t REAL, session TEXT, session_t0 REAL)")
        seen = {}
        for stem, a in sorted(self.agents.items()):
            if not a.up:
                continue
            if a.kind == "millwright":                     # outside the roster: its pane, printing while it works
                seen[config.session(stem)] = now if a.state == "working" else (a.last_call or now)
                if a.state == "working":
                    self.stamp(config, stem, "turn-worked", now)   # its tools ran (record.py's stamp)
                continue
            con.execute("INSERT INTO lanes_now VALUES (?,?,?,?,?,?,?,?,?)",
                        (stem, "agent", None, a.state, a.ctx, a.last_call or now, now, a.session, a.t0))
        con.commit()
        con.close()
        with open(self.tmux_seen, "w") as h:
            json.dump(seen, h)
        with open(self.tmux_up, "w") as h:
            h.write("\n".join(config.session(s) for s, a in sorted(self.agents.items()) if a.up) + "\n")
        for stem, a in self.agents.items():            # the Stop hook's stamp: its turn ended when it went idle
            if a.kind == "millwright" and a.up and a.state == "idle":
                self.stamp(config, stem, "turn-ended", a.last_call or now)

    def stamp(self, config, stem, what, t):
        sys.path.insert(0, os.path.join(C.T.KIT, "hooks", "drain_inbox"))
        import drain_settings
        d = drain_settings.state_dir(config.drain["state_dir"])
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "%s.%s" % (stem, what))
        with open(p, "w"):
            pass
        os.utime(p, (t, t))

    def typed_since(self, config, others=None):
        """[(stem, line)] typed (`send-keys -l`) since the last reading; every other tmux call that is no read goes to
        others, [(stem or the target, [the call])]."""
        by_session = {config.session(s): s for s in config.agents}
        out = []
        try:
            with open(self.tmux_log) as h:
                h.seek(self.tmux_read)
                for raw in h:
                    a = json.loads(raw)
                    t = a[a.index("-t") + 1].lstrip("=").rstrip(":") if "-t" in a[:-1] else None
                    if a[:1] == ["send-keys"] and "-l" in a:
                        out.append((by_session.get(t, t), a[a.index("-l") + 1]))
                    elif others is not None and a[:1] and a[0] not in TMUX_READS:
                        others.append((by_session.get(t, t), a))
                self.tmux_read = h.tell()
        except OSError:
            pass
        return out

    def ran_since(self):
        """[[the arguments]] of each run of the CLI (the claude stand-in) since the last reading."""
        out = []
        try:
            with open(self.claude_log) as h:
                h.seek(self.claude_read)
                out = [json.loads(raw) for raw in h]
                self.claude_read = h.tell()
        except OSError:
            pass
        return out

    def record_outside(self, config, now, states):
        """What the watcher's turn did to the world outside the kit, as the day's events: typed, the other tmux calls
        that are no read (tmux), and each run of the CLI (cli)."""
        others = []
        for stem, keys in self.typed_since(config, others):
            self.events.append([now, "typed", stem, keys, states.get(stem)])
        for stem, call in others:
            self.events.append([now, "tmux", stem, call, states.get(stem)])
        for argv in self.ran_since():
            self.events.append([now, "cli", None, argv, None])

    def turn(self, now):
        self.now, self.tick = now, 0
        with open(self.clock, "w") as h:
            h.write(repr(float(now)))
        config = self.config()
        self.write_lanes(config, now)
        states = {s: (a.up, a.state, a.session) for s, a in self.agents.items()}
        got = dict(self.fleetwatch.turn(config, now))
        self.turns.append((now, got))
        self.record_outside(config, now, states)
        for e in self.events:
            if e[0] != now or e[1] not in ("started", "stopped", "typed"):
                continue
            a = self.agents.get(e[2])
            if a is None:
                continue
            if e[1] == "started":
                a.up = True
                a.begin(now)
                a.lines.append(e[3])
            elif e[1] == "stopped":
                a.up = False
                a.state = "idle"
                a.next = None
            elif e[1] == "typed":
                if e[3] == "/clear":
                    a.begin(now)
                else:
                    a.lines.append(e[3])
        findings = [dict(f) for f in self.floor.findings(config)]
        self.findings_seen.append((now, findings))
        import theloop
        rec = board.load(config.vault_dir)
        for f in findings:
            self.causes.append((now, f.get("letter"), json.dumps(f.get("cause"), sort_keys=True),
                                self.cause_holds(config, rec, f)))
        here = {e[2] for e in self.events if e[0] == now and e[1] in ("started", "typed", "restarted")}
        for stem, a in sorted(self.agents.items()):
            if a.kind not in theloop.LIST_TYPES:
                continue
            waits = any(o.get("agent") == stem and o["status"] == "reported" for o in rec.orders.values())
            named = any(f.get("letter") == stem or ("%s " % stem) in str(f.get("what")) for f in findings)
            self.standing.append((now, stem, a.up, a.state, bool(theloop.work_on_list(config, rec, stem)), waits,
                                  stem in here or named))
        for stem in sorted(self.agents):
            self.act(config, self.agents[stem], now)

    def run_day(self):
        self.turns, self.findings_seen, self.acts, self.refused = [], [], [], []
        self.denied, self.ended_once, self.standing, self.causes = False, set(), [], []
        self.worked, self.halt_t, self.resume_t, self.halt_said, self.resume_said = [], None, None, [], []
        start = self.T_UP
        steps = int(self.HOURS * 3600 / self.STEP)
        import halt
        saved = os.environ.pop("CLAUDECODE", None)    # the owner's own shell: the halt's functions refuse an agent's (H-1)
        if saved is not None:
            self.addCleanup(os.environ.__setitem__, "CLAUDECODE", saved)
        for i in range(steps):
            now = start + i * self.STEP
            if self.HALT_AT is not None and abs((now - start) - self.HALT_AT * 60) < self.STEP / 2:
                self.halt_t = now                         # the owner's `factory halt`, from his own shell
                self.halt_said = halt.halt_factory(self.config(), now, why="the day's halt at noon")
            if self.halt_t is not None and abs((now - start) - (self.HALT_AT + self.HALT_FOR) * 60) < self.STEP / 2:
                self.resume_t = now                       # ... and his `factory resume`
                self.resume_said = halt.resume_factory(self.config(), now)
            if self.RESTARTED and abs((now - start) - self.RESTART_AT * 60) < self.STEP / 2:
                a = self.agents[self.RESTARTED]           # the owner's `factory restart`: a clean session, no line
                self.events.append([now, "restarted", a.stem, None])
                a.up = True
                a.begin(now)
            self.turn(now)
        self.end = start + steps * self.STEP

    # ------------------------------------------------------------ the agents
    def board_cmd(self, stem, *args):
        config = self.config()
        where = config.at_root(config.agents[stem]["dir"])
        self.tick += 1                  # each command a second after the one before, inside the turn
        if args[:1] == ("rule",) and "--answer" not in args:       # v22.2 (K1): the inspector files an answer
            args = answers.args(board, self.P("vault"), self.root, args)
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        env.pop("CLAUDE_PROJECT_DIR", None)
        # v20.3 (K3): run in the agent's session, a stand-in CLI started in its folder (session.py), on the day's clock:
        # the board stamps what time.time() says, and the watcher reads the day's
        r = S.factory(["board"] + list(args), where, env, now=self.now + self.tick)
        self.acts.append((self.now, stem, list(args), r.returncode, (r.stdout + r.stderr).strip()[-400:]))
        if r.returncode != 0:
            self.refused.append((self.now, stem, list(args), (r.stdout + r.stderr).strip()[-400:]))
        return r.returncode, r.stdout + r.stderr

    def repo_in(self, stem, task):
        """The repository of a room's order: its task's space (v2.0.0, part 2)."""
        space = self.config().spaces.get(((board.load(self.P("vault")).tasks.get(task) or {}).get("front") or {}).get("component")) or {}
        repo = space.get("dir") or self.P("%s/api" % stem)
        return repo if os.path.isdir(repo) else self.P(C.DIRS.get(stem, stem))

    def commit_in(self, stem, what, task=None):
        repo = self.repo_in(stem, task)
        with open(os.path.join(repo, "WORK.md"), "a") as h:
            h.write("%s\n" % what)
        g = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(g + ["add", "WORK.md"], capture_output=True)
        subprocess.run(g + ["commit", "-q", "-m", what], capture_output=True)
        return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def my_work(self, config, stem):
        import theloop
        return theloop.work_on_list(config, board.load(config.vault_dir), stem)

    def act(self, config, a, now):
        if not a.up:
            return
        if a.next is not None or a.lines:     # a turn: the session's model is called (the halt's check reads these)
            self.worked.append((now, a.stem))
        if a.next is not None:
            step, a.next = a.next, None
            step()
            self.end_turn(config, a, now)
            return
        if not a.lines:
            return
        a.lines = []
        a.state = "working"
        a.last_call = now
        a.ctx += 5000
        if a.kind == "planner":
            self.plan(config, a, now)
            return
        work = self.my_work(config, a.stem)
        if not work:
            self.end_turn(config, a, now)
            return
        o = work[0]
        if a.kind == "inspector" and o["status"] == "reported" and o.get("agent") != a.stem:
            self.rule(a, o)
            self.end_turn(config, a, now)
            return
        if o["status"] == "open":
            code, _ = self.board_cmd(a.stem, "pick", o["id"])
            if code != 0:
                self.end_turn(config, a, now)
                return
        a.next = lambda: self.finish(config, a, o["id"])     # the work takes it into its next turn

    def end_turn(self, config, a, now):
        a.state = "idle"
        a.last_call = now
        if not a.registers_idle or a.next is not None:
            return
        rec = board.load(config.vault_dir)
        mine = [o for o in rec.orders.values() if o.get("agent") == a.stem and o["status"] in ("picked", "reported")]
        if mine or self.my_work(config, a.stem):
            return
        if a.kind == "vault":                 # its housekeeping: a letter the kit wrote is no order, and is filed once read
            import theloop
            box = os.path.join(config.correspondence, config.mailbox(a.stem))
            for n in sorted(os.listdir(box)):
                if n.endswith(".md") and theloop.letter_sender(os.path.join(box, n)) in ("factory", "kit"):
                    os.makedirs(os.path.join(box, "handled"), exist_ok=True)
                    os.rename(os.path.join(box, n), os.path.join(box, "handled", n))
        if a.kind in ("room", "inspector", "vault", "millwright"):
            self.board_cmd(a.stem, "idle", a.stem)

    def finish(self, config, a, oid):
        rec = board.load(config.vault_dir)
        o = rec.orders.get(oid)
        if o is None or o.get("agent") != a.stem or o["status"] != "picked":
            return
        kind = o.get("kind")
        if kind in ("mail", "issue"):
            src = os.path.join(config.correspondence, o["letter"])
            if os.path.exists(src):
                dest = os.path.join(os.path.dirname(src), "handled", os.path.basename(src))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                os.rename(src, dest)
            return
        if kind == "question":
            self.board_cmd(a.stem, "answer", o["question"], "Use the fixture the order names.")
            return
        if kind == "merge":
            self.board_cmd(a.stem, "checked", oid, o.get("commit") or "")
            return
        task = o.get("task")
        reqs = [r["id"] for r in board.requirements(rec.tasks[task])] if task in rec.tasks else []
        ending = self.ENDING.get(a.stem) if a.stem not in self.ended_once else None
        if ending:
            self.ended_once.add(a.stem)
        if ending == "ask":
            to = config.inspector if a.kind == "room" else config.vault_stem
            self.board_cmd(a.stem, "ask", oid, "--to", to, "--question", "Which fixture does the order mean?",
                           "--where", "the order's second requirement")
            return
        if ending == "stuck":
            self.board_cmd(a.stem, "stuck", oid, "--where", "the build of the order's tests",
                           "--why", "the toolchain the order names is not installed")
            return
        if ending == "wait":
            others = sorted(x["id"] for x in rec.orders.values() if x["id"] != oid and x["status"] in ("open", "picked")
                            and not x.get("kind") and x.get("agent") != a.stem)
            if others:
                self.board_cmd(a.stem, "wait", oid, "--on", others[0], "--where", "the shared fixture %s makes" % others[0])
                return
        if ending == "run":
            self.board_cmd(a.stem, "run", oid, "--command", "make test", "--why", "the suite needs the device",
                           "--where", "the order's tests", "--cwd", self.P("%s/api" % a.stem), "--user", "kit",
                           "--changes", "nothing", "--undo", "nothing", "--batch", "fix")
            return
        sha = self.commit_in(a.stem, "%s %s" % (oid, task), task)
        args = ["done", oid, "--commit", sha]
        for r in (o.get("covers") or []):
            args += ["--test", "%s=test_%s" % (r, r.replace("-", "_"))]
        self.board_cmd(a.stem, *args)

    def rule(self, a, o):
        rec = board.load(self.P("vault"))
        if o["id"] == self.DENY and not self.denied:
            self.denied = True
            reqs = list(o.get("covers") or []) or [r["id"] for r in board.requirements(rec.tasks[o["task"]])][:1]
            self.board_cmd(a.stem, "rule", o["id"], "deny", "--failed", ",".join(reqs) or "none",
                           "the tests do not cover the second case")
            return
        self.board_cmd(a.stem, "rule", o["id"], "confirm")

    def plan(self, config, a, now):
        """The planner's session: the one job the kit started it for (its start line names it; here, read from the
        floor's record of it). Orders for a task nearing opening: a tests order and a code order after it, to the
        task's owner, each covering the task's requirements; a stuck order: its replacement, the stuck one withdrawn; a phase or a
        spec change: a gap for what it cannot plan. Then `factory board idle planner`."""
        job = (self.floor.read(config).get("planner") or {}).get("job") or {}
        rec = board.load(config.vault_dir)
        kind = job.get("kind")
        if kind in ("orders", "stuck") and job.get("task") in rec.tasks:
            task = job["task"]
            covers = ",".join(r["id"] for r in board.requirements(rec.tasks[task]))
            args = ["add", "order", task, "build-its-part"] + (["--covers", covers] if covers else [])
            code, said = self.board_cmd(a.stem, *args)          # the tests order and the code order after it
            m = re.search(r"(?:p\d+[a-z]?-t\d+-)?wo\d+(?:-[a-z0-9]+)+", said)
            if code == 0 and m and kind == "stuck":
                self.board_cmd(a.stem, "withdraw", job["order"], "--replaced-by", m.group(0))
        elif kind == "phase":
            self.board_cmd(a.stem, "gap", "add", job["phase"], "goal", "the phase's goals wait on the spec's words")
        self.board_cmd(a.stem, "idle", a.stem)
        a.state = "idle"
        a.last_call = now


    # ------------------------------------------------------------ what must hold at the end of the day
    def in_flight(self):
        """The orders in flight at the install, by their full names."""
        return [oid for oid in self.flight if names.short(oid) in IN_FLIGHT]

    def flight_not_ended(self):
        """Each order in flight at the install that has neither reached an ending (done, stuck, withdrawn) nor is held
        on a named link; and each that changed hands. -> [what]."""
        rec = board.load(self.P("vault"))
        bad = []
        for oid in self.in_flight():
            o = rec.orders[oid]
            held = o["status"] == "held" and bool(board.unresolved(rec, o))
            if o["status"] not in ("done", "stuck", "withdrawn") and not held:
                bad.append("%s %s (%s)" % (oid, o["status"], o.get("links")))
            if o.get("agent") != self.flight[oid].get("agent"):
                bad.append("%s went from %s to %s" % (oid, self.flight[oid].get("agent"), o.get("agent")))
        return bad

    def told(self):
        """[(type, stem, line)] each line naming work an agent was given: a start's line, a line typed (no clear)."""
        config = self.config()
        out = []
        for e in self.events:
            if e[1] in ("started", "typed") and e[3] and e[3] != "/clear" and e[2] in config.agents:
                out.append((config.agents[e[2]]["type"], e[2], e[3]))
        return out

    def told_twice(self):
        """Each line typed twice into one session: [(stem, session, line)]."""
        seen, out = set(), []
        for e in self.events:
            if e[1] != "typed" or e[3] == "/clear" or len(e) < 5 or not e[4]:
                continue
            key = (e[2], e[4][2], e[3])
            if key in seen and key not in out:
                out.append(key)
            seen.add(key)
        return out

    def sat(self, bound):
        """Each stretch an agent sat with work on its list, its session up and idle, not waiting for a verdict, with no
        line typed and no finding naming it, longer than bound seconds: [(stem, from, to)] in minutes into the day.
        V20: the halted span counts on no clock, this one included."""
        import halt
        out, since = [], {}
        for now, stem, up, state, work, waits, heard in self.standing:
            if not (up and work and state == "idle" and not waits) or heard:
                since.pop(stem, None)
                continue
            start = since.setdefault(stem, now)
            if halt.elapsed(self.config(), start, now) > bound and (not out or out[-1][0] != stem or out[-1][1] != (start - self.T_UP) / 60):
                out.append((stem, (start - self.T_UP) / 60, (now - self.T_UP) / 60))
        return out

    def in_the_halt(self):
        """V20, the halt addendum: from the end of the grace to the resume, each line typed, each session started and
        each turn worked (the model called): [(what, stem, minutes into the day)]. Typing and starting are counted
        from the halt itself: every form the list of typists' scan knows (the first review of #48, H-7): a line typed,
        any other tmux call that is no read (send-keys without -l, new-session, respawn, kill), a start for a job,
        and a run of the CLI."""
        grace = self.config().halt["grace_minutes"] * 60
        out = [(e[1], e[2], (e[0] - self.T_UP) / 60) for e in self.events
               if e[1] in HALT_COUNTS and self.halt_t <= e[0] < self.resume_t]
        out += [("worked", stem, (t - self.T_UP) / 60) for t, stem in self.worked
                if self.halt_t + grace < t < self.resume_t]
        return out

    def typed_into_working(self):
        """Each line typed into a session working an order, or into a session that is no agent's (the owner's)."""
        config = self.config()
        return [(e[2], (e[0] - self.T_UP) / 60, e[3][:80]) for e in self.events
                if e[1] == "typed" and (e[2] not in config.agents or (e[4] and e[4][1] == "working"))]

    def findings_by_cause(self):
        """{(letter, cause as text): (first seen, last seen, the words)} over the day."""
        out = {}
        for now, findings in self.findings_seen:
            for f in findings:
                key = (f.get("letter"), json.dumps(f.get("cause"), sort_keys=True))
                first = out.get(key, (now,))[0]
                out[key] = (first, now, f.get("what"))
        return out

    def cause_holds(self, config, rec, f):
        """Whether a finding's cause is there, read by the day itself from the record and the loop's state (never by
        floor.cause_stands, which is what is checked): True, False, or None for a kind the day has no reading of."""
        import theloop
        c = f.get("cause") or {}
        kind, stem = c.get("kind"), c.get("agent")
        if kind == "stopped":
            oid = c.get("order") or ""
            picked = [o["id"] for o in rec.orders.values() if o.get("agent") == stem and o["status"] == "picked"]
            if oid.startswith("told:"):
                return not picked and oid[5:] in [o["id"] for o in theloop.work_on_list(config, rec, stem)]
            return oid in picked
        if kind == "clear":
            return stem in (theloop.read_state(config).get("clear_failed") or [])
        if kind == "elsewhere":
            return bool(self.floor.left_elsewhere(config))
        if kind == "no lanes":
            return False                            # the day writes the lanes every turn
        if kind == "clear owed":
            return stem in (theloop.read_state(config).get("clears_owed") or {})
        if kind == "retired letters":               # the first-day faults brief (K8): letters at its mailbox's top
            box = os.path.join(config.correspondence, (config.retired.get(stem) or {}).get("mailbox") or stem)
            return os.path.isdir(box) and any(n.endswith(".md") for n in os.listdir(box))
        return None

    def stale(self):
        """Each finding that stood two turns running after the day read its cause gone, and each of a kind the day
        cannot read: [(letter, cause, minutes into the day, why)]."""
        out, gone = [], {}
        for now, letter, cause, holds in self.causes:
            key = (letter, cause)
            if holds is None:
                if key not in [(o[0], o[1]) for o in out]:
                    out.append((letter, cause, (now - self.T_UP) / 60, "a kind the day has no reading of"))
                continue
            if holds:
                gone.pop(key, None)
                continue
            gone[key] = gone.get(key, 0) + 1
            if gone[key] == 2:
                out.append((letter, cause, (now - self.T_UP) / 60, "its cause gone two turns"))
        return out
