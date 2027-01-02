#!/usr/bin/env python3
"""The second review of #44 (F1's lesson): a loop test goes through the watcher's own pass, not loop_pass called alone.

Watched is the loop's fixture (test_v19_2_loop.Loop) run through `fleetwatch.turn`, the passes the watcher runs every
two minutes after the fresh pass (runs, floor, loop, mail, open, morning), with nothing of the loop replaced:

  tmux        a stand-in on PATH that records each command and answers list-sessions and has-session from the
              sessions the test says are up; every `send-keys -l` is a line typed into a session
  lanes       the monitor's history database (its lanes_now table), written before each turn; with `session` and
              `session_t0` only when the test says the monitor writes them (A7)
  gate        the usage gate, open unless the test shuts it (fleetwatch.gate_is_shut, as test_fleetwatch's OncePass)
  start       floor.session_start, recorded (it would run factory-up)
"""
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import standins  # noqa: E402
import test_v19_2_loop as L  # noqa: E402

standins.use()               # v22.1 (K2): the stand-in tmux below answers in this process

NOW, MIN = L.NOW, L.MIN
CONFIG = ('\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'      # test_v19_2_loop.Loop's
          '\n[board.may]\nroom = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n')

# v20.3 (K1): the one sender reads the input box back and waits for the new session after /clear. The stand-in shows an
# empty box always, says nobody is attached, and stamps the new session (record.py's SessionStart stamp) when /clear is
# typed, in FAKE_TMUX_STAMPS for a session named FAKE_TMUX_PREFIX + the agent.
BOX_STUB = r'''if a[:1] == ["capture-pane"]:
    print("\u2500" * 40 + "\n\u276f \n" + "\u2500" * 40 + "\n  ? for shortcuts")
    sys.exit(0)
if a[:1] == ["list-clients"]:
    sys.exit(0)
if a[:1] == ["send-keys"] and "-l" in a and a[a.index("-l") + 1] == "/clear" and os.environ.get("FAKE_TMUX_STAMPS"):
    _s = a[a.index("-t") + 1].lstrip("=").rstrip(":")
    _p = os.environ.get("FAKE_TMUX_PREFIX", "")
    if _s.startswith(_p):
        os.makedirs(os.environ["FAKE_TMUX_STAMPS"], exist_ok=True)
        with open(os.path.join(os.environ["FAKE_TMUX_STAMPS"], _s[len(_p):] + ".session-started"), "a"):
            pass
        _t = None                    # the day's own clock, when it keeps one (day.py): the stamp at its time
        if os.environ.get("FAKE_TMUX_CLOCK") and os.path.exists(os.environ["FAKE_TMUX_CLOCK"]):
            with open(os.environ["FAKE_TMUX_CLOCK"]) as h:
                _t = float(h.read())
        os.utime(os.path.join(os.environ["FAKE_TMUX_STAMPS"], _s[len(_p):] + ".session-started"),
                 (_t, _t) if _t else None)
'''


