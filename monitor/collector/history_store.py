"""Fleet history on disk (stage 3): the minute-level record behind GET /api/history.

What is kept, and nothing else:
  agents    id, kind, parent, name, model (the row's identity as the collector built it)
  segments  agent, display state (working | waiting | idle | stale | offline), from, to
  calls     per minute and agent: the number of tool calls (never the tool's name)
  usage     per minute and agent: weighted token usage (each kind x its TOKEN_WEIGHT, x the model's weight)
  runs      one row per subagent run: row id, parent, name, start, end, calls, weighted tokens, outcome
  tasks     agent task title / done / total changes, and runs.title: ONLY with keep_titles (collector flag, default off)
  usage_samples  weekly usage readings: time, percent used, source ("rate_limits" | "meter"), the week's reset time
  mail_open mail health: per local day, the open items at the top of the owner's mailbox and the oldest one's age in days (two
            numbers a day, not pruned)
  meta      schema version, the last flush time and the heartbeat (`beat`, every tick)
  ledger    (v15, K8) per minute, agent, subagent type, model, activity and task: each kind of token unweighted (input,
            output, cache read, cache write), tool calls and session starts. Weights are applied when a figure is
            computed, never stored. Never pruned by the history's retention; its own ledger_retention_days (0: kept)
  ledger_tools  (v15) per minute, agent and subagent type: tool calls by tool NAME (a name, never an argument)
  base_days (v15, K8) per day and measure (base_measures.py): a count, and whether the day was filled back on the first
            pass. Never pruned

No prompt, argument, result, answer, path or mail is ever written; a tool's name only in ledger_tools. The database file is created mode 0600 in
a directory that must be mode 0700 (it is created so); it must lie outside the repository. Rows older than the retention
are deleted every PRUNE_EVERY seconds; a retention of 0 (v15's default) keeps everything. Standard library only (sqlite3).

Writes are buffered in memory and flushed in one transaction by tick() (every TICK seconds) and before every query, so
an ingest never waits on the disk. One connection, guarded by a lock; ":memory:" works the same (tests, the dev server).
"""
import datetime
import json
import math
import os
import sqlite3
import stat
import threading
import time

import factory_site as site  # noqa: E402
import efficiency  # noqa: E402
import names as naming  # noqa: E402  (hooks/, on the path from factory_site)

SCHEMA_VERSION = 6            # 2: usage_samples (stage 4); 3: owed (item 7); 4: mail_open (mail health); 5: goal_days (the board, v11); 6: ledger (v15)
TICK = 15.0                  # seconds between flushes and stale checks (the collector's ticker)
# The first-day faults brief (K1): the longest an event waits for the board's record to say which order its agent has
# picked. The read is made outside the store's lock; one that has not answered costs that event its order (and every
# event while it stays unanswered), never the tick or the beat.
ORDER_WAIT = 1.0
PRUNE_EVERY = 3600.0         # seconds between retention passes
DEFAULT_RETENTION_DAYS = 0.0  # v15: keep everything (monitor.history_retention_days); a number of days prunes
# v15 (K2): the activities a call can be given (the mod's nine; `rework` is set here, K4)
ACTIVITIES = ("mail", "spec", "code", "tests", "review", "setup", "orientation", "startup", "other", "rework")
STALE_SECONDS = 60.0         # as the page: working and silent for longer, with no tool call in flight
BINS = (1, 5, 15, 60, 1440)  # bin sizes, minutes; v15 (K9): a day, for the 4 weeks and All spans
MAX_BINS = 2400              # a 7-day request at 5-minute bins is 2016
MAX_SPAN_DAYS = 10
MAX_DAILY_SPAN_DAYS = 2400   # v15: daily bins reach back over everything kept (MAX_BINS days)
# v15 (K1): each kind of token's weight against an input token (monitor.token_weights): the API's price ratios as a
# stand-in. A v1.3 session sends no cache kinds (its input includes them, weighed as input, as before).
TOKEN_KINDS = ("input", "output", "cache_read", "cache_write")
TOKEN_WEIGHT = {"input": 1.0, "output": 5.0, "cache_read": 0.1, "cache_write_5m": 1.25,
                "cache_write_1h": 2.0}     # v19.6 (K4): a cache write by its lifetime (efficiency.CACHE_LIFETIME)
OUTPUT_WEIGHT = TOKEN_WEIGHT["output"]
MODEL_WEIGHT = {"Opus": 5.0, "Fable": 5.0, "Sonnet": 3.0, "Haiku": 1.0}
DEFAULT_MODEL_WEIGHT = 3.0
STATES = ("working", "waiting", "idle", "stale", "offline")
FLAG_RANK = {"waiting": (3, "wait"), "stale": (2, "stale"), "offline": (1, "off")}
USAGE_EVERY = 60.0           # seconds: at most one usage reading kept per minute (same source and week)
POINT_EVERY = 300.0          # /api/history usage.points: at most one per 5 minutes, plus the reset points
BURN_WINDOW = 3 * 3600.0
SAME_WEEK = 3600.0           # reset times this close are the same week (the meter's and the engine's may differ a little)
# v19.2 (A6): the most one session can add to the ledger in a minute (monitor.ledger_minute_bound), all four kinds
# together; a longer gap since its last reading earns its minutes. A session re-reads its context at every request:
# 30 requests a minute at a 1M-token context is 30M, so 50M is past anything a session can spend. Above it, the
# reading is an anomaly (counted, shown on Health, never added) and counting goes on from it.
LEDGER_MINUTE_BOUND = 50000000
SESSIONS_KEPT = 16           # per agent: the sessions whose running totals the store remembers


class HistoryRefused(Exception):
    pass


class Bounded:
    """The first-day faults brief (K1): fn asked on a worker thread of its own, the caller waiting `wait` seconds at most.
    -> (answered, value): (False, None) past the wait, and at once while an earlier call has not returned, so one read
    that never returns costs answers, never the caller. An exception is an answer of None."""

    def __init__(self, fn, wait, name="lookup"):
        self.fn, self.wait, self.name = fn, wait, name
        self._mu = threading.Lock()
        self._busy = False

    def __call__(self, *args):
        with self._mu:
            if self._busy:
                return False, None
            self._busy = True
        box, done = {}, threading.Event()

        def run():
            try:
                box["value"] = self.fn(*args)
            except Exception:
                box["value"] = None
            finally:
                with self._mu:
                    self._busy = False
                done.set()
        threading.Thread(target=run, name="history " + self.name, daemon=True).start()
        if done.wait(self.wait):
            return True, box.get("value")
        return False, None


def default_path(folder="factory-monitor"):
    """$XDG_STATE_HOME/<folder>/history.sqlite3, else ~/.local/state/<folder>/...; the collector passes monitor.history_db."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, folder, "history.sqlite3")


def _ts(iso):
    """Epoch seconds from an ISO string with an offset, or None."""
    if not isinstance(iso, str):
        return None
    try:
        d = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        return None
    return d.timestamp()


def parse_request(query):
    """The query string of GET /api/history -> (from, to, bin_minutes). Raises ValueError with a message for the client.
    An unencoded "+" of an offset arrives as a space and is put back."""
    from urllib.parse import parse_qs
    q = parse_qs(query or "", keep_blank_values=True)
    one = lambda k: (q.get(k) or [""])[-1]
    frm, to = _ts(one("from").replace(" ", "+")), _ts(one("to").replace(" ", "+"))
    try:
        bin_minutes = int(one("bin"))
    except ValueError:
        bin_minutes = None
    if frm is None or to is None or bin_minutes is None:
        raise ValueError("from and to (ISO with offset) and bin (minutes) are required")
    return frm, to, bin_minutes


def display_state(agent, now):
    """As the page's displayState (collector protocol v1.3 tool_running)."""
    st = agent.get("state")
    if st == "working":
        lu = _ts(agent.get("last_update"))
        if lu is not None and now - lu > STALE_SECONDS and not agent.get("tool_running"):
            return "stale"
        return "working"
    return st if st in ("waiting", "idle") else "offline"


def row_weight(model, values, sub=""):
    """v16.7 (K2): a ledger row's `w`, its weighted tokens from the price ratios: values (input, output, cache_read,
    cache_write) x their weights x the model's (any case: rows carry "Opus" or "opus"); v19.6 (K4): a cache write at
    its lifetime's weight, an agent's own session's (sub "") or a subagent's."""
    kinds = sum(efficiency.kind_weight(TOKEN_WEIGHT, k, sub) * (v or 0) for k, v in zip(TOKEN_KINDS, values))
    by_lower = {k.lower(): v for k, v in MODEL_WEIGHT.items()}
    return int(round(kinds * by_lower.get((model or "").lower(), DEFAULT_MODEL_WEIGHT)))


def weighted(kinds, model, sub=""):
    """kinds: {kind: tokens} (a kind not given counts 0) -> weighted tokens, each kind x its weight x the model's."""
    w = sum(efficiency.kind_weight(TOKEN_WEIGHT, k, sub) * (kinds.get(k) or 0) for k in TOKEN_KINDS)
    return int(round(w * MODEL_WEIGHT.get(model, DEFAULT_MODEL_WEIGHT)))


