"""Agent state ingest: the mod's wire protocol v1.3 (HTTP/1.1 over a Unix socket, see README.md) and the snapshot's
Agent objects.

Allowlist, not blocklist: every line is validated field by field; keys outside the table are discarded, and a line
that fails is dropped, counted, and never echoed (not in a response, not in a log, not to a client). The only thing
written back is a status code with a fixed text. The collector alone decides kind, parent, order and ids."""
import datetime
import http.server
import json
import math
import os
import re
import socket
import socketserver
import stat
import threading
import time
import unicodedata
from urllib.parse import urlsplit

import factory_site as site  # noqa: E402

SESSION_TIMEOUT = 300.0       # a session with no accepted line (ping included) for this long is dead
RUNNING_TIMEOUT = 1800.0      # ...unless a tool call of it is in flight (v1.3): one long tool sends nothing until it ends
MAX_RUNNING = 32              # tool calls in flight remembered per row (oldest forgotten first)
MAX_CALL = 2 ** 31 - 1
MAX_CTX_TOKENS = 100000000    # v1.3 context_tokens / context_limit upper bound
# v15 (K2, protocol v1.4): what a call was spent on, as the mod works it out; `rework` is the collector's own, never sent
ACTIVITIES = ("mail", "spec", "code", "tests", "review", "setup", "orientation", "startup", "other")
LIMIT_KINDS = ("compaction", "window")
SUPERSEDED = 75.0             # v2.0.0: ...and with a newer session started as its agent, not heard since for a ping's time and this over
SWEEP_INTERVAL = 15.0         # seconds between sweeps for dead sessions
MAX_LINE = 4096
MAX_BODY = 64 * 1024
MAX_LINES = 200
MAX_SUBAGENTS = 64            # per agent, across its sessions; v22.2 (K2): as many as the CLI runs at once
MAX_SESSIONS = 64
MAX_SESSIONS_PER_AGENT = 8
HISTORY_SECONDS = 15 * 60
SUB_EMIT_EVERY = 10.0         # seconds; a live subagent's heartbeat event is sent at most this often
REQUEST_TIMEOUT = 10.0        # a client that stalls while sending a request is cut off
SESSION_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")

# The roster (agent name -> kind; its order is the fixed section order) is the factory's: site.SITE.roster.
STATES = ("working", "idle", "waiting")
PREC = {"working": 3, "waiting": 2, "idle": 1}

# event -> {field: validator-name}; fields not listed here are discarded. All listed fields are required except the
# ones marked "?": `model` on hello, `tokens` on context, and (protocol v1.2) `subagent` on tool/task/context, which
# routes the event to that subagent's row, and `task` on subagent_start, the subagent's description. Protocol v1.3:
# `call` on tool (the mod's own number for that call) and `resume` (true: a call still in flight, re-sent after a
# reconnect; registered as running, not counted as a new call); `tool_done` ends the call. On context (v1.3):
# `context_tokens` (the live window's input tokens), `context_limit` + `context_limit_kind` (compaction | window, the
# limit those tokens are measured against); `context_pct` is then optional (tokens not known yet). Protocol v1.4 (v15):
# `start` on hello (true: the hello the plugin owes for a session's real start; absent on a hello re-sent after a 409).
EVENT_FIELDS = {
    "hello": {"session": "sid", "agent": "name", "model": "model?", "start": "flag?"},
    "state": {"session": "sid", "state": "state", "loop": "state?"},     # v21.5: the main loop's, a subagent's prompt up
    "tool": {"session": "sid", "tool": "tool", "subagent": "id?", "call": "call?", "resume": "flag?", "activity": "activity?",
             "did": "flag?"},     # v17.9 (K3): true when the call wrote outside handled/, sent a letter or committed
    "tool_done": {"session": "sid", "call": "call", "subagent": "id?"},
    "task": {"session": "sid", "title": "title", "done": "count", "total": "count", "subagent": "id?"},
    "context": {"session": "sid", "context_pct": "pct?", "tokens": "tokens?", "subagent": "id?",
                "context_tokens": "ctxtokens?", "context_limit": "ctxlimit?", "context_limit_kind": "limitkind?",
                "no_usage": "count?"},                     # v16.7 (K2): the session's requests with no usage
    "subagent_start": {"session": "sid", "subagent": "id", "name": "label", "task": "title?"},
    "subagent_stop": {"session": "sid", "subagent": "id"},
    "ping": {"session": "sid"},
    "bye": {"session": "sid"},
    # v1.3: the account's weekly usage as the engine reports it (rateLimits seven_day); stage 4
    "rate_limit": {"session": "sid", "window": "window", "pct": "rate", "resets_at": "iso?"},
}