def box_env(config):
    """The environment the stand-in tmux needs to stamp a new session: the drain's state folder and the prefix."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "drain_inbox"))
    import drain_settings
    return {"FAKE_TMUX_STAMPS": drain_settings.state_dir(config.drain["state_dir"]),
            "FAKE_TMUX_PREFIX": config.session("x")[:-1], "FACTORY_TEST_TYPIST_PAUSE": "0.001"}


FAKE_TMUX = r'''#!/usr/bin/env python3
# a stand-in (standins.py): it may run inside the test that wrote it
import json, os, sys
a = sys.argv[1:]
with open(os.environ["FAKE_TMUX_LOG"], "a") as h:
    h.write(json.dumps(a) + "\n")
try:
    with open(os.environ["FAKE_TMUX_UP"]) as h:
        up = h.read().split()
except OSError:
    up = []
if a[:1] == ["list-sessions"]:
    print("\n".join(up))
    sys.exit(0)
if a[:1] == ["has-session"]:
    sys.exit(0 if a[a.index("-t") + 1].lstrip("=") in up else 1)
#BOX
if a[:1] == ["send-keys"]:
    sys.exit(0 if a[a.index("-t") + 1].rstrip(":") in up else 1)
sys.exit(1)
'''.replace("#BOX\n", BOX_STUB)


class Watched(L.Loop):
    sessions = False          # A7: whether the monitor's lanes_now has the session columns
    stamps = True             # v20.3 (K1): whether a /clear typed begins a new session (record.py's stamp)

    def setUp(self):
        super().setUp()
        fake = os.path.join(self.root, "fakebin")
        os.makedirs(fake, exist_ok=True)
        with open(os.path.join(fake, "tmux"), "w") as h:
            h.write(FAKE_TMUX)
        os.chmod(os.path.join(fake, "tmux"), 0o755)
        self.tmux_log = os.path.join(self.root, "tmux.log")
        self.tmux_up = os.path.join(self.root, "tmux.up")
        saved = {k: os.environ.get(k) for k in ("PATH", "FAKE_TMUX_LOG", "FAKE_TMUX_UP", "FAKE_TMUX_STAMPS",
                                                "FAKE_TMUX_PREFIX", "FACTORY_TEST_TYPIST_PAUSE", "XDG_STATE_HOME")}

        def restore():
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ["PATH"] = fake + os.pathsep + os.environ.get("PATH", "")
        os.environ["FAKE_TMUX_LOG"], os.environ["FAKE_TMUX_UP"] = self.tmux_log, self.tmux_up
        # the review of #53: the drain's state (each new session's stamp, each turn's end) in this test's own folder,
        # never the user's ~/.local/state, which every test running beside it would share
        os.environ["XDG_STATE_HOME"] = os.path.join(self.root, "state")
        os.environ.update(box_env(self.config()))
        if not self.stamps:                       # a clear that does not take: no new session begins
            os.environ.pop("FAKE_TMUX_STAMPS", None)
        import fleetwatch
        import floor
        self.fleetwatch = fleetwatch
        old = (fleetwatch.gate_is_shut, floor.session_start)
        self.addCleanup(lambda: (setattr(fleetwatch, "gate_is_shut", old[0]), setattr(floor, "session_start", old[1])))
        self.gate = False
        fleetwatch.gate_is_shut = lambda config, now=None: self.gate
        self.launched = []
        floor.session_start = lambda config, stem, prompt: self.launched.append((stem, prompt))
        self.lanes = {}
        self.results = []

    def lane(self, stem, state="idle", ctx=90000, last_call=None, session=None, session_t0=None, own=None, subs=0):
        self.lanes[stem] = {"state": state, "context_tokens": ctx, "last_call": last_call, "session": session,
                            "session_t0": session_t0, "own_state": own, "subs": subs}   # v21.5: its own loop, and
        # its live subagents, each a row of its own

    def write_lanes(self, now):
        path = self.config().monitor["history_db"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            os.remove(path)
        con = sqlite3.connect(path)
        cols = "id TEXT PRIMARY KEY, kind TEXT, parent TEXT, state TEXT, context_tokens INTEGER, last_call REAL, t REAL"
        owns = any(l.get("own_state") for l in self.lanes.values())
        calls = any("in_call" in l for l in self.lanes.values())
        con.execute("CREATE TABLE lanes_now(%s%s%s)" % (cols, ", session TEXT, session_t0 REAL" if self.sessions else "",
                                                       (", own_state TEXT" if owns else "") + (", in_call INTEGER" if calls else "")))
        for stem in self.up:
            lane = self.lanes.get(stem) or {"state": "idle", "context_tokens": 90000, "last_call": now - 600}
            row = [stem, "agent", None, lane["state"], lane.get("context_tokens"),
                   now - 600 if lane.get("last_call") is None else lane["last_call"], now]
            if self.sessions:
                row += [lane.get("session"), lane.get("session_t0")]
            if owns:
                row.append(lane.get("own_state"))
            if calls:
                row.append(lane.get("in_call"))
            for n in range(lane.get("subs") or 0):
                sub = ["%s/implementation~%d" % (stem, n), "subagent", stem, "working", 9000, now, now]
                con.execute("INSERT INTO lanes_now VALUES (%s)" % ", ".join("?" * len(row)), sub + [None] * (len(row) - 7))
            con.execute("INSERT INTO lanes_now VALUES (%s)" % ", ".join("?" * len(row)), row)
        con.commit()
        con.close()

    def turn(self, now=NOW):
        """One turn of the watcher's passes, at now. -> {pass: [(stem, outcome)]}."""
        config = self.config()
        with open(self.tmux_up, "w") as h:
            h.write("\n".join(config.session(s) for s in sorted(self.up)) + "\n")
        self.write_lanes(now)
        got = dict(self.fleetwatch.turn(config, now))
        self.results.append(got)
        return got

    run_pass = turn           # every test of the loop's base class goes through the watcher too

    def typed_keys(self):
        """[(stem, keys)] typed into the sessions, in order, from the tmux stand-in's record."""
        config = self.config()
        by_session = {config.session(s): s for s in config.agents}
        out = []
        try:
            with open(self.tmux_log) as h:
                for raw in h:
                    a = json.loads(raw)
                    if a[:1] == ["send-keys"] and "-l" in a:
                        out.append((by_session.get(a[a.index("-t") + 1].rstrip(":")), a[a.index("-l") + 1]))
        except OSError:
            pass
        return out

    @property
    def typed(self):
        return self.typed_keys()

    @typed.setter
    def typed(self, value):          # the base class starts it empty; the record is the stand-in's
        pass

    def typed_to(self, stem):
        return [k for s, k in self.typed_keys() if s == stem]

    def status(self, oid):
        return self.board.load(self.vault).orders[oid]["status"]

    def converted(self, n, agent, stage, task="p1-t2-builders", commits=None):
        """An order the install converted while in flight: the floor's order at its stage, through the conversion's
        own mapping (board.record_orders), so it carries the stage and no kind. -> its number."""
        number = "wo%d" % n
        fo = {"number": number, "room": agent, "task": task, "stage": stage, "commits": dict(commits or {}),
              "moved_at": NOW - 3600, "waits_on": []}
        rec = self.board.load(self.vault)
        orders, extra = self.board.record_orders({number: fo}, NOW - 3600, list(rec.tasks.values()))
        for kind, item in extra:
            self.board.add(self.vault, kind, item, "kit", NOW - 3600)
        self.board.add(self.vault, "orders", orders[0], "kit", NOW - 3600)
        return number