def prepare_path(path, repo):
    """Create the parent directory 0700 (refuse a group/other-accessible one), refuse a path inside the repository or a
    non-regular file, and create the file 0600 (tightening an existing one)."""
    full = os.path.abspath(path)
    parent = os.path.dirname(full)
    real_repo = os.path.realpath(repo) if repo else None
    if not os.path.isdir(parent):
        os.makedirs(parent, mode=0o700)
    real_parent = os.path.realpath(parent)
    if real_repo and (real_parent == real_repo or real_parent.startswith(real_repo + os.sep)):
        raise HistoryRefused("history file must be outside the repository: %s" % full)
    if stat.S_IMODE(os.stat(parent).st_mode) & 0o077:
        raise HistoryRefused("history directory is accessible to group/other (must be mode 0700): %s" % parent)
    try:
        st = os.lstat(full)
    except FileNotFoundError:
        st = None
    if st is not None and not stat.S_ISREG(st.st_mode):
        raise HistoryRefused("%s exists and is not a regular file" % full)
    fd = os.open(full, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    return full


NOT_COUNTED_WINDOW = 3600     # v17.8 (K1): an hour of tool calls with no token change is "not counted"
NOT_COUNTED_GRACE = 600       # its first call there at least this old: a request's usage arrives within seconds
_HAS_TOKENS = "(input + output + cache_read + cache_write > 0 OR (weighted_only = 1 AND w > 0))"


def not_counted_in(db, now, tz):
    """HistoryStore.not_counted's rows, from any connection to the database (v21.4: the watcher's, read-only)."""
    lo = int((now - NOT_COUNTED_WINDOW) // 60)
    got = db.execute("SELECT agent, sub, SUM(calls), SUM(CASE WHEN %s THEN 1 ELSE 0 END), "
                     "MIN(CASE WHEN calls > 0 THEN minute END) FROM ledger WHERE marked = 0 AND minute >= ? "
                     "GROUP BY agent, sub" % _HAS_TOKENS, (lo,)).fetchall()
    blind = [(a, sb, n) for a, sb, n, counted, first in got
             if n and not counted and first is not None and first * 60 <= now - NOT_COUNTED_GRACE]
    last = {(a, sb): m for a, sb, m in db.execute(
        "SELECT agent, sub, MAX(minute) FROM ledger WHERE marked = 0 AND %s GROUP BY agent, sub" % _HAS_TOKENS).fetchall()}
    return [{"agent": a, "sub": sb, "calls": n, "last_usage": None if (a, sb) not in last else
             datetime.datetime.fromtimestamp(last[(a, sb)] * 60.0, tz).strftime("%Y-%m-%dT%H:%M")}
            for a, sb, n in sorted(blind)]


class HistoryStore:
    def __init__(self, path, iso, clock=time.time, retention_days=DEFAULT_RETENTION_DAYS, keep_titles=False, repo=None,
                 ledger_retention_days=0.0, minute_bound=LEDGER_MINUTE_BOUND):
        """path: a file (prepared by prepare_path) or ":memory:". iso(ts) renders an epoch time for the API.
        retention_days prunes the history's tables (0: keep everything); ledger_retention_days the ledger (0: kept)."""
        if not (retention_days >= 0 and ledger_retention_days >= 0):
            raise ValueError("retention must be 0 (keep everything) or positive")
        self.path = path if path == ":memory:" else prepare_path(path, repo)
        self.iso, self.clock = iso, clock
        self.retention = retention_days * 86400.0 if retention_days > 0 else None
        self.ledger_retention = ledger_retention_days * 86400.0 if ledger_retention_days > 0 else None
        self.keep_titles = bool(keep_titles)
        self.minute_bound = minute_bound
        self.fresh = set()     # v19.2 (A6): (agent, session) started for real: its first figure is its own, from nothing
        self.anomaly_ops = []  # (t, agent, session, kind, tokens): dips and readings past the bound, buffered
        # v19.2 (A5): each main session's tokens and calls by the order its agent had picked when they arrived
        self._order_of = None  # callable(agent stem) -> the order it has picked now, or None (order_costs.OrderCosts)
        self._order_ask = None   # K1 (first-day faults): the same, asked on its own thread, ORDER_WAIT at most
        self._event_order = None   # (agent stem, order or None): asked for the event being observed, before the lock
        self.orders_unread = 0     # events kept with no order because the record's read had not answered
        self.smin = {}         # (minute, agent, session, model, order or "") -> [input, output, cache_read, cache_write, calls]
        self.started = set()   # sessions whose real start this store saw: their first context reading is their start size
        self.sess_ops = []     # buffered statements for the sessions table
        self.lock = threading.Lock()
        old = os.umask(0o077)    # any journal file SQLite creates is private too
        try:
            self.db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        finally:
            os.umask(old)
        self.db.execute("PRAGMA journal_mode=DELETE")
        self._schema()
        self.cur = {}          # agent id -> {"state", "info", "tokens", "task", "agent"}: what the store last saw
        self.live = {}         # subagent row id -> run key
        self.subrun = {}       # v19.4 (K6): subagent row id -> {key, sized}: its run, against the order its parent had picked
        self.sub_add = {}      # v19.4 (K6): run key -> [calls, input, output, cache_read, cache_write], buffered
        self.ops = []          # buffered statements, in order
        self.calls = {}        # (minute, agent) -> n, buffered
        self.usage = {}        # (minute, agent) -> weighted tokens, buffered
        self.run_add = {}      # run key -> [calls, weighted], buffered
        self.last_prune = 0.0
        self.last_usage = None # (t, source, resets_at) of the last usage reading kept
        self.owed_open = {}    # (agent, mailbox) -> t0 of its open owed span (item 7)
        self.owed_closed = {}  # (agent, mailbox) -> t1 of its last closed span: a new one never starts before it
        self.owed_gap = None   # the previous run's last flush, while its open spans are not yet reconciled
        # v15 (K8): the ledger, buffered like the rest
        self.ledger = {}       # (minute, agent, sub, model, activity, task) -> [input, output, cache_read, cache_write, calls, starts, no_usage]
        self.ledger_tools = {} # (minute, agent, sub, tool) -> calls
        self.act = {}          # row id -> the activity of its last call this session (absent: none yet)
        self.relearned = set()  # rows whose session the collector re-learned without a start: no startup tokens
        self.held = {}         # row id -> [(t, values)]: this turn's orientation, until the turn ends (K2)
        self.wake = {}         # v17.9 (K3): agent stem -> its open wake-up {t0, did, calls, w}, from idle to idle
        self.turn_edit = {}    # row id -> the first edit's activity (code, tests) in this turn
        self.task_of = None    # K3: callable(agent stem, sub, t) -> the agent's active task id, or None
        self.model_of = None   # K6: callable(row dict) -> the model it ran on, or None for the row's own
        self.activity_of = None  # K4: callable(agent stem, sub, task, t, activity) -> the activity to record (rework)
        # v19.6 (K3): callable(agent stem, subagent type or "") -> the effort factory.toml gives it, or None; read once
        # per session (and per subagent run), so a level changed mid-session is the next session's
        self.effort_of = None
        self.effort_at = {}    # row id -> the effort fixed when its session (or run) began
        self.ledger_effort = {}  # ledger key -> the effort its row was spent at, buffered
        self._recover()
        self._ledger_backfill()
        self._note_pid()

    # The first-day faults brief (K1): the board's record is read by another process's rules (its lock, its git), so
    # the store asks it on its own thread, outside the store's lock, for ORDER_WAIT at most.
    @property
    def order_of(self):
        return self._order_of

    @order_of.setter
    def order_of(self, fn):
        self._order_of = fn
        self._order_ask = None if fn is None else Bounded(fn, ORDER_WAIT, name="order_of")

    def _ask_order(self, event, data):
        """The order the event's agent has picked (a new subagent's: its parent's), asked before the lock is taken:
        (stem, order), or None when the event needs none."""
        if self._order_ask is None or event not in ("tool_call", "agent") or not isinstance(data, dict):
            return None
        aid = data.get("id")
        if not isinstance(aid, str):
            return None
        stem = aid
        if "/" in aid or data.get("kind") == "subagent":
            if event != "agent" or aid in self.live:      # a subagent's run takes its parent's order as it begins
                return None
            stem = data.get("parent") if isinstance(data.get("parent"), str) else aid.split("/", 1)[0]
        hint = None                                       # v21 (K5): a subagent's description naming its order
        if data.get("kind") == "subagent" and isinstance(data.get("task"), dict):
            hint = data["task"].get("title") if isinstance(data["task"].get("title"), str) else None
        answered, order = self._order_ask(stem, hint) if hint else self._order_ask(stem)
        if not answered:
            self.orders_unread += 1
        return stem, order

    def _note_pid(self):
        """K1: the collector's process id beside the beat, so the watcher can ask it what its threads do."""
        with self.lock:
            try:
                self.db.execute("INSERT INTO meta(k, v) VALUES ('pid', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
                                (str(os.getpid()),))
            except sqlite3.Error:
                pass

    # ------------------------------------------------------------------ schema and restart
    def _schema(self):
        with self.lock:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
                CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY, kind TEXT, parent TEXT, name TEXT, model TEXT);
                CREATE TABLE IF NOT EXISTS segments(agent TEXT NOT NULL, state TEXT NOT NULL, t0 REAL NOT NULL, t1 REAL);
                CREATE INDEX IF NOT EXISTS segments_t ON segments(t0, t1);
                CREATE TABLE IF NOT EXISTS calls(minute INTEGER NOT NULL, agent TEXT NOT NULL, n INTEGER NOT NULL,
                                                 PRIMARY KEY(minute, agent)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS usage(minute INTEGER NOT NULL, agent TEXT NOT NULL, w INTEGER NOT NULL,
                                                 PRIMARY KEY(minute, agent)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS runs(key TEXT PRIMARY KEY, row TEXT NOT NULL, parent TEXT, name TEXT,
                                                t0 REAL NOT NULL, t1 REAL, calls INTEGER NOT NULL DEFAULT 0,
                                                w INTEGER NOT NULL DEFAULT 0, outcome TEXT NOT NULL, title TEXT);
                CREATE INDEX IF NOT EXISTS runs_t ON runs(t0, t1);
                CREATE TABLE IF NOT EXISTS tasks(t REAL NOT NULL, agent TEXT NOT NULL, title TEXT, done INTEGER, total INTEGER);
                CREATE TABLE IF NOT EXISTS usage_samples(t REAL PRIMARY KEY, used_pct REAL NOT NULL, source TEXT NOT NULL,
                                                         resets_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS owed(agent TEXT NOT NULL, recipient TEXT NOT NULL, t0 REAL NOT NULL, t1 REAL);
                CREATE INDEX IF NOT EXISTS owed_t ON owed(t0, t1);
                CREATE TABLE IF NOT EXISTS mail_open(day TEXT PRIMARY KEY, open INTEGER NOT NULL, oldest INTEGER);
                CREATE TABLE IF NOT EXISTS goal_days(day TEXT NOT NULL, goal TEXT NOT NULL, done INTEGER NOT NULL,
                                                     total INTEGER NOT NULL, PRIMARY KEY(day, goal)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS ledger(minute INTEGER NOT NULL, agent TEXT NOT NULL, sub TEXT NOT NULL,
                    model TEXT NOT NULL, activity TEXT NOT NULL, task TEXT NOT NULL,
                    input INTEGER NOT NULL DEFAULT 0, output INTEGER NOT NULL DEFAULT 0,
                    cache_read INTEGER NOT NULL DEFAULT 0, cache_write INTEGER NOT NULL DEFAULT 0,
                    calls INTEGER NOT NULL DEFAULT 0, starts INTEGER NOT NULL DEFAULT 0,
                    weighted_only INTEGER NOT NULL DEFAULT 0, w INTEGER NOT NULL DEFAULT 0,
                    no_usage INTEGER NOT NULL DEFAULT 0, estimated INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY(minute, agent, sub, model, activity, task)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS ledger_tools(minute INTEGER NOT NULL, agent TEXT NOT NULL, sub TEXT NOT NULL,
                    tool TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY(minute, agent, sub, tool)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS lanes_now(id TEXT PRIMARY KEY, kind TEXT, parent TEXT, state TEXT,
                    context_tokens INTEGER, last_call REAL, t REAL);
                CREATE TABLE IF NOT EXISTS turns(agent TEXT NOT NULL, t0 REAL NOT NULL, t1 REAL NOT NULL,
                    did INTEGER NOT NULL, calls INTEGER NOT NULL, w INTEGER NOT NULL);
                CREATE INDEX IF NOT EXISTS turns_t ON turns(t0);
                CREATE TABLE IF NOT EXISTS context_samples(agent TEXT NOT NULL, t REAL NOT NULL, tokens INTEGER NOT NULL);
                CREATE INDEX IF NOT EXISTS context_samples_at ON context_samples(agent, t);
                CREATE TABLE IF NOT EXISTS session_minutes(minute INTEGER NOT NULL, agent TEXT NOT NULL,
                    session TEXT NOT NULL, model TEXT NOT NULL, ord TEXT NOT NULL,
                    input INTEGER NOT NULL DEFAULT 0, output INTEGER NOT NULL DEFAULT 0,
                    cache_read INTEGER NOT NULL DEFAULT 0, cache_write INTEGER NOT NULL DEFAULT 0,
                    calls INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(minute, agent, session, model, ord)) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS sessions(session TEXT PRIMARY KEY, agent TEXT NOT NULL, t0 REAL,
                    start_size INTEGER);
                CREATE TABLE IF NOT EXISTS orders(ord TEXT PRIMARY KEY, agent TEXT, type TEXT, model TEXT,
                    sessions TEXT NOT NULL, start_sizes TEXT NOT NULL, picked REAL, ended REAL, how TEXT,
                    on_record INTEGER NOT NULL, calls INTEGER NOT NULL, input INTEGER NOT NULL, output INTEGER NOT NULL,
                    cache_read INTEGER NOT NULL, cache_write INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS subagent_runs(key TEXT PRIMARY KEY, ord TEXT NOT NULL, agent TEXT NOT NULL,
                    name TEXT, model TEXT, t0 REAL NOT NULL, start_size INTEGER, calls INTEGER NOT NULL DEFAULT 0,
                    input INTEGER NOT NULL DEFAULT 0, output INTEGER NOT NULL DEFAULT 0,
                    cache_read INTEGER NOT NULL DEFAULT 0, cache_write INTEGER NOT NULL DEFAULT 0);
                CREATE INDEX IF NOT EXISTS subagent_runs_ord ON subagent_runs(ord);
                CREATE TABLE IF NOT EXISTS ledger_anomalies(t REAL NOT NULL, agent TEXT NOT NULL, session TEXT,
                    kind TEXT NOT NULL, tokens INTEGER NOT NULL DEFAULT 0);
                CREATE INDEX IF NOT EXISTS ledger_anomalies_t ON ledger_anomalies(t);
                CREATE TABLE IF NOT EXISTS base_days(day TEXT NOT NULL, measure TEXT NOT NULL, n REAL NOT NULL,
                    backfilled INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(day, measure)) WITHOUT ROWID;
            """)
            # v16.7 (K2): a ledger made before has neither column; its rows the live ledger wrote never had their `w`
            have = {r[1] for r in self.db.execute("PRAGMA table_info(ledger)").fetchall()}
            for col, default in (("no_usage", 0), ("estimated", 1)):
                if col not in have:
                    self.db.execute("ALTER TABLE ledger ADD COLUMN %s INTEGER NOT NULL DEFAULT %d" % (col, default))
            for table in ("ledger", "usage", "turns", "runs"):          # v19.2 (A8): rows the ledger fault wrote, marked
                if "marked" not in {r[1] for r in self.db.execute("PRAGMA table_info(%s)" % table).fetchall()}:
                    self.db.execute("ALTER TABLE %s ADD COLUMN marked INTEGER NOT NULL DEFAULT 0" % table)
            if "subagents" not in {r[1] for r in self.db.execute("PRAGMA table_info(orders)").fetchall()}:
                self.db.execute("ALTER TABLE orders ADD COLUMN subagents TEXT")     # v19.4 (K6)
            if "probe" not in {r[1] for r in self.db.execute("PRAGMA table_info(subagent_runs)").fetchall()}:
                self.db.execute("ALTER TABLE subagent_runs ADD COLUMN probe INTEGER NOT NULL DEFAULT 0")   # v19.6 (K2)
            for table in ("ledger", "sessions", "orders", "subagent_runs"):   # v19.6 (K3): the effort beside the model
                if "effort" not in {r[1] for r in self.db.execute("PRAGMA table_info(%s)" % table).fetchall()}:
                    self.db.execute("ALTER TABLE %s ADD COLUMN effort TEXT NOT NULL DEFAULT ''" % table)
            if "about" not in {r[1] for r in self.db.execute("PRAGMA table_info(subagent_runs)").fetchall()}:
                # v22.2 (K5): the order a run's description names, whoever holds it (an inspector's names a room's)
                self.db.execute("ALTER TABLE subagent_runs ADD COLUMN about TEXT NOT NULL DEFAULT ''")
            lanes = {r[1] for r in self.db.execute("PRAGMA table_info(lanes_now)").fetchall()}
            for col, kind in (("session", "TEXT"), ("session_t0", "REAL"),        # v19.2 (A6): the lane's session
                              ("own_state", "TEXT"),                              # v21.5: its own loop's state
                              ("in_call", "INTEGER")):                            # v2.0.0 (part 4, K6): a tool call is under way
                if col not in lanes:
                    self.db.execute("ALTER TABLE lanes_now ADD COLUMN %s %s" % (col, kind))
            if self.db.execute("SELECT 1 FROM meta WHERE k = 'ledger_w_filled'").fetchone() is None:
                rows = self.db.execute("SELECT minute, agent, sub, model, activity, task, input, output, cache_read, "
                                       "cache_write FROM ledger WHERE weighted_only = 0 AND w = 0").fetchall()
                self.db.execute("BEGIN")
                self.db.executemany("UPDATE ledger SET w = ? WHERE minute = ? AND agent = ? AND sub = ? AND model = ? "
                                    "AND activity = ? AND task = ?",
                                    [(row_weight(r[3], r[6:10], r[2]),) + tuple(r[:6]) for r in rows])
                self.db.execute("INSERT INTO meta(k, v) VALUES ('ledger_w_filled', '1') ON CONFLICT(k) DO NOTHING")
                self.db.execute("COMMIT")
            self.db.execute("INSERT INTO meta(k, v) VALUES ('schema', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
                            (str(SCHEMA_VERSION),))

    def _recover(self):
        """A previous run that stopped mid-segment: what it left open ends at its last flush (the collector saw nothing
        after that). Runs it left live end there with outcome 'unknown'."""
        with self.lock:
            row = self.db.execute("SELECT v FROM meta WHERE k = 'flushed'").fetchone()
            if row is None:
                return
            t = float(row[0])
            # Owed spans stay open: letters outlive the collector. The first scan closes, at this time, the ones whose
            # letters were answered while it was down (see record_owed).
            self.owed_open = {(a, r): t0 for a, r, t0 in
                              self.db.execute("SELECT agent, recipient, t0 FROM owed WHERE t1 IS NULL").fetchall()}
            self.owed_gap = t
            self.db.execute("BEGIN")
            self.db.execute("UPDATE segments SET t1 = MAX(t0, ?) WHERE t1 IS NULL", (t,))
            self.db.execute("UPDATE runs SET t1 = MAX(t0, ?), outcome = 'unknown' WHERE t1 IS NULL", (t,))
            self.db.execute("COMMIT")

    def _ledger_backfill(self):
        """v15 (K8): the ledger's first start copies the history's usage it still holds, one row per minute and agent,
        marked weighted_only (its kinds of token and activity were never kept). Once."""
        with self.lock:
            if self.db.execute("SELECT 1 FROM meta WHERE k = 'ledger_backfilled'").fetchone():
                return
            agents = {r[0]: r[1:] for r in self.db.execute("SELECT id, kind, parent, name, model FROM agents")}
            rows = []
            for minute, aid, w in self.db.execute("SELECT minute, agent, w FROM usage").fetchall():
                kind, parent, name, model = agents.get(aid, (None, None, None, None))
                if kind == "subagent" or (kind is None and "/" in aid):
                    agent, sub = parent or aid.split("/", 1)[0], name or aid.split("/", 1)[1].split("~", 1)[0]
                else:
                    agent, sub = aid, ""
                rows.append((minute, agent, sub, model or "", "other", "", w))
            self.db.execute("BEGIN")
            self.db.executemany("INSERT INTO ledger(minute, agent, sub, model, activity, task, weighted_only, w) "
                                "VALUES (?, ?, ?, ?, ?, ?, 1, ?) ON CONFLICT(minute, agent, sub, model, activity, task) "
                                "DO UPDATE SET w = w + excluded.w, weighted_only = 1", rows)
            self.db.execute("INSERT INTO meta(k, v) VALUES ('ledger_backfilled', ?) ON CONFLICT(k) DO NOTHING",
                            (repr(self.clock()),))
            self.db.execute("COMMIT")

    def record_base(self, days, today):
        """v15 (K8): base_days from base_measures.days(). The first pass writes every day the records reach, the days
        before today marked backfilled; later passes rewrite yesterday and today (a record can land late)."""
        self.flush()
        with self.lock:
            empty = self.db.execute("SELECT 1 FROM base_days LIMIT 1").fetchone() is None
            yesterday = (datetime.date.fromisoformat(today) - datetime.timedelta(days=1)).isoformat()
            rows = []
            for day, measures in days.items():
                if not empty and day < yesterday:
                    continue
                for m, n in measures.items():
                    rows.append((day, m, float(n), 1 if empty and day < today else 0))
            try:
                self.db.execute("BEGIN")
                self.db.executemany("INSERT INTO base_days(day, measure, n, backfilled) VALUES (?, ?, ?, ?) "
                                    "ON CONFLICT(day, measure) DO UPDATE SET n = excluded.n", rows)
                self.db.execute("COMMIT")
            except sqlite3.Error:
                try:
                    self.db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass

    def base_rows(self, frm=None, to=None):
        """base_days between two days (YYYY-MM-DD, inclusive; None: open): [(day, measure, n, backfilled)]."""
        with self.lock:
            return self.db.execute("SELECT day, measure, n, backfilled FROM base_days WHERE day >= ? AND day <= ? "
                                   "ORDER BY day, measure", (frm or "", to or "9999")).fetchall()

    def earliest(self):
        """v15 (K9): the first time anything was kept (a segment, a call, a reading, a ledger row), where All starts."""
        self.flush()
        with self.lock:
            got = [r[0] for r in (
                self.db.execute("SELECT MIN(t0) FROM segments").fetchone(),
                self.db.execute("SELECT MIN(minute) * 60.0 FROM calls").fetchone(),
                self.db.execute("SELECT MIN(t) FROM usage_samples").fetchone(),
                self.db.execute("SELECT MIN(minute) * 60.0 FROM ledger").fetchone()) if r and r[0] is not None]
        return min(got) if got else None

    def size(self):
        """v15 (K8): what keeping everything costs: the file's bytes and the ledger's rows (Health shows them)."""
        self.flush()
        with self.lock:
            rows = self.db.execute("SELECT COUNT(*) FROM ledger").fetchone()[0]
            first = self.db.execute("SELECT MIN(minute) FROM ledger").fetchone()[0]
        try:
            size = os.path.getsize(self.path) if self.path != ":memory:" else None
        except OSError:
            size = None
        return {"bytes": size, "ledger_rows": rows, "since": None if first is None else first * 60.0}

    def close(self):
        try:
            self.flush()
        finally:
            with self.lock:
                self.db.close()

    # ------------------------------------------------------------------ observing the fleet (cheap: memory only)
    def prime(self, agents):
        """The fleet as it is at start (the roster is seeded without events)."""
        for a in agents:
            self.observe("agent", a)

    def observe(self, event, data):
        """One SSE event as the collector broadcasts it. Never raises. K1 (first-day faults): the board's record is
        asked before the lock is taken, never under it."""
        try:
            asked = self._ask_order(event, data)
            with self.lock:
                self._event_order = asked
                now = self.clock()
                if event == "agent" and isinstance(data, dict) and isinstance(data.get("id"), str):
                    self._agent(data, now)
                elif event == "tool_call" and isinstance(data, dict) and isinstance(data.get("id"), str):
                    t = _ts(data.get("t"))
                    self._call(data["id"], now if t is None else t)
                    self._ledger_call(data["id"], now if t is None else t, data.get("activity"), data.get("tool"))
                    if isinstance(data.get("session"), str):
                        self._spent(data["id"], data["session"], now if t is None else t, [0, 0, 0, 0, 1])
                    self._wake_call(data["id"], data.get("did") is True)
                    self.ops.append(("INSERT INTO lanes_now(id, last_call, t) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE "
                                     "SET last_call = excluded.last_call", (data["id"], now if t is None else t, now)))
                elif event == "session_start" and isinstance(data, dict) and isinstance(data.get("id"), str):
                    t = _ts(data.get("t"))
                    sid = data.get("session") if isinstance(data.get("session"), str) else None
                    self._session_start(data["id"], now if t is None else t, data.get("start") is True, sid)
                elif event == "agent_removed" and isinstance(data, dict) and isinstance(data.get("id"), str):
                    self._settle(data["id"])
                    self._removed(data["id"], now)
        except Exception:
            pass   # history is best effort; the live board is unaffected

    def _agent(self, a, now):
        aid = a["id"]
        c = self.cur.get(aid)
        info = (a.get("kind"), a.get("parent"), a.get("name"), a.get("model") or "")
        if c is None:
            c = self.cur[aid] = {"state": None, "info": None, "tokens": None, "task": None, "agent": a}
        c["agent"] = a
        if c["info"] != info:
            c["info"] = info
            self.ops.append(("INSERT INTO agents(id, kind, parent, name, model) VALUES (?, ?, ?, ?, ?) "
                             "ON CONFLICT(id) DO UPDATE SET kind = excluded.kind, parent = excluded.parent, "
                             "name = excluded.name, model = excluded.model", (aid,) + info))
        if a.get("kind") == "subagent" and aid not in self.live:
            since = _ts(a.get("state_since"))
            t0 = since if since is not None and since <= now else now
            key = "%s@%.3f" % (aid, t0)
            self.live[aid] = key
            task = a.get("task") if isinstance(a.get("task"), dict) else None
            title = task.get("title") if task and self.keep_titles else None
            self.ops.append(("INSERT OR IGNORE INTO runs(key, row, parent, name, t0, t1, calls, w, outcome, title) "
                             "VALUES (?, ?, ?, ?, ?, NULL, 0, 0, 'live', ?)", (key, aid, a.get("parent"), a.get("name"), t0, title)))
            self._sub_run(aid, a, key, t0)
        self._state(aid, display_state(a, now), now)
        # v16.7 (K3): each lane as it stands now, for `factory fresh` (an owner-side watcher, reading this file)
        ctx = a.get("context_tokens") if isinstance(a.get("context_tokens"), int) else None
        sid = a.get("session") if isinstance(a.get("session"), str) else None
        own = a.get("own_state") if a.get("own_state") in ("working", "waiting", "idle") else None     # v21.5
        self.ops.append(("INSERT INTO lanes_now(id, kind, parent, state, context_tokens, t, session, session_t0, own_state, in_call) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                         "ON CONFLICT(id) DO UPDATE SET kind = excluded.kind, parent = excluded.parent, state = excluded.state, "
                         "context_tokens = excluded.context_tokens, t = excluded.t, session = excluded.session, "
                         "session_t0 = excluded.session_t0, own_state = excluded.own_state, in_call = excluded.in_call",
                         (aid, a.get("kind"), a.get("parent"), display_state(a, now), ctx, now, sid, _ts(a.get("session_t0")), own,
                          int(bool(a.get("tool_running"))))))
        if a.get("kind") != "subagent" and ctx is not None and sid in self.started:
            self.started.discard(sid)    # v19.2 (A5): a new session's first reading, after its first call: its start size
            self.sess_ops.append(("UPDATE sessions SET start_size = ? WHERE session = ?", (ctx, sid)))
        run = self.subrun.get(aid)
        if run is not None and ctx is not None and not run["sized"]:
            run["sized"] = True          # v19.4 (K6): a subagent's first reading: its start size
            self.ops.append(("UPDATE subagent_runs SET start_size = ? WHERE key = ?", (ctx, run["key"])))
        if a.get("kind") != "subagent" and ctx is not None and ctx != c.get("ctx"):
            c["ctx"] = ctx           # v17.9 (K1): a main session's context, kept, for a compaction's before and after
            self.ops.append(("INSERT INTO context_samples(agent, t, tokens) VALUES (?, ?, ?)", (aid, now, ctx)))
        self._tokens(c, aid, a, now)
        self._no_usage(c, aid, a, now)
        if self.keep_titles:
            task = a.get("task") if isinstance(a.get("task"), dict) else None
            sig = (task.get("title"), task.get("done"), task.get("total")) if task else None
            if sig != c["task"]:
                c["task"] = sig
                if sig is not None:
                    self.ops.append(("INSERT INTO tasks(t, agent, title, done, total) VALUES (?, ?, ?, ?, ?)", (now, aid) + sig))

    def _sub_run(self, aid, a, key, t0):
        """v19.4 (K6): a subagent's run, recorded against the order its parent has picked as it begins ("" for none).
        A row first seen without a token reading began here (a collector re-learns no subagent: tags of one it never
        saw start are dropped), so its first reading is its own, from nothing."""
        agent, sub, model = self._row(aid)
        asked = self._event_order          # K1 (first-day faults): its parent's, asked before the lock
        order = asked[1] if asked is not None and asked[0] == agent else None
        self.subrun[aid] = {"key": key, "sized": False}
        if not isinstance(a.get("tokens"), dict):
            self.fresh.add((aid, None))
        said = (a.get("task") or {}).get("title") if isinstance(a.get("task"), dict) else None
        about = naming.opening(said) if isinstance(said, str) else None        # v22.2 (K5): `wo27: ...`, or its full name
        self.ops.append(("INSERT OR IGNORE INTO subagent_runs(key, ord, agent, name, model, t0, effort, about) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (key, order or "", agent, sub, model, t0,
                                                             self._effort(aid, fresh=True),
                                                             naming.beside("orders", about) if about else "")))

    def _state(self, aid, state, now):
        c = self.cur[aid]
        if state == c["state"]:
            return
        if c["agent"].get("kind") != "subagent":          # v17.9 (K3): a wake-up, a main session's turn after idle
            if c["state"] == "idle" and state == "working":
                self.wake[aid] = {"t0": now, "did": False, "calls": 0, "w": 0}
            elif state in ("idle", "offline", None) and aid in self.wake:
                t = self.wake.pop(aid)
                self.ops.append(("INSERT INTO turns(agent, t0, t1, did, calls, w) VALUES (?, ?, ?, ?, ?, ?)",
                                 (aid, t["t0"], now, int(t["did"]), t["calls"], t["w"])))
        if c["state"] is not None:
            self.ops.append(("UPDATE segments SET t1 = ? WHERE agent = ? AND t1 IS NULL", (now, aid)))
        c["state"] = state
        if state is not None:
            self.ops.append(("INSERT INTO segments(agent, state, t0, t1) VALUES (?, ?, ?, NULL)", (aid, state, now)))
        if state in ("idle", "offline", None):
            self._settle(aid)      # v15: the turn is over; its orientation goes to its edit, if it made one

    def _key(self, c, aid, a):
        """v19.2 (A6): the session whose figures these are (`tokens_session`; None from a collector that sends none), and
        its memory in this row: {"tok": high marks, "nu": high mark, "t": last reading}. A session that started for real
        begins from nothing; one only re-learned (a collector restart, the upgrade) begins at its first figure."""
        sid = a.get("tokens_session") if isinstance(a.get("tokens_session"), str) else None
        mem = c.setdefault("sessions", {})
        if sid not in mem:
            fresh = (aid, sid) in self.fresh
            self.fresh.discard((aid, sid))
            mem[sid] = {"tok": (0,) * len(TOKEN_KINDS) if fresh else None, "nu": 0 if fresh else None, "t": None}
            while len(mem) > SESSIONS_KEPT:
                del mem[next(iter(mem))]
        return sid, mem[sid]

    def _spent(self, aid, sid, t, values):
        """v19.2 (A5): a main session's tokens or call, under the order its agent has picked now ("" for none)."""
        agent, sub, model = self._row(aid)
        if sub or sid is None:
            return
        asked = self._event_order          # K1: asked before the lock, for the event's own agent
        order = asked[1] if asked is not None and asked[0] == agent else None
        k = (int(t // 60), agent, sid, model, order or "")
        row = self.smin.setdefault(k, [0, 0, 0, 0, 0])
        for i, v in enumerate(values):
            row[i] += v

    def track_orders(self, order_of):
        """v19.2 (A5): give the store the board's picked orders; the first time, the store notes when it began, so an
        order picked before it says its sessions are not all on record. K1 (first-day faults): asked outside the lock,
        ORDER_WAIT at most (the order_of setter)."""
        self.order_of = order_of
        with self.lock:
            self.db.execute("INSERT INTO meta(k, v) VALUES ('orders_since', ?) ON CONFLICT(k) DO NOTHING",
                            (repr(self.clock()),))

    def _anomaly(self, now, aid, sid, kind, tokens=0):
        self.anomaly_ops.append((now, self._row(aid)[0], sid, kind, int(tokens)))

    def _no_usage(self, c, aid, a, now):
        """v16.7 (K2): the plugin's count of requests with no usage (cumulative per session; absent means none). Its
        increase goes to the ledger as `no_usage`, at the activity of the last call, never as a call of zero tokens.
        v19.2 (A6): per session, as the tokens: the first figure of a session only re-learned is a baseline; a drop adds
        nothing and is an anomaly."""
        n = a.get("no_usage", 0)
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            return
        sid, m = self._key(c, aid, a)
        prev = m["nu"]
        if prev is None:
            m["nu"] = n
            return
        if n < prev:
            self._anomaly(now, aid, sid, "dip")
            return
        m["nu"] = n
        if n > prev:
            act = self.act.get(aid) or "other"
            self._record(aid, now, act, [0, 0, 0, 0, 0, 0, n - prev])

    def _tokens(self, c, aid, a, now):
        """v19.2 (A6): each session's own increase, once. Totals are kept per session (high marks per kind): a counter
        lower than its mark adds nothing (an anomaly), and one session's figures are never compared with another's."""
        tok = a.get("tokens")
        if not isinstance(tok, dict):
            return
        now_t = tuple(tok.get(k, 0) for k in TOKEN_KINDS)
        if any(not isinstance(x, int) or isinstance(x, bool) for x in now_t) or "input" not in tok or "output" not in tok:
            return
        sid, m = self._key(c, aid, a)
        prev, last_t = m["tok"], m["t"]
        if prev is None:
            m["tok"], m["t"] = now_t, now
            return      # the first figure of a session only re-learned: its past is not this minute's usage
        if any(x < y for x, y in zip(now_t, prev)):
            self._anomaly(now, aid, sid, "dip")
        delta = tuple(max(0, x - y) for x, y in zip(now_t, prev))
        m["tok"] = tuple(max(x, y) for x, y in zip(now_t, prev))
        if not any(delta):
            return
        minutes = max(1.0, (now - last_t) / 60.0) if last_t is not None else 1.0
        m["t"] = now
        if self.minute_bound and sum(delta) > self.minute_bound * minutes:
            self._anomaly(now, aid, sid, "bound", sum(delta))
            return      # never added; counting goes on from this reading
        w = weighted(dict(zip(TOKEN_KINDS, delta)), a.get("model"), self._row(aid)[1])
        self._ledger_tokens(aid, now, list(delta))
        self._spent(aid, sid, now, list(delta) + [0])
        turn = self.wake.get(self._row(aid)[0])
        if turn is not None:
            turn["w"] += row_weight(self._row(aid)[2], list(delta), self._row(aid)[1])     # as the ledger weighs
        k = (int(now // 60), aid)
        self.usage[k] = self.usage.get(k, 0) + w
        key = self.live.get(aid)
        if key:
            self.run_add.setdefault(key, [0, 0])[1] += w
        run = self.subrun.get(aid)
        if run is not None:
            add = self.sub_add.setdefault(run["key"], [0, 0, 0, 0, 0])
            for i, v in enumerate(delta):
                add[i + 1] += v

    # ------------------------------------------------------------------ the ledger (v15, K8)
    def _row(self, aid):
        """A row id -> (agent stem, subagent type or "", model): a subagent's tokens are its own, under its parent."""
        c = self.cur.get(aid)
        a = c["agent"] if c else {"id": aid}
        if a.get("kind") == "subagent" or (c is None and "/" in aid):
            agent = a.get("parent") or aid.split("/", 1)[0]
            sub = a.get("name") or aid.split("/", 1)[1].split("~", 1)[0]
        else:
            agent, sub = aid, ""
        model = None
        if self.model_of is not None:
            try:
                model = self.model_of(a)
            except Exception:
                model = None
        return agent, sub, model or a.get("model") or ""

    def _effort(self, aid, fresh=False):
        """v19.6 (K3): the effort this row's session (or subagent run) began at: effort_of, read when it began (fresh)
        or when the store first meets it, and kept; "" without a source."""
        if fresh or aid not in self.effort_at:
            agent, sub, _ = self._row(aid)
            level = None
            if self.effort_of is not None:
                try:
                    level = self.effort_of(agent, sub)
                except Exception:
                    level = None
            self.effort_at[aid] = level or ""
        return self.effort_at[aid]

    def _ledger_add(self, aid, t, activity, values, tool=None):
        agent, sub, model = self._row(aid)
        task = None
        if self.task_of is not None:
            try:
                task = self.task_of(agent, sub, t)
            except Exception:
                task = None
        if self.activity_of is not None:
            try:
                activity = self.activity_of(agent, sub, task, t, activity) or activity
            except Exception:
                pass
        minute = int(t // 60)
        key = (minute, agent, sub, model, activity, task or "")
        row = self.ledger.setdefault(key, [0, 0, 0, 0, 0, 0, 0])   # v16.7: + no_usage
        self.ledger_effort[key] = self._effort(aid)
        for i, v in enumerate(values):
            row[i] += v
        if tool:
            k = (minute, agent, sub, tool)
            self.ledger_tools[k] = self.ledger_tools.get(k, 0) + 1

    def _record(self, aid, t, activity, values, tool=None):
        """A turn's orientation is held until the turn ends (K2): it goes to the turn's first edit, if any."""
        if activity == "orientation":
            self.held.setdefault(aid, []).append((t, values, tool))
        else:
            self._ledger_add(aid, t, activity, values, tool)

    def _settle(self, aid):
        held = self.held.pop(aid, None)
        act = self.turn_edit.pop(aid, None) or "orientation"
        for t, values, tool in held or ():
            self._ledger_add(aid, t, act, values, tool)

    def _ledger_call(self, aid, t, activity, tool):
        activity = activity if activity in ACTIVITIES and activity != "rework" else "other"
        self.act[aid] = activity
        if activity in ("code", "tests") and aid not in self.turn_edit:
            self.turn_edit[aid] = activity
        name = tool if isinstance(tool, str) and 0 < len(tool) <= 64 else None
        self._record(aid, t, activity, [0, 0, 0, 0, 1, 0, 0], name)

    def _session_start(self, aid, t, real=True, sid=None):
        """A session the collector had not seen. real: the plugin's hello marked it the session's start (v15 review);
        otherwise it is only re-learned (a collector restart, the 409 resend): no start, its totals and its last call's
        activity stand, and tokens before its next call are `other`, never startup."""
        if not real:
            if aid not in self.act:
                self.relearned.add(aid)
            return
        self.relearned.discard(aid)
        self._settle(aid)
        self.act.pop(aid, None)
        level = self._effort(aid, fresh=True)          # v19.6 (K3): the level this session began at
        # a new session's totals start from nothing, when this store saw the last one's; after the collector's own
        # restart it saw none, and the first figure stays a baseline (a running session is never counted twice)
        # v19.2 (A6): with the session's id, that session alone starts from nothing; without one (an older collector),
        # the row's one running total does, as before
        if sid is not None:
            self.fresh.add((aid, sid))
            if self._row(aid)[1] == "":
                self.started.add(sid)
                self.sess_ops.append(("INSERT INTO sessions(session, agent, t0, effort) VALUES (?, ?, ?, ?) "
                                      "ON CONFLICT(session) DO NOTHING", (sid, self._row(aid)[0], t, level)))
        elif aid in self.cur and (self.cur[aid].get("sessions", {}).get(None) or {}).get("tok") is not None:
            self.cur[aid]["sessions"][None]["tok"] = (0,) * len(TOKEN_KINDS)
        self._ledger_add(aid, t, "startup", [0, 0, 0, 0, 0, 1, 0])

    def _ledger_tokens(self, aid, t, delta):
        act = self.act.get(aid)
        if act is None:     # no call yet this session: loading the rules, or a subagent's first request
            c = self.cur.get(aid)
            act = "other" if (c and c["agent"].get("kind") == "subagent") or aid in self.relearned else "startup"
        self._record(aid, t, act, delta + [0, 0, 0])

    def _wake_call(self, aid, did):
        """v17.9 (K3): a call in an open wake-up of its agent (a subagent's in its parent's)."""
        turn = self.wake.get(self._row(aid)[0])
        if turn is not None:
            turn["calls"] += 1
            turn["did"] = turn["did"] or did

    def turns(self, frm=None, to=None):
        """v17.9 (K3): the wake-ups recorded, oldest first: [{agent, t0, t1, did, calls, w}]."""
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT agent, t0, t1, did, calls, w FROM turns WHERE marked = 0 AND t0 >= ? AND t0 < ? ORDER BY t0",
                                  (frm if frm is not None else float("-inf"), to if to is not None else float("inf"))).fetchall()
        return [{"agent": a, "t0": t0, "t1": t1, "did": bool(d), "calls": n, "w": w} for a, t0, t1, d, n, w in got]

    def wakeups(self, tz, frm=None, to=None):
        """v17.9 (K3): per agent per day: [{day, agent, wakeups, nothing, nothing_w}], oldest day first."""
        out = {}
        for t in self.turns(frm, to):
            day = datetime.datetime.fromtimestamp(t["t0"], tz).date().isoformat()
            r = out.setdefault((day, t["agent"]), {"day": day, "agent": t["agent"], "wakeups": 0, "nothing": 0, "nothing_w": 0})
            r["wakeups"] += 1
            if not t["did"]:
                r["nothing"] += 1
                r["nothing_w"] += t["w"]
        return [out[k] for k in sorted(out)]

    def _call(self, aid, t):
        k = (int(t // 60), aid)
        self.calls[k] = self.calls.get(k, 0) + 1
        key = self.live.get(aid)
        if key:
            self.run_add.setdefault(key, [0, 0])[0] += 1
        run = self.subrun.get(aid)
        if run is not None:
            self.sub_add.setdefault(run["key"], [0, 0, 0, 0, 0])[0] += 1

    def _removed(self, aid, now):
        self.relearned.discard(aid)
        self.ops.append(("DELETE FROM lanes_now WHERE id = ?", (aid,)))
        key = self.live.pop(aid, None)
        if key:
            self.ops.append(("UPDATE runs SET t1 = ?, outcome = 'done' WHERE key = ?", (now, key)))
        self.subrun.pop(aid, None)
        self.fresh.discard((aid, None))
        if aid in self.cur:
            self._state(aid, None, now)
            del self.cur[aid]

    def record_usage(self, t, used_pct, source, resets_at):
        """One weekly-usage reading (usage_source calls this for every new reading). At most one a minute is kept while
        the source and the week stay the same."""
        with self.lock:
            last = self.last_usage
            if (last is not None and last[1] == source and abs(last[2] - resets_at) < SAME_WEEK
                    and abs(t - last[0]) < USAGE_EVERY):
                return
            self.last_usage = (t, source, resets_at)
            self.ops.append(("INSERT OR REPLACE INTO usage_samples(t, used_pct, source, resets_at) VALUES (?, ?, ?, ?)",
                             (float(t), float(used_pct), str(source), float(resets_at))))

    def record_owed(self, pairs):
        """Item 7: the (agent, mailbox) pairs owed a reply right now, {(agent, mailbox): since
        epoch}. A pair that appears opens a span at its oldest letter's time; one that disappears closes its span now.
        Metadata only: two names and two times."""
        with self.lock:
            now = self.clock()
            gap, self.owed_gap = self.owed_gap, None
            for key in [k for k in self.owed_open if k not in pairs]:
                t1 = now if gap is None else gap
                del self.owed_open[key]
                self.owed_closed[key] = t1
                self.ops.append(("UPDATE owed SET t1 = MAX(t0, ?) WHERE agent = ? AND recipient = ? AND t1 IS NULL",
                                 (t1, key[0], key[1])))
            for key, since in pairs.items():
                if key not in self.owed_open:
                    t0 = min(float(since), now)
                    t0 = max(t0, self.owed_closed.get(key, t0))
                    self.owed_open[key] = t0
                    self.ops.append(("INSERT INTO owed(agent, recipient, t0, t1) VALUES (?, ?, ?, NULL)",
                                     (key[0], key[1], t0)))

    def record_mail_open(self, day, n, oldest):
        """Mail health: the open items at the top of the owner's mailbox on a local day (YYYY-MM-DD), as last seen; the last value of a
        day is its end-of-day count. Two numbers per day; kept past the retention (the Health screen reads every day)."""
        with self.lock:
            self.ops.append(("INSERT INTO mail_open(day, open, oldest) VALUES (?, ?, ?) "
                             "ON CONFLICT(day) DO UPDATE SET open = excluded.open, oldest = excluded.oldest",
                             (str(day), int(n), None if oldest is None else int(oldest))))

    def record_goal_counts(self, day, counts):
        """The board (v11): {goal id: (tasks done, tasks)} on a local day (YYYY-MM-DD), as last seen; the last value of a
        day is its end-of-day count, for the week's change. Kept past the retention, like mail_open."""
        with self.lock:
            for goal, (done, total) in sorted(counts.items()):
                self.ops.append(("INSERT INTO goal_days(day, goal, done, total) VALUES (?, ?, ?, ?) "
                                 "ON CONFLICT(day, goal) DO UPDATE SET done = excluded.done, total = excluded.total",
                                 (str(day), str(goal), int(done), int(total))))

    def goal_counts_on(self, day):
        """{goal id: (done, total)} as each goal stood at the end of `day`, or of its last recorded day before it."""
        self.flush()
        with self.lock:
            rows = self.db.execute("SELECT goal, done, total FROM goal_days g WHERE day = (SELECT MAX(day) FROM goal_days "
                                   "WHERE goal = g.goal AND day <= ?)", (str(day),)).fetchall()
        return {g: (d, t) for g, d, t in rows}

    def mail_opens(self):
        """{YYYY-MM-DD: (open, oldest)} for every recorded day."""
        self.flush()
        with self.lock:
            return {d: (n, o) for d, n, o in self.db.execute("SELECT day, open, oldest FROM mail_open").fetchall()}

    def hourly_series(self, resets_at):
        """The week's readings thinned to one an hour (the first, then each at least an hour after the last kept), as
        usage_source keeps its series: [(t, used_pct, source)]. Survives a restart."""
        self.flush()
        with self.lock:
            rows = self.db.execute("SELECT t, used_pct, source FROM usage_samples WHERE resets_at > ? AND resets_at < ? "
                                   "ORDER BY t", (resets_at - SAME_WEEK, resets_at + SAME_WEEK)).fetchall()
        out = []
        for t, v, src in rows:
            if not out or t - out[-1][0] >= 3600:
                out.append((t, v, src))
        return out

    def tick(self):
        """Every TICK seconds: a working agent that went silent turns stale (and back), then flush, then prune."""
        with self.lock:
            now = self.clock()
            for aid, c in list(self.cur.items()):
                if c["state"] is not None:
                    self._state(aid, display_state(c["agent"], now), now)
        self.flush()
        self.beat()
        if self.clock() - self.last_prune >= PRUNE_EVERY:
            self.prune()

    def beat(self):
        """The fourth review of #44 (5): meta `beat`, the collector's time, every tick whether anything was flushed or
        not: the loop reads lanes under a beat older than its bound as no lanes (bin/fleetfresh.read_lanes)."""
        with self.lock:
            try:
                self.db.execute("INSERT INTO meta(k, v) VALUES ('beat', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
                                (repr(self.clock()),))
            except sqlite3.Error:
                pass

    def keep_failing(self, failing):
        """v21.4 (K3): meta `failing`, the collector's parts that keep failing as Health shows them, for the watcher's
        status file, which reads this database and never asks the collector."""
        value = json.dumps(failing, sort_keys=True)
        if value == getattr(self, "_failing", None):
            return
        with self.lock:
            try:
                self.db.execute("INSERT INTO meta(k, v) VALUES ('failing', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
                                (value,))
                self._failing = value
            except sqlite3.Error:
                pass

    # ------------------------------------------------------------------ disk
    def flush(self):
        with self.lock:
            if not (self.ops or self.calls or self.usage or self.run_add or self.ledger or self.ledger_tools
                    or self.anomaly_ops or self.smin or self.sess_ops or self.sub_add):
                return
            ops, calls, usage, run_add = self.ops, self.calls, self.usage, self.run_add
            anomalies, self.anomaly_ops = self.anomaly_ops, []
            smin, self.smin = self.smin, {}
            sub_add, self.sub_add = self.sub_add, {}
            ops = ops + self.sess_ops
            self.sess_ops = []
            ledger, tools = self.ledger, self.ledger_tools
            efforts, self.ledger_effort = self.ledger_effort, {}
            self.ops, self.calls, self.usage, self.run_add = [], {}, {}, {}
            self.ledger, self.ledger_tools = {}, {}
            try:
                self.db.execute("BEGIN")
                for sql, params in ops:
                    self.db.execute(sql, params)
                self.db.executemany("INSERT INTO calls(minute, agent, n) VALUES (?, ?, ?) "
                                    "ON CONFLICT(minute, agent) DO UPDATE SET n = n + excluded.n",
                                    [(m, a, n) for (m, a), n in calls.items()])
                self.db.executemany("INSERT INTO usage(minute, agent, w) VALUES (?, ?, ?) "
                                    "ON CONFLICT(minute, agent) DO UPDATE SET w = w + excluded.w",
                                    [(m, a, w) for (m, a), w in usage.items()])
                self.db.executemany("UPDATE runs SET calls = calls + ?, w = w + ? WHERE key = ?",
                                    [(v[0], v[1], k) for k, v in run_add.items()])
                self.db.executemany(
                    "INSERT INTO ledger(minute, agent, sub, model, activity, task, input, output, cache_read, cache_write, "
                    "calls, starts, no_usage, w, effort) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(minute, agent, sub, model, activity, task) DO UPDATE SET input = input + excluded.input, "
                    "output = output + excluded.output, cache_read = cache_read + excluded.cache_read, "
                    "cache_write = cache_write + excluded.cache_write, calls = calls + excluded.calls, "
                    "starts = starts + excluded.starts, no_usage = no_usage + excluded.no_usage, w = w + excluded.w, "
                    "effort = CASE WHEN excluded.effort != '' THEN excluded.effort ELSE effort END",
                    [k + tuple(v) + (row_weight(k[3], v[:4], k[2]), efforts.get(k, "")) for k, v in ledger.items()])
                self.db.executemany("UPDATE subagent_runs SET calls = calls + ?, input = input + ?, output = output + ?, "
                                    "cache_read = cache_read + ?, cache_write = cache_write + ? WHERE key = ?",
                                    [tuple(v) + (k,) for k, v in sub_add.items()])
                self.db.executemany("INSERT INTO ledger_tools(minute, agent, sub, tool, n) VALUES (?, ?, ?, ?, ?) "
                                    "ON CONFLICT(minute, agent, sub, tool) DO UPDATE SET n = n + excluded.n",
                                    [k + (n,) for k, n in tools.items()])
                self.db.executemany("INSERT INTO ledger_anomalies(t, agent, session, kind, tokens) VALUES (?, ?, ?, ?, ?)",
                                    anomalies)
                self.db.executemany(
                    "INSERT INTO session_minutes(minute, agent, session, model, ord, input, output, cache_read, "
                    "cache_write, calls) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(minute, agent, session, model, "
                    "ord) DO UPDATE SET input = input + excluded.input, output = output + excluded.output, "
                    "cache_read = cache_read + excluded.cache_read, cache_write = cache_write + excluded.cache_write, "
                    "calls = calls + excluded.calls", [k + tuple(v) for k, v in smin.items()])
                self.db.execute("INSERT INTO meta(k, v) VALUES ('flushed', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
                                (repr(self.clock()),))
                self.db.execute("COMMIT")
            except sqlite3.Error:
                try:
                    self.db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass

    def prune(self):
        self.flush()
        with self.lock:
            now = self.clock()
            self.last_prune = now
            try:
                self.db.execute("BEGIN")
                if self.retention is not None:     # 0 keeps everything (v15's default)
                    cut = now - self.retention
                    self.db.execute("DELETE FROM segments WHERE t1 IS NOT NULL AND t1 < ?", (cut,))
                    self.db.execute("DELETE FROM calls WHERE minute < ?", (int(cut // 60),))
                    self.db.execute("DELETE FROM usage WHERE minute < ?", (int(cut // 60),))
                    self.db.execute("DELETE FROM runs WHERE t1 IS NOT NULL AND t1 < ?", (cut,))
                    self.db.execute("DELETE FROM tasks WHERE t < ?", (cut,))
                    self.db.execute("DELETE FROM usage_samples WHERE t < ?", (cut,))
                    self.db.execute("DELETE FROM context_samples WHERE t < ?", (cut,))
                    self.db.execute("DELETE FROM turns WHERE t1 < ?", (cut,))
                    self.db.execute("DELETE FROM owed WHERE t1 IS NOT NULL AND t1 < ?", (cut,))
                if self.ledger_retention is not None:   # the ledger's own; the history's never reaches it
                    lcut = int((now - self.ledger_retention) // 60)
                    self.db.execute("DELETE FROM ledger WHERE minute < ?", (lcut,))
                    self.db.execute("DELETE FROM ledger_tools WHERE minute < ?", (lcut,))
                self.db.execute("COMMIT")
            except sqlite3.Error:
                try:
                    self.db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass

    # ------------------------------------------------------------------ reads for the Efficiency screen (v15)
    LEDGER_COLS = ("minute", "agent", "sub", "model", "activity", "task", "input", "output", "cache_read", "cache_write",
                   "calls", "starts", "weighted_only", "w", "estimated", "no_usage",    # estimated, no_usage: v16.7 (K2)
                   "marked")                                                         # v19.2 (A8)

    def ledger_rows(self, frm=None, to=None, marked=False):
        """The ledger's rows as dicts, oldest first, between two epoch times (None: everything kept). v19.2 (A8): the
        rows the ledger fault wrote, marked by `factory ledger repair`, are left out unless marked=True (the export and
        /api/ledger, which keep every row and say which)."""
        self.flush()
        lo = int(frm // 60) if frm is not None else -(1 << 62)
        hi = int(to // 60) if to is not None else 1 << 62
        with self.lock:
            got = self.db.execute("SELECT %s FROM ledger WHERE minute >= ? AND minute < ?%s ORDER BY minute"
                                  % (", ".join(self.LEDGER_COLS), "" if marked else " AND marked = 0"), (lo, hi)).fetchall()
        return [dict(zip(self.LEDGER_COLS, r)) for r in got]

    def marked_minutes(self):
        """v19.2 (A8): the minutes (epoch minutes) holding a marked ledger row, in order: no figure reads them, and a
        chart marks them, so a gap is never read as a quiet time."""
        self.flush()
        with self.lock:
            return [r[0] for r in self.db.execute("SELECT DISTINCT minute FROM ledger WHERE marked = 1 ORDER BY minute")]

    def marked_hours(self, since=None):
        """v19.2 (A8): the hours (epoch hours) holding a marked minute, since an epoch time (None: all), in order."""
        lo = -(1 << 62) if since is None else int(since // 60)
        return sorted({m // 60 for m in self.marked_minutes() if m >= lo})

    def tool_rows(self, frm=None, to=None):
        """v18.3 (K4): the ledger's calls by tool name, [{minute, agent, sub, tool, n}], oldest first."""
        self.flush()
        lo = int(frm // 60) if frm is not None else -(1 << 62)
        hi = int(to // 60) if to is not None else 1 << 62
        with self.lock:
            got = self.db.execute("SELECT minute, agent, sub, tool, n FROM ledger_tools WHERE minute >= ? AND minute < ? "
                                  "ORDER BY minute", (lo, hi)).fetchall()
        return [{"minute": m, "agent": a, "sub": s, "tool": t, "n": n} for m, a, s, t, n in got]

    def context_rows(self, frm=None, to=None):
        """v18.3 (K4): each main session's context samples, [{agent, t, tokens}], oldest first."""
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT agent, t, tokens FROM context_samples WHERE t >= ? AND t < ? ORDER BY t",
                                  (frm if frm is not None else float("-inf"), to if to is not None else float("inf"))).fetchall()
        return [{"agent": a, "t": t, "tokens": n} for a, t, n in got]

    def run_rows(self, frm=None, to=None):
        """v18.3 (K4): each subagent run, [{row, parent, name, t0, t1, calls, w, outcome}], by start."""
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT row, parent, name, t0, t1, calls, CASE WHEN marked = 1 THEN 0 ELSE w END, "
                                  "outcome FROM runs WHERE t0 >= ? AND t0 < ? "
                                  "ORDER BY t0", (frm if frm is not None else float("-inf"),
                                                  to if to is not None else float("inf"))).fetchall()
        return [dict(zip(("row", "parent", "name", "t0", "t1", "calls", "w", "outcome"), r)) for r in got]

    def mark_fitted(self, frm, to):
        """v16.7 (K2): the rows between two epoch times are covered by the meter's fit: no longer estimated."""
        self.flush()
        with self.lock:
            self.db.execute("UPDATE ledger SET estimated = 0 WHERE estimated = 1 AND marked = 0 AND minute >= ? AND minute < ?",
                            (int(frm // 60), int(to // 60) + 1))

    def calls_without_tokens(self, tz, days=7):
        """v16.7 (K2): [{day, agent, n}] for the requests the plugin saw with no usage, per agent per day, over the last
        `days` days (the project's time zone), oldest day first."""
        self.flush()
        lo = self.clock() - days * 86400.0
        with self.lock:
            got = self.db.execute("SELECT minute, agent, no_usage FROM ledger WHERE no_usage > 0 AND marked = 0 AND minute >= ?",
                                  (int(lo // 60),)).fetchall()
        out = {}
        for minute, agent_, n in got:
            day = datetime.datetime.fromtimestamp(minute * 60.0, tz).date().isoformat()
            out[(day, agent_)] = out.get((day, agent_), 0) + n
        return [{"day": d, "agent": a, "n": n} for (d, a), n in sorted(out.items())]

    ORDER_COLS = ("order", "agent", "type", "model", "sessions", "start_sizes", "picked", "ended", "how",
                  "sessions_on_record", "calls", "input", "output", "cache_read", "cache_write", "subagents", "effort")
    SUBAGENT_COLS = ("name", "model", "start_size", "calls", "input", "output", "cache_read", "cache_write", "effort")

    def refresh_orders(self, info):
        """v19.2 (A5): one row per order whose tokens the store holds, from those tokens and `info` (order_costs:
        {order: {agent, type, picked, ended, how}}), written to the orders table; -> the rows, by when picked. The
        sessions, in the order they began on it, with each one's start size (None: a session only re-learned).
        v19.4 (K6): and its subagents' runs, by when each began: [{name, model, start_size, calls, the four kinds,
        tokens}], each the subagent's own (never in the session's figures). An order only its subagents spent on has
        a row too."""
        self.flush()
        with self.lock:
            since = self.db.execute("SELECT v FROM meta WHERE k = 'orders_since'").fetchone()
            since = float(since[0]) if since else None
            # the review of #47 (10h): a model changed mid-order is the one that spent the most tokens, never a key
            # made of both, which no weight table holds
            most = {}
            for o, a, m, t in self.db.execute("SELECT ord, agent, model, SUM(input + output + cache_read + cache_write) "
                                              "FROM session_minutes WHERE ord != '' GROUP BY ord, agent, model"):
                if (o, a) not in most or (t or 0, m or "") > most[(o, a)][0]:
                    most[(o, a)] = ((t or 0, m or ""), m)
            sums = self.db.execute("SELECT ord, agent, NULL, SUM(calls), SUM(input), "
                                   "SUM(output), SUM(cache_read), SUM(cache_write) FROM session_minutes WHERE ord != '' "
                                   "GROUP BY ord, agent").fetchall()
            first = self.db.execute("SELECT m.ord, m.session, MIN(m.minute), s.t0, s.start_size, s.effort "
                                    "FROM session_minutes m "
                                    "LEFT JOIN sessions s ON s.session = m.session WHERE m.ord != '' "
                                    "GROUP BY m.ord, m.session").fetchall()
            subs = self.db.execute("SELECT ord, agent, name, model, start_size, calls, input, output, cache_read, "
                                   "cache_write, effort FROM subagent_runs WHERE ord != '' ORDER BY t0, key").fetchall()
        runs = {}
        for o, agent_, *vals in subs:
            r = dict(zip(self.SUBAGENT_COLS, vals))
            r["tokens"] = r["input"] + r["output"] + r["cache_read"] + r["cache_write"]
            runs.setdefault((o, agent_), []).append(r)
        have = {(r[0], r[1]) for r in sums}
        sums = list(sums) + [(o, a, None, 0, 0, 0, 0, 0) for (o, a) in runs if (o, a) not in have]
        sess = {}
        for o, sid, minute, t0, size, level in sorted(first, key=lambda r: (r[0], r[2], r[3] if r[3] is not None else 0)):
            sess.setdefault(o, []).append((sid, size, level or ""))
        rows = []
        for o, agent_, models, calls, i, out, cr, cw in sums:
            meta = info.get(o) or {}
            picked = meta.get("picked")
            rows.append({"order": o, "agent": agent_, "type": meta.get("type"),
                         "model": most[(o, agent_)][1] if (o, agent_) in most else models,
                         "sessions": [x[0] for x in sess.get(o, [])], "start_sizes": [x[1] for x in sess.get(o, [])],
                         "picked": picked, "ended": meta.get("ended"), "how": meta.get("how"),
                         "sessions_on_record": bool(picked is not None and since is not None and picked >= since),
                         "calls": calls, "input": i, "output": out, "cache_read": cr, "cache_write": cw,
                         "subagents": runs.get((o, agent_), []),
                         # v19.6 (K3): the level its last session began at (each session's is fixed at its start)
                         "effort": next((x[2] for x in reversed(sess.get(o, [])) if x[2]), "")})
        rows.sort(key=lambda r: (r["picked"] is None, r["picked"] or 0, r["order"]))
        import json as _json
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany("INSERT OR REPLACE INTO orders(ord, agent, type, model, sessions, start_sizes, picked, "
                                "ended, how, on_record, calls, input, output, cache_read, cache_write, subagents, effort) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                [(r["order"], r["agent"], r["type"], r["model"], _json.dumps(r["sessions"]),
                                  _json.dumps(r["start_sizes"]), r["picked"], r["ended"], r["how"],
                                  int(r["sessions_on_record"]), r["calls"], r["input"], r["output"], r["cache_read"],
                                  r["cache_write"], _json.dumps(r["subagents"]), r["effort"]) for r in rows])
            self.db.execute("COMMIT")
        return rows

    def add_probes(self, rows):
        """v19.6 (K2): `factory probe`'s rows (bin/fleetprobe.py's probes.jsonl) in the start-size record, marked as
        probes and on no order, so never an order's cost; a row already added is not added again."""
        got = []
        for r in rows:
            try:
                t, name = float(r["t"]), str(r["name"])
            except (KeyError, TypeError, ValueError):
                continue
            size = r.get("start_size") if isinstance(r.get("start_size"), int) else None
            got.append(("probe:%r:%s/%s" % (t, r.get("type"), name), "", str(r.get("agent") or ""), name,
                        r.get("model"), t, size))
        if not got:
            return
        self.flush()
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany("INSERT OR IGNORE INTO subagent_runs(key, ord, agent, name, model, t0, start_size, probe) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, 1)", got)
            self.db.execute("COMMIT")

    def add_checks(self, name, rows):
        """v21.6 (K2): the usage checks (bin/usagecheck.py's checks.jsonl) in the ledger as an agent of their own name,
        on no order: a row a minute and model, written again as a whole, so a file read twice counts once."""
        got = {}
        cut = None if self.ledger_retention is None else int((self.clock() - self.ledger_retention) // 60)
        for r in rows:
            try:
                tokens = r["tokens"]
                values = [int(tokens.get(k) or 0) for k in TOKEN_KINDS]
                key = (int(float(r["t"]) // 60), next((m for m in ("Opus", "Sonnet", "Haiku", "Fable")
                                                      if m.lower() in str(r.get("model")).lower()), ""))
            except (AttributeError, KeyError, TypeError, ValueError):
                continue                             # a check that got no answer of its own cost nothing that is known
            if cut is not None and key[0] < cut:     # what the ledger's retention let go stays gone
                continue
            row = got.setdefault(key, [0] * (len(TOKEN_KINDS) + 1))
            for i, v in enumerate(values + [1]):
                row[i] += v
        self.flush()
        with self.lock:
            first = self.db.execute("SELECT MIN(minute) FROM ledger WHERE agent != ?", (name,)).fetchone()[0]
            got = {} if first is None else {k: row for k, row in got.items() if k[0] >= first}
            if not got:                              # the ledger begins with an agent's first row, never with a check
                return
            try:
                self.db.execute("BEGIN")
                self.db.executemany(
                    "INSERT INTO ledger(minute, agent, sub, model, activity, task, %s, calls, w) "
                    "VALUES (?, ?, '', ?, 'other', '', ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(minute, agent, sub, model, activity, task) DO UPDATE SET calls = excluded.calls, w = excluded.w, "
                    "%s WHERE excluded.calls > calls" % (", ".join(TOKEN_KINDS),
                                                         ", ".join("%s = excluded.%s" % (k, k) for k in TOKEN_KINDS)),
                    [(minute, name, model) + tuple(row) + (row_weight(model, row[:4]),)
                     for (minute, model), row in got.items()])
                self.db.execute("COMMIT")
            except sqlite3.Error:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                raise

    def subagent_starts(self):
        """v19.6 (K2): every subagent run's and probe's start, oldest first: [{name, agent, t, start_size, probe}]."""
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT name, agent, t0, start_size, probe FROM subagent_runs ORDER BY t0, key").fetchall()
        return [{"name": n, "agent": a, "t": t, "start_size": s, "probe": bool(p)} for n, a, t, s, p in got]

    def about_runs(self, agents):
        """v22.2 (K5): the runs of these agents' subagents whose description names an order: [(its identity, wo27, start, tokens)]."""
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT about, t0, input + output + cache_read + cache_write, agent FROM subagent_runs "
                                  "WHERE about != '' AND probe = 0 ORDER BY t0, key").fetchall()
        return [(order, t0, n or 0) for order, t0, n, agent in got if agent in agents]

    def subagent_days(self, tz, frm=None, to=None):
        """v19.6 (K2): per subagent type per day (the factory's), a run counted on the day it began: runs, tokens, and
        the tokens of the runs that served an order. A probe is not a run. -> [{day, name, runs, tokens, served}]."""
        import datetime as _dt
        self.flush()
        with self.lock:
            got = self.db.execute("SELECT name, t0, ord, input + output + cache_read + cache_write FROM subagent_runs "
                                  "WHERE probe = 0 AND t0 >= ? AND t0 < ?",
                                  (frm if frm is not None else -1e18, to if to is not None else 1e18)).fetchall()
        days = {}
        for name, t0, order, tokens in got:
            day = _dt.datetime.fromtimestamp(t0, tz).strftime("%Y-%m-%d")
            d = days.setdefault((day, name or ""), {"day": day, "name": name or "", "runs": 0, "tokens": 0, "served": 0})
            d["runs"] += 1
            d["tokens"] += tokens or 0
            if order:
                d["served"] += tokens or 0
        return [days[k] for k in sorted(days)]

    def order_timeline(self, frm, to):
        """v19.6 (K4): {agent stem: [(epoch minute, order)]} in time order between two epoch times: each minute a main
        session spent under the order its agent had picked ("" for none), and each subagent run's start under its
        order. A ledger row is the order its agent last had (work_source.order_at)."""
        self.flush()
        lo, hi = int(frm // 60), int(to // 60) + 1
        with self.lock:
            got = [(int(m), a, o) for m, a, o in self.db.execute(
                "SELECT DISTINCT minute, agent, ord FROM session_minutes WHERE minute >= ? AND minute < ?", (lo, hi))]
            got += [(int(t0 // 60), a, o) for t0, a, o in self.db.execute(
                "SELECT t0, agent, ord FROM subagent_runs WHERE t0 >= ? AND t0 < ? AND probe = 0", (lo * 60.0, hi * 60.0))]
        out = {}
        for m, agent, o in got:
            out.setdefault(agent, set()).add((m, o or ""))
        return {a: sorted(v) for a, v in out.items()}

    def order_passes(self, cuts):
        """v19.6 (K4): {order: epoch time} (its first denial) -> {order: {"first": row, "second": row}}, each row shaped
        as an order's (agent, model, the four kinds, subagents) for work_source.cost_of: the session's tokens by its
        minutes before the time and from it, each subagent run by its start."""
        self.flush()
        out = {}
        with self.lock:
            for oid, t in cuts.items():
                cut = int(t // 60)
                passes = {}
                for name, cond in (("first", "<"), ("second", ">=")):
                    own = self.db.execute(
                        "SELECT agent, model, SUM(input), SUM(output), SUM(cache_read), SUM(cache_write) "
                        "FROM session_minutes WHERE ord = ? AND minute %s ? GROUP BY agent, model "
                        "ORDER BY SUM(input + output + cache_read + cache_write) DESC" % cond, (oid, cut)).fetchall()
                    subs = self.db.execute(
                        "SELECT name, model, input, output, cache_read, cache_write FROM subagent_runs "
                        "WHERE ord = ? AND probe = 0 AND t0 %s ? ORDER BY t0, key" % cond, (oid, t)).fetchall()
                    kinds = [sum(r[i] or 0 for r in own) for i in range(2, 6)]
                    passes[name] = dict(zip(TOKEN_KINDS, kinds), agent=own[0][0] if own else None,
                                        model=own[0][1] if own else None, start_sizes=[None],
                                        subagents=[dict(zip(TOKEN_KINDS, r[2:6]), name=r[0], model=r[1]) for r in subs])
                out[oid] = passes
        return out

    def session_models(self):
        """v19.6 (K3): every main session the store saw begin, by when: [{session, agent, t0, model, order}], the model
        and the order of the minute it first spent in (session_minutes), None while it has spent nothing. The first
        review of #49 (figures 2): the order tells the planner's jobs apart."""
        self.flush()
        with self.lock:
            got = self.db.execute(
                "SELECT s.session, s.agent, s.t0, (SELECT m.model FROM session_minutes m WHERE m.session = s.session "
                "ORDER BY m.minute LIMIT 1), (SELECT m.ord FROM session_minutes m WHERE m.session = s.session "
                "ORDER BY m.minute LIMIT 1) FROM sessions s ORDER BY s.t0, s.session").fetchall()
        return [{"session": sid, "agent": agent, "t0": t0, "model": model or None, "order": order or None}
                for sid, agent, t0, model, order in got]

    def orders_since(self):
        """The review of #47 (data 4): when the store began counting order costs (meta orders_since), or None."""
        with self.lock:
            row = self.db.execute("SELECT v FROM meta WHERE k = 'orders_since'").fetchone()
        return float(row[0]) if row else None

    def order_rows(self):
        """v19.4 (K6): the orders table as refresh_orders last wrote it, by when picked (for the data tools)."""
        self.flush()
        import json as _json
        with self.lock:
            got = self.db.execute("SELECT ord, agent, type, model, sessions, start_sizes, picked, ended, how, on_record, "
                                  "calls, input, output, cache_read, cache_write, subagents, effort FROM orders").fetchall()
        rows = []
        for g in got:
            r = dict(zip(self.ORDER_COLS, g))
            r["sessions"], r["start_sizes"] = _json.loads(r["sessions"]), _json.loads(r["start_sizes"])
            r["sessions_on_record"] = bool(r["sessions_on_record"])
            r["subagents"] = _json.loads(r["subagents"]) if r["subagents"] else []
            rows.append(r)
        rows.sort(key=lambda r: (r["picked"] is None, r["picked"] or 0, r["order"]))
        return rows

    def order_day_rows(self, tz, frm=None, to=None):
        """v19.2 (A5): the main sessions' tokens by day and order, an order's row carrying what the orders table holds
        of it, and one no-order row per agent per day (order ""): together, the day's ledger for its main sessions."""
        self.flush()
        lo = int(frm // 60) if frm is not None else -(1 << 62)
        hi = int(to // 60) if to is not None else 1 << 62
        import json as _json
        with self.lock:
            got = self.db.execute("SELECT minute, agent, session, model, ord, input, output, cache_read, cache_write, "
                                  "calls FROM session_minutes WHERE minute >= ? AND minute < ?", (lo, hi)).fetchall()
            meta = {r[0]: r for r in self.db.execute("SELECT ord, type, sessions, start_sizes, picked, ended, how, "
                                                       "on_record, subagents, effort FROM orders").fetchall()}
        out = {}
        for minute, agent_, sid, model, o, i, op, cr, cw, calls in got:
            day = datetime.datetime.fromtimestamp(minute * 60.0, tz).date().isoformat()
            r = out.get((day, o, agent_))
            if r is None:
                m = meta.get(o)
                r = out[(day, o, agent_)] = {
                    "day": day, "order": o, "agent": agent_, "type": m[1] if m else None, "model": set(),
                    "sessions": _json.loads(m[2]) if m else [], "start_sizes": _json.loads(m[3]) if m else [],
                    "picked": m[4] if m else None, "ended": m[5] if m else None, "how": m[6] if m else None,
                    "sessions_on_record": bool(m[7]) if m else None, "calls": 0, "input": 0, "output": 0,
                    "cache_read": 0, "cache_write": 0, "subagents": _json.loads(m[8]) if m and m[8] else [],
                    "effort": m[9] if m else ""}
            r["model"].add(model)
            for k, v in (("input", i), ("output", op), ("cache_read", cr), ("cache_write", cw), ("calls", calls)):
                r[k] += v
        rows = [dict(r, model="+".join(sorted(r["model"]))) for _, r in sorted(out.items())]
        return rows

    def anomalies(self, tz, days=7):
        """v19.2 (A6): [{day, agent, kind, n, tokens}] for the readings the ledger did not add (a dip within one session,
        or a minute past the bound), per agent per day over the last `days` days, oldest day first. Health shows them;
        nothing else reads them and nobody is woken by them."""
        self.flush()
        lo = self.clock() - days * 86400.0
        with self.lock:
            got = self.db.execute("SELECT t, agent, kind, tokens FROM ledger_anomalies WHERE t >= ?", (lo,)).fetchall()
        out = {}
        for t, agent_, kind, tokens in got:
            day = datetime.datetime.fromtimestamp(t, tz).date().isoformat()
            r = out.setdefault((day, agent_, kind), {"day": day, "agent": agent_, "kind": kind, "n": 0, "tokens": 0})
            r["n"] += 1
            r["tokens"] += tokens
        return [out[k] for k in sorted(out)]

    CONTEXT_BEFORE, CONTEXT_AFTER = 2 * 3600, 6 * 3600     # v17.9 (K1): how far a compaction's sizes are looked for

    def state_at(self, aid, t):
        """v17.9 (K1): (state, since) of the agent's segment at time t, or None when the history has none."""
        self.flush()
        with self.lock:
            row = self.db.execute("SELECT state, t0 FROM segments WHERE agent = ? AND t0 <= ? AND (t1 IS NULL OR t1 > ?) "
                                  "ORDER BY t0 DESC LIMIT 1", (aid, t, t)).fetchone()
        return (row[0], row[1]) if row else None

    def context_around(self, aid, t):
        """v17.9 (K1): (the last context reading before t, the first after it) for a main session, None where there is
        none near enough (CONTEXT_BEFORE, CONTEXT_AFTER): the plugin reads it at each request."""
        self.flush()
        with self.lock:
            before = self.db.execute("SELECT tokens FROM context_samples WHERE agent = ? AND t <= ? AND t >= ? "
                                     "ORDER BY t DESC LIMIT 1", (aid, t, t - self.CONTEXT_BEFORE)).fetchone()
            after = self.db.execute("SELECT tokens FROM context_samples WHERE agent = ? AND t > ? AND t <= ? "
                                    "ORDER BY t LIMIT 1", (aid, t, t + self.CONTEXT_AFTER)).fetchone()
        return (before[0] if before else None, after[0] if after else None)

    _HAS_TOKENS = _HAS_TOKENS

    def not_counted(self, tz):
        """v17.8 (K1): the sessions whose usage stopped arriving: [{agent, sub, calls, last_usage}], where the last hour
        holds tool calls of that agent's (or subagent type's) and no token change, its first call there at least
        NOT_COUNTED_GRACE old. last_usage: when its usage last arrived (YYYY-MM-DDTHH:MM, the project's time zone), None
        when the ledger holds none. It clears as soon as usage returns; nothing is backfilled."""
        self.flush()
        with self.lock:
            return not_counted_in(self.db, self.clock(), tz)

    def meter_samples(self):
        """The weekly usage readings kept: [(t, used_pct, resets_at)], oldest first."""
        self.flush()
        with self.lock:
            return [tuple(r) for r in self.db.execute("SELECT t, used_pct, resets_at FROM usage_samples ORDER BY t").fetchall()]

    def load_rows(self, agents=(), segments=(), calls=(), usage=(), runs=(), samples=(), owed=()):
        """Bulk rows (the dev server's sample history). agents: (id, kind, parent, name, model); segments: (agent, state,
        t0, t1|None); calls / usage: (minute, agent, n); runs: (row, parent, name, t0, t1|None, calls, w, outcome);
        owed: (agent, mailbox, t0, t1|None)."""
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany("INSERT OR REPLACE INTO agents(id, kind, parent, name, model) VALUES (?, ?, ?, ?, ?)", agents)
            self.db.executemany("INSERT INTO segments(agent, state, t0, t1) VALUES (?, ?, ?, ?)", segments)
            self.db.executemany("INSERT INTO calls(minute, agent, n) VALUES (?, ?, ?) "
                                "ON CONFLICT(minute, agent) DO UPDATE SET n = n + excluded.n", calls)
            self.db.executemany("INSERT INTO usage(minute, agent, w) VALUES (?, ?, ?) "
                                "ON CONFLICT(minute, agent) DO UPDATE SET w = w + excluded.w", usage)
            self.db.executemany("INSERT OR REPLACE INTO runs(key, row, parent, name, t0, t1, calls, w, outcome, title) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                                [("%s@%.3f" % (r[0], r[3]),) + tuple(r) for r in runs])
            self.db.executemany("INSERT OR REPLACE INTO usage_samples(t, used_pct, source, resets_at) VALUES (?, ?, ?, ?)", samples)
            self.db.executemany("INSERT INTO owed(agent, recipient, t0, t1) VALUES (?, ?, ?, ?)", owed)
            self.db.execute("COMMIT")

    # ------------------------------------------------------------------ reading
    def query(self, frm, to, bin_minutes):
        """The agents / specialists / live parts of a /api/history response for [frm, to) in bins of bin_minutes. A span
        of whole bins ends on the whole minute at or after `to`, counted back; any other span starts on the minute at or
        before `from` and runs whole bins forward; the response's from / to / bins say exactly which. Raises ValueError
        for a request outside the limits."""
        if bin_minutes not in BINS:
            raise ValueError("bin must be one of 1, 5, 15, 60, 1440")
        if not (math.isfinite(frm) and math.isfinite(to)) or to <= frm:
            raise ValueError("to must be after from")
        if to - frm > (MAX_DAILY_SPAN_DAYS if bin_minutes == 1440 else MAX_SPAN_DAYS) * 86400:
            raise ValueError("span too long")
        # Calls are kept per minute, so bins sit on whole minutes: the window ends on the minute at or after `to` and holds
        # as many bins as the requested span needs (24 h at 15 min is 96), counted back from there.
        size = bin_minutes * 60.0
        n = max(1, int(math.ceil((to - frm) / size - 1e-9)))
        if abs(n * size - (to - frm)) < 60:
            # a span of whole bins (1 h, 6 h, 24 h, 7 d ending now): the bins end on the minute at or after `to`
            to = math.ceil(to / 60.0 - 1e-9) * 60.0     # [from, to) is half-open: a whole-minute `to` stays where it is
            frm = to - n * size
        else:
            # any other span (since the weekly reset): the bins start on the minute at or before `from`, so a bin
            # boundary is the reset itself; the last bin may reach past `to`
            frm = math.floor(frm / 60.0 + 1e-9) * 60.0
            to = frm + n * size
        if n > MAX_BINS:
            raise ValueError("too many bins")
        self.flush()
        with self.lock:
            meta = {r[0]: r[1:] for r in self.db.execute("SELECT id, kind, parent, name, model FROM agents")}
            call_rows = self.db.execute("SELECT minute, agent, n FROM calls WHERE minute >= ? AND minute < ?",
                                        (int(frm // 60), int(math.ceil(to / 60)))).fetchall()
            use_rows = self.db.execute("SELECT minute, agent, w FROM usage WHERE marked = 0 AND minute >= ? AND minute < ?",
                                       (int(frm // 60), int(math.ceil(to / 60)))).fetchall()
            seg_rows = self.db.execute("SELECT agent, state, t0, t1 FROM segments WHERE t0 < ? AND (t1 IS NULL OR t1 > ?) "
                                       "ORDER BY t0", (to, frm)).fetchall()
            run_rows = self.db.execute("SELECT row, parent, name, t0, t1, calls, CASE WHEN marked = 1 THEN 0 ELSE w END, "
                                       "outcome FROM runs "
                                       "WHERE t0 < ? AND (t1 IS NULL OR t1 > ?) ORDER BY t0", (to, frm)).fetchall()
            anchor = self.db.execute("SELECT t, used_pct, source, resets_at FROM usage_samples WHERE t < ? ORDER BY t DESC "
                                     "LIMIT 1", (frm,)).fetchall()
            sample_rows = anchor + self.db.execute("SELECT t, used_pct, source, resets_at FROM usage_samples "
                                                   "WHERE t >= ? AND t < ? ORDER BY t", (frm, to)).fetchall()
            last3 = self.db.execute("SELECT t, used_pct, resets_at FROM usage_samples WHERE t >= ? AND t <= ? ORDER BY t",
                                    (self.clock() - BURN_WINDOW, self.clock())).fetchall()
            owed_rows = self.db.execute("SELECT agent, recipient, t0, t1 FROM owed WHERE t0 < ? AND (t1 IS NULL OR t1 > ?) "
                                        "ORDER BY agent, t0", (to, frm)).fetchall()

        def idx(t):
            i = int((t - frm) // size)
            return i if 0 <= i < n else None

        calls_by, weight_by = {}, {}
        for minute, aid, k in call_rows:
            i = idx(minute * 60.0)
            if i is not None:
                arr = calls_by.setdefault(aid, {})
                arr[i] = arr.get(i, 0) + k
        for minute, aid, w in use_rows:
            if frm <= minute * 60.0 < to:
                weight_by[aid] = weight_by.get(aid, 0) + w
        segs_by = {}
        for aid, state, t0, t1 in seg_rows:
            segs_by.setdefault(aid, []).append((state, t0, t1))

        def series(ids, since=None):
            out = [0] * n
            for aid in ids:
                for i, k in calls_by.get(aid, {}).items():
                    if since is None or frm + (i + 1) * size > since:
                        out[i] += k
            return out

        now = self.clock()

        def flags(ids, since=None):
            rank = [0] * n
            word = [""] * n
            for aid in ids:
                for state, t0, t1 in segs_by.get(aid, ()):
                    if state not in FLAG_RANK:
                        continue
                    r, w = FLAG_RANK[state]
                    a = max(t0, frm, since or frm)
                    # a segment still open ends now: a window past now (v14.2's This week) has empty bins after it
                    b = min(now if t1 is None else t1, to)
                    if b <= a:
                        continue
                    for i in range(int((a - frm) // size), min(n - 1, int((b - frm - 1e-6) // size)) + 1):
                        if r > rank[i]:
                            rank[i], word[i] = r, w
            return word

        def segments(ids, since=None):
            out = []
            for aid in ids:
                for state, t0, t1 in segs_by.get(aid, ()):
                    a = max(t0, frm, since or frm)
                    b = to if t1 is None else min(t1, to)
                    if b > a:
                        out.append({"state": state, "from": self.iso(a), "to": None if t1 is None else self.iso(b)})
            out.sort(key=lambda s: s["from"])
            return out

        tops = [aid for aid in meta if meta[aid][0] != "subagent"]
        roster = list(site.SITE.roster)
        tops = [r for r in roster if r in tops] + sorted(t for t in tops if t not in roster)
        agents = [{"id": aid, "kind": meta[aid][0], "model": meta[aid][3], "calls": series([aid]), "flags": flags([aid]),
                   "weighted_tokens": weight_by.get(aid, 0), "segments": segments([aid])} for aid in tops]

        groups = {}
        for row, parent, name, t0, t1, rcalls, rw, outcome in run_rows:
            g = groups.setdefault((parent, name), {"parent": parent, "name": name, "ids": set(), "run_list": [], "w": 0})
            g["ids"].add(row)
            g["w"] += rw
            g["run_list"].append({"start": self.iso(t0), "end": None if t1 is None else self.iso(t1), "calls": rcalls,
                                  "outcome": outcome})
        specialists = []
        for g in groups.values():
            ids = sorted(g["ids"])
            specialists.append({"parent": g["parent"], "name": g["name"], "runs": len(g["run_list"]),
                                "calls": series(ids), "flags": flags(ids), "weighted_tokens": g["w"],
                                "run_list": g["run_list"]})
        specialists.sort(key=lambda s: (-s["runs"], s["parent"] or "", s["name"] or ""))

        # Weekly usage in the window (stage 4): points with their source, the reset drop, burn per bin, the span's total.
        usage = self._usage(sample_rows, last3, frm, to, n, size)
        # usage_pts: each row's share of the points used in the span, by weighted tokens; a room's own
        # row covers the room only, its specialists report their own. With no token figure at all: by tool calls.
        for g in specialists:
            g["weighted_tokens"] = sum(weight_by.get(i, 0) for i in groups[(g["parent"], g["name"])]["ids"])
        rows_w = [a["weighted_tokens"] for a in agents] + [g["weighted_tokens"] for g in specialists]
        rows_c = [sum(a["calls"]) for a in agents] + [sum(g["calls"]) for g in specialists]
        basis, weights = ("tokens", rows_w) if sum(rows_w) > 0 else ("calls", rows_c)
        total = float(sum(weights))
        for row, w in zip(agents + specialists, weights):
            row["usage_pts"] = round(usage["used_pts"] * w / total, 3) if total > 0 else 0.0

        live_out = []
        for row, parent, name, t0, t1, rcalls, rw, outcome in run_rows:
            if t1 is None:   # open runs are the live ones (a restart closes what it finds open, see _recover)
                live_out.append({"id": row, "parent": parent, "name": name, "since": self.iso(t0),
                                 "calls": series([row], since=t0), "flags": flags([row], since=t0),
                                 "segments": segments([row], since=t0)})
        return {"from": self.iso(frm), "to": self.iso(to), "bin_minutes": bin_minutes,
                "bins": [self.iso(frm + i * size) for i in range(n)], "usage": usage, "share_basis": basis,
                "retention_days": None if self.retention is None else round(self.retention / 86400.0, 3),
                "agents": agents, "specialists": specialists, "live": live_out,
                "owed": [{"agent": a, "to": r, "since": self.iso(t0), "until": None if t1 is None else self.iso(t1)}
                         for a, r, t0, t1 in owed_rows]}

    def _usage(self, rows, last3, frm, to, n, size):
        """rows: (t, used, source, resets_at) from the last reading before the window to the window's end. Burn per bin:
        each rise between consecutive readings spread over the bins between them (a reset is a drop, not a burn)."""
        seq = []          # (t, used, source): the readings with a weekly reset written out as two points
        prev = None
        for t, used, src, resets in rows:
            if prev is not None and abs(resets - prev[3]) >= SAME_WEEK and prev[3] <= t:
                r = prev[3]
                seq.append((r, prev[1], prev[2]))
                seq.append((r, 0.0, "reset"))
            seq.append((t, used, src))
            prev = (t, used, src, resets)
        burn = [0.0] * n
        for (t0, u0, _), (t1, u1, _) in zip(seq, seq[1:]):
            # a rise between two readings is spread over the time between them, bin by bin (readings are minutes
            # apart, so a 1-minute bin would otherwise show the whole rise in the one bin a reading falls in)
            if u1 <= u0 or t1 <= t0:
                continue
            a, b = max(t0, frm), min(t1, to)
            i = int((a - frm) // size) if b > a else n
            while i < n and frm + i * size < b:
                lo, hi = max(a, frm + i * size), min(b, frm + (i + 1) * size)
                if hi > lo:
                    burn[i] += (u1 - u0) * (hi - lo) / (t1 - t0)
                i += 1
        points, last_kept = [], None
        inwin = [p for p in seq if frm <= p[0] < to]
        before = [p for p in seq if p[0] < frm]
        if before and inwin and inwin[0][0] > frm and inwin[0][2] != "reset":
            # the used line starts at the window's edge: the value there, between the readings either side of it
            (t0, u0, _), (t1, u1, src) = before[-1], inwin[0]
            inwin.insert(0, (frm, u0 + (u1 - u0) * (frm - t0) / (t1 - t0), src))
        for k, (t, used, src) in enumerate(inwin):
            reset = src == "reset" or (k + 1 < len(inwin) and inwin[k + 1][2] == "reset")
            if reset or last_kept is None or t - last_kept >= POINT_EVERY or k == len(inwin) - 1:
                points.append({"t": self.iso(t), "used_pct": round(used, 4), "source": src})
                last_kept = t
        week = [(t, v) for t, v, resets in last3 if abs(resets - last3[-1][2]) < SAME_WEEK]
        slope = _slope(week)
        return {"points": points, "burn_pts": [round(b, 4) for b in burn],
                "burn_pct_per_h_3h": None if slope is None else round(slope, 4), "used_pts": round(sum(burn), 4)}


def _slope(samples):
    """Least-squares slope in % per hour of [(t, used)]; None below 2 samples or with no spread (as usage_source)."""
    if len(samples) < 2:
        return None
    xs = [(t - samples[0][0]) / 3600.0 for t, _ in samples]
    ys = [v for _, v in samples]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