class Invalid(Exception):
    shaped = False   # True when the line was a JSON object with v == 1 (it failed later, on its content)


def clean_text(value, cap, allow_empty=False):
    """Control and format characters removed, line separators removed, truncated to cap characters."""
    if not isinstance(value, str):
        raise Invalid("not a string")
    out = "".join(c for c in value if unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"))
    out = out.strip()[:cap].strip()
    if not out and not allow_empty:
        raise Invalid("empty string")
    return out


def _int(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise Invalid("bad integer")
    return value


def _validate_field(kind, value):
    kind = kind.rstrip("?") if kind != "tokens?" else kind
    if kind == "sid":
        if not isinstance(value, str) or not SESSION_RE.fullmatch(value):
            raise Invalid("bad session id")
        return value
    if kind == "name":
        return clean_text(value, 32)
    if kind == "id":
        return clean_text(value, 64)
    if kind == "model":
        return clean_text(value, 32, allow_empty=True)
    if kind == "state":
        if value not in STATES:
            raise Invalid("bad state")
        return value
    if kind == "tool":
        return clean_text(value, 64)
    if kind == "activity":
        if value not in ACTIVITIES:
            raise Invalid("bad activity")
        return value
    if kind == "title":
        return clean_text(value, 80)
    if kind == "label":
        return clean_text(value, 40).replace("/", "_")
    if kind == "count":
        return _int(value, 0, 1000000)
    if kind == "pct":
        return _int(value, 0, 100)
    if kind == "call":
        return _int(value, 1, MAX_CALL)
    if kind == "ctxtokens":
        return _int(value, 0, MAX_CTX_TOKENS)
    if kind == "ctxlimit":
        return _int(value, 1, MAX_CTX_TOKENS)
    if kind == "window":
        if value != "seven_day":
            raise Invalid("only the seven_day window")
        return value
    if kind == "rate":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 100:
            raise Invalid("bad percentage")
        return round(float(value), 1)
    if kind == "iso":
        if not isinstance(value, str) or len(value) > 40:
            raise Invalid("bad time")
        try:
            d = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise Invalid("bad time")
        if d.tzinfo is None:
            raise Invalid("time without offset")
        return d.timestamp()
    if kind == "limitkind":
        if value not in LIMIT_KINDS:
            raise Invalid("bad limit kind")
        return value
    if kind == "flag":
        if value is not True:
            raise Invalid("flag must be true")
        return True
    if kind == "tokens?":
        if not isinstance(value, dict):
            raise Invalid("tokens not an object")
        out = {"input": _int(value.get("input"), 0, 10 ** 12), "output": _int(value.get("output"), 0, 10 ** 12)}
        for k in ("cache_read", "cache_write"):      # v15, protocol v1.4: the cache kinds apart from input
            if k in value:
                out[k] = _int(value.get(k), 0, 10 ** 12)
        return out
    raise Invalid("unknown validator")


def parse_line(raw):
    """One raw line (bytes, no newline) -> (event, fields dict) or raises Invalid. Unknown keys are discarded."""
    if len(raw) > MAX_LINE:
        raise Invalid("line too long")
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise Invalid("not JSON")
    if not isinstance(obj, dict):
        raise Invalid("not an object")
    v = obj.get("v")
    if isinstance(v, bool) or not isinstance(v, int) or v != 1:
        raise Invalid("bad version")
    try:
        event = obj.get("event")
        if not isinstance(event, str) or event not in EVENT_FIELDS:
            raise Invalid("unknown event")
        fields = {}
        for key, kind in EVENT_FIELDS[event].items():
            optional = kind.endswith("?")
            if key not in obj:
                if optional:
                    continue
                raise Invalid("missing field")
            try:
                fields[key] = _validate_field(kind, obj[key])
            except Invalid:
                # A subagent's description is a nicety: an unusable one costs the task text, not the row. A
                # `subagent` tag that is present but unusable drops the whole line (it must not land on the parent).
                if (event, key) in (("subagent_start", "task"), ("hello", "start")):
                    continue                     # a bad `start` is no start; the hello itself must not be lost
                raise
        # v17.8 (K1): `dropped`, on any event: the session's lines the plugin could not send so far (cumulative). A bad
        # count is lost, never the line it rides.
        if "dropped" in obj:
            try:
                fields["dropped"] = _int(obj["dropped"], 1, MAX_CALL)
            except Invalid:
                pass
        if event == "task" and fields["done"] > fields["total"]:
            raise Invalid("done exceeds total")
        if event == "tool" and "resume" in fields and "call" not in fields:
            raise Invalid("resume without call")
        if event == "context":
            if ("context_limit" in fields) != ("context_limit_kind" in fields):
                raise Invalid("a limit needs its kind")
            if "context_pct" not in fields and "context_limit" not in fields:
                raise Invalid("context without a percentage or a limit")
    except Invalid as e:
        e.shaped = True
        raise
    return event, fields


class _Session:
    def __init__(self, sid, agent, now):
        self.sid, self.agent = sid, agent
        self.state, self.tool, self.task, self.ctx, self.tokens = "idle", None, None, None, None
        self.loop = None       # v21.5: the main loop's own state while a subagent's permission prompt has it drawn waiting
        self.ctx_tokens, self.ctx_limit = None, None    # v1.3: tokens, and (limit, kind)
        self.last = now        # last accepted event that is not a ping (drives the agent's last_update)
        self.last_seen = now   # last accepted line of any kind, ping included (drives the session timeout)
        self.subs = {}         # subagent wire id -> _Sub
        self.running = {}      # call -> (tool, started): the main loop's tool calls in flight (v1.3)
        self.rate = None       # (pct, resets_at epoch | None, received): the last seven_day rate limit (v1.3)
        self.dropped = None    # v17.8 (K1): the plugin's count of this session's lines it could not send
        self.opened = now      # v19.2 (A6): when its hello was first accepted; the newest session is the agent's lane
        self.started = False   # v2.0.0: whether that hello was of its start, not of one learned again


class _Sub:
    def __init__(self, wire_id, agent, name, now, obj_id, task=None):
        self.wire_id, self.agent, self.name = wire_id, agent, name
        self.id, self.since, self.last, self.emitted = obj_id, now, now, now
        self.seen = now         # last event that was this subagent's own (start or tagged); drives its timeout
        self.task = {"title": task, "done": 0, "total": 0} if task else None   # total 0 = "no count"
        self.tool, self.ctx, self.tokens = None, None, None
        self.ctx_tokens, self.ctx_limit = None, None
        self.tool_calls = []
        self.running = {}       # call -> (tool, started)
        self.model = None       # the wire carries no subagent model yet, so a row shows its parent's


class _Rec:
    def __init__(self, name, kind, order, now):
        self.name, self.kind, self.order = name, kind, order
        self.model = ""
        self.state, self.state_since, self.last = "offline", now, now
        self.segments = []
        self.tool_calls = []
        self.sessions = {}
        self.ctx_limit = None   # (limit, kind) last reported by any session: an offline agent still shows "— / 500k"
        self.awaiting = []      # item 7: letters this agent is owed a reply to, [{to, count, since, oldest_id}]


class Fleet:
    """All agent state. Thread-safe. emit(event, data) is called (under the lock, so in order) for SSE events;
    iso(ts) renders an epoch time with the display offset."""

    def __init__(self, emit, iso, clock=time.time):
        self.emit, self.iso, self.clock = emit, iso, clock
        self.lock = threading.Lock()
        self.recs = {}
        self.sessions = {}
        self.dropped = 0
        self._next = 0
        self._seed()

    def _seed(self):
        """Every roster agent starts as `offline`, so one that never says hello shows "no heartbeat" instead of
        being missing. The first hello takes the row over; a bye or a timeout puts it back."""
        now = self.clock()
        for order, (name, kind) in enumerate(site.SITE.roster.items()):
            rec = self.recs[name] = _Rec(name, kind, order, now)
            rec.segments.append({"state": "offline", "from": now, "to": None})

    # -------------------------------------------------------------- output
    @staticmethod
    def _eff_state(session):
        """A session whose own loop is idle but which has live subagents is working (derived; not a new state)."""
        return "working" if session.state == "idle" and session.subs else session.state

    def _primary(self, rec):
        if not rec.sessions:
            return None
        return max(rec.sessions.values(), key=lambda s: (PREC[self._eff_state(s)], s.last))

    @staticmethod
    def _newest(rec):
        """v19.2 (A6): the session that started last (a restart's or a clear's): the lane's context reading is its own,
        whatever an older session of the agent still reports."""
        if not rec.sessions:
            return None
        return max(rec.sessions.values(), key=lambda s: s.opened)

    @staticmethod
    def _tool_of(p):
        if p is None:
            return None
        if p.state == "idle" and p.subs:
            return "Agent" if len(p.subs) == 1 else "Agent ×%d" % len(p.subs)
        return p.tool

    def _running_obj(self, running):
        """The oldest call in flight as {"tool", "since", "calls"} (calls = how many are in flight), or None."""
        if not running:
            return None
        tool, since = min(running.values(), key=lambda v: v[1])
        return {"tool": tool, "since": self.iso(since), "calls": len(running)}

    @staticmethod
    def _run(running, call, tool, now):
        if call not in running:
            running[call] = (tool, now)
            while len(running) > MAX_RUNNING:
                del running[min(running, key=lambda c: running[c][1])]

    @staticmethod
    def _ctx_fields(obj, tokens, limit):
        obj["context_tokens"] = tokens
        obj["context_limit"] = limit[0] if limit else None
        obj["context_limit_kind"] = limit[1] if limit else None

    @staticmethod
    def _set_ctx(row, f):
        """A context line (v1.3): context_pct may be absent (tokens not known yet) and then reads as unknown."""
        row.ctx = f.get("context_pct")
        row.ctx_tokens = f.get("context_tokens")
        if "context_limit" in f:
            row.ctx_limit = (f["context_limit"], f["context_limit_kind"])
        if "tokens" in f:
            row.tokens = f["tokens"]
        if "no_usage" in f:
            row.no_usage = f["no_usage"]

    def _history(self, segments, calls, now):
        cut = now - HISTORY_SECONDS
        segs = [{"state": s["state"], "from": self.iso(s["from"]), "to": None if s["to"] is None else self.iso(s["to"])}
                for s in segments if s["to"] is None or s["to"] >= cut]
        return {"segments": segs, "tool_calls": [self.iso(t) for t in calls if t >= cut]}

    def _agent_obj(self, rec, now, src=None):
        """src: the session whose context line this is (v19.2, A6): its own totals ride the object, under its id
        (`tokens_session`), so the history counts each session's own increase; otherwise the newest session's."""
        p = self._primary(rec)
        n = self._newest(rec)
        src = src or n
        obj = {"id": rec.name, "name": rec.name, "kind": rec.kind, "parent": None, "model": rec.model,
               "state": rec.state, "task": dict(p.task) if p and p.task else None,
               "tool": self._tool_of(p), "tool_running": self._running_obj(p.running) if p else None,
               "context_pct": p.ctx if p else None,
               "last_update": self.iso(rec.last), "state_since": self.iso(rec.state_since),
               "waiting_message_id": None, "history": self._history(rec.segments, rec.tool_calls, now)}
        obj["context_pct"] = n.ctx if n else None
        self._ctx_fields(obj, n.ctx_tokens if n else None, (n.ctx_limit if n else None) or rec.ctx_limit)
        if n is not None:
            obj["session"], obj["session_t0"] = n.sid, self.iso(n.opened)     # v19.2 (A6): the lane's session
            obj["own_state"] = n.loop or n.state     # v21.5: that session's own loop: idle at its prompt, its subagents running or not
        if src is not None and src.tokens:
            obj["tokens"] = dict(src.tokens)
            obj["tokens_session"] = src.sid
        if src is not None and getattr(src, "no_usage", None):
            obj["no_usage"] = src.no_usage            # v16.7 (K2)
            obj["tokens_session"] = src.sid
        if p and p.dropped:
            obj["dropped"] = p.dropped                # v17.8 (K1)
        if rec.awaiting:
            obj["awaiting"] = [dict(a) for a in rec.awaiting]
        return obj

    def _sub_obj(self, sub, rec, now):
        obj = {"id": sub.id, "name": sub.name, "kind": "subagent", "parent": rec.name, "model": sub.model or rec.model,
               "state": "working", "task": dict(sub.task) if sub.task else None, "tool": sub.tool,
               "tool_running": self._running_obj(sub.running),
               "context_pct": sub.ctx, "last_update": self.iso(sub.last), "state_since": self.iso(sub.since),
               "waiting_message_id": None,
               "history": self._history([{"state": "working", "from": sub.since, "to": None}], sub.tool_calls, now)}
        self._ctx_fields(obj, sub.ctx_tokens, sub.ctx_limit)
        if sub.tokens:
            obj["tokens"] = dict(sub.tokens)
        return obj

    def agents(self):
        """The snapshot's agent list: roster order, each followed by its live subagents in spawn order."""
        with self.lock:
            now = self.clock()
            out = []
            for rec in sorted(self.recs.values(), key=lambda r: r.order):
                out.append(self._agent_obj(rec, now))
                subs = sorted((s for ses in rec.sessions.values() for s in ses.subs.values()), key=lambda s: (s.since, s.id))
                out.extend(self._sub_obj(s, rec, now) for s in subs)
            return out

    def set_awaiting(self, awaiting):
        """Item 7: {agent: [{to, count, since, oldest_id}]} from the letters scan (agents not named are owed nothing).
        Sends an `agent` event for each roster agent whose list changed, and only for those. Subagents never carry it."""
        with self.lock:
            now = self.clock()
            for name in sorted(self.recs, key=lambda n: self.recs[n].order):
                rec = self.recs[name]
                new = [dict(a) for a in awaiting.get(name, [])]
                if new != rec.awaiting:
                    rec.awaiting = new
                    self._publish(rec, now)

    def seven_day(self):
        """The freshest seven_day rate limit reported by a live session: {"pct", "resets_at" (epoch or None), "at"} or
        None. Every session of the account reports the same window; the newest report wins."""
        with self.lock:
            rates = [s.rate for s in self.sessions.values() if s.rate is not None]
        if not rates:
            return None
        pct, resets, at = max(rates, key=lambda r: r[2])
        return {"pct": pct, "resets_at": resets, "at": at}

    def status(self):
        with self.lock:
            n = len(self.sessions)
            if n == 0:
                src = {"ok": False, "error": "no mod connected"}
                if self.dropped:
                    src["dropped"] = self.dropped
                return src
            return {"ok": True, "sessions": n, "dropped": self.dropped}

    # -------------------------------------------------------------- state changes (lock held)
    def _set_state(self, rec, new, now):
        if new == rec.state:
            return
        if rec.segments:
            rec.segments[-1]["to"] = now
        rec.segments.append({"state": new, "from": now, "to": None})
        rec.state, rec.state_since = new, now

    def _recompute(self, rec, now):
        merged = max((self._eff_state(s) for s in rec.sessions.values()), key=lambda x: PREC[x]) if rec.sessions else "offline"
        self._set_state(rec, merged, now)

    def _prune(self, rec, now):
        cut = now - HISTORY_SECONDS
        rec.segments = [s for s in rec.segments if s["to"] is None or s["to"] >= cut]
        rec.tool_calls = [t for t in rec.tool_calls if t >= cut]

    def _publish(self, rec, now, src=None):
        self._prune(rec, now)
        self.emit("agent", self._agent_obj(rec, now, src))

    def _beat_subs(self, session, now, skip=None):
        rec = self.recs[session.agent]
        for sub in session.subs.values():
            if sub is skip:
                continue
            sub.last = now
            if now - sub.emitted >= SUB_EMIT_EVERY:
                sub.emitted = now
                self.emit("agent", self._sub_obj(sub, rec, now))

    # -------------------------------------------------------------- the batch API
    def drop(self):
        with self.lock:
            self.dropped += 1

    def ingest(self, lines):
        """Apply a batch of raw lines in order. -> "ok" | "bad" | "need_hello".
        Lines that fail validation are dropped and counted (the batch is still "ok"); "bad" is returned when no line
        was a JSON object with v == 1, or on a hello for a name outside the roster; "need_hello" stops the batch at
        the first line that names an unknown session."""
        shaped = 0
        for raw in lines:
            try:
                event, f = parse_line(raw)
            except Invalid as e:
                shaped += 1 if e.shaped else 0
                self.drop()
                continue
            shaped += 1
            with self.lock:
                result = self._apply(event, f)
            if result != "ok":
                return result
        return "ok" if shaped else "bad"

    def _open(self, f, now):
        agent = f["agent"]
        kind = site.SITE.roster.get(agent)
        if kind is None:
            self.dropped += 1
            return "bad"
        s = self.sessions.get(f["session"])
        if s is not None:                        # a repeated hello: same agent only, and only the model may change
            if s.agent != agent:
                self.dropped += 1
                return "ok"
            if f.get("model"):
                self.recs[agent].model = f["model"]
            s.last_seen = now
            return "ok"
        rec = self.recs.get(agent)
        if len(self.sessions) >= MAX_SESSIONS or (rec is not None and len(rec.sessions) >= MAX_SESSIONS_PER_AGENT):
            self.dropped += 1
            return "ok"
        if rec is None:
            rec = self.recs[agent] = _Rec(agent, kind, list(site.SITE.roster).index(agent), now)
        s = _Session(f["session"], agent, now)
        s.started = bool(f.get("start"))
        rec.sessions[s.sid] = s
        self.sessions[s.sid] = s
        if f.get("model"):
            rec.model = f["model"]
        rec.last = now
        self._recompute(rec, now)
        self._publish(rec, now)
        # v15 (K8): a session the collector has not seen. The ledger counts a start only when the plugin marks the hello
        # as the session's real start (`start`); a session only re-learned (a collector restart, the 409 resend) is none.
        self.emit("session_start", {"id": agent, "t": self.iso(now), "start": bool(f.get("start")), "session": s.sid})
        return "ok"

    def _apply(self, event, f):
        """One validated event (lock held)."""
        now = self.clock()
        if event == "hello":
            return self._open(f, now)
        s = self.sessions.get(f["session"])
        if s is None:
            return "need_hello"
        s.last_seen = now
        if "dropped" in f:
            s.dropped = f["dropped"]
        if event == "ping":
            return "ok"                 # a keep-alive: never the agent's last_update
        if event == "bye":
            self._close(s)
            return "ok"
        if True:
            rec = self.recs[s.agent]
            if event in ("tool", "task", "context", "tool_done") and "subagent" in f:
                return self._apply_tagged(s, rec, event, f, now)
            s.last = rec.last = now
            if event == "state":
                s.state, s.loop = f["state"], f.get("loop") if f["state"] == "waiting" else None
                if s.state == "idle":
                    s.running.clear()      # the loop's turn ended: none of its calls is still running
                self._recompute(rec, now)
            elif event == "tool":
                s.tool = f["tool"]
                if "call" in f:
                    self._run(s.running, f["call"], f["tool"], now)
                if not f.get("resume"):
                    rec.tool_calls.append(now)
                    self.emit("tool_call", dict({"id": rec.name, "t": self.iso(now), "tool": s.tool, "session": s.sid},
                                                **({"activity": f["activity"]} if "activity" in f else {}),
                                                **({"did": True} if f.get("did") is True else {})))
            elif event == "tool_done":
                s.running.pop(f["call"], None)
            elif event == "rate_limit":
                s.rate = (f["pct"], f.get("resets_at"), now)
            elif event == "task":
                s.task = {"title": f["title"], "done": f["done"], "total": f["total"]}
            elif event == "context":
                self._set_ctx(s, f)
                if s.ctx_limit:
                    rec.ctx_limit = s.ctx_limit
            elif event == "subagent_start":
                self._sub_start(s, rec, f, now)
            elif event == "subagent_stop":
                sub = s.subs.get(f["subagent"])
                if sub is not None:
                    self._remove_sub(s, sub)
                    self._recompute(rec, now)
                else:
                    self.dropped += 1
            self._publish(rec, now, s if event == "context" else None)
            self._beat_subs(s, now)
            return "ok"

    def _apply_tagged(self, s, rec, event, f, now):
        """A tool/task/context event tagged with `subagent` (protocol v1.2): it belongs to that subagent's row and to
        nothing else. A tag the session never started is dropped and counted, and leaves the parent untouched.
        The parent's own last_update still follows the activity, so waiting on subagents does not read as stale."""
        sub = s.subs.get(f["subagent"])
        if sub is None:
            self.dropped += 1
            return "ok"
        s.last = rec.last = sub.seen = sub.last = sub.emitted = now
        if event == "tool":
            sub.tool = f["tool"]
            if "call" in f:
                self._run(sub.running, f["call"], f["tool"], now)
            if not f.get("resume"):
                sub.tool_calls.append(now)
                sub.tool_calls = [t for t in sub.tool_calls if t >= now - HISTORY_SECONDS]
                self.emit("tool_call", dict({"id": sub.id, "t": self.iso(now), "tool": sub.tool},
                                            **({"activity": f["activity"]} if "activity" in f else {}),
                                            **({"did": True} if f.get("did") is True else {})))
        elif event == "tool_done":
            sub.running.pop(f["call"], None)
        elif event == "task":
            sub.task = {"title": f["title"], "done": f["done"], "total": f["total"]}
        elif event == "context":
            self._set_ctx(sub, f)
        self.emit("agent", self._sub_obj(sub, rec, now))
        self._publish(rec, now)
        self._beat_subs(s, now, skip=sub)
        return "ok"

    def _remove_sub(self, s, sub):
        """Drop one subagent row (lock held): its stop, a timeout, or the end of its session. The caller recomputes
        the parent's state."""
        s.subs.pop(sub.wire_id, None)
        self.emit("agent_removed", {"id": sub.id})

    def _sub_start(self, s, rec, f, now):
        wire = f["subagent"]
        if wire in s.subs:
            self.dropped += 1
            return
        live = [x for ses in rec.sessions.values() for x in ses.subs.values()]
        if len(live) >= MAX_SUBAGENTS:
            self.dropped += 1
            return
        taken = {x.id for x in live}
        base = "%s/%s" % (rec.name, f["name"])
        obj_id, n = base, 1
        while obj_id in taken:
            n += 1
            obj_id = "%s~%d" % (base, n)
        sub = _Sub(wire, rec.name, f["name"], now, obj_id, f.get("task"))
        s.subs[wire] = sub
        self._recompute(rec, now)          # an idle parent with a live subagent is working
        self.emit("agent", self._sub_obj(sub, rec, now))

    @staticmethod
    def _timeout(running):
        return RUNNING_TIMEOUT if running else SESSION_TIMEOUT

    def sweep(self):
        """Close every session whose last accepted line (ping included) is older than SESSION_TIMEOUT, and drop every
        subagent of a live session that has had no event of its own for that long. A session or subagent with a tool
        call in flight (v1.3) gets RUNNING_TIMEOUT instead: one long tool sends nothing until it ends, and pings may not
        be able to leave while it runs. v2.0.0: but not one killed in a call, which said no bye, once its agent was started again: its state and
        its call would stand as the agent's. -> the number of sessions closed."""
        with self.lock:
            now = self.clock()
            dead = [s for s in self.sessions.values()
                    if now - s.last_seen > self._timeout(s.running or any(x.running for x in s.subs.values()))
                    or any(n.started and s.last_seen < n.opened <= now - SUPERSEDED for n in self.recs[s.agent].sessions.values())]
            for s in dead:
                self._close(s)
            for s in list(self.sessions.values()):
                stale = [x for x in s.subs.values() if now - x.seen > self._timeout(x.running)]
                if stale:
                    rec = self.recs[s.agent]
                    for sub in stale:
                        self._remove_sub(s, sub)
                    self._recompute(rec, now)
                    self._publish(rec, now)
            return len(dead)

    def _close(self, s):
        rec = self.recs[s.agent]
        now = self.clock()
        for sub in list(s.subs.values()):
            self.emit("agent_removed", {"id": sub.id})
        s.subs.clear()
        del rec.sessions[s.sid]
        del self.sessions[s.sid]
        self._recompute(rec, now)
        self._publish(rec, now)


# ------------------------------------------------------------------ the socket

class SocketRefused(Exception):
    pass


def prepare_socket_path(path):
    """Create the parent directory (0700), refuse a group/other-accessible one, and clear a dead socket."""
    parent = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(parent):
        os.makedirs(parent, mode=0o700)
    elif stat.S_IMODE(os.stat(parent).st_mode) & 0o077:
        raise SocketRefused("socket directory is accessible to group/other (must be mode 0700): %s" % parent)
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(st.st_mode):
        raise SocketRefused("%s exists and is not a socket" % path)
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    probe.settimeout(2.0)
    try:
        probe.connect(path)
    except (ConnectionRefusedError, FileNotFoundError):
        os.unlink(path)       # nobody is listening: left behind by a dead collector
        return
    except OSError as e:
        raise SocketRefused("cannot tell whether %s is in use (%s)" % (path, type(e).__name__))
    finally:
        probe.close()
    raise SocketRefused("another collector is already listening on %s" % path)


class _IngestHandler(http.server.BaseHTTPRequestHandler):
    """POST /v1/events only. Responses carry a status and a fixed text, never anything taken from the request."""
    server_version = "FleetIngest/1"
    timeout = REQUEST_TIMEOUT

    def _reply(self, code, text=b""):
        self.close_connection = True
        self.send_response(code)
        if code != 204:
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(text)))
        self.send_header("Connection", "close")
        self.end_headers()
        if text and code != 204:
            self.wfile.write(text)

    def _route(self):
        return urlsplit(self.path).path == "/v1/events"

    def _no(self):
        if not self._route():
            return self._reply(404, b"not found")
        self.send_response(405)
        self.send_header("Allow", "POST")
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    do_GET = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no

    def do_POST(self):
        if not self._route():
            return self._reply(404, b"not found")
        if self.headers.get("Transfer-Encoding") is not None:
            return self._reply(411, b"content-length required")
        raw = self.headers.get("Content-Length")
        if raw is None:
            return self._reply(411, b"content-length required")
        if not raw.isascii() or not raw.isdigit():
            return self._reply(400, b"bad request")
        length = int(raw)
        if length > MAX_BODY:
            return self._reply(413, b"too large")
        try:
            body = self.rfile.read(length)
        except OSError:
            return
        if len(body) != length:
            return self._reply(400, b"bad request")
        lines = [ln.rstrip(b"\r") for ln in body.split(b"\n")]
        lines = [ln for ln in lines if ln.strip()]
        if len(lines) > MAX_LINES:
            return self._reply(413, b"too large")
        if not lines:
            return self._reply(400, b"bad request")
        result = self.server.fleet.ingest(lines)
        if result == "ok":
            return self._reply(204)
        if result == "need_hello":
            return self._reply(409, b"need hello")
        return self._reply(400, b"bad request")

    def log_message(self, fmt, *args):
        pass    # nothing from a request is logged

    def handle(self):
        try:
            super().handle()
        except OSError:
            pass


class _UnixHTTPServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 16

    def server_bind(self):
        old = os.umask(0o177)
        try:
            super().server_bind()
        finally:
            os.umask(old)
        os.chmod(self.server_address, 0o600)

    def handle_error(self, request, client_address):
        self.fleet.drop()       # a bug in a handler is a lost request; nothing is printed


class IngestServer:
    """HTTP/1.1 over a Unix socket: dir 0700, socket 0600, a dead collector's socket file replaced, a live one
    refused. A background thread sweeps dead sessions every SWEEP_INTERVAL."""

    def __init__(self, fleet, path, sweep_interval=SWEEP_INTERVAL):
        self.fleet, self.path, self.sweep_interval = fleet, path, sweep_interval
        self.srv = None
        self.stop = threading.Event()
        self._ino = None

    def start(self):
        prepare_socket_path(self.path)
        self.srv = _UnixHTTPServer(self.path, _IngestHandler)
        self.srv.fleet = self.fleet
        self._ino = os.lstat(self.path).st_ino
        threading.Thread(target=self.srv.serve_forever, args=(0.2,), name="ingest-http", daemon=True).start()
        threading.Thread(target=self._sweeper, name="ingest-sweep", daemon=True).start()

    def _sweeper(self):
        while not self.stop.wait(self.sweep_interval):
            self.fleet.sweep()

    def close(self):
        self.stop.set()
        if self.srv is not None:
            self.srv.shutdown()
            self.srv.server_close()
            try:
                if os.lstat(self.path).st_ino == self._ino:      # only our own file
                    os.unlink(self.path)
            except OSError:
                pass

